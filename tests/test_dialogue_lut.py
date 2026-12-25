# SPDX-License-Identifier: GPL-3.0-only
"""The dialogue table (tools/dialogue_lut.py, AWDL1; DIALOGUE-57, docs/DIALOGUE_DESIGN.md).

Synthetic records only (no game data): topics filtered by race, class, faction and actor, a disposition-gated answer
with the Info Refusal fallback, a Choice answer left for run time, a journal-gated answer, result scripts, topic names
in the answers' texts (hyperlinks), a Persuasion topic and a quest's journal entries. Checked: each NPC row's answers
equal the INFOs the shared filter lets that NPC say, in the original's order, up to the first without a run-time
condition; the condition records use the voice table's opcodes; the links, scripts, journal and size report; the
image step; and the engine's reader and first-match search (engine/aga/src/aw_dial.c with the shared evaluator
aw_glut.c AW_GlutCond) against this module's own answers for every NPC, topic and a spread of run-time states.
"""
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'src', ROOT / 'tools', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import dialogue_lut as D  # noqa: E402
import greeting_lut as G  # noqa: E402
import mwad.dialogue as dialogue  # noqa: E402
from test_greeting_lut import NPCS, f, info, kinds as voice_kinds  # noqa: E402

CHOICE = ('01500', 1)                          # Choice == 1
CHOICE2 = ('01500', 2)
JOURNAL = ('04JX3A1_Fargoth', 10)              # journal A1_Fargoth >= 10
RANDOM = ('02fX3Random100', 50)
LOCAL = ('03sX0ringfound', 1)                  # the speaker's script local ringfound == 1
SCRIPT = 'begin fargothscript\nfloat mood\nshort ringfound\nend\n'   # ringfound is slot 1


def result(fields, script):
    return fields + [f('BNAM', script)]


def journal_info(identifier, index, line, name=False, finished=False):
    fields = [f('INAM', identifier), ('DATA', struct.pack('<iibbbb', 4, index, -1, -1, -1, 0))]
    fields.append(f('NAME', line))
    if name:
        fields.append(('QSTN', b'\1'))
    if finished:
        fields.append(('QSTF', b'\1'))
    return fields


TOPICS = {
    'background': [info('b0', 'Welcome, guild member.', kind=0, DNAM='Mages Guild'),
                   info('b1', 'I am Fargoth, of Seyda Neen. Ask about @my ring#.', kind=0, ONAM='fargoth'),
                   info('b2', 'A guild mage. See the Mages Guild.', kind=0, FNAM='Mages Guild', disp=60),
                   info('b3', 'Just a Dunmer, outlander.', kind=0, RNAM='Dark Elf'),
                   info('b4', 'Nothing much.', kind=0)],
    'my ring': [result(info('r1', 'You found it? Thank you!', kind=0, ONAM='fargoth', scvr=[JOURNAL]),
                       'Journal "A1_Fargoth" 20\nModDisposition 10'),
                result(info('r2', 'Will you help me?', kind=0, ONAM='fargoth'),
                       'Choice "Yes" 1 "No" 2')],
    'help': [info('c0', 'You found it!', kind=0, ONAM='fargoth', scvr=[LOCAL]),
             info('c1', 'Good, good.', kind=0, ONAM='fargoth', scvr=[CHOICE]),
             info('c2', 'Hmph.', kind=0, ONAM='fargoth', scvr=[CHOICE2]),
             info('c3', 'Help with what?', kind=0, disp=30),
             result(info('cc', 'Report to the guild.', kind=0, ONAM='chargen captain'),
                    'AddTopic "Background"\nAddTopic "my ring"\nAddTopic "no such topic"')],
    'latest rumors': [info('l1', 'They say the background of things matters.', kind=0, scvr=[RANDOM]),
                      info('l2', 'Nothing new.', kind=0, CNAM='Mage', disp=90)],
    'info refusal': [info('x1', 'I do not want to talk about that.', kind=0)],
    'admire success': [info('p1', 'You flatter me.', kind=3)],
    'a1_fargoth': [journal_info('j0', 0, 'Fargoth\'s Ring', name=True),
                   journal_info('j2', 20, 'I gave the ring back.', finished=True),
                   journal_info('j1', 10, 'I found a ring.')],
    # the greetings: picked when the conversation opens (journal-gated, disposition-gated, a race's; then the next
    # Greeting topic), their result scripts and links kept like a topic's
    'greeting 0': [info('g0', 'About that ring...', kind=2, scvr=[JOURNAL]),
                   info('g1', 'Ah, you again. Ask about @my ring#.', kind=2, ONAM='fargoth', disp=70),
                   result(info('g2', 'Hello, sera.', kind=2, RNAM='Dark Elf'), 'AddTopic "Help"')],
    'greeting 1': [info('g3', 'Greetings, traveller.', kind=2, CNAM='Mage', disp=40),
                   info('g4', 'What do you want?', kind=2, RNAM='Breton')],
    'hello': [info('h1', 'Hi.', kind=1)],
}
DIALS = {'background': ('Background', 0), 'my ring': ('my ring', 0), 'help': ('Help', 0),
         'latest rumors': ('latest rumors', 0), 'info refusal': ('Info Refusal', 0),
         'admire success': ('Admire Success', 3), 'a1_fargoth': ('A1_Fargoth', 4), 'greeting 0': ('Greeting 0', 2),
         'greeting 1': ('Greeting 1', 2), 'hello': ('Hello', 1)}


# the Mages Guild's FADT (FACTION-RANK-58): Intelligence and Willpower; rank R asks attributes 30+5R, skills 10+5R
# and 5+5R, faction reputation 3R; favoured skills Destruction .. Restoration (one slot empty)
MAGES_FADT = (struct.pack('<2i', 1, 2) + b''.join(struct.pack('<5i', 30 + 5 * r, 30 + 5 * r, 10 + 5 * r, 5 + 5 * r, 3 * r)
                                                  for r in range(10)) +
              struct.pack('<7i', 10, 11, 12, 13, 14, 15, -1) + struct.pack('<i', 0))


def kinds():
    k = voice_kinds()
    k['DIAL'] = {t: kind for t, (_n, kind) in DIALS.items()}
    k['NPC_'] = dict(k['NPC_'], fargoth=k['NPC_']['fargoth'] + [f('SCRI', 'FargothScript')])
    k['SCPT'] = {'fargothscript': [('SCHD', b'FargothScript'.ljust(52, b'\0')), f('SCTX', SCRIPT)]}
    k['GMST'] = dict(k['GMST'], **{n.casefold(): [f('NAME', n), ('INTV', struct.pack('<i', int(v))) if n[0] == 'i'
                                                  else ('FLTV', struct.pack('<f', v))]
                                   for n, v in DISPOSITION_SETTINGS.items()})
    k['FACT'] = dict(k['FACT'])
    k['FACT']['mages guild'] = k['FACT']['mages guild'] + [f('ANAM', 'Mages Guild'), ('INTV', struct.pack('<i', 3)),
                                                           f('ANAM', 'Fighters Guild'), ('INTV', struct.pack('<i', -2)),
                                                           ('FADT', MAGES_FADT)]
    k['FACT']['fighters guild'] = [f('NAME', 'Fighters Guild'), f('FNAM', 'Fighters Guild'),
                                   f('ANAM', 'Mages Guild'), ('INTV', struct.pack('<i', 1))]
    return k


# the disposition's game settings (test values in the game's range; the table copies whatever the data has)
DISPOSITION_SETTINGS = {'fDispRaceMod': 5.0, 'fDispPersonalityMult': 0.5, 'fDispPersonalityBase': 50.0,
                        'fDispFactionRankMult': 0.5, 'fDispFactionRankBase': 1.0, 'fDispFactionMod': 3.0,
                        'fDispCrimeMod': 0.001, 'fDispDiseaseMod': -10.0, 'fDispWeaponDrawn': -5.0,
                        # persuasion: the original's values (Morrowind.esm)
                        'fPersonalityMod': 5.0, 'fLuckMod': 10.0, 'fReputationMod': 1.0, 'fLevelMod': 5.0,
                        'fBribe10Mod': 35.0, 'fBribe100Mod': 75.0, 'fBribe1000Mod': 150.0, 'iPerMinChance': 5,
                        'iPerMinChange': 1, 'fPerDieRollMult': 0.15, 'fPerTempMult': 1.0, 'fFatigueBase': 1.25,
                        'fFatigueMult': 0.5, 'iTrainingMod': 10,
                        'fSpellValueMult': 10.0, 'fRepairMult': 1.0, 'fEffectCostMult': 0.5,
                        'fSpellMakingValueMult': 7.0, 'fEnchantmentValueMult': 1000.0,
                        'fEnchantmentChanceMult': 3.0, 'fEnchantmentConstantChanceMult': 0.5,
                        'fEnchantmentConstantDurationMult': 100.0, 'fEnchantmentMult': 0.1,
                        'iSoulAmountForConstantEffect': 400,
                        # the haggle: the original's values (Morrowind.esm)
                        'fDispositionMod': 1.0, 'fBargainOfferBase': 50.0, 'fBargainOfferMulti': -4.0}
MGEF_FLAGS = 0x4 | 0x8                        # no duration, no magnitude
PEOPLE = [   # personality, luck, reputation, speechcraft, mercantile, level, fatigue (current / maximum)
    (40, 40, 0, 5, 5, 1, 1.0), (75, 55, 20, 60, 45, 12, 0.8), (30, 50, 5, 15, 30, 3, 0.0), (100, 100, 80, 100, 100, 40, 1.0)]


def brute_force(k, ident, topic):
    """What the NPC's topic should walk: every INFO the shared filter (with Choice for run time) lets it say, in
    order, up to the first without a run-time condition."""
    context = D.TopicContext(k, ident, G.NO_CELL)
    out = []
    for fields in TOPICS[topic]:
        runtime = context.compile(fields)
        if runtime is None:
            continue
        out.append((D.EXPLICIT_LINK.sub(r'\1', dialogue.text(fields, 'NAME')), len(runtime)))   # markers stripped
        if not runtime:
            break
    return out


def ref_holds(t, cond, state):
    """The engine's condition test (aw_glut.c AW_GlutCond) for the expectations; None for a disposition test that
    failed (the refusal rule)."""
    op, cmp, operand, value = cond
    compare = [lambda x, v: x == v, lambda x, v: x != v, lambda x, v: x > v, lambda x, v: x >= v,
               lambda x, v: x < v, lambda x, v: x <= v][cmp & 7]
    if op == G.OP_FUNC:
        if operand == dialogue.FUNCTIONS.index('Choice'):
            return compare(state['choice'], value)
        x = t['fixture'].get(operand)
        return x is not None and compare(x, value)
    if op == G.OP_RANDOM100:
        return compare(state['random'], value)
    live = state.get('live')
    if op == G.OP_DISP:
        return compare(state['disposition'], value)
    if op in (G.OP_JOURNAL, G.OP_DEAD):
        kind = 'journal' if op == G.OP_JOURNAL else 'dead'
        return compare((live or {}).get(kind, {}).get(t['names'][operand], 0), value)
    if op in (G.OP_LOCAL, G.OP_NOTLOCAL):
        v = (live or {}).get('local', {}).get(operand & 0x3FFF, 0)
        return compare(v, value) if op == G.OP_LOCAL else not compare(v, value)
    if op == G.OP_GLOBAL:
        name, start = t['globals'][operand]
        return compare((live or {}).get('global', {}).get(name, start), value)
    if op == G.OP_ITEM:
        item = t['names'][operand] if operand < len(t['names']) else None
        if live is not None:
            return compare(live.get('item', {}).get(item, 0), value)
        return item is not None and item != 'gold_001' and compare(0, value)
    if op == G.OP_PCFACTION:
        if live is None:
            return False
        faction = t['names'][operand] if operand != D.NONE16 else state.get('faction')
        rank = live.get('rank', {}).get(faction, -1) if faction else -1
        return rank >= 0 and rank >= value
    if op == G.OP_CELL:
        cell, want = state.get('cell'), t['names'][operand] if operand < len(t['names']) else None
        if not cell:
            return False
        match = bool(want) and cell.casefold().startswith(want.casefold())
        return match if value else not match
    raise AssertionError('no reference for opcode %d' % op)


def ref_pick(t, npc, topic, state):
    """(answer entry or -1, refused) by OpenMW's first-match rule with the disposition test apart."""
    refused = False
    for e in D.candidates(t, npc, topic):
        _text, first, _s, _l, _n, n, _f = t['entries'][e]
        conds = t['conds'][first:first + n]
        other = all(ref_holds(t, c, state) for c in conds if c[0] != G.OP_DISP)
        disp = all(ref_holds(t, c, state) for c in conds if c[0] == G.OP_DISP)
        if other and disp:
            return e, False
        refused = refused or other
    return -1, refused


def pytest_f32(v):
    return struct.unpack('<f', struct.pack('<f', v))[0]


DISPOSITION_CASES = [   # base, same race, personality, bounty, faction, player ranks, diseased, weapon drawn
    (50, 1, 60, 0, 'mages guild', {'mages guild': (2, False)}, 0, 0),
    (50, 0, 50, 0, 'mages guild', {'mages guild': (2, True)}, 0, 0),
    (50, 0, 50, 0, 'mages guild', {'fighters guild': (1, False)}, 0, 0),
    (40, 1, 33, 1200, 'fighters guild', {'mages guild': (0, False), 'fighters guild': (4, False)}, 1, 1),
    (90, 1, 100, 0, None, {}, 0, 0), (3, 0, 10, 99999, None, {}, 1, 1), (61, 0, 47, 7, 'mages guild', {}, 0, 1)]


def link_fields(t, entry):
    """(each linked topic once in text order, the spans 'offset:length:topic,...') of an entry, '-' for none."""
    if entry < 0 or t['entries'][entry][3] == D.NONE32:
        return '-', '-'
    _text, _first, _script, link, n, _c, _f = t['entries'][entry]
    spans = t['links'][link:link + n]
    topics = []
    for _o, _l, topic in spans:
        if topic not in topics:
            topics.append(topic)
    return ','.join(map(str, topics)) or '-', ','.join('%d:%d:%d' % s for s in spans) or '-'


def ref_list(t, npc, known, state):
    """The window's topic list (OpenMW getAvailableTopics): Topic kind, known, and an answer or a refusal."""
    out = []
    for topic in sorted(t['rows'][npc]):
        if t['topics'][topic][1] != D.KIND_TOPIC or topic not in known:
            continue
        got, refused = ref_pick(t, npc, topic, state)
        if got >= 0 or refused:
            out.append(topic)
    return out


def ref_greeting(t, npc, state):
    """The greeting entry (OpenMW startDialogue: the first Greeting topic in order with a passing answer, no Info
    Refusal fallback), -1 none."""
    for topic in sorted(t['rows'][npc]):
        if t['topics'][topic][1] == D.KIND_GREETING:
            got, _refused = ref_pick(t, npc, topic, state)
            if got >= 0:
                return got
    return -1


def ref_refusal(t, npc, topic, state):
    """SERVICE-REFUSAL-UNCLOTHED-60: the topic "Service Refusal" as a service is picked (OpenMW
    DialogueManager::checkServiceRefused, Filter::testDisposition inverted): the first answer whose other tests hold
    and whose disposition test fails (an INFO of disposition 0 has none: it always passes); no Info Refusal."""
    for e in D.candidates(t, npc, topic):
        _text, first, _s, _l, _n, n, _f = t['entries'][e]
        conds = t['conds'][first:first + n]
        if all(ref_holds(t, c, state) for c in conds if c[0] != G.OP_DISP) and \
                not any(ref_holds(t, c, state) for c in conds if c[0] == G.OP_DISP):
            return e
    return -1


def ref_answer(t, npc, topic, state):
    got, refused = ref_pick(t, npc, topic, state)
    if got < 0 and refused and t['info_refusal'] is not None and topic != t['info_refusal']:
        got, _ = ref_pick(t, npc, t['info_refusal'], state)
    return got


class DialogueTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw, cls.report = D.build(kinds(), TOPICS, DIALS)
        cls.t = D.read(cls.raw)
        cls.order = G.plan_npcs(kinds())[0]
        cls.names = [n for n, _ in cls.t['topics']]

    def answers(self, ident, name):
        return [a[0] for a in D.answers(self.t, self.order.index(ident), self.names.index(name))]

    def test_topics_sorted_by_name_with_kinds(self):
        self.assertEqual(self.t['topics'], [('Admire Success', 3), ('Background', 0), ('Greeting 0', 2),
                                            ('Greeting 1', 2), ('Help', 0), ('Info Refusal', 0), ('latest rumors', 0),
                                            ('my ring', 0)])
        self.assertEqual(self.t['info_refusal'], 5)
        self.assertEqual(self.report['npcs'], len(NPCS))

    def test_greeting_candidates_kept_with_their_conditions(self):
        # the table keeps every greeting an NPC may say with its run-time conditions, never one chosen line
        g0 = self.names.index('Greeting 0')
        found = D.answers(self.t, self.order.index('fargoth'), g0)
        self.assertEqual([a[0] for a in found], ['About that ring...', 'Ah, you again. Ask about my ring.'])
        self.assertEqual(found[1][3], [(G.OP_DISP, 3, 0, 70)])
        self.assertEqual(found[1][2], [(25, 7, self.names.index('my ring'))])
        dunmer = D.answers(self.t, self.order.index('dunmer_f'), g0)
        self.assertEqual(dunmer[-1][:2], ('Hello, sera.', 'AddTopic "Help"'))
        t, state = self.t, {'choice': -1, 'random': 50, 'disposition': 50}

        def said(ident, **change):
            e = ref_greeting(t, self.order.index(ident), dict(state, **change))
            return t['text'](t['entries'][e][0]) if e >= 0 else None
        self.assertEqual(said('fargoth', disposition=80), 'Ah, you again. Ask about my ring.')
        self.assertEqual(said('fargoth'), None)                      # below 70 and no other greeting for him
        self.assertEqual(said('dunmer_f'), 'Hello, sera.')
        self.assertEqual(said('mage'), 'Greetings, traveller.')      # Greeting 0 has none for her: Greeting 1
        self.assertEqual(said('mage', disposition=10), 'What do you want?')   # a Breton: the next answer
        self.assertEqual(said('breton_m'), 'What do you want?')

    def test_static_filters(self):
        member = 'Welcome, guild member.'          # the player's faction test is left for run time, for everyone
        self.assertEqual(self.answers('fargoth', 'Background'),
                         [member, 'I am Fargoth, of Seyda Neen. Ask about my ring.'])   # the marker stripped
        self.assertEqual(self.answers('mage', 'Background'),
                         [member, 'A guild mage. See the Mages Guild.', 'Nothing much.'])
        self.assertEqual(self.answers('dunmer_f', 'Background'), [member, 'Just a Dunmer, outlander.'])
        self.assertEqual(self.answers('breton_m', 'Background'), [member, 'Nothing much.'])
        pc_faction = D.answers(self.t, self.order.index('breton_m'), self.names.index('Background'))[0][3]
        self.assertEqual([(c[0], self.t['names'][c[2]], c[3]) for c in pc_faction], [(G.OP_PCFACTION, 'mages guild', -1)])
        self.assertEqual(self.t['rows'][self.order.index('breton_m')].get(self.names.index('my ring')), None)

    def test_rows_match_the_filter_for_every_npc_and_topic(self):
        k = kinds()
        for ident in NPCS:
            for t, name in enumerate(self.names):
                key = next(x for x in TOPICS if DIALS.get(x, ('',))[0] == name)
                with self.subTest(npc=ident, topic=name):
                    got = [(a[0] or '', len(a[3])) for a in D.answers(self.t, self.order.index(ident), t)]
                    self.assertEqual(got, brute_force(k, ident, key))

    def test_condition_records_scripts_and_links(self):
        npc, ring = self.order.index('fargoth'), self.names.index('my ring')
        found, ask = D.answers(self.t, npc, ring)
        self.assertEqual(found[1], 'Journal "A1_Fargoth" 20\nModDisposition 10')
        self.assertEqual(found[3][0][:2], (G.OP_JOURNAL, 3))
        self.assertEqual(self.t['names'][found[3][0][2]], 'a1_fargoth')
        self.assertEqual(ask[1], 'Choice "Yes" 1 "No" 2')
        choice = D.answers(self.t, npc, self.names.index('Help'))
        # the speaker's script local by its slot in FargothScript (ringfound: slot 1, a short)
        self.assertEqual(choice[0][3], [(G.OP_LOCAL, 0, 1, 1)])
        self.assertEqual(choice[1][3], [(G.OP_FUNC, 0, dialogue.FUNCTIONS.index('Choice'), 1)])
        self.assertEqual(choice[3][3], [(G.OP_DISP, 3, 0, 30)])
        background = D.answers(self.t, npc, self.names.index('Background'))[1]
        # the explicit marker '@my ring#' stripped from the shown text, its span on the topic
        self.assertEqual(background[0], 'I am Fargoth, of Seyda Neen. Ask about my ring.')
        self.assertEqual(background[2], [(39, 7, self.names.index('my ring'))])
        mage = D.answers(self.t, self.order.index('mage'), self.names.index('Background'))[1]
        self.assertEqual(mage[2], [])                                           # "Mages Guild" is no topic
        rumor = D.answers(self.t, npc, self.names.index('latest rumors'))[0]
        self.assertEqual(rumor[2], [(13, 10, self.names.index('Background'))])

    def test_local_slots_follow_the_script_compiler(self):
        from mwscript.lexer import tokenize
        from mwscript.parser import declarations
        self.assertEqual(declarations(tokenize(SCRIPT, []))['ringfound'], ('s', 1))
        self.assertEqual(D.with_slots((('Local', 'mood', '0', 1.5),), {'mood': ('f', 0)}),
                         (('Local', 'mood#0f', '0', 1.5),))

    def test_link_rule(self):
        find = D.link_finder(['Background', None, 'my ring', 'ring'])
        self.assertEqual(find('My Ring, the ring, a ringing background.'), [2, 3, 0])
        self.assertEqual(find('backgrounds'), [])
        spans = D.span_finder(['Background', None, 'my ring', 'ring'])
        # OpenMW's rule: a name starts at a word separator, the longest of overlapping names wins; an explicit marker
        # is stripped and linked when it names a topic, kept as plain text when it does not; the text after a marker
        # is a new segment (a name may start right after it). Ours adds the word's end (DIALOGUE-LINKS-62):
        # "ringing" does not link "ring", a plural ("backgrounds") still links
        self.assertEqual(spans('My Ring, the ring, a ringing background.'),
                         ('My Ring, the ring, a ringing background.', [(0, 7, 2), (13, 4, 3), (29, 10, 0)]))
        self.assertEqual(spans('Ask about @my ring# or @nothing#, then ring.'),
                         ('Ask about my ring or nothing, then ring.', [(10, 7, 2), (35, 4, 3)]))
        self.assertEqual(spans('@ring#s and backgrounds'), ('rings and backgrounds', [(0, 4, 3), (10, 10, 0)]))
        self.assertEqual(spans('(ring) "ring" [ring] xring'), ('(ring) "ring" [ring] xring',
                                                                  [(1, 4, 3), (8, 4, 3), (15, 4, 3)]))
        self.assertEqual(spans('@ring\x7f\x7f# and an @ unclosed'), ('ring and an @ unclosed', [(0, 4, 3)]))

    def test_persuasion_topic_kept_for_every_npc(self):
        for ident in NPCS:
            self.assertEqual(self.answers(ident, 'Admire Success'), ['You flatter me.'])

    def test_disposition_settings_and_factions(self):
        self.assertEqual(self.t['settings'], {k: pytest_f32(v) for k, v in DISPOSITION_SETTINGS.items()})
        self.assertEqual(tuple(self.t['settings']), D.SETTINGS)
        self.assertEqual(self.t['factions'], ['fighters guild', 'mages guild'])
        self.assertEqual(sorted(self.t['reactions']), [(0, 1, 1), (1, 0, -2), (1, 1, 3)])
        self.assertEqual(self.report['settings_missing'], [])
        t = self.t
        # base 50, same race +5, personality 60: +5; a member of the Mages Guild at rank 2: (0.5*2+1)*3*3 = 18
        self.assertEqual(D.derived_disposition(t, 50, True, 60, 0, 'mages guild', {'mages guild': (2, False)}), 78)
        # expelled from the NPC's own faction: no faction term
        self.assertEqual(D.derived_disposition(t, 50, False, 50, 0, 'mages guild', {'mages guild': (2, True)}), 50)
        # a Fighters Guild member before a mage: the lowest reaction, -2: (0.5*1+1)*3*-2 = -9
        self.assertEqual(D.derived_disposition(t, 50, False, 50, 0, 'mages guild', {'fighters guild': (1, False)}),
                         41)
        # a bounty of 5000: -5; clamped to 0..100
        self.assertEqual(D.derived_disposition(t, 30, False, 50, 5000, None, {}), 25)
        self.assertEqual(D.derived_disposition(t, 5, False, 0, 0, None, {}), 0)
        self.assertEqual(D.derived_disposition(t, 5, False, 0, 0, None, {}, clamp=False), -20)

    def test_rank_names(self):
        mages = self.t['rank_names'][self.t['factions'].index('mages guild')]
        self.assertEqual(mages[:4], ['Associate', 'Apprentice', 'Journeyman', ''])
        self.assertEqual(len(mages), D.RANKS)

    def test_rank_requirement_rule(self):
        t, stats = self.t, [40] * 27
        # not a member: rank 0's requirements (30, 10 and 5, reputation 0): both met
        self.assertEqual(D.rank_requirement(t, 'mages guild', -1, [40] * 8, stats, 0), 3)
        # rank 3 asks 50 attributes, 30 and 25 skills, reputation 12 for rank 4: the skills met, not the rest
        self.assertEqual(D.rank_requirement(t, 'Mages Guild', 3, [40] * 8, stats, 11), 0)
        self.assertEqual(D.rank_requirement(t, 'Mages Guild', 3, [50] * 8, stats, 12), 3)
        # the second-best favoured skill short: the skill part fails
        low = [0] * 27
        low[10] = 99
        self.assertEqual(D.rank_requirement(t, 'mages guild', 3, [50] * 8, low, 12), 2)
        # the last rank, an unknown faction, a faction with no FADT (zeros: met)
        self.assertEqual(D.rank_requirement(t, 'mages guild', 9, [99] * 8, [99] * 27, 99), 0)
        self.assertEqual(D.rank_requirement(t, 'no such faction', 0, [99] * 8, [99] * 27, 99), 0)
        self.assertEqual(D.rank_requirement(t, 'fighters guild', 0, [0] * 8, [0] * 27, 0), 3)

    def test_persuasion_rule(self):
        t = self.t
        keys = ('personality', 'luck', 'reputation', 'speechcraft', 'mercantile', 'level', 'fatigue')
        weak, strong = (dict(zip(keys, PEOPLE[i])) for i in (0, 3))
        # a strong speaker admiring a weak one at 50: a sure success, the change by the roll
        r = D.persuade(t, 0, strong, weak, 50, 10)
        self.assertTrue(r['success'])
        self.assertGreater(r['temp'], 0)
        self.assertEqual(r['perm'], r['temp'])                      # fPerTempMult 1
        # the weak one: only the minimum chance (iPerMinChance 5) above a roll of 5
        self.assertFalse(D.persuade(t, 0, weak, strong, 50, 50)['success'])
        self.assertTrue(D.persuade(t, 0, weak, strong, 50, 0)['success'])
        # a successful taunt raises Fight and lowers Flee; intimidation the other way
        taunt = D.persuade(t, 2, strong, weak, 50, 10, fight=30, flee=30)
        self.assertTrue(taunt['success'])
        self.assertGreater(taunt['fight'], 30)
        self.assertLess(taunt['flee'], 30)
        scare = D.persuade(t, 1, strong, weak, 50, 10, fight=30, flee=30)
        self.assertLess(scare['fight'], 30)
        self.assertGreater(scare['flee'], 30)
        # never past 0..100
        self.assertEqual(D.persuade(t, 5, strong, weak, 98, 0)['temp'], 2)

    def test_start_topics_from_the_census_captain(self):
        self.assertEqual([self.names[t] for t in self.t['start']], ['Background', 'my ring'])

    def test_journal(self):
        self.assertEqual(self.t['quests'], [('A1_Fargoth', [(0, D.QUEST_NAME, "Fargoth's Ring"),
                                                            (10, 0, 'I found a ring.'),
                                                            (20, D.QUEST_FINISHED, 'I gave the ring back.')])])

    def test_report_and_budget(self):
        r = self.report
        self.assertEqual(r['bytes'], len(self.raw))
        self.assertEqual(r['resident_bytes'], self.t['resident_bytes'])
        self.assertEqual(r['conversation_bytes'], self.t['conversation_bytes'])
        self.assertEqual(r['resident_bytes'], D.HEADER + 8 * len(self.names) + 4 * len(NPCS) +
                         4 * len(dialogue.FUNCTIONS) + (len(dialogue.FUNCTIONS) + 7) // 8 + 2 + 4 +
                         4 * len(D.SETTINGS) + D.FACTION_ID * 2 + 4 * 3)
        self.assertEqual(sum(r['section_bytes'].values()) + D.HEADER, r['bytes'])
        self.assertLessEqual(r['resident_bytes'], D.RESIDENT_BUDGET)

    def test_first_match_reference(self):
        npc, t = self.order.index('fargoth'), self.t
        helped = self.names.index('Help')
        base = {'choice': -1, 'random': 0, 'disposition': 50}
        self.assertEqual(t['text'](t['entries'][ref_answer(t, npc, helped, dict(base, choice=1))][0]), 'Good, good.')
        self.assertEqual(t['text'](t['entries'][ref_answer(t, npc, helped, base)][0]), 'Help with what?')
        refused = ref_answer(t, npc, helped, dict(base, disposition=10))
        self.assertEqual(t['text'](t['entries'][refused][0]), 'I do not want to talk about that.')


# ---- creature speakers (DIALOGUE-CREATURE-SPEAKERS-66): the voice table's creature fixture (tests/test_greeting_lut.py)
# plus a creature merchant and a unique story character with topics, greetings and a script local
CREATURE_TOPICS = {   # appended after the NPCs' INFOs of each topic
    'background': [info('cb1', 'Whaddaya think? I am a mudcrab.', kind=0, ONAM='mudcrab', disp=30),
                   info('cb2', 'Guild business.', kind=0, ONAM='vivec_god', DNAM='Mages Guild'),
                   info('cb3', 'I am Vivec.', kind=0, ONAM='vivec_god', FNAM='Temple', RNAM='Dark Elf', rank=5)],
    'help': [info('cc1', 'Pick one.', kind=0, ONAM='scamp', scvr=[CHOICE]),
             info('cc2', 'Greeted twice.', kind=0, ONAM='scamp', scvr=[('03sX0scampgreet', 1)])],
    'greeting 0': [info('cg0', 'Mortal.', kind=2, ONAM='vivec_god', gender=1)],
}


def creature_dialogue():
    """(kinds, topics) of the dialogue fixture with the creature speakers."""
    import test_greeting_lut as voice_fixture
    k = voice_fixture.creature_kinds(kinds())
    k['CREA'].update(mudcrab=voice_fixture.creature_record('mudcrab', 'Mudcrab', level=1, services=0x2003),
                     vivec_god=voice_fixture.creature_record('vivec_god', 'Vivec', level=100))
    topics = voice_fixture.creature_topics(TOPICS)
    for t, extra in CREATURE_TOPICS.items():
        topics[t] = topics[t] + extra
    return k, topics


def named_answers(t, row, topic):
    """D.answers with each condition's operand by what it names (a Local's is its script slot)."""
    return [(text, script, links, [(op, cmp, t['globals'][x][0] if op == G.OP_GLOBAL else
                                    t['names'][x] if op in G.NAMED and op not in (G.OP_LOCAL, G.OP_NOTLOCAL) and
                                    x != G.NONE16 else x, v) for op, cmp, x, v in conds])
            for text, script, links, conds in D.answers(t, row, topic)]


class TradePriceRules(unittest.TestCase):
    """TRANSACTIONS-AS-ORIGINAL-75 (row 1 of the audit): the barter pages' price against figures worked by hand from
    OpenMW 0.53 mwmechanics/mechanicsmanagerimp.cpp getBarterOffer and mwgui/tradewindow.cpp updateOffer 609-641
    ("The offered price must be capped at 75% of the base price to avoid exploits connected to buying and selling the
    same item"), the fatigue term 1.25 of a rested person (fFatigueBase 1.25)."""
    TABLE = {'settings': {'fFatigueBase': 1.25, 'fFatigueMult': 0.5}}
    PLAYER = dict(personality=100, luck=100, reputation=0, speechcraft=0, mercantile=100, level=1, fatigue=1)
    PLAIN = dict(personality=0, luck=0, reputation=0, speechcraft=0, mercantile=0, level=1, fatigue=1)
    MERCHANT = dict(personality=0, luck=0, reputation=0, speechcraft=0, mercantile=5, level=1, fatigue=1)

    def price(self, base, buying, player, npc, disposition, creature=False):
        return D.trade_price(self.TABLE, base, buying, player, dict(npc, creature=creature), disposition)

    def test_a_skilled_seller_gets_at_most_three_quarters(self):
        # offer 100 x 0.01 x (50 + 0.5 x (212.5 - 6.25)) = 153; an NPC gives at most 75
        self.assertEqual(D.barter_offer(self.TABLE, 100, False, self.PLAYER, self.MERCHANT, 100), 153)
        self.assertEqual(self.price(100, False, self.PLAYER, self.MERCHANT, 100), 75)

    def test_a_skilled_buyer_pays_at_least_three_quarters(self):
        # offer 100 x 0.01 x (100 - 0.5 x 206.25) is below 1: max(1, ...) = 1; the player pays at least 75
        self.assertEqual(D.barter_offer(self.TABLE, 100, True, self.PLAYER, self.MERCHANT, 100), 1)
        self.assertEqual(self.price(100, True, self.PLAYER, self.MERCHANT, 100), 75)

    def test_an_even_trade_is_left_alone(self):
        self.assertEqual(self.price(100, False, self.PLAIN, self.PLAIN, 50), 50)
        self.assertEqual(self.price(100, True, self.PLAIN, self.PLAIN, 50), 100)

    def test_a_creature_trades_at_the_base_price(self):
        # getBarterOffer returns the base price for a creature; updateOffer caps only an NPC's
        self.assertEqual(self.price(100, False, self.PLAYER, self.MERCHANT, 100, creature=True), 100)
        self.assertEqual(self.price(100, True, self.PLAYER, self.MERCHANT, 100, creature=True), 100)
        # and a creature's services: its base price, whatever the persons (spells: max(1, cost x fSpellValueMult))
        table = {'settings': dict(self.TABLE['settings'], fSpellValueMult=10.0)}
        self.assertEqual(D.spell_price(table, 4, self.PLAYER, dict(self.MERCHANT, creature=True), 100), 40)

    HAGGLE = {'settings': dict(TABLE['settings'], fDispositionMod=1.0, fBargainOfferBase=50.0, fBargainOfferMulti=-4.0)}

    def haggle(self, buying, asked, offered, player, npc, disposition, roll, creature=False):
        return D.haggle(self.HAGGLE, buying, asked, offered, player, dict(npc, creature=creature), disposition, roll)

    def test_an_offer_as_good_as_the_merchants_is_taken_without_a_roll(self):
        # haggle(): "accept if merchant offer is better than player offer", before any roll and for a creature too
        self.assertEqual(self.haggle(True, 100, 100, self.PLAIN, self.MERCHANT, 50, 100), (D.HAGGLE_TAKEN, None))
        self.assertEqual(self.haggle(True, 100, 120, self.PLAIN, self.MERCHANT, 0, 100), (D.HAGGLE_TAKEN, None))
        self.assertEqual(self.haggle(False, 50, 40, self.PLAIN, self.MERCHANT, 0, 100, True), (D.HAGGLE_TAKEN, None))

    def test_a_creature_refuses_every_haggle(self):
        self.assertEqual(self.haggle(True, 100, 99, self.PLAYER, self.MERCHANT, 100, 1, True), (D.HAGGLE_CREATURE, None))

    def test_the_haggle_worked_by_hand(self):
        # a plain player buying at 90 what is asked at 100, disposition 50: d = 100 x 10 / 100 = 10, the player's term
        # 0, the merchant's 5 x 1.25 = 6.25, int(-6.25) = -6 (towards 0, not -7): x = -4 x 10 + 50 - 6 = 4
        self.assertEqual(self.haggle(True, 100, 90, self.PLAIN, self.MERCHANT, 50, 4), (D.HAGGLE_ACCEPTED, 4.0))
        self.assertEqual(self.haggle(True, 100, 90, self.PLAIN, self.MERCHANT, 50, 5), (D.HAGGLE_REFUSED, 4.0))
        # a skilled player at disposition 100: (50 + 100 + 10 + 20) x 1.25 = 225, less 6.25: 218; d 20: x = 188
        self.assertEqual(self.haggle(True, 100, 80, self.PLAYER, self.MERCHANT, 100, 100), (D.HAGGLE_ACCEPTED, 188.0))
        # selling at 60 what the merchant gives 50 for: d = 100 x 10 / 60 = 16 (whole percent), x = -64 + 50 - 6 = -20
        self.assertEqual(self.haggle(False, 50, 60, self.PLAIN, self.MERCHANT, 50, 1), (D.HAGGLE_REFUSED, -20.0))
        # an offer of nothing for a thing asked at 1: d = 100, x = -400 + 50 + 218 = -132: never
        self.assertEqual(self.haggle(True, 1, 0, self.PLAYER, self.MERCHANT, 100, 1), (D.HAGGLE_REFUSED, -132.0))

    def test_a_worthless_thing(self):
        # getBarterOffer gives 0 for a base of 0; the hold is at least 1: buying it costs 1, selling it gives 0
        self.assertEqual(self.price(0, True, self.PLAIN, self.PLAIN, 50), 1)
        self.assertEqual(self.price(0, False, self.PLAIN, self.PLAIN, 50), 0)
        self.assertEqual(self.price(0, True, self.PLAIN, self.PLAIN, 50, creature=True), 1)


class CreatureSpeakerRows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kinds, cls.topics = creature_dialogue()
        cls.raw, cls.report = D.build(cls.kinds, cls.topics, DIALS)
        cls.t = D.read(cls.raw)
        cls.voices = G.read(G.build(cls.kinds, cls.topics)[0])
        cls.order = list(cls.voices['npcs'])
        cls.names = [n for n, _ in cls.t['topics']]

    def answers(self, ident, name):
        return named_answers(self.t, self.order.index(ident), self.names.index(name))

    def test_rows_in_the_voice_tables_order(self):
        creatures = ['ash_ghoul', 'ghost', 'lich', 'mudcrab', 'raven', 'scamp', 'vivec_god']
        self.assertEqual(G.creature_speakers(self.kinds, self.topics), creatures)
        self.assertEqual(len(self.t['rows']), len(NPCS) + len(creatures))
        self.assertEqual(self.report['creature_rows'], len(creatures))
        import hashlib
        self.assertEqual(self.t['order_sha'],
                         hashlib.sha256('\n'.join(self.order).encode('cp1252', 'replace')).digest()[:8])

    def test_a_creature_answers_only_its_own_lines_unfiltered_by_npc_rules(self):
        # no disposition test for a creature (the NPC rule gives the same INFO a Disposition condition)
        self.assertEqual(self.answers('mudcrab', 'Background'), [('Whaddaya think? I am a mudcrab.', None, [], [])])
        as_npc = [(tag, f('ONAM', 'fargoth')[1] if tag == 'ONAM' else d) for tag, d in CREATURE_TOPICS['background'][0]]
        self.assertEqual(D.TopicContext(self.kinds, 'fargoth', G.NO_CELL).compile(as_npc), [('Disposition', '', '3', 30)])
        # the player's faction is tested as for anyone; its own INFO's faction, race and rank filters are not; the
        # answers for anyone ("Welcome, guild member.", "Nothing much.") are never a creature's
        self.assertEqual(self.answers('vivec_god', 'Background'),
                         [('Guild business.', None, [], [(G.OP_PCFACTION, 3, 'mages guild', -1)]),
                          ('I am Vivec.', None, [], [])])
        # the sex is not tested on a creature's greeting
        self.assertEqual(self.answers('vivec_god', 'Greeting 0'), [('Mortal.', None, [], [])])
        self.assertEqual(self.t['rows'][self.order.index('raven')], {})        # voice lines only: no topic

    def test_choice_and_the_creatures_script_local_at_run_time(self):
        # Choice is left for run time in a topic (TopicCreatureContext); the local by its slot in ScampScript
        self.assertEqual(self.answers('scamp', 'Help'),
                         [('Pick one.', None, [], [(G.OP_FUNC, 0, dialogue.FUNCTIONS.index('Choice'), 1)]),
                          ('Greeted twice.', None, [], [(G.OP_LOCAL, 0, 0, 1)])])
        self.assertIs(D.TopicCreatureContext(self.kinds, 'scamp', G.NO_CELL).static('Choice', '', '0', 1),
                      dialogue.RUNTIME)
        self.assertIs(G.CreatureContext(self.kinds, 'scamp', G.NO_CELL).static('Choice', '', '0', 1), False)
        self.assertEqual(D.script_slots(self.kinds, 'scamp'), {'scampgreet': ('s', 0)})

    def test_services_from_the_creature_record(self):
        # a creature merchant's services are its own AIDT's (no class); a creature without services has 0
        services = self.t['services']
        self.assertEqual(services[self.order.index('scamp')], 0x3403)
        self.assertEqual(services[self.order.index('mudcrab')], 0x2003)
        self.assertEqual(services[self.order.index('vivec_god')], 0)
        self.assertEqual(D.services_of(self.kinds, 'mudcrab'), 0x2003)

    def test_npc_rows_unchanged_by_the_creature_rows(self):
        before = D.read(D.build(kinds(), TOPICS, DIALS)[0])
        old = G.plan_npcs(kinds())[0]
        for ident in NPCS:
            b, a = old.index(ident), self.order.index(ident)
            self.assertEqual(sorted(before['rows'][b]), sorted(self.t['rows'][a]), ident)
            for topic in before['rows'][b]:
                with self.subTest(npc=ident, topic=self.names[topic]):
                    self.assertEqual(named_answers(self.t, a, topic), named_answers(before, b, topic))
            self.assertEqual(before['services'][b], self.t['services'][a])

    def test_image_steps_agree_on_the_rows(self):
        # the voice and dialogue image steps from a master with creature records: the same rows (the dialogue step
        # checks its order against the voice table it finds)
        from test_greeting_lut import esm
        k = self.kinds
        records = [('GMST', v) for v in k['GMST'].values()]
        records += [(tag, v) for tag in ('RACE', 'CLAS', 'FACT', 'SCPT') for v in k[tag].values()]
        records += [('NPC_', v) for v in k['NPC_'].values()] + [('CREA', v) for v in k['CREA'].values()]
        raw = esm(records)
        for topic, infos in self.topics.items():
            name = DIALS.get(topic, (topic, 0))
            raw += esm([('DIAL', [('NAME', name[0]), ('DATA', bytes([name[1]]))])] + [('INFO', i) for i in infos])
        from unittest import mock
        # this master has no sound records and the dialogue fixture's NPCs no voiced line: written reasons for them
        silent = {i: 'a fixture character without sounds' for i in list(k['CREA']) + list(k['NPC_'])}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(G.SILENT_BY_DESIGN, silent):
            data = Path(tmp) / 'Data Files'
            data.mkdir()
            (data / 'Morrowind.esm').write_bytes(raw)
            voice = G.image_step(data, Path(tmp) / 'id1', Path(tmp) / 'out')
            report = D.image_step(data, Path(tmp) / 'id1', Path(tmp) / 'out')
            rows = list(G.read((Path(tmp) / 'id1' / G.NAME).read_bytes())['npcs'])
        self.assertEqual((voice['creature_rows'], report['creature_rows']), (7, 7))
        self.assertEqual(rows, self.order)


class ImageStep(unittest.TestCase):
    def test_image_step_writes_the_table_beside_the_voice_table(self):
        from test_greeting_lut import esm
        k = kinds()
        records = [('GMST', v) for v in k['GMST'].values()]
        records += [(tag, v) for tag in ('RACE', 'CLAS', 'FACT') for v in k[tag].values()]
        records += [('NPC_', v) for v in NPCS.values()]
        raw = esm(records)
        for topic, infos in TOPICS.items():
            name = DIALS.get(topic, (topic, 0))
            raw += esm([('DIAL', [('NAME', name[0]), ('DATA', bytes([name[1]]))])] + [('INFO', i) for i in infos])
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'Data Files'
            data.mkdir()
            (data / 'Morrowind.esm').write_bytes(raw)
            G.image_step(data, Path(tmp) / 'id1', Path(tmp) / 'out')
            report = D.image_step(data, Path(tmp) / 'id1', Path(tmp) / 'out')
            table = D.read((Path(tmp) / 'id1' / D.NAME).read_bytes())
            self.assertTrue((Path(tmp) / 'out' / 'dialogue-table.json').is_file())
            # the NPC rows are the voice table's: checked by the step against id1/npc-voices.lut
            voices = list(G.read((Path(tmp) / 'id1' / G.NAME).read_bytes())['npcs'])
            self.assertEqual(len(table['rows']), len(voices))
            # a voice table of other NPCs is refused
            (Path(tmp) / 'id1' / G.NAME).write_bytes(G.build(dict(k, NPC_={'fargoth': NPCS['fargoth']}),
                                                             TOPICS)[0])
            with self.assertRaises(ValueError):
                D.image_step(data, Path(tmp) / 'id1', None)
        self.assertEqual(report['npcs'], len(NPCS))
        self.assertFalse(report['reused'])
        self.assertIn(D.INFO_REFUSAL, [n.casefold() for n, _ in table['topics']])

    def test_wired_into_the_image(self):
        self.assertIn('dialogue_lut', (ROOT / 'tools/build_aga.py').read_text(encoding='utf-8'))

    def test_contract_matches_the_engine_header(self):
        header = (ROOT / 'engine/aga/src/aw_dial.h').read_text(encoding='utf-8')
        for define, value in (('VERSION', D.VERSION), ('HEADER', D.HEADER),
                              ('TOPIC_ROW', struct.calcsize(D.TOPIC_ROW)), ('ENTRY_ROW', struct.calcsize(D.ENTRY_ROW)),
                              ('LIST_ROW', struct.calcsize(D.LIST_ROW)), ('QUEST_ROW', struct.calcsize(D.QUEST_ROW)),
                              ('JOURNAL_ROW', struct.calcsize(D.JOURNAL_ROW)), ('ENTRY_LAST', D.ENTRY_LAST),
                              ('ENTRY_ACTOR', D.ENTRY_ACTOR), ('KIND_TOPIC', D.KIND_TOPIC), ('KIND_PERSUASION', D.KIND_PERSUASION),
                              ('KIND_GREETING', D.KIND_GREETING),
                              ('BUFFER', D.BUFFER_BUDGET)):
            self.assertRegex(header, r'#define AW_DIAL_%s %d\b' % (define, value))
        self.assertEqual(struct.calcsize(D.HEADER_FORMAT) + 4, D.HEADER)
        import re
        block = re.search(r'enum \{(AW_DIAL_SET_[^}]*)\}', header).group(1)
        names = [n for n in re.findall(r'AW_DIAL_SET_(\w+)', block)]
        self.assertEqual(len(names), len(D.SETTINGS))
        self.assertIn('AW_DIAL_SETTINGS}', block.replace(' ', '').replace('\n', '') + '}')
        self.assertRegex(header, r'#define AW_DIAL_FACTION_ID %d\b' % D.FACTION_ID)
        glut = (ROOT / 'engine/aga/src/aw_glut.h').read_text(encoding='utf-8')
        self.assertIn('#define AW_GLUT_FN_CHOICE %d' % dialogue.FUNCTIONS.index('Choice'), glut)
        self.assertIn('aw_dial.c', (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))


@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class NativeDialogue(unittest.TestCase):
    """engine/aga/src/aw_dial.c (+ aw_glut.c's shared evaluator) on the builder's files (tests/aga_dial_test.c): the
    rows, the first match with the refusal rule, the texts, scripts and links against this module's answers."""

    @classmethod
    def setUpClass(cls):
        cls.raw, _ = D.build(kinds(), TOPICS, DIALS)
        cls.voices, _ = G.build(kinds(), TOPICS)
        cls.t = D.read(cls.raw)
        cls.tmp = tempfile.TemporaryDirectory(prefix='amiwind-dial-c-')
        tmp = Path(cls.tmp.name)
        (tmp / D.NAME).write_bytes(cls.raw)
        (tmp / G.NAME).write_bytes(cls.voices)
        src = ROOT / 'engine/aga/src'
        result = subprocess.run(['cc', '-std=gnu89', '-O1', '-Wall', '-Wno-unused', '-fsanitize=undefined,address',
                                 '-fno-sanitize-recover=all', '-DAW_GLUT_HOST_TEST', '-I' + str(src),
                                 str(ROOT / 'tests/aga_dial_test.c'), str(src / 'aw_dial.c'), str(src / 'aw_glut.c'),
                                 '-lm', '-o', str(tmp / 'dial')], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_reader_and_first_match_match_the_tool(self):
        t, lines = self.t, []
        order = list(G.read(self.voices)['npcs'])
        names = [n for n, _ in t['topics']]
        for npc, ident in enumerate(order):
            lines.append('row\t%s\t%d\t%s' % (ident, npc, ','.join(str(x) for x in sorted(t['rows'][npc])) or '-'))
            for topic in range(len(names)):
                for disposition in (0, 30, 60, 100):
                    for choice in (-1, 1, 2):
                        for random in (0, 50, 100):
                            state = {'choice': choice, 'random': random, 'disposition': disposition}
                            got = ref_answer(t, npc, topic, state)
                            text = '-' if got < 0 or t['entries'][got][0] == D.NONE32 else \
                                t['text'](t['entries'][got][0])
                            script = '-' if got < 0 or t['entries'][got][2] == D.NONE32 else \
                                t['script'](t['entries'][got][2]).replace('\n', '|')
                            links, spans = link_fields(t, got)
                            lines.append('answer\t%s\t%d\t%d\t%d\t%d\t%d\t%s\t%s\t%s\t%s' % (
                                ident, topic, disposition, choice, random, got, text, script, links, spans))
                            refusal = ref_refusal(t, npc, topic, state)
                            lines.append('refusal\t%s\t%d\t%d\t%d\t%d\t%d' % (
                                ident, topic, disposition, choice, random, refusal))
                            refusal_differs = refusal != ref_pick(t, npc, topic, state)[0]
                            self.refusal_cases = getattr(self, 'refusal_cases', 0) + refusal_differs
            for disposition in (0, 39, 40, 69, 70, 100):
                lines.append('greet\t%s\t%d\t%d' % (ident, disposition, ref_greeting(
                    t, npc, {'choice': -1, 'random': 50, 'disposition': disposition})))
            for disposition in (0, 50, 100):
                for which, known in (('all', set(range(len(names)))), ('start', set(t['start']))):
                    state = {'choice': -1, 'random': 50, 'disposition': disposition}
                    lines.append('list\t%s\t%d\t%s\t%s' % (ident, disposition, which,
                                                          ','.join(map(str, ref_list(t, npc, known, state))) or '-'))
        # the inverted rule answers differently where an INFO has a disposition test (the fixture's disp= INFOs)
        self.assertGreater(self.refusal_cases, 0)
        # the live state (aw_glut_live: the scripts' journal, locals, dead counts, items, the player's ranks)
        live = {'journal': {'a1_fargoth': 10}, 'local': {1: 1}, 'rank': {'mages guild': 0},
                'item': {'gold_001': 100}, 'dead': {}, 'global': {}}
        lines.append('live')
        for kind in ('journal', 'item', 'rank'):
            for name, value in live[kind].items():
                lines.append('set\t%s\t%s\t%d' % (kind, name, value))
        for slot, value in live['local'].items():
            lines.append('set\tlocal\t%d\t%d' % (slot, value))
        for npc, ident in enumerate(order):
            lines.append('row\t%s\t%d\t%s' % (ident, npc, ','.join(str(x) for x in sorted(t['rows'][npc])) or '-'))
            faction = dialogue.text(NPCS[ident], 'ANAM').casefold() or None
            lines.append('faction\t%s' % (faction or '-'))
            for topic in range(len(names)):
                for disposition in (0, 60):
                    for choice in (-1, 1):
                        state = {'choice': choice, 'random': 50, 'disposition': disposition, 'live': live,
                                 'faction': faction}
                        got = ref_answer(t, npc, topic, state)
                        text = '-' if got < 0 or t['entries'][got][0] == D.NONE32 else t['text'](t['entries'][got][0])
                        script = '-' if got < 0 or t['entries'][got][2] == D.NONE32 else \
                            t['script'](t['entries'][got][2]).replace('\n', '|')
                        links, spans = link_fields(t, got)
                        lines.append('answer\t%s\t%d\t%d\t%d\t50\t%d\t%s\t%s\t%s\t%s' % (
                            ident, topic, disposition, choice, got, text, script, links, spans))
        self.live_answers = sum(1 for line in lines if line.startswith('answer') and 'You found it!' in line)
        self.assertGreater(self.live_answers, 0)                  # the local made an answer reachable
        for base, race, personality, bounty, faction, ranks, diseased, weapon in DISPOSITION_CASES:
            for clamp in (1, 0):
                want = D.derived_disposition(t, base, race, personality, bounty, faction, ranks, diseased, weapon,
                                             clamp=bool(clamp))
                lines.append('disp\t%d\t%d\t%d\t%d\t%s\t%s\t%d\t%d\t%d\t%d' % (
                    base, race, personality, bounty, faction or '-',
                    ','.join('%s:%d:%d' % (k, r, e) for k, (r, e) in sorted(ranks.items())) or '-', diseased,
                    weapon, clamp, want))
        # a script's ModFactionReaction (mages guild toward itself +5) and SetFactionReaction (mages guild toward
        # fighters guild = 4): the disposition reads the changed reactions; then the game's own again
        mages, fighters = t['factions'].index('mages guild'), t['factions'].index('fighters guild')
        react = {(a, b): r for a, b, r in t['reactions']}
        react[(mages, mages)] = react.get((mages, mages), 0) + 5
        react[(mages, fighters)] = 4
        changed = dict(t, reactions=[(a, b, r) for (a, b), r in react.items()])
        lines.append('reactmod\tMages Guild\tmages guild\t5\t0')
        lines.append('reactmod\tmages guild\tFighters Guild\t4\t1')
        for base, race, personality, bounty, faction, ranks, diseased, weapon in DISPOSITION_CASES:
            want = D.derived_disposition(changed, base, race, personality, bounty, faction, ranks, diseased, weapon,
                                         clamp=False)
            lines.append('disp\t%d\t%d\t%d\t%d\t%s\t%s\t%d\t%d\t0\t%d' % (
                base, race, personality, bounty, faction or '-',
                ','.join('%s:%d:%d' % (k, r, e) for k, (r, e) in sorted(ranks.items())) or '-', diseased,
                weapon, want))
        lines.append('reactreset')
        # the journal's topic pages: an answer once, ClearInfoActor takes the speaker's last, a save, the bound
        lines.append('heard\t1 1 1 1 1 5:1:Fargoth 9:1:Hrisskar 7:2:Fargoth full 2 12000 first 1')
        # JOURNAL-TOPIC-PAGES-VALUES-AT-READ-67: an entry with a define keeps its text as said (OpenMW journalentry.cpp
        # Entry), so a name changed since still reads as it was on its page and an entry without a copy reads the new
        # one; the copies through a save, a save without them (the values of now), a newer part skipped whole, a cut part
        # refused, a copy gone with its entry (ClearInfoActor), and the 64 KB bound where the oldest gives way
        lines.append('said\tkeep 1 0 -1 read 1:Hors, a word. 0:Other, again. save 1 Hors, a word. older 1 Other, a word. '
                     'newer 1 0 cut -1 gone 0 0 bound 1 at 65 last 2 oldest 0 newest 1 within 1')
        for faction, names in zip(t['factions'], t['rank_names']):
            for rank, name in enumerate(names):
                lines.append('rank\t%s\t%d\t%s' % (faction.upper() if rank == 1 else faction, rank, name or '-'))
        lines.append('rank\tno such faction\t0\t-')
        # RankRequirement (FACTION-RANK-58): the engine against the reference over ranks, stats and reputations
        for faction in ('Mages Guild', 'fighters guild', 'no such faction'):
            for rank in (-1, 0, 3, 8, 9):
                for level in (0, 34, 45, 90):
                    attributes = [level] * 8
                    skills = [level] * 27
                    skills[13] = level + 20                          # one favoured skill ahead of the others
                    for rep in (0, 3, 12):
                        want = D.rank_requirement(t, faction, rank, attributes, skills, rep)
                        lines.append('rankreq\t%s\t%d\t%s\t%s\t%d\t%d' % (
                            faction, rank, ','.join(map(str, attributes)), ','.join(map(str, skills)), rep, want))
        for text, pc, nxt, cell, want in (
                ('You are %PCRank; next %NextPCRank. In %Cell, %PCName.', 'Associate', 'Apprentice', 'Seyda Neen',
                 'You are Associate; next Apprentice. In Seyda Neen, %PCName.'),
                ('%pcrank %NEXTPCRANK %cell %PCRace %Name', '%', '%', 'Balmora', '% % Balmora %PCRace %Name'),
                ('100% sure', 'x', 'y', 'z', '100% sure')):
            lines.append('defines\t%s\t%s\t%s\t%s\t%s' % (text, pc, nxt, cell, want))
        # persuasion: every kind over people, dispositions and rolls, the engine against the reference
        keys = ('personality', 'luck', 'reputation', 'speechcraft', 'mercantile', 'level', 'fatigue')
        for kind in range(6):
            for a in PEOPLE:
                for b in PEOPLE:
                    for disposition in (0, 30, 50, 77, 100):
                        for roll in range(0, 100, 7):
                            r = D.persuade(t, kind, dict(zip(keys, a)), dict(zip(keys, b)), disposition, roll, 40, 60)
                            lines.append('persuade\t%d\t%s\t%s\t%d\t%d\t40\t60\t%d %d %d %d %d' % (
                                kind, ','.join(map(str, a)), ','.join(map(str, b)), disposition, roll,
                                r['success'], r['temp'], r['perm'], r['fight'], r['flee']))
        # barter offers and training (OpenMW getBarterOffer, TrainingWindow): the engine against the reference
        for a in PEOPLE:
            for b in PEOPLE:
                for disposition in (0, 30, 50, 77, 100):
                    for base in (0, 1, 7, 100, 2500):
                        for buying in (0, 1):
                            got = D.barter_offer(t, base, buying, dict(zip(keys, a)), dict(zip(keys, b)), disposition)
                            lines.append('barter\t%d\t%d\t%s\t%s\t%d\t%d' % (
                                base, buying, ','.join(map(str, a)), ','.join(map(str, b)), disposition, got))
                            # TRANSACTIONS-AS-ORIGINAL-75: the barter pages' price (the 75 % hold of OpenMW's
                            # updateOffer) for an NPC and a creature merchant (getBarterOffer: a creature's is the base)
                            for creature in (0, 1):
                                npc = dict(zip(keys, b), creature=creature)
                                lines.append('tradeprice\t%d\t%d\t%s\t%s\t%d\t%d\t%d %d' % (
                                    base, buying, ','.join(map(str, a)), ','.join(map(str, b)), disposition, creature,
                                    D.barter_offer(t, base, buying, dict(zip(keys, a)), npc, disposition),
                                    D.trade_price(t, base, buying, dict(zip(keys, a)), npc, disposition)))
                                # the haggle over that price: offers below, at and above it, rolls low, middle, high
                                asked = D.trade_price(t, base, buying, dict(zip(keys, a)), npc, disposition)
                                for offered in sorted({0, asked // 2, asked * 9 // 10, asked, asked + 1,
                                                       asked * 11 // 10 + 1, asked * 2}):
                                    for roll in (1, 50, 100):
                                        answer, x = D.haggle(t, buying, asked, offered, dict(zip(keys, a)), npc,
                                                             disposition, roll)
                                        lines.append('haggle\t%d\t%d\t%d\t%s\t%s\t%d\t%d\t%d\t%s' % (
                                            buying, asked, offered, ','.join(map(str, a)), ','.join(map(str, b)),
                                            disposition, creature, roll,
                                            '%d none' % answer if x is None else '%d %g' % (answer, x)))
                    for cost in (0, 1, 7, 45):
                        got = D.spell_price(t, cost, dict(zip(keys, a)), dict(zip(keys, b)), disposition)
                        lines.append('spellprice\t%d\t%s\t%s\t%d\t%d' % (
                            cost, ','.join(map(str, a)), ','.join(map(str, b)), disposition, got))
                    for value, maximum, durability in ((0, 100, 0), (5, 300, 299), (120, 1000, 40), (7, 7, 3)):
                        got = D.repair_price(t, value, maximum, durability, dict(zip(keys, a)), dict(zip(keys, b)),
                                             disposition)
                        lines.append('repairprice\t%d\t%d\t%d\t%s\t%s\t%d\t%d' % (
                            value, maximum, durability, ','.join(map(str, a)), ','.join(map(str, b)), disposition, got))
                    for skill in (5, 33, 99):
                        got = D.training_price(t, skill, dict(zip(keys, a)), dict(zip(keys, b)), disposition)
                        lines.append('trainprice\t%d\t%s\t%s\t%d\t%d' % (
                            skill, ','.join(map(str, a)), ','.join(map(str, b)), disposition, got))
        # spellmaking (OpenMW SpellCreationDialog): magicka cost and price of effect lists
        made = ([], [dict(base_cost=5.0, flags=0, min=10, max=20, duration=5, area=0, range=2)],
                [dict(base_cost=1.0, flags=MGEF_FLAGS, min=0, max=0, duration=0, area=3, range=0),
                 dict(base_cost=12.5, flags=0, min=1, max=100, duration=30, area=10, range=2),
                 dict(base_cost=0.6, flags=0x1000, min=5, max=5, duration=0, area=0, range=1)])
        for effects in made:
            field = ';'.join('%r,%d,%d,%d,%d,%d,%d' % (e['base_cost'], e['flags'], e['min'], e['max'], e['duration'],
                                                       e['area'], e['range']) for e in effects) or '-'
            for a in PEOPLE[:2]:
                for disposition in (0, 50, 100):
                    lines.append('spellmaking\t%s\t%s\t%s\t%d\t%d %d' % (
                        field, ','.join(map(str, a)), ','.join(map(str, PEOPLE[2])), disposition,
                        D.spellmaking_cost(t, effects),
                        D.spellmaking_price(t, effects, dict(zip(keys, a)), dict(zip(keys, PEOPLE[2])), disposition)))
        for effects in made:
            field = ';'.join('%r,%d,%d,%d,%d,%d,%d' % (e['base_cost'], e['flags'], e['min'], e['max'], e['duration'],
                                                       e['area'], e['range']) for e in effects) or '-'
            for constant in (0, 1):
                for disposition in (0, 50, 100):
                    lines.append('enchant\t%s\t%d\t%s\t%s\t%d\t%d %d %d %d' % (
                        field, constant, ','.join(map(str, PEOPLE[1])), ','.join(map(str, PEOPLE[3])), disposition,
                        D.enchant_cast_cost(t, effects, constant, 45),
                        D.enchant_price(t, effects, constant, dict(zip(keys, PEOPLE[1])), dict(zip(keys, PEOPLE[3])),
                                        disposition),
                        D.enchant_chance(t, effects, constant, 80, 60, 50, 0.8),
                        int(D.enchant_points(t, effects, constant) * 100)))
        for item in (0, 1, 2, 3, 4):     # worn, melee, book, ranged, thrown and ammunition (ENCHANTING-61)
            for style in (0, 1, 2, 3):
                for soul in (0, 399, 400, 1000):
                    lines.append('caststyle\t%d\t%d\t%d\t%d' % (item, style, soul, D.next_cast_style(t, item, style, soul)))
        for skills in ([5] * 27, list(range(27)), [10, 50, 50, 20, 50, 70] + [0] * 21, [90, 90] + [5] * 25):
            lines.append('trainpicks\t%s\t%s' % (','.join(map(str, skills)),
                                                 ','.join(map(str, D.training_picks(skills)))))
        for skill, attribute in enumerate(t['skill_attributes']):
            lines.append('skillattr\t%d\t%d' % (skill, attribute if attribute < 8 else -1))
        # link spans through the define filling: a define before a link moves it, inside it lengthens it
        for text, spans, want_text, want_spans in (
                ('As a %PCRank you know my ring.', '22:7:5', 'As a Associate you know my ring.', '24:7:5'),
                ('%Cell and the ring of %Cell.', '14:4:3', 'Balmora and the ring of Balmora.', '16:4:3'),
                ('Nothing linked.', '-', 'Nothing linked.', '-'),
                ('Ask about %NextPCRank now', '10:11:1', 'Ask about Apprentice now', '10:10:1')):
            lines.append('spanfill\t%s\t%s\tAssociate\tApprentice\tBalmora\t%s\t%s' % (text, spans, want_text, want_spans))
        lines.append('start\t%s' % (','.join(map(str, t['start'])) or '-'))
        # the known topics by the scripts' topic rows (AddTopic, saved as AWKT): rows sorted by folded name with a
        # topic this table lacks; a known row marks its topic, an unknown row clears a mapped topic, a topic with no
        # row (Persuasion) keeps its bit, the start topics stay
        names = [n for n, _ in t['topics']]
        rows = sorted([n.casefold() for n, k in t['topics'] if k == D.KIND_TOPIC] + ['zz not here'])
        rows[rows.index('my ring')] = 'My Ring'                     # the name's case does not matter
        help_row = rows.index('help')
        preset = [names.index('Admire Success'), names.index('latest rumors')]
        want = sorted(set(t['start']) | {names.index('Help'), names.index('Admire Success')})
        lines.append('topicmap\t%s\t%d,%d\t%s\t%s' % ('|'.join(rows), help_row, rows.index('zz not here'),
                                                     ','.join(map(str, preset)), ','.join(map(str, want))))
        for cols, text, want in ((10, 'Hello there outlander', 'Hello|there|outlander'),
                                 (5, 'abcdefgh ij', 'abcde|fgh|ij'), (11, 'one two\nthree', 'one two|three'),
                                 (8, 'a\n\nb', 'a|~|b'), (24, 'short', 'short')):
            lines.append('wrap\t%d\t%s\t%s' % (cols, text.replace('\n', '\\n'), want))
        path = Path(self.tmp.name) / 'expect.txt'
        path.write_text('\n'.join(lines) + '\n', encoding='cp1252')
        result = subprocess.run([str(Path(self.tmp.name) / 'dial'), str(Path(self.tmp.name) / D.NAME),
                                 str(Path(self.tmp.name) / G.NAME), str(path)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('%d checks' % len(lines), result.stdout)
        # BARTER-UI-ICONS-62: every haggle line above was also asked of the Barter window's haggle over a whole offer
        # (aw_dial.c AW_DialHaggleBalance, the trade window's signed numbers): a one-thing offer gives the same verdict
        self.assertIn('%d haggles also over the whole offer' % sum(l.startswith('haggle\t') for l in lines),
                      result.stdout)

    def test_choice_branches_follow_every_filter(self):
        # DIALOGUE-CHOICES-62: a roadside robber's demand in the original's shape (Choice "pay" 1 "refuse" 2; the pay
        # answer needs the gold, a second pay answer says the player has not got it, the refusal starts the fight).
        # After a pick the same topic is searched again from its first answer with the Choice value and every other
        # filter (OpenMW DialogueManager::questionAnswered): by number, the engine's reader and first match (aw_dial.c
        # AW_DialAnswer with aw_glut.c's evaluator and the live item count) against the reference, with and without
        # the gold, for each row and with no choice open.
        gold_at_least, gold_under = ('05IX3gold_001', 50), ('05IX4gold_001', 50)
        topics = dict(TOPICS, proposition=[
            result(info('rb1', 'Then we settle it with steel.', kind=0, ONAM='fargoth', scvr=[CHOICE2]),
                   'SetFight 100\nStartCombat Player\nGoodbye'),
            result(info('rb2', 'A wise choice, friend.', kind=0, ONAM='fargoth', scvr=[CHOICE, gold_at_least]),
                   'Player->RemoveItem "Gold_001" 50\nGoodbye'),
            result(info('rb3', 'You have not got the gold. A pity.', kind=0, ONAM='fargoth', scvr=[CHOICE, gold_under]),
                   'SetFight 100\nGoodbye'),
            result(info('rb4', 'Fifty pieces of gold, and you walk on.', kind=0, ONAM='fargoth'),
                   'Choice "Fine. Take my money." 1 "Never!" 2')])
        raw, _ = D.build(kinds(), topics, dict(DIALS, proposition=('proposition', 0)))
        t = D.read(raw)
        order = list(G.read(self.voices)['npcs'])
        npc, topic = order.index('fargoth'), [n for n, _ in t['topics']].index('proposition')
        want = {(-1, 0): 'Fifty pieces of gold, and you walk on.', (-1, 100): 'Fifty pieces of gold, and you walk on.',
                (1, 0): 'You have not got the gold. A pity.', (1, 100): 'A wise choice, friend.',
                (2, 0): 'Then we settle it with steel.', (2, 100): 'Then we settle it with steel.'}
        lines = []
        for gold in (0, 49, 50, 100):
            live = {'item': {'gold_001': gold}}
            lines += ['live', 'set\titem\tgold_001\t%d' % gold,
                      'row\tfargoth\t%d\t%s' % (npc, ','.join(str(x) for x in sorted(t['rows'][npc])))]
            for choice in (-1, 1, 2):
                state = {'choice': choice, 'random': 50, 'disposition': 50, 'live': live}
                got = ref_answer(t, npc, topic, state)
                text = t['text'](t['entries'][got][0])
                self.assertEqual(text, want[(choice, 100 if gold >= 50 else 0)], (choice, gold))
                script = t['script'](t['entries'][got][2]).replace('\n', '|')
                links, spans = link_fields(t, got)
                lines.append('answer\tfargoth\t%d\t50\t%d\t50\t%d\t%s\t%s\t%s\t%s' % (
                    topic, choice, got, text, script, links, spans))
        tmp = Path(self.tmp.name)
        (tmp / 'choices.lut').write_bytes(raw)
        path = tmp / 'choices.txt'
        path.write_text('\n'.join(lines) + '\n', encoding='cp1252')
        result_ = subprocess.run([str(tmp / 'dial'), str(tmp / 'choices.lut'), str(tmp / G.NAME), str(path)],
                                 capture_output=True, text=True)
        self.assertEqual(result_.returncode, 0, result_.stdout + result_.stderr)
        self.assertIn('%d checks' % len(lines), result_.stdout)

    def test_services_from_the_npc_or_its_class(self):
        # OpenMW MWClass::Npc::getServices: an autocalculated NPC (FLAG 0x10) offers its class's services (CLDT
        # 56..59), any other its own (AIDT 8..11); the engine reads the row's word (aw_dial.c AW_DialServices)
        k = kinds()
        k['NPC_']['fargoth'] = [(t, struct.pack('<HBBB3xI', 30, 10, 20, 0, D.SERVICE_TRAINING | 0x1) if t == 'AIDT'
                                 else v) for t, v in k['NPC_']['fargoth']]
        k['NPC_']['mage'] = [(t, struct.pack('<I', D.NPC_AUTOCALC) if t == 'FLAG' else v) for t, v in k['NPC_']['mage']]
        k.setdefault('CLAS', {})['mage'] = [('NAME', b'Mage\0'), ('CLDT', bytes(56) + struct.pack(
            '<I', D.SERVICE_SPELLS | D.SERVICE_SPELLMAKING))]
        self.assertEqual(D.services_of(k, 'fargoth'), D.SERVICE_TRAINING | 0x1)
        self.assertEqual(D.services_of(k, 'mage'), D.SERVICE_SPELLS | D.SERVICE_SPELLMAKING)
        self.assertEqual(D.services_of(k, 'dunmer_m'), 0)
        # a skill's governing attribute (SKIL SKDT), 255 for a skill the master lacks
        k['SKIL'] = {10: [('INDX', struct.pack('<i', 10)), ('SKDT', struct.pack('<ii4f', 2, 1, 1, 1, 1, 1))]}
        self.assertEqual(D.skill_attributes(k)[10], 2)
        self.assertEqual(D.skill_attributes(k)[0], 255)
        # the window's words: the master's GMST when it has one, else the fallback
        k['GMST'] = dict(k.get('GMST', {}))
        k['GMST']['sservicetrainingwords'] = [('NAME', b'sServiceTrainingWords\0'), ('STRV', b'Thou knowest it all.')]
        raw, report = D.build(k, TOPICS, DIALS)
        texts = D.read(raw)['ui_texts']
        words = [n for n, _ in D.UI_TEXTS].index('sServiceTrainingWords')
        self.assertEqual(texts[words], 'Thou knowest it all.')
        self.assertEqual(texts[0], 'Persuasion')
        self.assertNotIn('sServiceTrainingWords', report['ui_texts_missing'])
        self.assertIn('sPersuasion', report['ui_texts_missing'])
        services = D.read(raw)['services']
        self.assertIn(D.SERVICE_TRAINING | 0x1, services)
        self.assertIn(D.SERVICE_SPELLS | D.SERVICE_SPELLMAKING, services)
        tmp = Path(self.tmp.name)
        (tmp / 'services.lut').write_bytes(raw)
        path = tmp / 'services.txt'
        path.write_text(''.join('services\t%d\t%d\n' % (row, s) for row, s in enumerate(services)) +
                        'services\t%d\t0\n' % len(services) +
                        ''.join('uitext\t%d\t%s\n' % (i, s) for i, s in enumerate(texts)), encoding='cp1252')
        result = subprocess.run([str(tmp / 'dial'), str(tmp / 'services.lut'), str(tmp / G.NAME), str(path)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_pre_change_table_is_refused_loudly(self):
        # a version 1 table (before the service words) in this engine: refused with its version, nothing opened; and
        # this module refuses it too (it never writes a table its own reader rejects: build() reads its output back)
        raw = bytearray(self.raw)
        npcs = len(D.read(bytes(raw))['services'])
        old = raw[:len(raw) - 4 * npcs]
        struct.pack_into('>H', old, 4, 1)
        tmp = Path(self.tmp.name)
        cases = (('v1.lut', bytes(old), 'version 1 wanted %d: another format version' % D.VERSION),
                 ('v2-short.lut', bytes(raw[:-4 * npcs]), 'none'),          # the sections do not add up: AW_DialOpen
                 ('cut.lut', bytes(raw[:D.HEADER - 1]), 'not a dialogue table'))
        for name, data, want in cases:
            (tmp / name).write_bytes(data)
            result = subprocess.run([str(tmp / 'dial'), '--refusal', str(tmp / name)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, name + result.stdout + result.stderr)
            self.assertIn(want, result.stdout, name)
            self.assertIn('refused', result.stdout, name)
        with self.assertRaises(ValueError):
            D.read(bytes(old))
        engine = (ROOT / 'engine/aga/src/aw_dial.h').read_text(encoding='utf-8')
        self.assertIn('#define AW_DIAL_VERSION %d ' % D.VERSION, engine)

    def test_world_aggro_disposition_is_cheap(self):
        # DIALOGUE-FIGHT-DISPOSITION-57: the world's aggro takes an NPC's derived disposition on every engage tick
        # (about 1 s per actor) from facts cached once (aw_dialwin.c AW_DialNpcDisposition), never its conversation.
        # The rule alone, natively and with the sanitizers on; the Pi measurement comes with an image.
        path = Path(self.tmp.name) / 'bench.txt'
        path.write_text('dispbench\t200000\tmages guild\tmages guild=2\n', encoding='cp1252')
        result = subprocess.run([str(Path(self.tmp.name) / 'dial'), str(Path(self.tmp.name) / D.NAME),
                                 str(Path(self.tmp.name) / G.NAME), str(path)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        ns = float(re.search(r'dispbench \d+ calls ([\d.]+) ns', result.stdout).group(1))
        print('\n' + result.stdout.strip().splitlines()[0])
        self.assertLess(ns, 20000.0)     # 20 us: far above what is measured; catches a rule that starts reading files


if __name__ == '__main__':
    unittest.main()
