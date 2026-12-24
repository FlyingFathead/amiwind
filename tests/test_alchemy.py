# SPDX-License-Identifier: GPL-3.0-only
"""Alchemy (ALCHEMY-61, docs/ALCHEMY.md): the rules in host C, the catalogue's alchemy block and alchemy/settings.txt
from a synthetic master, the engine's reading of the block, and the source contracts that wire the use, the window
and the made potion in."""
import os
import re
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def record(kind, fields):
    data = b''.join(k.encode() + struct.pack('<I', len(v)) + v for k, v in fields)
    return kind.encode() + struct.pack('<III', len(data), 0, 0) + data


def text(value):
    return value.encode() + b'\0'


def gmst(name, value):
    if name[0] == 'f':
        return record('GMST', [('NAME', text(name)), ('FLTV', struct.pack('<f', value))])
    if name[0] == 'i':
        return record('GMST', [('NAME', text(name)), ('INTV', struct.pack('<i', value))])
    return record('GMST', [('NAME', text(name)), ('STRV', value.encode('cp1252'))])


def master():
    """Two ingredients, two potions (one in a standard bottle), a calcinator, a plain Misc item, the settings."""
    raw = b''
    irdt = struct.pack('<fi4i4i4i', .5, 3, 17, 77, -1, -1, 5, 4, 0, 0, 3, 1, 0, 0)
    raw += record('INGR', [('NAME', text('ingred_test_01')), ('FNAM', text('Test Root')), ('IRDT', irdt)])
    raw += record('INGR', [('NAME', text('ingred_test_02')), ('FNAM', text('Test Leaf')),
                           ('IRDT', struct.pack('<fi4i4i4i', 1., 2, 77, 1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0))])
    enam = struct.pack('<hbbiiiii', 75, -1, -1, 0, 0, 1, 10, 10) + b''
    raw += record('ALCH', [('NAME', text('p_test_b')), ('MODL', text('m\\Misc_Potion_Bargain_01.nif')),
                           ('FNAM', text('Bargain Test')), ('ALDT', struct.pack('<fii', .5, 5, 0)),
                           ('ENAM', enam), ('ENAM', struct.pack('<hbbiiiii', 83, 16, -1, 0, 0, 30, 5, 5))])
    raw += record('ALCH', [('NAME', text('p_test_s')), ('MODL', text('m\\misc_potion_standard_01.nif')),
                           ('FNAM', text('Standard Test')), ('ALDT', struct.pack('<fii', 1., 15, 0)),
                           ('ENAM', struct.pack('<hbbiiiii', 77, -1, -1, 0, 0, 10, 5, 5))])
    raw += record('APPA', [('NAME', text('apparatus_test_calc')), ('FNAM', text('Test Calcinator')),
                           ('AADT', struct.pack('<iffi', 2, 1.2, 5., 40))])
    raw += record('MISC', [('NAME', text('misc_test')), ('MCDT', struct.pack('<fii', .1, 1, 0))])
    for name, value in (('fWortChanceValue', 15.), ('fPotionStrengthMult', .5), ('iAlchemyMod', 2),
                        ('fPotionT1MagMult', 1.5), ('fPotionT1DurMult', .5), ('sPotionSuccess', 'You created a potion'),
                        ('sNotifyMessage50', '%s has no effect on you.'), ('sFortify', 'Fortify')):
        raw += gmst(name, value)
    return raw


def window_master():
    """The synthetic master with a mortar and the empty-name line in words of its own, so a test can tell the image's
    line from the engine's built-in one (ALCHEMY-NAME-AND-REPEAT-74)."""
    return (master() + record('APPA', [('NAME', text('apparatus_test_mortar')), ('FNAM', text('Test Mortar')),
                                       ('AADT', struct.pack('<iffi', 0, 1.0, 2., 20))])
            + gmst('sNotifyMessage37', 'Name the potion first.') + gmst('sNotifyMessage8', 'Your potion failed.'))


def build(tmp, raw=None):
    """The item catalogue and alchemy/settings.txt in TMP/id1 from RAW (one master's bytes; the synthetic master)."""
    import prepare_inventory as inv
    base = Path(tmp)
    (base / 'Morrowind.esm').write_bytes(master() if raw is None else raw)
    with patch.object(inv, 'resolve_data_files', return_value=base), patch.dict(os.environ, {'AMIWIND_MASTERS': ''}):
        report = inv.prepare(base, base / 'id1', palette=b'\0' * 768, models=False)
    return base / 'id1', report


def catalogue_rows(id1):
    """{id: the 512-byte row} of TMP/id1/inventory/items.awi"""
    items = (id1 / 'inventory/items.awi').read_bytes()
    count = struct.unpack_from('<I', items, 4)[0]
    return {items[8 + i * 512:8 + i * 512 + 64].split(b'\0')[0].decode('cp1252'): items[8 + i * 512:8 + (i + 1) * 512]
            for i in range(count)}


MASTERS = ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm')


def data_folder():
    """The folder with the player's three masters (AMIWIND_DATA_FILES, else /owned where the build containers mount
    them), None when there is none: the tests over the masters skip."""
    from mwad.paths import child_ci
    for value in (os.environ.get('AMIWIND_DATA_FILES'), '/owned'):
        if value and Path(value).is_dir() and all(child_ci(Path(value), n, required=False) for n in MASTERS):
            return Path(value)
    return None


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class AlchemyNativeTests(unittest.TestCase):
    def test_rules_visibility_shared_effects_brew_tools_checks_eating(self):
        native.NativeSourceTests().compile_run('aga_alchemy_rules_test.c', [SRC / 'aw_alchemy_rules.c'],
                                               cflags=UBSAN)

    def test_catalogue_block_read_by_the_engine_and_the_made_potion(self):
        with tempfile.TemporaryDirectory() as tmp:
            id1, _ = build(tmp)
            native.NativeSourceTests().compile_run('aga_alchemy_catalogue_test.c', [SRC / n for n in
                ('aw_inventory.c', 'aw_state.c', 'aw_ledger.c', 'aw_ledger_drops.c', 'mathlib.c')],
                arguments=[str(id1)], cflags=['-fsanitize=address,undefined', '-fno-sanitize-recover=all'])

    def test_window_name_box_count_box_pictures_and_named_potions(self):
        # ALCHEMY-NAME-AND-REPEAT-74 (tests/aga_alchemy_window_test.c): the window by its own keys over the catalogue
        # and settings built from the synthetic master: the name box (the suggestion, typed over, kept), an empty name
        # refused with the image's sNotifyMessage37, the count box for more than one potion, each potion its own roll,
        # one line and sound, two names two kinds, the typed name on the made potion's inventory row, the ingredient
        # list's pictures. The engine before it: no name box, one potion a Create, no pictures (does not build).
        with tempfile.TemporaryDirectory() as tmp:
            id1, _ = build(tmp, window_master())
            settings = id1 / 'alchemy/settings.txt'
            lines = settings.read_text(encoding='cp1252')
            self.assertIn('text sNotifyMessage37 Name the potion first.\n', lines)
            # the sounds come from the game's archive in a build; the synthetic master has none, so two lines name them
            settings.write_text(lines + 'sound success alchemy/success.wav\nsound fail alchemy/fail.wav\n',
                                encoding='cp1252')
            native.NativeSourceTests().compile_run('aga_alchemy_window_test.c', [SRC / n for n in
                ('aw_alchemy.c', 'aw_alchemy_rules.c', 'aw_inventory.c', 'aw_state.c', 'aw_ledger.c', 'aw_ledger_drops.c',
                 'mathlib.c')], arguments=[str(id1)], cflags=['-fsanitize=address,undefined', '-fno-sanitize-recover=all'])

    def window_folder(self, tmp):
        """The catalogue and settings of the window tests (the synthetic master with its mortar and its sounds)."""
        id1, _ = build(tmp, window_master())
        settings = id1 / 'alchemy/settings.txt'
        settings.write_text(settings.read_text(encoding='cp1252') +
                            'sound success alchemy/success.wav\nsound fail alchemy/fail.wav\n', encoding='cp1252')
        return id1

    def test_window_rules_and_keys_hold_in_the_picture_layout(self):
        # ALCHEMY-WINDOW-V2-ICONS-74: the window test above, unchanged, in the picture layout (aw_alchemy_layout 1, set
        # with the engine's two picture parts as checks by tests/aga_alchemy_pictures_on.c before its main): the name
        # box, the count box, the rolls, the two kinds, the list's pictures and every key as in the text layout. The
        # engine before it has one layout and no aw_alchemy_layout (does not link).
        with tempfile.TemporaryDirectory() as tmp:
            id1 = self.window_folder(tmp)
            native.NativeSourceTests().compile_run('aga_alchemy_window_test.c', [SRC / n for n in
                ('aw_alchemy.c', 'aw_alchemy_rules.c', 'aw_inventory.c', 'aw_state.c', 'aw_ledger.c', 'aw_ledger_drops.c',
                 'mathlib.c')] + [ROOT / 'tests/aga_alchemy_pictures_on.c'], arguments=[str(id1)],
                cflags=['-fsanitize=address,undefined', '-fno-sanitize-recover=all'])

    def test_picture_layout_boxes_pictures_counts_and_memory(self):
        # ALCHEMY-WINDOW-V2-ICONS-74 (tests/aga_alchemy_layout_test.c): the text layout as before (lines, no box, no
        # picture slot); the picture layout's eight boxes at their places in the left box, each with the apparatus' or
        # the ingredient's own picture in a slot of the window's own, read once, an empty box empty, the quality and
        # the count in the corner, the effects below; a click on a slot's box takes it out; a made potion's picture is
        # its bottle's; the slots freed on close, also when the layout is switched while the window is open.
        with tempfile.TemporaryDirectory() as tmp:
            id1 = self.window_folder(tmp)
            native.NativeSourceTests().compile_run('aga_alchemy_layout_test.c', [SRC / n for n in
                ('aw_alchemy.c', 'aw_alchemy_rules.c', 'aw_inventory.c', 'aw_state.c', 'aw_ledger.c', 'aw_ledger_drops.c',
                 'mathlib.c')], arguments=[str(id1)], cflags=['-fsanitize=address,undefined', '-fno-sanitize-recover=all'])


class AlchemyBuilderTests(unittest.TestCase):
    def test_blocks_flags_and_settings_from_the_master(self):
        import prepare_alchemy as alc
        with tempfile.TemporaryDirectory() as tmp:
            id1, report = build(tmp)
            items = (id1 / 'inventory/items.awi').read_bytes()
            settings = (id1 / 'alchemy/settings.txt').read_text(encoding='cp1252')
        count = struct.unpack_from('<I', items, 4)[0]
        rows = {items[8 + i * 512:8 + i * 512 + 64].split(b'\0')[0].decode(): items[8 + i * 512:8 + (i + 1) * 512]
                for i in range(count)}
        flags = {k: struct.unpack_from('<I', r, 180)[0] for k, r in rows.items()}
        self.assertEqual({k for k, f in flags.items() if f & alc.FLAG_ALCHEMY},
                         {'ingred_test_01', 'ingred_test_02', 'p_test_b', 'p_test_s', 'apparatus_test_calc'})
        root = rows['ingred_test_01']
        self.assertEqual(struct.unpack_from('<BBHf', root, 440), (1, 4, 0, 0.))
        # Drain Attribute keeps its attribute (Agility), Restore Fatigue drops the stray skill; empty slots 255
        self.assertEqual([struct.unpack_from('<BBHH', root, 448 + 6 * i) for i in range(4)],
                         [(17, 3, 0, 0), (77, 255, 0, 0), (255, 255, 0, 0), (255, 255, 0, 0)])
        potion = rows['p_test_b']
        self.assertEqual(struct.unpack_from('<BB', potion, 440), (2, 2))
        self.assertEqual(struct.unpack_from('<BBHH', potion, 448), (75, 255, 1, 10))
        self.assertEqual(struct.unpack_from('<BBHH', potion, 454), (83, 16, 30, 5))
        self.assertEqual(potion[460:496], b'\0' * 36)
        calc = rows['apparatus_test_calc']
        self.assertEqual(struct.unpack_from('<iii', calc, 160), (7, 2, 40))
        kind, n, _, quality = struct.unpack_from('<BBHf', calc, 440)
        self.assertEqual((kind, n), (3, 0))
        self.assertAlmostEqual(quality, 1.2, places=5)
        self.assertFalse(flags['misc_test'] & alc.FLAG_ALCHEMY)
        lines = settings.splitlines()
        self.assertEqual(lines[0], 'AWAL1')
        self.assertIn('set fWortChanceValue 15', lines)
        self.assertIn('set iAlchemyMod 2', lines)
        self.assertIn('set fPotionT1MagMult 1.5', lines)
        self.assertIn('text sPotionSuccess You created a potion', lines)
        self.assertIn('text sNotifyMessage50 %s has no effect on you.', lines)
        self.assertIn('tier standard p_test_s', lines)
        self.assertIn('tier bargain p_test_b', lines)
        self.assertEqual(report['alchemy']['missing_settings'], [])
        self.assertEqual(report['alchemy']['tiers'], {'bargain': 'p_test_b', 'standard': 'p_test_s'})

    def test_block_layout_and_refusals(self):
        import prepare_alchemy as alc
        self.assertEqual(len(alc.pack(alc.KIND_POTION, [(1, 255, 2, 3)] * 8)), alc.BLOCK)
        with self.assertRaises(ValueError):
            alc.pack(alc.KIND_POTION, [(1, 255, 2, 3)] * 9)
        with self.assertRaises(ValueError):
            alc.apparatus_block(struct.pack('<iffi', 4, 1., 1., 1))
        with self.assertRaises(ValueError):
            alc.ingredient_block(b'\0' * 40)
        # a skill effect keeps its skill, an attribute effect its attribute, any other neither
        self.assertEqual(alc.effect_argument(83, 16, 3), 16)
        self.assertEqual(alc.effect_argument(79, 16, 3), 3)
        self.assertEqual(alc.effect_argument(77, 16, 3), 255)

    def test_settings_without_the_masters_settings_are_left_out(self):
        import prepare_alchemy as alc
        out = alc.settings_text({'GMST': {}, 'SKIL': {}, 'SOUN': {}}, {}, {'drink': 'alchemy/drink.wav'})
        self.assertEqual(out, 'AWAL1\nsound drink alchemy/drink.wav\n')


@unittest.skipUnless(data_folder(), "requires the player's own three masters (AMIWIND_DATA_FILES, or /owned)")
class AlchemyMastersApparatus(unittest.TestCase):
    """INVENTORY-APPARATUS-ALCHEMY-WORD-74: every piece of apparatus of the three masters (each master's own APPA
    records, read one by one, a later master's record of the same id replacing the earlier one, as the game loads them)
    is a row of the item catalogue built from the masters merged (tools/prepare_inventory.py, the build's own step),
    with flag 64 and an alchemy block of kind 3, its type and quality the record's, as the engine's reader takes it
    (aw_inventory.c inv_parse_row: a Misc row, type 0 to 3, no effects, a quality above 0 and at most 100); and the
    engine reads each as a piece of apparatus whose inventory action is Use, named "Alchemy", which opens the alchemy
    window (tests/aga_alchemy_catalogue_test.c). The skooma pipes are alembics of quality 0.15 in the records and open the
    window as any alembic does."""

    @classmethod
    def setUpClass(cls):
        from mwad.esm import first, is_deleted, records, string, subrecords
        from mwad.masters import master_bytes
        from mwad.paths import child_ci
        data = data_folder()
        cls.records = {}
        for name in MASTERS:
            for kind, flags, raw in records(child_ci(data, name).read_bytes()):
                if kind != 'APPA':
                    continue
                fields = list(subrecords(raw))
                identifier = string(first(fields, 'NAME')).casefold()
                if is_deleted(flags, fields):
                    cls.records.pop(identifier, None)
                    continue
                cls.records[identifier] = struct.unpack('<iffi', first(fields, 'AADT'))[:2]
        cls.tmp = tempfile.TemporaryDirectory()
        cls.id1, _ = build(cls.tmp.name, master_bytes(data, MASTERS))
        cls.rows = catalogue_rows(cls.id1)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_apparatus_record_is_an_apparatus_row(self):
        import prepare_alchemy as alc
        self.assertTrue(self.records)
        self.assertEqual({kind for kind, _ in self.records.values()}, {0, 1, 2, 3})   # the four kinds
        for identifier, (kind, quality) in sorted(self.records.items()):
            with self.subTest(identifier):
                row = self.rows.get(identifier)
                self.assertIsNotNone(row, 'not in the catalogue')
                category, subtype = struct.unpack_from('<ii', row, 160)
                flags = struct.unpack_from('<I', row, 180)[0]
                block, count, _, stored = struct.unpack_from('<BBHf', row, 440)
                self.assertEqual((category, subtype), (7, kind))                     # a Misc row, its type
                self.assertTrue(flags & alc.FLAG_ALCHEMY)
                self.assertEqual((block, count), (alc.KIND_APPARATUS, 0))
                self.assertAlmostEqual(stored, quality, places=5)
                self.assertTrue(0 < stored <= 100)
        # the skooma pipes: alembics of quality 0.15 (UESP Morrowind:Alchemy Apparatus; the records' AADT)
        pipes = {i: v for i, v in self.records.items() if 'spipe' in i}
        self.assertEqual(sorted(pipes), ['apparatus_a_spipe_01', 'apparatus_a_spipe_tsiya'])
        for kind, quality in pipes.values():
            self.assertEqual(kind, 1)
            self.assertAlmostEqual(quality, .15, places=5)

    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
    def test_the_engine_reads_each_as_apparatus_named_alchemy(self):
        native.NativeSourceTests().compile_run('aga_alchemy_catalogue_test.c', [SRC / n for n in
            ('aw_inventory.c', 'aw_state.c', 'aw_ledger.c', 'aw_ledger_drops.c', 'mathlib.c')],
            arguments=[str(self.id1), 'apparatus', *sorted(self.records)],
            cflags=['-fsanitize=address,undefined', '-fno-sanitize-recover=all'])


class AlchemySourceContracts(unittest.TestCase):
    def test_engine_files_are_built_and_initialised(self):
        make = (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_alchemy_rules.c aw_alchemy.c', make)
        self.assertIn('AW_AlchemyInit();', code('aw_debug.c'))

    def test_inventory_window_uses_drinks_eats_and_opens_through_the_hooks(self):
        ui = code('aw_worldui.c')
        self.assertIn('ok=aw_worldui_use(item);', ui)
        self.assertIn('if(ok==2){close_panel();if(aw_worldui_alchemy_open)aw_worldui_alchemy_open();return;}', ui)
        # INVENTORY-EQUIP-HINTS-67: the use key does the kind's one action; a potion's, an ingredient's and an
        # apparatus' is Use through this hook (the table of every kind: tests/test_inventory_actions.py)
        self.assertIn('case AW_INV_ACT_USE:return inventory_usable(item)?3:0;', ui)
        self.assertIn('if(AW_INV_USABLE_KIND(it))return AW_INV_ACT_USE;', code('aw_inventory.c'))
        # MADE-ITEM-NO-PICTURE-62: a made item's row shows its base item's picture (one row-picture function since
        # ALCHEMY-NAME-AND-REPEAT-74, the inventory's rows and the alchemy window's ingredient list)
        self.assertIn('aw_worldui_icon_id?aw_worldui_icon_id(id):id', ui)
        self.assertIn('if(row_picture(slot,it->id,AW_InventoryEquipped(&aw_state,it->id)>0,x,y))return;', ui)
        self.assertIn('aw_worldui_icon_id=icon_id;', code('aw_alchemy.c'))
        inv = code('aw_inventory.c')
        self.assertIn('if(aw_inventory_command && aw_inventory_command())return;', inv)
        # flags 128/256 since v0.0.62, 512 (a lockpick, probe or repair tool, LOCKPICK-OPEN-67) since v0.0.70, 1024 (a
        # key, on a misc item only: Detect Key, NIGHT-EYE-DETECT-NO-EFFECT-71) since v0.0.72
        self.assertIn('(value.flags&~(127U|AW_INV_BEAST_HEAD|AW_INV_BEAST_FEET|AW_INV_TOOL|AW_INV_KEY))', inv)
        self.assertIn('((value.flags&AW_INV_KEY) && value.category!=AW_INV_MISC)', inv)

    def test_glue_follows_the_rules(self):
        glue = code('aw_alchemy.c')
        # a potion acts on the drinker, used up first; an ingredient's meal and a made potion train Alchemy
        self.assertIn('AW_MwscriptLand(NULL,e,m,n,AW_RANGE_SELF,AW_EFFECT_SOURCE_ITEM)', glue)
        self.assertLess(glue.index('if(!AW_ItemAdd(&aw_state,it->id,-1)){AW_TX_CAUSE_END();return 0;}'),
                        glue.index('landed=AW_MwscriptLand'))
        self.assertIn('AW_LevelupUse(SKILL_ALCHEMY,USE_INGREDIENT,1)', glue)
        self.assertIn('AW_LevelupUse(SKILL_ALCHEMY,USE_CREATE_POTION,1)', glue)
        self.assertIn('m.cast_type=AW_MADE_POTION', glue)
        # nothing resident while closed: the window's state is freed on close
        self.assertIn('free(win->list);free(win->d);free(win);win=NULL;', glue)

    def test_picture_layout_is_a_saved_option_wired_to_the_engines_picture_path(self):
        # ALCHEMY-WINDOW-V2-ICONS-74: the layout a saved setting, the text layout the default; registered with the
        # settings and given the engine's picture parts after the alchemy's init; switched in Options > Prefs
        glue = code('aw_alchemy.c')
        self.assertIn('cvar_t aw_alchemy_layout={"aw_alchemy_layout","0",true};', glue)
        self.assertIn('free(pics);pics=NULL;pics_refused=0;', self.body(glue, 'static void closed(void){'))
        self.assertIn('id=aw_worldui_icon_id?aw_worldui_icon_id(id):id;', self.body(glue, 'static void box(int k,int x,int y){'))
        debug = code('aw_debug.c')
        self.assertIn('AW_AlchemyInit();{extern cvar_t aw_alchemy_layout;Cvar_RegisterVariable(&aw_alchemy_layout);'
                      'aw_alchemy_item_picture=AW_IconItemSlot;aw_alchemy_frame=AW_UIThinBox;}', debug)
        # the barter cells' picture path, read once per item, off with the inventory's rows (aw_hud_icons 0)
        slot = self.body(code('aw_icons.c'), 'int AW_IconItemSlot(')
        self.assertIn('if(!slot || !id || !*id || !hud_icons.value)return 0;', slot)
        self.assertIn('if(!AW_IconHoldsItem(slot,id))(void)AW_IconLoadItem(slot,id);', slot)
        self.assertIn('AW_IconDrawFit(slot,x,y,slot_w,slot_h,AW_UIColor(0,0,0));', slot)
        menu = code('aw_menu.c')
        self.assertIn('ROW_TOPICS,ROW_ALCHEMY,ROW_AIMED,', menu)
        self.assertIn('case ROW_ALCHEMY:Cvar_SetValue("aw_alchemy_layout",Cvar_VariableValue("aw_alchemy_layout")?0:1);break;',
                      menu)
        self.assertIn('"Alchemy window: Pictures":"Alchemy window: Text"', menu)

    def body(self, text, start):
        part = text[text.index(start):]
        return part[:part.index('\n}\n')]


class DbgConsumeContracts(unittest.TestCase):
    """DBG-CONSUME-73: dbg consume ITEM uses one carried potion or ingredient by the inventory window's own Use (the hook
    aw_worldui_use the window's action 3 calls), so the drink or meal, its effects and its sounds are the window's:
    "Drink" for a potion (OpenMW 0.51 mwclass/potion.cpp action->setSound "Drink"), "Swallow" for an ingredient
    (mwclass/ingredient.cpp "Swallow"), and each landed effect's own hit sound and look (spelleffects.cpp playEffects
    as an effect first lands: aw_mwhost.c AW_MagicHitLook). Fails on a command that changes the stats itself (no sound,
    no rules) or that consumes what the window would not."""

    def body(self, text, start):
        part = text[text.index(start):]
        return part[:part.index('\n}\n')]

    def test_the_command_is_the_windows_use(self):
        glue = code('aw_alchemy.c')
        self.assertIn('Cmd_AddCommand("aw_consume",consume_command);', glue)
        cmd = self.body(glue, 'static void consume_command(void){')
        self.assertIn('r=aw_worldui_use(&it);', cmd)                          # the window's own hook, nothing else
        self.assertNotIn('AW_ItemAdd', cmd)
        self.assertNotIn('AW_MwscriptLand', cmd)
        # refused with nothing changed, before the use: not carried (with the hint), not a potion or an ingredient
        self.assertLess(cmd.index('is not in the inventory; dbg give %s gives it'), cmd.index('r=aw_worldui_use(&it);'))
        self.assertLess(cmd.index('is not consumable'), cmd.index('r=aw_worldui_use(&it);'))
        self.assertIn('(it.alchemy_kind!=AW_ALCHEMY_POTION && it.alchemy_kind!=AW_ALCHEMY_INGREDIENT)', cmd)
        # CONSUME-SHORTCUT-INCONSISTENT-75: the window's Use without the window, as aw_inventory use: the consume
        # shortcut, never full gameplay (tests/test_barter_buy.py)
        self.assertIn('dbg consume: OK (kind: the consume shortcut', cmd)
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('PLAYTESTING|consume|aw_consume|', catalogue)

    def test_the_use_asks_for_the_originals_sounds(self):
        import prepare_alchemy as alc
        glue = code('aw_alchemy.c')
        self.assertIn('static const char *const sound_keys[S_COUNT]={"drink","swallow","success","fail"};', glue)
        self.assertIn('enum {S_DRINK,S_SWALLOW,S_SUCCESS,S_FAIL,S_COUNT};', glue)
        self.assertIn('d=data_load();sound(d,S_DRINK);free(d);', self.body(glue, 'static int drink('))
        self.assertIn('sound(d,S_SWALLOW);free(d);', self.body(glue, 'static int eat('))
        self.assertIn('S_LocalSound((char *)d->sound[which])', glue)
        sounds = dict(alc.SOUNDS)
        self.assertEqual((sounds['drink'], sounds['swallow']), ('Drink', 'Swallow'))   # the SOUN records' ids
        host = code('aw_mwhost.c')
        self.assertIn('k++;AW_MagicHitLook(on_player?NULL:target,e[i].effect,AW_CastDuration(&e[i],&m[i]));', host)


if __name__ == '__main__':
    unittest.main()
