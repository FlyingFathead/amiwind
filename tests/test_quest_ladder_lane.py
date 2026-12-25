# SPDX-License-Identifier: GPL-3.0-only
"""The quest ladder's verdict on a run in the assisted lane (MSQ-ASSISTED-LANE-75; tools/quest_ladder.py ASSISTED_LANE
and Verdict.lane_held).

dbg lane assisted makes a walk, a road point's walk, a flight or a STUCK walk that stops take the teleport, and its
goto or interact done line then says teleport-assisted and ends with the lane's words (engine/aga/src/aw_interact.c
lane_words). The lane is a second, quick pass beside the honest one, run to reach the rungs after a way that does not
walk yet: there a leg teleported where the walk is played (a road's walk_from legs, the walk to a speaker who greets
the player) holds its rung only as an intervention, named by its leg and teleport-assisted, and the run's result is
INTERVENED, never PASS. In the honest lane (and for a tp a macro asked for, the lane's words saying tp is the
teleport) the same leg still fails the road.
Up to v0.0.75-dev12 such a leg failed in either lane: the Ministry of Truth's ascent flight to Alvela Saram (reference
295994) and the opening's run to the Balmora signpost (reference 6130) read FAIL in the assisted pass.

Each case plays its rung's macro against the models of tests/quest_ladder_data.py, as the ladder's own modules do, in
both lanes."""
import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / p) for p in ('tests', 'tools', 'src')]
from quest_ladder_data import *  # noqa: E402,F401,F403 (the tables, models and helpers, whole)
import test_quest_ladder as tql  # noqa: E402
import test_quest_ladder_prophecies as tqp  # noqa: E402

# the lane's words at the end of a start or done line (aw_interact.c lane_words): where it falls back, and for a
# target it never falls back for (tp is the teleport itself; a room's point has no dbg tp form)
LANE = ', in the assisted lane (dbg lane: the teleport where the walk or flight stops)'
LANE_TP = ', in the assisted lane (dbg lane: tp is the teleport)'
ROAD_TP = 'dbg goto ref 6130 run path'   # the opening's leg 4, to the Balmora signpost, walk_from 1 of 9 legs


def in_lane(lines, words=LANE):
    """LINES as the assisted lane prints them: every goto or interact start and done line ends with the lane's words."""
    return [x + words if x.startswith(('goto: start: ', 'goto: done: ', 'interact: start: ', 'interact: done: '))
            else x for x in lines]


def held_leg(stage, leg, legs, needs='no capability named'):
    """The result line's words for a road leg the assisted lane teleported where the walk is played. MSQ-ASSISTED-LANE-75:
    the ladder names its unit inside one entry an evidence step since v0.0.75-rungmap (7786f0700: a rung is the main
    quest's chain's unit, one entry), on the v0.0.75-dev12 line since its merge 41916188a; these tests were written on a
    base before it and read "rung 2" there, and on the merged line (5a91bcfd0) the four cases below failed on that word
    alone. The words changed, not what the line says: the stage, the leg, the lane and the need."""
    return ('stage %s evidence step 2 by teleport (%s teleport-assisted in the assisted lane (dbg lane assisted) where the '
            'walk is played (%s); needs: %s)' % (stage, leg, legs, needs))


class RoadLegTests(unittest.TestCase):
    assertFails = tql.LadderTests.assertFails

    def test_an_assisted_road_leg_is_intervened_and_an_honest_one_fails(self):
        teleported = goto(6130, 'reached', 'teleport-assisted')
        v, line = judge(MadeRun(change={(ROAD_TP, 1): {'out': in_lane(teleported)}}).log())
        self.assertEqual(v.as_json()['result'], 'INTERVENED', '\n'.join(v.lines()))
        self.assertEqual(line, held_by([held_leg('road', 'leg 4', 'legs 1 to 9')], 'the road 9 legs, 8 without a '
                                       'teleport; items used played: armdagger (equip 1 chargen dagger)'))
        self.assertEqual([lg['lane'] for lg in v.legs], ['honest'] * 3 + ['assisted'] + ['honest'] * 5)
        detail = next(d for s, r, ok, d in v.report if (s, r) == ('road', 2))
        self.assertIn('INTERVENTION teleport (leg 4 teleport-assisted in the assisted lane', detail)
        # the honest lane: the same teleport (a tp or auto asked for) fails the road, as before
        self.assertFails(MadeRun(change={(ROAD_TP, 1): {'out': teleported}}).log(),
                         2, 'road', 'leg 4 teleported where the walk is played (legs 1 to 9)')
        # and the walk that stops ends by name: the leg fails after its tries, never a teleport
        self.assertFails(MadeRun(change={(ROAD_TP, i): {'out': goto(6130, 'failed: blocked')}
                                         for i in range(1, 5)}).log(),
                         2, 'road', 'leg 4 of 9', 'goto: done: failed: blocked')

    def test_the_lane_alone_is_no_intervention(self):
        # a leg walked in the assisted lane (the walk got there): a played leg, the run a pass
        walked = goto(6130, 'reached')
        v, line = judge(MadeRun(change={(ROAD_TP, 1): {'out': in_lane(walked)}}).log())
        # the ladder's words since v0.0.75-rungmap (7786f0700): evidence steps 0 to 9 (held_leg above)
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 9 legs, 9 without a teleport'
                         '; items used played: armdagger (equip 1 chargen dagger)', '\n'.join(v.lines()))
        self.assertEqual(v.legs[3]['lane'], 'assisted')
        # a tp in the assisted lane is the teleport the macro asked for (its words say tp is the teleport), never the
        # lane's fallback: it fails the road as in the honest lane
        v, line = judge(MadeRun(change={(ROAD_TP, 1): {'out': in_lane(goto(6130, 'reached', 'teleport-assisted'),
                                                                        LANE_TP)}}).log())
        self.assertEqual(v.as_json()['result'], 'FAIL', '\n'.join(v.lines()))
        self.assertIn('leg 4 teleported where the walk is played (legs 1 to 9)', line)
        self.assertEqual(v.legs[3]['lane'], 'assisted, no fallback')

    def test_words_that_only_look_like_the_lane_are_honest(self):
        # the lane's words as the engine ends a line with them, and its other forms (no fallback there)
        done = goto(6130, 'reached', 'teleport-assisted')[1]
        self.assertEqual(ql.lane_of(done + LANE), 'assisted')
        self.assertEqual(ql.lane_of(done + LANE_TP), 'assisted, no fallback')
        self.assertEqual(ql.lane_of(done + ", in the assisted lane (dbg lane: no fallback for a room's point)"),
                         'assisted, no fallback')
        self.assertEqual(ql.lane_of('goto: done: failed: not found: x, in the assisted lane (dbg lane)'),
                         'assisted, no fallback')
        self.assertEqual(ql.lane_of(done), 'honest')
        # the lane's words anywhere but the end of the line, or another form, are no lane
        for words in (', in the assisted lane', ' in the assisted lane (dbg lane: x)', ', in the assisted lane (dbg '
                      'lane: a (b) c)'):
            done = goto(6130, 'reached', 'teleport-assisted')
            v, line = judge(MadeRun(change={(ROAD_TP, 1): {'out': [done[0], done[1] + words]}}).log())
            self.assertEqual(v.as_json()['result'], 'FAIL', words)
            self.assertIn('leg 4 teleported where the walk is played', line)


class FlightTests(unittest.TestCase):
    """The Ministry of Truth's ascent (rung 28, its road stage 'ascent', walk_from 1 of 1 leg): the flight to Alvela
    Saram (reference 295994) that stops."""

    def ministry(self):
        return tqp.MinistryKeyTests('test_the_rung_passes_with_the_hall_and_the_ministry_declared')

    def test_an_assisted_flight_is_intervened_and_an_honest_one_fails(self):
        rung = self.ministry()
        flown = next(x for x in rung.run_ministry() if x.startswith('goto: done: reached: alvela saram'))
        step = ('dbg screenshot fly-alvela-rising', 1)   # the flight's done line comes at the still taken as it rises
        tp = flown.replace('; full gameplay; route fly, straight', "; teleport-assisted; route teleport fallback (the "
                           "flight stopped 300 from leg 1's point of 1, in the way: a balcony)")
        v, line = judge(rung.run_ministry(change={step: {'out': ['goto: teleport-assisted from here', tp + LANE]}}))
        self.assertEqual(v.as_json()['result'], 'INTERVENED', '\n'.join(v.lines()))
        # the ladder's words since v0.0.75-rungmap (7786f0700): evidence step 2 (held_leg above)
        self.assertTrue(line.startswith('QUEST RESULT INTERVENED (not a played pass): stage ascent evidence step 2 by '
                                        'teleport (leg 1 teleport-assisted in the assisted lane (dbg lane assisted) '
                                        'where the walk is played (legs 1 to 1); needs: '), line)
        self.assertIn('the road 14 legs, 13 without a teleport', line)
        self.assertIn('p_levitation_q drunk, carried 2 -> 1', rung.detail(v, 'ascent', 2))
        # the honest lane: the same done line without the lane's words fails the ascent
        v, line = judge(rung.run_ministry(change={step: {'out': ['goto: teleport-assisted from here', tp]}}))
        self.assertEqual(v.as_json()['result'], 'FAIL')
        self.assertIn('(stage ascent): leg 1 teleported where the walk is played (legs 1 to 1)', line)
        honest = ("goto: done: failed: blocked: alvela saram the flight stopped 300 from leg 1's point of 1, in the "
                  'way: a balcony; at ' + flown.split('; at ', 1)[1])
        v, line = judge(rung.run_ministry(change={step: {'out': [honest]}}))
        self.assertEqual(v.as_json()['result'], 'FAIL')
        self.assertIn('(stage ascent): leg 1 of 1: step failed: ', line)


class GreetedWalkTests(unittest.TestCase):
    """Rung 22's walk on foot to Dagoth Gares (reference 470765), whose script greets the player: a goto run of it that
    teleported."""

    def out(self, words=''):
        return ['goto: start: creature dagoth gares, reference %d, base, map ria8bd10187b (Interior) at 4159 4787 '
                '12224; by walk over the path grid%s' % (GARES_REF, words),
                'Event: Dialogue opened (by %s; speaker: Dagoth Gares, reference %d; greeting: INFO entry 5100, topic '
                'Greeting 1; at %s)' % (GARES_FORCED, GARES_REF, RATTLE_PLACE),
                'goto: done: reached: dagoth gares faced, 40 from the eye (use reach 48); at %s; teleport-assisted; '
                'route teleport fallback (the walk stopped 30 from it)%s' % (RATTLE_PLACE, words)]

    def test_an_assisted_walk_is_intervened_and_an_honest_one_fails(self):
        gares = tql.GaresTests('test_a_walk_that_teleported_fails_rung_2')
        walk = ('dbg goto ref %d walk path' % GARES_REF, 2)
        v, line = judge(gares.run_gares(change={walk: {'out': self.out(LANE)}}))
        self.assertEqual(v.as_json()['result'], 'INTERVENED', '\n'.join(v.lines()))
        # the ladder's words since v0.0.75-rungmap (7786f0700): evidence step 2 (held_leg above)
        self.assertTrue(line.startswith('QUEST RESULT INTERVENED (not a played pass): stage gares evidence step 2 by '
                                        'teleport (1 goto run teleport-assisted in the assisted lane (dbg lane '
                                        'assisted) where the walk is played (the walk to dagoth gares); needs: '), line)
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertIn(('gares', 3), rungs)   # his window, judged after the walk as in a pass
        self.assertNotIn(('gares', 2), rungs)
        # the honest lane: the same run fails the walk, as before
        gares.assertFails(gares.run_gares(change={walk: {'out': self.out()}}), 2, 'gares',
                          'a goto run teleported where the walk is played')


if __name__ == '__main__':
    unittest.main()
