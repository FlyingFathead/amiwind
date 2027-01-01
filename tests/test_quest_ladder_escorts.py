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
import test_quest_ladder_telvanni as tqt  # noqa: E402  (its test cases reached as tqt.NAME, never imported)
from test_quest_ladder import (BEHIND, MadeRun, PLACES, ROOMS, ROOT, a2_4, chain_lines, judge,  # noqa: E402
                               ql, script_lines)
from quest_ladder_data import died  # noqa: E402

MOUTH = 'quests/main/from_raesa_report_to_ilunibi_mouth'

# IL_Damsel, the Imperial Legion's Rescue Dandsa (Morrowind.esm): from the save ilunibi_mouth out of Ilunibi, on foot
# past Gnaar Mok to Abernanit, Dandsa asked and walked out with her. Its places: Abernanit's door in (287920, cell -7,2,
# map vf0427: the first of the cell's rows in the image's world directory) to -284.9 255.5 601.1 of the room, its door
# out (287976, local -112 64 152) to -52421.7 23029.7 89.8 of the cell; Dandsa (268765) and two of the cave's Daedra
# worshippers, Fight 90 (Balis Sari beside her, Alonisea Varys on the way); the open world's locals the global less the
# cell's centre, over 4, the room's the master over 4
DANDSA = 'quests/guilds/dandsa_out_of_abernanit'
DANDSA_STEPS = 396  # tools/macro_library.py expands it to that many steps (each until's body once)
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
ITERMEREL_STEPS = 1169  # tools/macro_library.py expands it to that many steps (each until's body once)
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
    from 1 from her follow on, where she is left behind and out of the scene after), her reads by the console (health 120, distance 90, package 3 while she follows: PACKAGE another), and in the Halfway Tavern her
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


# IL_RescuePilgrim, the Imperial Legion's Rescue Madura Seran (Morrowind.esm): from the save zainsubani (the Ald Skar
# Inn) out to Ald-ruhn's silt strider, its ride to Gnisis (cell -11,10, the open world's map vf0133), on foot north to
# Aidanat Camp (cell -11,14, map vf0146), Madura Seran asked in Abassel's yurt, her captors fought (her answer sets
# them on the player: Abassel in the yurt, Rawia and Kund outside), and walked with her over the map border to Ald
# Velothi (cell -11,15, map vf0147) and into the outpost. Its places: the yurt's door in (268213) to -10.4 -79.3 0 of
# the yurt, its door out (276699, at the yurt's origin) to -88101.1 118886.7 1695.0 of the cell; the outpost's door in
# (59955) to 770.8 -539.0 -10.1 of the room rie4371edf61; the open world's locals the global less the cell's centre,
# over 4, the rooms' the master over 4
PILGRIM = 'quests/guilds/pilgrim_to_ald_velothi'
ZAINSUBANI = 'quests/main/from_caius_report_to_zainsubani'
PILGRIM_STEPS = 1097  # tools/macro_library.py expands it to that many steps (each until's body once)
MADURA_REF, ABASSEL_REF, YURT_IN, YURT_OUT, OUTPOST_IN = 276697, 276698, 268213, 276699, 59955
YURT, YURT_EXT, OUTPOST, OUTPOST_EXT = 'ri591f15a1fa', 'vf0146', 'rie4371edf61', 'vf0147'
CAPTORS = {268210: 'rawia ashirbibi', 268211: 'kund assarnibani'}
PLACES[MADURA_REF] = ('person', 'madura seran', YURT, None, None, '-1 41 -26', None)
PLACES[ABASSEL_REF] = ('person', 'abassel asserbassalit', YURT, None, None, '25 -2 -22', None)
PLACES[YURT_OUT] = ('door', 'in_ashl_door_02', YURT, None, None, '0 0 0', None)
PLACES[YURT_IN] = ('door', 'ex_ashl_door_02', YURT_EXT, '-11,14', 'West Gash Region', '-430 27 419',
                   '-87737 118892 1677')
PLACES[OUTPOST_IN] = ('door', 'ex_redoran_hut_01_a', OUTPOST_EXT, '-11,15', 'West Gash Region', '489 -687 366',
                      '-84060 124229 1464')
ROOMS[YURT] = "Aidanat Camp, Abassel's Yurt"
ROOMS[OUTPOST] = 'Ald Velothi, Outpost'
BEHIND[YURT_IN] = (YURT, 'map %s, Interior, cell "Aidanat Camp, Abassel\'s Yurt", local -3 -20 0, facing N' % YURT)
BEHIND[YURT_OUT] = (YURT_EXT, 'map %s, Exterior, cell -11,14 (West Gash Region), local -521 26 424, global -88101 '
                              '118887 1695, facing W' % YURT_EXT)
BEHIND[OUTPOST_IN] = (OUTPOST, 'map %s, Interior, cell "Ald Velothi, Outpost", local 193 -135 -3, facing N' % OUTPOST)
# the waypoint save zainsubani (quests/main/from_caius_report_to_zainsubani read it back before it saved)
ZAINSUBANI_SAVED = {'map': tql.UrshilakuTests.SAVED['map'], 'journal': dict(tql.UrshilakuTests.SAVED['journal']),
                    'items': dict(tql.UrshilakuTests.SAVED['items'])}
MADURA_50 = 'Madura Seran travels with me to Ald Velothi (the model\'s words).'
MADURA_70 = 'Madura Seran is safe in Ald Velothi (the model\'s words).'
# her topic (INFO 18759323652624525743, the Choice), its first row (478057122101314892: Journal 50, AiFollowCell, her
# captors' SetFight 100 and StartCombat; no Goodbye), the goodbye; in the outpost, her greeting's goodbye
PILGRIM_TALKS = (
    ('travel together', 7421, []),
    ('travel together', 7422, a2_4('IL_RescuePilgrim', 50, MADURA_50)),
    (None, -1, []),
    (None, -1, []),
)


class PilgrimRun(tql.ZainsubaniRun):
    """StriderRun from the save zainsubani to Ald Velothi (Morrowind.esm, MaduraFollow): Navam Veran's ride to Gnisis,
    the road north to Aidanat Camp over the open world's map borders, her travel together and its first row (she
    follows: FOLLOWS False, she never does; Abassel attacks in the yurt), Abassel fought, the yurt's door out with her
    (the two captors outside attack: CAPTORS False, they never do) and they fought, the walk with her over the map
    border into cell -11,15, each door used and each map border walked over taking her along ("comes along"; LEFT: the
    crossing, counted from 1 from her follow on, where she is left behind and out of the scene after), her reads by
    the console (health 80, distance 70, package 3 while she follows: PACKAGE another), and in the outpost her script's
    Journal 70 (ARRIVES False: it never runs) and ForceGreeting (GREETS False: no window). DEAD: the captors the fights
    left dead, by reference, each killed by the player (OTHERS: the references another hand killed: died)."""

    def __init__(self, follows=True, arrives=True, greets=True, captors=True, left=None, package=3, others=(), **kw):
        kw.setdefault('talks', PILGRIM_TALKS)
        kw.setdefault('saved', ZAINSUBANI_SAVED)
        super().__init__(**kw)
        self.others = set(others)
        self.follows, self.arrives, self.greets, self.captors = follows, arrives, greets, captors
        self.left, self.package = left, package
        self.passed, self.depth, self.dead = 0, 0, set()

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
                res.append('Followers: madura seran (ref %d), 260 units away: left behind, farther than 200' % MADURA_REF)
            else:
                res.append('Followers: madura seran (ref %d), 40 units away: comes along' % MADURA_REF)
        return res

    def read(self, fn):
        """The console's reads of her (aw_mwconsole.c, aw_mwhost.c)."""
        g = self.game
        if g.get('gone'):
            return ['%s: no such %s here: madura seran' % (fn, 'actor' if fn == 'gethealth' else 'reference')]
        if fn == 'gethealth':
            return ['gethealth -> 80']
        if fn == 'getdistance':
            return ['getdistance -> 70']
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
        used = any(x.startswith('interact: done: door used') for x in out)
        if text == 'dbg interact ref %d walk path' % YURT_OUT and used and g.get('follow'):
            # the two captors outside, SetFight 100 and StartCombat Player by her answer: they attack on sight
            g['hostile'] = self.captors
        if text == 'dbg interact ref %d walk path' % OUTPOST_IN and used and g.get('follow'):
            # MaduraFollow in the outpost (GetPCCell "Ald Velothi, Outpost"): Journal 70, AiWander, ForceGreeting
            g['follow'] = False
            if self.arrives:
                out = out + a2_4('IL_RescuePilgrim', 70, MADURA_70)
                if self.greets:
                    g['screen'], g['speaker'] = 'dialogue', 'Madura Seran'
        return out

    def escorted(self, text, n):
        g = self.game
        m = re.match(r'^"?madura seran"?->(gethealth|getdistance|getcurrentaipackage)\b', text)
        if m:
            return self.read(m.group(1))
        if text == 'dbg autodialogue guided choice:1' and g.get('speaker') == 'Madura Seran':
            out = super().command(text, n)
            g['follow'] = self.follows
            g['hostile'] = True    # Abassel, in the yurt: SetFight 100, StartCombat Player
            return out
        if text == 'dbg fightallhostiles once' and g.get('hostile'):
            g['hostile'] = False
            foes = [(ABASSEL_REF, 'abassel asserbassalit')] if g['map'] == YURT else sorted(CAPTORS.items())
            self.dead |= {r for r, _ in foes}
            return ['dbg fightallhostiles: enemy %d: %s (reference %d, npc), 140 units away' % (i, who, ref)
                    for i, (ref, who) in enumerate(foes, 1)] + [
                x for ref, who in foes for x in died(who, ref, 'other' if ref in self.others else 'player')] + [
                'dbg fightallhostiles: OK: all enemies down after 38.0 s: %d %s, %d killed, 0 failed: 26 swings, 17 '
                'hits, 9 misses, 150 health dealt, 35 taken, 3 blocked, 1 heals; once' % (
                    len(foes), 'enemy' if len(foes) == 1 else 'enemies', len(foes))]
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' timeout [0-9.]+$', '', cond)
        if c.startswith(('alive madura seran', 'alive "madura seran"')):
            ok = not self.game.get('gone')
            return ok, 'madura seran: %s' % ('alive (dead count 0)' if ok else 'not alive in this scene')
        if c.startswith('dead '):
            who = c[5:].strip('"')
            ok = any(name == who for ref, name in list(CAPTORS.items()) + [(ABASSEL_REF, 'abassel asserbassalit')]
                     if ref in self.dead)
            return ok, '%s: %s' % (who, 'dead (dead count 1)' if ok else 'alive (dead count 0)')
        return super().condition(cond, out)


class PilgrimTests(unittest.TestCase):
    """IL_RescuePilgrim as a guild entry (quests/guilds/pilgrim_to_ald_velothi): from the save zainsubani by Ald-ruhn's
    silt strider to Gnisis and on foot to Aidanat Camp, Madura Seran asked (50), her captors fought, and walked with
    her to Ald Velothi, her script setting 70 in the outpost and greeting the player, kept over a quicksave."""

    def run_pilgrim(self, **kw):
        return PilgrimRun(quest=PILGRIM, total=PILGRIM_STEPS, **kw).log()

    assertFails = tql.LadderTests.assertFails

    def test_the_entry_starts_from_the_zainsubani_save_and_walks_every_leg(self):
        import macro_library as ml
        e = ml.Library(ROOT).get(PILGRIM)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'zainsubani', 'from': ZAINSUBANI})
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (PILGRIM + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[PILGRIM]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), PILGRIM_STEPS)
        texts = [t for _, t in steps]
        # no debug shortcut on the way (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): no teleport, no journal set, no given
        # item, no auto way (which teleports where the walk cannot go on)
        for t in texts:
            self.assertFalse(t.startswith(('dbg tp', 'setjournalindex', 'journal ', 'player->additem', 'dbg give')), t)
            self.assertNotIn(' auto path', t)
        # the silt strider to Gnisis by Navam Veran's own row, the gold read before and after
        way = [t for t in texts if t.startswith(('dbg travel ride', 'waitfor map vf0', 'player->getitemcount'))]
        self.assertEqual(way, ['waitfor map vf0877 timeout 300', 'player->getitemcount gold_001',
                               'dbg travel ride gnisis', 'waitfor map vf0133 timeout 300',
                               'player->getitemcount gold_001', 'waitfor map vf0146 timeout 300'])
        legs = [int(re.search(r'leg (\d+) of 3', t).group(1)) for t in texts if t.startswith('echo ladder yurtroad:')]
        self.assertEqual(legs, [1, 2, 3])
        # the escort walks every step with her (a follower keeps the walking pace and a door or a map border takes it
        # along only near, aw_ambient.h AW_FOLLOWER_RANGE), so no run once she follows; the fights move nobody
        first = texts.index(next(t for t in texts if t.startswith('echo ladder yurtout: leg 1 of 1')))
        last = texts.index(next(t for t in texts if t.startswith('echo ladder outpost:')))
        moves = [t for t in texts[first:last] if t.startswith(('dbg goto ref ', 'dbg goto point ', 'dbg interact '))]
        self.assertEqual(len(moves), 10, moves)
        for t in moves:
            self.assertTrue(t.endswith(' walk path'), t)
        # her reads after the yurt's door and at the escort's start and end
        self.assertEqual(sum(1 for t in texts[first:last] if t == '"madura seran"->getcurrentaipackage'), 3)
        # the start's journals are the save's own (what seg_kept_zainsubani read back before it saved)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_zainsubani.awdbg')
                if t.startswith(('assert map', 'assert journal'))}
        self.assertIn('assert map ri62eedf6bdd', kept)
        self.assertIn('assert journal A1_11_ZainsubaniInformant = 50', kept)

    def test_the_rescue_passes_played(self):
        v, line = judge(self.run_pilgrim())
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 7 legs, 7 without a teleport; '
                               'fights played: abassel (1 of 1 foes fought), captors (2 of 2 foes fought); services '
                               'used: stridergnisis (Travel to Gnisis, %d gold); escorts played: yurtout (madura seran: '
                               '1 leg, came along at 1 door and map border, health at least 80, at most 70 units off at '
                               'a leg\'s end), escort (madura seran: 1 leg, came along at 1 door and map border, health '
                               'at least 80, at most 70 units off at a leg\'s end)' % tql.stage_fare(PILGRIM,
                                                                                                     'stridergnisis'),
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in (1, 2, 3, 4, 5, 7, 8):
            self.assertIn(('madura', rung), rungs)
        for rung in (1, 2, 3, 6, 7, 8):
            self.assertIn(('outpost', rung), rungs)
        self.assertIn(('pilgrimkept', 9), rungs)
        self.assertEqual([e[:4] for e in v.escorts], [('yurtout', 'madura seran', 1, 1), ('escort', 'madura seran', 1, 1)])
        self.assertEqual(v.fights, [('abassel', 1, 1), ('captors', 2, 2)])
        arrived = [d for s, r, ok, d in v.report if s == 'outpost' and r == 6 and ok]
        self.assertTrue(arrived and 'set after the door by madura seran\'s script' in arrived[0], arrived)

    def test_madura_left_behind_at_the_yurts_door_fails_the_escort(self):
        self.assertFails(self.run_pilgrim(left=1), 2, 'yurtout', 'madura seran')

    def test_madura_left_behind_at_the_map_border_fails_the_escort(self):
        # the crossings from her follow on: the yurt's door (1), the border into vf0147 (2), the outpost's door (3)
        self.assertFails(self.run_pilgrim(left=2), 2, 'escort', 'madura seran')

    def test_madura_left_behind_at_the_outpost_door_fails_her_script(self):
        self.assertFails(self.run_pilgrim(left=3), 6, 'outpost', 'waitfor journal IL_RescuePilgrim = 70',
                         'did madura seran come through the door?')

    def test_her_script_not_run_in_the_outpost_fails_the_arrival(self):
        self.assertFails(self.run_pilgrim(arrives=False), 6, 'outpost', 'waitfor journal IL_RescuePilgrim = 70')

    def test_no_greeting_in_the_outpost_fails_the_window(self):
        self.assertFails(self.run_pilgrim(greets=False), 3, 'outpost', 'waitfor screen dialogue',
                         'no window from the follower\'s ForceGreeting')

    def test_a_captor_dead_by_another_hand_fails_his_fight(self):
        # QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: each captor's death needs the engine's line of the player's own kill of
        # him (dbg events death), by his reference; she follows the player from her answer on, so a death by her hand
        # (or anyone's but the player's) is no fight of his; up to v0.0.76-dev4 the dead read alone passed it
        for ref, stage, who in ((276698, 'abassel', 'abassel asserbassalit'), (268211, 'captors', 'kund assarnibani')):
            lines = self.run_pilgrim(others={ref})
            self.assertIn('Event: Death (id: %s, reference %d)' % (who, ref), lines)
            v, line = judge(lines)
            self.assertTrue(line.startswith('QUEST RESULT FAIL (stage %s, outside the ladder): dead, but not by the '
                                            'player\'s own blow, shot or spell' % stage), '\n'.join(v.lines()))
            self.assertIn('for %s %d' % (who, ref), line)

    def test_the_captors_not_attacking_fails_their_fight(self):
        # a fight stage stands outside the ladder's evidence steps: its failure names the stage and the step
        v, line = judge(self.run_pilgrim(captors=False))
        self.assertEqual(line, 'QUEST RESULT FAIL (stage captors, outside the ladder): step failed: waitfor hostile '
                               'timeout 30 (not true after 30 s (timeout 30 s): no one fights the player)')

    def test_madura_not_following_on_the_walk_fails_the_escort(self):
        lines = self.run_pilgrim(change={('"madura seran"->getcurrentaipackage', 2): {
            'out': ['getcurrentaipackage -> 0']}})
        self.assertFails(lines, 2, 'yurtout', 'madura seran no longer follows the player', 'getcurrentaipackage -> 0')

    def test_her_answer_not_taken_fails_the_talk(self):
        self.assertFails(self.run_pilgrim(follows=False), 5, 'madura', 'getcurrentaipackage -> 3')

    def test_a_teleported_leg_of_the_road_fails_it(self):
        key = ('dbg goto point -88112 118864 1599 run path', 1)
        start = 'goto: start: point -88112 118864 1599, Exterior, global units; by run over the path grid'
        done = 'goto: done: reached: point -88112 118864 1599; at map vf0146, Exterior, cell -11,14 (West Gash ' \
               'Region), local -524 20 400, global -88112 118864 1599, facing N; teleport-assisted; route teleport ' \
               'fallback (the target is in map vf0146)'
        lines = self.run_pilgrim(change={key: {'out': [start, done], 'game': {'map': 'vf0146'}}})
        self.assertFails(lines, 2, 'yurtroad', 'leg 2')


# MG_EscortScholar1, the Mages Guild's Escort Tenyeminwe (Morrowind.esm, tenyeminweFollow): from the named save
# neloth_vote on Sadrith Mora's dock east over the town's map borders (cells 17,4, 18,4 and 18,3: the open world's maps
# vf2332, vf2384 and vf2380) to Dirty Muriel's Cornerclub, Tenyeminwe asked (her first answer sets 30, a stage with no
# journal row: the index alone, no notice), and walked with her back to the shipmaster Gals Arethi, her script setting
# 70. Its places: the Cornerclub's door in (48001) to -256.0 -32.0 211.0 of the room, its door out (270626, local -78
# 28 32) to 152284.1 29872.5 654.7 of cell 18,3; the open world's locals the global less the cell's centre, over 4, the
# room's the master over 4
SCHOLAR = 'quests/guilds/tenyeminwe_to_sadrith_dock'
NELOTH_VOTE = 'quests/main/from_gothren_dead_to_neloth_vote'
SCHOLAR_STEPS = 698  # tools/macro_library.py expands it to that many steps (each until's body once)
TENYEMINWE_REF, MURIEL_IN, MURIEL_OUT, GALS = 377941, 48001, 270626, 262172
MURIEL, MURIEL_EXT, DOCK = 'ri364ab30d00', 'vf2380', 'vf2332'
PLACES[TENYEMINWE_REF] = ('person', 'tenyeminwe', MURIEL, None, None, '-64 -69 35', None)
PLACES[MURIEL_OUT] = ('door', 'in_c_door_wood_square', MURIEL, None, None, '-78 28 32', None)
PLACES[MURIEL_IN] = ('door', 'ex_common_door_01', MURIEL_EXT, '18,3', "Azura's Coast Region", '212 280 166',
                     '152399 29791 666')
ROOMS[MURIEL] = "Sadrith Mora, Dirty Muriel's Cornerclub"
BEHIND[MURIEL_IN] = (MURIEL, 'map %s, Interior, cell "Sadrith Mora, Dirty Muriel\'s Cornerclub", local -64 -8 53, '
                             'facing S' % MURIEL)
BEHIND[MURIEL_OUT] = (MURIEL_EXT, 'map %s, Exterior, cell 18,3 (Azura\'s Coast Region), local 183 300 164, global '
                                  '152284 29873 655, facing NW' % MURIEL_EXT)
TENYEMINWE_70 = 'Tenyeminwe is safe at Sadrith Mora\'s docks (the model\'s words).'
# her topic (INFO 1651129701143646435, the Choice), its first row (74518841203442282: AiFollow, Journal 30, a stage with
# no journal row: the engine's index set alone, JOURNAL-NO-ROW-NOTICE-76; no Goodbye), the goodbye
SCHOLAR_SET_30 = ['Event: Journal index set (id: MG_EscortScholar1, index 30, was 0)']
SCHOLAR_TALKS = (
    ('travel together', 7451, []),
    ('travel together', 7452, SCHOLAR_SET_30),
    (None, -1, []),
)


class FollowerEscort:
    """The follower's part of an escort's run, over the run model of the save it starts from (the class that mixes it in
    names the follower: WHO, REF, QUEST, FIRST, the answer's journal lines FIRST_SET, LAST, LAST_TEXT, the topic read's
    LABEL, TALKS, the console's HEALTH and DISTANCE): the follower's travel together known before it is asked (dbg
    savecheck list: TOPIC False, not known), its first row (the follower follows: FOLLOWS False, never does), each door
    used and each map border walked over taking the follower along ("comes along"; LEFT: the crossing, counted from 1
    from the follow on, where the follower is left behind and out of the scene after), the reads by the console (package
    3 while following: PACKAGE another), and the follower's script's last stage where the class's arrival puts it
    (ARRIVES False: it never runs)."""

    WHO = REF = QUEST = FIRST = LAST = LAST_TEXT = LABEL = None
    FIRST_SET = TALKS = ()
    HEALTH, DISTANCE = 80, 70

    def follower(self, follows, arrives, topic, left, package):
        self.follows, self.arrives, self.topic, self.left, self.package = follows, arrives, topic, left, package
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
                res.append('Followers: %s (ref %d), 260 units away: left behind, farther than 200' % (self.WHO,
                                                                                                      self.REF))
            else:
                res.append('Followers: %s (ref %d), 40 units away: comes along' % (self.WHO, self.REF))
        return res

    def read(self, fn):
        """The console's reads of her (aw_mwconsole.c, aw_mwhost.c)."""
        g = self.game
        if g.get('gone'):
            return ['%s: no such %s here: %s' % (fn, 'actor' if fn == 'gethealth' else 'reference', self.WHO)]
        if fn == 'gethealth':
            return ['gethealth -> %d' % self.HEALTH]
        if fn == 'getdistance':
            return ['getdistance -> %d' % self.DISTANCE]
        return ['getcurrentaipackage -> %d' % (self.package if g.get('follow') else 0)]

    def command(self, text, n):
        self.depth += 1
        try:
            out = self.follower_step(text, n)
        finally:
            self.depth -= 1
        if self.depth:
            return out
        return self.arrival(text, self.carried(out))

    def arrival(self, text, out):
        """The follower's script's last stage after the step TEXT (its lines OUT), where the class puts it."""
        return out

    def follower_step(self, text, n):
        g = self.game
        m = re.match(r'^"?%s"?->(gethealth|getdistance|getcurrentaipackage)\b' % re.escape(self.WHO), text)
        if m:
            return self.read(m.group(1))
        if text == 'dbg savecheck list %s globals' % self.LABEL:
            # the interpreter's known topics (aw_mwhost.c, what 3: "topic:NAME", known=1), among the globals part
            rows = ['sc|globals|global:pcrace|v=3'] + (['sc|globals|topic:travel together|known=1'] if self.topic
                                                     else []) + ['sc|globals|topic:little secret|known=1']
            return ['dbg savecheck list %s: begin' % self.LABEL] + rows + [
                'dbg savecheck list %s: end, %d entries' % (self.LABEL, len(rows))]
        if text == 'dbg autodialogue guided choice:1' and g.get('speaker', '').casefold() == self.WHO:
            out = super().command(text, n)
            g['follow'] = self.follows
            return out
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' timeout [0-9.]+$', '', cond)
        if c in ('alive %s' % self.WHO, 'alive "%s"' % self.WHO):
            ok = not self.game.get('gone')
            return ok, '%s: %s' % (self.WHO, 'alive (dead count 0)' if ok else 'not alive in this scene')
        return super().condition(cond, out)


class DockEscortRun(FollowerEscort, tqt.TheranaVoteRun):
    """FollowerEscort over TheranaVoteRun from the save neloth_vote (its start, seg_from_neloth_vote) to a follower in
    Sadrith Mora and back to the dock: the road's points over the town's map borders (the shared walk, CELL_MAPS), the
    follower's reads (health 80, distance 70) and her script's last stage on the walk to Gals Arethi. NOTICE: as an
    engine without the fix of JOURNAL-NO-ROW-NOTICE-76 shows a stage with no journal row, with the journal-updated
    notice and a dated entry."""

    def __init__(self, follows=True, arrives=True, topic=True, notice=False, left=None, package=3, **kw):
        talks = self.TALKS
        if notice:
            talks = tuple((t, i, a2_4(self.QUEST, self.FIRST, '') if out is self.FIRST_SET else out)
                          for t, i, out in self.TALKS)
        kw.setdefault('talks', talks)
        kw.setdefault('saved', tqt.TheranaVoteTests.SAVED)
        super().__init__(**kw)
        self.follower(follows, arrives, topic, left, package)

    def arrival(self, text, out):
        g = self.game
        if text == 'dbg goto ref %d walk path' % GALS and g.get('follow') and self.arrives:
            # her script on the dock, within 600 of Gals Arethi (or at her follow's end on the way): AiWander, Journal,
            # Say; no ForceGreeting
            g['follow'] = False
            out = out + a2_4(self.QUEST, self.LAST, self.LAST_TEXT)
        return out


class ScholarRun(DockEscortRun):
    """DockEscortRun to Dirty Muriel's Cornerclub (Morrowind.esm, tenyeminweFollow): Tenyeminwe's first answer sets 30
    alone (no journal row), her script 70."""

    WHO, REF, QUEST, FIRST, LAST, LAST_TEXT = 'tenyeminwe', TENYEMINWE_REF, 'MG_EscortScholar1', 30, 70, TENYEMINWE_70
    LABEL, FIRST_SET, TALKS = 'scholar-topic', SCHOLAR_SET_30, SCHOLAR_TALKS


class ScholarTests(unittest.TestCase):
    """MG_EscortScholar1 as a guild entry (quests/guilds/tenyeminwe_to_sadrith_dock): from the save neloth_vote on
    Sadrith Mora's dock east over the town to Dirty Muriel's Cornerclub, Tenyeminwe asked (her topic read known first;
    30 set alone, with no journal notice: JOURNAL-NO-ROW-NOTICE-76), walked with her back over both map borders to Gals
    Arethi, her script setting 70, kept over a quicksave."""

    def run_scholar(self, **kw):
        return ScholarRun(quest=SCHOLAR, total=SCHOLAR_STEPS, **kw).log()

    assertFails = tql.LadderTests.assertFails

    def test_the_entry_starts_from_the_neloth_vote_save_and_walks_every_leg(self):
        import macro_library as ml
        e = ml.Library(ROOT).get(SCHOLAR)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'neloth_vote', 'from': NELOTH_VOTE,
                                                'file': True})
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (SCHOLAR + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[SCHOLAR]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), SCHOLAR_STEPS)
        texts = [t for _, t in steps]
        # no debug shortcut on the way (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): no teleport, no journal set, no given
        # item, no auto way (which teleports where the walk cannot go on)
        for t in texts:
            self.assertFalse(t.startswith(('dbg tp', 'setjournalindex', 'journal ', 'player->additem', 'dbg give')), t)
            self.assertNotIn(' auto path', t)
        # the topic first: read known before it is asked
        ask = texts.index('dbg autodialogue guided topic:travel_together')
        self.assertEqual(texts[ask - 2:ask], ['dbg savecheck list scholar-topic globals',
                                              'waitfor line "topic:travel together" timeout 60'])
        self.assertIn('waitfor journal MG_EscortScholar1 = 30 timeout 10', texts)
        # the escort walks every step with her (a follower keeps the walking pace and a door or a map border takes it
        # along only near, aw_ambient.h AW_FOLLOWER_RANGE), so no run once she follows
        first = texts.index(next(t for t in texts if t.startswith('echo ladder escort: leg 1 of 2')))
        last = texts.index(next(t for t in texts if t.startswith('echo ladder scholarkept:')))
        moves = [t for t in texts[first:last] if t.startswith(('dbg goto ref ', 'dbg goto point ', 'dbg interact '))]
        self.assertEqual(len(moves), 28, moves)
        for t in moves:
            self.assertTrue(t.endswith(' walk path'), t)
        # her reads after the door out, at the escort's second leg's end and before the walk to Gals Arethi
        self.assertEqual(sum(1 for t in texts[first:last] if t == '"tenyeminwe"->getcurrentaipackage'), 3)

    def test_the_escort_passes_played(self):
        v, line = judge(self.run_scholar())
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 4 legs, 4 without a teleport; '
                               'escorts played: escort (tenyeminwe: 2 legs, came along at 3 doors and map borders, '
                               'health at least 80, at most 70 units off at a leg\'s end), docks (tenyeminwe: 1 leg, '
                               'came along at 0 doors and map borders, health at least 80, at most 70 units off at a '
                               'leg\'s end)', '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in (1, 2, 3, 4, 5, 6, 7, 8):
            self.assertIn(('tenyeminwe', rung), rungs)
        for rung in (1, 2, 6, 7, 8):
            self.assertIn(('docks', rung), rungs)
        self.assertIn(('scholarkept', 9), rungs)
        said = dict(((s, r), d) for s, r, ok, d in v.report if ok)
        # JOURNAL-NO-ROW-NOTICE-76: 30 set alone, no notice; 70 (a row) with its notice
        self.assertIn('no Journal notice: MG_EscortScholar1 30 has no journal row', said[('tenyeminwe', 8)])
        self.assertIn('Journal index set (id: MG_EscortScholar1, index 30', said[('tenyeminwe', 8)])
        self.assertIn('topic travel together known', said[('tenyeminwe', 6)])
        self.assertTrue(said[('docks', 8)].startswith('Event: Journal notice'), said[('docks', 8)])

    def test_the_notice_of_an_engine_without_the_fix_fails_the_stage(self):
        # the old engine (909c32cab0): 30 raised with the journal-updated notice and a dated entry
        self.assertFails(self.run_scholar(notice=True), 8, 'tenyeminwe',
                         'a Journal notice line for MG_EscortScholar1 30, which has no journal row')

    def test_the_topic_not_known_fails_before_it_is_asked(self):
        # the run stops at the read, before the conversation's first autodialogue step: rung 3 names the read
        self.assertFails(self.run_scholar(topic=False), 3, 'tenyeminwe', 'no "Autodialogue: conversation open" line',
                         'step failed: waitfor line "topic:travel together" timeout 60')

    def test_tenyeminwe_left_behind_at_the_door_fails_the_escort(self):
        self.assertFails(self.run_scholar(left=1), 2, 'escort', 'tenyeminwe')

    def test_tenyeminwe_left_behind_at_a_map_border_fails_the_escort(self):
        # the crossings from her follow on: the door out (1), the border into vf2384 (2), into vf2332 (3)
        self.assertFails(self.run_scholar(left=3), 2, 'escort', 'tenyeminwe')

    def test_her_script_not_run_on_the_dock_fails_the_arrival(self):
        self.assertFails(self.run_scholar(arrives=False), 6, 'docks', 'waitfor journal MG_EscortScholar1 = 70')

    def test_tenyeminwe_not_following_on_the_walk_fails_the_escort(self):
        lines = self.run_scholar(change={('"tenyeminwe"->getcurrentaipackage', 2): {
            'out': ['getcurrentaipackage -> 0']}})
        self.assertFails(lines, 2, 'escort', 'tenyeminwe no longer follows the player', 'getcurrentaipackage -> 0')

    def test_her_answer_not_taken_fails_the_talk(self):
        self.assertFails(self.run_scholar(follows=False), 5, 'tenyeminwe', 'getcurrentaipackage -> 3')

    def teleported(self, x, y, z, mp, cell, local):
        key = ('dbg goto point %d %d %d run path' % (x, y, z), 1)
        start = 'goto: start: point %d %d %d, Exterior, global units; by run over the path grid' % (x, y, z)
        done = 'goto: done: reached: point %d %d %d; at map %s, Exterior, cell %s (Azura\'s Coast Region), local %s, ' \
               'global %d %d %d, facing E; teleport-assisted; route teleport fallback (the target is in map %s)' % (
                   x, y, z, mp, cell, local, x, y, z, mp)
        return self.run_scholar(change={key: {'out': [start, done], 'game': {'map': mp}}})

    def test_a_teleported_leg_of_the_road_fails_it(self):
        # the leg's last point teleported: the leg ends by a teleport
        self.assertFails(self.teleported(152272, 29872, 536, 'vf2380', '18,3', '180 300 134'), 2, 'scholarroad',
                         'leg 1')

    def test_a_teleport_inside_a_leg_is_never_a_played_pass(self):
        # a point over the town's first map border teleported, the leg walked on: the run is an intervention
        v, line = judge(self.teleported(148048, 32912, 438, 'vf2384', '18,4', '-876 -988 110'))
        self.assertTrue(line.startswith('QUEST RESULT INTERVENED (not a played pass): stage scholarroad evidence step 2 '
                                        'by teleport'), line)

# HR_ArobarKidnap, House Redoran's Miner Arobar's Support (Morrowind.esm, nartiseArobarScript): from the named save
# neloth_vote on Sadrith Mora's dock east up over the town's map border (cells 17,4 and 18,4: the open world's maps vf2332
# and vf2384) and the root bridge to Tel Naga's Great Hall by its upper door, Nartise Arobar asked (her first answer sets
# 50, with its journal row and notice), and walked with her back to the shipmaster Gals Arethi, her script setting 70.
# Its places: the hall's upper door in (8829) to -1.2 -305.7 468.5 of the hall, its door out (263844, local -0 -114
# 123) to 148571.8 36091.7 1526.0 of cell 18,4
AROBAR = 'quests/guilds/nartise_to_sadrith_dock'
AROBAR_STEPS = 824  # tools/macro_library.py expands it to that many steps (each until's body once)
NARTISE_REF, TELNAGA_IN, TELNAGA_OUT = 470833, 8829, 263844
TELNAGA, TELNAGA_EXT = 'ri471df6e7f0', 'vf2384'
PLACES[NARTISE_REF] = ('person', 'nartise arobar', TELNAGA, None, None, '194 194 36', None)
PLACES[TELNAGA_OUT] = ('door', 'ex_t_door_01', TELNAGA, None, None, '-0 -114 123', None)
PLACES[TELNAGA_IN] = ('door', 'ex_t_door_01', TELNAGA_EXT, '18,4', "Azura's Coast Region", '-703 -193 391',
                      '148740 36092 1565')
ROOMS[TELNAGA] = 'Sadrith Mora, Tel Naga Great Hall'
BEHIND[TELNAGA_IN] = (TELNAGA, 'map %s, Interior, cell "Sadrith Mora, Tel Naga Great Hall", local -0 -76 117, facing N'
                      % TELNAGA)
BEHIND[TELNAGA_OUT] = (TELNAGA_EXT, 'map %s, Exterior, cell 18,4 (Azura\'s Coast Region), local -745 -193 382, global '
                                    '148572 36092 1526, facing W' % TELNAGA_EXT)
NARTISE_50 = 'Nartise Arobar has agreed to travel with me to Sadrith Mora\'s docks (the model\'s words).'
NARTISE_70 = 'Nartise Arobar is safe at Sadrith Mora\'s docks (the model\'s words).'
# her topic (INFO 23359297413114422156, the Choice), its first row (7564184892099431787: AiFollow, Journal 50, a stage
# with its journal row: the notice and the dated entry; no Goodbye), the goodbye
AROBAR_SET_50 = a2_4('HR_ArobarKidnap', 50, NARTISE_50)
AROBAR_TALKS = (
    ('travel together', 7561, []),
    ('travel together', 7562, AROBAR_SET_50),
    (None, -1, []),
)


class ArobarRun(DockEscortRun):
    """DockEscortRun to Tel Naga's Great Hall by its upper door (Morrowind.esm, nartiseArobarScript): Nartise Arobar's
    first answer sets 50 with its notice, her script 70."""

    WHO, REF, QUEST, FIRST, LAST, LAST_TEXT = 'nartise arobar', NARTISE_REF, 'HR_ArobarKidnap', 50, 70, NARTISE_70
    LABEL, FIRST_SET, TALKS = 'arobar-topic', AROBAR_SET_50, AROBAR_TALKS


class ArobarTests(unittest.TestCase):
    """HR_ArobarKidnap as a guild entry (quests/guilds/nartise_to_sadrith_dock): from the save neloth_vote on Sadrith
    Mora's dock up over the town to Tel Naga's Great Hall by its upper door, Nartise Arobar asked (her topic read known
    first; 50 with its journal notice), walked with her back out of the hall over the map border to Gals Arethi, her
    script setting 70, kept over a quicksave."""

    def run_arobar(self, **kw):
        return ArobarRun(quest=AROBAR, total=AROBAR_STEPS, **kw).log()

    assertFails = tql.LadderTests.assertFails

    def test_the_entry_starts_from_the_neloth_vote_save_and_walks_every_leg(self):
        import macro_library as ml
        e = ml.Library(ROOT).get(AROBAR)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'neloth_vote', 'from': NELOTH_VOTE,
                                                'file': True})
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (AROBAR + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[AROBAR]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), AROBAR_STEPS)
        texts = [t for _, t in steps]
        for t in texts:
            self.assertFalse(t.startswith(('dbg tp', 'setjournalindex', 'journal ', 'player->additem', 'dbg give')), t)
            self.assertNotIn(' auto path', t)
        # the hall's upper door, the one the hull walks to (its lower door's set-down stands over the ground there)
        self.assertIn('dbg interact ref %d walk path' % TELNAGA_IN, texts)
        self.assertNotIn('dbg interact ref 15987 walk path', texts)
        ask = texts.index('dbg autodialogue guided topic:travel_together')
        self.assertEqual(texts[ask - 2:ask], ['dbg savecheck list arobar-topic globals',
                                              'waitfor line "topic:travel together" timeout 60'])
        self.assertIn('waitfor journal HR_ArobarKidnap = 50 timeout 10', texts)
        # the escort walks every step with her, so no run once she follows
        first = texts.index(next(t for t in texts if t.startswith('echo ladder escort: leg 1 of 2')))
        last = texts.index(next(t for t in texts if t.startswith('echo ladder arobarkept:')))
        moves = [t for t in texts[first:last] if t.startswith(('dbg goto ref ', 'dbg goto point ', 'dbg interact '))]
        self.assertEqual(len(moves), 34, moves)
        for t in moves:
            self.assertTrue(t.endswith(' walk path'), t)
        self.assertEqual(sum(1 for t in texts[first:last] if t == '"nartise arobar"->getcurrentaipackage'), 3)
        # the way there and back by the same points (no descent on either, so each is walked both ways)
        there = [t for t in texts[:first] if t.startswith('dbg goto point ') and t.endswith(' run path')]
        back = [t for t in texts[first:last] if t.startswith('dbg goto point ')]
        self.assertEqual([t.split()[3:6] for t in reversed(there[:-1])], [t.split()[3:6] for t in back])

    def test_the_escort_passes_played(self):
        v, line = judge(self.run_arobar())
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 4 legs, 4 without a teleport; '
                               'escorts played: escort (nartise arobar: 2 legs, came along at 2 doors and map borders, '
                               'health at least 80, at most 70 units off at a leg\'s end), docks (nartise arobar: 1 '
                               'leg, came along at 0 doors and map borders, health at least 80, at most 70 units off at '
                               'a leg\'s end)', '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in (1, 2, 3, 4, 5, 6, 7, 8):
            self.assertIn(('nartise', rung), rungs)
        for rung in (1, 2, 6, 7, 8):
            self.assertIn(('docks', rung), rungs)
        self.assertIn(('arobarkept', 9), rungs)
        said = dict(((s, r), d) for s, r, ok, d in v.report if ok)
        self.assertTrue(said[('nartise', 8)].startswith('Event: Journal notice'), said[('nartise', 8)])
        self.assertIn('topic travel together known', said[('nartise', 6)])

    def test_the_answer_set_alone_fails_the_stage(self):
        # 50 has a journal row: an index set alone (no notice, no entry) is not the original's
        talks = tuple((t, i, ['Event: Journal index set (id: HR_ArobarKidnap, index 50, was 0)']
                       if out is AROBAR_SET_50 else out) for t, i, out in AROBAR_TALKS)
        self.assertFails(self.run_arobar(talks=talks), 8, 'nartise', 'no Journal notice line with: Event: Journal index '
                         'set (id: HR_ArobarKidnap, index 50, was 0)')

    def test_the_topic_not_known_fails_before_it_is_asked(self):
        self.assertFails(self.run_arobar(topic=False), 3, 'nartise', 'no "Autodialogue: conversation open" line',
                         'step failed: waitfor line "topic:travel together" timeout 60')

    def test_nartise_left_behind_at_the_door_fails_the_escort(self):
        self.assertFails(self.run_arobar(left=1), 2, 'escort', 'nartise arobar')

    def test_nartise_left_behind_at_the_map_border_fails_the_escort(self):
        # the crossings from her follow on: the hall's door out (1), the border into vf2332 (2)
        self.assertFails(self.run_arobar(left=2), 2, 'escort', 'nartise arobar')

    def test_her_script_not_run_on_the_dock_fails_the_arrival(self):
        self.assertFails(self.run_arobar(arrives=False), 6, 'docks', 'waitfor journal HR_ArobarKidnap = 70')

    def test_her_answer_not_taken_fails_the_talk(self):
        self.assertFails(self.run_arobar(follows=False), 5, 'nartise', 'getcurrentaipackage -> 3')


# HH_EscortMerchant, House Hlaalu's Escort Tarvyn Faren (Morrowind.esm): from the save addhiranirr (the St. Olms
# Underworks) up through the canton and over Vivec's canal walkways (the main quest's seg_vivec_portway) to Tarvyn
# Faren by the silt strider port (cell 3,-9, Vivec's own map), asked, and walked with him north over the Ascadian Isles
# (cell 3,-8, the open world's map vf1240; 2,-8, vf1160), over the bay of cell 2,-8 swum, up its north shore by Dren's
# Villa (2,-7, vf1164) and west over the land (1,-7, vf1089) into Pelagiad (0,-7, vf1017) and the Halfway Tavern. His
# place: 29671.9 -73238.2 465.2 of cell 3,-9, Vivec's local the global less its origin 32768 -92160, over 4; the
# tavern's door and room are Itermerel's (TAVERN_IN, HALFWAY)
TARVYN = 'quests/guilds/tarvyn_to_pelagiad'
TARVYN_STEPS = 749  # tools/macro_library.py expands it to that many steps (each until's body once)
# the escort's legs, and the map borders the model walks over with him (into vf1160, vf1164, vf1089 and vf1017: the
# model switches at the cell of each point, CELL_MAPS)
TARVYN_LEGS, TARVYN_CROSSINGS = 6, 4
TARVYN_REF = 399159
PLACES[TARVYN_REF] = ('person', 'tarvyn faren', 'vivec_city', '3,-9', 'Ascadian Isles Region', '-774 4731 116',
                      '29672 -73238 465')
TARVYN_50 = 'Tarvyn Faren has agreed to follow me to Pelagiad (the model\'s words).'
TARVYN_70 = 'Tarvyn Faren is safe at the Halfway Tavern (the model\'s words).'
# his topic (INFO 9012220871253825033, the Choice), its first row (2686832383110910524: AiFollow, Journal 50, a stage
# with its journal row: the notice and the dated entry; no Goodbye), the goodbye
TARVYN_SET_50 = a2_4('HH_EscortMerchant', 50, TARVYN_50)
TARVYN_TALKS = (
    ('travel together', 7471, []),
    ('travel together', 7472, TARVYN_SET_50),
    (None, -1, []),
)
TARVYN_PASS = ('QUEST RESULT PASS: evidence steps 0 to 9 held; the road 10 legs, 10 without a teleport; escorts '
               'played: escort (tarvyn faren: 6 legs, came along at 4 doors and map borders, health at least 100, at '
               'most 90 units off at a leg\'s end)')


class TarvynRun(FollowerEscort, tql.ReportRun):
    """FollowerEscort over ReportRun (rung 12's model) from the save addhiranirr out of St. Olms to Tarvyn Faren by
    Vivec's silt strider port (Morrowind.esm, tarvynFollow): his first answer sets 50 with its notice, the road north
    and west over the open world's map borders (the shared walk, CELL_MAPS) and the bay's swim, his reads (health 100,
    distance 90), and in the Halfway Tavern his script's 70."""

    WHO, REF, QUEST, FIRST, LAST, LAST_TEXT = 'tarvyn faren', TARVYN_REF, 'HH_EscortMerchant', 50, 70, TARVYN_70
    LABEL, FIRST_SET, TALKS = 'tarvyn-topic', TARVYN_SET_50, TARVYN_TALKS
    HEALTH, DISTANCE = 100, 90

    def __init__(self, follows=True, arrives=True, topic=True, left=None, package=3, **kw):
        kw.setdefault('talks', self.TALKS)
        kw.setdefault('saved', tql.ReportTests.SAVED)
        super().__init__(**kw)
        self.follower(follows, arrives, topic, left, package)

    def arrival(self, text, out):
        g = self.game
        if text == 'dbg interact ref %d walk path' % TAVERN_IN and g.get('follow') and \
                any(x.startswith('interact: done: door used') for x in out):
            # tarvynFollow in the Halfway Tavern (GetPCCell 1, two seconds on): Journal 70, AiWander; no ForceGreeting
            g['follow'] = False
            if self.arrives:
                out = out + a2_4(self.QUEST, self.LAST, self.LAST_TEXT)
        return out


class TarvynTests(unittest.TestCase):
    """HH_EscortMerchant as a guild entry (quests/guilds/tarvyn_to_pelagiad): from the save addhiranirr out of St. Olms
    to Tarvyn Faren by Vivec's silt strider port, asked (his topic read known first; 50 with its journal notice), walked
    with him north over the Ascadian Isles, over the bay of cell 2,-8 swum and west over the land to the Halfway Tavern
    in Pelagiad, his script setting 70 there, kept over a quicksave."""

    def run_tarvyn(self, **kw):
        return TarvynRun(quest=TARVYN, total=TARVYN_STEPS, **kw).log()

    assertFails = tql.LadderTests.assertFails

    def test_the_entry_starts_from_the_addhiranirr_save_and_walks_every_leg(self):
        import macro_library as ml
        e = ml.Library(ROOT).get(TARVYN)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'addhiranirr', 'from': tql.ADDHIRANIRR})
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (TARVYN + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[TARVYN]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), TARVYN_STEPS)
        texts = [t for _, t in steps]
        for t in texts:
            self.assertFalse(t.startswith(('dbg tp', 'setjournalindex', 'journal ', 'player->additem', 'dbg give')), t)
            self.assertNotIn(' auto path', t)
        ask = texts.index('dbg autodialogue guided topic:travel_together')
        self.assertEqual(texts[ask - 2:ask], ['dbg savecheck list tarvyn-topic globals',
                                              'waitfor line "topic:travel together" timeout 60'])
        self.assertIn('waitfor journal HH_EscortMerchant = 50 timeout 10', texts)
        legs = [int(re.search(r'leg (\d+) of %d' % TARVYN_LEGS, t).group(1)) for t in texts
                if t.startswith('echo ladder escort:')]
        self.assertEqual(legs, list(range(1, TARVYN_LEGS + 1)))
        # the escort walks every step with him (swum where the bay's water is), so no run once he follows
        first = texts.index(next(t for t in texts if t.startswith('echo ladder escort: leg 1 of ')))
        last = texts.index(next(t for t in texts if t.startswith('echo ladder tavern:')))
        moves = [t for t in texts[first:last] if t.startswith(('dbg goto ref ', 'dbg goto point ', 'dbg interact '))]
        self.assertTrue(moves)
        for t in moves:
            self.assertTrue(t.endswith(' walk path'), t)
        self.assertIn('dbg goto point 23600 -59952 0 walk path', moves)
        self.assertEqual(sum(1 for t in texts[first:last] if t == '"tarvyn faren"->getcurrentaipackage'),
                         TARVYN_LEGS)
        # he is the trader by the strider port: the walk to him is the rung 12 way out of St. Olms (its points to the
        # canal walkways), never the caravaner's ride
        self.assertIn('dbg interact ref %d walk path' % TARVYN_REF, texts)
        self.assertFalse([t for t in texts if t.startswith('dbg travel ride')])

    def test_the_escort_passes_played(self):
        v, line = judge(self.run_tarvyn())
        self.assertEqual(line, TARVYN_PASS, '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in (1, 2, 3, 4, 5, 6, 7, 8):
            self.assertIn(('tarvyn', rung), rungs)
        for rung in (1, 2, 6, 7, 8):
            self.assertIn(('tavern', rung), rungs)
        self.assertIn(('tarvynkept', 9), rungs)
        said = dict(((s, r), d) for s, r, ok, d in v.report if ok)
        self.assertTrue(said[('tarvyn', 8)].startswith('Event: Journal notice'), said[('tarvyn', 8)])
        self.assertIn('topic travel together known', said[('tarvyn', 6)])
        self.assertEqual([e[:4] for e in v.escorts], [('escort', 'tarvyn faren', TARVYN_LEGS, TARVYN_CROSSINGS)])
        arrived = [d for s, r, ok, d in v.report if s == 'tavern' and r == 6 and ok]
        self.assertTrue(arrived and 'set after the door by tarvyn faren\'s script' in arrived[0], arrived)

    def test_the_topic_not_known_fails_before_it_is_asked(self):
        self.assertFails(self.run_tarvyn(topic=False), 3, 'tarvyn', 'no "Autodialogue: conversation open" line',
                         'step failed: waitfor line "topic:travel together" timeout 60')

    def test_tarvyn_left_behind_at_a_map_border_fails_the_escort(self):
        # the crossings from his follow on: the borders into vf1160 (1), vf1164 (2), vf1089 (3), vf1017 (4), the
        # tavern's door (5)
        self.assertFails(self.run_tarvyn(left=2), 2, 'escort', 'tarvyn faren did not come along', 'left behind')

    def test_tarvyn_left_behind_at_the_tavern_door_fails_his_script(self):
        self.assertFails(self.run_tarvyn(left=TARVYN_CROSSINGS + 1), 6, 'tavern', 'waitfor journal HH_EscortMerchant = 70',
                         'did tarvyn faren come through the door?')

    def test_his_script_not_run_in_the_tavern_fails_the_arrival(self):
        self.assertFails(self.run_tarvyn(arrives=False), 6, 'tavern', 'waitfor journal HH_EscortMerchant = 70')

    def test_tarvyn_not_following_on_the_walk_fails_the_escort(self):
        lines = self.run_tarvyn(change={('"tarvyn faren"->getcurrentaipackage', 2): {
            'out': ['getcurrentaipackage -> 0']}})
        self.assertFails(lines, 2, 'escort', 'tarvyn faren no longer follows the player', 'getcurrentaipackage -> 0')

    def test_his_answer_not_taken_fails_the_talk(self):
        self.assertFails(self.run_tarvyn(follows=False), 5, 'tarvyn', 'getcurrentaipackage -> 3')

    def test_the_road_crosses_the_maps_of_its_points_cells(self):
        # the shared walk's maps on the way, from the model's own lines: Vivec's map, then the open world's map of each
        # point's cell (CELL_MAPS), Pelagiad's by the walk to the tavern's door. The model switches at a point's cell:
        # the stretch from 25232 -66480 (cell 3,-9) to 24336 -64176 (2,-8) runs over a corner of cell 3,-8, where the
        # engine's walk may hand over to vf1240 first (aw_world.c AW_WorldDestination), a border the model does not
        # print; the verdict in play judges every border the engine prints
        borders = [x for x in self.run_tarvyn() if ql.BORDER.match(x)]
        self.assertEqual([re.match(r'goto: map border: (\S+) to (\S+) ', x).group(1, 2) for x in borders],
                         [('vivec_city', 'vf1160'), ('vf1160', 'vf1164'), ('vf1164', 'vf1089'), ('vf1089', 'vf1017')])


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
        self.assertIn(PILGRIM, others)
        self.assertIn(SCHOLAR, others)
        self.assertIn(AROBAR, others)
        self.assertIn(TARVYN, others)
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


class SharedWalkTests(unittest.TestCase):
    """The shared model's walk (tests/quest_ladder_data.py MadeRun.walked): a walk to a target placed in the open world
    on another map of it, the player outdoors, crosses the map borders as a run does (engine/aga/src/
    aw_interact_rules.c AW_InteractFarWay: a walk, a run and auto alike; aw_interact.c cross_frame), so one model
    judges every escort, walked at the follower's pace; a walk still uses no door and never teleports."""

    def walk(self, at, text):
        r = MadeRun(quest=ITERMEREL, total=ITERMEREL_STEPS, saved=CAIUS_ORDERS, talks=ITERMEREL_TALKS)
        r.game['map'] = at
        return r, r.command(text, 1)

    def test_a_walk_crosses_the_open_worlds_map_borders_as_a_run_does(self):
        # from the map east of Fort Moonmoth to the signpost south of it (cell -1,-4, map vf0939): leg 4 of the escort
        r, out = self.walk('vf0940', 'dbg goto ref 341563 walk path')
        self.assertEqual(r.game['map'], 'vf0939', out)
        self.assertTrue(out[0].endswith('; by walk over the path grid'), out[0])
        borders = [x for x in out if ql.BORDER.match(x)]
        self.assertEqual(len(borders), 1, out)
        self.assertTrue(borders[0].startswith("goto: map border: vf0940 to vf0939 by the engine's handoff"), borders)
        self.assertTrue(out[-1].startswith('goto: done: reached: active_sign_balmora_02 faced'), out[-1])
        self.assertIn('1 map border walked over (vf0940 to vf0939)', out[-1])
        self.assertNotIn('teleport', out[-1])
        # the run the same way, its own word on the start line
        r, ran = self.walk('vf0940', 'dbg goto ref 341563 run path')
        self.assertEqual(r.game['map'], 'vf0939')
        self.assertEqual([x.replace('; by run over', '; by walk over') for x in ran], out)

    def test_a_walk_still_uses_no_door_and_never_teleports(self):
        # out of a room to the open world: the walk stops (the door is the player's, as the road's door legs use it)
        r, out = self.walk('bmeightplates', 'dbg goto ref 323901 walk path')
        self.assertEqual(r.game['map'], 'bmeightplates')
        self.assertTrue(out[-1].startswith('goto: done: failed: not reached: reference 323901'), out[-1])
        self.assertIn('a walk does not go through doors', out[-1])
        self.assertFalse(any(ql.BORDER.match(x) for x in out), out)
        # on its own map: reached with no border
        r, out = self.walk('balmora', 'dbg goto ref 323901 walk path')
        self.assertEqual(r.game['map'], 'balmora')
        self.assertTrue(out[-1].startswith('goto: done: reached: '), out[-1])
        self.assertFalse(any(ql.BORDER.match(x) for x in out), out)
        # a door of the open world used by interact: its room, as before
        r, out = self.walk('vf1017', 'dbg interact ref %d walk path' % TAVERN_IN)
        self.assertEqual(r.game['map'], 'ri869f3eb4ce')
        self.assertTrue(out[-1].startswith('interact: done: door used: ex_common_door_01'), out[-1])

    def test_a_road_point_crosses_the_map_borders_where_the_model_knows_its_cells_map(self):
        # the road north from Gnisis (quests/guilds/pilgrim_to_ald_velothi): a point in cell -11,11 run to from the map
        # of cell -11,10 crosses into vf0137 as the engine's walk does (aw_interact.c: ix.cross for a target of the open
        # world, the player in it; cross_frame's line; the done line's borders walked over)
        r, out = self.walk('vf0133', 'dbg goto point -87056 91184 1015 run path')
        self.assertEqual(r.game['map'], 'vf0137', out)
        borders = [x for x in out if ql.BORDER.match(x)]
        self.assertEqual(len(borders), 1, out)
        self.assertTrue(borders[0].startswith("goto: map border: vf0133 to vf0137 by the engine's handoff"), borders)
        self.assertTrue(out[-1].startswith('goto: done: reached: point -87056 91184 1015'), out[-1])
        self.assertIn('1 map border walked over (vf0133 to vf0137)', out[-1])
        self.assertNotIn('teleport', out[-1])
        # a point in its own cell's map: no border
        r, out = self.walk('vf0137', 'dbg goto point -87184 91440 999 run path')
        self.assertEqual(r.game['map'], 'vf0137')
        self.assertFalse(any(ql.BORDER.match(x) for x in out), out)
        # a point in a cell whose map the model does not know stays in the map in play, as before
        r, out = self.walk('vf0940', 'dbg goto point -7216 -19120 756 walk path')
        self.assertEqual(r.game['map'], 'vf0940')
        self.assertFalse(any(ql.BORDER.match(x) for x in out), out)
        # never from a room: a point is no door
        r, out = self.walk(YURT, 'dbg goto point -88016 119152 1579 walk path')
        self.assertEqual(r.game['map'], YURT)
        self.assertFalse(any(ql.BORDER.match(x) for x in out), out)

    def test_the_escort_runs_keep_no_walk_of_their_own(self):
        # one model judges every escort: no escort's run class walks the borders by its own rule
        import inspect
        import quest_ladder_data as qd
        for cls in (qd.SinnammuRun, ItermerelRun, DandsaRun, PilgrimRun, FollowerEscort, DockEscortRun, ScholarRun,
                    ArobarRun, TarvynRun):
            for name in ('walked', 'ran', 'over_borders', 'walk_borders'):
                self.assertNotIn(name, vars(cls), '%s.%s' % (cls.__name__, name))
            self.assertNotIn('WALKED.match', inspect.getsource(cls), cls.__name__)
        self.assertEqual([c.__name__ for c in vars(qd).values() if isinstance(c, type) and issubclass(c, MadeRun)
                          and 'walked' in vars(c)], ['MadeRun'])


if __name__ == '__main__':
    unittest.main()
