# SPDX-License-Identifier: GPL-3.0-only
"""MAGIC-EFFECTS-PARITY-TABLE-72: the table of every magic effect (tools/magic_parity.py, docs/magic-parity.json and the
"Every effect" block of docs/MAGIC_EFFECTS.md) has one row for each of the game's 143 effects, its engine part is the
engine's code as it is now (an effect the code starts to use without its row fails), its evidence holds (the tests
exist, a gap names an open register entry or one of the row's OpenMW places), its states and counts are computed from
those facts and the page block is the one rendered from it. The masters reader is checked on small synthetic masters
(the game's own data is not in the repository); with AMIWIND_DATA_FILES set it is checked on the real masters too."""
import copy
import json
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
        # the facts: the evidence file and the casting tracker's sealed tries (tests/magic/casts.json)
        casts, bad = mp.cast_facts()
        self.assertEqual(bad, [])
        rebuilt = mp.build([r['masters'] for r in self.data['rows']],
                           [{'openmw': r['openmw'], 'places': r['reference']} for r in self.data['rows']],
                           [r['engine'] for r in self.data['rows']], self.evidence, casts)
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
        added.setdefault(1, {})[('aw_swim.c', 'swim_speed')] = {'read'}     # a use of Swift Swim its row does not hold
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
        # COMBAT-BLOW-PASSES-NO-DISEASE-69: the kinds of disease a blow passes on, by their Resist and Weakness
        self.assertEqual((classes[94]['disease'], classes[32]['disease']), (['Common Disease'], ['Common Disease']))
        self.assertEqual((classes[95]['disease'], classes[33]['disease']), (['Blight Disease'], ['Blight Disease']))
        self.assertEqual((classes[96]['disease'], classes[34]['disease']), (['Corprus Disease'], ['Corprus Disease']))
        self.assertEqual(classes[90]['disease'], [])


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


NIGHT_EYE_HARNESS = r'''
#include <stdio.h>
#include "aw_effects.h"
int main(void){
    static const float m[]={-5,0,0.9f,1,10,25,50,75,99.9f,100,150,1000};
    unsigned i;
    for(i=0;i<sizeof(m)/sizeof(m[0]);i++)printf("%d ",AW_EffectsNightEyeLight(m[i]));
    printf("\n");return 0;
}
'''


def c_body(text, head):
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


class NightEyeTests(unittest.TestCase):
    """NIGHT-EYE-DETECT-NO-EFFECT-71: the player's Night Eye adds light to everything lit. OpenMW 0.53 player.cpp 502-503:
    factor = min(1, (int)magnitude / 100); renderingmanager.cpp updateAmbient 1328-1329: ambient + 0.7 x factor (0..1
    colours, only when the factor is above 0). The renderer's full light is 255 (colour map row 0 shows a texel's own
    colour), so the added light is 0.7 x 255 x factor, rounded."""

    @unittest.skipUnless(NATIVE, 'the harness needs a Linux C compiler (the project containers)')
    def test_night_eye_light_by_openmw_numbers(self):
        src = ROOT / 'engine/aga/src'
        tmp = Path(tempfile.mkdtemp(prefix='aw-magic-parity-nighteye-'))
        try:
            (tmp / 'h.c').write_text(NIGHT_EYE_HARNESS, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-I' + str(src), str(tmp / 'h.c'),
                                    str(src / 'aw_effects.c'), '-lm', '-o', str(tmp / 'h')], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], capture_output=True, text=True, check=True).stdout.split()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        # magnitude -5, 0 and 0.9 (int 0): none; 1: 1.785 -> 2; 10: 17.85 -> 18; 25: 44.6 -> 45; 50: 89.25 -> 89;
        # 75: 133.9 -> 134; 99.9 (int 99): 176.7 -> 177; 100 and more: 178.5 -> 179 (the factor's cap)
        self.assertEqual([int(v) for v in out], [0, 0, 0, 2, 18, 45, 89, 134, 177, 179, 179, 179])

    def test_the_light_reaches_every_lit_surface_and_model(self):
        src = ROOT / 'engine/aga/src'
        cast = (src / 'aw_cast.c').read_text(encoding='utf-8')
        frame = c_body(cast, 'void AW_CastFrame(void){')
        # every server frame, before the frame's early return: the player's active effects and always-active spells
        self.assertLess(frame.index('aw_night_eye_light='), frame.index('if(!sv.active || !p || p->free)return;'))
        self.assertIn('aw_combat_effect_magnitude(p,AW_EFFECT_NIGHT_EYE)', frame)
        self.assertIn('AW_EffectsNightEyeLight(', frame)
        # the frame's setup takes it and rebuilds the surface cache once on a change
        setup = (src / 'r_misc.c').read_text(encoding='utf-8')
        self.assertIn('if (aw_night_eye_light != r_night_eye)\n\t{\n\t\tr_night_eye = aw_night_eye_light;\n'
                      '\t\tD_FlushCaches ();', setup)
        self.assertLess(setup.index('R_SetSkyFrame ();'), setup.index('r_night_eye = aw_night_eye_light;'))
        # surfaces: added to the ambient or to a placement's own level, before the lightmaps and the dynamic lights
        surf = (src / 'r_surf.c').read_text(encoding='utf-8')
        self.assertIn('+ placement_add) + r_night_eye)<<8;', surf)
        self.assertLess(surf.index('+ r_night_eye)<<8;'), surf.index('// add all the lightmaps'))
        # models and the hands: as a local light's
        main = (src / 'r_main.c').read_text(encoding='utf-8')
        self.assertIn('lighting.ambientlight += r_night_eye;', main)
        self.assertLess(main.index('lighting.ambientlight += r_night_eye;'), main.index('R_AliasDrawModel (&lighting);'))
        view = c_body(main, 'void R_DrawViewModel (void)')
        self.assertLess(view.index('r_viewlighting.ambientlight += r_night_eye;'),
                        view.index('if (r_viewlighting.ambientlight > 128)'))
        self.assertIn('int r_night_eye,aw_night_eye_light;', (src / 'r_light.c').read_text(encoding='utf-8'))


ABSORB_HARNESS = r'''
#include <stdio.h>
#include "aw_cast.h"
static const int *rolls;static int drawn;
static int roll(void){return rolls[drawn++];}
static void absorbs(const float *chance,int n,const int *r){   /* the call first: argument order is unspecified */
    static const unsigned char kind[8]={AW_PROTECT_ABSORB,AW_PROTECT_ABSORB,AW_PROTECT_ABSORB,AW_PROTECT_ABSORB,
                                        AW_PROTECT_ABSORB,AW_PROTECT_ABSORB,AW_PROTECT_ABSORB,AW_PROTECT_ABSORB};
    int got;rolls=r;drawn=0;got=AW_CastProtection(chance,kind,n,1,1,roll)==AW_PROTECT_ABSORB;printf("%d/%d ",got,drawn);
}
int main(void){
    static const float wombburn[]={50},two[]={20,50},none_first[]={0,30};
    static const int r49[]={49},r50[]={50},r20_49[]={20,49},r19[]={19},r99_99[]={99,99},r29[]={29};
    absorbs(wombburn,1,r49);absorbs(wombburn,1,r50);
    absorbs(two,2,r20_49);absorbs(two,2,r19);absorbs(two,2,r99_99);
    absorbs(none_first,2,r29);absorbs(wombburn,0,r49);
    printf("\n%.1f %.1f %.1f %.1f %.1f %.1f\n",AW_CastRaiseCurrent(10,100,25),AW_CastRaiseCurrent(90,100,25),
           AW_CastRaiseCurrent(120,100,25),AW_CastRaiseCurrent(100,100,5),AW_CastRaiseCurrent(10,100,0),
           AW_CastRaiseCurrent(10,100,-5));
    return 0;
}
'''


class SpellAbsorptionTests(unittest.TestCase):
    """SPELL-ABSORPTION-NOT-IN-ENGINE-72: OpenMW 0.53 spelleffects.cpp applyProtections 330-363 (each active Spell
    Absorption effect of a target other than the caster rolls roll0to99 below its magnitude; the first that does absorbs
    that effect before its resistance), absorbSpell 304-320 (the target's magicka rises by the spell's cost) and stat.cpp
    DynamicStat::setCurrent 69-91 (an increase stops at the maximum; a current already above it stays)."""

    @unittest.skipUnless(NATIVE, 'the harness needs a Linux C compiler (the project containers)')
    def test_the_rolls_and_the_raise_by_openmw_numbers(self):
        src = ROOT / 'engine/aga/src'
        tmp = Path(tempfile.mkdtemp(prefix='aw-magic-parity-absorb-'))
        try:
            (tmp / 'h.c').write_text(ABSORB_HARNESS, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wshadow', '-fsanitize=undefined,address',
                                    '-fno-sanitize-recover=all', '-I' + str(src), str(tmp / 'h.c'),
                                    str(src / 'aw_cast_rules.c'), str(src / 'aw_effects.c'), '-lm', '-o', str(tmp / 'h')],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], capture_output=True, text=True, check=True).stdout.splitlines()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        # Wombburn 50: a roll of 49 absorbs, 50 does not (roll < magnitude). Two effects 20 and 50: 20 misses the first
        # and 49 takes the second (two rolls); 19 takes the first (one roll); 99 and 99 miss both. An effect of 0 draws
        # no roll (OpenMW: its roll can never be below 0). None carried: nothing absorbed, no roll.
        self.assertEqual(out[0].split(), ['1/1', '0/1', '1/2', '1/1', '0/2', '1/1', '0/0'])
        # magicka 10 of 100 + a cost of 25: 35; 90: up to 100; 120 (above its maximum): stays; 100: stays; no cost and a
        # negative one change nothing
        self.assertEqual(out[1], '35.0 100.0 120.0 100.0 10.0 10.0')

    def test_the_landing_checks_it_before_the_resistance_with_the_cost(self):
        src = ROOT / 'engine/aga/src'
        host = (src / 'aw_mwhost.c').read_text(encoding='utf-8')
        land = c_body(host, 'int AW_MwscriptLandFrom(')
        # an effect on someone other than its caster only (never the caster's own Self effects, never effects a Reflect
        # sent back: SPELL-EFFECTS-57), before the resistance roll
        self.assertIn('protect=!own && !reflecting', land)
        self.assertIn('if(protect){', land)
        self.assertLess(land.index('AW_CastProtection(chance,kinds,chances,'), land.index('AW_CastResistEffects('))
        self.assertIn('a->dyn_cur[1]=AW_CastRaiseCurrent(a->dyn_cur[1],a->dyn_base[1],', land)
        self.assertLess(land.index('absorbed_effects++;'), land.index('AW_EffectsLandBy('))
        # the target's always-active spells (Wombburn), then its active effects each on its own
        chances = c_body(host, 'static int protection_chances(')
        self.assertIn('fx[i].effect==AW_EFFECT_SPELL_ABSORPTION', chances)
        self.assertIn('AW_ActorPassiveMagnitude(a,AW_EFFECT_SPELL_ABSORPTION)', chances)
        self.assertIn('static int absorb_roll(void){return AW_Roll(100);}', host)
        # the cost: the player's spell's own, an item's by the user's Enchant skill, carried by the bolt
        cast = (src / 'aw_cast.c').read_text(encoding='utf-8')
        self.assertIn('touch_effects(spell.e,spell.m,spell.n,sel_kind==0?sel_index:-1,spell.cost);', cast)
        self.assertIn('launch_effects(spell.e,spell.m,spell.n,sel_kind==0?sel_index:-1,spell.cost);', cast)
        self.assertIn('AW_MwscriptLandFrom(by,t==sv_player?NULL:t,b->e,m,b->n,AW_RANGE_TARGET,source,b->cost)', cast)
        self.assertIn('if(!AW_ActorSpellInfo(row,NULL,NULL,0,&b->cost))b->cost=0;', c_body(cast, 'static void bolt_to('))
        self.assertIn('use_cost=AW_CastItemCost(mg->cost,AW_ActorStat(p,AWA_SKILL+ENCHANT_SKILL));',
                      c_body(cast, 'static int item_cast('))


REFLECT_HARNESS = r'''
#include <stdio.h>
#include "aw_cast.h"
static const int *rolls;static int drawn;
static int roll(void){return rolls[drawn++];}
static void meets(const float *m,const unsigned char *k,int n,int can_reflect,int can_absorb,const int *r){
    int got;rolls=r;drawn=0;got=AW_CastProtection(m,k,n,can_reflect,can_absorb,roll);printf("%d/%d ",got,drawn);
}
int main(void){
    static const float fifty[]={50},wombburn_and_shield[]={50,30},big_reflect_first[]={100,50},zero_first[]={0,40};
    static const unsigned char reflect[]={AW_PROTECT_REFLECT},absorb_reflect[]={AW_PROTECT_ABSORB,AW_PROTECT_REFLECT},
        reflect_absorb[]={AW_PROTECT_REFLECT,AW_PROTECT_ABSORB},reflect_reflect[]={AW_PROTECT_REFLECT,AW_PROTECT_REFLECT};
    static const int r49[]={49},r50[]={50},r60_29[]={60,29},r60_30[]={60,30},r10[]={10},r99[]={99},r39[]={39};
    int i;
    meets(fifty,reflect,1,1,1,r49);meets(fifty,reflect,1,1,1,r50);meets(fifty,reflect,1,0,1,r49);
    meets(wombburn_and_shield,absorb_reflect,2,1,1,r60_29);meets(wombburn_and_shield,absorb_reflect,2,1,1,r60_30);
    meets(wombburn_and_shield,absorb_reflect,2,1,1,r10);meets(wombburn_and_shield,absorb_reflect,2,1,0,r10);
    meets(big_reflect_first,reflect_absorb,2,0,1,r49);meets(big_reflect_first,reflect_absorb,2,1,1,r99);
    meets(zero_first,reflect_reflect,2,1,1,r39);
    printf("\n");
    for(i=0;i<143;i++)if(AW_CastUnreflectable(i))printf("%d ",i);
    printf("\n");
    return 0;
}
'''


class ReflectTests(unittest.TestCase):
    """SPELL-EFFECTS-57: Reflect (68). OpenMW 0.53 spelleffects.cpp applyProtections 330-363 (an effect of a cast spell,
    scroll or item on someone other than its caster meets each active Reflect and Spell Absorption effect of the target
    in turn, each rolling roll0to99 below its magnitude; a Reflect only for a reflectable effect of a known caster that
    was not reflected already, the first that does decides), activespells.cpp 389-397 and 419-432 (the reflected effects
    land on their caster as one spell with the caster as its own caster, no Reflect or Spell Absorption rolled on them),
    components/esm3/loadmgef.cpp HardcodedFlags (bit 0x10000, Unreflectable) and the game setting "classic reflected
    absorb spells behavior" (on: a reflected Absorb has no practical effect)."""

    @unittest.skipUnless(NATIVE, 'the harness needs a Linux C compiler (the project containers)')
    def test_the_rolls_in_turn_and_the_unreflectable_effects(self):
        src = ROOT / 'engine/aga/src'
        tmp = Path(tempfile.mkdtemp(prefix='aw-magic-parity-reflect-'))
        try:
            (tmp / 'h.c').write_text(REFLECT_HARNESS, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wshadow', '-fsanitize=undefined,address',
                                    '-fno-sanitize-recover=all', '-I' + str(src), str(tmp / 'h.c'),
                                    str(src / 'aw_cast_rules.c'), str(src / 'aw_effects.c'), '-lm', '-o', str(tmp / 'h')],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], capture_output=True, text=True, check=True).stdout.splitlines()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        # Reflect 50: 49 sends it back (1), 50 does not (0); an effect it cannot send back draws no roll. Wombburn 50
        # then a Reflect 30: 60 misses the first, 29 sends it back; 60 and 30 miss both; 10 takes the first (absorbed,
        # 2); with no absorbing allowed 10 is the Reflect's roll. A Reflect 100 of an unreflectable effect draws no
        # roll and the absorption's 49 takes it; 99 is below 100: sent back. A Reflect of 0 draws no roll.
        self.assertEqual(out[0].split(), ['1/1', '0/1', '0/0', '1/2', '0/2', '2/1', '1/1', '2/1', '1/1', '1/1'])
        # the effects the original never reflects (HardcodedFlags with 0x10000): Lock, Open, Calm, Frenzy, Demoralize
        # and Rally of both kinds, Soultrap, Turn Undead
        self.assertEqual(out[1].split(), ['12', '13', '49', '50', '51', '52', '53', '54', '55', '56', '58', '101'])

    def test_the_landing_sends_it_back_onto_its_caster(self):
        src = ROOT / 'engine/aga/src'
        host = (src / 'aw_mwhost.c').read_text(encoding='utf-8')
        land = c_body(host, 'int AW_MwscriptLandFrom(')
        # rolled with the absorption, before every other branch and the resistance, for a reflectable effect of a caster
        self.assertIn('int own=caster && !caster->free?caster==(on_player?sv_player:target):range==AW_RANGE_SELF,', land)
        self.assertIn('protect=!own && !reflecting,can_reflect=caster && !caster->free;', land)
        self.assertIn('AW_CastProtection(chance,kinds,chances,can_reflect && !AW_CastUnreflectable(e[i].effect),1,', land)
        self.assertLess(land.index('if(got==AW_PROTECT_REFLECT){'), land.index('if(got==AW_PROTECT_ABSORB){'))
        self.assertLess(land.index('if(got==AW_PROTECT_ABSORB){'), land.index('AW_CastResistEffects('))
        self.assertIn('if(nr<REFLECTED_MAX)sent[nr++]=(unsigned char)i;', land)
        # after this landing, onto the caster, with no protection rolled again, as one spell of the same source
        tail = land[land.index('if(nr>0 && caster && !caster->free){'):]
        self.assertLess(land.index('AW_MwvmStateChanged();'), land.index('if(nr>0 && caster && !caster->free){'))
        self.assertIn('reflecting=1;\n        back=AW_MwscriptLandFrom(caster,caster==sv_player?NULL:caster,reflected_e,'
                      'reflected_m,nr,range,source,cost);\n        reflecting=0;', tail)
        # a reflected Absorb gives nothing (the classic behaviour) and shows its hit; no hit attempt on oneself
        self.assertIn('if(reflecting && AW_EffectAbsorb(e[i].effect)){', land)
        self.assertIn('if(harmful && !own)summon_hit_attempt(', land)
        self.assertIn('if(harmful && !own && caster && caster!=sv_player && !caster->free)AW_CombatHitAttempt(', land)
        # the target's Reflect: its always-active spells' sum (Almalexia's shield, the reflect abilities) and each
        # active effect (a cast, a worn ring: Helseth's, Wraithguard)
        chances = c_body(host, 'static int protection_chances(')
        self.assertIn('passive=AW_ActorPassiveMagnitude(a,AW_EFFECT_REFLECT);', chances)
        self.assertIn('else if(fx[i].effect==AW_EFFECT_REFLECT){out[k]=fx[i].magnitude;kind[k++]=AW_PROTECT_REFLECT;}',
                      chances)
        self.assertIn('AW_EFFECT_REFLECT=68,', (src / 'aw_effects.h').read_text(encoding='utf-8'))
        self.assertIn('Con_Printf("Reflect: %lu effects sent back, %lu of them landed on their casters\\n",'
                      'reflected_effects,reflected_back);', c_body(host, 'void AW_MwscriptResistReport(void)'))

    def test_the_sounds_asked(self):
        # OpenMW plays no sound of its own for the reflection (activespells.cpp 419-432: the VFX_Reflect model only);
        # each effect sent back plays its own hit on the caster, as every landing asks with the effect's number
        host = (ROOT / 'engine/aga/src/aw_mwhost.c').read_text(encoding='utf-8')
        land = c_body(host, 'int AW_MwscriptLandFrom(')
        self.assertIn('k++;AW_MagicHitLook(on_player?NULL:target,e[i].effect,AW_CastDuration(&e[i],&m[i]));', land)
        # Reflect's own record (Morrowind.esm MGEF 68, read 2026-12-23) names no CSND, BSND, HSND or ASND: a Reflect
        # spell's cast and hit sound the Mysticism school's, through the look table's Mysticism row (Dispel)
        import prepare_magic as pm
        self.assertEqual(pm.phase_sound({'CSND': ''}, 'cast', 'mysticism'), ('mysticism cast', False))
        self.assertEqual(pm.phase_sound({'HSND': ''}, 'hit', 'mysticism'), ('mysticism hit', False))
        self.assertNotIn(68, dict(pm.EFFECTS).values())
        data = json.loads((ROOT / 'docs' / 'magic-parity.json').read_text(encoding='utf-8'))['rows']
        self.assertEqual({r['effect']: r['masters']['school'] for r in data if r['effect'] in (57, 68)},
                         {57: 'Mysticism', 68: 'Mysticism'})


DISINTEGRATE_HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "aw_effects.h"
static int calls[32][2],ncalls;
static int wear(aw_actor_t *a,int effect,int points){
    (void)a;if(ncalls<32){calls[ncalls][0]=effect;calls[ncalls][1]=points;ncalls++;}return 1;
}
static void show(const char *what){
    int i;printf("%s",what);for(i=0;i<ncalls;i++)printf(" %d:%d",calls[i][0],calls[i][1]);printf("\n");ncalls=0;
}
int main(void){
    static aw_actor_t p;int i,landed;
    memset(&p,0,sizeof(p));p.reference=0x42;
    AW_EffectsReset();
    AW_EffectsLand(&p,AW_EFFECT_DISINTEGRATE_WEAPON,AW_EFFECT_NO_ARG,2.5f,10,3);
    AW_EffectsTick(&p,1.0f);show("nohook");          /* no host: nothing to wear */
    aw_effects_wear=wear;
    for(i=0;i<4;i++)AW_EffectsTick(&p,1.0f);
    show("weapon");
    AW_EffectsTick(&p,20.0f);show("rest");           /* the last 5 s only */
    AW_EffectsTick(&p,1.0f);show("after");
    landed=AW_EffectsLand(&p,AW_EFFECT_DISINTEGRATE_ARMOR,AW_EFFECT_NO_ARG,7.9f,0,3);
    printf("landed %d count %d\n",landed,AW_EffectsCount());show("once");
    AW_EffectsLand(&p,AW_EFFECT_DISINTEGRATE_ARMOR,AW_EFFECT_NO_ARG,0.6f,0,3);show("small");
    return 0;
}
'''


class DisintegrateTests(unittest.TestCase):
    """SPELL-EFFECTS-57: Disintegrate Weapon (37) and Disintegrate Armor (38). OpenMW 0.53 spelleffects.cpp 931-961 (the
    weapon in the right hand; the armour pieces in the order shield, cuirass, left and right pauldron, left and right
    gauntlet, helmet, greaves, boots, the first worn one with a condition), disintegrateSlot 139-174 (the whole points
    off its condition, the part below a point kept for later, never below 0; at 0 the player's piece is taken off) and
    applyMagicEffect 1359-1371 (an effect with a duration acts its magnitude each second, one without all of it at
    once)."""

    @unittest.skipUnless(NATIVE, 'the harness needs a Linux C compiler (the project containers)')
    def test_the_points_each_second_in_whole_points_and_at_once(self):
        src = ROOT / 'engine/aga/src'
        tmp = Path(tempfile.mkdtemp(prefix='aw-magic-parity-disintegrate-'))
        try:
            (tmp / 'h.c').write_text(DISINTEGRATE_HARNESS, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wshadow', '-fsanitize=undefined,address',
                                    '-fno-sanitize-recover=all', '-I' + str(src), str(tmp / 'h.c'),
                                    str(src / 'aw_effects.c'), '-o', str(tmp / 'h')], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], capture_output=True, text=True, check=True).stdout.splitlines()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        # 2.5 a second for 10 s: the first second with no host wears nothing; then 3, 2, 3, 2 (the half points built
        # up); a step of 20 s takes the 5 s left, 12.5 and the half point before: 13; then it has ended
        self.assertEqual(out[:4], ['nohook', 'weapon 37:3 37:2 37:3 37:2', 'rest 37:13', 'after'])
        # no duration: its whole magnitude as it lands, in whole points, and no entry kept; under a point: nothing
        self.assertEqual(out[4:], ['landed 1 count 0', 'once 38:7', 'small'])

    def test_the_host_wears_the_pieces_in_the_original_order(self):
        src = ROOT / 'engine/aga/src'
        host = (src / 'aw_mwhost.c').read_text(encoding='utf-8')
        self.assertIn('aw_effects_wear=effect_wear;', host)
        wear = c_body(host, 'static int effect_wear(aw_actor_t *a,int effect,int points){')
        # shield, cuirass, pauldrons, gauntlets, helmet, greaves, boots by the combat slots, the weapon 9
        self.assertIn('static const unsigned char armour[9]={8,0,4,5,6,7,1,2,3};', wear)
        inv = (src / 'aw_inventory.c').read_text(encoding='utf-8')
        self.assertIn('static const unsigned char equip[10]={AW_SLOT_CUIRASS,AW_SLOT_HELMET,AW_SLOT_GREAVES,AW_SLOT_BOOTS,'
                      'AW_SLOT_LPAULDRON,\n        AW_SLOT_RPAULDRON,AW_SLOT_LGAUNTLET,AW_SLOT_RGAUNTLET,AW_SLOT_LEFT,'
                      'AW_SLOT_RIGHT};', inv)
        # the player's through the blows' own route: the fight's sheet kept first and read again after
        self.assertLess(wear.index('AW_CombatEquipmentStore();'), wear.index('r=AW_InventoryGearWear(9,points);'))
        self.assertLess(wear.index('r=AW_InventoryGearWear(armour[i],points);'), wear.index('AW_CombatEquipmentChanged();'))
        self.assertIn('else for(i=0;i<9 && r<0;i++)', wear)   # the first piece there with a condition
        # another's while it fights: its sheet's weapon or shield, put away at 0 as a swing's break does
        self.assertIn('if(effect==AW_EFFECT_DISINTEGRATE_WEAPON){f->weapon=0;f->weapon_skill=AW_SK_H2H;}else f->shield=0;',
                      wear)
        self.assertIn('Con_Printf("Disintegrate: %lu condition points taken off worn gear, %lu pieces broken, %lu steps '
                      'found nothing to wear\\n",', c_body(host, 'void AW_MwscriptResistReport(void)'))

    def test_the_sounds_asked(self):
        # their records (Morrowind.esm MGEF 37 and 38, read 2026-12-23) name no CSND, BSND, HSND or ASND: the
        # Destruction school's sounds through the look table's first Destruction row (Fire Damage, whose record names
        # none either); the landing asks each effect's own hit by its number as it lands
        import prepare_magic as pm
        self.assertEqual(pm.phase_sound({'HSND': ''}, 'hit', 'destruction'), ('destruction hit', False))
        self.assertEqual(pm.phase_sound({'CSND': ''}, 'cast', 'destruction'), ('destruction cast', False))
        rows = dict(pm.EFFECTS)
        self.assertNotIn(37, rows.values())
        self.assertNotIn(38, rows.values())
        self.assertEqual(pm.EFFECTS[0], ('fire', 14))
        data = json.loads((ROOT / 'docs' / 'magic-parity.json').read_text(encoding='utf-8'))['rows']
        self.assertEqual({r['effect']: r['masters']['school'] for r in data if r['effect'] in (14, 37, 38)},
                         {14: 'Destruction', 37: 'Destruction', 38: 'Destruction'})
        land = c_body((ROOT / 'engine/aga/src/aw_mwhost.c').read_text(encoding='utf-8'), 'int AW_MwscriptLandFrom(')
        self.assertIn('if(AW_EffectsLandBy(a,e[i].effect,arg,mag,AW_CastDuration(&e[i],&m[i]),source,by)){\n'
                      '            k++;AW_MagicHitLook(on_player?NULL:target,e[i].effect,AW_CastDuration(&e[i],&m[i]));', land)


COMMAND_HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "aw_cast.h"
#include "aw_effects.h"
int main(void){
    static aw_actor_t a,b;
    /* the rule: effect, cast by an actor, on the player, on a person, magnitude, level */
    printf("%d %d %d %d %d %d %d %d\n",
           AW_CastCommandRule(119,1,0,1,10,10),AW_CastCommandRule(119,1,0,1,9.5f,10),AW_CastCommandRule(118,1,0,0,3,2),
           AW_CastCommandRule(118,1,0,1,50,1),AW_CastCommandRule(119,1,0,0,50,1),AW_CastCommandRule(119,0,0,1,50,1),
           AW_CastCommandRule(119,1,1,1,50,1),AW_CastCommandRule(118,0,1,0,50,1));
    memset(&a,0,sizeof(a));a.reference=0x42;memset(&b,0,sizeof(b));b.reference=0x43;
    AW_EffectsReset();
    AW_EffectsLandBy(&a,119,AW_EFFECT_NO_ARG,6,30,7,0x99);       /* below level 8 */
    AW_EffectsLandBy(&a,119,AW_EFFECT_NO_ARG,9,30,8,0x77);       /* reaches it */
    AW_EffectsLandBy(&a,119,AW_EFFECT_NO_ARG,20,30,9,0x55);      /* a later one, higher */
    AW_EffectsLandBy(&b,118,AW_EFFECT_NO_ARG,40,30,7,0x99);      /* another owner's */
    AW_EffectsLandBy(&a,118,AW_EFFECT_NO_ARG,40,30,7,0x99);      /* another kind on it */
    printf("by %x %x %x %x\n",(unsigned)AW_EffectsCommander(0x42,119,8),(unsigned)AW_EffectsCommander(0x42,119,10),
           (unsigned)AW_EffectsCommander(0x42,119,21),(unsigned)AW_EffectsCommander(0x43,119,1));
    AW_EffectsLand(&a,119,AW_EFFECT_NO_ARG,30,30,10);            /* no caster known: never a commander */
    printf("nocaster %x\n",(unsigned)AW_EffectsCommander(0x42,119,25));
    AW_EffectsTick(&a,31);                                         /* every one ended */
    printf("ended %x\n",(unsigned)AW_EffectsCommander(0x42,119,1));
    return 0;
}
'''


class CommandTests(unittest.TestCase):
    """SPELL-EFFECTS-57: Command Creature (118) and Command Humanoid (119). OpenMW 0.53 spelleffects.cpp 537-548 (not
    valid without a caster that is an actor, on the player, or on the wrong kind; a magnitude at least the target's level
    stacks an AiFollow of the caster), aifollow.cpp 65-78 (commanded: always following, no duration, cancels no other
    package, not active until the caster is near and in sight), aisequence.cpp stack 386-406 (combat stops), actors.cpp
    isCommanded and adjustCommandedActor 70-105 and removeMagicEffect 1007-1018 (the commanded follow goes once no
    Command of the actor's kind on it reaches its level)."""

    @unittest.skipUnless(NATIVE, 'the harness needs a Linux C compiler (the project containers)')
    def test_the_rule_and_who_commands(self):
        src = ROOT / 'engine/aga/src'
        tmp = Path(tempfile.mkdtemp(prefix='aw-magic-parity-command-'))
        try:
            (tmp / 'h.c').write_text(COMMAND_HARNESS, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wshadow', '-fsanitize=undefined,address',
                                    '-fno-sanitize-recover=all', '-I' + str(src), str(tmp / 'h.c'),
                                    str(src / 'aw_cast_rules.c'), str(src / 'aw_effects.c'), '-lm', '-o', str(tmp / 'h')],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], capture_output=True, text=True, check=True).stdout.splitlines()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        # holds at its level (not below); Creature on a creature; the wrong kind either way, no actor caster and the
        # player as the target are not valid
        self.assertEqual(out[0], '1 0 1 -1 -1 -1 -1 -1')
        # the first entry in the pool's order that reaches the level; another owner's and another kind's never count
        self.assertEqual(out[1], 'by 77 55 0 0')
        self.assertEqual(out[2:], ['nocaster 0', 'ended 0'])

    def test_the_landing_and_the_follow(self):
        src = ROOT / 'engine/aga/src'
        host = (src / 'aw_mwhost.c').read_text(encoding='utf-8')
        land = c_body(host, 'int AW_MwscriptLandFrom(')
        branch = land[land.index('if(e[i].effect==AW_EFFECT_COMMAND_CREATURE || e[i].effect==AW_EFFECT_COMMAND_HUMANOID){'):]
        branch = branch[:branch.index('\n            continue;\n        }\n') + 1]
        self.assertIn('int got=AW_CastCommandRule(e[i].effect,caster && !caster->free && (caster==sv_player || is_actor(caster)),'
                      '\n                                   on_player,a->kind==0,mag,a->level);', branch)
        self.assertIn('if(got<0){', branch)
        # it lands with its duration and its caster (the pool keeps who commands), its hit shows, then the follow
        self.assertLess(branch.index('AW_EffectsLandBy(a,e[i].effect,AW_EFFECT_NO_ARG,mag,AW_CastDuration(&e[i],&m[i]),'
                                     'source,by)'), branch.index('if(got>0 && AW_AmbientCommandStart(target,caster)){'))
        self.assertLess(branch.index('k++;AW_MagicHitLook(target,'), branch.index('AW_AmbientCommandStart(target,caster)'))
        self.assertIn('if(AW_CombatActorState(target)==1)AW_CombatActorEnd(target);', branch)
        # the Dispel's and every resistance's place: after the magnitude's roll, before the resistances
        self.assertLess(land.index('mag=m[i].flags&AW_MGEF_NO_MAGNITUDE?1:'), land.index(branch))
        self.assertLess(land.index(branch), land.index('if(AW_CastResistEffects(e[i].effect,&rs,&wk,&sh)){'))
        holder = c_body(host, 'static edict_t *command_holder(edict_t *e){')
        self.assertIn('c=AW_EffectsCommander(r,a->kind==0?AW_EFFECT_COMMAND_HUMANOID:AW_EFFECT_COMMAND_CREATURE,'
                      '(float)a->level);', holder)
        self.assertIn('aw_ambient_commander=command_holder;', host)
        tick = c_body(host, 'static void npc_effects_tick(float dt){')
        self.assertIn('if(commands_now){edict_t *by=command_holder(e);if(by)AW_AmbientCommandStart(e,by);}', tick)
        self.assertIn('Con_Printf("Command: %lu landed and held, %lu landed below the level, %lu not valid there; '
                      'followers: %lu started, "', c_body(host, 'void AW_MwscriptResistReport(void)'))

    def test_the_package_under_the_command_waits_and_goes_on(self):
        amb = (ROOT / 'engine/aga/src/aw_ambient.c').read_text(encoding='utf-8')
        start = c_body(amb, 'int AW_AmbientCommandStart(edict_t *e,edict_t *by) {')
        # no script's follow: the list stays and nothing ends (a script's AIFollow cancels both)
        self.assertNotIn('seq_cancel(', start)
        self.assertNotIn('package_end(', start)
        self.assertNotIn('AW_AmbientFollow(', start)
        self.assertIn('c->seq_n=s->seq_n;', start)
        self.assertIn('s->travel=3;s->ended=0;s->follow_num=c->by;s->follow_hours=0;', start)
        end = c_body(amb, 'static void command_end(command_t *c) {')
        self.assertLess(end.index('if(s && command_runs(s,c)){'), end.index('command_package(s,c);'))
        self.assertIn('minutes_now(&s->minutes);minutes_now(&s->follow_minutes);', end)
        check = c_body(amb, 'static void commands_check(void) {')
        self.assertIn('by=aw_ambient_commander?aw_ambient_commander(e):NULL;', check)
        self.assertIn('if(!by || NUM_FOR_EDICT(by)!=c->by)command_end(c);', check)
        self.assertIn('if(!c->lapsed && !command_runs(s,c)){c->lapsed=1;commands_lapsed++;}', check)
        self.assertIn('commands_check();', c_body(amb, 'static void scan(edict_t *p) {'))
        self.assertIn('commands_reset();', c_body(amb, 'static void reset_all(void) {'))
        # a save keeps the package under it; a door with the player keeps it commanded
        at = c_body(amb, 'static int package_at(int i,saved_pkg_t *k) {')
        self.assertIn('if(c && command_runs(s,c)){under=*s;command_package(&under,c);s=&under;}', at)
        self.assertIn('if(j<SLOTS || k->commanded)return 0;', at)
        self.assertIn('else if(k->commanded)ok=AW_AmbientCommandStart(e,t);', c_body(amb, 'static void apply_saved_packages(edict_t *p) {'))
        # its commander is never one it fights by its Fight: the player's followers (aggro)
        self.assertIn('if((s->travel==3 || s->travel==4 || s->travel==5) && sv_player && s->follow_num==NUM_FOR_EDICT(sv_player))'
                      'return;', c_body(amb, 'static void aggro(slot_t *s) {'))

    def test_the_sounds_asked(self):
        # their records (Morrowind.esm MGEF 118 and 119, read 2026-12-23) are of Conjuration and name no CSND, BSND,
        # HSND or ASND: the Conjuration school's sounds through the look table's first Conjuration row (Summon, whose
        # record names none either); the landing asks the effect's own hit by its number as it lands
        import prepare_magic as pm
        self.assertEqual(pm.phase_sound({'HSND': ''}, 'hit', 'conjuration'), ('conjuration hit', False))
        self.assertEqual(pm.phase_sound({'CSND': ''}, 'cast', 'conjuration'), ('conjuration cast', False))
        rows = dict(pm.EFFECTS)
        self.assertNotIn(118, rows.values())
        self.assertNotIn(119, rows.values())
        data = json.loads((ROOT / 'docs' / 'magic-parity.json').read_text(encoding='utf-8'))['rows']
        self.assertEqual({r['effect']: r['masters']['school'] for r in data if r['effect'] in (102, 118, 119)},
                         {102: 'Conjuration', 118: 'Conjuration', 119: 'Conjuration'})


AREA_BURST_HARNESS = r'''
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "quakedef.h"
#include "aw_cast.h"

/* the server's edicts: 0 the world, 1 the player, 2 to 4 and 6 and 7 actors, 5 an object (no record) */
#define N 8
edict_t *sv_player;
server_t sv;
int pr_edict_size;
static edict_t ents[N];
static const int actor[N]={0,0,1,1,1,0,1,1};
static const float at[N][3]={{0,0,0},{0,50,0},{0,0,0},{8,0,0},{40,0,0},{5,0,0},{0,70,0},{200,0,0}};
static aw_actor_t rec[N];
static eval_t ref_value;
static int index_of(const edict_t *e){return e?(int)(e-ents):-1;}
eval_t *GetEdictFieldValue(edict_t *ed,char *field){int i=index_of(ed);(void)field;return i>=0 && i<N && actor[i]?&ref_value:NULL;}
vec_t Length(vec3_t v){return (vec_t)sqrt(v[0]*v[0]+v[1]*v[1]+v[2]*v[2]);}
/* row 1: Frost Damage 10 ft, Poison 2 ft, Fire Damage no area, all on Touch; row 2: Shock Damage 5 ft on Target;
 * row 3: Fire Damage on Touch with no area */
int AW_ActorSpellEffects(int spell,aw_spell_effect_t *out,int max){
    int n=0;
    memset(out,0,sizeof(*out)*(size_t)max);
    if(spell==1){
        out[0].effect=16;out[0].range=AW_RANGE_TOUCH;out[0].area=10;
        out[1].effect=27;out[1].range=AW_RANGE_TOUCH;out[1].area=2;
        out[2].effect=14;out[2].range=AW_RANGE_TOUCH;n=3;
    }
    if(spell==2){out[0].effect=15;out[0].range=AW_RANGE_TARGET;out[0].area=5;n=1;}
    if(spell==3){out[0].effect=14;out[0].range=AW_RANGE_TOUCH;n=1;}
    return n;
}
int AW_ActorMagicEffect(int index,aw_mgef_t *out){memset(out,0,sizeof(*out));(void)index;return 1;}
aw_actor_t *AW_MwscriptActorOf(edict_t *e,int *row){int i=index_of(e);if(row)*row=-1;return i>1 && i<N && actor[i]?&rec[i]:NULL;}
/* every landing: by whom, on whom (NULL the player), its range, source and cost, which effects */
int AW_MwscriptLandFrom(edict_t *caster,edict_t *target,const aw_spell_effect_t *e,const aw_mgef_t *m,int n,int range,
                        int source,int cost){
    int i,k=0;(void)m;
    printf("land by %d on %s",index_of(caster),target?"":"player");
    if(target)printf("%d",index_of(target));
    printf(" range %d source %d cost %d:",range,source,cost);
    for(i=0;i<n;i++)if(e[i].range==range){printf(" %d",e[i].effect);k++;}
    printf("\n");
    return k;
}
int AW_MwscriptLand(edict_t *target,const aw_spell_effect_t *e,const aw_mgef_t *m,int n,int range,int source){
    return AW_MwscriptLandFrom(NULL,target,e,m,n,range,source,-1);
}
int AW_MagicAreaLook(const float where[3],int mgef,float feet){
    printf("look %d %g at %g %g %g\n",mgef,feet,where[0],where[1],where[2]);return 1;
}
int main(void){
    int i;
    pr_edict_size=(int)sizeof(edict_t);sv.edicts=ents;sv.num_edicts=N;sv_player=&ents[1];
    for(i=0;i<N;i++){ents[i].v.origin[0]=at[i][0];ents[i].v.origin[1]=at[i][1];ents[i].v.origin[2]=at[i][2];}
    printf("-- a trap's Touch on actor 2\n");AW_CastOn(NULL,&ents[2],1);
    printf("-- actor 3's Touch on actor 2\n");AW_CastOn(&ents[3],&ents[2],1);
    printf("-- a Target at once on the player\n");AW_CastOn(NULL,NULL,2);
    printf("-- no area\n");AW_CastOn(NULL,&ents[2],3);
    ents[4].free=1;
    printf("-- actor 4 gone\n");AW_CastOn(NULL,&ents[2],1);
    printf("-- end\n");
    return 0;
}
'''


class AreaBurstTests(unittest.TestCase):
    """MAGIC-STRIKE-TOUCH-AREA-NO-BURST-76 (SPELL-EFFECTS-57): a landing's area effects burst around the one it reached.
    OpenMW 0.53 spellcasting.cpp inflict 202-203 and explodeSpell 41-125: each effect of the range with an area shows its
    area look and sound at the hit and lands on every actor within its own area, the caster and the one struck left
    out, an actor reached by several getting them together; CastSpell::cast(item) 299-310 for a strike (Touch and
    Target at once) and a round (every range on the one struck)."""

    @unittest.skipUnless(NATIVE, 'the harness needs a Linux C compiler (the project containers)')
    def test_the_burst_reaches_the_others_in_each_effects_area(self):
        import test_aga_native_source as native
        src = ROOT / 'engine/aga/src'
        tmp = Path(tempfile.mkdtemp(prefix='aw-magic-parity-burst-'))
        try:
            native.tree_project_version().generate_native(ROOT / 'VERSION', tmp)
            (tmp / 'h.c').write_text(AREA_BURST_HARNESS, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                                    '-include', str(ROOT / 'tests/aga_test_files.h'), '-I' + str(tmp), '-I' + str(src),
                                    str(tmp / 'h.c'), str(src / 'aw_cast.c'), str(ROOT / 'tests/aga_hook_stubs.c'),
                                    str(src / 'aw_format.c'), '-lm', '-o', str(tmp / 'h')],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], cwd=tmp, capture_output=True, text=True, check=True,
                                 timeout=60).stdout.splitlines()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        part = lambda title: out[out.index('-- ' + title) + 1:next(i for i in range(out.index('-- ' + title) + 1, len(out))
                                                                   if out[i].startswith('-- '))]
        # 10 ft is 53.3 map units, 2 ft 10.7: actor 3 (8 away) gets both, actor 4 (40) and the player (50) the Frost only,
        # actor 6 (70), actor 7 (200) and the object 5 nothing; actor 2 itself was struck already
        self.assertEqual(part('a trap\'s Touch on actor 2'), [
            'land by -1 on 2 range 1 source 1 cost -1: 16 27 14',
            'look 16 10 at 0 0 0', 'look 27 2 at 0 0 0',
            'land by -1 on player range 1 source 1 cost -1: 16',
            'land by -1 on 3 range 1 source 1 cost -1: 16 27',
            'land by -1 on 4 range 1 source 1 cost -1: 16'])
        # the caster is never one it reaches
        self.assertEqual(part('actor 3\'s Touch on actor 2'), [
            'land by 3 on 2 range 1 source 1 cost -1: 16 27 14',
            'look 16 10 at 0 0 0', 'look 27 2 at 0 0 0',
            'land by 3 on player range 1 source 1 cost -1: 16',
            'land by 3 on 4 range 1 source 1 cost -1: 16'])
        # around the player struck (0 50 0, 5 ft is 26.7): actor 6 (20 away); the player is not reached again
        self.assertEqual(part('a Target at once on the player'), [
            'land by -1 on player range 2 source 2 cost -1: 15',
            'look 15 5 at 0 50 0',
            'land by -1 on 6 range 2 source 2 cost -1: 15'])
        # no area: the landing alone, no look
        self.assertEqual(part('no area'), ['land by -1 on 2 range 1 source 3 cost -1: 14'])
        self.assertEqual(part('actor 4 gone'), [
            'land by -1 on 2 range 1 source 1 cost -1: 16 27 14',
            'look 16 10 at 0 0 0', 'look 27 2 at 0 0 0',
            'land by -1 on player range 1 source 1 cost -1: 16',
            'land by -1 on 3 range 1 source 1 cost -1: 16 27'])

    def test_every_landing_at_the_hit_bursts(self):
        cast = (ROOT / 'engine/aga/src/aw_cast.c').read_text(encoding='utf-8')
        touch = c_body(cast, 'static void touch_effects(')
        self.assertLess(touch.index('AW_MwscriptLandFrom(sv_player,t,e,m,n,AW_RANGE_TOUCH,source,cost)'),
                        touch.index('burst(sv_player,t,at,e,m,n,AW_RANGE_TOUCH,source,cost);'))
        item = c_body(cast, 'static int item_cast(')
        self.assertIn('burst(sv_player,target,at,mg->e,mg->m,mg->n,AW_RANGE_TOUCH,src,use_cost);', item)
        self.assertIn('burst(sv_player,target,at,mg->e,mg->m,mg->n,AW_RANGE_TARGET,src,use_cost);', item)
        strike = c_body(cast, 'static void strike_enchant(')
        for rng in ('TOUCH', 'TARGET'):
            self.assertLess(strike.index('AW_MwscriptLandFrom(attacker,victim,mg.e,mg.m,mg.n,AW_RANGE_%s,k,cost);' % rng),
                            strike.index('burst(attacker,victim,at,mg.e,mg.m,mg.n,AW_RANGE_%s,k,cost);' % rng))
        shot = c_body(cast, 'static void shot_enchant(')
        self.assertIn('if(AW_MwscriptLandFrom(shooter,on,mg.e,mg.m,mg.n,k,src,cost)>0)landed++;\n'
                      '            burst(shooter,victim,at,mg.e,mg.m,mg.n,k,src,cost);', shot)
        self.assertIn('burst(caster,t,at,e,m,n,AW_RANGE_TOUCH,row,-1);', c_body(cast, 'int AW_CastActorRelease('))
        self.assertIn('burst(NULL,t,at,e,m,n,AW_RANGE_TOUCH,row,-1);', c_body(cast, 'int AW_CastScripted('))
        self.assertIn('burst(caster,t,at,e,m,n,AW_RANGE_TOUCH,src,cost);', c_body(cast, 'static int npc_item_cast('))
        # a bolt bursts where it lands (area_land), so a bolt's Target is never burst twice
        self.assertNotIn('burst(', c_body(cast, 'static void bolts_frame('))
        self.assertNotIn('burst(', c_body(cast, 'static void launch_effects('))

    def test_the_area_look_and_its_sound(self):
        # the look plays as a landing with an area: the landing's frame plays the area sound (the effect's ASND, else its
        # school's: Morrowind.esm Frost Damage names 'frost area', Poison and Fire Damage none, read 2026-12-23)
        magic = (ROOT / 'engine/aga/src/aw_magic.c').read_text(encoding='utf-8')
        look = c_body(magic, 'int AW_MagicAreaLook(const float at[3],int mgef,float feet) {')
        self.assertIn('c->used=1;c->fx=fx;c->mode=MODE_HIT;c->start=c->land=cl.time;c->shape=-1;c->begun=1;c->landed=1;'
                      'c->area=feet;', look)
        self.assertNotIn('hit_actor=1', look)
        self.assertIn('if(c->mode==MODE_TARGET || c->area>0)sound_at(c->fx,AW_MAGIC_AREA,c->where);', magic)
        import prepare_magic as pm
        self.assertEqual(pm.phase_sound({'ASND': 'frost area'}, 'area', 'destruction'), ('frost area', True))
        self.assertEqual(pm.phase_sound({'ASND': ''}, 'area', 'destruction'), ('destruction area', False))


class VampirismTests(unittest.TestCase):
    """SPELL-EFFECTS-57: Vampirism (133) marks a vampire while its magnitude is on someone. OpenMW 0.53
    mechanicsmanagerimp.cpp canCommitCrimeAgainst 1567 (a vampire is no crime's victim), filter.cpp 644-651 (PcVampire),
    spellpriority.cpp rateEffect 243 (never cast by a fighter); the resistance of a disease (Resist and Weakness to
    Common Disease). The native case is tests/aga_crime_glue_test.c (f2), run by tests/test_crime.py."""

    def test_a_vampire_is_no_crimes_victim(self):
        src = ROOT / 'engine/aga/src'
        crime = (src / 'aw_crime.c').read_text(encoding='utf-8')
        can = c_body(crime, 'int AW_CrimeCanCommit(edict_t *victim){')
        self.assertIn('aw_crime_vampire && aw_crime_vampire(victim));', can)
        self.assertIn('int (*aw_crime_vampire)(struct edict_s *e);', crime)
        host = (src / 'aw_mwhost.c').read_text(encoding='utf-8')
        self.assertIn('static int crime_vampire(edict_t *e){return effect_magnitude_of(e,133)>0;}', host)
        self.assertIn('aw_crime_vampire=crime_vampire;', host)
        rules = (src / 'aw_crime_rules.c').read_text(encoding='utf-8')
        self.assertIn('return npc && !aggressive && !engaged && !pursuing && !werewolf && !vampire;', rules)

    def test_what_reads_it_already(self):
        # guards: the dialogue's PcVampire reads it among the player's effects and always-active spells, a fighter never
        # casts it, Resist and Weakness to Common Disease work on it
        src = ROOT / 'engine/aga/src'
        host = (src / 'aw_mwhost.c').read_text(encoding='utf-8')
        self.assertIn('if(fn==58 || fn==60){*out=player_has_effect(fn==58?132:133);return 1;}', host)
        rules = (src / 'aw_cast_rules.c').read_text(encoding='utf-8')
        self.assertIn('else if(effect==133){r=94;w=32;}', rules)
        useless = c_body(rules, 'static int ai_useless(int e){')
        self.assertIn(',133,', useless)

    def test_the_sounds_asked(self):
        # Morrowind.esm MGEF 133 (read 2026-12-23): Destruction, no CSND, BSND, HSND or ASND: its school's sounds
        import prepare_magic as pm
        self.assertEqual(pm.phase_sound({'HSND': ''}, 'hit', 'destruction'), ('destruction hit', False))
        data = json.loads((ROOT / 'docs' / 'magic-parity.json').read_text(encoding='utf-8'))['rows']
        self.assertEqual([r['masters']['school'] for r in data if r['effect'] == 133], ['Destruction'])


DISPEL_HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "aw_effects.h"
static const int *rolls;static int drawn;
static int roll(void){return rolls[drawn++];}
static int plain(int source){return source!=9;}   /* row 9: a power, the rest plain spells */
int main(void){
    static aw_actor_t p;static const int r[]={49,50,10,0,99};int n,self;
    memset(&p,0,sizeof(p));p.reference=0x42;
    AW_EffectsReset();
    AW_EffectsLand(&p,79,0,10,60,3);AW_EffectsLand(&p,41,AW_EFFECT_NO_ARG,5,60,3);   /* spell 3: Fortify Strength, Light */
    AW_EffectsLand(&p,8,AW_EFFECT_NO_ARG,20,60,4);                                    /* spell 4: Feather */
    AW_EffectsLand(&p,3,AW_EFFECT_NO_ARG,10,60,9);                                    /* power 9: Shield */
    AW_EffectsLand(&p,79,0,5,60,AW_EFFECT_SOURCE_ITEM);                               /* a potion's Fortify Strength */
    AW_EffectsLand(&p,79,2,7,AW_EFFECT_CONSTANT,AW_EFFECT_SOURCE_CONSTANT+1);         /* a worn ring's Fortify Willpower */
    printf("before %d str %d wil %d\n",AW_EffectsCountOn(0x42),p.attr_mod[0],p.attr_mod[2]);
    rolls=r;drawn=0;n=AW_EffectsDispel(&p,50,-1,roll,plain,&self);
    printf("dispel50 %d rolls %d self %d left %d str %d wil %d feather %.0f light %.0f shield %.0f\n",n,drawn,self,
           AW_EffectsCountOn(0x42),p.attr_mod[0],p.attr_mod[2],AW_EffectsMagnitude(0x42,8,AW_EFFECT_NO_ARG),
           AW_EffectsMagnitude(0x42,41,AW_EFFECT_NO_ARG),AW_EffectsMagnitude(0x42,3,AW_EFFECT_NO_ARG));
    rolls=r+2;drawn=0;n=AW_EffectsDispel(&p,50,7,roll,plain,&self);
    printf("own %d rolls %d self %d left %d\n",n,drawn,self,AW_EffectsCountOn(0x42));
    drawn=0;n=AW_EffectsDispel(&p,0,7,roll,plain,&self);
    printf("zero %d rolls %d self %d\n",n,drawn,self);
    drawn=0;n=AW_EffectsDispel(&p,100,AW_EFFECT_SOURCE_ITEM,roll,plain,&self);
    printf("item %d rolls %d self %d left %d\n",n,drawn,self,AW_EffectsCountOn(0x42));
    AW_EffectsLand(&p,41,AW_EFFECT_NO_ARG,5,60,5);
    rolls=r+4;drawn=0;n=AW_EffectsDispel(&p,50,5,roll,plain,&self);
    printf("kept %d rolls %d self %d left %d\n",n,drawn,self,AW_EffectsCountOn(0x42));
    return 0;
}
'''


class DispelTests(unittest.TestCase):
    """MAGIC-DISPEL-NO-EFFECT-72: OpenMW 0.53 spelleffects.cpp 460-475 (Dispel purges each temporary active spell whose
    spell is of the plain kind, ST_Spell, when roll0to99 is below its magnitude: one roll a spell, the kind first),
    activespells.cpp purge 556-565 and initParams 471-481 (a cast spell is on the list before its effects act, so a
    Dispel rolls its own spell too, last; updateActiveSpell 415-417 stops a spell taken away)."""

    @unittest.skipUnless(NATIVE, 'the harness needs a Linux C compiler (the project containers)')
    def test_whole_spells_of_the_plain_kind_each_rolled_once(self):
        src = ROOT / 'engine/aga/src'
        tmp = Path(tempfile.mkdtemp(prefix='aw-magic-parity-dispel-'))
        try:
            (tmp / 'h.c').write_text(DISPEL_HARNESS, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wshadow', '-fsanitize=undefined,address',
                                    '-fno-sanitize-recover=all', '-I' + str(src), str(tmp / 'h.c'),
                                    str(src / 'aw_effects.c'), '-o', str(tmp / 'h')], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], capture_output=True, text=True, check=True).stdout.splitlines()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        # six entries: spell 3's two, spell 4's, power 9's, a potion's, a worn ring's; Strength 10 + 5, Willpower 7
        self.assertEqual(out[0], 'before 6 str 15 wil 7')
        # Dispel 50: spell 3 rolls 49 and goes whole (its Fortify undone, its Light gone); spell 4 rolls 50 and stays
        # (below, not at); the power is not of the plain kind and draws no roll; the potion and the ring are no spells
        self.assertEqual(out[1], 'dispel50 2 rolls 2 self 0 left 4 str 5 wil 7 feather 20 light 0 shield 10')
        # its own spell 7, none of whose effects landed yet: rolled last (10 takes spell 4, 0 takes spell 7 itself)
        self.assertEqual(out[2], 'own 1 rolls 2 self 1 left 3')
        # a magnitude of 0 takes nothing and draws nothing; a Dispel from a scroll (an item's) has no spell of its own
        self.assertEqual(out[3:5], ['zero 0 rolls 0 self 0', 'item 0 rolls 0 self 0 left 3'])
        # its own spell met already in the pool: the one roll decides both (99 keeps it)
        self.assertEqual(out[5], 'kept 0 rolls 1 self 0 left 4')

    def test_the_landing_carries_it_out_and_stops_a_spell_it_took_away(self):
        host = (ROOT / 'engine/aga/src/aw_mwhost.c').read_text(encoding='utf-8')
        land = c_body(host, 'int AW_MwscriptLandFrom(')
        self.assertIn('int self_gone=0,gone=AW_EffectsDispel(a,mag,source,absorb_roll,plain_spell,&self_gone);', land)
        self.assertIn('if(self_gone)break;', land)
        # after the Spell Absorption (it may be absorbed first), before any resistance roll
        self.assertLess(land.index('AW_CastProtection('), land.index('AW_EffectsDispel('))
        self.assertLess(land.index('AW_EffectsDispel('), land.index('AW_CastResistEffects('))
        self.assertIn('static int plain_spell(int source){int type=-1;return AW_ActorSpellInfo(source,&type,NULL,0,NULL) && '
                      'type==AW_SPELL_TYPE_SPELL;}', host)


DAMAGE_STEP_HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "aw_effects.h"
static aw_actor_t a;
/* SECONDS of frames at FPS a second on the record, as the game clock steps it */
static void frames(float seconds,float fps){int i,n=(int)(seconds*fps+0.5f);for(i=0;i<n;i++)AW_EffectsTick(&a,1.0f/fps);}
static int attr(int i){int v=a.attr_base[i]+a.attr_mod[i];return v<0?0:v;}     /* as AW_ActorStat reads it */
static int skill(int i){int v=a.skill_base[i]+a.skill_mod[i];return v<0?0:v;}
int main(void){
    memset(&a,0,sizeof(a));a.reference=7;
    a.attr_base[0]=150;a.attr_base[2]=43;a.attr_base[7]=40;a.skill_base[10]=30;a.dyn_base[0]=a.dyn_cur[0]=61;
    AW_EffectsReset();
    AW_EffectsLand(&a,22,2,3,5,AW_EFFECT_NO_SOURCE);   /* Damage Willpower 3 for 5 s */
    frames(2.1f,30);printf("willpower %d",attr(2));frames(3.9f,30);printf(" %d\n",attr(2));
    AW_EffectsLand(&a,22,0,10,10,AW_EFFECT_NO_SOURCE);   /* Damage Strength 10 for 10 s: a third a frame, 300 frames */
    frames(10.5f,30);printf("strength %d\n",attr(0));
    AW_EffectsLand(&a,26,10,2,4,AW_EFFECT_NO_SOURCE);   /* Damage Skill 2 for 4 s, at 50 frames a second and at 12 */
    frames(4.5f,50);printf("skill %d",skill(10));
    a.skill_mod[10]=0;AW_EffectsLand(&a,26,10,2,4,AW_EFFECT_NO_SOURCE);frames(4.5f,12);printf(" %d\n",skill(10));
    AW_EffectsLand(&a,22,7,10,10,AW_EFFECT_NO_SOURCE);   /* Damage Luck 10 for 10 s on its 40 */
    frames(10.5f,30);printf("luck %d mod %d",attr(7),a.attr_mod[7]);
    AW_EffectsLand(&a,74,7,10,0,AW_EFFECT_NO_SOURCE);   /* Restore Attribute 10 at once */
    printf(" restored %d",attr(7));
    AW_EffectsLand(&a,74,7,2,5,AW_EFFECT_NO_SOURCE);   /* Restore Attribute 2 for 5 s */
    frames(5.5f,30);printf(" then %d\n",attr(7));
    AW_EffectsLand(&a,23,AW_EFFECT_NO_ARG,5,2,AW_EFFECT_NO_SOURCE);   /* control: Damage Health 5 for 2 s */
    frames(2.5f,30);printf("health %.1f left %d\n",(double)a.dyn_cur[0],AW_EffectsCount());
    return 0;
}
'''


class DamageStepTests(unittest.TestCase):
    """MAGIC-DAMAGE-ATTRIBUTE-SHORT-74: an effect that acts each second takes its magnitude x the frame's seconds every
    frame (OpenMW 0.53 spelleffects.cpp 1359-1371); on an attribute or a skill, a whole number on the record, the parts
    of a point build up on the effect and its whole points act (before, each frame's part was rounded on its own, so a
    Damage Attribute under 15 a second at 30 frames a second took nothing: the v0.0.74-dev6 partner kept most of its
    Willpower, Luck and Intelligence under the Black scrolls). A Damage Attribute or Skill takes at most what the value
    has (damageAttribute 87-96, damageSkill 116-123), so a Restore after it raises the value at once.
    AMIWIND_RUNTIME_SOURCE selects another engine tree: against the engine before the change every line but the health
    fails."""

    @unittest.skipUnless(NATIVE, 'the harness needs a Linux C compiler (the project containers)')
    def test_every_point_of_a_damage_attribute_is_taken_whatever_the_frame_rate(self):
        src = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga'))) / 'src'
        tmp = Path(tempfile.mkdtemp(prefix='aw-magic-parity-damage-'))
        try:
            (tmp / 'h.c').write_text(DAMAGE_STEP_HARNESS, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wshadow', '-fsanitize=undefined,address',
                                    '-fno-sanitize-recover=all', '-I' + str(src), str(tmp / 'h.c'),
                                    str(src / 'aw_effects.c'), '-o', str(tmp / 'h')], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], capture_output=True, text=True, check=True).stdout.splitlines()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        # Willpower 43 under 3 a second for 5 s: 6 taken after 2.1 s, 15 after its end
        self.assertEqual(out[0], 'willpower 37 28')
        # Strength 150 under 10 a second for 10 s: all 100 (300 frames of a third, the last part rounded)
        self.assertEqual(out[1], 'strength 50')
        # a skill of 30 under 2 a second for 4 s: 8 at 50 frames a second and at 12
        self.assertEqual(out[2], 'skill 22 22')
        # Luck 40 under 10 a second for 10 s: 0, and only its 40 taken; 10 back at once, then 2 a second for 5 s
        self.assertEqual(out[3], 'luck 0 mod -40 restored 10 then 20')
        # a health takes its fraction every frame, as before
        self.assertEqual(out[4], 'health 51.0 left 0')


class ElementalShieldTests(unittest.TestCase):
    """COMBAT-ELEMENTAL-SHIELD-NO-RETURN-DAMAGE-69: OpenMW 0.53 combat.cpp applyElementalShields 352-413, called by npc.cpp
    and creature.cpp hit on every blow past the hit chance (before the block) and by projectileHit 295-297 on a shot that
    hits. The loss itself is tests/aga_combat_rules_test.c "elemental shields return ok"; here, where the engine asks."""

    def test_every_blow_and_shot_that_lands_returns_the_shields(self):
        combat = (ROOT / 'engine/aga/src/aw_combat.c').read_text(encoding='utf-8')
        # an NPC's blow on the player, an NPC's on an NPC, the player's on an NPC: a hit or a block, never a miss
        self.assertIn('if(out.outcome!=AW_HIT_MISS)elemental_shields(s->e,&s->f,p);', c_body(combat, 'static void npc_strike('))
        self.assertIn('if(out.outcome!=AW_HIT_MISS)elemental_shields(s->e,&s->f,v->e);',
                      c_body(combat, 'static void npc_strike_actor('))
        self.assertIn('if(out.outcome!=AW_HIT_MISS)elemental_shields(p,&you,t);', c_body(combat, 'static void player_strike('))
        # every shot, the player's and an actor's, at the player, an actor or a passer-by
        self.assertIn('if(out->outcome!=AW_HIT_MISS)elemental_shields(ae,a,ve);', c_body(combat, 'static void shot_swing('))
        shields = c_body(combat, 'static void elemental_shields(edict_t *ae,const aw_fighter_t *a,edict_t *ve) {')
        # Fire, Lightning and Frost Shield return Fire, Shock and Frost Damage, in that order
        self.assertIn('shields[3]={4,5,6},elements[3]={14,15,16}', shields)
        # the attacker's resistance with its own shield of the element, less its weakness (getEffectResistanceAttribute)
        self.assertIn('AW_CastResistEffects(elements[i],&r,&w,&sh)', shields)
        self.assertIn('res+=aw_combat_effect_magnitude(ae,sh);', shields)
        self.assertIn('res-=aw_combat_effect_magnitude(ae,w);', shields)
        # the masters' fElementalShieldMult, the difficulty with the two swapped, none on the player in god mode
        self.assertIn('#define ELEMENTAL_SHIELD_MULT 0.1f', combat)
        self.assertIn('AW_CombatDifficultyFactor((int)difficulty_cvar.value,DIFFICULTY_MULT,ve==p,attacker_player)', shields)
        self.assertIn('if(attacker_player && (AW_VanishFlags(ae)&FL_GODMODE))return;', shields)
        self.assertIn('AW_CombatHurtPlayer(loss,"an elemental shield")', shields)
        self.assertIn('AW_CombatSpellHit(ae,s->f.health-loss,0);', shields)


class SwiftSwimTests(unittest.TestCase):
    """MAGIC-SWIFT-SWIM-NO-EFFECT-72: OpenMW 0.53 mwclass/actor.hpp getSwimSpeedImpl: the swim speed is the speed on foot
    x (1 + 0.01 x Swift Swim) x (fSwimRunBase + 0.01 x Athletics x fSwimRunAthleticsMult). The numbers are
    tests/aga_move_rules_test.c's (Swift Swim 100 doubles it); here, that the player's swim reads his Swift Swim."""

    def test_the_players_swim_reads_his_swift_swim(self):
        move = (ROOT / 'engine/aga/src/aw_move.c').read_text(encoding='utf-8')
        inputs = c_body(move, 'void AW_MovePlayerInputs(aw_move_inputs_t *in) {')
        # his active effects and the always-active spells of his list, as Levitate, Jump and Slowfall
        self.assertIn('in->swift_swim=player_effect(p,AW_EFFECT_SWIFT_SWIM);', inputs)
        # the swim takes those inputs and asks the swim speed of the rules
        water = c_body(move, 'static int water(float forwardmove,float sidemove,float upmove,float *wishspeed) {')
        self.assertIn('AW_MovePlayerInputs(&in);in.swimming=1;', water)
        self.assertIn('AW_MoveCurrentSpeed(&settings,&in,', water)
        rules = (ROOT / 'engine/aga/src/aw_move_rules.c').read_text(encoding='utf-8')
        self.assertIn('return base*(1+.01f*in->swift_swim)*(s->fSwimRunBase+.01f*in->athletics*s->fSwimRunAthleticsMult);',
                      rules)
        self.assertIn('if(in->swimming)return AW_MoveSwimSpeed(s,in);', rules)


DISEASE_HARNESS = r'''
#include <stdio.h>
#include "aw_cast.h"
int main(void){
    static const int kinds[6][2]={{3,0},{2,0},{3,1},{0,1},{1,0},{0,0}};
    int i,r,w,k;
    for(i=0;i<6;i++){r=w=-2;k=AW_CastDiseaseEffects(kinds[i][0],kinds[i][1],&r,&w);printf("%d %d %d ",k,r,w);}
    printf("\n%d %d %d %d %d %d %d\n",AW_CastDiseaseThreshold(2.5f,0,0),AW_CastDiseaseThreshold(2.5f,100,0),
           AW_CastDiseaseThreshold(2.5f,50,0),AW_CastDiseaseThreshold(2.5f,0,100),AW_CastDiseaseThreshold(2.5f,150,0),
           AW_CastDiseaseThreshold(2.5f,30,10),AW_CastDiseaseThreshold(2.5f,33,0));
    printf("%.1f\n",(double)AW_DISEASE_XFER_CHANCE);
    return 0;
}
'''


class DiseaseContactTests(unittest.TestCase):
    """COMBAT-BLOW-PASSES-NO-DISEASE-69: OpenMW 0.53 mwmechanics/disease.hpp diseaseContact 26-86, called by npc.cpp hit
    673 and creature.cpp hit 347 after the block, before the damage, on the one struck. The player is never a carrier
    (28). For each spell of the carrier the victim lacks: a spell with the Corprus effect meets Resist and Weakness to
    Corprus Disease (96, 34), else a common disease (ST_Disease 3) Common (94, 32), a blight (ST_Blight 2) Blight
    (95, 33), any other none; x = (int)(fDiseaseXferChance x 100 x (1 - 0.01 x (resist - weakness))); it passes on when
    rollDice(10000) < x, joins the victim's spells and the player reads sMagicContractDisease (Morrowind.esm: 2.5 and
    "You have contracted %s")."""

    @unittest.skipUnless(NATIVE, 'the harness needs a Linux C compiler (the project containers)')
    def test_the_kinds_and_the_threshold_by_openmw_numbers(self):
        src = ROOT / 'engine/aga/src'
        tmp = Path(tempfile.mkdtemp(prefix='aw-magic-parity-disease-'))
        try:
            (tmp / 'h.c').write_text(DISEASE_HARNESS, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wshadow', '-fsanitize=undefined,address',
                                    '-fno-sanitize-recover=all', '-I' + str(src), str(tmp / 'h.c'),
                                    str(src / 'aw_cast_rules.c'), str(src / 'aw_effects.c'), '-lm', '-o', str(tmp / 'h')],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], capture_output=True, text=True, check=True).stdout.splitlines()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        # common, blight, a common disease with the Corprus effect (Corprus first), a castable spell with it, an
        # ability and a castable spell without it (never passed on)
        self.assertEqual(out[0].split(), ['1', '94', '32', '1', '95', '33', '1', '96', '34', '1', '96', '34',
                                          '0', '-1', '-1', '0', '-1', '-1'])
        # 2.5 x 100 = 250 of 10000 with neither; a full resistance 0; half 125; a weakness of 100 doubles it; a
        # resistance over 100 below 0 (never); 30 against 10 is 200; 33 gives 167.5, cut toward zero to 167
        self.assertEqual(out[1], '250 0 125 500 -125 200 167')
        self.assertEqual(out[2], '2.5')

    def test_every_blow_past_the_hit_chance_makes_a_contact(self):
        combat = (ROOT / 'engine/aga/src/aw_combat.c').read_text(encoding='utf-8')
        # an NPC's or a creature's blow on the player and on an actor: a hit or a block, never a miss
        self.assertIn('if(out.outcome!=AW_HIT_MISS && aw_combat_disease_contact){disease_contacts++;'
                      'aw_combat_disease_contact(p,s->e);}', c_body(combat, 'static void npc_strike('))
        self.assertIn('if(out.outcome!=AW_HIT_MISS && aw_combat_disease_contact){disease_contacts++;'
                      'aw_combat_disease_contact(v->e,s->e);}', c_body(combat, 'static void npc_strike_actor('))
        # the player is never a carrier; a shot passes none (combat.cpp projectileHit has no contact)
        self.assertNotIn('aw_combat_disease_contact', c_body(combat, 'static void player_strike('))
        self.assertNotIn('aw_combat_disease_contact', c_body(combat, 'static void shot_swing('))
        self.assertNotIn('aw_combat_disease_contact', (ROOT / 'engine/aga/src/aw_combat.h').read_text(encoding='utf-8'))

    def test_the_host_rolls_each_disease_the_victim_lacks(self):
        host = (ROOT / 'engine/aga/src/aw_mwhost.c').read_text(encoding='utf-8')
        contact = c_body(host, 'static void disease_contact(edict_t *victim,edict_t *carrier){')
        self.assertIn('carrier==sv_player', contact)
        self.assertIn('if(AW_ActorHasSpell(v,spell))continue;', contact)
        self.assertIn('AW_LevelupGameValue("fDiseaseXferChance",&disease_xfer))disease_xfer=AW_DISEASE_XFER_CHANCE;', contact)
        self.assertIn('x=AW_CastDiseaseThreshold(disease_xfer,effect_magnitude_of(victim,disease_kept[k].resist[i]),', contact)
        self.assertIn('if(AW_Roll(10000)>=x || !AW_SpellStoreAdd(v,spell))continue;', contact)
        self.assertIn('AW_LevelupGameText("sMagicContractDisease",form,sizeof(form))', contact)
        self.assertIn('"You have contracted %s"', contact)
        self.assertLess(contact.index('player_store(v);'), contact.index('AW_MsgBoxShow(line,NULL,0);'))
        # the carrier's diseases: the Corprus effect before the spell's type, kept with what they depend on
        kept = c_body(host, 'static int carrier_diseases(const aw_actor_t *c,uint32_t ref){')
        self.assertLess(kept.index('fx[j].effect==AW_EFFECT_CORPRUS'), kept.index('AW_CastDiseaseEffects(type,corprus,&r,&w)'))
        self.assertIn('disease_kept[i].epoch==epoch && disease_kept[i].print==print', kept)
        self.assertIn('aw_combat_disease_contact=disease_contact;', host)


class ParalyzeTests(unittest.TestCase):
    """MAGIC-PARALYZE-DOES-NOT-HOLD-72: OpenMW 0.53 creaturestats.cpp isParalyzed (a Paralyze magnitude above 0, never
    the player in god mode); actors.cpp 1719 skipAnim (no movement and no weapon or spell state change); worldimp.cpp
    2083 isFlying and physicssystem.cpp 673 (no flight, gravity only); player.cpp 195 (no activation); the original's
    page: no casting and no enchanted item or scroll while paralysed. The behaviour is in the native fixtures
    (tests/aga_combat_test.c the input lock, tests/aga_jump_test.c the fall and the held walk, tests/aga_interact_test.c
    the use key); here, the wiring between them and the scroll's refusal."""

    def test_the_lock_the_keys_meet_holds_a_paralysed_player(self):
        combat = (ROOT / 'engine/aga/src/aw_combat.c').read_text(encoding='utf-8')
        held = c_body(combat, 'int AW_CombatPlayerParalyzed(void) {')
        self.assertIn('(AW_VanishFlags(p)&FL_GODMODE)', held)
        self.assertIn('return aw_combat_effect_magnitude(p,AW_EFFECT_PARALYZE)>0;', held)
        self.assertIn('static int input_locked(void) {return player_locked() || AW_CombatPlayerParalyzed();}', combat)
        self.assertIn('aw_combat_input_locked=input_locked;', combat)
        self.assertNotIn('AW_CombatPlayerParalyzed', (ROOT / 'engine/aga/src/aw_combat.h').read_text(encoding='utf-8'))
        # the move, the buttons (attack, jump, the cast) and the impulses meet that lock (aw_intro.c), the use key too
        intro = (ROOT / 'engine/aga/src/aw_intro.c').read_text(encoding='utf-8')
        for name in ('void AW_IntroMove(usercmd_t *cmd) {', 'int AW_IntroButtons(int bits){', 'int AW_IntroImpulse(int impulse){'):
            self.assertIn('aw_combat_input_locked && aw_combat_input_locked()', c_body(intro, name))
        use = c_body((ROOT / 'engine/aga/src/cl_input.c').read_text(encoding='utf-8'), 'void IN_AWUseDown(void) {')
        self.assertIn('if (AW_IntroImpulse(201) != 201) return;', use)
        # the movement rules read it: no speed, no jump, no flight
        move = (ROOT / 'engine/aga/src/aw_move.c').read_text(encoding='utf-8')
        inputs = c_body(move, 'void AW_MovePlayerInputs(aw_move_inputs_t *in) {')
        self.assertLess(inputs.index('in->paralyzed=paralyzed(p);'), inputs.index('in->levitate=rules_on(p) && !in->paralyzed'))
        self.assertIn('&& !paralyzed(p)', c_body(move, 'static int levitating(edict_t *p) {'))

    def test_a_paralysed_player_uses_no_scroll(self):
        cast = (ROOT / 'engine/aga/src/aw_cast.c').read_text(encoding='utf-8')
        scroll = c_body(cast, 'static int inventory_cast(const aw_inventory_item_t *it){')
        refusal = scroll.index('aw_combat_effect_magnitude(sv_player,AW_EFFECT_PARALYZE)>0')
        self.assertLess(refusal, scroll.index('return use_item(it);'))
        self.assertIn('!(AW_VanishFlags(sv_player)&FL_GODMODE)', scroll)


ABSORB_CASTER_HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "aw_effects.h"
static aw_actor_t v,c,beast;static int c_dead,handed;
static aw_actor_t *caster_of(uint32_t ref,int *dead){
    aw_actor_t *r=ref==c.reference?&c:ref==beast.reference?&beast:NULL;
    if(r==&c && c_dead && dead)*dead=1;
    return r;
}
static void caster_done(aw_actor_t *r){if(r)handed++;}
static void fresh(void){
    memset(&v,0,sizeof(v));v.reference=0x10;v.dyn_base[0]=v.dyn_cur[0]=50;v.dyn_base[1]=v.dyn_cur[1]=50;
    v.dyn_base[2]=v.dyn_cur[2]=50;
    memset(&c,0,sizeof(c));c.reference=0x20;c.dyn_base[0]=100;c.dyn_cur[0]=90;c.dyn_base[1]=100;c.dyn_cur[1]=120;
    c.dyn_base[2]=100;c.dyn_cur[2]=40;
    memset(&beast,0,sizeof(beast));beast.reference=0x30;beast.kind=1;
    c_dead=0;handed=0;AW_EffectsReset();
}
static uint32_t u32_at(const unsigned char *p){return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
int main(void){
    /* a version 3 block of v0.0.72-dev7 and dev8: the victim's Absorb Strength 10, 30 s left, spell 7, kind 0 */
    static const unsigned char v3[]={'A','W','E','F',3,1,0,0,0,0x10,85,0,0,7,0x41,0x20,0,0,0x41,0xF0,0,0,0};
    unsigned char b[512],t[64];int n,i,r[6];unsigned long k[2];
    aw_effects_caster=caster_of;aw_effects_caster_done=caster_done;
    /* 1. Absorb Health 4 a second for 5 s: the caster's current up by what the victim loses, never past its maximum */
    fresh();
    AW_EffectsLandBy(&v,86,AW_EFFECT_NO_ARG,4,5,7,0x20);
    AW_EffectsTick(&v,1);printf("health1 %.1f %.1f\n",v.dyn_cur[0],c.dyn_cur[0]);
    AW_EffectsTick(&v,2);printf("health2 %.1f %.1f\n",v.dyn_cur[0],c.dyn_cur[0]);
    AW_EffectsTick(&v,3);printf("health3 %.1f %.1f %d %d\n",v.dyn_cur[0],c.dyn_cur[0],AW_EffectsCountOn(0x10),handed);
    /* 2. Absorb Magicka on a caster past its maximum (kept, not lowered); Absorb Fatigue with no duration (at once) */
    AW_EffectsLandBy(&v,87,AW_EFFECT_NO_ARG,5,1,7,0x20);AW_EffectsTick(&v,1);
    AW_EffectsLandBy(&v,88,AW_EFFECT_NO_ARG,15,0,7,0x20);
    printf("magicka %.1f %.1f fatigue %.1f %.1f\n",v.dyn_cur[1],c.dyn_cur[1],v.dyn_cur[2],c.dyn_cur[2]);
    /* 3. Absorb Strength 10 for 30 s: the caster's modifier up while it lasts; both undone at its end */
    AW_EffectsLandBy(&v,85,0,10,30,7,0x20);
    printf("attr %d %d\n",v.attr_mod[0],c.attr_mod[0]);
    AW_EffectsTick(&v,31);
    printf("attr end %d %d %d\n",v.attr_mod[0],c.attr_mod[0],AW_EffectsCountOn(0x10));
    /* 4. Absorb Skill 5: a creature caster gains nothing; an NPC caster gains from a creature, which loses nothing */
    AW_EffectsLandBy(&v,89,5,7,10,7,0x30);
    AW_EffectsLandBy(&beast,89,5,3,10,7,0x20);
    printf("skill %d %d %d\n",v.skill_mod[5],beast.skill_mod[5],c.skill_mod[5]);
    AW_EffectsTick(&v,11);AW_EffectsTick(&beast,11);
    printf("skill end %d %d\n",v.skill_mod[5],c.skill_mod[5]);
    /* 5. the caster dies: an Absorb acting each second takes nothing more, an Attribute one is undone, both end;
     * one cast by a caster dead already acts not at all */
    fresh();
    AW_EffectsLandBy(&v,86,AW_EFFECT_NO_ARG,4,10,7,0x20);
    AW_EffectsLandBy(&v,85,0,10,30,7,0x20);
    AW_EffectsTick(&v,1);
    c_dead=1;
    AW_EffectsTick(&v,1);
    printf("dead %.1f %.1f %d %d %d\n",v.dyn_cur[0],c.dyn_cur[0],v.attr_mod[0],c.attr_mod[0],AW_EffectsCountOn(0x10));
    AW_EffectsLandBy(&v,85,1,5,30,7,0x20);
    printf("late %d %d %d\n",v.attr_mod[1],c.attr_mod[1],AW_EffectsCountOn(0x10));
    AW_EffectsCasterCounts(k);printf("counts %lu %lu\n",k[0],k[1]);
    /* 6. the victim dies or leaves (AW_EffectsForget): its caster's gain is taken back */
    c_dead=0;
    AW_EffectsLandBy(&v,85,0,6,30,7,0x20);
    n=AW_EffectsForget(0x10);
    printf("forget %d %d %d\n",n,v.attr_mod[0],c.attr_mod[0]);
    /* 7. the save: a block with an Absorb's caster is version 4, 21 bytes an effect, the caster after the kind byte;
     * a worn item's Absorb and one cast on oneself keep none */
    fresh();
    AW_EffectsLandBy(&v,85,0,10,30,7,0x20);
    AW_EffectsLand(&v,79,2,5,30,8);
    AW_EffectsLandBy(&c,85,3,4,30,9,0x20);
    AW_EffectsLandBy(&c,85,4,2,AW_EFFECT_CONSTANT,AW_EFFECT_SOURCE_CONSTANT+1,0x10);
    n=AW_EffectsExport(b,sizeof(b));
    printf("v4 %d %d %d %d kind %d caster %lx kinds %d %d %d\n",n,b[4],AW_EffectsBlockBytes(b,(unsigned long)n),
           AW_EffectsBlockBytes(b,(unsigned long)n-1),b[22],(unsigned long)u32_at(b+23),b[43],b[64],b[85]);
    printf("v4 import %d\n",AW_EffectsImport(b,n));
    AW_EffectsTick(&v,31);
    printf("v4 end %d %d %d %d\n",v.attr_mod[0],c.attr_mod[0],v.attr_mod[2],AW_EffectsCountOn(0x10));
    n=AW_EffectsExport(b,sizeof(b));
    printf("v2 %d %d\n",n,b[4]);
    /* 8. a version 3 block: it loads, its Absorb with no caster (nothing of the caster moves at its end), written back
     * as the version 2 bytes it holds; a version 3 kind byte with the caster's bit is refused */
    fresh();c.attr_mod[0]=3;v.attr_mod[0]=-10;
    i=AW_EffectsImport(v3,(int)sizeof(v3));
    n=AW_EffectsExport(b,sizeof(b));
    printf("v3 %d %d %d %d same %d\n",i,AW_EffectsBlockBytes(v3,sizeof(v3)),n,b[4],
           n==22 && !memcmp(b,v3,4) && !memcmp(b+5,v3+5,17));
    AW_EffectsTick(&v,31);
    printf("v3 end %d %d %d\n",v.attr_mod[0],c.attr_mod[0],handed);
    memcpy(t,v3,sizeof(v3));t[22]=4;
    printf("v3 caster bit %d %d\n",AW_EffectsImport(t,(int)sizeof(v3)),AW_EffectsCount());
    /* 9. a version 4 block a reader refuses: a caster on what is no Absorb, a caster 0, the victim its own caster, an
     * unknown kind bit, version 5 */
    fresh();
    AW_EffectsLandBy(&v,85,0,10,30,7,0x20);
    n=AW_EffectsExport(b,sizeof(b));
    memcpy(t,b,(size_t)n);t[10]=79;r[0]=AW_EffectsImport(t,n);
    memcpy(t,b,(size_t)n);t[23]=t[24]=t[25]=t[26]=0;r[1]=AW_EffectsImport(t,n);
    memcpy(t,b,(size_t)n);t[26]=0x10;r[2]=AW_EffectsImport(t,n);
    memcpy(t,b,(size_t)n);t[22]=12;r[3]=AW_EffectsImport(t,n);
    memcpy(t,b,(size_t)n);t[4]=5;r[4]=AW_EffectsImport(t,n);
    r[5]=AW_EffectsBlockBytes(t,(unsigned long)n);
    printf("refused %d %d %d %d %d %d %d\n",n,r[0],r[1],r[2],r[3],r[4],r[5]);
    return 0;
}
'''


class AbsorbCasterTests(unittest.TestCase):
    """MAGIC-ABSORB-CASTER-GAINS-NOTHING-72: OpenMW 0.53 spelleffects.cpp applyActorMagicEffect 872-930 (the caster's half
    of an Absorb: adjustDynamicStat for Health, Magicka and Fatigue; fortifyAttribute; fortifySkill for an NPC caster),
    the removal 1193-1207 (the caster's Attribute or Skill gain taken back), stat.cpp setCurrent (never past the maximum
    unless it was past it already, then kept), actors.cpp 1847-1849 (a dead actor's spells on others end)."""

    @unittest.skipUnless(NATIVE, 'the harness needs a Linux C compiler (the project containers)')
    def test_the_caster_gains_what_the_victim_loses(self):
        src = ROOT / 'engine/aga/src'
        tmp = Path(tempfile.mkdtemp(prefix='aw-magic-parity-absorb-caster-'))
        try:
            (tmp / 'h.c').write_text(ABSORB_CASTER_HARNESS, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wshadow', '-fsanitize=undefined,address',
                                    '-fno-sanitize-recover=all', '-I' + str(src), str(tmp / 'h.c'),
                                    str(src / 'aw_effects.c'), '-o', str(tmp / 'h')], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], capture_output=True, text=True, check=True).stdout.splitlines()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        # Absorb Health 4/s: 50 -> 46 -> 38 -> 30 on the victim; the caster 90 -> 94 -> 100 (102 held at its maximum)
        # and at its maximum it stays; each step handed back to the host (3)
        self.assertEqual(out[0:3], ['health1 46.0 94.0', 'health2 38.0 100.0', 'health3 30.0 100.0 0 3'])
        # a caster at 120 magicka of 100 keeps 120; Absorb Fatigue 15 at once: 50 -> 35, the caster 40 -> 55
        self.assertEqual(out[3], 'magicka 45.0 120.0 fatigue 35.0 55.0')
        # Absorb Strength: the victim's -10, the caster's +10 while it lasts; both back to 0 at its end
        self.assertEqual(out[4:6], ['attr -10 10', 'attr end 0 0 0'])
        # Absorb Skill: a creature caster gains nothing (the NPC victim loses 7); an NPC caster gains 3 from a creature
        self.assertEqual(out[6:8], ['skill -7 0 3', 'skill end 0 0'])
        # the caster dies after one second: the victim keeps 46 (no more taken), the Strength Absorb undone on both,
        # both ended; a new Absorb by the dead caster acts not at all
        self.assertEqual(out[8:10], ['dead 46.0 94.0 0 0 0', 'late 0 0 0'])
        # gains: 3 health, 1 magicka, 1 fatigue, 1 Strength, 1 skill, 1 health and 1 Strength before the death = 9;
        # ended by the death: the two, and the late one = 3
        self.assertEqual(out[10], 'counts 9 3')
        # the victim gone: the caster's +6 taken back (the victim's own record is left as it was)
        self.assertEqual(out[11], 'forget 1 -6 0')
        # version 4: 6 + 4 x 21 bytes; the linked entry's kind byte 4 and caster 0x20; the Fortify (no caster known) and
        # the worn item's constant Absorb kind 0; the self cast 8, its caster kept for its recast after a load
        # (MAGIC-STAT-EFFECTS-IN-RULES-72, PLAYER-FORTIFY-END-AS-DAMAGE-61: before v0.0.76 it was 0 and a recast after the
        # load stacked once)
        self.assertEqual(out[12], 'v4 90 4 90 -1 kind 4 caster 20 kinds 0 8 0')
        # loaded back, the caster kept: the Strength Absorb's end takes the caster's +10 back
        self.assertEqual(out[13:15], ['v4 import 1', 'v4 end 0 0 0 0'])
        # no linked entry left, but the self cast keeps its caster for its recast: version 4 (the self cast and the worn
        # item's: 6 + 2 x 21; before v0.0.76 the version 2 bytes, 6 + 2 x 16)
        self.assertEqual(out[15], 'v2 48 4')
        # a dev7 or dev8 save's version 3 block loads; its Absorb has no caster: the victim's -10 undone at its end,
        # the caster's 3 untouched, nothing handed to the host; the bytes it holds come back as version 2
        self.assertEqual(out[16:18], ['v3 1 23 22 2 same 1', 'v3 end 0 3 0'])
        self.assertEqual(out[18], 'v3 caster bit 0 0')
        # refused: a caster on Fortify Attribute, a caster 0, the victim its own caster, the kind bit 8, version 5
        self.assertEqual(out[19], 'refused 27 0 0 0 0 0 -1')

    def test_every_cast_names_its_caster(self):
        src = ROOT / 'engine/aga/src'
        cast = (src / 'aw_cast.c').read_text(encoding='utf-8')
        host = (src / 'aw_mwhost.c').read_text(encoding='utf-8')
        # the player's Touch and bolt, an actor's or an object's bolt, a script's Cast, an actor's release, the player's
        # used or striking item, an actor's striking weapon
        self.assertIn('AW_MwscriptLandFrom(sv_player,t,e,m,n,AW_RANGE_TOUCH,source,cost)', c_body(cast, 'static void touch_effects('))
        self.assertIn('AW_MwscriptLandFrom(by,t==sv_player?NULL:t,b->e,m,b->n,AW_RANGE_TARGET,source,b->cost)',
                      c_body(cast, 'static void bolt_land('))
        self.assertIn('AW_MwscriptLandFrom(caster,on,pick,pm,k,range,row,-1)', c_body(cast, 'int AW_CastOn('))
        self.assertIn('AW_MwscriptLandFrom(caster,t==sv_player?NULL:t,e,m,n,AW_RANGE_TOUCH,row,-1)',
                      c_body(cast, 'int AW_CastActorRelease('))
        # (an item's own source since MAGIC-STAT-EFFECTS-IN-RULES-72, aw_effects.h AW_EffectsItemSource: its recast
        # renews instead of stacking)
        item = c_body(cast, 'static int item_cast(')
        self.assertIn('src=AW_EffectsItemSource(it->id,-1);', item)
        self.assertIn('AW_MwscriptLandFrom(sv_player,target,mg->e,mg->m,mg->n,AW_RANGE_TOUCH,src,use_cost)', item)
        self.assertIn('AW_MwscriptLandFrom(sv_player,target,mg->e,mg->m,mg->n,AW_RANGE_TARGET,src,use_cost)', item)
        strike = c_body(cast, 'static void strike_enchant(')
        self.assertIn('k=AW_EffectsItemSource(NULL,item);', strike)
        for rng in ('AW_RANGE_TOUCH', 'AW_RANGE_TARGET'):
            self.assertIn('AW_MwscriptLandFrom(attacker,victim,mg.e,mg.m,mg.n,%s,k,cost)' % rng, strike)
        # the landing passes it on; only an actor is a caster (an object has no stats); the host's records and hand-back
        land = c_body(host, 'int AW_MwscriptLandFrom(')
        self.assertIn('uint32_t by=caster_ref_of(caster);', land)
        self.assertIn('AW_EffectsLandBy(a,e[i].effect,arg,mag,AW_CastDuration(&e[i],&m[i]),source,by)', land)
        self.assertIn('return AW_MwscriptLandFrom(NULL,target,e,m,n,range,source,cost);', c_body(host, 'int AW_MwscriptLandCost('))
        self.assertIn('if(!(a=record_of_edict(caster)) || !a->reference)return AW_EFFECT_NO_CASTER;',
                      c_body(host, 'static uint32_t caster_ref_of('))
        self.assertIn('aw_effects_caster=absorb_caster;aw_effects_caster_done=absorb_caster_done;', host)
        who = c_body(host, 'static aw_actor_t *absorb_caster(')
        self.assertIn('return player_record();', who)
        self.assertIn('from_fighter(a,f)', who)
        back = c_body(host, 'static void absorb_caster_done(')
        self.assertIn('player_store(a)', back)
        self.assertIn('to_fighter(a,f)', back)


# MAGIC-BOUND-ITEMS-NOT-GIVEN-72: the Bound effects' rule (aw_bound.c) on the real inventory rules (aw_inventory.c with
# AW_INVENTORY_RULES_ONLY, aw_state.c); the host here stands for the engine's (aw_cast.c bound_host): the effects
# active, the item records, a beast race's refusal, the game settings, the refusal that ends an effect
BOUND_HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "aw_bound.h"
static aw_state_t st;
static int on[140],beast,refuse_left,refused[140],changes[2],drawn,texts;
static const char *dagger_text;
static aw_inventory_item_t rows[8];static int nrows;
static void row(const char *id,int category,int slot){
    aw_inventory_item_t *r=&rows[nrows++];
    memset(r,0,sizeof(*r));strcpy(r->id,id);r->category=category;r->slots=1U<<slot;r->health=100;
    r->flags=AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED|AW_INV_DROP;
}
static int host_active(int effect){return effect>=0 && effect<140?on[effect]:0;}   /* its active entries */
static int host_read(const char *id,aw_inventory_item_t *out){
    int i;
    for(i=0;i<nrows;i++)if(!AW_InventoryCompare(rows[i].id,id)){*out=rows[i];return 1;}
    return 0;
}
static int host_can_equip(const aw_inventory_item_t *it){
    if(beast && (it->slots&((1U<<AW_SLOT_HELMET)|(1U<<AW_SLOT_BOOTS))))return 0;   /* a beast race */
    if(refuse_left && (it->slots&(1U<<AW_SLOT_LGAUNTLET)))return 0;
    return 1;
}
static int host_text(const char *key,char *out,int size){
    texts++;
    if(dagger_text && !strcmp(key,"sMagicBoundDaggerID") && (int)strlen(dagger_text)<size){strcpy(out,dagger_text);return 1;}
    return 0;
}
static void host_changing(int after){changes[after?1:0]++;}
static void host_refused(int effect){if(effect>=0 && effect<140){refused[effect]++;on[effect]=0;}}
static void host_drawn(void){drawn++;}
/* no saved facts here (tests/aga_bound_save_test.c keeps them through a save and a load) */
static const aw_bound_host_t host={host_active,host_read,host_can_equip,host_text,host_changing,host_refused,host_drawn,
                                   NULL,NULL};
static const char *worn(int slot){return st.inventory.equipped[slot];}
static long has(const char *id){return (long)AW_StateGet(&st,AW_ITEM,id);}
int main(void){
    int i,n;unsigned long c[4];
    row("Bound_Dagger",AW_INV_WEAPON,AW_SLOT_RIGHT);
    row("iron dagger",AW_INV_WEAPON,AW_SLOT_RIGHT);
    row("Bound_Helm",AW_INV_ARMOUR,AW_SLOT_HELMET);
    row("Bound_Gauntlet_Right",AW_INV_ARMOUR,AW_SLOT_RGAUNTLET);
    row("Bound_Gauntlet_Left",AW_INV_ARMOUR,AW_SLOT_LGAUNTLET);
    row("My_Dagger",AW_INV_WEAPON,AW_SLOT_RIGHT);
    /* 1. the items' effects (Extra Spell, 126, gives none) and Morrowind.esm's ids */
    printf("table");for(i=0;i<=AW_BOUND_ITEMS;i++)printf(" %d",AW_BoundEffect(i));printf("\n");
    printf("ids");for(i=0;i<AW_BOUND_ITEMS;i++)printf(" %s=%s",AW_BoundSetting(i),AW_BoundDefault(i));printf("\n");
    /* 2. the iron dagger worn; Bound Dagger starts: its dagger added, worn and drawn, the iron one remembered */
    AW_ItemAdd(&st,"iron dagger",1);AW_InventoryEquip(&st,&rows[1]);
    on[120]=1;n=AW_BoundStep(&st,&host,1);
    printf("give %d %ld %s %d %d %d\n",n,has("Bound_Dagger"),worn(AW_SLOT_RIGHT),drawn,changes[0],changes[1]);
    n=AW_BoundStep(&st,&host,0);n+=AW_BoundStep(&st,&host,0);
    printf("held %d %ld\n",n,has("Bound_Dagger"));
    /* 3. a bound item, whatever its case, is never dropped; another item is */
    printf("bound %d %d %d %d\n",AW_BoundItem(&host,"bound_dagger"),AW_BoundItem(&host,"BOUND_GAUNTLET_LEFT"),
           AW_BoundItem(&host,"iron dagger"),AW_BoundItem(&host,""));
    /* 4. its end: the dagger gone, the iron one worn again */
    on[120]=0;n=AW_BoundStep(&st,&host,0);
    printf("end %d %ld %s %ld\n",n,has("Bound_Dagger"),worn(AW_SLOT_RIGHT),has("iron dagger"));
    /* 5. taken off while it lasts: at its end it goes and nothing is put on */
    on[120]=1;AW_BoundStep(&st,&host,0);AW_InventoryUnequip(&st,"Bound_Dagger");
    on[120]=0;n=AW_BoundStep(&st,&host,0);
    printf("off %d %ld [%s]\n",n,has("Bound_Dagger"),worn(AW_SLOT_RIGHT));
    /* 6. no longer carried at its end (given away): nothing to take, nothing put on */
    AW_InventoryEquip(&st,&rows[1]);
    on[120]=1;AW_BoundStep(&st,&host,0);AW_InventoryUnequip(&st,"Bound_Dagger");AW_ItemAdd(&st,"Bound_Dagger",-1);
    on[120]=0;n=AW_BoundStep(&st,&host,0);
    printf("gone %d %ld [%s]\n",n,has("Bound_Dagger"),worn(AW_SLOT_RIGHT));
    /* 7. a beast race's Bound Helm cannot be worn: none kept, the effect ended once */
    beast=1;on[128]=1;n=AW_BoundStep(&st,&host,0);
    printf("helm %d %ld [%s] %d %d\n",n,has("Bound_Helm"),worn(AW_SLOT_HELMET),refused[128],on[128]);
    n=AW_BoundStep(&st,&host,0);printf("helm after %d %d\n",n,refused[128]);
    beast=0;
    /* 8. Bound Gloves: both gauntlets worn, both gone at its end */
    on[131]=1;n=AW_BoundStep(&st,&host,0);
    printf("gloves %d %s %s\n",n,worn(AW_SLOT_RGAUNTLET),worn(AW_SLOT_LGAUNTLET));
    on[131]=0;n=AW_BoundStep(&st,&host,0);
    printf("gloves end %d %ld %ld\n",n,has("Bound_Gauntlet_Right"),has("Bound_Gauntlet_Left"));
    /* 9. the left gauntlet refused: the right one, given first, goes again and the effect ends once */
    refuse_left=1;on[131]=1;n=AW_BoundStep(&st,&host,0);
    printf("gloves refused %d %ld %ld [%s] %d\n",n,has("Bound_Gauntlet_Right"),has("Bound_Gauntlet_Left"),
           worn(AW_SLOT_RGAUNTLET),refused[131]);
    n=AW_BoundStep(&st,&host,0);printf("gloves after %d\n",n);
    refuse_left=0;
    /* 10. a load: Bound Dagger active and its dagger carried: nothing given, nothing remembered; at its end the dagger
     * goes and the iron dagger, worn, stays */
    AW_InventoryEquip(&st,&rows[1]);AW_ItemAdd(&st,"Bound_Dagger",1);
    on[120]=1;n=AW_BoundStep(&st,&host,1);
    printf("load %d %ld %s\n",n,has("Bound_Dagger"),worn(AW_SLOT_RIGHT));
    on[120]=0;n=AW_BoundStep(&st,&host,0);
    printf("load end %d %ld %s\n",n,has("Bound_Dagger"),worn(AW_SLOT_RIGHT));
    /* 11. a save from before this rule: Bound Dagger active, no dagger: given at the load */
    on[120]=1;n=AW_BoundStep(&st,&host,1);
    printf("old save %d %ld %s\n",n,has("Bound_Dagger"),worn(AW_SLOT_RIGHT));
    on[120]=0;n=AW_BoundStep(&st,&host,0);
    printf("old save end %d %ld %s\n",n,has("Bound_Dagger"),worn(AW_SLOT_RIGHT));
    AW_BoundCounts(c);printf("counts %lu %lu %lu %lu drawn %d\n",c[0],c[1],c[2],c[3],drawn);
    /* 12. the game data's id, read once: another dagger when its setting names one */
    AW_BoundReset();dagger_text="My_Dagger";texts=0;
    on[120]=1;n=AW_BoundStep(&st,&host,1);n+=AW_BoundStep(&st,&host,0);
    printf("setting %d %ld %s %d %d %d\n",n,has("My_Dagger"),worn(AW_SLOT_RIGHT),texts,AW_BoundItem(&host,"my_dagger"),
           AW_BoundItem(&host,"Bound_Dagger"));
    on[120]=0;n=AW_BoundStep(&st,&host,0);
    printf("setting end %d %ld %s\n",n,has("My_Dagger"),worn(AW_SLOT_RIGHT));
    /* 13. two active entries of Bound Dagger (two spells, or one naming it twice): two daggers, one for each entry; the
     * first entry's end takes one and the other stays worn; the last end takes it and the iron dagger is worn again */
    on[120]=2;n=AW_BoundStep(&st,&host,0);
    printf("two %d %ld %s\n",n,has("My_Dagger"),worn(AW_SLOT_RIGHT));
    on[120]=1;n=AW_BoundStep(&st,&host,0);
    printf("two one ended %d %ld %s\n",n,has("My_Dagger"),worn(AW_SLOT_RIGHT));
    on[120]=0;n=AW_BoundStep(&st,&host,0);
    printf("two both ended %d %ld %s\n",n,has("My_Dagger"),worn(AW_SLOT_RIGHT));
    /* 14. two Bound Gloves entries: two pairs, both gauntlets of each */
    on[131]=2;n=AW_BoundStep(&st,&host,0);
    printf("two gloves %d %ld %ld\n",n,has("Bound_Gauntlet_Right"),has("Bound_Gauntlet_Left"));
    on[131]=0;n=AW_BoundStep(&st,&host,0);
    printf("two gloves end %d %ld %ld\n",n,has("Bound_Gauntlet_Right"),has("Bound_Gauntlet_Left"));
    /* 15. any other actor (aw_mwhost.c bound_actors_tick): one item for each active entry while it lives and holds items;
     * none for a dead one (its death clears the effects), none for a creature without an inventory store */
    printf("actor %d %d %d %d %d %d %d\n",AW_BoundActorWant(1,1,1),AW_BoundActorWant(2,1,1),AW_BoundActorWant(0,1,1),
           AW_BoundActorWant(2,0,1),AW_BoundActorWant(2,1,0),AW_BoundActorWant(-1,1,1),AW_BoundActorWant(9999,1,1));
    AW_ItemsFree(&st);
    return 0;
}
'''


class BoundItemTests(unittest.TestCase):
    """MAGIC-BOUND-ITEMS-NOT-GIVEN-72: OpenMW 0.53 spelleffects.cpp addBoundItem 184-217 and removeBoundItem 219-276 (the
    item added and equipped in its first slot, the slot's earlier item remembered for the player and equipped again at
    the end when the bound one was still worn, a right-hand weapon drawn, an item that cannot be equipped ending the
    effect: its time set to 0, 664-696), Bound Gloves' two gauntlets (664-678, 1100-1112), mechanicsmanagerimp.cpp
    isBoundItem 854-884 (every sMagicBound* setting's id, any case) and mwgui/draganddrop.cpp 107-113 (no drop)."""

    @unittest.skipUnless(NATIVE, 'the harness needs a Linux C compiler (the project containers)')
    def test_the_bound_effects_give_and_take_their_items(self):
        sys.path.insert(0, str(ROOT / 'tests'))
        import test_aga_native_source as native
        src = ROOT / 'engine/aga/src'
        tmp = Path(tempfile.mkdtemp(prefix='aw-magic-parity-bound-'))
        try:
            native.tree_project_version().generate_native(ROOT / 'VERSION', tmp)
            (tmp / 'h.c').write_text(BOUND_HARNESS, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', '-Wno-unused-function',
                                    '-Wno-unused-parameter', '-fsanitize=undefined,address', '-fno-sanitize-recover=all',
                                    '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                                    '-DAW_INVENTORY_RULES_ONLY', '-I' + str(tmp), '-I' + str(src), str(tmp / 'h.c'),
                                    *[str(src / n) for n in ('aw_bound.c', 'aw_inventory.c', 'aw_state.c', 'aw_format.c',
                                                             'aw_fopenbuf.c', 'aw_activate_rules.c')],
                                    str(ROOT / 'tests/aga_hook_stubs.c'), '-lm', '-o', str(tmp / 'h')],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], capture_output=True, text=True, check=True).stdout.splitlines()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        # the eleven effects, Bound Gloves twice (its two gauntlets); past the last item none
        self.assertEqual(out[0], 'table 120 121 122 123 124 125 127 128 129 130 131 131 -1')
        self.assertEqual(out[1], 'ids sMagicBoundDaggerID=Bound_Dagger sMagicBoundLongswordID=Bound_Longsword '
                                 'sMagicBoundMaceID=Bound_Mace sMagicBoundBattleAxeID=Bound_Battle_Axe '
                                 'sMagicBoundSpearID=Bound_Spear sMagicBoundLongbowID=Bound_Longbow '
                                 'sMagicBoundCuirassID=Bound_Cuirass sMagicBoundHelmID=Bound_Helm '
                                 'sMagicBoundBootsID=Bound_Boots sMagicBoundShieldID=Bound_Shield '
                                 'sMagicBoundRightGauntletID=Bound_Gauntlet_Right '
                                 'sMagicBoundLeftGauntletID=Bound_Gauntlet_Left')
        # given once: carried, worn in the right hand, drawn, the worn items changed once (store, then changed)
        self.assertEqual(out[2:4], ['give 1 1 Bound_Dagger 1 1 1', 'held 0 1'])
        self.assertEqual(out[4], 'bound 1 1 0 0')
        # the end: the iron dagger worn again
        self.assertEqual(out[5], 'end 1 0 iron dagger 1')
        # taken off before the end: it goes, the hand stays empty; given away before the end: nothing to take
        self.assertEqual(out[6:8], ['off 1 0 []', 'gone 0 0 []'])
        # a beast race's helm: refused, nothing kept, the effect ended once and not tried again
        self.assertEqual(out[8:10], ['helm 0 0 [] 1 0', 'helm after 0 1'])
        self.assertEqual(out[10:12], ['gloves 2 Bound_Gauntlet_Right Bound_Gauntlet_Left', 'gloves end 2 0 0'])
        # the right gauntlet given, then taken back with the left one's refusal (2 items moved); the effect ended once
        self.assertEqual(out[12:14], ['gloves refused 2 0 0 [] 1', 'gloves after 0'])
        # a load keeps what it carries and remembers nothing; an old save's active effect gets its item
        self.assertEqual(out[14:16], ['load 0 1 iron dagger', 'load end 1 0 iron dagger'])
        self.assertEqual(out[16:18], ['old save 1 1 Bound_Dagger', 'old save end 1 0 iron dagger'])
        # given 7 (4 daggers, 3 gauntlets), taken 7, refused 2 (the helm, the left gauntlet), the iron dagger worn again
        # twice; the dagger drawn each of the 4 times it was given, the gauntlets never
        self.assertEqual(out[18], 'counts 7 7 2 2 drawn 4')
        # the game data's own id read once (12 settings), the Morrowind.esm id then no bound item
        self.assertEqual(out[19:21], ['setting 1 1 My_Dagger 12 1 0', 'setting end 1 0 iron dagger'])
        # one item for each active entry (OpenMW addBoundItem / removeBoundItem run at each entry's start and end):
        # before, two entries gave one item, as a flag would
        self.assertEqual(out[21:24], ['two 2 2 My_Dagger', 'two one ended 1 1 My_Dagger', 'two both ended 1 0 iron dagger'])
        self.assertEqual(out[24:26], ['two gloves 4 2 2', 'two gloves end 4 0 0'])
        # any other actor: one per entry, none dead, none without an inventory store (before v0.0.72, the player only)
        self.assertEqual(out[26], 'actor 1 2 0 0 0 0 255')

    def test_any_actor_that_casts_gets_its_bound_items(self):
        # MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.72; OpenMW 0.53 spelleffects.cpp addBoundItem / removeBoundItem at each
        # entry's start and end for every actor with an inventory store, 184-276 and 664-696; activespells.cpp 669-673,
        # a death clears the active spells and so the items): every live record of the pool but the player's, each frame
        # after the effects' ends, carries one item per active entry while it lives and holds items; the ids by the
        # player's own host (the game settings, read once), the rows by the build's id index; the change list marks the
        # record changed so its fights weigh the weapon. Before, only the player's state was looked at.
        src = ROOT / 'engine/aga/src'
        host = (src / 'aw_mwhost.c').read_text(encoding='utf-8')
        tick = c_body(host, 'void AW_MwscriptTick(')
        self.assertLess(tick.index('npc_effects_tick(dt);'), tick.index('bound_actors_tick();'))
        body = c_body(host, 'static void bound_actors_tick(')
        for part in ('int s,i,slots,holders=0,changed=0,fresh=AW_EffectsGeneration()!=bound_actor_generation;',
                     'if(!a || !a->reference || a->reference==AW_ACTOR_PLAYER_REF)continue;',
                     'if(!any && !AW_EffectsCountOn(a->reference))continue;',
                     'alive=!(a->flags&AWL_DEAD) && !AW_ACTOR_HEALTH_DEAD(a->dyn_cur[0]);',
                     'int row,have,want,n,entries=AW_EffectsEntries(a->reference,AW_BoundEffect(i));',
                     'if(holds<0)holds=a->base!=AW_ACTOR_NONE && AW_ActorBase(a->base,&b) && b.holds;',
                     'want=AW_BoundActorWant(entries,alive,holds);',
                     'if(want>have && AW_ActorAddItem(a,row,want-have))',
                     'else if(want<have && (n=AW_ActorRemoveItem(a,row,have-want))>0)',
                     'if(changed)AW_MwvmStateChanged();',
                     'weapon_moved|=bound_weapon[i];',
                     'armour_moved|=!bound_weapon[i];',
                     'edict_t *e=edict_of(entity_of_reference(a->reference));',
                     'if(e && !e->free && weapon_moved)bound_actor_weighs+=(unsigned long)AW_CombatWeighAgain(e);',
                     'if(e && !e->free && armour_moved)bound_actor_worn+=(unsigned long)AW_CombatWornAgain(e);'):
            self.assertIn(part, body)
        # the ids by the player's host, the rows by the build's id index (bound_row: once in the run, below)
        row = c_body(host, 'static int bound_row(')
        for part in ('const char *id=AW_CastBoundId(i);aw_item_t it;',
                     'bound_rows[i]=id?console_item_row(id):-1;',
                     'bound_weapon[i]=bound_rows[i]>=0 && AW_ActorItem(bound_rows[i],&it) && it.kind==AWK_WEAPON;'):
            self.assertIn(part, row)
        # a bound weapon given or taken: the actor's fight weighs what it carries again at its next think (OpenMW: the
        # bound item equipped at the start; autoEquip at the end for a living actor that is not a werewolf)
        combat = (src / 'aw_combat.c').read_text(encoding='utf-8')
        self.assertIn('s->weigh_again=1;return 1;', c_body(combat, 'int AW_CombatWeighAgain('))
        self.assertIn('if(!s || s->f.dead)return 0;', c_body(combat, 'int AW_CombatWeighAgain('))
        self.assertIn('if(s->weigh_again){s->weigh_again=0;if(!s->were && (s->target_num || !you.dead))rerate(s,p);}',
                      combat)
        self.assertNotIn('AW_CombatWeighAgain', (src / 'aw_combat.h').read_text(encoding='utf-8'))
        # what it carries is counted from its record's changes only (no actor's own list names a bound item)
        self.assertIn('for(k=0;k<a->nitems;k++)if(a->items[k].item==row)n+=a->items[k].change;',
                      c_body(host, 'static int bound_carried('))
        self.assertIn('aw_cast_bound_report=bound_actors_report;', host)
        cast = (src / 'aw_cast.c').read_text(encoding='utf-8')
        self.assertIn('const char *AW_CastBoundId(int i){return AW_BoundId(bound_host_of(),i);}', cast)
        self.assertIn('if(aw_cast_bound_report)aw_cast_bound_report();', cast)
        # an NPC holds items; a creature only with the weapon and shield flag (bit 7 of its row's type byte)
        base = c_body((src / 'aw_actorstate.c').read_text(encoding='utf-8'), 'int AW_ActorBase(')
        # (v0.0.74, MWSCRIPT-ADDITEM-NO-EQUIP-68: bit 6 of a person's, a beast race; bit 5, its start set's armour apart
        # from its sheet's)
        self.assertIn('o->type=r[81]&31;o->beast=(unsigned char)(o->kind==0 && (r[81]&64));', base)
        self.assertIn('o->sheet_apart=(unsigned char)(o->kind==0 && (r[81]&32));', base)
        self.assertIn('o->holds=(unsigned char)(o->kind==0 || (r[81]&128));', base)
        self.assertIn('return alive && holds && entries>0?(entries>255?255:entries):0;',
                      (src / 'aw_bound.c').read_text(encoding='utf-8'))

    def test_the_bound_rows_are_looked_up_once_and_only_for_an_effect(self):
        # BOUND-ACTORS-LOOKUP-STALL-72 (v0.0.72; the regression came with 775f6f76d, the step above): the other actors'
        # pass looked all twelve bound items up in the build's id index (console_item_row: about 13 short disk reads
        # each, then AW_ActorItem) at every change of the effects, any actor's effect starting or ending, a New Game, a
        # load: 12 to 30 s frames on the gate's emulator after the Hors preset's arrival (gates 17106 and 17107; the boot
        # smoke's autosave check failed in 17107), with no other actor under a Bound effect at all. Now an item's row is
        # looked up the first time an actor has an active entry of its effect, and kept for the run (the ids come from
        # the game settings and the rows from the build: neither changes in play).
        host = (ROOT / 'engine/aga/src/aw_mwhost.c').read_text(encoding='utf-8')
        tick = c_body(host, 'static void bound_actors_tick(')
        # the pass itself never searches the index, at a change of the effects or otherwise
        for word in ('console_item_row', 'AW_CastBoundId', 'AW_ActorItem(', 'if(fresh){'):
            self.assertNotIn(word, tick)
        self.assertNotIn('bound_rows_known', host)
        # a row is wanted only for an effect the actor has, or an item given in this run (one it may carry)
        skip = 'if(!entries && !bound_known[i])continue;'
        look = 'if((row=bound_row(i))<0)continue;'
        self.assertIn(skip, tick)
        self.assertIn(look, tick)
        self.assertLess(tick.index(skip), tick.index(look))
        # what a record carries is counted only for the rows looked up
        self.assertIn('any=bound_known[i] && bound_rows[i]>=0 && bound_carried(a,bound_rows[i])>0;', tick)
        # once: the lookup is behind its own flag, set before the search (an id the build lacks is not searched again)
        row = c_body(host, 'static int bound_row(')
        self.assertTrue(row.split('{', 1)[1].lstrip().startswith('if(!bound_known[i]){'), row)
        self.assertLess(row.index('bound_known[i]=1;'), row.index('console_item_row(id)'))
        # the pass asks it once an item; v0.0.74: the one other caller is a caster's spawn (aw_combat.c spares_of, the
        # models its bound weapon spells may give it), through the same once-in-the-run lookup
        self.assertEqual(tick.count('bound_row(i)'), 1)
        self.assertEqual(host.count('bound_row(i)'), 2)
        self.assertIn('return i>=0 && i<AW_BOUND_ITEMS?bound_row(i):-1;', c_body(host, 'int AW_MwscriptBoundRow('))

    def test_a_caster_holds_and_wears_its_bound_items_in_its_fight(self):
        # MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74; OpenMW 0.53 spelleffects.cpp addBoundItem 184-217: the bound item
        # equipped at once; removeBoundItem 219-276: autoEquip at the end; npc.cpp getArmorRating, armor.cpp
        # getSkillAdjustedArmorRating, combat.cpp blockMeleeAttack; read, not copied). The record's rule is native-tested
        # (tests/test_actorstate.py BoundWearTests); here its fight takes it up. Before: a bound weapon reached the hand
        # only when it rated best and was drawn without a model (not a spare of the caster), a bound armour piece changed
        # nothing on the sheet, and the own weapon after a bound one was drawn empty (its row was looked for among the
        # spares only). None of these lines existed.
        src = ROOT / 'engine/aga/src'
        host = (src / 'aw_mwhost.c').read_text(encoding='utf-8')
        combat = (src / 'aw_combat.c').read_text(encoding='utf-8')
        items = (src / 'aw_items.c').read_text(encoding='utf-8')
        # the host names each bound row to the record rule at its one lookup
        self.assertIn('if(bound_rows[i]>=0)AW_ActorBoundItem(bound_rows[i]);', c_body(host, 'static int bound_row('))
        # the weapon: a bound weapon the record holds goes into the hand whatever it rates; a bound bow only with arrows;
        # the rating of the rest only when there is none
        # ACTOR-FIGHT-WEAPON-NEVER-RERATED-69: the weighing and the take-up are two parts since v0.0.76
        rerate = c_body(combat, 'static int weapons_weigh(slot_t *s,edict_t *p,weigh_t *w) {') + c_body(combat, 'static void weapons_take(slot_t *s,const weigh_t *w,int decided) {')
        held = ('if(equipped[i] && counts[i]>0 && AW_ActorIsBoundItem(items[i]) && AW_ActorItem(items[i],&it) && '
                'it.kind==AWK_WEAPON &&')
        self.assertIn(held, rerate)
        self.assertIn('it.type<=11 && (it.type!=9 || arrow_i>=0) && (it.type!=10 || bolt_i>=0)){bound=best=i;chosen=it;', rerate)
        self.assertLess(rerate.index(held), rerate.index('for(i=0;i<n && bound<0;i++){'))
        self.assertLess(rerate.index('if(it.type==12 && r>arrow){arrow=r;arrow_i=i;}'), rerate.index(held))
        # a bound bow is not the ranged weapon it goes back to (that one is drawn as its own model); the line says it
        self.assertIn('if(chosen.type<11 && bound<0)s->ranged_item=(short)items[best];', rerate)
        self.assertIn('Combat: %s holds the bound weapon its spell gave it: %s', rerate)
        # the gym's ring holds a fighter's choices, not its bound items (its think returns before the main one's)
        ring = c_body(combat, 'static void ring_think(slot_t *s,edict_t *p,int ring,float dt) {')
        self.assertIn('if(s->worn_again && !s->were){s->worn_again=0;worn_bound(s);}', ring)
        self.assertIn('if(s->weigh_again){s->weigh_again=0;if(!s->were)rerate(s,p);}', ring)
        # its model: the bound weapons a caster's spells give are its first spares, loaded at its spawn
        spares = c_body(combat, 'static int spares_of(edict_t *e,unsigned short *out,char paths[][AW_ITEMS_PATH],int max) {')
        for part in ('effects=AW_ActorBoundEffects(&own);',
                     'if(!(effects>>i&1) || (item=AW_MwscriptBoundRow(i))<0 || AW_ActorItemHeld(item,path)<=0)continue;',
                     'out+=bound;paths+=bound;max-=bound;got=0;', 'return bound+got;'):
            self.assertIn(part, spares)
        self.assertIn('#define SPARES_EACH 4', items)
        # its own weapon after the bound one: its own model again
        wield = c_body(items, 'int AW_ItemsWield(edict_t *actor,edict_t *items[AW_ITEMS_KINDS],int item) {')
        self.assertIn('if(item>=0 && own && own_state[own].row[0]==item)item=-2;', wield)
        self.assertLess(wield.index('own=own_of(actor);'), wield.index('own_state[own].row[0]==item'))
        # the armour: asked when a bound piece came or went, taken at the next think (not in werewolf form), and at the
        # start of a fight whose record wears one
        self.assertIn('s->worn_again=1;return 1;', c_body(combat, 'int AW_CombatWornAgain('))
        self.assertIn('if(s->worn_again && !s->were){s->worn_again=0;worn_bound(s);}', combat)
        self.assertIn('if(bound && AW_ActorBoundSlots(bound))s->weigh_again=s->worn_again=1;', combat)
        # back from werewolf form (no bound item taken up in it): what came or went meanwhile is taken up then
        were = c_body(combat, 'static void fighter_were(slot_t *s) {')
        self.assertIn('AW_ActorIsBoundItem(s->wield_item) || s->bound_armor!=0 ||', were)
        self.assertIn('s->weigh_again=s->worn_again=1;', were.split('}else{', 1)[1])
        self.assertNotIn('AW_CombatWornAgain', (src / 'aw_combat.h').read_text(encoding='utf-8'))
        worn = c_body(combat, 'static void worn_bound(slot_t *s) {')
        # (MWSCRIPT-ADDITEM-NO-EQUIP-68, v0.0.74: every slot of the set its record wears, worked out by the record,
        # aw_actorstate.c AW_ActorWornChange, the catalogue's rating first; tests/test_actorstate.py WornSetTests)
        change = c_body((src / 'aw_actorstate.c').read_text(encoding='utf-8'), 'int AW_ActorWornChange(')
        # OpenMW's slot weights and the hit slots' order (aw_inventory.c AW_InventoryHitSlot)
        for part in ('{AW_ACTOR_SLOT_CUIRASS,0,.3f}', '{AW_ACTOR_SLOT_HELMET,1,.1f}', '{AW_ACTOR_SLOT_BOOTS,3,.1f}',
                     '{AW_ACTOR_SLOT_LGAUNTLET,6,.05f}', '{AW_ACTOR_SLOT_RGAUNTLET,7,.05f}', '{AW_ACTOR_SLOT_LEFT,8,.1f}',
                     # what the slot gave: the piece its sheet was made with there, else the unarmoured rating; what
                     # it gives now: its record's worn set, its bound pieces on top
                     '(void)AW_ActorSheetSlots(a,sheet);', '(void)AW_ActorWornSlots(a,now);',
                     'if(before<0)before=unarmored;',
                     'out->armor+=piece[k].weight*(after-before);'):
            self.assertIn(part, change)
        for part in ('AW_ActorWornChange(a,s->f.skills,AW_CombatUnarmoredRating(&aw_combat_settings,&s->f),one_hand,',
                     # applied as a change of the sheet's own rating, taken back whole when the pieces go
                     's->f.armor+=w.armor-s->bound_armor;s->bound_armor=w.armor;',
                     's->f.hit_classes=(s->f.hit_classes&~leaving)|(s->bound_hits_own&leaving);',
                     # a bound shield (or another worn one) blocks, whole when it came; its own shield back at the end
                     's->f.shield_health=s->f.shield_health_max=(float)it.health;s->shield_item=(short)w.shield;',
                     's->f.shield=s->own_shield;s->f.shield_class=s->own_shield_class;'):
            self.assertIn(part, worn)
        # a piece's rating by the catalogue: its armour x its class's skill / iBaseArmorSkill, its own when weightless
        value = c_body(host, 'static float armour_value_of(')
        self.assertIn('return it.weight>0?(float)it.armor*skills[class_skill[it.shield_class]]/(float)it.armor_skill_base:'
                      '(float)it.armor;', value)
        self.assertIn('aw_combat_armour_value=armour_value_of;', host)
        # the console counts them (dbg cast spell list, dbg combat)
        self.assertIn('%lu put bound armour on or off', c_body(host, 'static void bound_actors_report('))
        self.assertIn('Bound items: a bound weapon taken up %lu times;', combat)

    def test_the_engine_gives_them_each_frame_and_refuses_their_drop(self):
        src = ROOT / 'engine/aga/src'
        cast = (src / 'aw_cast.c').read_text(encoding='utf-8')
        inv = (src / 'aw_inventory.c').read_text(encoding='utf-8')
        # once a frame beside the worn items' constant effects; a New Game or a load starts it again
        self.assertIn('if(cast_on){worn_frame();bound_frame();}', c_body(cast, 'void AW_CastFrame('))
        frame = c_body(cast, 'static void bound_frame(')
        self.assertIn('int fresh=!bound_started || AW_EffectsGeneration()!=bound_generation;', frame)
        # the host: the active effects, the catalogue, the window's equip refusals, the game settings, the combat's
        # equipment store, the effect ended, the weapon drawn, the saved game's facts; filled in code at its first use
        # (no table of these addresses is data of aw_cast.c: tests/test_trap_cast_native.py links it without them)
        made = c_body(cast, 'static const aw_bound_host_t *bound_host_of(')
        for part in ('bound_host.read=AW_InventoryRead;', 'bound_host.can_equip=AW_InventoryCanEquip;',
                     'bound_host.text=bound_text;', 'bound_host.changing=bound_changing;',
                     'bound_host.refused=bound_refused;', 'bound_host.drawn=bound_drawn;',
                     'bound_host.fact_get=bound_fact_get;', 'bound_host.fact_set=bound_fact_set;',
                     'bound_host.active=bound_active;'):
            self.assertIn(part, made)
        self.assertNotIn('static const aw_bound_host_t bound_host=', cast)
        self.assertIn('AW_BoundStep(&aw_state,bound_host_of(),fresh)', frame)
        self.assertIn('return aw_state_fact_get?aw_state_fact_get(id,out):0;', c_body(cast, 'static int bound_fact_get('))
        self.assertIn('return aw_state_fact_set?aw_state_fact_set(id,value):0;', c_body(cast, 'static int bound_fact_set('))
        self.assertIn('AW_EffectsEnd(NULL,AW_ACTOR_PLAYER_REF,effect)', c_body(cast, 'static void bound_refused('))
        self.assertIn('ready=0;if(goal)goal->_float=1;', c_body(cast, 'static void bound_drawn('))
        # the drop refused with the original's line
        self.assertIn('aw_inventory_bound_refusal=bound_drop;', c_body(cast, 'void AW_CastFrame('))
        drop = c_body(cast, 'static const char *bound_drop(')
        self.assertIn('AW_LevelupGameText("sBarterDialog12",bound_line,sizeof(bound_line))', drop)
        self.assertIn('"You cannot drop summoned items!"', drop)
        self.assertIn('if(item && aw_inventory_bound_refusal && (bound=aw_inventory_bound_refusal(item->id))!=NULL)'
                      '{drop_reason=bound;return 0;}', c_body(inv, 'int AW_InventoryDropHere('))
        # built into the engine and shipped
        self.assertIn(' aw_bound.c ', (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))
        files = (ROOT / 'tools/release-files.json').read_text(encoding='utf-8')
        self.assertIn('"engine/aga/src/aw_bound.c"', files)
        self.assertIn('"engine/aga/src/aw_bound.h"', files)
        self.assertIn('"tests/aga_bound_save_test.c"', files)

    @unittest.skipUnless(NATIVE, 'the fixture needs a Linux C compiler (the project containers)')
    def test_the_save_keeps_the_bound_state(self):
        # OpenMW 0.53 mwworld/player.cpp setPreviousItem 429-441 (written 308, read 406): the remembered item is part of
        # the saved game. Here: the real rule, inventory rules, change list and save codec (tests/aga_bound_save_test.c);
        # a game saved, the rule's memory forgotten, the save loaded, the effect ended
        sys.path.insert(0, str(ROOT / 'tests'))
        from test_aga_native_source import NativeSourceTests
        src = ROOT / 'engine/aga/src'
        with tempfile.TemporaryDirectory(prefix='aw-magic-parity-bound-save-') as tmp:
            out = Path(tmp) / 'out.txt'
            NativeSourceTests.compile_run(self, 'aga_bound_save_test.c',
                                          [src / n for n in ('aw_bound.c', 'aw_ledger.c', 'aw_ledger_drops.c',
                                                             'aw_save_codec.c', 'aw_story.c', 'aw_state.c',
                                                             'aw_inventory.c')],
                                          defines=['AW_INVENTORY_RULES_ONLY'],
                                          cflags=['-Wall', '-Wextra', '-Werror', '-Wno-unused-function',
                                                  '-Wno-unused-parameter', '-fsanitize=undefined,address',
                                                  '-fno-sanitize-recover=all'],
                                          arguments=[str(out)])
            lines = out.read_text(encoding='ascii').splitlines()
        self.assertEqual(lines, [
            # A: saved while it lasts, the bound dagger carried and worn, the iron dagger's id hash kept; loaded as it
            # was (nothing given again); at its end the iron dagger is worn again and the fact goes
            'A save 1 1 Bound_Dagger item', 'A load 0 1 Bound_Dagger item same', 'A end 1 0 iron dagger 1 none',
            # B: saved after its end, before its dagger went: the dagger goes at the load, the iron dagger worn
            'B save 1 1 Bound_Dagger item', 'B load 1 0 iron dagger none same', 'B end 0 0 iron dagger 1 none',
            # C: the hand was empty: at its end the dagger goes and the hand stays empty
            'C save 1 1 Bound_Dagger empty', 'C load 0 1 Bound_Dagger empty same', 'C end 1 0 - 0 none',
            # D: the iron dagger given away while it lasts: nothing is worn at its end
            'D save 1 1 Bound_Dagger item', 'D load 0 1 Bound_Dagger item same', 'D end 1 0 - 0 none',
            # the controls, nothing kept (the rule of bcb683917): A's iron dagger is not worn again, B's dagger stays
            'A0 save 1 1 Bound_Dagger none', 'A0 load 0 1 Bound_Dagger none same', 'A0 end 1 0 - 1 none',
            'B0 save 1 1 Bound_Dagger none', 'B0 load 0 1 Bound_Dagger none same', 'B0 end 0 1 Bound_Dagger 1 none',
            'done'])

    def test_a_bound_item_is_put_nowhere_given_to_no_one_and_never_sold(self):
        # OpenMW 0.53: mwgui/itemtransfer.hpp 33-36 (a container), companionwindow.cpp 85-88 (a companion),
        # draganddrop.cpp 107-113 (any other place), each with sBarterDialog12; tradeitemmodel.cpp 193-195 (never
        # offered for sale). The put's refusal itself runs in tests/aga_container_strip_test.c
        src = ROOT / 'engine/aga/src'
        inv = (src / 'aw_inventory.c').read_text(encoding='utf-8')
        self.assertIn('const char *AW_InventoryBoundLine(const char *id){return id && aw_inventory_bound_refusal?'
                      'aw_inventory_bound_refusal(id):NULL;}', inv)
        put = c_body(inv, 'int AW_ContainerPut(')
        self.assertIn('if(AW_InventoryBoundLine(item.id)){if(why)*why="bound";return 0;}', put)
        self.assertLess(put.index('AW_InventoryBoundLine'), put.index('AW_ContainerChange'))
        # the strip's put: into a container, a companion's share or a body, the original's line shown, nothing moved
        act = c_body((src / 'aw_cstrip.c').read_text(encoding='utf-8'), 'static void strip_act(')
        self.assertIn('}else if((bound=AW_InventoryBoundLine(e->id))!=NULL){', act)
        self.assertIn('AW_UISubtitle(strip->title,bound,3);', act)
        self.assertLess(act.index('AW_InventoryBoundLine(e->id)'), act.index('share_move(e->id,amount,1,&why)'))
        # BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: the Barter window's player grid lists it, as OpenMW's player side
        # (inventorywindow.cpp 173, a trade model with no merchant, filters nothing), and refuses it when chosen with
        # sBarterDialog9 (inventorywindow.cpp 304-310), before any count; the merchant's own stock is not asked
        dial = (src / 'aw_dialwin.c').read_text(encoding='utf-8')
        sell = c_body(dial, 'static int bw_fill(')
        self.assertNotIn('AW_InventoryBoundLine(tmp[i].id))continue;', sell)
        self.assertIn('it->refused=AW_InventoryBoundLine(tmp[i].id)?AW_BW_REFUSE_SUMMONED:', sell)
        self.assertIn('bw_word(it->refused==AW_BW_REFUSE_SUMMONED?BWT_SUMMONED:BWT_NOT_BOUGHT)',
                      c_body(dial, 'static void bw_refuse('))
        # the inventory window's drop says the original's line, not the plain refusal
        drop = c_body((src / 'aw_worldui.c').read_text(encoding='utf-8'), 'static void inventory_action(')
        self.assertIn('if(!ok && (bound=AW_InventoryBoundLine(item->id))!=NULL)', drop)
        self.assertIn('Q_strcpy_bounded(inventory->message,bound,sizeof(inventory->message));', drop)
        # the fixtures that link those files without aw_inventory.c: no item bound
        self.assertIn('WEAK const char *AW_InventoryBoundLine(const char *id){(void)id;return NULL;}',
                      (ROOT / 'tests/aga_hook_stubs.c').read_text(encoding='utf-8'))


DETECT_HARNESS = r'''
#include <stdio.h>
#include "aw_detect.h"
static void one(float m,int were,float x,float y,float z,int creature,int dead,int disabled){
    static const float at[3]={100,200,300};
    aw_detect_actor_t a;
    a.position[0]=at[0]+x;a.position[1]=at[1]+y;a.position[2]=at[2]+z;
    a.creature=(unsigned char)creature;a.dead=(unsigned char)dead;a.disabled=(unsigned char)disabled;
    printf("%d",AW_DetectCreature(at,m,were,&a));
}
static void item(float m,float x,int disabled,int has,int want){
    static const float at[3]={100,200,300};
    float p[3];
    p[0]=at[0]+x;p[1]=at[1];p[2]=at[2];
    printf("%d",AW_DetectItem(at,m,p,disabled,has,want));
}
int main(void){
    static const float at[3]={0,0,0};
    printf("%.1f %.1f %.1f %.1f %.1f\n",AW_DetectRange(50),AW_DetectRange(1),AW_DetectRange(2.5f),AW_DetectRange(0),
           AW_DetectRange(-5));
    /* the range's edge on each axis: 1099 in, 1100 out (worldimp.cpp: length2 >= the range squared is out) */
    one(50,0,1099,0,0,1,0,0);one(50,0,1100,0,0,1,0,0);one(50,0,0,-1099,0,1,0,0);one(50,0,0,-1100,0,1,0,0);
    one(50,0,0,0,1099,1,0,0);one(50,0,0,0,1100,1,0,0);printf(" ");
    /* in three dimensions: 600,600,600 is 1039.2 away, 700,700,700 is 1212.4 */
    one(50,0,600,600,600,1,0,0);one(50,0,700,700,700,1,0,0);printf(" ");
    /* dead, disabled, a person, none at magnitude 0 even next to it */
    one(50,0,10,0,0,1,1,0);one(50,0,10,0,0,1,0,1);one(50,0,10,0,0,0,0,0);one(0,0,0,0,0,1,0,0);one(-5,0,0,0,0,1,0,0);
    printf(" ");
    /* a werewolf: people, alive and enabled, and no creature */
    one(50,1,10,0,0,0,0,0);one(50,1,10,0,0,1,0,0);one(50,1,10,0,0,0,1,0);one(50,1,10,0,0,0,0,1);printf(" ");
    /* a small magnitude: 1 foot is 22 units */
    one(1,0,21,0,0,1,0,0);one(1,0,22,0,0,1,0,0);printf(" %d\n",AW_DetectCreature(at,50,0,NULL));
    /* the kind: the live record's first, then the ambient slot's, then the model's (a creature's is progs/c_*, its
     * skeletal form progs/c_*_k.mdl, a person's progs/n_*); never the entity's class */
    printf("%d%d%d%d%d%d%d%d%d\n",AW_DetectKindCreature(1,-1,NULL),AW_DetectKindCreature(0,1,"progs/c_6b3c0a7f2e11.mdl"),
           AW_DetectKindCreature(-1,1,"progs/n_fargoth.mdl"),AW_DetectKindCreature(-1,0,"progs/c_6b3c0a7f2e11.mdl"),
           AW_DetectKindCreature(-1,-1,"progs/c_6b3c0a7f2e11.mdl"),AW_DetectKindCreature(-1,-1,"progs/c_9d8917efa100_k.mdl"),
           AW_DetectKindCreature(-1,-1,"progs/n_fargoth.mdl"),AW_DetectKindCreature(-1,-1,"progs/player.mdl"),
           AW_DetectKindCreature(-1,-1,NULL));
    /* Detect Key and Detect Enchantment (worldimp.cpp 3368-3369 enabled, 3437-3440 the kind): the range's edge, the
     * other kind, both kinds held, disabled, none at magnitude 0 or when no kind is asked, 1 foot, no place */
    item(50,1099,0,AW_DETECT_HAS_KEY,AW_DETECT_HAS_KEY);item(50,1100,0,AW_DETECT_HAS_KEY,AW_DETECT_HAS_KEY);
    item(50,10,0,AW_DETECT_HAS_ENCHANTMENT,AW_DETECT_HAS_KEY);
    item(50,10,0,AW_DETECT_HAS_KEY|AW_DETECT_HAS_ENCHANTMENT,AW_DETECT_HAS_ENCHANTMENT);
    item(50,10,1,AW_DETECT_HAS_KEY,AW_DETECT_HAS_KEY);item(0,0,0,AW_DETECT_HAS_KEY,AW_DETECT_HAS_KEY);
    item(50,10,0,AW_DETECT_HAS_KEY,0);item(1,21,0,AW_DETECT_HAS_ENCHANTMENT,AW_DETECT_HAS_ENCHANTMENT);
    item(1,22,0,AW_DETECT_HAS_ENCHANTMENT,AW_DETECT_HAS_ENCHANTMENT);
    printf(" %d\n",AW_DetectItem(at,50,NULL,0,AW_DETECT_HAS_KEY,AW_DETECT_HAS_KEY));
    /* the effects' numbers (components/esm3/loadmgef.cpp's order) and the kinds' order on the map (mapwindow.cpp
     * 723-725: creatures, keys, enchantments) */
    printf("%d %d %d %d %d %d\n",AW_EFFECT_DETECT_ANIMAL,AW_EFFECT_DETECT_ENCHANTMENT,AW_EFFECT_DETECT_KEY,
           AW_DETECT_ANIMAL,AW_DETECT_KEY,AW_DETECT_ENCHANTMENT);
    return 0;
}
'''


class DetectAnimalTests(unittest.TestCase):
    """NIGHT-EYE-DETECT-NO-EFFECT-71: Detect Animal marks the creatures it detects on the map. OpenMW 0.53
    mwworld/worldimp.cpp listDetectedReferences 3445-3467 (the range is the summed Detect Animal magnitude in feet,
    feetToGameUnits 3469-3474: 22 units a foot), its visitor 3354-3443 (nearer than the range in three dimensions,
    enabled, a creature, or a person while the detector is a werewolf, alive), mwgui/mapwindow.cpp addDetectionMarkers
    547-582 (the marks above the fog) and 592-598 (the list made again every 0.25 s)."""

    @unittest.skipUnless(NATIVE, 'the harness needs a Linux C compiler (the project containers)')
    def test_the_rule_by_openmw_numbers(self):
        src = ROOT / 'engine/aga/src'
        tmp = Path(tempfile.mkdtemp(prefix='aw-magic-parity-detect-'))
        try:
            (tmp / 'h.c').write_text(DETECT_HARNESS, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', '-DAW_DETECT_RULES_ONLY',
                                    '-I' + str(src), str(tmp / 'h.c'), str(src / 'aw_detect.c'), '-lm',
                                    '-o', str(tmp / 'h')], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], capture_output=True, text=True, check=True).stdout.splitlines()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertEqual(out, ['1100.0 22.0 55.0 0.0 0.0', '101010 10 00000 1000 10 0', '101011000', '100100010 0',
                               '64 65 66 0 1 2'])

    @unittest.skipUnless(NATIVE, 'the fixture needs a Linux C compiler (the project containers)')
    def test_the_real_list_marks_a_spawned_creature_beside_the_player(self):
        # the session of 8 December 2026: two scribs spawned beside the player with Detect Animal 100 on him, 71 people
        # and creatures looked at, 0 marked: every placed or spawned actor is an aw_npc, and the list took a creature by
        # the class aw_creature. Here the real list (aw_detect.c) over the entities a game holds
        # (tests/aga_detect_marks_test.c): a creature by its record, its slot or its model, never by its class
        sys.path.insert(0, str(ROOT / 'tests'))
        from test_aga_native_source import NativeSourceTests
        NativeSourceTests.compile_run(self, 'aga_detect_marks_test.c', [ROOT / 'engine/aga/src/aw_detect.c'],
                                      cflags=['-Wall', '-Wextra', '-Werror', '-Wno-unused-function',
                                              '-Wno-unused-parameter', '-fsanitize=undefined,address',
                                              '-fno-sanitize-recover=all'])
        self.assertIn('"tests/aga_detect_marks_test.c"', (ROOT / 'tools/release-files.json').read_text(encoding='utf-8'))

    def test_the_map_draws_the_marks_of_the_player_now(self):
        src = ROOT / 'engine/aga/src'
        det = (src / 'aw_detect.c').read_text(encoding='utf-8')
        marks = c_body(det, 'int AW_DetectMarks(float (*out)[3],unsigned char *kind,int max){')
        # the player's Detect Animal, his always-active spells and worn items included
        self.assertIn('aw_combat_effect_magnitude(sv_player,AW_EFFECT_DETECT_ANIMAL)', marks)
        # the loaded people and creatures (a body is aw_corpse: dead), in original units, their death and placement
        self.assertIn('if(strcmp(c,"aw_npc") && strcmp(c,"aw_creature"))continue;', marks)
        # a creature by its record, its slot or its model: every placed or spawned actor is an aw_npc (the session of
        # 8 December 2026 marked none with the class test)
        self.assertIn('a.creature=(unsigned char)AW_DetectKindCreature(r?(int)r->kind:-1,'
                      'aw_actor_creature?aw_actor_creature(e):-1,', re.sub(r'\n\s+', '', marks))
        self.assertNotIn('aw_creature");', marks.split('continue;', 2)[-1])
        self.assertIn('a.position[k]=e->v.origin[k]/AW_MOVE_UNIT_SCALE;', marks)
        self.assertIn('at[k]=p->v.origin[k]/AW_MOVE_UNIT_SCALE;', marks)
        # dead as the original's isDead() (worldimp.cpp 3434-3435): a fight's body by its fight slot (a kill leaves the
        # entity an aw_npc with its reference; a spawned one has no live record), a record marked dead: the one reading
        # (aw_actorhealth.c AW_ActorIsDead, ACTOR-HEALTH-STATES-74); an actor's entity health is never read
        self.assertIn('a.dead=AW_ActorIsDead(e);', marks)
        self.assertNotIn('v.health', marks)
        self.assertIn('a.disabled=ref && AW_ObjectDisabled(ref);', marks)
        self.assertIn('werewolf=aw_worldui_werewolf && aw_worldui_werewolf();', marks)
        self.assertIn('if(!AW_DetectCreature(at,magnitude,werewolf,&a))continue;', marks)
        # the host hands it to the map
        host = (src / 'aw_mwhost.c').read_text(encoding='utf-8')
        self.assertIn('#include "aw_detect.h"', host)
        self.assertIn('aw_worldui_detected=AW_DetectMarks;', host)
        # the read-back for a session: "dbg cast spell list" prints the last list's numbers and its marks by reference
        # and place (a hook: NULL in the fixtures; the lines: tests/aga_detect_marks_test.c)
        self.assertIn('aw_cast_detect_report=AW_DetectReport;', host)
        self.assertIn('counts[1]=counts[2]=counts[3]=0;', marks)
        spells = c_body((src / 'aw_cast.c').read_text(encoding='utf-8'), 'static void spell_command(int A){')
        self.assertIn('if(aw_cast_detect_report)aw_cast_detect_report();', spells)
        # the map: the list made again every 0.25 s, the marks on the local map and the map window's local view,
        # after the doors (above the fog: the fog is drawn before them)
        ui = (src / 'aw_worldui.c').read_text(encoding='utf-8')
        self.assertIn('int (*aw_worldui_detected)(float (*out)[3],unsigned char *kind,int max);', ui)
        refresh = c_body(ui, 'static void detect_refresh(void){')
        self.assertIn('now-detect_made<.25)return;', refresh)
        self.assertIn('detect_count=aw_worldui_detected?aw_worldui_detected(detect_at,detect_kind,DETECT_MARKS):0;',
                      refresh)
        local = c_body(ui, 'static void local_draw(')
        self.assertIn('detect_refresh();', local)
        self.assertLess(local.index('door_marker('), local.index('detect_mark(mx,my,detect_kind[i]);'))
        whole = c_body(ui, 'static void map_draw(')
        self.assertIn('if(in_game)detect_refresh();', whole)
        self.assertLess(whole.index('door_marker('), whole.index('detect_mark(view_x+'))
        # built and shipped
        self.assertIn(' aw_bound.c aw_detect.c aw_mwvm.c aw_mwhost.c ',
                      (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))
        files = (ROOT / 'tools/release-files.json').read_text(encoding='utf-8')
        self.assertIn('"engine/aga/src/aw_detect.c"', files)
        self.assertIn('"engine/aga/src/aw_detect.h"', files)


def misc(ident, flags):
    """A misc item record: its MCDT holds the weight, the value and the flags (1 the key flag)."""
    return record('MISC', sub('NAME', z(ident)) + sub('FNAM', z(ident.replace('_', ' ').title())) +
                  sub('MCDT', struct.pack('<fii', 0.1, 5, flags)))


def key_master():
    """A master with five misc items and two cells: a chest whose lock names key_named_by_lock (by another case), a door
    whose reference is deleted naming key_deleted_ref, a door without a lock, and a deleted cell whose door names
    key_deleted_cell."""
    cell = (sub('NAME', z('Test Cell')) + sub('DATA', struct.pack('<Iii', 1, 0, 0)) +
            sub('FRMR', struct.pack('<I', 1)) + sub('NAME', z('chest_small_01')) + sub('KNAM', z('Key_Named_By_Lock')) +
            sub('FRMR', struct.pack('<I', 2)) + sub('NAME', z('door_01')) + sub('KNAM', z('key_deleted_ref')) +
            sub('DELE', struct.pack('<I', 0)) +
            sub('FRMR', struct.pack('<I', 3)) + sub('NAME', z('door_02')))
    gone = (sub('NAME', z('Gone Cell')) + sub('DATA', struct.pack('<Iii', 1, 0, 0)) + sub('DELE', struct.pack('<I', 0)) +
            sub('FRMR', struct.pack('<I', 4)) + sub('NAME', z('door_03')) + sub('KNAM', z('key_deleted_cell')))
    return (misc('key_flagged', 1) + misc('key_named_by_lock', 0) + misc('key_deleted_ref', 0) +
            misc('key_deleted_cell', 0) + misc('misc_plate', 0) + record('CELL', cell) + record('CELL', gone))


class DetectKeyEnchantmentTests(unittest.TestCase):
    """NIGHT-EYE-DETECT-NO-EFFECT-71: Detect Key and Detect Enchantment mark what they detect on the map. OpenMW 0.53
    mwworld/worldimp.cpp listDetectedReferences 3445-3467 and its visitor 3354-3443 (a key: mwclass/misc.cpp isKey, the
    misc record's key flag, which mwworld/esmstore.cpp 599-605 sets on every misc record a placed reference that is not
    deleted names as its lock's key, readRefs 41-78; an enchanted thing: getEnchantment not empty; an actor, alive or
    dead, and a container by what they hold, a placed item by itself), mwgui/mapwindow.cpp 723-725 (the marks:
    creatures, keys, enchantments). The engine's lists: tests/aga_detect_marks_test.c (the actors and the order) and
    tests/aga_focus_pickup_test.c (the room's placed items and containers)."""

    def test_a_key_by_its_flag_or_by_a_lock(self):
        import item_keys
        locks = item_keys.lock_keys(key_master())
        self.assertEqual(locks, {'key_named_by_lock'})
        def mcdt(flags):
            return struct.pack('<fii', 0.1, 5, flags)
        self.assertTrue(item_keys.is_key('MISC', mcdt(1), 'key_flagged', locks))
        self.assertTrue(item_keys.is_key('MISC', mcdt(0), 'Key_Named_By_Lock', locks))
        self.assertTrue(item_keys.is_key('MISC', b'', 'key_named_by_lock', locks))
        for kind, data, ident in (('MISC', mcdt(0), 'key_deleted_ref'), ('MISC', mcdt(0), 'key_deleted_cell'),
                                  ('MISC', mcdt(0), 'misc_plate'), ('MISC', mcdt(2), 'misc_plate'),
                                  ('MISC', b'', 'misc_plate'), ('BOOK', mcdt(1), 'key_flagged'),
                                  ('WEAP', mcdt(0), 'key_named_by_lock')):
            self.assertFalse(item_keys.is_key(kind, data, ident, locks), (kind, data, ident))
        # the catalogue's flag is the engine's (a misc row only: aw_inventory.c refuses it on any other)
        self.assertEqual(item_keys.FLAG_KEY, 1024)
        self.assertIn('#define AW_INV_KEY 1024U', (ROOT / 'engine/aga/src/aw_inventory.h').read_text(encoding='utf-8'))
        self.assertIn('((value.flags&AW_INV_KEY) && value.category!=AW_INV_MISC)',
                      (ROOT / 'engine/aga/src/aw_inventory.c').read_text(encoding='utf-8'))
        self.assertIn('"tools/item_keys.py"', (ROOT / 'tools/release-files.json').read_text(encoding='utf-8'))

    def test_the_catalogue_flags_the_keys(self):
        import prepare_inventory
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / 'Morrowind.esm').write_bytes(key_master())
            with mock.patch.object(prepare_inventory, 'resolve_data_files', return_value=base):
                report = prepare_inventory.prepare(base, base / 'id1', palette=b'\0' * 768, models=False)
            catalogue = (base / 'id1/inventory/items.awi').read_bytes()
        self.assertEqual(catalogue[:4], b'AWI2')
        flags = {}
        for k in range(struct.unpack_from('<I', catalogue, 4)[0]):
            row = catalogue[8 + 512 * k:8 + 512 * (k + 1)]
            flags[row[:64].split(b'\0')[0].decode()] = struct.unpack_from('<I', row, 180)[0]
        self.assertEqual({ident for ident, value in flags.items() if value & 1024}, {'key_flagged', 'key_named_by_lock'})
        self.assertIn('misc_plate', flags)
        self.assertEqual((report['keys'], report['keys_named_by_a_lock_only']), (2, 1))

    def test_the_key_rule_is_read_by_the_catalogue_stage_only(self):
        # the stages that read the item records without writing the catalogue (the item models, the actor table) do not
        # reach tools/item_keys.py: prepare_inventory.py imports it inside prepare(), never at its top
        import ast
        tree = ast.parse((ROOT / 'tools/prepare_inventory.py').read_text(encoding='utf-8'))
        top = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))]
        self.assertFalse([node for node in top if getattr(node, 'module', None) == 'item_keys' or
                          any(alias.name == 'item_keys' for alias in node.names)])
        prepare = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'prepare')
        self.assertTrue([node for node in ast.walk(prepare) if isinstance(node, ast.ImportFrom) and
                         node.module == 'item_keys'])

    def test_the_lists_and_the_map(self):
        src = ROOT / 'engine/aga/src'
        det = (src / 'aw_detect.c').read_text(encoding='utf-8')
        marks = c_body(det, 'int AW_DetectMarks(float (*out)[3],unsigned char *kind,int max){')
        # the player's Detect Key and Detect Enchantment (his spells, potions and worn items summed)
        self.assertIn('items[0]=aw_combat_effect_magnitude(sv_player,AW_EFFECT_DETECT_KEY);', marks)
        self.assertIn('items[1]=aw_combat_effect_magnitude(sv_player,AW_EFFECT_DETECT_ENCHANTMENT);', marks)
        # kept while the world stands still, made again when it could not read every placed item's record
        self.assertIn('kept_made=!item_counts[8];', marks)
        listing = c_body(det, 'static void item_list(')
        # the people and creatures, alive or dead, and the bodies, by what they hold; then the places' part
        self.assertIn('if(strcmp(c,"aw_npc") && strcmp(c,"aw_creature") && strcmp(c,"aw_corpse"))continue;', listing)
        self.assertNotIn('AWL_DEAD', listing)
        self.assertIn('AW_InventoryDetect(p->v.origin,AW_DetectRange(widest)*AW_MOVE_UNIT_SCALE,want,item_visit,&l,seen);',
                      listing)
        # each kind by its own range
        visit = c_body(det, 'static void item_visit(')
        self.assertIn('AW_DetectItem(l->at,l->magnitude[0],position,0,has,AW_DETECT_HAS_KEY)', visit)
        self.assertIn('AW_DetectItem(l->at,l->magnitude[1],position,0,has,AW_DETECT_HAS_ENCHANTMENT)', visit)
        inv = (src / 'aw_inventory.c').read_text(encoding='utf-8')
        bits = c_body(inv, 'int AW_InventoryDetectBits(')
        self.assertIn('(item.enchantment[0]?AW_DETECT_HAS_ENCHANTMENT:0)', bits)
        self.assertIn('((item.flags&AW_INV_KEY)?AW_DETECT_HAS_KEY:0)', bits)
        places = c_body(inv, 'int AW_InventoryDetect(')
        self.assertIn('if(!detect_near(at,range,place) || AW_ObjectDisabled(row->reference))continue;', places)
        self.assertIn('count=AW_ContainerContents(row->reference,items,AW_CONTAINER_ITEMS,NULL);', places)
        self.assertIn('if(reads>=AW_INVENTORY_DETECT_READS){seen[3]++;continue;}', places)
        # the map draws each kind in its colour
        mark = c_body((src / 'aw_worldui.c').read_text(encoding='utf-8'), 'static void detect_mark(')
        self.assertIn('kind==AW_DETECT_KEY?AW_UIColor(240,208,64):kind==AW_DETECT_ENCHANTMENT?AW_UIColor(96,128,255):', mark)
        # the room's fixture runs AW_InventoryDetect (tests/test_aga_native_source.py compiles and runs it)
        self.assertIn('AW_InventoryDetect(entities[1].v.origin,range,want,detect_visit,NULL,seen)',
                      (ROOT / 'tests/aga_focus_pickup_test.c').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
