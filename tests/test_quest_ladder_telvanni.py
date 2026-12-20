"""The Telvanni Hortator's rungs of the main quest's ladder (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rungs 60 onward):
their places, the run models that play them (DrathaVoteRun, AryonVoteRun, TelvanniKitRun) and their tests. They use
the models, tables and helpers of tests/test_quest_ladder.py and, for rung 53's model, rung 57's save and places (the
Molag road's rocks and ash trees, the way from Hleras Gidren's door into Wolverine Hall), of
tests/test_quest_ladder_zainab.py (imported by name; their test cases are reached as tql.NAME and tqz.NAME, never imported, so that discovery runs each
once) and add their rows to its tables (PLACES, ROOMS, BEHIND, RIDES); the section left that module when it reached the
release's text limit (tools/release.py TEXT_LIMIT)."""
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / p) for p in ('tests', 'tools', 'src')]
import test_quest_ladder as tql  # noqa: E402
import test_quest_ladder_zainab as tqz  # noqa: E402
from test_quest_ladder import (ARYON, AZURA, BEHIND, BRIBES_PAID, DAYNALI_REF, DRATHA, ERABENIMSUN, KIT, LOWER_TOWER,
                               MERCHANT_GOLD, PLACES, RIDES, ROOMS, ROOT, SEDYNI_REF, STRIDER_ROWS, TITLES, TONAS_REF,
                               TOWER_DOOR,
                               TOWER_OUT, VOS_SIGN, WARES, a2_4, chain_lines, gold_floor, held_by, judge, ledger,
                               ql, ranks_at, saved_gold, script_lines, stage_fare, stage_sales, stage_trades,
                               trade_terms)  # noqa: E402
from test_quest_ladder_zainab import (GIDREN_DOOR, INIEL_REF, MOLAG, SHRINE, SHRINE_DOOR, SHRINE_HALL_DOOR,
                                      WH_GUILD_DOOR, ZainabTaskRun)  # noqa: E402


DRATHA_STEPS = 838   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 60's places (Morrowind.esm; the maps the dev8 build's world manifest and room table give): the Wise Woman's
# yurt's door in the Erabenimsun camp (to 109739.7 -3907.8 634.5 in cell 13,-1), the eight things on the ground the
# road south over the Molag Amur runs between (cells 13,-2 to 12,-8: the one road of the Telvanni and Erabenimsun
# rungs; the seven rocks and ash trees as rung 57's module has them, its region the cells' RGNN, Molag Mar Region,
# whose name the game shows is Molag Amur Region; the goto's kind word "thing"), in Molag Mar the Waistworks' west door
# (to -2287.5 904.8 -866.8 in the Waistworks), Vasesius Viciulus's door (to 3847.1 4282.6 16273.0 in his shop), him and
# his door out (to 1275.7 137.1 -874.7), the Waistworks' south-east door out (to 113279.6 -62447.4 1876.9 in cell
# 13,-8), the Redoran Stronghold's door (to 4151.4 3581.1 15312.0 in the Stronghold), Hakar the Candle and the
# Stronghold's door out (to 112154.0 -62378.4 2128.0), the three boats' masters, in Tel Mora's Lower Tower the desk
# south of the open middle, Gelduin on the upper
# floor, its upper door (to 108224.7 118139.0 1572.3 in cell 13,14) and the sack of ingredients under the middle, the
# Upper Tower's door from the walk (to -645.1 110.7 161.2 in the tower), Dratha and her tower's low door (to 107332.7
# 119095.2 1862.9), the Lower Tower's upper door from the walk (to 567.0 624.4 721.8); the open world's locals the
# global less the cell's centre, over 4, the rooms' the master over 4 (no recentre)
MANIRAI_YURT, UPPER_TOWER = 'rifc8a9ce4a6', 'ri97a699639e'
ERAB_WISE_OUT, DILAMI_REF, RINDRAL_REF, NIRELI_REF, GALS_REF = 130584, 273857, 273856, 470780, 262172
MOLAG_ROAD = (389066, 389125, 389203, 385984, 385995, 392667, 392798)
DESK, GELDUIN, POD_DOOR, SACK = 361734, 361700, 361826, 361740
UPPER_DOOR, DRATHA_REF, UPPER_OUT, LOWER_HIGH_DOOR = 162881, 362289, 362361, 162888
WAISTWORKS, VASESIUS_SHOP, STRONGHOLD = 'rida181732ba', 'ridd05bf74e4', 'ri0eabfb9ab6'
WEST_DOOR, VASESIUS_DOOR, VASESIUS_REF, VASESIUS_OUT, WAIST_OUT = 186202, 345703, 248440, 248441, 345590
HOLD_DOOR, HAKAR_REF, HOLD_OUT = 186213, 248395, 234063
ROOMS[MANIRAI_YURT] = "Erabenimsun Camp, Wise Woman's Yurt"
ROOMS[UPPER_TOWER] = 'Tel Mora, Upper Tower'
ROOMS[WAISTWORKS] = 'Molag Mar, Waistworks'
ROOMS[VASESIUS_SHOP] = 'Molag Mar, Vasesius Viciulus: Trader'
ROOMS[STRONGHOLD] = 'Molag Mar, Redoran Stronghold'
PLACES[ERAB_WISE_OUT] = ('door', 'in_ashl_door_01', MANIRAI_YURT, None, None, '4 112 -40', None)
PLACES[DILAMI_REF] = ('person', 'dilami androm', 'vf2010', '12,-8', MOLAG, '265 731 363', '103459 -58515 1452')
PLACES[WEST_DOOR] = ('door', 'ex_velothi_loaddoor_01', 'vf2080', '13,-8', MOLAG, '-606 64 472', '108166 -61186 1886')
PLACES[VASESIUS_DOOR] = ('door', 'in_velothismall_ndoor_01', WAISTWORKS, None, None, '352 48 -240', None)
PLACES[VASESIUS_REF] = ('person', 'vasesius viciulus', VASESIUS_SHOP, None, None, '1073 961 4048', None)
PLACES[VASESIUS_OUT] = ('door', 'in_velothismall_ndoor_01', VASESIUS_SHOP, None, None, '976 1104 4048', None)
PLACES[WAIST_OUT] = ('door', 'in_velothismall_ndoor_01', WAISTWORKS, None, None, '608 -176 -240', None)
PLACES[HOLD_DOOR] = ('door', 'ex_velothi_loaddoor_01', 'vf2080', '13,-8', MOLAG, '389 -268 536', '112150 -62510 2143')
PLACES[HAKAR_REF] = ('person', 'hakar the candle', STRONGHOLD, None, None, '922 1018 3808', None)
PLACES[HOLD_OUT] = ('door', 'in_velothismall_ndoor_01', STRONGHOLD, None, None, '1056 864 3808', None)
PLACES[RINDRAL_REF] = ('person', 'rindral dralor', 'vf2080', '13,-8', MOLAG, '813 9 146', '113845 -61406 586')
PLACES[NIRELI_REF] = ('person', 'nireli farys', 'vf2154', '14,-13', AZURA, '115 73 14', '119243 -102108 58')
PLACES[GALS_REF] = ('person', 'gals arethi', 'vf2332', '17,4', AZURA, '-310 625 70', '142120 39366 279')
PLACES[DESK] = ('thing', 'de_p_desk_01_gavin', LOWER_TOWER, None, None, '-7 -83 45', None)
PLACES[GELDUIN] = ('person', 'gelduin', LOWER_TOWER, None, None, '-54 20 160', None)
PLACES[POD_DOOR] = ('door', 'in_t_housepod_door_exit', LOWER_TOWER, None, None, '183 153 163', None)
PLACES[SACK] = ('container', 'com_sack_02_ingred', LOWER_TOWER, None, None, '5 -18 39', None)
PLACES[UPPER_DOOR] = ('door', 'ex_t_door_01', 'vf2141', '13,14', AZURA, '-768 70 480', '107520 119064 1922')
PLACES[DRATHA_REF] = ('person', 'dratha', UPPER_TOWER, None, None, '-59 -36 246', None)
PLACES[UPPER_OUT] = ('door', 'in_t_l_door_01', UPPER_TOWER, None, None, '-203 37 11', None)
PLACES[LOWER_HIGH_DOOR] = ('door', 'ex_t_door_01', 'vf2141', '13,14', AZURA, '-573 -116 397', '108300 118319 1588')
BEHIND[ERAB_WISE_OUT] = ('vf2099', 'map vf2099, Exterior, cell 13,-1 (%s), local -213 47 159, global 109740 -3908 635, '
                                   'facing S' % MOLAG)
BEHIND[WEST_DOOR] = (WAISTWORKS, 'map %s, Interior, cell "Molag Mar, Waistworks", local -572 226 -217, facing E'
                     % WAISTWORKS)
BEHIND[VASESIUS_DOOR] = (VASESIUS_SHOP, 'map %s, Interior, cell "Molag Mar, Vasesius Viciulus: Trader", local 962 1071 '
                                        '4068, facing S' % VASESIUS_SHOP)
BEHIND[VASESIUS_OUT] = (WAISTWORKS, 'map %s, Interior, cell "Molag Mar, Waistworks", local 319 34 -219, facing W'
                        % WAISTWORKS)
BEHIND[WAIST_OUT] = ('vf2080', 'map vf2080, Exterior, cell 13,-8 (%s), local 672 -252 469, global 113280 -62447 1877, '
                               'facing E' % MOLAG)
BEHIND[HOLD_DOOR] = (STRONGHOLD, 'map %s, Interior, cell "Molag Mar, Redoran Stronghold", local 1038 895 3828, facing N'
                     % STRONGHOLD)
BEHIND[HOLD_OUT] = ('vf2080', 'map vf2080, Exterior, cell 13,-8 (%s), local 390 -235 532, global 112154 -62378 2128, '
                              'facing N' % MOLAG)
BEHIND[POD_DOOR] = ('vf2141', 'map vf2141, Exterior, cell 13,14 (%s), local -592 -161 393, global 108225 118139 1572, '
                              'facing S' % AZURA)
BEHIND[UPPER_DOOR] = (UPPER_TOWER, 'map %s, Interior, cell "Tel Mora, Upper Tower", local -161 28 40, facing E'
                      % UPPER_TOWER)
BEHIND[UPPER_OUT] = ('vf2141', 'map vf2141, Exterior, cell 13,14 (%s), local -815 78 466, global 107333 119095 1863, '
                               'facing E' % AZURA)
BEHIND[LOWER_HIGH_DOOR] = (LOWER_TOWER, 'map %s, Interior, cell "Tel Mora, Lower Tower", local 142 156 180, facing W'
                           % LOWER_TOWER)
for _who in ('Rindral Dralor', 'Nireli Farys', 'Gals Arethi'):
    RIDES[_who] = tuple(STRIDER_ROWS[_who])
# Mistress Dratha's Telvanni Hortator at 80 (the three choices listed, no journal), the plea at her feet (30, the one
# row "Continue with your story."), that row (60 and the scroll), goodbye (the model's INFO numbers; the master's text
# of each journal index)
DRATHA_30 = ('I asked Mistress Dratha if she would vote for me as Hortator of House Telvanni. She wouldn\'t even listen '
             'to my story. I hope I can find some way to improve her disposition before I try again.')
DRATHA_60 = ('Once I got Mistress Dratha to listen to my story, she was more than willing to name me Hortator of House '
             'Telvanni.')
DRATHA_TALKS = (
    ('Telvanni Hortator', 6001, []),
    ('Telvanni Hortator', 6002, a2_4('B7_DrathaHort', 30, DRATHA_30)),
    ('Telvanni Hortator', 6003, a2_4('B7_DrathaHort', 60, DRATHA_60) +
     ['Event: Item added (id: sc_summongoldensaint, count 1, now 1)']),
    (None, -1, []),
)
TITLES.setdefault('B7_DrathaHort', 'Telvanni Hortator')
# her Persuasion window's tries, in order (success, the disposition it adds): from her 37 (dratha_start), three successes
# of four Bribe 100 reach 80 (the persuasion formula's runs: a success 88 % of the time, about 13 a success)
DRATHA_BRIBES = ((True, 15), (True, 14), (False, 0), (True, 14))


# what rung 59's save carries that rung 60 sells or keeps (Morrowind.esm, the war lovers' NPC_ inventories; rung 59's
# worker's list of 2026-12-20): the Mountain Spirit and the Chitin War Axe (Ashu-Ahhe's), the Bonedancer and Boneweave
# Gauntlets and Racerbeak (Ranabi's), the Bonemold Shield (Ulath-Pal's), the Wind of Ahaz, the Bonemold Tower Shield
# (Ashu-Ahhe's, kept) and both pairs of Bonemold Boots (one kept), and what the run has no use for: the Fireblade, the
# Wedding Gift and the three Intervention scrolls; what the sales leave
WAR_LOOT = {'mountain spirit': 1, 'bonedancer gauntlet': 1, 'boneweave gauntlet': 1, 'bonemold_shield': 1,
            'bonemold_towershield': 1, 'bonemold_boots': 2, 'chitin war axe': 1, 'racerbeak': 1, 'wind of ahaz': 1,
            'fireblade': 1, 'exquisite_shirt_01_wedding': 1, 'sc_almsiviintervention': 1, 'sc_divineintervention': 2}
SOLD_LOOT = dict({k: 0 for k in WAR_LOOT}, bonemold_towershield=1, bonemold_boots=1)
# the sales on Vasesius Viciulus's page, the cheapest first (each accepted trade adds to his disposition)
SPARES = ('chitin war axe', 'fireblade', 'sc_almsiviintervention', 'sc_divineintervention', 'bonemold_boots',
          'exquisite_shirt_01_wedding', 'bonedancer gauntlet', 'boneweave gauntlet', 'bonemold_shield', 'racerbeak',
          'wind of ahaz')


def dratha_start():
    """Mistress Dratha's disposition toward the preset character as rung 60 starts (trade_terms: her record's 50, the
    Personality term and House Telvanni's reaction toward the player's factions then), the weapon put away: where her
    Persuasion window starts."""
    return trade_terms('dratha', ranks_at(DRATHA))[1]


class DrathaVoteRun(ZainabTaskRun):
    """ZainabTaskRun from Manirai's yurt in the Erabenimsun camp: the road south to Molag Mar, Vasesius Viciulus's and
    Hakar the Candle's Barter pages (the sales, from SOLD and MERCHANT_GOLD), Rindral Dralor's, Nireli
    Farys's and Gals Arethi's boats (their Travel rows), Daynali Dren's Barter page (the two Rising Force Potions), the
    Standard one drunk and the flight up the Lower Tower (StriderRun's), Mistress Dratha's Persuasion window from her own
    disposition (dratha_start; DRATHA_BRIBES) and her answers (DRATHA_TALKS), and the straight walk off the upper floor
    (dbg goto ... walk: the player's forward key toward the target, no grid; the drop's health is the game's)."""

    def __init__(self, **kw):
        kw.setdefault('talks', DRATHA_TALKS)
        kw.setdefault('bribes', DRATHA_BRIBES)
        super().__init__(**kw)

    def persuade_start(self):
        return dratha_start()

    def command(self, text, n):
        m = re.match(r'^dbg goto ref (\d+) walk$', text)
        if m:   # engine/aga/src/aw_interact.c: walk without path, straight toward the target in its scene
            ref = int(m.group(1))
            kind, oid, mp, cell, region, local, glob = PLACES[ref]
            if mp != self.game['map']:
                return ['goto: start: %s %s, reference %d, base; by walk' % (kind, oid, ref),
                        'goto: done: failed: not reached: reference %d is in another scene; at map %s; full gameplay; '
                        'route none' % (ref, self.game['map'])]
            return ['goto: start: %s %s, reference %d, base, map %s (Interior) at %s; by walk, straight' % (
                        kind, oid, ref, mp, local),
                    'goto: done: reached: %s faced, 40 from the eye (use reach 48); at %s; full gameplay; route straight'
                    % (oid, self.place(ref))]
        return super().command(text, n)


class DrathaVoteTests(unittest.TestCase):
    """Rung 60 as a waypoint entry (quests/main/from_erabenimsun_nerevarine_to_dratha_vote): from the named save
    erabenimsun_nerevarine in the Erabenimsun camp, the road south over the Molag Amur to Molag Mar, the war lovers'
    spare weapons, gauntlets, shield and boots and the unused Fireblade, Wedding Gift and Intervention scrolls sold to
    Vasesius Viciulus and the Mountain Spirit to Hakar the Candle (their Barter pages, each sale within the merchant's
    gold), Rindral Dralor's boat to Tel Branora, Nireli Farys's to Sadrith Mora, Gals Arethi's to Tel Mora, the Lower Tower's door, a Standard and
    an Exclusive Rising Force Potion bought from Daynali Dren, the Standard one drunk and the flight up through the open
    middle, the upper door, the walk to the Upper Tower, Mistress Dratha bribed to 80 and her vote (B7_DrathaHort 30,
    then 60 and the Golden Saint scroll), the way down by the Lower Tower's open middle to Tonas Telvani on the dock,
    kept over dratha_vote. The save it starts from is rung 59's (ERABENIMSUN, merged from v0.0.75-msqzainab2 at
    565bb3a24): what reads the ladder's chain (the gold, the ranks, the fares, Dratha's start) fails by name when an entry
    on it is missing."""

    # what rung 59's save holds as far as this rung reads it: rung 57's save with the Erabenimsun Nerevarine (55), the
    # War Axe of Airan-Ammu and the war lovers' armour this rung sells or keeps (WAR_LOOT); the gold the ledger's,
    # through the chain
    SAVED = {'map': MANIRAI_YURT,
             'journal': dict(tqz.ErabenimsunTaskTests.SAVED['journal'], B4_KillWarLovers=55),
             'items': dict(tqz.ErabenimsunTaskTests.SAVED['items'], gold_001=saved_gold(DRATHA), war_axe_airan_ammu=1,
                           madstone=0, **WAR_LOOT)}

    def run_dratha(self, **kw):
        tql.ladder_chain(DRATHA)   # the chain to rung 60, refused by name while an entry on it is missing
        return DrathaVoteRun(quest=DRATHA, total=DRATHA_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFails = tql.LadderTests.assertFails

    def pass_line(self):
        bought = ['levbuy (%d %s from Daynali Dren for %d gold)' % (n, item, sum(each))
                  for item, n, each in stage_trades(DRATHA, 'levbuy')]
        speaker = {s['id']: s.get('speaker') for s in ql.QUESTS[DRATHA]['stages']}
        sold = ['%s (%d %s to %s for %d gold)' % (sid, n, item, speaker[sid].title(), sum(each))
                for sid in ('spares', 'cuirass') for item, n, each in stage_sales(DRATHA, sid)]
        return held_by([], 'the road 28 legs, 28 without a teleport; services used: boatbranora (Travel to Tel '
                           'Branora, %d gold), boatsadrith (Travel to Sadrith Mora, %d gold), boatmora (Travel to Tel '
                           'Mora, %d gold); persuasions played: dratha (persuade:bribe100: disposition %d to 80 in 4 '
                           'tries, 300 gold); purchases played: %s; sales played: %s'
                       % (stage_fare(DRATHA, 'boatbranora'), stage_fare(DRATHA, 'boatsadrith'),
                          stage_fare(DRATHA, 'boatmora'), dratha_start(), ', '.join(bought), ', '.join(sold)))

    def steps(self):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (DRATHA + '.awdbg'))]

    def test_the_waypoint_starts_from_the_named_file_rung_59_leaves(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(DRATHA)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'erabenimsun_nerevarine', 'from': ERABENIMSUN,
                                                'file': True})
        self.assertEqual(e['header']['saves'], ['dratha_vote'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (DRATHA + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[DRATHA]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), DRATHA_STEPS)
        texts = [t for _, t in steps]
        # the three boats by their Travel rows, Daynali Dren's page closed by its goodbye, Dratha's Persuasion window,
        # her topic, the plea and the story, goodbye; no item given, journal set, lock opened, kill, cast or teleport,
        # and no persuasion but hers
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['goodbye', 'goodbye', 'service:travel', 'service:travel', 'service:travel', 'goodbye',
                                 'persuade:bribe100 until 80 max 25', 'topic:telvanni_hortator', 'choice:1', 'choice:1',
                                 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(('waitfor line "killed, ', 'assert journal ')) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg magic'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'dbg rest', 'set gamehour', 'addtopic',
                                                            'dbg topic', 'dbg unlock', 'dbg doorlocks', 'dbg god',
                                                            'dbg vanish', 'aw_placed aim', 'dbg aim', 'positioncell',
                                                            'dbg fly', 'dbg travel walk', 'dbg consume',
                                                            'dbg levitate on'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()
                          or '->moddisposition' in t.lower() or '->setdisposition' in t.lower()])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # the one potion drunk is the Standard Levitation bought here, by the inventory's Use (seg_levitate_to)
        self.assertEqual([t for t in texts if t.startswith('dbg inventory use ')], ['dbg inventory use p_levitation_s'])
        # on foot and by the run key but for the three paid boats and the one flight; the purse read from the console at
        # the start, at each page, at each boat and at Dratha, and before the save; the loot sold on the two pages, the
        # cheaper first, each sale on its own line
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount', 'dbg barter '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        run = ['dbg goto ref %d run path' % r for r in MOLAG_ROAD + (DILAMI_REF,)]

        def door(ref, to):
            return ['dbg goto ref %d walk path' % ref, 'dbg interact ref %d walk path' % ref, 'waitfor map %s timeout 300'
                    % to]
        self.assertEqual(way, [
            'player->getitemcount gold_001',
            'dbg goto ref %d walk path' % ERAB_WISE_OUT, 'dbg interact ref %d walk path' % ERAB_WISE_OUT,
            'waitfor map vf2099 timeout 300'] + run + door(WEST_DOOR, WAISTWORKS) + door(VASESIUS_DOOR, VASESIUS_SHOP) + [
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % VASESIUS_REF, 'dbg barter status'] + [
            'dbg barter sell %s %d' % ('"%s"' % x if ' ' in x else x, WAR_LOOT[x] - SOLD_LOOT[x]) for x in SPARES] + [
            'player->getitemcount gold_001'] + door(VASESIUS_OUT, WAISTWORKS) + door(WAIST_OUT, 'vf2080') +
            door(HOLD_DOOR, STRONGHOLD) + [
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % HAKAR_REF, 'dbg barter status',
            'dbg barter sell "mountain spirit" 1', 'player->getitemcount gold_001'] + door(HOLD_OUT, 'vf2080') + [
            'dbg goto ref %d run path' % RINDRAL_REF,
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % RINDRAL_REF, 'dbg travel ride tel branora',
            'waitfor map vf2154 timeout 300', 'player->getitemcount gold_001',
            'dbg interact ref %d walk path' % NIRELI_REF, 'dbg travel ride sadrith mora',
            'waitfor map vf2332 timeout 300', 'player->getitemcount gold_001',
            'dbg interact ref %d walk path' % GALS_REF, 'dbg travel ride tel mora',
            'waitfor map vf2141 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref %d walk path' % TOWER_DOOR, 'dbg interact ref %d walk path' % TOWER_DOOR,
            'waitfor map %s timeout 300' % LOWER_TOWER, 'player->getitemcount gold_001',
            'dbg interact ref %d walk path' % DAYNALI_REF, 'dbg barter status', 'dbg barter buy p_levitation_s 1',
            'dbg barter buy p_levitation_e 1', 'player->getitemcount gold_001',
            'dbg goto ref %d walk path' % DESK, 'dbg goto ref %d fly' % GELDUIN,
            'dbg goto ref %d walk path' % POD_DOOR, 'dbg interact ref %d walk path' % POD_DOOR,
            'waitfor map vf2141 timeout 300',
            'dbg goto ref %d walk path' % UPPER_DOOR, 'dbg interact ref %d walk path' % UPPER_DOOR,
            'waitfor map %s timeout 300' % UPPER_TOWER, 'dbg goto ref %d walk path' % DRATHA_REF,
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % DRATHA_REF,
            'player->getitemcount gold_001',
            'dbg goto ref %d walk path' % UPPER_OUT, 'dbg interact ref %d walk path' % UPPER_OUT,
            'waitfor map vf2141 timeout 300',
            'dbg goto ref %d walk path' % LOWER_HIGH_DOOR, 'dbg interact ref %d walk path' % LOWER_HIGH_DOOR,
            'waitfor map %s timeout 300' % LOWER_TOWER, 'dbg goto ref %d walk path' % GELDUIN,
            'dbg goto ref %d walk' % SACK,
            'dbg goto ref %d walk path' % TOWER_OUT, 'dbg interact ref %d walk path' % TOWER_OUT,
            'waitfor map vf2141 timeout 300', 'dbg goto ref %d run path' % TONAS_REF,
            'player->getitemcount gold_001'])
        # the weapon put away before each conversation the prices or the persuasion read (fDispWeaponDrawn)
        for ref in (VASESIUS_REF, HAKAR_REF, RINDRAL_REF, NIRELI_REF, GALS_REF, DAYNALI_REF, DRATHA_REF):
            at = texts.index('dbg interact ref %d walk path' % ref)
            self.assertIn('dbg ready none', texts[at - 4:at], ref)
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (MOLAG_ROAD + (DILAMI_REF, WEST_DOOR, HOLD_DOOR, RINDRAL_REF, NIRELI_REF, GALS_REF, TOWER_DOOR,
                                  UPPER_DOOR, LOWER_HIGH_DOOR, TONAS_REF)):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (ERAB_WISE_OUT, VASESIUS_DOOR, VASESIUS_REF, VASESIUS_OUT, WAIST_OUT, HAKAR_REF, HOLD_OUT, DAYNALI_REF,
                    DESK, GELDUIN, POD_DOOR, DRATHA_REF, UPPER_OUT, SACK, TOWER_OUT):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[DRATHA]['stages'] if s['kind'] == 'road'], [1] * 8)
        calls = [t for _, t in script_lines(ROOT / 'tests' / 'macros' / (DRATHA + '.awdbg'))]
        for seg, log in (('seg_sell_vasesius_spares', 'spares'), ('seg_sell_hakar_mountain_spirit', 'cuirass')):
            self.assertIn('call quests/main/%s' % seg, calls)
            self.assertIn('dbg logtofile r60-%s' % log, texts)
        # the sales come before the first boat, so the purse the boats, the potions and the bribes take is in hand
        self.assertLess(texts.index('dbg barter sell "mountain spirit" 1'), texts.index('dbg travel ride tel branora'))
        for seg, log in (('seg_boat_rindral_to_tel_branora', 'boatbranora'), ('seg_boat_nireli_to_sadrith_mora',
                                                                             'boatsadrith'),
                         ('seg_boat_gals_to_tel_mora', 'boatmora')):
            self.assertIn('call quests/main/%s r60-%s' % (seg, log), calls)
            self.assertIn('dbg logtofile r60-%s' % log, texts)

    def test_the_start_reads_what_rung_59_keeps(self):
        # rung 59's entry keeps the named save this rung loads, and its expect row holds the place and the journal the
        # start segment asserts (fails by name when rung 59 is not in the library)
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(ERABENIMSUN)
        self.assertIsNotNone(e, 'rung 59, %s, is not in the macro library' % ERABENIMSUN)
        self.assertEqual(e['header']['saves'], ['erabenimsun_nerevarine'])
        expect = {(x['cond'], x.get('arg'), x.get('number')) for x in e['header']['expect']}
        self.assertIn(('map', MANIRAI_YURT, None), expect)
        self.assertIn(('journal', 'B4_KillWarLovers', 55.0), expect)
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_erabenimsun_nerevarine.awdbg')]
        self.assertIn('assert map %s' % MANIRAI_YURT, start)
        self.assertIn('assert journal B4_KillWarLovers = 55', start)
        # the loot the sales need is carried (rung 59 leaves it unworn: the Sell page hides a worn kind)
        for item, n in sorted(WAR_LOOT.items()):
            self.assertIn('assert item %s = %d' % ('"%s"' % item if ' ' in item else item, n), start)

    def test_the_gold_is_read_and_checked_only_at_the_floor_and_the_bribes_are_counted(self):
        # one gold check, after the Mountain Spirit's sale: the floor the rung's costs after it need (GOLD_FLOORS; its
        # purse rests on rung 59's, so a check of the ledger's figure would fail with any change there); the console's
        # purse read after the ledger's echo at the start, after the two pages and at the end, before every paid ride, the
        # page and the Persuasion window and after them
        texts = self.steps()
        self.assertIn(DRATHA, tql.GOLD_FLOORS)
        checks = [t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)]
        self.assertEqual(checks, ['waitfor item gold_001 >= %d timeout 10' % gold_floor(DRATHA, 'cuirass')])
        self.assertEqual(texts[texts.index(checks[0]) - 1], 'player->getitemcount gold_001')
        self.assertEqual(gold_floor(DRATHA, 'spares'), 0)   # the next income is the Mountain Spirit's: no floor there
        for seg in ('seg_from_erabenimsun_nerevarine', 'seg_sell_vasesius_spares', 'seg_sell_hakar_mountain_spirit',
                    'seg_kept_dratha_vote'):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            said = [t for t in lines if t.startswith('echo the gold ledger carries ')]
            self.assertEqual(len(said), 1, seg)
            self.assertEqual(lines[lines.index(said[0]) + 1], 'player->getitemcount gold_001')
        hakar = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_sell_hakar_mountain_spirit.awdbg')]
        self.assertTrue([t for t in hakar if t.startswith('echo the gold ledger carries ')
                         and t.endswith(' take %d' % gold_floor(DRATHA, 'cuirass'))])
        self.assertEqual(sum(1 for t in texts if t == 'player->getitemcount gold_001'), 16)
        # the ledger counts the model's three successes of Bribe 100 at Dratha's stage, from her own start to 80
        self.assertEqual(BRIBES_PAID[(DRATHA, 'dratha')], 3)
        rows = dict(ledger(DRATHA))[DRATHA]
        self.assertIn(('dratha', -300), [(st, c) for st, c, _, _ in rows])
        disp, tries, won = dratha_start(), 0, 0
        for ok, rise in DRATHA_BRIBES:
            if disp >= 80:
                break
            tries, won, disp = tries + 1, won + ok, disp + rise
        self.assertEqual((disp >= 80, tries, won), (True, len(DRATHA_BRIBES), 3))
        self.assertEqual(dratha_start(), 37)

    def test_the_rung_passes_with_the_boats_the_levitation_and_drathas_vote(self):
        lines = self.run_dratha()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        ups = [int(x.split()[-1].rstrip(')')) for x in lines
               if x.startswith('Event: Journal updated (id: B7_DrathaHort')]
        self.assertEqual(ups, [30, 60])
        # the purse read at the start, at the two pages before and after the sales, at each boat before and after, at
        # Daynali Dren's page before and after, at Dratha before and after the bribes, and at the end: the ledger's rows
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse = self.SAVED['items']['gold_001']
        spares, cuirass = (sum(sum(each) for _, _, each in stage_sales(DRATHA, s)) for s in ('spares', 'cuirass'))
        sold = purse + spares + cuirass
        fares = [stage_fare(DRATHA, s) for s in ('boatbranora', 'boatsadrith', 'boatmora')]
        bought = sum(sum(each) for _, _, each in stage_trades(DRATHA, 'levbuy'))
        after = sold - sum(fares)
        self.assertEqual(gold, [purse, purse, purse + spares, purse + spares, sold, sold, sold - fares[0],
                                sold - fares[0], sold - fares[0] - fares[1], sold - fares[0] - fares[1], after, after,
                                after - bought, after - bought, after - bought - 300, after - bought - 300])
        self.assertEqual(dict(ledger(DRATHA))[DRATHA][-1][3], after - bought - 300)
        # every sale on its done line, each within its merchant's gold (MERCHANT_GOLD); the Mountain Spirit's the one
        # sale Hakar the Candle's 1300 covers
        done = [x for x in lines if x.startswith('barter: sell: done: ')]
        self.assertEqual([x.split(' (')[0].split(' ', 3)[3] for x in done],
                         ['%d %s' % (WAR_LOOT[x] - SOLD_LOOT[x], x) for x in SPARES] + ['1 mountain spirit'])
        self.assertEqual({x for x in SPARES}, {i for i, _, _ in stage_sales(DRATHA, 'spares')})
        self.assertLessEqual(spares, MERCHANT_GOLD['vasesius viciulus'])
        self.assertLessEqual(cuirass, MERCHANT_GOLD['hakar the candle'])

    def test_a_merchant_who_cannot_pay_fails_the_sale_by_name(self):
        # Hakar the Candle with less gold than his offer: the page refuses the sale (sBarterDialog2), its done line never
        # comes, and the run stops at the cuirass stage in Molag Mar, never at a boat it could not pay
        offer = sum(sum(each) for _, _, each in stage_sales(DRATHA, 'cuirass'))
        with mock.patch.dict(MERCHANT_GOLD, {'hakar the candle': offer - 1}):
            lines = self.run_dratha()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage cuirass, '), '\n'.join(v.lines()))
        self.assertTrue([x for x in lines if x.startswith('barter: sell: REFUSED: merchant cannot pay: mountain spirit ')])
        self.assertFalse([x for x in lines if x.startswith('dbg travel ride') or 'Travel to Tel Branora' in x])

    def test_a_save_without_the_cuirass_stops_at_the_start(self):
        # rung 59's save without the Mountain Spirit (given, dropped or left behind there): the start's assert stops the
        # run in the yurt, never on the road or at Hakar the Candle's page
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], **{'mountain spirit': 0}))
        lines = self.run_dratha(saved=saved)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL rung 0 the start state (stage start): step failed: assert item '
                                        '"mountain spirit" = 1 '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('goto: start: ')])

    def test_a_page_without_the_exclusive_levitation_fails_levbuy(self):
        # her crate's potion not on her page (the owned wares, BARTER-STOCK-OWNED-CONTAINERS-MISSING-75): the buy's done
        # line never comes, and the run stops there, never in the flight without the spare for rung 61
        with mock.patch.dict(WARES, {'daynali dren': dict(WARES['daynali dren'])}):
            del WARES['daynali dren']['p_levitation_e']
            lines = self.run_dratha()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage levbuy, '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('goto: start: person gelduin')])

    def test_bribes_that_never_reach_80_fail_drathas_stage(self):
        lines = self.run_dratha(bribes=((False, 0),) * 25)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL rung 4 topic offered (stage dratha): '),
                        '\n'.join(v.lines()))
        self.assertIn('the goal 80 not reached: the try limit (max 25), disposition %d to %d in 25 tries'
                      % (dratha_start(), dratha_start()), line)
        self.assertFalse([x for x in lines if x.startswith('Event: Journal updated (id: B7_DrathaHort')])

    def test_a_flight_with_no_route_fails_the_ascent(self):
        lines = self.run_dratha(change={('dbg goto ref %d fly' % GELDUIN, 1): {'out': [
            'goto: start: person gelduin, reference %d, base; by fly' % GELDUIN,
            'goto: done: failed: no route: no open line up from here within the flight\'s tilt']}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL rung 2 approach possible (stage ascent): leg 2 of 3: '),
                        '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person dratha')])

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_dratha()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/dratha_vote.aws',
            'dbg loadgame: loading file saves/files/dratha_vote.aws', 'Game restored: Hors.'])


ARYON_STEPS = 365   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 61's places (Morrowind.esm; the maps the dev8 build's world manifest, room table and door audit give): Tel Vos's
# Southern Tower's ground door from the courtyard (to 5505.4 5771.4 13840.0 in the tower), its upper door out onto the
# bridge to Aryon's pod (to 85447.7 118003.0 4609.5 in cell 10,14), the pod's door on its ledge (to 3133.3 2024.5
# 15574.4 in his chambers), Aryon, his door out (to 85730.8 117960.3 5081.3, the ledge), the tower's upper door from the
# bridge (to 5263.3 5507.0 14864.0) and its ground door out (to 85472.4 117459.7 3529.5); the open world's locals the
# global less the cell's centre, over 4, the rooms' the master over 4 (no recentre)
SOUTH_TOWER, ARYON_ROOM = 'rif0d7e47939', 'ri4cde3f0c10'
SOUTH_DOOR, SOUTH_UP_OUT, ARYON_DOOR, ARYON_REF, ARYON_OUT, SOUTH_HIGH_DOOR, SOUTH_OUT = (196423, 312390, 177500, 281344,
                                                                                          281441, 177472, 312392)
GRAZELANDS = 'Grazelands Region'
ROOMS[SOUTH_TOWER] = 'Tel Vos, Southern Tower'
ROOMS[ARYON_ROOM] = "Tel Vos, Aryon's Chambers"
PLACES[SOUTH_DOOR] = ('door', 'ex_imp_loaddoor_02', 'vf1859', '10,14', GRAZELANDS, '-157 -311 889', '85387 117539 3556')
PLACES[SOUTH_UP_OUT] = ('door', 'in_impsmall_door_01', SOUTH_TOWER, None, None, '1327 1344 3720', None)
PLACES[ARYON_DOOR] = ('door', 'ex_t_door_01', 'vf1859', '10,14', GRAZELANDS, '-94 -184 1282', '85641 118050 5128')
PLACES[ARYON_REF] = ('person', 'aryon', ARYON_ROOM, None, None, '976 734 3938', None)
PLACES[ARYON_OUT] = ('door', 'in_t_l_door_01', ARYON_ROOM, None, None, '762 472 3856', None)
PLACES[SOUTH_HIGH_DOOR] = ('door', 'ex_imp_loaddoor_02', 'vf1859', '10,14', GRAZELANDS, '-166 -216 1161',
                           '85353 117920 4644')
PLACES[SOUTH_OUT] = ('door', 'in_impsmall_door_01', SOUTH_TOWER, None, None, '1343 1455 3464', None)
BEHIND[SOUTH_DOOR] = (SOUTH_TOWER, 'map %s, Interior, cell "Tel Vos, Southern Tower", local 1376 1443 3460, facing E'
                      % SOUTH_TOWER)
BEHIND[SOUTH_UP_OUT] = ('vf1859', 'map vf1859, Exterior, cell 10,14 (%s), local -142 -195 1152, global 85448 118003 '
                                  '4610, facing NE' % GRAZELANDS)
BEHIND[ARYON_DOOR] = (ARYON_ROOM, 'map %s, Interior, cell "Tel Vos, Aryon\'s Chambers", local 783 506 3894, facing N'
                      % ARYON_ROOM)
BEHIND[ARYON_OUT] = ('vf1859', 'map vf1859, Exterior, cell 10,14 (%s), local -71 -206 1270, global 85731 117960 5081, '
                               'facing SE' % GRAZELANDS)
BEHIND[SOUTH_HIGH_DOOR] = (SOUTH_TOWER, 'map %s, Interior, cell "Tel Vos, Southern Tower", local 1316 1377 3716, '
                                        'facing N' % SOUTH_TOWER)
BEHIND[SOUTH_OUT] = ('vf1859', 'map vf1859, Exterior, cell 10,14 (%s), local -136 -331 882, global 85472 117460 3530, '
                               'facing SE' % GRAZELANDS)
# Master Aryon's Telvanni Hortator (the two choices listed, no journal), the story (55), the Telvanni councilors (the
# Brown Book and B7_TelvanniBook 1), Archmagister Gothren (40, below the 55 the journal keeps), goodbye (the model's
# INFO numbers; the master's text of each journal index)
ARYON_55 = ('After hearing my story, Master Aryon agreed to make me the Telvanni Hortator. He said the other councilors '
            'might need some persuading. Master Neloth is ill-tempered, Mistress Therana is losing her mind, and '
            'Mistress Dratha has a problem with men. Master Aryon told me that Archmagister Gothren would delay my '
            'request indefinitely. He advised me to kill Archmagister Gothren.')
ARYON_40 = ('Master Aryon told me that Archmagister Gothren never directly refuses requests, but delays indefinitely, '
            'never giving an answer. Master Aryon advised killing Gothren, which is how political disputes are resolved '
            'in House Telvanni.')
BROWN_BOOK_1 = ('I have been given a recent edition of the Brown Book of Great House Telvanni. It lists the current '
                'Telvanni councilors and their residences.')
ARYON_TALKS = (
    ('Telvanni Hortator', 6101, []),
    ('Telvanni Hortator', 6102, a2_4('B7_AryonHort', 55, ARYON_55)),
    ('Telvanni councilors', 6103, ['Event: Item added (id: bk_brownbook426, count 1, now 1)'] +
     a2_4('B7_TelvanniBook', 1, BROWN_BOOK_1)),
    ('Archmagister Gothren', 6104, a2_4('B7_AryonHort', 40, ARYON_40)),
    (None, -1, []),
)
# the seconds of Levitate a Rising Force Potion gives (Morrowind.esm ALCH: Bargain 5 points for 30 s, Cheap 8 for 15 s,
# Standard 10 for 30 s, Quality 15 for 45 s, Exclusive 20 for 60 s)
LEVITATE_SECONDS = {'p_levitation_b': 30, 'p_levitation_c': 15, 'p_levitation_s': 30, 'p_levitation_q': 45,
                    'p_levitation_e': 60}


class AryonVoteRun(DrathaVoteRun):
    """DrathaVoteRun from Tel Mora's dock: Tonas Telvani's boat to Vos (his Travel row), the Southern Tower's doors, the
    two flights by the Levitation potions carried, Master Aryon's answers (ARYON_TALKS, no persuasion), the Levitate's
    own time (the potion's seconds, LEVITATE_SECONDS, run down by the run's sleeps: GetEffect sEffectLevitate reads 1
    while it acts, 0 after, as engine/aga/src/aw_mwhost.c prints it), and the journal kept at its highest index
    (aw_mwhost.c host_journal_set: an answer that sets a lower index dates its entry, the index stays)."""

    def __init__(self, **kw):
        kw.setdefault('talks', ARYON_TALKS)
        kw.setdefault('bribes', ())
        super().__init__(**kw)
        self.levitate_left = 0.0

    def events(self, out):
        kept = dict(self.game['journal'])
        super().events(out)
        for quest, index in kept.items():
            if self.game['journal'].get(quest, 0) < index:
                self.game['journal'][quest] = index

    def answer(self, no, text):
        if text.startswith('sleep ') and self.game.get('levitating'):
            self.levitate_left -= float(text.split()[1])
            if self.levitate_left <= 0:
                self.game['levitating'] = False
        super().answer(no, text)

    def command(self, text, n):
        m = re.match(r'^aw_inventory use "(p_levitation_[bcsqe])"$', text)
        if m and self.game['items'].get(m.group(1), 0) >= 1:
            self.levitate_left = float(LEVITATE_SECONDS[m.group(1)])
        if text == 'player->GetEffect sEffectLevitate':
            return ['GetEffect sEffectLevitate -> %d' % bool(self.game.get('levitating'))]
        return super().command(text, n)


class AryonVoteTests(unittest.TestCase):
    """Rung 61 as a waypoint entry (quests/main/from_dratha_vote_to_aryon_vote): from the named save dratha_vote on
    Tel Mora's dock, Tonas Telvani's boat to Vos, the road to Tel Vos's Southern Tower, up it to the bridge, the Quality
    Rising Force Potion and the flight up to Aryon's door, the walk to him once the Levitate has run out, his vote
    (B7_AryonHort 55), the Brown Book (B7_TelvanniBook 1) and his advice on Gothren (40, the journal kept at 55), the
    Exclusive potion and the flight down to the tower's upper door, down the tower and on to Sedyni Veran on Vos' dock,
    kept over aryon_vote. Its chain runs through rung 59's save (ERABENIMSUN): what reads the ladder's chain (the gold,
    the ranks, the fare) fails by name when an entry on it is missing."""

    # what rung 60's save holds as far as this rung reads it: rung 59's with Dratha's vote (60), her Golden Saint scroll,
    # the Quality and the Exclusive Levitation, the war lovers' armour less what Molag Mar bought; the gold the
    # ledger's, through the chain
    SAVED = {'map': 'vf2141',
             'journal': dict(DrathaVoteTests.SAVED['journal'], B7_DrathaHort=60),
             'items': dict(DrathaVoteTests.SAVED['items'], gold_001=saved_gold(ARYON), sc_summongoldensaint=1,
                           p_levitation_q=1, p_levitation_e=1, p_levitation_s=0, **SOLD_LOOT)}

    def run_aryon(self, **kw):
        tql.ladder_chain(ARYON)   # the chain to rung 61, refused by name while an entry on it is missing
        return AryonVoteRun(quest=ARYON, total=ARYON_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    def pass_line(self):
        return held_by([], 'the road 10 legs, 10 without a teleport; services used: boatvos (Travel to Vos, %d gold)'
                       % stage_fare(ARYON, 'boatvos'))

    def steps(self):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (ARYON + '.awdbg'))]

    def test_the_waypoint_starts_from_the_named_file_rung_60_leaves(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(ARYON)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'dratha_vote', 'from': DRATHA, 'file': True})
        self.assertEqual(lib.get(DRATHA)['header']['saves'], ['dratha_vote'])
        self.assertEqual(e['header']['saves'], ['aryon_vote'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ARYON + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[ARYON]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), ARYON_STEPS)
        texts = [t for _, t in steps]
        # the boat by its Travel row, Aryon's topic, the story's row, his two topics, goodbye; no item given, journal
        # set, lock opened, kill, cast, teleport or persuasion
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['service:travel', 'topic:telvanni_hortator', 'choice:2', 'topic:telvanni_councilors',
                                 'topic:archmagister_gothren', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(('waitfor line "killed, ', 'assert journal ')) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg magic', 'dbg barter'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'dbg rest', 'set gamehour', 'addtopic',
                                                            'dbg topic', 'dbg unlock', 'dbg doorlocks', 'dbg god',
                                                            'dbg vanish', 'aw_placed aim', 'dbg aim', 'positioncell',
                                                            'dbg fly', 'dbg travel walk', 'dbg consume',
                                                            'dbg levitate on'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()
                          or '->moddisposition' in t.lower() or '->setdisposition' in t.lower()
                          or 'persuade:' in t])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # the two potions carried drunk by the inventory's Use (seg_levitate_to): the Quality one up, the Exclusive
        # one down (D3: the second potion for the way down, no drop)
        self.assertEqual([t for t in texts if t.startswith('dbg inventory use ')],
                         ['dbg inventory use p_levitation_q', 'dbg inventory use p_levitation_e'])
        # on foot and by the run key but for the paid boat and the two flights; the purse read from the console at the
        # start, at the boat before and after, and before the save
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount'))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'player->getitemcount gold_001',
            'dbg interact ref %d walk path' % TONAS_REF, 'dbg travel ride vos', 'waitfor map vf2052 timeout 300',
            'player->getitemcount gold_001',
            'dbg goto ref %d run path' % VOS_SIGN,
            'dbg goto ref %d walk path' % SOUTH_DOOR, 'dbg interact ref %d walk path' % SOUTH_DOOR,
            'waitfor map %s timeout 300' % SOUTH_TOWER,
            'dbg goto ref %d walk path' % SOUTH_UP_OUT, 'dbg interact ref %d walk path' % SOUTH_UP_OUT,
            'waitfor map vf1859 timeout 300',
            'dbg goto ref %d fly' % ARYON_DOOR, 'dbg interact ref %d walk path' % ARYON_DOOR,
            'waitfor map %s timeout 300' % ARYON_ROOM,
            'dbg goto ref %d walk path' % ARYON_REF, 'dbg interact ref %d walk path' % ARYON_REF,
            'dbg goto ref %d walk path' % ARYON_OUT, 'dbg interact ref %d walk path' % ARYON_OUT,
            'waitfor map vf1859 timeout 300',
            'dbg goto ref %d fly' % SOUTH_HIGH_DOOR, 'dbg interact ref %d walk path' % SOUTH_HIGH_DOOR,
            'waitfor map %s timeout 300' % SOUTH_TOWER,
            'dbg goto ref %d walk path' % SOUTH_OUT, 'dbg interact ref %d walk path' % SOUTH_OUT,
            'waitfor map vf1859 timeout 300',
            'dbg goto ref %d run path' % VOS_SIGN, 'dbg goto ref %d run path' % SEDYNI_REF,
            'player->getitemcount gold_001'])
        # the weapon put away before the shipmaster's window (his fare) and before Aryon's
        boat = texts.index('dbg interact ref %d walk path' % TONAS_REF)
        self.assertIn('dbg ready none', texts[boat - 8:boat])
        self.assertNotIn('dbg ready weapon', texts[texts.index('dbg ready none'):boat])
        at = texts.index('dbg interact ref %d walk path' % ARYON_REF)
        self.assertIn('dbg ready none', texts[at - 4:at])
        # each flight is followed, past its door, by the wait until the Levitate has run out before any walk
        for door, room in ((ARYON_DOOR, ARYON_ROOM), (SOUTH_HIGH_DOOR, SOUTH_TOWER)):
            fly = texts.index('dbg goto ref %d fly' % door)
            arrived = texts.index('waitfor map %s timeout 300' % room, fly)
            walk = next(i for i, t in enumerate(texts) if i > arrived and t.startswith('dbg goto ref '))
            between = texts[arrived:walk]
            self.assertIn('until line "sEffectLevitate -> 0" tries 30', between)
            self.assertIn('player->GetEffect sEffectLevitate', between)
        rows = {p.get('ref'): p for p in lib.get(ARYON)['header']['place']}
        for ref in (TONAS_REF, VOS_SIGN, SOUTH_DOOR, ARYON_DOOR, SOUTH_HIGH_DOOR, SEDYNI_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (SOUTH_UP_OUT, ARYON_REF, ARYON_OUT, SOUTH_OUT):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[ARYON]['stages'] if s['kind'] == 'road'], [1] * 3)
        calls = [t for _, t in script_lines(ROOT / 'tests' / 'macros' / (ARYON + '.awdbg'))]
        self.assertIn('call quests/main/seg_boat_tonas_to_vos r61-boatvos', calls)
        self.assertIn('dbg logtofile r61-boatvos', texts)

    def test_the_start_reads_what_rung_60_keeps(self):
        # rung 60's kept stage holds the journal, the scroll and the two potions this rung's start asserts
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_dratha_vote.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_dratha_vote.awdbg')]
        for line in ('assert map vf2141', 'assert journal B7_DrathaHort = 60', 'assert item sc_summongoldensaint = 1',
                     'assert item p_levitation_q = 1', 'assert item p_levitation_e = 1', 'assert bounty = 0'):
            self.assertIn(line, kept)
            self.assertIn(line, start)
        self.assertIn('call mechanics/saves/console_named_save dratha_vote', kept)

    def test_the_gold_is_read_never_checked_and_the_fare_is_counted(self):
        # no gold check in the rung (the boat's 1 gold needs no floor, and a check of the ledger's figure would fail with
        # any change in the purse rung 59's bribes leave, which the game's rolls decide in play): the console's purse
        # read after
        # the ledger's echo at the start and the end, and before and after the paid boat
        texts = self.steps()
        self.assertFalse([t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)])
        for seg in ('seg_from_dratha_vote', 'seg_kept_aryon_vote'):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            said = [t for t in lines if t.startswith('echo the gold ledger carries ')]
            self.assertEqual(len(said), 1, seg)
            self.assertEqual(lines[lines.index(said[0]) + 1], 'player->getitemcount gold_001')
        self.assertEqual(sum(1 for t in texts if t == 'player->getitemcount gold_001'), 4)
        self.assertNotIn((ARYON, 'aryon'), BRIBES_PAID)
        rows = dict(ledger(ARYON))[ARYON]
        self.assertEqual([(st, c) for st, c, _, _ in rows if c], [('boatvos', -stage_fare(ARYON, 'boatvos'))])

    def test_the_rung_passes_with_the_flights_and_aryons_vote(self):
        lines = self.run_aryon()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        ups = [int(x.split()[-1].rstrip(')')) for x in lines if x.startswith('Event: Journal updated (id: B7_AryonHort')]
        self.assertEqual(ups, [55, 40])
        self.assertIn('Event: Item added (id: bk_brownbook426, count 1, now 1)', lines)
        self.assertIn('Event: Item removed (id: p_levitation_q, count 1, now 0)', lines)
        self.assertIn('Event: Item removed (id: p_levitation_e, count 1, now 0)', lines)
        # each Levitate read 1 after its flight and 0 before the walk on
        reads = [x for x in lines if x.startswith('GetEffect sEffectLevitate -> ')]
        self.assertEqual([reads[0], reads[-1]], ['GetEffect sEffectLevitate -> 1', 'GetEffect sEffectLevitate -> 0'])
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse, fare = self.SAVED['items']['gold_001'], stage_fare(ARYON, 'boatvos')
        self.assertEqual(gold, [purse, purse, purse - fare, purse - fare])
        self.assertEqual(dict(ledger(ARYON))[ARYON][-1][3], purse - fare)

    def test_the_gothren_answer_never_lowers_the_kept_vote(self):
        # the 40 of his advice comes after the 55: the journal keeps 55 (the stage's own assert, the kept save's
        # dbg quest), the 40 entry dated
        lines = self.run_aryon()
        said = [x for x in lines if '(B7_AryonHort): stage' in x]
        self.assertTrue(said and all('stage 55 now, active' in x for x in said), said)
        self.assertIn('Event: Journal entry (id: B7_AryonHort, index 40, text: %s)' % ARYON_40, lines)

    def test_a_flight_with_no_route_fails_the_ascent(self):
        lines = self.run_aryon(change={('dbg goto ref %d fly' % ARYON_DOOR, 1): {'out': [
            'goto: start: door ex_t_door_01, reference %d, base; by fly' % ARYON_DOOR,
            'goto: done: failed: no route: no open line up from here within the flight\'s tilt']}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL rung 2 approach possible (stage ascent): leg 2 of 3: '),
                        '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person aryon')])

    def test_a_levitate_that_never_runs_out_stops_the_walk_to_aryon(self):
        # the Levitate read 1 for every try of the wait: the walk never starts with the player still flying
        lines = self.run_aryon(change={('player->GetEffect sEffectLevitate', k): {'out': [
            'GetEffect sEffectLevitate -> 1']} for k in range(1, 32)})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL rung 2 approach possible (stage ascent): leg 2 of 3: '),
                        '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('goto: start: person aryon')])

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_aryon()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/aryon_vote.aws',
            'dbg loadgame: loading file saves/files/aryon_vote.aws', 'Game restored: Hors.'])


KIT_STEPS = 833   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 62's places (Morrowind.esm; the maps the dev8 build's world manifest, room table and door audit give): the
# Telvanni Council House's door (to 3950.0 4095.2 1200.6 in its Entry), the Entry's door into the council hall (to -0.2
# -305.1 467.0), the three Mouths on their pulpits, the hall's door back (to 3950.6 4492.4 1232.0) and the Entry's door
# out (to 144858.9 42228.2 943.6 in cell 17,5); Anis Seloth's door (to 156.8 8.9 238.5 in her shop), her and her door
# out (to 148481.1 40097.9 1385.0 in cell 18,4); in the guild halls of Caldera, Ald-ruhn and Balmora the merchants and
# the guides; the open world's locals the global less the cell's centre, over 4, the rooms' the master over 4
COUNCIL_ENTRY, COUNCIL_HALL, ANIS_SHOP, CALDERA_MAGES = 'ri703c7c9b13', 'ri75123a395e', 'rifdf4dcf485', 'ri57c6758922'
COUNCIL_DOOR, ENTRY_DOOR, RYON_REF, UVULAS_REF, ULESSEN_REF, HALL_OUT, ENTRY_OUT = (8894, 262131, 428191, 428192, 428194,
                                                                                    189384, 248897)
ANIS_DOOR, ANIS_REF, ANIS_OUT = 8827, 77710, 77657
FOLMS_REF, ERNAND_REF, EMELIA_REF, ANARENEN_REF, ERRANIL_REF, AJIRA_REF, MASALINIE_REF = (175839, 175836, 470784, 8207,
                                                                                         8206, 67618, 67615)
ROOMS[COUNCIL_ENTRY] = 'Sadrith Mora, Telvanni Council House, Entry'
ROOMS[COUNCIL_HALL] = 'Sadrith Mora, Telvanni Council House'
ROOMS[ANIS_SHOP] = 'Sadrith Mora, Anis Seloth: Alchemist'
ROOMS[CALDERA_MAGES] = 'Caldera, Guild of Mages'
PLACES[COUNCIL_DOOR] = ('door', 'ex_t_door_01', 'vf2348', '17,5', AZURA, '344 -671 237', '144737 42371 947')
PLACES[ENTRY_DOOR] = ('door', 'in_t_door_small', COUNCIL_ENTRY, None, None, '972 1167 282', None)
PLACES[RYON_REF] = ('person', 'mallam ryon', COUNCIL_HALL, None, None, '2 112 90', None)
PLACES[UVULAS_REF] = ('person', 'arara uvulas', COUNCIL_HALL, None, None, '77 79 89', None)
PLACES[ULESSEN_REF] = ('person', 'felisa ulessen', COUNCIL_HALL, None, None, '-116 -1 88', None)
PLACES[HALL_OUT] = ('door', 'in_t_door_small', COUNCIL_HALL, None, None, '-16 -126 91', None)
PLACES[ENTRY_OUT] = ('door', 'ex_t_door_01', COUNCIL_ENTRY, None, None, '988 975 300', None)
PLACES[ANIS_DOOR] = ('door', 'ex_t_door_02', 'vf2384', '18,4', AZURA, '-749 777 353', '148556 39971 1412')
PLACES[ANIS_REF] = ('person', 'anis seloth', ANIS_SHOP, None, None, '2 40 35', None)
PLACES[ANIS_OUT] = ('door', 'in_t_housepod_door_exit', ANIS_SHOP, None, None, '88 0 32', None)
PLACES[FOLMS_REF] = ('person', 'folms mirel', CALDERA_MAGES, None, None, '204 187 103', None)
PLACES[ERNAND_REF] = ('person', 'ernand thierry', CALDERA_MAGES, None, None, '181 72 40', None)
PLACES[EMELIA_REF] = ('person', 'emelia duronia', CALDERA_MAGES, None, None, '108 57 100', None)
PLACES[ANARENEN_REF] = ('person', 'anarenen', 'ride87a1e2dc', None, None, '399 -129 -157', None)
PLACES[ERRANIL_REF] = ('person', 'erranil', 'ride87a1e2dc', None, None, '657 -175 -95', None)
# the Shadow Shield's sale in Caldera (the coordinator's decision of 2026-12-20): the Caldera guild's door out (to
# -13191.9 19662.2 1657.2 in cell -2,2), Verick Gemain's door (to -122.4 345.7 208.0 in his shop), him, his door out (to
# -10574.9 18837.4 1440.0) and the guild's door (to 923.6 785.1 240.0 in its hall); the open world's map vf0870, cell
# -2,2's own (the dev8 build's world manifest), West Gash Region
VERICK_SHOP = 'ri5d677181e5'
GUILD_OUT, VERICK_DOOR, VERICK_REF, VERICK_OUT, GUILD_DOOR = 150680, 132723, 278269, 150842, 140783
ROOMS[VERICK_SHOP] = 'Caldera, Verick Gemain: Trader'
PLACES[GUILD_OUT] = ('door', 'ex_nord_door_01', CALDERA_MAGES, None, None, '264 204 64', None)
PLACES[VERICK_DOOR] = ('door', 'ex_common_door_01', 'vf0870', '-2,2', 'West Gash Region', '396 -410 365',
                       '-10705 18841 1458')
PLACES[VERICK_REF] = ('person', 'verick gemain', VERICK_SHOP, None, None, '16 105 28', None)
PLACES[VERICK_OUT] = ('door', 'ex_common_door_01', VERICK_SHOP, None, None, '-62 100 52', None)
PLACES[GUILD_DOOR] = ('door', 'ex_nord_door_01', 'vf0870', '-2,2', 'West Gash Region', '-249 -229 418',
                      '-13284 19564 1674')
BEHIND[GUILD_OUT] = ('vf0870', 'map vf0870, Exterior, cell -2,2 (West Gash Region), local -226 -204 414, global -13192 '
                               '19662 1657, facing NE')
BEHIND[VERICK_DOOR] = (VERICK_SHOP, 'map %s, Interior, cell "Caldera, Verick Gemain: Trader", local -31 86 52, facing SE'
                       % VERICK_SHOP)
BEHIND[VERICK_OUT] = ('vf0870', 'map vf0870, Exterior, cell -2,2 (West Gash Region), local 428 -411 360, global -10575 '
                                '18837 1440, facing E')
BEHIND[GUILD_DOOR] = (CALDERA_MAGES, 'map %s, Interior, cell "Caldera, Guild of Mages", local 231 196 60, facing W'
                      % CALDERA_MAGES)
BEHIND[COUNCIL_DOOR] = (COUNCIL_ENTRY, 'map %s, Interior, cell "Sadrith Mora, Telvanni Council House, Entry", local 988 '
                                       '1024 300, facing N' % COUNCIL_ENTRY)
BEHIND[ENTRY_DOOR] = (COUNCIL_HALL, 'map %s, Interior, cell "Sadrith Mora, Telvanni Council House", local 0 -76 117, '
                                    'facing N' % COUNCIL_HALL)
BEHIND[HALL_OUT] = (COUNCIL_ENTRY, 'map %s, Interior, cell "Sadrith Mora, Telvanni Council House, Entry", local 988 '
                                   '1123 308, facing S' % COUNCIL_ENTRY)
BEHIND[ENTRY_OUT] = ('vf2348', 'map vf2348, Exterior, cell 17,5 (%s), local 375 -707 236, global 144859 42228 944, '
                               'facing SE' % AZURA)
BEHIND[ANIS_DOOR] = (ANIS_SHOP, 'map %s, Interior, cell "Sadrith Mora, Anis Seloth: Alchemist", local 39 2 60, facing W'
                     % ANIS_SHOP)
BEHIND[ANIS_OUT] = ('vf2384', 'map vf2384, Exterior, cell 18,4 (%s), local -768 808 346, global 148481 40098 1385, '
                              'facing N' % AZURA)
for _who in ('Emelia Duronia', 'Erranil', 'Masalinie Merian'):
    RIDES[_who] = tuple(STRIDER_ROWS[_who])
# the three Mouths' Telvanni Hortator (the two choices listed, no journal), the story (5: to the councilor in person),
# goodbye (the model's INFO numbers; the master's text of each journal index)
GOTHREN_5 = ('I asked Mouth Mallam Ryon if Archmagister Gothren would vote for me as Hortator of House Telvanni. Ryon '
             'said I would have to speak directly to Gothren on a matter of such importance.')
NELOTH_5 = ('I asked Mouth Arara Uvulas if Master Neloth would vote for me as Hortator of House Telvanni. Uvulas said I '
            'would have to speak directly to Neloth on a matter of such importance.')
THERANA_5 = ('I asked Mouth Felisa Ulessen if Mistress Therana would vote for me as Hortator of House Telvanni. Ulessen '
             'said I would have to speak directly to Therana on a matter of such importance. Ulessen warned me that '
             'Therana was very eccentric, and it may be hard to get and keep her attention long enough to ask the '
             'question. She also suggested I rely on keeping her happy rather than annoy her with details and '
             'arguments.')
KIT_TALKS = (
    ('Telvanni Hortator', 6201, []), ('Telvanni Hortator', 6202, a2_4('B7_GothrenHort', 5, GOTHREN_5)), (None, -1, []),
    ('Telvanni Hortator', 6203, []), ('Telvanni Hortator', 6204, a2_4('B7_NelothHort', 5, NELOTH_5)), (None, -1, []),
    ('Telvanni Hortator', 6205, []), ('Telvanni Hortator', 6206, a2_4('B7_TheranaHort', 5, THERANA_5)), (None, -1, []),
)
# the purchases, in the rung's order
KIT_BUYS = ('anisbuy', 'folmsbuy', 'ernandbuy', 'anarenenbuy', 'ajirabuy')
KIT_RIDES = (('boatsadrith', 'Sadrith Mora'), ('guidecaldera', 'Caldera, Guild of Mages'),
             ('guidealdruhn', 'Ald-ruhn, Guild of Mages'), ('guidebalmora', 'Balmora, Guild of Mages'),
             ('guide', "Sadrith Mora, Wolverine Hall: Mage's Guild"))


class TelvanniKitRun(AryonVoteRun):
    """AryonVoteRun from Vos' dock: Sedyni Veran's boat to Sadrith Mora, the Council House's doors, the three Mouths'
    answers (KIT_TALKS), Anis Seloth's, Folms Mirel's, Ernand Thierry's, Anarenen's and Ajira's Barter pages (WARES:
    the chests' potions and Folms Mirel's restocking scrolls), Verick Gemain's (the Shadow Shield's sale, from SOLD and
    MERCHANT_GOLD), and the four guild guides' Travel rows."""

    def __init__(self, **kw):
        kw.setdefault('talks', KIT_TALKS)
        super().__init__(**kw)


class TelvanniKitTests(unittest.TestCase):
    """Rung 62 as a waypoint entry (quests/main/from_aryon_vote_to_telvanni_kit): from the named save aryon_vote on
    Vos' dock, Sedyni Veran's boat to Sadrith Mora, the run to the Telvanni Council House and its doors, the Mouths of
    Gothren, Neloth and Therana asked from the hall's floor (B7_GothrenHort, B7_NelothHort and B7_TheranaHort 5), Anis
    Seloth's Levitation, Wolverine Hall by the Imperial Shrine, the guild guides to Caldera (the Shadow Shield sold to
    Verick Gemain, Folms Mirel's three Lockjaw scrolls and Golden Saint scroll, Ernand Thierry's Levitation), Ald-ruhn
    (Anarenen's), Balmora (Ajira's) and back, kept over telvanni_kit. Its chain runs through rung 59's save
    (ERABENIMSUN): what reads the ladder's chain (the gold, the prices, the fares) fails by name when an entry on it is
    missing."""

    # what rung 61's save holds as far as this rung reads it: rung 60's with Aryon's vote (55), the Brown Book and both
    # Levitations drunk, the Shadow Shield of rung 37 still carried; the gold the ledger's, through the chain
    SAVED = {'map': 'vf2052',
             'journal': dict(AryonVoteTests.SAVED['journal'], B7_AryonHort=55, B7_TelvanniBook=1),
             'items': dict(AryonVoteTests.SAVED['items'], gold_001=saved_gold(KIT), bk_brownbook426=1, p_levitation_q=0,
                           p_levitation_e=0, shadow_shield=1)}

    def run_kit(self, **kw):
        tql.ladder_chain(KIT)   # the chain to rung 62, refused by name while an entry on it is missing
        return TelvanniKitRun(quest=KIT, total=KIT_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    def pass_line(self):
        speaker = {s['id']: s.get('speaker') for s in ql.QUESTS[KIT]['stages']}
        rides = ['%s (Travel to %s, %d gold)' % (sid, row, stage_fare(KIT, sid)) for sid, row in KIT_RIDES]
        bought = ['%s (%d %s from %s for %d gold)' % (sid, n, item, speaker[sid].title(), sum(each))
                  for sid in KIT_BUYS for item, n, each in stage_trades(KIT, sid)]
        sold = ['shieldsale (%d %s to %s for %d gold)' % (n, item, speaker['shieldsale'].title(), sum(each))
                for item, n, each in stage_sales(KIT, 'shieldsale')]
        return held_by([], 'the road 20 legs, 20 without a teleport; services used: %s; purchases played: %s; sales '
                           'played: %s' % (', '.join(rides), ', '.join(bought), ', '.join(sold)))

    def steps(self):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (KIT + '.awdbg'))]

    def test_the_waypoint_starts_from_the_named_file_rung_61_leaves(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(KIT)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'aryon_vote', 'from': ARYON, 'file': True})
        self.assertEqual(e['header']['saves'], ['telvanni_kit'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (KIT + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[KIT]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), KIT_STEPS)
        texts = [t for _, t in steps]
        # the boat and the four guides by their Travel rows, each Mouth's topic, the story's row and goodbye, each page
        # closed by its goodbye; no item given, journal set, lock opened, kill, cast, teleport, persuasion or potion
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['service:travel'] + ['topic:telvanni_hortator', 'choice:2', 'goodbye'] * 3 + [
            'goodbye', 'service:travel', 'goodbye', 'goodbye', 'goodbye', 'service:travel', 'goodbye', 'service:travel',
            'goodbye', 'service:travel'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(('waitfor line "killed, ', 'assert journal ')) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg magic', 'dbg inventory use'))])
        # the one sale is the Shadow Shield's, on Verick Gemain's page, before Folms Mirel's page
        self.assertEqual([t for t in texts if t.startswith('dbg barter sell ')], ['dbg barter sell shadow_shield 1'])
        self.assertLess(texts.index('dbg barter sell shadow_shield 1'),
                        texts.index('dbg interact ref %d walk path' % FOLMS_REF))
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'dbg rest', 'set gamehour', 'addtopic',
                                                            'dbg topic', 'dbg unlock', 'dbg doorlocks', 'dbg god',
                                                            'dbg vanish', 'aw_placed aim', 'dbg aim', 'positioncell',
                                                            'dbg fly', 'dbg travel walk', 'dbg consume',
                                                            'dbg levitate on'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()
                          or '->moddisposition' in t.lower() or '->setdisposition' in t.lower()
                          or 'persuade:' in t])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot and by the run key but for the paid boat and rides; the purse read from the console at the start, at
        # each ride and page before and after, and before the save; each purchase on its own line
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount', 'dbg barter '))]
        purse = 'player->getitemcount gold_001'

        def door(ref, to):
            return ['dbg goto ref %d walk path' % ref, 'dbg interact ref %d walk path' % ref, 'waitfor map %s timeout 300'
                    % to]

        def ride(ref, row, to):
            return [purse, 'dbg interact ref %d walk path' % ref, 'dbg travel ride %s' % row, 'waitfor map %s timeout 300'
                    % to, purse]

        def buy(ref, *wares, verb='buy'):
            return [purse, 'dbg interact ref %d walk path' % ref, 'dbg barter status'] + [
                'dbg barter %s %s %d' % ((verb,) + w) for w in wares] + [purse]
        want = ([purse] + ride(SEDYNI_REF, 'sadrith mora', 'vf2332') + ['dbg goto ref %d run path' % COUNCIL_DOOR] +
                door(COUNCIL_DOOR, COUNCIL_ENTRY) + door(ENTRY_DOOR, COUNCIL_HALL) +
                ['dbg interact ref %d walk path' % r for r in (RYON_REF, UVULAS_REF, ULESSEN_REF)] +
                door(HALL_OUT, COUNCIL_ENTRY) + door(ENTRY_OUT, 'vf2348') + ['dbg goto ref %d run path' % ANIS_DOOR] +
                door(ANIS_DOOR, ANIS_SHOP) + buy(ANIS_REF, ('p_levitation_s', 1)) + door(ANIS_OUT, 'vf2384') +
                ['dbg goto ref %d run path' % r for r in (GIDREN_DOOR, SHRINE_DOOR)] + door(SHRINE_DOOR, SHRINE) +
                door(SHRINE_HALL_DOOR, 'ri1fde52a8fa') + door(WH_GUILD_DOOR, 'rib0a7ba650e') +
                ['dbg goto ref %d walk path' % INIEL_REF] +
                ride(INIEL_REF, 'caldera guild of mages', CALDERA_MAGES) + door(GUILD_OUT, 'vf0870') +
                ['dbg goto ref %d run path' % VERICK_DOOR] + door(VERICK_DOOR, VERICK_SHOP) +
                buy(VERICK_REF, ('shadow_shield', 1), verb='sell') + door(VERICK_OUT, 'vf0870') +
                ['dbg goto ref %d run path' % GUILD_DOOR] + door(GUILD_DOOR, CALDERA_MAGES) +
                buy(FOLMS_REF, ('sc_nerusislockjaw', 3), ('sc_summongoldensaint', 1)) +
                buy(ERNAND_REF, ('p_levitation_s', 1)) +
                ride(EMELIA_REF, 'ald-ruhn guild of mages', 'ride87a1e2dc') + buy(ANARENEN_REF, ('p_levitation_s', 1)) +
                ride(ERRANIL_REF, 'balmora guild of mages', 'bmmages') + buy(AJIRA_REF, ('p_levitation_s', 1)) +
                ride(MASALINIE_REF, 'sadrith mora wolverine hall mages guild', 'rib0a7ba650e') + [purse])
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x],
                         [x for i, x in enumerate(want) if not i or want[i - 1] != x])
        # the weapon put away before the shipmaster's window and each Mouth's and merchant's (fDispWeaponDrawn)
        boat = texts.index('dbg interact ref %d walk path' % SEDYNI_REF)
        self.assertIn('dbg ready none', texts[boat - 8:boat])
        for ref in (RYON_REF, UVULAS_REF, ULESSEN_REF, ANIS_REF, VERICK_REF, FOLMS_REF, ERNAND_REF, ANARENEN_REF,
                    AJIRA_REF):
            at = texts.index('dbg interact ref %d walk path' % ref)
            self.assertIn('dbg ready none', texts[at - 4:at], ref)
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (SEDYNI_REF, COUNCIL_DOOR, ANIS_DOOR, GIDREN_DOOR, SHRINE_DOOR, VERICK_DOOR, GUILD_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (ENTRY_DOOR, RYON_REF, UVULAS_REF, ULESSEN_REF, HALL_OUT, ENTRY_OUT, ANIS_REF, ANIS_OUT,
                    SHRINE_HALL_DOOR, WH_GUILD_DOOR, INIEL_REF, GUILD_OUT, VERICK_REF, VERICK_OUT, FOLMS_REF, ERNAND_REF,
                    EMELIA_REF, ANARENEN_REF, ERRANIL_REF, AJIRA_REF, MASALINIE_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[KIT]['stages'] if s['kind'] == 'road'], [1] * 6)
        calls = [t for _, t in script_lines(ROOT / 'tests' / 'macros' / (KIT + '.awdbg'))]
        self.assertIn('call quests/main/seg_sell_verick_shadow_shield', calls)
        self.assertIn('dbg logtofile r62-shieldsale', texts)
        for seg, log in (('seg_boat_sedyni_to_sadrith_mora', 'boatsadrith'), ('seg_guide_iniel_to_caldera',
                                                                             'guidecaldera'),
                         ('seg_guide_emelia_to_aldruhn', 'guidealdruhn'), ('seg_guide_erranil_to_balmora',
                                                                          'guidebalmora'),
                         ('seg_guide_masalinie_to_sadrith_mora', 'guide')):
            self.assertIn('call quests/main/%s r62-%s' % (seg, log), calls)
            self.assertIn('dbg logtofile r62-%s' % log, texts)
        # rung 24's ride by the same guide keeps its own log
        r24 = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/from_corprus_orders_to_divayth_fyr.awdbg')]
        self.assertIn('call quests/main/seg_guide_masalinie_to_sadrith_mora r24-guide', r24)

    def test_the_start_reads_what_rung_61_keeps(self):
        # rung 61's kept stage holds the journal, the book and the scroll this rung's start asserts
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_aryon_vote.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_aryon_vote.awdbg')]
        for line in ('assert map vf2052', 'assert journal B7_AryonHort = 55', 'assert journal B7_TelvanniBook = 1',
                     'assert journal B7_DrathaHort = 60', 'assert item bk_brownbook426 = 1',
                     'assert item sc_summongoldensaint = 1', 'assert item war_axe_airan_ammu = 1', 'assert bounty = 0'):
            self.assertIn(line, kept)
            self.assertIn(line, start)
        self.assertIn('call mechanics/saves/console_named_save aryon_vote', kept)
        # the shield this rung sells is carried at its start and gone at its end
        self.assertIn('assert item shadow_shield = 1', start)
        end = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_telvanni_kit.awdbg')]
        self.assertIn('assert item shadow_shield = 0', end)

    def test_the_gold_is_checked_at_the_start_and_after_the_shields_sale(self):
        # the rung's one income is the Shadow Shield's sale: one gold check at the start, the floor the fares and
        # purchases before it take, and one after it, the floor the rest take (GOLD_FLOORS, gold_floor); the console's
        # purse read after the ledger's echo at the start, after the sale and at the end, and before and after every
        # ride and page
        texts = self.steps()
        self.assertIn(KIT, tql.GOLD_FLOORS)
        checks = [t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)]
        self.assertEqual(checks, ['waitfor item gold_001 >= %d timeout 10' % gold_floor(KIT, s)
                                  for s in ('start', 'shieldsale')])
        for check in checks:
            self.assertEqual(texts[texts.index(check) - 1], 'player->getitemcount gold_001')
        for seg, sid in (('seg_from_aryon_vote', 'start'), ('seg_sell_verick_shadow_shield', 'shieldsale'),
                         ('seg_kept_telvanni_kit', None)):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            said = [t for t in lines if t.startswith('echo the gold ledger carries ')]
            self.assertEqual(len(said), 1, seg)
            self.assertEqual(lines[lines.index(said[0]) + 1], 'player->getitemcount gold_001')
            if sid:
                self.assertTrue(said[0].endswith(' take %d' % gold_floor(KIT, sid)), seg)
        self.assertEqual(sum(1 for t in texts if t == 'player->getitemcount gold_001'), 24)
        rows = dict(ledger(KIT))[KIT]
        changes = [(st, c) for st, c, _, _ in rows if c]
        self.assertEqual([st for i, (st, _) in enumerate(changes) if not i or changes[i - 1][0] != st], [
            'boatsadrith', 'anisbuy', 'guidecaldera', 'shieldsale', 'folmsbuy', 'ernandbuy', 'guidealdruhn',
            'anarenenbuy', 'guidebalmora', 'ajirabuy', 'guide'])
        self.assertEqual([st for st, c in changes if c > 0], ['shieldsale'])
        sale = [st for st, _ in changes].index('shieldsale')
        self.assertEqual(gold_floor(KIT, 'start'), -sum(c for _, c in changes[:sale]))
        self.assertEqual(gold_floor(KIT, 'shieldsale'), -sum(c for _, c in changes[sale + 1:]))

    def test_the_rung_passes_with_the_mouths_and_the_kit(self):
        lines = self.run_kit()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        for quest in ('B7_GothrenHort', 'B7_NelothHort', 'B7_TheranaHort'):
            ups = [x for x in lines if x.startswith('Event: Journal updated (id: %s,' % quest)]
            self.assertEqual(ups, ['Event: Journal updated (id: %s, index 5)' % quest])
        bought = [' '.join(x.split()[3:5]) for x in lines if x.startswith('barter: buy: done: ')]
        self.assertEqual(bought, ['1 p_levitation_s', '3 sc_nerusislockjaw', '1 sc_summongoldensaint',
                                  '1 p_levitation_s', '1 p_levitation_s', '1 p_levitation_s'])
        # the purse read at the start, before and after each ride and page, and at the end: the ledger's rows
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse = self.SAVED['items']['gold_001']
        want, now, last = [purse], purse, None
        for st, c, _, after in dict(ledger(KIT))[KIT]:
            if c and st == last:   # a stage's second purchase (Folms Mirel's): one read after both
                want, now = want[:-1] + [after], after
            elif c:
                want, now, last = want + [now, after], after, st
        self.assertEqual(gold, want + [now])
        offer = sum(sum(each) for _, _, each in stage_sales(KIT, 'shieldsale'))
        self.assertEqual(now, purse - gold_floor(KIT, 'start') + offer - gold_floor(KIT, 'shieldsale'))
        # the sale on its done line, within Verick Gemain's gold (MERCHANT_GOLD)
        done = [x.split(' (')[0].split(' ', 3)[3] for x in lines if x.startswith('barter: sell: done: ')]
        self.assertEqual(done, ['1 shadow_shield'])
        self.assertLessEqual(offer, MERCHANT_GOLD['verick gemain'])

    def test_a_page_without_the_chest_levitation_fails_anisbuy(self):
        # her chest's potion not on her page (the owned wares, BARTER-STOCK-OWNED-CONTAINERS-MISSING-75): the buy's done
        # line never comes, and the run stops in her shop, never at a guide or a fight without the potion
        with mock.patch.dict(WARES, {'anis seloth': {}}):
            lines = self.run_kit()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage anisbuy, '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person iniel')])

    def test_a_purse_under_the_rungs_costs_stops_at_the_start(self):
        # less gold than the fares and purchases before the sale take: the start's check stops the run on Vos' dock,
        # never at a page or a guide it cannot pay
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=gold_floor(KIT, 'start') - 1))
        lines = self.run_kit(saved=saved)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL rung 0 the start state (stage start): '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith(('goto: start: ', 'travel: ride'))])

    def test_a_purse_the_sale_cannot_lift_to_the_rest_stops_after_the_sale(self):
        # the start's floor exactly, and the offer less than the costs after it: the check after the sale stops the run
        # in Verick Gemain's shop by name, never at Folms Mirel's page or a guide it cannot pay; the least purse the rung
        # passes from is the start's floor plus what the sale leaves short (gold_floor of both checks)
        offer = sum(sum(each) for _, _, each in stage_sales(KIT, 'shieldsale'))
        least = gold_floor(KIT, 'start') + max(0, gold_floor(KIT, 'shieldsale') - offer)
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=least - 1))
        lines = self.run_kit(saved=saved)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage shieldsale, '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person folms mirel')])
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=least))
        v, line = judge(self.run_kit(saved=saved))
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))

    def test_a_merchant_who_cannot_pay_fails_the_shields_sale_by_name(self):
        # Verick Gemain with less gold than his offer: the page refuses the sale (sBarterDialog2), its done line never
        # comes, and the run stops in his shop, never at Folms Mirel's page it could not pay
        offer = sum(sum(each) for _, _, each in stage_sales(KIT, 'shieldsale'))
        with mock.patch.dict(MERCHANT_GOLD, {'verick gemain': offer - 1}):
            lines = self.run_kit()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage shieldsale, '), '\n'.join(v.lines()))
        self.assertTrue([x for x in lines if x.startswith('barter: sell: REFUSED: merchant cannot pay: shadow_shield ')])
        self.assertFalse([x for x in lines if x.startswith('interact: start: person folms mirel')])

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_kit()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/telvanni_kit.aws',
            'dbg loadgame: loading file saves/files/telvanni_kit.aws', 'Game restored: Hors.'])


if __name__ == '__main__':
    unittest.main()
