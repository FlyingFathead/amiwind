"""The Hlaalu Hortator's rungs of the main quest's ladder (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, MSQ-HLAALU-HORTATOR-NOT-ON-
LADDER-75, rungs 67 onward): their places, the run models that play them (YnglingVoteRun, DrenVoteRun, OmaniVoteRun,
CurioVoteRun) and their tests. They use the
models, tables and helpers of tests/test_quest_ladder.py and, for the way to Vivec and the rung 62 model they extend,
of tests/test_quest_ladder_zainab.py and tests/test_quest_ladder_telvanni.py (imported by name; their test cases are
reached as tql.NAME, never imported, so that discovery runs each once), and add their rows to its tables (PLACES,
ROOMS, BEHIND). Rung 67 starts from rung 66's named save telvanni_hortator (written first on a stated start while the
Telvanni rungs 63 to 66 were written, tests/test_quest_ladder.py STATED; its start row that save since they were
merged)."""
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / p) for p in ('tests', 'tools', 'src')]
import test_quest_ladder as tql  # noqa: E402
import test_quest_ladder_telvanni as tqt  # noqa: E402
from test_quest_ladder import (BEHIND, BRIBES_PAID, BRIBES_WORST, CURIO, DREN, FACTIONS, GOLD_FLOORS, GOTHREN, HORS,
                               KIT, MERCHANT_GOLD,
                               OLMS_DOOR, OLMS_PLAZA, OMANI, PLACES, PLAZA_WEST, POINT, REACTIONS, ROOMS, ROOT,
                               SEDYNI_REF, SOLD, STATED, TITLES, TRADE, YNGLING, a2_4, chain_lines, gold_floor, held_by,
                               judge, keep_gold, ladder_chain, ledger, ql, ranks_at, saved_gold, script_lines,
                               stage_fare, stage_sales)  # noqa: E402
from test_quest_ladder_telvanni import TelvanniKitRun  # noqa: E402
from test_quest_ladder_zainab import (FQ_WEST_OUT, GIDREN_DOOR, INIEL_REF, KIT_LOAD, SHRINE, SHRINE_DOOR,
                                      SHRINE_HALL_DOOR, VMAGES_OUT, WH_GUILD_DOOR)  # noqa: E402


YNGLING_STEPS = 469   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 67's places (Morrowind.esm; the maps the dev8 build's room table gives, by the index of config/vivec_foreign.json
# and config/vivec_olms.json): in the Foreign Quarter Plaza the door into the Guild of Fighters (to -62.1 46.7 -41.1 in
# the guild), the smith Lorbumol gro-Aglakh and the guild's door out (to 291.3 91.8 77.5 in the Plaza); St. Olms
# Plaza's door into Yngling Manor (to -78.4 77.6 -41.1 in the manor) and Yngling Half-Troll; the strider port by
# Adondasi Sadalvel (rung 57's) and St. Olms' upper canton door (rung 47's); the rooms' places the master's position
# over 4 (no recentre), the doors' arrivals the master's destination over 4
FIGHTERS, YNGLING_MANOR, PLAZA = 'vqi012', 'voi025', 'vqi008'
FIGHTERS_DOOR, LORBUMOL_REF, FIGHTERS_OUT, YNGLING_DOOR, YNGLING_REF, ADONDASI_REF = (466310, 215280, 215515, 467113,
                                                                                    359949, 363340)
RUNG_66 = 'quests/main/from_telvanni_named_to_telvanni_hortator'
ROOMS[FIGHTERS] = 'Vivec, Guild of Fighters'
ROOMS[YNGLING_MANOR] = 'Vivec, St. Olms Yngling Manor'
PLACES[FIGHTERS_DOOR] = ('door', 'ex_velothi_loaddoor_01', PLAZA, None, None, '289 124 81', None)
PLACES[LORBUMOL_REF] = ('person', 'lorbumol gro-aglakh', FIGHTERS, None, None, '-37 -193 -125', None)
PLACES[FIGHTERS_OUT] = ('door', 'in_velothismall_ndoor_01', FIGHTERS, None, None, '-80 80 -64', None)
PLACES[YNGLING_DOOR] = ('door', 'ex_velothi_loaddoor_01', OLMS_PLAZA, None, None, '-386 -114 -448', None)
PLACES[YNGLING_REF] = ('person', 'yngling half-troll', YNGLING_MANOR, None, None, '91 -75 -58', None)
BEHIND[FIGHTERS_DOOR] = (FIGHTERS, 'map %s, Interior, cell "Vivec, Guild of Fighters", local -62 47 -41, facing S'
                         % FIGHTERS)
BEHIND[FIGHTERS_OUT] = (PLAZA, 'map %s, Interior, cell "Vivec, Foreign Quarter Plaza", local 291 92 77, facing E' % PLAZA)
BEHIND[YNGLING_DOOR] = (YNGLING_MANOR, 'map %s, Interior, cell "Vivec, St. Olms Yngling Manor", local -78 78 -41, '
                                       'facing E' % YNGLING_MANOR)
# Yngling Half-Troll's Hlaalu Hortator (the two Choice rows listed, no journal), the story's row (20: his price), the
# 2000 drakes' row (his RemoveItem, 50: his vote), goodbye (the model's INFO numbers; the master's text of each index)
YNGLING_20 = 'Yngling Half-Troll told me that he wouldn\'t name me Hortator without a bribe of 2000 gold.'
YNGLING_50 = 'After a hefty bribe, Yngling Half-Troll gave me his vote for Hortator of House Hlaalu.'
YNGLING_TALKS = (
    ('Hlaalu Hortator', 6701, []),
    ('Hlaalu Hortator', 6702, a2_4('B6_YnglingHort', 20, YNGLING_20)),
    ('Hlaalu Hortator', 6703, ['Event: Item removed (id: gold_001, count 2000, now 0)'] +
     a2_4('B6_YnglingHort', 50, YNGLING_50)),
    (None, -1, []),
)
TITLES.setdefault('B6_YnglingHort', 'Hlaalu Hortator')
YNGLING_RIDES = (('boatsadrith', 'Sadrith Mora'), ('guidevivec', 'Vivec, Guild of Mages'))


class YnglingVoteRun(TelvanniKitRun):
    """TelvanniKitRun from Vos' dock to St. Olms: Sedyni Veran's boat to Sadrith Mora, rung 57's walk to Wolverine
    Hall, the guild guide Iniel's ride to the Guild of Mages of Vivec, the Plaza's doors, the silver war axe put on,
    Lorbumol gro-Aglakh's Barter page (the War Axe of Airan-Ammu's sale by Max Sale, from SOLD and MERCHANT_GOLD), the
    way to St. Olms and Yngling Half-Troll's answers (YNGLING_TALKS). Rung 66's save wears the War Axe of Airan-Ammu
    (rung 59 put it on); the silver war axe's equip puts it in the right hand, and the ready names what is there."""

    NAMES = {'war_axe_airan_ammu': 'War Axe of Airan-Ammu', 'silver war axe': 'Silver War Axe'}

    def __init__(self, **kw):
        kw.setdefault('talks', YNGLING_TALKS)
        super().__init__(**kw)
        self.game['right'] = 'war_axe_airan_ammu'

    def command(self, text, n):
        if text == 'dbg ready weapon':   # aw_fight.c stance_end: the weapon in the right hand
            self.game['magic'] = False
            oid = self.game.get('right') or 'war_axe_airan_ammu'
            return ['dbg ready: weapon: OK in 0.6 s (1 step): readied: weapon %s (%s)' % (self.NAMES.get(oid, oid),
                                                                                          oid)]
        return super().command(text, n)


class YnglingVoteTests(unittest.TestCase):
    """Rung 67 as a waypoint entry (quests/main/from_telvanni_hortator_to_yngling_vote): from rung 66's named save
    telvanni_hortator on Vos' dock, Sedyni Veran's boat to Sadrith Mora, the walk
    to Wolverine Hall, the guild guide Iniel to the Guild of Mages of Vivec, the silver war axe put on and the War Axe of
    Airan-Ammu sold to Lorbumol gro-Aglakh in the Guild of Fighters by Max Sale, on foot to St. Olms, Yngling
    Half-Troll's Hlaalu Hortator, the story's row and his 2000 drakes (B6_YnglingHort 20, then 50), kept over
    yngling_vote. Its chain runs on through rung 66's save (RUNG_66): what reads the ladder's chain (the gold, the
    prices, the fares) fails by name when an entry on it is missing."""

    # rung 66's save as the model holds it: rung 65's with the Robe of the Hortator (B7_TelvanniHort 70) and both
    # Standard potions drunk, Dram Bero's vote of rung 47, the War Axe of Airan-Ammu and the silver war axe carried; the
    # gold the ledger's, through the chain
    SAVED = {'map': 'vf2052',
             'journal': dict(tqt.HortatorRobeTests.SAVED['journal'], B7_TelvanniHort=70, B6_BeroHort=50),
             'items': dict(tqt.HortatorRobeTests.SAVED['items'], gold_001=saved_gold(YNGLING), hortatorrobe=1,
                           p_levitation_s=0, war_axe_airan_ammu=1, shadow_shield=0, **{'silver war axe': 1})}

    def run_yngling(self, **kw):
        ladder_chain(YNGLING)   # the chain to rung 67, refused by name while an entry on it is missing
        return YnglingVoteRun(quest=YNGLING, total=YNGLING_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    def offer(self):
        return sum(sum(each) for _, _, each in stage_sales(YNGLING, 'axesale'))

    def pass_line(self):
        rides = ['%s (Travel to %s, %d gold)' % (sid, row, stage_fare(YNGLING, sid)) for sid, row in YNGLING_RIDES]
        return held_by([], 'the road 13 legs, 13 without a teleport; services used: %s; sales played: axesale (1 '
                           'war_axe_airan_ammu to Lorbumol Gro-Aglakh for %d gold); items used played: rearm (equip 1 '
                           'silver war axe)' % (', '.join(rides), self.offer()))

    def steps(self):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (YNGLING + '.awdbg'))]

    def test_the_waypoint_starts_from_rung_66s_save(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(YNGLING)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'telvanni_hortator', 'from': RUNG_66,
                                                'file': True})
        self.assertEqual(e['header']['saves'], ['yngling_vote'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        self.assertEqual(ladder_chain(YNGLING)[-2:], [RUNG_66, YNGLING])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (YNGLING + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[YNGLING]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), YNGLING_STEPS)
        texts = [t for _, t in steps]
        # the boat and the guide by their Travel rows, the sale's page closed by its goodbye, Yngling's topic, the
        # story's row, the 2000's row and goodbye; no item given, journal set, lock opened, kill, cast, teleport,
        # persuasion or potion
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['service:travel', 'service:travel', 'goodbye', 'topic:hlaalu_hortator', 'choice:2',
                                 'choice:1', 'goodbye'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or '->removeitem'
                          in t.lower() or 'kill' in t.lower() and not t.startswith(('waitfor line "killed, ',
                                                                                    'assert journal ')) or
                          t.startswith(('player->set', 'dbg give', 'aw_inventory', 'dbg persuade', 'dbg disposition',
                                        'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg magic',
                                        'dbg inventory use'))])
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
        # the one sale is the War Axe of Airan-Ammu's by Max Sale, after the silver war axe is put on and before
        # Yngling's window
        self.assertEqual([t for t in texts if t.startswith('dbg barter ')], [
            'dbg barter status', 'dbg barter sell war_axe_airan_ammu 1 max'])
        self.assertLess(texts.index('dbg inventory equip "silver war axe"'),
                        texts.index('dbg barter sell war_axe_airan_ammu 1 max'))
        self.assertLess(texts.index('dbg barter sell war_axe_airan_ammu 1 max'),
                        texts.index('dbg interact ref %d walk path' % YNGLING_REF))
        # on foot and by the run key but for the paid boat and ride; the purse read from the console at the start, at
        # each ride and page before and after, at Yngling's window before and after, and before the save
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                 'player->getitemcount', 'dbg barter '))]
        purse = 'player->getitemcount gold_001'

        def door(ref, to):
            return ['dbg goto ref %d walk path' % ref, 'dbg interact ref %d walk path' % ref, 'waitfor map %s timeout 300'
                    % to]

        def ride(ref, row, to):
            return [purse, 'dbg interact ref %d walk path' % ref, 'dbg travel ride %s' % row, 'waitfor map %s timeout 300'
                    % to, purse]
        want = ([purse] + ride(SEDYNI_REF, 'sadrith mora', 'vf2332') +
                ['dbg goto ref %d run path' % r for r in (GIDREN_DOOR, SHRINE_DOOR)] + door(SHRINE_DOOR, SHRINE) +
                door(SHRINE_HALL_DOOR, 'ri1fde52a8fa') + door(WH_GUILD_DOOR, 'rib0a7ba650e') +
                ['dbg goto ref %d walk path' % INIEL_REF] + ride(INIEL_REF, 'vivec guild of mages', 'vqi013') +
                door(VMAGES_OUT, PLAZA) + door(FIGHTERS_DOOR, FIGHTERS) +
                [purse, 'dbg interact ref %d walk path' % LORBUMOL_REF, 'dbg barter status',
                 'dbg barter sell war_axe_airan_ammu 1 max', purse] +
                door(FIGHTERS_OUT, PLAZA) + door(FQ_WEST_OUT, 'vivec_city') + ['dbg goto ref %d run path' % ADONDASI_REF] +
                door(OLMS_DOOR, OLMS_PLAZA) + door(YNGLING_DOOR, YNGLING_MANOR) +
                [purse, 'dbg interact ref %d walk path' % YNGLING_REF, purse, purse])
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x],
                         [x for i, x in enumerate(want) if not i or want[i - 1] != x])
        # the weapon put away before the shipmaster's window and the smith's and Yngling's (fDispWeaponDrawn)
        boat = texts.index('dbg interact ref %d walk path' % SEDYNI_REF)
        self.assertIn('dbg ready none', texts[boat - 8:boat])
        for ref in (LORBUMOL_REF, YNGLING_REF):
            at = texts.index('dbg interact ref %d walk path' % ref)
            self.assertIn('dbg ready none', texts[at - 4:at], ref)
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (SEDYNI_REF, GIDREN_DOOR, SHRINE_DOOR, ADONDASI_REF, OLMS_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (SHRINE_HALL_DOOR, WH_GUILD_DOOR, INIEL_REF, VMAGES_OUT, FIGHTERS_DOOR, LORBUMOL_REF, FIGHTERS_OUT,
                    FQ_WEST_OUT, YNGLING_DOOR, YNGLING_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[YNGLING]['stages'] if s['kind'] == 'road'], [1] * 4)
        calls = [t for _, t in script_lines(ROOT / 'tests' / 'macros' / (YNGLING + '.awdbg'))]
        for seg, log in (('seg_boat_sedyni_to_sadrith_mora', 'boatsadrith'), ('seg_guide_iniel_to_vivec',
                                                                             'guidevivec')):
            self.assertIn('call quests/main/%s r67-%s' % (seg, log), calls)
            self.assertIn('dbg logtofile r67-%s' % log, texts)
        for log in ('start', 'rearm', 'axesale', 'yngling', 'ynglingkept'):
            self.assertIn('dbg logtofile r67-%s' % log, texts)

    def test_the_start_is_rung_66s_save_with_its_purse(self):
        # STATED (the coordinator, 2026-12-20): rung 67 was written on a stated start (the state rung 66's save was
        # stated to leave, its chain on through rung 62's save, the purse a stated 1450) while the Telvanni rungs 63 to
        # 66 were written. With rung 66's entry in the library the start row is "save file telvanni_hortator from" that
        # entry, the STATED row is gone, the chain and the ledger's purse run on through rungs 63 to 66, and the start's
        # asserts are checked against rung 66's kept segment
        self.assertNotIn(YNGLING, STATED)
        chain = ladder_chain(YNGLING)
        self.assertEqual(chain[-2:], [RUNG_66, YNGLING])
        self.assertLess(chain.index(KIT), chain.index(GOTHREN))
        self.assertLess(chain.index(GOTHREN), chain.index(RUNG_66))
        books = dict(ledger(YNGLING))
        self.assertFalse([r for r in books[YNGLING] if r[2].startswith('stated: ')], books[YNGLING])
        # the purse rung 67 starts with is the one the ledger carries out of rung 66, never a typed figure
        self.assertEqual(saved_gold(YNGLING), books[RUNG_66][-1][3])
        self.assertGreaterEqual(saved_gold(YNGLING), gold_floor(YNGLING, 'start'))

        def reads(path):
            out = {}
            for _, t in script_lines(ROOT / 'tests/macros/quests/main' / path):
                m = re.match(r'^assert (map|journal|item) ("[^"]+"|\S+)(?: (=|>=) (\d+))?$', t)
                if m:
                    out[(m.group(1), m.group(2).strip('"'))] = (m.group(3), m.group(4))
            return out
        start, kept66 = reads('seg_from_telvanni_hortator.awdbg'), reads('seg_kept_telvanni_hortator.awdbg')
        both = sorted(set(start) & set(kept66))
        self.assertIn(('map', 'vf2052'), both)
        self.assertIn(('journal', 'B7_TelvanniHort'), both)
        self.assertIn(('item', 'war_axe_airan_ammu'), both)
        for key in both:
            self.assertEqual(start[key], kept66[key], key)

    def test_the_start_reads_rung_66s_save(self):
        # the start asserts the Telvanni Hortator finished (rung 66's robe), Dram Bero's vote (rung 47 keeps it), the
        # other Hlaalu votes not yet asked and both axes carried; rung 47's kept segment reads the same vote
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_telvanni_hortator.awdbg')]
        for line in ('assert map vf2052', 'assert journal B7_TelvanniHort = 70', 'assert journal B6_BeroHort = 50',
                     'assert journal B6_YnglingHort = 0',
                     'assert journal B6_DrenHortator = 0', 'assert journal B6_UlesHort = 0',
                     'assert journal B6_OmaniHort = 0', 'assert journal B6_CurioHort = 0',
                     'assert journal B6_HlaaluHort = 0', 'assert item war_axe_airan_ammu = 1',
                     'assert item "silver war axe" >= 1', 'assert bounty = 0'):
            self.assertIn(line, start)
        kept47 = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_bero_vote.awdbg')]
        self.assertIn('assert journal B6_BeroHort = 50', kept47)
        # rung 62's kept segment carries the War Axe of Airan-Ammu on toward rung 66, and rung 66's reads it again
        for kept in ('seg_kept_telvanni_kit.awdbg', 'seg_kept_telvanni_hortator.awdbg'):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / kept)]
            self.assertIn('assert item war_axe_airan_ammu = 1', lines, kept)
        # the axe this rung sells is carried at its start and gone at its end
        end = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_yngling_vote.awdbg')]
        self.assertIn('assert item war_axe_airan_ammu = 0', end)
        self.assertIn('call mechanics/saves/console_named_save yngling_vote', end)

    def test_the_gold_is_checked_at_the_start_and_the_sale_and_payment_exact(self):
        # the rung's one income is the axe's sale: one gold check at the start, the floor the two rides before it take
        # (the purse in play differs from the ledger's by the bribes' rolls); the sale and Yngling's 2000 are read exact,
        # never against a floor (the coordinator's decision of 2026-12-20): the sale's merchant_gold (his 4000 to 0, the
        # purse up by exactly 4000) and the talk's paid (the purse down by exactly 2000), each between a console read
        # before and after it
        texts = self.steps()
        self.assertIn(YNGLING, GOLD_FLOORS)
        checks = [t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)]
        # and one at the keep: the floor rung 68's start asks, read over the save (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76, keep_gold)
        self.assertEqual(checks, ['waitfor item gold_001 >= %d timeout 10' % gold_floor(YNGLING, 'start'),
                                  'assert item gold_001 >= %d' % keep_gold(YNGLING)])
        self.assertEqual(texts[texts.index(checks[0]) - 1], 'player->getitemcount gold_001')
        for seg, sid in (('seg_from_telvanni_hortator', 'start'), ('seg_sell_lorbumol_airan_axe', 'axesale'),
                         ('seg_kept_yngling_vote', None)):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            said = [t for t in lines if t.startswith('echo the gold ledger carries ')]
            self.assertEqual(len(said), 1, seg)
            self.assertEqual(lines[lines.index(said[0]) + 1], 'player->getitemcount gold_001')
            if sid == 'start':
                self.assertTrue(said[0].endswith(' take %d' % gold_floor(YNGLING, sid)), seg)
        self.assertEqual(tql.ql_stage(YNGLING, 'axesale')['merchant_gold'], MERCHANT_GOLD['lorbumol gro-aglakh'])
        self.assertEqual(tql.ql_stage(YNGLING, 'yngling')['paid'], 2000)
        for seg, first, last in (('seg_sell_lorbumol_airan_axe', 'dbg interact ref %d walk path' % LORBUMOL_REF,
                                  'dbg barter sell war_axe_airan_ammu 1 max'),
                                 ('seg_yngling_vote', 'dbg autodialogue guided topic:hlaalu_hortator',
                                  'waitfor journal B6_YnglingHort = 50 timeout 10')):
            lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            self.assertIn('player->getitemcount gold_001', lines[:lines.index(first)], seg)
            self.assertIn('player->getitemcount gold_001', lines[lines.index(last):], seg)
        rows = dict(ledger(YNGLING))[YNGLING]
        changes = [(st, c) for st, c, w, _ in rows if c and not w.startswith('stated: ')]
        self.assertEqual([st for st, _ in changes], ['boatsadrith', 'guidevivec', 'axesale', 'yngling'])
        self.assertEqual([st for st, c in changes if c > 0], ['axesale'])
        self.assertEqual(gold_floor(YNGLING, 'start'), stage_fare(YNGLING, 'boatsadrith') +
                         stage_fare(YNGLING, 'guidevivec'))
        self.assertEqual(dict(changes)['axesale'], 4000)
        self.assertEqual(dict(changes)['yngling'], -2000)

    def test_the_axe_goes_by_max_sale_at_lorbumols_gold(self):
        # the page's offer for the War Axe of Airan-Ammu (value 14500) is above his 4000: Max Sale asks all he holds;
        # without max the page refuses the sale (the merchant cannot pay)
        asked = tql.asked('lorbumol gro-aglakh', SOLD['war_axe_airan_ammu'][1], buying=False,
                          ranks=tql.ranks_at(YNGLING))
        self.assertGreater(asked, MERCHANT_GOLD['lorbumol gro-aglakh'])
        self.assertEqual(self.offer(), MERCHANT_GOLD['lorbumol gro-aglakh'])
        spec = tql.ql_stage(YNGLING, 'axesale')
        self.assertTrue(spec['max'])
        with mock.patch.dict(spec, {'max': False}):
            with self.assertRaisesRegex(ValueError, r'from_telvanni_hortator_to_yngling_vote: stage axesale: '
                                                    r'lorbumol gro-aglakh offers \d+ for war_axe_airan_ammu'):
                ledger(YNGLING)

    def test_the_rung_passes_with_the_sale_and_ynglings_vote(self):
        lines = self.run_yngling()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        ups = [int(x.split()[-1].rstrip(')')) for x in lines if x.startswith('Event: Journal updated (id: B6_YnglingHort')]
        self.assertEqual(ups, [20, 50])
        done = [x.split(' (')[0].split(' ', 3)[3] for x in lines if x.startswith('barter: sell: done: ')]
        self.assertEqual(done, ['1 war_axe_airan_ammu'])
        # the purse read at the start, before and after each ride, the sale and Yngling's window, and at the end: the
        # ledger's rows
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse = self.SAVED['items']['gold_001']
        want, now = [purse], purse
        for st, c, w, after in dict(ledger(YNGLING))[YNGLING]:
            if c and not w.startswith('stated: '):
                want, now = want + [now, after], after
        self.assertEqual(gold, want + [now])
        self.assertEqual(now, purse - gold_floor(YNGLING, 'start') + self.offer() - 2000)

    def test_a_sale_the_merchant_cannot_pay_stops_the_rung_by_name(self):
        # Lorbumol gro-Aglakh with no gold (Max Sale asks nothing he holds): the page refuses the sale, its done line
        # never comes, and the run stops in the Guild of Fighters, never at Yngling's window it could not pay
        with mock.patch.dict(MERCHANT_GOLD, {'lorbumol gro-aglakh': 0}):
            lines = self.run_yngling()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage axesale, '), '\n'.join(v.lines()))
        self.assertTrue([x for x in lines if x.startswith('barter: sell: REFUSED: merchant cannot pay: war_axe_airan_ammu ')])
        self.assertFalse([x for x in lines if x.startswith('interact: start: person yngling half-troll')])

    def test_a_worn_axe_refused_by_the_page_fails_the_sale(self):
        # the Airan-Ammu axe still worn (the equip of the stage before not taken): the Sell page hides it, the word
        # refuses it as equipped, and the run stops at the sale by name
        refused = ['barter: sell: REFUSED: equipped: war_axe_airan_ammu "War Axe of Airan-Ammu" is worn, and the Sell '
                   'page hides a kind of which a copy is worn; the Barter page closed']
        lines = self.run_yngling(change={('dbg barter sell war_axe_airan_ammu 1 max', 1): {'out': refused}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage axesale, '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('interact: start: person yngling half-troll')])

    def test_a_purse_under_the_rides_stops_at_the_start(self):
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=gold_floor(YNGLING, 'start') - 1))
        lines = self.run_yngling(saved=saved)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 0 the start state (stage start): '), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith(('goto: start: ', 'travel: ride'))])

    def test_a_sale_short_of_his_4000_fails_by_name(self):
        # Lorbumol gro-Aglakh with less than the master's 4000 (a trade before ours): Max Sale pays what he holds, and
        # the stage fails by name for his purse (merchant_gold); a purse that rose short of the line's figure fails it too
        with mock.patch.dict(MERCHANT_GOLD, {'lorbumol gro-aglakh': 3000}):
            lines = self.run_yngling()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage axesale, '), '\n'.join(v.lines()))
        self.assertIn('the sale did not take the merchant\'s whole purse of 4000 gold', line)
        lines = self.run_yngling()
        sold = [i for i, x in enumerate(lines) if x.startswith('barter: sell: done: 1 war_axe_airan_ammu ')][0]
        after = [i for i, x in enumerate(lines) if i > sold and x.startswith('getitemcount gold_001 -> ')][0]
        lines[after] = 'getitemcount gold_001 -> %d' % (int(lines[after].split()[-1]) - 1)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage axesale, '), '\n'.join(v.lines()))
        self.assertIn('the player\'s purse rose by 3999 gold', line)

    def test_a_payment_other_than_his_2000_fails_the_vote_by_name(self):
        # the purse read after his vote short of the 2000 drop (the row took something else): rung 6 of his stage fails
        # by name, never passed on the Event line alone; and a stage with no read after the vote cannot pass
        lines = self.run_yngling()
        voted = [i for i, x in enumerate(lines) if x.startswith('Event: Journal updated (id: B6_YnglingHort, index 50)')][0]
        after = [i for i, x in enumerate(lines) if i > voted and x.startswith('getitemcount gold_001 -> ')][0]
        lines[after] = 'getitemcount gold_001 -> %d' % (int(lines[after].split()[-1]) - 500)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 6 '), '\n'.join(v.lines()))
        self.assertIn('the player\'s purse fell by 2500 gold', line)
        problem, _ = ql.talk_paid(2000, ['Autodialogue step 1/1 choice:1: OK: topic "Hlaalu Hortator", INFO entry 6703, '
                                         'generation 2', 'getitemcount gold_001 -> 3412'])
        self.assertIn('is not read before and after the conversation', problem)

    def test_yngling_without_the_2000_taken_fails_the_vote(self):
        # his 2000's row answered without its RemoveItem: the stage fails for its effect
        talks = YNGLING_TALKS[:2] + (('Hlaalu Hortator', 6703, a2_4('B6_YnglingHort', 50, YNGLING_50)),) + \
            YNGLING_TALKS[3:]
        v, line = judge(self.run_yngling(talks=talks))
        self.assertIn('(stage yngling', line, '\n'.join(v.lines()))

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_yngling()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/yngling_vote.aws',
            'dbg loadgame: loading file saves/files/yngling_vote.aws', 'Game restored: Hors.'])


DREN_STEPS = 412   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 68's places (Morrowind.esm; the room map the dev9 build's room table gives): Yngling Manor's door to St. Olms
# Plaza (to -385.4 -79.3 -451.2 in the Plaza), Dren's Villa's front door in cell 2,-7 (the open world's map vf1164, its
# origin 5120 -13312: the local its global over 4 less the origin; to 897.3 880.0 3941.8 in the villa, by its own front
# door 179480) and Orvas Dren (NPC orvas dren druglord); the rooms' places the master's position over 4
DREN_VILLA = ql.MAPS['dren']
MANOR_OUT, DREN_DOOR, DREN_REF = 215518, 178904, 179570
ROOMS[DREN_VILLA] = "Dren Plantation, Dren's Villa"
PLACES[MANOR_OUT] = ('door', 'in_velothismall_ndoor_01', YNGLING_MANOR, None, None, '-64 112 -64', None)
PLACES[DREN_DOOR] = ('door', 'hlaal_loaddoor_01', 'vf1164', '2,-7', 'Ascadian Isles Region', '620 -622 274',
                     '22958 -55734 1097')
PLACES[DREN_REF] = ('person', 'orvas dren druglord', DREN_VILLA, None, None, '849 824 4055', None)
BEHIND[MANOR_OUT] = (OLMS_PLAZA, 'map %s, Interior, cell "Vivec, St. Olms Plaza", local -385 -79 -451, facing N'
                     % OLMS_PLAZA)
BEHIND[DREN_DOOR] = (DREN_VILLA, 'map %s, Interior, cell "Dren Plantation, Dren\'s Villa", local 897 880 3942, facing S'
                     % DREN_VILLA)
# the road's points (tools/walk_route.py --swim on the dev9 build's standing hull, from the caravaner Adondasi Sadalvel
# to the villa's door; the original's global units): north to the water's edge, the swim (into the water, then over the
# bay of cell 2,-8: 1940 units in the water) and up the north shore into cell 2,-7
DREN_ROAD = ((32144, -72080, 504), (32048, -71984, 551), (31920, -71792, 635), (29776, -69008, 670),
             (28560, -67088, 805), (28432, -66928, 863), (28208, -66288, 874), (26128, -63728, 862),
             (25968, -63248, 854), (25808, -62960, 922), (25648, -62416, 1070), (23792, -60464, 306),
             (23664, -60112, 67))
DREN_SWIM = ((23600, -59952, 0), (22448, -58224, 73))
DREN_SHORE = ((22288, -58032, 211), (22224, -57712, 396), (22128, -57616, 435), (21872, -57360, 562),
              (22000, -56912, 794), (22224, -56688, 889), (22288, -56336, 946), (22384, -55888, 885),
              (22480, -55760, 881), (22800, -55600, 907), (22832, -55600, 910), (22832, -55632, 927))
# the open world's maps of the cells the points end in outside Vivec's own map (the dev9 build's region directory, the
# first row whose core holds the point): the model's map after a point there
DREN_FRAMES = {(3, -8): 'vf1240', (2, -8): 'vf1160', (2, -7): 'vf1164'}


def frame_at(x, y, now, frames):
    """The map a road's point at the original's X Y ends in, from the map NOW (engine/aga/src/aw_world.c
    AW_WorldDestination): a town's core first, Vivec's (config/vivec_city.json: its centre 32768 -92160 and its handoff
    core, cells 1 to 6 by -14 to -9; 32 of its units more while the player is in it), then the open world's map of the
    point's cell (FRAMES, the dev9 build's region directory), else NOW."""
    grace = 128 if now == 'vivec_city' else 0
    if 8192 - grace <= x <= 57344 + grace and -114688 - grace <= y <= -65536 + grace:
        return 'vivec_city'
    return frames.get((x // 8192, y // 8192), now)
# Orvas Dren's Hlaalu Hortator at 70 (the four Choice rows listed, no journal), the row against the Empire (50: his vote
# and his word to Nevena Ules and Velanda Omani), goodbye (the model's INFO numbers; the master's text of the index)
DREN_50 = 'Orvas Dren agreed to use his influence with Nevena Ules and Velanda Omani to have me named Hlaalu Hortator.'
DREN_TALKS = (
    ('Hlaalu Hortator', 6801, []),
    ('Hlaalu Hortator', 6802, a2_4('B6_DrenHortator', 50, DREN_50)),
    (None, -1, []),
)
TITLES.setdefault('B6_DrenHortator', 'Hlaalu Hortator')
# his Persuasion window's tries, in order (success, the disposition it adds or takes): from his derived 0 (dren_start),
# a median run of the persuasion formula (engine/aga/src/aw_dial.c AW_DialPersuade with Morrowind.esm's settings; Bribe
# 100 from 0 to 70 in 20000 runs: a median of 6 tries and 500 gold, p90 600, p99 700): five successes of six reach 82
# (BRIBES_PAID)
DREN_BRIBES = ((True, 10), (True, 10), (True, 19), (False, -1), (True, 19), (True, 25))
# FACT Camonna Tong's reactions (Morrowind.esm FACT ANAM/INTV): toward itself 3, the Blades -2, the Ashlanders, the
# Fighters and Mages Guilds, House Redoran and the Temple -1, House Telvanni none
CAMONNA_REACTIONS = {'camonna tong': 3, 'blades': -2, 'ashlanders': -1, 'fighters guild': -1, 'mages guild': -1,
                     'redoran': -1, 'temple': -1}


def dren_start():
    """Orvas Dren's disposition toward the preset character as rung 68 starts, the weapon put away: where his Persuasion
    window starts (tools/dialogue_lut.py derived_disposition: his record's 30, no race bonus, the Personality term, and
    the Camonna Tong's reaction toward the player's factions then, the lowest: the Blades')."""
    import dialogue_lut as D
    factions = FACTIONS + ('camonna tong',)
    reactions = dict(REACTIONS)
    reactions.update({('camonna tong', f): r for f, r in CAMONNA_REACTIONS.items()})
    table = dict(TRADE, factions=list(factions),
                 reactions=[(factions.index(a), factions.index(b), r) for (a, b), r in sorted(reactions.items())])
    return D.derived_disposition(table, 30, False, HORS['personality'], 0, 'camonna tong',
                                 {f: (r, False) for f, r in ranks_at(DREN).items()})


def dren_load(items):
    """The model's load at rung 68 (the run reads the real one): rung 58's KIT_LOAD less what rung 67's save no longer
    holds (the Shadow Shield 15, the Fireblade 8, the Quality Rising Force 0.5) and the unsold pieces carried
    (ql.DREN_LOAD) at their record weights."""
    return KIT_LOAD - 15 - 8 - 0.5 + sum(w * items.get(i, 0) for i, w in ql.DREN_LOAD)


class DrenVoteRun(YnglingVoteRun):
    """YnglingVoteRun from Yngling Manor: the doors out to the canton's top, the run to the strider port, the road's
    points (DREN_FRAMES: the map each ends in), the load read (dren_load; STRENGTH the Strength read), the swim, Dren's
    Villa's door, Orvas Dren's Persuasion window from his own disposition (dren_start; DREN_BRIBES) and his answers
    (DREN_TALKS). The silver war axe is worn (rung 67 put it on)."""

    def __init__(self, strength=60, **kw):
        kw.setdefault('talks', DREN_TALKS)
        kw.setdefault('bribes', DREN_BRIBES)
        super().__init__(**kw)
        self.strength = strength
        self.game['right'] = 'silver war axe'

    def persuade_start(self):
        return dren_start()

    FRAMES = DREN_FRAMES

    def command(self, text, n):
        g = self.game
        m = POINT.match(text)
        if m:   # the map the point ends in (the engine's handoff over the borders on the way)
            g['map'] = frame_at(int(m.group(1)), int(m.group(2)), g['map'], self.FRAMES)
        if text == 'dbg inventory kinds':   # aw_inventory.c: the item table and the load (AW_ItemsBurden)
            kinds = sum(1 for c in g['items'].values() if c > 0)
            return ['DIAGNOSTIC item table: %d kinds carried, %d rows, 2 blocks of 32, names 610 of 4096 bytes, 8192 '
                    'bytes; load %.2f' % (kinds, kinds, dren_load(g['items']))]
        if text == 'player->getstrength':   # aw_mwconsole.c, the console's form
            return ['getstrength -> %d' % self.strength]
        return super().command(text, n)


class DrenVoteTests(unittest.TestCase):
    """Rung 68 as a waypoint entry (quests/main/from_yngling_vote_to_dren_vote): from the named save yngling_vote in
    Yngling Manor, out to the canton's top and over the walkways to the strider port, the road's points north over the
    Ascadian Isles, the load read and the swim over the bay of cell 2,-8, the north shore to Dren's Villa, Orvas Dren
    bribed to 70 on the Persuasion window and his row against the Empire (B6_DrenHortator 50), kept over dren_vote."""

    # rung 67's save as the model holds it: Yngling Half-Troll's vote, the War Axe of Airan-Ammu sold, the ledger's purse
    SAVED = {'map': YNGLING_MANOR,
             'journal': dict(YnglingVoteTests.SAVED['journal'], B6_YnglingHort=50),
             'items': dict(YnglingVoteTests.SAVED['items'], gold_001=saved_gold(DREN), war_axe_airan_ammu=0)}

    def run_dren(self, **kw):
        ladder_chain(DREN)   # the chain to rung 68, refused by name while an entry on it is missing
        return DrenVoteRun(quest=DREN, total=DREN_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    def steps(self):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (DREN + '.awdbg'))]

    def test_the_waypoint_starts_from_rung_67s_save(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(DREN)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'yngling_vote', 'from': YNGLING, 'file': True})
        self.assertEqual(e['header']['saves'], ['dren_vote'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        self.assertEqual(ladder_chain(DREN)[-2:], [YNGLING, DREN])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (DREN + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[DREN]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), DREN_STEPS)
        texts = [t for _, t in steps]
        # his topic after the bribes, the row against the Empire (the page's row 3, the script's Choice 2) and goodbye;
        # the one persuasion the Bribe 100 row of his window; no item given, journal set, lock opened, kill, cast,
        # teleport or potion
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['persuade:bribe100 until 70 max 20', 'topic:hlaalu_hortator', 'choice:3', 'goodbye'])
        self.assertEqual([t for t in texts if 'persuade:' in t], ['dbg autodialogue guided persuade:bribe100 until 70 '
                                                                  'max 20'])
        self.assertFalse([t for t in texts if '->additem' in t or '->unlock' in t or '->lock' in t or '->removeitem'
                          in t.lower() or 'kill' in t.lower() and not t.startswith(('waitfor line "killed, ',
                                                                                    'assert journal ')) or
                          t.startswith(('player->set', 'dbg give', 'aw_inventory', 'dbg persuade', 'dbg disposition',
                                        'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg magic',
                                        'dbg inventory use', 'dbg barter', 'dbg travel'))])
        self.assertFalse([t for t in texts if t.startswith(('journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ',
                                                            'dbg wait', 'dbg rest', 'set gamehour', 'addtopic',
                                                            'dbg topic', 'dbg unlock', 'dbg doorlocks', 'dbg god',
                                                            'dbg vanish', 'aw_placed aim', 'dbg aim', 'positioncell',
                                                            'dbg fly', 'dbg travel walk', 'dbg consume',
                                                            'dbg levitate on'))
                          or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower()
                          or '->moddisposition' in t.lower() or '->setdisposition' in t.lower()])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t)])
        # on foot, by the run key and swimming: the doors out to the canton's top, the run to the strider port, the
        # road's points, the load and the Strength read before the swim, the swim's two points, the north shore's, the
        # villa's door; the purse read at the start, before Dren's window, after the bribes, after his vote and before
        # the save
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg goto point ',
                                                 'player->getitemcount', 'dbg inventory kinds', 'player->getstrength'))]
        purse = 'player->getitemcount gold_001'

        def door(ref, to):
            return ['dbg goto ref %d walk path' % ref, 'dbg interact ref %d walk path' % ref, 'waitfor map %s timeout 300'
                    % to]

        def points(at):
            return ['dbg goto point %d %d %d run path' % p for p in at]
        want = ([purse] + door(MANOR_OUT, OLMS_PLAZA) + door(PLAZA_WEST, 'vivec_city') +
                ['dbg goto ref %d run path' % ADONDASI_REF] + points(DREN_ROAD) +
                ['dbg inventory kinds', 'player->getstrength'] + points(DREN_SWIM) + points(DREN_SHORE) +
                door(DREN_DOOR, DREN_VILLA) + [purse, 'dbg interact ref %d walk path' % DREN_REF, purse, purse, purse])
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x],
                         [x for i, x in enumerate(want) if not i or want[i - 1] != x])
        # the swim is its stage's first leg, after the load read in the stage's own lines
        swim = texts.index('echo ladder drenswim: leg 1 of 3, into the water and the swim over the bay of cell 2,-8 to '
                           'its north shore')
        self.assertLess(texts.index('dbg inventory kinds'), swim)
        self.assertLess(texts.index('echo ladder drenswim: the load carried read against the Strength before the swim '
                                    '(the original\'s capacity, Strength x 5)'), texts.index('dbg inventory kinds'))
        self.assertEqual(ql.QUESTS[DREN]['stages'][2]['load'], ql.DREN_LOAD)
        # the weapon put away before his window (fDispWeaponDrawn)
        at = texts.index('dbg interact ref %d walk path' % DREN_REF)
        self.assertIn('dbg ready none', texts[at - 4:at])
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (ADONDASI_REF, DREN_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        for ref in (MANOR_OUT, PLAZA_WEST, DREN_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[DREN]['stages'] if s['kind'] == 'road'], [1] * 2)
        for log in ('start', 'drenroad-leg4', 'drenswim', 'drenswim-leg1', 'drenswim-leg2', 'dren', 'drenkept'):
            self.assertIn('dbg logtofile r68-%s' % log, texts)

    def test_the_start_reads_what_rung_67_kept(self):
        # every journal and item rung 67's kept segment reads after its load is read again at rung 68's start
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_yngling_vote.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_yngling_vote.awdbg')]
        for line in [t for t in kept if t.startswith(('assert map ', 'assert journal ', 'assert item war_axe',
                                                      'assert bounty '))]:
            self.assertIn(line, start)
        end = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_dren_vote.awdbg')]
        for line in ('assert map %s' % DREN_VILLA, 'assert journal B6_DrenHortator = 50',
                     'assert journal B6_YnglingHort = 50', 'assert journal B6_BeroHort = 50',
                     'assert journal B6_UlesHort = 0', 'assert journal B6_OmaniHort = 0',
                     'call mechanics/saves/console_named_save dren_vote'):
            self.assertIn(line, end)

    def test_dren_is_bribed_from_his_derived_disposition(self):
        # his 30 toward the preset character: Personality 30 takes 10, the Camonna Tong's reaction to the Blades (the
        # player's rank 5) takes (5 x 0.5 + 1) x 3 x 2 = 21: 0 after the clamp; the model's page opens there, and the
        # model's tries reach 70 at the sixth, the successes the ledger counts
        self.assertEqual(ranks_at(DREN).get('blades'), 5)
        self.assertEqual(dren_start(), 0)
        run = [0]
        for _, rise in DREN_BRIBES:
            run.append(run[-1] + rise)
        self.assertGreaterEqual(run[-1], 70)
        self.assertLess(max(run[:-1]), 70)
        self.assertEqual(sum(1 for won, _ in DREN_BRIBES if won), BRIBES_PAID[(DREN, 'dren')])
        lines = self.run_dren()
        tries = [x for x in lines if re.match(r'^Autodialogue step 1/1 persuade:bribe100: try \d+/20: ', x)]
        self.assertEqual(len(tries), len(DREN_BRIBES))
        self.assertIn('disposition 0 to 10, ', tries[0])

    def test_the_gold_is_checked_at_the_start_and_the_bribes_exact(self):
        # one gold check at the start, the floor the worst case of his bribes takes (BRIBES_WORST, the header's 900),
        # never the model's run's 500; the bribes themselves read exact: the talk's paid 'bribes', the purse before his
        # window and after his vote down by what the try lines took
        texts = self.steps()
        self.assertIn(DREN, GOLD_FLOORS)
        checks = [t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)]
        self.assertEqual(checks, ['waitfor item gold_001 >= %d timeout 10' % gold_floor(DREN, 'start')])
        self.assertEqual(gold_floor(DREN, 'start'), BRIBES_WORST[(DREN, 'dren')] * ql.BRIBE['persuade:bribe100'])
        self.assertEqual(gold_floor(DREN, 'start'), 900)
        self.assertGreater(BRIBES_WORST[(DREN, 'dren')], BRIBES_PAID[(DREN, 'dren')])
        self.assertIn('The worst case of his bribes allowed for is %d gold' % gold_floor(DREN, 'start'),
                      ' '.join(t.lstrip('# ') for t in (ROOT / 'tests' / 'macros' / (DREN + '.awdbg')).read_text(
                          encoding='utf-8').split('\n') if t.startswith('#')))
        self.assertGreaterEqual(saved_gold(DREN), gold_floor(DREN, 'start'))
        self.assertEqual(texts[texts.index(checks[0]) - 1], 'player->getitemcount gold_001')
        said = [t for t in texts if t.startswith('echo the gold ledger carries ')]
        self.assertEqual(len(said), 2)
        taken = -dict((st, c) for st, c, _, _ in dict(ledger(DREN))[DREN])['dren']
        self.assertTrue(said[0].endswith(', and Orvas Dren\'s bribes are allowed up to %d and take %d in the model\'s '
                                         'run' % (gold_floor(DREN, 'start'), taken)), said[0])
        self.assertEqual(tql.ql_stage(DREN, 'dren')['paid'], 'bribes')
        rows = dict(ledger(DREN))[DREN]
        self.assertEqual([(st, c) for st, c, _, _ in rows], [('dren', -500)])
        lines = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_dren_vote.awdbg')]
        self.assertIn('player->getitemcount gold_001', lines[:lines.index('dbg interact ref %d walk path' % DREN_REF)])
        self.assertIn('player->getitemcount gold_001', lines[lines.index('waitfor journal B6_DrenHortator = 50 timeout '
                                                                         '10'):])

    def test_the_rung_passes_with_dren_bribed_and_his_vote(self):
        lines = self.run_dren()
        v, line = judge(lines)
        self.assertEqual(line, held_by([], 'the road 7 legs, 7 without a teleport; persuasions played: dren '
                                           '(persuade:bribe100: disposition 0 to 82 in 6 tries, 500 gold); load '
                                           'carried: drenswim (%.2f of 300, Strength 60 x 5)' % dren_load(
                                               self.SAVED['items'])), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        ups = [int(x.split()[-1].rstrip(')')) for x in lines if x.startswith('Event: Journal updated (id: B6_DrenHortat')]
        self.assertEqual(ups, [50])
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        purse = self.SAVED['items']['gold_001']
        self.assertEqual(gold, [purse, purse, purse - 500, purse - 500, purse - 500])

    def test_a_purse_under_the_worst_case_stops_at_the_start(self):
        # 800 gold: more than the model's run's 500, less than the 900 allowed for: the start's check stops the run by
        # name before the road, never halfway through his bribes
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=800))
        lines = self.run_dren(saved=saved)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage start', line)
        self.assertIn('gold_001', line)
        self.assertFalse([x for x in lines if 'persuade:bribe100: try ' in x])
        self.assertFalse([x for x in lines if x.startswith('goto: done: reached')])

    def test_bribes_short_of_70_stop_at_his_window(self):
        # every try failed (his rolls): the goal not reached within the 20, the page closed, and no vote asked
        lines = self.run_dren(bribes=((False, 0),) * 20)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage dren', line)
        self.assertFalse([x for x in lines if x.startswith('Event: Journal updated (id: B6_DrenHortator')])

    def test_a_purse_fall_other_than_the_bribes_fails_the_vote_by_name(self):
        # the purse read after his vote 100 short of the bribes' 500 (a row took something else): rung 6 fails by name
        lines = self.run_dren()
        voted = [i for i, x in enumerate(lines) if x.startswith('Event: Journal updated (id: B6_DrenHortator, index 50)')][0]
        after = [i for i, x in enumerate(lines) if i > voted and x.startswith('getitemcount gold_001 -> ')][0]
        lines[after] = 'getitemcount gold_001 -> %d' % (int(lines[after].split()[-1]) - 100)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 6 '), '\n'.join(v.lines()))
        self.assertIn('the player\'s purse fell by 600 gold', line)
        self.assertIn('not by the 500 the stage\'s bribes took on their try lines', line)

    def test_a_vote_without_its_journal_fails(self):
        # the row answered without its journal (another row picked): the stage fails for its journal
        talks = DREN_TALKS[:1] + (('Hlaalu Hortator', 6802, []),) + DREN_TALKS[2:]
        v, line = judge(self.run_dren(talks=talks))
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage dren', line)

    def test_a_load_over_the_capacity_fails_before_the_swim(self):
        # Strength 10 (capacity 50) under the model's load: the swim's stage fails by name with the heaviest unsold
        # pieces, never the swim tried over-burdened
        v, line = judge(self.run_dren(strength=10))
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage drenswim', line)
        self.assertIn('the load %.2f over the capacity 50 (Strength 10 x 5); the heaviest unsold pieces carried: '
                      'bonemold_boots (16), bonemold_towershield (13)' % dren_load(self.SAVED['items']), line)

    def test_a_swim_without_the_load_read_fails(self):
        v, line = judge(self.run_dren(change={('dbg inventory kinds', 1): {'out': []}}))
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage drenswim', line)
        self.assertIn('no line for the load read (dbg inventory kinds', line)

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_dren()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/dren_vote.aws',
            'dbg loadgame: loading file saves/files/dren_vote.aws', 'Game restored: Hors.'])


OMANI_STEPS = 799   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 69's places (Morrowind.esm; the room maps the builder's room table gives; an exterior local its global over 4
# less its map's origin): Dren's Villa's front door out (to 22852.0 -55642.6 1068.1, cell 2,-7, facing NW), Ules Manor's
# door in cell 5,-7 (to -247.9 690.3 -545.8 in the manor, facing N) and its door out (to 45837.7 -49287.0 1040.9, facing
# N), Nevena Ules, Omani Manor's lower door in cell 7,-12 (to 4096.5 2581.9 15706.0 in the manor, facing N) and Velanda
# Omani upstairs; the rooms' places the master's position over 4
ULES_MANOR, OMANI_MANOR = ql.MAPS['ules'], ql.MAPS['omani']
VILLA_OUT, ULES_DOOR, ULES_REF, ULES_OUT, OMANI_DOOR, OMANI_REF = 179480, 75808, 366334, 194117, 275011, 275216
ROOMS[ULES_MANOR], ROOMS[OMANI_MANOR] = 'Ules Manor', 'Omani Manor'
PLACES[VILLA_OUT] = ('door', 'in_hlaalu_loaddoor_01', DREN_VILLA, None, None, '896 920 3952', None)
PLACES[ULES_DOOR] = ('door', 'hlaal_loaddoor_01', 'vf1383', '5,-7', 'Ascadian Isles Region', '169 941 274',
                     '45732 -49486 1097')
PLACES[ULES_REF] = ('person', 'nevena ules', ULES_MANOR, None, None, '36 256 -28', None)
PLACES[ULES_OUT] = ('door', 'in_hlaalu_loaddoor_01', ULES_MANOR, None, None, '-64 128 -128', None)
PLACES[OMANI_DOOR] = ('door', 'hlaal_loaddoor_01', 'vf1493', '7,-12', 'Ascadian Isles Region', '-656 376 200',
                      '58815 -92703 800')
PLACES[OMANI_REF] = ('person', 'velanda omani', OMANI_MANOR, None, None, '1098 822 4038', None)
BEHIND[VILLA_OUT] = ('vf1164', 'map vf1164, Exterior, cell 2,-7 (Ascadian Isles Region), local 593 -599 267, global 22852 '
                                '-55643 1068, facing NW')
BEHIND[ULES_DOOR] = (ULES_MANOR, 'map %s, Interior, cell "Ules Manor", local -62 173 -136, facing N' % ULES_MANOR)
BEHIND[ULES_OUT] = ('vf1383', 'map vf1383, Exterior, cell 5,-7 (Ascadian Isles Region), local 195 990 260, global 45838 '
                              '-49287 1041, facing N')
BEHIND[OMANI_DOOR] = (OMANI_MANOR, 'map %s, Interior, cell "Omani Manor", local 1024 646 3927, facing N' % OMANI_MANOR)
# the roads' points (tools/walk_route.py on the dev9 build's standing hull; the original's global units): the dry way
# from the villa to Ules Manor (margin 8192), down to the river's edge, the swim over it (2139 units in the water) and up
# its south shore to the point P4 in cell 5,-8; from P4 over the hills east of Vivec to P5 in cell 6,-10, down to the
# inlet's edge, the swim over it (1521 units) and up to Omani Manor's lower door
ULES_ROAD = ((22832, -55472, 900), (22960, -55376, 907), (23472, -54896, 989), (23504, -54864, 995),
             (23472, -52784, 895), (23472, -52752, 898), (25104, -49232, 833), (26064, -45264, 786),
             (26096, -44656, 702), (26192, -43024, 825), (26672, -41968, 592), (26768, -41872, 570),
             (26864, -41776, 547), (27216, -41488, 468), (29680, -41488, 612), (29872, -41872, 448),
             (29904, -41936, 442), (30896, -41872, 510), (34000, -41968, 722), (35408, -42096, 779),
             (36592, -42800, 803), (39408, -44496, 985), (42160, -46384, 746), (45328, -48944, 878),
             (45840, -49264, 906))
ULES_SHORE = ((46032, -49360, 898), (46128, -49456, 895), (46256, -50000, 858), (46608, -50768, 638),
              (46800, -51376, 559), (47280, -51952, 503), (47472, -52400, 353), (47824, -52784, 137),
              (47856, -52976, 41), (47824, -53008, 10))
ULES_SWIM = ((48208, -55824, 254),)
ULES_UP = ((47248, -56816, 891), (47696, -60208, 848), (47664, -62416, 776), (47632, -62448, 769))
OMANI_DRY = ((47728, -66576, 1143), (48112, -68880, 1077), (48624, -71824, 891), (48752, -71952, 916),
             (48784, -71984, 923), (49104, -76048, 1066), (49104, -76464, 1063), (49328, -76880, 1016),
             (49552, -77584, 922), (49648, -77712, 940), (50672, -78832, 1352))
OMANI_SHORE = ((50608, -79376, 1328), (50864, -82640, 1209), (51600, -84240, 1052), (51632, -85104, 767),
               (51728, -85232, 645), (51696, -85264, 623), (51728, -85296, 590), (51696, -85328, 568),
               (51856, -85488, 396), (51824, -85520, 375), (51952, -85648, 286), (52112, -86064, 102),
               (52208, -86160, 48))
OMANI_SWIM = ((53392, -87472, 59),)
OMANI_UP = ((54288, -87472, 429), (56400, -89424, 1032), (57392, -90928, 813), (58672, -92560, 651))
# the open world's maps of the cells the points end in outside Vivec's core (the dev9 build's region directory, the
# first row whose core holds the point)
OMANI_FRAMES = {(2, -7): 'vf1164', (3, -7): 'vf1244', (3, -6): 'vf1248', (4, -6): 'vf1325', (5, -6): 'vf1387',
                (5, -7): 'vf1383', (5, -8): 'vf1382', (7, -12): 'vf1493'}
# their Hlaalu Hortator rows once Orvas Dren has agreed (the model's INFO numbers; the master's texts of index 50), each
# followed by goodbye
ULES_50 = ('Nevena Ules seemed very nervous when I asked her to confirm me as Hortator of House Hlaalu. She agreed '
           'immediately, and seemed very anxious to please me. Now I have her vote for Hlaalu Hortator.')
OMANI_50 = ('When I asked that Velanda Omani name me Hortator of House Hlaalu, she agreed immediately. She seemed very '
            'anxious to please me. Now I have her vote for Hlaalu Hortator.')
OMANI_TALKS = (
    ('Hlaalu Hortator', 6901, a2_4('B6_UlesHort', 50, ULES_50)),
    (None, -1, []),
    ('Hlaalu Hortator', 6902, a2_4('B6_OmaniHort', 50, OMANI_50)),
    (None, -1, []),
)
TITLES.setdefault('B6_UlesHort', 'Hlaalu Hortator')
TITLES.setdefault('B6_OmaniHort', 'Hlaalu Hortator')
FISH = ('dbg fightallhostiles: enemy 1: %s (reference %d, creature), 300 units away',
        'dbg fightallhostiles: OK: all enemies down after 9.0 s: 1 enemy, 1 killed, 0 failed: 6 swings, 4 hits, 2 misses, '
        '23 health dealt, 5 taken, 0 blocked, 0 heals; once')


def shortcuts(texts):
    """The steps of TEXTS that stand in for the player: an item given, a journal set, a lock opened, a kill, a cast, a
    teleport, a potion, a persuasion or disposition forced, a barter or ride by the debug words. The Magic list's
    read-out (ql.SPELL_LIST: it casts nothing) is none, as tools/macro_library.py's force-cast rule leaves it out."""
    return [t for t in texts if t not in ql.SPELL_LIST and (
            '->additem' in t or '->unlock' in t or '->lock' in t or '->removeitem' in t.lower()
            or 'kill' in t.lower() and not t.startswith(('waitfor line "killed, ', 'assert journal '))
            or t.startswith(('player->set', 'dbg give', 'aw_inventory', 'dbg persuade', 'dbg disposition',
                             'dbg npcattack', 'dbg cast', 'aw_magic', 'dbg door ', 'dbg magic', 'dbg inventory use',
                             'dbg barter', 'dbg travel', 'journal ', 'dbg tp', 'coc ', 'coe ', 'dbg time ', 'dbg wait',
                             'dbg rest', 'set gamehour', 'addtopic', 'dbg topic', 'dbg unlock', 'dbg doorlocks',
                             'dbg god', 'dbg vanish', 'aw_placed aim', 'dbg aim', 'positioncell', 'dbg fly',
                             'dbg consume', 'dbg levitate on'))
            or re.match(r'^dbg quest \S+ \S', t) or '->modreputation' in t.lower() or '->moddisposition' in t.lower()
            or '->setdisposition' in t.lower() or re.match(r'^dbg (goto|interact) ref \S+ (auto|tp)', t))]


class OmaniVoteRun(DrenVoteRun):
    """DrenVoteRun from Dren's Villa: the villa's front door out, the dry way's points to Ules Manor (OMANI_FRAMES, Vivec's
    core), Nevena Ules's row, the load and the combat answer before each swim, the swims, Omani Manor's door and Velanda
    Omani's row (OMANI_TALKS). FISH: the road's points by (X, Y) where a creature that attacks is fought, its name and
    reference (HOSTILE names the same points)."""

    FRAMES = OMANI_FRAMES

    def __init__(self, fish=None, **kw):
        kw.setdefault('talks', OMANI_TALKS)
        kw.setdefault('hostile', tuple(fish or ()))
        super().__init__(**kw)
        self.fish = fish or {}

    def command(self, text, n):
        g = self.game
        if text.startswith('dbg fightallhostiles') and g.get('hostile_at') in self.fish:
            g['hostile'] = False
            return [FISH[0] % self.fish[g['hostile_at']], FISH[1]]
        return super().command(text, n)


class OmaniVoteTests(unittest.TestCase):
    """Rung 69 as a waypoint entry (quests/main/from_dren_vote_to_omani_vote): from the named save dren_vote in Dren's
    Villa, on foot by the dry way to Ules Manor and Nevena Ules's vote (B6_UlesHort 50), the load and the combat answer
    before the swim over the river, over the hills east of Vivec and the swim over the inlet to Omani Manor and Velanda
    Omani's vote (B6_OmaniHort 50), kept over omani_vote. No gold taken."""

    # rung 68's save as the model holds it: Orvas Dren's vote, the ledger's purse after his bribes
    SAVED = {'map': DREN_VILLA,
             'journal': dict(DrenVoteTests.SAVED['journal'], B6_DrenHortator=50),
             'items': dict(DrenVoteTests.SAVED['items'], gold_001=saved_gold(OMANI))}

    def run_omani(self, **kw):
        ladder_chain(OMANI)   # the chain to rung 69, refused by name while an entry on it is missing
        return OmaniVoteRun(quest=OMANI, total=OMANI_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    def steps(self):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (OMANI + '.awdbg'))]

    def pass_line(self, fought=('none attacked', 'none attacked')):
        load = dren_load(self.SAVED['items'])
        return held_by([], 'the road 12 legs, 12 without a teleport; load carried: ulesswim (%.2f of 300, Strength 60 x 5), '
                           'omaniswim (%.2f of 300, Strength 60 x 5); swims played: ulesswim (the weapon readied, the '
                           'healing on at 50 %%; in reach h2o_slaughterfish 391214; fought: %s), omaniswim (the weapon '
                           'readied, the healing on at 50 %%; in reach ex_ascadianisles_lev+2 391190; fought: %s)' % (
                               load, load, fought[0], fought[1]))

    def test_the_waypoint_starts_from_rung_68s_save(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(OMANI)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'dren_vote', 'from': DREN, 'file': True})
        self.assertEqual(e['header']['saves'], ['omani_vote'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        self.assertEqual(ladder_chain(OMANI)[-2:], [DREN, OMANI])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (OMANI + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[OMANI]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), OMANI_STEPS)
        texts = [t for _, t in steps]
        # each councilor's topic row and goodbye, nothing else asked: no persuasion, no Choice row, no gold
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['topic:hlaalu_hortator', 'goodbye'] * 2)
        self.assertEqual(shortcuts(texts), [])
        # one gold check, at the keep: the floor rung 70's start asks (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76, keep_gold), never the ledger's
        # figure (the purse in play is what the bribes' rolls of rung 68 left)
        self.assertEqual([t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)],
                         ['assert item gold_001 >= %d' % keep_gold(OMANI)])
        self.assertEqual(keep_gold(OMANI), gold_floor(CURIO, 'start'))
        # on foot, by the run key and swimming: the doors, the points, the load and the Strength read and the combat
        # answer before each swim; the purse read at the start, before and after each conversation and before the save
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg goto point ',
                                                 'player->getitemcount', 'dbg inventory kinds', 'player->getstrength',
                                                 'dbg ready ', 'dbg autoheal '))]
        purse = 'player->getitemcount gold_001'
        ready = ['dbg ready weapon', 'dbg autoheal 50 any']
        swim = ['dbg inventory kinds', 'player->getstrength'] + ready

        def door(ref, to):
            return ['dbg goto ref %d walk path' % ref, 'dbg interact ref %d walk path' % ref, 'waitfor map %s timeout 300'
                    % to]

        def points(*blocks):
            return ['dbg goto point %d %d %d run path' % p for b in blocks for p in b]
        want = ([purse] + ready + door(VILLA_OUT, 'vf1164') + points(ULES_ROAD) + door(ULES_DOOR, ULES_MANOR) +
                [purse, 'dbg interact ref %d walk path' % ULES_REF, purse] + swim + door(ULES_OUT, 'vf1383') +
                points(ULES_SHORE, ULES_SWIM, ULES_UP) + swim + points(OMANI_DRY, OMANI_SHORE, OMANI_SWIM, OMANI_UP) +
                door(OMANI_DOOR, OMANI_MANOR) + [purse, 'dbg interact ref %d walk path' % OMANI_REF, purse, purse,
                                                 'dbg autoheal off'])
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x],
                         [x for i, x in enumerate(want) if not i or want[i - 1] != x])
        # each swim is its stage's leg 3, after the stage's own reads and readiness
        for stage, legs in (('ulesswim', 4), ('omaniswim', 5)):
            at = [i for i, t in enumerate(texts) if t.startswith('echo ladder %s: leg 3 of %d, the swim over ' % (stage,
                                                                                                                  legs))]
            self.assertEqual(len(at), 1, stage)
            head = texts.index('echo ladder %s: the load carried read against the Strength, the weapon readied and the '
                               'healing on before the swim' % stage)
            first = [i for i, t in enumerate(texts) if t.startswith('echo ladder %s: leg 1 of ' % stage)][0]
            self.assertEqual([t for t in texts[head:first] if t in swim], swim, stage)
            self.assertLess(first, at[0])
            spec = tql.ql_stage(OMANI, stage)
            self.assertEqual((spec['legs'], spec['load']), (legs, ql.DREN_LOAD))
        self.assertEqual(tql.ql_stage(OMANI, 'ulesswim')['water'], {391214: 'h2o_slaughterfish'})
        self.assertEqual(tql.ql_stage(OMANI, 'omaniswim')['water'], {391190: 'ex_ascadianisles_lev+2'})
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[OMANI]['stages'] if s['kind'] == 'road'], [1] * 3)
        self.assertEqual([s.get('paid') for s in ql.QUESTS[OMANI]['stages'] if s['kind'] == 'talk'], [0, 0])
        # the place rows: the rooms' by the room table, the open world's by the map its point ends in (frame_at)
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (VILLA_OUT, ULES_REF, ULES_OUT, OMANI_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        for ref in (ULES_DOOR, OMANI_DOOR):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), PLACES[ref][2:4], ref)
        swum = [p for p in e['header']['place'] if 'swim' in p.get('object', '')]
        self.assertEqual([(p['map'], p['cell']) for p in swum], [('vf1383', '5,-7')] * 2 + [('vivec_city', '6,-11')] * 2)
        self.assertEqual([frame_at(*p, now, OMANI_FRAMES) for p, now in (
            (ULES_SHORE[-1][:2], 'vf1383'), (ULES_SWIM[0][:2], 'vf1383'), (OMANI_SHORE[-1][:2], 'vivec_city'),
            (OMANI_SWIM[0][:2], 'vivec_city'), (OMANI_UP[-1][:2], 'vivec_city'), (OMANI_DRY[0][:2], 'vf1382'))],
            ['vf1383', 'vf1383', 'vivec_city', 'vivec_city', 'vf1493', 'vivec_city'])
        for log in ('start', 'ulesroad-leg2', 'ules', 'ulesswim', 'ulesswim-leg3', 'omaniswim', 'omaniswim-leg3',
                    'omani', 'omanikept'):
            self.assertIn('dbg logtofile r69-%s' % log, texts)

    def test_the_start_reads_what_rung_68_kept(self):
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_dren_vote.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_dren_vote.awdbg')]
        for line in [t for t in kept if t.startswith(('assert map ', 'assert journal ', 'assert bounty '))]:
            self.assertIn(line, start)
        end = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_omani_vote.awdbg')]
        for line in ('assert map %s' % OMANI_MANOR, 'assert journal B6_UlesHort = 50', 'assert journal B6_OmaniHort = 50',
                     'assert journal B6_DrenHortator = 50', 'assert journal B6_YnglingHort = 50',
                     'assert journal B6_BeroHort = 50', 'assert journal B6_CurioHort = 0',
                     'call mechanics/saves/console_named_save omani_vote'):
            self.assertIn(line, end)

    def test_the_rung_passes_with_both_votes_and_no_gold(self):
        lines = self.run_omani()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        ups = [x.split('(id: ')[1].split(')')[0] for x in lines if x.startswith('Event: Journal updated (id: B6_')]
        self.assertEqual(ups, ['B6_UlesHort, index 50', 'B6_OmaniHort, index 50'])
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        self.assertEqual(gold, [saved_gold(OMANI)] * 6)
        self.assertEqual(dict(ledger(OMANI))[OMANI], [])
        self.assertNotIn(OMANI, GOLD_FLOORS)

    def test_a_fish_that_attacks_in_a_swim_is_fought_and_logged(self):
        # a slaughterfish attacks in the river's swim: fought by the road point's own fight, named in the result line
        fish = {ULES_SWIM[0][:2]: ('Slaughterfish', 391214), OMANI_SWIM[0][:2]: ('Slaughterfish', 391220)}
        v, line = judge(self.run_omani(fish=fish))
        self.assertEqual(line, self.pass_line(('Slaughterfish (reference 391214, leg 3)',
                                               'Slaughterfish (reference 391220, leg 3)')), '\n'.join(v.lines()))

    def test_a_swim_without_the_weapon_readied_or_the_healing_fails_by_name(self):
        for step, what in (('dbg ready weapon', 'the weapon readied'), ('dbg autoheal 50 any', 'the automatic healing '
                                                                                               'on')):
            v, line = judge(self.run_omani(change={(step, 2): {'out': []}}))
            self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 2 '), '\n'.join(v.lines()))
            self.assertIn('(stage ulesswim)', line)
            self.assertIn('no line before the swim for %s' % what, line)

    def test_a_load_over_the_capacity_fails_before_the_first_swim(self):
        v, line = judge(self.run_omani(strength=10))
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 2 '), '\n'.join(v.lines()))
        self.assertIn('(stage ulesswim)', line)
        self.assertIn('over the capacity 50 (Strength 10 x 5)', line)

    def test_a_vote_without_its_journal_fails(self):
        talks = OMANI_TALKS[:2] + (('Hlaalu Hortator', 6902, []),) + OMANI_TALKS[3:]
        v, line = judge(self.run_omani(talks=talks))
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage omani', line)

    def test_a_purse_fall_in_a_vote_fails_by_name(self):
        # the purse read after Nevena Ules's vote 50 short: a row took gold where none is taken
        lines = self.run_omani()
        voted = [i for i, x in enumerate(lines) if x.startswith('Event: Journal updated (id: B6_UlesHort, index 50)')][0]
        after = [i for i, x in enumerate(lines) if i > voted and x.startswith('getitemcount gold_001 -> ')][0]
        lines[after] = 'getitemcount gold_001 -> %d' % (int(lines[after].split()[-1]) - 50)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 6 '), '\n'.join(v.lines()))
        self.assertIn('(stage ules)', line)
        self.assertIn('the player\'s purse fell by 50 gold', line)

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_omani()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/omani_vote.aws',
            'dbg loadgame: loading file saves/files/omani_vote.aws', 'Game restored: Hors.'])


CURIO_STEPS = 618   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 70's places (Morrowind.esm; the room maps the builder's room table gives; Vivec's exterior local its global over
# 4 less its map's origin 8192 -23040): Omani Manor's lower door out (to 58689.3 -92574.8 742.1 in cell 7,-12, facing
# NW), the Hlaalu canton's north door in cell 2,-11 (to -32.2 1896.1 123.9 in the Hlaalu Plaza, facing S), the Plaza's
# door to Curio Manor (to 7.5 196.6 -171.2 in the manor, facing S) and Crassius Curio downstairs; the rooms' places the
# master's position over 4
CURIO_MANOR, HLAALU_PLAZA = ql.MAPS['curio'], ql.MAPS['hlaalu plaza']
OMANI_OUT, CANTON_NORTH, CURIO_DOOR, CURIO_REF = 275221, 466171, 466480, 201055
ROOMS[CURIO_MANOR], ROOMS[HLAALU_PLAZA] = 'Vivec, Curio Manor', 'Vivec, Hlaalu Plaza'
PLACES[OMANI_OUT] = ('door', 'in_hlaalu_loaddoor_01', OMANI_MANOR, None, None, '1024 608 3936', None)
PLACES[CANTON_NORTH] = ('door', 'Ex_V_cantondoor_01', 'vivec_city', '2,-11', 'Ascadian Isles Region', '-2640 2401 558',
                        '22208 -82557 2234')
PLACES[CURIO_DOOR] = ('door', 'ex_velothi_loaddoor_01', HLAALU_PLAZA, None, None, '164 136 32', None)
PLACES[CURIO_REF] = ('person', 'crassius curio', CURIO_MANOR, None, None, '123 -54 -123', None)
BEHIND[OMANI_OUT] = ('vf1493', 'map vf1493, Exterior, cell 7,-12 (Ascadian Isles Region), local -688 408 186, global 58689 '
                               '-92575 742, facing NW')
BEHIND[CANTON_NORTH] = (HLAALU_PLAZA, 'map %s, Interior, cell "Vivec, Hlaalu Plaza", local -8 474 31, facing S'
                        % HLAALU_PLAZA)
BEHIND[CURIO_DOOR] = (CURIO_MANOR, 'map %s, Interior, cell "Vivec, Curio Manor", local 2 49 -43, facing S' % CURIO_MANOR)
# the roads' points: rung 69's planned ways and the strider's way to P3 (tools/walk_route.py on the dev9 build's
# standing hull) walked in reverse: down from the manor to the inlet's east edge, the swim back over it (1521 units),
# up the west shore to P5; north to P4, west to P3, south to the strider port
BACK_DOWN = tuple(reversed(OMANI_SWIM + OMANI_UP[:-1]))
BACK_SWIM = OMANI_SHORE[-1:]
BACK_SHORE = tuple(reversed(OMANI_SHORE[:-1])) + OMANI_DRY[-1:]
BACK_DRY = tuple(reversed(OMANI_DRY[:-1])) + ((47632, -62512, 757),)
BACK_WEST = ((47600, -62448, 766), (47344, -62448, 735), (43280, -62192, 841), (39216, -62224, 749),
             (37680, -62032, 687), (34704, -61456, 834), (32784, -60944, 538), (32496, -60688, 285),
             (30768, -60432, 50))
BACK_PORT = ((29776, -60432, 106), (29520, -60656, 279), (29424, -61040, 314), (28912, -61744, 292),
             (28816, -61840, 308), (28784, -61968, 273), (29520, -63824, 297), (30480, -67280, 636),
             (30608, -69456, 498), (31920, -71792, 635), (32048, -71984, 551), (32144, -72080, 504))
CURIO_FRAMES = {(7, -12): 'vf1493', (5, -8): 'vf1382', (4, -8): 'vf1320', (3, -8): 'vf1240'}
# his Hlaalu Hortator (the two Choice rows listed, no journal), the story's row (his 1000 asked, no journal), the 1000
# drakes' row (65: his vote; his RemoveItem; 50: the Hortator named; the belt given), goodbye (the model's INFO numbers;
# the master's text of each index)
CURIO_65 = 'Upon receiving 1000 gold to cover expenses, Curio gave me his vote for Hortator of House Hlaalu.'
HLAALU_50 = ('Crassius Curio gave me the Belt of the Hortator, a token that shows I have been named Hortator of House '
             'Hlaalu by Hlaalu\'s councilors. When I have been declared Hortator of all three Houses, Redoran, Hlaalu, '
             'and Telvanni, I will have fulfilled the Fourth Trial of the Seven Visions of Seven Trials of the '
             'Incarnate.')
# the two global scripts' journals (SCPT All_Hortator, All_Nerevarine: no message box, no other line), set once the
# three Hortators and the four Nerevarines are named
ALL_HORTATOR_50 = ('I have been named Hortator of all three Great Houses, Redoran, Hlaalu, and Telvanni. Of the Seven '
                   'Visions of Seven Trials of the Incarnate, I have now fulfilled the Fourth Trial.')
ALL_NEREVARINE_50 = ('I have been named Nerevarine by all four tribes of the Vvardenfell Ashlanders -- Urshilaku, '
                     'Ahemmusa, Zainab, and Erabenimsun. Of the Seven Visions of Seven Trials of the Incarnate, I have '
                     'now fulfilled the Fifth Trial.')
# his story's row, his 1000's row with the belt, and after it the global script All_Hortator's journal: the third
# Hortator named (rung 70's keep reads it over the save rung 71 starts from, the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76)
CURIO_TALKS = (
    ('Hlaalu Hortator', 7001, []),
    ('Hlaalu Hortator', 7002, []),
    ('Hlaalu Hortator', 7003, a2_4('B6_CurioHort', 65, CURIO_65) +
     ['Event: Item removed (id: gold_001, count 1000, now 0)'] + a2_4('B6_HlaaluHort', 50, HLAALU_50) +
     ['Event: Item added (id: hortatorbelt, count 1, now 1)'] + a2_4('B8_All_Hortator', 50, ALL_HORTATOR_50)),
    (None, -1, []),
)
TITLES.setdefault('B6_CurioHort', 'Hlaalu Hortator')
TITLES.setdefault('B6_HlaaluHort', 'Hlaalu Hortator')
# FACT Hlaalu's reactions toward the player's factions (Morrowind.esm FACT ANAM/INTV): toward itself 3, the Fighters and
# Mages Guilds and the Temple 1, Houses Redoran and Telvanni -1, the Ashlanders -2, the Blades none
HLAALU_REACTIONS = {'hlaalu': 3, 'fighters guild': 1, 'mages guild': 1, 'temple': 1, 'redoran': -1, 'telvanni': -1,
                    'ashlanders': -2}


def curio_start():
    """Crassius Curio's disposition toward the preset character as rung 70 starts (tools/dialogue_lut.py
    derived_disposition: his record's 50, no race bonus, the Personality term, and House Hlaalu's reaction toward the
    player's factions then, the lowest: the Ashlanders'). Under 70, so his story's row is the 1000 drakes' one (INFO
    225594024133316094), never the kiss's (INFO 22928265603157032515, disposition 70)."""
    import dialogue_lut as D
    factions = FACTIONS + ('hlaalu',)
    reactions = dict(REACTIONS)
    reactions.update({('hlaalu', f): r for f, r in HLAALU_REACTIONS.items()})
    table = dict(TRADE, factions=list(factions),
                 reactions=[(factions.index(a), factions.index(b), r) for (a, b), r in sorted(reactions.items())])
    return D.derived_disposition(table, 50, False, HORS['personality'], 0, 'hlaalu',
                                 {f: (r, False) for f, r in ranks_at(CURIO).items()})


class CurioVoteRun(OmaniVoteRun):
    """OmaniVoteRun from Omani Manor: the lower door out, the inlet's swim back and the dry legs (CURIO_FRAMES, Vivec's
    core), the run over the walkways to the Hlaalu canton's north door, the Plaza, Curio Manor's door and Crassius
    Curio's answers (CURIO_TALKS)."""

    FRAMES = CURIO_FRAMES

    def __init__(self, **kw):
        kw.setdefault('talks', CURIO_TALKS)
        super().__init__(**kw)


class CurioVoteTests(unittest.TestCase):
    """Rung 70 as a waypoint entry (quests/main/from_omani_vote_to_hlaalu_hortator): from the named save omani_vote in
    Omani Manor, the lower door out, the load and the combat answer before the swim back over the inlet, the dry legs to
    the strider port, the walkways to the Hlaalu canton, the Plaza and Curio Manor; Crassius Curio's Hlaalu Hortator, the
    story's row and his 1000 drakes (B6_CurioHort 65, B6_HlaaluHort 50, the Belt of the Hortator), kept over
    hlaalu_hortator."""

    # rung 69's save as the model holds it: Nevena Ules's and Velanda Omani's votes, the ledger's purse
    # B8_All_Nerevarine 50 stated: the global script All_Nerevarine's, once rung 59 names the fourth Nerevarine (the
    # model plays no global script; the saves carry it, and this rung's keep reads it for rung 71, the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76)
    SAVED = {'map': OMANI_MANOR,
             'journal': dict(OmaniVoteTests.SAVED['journal'], B6_UlesHort=50, B6_OmaniHort=50, B8_All_Nerevarine=50),
             'items': dict(OmaniVoteTests.SAVED['items'], gold_001=saved_gold(CURIO))}

    def run_curio(self, **kw):
        ladder_chain(CURIO)   # the chain to rung 70, refused by name while an entry on it is missing
        return CurioVoteRun(quest=CURIO, total=CURIO_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    def pass_line(self, fought='none attacked'):
        load = dren_load(self.SAVED['items'])
        return held_by([], 'the road 10 legs, 10 without a teleport; load carried: inletswim (%.2f of 300, Strength 60 x '
                           '5); swims played: inletswim (the weapon readied, the healing on at 50 %%; in reach '
                           'ex_ascadianisles_lev+2 391190; fought: %s)' % (load, fought))

    def test_the_waypoint_starts_from_rung_69s_save(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(CURIO)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'omani_vote', 'from': OMANI, 'file': True})
        self.assertEqual(e['header']['saves'], ['hlaalu_hortator'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        self.assertEqual(ladder_chain(CURIO)[-3:], [DREN, OMANI, CURIO])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (CURIO + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[CURIO]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), CURIO_STEPS)
        texts = [t for _, t in steps]
        # his topic, the story's row (the page's row 2, the script's Choice 8), the 1000 drakes' row (row 1, Choice 1)
        # and goodbye; nothing else asked: no persuasion, no gift but the row's own, no item given or journal set
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['topic:hlaalu_hortator', 'choice:2', 'choice:1', 'goodbye'])
        self.assertEqual(shortcuts(texts), [])
        # the purse's checks: at the start, the 1000 his row takes (the ledger's floor), and at the keep the floor rung
        # 71's start asks (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76, keep_gold)
        self.assertEqual([t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)],
                         ['waitfor item gold_001 >= %d timeout 10' % gold_floor(CURIO, 'start'),
                          'assert item gold_001 >= %d' % keep_gold(CURIO)])
        self.assertEqual(gold_floor(CURIO, 'start'), 1000)
        # on foot, by the run key and swimming: the doors, the points, the load and the Strength read and the combat
        # answer before the swim, the run over the walkways; the purse read at the start, before and after his window
        # and before the save
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg goto point ',
                                                 'player->getitemcount', 'dbg inventory kinds', 'player->getstrength',
                                                 'dbg ready ', 'dbg autoheal '))]
        purse = 'player->getitemcount gold_001'
        ready = ['dbg ready weapon', 'dbg autoheal 50 any']

        def door(ref, to):
            return ['dbg goto ref %d walk path' % ref, 'dbg interact ref %d walk path' % ref, 'waitfor map %s timeout 300'
                    % to]

        def points(*blocks):
            return ['dbg goto point %d %d %d run path' % p for b in blocks for p in b]
        want = ([purse] + ready + ['dbg inventory kinds', 'player->getstrength'] + ready + door(OMANI_OUT, 'vf1493') +
                points(BACK_DOWN, BACK_SWIM, BACK_SHORE, BACK_DRY, BACK_WEST, BACK_PORT) +
                ['dbg goto ref %d run path' % CANTON_NORTH] + door(CANTON_NORTH, HLAALU_PLAZA) +
                door(CURIO_DOOR, CURIO_MANOR) + ['dbg ready none', purse, 'dbg interact ref %d walk path' % CURIO_REF,
                                                 purse, purse, 'dbg autoheal off'])
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x],
                         [x for i, x in enumerate(want) if not i or want[i - 1] != x])
        # the way back to P5 and P4 is rung 69's way from them in reverse (from P4 to by Omani Manor's door), its
        # doorstep left out; then P4 itself, where rung 69's way began
        self.assertEqual((BACK_DOWN + BACK_SWIM + BACK_SHORE + BACK_DRY[:-1])[::-1],
                         OMANI_DRY + OMANI_SHORE + OMANI_SWIM + OMANI_UP[:-1])
        self.assertLess(max(abs(a - b) for a, b in zip(BACK_DRY[-1][:2], ULES_UP[-1][:2])), 65)
        spec = tql.ql_stage(CURIO, 'inletswim')
        self.assertEqual((spec['legs'], spec['load'], spec['water']), (4, ql.DREN_LOAD, {391190: 'ex_ascadianisles_lev+2'}))
        self.assertEqual([s['walk_from'] for s in ql.QUESTS[CURIO]['stages'] if s['kind'] == 'road'], [1] * 2)
        self.assertEqual([s.get('paid') for s in ql.QUESTS[CURIO]['stages'] if s['kind'] == 'talk'], [1000])
        # the place rows: the rooms' by the room table, Vivec's door by its map's origin
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (OMANI_OUT, CURIO_DOOR, CURIO_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual((rows[CANTON_NORTH]['map'], rows[CANTON_NORTH]['cell']), ('vivec_city', '2,-11'))
        self.assertEqual([frame_at(*p[:2], now, CURIO_FRAMES) for p, now in (
            (BACK_DOWN[0], 'vf1493'), (BACK_DOWN[1], 'vf1493'), (BACK_DRY[-2], 'vivec_city'), (BACK_DRY[-1], 'vivec_city'),
            (BACK_WEST[3], 'vf1382'), (BACK_WEST[-1], 'vf1320'), (BACK_PORT[6], 'vf1240'), (BACK_PORT[7], 'vf1240'))],
            ['vf1493', 'vivec_city', 'vivec_city', 'vf1382', 'vf1320', 'vf1240', 'vf1240', 'vivec_city'])
        for log in ('start', 'inletswim', 'inletswim-leg3', 'drylegs-leg1', 'drylegs-leg4', 'curio', 'curiokept'):
            self.assertIn('dbg logtofile r70-%s' % log, texts)

    def test_his_disposition_gives_the_1000_row(self):
        # his derived 34 toward the preset character: Personality 30 takes 10, House Hlaalu's reaction toward the
        # Ashlanders -2 takes 6 more (the Blades none); under the kiss's 70
        self.assertEqual(curio_start(), 34)
        self.assertEqual(ranks_at(CURIO), ranks_at(OMANI))

    def test_the_start_reads_what_rung_69_kept(self):
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_omani_vote.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_omani_vote.awdbg')]
        for line in [t for t in kept if t.startswith(('assert map ', 'assert journal ', 'assert bounty '))]:
            self.assertIn(line, start)
        end = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_curio_vote.awdbg')]
        for line in ('assert map %s' % CURIO_MANOR, 'assert journal B6_CurioHort = 65',
                     'assert journal B6_HlaaluHort = 50', 'waitfor item hortatorbelt >= 1 timeout 10',
                     'call mechanics/saves/console_named_save hlaalu_hortator'):
            self.assertIn(line, end)

    def test_the_rung_passes_with_the_belt_and_the_1000_exact(self):
        lines = self.run_curio()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        ups = [x.split('(id: ')[1].split(')')[0] for x in lines if x.startswith('Event: Journal updated (id: B6_')]
        self.assertEqual(ups, ['B6_CurioHort, index 65', 'B6_HlaaluHort, index 50'])
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        start = saved_gold(CURIO)
        self.assertEqual(gold, [start, start, start - 1000, start - 1000])
        self.assertEqual([(st, c) for st, c, _, _ in dict(ledger(CURIO))[CURIO]], [('curio', -1000)])
        self.assertIn(CURIO, GOLD_FLOORS)

    def test_a_purse_under_his_1000_stops_at_the_start(self):
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=999))
        v, line = judge(self.run_curio(saved=saved))
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage start', line)
        self.assertIn('gold_001', line)
        self.assertFalse([x for x in v.lines() if 'goto: done: reached' in x])

    def test_a_fish_that_attacks_in_the_swim_back_is_fought_and_logged(self):
        fish = {BACK_SWIM[0][:2]: ('Slaughterfish', 391220)}
        v, line = judge(self.run_curio(fish=fish))
        self.assertEqual(line, self.pass_line('Slaughterfish (reference 391220, leg 3)'), '\n'.join(v.lines()))

    def test_the_1000_not_taken_fails_the_vote(self):
        # his 1000's row answered without its RemoveItem: the stage fails for its effect and its paid
        talks = CURIO_TALKS[:2] + (('Hlaalu Hortator', 7003, a2_4('B6_CurioHort', 65, CURIO_65) +
                                    a2_4('B6_HlaaluHort', 50, HLAALU_50) +
                                    ['Event: Item added (id: hortatorbelt, count 1, now 1)']),) + CURIO_TALKS[3:]
        v, line = judge(self.run_curio(talks=talks))
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage curio', line)

    def test_the_belt_not_given_fails_the_vote(self):
        belt = 'Event: Item added (id: hortatorbelt, count 1, now 1)'
        self.assertIn(belt, CURIO_TALKS[2][2])
        talks = CURIO_TALKS[:2] + ((CURIO_TALKS[2][0], CURIO_TALKS[2][1],
                                    [x for x in CURIO_TALKS[2][2] if x != belt]),) + CURIO_TALKS[3:]
        v, line = judge(self.run_curio(talks=talks))
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage curio', line)
        # a belt already carried passes the segment's item wait, so the stage's own effect row (the AddItem's Event
        # line) is what fails a row that gives none
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], hortatorbelt=1))
        v, line = judge(self.run_curio(talks=talks, saved=saved))
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 6 '), '\n'.join(v.lines()))
        self.assertIn('(stage curio)', line)
        self.assertIn('hortatorbelt', line)

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_curio()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/hlaalu_hortator.aws',
            'dbg loadgame: loading file saves/files/hlaalu_hortator.aws', 'Game restored: Hors.'])


if __name__ == '__main__':
    unittest.main()
