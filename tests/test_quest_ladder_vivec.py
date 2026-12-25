"""Hortator and Nerevarine on the main quest's ladder (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rungs 71 onward): from the
Hlaalu Hortator's save to Archcanon Saryoni's keys and Lord Vivec. Their places, the run models that play them
(SaryoniKeysRun, VivecPlanRun) and their tests. They use the models, tables and helpers of tests/test_quest_ladder.py and, for rung
70's model they extend, of tests/test_quest_ladder_hlaalu.py (imported by name; its test cases are reached as tqh.NAME,
never imported, so that discovery runs each once), and add their rows to its tables (PLACES, ROOMS, BEHIND). Rung 71
starts on the save rung 70 keeps, whose chain runs through rung 66's (B7_TelvanniHort 70); the two journals the
master's global scripts All_Hortator and All_Nerevarine set once the Hortators and the Nerevarines are named
(B8_All_Hortator 50, B8_All_Nerevarine 50) are stated in the model's save and asserted in the real one (the
coordinator's decision of 2026-12-20: missing there, they are a fault to report with its place, never stated)."""
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / p) for p in ('tests', 'tools', 'src')]
import test_quest_ladder as tql  # noqa: E402
import test_quest_ladder_hlaalu as tqh  # noqa: E402
import test_quest_ladder_zainab as tqz  # noqa: E402
from test_quest_ladder import (BEHIND, CURIO, GOLD_FLOORS, MERCHANT_GOLD, PLACES, ROOMS, ROOT, SARYONI, STATED, TRADERS,
                               VIVEC_PLAN, WARES, a2_4, chain_lines, gold_floor, judge, keep_gold, ladder_chain, ledger,
                               ql, saved_gold, script_lines, stage_trades)  # noqa: E402
from test_quest_ladder_hlaalu import CURIO_MANOR, HLAALU_PLAZA, CurioVoteRun, shortcuts  # noqa: E402


SARYONI_STEPS = 457   # tools/macro_library.py expands it to that many steps (each until's body once)
# rung 71's places (Morrowind.esm; the room maps the build's room table gives, tools/quest_ladder.py room_map; Vivec's
# exterior local its global over 4 less its map's origin 8192 -23040; the rooms' places the master's position over 4):
# Curio Manor's door up to the Hlaalu Plaza (to 529.4 544.4 108.4 there), the Plaza's north canton door out to cell
# 2,-11 (to 22208.4 -82431.5 2131.4), the Foreign Quarter Lower Waistworks' door in cell 3,-10 (to 4356.9 2823.9
# 13525.2 inside), Miun-Gei's door there (to -64 -64 -16 in his shop), Miun-Gei and his shop's door out (to 3840 3344
# 13552 in the waistworks), the waistworks' door out to cell 3,-10 (to 29951.5 -81280.8 1888.9); Danso Indules and the
# High Fane's Ordinator in cell 4,-13; the Hall of Wisdom's north door in cell 4,-12 (rung 28's table, to 5246.7
# 6323.8 12776.0 inside), the Hall's gallery door to the archcanon's quarters (to -1392.3 740.4 -538.3 in the High
# Fane; lock 50, key key_archcanon_private, owner ordinator wander) and Tholer Saryoni in his quarters
FQ_LOWER, MIUN_SHOP, HIGH_FANE, HALL = (ql.MAPS['fq lower'], ql.MAPS['miun-gei'], ql.MAPS['high fane'],
                                        ql.MAPS['wisdom'])
CURIO_UP, CANTON_OUT, FQ_DOOR, MIUN_DOOR, MIUN_REF, MIUN_OUT, FQ_OUT = (201196, 466526, 171876, 281812, 218883, 218895,
                                                                       216218)
DANSO_REF, FANE_ORDINATOR, HALL_NORTH, BACK_DOOR, SARYONI_REF = 270565, 287787, 117172, 482716, 215785
ROOMS[FQ_LOWER] = 'Vivec, Foreign Quarter Lower Waistworks'
ROOMS[MIUN_SHOP] = 'Vivec, Miun-Gei: Enchanter'
ROOMS[HIGH_FANE] = 'Vivec, High Fane'
PLACES[CURIO_UP] = ('door', 'in_velothismall_ndoor_01', CURIO_MANOR, None, None, '-16 80 -64', None)
PLACES[CANTON_OUT] = ('door', 'Ex_V_cantondoor_01', HLAALU_PLAZA, None, None, '-8 511 55', None)
PLACES[FQ_DOOR] = ('door', 'ex_velothi_loaddoor_01', 'vivec_city', '3,-10', 'Ascadian Isles Region', '-704 2756 472',
                   '29951 -81137 1887')
PLACES[MIUN_DOOR] = ('door', 'in_velothismall_ndoor_01', FQ_LOWER, None, None, '944 800 3360', None)
PLACES[MIUN_REF] = ('person', 'miun_gei', MIUN_SHOP, None, None, '12 -57 -26', None)
PLACES[MIUN_OUT] = ('door', 'in_velothismall_ndoor_01', MIUN_SHOP, None, None, '-32 16 -32', None)
PLACES[FQ_OUT] = ('door', 'in_velothismall_ndoor_01', FQ_LOWER, None, None, '1072 672 3360', None)
PLACES[DANSO_REF] = ('person', 'danso indules', 'vivec_city', '4,-13', 'Ascadian Isles Region', '27 -1831 273',
                     '32874 -99485 1091')
PLACES[FANE_ORDINATOR] = ('person', 'ordinator_high fane', 'vivec_city', '4,-13', 'Ascadian Isles Region',
                          '218 -1890 271', '33642 -99720 1083')
PLACES[BACK_DOOR] = ('door', 'in_velothismall_ndoor_01', HALL, None, None, '1072 784 3296', None)
PLACES[SARYONI_REF] = ('person', 'tholer saryoni', HIGH_FANE, None, None, '-274 151 -155', None)
BEHIND[CURIO_UP] = (HLAALU_PLAZA, 'map %s, Interior, cell "Vivec, Hlaalu Plaza", local 132 136 27, facing W'
                    % HLAALU_PLAZA)
BEHIND[CANTON_OUT] = ('vivec_city', 'map vivec_city, Exterior, cell 2,-11 (Ascadian Isles Region), local -2640 2432 533, '
                                    'global 22208 -82432 2131, facing N')
BEHIND[FQ_DOOR] = (FQ_LOWER, 'map %s, Interior, cell "Vivec, Foreign Quarter Lower Waistworks", local 1089 706 3381, '
                             'facing N' % FQ_LOWER)
BEHIND[MIUN_DOOR] = (MIUN_SHOP, 'map %s, Interior, cell "Vivec, Miun-Gei: Enchanter", local -16 -16 -4, facing S'
                     % MIUN_SHOP)
BEHIND[MIUN_OUT] = (FQ_LOWER, 'map %s, Interior, cell "Vivec, Foreign Quarter Lower Waistworks", local 960 836 3388, '
                              'facing N' % FQ_LOWER)
BEHIND[FQ_OUT] = ('vivec_city', 'map vivec_city, Exterior, cell 3,-10 (Ascadian Isles Region), local -704 2720 472, '
                                'global 29952 -81281 1889, facing S')
BEHIND[BACK_DOOR] = (HIGH_FANE, 'map %s, Interior, cell "Vivec, High Fane", local -348 185 -135, facing S' % HIGH_FANE)
BACK_AT = 'map %s, Interior, cell "Vivec, Hall of Wisdom", local 1072 775 3296, facing W 270 P:0' % HALL
# the master's text of each index (Morrowind.esm: B8_MeetVivec's INFOs)
MEETVIVEC_5 = ('The archcanon is in his private quarters, and he wants to speak with me, but I must avoid confrontations '
               'with the Ordinators at all costs, because spilling the blood of faithful servants of the Temple will make '
               'a reconciliation more difficult. The archcanon has spoken with the High Fane Ordinators, but if I am a '
               'wanted criminal, they may try to arrest me.')
MEETVIVEC_20 = ('The Ordinators guarding the High Fane know that I have come to meet with Saryoni. They warned me not to '
                'break the law, or they will take swift action.')
MEETVIVEC_30 = ('Archcanon Saryoni has suggested that the Temple\'s policy concerning the Nerevarine might change, and has '
                'arranged a private meeting with Lord Vivec. He gave me two keys: one to the private back entrance to '
                'his quarters, the other to a locked entrance to Lord Vivec\'s palace. He says the Ordinators are not '
                'under his control, and asks that I avoid them. Lord Vivec is expecting me, and perhaps I shouldn\'t keep '
                'him waiting.')
# the two global scripts' journals (SCPT All_Hortator, All_Nerevarine), as rung 70's model plays the first
ALL_HORTATOR_50, ALL_NEREVARINE_50 = tqh.ALL_HORTATOR_50, tqh.ALL_NEREVARINE_50
# Danso Indules's meet the archcanon (5), goodbye; the Ordinator's your plan (20), goodbye; Saryoni's Temple's doctrine
# (its Continue row, then the meeting's Choice rows), "Yes, I will meet with Vivec" (the two keys, 30), goodbye (the
# model's INFO numbers)
KEYS_GIVEN = ['Event: Item added (id: key_archcanon_private, count 1, now 1)',
              'Event: Item added (id: key_vivec_secret, count 1, now 1)']
SARYONI_TALKS = (
    ('meet the archcanon', 7111, a2_4('B8_MeetVivec', 5, MEETVIVEC_5)),
    (None, -1, []),
    ('your plan', 7112, a2_4('B8_MeetVivec', 20, MEETVIVEC_20)),
    (None, -1, []),
    ('Temple\'s doctrine', 7113, []),
    ('Temple\'s doctrine', 7114, []),
    ('Temple\'s doctrine', 7115, KEYS_GIVEN + a2_4('B8_MeetVivec', 30, MEETVIVEC_30)),
    (None, -1, []),
)
# a witness who saw the casts (aw_placed crime's status, engine/aga/src/aw_crime.c status: the last crime, the player's
# place, each witness's name and place)
SEEN_CRIME = ['Last crime: trespass, worth 0, against ordinator wander; 2 NPCs in the alarm radius, 1 saw it, reported '
              '(bounty +5: 0 -> 5), 0 attack, 1 guards alarmed, crime 1',
              '  the player at 4288 3100 13184',
              '  ordinator wander at 4485 3477 12708: 425 units, sight yes, awareness 92 against 61 -> noticed; Alarm 100, '
              'Fight 30, disposition +0, a guard']


class SaryoniKeysRun(CurioVoteRun):
    """CurioVoteRun from Curio Manor: its door up to the Hlaalu Plaza, the north canton door out, the run to the Foreign
    Quarter's lower waistworks, Miun-Gei's door and his Barter page (his record's terms and purse, tests/
    quest_ladder_data.py TRADERS, MERCHANT_GOLD, WARES), the way back out and the run to the Temple canton, Danso
    Indules's and the Ordinator's answers, the run to the Hall of Wisdom's north door and the walk up to its gallery's
    door to the archcanon's quarters (BACK_DOOR, lock 50): its use refused while it is locked, dbg door security reading
    its lock once the walk to it left it in focus, the Open scrolls cast at it (dbg magic select, then the attack key
    with the magic readied) opening it from the cast after FAILS failed ones (a magnitude under 50: no notice), with the
    game's notice before the scroll's use line; SEEN: a witness sees the casts (the trespass reported, bounty 5, and
    aw_placed crime names the witness and the place). Unlocked, its use sets the player down in the High Fane, where
    Tholer Saryoni answers (SARYONI_TALKS). The witness test's WATCHERS (MinistryRun's) the tests that name someone
    first."""

    def __init__(self, fails=1, seen=False, **kw):
        kw.setdefault('talks', SARYONI_TALKS)
        super().__init__(**kw)
        self.back_fails, self.witness = fails, seen
        self.back_focus, self.back_locked, self.back_casts = False, True, 0

    def command(self, text, n):
        g = self.game
        m = re.match(r'^dbg (goto|interact) ref (\d+) auto path$', text)
        if m and g['map'] == HALL:
            ref = int(m.group(2))
            if m.group(1) == 'goto':   # the walk to the back door ends faced: the crosshair on it
                self.back_focus = ref == BACK_DOOR
            elif ref == BACK_DOOR and self.back_locked:
                return ['interact: start: door in_velothismall_ndoor_01, reference %d, base, map %s (Interior) at 1072 '
                        '784 3296; by auto, over the path grid' % (BACK_DOOR, HALL),
                        'interact: done: failed: refused: in_velothismall_ndoor_01 is locked (level 50) and stayed '
                        'shut; nothing else changed in 4 s (the game\'s locked sound); at %s; full gameplay; route '
                        'straight' % BACK_AT]
        if text == 'dbg door security' and g['map'] == HALL:   # aw_security.c AW_SecurityCommand
            if not self.back_focus:
                return ['Security: no door or container has the focus.']
            # a load door (it leads into the High Fane), "Wooden Door" (DOOR in_velothismall_ndoor_01), owned
            return ['Security: load door %d "Wooden Door": lock %d (data 50), owner ordinator wander'
                    % (BACK_DOOR, 50 if self.back_locked else 0),
                    'Security: its box says %s.' % ('Lock Level: 50' if self.back_locked else 'its name only')]
        if text == 'dbg cast now' and g['map'] == HALL and self.back_focus:   # aw_cast.c use_item, aw_security.c
            have = g['items'].get('sc_ondusisunhinging', 0)
            if have < 1:
                return []
            g['items']['sc_ondusisunhinging'] = have - 1
            self.back_casts += 1
            out = []
            if self.back_locked and self.back_casts > self.back_fails:
                self.back_locked = False
                out.append('Event: Message box notice (by the engine; no buttons, a timed notice; at %s; text: Your '
                           'spell has unlocked its target.)' % BACK_AT)
            if self.witness:   # aw_security.c trespass: seen, reported (iCrimeTresspass 5)
                g['bounty'] = 5
            return out + ['Used Scroll of Ondusi\'s Unhinging (cast once): 1 effects, %d left.' % (have - 1)]
        if text == 'aw_placed crime':   # aw_crime.c status: the settings' line, then the last crime and its witnesses
            head = ['Crime: settings loaded, crimes %d, seen %d, bounty now %d; arrests 0, fines 0, jailed 0, calmed 0'
                    % (self.back_casts, 1 if self.witness else 0, g.get('bounty', 0))]
            return head + (list(SEEN_CRIME) if self.witness else [
                'Watch (no theft): from ordinator wander here 2 NPCs in the alarm radius, 0 would see it',
                '  the player at 4288 3100 13184'])
        return super().command(text, n)


class SaryoniKeysTests(unittest.TestCase):
    """Rung 71 as a waypoint entry (quests/main/from_hlaalu_hortator_to_saryoni_keys): from the named save
    hlaalu_hortator in Curio Manor, up to the Hlaalu Plaza and out of its north canton door, the run to the Foreign
    Quarter's lower waistworks and Miun-Gei's shop, six Scrolls of Ondusi's Unhinging bought one at a time on his Barter
    page; out again and the run to the Temple canton, Danso Indules (B8_MeetVivec 5) and the High Fane's Ordinator (20);
    round the Hall of Wisdom to its north door, up to the gallery's locked door, the scrolls cast there unseen until it
    opens, through into the archcanon's quarters, and Tholer Saryoni's two keys (30), kept over saryoni_keys."""

    # rung 70's save as the model holds it: Crassius Curio's vote, the Hortator of House Hlaalu and the belt; rung 66's
    # B7_TelvanniHort 70 carried through the chain, and the two global scripts' journals (stated: the model plays no
    # global script); the ledger's purse
    SAVED = {'map': CURIO_MANOR,
             'journal': dict(tqh.CurioVoteTests.SAVED['journal'], B6_CurioHort=65, B6_HlaaluHort=50,
                             B8_All_Hortator=50, B8_All_Nerevarine=50),
             'items': dict(tqh.CurioVoteTests.SAVED['items'], hortatorbelt=1, gold_001=saved_gold(SARYONI))}

    def run_saryoni(self, **kw):
        ladder_chain(SARYONI)   # the chain to rung 71, refused by name while an entry on it is missing
        return SaryoniKeysRun(quest=SARYONI, total=SARYONI_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFailsOutside = tqz.ErabenimsunNerevarineTests.assertFailsOutside

    # QUEST-VERDICT-MERCHANT-ID-AS-NAME-75 (v0.0.75-dev12, read in the source): the Barter page prints his shown name,
    # Miun-Gei, not his record id; the name is put in after the line, from the checker's own table
    def pass_line(self):
        return ('QUEST RESULT PASS: evidence steps 0 to 9 held; the road 12 legs, 12 without a teleport; magic items cast: backopen '
                '(sc_ondusisunhinging); purchases played: scrollbuy (6 sc_ondusisunhinging from Miun_Gei for %d gold)'
                % gold_floor(SARYONI, 'start')).replace('Miun_Gei', ql.SHOWN_NAMES['miun_gei'])

    def test_the_waypoint_starts_from_rung_70s_save(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(SARYONI)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'hlaalu_hortator', 'from': CURIO, 'file': True})
        self.assertEqual(e['header']['saves'], ['saryoni_keys'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        self.assertEqual(ladder_chain(SARYONI)[-2:], [CURIO, SARYONI])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (SARYONI + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[SARYONI]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), SARYONI_STEPS)
        texts = [t for _, t in steps]
        # Danso Indules's topic, goodbye; the Ordinator's, goodbye; the merchant's goodbye; Saryoni's topic, his Continue
        # (row 1) and the meeting's yes (row 1), goodbye: no persuasion, no gift, no item given or journal set
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['goodbye', 'topic:meet_the_archcanon', 'goodbye', 'topic:your_plan', 'goodbye',
                                 'topic:temple\'s_doctrine', 'choice:1', 'choice:1', 'goodbye'])
        # the player's own window words (the Barter page, the Magic window, the lock's box read) and nothing else
        self.assertEqual([t for t in shortcuts(texts) if not t.startswith(('dbg barter ', 'dbg magic select ',
                                                                           'dbg door security'))], [])
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg fly', 'dbg travel walk',
                                                                                      'dbg tp', 'coc ', 'coe '))
                          or t.endswith((' fly', ' auto path', ' tp path'))])
        # the purse's one check: at the start, the six scrolls' gold on his page (the ledger's floor)
        self.assertEqual([t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)],
                         ['waitfor item gold_001 >= %d timeout 10' % gold_floor(SARYONI, 'start')])
        self.assertIn(SARYONI, GOLD_FLOORS)
        # six buys of one (his record's x-1 restocks one), each waited for by its own done line; the purse read before
        # his window and after the six
        i = texts.index('dbg barter status')
        self.assertEqual(texts[i + 1:i + 13], ['dbg barter buy sc_ondusisunhinging 1',
                                               'waitfor line "barter: buy: done: 1 sc_ondusisunhinging " timeout 30'] * 6)
        self.assertEqual(sum(c for item, c in ql.QUESTS[SARYONI]['stages'][2]['wares']
                             if item == 'sc_ondusisunhinging'), 6)
        # the witness test until it names no one, then the casts in turns, each read back by the lock, six at most;
        # the crime read and the bounty after them
        i = texts.index('until line ", 0 would see it" tries 40')
        self.assertEqual(texts[i + 1:i + 4], ['sleep 3', 'aw_placed crime watch "ordinator wander"', 'end'])
        i = texts.index('until line "lock 0 (data 50)" tries 6')
        self.assertEqual(texts[i + 1:i + 7], ['-attack', 'sleep 1', '+attack', 'waitfor line "(cast once): " timeout 30',
                                              'dbg door security', 'end'])
        j = texts.index('aw_placed crime', i)
        self.assertEqual(texts[j + 1], 'assert bounty = 0')
        # the doors and the runs: walked over the path grid, run over the open world, never a teleport
        way = [t for t in texts if t.startswith(('dbg goto ref ', 'dbg interact ref ', 'waitfor map '))]
        want = [
            'dbg goto ref %d walk path' % CURIO_UP, 'dbg interact ref %d walk path' % CURIO_UP,
            'waitfor map %s timeout 300' % HLAALU_PLAZA,
            'dbg goto ref %d walk path' % CANTON_OUT, 'dbg interact ref %d walk path' % CANTON_OUT,
            'waitfor map vivec_city timeout 300',
            'dbg goto ref %d run path' % FQ_DOOR,
            'dbg goto ref %d walk path' % FQ_DOOR, 'dbg interact ref %d walk path' % FQ_DOOR,
            'waitfor map %s timeout 300' % FQ_LOWER,
            'dbg goto ref %d walk path' % MIUN_DOOR, 'dbg interact ref %d walk path' % MIUN_DOOR,
            'waitfor map %s timeout 300' % MIUN_SHOP,
            'dbg interact ref %d walk path' % MIUN_REF,
            'dbg goto ref %d walk path' % MIUN_OUT, 'dbg interact ref %d walk path' % MIUN_OUT,
            'waitfor map %s timeout 300' % FQ_LOWER,
            'dbg goto ref %d walk path' % FQ_OUT, 'dbg interact ref %d walk path' % FQ_OUT,
            'waitfor map vivec_city timeout 300',
            'dbg goto ref %d run path' % DANSO_REF, 'dbg interact ref %d walk path' % DANSO_REF,
            'dbg interact ref %d walk path' % FANE_ORDINATOR,
            'dbg goto ref %d run path' % HALL_NORTH,
            'dbg goto ref %d walk path' % HALL_NORTH, 'dbg interact ref %d walk path' % HALL_NORTH,
            'waitfor map %s timeout 300' % HALL,
            'dbg goto ref %d walk path' % BACK_DOOR,
            'dbg goto ref %d walk path' % BACK_DOOR, 'dbg interact ref %d walk path' % BACK_DOOR,
            'waitfor map %s timeout 300' % HIGH_FANE,
            'dbg interact ref %d walk path' % SARYONI_REF]
        # a leg's walk is asked again after a fight on the way (its if hostile branch): each step once in a row
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x],
                         [x for i, x in enumerate(want) if not i or want[i - 1] != x])
        # the place rows: the rooms' by the room table, Vivec's by its map's origin and cell
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (CURIO_UP, CANTON_OUT, MIUN_DOOR, MIUN_REF, MIUN_OUT, FQ_OUT, BACK_DOOR, SARYONI_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        for ref, cell in ((FQ_DOOR, '3,-10'), (DANSO_REF, '4,-13'), (FANE_ORDINATOR, '4,-13'), (HALL_NORTH, '4,-12')):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), ('vivec_city', cell), ref)
        for log in ('start', 'fqroad-leg3', 'scrollbuy', 'templeroad-leg3', 'danso', 'plan', 'wisdomroad-leg3',
                    'backopen-watch', 'backopen', 'quarters-leg1', 'saryoni', 'saryonikept'):
            self.assertIn('dbg logtofile r71-%s' % log, texts)

    def test_the_start_reads_what_rung_70_kept_and_the_scripts_journals(self):
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_curio_vote.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_hlaalu_hortator.awdbg')]
        self.assertIn('assert map %s' % CURIO_MANOR, start)
        for line in [t for t in kept if t.startswith(('assert journal B6_HlaaluHort', 'assert bounty '))]:
            self.assertIn(line, start)
        # the coordinator's decision of 2026-12-20: what the model states is asserted in the real save, each at 50 or
        # more (a journal a later quest moves on stays met), so a missing one stops the run at its start by name
        for line in ('assert journal B7_TelvanniHort >= 50', 'assert journal B8_All_Hortator >= 50',
                     'assert journal B8_All_Nerevarine >= 50', 'assert journal B5_RedoranHort >= 50',
                     'assert journal B1_UnifyUrshilaku >= 50', 'assert journal B2_AhemmusaSafe >= 50',
                     'assert journal B3_ZainabBride >= 50', 'assert journal B4_KillWarLovers >= 50',
                     'assert journal B8_MeetVivec = 1', 'waitfor item hortatorbelt >= 1 timeout 10'):
            self.assertIn(line, start)
        end = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_saryoni_keys.awdbg')]
        for line in ('assert map %s' % HIGH_FANE, 'assert journal B8_MeetVivec = 30', 'assert bounty = 0',
                     'assert item key_archcanon_private = 1', 'assert item key_vivec_secret = 1',
                     'call mechanics/saves/console_named_save saryoni_keys'):
            self.assertIn(line, end)

    def test_the_telvanni_hortator_is_rung_66s(self):
        # stated while rung 66 was written (STATED: none now); since it is in the library, rung 71's chain runs through
        # it, one of its stages sets B7_TelvanniHort at 70, and the model's save carries that, which the start asserts
        # at 50 or more
        self.assertEqual(STATED, {})
        self.assertIn(tqh.RUNG_66, ladder_chain(SARYONI))
        sets = [s['id'] for s in ql.QUESTS[tqh.RUNG_66]['stages'] if (s.get('journal') or ('', 0)) ==
                ('B7_TelvanniHort', 70)]
        self.assertEqual(sets, ['robe'])
        self.assertEqual(self.SAVED['journal']['B7_TelvanniHort'], 70)

    def test_the_page_names_miun_gei_by_his_shown_name_and_no_one_else_passes(self):
        # QUEST-VERDICT-MERCHANT-ID-AS-NAME-75: the page prints the shown name, the stage carries the record id. The
        # first line of a real page would have failed the verdict; a purchase from another merchant still does
        self.assertEqual(ql.shown_name('miun_gei'), 'Miun-Gei')
        self.assertEqual(ql.shown_name('Folms Mirel'), 'Folms Mirel')
        lines = self.run_saryoni()
        done = [x for x in lines if x.startswith('barter: buy: done: ')]
        self.assertTrue(done and all(' from Miun-Gei (reference %d) for ' % MIUN_REF in x for x in done), done[:1])
        self.assertTrue(judge(lines)[1].startswith('QUEST RESULT PASS'))
        for other in ('miun_gei', 'Arangaer'):
            with self.subTest(name=other):
                v, line = judge([x.replace(' from Miun-Gei (', ' from %s (' % other) for x in lines])
                self.assertTrue(line.startswith('QUEST RESULT FAIL (stage scrollbuy, '), line)
                self.assertIn('bought from %s, not Miun-Gei' % other, line)

    def test_every_merchant_id_that_is_no_name_has_its_shown_name(self):
        # an id with a sign no name of the game has (an underscore, a digit) needs its row in SHOWN_NAMES
        speakers = {st['speaker'] for q in ql.QUESTS.values() for st in q['stages']
                    if st.get('kind') in ('buy', 'sell')}
        self.assertGreater(len(speakers), 20)
        self.assertEqual([s for s in sorted(speakers) if not re.match(r"^[a-z' -]+$", s) and s not in ql.SHOWN_NAMES],
                         [])

    def test_miun_geis_terms_and_purse_are_his_records(self):
        self.assertEqual(TRADERS['miun_gei'][:3], (50, 'Argonian', (7, 40, 46)))
        self.assertEqual(MERCHANT_GOLD['miun_gei'], 1500)
        self.assertEqual(WARES['miun_gei']['sc_ondusisunhinging'][:3], ('Scroll of Ondusi\'s Unhinging', 73, 1))
        self.assertIn(tql.RESTOCKS, WARES['miun_gei']['sc_ondusisunhinging'][3:])
        spec = tql.ql_stage(SARYONI, 'scrollbuy')
        self.assertEqual((spec['speaker'], spec['merchant_gold']), ('miun_gei', MERCHANT_GOLD['miun_gei']))
        # each trade at the page's price after the ones before it (his disposition one higher each time)
        each = stage_trades(SARYONI, 'scrollbuy')[0][2]
        self.assertEqual(each, [79, 79, 79, 78, 78, 77])
        self.assertEqual(gold_floor(SARYONI, 'start'), sum(each))
        self.assertEqual([(st, c) for st, c, _, _ in dict(ledger(SARYONI))[SARYONI]], [('scrollbuy', -sum(each))])
        self.assertEqual(saved_gold(SARYONI), saved_gold(CURIO) - 1000)

    def test_the_rung_passes_with_the_keys_and_the_purchase_exact(self):
        lines = self.run_saryoni()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        ups = [x.split('(id: ')[1].split(')')[0] for x in lines if x.startswith('Event: Journal updated (id: B8_')]
        self.assertEqual(ups, ['B8_MeetVivec, index 5', 'B8_MeetVivec, index 20', 'B8_MeetVivec, index 30'])
        each = stage_trades(SARYONI, 'scrollbuy')[0][2]
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        start = saved_gold(SARYONI)
        self.assertEqual(gold, [start, start, start - sum(each), start - sum(each)])
        done = [x for x in lines if x.startswith('barter: buy: done: ')]
        self.assertEqual([int(re.search(r' for (\d+) gold', x).group(1)) for x in done], each)
        self.assertIn('the merchant\'s gold 1500 -> 1579;', done[0])
        self.assertIn('the merchant\'s gold %d -> %d;' % (1500 + sum(each[:-1]), 1500 + sum(each)), done[-1])
        self.assertEqual(len([x for x in lines if x.startswith('Used Scroll of Ondusi')]), 2)

    def test_the_lock_opened_by_the_first_or_the_sixth_scroll_passes(self):
        for fails in (0, 5):
            with self.subTest(fails=fails):
                lines = self.run_saryoni(fails=fails)
                v, line = judge(lines)
                self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
                self.assertEqual(len([x for x in lines if x.startswith('Used Scroll')]), fails + 1)

    def test_six_scrolls_that_never_open_the_lock_fail_by_name_as_the_rolls(self):
        lines = self.run_saryoni(fails=6)
        self.assertFailsOutside(lines, 'backopen', 'the Open rolls failed: 6 casts of Scroll of Ondusi\'s Unhinging (at '
                                                   'most 6), the lock read 50, 50, 50, 50, 50, 50, 50',
                                'the game\'s roll, not an engine fault', 'until line "lock 0 (data 50)" tries 6')
        self.assertFalse([x for x in lines if x.startswith('interact: start: person tholer saryoni')])

    def test_the_lock_is_read_off_the_security_line_as_the_engine_prints_it(self):
        # engine/aga/src/aw_security.c AW_SecurityCommand: "hinged door" or "load door", then what holds the lock
        for line, lock in (('Security: load door 482716 "Wooden Door": lock 50 (data 50), owner ordinator wander', '50'),
                           ('Security: load door 137153 "Wooden Door": lock 100 (data 100), trapped: trap_shock00',
                            '100'),
                           ('Security: hinged door 196972 "Wooden Door": lock 0 (data 45), owner tholer saryoni', '0'),
                           ('Security: door 215629 "Door": lock 50 (data 50)', '50')):
            self.assertEqual(ql.SECURITY_LOCK.match(line).group(2), lock, line)
        self.assertIsNone(ql.SECURITY_LOCK.match('Security: no door or container has the focus.'))

    def test_a_witness_test_that_never_clears_fails_before_any_cast(self):
        lines = self.run_saryoni(watchers=99)
        self.assertFailsOutside(lines, 'backopen', 'step failed: ', 'until line ", 0 would see it" tries 40')
        self.assertFalse([x for x in lines if x.startswith('Used Scroll')])

    def test_a_cast_seen_fails_with_the_witness_and_the_place(self):
        lines = self.run_saryoni(seen=True)
        self.assertFailsOutside(lines, 'backopen', 'step failed: assert bounty = 0',
                                'the crime read after the casts (aw_placed crime): Last crime: trespass',
                                'the player at 4288 3100 13184', 'ordinator wander at 4485 3477 12708: 425 units')

    def test_the_palace_key_taken_back_from_the_player_fails_the_saryoni_stage(self):
        # his row's bare RemoveItem Key_Vivec_secret is his own (no player->): played on the player it takes the key
        # the row just gave, and the stage fails by name
        talks = SARYONI_TALKS[:6] + (('Temple\'s doctrine', 7115, KEYS_GIVEN + [
            'Event: Item removed (id: key_vivec_secret, count 1, now 0)'] + a2_4('B8_MeetVivec', 30, MEETVIVEC_30)),
                                      (None, -1, []))
        v, line = judge(self.run_saryoni(talks=talks))
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage saryoni', line)
        self.assertIn('key_vivec_secret', line)

    def test_the_scripts_journals_missing_stop_at_the_start(self):
        for quest in ('B8_All_Hortator', 'B8_All_Nerevarine', 'B7_TelvanniHort'):
            with self.subTest(quest=quest):
                saved = dict(self.SAVED, journal=dict(self.SAVED['journal'], **{quest: 0}))
                v, line = judge(self.run_saryoni(saved=saved))
                self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
                self.assertIn('(stage start', line)
                self.assertIn(quest, line)
                self.assertFalse([x for x in v.lines() if 'goto: done: reached' in x])

    def test_a_purse_under_the_six_scrolls_stops_at_the_start(self):
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=gold_floor(SARYONI, 'start') - 1))
        v, line = judge(self.run_saryoni(saved=saved))
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage start', line)
        self.assertIn('gold_001', line)

    def test_a_merchant_purse_not_his_records_fails_the_purchase(self):
        with mock.patch.dict(MERCHANT_GOLD, {'miun_gei': 1000}):
            v, line = judge(self.run_saryoni())
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage scrollbuy, outside the ladder): '),
                        '\n'.join(v.lines()))
        self.assertIn('the merchant\'s gold before the first trade is 1000, not the master\'s 1500', line)

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_saryoni()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/saryoni_keys.aws',
            'dbg loadgame: loading file saves/files/saryoni_keys.aws', 'Game restored: Hors.'])


VIVEC_STEPS = 176   # tools/macro_library.py expands rung 72 to that many steps (each until's body once)
# rung 72's places (Morrowind.esm): the archcanon's door to the High Fane's hall (hinged, lock 45, owner tholer saryoni,
# key key_archcanon_private), the Fane's door out to the Temple canton (to 33463.0 -99650.9 1141.2, cell 4,-13), the
# Palace of Vivec's door (cell 4,-14; lock 100, key key_vivec_secret, trap trap_shock00; to 11.8 -485.2 -304.2 inside)
# and Lord Vivec (CREA vivec_god) in his palace
PALACE = ql.MAPS['palace']
FANE_DOOR, FANE_OUT, PALACE_DOOR, VIVEC_REF = 196972, 186909, 137153, 405515
ROOMS[PALACE] = 'Vivec, Palace of Vivec'
PLACES[FANE_DOOR] = ('door', 'in_velothismall_ndoor_01', HIGH_FANE, None, None, '-304 95 -160', None)
PLACES[FANE_OUT] = ('door', 'in_velothismall_ndoor_01', HIGH_FANE, None, None, '-272 -95 -160', None)
PLACES[PALACE_DOOR] = ('door', 'ex_velothi_loaddoor_01', 'vivec_city', '4,-14', 'Ascadian Isles Region', '24 -3712 513',
                       '32863 -107009 2052')
PLACES[VIVEC_REF] = ('creature', 'vivec_god', PALACE, None, None, '0 4 -98', None)
BEHIND[FANE_OUT] = ('vivec_city', 'map vivec_city, Exterior, cell 4,-13 (Ascadian Isles Region), local 174 -1873 285, '
                                  'global 33463 -99651 1141, facing N')
BEHIND[PALACE_DOOR] = (PALACE, 'map %s, Interior, cell "Vivec, Palace of Vivec", local 3 -121 -76, facing N' % PALACE)
MEETVIVEC_50 = ('I accepted Wraithguard from Lord Vivec, and I swore my oath, before all gods and men, before all spirits '
                'visible and invisible, before my honor and Vivec\'s honor, to dedicate myself and Wraithguard to the '
                'defeat and destruction of Dagoth Ur, and the preservation of Morrowind and its people. Vivec somehow '
                'taught me how to use Wraithguard. He then offered to give some explanations, or to let me go '
                'immediately, as I wished.')
MEETVIVEC_55 = ('To defeat Dagoth Ur, Vivec says I must go to Red Mountain to recover the artifact hammer Sunder from Gate '
                'Citadel Vemynal, then the artifact blade Keening from Gate Citadel Odrosal. Then, with these artifacts '
                'and Wraithguard, if I destroy the enchantments on the Heart of Lorkhan in Dagoth Ur\'s citadel, Dagoth Ur '
                'will be destroyed, and the Blight ended. Vivec gave me \'The Plan to Defeat Dagoth Ur\' to explain the '
                'details.')
# Lord Vivec's business (its Continue, Wraithguard accepted, the oath sworn, the Continue whose row gives Wraithguard and
# 50), defeat Dagoth Ur (its Continue, the row that gives the plan and 55), goodbye (the model's INFO numbers)
WRAITHGUARD_GIVEN = ['Event: Item added (id: wraithguard, count 1, now 1)']
PLAN_GIVEN = ['Event: Item added (id: bk_vivecs_plan, count 1, now 1)']
VIVEC_TALKS = (
    ('business', 7211, []),
    ('business', 7212, []),
    ('business', 7213, []),
    ('business', 7214, []),
    ('business', 7215, WRAITHGUARD_GIVEN + a2_4('B8_MeetVivec', 50, MEETVIVEC_50)),
    ('defeat Dagoth Ur', 7216, []),
    ('defeat Dagoth Ur', 7217, PLAN_GIVEN + a2_4('B8_MeetVivec', 55, MEETVIVEC_55)),
    (None, -1, []),
)


class VivecPlanRun(SaryoniKeysRun):
    """SaryoniKeysRun from the archcanon's quarters: his door to the High Fane's hall (FANE_DOOR, lock 45) opened by the
    key he gave when it is carried ("<key> used to open lock" told with the door opened), refused while it is not; the
    Fane's door out and the run to the Palace of Vivec's door (PALACE_DOOR); dbg door security reading its lock and trap
    once the walk to it left it in focus (FOCUS; ARMED False: read without its trap); the player's health read by the
    console (HEALTH); the door used with its key carried, its trap disarmed by it (SPRUNG: it goes off instead, the shock
    taking 23), refused without the key; Lord Vivec's answers (VIVEC_TALKS). (Its own names: the runs it extends keep
    a focus of their own.)"""

    def __init__(self, sprung=False, armed=True, focus=True, health=112, **kw):
        kw.setdefault('talks', VIVEC_TALKS)
        super().__init__(**kw)
        self.palace_sprung, self.palace_armed, self.palace_faced, self.health = sprung, armed, focus, health
        self.fane_locked, self.palace_focus = True, False

    def command(self, text, n):
        g = self.game
        if text == 'player->gethealth':   # aw_mwconsole.c, the console's form
            return ['gethealth -> %d' % self.health]
        if text == 'dbg interact ref %d walk path' % FANE_DOOR:
            start = 'interact: start: door in_velothismall_ndoor_01, reference %d, base, map %s (Interior) at -304 95 ' \
                    '-160; by walk over the path grid' % (FANE_DOOR, HIGH_FANE)
            route = 'waypoint-assisted; route grid, 4 of 4 points walked, 0 seams, 0 side steps, 0 times round'
            if self.fane_locked and not g['items'].get('key_archcanon_private'):
                return [start, 'interact: done: failed: refused: in_velothismall_ndoor_01 is locked (level 45) and '
                               'stayed shut; nothing else changed in 4 s; at %s; %s' % (self.place(FANE_DOOR), route)]
            self.fane_locked = False
            return [start, 'interact: done: door opened: in_velothismall_ndoor_01 (reference %d); also notice: '
                           'Archcanon\'s Private Key used to open lock; at %s; %s' % (FANE_DOOR, self.place(FANE_DOOR),
                                                                                    route)]
        if text == 'dbg goto ref %d walk path' % PALACE_DOOR:   # the walk to it ends faced: the crosshair on it
            self.palace_focus = self.palace_faced
        if text == 'dbg door security' and g['map'] == 'vivec_city':   # aw_security.c AW_SecurityCommand
            if not self.palace_focus:
                return ['Security: no door or container has the focus.']
            return ['Security: load door %d "Wooden Door": lock 100 (data 100)%s' % (
                        PALACE_DOOR, ', trapped: trap_shock00' if self.palace_armed else ''),
                    'Security: its box says Lock Level: 100%s.' % (', Trapped' if self.palace_armed else '')]
        if text == 'dbg interact ref %d walk path' % PALACE_DOOR:
            if not g['items'].get('key_vivec_secret'):
                return ['interact: start: door ex_velothi_loaddoor_01, reference %d, base, Exterior cell 4,-14 at global '
                        '%s; by walk over the path grid' % (PALACE_DOOR, PLACES[PALACE_DOOR][6]),
                        'interact: done: failed: refused: ex_velothi_loaddoor_01 is locked (level 100) and stayed shut; '
                        'nothing else changed in 4 s; at %s; waypoint-assisted; route straight' % self.place(PALACE_DOOR)]
            if self.palace_sprung:   # the trap gone off on the use (a key that does not disarm it)
                self.health -= 23
            out = super().command(text, n)
            return [x.replace(' (reference %d); at ' % PALACE_DOOR, ' (reference %d); also notice: Secret Palace '
                                                                    'Entrance Key used to open lock; at ' % PALACE_DOOR)
                    for x in out]
        return super().command(text, n)


class VivecPlanTests(unittest.TestCase):
    """Rung 72 as a waypoint entry (quests/main/from_saryoni_keys_to_vivec_plan): from the named save saryoni_keys in the
    archcanon's quarters, his door to the High Fane's hall opened with his key, out of the Fane to the Temple canton, the
    run to the Palace of Vivec's door, its trap read armed and the health on both sides of its use with Key_Vivec_secret,
    Lord Vivec's business (Wraithguard, B8_MeetVivec 50) and how to defeat Dagoth Ur (his plan, 55), kept over
    vivec_plan."""

    # rung 71's save as the model holds it: Saryoni's two keys and B8_MeetVivec 30, the purse less the six scrolls
    SAVED = {'map': HIGH_FANE,
             'journal': dict(SaryoniKeysTests.SAVED['journal'], B8_MeetVivec=30),
             'items': dict(SaryoniKeysTests.SAVED['items'], key_archcanon_private=1, key_vivec_secret=1,
                           gold_001=saved_gold(VIVEC_PLAN))}

    def run_plan(self, **kw):
        ladder_chain(VIVEC_PLAN)   # the chain to rung 72, refused by name while an entry on it is missing
        return VivecPlanRun(quest=VIVEC_PLAN, total=VIVEC_STEPS, saved=kw.pop('saved', self.SAVED), **kw).log()

    assertFailsOutside = tqz.ErabenimsunNerevarineTests.assertFailsOutside

    @staticmethod
    def pass_line(health=112):
        return ('QUEST RESULT PASS: evidence steps 0 to 9 held; the road 4 legs, 4 without a teleport; traps met: palacedoor '
                '(trap_shock00 on door 137153, disarmed by key_vivec_secret: the lock read 100, health %d before the use '
                'and %d after)' % (health, health))

    def test_the_waypoint_starts_from_rung_71s_save(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(VIVEC_PLAN)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'saryoni_keys', 'from': SARYONI, 'file': True})
        self.assertEqual(e['header']['saves'], ['vivec_plan'])
        self.assertEqual(e['header']['kind'], 'waypoint-assisted')
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        self.assertEqual(ladder_chain(VIVEC_PLAN)[-3:], [CURIO, SARYONI, VIVEC_PLAN])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (VIVEC_PLAN + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[VIVEC_PLAN]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), VIVEC_STEPS)
        texts = [t for _, t in steps]
        # Vivec's business, its Continue, Wraithguard accepted, the oath sworn, the Continue; defeat Dagoth Ur and its
        # Continue; goodbye: no persuasion, no gift, no item given or journal set
        asked = [t.split(' ', 3)[3] for t in texts if t.startswith('dbg autodialogue guided ')]
        self.assertEqual(asked, ['topic:business'] + ['choice:1'] * 4 + ['topic:defeat_dagoth_ur', 'choice:1', 'goodbye'])
        # the lock's read (its level and trap) and nothing else that stands in for the player; no gold changes hands
        self.assertEqual([t for t in shortcuts(texts) if t != 'dbg door security'], [])
        self.assertFalse([t for t in texts if 'levitat' in t.lower() or t.startswith(('dbg fly', 'dbg travel walk',
                                                                                      'dbg tp', 'coc ', 'coe '))
                          or t.endswith((' fly', ' auto path', ' tp path'))])
        # one gold check, at the keep: the floor rung 73's start asks (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76, keep_gold)
        self.assertEqual([t for t in texts if re.match(r'^(assert|waitfor) item gold_001 ', t)],
                         ['assert item gold_001 >= %d' % keep_gold(VIVEC_PLAN)])
        self.assertEqual(dict(ledger(VIVEC_PLAN))[VIVEC_PLAN], [])
        # the trap read until the walk leaves the door in focus, the health read on both sides of the use
        i = texts.index('until line ", trapped: trap_shock00" tries 4')
        self.assertEqual(texts[i + 1:i + 6], ['dbg goto ref %d walk path' % PALACE_DOOR, 'waitfor line "goto: done" '
                                              'timeout 600', 'dbg door security', 'end', 'player->gethealth'])
        j = texts.index('waitfor map %s timeout 300' % PALACE, i)
        self.assertEqual(texts[j + 1], 'player->gethealth')
        # the doors and the run: walked over the path grid, run over the canton, never a teleport
        way = [t for t in texts if t.startswith(('dbg goto ref ', 'dbg interact ref ', 'waitfor map '))]
        self.assertEqual([x for i, x in enumerate(way) if not i or way[i - 1] != x], [
            'dbg interact ref %d walk path' % FANE_DOOR,
            'dbg goto ref %d walk path' % FANE_OUT, 'dbg interact ref %d walk path' % FANE_OUT,
            'waitfor map vivec_city timeout 300',
            'dbg goto ref %d run path' % PALACE_DOOR,
            'dbg goto ref %d walk path' % PALACE_DOOR, 'dbg interact ref %d walk path' % PALACE_DOOR,
            'waitfor map %s timeout 300' % PALACE,
            'dbg interact ref %d walk path' % VIVEC_REF])
        # the place rows: the rooms' by the room table, Vivec's by its map's origin and cell
        rows = {p.get('ref'): p for p in e['header']['place']}
        for ref in (SARYONI_REF, FANE_DOOR, FANE_OUT, VIVEC_REF):
            self.assertEqual((rows[ref]['map'], rows[ref]['cell']), (PLACES[ref][2], ROOMS[PLACES[ref][2]]), ref)
        self.assertEqual((rows[PALACE_DOOR]['map'], rows[PALACE_DOOR]['cell']), ('vivec_city', '4,-14'))
        for log in ('start', 'faneroad-leg1', 'faneroad-leg2', 'faneroad-leg3', 'palacedoor-leg1', 'vivec', 'vivecplan',
                    'vivecplankept'):
            self.assertIn('dbg logtofile r72-%s' % log, texts)

    def test_the_start_reads_what_rung_71_kept(self):
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_saryoni_keys.awdbg')]
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_saryoni_keys.awdbg')]
        for line in [t for t in kept if t.startswith(('assert map ', 'assert journal B8_', 'assert bounty ',
                                                      'assert item key_'))]:
            self.assertIn(line, start)
        end = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_vivec_plan.awdbg')]
        for line in ('assert map %s' % PALACE, 'assert journal B8_MeetVivec = 55', 'assert bounty = 0',
                     'assert item wraithguard = 1', 'assert item bk_vivecs_plan = 1',
                     'call mechanics/saves/console_named_save vivec_plan'):
            self.assertIn(line, end)

    def test_the_rung_passes_with_wraithguard_the_plan_and_the_trap_disarmed(self):
        lines = self.run_plan()
        v, line = judge(lines)
        self.assertEqual(line, self.pass_line(), '\n'.join(v.lines()))
        self.assertFalse(v.intervened)
        ups = [x.split('(id: ')[1].split(')')[0] for x in lines if x.startswith('Event: Journal updated (id: B8_')]
        self.assertEqual(ups, ['B8_MeetVivec, index 50', 'B8_MeetVivec, index 55'])
        # the purse read at the start and the end, unchanged: nothing on the rung costs gold
        gold = [int(x.split()[-1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        self.assertEqual(gold, [saved_gold(VIVEC_PLAN)] * 2)
        self.assertEqual(saved_gold(VIVEC_PLAN), saved_gold(SARYONI) - sum(stage_trades(SARYONI, 'scrollbuy')[0][2]))
        # the archcanon's door opened by his key, the palace's by its own
        self.assertTrue([x for x in lines if x.startswith('interact: done: door opened: in_velothismall_ndoor_01 '
                                                          '(reference %d); also notice: Archcanon\'s Private Key used '
                                                          'to open lock;' % FANE_DOOR)])
        self.assertTrue([x for x in lines if x.startswith('interact: done: door used: ex_velothi_loaddoor_01 (reference '
                                                          '%d); also notice: Secret Palace Entrance Key used to open '
                                                          'lock;' % PALACE_DOOR)])

    def test_a_trap_that_goes_off_on_the_use_fails_the_palace_door(self):
        v, line = judge(self.run_plan(sprung=True))
        self.assertEqual(line, 'QUEST RESULT FAIL evidence step 2 %s (stage palacedoor): the trap trap_shock00 went off on door '
                               '137153\'s use: health 112 before, 89 after (key_vivec_secret carried; a key that opens a '
                               'lock disarms its trap)' % ql.RUNGS[2], '\n'.join(v.lines()))

    def test_a_door_never_read_with_its_trap_fails_before_the_use(self):
        # read without its trap (gone before the use) or never in focus: the loop's until fails, and the door is never
        # used (unmeasured is unverified, never a pass)
        for kw in ({'armed': False}, {'focus': False}):
            with self.subTest(**kw):
                lines = self.run_plan(**kw)
                v, line = judge(lines)
                self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 2 '), '\n'.join(v.lines()))
                self.assertIn('(stage palacedoor)', line)
                self.assertIn('until line ", trapped: trap_shock00" tries 4', line)
                self.assertFalse([x for x in lines if x.startswith('interact: start: door ex_velothi_loaddoor_01')])

    def test_the_trap_judge_names_what_it_lacks(self):
        trap = ql.QUESTS[VIVEC_PLAN]['stages'][2]['trap']
        use = 'interact: start: door ex_velothi_loaddoor_01, reference 137153, base, Exterior cell 4,-14 at global ' \
              '32863 -107009 2052; by walk over the path grid'
        read = 'Security: load door 137153 "Wooden Door": lock 100 (data 100), trapped: trap_shock00'

        def met(*lines):
            st = mock.Mock(id='palacedoor', lines=list(enumerate(lines)))
            return ql.Verdict.trap_met(trap, st)

        self.assertEqual(met(read, 'gethealth -> 80', use, 'gethealth -> 80'),
                         (None, ('palacedoor', 'trap_shock00', 137153, 'key_vivec_secret', 100, 80.0, 80.0)))
        self.assertIn('no read of door 137153\'s trap before its use', met('gethealth -> 80', use, 'gethealth -> 80')[0])
        self.assertIn('no read of door 137153\'s trap before its use', met('gethealth -> 80', use, read,
                                                                          'gethealth -> 80')[0])
        self.assertIn('read with the trap trap_fire00', met(read.replace('shock', 'fire'), 'gethealth -> 80', use,
                                                            'gethealth -> 80')[0])
        self.assertIn('read without a trap', met(read.split(', trapped')[0], 'gethealth -> 80', use,
                                                 'gethealth -> 80')[0])
        self.assertIn('no player->gethealth read before', met(read, use, 'gethealth -> 80')[0])
        self.assertIn('no player->gethealth read after', met(read, 'gethealth -> 80', use)[0])
        self.assertIn('health 80 before, 79 after', met(read, 'gethealth -> 80', use, 'gethealth -> 79')[0])
        self.assertIn('no use of door 137153', met(read, 'gethealth -> 80')[0])

    def test_a_save_without_saryonis_keys_stops_at_the_start(self):
        for key in ('key_archcanon_private', 'key_vivec_secret'):
            with self.subTest(key=key):
                saved = dict(self.SAVED, items=dict(self.SAVED['items'], **{key: 0}))
                v, line = judge(self.run_plan(saved=saved))
                self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
                self.assertIn('(stage start', line)
                self.assertIn(key, line)

    def test_wraithguard_not_given_fails_the_vivec_stage(self):
        talks = VIVEC_TALKS[:4] + (('business', 7215, a2_4('B8_MeetVivec', 50, MEETVIVEC_50)),) + VIVEC_TALKS[5:]
        v, line = judge(self.run_plan(talks=talks))
        self.assertTrue(line.startswith('QUEST RESULT FAIL '), '\n'.join(v.lines()))
        self.assertIn('(stage vivec)', line)
        self.assertIn('wraithguard', line)

    def test_the_rung_is_kept_as_the_named_save_file(self):
        lines = self.run_plan()
        said = [x for x in lines if x.startswith(('dbg savegame: ', 'dbg loadgame: ', 'Game restored'))]
        self.assertEqual([x.split(';')[0] for x in said], [
            'dbg savegame: saved file saves/files/vivec_plan.aws',
            'dbg loadgame: loading file saves/files/vivec_plan.aws', 'Game restored: Hors.'])


VIVEC_PLACE =re.compile(r'^#% place: map vivec_city exterior \S+ cell "(-?\d+),(-?\d+)"(?: .*?)? local (-?[\d.]+) '
                         r'(-?[\d.]+) (-?[\d.]+) global (-?[\d.]+) (-?[\d.]+) (-?[\d.]+)')
VIVEC_ROW = re.compile(r'^#% place: map vivec_city exterior ')


class VivecOriginTests(unittest.TestCase):
    """Vivec's exterior place rows (map vivec_city, Vivec's own frame, whose origin is 8192 -23040 in its quarter
    units: tests/test_quest_ladder_telvanni.py MapOriginTests holds the vf maps' rows): every row of the macro library
    and every vivec_city row of the models' PLACES with a global counts its local from that origin (global / 4 less
    the origin, height global / 4; within the macro rows' one decimal, within a unit for the models' whole numbers),
    and names the cell its global lies in (8192 units a cell). PLACE-ROWS-VIVEC-CELL-FRAME-75: 26 macro rows at nine
    places (Ebonheart's dock, Blatta Hateria, Alvela Saram, the Ministry of Truth's back door, the Hall of Wisdom's south
    door, the Foreign Quarter's canton door and three more) and five model rows were written in the cell's own frame
    (global less the cell's corner, the height as it is) until 2026-12-20."""

    @staticmethod
    def rows():
        """(file, cell, local, global) of every vivec_city exterior place row of the macro library that gives a local;
        such a row the pattern does not read fails here rather than going unread (a row of a global alone, as the
        levitation check's door row, has no local to judge)."""
        out, unread = [], []
        for p in sorted((ROOT / 'tests' / 'macros').rglob('*.awdbg')):
            for line in p.read_text(encoding='utf-8').splitlines():
                m = VIVEC_PLACE.match(line)
                if m:
                    out.append((p.name, [int(v) for v in m.group(1, 2)], [float(v) for v in m.group(3, 4, 5)],
                                [float(v) for v in m.group(6, 7, 8)]))
                elif VIVEC_ROW.match(line) and ' local ' in line:
                    unread.append((p.name, line))
        assert not unread, unread
        return out

    @staticmethod
    def model_rows():
        """The models' PLACES rows on map vivec_city with a global, as rows() gives them."""
        return [('PLACES %d' % ref, [int(v) for v in row[3].split(',')], [float(v) for v in row[5].split()[:3]],
                 [float(v) for v in row[6].split()[:3]]) for ref, row in sorted(PLACES.items())
                if row[2] == 'vivec_city' and row[3] and row[6] and row[5] not in (None, 'unknown')]

    @staticmethod
    def faults(rows, within=0.11):
        """The rows whose local is not global / 4 less the origin 8192 -23040 (height global / 4) within WITHIN, or
        whose cell is not the one their global lies in."""
        out = []
        for name, cell, lo, gl in rows:
            want = [gl[0] / 4 - 8192, gl[1] / 4 + 23040, gl[2] / 4]
            if max(abs(a - b) for a, b in zip(lo, want)) > within or cell != [int(gl[0] // 8192),
                                                                             int(gl[1] // 8192)]:
                out.append((name, cell, lo, gl))
        return out

    def test_every_vivec_row_counts_its_local_from_the_maps_origin(self):
        rows = self.rows()
        self.assertGreaterEqual(len([r for r in rows if r[0] == 'from_hlaalu_hortator_to_saryoni_keys.awdbg']), 4)
        self.assertGreaterEqual(len(rows), 57)
        self.assertEqual(self.faults(rows), [])
        # the rows written again: Ebonheart's dock in the boat's rungs, Alvela Saram in the Ministry's
        dock = [lo for name, _, lo, gl in rows if gl == [20426.1, -101409.1, 162.7]]
        self.assertEqual(dock, [[-3085.5, -2312.3, 40.7]] * 5)
        alvela = [lo for name, _, lo, gl in rows if gl == [31763.9, -101349.3, 3323.0]]
        self.assertEqual(alvela, [[-251.0, -2297.3, 830.8]] * 8)

    def test_every_vivec_row_of_the_models_counts_its_local_from_the_maps_origin(self):
        rows = self.model_rows()
        self.assertGreaterEqual(len(rows), 14)
        self.assertEqual(self.faults(rows, within=1.0), [])
        # the door tables that give a local without a global: the Ministry's back door and the canton's top door
        import quest_ladder_data as qd
        self.assertEqual(qd.FREED_DOORS[117273][2], '-564 -1854 908')
        self.assertEqual(qd.TOLD_DOORS[qd.CANTON_TOP][2], PLACES[qd.CANTON_TOP][5])

    def test_a_row_counted_from_the_cells_centre_or_corner_or_in_another_cell_fails(self):
        # Danso Indules's row (cell 4,-13) counted from the cell's centre, from its corner (the cell's own frame), and
        # named in the cell north of it
        gl = [32874.0, -99485.0, 1091.0]
        centre = [gl[0] / 4 - (4 * 2048 + 1024), gl[1] / 4 - (-13 * 2048 + 1024), gl[2] / 4]
        corner = [gl[0] - 4 * 8192, gl[1] + 13 * 8192, gl[2]]
        right = [26.5, -1831.2, 272.8]
        self.assertEqual(self.faults([('x', [4, -13], right, gl)]), [])
        self.assertEqual(len(self.faults([('x', [4, -13], centre, gl), ('y', [4, -12], right, gl),
                                          ('z', [4, -13], corner, gl)])), 3)
        self.assertEqual(len(self.faults([('z', [4, -13], [round(v) for v in corner], gl)], within=1.0)), 1)

    def test_a_vivec_row_the_pattern_cannot_read_fails(self):
        with mock.patch.object(Path, 'read_text', lambda self, encoding=None: (
                '#% place: map vivec_city exterior base cell "4,-13" local 26.5 -1831.2\n')):
            with mock.patch.object(Path, 'rglob', lambda self, pat: [ROOT / 'tests' / 'macros' / 'x.awdbg']):
                with self.assertRaises(AssertionError):
                    self.rows()


class ScriptJournalTests(unittest.TestCase):
    """The two global scripts' journal lines (All_Hortator after rung 70's Hlaalu Hortator, All_Nerevarine after rung
    59's Erabenimsun Nerevarine; the coordinator's decision of 2026-12-20): the ladder's verdict looks for each stage's
    own journal line only (tools/quest_ladder.py journal_rungs), so a line no stage asks for fails no rung, and rungs 59
    and 70 keep their expected journals as they are. Held here: rung 59's model run with the script's line after its
    stage's own passes with the same result line as without it; rung 70's keep reads B8_All_Hortator over the save rung
    71 starts from (the hand-over, MSQ-HANDOVER-KEEPS-UNKEPT-76), so its model plays the line after the belt, and a run without it stops at that keep by
    name, never at rung 71's start."""

    def test_the_all_hortator_line_after_curios_vote_is_read_at_its_keep(self):
        t = tqh.CURIO_TALKS
        line = a2_4('B8_All_Hortator', 50, ALL_HORTATOR_50)
        self.assertEqual(list(t[2][2])[-len(line):], line)
        talks = t[:2] + ((t[2][0], t[2][1], list(t[2][2])[:-len(line)]),) + t[3:]
        case = tqh.CurioVoteTests()
        plain, unscripted = judge(case.run_curio())[1], judge(case.run_curio(talks=talks))[1]
        self.assertTrue(plain.startswith('QUEST RESULT PASS'), plain)
        self.assertTrue(unscripted.startswith('QUEST RESULT FAIL evidence step ') and
                        '(stage curiokept): step failed: assert journal B8_All_Hortator >= 50 ' in unscripted, unscripted)

    def test_the_all_nerevarine_line_after_han_ammus_naming_fails_no_rung(self):
        t = tqz.HAN_TALKS
        k = [i for i, x in enumerate(t) if x[0] == 'name you Nerevarine'][0]
        talks = t[:k] + ((t[k][0], t[k][1], list(t[k][2]) + a2_4('B8_All_Nerevarine', 50, ALL_NEREVARINE_50)),) + \
            t[k + 1:]
        case = tqz.ErabenimsunNerevarineTests()
        plain, scripted = judge(case.run_han())[1], judge(case.run_han(talks=talks))[1]
        self.assertTrue(plain.startswith('QUEST RESULT PASS'), plain)
        self.assertEqual(scripted, plain)


if __name__ == '__main__':
    unittest.main()
