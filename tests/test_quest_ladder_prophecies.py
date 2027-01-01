# SPDX-License-Identifier: GPL-3.0-only
"""The main quest ladder's tests from the Ministry of Truth's key to the trials' orders: MinistryKeyTests, MiloFreedTests,
HolamayanTests, ProphecyTests, BackTests, ToldTests, KogoruhnTests, TokensTests, KeyTests, ShieldTests, RiddleTests,
CavernTests and TrialsTests. Each plays its rung's macro against the models of tests/quest_ladder_data.py (imported
whole), as tests/test_quest_ladder.py does, and reaches an earlier rung's test case as tql.NAME (never imported, so that
discovery runs each once).

Moved out of tests/test_quest_ladder.py unchanged on 2026-12-20, when that module reached the release's text limit
(tools/release.py TEXT_LIMIT)."""
import io
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / p) for p in ('tests', 'tools', 'src')]
from quest_ladder_data import *  # noqa: E402,F401,F403 (the tables, models and helpers, whole)
import test_quest_ladder as tql  # noqa: E402

# QUEST-VERDICT-POTIONS-ASSUME-EMPTY-75: the v0.0.75-dev11 run of rung 28 (the ladder's own console log, cut to the
# script's start, the potions stage and the ascent; verbatim but for the trailing spaces of the echoed lines). The save
# caius_recalled carried three Levitation potions
# (written by a v0.0.75-dev2 run whose Tel Fyr flights were the teleport fallback, so Caius's three were never drunk),
# both potions were taken (now 4, now 5), and the flight up to the Ministry of Truth found no route (map vivec_city,
# Exterior, cell 4,-13, Ascadian Isles Region / Vivec, Temple, local 286 -2743 160, global 33914 -103132 643, facing N
# 350, tilt 0; the target alvela saram, reference 295994). Its verdict then failed the potions stage ("count 1, now 2"
# looked for) and never named the flight; the wait for a route line ran 30 s after the planner had said it had none.
DEV11_MINISTRY = """\
dbgscript quests/main/from_caius_recalled_to_ministry_key.awdbg started: 543 steps from AWCTL:awdbg/quests/main/from_caius_recalled_to_ministry_key.awdbg
ladder potions : the two Levitation potions Mehra Milo left beside her note taken
batch dbgs1-8 step 53/64 completed in 0.000 s: echo ladder potions: the two Levitation potions Mehra Milo left beside her note taken at quests/main/from_caius_recalled_to_ministry_key.awdbg:67
Console log: logs/r28-note.log closed, logs/r28-potions.log next.
Console log: logs/r28-potions.log open (appended), shots into shots/r28-potions/; dbg logtofile off closes it.
batch dbgs1-8 step 54/64 completed in 0.000 s: dbg logtofile r28-potions at quests/main/from_caius_recalled_to_ministry_key.awdbg:67
batch dbgs1-8 step 55/64 completed in 0.000 s: assert map vpi012 (map vpi012, scene vpi012, screen game, in play) at quests/main/from_caius_recalled_to_ministry_key.awdbg:67
interact: start: item P_Levitation_Q (15 of 15), reference 470814, base game, map vpi012 (Interior) at 3 66 -4; by walk over the path grid
batch dbgs1-8 step 56/64 completed in 0.000 s: dbg interact ref 470814 walk path at quests/main/from_caius_recalled_to_ministry_key.awdbg:67
interact: reached item P_Levitation_Q (15 of 15): (in reach where the player stands: no walk); 30 from the eye (use reach 48), aimed at its measured middle, the box: its drawn model; map vpi012, Interior, cell "Vivec, Milo's Quarters", local -27 55 -15, facing E 069 P:9
interact: orbit: the focus where the face stands is an item, plant or object (Quality Rising Force Potion), not it; round it on 2 rings (32, 22 from its middle; its use reach on this level 0 to 34), a stand every 30 degrees, the left first (from its first stand there the focus is it), the crosshair on 9 positions at each, standing and crouched (it lies lower than the eye)
interact: orbit stand 1 of ring 1 (where the ring starts, 32 from its middle) reached, at map vpi012, Interior, cell "Vivec, Milo's Quarters", local -27 55 -15, facing E 069 P:4
interact: orbit stand 1 of ring 1 (where the ring starts, 33 from its middle), standing, the crosshair on its middle, facing E 069 P:9: the focus is an item, plant or object (Quality Rising Force Potion)
interact: orbit stand 1 of ring 1 (where the ring starts, 33 from its middle), standing, the crosshair on the side facing the eye, facing E 069 P:9: the focus is an item, plant or object (Quality Rising Force Potion)
interact: orbit stand 1 of ring 1 (where the ring starts, 33 from its middle), standing, the crosshair on the near corner, facing E 070 P:9: the focus is an item, plant or object (Quality Rising Force Potion)
interact: orbit stand 1 of ring 1 (where the ring starts, 33 from its middle), standing, the crosshair on the other near side, facing E 070 P:9: the focus is an item, plant or object (Quality Rising Force Potion)
interact: orbit stand 1 of ring 1 (where the ring starts, 33 from its middle), standing, the crosshair on its top, facing E 069 P:4: the focus is an item, plant or object (Quality Rising Force Potion)
interact: orbit stand 1 of ring 1 (where the ring starts, 33 from its middle), standing, the crosshair on a little above its middle, facing E 069 P:7: the focus is an item, plant or object (Quality Rising Force Potion)
interact: orbit stand 1 of ring 1 (where the ring starts, 33 from its middle), standing, the crosshair on a little below its middle, facing E 069 P:11: the focus is an item, plant or object (Quality Rising Force Potion)
interact: orbit stand 1 of ring 1 (where the ring starts, 33 from its middle), standing, the crosshair on a little left of its middle, facing NE 067 P:9: the focus is it
interact: use on P_Levitation_Q (15 of 15): the focus is it (an item, plant or object), 30 from the eye, found by the orbit at stand 1 of ring 1, standing, a little left of its middle; the use key's command
Event: Item added (id: p_levitation_q, count 1, now 4)
interact: done: item taken: P_Levitation_Q (15 of 15) (P_Levitation_Q carried 4, was 3); also notice: Picked up Quality Rising Force Potion.; at map vpi012, Interior, cell "Vivec, Milo's Quarters", local -27 55 -15, facing NE 067 P:9; full gameplay; route straight (the target nearer than the path grid), orbit: the focus at stand 1 of ring 1, standing, a little left of its middle after 8 crosshair positions
batch dbgs1-8 step 57/64 completed in 4.298 s: waitfor line "interact: done" timeout 300 (map vpi012, scene vpi012, screen game, in play) at quests/main/from_caius_recalled_to_ministry_key.awdbg:67
batch dbgs1-8 step 58/64 completed in 0.000 s: waitfor line "interact: done: item taken" timeout 1 (map vpi012, scene vpi012, screen game, in play) at quests/main/from_caius_recalled_to_ministry_key.awdbg:67
interact: start: item P_Levitation_Q (14 of 15), reference 470815, base game, map vpi012 (Interior) at 3 63 -4; by walk over the path grid
batch dbgs1-8 step 59/64 completed in 0.000 s: dbg interact ref 470815 walk path at quests/main/from_caius_recalled_to_ministry_key.awdbg:67
interact: reached item P_Levitation_Q (14 of 15): (in reach where the player stands: no walk); 29 from the eye (use reach 48), aimed at its measured middle, the box: its drawn model; map vpi012, Interior, cell "Vivec, Milo's Quarters", local -27 55 -15, facing E 075 P:9
interact: use on P_Levitation_Q (14 of 15): the focus is it (an item, plant or object), 29 from the eye; the use key's command
Event: Item added (id: p_levitation_q, count 1, now 5)
interact: done: item taken: P_Levitation_Q (14 of 15) (P_Levitation_Q carried 5, was 4); also notice: Picked up Quality Rising Force Potion.; at map vpi012, Interior, cell "Vivec, Milo's Quarters", local -27 55 -15, facing E 075 P:9; full gameplay; route straight (the target nearer than the path grid)
batch dbgs1-8 step 60/64 completed in 0.919 s: waitfor line "interact: done" timeout 300 (map vpi012, scene vpi012, screen game, in play) at quests/main/from_caius_recalled_to_ministry_key.awdbg:67
batch dbgs1-8 step 61/64 completed in 0.000 s: waitfor line "interact: done: item taken" timeout 1 (map vpi012, scene vpi012, screen game, in play) at quests/main/from_caius_recalled_to_ministry_key.awdbg:67
batch dbgs1-8 step 62/64 completed in 0.000 s: waitfor item p_levitation_q >= 2 timeout 10 (item p_levitation_q: 5 carried) at quests/main/from_caius_recalled_to_ministry_key.awdbg:67
Shot: shots/r28-potions/potions-taken.pcx; map vpi012; interior; base game; cell INT 1001 Vivec, Milo's Quarters; region none (interior); global XYZ none (interior); local XYZ -27 55 -15; facing E 075; tilt 9; game day 19.8.427 01:26; clicked: none
batch dbgs1-8 step 63/64 completed in 0.000 s: dbg screenshot potions-taken at quests/main/from_caius_recalled_to_ministry_key.awdbg:67
batch dbgs1-8 step 64/64 completed in 0.000 s: assert health > 0 (health 65.3 of 65.3) at quests/main/from_caius_recalled_to_ministry_key.awdbg:67
batch dbgs1-8 done: completed (64 completed, 0 failed, 0 timed-out, 0 hang, 0 cancelled, 0 not-run) in 100.123 s
ladder ascent : leg 1 of 1, Alvela Saram at the Ministry of Truth ' s top entrance, reference 295994
batch dbgs1-9 step 39/59 completed in 0.000 s: echo ladder ascent: leg 1 of 1, Alvela Saram at the Ministry of Truth's top entrance, reference 295994 at quests/main/from_caius_recalled_to_ministry_key.awdbg:70
Console log: logs/r28-hallout-leg2.log closed, logs/r28-ascent.log next.
Console log: logs/r28-ascent.log open (appended), shots into shots/r28-ascent/; dbg logtofile off closes it.
batch dbgs1-9 step 40/59 completed in 0.000 s: dbg logtofile r28-ascent at quests/main/from_caius_recalled_to_ministry_key.awdbg:70
batch dbgs1-9 step 41/59 completed in 0.000 s: assert item p_levitation_q >= 2 (item p_levitation_q: 5 carried) at quests/main/from_caius_recalled_to_ministry_key.awdbg:70
levitate : p_levitation_q drunk, then the flight to reference 295994
batch dbgs1-9 step 42/59 completed in 0.000 s: echo levitate: p_levitation_q drunk, then the flight to reference 295994 at quests/main/from_caius_recalled_to_ministry_key.awdbg:70
batch dbgs1-9 step 43/59 completed in 0.000 s: assert item p_levitation_q >= 1 (item p_levitation_q: 5 carried) at quests/main/from_caius_recalled_to_ministry_key.awdbg:70
Event: Item removed (id: p_levitation_q, count 1, now 4)
Alchemy: drank Quality Rising Force Potion (p_levitation_q): 1 of 1 effects landed.
inventory: use: done: 1 p_levitation_q ("Quality Rising Force Potion") with the inventory window's own keys (row 20 of 31, All; E), carried 5 -> 4; the window said "Drank Quality Rising Force Potion"; the inventory window closed
batch dbgs1-9 step 44/59 completed in 0.000 s: dbg inventory use p_levitation_q at quests/main/from_caius_recalled_to_ministry_key.awdbg:70
batch dbgs1-9 step 45/59 completed in 0.000 s: waitfor line "inventory: use: done: 1 p_levitation_q " timeout 10 (map vivec_city, scene vivec_city, screen game, in play) at quests/main/from_caius_recalled_to_ministry_key.awdbg:70
batch dbgs1-9 step 46/59 completed in 1.011 s: sleep 1 at quests/main/from_caius_recalled_to_ministry_key.awdbg:70
Shot: shots/r28-ascent/fly-alvela-drunk.pcx; map vivec_city; exterior; base game; cell CELL 4,-13; region Ascadian Isles Region / Vivec, Temple; global XYZ 33914 -103132 643; local XYZ 286 -2743 160; facing N 349; tilt 0; game day 19.8.427 03:37; clicked: none
batch dbgs1-9 step 47/59 completed in 0.000 s: dbg screenshot fly-alvela-drunk at quests/main/from_caius_recalled_to_ministry_key.awdbg:70
fly : to reference 295994 by the player ' s own Levitate
batch dbgs1-9 step 48/59 completed in 0.000 s: echo fly: to reference 295994 by the player's own Levitate at quests/main/from_caius_recalled_to_ministry_key.awdbg:70
dbg levitate: off
batch dbgs1-9 step 49/59 completed in 0.000 s: dbg levitate status at quests/main/from_caius_recalled_to_ministry_key.awdbg:70
batch dbgs1-9 step 50/59 completed in 0.000 s: waitfor line "dbg levitate: off" timeout 5 (map vivec_city, scene vivec_city, screen game, in play) at quests/main/from_caius_recalled_to_ministry_key.awdbg:70
goto: start: person alvela saram, reference 295994, base game, Exterior cell 3,-13 at global 31764 -101349 3323; by fly
batch dbgs1-9 step 51/59 completed in 0.000 s: dbg goto ref 295994 fly at quests/main/from_caius_recalled_to_ministry_key.awdbg:70
goto: fly to alvela saram from map vivec_city, Exterior, cell 4,-13 (Ascadian Isles Region / Vivec, Temple), local 286 -2743 160, global 33914 -103132 643, facing N 350 P:0: Levitate 15 for 44 s, 76 units/s along the view; the route is chosen
goto: done: failed: no route: alvela saram none of the 49 flight routes from here is open and within the view's tilt (65 up, 75 down); the straight line: blocked 940 short of its end by the map (a wall, a floor, a rock or a fixed shape); at map vivec_city, Exterior, cell 4,-13 (Ascadian Isles Region / Vivec, Temple), local 286 -2743 160, global 33914 -103132 643, facing N 350 P:0; at map vivec_city, Exterior, cell 4,-13 (Ascadian Isles Region / Vivec, Temple), local 286 -2743 160, global 33914 -103132 643, facing N 350 P:0; full gameplay; route flight not started, 0 units flown in 0 s
batch dbgs1-9 step 52/59 timed-out in 30.005 s: waitfor line "goto: fly: route " timeout 30 (not true after 30.005 s (timeout 30.000 s): map vivec_city, scene vivec_city, screen game, in play) at quests/main/from_caius_recalled_to_ministry_key.awdbg:70
batch dbgs1-9 step 53/59 not-run: dbg screenshot fly-alvela-rising
batch dbgs1-9 step 54/59 not-run: waitfor line "goto: done: reached" timeout 330
batch dbgs1-9 step 55/59 not-run: dbg screenshot fly-alvela-arrived
batch dbgs1-9 step 56/59 not-run: assert health > 0
batch dbgs1-9 step 57/59 not-run: waitfor map vivec_city timeout 30
batch dbgs1-9 step 58/59 not-run: assert item p_levitation_q >= 1
batch dbgs1-9 step 59/59 not-run: assert health > 0
batch dbgs1-9 done: timed-out (51 completed, 0 failed, 1 timed-out, 0 hang, 0 cancelled, 7 not-run) in 345.433 s
dbgscript quests/main/from_caius_recalled_to_ministry_key.awdbg done: timed-out (481 of 543 steps ended, 8 not completed) in 1310.101 s
""".splitlines()
DEV11_NO_ROUTE = [t for t in DEV11_MINISTRY if t.startswith(('goto: start: person alvela', 'goto: fly to alvela',
                                                             'goto: done: failed: no route'))]


class MinistryKeyTests(unittest.TestCase):
    """Rung 28 as a waypoint entry (quests/main/from_caius_recalled_to_ministry_key): from the save caius_recalled, one
    Open scroll given (declared: her door's key is disabled for the whole game), to Mehra Milo's door in the Hall of
    Wisdom (the declared teleport), the scroll read at its lock once no one would see it, her door used,
    her note read where it lies (A2_4_MiloGone 10) and taken with the reader's Take, her potions, out to the Temple
    canton (walked), up to the Ministry of Truth (a potion drunk, the declared teleport), Alvela Saram's key (15), kept
    over ministry_key."""

    SAVED = {'map': 'bmcaius',
             'journal': dict(tql.CaiusRecalledTests.SAVED['journal'], A2_4_MiloCaiusGone=5, A2_4_MiloGone=1),
             'items': dict(tql.CaiusRecalledTests.SAVED['items'], gold_001=saved_gold(MINISTRY), caius_pants=1, caius_shirt=1, caius_ring=1,
                           sc_divineintervention=1)}

    def run_ministry(self, saved=None, **kw):
        kw.setdefault('talks', MINISTRY_TALKS)
        return MinistryRun(quest=MINISTRY, total=MINISTRY_STEPS, saved=saved or self.SAVED, **kw).log()

    def carrying(self, n):
        """The save caius_recalled with N Quality Levitation potions carried already (QUEST-VERDICT-POTIONS-ASSUME-
        EMPTY-75: the v0.0.75-dev11 run's save carried 3; the start refuses any but 0 since)."""
        return dict(self.SAVED, items=dict(self.SAVED['items'], p_levitation_q=n))

    @staticmethod
    def potions_at(n, change=None):
        """The model's changes with N Quality Levitation potions carried when the potions stage begins (set as its
        console log opens, past the start's exact 0): the verdict's counts judged from what the run reads, whatever
        it is."""
        return {**(change or {}), ('dbg logtofile r28-potions', 1): {'game': {'items': {'p_levitation_q': n}}}}

    @staticmethod
    def detail(v, stage, rung):
        return next(d for s, r, ok, d in v.report if (s, r) == (stage, rung))

    assertFails = tql.LadderTests.assertFails

    def assertFailsOutside(self, lines, stage, *words):
        v, line = judge(lines)
        prefix = 'QUEST RESULT FAIL (stage %s, outside the ladder): ' % stage
        self.assertTrue(line.startswith(prefix), '%s\nexpected: %s' % ('\n'.join(v.lines()), prefix))
        for w in words:
            self.assertIn(w, line)

    def test_the_waypoint_starts_where_the_recalled_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(MINISTRY)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'caius_recalled', 'from': RECALLED})
        self.assertEqual(e['header']['saves'], ['ministry_key'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (MINISTRY + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[MINISTRY]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), MINISTRY_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_caius_recalled.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_caius_recalled.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        texts = [t for _, t in steps]
        # nothing is fought anywhere in the run (the Temple's Ordinators and the Hall's people are never harmed) but by
        # the walked door legs' own guard on the way (seg_walked_door_leg: one who attacks first on its way)
        walked = {no for no, t in script_lines(ROOT / 'tests' / 'macros' / (MINISTRY + '.awdbg'))
                  if t.startswith(('call quests/main/seg_walked_door_leg ', 'call quests/main/seg_logged_walk_leg ',
                                   'call quests/main/seg_waypoint '))}
        self.assertEqual(len(walked), 13)   # nine door legs, and since v0.0.79 the four roads across Balmora
        self.assertFalse([t for no, t in steps if no not in walked
                          and t.startswith(('dbg fight', 'dbg npcattack', 'if hostile'))])
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): out of Caius's house and across Balmora to the strider,
        # walked (portroad), the ride to Vivec by his menu (strider), then over the canal walkways to the Hall's door in
        # the canton and through the Hall to her door, walked (wisdomroad); up to v0.0.74 the teleport fallback from
        # Balmora to the Hall's door (its need: a silt strider ride)
        self.assertFalse([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x)])
        legs = [re.match(r'^echo ladder (templeroad|guildroad|alchemistroad|portroad|wisdomroad|ascent): leg (\d) of '
                         r'(\d)', t) for t in texts]
        self.assertEqual([(m.group(1), int(m.group(2)), int(m.group(3))) for m in legs if m],
                         [(r, k, 2) for r in ('templeroad', 'guildroad', 'alchemistroad', 'portroad') for k in (1, 2)] +
                         [('wisdomroad', 1, 2), ('wisdomroad', 2, 2), ('ascent', 1, 1)])
        # every scroll and potion the Ministry needs bought in Balmora on the way: the third Open scroll from Ilen
        # Faveran, the Invisibility from Nalcarya of White Haven's shelf and chest (since v0.0.75)
        buys = [x for x in texts if x.startswith('dbg barter buy ')]
        self.assertEqual(buys, ['dbg barter buy sc_ondusisunhinging 1', 'dbg barter buy sc_ondusisunhinging 2',
                                'dbg barter buy sc_divineintervention 1', 'dbg barter buy p_invisibility_e 1',
                                'dbg barter buy p_invisibility_s 1'])
        # the scrolls bought on Galbedir's page in the Balmora Guild of Mages before the strider, never given; the Open
        # scroll cast by the player's own attack key with the magic readied, never dbg cast now
        self.assertFalse([x for x in texts if '->additem' in x or x.startswith('dbg cast ')])
        buy = texts.index('dbg barter buy sc_ondusisunhinging 2')
        self.assertLess(texts.index('dbg interact ref 67621 walk path'), buy)
        self.assertLess(buy, texts.index('dbg travel ride vivec'))
        self.assertLess(texts.index('dbg ready magic'), texts.index('+attack'))
        self.assertLess(texts.index('+attack'), texts.index('-attack'))
        ride = texts.index('dbg travel ride vivec')
        self.assertLess(texts.index('dbg interact ref 270749 walk path'), ride)
        self.assertLess(ride, texts.index('dbg interact ref %d walk path' % HALL_DOOR))
        self.assertLess(texts.index('dbg interact ref %d walk path' % HALL_DOOR), road_step(texts, 'goto', MILO_DOOR))
        spec = {s['id']: s for s in ql.QUESTS[MINISTRY]['stages']}
        for stage in ('portroad', 'wisdomroad', 'ascent'):
            self.assertEqual((spec[stage].get('needs'), spec[stage]['walk_from']), (None, 1), stage)
        # the ascent: a potion drunk by the inventory's Use and the player's own flight to Alvela Saram
        drink = texts.index('dbg inventory use p_levitation_q')
        self.assertEqual(texts[drink + 1], 'waitfor line \"inventory: use: done: 1 p_levitation_q \" timeout 10')
        self.assertLess(drink, texts.index('dbg goto ref 295994 fly'))
        asked = answers_asked(texts)
        # Galbedir's window closed after the purchase, then the strider's Travel row, then Alvela Saram's topics
        self.assertEqual(asked, ['goodbye'] * 3 + ['service:travel', 'link:visit_anyone', 'choice:1', 'goodbye'])
        # the walked legs: her door, back through it, and out of the Hall by its south door
        legs = [re.match(r'^echo ladder (quarters|hallout): leg (\d) of (\d)', t) for t in texts]
        self.assertEqual([(m.group(1), int(m.group(2)), int(m.group(3))) for m in legs if m],
                         [('quarters', 1, 1), ('hallout', 1, 2), ('hallout', 2, 2)])
        for ref in list(MILO_DOORS) + [CANTON_DOOR]:
            road_step(texts, 'interact', ref)
        self.assertIn('dbg interact ref %d walk path' % CANTON_DOOR, texts)
        # her door: walked to, the witness test asked until it names no one, one Open scroll cast, then used; the
        # bounty read before the test and after the cast; the key is never looked for
        walk, use = road_step(texts, 'goto', MILO_DOOR), road_step(texts, 'interact', MILO_DOOR)
        watch, cast = texts.index('aw_placed crime watch "ordinator wander"'), texts.index('+attack')
        self.assertTrue(walk < watch < cast < use)
        self.assertEqual(texts[watch - 2:watch], ['until line ", 0 would see it" tries 40', 'sleep 3'])
        # the witness test is the loop's last step: it prints its line in its own command step, and the loop's end
        # reads the step before it only (aw_exec.c LINE CONDITIONS; this model's end reads two steps back, so the
        # order is held here). On the v0.0.75-dev2 image a wait for the line stood between them, and the loop never
        # ended though the test named no one from its fifth try on.
        self.assertEqual(texts[watch + 1], 'end')
        # one wait after the cast (quests/main/seg_open_scroll): dbg cast now prints the notice and the use line in
        # its own step, so a second line condition after the first would never see them
        self.assertEqual(texts[cast + 1], 'waitfor line "text: Your spell has unlocked its target.)" timeout 30')
        self.assertIsNone(re.match(r'(?:waitfor|assert) line ', texts[cast + 2]), texts[cast + 2])
        self.assertEqual([t for t in texts[walk:use] if t.startswith('dbg magic select ')],
                         ['dbg magic select sc_ondusisunhinging'])
        bounty = [i for i, t in enumerate(texts) if t == 'assert bounty = 0']
        self.assertTrue(len(bounty) == 2 and bounty[0] < watch and cast < bounty[1] < use, bounty)
        self.assertFalse([t for t in texts if 'key_private quarters' in t or '482632' in t])
        # the note: read where it lies, then the reader's own Take, before its index is waited for; the potion drunk
        # before the flight up to the Ministry
        self.assertLess(texts.index('dbg interact ref %d walk path' % AMAYA_NOTE_REF), texts.index('dbg reader take'))
        self.assertLess(texts.index('dbg reader take'), texts.index('waitfor journal A2_4_MiloGone = 10 timeout 10'))
        self.assertLess(texts.index('dbg inventory use p_levitation_q'),
                        texts.index('dbg goto ref %d fly' % ALVELA_REF))
        # INTERACT-WALK-BLOCKED-BY-WANDERER-75: the Hall's ground-floor corridor, which Delmene Helas holds for good (in
        # the original too), is never walked. The way to her door: up the west ramp to the Canon Offices' door 482715,
        # else the east one 482714, across the offices to their door beside her quarters (217045) in a loop that ends
        # by the Hall's map, and her door walked to; only when no side door is used, out by the south door, in by the
        # north canton door 117172, and her door walked to from the north end
        out = [i for i, t in enumerate(texts) if t == 'dbg interact ref %d walk path' % CANTON_DOOR]
        self.assertEqual(len(out), 2)   # the way in when no side door is used, and the way out
        west, east = (texts.index('dbg interact ref %d walk path' % r) for r in (482715, 482714))
        inner = texts.index('dbg interact ref 217045 walk path')
        walk = texts.index('dbg goto ref %d walk path' % MILO_DOOR)
        self.assertTrue(west < east < inner < out[0] < texts.index('dbg interact ref 117172 walk path') < walk)
        self.assertEqual(texts[west + 1:west + 5], ['waitfor line "interact: done" timeout 600', 'sleep 1',
                                                    'waitfor loaded timeout 300', 'if map vpi008'])
        self.assertEqual(texts[inner - 1], 'until map vpi008 tries 3')
        self.assertEqual(texts[walk - 1], 'until line "goto: done: reached" tries 4')
        self.assertEqual(sum(1 for t in texts if t == 'dbg goto ref %d walk path' % MILO_DOOR), 1)
        # the corridor try and its trace are gone: no trace on the way to her door. The one trace left is the 30 s
        # readout of Delmene Helas at her place (quests/main/seg_wisdom_delmene_readout, AMBIENT-WANDER-NEAR-START-NEVER-
        # WALKS-75: a readout, not a gate), after her quarters and right before the walk out by the Canon Offices (482713)
        traces = [i for i, t in enumerate(texts) if t.startswith('chim actors ambient trace')]
        readout = texts.index('chim actors ambient trace 482631 300')
        self.assertEqual(traces, [readout, texts.index('chim actors ambient trace off', readout)])
        self.assertTrue(walk < readout < texts.index('dbg interact ref 482713 walk path', readout), (walk, readout))
        # the way out into the canton: into the Canon Offices by the gallery's door beside her quarters (482713), back
        # into the Hall by their west door (217047), else their east door (217046), each to a side gallery whose ramp
        # joins the ground floor south of her, and down to the south door in a loop that ends by the canton's map; when
        # neither is used, back by the door beside her quarters (217045) and out by the north door in a loop that ends
        # by the canton's map, and the walk round the Hall to the south canton door
        i = texts.index('dbg interact ref 482713 walk path')
        self.assertEqual(texts[i + 1:i + 5], ['waitfor line "interact: done" timeout 600', 'sleep 1',
                                              'waitfor loaded timeout 300', 'if map vpi003'])
        west, east, back = (texts.index('dbg interact ref %d walk path' % r, i) for r in (217047, 217046, 217045))
        self.assertTrue(walk < i < west < east < back < out[1])
        self.assertEqual(texts[back - 1], 'until map vpi008 tries 3')
        self.assertEqual(texts[out[1] - 1], 'until map %s tries 3' % CANTON_MAP)
        j = texts.index('until map %s tries 3' % CANTON_MAP, out[1] + 1)
        self.assertEqual(texts[j + 1], 'dbg interact ref 482647 walk path')
        self.assertEqual(texts[texts.index('until line "goto: done: reached" tries 4', j) + 1],
                         'dbg goto ref %d walk path' % HALL_DOOR)
        self.assertIn('waitfor map %s timeout 300' % CANTON_MAP, texts[j:])

    def test_the_potion_is_drunk_out_from_under_the_canton_entrance(self):
        """GOTO-FLY-NO-ROUTE-MINISTRY-ASCENT-75: on the v0.0.75-dev11 image the flight up to Alvela Saram started where
        the Hall's south door leaves the player (global 33914 -103132 643), under the Temple canton's entrance over the
        door (ex_vivec_ent_t_01, reference 137154, about 12 map units over his head), and found no route. Rung 28's
        ascent and the Levitate macro of the same flight walk first, straight and by the walk key, to the open walkway
        144 units south, the spot traced offline on that image's world (every point within 112 units of it opens the
        planner's up-and-across ways to her; the walk to it from the door's arrival clear); the potion is drunk and
        the flight starts there, and the macro's place row names that spot (the HUD's global, its local, facing)."""
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        spot = 'dbg goto point 33914 -103276 643 walk'
        for name in ('quests/main/seg_ministry_ascent', 'mechanics/spell-effects/levitate_ministry_ascent'):
            texts = [t for _, t in script_lines(ROOT / 'tests' / 'macros' / (name + '.awdbg'))]
            self.assertIn(spot, texts, name)
            walk = texts.index(spot)
            self.assertEqual(texts[walk - 1:walk + 3], ['until line "goto: done: reached" tries 3', spot,
                                                      'waitfor line "goto: done" timeout 60', 'end'], name)
            drink = next(i for i, t in enumerate(texts) if t.startswith('call quests/main/seg_levitate_to '))
            self.assertLess(walk, drink, name)
            self.assertFalse([t for t in texts[walk:drink] if re.search(r'\b(tp|auto|fly|noclip)\b', t)], name)
            self.assertEqual(texts[drink], 'call quests/main/seg_levitate_to p_levitation_q 295994 %s' % (
                'alvela' if 'seg_' in name else 'ministry'))
            # the potions: two carried before the walk-out, one drunk (the other kept for rung 29's way down)
            self.assertLess(texts.index('assert item p_levitation_q >= 2'), walk, name)
            rows = [p for p in ml.Library(ROOT).get(name)['header']['place'] if p.get('global') == [33914.0, -103276.0,
                                                                                                   643.3]]
            self.assertEqual(len(rows), 1, name)
            self.assertEqual({k: rows[0].get(k) for k in ('map', 'type', 'game', 'cell', 'local', 'facing', 'tilt')},
                             {'map': 'vivec_city', 'type': 'exterior', 'game': 'base', 'cell': '4,-13',
                              'local': [286.5, -2779.0, 160.8], 'facing': 180, 'tilt': 0}, name)
            # the HUD's local is the global over 4 less the frame's centre (vivec_city: frame 4,-12, centre 32768
            # -92160), its height the global's over 4
            self.assertEqual([round(g / 4 - c / 4, 1) for g, c in zip(rows[0]['global'], (32768, -92160, 0))],
                             rows[0]['local'], name)
            # out from under the entrance: at least 128 units (the HUD's global) south of the door's arrival (global
            # 33872.9 -103138.5)
            self.assertLessEqual(rows[0]['global'][1], -103138.5 - 128)

    def test_the_rung_passes_with_the_hall_and_the_ministry_declared(self):
        # since v0.0.75 every leg is played (the strider ridden, the ascent flown): the scroll's gift and its cast
        # alone hold the rung
        v, line = judge(self.run_ministry())
        self.assertEqual(line, MINISTRY_PASS, '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('note', 'potions'):
            for rung in (1, 2, 6):
                self.assertIn((stage, rung), rungs)
        for rung in (7, 8):
            self.assertIn(('note', rung), rungs)
        for rung in range(1, 9):
            self.assertIn(('alvela', rung), rungs)
        self.assertIn(('keykept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:visit anyone: topic "visit anyone", INFO entry 143728122798129799',
            'choice:1: topic "visit anyone", INFO entry 26889233861670824623'])

    def test_the_witness_test_waits_until_no_one_would_see_the_trespass(self):
        lines = self.run_ministry(watchers=3)
        v, line = judge(lines)
        self.assertEqual(line, MINISTRY_PASS, '\n'.join(v.lines()))
        self.assertEqual(sum(1 for t in lines if t.startswith('Watch (no theft): ')), 4)

    def test_a_witness_test_that_never_clears_fails_the_cast_stage(self):
        self.assertFailsOutside(self.run_ministry(watchers=99), 'quartersopen', 'step failed: ',
                                'until line ", 0 would see it" tries 40')

    def test_a_trespass_seen_after_the_test_fails_the_cast_stage(self):
        self.assertFailsOutside(self.run_ministry(trespass=True), 'quartersopen', 'step failed: ',
                                'assert bounty = 0')

    def test_a_scroll_that_opened_no_lock_fails_her_door(self):
        self.assertFailsOutside(self.run_ministry(milo_shut=True), 'quartersopen', 'step failed: ',
                                'unlocked its target.)')

    def test_the_note_not_taken_by_the_reader_fails_rung_6(self):
        lines = self.run_ministry(change={('dbg reader take', 1): {'out': [
            'reader: take: FAILED: "Note to Amaya" (bk_notetoamaya, reference 470785) was not taken']}})
        self.assertFails(lines, 6, 'note', 'was not taken')

    def test_the_note_used_as_an_item_fails_rung_6(self):
        # a use that took the note at once (no reader) is not how the master's script answers it
        taken = ['interact: start: book bk_notetoamaya, reference 470785, base; by walk over the path grid',
                 'interact: done: item taken: bk_notetoamaya (bk_notetoamaya carried 1, was 0); at map vpi012, '
                 'Interior, cell "Vivec, Milo\'s Quarters", local -14 258 -29, facing E; full gameplay; route straight']
        lines = self.run_ministry(change={('dbg interact ref %d walk path' % AMAYA_NOTE_REF, 1): {
            'out': taken, 'game': {'screen': 'game'}}})
        self.assertFails(lines, 6, 'note', 'waitfor line "interact: done: book opened"')

    def test_her_door_the_walk_does_not_reach_fails_the_road(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_ministry(flown=(482765,)), 2, 'quarters',
                         'interact: done: failed: not reached: reference 482765')

    def test_the_canton_spelled_otherwise_fails_its_leg(self):
        # the south door used from a side gallery, the player out of the Hall (so not the other way), the loop over it
        # ended by the canton's map
        self.assertFails(self.run_ministry(canton='vivec'), 2, 'hallout',
                         'until map %s tries 3: not true after 3 tries: map vivec' % CANTON_MAP)

    @staticmethod
    def doors_used(lines, refs):
        """The references of REFS whose use the run's interact done lines say, in order."""
        used = [int(m.group(1)) for m in (re.match(r'^interact: done: door used: .*\(reference (\d+)\)', t)
                                          for t in lines) if m]
        return [r for r in used if r in refs]

    WAY = (HALL_DOOR, CANTON_DOOR, 117172, 482647, MILO_DOOR, 470787) + tuple(OFFICE_DOORS)

    def assertNoTeleport(self, lines):
        self.assertFalse([t for t in lines if re.match(r'^(goto|interact): done: .*; teleport-assisted', t)
                          and 'reference %d' % ALVELA_REF not in t])

    def test_a_held_corridor_is_gone_round_through_the_canon_offices_both_ways(self):
        # INTERACT-WALK-BLOCKED-BY-WANDERER-75: on the v0.0.75-dev3 and dev8 images Delmene Helas (reference 482631)
        # stood in the Hall of Wisdom's corridor between its points 3 and 4 (map vpi008, Interior, local 1324 747 3184,
        # facing N 357, P:0; local 1297 782 3184, facing S 162) and the walks to Mehra Milo's door and back to the south
        # door ended blocked; she does not leave her spot in the original either, where a player goes round her through
        # the Canon Offices (map vpi003): up the west ramp, in by the side gallery's door 482715, out by their door
        # beside her quarters 217045; back in by 482713, out by their west door 217047 to the west side gallery, and
        # down its ramp to the south door. The corridor is never walked, so no walk ends blocked.
        lines = self.run_ministry(held=True)
        v, line = judge(lines)
        self.assertEqual(line, MINISTRY_PASS, '\n'.join(v.lines()))
        self.assertFalse([t for t in lines if t.startswith(('goto: done: failed:', 'interact: done: failed:'))])
        self.assertEqual(self.doors_used(lines, self.WAY),
                         [HALL_DOOR, 482715, 217045, MILO_DOOR, 470787, 482713, 217047, CANTON_DOOR])
        # the second legs of wisdomroad and hallout: her door reached, the south door used into the canton
        self.assertEqual([lg['outcome'] for lg in v.legs if lg['leg'] == 2 and 'Hall of Wisdom' in lg['what']],
                         ['reached', 'door used'])
        self.assertNoTeleport(lines)

    def test_the_canon_offices_west_way_held_takes_the_east_one(self):
        # someone holding the west ramp's door into the Canon Offices and their west door back: the east ones instead
        # (482714 in, 217046 out to the east side gallery, its ramp down to the south door)
        lines = self.run_ministry(held=True, office_held=(482715, 217047))
        v, line = judge(lines)
        self.assertEqual(line, MINISTRY_PASS, '\n'.join(v.lines()))
        blocked = [t for t in lines if t.startswith('interact: done: failed: blocked')]
        self.assertEqual(len(blocked), 2)
        self.assertEqual(self.doors_used(lines, self.WAY),
                         [HALL_DOOR, 482714, 217045, MILO_DOOR, 470787, 482713, 217046, CANTON_DOOR])
        self.assertIn(echo_printed('ladder hallout: the west door not used (the done line names why): the east door, '
                                   'reference 217046, to the east side gallery'), lines)
        self.assertNoTeleport(lines)

    def test_the_canon_offices_shut_goes_round_the_hall_outside_both_ways(self):
        # no side door into the Canon Offices used, and neither of their side doors back: the Hall's other way, round it
        # outside, in by its north canton door 117172; out of the offices by the door beside her quarters (217045),
        # the north door 482647 and the walk round to the south canton door. The held corridor is never walked.
        lines = self.run_ministry(held=True, office_held=(482715, 482714, 217047, 217046))
        v, line = judge(lines)
        self.assertEqual(line, MINISTRY_PASS, '\n'.join(v.lines()))
        blocked = [t for t in lines if t.startswith('interact: done: failed: blocked')]
        self.assertEqual(len(blocked), 4)
        self.assertFalse([t for t in blocked if 'delmene helas' in t])
        self.assertEqual(self.doors_used(lines, self.WAY),
                         [HALL_DOOR, CANTON_DOOR, 117172, MILO_DOOR, 470787, 482713, 217045, 482647])
        self.assertIn(echo_printed('ladder wisdomroad: neither side door used: out by the south door, round the Hall over '
                                   'the canton\'s walkway, in by its north door'), lines)
        self.assertNoTeleport(lines)

    def test_the_canon_offices_inner_door_held_fails_the_road_by_name(self):
        # the door beside her quarters held inside the Canon Offices on all three tries: the leg fails there, by the
        # loop's end and the done line naming who stands in the way; never a teleport, never the corridor
        lines = self.run_ministry(held=True, office_held=(217045,))
        self.assertFails(lines, 2, 'wisdomroad', 'until map vpi008 tries 3: not true after 3 tries',
                         'in the way: adrusu rothrano (reference 217032)')
        self.assertEqual(sum(1 for t in lines if t.startswith('interact: done: failed: blocked')), 3)
        self.assertNoTeleport(lines)

    def test_the_visit_without_its_key_fails_rung_6(self):
        talks = MINISTRY_TALKS[:1] + (('visit anyone', 26889233861670824623,
                                       a2_4('A2_4_MiloGone', 15, 'Alvela Saram spoke of the Ministry.')),) + \
            MINISTRY_TALKS[2:]
        self.assertFails(self.run_ministry(talks=talks), 6, 'alvela', 'assert item key_ministry_ext = 1')

    def test_the_lost_prophecies_not_at_15_after_the_load_fail_rung_9(self):
        lines = self.run_ministry(change={('dbg quest A2_4_MiloGone', 1): {'out': [
            'Mehra Milo and the Lost Prophecies (A2_4_MiloGone): stage 10 now, active; 14 stages']}})
        self.assertFails(lines, 9, 'keykept', 'waitfor line "stage 15 now, active"')

    # QUEST-VERDICT-POTIONS-ASSUME-EMPTY-75: the potions judged by the counts the run reads, the drink by what the takes
    # left, and a flight with no route stopped at once by its own line

    def test_the_count_is_read_before_the_first_take_and_after_the_second(self):
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (MINISTRY + '.awdbg'))]
        reads = [i for i, t in enumerate(texts) if t == 'player->getitemcount p_levitation_q']
        self.assertEqual(len(reads), 2)
        first, second = texts.index('dbg interact ref 470814 walk path'), texts.index('dbg interact ref 470815 walk path')
        self.assertTrue(reads[0] < first < second < reads[1] < texts.index('waitfor item p_levitation_q >= 2 timeout 10'))
        self.assertEqual(texts[reads[0] - 1], 'assert map vpi012')
        self.assertEqual(ql.QUESTS[MINISTRY]['stages'][[s['id'] for s in ql.QUESTS[MINISTRY]['stages']].index(
            'potions')]['counted'], (470814, 470815))

    def test_the_flight_waits_for_the_planners_answer_and_asserts_a_route(self):
        # seg_fly_to: the wait ends on " routes ", which the route line ("K routes tried") and the no-route failure
        # ("none of the N flight routes from here") both say; the assert after it reads which. Up to v0.0.75-dev11 the
        # wait was for the route line alone, 30 s after a failure that had already ended the flight.
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (MINISTRY + '.awdbg'))]
        fly = texts.index('dbg goto ref %d fly' % ALVELA_REF)
        self.assertEqual(texts[fly + 1:fly + 4], ['waitfor line " routes " timeout 30',
                                                  'assert line "goto: fly: route "',
                                                  'dbg screenshot fly-alvela-rising'])
        self.assertFalse([t for t in texts if t == 'waitfor line "goto: fly: route " timeout 30'])
        for line in DEV11_NO_ROUTE[2:]:
            self.assertIn(' routes ', line)
        self.assertNotIn(' routes ', DEV11_NO_ROUTE[1])   # the planner starting: not its answer

    def test_an_empty_save_reads_none_before_and_two_after(self):
        v, line = judge(self.run_ministry())
        self.assertEqual(line, MINISTRY_PASS, '\n'.join(v.lines()))
        self.assertIn('p_levitation_q read 0 before the takes and 2 after: reference 470814 0 -> 1, reference 470815 '
                      '1 -> 2', self.detail(v, 'potions', 6))
        self.assertIn('p_levitation_q drunk, carried 2 -> 1 (the takes left 2)', self.detail(v, 'ascent', 2))

    def test_a_save_carrying_three_potions_fails_the_start(self):
        # the v0.0.75-dev11 run's save (written by a run that took Tel Fyr's three flights by the teleport fallback, so
        # Caius's three were never drunk): the start reads the exact count the played route leaves
        lines = self.run_ministry(saved=self.carrying(3))
        self.assertFails(lines, 0, 'start', 'step failed: assert item p_levitation_q = 0')
        self.assertFalse([t for t in lines if 'dbg interact ref 470814 ' in t])

    def test_three_carried_at_the_takes_pass_by_the_counts_read(self):
        # the v0.0.75-dev11 run's potions: three carried before the takes, five after; the old verdict looked for
        # "count 1, now 2" and failed the stage
        v, line = judge(self.run_ministry(change=self.potions_at(3)))
        self.assertEqual(line, MINISTRY_PASS, '\n'.join(v.lines()))
        self.assertIn('p_levitation_q read 3 before the takes and 5 after: reference 470814 3 -> 4, reference 470815 '
                      '4 -> 5', self.detail(v, 'potions', 6))
        self.assertIn('p_levitation_q drunk, carried 5 -> 4 (the takes left 5)', self.detail(v, 'ascent', 2))

    def test_a_second_take_that_added_nothing_fails_rung_6(self):
        # one potion carried and one taken: the count reaches 2 and the old verdict's "now 2" was there (the first
        # take's), so it passed; the second take's own Event line is missing and its done line counts no more
        lines = self.run_ministry(change=self.potions_at(1, {('dbg interact ref 470815 walk path', 1): {'out': [
            'interact: start: item p_levitation_q, reference 470815, base, map vpi012 (Interior) at -28 262 -29; by '
            'walk over the path grid',
            'interact: done: item taken: p_levitation_q (p_levitation_q carried 2, was 2); at map vpi012, Interior, '
            'cell "Vivec, Milo\'s Quarters", local -28 262 -29; full gameplay; route straight']}}))
        self.assertTrue(any(re.match(r'^Event: Item added \(id: p_levitation_q, count 1, now 2\)', t) for t in lines))
        self.assertFails(lines, 6, 'potions', 'reference 470815: no Event line "Item added (id: p_levitation_q, count '
                                              '1, now 2)" for its take')

    def test_one_of_two_taken_fails_the_potions_stage_by_the_reference_left(self):
        lines = self.run_ministry(change=self.potions_at(3, {('dbg interact ref 470815 walk path', 1): {'out': [
            'interact: start: item p_levitation_q, reference 470815, base, map vpi012 (Interior) at -28 262 -29; by '
            'walk over the path grid',
            'interact: done: failed: not reached: reference 470815 is past where the walk stopped; at map vpi012; '
            'waypoint-assisted; route none']}}))
        self.assertFails(lines, 2, 'potions', 'waitfor line "interact: done: item taken" timeout 1',
                         'failed: not reached: reference 470815')

    def test_a_count_after_that_does_not_add_up_fails_rung_6(self):
        lines = self.run_ministry(change=self.potions_at(3, {('player->getitemcount p_levitation_q', 2): {
            'out': ['getitemcount p_levitation_q -> 4']}}))
        self.assertFails(lines, 6, 'potions', 'p_levitation_q read 3 before the takes and 4 after them, not 2 more '
                                              '(the references 470814 and 470815)')

    def test_no_count_read_before_the_takes_fails_rung_6(self):
        # the macro asks for the count: a run whose answer is missing is never judged by an assumed start
        lines = self.run_ministry(change=self.potions_at(3, {('player->getitemcount p_levitation_q', 1): {
            'out': []}}))
        self.assertFails(lines, 6, 'potions', 'no count of p_levitation_q read before the takes')

    def test_a_drink_that_does_not_drop_by_one_fails_the_ascent(self):
        lines = self.run_ministry(change=self.potions_at(3, {('dbg inventory use p_levitation_q', 1): {'out': [
            'Event: Item removed (id: p_levitation_q, count 1, now 4)',
            'inventory: use: done: 1 p_levitation_q ("p levitation q") with the inventory window\'s own keys (row 2 of '
            '9, All; E), carried 5 -> 5; the window said "Drank p levitation q"; the inventory window closed']}}))
        self.assertFails(lines, 2, 'ascent', 'the drink of p_levitation_q: carried 5 -> 5, not one fewer')

    def test_a_flight_with_no_route_fails_the_ascent_at_once_by_its_line(self):
        # the v0.0.75-dev11 flight (its own three lines): the potions pass by their counts (3 -> 5), the drink 5 -> 4,
        # and the ascent names the route assert and the planner's failure line, not a wait run out 30 s later
        lines = self.run_ministry(change=self.potions_at(3, {('dbg goto ref %d fly' % ALVELA_REF, 1): {
            'out': DEV11_NO_ROUTE}}))
        v = self.assertFails(lines, 2, 'ascent', 'leg 1 of 1: step failed: ', 'assert line "goto: fly: route "',
                             'goto: done: failed: no route: alvela saram none of the 49 flight routes from here')
        self.assertFalse([t for t in lines if 'waitfor line "goto: fly: route "' in t])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertTrue({('potions', 1), ('potions', 2), ('potions', 6)} <= rungs, v.report)

    def test_the_dev11_log_fails_at_the_flight_not_at_the_potions(self):
        # the v0.0.75-dev11 log itself: its potions stage passes by the takes' own counts (that macro read no count),
        # its ascent fails at the step that really stopped it; the old potions spec failed the stage first
        run = ql.read_run(DEV11_MINISTRY, MINISTRY)
        spec = {s['id']: s for s in ql.QUESTS[MINISTRY]['stages']}
        stages = {st.id: st for st in run['stages']}
        self.assertEqual(run['failure'][0], 'ascent')
        old = ql.Verdict(ql.QUESTS[MINISTRY], run)
        old.stage_take(dict({k: v for k, v in spec['potions'].items() if k != 'counted'}, effects=(
            (r'^Event: Item added \(id: p_levitation_q, count 1, now 2\)', 'both potions carried'),)),
            stages['potions'], None)
        self.assertEqual(old.fail, (6, 'potions', 'no Event line for both potions carried'))
        v = ql.Verdict(ql.QUESTS[MINISTRY], run)
        v.stage_take(spec['potions'], stages['potions'], None)
        self.assertIsNone(v.fail, v.report)
        self.assertIn('p_levitation_q 3 before the takes by the first take\'s own line (no count read in the stage) '
                      'and 5 after: reference 470814 3 -> 4, reference 470815 4 -> 5', self.detail(v, 'potions', 6))
        v.stage_road(spec['ascent'], stages['ascent'], run['failure'][1])
        rung, stage, why = v.fail
        self.assertEqual((rung, stage), (2, 'ascent'))
        self.assertIn('leg 1 of 1: step failed: ', why)
        self.assertIn('waitfor line "goto: fly: route " timeout 30', why)
        self.assertIn('the last done line: goto: done: failed: no route: alvela saram none of the 49 flight routes',
                      why)


class MiloFreedTests(unittest.TestCase):
    """Rung 29 as a waypoint entry (quests/main/from_ministry_key_to_milo_freed): from the save ministry_key, the
    scrolls and potions given (declared), the Ministry of Truth's upper back door walked to and used unseen, the Hall of
    Processing walked to the Prison Keep's door, its lock opened by a scroll and the door used unseen, the Prison Keep
    walked to Mehra Milo's cell door, its lock opened by the second scroll and the door used, her scroll given
    (A2_4_MiloGone 20), out by Divine Intervention to Ebonheart, kept over milo_freed."""

    SAVED = {'map': CANTON_MAP,
             'journal': dict(MinistryKeyTests.SAVED['journal'], A2_4_MiloGone=15),
             'items': dict(MinistryKeyTests.SAVED['items'], gold_001=saved_gold(FREED), bk_notetoamaya=1, p_levitation_q=1, key_ministry_ext=1,
                           sc_ondusisunhinging=2, sc_divineintervention=2, p_invisibility_e=1,
                           p_invisibility_s=1)}   # rung 28's purchases

    def run_freed(self, **kw):
        kw.setdefault('talks', FREED_TALKS)
        return FreedRun(quest=FREED, total=FREED_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails

    def assertFailsOutside(self, lines, stage, *words):
        v, line = judge(lines)
        prefix = 'QUEST RESULT FAIL (stage %s, outside the ladder): ' % stage
        self.assertTrue(line.startswith(prefix), '%s\nexpected: %s' % ('\n'.join(v.lines()), prefix))
        for w in words:
            self.assertIn(w, line)

    def test_the_waypoint_starts_where_the_key_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(FREED)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'ministry_key', 'from': MINISTRY})
        self.assertEqual(e['header']['saves'], ['milo_freed'])
        # no kit since v0.0.75: the scrolls and potions are bought in rung 28; the drinks are the consume shortcut
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (FREED + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[FREED]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), FREED_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ministry_key.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_ministry_key.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        texts = [t for _, t in steps]
        # nothing is fought anywhere in the run (the Ministry's guards and Mehra Milo are never harmed)
        self.assertFalse([t for t in texts if t.startswith(('dbg fight', 'dbg npcattack', 'if hostile'))])
        asked = answers_asked(texts)
        self.assertEqual(asked, ['link:divine_intervention_scrolls', 'choice:1', 'goodbye'])
        legs = [re.match(r'^echo ladder (backdoor|hall|keepdoor|keep|cells): leg (\d) of (\d)', t) for t in texts]
        self.assertEqual([(m.group(1), int(m.group(2)), int(m.group(3))) for m in legs if m],
                         [('backdoor', 1, 2), ('backdoor', 2, 2), ('hall', 1, 1), ('keepdoor', 1, 1), ('keep', 1, 1),
                          ('cells', 1, 1)])
        # each locked door: walked to, then one Open scroll selected and cast at it, then used
        for ref in (KEEP_DOOR, CELL_DOOR):
            walk, use = road_step(texts, 'goto', ref), road_step(texts, 'interact', ref)
            casts = [i for i, t in enumerate(texts) if t == '+attack' and walk < i < use]
            self.assertEqual(len(casts), 1, ref)
            chosen = [t for t in texts[walk:casts[0]] if t.startswith('dbg magic select ')]
            self.assertEqual(chosen, ['dbg magic select sc_ondusisunhinging'], ref)
        # a potion drunk behind the back door once it is used and behind the Prison Keep's door once it is used, before
        # the next walk: a door's use ends an Invisibility as the original's does (INVISIBILITY-NEVER-BROKEN-75,
        # aw_scene.c AW_SceneUse), so a potion drunk at the door no longer carries the player through it
        # the Exclusive (60 s) from Nalcarya of White Haven's shelf at the back door, the Standard (30 s) from her
        # chest at the Prison Keep, both bought in rung 28
        drinks = [i for i, t in enumerate(texts) if t.startswith('dbg inventory use p_invisibility_')]
        self.assertEqual([texts[i] for i in drinks], ['dbg inventory use p_invisibility_e',
                                                      'dbg inventory use p_invisibility_s'])
        self.assertFalse([x for x in texts if '->additem' in x])
        self.assertTrue(road_step(texts, 'interact', BACK_DOOR) < drinks[0] < road_step(texts, 'goto', KEEP_DOOR))
        hall_cast = [i for i, t in enumerate(texts) if t == '+attack'][0]
        self.assertTrue(drinks[0] < hall_cast < road_step(texts, 'interact', KEEP_DOOR) < drinks[1] <
                        road_step(texts, 'goto', CELL_DOOR))
        # the unseen doors are walked to and used, never by the teleport
        for ref in (BACK_DOOR, KEEP_DOOR):
            self.assertIn('dbg interact ref %d walk path' % ref, texts)
        # her, walked to in her cell over its path grid, never by the teleport (her one placement is in the Library of
        # Vivec; the interact seeks her where Caius's orders moved her: DBG-INTERACT-MOVED-ACTOR-HOME-PLACEMENT-75)
        self.assertIn('dbg interact ref %d walk path' % MEHRA_REF, texts)
        self.assertFalse([t for t in texts if re.match(r'^(dbg (goto|interact) ref %d (?!walk path$)|dbg tp )' % MEHRA_REF,
                                                       t)])
        # out by her rescue's scroll only after her journal, where it leads read first
        self.assertLess(texts.index('waitfor journal A2_4_MiloGone = 20 timeout 10'), texts.index('dbg mark spell'))
        self.assertLess(texts.index('dbg mark spell'), texts.index('dbg magic select sc_divineintervention'))

    def test_the_rung_passes_unseen_and_out_by_divine_intervention(self):
        v, line = judge(self.run_freed())
        self.assertEqual(line, held_by(FREED_HELD, 'the road 6 legs, 6 without a teleport; magic items cast: hallopen (sc_ondusisunhinging), keepopen '
                               '(sc_ondusisunhinging), divine (sc_divineintervention)'), '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('mehra', rung), rungs)
        for stage in ('backdoor', 'hall', 'keepdoor', 'keep', 'cells'):
            self.assertIn((stage, 2), rungs)
        self.assertIn(('freedkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:divine intervention scrolls: topic "Divine Intervention scrolls", INFO entry 1345913876324724030',
            'choice:1: topic "Divine Intervention scrolls", INFO entry 133612291843529903'])

    def test_a_scroll_that_opened_no_lock_fails_its_cast_stage(self):
        self.assertFailsOutside(self.run_freed(shut=(KEEP_DOOR,)), 'hallopen', 'step failed: ',
                                'unlocked its target.)')

    def test_her_cell_door_the_walk_does_not_reach_fails_the_road(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_freed(flown=(CELL_DOOR,)), 2, 'keep',
                         'goto: done: failed: not reached: reference %d' % CELL_DOOR)

    def test_a_guard_killed_on_the_way_fails_the_road(self):
        oid = FREED_DOORS[CELL_DOOR][0]
        walk = ['goto: start: door %s, reference %d, base; by walk over the path grid' % (oid, CELL_DOOR),
                'Event: Death (id: favas nilem, reference 383602)',
                'goto: done: reached: %s faced, 40 from the eye (use reach 48); at map vpi002, Interior, cell "Ministry '
                'of Truth, Prison Keep", local -536 -2140 -366, facing S; full gameplay; route grid, 3 of 3 points '
                'walked, 0 seams, 0 side steps, 0 times round' % oid]
        lines = self.run_freed(change={('dbg goto ref %d walk path' % CELL_DOOR, 1): {'out': walk}})
        self.assertFails(lines, 2, 'keep', 'killed on the road where they are spared: favas nilem (reference 383602)')

    def test_her_walk_that_does_not_find_her_in_the_cell_fails_her_stage(self):
        # the interact sought her where the script did not put her (or the save lost the move): it ends, no teleport
        out = ['interact: start: person mehra milo, reference %d, base game, map vpi011 (Interior) at -1 122 -24; by '
               'walk over the path grid' % MEHRA_REF,
               'interact: done: failed: not reached: mehra milo was moved by a script to room 2311, not the scene in play '
               '(vpi001); its placement is not used and nothing teleports; at map vpi001, Interior, cell "Ministry of '
               'Truth, Holding Cells", local -273 -151 42, facing NE 059 P:0; full gameplay; route none']
        lines = self.run_freed(change={('dbg interact ref %d walk path' % MEHRA_REF, 1): {'out': out}})
        self.assertFails(lines, 2, 'mehra', 'interact: done: failed: not reached: mehra milo was moved by a script')

    def test_her_answer_without_her_scroll_fails_rung_6(self):
        talks = FREED_TALKS[:1] + (('Divine Intervention scrolls', 133612291843529903,
                                    a2_4('A2_4_MiloGone', 20, 'Mehra Milo spoke of her plan.')),) + FREED_TALKS[2:]
        self.assertFails(self.run_freed(talks=talks), 6, 'mehra',
                         'no Event line for a Divine Intervention scroll given to her')

    def test_an_intervention_that_left_the_player_in_the_cells_fails_its_stage(self):
        lines = self.run_freed(change={('+attack', 3): {
            'out': ['Used Scroll of Divine Intervention (cast once): 1 effects, 0 left.'], 'game': {'map': 'vpi001'}}})
        self.assertFailsOutside(lines, 'divine', 'step failed: ', 'waitfor map vivec_city')

    def test_the_lost_prophecies_not_at_20_after_the_load_fail_rung_9(self):
        lines = self.run_freed(change={('dbg quest A2_4_MiloGone', 1): {'out': [
            'Mehra Milo and the Lost Prophecies (A2_4_MiloGone): stage 15 now, active; 14 stages']}})
        self.assertFails(lines, 9, 'freedkept', 'waitfor line "stage 20 now, active"')


class HolamayanTests(unittest.TestCase):
    """Rung 30 as a waypoint entry (quests/main/from_milo_freed_to_holamayan): from the save milo_freed, to Blatta
    Hateria on the East Docks (walked), her words with the player who wants to go fishing
    (A2_4_Milo_hola_go 1), her boat by her Travel service (the menu's own row, fare and arrival), Vevrana Aryon's
    greeting at the dock (A2_4_MiloGone 22), up to the head of the path (run, over the map border), the rests until the
    hour before dawn and the clock to dawn, the portal's door used while its shield stands open, kept over holamayan."""

    SAVED = {'map': CANTON_MAP,
             'journal': dict(MiloFreedTests.SAVED['journal'], A2_4_MiloGone=20),
             'items': dict(MiloFreedTests.SAVED['items'], gold_001=saved_gold(HOLAMAYAN), sc_ondusisunhinging=0, p_invisibility_e=0,
                           p_invisibility_s=0)}

    def run_hola(self, **kw):
        kw.setdefault('talks', HOLA_TALKS)
        return HolamayanRun(quest=HOLAMAYAN, total=HOLAMAYAN_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_where_the_freed_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(HOLAMAYAN)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'milo_freed', 'from': FREED})
        self.assertEqual(e['header']['saves'], ['holamayan'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (HOLAMAYAN + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[HOLAMAYAN]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), HOLAMAYAN_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_milo_freed.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_milo_freed.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        texts = [t for _, t in steps]
        asked = answers_asked(texts)
        self.assertEqual(asked, ['link:know_you', 'link:go_fishing', 'choice:1', 'service:travel', 'goodbye'])
        # the ride: her Travel row, the menu listed, its row ridden, the arrival's map; never a teleport to the island
        ride = [t for t in texts if t.startswith(('dbg autodialogue guided service:', 'dbg travel', 'waitfor map vf'))]
        self.assertEqual(ride, ['dbg autodialogue guided service:travel', 'dbg travel status', 'dbg travel ride 1',
                                'waitfor map vf2419 timeout 300'])
        self.assertFalse([t for t in texts if t.startswith(('dbg tp', 'dbg time ', 'dbg wait', 'coc ', 'coe '))])
        # the rests: an hour each by the rest window, until the hour before dawn; then the clock to dawn, before the
        # portal's door is used; a level-up the rests open is played, not stopped on
        self.assertIn('on levelup call quests/main/seg_levelup_due', texts)
        rest = texts.index('dbg rest 1')
        self.assertTrue(texts[rest - 6].startswith('until line ") 6 a.m.; " tries '))
        self.assertLess(rest, texts.index('waitfor clock 07:00 timeout 150'))
        self.assertLess(texts.index('waitfor clock 07:00 timeout 150'), road_step(texts, 'interact', PORTAL_REF))
        # Blatta Hateria and Vevrana Aryon walked to with the use key once the player stands in their scene
        for ref in (294907, VEVRANA_REF):
            self.assertIn('dbg interact ref %d walk path' % ref, texts)
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: no teleport left; the docks walked, the path run in three legs (the shore,
        # the slope over the map border, the plateau's edge), before the rests; the Levitation potion kept
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \d+ (auto|tp)', t)])
        self.assertIn('dbg goto ref 294907 walk path', texts)
        runs = [int(re.match(r'^dbg goto ref (\d+) run path$', t).group(1)) for t in texts
                if re.match(r'^dbg goto ref \d+ run path$', t)]
        self.assertEqual(runs, [SHORE_REF, SLOPE_REF, HEAD_REF])
        self.assertLess(texts.index('dbg goto ref %d run path' % HEAD_REF), rest)
        self.assertFalse([t for t in texts if 'p_levitation' in t])
        e = ml.Library(ROOT).get(HOLAMAYAN)
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')

    def test_the_rung_passes_by_boat_and_at_dawn(self):
        v, line = judge(self.run_hola())
        self.assertEqual(line, held_by([], 'the road 5 legs, 5 without a teleport; services '
                               'used: boat (Travel to Azura\'s Coast Region, %d gold); hours passed by rests: twilight '
                               '(7 rests to 6 a.m., the clock to 07:00)' % BOAT_FARE), '\n'.join(v.lines()))
        # the run's second leg crosses from the dock's map to the portal's by the engine's handoff
        self.assertTrue(any('map border: vf2419 to vf2420' in x for x in self.run_hola()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('blatta', rung), rungs)
            self.assertIn(('vevrana', rung), rungs)
        self.assertIn(('holakept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:know you: topic "know you", INFO entry 1729619450435728325',
            'link:go fishing: topic "go fishing", INFO entry 2403323401419630561',
            'choice:1: topic "go fishing", INFO entry 2819428756258831443'])
        js = v.as_json()
        self.assertEqual(js['rides'], [{'stage': 'boat', 'destination': 'Azura\'s Coast Region', 'paid': BOAT_FARE}])
        self.assertEqual(js['hours'], [{'stage': 'twilight', 'by': 'rest', 'count': 7, 'until': '6 a.m.',
                                        'clock': '07:00'}])

    def test_a_level_up_the_rests_open_is_played(self):
        v, line = judge(self.run_hola(due=3))
        self.assertIn('level-ups played: twilight (level 4)', line, '\n'.join(v.lines()))
        self.assertTrue(line.startswith(held_by([], '')), line)
        self.assertIn('event levelup in stage twilight: handler quests/main/seg_levelup_due.awdbg', v.lines())

    def test_a_slope_the_run_cannot_climb_fails_the_path(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a run never takes the teleport; where it stops four times, the path fails
        lines = self.run_hola(change={('dbg goto ref %d run path' % SLOPE_REF, i): {
            'out': goto(SLOPE_REF, 'failed: blocked')} for i in range(1, 5)})
        self.assertFails(lines, 2, 'path', 'goto: done: failed: blocked')

    def test_the_docks_walk_that_stops_fails_the_docks(self):
        lines = self.run_hola(change={('dbg goto ref 294907 walk path', i): {
            'out': goto(294907, 'failed: no route')} for i in range(1, 5)})
        self.assertFails(lines, 2, 'docks', 'goto: done: failed: no route')

    def test_her_travel_refused_fails_the_boat(self):
        refused = ['Autodialogue: guided, 1 step: service:travel',
                   'Autodialogue: conversation open (Blatta Hateria), generation 2',
                   'Autodialogue: done: FAILED step 1/1 service:travel: WRONG OUTCOME: refused by the speaker\'s '
                   'Service Refusal, INFO entry 12930289901453217560']
        lines = self.run_hola(change={('dbg autodialogue guided service:travel', 1): {'out': refused}})
        self.assertFailsOutside(lines, 'boat', 'step failed: waitfor line "Autodialogue: done: OK"',
                                'WRONG OUTCOME: refused by the speaker\'s Service Refusal')

    def test_a_ride_without_its_fare_fails_the_boat(self):
        free = [BOAT_RIDE.replace('%d gold paid' % BOAT_FARE, '0 gold paid')]
        lines = self.run_hola(change={('dbg travel ride 1', 1): {'out': free}})
        self.assertFailsOutside(lines, 'boat', 'the fare paid is not the row\'s price (%d gold)' % BOAT_FARE)

    # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a ride is played only with its fare paid from the player's gold
    TOWN_OPEN = 'travel: open: Silt Strider: Blatta Hateria, 1 destination, gold 300, row 1 selected'
    TOWN_ROW = 'travel: row 1: "Azura\'s Coast Region" (silt strider)'
    TOWN_RIDE = 'travel: ride: done: "Azura\'s Coast Region" (silt strider): the arrival loads'

    def test_the_fare_is_the_gold_that_left_the_purse(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the purse read before the ride and after the arrival (spec gold): the
        # fare the menu printed is the gold the player lost, never the row's price alone
        before = self.SAVED['items']['gold_001']
        v, line = judge(self.run_hola())
        detail = next(d for s, r, ok, d in v.report if s == 'boat')
        self.assertIn('the gold %d before the ride, %d after the arrival' % (before, before - BOAT_FARE), detail)
        gone = before - BOAT_FARE - 10
        v, line = judge(self.run_hola(change={('dbg travel ride 1', 1): {'game': {'items': {'gold_001': gone}}}}))
        self.assertIn('the gold read %d before the ride and %d after the arrival: %d less, not the %d gold paid' % (
            before, gone, BOAT_FARE + 10, BOAT_FARE), line)

    def test_a_row_priced_at_nothing_is_a_teleport(self):
        free_row = BOAT_ROW.replace('%d gold' % BOAT_FARE, '0 gold')
        status = ['travel: open: Travel: Blatta Hateria, 1 destination, gold 300, row 1 selected', free_row,
                  'travel: row 2: Cancel']
        free = BOAT_RIDE.replace('%d gold paid' % BOAT_FARE, '0 gold paid')
        # a free row takes nothing: the purse read after the arrival (spec gold) is the one before the ride
        lines = self.run_hola(change={('dbg travel status', 1): {'out': status}, ('dbg travel ride 1', 1): {
            'out': [free], 'game': {'items': {'gold_001': self.SAVED['items']['gold_001']}}}})
        self.assertIn(free_row, lines)
        v, line = judge(lines)
        self.assertEqual(line, held_by([bypass('boat', 'teleport', None, 'a ride with its fare')],
                                       'the road 5 legs, 5 without a teleport; hours passed by rests: twilight (7 rests '
                                       'to 6 a.m., the clock to 07:00)'), '\n'.join(v.lines()))
        self.assertEqual(v.as_json()['rides'], [])
        self.assertEqual(v.result(), 'INTERVENED')

    def test_the_town_table_ride_is_a_teleport(self):
        # BALMORA-STRIDER-TOWN-TABLE-ONLY-75: the old fixed list takes no fare and loads the town; until the speaker's own
        # rows are there, its ride is not a played ride
        lines = self.run_hola(change={('dbg travel status', 1): {'out': [self.TOWN_OPEN, self.TOWN_ROW,
                                                                         'travel: row 2: Cancel']},
                                      ('dbg travel ride 1', 1): {'out': [self.TOWN_RIDE]}})
        v, line = judge(lines)
        self.assertEqual(line, held_by([bypass('boat', 'teleport', None, 'blatta hateria\'s own travel rows')],
                                       'the road 5 legs, 5 without a teleport; hours passed by rests: twilight (7 rests '
                                       'to 6 a.m., the clock to 07:00)'), '\n'.join(v.lines()))
        self.assertEqual(v.result(), 'INTERVENED')
        # the town table's ride still has to be the stage's row, and to arrive
        other = self.TOWN_RIDE.replace('Azura\'s Coast Region', 'Seyda Neen')
        lines = self.run_hola(change={('dbg travel status', 1): {'out': [self.TOWN_OPEN, self.TOWN_ROW,
                                                                         'travel: row 2: Cancel']},
                                      ('dbg travel ride 1', 1): {'out': [other]}})
        self.assertFailsOutside(lines, 'boat', 'the ride was not the row "Azura\'s Coast Region"')

    def test_her_greeting_without_its_index_fails_rung_5(self):
        said = ['interact: start: person vevrana aryon, reference %d, base, Exterior cell 19,-5 at global 160324 '
                '-35966 99; by auto, over the path grid' % VEVRANA_REF,
                'interact: done: dialogue opened: vevrana aryon (Vevrana Aryon, disposition 50); at map vf2419, '
                'Exterior, cell 19,-5 (Azura\'s Coast Region), local 4676 4995 99, global 160324 -35966 99, facing N; '
                'full gameplay; route straight']
        lines = self.run_hola(change={('dbg interact ref %d walk path' % VEVRANA_REF, 1): {
            'out': said, 'game': {'journal': {'A2_4_MiloGone': 20}}}})
        self.assertFails(lines, 5, 'vevrana', 'no A2_4_MiloGone index 22 set by the greeting')

    def test_a_rest_the_window_refuses_fails_the_hours(self):
        # the head of the path where the window would offer only Wait (aw_wait.c debug_start): the script goes on,
        # the verdict does not
        refused = ['dbg rest: REFUSED: you may not rest here (the window offers only Wait here: dbg wait waits)']
        lines = self.run_hola(change={('dbg rest 1', 3): {'out': refused}})
        self.assertFailsOutside(lines, 'twilight', 'a rest refused: dbg rest: REFUSED: you may not rest here')

    def test_rests_that_never_reach_the_hour_fail_the_hours(self):
        stuck = ['dbg rest: after: health 80/80, magicka 40/40, fatigue 160/200; stopped after 0 of 1 hours; now 18 '
                 'Last Seed (Day 4) 3 a.m.; 1 frame, 0 of them asleep (GetPCSleep 1)',
                 'dbg rest: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)']
        lines = self.run_hola(change={('dbg rest 1', k): {'out': stuck} for k in range(1, 25)})
        self.assertFailsOutside(lines, 'twilight', 'step failed: end', 'tries 24: not true after 24 tries',
                                '24 rests, the last ending 18 Last Seed (Day 4) 3 a.m.')

    def test_a_clock_that_never_reaches_dawn_fails_the_hours(self):
        self.assertFailsOutside(self.run_hola(held=True), 'twilight', 'step failed: waitfor clock 07:00 timeout 150',
                                '7 rests, the last ending')

    def test_the_portal_the_walk_does_not_reach_fails_its_leg(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_hola(flown=(PORTAL_REF,)), 2, 'portal',
                         'interact: done: failed: not reached: reference %d' % PORTAL_REF)

    def test_the_lost_prophecies_not_at_22_after_the_load_fail_rung_9(self):
        lines = self.run_hola(change={('dbg quest A2_4_MiloGone', 1): {'out': [
            'Mehra Milo and the Lost Prophecies (A2_4_MiloGone): stage 20 now, active; 14 stages']}})
        self.assertFails(lines, 9, 'holakept', 'waitfor line "stage 22 now, active"')


class ProphecyTests(unittest.TestCase):
    """Rung 31 as a waypoint entry (quests/main/from_holamayan_to_prophecies): from the save holamayan inside the
    monastery, Gilvas Barelo walked to and asked about the lost prophecies, its Continue (A2_4_MiloGone 50, then the
    entry 49, and the three copies), kept over prophecies."""

    SAVED = {'map': 'ri2b39324e8f',
             'journal': dict(HolamayanTests.SAVED['journal'], A2_4_MiloGone=22, A2_4_Milo_hola_go=1),
             'items': dict(HolamayanTests.SAVED['items'], gold_001=saved_gold(PROPHECIES))}

    def run_prophecies(self, **kw):
        kw.setdefault('talks', PROPHECY_TALKS)
        return ProphecyRun(quest=PROPHECIES, total=PROPHECIES_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails

    def test_the_waypoint_starts_where_the_holamayan_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(PROPHECIES)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'holamayan', 'from': HOLAMAYAN})
        self.assertEqual(e['header']['saves'], ['prophecies'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (PROPHECIES + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[PROPHECIES]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), PROPHECIES_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_holamayan.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_holamayan.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # everything the holamayan save kept is kept again, with the stage moved to 50 and the copies carried, and the
        # purse rung 32's start takes (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_prophecies.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again - kept, {'assert journal A2_4_MiloGone = 50', 'assert item bk_thelostprophecy = 1',
                                        'assert item bk_thesevencurses = 1', "assert item bk_kagrenac'stools = 1",
                                        'assert item gold_001 >= 1219'})
        self.assertEqual(kept - again, {'assert journal A2_4_MiloGone = 22'})
        texts = [t for _, t in steps]
        asked = answers_asked(texts)
        self.assertEqual(asked, ['topic:lost_prophecies', 'choice:1', 'goodbye'])
        self.assertFalse([t for t in texts if t.startswith(('dbg tp', 'dbg fight', 'coc ', 'coe ', 'journal ',
                                                            'player->additem', 'dbg quest A2_4_MiloGone '))])

    def test_the_rung_passes_with_the_copies_given(self):
        v, line = judge(self.run_prophecies())
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 0 legs, 0 without a teleport',
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('gilvas', rung), rungs)
        self.assertIn(('prophkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:lost prophecies: topic "lost prophecies", INFO entry 2503712409524725855',
            'choice:1: topic "lost prophecies", INFO entry 1989213207236428662'])

    def test_his_answer_without_a_copy_fails_rung_6(self):
        talks = PROPHECY_TALKS[:1] + (('lost prophecies', 1989213207236428662,
                                       a2_4('A2_4_MiloGone', 50, 'Gilvas Barelo spoke.') + COPIES[:2]),) + \
            PROPHECY_TALKS[2:]
        # the segment's own count of the copy stops the run there: the script's step, on the answer's rung
        self.assertFails(self.run_prophecies(talks=talks), 6, 'gilvas',
                         "step failed: assert item bk_kagrenac'stools = 1 (assert failed: bk_kagrenac'stools: 0 carried)")

    def test_his_answer_without_the_stage_fails_rung_7(self):
        talks = PROPHECY_TALKS[:1] + (('lost prophecies', 1989213207236428662,
                                       a2_4('A2_4_MiloGone', 49, 'Gilvas Barelo gave me a document.') + COPIES),) + \
            PROPHECY_TALKS[2:]
        self.assertFails(self.run_prophecies(talks=talks), 7, 'gilvas',
                         'step failed: waitfor journal A2_4_MiloGone = 50 timeout 10')

    def test_the_stage_lowered_to_49_after_the_load_fails_rung_9(self):
        lines = self.run_prophecies(change={('dbg quest A2_4_MiloGone', 1): {'out': [
            'Mehra Milo and the Lost Prophecies (A2_4_MiloGone): stage 49 now, active; 14 stages']}})
        self.assertFails(lines, 9, 'prophkept', 'waitfor line "stage 50 now, active"')


class BackTests(unittest.TestCase):
    """Rung 32 as a waypoint entry (quests/main/from_prophecies_to_ebonheart_back): from the save prophecies, the
    waits in the monastery until dusk, out by its door, down to Vevrana Aryon (run, over the map border), her return to
    Vivec answered Yes, her boat to Ebonheart by her Travel service, kept over ebonheart_back."""

    SAVED = {'map': 'ri2b39324e8f',
             'journal': dict(ProphecyTests.SAVED['journal'], A2_4_MiloGone=50),
             'items': dict(ProphecyTests.SAVED['items'], gold_001=saved_gold(BACK), bk_thelostprophecy=1, bk_thesevencurses=1,
                           **{"bk_kagrenac'stools": 1})}

    def run_back(self, **kw):
        kw.setdefault('talks', BACK_TALKS)
        return BackRun(quest=BACK, total=BACK_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_where_the_prophecies_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(BACK)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'prophecies', 'from': PROPHECIES})
        self.assertEqual(e['header']['saves'], ['ebonheart_back'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (BACK + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[BACK]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), BACK_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_prophecies.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_prophecies.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ebonheart_back.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # each keep reads the purse its successor's start takes (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76)
        self.assertEqual(again ^ kept, {'assert map vivec_city', 'assert map ri2b39324e8f',
                                        'assert item gold_001 >= 1219', 'assert item gold_001 >= 1178'})
        texts = [t for _, t in steps]
        asked = answers_asked(texts)
        self.assertEqual(asked, ['link:return_to_vivec', 'choice:1', 'service:travel'])
        # the hours by the window's own Wait (the monastery forbids sleep), out only after the clock reached dusk; the
        # ride by the menu's own row; never a teleport to Ebonheart
        self.assertFalse([t for t in texts if t.startswith(('dbg rest', 'dbg tp', 'dbg time ', 'coc ', 'coe '))])
        self.assertLess(texts.index('waitfor clock 19:00 timeout 150'), road_step(texts, 'interact', EXIT_REF))
        self.assertIn('dbg interact ref %d walk path' % VEVRANA_REF, texts)
        ride = [t for t in texts if t.startswith(('dbg autodialogue guided service:', 'dbg travel', 'waitfor map viv'))]
        self.assertEqual(ride, ['dbg autodialogue guided service:travel', 'dbg travel status', 'dbg travel ride 1',
                                'waitfor map vivec_city timeout 300'])
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: no teleport left; the dock run in four legs, rung 30's way up run back (the
        # plateau's edge, the slope, the west shore over the map border, Vevrana Aryon), after the door out
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \d+ (auto|tp)', t)])
        runs = [int(re.match(r'^dbg goto ref (\d+) run path$', t).group(1)) for t in texts
                if re.match(r'^dbg goto ref \d+ run path$', t)]
        self.assertEqual(runs, [HEAD_REF, SLOPE_REF, SHORE_REF, VEVRANA_REF])
        self.assertLess(road_step(texts, 'interact', EXIT_REF), texts.index('dbg goto ref %d run path' % HEAD_REF))
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')

    def test_the_rung_passes_out_at_dusk_and_by_boat(self):
        lines = self.run_back()
        v, line = judge(lines)
        self.assertEqual(line, held_by([], 'the road 5 legs, 5 without a teleport; services '
                               'used: boat (Travel to Ebonheart, %d gold); hours passed by waits: dusk (10 waits to 6 '
                               'p.m., the clock to 19:00)' % BACK_FARE), '\n'.join(v.lines()))
        # the run's third leg crosses from the portal's map to the dock's by the engine's handoff
        self.assertTrue(any('map border: vf2420 to vf2419' in x for x in lines))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 8):
            self.assertIn(('vevrana', rung), rungs)
        self.assertIn(('backkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:return to vivec: topic "return to Vivec", INFO entry 4809240791970322821',
            'choice:1: topic "return to Vivec", INFO entry 2799136892859529576'])
        js = v.as_json()
        self.assertEqual(js['rides'], [{'stage': 'boat', 'destination': 'Ebonheart', 'paid': BACK_FARE}])
        self.assertEqual(js['hours'], [{'stage': 'dusk', 'by': 'wait', 'count': 10, 'until': '6 p.m.',
                                        'clock': '19:00'}])

    def test_a_rest_in_the_monastery_fails_the_hours(self):
        rested = ['dbg rest 1: resting 1 hour from 17 Last Seed (Day 3) 8 a.m.; before: health 80/80, magicka 40/40, '
                  'fatigue 150/200',
                  'dbg rest: after: health 80/80, magicka 40/40, fatigue 160/200; 1 of 1 hours passed; now 17 Last '
                  'Seed (Day 3) 9 a.m.; 30 frames, 30 of them asleep (GetPCSleep 1)',
                  'dbg rest: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)',
                  # (the wait's own lines after it, so the loop goes on to the hour)
                  'dbg wait: after: health 80/80, magicka 40/40, fatigue 160/200; 1 of 1 hours passed; now 17 Last '
                  'Seed (Day 3) 9 a.m.; 30 frames, 0 of them asleep (GetPCSleep 1)',
                  'dbg wait: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)']
        lines = self.run_back(change={('dbg wait 1', 1): {'out': rested}})
        self.assertFailsOutside(lines, 'dusk', 'a dbg rest in a stage whose hours pass by dbg wait')

    def test_a_wait_the_window_refuses_fails_the_hours(self):
        refused = ['dbg wait: REFUSED: You cannot rest with enemies nearby.']
        lines = self.run_back(change={('dbg wait 1', 2): {'out': refused}})
        self.assertFailsOutside(lines, 'dusk', 'a wait refused: dbg wait: REFUSED: You cannot rest with enemies')

    def test_a_clock_that_never_reaches_dusk_fails_the_hours(self):
        self.assertFailsOutside(self.run_back(held=True), 'dusk', 'step failed: waitfor clock 19:00 timeout 150',
                                '10 waits, the last ending')

    def test_the_door_out_the_walk_does_not_reach_fails_its_leg(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_back(flown=(EXIT_REF,)), 2, 'exit',
                         'interact: done: failed: not reached: reference %d' % EXIT_REF)

    def test_a_slope_the_run_cannot_go_down_fails_the_dock(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a run never takes the teleport; where it stops four times, the dock fails
        lines = self.run_back(change={('dbg goto ref %d run path' % SHORE_REF, i): {
            'out': goto(SHORE_REF, 'failed: blocked')} for i in range(1, 5)})
        self.assertFails(lines, 2, 'dock', 'goto: done: failed: blocked')

    def test_a_ride_to_somewhere_else_fails_the_boat(self):
        lines = self.run_back(change={('dbg travel ride 1', 1): {'out': [BOAT_RIDE]}})
        self.assertFailsOutside(lines, 'boat', 'the ride was not the row "Ebonheart"')

    def test_the_lost_prophecies_not_at_50_after_the_load_fail_rung_9(self):
        lines = self.run_back(change={('dbg quest A2_4_MiloGone', 1): {'out': [
            'Mehra Milo and the Lost Prophecies (A2_4_MiloGone): stage 22 now, active; 14 stages']}})
        self.assertFails(lines, 9, 'backkept', 'waitfor line "stage 50 now, active"')


class ToldTests(unittest.TestCase):
    """Rung 33 as a waypoint entry (quests/main/from_ebonheart_back_to_prophecies_told): from the save ebonheart_back, up
    to the Foreign Quarter's Plaza (two runs to the start of Vivec's path grid and the walk up, since v0.0.75), across it
    to the Mages Guild (walked), the guild guide's Travel service to Ald-ruhn (her own row, fare and arrival), out of
    that guild (walked), a run over the map border to the caravaner, his silt strider to Khuul, a run from Khuul over the
    map borders to the Wise Woman's yurt's door and the door (since v0.0.75; up to v0.0.74 three declared teleports),
    Nibani Maesa told of the lost prophecies (A2_6_Incarnate 1), kept over prophecies_told."""

    SAVED = {'map': CANTON_MAP, 'journal': dict(BackTests.SAVED['journal']), 'items': dict(BackTests.SAVED['items'], gold_001=saved_gold(TOLD))}

    def run_told(self, **kw):
        kw.setdefault('talks', TOLD_TALKS)
        return ToldRun(quest=TOLD, total=TOLD_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_where_the_back_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(TOLD)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'ebonheart_back', 'from': BACK})
        self.assertEqual(e['header']['saves'], ['prophecies_told'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (TOLD + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[TOLD]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), TOLD_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ebonheart_back.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_ebonheart_back.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_prophecies_told.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the back rung's keep reads the purse this rung's start takes (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76)
        self.assertEqual(again ^ kept, {'assert map vivec_city', 'assert map rieaf921f000',
                                        'assert journal A2_6_Incarnate = 1', 'assert item gold_001 >= 1178'})
        texts = [t for _, t in steps]
        asked = answers_asked(texts)
        self.assertEqual(asked, ['service:travel', 'service:travel', 'link:lost_prophecies', 'goodbye'])
        # the two rides by the menus' own rows, named by their destinations; never a teleport to a town, a rest or a
        # wait on the way
        ride = [t for t in texts if t.startswith(('dbg autodialogue guided service:', 'dbg travel', 'waitfor map ride',
                                                  'waitfor map vf0267'))]
        self.assertEqual(ride, TOLD_RIDES)
        self.assertFalse([t for t in texts if t.startswith(('dbg tp', 'dbg time ', 'dbg rest', 'dbg wait', 'coc ',
                                                            'coe '))])
        # the guide and the caravaner are each walked up to and used in their own stage, before their Travel row
        travel = [i for i, t in enumerate(texts) if t == 'dbg autodialogue guided service:travel']
        self.assertLess(texts.index('dbg interact ref %d walk path' % FLACASSIA_REF), travel[0])
        self.assertLess(travel[0], texts.index('dbg interact ref %d walk path' % NAVAM_REF))
        self.assertLess(texts.index('dbg interact ref %d walk path' % NAVAM_REF), travel[1])
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): no leg teleports; the canton's road is two runs to the start
        # of Vivec's path grid and the walk up to the canton top's door, the caravaner and the yurt's door are run to
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        runs = [int(t.split()[3]) for t in texts if re.match(r'^dbg (goto|interact) ref \d+ run path$', t)]
        self.assertEqual(runs, [MEADOW_REF, KANET_REF, NAVAM_REF, YURT_DOOR])
        self.assertLess(texts.index('dbg goto ref %d run path' % KANET_REF),
                        texts.index('dbg interact ref %d walk path' % CANTON_TOP))
        self.assertLess(texts.index('dbg goto ref %d run path' % YURT_DOOR),
                        texts.index('dbg interact ref %d walk path' % YURT_DOOR))
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')

    def test_the_rung_passes_by_the_guide_and_the_strider(self):
        v, line = judge(self.run_told())
        guide, strider = ride('flacassia fauseius', 10, TOLD), ride('navam veran', 23, TOLD)
        self.assertEqual(line, held_by([], 'the road 8 legs, 8 without a teleport; services '
                               'used: guide (Travel to Ald-ruhn, Guild of Mages, %d gold), strider (Travel to Khuul, %d '
                               'gold)' % (guide, strider)), '\n'.join(v.lines()))
        lines = self.run_told()
        self.assertTrue(any('map border: vf0877 to vf0801 by the engine\'s handoff' in x for x in lines))
        self.assertTrue(any('map border: vf0267 to vf0747 by the engine\'s handoff' in x for x in lines))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('nibani', rung), rungs)
        self.assertIn(('toldkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:lost prophecies: topic "lost prophecies", INFO entry 1756732638309928813'])
        js = v.as_json()
        self.assertEqual(js['rides'], [{'stage': 'guide', 'destination': 'Ald-ruhn, Guild of Mages', 'paid': guide},
                                       {'stage': 'strider', 'destination': 'Khuul', 'paid': strider}])
        said = [t for s, r, ok, t in v.report if s == 'strider' and ok]
        self.assertTrue(said and 'waitfor alive "navam veran"' in said[0] and 'dialogue opened: navam veran' in said[0],
                        said)

    def test_the_guide_refused_fails_the_guide(self):
        refused = ['Autodialogue: guided, 1 step: service:travel',
                   'Autodialogue: conversation open (Flacassia Fauseius), generation 2',
                   'Autodialogue: done: FAILED step 1/1 service:travel: WRONG OUTCOME: refused by the speaker\'s '
                   'Service Refusal, INFO entry 2890220726556429297']
        lines = self.run_told(change={('dbg autodialogue guided service:travel', 1): {'out': refused}})
        self.assertFailsOutside(lines, 'guide', 'step failed: waitfor line "Autodialogue: done: OK"',
                                'WRONG OUTCOME: refused by the speaker\'s Service Refusal')

    def test_a_ride_to_another_hall_fails_the_guide(self):
        other = ['travel: ride: done: "Balmora, Guild of Mages" (map bmmages), 10 gold paid, 0 hours: the arrival loads']
        lines = self.run_told(change={('dbg travel ride ald-ruhn guild of mages', 1): {'out': other}})
        self.assertFailsOutside(lines, 'guide', 'the ride was not the row "Ald-ruhn, Guild of Mages"')

    def test_a_ride_whose_speaker_no_use_opened_fails_the_strider(self):
        # the caravaner's window not opened by the stage's own use (its done line gone): the walk up to him is the
        # travel stage's own, so the stage fails though the menu was ridden
        lines = [t for t in self.run_told() if not t.startswith('interact: done: dialogue opened: navam veran')]
        self.assertFailsOutside(lines, 'strider', 'the use did not open navam veran\'s window: no interact done line')

    def test_the_plaza_door_the_walk_does_not_reach_fails_its_leg(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_told(flown=(PLAZA_DOOR,)), 2, 'plaza',
                         'interact: done: failed: not reached: reference %d' % PLAZA_DOOR)

    def test_the_guild_door_out_the_walk_does_not_reach_fails_its_leg(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_told(flown=(GUILD_EXIT,)), 2, 'guildexit',
                         'interact: done: failed: not reached: reference %d' % GUILD_EXIT)

    def test_the_canton_top_the_walk_does_not_reach_fails_the_canton(self):
        # since v0.0.75 the canton's top is walked to from the start of Vivec's path grid, never the teleport
        self.assertFails(self.run_told(flown=(CANTON_TOP,)), 2, 'canton',
                         'interact: done: failed: not reached: reference %d' % CANTON_TOP)

    def test_a_boulder_the_run_cannot_pass_fails_the_canton(self):
        lines = self.run_told(change={('dbg goto ref %d run path' % MEADOW_REF, i): {
            'out': goto(MEADOW_REF, 'failed: blocked')} for i in range(1, 5)})
        self.assertFails(lines, 2, 'canton', 'goto: done: failed: blocked')

    def test_the_run_to_the_camp_that_stops_fails_the_camp(self):
        lines = self.run_told(change={('dbg goto ref %d run path' % YURT_DOOR, i): {
            'out': goto(YURT_DOOR, 'failed: blocked')} for i in range(1, 5)})
        self.assertFails(lines, 2, 'camp', 'goto: done: failed: blocked')

    def test_the_prophecies_told_without_the_reputation_fail_rung_6(self):
        talks = (('lost prophecies', 1756732638309928813, TOLD_TALKS[0][2][1:]),) + TOLD_TALKS[1:]
        self.assertFails(self.run_told(talks=talks), 6, 'nibani', 'no Event line for the reputation raised')

    def test_the_incarnate_not_at_1_after_the_load_fails_rung_9(self):
        lines = self.run_told(change={('dbg quest A2_6_Incarnate', 1): {'out': [
            'The Path of the Incarnate (A2_6_Incarnate): stage 0 now, active; 24 stages']}})
        self.assertFails(lines, 9, 'toldkept', 'waitfor line "stage 1 now, active"')


class KogoruhnTests(unittest.TestCase):
    """Rung 34 as a waypoint entry (quests/main/from_prophecies_told_to_kogoruhn_orders): from the save
    prophecies_told, two days waited out in the Wise Woman's yurt by the rest window's own Wait, Nibani Maesa's script
    reading each new day, her judgement (A2_6_Incarnate 5), out of her yurt and across the camp to Sul-Matuul (every leg
    walked), his third trial (A2_6_Incarnate 10), kept over kogoruhn_orders."""

    SAVED = {'map': 'rieaf921f000', 'journal': dict(ToldTests.SAVED['journal'], A2_6_Incarnate=1),
             'items': dict(ToldTests.SAVED['items'], gold_001=saved_gold(KOGORUHN))}

    def run_kog(self, **kw):
        kw.setdefault('talks', KOGORUHN_TALKS)
        return KogoruhnRun(quest=KOGORUHN, total=KOGORUHN_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_where_the_told_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(KOGORUHN)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'prophecies_told', 'from': TOLD})
        self.assertEqual(e['header']['saves'], ['kogoruhn_orders'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (KOGORUHN + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[KOGORUHN]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), KOGORUHN_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_prophecies_told.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_prophecies_told.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_kogoruhn_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map rieaf921f000', 'assert map ridb50846d67',
                                        'assert journal A2_6_Incarnate = 1', 'assert journal A2_6_Incarnate = 10'})
        texts = [t for _, t in steps]
        asked = answers_asked(texts)
        self.assertEqual(asked, ['link:my_judgement', 'choice:1', 'choice:1', 'goodbye',
                                 'link:third_trial', 'choice:1', 'choice:1', 'goodbye'])
        # the days pass by two waits of a day each, the window's own, her script read before and after each; never a
        # rest (the yurt forbids sleep), a clock set, a teleport or a journal set
        self.assertEqual([t for t in texts if t.startswith(('dbg wait', 'dbg rest'))], ['dbg wait 24', 'dbg wait 24'])
        self.assertEqual(texts.count(GETLOCAL_NIBANI), 3)
        waits = [i for i, t in enumerate(texts) if t == 'dbg wait 24']
        reads = [i for i, t in enumerate(texts) if t == GETLOCAL_NIBANI]
        self.assertTrue(reads[0] < waits[0] < reads[1] < waits[1] < reads[2], (reads, waits))
        self.assertFalse([t for t in texts if t.startswith(('dbg tp', 'dbg time ', 'coc ', 'coe ', 'journal ',
                                                            'setjournalindex '))])
        # the judgement after the days, in the stage after them; every leg across the camp walked
        self.assertLess(reads[2], texts.index('dbg autodialogue guided link:my_judgement'))
        self.assertIn('dbg goto ref %d walk path' % ASHKHAN_DOOR, texts)
        self.assertIn('dbg goto ref %d walk path' % SUL_MATUUL_REF, texts)
        self.assertNotIn('dbg goto ref %d auto path' % SUL_MATUUL_REF, texts)

    def test_the_rung_passes_by_the_days_the_judgement_and_the_trial(self):
        v, line = judge(self.run_kog())
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 3 legs, 3 without a teleport; hours '
                               'passed by waits: moons (2 waits over 2 day changes)', '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('judgement', rung), rungs)
            self.assertIn(('trial', rung), rungs)
        self.assertIn(('trialkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:my judgement: topic "My judgement", INFO entry 2300511018106117836',
            'choice:1: topic "My judgement", INFO entry 2528812312292411884',
            'choice:1: topic "My judgement", INFO entry 2252210634255823777',
            'link:third trial: topic "Third trial", INFO entry 6083324482612425094',
            'choice:1: topic "Third trial", INFO entry 24551220402436128428',
            'choice:1: topic "Third trial", INFO entry 3220269021649926963'])
        said = [t for s, r, ok, t in v.report if s == 'moons' and ok]
        self.assertTrue(said and '2 waits by the rest window\'s own code' in said[0] and
                        'NibaniMaesa on reference 130071 saw each day: local 0 18 -> 19 -> 20' in said[0], said)

    def test_a_wait_that_crosses_no_midnight_fails_the_moons(self):
        same = ['dbg wait 24: waiting 24 hours from 19 Last Seed (Day 5) 10 a.m.; before: health 80/80, magicka 40/40, '
                'fatigue 150/200',
                'rest: ended: a full wait of 24 hours; at map rieaf921f000, Interior, cell "Urshilaku Camp, Wise '
                'Woman\'s Yurt", local 40 210 -150, facing E',
                'dbg wait: after: health 80/80, magicka 40/40, fatigue 200/200; 24 of 24 hours passed; now 19 Last Seed '
                '(Day 5) 11 a.m.; 720 frames, 0 of them asleep (GetPCSleep 1)',
                'sleep scripts: WakeUpPC 0, placements 0 during the hours',
                'dbg wait: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)']
        lines = self.run_kog(change={('dbg wait 24', 2): {'out': same}})
        self.assertFailsOutside(lines, 'moons', 'the waits passed 1 day change, not 2')

    def test_her_script_not_seeing_the_day_fails_the_moons(self):
        stale = ['dbg mwscript call getlocal: ref %d script NibaniMaesa (row 412, 3 locals), local 0 = 19 (19)'
                 % NIBANI_REF]
        lines = self.run_kog(change={(GETLOCAL_NIBANI, 3): {'out': stale}})
        self.assertFailsOutside(lines, 'moons', 'NibaniMaesa\'s day did not change over wait 2 of 2: local 0 = 19 '
                                                'before and after')

    def test_her_script_not_read_fails_the_moons(self):
        lines = self.run_kog(change={(GETLOCAL_NIBANI, 2): {'out': [
            'dbg mwscript call getlocal: no script local on reference %d' % NIBANI_REF]}})
        self.assertFailsOutside(lines, 'moons', 'the script\'s day was not read: dbg mwscript call getlocal: no script '
                                                'local on reference 130071')

    def test_a_wait_the_window_refuses_fails_the_moons(self):
        refused = ['dbg wait: REFUSED: You cannot rest with enemies nearby.']
        lines = self.run_kog(change={('dbg wait 24', 1): {'out': refused}})
        self.assertFailsOutside(lines, 'moons', 'a wait refused: dbg wait: REFUSED: You cannot rest with enemies')

    def test_her_judgement_before_the_days_fails_rung_4(self):
        # no day passed in her sight (the waits' lines kept): her greeting turns the player away, no judgement to follow
        lines = self.run_kog(days=-5)
        self.assertFails(lines, 4, 'judgement', 'no OK line for link:my judgement')
        self.assertTrue([t for t in lines if t.startswith('Autodialogue: done: FAILED step 1/1 link:my_judgement: NOT '
                                                          'FOUND')])

    def test_the_trial_without_its_journal_fails_rung_7(self):
        talks = KOGORUHN_TALKS[:6] + (('Third trial', 3220269021649926963, []),) + KOGORUHN_TALKS[7:]
        self.assertFails(self.run_kog(talks=talks), 7, 'trial', 'step failed: waitfor journal A2_6_Incarnate = 10')

    def test_the_ashkhan_door_the_walk_does_not_reach_fails_its_leg(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_kog(flown=(ASHKHAN_DOOR,)), 2, 'ashkhan',
                         'interact: done: failed: not reached: reference %d' % ASHKHAN_DOOR)

    def test_the_incarnate_not_at_10_after_the_load_fails_rung_9(self):
        lines = self.run_kog(change={('dbg quest A2_6_Incarnate', 1): {'out': [
            'The Path of the Incarnate (A2_6_Incarnate): stage 5 now, active; 24 stages']}})
        self.assertFails(lines, 9, 'trialkept', 'waitfor line "stage 10 now, active"')


class TokensTests(unittest.TestCase):
    """Rung 35 as a waypoint entry (quests/main/from_kogoruhn_orders_to_kogoruhn_cup): from the save kogoruhn_orders,
    out of the Ashkhan's yurt and across the camp to the Wise Woman's (walked), ten Standard Restore Health potions
    bought one by one from Nibani Maesa (since v0.0.75; up to v0.0.74 rung 36 gave them), out of her yurt and to
    Kogoruhn's Dome of Pollock's Eve (since v0.0.75 eight runs over the open world's map borders and the door used; up
    to v0.0.74 the declared teleport) and to Dagoth Girer inside, the ash ghoul fought to his death, the House Dagoth
    cup and the corprus weepings taken, kept over kogoruhn_cup."""

    # the eighth run's done line as a teleport would end it (the teleport fallback of an auto leg)
    TELEPORTED = ['goto: start: door in_strong_vaultdoor00, reference %d, base, Exterior cell 0,14 at global 6170 119806 '
                  '1472; by run over the path grid' % POLLOCK_DOOR,
                  'goto: done: reached: in_strong_vaultdoor00 faced, 40 from the eye (use reach 48); at map vf1050, '
                  'Exterior, cell 0,14 (Ashlands Region), local 518 256 -144, global 6170 119806 1472, facing N; '
                  'teleport-assisted; route teleport fallback (the target is in map vf1050)']

    SAVED = {'map': 'ridb50846d67', 'journal': dict(KogoruhnTests.SAVED['journal'], A2_6_Incarnate=10),
             'items': dict(KogoruhnTests.SAVED['items'], gold_001=saved_gold(TOKENS))}

    def run_tokens(self, **kw):
        kw.setdefault('talks', ((None, -1, []),))
        return TokensRun(quest=TOKENS, total=TOKENS_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_where_the_trial_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(TOKENS)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'kogoruhn_orders', 'from': KOGORUHN})
        self.assertEqual(e['header']['saves'], ['kogoruhn_cup'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (TOKENS + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[TOKENS]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), TOKENS_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_kogoruhn_orders.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_kogoruhn_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_kogoruhn_cup.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # and the key the next rung's start reads untaken (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76)
        self.assertEqual(again ^ kept, {'assert map ridb50846d67', 'assert map %s' % POLLOCK,
                                        'assert item misc_goblet_dagoth = 1',
                                        'assert item ingred_corprus_weepings_01 = 1',
                                        'assert item p_restore_health_s >= 1', 'assert item key_kogoruhn_sewer = 0'})
        texts = [t for _, t in steps]
        # no conversation but Nibani Maesa's goodbye, no item given or journal set: the potions bought on her page, the
        # tokens taken where they lie, after Dagoth Girer is read dead, each with the use key
        self.assertEqual([t for t in without_walk_goodbyes(texts) if t.startswith('dbg autodialogue')], ['dbg autodialogue guided goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ',
                                                                               'dbg give', 'aw_inventory give'))])
        dead = texts.index('waitfor dead "dagoth girer" timeout 30')
        self.assertLess(texts.index('dbg goto ref %d walk path' % GIRER_REF), dead)
        self.assertLess(dead, texts.index('dbg interact ref %d walk path' % CUP_REF))
        self.assertLess(texts.index('dbg interact ref %d walk path' % CUP_REF),
                        texts.index('dbg interact ref %d walk path' % WEEPINGS_REF))
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): no leg teleports; the road to Kogoruhn is eight runs, the
        # last to the door, which is then used on foot
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        runs = [int(t.split()[3]) for t in texts if re.match(r'^dbg (goto|interact) ref \d+ run path$', t)]
        self.assertEqual(runs, list(KOGORUHN_ROAD) + [POLLOCK_DOOR])
        self.assertLess(texts.index('dbg goto ref %d run path' % POLLOCK_DOOR),
                        texts.index('dbg interact ref %d walk path' % POLLOCK_DOOR))
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        # each waypoint a place row of the header, on the map its place gives
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in KOGORUHN_ROAD + (POLLOCK_DOOR,):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)

    # the gold the run paid, as the verdict sums it from the done lines; the model's page charges paid()'s price
    PASS = held_by([], 'the road 12 legs, 12 without a teleport; fights played: girer (1 of 1 foes fought); purchases '
                       'played: ulenbuy (10 p_restore_health_s from Nibani Maesa for %d gold)'
                   % paid('nibani maesa', 'p_restore_health_s', 10, TOKENS))

    def test_the_rung_passes_by_the_road_the_fight_and_the_two_tokens(self):
        lines = self.run_tokens()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual({lg['kind'] for lg in v.legs} - {'full gameplay', 'waypoint-assisted'}, set())
        # each run onto another map of the open world crosses its border by the engine's handoff
        borders = [re.search(r'map border: (\S+) to (\S+) by', x).groups() for x in lines
                   if re.match(r'^goto: map border: ', x)]
        self.assertEqual(borders, [('vf0747', 'vf0822'), ('vf0822', 'vf0894'), ('vf0894', 'vf0978'),
                                   ('vf0978', 'vf0977'), ('vf0977', 'vf1051'), ('vf1051', 'vf1050')])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('cup', 'weepings'):
            for rung in (1, 2, 6):
                self.assertIn((stage, rung), rungs)
        self.assertIn(('cupkept', 9), rungs)
        said = [t for s, r, ok, t in v.report if s == 'girer' and ok]
        self.assertTrue(said and 'fought dagoth girer (reference 381676); all 1 read dead' in said[0], said)

    def test_a_teleported_leg_fails_the_played_road(self):
        # since v0.0.75 every leg of the road is played (walk_from 1): a leg that teleported fails it, never held
        lines = self.run_tokens(change={('dbg goto ref %d run path' % POLLOCK_DOOR, 1): {
            'out': self.TELEPORTED, 'game': {'map': 'vf1050'}}})
        self.assertFails(lines, 2, 'kogoruhn', 'leg 9 teleported where the walk is played (legs 1 to 10)')

    def test_a_teleported_leg_is_intervened_where_the_stage_names_its_need(self):
        """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (tests/macros/README.md, "Evidence levels and shortcuts"): a road stage
        without walk_from, whose leg reached its target by the teleport fallback, holds its rung 2 only as an
        intervention, named by the capability the stage gives in 'needs' (or "no capability named"): the run is
        INTERVENED (exit 3), never PASS. Up to v0.0.74 this rung's road was such a stage."""
        spec = next(s for s in ql.QUESTS[TOKENS]['stages'] if s['id'] == 'kogoruhn')
        teleported = {('dbg goto ref %d run path' % POLLOCK_DOOR, 1): {'out': self.TELEPORTED,
                                                                       'game': {'map': 'vf1050'}}}
        with mock.patch.dict(spec, {'needs': 'a walk off the path grid'}):
            spec.pop('walk_from')
            lines = self.run_tokens(change=teleported)
            v, line = judge(lines)
            with tempfile.TemporaryDirectory() as d:
                log = Path(d) / 'console.log'
                log.write_text('\n'.join(lines) + '\n', encoding='utf-8')
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(ql.main([str(log)]), 3)
        self.assertEqual(v.result(), 'INTERVENED')
        self.assertTrue(line.startswith(held_by([flown('kogoruhn', 'a walk off the path grid')], '')), line)
        rows = {(s, r): (ok, d) for s, r, ok, d in v.report}
        self.assertIsNone(rows[('kogoruhn', 2)][0])
        self.assertIn('INTERVENTION teleport (needs: a walk off the path grid): leg 9 teleported',
                      rows[('kogoruhn', 2)][1])
        self.assertIn(('kogoruhn', 2, 'teleport', 'needs: a walk off the path grid'), v.intervened)
        self.assertEqual(v.as_json()['result'], 'INTERVENED')
        # without a 'needs' the line says no capability is named
        with mock.patch.dict(spec):
            spec.pop('walk_from')
            self.assertIn(flown('kogoruhn'), judge(self.run_tokens(change=teleported))[1])
        self.assertEqual(spec.get('walk_from'), 1)
        self.assertNotIn('needs', spec)

    def test_a_rock_the_run_cannot_pass_fails_the_road(self):
        # each run leg tries four times from where it stopped; a stretch it cannot pass fails the road there by name
        lines = self.run_tokens(change={('dbg goto ref %d run path' % 296718, i): {
            'out': goto(296718, 'failed: blocked')} for i in range(1, 5)})
        self.assertFails(lines, 2, 'kogoruhn', 'goto: done: failed: blocked')

    def test_the_pollock_door_the_walk_does_not_reach_fails_the_road(self):
        # the door is used on foot from where the eighth run ends, never by the teleport
        self.assertFails(self.run_tokens(flown=(POLLOCK_DOOR,)), 2, 'kogoruhn',
                         'interact: done: failed: not reached: reference %d' % POLLOCK_DOOR)

    def test_dagoth_girer_fighting_on_arrival_is_fought_in_his_own_stage(self):
        # he may see the player at the door, 830 units off: the fight then starts at once, still in the girer stage, and
        # no walk to him follows
        lines = self.run_tokens(early=True)
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if 'completed' in x and 'dbg goto ref %d ' % GIRER_REF in x])

    def test_dagoth_girer_not_fought_fails_the_fight(self):
        self.assertFailsOutside(self.run_tokens(fought=False), 'girer',
                                'none of the 1 foes fought (dagoth girer 381676)')

    def test_dagoth_girer_alive_after_the_fight_fails_it(self):
        self.assertFailsOutside(self.run_tokens(dies=False), 'girer', 'step failed: waitfor dead "dagoth girer"')

    def test_dagoth_girer_dead_by_another_hand_fails_the_fight(self):
        """QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: read dead is not enough; the fight passes only on the engine's line of
        the player's own kill of him (dbg events death: Event: Killed by the player), by his reference. Recorded as a
        console log and judged by the ladder's own command line: FAIL (exit 1), where up to v0.0.76-dev4 it passed."""
        lines = self.run_tokens(killer='other')
        self.assertIn('Event: Death (id: dagoth girer, reference %d)' % GIRER_REF, lines)
        self.assertFalse([x for x in lines if x.startswith('Event: Killed by the player')])
        self.assertFailsOutside(lines, 'girer', 'dead, but not by the player\'s own blow, shot or spell',
                                'for dagoth girer 381676')
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / 'console.log'
            log.write_text('\n'.join(lines) + '\n', encoding='utf-8')
            with redirect_stdout(io.StringIO()):
                self.assertEqual(ql.main([str(log)]), 1)
        # the player's kill of another reference is not his
        other = [x.replace('reference %d)' % GIRER_REF, 'reference 381677)') if x.startswith('Event: Killed by') else x
                 for x in self.run_tokens()]
        self.assertIn('Event: Killed by the player (id: dagoth girer, reference 381677)', other)
        self.assertFailsOutside(other, 'girer', 'for dagoth girer 381676')
        # the player's own kill named: the fight passes and says so
        v, line = judge(self.run_tokens())
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        said = [t for s, r, ok, t in v.report if s == 'girer' and ok]
        self.assertIn('each killed by the player\'s own blow, shot or spell (Event: Killed by the player)', said[0])

    def test_the_cup_not_carried_fails_rung_6(self):
        lines = self.run_tokens(change={('dbg interact ref %d walk path' % CUP_REF, 1): {'out': [
            'interact: start: item misc_goblet_dagoth, reference %d, base, map %s (Interior) at 3664 4009 17329; by '
            'auto, over the path grid' % (CUP_REF, POLLOCK),
            'interact: done: item taken: misc_goblet_dagoth (misc_goblet_dagoth carried 1, was 0); at map %s, '
            'Interior, cell "Kogoruhn, Dome of Pollock\'s Eve", local 3664 4009 17329, facing E; full gameplay; route '
            'straight' % POLLOCK]}})
        self.assertFails(lines, 6, 'cup', 'step failed: waitfor item misc_goblet_dagoth = 1')

    def test_the_yurt_door_the_walk_does_not_reach_fails_its_leg(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_tokens(flown=(130270,)), 2, 'campout',
                         'interact: done: failed: not reached: reference 130270')
        self.assertFails(self.run_tokens(flown=(YURT_DOOR,)), 2, 'campout',
                         'interact: done: failed: not reached: reference %d' % YURT_DOOR)
        self.assertFails(self.run_tokens(flown=(WISE_EXIT,)), 2, 'kogoruhn',
                         'interact: done: failed: not reached: reference %d' % WISE_EXIT)

    def test_the_potions_are_bought_from_nibani_maesa_one_by_one(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75; up to v0.0.74 rung 36 gave them by the console): out of the
        # Ashkhan's yurt into the Wise Woman's, ten Standard Restore Health potions bought on her Barter page, one at a
        # time (her record's entry restocks, one on the page), each buy waiting for its own done line, then the road
        # from her yurt's door
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (TOKENS + '.awdbg'))]
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg barter buy '))][:14]
        self.assertEqual(way, ['dbg interact ref 130270 walk path', 'dbg interact ref %d walk path' % YURT_DOOR,
                               'dbg interact ref %d walk path' % NIBANI_REF] +
                         ['dbg barter buy p_restore_health_s 1'] * 10 + ['dbg interact ref %d walk path' % WISE_EXIT])
        buys = [i for i, t in enumerate(texts) if t.startswith('dbg barter buy ')]
        for i in buys:
            self.assertEqual(texts[i + 1], 'waitfor line "barter: buy: done: 1 p_restore_health_s " timeout 30')
        self.assertLess(buys[-1], texts.index('waitfor item p_restore_health_s >= 10 timeout 10'))
        self.assertLess(texts.index('dbg autodialogue guided goodbye'),
                        texts.index('dbg interact ref %d walk path' % WISE_EXIT))
        self.assertLess(texts.index('dbg interact ref %d walk path' % WISE_EXIT),
                        texts.index('dbg goto ref %d run path' % KOGORUHN_ROAD[0]))
        v, line = judge(self.run_tokens())
        row = [d for s, r, ok, d in v.report if s == 'ulenbuy' and ok]
        # each buy priced after the ones before it in her one conversation (prices)
        each = prices('nibani maesa', WARES['nibani maesa']['p_restore_health_s'][1], 10, ranks_at(TOKENS))
        gold = self.SAVED['items']['gold_001']
        self.assertTrue(row and 'barter: buy: done: 1 p_restore_health_s ("Standard Restore Health Potion") from '
                                'Nibani Maesa (reference 130071) for %d gold' % each[0] in row[0]
                        and 'gold %d -> %d' % (gold, gold - each[0]) in row[0]
                        and 'for %d gold (each %d), gold %d -> %d' % (each[-1], each[-1], gold - sum(each[:9]),
                                                                        gold - sum(each)) in row[0], row)

    def test_the_pass_line_states_the_gold_the_done_lines_paid(self):
        # the coordinator, 2026-12-19: the purchase's gold in the pass line is the gold the run paid, summed from its
        # done lines (each line's own sums held: the purse before less after), never a figure of the model; the model's
        # page asks what Nibani Maesa's terms ask (asked), and the two agree
        lines = self.run_tokens()
        done = [m for m in (ql.BUY_DONE.match(t) for t in lines) if m and m.group('id') == 'p_restore_health_s']
        self.assertEqual(len(done), 10)
        spent = sum(int(m.group('paid')) for m in done)
        self.assertEqual(spent, sum(int(m.group('g0')) - int(m.group('g1')) for m in done))
        self.assertEqual(spent, sum(prices('nibani maesa', WARES['nibani maesa']['p_restore_health_s'][1], 10,
                                           ranks_at(TOKENS))))
        v, line = judge(lines)
        self.assertEqual(v.purchases, [('ulenbuy', '10 p_restore_health_s', 'Nibani Maesa', spent)])
        self.assertIn('ulenbuy (10 p_restore_health_s from Nibani Maesa for %d gold)' % spent, line)
        # the lines decide it: a page that takes another price shows that price in the pass line
        cheaper = ('Standard Restore Health Potion', 20, 1, RESTOCKS)
        with mock.patch.dict(WARES['nibani maesa'], {'p_restore_health_s': cheaper}):
            v, line = judge(self.run_tokens())
        self.assertIn('ulenbuy (10 p_restore_health_s from Nibani Maesa for %d gold)' % (
            sum(prices('nibani maesa', 20, 10, ranks_at(TOKENS)))), line)
        self.assertNotIn('for %d gold)' % spent, line)
        # a done line whose gold paid is not the gold taken from the purse fails the purchase
        bad = [t.replace('for %s gold (each' % done[0].group('paid'), 'for 1 gold (each', 1)
               if t == done[0].group(0) else t for t in lines]
        self.assertFailsOutside(bad, 'ulenbuy', 'the purchase\'s sums do not hold')

    def test_a_ware_that_runs_out_fails_the_purchase(self):
        # her page as one without the restock: the second buy is refused, and the stage fails on its wait
        with mock.patch.dict(WARES['nibani maesa'], {'p_restore_health_s': ('Standard Restore Health Potion', 35, 1)}):
            lines = self.run_tokens()
        self.assertFailsOutside(lines, 'ulenbuy', 'step failed: waitfor line "barter: buy: done: 1 p_restore_health_s "')
        self.assertTrue([t for t in lines if t.startswith('barter: buy: REFUSED: p_restore_health_s: not on Nibani '
                                                          'Maesa\'s page, or fewer than 1 there')])

    def test_too_little_gold_fails_the_purchase(self):
        poor = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=100))
        lines = TokensRun(quest=TOKENS, total=TOKENS_STEPS, saved=poor, talks=((None, -1, []),)).log()
        self.assertFailsOutside(lines, 'ulenbuy', 'step failed: waitfor line "barter: buy: done: 1 p_restore_health_s "')
        self.assertTrue([t for t in lines if t.startswith('barter: buy: REFUSED: not enough gold: p_restore_health_s')])

    def test_the_ten_potions_fit_the_gold_the_ladder_carries(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (the coordinator, 2026-12-19): the ten at the price Nibani Maesa's page asks
        # (aw_dial.c AW_DialTradePrice with the derived disposition: her record's terms and, the character a clanfriend
        # of the Ashlanders since rung 21, her faction's own reaction, +9: 37 for the first, 39 without it; each trade
        # after it in her one conversation at one more disposition, 35 for the last) against the purse the ledger
        # carries into rung 35 at the asked prices; the ledger never starts again from nothing: a shortfall before is a
        # named gap (GAPS) whose gold is counted in
        self.assertEqual(ranks_at(TOKENS), {'blades': 5, 'ashlanders': 0})
        self.assertEqual((asked('nibani maesa', 35), asked('nibani maesa', 35, ranks=ranks_at(TOKENS))), (39, 37))
        each = prices('nibani maesa', 35, 10, ranks_at(TOKENS))
        self.assertEqual((each[0], each[-1]), (37, 35))
        rungs = ladder_gold(TOKENS)
        self.assertEqual(rungs[-1][0], TOKENS)
        ten = [c for st, c, _ in rungs[-1][1] if st == 'ulenbuy']
        self.assertEqual(ten, [-sum(each)])
        rows = ledger(TOKENS)[-1][1]
        before = [purse - c for st, c, what, purse in rows if st == 'ulenbuy']
        self.assertTrue(before and not [r for r in rows if r[0] == 'ulenbuy' and r[2].startswith('gap: ')], rows)
        self.assertGreaterEqual(before[0] + ten[0], 0, rows)

    def test_the_incarnate_not_at_10_after_the_load_fails_rung_9(self):
        lines = self.run_tokens(change={('dbg quest A2_6_Incarnate', 1): {'out': [
            'The Path of the Incarnate (A2_6_Incarnate): stage 5 now, active; 24 stages']}})
        self.assertFails(lines, 9, 'cupkept', 'waitfor line "stage 10 now, active"')


class KeyTests(unittest.TestCase):
    """Rung 36 as a waypoint entry (quests/main/from_kogoruhn_cup_to_kogoruhn_key): from the save kogoruhn_cup, the axe
    readied and the Restore Health potions bought in rung 35 read as carried (up to v0.0.74 ten given here, declared),
    out of the Dome of Pollock's Eve and across the ruins to the Hall of Phisto (both walked, never a teleport), through
    the Halls of Phisto and Maki to the Vault of Aerode (walked), Dagoth Ulen fought to his death and the Lower Kogoruhn
    Key taken from his body, kept over kogoruhn_key."""

    SAVED = {'map': POLLOCK, 'journal': dict(TokensTests.SAVED['journal']),
             'items': dict(TokensTests.SAVED['items'], gold_001=saved_gold(KEY), misc_goblet_dagoth=1, ingred_corprus_weepings_01=1,
                           p_restore_health_s=10)}   # the ten bought in rung 35
    SAVED['items']['silver war axe'] = 1

    def run_key(self, **kw):
        kw.setdefault('talks', ((None, -1, []),))
        return KeyRun(quest=KEY, total=KEY_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside
    # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): no kit given, the road walked: a played pass (up to v0.0.74
    # the potions given made it INTERVENED)
    PASS = held_by([], 'the road 4 legs, 4 without a teleport; fights played: ulen (1 of 1 foes fought)')

    def test_the_waypoint_starts_where_the_cup_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(KEY)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'kogoruhn_cup', 'from': TOKENS})
        self.assertEqual(e['header']['saves'], ['kogoruhn_key'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (KEY + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[KEY]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), KEY_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_kogoruhn_cup.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_kogoruhn_cup.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_kogoruhn_key.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the potions are not read back over kogoruhn_key: Dagoth Ulen's fight may drink them all; the key read untaken
        # at the cup's keep, taken at this one, and the shield the next rung's start reads untaken (the hand-over,
        # MSQ-HANDOVER-KEEPS-UNKEPT-76)
        self.assertEqual(again ^ kept, {'assert map %s' % POLLOCK, 'assert map %s' % AERODE,
                                        'assert item key_kogoruhn_sewer = 0', 'assert item key_kogoruhn_sewer = 1',
                                        'assert item p_restore_health_s >= 1', 'assert item shadow_shield = 0'})
        # the potions bought in rung 35 read as carried in the start, after the load, as the kept save read them back
        check = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_ulen_kit.awdbg')
                 if t.startswith('assert item')]
        self.assertEqual(check, ['assert item p_restore_health_s >= 1'])
        self.assertTrue(set(check) <= kept, set(check) - kept)
        texts = [t for _, t in steps]
        self.assertLess(texts.index('waitfor loaded timeout 300'), texts.index(check[0]))
        self.assertLess(texts.index(check[0]), texts.index('echo ladder ruins: leg 1 of 2, the Dome of Pollock\'s '
                                                           'Eve\'s door out to the ruins of Kogoruhn, reference 381677'))
        # no item given (since v0.0.75), no conversation, journal set or teleport by the console; the key is searched
        # for after Dagoth Ulen is read dead
        self.assertFalse([t for t in texts if '->additem' in t or t.startswith(('player->', 'dbg give',
                                                                                'aw_inventory give'))])
        self.assertFalse([t for t in without_walk_goodbyes(texts) if t.startswith(('dbg autodialogue', 'journal ', 'dbg tp', 'coc ', 'coe '))])
        dead = texts.index('waitfor dead "dagoth ulen" timeout 30')
        self.assertLess(texts.index('dbg goto ref %d walk path' % ULEN_REF), dead)
        self.assertLess(dead, texts.index('dbg npcloot %d key_kogoruhn_sewer' % ULEN_REF))
        # the halls are walked: both doors walked to over the path grid before their use
        for ref in (POLLOCK_EXIT, MAKI_DOOR, AERODE_DOOR):
            self.assertLess(texts.index('dbg goto ref %d walk path' % ref), road_step(texts, 'interact', ref))
        # the ruins' door of the Hall of Phisto: walked to and used, fighting back on the way, never a teleport
        self.assertIn('dbg interact ref %d walk path' % PHISTO_DOOR, texts)
        self.assertEqual(ql.QUESTS[KEY]['stages'][2]['walk_from'], 1)

    def test_the_rung_passes_by_the_halls_the_fight_and_the_key(self):
        v, line = judge(self.run_key())
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        start = [d for s, r, ok, d in v.report if s == 'start' and ok]
        self.assertTrue(start and 'assert item p_restore_health_s >= 1' in start[0], start)
        said = [t for s, r, ok, t in v.report if s == 'ulen' and ok]
        self.assertTrue(said and 'fought dagoth ulen (reference 382401); all 1 read dead' in said[0], said)

    def test_a_save_without_the_potions_fails_the_start(self):
        bare = dict(self.SAVED, items=dict(self.SAVED['items'], p_restore_health_s=0))
        lines = KeyRun(quest=KEY, total=KEY_STEPS, saved=bare, talks=((None, -1, []),)).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert item p_restore_health_s >= 1')

    def test_dagoth_ulen_fighting_on_arrival_is_fought_in_his_own_stage(self):
        lines = self.run_key(early=True)
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if 'completed' in x and 'dbg goto ref %d ' % ULEN_REF in x])

    def test_dagoth_ulen_not_fought_fails_the_fight(self):
        self.assertFailsOutside(self.run_key(fought=False), 'ulen', 'none of the 1 foes fought (dagoth ulen 382401)')

    def test_dagoth_ulen_alive_after_the_fight_fails_it(self):
        self.assertFailsOutside(self.run_key(dies=False), 'ulen', 'step failed: waitfor dead "dagoth ulen"')

    def test_dagoth_ulen_dead_by_another_hand_fails_the_fight(self):
        # QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: his death needs the engine's line of the player's own kill of him (dbg
        # events death), by his reference; up to v0.0.76-dev4 the dead read alone passed it
        lines = self.run_key(ulen_killer='other')
        self.assertIn('Event: Death (id: dagoth ulen, reference %d)' % ULEN_REF, lines)
        self.assertFailsOutside(lines, 'ulen', 'dead, but not by the player\'s own blow, shot or spell',
                                'for dagoth ulen %d' % ULEN_REF)

    def test_his_body_not_opened_fails_the_fight(self):
        # searched twice, the bonelord's body out of the way between, then the key not carried stops the run
        lines = self.run_key(loots=False)
        self.assertEqual(len([x for x in lines if x.startswith('dbg npcloot: FAILED: Dagoth Ulen ')]), 2)
        self.assertFailsOutside(lines, 'ulen', 'step failed: waitfor item key_kogoruhn_sewer = 1')

    def test_his_body_under_the_bonelords_is_searched_once_that_one_is_gone(self):
        # as the thugs' in the Black Shalk Cornerclub: the use key's focus finds the upper body only
        lines = self.run_key(covered=True)
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        said = [x.split(' after ')[0] for x in lines if x.startswith(('dbg npcloot: OK', 'dbg npcloot: FAILED'))]
        self.assertEqual(said, [
            'dbg npcloot: FAILED: Dagoth Ulen (reference %d) the use key\'s focus never came onto its body (the reason '
            'line above)' % ULEN_REF,
            'dbg npcloot: OK: Bonelord (reference %d) looted and its body disposed of' % BONELORD_REF,
            'dbg npcloot: OK: Dagoth Ulen (reference %d) looted' % ULEN_REF])
        # with none on it the one search is enough, and the bonelord's body is left alone
        self.assertFalse([x for x in self.run_key() if x.startswith('dbg npcloot: ') and 'Bonelord' in x])
        # the bonelord still alive (it never joined the fight): its body is no body yet, and the search says so
        self.assertFailsOutside(self.run_key(covered=True, bonelord_dead=False), 'ulen',
                                'step failed: waitfor item key_kogoruhn_sewer = 1')

    def test_his_own_body_is_never_disposed_of(self):
        # his 6th House Amulet would come along, and rung 79 reads exactly the one of Dagoth Vemyn and sells it
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (KEY + '.awdbg'))]
        self.assertEqual([t for t in texts if t.startswith('dbg npcloot ')], [
            'dbg npcloot %d key_kogoruhn_sewer' % ULEN_REF, 'dbg npcloot %d dispose' % BONELORD_REF,
            'dbg npcloot %d key_kogoruhn_sewer' % ULEN_REF])

    def test_the_vault_door_the_walk_does_not_reach_fails_the_halls(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_key(flown=(AERODE_DOOR,)), 2, 'halls',
                         'interact: done: failed: not reached: reference %d' % AERODE_DOOR)

    def test_the_ruins_door_the_walk_does_not_reach_fails_the_ruins(self):
        # a walk never takes the teleport: where it stops, the leg fails there (its until tried four times)
        self.assertFails(self.run_key(flown=(PHISTO_DOOR,)), 2, 'ruins',
                         'interact: done: failed: not reached: reference %d' % PHISTO_DOOR)


class ShieldTests(unittest.TestCase):
    """Rung 37 as a waypoint entry (quests/main/from_kogoruhn_key_to_shadow_shield): from the save kogoruhn_key, the
    axe readied and the key read as carried, down through the Vault of Aerode's hinged door and its way out, the Hall of
    Maki's hinged door and its locked door, Nabith Waterway, Charma's Breath and on to the Bleeding Heart (every leg on
    foot, never a teleport), Dagoth Elam fought to his death and the Shadow Shield taken, kept over kogoruhn_shield."""

    SAVED = {'map': AERODE, 'journal': dict(KeyTests.SAVED['journal']),
             'items': dict(KeyTests.SAVED['items'], gold_001=saved_gold(SHIELD), key_kogoruhn_sewer=1)}

    def run_shield(self, **kw):
        kw.setdefault('talks', ((None, -1, []),))
        return ShieldRun(quest=SHIELD, total=SHIELD_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside
    PASS = held_by([], 'the road 7 legs, 7 without a teleport; fights played: elam (1 of 1 foes fought)')

    def test_the_waypoint_starts_where_the_key_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(SHIELD)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'kogoruhn_key', 'from': KEY})
        self.assertEqual(e['header']['saves'], ['kogoruhn_shield'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (SHIELD + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[SHIELD]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), SHIELD_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_kogoruhn_key.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_kogoruhn_key.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_kogoruhn_shield.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the shield read untaken at the key's keep (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76), taken at this one
        self.assertEqual(again ^ kept, {'assert map %s' % AERODE, 'assert map %s' % BLEEDING,
                                        'assert item shadow_shield = 0', 'assert item shadow_shield = 1'})
        # no item given, no conversation, journal set or teleport by the console; the shield is taken after Dagoth
        # Elam is read dead, with the use key
        texts = [t for _, t in steps]
        self.assertFalse([t for t in texts if '->additem' in t or t.startswith(('player->', 'dbg give',
                                                                                'aw_inventory give'))])
        self.assertFalse([t for t in without_walk_goodbyes(texts) if t.startswith(('dbg autodialogue', 'journal ', 'dbg tp', 'coc ', 'coe '))])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        dead = texts.index('waitfor dead "dagoth elam" timeout 30')
        self.assertLess(texts.index('dbg goto ref %d walk path' % ELAM_REF), dead)
        self.assertLess(dead, texts.index('dbg interact ref %d walk path' % SHIELD_REF))
        # the doors walked to over the path grid before their use; each hinged door walked to, opened and walked
        # through, its near point before its far one, the far one where the room's far grid part is nearest
        for ref in (VAULT_EXIT, WATERWAY_DOOR, CHARMA_DOOR, BLEEDING_DOOR):
            self.assertLess(texts.index('dbg goto ref %d walk path' % ref), road_step(texts, 'interact', ref))
        for ref, (room, at, near, far) in SHIELD_HINGES.items():
            i = texts.index('dbg interact ref %d walk path' % ref)
            self.assertLess(texts.index('dbg goto ref %d walk path' % ref), i)
            self.assertLess(i, texts.index('dbg view walk %d %d' % near), ref)
            self.assertLess(texts.index('dbg view walk %d %d' % near), texts.index('dbg view walk %d %d' % far), ref)
            self.assertLess(texts.index('dbg view walk %d %d' % far), texts.index(
                'dbg goto ref %d walk path' % [d for d, h in ShieldRun.NEEDS.items() if h == ref][0]), ref)
        self.assertEqual(ql.QUESTS[SHIELD]['stages'][1]['walk_from'], 1)

    def test_the_crossing_points_are_in_map_units_of_rooms_not_moved(self):
        # map units are the master's divided by four in a room not moved toward the origin (tools/town_interiors.py
        # room_offsets, every position of a listed room moved by its offset): neither room is listed
        sys.path.insert(0, str(ROOT / 'tools'))
        from town_interiors import room_offsets
        offsets = room_offsets()
        self.assertNotIn('kogoruhn, vault of aerode', offsets)
        self.assertNotIn('kogoruhn, hall of maki', offsets)

    def test_the_rung_passes_by_the_halls_the_fight_and_the_shield(self):
        v, line = judge(self.run_shield())
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door opened', 'door used', 'door opened', 'door used',
                                                            'reached', 'door used', 'door used'])
        said = [t for s, r, ok, t in v.report if s == 'elam' and ok]
        self.assertTrue(said and 'fought dagoth elam (reference 381218); all 1 read dead' in said[0], said)
        took = [t for s, r, ok, t in v.report if s == 'shield' and ok]
        self.assertTrue(took and any('the Shadow Shield carried' in t for t in took), took)

    def test_a_hinged_door_already_open_is_used_again(self):
        # the use closes an open door; the loop asks for "door opened" and uses it again then
        v, line = judge(self.run_shield(open_doors=(VAULT_HINGE, MAKI_HINGE)))
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))

    def test_a_save_without_the_key_fails_the_start(self):
        bare = dict(self.SAVED, items=dict(self.SAVED['items'], key_kogoruhn_sewer=0))
        lines = ShieldRun(quest=SHIELD, total=SHIELD_STEPS, saved=bare, talks=((None, -1, []),)).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert item key_kogoruhn_sewer = 1')

    def test_a_hinged_door_that_does_not_open_fails_its_leg_there(self):
        # the walk past it is never reached, and the doors beyond are not walked to: the leg fails by name, never a
        # teleport
        self.assertFails(self.run_shield(shut=(VAULT_HINGE,)), 2, 'down', 'leg 1 of 7',
                         'until line "interact: done: door opened" tries 4')
        self.assertFails(self.run_shield(shut=(MAKI_HINGE,)), 2, 'down', 'leg 3 of 7',
                         'until line "interact: done: door opened" tries 4')

    def test_the_waterway_door_the_walk_does_not_reach_fails_the_road(self):
        self.assertFails(self.run_shield(flown=(CHARMA_DOOR,)), 2, 'down', 'leg 6 of 7',
                         'interact: done: failed: not reached: reference %d' % CHARMA_DOOR)

    def test_dagoth_elam_fighting_on_arrival_is_fought_in_his_own_stage(self):
        lines = self.run_shield(elam_early=True)
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if 'completed' in x and 'dbg goto ref %d ' % ELAM_REF in x])

    def test_dagoth_elam_not_fought_fails_the_fight(self):
        self.assertFailsOutside(self.run_shield(elam_fought=False), 'elam',
                                'none of the 1 foes fought (dagoth elam 381218)')

    def test_dagoth_elam_alive_after_the_fight_fails_it(self):
        self.assertFailsOutside(self.run_shield(elam_dies=False), 'elam', 'step failed: waitfor dead "dagoth elam"')

    def test_dagoth_elam_dead_by_another_hand_fails_the_fight(self):
        # QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: his death with no line of the player's kill of him fails his fight
        # (up to v0.0.76-dev4 the dead read alone passed it); the kill line of his reference passes it
        lines = self.run_shield(elam_killer='other')
        self.assertIn('Event: Death (id: dagoth elam, reference %d)' % ELAM_REF, lines)
        self.assertFailsOutside(lines, 'elam', 'dead, but not by the player\'s own blow, shot or spell',
                                'for dagoth elam 381218')
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / 'console.log'
            log.write_text('\n'.join(lines) + '\n', encoding='utf-8')
            with redirect_stdout(io.StringIO()):
                self.assertEqual(ql.main([str(log)]), 1)
        v, line = judge(self.run_shield())
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))

    def test_the_shield_not_taken_fails_its_stage(self):
        lines = self.run_shield(change={('dbg interact ref %d walk path' % SHIELD_REF, 1): {'out': [
            'interact: start: item shadow_shield, reference %d, base; by walk over the path grid' % SHIELD_REF,
            'interact: done: failed: not found: reference %d is not in the scene; at map %s; waypoint-assisted; route '
            'none' % (SHIELD_REF, BLEEDING)]}})
        # a reference not in the scene is the item's presence (rung 1), named by the use's own done line
        self.assertFails(lines, 1, 'shield', 'step failed: waitfor line "interact: done: item taken"',
                         'reference %d is not in the scene' % SHIELD_REF)


class RiddleTests(unittest.TestCase):
    """Rung 38 as a waypoint entry (quests/main/from_kogoruhn_shield_to_cavern_orders): from the save kogoruhn_shield,
    the axe readied and the three tokens read as carried, back up through Kogoruhn's halls (the Bleeding Heart, Charma's
    Breath, Nabith Waterway, the Hall of Maki's hinged door from below, the Hall of Phisto) and out to the ruins, rung
    35's road to the camp the other way round (seven runs over the open world's map borders), the Ashkhan's yurt and
    Sul-Matuul (every leg on foot, never a teleport), his Third trial with the tokens (A2_6_Incarnate 15,
    Malipu-Ataman's Belt), kept over cavern_orders."""

    SAVED = {'map': BLEEDING, 'journal': dict(ShieldTests.SAVED['journal']),
             'items': dict(ShieldTests.SAVED['items'], gold_001=saved_gold(RIDDLE), shadow_shield=1)}

    def run_riddle(self, **kw):
        kw.setdefault('talks', RIDDLE_TALKS)
        return RiddleRun(quest=RIDDLE, total=RIDDLE_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside
    PASS = held_by([], 'the road 16 legs, 16 without a teleport')

    def test_the_waypoint_starts_where_the_shield_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(RIDDLE)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'kogoruhn_shield', 'from': SHIELD})
        self.assertEqual(e['header']['saves'], ['cavern_orders'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (RIDDLE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[RIDDLE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), RIDDLE_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_kogoruhn_shield.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_kogoruhn_shield.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_cavern_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map %s' % BLEEDING, 'assert map ridb50846d67',
                                        'assert journal A2_6_Incarnate = 10', 'assert journal A2_6_Incarnate = 15',
                                        "assert item malipu_ataman's_belt = 1"})
        texts = [t for _, t in steps]
        # the belt comes from his conversation alone: no item given, journal set or teleport by the console
        asked = answers_asked(texts)
        self.assertEqual(asked, ['link:third_trial', 'choice:1', 'choice:1', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or t.startswith(('player->', 'dbg give',
                                                                                'aw_inventory give'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg quest A2_6_Incarnate stage'))])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # the halls' doors walked to over the path grid before their use; the hinged door walked to, opened and walked
        # through from below, its crossing before the point past it, both before the walk to the door beyond it
        for ref in UP_DOORS + (ASHKHAN_DOOR,):
            self.assertLess(texts.index('dbg goto ref %d walk path' % ref), road_step(texts, 'interact', ref))
        room, at, near, far = UP_HINGES[MAKI_HINGE]
        i = texts.index('dbg interact ref %d walk path' % MAKI_HINGE)
        self.assertLess(texts.index('dbg goto ref %d walk path' % MAKI_HINGE), i)
        self.assertLess(texts.index('dbg goto ref %d walk path' % NABITH_EXIT), i)
        self.assertLess(i, texts.index('dbg view walk %d %d' % near))
        self.assertLess(texts.index('dbg view walk %d %d' % near), texts.index('dbg view walk %d %d' % far))
        self.assertLess(texts.index('dbg view walk %d %d' % far), texts.index('dbg goto ref %d walk path' % MAKI_EXIT))
        self.assertEqual((near, far), SHIELD_HINGES[MAKI_HINGE][3:1:-1])
        # the road to the camp: rung 35's runs the other way round, each to its place row's map; then the yurt's door
        # and Sul-Matuul walked to, the conversation after the walk
        runs = [int(t.split()[3]) for t in texts if re.match(r'^dbg (goto|interact) ref \d+ run path$', t)]
        self.assertEqual(runs, list(CAMP_ROAD))
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in CAMP_ROAD + (ASHKHAN_DOOR,):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        self.assertLess(texts.index('dbg goto ref %d walk path' % SUL_MATUUL_REF),
                        texts.index('dbg autodialogue guided link:third_trial'))
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[RIDDLE]['stages'] if s['kind'] == 'road'], [1, 1])

    def test_the_rung_passes_by_the_halls_the_road_and_the_tokens(self):
        lines = self.run_riddle()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used', 'door used', 'reached', 'door used',
                                                            'door opened', 'door used', 'door used'] +
                         ['reached'] * 7 + ['door used', 'reached'])
        # each run onto another map of the open world crosses its border by the engine's handoff
        borders = [re.search(r'map border: (\S+) to (\S+) by', x).groups() for x in lines
                   if re.match(r'^goto: map border: ', x)]
        self.assertEqual(borders, [('vf1050', 'vf1051'), ('vf1051', 'vf0977'), ('vf0977', 'vf0978'),
                                   ('vf0978', 'vf0894'), ('vf0894', 'vf0822'), ('vf0822', 'vf0747')])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('tokens', rung), rungs)
        self.assertIn(('tokenskept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:third trial: topic "Third trial", INFO entry 31828326972765523739',
            'choice:1: topic "Third trial", INFO entry 145954890561910778',
            'choice:1: topic "Third trial", INFO entry 3079029978897331836'])
        said = [t for s, r, ok, t in v.report if s == 'tokens' and ok]
        self.assertTrue(any('Malipu-Ataman\'s Belt carried' in t for t in said), said)

    def test_the_hinged_door_already_open_is_used_again(self):
        v, line = judge(self.run_riddle(open_doors=(MAKI_HINGE,)))
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))

    def test_the_hinged_door_that_does_not_open_fails_its_leg_there(self):
        # the walk past it is never reached, and the door up to the Hall of Phisto is not walked to: the leg fails by
        # name, never a teleport
        self.assertFails(self.run_riddle(shut=(MAKI_HINGE,)), 2, 'up', 'leg 5 of 7',
                         'until line "interact: done: door opened" tries 4')

    def test_the_phisto_door_the_walk_does_not_reach_fails_the_road(self):
        self.assertFails(self.run_riddle(flown=(PHISTO_EXIT,)), 2, 'up', 'leg 7 of 7',
                         'interact: done: failed: not reached: reference %d' % PHISTO_EXIT)

    def test_a_run_the_player_cannot_finish_fails_its_leg(self):
        stopped = ['goto: start: container tramaroot_01, reference 297031, base, Exterior cell -2,17 at global -10562 '
                   '145182 820; by run over the path grid',
                   'goto: done: failed: blocked: no nearer for a second and a half, in the way: the land (a slope '
                   'over 46 degrees); at map vf0978, Exterior, cell -1,17 (Ashlands Region); waypoint-assisted; route '
                   'straight']
        change = {('dbg goto ref 297031 run path', k): {'out': stopped} for k in range(1, 5)}
        self.assertFails(self.run_riddle(change=change), 2, 'back', 'leg 5 of 9',
                         'until line "goto: done: reached" tries 4')

    def test_a_save_without_the_shield_fails_the_start(self):
        bare = dict(self.SAVED, items=dict(self.SAVED['items'], shadow_shield=0))
        lines = RiddleRun(quest=RIDDLE, total=RIDDLE_STEPS, saved=bare, talks=RIDDLE_TALKS).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert item shadow_shield = 1')

    def test_the_trial_without_its_journal_fails_rung_7(self):
        talks = RIDDLE_TALKS[:2] + (('Third trial', 3079029978897331836, [BELT]),) + RIDDLE_TALKS[3:]
        self.assertFails(self.run_riddle(talks=talks), 7, 'tokens', 'step failed: waitfor journal A2_6_Incarnate = 15')

    def test_the_belt_not_given_fails_the_tokens(self):
        talks = RIDDLE_TALKS[:2] + (('Third trial', 3079029978897331836,
                                     a2_4('A2_6_Incarnate', 15, 'I have passed Sul-Matuul\'s Warrior\'s Test.')),) + \
            RIDDLE_TALKS[3:]
        self.assertFails(self.run_riddle(talks=talks), 6, 'tokens',
                         "step failed: waitfor item malipu_ataman's_belt = 1")

    def test_the_incarnate_not_at_15_after_the_load_fails_rung_9(self):
        lines = self.run_riddle(change={('dbg quest A2_6_Incarnate', 1): {'out': [
            'The Path of the Incarnate (A2_6_Incarnate): stage 10 now, active; 24 stages']}})
        self.assertFails(lines, 9, 'tokenskept', 'waitfor line "stage 15 now, active"')


class CavernTests(unittest.TestCase):
    """Rung 39 as a waypoint entry (quests/main/from_cavern_orders_to_moon_and_star): from the save cavern_orders, the
    axe readied and the belt read as carried, out of the Ashkhan's yurt and east over the Ashlands on foot to the
    Needle (23 legs, every one walked, never a teleport), the rests to the hour before dawn and the clock to dawn, the
    Cavern of the Incarnate's door used while it opens, the Moon-and-Star taken (A2_6_Incarnate 50), Peakstar's
    warning (52), kept over moon_and_star."""

    SAVED = {'map': 'ridb50846d67', 'journal': dict(RiddleTests.SAVED['journal'], A2_6_Incarnate=15),
             'items': dict(RiddleTests.SAVED['items'], gold_001=saved_gold(CAVERN), **{"malipu_ataman's_belt": 1})}
    HOURS = 'hours passed by rests: dawn (20 rests to 6 a.m., the clock to 07:00)'
    PASS = held_by([], 'the road 24 legs, 24 without a teleport; ' + HOURS)

    def run_cavern(self, **kw):
        kw.setdefault('talks', CAVERN_TALKS)
        return CavernRun(quest=CAVERN, total=CAVERN_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_where_the_riddle_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(CAVERN)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'cavern_orders', 'from': RIDDLE})
        self.assertEqual(e['header']['saves'], ['moon_and_star'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (CAVERN + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[CAVERN]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), CAVERN_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_cavern_orders.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_cavern_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_moon_and_star.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map ridb50846d67', 'assert map %s' % CAVERN_MAP,
                                        'assert journal A2_6_Incarnate = 15', 'assert journal A2_6_Incarnate = 52',
                                        'assert item moon_and_star = 1'})
        texts = [t for _, t in steps]
        # the ring comes from its own script, the journal from it and Peakstar: no item given, journal set, clock set
        # or teleport by the console
        asked = answers_asked(texts)
        self.assertEqual(asked, ['link:moon-and-star', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or t.startswith(('player->', 'dbg give',
                                                                                'aw_inventory give'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'dbg quest A2_6_Incarnate stage'))])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot all the way: the yurt's door out, then the runs east, each to its place row's map; no potion, ride
        # or flight
        runs = [int(t.split()[3]) for t in texts if re.match(r'^dbg (goto|interact) ref \d+ run path$', t)]
        self.assertEqual(runs, list(NEEDLE_ROAD))
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in NEEDLE_ROAD + (CAVERN_DOOR,):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg travel', 'dbg fly'))
                          or t.endswith(' fly')])
        self.assertLess(texts.index('dbg interact ref 130270 walk path'), texts.index('dbg goto ref 129977 run path'))
        # the rests below the Needle after the last run, an hour each by the rest window until the hour before dawn;
        # the clock to dawn; then the door, inside an until on the Cavern's map
        rest = texts.index('dbg rest 1')
        self.assertLess(texts.index('dbg goto ref 247289 run path'), rest)
        self.assertTrue(texts[rest - 6].startswith('until line ") 6 a.m.; " tries '))
        self.assertLess(rest, texts.index('waitfor clock 07:00 timeout 150'))
        door = texts.index('dbg interact ref %d walk path' % CAVERN_DOOR)
        self.assertLess(texts.index('waitfor clock 07:00 timeout 150'), door)
        self.assertEqual(texts[door - 5], 'until map %s tries 4' % CAVERN_MAP)
        # the ring before Peakstar, each walked to with the use key once the player stands in the Cavern
        self.assertLess(door, texts.index('dbg interact ref %d walk path' % RING_REF))
        self.assertLess(texts.index('dbg interact ref %d walk path' % RING_REF),
                        texts.index('dbg interact ref %d walk path' % PEAKSTAR_REF))
        self.assertLess(texts.index('dbg interact ref %d walk path' % PEAKSTAR_REF),
                        texts.index('dbg autodialogue guided link:moon-and-star'))
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[CAVERN]['stages'] if s['kind'] == 'road'], [1, 1])

    def test_the_rung_passes_on_foot_at_dawn(self):
        lines = self.run_cavern()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        # the door's use said nothing happened, and the Cavern loaded after it: the door used, seen by the scene
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] + ['reached'] * 22 + ['door used'])
        self.assertTrue(v.legs[-1]['scene'].startswith('waitfor map %s' % CAVERN_MAP), v.legs[-1])
        borders = [re.search(r'map border: (\S+) to (\S+) by', x).groups() for x in lines
                   if re.match(r'^goto: map border: ', x)]
        self.assertEqual(borders, [('vf0747', 'vf0822'), ('vf0822', 'vf0894'), ('vf0894', 'vf0978'),
                                   ('vf0978', 'vf0977'), ('vf0977', 'vf1051'), ('vf1051', 'vf1124'),
                                   ('vf1124', 'vf1206'), ('vf1206', 'vf1279'), ('vf1279', 'vf1349'),
                                   ('vf1349', 'vf1411'), ('vf1411', 'vf1471'), ('vf1471', 'vf1532'),
                                   ('vf1532', 'vf1531'), ('vf1531', 'vf1530'), ('vf1530', 'vf1468'),
                                   ('vf1468', 'vf1469')])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in (1, 2, 6, 7, 8):
            self.assertIn(('ring', rung), rungs)
        for rung in range(1, 9):
            self.assertIn(('peakstar', rung), rungs)
        self.assertIn(('ringkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:moon-and-star: topic "Moon-and-Star", INFO entry 1561421557898423058'])
        self.assertEqual(v.as_json()['hours'], [{'stage': 'dawn', 'by': 'rest', 'count': 20, 'until': '6 a.m.',
                                                 'clock': '07:00'}])

    def test_the_ring_taken_after_a_film_that_outlasts_the_use_passes(self):
        v, line = judge(self.run_cavern(film=True))
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        said = [t for s, r, ok, t in v.report if s == 'ring' and r == 6 and ok]
        self.assertTrue(said and said[0].startswith('failed: nothing happened; the Moon-and-Star carried'), said)

    def test_the_door_used_at_another_hour_stays_shut_and_fails_its_leg(self):
        # the walk to the door held up until after 8: the door says it is locked, nothing loads, four uses
        self.assertFails(self.run_cavern(late=70), 2, 'cavern', 'leg 1 of 1',
                         'until map %s tries 4' % CAVERN_MAP)

    def test_a_rest_the_window_refuses_fails_the_dawn(self):
        refused = ['dbg rest: REFUSED: You can\'t rest here enemies are nearby.']
        lines = self.run_cavern(change={('dbg rest 1', 3): {'out': refused}})
        self.assertFailsOutside(lines, 'dawn', 'a rest refused: dbg rest: REFUSED: You can\'t rest here enemies')

    def test_a_climb_the_run_cannot_make_fails_its_leg(self):
        # the valley's long slope up to the plateau: where the run stops four times, the leg fails by name, never a
        # teleport or a flight
        stopped = goto(247372, 'failed: blocked')
        change = {('dbg goto ref 247372 run path', k): {'out': stopped} for k in range(1, 5)}
        self.assertFails(self.run_cavern(change=change), 2, 'needle', 'leg 21 of 23',
                         'until line "goto: done: reached" tries 4')

    def test_a_save_without_the_belt_fails_the_start(self):
        bare = dict(self.SAVED, items=dict(self.SAVED['items'], **{"malipu_ataman's_belt": 0}))
        lines = CavernRun(quest=CAVERN, total=CAVERN_STEPS, saved=bare, talks=CAVERN_TALKS).log()
        self.assertFails(lines, 0, 'start', "step failed: assert item malipu_ataman's_belt = 1")

    def test_the_ring_not_taken_fails_rung_6(self):
        nothing = ['interact: start: item moon_and_star, reference %d, base, map %s (Interior) at 5 402 -96; by walk '
                   'over the path grid' % (RING_REF, CAVERN_MAP),
                   'interact: done: failed: nothing happened: moon_and_star no window, other scene, item, mover or door '
                   'changed in 4 s after the use; at map %s, Interior, cell "Cavern of the Incarnate", local 5 402 -96, '
                   'facing E; full gameplay; route straight' % CAVERN_MAP]
        lines = self.run_cavern(change={('dbg interact ref %d walk path' % RING_REF, 1): {'out': nothing}})
        self.assertFails(lines, 6, 'ring', 'step failed: waitfor item moon_and_star = 1')

    def test_a_use_that_ends_otherwise_fails_rung_6_by_its_outcomes(self):
        # the take's outcomes are the two the ring's script gives: taken in the watch, or after the film; a refusal is
        # neither, even with the ring's lines after it
        refused = ['interact: start: item moon_and_star, reference %d, base, map %s (Interior) at 5 402 -96; by walk '
                   'over the path grid' % (RING_REF, CAVERN_MAP),
                   'interact: done: failed: refused: moon_and_star; at map %s, Interior, cell "Cavern of the '
                   'Incarnate", local 5 402 -96, facing E; full gameplay; route straight' % CAVERN_MAP] + USES[RING_REF]
        lines = self.run_cavern(change={('dbg interact ref %d walk path' % RING_REF, 1): {'out': refused}})
        self.assertFails(lines, 6, 'ring', 'expected: item taken or failed: nothing happened, moon_and_star')

    def test_the_ring_without_its_journal_fails_rung_7(self):
        taken = ['interact: start: item moon_and_star, reference %d, base, map %s (Interior) at 5 402 -96; by walk '
                 'over the path grid' % (RING_REF, CAVERN_MAP), USES[RING_REF][0],
                 'interact: done: item taken: moon_and_star (moon_and_star carried 1, was 0); at map %s, Interior, '
                 'cell "Cavern of the Incarnate", local 5 402 -96, facing E; full gameplay; route straight' % CAVERN_MAP]
        lines = self.run_cavern(change={('dbg interact ref %d walk path' % RING_REF, 1): {'out': taken}})
        self.assertFails(lines, 7, 'ring', 'step failed: waitfor journal A2_6_Incarnate = 50')

    def test_peakstar_without_his_journal_fails_rung_7(self):
        talks = (('Moon-and-Star', 1561421557898423058, []),) + CAVERN_TALKS[1:]
        self.assertFails(self.run_cavern(talks=talks), 7, 'peakstar',
                         'step failed: waitfor journal A2_6_Incarnate = 52')

    def test_the_incarnate_not_at_52_after_the_load_fails_rung_9(self):
        lines = self.run_cavern(change={('dbg quest A2_6_Incarnate', 1): {'out': [
            'The Path of the Incarnate (A2_6_Incarnate): stage 50 now, active; 24 stages']}})
        self.assertFails(lines, 9, 'ringkept', 'waitfor line "stage 52 now, active"')


class TrialsTests(unittest.TestCase):
    """Rung 40 as a waypoint entry (quests/main/from_moon_and_star_to_trials_orders): from the save moon_and_star, the
    axe readied and the ring read as carried, out of the Cavern of the Incarnate and back over the Ashlands on foot to
    the Urshilaku camp (24 legs, every one walked, never a teleport), the Wise Woman's yurt's door used, and Nibani
    Maesa asked of the Seven trials and the Fourth trial (A2_6_Incarnate 60), Hortator (62), the Fifth trial (64) and
    Nerevarine (66), kept over trials_orders."""

    SAVED = {'map': CAVERN_MAP, 'journal': dict(CavernTests.SAVED['journal'], A2_6_Incarnate=52),
             'items': dict(CavernTests.SAVED['items'], gold_001=saved_gold(TRIALS), moon_and_star=1)}
    PASS = held_by([], 'the road 24 legs, 24 without a teleport')

    def run_trials(self, **kw):
        kw.setdefault('talks', TRIALS_TALKS)
        return TrialsRun(quest=TRIALS, total=TRIALS_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails

    def test_the_waypoint_starts_where_the_cavern_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(TRIALS)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'moon_and_star', 'from': CAVERN})
        self.assertEqual(e['header']['saves'], ['trials_orders'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (TRIALS + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[TRIALS]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), TRIALS_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_moon_and_star.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_moon_and_star.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_trials_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept, {'assert map %s' % CAVERN_MAP, 'assert map rieaf921f000',
                                        'assert journal A2_6_Incarnate = 52', 'assert journal A2_6_Incarnate = 66'})
        texts = [t for _, t in steps]
        # the journal from Nibani's own answers, asked by her topic rows: no item given, journal set or teleport by
        # the console
        asked = answers_asked(texts)
        self.assertEqual(asked, ['topic:seven_trials', 'topic:fourth_trial', 'topic:hortator', 'topic:fifth_trial',
                                 'topic:nerevarine', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or t.startswith(('player->', 'dbg give',
                                                                                'aw_inventory give'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'set gamehour', 'dbg quest A2_6_Incarnate stage',
                                                            'addtopic', 'dbg topic'))])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot all the way: the Cavern's door out, then the runs west, each to its place row's map; no potion,
        # ride or flight
        runs = [int(t.split()[3]) for t in texts if re.match(r'^dbg (goto|interact) ref \d+ run path$', t)]
        self.assertEqual(runs, list(HOMEWARD_RUNS))
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in HOMEWARD_RUNS:
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        self.assertEqual(rows[CAVERN_EXIT]['map'], CAVERN_MAP)
        self.assertEqual(rows[NIBANI_REF]['map'], 'rieaf921f000')
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg travel', 'dbg fly'))
                          or t.endswith(' fly')])
        door = texts.index('dbg interact ref %d walk path' % CAVERN_EXIT)
        self.assertEqual(texts[door - 1], 'until map vf1469 tries 4')
        self.assertLess(door, texts.index('dbg goto ref 247282 run path'))
        # the yurt's door reached by the last run, walked to and used; Nibani walked to in her yurt, then her topics
        yurt = texts.index('dbg interact ref 129902 walk path')
        self.assertLess(texts.index('dbg goto ref 129902 run path'), yurt)
        self.assertLess(yurt, texts.index('dbg interact ref %d walk path' % NIBANI_REF))
        self.assertLess(texts.index('dbg interact ref %d walk path' % NIBANI_REF),
                        texts.index('dbg autodialogue guided topic:seven_trials'))
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[TRIALS]['stages'] if s['kind'] == 'road'], [1])

    def test_the_rung_passes_on_foot(self):
        lines = self.run_trials()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] + ['reached'] * 22 + ['door used'])
        borders = [re.search(r'map border: (\S+) to (\S+) by', x).groups() for x in lines
                   if re.match(r'^goto: map border: ', x)]
        self.assertEqual(borders, [('vf1469', 'vf1468'), ('vf1468', 'vf1530'), ('vf1530', 'vf1531'),
                                   ('vf1531', 'vf1532'), ('vf1532', 'vf1471'), ('vf1471', 'vf1411'),
                                   ('vf1411', 'vf1349'), ('vf1349', 'vf1279'), ('vf1279', 'vf1206'),
                                   ('vf1206', 'vf1124'), ('vf1124', 'vf1051'), ('vf1051', 'vf0977'),
                                   ('vf0977', 'vf0978'), ('vf0978', 'vf0894'), ('vf0894', 'vf0822'),
                                   ('vf0822', 'vf0747')])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('fourth', rung), rungs)
        for stage in ('hortator', 'fifth', 'nerevarine'):
            for rung in range(4, 9):
                self.assertIn((stage, rung), rungs)
        self.assertIn(('trialskept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:seven trials: topic "Seven trials", INFO entry 4901',
            'topic:fourth trial: topic "Fourth trial", INFO entry 4902',
            'topic:hortator: topic "Hortator", INFO entry 4903',
            'topic:fifth trial: topic "Fifth trial", INFO entry 4904',
            'topic:nerevarine: topic "Nerevarine", INFO entry 4905'])

    def test_a_save_without_the_ring_fails_the_start(self):
        bare = dict(self.SAVED, items=dict(self.SAVED['items'], moon_and_star=0))
        lines = TrialsRun(quest=TRIALS, total=TRIALS_STEPS, saved=bare, talks=TRIALS_TALKS).log()
        self.assertFails(lines, 0, 'start', 'step failed: assert item moon_and_star = 1')

    def test_the_cavern_door_that_does_not_open_fails_its_leg(self):
        # four uses, nothing loaded: the leg fails by name, never a teleport out of the Cavern
        self.assertFails(self.run_trials(shut=True), 2, 'homeward', 'leg 1 of 24', 'until map vf1469 tries 4')

    def test_a_run_the_walk_cannot_make_fails_its_leg(self):
        # the valley's floor north of the long slope: where the run stops four times, the leg fails by name, never a
        # teleport or a flight
        stopped = goto(246442, 'failed: blocked')
        change = {('dbg goto ref 246442 run path', k): {'out': stopped} for k in range(1, 5)}
        self.assertFails(self.run_trials(change=change), 2, 'homeward', 'leg 5 of 24',
                         'until line "goto: done: reached" tries 4')

    def test_the_fourth_trial_without_its_journal_fails_rung_7(self):
        talks = TRIALS_TALKS[:1] + (('Fourth trial', 4902, TRIALS_TALKS[1][2][3:]),) + TRIALS_TALKS[2:]
        self.assertFails(self.run_trials(talks=talks), 7, 'fourth', 'step failed: waitfor journal A2_6_Incarnate = 60')

    def test_the_fourth_trial_without_the_hortator_topics_fails_rung_6(self):
        # the journal moved, but the answer's addtopics printed nothing: its result did not run as the master has it
        talks = TRIALS_TALKS[:1] + (('Fourth trial', 4902, TRIALS_TALKS[1][2][:3]),) + TRIALS_TALKS[2:]
        self.assertFails(self.run_trials(talks=talks), 6, 'fourth', 'no Event line for addtopic "Telvanni Hortator"')

    def test_another_answer_for_the_hortator_fails_rung_5(self):
        talks = TRIALS_TALKS[:2] + (('Hlaalu Hortator', 4910, []),) + TRIALS_TALKS[3:]
        self.assertFails(self.run_trials(talks=talks), 5, 'hortator', 'expected topic:hortator, topic "hortator"')

    def test_the_nerevarine_without_the_tribes_topics_fails_rung_6(self):
        talks = TRIALS_TALKS[:4] + (('Nerevarine', 4905, TRIALS_TALKS[4][2][:3]),) + TRIALS_TALKS[5:]
        self.assertFails(self.run_trials(talks=talks), 6, 'nerevarine',
                         'no Event line for addtopic "Urshilaku Nerevarine"')

    def test_the_incarnate_not_at_66_after_the_load_fails_rung_9(self):
        lines = self.run_trials(change={('dbg quest A2_6_Incarnate', 1): {'out': [
            'The Path of the Incarnate (A2_6_Incarnate): stage 64 now, active; 24 stages']}})
        self.assertFails(lines, 9, 'trialskept', 'waitfor line "stage 66 now, active"')


if __name__ == '__main__':
    unittest.main()
