# SPDX-License-Identifier: GPL-3.0-only
"""The main quest ladder's tests from Athyn Sarethi's orders to the end of the ladder, with the ladder-wide checks:
SarethiTests, VenimTests, CouncilTests, ChallengeTests, DuelTests, HortatorTests, BeroTests, NamingTests, SinnammuTests,
PotionTests, SafeTests, EscortTests, RoadNeedsTests, RungRecordTests, ChartTests, RoadLevelNoticeTests and
GoldLedgerTests. Each plays its rung's macro against the models of tests/quest_ladder_data.py (imported whole), as
tests/test_quest_ladder.py does, and reaches an earlier rung's test case as tql.NAME or tqp.NAME (never imported, so
that discovery runs each once).

Moved out of tests/test_quest_ladder.py unchanged on 2026-12-20, when that module reached the release's text limit
(tools/release.py TEXT_LIMIT)."""
import re
import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / p) for p in ('tests', 'tools', 'src')]
from quest_ladder_data import *  # noqa: E402,F401,F403 (the tables, models and helpers, whole)
from quest_ladder_data import _ChartLib  # noqa: E402
import test_quest_ladder as tql  # noqa: E402
import test_quest_ladder_prophecies as tqp  # noqa: E402


class SarethiTests(unittest.TestCase):
    """Rung 41 as a waypoint entry (quests/main/from_trials_orders_to_sarethi_orders): from the save trials_orders,
    out of the Wise Woman's yurt and west over the map borders to Khuul, Seldus Nerendus's strider to Ald-ruhn with the
    gold read before and after, a run over the town's streets to the Manor District's door, that door and Sarethi
    Manor's used, and Athyn Sarethi asked of the Redoran Hortator, the story told (HR_RescueSarethi 10), kept over
    sarethi_orders."""

    SAVED = {'map': 'rieaf921f000', 'journal': dict(tqp.TrialsTests.SAVED['journal'], A2_6_Incarnate=66),
             'items': dict(tqp.TrialsTests.SAVED['items'], gold_001=saved_gold(SARETHI))}
    PASS = held_by([], 'the road 5 legs, 5 without a teleport; services used: striderald (Travel to Ald-ruhn, %d gold)'
                   % stage_fare(SARETHI, 'striderald'))

    def run_sarethi(self, **kw):
        kw.setdefault('talks', SARETHI_TALKS)
        return TrialsRun(quest=SARETHI, total=SARETHI_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails

    def test_the_waypoint_starts_where_the_trials_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(SARETHI)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'trials_orders', 'from': TRIALS})
        self.assertEqual(e['header']['saves'], ['sarethi_orders'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (SARETHI + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[SARETHI]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), SARETHI_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_trials_orders.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_trials_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_sarethi_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the keep reads what the next rung's start reads (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76)
        self.assertEqual(again ^ kept, {'assert map rieaf921f000', 'assert map ria304099872',
                                        'assert journal HR_RescueSarethi = 10', 'assert item key_venimmanor = 0'})
        texts = [t for _, t in steps]
        # the journal from Sarethi's own answer, asked by his topic row and his choice: no item given, journal set or
        # teleport by the console
        asked = answers_asked(texts)
        self.assertEqual(asked, ['service:travel', 'topic:redoran_hortator', 'choice:2', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or t.startswith(('dbg give', 'aw_inventory give'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'dbg quest HR_RescueSarethi ',
                                                            'addtopic', 'dbg topic', 'dbg unlock'))])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot but for the one paid ride: the yurt's door, the run west to Khuul, the strider with the gold read
        # before and after, the run to the Skar's door, the two doors; no potion, other ride or flight
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount'))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg interact ref 130027 walk path', 'waitfor map vf0747 timeout 300',
            'dbg goto ref 470783 run path', 'player->getitemcount gold_001', 'dbg interact ref 470783 walk path',
            'dbg travel ride ald-ruhn', 'waitfor map vf0801 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref 16266 run path', 'dbg goto ref 16266 walk path', 'dbg interact ref 16266 walk path',
            'waitfor map rie242a8d69e timeout 300', 'dbg goto ref 16306 walk path', 'dbg interact ref 16306 walk path',
            'waitfor map ria304099872 timeout 300', 'dbg interact ref 30435 walk path'])
        self.assertEqual([t for t in texts if t.startswith('dbg travel ride')], ['dbg travel ride ald-ruhn'])
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith('dbg fly') or t.endswith(' fly')])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (470783, MANOR_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (SARETHI_DOOR, SARETHI_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[SARETHI]['stages'] if s['kind'] == 'road'], [1, 1])

    def test_the_rung_passes_with_one_paid_ride(self):
        lines = self.run_sarethi()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used', 'reached', 'reached', 'door used',
                                                            'door used'])
        borders = [re.search(r'map border: (\S+) to (\S+) by', x).groups() for x in lines
                   if re.match(r'^goto: map border: ', x)]
        self.assertEqual(borders, [('vf0747', 'vf0267'), ('vf0801', 'vf0881')])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('sarethiorders', rung), rungs)
        self.assertIn(('sarethikept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos][-2:], [
            'topic:redoran hortator: topic "Redoran Hortator", INFO entry 5101',
            'choice:2: topic "Redoran Hortator", INFO entry 5102'])

    def test_a_save_without_the_ring_fails_the_start(self):
        bare = dict(self.SAVED, items=dict(self.SAVED['items'], moon_and_star=0))
        lines = TrialsRun(quest=SARETHI, total=SARETHI_STEPS, saved=bare, talks=SARETHI_TALKS).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert item moon_and_star = 1')

    def test_a_run_to_the_skar_that_the_walk_cannot_make_fails_its_leg(self):
        # where the run over Ald-ruhn's streets stops four times, the leg fails by name, never a teleport
        stopped = goto(MANOR_DOOR, 'failed: blocked')
        change = {('dbg goto ref %d run path' % MANOR_DOOR, k): {'out': stopped} for k in range(1, 5)}
        self.assertFails(self.run_sarethi(change=change), 2, 'manorroad', 'leg 1 of 3',
                         'until line "goto: done: reached" tries 4')

    def test_the_question_asked_without_the_story_fails_rung_7(self):
        # choice 1 (how a Hortator is chosen): INFO 303225232287294982, no result, the journal not moved
        talks = SARETHI_TALKS[:1] + (('Redoran Hortator', 5103, []),) + SARETHI_TALKS[2:]
        self.assertFails(self.run_sarethi(talks=talks), 7, 'sarethiorders',
                         'step failed: waitfor journal HR_RescueSarethi = 10')

    def test_another_answer_for_the_redoran_hortator_fails_rung_5(self):
        talks = (('Hortator', 5110, []),) + SARETHI_TALKS[1:]
        self.assertFails(self.run_sarethi(talks=talks), 5, 'sarethiorders',
                         'expected topic:redoran hortator, topic "redoran hortator"')

    def test_the_rescue_not_at_10_after_the_load_fails_rung_9(self):
        lines = self.run_sarethi(change={('dbg quest HR_RescueSarethi', 1): {'out': [
            'HR_RescueSarethi (HR_RescueSarethi): not started; 4 stages']}})
        self.assertFails(lines, 9, 'sarethikept', 'waitfor line "stage 10 now, active"')


class VenimTests(unittest.TestCase):
    """Rung 42 as a waypoint entry (quests/main/from_sarethi_orders_to_sarethi_vote): from the save sarethi_orders, on
    foot out of Sarethi Manor, over the Manor District to Venim Manor and through its Entrance to the Right Wing; the
    key on the bench taken with the use key under the crime rules (the witness test before, the theft's report after,
    the bounty 0 both times); the door behind the tapestry opened with it from in front of its leaf; Varvur Sarethi
    asked to travel together (he follows, HR_RescueSarethi 50); the walk back with him past Venim's guards, through two
    doors and over the District; Sarethi Manor's door used with him following and the walk to his father (his script:
    HR_RescueSarethi 70, an arrive stage with no window); Athyn Sarethi asked of the Redoran Hortator (B5_SarethiHort 50,
    HR_RescueSarethi 100), kept over sarethi_vote."""

    SAVED = {'map': 'ria304099872', 'journal': dict(SarethiTests.SAVED['journal'], HR_RescueSarethi=10),
             'items': dict(SarethiTests.SAVED['items'], gold_001=saved_gold(VENIM))}
    PASS = held_by([], 'the road 8 legs, 8 without a teleport')

    def run_venim(self, **kw):
        return VenimRun(quest=VENIM, total=VENIM_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails

    def test_the_waypoint_starts_where_the_sarethi_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(VENIM)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sarethi_orders', 'from': SARETHI})
        self.assertEqual(e['header']['saves'], ['sarethi_vote'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (VENIM + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[VENIM]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), VENIM_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_sarethi_orders.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_sarethi_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_sarethi_vote.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the keep reads what the next rung's start reads (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76)
        self.assertEqual(again ^ kept, {'assert journal HR_RescueSarethi = 10', 'assert journal HR_RescueSarethi = 100',
                                        'assert journal B5_SarethiHort = 50', 'assert item key_venimmanor = 1',
                                        'assert item key_venimmanor = 0', 'assert journal B5_LlethriHort = 0',
                                        'assert journal B5_MorvaynHort = 0', 'assert journal B5_RamoranHort = 0'})
        texts = [t for _, t in steps]
        # the journal from the people's own answers and Varvur's own script: no item given, journal set, lock opened or
        # teleport by the console; the key taken where it lies, by the use key
        asked = answers_asked(texts)
        self.assertEqual(asked, ['topic:travel_together', 'choice:1', 'goodbye', 'topic:redoran_hortator', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or t.startswith((
            'player->', 'dbg give', 'aw_inventory give'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'dbg quest HR_RescueSarethi ',
                                                            'addtopic', 'dbg topic', 'dbg unlock', 'dbg doorlocks',
                                                            'dbg god', 'dbg vanish', 'aw_placed aim', 'dbg aim'))])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        self.assertFalse([t for t in texts if str(BOLVYN_REF) in t or 'bolvyn' in t.lower()])
        # on foot all the way: the three doors in, the key, the door behind the tapestry, Varvur, the two doors out,
        # the District to Sarethi Manor's door, that door with him following, and his father
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg goto ref %d walk path' % SARETHI_EXIT, 'dbg interact ref %d walk path' % SARETHI_EXIT,
            'waitfor map rie242a8d69e timeout 300',
            'dbg goto ref %d walk path' % VENIM_DOOR, 'dbg interact ref %d walk path' % VENIM_DOOR,
            'waitfor map %s timeout 300' % VENIM_HALL,
            'dbg goto ref %d walk path' % WING_DOOR, 'dbg interact ref %d walk path' % WING_DOOR,
            'waitfor map %s timeout 300' % RIGHT_WING,
            'dbg goto ref %d walk path' % VENIM_KEY, 'dbg interact ref %d walk path' % VENIM_KEY,
            'dbg goto ref %d walk path' % VAULT_DOOR, 'dbg interact ref %d walk path' % VAULT_DOOR,
            'dbg goto ref %d walk path' % VARVUR_REF, 'dbg interact ref %d walk path' % VARVUR_REF,
            'dbg goto ref %d walk path' % WING_BACK, 'dbg interact ref %d walk path' % WING_BACK,
            'waitfor map %s timeout 300' % VENIM_HALL,
            'dbg goto ref %d walk path' % VENIM_EXIT, 'dbg interact ref %d walk path' % VENIM_EXIT,
            'waitfor map rie242a8d69e timeout 300',
            'dbg goto ref %d walk path' % SARETHI_DOOR, 'dbg interact ref %d walk path' % SARETHI_DOOR,
            'waitfor map ria304099872 timeout 300',
            'dbg goto ref %d walk path' % SARETHI_REF, 'dbg interact ref %d walk path' % SARETHI_REF])
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg travel', 'dbg fly'))
                          or t.endswith(' fly')])
        # the theft under the crime rules: the bounty read 0, the witness test asked, the key taken, the report read,
        # the bounty read 0 again; the door used only with the key carried
        take = texts.index('dbg interact ref %d walk path' % VENIM_KEY)
        watch = texts.index('aw_placed crime watch "malsa ules"')
        report = texts.index('aw_placed crime')
        self.assertLess(max(i for i, t in enumerate(texts[:watch]) if t == 'assert bounty = 0'), watch)
        self.assertLess(watch, take)
        self.assertLess(take, texts.index('waitfor item key_venimmanor = 1 timeout 10'))
        self.assertLess(texts.index('waitfor item key_venimmanor = 1 timeout 10'), report)
        self.assertEqual(texts[report + 3:report + 4], ['assert bounty = 0'])
        self.assertLess(report, texts.index('dbg interact ref %d walk path' % VAULT_DOOR))
        door = texts.index('dbg interact ref %d walk path' % VAULT_DOOR)
        self.assertEqual(texts[door - 2:door], ['dbg view walk 256 -158', 'waitfor line "Walk to: reached." timeout 30'])
        # Athyn's topic Varvur Sarethi raises the player's rank at 70: never asked
        self.assertNotIn('dbg autodialogue guided topic:varvur_sarethi', texts)
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (SARETHI_EXIT, VENIM_DOOR, WING_DOOR, VENIM_KEY, VAULT_DOOR, VARVUR_REF, WING_BACK, VENIM_EXIT,
                    SARETHI_DOOR, SARETHI_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[VENIM]['stages'] if s['kind'] == 'road'], [1, 1, 1])

    def test_the_rung_passes_with_the_key_taken_and_varvur_brought_home(self):
        lines = self.run_venim()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] * 3 + ['door opened', 'reached'] +
                         ['door used'] * 2 + ['reached'])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in (1, 2, 6):
            self.assertIn(('keytake', rung), rungs)
        for stage in ('varvur', 'sarethivote'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        # his script opens no window: the arrival's rungs without rung 3
        self.assertEqual({r for s, r, ok, _ in v.report if s == 'home'}, {1, 2, 6, 7, 8})
        self.assertIn(('sarethivotekept', 9), rungs)
        script = [d for s, r, ok, d in v.report if (s, r) == ('home', 6)][0]
        self.assertIn('Event: Journal updated (id: HR_RescueSarethi, index 70), set after the door by varvur sarethi\'s '
                      'script', script)
        taken = [d for s, r, ok, d in v.report if (s, r) == ('keytake', 6)][0]
        self.assertIn('the theft\'s own report', taken)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:travel together: topic "travel together", INFO entry 5201',
            'choice:1: topic "travel together", INFO entry 5202',
            'topic:redoran hortator: topic "Redoran Hortator", INFO entry 5203'])
        self.assertEqual([x for x in lines if x.startswith('Last crime: ')], [
            'Last crime: theft, worth 300, against malsa ules; 3 NPCs in the alarm radius, 0 saw it, no crime (bounty '
            '+0: 0 -> 0), 0 attack, 0 guards alarmed, crime -1'])

    def test_a_theft_seen_and_reported_fails_on_the_bounty(self):
        # a witness with Alarm 100 in the room (none there in the master): the bounty is the key's value, and the take
        # stage fails on the bounty read after it, never passed by a fine or a console
        lines = self.run_venim(seen=1, reported=True)
        self.assertTrue([x for x in lines if x.startswith('Last crime: theft, worth 300, against malsa ules; 3 NPCs in '
                                                          'the alarm radius, 1 saw it, reported (bounty +300')])
        v = self.assertFails(lines, 6, 'keytake', 'step failed: assert bounty = 0 (assert failed: bounty 300)',
                             'Last crime: theft, worth 300, against malsa ules; 3 NPCs in the alarm radius, 1 saw it, '
                             'reported (bounty +300: 0 -> 300)')
        self.assertFalse([r for s, r, ok, _ in v.report if s == 'keytake' and r == 6 and ok])

    def test_a_bounty_before_the_take_fails_the_take_at_its_start(self):
        # a bounty carried into the stage is not the take's: the stage's start state (rung 0)
        lines = self.run_venim(change={('dbg logtofile r42-keytake', 1): {'game': {'bounty': 40}}})
        self.assertFails(lines, 0, 'keytake', 'step failed: assert bounty = 0 (assert failed: bounty 40)')

    def test_a_theft_seen_but_not_reported_still_passes(self):
        # OpenMW: only a witness with Alarm 100 reports; Malsa Ules and Tidras Deltis have 0: seen, no bounty
        v, line = judge(self.run_venim(seen=2, reported=False))
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))

    def test_the_tapestry_met_once_is_used_again(self):
        v, line = judge(self.run_venim(cloth=1))
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        leg = [lg for lg in v.legs if lg['outcome'] == 'door opened'][0]
        self.assertEqual(leg['tries'], 3)    # the goto, then the use twice inside the loop (dbg view walk not counted)

    def test_a_door_that_never_opens_fails_its_leg_and_no_lock_is_forced(self):
        # the cloth in the way every time: the leg fails by name after six uses; never a console unlock or a pick
        self.assertFails(self.run_venim(cloth=6), 2, 'vaultroad', 'leg 1 of 2',
                         'until line "interact: done: door opened" tries 6')

    def test_a_use_that_does_not_take_the_key_fails_the_take(self):
        # the use reached the bench and its focus missed the key: the approach held, the key not carried (rung 6);
        # the run stops there, before the locked door
        change = {('dbg interact ref %d walk path' % VENIM_KEY, 1): {'out': [
            'interact: start: item key_venimmanor, reference %d, base game, map %s (Interior) at 322 56 -85; by walk '
            'over the path grid' % (VENIM_KEY, RIGHT_WING),
            'interact: done: failed: refused: key_venimmanor the use key\'s focus is nothing, not it; at map %s, '
            'Interior, cell "Ald-ruhn, Venim Manor Right Wing", local 300 60 -96, facing E; full gameplay; route '
            'straight' % RIGHT_WING]}}
        self.assertFails(self.run_venim(change=change), 6, 'keytake', 'step failed: waitfor item key_venimmanor = 1')

    def test_the_door_is_not_tried_without_the_key(self):
        # the key taken but not carried at the door (dropped, say): the leg stops at its first step, the door never
        # used and no console unlock or pick standing in
        change = {('dbg logtofile r42-vaultroad-leg1', 1): {'game': {'items': dict(
            self.SAVED['items'], key_venimmanor=0)}}}
        lines = self.run_venim(change=change)
        self.assertFails(lines, 2, 'vaultroad', 'leg 1 of 2', 'step failed: assert item key_venimmanor = 1')
        self.assertFalse([x for x in lines if x.startswith('interact: start: door in_r_s_door_01, reference %d'
                                                           % VAULT_DOOR)])

    def test_the_lock_holds_against_a_use_without_the_key(self):
        # the door itself: carried or not is what opens it (aw_hinged_door.c lock_rule), never the walk
        run = VenimRun(quest=VENIM, total=VENIM_STEPS, saved=self.SAVED)
        run.game['map'] = RIGHT_WING
        run.command('dbg view walk 256 -158', 1)
        shut = run.command('dbg interact ref %d walk path' % VAULT_DOOR, 1)
        self.assertTrue(shut[-1].startswith('interact: done: failed: nothing happened: '), shut)
        run.game['items']['key_venimmanor'] = 1
        opened = run.command('dbg interact ref %d walk path' % VAULT_DOOR, 2)
        self.assertTrue(opened[-1].startswith('interact: done: door opened: in_r_s_door_01 (reference %d)'
                                              % VAULT_DOOR), opened)

    def test_varvur_left_behind_fails_his_script_rung(self):
        # he did not come through Sarethi Manor's door: his script never runs there, no index 70
        self.assertFails(self.run_venim(follows=False), 6, 'home', 'waitfor journal HR_RescueSarethi = 70',
                         'did varvur sarethi come through the door?')

    def test_the_walk_to_his_father_that_stops_fails_the_script_rung(self):
        stopped = goto(SARETHI_REF, 'failed: blocked')
        change = {('dbg goto ref %d walk path' % SARETHI_REF, 1): {'out': stopped}}
        self.assertFails(self.run_venim(change=change), 6, 'home', 'waitfor journal HR_RescueSarethi = 70')

    def test_an_answer_that_moves_neither_journal_fails_rung_6(self):
        # another INFO of his topic row (the son not home): HR_RescueSarethi 100, set by the same answer, is missing
        # before the vote's own index is judged
        talks = VENIM_TALKS[:3] + (('Redoran Hortator', 5204, []),) + VENIM_TALKS[4:]
        self.assertFails(self.run_venim(talks=talks), 6, 'sarethivote',
                         'no Event line for HR_RescueSarethi 100, set by the same answer')

    def test_the_vote_without_its_own_index_fails_rung_7(self):
        talks = VENIM_TALKS[:3] + (('Redoran Hortator', 5204, a2_4('HR_RescueSarethi', 100, 'Serjo Athyn Sarethi '
                                                                   'thanked me.')),) + VENIM_TALKS[4:]
        self.assertFails(self.run_venim(talks=talks), 7, 'sarethivote',
                         'step failed: waitfor journal B5_SarethiHort = 50')

    def test_the_vote_not_at_50_after_the_load_fails_rung_9(self):
        lines = self.run_venim(change={('dbg quest B5_SarethiHort', 1): {'out': [
            'B5_SarethiHort (B5_SarethiHort): not started; 3 stages']}})
        self.assertFails(lines, 9, 'sarethivotekept', 'waitfor line "stage 50 now, active"')


class CouncilTests(unittest.TestCase):
    """Rung 43 as a waypoint entry (quests/main/from_sarethi_vote_to_councilor_votes): from the save sarethi_vote, on
    foot out of Sarethi Manor and over Ald-ruhn's Manor District to three Redoran councilors in their manors' private
    rooms, every door used by the walk: Hlaren Ramoran, Garisa Llethri and Brara Morvayn, each asked by the topic row
    Redoran Hortator alone after Athyn Sarethi's vote (B5_RamoranHort, B5_LlethriHort, B5_MorvaynHort 50), kept over
    councilor_votes."""

    SAVED = {'map': 'ria304099872',
             'journal': dict(VenimTests.SAVED['journal'], HR_RescueSarethi=100, B5_SarethiHort=50),
             'items': dict(VenimTests.SAVED['items'], key_venimmanor=1, gold_001=saved_gold(COUNCIL))}
    PASS = held_by([], 'the road 12 legs, 12 without a teleport')
    VOTES = (('ramoranvote', 'B5_RamoranHort'), ('llethrivote', 'B5_LlethriHort'), ('morvaynvote', 'B5_MorvaynHort'))

    def run_council(self, **kw):
        kw.setdefault('talks', COUNCIL_TALKS)
        return TrialsRun(quest=COUNCIL, total=COUNCIL_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails

    def test_the_waypoint_starts_where_the_venim_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(COUNCIL)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sarethi_vote', 'from': VENIM})
        self.assertEqual(e['header']['saves'], ['councilor_votes'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (COUNCIL + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[COUNCIL]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), COUNCIL_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_sarethi_vote.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        unasked = {'assert journal %s = 0' % q for _, q in self.VOTES}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_sarethi_vote.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        self.assertTrue(unasked <= {t for _, t in script_lines(
            ROOT / 'tests/macros/quests/main/seg_from_sarethi_vote.awdbg')})
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_councilor_votes.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the keep reads what the next rung's start reads (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76)
        self.assertEqual(again ^ kept, {'assert map ria304099872', 'assert map %s' % MORVAYN_QUARTERS} |
                         {'assert journal %s = 50' % q for _, q in self.VOTES} | unasked |
                         {'assert journal B5_ArobarHort = 0', 'assert journal B5_VenimHort = 0'})
        texts = [t for _, t in steps]
        # each journal from the councilor's own answer to the topic row: no choice row, no persuasion, no item given,
        # journal set or teleport by the console
        asked = answers_asked(texts)
        self.assertEqual(asked, ['topic:redoran_hortator', 'goodbye'] * 3)
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or t.startswith((
            'player->', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition'))])
        # (dbg quest QUEST alone reads a journal back after the load; with a value it would set one)
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'addtopic', 'dbg topic',
                                                            'dbg unlock', 'dbg doorlocks', 'dbg god', 'dbg vanish',
                                                            'aw_placed aim', 'dbg aim'))
                          or re.match(r'^dbg quest \S+ \S', t)])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # Miner Arobar and Bolvyn Venim are the next rung's
        self.assertFalse([t for t in texts if re.search(r'\b(%d|%d)\b' % (AROBAR_REF, BOLVYN_REF), t) or
                          re.search(r'miner arobar|bolvyn venim', t, re.I)])
        # on foot all the way: twelve doors, the three councilors in their rooms
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        expect = []
        for ref, mp in ((SARETHI_EXIT, 'rie242a8d69e'), (RAMORAN_DOOR, RAMORAN_MANOR), (RAMORAN_IN, RAMORAN_QUARTERS),
                        (RAMORAN_REF, None), (RAMORAN_BACK, RAMORAN_MANOR), (RAMORAN_OUT, 'rie242a8d69e'),
                        (LLETHRI_DOOR, LLETHRI_HALL), (LLETHRI_IN, LLETHRI_QUARTERS), (LLETHRI_REF, None),
                        (LLETHRI_BACK, LLETHRI_HALL), (LLETHRI_OUT, 'rie242a8d69e'), (COUNCIL_DOOR, COUNCIL_ENTRANCE),
                        (COUNCIL_HALL_DOOR, COUNCIL_HALL), (MORVAYN_DOOR, MORVAYN_QUARTERS), (MORVAYN_REF, None)):
            if mp:
                expect += ['dbg goto ref %d walk path' % ref, 'dbg interact ref %d walk path' % ref,
                           'waitfor map %s timeout 300' % mp]
            else:
                expect += ['dbg interact ref %d walk path' % ref]
        self.assertEqual(way, expect)
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg travel', 'dbg fly'))
                          or t.endswith(' fly')])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (SARETHI_EXIT, RAMORAN_DOOR, RAMORAN_IN, RAMORAN_REF, RAMORAN_BACK, RAMORAN_OUT, LLETHRI_DOOR,
                    LLETHRI_IN, LLETHRI_REF, LLETHRI_BACK, LLETHRI_OUT, COUNCIL_DOOR, COUNCIL_HALL_DOOR, MORVAYN_DOOR,
                    MORVAYN_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[COUNCIL]['stages'] if s['kind'] == 'road'], [1, 1, 1])

    def test_the_rung_passes_with_three_votes(self):
        lines = self.run_council()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] * 12)
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage, _ in self.VOTES:
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        self.assertIn(('councilkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:redoran hortator: topic "Redoran Hortator", INFO entry %d' % n for n in (5301, 5302, 5303)])

    def test_a_save_before_sarethis_vote_fails_the_start(self):
        # the councilors answer the topic row with the vote only once B5_SarethiHort stands at 50
        early = dict(self.SAVED, journal=dict(self.SAVED['journal'], B5_SarethiHort=0))
        lines = TrialsRun(quest=COUNCIL, total=COUNCIL_STEPS, saved=early, talks=COUNCIL_TALKS).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert journal B5_SarethiHort = 50')

    def test_a_councilor_asked_already_fails_the_start(self):
        asked = dict(self.SAVED, journal=dict(self.SAVED['journal'], B5_LlethriHort=50))
        lines = TrialsRun(quest=COUNCIL, total=COUNCIL_STEPS, saved=asked, talks=COUNCIL_TALKS).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert journal B5_LlethriHort = 0')

    def test_a_councilor_who_is_not_there_fails_rung_1(self):
        change = {('dbg logtofile r43-llethrivote', 1): {'game': {'alive': False}}}
        self.assertFails(self.run_council(change=change), 1, 'llethrivote', 'waitfor alive "garisa llethri"')

    def test_an_answer_without_the_vote_fails_rung_7(self):
        # another INFO of his topic row (the generic one, Choice rows: INFO 3060716412796732004): no journal moved
        talks = COUNCIL_TALKS[:2] + (('Redoran Hortator', 5304, []),) + COUNCIL_TALKS[3:]
        self.assertFails(self.run_council(talks=talks), 7, 'llethrivote',
                         'step failed: waitfor journal B5_LlethriHort = 50')

    def test_a_door_the_walk_does_not_use_fails_its_leg(self):
        # the door down to Brara Morvayn's Quarters used four times and the map never changing: leg 5 of 5 fails by
        # name, never a teleport
        shut = ['interact: start: door in_r_s_door_01, reference %d, base game, map %s (Interior) at -16 448 -64; by '
                'walk over the path grid' % (MORVAYN_DOOR, COUNCIL_HALL),
                'interact: done: failed: nothing happened: in_r_s_door_01 no window, other scene, item, mover or door '
                'changed in 4 s after the use; at map %s, Interior, cell "Ald-ruhn, Redoran Council Hall", local -16 '
                '430 -96, facing N; full gameplay; route straight' % COUNCIL_HALL]
        change = {('dbg interact ref %d walk path' % MORVAYN_DOOR, k): {'out': shut, 'game': {'map': COUNCIL_HALL}}
                  for k in range(1, 5)}
        self.assertFails(self.run_council(change=change), 2, 'morvaynroad', 'leg 5 of 5',
                         'until map %s tries 4' % MORVAYN_QUARTERS)

    def test_a_vote_not_kept_over_the_load_fails_rung_9(self):
        lines = self.run_council(change={('dbg quest B5_LlethriHort', 1): {'out': [
            'B5_LlethriHort (B5_LlethriHort): not started; 5 stages']}})
        self.assertFails(lines, 9, 'councilkept', 'waitfor line "(B5_LlethriHort): stage 50 now, active"')


class ChallengeTests(unittest.TestCase):
    """Rung 44 as a waypoint entry (quests/main/from_councilor_votes_to_venim_challenge): from the save councilor_votes,
    on foot out of Brara Morvayn's Quarters, up the Council Hall and over the Manor District to Arobar Manor and through
    it to its Bedrooms, the hinged door on the way to Miner Arobar opened and walked through; his vote after Athyn
    Sarethi's (B5_ArobarHort 50); back through it and out, over the District to Venim Manor and its Private Quarters;
    Bolvyn Venim asked with the five others at 50: his challenge (B5_VenimHort 30), kept over venim_challenge."""

    SAVED = {'map': MORVAYN_QUARTERS,
             'journal': dict(CouncilTests.SAVED['journal'], B5_RamoranHort=50, B5_LlethriHort=50, B5_MorvaynHort=50),
             'items': dict(CouncilTests.SAVED['items'], gold_001=saved_gold(CHALLENGE))}
    PASS = held_by([], 'the road 15 legs, 15 without a teleport')

    def run_challenge(self, **kw):
        return ChallengeRun(quest=CHALLENGE, total=CHALLENGE_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails

    def test_the_waypoint_starts_where_the_council_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(CHALLENGE)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'councilor_votes', 'from': COUNCIL})
        self.assertEqual(e['header']['saves'], ['venim_challenge'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (CHALLENGE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[CHALLENGE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), CHALLENGE_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_councilor_votes.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        unasked = {'assert journal B5_ArobarHort = 0', 'assert journal B5_VenimHort = 0'}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_councilor_votes.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(unasked <= set(start))
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_venim_challenge.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the keep reads what the next rung's start reads (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76)
        self.assertEqual(again ^ kept, {'assert map %s' % MORVAYN_QUARTERS, 'assert map %s' % VENIM_QUARTERS,
                                        'assert journal B5_ArobarHort = 50', 'assert journal B5_VenimHort = 30'} | unasked)
        texts = [t for _, t in steps]
        # each journal from the speaker's own answer to the topic row: no choice row, no persuasion, no item given,
        # journal set, lock opened or teleport by the console; the hinged door opened with the use key
        asked = answers_asked(texts)
        self.assertEqual(asked, ['topic:redoran_hortator', 'goodbye'] * 2)
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or t.startswith((
            'player->', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'addtopic', 'dbg topic',
                                                            'dbg unlock', 'dbg doorlocks', 'dbg god', 'dbg vanish',
                                                            'aw_placed aim', 'dbg aim'))
                          or re.match(r'^dbg quest \S+ \S', t)])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot all the way: fifteen legs, the hinged door both ways along the doorway's middle line
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg view walk '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        expect = []
        for ref, mp in ((MORVAYN_OUT, COUNCIL_HALL), (HALL_UP, COUNCIL_ENTRANCE), (ENTRANCE_OUT, 'rie242a8d69e'),
                        (AROBAR_DOOR, AROBAR_HALL), (AROBAR_GUARDS, AROBAR_GUARD_Q), (AROBAR_PRIVATE, AROBAR_PRIVATE_Q),
                        (AROBAR_BEDS, AROBAR_BEDROOMS), (AROBAR_HINGE, ChallengeRun.FAR), (AROBAR_REF, None),
                        (AROBAR_HINGE, ChallengeRun.NEAR), (BEDS_BACK, AROBAR_PRIVATE_Q),
                        (PRIVATE_BACK, AROBAR_GUARD_Q), (GUARDS_BACK, AROBAR_HALL), (AROBAR_OUT, 'rie242a8d69e'),
                        (VENIM_DOOR, VENIM_HALL), (VENIM_QUARTERS_DOOR, VENIM_QUARTERS), (BOLVYN_REF, None)):
            if isinstance(mp, tuple):
                before = ChallengeRun.NEAR if mp == ChallengeRun.FAR else ChallengeRun.FAR
                expect += ['dbg goto ref %d walk path' % ref, 'dbg interact ref %d walk path' % ref,
                           'dbg view walk %d %d' % before, 'dbg view walk %d %d' % mp]
            elif mp:
                expect += ['dbg goto ref %d walk path' % ref, 'dbg interact ref %d walk path' % ref,
                           'waitfor map %s timeout 300' % mp]
            else:
                expect += ['dbg interact ref %d walk path' % ref]
        self.assertEqual(way, expect)
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg travel', 'dbg fly'))
                          or t.endswith(' fly')])
        # the challenge asked with the five others' votes read first
        talk = texts.index('echo ladder venimchallenge: Bolvyn Venim asked about the Redoran Hortator with the other '
                           'councilors\' votes: his challenge')
        use = texts.index('dbg interact ref %d walk path' % BOLVYN_REF)
        self.assertEqual({t for t in texts[talk:use] if t.startswith('assert journal B5_') and t.endswith('= 50')},
                         {'assert journal B5_%sHort = 50' % h for h in ('Arobar', 'Llethri', 'Morvayn', 'Ramoran',
                                                                        'Sarethi')})
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (MORVAYN_OUT, HALL_UP, ENTRANCE_OUT, AROBAR_DOOR, AROBAR_GUARDS, AROBAR_PRIVATE, AROBAR_BEDS,
                    AROBAR_HINGE, AROBAR_REF, BEDS_BACK, PRIVATE_BACK, GUARDS_BACK, AROBAR_OUT, VENIM_DOOR,
                    VENIM_QUARTERS_DOOR, BOLVYN_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[CHALLENGE]['stages'] if s['kind'] == 'road'], [1, 1])

    def test_the_rung_passes_with_arobars_vote_and_venims_challenge(self):
        lines = self.run_challenge()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] * 7 + ['door opened'] * 2 +
                         ['door used'] * 6)
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('arobarvote', 'venimchallenge'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        self.assertIn(('venimkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:redoran hortator: topic "Redoran Hortator", INFO entry %d' % n for n in (5401, 5402)])

    def test_the_hinged_door_found_open_is_used_again(self):
        # left open: the first use closes it, the second opens it; the crossing goes on
        v, line = judge(self.run_challenge(open_at_start=True))
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))

    def test_a_hinged_door_that_never_opens_fails_its_leg(self):
        # the use never opens it: leg 8 of 8 fails by name after four uses, never a console unlock or a teleport past
        lines = self.run_challenge(shut=True)
        self.assertFails(lines, 2, 'arobarroad', 'leg 8 of 8', 'until line "interact: done: door opened" tries 4')
        self.assertFalse([x for x in lines if x.startswith('interact: start: person miner arobar')])

    def test_a_save_with_a_vote_missing_fails_the_start(self):
        short = dict(self.SAVED, journal=dict(self.SAVED['journal'], B5_MorvaynHort=0))
        lines = ChallengeRun(quest=CHALLENGE, total=CHALLENGE_STEPS, saved=short).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert journal B5_MorvaynHort = 50')

    def test_an_answer_without_arobars_vote_fails_rung_7(self):
        # another INFO of his topic row (the generic one, Choice rows: INFO 1464211512273844402): no journal moved, and
        # Bolvyn Venim is never asked
        talks = (('Redoran Hortator', 5403, []),) + CHALLENGE_TALKS[1:]
        lines = self.run_challenge(talks=talks)
        self.assertFails(lines, 7, 'arobarvote', 'step failed: waitfor journal B5_ArobarHort = 50')
        self.assertFalse([x for x in lines if x.startswith('interact: start: person bolvyn venim')])

    def test_venim_not_there_fails_rung_1(self):
        change = {('dbg logtofile r44-venimchallenge', 1): {'game': {'alive': False}}}
        self.assertFails(self.run_challenge(change=change), 1, 'venimchallenge', 'waitfor alive "bolvyn venim"')

    def test_an_answer_without_the_challenge_fails_rung_7(self):
        talks = CHALLENGE_TALKS[:2] + (('Redoran Hortator', 5404, []),) + CHALLENGE_TALKS[3:]
        self.assertFails(self.run_challenge(talks=talks), 7, 'venimchallenge',
                         'step failed: waitfor journal B5_VenimHort = 30')

    def test_the_challenge_not_kept_over_the_load_fails_rung_9(self):
        lines = self.run_challenge(change={('dbg quest B5_VenimHort', 1): {'out': [
            'B5_VenimHort (B5_VenimHort): not started; 4 stages']}})
        self.assertFails(lines, 9, 'venimkept', 'waitfor line "(B5_VenimHort): stage 30 now, active"')


class DuelTests(unittest.TestCase):
    """Rung 45 as a waypoint entry (quests/main/from_venim_challenge_to_venim_duel): from the save venim_challenge, on
    foot out of Venim Manor and the Manor District and a run over Ald-ruhn to its silt strider, two paid rides (Navam
    Veran's to Balmora, Selvil Sareloth's to Vivec) with the gold read before and after, on foot over Vivec to the
    Arena and down to the Arena Pit; Bolvyn Venim, moved there by the ring's script, fought to his death with the
    player's keys (B5_VenimHort 50), kept over venim_duel."""

    SAVED = {'map': VENIM_QUARTERS,
             'journal': dict(ChallengeTests.SAVED['journal'], B5_ArobarHort=50, B5_VenimHort=30),
             'items': dict(ChallengeTests.SAVED['items'], gold_001=saved_gold(DUEL))}
    PASS = held_by([], 'the road 6 legs, 6 without a teleport; services used: striderback (Travel to Balmora, %d '
                       'gold), stridervivec (Travel to Vivec, %d gold)' % (stage_fare(DUEL, 'striderback'),
                                                                          stage_fare(DUEL, 'stridervivec')))

    def run_duel(self, **kw):
        return DuelRun(quest=DUEL, total=DUEL_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails

    def test_the_waypoint_starts_where_the_challenge_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(DUEL)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'venim_challenge', 'from': CHALLENGE})
        self.assertEqual(e['header']['saves'], ['venim_duel'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (DUEL + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[DUEL]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), DUEL_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_venim_challenge.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_venim_challenge.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_venim_duel.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the keep reads what the next rung's start reads (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76)
        self.assertEqual(again ^ kept, {'assert map %s' % VENIM_QUARTERS, 'assert map %s' % PIT,
                                        'assert journal B5_VenimHort = 30', 'assert journal B5_VenimHort = 50',
                                        'assert journal B5_RedoranHort = 0'})
        texts = [t for _, t in steps]
        # the two rides by the caravaners' Travel rows; no conversation else, no item given, journal set, lock opened,
        # kill or teleport by the console
        asked = answers_asked(texts)
        self.assertEqual(asked, ['service:travel'] * 2)
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(tql.FIGHT_READS) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'addtopic', 'dbg topic',
                                                            'dbg unlock', 'dbg doorlocks', 'dbg god', 'dbg vanish',
                                                            'aw_placed aim', 'dbg aim', 'positioncell', 'startcombat'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->positioncell' in t.lower()
                          or '->setfight' in t.lower() or '->startcombat' in t.lower()])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot but for the two paid rides, the gold read before and after each
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount', 'dbg npcattack '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg goto ref %d walk path' % QUARTERS_OUT, 'dbg interact ref %d walk path' % QUARTERS_OUT,
            'waitfor map %s timeout 300' % VENIM_HALL,
            'dbg goto ref %d walk path' % VENIM_EXIT, 'dbg interact ref %d walk path' % VENIM_EXIT,
            'waitfor map rie242a8d69e timeout 300',
            'dbg goto ref %d walk path' % DISTRICT_OUT, 'dbg interact ref %d walk path' % DISTRICT_OUT,
            'waitfor map vf0881 timeout 300',
            'dbg goto ref %d run path' % NAVAM_REF,
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % NAVAM_REF, 'dbg travel ride balmora',
            'waitfor map balmora timeout 300', 'player->getitemcount gold_001',   # after the ride and before the next
            'dbg interact ref 270749 walk path', 'dbg travel ride vivec',
            'waitfor map vivec_city timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref %d walk path' % ARENA_DOOR, 'dbg interact ref %d walk path' % ARENA_DOOR,
            'waitfor map %s timeout 300' % WAISTWORKS,
            'dbg goto ref %d walk path' % PIT_DOOR, 'dbg interact ref %d walk path' % PIT_DOOR,
            'waitfor map %s timeout 300' % PIT,
            'dbg npcattack %d noloot limit 600' % BOLVYN_REF])
        self.assertEqual([t for t in texts if t.startswith('dbg travel ride')], ['dbg travel ride balmora',
                                                                               'dbg travel ride vivec'])
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg fly', 'dbg travel walk'))
                          or t.endswith(' fly')])
        # the fight in turns while he lives, waited for by his death, never by a line of the command
        i = texts.index('dbg npcattack %d noloot limit 600' % BOLVYN_REF)
        self.assertEqual(texts[i - 1:i + 3], ['until dead "bolvyn venim" tries 60', texts[i], 'sleep 10', 'end'])
        self.assertFalse([t for t in texts if t.startswith('waitfor line "dbg npcattack')])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (NAVAM_REF, 270749, ARENA_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (QUARTERS_OUT, VENIM_EXIT, DISTRICT_OUT, PIT_DOOR, ARENA_RING):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        # the town map's row: the place its centre gives (tools/world_doors.py town_holders), z over four too
        self.assertEqual([round(v) for v in rows[ARENA_DOOR]['local']] if not isinstance(rows[ARENA_DOOR]['local'], str)
                         else [round(float(v)) for v in rows[ARENA_DOOR]['local'].split()], [944, 1664, 472])
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[DUEL]['stages'] if s['kind'] == 'road'], [1, 1])

    def test_the_rung_passes_with_two_paid_rides_and_the_duel_won(self):
        lines = self.run_duel()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] * 3 + ['reached'] + ['door used'] * 2)
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in (1, 2, 6, 7, 8):
            self.assertIn(('duel', rung), rungs)
        self.assertIn(('duelkept', 9), rungs)
        # the gold read before and after each ride, lower by each fare
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse, back, on = self.SAVED['items']['gold_001'], stage_fare(DUEL, 'striderback'), stage_fare(DUEL, 'stridervivec')
        self.assertEqual(gold, [purse, purse - back, purse - back, purse - back - on])

    def test_the_fight_given_up_while_knocked_down_is_taken_up_again(self):
        v, line = judge(self.run_duel(knocked=2))
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))

    def test_venim_not_moved_to_the_pit_fails_the_fight(self):
        # the ring's script never ran: he lives in Ald-ruhn, and the fight finds no one in this place (rung 2)
        lines = self.run_duel(moved=False)
        v = self.assertFails(lines, 2, 'duel')
        self.assertFalse([x for x in lines if x.startswith('Event: Death (id: bolvyn venim')])

    def test_a_duel_not_won_fails_rung_2(self):
        self.assertFails(self.run_duel(slain=False), 2, 'duel', 'stopped at the limit')

    def test_a_death_without_the_journal_fails_rung_7(self):
        death = ['Event: Death (id: bolvyn venim, reference %d)' % BOLVYN_REF]
        self.assertFails(self.run_duel(death=death), 7, 'duel', 'step failed: waitfor journal B5_VenimHort = 50')

    def test_a_save_without_the_challenge_fails_the_start(self):
        early = dict(self.SAVED, journal=dict(self.SAVED['journal'], B5_VenimHort=0))
        lines = DuelRun(quest=DUEL, total=DUEL_STEPS, saved=early).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert journal B5_VenimHort = 30')

    def test_the_duel_not_kept_over_the_load_fails_rung_9(self):
        lines = self.run_duel(change={('dbg quest B5_VenimHort', 1): {'out': [
            'B5_VenimHort (B5_VenimHort): not started; 5 stages']}})
        self.assertFails(lines, 9, 'duelkept', 'waitfor line "(B5_VenimHort): stage 50 now, active"')


class HortatorTests(unittest.TestCase):
    """Rung 46 as a waypoint entry (quests/main/from_venim_duel_to_redoran_hortator): from the save venim_duel, on foot
    up out of the Arena Pit and the Waistworks and a run over Vivec to its silt strider, two paid rides (Adondasi
    Sadalvel's to Balmora, Selvil Sareloth's to Ald-ruhn) with the gold read before and after, rung 41's road to Sarethi
    Manor; Athyn Sarethi asked by his topic row and its one choice: the Ring of the Hortator, B5_RedoranHort 70, kept
    over redoran_hortator."""

    SAVED = {'map': PIT,
             'journal': dict(DuelTests.SAVED['journal'], B5_VenimHort=50),
             'items': dict(DuelTests.SAVED['items'], gold_001=saved_gold(HORTATOR))}
    PASS = held_by([], 'the road 6 legs, 6 without a teleport; services used: striderback (Travel to Balmora, %d '
                       'gold), strider (Travel to Ald-ruhn, %d gold)' % (stage_fare(HORTATOR, 'striderback'),
                                                                        stage_fare(HORTATOR, 'strider')))

    def run_hortator(self, talks=HORTATOR_TALKS, **kw):
        return TrialsRun(quest=HORTATOR, total=HORTATOR_STEPS, saved=kw.pop('saved', self.SAVED), talks=talks,
                         **kw).log()

    assertFails = tql.LadderTests.assertFails

    def test_the_waypoint_starts_where_the_duel_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(HORTATOR)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'venim_duel', 'from': DUEL})
        self.assertEqual(e['header']['saves'], ['redoran_hortator'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (HORTATOR + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[HORTATOR]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), HORTATOR_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_venim_duel.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_venim_duel.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the start reads the duel's kept state, the Hortator not yet named read there too (the hand-over)
        self.assertEqual(start - kept, set())
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_redoran_hortator.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the keep reads what the next rung's start reads (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76)
        self.assertEqual(again ^ kept, {'assert map %s' % PIT, 'assert map ria304099872',
                                        'assert journal B5_RedoranHort = 70', 'assert journal B8_MeetVivec = 1',
                                        'assert item hortatorring = 1', 'assert item bk_saryoni_note = 1',
                                        'assert item bk_nerevarinenotice = 1', 'assert journal B5_RedoranHort = 0',
                                        'assert journal B6_BeroHort = 0', 'assert item sc_ondusisunhinging = 0'})
        texts = [t for _, t in steps]
        # the two rides by the caravaners' Travel rows and Athyn Sarethi's topic row and its one choice; no item given,
        # journal set, lock opened, kill or teleport by the console
        asked = answers_asked(texts)
        self.assertEqual(asked, ['service:travel', 'service:travel', 'topic:redoran_hortator', 'choice:1', 'goodbye'])
        # (a road leg's own fight with a hostile met on the way, dbg fightallhostiles: the player's attack path)
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(tql.FIGHT_READS) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'addtopic', 'dbg topic',
                                                            'dbg unlock', 'dbg doorlocks', 'dbg god', 'dbg vanish',
                                                            'aw_placed aim', 'dbg aim', 'positioncell'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot but for the two paid rides, the gold read before and after each
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount'))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg goto ref %d walk path' % PIT_UP, 'dbg interact ref %d walk path' % PIT_UP,
            'waitfor map %s timeout 300' % WAISTWORKS,
            'dbg goto ref %d walk path' % WAISTWORKS_OUT, 'dbg interact ref %d walk path' % WAISTWORKS_OUT,
            'waitfor map vivec_city timeout 300',
            'dbg goto ref 363340 run path',
            'player->getitemcount gold_001', 'dbg interact ref 363340 walk path', 'dbg travel ride balmora',
            'waitfor map balmora timeout 300', 'player->getitemcount gold_001',   # after the ride and before the next
            'dbg interact ref 270749 walk path', 'dbg travel ride ald-ruhn',
            'waitfor map vf0801 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref %d run path' % MANOR_DOOR,
            'dbg goto ref %d walk path' % MANOR_DOOR, 'dbg interact ref %d walk path' % MANOR_DOOR,
            'waitfor map rie242a8d69e timeout 300',
            'dbg goto ref %d walk path' % SARETHI_DOOR, 'dbg interact ref %d walk path' % SARETHI_DOOR,
            'waitfor map ria304099872 timeout 300',
            'dbg interact ref %d walk path' % SARETHI_REF])
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg fly', 'dbg travel walk'))
                          or t.endswith(' fly')])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (363340, 270749, MANOR_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (PIT_UP, WAISTWORKS_OUT, SARETHI_DOOR, SARETHI_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[HORTATOR]['stages'] if s['kind'] == 'road'], [1, 1])

    def test_the_rung_passes_with_two_paid_rides_and_the_ring_given(self):
        lines = self.run_hortator()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] * 2 + ['reached'] * 2 + ['door used'] * 2)
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertIn(('hortator', 7), rungs)
        self.assertIn(('hortatorkept', 9), rungs)
        # the gold read before and after each ride, lower by each fare
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse, back, on = (self.SAVED['items']['gold_001'], stage_fare(HORTATOR, 'striderback'),
                           stage_fare(HORTATOR, 'strider'))
        self.assertEqual(gold, [purse, purse - back, purse - back, purse - back - on])
        # the kept stage only rises: 70, 50 and 60 set in that order leave it at 70
        ups = [x for x in lines if x.startswith('Event: Journal updated (id: B5_RedoranHort')]
        self.assertEqual(ups, ['Event: Journal updated (id: B5_RedoranHort, index %d)' % i for i in (70, 50, 60)])

    def test_an_answer_without_the_ring_fails_rung_6(self):
        gifts = [x for x in HORTATOR_GIFTS if 'hortatorring' not in x]
        talks = HORTATOR_TALKS[:1] + (('Redoran Hortator', 5406, gifts),) + HORTATOR_TALKS[2:]
        self.assertFails(self.run_hortator(talks=talks), 6, 'hortator', 'step failed: assert item hortatorring = 1')

    def test_the_council_not_agreed_fails_the_start(self):
        early = dict(self.SAVED, journal=dict(self.SAVED['journal'], B5_VenimHort=30))
        lines = self.run_hortator(saved=early)
        self.assertFails(lines, 0, 'start', 'step failed: assert journal B5_VenimHort = 50')

    def test_an_answer_without_stage_70_fails_rung_7(self):
        # the gifts and the lower entries without the notice's 70: the stage stays at 60
        gifts = [x for x in HORTATOR_GIFTS if 'B5_RedoranHort, index 70' not in x]
        talks = HORTATOR_TALKS[:1] + (('Redoran Hortator', 5406, gifts),) + HORTATOR_TALKS[2:]
        self.assertFails(self.run_hortator(talks=talks), 7, 'hortator',
                         'step failed: waitfor journal B5_RedoranHort = 70')

    def test_the_hortator_not_kept_over_the_load_fails_rung_9(self):
        lines = self.run_hortator(change={('dbg quest B5_RedoranHort', 1): {'out': [
            'B5_RedoranHort (B5_RedoranHort): not started; 4 stages']}})
        self.assertFails(lines, 9, 'hortatorkept', 'waitfor line "(B5_RedoranHort): stage 70 now, finished"')

    def test_the_hortator_read_back_active_fails_rung_9(self):
        # the add-ons' finished mark lost from the build's journal table
        lines = self.run_hortator(change={('dbg quest B5_RedoranHort', 1): {'out': [
            'Redoran Hortator (B5_RedoranHort): stage 70 now, active; 4 stages']}})
        self.assertFails(lines, 9, 'hortatorkept', 'waitfor line "(B5_RedoranHort): stage 70 now, finished"')


class BeroTests(unittest.TestCase):
    """Rung 47 as a waypoint entry (quests/main/from_redoran_hortator_to_bero_vote): from the save redoran_hortator, on
    foot out of Sarethi Manor to Llether Vari's shop in the Manor District, six Open scrolls bought on his Barter page,
    out of the District and a run over Ald-ruhn to its silt strider, two paid rides (Navam Veran's to Balmora, Selvil
    Sareloth's to Vivec) with the gold read before and after, on foot over Vivec to St. Olms and down into the Haunted
    Manor; its inner door's lock opened by the scrolls cast until it reads 0, the door used (into its own room), the
    hinged door crossed; Dram Bero asked by his topic row and its second choice: his vote, B6_BeroHort 50, kept over
    bero_vote."""

    SAVED = {'map': 'ria304099872',
             'journal': dict(HortatorTests.SAVED['journal'], B5_RedoranHort=70, B8_MeetVivec=1),
             # rung 29 cast the last Open scroll (quests/main/seg_kept_milo_freed: sc_ondusisunhinging 0)
             'items': dict(HortatorTests.SAVED['items'], gold_001=saved_gold(BERO), hortatorring=1, bk_saryoni_note=1,
                           bk_nerevarinenotice=1, sc_ondusisunhinging=0)}
    PASS = held_by([], 'the road 10 legs, 10 without a teleport; magic items cast: beroopen (sc_ondusisunhinging); '
                       'services used: striderback (Travel to Balmora, %d gold), stridervivec (Travel to Vivec, %d '
                       'gold); purchases played: scrollbuy (6 sc_ondusisunhinging from Llether Vari for %d gold)' % (
                           stage_fare(BERO, 'striderback'), stage_fare(BERO, 'stridervivec'),
                           paid('llether vari', 'sc_ondusisunhinging', 6, BERO)))

    def run_bero(self, **kw):
        return BeroRun(quest=BERO, total=BERO_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = tqp.MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_where_the_hortator_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(BERO)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'redoran_hortator', 'from': HORTATOR})
        self.assertEqual(e['header']['saves'], ['bero_vote'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (BERO + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[BERO]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), BERO_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_redoran_hortator.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_redoran_hortator.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the start reads the Hortator's kept state, Dram Bero not yet asked and no Open scroll left from rung 29, both
        # read there too (the hand-over)
        self.assertEqual(start - kept, set())
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_bero_vote.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the keep reads what the next rung's start reads (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76)
        self.assertEqual(again ^ kept, {'assert map ria304099872', 'assert map %s' % HAUNTED,
                                        'assert journal B6_BeroHort = 50', 'assert journal B6_BeroHort = 0',
                                        'assert item sc_ondusisunhinging = 0', 'assert journal B1_UnifyUrshilaku = 0'})
        texts = [t for _, t in steps]
        # the Barter page's goodbye, the two rides by the caravaners' Travel rows and Dram Bero's topic row and its
        # second choice; no item given, journal set, lock opened, kill or teleport by the console
        asked = answers_asked(texts)
        self.assertEqual(asked, ['goodbye', 'service:travel', 'service:travel', 'topic:hlaalu_hortator', 'choice:2',
                                 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(tql.FIGHT_READS) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'addtopic', 'dbg topic',
                                                            'dbg unlock', 'dbg doorlocks', 'dbg god', 'dbg vanish',
                                                            'aw_placed aim', 'dbg aim', 'positioncell'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # the door's lock only read (the lock under the crosshair, as its focus box shows it), never set by the console
        self.assertEqual({t for t in texts if t.startswith('dbg door ')}, {'dbg door security'})
        # on foot but for the two paid rides, the gold read before and after each
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount', 'dbg view walk '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg goto ref %d walk path' % SARETHI_EXIT, 'dbg interact ref %d walk path' % SARETHI_EXIT,
            'waitfor map rie242a8d69e timeout 300',
            'dbg goto ref %d walk path' % LLETHER_DOOR, 'dbg interact ref %d walk path' % LLETHER_DOOR,
            'waitfor map %s timeout 300' % LLETHER_SHOP,
            'dbg interact ref %d walk path' % LLETHER_REF,
            'dbg goto ref %d walk path' % LLETHER_OUT, 'dbg interact ref %d walk path' % LLETHER_OUT,
            'waitfor map rie242a8d69e timeout 300',
            'dbg goto ref %d walk path' % DISTRICT_OUT, 'dbg interact ref %d walk path' % DISTRICT_OUT,
            'waitfor map vf0881 timeout 300',
            'dbg goto ref %d run path' % NAVAM_REF,
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % NAVAM_REF, 'dbg travel ride balmora',
            'waitfor map balmora timeout 300', 'player->getitemcount gold_001',   # after the ride and before the next
            'dbg interact ref 270749 walk path', 'dbg travel ride vivec',
            'waitfor map vivec_city timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref %d walk path' % OLMS_DOOR, 'dbg interact ref %d walk path' % OLMS_DOOR,
            'waitfor map %s timeout 300' % OLMS_PLAZA,
            'dbg goto ref %d walk path' % MANOR_DOWN, 'dbg interact ref %d walk path' % MANOR_DOWN,
            'waitfor map %s timeout 300' % HAUNTED,
            'dbg goto ref %d walk path' % BERO_DOOR, 'dbg interact ref %d walk path' % BERO_DOOR,
            'dbg goto ref %d walk path' % BERO_HINGE, 'dbg interact ref %d walk path' % BERO_HINGE,
            'dbg view walk %d %d' % BeroRun.NEAR, 'dbg view walk %d %d' % BeroRun.FAR,
            'dbg interact ref %d walk path' % BERO_REF])
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg fly', 'dbg travel walk'))
                          or t.endswith(' fly')])
        # the scrolls cast in turns, each read back by the lock (a command step of its own, so the loop's end sees its
        # line), six at most, one per scroll bought
        i = texts.index('until line "lock 0 (data 50)" tries 6')
        self.assertEqual(texts[i + 1:i + 7], ['-attack', 'sleep 1', '+attack', 'waitfor line "(cast once): " timeout 30',
                                              'dbg door security', 'end'])
        self.assertEqual(sum(c for item, c in ql_stage(BERO, 'scrollbuy')['wares'] if item == 'sc_ondusisunhinging'), 6)
        # the inner door's leg ends on the use's own outcome, never on the map (the same one before and after)
        leg = texts[texts.index('echo ladder berodoor: leg 1 of 2, the Haunted Manor\'s inner door used, a load door into '
                                'the same room, reference %d' % BERO_DOOR):
                    texts.index('echo ladder berodoor: leg 2 of 2, through the hinged door on the way, reference %d'
                                % BERO_HINGE)]
        i = leg.index('until line "interact: done: door used" tries 4')
        self.assertIn('dbg interact ref %d walk path' % BERO_DOOR, leg[i:i + 8])
        self.assertFalse([t for t in leg if t.startswith(('until map ', 'waitfor map '))])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (NAVAM_REF, 270749, OLMS_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (SARETHI_EXIT, LLETHER_DOOR, LLETHER_REF, LLETHER_OUT, DISTRICT_OUT, MANOR_DOWN, BERO_DOOR, BERO_HINGE,
                    BERO_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[BERO]['stages'] if s['kind'] == 'road'], [1, 1, 1, 1])

    def test_the_rung_passes_with_the_door_opened_and_bero_asked(self):
        lines = self.run_bero()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] * 4 + ['reached'] + ['door used'] * 2 +
                         ['reached', 'door used', 'door opened'])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertIn(('bero', 7), rungs)
        self.assertIn(('berokept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:hlaalu hortator: topic "Hlaalu Hortator", INFO entry 5501',
            'choice:2: topic "Hlaalu Hortator", INFO entry 5502'])
        # the gold read before and after each ride, lower by each fare, after the six scrolls
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse = self.SAVED['items']['gold_001'] - paid('llether vari', 'sc_ondusisunhinging', 6, BERO)
        back, on = stage_fare(BERO, 'striderback'), stage_fare(BERO, 'stridervivec')
        self.assertEqual(gold, [purse, purse - back, purse - back, purse - back - on])
        # one scroll failed (the ladder's first cast), the second opened the lock: four left
        self.assertEqual([x for x in lines if x.startswith('Used Scroll')], [
            "Used Scroll of Ondusi's Unhinging (cast once): 1 effects, 5 left.",
            "Used Scroll of Ondusi's Unhinging (cast once): 1 effects, 4 left."])

    def test_the_lock_opened_by_the_first_or_the_last_scroll_passes(self):
        for fails in (0, 5):
            with self.subTest(fails=fails):
                lines = self.run_bero(fails=fails)
                v, line = judge(lines)
                self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
                self.assertEqual(len([x for x in lines if x.startswith('Used Scroll')]), fails + 1)

    def test_six_scrolls_that_never_open_the_lock_fail_the_cast_stage(self):
        lines = self.run_bero(fails=6)
        self.assertFailsOutside(lines, 'beroopen', 'step failed: ', 'until line "lock 0 (data 50)" tries 6')
        self.assertFalse([x for x in lines if x.startswith('interact: start: door in_velothismall_ndoor_01, reference '
                                                           '%d' % BERO_DOOR)])

    def test_the_old_report_of_the_door_into_its_own_room_fails_its_leg(self):
        # before INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75 the watch said nothing happened (the map the same before and
        # after): four uses, the leg fails by name and Dram Bero is never asked
        lines = self.run_bero(same=True)
        self.assertFails(lines, 2, 'berodoor', 'leg 1 of 2', 'until line "interact: done: door used" tries 4')
        self.assertFalse([x for x in lines if x.startswith('interact: start: person dram bero')])

    def test_a_hinged_door_that_never_opens_fails_its_leg(self):
        lines = self.run_bero(shut=True)
        self.assertFails(lines, 2, 'berodoor', 'leg 2 of 2', 'until line "interact: done: door opened" tries 4')

    def test_too_little_gold_for_the_scrolls_fails_the_buy(self):
        poor = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=100))
        lines = self.run_bero(saved=poor)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage scrollbuy, outside the ladder): '),
                        '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person navam veran')])

    def test_a_save_with_scrolls_left_fails_the_start(self):
        left = dict(self.SAVED, items=dict(self.SAVED['items'], sc_ondusisunhinging=2))
        self.assertFails(self.run_bero(saved=left), 0, 'start', 'step failed: assert item sc_ondusisunhinging = 0')

    def test_an_answer_without_the_vote_fails_rung_7(self):
        talks = BERO_TALKS[:1] + (('Hlaalu Hortator', 5503, []),) + BERO_TALKS[2:]
        self.assertFails(self.run_bero(talks=talks), 7, 'bero', 'step failed: waitfor journal B6_BeroHort = 50')

    def test_the_vote_not_kept_over_the_load_fails_rung_9(self):
        lines = self.run_bero(change={('dbg quest B6_BeroHort', 1): {'out': [
            'Hlaalu Hortator (B6_BeroHort): not started; 3 stages']}})
        self.assertFails(lines, 9, 'berokept', 'waitfor line "(B6_BeroHort): stage 50 now, active"')


class NamingTests(unittest.TestCase):
    """Rung 48 as a waypoint entry (quests/main/from_bero_vote_to_urshilaku_nerevarine): from the save bero_vote, out of
    St. Olms' Haunted Manor on foot (the hinged door, the back rooms' door into the same room, the front door, the
    Plaza's west door), a run to Vivec's silt strider, three paid rides (Adondasi Sadalvel's to Balmora, Selvil
    Sareloth's to Ald-ruhn, Navam Veran's to Khuul) with the gold read before and after, the run east to the Urshilaku
    camp and into the Ashkhan's yurt; Sul-Matuul asked for his counsel (B1_UnifyUrshilaku 1), the need, the curse of
    Dagoth Ur, the False Gods, the Moon-and-Star and the duty (5 to 25), then to name the player (50, the Teeth), kept
    over urshilaku_nerevarine."""

    SAVED = {'map': HAUNTED,
             'journal': dict(BeroTests.SAVED['journal'], B6_BeroHort=50),
             # the Open scrolls bero_vote holds are the rolls' (one to six cast): the ladder's run cast two
             'items': dict(BeroTests.SAVED['items'], gold_001=saved_gold(NAMING), sc_ondusisunhinging=4)}
    PASS = held_by([], 'the road 9 legs, 9 without a teleport; services used: striderback (Travel to Balmora, %d gold), '
                       'strider (Travel to Ald-ruhn, %d gold), striderkhuul (Travel to Khuul, %d gold)' % (
                           stage_fare(NAMING, 'striderback'), stage_fare(NAMING, 'strider'),
                           stage_fare(NAMING, 'striderkhuul')))

    def run_naming(self, **kw):
        return NamingRun(quest=NAMING, total=NAMING_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = tqp.MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_where_the_bero_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(NAMING)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'bero_vote', 'from': BERO})
        self.assertEqual(e['header']['saves'], ['urshilaku_nerevarine'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (NAMING + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[NAMING]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), NAMING_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_bero_vote.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_bero_vote.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the start reads Dram Bero's kept state, Sul-Matuul's naming not begun read there too (the hand-over)
        self.assertEqual(start - kept, set())
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_urshilaku_nerevarine.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map %s' % HAUNTED, 'assert map ridb50846d67',
                                        'assert journal B1_UnifyUrshilaku = 50', 'assert item teeth = 1',
                                        'assert journal B1_UnifyUrshilaku = 0'})
        texts = [t for _, t in steps]
        # the three rides by the caravaners' Travel rows and Sul-Matuul's rows in the order his answers name them; no
        # item given, journal set, lock opened, kill or teleport by the console
        asked = answers_asked(texts)
        self.assertEqual(asked, ['service:travel'] * 3 + [
            'topic:counsel_of_sul-matuul', 'choice:1', 'topic:urshilaku_nerevarine', 'topic:need',
            'topic:curse_of_dagoth_ur', 'topic:false_gods', 'topic:moon-and-star', 'topic:duty',
            'topic:urshilaku_nerevarine', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(tql.FIGHT_READS) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door '))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'addtopic', 'dbg topic',
                                                            'dbg unlock', 'dbg doorlocks', 'dbg god', 'dbg vanish',
                                                            'aw_placed aim', 'dbg aim', 'positioncell'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg fly', 'dbg travel walk'))
                          or t.endswith(' fly')])
        # on foot but for the three paid rides, the gold read before and after each
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount', 'dbg view walk '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg goto ref %d walk path' % BERO_HINGE, 'dbg interact ref %d walk path' % BERO_HINGE,
            'dbg view walk %d %d' % BeroRun.FAR, 'dbg view walk %d %d' % BeroRun.NEAR,
            'dbg goto ref %d walk path' % MANOR_BACK, 'dbg interact ref %d walk path' % MANOR_BACK,
            'dbg goto ref %d walk path' % MANOR_FRONT, 'dbg interact ref %d walk path' % MANOR_FRONT,
            'waitfor map %s timeout 300' % OLMS_PLAZA,
            'dbg goto ref %d walk path' % PLAZA_WEST, 'dbg interact ref %d walk path' % PLAZA_WEST,
            'waitfor map vivec_city timeout 300',
            'dbg goto ref %d run path' % ADONDASI_REF,
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % ADONDASI_REF, 'dbg travel ride balmora',
            'waitfor map balmora timeout 300', 'player->getitemcount gold_001',
            'dbg interact ref %d walk path' % SELVIL_REF, 'dbg travel ride ald-ruhn',
            'waitfor map vf0801 timeout 300', 'player->getitemcount gold_001',
            'dbg interact ref %d walk path' % NAVAM_REF, 'dbg travel ride khuul',
            'waitfor map vf0267 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref %d run path' % ASHKHAN_DOOR,
            'dbg goto ref %d walk path' % ASHKHAN_DOOR, 'dbg interact ref %d walk path' % ASHKHAN_DOOR,
            'waitfor map ridb50846d67 timeout 300',
            'dbg goto ref %d walk path' % SUL_MATUUL_REF, 'dbg interact ref %d walk path' % SUL_MATUUL_REF])
        # the back rooms' door into the same room ends its leg on the use's own outcome, never on a map
        leg = texts[texts.index('echo ladder manorout: leg 3 of 4, the back rooms\' door used, a load door into the '
                                'same room, reference %d' % MANOR_BACK):
                    texts.index('echo ladder manorout: leg 4 of 4, through the front of the Haunted Manor to its door up '
                                'to St. Olms Plaza, reference %d' % MANOR_FRONT)]
        self.assertIn('until line "interact: done: door used" tries 4', leg)
        self.assertFalse([t for t in leg if t.startswith(('until map ', 'waitfor map '))])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (ADONDASI_REF, SELVIL_REF, NAVAM_REF, ASHKHAN_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (BERO_HINGE, MANOR_BACK, MANOR_FRONT, PLAZA_WEST, SUL_MATUUL_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[NAMING]['stages'] if s['kind'] == 'road'], [1, 1, 1])

    def test_the_rung_passes_with_three_paid_rides_and_the_naming(self):
        lines = self.run_naming()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], [
            'door opened', 'reached', 'door used', 'door used', 'door used', 'reached', 'reached', 'door used',
            'reached'])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertIn(('urshilakukept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:counsel of sul-matuul: topic "counsel of Sul-Matuul", INFO entry 4801',
            'choice:1: topic "counsel of Sul-Matuul", INFO entry 4802',
            'topic:urshilaku nerevarine: topic "Urshilaku Nerevarine", INFO entry 4803',
            'topic:need: topic "need", INFO entry 4804',
            'topic:curse of dagoth ur: topic "curse of Dagoth Ur", INFO entry 4805',
            'topic:false gods: topic "False Gods", INFO entry 4806',
            'topic:moon-and-star: topic "Moon-and-Star", INFO entry 4807',
            'topic:duty: topic "duty", INFO entry 4808',
            'topic:urshilaku nerevarine: topic "Urshilaku Nerevarine", INFO entry 4809'])
        # the gold read before and after each ride, lower by each fare
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse = self.SAVED['items']['gold_001']
        a, s, k = (stage_fare(NAMING, 'striderback'), stage_fare(NAMING, 'strider'),
                   stage_fare(NAMING, 'striderkhuul'))
        self.assertEqual(gold, [purse, purse - a, purse - a, purse - a - s, purse - a - s, purse - a - s - k])
        # each index rises from the one before: 1, 5, 10, 15, 20, 25, 50
        ups = [int(x.split()[-1].rstrip(')')) for x in lines
               if x.startswith('Event: Journal updated (id: B1_UnifyUrshilaku')]
        self.assertEqual(ups, [1, 5, 10, 15, 20, 25, 50])

    def test_the_leaf_shut_after_the_load_passes(self):
        v, line = judge(self.run_naming(open_at_start=False))
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))

    def test_a_hinged_door_that_never_opens_fails_its_leg(self):
        lines = self.run_naming(shut=True)
        self.assertFails(lines, 2, 'manorout', 'leg 1 of 4', 'until line "interact: done: door opened" tries 4')

    def test_the_old_report_of_the_back_rooms_door_fails_its_leg(self):
        lines = self.run_naming(same=True)
        self.assertFails(lines, 2, 'manorout', 'leg 3 of 4', 'until line "interact: done: door used" tries 4')
        self.assertFalse([x for x in lines if x.startswith('interact: start: person adondasi sadalvel')])

    def test_a_save_with_the_naming_begun_fails_the_start(self):
        begun = dict(self.SAVED, journal=dict(self.SAVED['journal'], B1_UnifyUrshilaku=1))
        self.assertFails(self.run_naming(saved=begun), 0, 'start',
                         'step failed: assert journal B1_UnifyUrshilaku = 0')

    def test_an_answer_without_the_teeth_fails_the_naming(self):
        named = [x for x in NAMED_EVENTS if 'teeth' not in x]
        talks = NAMED_TALKS[:8] + (('Urshilaku Nerevarine', 4809, named),) + NAMED_TALKS[9:]
        lines = self.run_naming(talks=talks)
        v, line = judge(lines)
        self.assertIn('(stage named', line, '\n'.join(v.lines()))
        self.assertIn('assert item teeth = 1', line)

    def test_an_answer_without_stage_50_fails_rung_7(self):
        named = [x for x in NAMED_EVENTS if 'B1_UnifyUrshilaku, index 50' not in x]
        talks = NAMED_TALKS[:8] + (('Urshilaku Nerevarine', 4809, named),) + NAMED_TALKS[9:]
        self.assertFails(self.run_naming(talks=talks), 7, 'named',
                         'step failed: waitfor journal B1_UnifyUrshilaku = 50')

    def test_the_curse_answered_without_its_index_fails_rung_7(self):
        talks = NAMED_TALKS[:4] + (('curse of Dagoth Ur', 4805, []),) + NAMED_TALKS[5:]
        lines = self.run_naming(talks=talks)
        self.assertFails(lines, 7, 'curse', 'step failed: waitfor journal B1_UnifyUrshilaku = 10')
        # the run stops there: the False Gods never asked
        self.assertFalse([x for x in lines if x.startswith('Event: Journal updated (id: B1_UnifyUrshilaku, index 15)')])
        self.assertTrue([x for x in lines if x.startswith('Event: Journal updated (id: B1_UnifyUrshilaku, index 5)')])

    def test_the_naming_read_back_active_fails_rung_9(self):
        lines = self.run_naming(change={('dbg quest B1_UnifyUrshilaku', 1): {'out': [
            'Urshilaku Nerevarine (B1_UnifyUrshilaku): stage 50 now, active; 7 stages']}})
        self.assertFails(lines, 9, 'urshilakukept', 'waitfor line "(B1_UnifyUrshilaku): stage 50 now, finished"')


class SinnammuTests(unittest.TestCase):
    """Rung 49 as a waypoint entry (quests/main/from_urshilaku_nerevarine_to_sinnammu_asked): from the save
    urshilaku_nerevarine, out of the Ashkhan's yurt and a run west to Khuul's dock, Talmeni Drethan's ship to Dagon Fel
    with the gold read before and after, on foot up to Heifnir's shop where the Bonebiter Bow and the two Scrolls of
    Vitality are sold, a run back to the dock, Haema Farseer's ship to Tel Mora and Tonas Telvani's boat to Vos, a run
    up to Vos' signpost and north to the Ahemmusa camp; the gulakhan Dutadalk asked on the Nerevarine (B2b_Dutadalk 1), then Sinnammu Mirpal on the
    Nerevarine, its second choice, the safe place (B2_AhemmusaSafe 1) and to make it safe (5), kept over
    sinnammu_asked."""

    SAVED = {'map': 'ridb50846d67',
             'journal': dict(NamingTests.SAVED['journal'], B1_UnifyUrshilaku=50),
             'items': dict(NamingTests.SAVED['items'], gold_001=saved_gold(SINNAMMU), teeth=1)}
    PASS = held_by([], 'the road 12 legs, 12 without a teleport; services used: shipdagon (Travel to Dagon Fel, %d '
                       'gold), shipmora (Travel to Tel Mora, %d gold), boatvos (Travel to Vos, %d gold); sales played: %s'
                       % (stage_fare(SINNAMMU, 'shipdagon'), stage_fare(SINNAMMU, 'shipmora'),
                          stage_fare(SINNAMMU, 'boatvos'),
                          ', '.join('sale (%d %s to Heifnir for %d gold)' % (n, item, sum(each))
                                    for item, n, each in stage_sales(SINNAMMU, 'sale'))))

    def run_sinnammu(self, **kw):
        return SinnammuRun(quest=SINNAMMU, total=SINNAMMU_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = tqp.MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_where_the_naming_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(SINNAMMU)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'urshilaku_nerevarine', 'from': NAMING})
        self.assertEqual(e['header']['saves'], ['sinnammu_asked'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (SINNAMMU + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[SINNAMMU]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), SINNAMMU_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_urshilaku_nerevarine.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_urshilaku_nerevarine.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the start reads Sul-Matuul's kept naming, the Ahemmusa not yet asked and the two things to sell carried
        self.assertEqual(start - kept, {'assert journal B2_AhemmusaSafe = 0', 'assert journal B2b_Dutadalk = 0',
                                        'assert item bonebiter_bow_unique = 1', 'assert item sc_vitality = 2'})
        # those four read by rung 48's entry right after its keep segment, whose call is one part of 64 steps already
        # (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76)
        bero = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/from_bero_vote_to_urshilaku_nerevarine.awdbg')]
        after = bero[bero.index('call quests/main/seg_kept_urshilaku_nerevarine') + 1:bero.index('call quests/main/seg_end')]
        self.assertLessEqual(start - kept, set(after))
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_sinnammu_asked.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map ridb50846d67', 'assert map %s' % AHEMMUSA_WISE,
                                        'assert journal B2b_Dutadalk = 1',
                                        'assert item bonebiter_bow_unique = 0', 'assert item sc_vitality = 0',
                                        'assert journal B2_AhemmusaSafe = 5', 'assert item p_restore_agility_s = 4',
                                        'assert item p_invisibility_s = 0'})
        # the House Dagoth cup kept (Sul-Matuul's third trial names it): never sold, read again after the load
        self.assertIn('assert item misc_goblet_dagoth = 1', again)
        texts = [t for _, t in steps]
        self.assertFalse([t for t in texts if 'misc_goblet_dagoth' in t and t.startswith('dbg barter')])
        # the three boats by the shipmasters' Travel rows, Heifnir's Barter page closed by its goodbye, Dutadalk's
        # Nerevarine, Sinnammu Mirpal's rows in the order her answers name them; no item given, journal set, lock
        # opened, kill, persuasion, disposition or teleport by the console
        asked = answers_asked(texts)
        self.assertEqual(asked, ['service:travel', 'goodbye', 'service:travel', 'service:travel', 'topic:nerevarine',
                                 'goodbye', 'topic:nerevarine', 'choice:2', 'topic:safe_place', 'topic:make_it_safe',
                                 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(tql.FIGHT_READS) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door '))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'addtopic', 'dbg topic',
                                                            'dbg unlock', 'dbg doorlocks', 'dbg god', 'dbg vanish',
                                                            'aw_placed aim', 'dbg aim', 'positioncell'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()
                          or '->moddisposition' in t.lower() or 'persuade:' in t])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg fly', 'dbg travel walk'))
                          or t.endswith(' fly')])
        # on foot and by the run key but for the three paid boats, the gold read before and after each; the sale in
        # Dagon Fel before the second ship; from Vos' dock by the signpost on the road north, the straight way over the
        # bay never taken
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount', 'dbg barter sell '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg interact ref 130270 walk path', 'waitfor map vf0747 timeout 300',
            'dbg goto ref 470782 run path',
            'player->getitemcount gold_001', 'dbg interact ref 470782 walk path', 'dbg travel ride dagon fel',
            'waitfor map vf1539 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref %d walk path' % HEIFNIR_DOOR, 'dbg interact ref %d walk path' % HEIFNIR_DOOR,
            'waitfor map %s timeout 300' % HEIFNIR_SHOP,
            'dbg interact ref %d walk path' % HEIFNIR_REF, 'dbg barter sell bonebiter_bow_unique 1',
            'dbg barter sell sc_vitality 2',
            'dbg goto ref %d walk path' % HEIFNIR_OUT, 'dbg interact ref %d walk path' % HEIFNIR_OUT,
            'waitfor map vf1539 timeout 300', 'dbg goto ref %d run path' % HAEMA_REF,
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % HAEMA_REF, 'dbg travel ride tel mora',
            'waitfor map vf2141 timeout 300', 'player->getitemcount gold_001',   # (read again before the boat)
            'dbg interact ref %d walk path' % TONAS_REF, 'dbg travel ride vos',
            'waitfor map vf2052 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref %d run path' % VOS_SIGN, 'dbg goto ref %d run path' % DUTADALK_DOOR,
            'dbg goto ref %d walk path' % DUTADALK_DOOR, 'dbg interact ref %d walk path' % DUTADALK_DOOR,
            'waitfor map %s timeout 300' % DUTADALK_YURT,
            'dbg goto ref %d walk path' % DUTADALK_REF, 'dbg interact ref %d walk path' % DUTADALK_REF,
            'dbg goto ref %d walk path' % DUTADALK_OUT, 'dbg interact ref %d walk path' % DUTADALK_OUT,
            'waitfor map vf1990 timeout 300',
            'dbg goto ref %d walk path' % AHEMMUSA_WISE_DOOR, 'dbg interact ref %d walk path' % AHEMMUSA_WISE_DOOR,
            'waitfor map %s timeout 300' % AHEMMUSA_WISE,
            'dbg goto ref %d walk path' % SINNAMMU_REF, 'dbg interact ref %d walk path' % SINNAMMU_REF])
        # the courtesy before Sinnammu Mirpal: Dutadalk's journal waited for before her yurt's door is used
        self.assertLess(texts.index('waitfor journal B2b_Dutadalk = 1 timeout 10'),
                        texts.index('dbg interact ref %d walk path' % AHEMMUSA_WISE_DOOR))
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (470782, HAEMA_REF, HEIFNIR_DOOR, TONAS_REF, VOS_SIGN, DUTADALK_DOOR, AHEMMUSA_WISE_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (HEIFNIR_REF, HEIFNIR_OUT, DUTADALK_REF, DUTADALK_OUT, SINNAMMU_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[SINNAMMU]['stages'] if s['kind'] == 'road'],
                         [1, 1, 1, 1, 1])
        # the sale is of what the run carries there, at the offered price, and the stage's check is the ledger's purse
        spec = ql_stage(SINNAMMU, 'sale')
        for item, n in spec['wares']:
            self.assertEqual(self.SAVED['items'].get(item, 0), n, item)
        sale = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_sell_heifnir_spares.awdbg')]
        self.assertIn('waitfor item gold_001 >= %d timeout 10' % ledger_points(SINNAMMU)[(SINNAMMU, 'sale')], sale)
        self.assertLess(sum(sum(each) for _, _, each in stage_sales(SINNAMMU, 'sale')), MERCHANT_GOLD['heifnir'])
        # the sale comes before the second ship: the purse its fare is paid from is the first ship's rest and the sale
        order = [s['id'] for s in ql.QUESTS[SINNAMMU]['stages']]
        self.assertLess(order.index('sale'), order.index('shipmora'))
        self.assertGreater(ledger_points(SINNAMMU)[(SINNAMMU, 'shipmora')], 3 * stage_fare(SINNAMMU, 'shipmora'))

    def test_the_rung_passes_with_three_boats_the_sale_and_sinnammus_price(self):
        lines = self.run_sinnammu()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], [
            'door used', 'reached', 'door used', 'door used', 'reached', 'reached', 'reached', 'door used', 'reached',
            'door used', 'door used', 'reached'])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertIn(('courtesy', 7), rungs)
        self.assertIn(('makesafe', 7), rungs)
        self.assertIn(('sinnammukept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:nerevarine: topic "Nerevarine", INFO entry 4901',
            'topic:nerevarine: topic "Nerevarine", INFO entry 4902',
            'choice:2: topic "Nerevarine", INFO entry 4903',
            'topic:safe place: topic "safe place", INFO entry 4904',
            'topic:make it safe: topic "make it safe", INFO entry 4905'])
        # the gold read before and after each boat, lower by each fare, the sale's gold between the first and the second
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse = self.SAVED['items']['gold_001']
        d, m, v_ = (stage_fare(SINNAMMU, 'shipdagon'), stage_fare(SINNAMMU, 'shipmora'),
                    stage_fare(SINNAMMU, 'boatvos'))
        sold = sum(sum(each) for _, _, each in stage_sales(SINNAMMU, 'sale'))
        self.assertEqual(gold, [purse, purse - d, purse - d + sold, purse - d + sold - m, purse - d + sold - m,
                                purse - d + sold - m - v_])
        # the journals rise from the courtesy to the price: B2b_Dutadalk 1, then B2_AhemmusaSafe 1 and 5
        ups = [x for x in lines if x.startswith('Event: Journal updated (id: B2')]
        self.assertEqual(ups, ['Event: Journal updated (id: B2b_Dutadalk, index 1)',
                               'Event: Journal updated (id: B2_AhemmusaSafe, index 1)',
                               'Event: Journal updated (id: B2_AhemmusaSafe, index 5)'])

    def test_a_save_with_the_ahemmusa_begun_fails_the_start(self):
        begun = dict(self.SAVED, journal=dict(self.SAVED['journal'], B2_AhemmusaSafe=1))
        self.assertFails(self.run_sinnammu(saved=begun), 0, 'start', 'step failed: assert journal B2_AhemmusaSafe = 0')

    def test_a_save_without_the_bow_fails_the_start(self):
        sold = dict(self.SAVED, items=dict(self.SAVED['items'], bonebiter_bow_unique=0))
        self.assertFails(self.run_sinnammu(saved=sold), 0, 'start',
                         'step failed: assert item bonebiter_bow_unique = 1')

    def test_too_little_gold_for_the_first_ship_fails_its_ride(self):
        poor = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=stage_fare(SINNAMMU, 'shipdagon') - 1))
        lines = self.run_sinnammu(saved=poor)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage shipdagon, outside the ladder): '),
                        '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person haema farseer')])

    def test_a_sale_below_the_ledger_fails_the_sale_stage(self):
        # Heifnir's offers lower than the model's (a scroll worth half): the gold check after the sale stops the run
        # before the second ship, never a purse the next rungs do not have
        with mock.patch.dict(SOLD, {'sc_vitality': ('Scroll of Vitality', 56)}):
            lines = self.run_sinnammu()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage sale, outside the ladder): '), '\n'.join(v.lines()))
        self.assertIn('waitfor item gold_001 >= ', line)
        self.assertFalse([x for x in lines if x.startswith('interact: start: person haema farseer')])

    def test_dutadalk_answered_without_his_index_fails_rung_7(self):
        # without the courtesy's journal the run never goes on to Sinnammu Mirpal, who would refuse to speak of it
        talks = (('Nerevarine', 4901, []),) + SINNAMMU_TALKS[1:]
        lines = self.run_sinnammu(talks=talks)
        self.assertFails(lines, 7, 'courtesy', 'step failed: waitfor journal B2b_Dutadalk = 1')
        self.assertFalse([x for x in lines if x.startswith('interact: start: person sinnammu mirpal')])

    def test_the_safe_place_answered_without_its_index_fails_rung_7(self):
        talks = SINNAMMU_TALKS[:4] + (('safe place', 4904, []),) + SINNAMMU_TALKS[5:]
        lines = self.run_sinnammu(talks=talks)
        self.assertFails(lines, 7, 'safeplace', 'step failed: waitfor journal B2_AhemmusaSafe = 1')
        self.assertFalse([x for x in lines if x.startswith('Event: Journal updated (id: B2_AhemmusaSafe, index 5)')])

    def test_the_price_read_back_finished_fails_rung_9(self):
        lines = self.run_sinnammu(change={('dbg quest B2_AhemmusaSafe', 1): {'out': [
            'Ahemmusa Nerevarine (B2_AhemmusaSafe): stage 5 now, finished; 11 stages']}})
        self.assertFails(lines, 9, 'sinnammukept', 'waitfor line "(B2_AhemmusaSafe): stage 5 now, active"')

    def test_the_rung_is_kept_as_the_named_save_file(self):
        # the kept segment saves to the named file and loads it by its name (mechanics/saves/console_named_save); its
        # saves row is that file, which rung 50's session loads (its start "save file sinnammu_asked from ..."); the
        # rung's own start is still rung 48's quicksave
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_sinnammu_asked.awdbg')]
        self.assertIn('call mechanics/saves/console_named_save sinnammu_asked', kept)
        self.assertFalse([t for t in kept if 'console_quick' in t or t in ('aw_quicksave', 'aw_quickload')])
        lines = self.run_sinnammu()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/sinnammu_asked.aws',
            'dbg loadgame: loading file saves/files/sinnammu_asked.aws', 'Game restored: Hors.'])
        self.assertFalse([x for x in lines if x.startswith('Saved Quicksave')])
        # the evidence the ladder asks of the kept stage: the file's own lines, never the quicksave's
        spec = next(s for s in ql.QUESTS[SINNAMMU]['stages'] if s['id'] == 'sinnammukept')
        self.assertEqual([what for _, what in spec['lines']][:3], [
            'the named save file written (the waypoint save sinnammu_asked)', 'the named save file loaded',
            'the save restored'])

    def test_an_image_without_the_consoles_saves_fails_rung_9_for_the_file(self):
        # an older image quick saves and loads in the named save's else branch: the journals hold, but no named file
        # is written for rung 50 to start from, so the kept stage fails for its line
        lines = self.run_sinnammu(console_saves=False)
        self.assertTrue([x for x in lines if x.startswith('Saved Quicksave')])
        self.assertFails(lines, 9, 'sinnammukept', 'no line for the named save file written (the waypoint save '
                                                   'sinnammu_asked), the named save file loaded')

    def test_a_named_file_the_game_does_not_load_fails_rung_9(self):
        lines = self.run_sinnammu(change={('dbg loadgame file sinnammu_asked', 1): {'out': [
            'dbg loadgame: refused: saves/files/sinnammu_asked.aws is no save this build loads']}})
        self.assertFails(lines, 9, 'sinnammukept', 'waitfor line "Game restored"')


class PotionTests(unittest.TestCase):
    """Rung 50 as a waypoint entry (quests/main/from_sinnammu_asked_to_potion_bought): from the named save sinnammu_asked,
    out of the Wise Woman's yurt and a run south over the map borders to Vos' signpost and down to its dock, Sedyni
    Veran's boat to Tel Mora with the gold read before and after, on foot up to the Lower Tower where the four Standard
    Restore Agility and the Corprus weepings are sold to Daynali Dren and a Standard Potion of Invisibility bought from
    her in a second conversation, the door out, a run down to Tonas Telvani and his boat back to Vos, kept over
    potion_bought."""

    SAVED = {'map': AHEMMUSA_WISE,
             'journal': dict(SinnammuTests.SAVED['journal'], B2_AhemmusaSafe=5, B2b_Dutadalk=1),
             'items': dict(SinnammuTests.SAVED['items'], gold_001=saved_gold(POTION), bonebiter_bow_unique=0,
                           sc_vitality=0)}
    PASS = held_by([], 'the road 6 legs, 6 without a teleport; services used: boatmora (Travel to Tel Mora, %d gold), '
                       'boatvos (Travel to Vos, %d gold); purchases played: potionbuy (1 p_invisibility_s from Daynali Dren '
                       'for %d gold); sales played: %s'
                       % (stage_fare(POTION, 'boatmora'), stage_fare(POTION, 'boatvos'),
                          sum(sum(each) for _, _, each in stage_trades(POTION, 'potionbuy')),
                          ', '.join('sale (%d %s to Daynali Dren for %d gold)' % (n, item, sum(each))
                                    for item, n, each in stage_sales(POTION, 'sale'))))

    def run_potion(self, **kw):
        return PotionRun(quest=POTION, total=POTION_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFails = tql.LadderTests.assertFails

    def test_the_waypoint_starts_from_the_named_file_rung_49_leaves(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(POTION)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sinnammu_asked', 'from': SINNAMMU, 'file': True})
        self.assertEqual(ml.Library(ROOT).get(SINNAMMU)['header']['saves'], ['sinnammu_asked'])
        self.assertEqual(e['header']['saves'], ['potion_bought'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (POTION + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[POTION]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), POTION_STEPS)
        kept49 = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_sinnammu_asked.awdbg')
                  if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_sinnammu_asked.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the start reads the place, the courtesy and the things rung 49 keeps, its price (read there by dbg quest),
        # the four potions to sell carried and no Invisibility potion yet, each read there too (the hand-over)
        self.assertEqual(start - kept49, set())
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_potion_bought.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept49, {
            'assert map %s' % AHEMMUSA_WISE, 'assert map vf2052', 'assert item ingred_corprus_weepings_01 = 1',
            'assert item ingred_corprus_weepings_01 = 0', 'assert item bonebiter_bow_unique = 0',
            'assert item sc_vitality = 0', 'assert item p_levitation_q = 1', 'assert item p_invisibility_s = 1',
            'assert item p_restore_agility_s = 0', 'assert item p_invisibility_s = 0', 'assert item p_restore_agility_s = 4'})
        # what Ald Daedroth needs kept: the Shadow Shield, the House Dagoth cup, the Levitation potion
        for item in ('shadow_shield', 'misc_goblet_dagoth', 'p_levitation_q'):
            self.assertIn('assert item %s = 1' % item, again)
        texts = [t for _, t in steps]
        self.assertFalse([t for t in texts if t.startswith('dbg barter sell') and t.split()[3] not in (
            'p_restore_agility_s', 'ingred_corprus_weepings_01')])
        # the two boats by the shipmasters' Travel rows, each Barter page closed by its goodbye; no item given, journal
        # set, lock opened, kill, persuasion, disposition, cast or teleport by the console
        asked = answers_asked(texts)
        self.assertEqual(asked, ['service:travel', 'goodbye', 'goodbye', 'service:travel'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(tql.FIGHT_READS) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg magic'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'dbg rest', 'set gamehour', 'addtopic',
                                                            'dbg topic', 'dbg unlock', 'dbg doorlocks', 'dbg god',
                                                            'dbg vanish', 'aw_placed aim', 'dbg aim', 'positioncell'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()
                          or '->moddisposition' in t.lower() or 'persuade:' in t])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # (the Levitation potion only read as kept, never drunk)
        self.assertFalse([t for t in texts if 'levitat' in t.lower() and not t.startswith('assert item ')
                          or t.startswith(('dbg fly', 'dbg travel walk', 'dbg inventory use', 'dbg consume'))
                          or t.endswith(' fly')])
        # on foot and by the run key but for the two paid boats, the gold read before and after each; from the camp by
        # Vos' signpost on the road, the straight way over the bay never taken; the sale before the purchase
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount', 'dbg barter '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg goto ref %d walk path' % AHEMMUSA_WISE_OUT, 'dbg interact ref %d walk path' % AHEMMUSA_WISE_OUT,
            'waitfor map vf1990 timeout 300',
            'dbg goto ref %d run path' % VOS_SIGN, 'dbg goto ref %d run path' % SEDYNI_REF,
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % SEDYNI_REF, 'dbg travel ride tel mora',
            'waitfor map vf2141 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref %d walk path' % TOWER_DOOR, 'dbg interact ref %d walk path' % TOWER_DOOR,
            'waitfor map %s timeout 300' % LOWER_TOWER,
            'dbg interact ref %d walk path' % DAYNALI_REF, 'dbg barter status', 'dbg barter sell p_restore_agility_s 4',
            'dbg barter sell ingred_corprus_weepings_01 1',
            'dbg interact ref %d walk path' % DAYNALI_REF, 'dbg barter status', 'dbg barter buy p_invisibility_s 1',
            'dbg goto ref %d walk path' % TOWER_OUT, 'dbg interact ref %d walk path' % TOWER_OUT,
            'waitfor map vf2141 timeout 300', 'dbg goto ref %d run path' % TONAS_REF,
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % TONAS_REF, 'dbg travel ride vos',
            'waitfor map vf2052 timeout 300', 'player->getitemcount gold_001'])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (VOS_SIGN, SEDYNI_REF, TOWER_DOOR, TONAS_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (AHEMMUSA_WISE_OUT, DAYNALI_REF, TOWER_OUT):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[POTION]['stages'] if s['kind'] == 'road'], [1, 1, 1])
        # each boat segment keeps its own rung's log (Tonas Telvani's boat is rung 49's segment, its log the caller's)
        calls = [t for _, t in script_lines(ROOT / 'tests' / 'macros' / (POTION + '.awdbg'))]
        self.assertIn('call quests/main/seg_boat_tonas_to_vos r50-boatvos', calls)
        self.assertIn('dbg logtofile r50-boatvos', texts)

    def test_the_sale_is_what_the_run_carries_and_pays_for_the_potion_and_both_boats(self):
        # the sale is of what rung 49 leaves carried, at the offered price, and the stage's check is the ledger's purse;
        # the potion and the two fares come out of it, and the rung leaves with more than it came with (the bribes'
        # odds at Ald Daedroth: the coordinator's condition of 2026-12-19)
        spec = ql_stage(POTION, 'sale')
        for item, n in spec['wares']:
            self.assertEqual(self.SAVED['items'].get(item, 0), n, item)
        sale = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_sell_daynali_spares.awdbg')]
        self.assertIn('waitfor item gold_001 >= %d timeout 10' % ledger_points(POTION)[(POTION, 'sale')], sale)
        sold = sum(sum(each) for _, _, each in stage_sales(POTION, 'sale'))
        bought = sum(sum(each) for _, _, each in stage_trades(POTION, 'potionbuy'))
        fares = stage_fare(POTION, 'boatmora') + stage_fare(POTION, 'boatvos')
        self.assertLess(sold, MERCHANT_GOLD['daynali dren'])
        self.assertGreater(sold, bought + fares)
        rows = dict(ledger(POTION))[POTION]
        self.assertEqual(rows[-1][3], saved_gold(POTION) + sold - bought - fares)
        self.assertGreater(rows[-1][3], saved_gold(POTION))
        order = [s['id'] for s in ql.QUESTS[POTION]['stages']]
        self.assertLess(order.index('sale'), order.index('potionbuy'))
        # the figures the ledger gives today, with Daynali Dren's terms: a Telvanni, whose faction reacts to the
        # Ashlanders with -1 (rank 0 there) and not to the Blades: 50, Personality 30 less 20 over 2, less 3
        self.assertEqual(trade_terms('daynali dren', ranks_at(POTION))[1], 37)
        self.assertEqual((sold, bought, fares, rows[-1][3]), (68, 40, 2, 155))

    def test_the_rung_passes_with_both_boats_the_sale_and_the_potion(self):
        lines = self.run_potion()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], [
            'door used', 'reached', 'reached', 'door used', 'door used', 'reached'])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertIn(('potionkept', 9), rungs)
        # the gold read before and after each boat: lower by each fare, the sale and the potion between them
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse = self.SAVED['items']['gold_001']
        there, back = stage_fare(POTION, 'boatmora'), stage_fare(POTION, 'boatvos')
        sold = sum(sum(each) for _, _, each in stage_sales(POTION, 'sale'))
        bought = sum(sum(each) for _, _, each in stage_trades(POTION, 'potionbuy'))
        self.assertEqual(gold, [purse, purse - there, purse - there + sold - bought,
                                purse - there + sold - bought - back])
        self.assertFalse([x for x in lines if x.startswith('Event: Journal updated')])

    def test_a_save_without_the_things_to_sell_fails_the_start(self):
        sold = dict(self.SAVED, items=dict(self.SAVED['items'], p_restore_agility_s=0))
        self.assertFails(self.run_potion(saved=sold), 0, 'start', 'step failed: assert item p_restore_agility_s = 4')

    def test_a_sale_below_the_ledger_fails_the_sale_stage(self):
        # Daynali Dren's offers lower than the model's (the weepings worth half): the gold check after the sale stops
        # the run before the purchase and the boat back
        with mock.patch.dict(SOLD, {'ingred_corprus_weepings_01': ('Corprus weepings', 25)}):
            lines = self.run_potion()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage sale, outside the ladder): '), '\n'.join(v.lines()))
        self.assertIn('waitfor item gold_001 >= ', line)
        self.assertFalse([x for x in lines if x.startswith('barter: buy: ')])

    def test_a_page_without_the_potion_fails_the_purchase(self):
        # her chest's potion not on her page (the owned wares, BARTER-STOCK-OWNED-CONTAINERS-MISSING-75): the buy's
        # done line never comes, and the run stops there, never on the boat back without the margin
        with mock.patch.dict(WARES, {'daynali dren': {}}):
            lines = self.run_potion()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage potionbuy, '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person tonas telvani')])

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_potion()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/potion_bought.aws',
            'dbg loadgame: loading file saves/files/potion_bought.aws', 'Game restored: Hors.'])
        self.assertFalse([x for x in lines if x.startswith('Saved Quicksave')])

    def test_an_image_without_the_consoles_saves_fails_rung_9_for_the_file(self):
        lines = self.run_potion(console_saves=False)
        self.assertTrue([x for x in lines if x.startswith('Saved Quicksave')])
        self.assertFails(lines, 9, 'potionkept', 'no line for the named save file written (the waypoint save '
                                                 'potion_bought), the named save file loaded')


class SafeTests(unittest.TestCase):
    """Rung 51 as a waypoint entry (quests/main/from_potion_bought_to_ald_daedroth_safe): from the named save
    potion_bought on Vos' dock, a run north past the Ahemmusa camp and a swim over the water to Ald Daedroth's island,
    the shrine's door, the Standard Potion of Invisibility drunk at the Outer Shrine's arrival, the Shadow Shield's four
    casts (the axe back in hand after each), Hlireni Indavel bribed on the Persuasion window to disposition 90 and her
    first choice on the Player of the Game (B2_AhemmusaSafe 20), the way back out, Drores Arvel's second choice on who
    he is (35), kept over ald_daedroth_safe."""

    SAVED = {'map': 'vf2052',
             'journal': dict(PotionTests.SAVED['journal']),
             'items': dict(PotionTests.SAVED['items'], gold_001=saved_gold(SAFE), p_invisibility_s=1,
                           p_restore_agility_s=0, ingred_corprus_weepings_01=0)}

    def run_safe(self, **kw):
        return SafeRun(quest=SAFE, total=SAFE_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFails = tql.LadderTests.assertFails

    def pass_line(self, tries=7, paid=50):
        return held_by([], 'the road 10 legs, 10 without a teleport; magic items cast: %s; persuasions played: hlireni '
                           '(persuade:bribe10: disposition 50 to 90 in %d tries, %d gold); items used played: potion '
                           '(use 1 p_invisibility_s)' % (', '.join('%s (shadow_shield)' % s for s in (
                               'innercast', 'antecast', 'anteoutcast', 'innerbackcast')), tries, paid))

    def test_the_waypoint_starts_from_the_named_file_rung_50_leaves(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(SAFE)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'potion_bought', 'from': POTION, 'file': True})
        self.assertEqual(e['header']['saves'], ['ald_daedroth_safe'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (SAFE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[SAFE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), SAFE_STEPS)
        kept50 = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_potion_bought.awdbg')
                  if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_potion_bought.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the start reads what rung 50 keeps: the place, the price, the potion, the shield, the Levitation potion
        self.assertLessEqual(start, kept50)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ald_daedroth_safe.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the keep reads what the next rung's start reads (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76)
        self.assertEqual(again ^ kept50, {'assert map vf2052', 'assert map vf1997', 'assert item p_invisibility_s = 1',
                                          'assert item p_invisibility_s = 0', 'assert journal B2_AhemmusaSafe = 5',
                                          'assert journal B2_AhemmusaSafe = 35', 'assert journal B2_AhemmusaWalk = 0'})
        texts = [t for _, t in steps]
        # Hlireni Indavel's rows: the bribe on the Persuasion window, the Player of the Game and her first choice; Drores
        # Arvel's: who he is by the greeting's link and his second choice; no item given, journal set, lock opened,
        # kill, disposition, console cast or teleport
        asked = answers_asked(texts)
        self.assertEqual(asked, ['persuade:bribe10 until 90 max 99', 'topic:player_of_the_game', 'choice:1', 'goodbye',
                                 'link:who_are_you', 'choice:2', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(tql.FIGHT_READS) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic ', 'dbg door ', 'aw_inventory '))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'dbg rest', 'set gamehour', 'addtopic',
                                                            'dbg topic', 'dbg unlock', 'dbg doorlocks', 'dbg god',
                                                            'dbg vanish', 'aw_placed aim', 'dbg aim', 'positioncell',
                                                            'dbg combat', 'dbg fly', 'dbg travel'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()
                          or '->moddisposition' in t.lower() or '->setdisposition' in t.lower()])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # the Levitation potion only read as kept, never drunk; the one drink is the Invisibility potion
        self.assertEqual([t for t in texts if t.startswith(('dbg inventory use', 'dbg consume'))],
                         ['dbg inventory use p_invisibility_s'])
        self.assertFalse([t for t in texts if 'levitat' in t.lower() and not t.startswith('assert item ')])
        # every shield cast by the attack key with magic readied, then the axe back in hand by the window's equip and
        # readied, four in all
        casts = [i for i, t in enumerate(texts) if t == '+attack']
        self.assertEqual(len(casts), 4)
        for i in casts:
            # the player's active effects read before and after the use (QUEST-VERDICT-CAST-EFFECT-UNREAD-76)
            self.assertEqual(texts[i - 4:i], ['sleep 1', 'dbg ready magic', 'waitfor line "dbg ready: magic: OK" '
                                                                              'timeout 30', 'aw_magicfx spell list'])
            self.assertEqual(texts[i + 1:i + 10], [
                'waitfor line "Used Shadow Shield (when used): " timeout 30', '-attack', 'aw_magicfx spell list',
                'dbg screenshot cast',
                'dbg inventory equip "silver war axe"', 'waitfor line "inventory: equip: " timeout 30',
                'dbg ready weapon', 'waitfor line "(silver war axe)" timeout 30', 'assert health > 0'])
        # on foot, running and swimming; the shrine's doors used by the player's own use; no boat, no ride
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg goto ref %d run path' % VOS_SIGN, 'dbg goto ref %d run path' % AHEMMUSA_WISE_DOOR,
            'dbg goto ref %d run path' % KRESH_ISLE, 'dbg goto ref %d run path' % KRESH_SHRINE,
            'dbg goto ref %d walk path' % SHRINE_DOOR, 'dbg interact ref %d walk path' % SHRINE_DOOR,
            'waitfor map %s timeout 300' % OUTER,
            'dbg goto ref %d run path' % OUTER_DOOR, 'dbg interact ref %d run path' % OUTER_DOOR,
            'waitfor map %s timeout 300' % INNER,
            'dbg goto ref %d run path' % INNER_DOOR, 'dbg interact ref %d run path' % INNER_DOOR,
            'waitfor map %s timeout 300' % ANTE,
            'dbg interact ref %d run path' % HLIRENI_REF,
            'dbg goto ref %d run path' % ANTE_OUT, 'dbg interact ref %d run path' % ANTE_OUT,
            'waitfor map %s timeout 300' % INNER,
            'dbg goto ref %d run path' % INNER_OUT, 'dbg interact ref %d run path' % INNER_OUT,
            'waitfor map %s timeout 300' % OUTER,
            'dbg goto ref %d run path' % OUTER_OUT, 'dbg interact ref %d run path' % OUTER_OUT,
            'waitfor map vf1997 timeout 300',
            'dbg interact ref %d walk path' % DRORES_REF])
        # the water legs try ten times, each fish that attacks fought first
        swim = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_swim_run_leg.awdbg')]
        self.assertIn('until line "goto: done: reached" tries 10', swim)
        self.assertLess(swim.index('dbg fightallhostiles once'), swim.index('dbg goto ref $4 run path'))
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (VOS_SIGN, AHEMMUSA_WISE_DOOR, KRESH_ISLE, KRESH_SHRINE, SHRINE_DOOR, DRORES_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (OUTER_DOOR, INNER_DOOR, HLIRENI_REF, ANTE_OUT, INNER_OUT, OUTER_OUT):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[SAFE]['stages'] if s['kind'] == 'road'], [1] * 6)
        # no gold check: the bribes' gold is read from the run's own try lines
        self.assertFalse([t for t in texts if GOLD_CHECK.match(t)])

    def test_the_shields_four_uses_fit_its_charge(self):
        # ENCH shadow_shield_en: charge 125, cost 25, 26 a use at the player's Enchant (aw_cast_rules.c
        # AW_CastItemCost): four uses take 104, a fifth would not fit without the charge's slow return
        casts = [s for s in ql.QUESTS[SAFE]['stages'] if s['kind'] == 'cast']
        self.assertEqual([s['item'] for s in casts], ['shadow_shield'] * 4)
        self.assertTrue(all(s['rearm'] == 'silver war axe' for s in casts))
        self.assertLessEqual(len(casts) * SafeRun.SHIELD_COST, SafeRun.SHIELD_FULL)
        self.assertGreater((len(casts) + 1) * SafeRun.SHIELD_COST, SafeRun.SHIELD_FULL)

    def test_the_rung_passes_with_the_bribes_the_plea_and_the_ordinator(self):
        lines = self.run_safe()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], [
            'reached', 'reached', 'reached', 'reached', 'door used', 'door used', 'door used', 'door used',
            'door used', 'door used'])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertIn(('safekept', 9), rungs)
        self.assertIn(('hlireni', 4), rungs)
        self.assertEqual(v.persuasions, [('hlireni', 'persuade:bribe10', 50, 90, 7, 50)])
        self.assertEqual(v.rearmed, [(s, 'silver war axe') for s in ('innercast', 'antecast', 'anteoutcast',
                                                                     'innerbackcast')])
        ups = [int(x.split()[-1].rstrip(')')) for x in lines
               if x.startswith('Event: Journal updated (id: B2_AhemmusaSafe')]
        self.assertEqual(ups, [20, 35])
        # the bribes' gold, read from the try lines: five successes of 10 from the purse rung 50 leaves
        tries = [ql.AD_TRY.match(x) for x in lines if ql.AD_TRY.match(x)]
        self.assertEqual(int(tries[0].group('g0')), self.SAVED['items']['gold_001'])
        self.assertEqual(int(tries[-1].group('g1')), self.SAVED['items']['gold_001'] - 50)

    def test_the_rung_passes_the_same_once_the_selection_puts_the_axe_away(self):
        # MAGIC-SELECT-ITEM-NOT-EQUIPPED-75 fixed: the equip after each cast is done (worn 0 -> 1), not refused
        lines = self.run_safe(fixed=True)
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertEqual(len([x for x in lines if x.startswith('inventory: equip: done: 1 silver war axe ')]), 4)
        self.assertFalse([x for x in lines if 'already worn' in x])

    def test_a_cast_without_the_axe_back_in_hand_fails_its_stage(self):
        lines = self.run_safe(change={('dbg inventory equip "silver war axe"', 2): {'out': [
            'inventory: equip: REFUSED: not carried: silver war axe; the inventory window closed']}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage antecast, outside the ladder): '), '\n'.join(v.lines()))
        self.assertIn('no equip line for silver war axe', line)

    def test_each_shield_cast_reads_its_effects_on_the_player(self):
        # QUEST-VERDICT-CAST-EFFECT-UNREAD-76: the stage names the shield's two effects as the Magic list's read-out
        # printed them after the use (ENCH shadow_shield_en: Invisibility 20 s, Restore Fatigue 5 for 20 s), the item's
        v, line = judge(self.run_safe())
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        said = {s: d for s, r, ok, d in v.report if s.endswith('cast')}
        self.assertEqual(sorted(said), ['antecast', 'anteoutcast', 'innerbackcast', 'innercast'])
        for s, d in said.items():
            self.assertIn('on the player after the use (dbg cast spell list): Invisibility (effect 39) magnitude 1, ', d)
            self.assertIn('Restore Fatigue (effect 77) magnitude 5, ', d)

    def test_a_shield_use_that_lands_nothing_fails_its_cast(self):
        # the use line printed, no effect of the shield on the player after it: the cast never counts, whatever the line
        lines = self.run_safe(inert={'antecast'})
        self.assertTrue(any(x.startswith('Used Shadow Shield (when used): ') for x in lines))
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage antecast, outside the ladder): after the use, no '
                                        'Invisibility (effect 39) of the item on the player at magnitude 1 with 1 to 20 '
                                        's left'), '\n'.join(v.lines()))

    def test_a_shield_cast_without_the_read_after_it_fails(self):
        # the read-out after the use left out of the log: unread is never a pass
        lines = self.run_safe()
        at = [i for i, x in enumerate(lines) if x.startswith('Used Shadow Shield (when used): ')][0]
        cut = next(i for i in range(at, len(lines)) if ': aw_magicfx spell list at ' in lines[i])
        lines[cut] = lines[cut].replace(': aw_magicfx spell list at ', ': dbg pos at ')
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage innercast, outside the ladder): after "Used Shadow '
                                        'Shield (when used): 2 effects, 1 left.", no read of the player\'s active '
                                        'effects'), '\n'.join(v.lines()))

    def test_a_shield_below_full_charge_fails_the_start(self):
        lines = self.run_safe(charge=99.0)
        self.assertFails(lines, 0, 'start', 'waitfor line "Selected item: Shadow Shield, charge 125.0 of 125"')
        self.assertFalse([x for x in lines if x.startswith('goto: start: ')])

    def test_a_bribe_that_never_reaches_the_goal_fails_the_talk(self):
        # Hlireni Indavel never moved to 90 in the tries: the step fails WRONG OUTCOME, the topic never asked
        lines = self.run_safe(bribes=((True, 8), (False, 0)) + ((False, 0),) * 97)
        self.assertFails(lines, 4, 'hlireni', 'no OK line for persuade:bribe10 (its tries on the Persuasion window): '
                                              'Autodialogue: done: FAILED step 1/1 persuade:bribe10: WRONG OUTCOME: the '
                                              'goal 90 not reached: the try limit (max 99), disposition 50 to 58')
        self.assertFalse([x for x in lines if x.startswith('Event: Journal updated (id: B2_AhemmusaSafe')])
        self.assertFalse([x for x in lines if x.startswith('Autodialogue step 1/1 topic:')])

    def test_a_bribe_whose_gold_does_not_hold_fails_rung_4(self):
        # a failed bribe that took 10 gold (the window pays only on success, aw_dialwin.c persuade)
        lines = self.run_safe(paid=(10, 10, 10, 10, 0, 10, 10))
        self.assertFails(lines, 4, 'hlireni', 'the bribe\'s gold does not hold (10 taken on a failure)')

    def test_a_persuasion_without_its_ok_line_fails_rung_4(self):
        # the tries without the step's OK line (an older image's guided steps, or a log cut): never a pass
        good = [x for x in SafeRun(quest=SAFE, total=SAFE_STEPS, saved=self.SAVED).persuade(
            'persuade:bribe10 until 90 max 99') if ' OK: the goal reached' not in x]
        lines = self.run_safe(change={('dbg autodialogue guided persuade:bribe10 until 90 max 99', 1): {
            'out': good + ['Autodialogue: done: OK (1 step, Hlireni Indavel)']}})
        self.assertFails(lines, 4, 'hlireni', 'no OK line for persuade:bribe10')

    def test_a_speaker_who_attacks_fails_rung_4(self):
        out = SafeRun(quest=SAFE, total=SAFE_STEPS, saved=self.SAVED).persuade('persuade:bribe10 until 90 max 99')
        out = [x + ', the speaker attacks' if ': try 2/99: ' in x else x for x in out]
        lines = self.run_safe(change={('dbg autodialogue guided persuade:bribe10 until 90 max 99', 1): {'out': out}})
        self.assertFails(lines, 4, 'hlireni', 'the speaker attacks')

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_safe()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/ald_daedroth_safe.aws',
            'dbg loadgame: loading file saves/files/ald_daedroth_safe.aws', 'Game restored: Hors.'])


class EscortTests(unittest.TestCase):
    """Rung 52 as a waypoint entry (quests/main/from_ald_daedroth_safe_to_ahemmusa_nerevarine): from the named save
    ald_daedroth_safe outside Ald Daedroth, the run and the swim back to the Ahemmusa camp, eight hours waited in the Wise
    Woman's yurt for the Shadow Shield's charge, Sinnammu Mirpal's accompany you and its first answer (B2_AhemmusaWalk 10),
    her escort out of the yurt, over the water and down the shrine to the Inner Shrine (judged leg by leg: never left
    behind, out of the scene, dead or under water), the shield cast there, the walk to the great statue where her script
    sets 40 and greets the player, her naming (50, the Madstone), the shield again and the way out, kept over
    ahemmusa_nerevarine."""

    SAVED = {'map': 'vf1997',
             'journal': dict(SafeTests.SAVED['journal'], B2_AhemmusaSafe=35),
             'items': dict(SafeTests.SAVED['items'], gold_001=saved_gold(NEREVARINE), p_invisibility_s=0)}

    def run_escort(self, **kw):
        return EscortRun(quest=NEREVARINE, total=NEREVARINE_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFails = tql.LadderTests.assertFails

    def pass_line(self):
        def escort(stage, legs, crossings, deep=''):
            return '%s (sinnammu mirpal: %d leg%s, came along at %d door%s and map border%s, health at least 114, at most ' \
                   '160 units off at a leg\'s end%s)' % (stage, legs, '' if legs == 1 else 's', crossings,
                                                        '' if crossings == 1 else 's', '' if crossings == 1 else 's', deep)
        return held_by([], 'the road 11 legs, 11 without a teleport; magic items cast: innercast (shadow_shield), '
                           'innerbackcast (shadow_shield); hours passed by waits: yurtwait (1 waits over 8 hours); '
                           'escorts played: %s' % ', '.join((
                               escort('out', 1, 1), escort('north', 3, 3, ', its feet never under 0 on the water'),
                               escort('outer', 1, 1), escort('statue', 1, 0))))

    def test_the_waypoint_starts_from_the_named_file_rung_51_leaves(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(NEREVARINE)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'ald_daedroth_safe', 'from': SAFE, 'file': True})
        self.assertEqual(e['header']['saves'], ['ahemmusa_nerevarine'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (NEREVARINE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[NEREVARINE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), NEREVARINE_STEPS)
        kept51 = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ald_daedroth_safe.awdbg')
                  if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_ald_daedroth_safe.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the start reads what rung 51 keeps (its 35 read there by dbg quest), and the walk not yet asked, both read
        # there too (the hand-over)
        self.assertEqual(start - kept51, set())
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ahemmusa_nerevarine.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept51, {'assert journal B2_AhemmusaWalk = 10', 'assert journal B2_AhemmusaKill = 0',
                                          'assert journal B2_AhemmusaSafe = 35', 'assert journal B2_AhemmusaWalk = 0',
                                          'assert item madstone = 1', 'assert item p_restore_agility_s = 0',
                                          'assert item ingred_corprus_weepings_01 = 0'})
        texts = [t for _, t in steps]
        # her rows: accompany you and its first answer in the yurt, the naming by her greeting's link by the statue;
        # no item given, journal set, lock opened, kill, persuasion, disposition, console cast or teleport
        asked = answers_asked(texts)
        self.assertEqual(asked, ['topic:accompany_you', 'choice:1', 'link:name_you_nerevarine', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(tql.FIGHT_READS + ('assert journal ',)) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic ', 'dbg door ', 'aw_inventory '))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg rest', 'set gamehour', 'addtopic', 'dbg topic',
                                                            'dbg unlock', 'dbg doorlocks', 'dbg god', 'dbg vanish',
                                                            'aw_placed aim', 'dbg aim', 'positioncell', 'dbg combat',
                                                            'dbg fly', 'dbg travel', 'dbg inventory use', 'dbg consume'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()
                          or '->moddisposition' in t.lower() or '->setdisposition' in t.lower()
                          or 'persuade:' in t or '->ai' in t.lower() or '->position' in t.lower()
                          or '->setpos' in t.lower()])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # her console lines are reads only, never a set
        self.assertEqual({t for t in texts if t.startswith('"sinnammu mirpal"->')}, {
            '"sinnammu mirpal"->getcurrentaipackage', '"sinnammu mirpal"->gethealth',
            '"sinnammu mirpal"->getdistance player', '"sinnammu mirpal"->getpos z'})
        # the one wait: eight hours in her yurt, the window's own Wait; two shield casts
        self.assertEqual([t for t in texts if t.startswith('dbg wait')], ['dbg wait 8'])
        self.assertEqual(len([t for t in texts if t == '+attack']), 2)
        # with her, every walk by walk path (FOLLOWER-FALLS-BEHIND-ON-WALK-74); the way back from the camp and out of the
        # shrine by run path as rung 51
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg goto ref %d run path' % KRESH_SHRINE, 'dbg goto ref %d run path' % KRESH_ISLE,
            'dbg goto ref %d run path' % AHEMMUSA_WISE_DOOR, 'dbg goto ref %d walk path' % AHEMMUSA_WISE_DOOR,
            'dbg interact ref %d walk path' % AHEMMUSA_WISE_DOOR, 'waitfor map %s timeout 300' % AHEMMUSA_WISE,
            'dbg interact ref %d walk path' % SINNAMMU_REF,
            'dbg goto ref %d walk path' % AHEMMUSA_WISE_OUT, 'dbg interact ref %d walk path' % AHEMMUSA_WISE_OUT,
            'waitfor map vf1990 timeout 300',
            'dbg goto ref %d walk path' % KRESH_ISLE, 'dbg goto ref %d walk path' % KRESH_SHRINE,
            'dbg goto ref %d walk path' % SHRINE_DOOR, 'dbg interact ref %d walk path' % SHRINE_DOOR,
            'waitfor map %s timeout 300' % OUTER,
            'dbg goto ref %d walk path' % OUTER_DOOR, 'dbg interact ref %d walk path' % OUTER_DOOR,
            'waitfor map %s timeout 300' % INNER,
            'dbg goto ref %d walk path' % STATUE_REF,
            'dbg goto ref %d run path' % INNER_OUT, 'dbg interact ref %d run path' % INNER_OUT,
            'waitfor map %s timeout 300' % OUTER,
            'dbg goto ref %d run path' % OUTER_OUT, 'dbg interact ref %d run path' % OUTER_OUT,
            'waitfor map vf1997 timeout 300'])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (KRESH_ISLE, KRESH_SHRINE, AHEMMUSA_WISE_DOOR, SHRINE_DOOR, DRORES_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (SINNAMMU_REF, AHEMMUSA_WISE_OUT, OUTER_DOOR, STATUE_REF, INNER_OUT, OUTER_OUT):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        spec = {s['id']: s for s in ql.QUESTS[NEREVARINE]['stages']}
        self.assertEqual([s['id'] for s in spec.values() if s.get('follower')], ['out', 'north', 'outer', 'statue'])
        self.assertEqual(spec['north']['follower']['water'], (1, 2))
        # her follow's own reads at each escort leg's end; her height on the way over the water
        leg = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_escort_leg.awdbg')]
        self.assertIn('"sinnammu mirpal"->getpos z', leg[leg.index('until line ": nothing runs" tries 99'):
                                                       leg.index('dbg goto status')])
        self.assertIn('call quests/main/seg_sinnammu_read', leg)
        self.assertNotIn('run path', ' '.join(leg))

    def test_the_wait_gives_the_two_casts_their_charge(self):
        # ENCH shadow_shield_en: 125, 26 a use; rung 51's four uses leave 21; a wait hour returns 6 (0.05 a game
        # second, 120 game seconds at the timescale 30): eight hours give the 52 of the two uses, seven too, six not
        # quite with the slack the walk adds, so eight
        spec = ql_stage(NEREVARINE, 'yurtwait')
        left = SafeRun.SHIELD_FULL - 4 * SafeRun.SHIELD_COST
        casts = [s for s in ql.QUESTS[NEREVARINE]['stages'] if s['kind'] == 'cast']
        self.assertEqual(spec['charge'], ('Shadow Shield', len(casts) * SafeRun.SHIELD_COST))
        self.assertEqual(left, 21)
        self.assertGreaterEqual(left + spec['hours'] * 6, spec['charge'][1])
        self.assertEqual([s['map'] for s in casts], [ql.MAPS['inner shrine']] * 2)
        order = [s['id'] for s in ql.QUESTS[NEREVARINE]['stages']]
        self.assertLess(order.index('yurtwait'), order.index('sinnammu'))

    def test_the_rung_passes_with_her_escort_and_her_naming(self):
        lines = self.run_escort()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], [
            'reached', 'reached', 'reached', 'door used', 'door used', 'reached', 'reached', 'door used', 'door used',
            'door used', 'door used'])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage, rung in (('sinnammu', 7), ('statue', 6), ('statue', 3), ('named', 7), ('nerevarinekept', 9)):
            self.assertIn((stage, rung), rungs)
        ups = [x.split('(')[1].rstrip(')') for x in lines if x.startswith('Event: Journal updated (id: B2_Ahemmusa')]
        self.assertEqual(ups, ['id: B2_AhemmusaWalk, index 10', 'id: B2_AhemmusaSafe, index 40',
                               'id: B2_AhemmusaSafe, index 50'])
        self.assertEqual(len([x for x in lines if x.startswith('Followers: sinnammu mirpal ') and 'comes along' in x]), 5)
        self.assertIn('Selected item: Shadow Shield, charge 69.0 of 125', lines)
        self.assertEqual(v.as_json()['escorts'][1], {'stage': 'north', 'follower': 'sinnammu mirpal', 'legs': 3,
                                                     'crossings': 3, 'lowest_health': 114.0, 'farthest': 160.0,
                                                     'deepest': 0.0})

    def test_the_rung_passes_the_same_once_the_selection_puts_the_axe_away(self):
        lines = self.run_escort(fixed=True)
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))

    def test_her_feet_under_the_water_fail_the_escort_by_the_fault(self):
        # the engine walks an actor on the sea bed (ACTOR-WATER-WALKING-NOT-APPLIED-75): her height on the way
        lines = self.run_escort(change={('"sinnammu mirpal"->getpos z', 1): {'out': ['getpos Z -> -481']}})
        self.assertFails(lines, 2, 'north', 'leg 1: sinnammu mirpal under water, its feet at -481, more than a step (35) '
                                            'under the sea\'s surface (0): ACTOR-WATER-WALKING-NOT-APPLIED-75')
        # a step under the surface is no fault (36 fails, 35 holds: the line is a step)
        lines = self.run_escort(change={('"sinnammu mirpal"->getpos z', 1): {'out': ['getpos Z -> -35']}})
        self.assertTrue(judge(lines)[1].startswith('QUEST RESULT PASS: '), judge(lines)[1])
        self.assertIn(', its feet never under -35 on the water', judge(lines)[1])
        lines = self.run_escort(change={('"sinnammu mirpal"->getpos z', 1): {'out': ['getpos Z -> -36']}})
        self.assertFails(lines, 2, 'north', 'its feet at -36')

    def test_a_water_leg_without_her_height_fails_unmeasured(self):
        lines = self.run_escort(change={('"sinnammu mirpal"->getpos z', 2): {
            'out': ['getpos: not carried out here with these arguments.']}})
        self.assertFails(lines, 2, 'north', 'leg 2 crosses open water: no getpos Z read of sinnammu mirpal on the way')

    def test_left_behind_at_a_map_border_fails_the_escort(self):
        # the first border over the water (the third crossing: the yurt's door, then the first border): she is left,
        # then out of the player's scene; the run stops at her next read, the escort failed by name
        lines = self.run_escort(left=2)
        self.assertIn(SINNAMMU_GONE, lines)
        self.assertFails(lines, 2, 'north', 'sinnammu mirpal did not come along on leg 1: ' + SINNAMMU_GONE)
        self.assertFalse([x for x in lines if x.startswith('Event: Journal updated (id: B2_AhemmusaSafe, index 40')])

    def test_left_behind_at_the_yurt_door_fails_the_first_leg(self):
        lines = self.run_escort(left=1)
        self.assertFails(lines, 2, 'out', 'sinnammu mirpal did not come along on leg 1')

    def test_her_death_fails_the_escort_never_a_rerun(self):
        lines = self.run_escort(dies=3)
        self.assertFails(lines, 2, 'north', 'sinnammu mirpal died on leg 2: Event: Death (id: sinnammu mirpal, '
                                            'reference %d); the escort fails as the run stands, never a rerun'
                         % SINNAMMU_REF)
        # the macro never asks her again or goes back for her
        self.assertEqual(len([x for x in lines if x.startswith('interact: start: person sinnammu mirpal')]), 1)

    def test_a_crossing_without_her_line_fails_the_escort(self):
        lines = self.run_escort(silent=True)
        self.assertFails(lines, 2, 'out', 'leg 1: 1 door or map border crossed, sinnammu mirpal came along 0 times')

    def test_her_follow_ended_fails_the_leg(self):
        # her package read at the yurt door's arrival is no longer a follow (her talk stage read 3 first)
        lines = self.run_escort(change={('"sinnammu mirpal"->getcurrentaipackage', 2): {
            'out': ['getcurrentaipackage -> 0']}})
        self.assertFails(lines, 2, 'out', 'leg 1: sinnammu mirpal no longer follows the player: getcurrentaipackage -> '
                                          '0 (3 is a follow)')

    def test_a_charge_under_the_two_casts_fails_the_wait(self):
        lines = self.run_escort(charge=0.0)
        v, line = judge(lines)
        self.assertEqual(line, 'QUEST RESULT FAIL (stage yurtwait, outside the ladder): the charge of Shadow Shield '
                               'read 48.0 after the waits, under the 52 the rung\'s casts need: Selected item: Shadow '
                               'Shield, charge 48.0 of 125', '\n'.join(v.lines()))

    def test_a_shield_use_that_lands_nothing_fails_the_cast_by_the_statue(self):
        # QUEST-VERDICT-CAST-EFFECT-UNREAD-76: the use line after the naming, no Invisibility of the shield read on the
        # player after it: the cast never counts
        lines = self.run_escort(inert={'innerbackcast'})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage innerbackcast, outside the ladder): after the use, no '
                                        'Invisibility (effect 39) of the item on the player '), '\n'.join(v.lines()))

    def test_no_journal_40_at_the_statue_fails_rung_6(self):
        lines = self.run_escort(greets=False)
        self.assertFails(lines, 6, 'statue', 'step failed: waitfor journal B2_AhemmusaSafe = 40')
        self.assertFalse([x for x in lines if x.startswith('Autodialogue: guided, 1 step: link:name_you_nerevarine')])

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_escort()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/ahemmusa_nerevarine.aws',
            'dbg loadgame: loading file saves/files/ahemmusa_nerevarine.aws', 'Game restored: Hors.'])


class RoadNeedsTests(unittest.TestCase):
    """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rungs 28 to 36: a goto or interact step that keeps the teleport fallback (auto)
    stands only in a road stage that names the capability it needs (its needs, one of NEEDS), or in a road segment
    shared with the earlier rungs whose switch to the walk is that segment's owner's (SHARED); every other one walks
    (walk path)."""

    ENTRIES = (MINISTRY, FREED, HOLAMAYAN, PROPHECIES, BACK, TOLD, KOGORUHN, TOKENS, KEY, SHIELD, RIDDLE, CAVERN, TRIALS,
               SARETHI, VENIM, COUNCIL, CHALLENGE, DUEL, HORTATOR, BERO, NAMING, SINNAMMU, POTION, SAFE, NEREVARINE,
               ZAINAB, BRIDE, FALURA, ZAINAB_NEREVARINE, ERABENIMSUN_TASK, WAR_LOVERS, ERABENIMSUN_NEREVARINE,
               DRATHA, ARYON, KIT, GOTHREN, NELOTH, THERANA, TELVANNI_HORT)
    NEEDS =('the walk across map borders', 'a silt strider ride', 'a boat ride', 'a guild guide', 'Levitate',
             'a walk off the path grid')
    SHARED = ('seg_spared_door_leg', 'seg_walked_door_leg', 'seg_urshilaku_door_out', 'seg_walk_to_door')

    def test_every_kept_teleport_names_its_need(self):
        kept = set()
        for entry in self.ENTRIES:
            path = ROOT / 'tests' / 'macros' / (entry + '.awdbg')
            calls = {no: t.split()[1].split('/')[-1] for no, t in script_lines(path) if t.startswith('call ')}
            spec = {s['id']: s for s in ql.QUESTS[entry]['stages']}
            stage = None
            for no, t in chain_lines(path):
                m = re.match(r'^echo ladder ([a-z0-9]+):', t)
                if m:
                    stage = m.group(1)
                if not re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)( path)?$', t):
                    continue
                with self.subTest(entry=entry, stage=stage, step=t, segment=calls.get(no)):
                    if calls.get(no) in self.SHARED:
                        continue
                    kept.add((entry, stage))
                    self.assertEqual(spec[stage]['kind'], 'road')
                    self.assertIn(spec[stage].get('needs'), self.NEEDS)
        # none since v0.0.75: rung 28's flight and road from Balmora, rung 30's docks and path, rung 32's dock and rung
        # 33's canton, port and camp (msqtail75: the walk off the grid to Blatta Hateria, the run up Holamayan's island
        # and back down, the runs from Ebonheart to Vivec's grid, over Ald-ruhn's map border and from Khuul to the camp),
        # and rung 35's road to Kogoruhn (msqkogo75: eight runs over the open world's map borders) are played
        self.assertFalse(kept)
        self.assertNotIn('needs', {s['id']: s for s in ql.QUESTS[TOKENS]['stages']}['kogoruhn'])
        spec = {s['id']: s for s in ql.QUESTS[HOLAMAYAN]['stages']}
        self.assertNotIn('needs', spec['docks'])
        self.assertNotIn('needs', spec['path'])
        self.assertNotIn('needs', {s['id']: s for s in ql.QUESTS[BACK]['stages']}['dock'])
        spec = {s['id']: s for s in ql.QUESTS[TOLD]['stages']}
        self.assertFalse([s for s in ('canton', 'port', 'camp') if 'needs' in spec[s]])

    def test_the_kept_teleports_are_the_assisted_legs_only(self):
        # the assisted door leg: each call for a stage that names its need; none in these rungs since v0.0.75 (rung 33's
        # canton and camp and rung 35's road to Kogoruhn run and walked)
        callers = []
        for entry in self.ENTRIES:
            for no, t in script_lines(ROOT / 'tests' / 'macros' / (entry + '.awdbg')):
                if t.startswith('call quests/main/seg_assisted_door_leg '):
                    stage = t.split()[2]
                    callers.append((entry, stage))
                    spec = {s['id']: s for s in ql.QUESTS[entry]['stages']}
                    self.assertIn(spec[stage].get('needs'), self.NEEDS)
        self.assertEqual(callers, [])   # since v0.0.75
        walked = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_fought_door_leg.awdbg')
                  if t.startswith('dbg interact ')]
        self.assertEqual(walked, ['dbg interact ref $4 walk path'])


class RungRecordTests(unittest.TestCase):
    """The rungs from 16 on keep their own record in the game folder (docs/FS-UAE-DEVELOPMENT.md, "Shots and console
    logs"): a console log a segment (dbg logtofile rNN-STAGE at each road leg, start, kit, fight, conversation and kept
    stage) and a named still at each look point (dbg screenshot after the arrival, the window opened, each journal
    index waited for and the reload). A name the engine refuses (other than letters, digits, - and _, or over 26) would
    lose the record without failing the run, so the names are held here."""

    ENTRIES = {16: BOW, 17: NIBANI, 18: SIXTH, 19: RAESA, 20: MOUTH, 21: CAVES, 22: GARES, 23: CURE, 24: FYR, 25: YAGRUM, 26: CURED, 27: RECALLED,
               28: MINISTRY, 29: FREED, 30: HOLAMAYAN, 31: PROPHECIES, 32: BACK, 33: TOLD, 34: KOGORUHN, 35: TOKENS, 36: KEY,
               37: SHIELD, 38: RIDDLE, 39: CAVERN, 40: TRIALS, 41: SARETHI, 42: VENIM, 43: COUNCIL,
               44: CHALLENGE, 45: DUEL, 46: HORTATOR, 47: BERO, 48: NAMING, 49: SINNAMMU, 50: POTION, 51: SAFE,
               53: ZAINAB, 54: BRIDE, 55: FALURA, 56: ZAINAB_NEREVARINE, 57: ERABENIMSUN_TASK, 58: WAR_LOVERS,
               59: ERABENIMSUN_NEREVARINE, 60: DRATHA, 61: ARYON, 62: KIT, 63: GOTHREN, 64: NELOTH, 65: THERANA,
               66: TELVANNI_HORT}
    NAME = re.compile(r'^[A-Za-z0-9_-]{1,26}$')

    def steps(self, entry):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (entry + '.awdbg'))]

    def test_every_log_and_still_name_is_one_the_engine_takes(self):
        for rung, entry in self.ENTRIES.items():
            for t in self.steps(entry):
                if t.startswith(('dbg logtofile ', 'dbg screenshot ')):
                    name = t.split()[2]
                    self.assertRegex(name, self.NAME, '%s: %s' % (entry, t))
                    if t.startswith('dbg logtofile '):
                        self.assertTrue(name.startswith('r%d-' % rung), '%s: %s' % (entry, t))

    def test_each_leg_and_conversation_has_its_log_and_each_look_point_its_still(self):
        for rung, entry in self.ENTRIES.items():
            steps = self.steps(entry)
            logs = [t for t in steps if t.startswith('dbg logtofile ')]
            self.assertEqual(len(logs), len(set(logs)), entry)
            for i, t in enumerate(steps):
                if re.match(r'^echo ladder [a-z]+: leg \d+ of \d+', t) or t.startswith('echo ladder start:'):
                    self.assertTrue(steps[i + 1].startswith('dbg logtofile r%d-' % rung), '%s: %s' % (entry, t))
                if t.startswith(('waitfor line "interact: done: dialogue opened"', 'waitfor journal ')) or \
                        t.startswith('waitfor line "Game restored"'):
                    j = i
                    if t.startswith('waitfor line "Game restored"'):
                        # the load is mechanics/saves/console_quickload or console_named_save (DBG-SAVE-LOAD-CONSOLE-75):
                        # each branch waits for the line; the step that runs next (an else branch skipped to its own
                        # end, an end passed, the blocks counted), then the still
                        j = i + 1
                        while steps[j] in ('else', 'end'):
                            if steps[j] == 'end':
                                j += 1
                                continue
                            depth = 0
                            for j in range(j + 1, len(steps)):
                                if steps[j].startswith(('if ', 'until ')):
                                    depth += 1
                                elif steps[j] == 'end':
                                    if not depth:
                                        break
                                    depth -= 1
                            j += 1
                        # steps[j], after the load's blocks, is the wait for the game; the still comes after it
                    nxt = steps[j + 1]
                    self.assertTrue(nxt.startswith('dbg screenshot '), '%s: %s' % (entry, t))

    def test_a_fight_or_a_search_is_waited_for_by_its_last_line(self):
        # dbg npcattack and dbg npcloot print a first line of their own as the step runs (engine/aga/src/aw_fight.c:
        # "dbg WORD: NAME (reference R, ID), N units away; the limit S s"), and a wait sees the step before's lines:
        # a wait for the bare prefix ends at once (rung 16 on v0.0.74, 2026-12-18: 'waitfor line "dbg npcloot: "'
        # ended before the body opened, and the OK line came 2.4 s after its one second). The wait is for the last
        # line, at map, and the result line is read in the step after it.
        first = ('dbg npcloot: Wraith of Sul-Senipul (reference 372238, wraith_sul_senipul), 33 units away; the '
                 'limit 60 s')
        for rung, entry in self.ENTRIES.items():
            steps = self.steps(entry)
            for i, t in enumerate(steps):
                m = re.match(r'^dbg (npcattack|npcloot) ', t)
                if not m:
                    continue
                if steps[i - 1].startswith('until dead '):
                    # a fight played in turns while the foe lives (rung 22 since v0.0.75-dev2): the loop's end reads
                    # his death, a state (the command's end lines can come while a box's handler runs, unseen by the
                    # step it interrupted), and the verdict reads the last result line
                    self.assertRegex(steps[i + 1], r'^sleep [0-9.]+$', entry)
                    self.assertEqual(steps[i + 2], 'end', entry)
                    continue
                wait = re.match(r'^waitfor line "([^"]*)" timeout [0-9.]+$', steps[i + 1])
                self.assertTrue(wait, '%s: %s' % (entry, steps[i + 1]))
                self.assertEqual(wait.group(1), 'dbg %s: at map' % m.group(1), '%s: %s' % (entry, steps[i + 1]))
                self.assertNotIn(wait.group(1), first.replace('npcloot', m.group(1)))
                if re.match(r'^dbg npcattack \S+ noloot limit 5$', t):
                    # a strike held to the engine's least limit (rung 63's first blow on Gothren's guard, the coordinator's
                    # decision of 2026-12-20): it stops at the limit with the foe alive, FAILED by design, and the step
                    # after reads what the strike started (an attack's event line), never its result
                    self.assertRegex(steps[i + 2], r'^waitfor line "\(attacker: [^"]+" timeout 1$', entry)
                    continue
                if self.search_repeated(steps, i, entry):
                    continue
                self.assertRegex(steps[i + 2], r'^waitfor line "dbg %s: OK" timeout 1$' % m.group(1), entry)

    # the steps a repeated search is made of: again only while its thing is not carried, a body on top disposed of
    REPEAT = re.compile(r'^(?:if item (?P<thing>"[^"]+"|\S+) < 1|dbg npcloot \d+ .+|'
                        r'waitfor line "dbg npcloot: at map" timeout \d+|sleep 1|end)$')

    def search_repeated(self, steps, i, entry):
        """True when the search at STEPS[I] is one of a repeated search (rung 36 since v0.0.79): a body can lie on
        another and the use key finds the upper one only, so a search may fail by its result line and be tried again.
        It is then judged by the thing it is for: the steps of the repeat name one thing, and the first step after
        them stops the run unless that thing is carried."""
        a, b = i, i + 1
        while self.REPEAT.match(steps[a - 1]):
            a -= 1
        while self.REPEAT.match(steps[b]):
            b += 1
        things = {m.group('thing') for m in map(self.REPEAT.match, steps[a:b]) if m.group('thing')}
        if not things:
            return False
        self.assertEqual(len(things), 1, '%s: %s' % (entry, things))
        thing = things.pop()
        self.assertRegex(steps[b], r'^(?:assert|waitfor) item %s >?= 1(?: timeout \d+)?$' % re.escape(thing), entry)
        return True

    def test_a_repeated_search_is_judged_by_the_thing_it_is_for(self):
        entry = 'quests/main/from_kogoruhn_cup_to_kogoruhn_key'
        steps = self.steps(entry)
        at = [i for i, t in enumerate(steps) if t.startswith('dbg npcloot ')]
        self.assertEqual([self.search_repeated(steps, i, entry) for i in at], [True] * 3)
        check = steps.index('waitfor item key_kogoruhn_sewer = 1 timeout 10')
        for wrong in ([], ['waitfor item misc_soulgem_petty = 1 timeout 10']):   # no check, or another thing's
            with self.assertRaises(AssertionError):
                self.search_repeated(steps[:check] + wrong + steps[check + 1:], at[-1], entry)


class ChartTests(unittest.TestCase):
    """The chart (tools/quest_ladder.py CHART): every quest of the main quest a row, every row a status."""
    KEYS = {'id', 'part', 'title', 'reference', 'order', 'journals', 'rungs', 'checks', 'condition', 'master', 'other',
            'route'}

    @staticmethod
    def ml():
        import macro_library as ml
        return ml

    def test_every_journal_of_the_main_quest_is_in_one_row(self):
        ids = [j.lower() for r in ql.CHART for j, _ in r['journals']]
        # the master's main quest: 104 journals with 366 indexes (Morrowind.esm, read on v0.0.74-dev7)
        self.assertEqual(len(ids), 104)
        self.assertEqual(len(set(ids)), 104)
        self.assertEqual(sum(len(s) for r in ql.CHART for _, s in r['journals']), 366)
        for r in ql.CHART:
            for j, s in r['journals']:
                self.assertEqual(list(s), sorted(set(s)), j)
            for j, s in r.get('other', ()):
                self.assertNotIn(j.lower(), ids)
                self.assertIn('master', r)
            # a route's journals belong to other quests (a house's own): never a main quest journal, never counted
            # among the 104, each in one row's route only, its indexes the master's in order
            for j, s in r.get('route', ()):
                self.assertNotIn(j.lower(), ids)
                self.assertEqual(list(s), sorted(set(s)), j)
        route = [j.lower() for r in ql.CHART for j, _ in r.get('route', ())]
        self.assertEqual(len(route), len(set(route)))

    def test_the_redoran_route_holds_the_rescue_of_sarethis_son(self):
        # Morrowind.esm: HR_RescueSarethi's journal indexes 10, 50, 70 and 100; rung 41 sets 10, rung 42 the rest
        row = [r for r in ql.CHART if r['id'] == 'redoran'][0]
        self.assertEqual(row['route'], (('HR_RescueSarethi', (10, 50, 70, 100)),))
        sys.path.insert(0, str(ROOT / 'tools'))
        ml = self.ml()
        it = [x for x in ml.chart_rows(ml.Library(ROOT), rows=[]) if x['row']['id'] == 'redoran'][0]
        self.assertIn(SARETHI, it['rungs'])
        self.assertIn(VENIM, it['rungs'])
        self.assertIn(COUNCIL, it['rungs'])
        self.assertIn(CHALLENGE, it['rungs'])
        self.assertIn(DUEL, it['rungs'])
        self.assertIn(HORTATOR, it['rungs'])
        self.assertEqual(it['route'], {'HR_RescueSarethi': [10, 50, 70, 100]})
        self.assertEqual(it['state'], 'WRITTEN')

    def test_every_index_a_rung_sets_is_one_the_master_has(self):
        rows = {j.lower(): s for r in ql.CHART for j, s in tuple(r['journals']) + tuple(r.get('route', ()))}
        for name, spec in ql.QUESTS.items():
            # the chart is the main quest's: the Tribunal ladder has its own, TRIBUNAL_CHART
            # (tests/test_quest_ladder_tribunal.py TribunalChartTests); a side, guild or Bloodmoon entry's indexes
            # are held to the escort table's rows (tests/test_quest_ladder_escorts.py)
            if not name.startswith('quests/main/'):
                continue
            for st in spec['stages']:
                # the stage's journal, and a second index its own step sets (an effect row of also_sets)
                also = [(m.group('quest'), int(m.group('index'))) for rx, _ in st.get('effects', ())
                        for m in (ql.ALSO.match(rx),) if m]
                for j, ix in ([st['journal']] if st.get('journal') else []) + also:
                    self.assertIn(j.lower(), rows, '%s %s' % (name, st['id']))
                    self.assertIn(ix, rows[j.lower()], '%s %s: %s %d' % (name, st['id'], j, ix))

    def test_a_second_index_an_answer_sets_is_read_back_from_its_effect_row(self):
        # Athyn Sarethi's vote sets B5_SarethiHort 50 (its journal) and HR_RescueSarethi 100 (an effect row): the chart
        # counts both; a row that only looks like one (another line, another form) is not read as an index
        rx, what = ql.also_sets('HR_RescueSarethi', 100)
        self.assertEqual(ql.ALSO.match(rx).group('quest', 'index'), ('HR_RescueSarethi', '100'))
        self.assertTrue(re.match(rx, 'Event: Journal updated (id: HR_RescueSarethi, index 100)'))
        self.assertFalse(re.match(rx, 'Event: Journal updated (id: HR_RescueSarethi, index 10)'))
        self.assertIsNone(ql.ALSO.match(r'^Event: Item added \(id: key_venimmanor, count 1\b'))
        self.assertIsNone(ql.ALSO.match(r'^Event: Journal updated \(id: HR_RescueSarethi, index \d+\)'))
        ml = self.ml()
        self.assertIn(('hr_rescuesarethi', 100), ml.chart_cover(ql)[VENIM])
        self.assertIn(('b5_sarethihort', 50), ml.chart_cover(ql)[VENIM])

    def test_every_rung_covers_a_row_and_every_named_rung_is_one(self):
        ids = {j.lower() for r in ql.CHART for j, _ in tuple(r['journals']) + tuple(r.get('route', ()))}
        named = {n for r in ql.CHART for n in r['rungs']} | {
            n for r in ql.CHART for c in r.get('checks', ()) for n in c['rungs']}
        # A name the chart gives is a rung of the ladder or, for a check of the world at a stage of the quest (the
        # Dreamer talkers, the sleepers' greeting and sleep attack, Gindrala's strange man), an entry of the macro
        # library with its header and no errors, read the way macro_library.rung_state reads it for the chart page. A
        # name that is neither (a typo, a removed entry) fails here.
        others = sorted(named - set(ql.QUESTS))
        if others:
            lib = self.ml().Library()
            bad = [n for n in others if not (lib.get(n) and lib.get(n)['header'] and not lib.get(n)['errors'])]
            self.assertEqual(bad, [], 'named in the chart, neither a rung of the ladder nor an entry of the library')
        for name, spec in ql.QUESTS.items():
            # the Tribunal ladder's rungs cover rows of TRIBUNAL_CHART, the others a row of the escort table
            # (tests/test_quest_ladder_escorts.py)
            if not name.startswith('quests/main/'):
                continue
            sets = {s['journal'][0].lower() for s in spec['stages'] if s.get('journal')}
            self.assertTrue(sets & ids or name in named, '%s covers no row of the chart' % name)

    def test_what_the_master_does_is_read_not_left_open(self):
        # every condition and check says what the masters' rows and scripts do; none is left to be read
        texts = [r.get('condition', '') for r in ql.CHART] + [
            c['what'] for r in ql.CHART for c in r.get('checks', ())]
        self.assertEqual([x for x in texts if 'to be read' in x], [])
        # the bypass: six greetings, each setting one back-door journal the chart holds, at the master's level 20
        bypass = [r for r in ql.CHART if r['id'] == 'bypass'][0]['condition']
        journals = {j for r in ql.CHART for j, _ in r['journals']}
        doors = ['B8_BackDoor%d' % i for i in range(1, 7)]
        self.assertEqual([d for d in doors if d not in bypass or d not in journals], [])
        self.assertIn('level 20 or more', bypass)
        # Sleepers Awake: 7 set by nothing, 50 by Tribunal's AzuraEnd beside the end of the main quest
        finish = {c['id']: c['what'] for r in ql.CHART for c in r.get('checks', ())}['finish']
        self.assertIn('A1_SleepersAwake 7 set by no script and no dialogue row', finish)
        self.assertIn("A1_SleepersAwake 50 set by Tribunal's AzuraEnd", finish)

    def test_rows_are_data_and_cite_their_reference_by_title_and_revision(self):
        parts = [p for p, _ in ql.CHART_PARTS]
        self.assertEqual(len(parts), len(set(parts)))
        self.assertEqual(len({r['id'] for r in ql.CHART}), len(ql.CHART))
        for ref in [ql.CHART_REFERENCE] + [r['reference'] for r in ql.CHART if r['reference']]:
            self.assertIsInstance(ref, tuple)
            self.assertEqual(len(ref), 2)
            self.assertTrue(ref[0].startswith('Morrowind:'), ref)
            self.assertIsInstance(ref[1], int)
            self.assertGreater(ref[1], 0)
        for r in ql.CHART:
            self.assertLessEqual(set(r), self.KEYS, r['id'])
            self.assertIn(r['part'], parts)
            self.assertTrue(r['title'] and r['order'], r['id'])
            checks = r.get('checks', ())
            self.assertEqual(len({c['id'] for c in checks}), len(checks), r['id'])
            for c in checks:
                self.assertEqual(set(c), {'id', 'rungs', 'what'}, c)
        # the chart's own shape: the Caius quests in order, the four tribes with the Urshilaku first, the bypass a
        # branch of its own, Sleepers Awake and the alternate ending beside the main quest
        self.assertEqual([r['order'] for r in ql.CHART if r['part'] == 'caius'], ['%d of 9' % i for i in range(1, 10)])
        tribes = [r for r in ql.CHART if r['part'] == 'nerevarines']
        self.assertEqual((len(tribes), tribes[0]['id'], tribes[0]['order']), (4, 'urshilaku', 'first of the four tribes'))
        self.assertEqual(len([r for r in ql.CHART if r['part'] == 'hortators']), 3)
        self.assertEqual([r['id'] for r in ql.CHART if r['part'] == 'skip'], ['bypass'])
        self.assertLessEqual({'sleepers', 'assassins', 'wraithguard'}, {r['id'] for r in ql.CHART if r['part'] ==
                                                                        'optional'})

    def test_every_row_and_check_of_the_library_has_a_status(self):
        ml = self.ml()
        items = ml.chart_rows(ml.Library(ROOT))
        self.assertEqual([it['row']['id'] for it in items], [r['id'] for r in ql.CHART])
        for it in items + [c for it in items for c in it['checks']]:
            self.assertIn(it['state'], ml.CHART_STATES)
            self.assertEqual(it['state'] == 'MISSING', not it['rungs'])
            self.assertEqual(len(it['rung_states']), len(it['rungs']))
        report = next(it for it in items if it['row']['id'] == 'report')
        self.assertIn('quests/main/opening_seyda_to_caius', report['rungs'])
        self.assertIn(14, report['reached']['A1_1_FindSpymaster'])

    def test_the_status_follows_the_rungs(self):
        ml = self.ml()
        lib = _ChartLib({'quests/main/a': None, 'quests/main/b': {'version': 'v0.0.74-dev4', 'commit': '7b698c2c0',
                                                                  'date': '2026-12-14', 'run': 'b_run'},
                         'quests/main/c': None})
        best = {'quests/main/a': ({'version': 'v0.0.74-dev7', 'build': '2026_12_16_v0.0.74-dev7_full-x_3d5e861',
                                   'run': 'a_r1', 'date': '2026-12-16', 'ladder': 'QUEST RESULT PASS'}, 0),
                'quests/main/c': ({'version': 'v0.0.74-dev7', 'build': '', 'run': 'c_r1', 'date': '2026-12-16',
                                   'ladder': 'QUEST RESULT INTERVENED (stage box): box'}, 1)}
        self.assertEqual(ml.chart_state(lib, best, []), ('MISSING', []))
        state, states = ml.chart_state(lib, best, ['quests/main/a', 'quests/main/b'])
        self.assertEqual(state, 'PASSED')
        self.assertIn('build 2026_12_16_v0.0.74-dev7_full-x_3d5e861, run a_r1', states[0][1])
        self.assertIn('recorded before the tries ledger', states[1][1])
        self.assertEqual(ml.chart_state(lib, best, ['quests/main/a', 'quests/main/c'])[0], 'WRITTEN')
        self.assertEqual(ml.chart_state(lib, {}, ['quests/main/a'])[1], [('written', '`quests/main/a` written, no pass '
                                                                                     'yet')])
        self.assertEqual(ml.chart_state(lib, best, ['quests/main/a', 'quests/main/gone'])[0], 'WRITTEN')
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a rung's kind shows whether it is played or assisted; with no pass yet the
        # kind it is written as, with a pass the kind its run shows (QUEST-CHART-TELEPORT-RUNS-SHOWN-PASSED-75: the
        # header's kind today labelled v0.0.75-dev2's teleported passes as played), here a header written played
        lib.entries['quests/main/a']['header']['kind'] = 'waypoint-assisted'
        lib.entries['quests/main/c']['header']['kind'] = 'waypoint-assisted'
        self.assertEqual(ml.chart_state(lib, {}, ['quests/main/a'])[1], [(
            'written', '`quests/main/a` (played, waypoint-assisted) written, no pass yet')])
        self.assertIn('`quests/main/c` (assisted, debug-intervention: its verdict INTERVENED) passed only through a '
                      'declared intervention', ml.chart_state(lib, best, ['quests/main/c'])[1][0][1])
        best['quests/main/c'][0]['ladder'] = ('QUEST RESULT INTERVENED (not a played pass): stage box rung 2 by '
                                              'teleport (the walk is played); the other rungs 0 to 9 held; the road 1 '
                                              'legs, 0 without a teleport')
        self.assertIn('`quests/main/c` (assisted, teleport-assisted: its verdict INTERVENED by teleport; the road 1 '
                      'legs, 0 without a teleport) passed only through a declared intervention',
                      ml.chart_state(lib, best, ['quests/main/c'])[1][0][1])
        self.assertIn('`quests/main/a` (played) passed in play', ml.chart_state(lib, best, ['quests/main/a'])[1][0][1])

    def test_the_main_quest_page_shows_every_row_with_its_status(self):
        ml = self.ml()
        lib = ml.Library(ROOT)
        page = ml.render_pages(lib)['docs/macros/quest-main.md']
        chart = page.split('## The chart', 1)[1].split('## Entries', 1)[0]
        lines = chart.splitlines()
        for it in ml.chart_rows(lib):
            row = [x for x in lines if x.startswith('| %s' % it['row']['title'].replace('|', '\\|'))]
            self.assertEqual(len(row), 1, it['row']['title'])
            self.assertIn('**%s**' % it['state'], row[0])
            for c in it['checks']:
                self.assertTrue(any(x.startswith('| `%s` |' % c['check']['id']) and '**%s**' % c['state'] in x
                                    for x in lines), c['check']['id'])
        self.assertIn('%s, revision %d' % ql.CHART_REFERENCE, chart)


class RoadLevelNoticeTests(unittest.TestCase):
    """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a skill raised on the open road, and the level-up it makes due, are told by a
    held notice line (the game's "Your ... skill increased to N." and "You should rest and meditate on what you've
    learned."), which the player reads and walks on from: no box, nothing to close, no harness event, so a walked rung
    goes on through it. The runs' on levelup handler answers only the level-up box, which opens after a full rest
    asleep, by a script's EnableLevelupMenu or by dbg levelup, and no step of a walked rung does any of these but the
    road to the puzzle box (RESTS below), which may rest before its fights and answers the box itself; the
    level-up itself is played after the jumps of quests/main/from_blades_apprentice_to_vivec_informants (since v0.0.75;
    up to v0.0.74 after its declared gym visits).
    These read the engine and the macros as they stand: a notice made into a box, another way to open the box, or a
    rest in a walked rung fails here."""

    WALKED = ('routes/walk_seyda_to_balmora', QUEST, CHAIN, NOTES, SHARN, ERRAND, TOMB, CULT, APPRENTICE)
    RESTS = (BOX, 'quests/main/from_caius_orders_to_puzzle_box')   # since v0.0.78 (quests/main/seg_rest_when_low)

    @staticmethod
    def src(name):
        return (ROOT / 'engine' / 'aga' / 'src' / name).read_text(encoding='latin-1')

    @staticmethod
    def body(text, head):
        i = text.index(head)
        return text[i:text.index('\n}\n', i) + 3]

    def test_the_road_notice_is_a_held_line_not_a_box(self):
        raised = self.body(self.src('aw_levelup.c'), 'static void raised_message(')
        self.assertIn('"sLevelUpMsg"', raised)
        self.assertIn('AW_UIHeldNotice(line,due?6:4,3);', raised)
        for box in ('AW_MsgBox', 'box_open(', 'AW_WorldUIOpenPanel', 'AW_LevelupRested(', 'Con_Printf'):
            self.assertNotIn(box, raised)
        held = self.body(self.src('aw_ui.c'), 'void AW_UIHeldNotice(')
        for box in ('AW_MsgBox', 'AW_WorldUIOpenPanel'):
            self.assertNotIn(box, held)

    def test_the_two_events_come_from_their_boxes_only(self):
        remote = self.src('aw_remote.c')
        self.assertIn('if(AW_MsgBoxActive())return "messagebox";', remote)
        self.assertIn('if(AW_LevelupBoxActive())return "levelup";', remote)
        self.assertEqual(remote.count('return "levelup";'), 1)
        values = self.src('aw_exec_values.c')
        self.assertIn('if(!strcmp(screen,"messagebox"))bits|=1u<<AW_EXEC_EV_MESSAGEBOX;', values)
        self.assertIn('if(!strcmp(screen,"levelup"))bits|=1u<<AW_EXEC_EV_LEVELUP;', values)

    def test_the_level_up_box_opens_after_a_rest_a_script_or_dbg_levelup_only(self):
        callers = sorted('%s: %s' % (p.name, t.strip()) for p in (ROOT / 'engine' / 'aga' / 'src').glob('*.c')
                         for t in p.read_text(encoding='latin-1').splitlines()
                         if 'AW_LevelupRested(' in t and 'int AW_LevelupRested(void)' not in t)
        self.assertEqual(callers, [
            'aw_mwhost.c: AW_LevelupRested();uncalled_calls++;return 1;',     # EnableLevelupMenu
            'aw_wait.c: if(rest_sleeping && full){int up=AW_LevelupRested();if(debug_rest)debug_level_up=up;'
            'if(up)rest_end.kind=END_LEVELUP;}'])                             # a full rest asleep
        uses = [t.strip() for t in self.src('aw_levelup.c').splitlines() if 'box_open(' in t]
        self.assertEqual(uses[:3], ['static int box_open(void)', 'int AW_LevelupRested(void){return box_open();}',
                                    'if(box_open())return;'])                # dbg levelup check
        self.assertEqual(len(uses), 4)
        self.assertTrue(uses[3].startswith('if(!box_open())Con_Printf("No level-up yet: '), uses[3])   # dbg levelup rest

    def test_no_step_of_a_walked_rung_opens_the_box(self):
        for entry in self.WALKED:
            steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (entry + '.awdbg'))]
            for t in steps:
                with self.subTest(entry=entry, step=t):
                    self.assertIsNone(re.match(r'^(dbg (rest|wait|levelup)|aw_rest|aw_wait|aw_levelup)\b', t.lower()))
                    self.assertNotIn('enablelevelupmenu', t.lower())
            # the handler stays the stop: a box none of these steps opens is something to look at, never a level-up
            self.assertIn('on levelup call quests/main/stop_on_event levelup', steps, entry)

    def test_a_walked_rung_that_may_rest_answers_the_box(self):
        box = re.compile(r'^(dbg (rest|wait|levelup)|aw_rest|aw_wait|aw_levelup)\b')
        for entry in self.RESTS:
            steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (entry + '.awdbg'))]
            # the rest until healed only, each inside its look at the health (quests/main/seg_health_ask, whole), never
            # a rest at a fixed place of the script
            ask = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_health_ask.awdbg')]
            k = ask.index('dbg rest healed')
            at = [i for i, t in enumerate(steps) if box.match(t.lower())]
            self.assertTrue(at, entry)
            for i in at:
                self.assertEqual(steps[i - k:i - k + len(ask)], ask, entry)
            self.assertIn('on levelup call quests/main/seg_levelup_due', steps, entry)
            self.assertNotIn('on levelup call quests/main/stop_on_event levelup', steps, entry)


class GoldLedgerTests(unittest.TestCase):
    """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (the coordinator, 2026-12-19): the main quest's gold over the whole ladder at
    the prices the pages and travel menus ask the preset character (asked: aw_dial.c AW_DialTradePrice and
    AW_DialBarterOffer with each speaker's record terms), from the census office's 87 to the last rung: every purchase
    and ride paid from the gold the run carries, every shortfall a named gap with the ledger's own size (GAPS), never a
    purse set back to nothing; and every gold check in the main quest's macros is the ledger's purse at its stage."""

    LAST = ERABENIMSUN_NEREVARINE
    # the ladder's roads from the census office: the segments to the last rung (rung 83, out of Akulakhan's Chamber
    # to Azura, the main quest ended and her ring taken, no gold, from rung 82, the Heart of Lorkhan struck
    # and the end begun, no gold, from rung 81, down through Dagoth Ur's
    # Facility to his first body, no gold, from rung 80, Ghostgate's prongs and the
    # four fight blessings again and on foot into Dagoth Ur's citadel, from rung 79, the sales and purchases at
    # Ghostgate before the last fights, by the Scroll of Leaguestep or, its fallback, on foot; rung 76's fallback
    # without the Mark beside it; from rung 78, on foot to Citadel Odrosal and Keening from its Tower,
    # no gold, from rung 77, on foot to Citadel
    # Vemynal and Sunder from Dagoth Vemyn, no gold, from rung 76, through Ghostgate by its
    # switches to the Ghostgate Shrine, a soul gem and no gold, from rung 75, Ghostgate's blessings, seven potions, the
    # repair prongs and four donations, from rung 74, the road to Ghostgate (no gold), from rung 73, the kit of
    # the last rungs
    # bought in Vivec and the guild guide's ride, from rung 72's Lord Vivec's plan (no gold), through rung 71's six Open
    # scrolls from Miun-Gei, rung 70's Crassius Curio's 1000 for the Belt of the
    # Hortator, rung 69's two votes, rung 68's Orvas Dren, rung 67's Yngling Half-Troll from rung 66's save, the
    # Telvanni Hortator's rungs 60 to 66, rung 59's Erabenimsun Nerevarine and all before), and the opening's own entry
    # (from the save seyda_released, the census office's 87 given in opening_restart_to_seyda's duties)
    # (and rung 27's variant by Divine Intervention, MSQ-ALT-ROUTE-DIVINE-INTERVENTION-75: the scroll bought again in
    # Balmora, its purse after the load lower by its price)
    ENDS = ('quests/main/from_heart_to_the_end', 'quests/main/from_keening_to_keening_sold_on_foot',
            'quests/main/from_ghostgate_blessed_to_ghostfence_unmarked', 'quests/main/opening_seyda_to_caius',
            'quests/main/from_corprus_cured_to_caius_recalled_divine')

    def test_a_bribed_persuasion_is_paid_from_the_purse(self):
        # QUEST-LADDER-BRIBES-NOT-IN-LEDGER-75: rung 51's Bribe 10 tries for Hlireni Indavel pay each success's 10 (the
        # window takes the gold only on success, aw_dialwin.c persuade); the ledger counts the model's run's successes
        # (SafeRun's BRIBES: five of seven), so the purse rung 52 and 53 start with is lower by them
        n = BRIBES_PAID[(SAFE, 'hlireni')]
        self.assertEqual(n, sum(1 for ok, _ in BRIBES if ok))
        rows = dict(ledger(NEREVARINE))[SAFE]
        self.assertEqual([(st, c) for st, c, _, _ in rows], [('hlireni', -10 * n)])
        self.assertIn('the game\'s rolls decide', rows[0][2])
        self.assertEqual(saved_gold(NEREVARINE), saved_gold(SAFE) - 10 * n)
        self.assertEqual(saved_gold(ZAINAB), saved_gold(NEREVARINE))
        # a persuasion step that pays bribes and names no count is refused, never a free try
        with mock.patch.dict(BRIBES_PAID, clear=True):
            with self.assertRaisesRegex(ValueError, r'from_potion_bought_to_ald_daedroth_safe: stage hlireni: '
                                                    r'persuade:bribe10 names no count of successful bribes'):
                ledger(NEREVARINE)

    def test_every_purchase_and_ride_is_paid_from_the_purse_or_a_named_gap(self):
        rows = ledger(self.LAST)
        names = [n for n, _ in rows]
        self.assertEqual(names[0], 'quests/main/chain_to_puzzle_box')
        self.assertEqual(names[-1], self.LAST)
        gaps = {}
        for name, mine in rows:
            for st, c, what, purse in mine:
                self.assertGreaterEqual(purse, 0, (name, st, what))
                if what.startswith('gap: '):
                    gaps[name] = gaps.get(name, 0) + c
        # every gap named is a real shortfall of its rung, and every shortfall is named
        self.assertEqual(set(gaps), set(GAPS), gaps)
        self.assertTrue(all(n > 0 for n in gaps.values()), gaps)
        # the gaps add up to the deepest the plain sum of the ladder's gold goes below nothing
        total, deepest = 0, 0
        for _, changes in ladder_gold(self.LAST):
            for _, c, _ in changes:
                total += c
                deepest = min(deepest, total)
        self.assertEqual(sum(gaps.values()), -deepest)

    def test_a_shortfall_in_a_rung_no_gap_names_is_refused(self):
        # rung 15's sale is what carries rungs 16 and 18 (slice 4): with Ra'Virr's offers at nothing, rung 16's healing
        # takes the purse below nothing, and no gap is named there; named, the gap is exactly the shortfall
        worthless = {item: (name, 0) for item, (name, _) in SOLD.items()}
        with mock.patch.dict(SOLD, worthless):
            with self.assertRaisesRegex(ValueError, r'from_bonebiter_orders_to_bonebiter: stage bowkit: .* no gap is '
                                                    r'named there'):
                ledger(self.LAST)
            # rung 49's ships run short too: their fares take most of the purse the ladder carries there, and its own
            # sale in Dagon Fel, between the first two, offers nothing as well; and rung 50's boats and potion, its sale
            # in Tel Mora offering nothing; rung 51's bribes then, and rung 53's boats and wares, its sales offering
            # nothing as well
            with mock.patch.dict(GAPS, {BOW: 'the sale offered nothing', SIXTH: 'the sale offered nothing',
                                        SINNAMMU: 'the sales offered nothing', POTION: 'the sale offered nothing',
                                        SAFE: 'the sales before offered nothing',
                                        ZAINAB: 'the sales offered nothing',
                                        BRIDE: 'the sales before offered nothing',
                                        FALURA: 'the sale offered nothing',
                                        ZAINAB_NEREVARINE: 'the sale before offered nothing',
                                        ERABENIMSUN_TASK: 'the sales before offered nothing',
                                        ERABENIMSUN_NEREVARINE: 'the sales before offered nothing'}):
                rows = dict(ledger(self.LAST))
        gaps = [(st, c) for name in (BOW, SIXTH) for st, c, what, _ in rows[name] if what.startswith('gap: ')]
        # (bowkit's two wares, Cheap and Standard, each short; then both rides of rung 18 before Caius's 800)
        self.assertEqual([st for st, _ in gaps], ['bowkit', 'bowkit', 'striderald', 'striderback'], gaps)
        self.assertTrue(all(c > 0 for _, c in gaps), gaps)
        late = [st for st, c, what, _ in rows[SINNAMMU] if what.startswith('gap: ')]
        self.assertEqual(late, ['shipdagon', 'shipmora', 'boatvos'], late)
        later = [st for st, c, what, _ in rows[POTION] if what.startswith('gap: ')]
        self.assertEqual(later, ['boatmora', 'potionbuy', 'boatvos'], later)
        bribes = [st for st, c, what, _ in rows[SAFE] if what.startswith('gap: ')]
        self.assertEqual(bribes, ['hlireni'], bribes)
        zainab = [st for st, c, what, _ in rows[ZAINAB] if what.startswith('gap: ')]
        self.assertEqual(zainab, ['boatmora', 'wardrobe', 'wardrobe', 'wardrobe', 'shoesbuy', 'boatvos'], zainab)
        # and rung 54's cure for the Berne blood, counted as bought
        bride = [st for st, c, what, _ in rows[BRIDE] if what.startswith('gap: ')]
        self.assertEqual(bride, ['curebuy'], bride)
        # and rung 55's boat, musk and Savile Imayn's price, its Teeth offering nothing
        falura = [st for st, c, what, _ in rows[FALURA] if what.startswith('gap: ')]
        self.assertEqual(falura, ['boataruhn', 'musk', 'bought'], falura)
        # and rung 56's boat to Vos with Falura Llervu
        nerevarine = [st for st, c, what, _ in rows[ZAINAB_NEREVARINE] if what.startswith('gap: ')]
        self.assertEqual(nerevarine, ['boatvos'], nerevarine)
        # and rung 57's three paid rides to Molag Mar
        task = [st for st, c, what, _ in rows[ERABENIMSUN_TASK] if what.startswith('gap: ')]
        self.assertEqual(task, ['boatsadrith', 'guidevivec', 'stridermolag'], task)
        # and rung 59's bribes for Han-Ammu (rung 58 moves no gold)
        self.assertEqual([st for st, c, what, _ in rows[WAR_LOVERS] if what.startswith('gap: ')], [])
        han = [st for st, c, what, _ in rows[ERABENIMSUN_NEREVARINE] if what.startswith('gap: ')]
        self.assertEqual(han, ['hanammu'], han)

    def test_a_dearer_page_moves_the_purse_and_the_checks(self):
        # the ledger follows the asked prices: Nibani Maesa's potions dearer by one gold each take the ten trades'
        # difference from rung 35 on, each trade priced after the ones before it in her one conversation
        points = ledger_points(self.LAST)
        dear = ('Standard Restore Health Potion', 36, 1, RESTOCKS)
        with mock.patch.dict(WARES['nibani maesa'], {'p_restore_health_s': dear}):
            moved = ledger_points(self.LAST)
        def spent():   # every Standard bought on her page over the ladder (rung 16's one and rung 35's ten)
            return sum(sum(each) for q in ladder_chain(self.LAST) for s in ql.QUESTS[q]['stages']
                       if s['kind'] == 'buy' and s['speaker'] == 'nibani maesa'
                       for item, _, each in stage_trades(q, s['id']) if item == 'p_restore_health_s')
        before = spent()
        with mock.patch.dict(WARES['nibani maesa'], {'p_restore_health_s': dear}):
            rise = spent() - before
        self.assertGreater(rise, 0)
        self.assertEqual(moved[(KEY, 'start')], points[(KEY, 'start')] - rise)

    def test_a_conversations_trades_each_raise_the_next_price_and_goodbye_ends_it(self):
        # aw_dialwin.c barter_disposition: each accepted trade adds iBarterSuccessDisposition (1) to the disposition the
        # page prices the next one at; goodbye writes the conversation's start back. So ten potions from one page cost
        # what ten single trades at rising dispositions cost, and a second conversation starts from the first price.
        each = prices('nibani maesa', 35, 10, ranks_at(TOKENS))
        self.assertEqual(each, [asked('nibani maesa', 35, ranks=ranks_at(TOKENS), trades=k) for k in range(10)])
        self.assertGreater(each[0], each[-1])
        self.assertEqual(sorted(each, reverse=True), each)
        self.assertEqual(prices('nibani maesa', 35, 1, ranks_at(TOKENS)), each[:1])
        # a sale is offered more as the disposition rises (the same terms as buying)
        sold = prices("ra'virr", 74, 2, ranks_at(RITE), buying=False)
        self.assertLessEqual(sold[0], sold[1])

    def test_rung_20_leaves_the_exclusive_on_her_page(self):
        # slice 4 (the coordinator's decision of 2026-12-19): the two Exclusive Restore Health of Folvys Andalor's chest
        # are not bought; the caves' healing is the rest of her page and Lloros Sarano's, and the kit's
        spec = [s for s in ql.QUESTS[MOUTH]['stages'] if s['id'] == 'healbuy'][0]
        self.assertNotIn('p_restore_health_e', [item for item, _ in spec['wares']])
        steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (MOUTH + '.awdbg'))]
        self.assertFalse([t for t in steps if 'p_restore_health_e' in t and t.startswith(('dbg barter', 'waitfor'))])

    def test_the_sale_is_what_the_run_carries_and_counts_at_the_offered_price(self):
        # rung 15's gearsale sells only what the ladder's runs carry there: rung 2's iron battle axe and the two
        # Taldam's Scorcher scrolls of rung 4's errand, none of them used after it; rung 10's thugsale what the thugs'
        # bodies gave (THUG_LOOT), so no later save carries it
        spec = [s for s in ql.QUESTS[RITE]['stages'] if s['id'] == 'gearsale']
        self.assertEqual(len(spec), 1)
        wares = dict(spec[0]['wares'])
        carried = dict(tql.RiteTests.SAVED['items'])
        for item, n in wares.items():
            self.assertEqual(carried.get(item, 0), n, item)
        self.assertEqual(wares, {'iron battle axe': 1, 'sc_taldamsscorcher': 2})
        self.assertFalse(set(carried) & set(THUG_LOOT))
        loot = ql.QUESTS[HULEEYA]['stages']
        fight = [s for s in loot if any('npcloot' in p for p, _ in s.get('lines') or ())]
        self.assertEqual(len(fight), 1)
        rows = dict(ledger(self.LAST))[RITE]
        got_rows = [c for st, c, _, _ in rows if st == 'gearsale']
        self.assertEqual(sum(got_rows), sum(sum(each) for _, _, each in stage_sales(RITE, 'gearsale')))
        self.assertEqual(sum(got_rows), 63)
        gear = [c for st, c, _, _ in dict(ledger(self.LAST))[HULEEYA] if st == 'thugsale']
        self.assertEqual(sum(gear), 99)
        self.assertLess(sum(gear), MERCHANT_GOLD['miun_gei'])
        # the merchant's gold covers it (his record's 600), and the stage's check is the ledger's purse after it
        self.assertLess(sum(got_rows), MERCHANT_GOLD["ra'virr"])
        sale = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_sell_ravirr_gear.awdbg')]
        self.assertIn('waitfor item gold_001 >= %d timeout 10' % ledger_points(RITE)[(RITE, 'gearsale')], sale)

    def test_rung_10s_sale_pays_the_book_and_the_rides_after_it(self):
        # in play the purse held 210 at Jobasha's, the book took 191 and the 19 left did not pay the ride to Balmora.
        # The sale's check leaves 60 gold after the book at the highest price he asks (a weapon drawn), which pays the
        # ride of rung 12; the 210 with the gear's gold hold it, without it they do not
        floor, book = stage_floor(HULEEYA, 'thugsale'), WARES['jobasha']['bk_progressoftruth'][1]
        highest = asked('jobasha', book, trades=int(TRADE['settings']['fDispWeaponDrawn']))
        self.assertEqual((highest, floor - highest), (191, 60))
        ride = -sum(c for st, c, _, _ in dict(ledger(self.LAST))[REPORT] if st == 'striderback')
        self.assertLess(ride, 60)
        self.assertLess(210 - highest, ride)
        gear = sum(sum(each) for _, _, each in stage_sales(HULEEYA, 'thugsale'))
        self.assertGreaterEqual(210 + gear, floor)
        self.assertGreaterEqual(ledger_points(self.LAST)[(HULEEYA, 'huleeyakept')], floor)

    def test_the_lowest_purse_of_the_ladder(self):
        # the purse never goes below nothing; its lowest is after rung 49's first ship, before its sale in Dagon Fel,
        # and up to rung 48 after rung 18's two rides back to Caius, before his 800; after rung 12's ride back to him,
        # the lowest before rung 10 sold the thugs' gear, it is well above both (the margins the README names)
        rows = ledger(self.LAST)
        low = min((purse, name, st) for name, mine in rows for st, c, what, purse in mine)
        self.assertEqual(low[1:], (SINNAMMU, 'shipdagon'))
        self.assertGreaterEqual(low[0], 0)
        chain = [n for n, _ in rows]
        report = [purse for st, c, what, purse in dict(rows)[REPORT] if st == 'striderback']
        self.assertGreater(report[0], 60)
        later = min((purse, name, st) for name, mine in rows[chain.index(RITE):] for st, c, what, purse in mine)
        self.assertEqual(later, low)
        upto48 = min((purse, name, st) for name, mine in rows[chain.index(RITE):chain.index(SINNAMMU)]
                     for st, c, what, purse in mine)
        self.assertEqual(upto48[1:], (SIXTH, 'striderback'))
        self.assertGreater(upto48[0], later[0])

    def test_the_verdicts_gold_rows_are_the_ledgers_purse(self):
        # the start states and kept stages of tools/quest_ladder.py that name a gold check name the ledger's purse there
        points = ledger_points(self.LAST)
        rows = []
        for name in ladder_chain(self.LAST):
            for spec in ql.QUESTS[name]['stages']:
                for pat, what in spec.get('state') or ():
                    m = re.search(r'gold_001 >= (\d+)', pat)
                    if m:
                        rows.append((name.split('/')[-1], spec['id'], int(m.group(1)), points[(name, spec['id'])]))
                        self.assertIn(m.group(1), what)
        self.assertEqual(len(rows), 3, rows)
        self.assertEqual([r for r in rows if r[2] != r[3]], [], rows)

    def test_the_readme_states_the_ledgers_gaps(self):
        # tests/macros/README.md says what the ledger says: no gap (GAPS empty, none in the rows), the sale's gold of
        # rung 15 and the lowest purse with its place, and rung 2's prices
        text = ' '.join((ROOT / 'tests' / 'macros' / 'README.md').read_text(encoding='utf-8').split())
        rows = ledger(self.LAST)
        self.assertEqual(GAPS, {})
        self.assertFalse([w for _, mine in rows for _, _, w, _ in mine if w.startswith('gap: ')])
        para = text[text.index('The main quest\'s gold is one ledger'):]
        para = para[:para.index('## ')]
        self.assertIn('There is no gap at the asked prices', para)
        sale = sum(c for st, c, _, _ in dict(rows)[RITE] if st == 'gearsale')
        self.assertIn("to Ra'Virr for %d gold" % sale, para)
        gear = sum(c for st, c, _, _ in dict(rows)[HULEEYA] if st == 'thugsale')
        self.assertIn('to Miun-Gei for %d gold' % gear, para)
        self.assertIn('rung 10\'s sale asks %d' % stage_floor(HULEEYA, 'thugsale'), para)
        dagon_fel = sum(c for st, c, _, _ in dict(rows)[SINNAMMU] if st == 'sale')
        self.assertIn('to Heifnir in Dagon Fel for %d gold' % dagon_fel, para)
        tel_mora = sum(c for st, c, _, _ in dict(rows)[POTION] if st == 'sale')
        self.assertIn('to Daynali Dren in Tel Mora for %d gold' % tel_mora, para)
        berwen = sum(c for st, c, _, _ in dict(rows)[ZAINAB] if st == 'sale')
        self.assertIn('to Berwen in Tel Mora for %d gold' % berwen, para)
        madstone = sum(c for st, c, _, _ in dict(rows)[ZAINAB] if st == 'madstone')
        self.assertIn('the Madstone to Elegnan there for %d gold' % madstone, para)
        self.assertIn("rung 51's five Bribe 10 for Hlireni Indavel, %d gold" % (
            BRIBES_PAID[(SAFE, 'hlireni')] * ql.BRIBE['persuade:bribe10']), para)
        low = [purse for st, _, _, purse in dict(rows)[REPORT] if st == 'striderback'][0]
        self.assertIn("rung 12's ride back to Caius, at %d, before his 200" % low, para)
        chain = [n for n, _ in rows]
        later = min(purse for _, mine in rows[chain.index(RITE):] for _, _, _, purse in mine)
        self.assertIn("rung 49's first ship, at %d, before its sale" % later, para)
        upto48 = min(purse for _, mine in rows[chain.index(RITE):chain.index(SINNAMMU)] for _, _, _, purse in mine)
        self.assertIn("rung 18's two rides back to Caius, at %d, before his orders' 800" % upto48, para)
        self.assertIn("rung 20 leaves Folvys Andalor's two Exclusive Restore Health on her page", para)
        prices = (paid('thorek', 'iron battle axe', 1, BOX), paid('sharn gra-muzgob', 'p_restore_health_s', 1, BOX),
                  paid('mebestian ence', 'silver war axe', 1, TOMB))
        left = ledger_points(TOMB)[(TOMB, 'axebuy')] - prices[2]
        self.assertIn('(%d for the axe, %d for the potion, %d for rung 7\'s axe, from the gold ledger above) leave %d of '
                      'the 287 gold, with a second potion %d' % (prices + (left, left - prices[1])), text)

    def test_the_census_offices_gold_is_the_masters(self):
        # the ledger's first 87: Sellus Gravius' answer in the census office adds it (Morrowind.esm INFO
        # 1729913769476329813, its result: Additem, "Gold_001", 87), as rung 1's duties stage names it
        duties = next(s for s in ql.QUESTS['quests/main/opening_restart_to_seyda']['stages'] if s['id'] == 'duties')
        self.assertIn('%d gold' % CENSUS_GOLD, duties['master'])
        self.assertEqual(CENSUS_GOLD, 87)

    def test_the_faction_term_prices_by_the_ranks_of_the_rung(self):
        # the derived disposition's faction term (aw_dial.c AW_DialDisposition, fDispFactionMod 3, rank base 1, rank
        # mult 0.5): the speaker's faction's lowest reaction toward a faction the player is in, or its own reaction for a
        # member; the joins and promotions are the ladder's own (rank_changes), the ranks as each rung starts
        self.assertEqual(ranks_at(BOX), {})
        self.assertEqual(ranks_at(BOW), {'blades': 3})
        self.assertEqual(ranks_at(MOUTH), {'blades': 3, 'ashlanders': 0})
        self.assertEqual(ranks_at(TOKENS), {'blades': 5, 'ashlanders': 0})
        _, plain = trade_terms('folvys andalor')
        _, blades3 = trade_terms('folvys andalor', ranks_at(BOW))        # the Temple toward the Blades -1, rank 3
        _, member = trade_terms('nibani maesa', ranks_at(TOKENS))         # a clanfriend: the Ashlanders' own +3
        _, outsider = trade_terms('nibani maesa', ranks_at(BOW))          # the Ashlanders toward the Blades -1, rank 3
        _, none = trade_terms('thorek', ranks_at(TOKENS))                 # no faction, no term (a Nord: +5)
        self.assertEqual((plain, blades3, member, outsider, none), (40, 32, 49, 32, 45))

    def test_every_price_of_a_rung_holds_with_the_ranks_it_starts_with(self):
        # the model's pages and menus price with the ranks a rung starts with (ranks_at); the ledger with the ranks at
        # each stage: no join or promotion inside a rung moves a price after it, so the two agree
        for end in self.ENDS:
            for name in ladder_chain(end):
                start, ranks = ranks_at(name), ranks_at(name)
                for spec in ql.QUESTS[name]['stages']:
                    if spec['kind'] in ('buy', 'sell'):
                        who, buying = spec['speaker'], spec['kind'] == 'buy'
                        for item, _ in spec.get('wares') or ((spec['item'], 1),):
                            value = WARES[who][item][1] if buying else SOLD[item][1]
                            self.assertEqual(asked(who, value, buying=buying, ranks=start),
                                             asked(who, value, buying=buying, ranks=ranks), (name, spec['id'], item))
                    if spec['kind'] == 'travel':
                        m = FARE.search(spec.get('master', ''))
                        fare = int(m.group(1) or m.group(2))
                        self.assertEqual(asked(spec['speaker'], fare, True, ranks=start),
                                         asked(spec['speaker'], fare, True, ranks=ranks), (name, spec['id']))
                    ranks.update(rank_changes(spec))

    def gold_checks(self):
        """Every gold check the ladder's rungs reach: {(file, line): (N, [the ledger's purse at each place it runs])}."""
        found = {}
        for end in self.ENDS:
            self.collect(end, found)
        # the resumes beside the chain (WALK-WEDGED-BALMORA-CAIUS-77): each read with its rung's purse
        import json
        chain = json.loads((ROOT / 'tests' / 'macros' / 'main-chain.json').read_text(encoding='utf-8'))
        for rung in chain['rungs']:
            for r in rung.get('resumes', ()):
                self.collect(rung['entry'], found, played=r['entry'])
        return found

    def collect(self, end, found, played=None):
        """The gold checks of the ladder's rungs to END into FOUND. PLAYED (a resume of the rung END, main-chain.json's
        resumes, WALK-WEDGED-BALMORA-CAIUS-77): END's stages only, read in the resume's file, which repeats END's lines
        from a stop on its road: its save holds the run there, so its checks read END's purse at the same stage."""
        points = ledger_points(end)
        for name, _ in ledger(end):
            if played and name != end:
                continue
            stages = [s['id'] for s in ql.QUESTS[name]['stages']]
            stage = stages[0]
            for path, no, t in chain_sources(ROOT / 'tests' / 'macros' / ((played or name) + '.awdbg')):
                m = STAGE_MARK.match(t)
                if m and m.group(1) in stages:
                    stage = m.group(1)
                m = GOLD_CHECK.match(t)
                if m:
                    # a rung of GOLD_FLOORS checks the floor its next purchases need, every other the ledger's purse;
                    # at a rung's keep, what its successor's start asks (keep_gold, the hand-over)
                    want = keep_gold(name) if stage == kept_stage(name) else None
                    if want is None:
                        want = gold_floor(name, stage) if name in GOLD_FLOORS else points[(name, stage)]
                    if stage_floor(name, stage) is not None:   # a sale's check that asks a later purchase's need
                        want = stage_floor(name, stage)
                    key = (Path(path).relative_to(ROOT).as_posix(), no)
                    found.setdefault(key, (int(m.group(1)), []))[1].append(((played or name).split('/')[-1], stage,
                                                                            want))

    def test_every_gold_check_is_the_ledgers_purse(self):
        # a gold check reads what the ledger says the run carries at its stage (the least of its places, for a
        # segment more than one rung calls), never a typed figure
        wrong = ['%s:%d: >= %d, the ledger %d (%s)' % (f, no, n, min(p for _, _, p in at), at)
                 for (f, no), (n, at) in sorted(self.gold_checks().items()) if n != min(p for _, _, p in at)]
        self.assertEqual(wrong, [])

    def test_every_rung_headers_gold_expect_is_the_ledgers_purse_at_its_end(self):
        # an entry's `#% expect: ... item gold_001 >= N` is read when its run ends: the purse the ledger carries out of
        # that rung (up to slice 4 two were typed: 800 and 1800, the second more than the run carries); a rung of
        # STAGE_FLOORS asks that floor
        found = []
        for name in ladder_chain(self.LAST):
            path = ROOT / 'tests' / 'macros' / (name + '.awdbg')
            for t in path.read_text(encoding='utf-8').split('\n'):
                m = re.match(r'^#% expect: .*\bitem gold_001 >= (\d+)', t)
                if m:
                    end = [stage_floor(n, s) for n, s in STAGE_FLOORS if n == name] or [
                        purse for _, _, _, purse in dict(ledger(name))[name]]
                    found.append((name.split('/')[-1], int(m.group(1)), end[-1] if end else None))
        self.assertTrue(found)
        self.assertEqual([f for f in found if f[1] != f[2]], [], found)

    def test_every_gold_check_of_the_main_quest_is_reached_by_the_ladder(self):
        reached = set(self.gold_checks())
        typed = set()
        for path in sorted((ROOT / 'tests' / 'macros' / 'quests' / 'main').glob('*.awdbg')):
            for no, t in script_lines(path):
                if GOLD_CHECK.match(t):
                    typed.add((path.relative_to(ROOT).as_posix(), no))
        self.assertEqual(sorted(typed - reached), [])


if __name__ == '__main__':
    unittest.main()
