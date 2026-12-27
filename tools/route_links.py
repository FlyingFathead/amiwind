# SPDX-License-Identifier: GPL-3.0-only
"""The links between the saved routes (GOTO-VALIDATED-ROUTE-RECOVERY-77, ROUTE-PIECES-NETWORK-77,
CHIM-OFFLINE-WORLD-NAVIGATION-GRAPH-77): every junction tools/route_stitch.py proposed, per direction, as a short walk
from the incoming route onto the outgoing one, checked offline on a build's baked standing hull, and the ones to walk in
the game written as a validation queue of saved-format waypoint files (docs/WAYPOINT_PATHS.md "Linking the routes").

    python3 -B tools/route_links.py SAVED --stitch STITCH.json --spans SPANS.json --world BUILD --data-files DIR
                                    --queue DIR [--out LINKS.json] [--replay queue|all|none]
                                    [--waiting CONTACT=ITEM ...] [--only CONTACT ...]

SAVED is the folder of saved routes (its index.txt); STITCH the junctions (route_stitch.py --out); SPANS the walked
evidence (route_spans.py --out --samples); BUILD a build run folder or its chim-world; DIR the game's data files.
AMIWIND_MASTERS names the masters the build read (the expansions too for a full build: their land).

A DIRECTION A>B of a contact: the player walks route A to the contact, then route B on from it. Each route is walked
in its drawn direction, except where the contact is its first point (A, walked back to it) or its last (B, walked back
from it); a stretch walked back is named "reverse" and no walk of the drawn direction counts for it. THE WALK of a
direction (written as the queue's waypoint file): A's points from a point at least APPROACH_UNITS before the contact
(the first such point a validated span reached, looked for up to APPROACH_MOST back; else the first one past
APPROACH_UNITS, named "drawn only"), the contact, then B's points on to a point as far on (the same rule). A crossing
or an overlap is one point (the two lines meet there); a gap, an end, a near contact or a parallel one is the two
anchors with the join between them.

THE CHECKS, per stretch of a walk no validated span covers (the stretches touching the contact, the join, and every leg
never walked), in this order:
 1. straight: the stretch's straight line on walk_route.Ground with its floors (the steps, rises and walls walker v2
    walks by), from the player's walked place at the contact (the span's sample within route_stitch.ANCHOR_SAMPLE of
    it) where one exists, else from the drawn point (that stretch named "drawn");
 2. detour: when the straight line stops, walker v2's way (walk_route.Plan, thinned, split by the engine's own route
    rules: engine_split) between its ends, within MARGIN of them; its points go into the walk, each named "generated";
 3. replay (--replay queue: the queued walks' stretches; all; none): each stretch so made walked by the engine's own
    local route search (engine/aga/src/aw_localroute.c, compiled as tests/test_local_route_world.py builds it) over the
    same hull, the ground loaded round each plan's start as the engine loads it (that test's SEYDA_RING), until it is
    within the engine's own point window (AW_RoutePointAt: 1.2 of the player's half width, at least AW_PF_REACH_MIN).
Ground with no baked frame or no land under it, or outside the lattice, is UNKNOWN, never a pass. The discovery radii
of route_stitch.py (where a junction was looked for) are never an arrival tolerance here. A stretch a validated span
covers is "walked" and not checked again; one only assisted walks (god mode, the fight helper) covered is checked like
a drawn one, its evidence named apart.

THE MODEL'S CONTROL: the piece of the incoming route's leg up to the contact is "walked" when a validated walk passed
that leg in that sense; the turn onto the outgoing route is checked, and when a validated walk passed its leg, a "no
way" there (or a replay that does not reach its end) is "contradicted": the collision model disagrees with the game. A
queued walk's walked stretches are checked offline too (the controls); when one of them has no way, the model's other
failures on that walk are no evidence either.

A direction's verdict: "failed offline" (a stretch with no way, or the replay did not reach its end, the model agreeing
with every walked stretch it was asked about), "unknown" (ground not read, or the model contradicted by a validated
walk), else "offline-checked". Nothing here is a walk: a link is validated only by its walk in the game
(route_walks.py walked on the queue folder).

THE QUEUE, in this order (each direction its own waypoint file and index line in DIR, with DIR/queue.txt):
 1. the gaps between the groups of routes: per pair of groups the shortest; a nearer stage first (route_stitch.STAGES),
    at one stage the gap that joins more routes first; queued whatever their offline verdict (a gap is what joins the
    groups; --waiting CONTACT=ITEM marks one that waits on another item, e.g. a gate's switch);
 2. the crossings and overlaps found on the drawing where a side has no walked evidence: per pair of routes and
    direction the contact nearest a validated span (any route's walked sample), those nearest first; a direction that
    failed offline is not queued (named in the report);
 3. the connectors the verified graph still needs (route_stitch.py's verified needed: the fewest gaps between the
    groups the walks joined), each direction the queue does not walk yet between those two routes, whatever its
    offline verdict (a route that begins on another is walked from where the session placed the player, so its own
    walk never shows the way onto it).
Every other one-layer contact is checked and kept in the links file as an alternate. The queue's walks are q001,
q002 ... in DIR/queue.txt and the links file; in DIR's index each has an id of the range reserved for generated folders
(r900001 and up, waypoint_index.RESERVED_FROM, queue.txt marking DIR one), the column index_id beside it, so a walk of
a link is never credited to a route of the map (route_checks.creditable).

THE LINKS FILE (--out, format FORMAT): the routes, the groups, every direction of every contact and gap with its walk,
its stretches and their checks, the queue, the missing connections (the groups no gap of route_stitch.py joins: per
the shortest set of connections that joins them all, the two nearest points and their places; no route is made for
them), the contacts on another layer (a bridge over a road: never joined), and the rows for the Map's overlay:
"drawn" (a saved route), "generated" (a line this tool planned), "awaiting a walk" (a queued link not yet walked),
"alternate" (a link not queued), "failed" (failed offline, or its walk failed), "selected" (a queued link whose walk
passed: read from DIR/walks.txt, route_walks.py walked).

Exit 0; 2 when a file does not read."""
import argparse
import json
import math
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for _p in (str(HERE), str(ROOT / 'src')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import awpoint  # noqa: E402
import build_scratch  # noqa: E402
import map_paths  # noqa: E402
import route_checks  # noqa: E402
import route_network  # noqa: E402
import route_stitch  # noqa: E402
import waypoint_index  # noqa: E402

FORMAT = 'aw-route-links-1'
APPROACH_UNITS = 512.0          # a queue walk holds at least this much of each side (original units, along the route)
APPROACH_MOST = 2048.0          # ... looked for a validated point to start or end at up to this far
SAME_UNITS = route_stitch.SAME_UNITS        # two anchors this near are one point of the walk
QUEUE_KINDS = ('crossing', 'overlap')
EXPAND_LIMIT = 120000           # walker v2's nodes for one detour at most
STATUSES = ('drawn', 'alternate', 'generated', 'awaiting a walk', 'failed', 'selected')
VERDICTS = ('offline-checked', 'unknown', 'failed offline')
QUEUE_FIELDS = ('id', 'index_id', 'file', 'contact', 'kind', 'direction', 'verdict', 'replay', 'waiting_on', 'why')
QUEUE_LIST = waypoint_index.QUEUE_MARK      # the list that marks the folder a generated one
CELL = 8192.0


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def walk_length(points):
    return sum(dist(a, b) for a, b in zip(points, points[1:]))


# ---------------------------------------------------------------------------------------------------- the evidence
class Walked:
    """The walked evidence of SPANS_DOC (route_spans.py): per route the legs walked in each sense and grade, the
    points validated walks reached, and the validated samples (for the nearest-to-a-validated-span order)."""

    def __init__(self, spans_doc=None):
        self.legs, self.good, self.samples = {}, {}, []
        for w in (spans_doc or {}).get('walks', []):
            for sp in w.get('spans', []):
                lo, hi = sorted((sp['from'], sp['to']))
                sense = sp.get('direction', 'forward')
                for k in range(lo, hi):
                    self.legs.setdefault((w['route'], k, sense), set()).add(sp['grade'])
                if sp['grade'] == 'validated':
                    self.good.setdefault((w['route'], sense), set()).update((sp['from'], sp['to']))
                    self.samples += [tuple(p) for p in sp.get('path', [])]
        self.buckets = route_stitch.Buckets(route_stitch.BUCKET)
        for k, p in enumerate(self.samples):
            self.buckets.add(k, p, p, 0.0)

    def leg(self, route, k, sense):
        """'walked' (a validated span), 'assisted' (assisted walks only) or 'drawn' (none) for leg K (point K to K+1)
        of ROUTE walked in SENSE."""
        grades = self.legs.get((route, k, sense), set())
        return 'walked' if 'validated' in grades else 'assisted' if 'assisted' in grades else 'drawn'

    def nearest(self, p, most=8 * route_stitch.BUCKET):
        """The level distance from P to the nearest validated sample (None: none within MOST)."""
        best, r = None, route_stitch.BUCKET
        while r <= most and best is None:
            for k in self.buckets.near((p[0] - r, p[1] - r), (p[0] + r, p[1] + r)):
                d = dist(p, self.samples[k])
                if d <= r and (best is None or d < best):
                    best = d
            r *= 2
        return best


# ---------------------------------------------------------------------------------------------------- a walk
def anchor_pos(at):
    """The anchor's place along its route: point K is K, leg K at share T is K + T (points numbered from 1)."""
    return float(at['point']) if 'point' in at else at['leg'] + at['share']


def sense_of(at, n, role):
    """The sense the route of an anchor AT (N points) is walked in: ROLE 'in' leads to it, 'out' leaves it."""
    pos = anchor_pos(at)
    if role == 'in':
        return 'reverse' if pos <= 1.0 else 'forward'
    return 'reverse' if pos >= n else 'forward'


def side(route, at, role, sense, walked):
    """The point numbers of ROUTE on one side of the anchor AT in walking order (ROLE 'in': up to it; 'out': on from
    it), at least APPROACH_UNITS of it where the route has them, to the first point a validated span of SENSE reached
    within APPROACH_MOST (else the first past APPROACH_UNITS): ([numbers], 'validated' or 'drawn only')."""
    pts, pos = route['points'], anchor_pos(at)
    n = len(pts)
    ahead = (role == 'out') == (sense == 'forward')     # the numbers away from the anchor grow
    order = [m for m in range(1, n + 1) if (m > pos + 1e-9 if ahead else m < pos - 1e-9)]
    order = order if ahead else order[::-1]
    here = route_stitch.lerp(pts[int(pos) - 1], pts[min(n, int(pos) + 1) - 1], pos - int(pos)) \
        if pos < n else pts[-1]
    good = walked.good.get((route['id'], sense), set())
    acc, prev, out, first_far = 0.0, here, [], None
    for m in order:
        acc += dist(prev, pts[m - 1])
        prev = pts[m - 1]
        out.append(m)
        if acc >= APPROACH_UNITS:
            if first_far is None:
                first_far = len(out)
            if m in good:
                break
            if acc >= APPROACH_MOST:
                out = out[:first_far]
                break
    else:
        if first_far is not None and (not out or out[-1] not in good):
            out = out[:first_far]
    end = 'validated' if out and out[-1] in good else 'drawn only'
    return (out if role == 'out' else out[::-1]), end


def ground_z(anchor):
    """The ground's height under an anchor (original units): a walked origin less route_stitch.WALKED_ABOVE_DRAWN."""
    if anchor.get('z_from') == 'walked':
        return anchor['z'] - route_stitch.WALKED_ABOVE_DRAWN
    return anchor['point'][2]


def walked_place(anchor):
    """The player's walked place at an anchor (its span sample, the ground under it) or None."""
    s = (anchor.get('evidence') or {}).get('sample')
    if not s:
        return None
    at = s['at']
    return (float(at[0]), float(at[1]), float(at[2]) - route_stitch.WALKED_ABOVE_DRAWN)


def build_walk(routes, c, a_key, b_key, walked):
    """The walk of contact C's direction from its anchor A_KEY's route to B_KEY's: {points: [[x y z]], marks: [what
    each point is], stretches: [{from, to, label}], senses, ends, units}; the label of a stretch 'walked', 'assisted',
    'drawn' (a leg of a route by its walked evidence in its sense), 'junction' (touching the contact) or 'join' (the
    contact's two anchors)."""
    a, b = c[a_key], c[b_key]
    ra, rb = routes[a['route']], routes[b['route']]
    sa, sb = sense_of(a['at'], len(ra['points']), 'in'), sense_of(b['at'], len(rb['points']), 'out')
    ins, in_end = side(ra, a['at'], 'in', sa, walked)
    outs, out_end = side(rb, b['at'], 'out', sb, walked)
    xa = [a['point'][0], a['point'][1], ground_z(a)]
    xb = [b['point'][0], b['point'][1], ground_z(b)]
    one = dist(xa, xb) <= SAME_UNITS
    # side() leaves the anchors out: each is a point of its own (a point anchor at the route's own point)
    pts = [list(ra['points'][m - 1]) for m in ins] + [xa]
    marks = ['%s point %d' % (ra['id'], m) for m in ins] + [
        'the contact' if one else 'the contact (%s)' % route_stitch.at_words(a)]
    nums = [(ra['id'], m, sa) for m in ins] + [None]
    contact_in = len(pts) - 1
    if not one:
        pts.append(xb)
        marks.append('the contact (%s)' % route_stitch.at_words(b))
        nums.append(None)
    for m in outs:
        pts.append(list(rb['points'][m - 1]))
        marks.append('%s point %d' % (rb['id'], m))
        nums.append((rb['id'], m, sb))
    stretches = []
    contact_ks = {k for k, mk in enumerate(marks) if mk.startswith('the contact')}
    contact_out = max(contact_ks)
    for k in range(len(pts) - 1):
        p, q = nums[k], nums[k + 1]
        row = {'from': k, 'to': k + 1}
        if p and q and p[0] == q[0] and abs(p[1] - q[1]) == 1 and k not in contact_ks and k + 1 not in contact_ks:
            row['label'] = walked.leg(p[0], min(p[1], q[1]), p[2])
        elif not one and (k in contact_ks and k + 1 in contact_ks):
            row['label'] = 'join'
        elif k + 1 == contact_in and p:
            # the piece of the incoming route's leg up to the contact: walked when that leg was, in this sense
            leg = walked.leg(p[0], p[1] if p[2] == 'forward' else p[1] - 1, p[2])
            row['label'] = 'walked' if leg == 'walked' else 'junction'
        else:
            row['label'] = 'junction'
            if k == contact_out and q:   # the turn onto the outgoing route: a piece of its leg on from the contact
                row['on_walked'] = walked.leg(q[0], q[1] - 1 if q[2] == 'forward' else q[1], q[2]) == 'walked'
        stretches.append(row)
    return {'points': pts, 'marks': marks, 'stretches': stretches, 'senses': {ra['id']: sa, rb['id']: sb},
            'ends': {'in': in_end, 'out': out_end}, 'units': round(walk_length(pts), 1),
            'walked_place': walked_place(a), 'contact_in': contact_in}


# ---------------------------------------------------------------------------------------------------- the checks
class Watched:
    """A traced scene (walk_route.Baked) whose places with no baked frame read as no land (floor) and as a wall named
    'unloaded' (trace), each counted in MISSING: a stretch over them is UNKNOWN."""
    UNLOADED = 'unloaded'

    def __init__(self, scene):
        self.inner, self.missing = scene, 0

    def floor(self, point, drop):
        try:
            return self.inner.floor(point, drop)
        except SystemExit:
            self.missing += 1
            return {'point': list(point), 'status': 'unsupported'}

    def trace(self, start, end):
        try:
            return self.inner.trace(start, end)
        except SystemExit:
            self.missing += 1
            return {'fraction': 0.0, 'normal': (0.0, 0.0, 1.0), 'reference': self.UNLOADED}


class Checker:
    """The offline checks of a walk's stretches on SCENE (Watched round it), LAND (walk_route.MasterLand or a
    function), LINKS (the path grid links, walk_route.read_master) and GRIDS (its grids_out), REPLAY (a Replay or
    None)."""

    def __init__(self, scene, land, links=(), grids=None, replay=None, lattice=None, margin=None):
        import walk_route as W
        self.W, self.scene, self.land = W, Watched(scene), land
        self.links, self.grids, self.replay = list(links), grids or {}, replay
        self.lattice = lattice or W.LATTICE
        self.margin = W.MARGIN if margin is None else margin

    def ground(self, points):
        W = self.W
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        box = (min(xs) - self.margin, min(ys) - self.margin, max(xs) + self.margin, max(ys) + self.margin)
        g = W.Ground(self.scene, self.land, box, self.lattice, levels=True)
        grid = {}
        for p, q in self.links:
            i, j = g.index(*p[:2]), g.index(*q[:2])
            if g.inside(i) and g.inside(j):
                cols = W.line_nodes(i, j)[0]
                for k, col in enumerate(cols):
                    grid.setdefault(col, []).append(p[2] + (q[2] - p[2]) * k / max(1, len(cols) - 1))
        return g, grid

    def plan(self, g, grid, p, q):
        return self.W.Plan(g, tuple(p[:2]), tuple(q[:2]), None, grid, escape=self.lattice,
                           start_radius=2 * self.lattice, start_z=p[2], goal_z=q[2], walker='v2')

    def node(self, g, plan, p):
        """The node stood on nearest P (within two lattice steps, its floor nearest P's ground), or None."""
        got = plan._around(p[:2], 2 * self.lattice, p[2])
        return min(got, key=lambda t: t[1])[0] if got else None

    def stretch(self, g, grid, p, q):
        """{check: straight / detour / no way / unknown, why, added: [generated points], length, stops, near}"""
        W, before = self.W, self.scene.missing
        plan = self.plan(g, grid, p, q)
        na, nb = self.node(g, plan, p), self.node(g, plan, q)
        out = {'length': round(dist(p, q), 1), 'added': []}
        if na is None or nb is None:
            col = g.index(*(p if na is None else q)[:2])
            status = g.node(col)[0]
            unknown = status in W.UNKNOWN_WHY or self.scene.missing > before
            out.update(check='unknown' if unknown else 'no way',
                       why='no ground stood on within %d of the %s (%s)' % (
                           2 * self.lattice, 'start' if na is None else 'end', status))
            return out
        line, corners = g.line(na, nb)
        bad = sorted({g.node(n)[0] for n in list(line) + list(corners) if g.node(n)[0] in W.UNKNOWN_WHY})
        rows = plan.judge([na, nb])
        stops, near, swum = rows[0][2], rows[0][3], rows[0][4]
        out.update(stops=stops, near=near)
        if stops == 0 and swum == 0 and not bad and self.scene.missing == before:
            out.update(check='straight', why='the straight line is walked (%d nodes, %d next to a blocked one)' % (
                len(line), near))
            return out
        blockers = sorted({str(g.edge(x, y)) for x, y in zip(line, line[1:]) if g.edge(x, y) is not None})
        nodes = plan.way(EXPAND_LIMIT)
        if nodes is None:
            unknown = bool(bad) or self.scene.missing > before
            out.update(check='unknown' if unknown else 'no way',
                       why='%s; the straight line stops at %s%s' % (
                           plan.why, ', '.join(blockers[:4]) or 'a node not stood on',
                           '; ground not read: %s' % ', '.join(bad) if bad else ''))
            return out
        kept = plan.thin(nodes)
        split, cut, left = W.engine_split(plan, kept, self.grids, set(nodes))
        m = plan.measure(split)
        pts = [[round(v, 1) for v in (*g.at(n), g.feet(n))] for n in split]
        out.update(check='detour', added=pts[1:-1], units=round(m['length'], 1),
                   why='the straight line stops at %s; walker v2\'s way, %d points, %.0f units, room least %.0f%s' % (
                       ', '.join(blockers[:4]) or 'a node not stood on', len(split), m['length'],
                       m['room_min'] or 0.0, '; the engine would still detour on %d stretch(es)' % len(left)
                       if left else ''))
        if self.scene.missing > before and out['check'] == 'detour':
            out['why'] += '; ground not read on the way'
            out['check'] = 'unknown'
        return out

    def walk(self, walk, replay=False):
        """Check WALK (build_walk) in place: each stretch that is not 'walked' gets its check (and its replay); the
        generated points go into the walk; its verdict."""
        g, grid = self.ground(walk['points'])
        pts, marks, done, wp = walk['points'], walk['marks'], [], walk.get('walked_place')
        new_pts, new_marks = [pts[0]], [marks[0]]
        for s in walk['stretches']:
            p, q = pts[s['from']], pts[s['to']]
            row = dict(s, from_mark=marks[s['from']], to_mark=marks[s['to']],
                       ends=[[round(v, 1) for v in p], [round(v, 1) for v in q]])
            if s['label'] == 'walked':
                row['check'] = 'walked'
            else:
                start = p
                if wp is not None and s['from'] == walk['contact_in']:
                    start, row['from_place'] = list(wp), 'walked'
                elif s['label'] in ('junction', 'join'):
                    row['from_place'] = 'drawn'
                row.update(self.stretch(g, grid, start, q))
                if row.get('on_walked') and row['check'] == 'no way':
                    row['check'] = 'contradicted'
                    row['why'] = 'a validated walk passed this leg, the collision model has no way: ' + row['why']
                for x in row['added']:
                    new_pts.append(x)
                    new_marks.append('generated')
            new_pts.append(q)
            new_marks.append(marks[s['to']])
            done.append(row)
        walk['points'], walk['marks'], walk['stretches'] = new_pts, new_marks, done
        if replay and self.replay is not None:
            self.replay_walk(walk)
        walk['verdict'] = verdict(walk)
        return walk

    def replay_walk(self, walk):
        """The engine's local route search over each stretch of WALK that was checked (not 'walked'): its own result
        on the stretch row ({reached, plans, probes, ...})."""
        pts, k, rows = walk['points'], 0, []
        for s in walk['stretches']:
            n = 1 + len(s.get('added', []))
            if s['check'] != 'walked':
                legs = []
                for j in range(n):
                    legs.append(self.replay.stretch(pts[k + j], pts[k + j + 1]))
                s['replay'] = combine(legs)
                if s.get('on_walked') and s['replay']['result'] == 'not reached':
                    s['replay']['result'] = 'contradicted'
            k += n
            rows.append(s)
        walk['replayed'] = True

    def control(self, walk):
        """The control of the model: each 'walked' stretch of WALK (a validated walk passed it) checked offline too;
        walk['controls'] {checked, no way}; walk['model_disagrees'] when the model has no way on one of them (its other
        failures on this walk are then no evidence)."""
        g, grid = self.ground(walk['points'])
        n = bad = 0
        for s in walk['stretches']:
            if s['check'] != 'walked':
                continue
            got = self.stretch(g, grid, s['ends'][0], s['ends'][1])
            s['control'] = got['check']
            n += 1
            bad += got['check'] == 'no way'
        walk['controls'] = {'checked': n, 'no way': bad}
        walk['model_disagrees'] = bad > 0


def combine(legs):
    """One replay result of the stretch's pieces LEGS."""
    if any(x['result'] == 'not reached' for x in legs):
        res = 'not reached'
    elif any(x['result'] == 'unknown' for x in legs):
        res = 'unknown'
    else:
        res = 'reached'
    bad = next((x for x in legs if x['result'] != 'reached'), None)
    return {'result': res, 'plans': sum(x['plans'] for x in legs), 'probes': sum(x['probes'] for x in legs),
            'frames': sum(x['frames'] for x in legs), 'why': bad['why'] if bad else ''}


def verdict(walk):
    """'failed offline', 'unknown' or 'offline-checked' of a checked WALK: a failure where the model disagrees with a
    validated walk (a stretch 'contradicted', or a control with no way on the same walk) is unknown, never failed."""
    checks = [s['check'] for s in walk['stretches']]
    replays = [s['replay']['result'] for s in walk['stretches'] if s.get('replay')]
    if 'no way' in checks or 'not reached' in replays:
        return 'unknown' if walk.get('model_disagrees') else 'failed offline'
    if {'unknown', 'contradicted'} & (set(checks) | set(replays)):
        return 'unknown'
    return 'offline-checked'


class Replay:
    """The engine's local route search (engine/aga/src/aw_localroute.c) over SCENE (walk_route.Baked or a traced scene
    in map units), built as tests/test_local_route_world.py builds it, the ground loaded RING (map units; None: that
    test's SEYDA_RING) round each plan's start."""

    def __init__(self, scene, ring=None):
        tests = str(ROOT / 'tests')
        if tests not in sys.path:
            sys.path.insert(0, tests)
        import test_local_route_world as L
        import walk_route as W
        from player_hull import MAXS, MINS
        self.L, self.W, self.mins = L, W, MINS
        # the library is compiled and loaded from here: the run's scratch folder, never the system temp (in the build
        # container /tmp is a small noexec tmpfs; tests/test_build_scratch.py)
        self.scratch = build_scratch.scratch_dir('route-replay-')
        self.lib = L.build(str(self.scratch.__enter__()))
        self.reach = max(1.2 * MAXS[0], reach_min())      # aw_pathfind_rules.c AW_RoutePointAt

        class World(L.World):
            def __init__(inner, scene, ring):
                inner.baked, inner.names, inner.probes = scene, {}, 0
                inner.ring, inner.centre, inner.missing = ring, (0.0, 0.0), 0

            def trace(inner, a, b):
                try:
                    return L.World.trace(inner, a, b)
                except SystemExit:
                    inner.missing += 1
                    raise
        self.world = World(scene, L.SEYDA_RING if ring is None else ring)

    def close(self):
        """The built library's folder let go (the library stays loaded)."""
        self.scratch.__exit__(None, None, None)

    def stand(self, p):
        """P (original units, ground) as the box's middle standing there (map units), or None."""
        S = self.W.SCALE
        x, y = p[0] * S, p[1] * S
        self.world.centre = (x, y)
        try:
            z = self.world.stand(x, y, p[2] * S - self.mins[2])
        except SystemExit:
            self.world.missing += 1
            return None
        return None if z is None else (x, y, z)

    def stretch(self, p, q):
        """{result: reached / not reached / unknown, plans, probes, frames, why} of the walk from P to Q."""
        before = self.world.missing
        a, b = self.stand(p), self.stand(q)
        if a is None or b is None:
            unknown = self.world.missing > before
            return {'result': 'unknown' if unknown else 'not reached', 'plans': 0, 'probes': 0, 'frames': 0,
                    'why': 'no place to stand at the %s' % ('start' if a is None else 'end')}
        out = []
        pl = self.L.Planner(self.lib, self.world, out)
        ok, end, met, way = pl.journey(a, b, self.reach, 'link')
        res = 'reached' if ok else 'unknown' if self.world.missing > before else 'not reached'
        names = sorted({self.world.name(m) for m in met if m >= 0})
        return {'result': res, 'plans': pl.plans, 'probes': pl.probes, 'frames': pl.frames,
                'why': '' if ok else 'ended at global %.0f %.0f, %.0f short; met %s' % (
                    end[0] / self.W.SCALE, end[1] / self.W.SCALE, dist(end, b) / self.W.SCALE,
                    ', '.join(names[:4]) or 'nothing')}


def reach_min(path=None):
    """AW_PF_REACH_MIN (map units) as engine/aga/src/aw_pathfind.h defines it."""
    text = Path(path or ROOT / 'engine' / 'aga' / 'src' / 'aw_pathfind.h').read_text(encoding='utf-8')
    return float(re.search(r'#define AW_PF_REACH_MIN ([0-9.]+)f', text).group(1))


# ---------------------------------------------------------------------------------------------------- the queue
def directions_of(c):
    """[(a key, b key, 'A>B')] of contact or gap C: both senses."""
    a, b = c['a']['route'], c['b']['route']
    return [('a', 'b', '%s>%s' % (a, b)), ('b', 'a', '%s>%s' % (b, a))]


def group_of(groups):
    return {r: k for k, g in enumerate(groups) for r in g}


def pick_gaps(gaps, groups):
    """The shortest gap per pair of groups, in the queue's order (a nearer stage first, then the gap that joins more
    routes, then the shorter)."""
    best = {}
    for g in gaps:
        key = tuple(sorted(g['groups']))
        if key not in best or g['units'] < best[key]['units']:
            best[key] = g
    return sorted(best.values(), key=lambda g: (g['stage'], -sum(len(groups[k]) for k in g['groups']), g['units']))


def drawn_only(c):
    return c.get('found_on') == 'drawn' and c['layer'] == 'one' and c['kind'] in QUEUE_KINDS and \
        'drawn only' in (c['a']['evidence']['source'], c['b']['evidence']['source'])


def checkable(c):
    return c['layer'] == 'one' and c['a'].get('kind') == 'route' and c['b'].get('kind') == 'route'


class Links:
    """The links of STITCH_DOC's contacts and gaps over ROUTES (route_network.load), WALKED (Walked), each direction
    built (build_walk) and checked (CHECKER, a Checker; None: not checked), the queue picked."""

    def __init__(self, routes, stitch_doc, walked, checker=None, replay='queue', waiting=None, only=None,
                 progress=None):
        self.routes = {r['id']: r for r in routes}
        self.doc, self.walked, self.checker = stitch_doc, walked, checker
        self.waiting, self.only, self.progress = dict(waiting or {}), set(only or ()), progress
        self.groups = stitch_doc.get('groups', [])
        self.links, self.queue, self.skipped = [], [], []
        gaps = [dict(g, kind='gap') for g in stitch_doc.get('gaps', [])]
        cands = [c for c in stitch_doc.get('contacts', []) if checkable(c)] + gaps
        if self.only:
            cands = [c for c in cands if c['id'] in self.only]
        # the walks, in the order of their place (the frames read once)
        cands.sort(key=lambda c: (math.floor(c['a']['point'][0] / CELL), math.floor(c['a']['point'][1] / CELL)))
        by_id = {}
        for n, c in enumerate(cands):
            near = walked.nearest(c['a']['point'])
            built = [(build_walk(self.routes, c, ak, bk, walked), words) for ak, bk, words in directions_of(c)]
            built.sort(key=lambda t: list(t[0]['senses'].values()).count('reverse'))   # the drawn senses first
            for walk, words in built:
                link = {'contact': c['id'], 'kind': c['kind'], 'direction': words, 'units': c['units'],
                        'layer': c['layer'], 'found_on': c.get('found_on', 'drawn'), 'near_validated':
                        None if near is None else round(near, 1), 'walk': walk,
                        'evidence': {k: c[k]['evidence']['walked'] for k in ('a', 'b')},
                        'waiting_on': self.waiting.get(c['id'], '')}
                if c['kind'] == 'gap':
                    link['groups'] = c['groups']
                    link['stage'] = c['stage']
                if checker is not None:
                    checker.walk(walk, replay=replay == 'all')
                else:
                    for s in walk['stretches']:
                        s['check'] = 'walked' if s['label'] == 'walked' else 'unchecked'
                    walk['verdict'] = 'unchecked'
                self.links.append(link)
                by_id.setdefault(c['id'], []).append(link)
            if progress:
                progress('%d of %d: %s %s, %s' % (n + 1, len(cands), c['kind'], c['id'], ' '.join(
                    '%s %s' % (x['direction'], x['walk']['verdict']) for x in by_id[c['id']])))
        # the queue: the gaps, then the drawn-only crossings and overlaps (per direction the nearest a validated
        # span that passes: its replay run now, the next one tried when it fails)
        order = []
        for g in pick_gaps(gaps, self.groups):
            for link in by_id.get(g['id'], []):
                self._replay(link, replay)
                order.append(link)
        per = {}
        for c in cands:
            if c['kind'] != 'gap' and drawn_only(c):
                for link in by_id[c['id']]:
                    per.setdefault(link['direction'], []).append(link)
        picks = []
        for key in sorted(per):
            for link in sorted(per[key], key=lambda x: (math.inf if x['near_validated'] is None else
                                                        x['near_validated'], x['contact'])):
                if link['walk']['verdict'] != 'failed offline':
                    self._replay(link, replay)
                if link['walk']['verdict'] == 'failed offline':
                    self.skipped.append(link)
                    continue
                picks.append(link)
                break
        order += sorted(picks, key=lambda x: (math.inf if x['near_validated'] is None else x['near_validated'],
                                              x['contact'], x['direction']))
        # then the connectors the verified graph still needs (route_stitch's verified needed) where the queue walks
        # nothing yet between those two routes in that direction: queued whatever their offline verdict, as the gaps
        queued = {x['direction'] for x in order}
        ver = stitch_doc.get('verified') or {}
        vgaps = {g['id']: g for g in ver.get('gaps', [])}
        self.unbuilt = []
        for gid in ver.get('needed', []):
            g = vgaps.get(gid)
            got = by_id.get((g or {}).get('contact') or gid, [])
            if g is not None and not got:
                self.unbuilt.append(gid)
            for link in got:
                if link['direction'] in queued:
                    continue
                link['needed'] = gid
                self._replay(link, replay)
                order.append(link)
                queued.add(link['direction'])
        self.queue = order
        for k, link in enumerate(self.queue, 1):
            # q001 ... in the queue list and the links file; in the folder's index an id of the range reserved for
            # generated folders, so a walk of a link is never credited to a route of the map
            link['queue'], link['index_id'] = 'q%03d' % k, waypoint_index.reserved_id(k)

    def _replay(self, link, mode):
        """The control of the model on LINK's walked stretches and the replay of its checked ones (mode 'queue'), once;
        its verdict again."""
        w = link['walk']
        if self.checker is None or w.get('controls'):
            return
        self.checker.control(w)
        if self.checker.replay is not None and mode == 'queue' and not w.get('replayed'):
            self.checker.replay_walk(w)
        w['verdict'] = verdict(w)
        if self.progress:
            self.progress('replay %s %s: %s (%s; controls %d, %d with no way)' % (
                link['contact'], link['direction'], w['verdict'], replay_words(w), w['controls']['checked'],
                w['controls']['no way']))

    # -------------------------------------------------------------------------------------------- the outputs
    def write_queue(self, folder):
        """The queue's waypoint files, index.txt and queue.txt in FOLDER: [(id, file)]."""
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        index, rows, done = [waypoint_index.HEADER], ['# ' + '\t'.join(QUEUE_FIELDS)], []
        for link in self.queue:
            w = link['walk']
            a, b = link['direction'].split('>')
            stem = ('q%s_%s_%s' % (link['queue'][1:], a, b))[:waypoint_index.STEM_MAX]
            name = stem + waypoint_index.EXT
            title = 'Link %s to %s (%s %s)' % (a, b, link['kind'], link['contact'])
            why = why_words(link)
            head = ['# route_links.py: a link to walk, %s %s, %s; %s' % (link['kind'], link['contact'],
                                                                        link['direction'], w['verdict']),
                    '# its start is a point the walks reached' if w['ends']['in'] == 'validated' else
                    '# its start: no validated point within %d units (drawn only)' % APPROACH_MOST]
            if link['waiting_on']:
                head.append('# waiting on %s' % link['waiting_on'])
            text = map_paths.awpoint_text([[round(v) for v in p] for p in w['points']], title=title, head=head,
                                          point_comments=list(w['marks']))
            awpoint.read(text.encode('ascii'))              # as the game reads it (route_walks.py batch does too)
            (folder / name).write_text(text, encoding='ascii', newline='\n')
            first, last = w['marks'][0], w['marks'][-1]
            index.append(waypoint_index.line_of({
                'id': link['index_id'], 'file': name, 'title': title[:80], 'from': first[:64], 'to': last[:64],
                'replaces': '', 'description': ('%s %s %s: %s' % (link['queue'], link['contact'], link['direction'],
                                                                 why))[:256]}))
            rows.append('\t'.join(str(x) for x in (
                link['queue'], link['index_id'], name, link['contact'], link['kind'], link['direction'], w['verdict'],
                replay_words(w), link['waiting_on'] or '-', why)))
            done.append((link['queue'], name))
        (folder / QUEUE_LIST).write_text('\n'.join(rows) + '\n', encoding='utf-8', newline='\n')
        (folder / waypoint_index.INDEX).write_text('\n'.join(index) + '\n', encoding='utf-8', newline='\n')
        problems = waypoint_index.check(folder)
        if problems:
            raise ValueError('the queue folder\'s index: %s' % '; '.join(problems))
        return done

    def overlay(self, queue_folder=None):
        """The Map overlay's rows: [{status, kind, id, line, ...}] (STATUSES)."""
        walks = {}
        if queue_folder is not None:
            walks = route_checks.read_walks(queue_folder)[0]
        rows = [{'status': 'drawn', 'kind': 'route', 'id': r['id'], 'line': [p[:3] for p in r['points']]}
                for r in self.routes.values()]
        queued = {id(x) for x in self.queue}
        for link in self.links:
            w = link['walk']
            result = None
            if id(link) in queued and walks.get(link['index_id']):
                result = walks[link['index_id']][-1]['result']
            if result == 'passed':
                status = 'selected'
            elif result == 'failed' or w['verdict'] == 'failed offline':
                status = 'failed'
            elif id(link) in queued:
                status = 'awaiting a walk'
            else:
                status = 'alternate'
            rows.append({'status': status, 'kind': link['kind'], 'id': '%s:%s' % (link['contact'],
                                                                                 link['direction']),
                         'queue': link.get('queue'), 'verdict': w['verdict'], 'line': w['points']})
            run, k = [], 0
            for p, mk in zip(w['points'], w['marks']):
                if mk == 'generated':
                    run.append(p)
                elif run:
                    rows.append({'status': 'generated', 'kind': 'detour', 'id': '%s:%s:%d' % (
                        link['contact'], link['direction'], k), 'line': [prev] + run + [p]})
                    run, k = [], k + 1
                prev = p
        return rows

    def missing(self, regions=None):
        """The connections no gap makes: the shortest set of them that joins every group (Kruskal over the groups
        joined by the gaps), each with its two nearest points and their places."""
        groups = self.groups
        parent = list(range(len(groups)))

        def root(k):
            while parent[k] != k:
                parent[k] = parent[parent[k]]
                k = parent[k]
            return k
        for g in self.doc.get('gaps', []):
            x, y = root(g['groups'][0]), root(g['groups'][1])
            parent[x] = y
        comps = {}
        for k in range(len(groups)):
            comps.setdefault(root(k), []).append(k)
        comps = list(comps.values())
        pts = {k: [(r, m + 1, p) for r in groups[k] if r in self.routes
                   for m, p in enumerate(self.routes[r]['points'])] for k in range(len(groups))}
        edges = []
        for i in range(len(comps)):
            for j in range(i + 1, len(comps)):
                best = None
                for gi in comps[i]:
                    for gj in comps[j]:
                        for ra, ma, pa in pts[gi]:
                            for rb, mb, pb in pts[gj]:
                                d = (pa[0] - pb[0]) ** 2 + (pa[1] - pb[1]) ** 2
                                if best is None or d < best[0]:
                                    best = (d, (gi, ra, ma, pa), (gj, rb, mb, pb))
                if best:
                    edges.append((math.sqrt(best[0]), i, j, best[1], best[2]))
        cp = list(range(len(comps)))

        def croot(k):
            while cp[k] != k:
                k = cp[k]
            return k
        out = []
        for d, i, j, a, b in sorted(edges, key=lambda e: e[0]):
            if croot(i) == croot(j):
                continue
            cp[croot(i)] = croot(j)
            out.append({'units': round(d, 1), 'groups': [a[0], b[0]], 'a': self._place(a, regions),
                        'b': self._place(b, regions)})
        return out

    def _place(self, x, regions):
        g, r, m, p = x
        cell = (math.floor(p[0] / CELL), math.floor(p[1] / CELL))
        route = self.routes[r]
        return {'group': g, 'route': r, 'point': m, 'at': [round(v) for v in p[:3]], 'cell': list(cell),
                'region': (regions or {}).get(cell, ''), 'title': route['title'], 'where': route.get('where')}

    def other_layer(self):
        return [{'id': c['id'], 'kind': c['kind'], 'a': {'route': c['a']['route'], 'at': c['a']['at'],
                                                         'point': [round(v) for v in c['a']['point'][:2]],
                                                         'z': round(c['a']['z'])},
                 'b': {'route': c['b']['route'], 'at': c['b']['at'], 'z': round(c['b']['z'])},
                 'rise': c['rise']} for c in self.doc.get('contacts', []) if c['layer'] != 'one']

    def to_json(self, regions=None, queue_folder=None):
        counts = {}
        for link in self.links:
            counts.setdefault(link['walk']['verdict'], 0)
            counts[link['walk']['verdict']] += 1
        return {'format': FORMAT, 'approach_units': APPROACH_UNITS, 'approach_most': APPROACH_MOST,
                'groups': self.groups, 'counts': counts, 'links': self.links,
                'queue': [{'id': x['queue'], 'index_id': x['index_id'], 'contact': x['contact'],
                           'direction': x['direction'], 'needed': x.get('needed'),
                           'verdict': x['walk']['verdict'], 'waiting_on': x['waiting_on']} for x in self.queue],
                'not_queued_failed': ['%s:%s' % (x['contact'], x['direction']) for x in self.skipped],
                'needed_unbuilt': self.unbuilt,
                'missing': self.missing(regions), 'other_layer': self.other_layer(),
                'overlay': self.overlay(queue_folder)}


def why_words(link):
    w = link['walk']
    checked = [s for s in w['stretches'] if s['check'] != 'walked']
    words = '%s; %d of %d stretches checked (%s)' % (
        w['verdict'], len(checked), len(w['stretches']),
        ', '.join('%s %s' % (s['label'], s['check']) for s in checked) or 'all walked')
    if link['kind'] == 'gap':
        words = 'joins groups %d and %d, %.0f apart; ' % (link['groups'][0], link['groups'][1], link['units']) + words
    elif link.get('needed'):
        words = 'a connector the walks have not shown (verified gap %s); ' % link['needed'] + words
    elif link['near_validated'] is not None:
        words = '%.0f from a validated span; ' % link['near_validated'] + words
    return words


def replay_words(w):
    got = [s['replay']['result'] for s in w['stretches'] if s.get('replay')]
    if not got:
        return '-'
    words = '%d reached, %d not, %d unknown' % (got.count('reached'), got.count('not reached'), got.count('unknown'))
    return words + (', %d contradicted' % got.count('contradicted') if 'contradicted' in got else '')


def report_lines(lk, missing=None, other=None):
    out = ['# route_links.py: %d routes in %d groups; %d directions of %d contacts and gaps; %d queued' % (
        len(lk.routes), len(lk.groups), len(lk.links), len({x['contact'] for x in lk.links}), len(lk.queue))]
    by = {}
    for x in lk.links:
        by.setdefault((x['kind'], x['walk']['verdict']), 0)
        by[(x['kind'], x['walk']['verdict'])] += 1
    out.append('verdicts by kind (directions): ' + '; '.join('%s %s %d' % (k, v, n)
                                                               for (k, v), n in sorted(by.items())))
    ctl = [x['walk'].get('controls') for x in lk.queue if x['walk'].get('controls')]
    if ctl:
        out.append('the model\'s control: %d stretches of the queued walks a validated walk passed, checked offline '
                   'too; %d with no way (on those walks the model\'s failures are no evidence)' % (
                       sum(c['checked'] for c in ctl), sum(c['no way'] for c in ctl)))
    if getattr(lk, 'unbuilt', None):
        out.append('connectors the verified graph needs that no contact or gap here builds: %s' % ' '.join(lk.unbuilt))
    for k, g in enumerate(lk.groups):
        out.append('group %d: %d routes: %s' % (k, len(g), ' '.join(g)))
    out.append('')
    out.append('THE QUEUE (walk in this order; a walk validates a link, nothing here does):')
    for x in lk.queue:
        w = x['walk']
        out.append('  %s %s %s %s: %s; %d points, %.0f units; start %s, end %s%s%s' % (
            x['queue'], x['kind'], x['contact'], x['direction'], w['verdict'], len(w['points']), w['units'],
            w['ends']['in'], w['ends']['out'], '; NEEDED by the verified graph (%s)' % x['needed']
            if x.get('needed') else '', '; WAITING ON %s' % x['waiting_on'] if x['waiting_on'] else ''))
        for s in w['stretches']:
            if s['check'] == 'walked':
                continue
            rp = s.get('replay')
            out.append('      %s, %s to %s: %s%s: %s%s' % (
                s['label'], s.get('from_mark', s['from']), s.get('to_mark', s['to']), s['check'],
                ' (from the %s place)' % s['from_place'] if s.get('from_place') else '', s.get('why', ''),
                '; replay %s, %d plans, %d probes%s' % (rp['result'], rp['plans'], rp['probes'],
                                                         ', ' + rp['why'] if rp['why'] else '') if rp else ''))
    if lk.skipped:
        out.append('')
        out.append('NOT QUEUED, FAILED OFFLINE:')
        for x in lk.skipped:
            bad = [s for s in x['walk']['stretches'] if s['check'] == 'no way' or
                   (s.get('replay') or {}).get('result') == 'not reached']
            out.append('  %s %s %s: %s' % (x['kind'], x['contact'], x['direction'], '; '.join(
                '%s: %s' % (s['label'], s.get('why') if s['check'] == 'no way' else s['replay']['why'])
                for s in bad[:2])))
    if missing is not None:
        out.append('')
        out.append('MISSING CONNECTIONS (no gap joins these groups; no route is made for them):')
        for m in missing:
            out.append('  groups %d and %d, %.0f apart: %s point %d at %s (cell %d,%d%s) and %s point %d at %s '
                       '(cell %d,%d%s)' % (
                           m['groups'][0], m['groups'][1], m['units'], m['a']['route'], m['a']['point'],
                           ' '.join(str(v) for v in m['a']['at']), m['a']['cell'][0], m['a']['cell'][1],
                           ', ' + m['a']['region'] if m['a']['region'] else '', m['b']['route'], m['b']['point'],
                           ' '.join(str(v) for v in m['b']['at']), m['b']['cell'][0], m['b']['cell'][1],
                           ', ' + m['b']['region'] if m['b']['region'] else ''))
    if other is not None:
        out.append('')
        out.append('ON ANOTHER LAYER (one over the other: never joined):')
        for o in other:
            out.append('  %s %s: %s at z %d, %s at z %d, %d apart in height' % (
                o['id'], o['kind'], route_stitch.at_words(o['a']), o['a']['z'], route_stitch.at_words(o['b']),
                o['b']['z'], o['rise']))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('saved')
    ap.add_argument('--stitch', required=True)
    ap.add_argument('--spans', required=True)
    ap.add_argument('--world', help='a build run folder or its chim-world (none: the walks built, not checked)')
    ap.add_argument('--data-files', help='the game\'s data files (the land and the path grids)')
    ap.add_argument('--queue', help='write the queue\'s waypoint files, index.txt and %s here' % QUEUE_LIST)
    ap.add_argument('--out', help='write the links (format %s) here' % FORMAT)
    ap.add_argument('--replay', choices=('queue', 'all', 'none'), default='queue')
    ap.add_argument('--waiting', action='append', default=[], metavar='CONTACT=ITEM')
    ap.add_argument('--only', action='append', default=[], metavar='CONTACT')
    a = ap.parse_args(argv)
    try:
        routes, _, problems = route_network.load(a.saved)
        stitch_doc = json.loads(Path(a.stitch).read_text(encoding='utf-8'))
        spans_doc = json.loads(Path(a.spans).read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        print('route_links: %s' % error, file=sys.stderr)
        return 2
    if stitch_doc.get('format') != route_stitch.FORMAT:
        print('route_links: %s is no %s file' % (a.stitch, route_stitch.FORMAT), file=sys.stderr)
        return 2
    waiting = dict(w.split('=', 1) for w in a.waiting)
    checker, regions = None, {}
    if a.world:
        if not a.data_files:
            ap.error('--world needs --data-files (the land)')
        src = str(ROOT / 'src')                         # the package mwad, before tools/mwad.py
        if src in sys.path:
            sys.path.remove(src)
        sys.path.insert(0, src)
        import walk_route as W
        from mwad.paths import resolve_data_files
        pts = [p for r in routes for p in r['points']]
        box = (min(p[0] for p in pts) - W.MARGIN, min(p[1] for p in pts) - W.MARGIN,
               max(p[0] for p in pts) + W.MARGIN, max(p[1] for p in pts) + W.MARGIN)
        grids = {}
        land, links, regions, _, _ = W.read_master(resolve_data_files(a.data_files), box, grids_out=grids)
        baked = W.Baked(W.world_folder(a.world))
        replay = Replay(baked) if a.replay != 'none' else None
        checker = Checker(baked, land, links, grids, replay)
    lk = Links(routes, stitch_doc, Walked(spans_doc), checker, a.replay, waiting, a.only,
               progress=lambda s: print(s, file=sys.stderr, flush=True))
    if checker is not None and checker.replay is not None:
        checker.replay.close()
    if a.queue:
        lk.write_queue(a.queue)
    doc = lk.to_json(regions, a.queue)
    if a.out:
        Path(a.out).write_text(json.dumps(doc, indent=1) + '\n', encoding='utf-8', newline='\n')
    print('\n'.join(report_lines(lk, doc['missing'], doc['other_layer']) + ['# ' + p for p in problems]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
