"""The armour before Andrano Ancestral Tomb (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75), its two entries played by the model of
quest_ladder_data.TombRun through their own steps and judged by tools/quest_ladder.py: the gold of the dead tax collector
near Seyda Neen (kind 'loot': the walk, the gold and the journal line of the body's script are three facts, each with its
own words), then the pieces bought from Arrille in their order with a reserve kept (kind 'buy', spec 'order') and worn, the
armour rating of the inventory window higher after (kind 'armour')."""
import math
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from quest_ladder_data import (ERRAND, ROOT, SHARN_ERRAND, TOMB, TOMB_BOXES, TOMB_DOORS, TOMB_FREE,  # noqa: E402
                               TOMB_THROUGH, WARES, TombRun, asked, buy_floor, chain_lines,  # noqa: E402
                               fight_camera_meets, fitting, judge, leaf_gap,  # noqa: E402
                               ledger, ql)  # noqa: E402

TAX = 'quests/main/from_sharn_errand_to_tax_gold'
ARM = 'quests/main/from_tax_gold_to_armour'
TRIAL = 'quests/main/tomb_trial_from_armour_worn'
BODY = 288981
BODY_ID = 'processus vitellius'
AT = ('dbg npcloot: at map seyda, Exterior, cell -3,-9 (Bitter Coast Region), local -2030 1070 44, global -19384 -67400 '
      '176, facing SW 220 P:30; Processus Vitellius at -2063 1037 45')
USED = 'Event: Journal updated (id: MV_DeadTaxman, index 10): I found the body of Processus Vitellius.'


class TaxRun(TombRun):
    """TombRun through the entry of the tax collector's gold: BODY_OPENS: his window opens on the use (False: the use
    reaches the body, whose script writes its journal line, and no window comes); GIVES: the gold on him; SCRIPT: his
    script writes the line."""

    def __init__(self, body_opens=True, gives=200, script=True, **kw):
        kw.setdefault('saved', dict(SHARN_ERRAND, items=dict(SHARN_ERRAND['items'], gold_001=188)))
        super().__init__(quest=TAX, total=steps_of(TAX), talks=((None, -1, []),), **kw)
        self.body_opens, self.gives, self.script = body_opens, gives, script

    def command(self, text, n):
        g = self.game
        if text == 'dbg quest MV_DeadTaxman':
            return ['Death of a Taxman (MV_DeadTaxman): stage %d now, active' % g['journal'].get('MV_DeadTaxman', 0)]
        m = re.match(r'^dbg npcloot %d (.+)$' % BODY, text)
        if not m:
            return super().command(text, n)
        out = ['dbg npcloot: Processus Vitellius (reference %d, %s), 53 units away; the limit 60 s' % (BODY, BODY_ID)]
        if self.script:
            out.append(USED)
        if not self.body_opens:
            return out + ['dbg npcloot: FAILED: Processus Vitellius (reference %d) its body did not open after 10.0 s: 0 '
                          'swings, 0 hits, 0 misses, 0 health dealt, 0 taken, 0 blocked, 0 heals; normal play' % BODY, AT]
        out.append('dbg npcloot: Processus Vitellius\'s body is open: 204 items (5 kinds)')
        for item in m.group(1).split():
            count = {'gold_001': self.gives, 'bk_seydaneentaxrecord': 1}[item]
            out.append('Event: Item added (id: %s, count %d, now %d)' % (item, count, g['items'].get(item, 0) + count))
        return out + ['dbg npcloot: Processus Vitellius\'s body keeps 3 items',
                      'dbg npcloot: OK: Processus Vitellius (reference %d) looted after 6.2 s: 0 swings, 0 hits, 0 misses, '
                      '0 health dealt, 0 taken, 0 blocked, 0 heals; looted %d items (2 kinds); normal play' % (
                          BODY, self.gives + 1), AT]


def steps_of(name):
    return sum(1 for _, t in chain_lines(ROOT / 'tests' / 'macros' / (name + '.awdbg')) if not t.startswith('on '))


class TaxGoldTests(unittest.TestCase):

    def run_tax(self, **kw):
        return TaxRun(**kw).log()

    def assertFails(self, lines, words):
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage taxgold, outside the ladder): '), line)
        self.assertIn(words, line)
        return line

    def test_the_road_the_axe_and_the_gold_pass(self):
        v, line = judge(self.run_tax())
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), line + '\n' + '\n'.join(v.lines()))
        said = next(what for stage, _, ok, what in v.report if stage == 'taxgold' and ok)
        self.assertIn('the gold: the purse 47 -> 247, exactly the 200 on the body', said)
        self.assertIn('taken: 1 bk_seydaneentaxrecord', said)
        self.assertIn('the journal, apart from the gold: ' + USED, said)
        self.assertIn('no proof of the walk to it', said)

    def test_the_stages_run_the_tomb_rungs_road_first_and_the_chain_is_not_changed(self):
        import macro_library as ml
        e = ml.Library(ROOT).get(TAX)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sharn_errand', 'from': ERRAND})
        self.assertEqual(e['header']['saves'], ['tax_gold'])
        stages = ql.QUESTS[TAX]['stages']
        self.assertEqual([s['id'] for s in stages], ['start', 'tombway', 'shoproad', 'axebuy', 'tombkit', 'crossroads',
                                                     'taxroad', 'taxgold', 'goldkept', 'end'])
        self.assertEqual(stages[:6], ql.QUESTS[TOMB]['stages'][:6])
        mine, tomb = ([t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (n + '.awdbg'))] for n in (TAX, TOMB))
        at = next(i for i, t in enumerate(mine) if t.startswith('echo ladder taxroad: leg 1 of 3'))
        self.assertEqual(mine[:at], tomb[:at])     # the axe is bought before the body, by the tomb rung's own steps
        self.assertTrue(tomb[at].startswith('echo ladder tombroad: leg 1 of 5'))
        # nothing given, no teleport, no fight or target set up: the steps after the road are walks, one search and reads
        self.assertEqual([t for t in mine if '->additem' in t or re.match(r'^dbg (tp|give|god|coc|recall)\b', t)
                          or re.search(r'\b(auto|tp)\b path$', t)], [])
        self.assertEqual([t for t in mine if t.startswith('dbg npcloot ')],
                         ['dbg npcloot 288981 gold_001 bk_seydaneentaxrecord'])
        import json
        chain = json.loads((ROOT / 'tests/macros/main-chain.json').read_text(encoding='utf-8'))
        self.assertIn(TAX, [a['entry'] for a in chain['aside']])
        self.assertNotIn(TAX, [r['entry'] for r in chain['rungs']])

    def test_a_body_whose_window_never_opens_fails_though_its_journal_line_came(self):
        line = self.assertFails(self.run_tax(body_opens=False), 'step failed: waitfor line "dbg npcloot: OK"')
        self.assertIn('its body did not open', line)
        self.assertIn('the use reached the body (%s), and its search did not end' % USED, line)

    def test_the_gold_is_exact_and_read_from_the_purse(self):
        for gives in (199, 201, 0):
            self.assertFails(self.run_tax(gives=gives), 'the gold: the player\'s purse went 47 -> %d (getitemcount), %+d '
                                                        'gold, not by exactly the 200 on the body' % (47 + gives, gives))
        # the Event lines alone never stand for the purse: a read missing on either side is named
        lines = self.run_tax()
        first = next(i for i, t in enumerate(lines) if t.startswith('dbg npcloot: Processus Vitellius (reference'))
        reads = [i for i, t in enumerate(lines) if t.startswith('getitemcount gold_001 -> ')]
        before = [i for i in reads if i < first][-1]
        after = [i for i in reads if i > first][0]
        for gone in (before, after):
            self.assertFails(lines[:gone] + lines[gone + 1:], 'the gold: the player\'s purse is not read before and after')

    def test_the_journal_line_is_held_apart_from_the_gold(self):
        lines = [t for t in self.run_tax() if t != USED]
        self.assertFails(lines, 'the journal: MV_DeadTaxman 10, which the body\'s own script writes on the use')

    def test_another_body_or_no_search_is_no_pass(self):
        lines = [t.replace('(reference 288981, processus vitellius)', '(reference 288982, processus vitellius)')
                 for t in self.run_tax()]
        self.assertFails(lines, 'no dbg npcloot line names the body of processus vitellius (reference 288981)')

    def test_a_walk_that_ends_short_fails_on_the_road_not_on_the_gold(self):
        lines = self.run_tax()
        at = [i for i, t in enumerate(lines) if t.startswith('goto: done: reached') and '-19344 -67408 173' in t]
        self.assertTrue(at, 'the model names the last point of the walk')
        v, line = judge([t.replace('goto: done: reached', 'goto: done: failed: blocked') if i in at else t
                         for i, t in enumerate(lines)])
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 2') and 'stage taxroad' in line, line)


# the state the waypoint save tax_gold holds, with 33 gold left by the axe (the played run's figure) and the 200
TAX_SAVED = {'map': 'seyda', 'journal': dict(SHARN_ERRAND['journal'], MV_DeadTaxman=10),
             'items': dict(SHARN_ERRAND['items'], gold_001=233, bk_seydaneentaxrecord=1, **{'silver war axe': 1})}
# each piece's share of the armour rating and its own rating on the character (aw_inventory.c inv_combat: the armour x the
# skill of its weight / 30; Medium Armor 45, Light and Heavy 15), an empty slot Unarmored's (15 x 0.1) x (15 x 0.065)
BARE = 1.4625
RATES = {'imperial_chain_cuirass': (.3, 18), 'iron_shield': (.1, 5), 'imperial_chain_coif_helm': (.1, 15), 'chitin boots': (.1, 5),
         'chitin pauldron - left': (.1, 5), 'chitin pauldron - right': (.1, 5), 'chitin guantlet - left': (.05, 5),
         'chitin guantlet - right': (.05, 5)}
SLOTS = {'imperial_chain_cuirass': 'cuirass', 'iron_shield': 'shield'}


class ArmourRun(TombRun):
    """TombRun through the entry of the armour: Arrille's conversation with its Barter row, the inventory window opened by
    its key with the armour rating among its texts, the pieces worn. GOLD: the purse of the save; DEARER: gold more than
    the records give on every price of his page; HIDES: a piece his page does not show; STAYS_BARE: the rating never
    moves."""

    def __init__(self, gold=233, dearer=0, hides=None, stays_bare=False, **kw):
        saved = dict(TAX_SAVED, items=dict(TAX_SAVED['items'], gold_001=gold))
        super().__init__(quest=ARM, total=steps_of(ARM), talks=((None, -1, []),), saved=saved, **kw)
        self.dearer, self.hides, self.stays_bare, self.worn = dearer, hides, stays_bare, []

    def price(self, who, value, fare=False, buying=True):
        return super().price(who, value, fare, buying) + self.dearer

    def rating(self):
        return BARE if self.stays_bare else BARE + sum(share * (own - BARE) for share, own in (RATES[i] for i in self.worn))

    def command(self, text, n):
        g = self.game
        if text == 'dbg autodialogue guided service:barter':
            return ['Autodialogue: guided, 1 step: service:barter',
                    'Autodialogue: conversation open (%s), generation 1' % g['speaker'],
                    'Autodialogue step 1/1 service:barter: OK: service "Barter" chosen, the conversation open, generation 2',
                    'Autodialogue: done: OK (1 step, %s)' % g['speaker']]
        if text == 'dbg barter close':
            g['bartered'] = True
            return ['barter: close: done: the Barter page closed']
        if text == 'dbg barter status' and self.hides:
            return [r for r in super().command(text, n) if ': %s "' % self.hides not in r]
        if text == 'dbg sendkeycombo I':
            g['screen'] = 'inventory'
            return ['sendkeycombo: pressed I for one frame']
        if text == 'dbg screen' and g['screen'] == 'inventory':
            return ['aw-screen 1 {"r":"report","seq":7,"top":"inventory"}',
                    'aw-screen 1 {"r":"text","win":"inventory","kind":"text","rect":[40,150,36,6],"text":"Armor: %d"}' % (
                        int(self.rating()))]
        if text == 'dbg exitmenu':
            g['screen'] = 'game'
            return ['exitmenu: done: in play (Escape pressed 1 time)']
        m = re.match(r'^dbg inventory equip "(.+)"$', text)
        if m and m.group(1) in RATES:
            right, out = g.get('right'), super().command(text, n)
            g['right'] = right
            if ': done: ' in out[0]:
                self.worn.append(m.group(1))
            return out
        if text == 'dbg condition':
            return ['Condition: %s %s 90/90' % (SLOTS.get(i, 'helmet'), i) for i in self.worn]
        if text == 'player->getblock':
            return ['getblock -> 35']
        return super().command(text, n)


class ArmourTests(unittest.TestCase):

    def said(self, v, stage):
        return next(what for s, _, ok, what in v.report if s == stage and ok)

    def assertFails(self, lines, stage, words):
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage %s, outside the ladder): ' % stage), line)
        self.assertIn(words, line)
        return line

    def test_the_armour_is_bought_with_the_reserve_kept_and_worn(self):
        v, line = judge(ArmourRun().log())
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), line + '\n' + '\n'.join(v.lines()))
        self.assertEqual([(what, who) for s, what, who, _ in v.purchases], [
            ('1 imperial_chain_cuirass', 'Arrille'), ('1 iron_shield', 'Arrille'), ('1 imperial_chain_coif_helm', 'Arrille'),
            ('1 chitin boots', 'Arrille')])
        said = self.said(v, 'armourbuy')
        self.assertIn('; 200 gold for 4 pieces, the purse 233 -> 33, the reserve 33; left, as they do not fit: chitin pauldron - '
                      'left (asked 18 of a purse of 33), chitin pauldron - right (asked 18 of a purse of 33), chitin guantlet - '
                      'left (asked 10 of a purse of 33), chitin guantlet - right (asked 10 of a purse of 33)', said)
        self.assertIn('imperial_chain_cuirass, iron_shield, imperial_chain_coif_helm, chitin boots; the armour rating the window '
                      'shows 1 -> 8; Block 35', self.said(v, 'armourwear'))

    def test_a_smaller_purse_leaves_more_and_names_it(self):
        v, line = judge(ArmourRun(gold=190).log())
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), line)
        self.assertEqual([what for s, what, _, _ in v.purchases], ['1 imperial_chain_cuirass', '1 iron_shield',
                                                                   '1 chitin guantlet - left'])
        self.assertIn('the reserve 33; left, as they do not fit: imperial_chain_coif_helm (asked ', self.said(v, 'armourbuy'))
        # and a purse too small for the cuirass is no armour
        self.assertFails(ArmourRun(gold=141).log(), 'armourbuy', 'imperial_chain_cuirass, the first of the order, was not bought')

    def test_the_reserve_and_the_order_decide(self):
        # prices the floors do not foresee: the boots' purchase takes the purse under the reserve
        line = self.assertFails(ArmourRun(gold=236, dearer=1).log(), 'armourbuy', 'under the reserve of 33 this stage keeps')
        self.assertIn('1 chitin boots', line)
        # a piece passed over with the gold there
        lines = ArmourRun().log()
        done = next(i for i, x in enumerate(lines) if x.startswith('barter: buy: done: 1 chitin boots '))
        purse = int(re.search(r'gold (\d+) -> 33,', lines[done]).group(1))
        gone = [x.replace('getitemcount gold_001 -> 33', 'getitemcount gold_001 -> %d' % purse) if i > done else x
                for i, x in enumerate(lines) if i != done]
        self.assertFails(gone, 'armourbuy', 'chitin boots was left though it fits: the page asks 15, the purse held 48, and 33')
        # the page's list never shown for one of the pieces
        self.assertFails(ArmourRun(hides='chitin guantlet - right').log(), 'armourbuy',
                         'shows no price for chitin guantlet - right')

    def test_a_piece_bought_and_not_worn_or_a_rating_that_stays_fails(self):
        lines = ArmourRun().log()
        gone = [x for x in lines if not x.startswith('inventory: equip: done: 1 iron_shield ')]
        self.assertFails(gone, 'armourwear', 'bought and not put on (no "inventory: equip: done:" line, worn 0 -> 1): iron_shield')
        self.assertFails(ArmourRun(stays_bare=True).log(), 'armourwear', 'did not rise: 1 -> 1')
        self.assertFails([x for x in lines if '"text":"Armor: 8"' not in x], 'armourwear',
                         'the armour rating of the inventory window is not read before and after')

    def test_the_macros_floors_are_the_reserve_and_the_most_he_asks(self):
        spec = next(s for s in ql.QUESTS[ARM]['stages'] if s['id'] == 'armourbuy')
        self.assertEqual(spec['reserve'], ql.ARMOUR_RESERVE)
        mine = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (ARM + '.awdbg'))]
        bought = [(m.group(1), int(mine[i - 1].rsplit(' ', 1)[1])) for i, m in (
            (i, re.match(r'^dbg barter buy "(.+)" 1$', t)) for i, t in enumerate(mine)) if m]
        self.assertEqual(bought, [(i, buy_floor('arrille', WARES['arrille'][i][1], 33)) for i in ql.ARMOUR])
        # never more over his own price than a drawn weapon makes it
        for i in ql.ARMOUR:
            value = WARES['arrille'][i][1]
            self.assertLessEqual(buy_floor('arrille', value, 33) - 33 - asked('arrille', value), 3, i)
        self.assertEqual(fitting(spec, 233), tuple((i, 1) for i in ql.ARMOUR[:4]))
        # the walk to the shop, the purchase and the wearing give nothing and set nothing
        self.assertEqual([t for t in mine if '->additem' in t or re.match(r'^dbg (tp|give|god|coc|recall)\b', t)
                          or re.search(r'\b(auto|tp)\b path$', t) or re.match(r'^aw_inventory\b', t)], [])

    def test_the_reserve_is_what_the_later_legs_take(self):
        # tools/quest_ladder.py LATER_COSTS and LATER_REWARD against the ledger's own figures: the lowest point after the
        # tomb is 30 under the purse the tomb leaves, and the reserve keeps 3 over it. The gear the thugs of rung 10
        # leave, sold there, is not counted on: with it the purse never falls under the one the tomb leaves by then
        rows = {(name, sid): (c, what) for name, r in ledger(ql.LATER_COSTS[-1][0]) for sid, c, what, _ in r}
        self.assertEqual([(q, s, -rows[(q, s)][0]) for q, s, _ in ql.LATER_COSTS], [tuple(x) for x in ql.LATER_COSTS])
        self.assertEqual(rows[ql.LATER_REWARD[:2]][0], ql.LATER_REWARD[2])
        after, low, sold, seen = 0, 0, 0, False
        for name, r in ledger(ql.LATER_COSTS[-1][0]):
            for sid, c, _, _ in r:
                if seen and sid == 'thugsale':
                    sold += c
                elif seen:
                    after += c
                    low = min(low, after)
                seen = seen or (name, sid) == (TOMB, 'axebuy')
        self.assertEqual(low, ql.LATER_REWARD[2] - sum(c for _, _, c in ql.LATER_COSTS))
        self.assertEqual(ql.ARMOUR_RESERVE + low, 3)
        self.assertGreater(sold + low, 0)

    def test_the_ledger_runs_through_both_entries(self):
        rows = [(name, sid, c, purse) for name, r in ledger(ARM) for sid, c, _, purse in r if name in (TAX, ARM)]
        self.assertEqual([x[1:3] for x in rows if x[1] == 'taxgold'], [('taxgold', 200)])
        self.assertGreaterEqual(rows[-1][3], ql.ARMOUR_RESERVE)
        self.assertEqual({x[1] for x in rows if x[0] == ARM}, {'armourbuy'})

    def test_the_entry_starts_from_the_gold_and_stays_aside(self):
        import json
        import macro_library as ml
        e = ml.Library(ROOT).get(ARM)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'tax_gold', 'from': TAX})
        self.assertEqual(e['header']['saves'], ['armour_worn'])
        chain = json.loads((ROOT / 'tests/macros/main-chain.json').read_text(encoding='utf-8'))
        self.assertIn(ARM, [a['entry'] for a in chain['aside']])
        self.assertNotIn(ARM, [r['entry'] for r in chain['rungs']])



# the state the waypoint save armour_worn holds (the played run's figures: 33 gold, health 52 of 55)
ARMOUR_SAVED = {'map': 'tradehouse', 'journal': dict(SHARN_ERRAND['journal'], MV_DeadTaxman=10),
                'items': dict(SHARN_ERRAND['items'], gold_001=33, imperial_chain_cuirass=1, **{'silver war axe': 1})}
FOES = {441377: ('ancestor_ghost', 'Ancestor Ghost'), 441380: ('skeleton archer', 'skeleton archer'),
        452515: ('skeleton_weak', 'skeleton'), 452516: ('skeleton_weak', 'skeleton'), 331123: ('bonewalker', 'Bonewalker')}
# the step on which each foe sees him: the walk to a point or a thing, or a short piece on the stairs
WAKES = {'dbg goto point 804 1841 3520 walk path': 441377, 'dbg view walk 230 1569': 441380,
         'dbg view walk 220 1566': 452515, 'dbg goto ref 332329 walk path': 452516, 'dbg goto ref 376620 walk path': 331123}


class TrialRun(TombRun):
    """TombRun through the trial of the tomb in armour. HEALTH: his health in the save (of MOST, 55 there); COST: what each fight takes;
    BOTH: the weak skeleton comes up with the archer; HELPED: the foes (by reference) another hand kills; FOLLOWS: a foe
    comes out of the tomb's door after him; NOBODY: no one attacks on the stairs; HURT_IN: he is hit on the way in, after
    the rest; SHOOTS: the archer shoots while he stands at the corner; EARLY: the
    archer sees him from afar, on his second step round the corner; WOKEN: the rest after
    the archer's death is cut short; STUCK: the first leaf
    stays at 17 of its 90 degrees after its first use, though he is out of its swing; BLOCKED: so many walks
    to the second door stop in the first doorway; JAMS: so many walks by the forward key through an open doorway do not
    arrive; SHUTS: the tomb's doors are shut again before the last way in; MEETS: the bonewalker attacks as he comes
    through its door; UNREAD: the actors no reading is given for; KIND: the
    word dbg door list has for the tomb's doors (CHIM as its room is built, edict for a map's own). BELOW: so many times
    the archer, once it has seen him, runs to the corridor under the corner and not up the stairs; it is back in the chamber
    once he stands at their foot, unless STAYS; AFAR: it shoots from the chamber's far end then, out of a look's reach;
    ARROWS: the health it takes before he is round the corner; WALLED: the foes that fight him through a wall; UNHEALED: what
    is missing of his maximum after the window's "nothing to heal", which the game does not do."""

    def __init__(self, health=52, cost=20, both=False, helped=(), follows=None, nobody=False, hurt_in=False,
                 shoots=False, early=False, woken=False, stuck=False, blocked=0, unread=(),
                 kind='CHIM', jams=0, meets=False, shuts=False, below=0, stays=False, afar=False, arrows=0, walled=(),
                 most=55, unhealed=0, **kw):
        super().__init__(quest=TRIAL, total=steps_of(TRIAL), talks=((None, -1, []),), saved=ARMOUR_SAVED, foes=[], **kw)
        self.game.update(health=health, health_max=most)
        self.unhealed, self.scratch, self.pressed = unhealed, 0, False
        self.cost, self.both, self.helped, self.follows = cost, both, set(helped), follows
        self.nobody, self.hurt_in, self.shoots = nobody, hurt_in, shoots
        self.woken, self.stuck, self.stops, self.unread = woken, {332331} if stuck else set(), blocked, set(unread)
        self.standing, self.near, self.kind = set(FOES), [], kind
        self.wakes, self.jams, self.over, self.shuts = dict(WAKES), jams, [], shuts
        self.below, self.stays, self.afar, self.arrows, self.walled = below, stays, afar, arrows, set(walled)
        self.far, self.foot = set(), False      # who fights him out of reach; whether he stands at the foot of the stairs
        if meets:
            self.wakes.update({'dbg view walk %d %d' % TOMB_THROUGH[332329][1]: 331123, 'dbg goto ref 376620 walk path': None})
        if early:
            self.wakes.update({'dbg view walk 470 1573': 441380, 'dbg view walk 230 1569': None})

    def condition(self, cond, out):
        m = re.match(r'^dead "?([^"]+?)"?( timeout .+)?$', cond)
        if m:
            dead = sum(1 for r, (i, _) in FOES.items() if i == m.group(1) and r not in self.standing)
            return dead > 0, '%s: dead count %d' % (m.group(1), dead)
        return super().condition(cond, out)

    def run_step(self, no, text, tries=None):
        super().run_step(no, text, tries)
        if text.startswith('sleep ') and self.over:    # a walk by the forward key is over while he waits
            self.prev, self.over = self.say(self.over), []
        if text == 'sleep 1' and self.shoots and 441380 in self.near:   # aw_combat.c's readout of a shot, while he waits
            self.prev = self.say(['Combat: skeleton archer shoots (9 left)'])
        if text == 'sleep 3' and self.afar and self.foot and 441380 in self.near:
            self.prev = self.say(['Combat: skeleton archer shoots (9 left)'])

    def kill(self, ref):
        ident, name = FOES[ref]
        self.standing.discard(ref)
        self.near.remove(ref)
        self.far.discard(ref)
        self.game['hostile'] = bool(self.near)
        self.game['health'] = max(1, self.game['health'] - self.cost)
        return ['Event: Death (id: %s, reference %d)' % (ident, ref)] + (
            [] if ref in self.helped else ['Event: Killed by the player (id: %s, reference %d)' % (ident, ref)])

    def command(self, text, n):
        g = self.game
        if text == 'dbg goto point 222 1433 3456 walk path' and 452516 not in self.standing and 331123 in self.standing:
            g['health'], self.scratch = g['health'] - self.scratch, 0       # hurt on the way down, by no foe of the trial
        if text == 'dbg pos':       # aw_debug.c position, in whole units
            return ['position %d %d 3456 / movement 3' % tuple(self.stand or (513, 1616)),
                    'scene %s / no exterior coordinate transform' % g['map']]
        m = re.match(r'^dbg actorstate (\d+)$', text)      # aw_actorhealth_dbg.c, read only
        if m:
            n, lives = m.group(1), int(m.group(1)) in self.standing
            if int(n) in self.unread:
                return ['actorstate %s record none (unchanged since the game data)' % n,
                        'actorstate %s entity none (not loaded here)' % n]
            # the record stays when he leaves the room, the body's own lines do not (an unhurt one has no record: the same here)
            return ['actorstate %s record health %d.0 of 30.0 magicka 20.0 of 20.0 fatigue 1000.0 of 1000.0 dead %d died %d '
                    'changed %d combat 0' % (n, 30 * lives, not lives, not lives, not lives)] + (
                ['actorstate %s reading dead %d alive %d hurt 0 share 0' % (n, not lives, lives)]
                if g['map'] == 'ri8c361151ce' else ['actorstate %s entity none (not loaded here)' % n])
        if text == 'dbg goto ref 332329 walk path' and self.stops:
            self.stops -= 1
            return ['goto: start: door in_velothismall_ndoor_01 (342 of 954), reference 332329, base game, map ri8c361151ce '
                    '(Interior) at 656 1217 3312; by walk over the path grid',
                    'goto: done: failed: blocked: in_velothismall_ndoor_01 (342 of 954) the link from the room\'s point 50 to '
                    'the room\'s point 23 is blocked; at map ri8c361151ce, Interior, cell "Andrano Ancestral Tomb", local 209 '
                    '1437 3456, facing W 270 P:0; waypoint-assisted; route grid, 2 of 7 points walked, 0 seams, 0 side steps, '
                    '0 times round']
        for i, d in enumerate(TOMB_THROUGH):       # the forward key through a doorway: it arrives while he waits, or not at all
            if text == 'dbg view walk %d %d' % TOMB_THROUGH[d][1]:
                before = self.stand is not None and TOMB_FREE[0] <= self.stand[0] - TOMB_DOORS[d][0][0] <= TOMB_FREE[1]
                if self.jams or not before or self.room != i or d not in self.open_doors or d in self.held | self.stuck:
                    self.jams = max(0, self.jams - 1)
                    return ['Walk to: %d %d.' % TOMB_THROUGH[d][1]]
                self.room, self.stand, self.over = i + 1, TOMB_THROUGH[d][1], ['Walk to: reached.']
                foe = self.wakes.get(text)
                if foe in self.standing:
                    self.near.append(foe)
                    g['hostile'] = True
                    self.over.append('Event: Attack (attacker: %s, reference %d; cause: on sight)' % (FOES[foe][1], foe))
                return ['Walk to: %d %d.' % TOMB_THROUGH[d][1]]
        if text.startswith('dbg view walk ') and g['map'] == 'ri8c361151ce':
            self.foot = text == 'dbg view walk 208 1562'
            if self.foot and not self.stays and not self.afar:      # the way between them is open again
                self.far.discard(441380)
        ref = self.wakes.get(text)
        if (ref in self.standing and ref not in self.near and not (self.nobody and ref in (441380, 452515)) and
                g['map'] == 'ri8c361151ce'):
            self.near.append(ref)
            if ref in self.walled or ref == 441380 and self.below:
                self.far.add(ref)
            if ref == 441380 and self.below:
                self.below -= 1
                g['health'] -= self.arrows
            if ref == 441380 and self.both:
                self.near.append(452515)
            g['hostile'] = True
            seen = ['Event: Attack (attacker: %s, reference %d; cause: on sight)' % (FOES[r][1], r) for r in self.near]
            return (super().command(text, n) if 'view walk' in text else ['goto: start: walking']) + seen
        if text == 'dbg fightallhostiles once' and not self.near and g['map'] == 'seyda':
            g['hostile'] = False
            return ['dbg fightallhostiles: enemy 1: Rat (reference 9002, creature), 60 units away',
                    'dbg fightallhostiles: OK: all enemies down after 5.0 s: 1 enemy, 1 killed, 0 failed: 4 swings, 3 hits, '
                    '1 misses, 9 health dealt, 0 taken, 0 blocked, 0 heals; once']
        m = re.match(r'^dbg fightallhostiles once(?: (\d+) \d+)?$', text)
        if m and g['map'] == 'ri8c361151ce' and not set(self.near) - self.far:     # no one he can get at
            none = ': 0 swings, 0 hits, 0 misses, 0 health dealt, 0 taken, 0 blocked, 0 heals; normal play'
            if m.group(1) and not self.pressed or not self.near:     # out of the look's radius
                return ['dbg fightallhostiles: OK: done after 0.3 s: 0 enemies, 0 killed, 0 failed' + none]
            who = (FOES[self.near[0]][1], self.near[0])
            return ['dbg fightallhostiles: enemy 1: %s (reference %d), 210 units away' % who,
                    'dbg fightallhostiles: enemy 1: FAILED: %s (reference %d) not reached after 10.4 s' % who + none,
                    'dbg fightallhostiles: OK: done after 11.0 s: 1 enemy, 0 killed, 1 failed' + none]
        if text.startswith('dbg fightallhostiles once') and self.near:
            foes, out = [r for r in self.near if r not in self.far], []
            for i, r in enumerate(foes, 1):
                out += ['dbg fightallhostiles: enemy %d: %s (reference %d, %s), 40 units away' % (i, FOES[r][1], r, FOES[r][0])]
                out += self.kill(r)
            return out + ['dbg fightallhostiles: OK: all enemies down after 21.0 s: %d enemies, %d killed, 0 failed: 14 swings, '
                          '8 hits, 6 misses, 60 health dealt, 22 taken, 2 blocked, 0 heals; once' % (len(foes), len(foes))]
        if text == 'dbg rest healed' and self.woken and 441380 not in self.standing:
            self.woken, g['woken'] = False, True
        if text == 'dbg rest healed' and g.get('follower'):
            return ['Rest refused: enemies near: %s (reference %d, fighting you at 300 units)' % g['follower'],
                    'dbg rest: REFUSED: You can\'t rest here enemies are nearby.']
        if text == 'dbg npcattack 441380 noloot limit 30' and 441380 in self.near:
            return ['dbg npcattack: skeleton archer (reference 441380, skeleton archer), 60 units away; the limit 30 s'] + \
                self.kill(441380) + ['dbg npcattack: OK: skeleton archer (reference 441380) killed after 9.0 s: 7 swings, 5 hits, '
                                     '2 misses, 38 health dealt, 9 taken, 1 blocked, 0 heals; normal play']
        m = re.match(r'^dbg goto point (\d+) (\d+) \d+ walk path$', text)
        for i, d in enumerate((332331, 332329)):    # the walk to the place a door is used from, past the door before it
            if m and (int(m.group(1)), int(m.group(2))) == TOMB_DOORS[d][2][:2]:
                if i > self.room and (332331 not in self.open_doors or 332331 in self.held):
                    return ['goto: start: point %s %s; by walk over the path grid' % m.groups(),
                            'goto: done: failed: blocked: the hinged door Wooden Door (reference 332331) in the way']
                self.room, self.stand = i, TOMB_DOORS[d][2][:2]
        out = super().command(text, n)
        if text == 'dbg rest healed' and self.unhealed and any('nothing to heal' in x for x in out):
            g['health'] = g['health_max'] - self.unhealed
        if text == 'dbg interact ref 332331 walk path' and 332331 not in self.open_doors:   # closed again: free
            self.stuck.clear()
        if text == 'dbg interact ref 322676 walk path':     # who could not get at him stays behind in the tomb
            self.near, self.far, g['hostile'] = [], set(), False
        if text == 'dbg interact ref 322676 walk path' and self.follows and self.follows not in self.standing:
            g['hostile'], g['follower'] = True, (FOES[self.follows][1], self.follows)
        if text == 'dbg interact ref 148757 walk path':
            self.room, self.stand = 0, None
            if self.shuts and 331123 not in self.standing:
                self.open_doors.clear()
            if self.hurt_in:
                g['health'] = min(g['health'], 40)
        return out


class TrialTests(unittest.TestCase):

    def said(self, v, stage):
        return next(what for s, _, ok, what in v.report if s == stage and ok)

    def assertFails(self, lines, stage, words):
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage %s, outside the ladder): ' % stage), line)
        self.assertIn(words, line)
        return line

    def test_one_at_a_time_with_a_rest_after_each_passes(self):
        v, line = judge(TrialRun().log())
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), line + '\n' + '\n'.join(v.lines()))
        self.assertEqual(self.said(v, 'readyfirst'), 'ready: health 55 of 55; rests: 1')
        self.assertIn('health 55 of 55 at the way in, 35 of 55 at the way out; killed by the player: ancestor_ghost '
                      '(reference 441377, stage ghost)', self.said(v, 'ghost'))
        self.assertIn('skeleton archer (reference 441380, stage stairsone), skeleton_weak (reference 452515, stage stairstwo)',
                      self.said(v, 'stairstwo'))
        for stage in ('readyghost', 'readyone', 'readytwo', 'readythree', 'readyfour'):
            self.assertEqual(self.said(v, stage), 'ready: health 55 of 55; rests: 1')

    def test_ready_is_the_maximum_and_no_less(self):
        """52 of 55, the save's own health, is not ready, whatever the run's own step said; 55 of 55 is. In the run itself
        a health below the maximum stops it there, outside, before the door, with any maximum."""
        for most in (55, 60):
            lines = TrialRun(most=most, unhealed=1).log()
            line = self.assertFails(lines, 'readyfirst', 'assert health >= 100%')
            self.assertIn('health %d of %d' % (most - 1, most), line)
            self.assertFalse(any('echo ladder ghost:' in x and 'completed' in x for x in lines))
        whole = TrialRun().log()
        stage = next(i for i, x in enumerate(whole) if 'echo ladder readyfirst:' in x and 'completed' in x)
        here = [i for i, x in enumerate(whole)
                if i > stage and 'completed' in x and 'assert health ' in x and '(health 55 of 55)' in x][:2]   # the rest's, then its own
        hurt = [x.replace('(health 55 of 55)', '(health 52 of 55)') if i in here else x for i, x in enumerate(whole)]
        self.assertFails(hurt, 'readyfirst', 'not ready: health 52 of 55 before the next foe')
        self.assertTrue(judge(whole)[1].startswith('QUEST RESULT PASS: '))
        self.assertFails([x.replace('health 55 of 55', 'health 54 of 55') if 'assert health' in x else x for x in whole],
                         'readyfirst', 'not ready: health 54 of 55 before the next foe')
        # with no number printed there is nothing to compare: no pass
        self.assertFails([x.replace(' (health 55 of 55)', '') for x in whole], 'readyfirst', 'no completed assert health')

    def test_hurt_between_the_rest_and_the_first_foe_is_not_ready(self):
        self.assertFails(TrialRun(hurt_in=True).log(), 'ghost', 'not ready: health 40 of 55 at the way in')

    def test_both_at_once_leave_the_second_way_down_nothing_to_draw(self):
        lines = TrialRun(both=True).log()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), line)
        self.assertIn('tomb trial : nobody attacked on the way down ', lines)
        self.assertIn('skeleton_weak (reference 452515, stage stairsone)', self.said(v, 'stairsone'))

    def test_the_archer_is_first_when_it_shoots_at_the_corner(self):
        """Both came up; the archer's shot is read, so it is fought by name before the nearer one."""
        lines = TrialRun(both=True, shoots=True).log()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), line)
        first = next(x for x in lines if x.startswith('Event: Killed by the player') and 'ghost' not in x)
        self.assertIn('reference 441380', first)
        self.assertTrue(any(x.startswith('dbg npcattack: OK: skeleton archer') for x in lines))

    def done(self, lines, a, b=None):
        """The commands completed from the marker of stage A to that of stage B, those of the film's camera left out."""
        at = [next(i for i, x in enumerate(lines) if 'echo ladder %s:' % s in x and 'completed' in x) for s in (a, b) if s]
        found = [re.search(r'completed in \S+ s: (?:try \d+/\d+: )?(dbg .*?) at quests/main/', x) for x in lines[at[0]:at[1] if b else None]]
        return [m.group(1) for m in found if m and not m.group(1).startswith('dbg cam fight')]

    def test_who_stays_out_of_reach_of_the_corner_is_gone_after(self):
        """The archer saw him and ran to the corridor under the corner, as in the played run: six looks in a row find no one,
        a line says so, and with more than half his health he goes down the stairs, where it meets him. The leg stands by its
        death and by nothing before. When it shoots from the chamber's far end it is fought by name."""
        for afar, blow in ((False, 'dbg fightallhostiles once 165 30'), (True, 'dbg npcattack 441380 noloot limit 30')):
            lines = TrialRun(below=1, afar=afar).log()
            v, line = judge(lines)
            self.assertTrue(line.startswith('QUEST RESULT PASS: '), line)
            self.assertIn('skeleton archer (reference 441380, stage stairsone)', self.said(v, 'stairsone'))
            told = [lines.index('tomb trial : ' + x + ' ') for x in (
                'no one is within reach or falls at the corner, six looks in a row brought nobody down',
                'someone fights the player and no one is within reach of the corner or fell there', 'above half his health, down the stairs after it')]
            dead = next(i for i, x in enumerate(lines) if x.startswith('Event: Killed by the player (id: skeleton archer'))
            self.assertEqual(told + [dead], sorted(told + [dead]))
            did = self.done(lines, 'stairsone', 'readyone')
            a = did.index('dbg fightallhostiles once 85 20')
            self.assertEqual(did[a:a + 7], ['dbg fightallhostiles once 85 20'] * 6 + ['dbg view walk 513 1577'])
            down = [x for x in did[a + 6:] if x.startswith('dbg view walk ')]
            self.assertEqual(down, ['dbg view walk ' + x for x in ('513 1577', '396 1566', '248 1571', '208 1562')])
            b = did.index('dbg view walk 208 1562')
            self.assertEqual(did[b + 1:b + 3], [blow, 'dbg goto point 513 1616 3520 walk path'])
            self.assertEqual(lines.count('tomb trial : no one fights at the corner '), 1)     # the second way down's

    def stopped(self, lines, stage, next_stage, foes, most=55):
        """The run ended outside the tomb after the leg STAGE: rested, his health at its maximum read after the stop's own
        line, no marker of a later leg, and no door of the tomb used again."""
        line = self.assertFails(lines, stage, 'tomb trial stopped: unresolved, no death of %d or %d is on record after their leg' % foes)
        self.assertTrue(line.endswith(', health %d of %d' % (most, most)) or ', health %d of %d;' % (most, most) in line, line)
        at = next(i for i, x in enumerate(lines) if x.startswith('tomb trial stopped : unresolved'))
        self.assertTrue(any('echo ladder %s:' % next_stage in x and 'completed' in x for x in lines[:at]))
        self.assertFalse([x for x in lines[at:] if 'dbg goto' in x and 'completed' in x or 'dbg interact' in x and 'completed' in x])
        after = [x for x in lines if 'echo ladder ' in x and 'completed' in x]
        self.assertIn('echo ladder %s:' % next_stage, after[-1])
        rest = [x for x in lines[:at] if x.startswith('dbg rest: after: health %d/%d' % (most, most))]
        self.assertTrue(rest)
        return line

    def test_one_who_is_pressed_against_the_wall_ends_the_wait_at_the_corner(self):
        """The archer within the look's 85 units and out of his reach: each look finds one enemy, kills none and fails on one.
        Six such looks end the wait as six empty ones do; before, they ended nothing and the loop ran its 60 turns out."""
        run = TrialRun(below=1)
        run.pressed = True
        lines = run.log()
        self.assertTrue(judge(lines)[1].startswith('QUEST RESULT PASS: '), judge(lines)[1])
        self.assertIn('tomb trial : no one is within reach or falls at the corner, six looks in a row brought nobody down ', lines)
        did = self.done(lines, 'stairsone', 'readyone')
        a = did.index('dbg fightallhostiles once 85 20')
        self.assertEqual(did[a:a + 7], ['dbg fightallhostiles once 85 20'] * 6 + ['dbg view walk 513 1577'])
        at = next(i for i, x in enumerate(lines) if 'completed' in x and 'dbg fightallhostiles once 85 20' in x)
        self.assertIn('1 enemy, 0 killed, 1 failed', lines[at - 1])

    def test_the_limits_are_his_own_maximum(self):
        """With a maximum of 60: 28 is under half and he stays up, 31 is over it and he goes down; before the bonewalker 56 goes
        out to rest first. With fixed numbers from the save (27, 55) he went down with 28 and on with 56."""
        down = 'tomb trial : above half his health, down the stairs after it '
        for arrows, goes in ((32, False), (30, False), (29, True)):
            lines = TrialRun(most=60, below=1, arrows=arrows).log()
            self.assertEqual(down in lines, goes, arrows)
            if not goes:
                self.stopped(lines, 'stairsone', 'readyone', (441380, 452515), 60)
        for hurt, goes in ((4, True), (0, False)):
            run = TrialRun(most=60)
            run.scratch = hurt
            lines = run.log()
            self.assertEqual('tomb trial : hurt before the next foe, out to rest first ' in lines, goes, hurt)
            self.assertTrue(judge(lines)[1].startswith('QUEST RESULT PASS: '), judge(lines)[1])

    def test_at_half_his_health_he_walks_on(self):
        """The same with 25 of 55 left: he stays up and walks out, the leg is open, whatever the silence after it, and the run
        stops outside: neither of the two is dead."""
        lines = TrialRun(below=1, arrows=30).log()
        self.assertFails(lines, 'stairsone', "unresolved encounter: 0 of at least 1 killed by the player's own blow")
        self.stopped(lines, 'stairsone', 'readyone', (441380, 452515))
        self.assertIn('tomb trial : at half his health or less, he walks on and fights who comes to him ', lines)
        self.assertNotIn('tomb trial : above half his health, down the stairs after it ', lines)
        did = self.done(lines, 'stairsone', 'readyone')
        after = did[did.index('dbg fightallhostiles once 85 20'):]
        self.assertFalse([x for x in after if x.startswith(('dbg view walk', 'dbg npcattack', 'dbg fightallhostiles once 165'))])
        self.assertIn('dbg interact ref 322676 walk path', after)
        self.assertFalse(any(x.startswith('Event: Killed by the player (id: skeleton') for x in lines))

    def test_a_search_below_that_finds_no_one_ends(self):
        """It stays under the corner while he stands at the foot of the stairs: six looks there, a line, back up and out. No
        fight of it is counted, and the leg is open."""
        lines = TrialRun(below=1, stays=True).log()
        line = self.assertFails(lines, 'stairsone', "unresolved encounter: 0 of at least 1 killed by the player's own blow")
        self.assertIn('; who fought him was not reached: no one is within reach of the corner', line)
        did = self.done(lines, 'stairsone', 'readyone')
        self.assertEqual(did.count('dbg fightallhostiles once 165 30'), 6)
        self.assertEqual(lines.count('tomb trial : three looks at the foot of the stairs, and who fights the player is still alive '), 2)
        self.assertEqual([x for x in did[did.index('dbg view walk 208 1562') + 7:] if not x.startswith('dbg goto point')][:1],
                         ['dbg logtofile trial_out_one'])
        self.stopped(lines, 'stairsone', 'readyone', (441380, 452515))

    def test_who_fights_through_a_wall_holds_no_walk_up(self):
        """The hall's skeleton fights him from behind a wall on every walk: each walk is sent once more and arrives, the leg
        ends open by its own line, the way out is found, and the run stops there, rested, with the skeleton alive. Before,
        each of these loops stopped the walk for a fight that could bring nobody down, every two or three seconds, until its
        tries ran out."""
        lines = TrialRun(walled={452516}).log()
        self.assertFails(lines, 'hall', "unresolved encounter: 0 of at least 1 killed by the player's own blow")
        self.assertIn('tomb : someone fights the player and was not brought down, he walks on and fights who comes to him ', lines)
        self.assertIn('tomb trial : no one is within reach of who fights here, two fights in a row brought nobody down ', lines)
        self.assertIn('tomb trial : unresolved, the foe 452516 of this leg does not read dead ', lines)
        did = self.done(lines, 'hall', 'readythree')
        self.assertLessEqual(did.count('dbg fightallhostiles once'), 8)
        self.assertIn('dbg interact ref 322676 walk path', did)
        line = self.stopped(lines, 'hall', 'readythree', (452516, 452516))
        self.assertIn('; who fought him was not reached: no one is within reach of who fights here', line)

    def test_no_loop_of_the_tomb_stops_a_walk_for_every_fight(self):
        """The stop of a walk for a fight is written once, in the part that lets him walk on; every loop calls it."""
        parts = sorted((ROOT / 'tests/macros/quests/main').glob('seg_tomb*.awdbg'))
        self.assertGreater(len(parts), 9)
        stops = [p.stem for p in parts if 'dbg goto stop' in p.read_text(encoding='utf-8').splitlines()]
        self.assertEqual(stops, ['seg_tomb_fight_on'])
        trial = (ROOT / 'tests/macros' / (TRIAL + '.awdbg')).read_text(encoding='utf-8')
        self.assertNotIn('call quests/main/seg_walked_door_leg', trial)

    def test_he_turns_back_where_he_is_seen(self):
        """The archer sees him from afar as he comes round the corner: no step more toward it, back to the corner at once."""
        lines = TrialRun(early=True).log()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), line)
        seen = next(i for i, x in enumerate(lines) if x.startswith('Event: Attack (attacker: skeleton archer'))
        killed = next(i for i, x in enumerate(lines) if i > seen and x.startswith('Event: Killed by the player'))
        walked = [m.group(1) for m in (re.search(r'completed in \S+ s: dbg view walk (\d+ \d+) at ', x)
                                       for x in lines[seen:killed]) if m]
        self.assertEqual(walked, ['470 1573', '513 1577', '513 1577', '513 1577', '513 1616'])

    def test_a_health_with_a_fraction_is_read(self):
        """The engine prints a health with its fraction (16.4 of 55): read at the way out, and just below the maximum not
        ready; a health line that cannot be read is no pass, never the reading before it."""
        lines = TrialRun(cost=38.6).log()
        self.assertTrue(any('assert health > 0 (health 16.4 of 55)' in x for x in lines))
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), line)
        self.assertIn('health 55 of 55 at the way in, 16.4 of 55 at the way out', self.said(v, 'stairsone'))
        for shown, words in (('health 54.6 of 55', 'not ready: health 54.6 of 55 before the next foe'),
                             ('health unknown', 'no completed assert health > 0 that prints the health with its maximum')):
            at = [i for i, x in enumerate(lines) if 'completed' in x and 'assert health ' in x and '(health 55 of 55)' in x]
            stage = next(i for i, x in enumerate(lines) if 'echo ladder readyone:' in x and 'completed' in x)
            here = [i for i in at if i > stage][1]      # the stage's own line, after the rest's
            self.assertFails([x.replace('health 55 of 55', shown) if i == here else x for i, x in enumerate(lines)],
                             'readyone', words)

    def test_a_fight_is_counted_from_the_foes_first_act(self):
        """Five arrows on the way back to the corner, then a fight whose own line says 0 taken: the stage names the five,
        and one blow taken in the fight apart from them. Without the attack's line nothing is left out and the words say so."""
        shots = ['Combat: skeleton archer -> you: chance 118 roll 89 HIT 11.6 health (chop, swing 69%)',
                 'Combat: skeleton archer -> you: chance 119 roll 36 HIT 5.8 health (chop, swing 39%)',
                 'Combat: skeleton archer -> you: chance 118 roll 1 HIT 9.9 health KNOCKDOWN (chop, swing 61%)',
                 'Combat: skeleton archer -> you: chance 118 roll 95 BLOCKED (block 2/50) (chop, swing 72%)',
                 'Combat: skeleton archer -> you: chance 119 roll 86 HIT 6.7 health (chop, swing 44%)',
                 'Combat: skeleton archer -> you: chance 119 roll 25 HIT 4.4 health (chop, swing 31%)']
        fight = ['Combat: You -> skeleton archer: chance 49 roll 16 HIT 21.4 health (chop, swing 100%) [fatigue 1000 of '
                 '1000, health 17 of 38]']
        blow = ['Combat: skeleton archer -> you: chance 40 roll 0 HIT (block 97/50) 9.3 health (chop, swing 56%)']
        whole = TrialRun().log()
        seen = next(i for i, x in enumerate(whole) if x.startswith('Event: Attack (attacker: skeleton archer'))
        dead = next(i for i, x in enumerate(whole) if x.startswith('Event: Death (id: skeleton archer'))
        for extra, words in (([], '5 hits took 38.4 health, 38.4 of it before the first blow at it'),
                             (blow, '6 hits took 47.7 health, 38.4 of it before the first blow at it'),
                             (['Combat: Damage Health took 7.0 health from you in 1.1 s (health 48.0 left)'],
                              '5 hits took 38.4 health and spell effects 7, 38.4 of it before the first blow at it')):
            v, line = judge(whole[:seen + 1] + shots + whole[seen + 1:dead] + fight + extra + whole[dead:])
            self.assertTrue(line.startswith('QUEST RESULT PASS: '), line)
            self.assertIn('from the foe\'s first act to its death: skeleton archer (reference 441380): ' + words,
                          self.said(v, 'stairsone'))
        v, line = judge(whole[:seen] + shots + whole[seen + 1:dead] + fight + whole[dead:])
        self.assertIn('5 hits took 38.4 health, 38.4 of it before the first blow at it; no Event: Attack line of it, '
                      'counted from the stage\'s begin', self.said(v, 'stairsone'))

    def test_a_loss_that_no_line_tells_is_named(self):
        """The model's foes take 20 of 55 and print no hit: the stage says that its lines do not explain the loss, never a
        plain nothing taken; with the lines that add up to it, it says nothing more."""
        whole = TrialRun().log()
        self.assertIn('0 hits took 0 health, 0 of it before the first blow at it; the health read at the way in and out '
                      'differs from these lines by 20', self.said(judge(whole)[0], 'ghost'))
        seen = next(i for i, x in enumerate(whole) if x.startswith('Event: Attack (attacker: ')) + 1
        told = whole[:seen] + ['Combat: Damage Health took 7.0 health from you in 1.1 s (health 48.0 left)',
                               'Combat: ancestor_ghost -> you: chance 40 roll 2 HIT 13.0 health (chop, swing 56%)'] + whole[seen:]
        said = self.said(judge(told)[0], 'ghost')
        self.assertIn('ancestor_ghost (reference 441377): 1 hit took 13 health and spell effects 7, ', said)
        self.assertNotIn('differs', said)

    def test_a_rest_cut_short_is_never_read_as_rested(self):
        """dbg rest says OK after a rest that was cut short as well. With the next rest whole the stage passes and names the
        one cut short; with it as the last rest the stage is no pass, whatever the health."""
        lines = TrialRun(woken=True).log()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), line)
        self.assertEqual(self.said(v, 'readyone'), 'ready: health 55 of 55; rests: 2, cut short: 1 (interrupted after 1 of '
                                                   '4 hours (the wilderness roll))')
        whole = TrialRun().log()
        a = next(i for i, x in enumerate(whole) if 'echo ladder readyone:' in x and 'completed' in x)
        b = next(i for i, x in enumerate(whole) if 'echo ladder stairstwo:' in x and 'completed' in x)

        def cut(x):
            return re.sub(r'\b(\d+) of \1 hours passed', 'interrupted after 6 of 8 hours (the wilderness roll)', x)
        stage = [cut(x) for x in whole[a:b] if not x.startswith('dbg rest: OK: nothing to heal')]
        self.assertTrue(any('interrupted after 6 of 8 hours' in x for x in stage))
        self.assertTrue(any(x.startswith('dbg rest: OK (kind') for x in stage))
        self.assertFails(whole[:a] + stage + whole[b:], 'readyone',
                         'not rested: the last rest was cut short (interrupted after 6 of 8 hours (the wilderness roll))')
        self.assertFails(whole[:a] + [x.replace('(health 55 of 55)', '(health 46 of 55)') for x in stage] + whole[b:],
                         'readyone', 'not ready: health 46 of 55 before the next foe; the last rest was cut short: '
                                     'interrupted after 6 of 8 hours (the wilderness roll)')

    def uses(self, lines, *stages):
        """How often each hinged door was used between the markers of two stages."""
        at = [next(i for i, x in enumerate(lines) if 'echo ladder %s:' % s in x and 'completed' in x) for s in stages]
        found = [re.search(r'completed in \S+ s: (?:try \d+/\d+: )?dbg interact ref (3323(?:31|29)) walk path at ', x)
                 for x in lines[at[0]:at[1]]]
        return [int(m.group(1)) for m in found if m]

    def test_a_door_is_open_when_its_leaf_stands_open(self):
        """A leaf that something else held is used again until the list says it rests at 90 degrees; one that stands open is
        left alone: its use would close it. The list names a converted room's door CHIM and a map's own edict; a check for
        the word edict closed the open door of this tomb again on every second use, and the run stopped there."""
        for kind in ('CHIM', 'edict'):
            for stuck, times in ((False, 1), (True, 3)):
                lines = TrialRun(stuck=stuck, kind=kind).log()
                v, line = judge(lines)
                self.assertTrue(line.startswith('QUEST RESULT PASS: '), (kind, stuck, line))
                self.assertEqual(self.uses(lines, 'hall', 'readythree'), [332331] * times, (kind, stuck))
                self.assertEqual(self.uses(lines, 'bonewalker', 'readyfour'), [332329], (kind, stuck))
                self.assertTrue(any(x.startswith('tomb trial : the door 332331 stands open already') for x in lines))

    def test_the_last_leg_leaves_the_doors_that_stand_open_alone(self):
        """Both doors were opened on the visits before: on the road to the skull neither is used, and each leg stands. Shut
        again meanwhile, each is opened once."""
        lines = TrialRun().log()
        self.assertTrue(judge(lines)[1].startswith('QUEST RESULT PASS: '))
        self.assertEqual(self.uses(lines, 'tombroad', 'skull'), [])
        for ref in (332331, 332329):
            self.assertIn('tomb : the door %d stands open already ' % ref, lines)
        lines = TrialRun(shuts=True).log()
        self.assertTrue(judge(lines)[1].startswith('QUEST RESULT PASS: '), judge(lines)[1])
        self.assertEqual(self.uses(lines, 'tombroad', 'skull'), [332331, 332329])

    def test_every_door_is_used_from_outside_its_leafs_swing(self):
        """The leaf turns round its hinge; from each side of each door the place it is used from is clear of it at every
        degree, and so is every place within 12 units, where a walk may end."""
        near = [(x, y) for x in range(-12, 13, 3) for y in range(-12, 13, 3) if x * x + y * y <= 144]
        for ref, (hinge, leaf, swing, other) in TOMB_DOORS.items():
            for at in (swing, other):
                self.assertGreater(leaf_gap(ref, at), 13, (ref, at))
                self.assertGreater(min(leaf_gap(ref, (at[0] + x, at[1] + y)) for x, y in near), 1, (ref, at))
        # where the leaf stood against the player in play, before this
        for ref, at in ((332331, (256, 1426)), (332331, (247, 1430)), (332329, (634, 1236))):
            self.assertEqual(leaf_gap(ref, at), 0, (ref, at))

    def test_the_trial_uses_each_door_from_its_place_and_reads_its_hinge(self):
        steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (TRIAL + '.awdbg'))]
        uses = [i for i, x in enumerate(steps) if re.match(r'^dbg interact ref 3323\d\d walk path$', x)]
        self.assertGreaterEqual(len(uses), 6)
        for i in uses:
            ref = int(steps[i].split()[3])
            hinge, _, swing, _ = TOMB_DOORS[ref]
            self.assertEqual(steps[i - 2], 'dbg view walk %d %d' % swing[:2])
        opened = [x for x in steps if x.startswith('until line "90/90 deg')]
        self.assertEqual(set(opened), {'until line "90/90 deg lock 0 at %d %d %d" tries 6' % TOMB_DOORS[r][0]
                                       for r in (332331, 332329)})
        self.assertFalse([x for x in steps if 'edict' in x and x.startswith(('if ', 'until '))])

    def test_a_leg_whose_walk_stopped_is_unresolved_and_the_run_stops_outside(self):
        """Both walks to the hall's skeleton stop in the doorway and no one fights there: no credit, a line of its own, out,
        rested, and no further leg with the skeleton alive behind the first door."""
        lines = TrialRun(blocked=2).log()
        self.assertIn('tomb trial : unresolved, the foe 452516 of this leg does not read dead ', lines)
        line = self.stopped(lines, 'hall', 'readythree', (452516, 452516))
        self.assertIn('unresolved encounter: 0 of at least 1 killed by the player\'s own blow (Event: Killed by the player): open: '
                      'skeleton_weak 452516; a walk of the stage failed: ', line)

    def test_a_fight_before_the_next_foe_is_rested_off(self):
        """Hurt in the bonewalker's leg before he meets it: out, rested, in again. With no such rest the leg earns nothing."""
        run = TrialRun()
        run.scratch = 20
        lines = run.log()
        self.assertTrue(judge(lines)[1].startswith('QUEST RESULT PASS: '), judge(lines)[1])
        killed = next(i for i, x in enumerate(lines) if 'echo ladder bonewalker: leg 1' in x and 'completed' in x)
        met = next(i for i, x in enumerate(lines) if i > killed and x.startswith('Event: Attack (attacker: ')
                   and 'reference 331123' in x)
        between = lines[killed:met]
        self.assertIn('tomb trial : hurt before the next foe, out to rest first ', between)
        self.assertTrue(any(x.startswith('dbg rest: after: health 55/55') for x in between))
        # another foe of the leg killed before it, by hand, and no whole health read after that
        k = next(i for i, x in enumerate(lines) if i > killed and 'assert health > 0' in x and 'completed' in x)
        two = lines[:k + 1] + ['Event: Killed by the player (id: rat, reference 9002)'] + lines[k + 1:]
        hurt = [x.replace('(health 55 of 55)', '(health 35 of 55)') if k < i <= met + 1 and 'assert health' in x else x
                for i, x in enumerate(two)]
        self.assertFails(hurt, 'bonewalker', 'bonewalker 331123 was met after another fight of the leg with no health at its '
                                             'maximum read between them: reference 9002 killed before it, then health 35 of 55')

    def test_a_walk_that_stopped_is_sent_once_more_and_the_leg_stands(self):
        """The first walk on the grid stops in the open doorway, as it did twice in play: the walker does not try again by
        itself, so the macro sends it once more; the skeleton is met in its own leg and the run passes."""
        lines = TrialRun(blocked=1).log()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), line)
        self.assertIn('tomb trial : the foe 452516 is not dead after the walk, the walk once more ', lines)
        self.assertIn('tomb trial : the foe 452516 lies dead ', lines)
        self.assertFalse(any(x.startswith('tomb trial : unresolved') for x in lines))
        whole = TrialRun().log()
        self.assertFalse(any(x.startswith('tomb trial : the foe') and 'once more' in x for x in whole))

    def test_an_opened_door_is_gone_through_by_the_forward_key(self):
        """After a door is opened the next step is the walk by the forward key through its doorway, before any walk on the
        grid through it: 332331 on the way to the second skeleton and to the second door, 332329 on the way to the
        bonewalker; on the road to the skull 332331, before the walk to the second door, which stops the run when it ends
        behind the first."""
        text = (ROOT / 'tests' / 'macros' / (TRIAL + '.awdbg')).read_text(encoding='utf-8')
        calls = [x.split()[1:] for x in text.split('\n') if x.startswith('call quests/main/')]
        legs = {}
        for c in calls:
            if c[0] == 'quests/main/seg_door_leg':
                stage = legs.setdefault(c[1], [])
            elif c[0].startswith('quests/main/seg_tomb_trial_') and legs:
                stage.append([c[0].split('seg_tomb_trial_')[1]] + c[1:])
        for stage, foe, doors in (('hall', '452516', [332331]), ('bonewalker', '331123', [332331, 332329])):
            last = next(i for i, c in enumerate(legs[stage]) if c[0] == 'foe' and c[2] == foe)
            want = []
            for d in doors:
                want += [['door', str(d)], ['through', str(d)]]
            got = legs[stage][last - len(want):last]
            self.assertEqual([c[:2] for c in got], want, stage)
            for c in got[1::2]:
                self.assertEqual(c[2:], ['%d' % n for p in TOMB_THROUGH[int(c[1])] for n in p])
        road = [c for c in calls if c[0].startswith(('quests/main/seg_tomb_door', 'quests/main/seg_tomb_trial_through'))][-3:]
        self.assertEqual([c[0].split('/')[-1] + ' ' + (c[2] if 'trial' not in c[0] else c[1]) for c in road],
                         ['seg_tomb_door 332331', 'seg_tomb_trial_through 332331', 'seg_tomb_door 332329'])
        self.assertEqual(road[1][2:], ['%d' % n for p in TOMB_THROUGH[332331] for n in p])

    def test_the_way_through_lies_inside_the_doorway(self):
        """From every place a walk to the door's stand may end at, the walk to the point before the doorway (over 12 units
        short of it) and on to the point past it crosses the doorway inside the width his box has there."""
        for ref, (before, past) in TOMB_THROUGH.items():
            (hx, hy, _), _, stand, other = TOMB_DOORS[ref]
            self.assertGreater(before[1] - hy, 24, ref)          # clear of the leaf's hinge side and of the frame
            self.assertGreater(leaf_gap(ref, past), 13, ref)     # a use from there would find him out of its way
            self.assertLess(math.dist(past, other[:2]), 13, ref)
            for dx in range(-12, 13, 3):
                for dy in range(-12, 13, 3):
                    if dx * dx + dy * dy > 144:
                        continue
                    x, y = stand[0] + dx, stand[1] + dy
                    d = math.dist((x, y), before)
                    x, y = before[0] - 12 * (before[0] - x) / d, before[1] - 12 * (before[1] - y) / d
                    for at in (hy + 10, hy - 11):
                        t = (y - at) / (y - past[1])
                        self.assertTrue(TOMB_FREE[0] <= x + t * (past[0] - x) - hx <= TOMB_FREE[1], (ref, dx, dy, at))

    def test_held_in_the_doorway_he_tries_again_and_then_the_grid(self):
        """The forward key held in the doorway: back before it and once more; held twice, the walk on the grid is still
        sent, and nothing stops the run."""
        once, twice = TrialRun(jams=1).log(), TrialRun(jams=2).log()
        for lines in (once, twice):
            v, line = judge(lines)
            self.assertTrue(line.startswith('QUEST RESULT PASS: '), line)
        self.assertIn('tomb trial : through the doorway of 332331 on the second try ', once)
        self.assertNotIn('tomb trial : held in the doorway of 332331 twice, the walk on the path grid is next ', once)
        self.assertIn('tomb trial : held in the doorway of 332331 twice, the walk on the path grid is next ', twice)
        free = TrialRun().log()
        self.assertEqual(sum(x == 'tomb trial : through the doorway of 332331 ' for x in free), 3)
        self.assertEqual(sum(x == 'tomb trial : through the doorway of 332329 ' for x in free), 1)
        self.assertFalse(any('yet, once more from before it' in x and x.startswith('tomb trial :') for x in free))

    def test_the_log_says_where_he_stood_on_both_sides_of_a_doorway(self):
        """The floor in the doorway of 332331 held him at Y 1413 to 1401. Each way through it prints his place before it and
        past it; held, the place he stands at, and no line says he is through."""
        through = 'tomb trial : through the doorway of 332331 '

        def rows(lines):        # the places printed by each call of the part for 332331, with its line
            found, entry = [], (ROOT / 'tests/macros' / (TRIAL + '.awdbg')).read_text(encoding='utf-8').splitlines()
            calls = {k for k, x in enumerate(entry, 1) if x.startswith('call quests/main/seg_tomb_trial_through 332331 ')}
            for i, x in enumerate(lines):
                m = re.search(r'completed in \S+ s: dbg pos at quests/main/tomb_trial\w+\.awdbg:(\d+)', x)
                if m and int(m.group(1)) in calls:
                    y = next(int(r.group(1)) for r in (re.match(r'position \d+ (\d+) ', z) for z in reversed(lines[:i])) if r)
                    found.append(y)
            return found
        free = TrialRun().log()
        ys = rows(free)
        self.assertEqual(free.count(through), 3)
        self.assertEqual(len(ys), 6)
        self.assertTrue(all(y > 1413 for y in ys[::2]) and all(y < 1401 for y in ys[1::2]), ys)
        held = TrialRun(jams=2).log()
        self.assertEqual(held.count(through), 2)
        self.assertTrue(all(y >= 1401 for y in rows(held)[:4]), rows(held))

    def test_a_foe_behind_the_door_is_fought_at_once(self):
        """The bonewalker attacks as he comes through: fought before any further walk, and the leg is credited."""
        lines = TrialRun(meets=True).log()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), line)
        met = next(i for i, x in enumerate(lines) if x.startswith('Event: Attack') and 'reference 331123' in x)
        killed = next(i for i, x in enumerate(lines) if x == 'Event: Killed by the player (id: bonewalker, reference 331123)')
        between = [m.group(1) for m in (re.search(r'completed in \S+ s: (dbg .*?) at quests/main/', x) for x in lines[met:killed]) if m]
        self.assertEqual(between, ['dbg pos', 'dbg cam fight'])     # the place read, at once; no walk
        self.assertIn('tomb trial : the foe 331123 is dead already ', lines)

    def test_a_foe_that_cannot_be_read_is_never_called_dead(self):
        lines = TrialRun(unread=(331123,)).log()
        self.assertIn('tomb trial : unresolved, the foe 331123 of this leg does not read dead ', lines)
        self.assertNotIn('tomb trial : the foe 331123 lies dead ', lines)
        self.stopped(lines, 'bonewalker', 'readyfour', (331123, 331123))

    def test_every_leg_left_open_stops_the_run_outside(self):
        """Each foe in turn fights him from where he cannot get at it: out, rested to his maximum, the stop's line, no leg
        after it. The two by the stairs: one dead is enough after the first leg, both are asked after the second."""
        for ref, stage, after, foes in ((441377, 'ghost', 'readyghost', (441377, 441377)),
                                        (452516, 'hall', 'readythree', (452516, 452516)),
                                        (331123, 'bonewalker', 'readyfour', (331123, 331123)),
                                        (452515, 'stairstwo', 'readytwo', (452515, 452515))):
            self.stopped(TrialRun(walled={ref}).log(), stage, after, foes)
        whole = TrialRun().log()
        self.assertEqual([x for x in whole if 'the next leg may begin' in x and x.startswith('tomb trial')],
                         ['tomb trial : the foe %d of the leg before is dead, the next leg may begin ' % r
                          for r in (441377, 441380, 441380, 452515, 452516, 331123)])

    def test_a_foe_of_its_own_leg_needs_no_second_way_out(self):
        lines = TrialRun().log()
        self.assertIn('tomb trial : the foe 452516 lies dead ', lines)
        self.assertNotIn('tomb trial : hurt before the next foe, out to rest first ', lines)
        self.assertFalse(any('unresolved' in x and 'completed' in x for x in lines))

    def test_the_fights_are_filmed_from_outside(self):
        """Every fight the trial's own parts start lies between dbg cam fight and its end, in a run with every kind of leg;
        nothing else of the trial moves the camera. The three parts of the quest chain it ends with, its two hinged doors and the
        skull, are played as the chain plays them, without it. The camera may be on: the automated fight aims from the player's own eye (the engine's
        crosshair, tests/test_fight_camera_aim.py), not from the view that is drawn."""
        pick = (ROOT / 'engine/aga/src/aw_inspect.c').read_text(encoding='latin-1')
        self.assertIn('if(own)AW_PlayerBlowView(', pick)
        entry = (ROOT / 'tests/macros' / (TRIAL + '.awdbg')).read_text(encoding='utf-8').splitlines()
        chain = {k for k, x in enumerate(entry, 1) if x.startswith(('call quests/main/seg_tomb_door ', 'call quests/main/seg_tomb_skull'))}
        self.assertEqual(len(chain), 3)
        for run, least in ((TrialRun(), 5), (TrialRun(below=1), 5), (TrialRun(below=1, afar=True), 5),
                           (TrialRun(walled={452516}), 3), (TrialRun(blocked=2), 3)):       # (these two end outside after the hall)
            lines = [m.group(1) for m in (re.search(r'completed in \S+ s: (?:try \d+/\d+: )?(dbg (?:cam|camera|fightallhostiles|'
                                                    r'npcattack)\b.*) at quests/main/tomb_trial\w+\.awdbg:(\d+)', x)
                                          for x in run.log()) if m and int(m.group(2)) not in chain]
            self.assertEqual({x for x in lines if ' cam' in x}, {'dbg cam fight', 'dbg cam fight off'})
            on, seen = False, 0
            for x in lines:
                on = {'dbg cam fight': True, 'dbg cam fight off': False}.get(x, on)
                if x.startswith(('dbg fightallhostiles once', 'dbg npcattack')):
                    self.assertTrue(on, x)
                    seen += 1
            self.assertGreaterEqual(seen, least)
            self.assertFalse(on)

    def test_what_the_fight_camera_looks_at(self):
        """Why the fight must not aim through it, with the camera's own angles from the engine: at the gaps the skeletons stood at in play
        (15 to 25) its middle ray meets no skeleton from either side, and the ghost at every distance of a blow."""
        text = (ROOT / 'engine/aga/src/aw_cam.h').read_text(encoding='latin-1')
        side, tilt = (float(re.search(r'#define AW_CAM_FIGHT_%s ([\d.]+)f' % w, text).group(1)) for w in ('SIDE', 'PITCH'))
        for gap in (15, 17, 19, 21, 23, 25):
            self.assertFalse(any(fight_camera_meets(TOMB_BOXES['skeleton'], gap, s, tilt) for s in (side, -side)), gap)
        for gap in (10, 14, 18, 22, 27):
            self.assertTrue(all(fight_camera_meets(TOMB_BOXES['ancestor_ghost'], gap, s, tilt) for s in (side, -side)), gap)
        self.assertTrue(fight_camera_meets(TOMB_BOXES['skeleton'], 19, 0, tilt))       # a view along his own line meets it

    def test_a_foe_left_open_names_the_walk_that_failed(self):
        whole = TrialRun(helped=(452516,)).log()
        at = next(i for i, x in enumerate(whole) if 'echo ladder hall:' in x and 'completed' in x)
        self.assertFails(whole[:at + 1] + ['goto: done: failed: blocked: the link from the room\'s point 50 to the room\'s '
                                           'point 23 is blocked; at map ri8c361151ce, Interior'] + whole[at + 1:], 'hall',
                         'open: skeleton_weak 452516; a walk of the stage failed: ')

    def test_nobody_on_the_stairs_and_another_hands_kill_are_no_pass(self):
        lines = TrialRun(nobody=True).log()
        self.assertIn('tomb trial : nobody attacked on the way down ', lines)
        self.stopped(lines, 'stairsone', 'readyone', (441380, 452515))
        self.assertFails(lines, 'stairsone', '0 of at least 1 killed by the player\'s own blow (Event: Killed by the player): '
                                             'open: skeleton archer 441380, skeleton_weak 452515')
        self.assertFails(TrialRun(helped=(452516,)).log(), 'hall', 'open: skeleton_weak 452516')

    def edited(self, stage, *pairs, log=None):
        """The log with each (OLD, NEW) done once inside the stage STAGE: NEW a line or a list in the place of OLD."""
        lines = list(log or TrialRun().log())
        at = next(i for i, x in enumerate(lines) if 'echo ladder %s:' % stage in x and 'completed' in x)
        for old, new in pairs:
            k = next(i for i, x in enumerate(lines) if i > at and x == old)
            lines[k:k + 1] = [new] if isinstance(new, str) else new
        return lines

    def test_a_kill_line_of_another_id_is_no_kill_of_the_foe(self):
        """The hall's skeleton by its reference and by its record id: the line with its reference and another id earns nothing,
        nor does a kill line with no death of that same one beside it."""
        kill = 'Event: Killed by the player (id: %s, reference 452516)'
        self.assertFails(self.edited('hall', (kill % 'skeleton_weak', kill % 'bonewalker')), 'hall',
                         'open: skeleton_weak 452516; not counted: the kill line of reference 452516 names bonewalker, not '
                         'skeleton_weak')
        death = 'Event: Death (id: %s, reference %d)'
        for other in (death % ('bonewalker', 452516), death % ('skeleton_weak', 452515), []):
            self.assertFails(self.edited('hall', (death % ('skeleton_weak', 452516), other)), 'hall',
                             'not counted: no Event: Death line of skeleton_weak 452516 beside its kill line')
        v, line = judge(self.edited('hall', (kill % 'skeleton_weak', kill % 'SKELETON_weak')))    # an id in either case
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), line)

    def test_a_foe_that_lives_after_its_kill_line_is_not_dead(self):
        """The hall's own kill, then a line that says the same skeleton lives: no credit."""
        kill = 'Event: Killed by the player (id: skeleton_weak, reference 452516)'
        for after in ('Event: Attack (attacker: skeleton, reference 452516; cause: on sight)',
                      'actorstate 452516 reading dead 0 alive 1 hurt 0 share 0',
                      'actorstate 452516 reading dead 0 alive 0 hurt 0 share 0',
                      'dbg fightallhostiles: enemy 2: skeleton (reference 452516, skeleton_weak), 60 units away',
                      'tomb trial : unresolved, the foe 452516 of this leg does not read dead '):
            self.assertFails(self.edited('hall', (kill, [kill, after])), 'hall', 'not counted: skeleton_weak 452516 is alive or '
                             'unread after its kill line: ' + after.rstrip())
        for after in ('Event: Attack (attacker: skeleton, reference 452515; cause: on sight)',       # another one's
                      'actorstate 452516 reading dead 1 alive 0 hurt 0 share 0'):
            v, line = judge(self.edited('hall', (kill, [kill, after])))
            self.assertTrue(line.startswith('QUEST RESULT PASS: '), line)

    def test_an_earlier_kill_earns_a_later_leg_nothing(self):
        """The hall's skeleton came up to the corner and died there: the hall's leg met no one. The same when the hall leaves it
        open or reads it alive. Only the two by the stairs are one fight over two legs."""
        early = ['Event: Attack (attacker: skeleton, reference 452516; cause: on sight)',
                 'Event: Death (id: skeleton_weak, reference 452516)',
                 'Event: Killed by the player (id: skeleton_weak, reference 452516)']
        archer = 'Event: Attack (attacker: skeleton archer, reference 441380; cause: on sight)'
        whole = TrialRun().log()
        own = early + [x for x in whole if x.startswith('dbg fightallhostiles: enemy ') and 'reference 452516' in x]
        for line, words in ((early[2], 'skeleton_weak 452516 was killed in the stage stairsone, which is no fight of this leg'),
                            ('actorstate 452516 reading dead 0 alive 1 hurt 0 share 0',
                             'skeleton_weak 452516 is alive or unread after its kill line: actorstate 452516 reading dead 0'),
                            ('tomb trial : unresolved, the foe 452516 of this leg does not read dead ',
                             'skeleton_weak 452516 is alive or unread after its kill line: tomb trial : unresolved')):
            lines = [x.replace('actorstate 452516 reading dead 0 alive 1', 'actorstate 452516 reading dead 1 alive 0')
                     for x in self.edited('hall', *[(x, []) for x in own], log=whole)]
            at = next(i for i, x in enumerate(lines) if 'echo ladder hall:' in x and 'completed' in x)
            if line != early[2]:
                lines[at + 1:at + 1] = [line]
            k = next(i for i, x in enumerate(lines) if x == archer)        # both come up at once, this one dies second
            lines[k:k] = early[:1]
            k = next(i for i, x in enumerate(lines) if x == 'Event: Killed by the player (id: skeleton archer, reference 441380)')
            lines[k + 1:k + 1] = early[1:]
            self.assertFails(lines, 'hall', words)

    def test_the_pair_by_the_stairs_is_carried_over(self):
        """Both die in the first leg: the second counts them, unless something in it says that one lives. A first leg that was
        not credited ends the verdict."""
        whole = TrialRun(both=True).log()
        v, line = judge(whole)
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), line)
        at = next(i for i, x in enumerate(whole) if 'echo ladder stairstwo:' in x and 'completed' in x)
        for after in ('Event: Attack (attacker: skeleton, reference 452515; cause: on sight)',
                      'actorstate 452515 reading dead 0 alive 1 hurt 0 share 0'):
            self.assertFails(whole[:at + 1] + [after] + whole[at + 1:], 'stairstwo', 'not counted: skeleton_weak 452515 is alive or '
                             'unread after its kill line: ' + after)
        first = next(i for i, x in enumerate(whole) if 'echo ladder stairsone:' in x and 'completed' in x)
        k = next(i for i, x in enumerate(whole) if i > first and 'assert health > 0' in x and '(health 55 of 55)' in x)
        hurt = list(whole)
        hurt[k] = hurt[k].replace('(health 55 of 55)', '(health 54 of 55)')       # the first leg not ready, so not credited
        self.assertFails(hurt, 'stairsone', 'not ready: health 54 of 55 at the way in')

    def test_a_foe_that_follows_him_out_stops_the_run_by_its_own_line(self):
        for ref, words in ((441380, 'a skeleton of the tomb followed the player out of its door'),
                           (441377, 'the ancestor ghost followed the player out of the tomb'),
                           (331123, 'a bonewalker of the tomb followed the player out of its door')):
            lines = TrialRun(follows=ref).log()
            stage = {441377: 'readyghost', 441380: 'readyone', 331123: 'readyfour'}[ref]
            line = self.assertFails(lines, stage, 'tomb trial stopped: ' + words)
            self.assertIn('the rest window: ', line)
            self.assertIn('Rest refused: enemies near: %s (reference %d' % (FOES[ref][1], ref), '\n'.join(lines))

    def test_the_trial_stays_aside_heals_by_rest_only_and_spends_nothing(self):
        import json
        import macro_library as ml
        e = ml.Library(ROOT).get(TRIAL)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'armour_worn', 'from': ARM})
        chain = json.loads((ROOT / 'tests/macros/main-chain.json').read_text(encoding='utf-8'))
        self.assertIn(TRIAL, [a['entry'] for a in chain['aside']])
        self.assertNotIn(TRIAL, [r['entry'] for r in chain['rungs']])
        mine = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (TRIAL + '.awdbg'))]
        self.assertEqual([t for t in mine if '->' in t and 'getitemcount' not in t], [])
        self.assertEqual([t for t in mine if re.match(r'^dbg (tp|give|god|coc|recall|barter|heal|sethealth)\b', t)
                          or re.search(r'\b(auto|tp)\b path$', t) or t.startswith('aw_inventory use')], [])
        # each foe's stage lies between two of readiness, and the first foe after one
        stages = ql.QUESTS[TRIAL]['stages']
        for i, s in enumerate(stages):
            if s['kind'] == 'foe':
                self.assertEqual((stages[i - 1]['kind'], stages[i + 1]['kind']), ('ready', 'ready'), s['id'])
        self.assertEqual(sorted(r for s in stages if s['kind'] == 'foe' for r in s['foes']),
                         [331123, 441377, 441380, 441380, 452515, 452515, 452516])


if __name__ == '__main__':
    unittest.main()
