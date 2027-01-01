"""The last rungs of the main quest's ladder (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rungs 73 onward): from Lord Vivec's plan
to the kit of the last rungs, Ghostgate and the citadels. Their places, the run models that play them (GhostgateKitRun,
GhostgateRoadRun) and their tests. They use the models, tables and helpers of tests/test_quest_ladder.py and, for rung 72's model they
extend, of tests/test_quest_ladder_vivec.py (imported by name; its test cases are reached as tqv.NAME, never imported,
so that discovery runs each once), and add their rows to its tables (PLACES, ROOMS, BEHIND). Rung 73 starts on the save
rung 72 keeps (vivec_plan, in the Palace of Vivec beside Lord Vivec), reads the character's real sheet first (the
coordinator's decision of 2026-12-20: measured, not modelled), buys the kit where the original sells it, every price
from the purse, and rides the guild guide to Balmora."""
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / p) for p in ('tests', 'tools', 'src')]
import test_quest_ladder as tql  # noqa: E402
import test_quest_ladder_telvanni as tqt  # noqa: E402
import test_quest_ladder_vivec as tqv  # noqa: E402
import test_quest_ladder_zainab as tqz  # noqa: E402
from test_quest_ladder import (BEHIND, BLESSED, CANTON_TOP, FLACASSIA_REF, GHOSTFENCE, GHOSTFENCE_UNMARKED, GHOSTGATE,
                               GHOSTGATE_KIT,
                               AZURA_END, DAGOTH_UR, FACILITY, GOLD_FLOORS, HEART_STRUCK, KEENING, KEENING_SOLD,
                               KEENING_SOLD_ON_FOOT,
                               MERCHANT_GOLD, a2_4,
                               PLACES, PLAZA_DOOR, ROOMS, ROOT, SCROLLS, SOLD, SPEAKER_FACTION, SUNDER, TRADERS, USES,
                               VIVEC_PLAN, WARES,
                               chain_lines,
                               gold_floor, judge, keep_gold, ladder_chain, ledger, paid, ql, ride, saved_gold,
                               script_lines, stage_trades)  # noqa: E402
import test_quest_ladder_hlaalu as tqh  # noqa: E402
from test_quest_ladder_hlaalu import shortcuts  # noqa: E402
from quest_ladder_data import died  # noqa: E402


GHOSTGATE_STEPS = 683   # tools/macro_library.py expands rung 73 to that many steps (each until's body once)
# faneroad's leg 2 down the palace's centre stair and over its bridge (global X Y Z, the ground): the original's path
# grid has two points by the palace door that join no other and none on the stair or the bridge, and on the dev11
# world's standing hull the straight line from the door toward the Fane meets the bridge's side (reference 82700)
PALACE_ROAD = ((32864, -104800, 721), (32864, -102978, 589))
# rung 73's places (Morrowind.esm; the room maps the build's room table gives, tools/quest_ladder.py room_map; Vivec's
# exterior local its global over 4 less its map's origin 8192 -23040, height global / 4; the rooms' places the master's
# position over 4): the palace's door out (to 32862.4 -106875.9 2042.8, cell 4,-14), the High Fane's door from the
# Temple canton (cell 4,-13; to -1149.5 -234.2 -552.8 inside), Dileno Lloran in the Fane; the Telvanni canton's west door
# into its Waistworks (cell 5,-11; to 513.9 773.8 -30.4 inside), the Waistworks' door to the Telvanni Enchanter (to 0 0
# -37.8 there), Audenian Valius and his shop's door out (to -1291.2 -521.2 -15.4 in the Waistworks), the Waistworks' west
# door out (to 41906.0 -84349.9 1883.4, cell 5,-11); the Foreign Quarter's canton top and the Plaza's door to the Mages
# Guild (rung 33's, tests/quest_ladder_data.py TOLD_DOORS); Janand Maulinie and Flacassia Fauseius in the guild hall
PALACE, HIGH_FANE = tqv.PALACE, tqv.HIGH_FANE
WAISTWORKS, ENCHANTER, GUILD = ql.MAPS['telvanni waistworks'], ql.MAPS['telvanni enchanter'], ql.MAPS['vivec mages']
PALACE_OUT, FANE_IN, DILENO_REF, FANE_OUT = 197202, 117166, 215787, tqv.FANE_OUT
TELVANNI_IN, ENCHANTER_DOOR, AUDENIAN_REF, ENCHANTER_OUT, WAIST_WEST = 171585, 203746, 204308, 204333, 203672
JANAND_REF, HUNGER_REF, GEM_CHEST = 214973, 440489, 204345
# the guild halls' people of rung 73 since v0.0.75: Craetia Jullalian in Vivec's; Folms Mirel, Ernand Thierry and Emelia
# Duronia in Caldera's (their rows are rung 62's, tests/test_quest_ladder_telvanni.py); Sharn gra-Muzgob in Balmora's
CRAEITA_REF, SHARN_REF = 214970, 67617
FOLMS_REF, ERNAND_REF, EMELIA_REF, CALDERA = tqt.FOLMS_REF, tqt.ERNAND_REF, tqt.EMELIA_REF, tqt.CALDERA_MAGES
ROOMS[WAISTWORKS] = 'Vivec, Telvanni Waistworks'
ROOMS[ENCHANTER] = 'Vivec, Telvanni Enchanter'
PLACES[PALACE_OUT] = ('door', 'in_velothismall_ndoor_01', PALACE, None, None, '-15 -170 -96', None)
PLACES[FANE_IN] = ('door', 'ex_velothi_loaddoor_01', 'vivec_city', '4,-13', 'Ascadian Isles Region', '174 -1916 287',
                   '33462 -99824 1149')
PLACES[DILENO_REF] = ('person', 'dileno lloran', HIGH_FANE, None, None, '55 71 -116', None)
PLACES[TELVANNI_IN] = ('door', 'ex_velothi_loaddoor_01', 'vivec_city', '5,-11', 'Ascadian Isles Region',
                       '2320 1953 472', '42049 -84348 1887')
PLACES[ENCHANTER_DOOR] = ('door', 'in_velothismall_ndoor_01', WAISTWORKS, None, None, '-304 -96 -32', None)
PLACES[AUDENIAN_REF] = ('person', 'audenian valius', ENCHANTER, None, None, '22 -68 -23', None)
PLACES[ENCHANTER_OUT] = ('door', 'in_velothismall_ndoor_01', ENCHANTER, None, None, '-16 32 -32', None)
PLACES[WAIST_WEST] = ('door', 'in_velothismall_ndoor_01', WAISTWORKS, None, None, '112 224 -32', None)
PLACES[JANAND_REF] = ('person', 'janand maulinie', GUILD, None, None, '72 -16 -64', None)
PLACES[CRAEITA_REF] = ('person', 'craeita jullalian', GUILD, None, None, '240 176 -120', None)
BEHIND[PALACE_OUT] = ('vivec_city', 'map vivec_city, Exterior, cell 4,-14 (Ascadian Isles Region), local 24 -3679 511, '
                                    'global 32862 -106876 2043, facing N')
BEHIND[FANE_IN] = (HIGH_FANE, 'map %s, Interior, cell "Vivec, High Fane", local -287 -59 -138, facing N' % HIGH_FANE)
BEHIND[TELVANNI_IN] = (WAISTWORKS, 'map %s, Interior, cell "Vivec, Telvanni Waistworks", local 128 193 -8, facing E'
                       % WAISTWORKS)
BEHIND[ENCHANTER_DOOR] = (ENCHANTER, 'map %s, Interior, cell "Vivec, Telvanni Enchanter", local 0 0 -9, facing E'
                          % ENCHANTER)
BEHIND[ENCHANTER_OUT] = (WAISTWORKS, 'map %s, Interior, cell "Vivec, Telvanni Waistworks", local -323 -130 -4, facing W'
                         % WAISTWORKS)
BEHIND[WAIST_WEST] = ('vivec_city', 'map vivec_city, Exterior, cell 5,-11 (Ascadian Isles Region), local 2285 1952 471, '
                                    'global 41906 -84350 1883, facing W')
# the character's sheet as dbg levelup prints it (engine/aga/src/aw_levelup.c status: the level line, the attribute and
# specialization raises, then every skill "%-13s %3ld %3ld%% of %ld.%ld major|minor|misc" in the engine's order): the
# model's preset Barbarian at level 12 (its figures the model's; the run's are read in play)
SKILLS = (('Block', 40, 'major'), ('Armorer', 30, 'minor'), ('Medium Armor', 45, 'major'), ('Heavy Armor', 20, 'misc'),
          ('Blunt Weapon', 40, 'major'), ('Long Blade', 25, 'misc'), ('Axe', 60, 'major'), ('Spear', 10, 'misc'),
          ('Athletics', 50, 'major'), ('Enchant', 5, 'misc'), ('Destruction', 5, 'misc'), ('Alteration', 5, 'misc'),
          ('Illusion', 5, 'misc'), ('Conjuration', 5, 'misc'), ('Mysticism', 5, 'misc'), ('Restoration', 5, 'misc'),
          ('Alchemy', 5, 'misc'), ('Unarmored', 25, 'minor'), ('Security', 10, 'misc'), ('Sneak', 10, 'misc'),
          ('Acrobatics', 40, 'minor'), ('Light Armor', 25, 'minor'), ('Short Blade', 10, 'misc'),
          ('Marksman', 25, 'minor'), ('Mercantile', 5, 'misc'), ('Speechcraft', 15, 'misc'), ('Hand-to-hand', 10, 'misc'))


def sheet(level=12, progress=4, skills=SKILLS):
    """The lines of dbg levelup for LEVEL, PROGRESS of 10 and SKILLS ((name, value, place), ...)."""
    return (['Level %d, level progress %d/10%s' % (level, progress, ' (level-up due: rest)' if progress >= 10 else ''),
             'Attribute raises (multiplier): Str 0 (x1) Int 0 (x1) Wil 0 (x1) Agi 0 (x1) Spd 0 (x1) End 0 (x1) Per 0 '
             '(x1) Lck 0 (x1)',
             'Specialization raises: combat 0, magic 0, stealth 0'] +
            ['%-13s %3d %3d%% of %d.%d %s' % (name, value, 20, 1 if place == 'misc' else 3, 0, place)
             for name, value, place in skills])


def worded(line):
    """LINE with the result's name for its steps 0 to 9 made neutral ("steps 0 to 9 held", "QUEST RESULT FAIL step N "):
    tools/quest_ladder.py calls them rungs on this branch and evidence steps on the rung-page line (v0.0.75-rungmap),
    and these tests hold either."""
    line = re.sub(r'^QUEST RESULT FAIL (?:rung|evidence step) (\d+) ', r'QUEST RESULT FAIL step \1 ', line)
    return re.sub(r'\b(?:rungs|evidence steps) 0 to 9 held\b', 'steps 0 to 9 held', line)


SHEET_WORDS = ('Level 12, level progress 4/10; major Axe 60, Medium Armor 45, Blunt Weapon 40, Athletics 50, Block 40; '
               'minor Acrobatics 40, Light Armor 25, Armorer 30, Marksman 25, Unarmored 25')


class GhostgateKitRun(tqv.VivecPlanRun):
    """VivecPlanRun from the Palace of Vivec: dbg levelup answers the character's sheet (SHEET: its lines); the palace's
    door out, the run to the High Fane's door, Dileno Lloran's Barter page, the Fane's door out and the run to the
    Telvanni canton's west door, the Waistworks and the Telvanni Enchanter, Audenian Valius's Barter page (his scroll
    and the Petty Soul Gem of his own chest, tests/quest_ladder_data.py WARES), the way out to the Foreign Quarter's
    canton top, the Plaza and the Mages Guild, Janand Maulinie's and Craetia Jullalian's Barter pages, Flacassia
    Fauseius's ride to the Guild of Mages of Caldera, Folms Mirel's and Ernand Thierry's pages there, Emelia Duronia's
    ride to Balmora's (RIDES) and Sharn gra-Muzgob's page. HUNGER: Audenian Valius's Hunger comes through the shop's
    inner door at the player as he enters, and dbg fightallhostiles fights it (the buy stage's if hostile)."""

    def __init__(self, sheet_lines=None, hunger=False, **kw):
        kw.setdefault('talks', ((None, -1, []),))
        super().__init__(**kw)
        self.sheet_lines, self.hunger = sheet() if sheet_lines is None else sheet_lines, hunger

    def command(self, text, n):
        g = self.game
        if text == 'dbg levelup':
            return list(self.sheet_lines)
        if text.startswith('dbg fightallhostiles') and g['map'] == ENCHANTER and g.get('hostile'):
            g['hostile'] = False
            return ['dbg fightallhostiles: enemy 1: Hunger (reference %d, creature), 220 units away' % HUNGER_REF,
                    'dbg fightallhostiles: OK: all enemies down after 18.0 s: 1 enemy, 1 killed, 0 failed: 12 swings, '
                    '8 hits, 4 misses, 80 health dealt, 14 taken, 2 blocked, 0 heals; once']
        out = super().command(text, n)
        if text == 'dbg interact ref %d auto path' % ENCHANTER_DOOR and g['map'] == ENCHANTER:
            g['hostile'] = self.hunger
        return out


class GhostgateKitTests(unittest.TestCase):
    """Rung 73 as a waypoint entry (quests/main/from_vivec_plan_to_ghostgate_kit): from the named save vivec_plan in the
    Palace of Vivec, the character's sheet read first; out of the palace and the run to the High Fane, two Standard
    Rising Force Potions on Dileno Lloran's page; out of the Fane and the run to the Telvanni canton, through its
    Waistworks to the Telvanni Enchanter, a Scroll of Ondusi's Unhinging and the Petty Soul Gem of his own chest on
    Audenian Valius's page; out again and the run to the Foreign Quarter's canton top, the Plaza and the Mages Guild, a
    second scroll on Janand Maulinie's page; Flacassia Fauseius's ride to Caldera, the Scrolls of Mark and Leaguestep on
    Folms Mirel's page; Emelia Duronia's ride to Balmora, kept over ghostgate_kit. The Belt of the Hortator and the
    Thong of Zainab are sold on the way, and healing for the last fights is bought on four of the pages."""

    # rung 72's save as the model holds it: Wraithguard, Vivec's plan and B8_MeetVivec 55, the purse it leaves
    SAVED = {'map': PALACE,
             'journal': dict(tqv.VivecPlanTests.SAVED['journal'], B8_MeetVivec=55),
             'items': dict(tqv.VivecPlanTests.SAVED['items'], wraithguard=1, bk_vivecs_plan=1,
                           hortatorbelt=1, thong=1, gold_001=saved_gold(GHOSTGATE_KIT))}

    def run_kit(self, **kw):
        ladder_chain(GHOSTGATE_KIT)   # the chain to rung 73, refused by name while an entry on it is missing
        return GhostgateKitRun(quest=GHOSTGATE_KIT, total=GHOSTGATE_STEPS, saved=kw.pop('saved', self.SAVED),
                               **kw).log()

    assertFailsOutside = tqz.ErabenimsunNerevarineTests.assertFailsOutside

    @staticmethod
    def pass_line(fights=''):
        return ('QUEST RESULT PASS: steps 0 to 9 held; the road 13 legs, 13 without a teleport; character sheet read: '
                'start (%s)%s; services used: guidecaldera (Travel to Caldera, Guild of Mages, 13 gold), guidebalmora '
                '(Travel to Balmora, Guild of Mages, 13 gold); purchases played: '
                'dilenobuy (2 p_levitation_s from Dileno Lloran for 78 gold), dilenobuy (5 p_restore_health_s from '
                'Dileno Lloran for 192 gold), dilenobuy (1 p_restore_health_q from Dileno Lloran for 87 gold), '
                'audenianbuy (1 sc_ondusisunhinging from '
                'Audenian Valius for 85 gold), audenianbuy (1 misc_soulgem_petty from Audenian Valius for 11 gold), '
                'janandbuy (1 sc_ondusisunhinging from Janand Maulinie for 82 gold), craeitabuy (2 p_restore_health_q '
                'from Craetia Jullalian for 181 gold), folmsbuy (1 sc_mark from Folms Mirel for 95 gold), folmsbuy (1 '
                'sc_leaguestep from Folms Mirel for 95 gold), ernandbuy (2 p_restore_health_q from Ernand Thierry for '
                '181 gold), sharnbuy (4 p_restore_health_s from Sharn Gra-Muzgob for 155 gold), sharnbuy (2 '
                'p_restore_health_q from Sharn Gra-Muzgob for 176 gold); sales played: beltsale (1 hortatorbelt to '
                'Audenian Valius for 474 gold), thongsale (1 thong to Folms Mirel for 891 gold)'
                % (SHEET_WORDS, fights))

    def test_the_waypoint_starts_from_rung_72s_save(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(GHOSTGATE_KIT)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'vivec_plan', 'from': VIVEC_PLAN, 'file': True})
        self.assertEqual(e['header']['saves'], ['ghostgate_kit'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        self.assertEqual(ladder_chain(GHOSTGATE_KIT)[-2:], [VIVEC_PLAN, GHOSTGATE_KIT])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (GHOSTGATE_KIT + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[GHOSTGATE_KIT]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), GHOSTGATE_STEPS)
        texts = [t for _, t in steps]
        # the merchants' goodbyes and the guide's Travel row: no topic, no persuasion, no gift, no item given or
        # journal set
        asked = tql.answers_asked(texts)
        self.assertEqual(asked, ['goodbye'] * 5 + ['service:travel'] + ['goodbye'] * 3 + ['service:travel', 'goodbye'])
        # the player's own window words (the Barter pages, the travel menu) and nothing else that stands in for him
        self.assertEqual([t for t in shortcuts(texts) if not t.startswith(('dbg barter ', 'dbg travel status',
                                                                           'dbg travel ride '))], [])
        # no Levitate cast or drunk here (the potions are bought, their ids named in the buys and the reads only)
        self.assertFalse([t for t in tql.without_walk_goodbyes(texts) if 'levitat' in t.lower().replace('p_levitation_s', '')
                          or t.startswith(('dbg fly', 'dbg travel walk', 'dbg tp', 'coc ', 'coe ', 'dbg inventory use',
                                           'dbg consume')) or t.endswith((' fly', ' auto path', ' tp path'))])
        # the purse's checks: at the start and after each of the two sales, what the rung buys up to its next income
        self.assertEqual([t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)],
                         ['waitfor item gold_001 >= %d timeout 10' % gold_floor(GHOSTGATE_KIT, sid)
                          for sid in ('start', 'beltsale', 'thongsale')])
        self.assertIn(GHOSTGATE_KIT, GOLD_FLOORS)
        # each trade waited for by its own done line, the weapon put away before each window but the second of the same
        # merchant in Caldera
        trades = [(t, texts[i + 1]) for i, t in enumerate(texts)
                  if t.startswith(('dbg barter buy ', 'dbg barter sell '))]
        self.assertEqual(trades, [('dbg barter %s %s %d' % (verb, w, n),
                                   'waitfor line "barter: %s: done: %d %s " timeout 30' % (verb, n, w))
                                  for verb, w, n in (
                                      ('buy', 'p_levitation_s', 1), ('buy', 'p_levitation_s', 1),
                                      ('buy', 'p_restore_health_s', 5), ('buy', 'p_restore_health_q', 1),
                                      ('sell', 'hortatorbelt', 1), ('buy', 'sc_ondusisunhinging', 1),
                                      ('buy', 'misc_soulgem_petty', 1), ('buy', 'sc_ondusisunhinging', 1),
                                      ('buy', 'p_restore_health_q', 2), ('sell', 'thong', 1), ('buy', 'sc_mark', 1),
                                      ('buy', 'sc_leaguestep', 1), ('buy', 'p_restore_health_q', 2),
                                      ('buy', 'p_restore_health_s', 4), ('buy', 'p_restore_health_q', 2))])
        for ref in (DILENO_REF, AUDENIAN_REF, JANAND_REF, CRAEITA_REF, FOLMS_REF, ERNAND_REF, SHARN_REF):
            i = texts.index('dbg interact ref %d walk path' % ref)
            self.assertEqual(texts[i - 3:i], ['dbg ready none', 'waitfor line "dbg ready: none: OK" timeout 30',
                                              'player->getitemcount gold_001'])
        # Audenian Valius's Hunger fought if it comes, before his window
        i = texts.index('dbg interact ref %d walk path' % AUDENIAN_REF)
        j = texts.index('if hostile', texts.index('echo ladder beltsale: the Belt of the Hortator sold on Audenian '
                                                  'Valius\'s Barter page, reference 204308'))
        self.assertLess(j, i)
        self.assertEqual(texts[j + 1:j + 4], ['dbg fightallhostiles once', 'waitfor line "killed, " timeout 300', 'end'])
        # the doors and the runs: walked over the path grid, run over the cantons, never a teleport
        way = [t for t in texts if t.startswith(('dbg goto ref ', 'dbg interact ref ', 'waitfor map '))]
        want = [
            'dbg goto ref %d walk path' % PALACE_OUT, 'dbg interact ref %d walk path' % PALACE_OUT,
            'waitfor map vivec_city timeout 300',
            'dbg goto ref %d run path' % FANE_IN,
            'dbg goto ref %d walk path' % FANE_IN, 'dbg interact ref %d walk path' % FANE_IN,
            'waitfor map %s timeout 300' % HIGH_FANE,
            'dbg interact ref %d walk path' % DILENO_REF,
            'dbg goto ref %d walk path' % FANE_OUT, 'dbg interact ref %d walk path' % FANE_OUT,
            'waitfor map vivec_city timeout 300',
            'dbg goto ref %d run path' % TELVANNI_IN,
            'dbg goto ref %d walk path' % TELVANNI_IN, 'dbg interact ref %d walk path' % TELVANNI_IN,
            'waitfor map %s timeout 300' % WAISTWORKS,
            'dbg goto ref %d walk path' % ENCHANTER_DOOR, 'dbg interact ref %d walk path' % ENCHANTER_DOOR,
            'waitfor map %s timeout 300' % ENCHANTER,
            'dbg interact ref %d walk path' % AUDENIAN_REF,
            'dbg goto ref %d walk path' % ENCHANTER_OUT, 'dbg interact ref %d walk path' % ENCHANTER_OUT,
            'waitfor map %s timeout 300' % WAISTWORKS,
            'dbg goto ref %d walk path' % WAIST_WEST, 'dbg interact ref %d walk path' % WAIST_WEST,
            'waitfor map vivec_city timeout 300',
            'dbg goto ref %d run path' % CANTON_TOP,
            'dbg goto ref %d walk path' % CANTON_TOP, 'dbg interact ref %d walk path' % CANTON_TOP,
            'waitfor map vqi008 timeout 300',
            'dbg goto ref %d walk path' % PLAZA_DOOR, 'dbg interact ref %d walk path' % PLAZA_DOOR,
            'waitfor map %s timeout 300' % GUILD,
            'dbg interact ref %d walk path' % JANAND_REF, 'dbg interact ref %d walk path' % CRAEITA_REF,
            'dbg goto ref %d walk path' % FLACASSIA_REF,
            'dbg interact ref %d walk path' % FLACASSIA_REF,
            'waitfor map %s timeout 300' % CALDERA,
            'dbg interact ref %d walk path' % FOLMS_REF, 'dbg interact ref %d walk path' % ERNAND_REF,
            'dbg interact ref %d walk path' % EMELIA_REF, 'waitfor map bmmages timeout 300',
            'dbg interact ref %d walk path' % SHARN_REF]
        # a leg's walk is asked again after a fight on the way (its if hostile branch): each step once in a row
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x],
                         [x for i, x in enumerate(want) if not i or want[i - 1] != x])
        # the place rows: the rooms' by the room table, Vivec's by its map's origin and cell
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (PALACE_OUT, DILENO_REF, FANE_OUT, ENCHANTER_DOOR, AUDENIAN_REF, ENCHANTER_OUT, WAIST_WEST, JANAND_REF,
                    CRAEITA_REF, FLACASSIA_REF, PLAZA_DOOR, FOLMS_REF, ERNAND_REF, EMELIA_REF, SHARN_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        for ref, cell in ((FANE_IN, '4,-13'), (TELVANNI_IN, '5,-11'), (CANTON_TOP, '3,-10')):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), ('vivec_city', cell), ref)
        self.assertEqual((rows[GEM_CHEST]['map'], rows[GEM_CHEST]['object']), (ENCHANTER, 'chest_small_01_soulgem'))
        for log in ('start', 'faneroad-leg1', 'faneroad-leg2', 'faneroad-leg3', 'dilenobuy', 'telvanniroad-leg1',
                    'telvanniroad-leg2', 'telvanniroad-leg3', 'telvanniroad-leg4', 'beltsale', 'audenianbuy',
                    'guildroad-leg1',
                    'guildroad-leg2', 'guildroad-leg3', 'guildroad-leg4', 'guildroad-leg5', 'janandbuy', 'craeitabuy',
                    'guideroad-leg1', 'guidecaldera', 'thongsale', 'folmsbuy', 'ernandbuy', 'guidebalmora', 'sharnbuy',
                    'gatekitkept'):
            self.assertIn('dbg logtofile r73-%s' % log, texts)

    def test_the_palace_stair_and_bridge_are_road_points_before_the_run_to_the_fane(self):
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (GHOSTGATE_KIT + '.awdbg'))]
        a = texts.index('echo ladder faneroad: leg 2 of 3, from the palace\'s door down its centre stair and over its '
                        'bridge to the Temple canton (two road points), then the run north to the High Fane\'s door, '
                        'reference 117166, cell 4,-13')
        run = texts.index('dbg goto ref %d run path' % FANE_IN, a)
        self.assertEqual([t for t in texts[a:run] if t.startswith('dbg goto ')],
                         ['dbg goto point %d %d %d run path' % p for p in PALACE_ROAD])
        self.assertEqual([t for t in texts if t.startswith('dbg goto point ')],
                         ['dbg goto point %d %d %d run path' % p for p in PALACE_ROAD])
        e = __import__('macro_library').Library(ROOT).get(GHOSTGATE_KIT)
        rows = [p for p in e['header']['place'] if p.get('object', '').startswith('faneroad leg 2 road point ')]
        self.assertEqual([(r['map'], r['cell']) for r in rows], [('vivec_city', '4,-13')] * 2)

    def test_the_sheet_is_the_first_read_after_the_load(self):
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_vivec_plan.awdbg')]
        i = start.index('waitfor loaded timeout 300')
        self.assertEqual(start[i + 1:i + 3], ['dbg levelup', 'waitfor line ", level progress " timeout 10'])
        spec = tql.ql_stage(GHOSTGATE_KIT, 'start')
        self.assertEqual(spec['sheet']['class'], 'Barbarian')
        self.assertEqual(spec['sheet']['major'], ('Axe', 'Medium Armor', 'Blunt Weapon', 'Athletics', 'Block'))
        self.assertEqual(spec['sheet']['minor'], ('Acrobatics', 'Light Armor', 'Armorer', 'Marksman', 'Unarmored'))

    def test_the_start_reads_what_rung_72_kept(self):
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_vivec_plan.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_vivec_plan.awdbg')]
        # the start's wait on the purse is the keep's read of it (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76)
        start += [re.sub(r'^waitfor (item gold_001 >= \d+) timeout \d+$', r'assert \1', t) for t in start]
        for line in [t for t in kept if t.startswith(('assert map ', 'assert journal B8_', 'assert bounty ',
                                                      'assert item '))]:
            self.assertIn(line, start)
        end = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ghostgate_kit.awdbg')]
        for line in ('assert map bmmages', 'assert journal B8_MeetVivec = 55', 'assert bounty = 0',
                     'assert item wraithguard = 1', 'assert item bk_vivecs_plan = 1', 'assert item p_levitation_s >= 2',
                     'assert item sc_ondusisunhinging >= 2', 'assert item misc_soulgem_petty >= 1',
                     'assert item sc_mark >= 1', 'assert item sc_leaguestep >= 1',
                     'assert item p_restore_health_s >= 6', 'assert item p_restore_health_q >= 5',
                     'call mechanics/saves/console_named_save ghostgate_kit'):
            self.assertIn(line, end)

    def test_the_merchants_terms_and_purses_are_their_records(self):
        self.assertEqual(TRADERS['dileno lloran'][:3], (50, 'Dark Elf', (10, 40, 67)))
        self.assertEqual(TRADERS['audenian valius'][:3], (50, 'Imperial', (16, 40, 58)))
        self.assertEqual(TRADERS['janand maulinie'][:3], (50, 'Breton', (10, 40, 45)))
        self.assertEqual(TRADERS['craeita jullalian'][:3], (50, 'Imperial', (10, 50, 58)))
        self.assertEqual((MERCHANT_GOLD['dileno lloran'], MERCHANT_GOLD['audenian valius'],
                          MERCHANT_GOLD['janand maulinie'], MERCHANT_GOLD['craeita jullalian'],
                          MERCHANT_GOLD['folms mirel']), (500, 850, 650, 400, 1050))
        self.assertEqual(SPEAKER_FACTION['craeita jullalian'], 'mages guild')
        self.assertEqual((SPEAKER_FACTION['dileno lloran'], SPEAKER_FACTION['audenian valius'],
                          SPEAKER_FACTION['janand maulinie']), ('temple', 'telvanni', 'mages guild'))
        self.assertEqual(WARES['dileno lloran']['p_levitation_s'][:3], ('Standard Rising Force Potion', 35, 2))
        self.assertEqual(WARES['audenian valius']['sc_ondusisunhinging'][:3], ('Scroll of Ondusi\'s Unhinging', 73, 2))
        self.assertEqual(WARES['audenian valius']['misc_soulgem_petty'], ('Petty Soul Gem', 10, 3))
        self.assertEqual(WARES['janand maulinie']['sc_ondusisunhinging'][:3], ('Scroll of Ondusi\'s Unhinging', 73, 1))
        for who, item in (('dileno lloran', 'p_levitation_s'), ('audenian valius', 'sc_ondusisunhinging'),
                          ('janand maulinie', 'sc_ondusisunhinging')):
            self.assertIn(tql.RESTOCKS, WARES[who][item][3:])
        for sid, who in (('dilenobuy', 'dileno lloran'), ('janandbuy', 'janand maulinie'),
                         ('craeitabuy', 'craeita jullalian')):
            spec = tql.ql_stage(GHOSTGATE_KIT, sid)
            self.assertEqual((spec['speaker'], spec['merchant_gold']), (who, MERCHANT_GOLD[who]))
        # not held to the record's purse: who has just paid for a gift of the player's, or traded in an earlier rung
        for sid, who in (('audenianbuy', 'audenian valius'), ('folmsbuy', 'folms mirel'),
                         ('ernandbuy', 'ernand thierry'), ('sharnbuy', 'sharn gra-muzgob')):
            spec = tql.ql_stage(GHOSTGATE_KIT, sid)
            self.assertEqual((spec['speaker'], spec.get('merchant_gold')), (who, None))
        # Folms Mirel's record's scrolls restock; the chests' healing potions do not in this build
        # (MERCHANT-RESTOCK-WARES-RUN-OUT-75), and what each page is asked for is there
        for item, name in (('sc_mark', 'Scroll of Mark'), ('sc_leaguestep', 'Scroll of Leaguestep')):
            self.assertEqual(WARES['folms mirel'][item], (name, 85, 5, tql.RESTOCKS))
        for who, item, value, there in (('dileno lloran', 'p_restore_health_s', 35, 5),
                                        ('dileno lloran', 'p_restore_health_q', 80, 2),
                                        ('craeita jullalian', 'p_restore_health_q', 80, 2),
                                        ('ernand thierry', 'p_restore_health_q', 80, 2),
                                        ('sharn gra-muzgob', 'p_restore_health_s', 35, 5),
                                        ('sharn gra-muzgob', 'p_restore_health_q', 80, 2)):
            self.assertEqual(WARES[who][item][1:], (value, there), (who, item))
        # each trade at the page's price after the ones before it in the same conversation; the guides' fares as their
        # menus ask them; the start's floor what the rung buys before its first sale, under the smallest purse the most
        # bribes rung 68 allows for (BRIBES_WORST) can leave
        self.assertEqual(stage_trades(GHOSTGATE_KIT, 'dilenobuy'), [
            ('p_levitation_s', 2, [39, 39]), ('p_restore_health_s', 5, [39, 39, 38, 38, 38]),
            ('p_restore_health_q', 1, [87])])
        self.assertEqual(stage_trades(GHOSTGATE_KIT, 'audenianbuy'), [('sc_ondusisunhinging', 1, [85]),
                                                                      ('misc_soulgem_petty', 1, [11])])
        self.assertEqual(stage_trades(GHOSTGATE_KIT, 'janandbuy'), [('sc_ondusisunhinging', 1, [82])])
        self.assertEqual(stage_trades(GHOSTGATE_KIT, 'craeitabuy'), [('p_restore_health_q', 2, [91, 90])])
        self.assertEqual(stage_trades(GHOSTGATE_KIT, 'folmsbuy'), [('sc_mark', 1, [95]), ('sc_leaguestep', 1, [95])])
        self.assertEqual(stage_trades(GHOSTGATE_KIT, 'ernandbuy'), [('p_restore_health_q', 2, [91, 90])])
        self.assertEqual(stage_trades(GHOSTGATE_KIT, 'sharnbuy'), [('p_restore_health_s', 4, [39, 39, 39, 38]),
                                                                   ('p_restore_health_q', 2, [88, 88])])
        self.assertEqual(ride('flacassia fauseius', 10, GHOSTGATE_KIT), 13)
        self.assertEqual(ride('emelia duronia', 10, GHOSTGATE_KIT), 13)
        self.assertEqual(gold_floor(GHOSTGATE_KIT, 'start'), 78 + 192 + 87)
        bribes = tqh.BRIBES_WORST[(tqh.DREN, 'dren')] - tqh.BRIBES_PAID[(tqh.DREN, 'dren')]
        self.assertLess(gold_floor(GHOSTGATE_KIT, 'start'),
                        saved_gold(GHOSTGATE_KIT) - bribes * ql.BRIBE['persuade:bribe100'])
        self.assertEqual([(st, c) for st, c, _, _ in dict(ledger(GHOSTGATE_KIT))[GHOSTGATE_KIT]],
                         [('dilenobuy', -78), ('dilenobuy', -192), ('dilenobuy', -87), ('beltsale', 474),
                          ('audenianbuy', -85), ('audenianbuy', -11), ('janandbuy', -82), ('craeitabuy', -181),
                          ('guidecaldera', -13), ('thongsale', 891), ('folmsbuy', -95), ('folmsbuy', -95),
                          ('ernandbuy', -181), ('guidebalmora', -13), ('sharnbuy', -155), ('sharnbuy', -176)])
        self.assertEqual(saved_gold(GHOSTGATE_KIT), saved_gold(VIVEC_PLAN))   # rung 72 takes no gold

    def test_the_rung_passes_with_the_kit_bought_exact(self):
        lines = self.run_kit()
        v, line = judge(lines)
        self.assertEqual(worded(line), self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertEqual(v.sheets, [('start', SHEET_WORDS)])
        # the purse read at the start, before and after each page and each ride, at the end
        start = saved_gold(GHOSTGATE_KIT)
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        after = [start]   # its value after each page and each ride, in their order
        for change in (-78 - 192 - 87, 474, -96, -82, -181, -13, 891, -190, -181, -13, -331):
            after.append(after[-1] + change)
        self.assertEqual(gold, [g for g in after for _ in (0, 1)])
        self.assertEqual(after[-1], saved_gold(GHOSTGATE))
        done = [x for x in lines if x.startswith('barter: buy: done: ')]
        self.assertEqual([int(re.search(r' for (\d+) gold', x).group(1)) for x in done],
                         [39, 39, 192, 87, 85, 11, 82, 181, 95, 95, 181, 155, 176])
        self.assertIn('from Dileno Lloran (reference %d)' % DILENO_REF, done[0])
        self.assertIn('the merchant\'s gold 500 -> 539;', done[0])
        self.assertIn('the merchant\'s gold 539 -> 578;', done[1])
        self.assertIn('the merchant\'s gold 376 -> 461;', done[4])
        self.assertIn('1 misc_soulgem_petty ("Petty Soul Gem") from Audenian Valius', done[5])
        self.assertIn('the merchant\'s gold 461 -> 472;', done[5])
        self.assertIn('the merchant\'s gold 650 -> 732;', done[6])
        sold = [x for x in lines if x.startswith('barter: sell: done: ')]
        self.assertEqual(len(sold), 2)
        self.assertIn('1 hortatorbelt ("Belt of the Hortator") to Audenian Valius (reference %d) for 474 gold'
                      % AUDENIAN_REF, sold[0])
        self.assertIn('the merchant\'s gold 850 -> 376;', sold[0])
        self.assertIn('1 thong ("Thong of Zainab") to Folms Mirel (reference %d) for 891 gold' % FOLMS_REF, sold[1])
        self.assertEqual([re.search(r'"([^"]+)"', x).group(1) for x in lines if x.startswith('travel: ride: done: ')],
                         ['Caldera, Guild of Mages', 'Balmora, Guild of Mages'])

    def test_a_sheet_missing_a_skill_or_reading_it_in_another_place_fails_at_the_start(self):
        cases = (
            ('Axe', [s for s in SKILLS if s[0] != 'Axe'], 'no row for the major skill Axe'),
            ('Unarmored', [(n, v, 'misc' if n == 'Unarmored' else p) for n, v, p in SKILLS],
             'the sheet reads Unarmored as misc, not the Barbarian class\'s minor skill it is'),
            ('Block', [(n, v, 'minor' if n == 'Block' else p) for n, v, p in SKILLS],
             'the sheet reads Block as minor, not the Barbarian class\'s major skill it is'))
        for name, skills, why in cases:
            with self.subTest(skill=name):
                lines = self.run_kit(sheet_lines=sheet(skills=skills))
                v, line = judge(lines)
                self.assertTrue(worded(line).startswith('QUEST RESULT FAIL step 0 '), '\n'.join(v.lines()))
                self.assertIn('(stage start)', line)
                self.assertIn(why, line)
        # no level line: the start's own wait for it fails first, before any check after the load
        v, line = judge(self.run_kit(sheet_lines=sheet()[1:]))
        self.assertTrue(worded(line).startswith('QUEST RESULT FAIL step 0 '), '\n'.join(v.lines()))
        self.assertIn('(stage start): step failed: waitfor line ", level progress " timeout 10', line)

    def test_the_sheet_judge_names_what_it_lacks(self):
        spec = tql.ql_stage(GHOSTGATE_KIT, 'start')['sheet']

        def read(first, said, state='completed'):
            st = mock.Mock(lines=[(2 + k, t) for k, t in enumerate(said)])
            rest = [mock.Mock(no=2 + len(said), text=first, state=state, shown=lambda: first)]
            return ql.Verdict.sheet_read(spec, st, 1, rest)

        self.assertEqual(read('dbg levelup', sheet()), (None, SHEET_WORDS))
        self.assertIn('not the first read after the load', read('dbg screenshot start', sheet())[0])
        self.assertIn('not the first read after the load', read('dbg levelup', sheet(), state='failed')[0])
        self.assertIn('not the first read after the load', ql.Verdict.sheet_read(spec, mock.Mock(lines=[]), 1, [])[0])
        self.assertIn('no level line', read('dbg levelup', sheet()[1:])[0])
        self.assertIn('no row for the minor skill Marksman',
                      read('dbg levelup', sheet(skills=[s for s in SKILLS if s[0] != 'Marksman']))[0])
        # the first read is the one judged: a second sheet's rows never stand in for the first's
        self.assertEqual(read('dbg levelup', sheet() + sheet(level=13))[1].split(';')[0], 'Level 12, level progress 4/10')
        # a level-up due is read as it stands
        self.assertEqual(read('dbg levelup', sheet(progress=10))[1].split(';')[0], 'Level 12, level progress 10/10')

    def test_a_page_without_the_chests_gem_fails_the_audenian_stage(self):
        # the original's trade window offers a merchant's owned containers (BARTER-STOCK-OWNED-CONTAINERS-MISSING-75):
        # a page that does not offer the chest's gems refuses the gem, and the stage fails by name
        wares = {'sc_ondusisunhinging': WARES['audenian valius']['sc_ondusisunhinging']}
        with mock.patch.dict(WARES, {'audenian valius': wares}):
            lines = self.run_kit()
        self.assertFailsOutside(lines, 'audenianbuy', 'step failed: ', 'misc_soulgem_petty')
        self.assertTrue([x for x in lines if x.startswith('barter: buy: REFUSED: misc_soulgem_petty: not on Audenian '
                                                          'Valius\'s page')])
        self.assertFalse([x for x in lines if x.startswith('interact: start: person janand maulinie')])

    def test_a_merchant_purse_not_his_records_fails_the_purchase(self):
        with mock.patch.dict(MERCHANT_GOLD, {'janand maulinie': 600}):
            v, line = judge(self.run_kit())
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage janandbuy, '), '\n'.join(v.lines()))
        self.assertIn('the merchant\'s gold before the first trade is 600, not the master\'s 650', line)

    def test_a_merchant_who_cannot_pay_for_the_belt_or_the_thong_stops_at_the_sale(self):
        # the Barter page refuses an offer the merchant cannot pay (aw_barter_rules.c AW_BarterSell): the rung stops at
        # the sale by name, before anything is bought on its gold
        for who, sid, item in (('audenian valius', 'beltsale', 'hortatorbelt'), ('folms mirel', 'thongsale', 'thong')):
            with self.subTest(sale=sid), mock.patch.dict(MERCHANT_GOLD, {who: 300}):
                lines = self.run_kit()
                self.assertFailsOutside(lines, sid, 'step failed: ', item)
                self.assertFalse([x for x in lines if x.startswith('barter: sell: done: 1 %s ' % item)])

    def test_a_chest_without_its_healing_potions_fails_by_the_items_name(self):
        # a page that does not offer a merchant's owned chest (BARTER-STOCK-OWNED-CONTAINERS-MISSING-75), or a chest
        # whose wares have run out (MERCHANT-RESTOCK-WARES-RUN-OUT-75), names the potion it lacks
        for who, sid, item in (('craeita jullalian', 'craeitabuy', 'p_restore_health_q'),
                               ('sharn gra-muzgob', 'sharnbuy', 'p_restore_health_s')):
            wares = {k: v for k, v in WARES[who].items() if k != item}
            with self.subTest(seller=who), mock.patch.dict(WARES, {who: wares}):
                self.assertFailsOutside(self.run_kit(), sid, 'step failed: ', item)

    def test_nothing_later_on_the_ladder_reads_the_belt_or_the_thong(self):
        # both are sold here: an entry after this rung that asserted one could never pass
        chain = ladder_chain(KEENING_SOLD)
        self.assertIn(GHOSTGATE_KIT, chain)
        for name in chain[chain.index(GHOSTGATE_KIT) + 1:]:
            with self.subTest(entry=name):
                self.assertFalse([t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (name + '.awdbg'))
                                  if re.search(r'\b(hortatorbelt|thong)\b', t)])

    def test_a_purse_under_the_kit_stops_at_the_start(self):
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=gold_floor(GHOSTGATE_KIT, 'start') - 1))
        lines = self.run_kit(saved=saved)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage start', line)
        self.assertIn('gold_001', line)
        self.assertFalse([x for x in lines if x.startswith('barter: ')])

    def test_a_save_without_wraithguard_the_plan_or_the_palace_key_stops_at_the_start(self):
        for item in ('wraithguard', 'bk_vivecs_plan', 'key_vivec_secret', 'hortatorbelt', 'thong'):
            with self.subTest(item=item):
                saved = dict(self.SAVED, items=dict(self.SAVED['items'], **{item: 0}))
                v, line = judge(self.run_kit(saved=saved))
                self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
                self.assertIn('(stage start', line)
                self.assertIn(item, line)

    def test_the_hunger_that_comes_before_the_window_is_fought_and_the_rung_passes(self):
        lines = self.run_kit(hunger=True)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), '\n'.join(v.lines()))
        fought = [i for i, x in enumerate(lines) if x.startswith('dbg fightallhostiles: enemy 1: Hunger (reference %d'
                                                                 % HUNGER_REF)]
        window = [i for i, x in enumerate(lines) if x.startswith('interact: done: dialogue opened: audenian valius')]
        self.assertEqual(len(fought), 1)
        self.assertLess(fought[0], window[0])

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_kit()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/ghostgate_kit.aws',
            'dbg loadgame: loading file saves/files/ghostgate_kit.aws', 'Game restored: Hors.'])

    def test_the_rung_is_named_in_the_chart_on_the_way_to_the_citadels(self):
        row = [r for r in ql.CHART if r['id'] == 'citadels'][0]
        self.assertEqual([c['rungs'] for c in row['checks'] if c['id'] == 'kit'], [(GHOSTGATE_KIT,)])


# rung 74's places (Morrowind.esm): the Tower of Dawn's door below Ghostgate (cell 2,4; to -12.6 -0.3 -26.4 in the Tower
# of Dawn, the room's place over 4); the guild's street door of Balmora is rung 15's (41910, tests/quest_ladder_data.py)
TOWER_OF_DAWN, DAWN_IN, GUILD_OUT = ql.MAPS['tower of dawn'], 265533, 41910
PLACES[DAWN_IN] = ('door', 'ex_velothi_loaddoor_01', 'vf1184', '2,4', 'Ashlands Region', '320 521 329',
                   '21762 38947 1315')
BEHIND[DAWN_IN] = (TOWER_OF_DAWN, 'map %s, Interior, cell "Ghostgate, Tower of Dawn", local -3 0 -7, facing N'
                   % TOWER_OF_DAWN)
# the open world's map a road point is in, by its cell (the build's map of the cell, or the town's map that holds it:
# Balmora's map holds cells -3,-1 and -2,-1; the engine's handoff loads it at the border, aw_interact.c cross_frame)
ROAD_MAPS = {'-3,-2': 'balmora', '-3,-1': 'balmora', '-2,-1': 'balmora', '-2,0': 'vf0865', '-1,0': 'vf0949',
             '-1,1': 'vf0953', '0,1': 'vf1028', '0,2': 'vf1029', '1,2': 'vf1107', '1,3': 'vf1108', '2,4': 'vf1184',
             '2,5': 'vf1185'}
GATEROAD_LEGS = 9
GATEROAD_POINTS = (17, 13, 14, 16, 11, 8, 5)   # legs 2 to 8: their road points (tools/walk_route.py on the dev11 hull)
GATEROAD_ENDS = ((-19472, -9232, 183), (-9360, 1008, 902), (-2576, 8080, 2288), (3728, 15760, 1593),
                 (9456, 23536, 722), (13424, 30064, 1086), (21776, 38768, 1224))
GHOSTGATE_ROAD_STEPS = 1166


class GhostgateRoadRun(GhostgateKitRun):
    """GhostgateKitRun from the Guild of Mages of Balmora: each road point is reached in the open world's map that
    holds its cell (ROAD_MAPS), the engine's map borders crossed on the way. FOES: road points (X, Y) where a creature
    fights the player on the first try (the if hostile branch of quests/main/seg_road_point fights it)."""

    def __init__(self, foes=(), **kw):
        super().__init__(**kw)
        self.foes = set(foes)

    def command(self, text, n):
        g = self.game
        m = tql.POINT.match(text)
        if m:
            x, y = int(m.group(1)), int(m.group(2))
            g['map'] = ROAD_MAPS['%d,%d' % (x // 8192, y // 8192)]
        if text.startswith('dbg fightallhostiles') and g.get('hostile') and g['map'] != ENCHANTER:
            g['hostile'] = False
            return ['dbg fightallhostiles: enemy 1: Cliff Racer (reference 0, creature), 300 units away',
                    'dbg fightallhostiles: OK: all enemies down after 9.0 s: 1 enemy, 1 killed, 0 failed: 6 swings, '
                    '4 hits, 2 misses, 30 health dealt, 6 taken, 0 blocked, 0 heals; once']
        out = super().command(text, n)
        if m and (int(m.group(1)), int(m.group(2))) in self.foes:
            self.foes.discard((int(m.group(1)), int(m.group(2))))
            g['hostile'] = True
            return [out[0], 'goto: done: failed: interrupted: a hostile creature attacks; at map %s' % g['map']]
        return out


class GhostgateRoadTests(unittest.TestCase):
    """Rung 74 as a waypoint entry (quests/main/from_ghostgate_kit_to_ghostgate): from the named save ghostgate_kit in
    the Guild of Mages of Balmora, the road to Ghostgate walked and run by the player's own keys, out by the guild's
    street door, seven legs of road points north through Balmora and north-east over the West Gash and the Ashlands,
    in by the Tower of Dawn's door; kept over ghostgate."""

    SAVED = {'map': ql.MAPS['mages'],
             'journal': dict(GhostgateKitTests.SAVED['journal'], B8_All_Hortator=50, B8_All_Nerevarine=50),
             'items': dict(GhostgateKitTests.SAVED['items'], p_levitation_s=2, sc_ondusisunhinging=2,
                           misc_soulgem_petty=1, sc_mark=1, sc_leaguestep=1, p_restore_health_s=9,
                           p_restore_health_q=7, gold_001=saved_gold(GHOSTGATE))}

    def run_road(self, **kw):
        ladder_chain(GHOSTGATE)   # the chain to rung 74, refused by name while an entry on it is missing
        return GhostgateRoadRun(quest=GHOSTGATE, total=GHOSTGATE_ROAD_STEPS, saved=kw.pop('saved', self.SAVED),
                                **kw).log()

    def texts(self):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (GHOSTGATE + '.awdbg'))]

    def test_the_waypoint_starts_from_rung_73s_save(self):
        import macro_library as ml
        e = ml.Library(ROOT).get(GHOSTGATE)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'ghostgate_kit', 'from': GHOSTGATE_KIT,
                                                'file': True})
        self.assertEqual(e['header']['saves'], ['ghostgate'])
        self.assertEqual((e['header']['kind'], e['header']['shortcuts']), ('waypoint-assisted', ['waypoint']))
        self.assertEqual(ladder_chain(GHOSTGATE)[-2:], [GHOSTGATE_KIT, GHOSTGATE])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (GHOSTGATE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        self.assertEqual([m for i, m in enumerate(marks) if not i or marks[i - 1] != m],
                         [s['id'] for s in ql.QUESTS[GHOSTGATE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), GHOSTGATE_ROAD_STEPS)
        texts = [t for _, t in steps]
        # nothing stands in for the player: no ride, no teleport, no Levitate, no item used, no window word
        self.assertEqual(shortcuts(texts), [])
        self.assertFalse([t for t in tql.without_walk_goodbyes(texts) if 'levitat' in t.lower().replace('p_levitation_s', '')
                          or t.startswith(('dbg fly', 'dbg travel', 'dbg tp', 'coc ', 'coe ', 'dbg inventory use',
                                           'dbg consume', 'dbg barter', 'dbg autodialogue'))
                          or t.endswith((' fly', ' auto path', ' tp path'))])
        # no gold check of its own: the rung buys nothing (the purse read only), and the ledger carries rung 73's purse
        # through; one at the keep, the floor rung 75's start asks (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76, keep_gold), never the ledger's figure
        self.assertEqual([t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)],
                         ['assert item gold_001 >= %d' % keep_gold(GHOSTGATE)])
        self.assertEqual(keep_gold(GHOSTGATE), gold_floor(BLESSED, 'start'))
        self.assertEqual(dict(ledger(GHOSTGATE))[GHOSTGATE], [])
        self.assertEqual(saved_gold(GHOSTGATE), saved_gold(GHOSTGATE_KIT) - 79)   # 1444 spent, 1365 of two sales
        # the doors walked, the road between run to its points
        way = [t for t in texts if t.startswith(('dbg goto ref ', 'dbg interact ref ', 'waitfor map '))]
        want = ['dbg goto ref %d walk path' % GUILD_OUT, 'dbg interact ref %d walk path' % GUILD_OUT,
                'waitfor map balmora timeout 300',
                'dbg goto ref %d walk path' % DAWN_IN, 'dbg interact ref %d walk path' % DAWN_IN,
                'waitfor map %s timeout 300' % TOWER_OF_DAWN]
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x], want)
        for leg in range(1, GATEROAD_LEGS + 1):
            self.assertIn('dbg logtofile r74-gateroad-leg%d' % leg, texts)
        for log in ('start', 'gatekept'):
            self.assertIn('dbg logtofile r74-%s' % log, texts)

    def test_legs_2_to_8_are_rows_of_road_points_by_the_run_key(self):
        texts = self.texts()
        legs = [i for i, t in enumerate(texts) if t.startswith('echo ladder gateroad: leg ')]
        self.assertEqual([texts[i].split(',')[0] for i in legs],
                         ['echo ladder gateroad: leg %d of %d' % (k, GATEROAD_LEGS)
                          for k in range(1, GATEROAD_LEGS + 1)])
        counts, ends = [], []
        for a, b in zip(legs[1:-1], legs[2:]):
            points = [tuple(int(v) for v in tql.POINT.match(t).group(1, 2, 3)) for t in texts[a:b]
                      if t.startswith('dbg goto point ')]
            self.assertTrue(all(t.endswith(' run path') for t in texts[a:b] if t.startswith('dbg goto point ')))
            self.assertFalse([t for t in texts[a:b] if t.startswith(('dbg goto ref ', 'dbg interact '))])
            counts.append(len(points))
            ends.append(points[-1])
        self.assertEqual(tuple(counts), GATEROAD_POINTS)
        self.assertEqual(tuple(ends), GATEROAD_ENDS)
        # every point in a cell of the road's maps, and the last one beside the Tower of Dawn's door (its arrival place
        # outside, 21771.6 38791.5, within a step's reach)
        for t in texts:
            m = tql.POINT.match(t)
            if m:
                self.assertIn('%d,%d' % (int(m.group(1)) // 8192, int(m.group(2)) // 8192), ROAD_MAPS, t)
        x, y, _ = GATEROAD_ENDS[-1]
        self.assertLess(((x - 21771.6) ** 2 + (y - 38791.5) ** 2) ** 0.5, 64)

    def test_each_leg_ends_on_a_place_row_of_its_map(self):
        e = __import__('macro_library').Library(ROOT).get(GHOSTGATE)
        rows = {p['object']: p for p in e['header']['place'] if p.get('object', '').startswith('gateroad leg ')}
        maps = ('balmora', 'vf0865', 'vf0949', 'vf1028', 'vf1107', 'vf1108', 'vf1184')
        for k, (end, mp) in enumerate(zip(GATEROAD_ENDS, maps)):
            row = rows['gateroad leg %d end' % (k + 2)]
            self.assertEqual(row['map'], mp)
            self.assertEqual(row['cell'], '%d,%d' % (end[0] // 8192, end[1] // 8192))
            self.assertEqual(ROAD_MAPS[row['cell']], mp)
        refs = {p.get('ref'): p for p in e['header']['place']}
        self.assertEqual((refs[DAWN_IN]['map'], refs[DAWN_IN]['cell']), ('vf1184', '2,4'))
        self.assertEqual((refs[GUILD_OUT]['map'], refs[GUILD_OUT]['cell']), (ql.MAPS['mages'],
                                                                           'Balmora, Guild of Mages'))

    def test_the_start_reads_what_rung_73_kept(self):
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ghostgate_kit.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_ghostgate_kit.awdbg')]
        for line in [t for t in kept if t.startswith(('assert map ', 'assert journal B8_', 'assert bounty ',
                                                      'assert item '))]:
            self.assertIn(line, start)
        end = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ghostgate.awdbg')]
        for line in ('assert map %s' % TOWER_OF_DAWN, 'assert journal B8_MeetVivec = 55', 'assert bounty = 0',
                     'assert item wraithguard = 1', 'assert item bk_vivecs_plan = 1', 'assert item key_vivec_secret = 1',
                     'assert item p_levitation_s >= 2', 'assert item sc_ondusisunhinging >= 2',
                     'assert item misc_soulgem_petty >= 1', 'call mechanics/saves/console_named_save ghostgate'):
            self.assertIn(line, end)

    def test_the_rung_passes_on_foot_to_the_tower_of_dawn(self):
        lines = self.run_road()
        v, line = judge(lines)
        self.assertEqual(worded(line), 'QUEST RESULT PASS: steps 0 to 9 held; the road %d legs, %d without a teleport'
                         % (GATEROAD_LEGS, GATEROAD_LEGS), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertTrue([x for x in lines if x.startswith('interact: done: door used: ex_velothi_loaddoor_01 '
                                                          '(reference %d)' % DAWN_IN)])
        self.assertFalse([x for x in lines if 'teleport-assisted' in x])
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/ghostgate.aws',
            'dbg loadgame: loading file saves/files/ghostgate.aws', 'Game restored: Hors.'])

    def test_a_creature_on_the_road_is_fought_and_the_point_run_again(self):
        x, y, _ = GATEROAD_ENDS[3]
        lines = self.run_road(foes=((x, y),))
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), '\n'.join(v.lines()))
        fought = [i for i, l in enumerate(lines) if l.startswith('dbg fightallhostiles: enemy 1: Cliff Racer')]
        reached = [i for i, l in enumerate(lines) if l.startswith('goto: done: reached: point %d %d ' % (x, y))]
        self.assertEqual(len(fought), 1)
        self.assertEqual(len(reached), 1)
        self.assertLess(fought[0], reached[0])

    def test_a_save_without_wraithguard_or_the_kit_stops_at_the_start(self):
        for item in ('wraithguard', 'bk_vivecs_plan', 'key_vivec_secret', 'p_levitation_s', 'sc_ondusisunhinging',
                     'misc_soulgem_petty'):
            with self.subTest(item=item):
                saved = dict(self.SAVED, items=dict(self.SAVED['items'], **{item: 0}))
                lines = self.run_road(saved=saved)
                v, line = judge(lines)
                self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
                self.assertIn('(stage start', line)
                self.assertIn(item, line)
                self.assertFalse([x for x in lines if x.startswith('goto: start: point ')])

    def test_the_rung_is_named_in_the_chart_on_the_way_to_the_citadels(self):
        row = [r for r in ql.CHART if r['id'] == 'citadels'][0]
        self.assertEqual([c['rungs'] for c in row['checks'] if c['id'] == 'road'], [(GHOSTGATE,)])


# rung 75's places (Morrowind.esm; the rooms' maps ql.MAPS): the doors from the Tower of Dawn into the Temple (270854),
# from the Temple into the Tower of Dusk (271125), down to its Lower Level (271078) and back up (271503), from the Tower
# of Dusk into the Temple (271109); Dronos Llervu (271451) and the Buoyant Armiger Enar Dralor (271456) in the Lower
# Level; the healers Rilvase Avani (270753, the Tower of Dawn) and Nilvyn Drothan (271112, the Temple); the twelve
# pillars of the Temple (ql.PILLARS). A room's place is the master's over 4.
TEMPLE, DUSK, DUSK_LOWER = ql.MAPS['ghostgate temple'], ql.MAPS['tower of dusk'], ql.MAPS['dusk lower']
DRONOS_REF, ENAR_REF = 271451, 271456
ROOMS[TOWER_OF_DAWN] = 'Ghostgate, Tower of Dawn'
ROOMS[TEMPLE] = 'Ghostgate, Temple'
ROOMS[DUSK] = 'Ghostgate, Tower of Dusk'
ROOMS[DUSK_LOWER] = 'Ghostgate, Tower of Dusk Lower Level'
GG_DOORS = {270854: (TOWER_OF_DAWN, '-352 240 32', TEMPLE, 'Ghostgate, Temple', '93 0 -104', 'W'),
            271125: (TEMPLE, '-126 -16 -128', DUSK, 'Ghostgate, Tower of Dusk', '318 255 53', 'W'),
            271078: (DUSK, '-224 432 -96', DUSK_LOWER, 'Ghostgate, Tower of Dusk Lower Level', '-1 0 -9', 'N'),
            271503: (DUSK_LOWER, '32 16 -32', DUSK, 'Ghostgate, Tower of Dusk', '-256 440 -74', 'SW'),
            271109: (DUSK, '352 240 32', TEMPLE, 'Ghostgate, Temple', '-94 0 -103', 'E')}
# rung 79's: down the Tower of Dawn to its Lower Level (270856) and back up (271223), Faras Thirano there (271159);
# Galore Salvi in the Tower of Dusk (270864)
DAWN_LOWER, FARAS_REF, GALORE_REF = ql.MAPS['dawn lower'], 271159, 270864
ROOMS[DAWN_LOWER] = 'Ghostgate, Tower of Dawn Lower Level'
GG_DOORS[270856] = (TOWER_OF_DAWN, '224 464 -96', DAWN_LOWER, ROOMS[DAWN_LOWER], '1 -13 -7', 'SW')
GG_DOORS[271223] = (DAWN_LOWER, '32 16 -32', TOWER_OF_DAWN, ROOMS[TOWER_OF_DAWN], '252 430 -72', 'S')
PLACES[FARAS_REF] = ('person', 'faras thirano', DAWN_LOWER, None, None, '-122 -188 -20', None)
PLACES[GALORE_REF] = ('person', 'galore salvi', DUSK, None, None, '-65 133 -29', None)
for _ref, (_at, _local, _to, _cell, _there, _facing) in GG_DOORS.items():
    PLACES[_ref] = ('door', 'in_velothismall_ndoor_01', _at, None, None, _local, None)
    BEHIND[_ref] = (_to, 'map %s, Interior, cell "%s", local %s, facing %s' % (_to, _cell, _there, _facing))
PLACES[DRONOS_REF] = ('person', 'dronos llervu', DUSK_LOWER, None, None, '-105 376 -25', None)
PLACES[ENAR_REF] = ('person', 'enar dralor', DUSK_LOWER, None, None, '-125 54 -30', None)
PLACES[270753] = ('person', 'rilvase avani', TOWER_OF_DAWN, None, None, '-89 411 -30', None)
PLACES[271112] = ('person', 'nilvyn drothan', TEMPLE, None, None, '-37 78 -125', None)
PILLAR_AT = {271114: '-24 -141 -125', 271115: '-89 86 -125', 271116: '-79 130 -125', 271117: '-16 156 -125',
             271118: '79 137 -125', 271119: '98 94 -125', 271120: '31 -143 -125', 271121: '101 -83 -125',
             271122: '85 -128 -125', 271123: '-74 -125 -125', 271124: '83 -82 -125', 271156: '23 153 -125'}
PILLAR_BY_REF = {ref: (sid, spell, label) for sid, ref, spell, label, _ in ql.PILLARS}
for _ref, _at in PILLAR_AT.items():
    PLACES[_ref] = ('activator', 'furn_shrine_%s_cure_01' % PILLAR_BY_REF[_ref][0], TEMPLE, None, None, _at, None)
EXPO_TEXT = ('Buoyant Armigers at Ghostgate told me that all their intelligence is old.')
ARMIGER_TALKS = (('inside the Ghostfence', 7501, ['Event: Item added (id: bk_red_mountain_map, count 1, now 1)'] +
                  a2_4('C0_Act_C_Expo', 1, EXPO_TEXT)),
                 (None, -1, []))
# the boxes of a pillar's script as the model lays them out (engine/aga/src/aw_msgbox_rules.c: the first box's two
# buttons in one row centred on the screen, the second's one under another, centred): (label, x, y, w, h)
DONATE_BUTTONS = (('Yes', 108, 120, 48, 22), ('No', 164, 120, 48, 22))
BLESSED_STEPS = 389


def bless_buttons(label, veloth=False):
    labels = ('Cure Disease', 'Cure Blight', 'Cure Poison', label) + (('Almsivi Restoration',) if veloth else ())
    return tuple((b, 100, 60 + 26 * i, 120, 22) for i, b in enumerate(labels))


class BlessedRun(GhostgateRoadRun):
    """GhostgateRoadRun from Ghostgate's Tower of Dawn: the doors between its towers and Temple (GG_DOORS), Dronos
    Llervu's Barter page (WARES), dbg inventory repair and dbg condition on the worn pieces, the Armiger's talk (talks:
    ARMIGER_TALKS), and the pillars: a pillar used opens its script's donation box (Yes and No), Yes opens the
    blessing box (the three cures and the saint's blessing, the fourth button; St. Veloth's a fifth), the fourth button
    casts the spell (player->GetSpellEffects reads 1 after) and takes the donation (Event: Item removed). The pointer,
    the screen report and the presses play the boxes' buttons by their places. SHORT: pillars (stage names) whose
    blessing box's press casts nothing (the spell never reads 1). DROPPED: the save drops the active blessings."""

    def __init__(self, short=(), dropped=False, **kw):
        kw.setdefault('talks', ARMIGER_TALKS)
        super().__init__(**kw)
        self.short, self.dropped = set(short), dropped
        self.pbox, self.active = None, set()

    def box_lines(self):
        kind, ref = self.pbox
        sid, spell, label = PILLAR_BY_REF[ref]
        buttons = DONATE_BUTTONS if kind == 'donate' else bless_buttons(label, sid == 'veloth')
        text = 'Would you like to make a donation of 35 and receive a blessing?' if kind == 'donate' else \
            'What blessing do you ask for?'
        return buttons, 'Event: Message box (by script shrine%s on reference %d; buttons %d: %s; at map %s; text: %s)' \
            % (sid, ref, len(buttons), ' '.join('[%s]' % b[0] for b in buttons), TEMPLE, text)

    def under(self):
        x, y = self.game['pointer']
        buttons, _ = self.box_lines()
        for k, (label, bx, by, bw, bh) in enumerate(buttons, 1):
            if bx <= x < bx + bw and by <= y < by + bh:
                return k, label
        return None, None

    def command(self, text, n):
        g = self.game
        m = re.match(r'^dbg interact ref (\d+) walk path$', text)
        if m and int(m.group(1)) in PILLAR_BY_REF:
            ref = int(m.group(1))
            g.update(map=TEMPLE, screen='messagebox', pointer=(160, 100))
            self.pbox = ('donate', ref)
            return ['interact: start: activator %s, reference %d, base, map %s (Interior) at %s; by auto, over the '
                    'path grid' % (PLACES[ref][1], ref, TEMPLE, PILLAR_AT[ref]),
                    self.box_lines()[1],
                    'interact: done: message box: %s (reference %d); at %s; waypoint-assisted; route grid, 6 of 6 '
                    'points walked' % (PLACES[ref][1], ref, self.place(ref))]
        m = re.match(r'^player->GetSpellEffects "([^"]+)"$', text)
        if m:
            return ['getspelleffects %s -> %d' % (m.group(1), m.group(1) in self.active)]
        if text.startswith('dbg pointer') and self.pbox:
            w = text.split()
            x, y = g['pointer']
            if w[2] == 'where':
                return ['Pointer at %d %d (window messagebox, key_dest 0)' % (x, y)]
            if w[2] in ('to', 'move'):
                x, y = (int(w[3]), int(w[4])) if w[2] == 'to' else (x + int(w[3]), min(199, y + int(w[4])))
                g['pointer'] = (x, y)
                return ['Pointer injected move', 'Pointer at %d %d (window messagebox, key_dest 0)' % (x, y)]
            if w[2] == 'up':
                return ['Pointer injected release']
            k, label = self.under()
            out = ['Pointer injected press']
            if k is None:
                return out
            kind, ref = self.pbox
            sid, spell, blessing = PILLAR_BY_REF[ref]
            buttons, _ = self.box_lines()
            out.append('Event: Message box button (by script shrine%s on reference %d; pressed %d of %d: [%s]; at map '
                       '%s)' % (sid, ref, k, len(buttons), label, TEMPLE))
            if kind == 'donate' and k == 1:
                self.pbox = ('bless', ref)
                return out + [self.box_lines()[1]]
            if kind == 'bless' and k == 4:
                if sid not in self.short:
                    self.active.add(spell)
                # its now line the run's own purse (gold_events), the purse moved by it (events)
                out.append('Event: Item removed (id: gold_001, count 35, now %d)' % (g['items']['gold_001'] - 35))
            self.pbox = None
            g['screen'] = 'game'
            return out
        if text == 'dbg screen' and self.pbox:
            x, y = g['pointer']
            buttons, _ = self.box_lines()
            return ['aw-screen 1 {"r":"window","z":0,"name":"messagebox","gen":1,"modal":true,"rect":[10,40,300,160],'
                    '"title":null}'] + [
                'aw-screen 1 {"r":"target","win":"messagebox","kind":"button","id":"button:%d","rect":[%d,%d,%d,%d],'
                '"label":"%s","rec":null,"on":true,"hover":%s,"sel":%s,"key":"%d"}' % (
                    k, bx, by, bw, bh, label, *(['true'] * 2 if bx <= x < bx + bw and by <= y < by + bh else
                                                ['false'] * 2), k)
                for k, (label, bx, by, bw, bh) in enumerate(buttons, 1)]
        if text == 'dbg condition':
            worn = 300 if g.get('repaired') else 180
            return ['Condition: cuirass netch_leather_cuirass %d/300' % worn,
                    'Condition: weapon war_axe_airan_ammu 900/900']
        if text == 'dbg skill progress':
            return ['Armorer 30 (minor), progress %s; level progress 4/10' % ('0.900' if g.get('repaired') else
                                                                             '0.000')]
        if text == 'dbg inventory repair':
            if not g['items'].get('repair_prongs'):
                return ['inventory: repair: start: 1 damaged (0 in hand, 1 worn, 0 carried); tools none; Armorer 30+0.000',
                        'inventory: repair: done: out of tools: 1 still damaged (netch_leather_cuirass worn 180/300), no '
                        'repair tool with a use left; 0 repaired to full; 0 tries, 0 repaired, 0 failed; tools none used; '
                        'Armorer 30+0.000 -> 30+0.000']
            g['repaired'] = True
            # the word's own lines (engine/aga/src/aw_repairall_rules.c: the start's tools "ID COPIESxLEFT q QUALITY",
            # a try's, the done line's tools "ID COPIESxLEFT -> COPIESxLEFT")
            return ['inventory: repair: start: 1 damaged (0 in hand, 1 worn, 0 carried); tools repair_prongs 1x10 q '
                    '0.50; Armorer 30+0.000',
                    'inventory: repair: try 1: worn netch_leather_cuirass 180 -> 300/300, repair_prongs (quality 0.50) '
                    'roll 12 at chance 0.71: repaired (+120 of the rule\'s 120); uses 1x10 -> 1x9',
                    'inventory: repair: done: all full: 1 repaired to full; 1 tries, 1 repaired, 0 failed; tools '
                    'repair_prongs 1x10 -> 1x9; Armorer 30+0.000 -> 30+0.900']
        m = re.match(r'^dbg (savegame|loadgame) file (\S+)$', text)
        if m and m.group(1) == 'loadgame' and self.dropped:
            self.active = set()
        return super().command(text, n)


class BlessedTests(unittest.TestCase):
    """Rung 75 as a waypoint entry (quests/main/from_ghostgate_to_ghostgate_blessed): from the named save ghostgate in the
    Tower of Dawn, two Standard Restore Health from Rilvase Avani; into the Temple, across to the Tower of Dusk and down
    to its Lower Level; Repair Prongs on Dronos Llervu's page and the gear repaired with them; the Buoyant Armiger Enar
    Dralor's map of the citadels; back to the Temple, five Standard Restore Health from Nilvyn Drothan and the four
    fight pillars, each blessing bought with its donation; kept over ghostgate_blessed."""

    SAVED = {'map': TOWER_OF_DAWN,
             'journal': dict(GhostgateRoadTests.SAVED['journal']),
             'items': dict(GhostgateRoadTests.SAVED['items'], key_vivec_secret=1, gold_001=saved_gold(BLESSED))}

    def run_blessed(self, **kw):
        ladder_chain(BLESSED)   # the chain to rung 75, refused by name while an entry on it is missing
        return BlessedRun(quest=BLESSED, total=BLESSED_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    def test_the_waypoint_starts_from_rung_74s_save_and_keeps_the_reserve(self):
        import macro_library as ml
        e = ml.Library(ROOT).get(BLESSED)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'ghostgate', 'from': GHOSTGATE, 'file': True})
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        self.assertEqual([s['id'] for s in ql.QUESTS[BLESSED]['stages']][:8],
                         ['start', 'rilvasebuy', 'duskroad', 'dronosbuy', 'repair', 'armiger', 'templeroad',
                          'nilvynbuy'])
        # the simulated log prints the number it is given, so the pin is held to the macro itself
        self.assertEqual(sum(1 for _, t in chain_lines(ROOT / 'tests' / 'macros' / (BLESSED + '.awdbg'))
                             if not t.startswith('on ')), BLESSED_STEPS)
        self.assertEqual(saved_gold(BLESSED), saved_gold(GHOSTGATE))   # rung 74 bought nothing
        rows = dict(ledger(BLESSED))[BLESSED]
        potions = paid('rilvase avani', 'p_restore_health_s', 2, BLESSED) + paid(
            'nilvyn drothan', 'p_restore_health_s', 5, BLESSED)
        self.assertEqual((potions, sum(c for _, c, _, _ in rows)), (272, -(4 * 35 + 6 + 272)))
        # the change made the rung no dearer: a run that reached its start with the old floor still passes it
        self.assertLess(gold_floor(BLESSED, 'start'), 12 * 35 + 6)
        # the coordinator's decision of 2026-12-21: Audenian Valius's 85 stays in the purse
        self.assertGreaterEqual(rows[-1][3], 85)
        self.assertEqual(rows[-1][3], saved_gold(BLESSED) - 418)
        self.assertIn('waitfor item gold_001 >= 418 timeout 5', [t for _, t in chain_lines(
            ROOT / 'tests' / 'macros' / (BLESSED + '.awdbg'))])

    def test_the_four_fight_pillars_are_the_only_ones_bought_and_come_after_the_potions(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: up to v0.0.75's f8086643d the rung bought all twelve pillars and no Restore
        # Health, without which rung 77's fight is lost by the damage model
        order = [s['id'] for s in ql.QUESTS[BLESSED]['stages']]
        self.assertEqual(order[order.index('nilvynbuy') + 1:][:4], list(ql.FIGHT_PILLARS))
        bless = [s for s in ql.QUESTS[BLESSED]['stages'] if s['kind'] == 'bless']
        self.assertEqual([s['id'] for s in bless], list(ql.FIGHT_PILLARS))
        self.assertEqual(len(ql.PILLARS), 12)
        self.assertLess({s['ref'] for s in bless}, set(PILLAR_AT))
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (BLESSED + '.awdbg'))]
        for s in bless:
            self.assertIn('echo ladder %s: the pillar of Ghostgate\'s Temple, reference %d, used, its blessing %s '
                          'bought with the donation its script asks' % (s['id'], s['ref'], s['label']), texts)
            self.assertIn('player->GetSpellEffects "%s"' % s['spell'], texts)
        self.assertEqual(ql.pillar_stages(ql.FIGHT_PILLARS), tuple(bless))

    def test_the_seven_potions_are_bought_from_two_chests_and_read_back(self):
        # MERCHANT-RESTOCK-WARES-RUN-OUT-75: a chest's restocking wares run out in this build, so no page is asked for
        # more than its chest holds once, and the log reads what was really got
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (BLESSED + '.awdbg'))]
        buys = {s['speaker']: dict(s['wares'])['p_restore_health_s'] for s in ql.QUESTS[BLESSED]['stages']
                if s['kind'] == 'buy' and s['speaker'] != 'dronos llervu'}
        self.assertEqual(buys, {'rilvase avani': 2, 'nilvyn drothan': 5})
        for who, count in buys.items():
            self.assertEqual(WARES[who]['p_restore_health_s'][2:], (count,))
        self.assertEqual([t for t in texts if t.startswith('dbg barter buy p_restore_health_s ')],
                         ['dbg barter buy p_restore_health_s 2', 'dbg barter buy p_restore_health_s 5'])
        self.assertIn('waitfor item p_restore_health_s >= 7 timeout 10', texts)
        # what rungs 20 to 74 leave of the earlier potions is not known in play: with none left the seven are enough
        for left in (0, 3):
            with self.subTest(left=left):
                lines = self.run_blessed(saved=dict(self.SAVED, items=dict(self.SAVED['items'],
                                                                         p_restore_health_s=left)))
                self.assertEqual([x for x in lines if x.startswith('getitemcount p_restore_health_s')],
                                 ['getitemcount p_restore_health_s -> %d' % (left + n) for n in (0, 2, 7)])
                self.assertTrue(judge(lines)[1].startswith('QUEST RESULT PASS'))

    def test_a_chest_with_a_potion_less_fails_its_purchase_by_name(self):
        for who, held, stage in (('rilvase avani', 1, 'rilvasebuy'), ('nilvyn drothan', 4, 'nilvynbuy')):
            with self.subTest(who=who), mock.patch.dict(WARES[who], {
                    'p_restore_health_s': ('Standard Restore Health Potion', 35, held)}):
                v, line = judge(self.run_blessed())
                self.assertTrue(line.startswith('QUEST RESULT FAIL (stage %s' % stage), '\n'.join(v.lines()))
                self.assertIn('p_restore_health_s', line)

    def test_each_pillar_has_a_place_row_of_the_temple(self):
        import macro_library as ml
        lib = ml.Library(ROOT)
        rows = {}
        for name in ('quests/main/seg_temple_blessings_north', 'quests/main/seg_temple_blessings_south',
                     'quests/main/seg_temple_blessings_fight'):
            for p in lib.get(name)['header']['place']:
                rows[p['ref']] = p
        self.assertEqual(set(rows), set(PILLAR_AT))
        for ref, p in rows.items():
            self.assertEqual((p['map'], p['cell']), (TEMPLE, 'Ghostgate, Temple'), ref)

    def test_the_rung_passes_with_each_blessing_bought(self):
        lines = self.run_blessed()
        v, line = judge(lines)
        self.assertTrue(worded(line).startswith('QUEST RESULT PASS: steps 0 to 9 held; the road 5 legs, 5 without a '
                                        'teleport'), '\n'.join(v.lines()))
        self.assertIn('; purchases played: rilvasebuy (2 p_restore_health_s from Rilvase Avani for 78 gold), dronosbuy '
                      '(1 repair_prongs from Dronos Llervu for 6 gold), nilvynbuy (5 p_restore_health_s from Nilvyn '
                      'Drothan for 194 gold)', line)
        self.assertIn('; blessings played: %s' % ', '.join('%s (%s, 35 gold)' % (sid, label) for sid, _, _, label, _ in
                                                          ql.PILLARS if sid in ql.FIGHT_PILLARS), line)
        self.assertIn('; repairs played: repair (all full: 1 repaired to full;', line)
        self.assertEqual(sum(1 for x in lines if x.startswith('Event: Item removed (id: gold_001, count 35,')), 4)
        self.assertIn('bless', {s['kind'] for s in ql.QUESTS[BLESSED]['stages']})

    def test_a_blessing_that_never_reads_active_fails_its_pillar(self):
        lines = self.run_blessed(short=('rilm',))
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage rilm, '), '\n'.join(v.lines()))
        self.assertIn('rilm\'s grace', line)

    def test_the_blessings_are_read_back_after_the_load(self):
        lines = self.run_blessed(dropped=True)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('blessedkept', line)

    def test_a_repair_without_the_prongs_fails_the_repair_stage(self):
        # the prongs never bought (a page without them): the word starts with no tool, and the stage names it
        with mock.patch.dict(WARES, {'dronos llervu': {}}):
            lines = self.run_blessed()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('dronosbuy', line)
        self.assertFalse([x for x in lines if x.startswith('Event: Message box (by script shrine')])

    def test_the_armigers_map_sets_its_journal(self):
        lines = self.run_blessed()
        self.assertIn('Event: Journal updated (id: C0_Act_C_Expo, index 1)', lines)
        self.assertIn('Event: Item added (id: bk_red_mountain_map, count 1, now 1)', lines)

    def test_a_save_without_wraithguard_or_the_kit_stops_at_the_start(self):
        for item in ('wraithguard', 'key_vivec_secret', 'sc_ondusisunhinging'):
            with self.subTest(item=item):
                saved = dict(self.SAVED, items=dict(self.SAVED['items'], **{item: 0}))
                v, line = judge(self.run_blessed(saved=saved))
                self.assertIn('(stage start', line)
                self.assertIn(item, line)

    def test_a_purse_under_the_donations_and_the_prongs_stops_at_the_start(self):
        # the start's floor is what the rung pays (272 + 6 + 4 x 35 = 418): a purse one under it never reaches a pillar
        # whose script would answer "You do not have enough gold to make a donation."
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=417))
        lines = self.run_blessed(saved=saved)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage start', line)
        self.assertIn('gold_001 >= 418', line)
        self.assertFalse([x for x in lines if x.startswith('Event: Message box (by script shrine')])

    def test_the_stage_judges_name_what_they_lack(self):
        st = ql.Stage('aralor', 'x', 1)
        spec = ql.pillar_stages(('aralor',))[0]
        v = ql.Verdict(ql.QUESTS[BLESSED], {'stages': [], 'refused': None, 'failure': None, 'done': None})
        v.stage_bless(spec, st, None)
        self.assertIn('no completed assert map %s' % TEMPLE, v.fail[2])
        rv = ql.Verdict(ql.QUESTS[BLESSED], {'stages': [], 'refused': None, 'failure': None, 'done': None})
        rv.stage_repair({'tool': 'repair_prongs'}, ql.Stage('repair', 'x', 1), None)
        self.assertIn('no start line of dbg inventory repair', rv.fail[2])

    def test_the_rung_is_named_in_the_chart_on_the_way_to_the_citadels(self):
        row = [r for r in ql.CHART if r['id'] == 'citadels'][0]
        self.assertEqual([c['rungs'] for c in row['checks'] if c['id'] == 'blessings'], [(BLESSED,)])


# rung 76's places (Morrowind.esm): the Temple's door into the Tower of Dawn (271126; to -1278.7 1020.1 221.6 there, the
# room's place over 4), the Tower of Dawn's door out below the gate (270858; to 21771.6 38791.5 1321.8, cell 2,4); the
# gate's switches (ex_gg_gateswitch_01 296005 at the south, its script GG_OpenGate1; ex_gg_gateswitch_02 437731 inside, by
# the passage's east wall, GG_OpenGate2), the Ghostgate Shrine (295108, cell 2,5). An exterior place is the global over 4
# less its map's origin (the cell's centre over 4: 5120 9216 for cell 2,4, 5120 11264 for 2,5).
TOWER_OUT, TEMPLE_TO_DAWN, SOUTH_SWITCH, INNER_SWITCH = 270858, 271126, 296005, 437731
SHRINE = ql.SHRINE_GHOSTGATE
PLACES[TEMPLE_TO_DAWN] = ('door', 'in_velothismall_ndoor_01', TEMPLE, None, None, '128 16 -128', None)
BEHIND[TEMPLE_TO_DAWN] = (TOWER_OF_DAWN, 'map %s, Interior, cell "Ghostgate, Tower of Dawn", local -320 255 55, facing E'
                          % TOWER_OF_DAWN)
PLACES[TOWER_OUT] = ('door', 'in_velothismall_ndoor_01', TOWER_OF_DAWN, None, None, '-16 -32 -32', None)
BEHIND[TOWER_OUT] = ('vf1184', 'map vf1184, Exterior, cell 2,4 (Ashlands Region), local 323 482 330, global 21772 38792 '
                               '1322, facing S')
PLACES[SOUTH_SWITCH] = ('activator', 'ex_gg_gateswitch_01', 'vf1184', '2,4', 'Ashlands Region', '64 488 332',
                        '20736 38817 1326')
PLACES[INNER_SWITCH] = ('activator', 'ex_gg_gateswitch_02', 'vf1184', '2,4', 'Ashlands Region', '92 742 338',
                        '20849 39832 1352')
PLACES[SHRINE] = ('activator', 'furn_shrine_vivec_cure_03', 'vf1185', '2,5', 'Red Mountain Region', '990 62 1144',
                  '24439 45303 4575')
# the passage of the gate building (ex_gg_01, reference 248212, at 20736 40064 2048, no rotation) in its original's own
# collision (Ex_GG_01.nif's RootCollisionNode, rays at the height of a walker): open from x 20588 to 20874 between y
# 39100 and 41000; the portcullises across it at y 39380 (248226) and 40737 (248225); the player's box half as wide as
# hull 1's (MINS -7.32 map units: 29 original units)
PASSAGE_X, PASSAGE_Y, PORTCULLIS_Y, HALF_WIDTH = (20588, 20874), (39100, 41000), (39380, 40737), 29
# leg 4's end, out north of the gate building on the land that rises to the mountain (map vf1185, Exterior, cell 2,5, Red
# Mountain Region, local 92 -941.5 339): its Z is the ground the build stands the player on there, the land at 1356 on
# the v0.0.76-dev2 build's collision (ws8/build/2026_12_23_v0.0.76-dev2_full-v0.0.76-dev2-try2_84e7854: chunk 7,3,
# upright 0.94, the only floor of its column; tools/road_point_check.py); the master's land record there is 1312
# (Morrowind.esm LAND of cell 2,5). Until v0.0.76 it was 1316, typed off the original's land: 40 under the build's
# ground, where the engine's surface probe finds another floor and never counts it reached
# (MACRO-ROAD-POINT-UNDER-LAND-GHOSTGATE-76; tests/test_road_point_world.py GatepassLegFour judges it on a build)
GATEPASS_POINTS = ((20816, 38960, 1258), (20736, 39700, 1264), (20736, 40950, 1264), (20848, 41290, 1356))
LEG4_END_GROUND, LEG4_END_WAS = 1356, 1316
LEG4_END_MAP, LEG4_END_ORIGIN = 'vf1185', (5120, 11264, 0)   # cell 2,5's centre over 4: its map's origin
SHRINEROAD_POINTS = ((20752, 41424, 1414), (20976, 42160, 1776), (21008, 42544, 2010), (21456, 43024, 2468),
                     (21456, 43440, 2709), (21488, 43472, 2742), (22448, 43472, 3261), (23920, 44784, 4376),
                     (24304, 45168, 4573))
FENCE_STEPS = 386   # tools/macro_library.py expands rung 76 to that many steps (each until's body once)
GRACE = ('The Grace of Pride: Thank you for your pride, Lord Vivec. I shall not doubt myself, or my people, or my gods, '
         'and shall insist upon them, and my ancient rights.')
GEM_TEXT = 'Would you like to donate a Soul Gem and ask for a blessing?'

# where the Tower of Dawn's door sets the player down below the gate, as dbg mark spell prints a mark there
MARK_AT = ('vf1184', '21771.6 38791.5 1321.8, facing 0.0 tilt 0.0')


class FenceRun(BlessedRun):
    """BlessedRun from Ghostgate's Temple, the four blessings running from the save: the doors out by the Tower of
    Dawn, the gate's switches (the model's activator: lever moved), the road points of cells 2,4 and 2,5, and the
    Ghostgate Shrine: used, its script's box (Yes and No); Yes takes a Petty Soul Gem (Event: Item removed), says the
    Grace of Pride in a box without buttons, casts shrine_ghostgate_sp and sets TT_Ghostgate 100. SEALED: the passage
    closed as the build's hull closes it (GHOSTGATE-PASSAGE-SEALED-HULL-75: every walk into it stops blocked on ex_gg_01).
    STILL: the switches' uses move nothing (their done line says lever moved with no mover away from its start). DRY: the
    shrine's cast reads nothing on the player. The Scroll of Mark (aw_spellmark.c): cast with the attack key, the mark
    kept where the player stands and told by dbg mark spell; with dbg hud on the attack key casts nothing. UNKEPT: the
    scroll is spent and no mark is kept. MARKED: a mark the save already holds."""

    def __init__(self, sealed=False, still=False, dry=False, unkept=False, marked=False, **kw):
        super().__init__(**kw)
        self.sealed, self.still, self.dry, self.unkept = sealed, still, dry, unkept
        self.hud, self.kept_mark, self.barred = False, MARK_AT if marked else None, False
        self.active = {spell for sid, _, spell, _, _ in ql.PILLARS if sid in ql.FIGHT_PILLARS}

    def box_lines(self):
        if self.pbox and self.pbox[0] == 'gem':
            return DONATE_BUTTONS, ('Event: Message box (by script shrineGhostgate on reference %d; buttons 2: [Yes] [No]; '
                                    'at map vf1185; text: %s)' % (SHRINE, GEM_TEXT))
        return super().box_lines()

    def command(self, text, n):
        g = self.game
        if text in ('dbg hud on', 'dbg hud off'):
            self.hud = text.endswith('on')
            return []
        if text == '+attack' and self.hud:   # the attack key picks the thing in the crosshair (dbg hud)
            return []
        if text == 'dbg mark spell':   # aw_spellmark.c AW_SpellMarkReport
            at = self.kept_mark
            said = 'map %s outdoors, original %s; kept in the saved game.' % at if at else 'none.'
            return ["The game's mark (the Mark spell): " + said,
                    'Teleporting %s by the scripts. Since the start: 0 marks kept, 0 recalls, 0 refused, 0 recalls '
                    'without a mark, 0 on someone else, 0 not possible.' % ('disabled' if self.barred else 'allowed')]
        if text == 'dbg cast now' and self.selected == 'sc_mark' and g['items'].get('sc_mark', 0) >= 1:
            g['items']['sc_mark'] -= 1
            if not self.unkept:
                self.kept_mark = (g['map'],) + MARK_AT[1:]
            return ['Used %s (cast once): 1 effects, %d left.' % (SCROLLS['sc_mark'], g['items']['sc_mark'])]
        if text == 'dbg interact ref %d walk path' % SHRINE:
            g.update(map='vf1185', screen='messagebox', pointer=(160, 100))
            self.pbox = ('gem', SHRINE)
            return ['interact: start: activator furn_shrine_vivec_cure_03, reference %d, base, Exterior cell 2,5 at global '
                    '24439 45303 4575; by auto, over the path grid' % SHRINE, self.box_lines()[1],
                    'interact: done: message box: furn_shrine_vivec_cure_03 (reference %d); at %s; waypoint-assisted; '
                    'route straight' % (SHRINE, self.place(SHRINE))]
        m = re.match(r'^player->getitemcount (misc_soulgem_\w+)$', text)
        if m:
            return ['getitemcount %s -> %d' % (m.group(1), g['items'].get(m.group(1), 0))]
        if text == 'dbg pointer down' and self.pbox and self.pbox[0] == 'gem':
            k, label = self.under()
            out = ['Pointer injected press']
            if k is None:
                return out
            out.append('Event: Message box button (by script shrineGhostgate on reference %d; pressed %d of 2: [%s]; at '
                       'map vf1185)' % (SHRINE, k, label))
            self.pbox, g['screen'] = None, 'game'
            if k != 1:
                return out
            left = g['items'].get('misc_soulgem_petty', 0) - 1
            g['items']['misc_soulgem_petty'] = left
            g['journal']['TT_Ghostgate'] = 100
            if not self.dry:
                self.active.add('shrine_ghostgate_sp')
            return out + ['Event: Item removed (id: misc_soulgem_petty, count 1, now %d)' % left,
                          'Event: Message box notice (by script shrineGhostgate on reference %d; no buttons, a timed '
                          'notice; at map vf1185; text: %s)' % (SHRINE, GRACE),
                          'Event: Journal updated (id: TT_Ghostgate, index 100)']
        m = tql.POINT.match(text)
        if m and self.sealed and PASSAGE_Y[0] - 100 <= int(m.group(2)) <= PASSAGE_Y[1] + 100:
            out = super().command(text, n)
            return [out[0], 'goto: done: failed: blocked: point %s %s %s (the walk stood still against ex_gg_01, '
                            'reference 248212, after 186 units); at map vf1184, Exterior, cell 2,4 (Ashlands Region), '
                            'local 64 490 331, global 20736 38998 1323, facing N; waypoint-assisted; route straight'
                    % m.group(1, 2, 3)]
        out = super().command(text, n)
        if self.still and text.startswith('dbg interact ref ') and out and out[-1].startswith(
                'interact: done: lever moved: '):
            out[-1] = out[-1].replace('away from their start: 3, were 0', 'away from their start: 0, were 0')
        return out


class FenceTests(unittest.TestCase):
    """Rung 76 as a waypoint entry (quests/main/from_ghostgate_blessed_to_ghostfence): from the named save
    ghostgate_blessed in Ghostgate's Temple, out by the Tower of Dawn below the gate; the south switch used and the
    passage run under the first portcullis, the inner switch used and the passage run out under the second; road points
    up the mountain inside the Ghostfence to the Ghostgate Shrine, its blessing for a Petty Soul Gem; kept over
    ghostfence."""

    SAVED = {'map': TEMPLE,
             'journal': dict(BlessedTests.SAVED['journal'], C0_Act_C_Expo=1),
             'items': dict(BlessedTests.SAVED['items'], bk_red_mountain_map=1, repair_prongs=1, p_restore_health_s=7,
                           gold_001=saved_gold(GHOSTFENCE))}

    def run_fence(self, **kw):
        ladder_chain(GHOSTFENCE)   # the chain to rung 76, refused by name while an entry on it is missing
        return FenceRun(quest=GHOSTFENCE, total=FENCE_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    def texts(self):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (GHOSTFENCE + '.awdbg'))]

    def test_the_waypoint_starts_from_rung_75s_save(self):
        import macro_library as ml
        e = ml.Library(ROOT).get(GHOSTFENCE)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'ghostgate_blessed', 'from': BLESSED,
                                                'file': True})
        self.assertEqual(e['header']['saves'], ['ghostfence'])
        self.assertEqual((e['header']['kind'], e['header']['shortcuts']), ('waypoint-assisted', ['waypoint']))
        self.assertEqual(ladder_chain(GHOSTFENCE)[-2:], [BLESSED, GHOSTFENCE])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (GHOSTFENCE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        self.assertEqual([m for i, m in enumerate(marks) if not i or marks[i - 1] != m],
                         [s['id'] for s in ql.QUESTS[GHOSTFENCE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), FENCE_STEPS)
        texts = [t for _, t in steps]
        # nothing stands in for the player: no ride, no teleport, no Levitate, no item used; one window word, the
        # Mark's selection
        self.assertEqual(shortcuts(texts), ['dbg magic select sc_mark'])
        self.assertFalse([t for t in tql.without_walk_goodbyes(texts) if 'levitat' in t.lower().replace('p_levitation_s', '')
                          or t.startswith(('dbg fly', 'dbg travel', 'dbg tp', 'coc ', 'coe ', 'dbg inventory use',
                                           'dbg consume', 'dbg barter', 'dbg autodialogue', 'player->additem',
                                           'player->removeitem', 'set '))
                          or t.endswith((' fly', ' auto path', ' tp path'))])
        # no gold check: the rung pays a soul gem, no gold; the ledger carries rung 75's purse through
        self.assertFalse([t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)])
        self.assertEqual(dict(ledger(GHOSTFENCE))[GHOSTFENCE], [])
        self.assertEqual(saved_gold(GHOSTFENCE), saved_gold(BLESSED) - 418)
        self.assertNotIn(GHOSTFENCE, GOLD_FLOORS)
        for log in ('start', 'towerroad-leg1', 'towerroad-leg2', 'mark',
                    'gatepass-leg1', 'gatepass-leg2', 'gatepass-leg3',
                    'gatepass-leg4', 'shrineroad-leg1', 'shrine', 'fencekept'):
            self.assertIn('dbg logtofile r76-%s' % log, texts)

    def test_the_gate_is_passed_by_its_two_switches_and_the_doors_walked(self):
        texts = self.texts()
        way = [t for t in texts if t.startswith(('dbg goto ref ', 'dbg interact ref ', 'waitfor map '))]
        want = ['dbg goto ref %d walk path' % TEMPLE_TO_DAWN, 'dbg interact ref %d walk path' % TEMPLE_TO_DAWN,
                'waitfor map %s timeout 300' % TOWER_OF_DAWN,
                'dbg goto ref %d walk path' % TOWER_OUT, 'dbg interact ref %d walk path' % TOWER_OUT,
                'waitfor map vf1184 timeout 300',
                'dbg interact ref %d walk path' % SOUTH_SWITCH, 'dbg interact ref %d walk path' % INNER_SWITCH,
                'dbg interact ref %d walk path' % SHRINE]
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x], want)
        gate = [s for s in ql.QUESTS[GHOSTFENCE]['stages'] if s['id'] == 'gatepass'][0]
        self.assertEqual((gate['legs'], gate['levers']), (4, {1: SOUTH_SWITCH, 3: INNER_SWITCH}))
        # each switch's leg waits the portcullis's rise (3 s, GG_OpenGate1 and 2) and the next leg runs at once
        lever = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_lever_leg.awdbg')]
        self.assertEqual(lever[len(lever) - lever[::-1].index('end')], 'sleep 3')
        legs = [i for i, t in enumerate(texts) if t.startswith('echo ladder gatepass: leg ')]
        self.assertEqual([texts[i].split(',')[0] for i in legs],
                         ['echo ladder gatepass: leg %d of 4' % k for k in range(1, 5)])
        points = [tuple(int(v) for v in tql.POINT.match(t).group(1, 2, 3)) for t in texts[legs[0]:legs[-1] + 40]
                  if tql.POINT.match(t)][:4]
        self.assertEqual(tuple(points), GATEPASS_POINTS)
        self.assertTrue(all(t.endswith(' run path') for t in texts if t.startswith('dbg goto point ')))

    def test_the_passage_points_keep_inside_the_originals_passage(self):
        # the straight line between two points of a leg crosses each portcullis inside the passage, a box's half width
        # from its walls, and every point inside the passage stands within it
        lo, hi = PASSAGE_X[0] + HALF_WIDTH, PASSAGE_X[1] - HALF_WIDTH
        for (x0, y0, _), (x1, y1, _) in ((GATEPASS_POINTS[0], GATEPASS_POINTS[1]),
                                         (GATEPASS_POINTS[2], GATEPASS_POINTS[3])):
            for y in (PASSAGE_Y[0], PASSAGE_Y[1]) + PORTCULLIS_Y:
                if min(y0, y1) <= y <= max(y0, y1):
                    x = x0 + (x1 - x0) * (y - y0) / (y1 - y0)
                    self.assertTrue(lo <= x <= hi, (x0, y0, x1, y1, y, x))
        for x, y, _ in GATEPASS_POINTS:
            if PASSAGE_Y[0] <= y <= PASSAGE_Y[1]:
                self.assertTrue(lo <= x <= hi, (x, y))
        # leg 2 ends between the portcullises, before the inner switches; leg 4 out north of the gate building
        self.assertTrue(PORTCULLIS_Y[0] < GATEPASS_POINTS[1][1] < 39831.5)
        self.assertGreater(GATEPASS_POINTS[3][1], PASSAGE_Y[1])
        self.assertEqual(SHRINEROAD_POINTS[0][:2], (20752, 41424))
        x, y, _ = SHRINEROAD_POINTS[-1]
        self.assertLess(((x - 24438.9) ** 2 + (y - 45302.9) ** 2) ** 0.5, 200)

    def test_each_leg_end_and_switch_has_a_place_row_of_its_map(self):
        e = __import__('macro_library').Library(ROOT).get(GHOSTFENCE)
        rows = {p.get('object'): p for p in e['header']['place']}
        for name, (x, y, _) in (('gatepass leg 2 end', GATEPASS_POINTS[1]), ('gatepass leg 4 end', GATEPASS_POINTS[3]),
                                ('shrineroad leg 1 end', SHRINEROAD_POINTS[-1])):
            cell = '%d,%d' % (x // 8192, y // 8192)
            self.assertEqual((rows[name]['map'], rows[name]['cell']), (ROAD_MAPS[cell], cell))
        refs = {p.get('ref'): p for p in e['header']['place']}
        for ref in (SOUTH_SWITCH, INNER_SWITCH, 248212, 248225, 248226):
            self.assertEqual((refs[ref]['map'], refs[ref]['cell']), ('vf1184', '2,4'))
        self.assertEqual((refs[TOWER_OUT]['map'], refs[TEMPLE_TO_DAWN]['map']), (TOWER_OF_DAWN, TEMPLE))

    def test_leg_4_ends_on_its_ground_in_every_rung_that_walks_it(self):
        """MACRO-ROAD-POINT-UNDER-LAND-GHOSTGATE-76, without a build: leg 4's last road point and its place row in rung
        76, its fallback without the Mark and rung 80 are one point, on the build's ground there (LEG4_END_GROUND):
        within a step of it (AW_LR_STEP_HEIGHT, the most tools/road_point_check.py lets a point stand off its ground
        unlisted), never the 40 under it the point had until v0.0.76"""
        import macro_library as ml
        import road_point_check as rpc
        step = rpc.engine_numbers()['AW_LR_STEP_HEIGHT'] / rpc.SCALE
        lib = ml.Library(ROOT)
        for quest in (GHOSTFENCE, GHOSTFENCE_UNMARKED, FACILITY):
            raw = (ROOT / 'tests' / 'macros' / (quest + '.awdbg')).read_text(encoding='utf-8').split('\n')
            at = [i for i, t in enumerate(raw) if t.startswith('echo ladder gatepass: leg 4 of 4, ')]
            self.assertEqual(len(at), 1, quest)
            end = next(i for i in range(at[0] + 1, len(raw)) if raw[i].startswith('echo ladder '))
            calls = [tuple(int(v) for v in t.split()[2:5]) for t in raw[at[0]:end]
                     if t.startswith('call quests/main/seg_road_point ')]
            self.assertEqual(calls[-1], GATEPASS_POINTS[3], quest)
            rows = [p for p in lib.get(quest)['header']['place'] if p.get('object') == 'gatepass leg 4 end']
            self.assertEqual(len(rows), 1, quest)
            row = rows[0]
            self.assertEqual((row['map'], row['type'], row['game'], row['cell'], row['region']),
                             (LEG4_END_MAP, 'exterior', 'base', '2,5', 'Red Mountain Region'), quest)
            self.assertEqual(tuple(row['global']), GATEPASS_POINTS[3], quest)
            self.assertEqual(tuple(row['local']), tuple(g / 4 - o for g, o in zip(GATEPASS_POINTS[3], LEG4_END_ORIGIN)),
                             quest)
            z = calls[-1][2]
            self.assertLessEqual(abs(z - LEG4_END_GROUND), step, '%s: leg 4 ends %d %s its ground at %d' % (
                quest, abs(z - LEG4_END_GROUND), 'under' if z < LEG4_END_GROUND else 'over', LEG4_END_GROUND))
        self.assertGreater(LEG4_END_GROUND - LEG4_END_WAS, step)   # the old Z fails the same rule

    def test_the_start_reads_what_rung_75_kept(self):
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ghostgate_blessed.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_ghostgate_blessed.awdbg')]
        for line in [t for t in kept if t.startswith(('assert map ', 'assert journal ', 'assert bounty ',
                                                      'assert item '))]:
            self.assertIn(line, start)

    def test_the_rung_passes_through_the_gate_to_the_shrine(self):
        lines = self.run_fence()
        v, line = judge(lines)
        self.assertTrue(worded(line).startswith('QUEST RESULT PASS: steps 0 to 9 held; the road 7 legs, 7 without a '
                                                'teleport'), '\n'.join(v.lines()))
        self.assertIn('; blessings played: shrine (The Grace of Pride, 1 misc_soulgem_petty)', line)
        self.assertFalse(v.intervened)
        said = dict((s, d) for s, _, ok, d in v.report if ok)
        self.assertIn('leg 1 the switch %d used: interact: done: lever moved: ex_gg_gateswitch_01' % SOUTH_SWITCH,
                      said['gatepass'])
        self.assertIn('leg 3 the switch %d used: interact: done: lever moved: ex_gg_gateswitch_02' % INNER_SWITCH,
                      said['gatepass'])
        self.assertEqual(sum(1 for x in lines if x.startswith('Event: Item removed (id: misc_soulgem_petty, count 1,')), 1)
        self.assertIn('Event: Journal updated (id: TT_Ghostgate, index 100)', lines)
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/ghostfence.aws',
            'dbg loadgame: loading file saves/files/ghostfence.aws', 'Game restored: Hors.'])

    def test_the_mark_is_cast_with_the_hud_off_and_read_back(self):
        # MARK-RECALL-73: the mark read none before the cast and at Ghostgate after it, a still on each side
        texts = self.texts()
        at = texts.index('dbg logtofile r76-mark')
        part = texts[at:texts.index('dbg logtofile r76-gatepass-leg1')]
        press = part.index('+attack')
        self.assertEqual([t for t in part[:press] if t.startswith('dbg hud ')][-1], 'dbg hud off')
        self.assertEqual(part.count('dbg hud on'), part.count('dbg hud off'))
        self.assertEqual([t for t in part if t.startswith('dbg screenshot ')],
                         ['dbg screenshot mark-place', 'dbg screenshot marked'])
        reads = [i for i, t in enumerate(part) if t == 'dbg mark spell']
        self.assertEqual(len(reads), 2)
        self.assertTrue(reads[0] < press < reads[1])
        self.assertIn("The game's mark (the Mark spell): map vf1184 outdoors, original %s; kept in the saved game."
                      % MARK_AT[1], self.run_fence())

    def test_a_scroll_that_keeps_no_mark_or_an_older_mark_stops_at_the_mark_stage(self):
        for kw, said in (({'unkept': True}, 'map vf1184 outdoors, original '), ({'marked': True}, 'none')):
            with self.subTest(**kw):
                v, line = judge(self.run_fence(**kw))
                self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
                self.assertIn('(stage mark', line)
                self.assertIn(said, line)

    def test_the_fallback_without_the_mark_is_the_same_rung(self):
        texts = self.texts()
        a = texts.index([t for t in texts if t.startswith('echo ladder mark: ')][0])
        b = texts.index([t for t in texts if t.startswith('echo ladder gatepass: leg 1 of 4')][0])
        bare = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (GHOSTFENCE_UNMARKED + '.awdbg'))]
        self.assertEqual(bare, texts[:a] + texts[b:])
        self.assertEqual(shortcuts(bare), [])
        e = __import__('macro_library').Library(ROOT).get(GHOSTFENCE_UNMARKED)
        self.assertEqual((e['errors'], e['header']['saves']), ([], ['ghostfence']))
        self.assertEqual([s['id'] for s in ql.QUESTS[GHOSTFENCE_UNMARKED]['stages']],
                         [s['id'] for s in ql.QUESTS[GHOSTFENCE]['stages'] if s['id'] != 'mark'])
        self.assertEqual(ladder_chain(GHOSTFENCE_UNMARKED)[-2:], [BLESSED, GHOSTFENCE_UNMARKED])
        total = sum(1 for t in bare if not t.startswith('on '))
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], sc_mark=0))   # no scroll needed
        v, line = judge(FenceRun(quest=GHOSTFENCE_UNMARKED, total=total, saved=saved).log())
        self.assertTrue(worded(line).startswith('QUEST RESULT PASS: steps 0 to 9 held; the road 7 legs, 7 without a '
                                                'teleport'), '\n'.join(v.lines()))
        row = [r for r in ql.CHART if r['id'] == 'citadels'][0]
        self.assertIn(GHOSTFENCE_UNMARKED, [c['rungs'] for c in row['checks'] if c['id'] == 'onfoot'][0])

    def test_a_sealed_passage_stops_the_rung_at_the_gate(self):
        # GHOSTGATE-PASSAGE-SEALED-HULL-75: the build's hull closed across the passage stops the run under the first
        # portcullis, and the verdict names the leg; the shrine is never reached
        lines = self.run_fence(sealed=True)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage gatepass', line)
        self.assertIn('leg 2 of 4', line)
        self.assertIn('ex_gg_01, reference 248212', line)
        self.assertFalse([x for x in lines if 'shrineGhostgate' in x])

    def test_a_switch_that_moves_nothing_fails_its_leg(self):
        lines = self.run_fence(still=True)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage gatepass', line)
        self.assertIn('leg 1 of 4: the switch %d used, but nothing its script moves left its start' % SOUTH_SWITCH, line)

    def test_a_blessing_that_never_reads_active_fails_the_shrine(self):
        lines = self.run_fence(dry=True)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage shrine', line)

    def test_another_soul_gem_carried_stops_before_the_shrine(self):
        # the shrine's script has no else: Yes would take one gem of every kind carried; the segment asserts none
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], misc_soulgem_lesser=1))
        lines = self.run_fence(saved=saved)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage shrine', line)
        self.assertIn('misc_soulgem_lesser', line)
        self.assertFalse([x for x in lines if x.startswith('Event: Message box (by script shrineGhostgate')])

    def test_a_save_without_the_gem_or_the_map_stops_at_the_start(self):
        for item in ('misc_soulgem_petty', 'bk_red_mountain_map', 'wraithguard'):
            with self.subTest(item=item):
                saved = dict(self.SAVED, items=dict(self.SAVED['items'], **{item: 0}))
                v, line = judge(self.run_fence(saved=saved))
                self.assertIn('(stage start', line)
                self.assertIn(item, line)

    def test_the_shrine_judge_names_what_it_lacks(self):
        spec = [s for s in ql.QUESTS[GHOSTFENCE]['stages'] if s['id'] == 'shrine'][0]
        v = ql.Verdict(ql.QUESTS[GHOSTFENCE], {'stages': [], 'refused': None, 'failure': None, 'done': None})
        v.stage_bless(spec, ql.Stage('shrine', 'x', 1), None)
        self.assertIn('no completed assert map vf1185 (the shrine\'s place)', v.fail[2])

    def test_the_rung_is_named_in_the_chart_on_the_way_to_the_citadels(self):
        row = [r for r in ql.CHART if r['id'] == 'citadels'][0]
        self.assertEqual([c['rungs'] for c in row['checks'] if c['id'] == 'gate'], [(GHOSTFENCE,)])


# rung 77's places (Morrowind.esm; a room's place the master's over 4, an exterior's the global over 4 less its map's
# origin, the world directory's regions.awr of the dev11 build: vf0966 is cell -1,8): Citadel Vemynal's door
# (door_dwrv_load00 248708, cell 0,10) into the Outer Fortress (to 3.7 -43.4 84.1 there, facing S), the fortress's door
# down to the Hall of Torque (258178, to 7.9 -36.3 80.2, S), the hall's door back up (383967, to 0 -4544 -512 in the
# fortress, N), the fortress's door out (258177, to 3180.7 87848.0 9397.6 in cell 0,10, NW); Dagoth Vemyn in the hall
OUTER, TORQUE = ql.MAPS['vemynal outer'], ql.MAPS['vemynal torque']
CITADEL_IN, TORQUE_DOWN, TORQUE_UP, FORTRESS_OUT, VEMYN = 248708, 258178, 383967, 258177, ql.SUNDER_VEMYN
ROOMS[OUTER] = 'Vemynal, Outer Fortress'
ROOMS[TORQUE] = 'Vemynal, Hall of Torque'
ROAD_MAPS.update({'2,6': 'vf1186', '1,6': 'vf1111', '1,7': 'vf1112', '0,8': 'vf1041', '-1,8': 'vf0966',
                  '-1,9': 'vf0967', '-1,10': 'vf0968', '0,10': 'vf1043'})
PLACES[CITADEL_IN] = ('door', 'door_dwrv_load00', 'vf1043', '0,10', 'Red Mountain Region', '-171 405 2342',
                      '3412 87635 9370')
BEHIND[CITADEL_IN] = (OUTER, 'map %s, Interior, cell "Vemynal, Outer Fortress", local 1 -11 21, facing S' % OUTER)
PLACES[TORQUE_DOWN] = ('door', 'door_dwrv_load00', OUTER, None, None, '0 -1176 -120', None)
BEHIND[TORQUE_DOWN] = (TORQUE, 'map %s, Interior, cell "Vemynal, Hall of Torque", local 2 -9 20, facing S' % TORQUE)
PLACES[TORQUE_UP] = ('door', 'door_dwrv_load00', TORQUE, None, None, '0 24 24', None)
BEHIND[TORQUE_UP] = (OUTER, 'map %s, Interior, cell "Vemynal, Outer Fortress", local 0 -1136 -128, facing N' % OUTER)
PLACES[FORTRESS_OUT] = ('door', 'door_dwrv_load00', OUTER, None, None, '0 24 24', None)
BEHIND[FORTRESS_OUT] = ('vf1043', 'map vf1043, Exterior, cell 0,10 (Red Mountain Region), local -229 458 2349, global '
                                  '3181 87848 9398, facing NW')
PLACES[VEMYN] = ('creature', 'dagoth vemyn', TORQUE, None, None, '-59 -331 -75', None)
# the road to the citadel (tools/walk_route.py on the dev11 hull, 34 stretches): legs 1 to 12, their road points and
# ends (global X Y Z) and maps; leg 13 is the citadel's door
CITADELROAD_LEGS = 13
CITADELROAD_POINTS = (20, 19, 13, 20, 15, 20, 10, 20, 13, 17, 11, 11)
CITADELROAD_ENDS = ((20240, 49648, 6033), (18832, 51824, 7871), (11408, 57840, 8938), (7536, 66928, 10624),
                    (3728, 71536, 8195), (-1488, 72400, 7352), (-2640, 74672, 7243), (-3728, 74960, 6199),
                    (-4400, 81456, 2760), (-592, 87120, 6616), (2224, 88624, 8371), (3152, 87856, 9302))
CITADELROAD_MAPS = ('vf1186', 'vf1186', 'vf1112', 'vf1041', 'vf1041', 'vf0966', 'vf0967', 'vf0967', 'vf0967', 'vf0968',
                    'vf1043', 'vf1043')
# the ways down what the walk does not go up (walk_route --descend 300): (leg, units down, the point above, the point
# below); the band between the two valleys is leg 8's two (about -3000 74700, cell -1,9)
DESCENTS = ((6, 35, (-496, 71664, 7679), (-560, 71728, 7644)), (8, 282, (-2896, 74416, 6899), (-3120, 74416, 6617)),
            (8, 218, (-3216, 74640, 6602), (-3376, 74800, 6384)))
FALL_DAMAGE_MIN = 400   # Morrowind.esm GMST fFallDamageDistanceMin: a drop under it does not hurt
SUNDER_STEPS = 2560     # tools/macro_library.py expands rung 77 to that many steps (each until's body once)
HALL_GUARD = 383961     # Dagoth Felmis, one of the four in the Hall of Torque who attack on sight
SUNDER_WEIGHTS = {'sunder': 40, 'wraithguard': 15, 'amulet of 6th house': 1, 'artifact_amulet of heartheal': 5}


class SunderRun(FenceRun):
    """FenceRun from beside the Ghostgate Shrine, the shrine's blessing running from the save: the road points of the
    cells to Citadel Vemynal, its doors (PLACES, BEHIND) and Dagoth Vemyn in the Hall of Torque, who attacks once
    walked to; dbg fightallhostiles in the hall fights the one in front: Vemyn after ROUNDS fights (the hall's others
    before him; never with ROUNDS 0), read dead then; his body searched for Sunder (dbg npcloot), whose script writes
    C0_Act_C 15 (UNWRITTEN: the index read but its Event line never printed). BAND: the road point below the band's first
    slide (leg 8) is never reached, the walk stopped at its top. BARE: things not on his body. KILLER: who killed him
    (quest_ladder_data.died: 'player', or 'other' for another hand)."""

    def __init__(self, rounds=1, band=False, unwritten=False, bare=(), killer='player', **kw):
        super().__init__(**kw)
        self.bare, self.killer = bare, killer
        self.rounds, self.band, self.unwritten, self.dead = rounds, band, unwritten, False
        self.active.add('shrine_ghostgate_sp')

    def command(self, text, n):
        g = self.game
        m = tql.POINT.match(text)
        if m and self.band and tuple(int(v) for v in m.group(1, 2, 3)) == DESCENTS[1][3]:
            out = super().command(text, n)
            x, y, z = DESCENTS[1][2]
            return [out[0], 'goto: done: failed: blocked: point %s %s %s (the walk stood still against the slope '
                            'after 12 units); at map vf0967, Exterior, cell -1,9 (Red Mountain Region), local %.0f %.0f '
                            '%.0f, global %d %d %d, facing W; waypoint-assisted; route straight'
                    % (*m.group(1, 2, 3), x / 4 + 1024, y / 4 - 19456, z / 4, x, y, z)]
        if text.startswith('dbg goto ref %d ' % VEMYN):
            out = super().command(text, n)
            g['hostile'] = not self.dead     # the ash vampire attacks on sight (Fight 90)
            return out
        if text.startswith('dbg fightallhostiles') and g['map'] == TORQUE and g.get('hostile'):
            g['hostile'] = False
            self.rounds -= 1
            if self.rounds:
                return ['dbg fightallhostiles: enemy 1: Dagoth Felmis (reference %d, creature), 260 units away'
                        % HALL_GUARD,
                        'dbg fightallhostiles: OK: all enemies down after 70.0 s: 1 enemy, 1 killed, 0 failed: 40 '
                        'swings, 26 hits, 14 misses, 300 health dealt, 90 taken, 3 blocked, 2 heals; once']
            self.dead = True
            return ['dbg fightallhostiles: enemy 1: Dagoth Vemyn (reference %d, creature), 300 units away' % VEMYN] + \
                died('dagoth vemyn', VEMYN, self.killer) + [
                'dbg fightallhostiles: OK: all enemies down after 140.0 s: 1 enemy, 1 killed, 0 failed: 90 swings, 60 '
                'hits, 30 misses, 900 health dealt, 260 taken, 6 blocked, 6 heals; once']
        if text == 'dbg pos' and g['map'] == TORQUE:
            return ['dbg pos: map %s, Interior, local -60 -300 -75, facing S 180 P:0' % TORQUE]
        if text == 'dbg inventory kinds':   # what rung 77 carries away beside the older pieces, at the record weights
            out = super().command(text, n)
            more = sum(w * g['items'].get(i, 0) for i, w in SUNDER_WEIGHTS.items())
            return [re.sub(r'load ([0-9.]+)$', lambda m: 'load %.2f' % (float(m.group(1)) + more), out[0])]
        if text == 'dbg npcloot %d sunder "amulet of 6th house" "artifact_amulet of heartheal"' % VEMYN:
            first = 'dbg npcloot: Dagoth Vemyn (reference %d, dagoth vemyn), 40 units away; the limit 60 s' % VEMYN
            at = 'dbg npcloot: at map %s, Interior, cell "Vemynal, Hall of Torque", local -60 -320 -75, facing S 180 ' \
                 'P:30; Dagoth Vemyn at -59 -331 -75' % TORQUE
            got = [i for i in ('sunder', 'amulet of 6th house', 'artifact_amulet of heartheal') if i not in self.bare]
            g['items'].update((i, 1) for i in got)
            g['journal']['C0_Act_C'] = 15
            return [first, 'dbg npcloot: Dagoth Vemyn\'s body is open: %d items (%d kinds)' % ((len(got) + 1,) * 2),
                    *('Event: Item added (id: %s, count 1, now 1)' % i for i in got),
                    'dbg npcloot: Dagoth Vemyn\'s body keeps 1 items',
                    'dbg npcloot: OK: Dagoth Vemyn (reference %d) looted after 6.0 s: 0 swings, 0 hits, 0 misses, 0 '
                    'health dealt, 0 taken, 0 blocked, 0 heals; looted %d items (%d kinds); normal play'
                    % (VEMYN, len(got), len(got)), at] + (
                [] if self.unwritten else ['Event: Journal updated (id: C0_Act_C, index 15)'])
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' timeout [0-9.]+$', '', cond)
        if c in ('dead "dagoth vemyn"', 'alive "dagoth vemyn"'):
            seen = 'dagoth vemyn: %s' % ('dead (dead count 1)' if self.dead else 'alive (dead count 0)')
            return self.dead == c.startswith('dead '), seen
        return super().condition(cond, out)


class SunderTests(unittest.TestCase):
    """Rung 77 as a waypoint entry (quests/main/from_ghostfence_to_sunder): from the named save ghostfence beside the
    Ghostgate Shrine, twelve legs of road points to Citadel Vemynal (down the steep band between the two valleys one
    way, each slide named), its door into the Outer Fortress, the fortress's door down to the Hall of Torque, Dagoth
    Vemyn fought to his death and Sunder taken from his body, back up and out to the citadel's front; kept over
    sunder."""

    SAVED = {'map': 'vf1185',
             'journal': dict(FenceTests.SAVED['journal'], TT_Ghostgate=100),
             'items': dict(FenceTests.SAVED['items'], misc_soulgem_petty=0, gold_001=saved_gold(SUNDER))}

    def run_sunder(self, **kw):
        ladder_chain(SUNDER)   # the chain to rung 77, refused by name while an entry on it is missing
        return SunderRun(quest=SUNDER, total=SUNDER_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    def texts(self):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (SUNDER + '.awdbg'))]

    def test_the_waypoint_starts_from_rung_76s_save(self):
        import macro_library as ml
        e = ml.Library(ROOT).get(SUNDER)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'ghostfence', 'from': GHOSTFENCE,
                                                'file': True})
        self.assertEqual(e['header']['saves'], ['sunder'])
        self.assertEqual((e['header']['kind'], e['header']['shortcuts']), ('waypoint-assisted', ['waypoint']))
        self.assertEqual(ladder_chain(SUNDER)[-2:], [GHOSTFENCE, SUNDER])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (SUNDER + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        self.assertEqual([m for i, m in enumerate(marks) if not i or marks[i - 1] != m],
                         [s['id'] for s in ql.QUESTS[SUNDER]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), SUNDER_STEPS)
        texts = [t for _, t in steps]
        # nothing stands in for the player: no ride, no teleport, no Levitate, no item used, no window word
        self.assertEqual(shortcuts(texts), [])
        self.assertFalse([t for t in tql.without_walk_goodbyes(texts) if 'levitat' in t.lower().replace('p_levitation_s', '')
                          or t.startswith(('dbg fly', 'dbg travel', 'dbg tp', 'coc ', 'coe ', 'dbg inventory use',
                                           'dbg consume', 'dbg barter', 'dbg autodialogue', 'player->additem',
                                           'player->removeitem', 'set ', 'dbg equip'))
                          or t.endswith((' fly', ' auto path', ' tp path'))])
        # no gold check: the rung buys nothing; the ledger carries rung 76's purse through
        self.assertFalse([t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)])
        self.assertEqual(dict(ledger(SUNDER))[SUNDER], [])
        self.assertEqual(saved_gold(SUNDER), saved_gold(GHOSTFENCE))
        self.assertNotIn(SUNDER, GOLD_FLOORS)
        for log in (['start'] + ['citadelroad-leg%d' % k for k in range(1, CITADELROAD_LEGS + 1)] +
                    ['torqueroad-leg1', 'vemyn', 'fortressout-leg1', 'fortressout-leg2', 'sunderkept']):
            self.assertIn('dbg logtofile r77-%s' % log, texts)

    def test_too_few_potions_stop_the_rung_at_its_start_with_the_count(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: up to v0.0.75's f8086643d a run without Restore Health walked the whole
        # road to a fight the damage model gives it 0 to 4 of 100
        for left in (0, 5):
            with self.subTest(left=left):
                lines = self.run_sunder(saved=dict(self.SAVED, items=dict(self.SAVED['items'],
                                                                        p_restore_health_s=left)))
                v, line = judge(lines)
                self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
                self.assertIn('0 the start state (stage start)', line)
                self.assertIn('assert item p_restore_health_s >= 6', line)
                self.assertIn('%d carried' % left, line)
                self.assertIn('getitemcount p_restore_health_s -> %d' % left, lines)
                self.assertFalse([x for x in lines if x.startswith('goto: start')])

    def test_the_check_asks_no_more_than_rung_75_buys(self):
        texts = self.texts()
        found = (re.match(r'^assert item p_restore_health_s >= (\d+)$', t) for t in texts)
        asked = [int(m.group(1)) for m in found if m]
        bought = sum(dict(s['wares']).get('p_restore_health_s', 0) for s in ql.QUESTS[BLESSED]['stages']
                     if s['kind'] == 'buy')
        self.assertEqual((asked, bought), ([6], 7))
        # read again at Vemyn, after the road's fights, before the first blow
        at = texts.index('dbg logtofile r77-vemyn')
        read = [i for i, t in enumerate(texts) if t == 'player->getitemcount p_restore_health_s']
        fight = next(i for i, t in enumerate(texts) if i > at and t.startswith('dbg fightallhostiles'))
        self.assertEqual(len(read), 2)
        self.assertTrue(at < read[1] < fight)

    def test_the_road_is_twelve_legs_of_road_points_then_the_citadels_door(self):
        texts = self.texts()
        legs = [i for i, t in enumerate(texts) if t.startswith('echo ladder citadelroad: leg ')]
        self.assertEqual([texts[i].split(',')[0] for i in legs],
                         ['echo ladder citadelroad: leg %d of %d' % (k, CITADELROAD_LEGS)
                          for k in range(1, CITADELROAD_LEGS + 1)])
        counts, ends = [], []
        for a, b in zip(legs[:-1], legs[1:]):
            points = [tuple(int(v) for v in tql.POINT.match(t).group(1, 2, 3)) for t in texts[a:b]
                      if t.startswith('dbg goto point ')]
            self.assertTrue(all(t.endswith(' run path') for t in texts[a:b] if t.startswith('dbg goto point ')))
            self.assertFalse([t for t in texts[a:b] if t.startswith(('dbg goto ref ', 'dbg interact '))])
            counts.append(len(points))
            ends.append(points[-1])
        self.assertEqual(tuple(counts), CITADELROAD_POINTS)
        self.assertEqual(tuple(ends), CITADELROAD_ENDS)
        for t in texts:
            m = tql.POINT.match(t)
            if m:
                self.assertIn('%d,%d' % (int(m.group(1)) // 8192, int(m.group(2)) // 8192), ROAD_MAPS, t)
        # the last point beside the citadel's door, at the place its door out sets the player down (3180.7 87848.0)
        x, y, _ = CITADELROAD_ENDS[-1]
        self.assertLess(((x - 3180.7) ** 2 + (y - 87848.0) ** 2) ** 0.5, 64)
        way = [t for t in texts[legs[-1]:] if t.startswith(('dbg goto ref ', 'dbg interact ref ', 'waitfor map '))]
        want = ['dbg goto ref %d walk path' % CITADEL_IN, 'dbg interact ref %d walk path' % CITADEL_IN,
                'waitfor map %s timeout 300' % OUTER,
                'dbg goto ref %d walk path' % TORQUE_DOWN, 'dbg interact ref %d walk path' % TORQUE_DOWN,
                'waitfor map %s timeout 300' % TORQUE,
                'dbg goto ref %d walk path' % VEMYN,
                'dbg goto ref %d walk path' % TORQUE_UP, 'dbg interact ref %d walk path' % TORQUE_UP,
                'waitfor map %s timeout 300' % OUTER,
                'dbg goto ref %d walk path' % FORTRESS_OUT, 'dbg interact ref %d walk path' % FORTRESS_OUT,
                'waitfor map vf1043 timeout 300']
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x], want)
        road = [s for s in ql.QUESTS[SUNDER]['stages'] if s['kind'] == 'road']
        self.assertEqual([(s['id'], s['legs'], s.get('walk_from')) for s in road],
                         [('citadelroad', CITADELROAD_LEGS, 1), ('torqueroad', 1, 1), ('fortressout', 2, 1)])

    def test_each_slide_down_is_named_above_its_point_and_under_the_fall_line(self):
        # the macro's DESCENT comment over the point below each slide (the planner's words: units down, from, to);
        # each under the 400 units the game's fall damage starts at and within the --descend 300 it was planned with
        raw = (ROOT / 'tests' / 'macros' / (SUNDER + '.awdbg')).read_text(encoding='utf-8').split('\n')
        leg, found = 0, []
        for i, t in enumerate(raw):
            m = re.match(r'^echo ladder citadelroad: leg (\d+) of ', t)
            if m:
                leg = int(m.group(1))
            said = t + ' ' + raw[i + 1][2:] if t.startswith('# DESCENT ') and raw[i + 1].startswith('# ') else t
            m = re.match(r'^# DESCENT (\d+) units down over \d+ units, (?:slid down \d+ lattice cells of ground too '
                         r'steep to stand on|dropped off a ledge), from (-?\d+) (-?\d+) (-?\d+) to ', said)
            if m:
                down = [x for x in raw[i:] if x.startswith('call quests/main/seg_road_point ')][0]
                above = [x for x in raw[:i] if x.startswith('call quests/main/seg_road_point ')][-1]
                found.append((leg, int(m.group(1)), tuple(int(v) for v in above.split()[2:5]),
                              tuple(int(v) for v in down.split()[2:5])))
                self.assertEqual(tuple(int(v) for v in m.group(2, 3, 4)), found[-1][2])
                self.assertIn('not walked up, so the way is one way', ' '.join(raw[i:i + 2]))
        self.assertEqual(tuple(found), DESCENTS)
        for _, units, (_, _, z0), (_, _, z1) in found:
            self.assertEqual(z0 - z1, units)
            self.assertLessEqual(units, 300)
            self.assertLess(units, FALL_DAMAGE_MIN)
        # the band between the two valleys is leg 8 alone, so a walk that does not go down it fails there by name
        self.assertEqual(sorted({lg for lg, units, _, _ in found if units > 100}), [8])

    def test_each_leg_end_and_door_has_a_place_row_of_its_map(self):
        e = __import__('macro_library').Library(ROOT).get(SUNDER)
        rows = {p.get('object'): p for p in e['header']['place']}
        for k, ((x, y, _), mp) in enumerate(zip(CITADELROAD_ENDS, CITADELROAD_MAPS), 1):
            row = rows['citadelroad leg %d end' % k]
            cell = '%d,%d' % (x // 8192, y // 8192)
            self.assertEqual((row['map'], row['cell']), (mp, cell))
            self.assertEqual(ROAD_MAPS[cell], mp)
        refs = {p.get('ref'): p for p in e['header']['place']}
        self.assertEqual((refs[CITADEL_IN]['map'], refs[CITADEL_IN]['cell']), ('vf1043', '0,10'))
        for ref, room in ((TORQUE_DOWN, OUTER), (FORTRESS_OUT, OUTER), (TORQUE_UP, TORQUE), (VEMYN, TORQUE)):
            self.assertEqual(refs[ref]['map'], room)

    def test_the_start_reads_what_rung_76_kept(self):
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ghostfence.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_ghostfence.awdbg')]
        for line in [t for t in kept if t.startswith(('assert map ', 'assert journal ', 'assert bounty ',
                                                      'assert item '))]:
            self.assertIn(line, start)
        self.assertIn('assert item sunder = 0', start)

    def test_the_rung_passes_on_foot_to_vemynal_and_takes_sunder(self):
        lines = self.run_sunder()
        v, line = judge(lines)
        self.assertEqual(worded(line).split(';')[:2], ['QUEST RESULT PASS: steps 0 to 9 held',
                                                       ' the road 16 legs, 16 without a teleport'],
                         '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        said = dict((s, d) for s, _, ok, d in v.report if ok)
        self.assertIn('fought dagoth vemyn (reference %d); all 1 read dead' % VEMYN, said['vemyn'])
        self.assertIn('C0_Act_C 15 written', said['vemyn'])
        self.assertEqual(sum(1 for x in lines if x.startswith('Event: Item added (id: sunder, count 1,')), 1)
        self.assertTrue([x for x in lines if x.startswith('interact: done: door used: door_dwrv_load00 '
                                                          '(reference %d)' % CITADEL_IN)])
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/sunder.aws',
            'dbg loadgame: loading file saves/files/sunder.aws', 'Game restored: Hors.'])

    def test_the_halls_others_hold_the_first_walk_and_vemyn_is_fought_on_the_second(self):
        lines = self.run_sunder(rounds=2)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), '\n'.join(v.lines()))
        fought = [x for x in lines if x.startswith('dbg fightallhostiles: enemy 1: ')]
        self.assertEqual([x.split(' (')[0][31:] for x in fought], ['Dagoth Felmis', 'Dagoth Vemyn'])
        self.assertEqual(sum(1 for x in lines if x.startswith('goto: start: ') and str(VEMYN) in x), 2)

    def test_vemyn_left_alive_fails_the_vemyn_stage(self):
        lines = self.run_sunder(rounds=99)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage vemyn', line)
        self.assertIn('waitfor dead "dagoth vemyn"', line)
        self.assertFalse([x for x in lines if x.startswith('dbg npcloot: OK: ')])

    def test_sunder_taken_without_its_journal_line_fails_the_vemyn_stage(self):
        # the index the chart counts is one the verdict saw written: C0_Act_C read at 15 with no Event line fails
        lines = self.run_sunder(unwritten=True)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage vemyn', line)
        self.assertIn('no line for C0_Act_C 15 (Event: Journal updated)', line)

    def test_vemyn_dead_by_another_hand_fails_the_vemyn_stage(self):
        # QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: his death needs the engine's line of the player's own kill of him (dbg
        # events death), by his reference; up to v0.0.76-dev4 the dead read alone passed it
        lines = self.run_sunder(killer='other')
        self.assertIn('Event: Death (id: dagoth vemyn, reference %d)' % VEMYN, lines)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage vemyn, outside the ladder): dead, but not by the '
                                        'player\'s own blow, shot or spell'), '\n'.join(v.lines()))
        self.assertIn('for dagoth vemyn %d' % VEMYN, line)

    def test_a_walk_stopped_at_the_band_fails_leg_8_by_name(self):
        lines = self.run_sunder(band=True)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage citadelroad', line)
        self.assertIn('leg 8 of 13', line)
        self.assertFalse([x for x in lines if x.startswith('interact: start: ') and str(CITADEL_IN) in x])

    def test_a_save_without_wraithguard_or_the_map_stops_at_the_start(self):
        for items in ({'wraithguard': 0}, {'bk_red_mountain_map': 0}, {'sunder': 1}):
            with self.subTest(items=items):
                saved = dict(self.SAVED, items=dict(self.SAVED['items'], **items))
                v, line = judge(self.run_sunder(saved=saved))
                self.assertIn('(stage start', line)
                self.assertIn(list(items)[0], line)

    def test_vemyns_two_amulets_are_taken_with_sunder(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: up to v0.0.75's eeaba952f only Sunder was taken from him
        for item in ('amulet of 6th house', 'artifact_amulet of heartheal'):
            with self.subTest(item=item):
                self.assertTrue([x for x in self.run_sunder()
                                 if x.startswith('Event: Item added (id: %s, count 1,' % item)])
                lines = self.run_sunder(bare=(item,))
                v, line = judge(lines)
                self.assertIn('(stage vemyn', line, '\n'.join(v.lines()))
                self.assertIn(item, line)

    def test_a_load_over_the_limit_fails_the_kept_stage_by_name(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: Sunder's 40 is the first heavy thing taken since rung 67
        load = tqh.dren_load(self.SAVED['items']) + sum(SUNDER_WEIGHTS.values())
        v, line = judge(self.run_sunder())
        self.assertEqual(v.loads, [('sunderkept', round(load, 2), 60)])
        weak = int(load // 5)
        self.assertLess(5 * weak, load)
        v, line = judge(self.run_sunder(strength=weak))
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage sunderkept', line)
        self.assertIn('the load %.2f over the capacity %d (Strength %d x 5)' % (load, 5 * weak, weak), line)
        self.assertIn('sunder (40)', line)

    def test_the_rung_sets_sunder_s_index_in_the_chart(self):
        import macro_library as ml
        self.assertEqual(ml.chart_cover(ql)[SUNDER], {('c0_act_c', 15)})
        row = [r for r in ql.CHART if r['id'] == 'citadels'][0]
        self.assertIn(15, dict(row['journals'])['C0_Act_C'])


# rung 78's places (Morrowind.esm; a room's place the master's over 4, no Odrosal room moved toward the origin; an
# exterior's the global over 4 less its map's origin, the world directory's regions.awr of the dev11 build): Citadel
# Odrosal's door (door_dwrv_load00 243962, cell 3,7) into its Dwemer Training Academy (to 0 0 64 there, turned 182:
# facing S); the Academy's locked inner door (door_dwrv_inner00 258032, a hinged door, not a load door, at -256 -336 128,
# lock 20; its twin 258031 stays shut); the Academy's door up into the Tower (door_dwrv_loadup00 258078, to 50.6 46.6
# 209.9, turned 222: SW); Keening where it lies in the Tower (261876); the Tower's door back down (door_dwrv_loaddown00
# 261874, to -1109.9 -452.3 -111.7 in the Academy, turned 92: E); the Academy's door out (257997, to 26313.5 60728.1
# 11270.5 in cell 3,7, turned 180: S); Ghostgate's north switch (ex_gg_gateswitch_02 296004, GG_OpenGate2, the second
# portcullis, cell 2,5) and the switch between the portcullises (ex_gg_gateswitch_01 296007, GG_OpenGate1, the first);
# the Dwemer Cuirass on its table in the Academy (258067), on the Tower door's side of the inner door, owned by no one
ACADEMY, ODROS_TOWER = ql.MAPS['odrosal academy'], ql.MAPS['odrosal tower']
ODROSAL_IN, ODROS_DOOR, TOWER_UP, KEENING_REF, TOWER_DOWN, ACADEMY_OUT = 243962, 258032, 258078, 261876, 261874, 257997
NORTH_SWITCH, MIDDLE_SWITCH = 296004, 296007
CUIRASS_REF = ql.CUIRASS_REF
ROOMS[ACADEMY] = 'Odrosal, Dwemer Training Academy'
ROOMS[ODROS_TOWER] = 'Odrosal, Tower'
# the open world's maps of the cells rung 78's road crosses (regions.awr of the dev11 build); the cells rung 77 and 76
# already name keep their rows (the same maps)
KEENING_MAPS = {'1,10': 'vf1115', '1,9': 'vf1114', '2,10': 'vf1190', '2,9': 'vf1189', '2,7': 'vf1187', '3,10': 'vf1267',
                '3,11': 'vf1268', '3,7': 'vf1264', '4,11': 'vf1345', '4,7': 'vf1341', '4,8': 'vf1342', '5,10': 'vf1406',
                '5,11': 'vf1407', '5,8': 'vf1404', '5,9': 'vf1405'}
assert not {c for c in KEENING_MAPS if c in ROAD_MAPS and ROAD_MAPS[c] != KEENING_MAPS[c]}
ROAD_MAPS.update(KEENING_MAPS)
PLACES[ODROSAL_IN] = ('door', 'door_dwrv_load00', 'vf1264', '3,7', 'Red Mountain Region', '-593 -124 2817',
                      '26300 60943 11268')
BEHIND[ODROSAL_IN] = (ACADEMY, 'map %s, Interior, cell "Odrosal, Dwemer Training Academy", local 0 0 16, facing S'
                      % ACADEMY)
PLACES[ODROS_DOOR] = ('door', 'door_dwrv_inner00', ACADEMY, None, None, '-64 -84 32', None)
PLACES[TOWER_UP] = ('door', 'door_dwrv_loadup00', ACADEMY, None, None, '-288 -112 16', None)
BEHIND[TOWER_UP] = (ODROS_TOWER, 'map %s, Interior, cell "Odrosal, Tower", local 13 12 52, facing SW' % ODROS_TOWER)
PLACES[KEENING_REF] = ('item', 'keening', ODROS_TOWER, None, None, '-41 -42 48', None)
PLACES[CUIRASS_REF] = ('item', 'dwemer_cuirass', ACADEMY, None, None, '-176 -13 -34', None)
PLACES[TOWER_DOWN] = ('door', 'door_dwrv_loaddown00', ODROS_TOWER, None, None, '50 50 36', None)
BEHIND[TOWER_DOWN] = (ACADEMY, 'map %s, Interior, cell "Odrosal, Dwemer Training Academy", local -277 -113 -28, facing '
                               'E' % ACADEMY)
PLACES[ACADEMY_OUT] = ('door', 'door_dwrv_load00', ACADEMY, None, None, '0 32 24', None)
BEHIND[ACADEMY_OUT] = ('vf1264', 'map vf1264, Exterior, cell 3,7 (Red Mountain Region), local -590 -178 2818, global '
                                 '26314 60728 11271, facing S')
PLACES[NORTH_SWITCH] = ('activator', 'ex_gg_gateswitch_02', 'vf1185', '2,5', 'Red Mountain Region', '62 -954 342',
                        '20727 41239 1366')
PLACES[MIDDLE_SWITCH] = ('activator', 'ex_gg_gateswitch_01', 'vf1184', '2,4', 'Ashlands Region', '92 749 338',
                         '20848 39860 1352')
# Keening taken: its Event line, then its script's Journal C0_Act_C 10 as the engine prints an advance (aw_events.c
# on_journal: the notice first, then the update; the entry's own text line is left out of the model, the verdict reads
# the index and the notice)
USES[KEENING_REF] = ['Event: Item added (id: keening, count 1, now 1)',
                     'Event: Journal notice (text: Your journal has been updated., shown)',
                     'Event: Journal updated (id: C0_Act_C, index 10)']
USES[CUIRASS_REF] = ['Event: Item added (id: dwemer_cuirass, count 1, now 1)']
# the road to Odrosal (tools/walk_route.py on the dev11 hull, 69 stretches): legs 1 to 15, their road points and ends
ODROSALROAD_LEGS = 17
ODROSALROAD_POINTS = (17, 14, 18, 8, 8, 9, 11, 13, 19, 18, 17, 18, 15, 16, 16)
ODROSALROAD_ENDS = ((7888, 88656, 10772), (10192, 83024, 11396), (13616, 78256, 14454), (18352, 79568, 14952),
                    (20144, 80432, 14961), (25904, 85040, 13052), (28752, 88144, 13969), (31920, 90672, 13999),
                    (33328, 92976, 12765), (34864, 93232, 11435), (40752, 93008, 10496), (43856, 88016, 9144),
                    (45488, 74576, 8622), (35280, 66000, 11484), (26320, 60720, 11175))
# Odrosal's front to the Ghostgate Shrine (four legs, 71 points), then rung 76's shrine road the other way round
GATEROAD_78_POINTS = (18, 19, 15, 19, 8)
# the one slide (walk_route --descend 300): (leg, units down, the point above, the point below), in cell 2,9 on the
# crater's north rim
KEENING_DESCENTS = ((5, 284, (18064, 79760, 14923), (18064, 79920, 14638)),)
KEENING_STEPS = 2913    # tools/macro_library.py expands rung 78 to that many steps (each until's body once)

KEENING_WEIGHTS = {'keening': 9, 'dwemer_cuirass': 30}


class KeeningRun(SunderRun):
    """SunderRun from outside Citadel Vemynal, Sunder carried: the road points of the cells to Citadel Odrosal, its doors
    (PLACES, BEHIND), the Academy's inner door 258032: locked (lock 20) until an Open scroll is cast with it in the
    crosshair (the walk to it ends faced; STUCK: the cast opens nothing), then a hinged door that a use opens or closes
    (SHUT: a use moves nothing); the forward key's walk from one side of it to the other (dbg view walk to a point of the
    other side) is reached only while it stands open, and the walks to the Academy's two doors on the other side meet the
    closed leaf. Keening taken (USES; UNWRITTEN_KEENING: its script's Journal lines never printed): a Journal update at or
    below the kept index adds the entry and keeps the index (engine/aga/src/aw_mwhost.c host_journal_set,
    JOURNAL-LOWER-INDEX-ENTRY-64; OpenMW's Quest::addEntry likewise). OPENED: from the save keening, the inner door
    left open and the player on its far side. The Scroll of Leaguestep (aw_spellmark.c Recall): spent, then the place
    of the kept mark; LOST: spent and the player stays; BARRED: the scripts have teleporting switched off."""

    NEAR, FAR = ((-50, -100),), ((-105, -105), (-105, -100))
    # the side of the inner door each of the Academy's other doors and the cuirass's table is on
    SIDE_OF = {TOWER_UP: 'far', CUIRASS_REF: 'far', ACADEMY_OUT: 'near'}

    def __init__(self, stuck=False, shut=False, unwritten_keening=False, opened=False, lost=False, barred=False,
                 **kw):
        super().__init__(**kw)
        self.lost, self.barred = lost, barred
        self.stuck, self.shut, self.unwritten_keening = stuck, shut, unwritten_keening
        self.keen_focus, self.keen_locked, self.keen_open = None, not opened, opened
        self.keen_side = 'far' if opened else 'near'

    @staticmethod
    def at_door(facing='W'):
        return 'map %s, Interior, cell "%s", local -40 -84 32, facing %s' % (ACADEMY, ROOMS[ACADEMY], facing)

    def events(self, out):
        kept = dict(self.game['journal'])
        super().events(out)
        for quest, index in kept.items():   # the kept index only rises (host_journal_set)
            if self.game['journal'].get(quest, index) < index:
                self.game['journal'][quest] = index

    def command(self, text, n):
        g = self.game
        m = re.match(r'^dbg (goto|interact) ref (\d+) (?:walk|auto) path$', text)
        ref = int(m.group(2)) if m else None
        if m and g['map'] == ACADEMY and ref in self.SIDE_OF and self.SIDE_OF[ref] != self.keen_side \
                and not self.keen_open:
            return ['%s: start: %s %s, reference %d, base, map %s (Interior) at %s; by walk over the path grid' % (
                        m.group(1), PLACES[ref][0], PLACES[ref][1], ref, ACADEMY, PLACES[ref][5]),
                    '%s: done: failed: blocked: no nearer for a second and a half, in the way: door_dwrv_inner00 '
                    '(reference %d); at %s; waypoint-assisted; route grid, 3 of 9 points walked, 0 seams, 0 side steps, '
                    '0 times round' % (m.group(1), ODROS_DOOR, self.at_door('E' if self.keen_side == 'near' else 'W'))]
        if text == 'dbg interact ref %d walk path' % ODROS_DOOR:
            start = 'interact: start: door door_dwrv_inner00, reference %d, base, map %s (Interior) at -64 -84 32; by ' \
                    'walk over the path grid' % (ODROS_DOOR, ACADEMY)
            if self.keen_locked:
                return [start, 'interact: done: failed: refused: door_dwrv_inner00 is locked (level 20) and stayed '
                        'shut; nothing else changed in 4 s (the game\'s locked sound); at %s; full gameplay; route '
                        'straight' % self.at_door()]
            if self.shut:
                return [start, 'interact: done: failed: nothing happened: door_dwrv_inner00 no window, other scene, '
                        'item, mover or door changed in 4 s after the use; at %s; full gameplay; route straight'
                        % self.at_door()]
            was, self.keen_open = self.keen_open, not self.keen_open
            return [start, 'interact: done: door %s: door_dwrv_inner00 (reference %d); at %s; waypoint-assisted; route '
                    'straight (in reach where the player stands: no walk)' % (
                        'closed' if was else 'opened', ODROS_DOOR, self.at_door())]
        if text == 'dbg inventory kinds':   # what Odrosal adds to rung 77's load, at the record weights
            out = super().command(text, n)
            more = sum(w * g['items'].get(i, 0) for i, w in KEENING_WEIGHTS.items())
            return [re.sub(r'load ([0-9.]+)$', lambda k: 'load %.2f' % (float(k.group(1)) + more), out[0])]
        if text == 'dbg cast now' and self.selected == 'sc_leaguestep' and g['items'].get('sc_leaguestep', 0) >= 1:
            g['items']['sc_leaguestep'] -= 1
            if self.kept_mark and not self.lost and not self.barred:
                g['map'] = self.kept_mark[0]
            return ['Used %s (cast once): 1 effects, %d left.' % (SCROLLS['sc_leaguestep'],
                                                                 g['items']['sc_leaguestep'])]
        if text == 'dbg cast now' and self.keen_focus == ODROS_DOOR and self.selected == 'sc_ondusisunhinging' \
                and g['items'].get(self.selected, 0) >= 1:   # aw_cast.c use_item: the effects land, then its line
            g['items'][self.selected] -= 1
            out = []
            if self.keen_locked and not self.stuck:   # Open 40 to 60 reaches the lock's 20 (aw_security_rules.c)
                self.keen_locked = False
                out.append('Event: Message box notice (by the engine; no buttons, a timed notice; at %s; text: Your '
                           'spell has unlocked its target.)' % self.at_door())
            return out + ['Used %s (cast once): 1 effects, %d left.' % (SCROLLS[self.selected],
                                                                         g['items'][self.selected])]
        mv = re.match(r'^dbg view walk (-?\d+) (-?\d+)$', text)
        if mv and g['map'] == ACADEMY:
            goal = (int(mv.group(1)), int(mv.group(2)))
            side = 'near' if goal in self.NEAR else 'far' if goal in self.FAR else self.keen_side
            if side != self.keen_side and not self.keen_open:
                return ['Walk to: %s %s.' % mv.groups()]
            self.keen_side = side
            return ['Walk to: %s %s.' % mv.groups(), 'Walk to: reached.']
        if text == 'dbg interact ref %d walk path' % KEENING_REF and self.unwritten_keening:
            with mock.patch.dict(USES, {KEENING_REF: USES[KEENING_REF][:1]}):
                return super().command(text, n)
        out = super().command(text, n)
        if m and m.group(1) == 'goto':   # the walk to it ends faced: the crosshair on it
            self.keen_focus = ref
        if m and m.group(1) == 'interact' and ref in (ODROSAL_IN, TOWER_DOWN):   # set down on that side of the door
            self.keen_side = 'near' if ref == ODROSAL_IN else 'far'
        return out


class KeeningTests(unittest.TestCase):
    """Rung 78 as a waypoint entry (quests/main/from_sunder_to_keening): from the named save sunder outside Citadel
    Vemynal, fifteen legs of road points round the crater's north rim to Citadel Odrosal (one slide down a step, named),
    its door into the Dwemer Training Academy, the walk to its locked inner door, an Open scroll cast at it, the door
    crossed as a hinged door, the Academy's door up into the Tower, Keening taken where it lies (its script's entry at
    C0_Act_C 10, the kept index 15), back down, the Dwemer Cuirass taken from its table (owned by no one: rung 79's
    sale); kept there over keening."""

    SAVED = {'map': 'vf1043',
             'journal': dict(SunderTests.SAVED['journal'], C0_Act_C=15),
             'items': dict(SunderTests.SAVED['items'], sunder=1, gold_001=saved_gold(KEENING),
                           **{'amulet of 6th house': 1, 'artifact_amulet of heartheal': 1})}

    def run_keening(self, **kw):
        ladder_chain(KEENING)   # the chain to rung 78, refused by name while an entry on it is missing
        return KeeningRun(quest=KEENING, total=KEENING_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    def texts(self):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (KEENING + '.awdbg'))]

    def test_the_waypoint_starts_from_rung_77s_save(self):
        import macro_library as ml
        e = ml.Library(ROOT).get(KEENING)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sunder', 'from': SUNDER, 'file': True})
        self.assertEqual(e['header']['saves'], ['keening'])
        self.assertEqual((e['header']['kind'], e['header']['shortcuts']), ('waypoint-assisted', ['waypoint']))
        self.assertEqual(ladder_chain(KEENING)[-2:], [SUNDER, KEENING])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (KEENING + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        self.assertEqual([m for i, m in enumerate(marks) if not i or marks[i - 1] != m],
                         [s['id'] for s in ql.QUESTS[KEENING]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), KEENING_STEPS)
        texts = [t for _, t in steps]
        # nothing stands in for the player: the scroll is chosen with the Magic window's own keys (DBG-WINDOW-KEYS-75,
        # the one window word of the rung) and cast with the attack key; no ride, teleport, Levitate or potion
        self.assertEqual(shortcuts(texts), ['dbg magic select sc_ondusisunhinging'])
        self.assertFalse([t for t in tql.without_walk_goodbyes(texts) if 'levitat' in t.lower().replace('p_levitation_s', '')
                          or t.startswith(('dbg fly', 'dbg travel', 'dbg tp', 'coc ', 'coe ', 'dbg inventory use',
                                           'dbg consume', 'dbg barter', 'dbg autodialogue', 'player->additem',
                                           'player->removeitem', 'set ', 'dbg equip', 'dbg npcloot', 'dbg lock'))
                          or t.endswith((' fly', ' auto path', ' tp path'))])
        # no gold check: the rung buys nothing; the ledger carries rung 77's purse through
        self.assertFalse([t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)])
        self.assertEqual(dict(ledger(KEENING))[KEENING], [])
        self.assertEqual(saved_gold(KEENING), saved_gold(SUNDER))
        self.assertNotIn(KEENING, GOLD_FLOORS)
        for log in (['start'] + ['odrosalroad-leg%d' % k for k in range(1, ODROSALROAD_LEGS + 1)] +
                    ['odrosopen', 'towerroad-leg1', 'towerroad-leg2', 'keening', 'towerdown-leg1', 'cuirass',
                     'keeningkept']):
            self.assertIn('dbg logtofile r78-%s' % log, texts)

    def test_the_road_is_fifteen_legs_of_road_points_then_odrosals_doors(self):
        texts = self.texts()
        legs = [i for i, t in enumerate(texts) if t.startswith('echo ladder odrosalroad: leg ')]
        self.assertEqual([texts[i].split(',')[0] for i in legs],
                         ['echo ladder odrosalroad: leg %d of %d' % (k, ODROSALROAD_LEGS)
                          for k in range(1, ODROSALROAD_LEGS + 1)])
        counts, ends = [], []
        for a, b in zip(legs[:15], legs[1:16]):
            points = [tuple(int(v) for v in tql.POINT.match(t).group(1, 2, 3)) for t in texts[a:b]
                      if t.startswith('dbg goto point ')]
            self.assertTrue(all(t.endswith(' run path') for t in texts[a:b] if t.startswith('dbg goto point ')))
            self.assertFalse([t for t in texts[a:b] if t.startswith(('dbg goto ref ', 'dbg interact '))])
            counts.append(len(points))
            ends.append(points[-1])
        self.assertEqual(tuple(counts), ODROSALROAD_POINTS)
        self.assertEqual(tuple(ends), ODROSALROAD_ENDS)
        for t in texts:
            m = tql.POINT.match(t)
            if m:
                self.assertIn('%d,%d' % (int(m.group(1)) // 8192, int(m.group(2)) // 8192), ROAD_MAPS, t)
        # the last point beside Odrosal's door, at the place its Academy's door out sets the player down (26313.5
        # 60728.1), so the way back starts where the road ended
        x, y, _ = ODROSALROAD_ENDS[-1]
        self.assertLess(((x - 26313.5) ** 2 + (y - 60728.1) ** 2) ** 0.5, 64)
        way = [t for t in texts[legs[15]:] if t.startswith(('dbg goto ref ', 'dbg interact ref ', 'waitfor map ',
                                                           'dbg view walk ', 'dbg magic select ', '+attack'))]
        want = ['dbg goto ref %d walk path' % ODROSAL_IN, 'dbg interact ref %d walk path' % ODROSAL_IN,
                'waitfor map %s timeout 300' % ACADEMY,
                'dbg goto ref %d walk path' % ODROS_DOOR,
                'dbg magic select sc_ondusisunhinging', '+attack',
                'dbg goto ref %d walk path' % ODROS_DOOR, 'dbg interact ref %d walk path' % ODROS_DOOR,
                'dbg view walk -50 -100', 'dbg view walk -105 -105',
                'dbg goto ref %d walk path' % TOWER_UP, 'dbg interact ref %d walk path' % TOWER_UP,
                'waitfor map %s timeout 300' % ODROS_TOWER,
                'dbg interact ref %d walk path' % KEENING_REF,
                'dbg goto ref %d walk path' % TOWER_DOWN, 'dbg interact ref %d walk path' % TOWER_DOWN,
                'waitfor map %s timeout 300' % ACADEMY,
                'dbg interact ref %d walk path' % CUIRASS_REF]
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x], want)
        road = [s for s in ql.QUESTS[KEENING]['stages'] if s['kind'] == 'road']
        self.assertEqual([(s['id'], s['legs'], s.get('walk_from')) for s in road],
                         [('odrosalroad', ODROSALROAD_LEGS, 1), ('towerroad', 2, 1), ('towerdown', 1, 1)])

    def test_the_one_slide_is_named_above_its_point_and_under_the_fall_line(self):
        raw = (ROOT / 'tests' / 'macros' / (KEENING + '.awdbg')).read_text(encoding='utf-8').split('\n')
        leg, found = 0, []
        for i, t in enumerate(raw):
            m = re.match(r'^echo ladder (odrosalroad|gateroad): leg (\d+) of ', t)
            if m:
                leg = int(m.group(2)) + (100 if m.group(1) == 'gateroad' else 0)
            said = t + ' ' + raw[i + 1][2:] if t.startswith('# DESCENT ') and raw[i + 1].startswith('# ') else t
            m = re.match(r'^# DESCENT (\d+) units down over \d+ units, (?:slid down \d+ lattice cells of ground too '
                         r'steep to stand on|dropped off a ledge), from (-?\d+) (-?\d+) (-?\d+) to ', said)
            if m:
                down = [x for x in raw[i:] if x.startswith('call quests/main/seg_road_point ')][0]
                above = [x for x in raw[:i] if x.startswith('call quests/main/seg_road_point ')][-1]
                found.append((leg, int(m.group(1)), tuple(int(v) for v in above.split()[2:5]),
                              tuple(int(v) for v in down.split()[2:5])))
                self.assertEqual(tuple(int(v) for v in m.group(2, 3, 4)), found[-1][2])
                self.assertIn('not walked up, so the way is one way', ' '.join(raw[i:i + 2]))
        self.assertEqual(tuple(found), KEENING_DESCENTS)
        for _, units, (_, _, z0), (_, _, z1) in found:
            # the planner's drop is the ground's, measured on its lattice; the points' heights are rounded to whole
            # units, so the two differ by one at most (284 down, 14923 to 14638)
            self.assertLessEqual(abs((z0 - z1) - units), 1)
            self.assertLessEqual(units, 300)
            self.assertLess(units, FALL_DAMAGE_MIN)

    def test_each_leg_end_and_door_has_a_place_row_of_its_map(self):
        e = __import__('macro_library').Library(ROOT).get(KEENING)
        rows = {p.get('object'): p for p in e['header']['place']}
        for k, (x, y, _) in enumerate(ODROSALROAD_ENDS, 1):
            row = rows['odrosalroad leg %d end' % k]
            cell = '%d,%d' % (x // 8192, y // 8192)
            self.assertEqual((row['map'], row['cell']), (ROAD_MAPS[cell], cell))
        refs = {p.get('ref'): p for p in e['header']['place']}
        self.assertEqual((refs[ODROSAL_IN]['map'], refs[ODROSAL_IN]['cell']), ('vf1264', '3,7'))
        for ref, room in ((ODROS_DOOR, ACADEMY), (TOWER_UP, ACADEMY), (KEENING_REF, ODROS_TOWER),
                          (TOWER_DOWN, ODROS_TOWER), (CUIRASS_REF, ACADEMY)):
            self.assertEqual(refs[ref]['map'], room)

    def test_the_start_reads_what_rung_77_kept(self):
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_sunder.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_sunder.awdbg')]
        for line in [t for t in kept if t.startswith(('assert map ', 'assert journal ', 'assert bounty ',
                                                      'assert item '))]:
            self.assertIn(line, start)
        self.assertIn('assert item keening = 0', start)

    def test_the_rung_passes_on_foot_to_odrosal_and_takes_keening(self):
        lines = self.run_keening()
        v, line = judge(lines)
        self.assertEqual(worded(line).split(';')[:2], ['QUEST RESULT PASS: steps 0 to 9 held',
                                                       ' the road 20 legs, 20 without a teleport'],
                         '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        said = dict((s, d) for s, _, ok, d in v.report if ok)
        self.assertIn('the Dwemer Cuirass carried', said['cuirass'])
        self.assertEqual(sum(1 for x in lines if x.startswith('Event: Item added (id: dwemer_cuirass, count 1,')), 1)
        # the unlock is read from the game's own notice, once, not from the scroll's "Used" line (a cast that opens
        # nothing prints that too: test_a_cast_that_opens_nothing_fails_odrosopen_and_the_door_stays_locked)
        self.assertIn("the Academy's inner door unlocked, the game's notice", said['odrosopen'])
        self.assertEqual(sum(1 for x in lines if x.endswith('text: Your spell has unlocked its target.)')), 1)
        self.assertEqual(sum(1 for x in lines if x.startswith('Event: Item added (id: keening, count 1,')), 1)
        self.assertEqual(sum(1 for x in lines if x.startswith('Event: Journal updated (id: C0_Act_C, index 10)')), 1)
        # one scroll spent at the door, no potion drunk, and the kept index read back at 15 (an entry at 10 is added
        # below it, host_journal_set)
        self.assertEqual([x for x in lines if x.startswith('Used ')],
                         ["Used Scroll of Ondusi's Unhinging (cast once): 1 effects, 1 left."])
        self.assertFalse([x for x in lines if x.startswith('inventory: use: ')])
        self.assertTrue([x for x in lines if x.startswith('interact: done: door opened: door_dwrv_inner00 '
                                                          '(reference %d)' % ODROS_DOOR)])
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/keening.aws',
            'dbg loadgame: loading file saves/files/keening.aws', 'Game restored: Hors.'])

    def test_a_cast_that_opens_nothing_fails_odrosopen_and_the_door_stays_locked(self):
        lines = self.run_keening(stuck=True)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage odrosopen', line)
        self.assertFalse([x for x in lines if x.startswith('interact: done: door opened: ')])

    def test_a_door_that_never_opens_fails_the_crossing_by_name(self):
        lines = self.run_keening(shut=True)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage towerroad', line)
        self.assertIn('leg 1 of 2', line)
        self.assertFalse([x for x in lines if x.startswith('interact: start: ') and str(TOWER_UP) in x])

    def test_the_cuirass_alone_is_taken_by_the_use_key_and_its_bounty_read(self):
        # the one thing taken for its gold: walked to and used as Keening is, the bounty read at 0 after it (the
        # reference has no owner, the macro's comment says which fields were read), and nothing else picked up
        seg = ROOT / 'tests/macros/quests/main/seg_dwemer_cuirass.awdbg'
        steps = [t for _, t in script_lines(seg)]
        self.assertEqual([t for t in steps if t.startswith('dbg interact ')],
                         ['dbg interact ref %d walk path' % CUIRASS_REF])
        self.assertLess(steps.index('waitfor item dwemer_cuirass = 1 timeout 10'), steps.index('assert bounty = 0'))
        said = ' '.join(t.lstrip('# ') for t in seg.read_text(encoding='utf-8').split('\n') if t.startswith('# '))
        for field in ('no owner (ANAM)', 'no owning faction (CNAM)', 'rank (INDX)', 'no global variable that frees it (BNAM)'):
            self.assertIn(field, said)
        items = [int(m.group(1)) for t in self.texts() for m in [re.match(r'^dbg interact ref (\d+) ', t)]
                 if m and PLACES[int(m.group(1))][0] == 'item']
        self.assertEqual([r for i, r in enumerate(items) if not i or items[i - 1] != r], [KEENING_REF, CUIRASS_REF])

    def test_a_use_that_takes_no_cuirass_fails_its_own_stage(self):
        with mock.patch.dict(USES, {CUIRASS_REF: []}):
            v, line = judge(self.run_keening())
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage cuirass', line)

    def test_keening_taken_without_its_journal_line_fails_the_keening_stage(self):
        # the index the chart counts is one the verdict saw written: Keening carried with no Event line for C0_Act_C 10
        lines = self.run_keening(unwritten_keening=True)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage keening', line)
        self.assertIn('C0_Act_C', line)

    def test_a_load_over_the_limit_fails_the_kept_stage_by_name(self):
        # Sunder, Keening and the cuirass together: the heaviest the run ever is
        load = tqh.dren_load(self.SAVED['items']) + sum(SUNDER_WEIGHTS.values()) + sum(KEENING_WEIGHTS.values())
        v, line = judge(self.run_keening())
        self.assertEqual([(s, round(x, 2)) for s, x, _ in v.loads], [('keeningkept', round(load, 2))])
        self.assertLess(load, 60 * 5)   # within the model's own Strength without any help
        weak = int(load // 5)
        v, line = judge(self.run_keening(strength=weak))
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage keeningkept', line)
        self.assertIn('the load %.2f over the capacity %d (Strength %d x 5)' % (load, 5 * weak, weak), line)
        self.assertIn('dwemer_cuirass (30)', line)

    def test_a_save_without_the_scrolls_or_sunder_stops_at_the_start(self):
        for items in ({'sc_ondusisunhinging': 1}, {'sunder': 0}, {'keening': 1}, {'p_levitation_s': 1}):
            with self.subTest(items=items):
                saved = dict(self.SAVED, items=dict(self.SAVED['items'], **items))
                v, line = judge(self.run_keening(saved=saved))
                self.assertIn('(stage start', line)
                self.assertIn(list(items)[0], line)

    def test_the_rung_sets_keening_s_index_in_the_chart(self):
        import macro_library as ml
        self.assertEqual(ml.chart_cover(ql)[KEENING], {('c0_act_c', 10)})
        row = [r for r in ql.CHART if r['id'] == 'citadels'][0]
        self.assertIn(10, dict(row['journals'])['C0_Act_C'])


# rung 79's places: the Tower of Dawn's outer door below Ghostgate is rung 74's row, its stair door, the Temple's doors,
# the Tower of Dusk's stair door and the merchants are above. The way from Odrosal's Academy to it, by the scroll or on
# foot, and the trades: (stage, speaker, wares), sales first in the purse
TRADES_79 = (('amuletsale', 'faras thirano', (('amulet of 6th house', 1),)),
             ('scrollbuy', 'faras thirano', (('sc_warriorsblessing', 1), ('sc_purityofbody', 1))),
             ('qualitybuy', 'nilvyn drothan', (('p_restore_health_q', 2),)),
             ('sujammabuy', 'galore salvi', (('potion_local_liquor_01', 2),)),
             ('armoursale', 'dronos llervu', (('dwemer_cuirass', 1),)))
KEENING_SOLD_STEPS, ON_FOOT_STEPS = 424, 1489   # tools/macro_library.py expands them to that many steps


class KeeningSoldTests(unittest.TestCase):
    """Rung 79 as a waypoint entry (quests/main/from_keening_to_keening_sold), a declared side rung: from the named save
    keening in Odrosal's Academy by the Scroll of Leaguestep to the Mark below Ghostgate, Dagoth Vemyn's 6th House
    Amulet and the Dwemer Cuirass sold, the last fights' scrolls, potions and sujamma bought on the way through the two
    towers and the Temple (WARES, SOLD, MERCHANT_GOLD); kept over keening_sold. And its fallback on foot
    (from_keening_to_keening_sold_on_foot), the walk that ended rung 78 up to commit ed7f00d14."""

    SAVED = {'map': ACADEMY,
             'journal': dict(KeeningTests.SAVED['journal']),
             'items': dict(KeeningTests.SAVED['items'], keening=1, dwemer_cuirass=1, sc_ondusisunhinging=1, sc_mark=0,
                           gold_001=saved_gold(KEENING_SOLD))}
    BOTH = ((KEENING_SOLD, KEENING_SOLD_STEPS), (KEENING_SOLD_ON_FOOT, ON_FOOT_STEPS))

    def run_sold(self, quest=KEENING_SOLD, **kw):
        ladder_chain(quest)   # the chain to rung 79, refused by name while an entry on it is missing
        kw.setdefault('marked', quest == KEENING_SOLD)
        return KeeningRun(quest=quest, total=dict(self.BOTH)[quest], saved=kw.pop('saved', self.SAVED), opened=True,
                          **kw).log()

    def texts(self, quest=KEENING_SOLD):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (quest + '.awdbg'))]

    @staticmethod
    def offer(value=None):
        return tql.asked('dronos llervu', SOLD['dwemer_cuirass'][1] if value is None else value, buying=False,
                         ranks=tql.ranks_at(KEENING_SOLD))

    def test_both_entries_start_from_rung_78s_save(self):
        import macro_library as ml
        for quest, total in self.BOTH:
            with self.subTest(quest=quest):
                e = ml.Library(ROOT).get(quest)
                self.assertEqual(e['errors'], [])
                self.assertEqual(e['header']['start'],
                                 {'kind': 'save', 'save': 'keening', 'from': KEENING, 'file': True})
                self.assertEqual(e['header']['saves'], ['keening_sold'])
                self.assertEqual((e['header']['kind'], e['header']['shortcuts']), ('waypoint-assisted', ['waypoint']))
                self.assertEqual(ladder_chain(quest)[-2:], [KEENING, quest])
                texts = self.texts(quest)
                marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for t in texts if t.startswith('echo ladder ')]
                self.assertEqual([m for i, m in enumerate(marks) if not i or marks[i - 1] != m],
                                 [s['id'] for s in ql.QUESTS[quest]['stages']])
                self.assertEqual(sum(1 for t in texts if not t.startswith('on ')), total)
                self.assertFalse([t for t in texts if t.startswith(('dbg fly', 'dbg travel', 'dbg tp', 'coc ', 'coe ',
                                                                    'dbg inventory use', 'dbg consume', 'dbg equip',
                                                                    'set ', 'player->additem', 'player->removeitem',
                                                                    'dbg lock'))])

    def test_the_way_through_ghostgate_is_the_same_for_both(self):
        parts = []
        for quest, _ in self.BOTH:
            texts = self.texts(quest)
            parts.append(texts[[i for i, t in enumerate(texts) if t.startswith('echo ladder dawnroad: ')][0]:])
        self.assertEqual(parts[0], parts[1])
        way = [t for t in parts[0] if t.startswith(('dbg goto ref ', 'dbg goto point ', 'dbg interact ', 'dbg barter '))
               and t != 'dbg barter status']
        want = ['dbg goto point 21776 38768 1224 run path']

        def door(*refs):
            return [x % r for r in refs for x in ('dbg goto ref %d walk path', 'dbg interact ref %d walk path')]
        want += door(DAWN_IN, 270856) + ['dbg interact ref %d walk path' % FARAS_REF,
                                         'dbg barter sell "amulet of 6th house" 1',
                                         'dbg interact ref %d walk path' % FARAS_REF,
                                         'dbg barter buy sc_warriorsblessing 1', 'dbg barter buy sc_purityofbody 1']
        want += door(271223, 270854) + ['dbg interact ref 271112 walk path', 'dbg barter buy p_restore_health_q 2']
        want += door(271125) + ['dbg interact ref %d walk path' % GALORE_REF, 'dbg barter buy potion_local_liquor_01 2']
        want += door(271078) + ['dbg interact ref %d walk path' % DRONOS_REF, 'dbg barter sell dwemer_cuirass 1']
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x], want)
        # the road point stands in front of the door, and the Mark's landing beside it
        for x, y in ((21761.8, 38947.0), (21771.6, 38791.5)):
            self.assertLess(((21776 - x) ** 2 + (38768 - y) ** 2) ** 0.5, 200)

    def test_the_start_reads_what_rung_78_kept(self):
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_keening.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_keening.awdbg')]
        for line in [t for t in kept if t.startswith(('assert map ', 'assert journal ', 'assert bounty ',
                                                      'assert item '))]:
            self.assertIn(line, start)
        self.assertIn('assert item dwemer_cuirass = 1', start)
        self.assertIn('assert map %s' % ACADEMY, start)

    def test_the_trades_are_paid_and_leave_the_preparations_for_dagoth_ur(self):
        # the numbers the macros' comments name, from the tables. MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: this test first
        # took all twelve pillars as needed, then the gold for training: neither is
        for quest, _ in self.BOTH:
            rows = [(st, c) for st, c, _, _ in dict(ledger(quest))[quest]]
            by = {}
            for st, c in rows:
                by[st] = by.get(st, 0) + c
            self.assertEqual(by, {'amuletsale': 724, 'scrollbuy': -306, 'qualitybuy': -180, 'sujammabuy': -68,
                                  'armoursale': 376})
            self.assertEqual([(s['id'], s['speaker'], s['wares']) for s in ql.QUESTS[quest]['stages']
                              if s['kind'] in ('buy', 'sell')], list(TRADES_79))
            self.assertIn(quest, GOLD_FLOORS)
            self.assertEqual(gold_floor(quest, 'amuletsale'), 554)
        purse = saved_gold(KEENING_SOLD)
        self.assertEqual((purse, purse + 724, purse + 724 - 554, purse + 724 - 554 + 376), (356, 1080, 526, 902))
        self.assertEqual(self.offer(), 376)
        self.assertLess(724, MERCHANT_GOLD['faras thirano'])
        self.assertLess(self.offer(), MERCHANT_GOLD['dronos llervu'])
        prongs = paid('dronos llervu', 'repair_prongs', 1, BLESSED)
        self.assertEqual(35 * len(ql.FIGHT_PILLARS) + prongs, 146)
        # one check of the purse, after the first sale, and what the rung buys before its next; and one at the keep,
        # the floor rung 80's start asks (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76, keep_gold)
        texts = self.texts()
        self.assertEqual([t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)],
                         ['waitfor item gold_001 >= 554 timeout 10', 'assert item gold_001 >= %d' % keep_gold(KEENING_SOLD)])
        self.assertEqual(keep_gold(KEENING_SOLD), gold_floor(FACILITY, 'start'))
        self.assertIn('echo the gold ledger carries 1080 gold here, and what the rung buys up to its next sale '
                      'takes 554', texts)

    def test_each_place_row_is_its_map(self):
        for quest, _ in self.BOTH:
            e = __import__('macro_library').Library(ROOT).get(quest)
            refs = {p.get('ref'): p for p in e['header']['place']}
            for ref, room in ((DAWN_IN, 'vf1184'), (270856, TOWER_OF_DAWN), (FARAS_REF, DAWN_LOWER),
                              (271223, DAWN_LOWER), (270854, TOWER_OF_DAWN), (271112, TEMPLE),
                              (271125, TEMPLE), (GALORE_REF, DUSK),
                              (271078, DUSK)):
                self.assertEqual(refs[ref]['map'], room, ref)

    def test_the_rung_passes_by_the_scroll_with_everything_carried(self):
        lines = self.run_sold()
        v, line = judge(lines)
        self.assertEqual(worded(line).split(';')[:2], ['QUEST RESULT PASS: steps 0 to 9 held',
                                                       ' the road 7 legs, 7 without a teleport'],
                         '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        self.assertIn('amuletsale (1 amulet of 6th house to Faras Thirano for 724 gold)', line)
        self.assertIn('armoursale (1 dwemer_cuirass to Dronos Llervu for 376 gold)', line)
        self.assertEqual([x for x in lines if x.startswith('Used ')],
                         ['Used Scroll of Leaguestep (cast once): 1 effects, 0 left.'])
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        self.assertEqual([gold[0], max(gold), gold[-1]], [356, 1080, 902])
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/keening_sold.aws',
            'dbg loadgame: loading file saves/files/keening_sold.aws', 'Game restored: Hors.'])

    def test_the_scroll_is_cast_with_the_hud_off_once_the_mark_and_the_scripts_are_read(self):
        texts = self.texts()
        part = texts[texts.index('dbg logtofile r79-recall'):texts.index('dbg logtofile r79-dawnroad-leg1')]
        press = part.index('+attack')
        self.assertEqual([t for t in part[:press] if t.startswith('dbg hud ')][-1], 'dbg hud off')
        self.assertEqual(part.count('dbg hud on'), part.count('dbg hud off'))
        for said in ("waitfor line \"The game's mark (the Mark spell): map vf1184 outdoors, original \" timeout 10",
                     'waitfor line "Teleporting allowed by the scripts" timeout 10'):
            i = part.index(said)
            self.assertLess(i, press)
            self.assertEqual(part[i - 1], 'dbg mark spell')   # each wait sees only the step before it
        self.assertLess(part.index('waitfor map vf1184 timeout 300'), part.index('waitfor loaded timeout 300'))

    def test_no_mark_or_teleporting_off_stops_before_the_scroll_is_spent(self):
        for kw, said in (({'marked': False}, 'map vf1184 outdoors, original '),
                         ({'barred': True}, 'Teleporting allowed')):
            with self.subTest(**kw):
                lines = self.run_sold(**kw)
                v, line = judge(lines)
                self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
                self.assertIn('(stage recall', line)
                self.assertIn(said, line)
                self.assertFalse([x for x in lines if x.startswith('Used ')])

    def test_a_scroll_that_moves_no_one_fails_the_recall(self):
        v, line = judge(self.run_sold(lost=True))
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage recall', line)
        self.assertIn('waitfor map vf1184', line)

    def test_the_walk_home_passes_without_the_scroll_or_the_mark(self):
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], sc_leaguestep=0))
        lines = self.run_sold(KEENING_SOLD_ON_FOOT, saved=saved)
        v, line = judge(lines)
        self.assertEqual(worded(line).split(';')[:2], ['QUEST RESULT PASS: steps 0 to 9 held',
                                                       ' the road 18 legs, 18 without a teleport'],
                         '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('Used ')])
        texts = self.texts(KEENING_SOLD_ON_FOOT)
        way = [t for t in texts[:texts.index('dbg logtofile r79-gateroad-leg1')]
               if t.startswith(('dbg goto ref ', 'dbg interact ref ', 'waitfor map ', 'dbg view walk '))]
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x],
                         ['dbg goto ref %d walk path' % ODROS_DOOR, 'dbg view walk -105 -100', 'dbg view walk -50 -100',
                          'dbg goto ref %d walk path' % ACADEMY_OUT, 'dbg interact ref %d walk path' % ACADEMY_OUT,
                          'waitfor map vf1264 timeout 300'])
        road = [s for s in ql.QUESTS[KEENING_SOLD_ON_FOOT]['stages'] if s['kind'] == 'road']
        self.assertEqual([(s['id'], s['legs'], s.get('walk_from')) for s in road[:3]],
                         [('academyout', 2, 1), ('gateroad', 5, 1), ('gatepass', 4, 1)])

    def test_the_way_back_reaches_the_gate_and_passes_it_by_both_switches_from_the_north(self):
        texts = self.texts(KEENING_SOLD_ON_FOOT)
        legs = [i for i, t in enumerate(texts) if t.startswith('echo ladder gateroad: leg ')]
        gate = [i for i, t in enumerate(texts) if t.startswith('echo ladder gatepass: leg 1 of 4')][0]
        counts = [sum(1 for t in texts[a:b] if t.startswith('dbg goto point '))
                  for a, b in zip(legs, legs[1:] + [gate])]
        self.assertEqual(tuple(counts), GATEROAD_78_POINTS)
        # the last leg is rung 76's shrine road the other way round, down to its first point north of the gate
        last = [tuple(int(v) for v in tql.POINT.match(t).group(1, 2, 3)) for t in texts[legs[-1]:gate]
                if t.startswith('dbg goto point ')]
        self.assertEqual(tuple(last), tuple(reversed(SHRINEROAD_POINTS[:8])))
        dawn = texts.index('dbg logtofile r79-dawnroad-leg1')
        way = [t for t in texts[gate:dawn] if t.startswith(('dbg interact ref ', 'dbg goto point '))]
        self.assertEqual(way, ['dbg interact ref %d walk path' % NORTH_SWITCH,
                               'dbg goto point 20736 40950 1264 run path', 'dbg goto point 20736 39700 1264 run path',
                               'dbg interact ref %d walk path' % MIDDLE_SWITCH,
                               'dbg goto point 20736 39700 1264 run path', 'dbg goto point 20816 38960 1258 run path'])
        self.assertEqual([s.get('levers') for s in ql.QUESTS[KEENING_SOLD_ON_FOOT]['stages'] if s['id'] == 'gatepass'],
                         [{1: NORTH_SWITCH, 3: MIDDLE_SWITCH}])

    def test_a_sealed_gate_fails_the_passage_by_name(self):
        # GHOSTGATE-PASSAGE-SEALED-HULL-75: on a build whose hull closes the gate's passage the walk under the second
        # portcullis stops blocked, and the rung fails there, never past it
        lines = self.run_sold(KEENING_SOLD_ON_FOOT, sealed=True)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage gatepass', line)
        self.assertIn('leg 2 of 4', line)

    def test_a_merchant_without_the_gold_or_the_ware_fails_its_stage_by_name(self):
        for who, gold, stage in (('faras thirano', 723, 'amuletsale'), ('dronos llervu', 375, 'armoursale')):
            with self.subTest(who=who), mock.patch.dict(MERCHANT_GOLD, {who: gold}):
                lines = self.run_sold()
                v, line = judge(lines)
                self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
                self.assertIn('(stage %s' % stage, line)
                self.assertTrue([x for x in lines if x.startswith('barter: sell: REFUSED: merchant cannot pay: ')])
        for who, stage in (('faras thirano', 'scrollbuy'), ('nilvyn drothan', 'qualitybuy'), ('galore salvi',
                                                                                              'sujammabuy')):
            with self.subTest(who=who), mock.patch.dict(WARES, {who: {}}):
                v, line = judge(self.run_sold())
                self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
                self.assertIn('(stage %s' % stage, line)

    def test_a_save_without_the_tools_or_the_things_to_sell_stops_at_the_start(self):
        for items in ({'keening': 0}, {'dwemer_cuirass': 0}, {'sunder': 0}, {'sc_ondusisunhinging': 0},
                      {'amulet of 6th house': 0}, {'artifact_amulet of heartheal': 0}):
            with self.subTest(items=items):
                saved = dict(self.SAVED, items=dict(self.SAVED['items'], **items))
                v, line = judge(self.run_sold(saved=saved))
                self.assertIn('(stage start', line)
                self.assertIn(list(items)[0], line)

    def test_the_entries_are_named_in_the_chart_by_their_checks(self):
        import macro_library as ml
        cover = ml.chart_cover(ql)
        self.assertEqual((cover.get(KEENING_SOLD, set()), cover.get(KEENING_SOLD_ON_FOOT, set())), (set(), set()))
        row = [r for r in ql.CHART if r['id'] == 'citadels'][0]
        checks = {c['id']: c['rungs'] for c in row['checks']}
        self.assertEqual(checks['sale'], (KEENING_SOLD,))
        self.assertEqual(checks['mark'], (GHOSTFENCE, KEENING_SOLD))
        self.assertEqual(checks['onfoot'], (GHOSTFENCE_UNMARKED, KEENING_SOLD_ON_FOOT))


# rung 80's places (Morrowind.esm; an exterior place the global over 4 less its map's origin, regions.awr of the v0.0.75
# release build, 330a72a: vf1188 is cell 2,8, vf1265 cell 3,8): the crank of Dagoth Ur's citadel (ex_dwrv_crank_dagoth
# 210945, its script Dagoth_doors: the crank and the two gates dagoth_door00 and dagoth_door01, statics 210893 and 210894
# at 19157 70382 11900, turn open over 6 s, stand open until 12 s and shut by 18 s), the citadel's door
# (door_dwrv_load00 210892, to 0 -40 96 in the Outer Facility, turned 177: S)
FACILITY_OUTER = ql.MAPS['facility outer']
CRANK, CITADEL_DOOR = ql.CRANK_DAGOTH, ql.CITADEL_DOOR
ROOMS[FACILITY_OUTER] = 'Dagoth Ur, Outer Facility'
CRATER_MAPS = {'2,8': 'vf1188', '3,8': 'vf1265'}
assert not {c for c in CRATER_MAPS if c in ROAD_MAPS and ROAD_MAPS[c] != CRATER_MAPS[c]}
ROAD_MAPS.update(CRATER_MAPS)
PLACES[CRANK] = ('activator', 'ex_dwrv_crank_dagoth', 'vf1188', '2,8', 'Red Mountain Region', '-269 -130 2943',
                 '19404 69113 11773')
PLACES[CITADEL_DOOR] = ('door', 'door_dwrv_load00', 'vf1188', '2,8', 'Red Mountain Region', '-365 188 2970',
                        '19020 70382 11878')
BEHIND[CITADEL_DOOR] = (FACILITY_OUTER, 'map %s, Interior, cell "Dagoth Ur, Outer Facility", local 0 -10 24, facing S'
                        % FACILITY_OUTER)
# the crater's six legs (tools/walk_route.py on the v0.0.75 release hull, 26 stretches): their road points and ends
CRATERROAD_POINTS = (24, 11, 25, 15, 7, 13)
CRATERROAD_ENDS = ((21744, 77232, 16288), (24048, 71984, 16910), (24464, 67952, 14102), (22864, 69392, 13377),
                   (21968, 70192, 12624), (19440, 69264, 11685))
# the ways down the walk does not go up, (leg, units down, the point above, the point below): the steep band of leg 5
# (TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75: the original's path grid there over ground too steep to stand on) and a
# short one by the crank
CRATER_DESCENTS = ((5, 343, (22864, 69424, 13400), (22544, 69744, 13058)),
                   (5, 145, (22480, 69744, 13058), (22448, 69744, 12912)),
                   (5, 213, (22224, 69904, 12827), (21968, 70160, 12614)),
                   (6, 60, (19824, 69968, 11651), (19824, 69872, 11591)))
GATE_RUN = ((19504, 69872, 11711), (19440, 70352, 11775))   # from the crank to the gates, 1093 units
FACILITY_STEPS = 4845   # tools/macro_library.py expands rung 80 to that many steps (each until's body once)


class FacilityRun(KeeningRun):
    """KeeningRun from below the Tower of Dusk, Keening and Sunder carried: rung 75's purchase, repair and pillars, rung
    76's gate and shrine road, rung 77's and 78's legs of road points, the crater's (ROAD_MAPS), the crank (PLACES, the
    model's activator: lever moved) and the citadel's door (BEHIND). JAMMED: the crank's use moves nothing (its done line
    says lever moved with no mover away from its start). STEEP: the road point below the band's first slide (craterroad
    leg 5) is never reached, the walk stopped at its top."""

    def __init__(self, jammed=False, steep=False, **kw):
        super().__init__(**kw)
        self.jammed, self.steep = jammed, steep

    def command(self, text, n):
        m = tql.POINT.match(text)
        if m and self.steep and tuple(int(v) for v in m.group(1, 2, 3)) == CRATER_DESCENTS[0][3]:
            out = super().command(text, n)
            x, y, z = CRATER_DESCENTS[0][2]
            return [out[0], 'goto: done: failed: blocked: point %s %s %s (the walk stood still against the slope '
                            'after 9 units); at map vf1188, Exterior, cell 2,8 (Red Mountain Region), local %.0f %.0f '
                            '%.0f, global %d %d %d, facing NW; waypoint-assisted; route straight'
                    % (*m.group(1, 2, 3), x / 4 - 5120, y / 4 - 17408, z / 4, x, y, z)]
        out = super().command(text, n)
        if self.jammed and text == 'dbg interact ref %d walk path' % CRANK and out and out[-1].startswith(
                'interact: done: lever moved: '):
            out[-1] = out[-1].replace('away from their start: 3, were 0', 'away from their start: 0, were 0')
        return out


class FacilityTests(unittest.TestCase):
    """Rung 80 as a waypoint entry (quests/main/from_keening_sold_to_facility): from the named save keening_sold beside
    Dronos Llervu below the Tower of Dusk, Repair Prongs bought and the gear repaired, the four fight pillars renewed in
    the Temple, out by the Tower of Dawn and through the gate by its two switches, rung 76's shrine road, rung 77's road
    to Citadel Vemynal's front and rung 78's first five legs round the crater's north rim, six legs of road points down
    into the crater to the crank of Dagoth Ur's citadel (the steep band of leg 5 gone down one way by its slides), the
    crank turned, the run to the opened gates and the citadel's door into the Outer Facility; kept over facility."""

    SAVED = {'map': DUSK_LOWER,
             'journal': dict(KeeningSoldTests.SAVED['journal']),
             'items': dict(KeeningSoldTests.SAVED['items'], dwemer_cuirass=0, sc_leaguestep=0,
                           sc_warriorsblessing=1, sc_purityofbody=1, potion_local_liquor_01=2, p_restore_health_q=2,
                           **{'amulet of 6th house': 0, 'gold_001': saved_gold(FACILITY)})}

    def run_facility(self, **kw):
        ladder_chain(FACILITY)   # the chain to rung 80, refused by name while an entry on it is missing
        return FacilityRun(quest=FACILITY, total=FACILITY_STEPS, saved=kw.pop('saved', self.SAVED), opened=True,
                           **kw).log()

    def texts(self, quest=FACILITY):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (quest + '.awdbg'))]

    def legs(self, stage):
        """{leg number: its road points (X, Y, Z)} of the road stage STAGE's legs of points"""
        out, cur = {}, None
        for t in self.texts():
            m = re.match(r'^echo ladder (\w+): leg (\d+) of \d+, ', t)
            if m:
                cur = int(m.group(2)) if m.group(1) == stage else None
                if cur:
                    out[cur] = []
            p = tql.POINT.match(t)
            if p and cur:
                out[cur].append(tuple(int(v) for v in p.group(1, 2, 3)))
        return out

    def test_the_waypoint_starts_from_rung_79s_save(self):
        import macro_library as ml
        e = ml.Library(ROOT).get(FACILITY)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'keening_sold', 'from': KEENING_SOLD,
                                                'file': True})
        self.assertEqual(e['header']['saves'], ['facility'])
        self.assertEqual((e['header']['kind'], e['header']['shortcuts']), ('waypoint-assisted', ['waypoint']))
        self.assertEqual(ladder_chain(FACILITY)[-2:], [KEENING_SOLD, FACILITY])
        texts = self.texts()
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for t in texts if t.startswith('echo ladder ')]
        self.assertEqual([m for i, m in enumerate(marks) if not i or marks[i - 1] != m],
                         [s['id'] for s in ql.QUESTS[FACILITY]['stages']])
        self.assertEqual(sum(1 for t in texts if not t.startswith('on ')), FACILITY_STEPS)
        self.assertFalse([t for t in texts if t.startswith(('dbg fly', 'dbg travel', 'dbg tp', 'coc ', 'coe ',
                                                            'dbg inventory use', 'dbg consume', 'dbg equip', 'set ',
                                                            'player->additem', 'player->removeitem', 'dbg lock',
                                                            'noclip', 'chim actors'))])
        self.assertFalse([t for t in texts if 'p_levitation' in t and not t.startswith('assert item ')])

    def test_the_start_reads_what_rung_79_kept_and_holds_the_floor(self):
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_keening_sold.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_keening_sold.awdbg')]
        # the start's wait on the purse is the keep's read of it (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76)
        start += [re.sub(r'^waitfor (item gold_001 >= \d+) timeout \d+$', r'assert \1', t) for t in start]
        for line in [t for t in kept if t.startswith(('assert map ', 'assert journal ', 'assert bounty ',
                                                      'assert item '))]:
            self.assertIn(line, start)
        self.assertIn('assert map %s' % DUSK_LOWER, start)
        # the floor is what the rung pays: the prongs on Dronos Llervu's page and the four donations, no income
        self.assertIn(FACILITY, GOLD_FLOORS)
        floor = gold_floor(FACILITY, 'start')
        self.assertEqual(floor, 35 * len(ql.FIGHT_PILLARS) + paid('dronos llervu', 'repair_prongs', 1, FACILITY))
        self.assertEqual(floor, 146)
        self.assertEqual([t for t in self.texts() if re.match(r'^(assert|waitfor) item gold_001 ', t)],
                         ['waitfor item gold_001 >= %d timeout 10' % floor])
        self.assertEqual(saved_gold(FACILITY), 902)
        # the healing reflex, which no save keeps, set before the first road leg
        texts = self.texts()
        self.assertEqual(texts[texts.index('dbg autoheal 50 any') + 1], 'waitfor line "dbg autoheal: on: " timeout 10')
        self.assertLess(texts.index('dbg autoheal 50 any'), texts.index('dbg logtofile r80-dronosbuy'))

    def test_the_purchase_and_the_pillars_are_rung_75s(self):
        stages = {s['id']: s for s in ql.QUESTS[FACILITY]['stages']}
        blessed = {s['id']: s for s in ql.QUESTS[BLESSED]['stages']}
        for sid in ('repair', 'templeroad') + ql.FIGHT_PILLARS:
            self.assertEqual(stages[sid], blessed[sid], sid)
        # Dronos Llervu paid for rung 79's cuirass from his purse just before: his gold is not his record's here
        self.assertNotIn('merchant_gold', stages['dronosbuy'])
        self.assertEqual(dict(stages['dronosbuy'], merchant_gold=1050), blessed['dronosbuy'])
        texts = self.texts()
        self.assertIn('dbg logtofile r80-dronosbuy', texts)
        self.assertIn('dbg logtofile r75-dronosbuy', self.texts(BLESSED))
        self.assertLess(texts.index('dbg barter buy repair_prongs 1'), texts.index('dbg logtofile r80-repair'))

    def test_the_way_out_and_the_road_are_rungs_76_77_and_78s(self):
        texts = self.texts()
        fence = self.texts(GHOSTFENCE)

        def part(lines, a, b):
            return lines[[i for i, t in enumerate(lines) if t.startswith(a)][0]:
                         [i for i, t in enumerate(lines) if t.startswith(b)][0]]
        gate = [t.replace('r76-', 'r80-') for t in part(fence, 'echo ladder gatepass: leg 1 ', 'echo ladder shrine: ')]
        self.assertEqual(part(texts, 'echo ladder gatepass: leg 1 ', 'echo ladder citadelroad: leg 1 '), gate)
        self.assertEqual([s.get('levers') for s in ql.QUESTS[FACILITY]['stages'] if s['id'] == 'gatepass'],
                         [{1: SOUTH_SWITCH, 3: INNER_SWITCH}])
        citadel = self.legs('citadelroad')
        self.assertEqual(sorted(citadel), list(range(1, 13)))
        self.assertEqual(tuple(len(citadel[k]) for k in range(1, 13)), CITADELROAD_POINTS)
        self.assertEqual(tuple(citadel[k][-1] for k in range(1, 13)), CITADELROAD_ENDS)
        rim = self.legs('rimroad')
        self.assertEqual(tuple(len(rim[k]) for k in range(1, 6)), ODROSALROAD_POINTS[:5])
        self.assertEqual(tuple(rim[k][-1] for k in range(1, 6)), ODROSALROAD_ENDS[:5])

    def test_the_crater_is_six_legs_from_the_north_rim_to_the_crank(self):
        crater = self.legs('craterroad')
        self.assertEqual(tuple(len(crater[k]) for k in range(1, 7)), CRATERROAD_POINTS)
        self.assertEqual(tuple(crater[k][-1] for k in range(1, 7)), CRATERROAD_ENDS)
        for k, points in crater.items():
            for x, y, _ in points:
                self.assertIn('%d,%d' % (x // 8192, y // 8192), ROAD_MAPS, (k, x, y))
        # it starts at the rim's end and ends in the crank's reach of the path grid
        x, y, _ = crater[6][-1]
        cx, cy = 19403.8, 69113.1
        self.assertLess(((x - cx) ** 2 + (y - cy) ** 2) ** 0.5, 200)
        self.assertEqual([s['legs'] for s in ql.QUESTS[FACILITY]['stages'] if s['id'] == 'craterroad'], [6])

    def test_each_slide_down_is_named_above_its_point_and_under_the_fall_line(self):
        found, leg = [], 0
        raw = (ROOT / 'tests' / 'macros' / (FACILITY + '.awdbg')).read_text(encoding='utf-8').split('\n')
        at = [i for i, t in enumerate(raw) if t.startswith('echo ladder craterroad: leg 1 ')][0]
        for i, t in enumerate(raw[at:], at):
            m = re.match(r'^echo ladder craterroad: leg (\d+) of 6, ', t)
            if m:
                leg = int(m.group(1))
            d = re.match(r'^# DESCENT (\d+) units down', t)
            if d:
                below = [x for x in raw[i:] if x.startswith('call quests/main/seg_road_point ')][0]
                found.append((leg, int(d.group(1)), tuple(int(v) for v in below.split()[-3:])))
        self.assertEqual(found, [(k, units, low) for k, units, _, low in CRATER_DESCENTS])
        self.assertTrue(all(units < FALL_DAMAGE_MIN for _, units, _ in found))

    def test_the_crank_then_the_run_then_the_door_in_the_gates_time(self):
        texts = self.texts()
        part = texts[texts.index('echo ladder citadelgate: leg 1 of 3, the crank of Dagoth Ur\'s citadel turned, '
                                 'reference %d: its two gates swing open' % CRANK):]
        way = [t for t in part if t.startswith(('dbg goto ', 'dbg interact '))]
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x],
                         ['dbg interact ref %d walk path' % CRANK] +
                         ['dbg goto point %d %d %d run path' % p for p in GATE_RUN] +
                         ['dbg interact ref %d walk path' % CITADEL_DOOR])
        # no walk to the door polled before its use: the gates stand open from 6 s to 12 s after the crank
        self.assertFalse([t for t in part if t.startswith('dbg goto ref %d ' % CITADEL_DOOR)])
        self.assertEqual([s.get('levers') for s in ql.QUESTS[FACILITY]['stages'] if s['id'] == 'citadelgate'],
                         [{1: CRANK}])
        x0, y0, _ = CRATERROAD_ENDS[-1]
        run = sum(((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5 for a, b in zip(((x0, y0, 0),) + GATE_RUN, GATE_RUN))
        self.assertLess(run, 1200)

    def test_each_place_row_is_its_map(self):
        import macro_library as ml
        e = ml.Library(ROOT).get(FACILITY)
        refs = {p.get('ref'): p for p in e['header']['place'] if p.get('ref')}
        for ref, mp in ((271503, DUSK_LOWER), (271109, DUSK), (TEMPLE_TO_DAWN, TEMPLE), (TOWER_OUT, TOWER_OF_DAWN),
                        (SOUTH_SWITCH, 'vf1184'), (INNER_SWITCH, 'vf1184'), (CRANK, 'vf1188'), (CITADEL_DOOR, 'vf1188')):
            self.assertEqual(refs[ref]['map'], mp, ref)
        rows = {p['object']: p for p in e['header']['place'] if p.get('object', '').endswith(' end')}
        for k, (x, y, _) in enumerate(CRATERROAD_ENDS, 1):
            row = rows['craterroad leg %d end' % k]
            cell = '%d,%d' % (x // 8192, y // 8192)
            self.assertEqual((row['map'], row['cell']), (ROAD_MAPS[cell], cell))
        self.assertTrue([p for p in e['header']['place'] if p.get('map') == FACILITY_OUTER])

    def test_the_rung_passes_on_foot_into_the_outer_facility(self):
        lines = self.run_facility()
        v, line = judge(lines)
        self.assertEqual(worded(line).split(';')[:2], ['QUEST RESULT PASS: steps 0 to 9 held',
                                                       ' the road 35 legs, 35 without a teleport'],
                         '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        said = dict((s, d) for s, _, ok, d in v.report if ok)
        self.assertIn('leg 1 the switch %d used: interact: done: lever moved: ex_dwrv_crank_dagoth' % CRANK,
                      said['citadelgate'])
        self.assertIn('load carried: facilitykept (', line)
        self.assertIn('purchases played: dronosbuy (1 repair_prongs from Dronos Llervu for 6 gold)', line)
        self.assertEqual(v.loads[0][0], 'facilitykept')
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/facility.aws',
            'dbg loadgame: loading file saves/files/facility.aws', 'Game restored: Hors.'])
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        self.assertEqual([gold[0], gold[-1]], [902, 902 - 146])

    def test_a_crank_that_moves_nothing_fails_the_gate_leg(self):
        lines = self.run_facility(jammed=True)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage citadelgate', line)
        self.assertIn('leg 1 of 3', line)

    def test_a_walk_stopped_at_the_band_fails_craterroad_leg_5_by_name(self):
        lines = self.run_facility(steep=True)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage craterroad', line)
        self.assertIn('leg 5 of 6', line)
        self.assertFalse([x for x in lines if x.startswith('interact: start: ') and str(CRANK) in x])

    def test_the_blessings_are_renewed_and_read_back_after_the_load(self):
        lines = self.run_facility()
        load = lines.index([x for x in lines if x.startswith('dbg loadgame: ')][0])
        for spell in ("vivec's fury", 'spirit of nerevar', "rilm's grace", "roris' bloom"):
            self.assertTrue([x for x in lines[load:] if x.lower() == 'getspelleffects %s -> 1' % spell], spell)
        v, line = judge(self.run_facility(dropped=True))
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('facilitykept', line)

    def test_a_load_over_the_limit_fails_the_kept_stage_by_name(self):
        v, line = judge(self.run_facility())
        stage, load, strength = v.loads[0]
        self.assertEqual((stage, strength), ('facilitykept', 60))
        weak = int(load // 5)
        self.assertLess(5 * weak, load)
        v, line = judge(self.run_facility(strength=weak))
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage facilitykept', line)
        self.assertIn('the load %.2f over the capacity %d (Strength %d x 5)' % (load, 5 * weak, weak), line)
        self.assertIn('sunder (40)', line)
        self.assertIn('keening (9)', line)

    def test_a_save_without_the_tools_or_a_purse_under_the_floor_stops_at_the_start(self):
        for items in ({'keening': 0}, {'sunder': 0}, {'wraithguard': 0}, {'dwemer_cuirass': 1},
                      {'gold_001': 145}):
            with self.subTest(items=items):
                saved = dict(self.SAVED, items=dict(self.SAVED['items'], **items))
                lines = self.run_facility(saved=saved)
                v, line = judge(lines)
                self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
                self.assertIn('(stage start', line)
                self.assertIn(list(items)[0], line)
                self.assertFalse([x for x in lines if x.startswith('barter: buy: done: ')])

    def test_the_rung_is_named_in_the_chart_on_the_way_to_the_citadels(self):
        import macro_library as ml
        self.assertEqual(ml.chart_cover(ql).get(FACILITY, set()), set())
        row = [r for r in ql.CHART if r['id'] == 'citadels'][0]
        checks = {c['id']: c['rungs'] for c in row['checks']}
        self.assertEqual(checks['citadel'], (FACILITY,))


# rung 81's places (Morrowind.esm; an interior place is the master's over 4, tools/place_refs.py): the Facility's doors
# down (door_dwrv_load00 211139 in the Outer Facility, to 8 -32 88 in the Inner; door_dwrv_load00 211213 in the Inner,
# to 132.9 239.2 469.1 in the Lower; door_cavern_doors10 257763 in the Lower, to 4041 5482 14336 in the Facility
# Cavern), the rooms' creatures that attack on sight (Fight 90, the bonelord's 100), Dagoth Ur's first body (dagoth_ur_1
# 258093, level 35, health 300, Fight 40) and the two stone doors his death turns (akula door a at Z 90, akula door b at
# Z 0; his script DagothUrCreature1 turns them by Rotate Z 10 and -10 a second for 4.5 s)
FACILITY_INNER, FACILITY_LOWER, FACILITY_CAVERN = (ql.MAPS['facility inner'], ql.MAPS['facility lower'],
                                                   ql.MAPS['facility cavern'])
ROOMS[FACILITY_INNER] = 'Dagoth Ur, Inner Facility'
ROOMS[FACILITY_LOWER] = 'Dagoth Ur, Lower Facility'
ROOMS[FACILITY_CAVERN] = 'Dagoth Ur, Facility Cavern'
DOWN_OUTER, DOWN_INNER, DOWN_LOWER = ql.FACILITY_DOORS
UR = ql.DAGOTH_UR_FIRST
PLACES[DOWN_OUTER] = ('door', 'door_dwrv_load00', FACILITY_OUTER, None, None, '0 -1240 -312', None)
BEHIND[DOWN_OUTER] = (FACILITY_INNER, 'map %s, Interior, cell "Dagoth Ur, Inner Facility", local 2 -8 22, facing S'
                      % FACILITY_INNER)
PLACES[DOWN_INNER] = ('door', 'door_dwrv_load00', FACILITY_INNER, None, None, '264 -944 -216', None)
BEHIND[DOWN_INNER] = (FACILITY_LOWER, 'map %s, Interior, cell "Dagoth Ur, Lower Facility", local 33 60 117, facing S'
                      % FACILITY_LOWER)
PLACES[DOWN_LOWER] = ('door', 'door_cavern_doors10', FACILITY_LOWER, None, None, '16 -872 72', None)
BEHIND[DOWN_LOWER] = (FACILITY_CAVERN, 'map %s, Interior, cell "Dagoth Ur, Facility Cavern", local 1010 1370 3584, '
                                      'facing S' % FACILITY_CAVERN)
PLACES[UR] = ('creature', 'dagoth_ur_1', FACILITY_CAVERN, None, None, '966 988 3542', None)
FACILITY_FOES = {FACILITY_OUTER: ((210994, 'Dagoth Vaner', 'dagoth vaner'), (210995, 'Dagoth Ienas', 'dagoth ienas')),
                 FACILITY_INNER: ((234389, 'Dagoth Drals', 'dagoth drals'), (234392, 'Dagoth Rather', 'dagoth rather'),
                                  (234393, 'Greater Bonewalker', 'bonewalker_greater')),
                 FACILITY_LOWER: ((234627, 'Dagoth Muthes', 'dagoth muthes'), (234628, 'Bonelord', 'bonelord'),
                                  (471813, 'Dagoth Gilvoth', 'dagoth gilvoth'))}
UR_SCROLLS = {'sc_warriorsblessing': ("Scroll of Warrior's Blessing", 1), 'sc_purityofbody': ('Scroll of Purity of Body',
                                                                                              2)}
# his talk (tools/quest_ladder.py _UR_TALK_MASTER): parting words to their end, his final questions each answered with
# the page's first row, the last answer the second row (setfight 90, Journal C3_DestroyDagoth 5), goodbye
UR_TALKS = (
    ('parting words', 872112015739415948, []),
    ('parting words', 2038308431655529886, []),
    ('parting words', 1242484951770522450, []),
    ('final questions', 22753549287659774, []),
    ('final questions', 309361049185221584, []),
    ('final questions', 52072529196855721, []),
    ('final questions', 161812158673301622, []),
    ('final questions', 1908263561298011864, []),
    ('final questions', 3183226707231774121, []),
    ('final questions', 2571748642982115907, a2_4('C3_DestroyDagoth', 5, 'I found Dagoth Ur, and spoke with him.')),
    (None, -1, []),
)
DAGOTH_STEPS = 342   # tools/macro_library.py expands rung 81 to that many steps (each until's body once)


class DagothRun(FacilityRun):
    """FacilityRun from just inside the Outer Facility, Keening, Sunder and Wraithguard carried: Wraithguard's equip sets
    the global wraithguardEquipped, which aw_mwscript_status call getglobal reads (UNGUARDED: it stays 0); the
    Facility's doors down (PLACES, BEHIND), each room's creatures attacking on the first walk to its door and fought
    back by dbg fightallhostiles (FACILITY_FOES); Dagoth Ur walked to and spoken with (UR_TALKS); the scrolls read
    (UR_SCROLLS; Purity of Body: the health back to its maximum) and the sujamma drunk; his fight in slices of 5 s (dbg
    npcattack ... limit 5: BLOW health dealt and TAKEN taken a slice, his 300 health), his death's script (his body
    disabled, STANDING: never; the stone doors turned) and his death kept by the save."""

    def __init__(self, unguarded=False, blow=60, taken=20, standing=False, **kw):
        kw.setdefault('talks', UR_TALKS)
        kw.setdefault('health', 70)
        super().__init__(**kw)
        self.unguarded, self.blow, self.taken, self.standing = unguarded, blow, taken, standing
        self.most, self.ur_health, self.ur_dead, self.guard = self.health, 300, False, False
        self.waiting = set(FACILITY_FOES)

    def command(self, text, n):
        g = self.game
        m = re.match(r'^dbg goto ref (\d+) walk path$', text)
        if m and int(m.group(1)) in ql.FACILITY_DOORS and g['map'] in self.waiting:
            self.waiting.discard(g['map'])     # the room's creatures attack on sight
            out = super().command(text, n)
            g['hostile'] = True
            return [out[0], 'goto: done: failed: interrupted: a hostile creature attacks; at map %s' % g['map']]
        if text.startswith('dbg fightallhostiles') and g['map'] in FACILITY_FOES and g.get('hostile'):
            g['hostile'] = False
            foes = FACILITY_FOES[g['map']]   # their blows' health back by the reflex's potions
            return (['dbg fightallhostiles: enemy %d: %s (reference %d, creature), %d units away' % (i, name, ref, 200 + 100 * i)
                     for i, (ref, name, _) in enumerate(foes, 1)] +
                    ['Event: Death (id: %s, reference %d)' % (oid, ref) for ref, _, oid in foes] +
                    ['dbg fightallhostiles: OK: all enemies down after %d.0 s: %d enemies, %d killed, 0 failed: %d '
                     'swings, %d hits, %d misses, %d health dealt, %d taken, 2 blocked, 1 heals; once' % (
                         60 * len(foes), len(foes), len(foes), 30 * len(foes), 20 * len(foes), 10 * len(foes),
                         250 * len(foes), 10 * len(foes))])
        if text == 'dbg inventory equip wraithguard':
            out = super().command(text, n)
            self.guard = bool(out) and out[0].startswith('inventory: equip: done: ')
            return out
        if text == 'aw_mwscript_status call getglobal wraithguardEquipped':   # aw_mwhost.c: wraithguardScript sets it
            on = int(self.guard and not self.unguarded)
            return ['dbg mwscript call getglobal: wraithguardEquipped = %d (data start %s)' % (
                on, 'changed' if on else 'same')]
        if text == 'dbg ready weapon' and g.get('right') == 'sunder':
            return ['dbg ready: weapon: OK in 0.6 s (1 step): readied: weapon Sunder (sunder)']
        m = re.match(r'^aw_magic select (\S+)$', text)
        if m and m.group(1) in UR_SCROLLS:   # aw_icons.c AW_MagicCommand; the item's selection puts the weapon away
            if g['items'].get(m.group(1), 0) < 1:
                return ['Cannot select that: not an owned Cast Once / Cast When Used item.']
            self.selected, g['right'] = m.group(1), None
            return ['Selected magic item: %s.' % UR_SCROLLS[m.group(1)][0]]
        if text == 'dbg cast now' and getattr(self, 'selected', None) in UR_SCROLLS:   # aw_cast.c use_item
            oid = self.selected
            if g['items'].get(oid, 0) < 1:
                return []
            g['items'][oid] -= 1
            if oid == 'sc_purityofbody':
                self.health = self.most
            return ['Used %s (cast once): %d effects, %d left.' % (UR_SCROLLS[oid][0], UR_SCROLLS[oid][1],
                                                                  g['items'][oid])]
        if text == 'aw_inventory use "potion_local_liquor_01"':   # aw_alchemy.c: the drink and its lines
            have = g['items'].get('potion_local_liquor_01', 0)
            if have < 1:
                return ['Diagnostic use refused: not carried.']
            g['items']['potion_local_liquor_01'] = have - 1
            return ['DIAGNOSTIC use potion_local_liquor_01: done.',
                    'Event: Item removed (id: potion_local_liquor_01, count 1, now %d)' % (have - 1)]
        if text == 'dbg interact ref %d walk path' % UR:   # the creature's shown name (its FNAM)
            out = super().command(text, n)
            g['speaker'] = 'Dagoth Ur'
            return [x.replace('(Dagoth_Ur_1, ', '(Dagoth Ur, ') for x in out]
        if text == 'dbg npcattack %d noloot limit 5' % UR:
            first = 'dbg npcattack: Dagoth Ur (reference %d, dagoth_ur_1), 80 units away; the limit 5 s' % UR
            at = 'dbg npcattack: at map %s, Interior, cell "Dagoth Ur, Facility Cavern", local 975 1000 3542, facing ' \
                 'S; Dagoth Ur at 966 988 3542' % FACILITY_CAVERN
            self.ur_health -= self.blow
            self.health -= self.taken
            sums = '3 swings, %d hits, %d misses, %d health dealt, %d taken, 0 blocked, 0 heals; normal play' % (
                2 if self.blow else 0, 1 if self.blow else 3, self.blow, self.taken)
            if self.ur_health > 0:
                return [first, 'dbg npcattack: FAILED: Dagoth Ur (reference %d) stopped at the limit after 5.0 s: %s'
                        % (UR, sums), at]
            self.ur_dead, g['hostile'] = True, False
            return [first, 'Event: Death (id: dagoth_ur_1, reference %d)' % UR,
                    'dbg npcattack: OK: Dagoth Ur (reference %d) killed after 4.0 s: %s' % (UR, sums), at]
        if text == '"dagoth_ur_1"->gethealth':
            return ['gethealth -> %d' % max(self.ur_health, 0)]
        if text == '"dagoth_ur_1"->getdisabled':   # aw_mwhost.c console: the object's disabled flag
            return ['getdisabled -> %d' % int(self.ur_dead and not self.standing)]
        m = re.match(r'^"akula door (a|b)"->getangle z$', text)
        if m:   # aw_mwhost.c console: "getangle z -> N"; his death turns them 45 degrees
            turned = 45 if self.ur_dead and not self.standing else 0
            return ['getangle z -> %g' % (90 + turned if m.group(1) == 'a' else -turned)]
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' (timeout|tries) [0-9.]+$', '', cond)
        if c in ('dead "dagoth_ur_1"', 'alive "dagoth_ur_1"'):
            ok = self.ur_dead if c.startswith('dead') else not self.ur_dead
            return ok, 'dagoth_ur_1: %s' % ('dead (dead count 1)' if self.ur_dead else 'alive (dead count 0)')
        m = re.match(r'^health (<|>|<=|>=|=|!=) (\d+)$', c)
        if m:   # aw_exec_values.c game_value: the current health of the character sheet
            num = float(m.group(2))
            ok = {'=': self.health == num, '>': self.health > num, '>=': self.health >= num, '<': self.health < num,
                  '<=': self.health <= num, '!=': self.health != num}[m.group(1)]
            return ok, 'health %d of %d' % (self.health, self.most)
        return super().condition(cond, out)


class DagothTests(unittest.TestCase):
    """Rung 81 as a waypoint entry (quests/main/from_facility_to_dagoth_ur): from the named save facility just inside
    the Outer Facility, Wraithguard put on and its global read before Sunder is taken up, the Facility's three doors
    down walked (its creatures fought back where they attack), Dagoth Ur walked to and spoken with to the end of his
    questions (C3_DestroyDagoth 5), the Scroll of Warrior's Blessing read and the two sujamma drunk, his first body
    fought to its death in slices of 5 s (the Scroll of Purity of Body read under 25 health), his body read disabled;
    kept over dagoth_ur_defeated."""

    SAVED = {'map': FACILITY_OUTER,
             'journal': dict(FacilityTests.SAVED['journal']),
             'items': dict(FacilityTests.SAVED['items'], gold_001=saved_gold(DAGOTH_UR))}

    def run_dagoth(self, **kw):
        ladder_chain(DAGOTH_UR)   # the chain to rung 81, refused by name while an entry on it is missing
        return DagothRun(quest=DAGOTH_UR, total=DAGOTH_STEPS, saved=kw.pop('saved', self.SAVED), opened=True,
                         **kw).log()

    def texts(self):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (DAGOTH_UR + '.awdbg'))]

    def fails(self, stage, **kw):
        lines = self.run_dagoth(**kw)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage %s' % stage, line)
        return lines, line

    def test_the_waypoint_starts_from_rung_80s_save(self):
        import macro_library as ml
        e = ml.Library(ROOT).get(DAGOTH_UR)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'facility', 'from': FACILITY, 'file': True})
        self.assertEqual(e['header']['saves'], ['dagoth_ur_defeated'])
        self.assertEqual((e['header']['kind'], e['header']['shortcuts']), ('waypoint-assisted', ['waypoint']))
        self.assertEqual(ladder_chain(DAGOTH_UR)[-2:], [FACILITY, DAGOTH_UR])
        texts = self.texts()
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for t in texts if t.startswith('echo ladder ')]
        self.assertEqual([m for i, m in enumerate(marks) if not i or marks[i - 1] != m],
                         [s['id'] for s in ql.QUESTS[DAGOTH_UR]['stages']])
        self.assertEqual(sum(1 for t in texts if not t.startswith('on ')), DAGOTH_STEPS)
        # nothing stands in for the player: the only words of the shortcut list are the fight with the player's own
        # keys and the Magic and inventory windows' own keys
        self.assertEqual({' '.join(t.split()[:2]) for t in shortcuts(texts)},
                         {'dbg npcattack', 'dbg magic', 'dbg inventory'})
        # (the Magic list's read-out of the player's active effects casts nothing: QUEST-VERDICT-CAST-EFFECT-UNREAD-76
        # reads the blessing's effect with it, tools/macro_library.py's force-cast rule leaves it out the same way)
        self.assertFalse([t for t in texts if t not in ql.SPELL_LIST and (
                          t.startswith(('dbg fly', 'dbg travel', 'dbg tp', 'coc ', 'coe ', 'dbg cast', 'dbg consume',
                                        'dbg equip', 'set ', 'player->additem', 'player->removeitem', 'dbg lock',
                                        'noclip', 'chim actors', 'aw_inventory', 'aw_magic', 'dbg god', 'dbg vanish'))
                          or '->set' in t.lower() or '->mod' in t.lower() or '->equip' in t.lower()
                          or 'setjournalindex' in t.lower() or ' call journal ' in t.lower())])
        self.assertEqual(len([t for t in texts if t in ql.SPELL_LIST]), 2)
        self.assertFalse([t for t in texts if 'p_levitation' in t and not t.startswith('assert item ')])
        # no gold check: the rung buys nothing; the ledger carries rung 80's purse through
        self.assertFalse([t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)])
        self.assertEqual(dict(ledger(DAGOTH_UR))[DAGOTH_UR], [])
        self.assertEqual(saved_gold(DAGOTH_UR), saved_gold(FACILITY) - 146)
        self.assertNotIn(DAGOTH_UR, GOLD_FLOORS)
        for log in ('start', 'arm', 'facilityroad-leg1', 'facilityroad-leg2', 'facilityroad-leg3', 'dagothur',
                    'blessing', 'sujamma', 'firstbody', 'urkept'):
            self.assertIn('dbg logtofile r81-%s' % log, texts)

    def test_the_start_reads_what_rung_80_kept_and_sets_the_healing_reflex(self):
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_facility.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_facility.awdbg')]
        for line in [t for t in kept if t.startswith(('assert map ', 'assert journal ', 'assert bounty ',
                                                      'assert item '))]:
            self.assertIn(line, start)
        self.assertIn('assert map %s' % FACILITY_OUTER, start)
        self.assertIn('assert journal C3_DestroyDagoth = 0', start)
        texts = self.texts()
        self.assertLess(texts.index('dbg autoheal 50 any'), texts.index('dbg goto ref %d walk path' % DOWN_OUTER))
        self.assertEqual(texts[texts.index('dbg autoheal 50 any') + 1], 'waitfor line "dbg autoheal: on: " timeout 10')

    def test_wraithguard_is_on_and_its_global_read_before_sunder_is_taken_up(self):
        texts = self.texts()
        guard = texts.index('dbg inventory equip wraithguard')
        read = texts.index('aw_mwscript_status call getglobal wraithguardEquipped')
        until = texts.index('until line " = 1 (data start " tries 5')
        sunder = [i for i, t in enumerate(texts) if t == 'dbg inventory equip sunder']
        self.assertLess(guard, read)
        self.assertLess(read, until)
        self.assertLess(until, sunder[0])
        self.assertEqual(texts[guard + 1], 'waitfor line "inventory: equip: done: 1 wraithguard " timeout 30')
        # the kept stage reads it again after the load, Sunder still in hand
        kept = texts.index('echo ladder urkept: the tools, the kit and C3_DestroyDagoth 5 over the named save '
                           'dagoth_ur_defeated and its load in the Facility Cavern')
        self.assertIn('aw_mwscript_status call getglobal wraithguardEquipped', texts[kept:])

    def test_the_three_doors_down_and_each_rooms_creatures_are_on_the_place_rows(self):
        import macro_library as ml
        texts = self.texts()
        legs = [t for t in texts if t.startswith('call quests/main/seg_walked_door_leg ')]
        raw = [t for t in (ROOT / 'tests' / 'macros' / (DAGOTH_UR + '.awdbg')).read_text(encoding='utf-8').split('\n')
               if t.startswith('call quests/main/seg_walked_door_leg ')]
        self.assertEqual(legs, [])   # chain_lines expands the calls: the entry's own lines name them
        self.assertEqual([tuple(t.split()[2:7]) for t in raw],
                         [('facilityroad', '1', '3', str(DOWN_OUTER), FACILITY_INNER),
                          ('facilityroad', '2', '3', str(DOWN_INNER), FACILITY_LOWER),
                          ('facilityroad', '3', '3', str(DOWN_LOWER), FACILITY_CAVERN)])
        e = ml.Library(ROOT).get(DAGOTH_UR)
        refs = {p.get('ref'): p for p in e['header']['place'] if p.get('ref')}
        for mp, foes in FACILITY_FOES.items():
            for ref, _, oid in foes:
                self.assertEqual((refs[ref]['map'], refs[ref]['object'].casefold()), (mp, oid), ref)
        for ref, mp in ((DOWN_OUTER, FACILITY_OUTER), (DOWN_INNER, FACILITY_INNER), (DOWN_LOWER, FACILITY_LOWER),
                        (UR, FACILITY_CAVERN), (270745, FACILITY_CAVERN), (270746, FACILITY_CAVERN)):
            self.assertEqual(refs[ref]['map'], mp, ref)

    def test_the_talk_is_the_masters_parting_words_and_final_questions(self):
        texts = self.texts()
        said = tql.answers_asked(texts)
        stage = [s for s in ql.QUESTS[DAGOTH_UR]['stages'] if s['id'] == 'dagothur'][0]
        self.assertEqual(said, [sid for sid, _ in stage['steps']] + ['goodbye'])
        self.assertEqual(len(stage['steps']), len(UR_TALKS) - 1)
        for (sid, topic), (shown, entry, _) in zip(stage['steps'], UR_TALKS):
            self.assertEqual(topic, shown, sid)
            self.assertIn('INFO %d' % entry, stage['master'])
        self.assertEqual(stage['journal'], ('C3_DestroyDagoth', 5))
        # walked to with the weapon put away; his talk before any blow
        self.assertLess(texts.index('dbg ready none'), texts.index('dbg interact ref %d walk path' % UR))
        self.assertLess(texts.index('waitfor journal C3_DestroyDagoth = 5 timeout 10'),
                        texts.index('dbg npcattack %d noloot limit 5' % UR))

    def test_the_blessing_and_the_sujamma_come_after_the_talk_and_before_the_first_blow(self):
        texts = self.texts()
        talk = texts.index('waitfor journal C3_DestroyDagoth = 5 timeout 10')
        scroll = texts.index('dbg magic select sc_warriorsblessing')
        drinks = [i for i, t in enumerate(texts) if t == 'dbg inventory use potion_local_liquor_01']
        blow = texts.index('dbg npcattack %d noloot limit 5' % UR)
        self.assertEqual(len(drinks), 2)
        self.assertTrue(talk < scroll < drinks[0] < drinks[1] < blow)
        # the Purity of Body scroll only between two slices of the fight, under 25 health
        purity = texts.index('dbg magic select sc_purityofbody')
        self.assertLess(blow, purity)
        self.assertEqual(texts[purity - 3:purity], ['if health < 25', 'if health > 0', 'if item sc_purityofbody > 0'])

    def test_the_blessing_reads_its_fortify_attack_on_the_player(self):
        # QUEST-VERDICT-CAST-EFFECT-UNREAD-76: BOOK sc_warriorsblessing's Fortify Attack (effect 117, 10 to 30 for 60 s)
        # read on the player after the use, the item's
        v, line = judge(self.run_dagoth())
        said = [d for s, rung, ok, d in v.report if ok and s == 'blessing']
        self.assertEqual(len(said), 1, '\n'.join(v.lines()))
        self.assertRegex(said[0], r'; on the player after the use \(dbg cast spell list\): Fortify Attack \(effect 117\) '
                                  r'magnitude 20, 5\d s left;')

    def test_a_blessing_that_lands_nothing_fails_its_stage(self):
        lines, line = self.fails('blessing', inert={'blessing'})
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage blessing, outside the ladder): after the use, no Fortify '
                                        'Attack (effect 117) of the item on the player at magnitude 10 to 30 with 1 to 60 '
                                        's left: read none of it'), line)
        self.assertTrue(any(x.startswith("Used Scroll of Warrior's Blessing (cast once): ") for x in lines))

    def test_a_blessing_read_below_its_magnitude_fails_its_stage(self):
        # the record's least is 10: a Fortify Attack of 5 after the use is not this scroll's
        lines = [x.replace(' effect 117 arg -1 magnitude 20 ', ' effect 117 arg -1 magnitude 5 ')
                 for x in self.run_dagoth()]
        v, line = judge(lines)
        self.assertRegex(line, r'^QUEST RESULT FAIL \(stage blessing, outside the ladder\): after the use, no Fortify '
                               r'Attack \(effect 117\) of the item on the player at magnitude 10 to 30 with 1 to 60 s '
                               r'left: read effect 117 arg -1 magnitude 5 5\d s left \(an item\'s\)$')

    def test_the_rung_passes_to_dagoth_urs_first_death(self):
        lines = self.run_dagoth()
        v, line = judge(lines)
        self.assertEqual(worded(line).split(';')[:2], ['QUEST RESULT PASS: steps 0 to 9 held',
                                                       ' the road 3 legs, 3 without a teleport'],
                         '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        fight = [d for s, rung, ok, d in v.report if ok and (s, rung) == ('firstbody', 2)]
        self.assertEqual(len(fight), 1)
        self.assertIn('dbg npcattack: OK: Dagoth Ur (reference %d) killed after ' % UR, fight[0])
        self.assertIn('his body disabled by his death script (GetDisabled 1)', fight[0])
        self.assertIn('load carried: urkept (', line)
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/dagoth_ur_defeated.aws',
            'dbg loadgame: loading file saves/files/dagoth_ur_defeated.aws', 'Game restored: Hors.'])
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        self.assertEqual(set(gold), {saved_gold(DAGOTH_UR)})
        # five slices of 5 s: the scroll read once, when the health fell to 10 after the third
        self.assertEqual(len([x for x in lines if x.startswith('dbg npcattack: at map ')]), 5)
        self.assertEqual(len([x for x in lines if x.startswith('Used Scroll of Purity of Body (cast once): ')]), 1)
        self.assertEqual([x for x in lines if x.startswith('getangle z -> ')],
                         ['getangle z -> 90', 'getangle z -> 0', 'getangle z -> 135', 'getangle z -> -45'])
        self.assertEqual(len([x for x in lines if x == 'getdisabled -> 1']), 2)

    def test_a_wraithguard_that_sets_no_global_stops_the_arm_stage_before_sunder(self):
        lines, line = self.fails('arm', unguarded=True)
        self.assertFalse([x for x in lines if x.startswith('inventory: equip: done: 1 sunder ')])

    def test_a_talk_without_its_journal_fails_the_dagothur_stage(self):
        talks = UR_TALKS[:-2] + ((UR_TALKS[-2][0], UR_TALKS[-2][1], []),) + UR_TALKS[-1:]
        lines, line = self.fails('dagothur', talks=talks)
        self.assertFalse([x for x in lines if x.startswith('dbg npcattack: ')])

    def test_a_fight_that_never_kills_or_a_death_fails_the_firstbody_stage(self):
        lines, line = self.fails('firstbody', blow=0, taken=0)
        self.assertEqual(len([x for x in lines if x.startswith('dbg npcattack: at map ')]), 80)
        lines, line = self.fails('firstbody', change={('waitfor line "dbg npcattack: at map" timeout 30', 2):
                                                      {'event': 'death'}})
        self.assertFalse([x for x in lines if x.startswith('dbg npcattack: OK: ')])

    def test_a_body_left_standing_fails_the_firstbody_stage(self):
        lines, line = self.fails('firstbody', standing=True)
        self.assertIn('getdisabled -> 0', lines)

    def test_a_load_over_the_limit_fails_the_kept_stage_by_name(self):
        v, line = judge(self.run_dagoth())
        stage, load, strength = v.loads[0]
        self.assertEqual((stage, strength), ('urkept', 60))
        weak = int(load // 5)
        lines, line = self.fails('urkept', strength=weak)
        self.assertIn('the load %.2f over the capacity %d (Strength %d x 5)' % (load, 5 * weak, weak), line)
        self.assertIn('sunder (40)', line)

    def test_a_save_without_the_tools_or_the_kit_stops_at_the_start(self):
        for items in ({'keening': 0}, {'sunder': 0}, {'wraithguard': 0}, {'sc_warriorsblessing': 0},
                      {'sc_purityofbody': 0}, {'potion_local_liquor_01': 1}):
            with self.subTest(items=items):
                saved = dict(self.SAVED, items=dict(self.SAVED['items'], **items))
                lines, line = self.fails('start', saved=saved)
                self.assertIn(list(items)[0], line)
                self.assertFalse([x for x in lines if x.startswith('inventory: equip: done: ')])
        saved = dict(self.SAVED, journal=dict(self.SAVED['journal'], C3_DestroyDagoth=5))
        lines, line = self.fails('start', saved=saved)
        self.assertIn('C3_DestroyDagoth', line)

    def test_the_rung_is_named_in_the_chart_with_dagoth_urs_first_body(self):
        import macro_library as ml
        self.assertEqual(ml.chart_cover(ql)[DAGOTH_UR], {('c3_destroydagoth', 5)})
        row = [r for r in ql.CHART if r['id'] == 'citadels'][0]
        checks = {c['id']: c['rungs'] for c in row['checks']}
        self.assertEqual(checks['firstbody'], (DAGOTH_UR,))


# rung 82's places (Morrowind.esm; an interior place is the master's over 4, tools/place_refs.py): the Facility
# Cavern's door into the chamber (door_dwrv_double00 258101, to -96 1280 1824 in Akulakhan's Chamber), the Heart
# (heart_akulakhan 197602, level 1, health 1000, Fight 0, script LorkhanHeart), Dagoth Ur's second body (dagoth_ur_2
# 262014, level 35, Fight 100, script DagothUrCreature2), the three Dreamer Workers (NPC "dreamer worker", level 10,
# Fight 90) and the detector by the bridge (262017, script DagothDoorDetector)
CHAMBER = ql.MAPS['akulakhan chamber']
ROOMS[CHAMBER] = "Akulakhan's Chamber"
HEART = ql.HEART
UR_SECOND = ql.DAGOTH_UR_SECOND
DREAMERS = (234367, 234368, 234371)
PLACES[ql.CHAMBER_DOOR] = ('door', 'door_dwrv_double00', FACILITY_CAVERN, None, None, '1208 944 3552', None)
BEHIND[ql.CHAMBER_DOOR] = (CHAMBER, 'map %s, Interior, cell "Akulakhan\'s Chamber", local -24 320 456, facing N'
                           % CHAMBER)
PLACES[HEART] = ('creature', 'heart_akulakhan', CHAMBER, None, None, '-3 968 -67', None)
LEDGE = (-104, 255, -3)
HEART_STEPS = 202   # tools/macro_library.py expands rung 82 to that many steps (each until's body once)


class HeartRun(DagothRun):
    """DagothRun from the Facility Cavern where Dagoth Ur's first body fell (UR dead, Sunder in hand, Wraithguard on):
    the door into Akulakhan's Chamber (PLACES, BEHIND); the walk to the Heart, a Dreamer Worker under the crosshair
    once (DREAMER) and fought; the Heart's script (LorkhanHeart) in slices of 5 s (dbg npcattack ... limit 5): no blow
    counted until one of Sunder's (its local 0, read by aw_mwscript_status call getlocal; UNSTRUCK: the blows never land,
    HEART-TAKES-NO-BLOW-75), then each of Keening's; past the fourth the global HeartDestroyed set to 1 (FELLS false:
    never) and Dagoth Ur, put on the bridge, fights on (BLOCKS: the walk back is stopped by him first, and dbg
    fightallhostiles kills him, his health held at 200 now); the walk back to the ledge within the detector's reach
    starts EndGame (ENDGAME false: never): C3_DestroyDagoth 20, DestroyBlight -1, Dagoth Ur's health 0. FORGET: the
    save drops the globals (DestroyBlight read back 0, HeartDestroyed 0). TAKEN: the health each slice on the Heart
    costs."""

    def __init__(self, dreamer=True, unstruck=False, fells=True, blocks=True, endgame=True, forget=False, taken=5,
                 **kw):
        super().__init__(taken=taken, **kw)
        self.dreamer, self.unstruck, self.fells, self.blocks, self.endgame, self.forget = (dreamer, unstruck, fells,
                                                                                         blocks, endgame, forget)
        self.ur_dead, self.guard, self.waiting = True, True, set()
        self.game['right'] = 'sunder'
        self.sunder_hit, self.keening_hits, self.destroyed, self.blight, self.ur2_dead = 0, 0, 0, 0, False

    def heart_at(self):
        return 'dbg npcattack: at map %s, Interior, cell "Akulakhan\'s Chamber", local -2 940 -66, facing N; Heart of ' \
               'Lorkhan at -3 968 -67' % CHAMBER

    def command(self, text, n):
        g = self.game
        if text == 'dbg npcattack "dreamer worker" noloot limit 60':
            ref = DREAMERS[0]
            self.health -= 10
            return ['dbg npcattack: Dreamer Worker (reference %d, dreamer worker), 120 units away; the limit 60 s' % ref,
                    'Event: Death (id: dreamer worker, reference %d)' % ref,
                    'dbg npcattack: OK: Dreamer Worker (reference %d) killed after 9.0 s: 6 swings, 4 hits, 2 misses, '
                    '60 health dealt, 10 taken, 1 blocked, 0 heals; normal play' % ref,
                    'dbg npcattack: at map %s, Interior, cell "Akulakhan\'s Chamber", local -140 1790 454, facing N; '
                    'Dreamer Worker at -140 1806 454' % CHAMBER]
        if text == 'dbg npcattack %d noloot limit 5' % HEART:
            hits = 0 if self.unstruck else 2
            self.health -= self.taken
            if hits and g.get('right') == 'sunder':
                self.sunder_hit = 1
            elif hits and g.get('right') == 'keening' and self.sunder_hit:
                self.keening_hits += hits    # each frame of HitOnMe Keening counts one
                if self.keening_hits > 4 and self.fells and not self.destroyed:
                    self.destroyed, g['hostile'] = 1, True   # Dagoth Ur on the bridge fights on
            return ['dbg npcattack: Heart of Lorkhan (reference %d, heart_akulakhan), 60 units away; the limit 5 s'
                    % HEART,
                    'dbg npcattack: FAILED: Heart of Lorkhan (reference %d) stopped at the limit after 5.0 s: 3 swings, '
                    '%d hits, %d misses, %d health dealt, %d taken, 0 blocked, 0 heals; normal play' % (
                        HEART, hits, 3 - hits, 40 * hits, self.taken),
                    self.heart_at()]
        if text == 'aw_mwscript_status call getlocal %d' % HEART:   # aw_mwhost.c: "local 0 = %ld (%g)"
            return ['dbg mwscript call getlocal: ref %d script LorkhanHeart (row 77, 5 locals), local 0 = %d (%d)' % (
                HEART, self.sunder_hit, self.sunder_hit)]
        m = re.match(r'^aw_mwscript_status call getglobal (HeartDestroyed|DestroyBlight)$', text)
        if m:   # aw_mwhost.c: "%s = %g (data start %s)"
            v = self.destroyed if m.group(1) == 'HeartDestroyed' else self.blight
            return ['dbg mwscript call getglobal: %s = %d (data start %s)' % (m.group(1), v, 'changed' if v else 'same')]
        if text == 'dbg ready weapon' and g.get('right') == 'keening':
            return ['dbg ready: weapon: OK in 0.6 s (1 step): readied: weapon Keening (keening)']
        if text.startswith('dbg fightallhostiles') and g['map'] == CHAMBER and g.get('hostile'):
            g['hostile'], self.ur2_dead = False, True   # his health held at 200 with the Heart fallen
            self.health -= 10
            return ['dbg fightallhostiles: enemy 1: Dagoth Ur (reference %d, creature), 150 units away' % UR_SECOND,
                    'Event: Death (id: dagoth_ur_2, reference %d)' % UR_SECOND,
                    'dbg fightallhostiles: OK: all enemies down after 14.0 s: 1 enemy, 1 killed, 0 failed: 9 swings, '
                    '6 hits, 3 misses, 200 health dealt, 10 taken, 1 blocked, 0 heals; once']
        m = tql.POINT.match(text)
        if m and g['map'] == CHAMBER:   # aw_interact.c spot_frame: in a room its local, over the path grid
            x, y, z = (int(v) for v in m.group(1, 2, 3))
            start = 'goto: start: point %d %d %d, map %s (Interior, its local units); by walk over the path grid' % (
                x, y, z, CHAMBER)
            if self.blocks and g.get('hostile'):
                return [start, 'goto: done: failed: blocked: point %d %d %d (an actor in the way: Dagoth Ur, '
                               'reference %d); at map %s, Interior, cell "Akulakhan\'s Chamber", local -8 640 -45, '
                               'facing S; waypoint-assisted; route grid, 3 of 9 points walked' % (
                                   x, y, z, UR_SECOND, CHAMBER)]
            out = [start, 'goto: done: reached: point %d %d %d (walked 760 units in 6 s; 14 from it on the level, '
                          'within a route point\'s reach 28); at map %s, Interior, cell "Akulakhan\'s Chamber", local '
                          '%d %d %d, facing S; waypoint-assisted; route grid, 9 of 9 points walked, 0 seams, 0 side '
                          'steps, 0 times round' % (x, y, z, CHAMBER, x, y + 10, z)]
            if self.destroyed and self.endgame and not self.blight and (x, y, z) == LEDGE:
                self.blight, g['hostile'] = -1, False   # the detector's EndGame (Morrowind.esm)
                out += ['Event: Journal updated (id: C3_DestroyDagoth, index 20)',
                        'Event: Journal notice (text: Your journal has been updated., shown)']
                if not self.ur2_dead:
                    self.ur2_dead = True
                    out.append('Event: Death (id: dagoth_ur_2, reference %d)' % UR_SECOND)
            return out
        m = re.match(r'^dbg loadgame file (\S+)$', text)
        if m and self.forget:   # a save that drops the globals
            self.blight = self.destroyed = 0
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' (timeout|tries) [0-9.]+$', '', cond)
        if c == 'target "Dreamer"':   # aw_exec.c: the NPC under the crosshair, its name (has: any case)
            seen, self.dreamer = self.dreamer, False
            return seen, 'the target: %s' % ('Dreamer Worker (reference %d)' % DREAMERS[0] if seen else 'none')
        if c == 'alive "heart_akulakhan"':
            return True, 'heart_akulakhan: alive (dead count 0)'
        if c in ('dead "dagoth_ur_2"', 'alive "dagoth_ur_2"'):
            ok = self.ur2_dead if c.startswith('dead') else not self.ur2_dead
            return ok, 'dagoth_ur_2: %s' % ('dead (dead count 1)' if self.ur2_dead else 'alive (dead count 0)')
        return super().condition(cond, out)


class HeartTests(unittest.TestCase):
    """Rung 82 as a waypoint entry (quests/main/from_dagoth_ur_to_heart): from the named save dagoth_ur_defeated in the
    Facility Cavern, through the door behind the stone doors into Akulakhan's Chamber and over its path grid to the
    Heart of Lorkhan (a Dreamer Worker in the way fought, Dagoth Ur never: he cannot die while it beats), the Heart
    struck with Sunder in slices of 5 s until its script reads the blow (local 0), then with Keening until the global
    HeartDestroyed reads 1, the walk back off the bridge to the ledge where EndGame runs (C3_DestroyDagoth 20,
    DestroyBlight -1, Dagoth Ur's second body dead); kept over heart_struck."""

    SAVED = {'map': FACILITY_CAVERN,
             'journal': dict(DagothTests.SAVED['journal'], C3_DestroyDagoth=5),
             'items': dict(DagothTests.SAVED['items'], sc_warriorsblessing=0, potion_local_liquor_01=0,
                           gold_001=saved_gold(HEART_STRUCK))}

    def run_heart(self, **kw):
        ladder_chain(HEART_STRUCK)   # the chain to rung 82, refused by name while an entry on it is missing
        return HeartRun(quest=HEART_STRUCK, total=HEART_STEPS, saved=kw.pop('saved', self.SAVED), opened=True,
                        **kw).log()

    def texts(self):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (HEART_STRUCK + '.awdbg'))]

    def fails(self, stage, **kw):
        lines = self.run_heart(**kw)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage %s' % stage, line)
        return lines, line

    def test_the_waypoint_starts_from_rung_81s_save(self):
        import macro_library as ml
        e = ml.Library(ROOT).get(HEART_STRUCK)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'dagoth_ur_defeated', 'from': DAGOTH_UR,
                                                'file': True})
        self.assertEqual(e['header']['saves'], ['heart_struck'])
        self.assertEqual((e['header']['kind'], e['header']['shortcuts']), ('waypoint-assisted', ['waypoint']))
        self.assertEqual(ladder_chain(HEART_STRUCK)[-2:], [DAGOTH_UR, HEART_STRUCK])
        texts = self.texts()
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for t in texts if t.startswith('echo ladder ')]
        self.assertEqual([m for i, m in enumerate(marks) if not i or marks[i - 1] != m],
                         [s['id'] for s in ql.QUESTS[HEART_STRUCK]['stages']])
        self.assertEqual(sum(1 for t in texts if not t.startswith('on ')), HEART_STEPS)
        # nothing stands in for the player: the only words of the shortcut list are the fight with the player's own
        # keys and the inventory window's own keys
        self.assertEqual({' '.join(t.split()[:2]) for t in shortcuts(texts)}, {'dbg npcattack'})
        self.assertFalse([t for t in texts if t.startswith(('dbg fly', 'dbg travel', 'dbg tp', 'coc ', 'coe ', 'dbg cast',
                                                            'dbg consume', 'dbg equip', 'set ', 'player->additem',
                                                            'player->removeitem', 'dbg lock', 'noclip', 'chim actors',
                                                            'aw_inventory', 'aw_magic', 'dbg god', 'dbg vanish',
                                                            'startscript', 'dbg goto ref %d' % UR_SECOND))
                          or '->set' in t.lower() or '->mod' in t.lower() or '->equip' in t.lower()
                          or 'setjournalindex' in t.lower() or ' call journal ' in t.lower()
                          or 'npcattack %d' % UR_SECOND in t or 'dagoth_ur_2" noloot' in t])
        self.assertFalse([t for t in texts if 'p_levitation' in t and not t.startswith('assert item ')])
        # no gold check: the rung buys nothing; the ledger carries rung 81's purse through
        self.assertFalse([t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)])
        self.assertEqual(dict(ledger(HEART_STRUCK))[HEART_STRUCK], [])
        self.assertEqual(saved_gold(HEART_STRUCK), saved_gold(DAGOTH_UR))
        self.assertNotIn(HEART_STRUCK, GOLD_FLOORS)
        for log in ('start', 'chamberroad-leg1', 'chamberroad-leg2', 'heart', 'endgame', 'heartkept'):
            self.assertIn('dbg logtofile r82-%s' % log, texts)

    def test_the_start_reads_what_rung_81_kept_and_sets_the_healing_reflex(self):
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_dagoth_ur.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_dagoth_ur_defeated.awdbg')]
        for line in [t for t in kept if t.startswith(('assert map ', 'assert journal ', 'assert bounty ',
                                                      'assert item '))]:
            self.assertIn(line, start)
        self.assertIn('waitfor dead "dagoth_ur_1" timeout 10', start)
        self.assertIn('aw_mwscript_status call getglobal wraithguardEquipped', start)
        texts = self.texts()
        self.assertLess(texts.index('dbg autoheal 50 any'), texts.index('dbg goto ref %d walk path' % ql.CHAMBER_DOOR))
        self.assertEqual(texts[texts.index('dbg autoheal 50 any') + 1], 'waitfor line "dbg autoheal: on: " timeout 10')

    def test_the_door_the_chamber_and_the_heart_are_on_the_place_rows(self):
        import macro_library as ml
        raw = [t for t in (ROOT / 'tests' / 'macros' / (HEART_STRUCK + '.awdbg')).read_text(encoding='utf-8').split('\n')
               if t.startswith('call quests/main/seg_walked_door_leg ')]
        self.assertEqual([tuple(t.split()[2:7]) for t in raw],
                         [('chamberroad', '1', '2', str(ql.CHAMBER_DOOR), CHAMBER)])
        e = ml.Library(ROOT).get(HEART_STRUCK)
        refs = {p.get('ref'): p for p in e['header']['place'] if p.get('ref')}
        for ref, mp, oid in ((ql.CHAMBER_DOOR, FACILITY_CAVERN, 'door_dwrv_double00'), (UR, FACILITY_CAVERN, 'dagoth_ur_1'),
                             (270745, FACILITY_CAVERN, 'akula door a'), (270746, FACILITY_CAVERN, 'akula door b'),
                             (HEART, CHAMBER, 'heart_akulakhan'), (UR_SECOND, CHAMBER, 'dagoth_ur_2'),
                             (ql.HEART_DETECTOR, CHAMBER, 'dagoth destroy detector'),
                             (197672, CHAMBER, 'in_dagoth_bridge00')) + tuple(
                (ref, CHAMBER, 'dreamer worker') for ref in DREAMERS):
            self.assertEqual((refs[ref]['map'], refs[ref]['object'].casefold()), (mp, oid), ref)
        self.assertIn('local -104.0 255.0 -3.0', (ROOT / 'tests/macros' / (HEART_STRUCK + '.awdbg')).read_text(
            encoding='utf-8'))

    def test_the_heart_is_struck_with_sunder_until_read_then_with_keening_until_it_falls(self):
        texts = self.texts()
        heart = texts.index('dbg goto ref %d walk path' % HEART)
        slices = [i for i, t in enumerate(texts) if t == 'dbg npcattack %d noloot limit 5' % HEART]
        swap = texts.index('dbg inventory equip keening')
        self.assertEqual(len(slices), 2)
        self.assertTrue(heart < slices[0] < swap < slices[1])
        # each slice is followed by the script's own read: local 0 (sunderHit) with Sunder, HeartDestroyed with Keening
        self.assertEqual(texts[slices[0] + 3], 'aw_mwscript_status call getlocal %d' % HEART)
        self.assertEqual(texts[slices[1] + 3], 'aw_mwscript_status call getglobal HeartDestroyed')
        self.assertEqual(texts[slices[0] - 2:slices[0]], ['until line "locals), local 0 = 1 " tries 24',
                                                          'if health > 0'])
        self.assertEqual(texts[slices[1] - 2:slices[1]], ['until line "HeartDestroyed = 1 (data start " tries 60',
                                                          'if health > 0'])
        self.assertEqual(texts[swap + 1:swap + 4], ['waitfor line "inventory: equip: done: 1 keening " timeout 30',
                                                    'dbg ready weapon', 'waitfor line "(keening)" timeout 30'])
        # Dagoth Ur's second body is never walked to or fought: on the walk in only a Dreamer under the crosshair
        walk = texts[heart:slices[0]]
        self.assertIn('if target "Dreamer"', walk)
        self.assertIn('dbg npcattack "dreamer worker" noloot limit 60', walk)
        self.assertNotIn('if hostile', walk)
        self.assertFalse([t for t in walk if t.startswith('dbg fightallhostiles')])

    def test_the_end_is_begun_off_the_bridge_after_the_heart_falls(self):
        texts = self.texts()
        fell = texts.index('until line "HeartDestroyed = 1 (data start " tries 60')
        walk = texts.index('dbg goto point %d %d %d walk path' % LEDGE)
        self.assertLess(fell, walk)
        after = texts[walk:]
        self.assertLess(after.index('waitfor journal C3_DestroyDagoth = 20 timeout 60'),
                        after.index('waitfor line "DestroyBlight = -1 (data start " timeout 5'))
        self.assertIn('waitfor dead "dagoth_ur_2" timeout 30', after)
        # the ledge is within the detector's reach (DagothDoorDetector: 1200 of the master's units, local x 4; the
        # detector at local -56.3 61.5 -2.7)
        dx, dy = LEDGE[0] - -56.3, LEDGE[1] - 61.5
        self.assertLess(4 * (dx * dx + dy * dy) ** 0.5, 1200)

    def test_the_rung_passes_to_the_end_begun(self):
        lines = self.run_heart()
        v, line = judge(lines)
        self.assertEqual(worded(line).split(';')[:2], ['QUEST RESULT PASS: steps 0 to 9 held',
                                                       ' the road 2 legs, 2 without a teleport'],
                         '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        struck = [d for s, rung, ok, d in v.report if ok and (s, rung) == ('heart', 2)]
        fell = [d for s, rung, ok, d in v.report if ok and (s, rung) == ('heart', 6)]
        self.assertEqual(len(struck), 1)
        self.assertIn('sunder read by its script (LorkhanHeart, local 0 = 1) after 1 slices, 2 hits', struck[0])
        self.assertIn('HeartDestroyed = 1 after 3 slices with keening, 6 hits', fell[0])
        end = [d for s, rung, ok, d in v.report if ok and (s, rung) == ('endgame', 6)]
        self.assertIn('DestroyBlight = -1', end[0])
        self.assertIn('load carried: heartkept (', line)
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/heart_struck.aws',
            'dbg loadgame: loading file saves/files/heart_struck.aws', 'Game restored: Hors.'])
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        self.assertEqual(set(gold), {saved_gold(HEART_STRUCK)})
        # one Dreamer fought on the walk; Dagoth Ur fought only after the Heart fell, where he stood in the way back
        self.assertEqual(len([x for x in lines if x.startswith('dbg npcattack: OK: Dreamer Worker ')]), 1)
        deaths = [x for x in lines if x.startswith('Event: Death (id: dagoth_ur_2, ')]
        self.assertEqual(len(deaths), 1)
        self.assertLess(lines.index([x for x in lines if x.startswith('dbg mwscript call getglobal: HeartDestroyed = 1 ')][0]),
                        lines.index(deaths[0]))

    def test_dagoth_ur_out_of_the_way_back_lets_endgame_kill_him(self):
        lines = self.run_heart(blocks=False)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS'), '\n'.join(v.lines()))
        self.assertFalse([x for x in lines if x.startswith('dbg fightallhostiles: ')])
        self.assertEqual(len([x for x in lines if x.startswith('Event: Death (id: dagoth_ur_2, ')]), 1)

    def test_a_heart_that_takes_no_blow_stops_the_heart_stage_before_keening(self):
        lines, line = self.fails('heart', unstruck=True, taken=0)
        self.assertEqual(len([x for x in lines if x.startswith('dbg npcattack: FAILED: Heart of Lorkhan ')]), 24)
        self.assertFalse([x for x in lines if x.startswith('inventory: equip: done: 1 keening ')])

    def test_a_heart_that_never_falls_stops_the_heart_stage(self):
        lines, line = self.fails('heart', fells=False, taken=0)
        self.assertTrue([x for x in lines if x.startswith('inventory: equip: done: 1 keening ')])
        self.assertFalse([x for x in lines if x.startswith('goto: start: point ')])

    def test_a_walk_back_without_endgame_fails_the_endgame_stage(self):
        lines, line = self.fails('endgame', endgame=False)
        self.assertIn('evidence step 7 ', line)
        self.assertIn('waitfor journal C3_DestroyDagoth = 20 timeout 60', line)
        self.assertIn('EndGame did not run', line)
        self.assertFalse([x for x in lines if x.startswith('dbg savegame: ')])

    def test_a_save_that_drops_the_hearts_and_endgames_globals_fails_the_kept_stage(self):
        lines, line = self.fails('heartkept', forget=True)
        self.assertIn('dbg mwscript call getglobal: HeartDestroyed = 0 (data start same)', lines)

    def test_a_save_without_the_tools_stops_at_the_start(self):
        for items in ({'keening': 0}, {'sunder': 0}, {'wraithguard': 0}):
            with self.subTest(items=items):
                saved = dict(self.SAVED, items=dict(self.SAVED['items'], **items))
                lines, line = self.fails('start', saved=saved)
                self.assertIn(list(items)[0], line)
                self.assertFalse([x for x in lines if x.startswith('goto: start: ')])
        saved = dict(self.SAVED, journal=dict(self.SAVED['journal'], C3_DestroyDagoth=0))
        lines, line = self.fails('start', saved=saved)
        self.assertIn('C3_DestroyDagoth', line)

    def test_the_rung_is_named_in_the_chart_with_the_heart(self):
        import macro_library as ml
        self.assertEqual(ml.chart_cover(ql)[HEART_STRUCK], {('c3_destroydagoth', 20)})
        row = [r for r in ql.CHART if r['id'] == 'citadels'][0]
        checks = {c['id']: c['rungs'] for c in row['checks']}
        self.assertEqual(checks['heart'], (HEART_STRUCK,))


# Rung 83 (tools/quest_ladder.py QUESTS['quests/main/from_heart_to_the_end']; the masters read 2026-12-22): the chamber's
# doors back to the Facility Cavern (door_dwrv_double00 197772, door_dwrv_double01 197773, both to 4415.1 3900.3 14233.0
# and 4415.1 3868.3 14233.0 of the cavern), Azura's spirit (ACTI azura spirit 425529 at 4037.4 5301.5 14208.0, script
# AzuraEnd) and her ring (CLOT ring of azura 481184 at 4039.3 5281.6 14279.2, script ringAzuraScript)
OUT_DOOR = ql.CHAMBER_DOOR_OUT
SPIRIT, RING = ql.AZURA_SPIRIT, ql.AZURA_RING
PLACES[OUT_DOOR] = ('door', 'door_dwrv_double00', CHAMBER, None, None, '-46 224 457', None)
BEHIND[OUT_DOOR] = (FACILITY_CAVERN, 'map %s, Interior, cell "Dagoth Ur, Facility Cavern", local 1104 975 3558, facing '
                                     'N' % FACILITY_CAVERN)
PLACES[RING] = ('item', 'ring of azura', FACILITY_CAVERN, None, None, '1010 1320 3570', None)
USES[RING] = ['Event: Item added (id: ring of azura, count 1, now 1)']
AZURA_POINT = (1017, 1296, 3552)     # 30 of the cavern's units before her, toward the door the player came by
SPIRIT_LOCAL = (1009.35, 1325.375, 3552.0)
RING_AT = (4039.3, 5281.6, 14279.2)
AZURA_STEPS = 219   # tools/macro_library.py expands rung 83 to that many steps (each until's body once; the save
#                     and load equivalence point and end of SAVE-LOAD-EQUIVALENCE-REGRESSION-76 one echo line each)


class AzuraRun(HeartRun):
    """HeartRun from the ledge off the bridge in Akulakhan's Chamber where rung 82 kept heart_struck (the Heart fallen,
    EndGame run, Dagoth Ur's second body dead, Keening in hand): the door back to the Facility Cavern (PLACES, BEHIND);
    Azura's spirit enabled there (C3_DestroyDagoth 20); the walk to the point before her (SHORT: it stops 300 short),
    within her script's reach the film (absent here, as its line says), her ring enabled (PLACED false: never), C3 50 and
    A1_SleepersAwake 50 (ENDS false: her script never gets there; SLEEPERS false: no Tribunal), the controls given back
    (HELD: never); the ring's place (MOVED: 40 off the master's); a load that disables the untaken ring (CELLCHANGED, as
    MWSCRIPT-CELLCHANGED-ON-LOAD-75 describes); the ring taken by the use."""

    def __init__(self, short=False, placed=True, ends=True, sleepers=True, held=False, moved=False, cellchanged=False,
                 **kw):
        kw.setdefault('taken', 0)
        super().__init__(**kw)
        self.short, self.placed, self.ends, self.sleepers, self.held, self.moved, self.cellchanged = (
            short, placed, ends, sleepers, held, moved, cellchanged)
        self.sunder_hit, self.keening_hits, self.destroyed, self.blight, self.ur2_dead = 1, 6, 1, -1, True
        self.game['right'] = 'keening'
        self.ring_on, self.controls_off, self.at = False, False, None

    def command(self, text, n):
        g = self.game
        if text == '"azura spirit"->getdisabled':   # AzuraEnd enables her at C3_DestroyDagoth 20
            return ['getdisabled -> %d' % int(not (g['map'] == FACILITY_CAVERN and
                                                   g['journal'].get('C3_DestroyDagoth', 0) >= 20))]
        if text == '"ring of azura"->getdisabled':
            return ['getdisabled -> %d' % int(not self.ring_on)]
        m = re.match(r'^(player|"ring of azura")->getpos ([xyz])$', text)
        if m:   # aw_mwhost.c console: "getpos X -> N", the master's units
            i = 'xyz'.index(m.group(2))
            if m.group(1) == 'player':
                v = 4 * (self.at or (1104, 975, 3558))[i]
            else:
                v = RING_AT[i] + (40 if self.moved and i == 0 else 0)
            return ['getpos %s -> %g' % (m.group(2).upper(), v)]
        if text == 'aw_mwscript_status call getplayercontrolsdisabled':
            off = int(self.controls_off)
            return ['dbg mwscript call getplayercontrolsdisabled: done, reads %d (%s); switches off now: mask %d' % (
                off, 'off' if off else 'on', off)]
        m = re.match(r'^player->getitemcount "([^"]+)"$', text)
        if m:   # an id with spaces, as typed
            return ['getitemcount %s -> %d' % (m.group(1), g['items'].get(m.group(1).lower(), 0))]
        m = tql.POINT.match(text)
        if m and g['map'] == FACILITY_CAVERN:   # aw_interact.c spot_frame: in a room its local, over the path grid
            x, y, z = (int(v) for v in m.group(1, 2, 3))
            out = ['goto: start: point %d %d %d, map %s (Interior, its local units); by walk over the path grid' % (
                x, y, z, FACILITY_CAVERN)]
            if self.short:
                self.at = (x + 80, y - 290, z)
                return out + ['goto: done: failed: not reached: point %d %d %d still 300 away after 60 s; at map %s, '
                              'Interior, cell "Dagoth Ur, Facility Cavern", local %d %d %d, facing N; waypoint-assisted; '
                              'route grid, 4 of 9 points walked' % ((x, y, z, FACILITY_CAVERN) + self.at)]
            self.at = (x, y, z)
            out.append('goto: done: reached: point %d %d %d (walked 380 units in 7 s; 12 from it on the level, within '
                       'a route point\'s reach 28); at map %s, Interior, cell "Dagoth Ur, Facility Cavern", local %d %d '
                       '%d, facing N; waypoint-assisted; route grid, 9 of 9 points walked, 0 seams, 0 side steps, 0 '
                       'times round' % (x, y, z, FACILITY_CAVERN, x, y, z))
            # within 250 of her: AzuraEnd takes the controls, plays the film, then ends the quest
            self.controls_off = True
            if self.ends:
                out.append('PlayBink: video mw_end.bik is absent; the script goes on.')
                self.ring_on = self.placed
                out += ['Event: Journal notice (text: Your journal has been updated., shown)',
                        'Event: Journal updated (id: C3_DestroyDagoth, index 50)']
                if self.sleepers:
                    out += ['Event: Journal notice (text: Your journal has been updated., shown)',
                            'Event: Journal updated (id: A1_SleepersAwake, index 50)']
                self.controls_off = self.held
            return out
        m = re.match(r'^dbg loadgame file (\S+)$', text)
        if m and self.cellchanged and g['items'].get('ring of azura', 0) == 0:
            # a broken engine, kept as the case the rung must fail by name: the untaken ring's script read CellChanged 1
            # after the load and disabled it (the interpreter raises none after a load since its fix,
            # tests/test_mwvm_cellchanged_load_native.py)
            self.ring_on = False
        return super().command(text, n)


class AzuraTests(unittest.TestCase):
    """Rung 83 as a waypoint entry (quests/main/from_heart_to_the_end): from the named save heart_struck on the ledge off
    the bridge in Akulakhan's Chamber, back up its path grid to the door the player came in by (197772) into the
    Facility Cavern, and on to Azura's spirit (425529), whose script AzuraEnd takes the controls within 250 of her,
    plays the ending film, enables the Ring of Azura (481184), writes C3_DestroyDagoth 50 and A1_SleepersAwake 50 and
    gives the controls back; the ring read where it was placed, by its reference and place, never from the inventory;
    kept over mainquest_end and its load with the ring in the world, then the ring taken by the use and kept over
    azura_ring."""

    SAVED = {'map': CHAMBER,
             'journal': dict(HeartTests.SAVED['journal'], C3_DestroyDagoth=20),
             'items': dict(HeartTests.SAVED['items'], gold_001=saved_gold(AZURA_END))}

    def run_azura(self, **kw):
        ladder_chain(AZURA_END)   # the chain to rung 83, refused by name while an entry on it is missing
        return AzuraRun(quest=AZURA_END, total=AZURA_STEPS, saved=kw.pop('saved', self.SAVED), opened=True,
                        **kw).log()

    def texts(self):
        return [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (AZURA_END + '.awdbg'))]

    def fails(self, stage, **kw):
        lines = self.run_azura(**kw)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage %s' % stage, line)
        return lines, line

    def test_the_waypoint_starts_from_rung_82s_save(self):
        import macro_library as ml
        e = ml.Library(ROOT).get(AZURA_END)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'heart_struck', 'from': HEART_STRUCK,
                                                'file': True})
        self.assertEqual(e['header']['saves'], ['mainquest_end', 'azura_ring'])
        self.assertEqual((e['header']['kind'], e['header']['shortcuts']), ('waypoint-assisted', ['waypoint']))
        self.assertEqual(ladder_chain(AZURA_END)[-3:], [DAGOTH_UR, HEART_STRUCK, AZURA_END])
        texts = self.texts()
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for t in texts if t.startswith('echo ladder ')]
        self.assertEqual([m for i, m in enumerate(marks) if not i or marks[i - 1] != m],
                         [s['id'] for s in ql.QUESTS[AZURA_END]['stages']])
        self.assertEqual(sum(1 for t in texts if not t.startswith('on ')), AZURA_STEPS)
        # nothing stands in for the player: no fight driver, no teleport, no console act on the world
        self.assertEqual({' '.join(t.split()[:2]) for t in shortcuts(texts)}, set())
        self.assertFalse([t for t in texts if t.startswith(('dbg fly', 'dbg travel', 'dbg tp', 'coc ', 'coe ', 'dbg cast',
                                                            'dbg consume', 'dbg equip', 'set ', 'player->additem',
                                                            'player->removeitem', 'dbg lock', 'noclip', 'chim actors',
                                                            'aw_inventory', 'aw_magic', 'dbg god', 'dbg vanish',
                                                            'startscript', 'dbg npcattack', 'dbg goto ref %d' % SPIRIT))
                          or '->set' in t.lower() or '->mod' in t.lower() or '->equip' in t.lower()
                          or '->enable' in t.lower() or '->activate' in t.lower() or 'playercontrols ' in t.lower()
                          or t.lower().startswith(('aw_mwscript_status call enable', 'aw_mwscript_status call disable'))
                          or 'setjournalindex' in t.lower() or ' call journal ' in t.lower()])
        self.assertFalse([t for t in texts if 'p_levitation' in t and not t.startswith('assert item ')])
        # no gold check: the rung buys nothing; the ledger carries rung 82's purse through
        self.assertFalse([t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)])
        self.assertEqual(dict(ledger(AZURA_END))[AZURA_END], [])
        self.assertEqual(saved_gold(AZURA_END), saved_gold(HEART_STRUCK))
        self.assertNotIn(AZURA_END, GOLD_FLOORS)
        for log in ('start', 'outroad-leg1', 'azura', 'endkept', 'ring', 'ringkept'):
            self.assertIn('dbg logtofile r83-%s' % log, texts)

    def test_the_start_reads_what_rung_82_kept_and_sets_the_healing_reflex(self):
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_heart_struck.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_heart_struck.awdbg')]
        for line in [t for t in kept if t.startswith(('assert map ', 'assert journal ', 'assert bounty ',
                                                      'assert item '))]:
            self.assertIn(line, start)
        for line in ('waitfor line "HeartDestroyed = 1 (data start " timeout 5',
                     'waitfor line "DestroyBlight = -1 (data start " timeout 5', 'waitfor dead "dagoth_ur_2" timeout 10',
                     'aw_mwscript_status call getglobal wraithguardEquipped'):
            self.assertIn(line, start)
        texts = self.texts()
        self.assertLess(texts.index('dbg autoheal 50 any'), texts.index('dbg goto ref %d walk path' % OUT_DOOR))
        self.assertEqual(texts[texts.index('dbg autoheal 50 any') + 1], 'waitfor line "dbg autoheal: on: " timeout 10')

    def test_the_doors_the_spirit_and_the_ring_are_on_the_place_rows(self):
        import macro_library as ml
        raw = [t for t in (ROOT / 'tests' / 'macros' / (AZURA_END + '.awdbg')).read_text(encoding='utf-8').split('\n')
               if t.startswith('call quests/main/seg_walked_door_leg ')]
        self.assertEqual([tuple(t.split()[2:7]) for t in raw], [('outroad', '1', '1', str(OUT_DOOR), FACILITY_CAVERN)])
        e = ml.Library(ROOT).get(AZURA_END)
        refs = {p.get('ref'): p for p in e['header']['place'] if p.get('ref')}
        for ref, mp, oid in ((OUT_DOOR, CHAMBER, 'door_dwrv_double00'), (197773, CHAMBER, 'door_dwrv_double01'),
                             (SPIRIT, FACILITY_CAVERN, 'azura spirit'), (RING, FACILITY_CAVERN, 'ring of azura')):
            self.assertEqual((refs[ref]['map'], refs[ref]['object'].casefold()), (mp, oid), ref)
        # the point walked to is within her script's 250 of the master's units (the cavern's local x 4)
        self.assertIn('dbg goto point %d %d %d walk path' % AZURA_POINT, self.texts())
        dx, dy = AZURA_POINT[0] - SPIRIT_LOCAL[0], AZURA_POINT[1] - SPIRIT_LOCAL[1]
        self.assertLess(4 * (dx * dx + dy * dy) ** 0.5, 250)
        for a, b in zip(ql.QUESTS[AZURA_END]['stages'][2]['spirit'][2], SPIRIT_LOCAL):
            self.assertAlmostEqual(a, 4 * b, places=3)

    def test_the_ring_is_read_in_the_world_and_kept_there_before_it_is_taken(self):
        texts = self.texts()
        film = texts.index('waitfor journal C3_DestroyDagoth = 50 timeout 900')
        take = texts.index('dbg interact ref %d walk path' % RING)
        kept = [i for i, t in enumerate(texts) if t.startswith('echo ladder endkept:')][0]
        load = texts.index('waitfor loaded timeout 300', kept)
        reads = [i for i, t in enumerate(texts) if t == '"ring of azura"->getdisabled']
        self.assertEqual(len(reads), 3)    # before her, after the film, after the load
        self.assertTrue(reads[0] < film < reads[1] < load < reads[2] < take)
        self.assertEqual([texts[i + 1] for i in reads[1:]], ['waitfor line "getdisabled -> 0" timeout 5'] * 2)
        for axis in 'xyz':
            self.assertLess(film, texts.index('"ring of azura"->getpos %s' % axis))
        # never the inventory before the take: the ring's acceptance is its reference and its place
        self.assertFalse([t for t in texts[:take] if 'ring of azura' in t.lower() and
                          t.startswith(('assert item', 'waitfor item', 'player->getitemcount', 'if item'))
                          and t != 'player->getitemcount "ring of azura"'])
        self.assertEqual(texts[take - 1], 'player->getitemcount "ring of azura"')

    def test_the_rung_passes_to_the_end_of_the_main_quest(self):
        lines = self.run_azura()
        v, line = judge(lines)
        self.assertEqual(worded(line).split(';')[:2], ['QUEST RESULT PASS: steps 0 to 9 held',
                                                       ' the road 1 legs, 1 without a teleport'],
                         '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        walk = [d for s, rung, ok, d in v.report if ok and (s, rung) == ('azura', 2)]
        end = [d for s, rung, ok, d in v.report if ok and (s, rung) == ('azura', 6)]
        self.assertIn('121 from her on the level', walk[0])
        self.assertIn('read enabled after C3_DestroyDagoth 50, getdisabled -> 0, at 4039.3 5281.6 14279.2', end[0])
        self.assertIn('the controls read on', end[0])
        self.assertIn('A1_SleepersAwake 50', end[0])
        self.assertIn('load carried: endkept (', line)
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/mainquest_end.aws',
            'dbg loadgame: loading file saves/files/mainquest_end.aws', 'Game restored: Hors.',
            'dbg savegame: saved file saves/files/azura_ring.aws',
            'dbg loadgame: loading file saves/files/azura_ring.aws', 'Game restored: Hors.'])
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        self.assertEqual(set(gold), {saved_gold(AZURA_END)})
        self.assertEqual([x for x in lines if x.startswith('getitemcount ring of azura -> ')],
                         ['getitemcount ring of azura -> 0', 'getitemcount ring of azura -> 1',
                          'getitemcount ring of azura -> 1'])

    def test_a_walk_that_stops_short_of_her_fails_the_walk(self):
        lines, line = self.fails('azura', short=True)
        self.assertIn('evidence step 2 ', line)
        self.assertIn('not within 250', line)
        self.assertFalse([x for x in lines if x.startswith('dbg savegame: ')])

    def test_her_script_that_never_ends_the_quest_fails_its_effects(self):
        lines, line = self.fails('azura', ends=False)
        self.assertIn('evidence step 6 ', line)
        self.assertIn('her script never ended the quest', line)

    def test_a_ring_never_placed_fails_her_effects(self):
        lines, line = self.fails('azura', placed=False)
        self.assertIn('evidence step 6 ', line)
        self.assertIn('waitfor line "getdisabled -> 0" timeout 5', line)
        self.assertFalse([x for x in lines if x.startswith('interact: start: item ring of azura, ')])

    def test_a_ring_away_from_the_masters_place_fails_her_effects(self):
        lines, line = self.fails('azura', moved=True)
        self.assertIn('evidence step 6 ', line)
        self.assertIn('from the master\'s 4039.3 5281.6 14279.2', line)

    def test_controls_never_given_back_fail_her_effects(self):
        lines, line = self.fails('azura', held=True)
        self.assertIn('evidence step 6 ', line)
        self.assertIn('getplayercontrolsdisabled', line)

    def test_no_sleepers_awake_without_tribunal_fails_her_effects(self):
        lines, line = self.fails('azura', sleepers=False)
        self.assertIn('evidence step 6 ', line)
        self.assertIn('waitfor journal A1_SleepersAwake = 50 timeout 10', line)

    def test_a_load_that_disables_the_untaken_ring_fails_the_kept_stage_by_name(self):
        lines, line = self.fails('endkept', cellchanged=True)
        self.assertIn('waitfor line "getdisabled -> 0" timeout 5', line)
        self.assertIn('MWSCRIPT-CELLCHANGED-ON-LOAD-75', line)
        self.assertFalse([x for x in lines if x.startswith('interact: start: item ring of azura, ')])
        # the ring was read enabled in the world before the save (the azura stage held) and disabled after the load
        v, _ = judge(lines)
        self.assertTrue([d for s, rung, ok, d in v.report if ok and (s, rung) == ('azura', 6)])
        loaded = [i for i, x in enumerate(lines)
                  if x.startswith('dbg loadgame: loading file saves/files/mainquest_end.aws; ')][0]
        self.assertIn('getdisabled -> 1', lines[loaded:])

    def test_a_save_before_the_end_began_stops_at_the_start(self):
        saved = dict(self.SAVED, journal=dict(self.SAVED['journal'], C3_DestroyDagoth=5))
        lines, line = self.fails('start', saved=saved)
        self.assertIn('C3_DestroyDagoth', line)
        self.assertFalse([x for x in lines if x.startswith('goto: start: ')])

    def test_the_rung_is_named_in_the_chart_with_the_end(self):
        import macro_library as ml
        self.assertEqual(ml.chart_cover(ql)[AZURA_END], {('c3_destroydagoth', 50), ('a1_sleepersawake', 50)})
        row = [r for r in ql.CHART if r['id'] == 'citadels'][0]
        checks = {c['id']: c['rungs'] for c in row['checks']}
        self.assertEqual(checks['azura'], (AZURA_END,))


class HealingReflexTests(unittest.TestCase):
    """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (the coordinator's decision of 2026-12-22: a player drinks his own potions):
    the healing reflex (dbg autoheal 50 any) is session state that no save keeps, and every rung's end (quests/main/
    seg_end) switches it off, so each rung from Ghostgate on sets it in its start stage, as rungs 73 and 74 did and
    rungs 75 to 79 did not up to now (their fights ran without the potions carried for them being drunk)."""

    RUNGS = (BLESSED, GHOSTFENCE, GHOSTFENCE_UNMARKED, SUNDER, KEENING, KEENING_SOLD, KEENING_SOLD_ON_FOOT, FACILITY,
             DAGOTH_UR, HEART_STRUCK, AZURA_END)

    def test_every_rung_from_ghostgate_sets_the_reflex_in_its_start_stage(self):
        for name in self.RUNGS:
            with self.subTest(rung=name):
                texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (name + '.awdbg'))]
                marks = [i for i, t in enumerate(texts) if t.startswith('echo ladder ')]
                self.assertTrue(texts[marks[0]].startswith('echo ladder start:'), texts[marks[0]])
                self.assertIn('dbg autoheal 50 any', texts)
                heal = texts.index('dbg autoheal 50 any')
                self.assertLess(heal, marks[1], 'the reflex after the start stage of %s' % name)
                self.assertEqual(texts[heal + 1], 'waitfor line "dbg autoheal: on: " timeout 10')
                start = ql.QUESTS[name]['stages'][0]
                self.assertEqual(start['id'], 'start')
                self.assertTrue(any(re.search(rx, texts[heal + 1]) for rx, _ in start['state']),
                                'the start spec of %s does not read the reflex' % name)


if __name__ == '__main__':
    unittest.main()
