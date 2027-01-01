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
from test_quest_ladder import (ARYON, AZURA, BEHIND, BRIBES_PAID, DAYNALI_REF, DRATHA, ERABENIMSUN, GOTHREN, KIT,
                               LOWER_TOWER, NELOTH, THERANA, TELVANNI_HORT, outdoors,
                               MERCHANT_GOLD, PLACES, RIDES, ROOMS, ROOT, SEDYNI_REF, STRIDER_ROWS, TITLES, TONAS_REF,
                               TOWER_DOOR,
                               TOWER_OUT, VOS_SIGN, WARES, a2_4, chain_lines, gold_floor, held_by, judge, keep_gold,
                               ledger, ql, ranks_at, saved_gold, script_lines, stage_fare, stage_sales, stage_trades,
                               trade_terms)  # noqa: E402
from test_quest_ladder_zainab import (GIDREN_DOOR, INIEL_REF, MOLAG, SHRINE, SHRINE_DOOR, SHRINE_HALL_DOOR,
                                      WH_GUILD_DOOR, ZainabTaskRun)  # noqa: E402


DRATHA_STEPS = 960   # tools/macro_library.py expands it to that many steps (each until's body once)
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
# the wise woman's yurt door out (ERAB_WISE_OUT) is test_quest_ladder_zainab.py's MANIRAI_OUT, its row written once there
# (to 109739.7 -3907.8 634.5, turned 282: facing W). Up to the v0.0.75-dev12 line this module set its own row over it at
# import ("global ... 635, facing S"), so every module loaded after this one read that door's arrival from here; one
# row per door now (GOTO-POINT-COUNTED-WHILE-BLOCKED-75, the shrine's two doors below, the same fault;
# DoorRowsTests.test_the_shared_doors_keep_their_one_row)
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
        asked = tql.answers_asked(texts)
        self.assertEqual(asked, ['goodbye', 'goodbye', 'service:travel', 'service:travel', 'service:travel', 'goodbye',
                                 'persuade:bribe100 until 80 max 25', 'topic:telvanni_hortator', 'choice:1', 'choice:1',
                                 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(tql.FIGHT_READS + ('assert journal ',)) or t.startswith((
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
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 0 the start state (stage start): step failed: assert item '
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
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 4 topic offered (stage dratha): '),
                        '\n'.join(v.lines()))
        self.assertIn('the goal 80 not reached: the try limit (max 25), disposition %d to %d in 25 tries'
                      % (dratha_start(), dratha_start()), line)
        self.assertFalse([x for x in lines if x.startswith('Event: Journal updated (id: B7_DrathaHort')])

    def test_a_flight_with_no_route_fails_the_ascent(self):
        lines = self.run_dratha(change={('dbg goto ref %d fly' % GELDUIN, 1): {'out': [
            'goto: start: person gelduin, reference %d, base; by fly' % GELDUIN,
            'goto: done: failed: no route: no open line up from here within the flight\'s tilt']}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 2 approach possible (stage ascent): leg 2 of 3: '),
                        '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person dratha')])

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_dratha()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/dratha_vote.aws',
            'dbg loadgame: loading file saves/files/dratha_vote.aws', 'Game restored: Hors.'])


ARYON_STEPS = 411   # tools/macro_library.py expands it to that many steps (each until's body once)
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
            return ['geteffect sEffectLevitate -> %d' % bool(self.game.get('levitating'))]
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
        asked = tql.answers_asked(texts)
        self.assertEqual(asked, ['service:travel', 'topic:telvanni_hortator', 'choice:2', 'topic:telvanni_councilors',
                                 'topic:archmagister_gothren', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(tql.FIGHT_READS + ('assert journal ',)) or t.startswith((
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
        # no gold check of the ledger's figure in the rung (the boat's 1 gold needs no floor, and a check of the ledger's
        # figure would fail with any change in the purse rung 59's bribes leave, which the game's rolls decide in play):
        # one check, at the keep, the floor rung 62's start asks (the hand-over, keep_gold, off GOLD_FLOORS too); the
        # console's purse read after the ledger's echo at the start and the end, and before and after the paid boat
        texts = self.steps()
        self.assertNotIn(ARYON, tql.GOLD_FLOORS)
        self.assertEqual([t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)],
                         ['assert item gold_001 >= %d' % keep_gold(ARYON)])
        self.assertEqual(keep_gold(ARYON), gold_floor(KIT, 'start'))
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
        reads = [x for x in lines if x.startswith('geteffect sEffectLevitate -> ')]
        self.assertEqual([reads[0], reads[-1]], ['geteffect sEffectLevitate -> 1', 'geteffect sEffectLevitate -> 0'])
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
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 2 approach possible (stage ascent): leg 2 of 3: '),
                        '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person aryon')])

    def test_a_levitate_that_never_runs_out_stops_the_walk_to_aryon(self):
        # the Levitate read 1 for every try of the wait: the walk never starts with the player still flying
        lines = self.run_aryon(change={('player->GetEffect sEffectLevitate', k): {'out': [
            'geteffect sEffectLevitate -> 1']} for k in range(1, 32)})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 2 approach possible (stage ascent): leg 2 of 3: '),
                        '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('goto: start: person aryon')])

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_aryon()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/aryon_vote.aws',
            'dbg loadgame: loading file saves/files/aryon_vote.aws', 'Game restored: Hors.'])


KIT_STEPS = 954   # tools/macro_library.py expands it to that many steps (each until's body once)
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
        asked = tql.answers_asked(texts)
        self.assertEqual(asked, ['service:travel'] + ['topic:telvanni_hortator', 'choice:2', 'goodbye'] * 3 + [
            'goodbye', 'service:travel', 'goodbye', 'goodbye', 'goodbye', 'service:travel', 'goodbye', 'service:travel',
            'goodbye', 'service:travel'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(tql.FIGHT_READS + ('assert journal ',)) or t.startswith((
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
        # and one at the keep: the floor rung 63's start asks, read over the save (the hand-over, keep_gold)
        self.assertEqual(checks, ['waitfor item gold_001 >= %d timeout 10' % gold_floor(KIT, s)
                                  for s in ('start', 'shieldsale')] + ['assert item gold_001 >= %d' % keep_gold(KIT)])
        for check in checks[:2]:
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
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 0 the start state (stage start): '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith(('goto: start: ', 'travel: ride'))])

    def test_a_purse_the_sale_cannot_lift_to_the_rest_stops_after_the_sale(self):
        # the start's floor exactly, and the offer less than the costs after it: the check after the sale stops the run
        # in Verick Gemain's shop by name, never at Folms Mirel's page or a guide it cannot pay; a purse that pays the
        # rung's costs and leaves less than rung 63's start asks stops at the keep, over the save it would start from
        # (the hand-over, keep_gold); the least purse the rung passes from is the start's floor plus what the sale leaves
        # short of the costs after it and the hand-over (gold_floor of both checks, keep_gold)
        offer = sum(sum(each) for _, _, each in stage_sales(KIT, 'shieldsale'))
        paid = gold_floor(KIT, 'start') + max(0, gold_floor(KIT, 'shieldsale') - offer)
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=paid - 1))
        lines = self.run_kit(saved=saved)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage shieldsale, '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person folms mirel')])
        least = gold_floor(KIT, 'start') + max(0, gold_floor(KIT, 'shieldsale') + keep_gold(KIT) - offer)
        self.assertGreater(least, paid)
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=paid))
        v, line = judge(self.run_kit(saved=saved))
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step ') and
                        '(stage kitkept): step failed: assert item gold_001 >= %d ' % keep_gold(KIT) in line,
                        '\n'.join(v.lines()))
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


GOTHREN_STEPS = 1485   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 63's places (Morrowind.esm; the maps the dev9 build's world manifest, room table and door audit give): Wolverine
# Hall's door down to the Imperial Shrine (to -320 -96 0 in the shrine) and the shrine's outer door (to 148896 28512
# 1472 in cell 18,3); in Tel Aruhn the Tower Entry's low door (to 4053.1 3844.2 13716.1 in the Entry), Brarayni Sarys,
# the Entry's low door out (to 126294.2 46991.5 851.6), the spiral ramp's middle door (to 4045.6 4479.8 14222.8 on the
# Entry's upper floor), the upper floor's door into the Tower Living Quarters (to 4608.3 4361.6 14416.5), the Living
# Quarters' balcony door (to 126267.4 45966.1 3299.9 on the balcony's walk), the Upper Tower's door (to 11.4 -1310.4
# -123.2), Archmagister Gothren and his two Dremora, the Upper Tower's door out (to 126224.6 45887.3 3714.6), the
# Living Quarters' balcony door from the walk (to 4089.6 4110.0 14934.1), Barusi Venim, the Living Quarters' door back
# (to 4562.6 3827.3 14439.9) and the Entry's middle door out (to 126143.6 45548.2 2098.1); the open world's locals the
# global less the cell's centre, over 4, the rooms' the master over 4 (no recentre)
ARUHN_ENTRY, ARUHN_QUARTERS, ARUHN_UPPER = 'rif574b0a4d5', 'ried9eb954bf', 'rifd12d81921'
SHRINE_DOWN, SHRINE_OUT, ARUHN_LOW_DOOR, BRARAYNI_REF, ARUHN_LOW_OUT = 361236, 479561, 315091, 315228, 315342
RAMP_DOOR, QUARTERS_DOOR, BALCONY_DOOR, UPPER_DOOR_63, GOTHREN_REF = 162590, 315292, 315459, 162606, 315154
GUARD_ONE, GUARD_TWO, UPPER_OUT_63, BALCONY_IN, BARUSI_REF = 482893, 482894, 315159, 273853, 315344
QUARTERS_BACK, ENTRY_MIDDLE_OUT, DAYNAS_REF, WH_GUILD_OUT = 315454, 315230, 404164, 369092
ROOMS[ARUHN_ENTRY] = 'Tel Aruhn, Tower Entry'
ROOMS[ARUHN_QUARTERS] = 'Tel Aruhn, Tower Living Quarters'
ROOMS[ARUHN_UPPER] = 'Tel Aruhn, Upper Tower'
PLACES[SHRINE_DOWN] = ('door', 'in_impsmall_loaddoor_01', 'ri1fde52a8fa', None, None, '640 1056 3568', None)
PLACES[SHRINE_OUT] = ('door', 'in_impsmall_door_01', SHRINE, None, None, '15 -9 0', None)
PLACES[ARUHN_LOW_DOOR] = ('door', 'ex_t_door_01', 'vf2251', '15,5', AZURA, '-180 436 226', '126257 46800 904')
PLACES[BRARAYNI_REF] = ('person', 'brarayni sarys', ARUHN_ENTRY, None, None, '954 1069 3406', None)
PLACES[ARUHN_LOW_OUT] = ('door', 'in_t_door_small_load', ARUHN_ENTRY, None, None, '1027 864 3374', None)
PLACES[RAMP_DOOR] = ('door', 'ex_t_door_01', 'vf2251', '15,5', AZURA, '-227 154 536', '126067 45670 2145')
PLACES[QUARTERS_DOOR] = ('door', 'in_t_door_small_load', ARUHN_ENTRY, None, None, '1123 992 3596', None)
PLACES[BALCONY_DOOR] = ('door', 'in_t_door_small', ARUHN_QUARTERS, None, None, '1040 992 3712', None)
PLACES[UPPER_DOOR_63] = ('door', 'ex_t_door_01', 'vf2251', '15,5', AZURA, '-168 246 947', '126304 46040 3789')
PLACES[GOTHREN_REF] = ('person', 'gothren', ARUHN_UPPER, None, None, '127 -109 16', None)
PLACES[GUARD_ONE] = ('creature', 'dremora_gothren_guard1', ARUHN_UPPER, None, None, '100 -112 19', None)
PLACES[GUARD_TWO] = ('creature', 'dremora_gothren_guard2', ARUHN_UPPER, None, None, '130 -136 20', None)
PLACES[UPPER_OUT_63] = ('door', 'ex_t_door_01', ARUHN_UPPER, None, None, '38 -346 -25', None)
PLACES[BALCONY_IN] = ('door', 'ex_t_door_02', 'vf2251', '15,5', AZURA, '-205 197 825', '126157 45843 3299')
PLACES[BARUSI_REF] = ('person', 'barusi venim', ARUHN_QUARTERS, None, None, '1247 1106 3588', None)
PLACES[QUARTERS_BACK] = ('door', 'in_t_door_small', ARUHN_QUARTERS, None, None, '1136 1056 3582', None)
PLACES[ENTRY_MIDDLE_OUT] = ('door', 'ex_t_door_01', ARUHN_ENTRY, None, None, '1012 1160 3558', None)
# GOTO-POINT-COUNTED-WHILE-BLOCKED-75: the shrine's two doors (SHRINE_DOWN, SHRINE_OUT) are rung 24's too; their
# arrivals are written once, in tests/quest_ladder_data.py's BEHIND, from the master (the outer door turned 0: facing
# N). Up to the v0.0.75-dev12 line this module set its own rows over them at import, the outer door "facing S", and on
# the merged line 5a91bcfd0 rung 24's test (test_quest_ladder.DivaythFyrTests) failed whenever this module was loaded
# before it; DoorRowsTests below keeps one row per door
BEHIND[ARUHN_LOW_DOOR] = (ARUHN_ENTRY, 'map %s, Interior, cell "Tel Aruhn, Tower Entry", local 1013 961 3429, facing N'
                          % ARUHN_ENTRY)
BEHIND[ARUHN_LOW_OUT] = ('vf2251', 'map vf2251, Exterior, cell 15,5 (%s), local -171 484 213, global 126294 46992 852, '
                                   'facing N' % AZURA)
BEHIND[RAMP_DOOR] = (ARUHN_ENTRY, 'map %s, Interior, cell "Tel Aruhn, Tower Entry", local 1011 1120 3556, facing N'
                     % ARUHN_ENTRY)
BEHIND[QUARTERS_DOOR] = (ARUHN_QUARTERS, 'map %s, Interior, cell "Tel Aruhn, Tower Living Quarters", local 1152 1090 '
                                         '3604, facing W' % ARUHN_QUARTERS)
BEHIND[BALCONY_DOOR] = ('vf2251', 'map vf2251, Exterior, cell 15,5 (%s), local -177 228 825, global 126267 45966 3300, '
                                  'facing N' % AZURA)
BEHIND[UPPER_DOOR_63] = (ARUHN_UPPER, 'map %s, Interior, cell "Tel Aruhn, Upper Tower", local 3 -328 -31, facing N'
                         % ARUHN_UPPER)
BEHIND[UPPER_OUT_63] = ('vf2251', 'map vf2251, Exterior, cell 15,5 (%s), local -188 208 929, global 126225 45887 3715, '
                                  'facing S' % AZURA)
BEHIND[BALCONY_IN] = (ARUHN_QUARTERS, 'map %s, Interior, cell "Tel Aruhn, Tower Living Quarters", local 1022 1028 3734, '
                                      'facing S' % ARUHN_QUARTERS)
BEHIND[QUARTERS_BACK] = (ARUHN_ENTRY, 'map %s, Interior, cell "Tel Aruhn, Tower Entry", local 1141 957 3610, facing E'
                         % ARUHN_ENTRY)
BEHIND[ENTRY_MIDDLE_OUT] = ('vf2251', 'map vf2251, Exterior, cell 15,5 (%s), local -208 123 525, global 126144 45548 '
                                      '2098, facing S' % AZURA)
RIDES['Daynas Darys'] = tuple(STRIDER_ROWS['Daynas Darys'])
# Archmagister Gothren's Telvanni Hortator (the two choices listed, no journal), the story (30: his delay), goodbye (the
# model's INFO numbers; the master's text of the journal index)
GOTHREN_30 = ('I asked Archmagister Gothren if he would vote for me as Hortator of House Telvanni. He listened to my '
              'story carefully, and said he found my proofs persuasive. He said, however, that it was a very grave '
              'responsibility to make such a decision, and that he would need some time to reflect and consider, and to '
              'confer with other councilors.')
GOTHREN_TALKS = (
    ('Telvanni Hortator', 6301, []), ('Telvanni Hortator', 6302, a2_4('B7_GothrenHort', 30, GOTHREN_30)),
    (None, -1, []),
)
# the scrolls read in the Upper Tower (Morrowind.esm BOOK: their names), the axe's record (WEAP war_axe_airan_ammu:
# AxeOneHand, health 640), the Dremora's game name, and what Gothren's body holds (his NPC_ inventory)
SCROLL_NAMES = {'sc_summongoldensaint': 'Scroll of Summon Golden Saint', 'sc_nerusislockjaw': "Scroll of Nerusi's Lockjaw"}
AXE_HEALTH = 640
GOTHREN_BODY = {'daedric dagger': 1, 'extravagant_robe_01': 1, 'extravagant_shoes_01': 1, 'sc_hellfire': 1,
                'p_restore_magicka_e': 9, 'p_restore_health_q': 3, 'p_restore_fatigue_q': 4}
GOTHREN_RIDES = (('boatmora', 'Tel Mora'), ('boataruhn', 'Tel Aruhn'))
JOINS = "it joins a fight (an ally's, or a guard's against a fighting creature)"


class GothrenDeadRun(TelvanniKitRun):
    """TelvanniKitRun from Wolverine Hall's guild hall: the Bonemold pieces and the War Axe of Airan-Ammu put on (the
    inventory window's own equip; a worn thing's action is Unequip), its condition (engine/aga/src/aw_security.c: the
    worn copy, AXE_HEALTH of AXE_HEALTH), Gals Arethi's and Tonas Telvani's boats, Brarayni Sarys's and Barusi Venim's
    Barter pages (WARES, SOLD, MERCHANT_GOLD: the dagger by Max Sale), Gothren's answers (GOTHREN_TALKS), the scrolls
    read by the Magic window and the attack key (aw_cast.c use_item's line, the copy taken), Woad (a power: its
    selection's line, the Shield on the player), the first blow on the guard (aw_events.c on_attack: the guard's attack
    and, by aw_mwhost.c join_fights, Gothren's and the other guard's), dbg npcattack on Gothren (aw_fight.c: SLAIN
    killed), the guards' fight (dbg fightallhostiles) and his body searched (dbg npcloot). ASSAULT: a bounty after the
    first blow (as if the guard's blow were a crime); ALONE: the guard fights alone, nobody joins; NO_SHIELD: Woad's
    Shield never on; UNDER: {a body: the body that lies on it}: the use key's focus finds the upper one only, until it is
    disposed of (GONE)."""

    assault = alone = no_shield = False
    under = {}
    skim = 0   # gold that leaves the player's purse with the sale, apart from the page's line (a purse that rose short)

    def __init__(self, **kw):
        kw.setdefault('talks', GOTHREN_TALKS)
        super().__init__(**kw)
        self.chosen, self.shield = None, False
        self.foes_63, self.dead_63, self.worn_63 = [], set(), set()
        self.body, self.gone = dict(GOTHREN_BODY), set()

    def attacked(self, ref, cause):
        """aw_events.c on_attack's line: who attacks the player, where, and why."""
        oid = PLACES[ref][1]
        if ref not in self.foes_63:
            self.foes_63.append(ref)
        self.game['hostile'] = True
        return 'Event: Attack (attacker: %s, reference %d, at local %s; cause: %s; at %s)' % (
            oid, ref, PLACES[ref][5], cause, self.place(ref))

    def window_word(self, text, n):
        if text == 'dbg magic select woad':   # aw_winkeys_rules.c: a power's row on the Magic window
            self.chosen = 'woad'
            return ['magic: select: done: woad ("Woad"), a power, with the Magic window\'s own keys (row 1 of 9; '
                    'Enter); the window says "Woad: a power, once a day"; the Magic window closed']
        return super().window_word(text, n)

    def command(self, text, n):
        g = self.game
        m = re.match(r'^dbg inventory equip "?(bonemold_boots|bonemold_towershield)"?$', text)
        if m:   # aw_winkeys_rules.c: armour put on (the hands keep the weapon); a worn thing's action is Unequip
            oid = m.group(1)
            if oid in self.worn_63:
                return ['inventory: equip: REFUSED: already worn: %s ("%s") is worn (its action is Unequip); the '
                        'inventory window closed' % (oid, oid.title())]
            self.worn_63.add(oid)
            return ['inventory: equip: done: 1 %s ("%s") with the inventory window\'s own keys (row 4 of 9, All; E), '
                    'worn 0 -> 1; the window said "Equipped %s"; the inventory window closed' % (
                        oid, oid.title(), oid.title())]
        if text == 'dbg ready weapon' and g.get('right') == 'war_axe_airan_ammu':   # aw_fight.c stance_end
            g['magic'] = False
            return ['dbg ready: weapon: OK in 0.6 s (1 step): readied: weapon War Axe of Airan-Ammu (war_axe_airan_ammu)']
        if text == 'dbg condition weapon' and g.get('right') == 'war_axe_airan_ammu':   # aw_security.c, a slot word
            return ['Condition: war_axe_airan_ammu (worn) %d/%d' % (AXE_HEALTH, AXE_HEALTH)]
        m = re.match(r'^aw_magic select (\S+)$', text)
        if m and m.group(1) in SCROLL_NAMES:   # engine/aga/src/aw_icons.c AW_MagicCommand
            if g['items'].get(m.group(1), 0) < 1:
                return ['Cannot select that: not an owned Cast Once / Cast When Used item.']
            self.chosen = m.group(1)
            return ['Selected magic item: %s.' % SCROLL_NAMES[m.group(1)]]
        if text == 'dbg cast now' and self.chosen in SCROLL_NAMES:   # aw_cast.c use_item: the copy read
            have = g['items'].get(self.chosen, 0)
            if have < 1:
                return []
            g['items'][self.chosen] = have - 1
            return ['Used %s (cast once): 1 effects, %d left.' % (SCROLL_NAMES[self.chosen], have - 1)]
        if text == 'dbg cast now' and self.chosen == 'woad':   # a power: its effects on the player, no line of its own
            self.shield = not self.no_shield
            return []
        if text == 'player->GetEffect sEffectShield':   # aw_mwhost.c, the console's form
            return ['geteffect sEffectShield -> %d' % self.shield]
        m = re.match(r'^dbg goto point (-?\d+) (-?\d+) (-?\d+) walk$', text)
        if m and g['map'] == ARUHN_QUARTERS:   # aw_interact.c spot_frame: in a room its local, straight, on the level
            x, y, z = (int(v) for v in m.group(1, 2, 3))
            return ['goto: start: point %d %d %d, Interior, local units; by walk, straight' % (x, y, z),
                    'goto: done: reached: point %d %d %d (walked 150 units in 3 s; 12 from it on the level, within a '
                    'route point\'s reach 28); at map %s, Interior, cell "%s", local %d %d 3604, facing S; full '
                    'gameplay; route straight' % (x, y, z, g['map'], ROOMS[g['map']], x, y)]
        if text.startswith('dbg barter sell ') and self.skim:
            out = super().command(text, n)
            g['items']['gold_001'] -= self.skim
            return out
        if text == 'dbg npcattack %d noloot limit 5' % GUARD_ONE:
            # the player's keys on the guard for the least limit (aw_fight.c: stopped at the limit, the guard alive):
            # its fight, and the others' joins a second after (aw_mwhost.c join_fights)
            out = ['dbg npcattack: Dremora (reference %d, dremora_gothren_guard1), 40 units away; the limit 5 s'
                   % GUARD_ONE, self.attacked(GUARD_ONE, "the player's blow")]
            if self.assault:
                g['bounty'] = 40
            if not self.alone:
                out += [self.attacked(GOTHREN_REF, JOINS), self.attacked(GUARD_TWO, JOINS)]
            return out + ['dbg npcattack: FAILED: Dremora (reference %d) stopped at the limit after 5.0 s: 3 swings, 2 '
                          'hits, 1 misses, 18 health dealt, 9 taken, 1 blocked, 0 heals; normal play' % GUARD_ONE,
                          'dbg npcattack: at %s, global not known here; Dremora at %s' % (self.place(GUARD_ONE),
                                                                                         PLACES[GUARD_ONE][5])]
        if text == 'dbg npcattack %d noloot limit 600' % GOTHREN_REF:   # aw_fight.c: the player's keys, SLAIN
            first = 'dbg npcattack: Gothren (reference %d, gothren), 60 units away; the limit 600 s' % GOTHREN_REF
            at = 'dbg npcattack: at %s, global not known here; Gothren at %s' % (self.place(GOTHREN_REF),
                                                                                PLACES[GOTHREN_REF][5])
            if 'gothren' in self.dead_63:
                return ['dbg npcattack: FAILED: Gothren (reference %d) dead after 0.0 s: 0 swings, 0 hits, 0 misses, 0 '
                        'health dealt, 0 taken, 0 blocked, 0 heals; normal play' % GOTHREN_REF]
            self.dead_63.add('gothren')
            if GOTHREN_REF in self.foes_63:
                self.foes_63.remove(GOTHREN_REF)
            g['hostile'] = bool(self.foes_63)
            return [first, 'Event: Death (id: gothren, reference %d)' % GOTHREN_REF,
                    'dbg npcattack: OK: Gothren (reference %d) killed after 96.0 s: 61 swings, 38 hits, 23 misses, 290 '
                    'health dealt, 140 taken, 12 blocked, 3 heals; normal play' % GOTHREN_REF, at]
        if text.startswith('dbg fightallhostiles') and self.foes_63:
            foes, self.foes_63 = list(self.foes_63), []
            g['hostile'] = False
            out = ['dbg fightallhostiles: enemy %d: Dremora (reference %d, creature), 90 units away' % (k, r)
                   for k, r in enumerate(foes, 1)]
            for r in foes:
                out.append('Event: Death (id: %s, reference %d)' % (PLACES[r][1], r))
                self.dead_63.add(PLACES[r][1])
            return out + ['dbg fightallhostiles: OK: all enemies down after 70.0 s: %d enemies, %d killed, 0 failed: 52 '
                          'swings, 33 hits, 19 misses, 270 health dealt, 90 taken, 8 blocked, 2 heals; once' % (
                              len(foes), len(foes))]
        m = re.match(r'^dbg npcloot (%d|%d) dispose$' % (GUARD_ONE, GUARD_TWO), text)
        if m:   # aw_fight.c: all that is on a guard's body, then the body gone
            ref = int(m.group(1))
            if ref in self.gone:
                return ['dbg npcloot: REFUSED: reference %d is not here' % ref]
            first = 'dbg npcloot: Dremora (reference %d, %s), 50 units away; the limit 60 s' % (ref, PLACES[ref][1])
            at = 'dbg npcloot: at %s' % self.place(ref)
            if self.under.get(ref, ref) not in self.gone | {ref}:
                return [first, 'dbg npcloot: FAILED: Dremora (reference %d) the use key\'s focus never came onto its body '
                        '(the reason line above) after 13.1 s: 0 swings, 0 hits, 0 misses, 0 health dealt, 0 taken, 0 '
                        'blocked, 0 heals; normal play' % ref, at]
            self.gone.add(ref)
            return [first, 'dbg npcloot: Dremora\'s body is open: 1 items (1 kinds)',
                    'dbg npcloot: Dremora\'s body: Dispose of Corpse, 1 items on it',
                    'Event: Item added (id: a levelled weapon, count 1, now 1)',
                    'dbg npcloot: OK: Dremora (reference %d) looted and its body disposed of after 4.4 s: 0 swings, 0 '
                    'hits, 0 misses, 0 health dealt, 0 taken, 0 blocked, 0 heals; looted 1 item (1 kind); normal play'
                    % ref, at]
        m = re.match(r'^dbg npcloot %d (.+)$' % GOTHREN_REF, text)
        if m:   # aw_fight.c: his body searched, the named things taken
            first = 'dbg npcloot: Gothren (reference %d, gothren), 33 units away; the limit 60 s' % GOTHREN_REF
            at = 'dbg npcloot: at %s; Gothren at %s' % (self.place(GOTHREN_REF), PLACES[GOTHREN_REF][5])
            if 'gothren' not in self.dead_63:
                return [first, 'dbg npcloot: FAILED: Gothren (reference %d) here but not dead' % GOTHREN_REF, at]
            if self.under.get(GOTHREN_REF, GOTHREN_REF) not in self.gone | {GOTHREN_REF}:
                return [first, 'dbg npcloot: FAILED: Gothren (reference %d) the use key\'s focus never came onto its body '
                        '(the reason line above) after 13.1 s: 0 swings, 0 hits, 0 misses, 0 health dealt, 0 taken, 0 '
                        'blocked, 0 heals; normal play' % GOTHREN_REF, at]
            out = [first, 'dbg npcloot: Gothren\'s body is open: %d items (%d kinds)' % (sum(self.body.values()),
                                                                                       len(self.body))]
            taken = 0
            for item in re.findall(r'"([^"]+)"|(\S+)', m.group(1)):
                item = item[0] or item[1]
                k = self.body.pop(item, 0)
                if k:
                    out.append('Event: Item added (id: %s, count %d, now %d)' % (item, k, g['items'].get(item, 0) + k))
                    taken += k
            return out + ['dbg npcloot: Gothren\'s body keeps %d items' % sum(self.body.values()),
                          'dbg npcloot: OK: Gothren (reference %d) looted after 5.8 s: 0 swings, 0 hits, 0 misses, 0 '
                          'health dealt, 0 taken, 0 blocked, 0 heals; looted %d item%s (%d kind%s); normal play' % (
                              GOTHREN_REF, taken, '' if taken == 1 else 's', 1 if taken else 0, '' if taken else 's'),
                          at]
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' (timeout|tries) [0-9.]+$', '', cond)
        m = re.match(r'^(dead|alive) "(gothren|dremora_gothren_guard1|dremora_gothren_guard2)"$', c)
        if m:
            dead = m.group(2) in self.dead_63
            return dead == (m.group(1) == 'dead'), '%s: %s' % (
                m.group(2), 'dead (dead count 1)' if dead else 'alive (dead count 0)')
        return super().condition(cond, out)


class GothrenDeadTests(unittest.TestCase):
    """Rung 63 as a waypoint entry (quests/main/from_telvanni_kit_to_gothren_dead): from the named save telvanni_kit in
    Wolverine Hall's guild hall, the Bonemold Boots and Tower Shield put on and the War Axe of Airan-Ammu in hand, the
    way to Sadrith Mora's dock, Gals Arethi's boat to Tel Mora and Tonas Telvani's to Tel Aruhn, the road to the Tower
    Entry, Brarayni Sarys's Levitation, the climb (the spiral ramp, the upper floor, a Standard Rising Force Potion's
    flight to the Living Quarters' balcony door, the balcony's walk), Archmagister Gothren asked (B7_GothrenHort 30),
    both Golden Saint scrolls read and Woad cast beside him, the first blow on his guard, Gothren fought to his death once
    he attacks (no murder: the bounty read 0), a Lockjaw scroll read at him, the guards fought, his Daedric Dagger taken
    and sold to Barusi Venim by Max Sale after the drop from the gallery, the way back to the dock, kept over
    gothren_dead."""

    # what rung 62's save holds as far as this rung reads it: the three Mouths asked (5), the shield sold, the Lockjaw and
    # Golden Saint scrolls and the Levitations bought; the gold the ledger's, through the chain
    SAVED = {'map': 'rib0a7ba650e',
             'journal': dict(TelvanniKitTests.SAVED['journal'], B7_GothrenHort=5, B7_NelothHort=5, B7_TheranaHort=5),
             'items': dict(TelvanniKitTests.SAVED['items'], gold_001=saved_gold(GOTHREN), shadow_shield=0,
                           p_levitation_s=4, sc_nerusislockjaw=3, sc_summongoldensaint=2, bonemold_towershield=1,
                           bonemold_boots=1)}

    def run_gothren(self, setup=None, **kw):
        tql.ladder_chain(GOTHREN)   # the chain to rung 63, refused by name while an entry on it is missing
        run = GothrenDeadRun(quest=GOTHREN, total=GOTHREN_STEPS, saved=kw.pop('saved', self.SAVED), **kw)
        for k, v in (setup or {}).items():
            setattr(run, k, v)
        return run.log()

    def pass_line(self):
        speaker = {s['id']: s.get('speaker') for s in ql.QUESTS[GOTHREN]['stages']}
        rides = ['%s (Travel to %s, %d gold)' % (sid, row, stage_fare(GOTHREN, sid)) for sid, row in GOTHREN_RIDES]
        bought = ['braraynibuy (%d %s from %s for %d gold)' % (n, item, speaker['braraynibuy'].title(), sum(each))
                  for item, n, each in stage_trades(GOTHREN, 'braraynibuy')]
        sold = ['daggersale (%d %s to %s for %d gold)' % (n, item, speaker['daggersale'].title(), sum(each))
                for item, n, each in stage_sales(GOTHREN, 'daggersale')]
        cast = ['saintone (sc_summongoldensaint)', 'sainttwo (sc_summongoldensaint)', 'woad (woad)']
        worn = ['armour (equip 1 %s)' % i for i in ('bonemold_boots', 'bonemold_towershield', 'war_axe_airan_ammu')]
        return held_by([], 'the road 20 legs, 20 without a teleport; magic items cast: %s; services used: %s; '
                           'purchases played: %s; sales played: %s; items used played: %s' % (
                               ', '.join(cast), ', '.join(rides), ', '.join(bought), ', '.join(sold), ', '.join(worn)))

    def steps(self):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (GOTHREN + '.awdbg'))]

    def test_the_waypoint_starts_from_the_named_file_rung_62_leaves(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(GOTHREN)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'telvanni_kit', 'from': KIT, 'file': True})
        self.assertEqual(e['header']['saves'], ['gothren_dead'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (GOTHREN + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[GOTHREN]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), GOTHREN_STEPS)
        texts = [t for _, t in steps]
        # both boats by their Travel rows, Gothren's topic, the story's row and goodbye, each page closed by its
        # goodbye; no item given, journal set, lock opened, teleport, persuasion or debug aim; the scrolls and Woad by
        # the Magic window and the attack key, the one potion drunk by the inventory window
        asked = tql.answers_asked(texts)
        self.assertEqual(asked, ['service:travel', 'service:travel', 'goodbye', 'topic:telvanni_hortator', 'choice:2',
                                 'goodbye', 'goodbye'])
        # (the Magic list's read-out of the player's active effects casts nothing: QUEST-VERDICT-CAST-EFFECT-UNREAD-76
        # reads the saint scrolls' effect with it, before and after each, as tools/macro_library.py's rule leaves it)
        self.assertFalse([t for t in texts if t not in ql.SPELL_LIST and (
                          '->additem' in t or '->unlock' in t or '->lock' in t
                          or t.startswith(('player->set', 'dbg give', 'aw_inventory give', 'dbg persuade',
                                           'dbg disposition', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg consume')))])
        self.assertEqual([t for t in texts if t in ql.SPELL_LIST], ['aw_magicfx spell list'] * 4)
        self.assertEqual([t for t in texts if t.startswith('dbg inventory use ')], ['dbg inventory use p_levitation_s'])
        self.assertEqual([t for t in texts if t.startswith('dbg magic select ')], [
            'dbg magic select sc_summongoldensaint', 'dbg magic select sc_summongoldensaint', 'dbg magic select woad',
            'dbg magic select sc_nerusislockjaw'])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'dbg rest', 'set gamehour', 'addtopic',
                                                            'dbg topic', 'dbg unlock', 'dbg doorlocks', 'dbg god',
                                                            'dbg vanish', 'aw_placed aim', 'dbg aim', 'aw_aim',
                                                            'positioncell', 'dbg fly', 'dbg travel walk',
                                                            'dbg levitate on', 'dbg bounty', 'dbg crime'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()
                          or '->moddisposition' in t.lower() or '->setdisposition' in t.lower()
                          or '->setfight' in t.lower() or '->startcombat' in t.lower() or 'persuade:' in t])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # the fight: the first blow on the guard with the player's keys for the engine's least limit, Gothren's attack
        # waited for before any blow on him, dbg npcattack never taking things, his dagger alone taken from his body;
        # no strike by the attack key but the casts with the magic readied (no debug aim: the force-target shortcut)
        self.assertEqual([t for t in texts if t.startswith('dbg npcattack')],
                         ['dbg npcattack %d noloot limit 5' % GUARD_ONE, 'dbg npcattack %d noloot limit 600' % GOTHREN_REF])
        # his body never disposed of; a guard's only while the dagger is not carried, when it may lie on him
        search = 'dbg npcloot %d "daedric dagger"' % GOTHREN_REF
        self.assertEqual([t for t in texts if t.startswith('dbg npcloot')],
                         [search] + [t for g in (GUARD_ONE, GUARD_TWO) for t in (
                             'dbg npcloot %d dispose' % g, search)])
        # the whole of it at most twice: the first guard's body may have lain under the second's
        self.assertEqual(texts[texts.index(search) - 1], 'until item "daedric dagger" >= 1 tries 2')
        for i, t in enumerate(texts):
            if re.match(r'^dbg npcloot \d+ dispose$', t):
                self.assertEqual(texts[i - 1:i + 6], [
                    'if item "daedric dagger" < 1', t, 'waitfor line "dbg npcloot: at map" timeout 120', 'sleep 1',
                    search, 'waitfor line "dbg npcloot: at map" timeout 120', 'end'])
        blow = texts.index('dbg npcattack %d noloot limit 5' % GUARD_ONE)
        self.assertEqual(texts[blow - 2:blow + 7], [
            'dbg goto ref %d walk path' % GUARD_ONE, 'waitfor line "goto: done" timeout 120', texts[blow],
            'waitfor line "dbg npcattack: at map" timeout 60',
            'waitfor line "(attacker: gothren, reference %d" timeout 1' % GOTHREN_REF, 'waitfor hostile timeout 10',
            'assert bounty = 0', 'dbg goto ref %d walk path' % GOTHREN_REF, 'waitfor line "goto: done" timeout 60'])
        # (each saint scroll's cast after the read-out of the player's active effects, QUEST-VERDICT-CAST-EFFECT-UNREAD-76)
        attacks = [i for i, t in enumerate(texts) if t == '+attack']
        self.assertEqual([texts[i - 1] for i in attacks], ['aw_magicfx spell list'] * 2 +
                         ['waitfor line "dbg ready: magic: OK" timeout 30'] * 2)
        self.assertEqual([next(texts[j] for j in range(i - 1, -1, -1) if texts[j] not in ql.SPELL_LIST) for i in attacks],
                         ['waitfor line "dbg ready: magic: OK" timeout 30'] * 4)
        self.assertEqual(texts.count('assert bounty = 0'), 6)
        # on foot and by the run key but for the paid boats; the purse read at the start, at each ride and page before
        # and after, and before the save; the drop off the gallery the one point walked in a room
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount gold_001', 'dbg barter ', 'dbg goto point '))
               and not (x.startswith('dbg goto point ') and x.endswith(' path'))]
        purse = 'player->getitemcount gold_001'

        def door(ref, to):
            return ['dbg goto ref %d walk path' % ref, 'dbg interact ref %d walk path' % ref, 'waitfor map %s timeout 300'
                    % to]

        def ride(ref, row, to):
            return [purse, 'dbg interact ref %d walk path' % ref, 'dbg travel ride %s' % row, 'waitfor map %s timeout 300'
                    % to, purse]

        def trade(ref, *wares, verb='buy'):
            return [purse, 'dbg interact ref %d walk path' % ref, 'dbg barter status'] + [
                'dbg barter %s %s %d%s' % ((verb,) + w + ((' max',) if verb == 'sell' else ('',))) for w in wares]
        want = ([purse] + door(WH_GUILD_OUT, 'ri1fde52a8fa') + door(SHRINE_DOWN, SHRINE) + door(SHRINE_OUT, 'vf2380') +
                ['dbg goto ref %d run path' % r for r in (GIDREN_DOOR, GALS_REF)] +
                ride(GALS_REF, 'tel mora', 'vf2141') + ride(TONAS_REF, 'tel aruhn', 'vf2251') +
                ['dbg goto ref %d run path' % ARUHN_LOW_DOOR] + door(ARUHN_LOW_DOOR, ARUHN_ENTRY) +
                trade(BRARAYNI_REF, ('p_levitation_s', 1)) + [purse] + door(ARUHN_LOW_OUT, 'vf2251') +
                door(RAMP_DOOR, ARUHN_ENTRY) + door(QUARTERS_DOOR, ARUHN_QUARTERS) +
                ['dbg goto ref %d fly' % BALCONY_DOOR, 'dbg interact ref %d walk path' % BALCONY_DOOR,
                 'waitfor map vf2251 timeout 300'] +
                door(UPPER_DOOR_63, ARUHN_UPPER) + ['dbg interact ref %d walk path' % GOTHREN_REF] +
                ['dbg goto ref %d walk path' % r for r in (GUARD_ONE, GOTHREN_REF)] +
                door(UPPER_OUT_63, 'vf2251') + door(BALCONY_IN, ARUHN_QUARTERS) +
                ['dbg goto point 1024 1088 3712 walk', 'dbg goto ref %d walk path' % BARUSI_REF] +
                trade(BARUSI_REF, ('"daedric dagger"', 1), verb='sell') + [purse] +
                door(QUARTERS_BACK, ARUHN_ENTRY) + door(ENTRY_MIDDLE_OUT, 'vf2251') +
                ['dbg goto ref %d run path' % DAYNAS_REF, purse])
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x],
                         [x for i, x in enumerate(want) if not i or want[i - 1] != x])
        # the weapon put away before each shipmaster's window and each merchant's and Gothren's (fDispWeaponDrawn)
        for ref in (GALS_REF, TONAS_REF, BRARAYNI_REF, BARUSI_REF, GOTHREN_REF):
            at = texts.index('dbg interact ref %d walk path' % ref)
            self.assertIn('dbg ready none', texts[at - 8:at], ref)
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (GIDREN_DOOR, GALS_REF, TONAS_REF, ARUHN_LOW_DOOR, RAMP_DOOR, UPPER_DOOR_63, BALCONY_IN, DAYNAS_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (WH_GUILD_OUT, SHRINE_DOWN, SHRINE_OUT, BRARAYNI_REF, ARUHN_LOW_OUT, QUARTERS_DOOR, BALCONY_DOOR,
                    GOTHREN_REF, GUARD_ONE, GUARD_TWO, UPPER_OUT_63, BARUSI_REF, QUARTERS_BACK, ENTRY_MIDDLE_OUT):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[GOTHREN]['stages'] if s['kind'] == 'road'], [1] * 5)
        calls = [t for _, t in script_lines(ROOT / 'tests' / 'macros' / (GOTHREN + '.awdbg'))]
        for seg, log in (('seg_boat_gals_to_tel_mora', 'boatmora'), ('seg_boat_tonas_to_tel_aruhn', 'boataruhn'),
                         ('seg_cast_golden_saint saintone', 'saintone'), ('seg_cast_golden_saint sainttwo', 'sainttwo')):
            self.assertIn('call quests/main/%s r63-%s' % (seg, log), calls)
            self.assertIn('dbg logtofile r63-%s' % log, texts)

    def test_the_start_reads_what_rung_62_keeps(self):
        # rung 62's kept stage holds the journals, the book and the kit this rung's start asserts; the Bonemold pieces
        # are rung 59's loot (SOLD_LOOT keeps one of each), read at the start
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_telvanni_kit.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_telvanni_kit.awdbg')]
        for line in ('assert map rib0a7ba650e', 'assert journal B7_GothrenHort = 5', 'assert journal B7_NelothHort = 5',
                     'assert journal B7_TheranaHort = 5', 'assert journal B7_AryonHort = 55',
                     'assert journal B7_DrathaHort = 60', 'assert journal B7_TelvanniBook = 1',
                     'assert item war_axe_airan_ammu = 1', 'assert item p_levitation_s = 4',
                     'assert item sc_nerusislockjaw = 3', 'assert item sc_summongoldensaint = 2', 'assert bounty = 0'):
            self.assertIn(line, kept)
            self.assertIn(line, start)
        self.assertEqual(SOLD_LOOT['bonemold_towershield'], 1)
        self.assertEqual(SOLD_LOOT['bonemold_boots'], 1)
        for line in ('assert item bonemold_towershield = 1', 'assert item bonemold_boots = 1'):
            self.assertIn(line, start)
        self.assertIn('call mechanics/saves/console_named_save telvanni_kit', kept)
        # what the rung ends with: Gothren dead, his delay, the dagger sold, both Saint scrolls and one Lockjaw read
        end = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_gothren_dead.awdbg')]
        for line in ('assert journal B7_GothrenHort = 30', 'assert dead "gothren"', 'assert item "daedric dagger" = 0',
                     'assert item sc_summongoldensaint = 0', 'assert item sc_nerusislockjaw = 2',
                     'assert item p_levitation_s = 4', 'assert bounty = 0'):
            self.assertIn(line, end)

    def test_the_gold_is_checked_at_the_start_only(self):
        # the rung's one income is the dagger's sale and nothing after it costs gold: one gold check at the start, the
        # floor the boats and the Levitation take (GOLD_FLOORS, gold_floor), and none after the sale (its floor 0); the
        # console's purse read after the ledger's echo at the start, after the sale and at the end, and before and
        # after each ride and page
        texts = self.steps()
        self.assertIn(GOTHREN, tql.GOLD_FLOORS)
        self.assertEqual(gold_floor(GOTHREN, 'daggersale'), 0)
        checks = [t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)]
        # and one at the keep: the floor the next rung's start asks, read over the save (the hand-over, keep_gold)
        self.assertEqual(checks, ['waitfor item gold_001 >= %d timeout 10' % gold_floor(GOTHREN, 'start'),
                                  'assert item gold_001 >= %d' % keep_gold(GOTHREN)])
        self.assertEqual(texts[texts.index(checks[0]) - 1], 'player->getitemcount gold_001')
        for seg in ('seg_from_telvanni_kit', 'seg_sell_barusi_dagger', 'seg_kept_gothren_dead'):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            said = [t for t in lines if t.startswith('echo the gold ledger carries ')]
            self.assertEqual(len(said), 1, seg)
            self.assertEqual(lines[lines.index(said[0]) + 1], 'player->getitemcount gold_001')
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_telvanni_kit.awdbg')]
        self.assertTrue([t for t in start if t.startswith('echo the gold ledger carries ')][0].endswith(
            ' take %d' % gold_floor(GOTHREN, 'start')))
        self.assertEqual(sum(1 for t in texts if t == 'player->getitemcount gold_001'), 10)
        rows = dict(ledger(GOTHREN))[GOTHREN]
        changes = [(st, c) for st, c, _, _ in rows if c]
        self.assertEqual([st for st, _ in changes], ['boatmora', 'boataruhn', 'braraynibuy', 'daggersale'])
        self.assertEqual([st for st, c in changes if c > 0], ['daggersale'])
        self.assertEqual(gold_floor(GOTHREN, 'start'), -sum(c for _, c in changes[:3]))
        # the dagger's offer over Barusi Venim's gold: Max Sale sells it for his whole purse
        self.assertEqual(changes[3][1], MERCHANT_GOLD['barusi venim'])

    def test_the_rung_passes_with_gothren_dead_and_no_bounty(self):
        lines = self.run_gothren()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        ups = [x for x in lines if x.startswith('Event: Journal updated (id: B7_GothrenHort,')]
        self.assertEqual(ups, ['Event: Journal updated (id: B7_GothrenHort, index 30)'])
        bought = [' '.join(x.split()[3:5]) for x in lines if x.startswith('barter: buy: done: ')]
        self.assertEqual(bought, ['1 p_levitation_s'])
        done = [x.split(' (')[0].split(' ', 3)[3] for x in lines if x.startswith('barter: sell: done: ')]
        self.assertEqual(done, ['1 daedric dagger'])
        # the guard's attack, then Gothren's and the other guard's joins, before any blow on Gothren; his death; the
        # guards' after it; the dagger taken
        at = [i for i, x in enumerate(lines) if x.startswith('Event: Attack (attacker: ')]
        self.assertEqual([lines[i].split(',')[0] for i in at], ['Event: Attack (attacker: dremora_gothren_guard1',
                                                                'Event: Attack (attacker: gothren',
                                                                'Event: Attack (attacker: dremora_gothren_guard2'])
        died = [x for x in lines if x.startswith('Event: Death (id: ')]
        self.assertEqual(died, ['Event: Death (id: gothren, reference %d)' % GOTHREN_REF,
                                'Event: Death (id: dremora_gothren_guard1, reference %d)' % GUARD_ONE,
                                'Event: Death (id: dremora_gothren_guard2, reference %d)' % GUARD_TWO])
        first = next(i for i, x in enumerate(lines) if x.startswith('dbg npcattack: ') and '(reference %d' % GOTHREN_REF
                     in x)
        self.assertLess(at[1], first)
        used = [x for x in lines if x.startswith('Used ')]
        self.assertEqual(used, ['Used Scroll of Summon Golden Saint (cast once): 1 effects, 1 left.',
                                'Used Scroll of Summon Golden Saint (cast once): 1 effects, 0 left.',
                                "Used Scroll of Nerusi's Lockjaw (cast once): 1 effects, 2 left."])
        # the purse read at the start, before and after each ride and page, and at the end: the ledger's rows
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse = self.SAVED['items']['gold_001']
        want, now = [purse], purse
        for st, c, _, after in dict(ledger(GOTHREN))[GOTHREN]:
            if c:
                want, now = want + [now, after], after
        self.assertEqual(gold, want + [now])

    def test_his_body_under_a_guards_is_searched_once_that_one_is_gone(self):
        # as the thugs' in the Black Shalk Cornerclub: the use key's focus finds the upper body only
        him, one, two = GOTHREN_REF, GUARD_ONE, GUARD_TWO
        for under, gone in (({}, []), ({him: one}, [one]), ({him: two}, [one, two]), ({him: one, one: two}, [two, one]),
                            ({him: two, two: one}, [one, two])):
            lines = self.run_gothren(setup={'under': under})
            v, line = judge(lines)
            self.assertEqual(line, self.pass_line(), '%r\n%s' % (under, '\n'.join(v.lines())))
            self.assertEqual([int(re.search(r'reference (\d+)', x).group(1)) for x in lines
                              if x.startswith('dbg npcloot: OK: Dremora ')], gone, under)
        # never opened though nothing is left on it: the run stops there by name, before the sale
        v, line = judge(self.run_gothren(setup={'under': {him: 0}}))
        self.assertIn('step failed: waitfor line "dbg npcloot: at map" timeout 120', line)

    def test_a_bounty_after_the_first_blow_stops_the_run_by_name(self):
        # the guard's blow taken for a crime: the bounty read after it stops the run in the Upper Tower by name, never
        # a blow on Gothren or a save with a bounty
        lines = self.run_gothren(setup={'assault': True})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 2 approach possible (stage gothren): step failed: '
                                        'assert bounty = 0 '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('dbg npcattack: ') and '(reference %d' % GOTHREN_REF in x])

    def test_gothren_who_never_attacks_is_never_struck(self):
        # the guard fights alone: Gothren's attack never comes in the strike, the run stops before any blow on him
        lines = self.run_gothren(setup={'alone': True})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 2 approach possible (stage gothren): step failed: '
                                        'waitfor line "(attacker: gothren, '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('dbg npcattack: ') and '(reference %d' % GOTHREN_REF in x])
        self.assertFalse([x for x in lines if x.startswith('Used Scroll of Nerusi')])

    def test_the_woad_stage_reads_the_shield_as_the_console_prints_it(self):
        # LADDER-CONSOLE-ANSWER-CASE-75: the console answers GetEffect with its command table's own name, in lower case
        # (engine/aga/src/aw_mwconsole.c, aw_mwhost.c console_spells), as the v0.0.75-dev11 runs printed it; the stage's
        # pattern holds that line, and the model's run with it passes the stage
        woad = [s for s in ql.QUESTS['quests/main/from_telvanni_kit_to_gothren_dead']['stages'] if s['id'] == 'woad'][0]
        rx = woad['lines'][0][0]
        self.assertTrue(re.search(rx, 'geteffect sEffectShield -> 1'), rx)
        self.assertFalse(re.search(rx, 'geteffect sEffectShield -> 0'), rx)
        lines = self.run_gothren()
        self.assertIn('geteffect sEffectShield -> 1', lines)
        v, line = judge(lines)
        self.assertIn('stage woad', '\n'.join(v.lines()))
        self.assertFalse(line.startswith('QUEST RESULT FAIL (stage woad'), line)

    def test_the_saint_scrolls_read_the_saint_and_its_renewal(self):
        # QUEST-VERDICT-CAST-EFFECT-UNREAD-76: the first scroll's effect 113 on the player, the saint's arrival and its
        # distance read; the second scroll renews the same effect (more seconds left than before it) and calls up no
        # second saint (engine/aga/src/aw_effects.c AW_EffectsRecast, aw_mwhost.c summons_tick)
        lines = self.run_gothren()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        said = {s: d for s, r, ok, d in v.report if s in ('saintone', 'sainttwo')}
        self.assertRegex(said['saintone'], r'on the player after the use \(dbg cast spell list\): Summon Golden Saint '
                                           r'\(effect 113\) magnitude 1, 5\d s left; Summon: golden saint_summon \(effect '
                                           r'113, reference \d+\) by you\.; golden saint_summon 131 from the player '
                                           r'\(getdistance, at most 512\)')
        self.assertRegex(said['sainttwo'], r'Summon Golden Saint \(effect 113\) magnitude 1, 5\d s left, renewed from '
                                           r'\d+ s left; golden saint_summon 131 from the player')
        self.assertEqual(len([x for x in lines if x.startswith('Summon: golden saint_summon (effect 113, ')]), 1)

    def test_a_saint_scroll_that_lands_nothing_fails_saintone(self):
        lines = self.run_gothren(inert={'saintone'})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage saintone, outside the ladder): after the use, no Summon '
                                        'Golden Saint (effect 113) of the item on the player at magnitude 1 with 1 to 60 '
                                        's left: read none of it'), '\n'.join(v.lines()))
        self.assertEqual(len([x for x in lines if x.startswith('Used Scroll of Summon Golden Saint (cast once): ')]), 2)

    def test_a_saint_who_never_arrives_fails_saintone(self):
        # the effect read on the player, the saint's arrival line not in the log: the creature is unread, never a pass
        lines = [x for x in self.run_gothren() if not x.startswith('Summon: golden saint_summon ')]
        v, line = judge(lines)
        self.assertEqual(line, 'QUEST RESULT FAIL (stage saintone, outside the ladder): after the use, no arrival of '
                               'golden saint_summon ("Summon: golden saint_summon (effect 113, reference R) by you.")',
                         '\n'.join(v.lines()))

    def test_a_saint_not_beside_the_player_fails_the_saint_stages(self):
        # the console finds no saint: saintone fails on its read
        lines = self.run_gothren(summon_at=None)
        v, line = judge(lines)
        self.assertEqual(line, 'QUEST RESULT FAIL (stage saintone, outside the ladder): after the arrival, no read of '
                               'golden saint_summon beside the player ("golden saint_summon"->getdistance player: '
                               '"getdistance -> D")', '\n'.join(v.lines()))
        # farther than our 512: never a pass
        lines = self.run_gothren(summon_at=900.0)
        v, line = judge(lines)
        self.assertEqual(line, 'QUEST RESULT FAIL (stage saintone, outside the ladder): golden saint_summon read 900 '
                               'from the player after the arrival (getdistance), farther than 512 (ours, not the '
                               'original\'s: placed 120 in front, then it follows)', '\n'.join(v.lines()))

    def test_a_second_scroll_that_renews_nothing_fails_sainttwo(self):
        # the second use line, the first scroll's effect still running with its own seconds: no renewal read
        lines = self.run_gothren(stale={'sainttwo'})
        v, line = judge(lines)
        self.assertRegex(line, r'^QUEST RESULT FAIL \(stage sainttwo, outside the ladder\): after the use, no Summon '
                               r'Golden Saint \(effect 113\) of the item on the player at magnitude 1 with 1 to 60 s '
                               r'left, more than the \d+ s left before the use: read effect 113 arg -1 magnitude 1 \d+ s '
                               r'left \(an item\'s\)$')

    def test_woad_without_its_shield_fails_the_woad_stage(self):
        lines = self.run_gothren(setup={'no_shield': True})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage woad, '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('Event: Attack (attacker: ')])

    def test_a_page_without_the_chest_levitation_fails_braraynibuy(self):
        # her chest's potion not on her page (the owned wares, BARTER-STOCK-OWNED-CONTAINERS-MISSING-75): the buy's done
        # line never comes, and the run stops in the Tower Entry, never on the climb without the potion
        with mock.patch.dict(WARES, {'brarayni sarys': {}}):
            lines = self.run_gothren()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage braraynibuy, '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: door in_t_door_small_load, reference %d'
                                                           % ARUHN_LOW_OUT)])

    def test_a_purse_under_the_rungs_costs_stops_at_the_start(self):
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=gold_floor(GOTHREN, 'start') - 1))
        lines = self.run_gothren(saved=saved)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 0 the start state (stage start): '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith(('goto: start: ', 'travel: ride'))])
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=gold_floor(GOTHREN, 'start')))
        v, line = judge(self.run_gothren(saved=saved))
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))

    def test_a_merchant_without_gold_fails_the_daggers_sale_by_name(self):
        # Barusi Venim with no gold: Max Sale has nothing to set the offer to, the page refuses the sale (sBarterDialog2)
        # and the run stops in the Living Quarters, never on the way back with the dagger
        with mock.patch.dict(MERCHANT_GOLD, {'barusi venim': 0}):
            lines = self.run_gothren()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage daggersale, '), '\n'.join(v.lines()))
        self.assertTrue([x for x in lines if x.startswith('barter: sell: REFUSED: merchant cannot pay: daedric dagger ')])
        self.assertFalse([x for x in lines if x.startswith('interact: start: door in_t_door_small, reference %d'
                                                           % QUARTERS_BACK)])

    def test_the_daggers_sale_takes_the_merchants_whole_purse_into_the_players(self):
        # the trade is the release criterion: the pass reads the page's line (his 1200 -> 0, paid 1200) and the player's
        # purse by getitemcount before and after the sale (+1200)
        lines = self.run_gothren()
        at = next(i for i, x in enumerate(lines) if x.startswith('barter: sell: done: 1 daedric dagger '))
        self.assertIn('for 1200 gold (offered 1200, the window asked ', lines[at])
        self.assertTrue(lines[at].endswith("the merchant's gold 1200 -> 0; the Barter page closed"), lines[at])
        gold = [(i, int(x.split()[-1])) for i, x in enumerate(lines) if x.startswith('getitemcount gold_001 -> ')]
        self.assertEqual([g for i, g in gold if i > at][0] - [g for i, g in gold if i < at][-1], 1200)
        # a merchant who traded before (his purse under the master's 1200): Max Sale takes what he has, which is not
        # the sale the rung counts on, and the run stops in the Living Quarters by name
        with mock.patch.dict(MERCHANT_GOLD, {'barusi venim': 900}):
            lines = self.run_gothren()
        v, line = judge(lines)
        self.assertTrue(line.startswith("QUEST RESULT FAIL (stage daggersale, outside the ladder): the sale did not "
                                        "take the merchant's whole purse of 1200 gold (the master's figure): his gold "
                                        "900 -> 0, paid 900"), '\n'.join(v.lines()))
        # the page's line says 1200 paid, but the player's purse read after it rose by 1000 only
        v, line = judge(self.run_gothren(setup={'skim': 200}))
        self.assertTrue(line.startswith("QUEST RESULT FAIL (stage daggersale, outside the ladder): the player's purse "
                                        "rose by 1000 gold (getitemcount "), '\n'.join(v.lines()))
        self.assertTrue(line.split('(getitemcount ')[1].startswith('%d -> %d), not by the merchant\'s 1200 the sale '
                                                                   'paid' % (saved_gold(GOTHREN) - 90,
                                                                             saved_gold(GOTHREN) - 90 + 1000)), line)

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_gothren()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/gothren_dead.aws',
            'dbg loadgame: loading file saves/files/gothren_dead.aws', 'Game restored: Hors.'])


NELOTH_STEPS = 800   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 64's places (Morrowind.esm; the maps the dev9 build's world manifest and room table give): in Sadrith Mora the
# alchemist Arangaer outside (cell 17,4) and his chest, on Tel Naga's top (cell 18,4) the street lamp and the Upper
# Tower's door (to 259.1 -90.5 980.9 in the tower, facing N), in the Upper Tower Master Neloth and its door out (to
# 149208.9 36075.8 3468.2, facing W), and the menhir on the root bridge below; the open world's locals the global less
# the map's origin (vf2332 35840 9216, vf2384 37888 9216), over 4, the room's the master over 4 (no recentre)
NAGA_UPPER = 'ri3c078b99a5'
ARANGAER_REF, ARANGAER_CHEST, NAGA_LAMP, NAGA_DOOR = 437378, 437401, 48797, 15979
NELOTH_REF, NAGA_OUT, ROOT_MENHIR = 273867, 262414, 9313
ROOMS[NAGA_UPPER] = 'Sadrith Mora, Tel Naga Upper Tower'
PLACES[ARANGAER_REF] = ('person', 'arangaer', 'vf2332', '17,4', AZURA, '860 615 158', '146800 39323 632')
PLACES[NAGA_LAMP] = ('thing', 'light_de_streetlight_01', 'vf2384', '18,4', AZURA, '-689 -134 863', '148795 36328 3451')
PLACES[NAGA_DOOR] = ('door', 'ex_t_door_01', 'vf2384', '18,4', AZURA, '-551 -197 876', '149348 36077 3503')
PLACES[NELOTH_REF] = ('person', 'neloth', NAGA_UPPER, None, None, '64 333 265', None)
PLACES[NAGA_OUT] = ('door', 'ex_t_door_01', NAGA_UPPER, None, None, '64 -60 250', None)
PLACES[ROOT_MENHIR] = ('thing', 'ex_t_menhir_01', 'vf2384', '18,4', AZURA, '-860 -121 344', '148113 36380 1375')
BEHIND[NAGA_DOOR] = (NAGA_UPPER, 'map %s, Interior, cell "Sadrith Mora, Tel Naga Upper Tower", local 65 -23 245, facing N'
                     % NAGA_UPPER)
BEHIND[NAGA_OUT] = ('vf2384', 'map vf2384, Exterior, cell 18,4 (%s), local -586 -197 867, global 149209 36076 3468, '
                              'facing W' % AZURA)
# the open world's maps the road's points lie in (by the original's cell of 8192 units): the shared model's table
# (tests/quest_ladder_data.py CELL_MAPS), the town's two cells among its rows
CELL_MAPS = tql.CELL_MAPS
# Master Neloth's Telvanni Hortator at disposition 70 (his vote, the model's INFO number; the master's text) and goodbye
NELOTH_50 = ('When I finally got Master Neloth to listen to me, he casually gave his vote for me as Hortator. It was clear '
             'that he didn\'t care one way or the other.')
NELOTH_TALKS = (('Telvanni Hortator', 6401, a2_4('B7_NelothHort', 50, NELOTH_50)), (None, -1, []))
# his Persuasion window's tries, in order (success, the disposition it adds): from his 17 (neloth_start), four successes
# of five Bribe 100 reach 70 (the persuasion formula's runs for him: a success 82 % of the time, about 11 a try)
NELOTH_BRIBES = ((True, 14), (True, 13), (False, -2), (True, 15), (True, 13))
NELOTH_RIDES = (('boatvos', 'Vos'), ('boatsadrith', 'Sadrith Mora'))
# the ascent's and the descent's road points (tools/walk_route.py on the dev9 build's standing hull)
NELOTH_UP = ((146704, 39184, 620), (146704, 39056, 620), (146800, 38992, 619), (147056, 38224, 736),
             (147056, 37584, 1063), (147856, 35760, 1239))
OFF_BRIDGE = (148265, 36364, 1112)


def neloth_start():
    """Master Neloth's disposition toward the preset character as rung 64 starts (trade_terms: his record's 30, the
    Personality term and House Telvanni's reaction toward the player's factions then), the weapon put away: where his
    Persuasion window starts."""
    return trade_terms('neloth', ranks_at(NELOTH))[1]


class NelothVoteRun(GothrenDeadRun):
    """GothrenDeadRun from Tel Aruhn's dock with Gothren dead and the War Axe of Airan-Ammu in hand: Daynas Darys's and
    Sedyni Veran's boats, Arangaer's Barter page (his chest's potion), the road's points over the town's map border (the
    map in play the point's cell's, CELL_MAPS), the three Standard potions and the flights (StriderRun's, the Levitate's
    seconds AryonVoteRun's), Master Neloth's Persuasion window from his own disposition (neloth_start; NELOTH_BRIBES) and
    his answer (NELOTH_TALKS), and the straight walk off the root bridge (dbg goto point ... walk: the forward key toward
    the point, no grid)."""

    def __init__(self, **kw):
        kw.setdefault('talks', NELOTH_TALKS)
        kw.setdefault('bribes', NELOTH_BRIBES)
        super().__init__(**kw)
        self.dead_63 = {'gothren', 'dremora_gothren_guard1', 'dremora_gothren_guard2'}
        self.game['right'] = 'war_axe_airan_ammu'

    def persuade_start(self):
        return neloth_start()

    def command(self, text, n):
        g = self.game
        m = re.match(r'^dbg goto point (-?\d+) (-?\d+) (-?\d+) (walk|run)( path)?$', text)
        if m and outdoors(g['map']) and not m.group(5):
            # with a path, the shared model's road point (tests/quest_ladder_data.py MadeRun: CELL_MAPS, the map
            # borders walked over); without one, engine/aga/src/aw_interact.c spot_frame: straight toward the point on
            # the level
            x, y, z = (int(v) for v in m.group(1, 2, 3))
            g['map'] = CELL_MAPS.get((x // 8192, y // 8192), g['map'])
            return ['goto: start: point %d %d %d, Exterior, global units; by walk, straight' % (x, y, z),
                    'goto: done: reached: point %d %d %d (walked 104 units in 2 s; 14 from it on the level, within a '
                    'route point\'s reach 28); at map %s, Exterior, cell %d,%d (%s), global %d %d %d, facing N; full '
                    'gameplay; route straight' % (x, y, z, g['map'], x // 8192, y // 8192, AZURA, x, y, z)]
        return super().command(text, n)


class NelothVoteTests(unittest.TestCase):
    """Rung 64 as a waypoint entry (quests/main/from_gothren_dead_to_neloth_vote): from the named save gothren_dead on
    Tel Aruhn's dock, Daynas Darys's boat to Vos and Sedyni Veran's to Sadrith Mora, the run up the town to Arangaer and a
    Standard Rising Force Potion from his chest, the road's points to the ground below Tel Naga, a potion and the flight
    up to the street lamp on its top and on to the Upper Tower's door, a second potion and the flight over the hall to
    Master Neloth, his Persuasion window to 70 and his vote (B7_NelothHort 50), the flight back to the door, a third
    potion and the flight down to the menhir on the root bridge, the wait for the Levitate's end, the walk off the bridge
    and the road's points down to Gals Arethi on the dock, kept over neloth_vote."""

    # what rung 63's save holds as far as this rung reads it: Gothren dead and his delay (30), the dagger sold, both
    # Golden Saint scrolls and one Lockjaw read; the gold the ledger's, through the chain
    SAVED = {'map': 'vf2251',
             'journal': dict(GothrenDeadTests.SAVED['journal'], B7_GothrenHort=30),
             'items': dict(GothrenDeadTests.SAVED['items'], gold_001=saved_gold(NELOTH), sc_summongoldensaint=0,
                           sc_nerusislockjaw=2, **{'daedric dagger': 0})}

    def run_neloth(self, setup=None, **kw):
        tql.ladder_chain(NELOTH)   # the chain to rung 64, refused by name while an entry on it is missing
        run = NelothVoteRun(quest=NELOTH, total=NELOTH_STEPS, saved=kw.pop('saved', self.SAVED), **kw)
        for k, v in (setup or {}).items():
            setattr(run, k, v)
        return run.log()

    def pass_line(self):
        rides = ['%s (Travel to %s, %d gold)' % (sid, row, stage_fare(NELOTH, sid)) for sid, row in NELOTH_RIDES]
        bought = ['arangaerbuy (%d %s from Arangaer for %d gold)' % (n, item, sum(each))
                  for item, n, each in stage_trades(NELOTH, 'arangaerbuy')]
        return held_by([], 'the road 9 legs, 9 without a teleport; services used: %s; persuasions played: neloth '
                           '(persuade:bribe100: disposition %d to 70 in 5 tries, 400 gold); purchases played: %s' % (
                               ', '.join(rides), neloth_start(), ', '.join(bought)))

    def steps(self):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (NELOTH + '.awdbg'))]

    def test_the_waypoint_starts_from_the_named_file_rung_63_leaves(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(NELOTH)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'gothren_dead', 'from': GOTHREN, 'file': True})
        self.assertEqual(lib.get(GOTHREN)['header']['saves'], ['gothren_dead'])
        self.assertEqual(e['header']['saves'], ['neloth_vote'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (NELOTH + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[NELOTH]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), NELOTH_STEPS)
        texts = [t for _, t in steps]
        # both boats by their Travel rows, Arangaer's page closed by its goodbye, Neloth's Persuasion window, his topic,
        # goodbye; no item given, journal set, lock opened, kill, cast, teleport or debug Levitate
        asked = tql.answers_asked(texts)
        self.assertEqual(asked, ['service:travel', 'service:travel', 'goodbye', 'persuade:bribe100 until 70 max 25',
                                 'topic:telvanni_hortator', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(tql.FIGHT_READS + ('assert journal ',)) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg magic'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'dbg rest', 'set gamehour', 'addtopic',
                                                            'dbg topic', 'dbg unlock', 'dbg doorlocks', 'dbg god',
                                                            'dbg vanish', 'aw_placed aim', 'dbg aim', 'positioncell',
                                                            'dbg fly', 'dbg travel walk', 'dbg consume',
                                                            'dbg levitate on', 'dbg bounty', 'dbg crime'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()
                          or '->moddisposition' in t.lower() or '->setdisposition' in t.lower()])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # three Standard potions drunk by the inventory's Use (seg_levitate_to): up to Tel Naga's top, inside to Neloth,
        # down to the root bridge (D3: a potion for the way down; the four carried and Arangaer's leave two)
        self.assertEqual([t for t in texts if t.startswith('dbg inventory use ')], ['dbg inventory use p_levitation_s'] * 3)
        # on foot and by the run key but for the paid boats and the five flights; the purse read at the start, at each
        # boat, page and window before and after, and before the save
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount gold_001', 'dbg barter ', 'dbg goto point '))
               and not (x.startswith('dbg goto point ') and x.endswith(' path'))]
        purse = 'player->getitemcount gold_001'

        def door(ref, to):
            return ['dbg interact ref %d walk path' % ref, 'waitfor map %s timeout 300' % to]

        def ride(ref, row, to):
            return [purse, 'dbg interact ref %d walk path' % ref, 'dbg travel ride %s' % row, 'waitfor map %s timeout 300'
                    % to, purse]
        want = ([purse] + ride(DAYNAS_REF, 'vos', 'vf2052') + ride(SEDYNI_REF, 'sadrith mora', 'vf2332') +
                ['dbg goto ref %d run path' % ARANGAER_REF, purse, 'dbg interact ref %d walk path' % ARANGAER_REF,
                 'dbg barter status', 'dbg barter buy p_levitation_s 1', purse] +
                ['dbg goto ref %d fly' % r for r in (NAGA_LAMP, NAGA_DOOR)] + door(NAGA_DOOR, NAGA_UPPER) +
                ['dbg goto ref %d fly' % NELOTH_REF, purse, 'dbg interact ref %d walk path' % NELOTH_REF, purse,
                 'dbg goto ref %d fly' % NAGA_OUT] + door(NAGA_OUT, 'vf2384') +
                ['dbg goto ref %d fly' % ROOT_MENHIR, 'dbg goto point %d %d %d walk' % OFF_BRIDGE,
                 'dbg goto ref %d run path' % GALS_REF, purse])
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x],
                         [x for i, x in enumerate(want) if not i or want[i - 1] != x])
        # the road's points: the six up and the 34 down, each by the run key along the grid (seg_road_point)
        points = [t for t in texts if re.match(r'^dbg goto point .* run path$', t)]
        self.assertEqual(points[:6], ['dbg goto point %d %d %d run path' % p for p in NELOTH_UP])
        self.assertEqual(len(points), 40)
        # the weapon put away before each shipmaster's window, Arangaer's page and Neloth's window (fDispWeaponDrawn)
        for ref in (DAYNAS_REF, ARANGAER_REF, NELOTH_REF):
            at = texts.index('dbg interact ref %d walk path' % ref)
            self.assertIn('dbg ready none', texts[at - 4:at], ref)
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (DAYNAS_REF, SEDYNI_REF, ARANGAER_REF, NAGA_LAMP, NAGA_DOOR, ROOT_MENHIR, GALS_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (NELOTH_REF, NAGA_OUT):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual(ql.room_map(ROOMS[NAGA_UPPER]), NAGA_UPPER)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[NELOTH]['stages'] if s['kind'] == 'road'], [1] * 3)
        calls = [t for _, t in script_lines(ROOT / 'tests' / 'macros' / (NELOTH + '.awdbg'))]
        for seg, log in (('seg_boat_daynas_to_vos_alone', 'boatvos'), ('seg_boat_sedyni_to_sadrith_mora', 'boatsadrith')):
            self.assertIn('call quests/main/%s r64-%s' % (seg, log), calls)
            self.assertIn('dbg logtofile r64-%s' % log, texts)

    def test_the_way_down_waits_for_the_levitate_to_end_and_reads_the_health(self):
        # D3: the third potion for the way down; the walk off the root bridge only once the Levitate reads 0, the
        # health read before and after the fall onto the deck (317, under the fall rule's 400) and the drop off it (235)
        texts = self.steps()
        menhir = texts.index('dbg goto ref %d fly' % ROOT_MENHIR)
        off = texts.index('dbg goto point %d %d %d walk' % OFF_BRIDGE)
        between = texts[menhir:off]
        self.assertIn('until line "sEffectLevitate -> 0" tries 30', between)
        self.assertEqual(between.count('player->gethealth'), 2)
        self.assertEqual(texts[off + 3:off + 5], ['player->gethealth', 'dbg screenshot dropped'])
        self.assertEqual(texts[off - 1], 'player->gethealth')
        # the flight back to the door rides on the second potion: no third one drunk inside the Upper Tower
        drunk = [i for i, t in enumerate(texts) if t == 'dbg inventory use p_levitation_s']
        self.assertLess(drunk[1], texts.index('dbg interact ref %d walk path' % NELOTH_REF))
        self.assertGreater(drunk[2], texts.index('waitfor map vf2384 timeout 300'))

    def test_the_start_reads_what_rung_63_keeps(self):
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_gothren_dead.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_gothren_dead.awdbg')]
        for line in ('assert map vf2251', 'assert journal B7_GothrenHort = 30', 'assert journal B7_NelothHort = 5',
                     'assert journal B7_TheranaHort = 5', 'assert journal B7_AryonHort = 55',
                     'assert journal B7_DrathaHort = 60', 'assert journal B7_TelvanniBook = 1', 'assert dead "gothren"',
                     'assert item war_axe_airan_ammu = 1', 'assert item p_levitation_s = 4',
                     'assert item sc_nerusislockjaw = 2', 'assert bounty = 0'):
            self.assertIn(line, kept)
            self.assertIn(line, start)
        self.assertIn('call mechanics/saves/console_named_save gothren_dead', kept)
        # what the rung ends with: Neloth's vote, Therana's Mouth still to win, two potions left for rung 65
        end = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_neloth_vote.awdbg')]
        for line in ('assert map vf2332', 'assert journal B7_NelothHort = 50', 'assert journal B7_TheranaHort = 5',
                     'assert journal B7_GothrenHort = 30', 'assert dead "gothren"', 'assert item p_levitation_s = 2',
                     'assert bounty = 0', 'call mechanics/saves/console_named_save neloth_vote'):
            self.assertIn(line, end)

    def test_the_gold_is_checked_at_the_start_only_and_the_bribes_are_counted(self):
        # the rung has no income: one gold check at the start, the floor everything it pays takes (GOLD_FLOORS,
        # gold_floor): the two boats, Arangaer's potion and Neloth's bribes; the console's purse read after the
        # ledger's echo at the start and at the end, and before and after each ride, page and window
        texts = self.steps()
        self.assertIn(NELOTH, tql.GOLD_FLOORS)
        checks = [t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)]
        # and one at the keep: the floor the next rung's start asks, read over the save (the hand-over, keep_gold)
        self.assertEqual(checks, ['waitfor item gold_001 >= %d timeout 10' % gold_floor(NELOTH, 'start'),
                                  'assert item gold_001 >= %d' % keep_gold(NELOTH)])
        self.assertEqual(texts[texts.index(checks[0]) - 1], 'player->getitemcount gold_001')
        for seg in ('seg_from_gothren_dead', 'seg_kept_neloth_vote'):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            said = [t for t in lines if t.startswith('echo the gold ledger carries ')]
            self.assertEqual(len(said), 1, seg)
            self.assertEqual(lines[lines.index(said[0]) + 1], 'player->getitemcount gold_001')
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_gothren_dead.awdbg')]
        self.assertTrue([t for t in start if t.startswith('echo the gold ledger carries ')][0].endswith(
            ' take %d' % gold_floor(NELOTH, 'start')))
        self.assertEqual(sum(1 for t in texts if t == 'player->getitemcount gold_001'), 10)
        rows = dict(ledger(NELOTH))[NELOTH]
        changes = [(st, c) for st, c, _, _ in rows if c]
        self.assertEqual([st for st, _ in changes], ['boatvos', 'boatsadrith', 'arangaerbuy', 'neloth'])
        self.assertEqual(gold_floor(NELOTH, 'start'), -sum(c for _, c in changes))
        # the ledger counts the model's four successes of Bribe 100 at Neloth's stage, from his own start to 70
        self.assertEqual(BRIBES_PAID[(NELOTH, 'neloth')], 4)
        self.assertEqual(changes[3], ('neloth', -400))
        disp, tries, won = neloth_start(), 0, 0
        for ok, rise in NELOTH_BRIBES:
            if disp >= 70:
                break
            tries, won, disp = tries + 1, won + ok, disp + rise
        self.assertEqual((disp >= 70, tries, won), (True, len(NELOTH_BRIBES), 4))
        self.assertEqual(neloth_start(), 17)

    def test_the_rung_passes_with_neloths_vote(self):
        lines = self.run_neloth()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        ups = [x for x in lines if x.startswith('Event: Journal updated (id: B7_NelothHort,')]
        self.assertEqual(ups, ['Event: Journal updated (id: B7_NelothHort, index 50)'])
        bought = [' '.join(x.split()[3:5]) for x in lines if x.startswith('barter: buy: done: ')]
        self.assertEqual(bought, ['1 p_levitation_s'])
        flown = [x.split(';')[0] for x in lines if x.startswith('goto: done: reached: ') and 'route fly' in x]
        self.assertEqual(len(flown), 5)
        # the purse read at the start, before and after each ride, page and window, and at the end: the ledger's rows
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse = self.SAVED['items']['gold_001']
        want, now = [purse], purse
        for st, c, _, after in dict(ledger(NELOTH))[NELOTH]:
            if c:
                want, now = want + [now, after], after
        self.assertEqual(gold, want + [now])

    def test_bribes_that_never_reach_70_fail_neloths_stage(self):
        lines = self.run_neloth(bribes=((False, 0),) * 25)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 4 topic offered (stage neloth): '), '\n'.join(v.lines()))
        self.assertIn('the goal 70 not reached: the try limit (max 25), disposition %d to %d in 25 tries'
                      % (neloth_start(), neloth_start()), line)
        self.assertFalse([x for x in lines if x.startswith('Event: Journal updated (id: B7_NelothHort')])

    def test_a_page_without_the_chest_levitation_fails_arangaerbuy(self):
        # his chest's potion not on his page (the owned wares, BARTER-STOCK-OWNED-CONTAINERS-MISSING-75): the buy's done
        # line never comes, and the run stops in Sadrith Mora, never on the flights with a potion short
        with mock.patch.dict(WARES, {'arangaer': {}}):
            lines = self.run_neloth()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage arangaerbuy, '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('goto: start: point %d %d %d' % NELOTH_UP[0])])

    def test_a_flight_with_no_route_fails_the_ascent(self):
        lines = self.run_neloth(change={('dbg goto ref %d fly' % NAGA_LAMP, 1): {'out': [
            'goto: start: thing light_de_streetlight_01, reference %d, base; by fly' % NAGA_LAMP,
            'goto: done: failed: no route: no open line up from here within the flight\'s tilt']}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 2 approach possible (stage ascent): leg 2 of 4: '),
                        '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person neloth')])

    def test_a_levitate_run_out_in_the_talk_stops_the_flight_back(self):
        # the second potion's Levitate gone after Neloth's goodbye (its timer not held while his window is open): the
        # flight back is refused by name, never a fall into the hall's shaft
        lines = self.run_neloth(change={('dbg goto ref %d fly' % NAGA_OUT, 1): {'out': [
            'goto: start: door ex_t_door_01, reference %d, base; by fly' % NAGA_OUT,
            'goto: done: refused: the player is not levitating: no Levitate effect on him']}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 2 approach possible (stage down): leg 1 of 4: '),
                        '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: door ex_t_door_01, reference %d' % NAGA_OUT)])

    def test_a_purse_under_the_rungs_costs_stops_at_the_start(self):
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=gold_floor(NELOTH, 'start') - 1))
        lines = self.run_neloth(saved=saved)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 0 the start state (stage start): '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith(('goto: start: ', 'travel: ride'))])
        # the floor exactly pays the rung's costs and leaves less than the next rung's start asks: the keep stops the run
        # over the save it would start from (the hand-over, keep_gold); the floor and that much more passes
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=gold_floor(NELOTH, 'start')))
        v, line = judge(self.run_neloth(saved=saved))
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step ') and
                        '(stage nelothkept): step failed: assert item gold_001 >= %d ' % keep_gold(NELOTH) in line,
                        '\n'.join(v.lines()))
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=gold_floor(NELOTH, 'start') + keep_gold(NELOTH)))
        v, line = judge(self.run_neloth(saved=saved))
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_neloth()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/neloth_vote.aws',
            'dbg loadgame: loading file saves/files/neloth_vote.aws', 'Game restored: Hors.'])


THERANA_STEPS = 1719   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 65's places (Morrowind.esm; the maps the dev9 build's world manifest and room table give): in Tel Branora the
# Upper Tower's door on the tower's top (cell 15,-13; to 4016.0 4504.0 14358.6 in the Upper Tower, facing S), in the
# Upper Tower its door down to Therana's Chamber (to -174.9 1203.5 -1136.0, facing S) and its door out (to 126851.7
# -101680.2 2366.5, facing N), in Therana's Chamber the alchemist Gils Drelas and his chest, the upper hall's crossing
# (the hall piece in_t_s_hall_4way), Mistress Therana and the chamber's door up (to 4011.7 3947.1 14620.3, facing N);
# the open world's locals the global less the map's origin (vf2154 29696 -25600, vf2218 31744 -25600), over 4, the
# rooms' the master over 4 (no recentre)
BRANORA_UPPER, THERANA_ROOM = 'ri64b7834888', 'rie9116b8e34'
BRANORA_DOOR, BRANORA_DOWN, BRANORA_OUT, CHAMBER_UP = 162747, 357792, 357790, 357918
GILS_REF, GILS_CHEST, HALL_CROSSING, THERANA_REF = 357798, 357905, 357886, 357797
ROOMS[BRANORA_UPPER] = 'Tel Branora, Upper Tower'
ROOMS[THERANA_ROOM] = "Tel Branora, Upper Tower: Therana's Chamber"
PLACES[BRANORA_DOOR] = ('door', 'ex_t_door_01', 'vf2218', '15,-13', AZURA, '-24 140 601', '126882 -101841 2403')
PLACES[BRANORA_DOWN] = ('door', 'in_t_door_small', BRANORA_UPPER, None, None, '1024 944 3631', None)
PLACES[BRANORA_OUT] = ('door', 'in_t_door_small', BRANORA_UPPER, None, None, '1024 1160 3566', None)
PLACES[CHAMBER_UP] = ('door', 'in_t_door_small', THERANA_ROOM, None, None, '-28 340 -308', None)
PLACES[GILS_REF] = ('person', 'gils drelas', THERANA_ROOM, None, None, '-39 156 -178', None)
PLACES[GILS_CHEST] = ('thing', 'chest_01_v_potion_al_03', THERANA_ROOM, None, None, '-73 186 -176', None)
PLACES[HALL_CROSSING] = ('thing', 'in_t_s_hall_4way', THERANA_ROOM, None, None, '-45 383 -180', None)
PLACES[THERANA_REF] = ('person', 'therana', THERANA_ROOM, None, None, '47 386 -173', None)
BEHIND[BRANORA_DOOR] = (BRANORA_UPPER, 'map %s, Interior, cell "Tel Branora, Upper Tower", local 1004 1126 3590, '
                                       'facing S' % BRANORA_UPPER)
BEHIND[BRANORA_DOWN] = (THERANA_ROOM, 'map %s, Interior, cell "Tel Branora, Upper Tower: Therana\'s Chamber", local '
                                      '-44 301 -284, facing S' % THERANA_ROOM)
BEHIND[CHAMBER_UP] = (BRANORA_UPPER, 'map %s, Interior, cell "Tel Branora, Upper Tower", local 1003 987 3655, facing N'
                      % BRANORA_UPPER)
BEHIND[BRANORA_OUT] = ('vf2218', 'map vf2218, Exterior, cell 15,-13 (%s), local -31 180 592, global 126852 -101680 '
                                 '2367, facing N' % AZURA)
# the open world's maps the road's points lie in: Tel Branora's dock (cell 14,-13) and its tower (15,-13), rows of the
# shared CELL_MAPS
# the shaft's foot in the lower corridor (the climb's start and the drop's end) and the upper hall's south end over the
# shaft, the room's locals (the master's over 4: the shaft's axis -178.9 1018.8, the elbow's floor there about -1188)
SHAFT_FOOT, HALL_END = (-45, 255, -297), (-45, 296, -180)
# Mistress Therana's Telvanni Hortator (the choices listed, no journal), choice 2 at disposition 80 (her vote), goodbye;
# asked again: the naming (the model's INFO numbers; the master's text of the journal indexes)
THERANA_50 = ('When I managed to catch Mistress Therana\'s attention, it was easy to get her to agree to vote for me. I\'m '
              'not sure she knew what she was voting for, or why. But when I asked, "Will you vote for me as Hortator," '
              'she said, quite clearly, "You want to be a Hortator? Certainly. Go right ahead."')
TELVANNI_50 = ('I have been named Hortator of House Telvanni by the surviving councilors of that house. When I have been '
               'declared Hortator of all three Houses, Redoran, Hlaalu, and Telvanni, I will have fulfilled the Fourth '
               'Trial of the Seven Visions of Seven Trials of the Incarnate.')
THERANA_TALKS = (('Telvanni Hortator', 6501, []), ('Telvanni Hortator', 6502, a2_4('B7_TheranaHort', 50, THERANA_50)),
                 (None, -1, []),
                 ('Telvanni Hortator', 6503, a2_4('B7_TelvanniHort', 50, TELVANNI_50)), (None, -1, []))
# her Persuasion window's tries, in order (success, the disposition it adds): from her 37 (therana_start), four
# successes of five Bribe 100 reach 80 (the persuasion formula's runs for her: a success 81 % of the time, about 12 a
# success, a failure 1 to 6 down)
THERANA_BRIBES = ((True, 12), (True, 11), (False, -3), (True, 12), (True, 11))
THERANA_RIDES = (('boatbranora', 'Tel Branora'),)
# the road's first and last points each way (tools/walk_route.py on the dev9 build's standing hull: 59 up, 59 down)
BRANORA_UP_ENDS = ((119216, -102224, 80), (126864, -101648, 2264))
BRANORA_DOWN_ENDS = ((126864, -101520, 2251), (119248, -102288, 152))


def therana_start():
    """Mistress Therana's disposition toward the preset character as rung 65 starts (trade_terms: her record's 50, the
    Personality term and House Telvanni's reaction toward the player's factions then), the weapon put away: where her
    Persuasion window starts."""
    return trade_terms('therana', ranks_at(THERANA))[1]


class TheranaVoteRun(NelothVoteRun):
    """NelothVoteRun from Sadrith Mora's dock with Neloth's vote: Gals Arethi's boat, the road's points over Tel
    Branora's map border (CELL_MAPS), the Upper Tower's doors, the walks in Therana's Chamber (dbg goto point ... walk,
    straight or over the grid, in the room's own units), one Standard potion and the three flights (up the shaft to Gils
    Drelas, to the hall's crossing, to Therana), Gils's Barter page (his chest's potion), Mistress Therana's Persuasion
    window from her own disposition (therana_start; THERANA_BRIBES), her answers (THERANA_TALKS) and the drop down the
    shaft."""

    def __init__(self, **kw):
        kw.setdefault('talks', THERANA_TALKS)
        kw.setdefault('bribes', THERANA_BRIBES)
        super().__init__(**kw)

    def persuade_start(self):
        return therana_start()

    def command(self, text, n):
        g = self.game
        m = re.match(r'^dbg goto point (-?\d+) (-?\d+) (-?\d+) walk( path)?$', text)
        if m and g['map'] == THERANA_ROOM:   # aw_interact.c spot_frame: in a room its local, judged on the level
            x, y, z = (int(v) for v in m.group(1, 2, 3))
            grid = bool(m.group(4))
            return ['goto: start: point %d %d %d, Interior, local units; by walk%s' % (
                        x, y, z, ' over the path grid' if grid else ', straight'),
                    'goto: done: reached: point %d %d %d (walked 60 units in 2 s; 10 from it on the level, within a '
                    'route point\'s reach 28); at map %s, Interior, cell "%s", local %d %d %d, facing N; full '
                    'gameplay; route %s' % (x, y, z, g['map'], ROOMS[g['map']], x, y, z,
                                            'grid, 6 of 6 points walked, 0 seams, 0 side steps, 0 times round' if grid
                                            else 'straight')]
        return super().command(text, n)


class TheranaVoteTests(unittest.TestCase):
    """Rung 65 as a waypoint entry (quests/main/from_neloth_vote_to_telvanni_named): from the named save neloth_vote on
    Sadrith Mora's dock, Gals Arethi's boat to Tel Branora, the road's points up round the tower to the Upper Tower's
    door, its door down into Therana's Chamber, a Standard Rising Force Potion at the south shaft's foot and the climb up
    it to Gils Drelas and a potion from his chest, the flights along the upper hall to its crossing and on to Mistress
    Therana, her Persuasion window to 80 and her vote (B7_TheranaHort 50), asked again and named Hortator (B7_TelvanniHort
    50), the wait for the Levitate's end, the walk to the hall's south end and the drop down the shaft, the chamber's and
    the Upper Tower's doors and the road's points down to Nireli Farys on the dock, kept over telvanni_named."""

    # what rung 64's save holds as far as this rung reads it: Neloth's vote, two Standard potions left, Arangaer's bought
    # and three drunk; the gold the ledger's, through the chain
    SAVED = {'map': 'vf2332',
             'journal': dict(NelothVoteTests.SAVED['journal'], B7_NelothHort=50),
             'items': dict(NelothVoteTests.SAVED['items'], gold_001=saved_gold(THERANA), p_levitation_s=2)}

    def run_therana(self, setup=None, **kw):
        tql.ladder_chain(THERANA)   # the chain to rung 65, refused by name while an entry on it is missing
        run = TheranaVoteRun(quest=THERANA, total=THERANA_STEPS, saved=kw.pop('saved', self.SAVED), **kw)
        for k, v in (setup or {}).items():
            setattr(run, k, v)
        return run.log()

    def pass_line(self):
        rides = ['%s (Travel to %s, %d gold)' % (sid, row, stage_fare(THERANA, sid)) for sid, row in THERANA_RIDES]
        bought = ['gilsbuy (%d %s from Gils Drelas for %d gold)' % (n, item, sum(each))
                  for item, n, each in stage_trades(THERANA, 'gilsbuy')]
        return held_by([], 'the road 11 legs, 11 without a teleport; services used: %s; persuasions played: therana '
                           '(persuade:bribe100: disposition %d to 80 in 5 tries, 400 gold); purchases played: %s' % (
                               ', '.join(rides), therana_start(), ', '.join(bought)))

    def steps(self):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (THERANA + '.awdbg'))]

    def test_the_waypoint_starts_from_the_named_file_rung_64_leaves(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(THERANA)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'neloth_vote', 'from': NELOTH, 'file': True})
        self.assertEqual(lib.get(NELOTH)['header']['saves'], ['neloth_vote'])
        self.assertEqual(e['header']['saves'], ['telvanni_named'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (THERANA + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[THERANA]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), THERANA_STEPS)
        texts = [t for _, t in steps]
        # the boat by its Travel row, Gils's page closed by its goodbye, Therana's Persuasion window, her topic and its
        # choice, goodbye, her topic again and a goodbye where her answer left the window open; no item given, journal
        # set, lock opened, kill, cast, teleport or debug Levitate
        asked = tql.answers_asked(texts)
        self.assertEqual(asked, ['service:travel', 'goodbye', 'persuade:bribe100 until 80 max 25',
                                 'topic:telvanni_hortator', 'choice:2', 'goodbye', 'topic:telvanni_hortator',
                                 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(tql.FIGHT_READS + ('assert journal ',)) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg magic'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'dbg rest', 'set gamehour', 'addtopic',
                                                            'dbg topic', 'dbg unlock', 'dbg doorlocks', 'dbg god',
                                                            'dbg vanish', 'aw_placed aim', 'dbg aim', 'positioncell',
                                                            'dbg fly', 'dbg travel walk', 'dbg consume',
                                                            'dbg levitate on', 'dbg bounty', 'dbg crime',
                                                            'startscript', 'set hortatorvotes'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()
                          or '->moddisposition' in t.lower() or '->setdisposition' in t.lower()])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # one Standard potion drunk by the inventory's Use (seg_levitate_to), at the south shaft's foot; the way down is
        # the drop (D3: under a tenth of the health), so the two carried and Gils's leave two
        self.assertEqual([t for t in texts if t.startswith('dbg inventory use ')], ['dbg inventory use p_levitation_s'])
        # on foot and by the run key but for the paid boat and the three flights; the purse read at the start, at the
        # boat, page and window before and after, and before the save
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount gold_001', 'dbg barter ', 'dbg goto point '))
               and not (x.startswith('dbg goto point ') and x.endswith(' path'))]
        purse = 'player->getitemcount gold_001'

        def door(ref, to):
            return ['dbg interact ref %d walk path' % ref, 'waitfor map %s timeout 300' % to]
        foot = 'dbg goto point %d %d %d walk' % SHAFT_FOOT
        want = ([purse, purse, 'dbg interact ref %d walk path' % GALS_REF, 'dbg travel ride tel branora',
                 'waitfor map vf2154 timeout 300', purse] + door(BRANORA_DOOR, BRANORA_UPPER) +
                door(BRANORA_DOWN, THERANA_ROOM) + [foot, 'dbg goto ref %d fly' % GILS_REF, purse,
                                                    'dbg interact ref %d walk path' % GILS_REF, 'dbg barter status',
                                                    'dbg barter buy p_levitation_s 1', purse] +
                ['dbg goto ref %d fly' % r for r in (HALL_CROSSING, THERANA_REF)] +
                [purse, 'dbg interact ref %d walk path' % THERANA_REF, purse,
                 'dbg interact ref %d walk path' % THERANA_REF, foot] +
                door(CHAMBER_UP, BRANORA_UPPER) + door(BRANORA_OUT, 'vf2218') +
                ['dbg goto ref %d run path' % NIRELI_REF, purse])
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x],
                         [x for i, x in enumerate(want) if not i or want[i - 1] != x])
        # the walk to the hall's south end over the grid, between the naming and the drop
        self.assertIn('dbg goto point %d %d %d walk path' % HALL_END, texts)
        # the road's points: the 59 up and the 59 down, each by the run key along the grid (seg_road_point), each in a
        # cell of Tel Branora's two maps
        points = [t for t in texts if re.match(r'^dbg goto point .* run path$', t)]
        self.assertEqual(len(points), 118)
        self.assertEqual([points[0], points[58], points[59], points[117]],
                         ['dbg goto point %d %d %d run path' % p for p in BRANORA_UP_ENDS + BRANORA_DOWN_ENDS])
        for t in points:
            x, y = (int(v) for v in t.split()[3:5])
            self.assertIn((x // 8192, y // 8192), ((14, -13), (15, -13)), t)
        # the weapon put away before the shipmaster's window, Gils's page and Therana's window (fDispWeaponDrawn)
        for ref in (GALS_REF, GILS_REF, THERANA_REF):
            at = texts.index('dbg interact ref %d walk path' % ref)
            self.assertIn('dbg ready none', texts[at - 4:at], ref)
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (GALS_REF, BRANORA_DOOR, NIRELI_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (BRANORA_DOWN, BRANORA_OUT, CHAMBER_UP, GILS_REF, HALL_CROSSING, THERANA_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        for room in (BRANORA_UPPER, THERANA_ROOM):
            self.assertEqual(ql.room_map(ROOMS[room]), room)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[THERANA]['stages'] if s['kind'] == 'road'], [1] * 3)
        calls = [t for _, t in script_lines(ROOT / 'tests' / 'macros' / (THERANA + '.awdbg'))]
        self.assertIn('call quests/main/seg_boat_gals_to_tel_branora r65-boatbranora', calls)
        self.assertIn('dbg logtofile r65-boatbranora', texts)

    def test_the_climb_and_the_drop_read_the_levitate_and_the_health(self):
        # the climb: the potion drunk at the shaft's foot, then the flight to Gils; the flights on ride the same potion
        # (its timer held in his window); the drop only once the Levitate reads 0, from the hall's south end down the
        # shaft (about 470 of the original's units: a few points of health, under a tenth), the health read before and
        # after it
        texts = self.steps()
        foot = 'dbg goto point %d %d %d walk' % SHAFT_FOOT
        walks = [i for i, t in enumerate(texts) if t == foot]
        self.assertEqual(len(walks), 2)
        drunk = texts.index('dbg inventory use p_levitation_s')
        self.assertLess(walks[0], drunk)
        self.assertLess(drunk, texts.index('dbg goto ref %d fly' % GILS_REF))
        self.assertLess(texts.index('dbg goto ref %d fly' % THERANA_REF), texts.index(
            'dbg interact ref %d walk path' % THERANA_REF))
        end = texts.index('dbg goto point %d %d %d walk path' % HALL_END)
        named = max(i for i, t in enumerate(texts) if t == 'dbg interact ref %d walk path' % THERANA_REF)
        self.assertIn('until line "sEffectLevitate -> 0" tries 30', texts[named:end])
        drop = walks[1]
        self.assertLess(end, drop)
        self.assertEqual(texts[drop - 1], 'player->gethealth')
        self.assertEqual(texts[drop + 3:drop + 5], ['player->gethealth', 'dbg screenshot dropped'])
        self.assertLess(drop, texts.index('dbg interact ref %d walk path' % CHAMBER_UP))

    def test_the_start_reads_what_rung_64_keeps(self):
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_neloth_vote.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_neloth_vote.awdbg')]
        for line in ('assert map vf2332', 'assert journal B7_GothrenHort = 30', 'assert journal B7_NelothHort = 50',
                     'assert journal B7_TheranaHort = 5', 'assert dead "gothren"', 'assert item p_levitation_s = 2',
                     'assert bounty = 0'):
            self.assertIn(line, kept)
            self.assertIn(line, start)
        self.assertIn('call mechanics/saves/console_named_save neloth_vote', kept)
        # what the rung ends with: Therana's vote and the naming, two potions left; the join of rung 66 (Master Aryon's
        # Robe of the Hortator)
        end = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_telvanni_named.awdbg')]
        for line in ('assert map vf2154', 'assert journal B7_TelvanniHort = 50', 'assert journal B7_TheranaHort = 50',
                     'assert journal B7_NelothHort = 50', 'assert journal B7_GothrenHort = 30', 'assert dead "gothren"',
                     'assert item p_levitation_s = 2', 'assert bounty = 0',
                     'call mechanics/saves/console_named_save telvanni_named'):
            self.assertIn(line, end)

    def test_the_gold_is_checked_at_the_start_only_and_the_bribes_are_counted(self):
        # the rung has no income: one gold check at the start, the floor everything it pays takes (GOLD_FLOORS,
        # gold_floor): the boat, Gils's potion and Therana's bribes; the console's purse read after the ledger's echo at
        # the start and at the end, and before and after the ride, the page and the window
        texts = self.steps()
        self.assertIn(THERANA, tql.GOLD_FLOORS)
        checks = [t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)]
        # and one at the keep: the floor the next rung's start asks, read over the save (the hand-over, keep_gold)
        self.assertEqual(checks, ['waitfor item gold_001 >= %d timeout 10' % gold_floor(THERANA, 'start'),
                                  'assert item gold_001 >= %d' % keep_gold(THERANA)])
        self.assertEqual(texts[texts.index(checks[0]) - 1], 'player->getitemcount gold_001')
        for seg in ('seg_from_neloth_vote', 'seg_kept_telvanni_named'):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            said = [t for t in lines if t.startswith('echo the gold ledger carries ')]
            self.assertEqual(len(said), 1, seg)
            self.assertEqual(lines[lines.index(said[0]) + 1], 'player->getitemcount gold_001')
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_neloth_vote.awdbg')]
        self.assertTrue([t for t in start if t.startswith('echo the gold ledger carries ')][0].endswith(
            ' take %d' % gold_floor(THERANA, 'start')))
        self.assertEqual(sum(1 for t in texts if t == 'player->getitemcount gold_001'), 8)
        rows = dict(ledger(THERANA))[THERANA]
        changes = [(st, c) for st, c, _, _ in rows if c]
        self.assertEqual([st for st, _ in changes], ['boatbranora', 'gilsbuy', 'therana'])
        self.assertEqual(gold_floor(THERANA, 'start'), -sum(c for _, c in changes))
        # the ledger counts the model's four successes of Bribe 100 at Therana's stage, from her own start to 80
        self.assertEqual(BRIBES_PAID[(THERANA, 'therana')], 4)
        self.assertEqual(changes[2], ('therana', -400))
        disp, tries, won = therana_start(), 0, 0
        for ok, rise in THERANA_BRIBES:
            if disp >= 80:
                break
            tries, won, disp = tries + 1, won + ok, disp + rise
        self.assertEqual((disp >= 80, tries, won), (True, len(THERANA_BRIBES), 4))
        self.assertEqual(therana_start(), 37)

    def test_the_rung_passes_with_theranas_vote_and_the_naming(self):
        lines = self.run_therana()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        ups = [x for x in lines if x.startswith(('Event: Journal updated (id: B7_TheranaHort,',
                                                 'Event: Journal updated (id: B7_TelvanniHort,'))]
        self.assertEqual(ups, ['Event: Journal updated (id: B7_TheranaHort, index 50)',
                               'Event: Journal updated (id: B7_TelvanniHort, index 50)'])
        bought = [' '.join(x.split()[3:5]) for x in lines if x.startswith('barter: buy: done: ')]
        self.assertEqual(bought, ['1 p_levitation_s'])
        flown = [x.split(';')[0] for x in lines if x.startswith('goto: done: reached: ') and 'route fly' in x]
        self.assertEqual(len(flown), 3)
        # the purse read at the start, before and after the ride, the page and the window, and at the end: the ledger's
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse = self.SAVED['items']['gold_001']
        want, now = [purse], purse
        for st, c, _, after in dict(ledger(THERANA))[THERANA]:
            if c:
                want, now = want + [now, after], after
        self.assertEqual(gold, want + [now])

    def test_the_naming_asked_again_while_the_count_has_not_run(self):
        # her answer before CountTelvanniHortator has counted (INFO 3265056211926511389: her vote again, no journal):
        # the conversation closed and opened again, the naming on the second asking
        again = THERANA_TALKS[:3] + (('Telvanni Hortator', 6504, []), (None, -1, [])) + THERANA_TALKS[3:]
        lines = self.run_therana(talks=again)
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        opened = [x for x in lines if x.startswith('interact: done: dialogue opened: therana ')]
        self.assertEqual(len(opened), 3)

    def test_bribes_that_never_reach_80_fail_theranas_stage(self):
        lines = self.run_therana(bribes=((False, 0),) * 25)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 4 topic offered (stage therana): '), '\n'.join(v.lines()))
        self.assertIn('the goal 80 not reached: the try limit (max 25), disposition %d to %d in 25 tries'
                      % (therana_start(), therana_start()), line)
        self.assertFalse([x for x in lines if x.startswith('Event: Journal updated (id: B7_TheranaHort')])

    def test_a_page_without_the_chest_levitation_fails_gilsbuy(self):
        # his chest's potion not on his page (the owned wares, BARTER-STOCK-OWNED-CONTAINERS-MISSING-75): the buy's done
        # line never comes, and the run stops in his turret, never on the flights on with a potion short
        with mock.patch.dict(WARES, {'gils drelas': {}}):
            lines = self.run_therana()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage gilsbuy, '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('goto: start: thing in_t_s_hall_4way')])

    def test_a_climb_with_no_route_fails_the_ascent(self):
        lines = self.run_therana(change={('dbg goto ref %d fly' % GILS_REF, 1): {'out': [
            'goto: start: person gils drelas, reference %d, base; by fly' % GILS_REF,
            'goto: done: failed: no route: no open line up from here within the flight\'s tilt']}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 2 approach possible (stage ascent): leg 4 of 4: '),
                        '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person gils drelas')])

    def test_a_levitate_run_out_in_gilss_window_stops_the_flight_on(self):
        # the potion's Levitate gone after Gils's goodbye (its timer not held while his window is open): the flight on
        # along the hall is refused by name, never a fall into the shaft
        lines = self.run_therana(change={('dbg goto ref %d fly' % HALL_CROSSING, 1): {'out': [
            'goto: start: thing in_t_s_hall_4way, reference %d, base; by fly' % HALL_CROSSING,
            'goto: done: refused: the player is not levitating: no Levitate effect on him']}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 2 approach possible (stage hall): leg 1 of 2: '),
                        '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person therana')])

    def test_a_purse_under_the_rungs_costs_stops_at_the_start(self):
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=gold_floor(THERANA, 'start') - 1))
        lines = self.run_therana(saved=saved)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 0 the start state (stage start): '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith(('goto: start: ', 'travel: ride'))])
        # the floor exactly pays the rung's costs and leaves less than the next rung's start asks: the keep stops the run
        # over the save it would start from (the hand-over, keep_gold); the floor and that much more passes
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=gold_floor(THERANA, 'start')))
        v, line = judge(self.run_therana(saved=saved))
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step ') and
                        '(stage namedkept): step failed: assert item gold_001 >= %d ' % keep_gold(THERANA) in line,
                        '\n'.join(v.lines()))
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=gold_floor(THERANA, 'start') + keep_gold(THERANA)))
        v, line = judge(self.run_therana(saved=saved))
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_therana()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/telvanni_named.aws',
            'dbg loadgame: loading file saves/files/telvanni_named.aws', 'Game restored: Hors.'])
        # read back after the load: the naming finished (the add-ons' QSTF on B7_TelvanniHort 50), her vote active
        read = [x.split('; ')[0] for x in lines if re.search(r'\((B7_TelvanniHort|B7_TheranaHort)\): stage ', x)
                and not x.startswith('batch ')]
        self.assertEqual([x[x.index('('):] for x in read], ['(B7_TelvanniHort): stage 50 now, finished',
                                                             '(B7_TheranaHort): stage 50 now, active'])


HORTATOR_STEPS = 460   # tools/macro_library.py expands it to that many steps (each until's body once)
# Master Aryon's Telvanni Hortator once the player is named (INFO 3143321756286653938: the journal, then the robe; no
# choice, no goodbye), goodbye (the model's INFO number; the master's text of the journal index)
TELVANNI_70 = 'Master Aryon gave me the Robe of the Hortator, an heirloom token of my status as Telvanni Hortator.'
HORTATOR_TALKS = (('Telvanni Hortator', 6601, a2_4('B7_TelvanniHort', 70, TELVANNI_70) +
                   ['Event: Item added (id: hortatorrobe, count 1, now 1)']),
                  (None, -1, []))
HORTATOR_RIDES = (('boatsadrith', 'Sadrith Mora'), ('boatmora', 'Tel Mora'), ('boatvos', 'Vos'))


class HortatorRobeRun(TheranaVoteRun):
    """TheranaVoteRun from Tel Branora's dock: the three boats by their Travel rows (Nireli Farys, Gals Arethi, Tonas
    Telvani), rung 61's doors and flights in Tel Vos on two Standard potions (the Levitate's own 30 s run down by the run's
    sleeps), Master Aryon's answer once the player is named (HORTATOR_TALKS, no persuasion)."""

    def __init__(self, **kw):
        kw.setdefault('talks', HORTATOR_TALKS)
        kw.setdefault('bribes', ())
        super().__init__(**kw)


class HortatorRobeTests(unittest.TestCase):
    """Rung 66 as a waypoint entry (quests/main/from_telvanni_named_to_telvanni_hortator): from the named save
    telvanni_named on Tel Branora's dock, Nireli Farys's boat to Sadrith Mora, Gals Arethi's to Tel Mora and Tonas
    Telvani's to Vos, the road to Tel Vos's Southern Tower, up it to the bridge, a Standard Rising Force Potion and the
    flight up to Aryon's door, the walk to him once the Levitate has run out, the Robe of the Hortator (B7_TelvanniHort
    70), the second potion and the flight down to the tower's upper door, down the tower and on to Sedyni Veran on Vos'
    dock, kept over telvanni_hortator."""

    # what rung 65's save holds as far as this rung reads it: Therana's vote and the naming, two Standard potions; the
    # gold the ledger's, through the chain
    SAVED = {'map': 'vf2154',
             'journal': dict(TheranaVoteTests.SAVED['journal'], B7_TheranaHort=50, B7_TelvanniHort=50),
             'items': dict(TheranaVoteTests.SAVED['items'], gold_001=saved_gold(TELVANNI_HORT), p_levitation_s=2,
                           hortatorrobe=0)}

    def run_robe(self, setup=None, **kw):
        tql.ladder_chain(TELVANNI_HORT)   # the chain to rung 66, refused by name while an entry on it is missing
        run = HortatorRobeRun(quest=TELVANNI_HORT, total=HORTATOR_STEPS, saved=kw.pop('saved', self.SAVED), **kw)
        for k, v in (setup or {}).items():
            setattr(run, k, v)
        return run.log()

    def pass_line(self):
        rides = ['%s (Travel to %s, %d gold)' % (sid, row, stage_fare(TELVANNI_HORT, sid)) for sid, row in HORTATOR_RIDES]
        return held_by([], 'the road 10 legs, 10 without a teleport; services used: %s' % ', '.join(rides))

    def steps(self):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (TELVANNI_HORT + '.awdbg'))]

    def test_the_waypoint_starts_from_the_named_file_rung_65_leaves(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(TELVANNI_HORT)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'telvanni_named', 'from': THERANA, 'file': True})
        self.assertEqual(lib.get(THERANA)['header']['saves'], ['telvanni_named'])
        self.assertEqual(e['header']['saves'], ['telvanni_hortator'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (TELVANNI_HORT + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[TELVANNI_HORT]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), HORTATOR_STEPS)
        texts = [t for _, t in steps]
        # the three boats by their Travel rows, Aryon's topic and goodbye; no item given, journal set, lock opened, kill,
        # cast, teleport, persuasion or purchase
        asked = tql.answers_asked(texts)
        self.assertEqual(asked, ['service:travel'] * 3 + ['topic:telvanni_hortator', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(tql.FIGHT_READS + ('assert journal ',)) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg magic', 'dbg barter'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'dbg rest', 'set gamehour', 'addtopic',
                                                            'dbg topic', 'dbg unlock', 'dbg doorlocks', 'dbg god',
                                                            'dbg vanish', 'aw_placed aim', 'dbg aim', 'positioncell',
                                                            'dbg fly', 'dbg travel walk', 'dbg consume',
                                                            'dbg levitate on', 'dbg bounty', 'dbg crime',
                                                            'startscript', 'set hortatorvotes', 'dbg equip'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()
                          or '->moddisposition' in t.lower() or '->setdisposition' in t.lower()
                          or 'persuade:' in t])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # the two Standard potions carried drunk by the inventory's Use (seg_levitate_to): one up, one down (D3: the
        # second potion for the way down, no drop)
        self.assertEqual([t for t in texts if t.startswith('dbg inventory use ')], ['dbg inventory use p_levitation_s'] * 2)
        # on foot and by the run key but for the three paid boats and the two flights; the purse read at the start, at
        # each boat before and after, and before the save
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount gold_001'))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        purse = 'player->getitemcount gold_001'

        def boat(ref, row, to):
            return [purse, 'dbg interact ref %d walk path' % ref, 'dbg travel ride %s' % row,
                    'waitfor map %s timeout 300' % to, purse]

        def door(ref, to):
            return ['dbg goto ref %d walk path' % ref, 'dbg interact ref %d walk path' % ref,
                    'waitfor map %s timeout 300' % to]
        want = (boat(NIRELI_REF, 'sadrith mora', 'vf2332') + boat(GALS_REF, 'tel mora', 'vf2141') +
                boat(TONAS_REF, 'vos', 'vf2052') + ['dbg goto ref %d run path' % VOS_SIGN] +
                door(SOUTH_DOOR, SOUTH_TOWER) + door(SOUTH_UP_OUT, 'vf1859') +
                ['dbg goto ref %d fly' % ARYON_DOOR, 'dbg interact ref %d walk path' % ARYON_DOOR,
                 'waitfor map %s timeout 300' % ARYON_ROOM,
                 'dbg goto ref %d walk path' % ARYON_REF, 'dbg interact ref %d walk path' % ARYON_REF] +
                door(ARYON_OUT, 'vf1859') +
                ['dbg goto ref %d fly' % SOUTH_HIGH_DOOR, 'dbg interact ref %d walk path' % SOUTH_HIGH_DOOR,
                 'waitfor map %s timeout 300' % SOUTH_TOWER] + door(SOUTH_OUT, 'vf1859') +
                ['dbg goto ref %d run path' % VOS_SIGN, 'dbg goto ref %d run path' % SEDYNI_REF, purse])
        self.assertEqual(way, [x for i, x in enumerate(want) if not i or want[i - 1] != x])
        # the weapon put away before each shipmaster's window (his fare) and before Aryon's
        for ref in (NIRELI_REF, GALS_REF, TONAS_REF, ARYON_REF):
            at = texts.index('dbg interact ref %d walk path' % ref)
            self.assertIn('dbg ready none', texts[at - 8:at], ref)
        self.assertFalse([t for t in texts if t == 'dbg ready weapon'])
        # each flight is followed, past its door, by the wait until the Levitate has run out before any walk
        for door_ref, room in ((ARYON_DOOR, ARYON_ROOM), (SOUTH_HIGH_DOOR, SOUTH_TOWER)):
            fly = texts.index('dbg goto ref %d fly' % door_ref)
            arrived = texts.index('waitfor map %s timeout 300' % room, fly)
            walk = next(i for i, t in enumerate(texts) if i > arrived and t.startswith('dbg goto ref '))
            between = texts[arrived:walk]
            self.assertIn('until line "sEffectLevitate -> 0" tries 30', between)
            self.assertIn('player->GetEffect sEffectLevitate', between)
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (NIRELI_REF, GALS_REF, TONAS_REF, VOS_SIGN, SOUTH_DOOR, ARYON_DOOR, SOUTH_HIGH_DOOR, SEDYNI_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (SOUTH_UP_OUT, ARYON_REF, ARYON_OUT, SOUTH_OUT):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[TELVANNI_HORT]['stages'] if s['kind'] == 'road'], [1] * 3)
        calls = [t for _, t in script_lines(ROOT / 'tests' / 'macros' / (TELVANNI_HORT + '.awdbg'))]
        for call in ('seg_boat_nireli_to_sadrith_mora r66-boatsadrith', 'seg_boat_gals_to_tel_mora r66-boatmora',
                     'seg_boat_tonas_to_vos r66-boatvos'):
            self.assertIn('call quests/main/' + call, calls)
            self.assertIn('dbg logtofile ' + call.split()[-1], texts)

    def test_the_start_reads_what_rung_65_keeps(self):
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_telvanni_named.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_telvanni_named.awdbg')]
        for line in ('assert map vf2154', 'assert journal B7_TelvanniHort = 50', 'assert journal B7_TheranaHort = 50',
                     'assert journal B7_NelothHort = 50', 'assert journal B7_AryonHort = 55',
                     'assert journal B7_DrathaHort = 60', 'assert dead "gothren"', 'assert item p_levitation_s = 2',
                     'assert bounty = 0'):
            self.assertIn(line, kept)
            self.assertIn(line, start)
        self.assertIn('call mechanics/saves/console_named_save telvanni_named', kept)
        # what the rung ends with, the state the next rung starts from: the robe and the 70, no potion left
        end = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_telvanni_hortator.awdbg')]
        for line in ('assert map vf2052', 'assert journal B7_TelvanniHort = 70', 'assert journal B7_TheranaHort = 50',
                     'assert journal B7_NelothHort = 50', 'assert journal B7_AryonHort = 55',
                     'assert journal B7_DrathaHort = 60', 'assert dead "gothren"', 'assert item hortatorrobe = 1',
                     'assert item p_levitation_s = 0', 'assert bounty = 0',
                     'call mechanics/saves/console_named_save telvanni_hortator'):
            self.assertIn(line, end)

    def test_the_gold_is_checked_at_the_start_only_and_the_fares_are_counted(self):
        # the rung has no income: one gold check at the start, the floor the three fares take (GOLD_FLOORS,
        # gold_floor); the console's purse read after the ledger's echo at the start and at the end, and before and after
        # each boat
        texts = self.steps()
        self.assertIn(TELVANNI_HORT, tql.GOLD_FLOORS)
        checks = [t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)]
        # and one at the keep: the floor the next rung's start asks, read over the save (the hand-over, keep_gold)
        self.assertEqual(checks, ['waitfor item gold_001 >= %d timeout 10' % gold_floor(TELVANNI_HORT, 'start'),
                                  'assert item gold_001 >= %d' % keep_gold(TELVANNI_HORT)])
        self.assertEqual(texts[texts.index(checks[0]) - 1], 'player->getitemcount gold_001')
        for seg in ('seg_from_telvanni_named', 'seg_kept_telvanni_hortator'):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            said = [t for t in lines if t.startswith('echo the gold ledger carries ')]
            self.assertEqual(len(said), 1, seg)
            self.assertEqual(lines[lines.index(said[0]) + 1], 'player->getitemcount gold_001')
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_telvanni_named.awdbg')]
        self.assertTrue([t for t in start if t.startswith('echo the gold ledger carries ')][0].endswith(
            ' take %d' % gold_floor(TELVANNI_HORT, 'start')))
        self.assertEqual(sum(1 for t in texts if t == 'player->getitemcount gold_001'), 8)
        self.assertNotIn((TELVANNI_HORT, 'aryon'), BRIBES_PAID)
        rows = dict(ledger(TELVANNI_HORT))[TELVANNI_HORT]
        self.assertEqual([(st, c) for st, c, _, _ in rows if c],
                         [(sid, -stage_fare(TELVANNI_HORT, sid)) for sid, _ in HORTATOR_RIDES])
        self.assertEqual(gold_floor(TELVANNI_HORT, 'start'), sum(stage_fare(TELVANNI_HORT, s) for s, _ in HORTATOR_RIDES))
        self.assertEqual(gold_floor(TELVANNI_HORT, 'start'), 73)

    def test_the_rung_passes_with_the_robe(self):
        lines = self.run_robe()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        ups = [x for x in lines if x.startswith('Event: Journal updated (id: B7_TelvanniHort,')]
        self.assertEqual(ups, ['Event: Journal updated (id: B7_TelvanniHort, index 70)'])
        self.assertTrue([x for x in lines if x.startswith('Event: Item added (id: hortatorrobe, count 1')])
        flown = [x.split(';')[0] for x in lines if x.startswith('goto: done: reached: ') and 'route fly' in x]
        self.assertEqual(len(flown), 2)
        rides = [x for x in lines if x.startswith('travel: ride: done: ')]
        self.assertEqual(len(rides), 3)
        # the purse read at the start, before and after each boat, and at the end: the ledger's
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse = self.SAVED['items']['gold_001']
        want, now = [purse], purse
        for st, c, _, after in dict(ledger(TELVANNI_HORT))[TELVANNI_HORT]:
            if c:
                want, now = want + [now, after], after
        self.assertEqual(gold, want + [now])

    def test_an_answer_without_the_robe_fails_the_robe_stage(self):
        # Aryon's answer without the 70 and the robe (an earlier row, as if the player held Telvanni rank 9 without
        # the journal, or the naming missing): the run stops at his window, never on the way down without the robe
        lines = self.run_robe(talks=(('Telvanni Hortator', 6602, []), (None, -1, [])))
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL ') and '(stage robe' in line, '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('Event: Item added (id: hortatorrobe')])
        self.assertFalse([x for x in lines if x.startswith('dbg savegame: saved file saves/files/telvanni_hortator')])

    def test_a_flight_up_with_no_route_fails_the_ascent(self):
        lines = self.run_robe(change={('dbg goto ref %d fly' % ARYON_DOOR, 1): {'out': [
            'goto: start: door ex_t_door_01, reference %d, base; by fly' % ARYON_DOOR,
            'goto: done: failed: no route: no open line up from here within the flight\'s tilt']}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 2 approach possible (stage ascent): leg 2 of 3: '),
                        '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person aryon')])

    def test_a_boat_that_never_sails_fails_its_stage(self):
        # Gals Arethi's menu without its Tel Mora row: the ride's done line never comes, and the run stops on Sadrith
        # Mora's dock, never a walk or a teleport on to Tel Mora
        lines = self.run_robe(change={('dbg travel ride tel mora', 1): {'out': [
            'travel: ride: refused: no row "tel mora" in the menu']}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL ') and '(stage boatmora' in line, '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person tonas telvani')])

    def test_a_purse_under_the_fares_stops_at_the_start(self):
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=gold_floor(TELVANNI_HORT, 'start') - 1))
        lines = self.run_robe(saved=saved)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 0 the start state (stage start): '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith(('goto: start: ', 'travel: ride'))])
        # the floor exactly pays the rung's costs and leaves less than the next rung's start asks: the keep stops the run
        # over the save it would start from (the hand-over, keep_gold); the floor and that much more passes
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=gold_floor(TELVANNI_HORT, 'start')))
        v, line = judge(self.run_robe(saved=saved))
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step ') and
                        '(stage hortatorkept): step failed: assert item gold_001 >= %d ' % keep_gold(TELVANNI_HORT) in line,
                        '\n'.join(v.lines()))
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=gold_floor(TELVANNI_HORT, 'start') + keep_gold(TELVANNI_HORT)))
        v, line = judge(self.run_robe(saved=saved))
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_robe()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/telvanni_hortator.aws',
            'dbg loadgame: loading file saves/files/telvanni_hortator.aws', 'Game restored: Hors.'])
        # the axe's condition read before the save, as rung 63's end reads it (the Hlaalu rungs' sale is priced by it)
        cond = [x for x in lines if x.startswith('Condition: war_axe_airan_ammu (worn) ')]
        self.assertEqual(cond, ['Condition: war_axe_airan_ammu (worn) %d/%d' % (AXE_HEALTH, AXE_HEALTH)])
        self.assertLess(lines.index(cond[0]), lines.index(said[0]))
        read = [x.split('; ')[0] for x in lines if re.search(r'\(B7_TelvanniHort\): stage ', x)
                and not x.startswith('batch ')]
        self.assertEqual([x[x.index('('):] for x in read], ['(B7_TelvanniHort): stage 70 now, finished'])


# An exterior place row's local is in its MAP's units, counted from the map's origin, never from the row's own cell: the
# region directory's conversion (engine/aga/src/aw_world.c AW_RegionWorldToSource, world/regions.awr) is global =
# (local + origin) * 4. A vf map's origin is the centre of its own cell or half of one (tools/prepare_world_regions.py
# plan: 2048 map units a cell; the dev9 image's directory: 2988 whole cells, 148 halves of 1024), its coverage reaches
# 1920 from it (896 past a whole cell), and its z is 0: a CHIM frame map's local heights are the game's quartered
# (tools/chim/frame_map.py set_region_origins_z; the build's world-regions.json z of 128 to 512 is the compiled
# terrain's, not the directory's). So a row can name one cell and be counted from another's centre: Daynas Darys (404164)
# stands in cell 15,4, 173 units south of cell 15,5, whose map vf2251 holds him, at local -948.6 -1067.2 19.3. Every row
# of one vf map gives the same origin (global / 4 - local, within a unit: whole-unit rows round both), that origin is a
# cell's or a half's centre at height 0, and the local lies inside the map's coverage. The towns' maps are left out: a
# town's handoff row or its CHIM frame converts them (aw_world.c AW_WorldToSource), not one region origin.
EXTERIOR_PLACE = re.compile(r'^#% place: map (vf\d{4}) exterior .*? local (-?[\d.]+ -?[\d.]+ -?[\d.]+) global '
                            r'(-?[\d.]+ -?[\d.]+ -?[\d.]+)')


def map_rows():
    """Every exterior place row of a vf map with a local and a global: the tests' PLACES rows and the macro library's
    place rows, as (map, key, local, global)."""
    out = [(row[2], 'PLACES %d' % ref, row[5], row[6]) for ref, row in sorted(PLACES.items())
           if row[3] and row[6] and re.match(r'^vf\d{4}$', row[2] or '') and row[5] != 'unknown']
    base = ROOT / 'tests' / 'macros'
    for p in sorted(base.rglob('*.awdbg')):
        for line in p.read_text(encoding='utf-8').splitlines():
            m = EXTERIOR_PLACE.match(line)
            if m:
                out.append((m.group(1), '%s local %s' % (p.relative_to(base).as_posix(), m.group(2)), m.group(2),
                            m.group(3)))
    return out


def centre(v):
    """A cell's centre (1024 mod 2048 map units) or a half's (512 mod 1024), within a unit."""
    return any(abs((v - c) / s - round((v - c) / s)) * s <= 1 for c, s in ((1024, 2048), (512, 1024)))


def origin_faults(rows):
    """The rows whose origin (global / 4 - local) is more than a unit from the one most rows of their map give, is no
    cell's or half's centre at height 0, or whose local lies outside the map's coverage (1920)."""
    by_map, out = {}, []
    for mp, key, local, glob in rows:
        lo, gl = ([float(v) for v in t.split()[:3]] for t in (local, glob))
        by_map.setdefault(mp, []).append((key, lo, [gl[k] / 4 - lo[k] for k in range(3)]))
    for mp, rs in sorted(by_map.items()):
        votes = {}
        for _, _, o in rs:
            k = tuple(round(v) for v in o)
            votes[k] = votes.get(k, 0) + 1
        best = max(sorted(votes), key=votes.get)
        for key, lo, o in rs:
            why = []
            if max(abs(a - b) for a, b in zip(o, best)) > 1:
                why.append('the map\'s other rows give %d %d %d' % best)
            if not (centre(o[0]) and centre(o[1])):
                why.append('no cell\'s or half\'s centre')
            if abs(o[2]) > 1:
                why.append('height %.1f, not 0' % o[2])
            if abs(lo[0]) > 1920 or abs(lo[1]) > 1920:
                why.append('the local outside the map\'s coverage of 1920')
            if why:
                out.append('%s %s: origin %.1f %.1f %.1f: %s' % (mp, key, o[0], o[1], o[2], '; '.join(why)))
    return out


class MapOriginTests(unittest.TestCase):
    def test_every_vf_map_row_counts_its_local_from_the_maps_one_origin(self):
        rows = map_rows()
        self.assertGreater(len([r for r in rows if r[0] == 'vf2251']), 30)
        self.assertEqual(origin_faults(rows), [])
        # Daynas Darys's row, read by rung 56 (from Falura's presents to Zainab: down to his boat for Vos,
        # seg_boat_daynas_to_vos) and rung 63 (Gothren dead: the way back to the dock, the save kept beside him):
        # counted from vf2251's origin, as rung 63's place rows are now
        self.assertEqual(PLACES[DAYNAS_REF][2:6], ('vf2251', '15,4', "Azura's Coast Region", '-949 -1067 19'))

    def test_a_local_counted_from_another_origin_fails(self):
        # the dock's row counted from cell 15,4's centre (y 980.8 where vf2251's origin gives -1067.2) is named
        wrong = ('vf2251', 'quests/main/x.awdbg local -948.6 980.8 19.3', '-948.6 980.8 19.3', '123181.6 40787.1 77.3')
        self.assertEqual(origin_faults(map_rows() + [wrong]), [
            "vf2251 quests/main/x.awdbg local -948.6 980.8 19.3: origin 31744.0 9216.0 0.0: the map's other rows give "
            "31744 11264 0"])
        # a local copied from its global (the camp's doors before 2026-12-20), and a height counted from the compiled
        # terrain's origin z (Kogoruhn's road before 2026-12-20: the tramaroot at 179 where the directory gives 307)
        copied = ('vf0747', 'PLACES 1', '-27202 149237 795', '-27202 149237 795')
        high = ('vf0747', 'PLACES 2', '980 -790 179', '-24752 148393 1227')
        said = origin_faults(map_rows() + [copied, high])
        self.assertEqual([x.split(': origin')[0] for x in said], ['vf0747 PLACES 1', 'vf0747 PLACES 2'])
        self.assertIn("no cell's or half's centre", said[0])
        self.assertIn("the local outside the map's coverage of 1920", said[0])
        self.assertTrue(said[1].endswith(": the map's other rows give -7168 37888 0; height 127.8, not 0"), said[1])
        # a half cell's map (core 1024) counts from a half's centre
        self.assertEqual(origin_faults([('vf0699', 'a', '10 20 30', '-30680 -22448 120')]), [])


class DoorRowsTests(unittest.TestCase):
    """GOTO-POINT-COUNTED-WHILE-BLOCKED-75: a door's arrival is one row in the shared model, whichever module is loaded
    first. Up to the v0.0.75-dev12 line this module set its own rows at import over three doors other rungs hold (the
    Imperial Shrine's two of rung 24, the yurt's of rung 58), with other numbers and facings, and every module loaded
    after it read those; on the merged line 5a91bcfd0 rung 24's test failed that way in a run of the ladder modules
    together. The rows in force carry the master's destination and turn (Morrowind.esm)."""

    def test_the_shared_doors_keep_their_one_row(self):
        # the shrine's door out: to 148896 28512 1472 in cell 18,3 turned 0 (north); map vf2380's origin 37888 7168 0
        self.assertEqual(BEHIND[SHRINE_OUT], ('vf2380', "map vf2380, Exterior, cell 18,3 (Azura's Coast Region), local "
                                                        '-664 -40 368, global 148896 28512 1472, facing N'))
        # the hall's door down: to -320 -96 0 in the shrine, turned 0, over 4 in the room
        self.assertEqual(BEHIND[SHRINE_DOWN], (SHRINE, 'map %s, Interior, cell "Sadrith Mora, Wolverine Hall: Imperial '
                                                       'Shrine", local -80 -24 0, facing N' % SHRINE))
        # the yurt's door out: to 109739.7 -3907.8 634.5 turned 282 (west), test_quest_ladder_zainab.py's row
        self.assertEqual(BEHIND[ERAB_WISE_OUT], tqz.BEHIND[tqz.MANIRAI_OUT])
        self.assertTrue(BEHIND[ERAB_WISE_OUT][1].endswith('global 109740 -3908 634, facing W'), BEHIND[ERAB_WISE_OUT])
        # and this module sets none of the three again (its source)
        source = Path(__file__).read_text(encoding='utf-8')
        self.assertEqual(re.findall(r'^BEHIND\[(SHRINE_OUT|SHRINE_DOWN|ERAB_WISE_OUT)\] = ', source, re.M), [])


if __name__ == '__main__':
    unittest.main()
