# SPDX-License-Identifier: GPL-3.0-only
"""The werewolf's paws in first person while it sneaks with its claws put away
(WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74, v0.0.74; docs/THIRD_PERSON.md "The werewolf").
werewolf_parts.first_person_table adds these two stances to the werewolf's first-person table, progs/werewolf_1st.awsk.

How the original does it (OpenMW 0.51, read for the logic only, nothing copied):
- the first-person werewolf is drawn on its own first-person skeleton and keyframes (mwrender/actorutil.cpp
  getActorSkeleton 23-24, the wolfskin1st setting; mwrender/npcanimation.cpp updateNpcBase 501-534), with no rule of
  its own for the paws: what that animation holds decides where they are. With the claws put away its idle, walk and
  run hold them below the view; its sneak groups hold them in it;
- sneaking, the idle is 'idlesneak' (mwmechanics/character.cpp 2381-2382 and 256-257), played from its start to its
  stop and looped, on every bone (refreshIdleAnims 816-825), and started again from its start when a movement ends
  (refreshMovementAnims 641-646);
- moving, 'sneakforward', 'sneakback', 'sneakleft' or 'sneakright' by the movement (2300-2321: sideways only when the
  side movement is over twice the forward one, 2088), on every bone while nothing is readied (661), played from
  'start' through its lead-in and then looped between 'loop start' and 'loop stop' (752-753), from its start again for
  another group (705-708), at the speed over 33.5452 units a second, at most ten times (740-748, 2403-2408);
- the first-person camera is the skeleton's 'Camera' node at every frame (mwrender/camera.cpp
  calculateTrackedPosition 87-98, updateCamera 110-127, processViewChange 357-367). Over the sneak gaits that node
  moves by 10.8 to 13.9 units in the original's data, so each frame of these stances is seen from its own camera
  (OwnCamera), not from the stance's first frame as prepare_player_fp_parts.fp_table places a stance.

The table holds them as two stances after the lockpick's (the engine's 12 and 13, aw_hand_models.h
AW_HAND_WERE_SNEAK_STANCE), 56 frames: idlesneak's 8 over its loop, then per gait in SNEAK_GAITS' order the 4 of its
lead-in and the 8 of its loop. The engine plays them over the original's durations (SNEAK_IDLE, SNEAK_GAIT_SECONDS:
every gait's lead-in and loop 1.333 s, idlesneak 2.000 s in Bloodmoon's wolf/xskin.1st.kf); a rig that lacks a group,
or whose group lasts otherwise, is refused (sneak_times).

A module of its own so that only the werewolf's arms are baked again for it: the werewolf body's unit key carries the
import-time code of werewolf_parts (werewolf_parts.unit_code), which this leaves as it was."""

SNEAK_STANCES = ('sneak', 'sneakgait')
SNEAK_IDLE = ('idlesneak', 8, 2.0)                # (group, frames, seconds)
SNEAK_GAITS = ('sneakforward', 'sneakback', 'sneakleft', 'sneakright')
SNEAK_LEAD = 4                                    # a gait's frames from 'start' to 'loop start'
SNEAK_LOOP = 8                                    # and from 'loop start' to 'loop stop'
SNEAK_GAIT_SECONDS = 4 / 3                        # each of the two
SNEAK_SECONDS_SLACK = 0.005                       # the text keys' own precision (a thirtieth of a second, rounded)


def sneak_times(rig):
    """The sneak stances' 56 sample times on the first-person rig, in the table's order: idlesneak's SNEAK_IDLE frames
    from its start (its stop is its start again: a loop), then per gait of SNEAK_GAITS SNEAK_LEAD frames from 'start'
    to 'loop start' and SNEAK_LOOP from 'loop start' to 'loop stop'. A group the rig lacks, or one that does not last
    as long as the engine plays it, is refused (ValueError), never sampled otherwise."""
    import numpy as np
    events = rig.events

    def span(group, start, stop, seconds, count):
        a, b = events.get('%s: %s' % (group, start)), events.get('%s: %s' % (group, stop))
        if a is None or b is None or not np.isfinite([a, b]).all() or abs((b - a) - seconds) > SNEAK_SECONDS_SLACK:
            raise ValueError("WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74: the first-person werewolf's %s '%s' .. '%s' "
                             'is %s, not the %.3f s the engine plays it over' % (
                                 group, start, stop, 'missing' if a is None or b is None else '%.3f s' % (b - a),
                                 seconds))
        return [float(t) for t in np.linspace(a, b, count, endpoint=False)]
    group, count, seconds = SNEAK_IDLE
    times = span(group, 'start', 'stop', seconds, count)
    for gait in SNEAK_GAITS:
        times += span(gait, 'start', 'loop start', SNEAK_GAIT_SECONDS, SNEAK_LEAD)
        times += span(gait, 'loop start', 'loop stop', SNEAK_GAIT_SECONDS, SNEAK_LOOP)
    return times


class OwnCamera:
    """The first-person rig as prepare_player_fp_parts.fp_table reads it (parents, keys, events, pose), with the frames
    at the times FIRSTS names each seen from its own camera: fp_table puts a stance's root into the view of the camera
    at the stance's first time, and the original's camera is the 'Camera' node at every frame. At such a time every
    bone's world place is moved by the camera's travel from that frame back to the stance's first time (one
    translation for the whole skeleton), so each bone keeps its place on its parent and the stance's root lands in the
    view of that frame's own camera. FIRSTS: {time: the first time of its stance}; any other time is the rig's own."""

    def __init__(self, rig, firsts):
        import numpy as np
        import prepare_player_fp_parts as fp
        self.rig = rig
        self.parents, self.keys, self.events = rig.parents, rig.keys, rig.events
        self._shift = {float(t): np.asarray(fp.camera_at(rig, first), float) - np.asarray(fp.camera_at(rig, t), float)
                       for t, first in firsts.items()}

    def pose(self, t):
        import numpy as np
        world = self.rig.pose(t)
        shift = self._shift.get(float(t))
        if shift is None:
            return world

        def moved(name):
            m = np.array(world(name), float)
            m[3, :3] += shift
            return m
        return moved


def table_stances(rig, taken, frames):
    """[(stance, times)] of SNEAK_STANCES on RIG (FRAMES a stance) and the rig to give fp_table (OwnCamera). TAKEN: the
    times the table's other stances sample, which no sneak time may be (a time names one camera)."""
    sneak = sneak_times(rig)
    if set(sneak) & set(taken):
        raise ValueError('WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74: a sneak time is a hand-to-hand time too')
    stances = [(name, sneak[i * frames:(i + 1) * frames]) for i, name in enumerate(SNEAK_STANCES)]
    return stances, OwnCamera(rig, {t: times[0] for _, times in stances for t in times})


def report_text():
    """The bake report's words for these stances."""
    return 'then the sneak with the claws put away: %s on %s, each frame on its own camera' % (
        ', '.join(SNEAK_STANCES), ', '.join((SNEAK_IDLE[0],) + SNEAK_GAITS))
