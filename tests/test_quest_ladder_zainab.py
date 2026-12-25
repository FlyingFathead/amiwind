"""The Zainab and Erabenimsun rungs of the main quest's ladder (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rungs 53 to 59):
their places, the run models that play them (ZainabTaskRun, BrideRun, FaluraRun, ZainabNerevarineRun,
ErabenimsunTaskRun, WarLoversRun, HanAmmuRun) and their tests. They use the models, tables and helpers of tests/test_quest_ladder.py (imported by
name; its test cases are reached as tql.NAME, never imported, so that discovery runs each once) and add their rows to
its tables (PLACES, ROOMS, BEHIND, RIDES, TITLES); the section left that module when it reached the release's text
limit (tools/release.py TEXT_LIMIT)."""
import io
import math
import re
import shlex
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / p) for p in ('tests', 'tools', 'src')]
import test_quest_ladder as tql  # noqa: E402
import test_quest_ladder_hortator as tqh  # noqa: E402
import test_quest_ladder_prophecies as tqp  # noqa: E402
from test_quest_ladder import (ADONDASI_REF, AHEMMUSA_WISE_DOOR, AZURA, BEHIND, BRIBES_PAID, BRIDE,
                               ERABENIMSUN_NEREVARINE, ERABENIMSUN_TASK,
                               EscortRun, FALURA, GOLD_CHECK, GOLD_FLOORS, KRESH_ISLE, KRESH_SHRINE, MERCHANT_GOLD,
                               NEREVARINE, PLACES, RIDES, ROOMS, ROOT, SAFE, SEDYNI_REF, SOLD, STRIDER_ROWS, TITLES,
                               TOMB_PLAYER, TONAS_REF, VOS_SIGN, WAR_LOVERS, ZAINAB, ZAINAB_NEREVARINE, a2_4, asked,
                               chain_lines, gold_floor, goto, held_by, judge, ledger, ledger_points, paid, ql, ql_stage, ranks_at,
                               ride, saved_gold, script_lines, stage_fare, stage_sales, stage_trades)  # noqa: E402
from quest_ladder_data import died  # noqa: E402


ZAINAB_STEPS = 715   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 53's places (Morrowind.esm; the maps the dev7 build's world manifest and room table give): Berwen's door in Tel
# Mora (to -228.1 -3.8 218.9 in her shop) and her door out (to 109003.5 118520.3 531.4 in cell 13,14), Elegnan's door
# (to 164.1 -12.8 208.0) and hers out (to 109352.7 116543.7 584.1), the wickwheat in the Grazelands (cell 10,12, the
# camp road's waypoint), the Ashkhan's yurt's door in the Zainab camp (to -6.9 392.7 -174.2) and its door out (to
# 76766.2 83714.3 859.3 in cell 9,10), the Wise Woman's yurt's door (to -22.8 385.3 -261.3) and hers out (to 78195.4
# 84681.4 885.2); the open world's locals the global less the cell's centre, over 4 (a region frame's origin is its
# cell's centre over 4: the dev7 build's chim-regions.json, as tools/world_doors.py local_point takes it), the rooms'
# the master over 4 (no recentre: the build's door arrivals are the master over 4, a step's height above)
BERWEN_DOOR, BERWEN_REF, BERWEN_OUT, ELEGNAN_DOOR, ELEGNAN_REF, ELEGNAN_OUT = (177226, 361240, 361241, 177215, 361387,
                                                                              361419)
WICKWHEAT, KAUSHAD_DOOR, KAUSHAD_REF, KAUSHAD_OUT, ZAINAB_WISE_DOOR, SONUMMU_REF, ZAINAB_WISE_OUT = (
    105992, 124156, 146608, 131564, 124204, 192882, 131428)
BERWEN_SHOP, ELEGNAN_SHOP, KAUSHAD_YURT, ZAINAB_WISE = 'rie1260de361', 'riee84ccd8d6', 'rif6a788e7a2', 'rid89c31069c'
ROOMS[BERWEN_SHOP] = 'Tel Mora, Berwen: Trader'
ROOMS[ELEGNAN_SHOP] = 'Tel Mora, Elegnan: Clothier'
ROOMS[KAUSHAD_YURT] = "Zainab Camp, Ashkhan's Yurt"
ROOMS[ZAINAB_WISE] = "Zainab Camp, Wise Woman's Yurt"
GRAZELANDS = 'Grazelands Region'
PLACES[BERWEN_DOOR] = ('door', 'ex_t_door_02', 'vf2141', '13,14', AZURA, '-380 -33 149', '109074 118651 598')
PLACES[BERWEN_REF] = ('person', 'berwen', BERWEN_SHOP, None, None, '-6 -18 31', None)
PLACES[BERWEN_OUT] = ('door', 'in_t_s_plain_door', BERWEN_SHOP, None, None, '-90 -17 31', None)
PLACES[ELEGNAN_DOOR] = ('door', 'ex_t_door_02', 'vf2141', '13,14', AZURA, '-342 -582 159', '109226 116456 635')
PLACES[ELEGNAN_REF] = ('person', 'elegnan', ELEGNAN_SHOP, None, None, '-15 -11 33', None)
PLACES[ELEGNAN_OUT] = ('door', 'in_t_housepod_door_exit', ELEGNAN_SHOP, None, None, '85 0 33', None)
PLACES[WICKWHEAT] = ('container', 'flora_wickwheat_04', 'vf1854', '10,12', GRAZELANDS, '-417 -594 228',
                     '84348 100025 912')
PLACES[KAUSHAD_DOOR] = ('door', 'ex_ashl_door_02', 'vf1738', '9,10', GRAZELANDS, '-314 -639 220', '76566 83459 881')
PLACES[KAUSHAD_REF] = ('person', 'kaushad', KAUSHAD_YURT, None, None, '-2 144 -62', None)
PLACES[KAUSHAD_OUT] = ('door', 'in_ashl_door_02', KAUSHAD_YURT, None, None, '-1 113 -39', None)
PLACES[ZAINAB_WISE_DOOR] = ('door', 'ex_ashl_door_01', 'vf1738', '9,10', GRAZELANDS, '195 -295 229', '78605 84838 917')
PLACES[SONUMMU_REF] = ('person', 'sonummu zabamat', ZAINAB_WISE, None, None, '34 152 -86', None)
PLACES[ZAINAB_WISE_OUT] = ('door', 'in_ashl_door_01', ZAINAB_WISE, None, None, '-5 145 -47', None)
BEHIND[BERWEN_DOOR] = (BERWEN_SHOP, 'map %s, Interior, cell "Tel Mora, Berwen: Trader", local -57 -1 55, facing E'
                       % BERWEN_SHOP)
BEHIND[BERWEN_OUT] = ('vf2141', 'map vf2141, Exterior, cell 13,14 (%s), local -397 -66 133, global 109004 118520 531, '
                                'facing S' % AZURA)
BEHIND[ELEGNAN_DOOR] = (ELEGNAN_SHOP, 'map %s, Interior, cell "Tel Mora, Elegnan: Clothier", local 41 -3 52, facing W'
                        % ELEGNAN_SHOP)
BEHIND[ELEGNAN_OUT] = ('vf2141', 'map vf2141, Exterior, cell 13,14 (%s), local -310 -560 146, global 109353 116544 584, '
                                 'facing NE' % AZURA)
BEHIND[KAUSHAD_DOOR] = (KAUSHAD_YURT, 'map %s, Interior, cell "Zainab Camp, Ashkhan\'s Yurt", local -2 98 -44, facing N'
                        % KAUSHAD_YURT)
BEHIND[KAUSHAD_OUT] = ('vf1738', 'map vf1738, Exterior, cell 9,10 (%s), local -264 -575 215, global 76766 83714 859, '
                                 'facing NE' % GRAZELANDS)
BEHIND[ZAINAB_WISE_DOOR] = (ZAINAB_WISE, 'map %s, Interior, cell "Zainab Camp, Wise Woman\'s Yurt", local -6 96 -65, '
                                         'facing N' % ZAINAB_WISE)
BEHIND[ZAINAB_WISE_OUT] = ('vf1738', 'map vf1738, Exterior, cell 9,10 (%s), local 93 -334 221, global 78195 84681 885, '
                                     'facing W' % GRAZELANDS)
# Kaushad's Nerevarine below 70 (1), goodbye; Sonummu Zabamat's counsel (the topic exquisite shoes, 3), goodbye; the
# shoes given (4), his Nerevarine at 70 and its two choices (5), goodbye (the model's INFO numbers; the master's text of
# each journal index)
ZAINAB_1 = ('Ashkhan Kaushad scoffed when I asked him to name me Zainab Nerevarine. He seemed to doubt that an outlander '
            'could ever become the Nerevarine. Maybe if I could improve his disposition towards me, he might take me more '
            'seriously.')
ZAINAB_3 = ('The Zainab wise woman, Sonummu Zabamat, says that Ashkhan secretly admires expensive outlander clothing. She '
            'says that if I bring him a pair of exquisite shoes, he might be better disposed towards me.')
ZAINAB_4 = 'I gave Ashkhan Kaushad the gift of a pair of exquisite shoes. He seemed pleased.'
ZAINAB_5 = ('I asked Kaushad, Ashkhan of the Zainab, to set me a task to prove that I am worthy to be named Nerevarine of '
            'the Zainab. A vampire named Calvario has taken refuge in nearby Nerano Ancestral Tomb. If I can kill this '
            'vampire, then I will be judged worthy to be named Nerevarine of the Zainab.')
ZAINAB_TALKS = (
    ('Nerevarine', 5301, a2_4('B3_ZainabBride', 1, ZAINAB_1)),
    (None, -1, []),
    ('Counsel', 5302, ['Event: Topic added (id: exquisite shoes)'] + a2_4('B3_ZainabBride', 3, ZAINAB_3)),
    (None, -1, []),
    ('exquisite shoes', 5303, ['Event: Item removed (id: exquisite_shoes_01, count 1, now 1)'] +
     a2_4('B3_ZainabBride', 4, ZAINAB_4)),
    ('Nerevarine', 5304, []),
    ('Nerevarine', 5305, []),
    ('Nerevarine', 5306, a2_4('B3_ZainabBride', 5, ZAINAB_5)),
    (None, -1, []),
)
TITLES.setdefault('B3_ZainabBride', 'Zainab Nerevarine')


class ZainabTaskRun(EscortRun):
    """EscortRun from outside Ald Daedroth, with no follower: the run and the swim of rung 52 back to the Ahemmusa camp,
    rung 50's run to Vos' dock, Sedyni Veran's boat to Tel Mora, Berwen's and Elegnan's Barter pages (the model's
    terms; an offer over the merchant's gold refused as the page refuses it), Tonas Telvani's boat back to Vos, the run
    to the Zainab camp over the Grazelands, Kaushad's scoff, Sonummu Zabamat's counsel, the shoes given and his task
    (ZAINAB_TALKS); kept as the named save file zainab_task."""

    def __init__(self, **kw):
        kw.setdefault('talks', ZAINAB_TALKS)
        super().__init__(**kw)


class ZainabTaskTests(unittest.TestCase):
    """Rung 53 as a waypoint entry (quests/main/from_ahemmusa_nerevarine_to_zainab_task): from the named save
    ahemmusa_nerevarine outside Ald Daedroth, back over the water to the Ahemmusa camp and on to Vos' dock, Sedyni
    Veran's boat to Tel Mora, the things no later quest reads sold to Berwen, Elegnan's three wares bought, the Madstone
    sold to her and her second shoes bought, Tonas Telvani's boat back, the run to the Zainab camp, Kaushad's scoff
    (B3_ZainabBride 1), Sonummu Zabamat's counsel (3), the shoes given (4) and his task (5), kept over zainab_task."""

    SAVED = {'map': 'vf1997',
             'journal': dict(tqh.EscortTests.SAVED['journal'], B2_AhemmusaSafe=50, B2_AhemmusaWalk=10),
             'items': dict(tqh.EscortTests.SAVED['items'], gold_001=saved_gold(ZAINAB), madstone=1)}

    def run_zainab(self, **kw):
        return ZainabTaskRun(quest=ZAINAB, total=ZAINAB_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFails = tql.LadderTests.assertFails

    def pass_line(self):
        bought = ['%s (%d %s from Elegnan for %d gold)' % (sid, n, item, sum(each))
                  for sid in ('wardrobe', 'shoesbuy') for item, n, each in stage_trades(ZAINAB, sid)]
        sold = ['%s (%d %s to %s for %d gold)' % (sid, n, item, who, sum(each))
                for sid, who in (('sale', 'Berwen'), ('madstone', 'Elegnan'))
                for item, n, each in stage_sales(ZAINAB, sid)]
        return held_by([], 'the road 21 legs, 21 without a teleport; services used: boatmora (Travel to Tel Mora, %d '
                           'gold), boatvos (Travel to Vos, %d gold); purchases played: %s; sales played: %s'
                       % (stage_fare(ZAINAB, 'boatmora'), stage_fare(ZAINAB, 'boatvos'), ', '.join(bought),
                          ', '.join(sold)))

    def test_the_waypoint_starts_from_the_named_file_rung_52_leaves(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(ZAINAB)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'ahemmusa_nerevarine', 'from': NEREVARINE,
                                                'file': True})
        self.assertEqual(e['header']['saves'], ['zainab_task'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ZAINAB + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[ZAINAB]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), ZAINAB_STEPS)
        kept52 = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ahemmusa_nerevarine.awdbg')
                  if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_ahemmusa_nerevarine.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the start reads what rung 52 keeps (its 50 read there by dbg quest), the Zainab not yet asked, the things the
        # rung sells carried and no clothes yet
        self.assertEqual(start - kept52, {
            'assert journal B2_AhemmusaSafe = 50', 'assert journal B3_ZainabBride = 0',
            'assert item sc_ondusisunhinging = 4', 'assert item bk_progressoftruth = 1',
            'assert item exquisite_shoes_01 = 0', 'assert item exquisite_shirt_01 = 0',
            'assert item exquisite_skirt_01 = 0'})
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_zainab_task.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # (the other things sold are read by their stages' done lines: one macro call holds one part of 64 steps)
        self.assertEqual(again ^ kept52, {
            'assert map vf1997', 'assert map %s' % KAUSHAD_YURT, 'assert item p_invisibility_s = 0',
            'assert item misc_goblet_dagoth = 1', 'assert item hortatorring = 1', 'assert item madstone = 1',
            'assert item madstone = 0', 'assert item exquisite_shirt_01 = 1', 'assert item exquisite_skirt_01 = 1',
            'assert item exquisite_shoes_01 = 1'})
        # what the later rungs need kept: the Teeth (sold in rung 55), the Shadow Shield, the Moon-and-Star
        for item in ('teeth', 'shadow_shield', 'moon_and_star'):
            self.assertIn('assert item %s = 1' % item, again)
        texts = [t for _, t in steps]
        self.assertEqual([t.split()[3] for t in texts if t.startswith('dbg barter sell')], [
            'sc_ondusisunhinging', 'bk_progressoftruth', 'misc_goblet_dagoth', 'hortatorring', 'madstone'])
        # the two boats by the shipmasters' Travel rows, each Barter page closed by its goodbye, Kaushad's and Sonummu
        # Zabamat's rows; no item given, journal set, lock opened, kill, persuasion, disposition, cast or teleport
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['service:travel', 'goodbye', 'goodbye', 'goodbye', 'goodbye', 'service:travel',
                                 'topic:nerevarine', 'goodbye', 'topic:counsel', 'goodbye', 'topic:exquisite_shoes',
                                 'topic:nerevarine', 'choice:2', 'choice:1', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(('waitfor line "killed, ', 'assert journal ')) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg magic'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'dbg rest', 'set gamehour', 'addtopic',
                                                            'dbg topic', 'dbg unlock', 'dbg doorlocks', 'dbg god',
                                                            'dbg vanish', 'aw_placed aim', 'dbg aim', 'positioncell',
                                                            'dbg fly', 'dbg travel walk', 'dbg inventory use',
                                                            'dbg consume'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()
                          or '->moddisposition' in t.lower() or '->setdisposition' in t.lower() or 'persuade:' in t])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot and by the run key but for the two paid boats; the purse read from the console at the rung's start, at
        # each boat and before its save (QUEST-LADDER-BRIBES-NOT-IN-LEDGER-75); the three sales and buys in their order
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount', 'dbg barter '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'player->getitemcount gold_001',
            'dbg goto ref %d run path' % KRESH_SHRINE, 'dbg goto ref %d run path' % KRESH_ISLE,
            'dbg goto ref %d run path' % AHEMMUSA_WISE_DOOR, 'dbg goto ref %d run path' % VOS_SIGN,
            'dbg goto ref %d run path' % SEDYNI_REF,
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % SEDYNI_REF, 'dbg travel ride tel mora',
            'waitfor map vf2141 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref %d walk path' % BERWEN_DOOR, 'dbg interact ref %d walk path' % BERWEN_DOOR,
            'waitfor map %s timeout 300' % BERWEN_SHOP,
            'dbg interact ref %d walk path' % BERWEN_REF, 'dbg barter status',
            'dbg barter sell sc_ondusisunhinging 4', 'dbg barter sell bk_progressoftruth 1',
            'dbg barter sell misc_goblet_dagoth 1', 'dbg barter sell hortatorring 1', 'player->getitemcount gold_001',
            'dbg goto ref %d walk path' % BERWEN_OUT, 'dbg interact ref %d walk path' % BERWEN_OUT,
            'waitfor map vf2141 timeout 300',
            'dbg goto ref %d walk path' % ELEGNAN_DOOR, 'dbg interact ref %d walk path' % ELEGNAN_DOOR,
            'waitfor map %s timeout 300' % ELEGNAN_SHOP,
            'dbg interact ref %d walk path' % ELEGNAN_REF, 'dbg barter status', 'dbg barter buy exquisite_shirt_01 1',
            'dbg barter buy exquisite_skirt_01 1', 'dbg barter buy exquisite_shoes_01 1',
            'dbg interact ref %d walk path' % ELEGNAN_REF, 'dbg barter status', 'dbg barter sell madstone 1',
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % ELEGNAN_REF, 'dbg barter status', 'dbg barter buy exquisite_shoes_01 1',
            'dbg goto ref %d walk path' % ELEGNAN_OUT, 'dbg interact ref %d walk path' % ELEGNAN_OUT,
            'waitfor map vf2141 timeout 300', 'dbg goto ref %d run path' % TONAS_REF,
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % TONAS_REF, 'dbg travel ride vos',
            'waitfor map vf2052 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref %d run path' % VOS_SIGN, 'dbg goto ref %d run path' % WICKWHEAT,
            'dbg goto ref %d run path' % KAUSHAD_DOOR, 'dbg goto ref %d walk path' % KAUSHAD_DOOR,
            'dbg interact ref %d walk path' % KAUSHAD_DOOR, 'waitfor map %s timeout 300' % KAUSHAD_YURT,
            'dbg goto ref %d walk path' % KAUSHAD_REF, 'dbg interact ref %d walk path' % KAUSHAD_REF,
            'dbg goto ref %d walk path' % KAUSHAD_OUT, 'dbg interact ref %d walk path' % KAUSHAD_OUT,
            'waitfor map vf1738 timeout 300',
            'dbg goto ref %d walk path' % ZAINAB_WISE_DOOR, 'dbg interact ref %d walk path' % ZAINAB_WISE_DOOR,
            'waitfor map %s timeout 300' % ZAINAB_WISE,
            'dbg goto ref %d walk path' % SONUMMU_REF, 'dbg interact ref %d walk path' % SONUMMU_REF,
            'dbg goto ref %d walk path' % ZAINAB_WISE_OUT, 'dbg interact ref %d walk path' % ZAINAB_WISE_OUT,
            'waitfor map vf1738 timeout 300',
            'dbg goto ref %d walk path' % KAUSHAD_DOOR, 'dbg interact ref %d walk path' % KAUSHAD_DOOR,
            'waitfor map %s timeout 300' % KAUSHAD_YURT,
            'dbg goto ref %d walk path' % KAUSHAD_REF, 'dbg interact ref %d walk path' % KAUSHAD_REF,
            'player->getitemcount gold_001'])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (KRESH_SHRINE, KRESH_ISLE, AHEMMUSA_WISE_DOOR, VOS_SIGN, SEDYNI_REF, BERWEN_DOOR, ELEGNAN_DOOR,
                    TONAS_REF, WICKWHEAT, KAUSHAD_DOOR, ZAINAB_WISE_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (BERWEN_REF, BERWEN_OUT, ELEGNAN_REF, ELEGNAN_OUT, KAUSHAD_REF, KAUSHAD_OUT, SONUMMU_REF,
                    ZAINAB_WISE_OUT):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[ZAINAB]['stages'] if s['kind'] == 'road'], [1] * 7)
        # each boat segment keeps this rung's own log (both shared with rung 50)
        calls = [t for _, t in script_lines(ROOT / 'tests' / 'macros' / (ZAINAB + '.awdbg'))]
        self.assertIn('call quests/main/seg_boat_sedyni_to_tel_mora r53-boatmora', calls)
        self.assertIn('call quests/main/seg_boat_tonas_to_vos r53-boatvos', calls)
        self.assertIn('dbg logtofile r53-boatmora', texts)

    def test_the_sales_are_what_the_run_carries_and_each_within_the_merchants_gold(self):
        # what the run carries as rung 52 leaves it, sold at the offered price; the checks after each sale are the
        # ledger's purse; Berwen's 600 covers her five, and Elegnan's 300 covers the Madstone only with the price of the
        # three wares bought from her first
        for sid in ('sale', 'madstone'):
            for item, n in ql_stage(ZAINAB, sid)['wares']:
                self.assertEqual(self.SAVED['items'].get(item, 0), n, item)
        # after each sale: the ledger's figure echoed, the console's purse read, and a check that is the floor the next
        # purchases need (GOLD_FLOORS: Elegnan's three wares, then the second shoes and the boat back)
        self.assertIn(ZAINAB, GOLD_FLOORS)
        self.assertEqual([gold_floor(ZAINAB, sid) for sid in ('sale', 'madstone')], [
            sum(sum(each) for _, _, each in stage_trades(ZAINAB, 'wardrobe')),
            sum(sum(each) for _, _, each in stage_trades(ZAINAB, 'shoesbuy')) + stage_fare(ZAINAB, 'boatvos')])
        for seg, sid in (('seg_sell_berwen_tokens', 'sale'), ('seg_sell_elegnan_madstone', 'madstone')):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            check = 'waitfor item gold_001 >= %d timeout 10' % gold_floor(ZAINAB, sid)
            self.assertIn(check, lines)
            said = [t for t in lines if t.startswith('echo the gold ledger carries ')]
            self.assertEqual(len(said), 1)
            self.assertTrue(said[0].startswith('echo the gold ledger carries %d gold here, and ' % ledger_points(ZAINAB)[
                (ZAINAB, sid)]), said)
            self.assertTrue(said[0].endswith(', take %d' % gold_floor(ZAINAB, sid)), said)
            self.assertEqual(lines[lines.index(said[0]) + 1:lines.index(check) + 1],
                             ['player->getitemcount gold_001', check])
        berwen = sum(sum(each) for _, _, each in stage_sales(ZAINAB, 'sale'))
        self.assertLessEqual(berwen, MERCHANT_GOLD['berwen'])
        wardrobe = sum(sum(each) for _, _, each in stage_trades(ZAINAB, 'wardrobe'))
        madstone = sum(sum(each) for _, _, each in stage_sales(ZAINAB, 'madstone'))
        self.assertGreater(madstone, MERCHANT_GOLD['elegnan'])
        self.assertLessEqual(madstone, MERCHANT_GOLD['elegnan'] + wardrobe)
        # the first conversation buys three wares, not four: with the second shoes in it as well, the purse would have to
        # carry them before the Madstone's gold
        order = [s['id'] for s in ql.QUESTS[ZAINAB]['stages']]
        self.assertLess(order.index('wardrobe'), order.index('madstone'))
        self.assertLess(order.index('madstone'), order.index('shoesbuy'))

    def test_the_plan_holds_for_any_total_rung_51s_bribes_took(self):
        # the ledger counts the model's five successful bribes (50 gold); the game's rolls decide them, and the try loop
        # pays only while the purse holds the row's 10: at most what rung 51 started with, to the tens (150 of 155). Each
        # purse of rung 53 stays at or above nothing with that much more taken.
        paid = BRIBES_PAID[(SAFE, 'hlireni')] * ql.BRIBE['persuade:bribe10']
        most = (saved_gold(SAFE) // 10) * 10
        rows = dict(ledger(ZAINAB))[ZAINAB]
        self.assertEqual(rows[0][3] + 1, saved_gold(SAFE) - paid)   # its first row is the boat's fare of 1
        self.assertGreaterEqual(min(purse for _, _, _, purse in rows) - (most - paid), 0, rows)
        # and each floor check holds with that much more taken: the purse there pays what the rung buys next
        points = ledger_points(ZAINAB)
        for sid in ('sale', 'madstone'):
            self.assertGreaterEqual(points[(ZAINAB, sid)] - (most - paid), gold_floor(ZAINAB, sid), sid)
        # the ledger's figures echoed at the start and the end beside the console's reads
        for seg, purse in (('seg_from_ahemmusa_nerevarine', saved_gold(ZAINAB)), ('seg_kept_zainab_task', rows[-1][3])):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            said = [t for t in lines if t.startswith('echo the gold ledger carries ')]
            self.assertEqual(len(said), 1, seg)
            self.assertTrue(said[0].startswith('echo the gold ledger carries %d gold at the rung\'s ' % purse), said)
            self.assertEqual(lines[lines.index(said[0]) + 1], 'player->getitemcount gold_001')

    def test_the_rung_passes_with_the_sales_the_clothes_and_kaushads_task(self):
        lines = self.run_zainab()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], [
            'reached', 'reached', 'reached', 'reached', 'reached', 'door used', 'door used', 'door used', 'door used',
            'reached', 'reached', 'reached', 'reached', 'door used', 'reached', 'door used', 'door used', 'reached',
            'door used', 'door used', 'reached'])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage, rung in (('scoff', 7), ('counsel', 6), ('shoes', 6), ('task', 7), ('taskkept', 9)):
            self.assertIn((stage, rung), rungs)
        ups = [int(x.split()[-1].rstrip(')')) for x in lines
               if x.startswith('Event: Journal updated (id: B3_ZainabBride')]
        self.assertEqual(ups, [1, 3, 4, 5])
        # the purse read at the start, before and after each boat, after each sale and at the end: the ledger's rows
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse = self.SAVED['items']['gold_001']
        there, back = stage_fare(ZAINAB, 'boatmora'), stage_fare(ZAINAB, 'boatvos')
        rows = dict(ledger(ZAINAB))[ZAINAB]
        points = ledger_points(ZAINAB)
        self.assertEqual(gold, [purse, purse, purse - there, points[(ZAINAB, 'sale')], points[(ZAINAB, 'madstone')],
                                rows[-1][3] + back, rows[-1][3], rows[-1][3]])

    def test_a_sale_the_merchant_cannot_pay_is_refused_and_stops_the_rung(self):
        # Elegnan's gold short of her offer for the Madstone (her record's gold lower): the page refuses it, no done
        # line, the run stops at that stage; the ledger refuses the same sale by name
        with mock.patch.dict(MERCHANT_GOLD, {'elegnan': 100}):
            lines = self.run_zainab()
            with self.assertRaisesRegex(ValueError, r'stage madstone: elegnan offers \d+ for madstone \(1 of 1\), and '
                                                    r'holds \d+: the page refuses it, the merchant cannot pay'):
                ledger(ZAINAB)
        self.assertTrue([x for x in lines if x.startswith('barter: sell: REFUSED: merchant cannot pay: madstone ')])
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage madstone, '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person tonas telvani')])

    def test_kaushad_at_70_before_the_shoes_fails_the_scoff(self):
        # his first answer the 70 one (no scoff, no journal): the stage fails for its journal, never goes on
        talks = (('Nerevarine', 5304, []),) + ZAINAB_TALKS[1:]
        self.assertFails(self.run_zainab(talks=talks), 7, 'scoff', 'step failed: waitfor journal B3_ZainabBride = 1')

    def test_the_shoes_not_taken_fail_rung_6(self):
        talks = ZAINAB_TALKS[:4] + (('exquisite shoes', 5303, a2_4('B3_ZainabBride', 4, ZAINAB_4)),) + ZAINAB_TALKS[5:]
        lines = self.run_zainab(talks=talks)
        v, line = judge(lines)
        self.assertIn('(stage shoes', line, '\n'.join(v.lines()))

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_zainab()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/zainab_task.aws',
            'dbg loadgame: loading file saves/files/zainab_task.aws', 'Game restored: Hors.'])


BRIDE_STEPS = 583   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 54's places (Morrowind.esm; the maps the dev7 build's world manifest, world doors and room table give): the
# wickwheat in the Grazelands on the way north (cell 9,12), Nerano Ancestral Tomb's door (cell 8,14; to -653.3 725.1
# -106.7 in the tomb) and the tomb's door out (to 72480.2 117491.8 884.4, local 712 -323 238 in cell 8,14), the
# vampire Calvario on his platform; the open world's locals the global less the cell's centre, over 4, the tomb's the
# master over 4 (no recentre)
NERANO = 'ri8f655b76e0'
ROOMS[NERANO] = 'Nerano Ancestral Tomb'
NERANO_WHEAT, NERANO_DOOR, NERANO_OUT, CALVARIO_REF = 107274, 466149, 172765, 408181
PLACES[NERANO_WHEAT] = ('container', 'flora_wickwheat_01', 'vf1758', '9,12', GRAZELANDS, '-907 -387 261',
                        '74195 100853 1046')
PLACES[NERANO_DOOR] = ('door', 'ex_velothi_loaddoor_01', 'vf1622', '8,14', GRAZELANDS, '756 -324 218',
                       '72654 117488 873')
PLACES[NERANO_OUT] = ('door', 'in_velothismall_ndoor_01', NERANO, None, None, '-681 760 -144', None)
PLACES[CALVARIO_REF] = ('person', 'calvario', NERANO, None, None, '-304 299 -170', None)
BEHIND[NERANO_DOOR] = (NERANO, 'map %s, Interior, cell "Nerano Ancestral Tomb", local -653 725 -107, facing SE' % NERANO)
BEHIND[NERANO_OUT] = ('vf1622', 'map vf1622, Exterior, cell 8,14 (%s), local 712 -323 238, global 72480 117492 884, '
                                'facing W' % GRAZELANDS)
# The tomb's three hinged doors on its path grid's route (PGRD "Nerano Ancestral Tomb": one part of 12 points, the
# doors between points 5 and 4, 3 and 2, 9 and 10), in_velothismall_ndoor_01, closed as the master places them: each
# hinge (the placement, map units the master's over four), the master's yaw, the point the forward key walks to before
# it (out of the leaf's swing) and past it. The leaf read from the door model (tools/prepare_scenery.model_geometry over
# the master's NIF: X 0 to 8.7, Y -128.4 to 0): 128 long from the hinge along the model's -Y and 8.7 thick along its +X,
# turned by the master's yaw clockwise seen from above (a yaw of 90 runs it west, as Andrano Ancestral Tomb's measured
# leaves of the same model, TOMB_LEAVES); opening turns it a quarter turn further clockwise (TOMB_HINGES)
NERANO_HINGES = {349283: (NERANO, '-632 525 -208', (-648, 573), (-648, 510)),
                 349360: (NERANO, '-632 393 -208', (-648, 441), (-650, 366)),
                 349284: (NERANO, '-551 280 -208', (-570, 296), (-488, 295))}
NERANO_YAW = {349283: 90, 349360: 90, 349284: 180}
VELOTHI_LEAF = (128.4 / 4, 8.7 / 4)   # the leaf's length and thickness, map units
for _ref, (_room, _at, _near, _far) in NERANO_HINGES.items():
    PLACES[_ref] = ('door', 'in_velothismall_ndoor_01', _room, None, None, _at, None)


def leaf_way(yaw):
    """The unit direction (map X, Y) of the model's -Y (the leaf from its hinge) turned by YAW degrees clockwise seen
    from above, and of its +X (the leaf's thickness)."""
    a = math.radians(yaw)
    return (-math.sin(a), -math.cos(a)), (math.cos(a), -math.sin(a))


def box_points(at, step=0.5):
    """Points over the player's box at AT (map X Y; TOMB_PLAYER, half its size each way), STEP apart."""
    hx, hy = TOMB_PLAYER
    nx, ny = int(2 * hx / step) + 1, int(2 * hy / step) + 1
    return [(at[0] - hx + 2 * hx * i / (nx - 1), at[1] - hy + 2 * hy * j / (ny - 1)) for i in range(nx) for j in range(ny)]


def in_nerano_swing(ref, at):
    """True when the player's box at AT meets the quarter circle REF's leaf sweeps as it opens: from its closed way to
    a quarter turn clockwise, within the leaf's length of the hinge."""
    hx, hy = (float(v) for v in NERANO_HINGES[ref][1].split()[:2])
    shut, _ = leaf_way(NERANO_YAW[ref])
    opened, _ = leaf_way(NERANO_YAW[ref] + 90)
    for x, y in box_points(at):
        dx, dy = x - hx, y - hy
        if dx * dx + dy * dy < VELOTHI_LEAF[0] ** 2 and dx * shut[0] + dy * shut[1] >= 0 and \
                dx * opened[0] + dy * opened[1] >= 0:
            return True
    return False


# Kaushad's Nerevarine with Calvario dead and its Continue (22, then the lower 20 in the same answer), goodbye; Sonummu
# Zabamat's counsel at 22 (25), goodbye (the model's INFO numbers; the master's text of each journal index)
ZAINAB_20 = ('Since Calvario is dead, Ashkhan Kaushad says he will call me Nerevarine, but not until all the traditional '
             'rites and customs have been observed. It is customary to offer the Ashkhan a generous gift as a mark of '
             'respect. Ashkhan Kaushad has done me the great favor of naming the gift he wishes to receive -- a '
             'high-born Telvanni bride -- \'a pretty one, plump, with big hips to bring me many sons.\'')
ZAINAB_22 = ('I asked Ashkhan Kaushad where I might find him a high-born Telvanni bride. He said I should visit high-born '
             'Telvanni lords and inform each that Ashkhan Kaushad of the Lordly Zainab will do them the honor of making '
             'one of their daughters his bride. He trusts me to choose the finest among those offered. The Ashkhan told '
             'me to take counsel with his wise woman, Sonummu Zabamat, who knows his mind well in such matters.')
ZAINAB_25 = ('Sonummu Zabamat says no high-born Telvanni would consider wedding an Ashlander. But she has a cunning plan. I '
             'must go to Savile Imayn, slavemistress of the Festival Slave Market in Tel Aruhn, and tell her I need a '
             'pretty Dunmer slave. Savile Imayn will tell me how to dress the slave like a high-born Telvanni lady. Then '
             'I must escort the pretty slave to Zainab camp and present her to Ashkhan Kaushad as a high-born Telvanni '
             'bride.')
BRIDE_TALKS = (
    ('Nerevarine', 5401, []),
    ('Nerevarine', 5402, a2_4('B3_ZainabBride', 22, ZAINAB_22) + a2_4('B3_ZainabBride', 20, ZAINAB_20)),
    (None, -1, []),
    ('Counsel', 5403, a2_4('B3_ZainabBride', 25, ZAINAB_25)),
    (None, -1, []),
)
CALVARIO_FOUGHT = ('dbg fightallhostiles: enemy 1: Calvario (reference %d, calvario), 310 units away' % CALVARIO_REF)
TOMB_UNDEAD = 'dbg fightallhostiles: enemy 1: Greater Bonewalker (reference 472794, bonewalker_greater), 220 units away'


class BrideRun(ZainabTaskRun):
    """ZainabTaskRun from Kaushad's yurt: the run north over the Grazelands to Nerano Ancestral Tomb; its three hinged
    doors (NERANO_HINGES) walked to over the grid, opened with the use key (OPEN_DOORS: one already open, its first use
    closing it; SHUT: one the use does not open) and walked through with the forward key, a door not crossed blocking
    the walk to what lies past it (NEEDS); the undead met at a door's walks on their first try (HOSTILE, by the door's
    reference) fought; Calvario, who attacks on sight once the third door is crossed and he is walked to: dbg
    fightallhostiles engages him (CALVARIO_FOUGHT False: only the ancestor ghost) and he is read dead after it
    (CALVARIO_DIES False: alive), killed by CALVARIO_KILLER (quest_ladder_data.died); his body read by the console, the
    Vampire Dust his script's OnDeath adds (CALVARIO_DUST False: none); the player's health read by the console; the
    walk back through the open doors; Kaushad's answer with Calvario dead, its two journal lines (the kept index only
    rises: aw_mwhost.c host_journal_set), Sonummu Zabamat's counsel; kept as the named save file zainab_bride_asked."""

    HINGES = NERANO_HINGES
    NEEDS = {349360: 349283, 349284: 349360, CALVARIO_REF: 349284}

    def __init__(self, calvario_fought=True, calvario_dies=True, stuck=(), caught=False, cures=True,
                 calvario_killer='player', calvario_dust=True, **kw):
        self.calvario_killer, self.calvario_dust = calvario_killer, calvario_dust
        kw.setdefault('talks', BRIDE_TALKS)
        kw['hostile'] = tuple(kw.get('hostile', ())) + (CALVARIO_REF,)   # he attacks on sight (Fight 90)
        super().__init__(**kw)
        # the hinged doors the use does not open (ShieldRun's shut: the later runs' own shut flags, TrialsRun's and
        # BeroRun's, take that word, so it is given here as STUCK)
        self.shut = set(stuck)
        self.calvario_fought, self.calvario_dies, self.calvario_dead = calvario_fought, calvario_dies, False
        # CAUGHT: one of his blows passed his Berne blood on (aw_mwhost.c disease_contact); CURES False: the drink
        # leaves it
        self.caught, self.cures, self.diseased = caught, cures, False

    def events(self, out):
        kept = dict(self.game['journal'])
        super().events(out)
        for quest, index in kept.items():   # an entry below the kept index is dated, the index kept
            if self.game['journal'].get(quest, 0) < index:
                self.game['journal'][quest] = index

    def command(self, text, n):
        g = self.game
        m = re.match(r'^dbg interact ref (\d+) walk path$', text)
        if m and int(m.group(1)) in self.HINGES:
            return [x.replace('in_strong_vaultdoor00', 'in_velothismall_ndoor_01') for x in super().command(text, n)]
        m = re.match(r'^player->getitemcount (\S+)$', text)
        if m:   # aw_mwhost.c, the console's form "getitemcount ID -> N"
            return ['getitemcount %s -> %d' % (m.group(1), g['items'].get(m.group(1), 0))]
        if text == 'calvario->getitemcount ingred_vampire_dust_01':   # his record's things (aw_mwhost.c host_item)
            return ['getitemcount ingred_vampire_dust_01 -> %d' % (self.calvario_dead and self.calvario_dust)]
        if text == 'player->gethealth':   # aw_mwconsole.c, the console's form
            return ['gethealth -> 96']
        if text == 'player->getspell "vampire blood berne"':   # aw_mwhost.c console_function getspell
            return ['getspell -> %d' % self.diseased]
        if text == 'player->getcommondisease':   # aw_mwhost.c console_function: 1 with any type 3 spell
            return ['getcommondisease -> %d' % self.diseased]
        if text == 'aw_inventory use "p_cure_common_s"':   # the drink (aw_alchemy.c), its Cure Common Disease
            have = g['items'].get('p_cure_common_s', 0)
            if have < 1:
                return ['Diagnostic use refused: not carried.']
            g['items']['p_cure_common_s'] = have - 1
            self.diseased = self.diseased and not self.cures
            return ['DIAGNOSTIC use p_cure_common_s: done.',
                    'Event: Item removed (id: p_cure_common_s, count 1, now %d)' % (have - 1)]
        if text.startswith('dbg goto ref %d ' % CALVARIO_REF):
            out = super().command(text, n)
            g['hostile'] = not self.calvario_dead
            return out
        if text.startswith('dbg fightallhostiles') and g['map'] == NERANO and g.get('hostile'):
            g['hostile'] = False
            if 349284 in self.crossed and not self.calvario_dead:
                self.calvario_dead = self.calvario_dies
                enemy = CALVARIO_FOUGHT if self.calvario_fought else \
                    'dbg fightallhostiles: enemy 1: Ancestor Ghost (reference 472797, ancestor_ghost), 400 units away'
                caught = []
                if self.caught:   # the game's notice (sMagicContractDisease): a timed notice, no box (aw_msgbox.c)
                    self.diseased = True
                    caught = ['Event: Message box notice (by the engine; no buttons, a timed notice; at map %s, '
                              'Interior, cell "Nerano Ancestral Tomb", local -300 298 -170, facing E 090 P:0; text: You '
                              'have contracted Porphyric Hemophilia)' % NERANO]
                dead = died('calvario', CALVARIO_REF, self.calvario_killer) if self.calvario_dead else []
                return [enemy] + caught + dead + [
                    'dbg fightallhostiles: OK: all enemies down after 48.0 s: 1 enemy, 1 killed, 0 failed: 31 swings, 22 '
                    'hits, 9 misses, 142 health dealt, 58 taken, 0 blocked, 1 heals; once']
            return [TOMB_UNDEAD, 'dbg fightallhostiles: OK: all enemies down after 21.0 s: 1 enemy, 1 killed, 0 failed: 14 '
                                 'swings, 10 hits, 4 misses, 100 health dealt, 22 taken, 1 blocked, 0 heals; once']
        if text == 'dbg pos' and g['map'] == NERANO:
            return ['dbg pos: map %s, Interior, local -310 298 -170, facing E 090 P:0' % NERANO]
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' timeout [0-9.]+$', '', cond)
        if c in ('dead "calvario"', 'alive "calvario"'):
            seen = 'calvario: %s' % ('dead (dead count 1)' if self.calvario_dead else 'alive (dead count 0)')
            return self.calvario_dead == c.startswith('dead '), seen
        return super().condition(cond, out)


class BrideTests(unittest.TestCase):
    """Rung 54 as a waypoint entry (quests/main/from_zainab_task_to_zainab_bride_asked): from the named save zainab_task
    in Kaushad's yurt, a run north to Nerano Ancestral Tomb, two of its hinged doors crossed with their undead fought,
    the third crossed and the vampire Calvario fought to his death, the way back through the open doors and south to
    the camp, Kaushad told (B3_ZainabBride 22, its entry 20 dated), Sonummu Zabamat's counsel (25), kept over
    zainab_bride_asked."""

    SAVED = {'map': KAUSHAD_YURT,
             'journal': dict(ZainabTaskTests.SAVED['journal'], B3_ZainabBride=5),
             'items': dict(ZainabTaskTests.SAVED['items'], gold_001=saved_gold(BRIDE), madstone=0, misc_goblet_dagoth=0,
                           hortatorring=0, sc_ondusisunhinging=0, bk_progressoftruth=0, exquisite_shirt_01=1,
                           exquisite_skirt_01=1, exquisite_shoes_01=1)}
    PASS = held_by([], 'the road 14 legs, 14 without a teleport; fights played: calvario (1 of 1 foes fought); not '
                       'needed: curebuy (only on a common disease read after Calvario\'s fight, not read), cure (only on a '
                       'common disease read after Calvario\'s fight, not read)')

    @staticmethod
    def cure_price():
        return paid('sonummu zabamat', 'p_cure_common_s', 1, BRIDE)

    def run_bride(self, **kw):
        return BrideRun(quest=BRIDE, total=BRIDE_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = tqp.MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_from_the_named_file_rung_53_leaves(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(BRIDE)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'zainab_task', 'from': ZAINAB, 'file': True})
        self.assertEqual(e['header']['saves'], ['zainab_bride_asked'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (BRIDE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[BRIDE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), BRIDE_STEPS)
        kept53 = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_zainab_task.awdbg')
                  if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_zainab_task.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the start reads what rung 53 keeps (its 5 read there by dbg quest)
        self.assertEqual(start - kept53, {'assert journal B3_ZainabBride = 5'})
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_zainab_bride_asked.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept53, {'assert map %s' % KAUSHAD_YURT, 'assert map %s' % ZAINAB_WISE,
                                          'assert journal B3_ZainabKill = 0', 'assert item madstone = 0'})
        # what the later rungs need kept: the bride's clothes and the Teeth (rung 55), the Shadow Shield, the Moon-and-Star
        for item in ('exquisite_shirt_01', 'exquisite_skirt_01', 'exquisite_shoes_01', 'teeth', 'shadow_shield',
                     'moon_and_star'):
            self.assertIn('assert item %s = 1' % item, again)
        texts = [t for _, t in steps]
        # Kaushad's and Sonummu Zabamat's rows only; no item given, journal set, lock opened, persuasion, disposition,
        # cast, purchase or teleport; the fights by the player's keys (dbg fightallhostiles), never dbg npcattack
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['topic:nerevarine', 'choice:1', 'goodbye', 'topic:counsel', 'goodbye', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(('waitfor line "killed, ', 'assert journal ')) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg magic'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'dbg rest', 'set gamehour', 'addtopic',
                                                            'dbg topic', 'dbg unlock', 'dbg doorlocks', 'dbg god',
                                                            'dbg vanish', 'aw_placed aim', 'dbg aim', 'positioncell',
                                                            'dbg fly', 'dbg travel', 'dbg consume', 'dbg npcloot'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()
                          or '->moddisposition' in t.lower() or '->setdisposition' in t.lower() or 'persuade:' in t])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot and by the run key: each hinged door walked to, opened and walked through, Calvario walked to, the
        # way back through the open doors; the purse read at the start and the end, the potions at the start
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg view walk ',
                                                 'player->getitemcount'))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        crossing = lambda ref: ['dbg goto ref %d walk path' % ref, 'dbg interact ref %d walk path' % ref,
                                'dbg view walk %d %d' % NERANO_HINGES[ref][2], 'dbg view walk %d %d' % NERANO_HINGES[ref][3]]
        self.assertEqual(way, [
            'player->getitemcount gold_001', 'player->getitemcount p_restore_health_s',
            'dbg goto ref %d walk path' % KAUSHAD_OUT, 'dbg interact ref %d walk path' % KAUSHAD_OUT,
            'waitfor map vf1738 timeout 300',
            'dbg goto ref %d run path' % NERANO_WHEAT, 'dbg goto ref %d run path' % NERANO_DOOR,
            'dbg goto ref %d walk path' % NERANO_DOOR, 'dbg interact ref %d walk path' % NERANO_DOOR,
            'waitfor map %s timeout 300' % NERANO] + crossing(349283) + crossing(349360) + crossing(349284) + [
            'dbg goto ref %d walk path' % CALVARIO_REF,
            'dbg goto ref %d walk path' % NERANO_OUT, 'dbg interact ref %d walk path' % NERANO_OUT,
            'waitfor map vf1622 timeout 300',
            'dbg goto ref %d run path' % NERANO_WHEAT, 'dbg goto ref %d run path' % KAUSHAD_DOOR,
            'dbg goto ref %d walk path' % KAUSHAD_DOOR, 'dbg interact ref %d walk path' % KAUSHAD_DOOR,
            'waitfor map %s timeout 300' % KAUSHAD_YURT,
            'dbg goto ref %d walk path' % KAUSHAD_REF, 'dbg interact ref %d walk path' % KAUSHAD_REF,
            'dbg goto ref %d walk path' % KAUSHAD_OUT, 'dbg interact ref %d walk path' % KAUSHAD_OUT,
            'waitfor map vf1738 timeout 300',
            'dbg goto ref %d walk path' % ZAINAB_WISE_DOOR, 'dbg interact ref %d walk path' % ZAINAB_WISE_DOOR,
            'waitfor map %s timeout 300' % ZAINAB_WISE,
            'dbg goto ref %d walk path' % SONUMMU_REF, 'dbg interact ref %d walk path' % SONUMMU_REF,
            'player->getitemcount gold_001'])
        # Calvario read dead after he is walked to and before the way back; the health read after every fight
        dead = texts.index('waitfor dead "calvario" timeout 30')
        self.assertLess(texts.index('dbg goto ref %d walk path' % CALVARIO_REF), dead)
        self.assertLess(dead, texts.index('dbg goto ref %d walk path' % NERANO_OUT))
        for seg in ('seg_fought_crossing', 'seg_calvario'):   # the tomb's fights, each followed by the health read
            own = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            fights = [i for i, t in enumerate(own) if t.startswith('waitfor line "killed, "')]
            self.assertTrue(fights, seg)
            self.assertEqual([own[i + 1] for i in fights], ['player->gethealth'] * len(fights), seg)
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (NERANO_WHEAT, NERANO_DOOR, KAUSHAD_DOOR, ZAINAB_WISE_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (KAUSHAD_REF, KAUSHAD_OUT, SONUMMU_REF, CALVARIO_REF, NERANO_OUT) + tuple(NERANO_HINGES):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[BRIDE]['stages'] if s['kind'] == 'road'], [1] * 3)
        # the one purchase, the cure, and the one drink, only after a disease is read: Sonummu Zabamat's page, her
        # potion, its use with the window's own keys
        self.assertEqual([t for t in texts if t.startswith(('dbg barter', 'dbg inventory'))], [
            'dbg barter status', 'dbg barter buy p_cure_common_s 1', 'dbg inventory use p_cure_common_s'])
        need = texts.index('if line "getcommondisease -> 1"')
        self.assertEqual(texts[need - 1], 'player->getcommondisease')
        self.assertLess(need, texts.index('dbg barter buy p_cure_common_s 1'))
        self.assertLess(texts.index('waitfor dead "calvario" timeout 30'), need)
        self.assertEqual([s['when'] for s in ql.QUESTS[BRIDE]['stages'] if s.get('when')], [ql.ZAINAB_DISEASE] * 2)
        # the gold: the ledger counts the cure as paid (the worst case), its purse at the start and the end echoed
        # beside the console's reads
        rows = dict(ledger(BRIDE))[BRIDE]
        self.assertEqual([(st, c) for st, c, _, _ in rows], [('curebuy', -self.cure_price())])
        for seg, where, purse in (('seg_from_zainab_task', 'start', saved_gold(BRIDE)),
                                  ('seg_kept_zainab_bride_asked', 'end', rows[-1][3])):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            said = [t for t in lines if t.startswith('echo the gold ledger carries ')]
            self.assertEqual(len(said), 1, seg)
            self.assertTrue(said[0].startswith('echo the gold ledger carries %d gold at the rung\'s %s' % (
                purse, where)), said)
            self.assertEqual(lines[lines.index(said[0]) + 1], 'player->getitemcount gold_001')
        self.assertFalse([t for t in texts if GOLD_CHECK.match(t)])

    def test_each_crossing_point_holds_the_players_box_out_of_the_leafs_swing(self):
        # the point before each door is on the doorway's middle line on the route's side and out of the swing (the leaf
        # turns on while the player waits there), the point past it on the far side; the open leaf lies clear of the
        # walk through the doorway and of the way back over the grid
        for ref, (room, at, near, far) in NERANO_HINGES.items():
            hx, hy = (float(v) for v in at.split()[:2])
            shut, thick = leaf_way(NERANO_YAW[ref])
            mid = (hx + shut[0] * VELOTHI_LEAF[0] / 2, hy + shut[1] * VELOTHI_LEAF[0] / 2)
            self.assertFalse(in_nerano_swing(ref, near), ref)
            self.assertTrue(in_nerano_swing(ref, (round(mid[0]), round(mid[1]))), ref)   # the doorway itself is in it
            across = (-shut[1], shut[0])   # the passage's way through the doorway
            side = lambda p: (p[0] - mid[0]) * across[0] + (p[1] - mid[1]) * across[1]
            self.assertLess(side(near) * side(far), 0, ref)   # either side of the doorway
            line = lambda p: abs((p[0] - mid[0]) * shut[0] + (p[1] - mid[1]) * shut[1])
            self.assertLessEqual(line(near), 0.5, ref)        # on its middle line
            self.assertLessEqual(line(far), 2.5, ref)          # a grid point, within the line's reach
            opened, othick = leaf_way(NERANO_YAW[ref] + 90)
            leaf = [(hx + opened[0] * a + othick[0] * b, hy + opened[1] * a + othick[1] * b)
                    for a in (k * VELOTHI_LEAF[0] / 16 for k in range(17)) for b in (0, VELOTHI_LEAF[1])]
            for k in range(21):   # the walk from the point before to the point past, the player's box along it
                p = (near[0] + (far[0] - near[0]) * k / 20, near[1] + (far[1] - near[1]) * k / 20)
                self.assertFalse([q for q in leaf if abs(q[0] - p[0]) <= TOMB_PLAYER[0]
                                  and abs(q[1] - p[1]) <= TOMB_PLAYER[1]], (ref, p))
        # the routes come from the north at the first two doors (their swings north, into the player's side: the
        # point before 48 north of the hinge) and from the west at the third (its swing east, away from him)
        self.assertGreater(NERANO_HINGES[349283][2][1], 525)
        self.assertGreater(NERANO_HINGES[349360][2][1], 393)
        self.assertLess(NERANO_HINGES[349284][2][0], -551)
        # a point 30 north of the second hinge (the reading of 2026-12-20 before this check) would hold the leaf
        self.assertTrue(in_nerano_swing(349360, (-648, 423)))
        # map units are the master's divided by four in a room not moved toward the origin
        sys.path.insert(0, str(ROOT / 'tools'))
        from town_interiors import room_offsets
        self.assertNotIn('nerano ancestral tomb', room_offsets())

    def test_the_rung_passes_with_calvario_dead_and_the_bride_named(self):
        lines = self.run_bride()
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], [
            'door used', 'reached', 'reached', 'door used', 'door opened', 'door opened',
            'door used', 'reached', 'reached', 'door used', 'reached', 'door used', 'door used', 'reached'])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage, rung in (('bride', 6), ('bride', 7), ('telaruhn', 7), ('bridekept', 9)):
            self.assertIn((stage, rung), rungs)
        said = [t for s, r, ok, t in v.report if s == 'calvario' and ok]
        self.assertTrue(said and 'fought calvario (reference 408181); all 1 read dead' in said[0], said)
        # Kaushad's answer sets 22, then the lower 20 (its entry dated), and the kept index stays 22 until Sonummu's 25
        ups = [int(x.split()[-1].rstrip(')')) for x in lines
               if x.startswith('Event: Journal updated (id: B3_ZainabBride')]
        self.assertEqual(ups, [22, 20, 25])
        quest = [x for x in lines if x.startswith('Zainab Nerevarine (B3_ZainabBride): stage ')]
        self.assertEqual(quest, ['Zainab Nerevarine (B3_ZainabBride): stage 25 now, active; 6 stages'])
        # the purse read at the start and at the end: the ledger's figure, nothing spent or earned
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        self.assertEqual(gold, [saved_gold(BRIDE)] * 2)

    def test_the_undead_met_at_a_door_are_fought_and_the_crossing_goes_on(self):
        lines = self.run_bride(hostile=(349283, 349360))
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))
        # (the model's foe comes at the use of each door: its loop of uses names the door's reference)
        self.assertEqual(len([x for x in lines if x == TOMB_UNDEAD]), 2)
        self.assertEqual(len([x for x in lines if x.startswith('gethealth -> ')]), 5)

    def test_a_hinged_door_already_open_is_used_again(self):
        v, line = judge(self.run_bride(open_doors=tuple(NERANO_HINGES)))
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))

    def test_a_hinged_door_that_does_not_open_fails_its_leg_there(self):
        # the walk past it is never reached, and nothing beyond it: the leg fails by name, never a teleport
        self.assertFails(self.run_bride(stuck=(349283,)), 2, 'tomb', 'leg 5 of 6',
                         'until line "interact: done: door opened" tries 4')
        self.assertFails(self.run_bride(stuck=(349360,)), 2, 'tomb', 'leg 6 of 6',
                         'until line "interact: done: door opened" tries 4')

    def test_the_third_door_not_opened_fails_the_fight_stage(self):
        lines = self.run_bride(stuck=(349284,))
        self.assertFailsOutside(lines, 'calvario', 'until line "interact: done: door opened" tries 4')
        self.assertFalse([x for x in lines if x == CALVARIO_FOUGHT])

    def test_calvario_not_fought_fails_the_fight(self):
        self.assertFailsOutside(self.run_bride(calvario_fought=False), 'calvario',
                                'none of the 1 foes fought (calvario 408181)')

    def test_calvario_alive_after_the_fight_fails_it(self):
        self.assertFailsOutside(self.run_bride(calvario_dies=False), 'calvario', 'step failed: waitfor dead "calvario"')

    def test_calvario_dead_by_another_hand_or_without_his_dust_fails_the_fight(self):
        """QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: his fight passes only on the engine's line of the player's own kill of
        him (dbg events death: Event: Killed by the player) by his reference, and his script's OnDeath read on his body
        (Vampire_Berne: one Vampire Dust, calvario->GetItemCount); up to v0.0.76-dev4 the dead read alone passed it."""
        texts = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_calvario.awdbg')]
        self.assertLess(texts.index('waitfor dead "calvario" timeout 30'),
                        texts.index('calvario->getitemcount ingred_vampire_dust_01'))
        other = self.run_bride(calvario_killer='other')
        self.assertIn('Event: Death (id: calvario, reference %d)' % CALVARIO_REF, other)
        self.assertFailsOutside(other, 'calvario', 'dead, but not by the player\'s own blow, shot or spell',
                                'for calvario 408181')
        dustless = self.run_bride(calvario_dust=False)
        self.assertIn('getitemcount ingred_vampire_dust_01 -> 0', dustless)
        self.assertFailsOutside(dustless, 'calvario', 'after the fight, no line for his script Vampire_Berne\'s OnDeath')
        with tempfile.TemporaryDirectory() as d:
            for name, lines in (('other', other), ('dustless', dustless)):
                log = Path(d) / ('%s.log' % name)
                log.write_text('\n'.join(lines) + '\n', encoding='utf-8')
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(ql.main([str(log)]), 1, name)
        lines = self.run_bride()
        self.assertIn('Event: Killed by the player (id: calvario, reference %d)' % CALVARIO_REF, lines)
        self.assertIn('getitemcount ingred_vampire_dust_01 -> 1', lines)
        v, line = judge(lines)
        self.assertEqual(line, self.PASS, '\n'.join(v.lines()))

    def test_a_fight_lost_stops_the_run_by_its_death_handler(self):
        lines = self.run_bride(change={('waitfor line "killed, " timeout 700', 1): {'event': 'death'}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage calvario, outside the ladder): '), '\n'.join(v.lines()))
        self.assertIn('death', line)
        self.assertFalse([x for x in lines if x.startswith('Event: Journal updated (id: B3_ZainabBride')])

    def test_the_berne_blood_caught_is_cured_at_sonummus(self):
        # one of Calvario's blows passed his Berne blood on: the read after the counsel shows it, the cure is bought on
        # Sonummu Zabamat's page and drunk with the window's keys, and the disease is read gone
        lines = self.run_bride(caught=True)
        v, line = judge(lines)
        self.assertEqual(line, held_by([], 'the road 14 legs, 14 without a teleport; fights played: calvario (1 of 1 '
                                           'foes fought); purchases played: curebuy (1 p_cure_common_s from Sonummu '
                                           'Zabamat for %d gold); items used played: cure (use 1 p_cure_common_s)'
                                       % self.cure_price()), '\n'.join(v.lines()))
        self.assertEqual([x for x in lines if x.startswith('getcommondisease -> ')], ['getcommondisease -> 1',
                                                                                       'getcommondisease -> 0'])
        self.assertIn('getspell -> 1', lines)
        self.assertTrue([x for x in lines if x.endswith('text: You have contracted Porphyric Hemophilia)')])
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        self.assertEqual(gold, [saved_gold(BRIDE), saved_gold(BRIDE) - self.cure_price()])

    def test_a_cure_that_leaves_the_disease_fails_its_stage(self):
        lines = self.run_bride(caught=True, cures=False)
        self.assertFailsOutside(lines, 'cure', 'step failed: waitfor line "getcommondisease -> 0"')

    def test_a_disease_read_and_its_cure_not_played_fails_the_run(self):
        # the need read (a line of the run), the stage passed over: the verdict refuses it, never "not needed"
        lines = [x.replace('getcommondisease -> 0', 'getcommondisease -> 1') for x in self.run_bride()]
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage curebuy, outside the ladder): the stage never '
                                        'started'), '\n'.join(v.lines()))

    def test_kaushad_without_calvario_dead_fails_the_bride(self):
        # his reproach answers instead (no Continue, no index): the stage fails at its first rung without evidence,
        # the lower index the same answer sets, and the way on is never taken
        talks = BRIDE_TALKS[:1] + (('Nerevarine', 5404, []),) + BRIDE_TALKS[2:]
        lines = self.run_bride(talks=talks)
        self.assertFails(lines, 6, 'bride', 'no Event line for B3_ZainabBride 20, set by the same answer')
        self.assertTrue([x for x in lines if ' failed in ' in x and ': waitfor journal B3_ZainabBride = 22 ' in x])
        self.assertFalse([x for x in lines if x.startswith('interact: start: person sonummu zabamat')])

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_bride()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/zainab_bride_asked.aws',
            'dbg loadgame: loading file saves/files/zainab_bride_asked.aws', 'Game restored: Hors.'])


FALURA_STEPS = 482   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 55's places (Morrowind.esm; the maps the dev7 build's world manifest, world doors and room table give): Tel
# Aruhn's Underground, its stone door above the dock's path (to 0.4 35.7 95.6 inside, facing W) and its door out by the
# slave market (to -806.3 781.4 247.7 in cell 15,5, facing E); Maren Uvaren's door (to 38 -2 76.9, facing S) and hers
# out (to -456 276 452.9, facing N); Bildren Areleth's door (to 36 -2 74.9, facing S) and hers out (to -160 736 282.9,
# facing NE); Savile Imayn, the slave pod's hinged door (ex_t_door_slavepod_01, lock 60, its key Key_SavileCageKey) and
# Falura Llervu behind it; the open world's locals the global less the cell's centre (126976 45056), over 4, the
# rooms' the master over 4 (no recentre)
UNDERGROUND, MAREN_SHOP, BILDREN_SHOP = 'ric013e2b9c4', 'ria85b7afa0d', 'rid5517fabec'
ROOMS[UNDERGROUND] = 'Tel Aruhn, Underground'
ROOMS[MAREN_SHOP] = 'Tel Aruhn, Maren Uvaren: Enchanter'
ROOMS[BILDREN_SHOP] = 'Tel Aruhn, Bildren Areleth: Apothecary'
UNDER_DOOR, UNDER_OUT, MAREN_DOOR, MAREN_REF, MAREN_OUT, BILDREN_DOOR, BILDREN_REF, BILDREN_OUT = (
    162634, 176994, 162631, 176759, 176762, 162565, 176700, 176713)
SAVILE_REF, CAGE_DOOR, FALURA_REF = 175647, 404059, 192881
PLACES[UNDER_DOOR] = ('door', 'ex_t_door_stone_large', 'vf2251', '15,5', AZURA, '-955 82 236', '123158 45383 945')
PLACES[UNDER_OUT] = ('door', 'in_t_l_door_01', UNDERGROUND, None, None, '279 -840 35', None)
PLACES[MAREN_DOOR] = ('door', 'ex_t_door_02', 'vf2251', '15,5', AZURA, '-492 268 431', '125008 46126 1723')
PLACES[MAREN_REF] = ('person', 'maren uvaren', MAREN_SHOP, None, None, '-1 8 34', None)
PLACES[MAREN_OUT] = ('door', 'in_t_housepod_door_exit', MAREN_SHOP, None, None, '86 0 32', None)
PLACES[BILDREN_DOOR] = ('door', 'ex_t_door_02', 'vf2251', '15,5', AZURA, '-188 700 261', '126223 47857 1042')
PLACES[BILDREN_REF] = ('person', 'bildren areleth', BILDREN_SHOP, None, None, '-25 -41 33', None)
PLACES[BILDREN_OUT] = ('door', 'in_t_housepod_door_exit', BILDREN_SHOP, None, None, '86 0 32', None)
PLACES[SAVILE_REF] = ('person', 'savile imayn', 'vf2251', '15,5', AZURA, '-753 760 186', '123964 48097 743')
PLACES[CAGE_DOOR] = ('door', 'ex_t_door_slavepod_01', 'vf2251', '15,5', AZURA, '-685 750 259', '124234 48057 1038')
PLACES[FALURA_REF] = ('person', 'falura llervu', 'vf2251', '15,5', AZURA, '-688 742 207', '124223 48024 828')
BEHIND[UNDER_DOOR] = (UNDERGROUND, 'map %s, Interior, cell "Tel Aruhn, Underground", local 0 36 96, facing W' % UNDERGROUND)
BEHIND[UNDER_OUT] = ('vf2251', 'map vf2251, Exterior, cell 15,5 (%s), local -806 781 248, global 123751 48182 923, '
                               'facing E' % AZURA)
BEHIND[MAREN_DOOR] = (MAREN_SHOP, 'map %s, Interior, cell "Tel Aruhn, Maren Uvaren: Enchanter", local 38 -2 77, facing S'
                      % MAREN_SHOP)
BEHIND[MAREN_OUT] = ('vf2251', 'map vf2251, Exterior, cell 15,5 (%s), local -456 276 453, global 125152 46160 1744, '
                               'facing N' % AZURA)
BEHIND[BILDREN_DOOR] = (BILDREN_SHOP, 'map %s, Interior, cell "Tel Aruhn, Bildren Areleth: Apothecary", local 36 -2 75, '
                                      'facing S' % BILDREN_SHOP)
BEHIND[BILDREN_OUT] = ('vf2251', 'map vf2251, Exterior, cell 15,5 (%s), local -160 736 283, global 126336 48000 1064, '
                                 'facing NE' % AZURA)
# Savile Imayn's something special at 25 (30), goodbye; again with the clothes (35), goodbye; with the musk and 1200:
# her price (the choices), its first row (the key, the 1200, her topic, 40), goodbye; Falura Llervu's own name and
# its Continue, her presents (45), goodbye (the model's INFO numbers; the master's text of each journal index)
ZAINAB_30 = ('I have told Savile Imayn, slavemistress of the Festival Slave Market, of my plan to pose a slave as a '
             'high-born Telvanni bride to marry the Zainab Ashkhan. She says she has a perfect slave for the part, named '
             'Falura Llervu, but first Savile Imayn wants me to bring her an exquisite shirt, an exquisite skirt, and '
             'exquisite shoes to dress the slave in. I can see this is going to be very expensive.')
ZAINAB_35 = ('I have obtained an exquisite shirt, an exquisite skirt, and exquisite shoes to dress the slave Falura '
             'Llervu in. Savile Imayn needs time to coach Falura Llervu to play her part, and in the meantime she told me '
             'to go get some Telvanni Bug Musk perfume to make Falura Llervu completely irresistible.')
ZAINAB_40 = ('I have brought the Telvanni Bug Musk perfume to Savile Imayn, and I have purchased Falura Llervu. Savile '
             'Imayn gave me the key to Falura Llervu\'s cage. When I\'m ready, I should speak to Falura Llervu, give her '
             'the exquisite shirt, exquisite skirt, exquisite shoes, and Telvanni Bug Musk, and tell her to follow me to '
             'Zainab camp to meet her future husband, Ashkhan Kaushad.')
ZAINAB_45 = ('I spoke to Falura Llervu and gave her the perfume and exquisite clothes. She says she is very pleased with '
             'her clothes and her perfume, and is happy to escape slavery. She says she is a little anxious about '
             'marrying an Ashlander, even an Ashlander chief, but anything is better than being a slave, and she is '
             'tough, clever woman determined to make the best of her situation.')
FALURA_PRICE = ['Event: Item added (id: key_savilecagekey, count 1, now 1)',
                'Event: Item removed (id: gold_001, count 1200, now 0)', 'Event: Topic added (id: falura llervu)']
FALURA_GIFTS = ['Event: Item removed (id: %s, count 1, now 0)' % i
                for i in ('exquisite_shirt_01', 'exquisite_skirt_01', 'exquisite_shoes_01', 'potion_t_bug_musk_01')]
FALURA_TALKS = (
    ('something special', 5501, a2_4('B3_ZainabBride', 30, ZAINAB_30)),
    (None, -1, []),
    ('something special', 5502, a2_4('B3_ZainabBride', 35, ZAINAB_35)),
    (None, -1, []),
    ('something special', 5503, []),
    ('something special', 5504, FALURA_PRICE + a2_4('B3_ZainabBride', 40, ZAINAB_40)),
    (None, -1, []),
    ('Falura Llervu', 5505, []),
    ('Falura Llervu', 5506, []),
    ('some presents', 5507, FALURA_GIFTS + a2_4('B3_ZainabBride', 45, ZAINAB_45)),
    (None, -1, []),
)


class FaluraRun(BrideRun):
    """BrideRun from the Wise Woman's yurt: the yurt's door out, the run back to Vos' dock, Sedyni Veran's boat to Tel
    Aruhn, up through its Underground (two doors used), Savile Imayn's two answers, Maren Uvaren's Barter page (the Teeth
    by Max Sale, an offer over her gold set to it), Bildren Areleth's (the musk), Savile Imayn's price paid, the slave
    pod's hinged door opened with the use key while her key is carried (aw_hinged_door.c lock_rule: "<key> used to open
    lock", the lock off for good; LOCKED: the door the key does not open; without the key the use is refused as the
    lock's), Falura Llervu's presents (FALURA_TALKS); kept as the named save file falura_presents."""

    def __init__(self, locked=False, **kw):
        kw.setdefault('talks', FALURA_TALKS)
        super().__init__(**kw)
        self.locked, self.cage_open = locked, False

    def command(self, text, n):
        g = self.game
        if text == 'dbg interact ref %d walk path' % CAGE_DOOR:
            start = 'interact: start: door ex_t_door_slavepod_01, reference %d, base; by walk over the path grid' % CAGE_DOOR
            if self.locked or not g['items'].get('key_savilecagekey'):
                return [start, 'interact: done: failed: blocked: the use key on it 3 times did not open it: hinged door '
                        'ex_t_door_slavepod_01 (reference %d), locked (lock 60); at %s; waypoint-assisted; route grid, '
                        '6 of 6 points walked, 0 seams, 0 side steps, 0 times round' % (CAGE_DOOR, self.place(CAGE_DOOR))]
            self.cage_open = True
            return [start, "Savile's Slavepod Key used to open lock",
                    'interact: done: door opened: ex_t_door_slavepod_01 (reference %d); at %s; waypoint-assisted; route '
                    'grid, 6 of 6 points walked, 0 seams, 0 side steps, 0 times round' % (CAGE_DOOR, self.place(CAGE_DOOR))]
        if text == 'dbg interact ref %d walk path' % FALURA_REF and not self.cage_open:
            # the pod's shut door between the walk and her: the walk stops at it
            return ['interact: start: person falura llervu, reference %d, base, Exterior cell 15,5 at global %s; by walk '
                    'over the path grid' % (FALURA_REF, PLACES[FALURA_REF][6]),
                    'interact: done: failed: blocked: no nearer for a second and a half, in the way: ex_t_door_slavepod_01 '
                    '(reference %d), shut; at %s; waypoint-assisted; route straight' % (CAGE_DOOR, self.place(CAGE_DOOR))]
        return super().command(text, n)


class FaluraTests(unittest.TestCase):
    """Rung 55 as a waypoint entry (quests/main/from_zainab_bride_asked_to_falura_presents): from the named save
    zainab_bride_asked in the Wise Woman's yurt, the run back to Vos' dock, Sedyni Veran's boat to Tel Aruhn, up through
    its Underground, Savile Imayn asked (B3_ZainabBride 30, then 35 with the clothes), the Teeth sold to Maren Uvaren by
    Max Sale, the Telvanni Bug Musk bought from Bildren Areleth, Falura Llervu bought for 1200 (40), the slave pod opened
    with Savile Imayn's key and Falura Llervu given her presents (45), kept over falura_presents."""

    SAVED = {'map': ZAINAB_WISE,
             'journal': dict(BrideTests.SAVED['journal'], B3_ZainabBride=25),
             'items': dict(BrideTests.SAVED['items'], gold_001=saved_gold(FALURA))}

    def run_falura(self, **kw):
        return FaluraRun(quest=FALURA, total=FALURA_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = tqp.MiloFreedTests.assertFailsOutside

    def pass_line(self):
        bought = ['musk (%d %s from Bildren Areleth for %d gold)' % (n, item, sum(each))
                  for item, n, each in stage_trades(FALURA, 'musk')]
        sold = ['teeth (%d %s to Maren Uvaren for %d gold)' % (n, item, sum(each))
                for item, n, each in stage_sales(FALURA, 'teeth')]
        return held_by([], 'the road 11 legs, 11 without a teleport; services used: boataruhn (Travel to Tel Aruhn, %d '
                           'gold); purchases played: %s; sales played: %s'
                       % (stage_fare(FALURA, 'boataruhn'), ', '.join(bought), ', '.join(sold)))

    def test_the_waypoint_starts_from_the_named_file_rung_54_leaves(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(FALURA)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'zainab_bride_asked', 'from': BRIDE,
                                                'file': True})
        self.assertEqual(e['header']['saves'], ['falura_presents'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (FALURA + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[FALURA]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), FALURA_STEPS)
        kept54 = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_zainab_bride_asked.awdbg')
                  if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_zainab_bride_asked.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the start reads what rung 54 keeps (its 25 read there by dbg quest)
        self.assertEqual(start - kept54, {'assert journal B3_ZainabBride = 25'})
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_falura_presents.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept54, {
            'assert map %s' % ZAINAB_WISE, 'assert map vf2251', 'assert item exquisite_shirt_01 = 1',
            'assert item exquisite_skirt_01 = 1', 'assert item exquisite_shoes_01 = 1', 'assert item teeth = 1',
            'assert item exquisite_shirt_01 = 0', 'assert item teeth = 0', 'assert item potion_t_bug_musk_01 = 0',
            'assert item key_savilecagekey = 1'})
        # what the later rungs need kept: the Shadow Shield, the Moon-and-Star, the Quality Levitation
        for item in ('shadow_shield', 'moon_and_star', 'p_levitation_q'):
            self.assertIn('assert item %s = 1' % item, again)
        texts = [t for _, t in steps]
        # Savile Imayn's and Falura Llervu's rows, each Barter page closed by its goodbye; no item given, journal set,
        # lock opened by the console, persuasion, disposition, cast or teleport; the key carried opens the pod's lock
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['service:travel', 'topic:something_special', 'goodbye', 'topic:something_special',
                                 'goodbye', 'goodbye', 'goodbye', 'topic:something_special', 'choice:1', 'goodbye',
                                 'topic:falura_llervu', 'choice:1', 'topic:some_presents', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(('waitfor line "killed, ', 'assert journal ')) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg magic'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'dbg rest', 'set gamehour', 'addtopic',
                                                            'dbg topic', 'dbg unlock', 'dbg doorlocks', 'dbg god',
                                                            'dbg vanish', 'aw_placed aim', 'dbg aim', 'positioncell',
                                                            'dbg fly', 'dbg travel walk', 'dbg inventory use',
                                                            'dbg consume', 'dbg npcloot', 'dbg lockpick'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()
                          or '->moddisposition' in t.lower() or '->setdisposition' in t.lower() or 'persuade:' in t])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot and by the run key but for the paid boat; up through the Underground's two doors; the purse read from
        # the console at the start, at the boat, after the sale, the purchase and the price, and before the save
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount', 'dbg barter '))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'player->getitemcount gold_001',
            'dbg goto ref %d walk path' % ZAINAB_WISE_OUT, 'dbg interact ref %d walk path' % ZAINAB_WISE_OUT,
            'waitfor map vf1738 timeout 300',
            'dbg goto ref %d run path' % WICKWHEAT, 'dbg goto ref %d run path' % VOS_SIGN,
            'dbg goto ref %d run path' % SEDYNI_REF,
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % SEDYNI_REF, 'dbg travel ride tel aruhn',
            'waitfor map vf2251 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref %d walk path' % UNDER_DOOR, 'dbg interact ref %d walk path' % UNDER_DOOR,
            'waitfor map %s timeout 300' % UNDERGROUND,
            'dbg goto ref %d walk path' % UNDER_OUT, 'dbg interact ref %d walk path' % UNDER_OUT,
            'waitfor map vf2251 timeout 300',
            'dbg interact ref %d walk path' % SAVILE_REF,
            'dbg goto ref %d walk path' % MAREN_DOOR, 'dbg interact ref %d walk path' % MAREN_DOOR,
            'waitfor map %s timeout 300' % MAREN_SHOP, 'player->getitemcount gold_001',
            'dbg interact ref %d walk path' % MAREN_REF, 'dbg barter status', 'dbg barter sell teeth 1 max',
            'player->getitemcount gold_001',
            'dbg goto ref %d walk path' % MAREN_OUT, 'dbg interact ref %d walk path' % MAREN_OUT,
            'waitfor map vf2251 timeout 300',
            'dbg goto ref %d walk path' % BILDREN_DOOR, 'dbg interact ref %d walk path' % BILDREN_DOOR,
            'waitfor map %s timeout 300' % BILDREN_SHOP,
            'dbg interact ref %d walk path' % BILDREN_REF, 'dbg barter status',
            'dbg barter buy potion_t_bug_musk_01 1', 'player->getitemcount gold_001',
            'dbg goto ref %d walk path' % BILDREN_OUT, 'dbg interact ref %d walk path' % BILDREN_OUT,
            'waitfor map vf2251 timeout 300',
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % SAVILE_REF,
            'player->getitemcount gold_001',
            'dbg interact ref %d walk path' % CAGE_DOOR, 'dbg interact ref %d walk path' % FALURA_REF,
            'player->getitemcount gold_001'])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (WICKWHEAT, VOS_SIGN, SEDYNI_REF, UNDER_DOOR, SAVILE_REF, MAREN_DOOR, BILDREN_DOOR, CAGE_DOOR,
                    FALURA_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (ZAINAB_WISE_OUT, UNDER_OUT, MAREN_REF, MAREN_OUT, BILDREN_REF, BILDREN_OUT):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[FALURA]['stages'] if s['kind'] == 'road'], [1] * 6)
        calls = [t for _, t in script_lines(ROOT / 'tests' / 'macros' / (FALURA + '.awdbg'))]
        self.assertIn('call quests/main/seg_boat_sedyni_to_tel_aruhn r55-boataruhn', calls)
        # the pod's door by its key: the key read carried before the use, no pick, no spell
        key = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_key_door_leg.awdbg')]
        self.assertLess(key.index('assert item $5 = 1'), key.index('dbg interact ref $4 walk path'))
        self.assertIn('call quests/main/seg_key_door_leg cage 1 1 %d key_savilecagekey "the slave pod\'s door beside '
                      'Savile Imayn, opened with her key, reference %d" r55-cage-leg1' % (CAGE_DOOR, CAGE_DOOR), calls)

    def test_the_teeth_go_by_max_sale_and_the_floors_hold(self):
        # the Teeth's offer is over Maren Uvaren's gold: the page alone refuses it, Max Sale sets it to her 750; after
        # it and after the musk the checks are the floors the next purchases need (GOLD_FLOORS: the musk and the 1200,
        # then the 1200), with the ledger's figure echoed beside the console's purse
        self.assertEqual(self.SAVED['items'].get('teeth'), 1)
        offer = asked('maren uvaren', SOLD['teeth'][1], buying=False, ranks=ranks_at(FALURA))
        self.assertGreater(offer, MERCHANT_GOLD['maren uvaren'])
        self.assertEqual([(item, n, sum(each)) for item, n, each in stage_sales(FALURA, 'teeth')],
                         [('teeth', 1, MERCHANT_GOLD['maren uvaren'])])
        self.assertTrue(ql_stage(FALURA, 'teeth')['max'])
        self.assertIn(FALURA, GOLD_FLOORS)
        musk = sum(sum(each) for _, _, each in stage_trades(FALURA, 'musk'))
        self.assertEqual([gold_floor(FALURA, sid) for sid in ('teeth', 'musk')], [musk + 1200, 1200])
        points = ledger_points(FALURA)
        # (each check stands after its stage's trade: the sale's gold in, the musk's price out, the purse the next
        # stage starts with)
        for seg, sid, after in (('seg_sell_maren_teeth', 'teeth', 'bildren'), ('seg_buy_bildren_musk', 'musk', 'savile')):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            check = 'waitfor item gold_001 >= %d timeout 10' % gold_floor(FALURA, sid)
            self.assertIn(check, lines)
            said = [t for t in lines if t.startswith('echo the gold ledger carries ')]
            self.assertEqual(len(said), 1)
            self.assertTrue(said[0].startswith('echo the gold ledger carries %d gold here, and ' % points[(FALURA, after)]),
                            said)
            self.assertTrue(said[0].endswith(', take%s %d' % ('s' if sid == 'musk' else '', gold_floor(FALURA, sid))),
                            said)
            self.assertEqual(lines[lines.index(said[0]) + 1:lines.index(check) + 1],
                             ['player->getitemcount gold_001', check])
        # Savile Imayn's price: the master's 1200, from the purse the rung carries, and what is left at the end echoed
        rows = dict(ledger(FALURA))[FALURA]
        self.assertEqual([(st, c) for st, c, _, _ in rows], [
            ('boataruhn', -stage_fare(FALURA, 'boataruhn')), ('teeth', MERCHANT_GOLD['maren uvaren']), ('musk', -musk),
            ('bought', -1200)])
        self.assertGreaterEqual(rows[-1][3], 0)
        for seg, where, purse in (('seg_from_zainab_bride_asked', 'start', saved_gold(FALURA)),
                                  ('seg_kept_falura_presents', 'end', rows[-1][3])):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            said = [t for t in lines if t.startswith('echo the gold ledger carries ')]
            self.assertEqual(len(said), 1, seg)
            self.assertTrue(said[0].startswith('echo the gold ledger carries %d gold at the rung\'s %s' % (purse, where)),
                            said)
            self.assertEqual(lines[lines.index(said[0]) + 1], 'player->getitemcount gold_001')
        lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_savile_bought.awdbg')]
        self.assertIn('echo the gold ledger carries %d gold after her price' % rows[-1][3], lines)

    def test_the_plan_holds_for_any_total_rung_51s_bribes_took(self):
        # the game's rolls decide rung 51's bribes: with the most they could take, the purse still pays the musk and
        # Savile Imayn's price (the floors), and rung 54's cure, counted as bought, may not have been
        paid = BRIBES_PAID[(SAFE, 'hlireni')] * ql.BRIBE['persuade:bribe10']
        most = (saved_gold(SAFE) // 10) * 10
        points = ledger_points(FALURA)
        for sid, after in (('teeth', 'bildren'), ('musk', 'savile')):
            self.assertGreaterEqual(points[(FALURA, after)] - (most - paid), gold_floor(FALURA, sid), sid)
        rows = dict(ledger(FALURA))[FALURA]
        self.assertGreaterEqual(min(purse for _, _, _, purse in rows) - (most - paid), 0, rows)

    def test_the_rung_passes_with_falura_bought_and_her_presents_given(self):
        lines = self.run_falura()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], [
            'door used', 'reached', 'reached', 'reached', 'door used', 'door used', 'door used', 'door used',
            'door used', 'door used', 'door opened'])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage, rung in (('clothes', 6), ('coached', 6), ('bought', 7), ('presents', 7), ('faluragift', 9)):
            self.assertIn((stage, rung), rungs)
        ups = [int(x.split()[-1].rstrip(')')) for x in lines
               if x.startswith('Event: Journal updated (id: B3_ZainabBride')]
        self.assertEqual(ups, [30, 35, 40, 45])
        quest = [x for x in lines if x.startswith('Zainab Nerevarine (B3_ZainabBride): stage ')]
        self.assertEqual(quest, ['Zainab Nerevarine (B3_ZainabBride): stage 45 now, active; 6 stages'])
        # the purse read at the start, before and after the boat, before and after the sale, after the purchase, before
        # and after the price, and at the end: the ledger's rows
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse = self.SAVED['items']['gold_001']
        points = ledger_points(FALURA)
        rows = dict(ledger(FALURA))[FALURA]
        fare = stage_fare(FALURA, 'boataruhn')
        self.assertEqual(gold, [purse, purse, purse - fare, purse - fare, points[(FALURA, 'bildren')],
                                points[(FALURA, 'savile')], points[(FALURA, 'bought')], rows[-1][3], rows[-1][3]])
        # the sale read exact in both purses (spec merchant_gold): her 750 to 0, the player's purse up by exactly 750
        self.assertEqual(ql_stage(FALURA, 'teeth')['merchant_gold'], MERCHANT_GOLD['maren uvaren'])
        self.assertEqual(points[(FALURA, 'bildren')] - (purse - fare), MERCHANT_GOLD['maren uvaren'])
        self.assertTrue([x for x in lines if x.startswith('barter: sell: done: 1 teeth ("Teeth of the Urshilaku") to '
                                                          'Maren Uvaren') and '(offered 750, the window asked ' in x])
        self.assertIn("Savile's Slavepod Key used to open lock", lines)

    def test_the_teeth_without_max_sale_are_refused_and_stop_the_rung(self):
        # the base's page (no fourth word: worker barterui75's Max Sale not merged) refuses the offer over her gold: no
        # done line, the run stops at the sale and never reaches the musk; the ledger refuses the same sale by name
        lines = [x for x in self.run_falura(change={('dbg barter sell teeth 1 max', 1): {
            'out': ['barter: sell: REFUSED: merchant cannot pay: teeth "Teeth of the Urshilaku" sells for 765 gold, Maren '
                    'Uvaren (reference %d) has 750 (the page\'s own refusal, sBarterDialog2); 0 of 1 sold for 0 gold; '
                    'the Barter page closed' % MAREN_REF]}})]
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage teeth, '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person bildren areleth')])
        spec = dict(ql_stage(FALURA, 'teeth'))
        spec.pop('max')
        stages = tuple(spec if s['id'] == 'teeth' else s for s in ql.QUESTS[FALURA]['stages'])
        with mock.patch.dict(ql.QUESTS, {FALURA: dict(ql.QUESTS[FALURA], stages=stages)}):
            with self.assertRaisesRegex(ValueError, r'stage teeth: maren uvaren offers \d+ for teeth \(1 of 1\), and '
                                                    r'holds 750: the page refuses it, the merchant cannot pay'):
                ledger(FALURA)

    def test_a_teeth_sale_short_of_her_750_fails_by_name(self):
        # Maren Uvaren with less than the master's 750 (a trade before ours): Max Sale pays what she holds, and the
        # stage fails by name for her purse (merchant_gold), never on at the floor after it; and a purse that rose short
        # of the line's figure fails the same stage
        with mock.patch.dict(MERCHANT_GOLD, {'maren uvaren': 700}):
            lines = self.run_falura()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage teeth, '), '\n'.join(v.lines()))
        self.assertIn('the sale did not take the merchant\'s whole purse of 750 gold', line)
        lines = self.run_falura()
        sold = [i for i, x in enumerate(lines) if x.startswith('barter: sell: done: 1 teeth ')][0]
        after = [i for i, x in enumerate(lines) if i > sold and x.startswith('getitemcount gold_001 -> ')][0]
        lines[after] = 'getitemcount gold_001 -> %d' % (int(lines[after].split()[-1]) - 1)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage teeth, '), '\n'.join(v.lines()))
        self.assertIn('the player\'s purse rose by 749 gold', line)

    def test_the_pod_door_without_her_key_fails_the_cage(self):
        # the key not given (her answer without its AddItem): the stage of the price fails for its effect, never goes on
        talks = FALURA_TALKS[:5] + (('something special', 5504, FALURA_PRICE[1:] + a2_4('B3_ZainabBride', 40,
                                                                                      ZAINAB_40)),) + FALURA_TALKS[6:]
        lines = self.run_falura(talks=talks)
        v, line = judge(lines)
        self.assertIn('(stage bought', line, '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: door ex_t_door_slavepod_01')])

    def test_a_pod_door_the_key_does_not_open_fails_its_leg(self):
        # the use refused with the key carried: the leg fails by name, Falura Llervu never reached, never a teleport
        lines = self.run_falura(locked=True)
        self.assertFails(lines, 2, 'cage', 'leg 1 of 1', 'until line "interact: done: door opened" tries 4')
        self.assertFalse([x for x in lines if x.startswith('interact: start: person falura llervu')])

    def test_savile_imayn_without_the_clothes_answer_fails_the_coaching(self):
        # her answer at 30 again (no 35): the stage fails for its journal, the Teeth never sold
        talks = FALURA_TALKS[:2] + (('something special', 5501, []),) + FALURA_TALKS[3:]
        self.assertFails(self.run_falura(talks=talks), 7, 'coached', 'step failed: waitfor journal B3_ZainabBride = 35')

    def test_the_presents_not_taken_fail_the_rung(self):
        # her answer without its RemoveItems: the stage fails for its effects
        talks = FALURA_TALKS[:9] + (('some presents', 5507, a2_4('B3_ZainabBride', 45, ZAINAB_45)),) + FALURA_TALKS[10:]
        v, line = judge(self.run_falura(talks=talks))
        self.assertIn('(stage presents', line, '\n'.join(v.lines()))

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_falura()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/falura_presents.aws',
            'dbg loadgame: loading file saves/files/falura_presents.aws', 'Game restored: Hors.'])


ZAINAB_NEREVARINE_STEPS = 398   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 56's places (Morrowind.esm; the maps the dev7 build's world manifest, world doors and room table give): the
# Underground's outer door by the slave market (to 257.6 -804.2 95.2 inside, facing E) and its door out above the dock's
# path (to -987.9 64.6 238.0 in cell 15,5, facing SW; the master's 123024.5 45314.5 884.5), and the shipmaster Daynas
# Darys on the dock (cell 15,4, 43 units past the core of map vf2251, inside the 64 a region map keeps); the open
# world's locals the global over 4 less the frame's origin (31744 11264), the rooms' the master over 4 (no recentre)
UNDER_MARKET, UNDER_DOCK, DAYNAS_REF = 175650, 176977, 404164
PLACES[UNDER_MARKET] = ('door', 'ex_t_door_stone_large', 'vf2251', '15,5', AZURA, '-816 744 241', '123713 48034 962')
PLACES[UNDER_DOCK] = ('door', 'in_t_l_door_01', UNDERGROUND, None, None, '-23 72 35', None)
PLACES[DAYNAS_REF] = ('person', 'daynas darys', 'vf2251', '15,4', AZURA, '-949 -1067 19', '123182 40787 77')
BEHIND[UNDER_MARKET] = (UNDERGROUND, 'map %s, Interior, cell "Tel Aruhn, Underground", local 258 -804 95, facing E'
                        % UNDERGROUND)
BEHIND[UNDER_DOCK] = ('vf2251', 'map vf2251, Exterior, cell 15,5 (%s), local -988 65 238, global 123024 45315 885, '
                                'facing SW' % AZURA)
# Daynas Darys' travel record (NPC_ DODT, the master's order): Vos (cell 12,13, map vf2052), Tel Mora (cell 13,14, map
# vf2141) and Dagon Fel (cell 7,22); each fare the 3D way from his dock over fTravelMult 4000 and the hours the flat
# way over fTravelTimeMult 16000, both cut to whole numbers (aw_travel_rules.c AW_TravelCost)
RIDES['Daynas Darys'] = tuple(STRIDER_ROWS['Daynas Darys'])
FALURA_GONE = 'Followers: falura llervu (ref %d), 260 units away: left behind, farther than 200' % FALURA_REF
# her travel together and its first row (her AiFollowCell and Goodbye); her arrival's greeting closed; Kaushad's
# Telvanni bride at 47 (the Thong, 50), goodbye; her bridegroom (55), goodbye; his Telvanni bride at 55 (the wedding
# shirt, 60), goodbye (the model's INFO numbers; the master's text of each journal index)
ZAINAB_47 = ('Falura Llervu and I have arrived in Ashkhan Kaushad\'s yurt. First I must speak once more to Falura Llervu, '
             'then I must present her to Ashkhan Kaushad as his new high-born Telvanni bride.')
ZAINAB_50 = ('Ashkhan Kaushad says he is very pleased with Falura Llervu, though she is not so generous in the hips as he '
             'would like. He promises to make her a happy bride, and to do her honor as a high-born Telvanni lady. And '
             'he has named me Zainab Nerevarine, War Leader of the Zainab, and Protector of the People. He has also '
             'given me the Zainab Thong, an enchanted heirloom of the tribe, which shall be a sign to all Dunmer that '
             'the Zainab have named me Nerevarine.')
ZAINAB_55 = ('Falura Llervu says she is very pleased with Ashkhan Kaushad. He is good-looking, clever, and rich, although '
             'a bit full of himself, like all men. She thanks me for having been her matchmaker and benefactor, and '
             'hopes I will return to visit when she has brought many fine sons and daughters to Ashkhan Kaushad.')
ZAINAB_60 = ('Ashkhan Kaushad told me secretly that he is not such a fool, that he realizes I have tricked him, but he '
             'thinks me very clever for having hoodwinked him, and he is much happier than he would be if he had truly '
             'been given a stuck-up Telvanni lady.')
THONG = ['Event: Item added (id: thong, count 1, now 1)']
WEDDING = ['Event: Item added (id: exquisite_shirt_01_wedding, count 1, now 1)']
ZAINAB_NEREVARINE_TALKS = (
    ('travel together', 5601, []),
    ('travel together', 5602, []),
    (None, -1, []),
    ('Telvanni bride', 5603, THONG + a2_4('B3_ZainabBride', 50, ZAINAB_50)),
    (None, -1, []),
    ('my bridegroom', 5604, a2_4('B3_ZainabBride', 55, ZAINAB_55)),
    (None, -1, []),
    ('Telvanni bride', 5605, WEDDING + a2_4('B3_ZainabBride', 60, ZAINAB_60)),
    (None, -1, []),
)


class ZainabNerevarineRun(FaluraRun):
    """FaluraRun beside the opened pod, Falura Llervu's escort (EscortRun's form, for her): her travel together and its
    first row (Goodbye: the window closes; she follows), each door used, each map border walked over and the boat's ride
    takes her along ("comes along"; LEFT: the crossing, counted from 1, where she is left behind and out of the scene
    after; DIES: the crossing where she dies; SILENT: no line at the crossings), Daynas Darys' travel menu counting her
    along at its open ("Travel: 1 follower(s) along", aw_scene.c travel_use) with the first follower's fare free, her
    reads by the console (health 81, distance 30, package 3 while she follows); the Ashkhan's yurt's door used with her
    following: her script sets 47 and greets the player (GREETS False: it never runs; the use's done line first, then
    her line, then the journal, as the game prints them); then Kaushad's Telvanni bride, her bridegroom and his gift
    (ZAINAB_NEREVARINE_TALKS); kept as the named save file zainab_nerevarine."""

    def __init__(self, **kw):
        kw.setdefault('talks', ZAINAB_NEREVARINE_TALKS)
        super().__init__(**kw)
        self.cage_open = True    # rung 55 left the pod open

    def carried(self, out):
        """Her line after each door used, each map border walked over and the ride's load (aw_ambient.c
        AW_AmbientFollowersOf, aw_mwhost.c followers), while she follows."""
        g, res = self.game, []
        for x in out:
            res.append(x)
            crossing = x.startswith(('interact: done: door used', 'travel: ride: done: ')) or ql.BORDER.match(x)
            if not g.get('follow') or not crossing:
                continue
            self.passed += 1
            if self.passed == self.left:
                g['left'], g['follow'] = True, False
                res.append(FALURA_GONE)
            elif self.passed == self.dies:
                g['fdead'], g['follow'] = True, False
                res += ['Event: Death (id: falura llervu, reference %d)' % FALURA_REF,
                        'Followers: falura llervu (ref %d): not taken, dead' % FALURA_REF]
            elif not self.silent:
                res.append('Followers: falura llervu (ref %d), 30 units away: comes along' % FALURA_REF)
        return res

    def read(self, what):
        """The console's reads of her (aw_mwconsole.c, aw_mwhost.c)."""
        g = self.game
        fn = what.split()[0]
        if g.get('left'):
            return ['%s: no such %s here: falura llervu' % (fn, 'actor' if fn == 'gethealth' else 'reference')]
        if fn == 'gethealth':
            return ['gethealth -> %d' % (0 if g.get('fdead') else 81)]
        if fn == 'getdistance':
            return ['getdistance -> 30']
        return ['getcurrentaipackage -> %d' % (3 if g.get('follow') else 0)]

    def escorted(self, text, n):
        g = self.game
        m = re.match(r'^"falura llervu"->(gethealth|getdistance player|getcurrentaipackage)$', text)
        if m:
            return self.read(m.group(1))
        if text == 'dbg autodialogue guided choice:1' and g.get('speaker') == 'Falura Llervu' and \
                g['journal'].get('B3_ZainabBride') == 45:
            out = super().escorted(text, n)   # INFO 1985028150171727364: AiFollowCell, then Goodbye
            g['screen'], g['follow'] = 'game', True
            return out
        if text == 'dbg autodialogue guided service:travel' and g.get('speaker') == 'Daynas Darys':
            # the menu's open counts the followers who come along (aw_scene.c travel_use) and prices the first row for
            # them: the first rides free (aw_travel_rules.c AW_TravelFare)
            out = super().escorted(text, n)
            along = 1 if g.get('follow') else 0
            if along and not self.silent:
                out.append('Followers: falura llervu (ref %d), 30 units away: comes along' % FALURA_REF)
            fare = self.price('Daynas Darys', STRIDER_ROWS['Daynas Darys'][0][2], True)
            return out + ['Travel: %d follower(s) along; fare of row 1: %d gold.' % (along, fare)]
        if text == 'dbg interact ref %d walk path' % KAUSHAD_DOOR and g.get('follow') and self.greets:
            # FaluraScript in the yurt (GetPCCell): followDone, AiWander, Journal 47, ForceGreeting
            out = self.carried(super().escorted(text, n))
            if g.get('follow'):
                g.update(follow=False, screen='dialogue', speaker='Falura Llervu', speaker_ref=FALURA_REF)
                out += a2_4('B3_ZainabBride', 47, ZAINAB_47)
            return out
        if text == 'dbg interact ref %d walk path' % FALURA_REF and g['map'] == KAUSHAD_YURT:
            # she wanders in the yurt since her arrival (AiWander 128), not at her placement in Tel Aruhn
            g.update(screen='dialogue', speaker='Falura Llervu', speaker_ref=FALURA_REF)
            return ['interact: start: person falura llervu, reference %d, base, map %s (Interior) at -8 92 -63; by walk '
                    'over the path grid' % (FALURA_REF, KAUSHAD_YURT),
                    'interact: done: dialogue opened: falura llervu (Falura Llervu, disposition 50); at map %s, '
                    'Interior, cell "%s", local -8 92 -63, facing E; full gameplay; route straight' % (
                        KAUSHAD_YURT, ROOMS[KAUSHAD_YURT])]
        return super().escorted(text, n)

    def condition(self, cond, out):
        if cond.startswith('alive "falura llervu"'):
            ok = not self.game.get('left') and not self.game.get('fdead')
            return ok, 'falura llervu: %s' % ('alive (dead count 0)' if ok else 'not alive in this scene')
        return super().condition(cond, out)


class ZainabNerevarineTests(unittest.TestCase):
    """Rung 56 as a waypoint entry (quests/main/from_falura_presents_to_zainab_nerevarine): from the named save
    falura_presents beside the opened slave pod in Tel Aruhn, Falura Llervu's travel together and its first row (she
    follows), her escort down through the Underground and the dock's path to Daynas Darys, his boat to Vos with her along
    (the first follower rides free), on foot with her over three map borders to the Ashkhan's yurt (judged leg by leg and
    at the ride: never left behind, out of the scene or dead), her script's arrival there (B3_ZainabBride 47, her
    greeting), Kaushad's Telvanni bride (50, the Zainab Thong), her bridegroom (55) and his gift (60), kept over
    zainab_nerevarine."""

    SAVED = {'map': 'vf2251',
             'journal': dict(FaluraTests.SAVED['journal'], B3_ZainabBride=45),
             'items': dict(FaluraTests.SAVED['items'], gold_001=saved_gold(ZAINAB_NEREVARINE), key_savilecagekey=1,
                           teeth=0, exquisite_shirt_01=0, exquisite_skirt_01=0, exquisite_shoes_01=0,
                           potion_t_bug_musk_01=0)}

    def run_nerevarine(self, **kw):
        return ZainabNerevarineRun(quest=ZAINAB_NEREVARINE, total=ZAINAB_NEREVARINE_STEPS,
                                   saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = tqp.MiloFreedTests.assertFailsOutside

    def pass_line(self):
        def escort(stage, legs, crossings):
            return '%s (falura llervu: %d leg%s, came along at %d door%s and map border%s, health at least 81, at most ' \
                   '30 units off at a leg\'s end)' % (stage, legs, '' if legs == 1 else 's', crossings,
                                                      '' if crossings == 1 else 's', '' if crossings == 1 else 's')
        return held_by([], 'the road 6 legs, 6 without a teleport; services used: boatvos (Travel to Vos, %d gold); '
                           'escorts played: %s' % (stage_fare(ZAINAB_NEREVARINE, 'boatvos'), ', '.join((
                               escort('down', 3, 2),
                               'boatvos (falura llervu: the ride, came along at the travel menu and its load, health '
                               '81, 30 units off after the arrival)', escort('camp', 3, 3)))))

    def test_the_waypoint_starts_from_the_named_file_rung_55_leaves(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(ZAINAB_NEREVARINE)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'falura_presents', 'from': FALURA, 'file': True})
        self.assertEqual(e['header']['saves'], ['zainab_nerevarine'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ZAINAB_NEREVARINE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[ZAINAB_NEREVARINE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), ZAINAB_NEREVARINE_STEPS)
        kept55 = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_falura_presents.awdbg')
                  if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_falura_presents.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the start reads what rung 55 keeps (its 45 read there by dbg quest)
        self.assertEqual(start - kept55, {'assert journal B3_ZainabBride = 45'})
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_zainab_nerevarine.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept55, {
            'assert map vf2251', 'assert map %s' % KAUSHAD_YURT, 'assert item exquisite_shirt_01 = 0',
            'assert item potion_t_bug_musk_01 = 0', 'assert item thong = 1', 'assert item exquisite_shirt_01_wedding = 1'})
        # what the later rungs need kept: the Shadow Shield, the Moon-and-Star, the Quality Levitation, the Thong
        for item in ('shadow_shield', 'moon_and_star', 'p_levitation_q', 'thong'):
            self.assertIn('assert item %s = 1' % item, again)
        texts = [t for _, t in steps]
        # her rows and Kaushad's, each window closed by its goodbye but hers that closes by itself; no item given,
        # journal set, lock opened, persuasion, disposition, cast, AI package set or teleport
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['topic:travel_together', 'choice:1', 'service:travel', 'goodbye',
                                 'topic:telvanni_bride', 'goodbye', 'topic:my_bridegroom', 'goodbye',
                                 'topic:telvanni_bride', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(('waitfor line "killed, ', 'assert journal ')) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg magic', 'dbg barter'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'dbg rest', 'set gamehour', 'addtopic',
                                                            'dbg topic', 'dbg unlock', 'dbg doorlocks', 'dbg god',
                                                            'dbg vanish', 'aw_placed aim', 'dbg aim', 'positioncell',
                                                            'dbg fly', 'dbg travel walk', 'dbg inventory use',
                                                            'dbg consume', 'dbg npcloot', 'dbg lockpick'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()
                          or '->moddisposition' in t.lower() or '->setdisposition' in t.lower() or 'persuade:' in t
                          or '->ai' in t.lower() or '->position' in t.lower() or '->setpos' in t.lower()])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # her console lines are reads only, never a set
        self.assertEqual({t for t in texts if t.startswith('"falura llervu"->')}, {
            '"falura llervu"->getcurrentaipackage', '"falura llervu"->gethealth', '"falura llervu"->getdistance player'})
        # with her, every walk by walk path (FOLLOWER-FALLS-BEHIND-ON-WALK-74), never the run key; the paid boat; the
        # purse read from the console at the start, before and after the boat and before the save
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount'))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % FALURA_REF,
            'dbg goto ref %d walk path' % UNDER_MARKET, 'dbg interact ref %d walk path' % UNDER_MARKET,
            'waitfor map %s timeout 300' % UNDERGROUND,
            'dbg goto ref %d walk path' % UNDER_DOCK, 'dbg interact ref %d walk path' % UNDER_DOCK,
            'waitfor map vf2251 timeout 300', 'dbg goto ref %d walk path' % DAYNAS_REF,
            'player->getitemcount gold_001', 'dbg interact ref %d walk path' % DAYNAS_REF, 'dbg travel ride vos',
            'waitfor map vf2052 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref %d walk path' % VOS_SIGN, 'dbg goto ref %d walk path' % WICKWHEAT,
            'dbg goto ref %d walk path' % KAUSHAD_DOOR, 'dbg interact ref %d walk path' % KAUSHAD_DOOR,
            'waitfor map %s timeout 30' % KAUSHAD_YURT, 'dbg interact ref %d walk path' % KAUSHAD_REF,
            'dbg interact ref %d walk path' % FALURA_REF, 'dbg interact ref %d walk path' % KAUSHAD_REF,
            'player->getitemcount gold_001'])
        self.assertNotIn('run path', ' '.join(texts))
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (FALURA_REF, UNDER_MARKET, DAYNAS_REF, VOS_SIGN, WICKWHEAT, KAUSHAD_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (UNDER_DOCK, KAUSHAD_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        spec = {s['id']: s for s in ql.QUESTS[ZAINAB_NEREVARINE]['stages']}
        self.assertEqual([s['id'] for s in spec.values() if s.get('follower')], ['down', 'boatvos', 'camp', 'arrival'])
        self.assertEqual([s['walk_from'] for s in spec.values() if s['kind'] == 'road'], [1, 1])
        # her follow's own reads at each escort leg's end and after the ride; her distance on the way
        leg = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_falura_leg.awdbg')]
        self.assertIn('"falura llervu"->getdistance player', leg[leg.index('until line ": nothing runs" tries 99'):
                                                                 leg.index('dbg goto status')])
        for seg in ('seg_falura_leg', 'seg_falura_door_leg', 'seg_boat_daynas_to_vos'):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            self.assertIn('call quests/main/seg_falura_read', lines, seg)
            self.assertNotIn('run path', ' '.join(lines), seg)
        boat = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_boat_daynas_to_vos.awdbg')]
        self.assertLess(boat.index('waitfor map vf2052 timeout 300'), boat.index('call quests/main/seg_falura_read'))

    def test_she_rides_free_and_the_fare_is_the_rows(self):
        # aw_travel_rules.c AW_TravelFare: the price again for each follower after the first; one along pays the row's
        # own fare, as the original; the ledger takes the master's 19 as Daynas Darys asks it
        self.assertEqual(STRIDER_ROWS['Daynas Darys'][0], ('Vos', 'vf2052', 19, 4))
        rows = dict(ledger(ZAINAB_NEREVARINE))[ZAINAB_NEREVARINE]
        fare = stage_fare(ZAINAB_NEREVARINE, 'boatvos')
        self.assertEqual([(st, c) for st, c, _, _ in rows], [('boatvos', -fare)])
        self.assertGreaterEqual(rows[-1][3], 0)
        lines = self.run_nerevarine()
        along = [x for x in lines if x.startswith('Travel: ')]
        self.assertEqual(along, ['Travel: 1 follower(s) along; fare of row 1: %d gold.' % fare])
        self.assertTrue([x for x in lines if x == 'travel: ride: done: "Vos" (map vf2052), %d gold paid, 4 hours: the '
                                                   'arrival loads' % fare])
        # the start's and the end's purse echoed beside the console's
        for seg, where, purse in (('seg_from_falura_presents', 'start', saved_gold(ZAINAB_NEREVARINE)),
                                  ('seg_kept_zainab_nerevarine', 'end', rows[-1][3])):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            said = [t for t in lines if t.startswith('echo the gold ledger carries ')]
            self.assertEqual(len(said), 1, seg)
            self.assertTrue(said[0].startswith('echo the gold ledger carries %d gold at the rung\'s %s' % (purse, where)),
                            said)
            self.assertEqual(lines[lines.index(said[0]) + 1], 'player->getitemcount gold_001')

    def test_the_boat_is_paid_for_any_total_rung_51s_bribes_took(self):
        # the game's rolls decide rung 51's bribes: with the most they could take, the purse still pays the boat
        paid = BRIBES_PAID[(SAFE, 'hlireni')] * ql.BRIBE['persuade:bribe10']
        most = (saved_gold(SAFE) // 10) * 10
        self.assertGreaterEqual(saved_gold(ZAINAB_NEREVARINE) - (most - paid), stage_fare(ZAINAB_NEREVARINE, 'boatvos'))

    def test_the_rung_passes_with_her_escort_and_the_naming(self):
        lines = self.run_nerevarine()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], [
            'door used', 'door used', 'reached', 'reached', 'reached', 'reached'])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage, rung in (('falura', 7), ('arrival', 6), ('arrival', 3), ('thong', 7), ('bridegroom', 7),
                            ('gift', 7), ('nerevarinekept', 9)):
            self.assertIn((stage, rung), rungs)
        ups = [int(x.split()[-1].rstrip(')')) for x in lines
               if x.startswith('Event: Journal updated (id: B3_ZainabBride')]
        self.assertEqual(ups, [47, 50, 55, 60])
        quest = [x for x in lines if x.startswith('Zainab Nerevarine (B3_ZainabBride): stage ')]
        self.assertEqual(quest, ['Zainab Nerevarine (B3_ZainabBride): stage 60 now, active; 6 stages'])
        # she came along at the two doors, the menu, the ride, the three map borders and the yurt's door
        self.assertEqual(len([x for x in lines if x.startswith('Followers: falura llervu ') and 'comes along' in x]), 8)
        self.assertEqual([e['stage'] for e in v.as_json()['escorts']], ['down', 'boatvos', 'camp'])
        self.assertEqual(v.as_json()['escorts'][1], {'stage': 'boatvos', 'follower': 'falura llervu', 'legs': 1,
                                                     'crossings': 2, 'lowest_health': 81.0, 'farthest': 30.0,
                                                     'deepest': None, 'ride': True})
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse, fare = self.SAVED['items']['gold_001'], stage_fare(ZAINAB_NEREVARINE, 'boatvos')
        self.assertEqual(gold, [purse, purse, purse - fare, purse - fare])

    def test_left_behind_at_the_underground_door_fails_the_first_leg(self):
        lines = self.run_nerevarine(left=1)
        self.assertIn(FALURA_GONE, lines)
        self.assertFails(lines, 2, 'down', 'falura llervu did not come along on leg 1: ' + FALURA_GONE)
        self.assertFalse([x for x in lines if x.startswith('interact: start: person daynas darys')])

    def test_left_behind_at_the_boat_fails_the_ride(self):
        # the third crossing is the ride's load: she stays on Tel Aruhn's dock; the run stops at her read after the
        # arrival, the ride failed by the fault, never a rerun
        lines = self.run_nerevarine(left=3)
        self.assertFailsOutside(lines, 'boatvos', 'falura llervu did not come along on leg 1: ' + FALURA_GONE)

    def test_left_behind_at_a_map_border_fails_the_camp_leg(self):
        lines = self.run_nerevarine(left=5)
        self.assertFails(lines, 2, 'camp', 'falura llervu did not come along on leg 2: ' + FALURA_GONE)
        self.assertFalse([x for x in lines if x.startswith('Event: Journal updated (id: B3_ZainabBride, index 47')])

    def test_her_death_fails_the_escort_never_a_rerun(self):
        lines = self.run_nerevarine(dies=2)
        self.assertFails(lines, 2, 'down', 'falura llervu died on leg 2: Event: Death (id: falura llervu, reference '
                                           '%d); the escort fails as the run stands, never a rerun' % FALURA_REF)
        self.assertEqual(len([x for x in lines if x.startswith('interact: start: person falura llervu')]), 1)

    def test_a_crossing_without_her_line_fails_the_escort(self):
        lines = self.run_nerevarine(silent=True)
        self.assertFails(lines, 2, 'down', 'leg 1: 1 door or map border crossed, falura llervu came along 0 times')

    def test_the_menu_without_her_fails_the_ride(self):
        # the menu's open counted no follower: the ride holds no escort, whatever the load says after it
        fare = stage_fare(ZAINAB_NEREVARINE, 'boatvos')
        alone = ['Autodialogue: guided, 1 step: service:travel', 'Autodialogue: conversation open (Daynas Darys), '
                 'generation 2', 'Autodialogue step 1/1 service:travel: OK: service "Travel" chosen, the conversation '
                 'closed, generation 3', 'Autodialogue: done: OK (1 step, Daynas Darys)',
                 'Travel: 0 follower(s) along; fare of row 1: %d gold.' % fare]
        lines = self.run_nerevarine(change={('dbg autodialogue guided service:travel', 1): {'out': alone,
                                                                                           'game': {'screen': 'menu'}}})
        self.assertFailsOutside(lines, 'boatvos', 'the travel menu opened with no follower along (Travel: 0 '
                                                  'follower(s) along; fare of row 1: %d gold.): falura llervu did not '
                                                  'come' % fare)

    def test_her_follow_ended_fails_the_leg(self):
        # her package read at the Underground's arrival is no longer a follow (her talk stage read 3 first)
        lines = self.run_nerevarine(change={('"falura llervu"->getcurrentaipackage', 2): {
            'out': ['getcurrentaipackage -> 0']}})
        self.assertFails(lines, 2, 'down', 'leg 1: falura llervu no longer follows the player: getcurrentaipackage -> '
                                           '0 (3 is a follow)')

    def test_no_journal_47_in_the_yurt_fails_rung_6(self):
        lines = self.run_nerevarine(greets=False)
        self.assertFails(lines, 6, 'arrival', 'step failed: waitfor journal B3_ZainabBride = 47')
        self.assertFalse([x for x in lines if x.startswith('interact: start: person kaushad')])

    def test_kaushad_without_the_thong_fails_the_naming(self):
        # his answer without its AddItem: the stage fails for its effect, the bridegroom never asked
        talks = ZAINAB_NEREVARINE_TALKS[:3] + (('Telvanni bride', 5603, a2_4('B3_ZainabBride', 50, ZAINAB_50)),) + \
            ZAINAB_NEREVARINE_TALKS[4:]
        v, line = judge(self.run_nerevarine(talks=talks))
        self.assertIn('(stage thong', line, '\n'.join(v.lines()))

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_nerevarine()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/zainab_nerevarine.aws',
            'dbg loadgame: loading file saves/files/zainab_nerevarine.aws', 'Game restored: Hors.'])


ERABENIMSUN_TASK_STEPS = 554  # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 57's places (Morrowind.esm; the maps the dev7 build's world manifest, world doors and room table give): the walk
# to Wolverine Hall over the land (the coordinator's route of 2026-12-20): Hleras Gidren's House's door in Sadrith Mora
# (cell 18,4, a waypoint), the Imperial Shrine's outer door in the fort's grounds (cell 18,3; to -16 -24 17 in the
# shrine, facing S) and the shrine's door into the hall (to 640 1016 3577, facing W); the Mages Guild's door (rung
# 27's), the guild guide Iniel; the Guild of Mages of Vivec's door to the Foreign Quarter Plaza (to
# -206.7 89.5 94.3 there, facing W) and the Plaza's west door out to the canton's top (to -1118.5 3103.7 856.3 of
# vivec_city, cell 3,-10, facing S); Adondasi Sadalvel's row to Molag Mar (cell 12,-8, map vf2010); the camp road's
# waypoints, the Telvanni worker's road from the camp to Molag Mar reversed (rocks and ash trees: the goto's kind word
# "thing"); the Wise Woman's yurt of the Erabenimsun camp, its door (to 4.0 49.7 -40.2 inside, facing E) and Manirai;
# the open world's locals the global less the cell's centre, over 4, the rooms' the master over 4 (no recentre)
MOLAG = 'Molag Mar Region'
VMAGES_OUT, FQ_WEST_OUT, MANIRAI_DOOR, MANIRAI_REF = 215079, 466322, 123910, 130640
GIDREN_DOOR, SHRINE_DOOR, SHRINE_HALL_DOOR, WH_GUILD_DOOR, INIEL_REF = 13359, 47976, 479599, 361234, 385404
MANIRAI_YURT, SHRINE = 'rifc8a9ce4a6', 'ri3b3af8cbbc'
ROOMS[MANIRAI_YURT] = "Erabenimsun Camp, Wise Woman's Yurt"
ROOMS[SHRINE] = 'Sadrith Mora, Wolverine Hall: Imperial Shrine'
PLACES[GIDREN_DOOR] = ('door', 'ex_t_door_02', 'vf2384', '18,4', AZURA, '-962 -704 210', '147704 34047 840')
PLACES[SHRINE_DOOR] = ('door', 'ex_imp_loaddoor_02', 'vf2380', '18,3', AZURA, '-668 -78 366', '148880 28360 1464')
PLACES[SHRINE_HALL_DOOR] = ('door', 'in_impsmall_loaddoor_01', SHRINE, None, None, '-80 -56 8', None)
BEHIND[SHRINE_DOOR] = (SHRINE, 'map %s, Interior, cell "Sadrith Mora, Wolverine Hall: Imperial Shrine", local -16 -24 '
                               '17, facing S' % SHRINE)
BEHIND[SHRINE_HALL_DOOR] = ('ri1fde52a8fa', 'map ri1fde52a8fa, Interior, cell "Sadrith Mora, Wolverine Hall", local 640 '
                                            '1016 3577, facing W')
PLACES[VMAGES_OUT] = ('door', 'in_velothismall_ndoor_01', 'vqi013', None, None, '16 80 -64', None)
PLACES[FQ_WEST_OUT] = ('door', 'Ex_V_cantondoor_01', 'vqi008', None, None, '-401 32 104', None)
PLACES[MANIRAI_DOOR] = ('door', 'ex_ashl_door_01', 'vf2099', '13,-1', MOLAG, '-104 24 168', '110176 -4000 673')
PLACES[MANIRAI_REF] = ('person', 'manirai', MANIRAI_YURT, None, None, '-26 106 -82', None)
BEHIND[VMAGES_OUT] = ('vqi008', 'map vqi008, Interior, cell "Vivec, Foreign Quarter Plaza", local -207 89 94, facing W')
BEHIND[FQ_WEST_OUT] = ('vivec_city', 'map vivec_city, Exterior, cell 3,-10 (Ascadian Isles Region), local -1118 3104 '
                                     '856, global 28294 -79745 3358, facing S')
BEHIND[MANIRAI_DOOR] = (MANIRAI_YURT, 'map %s, Interior, cell "Erabenimsun Camp, Wise Woman\'s Yurt", local 4 50 -40, '
                                      'facing E' % MANIRAI_YURT)
# the camp road, from Molag Mar north (the waypoint, its object, map, cell, local, global)
ERABENIMSUN_ROAD = (
    (392798, 'terrain_rock_ma_54', 'vf2081', '13,-7', '-470 -78 606', '108710 -53559 2426'),
    (392667, 'flora_ashtree_04', 'vf2085', '13,-6', '-69 -7 726', '110317 -45083 2903'),
    (385995, 'flora_ashtree_05', 'vf2089', '13,-5', '-312 -206 272', '109344 -37687 1087'),
    (385984, 'terrain_rock_ma_5a', 'vf2089', '13,-5', '-441 562 137', '108827 -34614 550'),
    (389203, 'terrain_rock_ma_54', 'vf2090', '13,-4', '-255 715 409', '109573 -25812 1638'),
    (389125, 'terrain_rock_ma_55', 'vf2091', '13,-3', '-550 599 201', '108392 -18086 806'),
    (389066, 'terrain_rock_ma_5a', 'vf2095', '13,-2', '-826 44 435', '107287 -12110 1740'))
for _ref, _oid, _map, _cell, _local, _glob in ERABENIMSUN_ROAD:
    PLACES[_ref] = ('thing', _oid, _map, _cell, MOLAG, _local, _glob)
# Manirai's "Nerevarine prophecies" (its Continue row) and its row (B4_KillWarLovers 5), goodbye (the model's INFO
# numbers; the master's text of the journal index)
ERABENIMSUN_5 = ('I told the Erabenimsun wise woman Manirai that I wish to be named Nerevarine by her tribe. She said this '
                 'will never happen, not while Ashkhan Ulath-Pal and his supporters live. She says that if I want to be '
                 'Nerevarine of the Erabenimsun, I must kill Ulath-Pal and his supporters, the gulakhans Ahaz, Ranabi, and '
                 'Ashu-Ahhe. Then I must raise Gulakhan Han-Ammu to Ashkhan. Ashkhan Han-Ammu would then name me '
                 'Nerevarine Erabenimsun.')
ERABENIMSUN_TASK_TALKS = (
    ('Nerevarine prophecies', 5701, []),
    ('Nerevarine prophecies', 5702, a2_4('B4_KillWarLovers', 5, ERABENIMSUN_5)),
    (None, -1, []),
)
TITLES.setdefault('B4_KillWarLovers', 'Erabenimsun Nerevarine')
# the guild guide's menu in the runs from rung 33 on (ToldRun: the menus of RIDES before the boat of rung 31)
RIDES['Iniel'] = tuple(STRIDER_ROWS['Iniel'])


class ErabenimsunTaskRun(ZainabNerevarineRun):
    """ZainabNerevarineRun from Kaushad's yurt, no one following: the yurt's door out, the run back to Vos' dock,
    Sedyni Veran's boat to Sadrith Mora, the run up through the town to Wolverine Hall's grounds over the land (two map
    borders), the Imperial Shrine's two doors and the Mages Guild's, the guild guide
    Iniel's ride to the Guild of Mages of Vivec, the guild's door and the Plaza's west door, the run down to Adondasi
    Sadalvel, his strider to Molag Mar, the camp road's runs (six map borders) and the Wise Woman's yurt's door,
    Manirai's answer and its row (ERABENIMSUN_TASK_TALKS); kept as the named save file erabenimsun_task."""

    def __init__(self, **kw):
        kw.setdefault('talks', ERABENIMSUN_TASK_TALKS)
        super().__init__(**kw)


class ErabenimsunTaskTests(unittest.TestCase):
    """Rung 57 as a waypoint entry (quests/main/from_zainab_nerevarine_to_erabenimsun_task): from the named save
    zainab_nerevarine in Kaushad's yurt, by paid travel to the Erabenimsun camp (Sedyni Veran's boat to Sadrith Mora, the
    guild guide Iniel to the Guild of Mages of Vivec, Adondasi Sadalvel's silt strider to Molag Mar, every fare from the
    purse the rung carries), on foot north over six map borders to the Wise Woman's yurt, Manirai's "Nerevarine
    prophecies" and its Continue (B4_KillWarLovers 5), kept over erabenimsun_task."""

    SAVED = {'map': KAUSHAD_YURT,
             'journal': dict(ZainabNerevarineTests.SAVED['journal'], B3_ZainabBride=60),
             'items': dict(ZainabNerevarineTests.SAVED['items'], gold_001=saved_gold(ERABENIMSUN_TASK), thong=1,
                           exquisite_shirt_01_wedding=1)}
    RIDES = (('boatsadrith', 'Travel to Sadrith Mora'), ('guidevivec', 'Travel to Vivec, Guild of Mages'),
             ('stridermolag', 'Travel to Molag Mar'))

    def run_task(self, **kw):
        return ErabenimsunTaskRun(quest=ERABENIMSUN_TASK, total=ERABENIMSUN_TASK_STEPS,
                                  saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = tqp.MiloFreedTests.assertFailsOutside

    def pass_line(self):
        return held_by([], 'the road 22 legs, 22 without a teleport; services used: %s' % ', '.join(
            '%s (%s, %d gold)' % (st, what, stage_fare(ERABENIMSUN_TASK, st)) for st, what in self.RIDES))

    def test_the_waypoint_starts_from_the_named_file_rung_56_leaves(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(ERABENIMSUN_TASK)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'zainab_nerevarine', 'from': ZAINAB_NEREVARINE,
                                                'file': True})
        self.assertEqual(e['header']['saves'], ['erabenimsun_task'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ERABENIMSUN_TASK + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[ERABENIMSUN_TASK]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), ERABENIMSUN_TASK_STEPS)
        kept56 = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_zainab_nerevarine.awdbg')
                  if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_zainab_nerevarine.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the start reads what rung 56 keeps (its 60 read there by dbg quest)
        self.assertEqual(start - kept56, {'assert journal B3_ZainabBride = 60'})
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_erabenimsun_task.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        self.assertEqual(again ^ kept56, {'assert map %s' % KAUSHAD_YURT, 'assert map %s' % MANIRAI_YURT})
        # what the later rungs need kept: the Shadow Shield, the Moon-and-Star, the Quality Levitation, the Thong
        for item in ('shadow_shield', 'moon_and_star', 'p_levitation_q', 'thong'):
            self.assertIn('assert item %s = 1' % item, again)
        texts = [t for _, t in steps]
        # the three Travel rows and Manirai's, her window closed by its goodbye; no item given, journal set, lock
        # opened, persuasion, disposition, cast, AI package set, barter or teleport
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['service:travel', 'service:travel', 'service:travel', 'topic:nerevarine_prophecies',
                                 'choice:1', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or 'kill' in t.lower()
                          and not t.startswith(('waitfor line "killed, ', 'assert journal ', 'dbg quest ',
                                                'waitfor line "(B4_KillWarLovers)', 'waitfor journal ',
                                                'dbg screenshot journal-killwarlovers', 'echo ladder ')) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory give', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg magic', 'dbg barter'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'dbg rest', 'set gamehour', 'addtopic',
                                                            'dbg topic', 'dbg unlock', 'dbg doorlocks', 'dbg god',
                                                            'dbg vanish', 'aw_placed aim', 'dbg aim', 'positioncell',
                                                            'dbg fly', 'dbg travel walk', 'dbg inventory use',
                                                            'dbg consume', 'dbg npcloot', 'dbg lockpick'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()
                          or '->moddisposition' in t.lower() or '->setdisposition' in t.lower() or 'persuade:' in t
                          or '->ai' in t.lower() or '->position' in t.lower() or '->setpos' in t.lower()])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot and by the run key but for the paid rides; the purse read from the console at the start, before and
        # after each ride and before the save
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount'))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]

        def ride(ref, row, mp):
            return ['player->getitemcount gold_001', 'dbg interact ref %d walk path' % ref, 'dbg travel ride %s' % row,
                    'waitfor map %s timeout 300' % mp, 'player->getitemcount gold_001']

        def door(ref, mp):
            return ['dbg goto ref %d walk path' % ref, 'dbg interact ref %d walk path' % ref,
                    'waitfor map %s timeout 300' % mp]
        self.assertEqual(way, ['player->getitemcount gold_001'] + door(KAUSHAD_OUT, 'vf1738') + [
            'dbg goto ref %d run path' % ref for ref in (WICKWHEAT, VOS_SIGN, SEDYNI_REF)] +
            ride(SEDYNI_REF, 'sadrith mora', 'vf2332') +
            ['dbg goto ref %d run path' % ref for ref in (GIDREN_DOOR, SHRINE_DOOR)] + door(SHRINE_DOOR, SHRINE) +
            door(SHRINE_HALL_DOOR, 'ri1fde52a8fa') + door(WH_GUILD_DOOR, 'rib0a7ba650e') +
            ['dbg goto ref %d walk path' % INIEL_REF] + ride(INIEL_REF, 'vivec guild of mages', 'vqi013') +
            door(VMAGES_OUT, 'vqi008') + door(FQ_WEST_OUT, 'vivec_city') + ['dbg goto ref %d run path' % ADONDASI_REF] +
            ride(ADONDASI_REF, 'molag mar', 'vf2010') +
            ['dbg goto ref %d run path' % row[0] for row in ERABENIMSUN_ROAD] +
            ['dbg goto ref %d run path' % MANIRAI_DOOR] + door(MANIRAI_DOOR, MANIRAI_YURT) +
            ['dbg interact ref %d walk path' % MANIRAI_REF, 'player->getitemcount gold_001'])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (WICKWHEAT, VOS_SIGN, SEDYNI_REF, GIDREN_DOOR, SHRINE_DOOR, ADONDASI_REF, MANIRAI_DOOR) + tuple(
                row[0] for row in ERABENIMSUN_ROAD):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (KAUSHAD_OUT, SHRINE_HALL_DOOR, WH_GUILD_DOOR, INIEL_REF, VMAGES_OUT, FQ_WEST_OUT, MANIRAI_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[ERABENIMSUN_TASK]['stages'] if s['kind'] == 'road'], [1] * 5)
        # the camp road is the Telvanni worker's from the camp to Molag Mar, its waypoints in the other order
        calls = [t for _, t in script_lines(ROOT / 'tests' / 'macros' / (ERABENIMSUN_TASK + '.awdbg'))]
        camp = [int(t.split()[5]) for t in calls if t.startswith('call quests/main/seg_logged_run_leg camp ')]
        self.assertEqual(camp, [row[0] for row in ERABENIMSUN_ROAD] + [MANIRAI_DOOR])
        # the way to Wolverine Hall is over the land (the coordinator's route of 2026-12-20): the hall's two runs to
        # Hleras Gidren's House's door and the Imperial Shrine's outer door, then the shrine's two doors and the Mages
        # Guild's; never the swim over the strait (Wolverine Hall's ground door 47977 by the water, the slaughterfish
        # beside the line), and the run legs fight back what attacks
        hall = [t.split()[2:6] for t in calls if t.startswith(('call quests/main/seg_logged_run_leg hall ',
                                                                'call quests/main/seg_walked_door_leg hall '))]
        self.assertEqual(hall, [['hall', '1', '5', str(GIDREN_DOOR)], ['hall', '2', '5', str(SHRINE_DOOR)],
                                ['hall', '3', '5', str(SHRINE_DOOR)], ['hall', '4', '5', str(SHRINE_HALL_DOOR)],
                                ['hall', '5', '5', str(WH_GUILD_DOOR)]])
        self.assertFalse([t for t in calls if 'swim' in t or ' 47977 ' in t])
        leg = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_logged_run_leg.awdbg')]
        self.assertIn('dbg fightallhostiles once', leg)

    def test_the_fares_are_the_rows_and_the_purse_pays_them(self):
        # the three rows ridden, as the master's travel records give them; the ledger takes each as its speaker asks it
        self.assertEqual(STRIDER_ROWS['Sedyni Veran'][0], ('Sadrith Mora', 'vf2332', 21, 5))
        self.assertEqual(STRIDER_ROWS['Iniel'][2], ('Vivec, Guild of Mages', 'vqi013', 10, 0))
        self.assertEqual(STRIDER_ROWS['Adondasi Sadalvel'][2], ('Molag Mar', 'vf2010', 18, 4))
        rows = dict(ledger(ERABENIMSUN_TASK))[ERABENIMSUN_TASK]
        self.assertEqual([(st, c) for st, c, _, _ in rows],
                         [(st, -stage_fare(ERABENIMSUN_TASK, st)) for st, _ in self.RIDES])
        self.assertGreaterEqual(rows[-1][3], 0)
        # the start's and the end's purse echoed beside the console's
        for seg, where, purse in (('seg_from_zainab_nerevarine', 'start', saved_gold(ERABENIMSUN_TASK)),
                                  ('seg_kept_erabenimsun_task', 'end', rows[-1][3])):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            said = [t for t in lines if t.startswith('echo the gold ledger carries ')]
            self.assertEqual(len(said), 1, seg)
            self.assertTrue(said[0].startswith('echo the gold ledger carries %d gold at the rung\'s %s' % (purse, where)),
                            said)
            self.assertEqual(lines[lines.index(said[0]) + 1], 'player->getitemcount gold_001')

    def test_the_rides_are_paid_for_any_total_rung_51s_bribes_took(self):
        # the game's rolls decide rung 51's bribes: with the most they could take, the purse still pays the three rides
        paid = BRIBES_PAID[(SAFE, 'hlireni')] * ql.BRIBE['persuade:bribe10']
        most = (saved_gold(SAFE) // 10) * 10
        rows = dict(ledger(ERABENIMSUN_TASK))[ERABENIMSUN_TASK]
        self.assertGreaterEqual(min(purse for _, _, _, purse in rows) - (most - paid), 0, rows)

    def test_the_rung_passes_with_manirais_task(self):
        lines = self.run_task()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] + ['reached'] * 5 + ['door used'] * 3 + [
            'reached'] + ['door used'] * 2 + ['reached'] * 9 + ['door used'])
        # the open world's map borders walked over: the three back to Vos, the two from the dock up through the town into
        # Wolverine Hall's grounds, then the camp road's seven (its fourth leg inside map vf2089)
        self.assertEqual([lg['route'].split(', 2 plans, ')[-1] for lg in v.legs if ' map border' in lg['route']], [
            '1 map border walked over (%s to %s)' % pair for pair in (
                ('vf1738', 'vf1854'), ('vf1854', 'vf1982'), ('vf1982', 'vf2052'), ('vf2332', 'vf2384'),
                ('vf2384', 'vf2380'),
                ('vf2010', 'vf2081'), ('vf2081', 'vf2085'), ('vf2085', 'vf2089'), ('vf2089', 'vf2090'),
                ('vf2090', 'vf2091'), ('vf2091', 'vf2095'), ('vf2095', 'vf2099'))])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage, rung in (('task', 6), ('task', 7), ('taskkept', 9)):
            self.assertIn((stage, rung), rungs)
        ups = [int(x.split()[-1].rstrip(')')) for x in lines
               if x.startswith('Event: Journal updated (id: B4_KillWarLovers')]
        self.assertEqual(ups, [5])
        quest = [x for x in lines if x.startswith('Erabenimsun Nerevarine (B4_KillWarLovers): stage ')]
        self.assertEqual(quest, ['Erabenimsun Nerevarine (B4_KillWarLovers): stage 5 now, active; 6 stages'])
        # the purse read at the start, before and after each ride, and at the end: the ledger's rows
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse = self.SAVED['items']['gold_001']
        after = [purse - sum(stage_fare(ERABENIMSUN_TASK, st) for st, _ in self.RIDES[:k + 1]) for k in range(3)]
        self.assertEqual(gold, [purse, purse, after[0], after[0], after[1], after[1], after[2], after[2]])
        self.assertEqual(after[2], dict(ledger(ERABENIMSUN_TASK))[ERABENIMSUN_TASK][-1][3])

    def test_the_walk_to_wolverine_hall_never_reached_fails_its_leg(self):
        # the run on from Hleras Gidren's House's door to the Imperial Shrine's gives up four times: the hall's second
        # leg fails by name, never a teleport, the guide never reached
        lines = self.run_task(change={('dbg goto ref %d run path' % SHRINE_DOOR, i): {
            'out': goto(SHRINE_DOOR, 'failed: no route')} for i in range(1, 5)})
        self.assertFails(lines, 2, 'hall', 'leg 2 of 5', 'goto: done: failed: no route')
        self.assertFalse([x for x in lines if x.startswith('interact: start: person iniel')])

    def test_a_camp_road_leg_that_takes_the_teleport_fails_the_road(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a leg the goto finished by its teleport is no played leg
        ref = ERABENIMSUN_ROAD[3][0]
        lines = self.run_task(change={('dbg goto ref %d run path' % ref, 1): {
            'out': goto(ref, 'reached', 'teleport-assisted')}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 2 '), '\n'.join(v.lines()))
        self.assertIn('(stage camp)', line)

    def test_too_little_gold_for_the_strider_stops_the_ride(self):
        # a purse short of Adondasi Sadalvel's fare after the boat and the guide: the menu refuses the ride, the run
        # stops there, Molag Mar never reached
        short = stage_fare(ERABENIMSUN_TASK, 'boatsadrith') + stage_fare(ERABENIMSUN_TASK, 'guidevivec') + \
            stage_fare(ERABENIMSUN_TASK, 'stridermolag') - 1
        lines = self.run_task(saved=dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=short)))
        self.assertIn('travel: ride: FAILED: "Molag Mar": You do not have enough gold.', lines)
        v, line = judge(lines)
        self.assertIn('(stage stridermolag', line, '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: door ex_ashl_door_01')])

    def test_manirai_without_the_journal_fails_the_task(self):
        # her row without its Journal: the stage fails for its journal, nothing kept
        talks = ERABENIMSUN_TASK_TALKS[:1] + (('Nerevarine prophecies', 5702, []),) + ERABENIMSUN_TASK_TALKS[2:]
        lines = self.run_task(talks=talks)
        self.assertFails(lines, 7, 'task', 'step failed: waitfor journal B4_KillWarLovers = 5')
        self.assertFalse([x for x in lines if x.startswith('dbg savegame: ')])

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_task()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/erabenimsun_task.aws',
            'dbg loadgame: loading file saves/files/erabenimsun_task.aws', 'Game restored: Hors.'])


WAR_LOVERS_STEPS = 539   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 58's places (Morrowind.esm; the maps the dev7 build's world doors and room table give): the yurts of the
# Erabenimsun camp (cell 13,-1, map vf2099): Manirai's door out (to -213 47 159 outside), Ranabi's yurt's door (to 39 -34
# -11 inside) and his door out (to -340 233 158), Ashu-Ahhe's (to 23 95 -44; out to -378 274 158), the Ashkhan's (to
# 0 94 -45; out to -357 324 158); the war leaders where the master places them; the open world's locals the global less
# the cell's centre, over 4, the rooms' the master over 4 (no recentre)
RANABI_YURT, ASHU_YURT, ASHKHAN_YURT = 'ri782c68d910', 'rie8ae506883', 'ri82372b4643'
MANIRAI_OUT, RANABI_DOOR, RANABI_OUT, ASHU_DOOR, ASHU_OUT, ASHKHAN_DOOR, ASHKHAN_OUT = (130584, 123962, 130643, 123904,
                                                                                    130681, 123900, 130719)
RANABI_REF, ASHU_REF, ULATH_REF, AHAZ_REF = 130678, 130717, 130778, 130780
ROOMS[RANABI_YURT] = "Erabenimsun Camp, Ranabi's Yurt"
ROOMS[ASHU_YURT] = "Erabenimsun Camp, Ashu-Ahhe's Yurt"
ROOMS[ASHKHAN_YURT] = "Erabenimsun Camp, Ashkhan's Yurt"
PLACES[MANIRAI_OUT] = ('door', 'in_ashl_door_01', MANIRAI_YURT, None, None, '4 112 -40', None)
PLACES[RANABI_DOOR] = ('door', 'ex_ashl_door_02', 'vf2099', '13,-1', MOLAG, '-371 154 159', '109109 -3480 636')
PLACES[RANABI_OUT] = ('door', 'in_ashl_door_02', RANABI_YURT, None, None, '24 -8 -5', None)
PLACES[ASHU_DOOR] = ('door', 'ex_ashl_door_02', 'vf2099', '13,-1', MOLAG, '-459 259 159', '108756 -3058 636')
PLACES[ASHU_OUT] = ('door', 'in_ashl_door_02', ASHU_YURT, None, None, '7 121 -37', None)
PLACES[ASHKHAN_DOOR] = ('door', 'ex_ashl_door_02', 'vf2099', '13,-1', MOLAG, '-408 387 159', '108958 -2550 636')
PLACES[ASHKHAN_OUT] = ('door', 'in_ashl_door_02', ASHKHAN_YURT, None, None, '-1 113 -39', None)
PLACES[RANABI_REF] = ('person', 'ranabi', RANABI_YURT, None, None, '-9 23 -31', None)
PLACES[ASHU_REF] = ('person', 'ashu-ahhe', ASHU_YURT, None, None, '31 156 -64', None)
PLACES[ULATH_REF] = ('person', 'ulath-pal', ASHKHAN_YURT, None, None, '28 137 -67', None)
PLACES[AHAZ_REF] = ('person', 'ahaz', ASHKHAN_YURT, None, None, '-28 125 -63', None)


def camp(local, glob, facing):
    return 'map vf2099, Exterior, cell 13,-1 (%s), local %s, global %s, facing %s' % (MOLAG, local, glob, facing)


def yurt(room, local, facing):
    return 'map %s, Interior, cell "%s", local %s, facing %s' % (room, ROOMS[room], local, facing)


BEHIND[MANIRAI_OUT] = ('vf2099', camp('-213 47 159', '109740 -3908 634', 'W'))
BEHIND[RANABI_DOOR] = (RANABI_YURT, yurt(RANABI_YURT, '39 -34 -11', 'W'))
BEHIND[RANABI_OUT] = ('vf2099', camp('-340 233 158', '109232 -3164 631', 'N'))
BEHIND[ASHU_DOOR] = (ASHU_YURT, yurt(ASHU_YURT, '23 95 -44', 'N'))
BEHIND[ASHU_OUT] = ('vf2099', camp('-378 274 158', '109080 -3001 632', 'NE'))
BEHIND[ASHKHAN_DOOR] = (ASHKHAN_YURT, yurt(ASHKHAN_YURT, '0 94 -45', 'N'))
BEHIND[ASHKHAN_OUT] = ('vf2099', camp('-357 324 158', '109165 -2801 632', 'E'))
# the war leaders' bodies (their NPC_ inventories, Morrowind.esm, record ids in lower case; none carries gold): what
# dbg npcloot finds on them
WAR_BODIES = {
    RANABI_REF: {'racerbeak': 1, 'robe_of_erur_dan': 1, 'common_shirt_01_e': 1, 'common_pants_01_e': 1,
                 'bonedancer gauntlet': 1, 'boneweave gauntlet': 1, 'chitin boots': 1, 'netch_leather_pauldron_right': 1,
                 'netch_leather_pauldron_left': 1, 'chitin cuirass': 1, 'p_restore_health_c': 2},
    ASHU_REF: {'chitin war axe': 1, 'common_shirt_01_e': 1, 'bonemold_towershield': 1, 'bonemold_boots': 1,
               'bonemold_greaves': 1, 'bonemold_gah-julan_pauldron_r': 1, 'bonemold_gah-julan_pauldron_l': 1,
               'mountain spirit': 1, 'p_restore_health_c': 2},
    ULATH_REF: {'war_axe_airan_ammu': 1, 'expensive_shirt_01': 1, 'expensive_pants_01': 1, 'bonemold_bracer_right': 1,
                'bonemold_bracer_left': 1, 'bonemold_shield': 1, 'bonemold_boots': 1, 'bonemold_cuirass': 1},
    AHAZ_REF: {'wind of ahaz': 1, 'heart_of_fire': 1, 'common_shirt_01_e': 1, 'common_pants_02': 1,
               'bonemold_bracer_right': 1, 'bonemold_bracer_left': 1, 'bonemold_boots': 1}}
WAR_NAMES = {RANABI_REF: ('ranabi', 'Ranabi'), ASHU_REF: ('ashu-ahhe', 'Ashu-Ahhe'), ULATH_REF: ('ulath-pal', 'Ulath-Pal'),
             AHAZ_REF: ('ahaz', 'Ahaz')}
# the things the rung takes and their weights (Morrowind.esm: ARMO AODT, WEAP WPDT, CLOT CTDT, ALCH ALDT), for the load
# dbg inventory kinds reads; the things the model's save erabenimsun_task holds (WarLoversTests.SAVED's items at their
# record weights: the silver war axe 19.2, the Shadow Shield 15, the Fireblade 8, ten Standard Restore Health 7.5, the
# clothes and rings 8.2, the scrolls 2.2, the notes and books 2.0, the Quality Rising Force 0.5, the keys nothing) weigh
# 62.6: the model's start; the run reads the real load
WAR_WEIGHTS = {'robe_of_erur_dan': 3, 'racerbeak': 4, 'bonedancer gauntlet': 1, 'boneweave gauntlet': 1,
               'p_restore_health_c': 1, 'mountain spirit': 24, 'bonemold_greaves': 13.4, 'bonemold_boots': 16,
               'bonemold_gah-julan_pauldron_r': 8, 'bonemold_gah-julan_pauldron_l': 8, 'bonemold_towershield': 13,
               'chitin war axe': 12, 'war_axe_airan_ammu': 14.4, 'bonemold_cuirass': 24, 'bonemold_shield': 10,
               'bonemold_bracer_right': 4, 'bonemold_bracer_left': 4, 'heart_of_fire': 1, 'wind of ahaz': 12,
               'seizing': 1}
KIT_LOAD = 62.6
# what the model's run of rung 58 takes from the four bodies (WAR_BODIES, less Ahaz's bracers and boots and the clothes)
WAR_TAKEN = {'robe_of_erur_dan': 1, 'racerbeak': 1, 'bonedancer gauntlet': 1, 'boneweave gauntlet': 1,
             'p_restore_health_c': 4, 'mountain spirit': 1, 'bonemold_greaves': 1, 'bonemold_boots': 2,
             'bonemold_gah-julan_pauldron_r': 1, 'bonemold_gah-julan_pauldron_l': 1, 'bonemold_towershield': 1,
             'chitin war axe': 1, 'war_axe_airan_ammu': 1, 'bonemold_cuirass': 1, 'bonemold_shield': 1,
             'bonemold_bracer_right': 1, 'bonemold_bracer_left': 1, 'heart_of_fire': 1, 'wind of ahaz': 1}
# the taunts' tries (the model's run): each conversation's tries, (success, the disposition's change), the speaker
# attacking on its last when ATTACKS (the game's rules: a success raises the Fight by at least 10 and lowers the
# disposition, AW_MwscriptSpeakerAggro after each try)
TAUNTS = {'ranabi': [((True, -6), (False, 0), (True, -6), (True, -5), (False, 0), (True, -5))],
          'ashu-ahhe': [((True, -5), (True, -5), (False, 0), (True, -6), (True, -5), (False, 0), (True, -6))],
          'ahaz': [((True, -4), (True, -5))]}
# Ulath-Pal's "Nerevarine prophecies" (B4_KillWarLovers 1 or more: SetFight 100, SetDisposition 0), goodbye: he attacks
# as the talk ends (the model's INFO number)
WAR_LOVERS_TALKS = (
    ('Nerevarine prophecies', 5801, []),
    (None, -1, []),
)


class WarLoversRun(ErabenimsunTaskRun):
    """ErabenimsunTaskRun in Manirai's yurt: the doors of the Erabenimsun camp's yurts walked to and used; the war
    leaders taunted on the Persuasion window (TAUNTS: each conversation's tries; NEVER: a speaker who never attacks, his
    tries all failures; a conversation ended by the try limit closed by its goodbye), the attack its conversation causes
    (aw_events.c on_attack), Ulath-Pal's answer and its attack as the talk ends (JOINS: Ahaz fights beside him, else he
    stays out until taunted); dbg fightallhostiles takes on whoever attacked (each read dead after it; the first death
    runs WarLoverKill, B4_WarLoverKill 1), each killed by the player (OTHER: the references another hand killed, no line
    of the player's kill: quest_ladder_data.died); their bodies (WAR_BODIES; BARE: things not on a body) searched by dbg
    npcloot; the pieces put on with the inventory window's own keys; the load read by dbg inventory kinds (KIT_LOAD and
    the things taken) and the Strength (STRENGTH); kept as the named save file war_lovers_dead."""

    def __init__(self, never=(), joins=True, bare=(), strength=60, other=(), **kw):
        kw.setdefault('talks', WAR_LOVERS_TALKS)
        self.other = set(other)
        super().__init__(**kw)
        self.never, self.joins, self.strength = set(never), joins, strength
        self.bodies = {r: dict(b) for r, b in WAR_BODIES.items()}
        for ref, item in bare:
            self.bodies[ref].pop(item, None)
        self.war_dead, self.foes, self.disp, self.conversations = set(), [], {}, {}

    def attack(self, ref):
        """The speaker's attack its conversation caused (aw_events.c on_attack): the window closed, the fight on."""
        who = WAR_NAMES[ref][0]
        self.game.update(hostile=True, screen='game')
        if ref not in self.foes:
            self.foes.append(ref)
        return 'Event: Attack (attacker: %s, reference %d, at local %s; cause: its conversation (Fight 100, rating 104 ' \
               'at 40 units); at %s)' % (who, ref, PLACES[ref][5], self.place(ref))

    def taunt(self, word):
        """dbg autodialogue guided persuade:taunt max M (aw_autodial_rules.c persuade_find, persuade_released,
        persuade_stop and persuade_done): the page opened, a try line each, the attack closing the window (the step's
        OK: the speaker attacks, the conversation closed) or the try limit (its Back)."""
        g = self.game
        ref = g['speaker_ref']
        who = WAR_NAMES[ref][0]
        most = int(re.match(r'^persuade:taunt max (\d+)$', word).group(1))
        sid = 'persuade:taunt'
        k = self.conversations.get(who, 0)
        self.conversations[who] = k + 1
        plan = TAUNTS[who][k] if who not in self.never and k < len(TAUNTS[who]) else ((False, 0),) * most
        start = disp = self.disp.get(who, 50)
        out = ['Autodialogue: guided, 1 step: %s' % sid,
               'Autodialogue: conversation open (%s), generation 1' % g['speaker'],
               'Autodialogue step 1/1 %s (persuade:entry): the persuasion page open, generation 2' % sid]
        attacks = who not in self.never and k < len(TAUNTS[who])
        for t, (won, rise) in enumerate(plan[:most], 1):
            last = attacks and t == len(plan)
            if last:
                out.append(self.attack(ref))
            out.append('Autodialogue step 1/1 %s: try %d/%d: Taunt: %s, disposition %d to %d%s' % (
                sid, t, most, 'success' if won else 'failure', disp, disp + rise, ', the speaker attacks' if last else ''))
            disp += rise
        tries = min(len(plan), most)
        self.disp[who] = disp
        why, after = ('the speaker attacks', 'the conversation closed') if attacks else (
            'the try limit (max %d)' % most, 'the persuasion page closed by its Back')
        return out + ['Autodialogue step 1/1 %s: stopped after %d tr%s: %s, disposition %d to %d' % (
                          sid, tries, 'y' if tries == 1 else 'ies', why, start, disp),
                      'Autodialogue step 1/1 %s: OK: %s, disposition %d to %d in %d tr%s, %s, generation 3' % (
                          sid, why, start, disp, tries, 'y' if tries == 1 else 'ies', after),
                      'Autodialogue: done: OK (1 step, %s)' % g['speaker']]

    def loot(self, ref, items):
        """dbg npcloot REF ITEM... on a war leader's body (engine/aga/src/aw_fight.c, HuleeyaRun's form)."""
        who, name = WAR_NAMES[ref]
        g = self.game
        first = 'dbg npcloot: %s (reference %d, %s), 33 units away; the limit 60 s' % (name, ref, who)
        at = 'dbg npcloot: at %s; %s at %s' % (self.place(ref), name, PLACES[ref][5])
        if who not in self.war_dead:
            return [first, 'dbg npcloot: FAILED: %s (reference %d) here but not dead' % (name, ref), at]
        body = self.bodies[ref]
        out = [first, 'dbg npcloot: %s\'s body is open: %d items (%d kinds)' % (name, sum(body.values()), len(body))]
        taken, missing = [], 0
        for item in items:
            if item not in body:
                out.append('dbg npcloot: %s is not on %s\'s body' % (item, name))
                missing += 1
                continue
            n = body.pop(item)
            out.append('Event: Item added (id: %s, count %d, now %d)' % (item, n, g['items'].get(item, 0) + n))
            taken.append(n)
        if body:
            out.append('dbg npcloot: %s\'s body keeps %d items' % (name, sum(body.values())))
        counts = '0 swings, 0 hits, 0 misses, 0 health dealt, 0 taken, 0 blocked, 0 heals; looted %d item%s (%d kind%s)' \
                 % (sum(taken), '' if sum(taken) == 1 else 's', len(taken), '' if len(taken) == 1 else 's')
        if missing:
            return out + ['dbg npcloot: FAILED: %s (reference %d) an item is not on the body after 6.2 s: %s; normal '
                          'play' % (name, ref, counts), at]
        return out + ['dbg npcloot: OK: %s (reference %d) looted after 6.2 s: %s; normal play' % (name, ref, counts), at]

    def fight(self):
        """dbg fightallhostiles once: whoever attacked (with Ulath-Pal, Ahaz when JOINS), killed; the first death's
        WarLoverKill (OnDeath: Journal B4_WarLoverKill 1)."""
        g = self.game
        foes = list(self.foes)
        if ULATH_REF in foes and self.joins and AHAZ_REF not in foes and 'ahaz' not in self.war_dead:
            foes.append(AHAZ_REF)
        out = ['dbg fightallhostiles: enemy %d: %s (reference %d, npc), 90 units away' % (k, WAR_NAMES[r][1], r)
               for k, r in enumerate(foes, 1)]
        for r in foes:
            out += died(WAR_NAMES[r][0], r, 'other' if r in self.other else 'player')
            if not self.war_dead:
                out.append('Event: Journal updated (id: B4_WarLoverKill, index 1)')
            self.war_dead.add(WAR_NAMES[r][0])
        self.foes, g['hostile'] = [], False
        n = len(foes)
        return out + ['dbg fightallhostiles: OK: all enemies down after 64.0 s: %d enem%s, %d killed, 0 failed: 41 swings, '
                      '29 hits, 12 misses, 260 health dealt, 71 taken, 3 blocked, 2 heals; once' % (
                          n, 'y' if n == 1 else 'ies', n)]

    def command(self, text, n):
        g = self.game
        if text.startswith('dbg autodialogue guided persuade:taunt '):
            return self.taunt(text.split(' ', 3)[3])
        if text == 'dbg autodialogue guided goodbye' and g.get('speaker_ref') in (RANABI_REF, ASHU_REF, AHAZ_REF):
            # a taunt's conversation ended by its try limit, closed (aw_dialwin.c closed: the raised Fight read again)
            g['screen'] = 'game'
            return ['Autodialogue: guided, 1 step: button:goodbye',
                    'Autodialogue: conversation open (%s), generation 4' % g['speaker'],
                    'Autodialogue step 1/1 button:goodbye: OK: the conversation closed',
                    'Autodialogue: done: OK (1 step, %s)' % g['speaker']]
        if text == 'dbg autodialogue guided goodbye' and g.get('speaker_ref') == ULATH_REF:
            return super().command(text, n) + [self.attack(ULATH_REF)]   # his answer's SetFight 100 at the talk's end
        if text.startswith('dbg fightallhostiles') and self.foes:
            return self.fight()
        m = re.match(r'^dbg npcloot (\d+) (.+)$', text)
        if m and int(m.group(1)) in WAR_BODIES:
            return self.loot(int(m.group(1)), shlex.split(m.group(2)))
        if text == 'dbg inventory kinds':   # aw_inventory.c: the item table and the load (AW_ItemsBurden)
            items = g['items']
            kinds = sum(1 for c in items.values() if c > 0)
            load = KIT_LOAD + sum(w * items.get(i, 0) for i, w in WAR_WEIGHTS.items())
            return ['DIAGNOSTIC item table: %d kinds carried, %d rows, 2 blocks of 32, names 610 of 4096 bytes, 8192 '
                    'bytes; load %.2f' % (kinds, kinds, load)]
        if text == 'player->getstrength':   # aw_mwconsole.c, the console's form
            return ['getstrength -> %d' % self.strength]
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' timeout [0-9.]+$', '', cond)
        m = re.match(r'^(dead|alive) "(ranabi|ashu-ahhe|ulath-pal|ahaz)"$', c)
        if m:
            dead = m.group(2) in self.war_dead
            return dead == (m.group(1) == 'dead'), '%s: %s' % (
                m.group(2), 'dead (dead count 1)' if dead else 'alive (dead count 0)')
        return super().condition(cond, out)


class WarLoversTests(unittest.TestCase):
    """Rung 58 as a waypoint entry (quests/main/from_erabenimsun_task_to_war_lovers_dead): from the named save
    erabenimsun_task in Manirai's yurt, the war-loving Erabenimsun killed in their yurts: Ranabi and Ashu-Ahhe taunted on
    the Persuasion window until each attacks, fought and their bodies searched, Ashu-Ahhe's greaves and pauldrons put on;
    Ulath-Pal's answer to the Nerevarine prophecies (he attacks as the talk ends), fought with Ahaz if he joins (else
    Ahaz taunted and fought after), their gear taken, Ulath-Pal's cuirass and bracers put on; the load held to Strength x
    5 and the things rung 60 sells carried unworn; kept over war_lovers_dead."""

    SAVED = {'map': MANIRAI_YURT,
             'journal': dict(ErabenimsunTaskTests.SAVED['journal'], B4_KillWarLovers=5),
             'items': dict(ErabenimsunTaskTests.SAVED['items'], gold_001=saved_gold(WAR_LOVERS))}

    def run_war(self, **kw):
        return WarLoversRun(quest=WAR_LOVERS, total=WAR_LOVERS_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = tqp.MiloFreedTests.assertFailsOutside

    # what rung 60 sells or keeps, carried at the save (msqtelvanni75's start, the coordinator's list of 2026-12-20)
    RUNG60 = {'"chitin war axe"': 1, 'fireblade': 1, 'sc_almsiviintervention': 1, 'sc_divineintervention': 2,
              'bonemold_boots': 2, 'exquisite_shirt_01_wedding': 1, '"bonedancer gauntlet"': 1,
              '"boneweave gauntlet"': 1, 'bonemold_shield': 1, 'bonemold_towershield': 1, 'racerbeak': 1,
              '"wind of ahaz"': 1, '"mountain spirit"': 1, 'war_axe_airan_ammu': 1, 'p_levitation_q': 1}

    def pass_line(self, joined=True):
        taunts = [('ranabi', 'ranabi', 6, 4, 28), ('ashuahhe', 'ashu-ahhe', 7, 5, 23)] + (
            [] if joined else [('ahaz', 'ahaz', 2, 2, 41)])
        fights = ['ranabifight', 'ashufight', 'warlovers'] + ([] if joined else ['ahazfight'])
        equips = [('gear', i) for i in ('bonemold_greaves', 'bonemold_gah-julan_pauldron_l',
                                       'bonemold_gah-julan_pauldron_r')] + [
            ('armour', i) for i in ('bonemold_cuirass', 'bonemold_bracer_left', 'bonemold_bracer_right')]
        return held_by([], 'the road 6 legs, 6 without a teleport; fights played: %s; taunts played: %s; load carried: '
                           'warkept (255.40 of 300, Strength 60 x 5); items used played: %s%s' % (
                               ', '.join('%s (1 of 1 foes fought)' % s for s in fights),
                               ', '.join('%s (%s: 1 conversation, %d tries, %d succeeded, disposition 50 to %d, then '
                                         'attacked)' % t for t in taunts),
                               ', '.join('%s (equip 1 %s)' % e for e in equips),
                               '; not needed: %s' % ', '.join(
                                   '%s (only on Ahaz alive after Ulath-Pal\'s fight, not read)' % s
                                   for s in ('ahaz', 'ahazfight')) if joined else ''))

    def test_the_waypoint_starts_from_the_named_file_rung_57_leaves(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(WAR_LOVERS)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'erabenimsun_task', 'from': ERABENIMSUN_TASK,
                                                'file': True})
        self.assertEqual(e['header']['saves'], ['war_lovers_dead'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (WAR_LOVERS + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[WAR_LOVERS]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), WAR_LOVERS_STEPS)
        kept57 = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_erabenimsun_task.awdbg')
                  if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_erabenimsun_task.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # the start reads what rung 57 keeps (its 5 read there by dbg quest)
        self.assertEqual(start - kept57, {'assert journal B4_KillWarLovers = 5'})
        again = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_war_lovers_dead.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))}
        # what the later rungs need kept: the Shadow Shield, the Moon-and-Star, the Thong; Han-Ammu's three gifts of
        # rung 59 (the Robe of Erur-Dan, the Heart of Fire, the War Axe of Airan-Ammu); and rung 60's list, each count
        for item in ('shadow_shield', 'moon_and_star', 'thong', 'robe_of_erur_dan', 'heart_of_fire'):
            self.assertIn('assert item %s = 1' % item, again)
        for item, count in self.RUNG60.items():
            self.assertIn('assert item %s = %d' % (item, count), again)
        # the ladder's unworn list (never put on in the run) is all counted at the save
        counted = {shlex.split(t)[2] for t in again if t.startswith('assert item ')}
        self.assertLessEqual(set(ql.WAR_LOVERS_UNWORN), counted)
        texts = [t for _, t in steps]
        # the Taunt row on each of the three gulakhans' Persuasion windows (a conversation the try limit ended closed by
        # its goodbye), Ulath-Pal's Nerevarine prophecies and its goodbye; no item given, journal set, Fight, disposition
        # or behaviour package set, attack of the player's own, lock opened, cast or teleport
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['persuade:taunt max 99', 'goodbye'] * 2 + ['topic:nerevarine_prophecies', 'goodbye'] +
                         ['persuade:taunt max 99', 'goodbye'])
        self.assertFalse([t for t in texts if re.search(r'->(additem|removeitem|unlock|lock|setfight|modfight|'
                                                        r'startcombat|stopcombat|setdisposition|moddisposition|'
                                                        r'modreputation|setstrength|kill|resurrect|ai|position|setpos)',
                                                        t.lower()) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory ', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg combat', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg magic',
                              'dbg barter', 'journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ', 'dbg wait', 'dbg rest',
                              'set gamehour', 'addtopic', 'dbg topic', 'dbg unlock', 'dbg doorlocks', 'dbg god',
                              'dbg vanish', 'aw_placed aim', 'dbg aim', 'positioncell', 'dbg fly', 'dbg travel',
                              'dbg consume', 'dbg lockpick', 'dbg kill', 'kill')) or re.match(r'^dbg quest \S+ \S', t)])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # the automatic fight only where someone fights the player (an if hostile before each, the walk stopped first)
        for i, t in enumerate(texts):
            if t.startswith('dbg fightallhostiles'):
                self.assertTrue(texts[i - 1] == 'if hostile' or texts[i - 1] == 'dbg goto stop' and
                                texts[i - 2] == 'if hostile', (i, texts[i - 3:i + 1]))
        # on foot through the yurts' doors; each war leader walked to and spoken to
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'waitfor map '))]

        def door(ref, mp):
            return ['dbg interact ref %d walk path' % ref, 'waitfor map %s timeout 300' % mp]
        self.assertEqual(way, door(MANIRAI_OUT, 'vf2099') + door(RANABI_DOOR, RANABI_YURT) + [
            'dbg interact ref %d walk path' % RANABI_REF] + door(RANABI_OUT, 'vf2099') + door(ASHU_DOOR, ASHU_YURT) + [
            'dbg interact ref %d walk path' % ASHU_REF] + door(ASHU_OUT, 'vf2099') + door(ASHKHAN_DOOR, ASHKHAN_YURT) +
            ['dbg interact ref %d walk path' % r for r in (ULATH_REF, AHAZ_REF)])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (RANABI_DOOR, ASHU_DOOR, ASHKHAN_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (MANIRAI_OUT, RANABI_REF, RANABI_OUT, ASHU_REF, ASHU_OUT, ULATH_REF, AHAZ_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[WAR_LOVERS]['stages'] if s['kind'] == 'road'], [1] * 3)
        # Ahaz's two stages only while he lives after Ulath-Pal's fight
        ahaz = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_ahaz_if_alive.awdbg')]
        self.assertEqual([t for t in ahaz if t.startswith(('if ', 'end'))], ['if alive "ahaz"', 'end'] * 2)

    def test_the_rung_moves_no_gold(self):
        # none of the four carries gold: the ledger has no row for the rung, its start and end purse the same, echoed
        # beside the console's
        self.assertEqual(dict(ledger(WAR_LOVERS))[WAR_LOVERS], [])
        purse = saved_gold(WAR_LOVERS)
        self.assertEqual(purse, saved_gold(ERABENIMSUN_TASK) - sum(
            stage_fare(ERABENIMSUN_TASK, st) for st, _ in ErabenimsunTaskTests.RIDES))
        for seg, where in (('seg_from_erabenimsun_task', 'start'), ('seg_kept_war_lovers_dead', 'end')):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            said = [t for t in lines if t.startswith('echo the gold ledger carries ')]
            self.assertEqual(len(said), 1, seg)
            self.assertTrue(said[0].startswith('echo the gold ledger carries %d gold at the rung\'s %s' % (purse, where)),
                            said)
            self.assertEqual(lines[lines.index(said[0]) + 1], 'player->getitemcount gold_001')

    def test_the_load_at_the_save_is_within_strength_x5(self):
        # the model's kit of the save erabenimsun_task (62.6) and every piece the rung takes, against the preset Nord
        # Barbarian's Strength 60 (50 and the class's 10): 255.4 of 300
        load = KIT_LOAD + sum(WAR_WEIGHTS[i] * n for i, n in WAR_TAKEN.items())
        self.assertAlmostEqual(load, 255.4)
        self.assertLessEqual(load, 5 * 60)
        # Ahaz's bracers and boots stay on his body (the coordinator's decision: Ulath-Pal's pair is worn, and rung 60's
        # list asks two pairs of boots, Ashu-Ahhe's and Ulath-Pal's): only his two named things are taken
        loot = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_war_lovers_dead.awdbg')
                if t.startswith('dbg npcloot ')]
        self.assertEqual(loot, ['dbg npcloot 130780 heart_of_fire "wind of ahaz"'])

    def test_the_rung_passes_with_the_four_dead_and_their_gear(self):
        lines = self.run_war()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] * 6)
        self.assertEqual(v.taunts, [('ranabi', 'ranabi', 1, 6, 4, 50, 28), ('ashuahhe', 'ashu-ahhe', 1, 7, 5, 50, 23)])
        self.assertEqual(v.loads, [('warkept', 255.4, 60)])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage, rung in (('ulathpal', 5), ('ulathpal', 6), ('ulathpal', 7), ('warkept', 9)):
            self.assertIn((stage, rung), rungs)
        # the first death's script, once; the four read dead at the save
        self.assertEqual([x for x in lines if x.startswith('Event: Journal updated (id: B4_')],
                         ['Event: Journal updated (id: B4_WarLoverKill, index 1)'])
        self.assertEqual(len([x for x in lines if x.startswith('Event: Death (id: ')]), 4)
        # the purse read at the start and before the save: the ledger's, untouched
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        self.assertEqual(gold, [self.SAVED['items']['gold_001']] * 2)

    def test_ahaz_taunted_and_fought_after_when_he_stays_out(self):
        lines = self.run_war(joins=False)
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(joined=False), '\n'.join(v.lines()))
        self.assertIn(('ahaz', 'ahaz', 1, 2, 2, 50, 41), v.taunts)
        self.assertEqual(len([x for x in lines if x.startswith('interact: start: person ahaz')]), 1)

    def test_ahaz_dead_by_another_hand_fails_the_fight_he_died_in(self):
        """QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: Ahaz's death needs the engine's line of the player's kill of him
        (dbg events death: Event: Killed by the player), in the stage he died in: Ulath-Pal's when he joins it (spec
        'joins'), else his own (ahazfight). Up to v0.0.76-dev4 both passed on the dead read alone."""
        joined = self.run_war(other={AHAZ_REF})
        self.assertIn('Event: Death (id: ahaz, reference %d)' % AHAZ_REF, joined)
        self.assertNotIn('Event: Killed by the player (id: ahaz, reference %d)' % AHAZ_REF, joined)
        self.assertFailsOutside(joined, 'warlovers', 'dead, but not by the player\'s own blow, shot or spell',
                                'for ahaz 130780')
        out = self.run_war(joins=False, other={AHAZ_REF})
        self.assertFailsOutside(out, 'ahazfight', 'dead, but not by the player\'s own blow, shot or spell',
                                'for ahaz 130780')
        with tempfile.TemporaryDirectory() as d:
            for name, lines in (('joined', joined), ('out', out)):
                log = Path(d) / ('%s.log' % name)
                log.write_text('\n'.join(lines) + '\n', encoding='utf-8')
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(ql.main([str(log)]), 1, name)
        # killed by the player beside Ulath-Pal: the fight passes and names him
        v, line = judge(self.run_war())
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        said = [t for s, r, ok, t in v.report if s == 'warlovers' and ok]
        self.assertIn('ahaz 130780 joined the fight and was killed by the player', said[0])

    def test_a_war_leader_who_never_attacks_fails_by_name_with_the_numbers(self):
        # three conversations of 99 Taunt tries each, none succeeding: the stage fails naming him and the numbers, the
        # fight never started, the run stops there
        lines = self.run_war(never={'ranabi'})
        self.assertFailsOutside(lines, 'ranabi', 'ranabi never attacked: 3 conversations, 297 tries, 0 succeeded, '
                                                 'disposition 50 to 50; step failed: end (until hostile tries 3: not '
                                                 'true after 3 tries: no one fights the player)')
        self.assertFalse([x for x in lines if x.startswith('dbg fightallhostiles: ')])

    def test_a_thing_not_on_the_body_fails_its_fight(self):
        lines = self.run_war(bare=((RANABI_REF, 'robe_of_erur_dan'),))
        self.assertIn('dbg npcloot: robe_of_erur_dan is not on Ranabi\'s body', lines)
        self.assertFailsOutside(lines, 'ranabifight', 'step failed: waitfor line "dbg npcloot: OK" timeout 1')

    def test_a_war_leader_dead_by_another_hand_fails_his_fight(self):
        # QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: each war leader's death needs the engine's line of the player's own kill
        # of him (dbg events death), by his reference, in his own fight stage; up to v0.0.76-dev4 the dead read alone
        # passed it
        for ref, stage in ((RANABI_REF, 'ranabifight'), (ASHU_REF, 'ashufight'), (ULATH_REF, 'warlovers')):
            lines = self.run_war(other={ref})
            self.assertIn('Event: Death (id: %s, reference %d)' % (WAR_NAMES[ref][0], ref), lines)
            self.assertFailsOutside(lines, stage, 'dead, but not by the player\'s own blow, shot or spell',
                                    'for %s %d' % (WAR_NAMES[ref][0], ref))

    def test_a_load_over_strength_x5_fails_the_save(self):
        lines = self.run_war(strength=50)
        self.assertFails(lines, 9, 'warkept', 'the load 255.40 over the capacity 250 (Strength 50 x 5); the heaviest '
                                              'unsold pieces carried: mountain spirit (24), bonemold_boots (16)')

    def test_a_piece_rung_60_sells_put_on_fails_the_save(self):
        # the Mountain Spirit put on in the run: the Sell page of rung 60 would not list it
        worn = 'inventory: equip: done: 1 mountain spirit ("Mountain Spirit") with the inventory window\'s own keys ' \
               '(row 3 of 9, All; E), worn 0 -> 1; the window said "Equipped Mountain Spirit"; the inventory window closed'
        lines = self.run_war(change={('dbg ready weapon', 2): {'out': [
            worn, 'dbg ready: weapon: OK in 0.6 s (1 step): readied: weapon Silver War Axe (silver war axe)']}})
        self.assertFails(lines, 9, 'warkept', 'put on in the run, though a later rung sells it unworn: ' + worn)

    def test_ulath_pal_who_does_not_attack_fails_his_talk(self):
        # his answer without its attack at the talk's end: the stage fails there, nothing fought
        bye = ['Autodialogue: guided, 1 step: button:goodbye', 'Autodialogue: conversation open (Ulath-Pal), generation 1',
               'Autodialogue step 1/1 button:goodbye: OK: the conversation closed',
               'Autodialogue: done: OK (1 step, Ulath-Pal)']
        lines = self.run_war(change={('dbg autodialogue guided goodbye', 1): {'out': bye, 'game': {'hostile': False}}})
        v, line = judge(lines)
        self.assertIn('(stage ulathpal)', line, '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if 'Ulath-Pal (reference 130778' in x and x.startswith('dbg fightall')])

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_war()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/war_lovers_dead.aws',
            'dbg loadgame: loading file saves/files/war_lovers_dead.aws', 'Game restored: Hors.'])


ERABENIMSUN_NEREVARINE_STEPS = 356   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 59's places (Morrowind.esm; the maps the dev7 build's world doors and room table give): Han-Ammu's yurt in the
# Erabenimsun camp, its door (to 25 93 -42 inside) and its door out (to -301 329 158 outside), Han-Ammu where the master
# places him; the open world's locals the global less the cell's centre, over 4, the rooms' the master over 4
HAN_YURT = 'ri17b3b4b439'
HAN_DOOR, HAN_REF, HAN_OUT = 123908, 130822, 130786
ROOMS[HAN_YURT] = "Erabenimsun Camp, Han-Ammu's Yurt"
PLACES[HAN_DOOR] = ('door', 'ex_ashl_door_02', 'vf2099', '13,-1', MOLAG, '-273 407 159', '109502 -2466 637')
PLACES[HAN_OUT] = ('door', 'in_ashl_door_02', HAN_YURT, None, None, '7 118 -36', None)
PLACES[HAN_REF] = ('person', 'han-ammu', HAN_YURT, None, None, '-26 149 -63', None)
BEHIND[HAN_DOOR] = (HAN_YURT, yurt(HAN_YURT, '25 93 -42', 'N'))
BEHIND[HAN_OUT] = ('vf2099', camp('-301 329 158', '109387 -2781 631', 'S'))
# the journal's text of each index the rung sets (Morrowind.esm)
ERABENIMSUN_10 = ('Manirai says that now, with Ulath-Pal and his supporters out of the way, it is a simple matter to be '
                  'named Nerevarine of the Erabenimsun. All I need to do is persuade Gulakhan Han-Ammu to become the '
                  'ashkhan of the Erabenimsun. I\'ll find him in his gulakyurt. She warned me, however, that he may be '
                  'difficult to persuade.')
ERABENIMSUN_43 = ('I have given Han-Ammu Sanit-Kil\'s Heart of Fire and the Robe of Erur-Dan the Wise, but he asked me to '
                  'keep the War Axe of Airan-Ammu for myself. And by these tokens, I have persuaded him to accept his '
                  'responsibilities as ashkhan of the Erabenimsun. He has also agreed to name me Nerevarine of the '
                  'Erabenimsun. I must ask him to do this immediately.')
ERABENIMSUN_50 = ('Han-Ammu, now Ashkhan of the Erabenimsun, has named me Erabenimsun Nerevarine, Champion of the '
                  'Erabenimsun, and Protector of the People.')
ERABENIMSUN_55 = ('Wise Woman Manirai has given me the Seizing of the Erabenimsun, an enchanted token that identifies me '
                  'as Nerevarine and Champion of the Erabenimsun.')
TOKEN_GIVEN = ('I have given Han-Ammu the %s and made a little speech about %s and symbols and responsibility.')
TOKEN_KEPT = ('I gave Han-Ammu the War Axe of Airan-Ammu and made a little speech about strength and symbols and '
              'responsibility. But he says he doesn\'t need the axe, and that I should keep it for myself.')
# Manirai's "Nerevarine prophecies" with the four dead (10), goodbye; Han-Ammu's "Nerevarine prophecies" (its text names
# "want to be ashkhan"), the topic's three choice rows in the order his rows take the tokens (the robe given, the amulet
# given, the axe shown and kept at 90: B4_WarAxe 5, 43), "name you Nerevarine" (50), goodbye; Manirai's "Seizing of the
# Erabenimsun" (55, the token), goodbye (the model's INFO numbers; the master's text of each journal index)
HAN_TALKS = (
    ('Nerevarine prophecies', 5901, a2_4('B4_KillWarLovers', 10, ERABENIMSUN_10)),
    (None, -1, []),
    ('Nerevarine prophecies', 5902, []),
    ('want to be ashkhan', 5903, []),
    ('want to be ashkhan', 5904, ['Event: Item removed (id: robe_of_erur_dan, count 1, now 0)'] +
     a2_4('B4_Robe', 1, TOKEN_GIVEN % ('Robe of Erur-Dan the Wise', 'wisdom'))),
    ('want to be ashkhan', 5905, []),
    ('want to be ashkhan', 5906, a2_4('B4_HeartFire', 1, TOKEN_GIVEN % ('Sanit-Kil\'s Heart of Fire', 'courage')) +
     ['Event: Item removed (id: heart_of_fire, count 1, now 0)']),
    ('want to be ashkhan', 5907, []),
    ('want to be ashkhan', 5908, a2_4('B4_WarAxe', 5, TOKEN_KEPT) + a2_4('B4_KillWarLovers', 43, ERABENIMSUN_43)),
    ('name you Nerevarine', 5909, a2_4('B4_KillWarLovers', 50, ERABENIMSUN_50)),
    (None, -1, []),
    ('Seizing of the Erabenimsun', 5910, ['Event: Item added (id: seizing, count 1, now 1)'] +
     a2_4('B4_KillWarLovers', 55, ERABENIMSUN_55)),
    (None, -1, []),
)
# the axe's choice below disposition 90 (INFO 735415167141210007): the axe given, B4_WarAxe 1, B4_KillWarLovers 40
AXE_GIVEN = ('want to be ashkhan', 5918, ['Event: Item removed (id: war_axe_airan_ammu, count 1, now 0)'] +
             a2_4('B4_WarAxe', 1, TOKEN_GIVEN % ('War Axe of Airan-Ammu', 'strength')) +
             a2_4('B4_KillWarLovers', 40, ERABENIMSUN_43))
# Han-Ammu's Bribe 10 tries on the Persuasion window, in order (success, the disposition's change): the model's run
# from his derived 49 (weapon put away; tools/dialogue_lut.py persuade with Morrowind.esm's settings): seven successes
# of thirteen reach 98, 70 gold paid
HAN_BRIBES = ((True, 10), (False, -5), (True, 10), (False, -4), (True, 10), (False, -4), (True, 10), (False, -3),
              (True, 10), (False, -3), (False, -2), (True, 10), (True, 10))
tql.FINISHED.update({('B4_KillWarLovers', 50), ('B4_KillWarLovers', 55)})   # the add-ons' QSTF


class HanAmmuRun(WarLoversRun):
    """WarLoversRun from the Ashkhan's yurt, the four war leaders dead: Manirai's answer (10), Han-Ammu's yurt's doors,
    his Persuasion window (BRIBES: each Bribe 10 try's outcome, from his derived disposition 49 with the weapon put away,
    44 drawn; the row greyed once the purse holds less than 10: the step stops, no gold for another bribe), his answers
    and choices (HAN_TALKS), the reputation his naming adds (player->getreputation), Manirai's Seizing; kept as the named
    save file erabenimsun_nerevarine."""

    def __init__(self, bribes=HAN_BRIBES, reputation=11, **kw):
        kw.setdefault('talks', HAN_TALKS)
        super().__init__(**kw)
        self.bribes, self.reputation, self.drawn = bribes, reputation, True
        self.war_dead = {'ranabi', 'ashu-ahhe', 'ulath-pal', 'ahaz'}

    def persuade(self, word):
        """dbg autodialogue guided persuade:bribe10 until N max M (aw_autodial_rules.c persuade_find, persuade_stop
        and persuade_done): the page opened, a try line each with the gold, the stop (the goal, the try limit, or no
        gold for another bribe: the row greyed) and the Back."""
        g = self.game
        m = re.match(r'^persuade:(\w+) until (\d+) max (\d+)$', word)
        kind, until, most = m.group(1), int(m.group(2)), int(m.group(3))
        label, cost = tql.PERSUADE_ROWS[kind]
        sid = 'persuade:%s' % kind
        out = ['Autodialogue: guided, 1 step: %s' % sid,
               'Autodialogue: conversation open (%s), generation 1' % g['speaker'],
               'Autodialogue step 1/1 %s (persuade:entry): the persuasion page open, generation 2' % sid]
        start = disp = 44 if self.drawn else 49
        tries, stop = 0, None
        for won, rise in self.bribes:
            if disp >= until or tries >= most:
                break
            gold = g['items'].get('gold_001', 0)
            if gold < cost:
                stop = 'no gold for another bribe of %d (the player has %d)' % (cost, gold)
                break
            tries += 1
            took = cost if won else 0
            g['items']['gold_001'] = gold - took
            out.append('Autodialogue step 1/1 %s: try %d/%d: %s: %s, disposition %d to %d, gold %d to %d, theirs not '
                       'known' % (sid, tries, most, label, 'success' if won else 'failure', disp, disp + rise, gold,
                                  gold - took))
            disp += rise
        self.disp['han-ammu'] = disp
        many = 'y' if tries == 1 else 'ies'
        if disp >= until:
            why = 'the goal reached (until %d)' % until
            return out + ['Autodialogue step 1/1 %s: stopped after %d tr%s: %s, disposition %d to %d' % (
                              sid, tries, many, why, start, disp),
                          'Autodialogue step 1/1 %s: OK: %s, disposition %d to %d in %d tr%s, the persuasion page closed '
                          'by its Back, generation 3' % (sid, why, start, disp, tries, many),
                          'Autodialogue: done: OK (1 step, %s)' % g['speaker']]
        why = stop or 'the try limit (max %d)' % most
        return out + ['Autodialogue step 1/1 %s: stopped after %d tr%s: %s, disposition %d to %d' % (
                          sid, tries, many, why, start, disp),
                      'Autodialogue: done: FAILED step 1/1 %s: WRONG OUTCOME: the goal %d not reached: %s, disposition '
                      '%d to %d in %d tries, generation 2' % (sid, until, why, start, disp, tries)]

    def command(self, text, n):
        if text in ('dbg ready none', 'dbg ready weapon'):
            self.drawn = text.endswith('weapon')
        if text == 'player->getreputation':   # aw_mwconsole.c, the console's form
            return ['getreputation -> %d' % self.reputation]
        out = super().command(text, n)
        if text == 'dbg autodialogue guided topic:name_you_nerevarine':   # its result's Player->ModReputation 1
            self.reputation += 1
        return out


class ErabenimsunNerevarineTests(unittest.TestCase):
    """Rung 59 as a waypoint entry (quests/main/from_war_lovers_to_erabenimsun_nerevarine): from the named save
    war_lovers_dead in the Ashkhan's yurt, Manirai told the four are dead (B4_KillWarLovers 10); Han-Ammu, the weapon put
    away, bribed on the Persuasion window to disposition 90 from the purse, given the robe and the amulet and shown the
    axe, which he gives back (43), and asked to name the Nerevarine (50); Manirai's Seizing (55); kept over
    erabenimsun_nerevarine with what rung 60 sells carried unworn."""

    SAVED = {'map': ASHKHAN_YURT,
             'journal': dict(WarLoversTests.SAVED['journal'], B4_WarLoverKill=1),
             'items': dict(WarLoversTests.SAVED['items'], gold_001=saved_gold(ERABENIMSUN_NEREVARINE))}
    for _item, _n in WAR_TAKEN.items():
        SAVED['items'][_item] = SAVED['items'].get(_item, 0) + _n
    # rung 60's start (msqtelvanni75's seg_from_erabenimsun_nerevarine, the coordinator's list of 2026-12-20)
    RUNG60_START = dict(WarLoversTests.RUNG60, sc_summongoldensaint=0)

    def run_han(self, **kw):
        return HanAmmuRun(quest=ERABENIMSUN_NEREVARINE, total=ERABENIMSUN_NEREVARINE_STEPS,
                          saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFails = tql.LadderTests.assertFails
    assertFailsOutside = tqp.MiloFreedTests.assertFailsOutside

    def test_the_waypoint_starts_from_the_named_file_rung_58_leaves(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(ERABENIMSUN_NEREVARINE)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'war_lovers_dead', 'from': WAR_LOVERS,
                                                'file': True})
        self.assertEqual(e['header']['saves'], ['erabenimsun_nerevarine'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ERABENIMSUN_NEREVARINE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[ERABENIMSUN_NEREVARINE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), ERABENIMSUN_NEREVARINE_STEPS)
        main = ROOT / 'tests/macros/quests/main'

        def asserts(seg):
            return {t for _, t in script_lines(main / (seg + '.awdbg'))
                    if t.startswith(('assert map', 'assert journal', 'assert item'))}
        kept58, start, again = (asserts('seg_kept_war_lovers_dead'), asserts('seg_from_war_lovers_dead'),
                                asserts('seg_kept_erabenimsun_nerevarine'))
        # the start reads what rung 58 keeps
        self.assertLessEqual(start, kept58)
        # the save holds rung 60's start, each count as that rung asserts it: the Nerevarine, Dratha not yet asked, the
        # axe, the war leaders' pieces and the scrolls carried, the Levitation, no Golden Saint scroll; the robe and the
        # amulet given, the Seizing carried; the Shadow Shield, the Moon-and-Star and the Thong kept
        for item, count in self.RUNG60_START.items():
            self.assertIn('assert item %s = %d' % (item, count), again)
        for t in ('assert journal B4_KillWarLovers = 55', 'assert journal B7_DrathaHort = 0', 'assert map rifc8a9ce4a6',
                  'assert item robe_of_erur_dan = 0', 'assert item heart_of_fire = 0', 'assert item seizing = 1',
                  'assert item shadow_shield = 1', 'assert item moon_and_star = 1', 'assert item thong = 1'):
            self.assertIn(t, again)
        counted = {shlex.split(t)[2] for t in again if t.startswith('assert item ')}
        self.assertLessEqual(set(ql.WAR_LOVERS_UNWORN), counted)
        texts = [t for _, t in steps]
        # Manirai's answer; Han-Ammu's Bribe 10 on the Persuasion window, his answer and the topic's three choices, the
        # naming; Manirai's Seizing; no item given, journal, disposition, reputation or Fight set, attack, lock opened,
        # cast or teleport
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['topic:nerevarine_prophecies', 'goodbye', 'persuade:bribe10 until 90 max 99',
                                 'topic:nerevarine_prophecies'] + ['topic:want_to_be_ashkhan', 'choice:1'] * 3 +
                         ['topic:name_you_nerevarine', 'goodbye', 'topic:seizing_of_the_erabenimsun', 'goodbye'])
        self.assertFalse([t for t in texts if re.search(r'->(additem|removeitem|unlock|lock|setfight|modfight|'
                                                        r'startcombat|stopcombat|setdisposition|moddisposition|'
                                                        r'modreputation|setreputation|setstrength|kill|resurrect|ai|'
                                                        r'position|setpos)', t.lower()) or t.startswith((
                              'player->set', 'dbg give', 'aw_inventory ', 'dbg persuade', 'dbg disposition',
                              'dbg npcattack', 'dbg combat', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg magic',
                              'dbg barter', 'journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ', 'dbg wait', 'dbg rest',
                              'set gamehour', 'addtopic', 'dbg topic', 'dbg unlock', 'dbg doorlocks', 'dbg god',
                              'dbg vanish', 'aw_placed aim', 'dbg aim', 'positioncell', 'dbg fly', 'dbg travel',
                              'dbg consume', 'dbg lockpick', 'dbg kill', 'kill', 'dbg npcloot'))
                          or re.match(r'^dbg quest \S+ \S', t)])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot through the yurts' doors; the weapon put away before Han-Ammu is spoken to, readied after his talk
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'waitfor map ', 'dbg ready '))]

        def door(ref, mp):
            return ['dbg interact ref %d walk path' % ref, 'waitfor map %s timeout 300' % mp]
        self.assertEqual(way, ['dbg ready weapon'] + door(ASHKHAN_OUT, 'vf2099') + door(MANIRAI_DOOR, MANIRAI_YURT) + [
            'dbg interact ref %d walk path' % MANIRAI_REF] + door(MANIRAI_OUT, 'vf2099') + door(HAN_DOOR, HAN_YURT) + [
            'dbg ready none', 'dbg interact ref %d walk path' % HAN_REF, 'dbg ready weapon'] + door(HAN_OUT, 'vf2099') +
            door(MANIRAI_DOOR, MANIRAI_YURT) + ['dbg interact ref %d walk path' % MANIRAI_REF])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (MANIRAI_DOOR, HAN_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (ASHKHAN_OUT, MANIRAI_REF, MANIRAI_OUT, HAN_REF, HAN_OUT):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[ERABENIMSUN_NEREVARINE]['stages'] if s['kind'] == 'road'],
                         [1] * 3)
        # the odds of the purse and the failure by name stated where the rung is read
        head = (ROOT / 'tests' / 'macros' / (ERABENIMSUN_NEREVARINE + '.awdbg')).read_text(encoding='utf-8')
        for words in ('89.1 %', 'FAILS BY NAME', 'no hidden retry', 'the save war_lovers_dead'):
            self.assertIn(words, ' '.join(head.replace('# ', ' ').split()))

    def test_the_gold_in_and_out(self):
        # 160 in (rung 58 moves none); Han-Ammu's bribes the only gold out, counted as the model's run's seven
        # successes (HAN_BRIBES); the start's and the end's purse echoed beside the console's
        self.assertEqual(BRIBES_PAID[(ERABENIMSUN_NEREVARINE, 'hanammu')], sum(1 for ok, _ in HAN_BRIBES if ok))
        rows = dict(ledger(ERABENIMSUN_NEREVARINE))[ERABENIMSUN_NEREVARINE]
        self.assertEqual([(st, c) for st, c, _, _ in rows], [('hanammu', -70)])
        self.assertIn('to han-ammu (the model\'s run; the game\'s rolls decide)', rows[0][2])
        purse = saved_gold(ERABENIMSUN_NEREVARINE)
        self.assertEqual(purse, saved_gold(WAR_LOVERS))
        self.assertEqual(purse, 160)
        self.assertEqual(rows[-1][3], 90)
        for seg, where, gold in (('seg_from_war_lovers_dead', 'start', purse),
                                 ('seg_kept_erabenimsun_nerevarine', 'end', rows[-1][3])):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            said = [t for t in lines if t.startswith('echo the gold ledger carries ')]
            self.assertEqual(len(said), 1, seg)
            self.assertTrue(said[0].startswith('echo the gold ledger carries %d gold at the rung\'s %s' % (gold, where)),
                            said)
            self.assertEqual(lines[lines.index(said[0]) + 1], 'player->getitemcount gold_001')
        # no gold check stands in the rung: the purse is read, the bribes' rolls decide what is left
        self.assertFalse([t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (ERABENIMSUN_NEREVARINE + '.awdbg'))
                          if GOLD_CHECK.match(t)])

    def test_the_rung_passes_with_han_ammu_made_ashkhan(self):
        lines = self.run_han()
        v, line = judge(lines)
        self.assertEqual(line, held_by([], 'the road 6 legs, 6 without a teleport; persuasions played: hanammu '
                                           '(persuade:bribe10: disposition 49 to 98 in 13 tries, 70 gold); load '
                                           'carried: nerevarinekept (252.40 of 300, Strength 60 x 5)'),
                         '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] * 6)
        self.assertEqual(v.persuasions, [('hanammu', 'persuade:bribe10', 49, 98, 13, 70)])
        self.assertEqual(v.loads, [('nerevarinekept', 252.4, 60)])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('manirai', 'hanammu', 'seizing'):
            for rung in (4, 5, 6, 7, 8):
                self.assertIn((stage, rung), rungs)
        self.assertIn(('nerevarinekept', 9), rungs)
        self.assertEqual([x for x in lines if x.startswith('Event: Journal updated (id: B4_')], [
            'Event: Journal updated (id: %s, index %d)' % j for j in (
                ('B4_KillWarLovers', 10), ('B4_Robe', 1), ('B4_HeartFire', 1), ('B4_WarAxe', 5),
                ('B4_KillWarLovers', 43), ('B4_KillWarLovers', 50), ('B4_KillWarLovers', 55))])
        # the purse read at the start, before and after the bribes and before the save; the reputation before and after
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        self.assertEqual(gold, [160, 160, 90, 90])
        self.assertEqual([x for x in lines if x.startswith('getreputation -> ')],
                         ['getreputation -> 11', 'getreputation -> 12'])
        self.assertEqual([x for x in lines if x.startswith('Erabenimsun Nerevarine (B4_KillWarLovers): stage ')],
                         ['Erabenimsun Nerevarine (B4_KillWarLovers): stage 55 now, finished; 6 stages'])

    def test_a_purse_empty_before_90_fails_by_name(self):
        # 30 gold: three successes take it all at disposition 70; the row greyed, the step stops, the stage fails by
        # name with the numbers, never a retry: no topic asked after it, nothing kept
        lines = self.run_han(saved=dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=30)))
        self.assertFails(lines, 4, 'hanammu', 'persuade:bribe10: purse empty at disposition 70 after 3 bribes (5 tries, '
                                              'the goal 90 not reached; the player has 0 gold, a bribe takes 10): '
                                              'Autodialogue step 1/1 persuade:bribe10: stopped after 5 tries: no gold '
                                              'for another bribe of 10 (the player has 0), disposition 49 to 70')
        self.assertEqual(len([x for x in lines if x.startswith('Autodialogue: guided, 1 step: persuade:bribe10')]), 1)
        self.assertFalse([x for x in lines if x.startswith('Autodialogue: guided, 1 step: topic:want to be ashkhan')])
        self.assertFalse([x for x in lines if x.startswith('dbg savegame: ')])

    def test_the_try_limit_before_90_fails_the_persuasion(self):
        # every try a failure: the 99 tries end below the goal, the stage fails at its persuasion
        lines = self.run_han(bribes=((False, -1),) * 120)
        self.assertFails(lines, 4, 'hanammu', 'no OK line for persuade:bribe10 (its tries on the Persuasion window)',
                         'the try limit (max 99)')

    def test_the_axe_given_away_fails_the_stage(self):
        # the axe's choice below 90 takes the axe (B4_WarAxe 1, 40): the stage fails at its script's effects, naming the
        # axe not kept, never at the naming the run did not reach; nothing kept
        talks = HAN_TALKS[:8] + (AXE_GIVEN,) + HAN_TALKS[9:]
        lines = self.run_han(talks=talks)
        self.assertFails(lines, 6, 'hanammu', 'no Event line for B4_WarAxe 5 (the axe kept, at 90)')
        self.assertIn('Event: Item removed (id: war_axe_airan_ammu, count 1, now 0)', lines)
        self.assertFalse([x for x in lines if x.startswith('dbg savegame: ')])

    def test_the_load_at_the_save_is_within_strength_x5(self):
        # rung 58's 255.4, less the robe (3) and the amulet (1) given, and the Seizing (1): 252.4 of 300
        self.assertEqual(ql.NEREVARINE_LOAD, tuple(p for p in ql.WAR_LOVERS_LOAD
                                                   if p[0] not in ('robe_of_erur_dan', 'heart_of_fire')))
        items = self.SAVED['items']
        load = KIT_LOAD + sum(w * items.get(i, 0) for i, w in WAR_WEIGHTS.items()) - 3 - 1 + 1
        self.assertAlmostEqual(load, 252.4)
        lines = self.run_han(strength=50)
        self.assertFails(lines, 9, 'nerevarinekept', 'the load 252.40 over the capacity 250 (Strength 50 x 5); the '
                                                     'heaviest unsold pieces carried: mountain spirit (24), '
                                                     'bonemold_boots (16)')

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_han()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/erabenimsun_nerevarine.aws',
            'dbg loadgame: loading file saves/files/erabenimsun_nerevarine.aws', 'Game restored: Hors.'])


if __name__ == '__main__':
    unittest.main()
