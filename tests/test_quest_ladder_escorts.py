"""The side, guild and Bloodmoon escorts played from the main quest's waypoint saves (ESCORT-FOLLOW-QUESTS-IN-PLAY-74):
their places, the run models that play them and their verdict's tests. Each entry walks from a save near its follower,
asks the follower by its own topic and choice, walks the escort with it (judged leg by leg: alive, following, in the
scene) and reaches the place where the follower's own script moves the quest. They use the models, tables and helpers
of tests/test_quest_ladder.py (imported by name; its test cases are reached as tql.NAME, never imported, so that
discovery runs each once) and add their rows to its tables (PLACES, ROOMS, BEHIND)."""
import re
import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / p) for p in ('tests', 'tools', 'src')]
import test_quest_ladder as tql  # noqa: E402
from test_quest_ladder import (BEHIND, MadeRun, PLACES, ROOMS, ROOT, WALKED, a2_4, chain_lines, judge,  # noqa: E402
                               outdoors, ql, script_lines)

MOUTH = 'quests/main/from_raesa_report_to_ilunibi_mouth'

# IL_Damsel, the Imperial Legion's Rescue Dandsa (Morrowind.esm): from the save ilunibi_mouth out of Ilunibi, on foot
# past Gnaar Mok to Abernanit, Dandsa asked and walked out with her. Its places: Abernanit's door in (287920, cell -7,2,
# map vf0427: the first of the cell's rows in the image's world directory) to -284.9 255.5 601.1 of the room, its door
# out (287976, local -112 64 152) to -52421.7 23029.7 89.8 of the cell; Dandsa (268765) and two of the cave's Daedra
# worshippers, Fight 90 (Balis Sari beside her, Alonisea Varys on the way); the open world's locals the global less the
# cell's centre, over 4, the room's the master over 4
DANDSA = 'quests/guilds/dandsa_out_of_abernanit'
DANDSA_STEPS = 318  # tools/macro_library.py expands it to that many steps (each until's body once)
DANDSA_REF, ABERNANIT_IN, ABERNANIT_OUT = 268765, 287920, 287976
ABERNANIT, ABERNANIT_EXT = 'ri6d9b91bc17', 'vf0427'
WORSHIPPERS = {268766: 'balis sari', 268767: 'alonisea varys'}
PLACES[DANDSA_REF] = ('person', 'dandsa', ABERNANIT, None, None, '-377 -1113 107', None)
PLACES[ABERNANIT_OUT] = ('door', 'ex_cave_door_01', ABERNANIT, None, None, '-112 64 152', None)
PLACES[ABERNANIT_IN] = ('door', 'ex_cave_door_01', ABERNANIT_EXT, '-7,2', 'Bitter Coast Region', '198 590 27',
                        '-52455 22840 108')
ROOMS[ABERNANIT] = 'Abernanit'
BEHIND[ABERNANIT_IN] = (ABERNANIT, 'map %s, Interior, cell "Abernanit", local -71 64 150, facing E' % ABERNANIT)
BEHIND[ABERNANIT_OUT] = (ABERNANIT_EXT, 'map %s, Exterior, cell -7,2 (Bitter Coast Region), local 207 637 22, global '
                                        '-52422 23030 90, facing N' % ABERNANIT_EXT)
DANDSA_50 = 'Dandsa follows me out of Abernanit (the model\'s words).'
DANDSA_70 = 'Dandsa is out of Abernanit (the model\'s words).'
# her topic (INFO 20630731799031343, the Choice), its first row (31929212771069814158: AIFollow, Journal 50; no
# Goodbye), the goodbye; outside, her greeting's goodbye
DANDSA_TALKS = (
    ('travel together', 7401, []),
    ('travel together', 7402, a2_4('IL_Damsel', 50, DANDSA_50)),
    (None, -1, []),
    (None, -1, []),
)


class DandsaRun(MadeRun):
    """MadeRun from the save ilunibi_mouth to Abernanit (Morrowind.esm, dandsaScript): the worshippers fight the player
    on the walk to Dandsa (dbg fightallhostiles takes them on), her travel together and its first row (she follows:
    FOLLOWS False, she never does), the walk back with her (her reads by the console: health 60, distance 40, package
    3 while she follows: PACKAGE another), the door out with her: "comes along" (LEFT: left behind there) and her script
    run outside, Journal 70 and her ForceGreeting (GREETS False: no window)."""

    def __init__(self, follows=True, greets=True, left=False, package=3, **kw):
        kw.setdefault('talks', DANDSA_TALKS)
        kw.setdefault('hostile', (DANDSA_REF,))
        super().__init__(**kw)
        self.follows, self.greets, self.left, self.package = follows, greets, left, package

    def read(self, fn):
        """The console's reads of her (aw_mwconsole.c, aw_mwhost.c)."""
        g = self.game
        if g.get('gone'):
            return ['%s: no such %s here: dandsa' % (fn, 'actor' if fn == 'gethealth' else 'reference')]
        if fn == 'gethealth':
            return ['gethealth -> 60']
        if fn == 'getdistance':
            return ['getdistance -> 40']
        return ['getcurrentaipackage -> %d' % (self.package if g.get('follow') else 0)]

    def command(self, text, n):
        g = self.game
        if text == 'dbg levelup':
            return ['Level 3, level progress 5/10']
        m = re.match(r'^"?dandsa"?->(gethealth|getdistance|getcurrentaipackage)\b', text)
        if m:
            return self.read(m.group(1))
        if text == 'dbg fightallhostiles once':
            g['hostile'] = False
            return ['dbg fightallhostiles: enemy %d: %s (reference %d, npc), 300 units away' % (i, who, ref)
                    for i, (ref, who) in enumerate(sorted(WORSHIPPERS.items()), 1)] + [
                'dbg fightallhostiles: OK: all enemies down after 44.0 s: 2 enemies, 2 killed, 0 failed: 30 swings, '
                '19 hits, 11 misses, 180 health dealt, 41 taken, 4 blocked, 1 heals; once']
        if text == 'dbg autodialogue guided choice:1' and g.get('speaker') == 'Dandsa':
            out = super().command(text, n)
            g['follow'] = self.follows
            return out
        out = super().command(text, n)
        if text == 'dbg interact ref %d walk path' % ABERNANIT_OUT and g.get('follow') and \
                any(x.startswith('interact: done: door used') for x in out):
            g['follow'] = False
            if self.left:
                g['gone'] = True
                return out + ['Followers: dandsa (ref %d), 260 units away: left behind, farther than 200' % DANDSA_REF]
            # dandsaScript outside Abernanit (GetPCCell "Abernanit" 0): Journal 70, AiWander, ForceGreeting
            out = out + ['Followers: dandsa (ref %d), 40 units away: comes along' % DANDSA_REF] + \
                a2_4('IL_Damsel', 70, DANDSA_70)
            if self.greets:
                g['screen'], g['speaker'] = 'dialogue', 'Dandsa'
        return out

    def condition(self, cond, out):
        if cond.startswith(('alive dandsa', 'alive "dandsa"')):
            ok = not self.game.get('gone')
            return ok, 'dandsa: %s' % ('alive (dead count 0)' if ok else 'not alive in this scene')
        return super().condition(cond, out)


class DandsaTests(unittest.TestCase):
    """IL_Damsel as a side entry (quests/guilds/dandsa_out_of_abernanit): from the save ilunibi_mouth out of Ilunibi, on
    foot past Gnaar Mok to Abernanit, its worshippers fought, Dandsa asked (50) and walked out with her, her script
    setting 70 outside and greeting the player, kept over a quicksave."""

    SAVED = {'map': 'rie27652d0e2', 'journal': dict(tql.CavesTests.SAVED['journal']),
             'items': dict(tql.CavesTests.SAVED['items'])}

    def run_dandsa(self, **kw):
        return DandsaRun(quest=DANDSA, total=DANDSA_STEPS, saved=self.SAVED, **kw).log()

    assertFails = tql.LadderTests.assertFails

    def test_the_entry_starts_from_the_mouth_save_and_walks_every_leg(self):
        import macro_library as ml
        e = ml.Library(ROOT).get(DANDSA)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'ilunibi_mouth', 'from': MOUTH})
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (DANDSA + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[DANDSA]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), DANDSA_STEPS)
        texts = [t for _, t in steps]
        # no debug shortcut on the way (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): no teleport, no journal set, no given
        # item, no auto way (which teleports where the walk cannot go on)
        for t in texts:
            self.assertFalse(t.startswith(('dbg tp', 'setjournalindex', 'journal ', 'player->additem', 'dbg give')), t)
            self.assertNotIn(' auto path', t)
        legs = [int(re.search(r'leg (\d+) of 4', t).group(1)) for t in texts if t.startswith('echo ladder caveout:')]
        self.assertEqual(legs, [1, 2, 3, 4])
        # the start's journals are the save's own (what seg_kept_ilunibi_mouth read back before it saved)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ilunibi_mouth.awdbg')
                if t.startswith(('assert map', 'assert journal'))}
        self.assertIn('assert map rie27652d0e2', kept)
        self.assertIn('assert journal A2_2_6thHouse = 10', kept)

    def test_the_escort_passes_played(self):
        v, line = judge(self.run_dandsa())
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 6 legs, 6 without a teleport; '
                               'escorts played: escort (dandsa: 1 leg, came along at 0 doors and map borders, health '
                               'at least 60, at most 40 units off at a leg\'s end)', '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in (1, 2, 3, 4, 5, 7, 8):
            self.assertIn(('dandsa', rung), rungs)
        for rung in (1, 2, 3, 6, 7, 8):
            self.assertIn(('outside', rung), rungs)
        self.assertIn(('damselkept', 9), rungs)
        self.assertEqual([e[:2] for e in v.escorts], [('escort', 'dandsa')])
        arrived = [d for s, r, ok, d in v.report if s == 'outside' and r == 6 and ok]
        self.assertTrue(arrived and 'set after the door by dandsa\'s script' in arrived[0], arrived)

    def test_dandsa_left_behind_at_the_door_fails_her_script(self):
        self.assertFails(self.run_dandsa(left=True), 6, 'outside', 'waitfor journal IL_Damsel = 70',
                         'did dandsa come through the door?')

    def test_no_greeting_outside_fails_the_window(self):
        self.assertFails(self.run_dandsa(greets=False), 3, 'outside', 'waitfor screen dialogue',
                         'no window from the follower\'s ForceGreeting')

    def test_dandsa_not_following_on_the_walk_fails_the_escort(self):
        lines = self.run_dandsa(change={('"dandsa"->getcurrentaipackage', 1): {'out': ['getcurrentaipackage -> 0']}})
        self.assertFails(lines, 2, 'escort', 'dandsa no longer follows the player', 'getcurrentaipackage -> 0')

    def test_her_answer_not_taken_fails_the_talk(self):
        self.assertFails(self.run_dandsa(follows=False), 5, 'dandsa', 'getcurrentaipackage -> 3')

    def test_a_teleported_walk_to_the_cave_fails_the_road(self):
        key = ('dbg goto ref %d run path' % ABERNANIT_IN, 1)
        start = 'goto: start: door ex_cave_door_01, reference %d, base, Exterior cell -7,2 at global -52455 22840 ' \
                '108; by run over the path grid' % ABERNANIT_IN
        done = 'goto: done: reached: ex_cave_door_01 faced, 40 from the eye (use reach 48); at map %s, Exterior, ' \
               'cell -7,2 (Bitter Coast Region), local 198 590 27, global -52455 22840 108, facing N; ' \
               'teleport-assisted; route teleport fallback (the target is in map %s)' % (ABERNANIT_EXT, ABERNANIT_EXT)
        lines = self.run_dandsa(change={key: {'out': [start, done], 'game': {'map': ABERNANIT_EXT}}})
        self.assertFails(lines, 2, 'caveout', 'leg 3')


# MG_EscortScholar2, the Mages Guild's Escort Itermerel (Morrowind.esm): from the save caius_orders (the house of Caius
# Cosades) out to Balmora's streets and over the Odai to the Eight Plates' lower door, Itermerel asked and walked with
# her over the road south to the Halfway Tavern in Pelagiad. Its places: the Eight Plates' lower door in (32812, cell
# -3,-2 on Balmora's own map, whose locals are the global less -20480 -12288, over 4) to -91.8 -289.7 -128 of the room,
# its lower door out (67608, local -64 -80 -32) to -21774.1 -12078.0 619.6 of the cell; Itermerel (377937, on the lower
# floor); the Halfway Tavern's door (3374, cell 0,-7, map vf1017) to 234.3 -261.3 85.6 of the room ri869f3eb4ce; the
# open world's locals the global less the cell's centre, over 4, the rooms' the master over 4
ITERMEREL = 'quests/guilds/itermerel_to_pelagiad'
OPENING = 'quests/main/opening_seyda_to_caius'
ITERMEREL_STEPS = 1094  # tools/macro_library.py expands it to that many steps (each until's body once)
ITERMEREL_REF, PLATES_IN, PLATES_OUT, TAVERN_IN = 377937, 32812, 67608, 3374
PLATES, HALFWAY = 'bmeightplates', 'ri869f3eb4ce'
PLACES[ITERMEREL_REF] = ('person', 'itermerel', PLATES, None, None, '88 -59 -61', None)
PLACES[PLATES_OUT] = ('door', 'in_hlaalu_door', PLATES, None, None, '-64 -80 -32', None)
PLACES[PLATES_IN] = ('door', 'hlaalu_loaddoor_ 02', 'balmora', '-3,-2', 'West Gash Region', '-285 52 159',
                     '-21620 -12082 634')
PLACES[TAVERN_IN] = ('door', 'ex_common_door_01', 'vf1017', '0,-7', 'Ascadian Isles Region', '-429 -696 396',
                     '2380 -56032 1584')
ROOMS[PLATES] = 'Balmora, Eight Plates'
ROOMS[HALFWAY] = 'Pelagiad, Halfway Tavern'
BEHIND[PLATES_IN] = (PLATES, 'map %s, Interior, cell "Balmora, Eight Plates", local -23 -72 -32, facing E' % PLATES)
BEHIND[PLATES_OUT] = ('balmora', 'map balmora, Exterior, cell -3,-2 (West Gash Region), local -324 53 155, global '
                                 '-21774 -12078 620, facing W')
BEHIND[TAVERN_IN] = (HALFWAY, 'map %s, Interior, cell "Pelagiad, Halfway Tavern", local 59 -65 21, facing W' % HALFWAY)
ITERMEREL_50 = 'Itermerel travels with me to Pelagiad (the model\'s words).'
ITERMEREL_70 = 'Itermerel is at the Halfway Tavern (the model\'s words).'
# her topic (INFO 3064612252858131527, the Choice), its first row (12984269792024714940: AiFollowCell, Journal 50; no
# Goodbye), the goodbye
ITERMEREL_TALKS = (
    ('travel together', 7411, []),
    ('travel together', 7412, a2_4('MG_EscortScholar2', 50, ITERMEREL_50)),
    (None, -1, []),
)
# the waypoint save caius_orders (quests/main/opening_seyda_to_caius read it back before it saved)
CAIUS_ORDERS = {'map': 'bmcaius', 'journal': {'A1_1_FindSpymaster': 18, 'A1_2_AntabolisInformant': 1},
                'items': {'gold_001': 287}}


class ItermerelRun(MadeRun):
    """MadeRun from the save caius_orders to Pelagiad (Morrowind.esm, itermerelScript): her travel together and its
    first row (she follows: FOLLOWS False, she never does), the walk with her out of the Eight Plates and over the road
    south, each door used and each map border walked over taking her along ("comes along"; LEFT: the crossing, counted
    from 1 from her follow on, where she is left behind and out of the scene after), the walks by walk path over the
    open world's borders as the run does (the engine's AW_InteractFarWay: a walk, a run or auto outdoors), her reads by
    the console (health 120, distance 90, package 3 while she follows: PACKAGE another), and in the Halfway Tavern her
    script's Journal 70 (ARRIVES False: it never runs)."""

    def __init__(self, follows=True, arrives=True, left=None, package=3, **kw):
        kw.setdefault('talks', ITERMEREL_TALKS)
        kw.setdefault('saved', CAIUS_ORDERS)
        super().__init__(**kw)
        self.follows, self.arrives, self.left, self.package = follows, arrives, left, package
        self.passed, self.depth = 0, 0

    def carried(self, out):
        """Her line after each door used and each map border walked over (aw_ambient.c AW_AmbientFollowersOf), while
        she follows."""
        g, res = self.game, []
        for x in out:
            res.append(x)
            if not g.get('follow') or not (x.startswith('interact: done: door used') or ql.BORDER.match(x)):
                continue
            self.passed += 1
            if self.passed == self.left:
                g['gone'], g['follow'] = True, False
                res.append('Followers: itermerel (ref %d), 260 units away: left behind, farther than 200' % ITERMEREL_REF)
            else:
                res.append('Followers: itermerel (ref %d), 40 units away: comes along' % ITERMEREL_REF)
        return res

    def read(self, fn):
        """The console's reads of her (aw_mwconsole.c, aw_mwhost.c)."""
        g = self.game
        if g.get('gone'):
            return ['%s: no such %s here: itermerel' % (fn, 'actor' if fn == 'gethealth' else 'reference')]
        if fn == 'gethealth':
            return ['gethealth -> 120']
        if fn == 'getdistance':
            return ['getdistance -> 90']
        return ['getcurrentaipackage -> %d' % (self.package if g.get('follow') else 0)]

    def command(self, text, n):
        self.depth += 1
        try:
            out = self.escorted(text, n)
        finally:
            self.depth -= 1
        if self.depth:
            return out
        out, g = self.carried(out), self.game
        if text == 'dbg interact ref %d walk path' % TAVERN_IN and g.get('follow') and \
                any(x.startswith('interact: done: door used') for x in out):
            # itermerelScript in the Halfway Tavern (GetPCCell 1, two seconds on): Journal 70, AiWander; no ForceGreeting
            g['follow'] = False
            if self.arrives:
                out = out + a2_4('MG_EscortScholar2', 70, ITERMEREL_70)
        return out

    def escorted(self, text, n):
        g = self.game
        if text == 'dbg levelup':
            return ['Level 1, level progress 2/10']
        m = re.match(r'^"?itermerel"?->(gethealth|getdistance|getcurrentaipackage)\b', text)
        if m:
            return self.read(m.group(1))
        if text == 'dbg autodialogue guided choice:1' and g.get('speaker') == 'Itermerel':
            out = super().command(text, n)
            g['follow'] = self.follows
            return out
        m = WALKED.match(text)
        if m and PLACES[int(m.group(2))][3] and PLACES[int(m.group(2))][2] != g['map'] and outdoors(g['map']):
            # a walk over the open world's map borders: the engine's handoff as for the run (aw_interact.c cross_frame)
            return [x.replace('; by run over', '; by walk over') for x in self.ran(m.group(1) + ' auto path',
                                                                                  int(m.group(2)), n)]
        return super().command(text, n)

    def condition(self, cond, out):
        if cond.startswith(('alive itermerel', 'alive "itermerel"')):
            ok = not self.game.get('gone')
            return ok, 'itermerel: %s' % ('alive (dead count 0)' if ok else 'not alive in this scene')
        return super().condition(cond, out)


class ItermerelTests(unittest.TestCase):
    """MG_EscortScholar2 as a guild entry (quests/guilds/itermerel_to_pelagiad): from the save caius_orders over the
    Odai to the Eight Plates, Itermerel asked (50) and walked with her over the road south to the Halfway Tavern in
    Pelagiad, her script setting 70 there, kept over a quicksave."""

    def run_itermerel(self, **kw):
        return ItermerelRun(quest=ITERMEREL, total=ITERMEREL_STEPS, **kw).log()

    assertFails = tql.LadderTests.assertFails

    def test_the_entry_starts_from_the_caius_orders_save_and_walks_every_leg(self):
        import macro_library as ml
        e = ml.Library(ROOT).get(ITERMEREL)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'caius_orders', 'from': OPENING})
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ITERMEREL + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[ITERMEREL]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), ITERMEREL_STEPS)
        texts = [t for _, t in steps]
        # no debug shortcut on the way (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): no teleport, no journal set, no given
        # item, no auto way (which teleports where the walk cannot go on)
        for t in texts:
            self.assertFalse(t.startswith(('dbg tp', 'setjournalindex', 'journal ', 'player->additem', 'dbg give')), t)
            self.assertNotIn(' auto path', t)
        legs = [int(re.search(r'leg (\d+) of 7', t).group(1)) for t in texts if t.startswith('echo ladder escort:')]
        self.assertEqual(legs, [1, 2, 3, 4, 5, 6, 7])
        # the escort walks every step with her: a follower keeps the walking pace and a door or a map border takes it
        # along only near (aw_ambient.h AW_FOLLOWER_RANGE), so no run once she follows
        first = texts.index(next(t for t in texts if t.startswith('echo ladder escort: leg 1 of 7')))
        last = texts.index(next(t for t in texts if t.startswith('echo ladder tavern:')))
        moves = [t for t in texts[first:last] if t.startswith(('dbg goto ref ', 'dbg goto point ', 'dbg interact '))]
        self.assertTrue(moves)
        for t in moves:
            self.assertTrue(t.endswith(' walk path'), t)
        # her reads at each of the seven legs' ends
        self.assertEqual(sum(1 for t in texts[first:last] if t == '"itermerel"->getcurrentaipackage'), 7)
        # the start's journals are the save's own (what the opening read back before it saved)
        kept = {t for _, t in script_lines(ROOT / 'tests' / 'macros' / (OPENING + '.awdbg'))
                if t.startswith(('assert map', 'assert journal'))}
        self.assertIn('assert map bmcaius', kept)
        self.assertIn('assert journal A1_1_FindSpymaster = 18', kept)

    def test_the_escort_passes_played(self):
        v, line = judge(self.run_itermerel())
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 10 legs, 10 without a teleport; '
                               'escorts played: escort (itermerel: 7 legs, came along at 5 doors and map borders, '
                               'health at least 120, at most 90 units off at a leg\'s end)', '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in (1, 2, 3, 4, 5, 7, 8):
            self.assertIn(('itermerel', rung), rungs)
        for rung in (1, 2, 6, 7, 8):
            self.assertIn(('tavern', rung), rungs)
        self.assertNotIn(('tavern', 3), {(s, r) for s, r, _, _ in v.report})
        self.assertIn(('scholarkept', 9), rungs)
        self.assertEqual([e[:4] for e in v.escorts], [('escort', 'itermerel', 7, 5)])
        arrived = [d for s, r, ok, d in v.report if s == 'tavern' and r == 6 and ok]
        self.assertTrue(arrived and 'set after the door by itermerel\'s script' in arrived[0], arrived)

    def test_itermerel_left_behind_at_a_map_border_fails_the_escort(self):
        # the crossings from her follow on: the Eight Plates' door (1), the borders into vf0940 (2) and vf0939 (3)
        self.assertFails(self.run_itermerel(left=3), 2, 'escort', 'itermerel did not come along on leg 4',
                         'left behind')

    def test_itermerel_left_behind_at_the_tavern_door_fails_her_script(self):
        self.assertFails(self.run_itermerel(left=6), 6, 'tavern', 'waitfor journal MG_EscortScholar2 = 70',
                         'did itermerel come through the door?')

    def test_her_script_not_run_in_the_tavern_fails_the_arrival(self):
        self.assertFails(self.run_itermerel(arrives=False), 6, 'tavern', 'waitfor journal MG_EscortScholar2 = 70')

    def test_itermerel_not_following_on_the_walk_fails_the_escort(self):
        lines = self.run_itermerel(change={('"itermerel"->getcurrentaipackage', 1): {
            'out': ['getcurrentaipackage -> 0']}})
        self.assertFails(lines, 2, 'escort', 'itermerel no longer follows the player', 'getcurrentaipackage -> 0')

    def test_her_answer_not_taken_fails_the_talk(self):
        self.assertFails(self.run_itermerel(follows=False), 5, 'itermerel', 'getcurrentaipackage -> 3')

    def test_a_teleported_leg_of_the_escort_fails_the_road(self):
        key = ('dbg goto ref 363253 walk path', 1)
        start = 'goto: start: activator active_sign_balmora_01, reference 363253, base, Exterior cell -1,-3 at global ' \
                '-7137 -18972 971; by walk over the path grid'
        done = 'goto: done: reached: active_sign_balmora_01 faced, 40 from the eye (use reach 48); at map vf0940, ' \
               'Exterior, cell -1,-3 (West Gash Region), local -760 376 242, global -7137 -18972 971, facing N; ' \
               'teleport-assisted; route teleport fallback (the target is in map vf0940)'
        lines = self.run_itermerel(change={key: {'out': [start, done], 'game': {'map': 'vf0940'}}})
        self.assertFails(lines, 2, 'escort', 'leg 3')


class EscortRowsTests(unittest.TestCase):
    """The verdict's rows outside the main quest (whose own are held to its chart, tests/test_quest_ladder_hortator.py)
    and the Tribunal main quest (whose own are held to TRIBUNAL_CHART, tests/test_quest_ladder_tribunal.py
    TribunalChartTests) each cover a row of the escort table (config/escort-table.json, read from the masters): its quest is one the
    stages' journals name, the entry lies under that row's quest line, and every index a stage waits for is one that
    row's answers or its follower's script set."""

    def test_every_other_row_covers_an_escort_row_and_sets_only_its_indexes(self):
        import json
        table = json.loads((ROOT / 'config' / 'escort-table.json').read_text(encoding='utf-8'))
        others = [n for n in ql.QUESTS if not n.startswith(('quests/main/', 'quests/tribunal/'))]
        self.assertIn(DANDSA, others)
        self.assertIn(ITERMEREL, others)
        for name in others:
            self.assertTrue((ROOT / 'tests' / 'macros' / (name + '.awdbg')).is_file(), name)
            sets = {s['journal'] for s in ql.QUESTS[name]['stages'] if s.get('journal')}
            self.assertTrue(sets, '%s: no stage waits for a journal index' % name)
            quests = {q.lower() for q, _ in sets}
            rows = [r for r in table['rows'] if r['quest'].lower() in quests]
            self.assertTrue(rows, '%s covers no row of the escort table' % name)
            self.assertEqual({r['line'] for r in rows}, {name.split('/')[1]}, name)
            known = {(j['id'].lower(), ix) for r in rows for j in r['journals'] for ix in j['sets']} | {
                (s['journal'].lower(), s['stage']) for r in rows for s in (r.get('actor_script') or {}).get(
                    'journal_sets', ())}
            for q, ix in sets:
                self.assertIn((q.lower(), ix), known, '%s: %s %d' % (name, q, ix))


if __name__ == '__main__':
    unittest.main()
