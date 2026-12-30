# SPDX-License-Identifier: GPL-3.0-only
"""The NPC voice and greeting table (tools/greeting_lut.py, AWGL2; NPC-GREETINGS-LIBRARY-MUTE-48).

Synthetic records only (no game data): Voice topics by race and sex, an id-specific line, a faction-filtered one, a
disposition condition and a Random100 one left for run time, conversation greetings gated by a journal entry and by
TalkedToPc, a speaker define kept for the engine. Checked: the lines each NPC's merged lists give equal the INFOs
the shared filter (mwad.dialogue.Context.compile) lets that NPC say, in the original's order, up to the first one
without a run-time condition; the condition records' opcodes; the build-time evaluation of the town residents'
greeting is unchanged by the compile step; library NPCs (tools/npc_library.py entity texts) find their record; the
image step writes id1/npc-voices.lut from a Data Files folder. Creature speakers (DIALOGUE-CREATURE-SPEAKERS-66): one
fixture creature per record type and per kind whose rule differs from an NPC's, their rows sorted with the NPCs' and
found by the engine's search, the NPC rows unchanged by them.
"""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'src', ROOT / 'tools'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import greeting_lut as G  # noqa: E402
import text_defines  # noqa: E402
import mwad.dialogue as dialogue  # noqa: E402
from npc_anim import voice_pool_name  # noqa: E402


def f(tag, value):
    return (tag, value.encode('cp1252') + b'\0' if isinstance(value, str) else value)


def info(identifier, line, kind=1, disp=0, rank=-1, gender=-1, sound='', scvr=(), **filters):
    fields = [f('INAM', identifier), ('DATA', struct.pack('<iibbbb', kind, disp, rank, gender, -1, 0))]
    for tag in ('ONAM', 'RNAM', 'CNAM', 'FNAM', 'ANAM', 'DNAM'):
        if tag in filters:
            fields.append(f(tag, filters[tag]))
    for rule, value in scvr:
        fields += [('SCVR', rule.encode('cp1252')), ('INTV', struct.pack('<i', value))]
    fields.append(f('NAME', line))
    if sound:
        fields.append(f('SNAM', sound))
    return fields


def npc(identifier, name, race, cls='Commoner', faction='', female=False, rank=0, disposition=50, hello=30):
    return [f('NAME', identifier), f('FNAM', name), f('RNAM', race), f('CNAM', cls), f('ANAM', faction),
            ('FLAG', struct.pack('<I', 1 if female else 0)),
            ('NPDT', struct.pack('<hBBBBBBi', 5, disposition, 3, rank, 0, 0, 0, 0)),
            ('AIDT', struct.pack('<HBBB3xI', hello, 10, 20, 0, 0))]


NPCS = {'dunmer_m': npc('dunmer_m', 'Dral', 'Dark Elf'),
        'dunmer_f': npc('dunmer_f', 'Dralasa', 'Dark Elf', female=True),
        'breton_m': npc('breton_m', 'Jean', 'Breton'),
        'imperial_m': npc('imperial_m', 'Marcus', 'Imperial', hello=0),
        'fargoth': npc('fargoth', 'Fargoth', 'Wood Elf'),
        'mage': npc('mage', 'Edwinna', 'Breton', cls='Mage', faction='Mages Guild', female=True, rank=2,
                    disposition=70)}
ACCENTED = ('atúlg gro-largúm', 'yatúr gro-shak')    # the two Orcs of NPC-VOICE-NONASCII-IDS-48
NPCS.update({ident: npc(ident, ident.title(), 'Orc') for ident in ACCENTED})
RANDOM = ('02fX3Random100', 50)               # global Random100 >= 50
JOURNAL = ('04JX3A1_Fargoth', 10)             # journal A1_Fargoth >= 10
TALKED = ('01630', 0)                         # TalkedToPc == 0
HURT = ('01044', 50)                          # Health_Percent < 50

TOPICS = {
    'hello': [info('h1', "Fargoth's hello", ONAM='fargoth', sound='vo\\w\\m\\hlo_fargoth.mp3'),
              info('h2', 'Guild hello', FNAM='Mages Guild', sound='vo\\b\\f\\hlo_mg.mp3'),
              info('h3', 'Friendly sera', RNAM='Dark Elf', gender=1, disp=60, sound='vo\\d\\f\\hlo_df_60.mp3'),
              info('h4', 'Hmph.', RNAM='Dark Elf', gender=1, sound='vo\\d\\f\\hlo_df.mp3'),
              info('h5', 'Outlander.', RNAM='Dark Elf', gender=0, sound='vo\\d\\m\\hlo_dm.mp3'),
              info('h6', 'Hello.', RNAM='Breton', sound='vo\\b\\m\\hlo_bm.mp3'),
              info('h7', 'Hm?', scvr=[RANDOM], sound='vo\\i\\m\\hlo_im.mp3')],
    'idle': [info('i1', 'What a day.', RNAM='Dark Elf', scvr=[RANDOM], sound='vo\\d\\m\\idl_dm.mp3'),
             info('i2', '', sound='vo\\misc\\hum.mp3')],
    'hit': [info('t1', 'Ow!', scvr=[HURT], sound='vo\\d\\m\\hit_dm1.mp3'),
            info('t2', 'Ugh.', sound='vo\\d\\m\\hit_dm2.mp3')],
    'attack': [info('a1', 'Die!', sound='vo\\d\\m\\atk_dm.mp3')],
    'flee': [info('f1', 'Mercy!', sound='vo\\d\\m\\fle_dm.mp3')],
    'intruder': [info('n1', 'Get out!', sound='vo\\d\\m\\int_dm.mp3')],
    'thief': [info('s1', 'Thief!', sound='vo\\d\\m\\thf_dm.mp3')],
    'greeting 0': [info('g1', 'About that ring...', kind=2, scvr=[JOURNAL])],
    'greeting 1': [info('g2', 'Hello, %PCName. I am Fargoth.', kind=2, ONAM='fargoth', scvr=[TALKED]),
                   info('g3', 'I am %Name, a %Class of the %Faction.', kind=2, CNAM='Mage',
                        sound='vo\\b\\f\\grt_mage.mp3')],     # a voiced greeting (VOICE-COVERAGE-58)
    'greeting 9': [info('g4', 'What do you want, %PCRace?', kind=2)],
}


def kinds():
    out = {'NPC_': dict(NPCS), 'CLOT': {}, 'ARMO': {}, 'REGN': {}, 'GLOB': {}, 'SCPT': {},
           'RACE': {r.casefold(): [f('NAME', r), f('FNAM', r)] for r in ('Dark Elf', 'Breton', 'Imperial', 'Wood Elf', 'Orc')},
           'CLAS': {'mage': [f('NAME', 'Mage'), f('FNAM', 'Mage')], 'commoner': [f('NAME', 'Commoner'),
                                                                                 f('FNAM', 'Commoner')]},
           'FACT': {'mages guild': [f('NAME', 'Mages Guild'), f('FNAM', 'Mages Guild'), f('RNAM', 'Associate'),
                                    f('RNAM', 'Apprentice'), f('RNAM', 'Journeyman')]},
           'GMST': {'igreetdistancemultiplier': [f('NAME', 'iGreetDistanceMultiplier'), ('INTV', struct.pack('<i', 6))],
                    'fgreetdistancereset': [f('NAME', 'fGreetDistanceReset'), ('FLTV', struct.pack('<f', 512.))],
                    'igreetduration': [f('NAME', 'iGreetDuration'), ('INTV', struct.pack('<i', 4))]},
           'DIAL': {t: (2 if t.startswith('greeting') else 1) for t in TOPICS}}
    return out


def brute_force(k, ident, topic, home=None):
    """What the NPC's topic should walk: every INFO the shared filter lets it say, in order, up to the first
    without a run-time condition."""
    context = dialogue.Context(k, ident, cell=home or G.NO_CELL)
    out = []
    for fields in G.topic_infos(k, TOPICS, topic):
        runtime = context.compile(fields)
        if runtime is None:
            continue
        out.append((dialogue.text(fields, 'NAME'), dialogue.text(fields, 'SNAM'), len(runtime)))
        if not runtime:
            break
    return out


class VoiceTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw, cls.report = G.build(kinds(), TOPICS)
        cls.t = G.read(cls.raw)

    def hellos(self, ident):
        return [line for line, _, _ in G.lines(self.t, ident, 'hello')]

    def test_topics_and_rows(self):
        self.assertEqual(self.t['topics'], ['hello', 'idle', 'intruder', 'thief', 'hit', 'attack', 'flee', 'greeting'])
        self.assertEqual(sorted(self.t['npcs']), sorted(NPCS))
        self.assertEqual(self.t['npcs']['dunmer_m']['hello'], 45)      # Hello 30 x 6 x 0.25
        self.assertEqual(self.t['npcs']['imperial_m']['hello'], 0)
        self.assertEqual((self.t['reset'], self.t['duration']), (128, 4))
        self.assertEqual(self.t['npcs']['mage']['rank'], 2)
        self.assertEqual(self.t['npcs']['dunmer_m']['rank'], -1)
        self.assertEqual(self.t['npcs']['mage']['defines'],
                         {'class': 'Mage', 'race': 'Breton', 'faction': 'Mages Guild', 'rank': 'Journeyman',
                          'cell': None})
        self.assertEqual(self.report['bytes'], len(self.raw))

    def test_race_sex_id_and_faction_voices(self):
        self.assertEqual(self.hellos('fargoth'), ["Fargoth's hello"])
        self.assertEqual(self.hellos('mage'), ['Guild hello'])
        self.assertEqual(self.hellos('dunmer_f'), ['Friendly sera', 'Hmph.'])
        self.assertEqual(self.hellos('dunmer_m'), ['Outlander.'])
        self.assertEqual(self.hellos('breton_m'), ['Hello.'])
        self.assertEqual(self.hellos('imperial_m'), ['Hm?'])          # only a run-time line: it may stay silent
        _, sound, conds = G.lines(self.t, 'dunmer_m', 'hello')[0]
        self.assertEqual(sound, voice_pool_name('vo\\d\\m\\hlo_dm.mp3')[6:22])
        self.assertEqual(conds, [])

    def test_runtime_conditions_are_condition_records(self):
        _, _, conds = G.lines(self.t, 'dunmer_f', 'hello')[0]
        self.assertEqual(conds, [(G.OP_DISP, 3, 0, 60)])               # disposition >= 60, at greet time
        _, _, conds = G.lines(self.t, 'imperial_m', 'hello')[0]
        self.assertEqual(conds, [(G.OP_RANDOM100, 3, 0, 50)])
        _, _, conds = G.lines(self.t, 'dunmer_m', 'hit')[0]
        self.assertEqual(conds, [(G.OP_FUNC, 4, dialogue.FUNCTIONS.index('Health_Percent'), 50)])
        journal = G.lines(self.t, 'dunmer_m', 'greeting')[0]
        self.assertEqual(journal[0], 'About that ring...')
        self.assertEqual(journal[2][0][:2], (G.OP_JOURNAL, 3))
        self.assertEqual(self.t['names'][journal[2][0][2]], 'a1_fargoth')

    def test_conversation_greeting_lists(self):
        # the defines are written as the engine's codes (TEXT-MACROS-DIALOGUE-CODES-59, tools/text_defines.py)
        self.assertEqual([x[0] for x in G.lines(self.t, 'fargoth', 'greeting')],
                         ['About that ring...', 'Hello, \x01\x06. I am Fargoth.', 'What do you want, \x01\x07?'])
        talked = G.lines(self.t, 'fargoth', 'greeting')[1][2]
        self.assertEqual(talked, [(G.OP_FUNC, 0, dialogue.FUNCTIONS.index('TalkedToPc'), 0)])
        # the speaker's defines stay in the text (as codes): the engine fills them from the NPC row
        self.assertEqual([x[0] for x in G.lines(self.t, 'mage', 'greeting')],
                         ['About that ring...', 'I am \x01\x0d, a \x01\x09 of the \x01\x04.'])

    def test_lists_match_the_filter_for_every_npc_and_topic(self):
        k = kinds()
        for ident in NPCS:
            for topic in self.t['topics']:
                with self.subTest(npc=ident, topic=topic):
                    got = [(line or '', '' if sound is None else sound, len(conds))
                           for line, sound, conds in G.lines(self.t, ident, topic)]
                    want = [(text_defines.encode(line)[0], voice_pool_name(sound)[6:22] if sound else '', n)
                            for line, sound, n in brute_force(k, ident, topic)]
                    self.assertEqual(got, want)

    def test_shared_storage(self):
        # one entry per INFO as its audience sees it; every sound stored once
        self.assertEqual(len(self.t['sounds']), len(set(self.t['sounds'])))
        self.assertLessEqual(self.report['entries'], sum(len(v) for v in TOPICS.values()))

    def test_build_time_greeting_unchanged_by_the_compile_step(self):
        # the town residents' conversation greeting (TalkGreetings) evaluates the compiled conditions with its fixture
        k = kinds()
        for ident in NPCS:
            context = dialogue.Context(k, ident)
            for fields in G.topic_infos(k, TOPICS, 'greeting') + TOPICS['hello']:
                runtime = context.compile(fields)
                verdict = context.info(fields)
                if runtime is None:
                    self.assertIs(verdict, False)
                elif not runtime:
                    self.assertIs(verdict, True)

    def test_accented_ids_are_in_the_table_as_windows_1252(self):
        # NPC-VOICE-NONASCII-IDS-48: the two Orcs are kept, their ids stored as the game data's own bytes
        for ident in ACCENTED:
            self.assertIn(ident, self.t['npcs'])
            self.assertNotIn(ident, self.report['left_out'])
            self.assertEqual(self.hellos(ident), ['Hm?'])
        self.assertIn('atúlg gro-largúm'.encode('cp1252') + b'\0', self.raw)
        ids = [G.id_bytes(i) for i in self.t['npcs']]
        self.assertEqual(ids, sorted(ids))                             # the order the engine's search needs

    def test_missing_sources_need_a_written_reason(self):
        self.assertEqual(G.unexplained_missing(['vo/d/f/Hit_DF007.mp3', 'vo\\d\\f\\hit_df007.mp3']), [])
        self.assertEqual(G.unexplained_missing(['vo/x/none.mp3']), ['vo/x/none.mp3'])
        self.assertEqual(G.unexplained_missing(None), [])

    def test_coverage_line_names_every_character_without_a_sound(self):
        # VOICE-COVERAGE-58: every NPC of the fixture has a voiced line
        c = self.report['coverage']
        self.assertEqual((c['npcs_voiced'], c['npcs_total'], c['npcs_unmapped']), (len(NPCS), len(NPCS), {}))
        self.assertEqual(G.unexplained(c), [])
        self.assertIn('NPCs %d/%d voiced' % (len(NPCS), len(NPCS)), G.coverage_line(c))
        # a voiceless NPC (only unvoiced lines of its own topics) is named and has no reason: a build stops on it
        k = kinds()
        topics = {t: [i for i in infos if not dict(i).get('SNAM')] for t, infos in TOPICS.items()}
        _, report = G.build(k, topics)
        self.assertEqual(G.unexplained(report['coverage']), sorted(NPCS))
        self.assertIn('NO REASON', G.coverage_line(report['coverage']))
        old = dict(G.SILENT_BY_DESIGN)
        try:
            G.SILENT_BY_DESIGN.update({i: 'silent in the original' for i in NPCS})
            _, report = G.build(k, topics)
            self.assertEqual(G.unexplained(report['coverage']), [])
        finally:
            G.SILENT_BY_DESIGN.clear()
            G.SILENT_BY_DESIGN.update(old)


class LibraryAndImageStep(unittest.TestCase):
    def test_library_npc_finds_its_record(self):
        import npc_library
        raw, _ = G.build(kinds(), TOPICS)
        t = G.read(raw)
        text = npc_library.entity_text('Dunmer_M', {'name': 'Dral', 'dead': False, 'key': 'x'},
                                       {'model': 'progs/n_x.mdl', 'step': 0.1})
        fields = dict(line.split('" "', 1) for line in text.strip('\n').strip('"').split('"\n"'))
        self.assertEqual((fields['aw_voice'], fields['aw_hello_distance']), ('', '0'))
        ident = fields['aw_source_id'].casefold()                      # the engine compares without case
        self.assertIn(ident, t['npcs'])
        self.assertEqual([x[0] for x in G.lines(t, ident, 'hello')], ['Outlander.'])
        self.assertGreater(t['npcs'][ident]['hello'], 0)
        self.assertTrue(G.lines(t, ident, 'greeting'))

    def test_image_step_writes_the_table(self):
        def sub(tag, data):
            data = data.encode('cp1252') + b'\0' if isinstance(data, str) else data
            return tag.encode() + struct.pack('<I', len(data)) + data

        def rec(tag, fields):
            body = b''.join(sub(t, d if isinstance(d, (bytes, str)) else d) for t, d in fields)
            return tag.encode() + struct.pack('<III', len(body), 0, 0) + body
        k = kinds()
        raw = b''.join(rec('GMST', v) for v in k['GMST'].values())
        raw += b''.join(rec(tag, v) for tag in ('RACE', 'CLAS', 'FACT') for v in k[tag].values())
        raw += b''.join(rec('NPC_', v) for v in NPCS.values())
        for topic, infos in TOPICS.items():
            raw += rec('DIAL', [('NAME', topic), ('DATA', bytes([k['DIAL'][topic]]))])
            raw += b''.join(rec('INFO', i) for i in infos)
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'Data Files'
            data.mkdir()
            (data / 'Morrowind.esm').write_bytes(raw)
            # an add-on that sets the greeting multiplier: the header takes its value, the last master's
            # (MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68)
            (data / 'Tribunal.esm').write_bytes(esm([greet_gmst(5)]))
            report = G.image_step(data, Path(tmp) / 'id1', Path(tmp) / 'out')
            table = G.read((Path(tmp) / 'id1' / G.NAME).read_bytes())
            self.assertTrue((Path(tmp) / 'out' / 'npc-voice-table.json').is_file())
        self.assertEqual(table['multiplier'], 5)
        self.assertEqual(sorted(table['npcs']), sorted(NPCS))
        self.assertEqual(report['npcs'], len(NPCS))
        self.assertFalse(report['reused'])
        # no sound sources in this folder: every named voice is listed as missing (the engine stays quiet)
        self.assertIn('vo/d/m/hlo_dm.mp3', report['missing_sources'])

    # MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68: the engine works out an actor's greeting distance from its Hello as it is now
    # (OpenMW 0.53 mwmechanics/actors.cpp updateGreetingState 527-528: Hello times iGreetDistanceMultiplier), so a
    # SetHello or ModHello reaches it. The header carries the masters' multiplier at the u16 that was 0 (offset 66),
    # read from their GMST records, never typed in the builder.
    def test_the_header_carries_the_masters_greeting_multiplier(self):
        raw, report = G.build(kinds(), TOPICS)
        self.assertEqual(G.read(raw)['multiplier'], 6)
        self.assertEqual(struct.unpack_from('>H', raw, 66)[0], 6)
        self.assertEqual(report['greet_multiplier'], 6)
        k = kinds()
        k['GMST']['igreetdistancemultiplier'] = greet_gmst(9)[1]
        self.assertEqual(G.read(G.build(k, TOPICS)[0])['multiplier'], 9)      # Morrowind.esm's own value

    def test_no_master_sets_it_the_games_default(self):
        # the Construction Set's default (OpenMW apps/opencs/model/world/defaultgmsts.cpp 1929: 6)
        k = kinds()
        del k['GMST']['igreetdistancemultiplier']
        self.assertEqual(G.greet_multiplier(k), 6)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(G.greet_multiplier(k, Path(tmp)), 6)              # a data folder without add-ons
        self.assertEqual(G.read(G.build(k, TOPICS)[0])['multiplier'], 6)

    def test_the_last_master_that_sets_it_wins(self):
        # the masters in the game's load order, Morrowind.esm, Tribunal.esm, Bloodmoon.esm: the last record of the id
        # is the one the game keeps
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            (data / 'Tribunal.esm').write_bytes(esm([greet_gmst(5)]))
            self.assertEqual(G.greet_multiplier(kinds(), data), 5)
            (data / 'Bloodmoon.esm').write_bytes(esm([greet_gmst(7)]))
            self.assertEqual(G.greet_multiplier(kinds(), data), 7)
            # an add-on with other settings only changes nothing
            (data / 'Bloodmoon.esm').write_bytes(esm([('GMST', [('NAME', 'fGreetDistanceReset'),
                                                                ('FLTV', struct.pack('<f', 512.))])]))
            self.assertEqual(G.greet_multiplier(kinds(), data), 5)
            # the value is kept to the header's 16 bits
            (data / 'Bloodmoon.esm').write_bytes(esm([greet_gmst(-1)]))
            with self.assertRaises(ValueError):
                G.greet_multiplier(kinds(), data)


def greet_gmst(value):
    """An iGreetDistanceMultiplier GMST record of VALUE, as esm() takes it."""
    return ('GMST', [('NAME', 'iGreetDistanceMultiplier'), ('INTV', struct.pack('<i', value))])


def esm(records):
    """A master's bytes from [(tag, [(sub, str or bytes)])]."""
    def sub(tag, data):
        data = data.encode('cp1252') + b'\0' if isinstance(data, str) else data
        return tag.encode() + struct.pack('<I', len(data)) + data
    out = b''
    for tag, fields in records:
        body = b''.join(sub(t, d) for t, d in fields)
        out += tag.encode() + struct.pack('<III', len(body), 0, 0) + body
    return out


def sndg(name, creature, moment, sound):
    return ('SNDG', [('NAME', name), ('DATA', struct.pack('<i', moment)), ('SNAM', sound)] +
            ([('CNAM', creature)] if creature else []))


def soun(name, file):
    return ('SOUN', [('NAME', name), ('FNAM', file), ('DATA', bytes(3))])


def crea(name, model, original=''):
    return ('CREA', [('NAME', name), ('MODL', model)] + ([('CNAM', original)] if original else []))


def sound_data(folder):
    """Synthetic masters for the sound table: own generators, an original's, a same-model fallback, the generic ones,
    a creature of an add-on, the engine's named sounds (a few of them)."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'Morrowind.esm').write_bytes(esm([
        soun('Rat Moan', 'Cr\\rat\\moan.wav'), soun('Rat Roar', 'Cr\\rat\\roar.wav'),
        soun('Default Foot', 'Fx\\foot\\default.wav'), soun('Weapon Swish', 'Fx\\swish.wav'),
        soun('Heavy Armor Hit', 'Fx\\heavyhit.wav'), soun('Item Gold Up', 'Fx\\item\\gold.wav'),
        crea('rat', 'r\\rat.nif'), crea('rat_diseased', 'r\\rat.nif', original='rat'),
        crea('rat_twin', 'r\\rat.nif'), crea('Guar', 'r\\guar.nif'),
        sndg('rat moan', 'rat', 4, 'Rat Moan'), sndg('rat roar', 'rat', 5, 'Rat Roar'),
        sndg('default left', '', 0, 'Default Foot'), sndg('default right', '', 1, 'Default Foot')]))
    (folder / 'Tribunal.esm').write_bytes(esm([
        soun('Goblin Scream', 'Cr\\goblin\\scream.wav'), crea('goblin', 'r\\goblin.nif'),
        sndg('goblin scream', 'goblin', 6, 'Goblin Scream')]))
    return folder


MEDIA = {'Fx\\swish.wav': 11025, 'Cr\\rat\\moan.wav': 22050}    # converted files and their frames (11,025 Hz)


def media_folder(folder):
    """A media stage folder: media-coverage.json with two converted effects (the catalogue's names: the pool files)."""
    import json
    folder.mkdir(parents=True, exist_ok=True)
    entries = [{'category': 'effects', 'status': 'included', 'frames': frames,
                'source': 'sound/' + file.replace('\\', '/').casefold(), 'path': 'sound/' + voice_pool_name(file)}
               for file, frames in MEDIA.items()]
    (folder / 'media-coverage.json').write_text(json.dumps({'entries': entries}), encoding='utf-8', newline='\n')
    return folder


def sound_fixture(media=True):
    """(sound_table(), media_lengths()) of the synthetic data, with or without a media catalogue."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = media_folder(Path(tmp) / 'media') if media else None
        return (G.sound_table(sound_data(Path(tmp) / 'Data Files'), voice_pool_name, folder),
                G.media_lengths(folder) if media else None)


class SoundTable(unittest.TestCase):
    """The creature sound rows, the named slots and the SOUN rows (AWGL2, docs/NPC_DEFAULTS.md "How AmiWind stores
    them")."""

    @classmethod
    def setUpClass(cls):
        sound, cls.lengths = sound_fixture()
        cls.rows, cls.slots, cls.soun_rows, cls.sound_report = sound
        cls.raw, cls.report = G.build(kinds(), TOPICS, sound=sound, lengths=cls.lengths)
        cls.t = G.read(cls.raw)

    def test_soun_rows(self):
        t = self.t
        self.assertEqual(len(t['soun']), 7)                                   # every SOUN record of both masters
        self.assertEqual(struct.calcsize(G.SOUN_ROW), 16)
        order = G.soun_order({k: None for k in ('rat moan', 'rat roar', 'default foot', 'weapon swish',
                                                'heavy armor hit', 'item gold up', 'goblin scream')})
        swish = t['soun'][order.index('weapon swish')]
        self.assertEqual(swish, (bytes.fromhex(voice_pool_name('Fx\\swish.wav')[6:22]), 100, 0, G.SOUND_MAPPED,
                                 100, 2000))     # 1 s; volume byte 0; no distances: 5 and 40 x the default multipliers
        heavy = t['soun'][order.index('heavy armor hit')]
        self.assertEqual((heavy[0], heavy[1], heavy[3]), (bytes(8), 0, 0))   # not converted: no file, not mapped
        self.assertEqual(self.sound_report['soun_mapped'], 2)

    def test_coverage_line_names_unmapped_moments_slots_and_soun_rows(self):
        # VOICE-COVERAGE-58: every creature moment, named sound and SOUN row without a sound is named in the line
        c = self.report['coverage']
        self.assertIn('rat:SWIM_LEFT', c['moments_unmapped'])
        self.assertEqual(len(c['moments_unmapped']), self.sound_report['moments_none'])
        self.assertIn('MISS', c['slots_unmapped'])
        self.assertIn('ALTERATION_CAST', c['slots_unmapped'])          # the fixture has no school sounds
        self.assertEqual(c['soun_total'], 7)
        self.assertEqual(len(c['soun_unmapped']), 7 - self.sound_report['soun_mapped'])
        self.assertIn('heavy armor hit', [s.casefold() for s in c['soun_unmapped']])
        line = G.coverage_line(c)
        self.assertIn('moments unmapped: ', line)
        self.assertIn('rat:SWIM_LEFT', line)
        self.assertIn('named sounds unmapped: ', line)
        self.assertIn('SOUN rows 2/7 mapped, unmapped: ', line)
        # without a media catalogue the SOUN rows are counted, not judged
        sound, lengths = sound_fixture(media=False)
        _raw, report = G.build(kinds(), TOPICS, sound=sound, lengths=lengths)
        self.assertIsNone(report['coverage']['soun_unmapped'])
        self.assertIn('SOUN rows: 7, not judged (no media catalogue)', G.coverage_line(report['coverage']))

    def test_school_and_critical_slots(self):
        # the sound events of casting (v0.0.60) read these named slots: each school's cast, hit and failure
        names = [s for s, _ in G.SOUND_SLOTS]
        for school in G.SPELL_SCHOOLS:
            k = names.index('%s_CAST' % school.upper())
            self.assertEqual(names[k:k + 3], ['%s_%s' % (school.upper(), p) for p in ('CAST', 'HIT', 'FAIL')])
        self.assertEqual(dict(G.SOUND_SLOTS)['CRITICAL_DAMAGE'], 'critical damage')
        self.assertEqual(dict(G.SOUND_SLOTS)['DESTRUCTION_FAIL'], 'Spell Failure Destruction')
        self.assertIn('alarm', G.KNOWN_VOICE_TOPICS)

    def test_sound_rows_carry_length_and_mapped(self):
        named = dict(zip((s for s, _ in G.SOUND_SLOTS), self.t['slots']))
        _hash, centis, flags = self.t['sound_rows'][named['WEAPON_SWISH']]
        self.assertEqual((centis, flags), (100, G.SOUND_MAPPED))
        _hash, centis, flags = self.t['sound_rows'][named['ITEM_GOLD_UP']]
        self.assertEqual((centis, flags), (0, 0))
        self.assertEqual(struct.calcsize(G.SOUND_ROW), 12)
        no_media, _ = sound_fixture(media=False)
        self.assertFalse(any(r[11] for r in no_media[2]))                     # no catalogue: nothing marked mapped

    def moments(self, ident):
        row = dict((i.casefold(), s) for i, s in self.t['creatures'])[ident]
        return [None if s == G.NONE16 else self.t['sounds'][s] for s in row]

    def test_fallback_rule(self):
        moan, roar, foot = (voice_pool_name(f)[6:22] for f in ('Cr\\rat\\moan.wav', 'Cr\\rat\\roar.wav',
                                                               'Fx\\foot\\default.wav'))
        self.assertEqual(self.moments('rat'), [foot, foot, None, None, moan, roar, None, None])
        self.assertEqual(self.moments('rat_diseased'), self.moments('rat'))      # its original's
        self.assertEqual(self.moments('rat_twin')[4:6], [moan, roar])            # a creature with the same model
        self.assertEqual(self.moments('guar'), [foot, foot] + [None] * 6)        # the generic ones only
        self.assertEqual(self.moments('goblin')[6], voice_pool_name('Cr\\goblin\\scream.wav')[6:22])   # add-on

    def test_rows_sorted_like_the_engine_compares(self):
        ids = [i.casefold().encode('cp1252') for i, _ in self.t['creatures']]
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(len(ids), 5)

    def test_section_size_and_every_index_in_range(self):
        t, n = self.t, len(self.t['sounds'])
        self.assertEqual(self.report['sound_table']['creature_bytes'], 20 * len(t['creatures']))
        self.assertEqual(struct.calcsize(G.CREATURE_ROW), 20)
        self.assertEqual(len(t['slots']), len(G.SOUND_SLOTS))
        self.assertEqual(self.report['sound_table']['slot_bytes'], 2 * len(G.SOUND_SLOTS))
        for _ident, row in t['creatures']:
            self.assertEqual(len(row), len(G.SNDG_MOMENTS))
            for s in row:
                self.assertTrue(s == G.NONE16 or s < n)
        for s in t['slots']:
            self.assertTrue(s == G.NONE16 or s < n)
        self.assertEqual(len(t['sounds']), len(set(t['sounds'])))              # each pool file once, shared
        named = dict(zip((s for s, _ in G.SOUND_SLOTS), t['slots']))
        self.assertEqual(t['sounds'][named['WEAPON_SWISH']], voice_pool_name('Fx\\swish.wav')[6:22])
        self.assertEqual(t['sounds'][named['ITEM_GOLD_UP']], voice_pool_name('Fx\\item\\gold.wav')[6:22])
        self.assertEqual(named['MISS'], G.NONE16)
        self.assertEqual(self.raw[4:6], struct.pack('>H', 2))                 # format version 2

    def test_contract_matches_the_engine_header(self):
        import re
        header = (ROOT / 'engine/aga/src/aw_glut.h').read_text(encoding='utf-8')
        self.assertIn('#define AW_GLUT_VERSION %d' % G.VERSION, header)
        self.assertIn('#define AW_GLUT_CREATURE_ROW %d' % struct.calcsize(G.CREATURE_ROW), header)
        self.assertIn('#define AW_GLUT_SOUND_ROW %d' % struct.calcsize(G.SOUND_ROW), header)
        self.assertIn('#define AW_GLUT_SOUN_ROW %d' % struct.calcsize(G.SOUN_ROW), header)
        self.assertIn('#define AW_GLUT_MAPPED %d' % G.SOUND_MAPPED, header)

        def enum(prefix, end):
            block = re.search(r'enum \{([^}]*\b%s\b[^}]*)\}' % end, header).group(1)
            names = re.findall(r'\b%s(\w+)' % prefix, block)
            return [n for n in names if n != end[len(prefix):]]
        self.assertEqual(enum('AW_SNDG_', 'AW_SNDG_MOMENTS'), list(G.SNDG_MOMENTS))
        self.assertEqual(enum('AW_SLOT_', 'AW_SLOTS'), [s for s, _ in G.SOUND_SLOTS])


def ref_holds(t, ident, cond, state):
    """The engine's condition test (aw_glut.c AW_GlutHolds), for the expectations."""
    op, cmp, operand, value = cond
    npc = t['npcs'][ident]
    compare = [lambda x, v: x == v, lambda x, v: x != v, lambda x, v: x > v, lambda x, v: x >= v,
               lambda x, v: x < v, lambda x, v: x <= v][cmp & 7]
    if op == G.OP_FUNC:
        number = dialogue.FUNCTIONS.index
        live = {number('Health_Percent'): state['speaker'], number('PcHealthPercent'): state['player'],
                number('PcHealth'): state['player'], number('TalkedToPc'): state['talked'],
                number('FactionRankDifference'): 0 if npc['rank'] < 0 else -1 - npc['rank']}
        x = live.get(operand, t['fixture'].get(operand))
        return x is not None and compare(x, value)
    if op == G.OP_RANDOM100:
        return compare(state['random'], value)
    if op == G.OP_DISP:
        return compare(npc['disposition'], value)
    if op in (G.OP_JOURNAL, G.OP_LOCAL, G.OP_DEAD):
        return compare(0, value)
    if op == G.OP_NOTLOCAL:
        return not compare(0, value)
    raise AssertionError('no reference for opcode %d' % op)


def ref_pick(t, ident, topic, state):
    for e in G.candidates(t, ident, topic):
        _, first, _, n, _ = t['entries'][e]
        if all(ref_holds(t, ident, c, state) for c in t['conds'][first:first + n]):
            return e
    return -1


@unittest.skipUnless(__import__('shutil').which('cc'), 'a C compiler is required')
class NativeVoiceTable(unittest.TestCase):
    """engine/aga/src/aw_glut.c on the builder's file (tests/aga_glut_test.c): the lookup and pick against the
    reference above for every NPC, topic and a spread of run-time states; then the engine glue (greet trigger)."""

    @classmethod
    def setUpClass(cls):
        import subprocess
        sys.path.insert(0, str(ROOT / 'tests'))
        from test_aga_native_source import tree_project_version
        sound, lengths = sound_fixture()
        lengths[voice_pool_name('vo\\d\\m\\atk_dm.mp3')[6:22]] = 120  # the Pit taunt in this fixture
        cls.raw, _ = G.build(kinds(), TOPICS, sound=sound, lengths=lengths)
        cls.t = G.read(cls.raw)
        cls.tmp = tempfile.TemporaryDirectory(prefix='amiwind-glut-c-')
        tmp = Path(cls.tmp.name)
        (tmp / G.NAME).write_bytes(cls.raw)
        tree_project_version().generate_native(ROOT / 'VERSION', tmp)
        src = ROOT / 'engine/aga/src'
        common = ['cc', '-std=gnu89', '-O1', '-Wall', '-Wno-unused', '-fsanitize=undefined',
                  '-fno-sanitize-recover=all', '-include', str(ROOT / 'tests/aga_test_files.h'), '-I' + str(tmp),
                  '-I' + str(src), str(ROOT / 'tests/aga_glut_test.c'), str(src / 'aw_glut.c')]
        for name, extra in (('pure', ['-DAW_GLUT_HOST_TEST']),
                            ('glue', [str(src / 'aw_anim.c'), str(src / 'mathlib.c'), '-DAW_TEXTDEF_HOST_TEST',
                                      str(src / 'aw_textdef.c')])):
            result = subprocess.run(common + extra + ['-lm', '-o', str(tmp / name)], capture_output=True, text=True)
            assert result.returncode == 0, result.stderr

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_check(self, *args):
        import subprocess
        result = subprocess.run([str(Path(self.tmp.name) / args[0]), *args], capture_output=True, text=True,
                                cwd=self.tmp.name)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_lookup_and_pick_match_the_reference(self):
        t, lines = self.t, []
        order = sorted(t['npcs'], key=G.id_bytes)
        # an accented id with its ASCII letters in upper case: found by the same bytes (the engine lowers ASCII only)
        lines.append('find\tATúLG GRO-LARGúM\t%d' % order.index('atúlg gro-largúm'))
        for ident in order:
            lines.append('find\t%s\t%d' % (ident.upper() if ident == 'fargoth' else ident, order.index(ident)))
            lines.append('hello\t%s\t%d' % (ident, t['npcs'][ident]['hello']))
            for topic in t['topics']:
                for talked in (0, 1):
                    for random in (0, 49, 50, 100):
                        for speaker in (100, 20):
                            state = {'talked': talked, 'random': random, 'speaker': speaker, 'player': 100}
                            lines.append('pick\t%s\t%s\t%d\t%d\t%d\t100\t%d' % (
                                ident, topic, talked, random, speaker, ref_pick(t, ident, topic, state)))
        for e, (_, _, sound, _, _) in enumerate(t['entries']):
            lines.append('sound\t%d\t%s' % (e, '-' if sound == G.NONE16 else t['sounds'][sound]))
        lines.append('expand\tmage\tEdwinna\tI am %Name, a %Class of the %Faction (%Rank), %PCName. 10%\t'
                     'I am Edwinna, a Mage of the Mages Guild (Journeyman), %PCName. 10%')
        lines.append('expand\tdunmer_m\tDral\t%name of %CELL in %Faction\tDral of  in ')
        # the header's greeting multiplier and a Hello in Quake units (MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68)
        lines.append('mult\t%d' % t['multiplier'])
        # the sound table: every creature row by its id (any case) and its eight moments, every named slot and its path
        for row, (ident, sounds) in enumerate(t['creatures']):
            lines.append('creature\t%s\t%d\t%s' % (ident.upper(), row,
                                                   ','.join(str(-1 if s == G.NONE16 else s) for s in sounds)))
        lines.append('creature\tno_such_creature\t-1')
        for slot, s in enumerate(t['slots']):
            lines.append('slot\t%d\t%d\t%s' % (slot, -1 if s == G.NONE16 else s,
                                                '-' if s == G.NONE16 else 'sound/pool/a%s.wav' % t['sounds'][s]))
        for s, (_hash, centis, flags) in enumerate(t['sound_rows']):
            lines.append('slen\t%d\t%d\t%d' % (s, centis, flags & G.SOUND_MAPPED))
        for i, (h, centis, volume, flags, near, far) in enumerate(t['soun']):
            lines.append('soun\t%d\t%s\t%d\t%d\t%d\t%d\t%d' % (i, h.hex(), centis, volume, flags & G.SOUND_MAPPED,
                                                                near, far))
        path = Path(self.tmp.name) / 'expect.txt'
        path.write_text('\n'.join(lines) + '\n', encoding='cp1252')
        self.assertIn('%d checks' % len(lines), self.run_check('pure', str(Path(self.tmp.name) / G.NAME), str(path)))

    def test_engine_glue_greet_trigger(self):
        # the idle line every NPC of the fixture has (the glue's live Hello checks, MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68)
        present = [voice_pool_name(s)[6:22] for s in ('vo\\d\\m\\hlo_dm.mp3', 'vo\\b\\m\\hlo_bm.mp3',
                                                      'vo\\d\\m\\atk_dm.mp3', 'vo\\b\\f\\grt_mage.mp3',
                                                      'vo\\misc\\hum.mp3')]
        t = self.t
        row = dict((i.casefold(), r) for i, r in t['creatures'])['rat']
        moan = row[G.SNDG_MOMENTS.index('MOAN')]
        mapped = moan != G.NONE16 and t['sound_rows'][moan][2] & G.SOUND_MAPPED
        want = 'pool/a%s.wav' % t['sounds'][moan] if mapped else '-'
        players = Path(self.tmp.name) / G.PLAYER_VOICES
        players.write_bytes(G.player_voices_text({'breton/m': 'breton_m'}))
        self.assertIn('glue ok', self.run_check('glue', str(Path(self.tmp.name) / G.NAME), ','.join(present), want,
                                                str(players)))

    def test_player_voices_pick_the_commonest_hit_lines(self):
        # COMBAT-VOICES-SILENT-33: the player's pain lines by his race and sex, from an NPC without a faction
        raw, report = G.build(kinds(), TOPICS)
        self.assertEqual(report['player_voices']['breton/m'], 'breton_m')
        self.assertNotIn('breton/f', report['player_voices'])          # the only Breton woman is in a faction
        self.assertEqual(report['player_voices']['dark elf/f'], 'dunmer_f')
        text = G.player_voices_text(report['player_voices']).decode('cp1252')
        self.assertTrue(text.startswith('AWPV1\n') and 'breton\tm\tbreton_m\n' in text)


# ---- creature speakers (DIALOGUE-CREATURE-SPEAKERS-66): one fixture creature of each record type and of each kind
# whose rule differs from an NPC's (OpenMW filter.cpp: a creature says only the INFOs that name it; their race, class,
# faction and rank filters and the sex are not tested; no disposition test; a player-rank filter without a player
# faction needs the speaker's faction, which a creature has not; the functions that read a sex, race or faction have
# one value; its level, AI settings and script are its own record's)

def creature_record(identifier, name, kind=0, level=5, script='', hello=0, services=0):
    fields = [f('NAME', identifier), f('MODL', 'r\\creature.nif'), f('FNAM', name),
              ('NPDT', struct.pack('<24i', kind, level, *([0] * 22))), ('FLAG', struct.pack('<I', 0)),
              ('AIDT', struct.pack('<HBBB3xI', hello, 90, 0, 0, services))]
    return fields + ([f('SCRI', script)] if script else [])


def player_rank(fields, pcrank):
    """FIELDS with the INFO's player rank filter set (DATA byte 10)."""
    return [(tag, data[:10] + struct.pack('<b', pcrank) + data[11:] if tag == 'DATA' else data) for tag, data in fields]


def function_rule(name, op, value):
    """An SCVR function condition (rule '01' + the function's number + the comparison) and its value."""
    return ('01%02d%d' % (dialogue.FUNCTIONS.index(name), op), value)


SCAMP_SCRIPT = 'begin scampscript\nshort scampgreet\nend\n'
CREATURES = {
    'raven': creature_record('raven', 'Ettiene', kind=0, hello=100),                        # type creature
    'scamp': creature_record('scamp', 'Creeper', kind=1, script='ScampScript', hello=50, services=0x3403),  # daedra
    'lich': creature_record('lich', 'Gedna Relvel', kind=2, level=40),                      # undead
    'ghost': creature_record('ghost', "Variner's Ghost", kind=2, level=30, hello=90),
    'ash_ghoul': creature_record('ash_ghoul', 'Ash Ghoul', kind=3, level=15),                # humanoid, no script
    'rat': creature_record('rat', 'Rat'),                                                   # no line names it
}
CREATURE_TOPICS = {   # appended after the NPCs' INFOs of each topic
    'hello': [info('ch1', 'Krr- AWWGH!', ONAM='raven', gender=1, sound='vo\\misc\\raven.mp3'),     # female only
              info('ch2', 'I smell your blood.', ONAM='lich', RNAM='Dark Elf', gender=1, disp=40,
                   sound='vo\\misc\\lich.mp3'),
              player_rank(info('ch3', 'Stranger! Listen!', ONAM='ghost', RNAM='Dark Elf', rank=0, gender=0,
                               sound='vo\\misc\\ghost1.mp3'), 0),
              info('ch4', 'Peace.', ONAM='ghost', sound='vo\\misc\\ghost2.mp3'),
              info('ch5', 'Rrrh.', ONAM='ash_ghoul', scvr=[('0CsX0nosuch', 1)], sound='vo\\misc\\ghoul.mp3')],
    'greeting 1': [info('cg1', 'I am %Name!', kind=2, ONAM='scamp', scvr=[('03sX0scampgreet', 0)]),
                   info('cg2', 'I am a %Class.', kind=2, ONAM='lich'),
                   info('cg3', 'Kin?', kind=2, ONAM='ash_ghoul', scvr=[function_rule('SameRace', 0, 1)]),
                   info('cg4', 'You are no beast.', kind=2, ONAM='ash_ghoul', scvr=[function_rule('Werewolf', 0, 0)])],
}


def creature_kinds(base=None):
    k = base or kinds()
    k['CREA'] = {i: list(v) for i, v in CREATURES.items()}
    k['SCPT'] = dict(k.get('SCPT', {}), scampscript=[('SCHD', b'ScampScript'.ljust(52, b'\0')), f('SCTX', SCAMP_SCRIPT)])
    return k


def creature_topics(base=TOPICS):
    return {t: list(base.get(t, [])) + CREATURE_TOPICS.get(t, []) for t in list(base) + list(CREATURE_TOPICS)}


def named_lines(t, ident, topic):
    """G.lines with each condition's operand by what it names (the names and globals are numbered in entry order)."""
    out = []
    for text, sound, conds in G.lines(t, ident, topic):
        out.append((text, sound, [(op, cmp, t['globals'][x][0] if op == G.OP_GLOBAL else
                                   t['names'][x] if op in G.NAMED and x != G.NONE16 else x, v)
                                  for op, cmp, x, v in conds]))
    return out


class CreatureSpeakers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kinds = creature_kinds()
        cls.raw, cls.report = G.build(cls.kinds, creature_topics())
        cls.t = G.read(cls.raw)

    def hellos(self, ident):
        return [line for line, _, _ in G.lines(self.t, ident, 'hello')]

    def test_creatures_with_lines_get_rows_sorted_with_the_npcs(self):
        self.assertEqual(G.creature_speakers(self.kinds, creature_topics()),
                         ['ash_ghoul', 'ghost', 'lich', 'raven', 'scamp'])
        self.assertEqual(sorted(self.t['npcs']), sorted(list(NPCS) + ['ash_ghoul', 'ghost', 'lich', 'raven', 'scamp']))
        self.assertNotIn('rat', self.t['npcs'])                        # a creature no line names has no row
        ids = [G.id_bytes(i) for i in self.t['npcs']]
        self.assertEqual(ids, sorted(ids))                             # one order: the engine's binary search
        self.assertEqual((self.report['npcs'], self.report['creature_rows']), (len(NPCS) + 5, 5))

    def test_a_creature_row_has_no_disposition_rank_or_defines(self):
        raven, scamp = self.t['npcs']['raven'], self.t['npcs']['scamp']
        self.assertEqual((raven['hello'], raven['disposition'], raven['rank']), (150, 0, -1))   # Hello 100 x 6 x 0.25
        self.assertEqual(scamp['hello'], 75)
        self.assertEqual(raven['defines'], {'class': None, 'race': None, 'faction': None, 'rank': None, 'cell': None})

    def test_only_the_lines_that_name_it_and_no_npc_filter(self):
        # the sex filter is not tested for a creature (the NPC rule drops a female-only line for a male speaker)
        self.assertEqual(self.hellos('raven'), ['Krr- AWWGH!'])
        as_npc = [(tag, f('ONAM', 'fargoth')[1] if tag == 'ONAM' else data) for tag, data in CREATURE_TOPICS['hello'][0]]
        self.assertIsNone(dialogue.Context(self.kinds, 'fargoth').compile(as_npc))
        # the race and sex filters and the disposition are not tested: no Disposition condition either
        self.assertEqual(G.lines(self.t, 'lich', 'hello'),
                         [('I smell your blood.', voice_pool_name('vo\\misc\\lich.mp3')[6:22], [])])
        # a player rank with no player faction is in the speaker's faction: a creature has none, never said
        self.assertEqual(self.hellos('ghost'), ['Peace.'])
        # no INFO for anyone (no actor) is ever a creature's: the NPCs' greetings and Random100 hello are not its
        self.assertEqual(G.lines(self.t, 'raven', 'greeting'), [])
        self.assertNotIn('Hm?', self.hellos('ash_ghoul'))

    def test_scripted_and_scriptless_creatures(self):
        # a scriptless creature: NotLocal passes, Local fails (filter.cpp testFunctionLocal), both decided here
        self.assertEqual(G.lines(self.t, 'ash_ghoul', 'hello')[0][2], [])
        self.assertIsNone(G.CreatureContext(self.kinds, 'ash_ghoul', G.NO_CELL).compile(
            info('x', 'x', kind=2, ONAM='ash_ghoul', scvr=[('03sX0nosuch', 0)])))
        # the scamp's own script declares the local: left for run time; its %Name kept for the engine
        self.assertEqual(named_lines(self.t, 'scamp', 'greeting'),
                         [(text_defines.encode('I am %Name!')[0], None, [(G.OP_LOCAL, 0, 'scampgreet', 0)])])

    def test_functions_with_one_value_for_a_creature(self):
        # SameRace is never true for a creature, Werewolf never: decided here (an NPC's are left for run time)
        self.assertEqual(G.lines(self.t, 'ash_ghoul', 'greeting'), [('You are no beast.', None, [])])
        npc = dialogue.Context(self.kinds, 'fargoth')
        creature = G.CreatureContext(self.kinds, 'ash_ghoul')
        for name, value in G.CREATURE_FIXED.items():
            with self.subTest(function=name):
                self.assertIs(npc.static(name, '', '0', value), dialogue.RUNTIME)
                self.assertIs(creature.static(name, '', '0', value), True)
                self.assertIs(creature.static(name, '', '1', value), False)
        self.assertIs(creature.static('Reputation', '', '0', 0), True)            # a creature's reputation is 0
        self.assertIs(creature.static('Level', '', '0', 15), True)                # its record's level
        self.assertIs(creature.static('Hello', '', '0', 0), True)                 # its record's AI settings
        self.assertIs(creature.static('NotClass', 'mage', '0', 1), True)

    def test_defines_a_creature_cannot_fill(self):
        # %Class is an NPC's only: the line is said without text (as an NPC's unfillable define), %Name is its name
        self.assertEqual(G.lines(self.t, 'lich', 'greeting'), [(None, None, [])])
        self.assertTrue(G.creature_fillable(self.kinds, 'scamp', 'I am %Name, %PCName!'))
        for line in ('a %Class', 'a %Race', 'of the %Faction', 'my %Rank', 'in %Cell', '%Nonsense'):
            self.assertFalse(G.creature_fillable(self.kinds, 'scamp', line), line)
        self.assertTrue(G.creature_fillable(self.kinds, 'scamp', 'in %Cell', 'Caldera'))

    def test_the_record_type_changes_nothing(self):
        # creature, daedra, undead, humanoid: the same INFO compiles the same for each (filter.cpp has no type test)
        k = creature_kinds()
        line = info('t', 'Any.', ONAM='', RNAM='Dark Elf', CNAM='Mage', FNAM='Mages Guild', rank=2, gender=0, disp=80,
                    scvr=[function_rule('Health_Percent', 4, 50)])
        got = []
        for kind, name in enumerate(G.CREATURE_TYPES):
            ident = 'type_%d' % kind
            k['CREA'][ident] = creature_record(ident, name, kind=kind)
            fields = [(tag, f('ONAM', ident)[1] if tag == 'ONAM' else data) for tag, data in line]
            context = G.CreatureContext(k, ident)
            self.assertEqual(context.npc['type'], name)
            got.append(context.compile(fields))
        self.assertEqual(got, [[('Health_Percent', '', '4', 50)]] * 4)

    def test_npc_rows_unchanged_by_the_creature_rows(self):
        raw, report = G.build(kinds(), TOPICS)
        before = G.read(raw)
        for ident in NPCS:
            for topic in before['topics']:
                with self.subTest(npc=ident, topic=topic):
                    self.assertEqual(named_lines(self.t, ident, topic), named_lines(before, ident, topic))
            self.assertEqual({k: v for k, v in self.t['npcs'][ident].items() if k != 'set'},
                             {k: v for k, v in before['npcs'][ident].items() if k != 'set'})

    def test_coverage_counts_the_creature_speakers_apart(self):
        c = self.report['coverage']
        self.assertEqual((c['npcs_voiced'], c['npcs_total'], c['npcs_unmapped']), (len(NPCS), len(NPCS), {}))
        self.assertEqual((c['creature_speakers'], c['creature_speakers_voiced']), (5, 4))   # the scamp has no voice
        self.assertEqual(G.unexplained(c), [])
        self.assertIn('creature speakers 5 (4 voiced), left out: none', G.coverage_line(c))
        self.assertNotIn('raven', self.report['player_voices'].values())


@unittest.skipUnless(__import__('shutil').which('cc'), 'a C compiler is required')
class NativeCreatureRows(unittest.TestCase):
    """engine/aga/src/aw_glut.c on a table with creature rows (tests/aga_glut_test.c): every row found by its id (the
    binary search over one sorted order), its hello distance, and the creatures' picks against the reference."""

    def test_lookup_hello_and_pick(self):
        import subprocess
        sys.path.insert(0, str(ROOT / 'tests'))
        from test_aga_native_source import tree_project_version
        raw, _ = G.build(creature_kinds(), creature_topics())
        t = G.read(raw)
        with tempfile.TemporaryDirectory(prefix='amiwind-glut-crea-') as folder:
            tmp = Path(folder)
            (tmp / G.NAME).write_bytes(raw)
            tree_project_version().generate_native(ROOT / 'VERSION', tmp)
            src = ROOT / 'engine/aga/src'
            built = subprocess.run(['cc', '-std=gnu89', '-O1', '-Wall', '-Wno-unused', '-fsanitize=undefined',
                                    '-fno-sanitize-recover=all', '-include', str(ROOT / 'tests/aga_test_files.h'),
                                    '-I' + str(tmp), '-I' + str(src), str(ROOT / 'tests/aga_glut_test.c'),
                                    str(src / 'aw_glut.c'), '-DAW_GLUT_HOST_TEST', '-lm', '-o', str(tmp / 'pure')],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            order, lines = list(t['npcs']), ['find\trat\t-1']
            for ident in order:
                # the engine lowers ASCII letters only (aw_glut.c idcmp): an accented id keeps its other bytes
                lines.append('find\t%s\t%d' % (''.join(c.upper() if c.isascii() else c for c in ident),
                                               order.index(ident)))
                lines.append('hello\t%s\t%d' % (ident, t['npcs'][ident]['hello']))
            for ident in ('raven', 'lich', 'ghost', 'ash_ghoul'):
                for topic in t['topics']:
                    state = {'talked': 0, 'random': 50, 'speaker': 100, 'player': 100}
                    lines.append('pick\t%s\t%s\t0\t50\t100\t100\t%d' % (ident, topic, ref_pick(t, ident, topic, state)))
            (tmp / 'expect.txt').write_text('\n'.join(lines) + '\n', encoding='cp1252')
            result = subprocess.run([str(tmp / 'pure'), 'pure', str(tmp / G.NAME), str(tmp / 'expect.txt')],
                                    capture_output=True, text=True, cwd=folder)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('%d checks' % len(lines), result.stdout)


class CreatureRowKeepsEveryVoice(unittest.TestCase):
    """DIALOGUE-CREATURE-SPEAKERS-66: a creature with a row takes its voice lines from the table (aw_anim.c
    AW_VoiceSay) and no longer from the lines its model's layout names. 37 of the 46 creature rows hold text only, so
    this would silence them in a fight IF the layout route had ever given a creature a line. It never did: a layout's
    voice words come only from an appearance's 'voices', which only npc_anim.voices_of sets, and every caller hands it
    an NPC record's appearance. So a text-only creature is as silent as before and the voiced ones gain their lines.
    (A creature's moan, roar and scream are its sound generator's: another route, aw_anim.c emit.)"""

    def test_only_an_npc_record_ever_had_layout_voice_lines(self):
        tools = ROOT / 'tools'
        callers = sorted(p.name for p in tools.glob('*.py')
                         if p.name != 'npc_anim.py' and 'voices_of(' in p.read_text(encoding='utf-8', errors='replace'))
        self.assertEqual(callers, ['halloween_cast.py', 'import_town.py', 'prepare_area.py', 'prepare_combat.py'])
        area = (tools / 'prepare_area.py').read_text(encoding='utf-8')
        # one call, in the loop over the cast's NPC records (the record is read from kinds['NPC_'] just before it)
        self.assertEqual(area.count('voices_of('), 1)
        at = area.index("appearance['voices']=voices_of(topics,appearance)")
        loop = area[area.rindex('for identifier in identifiers:', 0, at):at]
        self.assertIn("first(kinds['NPC_'][identifier],'NPDT')", loop)
        # both bakes read the words from the appearance alone: an actor without 'voices' gets none
        self.assertEqual(area.count("(appearance.get('voices') or {}).items()"), 2)
        # the creature residents' selection gives an appearance no voices
        self.assertNotIn('voices', (tools / 'creature_residents.py').read_text(encoding='utf-8'))
        # the other callers resolve an NPC's outfit or a town's NPC appearance
        self.assertIn('npc_anim.voices_of(master[2], outfit(master[0], identifier))',
                      (tools / 'prepare_combat.py').read_text(encoding='utf-8'))

    def test_the_layout_route_reads_only_those_words_and_the_table_comes_first(self):
        anim = (ROOT / 'engine/aga/src/aw_anim.c').read_text(encoding='utf-8')
        say = anim[anim.index('int AW_VoiceSay(edict_t *e,int topic,int odds) {'):]
        say = say[:say.index('\n}\n')]
        table = say.index('if(aw_voice_table_row && (row=aw_voice_table_row(e))>=0){')
        layout = say.index('AW_VoicePick(a,topic,health_percent(e),player,AW_Roll(101),voice_pick.value!=0,rand())')
        self.assertLess(table, layout)
        self.assertIn('return AW_VoicePlay(e,a->voice[topic][line].hash);', say)
        # the layout's lines are the '!TOPIC:HEX16' words of the model's .anm, nothing else fills a->voice
        self.assertEqual(anim.count('t.voice[k][t.voices[k]++]=line;'), 1)


class EngineSource(unittest.TestCase):
    def test_wired_and_documented(self):
        src = ROOT / 'engine/aga/src'
        self.assertIn('aw_glut.c', (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))
        self.assertIn('AW_GlutInit();', (src / 'aw_debug.c').read_text(encoding='utf-8'))
        qc = (ROOT / 'engine/aga/qc/world.qc').read_text(encoding='utf-8')
        for line in ('aw_glut_prep = #84', 'aw_glut_say = #85', 'aw_glut_text = #86', 'aw_glut_prep(self);'):
            self.assertIn(line, qc)
        # NPC-GREETING-PICK-33: the table's first match before a resident's build-time line; no gap across all actors
        greet = qc.split('void(entity npc, entity listener, float automatic) aw_greet = {', 1)[1].split('\n};', 1)[0]
        self.assertLess(greet.index('if (aw_glut_say(npc,0))'), greet.index('npc.aw_voice != ""'))
        self.assertNotIn('aw_voice_deadline = time + 8', greet)
        idle = qc.split('void() aw_npc_idle = {', 1)[1].split('\n};', 1)[0]
        self.assertNotIn('aw_voice_deadline', idle)
        # TALK-IGNORED-4S-AFTER-WINDOW-74: the talk that opened the window leaves the use key free (the window
        # holds itself while it is up); only the spoken hello, which has no window, keeps the 4 s
        window = greet.split('seconds = aw_converse(npc, npc.aw_manual_count > 0);', 1)[1]
        window = window.split('return;', 1)[0]
        self.assertIn('npc.aw_manual_count = npc.aw_manual_count + 1;', window)
        # the lockout is the speaker's own field, set only where no window opened (an actor without a record),
        # and read after the target is known (the run of these cases: tests/aga_talk_qc_test.c)
        self.assertNotIn('aw_voice_deadline', qc)
        self.assertIn('\n.float aw_voice_until;', qc)
        self.assertIn('if (npc.aw_source_id == "") npc.aw_voice_until = time + 4;', window)
        spoken = greet.split('if (automatic) {', 1)[1].split('} else {', 1)[1]
        self.assertIn('npc.aw_voice_until = time + 4;', spoken)
        self.assertEqual(qc.count('aw_voice_until = time + 4;'), 2)
        interact = qc.split('void() aw_interact = {', 1)[1].split('\n};', 1)[0]
        self.assertLess(interact.index('npc = aw_npctarget(self);'), interact.index('time < npc.aw_voice_until'))
        self.assertNotIn('time <', interact.split('npc = aw_npctarget(self);', 1)[0])
        builtins = (src / 'pr_cmds.c').read_text(encoding='latin-1').split('builtin_t pr_builtin[] =', 1)[1]
        for name in ('PF_aw_glut_prep, /* #84', 'PF_aw_glut_say,  /* #85', 'PF_aw_glut_text  /* #86'):
            self.assertIn(name, builtins)
        header = (src / 'aw_glut.h').read_text(encoding='utf-8')
        self.assertIn('#define AW_GLUT_HEADER %d' % G.HEADER, header)
        self.assertIn('#define AW_GLUT_NPC_ROW %d' % G.NPC_ROW_BYTES, header)
        for name in G.LIVE_FUNCTIONS:
            number = dialogue.FUNCTIONS.index(name)
            self.assertRegex(header, r'#define AW_GLUT_FN_\w+ %d\b' % number)
        doc = (ROOT / 'docs/NPC_VOICE_TABLE.md').read_text(encoding='utf-8')
        for code in range(1, 12):
            self.assertIn('| %d |' % code, doc)                      # the opcode table the scripts step reuses
        self.assertIn('greeting_lut', (ROOT / 'tools/build_aga.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
