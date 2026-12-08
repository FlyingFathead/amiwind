# SPDX-License-Identifier: GPL-3.0-only
"""MAGIC-EFFECTS-PARITY-TABLE-72: the table of every magic effect (tools/magic_parity.py, docs/magic-parity.json and the
"Every effect" block of docs/MAGIC_EFFECTS.md) has one row for each of the game's 143 effects, its engine part is the
engine's code as it is now (an effect the code starts to use without its row fails), its evidence holds (the tests
exist, a gap names an open register entry or one of the row's OpenMW places), its states and counts are computed from
those facts and the page block is the one rendered from it. The masters reader is checked on small synthetic masters
(the game's own data is not in the repository); with AMIWIND_DATA_FILES set it is checked on the real masters too."""
import copy
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))

import magic_parity as mp                          # noqa: E402
from mwscript.codegen import EFFECT_NAMES           # noqa: E402

NATIVE = os.name != 'nt' and bool(shutil.which('cc'))


def record(tag, payload, flags=0):
    return struct.pack('<4sIII', tag.encode(), len(payload), 0, flags) + payload


def sub(tag, data):
    return struct.pack('<4sI', tag.encode(), len(data)) + data


def z(text):
    return text.encode('cp1252') + b'\0'


def enam(effect):
    return sub('ENAM', struct.pack('<hbbiiiii', effect, -1, -1, 0, 0, 0, 0, 0))


class TableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = mp.load_json(mp.DATA)
        cls.evidence = mp.load_json(mp.EVIDENCE)

    def test_one_row_for_every_effect_of_the_game(self):
        header = (ROOT / 'engine/aga/src/aw_effects.h').read_text(encoding='utf-8')
        count = int(re.search(r'#define AW_EFFECT_COUNT (\d+)', header).group(1))
        self.assertEqual(count, mp.EFFECTS)
        self.assertEqual(len(EFFECT_NAMES), mp.EFFECTS)
        self.assertEqual(self.data['format'], mp.FORMAT)
        rows = self.data['rows']
        self.assertEqual([r['effect'] for r in rows], list(range(mp.EFFECTS)))
        self.assertEqual(len({r['openmw'] for r in rows}), mp.EFFECTS)
        for r in rows:
            # the masters part names each effect by the game's own setting, in the masters' order
            self.assertEqual(r['masters']['gmst'], 'sEffect' + EFFECT_NAMES[r['effect']])
            self.assertEqual(set(r['masters']['sources']), set(mp.SOURCES))
        # the expansions' effects are in the table too (summons of Tribunal and Bloodmoon, the sun's damage)
        named = {r['openmw']: r for r in rows}
        for key in ('SummonFabricant', 'SummonWolf', 'SummonBear', 'SummonBonewolf', 'SunDamage', 'Levitate'):
            self.assertTrue(named[key]['masters']['masters'], key)

    def test_states_and_counts_come_from_the_facts(self):
        rebuilt = mp.build([r['masters'] for r in self.data['rows']],
                           [{'openmw': r['openmw'], 'places': r['reference']} for r in self.data['rows']],
                           [r['engine'] for r in self.data['rows']], self.evidence)
        self.assertEqual(rebuilt, self.data)
        counts = self.data['counts']
        self.assertEqual(sum(counts.values()), mp.EFFECTS)
        for state in mp.STATES:
            self.assertEqual(counts[state], sum(r['state'] == state for r in self.data['rows']))

    def test_a_typed_state_is_refused(self):
        typed = copy.deepcopy(self.data)
        row = next(r for r in typed['rows'] if r['state'] == 'missing')
        row['state'] = 'works'
        with mock.patch.object(mp, 'engine_part', side_effect=RuntimeError('no probe here')):
            problems = mp.check(typed)
        self.assertTrue(any('stale' in p for p in problems), problems)

    def test_the_evidence_holds(self):
        self.assertEqual(mp.check_evidence(self.evidence, self.data['rows']), [])

    def test_the_page_block_is_rendered_from_the_table(self):
        text = mp.PAGE.read_text(encoding='utf-8')
        self.assertIn('## Every effect', text)
        self.assertIn(mp.render_block(self.data), text)
        c = self.data['counts']
        self.assertIn(f"**Works: {c['works']} of {mp.EFFECTS}.**", text)

    def test_state_rules(self):
        engine = {'effect': 0, 'stat': None, 'summon': False, 'per_second': False, 'harmful': False, 'resists': [],
                  'resisted_by': [], 'named': []}
        sources = dict.fromkeys(mp.SOURCES, 0)
        row = {'engine': engine, 'masters': {'sources': sources}}
        self.assertEqual(mp.state_of(row, {}), ('missing', []))
        # a sighting does not make a missing effect work
        self.assertEqual(mp.state_of(row, {'play': [{'version': 'v0.0.72-dev7', 'date': '2026-12-07', 'seen': 'x'}]}),
                         ('missing', []))
        engine['named'] = [{'file': 'aw_move.c', 'function': 'f', 'how': ['read']}]
        self.assertEqual(mp.state_of(row, {}), ('engine', []))
        self.assertEqual(mp.state_of(row, {'play': [{'version': 'v0.0.72-dev7', 'date': '2026-12-07', 'seen': 'x'}]}),
                         ('works', []))
        self.assertEqual(mp.state_of(row, {'gaps': [{'register': 'X', 'missing': 'the caster gains nothing'}],
                                           'play': [{'version': 'v0.0.72-dev7', 'date': '2026-12-07', 'seen': 'x'}]}),
                         ('partial', ['the caster gains nothing']))
        # given by an ability while the engine reads only the cast effects for it
        sources['ability'] = 2
        state, missing = mp.state_of(row, {})
        self.assertEqual(state, 'partial')
        self.assertIn('always-active', missing[0])
        engine['named'][0]['how'] = ['always']
        self.assertEqual(mp.state_of(row, {}), ('engine', []))

    def test_evidence_refusals(self):
        rows = [{'openmw': 'Levitate', 'reference': [{'file': 'apps/openmw/mwmechanics/a.cpp', 'function': 'f'}]}]
        bugs = {'OPEN-1': 'open', 'FIXED-1': 'fixed'}

        def problems(ev):
            return mp.check_evidence({'effects': ev}, rows, bugs)

        self.assertEqual(problems({'Levitate': {'gaps': [{'register': 'OPEN-1', 'missing': 'x'},
                                                         {'openmw': 'apps/openmw/mwmechanics/a.cpp f', 'missing': 'y'}],
                                                'tests': [{'file': 'tests/test_magic_parity.py',
                                                           'test': 'test_evidence_refusals'}]}}), [])
        cases = [
            {'NoSuchEffect': {}},
            {'Levitate': {'tests': [{'file': 'tests/no_such_test.py', 'test': 'x'}]}},
            {'Levitate': {'tests': [{'file': 'tests/test_magic_parity.py', 'test': 'test_no_such_name_here_' + 'x'}]}},
            {'Levitate': {'play': [{'version': 'dev7', 'date': '2026-12-07', 'seen': 'x'}]}},
            {'Levitate': {'play': [{'version': 'v0.0.72-dev7', 'date': '7 December', 'seen': 'x'}]}},
            {'Levitate': {'gaps': [{'missing': 'x'}]}},
            {'Levitate': {'gaps': [{'register': 'OPEN-1', 'openmw': 'apps/openmw/mwmechanics/a.cpp f',
                                    'missing': 'x'}]}},
            {'Levitate': {'gaps': [{'register': 'FIXED-1', 'missing': 'x'}]}},
            {'Levitate': {'gaps': [{'register': 'NOT-THERE-1', 'missing': 'x'}]}},
            {'Levitate': {'gaps': [{'openmw': 'apps/openmw/mwmechanics/b.cpp g', 'missing': 'x'}]}},
            {'Levitate': {'gaps': [{'register': 'OPEN-1'}]}},
        ]
        for ev in cases:
            self.assertTrue(problems(ev), ev)

    def test_the_scan_finds_a_use_and_skips_comments_and_descriptions(self):
        tmp = Path(tempfile.mkdtemp(prefix='aw-magic-parity-scan-'))
        try:
            (tmp / 'aw_new.c').write_text(
                '/* AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,AW_EFFECT_NIGHT_EYE,AW_EFFECT_NO_ARG) in a comment */\n'
                'static float swim_speed(void){\n'
                '    return AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,AW_EFFECT_SWIFT_SWIM,AW_EFFECT_NO_ARG);\n'
                '}\n'
                'static int dispel(const aw_effect_info_t *e){ if(e->effect==57)return 1; return 0; }\n'
                'static int bound(int effect){ return effect>=120 && effect<=125; }\n'
                'int AW_EffectKind(int effect,int *group){ return effect==44?1:0; }\n',
                encoding='utf-8')
            uses = mp.scan(tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertEqual(uses[1], {('aw_new.c', 'swim_speed'): {'read'}})
        self.assertEqual(uses[57], {('aw_new.c', 'dispel'): {'compare'}})
        for effect in range(120, 126):
            self.assertEqual(uses[effect], {('aw_new.c', 'bound'): {'compare'}})
        self.assertNotIn(43, uses)                       # Night Eye only in a comment
        self.assertNotIn(44, uses)                       # Charm only in a function that describes effects
        # the builder's own uses are counted as acting (the race's and birthsign's magicka, the stunted magicka)
        self.assertIn(84, uses)
        self.assertIn(136, uses)

    def test_the_reference_reader_finds_the_function(self):
        lines = ['namespace MWMechanics', '{', '    namespace', '    {',
                 '        void applyElementalShields(const MWWorld::Ptr& attacker,',
                 '            const MWWorld::Ptr& victim)', '        {',
                 '            if (x == ESM::MagicEffect::FireShield) {}', '        }', '    }',
                 '    float Foo::bar(int a) const', '    {', '        call(ESM::MagicEffect::Shield);', '    }', '}']
        owner = mp.cpp_functions_by_line(lines)
        self.assertEqual(owner[7], 'applyElementalShields')
        self.assertEqual(owner[12], 'bar')               # the member's own name, as the table shows it

    def test_the_masters_reader_on_synthetic_masters(self):
        tmp = Path(tempfile.mkdtemp(prefix='aw-magic-parity-esm-'))
        try:
            levitate = record('MGEF', sub('INDX', struct.pack('<i', 10)) +
                              sub('MEDT', struct.pack('<ifi', 0, 3.0, 0x600) + b'\0' * 24))
            name = record('GMST', sub('NAME', z('sEffectLevitate')) + sub('STRV', b'Levitate'))
            spell = record('SPEL', sub('NAME', z('flight')) + sub('SPDT', struct.pack('<iii', 0, 5, 0)) + enam(10))
            scroll = record('ENCH', sub('NAME', z('sc_flight_en')) + sub('ENDT', struct.pack('<iiii', 0, 5, 5, 0)) +
                            enam(10) + enam(10))
            potion = record('ALCH', sub('NAME', z('p_flight')) + enam(10) + enam(9))
            ingredient = record('INGR', sub('NAME', z('ingred_feather')) +
                                sub('IRDT', struct.pack('<fi4i4i4i', 0.1, 1, 10, -1, -1, -1, -1, -1, -1, -1,
                                                        -1, -1, -1, -1)))
            (tmp / 'Morrowind.esm').write_bytes(levitate + name + spell + scroll + potion + ingredient)
            gone = record('SPEL', sub('NAME', z('FLIGHT')) + sub('DELE', b'\0' * 4), flags=0x20)
            (tmp / 'Tribunal.esm').write_bytes(gone)
            ability = record('SPEL', sub('NAME', z('wings')) + sub('SPDT', struct.pack('<iii', 1, 0, 0)) + enam(10))
            (tmp / 'bloodmoon.ESM').write_bytes(levitate + ability)
            with mock.patch('builtins.print'):
                out = mp.read_masters(tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertEqual(len(out), mp.EFFECTS)
        row = out[10]
        self.assertEqual(row['name'], 'Levitate')
        self.assertEqual(row['masters'], ['Morrowind.esm', 'Bloodmoon.esm'])
        self.assertEqual((row['school'], row['cost'], row['spellmaking'], row['enchanting']), ('Alteration', 3.0,
                                                                                               True, True))
        expect = dict.fromkeys(mp.SOURCES, 0)
        expect.update(scroll=1, potion=1, ingredient=1, ability=1)   # the spell was deleted by the second master
        self.assertEqual(row['sources'], expect)
        self.assertEqual(out[9]['sources']['potion'], 1)
        self.assertEqual(out[9]['masters'], [])                     # no record of Jump in these masters
        self.assertNotIn('school', out[9])

    def test_the_masters_part_is_whole_and_the_game_data_when_given(self):
        """Never a skip (a skipped check is no check): the committed masters part is whole in every row; with the game
        data given (AMIWIND_DATA_FILES, the shell container) it is also exactly what the masters say now."""
        parts = [r['masters'] for r in self.data['rows']]
        self.assertEqual(len(parts), mp.EFFECTS)
        known = {'Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm'}
        for effect, part in enumerate(parts):
            self.assertTrue(part.get('name'), effect)
            self.assertLessEqual(set(part['masters']), known, effect)
            self.assertEqual(set(part['sources']), set(mp.SOURCES), effect)
            self.assertTrue(all(isinstance(n, int) and n >= 0 for n in part['sources'].values()), effect)
            if part['masters']:
                self.assertIn('school', part, effect)
        # every effect but the two unused summon slots (141, 142: sEffectSummonCreature04 and 05) has its MGEF
        self.assertEqual([p['effect'] for p in parts if not p['masters']], [141, 142])
        if os.environ.get('AMIWIND_DATA_FILES'):
            with mock.patch('builtins.print'):
                out = mp.read_masters(Path(os.environ['AMIWIND_DATA_FILES']))
            self.assertEqual(out, parts)


@unittest.skipUnless(NATIVE, 'the engine probe needs a Linux C compiler (the project containers)')
class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = mp.load_json(mp.DATA)

    def test_the_engine_part_is_the_code_now(self):
        now = mp.engine_part()
        for row, part in zip(self.data['rows'], now):
            self.assertEqual(row['engine'], part, f"effect {row['effect']} ({row['openmw']}): run "
                                                  f"tools/magic_parity.py write")
        self.assertEqual(mp.check(), [])

    def test_an_effect_used_in_the_code_without_its_row_fails(self):
        real = mp.scan()
        added = copy.deepcopy(real)
        added.setdefault(1, {})[('aw_swim.c', 'swim_speed')] = {'read'}     # Swift Swim, missing in the table today
        with mock.patch.object(mp, 'scan', return_value=added):
            problems = mp.check()
        self.assertTrue(any(p.startswith('effect 1 (SwiftSwim): the engine part differs') for p in problems), problems)

    def test_the_probe_classes(self):
        classes = {r['effect']: r for r in mp.probe()}
        self.assertEqual(len(classes), mp.EFFECTS)
        self.assertEqual((classes[79]['kind'], classes[79]['group']), (3, 0))      # Fortify Attribute
        self.assertEqual((classes[23]['kind'], classes[23]['group']), (1, 1))      # Damage Health
        self.assertTrue(classes[102]['summon'] and classes[142]['summon'])
        self.assertEqual(classes[14]['resist'], 90)                                 # Fire Damage: Resist Fire


# DIALOGUE-DISPOSITION-CHARM-ZERO-67: a Charm on the speaker counts in the disposition while it lasts (OpenMW 0.53
# mechanicsmanagerimp.cpp getDerivedDisposition adds the Charm magnitude last; dialoguemanagerimp.cpp goodbyeSelected
# leaves it out of the speaker's own disposition). The harness reads the pool as the host does (aw_mwhost.c
# disposition_charm) and works the goodbye's zero as aw_dialwin.c goodbye does.
CHARM_HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "aw_effects.h"
#include "aw_dial.h"
static unsigned char settings[4*AW_DIAL_SETTINGS];
static void put_setting(int s,float value){
    union {unsigned long u;float f;} v;v.f=value;
    settings[4*s]=(unsigned char)(v.u>>24);settings[4*s+1]=(unsigned char)(v.u>>16);
    settings[4*s+2]=(unsigned char)(v.u>>8);settings[4*s+3]=(unsigned char)v.u;
}
static float charm_of(unsigned long reference){
    return AW_EffectsMagnitude((uint32_t)reference,AW_EFFECT_CHARM,AW_EFFECT_NO_ARG);
}
int main(void){
    static aw_actor_t npc;aw_dial_t d;aw_dial_facts_t f;int i,derived[4],zero;float charm;
    memset(&npc,0,sizeof(npc));npc.reference=0x1234;npc.dyn_base[0]=npc.dyn_cur[0]=40;
    AW_EffectsReset();
    memset(&d,0,sizeof(d));d.data=settings;d.settings=settings;
    put_setting(AW_DIAL_SET_PERSONALITY_MULT,0.5f);put_setting(AW_DIAL_SET_PERSONALITY_BASE,50);
    memset(&f,0,sizeof(f));f.base=40;f.personality=60;
    f.charm=charm_of(0x1234);derived[0]=AW_DialDisposition(&d,&f,1);
    AW_EffectsLand(&npc,AW_EFFECT_CHARM,AW_EFFECT_NO_ARG,25,10,5);
    AW_EffectsLand(&npc,AW_EFFECT_CHARM,AW_EFFECT_NO_ARG,10,4,6);
    f.charm=charm_of(0x1234);derived[1]=AW_DialDisposition(&d,&f,1);
    for(i=0;i<5;i++)AW_EffectsTick(&npc,1.0f);
    f.charm=charm_of(0x1234);derived[2]=AW_DialDisposition(&d,&f,1);
    charm=f.charm;f.base=0;f.charm=0;zero=AW_DialDisposition(&d,&f,0);f.charm=charm;f.base=40;
    for(i=0;i<6;i++)AW_EffectsTick(&npc,1.0f);
    f.charm=charm_of(0x1234);derived[3]=AW_DialDisposition(&d,&f,1);
    printf("derived %d %d %d %d zero %d health %.1f\n",derived[0],derived[1],derived[2],derived[3],zero,
           (double)npc.dyn_cur[0]);
    return 0;
}
'''


@unittest.skipUnless(NATIVE, 'the harness needs a Linux C compiler (the project containers)')
class CharmTests(unittest.TestCase):
    def test_a_charm_on_the_speaker_counts_while_it_lasts_and_is_never_made_its_own(self):
        src = ROOT / 'engine/aga/src'
        tmp = Path(tempfile.mkdtemp(prefix='aw-magic-parity-charm-'))
        try:
            (tmp / 'h.c').write_text(CHARM_HARNESS, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-DAW_GLUT_HOST_TEST', '-I' + str(src),
                                    str(tmp / 'h.c'), str(src / 'aw_effects.c'), str(src / 'aw_dial.c'),
                                    str(src / 'aw_glut.c'), '-lm', '-o', str(tmp / 'h')], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], capture_output=True, text=True, check=True).stdout.strip()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        # own 40 + 0.5 x (Personality 60 - 50) = 45; Charm 25 for 10 s and 10 for 4 s: 80; after 5 s the second is
        # gone: 70; after 11 s both: 45. The goodbye's zero is the derived disposition at an own 0 without the Charm (5),
        # so the permanent change never takes the Charm in. Charm does no harm (health 40 kept).
        self.assertEqual(out, 'derived 45 80 70 45 zero 5 health 40.0')

    def test_the_host_and_the_goodbye_read_it_so(self):
        host = (ROOT / 'engine/aga/src/aw_mwhost.c').read_text(encoding='utf-8')
        body = host.split('static float disposition_charm(unsigned long reference){')[1].split('\n}')[0]
        self.assertIn('AW_EffectsMagnitude((uint32_t)reference,AW_EFFECT_CHARM,AW_EFFECT_NO_ARG)', body)
        self.assertIn('f->charm=disposition_charm(reference);', host)
        win = (ROOT / 'engine/aga/src/aw_dialwin.c').read_text(encoding='utf-8')
        goodbye = win.split('static void goodbye(void){')[1].split('\n}')[0]
        self.assertIn('facts.charm=0;zero=AW_DialDisposition(&table,&facts,0);facts.charm=charm;', goodbye)


if __name__ == '__main__':
    unittest.main()
