# SPDX-License-Identifier: GPL-3.0-only
"""NPC-PARTS-RUNTIME-59 step S2 (v0.0.72): every placed person's recipe with the record's own head and hair, the
heads and hairs of the game's NPCs in the part library, the body's method as a build switch, and the bodies' methods
measured as a build report (tools/npc_body_recipes.py, tools/prepare_player_parts.py npc_heads, engine
aw_player_parts.c J and L lines, tools/npc_body_methods.py).

Before: the recipe tables held the residents the engine could draw from parts in v0.0.59 only (no woman of a human
race, no resident of the towns' own maps or of the actor table) and named a helmet's part as the head and nothing as
the hair, so a body whose helmet was taken would be drawn with the race's first face (NPC-RECIPE-HELMET-AS-HEAD-72).
On small synthetic records and maps; no game data in the repo."""
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

import npc_body_recipes as nbr  # noqa: E402
import npc_body_methods as nbm  # noqa: E402
import npc_recipes  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'


def z(text):
    return text.encode('cp1252') + b'\0'


def helmeted_guard():
    """mwad.npc.outfit's appearance of a guard in a helmet: slot 0 is the helmet's part, slot 1 is covered."""
    return {'id': 'test guard', 'race': 'dark elf', 'female': False,
            'parts': [{'slot': 0, 'id': 'a_test_helm'}, {'slot': 3, 'id': 'a_test_cuirass'}],
            'equipment': [{'item': 'test_helm', 'kind': 'ARMO'}, {'item': 'test_cuirass', 'kind': 'ARMO'}]}


class RecipeLineTests(unittest.TestCase):
    def test_a_helmeted_person_keeps_its_own_head_and_hair(self):
        app = helmeted_guard()
        line = nbr.recipe_line(app, 'b_n_dark elf_m_head_07', 'b_n_dark elf_m_hair_03')
        self.assertEqual(line, 'N test|guard dark|elf 0 b_n_dark|elf_m_head_07 b_n_dark|elf_m_hair_03 test_helm '
                               'test_cuirass')
        # BEFORE (the stages' line): the helmet's part as the head and no hair: the race's first face once it is taken
        old = npc_recipes.recipe_line(app).split(' ')
        self.assertEqual(old[4:6], ['a_test_helm', '-'])

    def test_the_record_names_the_head_and_hair(self):
        fields = [('NAME', z('test guard')), ('BNAM', z('B_N_Dark Elf_M_Head_07')), ('KNAM', z(''))]
        self.assertEqual(nbr.record_head_hair(fields), ('b_n_dark elf_m_head_07', ''))
        self.assertEqual(nbr.recipe_line(helmeted_guard(), 'b_n_dark elf_m_head_07', '').split(' ')[5], '-')

    def test_a_woman_of_a_human_race_gets_her_line(self):
        app = dict(helmeted_guard(), id='test lady', female=True, race='imperial', equipment=[])
        self.assertEqual(nbr.recipe_line(app, 'b_n_imperial_f_head_01', 'b_n_imperial_f_hair_02'),
                         'N test|lady imperial 1 b_n_imperial_f_head_01 b_n_imperial_f_hair_02')


class TablesTests(unittest.TestCase):
    def test_each_area_holds_its_own_people_and_the_directory_names_it(self):
        from prepare_area_tables import build_recipes, table_hashes
        lines = {'test guard': 'N test|guard dark|elf 0 b_h - test_helm', 'test lady': 'N test|lady imperial 1 b_f b_k'}
        tables = nbr.tables_of([(7, 'Test Guard'), (7, 'test lady'), (9, 'test lady'), (9, 'nobody')], lines)
        self.assertEqual(sorted(tables), [7, 9])
        self.assertEqual(len(table_hashes(tables[7])), 2)
        self.assertEqual(table_hashes(tables[9]), [npc_recipes.id_hash('test lady')])
        payload, report = build_recipes(tables)
        self.assertEqual(report['residents'], 2)
        found = {}
        aw = struct.unpack_from('<I', payload, 4)[0]
        for i in range(report['residents']):
            h, area = struct.unpack_from('<IH', payload, 16 + 12 * aw + 8 * i)
            found[h] = area
        self.assertEqual(found[npc_recipes.id_hash('test guard')], 0)       # the first area by key: 7

    def test_every_person_of_the_maps_and_the_table_has_a_place(self):
        tmp = Path(tempfile.mkdtemp(prefix='aw-body-recipes-'))
        try:
            maps = tmp / 'maps'
            maps.mkdir()

            def bsp(name, entities):
                text = ''.join('{\n%s}\n' % ''.join('"%s" "%s"\n' % kv for kv in e.items()) for e in entities).encode()
                (maps / name).write_bytes(struct.pack('<iii', 29, 12, len(text)) + text)
            bsp('room1.bsp', [{'classname': 'worldspawn'},
                              {'classname': 'aw_npc', 'aw_source_id': 'Test Guard', 'aw_ref': '10', 'model': 'x.mdl'},
                              {'classname': 'aw_corpse', 'aw_source_id': 'test lady', 'aw_ref': '11', 'model': 'y.mdl'},
                              {'classname': 'aw_npc', 'aw_source_id': 'mudcrab', 'aw_ref': '12', 'model': 'c.mdl'}])
            bsp('town.bsp', [{'classname': 'worldspawn'},
                             {'classname': 'aw_npc', 'aw_source_id': 'test lady', 'aw_ref': '555', 'model': 'y.mdl'},
                             {'classname': 'aw_npc', 'aw_source_id': 'test guard', 'aw_ref': '999', 'model': 'x.mdl'}])
            kinds = {'NPC_': {'test guard': [], 'test lady': []}}
            cells = [{'x': 1, 'y': -2, 'refs': [{'number': 555}, {'number': 556}]}]
            placements, counts = nbr.placements_of(tmp, kinds, cells, lambda name: 77 if name == 'room1' else None)
            from prepare_focus import exterior_key
            self.assertEqual(sorted(placements), sorted([(77, 'test guard'), (77, 'test lady'),
                                                         (exterior_key(1, -2), 'test lady')]))
            self.assertEqual((counts['room_rows'], counts['exterior_rows'], counts['creatures'], counts['no_area']),
                             (2, 1, 1, 1))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class PresentedDistrictTests(unittest.TestCase):
    """NPC-STRIP-ALL-72: a person of Mournhold's districts (an interior cell that behaves like an exterior, presented
    as an exterior block: tools/presented_exterior.py) has the area the presented world puts him in. Before, his
    reference was in no exterior cell of the masters: no area, no recipe, and his body kept its fused model when
    stripped (49 placements of the v0.0.72-dev1 image)."""

    def master(self):
        import presented_exterior as pe

        def sub(tag, data):
            return struct.pack('<4sI', tag.encode('ascii'), len(data)) + data

        def rec(tag, payload):
            return struct.pack('<4sIII', tag.encode('ascii'), len(payload), 0, 0) + payload
        hedr = struct.pack('<fI', 1.3, 0) + bytes(32) + bytes(256) + struct.pack('<I', 1)
        person = (sub('FRMR', struct.pack('<I', 4202005)) + sub('NAME', z('test lady')) +
                  sub('DATA', struct.pack('<6f', 1000.0, -2000.0, 50.0, 0, 0, 0)))
        other = (sub('FRMR', struct.pack('<I', 4202006)) + sub('NAME', z('test crate')) +
                 sub('DATA', struct.pack('<6f', 9000.0, 3000.0, 50.0, 0, 0, 0)))
        cell = rec('CELL', sub('NAME', z('Test District')) +
                   sub('DATA', struct.pack('<Iii', pe.INTERIOR | pe.BEHAVES_EXTERIOR, 0, 0)) + person + other)
        return rec('TES3', sub('HEDR', hedr)) + cell

    def test_a_district_person_has_the_area_the_presented_world_puts_him_in(self):
        import presented_exterior as pe
        from mwad.esm import records, subrecords
        master = self.master()
        refs = nbr.presented_refs(master)
        self.assertEqual(sorted(refs), ['4202005', '4202006'])
        presented, _ = pe.present(master)
        placed = {}
        for tag, _flags, payload in records(presented):
            if tag != 'CELL':
                continue
            subs = list(subrecords(payload))
            _bits, x, y = struct.unpack('<Iii', next(bytes(d) for t, d in subs if t == 'DATA' and len(d) == 12))
            for t, d in subs:
                if t == 'FRMR':
                    placed[str(struct.unpack('<I', bytes(d))[0])] = (x, y)
        # the very cell the presented master (and the frame maps made from it) puts each reference in
        self.assertEqual(refs, placed)
        self.assertEqual(nbr.presented_refs(struct.pack('<4sIII', b'TES3', 0, 0, 0)), {})   # the base game alone
        tmp = Path(tempfile.mkdtemp(prefix='aw-body-presented-'))
        try:
            (tmp / 'maps').mkdir()
            text = b'{\n"classname" "worldspawn"\n}\n{\n"classname" "aw_npc"\n"aw_source_id" "Test Lady"\n' \
                   b'"aw_ref" "4202005"\n"model" "progs/n_lady.mdl"\n}\n'
            (tmp / 'maps' / 'mh0000.bsp').write_bytes(struct.pack('<iii', 29, 12, len(text)) + text)
            kinds = {'NPC_': {'test lady': []}}
            from prepare_focus import exterior_key
            before, counts = nbr.placements_of(tmp, kinds, [], lambda name: None)
            self.assertEqual((before, counts['no_area']), ([], 1))
            after, counts = nbr.placements_of(tmp, kinds, [], lambda name: None, refs)
            self.assertEqual(after, [(exterior_key(*refs['4202005']), 'test lady')])
            self.assertEqual((counts['presented_rows'], counts['no_area']), (1, 0))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class MethodTests(unittest.TestCase):
    def test_the_switch_defaults_to_the_body_from_parts_and_refuses_what_is_not_built(self):
        # since v0.0.72-dev2 the default is method 2 (the maintainer's decision, 4 December 2026); 1 stays selectable
        old = os.environ.pop(nbr.METHOD_ENV, None)
        try:
            self.assertEqual(nbr.DEFAULT_METHOD, 2)
            self.assertEqual(nbr.method(), 2)
            self.assertEqual(nbr.method(1), 1)
            os.environ[nbr.METHOD_ENV] = '1'
            self.assertEqual(nbr.method(), 1)
            for n, why in ((3, 'not built'), (4, '1,024-face')):
                with self.assertRaises(ValueError) as caught:
                    nbr.method(n)
                self.assertIn(why, str(caught.exception))
            with self.assertRaises(ValueError):
                nbr.method(5)
        finally:
            os.environ.pop(nbr.METHOD_ENV, None)
            if old is not None:
                os.environ[nbr.METHOD_ENV] = old
        self.assertEqual(nbr.config_line(2), '')
        self.assertEqual(nbr.config_line(1), 'aw_npc_body_method 1')

    def test_only_a_method_but_the_default_writes_its_line(self):
        tmp = Path(tempfile.mkdtemp(prefix='aw-body-method-'))
        try:
            (tmp / 'default-game.cfg').write_bytes(b'aw_first 1')
            self.assertEqual(nbr.write_config(tmp, 2), '')
            self.assertEqual((tmp / 'default-game.cfg').read_bytes(), b'aw_first 1')
            self.assertEqual(nbr.write_config(tmp, 1), 'aw_npc_body_method 1')
            self.assertEqual((tmp / 'default-game.cfg').read_bytes(), b'aw_first 1\naw_npc_body_method 1\n')
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class NpcHeadsTests(unittest.TestCase):
    def kinds(self):
        def body(part, vampire=0, flags=0):
            return [('BYDT', bytes([part, vampire, flags, 0])), ('MODL', z('b\\test.nif'))]
        npc = lambda head, hair, female=0: [('RNAM', z('Dark Elf')), ('FLAG', struct.pack('<I', female)),  # noqa: E731
                                            ('BNAM', z(head)), ('KNAM', z(hair))]
        return {'NPC_': {'a': npc('b_n_dark elf_m_head_01', 'b_n_dark elf_m_hair_01'),
                         'b': npc('b_v_dark elf_m_head_01', 'b_n_dark elf_m_hair_09'),
                         'c': npc('a_test_helm_part', ''),
                         'd': npc('b_n_dark elf_f_barenziah', '', 1)},
                'BODY': {'b_n_dark elf_m_head_01': body(0), 'b_n_dark elf_m_hair_01': body(1),
                         'b_v_dark elf_m_head_01': body(0, vampire=1), 'b_n_dark elf_m_hair_09': body(1, flags=2),
                         'a_test_helm_part': body(1), 'b_n_dark elf_f_barenziah': body(0, flags=3)}}

    def test_the_npcs_own_heads_and_hairs_no_choice_offers(self):
        import prepare_player_parts as ppp
        races = [{'race': 'dark elf', 'female': False, 'skeleton': 'meshes/base_anim.nif', 'skin': {},
                  'heads': ['b_n_dark elf_m_head_01'], 'hairs': ['b_n_dark elf_m_hair_01'], 'weight': 1, 'height': 1},
                 {'race': 'dark elf', 'female': True, 'skeleton': 'meshes/base_anim.nif', 'skin': {},
                  'heads': [], 'hairs': [], 'weight': 1, 'height': 1}]
        self.assertEqual(ppp.npc_heads(self.kinds(), races), 3)
        self.assertEqual(races[0]['npc_heads'], ['b_v_dark elf_m_head_01'])      # a vampire's face
        self.assertEqual(races[0]['npc_hairs'], ['b_n_dark elf_m_hair_09'])      # a hair no choice offers
        self.assertEqual(races[1]['npc_heads'], ['b_n_dark elf_f_barenziah'])    # Barenziah's (not playable)
        # a head id that is no head part (a helmet's) is never a face; what the player is offered stays offered only
        self.assertNotIn('a_test_helm_part', races[0]['npc_heads'] + races[0]['npc_hairs'])
        need = ppp.needed_parts(self.kinds(), races, [])
        self.assertIn(('meshes/base_anim.nif', 0, 'b_v_dark elf_m_head_01'), need)
        models = {k: 'progs/parts/%02x/%010x.mdl' % (i, i) for i, k in enumerate(sorted(need))}
        text = ppp.recipe_text(races, [], models, {}, {}, {})
        lines = [line for line in text.splitlines() if line[:2] in ('H ', 'K ', 'J ', 'L ')]
        self.assertTrue(any(line.startswith('J dark|elf 0 b_v_dark|elf_m_head_01 ') for line in lines))
        self.assertTrue(any(line.startswith('L dark|elf 0 b_n_dark|elf_m_hair_09 ') for line in lines))
        self.assertFalse(any(line.startswith('H dark|elf 0 b_v_') for line in lines))   # never a player's choice


ASSEMBLY = r'''
#include <stdio.h>
#include <string.h>
#include "aw_player_parts.h"
static const char *text =
    "AWPP1\n"
    "T h progs/humanoid.awsk 18 9\n"
    "A h 0 view/parts_hm.txt\n"
    "R dark|elf 0 h 1.0000 1.0000\n"
    "J dark|elf 0 b_v_dark|elf_m_head_01 aaaaaaaaaaaa\n"
    "H dark|elf 0 b_n_dark|elf_m_head_01 111111111111\n"
    "H dark|elf 0 b_n_dark|elf_m_head_07 777777777777\n"
    "K dark|elf 0 b_n_dark|elf_m_hair_01 222222222222\n"
    "L dark|elf 0 b_n_dark|elf_m_hair_09 bbbbbbbbbbbb\n"
    "S dark|elf 0 3 333333333333\n";
static void show(const char *label,const char *head,const char *hair){
    aw_parts_body_t b;int i;
    if(!AW_PartsAssemble(text,(long)strlen(text),"dark elf",0,head,hair,NULL,0,&b)){printf("%s refused\n",label);return;}
    printf("%s",label);
    for(i=0;i<b.count;i++)printf(" %d=%s",b.slot[i],b.model[i]+12);
    printf("\n");
}
int main(void){
    show("default",NULL,NULL);
    show("chosen","b_n_dark elf_m_head_07","b_n_dark elf_m_hair_01");
    show("npc","b_v_dark elf_m_head_01","b_n_dark elf_m_hair_09");
    show("unknown","b_x_nobody","b_x_nobody");
    return 0;
}
'''


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class EngineAssemblyTests(unittest.TestCase):
    """aw_player_parts.c AW_PartsAssemble with the J and L lines: an NPC's own head or hair only when asked for."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-parts-npc-'))
        (cls.tmp / 'a.c').write_text(ASSEMBLY, encoding='utf-8')
        built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wshadow', '-fsanitize=undefined,address',
                                '-fno-sanitize-recover=all', '-I' + str(SRC), str(cls.tmp / 'a.c'),
                                str(SRC / 'aw_player_parts.c'), '-o', str(cls.tmp / 'a')], capture_output=True, text=True)
        assert built.returncode == 0, built.stdout + built.stderr
        r = subprocess.run([str(cls.tmp / 'a')], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        cls.out = dict(line.split(' ', 1) for line in r.stdout.splitlines())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_an_npcs_head_and_hair_only_when_asked_for(self):
        # the race's first head and hair stay the default although the J line comes first
        self.assertEqual(self.out['default'], '0=11/1111111111.mdl 1=22/2222222222.mdl 3=33/3333333333.mdl')
        self.assertEqual(self.out['chosen'], '0=77/7777777777.mdl 1=22/2222222222.mdl 3=33/3333333333.mdl')
        self.assertEqual(self.out['npc'], '0=aa/aaaaaaaaaa.mdl 1=bb/bbbbbbbbbb.mdl 3=33/3333333333.mdl')
        self.assertEqual(self.out['unknown'], self.out['default'])


class BodyMethodsReportTests(unittest.TestCase):
    def test_a_model_is_counted_as_the_loader_holds_it(self):
        tmp = Path(tempfile.mkdtemp(prefix='aw-body-methods-'))
        try:
            nv, nt, w, h = 6, 2, 16, 16
            head = struct.pack('<4si3f3ff3f8if', b'IDPO', 6, 1, 1, 1, 0, 0, 0, 1, 0, 0, 0, 1, w, h, nv, nt, 1, 0, 0, 1.0)
            body = struct.pack('<i', 0) + bytes(w * h) + bytes(12 * nv + 16 * nt) + struct.pack('<i', 0) + bytes(
                8 + 16 + 4 * nv) + bytes(100)
            (tmp / 'm.mdl').write_bytes(head + body)
            facts = nbm.model_facts(tmp, 'm.mdl', {})
            self.assertEqual((facts['faces'], facts['verts'], facts['skin']), (2, 6, 256))
            self.assertEqual(facts['loaded'], len(head + body))
            self.assertIsNone(nbm.model_facts(tmp, 'none.mdl', {}))
            self.assertEqual(nbm.model_facts(tmp, 'alias.mdl', {'alias.mdl': 'm.mdl'})['faces'], 2)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_a_run_without_an_image_or_a_folder_never_fails_the_build(self):
        lines = []
        tmp = Path(tempfile.mkdtemp(prefix='aw-body-methods-run-'))
        try:
            report = nbm.build_step(tmp, tmp / 'no-data', log=lines.append)
            self.assertEqual(report, {'skipped': 'no view/parts.txt in the image'})
            self.assertTrue((tmp / nbm.REPORT).is_file())
            self.assertIsNone(nbm.build_step(tmp / 'missing' / 'run', tmp, log=lines.append))
            self.assertTrue(any(line.startswith('Body methods: not measured') for line in lines))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def awnp(*lines):
    """One place's AWNP1 recipe text."""
    return 'AWNP1\n' + ''.join(line + '\n' for line in lines)


class StagesResidentsAtFinalizeTests(unittest.TestCase):
    """PERSON-RECIPES-BEFORE-FRAME-MAPS-72: the first v0.0.72-dev1 build (fa28f12) stopped in its image step: its person
    tables were made before the image held its CHIM frame maps and actor table, so seven Seyda Neen residents of the
    stages' tables (fargoth among them) had none, and the guard raised. Shaped like that run: the stages' pack holds
    three residents, the person tables at that point one."""

    def setUp(self):
        from prepare_area_tables import build_recipes
        self.tmp = Path(tempfile.mkdtemp(prefix='aw-body-finalize-'))
        self.id1 = self.tmp / 'id1'
        (self.id1 / 'maps').mkdir(parents=True)
        line = 'N %s dark|elf 0 b_h b_k test_shirt'
        stages, _ = build_recipes({7: npc_recipes.table_bytes(awnp(line % 'erene|llenim', line % 'fargoth')),
                                   9: npc_recipes.table_bytes(awnp(line % 'test|guard'))})
        (self.id1 / 'npc-parts.awa').write_bytes(stages)
        (self.id1 / 'default-game.cfg').write_bytes(b'aw_first 1\n')
        self.person, self.person_report = build_recipes({9: npc_recipes.table_bytes(awnp(line % 'test|guard'))})
        names = {npc_recipes.id_hash(i): i for i in ('erene llenim', 'fargoth', 'test guard')}
        self.person_report = dict(self.person_report, records=1, female_records=0, records_left=[],
                                  counts={'no_area': 0}, seconds=0.0)
        self.build = lambda *a, **k: (self.person, dict(self.person_report), names)  # noqa: E731

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_a_stages_resident_without_a_person_recipe_is_named_and_the_build_goes_on(self):
        from unittest import mock
        old = os.environ.pop(nbr.METHOD_ENV, None)
        try:
            before = {p.name: p.read_bytes() for p in self.id1.iterdir() if p.is_file()}
            with mock.patch.object(nbr, 'build', self.build), \
                    mock.patch('prepare_area_tables.planned_numbers', return_value={}):
                report = nbr.image_step(self.id1, self.tmp / 'out', self.tmp / 'data')
        finally:
            if old is not None:
                os.environ[nbr.METHOD_ENV] = old
        # BEFORE: ValueError, the image step stopped
        self.assertEqual(report['stages_residents'], 3)
        self.assertEqual(report['stages_residents_kept'], 1)
        self.assertEqual([r.split(' (')[0] for r in report['stages_residents_without_recipe']],
                         ['erene llenim', 'fargoth'] if npc_recipes.id_hash('erene llenim') < npc_recipes.id_hash('fargoth')
                         else ['fargoth', 'erene llenim'])
        self.assertEqual((self.id1 / 'npc-parts.awa').read_bytes(), self.person)
        # the default method: no settings line, no overrides file, nothing but the pack written (the fused models and
        # the maps untouched: a body without a recipe stays fused)
        after = {p.name: p.read_bytes() for p in self.id1.iterdir() if p.is_file()}
        self.assertEqual(sorted(after), sorted(before))
        self.assertEqual({k for k in after if after[k] != before[k]}, {'npc-parts.awa'})
        self.assertTrue((self.tmp / 'out' / nbr.REPORT).is_file())


class WiringTests(unittest.TestCase):
    def test_the_image_step_writes_the_person_pack_and_the_method(self):
        tables = (ROOT / 'tools' / 'prepare_area_tables.py').read_text(encoding='utf-8')
        ambient = tables[tables.index('def stage_ambient('):]
        ambient = ambient[:ambient.index('\ndef ')]
        self.assertIn('stage_recipes(id1, out, data_files)', ambient)
        # PERSON-RECIPES-BEFORE-FRAME-MAPS-72: not from the Wander tables' step: the frame maps are not in the image yet
        self.assertNotIn('npc_body_recipes.stage(', ambient)
        source = (ROOT / 'tools' / 'npc_body_recipes.py').read_text(encoding='utf-8')
        step = source[source.index('def image_step('):]
        for call in ('stage(id1, out, data_files)', 'write_config(id1, method())', 'write_overrides(id1)'):
            self.assertIn(call, step)
        aga = (ROOT / 'tools' / 'build_aga.py').read_text(encoding='utf-8')
        final = aga[aga.index('def finalize_image('):]
        final = final[:final.index('\ndef ')]
        call = final.index("person_recipes_step(boot/'id1', out, args.data_files)")
        # after the CHIM frame maps and the actor table (both ways it is written), before the guard torches
        self.assertLess(final.index('chim_frames = chim_frame_maps('), call)
        self.assertLess(final.index('optimization = rebind_chim_maps('), call)
        for at in [i for i in range(len(final)) if final.startswith('write_actor_table(args, out, boot', i)]:
            self.assertLess(at, call)
        self.assertLess(call, final.index('prepare_guard_torches(args.data_files'))
        self.assertLess(final.index('ambient_table_step(args.data_files'), call)
        self.assertEqual(nbr.ROUTE, 'census')
        self.assertIn('stages', nbr.ROUTES)                       # the previous method stays selectable

    def test_the_builder_has_the_switch_and_the_report(self):
        build = (ROOT / 'tools' / 'build.py').read_text(encoding='utf-8')
        self.assertIn('body_method = npc_body_recipes.method(getattr(args, \'npc_body_method\', '
                      'npc_body_recipes.DEFAULT_METHOD) or', build)
        self.assertIn('if body_method != npc_body_recipes.DEFAULT_METHOD:', build)
        self.assertIn('npc_body_count_step(args, run)', build)
        self.assertLess(build.index('model_census_step(args, run)\n'), build.index('npc_body_count_step(args, run)\n'))
        # the builder's default and the engine's are the same: method 2 since v0.0.72-dev2
        parser = (ROOT / 'tools' / 'build_parser.py').read_text(encoding='utf-8')
        self.assertIn('"--npc-body-method", type=int, choices=(1, 2, 3, 4), default=%d' % nbr.DEFAULT_METHOD, parser)
        engine = (SRC / 'aw_npc_parts.c').read_text(encoding='utf-8')
        self.assertIn('static cvar_t body_method_cvar={"aw_npc_body_method","%d"};' % nbr.DEFAULT_METHOD, engine)
        self.assertIn('Cvar_RegisterVariable(&body_method_cvar);', engine)


if __name__ == '__main__':
    unittest.main()
