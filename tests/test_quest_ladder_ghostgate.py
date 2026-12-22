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
                               GOLD_FLOORS, KEENING, KEENING_SOLD, KEENING_SOLD_ON_FOOT,
                               MERCHANT_GOLD, a2_4,
                               PLACES, PLAZA_DOOR, ROOMS, ROOT, SCROLLS, SOLD, SPEAKER_FACTION, SUNDER, TRADERS, USES,
                               VIVEC_PLAN, WARES,
                               chain_lines,
                               gold_floor, judge, ladder_chain, ledger, paid, ql, ride, saved_gold, script_lines,
                               stage_trades)  # noqa: E402
import test_quest_ladder_hlaalu as tqh  # noqa: E402
from test_quest_ladder_hlaalu import shortcuts  # noqa: E402


GHOSTGATE_STEPS = 638   # tools/macro_library.py expands rung 73 to that many steps (each until's body once)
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
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['goodbye'] * 5 + ['service:travel'] + ['goodbye'] * 3 + ['service:travel', 'goodbye'])
        # the player's own window words (the Barter pages, the travel menu) and nothing else that stands in for him
        self.assertEqual([t for t in shortcuts(texts) if not t.startswith(('dbg barter ', 'dbg travel status',
                                                                           'dbg travel ride '))], [])
        # no Levitate cast or drunk here (the potions are bought, their ids named in the buys and the reads only)
        self.assertFalse([t for t in texts if 'levitat' in t.lower().replace('p_levitation_s', '')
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
GHOSTGATE_ROAD_STEPS = 820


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
        self.assertFalse([t for t in texts if 'levitat' in t.lower().replace('p_levitation_s', '')
                          or t.startswith(('dbg fly', 'dbg travel', 'dbg tp', 'coc ', 'coe ', 'dbg inventory use',
                                           'dbg consume', 'dbg barter', 'dbg autodialogue'))
                          or t.endswith((' fly', ' auto path', ' tp path'))])
        # no gold check: the rung buys nothing (the purse read only), and the ledger carries rung 73's purse through
        self.assertFalse([t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)])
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
BLESSED_STEPS = 364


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
GATEPASS_POINTS = ((20816, 38960, 1258), (20736, 39700, 1264), (20736, 40950, 1264), (20848, 41290, 1316))
SHRINEROAD_POINTS = ((20752, 41424, 1414), (20976, 42160, 1776), (21008, 42544, 2010), (21456, 43024, 2468),
                     (21456, 43440, 2709), (21488, 43472, 2742), (22448, 43472, 3261), (23920, 44784, 4376),
                     (24304, 45168, 4573))
FENCE_STEPS = 321   # tools/macro_library.py expands rung 76 to that many steps (each until's body once)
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
        self.assertFalse([t for t in texts if 'levitat' in t.lower().replace('p_levitation_s', '')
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
SUNDER_STEPS = 1784     # tools/macro_library.py expands rung 77 to that many steps (each until's body once)
HALL_GUARD = 383961     # Dagoth Felmis, one of the four in the Hall of Torque who attack on sight
SUNDER_WEIGHTS = {'sunder': 40, 'wraithguard': 15, 'amulet of 6th house': 1, 'artifact_amulet of heartheal': 5}


class SunderRun(FenceRun):
    """FenceRun from beside the Ghostgate Shrine, the shrine's blessing running from the save: the road points of the
    cells to Citadel Vemynal, its doors (PLACES, BEHIND) and Dagoth Vemyn in the Hall of Torque, who attacks once
    walked to; dbg fightallhostiles in the hall fights the one in front: Vemyn after ROUNDS fights (the hall's others
    before him; never with ROUNDS 0), read dead then; his body searched for Sunder (dbg npcloot), whose script writes
    C0_Act_C 15 (UNWRITTEN: the index read but its Event line never printed). BAND: the road point below the band's first
    slide (leg 8) is never reached, the walk stopped at its top. BARE: things not on his body."""

    def __init__(self, rounds=1, band=False, unwritten=False, bare=(), **kw):
        super().__init__(**kw)
        self.bare = bare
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
            return ['dbg fightallhostiles: enemy 1: Dagoth Vemyn (reference %d, creature), 300 units away' % VEMYN,
                    'dbg fightallhostiles: OK: all enemies down after 140.0 s: 1 enemy, 1 killed, 0 failed: 90 '
                    'swings, 60 hits, 30 misses, 900 health dealt, 260 taken, 6 blocked, 6 heals; once']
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
        self.assertFalse([t for t in texts if 'levitat' in t.lower().replace('p_levitation_s', '')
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
KEENING_STEPS = 2030    # tools/macro_library.py expands rung 78 to that many steps (each until's body once)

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
        self.assertFalse([t for t in texts if 'levitat' in t.lower().replace('p_levitation_s', '')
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
KEENING_SOLD_STEPS, ON_FOOT_STEPS = 392, 1121   # tools/macro_library.py expands them to that many steps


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
        # one check of the purse, after the first sale, and what the rung buys before its next
        texts = self.texts()
        self.assertEqual([t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)],
                         ['waitfor item gold_001 >= 554 timeout 10'])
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


if __name__ == '__main__':
    unittest.main()
