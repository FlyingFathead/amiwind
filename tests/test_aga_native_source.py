"""Compile real patched engine routines with synthetic geometry on the host.

Uses engine/aga from this repository by default. AMIWIND_RUNTIME_SOURCE can
select another tree for an explicit comparison.
No proprietary data or Amiga SDK is needed for these collision/culling checks.
"""
import os
import re
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga'))
# model.c with what its alias stream calls for skeletal models (aw_skel.c, aw_skel_load.c; docs/MODULAR_NPCS.md method C)
SKEL_MODEL = ('model.c', 'aw_skel.c', 'aw_skel_load.c')


def tree_project_version():
    """This tree's tools/project_version.py, loaded from its file: compile_run generates the
    version headers with it, never with an older copy elsewhere on sys.path (a builder image
    ships one), and sys.path stays as it is (TEST-NATIVE-STALE-IMPORT-33)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('amiwind_tree_project_version', ROOT / 'tools/project_version.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def area_fixture(id1):
    """AREA-TABLES-59: a synthetic id1 (focus.awf AWF3 with owners and contents, inventory/items.awi, the icon pack)
    with three rooms, its areas.awa from tools/prepare_area_tables.py, and expect.txt: the answers it was made with.
    Each room's items are its own (so an item of another room needs a narrow load)."""
    import struct
    sys.path.insert(0, str(ROOT / 'tools'))
    try:
        from prepare_focus import owner_list, contents_list, record_id, clean, NAME
        import prepare_area_tables
    finally:
        sys.path.pop(0)
    owners_of = {0: ('arrille', 0), 1: ('fighters_guild', 1)}
    # OWNED-FACTION-RANK-GLOBAL-IGNORED-67: the rank an owning faction asks and the global that frees a container, with
    # whether a take is stolen from it for a member of rank 3 while rent_x is 1 and rent_y 0 ("O room ref rank global
    # stolen"); CONTAINER-KEY-ONLY-LOCK-OPENS-75: 1002 holds level 0 and names a key (the masters' Ravel and Dralas tomb
    # chests): locked at 1 ("X room ref lock now")
    rules = {1001: (6, '', 1), 1011: (2, '', 0), 1010: (0, 'rent_x', 0), 1020: (0, 'rent_y', 1)}
    rooms, owners, containers, items, expect, icons = {}, {}, {}, {}, [], {}
    for r, room in enumerate((10, 11, 12)):
        rows = []
        for c in range(3 if room == 10 else 2):
            ref = 1000 + 10 * r + c
            entries = [('r%d_%s' % (room, x), 1 + c + k) for k, x in enumerate('ab'[:c + 1])]
            owner = owners_of.get(c) if not (room == 12 and c == 1) else None
            rows.append((ord('C'), int(bool(owner)), 1 | (4 if owner else 0), 10 * c if c < 2 else 0, ref,
                         ('Chest %d' % c), b''))
            containers[ref] = (entries, 1 if c else 0)
            if owner:
                owners[ref] = owner + rules.get(ref, (0, '', 0))[:2]
            if ref in rules:
                expect.append('O %d %d %d %s %d' % ((room, ref) + (rules[ref][0], rules[ref][1] or '-', rules[ref][2])))
            expect.append('C %d %d %s %d %d %s' % (room, ref, owner[0] if owner else '-', owner[1] if owner else 0,
                                                 len(entries), ' '.join('%s %d' % e for e in entries)))
            for ident, _ in entries:
                items[ident] = 'Item %s' % ident
        pref = 2000 + r
        pid = 'r%d_p' % room
        items[pid] = 'Placed %s' % pid
        rows.append((ord('I'), 0, 1, 0, pref, 'Placed', pid))
        expect.append('P %d %d %s' % (room, pref, pid))
        rooms[room] = rows
        icons['big:r%d_a' % room] = (4, 3, 40 + r)
    index, body = [], []
    for room in sorted(rooms):
        index.append(struct.pack('<III', room, len(body), len(rooms[room])))
        for kind, owned, action, lock, ref, name, ident in rooms[room]:
            raw = clean(name)
            body.append(struct.pack('<BBBBIiiifi', kind, owned, action, lock, ref, 8 * ref % 97, 0, 16, 1.0, 5) +
                        raw + b'\0' * (NAME - len(raw)) + record_id(ident if isinstance(ident, str) else ''))
    focus = (b'AWF3' + struct.pack('<I', len(index)) + b''.join(index) + b''.join(body) + owner_list(owners) +
             contents_list({ref: (entries, flags) for ref, (entries, flags) in containers.items()}))
    rows = []
    for ident in sorted(items):
        row = bytearray(512)
        row[0:len(ident)] = ident.encode(); row[64:64 + len(items[ident])] = items[ident].encode()
        struct.pack_into('<IiIfII', row, 160, 7, 0, 3, 0.5, 0, 0)
        rows.append(bytes(row))
        expect.append('I %s %s' % (ident, items[ident]))
    pack, table = bytearray(b'AWP1' + struct.pack('<I', len(icons))), []
    for key in sorted(icons):
        w, h, first = icons[key]
        pic = b'AWI1' + struct.pack('<HH', w, h) + bytes([first] + [1] * (w * h - 1))
        row = bytearray(160); row[0:len(key)] = key.encode()
        struct.pack_into('<II', row, 120, len(pack), len(pic))
        table.append(bytes(row)); pack += pic
        expect.append('K %s %d %d %d' % (key[4:], w, h, first))   # after "big:" (ITEM-ICONS-MISSING-62)
    (id1 / 'inventory').mkdir(parents=True); (id1 / 'gfx').mkdir()
    (id1 / 'focus.awf').write_bytes(focus)
    (id1 / 'inventory/items.awi').write_bytes(b'AWI2' + struct.pack('<I', len(rows)) + b''.join(rows))
    (id1 / 'gfx/icons.awl').write_bytes(b'AWL2' + struct.pack('<I', len(table)) + b''.join(table))
    (id1 / 'gfx/icons.awp').write_bytes(bytes(pack))
    # LOCKED-CONTAINERS-NEVER-OPEN-67: container 1001 (room 10) names its key, an item of room 10's own (the focus
    # stage's focus-extras.json: reference -> [trapped, key id]); 1000 has none
    extras = id1 / 'focus-extras.json'
    extras.write_text('{"1001": [0, "r10_a"], "1002": [0, "r10_b"]}\n', encoding='ascii')
    # X: the lock now and whether it is held by its key alone (KEY-ONLY-LOCK-PICKABLE-75: no pick opens it)
    expect += ['L 10 1001 r10_a', 'L 10 1000 -', 'L 10 1002 r10_b', 'X 10 1000 0 0', 'X 10 1001 10 0', 'X 10 1002 1 1']
    payload, report = prepare_area_tables.build(id1, extras)
    (id1 / 'areas.awa').write_bytes(payload)
    (id1 / 'expect.txt').write_text('\n'.join(expect) + '\n', encoding='ascii')
    return report


def corner_fixture(id1):
    """CHIM-CROSSING-SLUGGISH-43: a synthetic outdoor id1 of 7 x 7 exterior cells (-3..3 both ways) for
    tests/aga_corner_read_test.c. Each cell has one item row of its own (reference 6000 + n, item c<n>, n = (x + 3) * 7
    + y + 3, at the cell's middle), its record in items.awi and its picture in the icon pack; the placed list
    (progs/items/placed.awp) holds the item of every cell whose x + y is even; areas.awa comes from
    tools/prepare_area_tables.py. Returns the build report."""
    import struct
    sys.path.insert(0, str(ROOT / 'tools'))
    try:
        from prepare_focus import owner_list, contents_list, record_id, clean, NAME, exterior_key
        import prepare_area_tables
        cells = sorted(((gx, gy) for gx in range(-3, 4) for gy in range(-3, 4)), key=lambda c: exterior_key(*c))
        index, body, items, icons, heads, placed = [], [], {}, {}, [], []
        for gx, gy in cells:
            n = (gx + 3) * 7 + gy + 3
            ident, name = 'c%d' % n, 'Cell item %d' % n
            x, y = gx * 8192 + 4096, gy * 8192 + 4096
            raw = clean(name)
            index.append(struct.pack('<III', exterior_key(gx, gy), len(body), 1))
            body.append(struct.pack('<BBBBIiiifi', ord('I'), 0, 1, 0, 6000 + n, x, y, 16, 1.0, 5) +
                        raw + b'\0' * (NAME - len(raw)) + record_id(ident))
            items[ident] = name
            icons['big:' + ident] = (4, 3, n)
            if (gx + gy) % 2 == 0:
                heads.append(struct.pack('<IIII', exterior_key(gx, gy), len(placed), 1, 0))
                placed.append(struct.pack('<IHH6f', 6000 + n, 0, 1 << 12, x, y, 16.0, 0.0, 0.0, 0.0) +
                              ident.encode('ascii').ljust(16, b'\0'))
        focus = (b'AWF3' + struct.pack('<I', len(index)) + b''.join(index) + b''.join(body) + owner_list({}) +
                 contents_list({}))
        rows = []
        for ident in sorted(items):
            row = bytearray(512)
            row[0:len(ident)] = ident.encode(); row[64:64 + len(items[ident])] = items[ident].encode()
            struct.pack_into('<IiIfII', row, 160, 7, 0, 3, 0.5, 0, 0)
            rows.append(bytes(row))
        pack, table = bytearray(b'AWP1' + struct.pack('<I', len(icons))), []
        for key in sorted(icons):
            w, h, first = icons[key]
            pic = b'AWI1' + struct.pack('<HH', w, h) + bytes([first] + [1] * (w * h - 1))
            row = bytearray(160); row[0:len(key)] = key.encode()
            struct.pack_into('<II', row, 120, len(pack), len(pic))
            table.append(bytes(row)); pack += pic
        (id1 / 'inventory').mkdir(parents=True); (id1 / 'gfx').mkdir(); (id1 / 'progs/items').mkdir(parents=True)
        (id1 / 'focus.awf').write_bytes(focus)
        (id1 / 'inventory/items.awi').write_bytes(b'AWI2' + struct.pack('<I', len(rows)) + b''.join(rows))
        (id1 / 'gfx/icons.awl').write_bytes(b'AWL2' + struct.pack('<I', len(table)) + b''.join(table))
        (id1 / 'gfx/icons.awp').write_bytes(bytes(pack))
        (id1 / 'progs/items/placed.awp').write_bytes(b'AWP1' + struct.pack('<I', len(heads)) + b''.join(heads) +
                                                     b''.join(placed))
        payload, report = prepare_area_tables.build(id1)
    finally:
        sys.path.pop(0)
    (id1 / 'areas.awa').write_bytes(payload)
    return report


def levelled_fixture(id1):
    """CONTAINER-LEVELLED-CONTENTS-60 / CORPSE-LOOT-60: a synthetic id1 with one room (10): container 1000 (an item of
    its own and three levelled entries), container 1001 (two levelled entries, one a list inside a list) and an actor
    1002 with an inventory (an item and a levelled entry); a clerk's container 1003 whose own item and one of its two
    levelled entries restock (MERCHANT-RESTOCK-WARES-RUN-OUT-75); focus.awf with its AWL1 lists, items.awi, areas.awa from
    tools/prepare_area_tables.py. The answers are in tests/aga_levelled_contents_test.c. Returns the build report."""
    import struct
    sys.path.insert(0, str(ROOT / 'tools'))
    try:
        from prepare_focus import contents_list, record_id, clean, NAME, levelled_section, owner_list
        import prepare_area_tables
    finally:
        sys.path.pop(0)
    lists = {'l_low_high': (0, 0, [('lev_low', 1), ('lev_high', 5)]),
             'l_each': (1, 0, [('gem', 1)]),
             'l_nested': (2, 0, [('l_each', 1)]),
             'l_none': (0, 100, [('gem', 1)])}
    containers = {1000: ([('base_item', 2), ('l_low_high', 1), ('l_each', 3), ('l_none', 5)], 0),
                  1001: ([('l_low_high', 2), ('l_nested', 1)], 0),
                  1002: ([('npc_shirt', 1), ('l_each', 2)], 8),
                  1003: ([('base_item', -2), ('l_low_high', -1), ('l_each', 3)], 1)}
    rows = [(ord('C'), 1000, 'Sack'), (ord('C'), 1001, 'Basket'), (ord('A'), 1002, 'Arrille'), (ord('C'), 1003, 'Crate')]
    body = []
    for kind, ref, name in rows:
        raw = clean(name)
        body.append(struct.pack('<BBBBIiiifi', kind, ref == 1003, 1 if kind == ord('C') else 3, 0, ref, 0, 0, 16, 0.0, 0) +
                    raw + b'\0' * (NAME - len(raw)) + record_id(''))
    focus = (b'AWF3' + struct.pack('<I', 1) + struct.pack('<III', 10, 0, len(body)) + b''.join(body) +
             owner_list({1003: ('clerk', 0, 0, '')}) + contents_list(containers) + levelled_section(lists))
    items = []
    for ident in sorted(('base_item', 'lev_low', 'lev_high', 'gem', 'npc_shirt')):
        row = bytearray(512)
        row[0:len(ident)] = ident.encode(); row[64:64 + len(ident)] = ident.title().encode()
        struct.pack_into('<IiIfII', row, 160, 7, 0, 3, 0.5, 0, 0)
        items.append(bytes(row))
    (id1 / 'inventory').mkdir(parents=True)
    (id1 / 'focus.awf').write_bytes(focus)
    (id1 / 'inventory/items.awi').write_bytes(b'AWI2' + struct.pack('<I', len(items)) + b''.join(items))
    payload, report = prepare_area_tables.build(id1)
    (id1 / 'areas.awa').write_bytes(payload)
    return report


# Engine files that build map paths through aw_mappath.c (AW_MapPath).
MAP_PATH_USERS = ('aw_region.c', 'aw_section.c', 'aw_scene.c', 'aw_gallery.c', 'aw_arena.c', 'aw_wait.c',
                  'sv_main.c', 'chim_world.c')
# Rules files whose aim at a person, creature or object is the one aim point (aw_aimpoint_rules.c,
# AIM-LEVEL-WALK-CENTRE-MASS-74).
AIM_POINT_USERS = ('aw_interact_rules.c', 'aw_fight_rules.c', 'aw_aimat_rules.c')

class VersionHeaderSourceTests(unittest.TestCase):
    def test_version_headers_come_from_this_tree(self):
        module = tree_project_version()
        self.assertEqual(Path(module.__file__).resolve(), (ROOT / 'tools/project_version.py').resolve())
        with tempfile.TemporaryDirectory() as tmp:
            module.generate_native(ROOT / 'VERSION', Path(tmp))
            self.assertTrue((Path(tmp) / 'amiwind_version.h').is_file())
            if (ROOT / 'CHIM_VERSION').is_file():
                self.assertTrue((Path(tmp) / 'chim_version.h').is_file())
        source = Path(__file__).read_text(encoding='utf-8')
        self.assertNotIn('from project_version ' + 'import generate_native', source)

    def test_unchanged_headers_are_not_rewritten(self):
        # BUILD-VERSION-HEADER-RACE-61: the heap header's make rule runs the generator on every make, beside the
        # compiles; an unchanged header must keep its bytes and its time stamp, so no compile reads it half written
        module = tree_project_version()
        with tempfile.TemporaryDirectory() as tmp:
            module.generate_native(ROOT / 'VERSION', Path(tmp))
            files = sorted(Path(tmp).iterdir())
            for path in files:
                os.utime(path, ns=(1_000_000_000, 1_000_000_000))
            module.generate_native(ROOT / 'VERSION', Path(tmp))
            for path in files:
                self.assertEqual(path.stat().st_mtime_ns, 1_000_000_000, path.name)

class GuardTorchRenderContractTests(unittest.TestCase):
    def test_world_flames_share_camera_depth_and_precede_hands_and_water_warp(self):
        renderer=(Path(SOURCE)/'src/r_main.c').read_text()
        start=renderer.index('AW_FogDraw();')
        self.assertLess(start,renderer.index('AW_GuardTorchDraw();',start))
        self.assertLess(renderer.index('AW_GuardTorchDraw();',start),renderer.index('R_DrawViewModel();',start))
        self.assertLess(renderer.index('R_DrawViewModel();',start),renderer.index('D_WarpScreen ();',start))
        self.assertNotIn('AW_GuardTorchDraw();',(Path(SOURCE)/'src/aw_torch.c').read_text())
        self.assertNotIn('AW_GuardTorchDraw();',(Path(SOURCE)/'src/view.c').read_text())
        entity_start=renderer.index('void R_DrawEntitiesOnList')
        self.assertLess(renderer.index('AW_GuardTorchEntity(',entity_start),renderer.index('R_AliasCheckBBox',entity_start))

class VisibleEntityDropContractTests(unittest.TestCase):
    """Every place that refuses an entity for a full cl_visedicts counts it
    (R_StoreEfrags is covered natively by aga_visible_entities_test.c)."""

    def test_dynamic_and_temporary_entities_count_their_drops(self):
        main = (Path(SOURCE)/'src/cl_main.c').read_text()
        relink = main[main.index('void CL_RelinkEntities'):main.index('CL_ReadFromServer')]
        self.assertIn('aw_visedicts_dropped_frame = 0;', relink)
        self.assertRegex(relink, r'if \(cl_numvisedicts < MAX_VISEDICTS\)\s*\{[^}]*\}\s*else\s*AW_VisedictDropped \(\);')
        tent = (Path(SOURCE)/'src/cl_tent.c').read_text()
        new = tent[tent.index('entity_t *CL_NewTempEntity'):]
        self.assertRegex(new, r'if \(cl_numvisedicts == MAX_VISEDICTS\)\s*\{\s*AW_VisedictDropped \(\);\s*return NULL;')

    def test_a_view_leaves_none_of_its_own_still_objects_in_the_list(self):
        """VISEDICT-LIMIT-ULUMMUSA-DEATH-71: only CL_RelinkEntities empties cl_visedicts, and not while a window holds the
        world; timerefresh draws 128 views in one frame. R_RenderView keeps the list's length over the one view it draws
        (the rule itself runs in aga_visible_entities_test.c), and the readers of the whole list run inside that view."""
        source = (Path(SOURCE)/'src/r_main.c').read_text()
        code = re.sub(r'/\*.*?\*/', '', source, flags=re.S)
        self.assertRegex(code, r'listed = cl_numvisedicts;\s*R_RenderView_ \(\);\s*cl_numvisedicts = listed;\s*\}')
        callers = [p.name for p in sorted((Path(SOURCE)/'src').glob('*.c'))
                   for _ in re.findall(r'\bR_RenderView_ \(\);', p.read_text(encoding='utf-8', errors='replace'))]
        self.assertEqual(callers, ['r_main.c'])
        inside = code[code.index('void R_RenderView_ (void)'):code.index('void R_RenderView (void)')]
        self.assertIn('aw_drawlist_hook ();', inside)


# Engine sources that write diagnostic logs through aw_log.c.
LOG_USERS = {"aw_music.c", "keys.c", "aw_stream.c", "model.c", "zone.c", "aw_profile.c",
             "sys_amiga.c", "aw_debug.c"}


def includes_aw_log(fixture, seen=None):
    """True when a fixture includes aw_log.c itself or through another test fixture."""
    seen = set() if seen is None else seen
    if fixture in seen or not fixture.is_file():
        return False
    seen.add(fixture)
    text = fixture.read_text(encoding='utf-8')
    if 'aw_log.c' in text:
        return True
    return any(includes_aw_log(fixture.parent / name, seen)
               for name in re.findall(r'#include "([^"/]+\.c)"', text))


@unittest.skipIf(os.name == 'nt', 'native helper fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'install a host C compiler')
class NativeSourceTests(unittest.TestCase):
    def test_swimming_idle_and_pitch_directed_motion(self):
        self.compile_run('aga_water_move_test.c', [Path(SOURCE)/'src'/n for n in
            ('sv_user.c', 'mathlib.c')],
            cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])

    def test_brightness_controls_six_steps_independent_sliders_and_return(self):
        self.compile_run('aga_brightness_menu_test.c', [Path(SOURCE)/'src/aw_menu.c', Path(SOURCE)/'src/aw_arena_page.c'],
            defines=['AMIWIND_DEBUG_LUMA=1'],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'])

    def test_luma_disabled_commands_explain_build(self):
        self.compile_run('aga_luma_disabled_test.c', [Path(SOURCE)/'src/r_light.c'])

    def test_audio_options_keyboard_mouse_and_return_selection(self):
        self.compile_run('aga_audio_menu_test.c', [Path(SOURCE)/'src/aw_menu.c', Path(SOURCE)/'src/aw_arena_page.c'],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'])

    def test_audio_bus_levels_actual_pcm_and_archived_settings(self):
        self.compile_run('aga_audio_levels_test.c', [Path(SOURCE)/'src'/n for n in
            ('snd_dma.c','snd_mix.c','aw_speech.c','aw_music.c','cvar.c','mathlib.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all','-Wl,--wrap=malloc'])

    def test_head_preview_reads_service_real_mixer_and_preserve_failures(self):
        self.compile_run('aga_head_audio_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_head.c','snd_dma.c','snd_mix.c')],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all','-Wl,--wrap=fread'],
            arguments=['sliced'])

    def test_first_save_description_loads_character_catalogue(self):
        self.compile_run('aga_save_frontmenu_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_save.c', 'aw_save_codec.c', 'aw_ledger.c', 'aw_jhist.c')])

    def test_autosave_preserves_safe_checkpoint_through_lava_and_arrival(self):
        self.compile_run('aga_autosave_safety_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_save.c', 'aw_save_codec.c', 'aw_ledger.c', 'aw_jhist.c', 'mathlib.c')],
            cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])

    def test_harvest_original_loot_transaction_capacity_and_save_persistence(self):
        self.compile_run('aga_harvest_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_harvest.c', 'aw_state.c', 'aw_save_codec.c')],
            cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])

    def test_harvest_exact_brush_binding_occlusion_hide_and_crossings(self):
        self.compile_run('aga_harvest_runtime_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_harvest.c', 'aw_harvest_runtime.c', 'aw_state.c', 'mathlib.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow', '-fno-sanitize-recover=all'])

    def test_chim_town_harvest_follows_the_region(self):
        # CHIM: per-region harvest catalogues follow the player within a town's frame map.
        self.compile_run('aga_chim_harvest_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_region.c', 'aw_harvest.c', 'aw_harvest_runtime.c', 'aw_state.c', 'mathlib.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow', '-fno-sanitize-recover=all'])

    def test_named_headselection_scene_setup_and_registration_resume(self):
        self.compile_run('aga_debug_scene_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_opening.c', 'aw_story.c', 'aw_state.c', 'mathlib.c')],
            cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])

    def test_scene_voice_tail_survives_memory_clear_and_mixing(self):
        self.compile_run('aga_scene_voice_test.c', [Path(SOURCE)/'src'/n for n in
            ('snd_dma.c', 'snd_mix.c', 'aw_speech.c', 'mathlib.c')],
            cflags=['-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                    '-Wl,--wrap=malloc'])

    def test_ship_name_entry_and_movement_box_hold_the_world(self):
        # SHIP-PROMPTS-WORLD-NOT-HELD-72: held like every window, drawn over the frozen view
        # NAME-ENTRY-KEYS-SLOW-LOW-FPS-79: the view behind them is rendered once, kept and put back
        # for each opening of a window anew, not while a voice line plays, and its memory is given back at once
        self.compile_run('aga_modal_intro_test.c', [Path(SOURCE)/'src/aw_ui.c'],
            cflags=['-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-Wl,--wrap=malloc', '-Wl,--wrap=free'])
        intro = (Path(SOURCE)/'src/aw_intro.c').read_text(encoding='utf-8')
        opened = [part for part in re.findall(r'prompt=[12];.{0,20}', intro) if 'prompt_opened++' not in part]
        self.assertEqual(opened, [])
        self.assertIn('aw_ui_still_opening=still_opening;', intro[intro.index('void AW_IntroInit(void)'):])

    def test_modal_policy_host_services_and_client_clock(self):
        for client in (False, True):
            with self.subTest(client=client):
                self.compile_run('aga_modal_world_test.c', [Path(SOURCE)/'src'/n for n in
                    ('aw_ui.c', 'cl_main.c' if client else 'host.c', 'mathlib.c')],
                    defines=['MODAL_CLIENT'] if client else [],
                    cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])

    def test_every_window_holds_the_world_and_a_speakers_mouth_moves(self):
        # LOOT-WINDOW-GAME-NOT-PAUSED-72: the container window, the inventory, the dialogue window, the character
        # windows and the console hold the world by one rule (the host frame: no actor, greeting, clock, scene or script
        # time); the client clock and the entities stand under each, while a voice line already playing moves its
        # speaker's mouth (NPC-TALK-MOUTH-STILL-69). Fails on the code before: the container window held nothing.
        for client in (False, True):
            with self.subTest(client=client):
                self.compile_run('aga_menu_pause_test.c', [Path(SOURCE)/'src'/n for n in
                    (('aw_ui.c', 'cl_main.c', 'aw_speech.c', 'mathlib.c') if client else
                     ('aw_ui.c', 'host.c', 'mathlib.c'))],
                    defines=['MENU_CLIENT'] if client else [],
                    cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])

    def test_static_flame_offsets_match_golden_angle_formula(self):
        self.compile_run('aga_static_flame_offsets_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_guard_torch.c','mathlib.c')])

    def test_window_flames_every_frame_of_a_chim_window(self):
        # FIREPIT-FLAMES-62: a frame entered by a streamed crossing draws its own fires (read once, at its offset)
        self.compile_run('aga_window_flames_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_guard_torch.c','mathlib.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'])

    def test_static_flame_budget_keeps_flames_in_view(self):
        # FLAME-RANGE-NEAREST-32: on-screen, size-ranked default; nearest-first kept.
        self.compile_run('aga_static_flame_select_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_guard_torch.c','mathlib.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'])

    def test_guard_torches_source_registry_cycle_pose_lights_and_depth(self):
        self.compile_run('aga_guard_torch_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_guard_torch.c','mathlib.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'])

    def test_torch_brush_rendering_with_leaf_and_collision_only_roots(self):
        self.compile_run('aga_torch_brush_test.c', [Path(SOURCE)/'src'/n for n in
            ('r_main.c','r_light.c','r_surf.c','mathlib.c','aw_render_ranges.c')],
            cflags=['-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_compiled_hand_rules_extinguish_torch_and_preserve_fist_attack(self):
        compiler=os.environ.get('QCC_PATH') or shutil.which('qcc-host')
        if not compiler:
            self.skipTest('set QCC_PATH to the validated host QCC')
        from build_aga import validate_quakec
        # Bind the fixture from the engine table, not the QC declaration: a
        # mistaken QC index must exercise the wrong real ABI behavior and fail.
        builtin_source=(Path(SOURCE)/'src/pr_cmds.c').read_text()
        table=builtin_source.split('builtin_t pr_builtin[] =',1)[1].split('#ifdef QUAKE2',1)[0]
        table=re.sub(r'/\*.*?\*/|//[^\n]*','',table,flags=re.S)
        builtin_names=re.findall(r'\bPF_\w+\b',table)
        rint_index=builtin_names.index('PF_rint');floor_index=builtin_names.index('PF_floor')
        self.assertEqual((rint_index,floor_index),(36,37))
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp);qc=directory/'qc';qc.mkdir()
            for name in ('defs.qc','world.qc','progs.src'):
                shutil.copyfile(Path(SOURCE)/'qc'/name,qc/name)
            result=subprocess.run([str(Path(compiler).resolve())],cwd=qc,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            validate_quakec(directory/'progs.dat')
            # the hands' state machine is the engine's now (aw_hands.c, FIRST-PERSON-HANDS-IN-C-54): the fixture runs it
            # on the compiled QC's player fields with the carried torch; the clips come from the image's table, so the
            # old control (a wrong QC floor builtin number) has nothing left to break in the hands
            self.compile_run('aga_torch_qc_test.c',[Path(SOURCE)/'src/pr_exec.c', Path(SOURCE)/'src/aw_torch.c',
                                                    Path(SOURCE)/'src/aw_hands.c'],
                cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'],
                defines=[f'TEST_RINT_BUILTIN_INDEX={rint_index}',f'TEST_FLOOR_BUILTIN_INDEX={floor_index}'],
                arguments=[str(directory/'progs.dat')])


    def test_compiled_use_key_talk_waits_per_speaker(self):
        # TALK-IGNORED-4S-AFTER-WINDOW-74: the 4 s after a hello line or a subtitle hold that speaker only, and a
        # conversation window holds none (it refuses a second open while it is up): the compiled QC's aw_interact on
        # stand-in builtins (tests/aga_talk_qc_test.c, cases a to e). One deadline for everyone kept another person's
        # window shut after a hello line (case a), and the same person's window shut for 4 s after Goodbye (case b).
        compiler=os.environ.get('QCC_PATH') or shutil.which('qcc-host')
        if not compiler:
            self.skipTest('set QCC_PATH to the validated host QCC')
        from build_aga import validate_quakec
        # the fixture binds the builtins by the QC's numbers: they must be the engine table's
        # every entry of the table counts (SV_MoveToGoal too), the build's branch of its QUAKE2 block
        builtin_source=(Path(SOURCE)/'src/pr_cmds.c').read_text()
        table=builtin_source.split('builtin_t pr_builtin[] =',1)[1].split('};',1)[0]
        table=re.sub(r'/\*.*?\*/|//[^\n]*','',table,flags=re.S)
        table=re.sub(r'#ifdef QUAKE2.*?#else(.*?)#endif',r'\1',table,flags=re.S)
        builtin_names=[x.strip() for x in table.replace('{',' ').split(',') if x.strip()]
        self.assertEqual(builtin_names[36:38],['PF_rint','PF_floor'])
        world=(Path(SOURCE)/'qc/world.qc').read_text()
        for name,engine in (('aw_npctarget','PF_aw_npctarget'),('aw_converse','PF_aw_converse'),
                            ('aw_glut_prep','PF_aw_glut_prep'),('aw_glut_say','PF_aw_glut_say'),
                            ('aw_glut_text','PF_aw_glut_text'),('centerprint','PF_centerprint')):
            number=int(re.search(r'\b%s = #(\d+);' % name,world).group(1))
            self.assertEqual(builtin_names[number],engine,name)
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp);qc=directory/'qc';qc.mkdir()
            for name in ('defs.qc','world.qc','progs.src'):
                shutil.copyfile(Path(SOURCE)/'qc'/name,qc/name)
            result=subprocess.run([str(Path(compiler).resolve())],cwd=qc,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            validate_quakec(directory/'progs.dat')
            self.compile_run('aga_talk_qc_test.c',[Path(SOURCE)/'src/pr_exec.c'],
                cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'],
                arguments=[str(directory/'progs.dat')])

    def test_torch_controls_bounded_light_surface_illumination_and_overlay(self):
        self.compile_run('aga_torch_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_torch.c','cl_main.c','r_light.c','r_surf.c','r_bsp.c','cvar.c','mathlib.c')],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_exterior_background_uses_sky_with_infinite_depth_and_interior_resets(self):
        self.compile_run('aga_background_test.c', [Path(SOURCE)/'src/d_edge.c', Path(SOURCE)/'src/d_part.c'])
        self.compile_run('aga_sky_selection_test.c', [Path(SOURCE)/'src/r_sky.c', Path(SOURCE)/'src/mathlib.c'])
        self.compile_run('aga_sky_depth_test.c', [Path(SOURCE)/'src/d_scan.c'], cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_daynight_sky_phases_toggle_midnight_and_interior_isolation(self):
        self.compile_run('aga_daynight_test.c', [Path(SOURCE)/'src'/n for n in
            ('r_sky.c','aw_fog.c','aw_horizon.c','aw_clock.c','aw_state.c','r_part.c','mathlib.c','d_sky.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'])

    def test_light_space_night_dims_light_keeps_hue_and_shades_unlit(self):
        self.compile_run('aga_daynight_test.c', [Path(SOURCE)/'src'/n for n in
            ('r_sky.c','aw_fog.c','aw_horizon.c','aw_clock.c','aw_state.c','r_part.c','mathlib.c','d_sky.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'],
            arguments=['--night-light'])

    def test_night_tint_keeps_dark_near_greys_from_turning_rust(self):
        self.compile_run('aga_daynight_test.c', [Path(SOURCE)/'src'/n for n in
            ('r_sky.c','aw_fog.c','aw_horizon.c','aw_clock.c','aw_state.c','r_part.c','mathlib.c','d_sky.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'],
            arguments=['--night-rust'])

    def test_red_room_fog_and_red_tint_reach_the_red_ramp(self):
        # HEART-CHAMBER-COLOURS-TURN-BROWN-72: Akulakhan's Chamber's fog and red-lit surfaces drew brown. The palette's
        # dark red ramp (its entries from config/scene-palette-red-ramp.json) through the engine's own fog ramp and red
        # tint table with its floor (aw_red_tint_floor): red at every fog distance, the dim red-lit grey red, the torch
        # brighter and still red; today's tables brown (aga_daynight_test.c --red-room).
        # RED-TINT-FLOOR-ALL-ROOMS-72: the floor only in a room whose fog row is flagged (config/red-tint-floor-rooms.json
        # through tools/prepare_world_ui.interior_fog): a red-tinted room outside the list and outdoors draw the plain
        # rows, aw_red_tint_floor 0 gives the plain table in the listed room, entering or leaving it rebuilds the red
        # table once (no rebuild and no file read while the room stays), and an AWF1 table still reads.
        import json
        import re
        ramp = json.loads((ROOT / 'config/scene-palette-red-ramp.json').read_text(encoding='utf-8'))
        entries = ['%d:%d,%d,%d' % (row['index'], *row['rgb']) for row in ramp['entries']]
        self.assertEqual(len(entries), 16)
        # the engine names no room: the list is the config's, the flag the builder's (comments aside)
        for name in ('r_sky.c', 'aw_fog.c'):
            code = re.sub(r'/\*.*?\*/', '', (Path(SOURCE)/'src'/name).read_text(encoding='utf-8'), flags=re.S)
            self.assertNotIn('rifa4ef181ed', code)
            self.assertNotIn('akulakhan', code.lower())
        sky = (Path(SOURCE)/'src/r_sky.c').read_text(encoding='utf-8')
        # PALETTE-PER-AREA-72: or the showing palette set's flag 1 (aw_palset.c; the chamber's own set carries it)
        self.assertIn('if(!AW_RoomRedTintFloor() && !(r_palette_flags&R_PALETTE_RED_FLOOR))return 0;', sky)
        # the palette build never reads the room list (the scope changes no palette input)
        self.assertNotIn('red-tint-floor-rooms', (ROOT / 'tools/prepare_quake.py').read_text(encoding='utf-8'))
        self.compile_run('aga_daynight_test.c', [Path(SOURCE)/'src'/n for n in
            ('r_sky.c','aw_fog.c','aw_horizon.c','aw_clock.c','aw_state.c','r_part.c','mathlib.c','d_sky.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'],
            arguments=['--red-room', *entries])

    def test_palette_sets_switch_restores_every_byte(self):
        # PALETTE-PER-AREA-72: an area's palette set (aw_palset.c) is read into the buffers in use and what is built
        # from them follows (r_sky.c R_PaletteChanged). The fixture (aga_palset_test.c) draws a frame (the sky tile, the
        # fog pass, the sky's fog table, the warm and tint light tables, the interior fog ramp): a set equal to the
        # shared one and switching off (aw_palette_sets 0) change no byte; another palette and back restore every byte;
        # a set of light tables only keeps the shared texels, the shown fog ramp and its flag's red floor; the room's set
        # is byte 21 of its AWF2 row, the exterior's the worldspawn key; a set that cannot be read shows the shared one.
        import re
        src = Path(SOURCE)/'src'
        # the check runs first in every frame's sky setup, the map key at map begin, the setting at start after R_Init
        sky = (src/'r_sky.c').read_text(encoding='utf-8')
        start = sky.index('void R_SetSkyFrame (void)')
        self.assertLess(sky.index('if(r_palette_frame)r_palette_frame();', start), sky.index('R_RedTintFollow()', start))
        scenery = (src/'aw_scenery.c').read_text(encoding='utf-8')
        self.assertLess(scenery.index('if(aw_chim_map_begin)aw_chim_map_begin(entities);'),
                        scenery.index('if(aw_palette_map_begin)aw_palette_map_begin(entities);'))
        host = (src/'host.c').read_text(encoding='utf-8')
        self.assertLess(re.search(r'\bR_Init \(\);', host).start(), host.index('AW_PaletteSetInit ();'))
        self.assertIn('aw_palset.c', (Path(SOURCE)/'Makefile').read_text(encoding='utf-8'))
        # the engine names no area: the sets and their rooms and stores are the config's (comments aside)
        code = re.sub(r'/\*.*?\*/', '', (src/'aw_palset.c').read_text(encoding='utf-8'), flags=re.S).lower()
        for word in ('akulakhan', 'rifa4ef181ed', 'chimsol', 'chimsea', 'solstheim'):
            self.assertNotIn(word, code)
        self.compile_run('aga_palset_test.c', [src/n for n in
            ('aw_palset.c','r_sky.c','aw_fog.c','aw_horizon.c','aw_clock.c','aw_state.c','r_part.c','mathlib.c','d_sky.c')],
            cflags=['-Wall','-Werror=implicit-function-declaration','-fsanitize=address,undefined,float-cast-overflow',
                    '-fno-sanitize-recover=all'])

    def test_fog_pass_by_rows_draws_the_same_bytes(self):
        # RENDER-FOG-RAY-SKIP-75 (the pass's cost: RENDER-FOG-PASS-COST-33): aw_fog_rows 1 fogs each row's scenery right
        # of its last sky pixel without stepping the sky's view ray. The fixture (aga_fog_rows_test.c) runs the real pass
        # with the real sky and fog tables on the same frames at 0 and 1 and compares the screens byte for byte and the
        # sky pixel's inputs (the view ray's floats) bit for bit: colour
        # fog, the skyline fill, the day/night sky and the land fill (the sea path) each on and off, the debug view,
        # five view directions, three times of day, depth masks from all sky to all scenery, odd and even view widths
        # inside a screen with a padded row pitch. With the fill on, 1 runs the loop of 0. The setting is saved, 0 by
        # default; the loop of 0 stays in the source as it was (the path of 1 is a branch before it).
        src = Path(SOURCE)/'src'
        fog = (src/'aw_fog.c').read_text(encoding='utf-8')
        self.assertIn('static cvar_t aw_fog_rows={"aw_fog_rows","1",true};', fog)
        self.assertIn('Cvar_RegisterVariable(&aw_fog_rows);', fog)
        draw = fog[fog.index('void AW_FogDraw(void) {'):]
        draw = draw[:draw.index('\n}\n')]
        self.assertLess(draw.index('aw_fog_rows.value>0 && !fill'), draw.index('else if(fog || environment)for('))
        self.assertIn('if(fill && skyline[x])pixels[x]=ramp[(15<<8)+pixels[x]];',
                      draw[draw.index('else if(fog || environment)for('):])
        # the sky pixel's calls from the pass are wrapped so the fixture compares their inputs bit for bit
        self.compile_run('aga_fog_rows_test.c', [src/n for n in
            ('r_sky.c','aw_fog.c','aw_horizon.c','aw_clock.c','aw_state.c','r_part.c','mathlib.c','d_sky.c')],
            cflags=['-Wall','-Werror=implicit-function-declaration','-fsanitize=address,undefined,float-cast-overflow',
                    '-fno-sanitize-recover=all','-Wl,--wrap=R_DayNightSkyPixel'])

    def test_night_source_stars_are_one_native_pixel_behind_art_world_and_moons(self):
        self.compile_run('aga_daynight_test.c', [Path(SOURCE)/'src'/n for n in
            ('r_sky.c','aw_fog.c','aw_horizon.c','aw_clock.c','aw_state.c','r_part.c','mathlib.c','d_sky.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'],
            arguments=['10'])
        self.compile_run('aga_daynight_test.c', [Path(SOURCE)/'src'/n for n in
            ('r_sky.c','aw_fog.c','aw_horizon.c','aw_clock.c','aw_state.c','r_part.c','mathlib.c','d_sky.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'],
            arguments=['11'])

    def test_cloud_veil_preserves_classic_and_invalidates_composer_cache(self):
        for mode in (12,13):
            with self.subTest(mode=mode):
                self.compile_run('aga_daynight_test.c', [Path(SOURCE)/'src'/n for n in
                    ('r_sky.c','aw_fog.c','aw_horizon.c','aw_clock.c','aw_state.c','r_part.c','mathlib.c','d_sky.c')],
                    cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'],
                    arguments=[str(mode)])

    def test_cloud_control_v2_legacy_rollback_protected_twilight_and_coverage(self):
        self.compile_run('aga_daynight_test.c', [Path(SOURCE)/'src'/n for n in
            ('r_sky.c','aw_fog.c','aw_horizon.c','aw_clock.c','aw_state.c','r_part.c','mathlib.c','d_sky.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'],
            arguments=['14'])

    def test_guard_lights_change_world_and_rotated_brush_final_pixels(self):
        self.compile_run('aga_guard_light_surface_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_guard_torch.c','r_light.c','r_surf.c','r_bsp.c','d_surf.c','mathlib.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'])

    def test_owned_night_atlas_moons_occlusion_twinkle_and_corruption(self):
        for mode in range(6,10):
            with self.subTest(mode=mode):
                self.compile_run('aga_daynight_test.c', [Path(SOURCE)/'src'/n for n in
                    ('r_sky.c','aw_fog.c','aw_horizon.c','aw_clock.c','aw_state.c','r_part.c','mathlib.c','d_sky.c')],
                    cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'],
                    arguments=[str(mode)])

    def test_sky_cloud_roles_palette_marker_and_procedural_particle_compatibility(self):
        for mode in range(1,6):
            with self.subTest(mode=mode):
                self.compile_run('aga_daynight_test.c', [Path(SOURCE)/'src'/n for n in
                    ('r_sky.c','aw_fog.c','aw_horizon.c','aw_clock.c','aw_state.c','r_part.c','mathlib.c','d_sky.c')],
                    cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'],
                    arguments=[str(mode)])

    def test_world_terrain_rebasing_and_bidirectional_town_crossings(self):
        self.compile_run('aga_world_regions_test.c', [Path(SOURCE)/'src/aw_world.c'],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_mournhold_district_rows_join_the_one_region_table(self):
        # MOURNHOLD-EXTERIOR-CELLS-66: the Tribunal module's own rows file (world/regions-mh.awr, mhNNNN)
        self.compile_run('aga_world_regions_test.c', [Path(SOURCE)/'src/aw_world.c'],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'], arguments=['mournhold'])

    def test_coordinate_teleport_inside_the_loaded_map_without_the_region_table(self):
        # DEBUG-TP-MINIWIND-36: a MiniWind disk ships no open-world region table; dbg tp X Y resolves a point inside
        # the loaded map (its CHIM frame) and only that, and a refusal names the maps the disk holds
        self.compile_run('aga_world_regions_test.c', [Path(SOURCE)/'src/aw_world.c'],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'], arguments=['no-directory'])
        scene = (ROOT/'engine/aga/src/aw_scene.c').read_text(encoding='utf-8')
        command = re.search(r'static void teleport_command\(void\) \{(.*?)\n\}', scene, re.S).group(1)
        self.assertEqual(command.count('map_teleport(source,'), 2)
        self.assertEqual(command.count('disk_maps_note();'), 2)
        self.assertIn('loaded_map && AW_WorldLoadedTarget(sv.name,source_position,r.target,r.arrival)', scene)
        self.assertIn('return map_teleport(source_position,use_height,0);', scene)

    def test_alias_near_quad_clips_every_screen_edge(self):
        self.compile_run('aga_alias_clip_test.c', [Path(SOURCE)/'src'/n for n in
            ('r_aclip.c','r_alias.c','aw_skel.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'])

    def test_default_game_keeps_still_first_person_hands(self):
        import build_aga
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / 'default-game.cfg'
            cfg.write_bytes(b'// settings')
            build_aga.stage_actor_logic_config(tmp)
            lines = cfg.read_bytes().splitlines()
            self.assertEqual([s for s in lines if s.startswith(b'aw_fp_sway ')], [b'aw_fp_sway 2'])

    def test_torch_stride_depth_and_actual_alias_transform(self):
        self.compile_run('aga_viewmodel_bob_test.c', [Path(SOURCE)/'src'/n for n in
            ('view.c','r_alias.c','r_sprite.c','mathlib.c','aw_skel.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'])

    def test_inventory_atomic_ownership_equipment_and_condition_save(self):
        for fixture, extra in (('aga_inventory_test.c', ()), ('aga_inventory_save_test.c', ('aw_save_codec.c','aw_story.c'))):
            self.compile_run(fixture, [Path(SOURCE)/'src'/n for n in ('aw_inventory.c','aw_state.c',*extra)],
                defines=['AW_INVENTORY_RULES_ONLY'],
                cflags=['-Wall','-Wextra','-Werror','-Wno-unused-function','-Wno-unused-parameter',
                        '-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_hud_icon_table_boxes_bars_and_single_load(self):
        # HUD-STATS-29: the original weapon/magic boxes from the one icon table.
        self.compile_run('aga_hud_icons_test.c', [Path(SOURCE)/'src/aw_icons.c'],
            cflags=['-Wall','-Werror=implicit-function-declaration','-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_placed_item_pickup_through_the_use_path(self):
        # PICKUP-PLACED-58: the real focus and item tables, aim, reach and take (AW_InventoryUse)
        self.compile_run('aga_focus_pickup_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_inventory.c','aw_state.c','aw_ledger.c','aw_ledger_drops.c','mathlib.c')],
            cflags=['-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_container_strip_prompt_locks_take_and_put(self):
        # CONTAINER-WINDOW-59: the real focus table (AWF3, owners and contents), prompt, lock, E, take and put through
        # the container deltas (owned: stolen), and the strip's pure rules
        self.compile_run('aga_container_strip_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_inventory.c','aw_cstrip_rules.c','aw_state.c','aw_ledger.c','aw_ledger_drops.c','mathlib.c')],
            cflags=['-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_container_strip_open_both_ways_take_reads_once(self):
        # CONTAINER-STRIP-TAKE-STALL-59: the real strip opened by E and by the console (aw_placed container REF open):
        # the same open, takes, put, Take All and Esc; the container's data read once while open; the whole-screen
        # copy only after a change (CONTAINER-STRIP-REDRAW-COST-59)
        # DIALOGUE-COMPANION-SHARE-MISSING-68: and the strip as Companion Share (its closing question through the box
        # rules, aw_msgbox_rules.c with the shared layout)
        self.compile_run('aga_container_strip_open_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_inventory.c','aw_cstrip.c','aw_cstrip_rules.c','aw_state.c','aw_ledger.c','aw_ledger_drops.c','mathlib.c',
             'aw_msgbox_rules.c','aw_layout.c')],
            cflags=['-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_area_tables_answer_as_the_files_load_unload_and_narrow(self):
        # AREA-TABLES-59: the per-area tables built by tools/prepare_area_tables.py over a synthetic focus.awf, item
        # table and icon pack give every container's contents and owner, the item names, the placed items' records and
        # the strip's pictures exactly as the island-wide files do, with no file opened and no fallback in a loaded
        # room; a room left is kept and taken back without a read; the trim empties the cache; a container or item
        # elsewhere is narrow-loaded through the directory
        with tempfile.TemporaryDirectory() as tmp:
            id1 = Path(tmp) / 'id1'
            area_fixture(id1)
            self.compile_run('aga_area_tables_test.c', [Path(SOURCE)/'src'/n for n in
                ('aw_inventory.c','aw_state.c','aw_ledger.c','aw_ledger_drops.c','mathlib.c')],
                arguments=[str(id1)], cflags=['-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_corner_crossing_reads_nothing_the_read_ahead_read(self):
        # CHIM-CROSSING-SLUGGISH-43: walking to an exterior cell's corner, the next cells' area records and placed rows
        # are read ahead (one read a frame, under 20 ms); the crossing's frame then reads no area record, opens neither
        # the placed list nor the item table nor focus.awf, reads no picture, and the new place is whole. The exterior
        # records lie first in the pack (stored_rank). aw_placed areas ahead 0 reads at the crossing, as before.
        with tempfile.TemporaryDirectory() as tmp:
            id1 = Path(tmp) / 'id1'
            report = corner_fixture(id1)
            self.assertEqual(report['areas'], 49)
            self.assertLessEqual(report['exterior_records_end'], report['bytes'])
            self.compile_run('aga_corner_read_test.c', [Path(SOURCE)/'src'/n for n in
                ('aw_inventory.c','aw_state.c','aw_ledger.c','aw_ledger_drops.c','mathlib.c')],
                arguments=[str(id1)], cflags=['-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_levelled_contents_roll_once_and_actor_inventories(self):
        # CONTAINER-LEVELLED-CONTENTS-60 / CORPSE-LOOT-60: levelled entries rolled on the first open by the game's rule
        # and kept on the world change list; a body's inventory through the same strip data, never theft
        with tempfile.TemporaryDirectory() as tmp:
            id1 = Path(tmp) / 'id1'
            report = levelled_fixture(id1)
            self.assertEqual((report['levelled_item_lists'], report['areas_with_levelled'], report['actor_inventories'],
                              report['item_chunks'], report['item_chunk_items']), (4, 1, 1, 1, 3))
            self.compile_run('aga_levelled_contents_test.c', [Path(SOURCE)/'src'/n for n in
                ('aw_inventory.c','aw_state.c','aw_ledger.c','aw_ledger_drops.c','mathlib.c',
                 'chim/chim_actor_table.c','chim/chim_format.c')],
                arguments=[str(id1)], cflags=['-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_inventory_real_drop_placement_capacity_and_no_loss(self):
        # the old fixed table (aw_ledger_on 0) and the world change list (CELL-CHANGES-59), both through the real drop
        self.compile_run('aga_inventory_placement_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_inventory.c','aw_state.c','aw_ledger.c','aw_ledger_drops.c','mathlib.c')],
            cflags=['-fsanitize=address,undefined,float-cast-overflow','-fno-sanitize-recover=all'])

    def test_starting_outfit_worn_from_the_first_scene_once_per_game(self):
        # CHARGEN-NO-STARTING-CLOTHES-60: the player record's outfit, as tools/prepare_inventory.py writes it from a
        # synthetic master (shirt, pants, shoes on the NPC "player"), is carried and worn from the first scene spawn
        # on, also after a take marked the inventory before its first open; once per game
        import struct
        from unittest.mock import patch
        sys.path.insert(0, str(ROOT / 'tools'))
        try:
            import prepare_inventory
        finally:
            sys.path.pop(0)
        def record(kind, fields):
            data = b''.join(k.encode() + struct.pack('<I', len(v)) + v for k, v in fields)
            return kind.encode() + struct.pack('<III', len(data), 0, 0) + data
        raw = b''
        for ident, name, kind in (('common_shirt_01', 'Common Shirt', 2), ('common_pants_01', 'Common Pants', 0),
                                  ('common_shoes_01', 'Common Shoes', 1)):
            raw += record('CLOT', [('NAME', ident.encode() + b'\0'), ('FNAM', name.encode() + b'\0'),
                                   ('CTDT', struct.pack('<ifHH', kind, 1., 2, 0))])
        raw += record('NPC_', [('NAME', b'player\0')] + [('NPCO', struct.pack('<i', 1) + i.encode().ljust(32, b'\0'))
                       for i in ('common_shirt_01', 'common_shoes_01', 'common_pants_01')])
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); (base / 'Morrowind.esm').write_bytes(raw)
            with patch.object(prepare_inventory, 'resolve_data_files', return_value=base):
                report = prepare_inventory.prepare(base, base / 'id1', palette=b'\0' * 768, models=False)
            self.assertEqual(sorted(i['id'] for i in report['initial_items']),
                             ['common_pants_01', 'common_shirt_01', 'common_shoes_01'])
            self.compile_run('aga_starting_outfit_test.c', [Path(SOURCE)/'src'/n for n in
                ('aw_inventory.c','aw_state.c','aw_ledger.c','aw_ledger_drops.c','mathlib.c')],
                arguments=[str(base / 'id1')], cflags=['-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_inventory_actual_alias_preview_gear_depth_bounds_and_release(self):
        self.compile_run('aga_inventory_preview_test.c', [Path(SOURCE)/'src'/n for n in ('aw_head.c','mathlib.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'])

    def test_inventory_metadata_rejects_nonfinite_damage_and_path_escape(self):
        self.compile_run('aga_inventory_metadata_test.c', [Path(SOURCE)/'src'/n for n in ('aw_inventory.c','common.c')],
            cflags=['-Wl,--wrap=COM_FOpenFile','-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'])

    def test_inventory_fullscreen_events_real_equip_atomic_drop_and_exit(self):
        # INVENTORY-ITEM-INFO-67: with the item information box (aw_iteminfo.c) and the layout helper it is laid out by;
        # DBG-WINDOW-KEYS-75: with the rules of dbg inventory use and equip (aw_winkeys_rules.c), worked over it
        self.compile_run('aga_inventory_ui_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_worldui.c','aw_mapfog.c','aw_mapmarks.c','aw_listbox_rules.c','aw_msgbox_rules.c','aw_questbook.c','aw_jhist.c','aw_ledger.c','aw_textdef.c','aw_inventory.c','aw_harvest.c','aw_state.c','aw_save_codec.c','mathlib.c','common.c','aw_iteminfo.c','aw_winkeys_rules.c')],
            defines=['AW_INVENTORY_RULES_ONLY','AW_TEXTDEF_HOST_TEST'],
            cflags=['-Wl,--wrap=COM_FOpenFile','-Werror=implicit-function-declaration','-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'])

    def test_stats_and_magic_windows_content_grouping_keys_and_live_update(self):
        # The original's Stats window (P) and the Magic placeholder (O), aw_statswin.c; DBG-WINDOW-KEYS-75: with the rules of
        # dbg magic select (aw_winkeys_rules.c), worked over the Magic window
        self.compile_run('aga_statswin_test.c', [Path(SOURCE)/'src'/n for n in ('aw_statswin.c','aw_console_glyphs.c','aw_winkeys_rules.c')],
            cflags=['-Wl,--wrap=AW_SmallStringColor','-Wall','-Werror=implicit-function-declaration',
                    '-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_map_fog_reveal_radius_bounds_and_saved_rows(self):
        # MAP-ORIGINAL-POI-66 stage 2: the explored land (aw_mapfog.c), its reveal and its saved rows
        self.compile_run('aga_mapfog_test.c', [Path(SOURCE)/'src/aw_mapfog.c'],
            cflags=['-Wall','-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_map_markers_list_names_search_hot_and_saved_block(self):
        # MAP-MULTI-MARKERS-66 / NAV-HOT-MARKER-COMPASS-66: the named markers and the hot marker (aw_mapmarks.c)
        self.compile_run('aga_mapmarks_test.c', [Path(SOURCE)/'src/aw_mapmarks.c'],
            cflags=['-Wall','-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_world_map_journal_disk_bounds_navigation_and_modal_exit(self):
        self.compile_run('aga_worldui_test.c', [Path(SOURCE)/'src'/n for n in ('aw_worldui.c','aw_mapfog.c','aw_mapmarks.c','aw_listbox_rules.c','aw_msgbox_rules.c','aw_questbook.c','aw_jhist.c','aw_ledger.c','aw_textdef.c','aw_inventory.c','aw_state.c','aw_save_codec.c','mathlib.c')],
            defines=['AW_INVENTORY_RULES_ONLY','AW_TEXTDEF_HOST_TEST','AW_PIT_LINK'], cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_world_map_first_view_and_showmap_rule_parts(self):
        # MAP-WORLD-TAB-BLANK-67 (the in-game World view's first showing in a game: on the player, the explored land in
        # view, by every route), MAP-PLACES-SHOWN-UNVISITED-67 (ShowMap: a cell name starting with the text) and
        # MAP-VERSION-2-DEFAULT-68 (map version 2, the default: no debug buttons or lava legend, the place's name in the
        # title and its font fallback, dbg dbgmap and dbg maptype), each part alone so each fails on its own when its rule
        # breaks; the full run above has them too
        self.compile_run('aga_worldui_test.c', [Path(SOURCE)/'src'/n for n in ('aw_worldui.c','aw_mapfog.c','aw_mapmarks.c','aw_listbox_rules.c','aw_msgbox_rules.c','aw_questbook.c','aw_jhist.c','aw_ledger.c','aw_textdef.c','aw_inventory.c','aw_state.c','aw_save_codec.c','mathlib.c')],
            defines=['AW_INVENTORY_RULES_ONLY','AW_TEXTDEF_HOST_TEST'], cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'],
            argument_sets=[('world_first_view',), ('showmap_starts',), ('map_v2',)])

    def test_interior_map_plan_without_grid_and_soft_fog_edge(self):
        # INTERIOR-MAP-SPLIT-INTO-GRID-75: a room's plan on the local map without the grid: no line where the compiler
        # cut a floor into pieces (two faces of one plane sharing an edge), a room's brush parts drawn where they stand
        # (placed and turned, never piled around the room's origin), and the explored edge fading into the fog in
        # quarter steps from the room's same 32 bytes of explored squares (OpenMW filters its fog picture), never a
        # hard square step; the plan's picture stays 312 x 154 bytes. Alone, so it fails on its own; the full run above
        # has it too. Before: every cut drawn (the Census and Excise Office's floor as squares of 224 units), the parts
        # around the origin, the fog in hard 16 x 16 squares.
        self.compile_run('aga_worldui_test.c', [Path(SOURCE)/'src'/n for n in ('aw_worldui.c','aw_mapfog.c','aw_mapmarks.c','aw_listbox_rules.c','aw_msgbox_rules.c','aw_questbook.c','aw_jhist.c','aw_ledger.c','aw_textdef.c','aw_inventory.c','aw_state.c','aw_save_codec.c','mathlib.c')],
            defines=['AW_INVENTORY_RULES_ONLY','AW_TEXTDEF_HOST_TEST'], cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'],
            argument_sets=[('local_plan',)])

    def test_interior_map_picture_from_above(self):
        # MAP-LOCAL-PICTURE (INTERIOR-MAP-SPLIT-INTO-GRID-75): a room's local map is its picture from above, as OpenMW's
        # local map: every face looking up filled with its texture, shaded through the colour map's row for OpenMW's
        # map light (a floor at 0.899 of its colour), the highest surface on top; no ceiling, wall, sky or see-through
        # hole drawn; the floor under a water face shown a quarter darker; a CHIM room's placement (an entity linked into
        # the room map's leaves, not an edict) drawn once where it stands, turned; the picture fading into the fog a
        # quarter darker a step; aw_map_picture 0 or no colour map: the outline plan as before. Alone, so it fails on
        # its own; the full run above has it too. Before: the outline plan (the floor's pixel the plan's background).
        self.compile_run('aga_worldui_test.c', [Path(SOURCE)/'src'/n for n in ('aw_worldui.c','aw_mapfog.c','aw_mapmarks.c','aw_listbox_rules.c','aw_msgbox_rules.c','aw_questbook.c','aw_jhist.c','aw_ledger.c','aw_textdef.c','aw_inventory.c','aw_state.c','aw_save_codec.c','mathlib.c')],
            defines=['AW_INVENTORY_RULES_ONLY','AW_TEXTDEF_HOST_TEST'], cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'],
            argument_sets=[('local_picture',)])

    def test_interior_map_turned_by_its_north_marker(self):
        # MAP-LOCAL-NORTH (INTERIOR-MAP-SPLIT-INTO-GRID-75): a room's local map turned by the room's north marker, as
        # OpenMW turns its local map (apps/openmw/mwrender/localmap.cpp: every map position turned counter-clockwise by
        # the marker's rotation about z about the room's centre, 99-104 and 441; the player's arrow by the same,
        # 495-496); the angle read from the room map's worldspawn (_aw_north, tools/cell_numbers.py). Turned 180 degrees
        # the table, the explored end, the door, the detect mark and the player lie mirrored through the room's centre
        # and the arrow points the other way; turned 90 degrees the room stands upright, the table where a
        # counter-clockwise turn puts it; "0", a broken value or a key outside the worldspawn: north up, as before. Alone,
        # so it fails on its own; the full run above has it too. Before: every room north up.
        self.compile_run('aga_worldui_test.c', [Path(SOURCE)/'src'/n for n in ('aw_worldui.c','aw_mapfog.c','aw_mapmarks.c','aw_listbox_rules.c','aw_msgbox_rules.c','aw_questbook.c','aw_jhist.c','aw_ledger.c','aw_textdef.c','aw_inventory.c','aw_state.c','aw_save_codec.c','mathlib.c')],
            defines=['AW_INVENTORY_RULES_ONLY','AW_TEXTDEF_HOST_TEST'], cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'],
            argument_sets=[('local_north',)])

    def test_count_box_shared_by_the_panels(self):
        # ALCHEMY-NAME-AND-REPEAT-74: the inventory's count box (question, slider, number field, OK and Cancel) opened
        # over a panel (the alchemy window's Create): drawn with the panel's question, it takes every key while open,
        # Esc cancels it and leaves the panel open, digits and the slider set the count within 1 to the most, OK calls
        # the panel's own answer with it; none over no panel or for one at most. Alone, so it fails on its own; the
        # full run above has it too. Before: the box belonged to the inventory alone (does not build).
        self.compile_run('aga_worldui_test.c', [Path(SOURCE)/'src'/n for n in ('aw_worldui.c','aw_mapfog.c','aw_mapmarks.c','aw_listbox_rules.c','aw_msgbox_rules.c','aw_questbook.c','aw_jhist.c','aw_ledger.c','aw_textdef.c','aw_inventory.c','aw_state.c','aw_save_codec.c','mathlib.c')],
            defines=['AW_INVENTORY_RULES_ONLY','AW_TEXTDEF_HOST_TEST'], cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'],
            argument_sets=[('count_box',)])

    def test_journal_links_in_the_dated_entries_and_quest_entries(self):
        # JOURNAL-LOOK-NOT-ORIGINAL-75 step 2 (JOURNAL-HYPERLINKS-QUEST-ENTRIES-67): the journal's topic names in the
        # dated entries and a quest's entries as links (OpenMW 0.53 journalviewmodel.cpp seeds its keyword search with
        # the journal's topics), in the link colour, the over colour under the pointer and the pressed colour while held;
        # over a line break the link keeps its colour; a click let go over it opens the topic's page. Before: no links
        # outside the topic pages.
        self.compile_run('aga_worldui_test.c', [Path(SOURCE)/'src'/n for n in ('aw_worldui.c','aw_mapfog.c','aw_mapmarks.c','aw_listbox_rules.c','aw_msgbox_rules.c','aw_questbook.c','aw_jhist.c','aw_ledger.c','aw_textdef.c','aw_inventory.c','aw_state.c','aw_save_codec.c','mathlib.c')],
            defines=['AW_INVENTORY_RULES_ONLY','AW_TEXTDEF_HOST_TEST'], cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'],
            argument_sets=[('journal_links',)])

    def test_journal_index_on_the_right_page(self):
        # JOURNAL-LOOK-NOT-ORIGINAL-75 step 3 (OpenMW 0.53 journalwindow.cpp setOptionsMode and notifyCancel,
        # journalbooks.cpp createLatinJournalIndex): the A to Z index in two columns on the right page with Topics,
        # Quests and Cancel under it, the dated journal's left page kept on the left with its number and its links, the
        # keys' letter in the header red and the pointer's in the over blue; Cancel steps back to the letters, then to
        # the dated journal at the spread it was left at. Before: the index filled both pages, gold letters.
        self.compile_run('aga_worldui_test.c', [Path(SOURCE)/'src'/n for n in ('aw_worldui.c','aw_mapfog.c','aw_mapmarks.c','aw_listbox_rules.c','aw_msgbox_rules.c','aw_questbook.c','aw_jhist.c','aw_ledger.c','aw_textdef.c','aw_inventory.c','aw_state.c','aw_save_codec.c','mathlib.c')],
            defines=['AW_INVENTORY_RULES_ONLY','AW_TEXTDEF_HOST_TEST'], cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'],
            argument_sets=[('journal_index',)])

    def test_journal_index_v5_as_the_maintainers_mockup(self):
        # READING-PAPER-BACKGROUNDS-75 v5 (JOURNAL-INDEX-LETTERS-OVERLAP-75): the default index layout, number for
        # number from the maintainer's mockup: Topics and Quests as tabs, two ink rules, the letters in rows of 7, 6, 7
        # and 6 with whole-cell boxes that tile the grid without overlap, faded letters refused, the tabs and Cancel off
        # the grid, a letter's topics four in view and scrolled; the left page's v5 margins. Before: two columns of
        # 12-pixel rows with the buttons against them.
        self.compile_run('aga_worldui_test.c', [Path(SOURCE)/'src'/n for n in ('aw_worldui.c','aw_mapfog.c','aw_mapmarks.c','aw_listbox_rules.c','aw_msgbox_rules.c','aw_questbook.c','aw_jhist.c','aw_ledger.c','aw_textdef.c','aw_inventory.c','aw_state.c','aw_save_codec.c','mathlib.c')],
            defines=['AW_INVENTORY_RULES_ONLY','AW_TEXTDEF_HOST_TEST'], cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'],
            argument_sets=[('journal_index_v5',)])

    def test_journal_index_v5_keys_as_the_maintainers_mockup(self):
        # JOURNAL-INDEX-LETTERS-OVERLAP-75 (v5 keys): v5's index takes the mockup's keys: the arrows move a highlight
        # from box to box, Enter or Space acts on it, a typed letter opens its page, Escape backs out one step, a moving
        # pointer takes the highlight back, T, Tab and Q as before, the arrows move the rows past the four in view;
        # v3's Escape unchanged. Before: v5's index took no arrows, Enter or typed letters, and Escape closed it.
        self.compile_run('aga_worldui_test.c', [Path(SOURCE)/'src'/n for n in ('aw_worldui.c','aw_mapfog.c','aw_mapmarks.c','aw_listbox_rules.c','aw_msgbox_rules.c','aw_questbook.c','aw_jhist.c','aw_ledger.c','aw_textdef.c','aw_inventory.c','aw_state.c','aw_save_codec.c','mathlib.c')],
            defines=['AW_INVENTORY_RULES_ONLY','AW_TEXTDEF_HOST_TEST'], cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'],
            argument_sets=[('journal_index_v5_keys',)])

    def test_journal_pages_turn_with_page_keys_and_up_down(self):
        # JOURNAL-LOOK-NOT-ORIGINAL-75 step 5 (OpenMW 0.53 journalwindow.cpp notifyKeyPress: ArrowUp the previous
        # pages, ArrowDown the next): Page Up/Down and Up/Down turn the dated journal's spreads, stopping at the first
        # and the last; Up/Down step a quest's entries. Before: Up and Down did nothing in the journal's pages.
        self.compile_run('aga_worldui_test.c', [Path(SOURCE)/'src'/n for n in ('aw_worldui.c','aw_mapfog.c','aw_mapmarks.c','aw_listbox_rules.c','aw_msgbox_rules.c','aw_questbook.c','aw_jhist.c','aw_ledger.c','aw_textdef.c','aw_inventory.c','aw_state.c','aw_save_codec.c','mathlib.c')],
            defines=['AW_INVENTORY_RULES_ONLY','AW_TEXTDEF_HOST_TEST'], cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'],
            argument_sets=[('journal_paging',)])

    def test_count_box_asks_as_the_original(self):
        # BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75: the count box laid out as the original's count dialog (OpenMW 0.53
        # openmw_count_window.layout): the game's question (the Barter window's sQuanityMenuMessage02 buying, 01
        # selling) centred on the first line, the thing's name under it in place of "How many? 1 to N"; none without a
        # question, a panel or a choice; the plain box after it keeps its own lines. Alone, so it fails on its own; the
        # full run above has it too. Before: the Barter window's box showed the name alone (does not build).
        self.compile_run('aga_worldui_test.c', [Path(SOURCE)/'src'/n for n in ('aw_worldui.c','aw_mapfog.c','aw_mapmarks.c','aw_listbox_rules.c','aw_msgbox_rules.c','aw_questbook.c','aw_jhist.c','aw_ledger.c','aw_textdef.c','aw_inventory.c','aw_state.c','aw_save_codec.c','mathlib.c')],
            defines=['AW_INVENTORY_RULES_ONLY','AW_TEXTDEF_HOST_TEST'], cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'],
            argument_sets=[('count_box_ask',)])

    def test_mouse_event_order_accumulation_modal_reset_and_signed_deltas(self):
        cases = ('same_batch_tabs', 'sequential_clamp', 'game_accumulation',
                 'signed_game', 'filter', 'modal_reset', 'ui_routes', 'bounds')
        for standard, selected in (('gnu89', cases),
                                   ('gnu99', ('signed_game', 'filter', 'bounds'))):
            with self.subTest(standard=standard):
                self.compile_run('aga_mouse_event_test.c', [Path(SOURCE)/'src'/n for n in
                    ('in_amiga.c', 'cl_input.c', 'aw_worldui.c', 'aw_mapmarks.c', 'aw_listbox_rules.c', 'aw_msgbox_rules.c', 'aw_questbook.c', 'aw_jhist.c', 'aw_ledger.c', 'aw_textdef.c', 'aw_inventory.c', 'aw_state.c', 'aw_save_codec.c', 'mathlib.c')],
                    defines=['AW_INVENTORY_RULES_ONLY', 'AW_TEXTDEF_HOST_TEST'], cflags=['-fsanitize=undefined,float-cast-overflow', '-fno-sanitize-recover=all'],
                    standard=standard, argument_sets=[(case,) for case in selected])

    def test_world_ui_drag_cancels_on_focus_loss_without_lost_release(self):
        # Compile the real shared native focus-case body without Amiga SDK I/O.
        # The fixture uses actual Key_ClearStates and IN_AWClearButtons routines.
        source = (Path(SOURCE)/'src/sys_amiga.c').read_text()
        branches = re.findall(
            r'case IDCMP_ACTIVEWINDOW:\s*case IDCMP_INACTIVEWINDOW:\s*(.*?)break;',
            source, re.S)
        self.assertEqual(len(branches), 1, 'native focus case must be unambiguous')
        cases = ('focus_left', 'focus_right', 'focus_middle', 'focus_journal',
                 'normal_left', 'normal_right', 'normal_middle', 'close_reopen',
                 'selection_preserved', 'cursor_preserved', 'game_motion_discarded')
        with tempfile.TemporaryDirectory() as tmp:
            adapter = Path(tmp)/'focus.c'
            adapter.write_text('#include "quakedef.h"\nvoid AW_TestFocusEvent(void){'
                               + branches[0].strip() + '}\n')
            self.compile_run('aga_map_focus_test.c',
                [*[Path(SOURCE)/'src'/n for n in
                   ('in_amiga.c', 'cl_input.c', 'keys.c', 'aw_worldui.c', 'aw_mapmarks.c', 'aw_listbox_rules.c', 'aw_msgbox_rules.c', 'aw_questbook.c', 'aw_jhist.c', 'aw_ledger.c', 'aw_textdef.c', 'aw_inventory.c', 'aw_state.c', 'mathlib.c')], adapter],
                defines=['AW_INVENTORY_RULES_ONLY', 'AW_TEXTDEF_HOST_TEST'], cflags=['-fsanitize=undefined,float-cast-overflow', '-fno-sanitize-recover=all'],
                argument_sets=[(case,) for case in cases])

    def test_journal_history_dates_duplicates_and_capacity_transaction(self):
        self.compile_run('aga_journal_state_test.c', [Path(SOURCE)/'src/aw_state.c'],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_journal_book_lists_every_kept_quest_by_name(self):
        # JOURNAL-BOOK-32-QUESTS-59: the book's quests from the kept stages on the world change list, no 32 limit
        self.compile_run('aga_questbook_test.c', [Path(SOURCE)/'src'/n for n in ('aw_questbook.c','aw_ledger.c')],
            cflags=['-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_dated_journal_history_on_the_change_list_and_in_saves(self):
        # JOURNAL-ORIGINAL-VIEW-59: the dated history past 32 quests and 256 entries, its save feature 128 both ways,
        # an older save's 32-slot history taken over
        self.compile_run('aga_jhist_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_jhist.c','aw_ledger.c','aw_questbook.c','aw_save_codec.c','aw_state.c','mathlib.c')],
            cflags=['-fsanitize=address,undefined','-fno-sanitize-recover=all'])
        # JOURNAL-NO-ROW-NOTICE-76: the host asks the journal table for a stage above the kept index too (up to
        # v0.0.76-dev3 only at or below it, so a stage with no row was dated with the notice), and a stage with no row
        # sets the index alone, as SetJournalIndex does, before the dated 32-slot copy and the notice
        host = (Path(SOURCE)/'src/aw_mwhost.c').read_text(encoding='utf-8')
        body = host.split('static void host_journal_set(int topic,int32_t index,int advance){')[1].split('\n}')[0]
        self.assertIn('aw_journal_entry_exists?aw_journal_entry_exists(name,index):index<=current?0:1', body)
        self.assertNotIn('index<=current && aw_journal_entry_exists?', body)
        alone = body.index('if((r&AW_JH_RAISE) && !(r&(AW_JH_NOTICE|AW_JH_SILENT))){')
        self.assertLess(body.index('AW_StateSet(&aw_state,AW_JOURNAL,name,index);', alone),
                        body.index('AW_JournalAdd(&aw_state,name,index)'))
        self.assertLess(body.index('return;', alone), body.index('aw_journal_updated()'))
        # JOURNAL-NOTICE-EMPTY-ENTRY-67: an entry with empty text is raised and dated as any entry (the silent answer
        # is not the index alone), the notice only for AW_JH_NOTICE; the table's answer is 2 for an empty text and
        # the book leaves such an entry out of the dated journal (OpenMW Journal::addEntry)
        self.assertIn('if((r&AW_JH_NOTICE) && aw_journal_updated)aw_journal_updated();', body)
        ui = (Path(SOURCE)/'src/aw_worldui.c').read_text(encoding='utf-8')
        exists = ui.split('static int journal_entry_exists(const char *id,int32_t index){')[1].split('\n}')[0]
        self.assertIn('return length<=1?2:1;', exists)
        dated = ui.split('static int book_dated(void){')[1].split('\n}\n')[0]
        self.assertIn('else if(!book->raw[0])continue;', dated)

    def test_dialogue_speaker_functions_and_disposition_terms(self):
        # DIALOGUE-COMPLETE-58: SameSex, SameRace, ShouldAttack through the shared evaluator; disease, drawn weapon, Charm
        self.compile_run('aga_dial_rules_test.c', [Path(SOURCE)/'src/aw_dial.c', Path(SOURCE)/'src/aw_glut.c'],
            defines=['AW_GLUT_HOST_TEST'], cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_dialogue_link_clicks_after_the_first(self):
        # DIALOGUE-LINKS-62 (v0.0.62-dev1): A, then B in the new answer, A again, C, in the topic and barter lists and
        # after scrolling; the old rule (the linkable set rebuilt only with the topic list) loses the second click
        self.compile_run('aga_dial_links_test.c', [Path(SOURCE)/'src/aw_dial_links.c'],
            cflags=['-fsanitize=address,undefined','-fno-sanitize-recover=all'])
        win = (Path(SOURCE)/'src/aw_dialwin.c').read_text(encoding='utf-8')
        body = win.split('static void refresh(void){')[1].split('\n}')[0]
        self.assertIn('if(linkable){\n        if(topics_at>=0)AW_DialLinksSet(', body)
        self.assertIn('AW_DialTopicList(&conv,known,&state,topics,AW_DIAL_MAX_TOPICS)', body)
        self.assertIn('AW_DialLinkHit(hits,nhits,mouse_x,mouse_y,row_h())', win)
        # DIALOGUE-SCROLLBARS-62: both panes' bars drawn every frame, a plain click and a held drag scroll them
        draw = win.split('static void draw(void){')[1].split('\n}')[0]
        self.assertIn('draw_bar(BAR_TEXT);', draw)
        self.assertIn('draw_bar(BAR_LIST);', draw)
        self.assertIn('if(b>=0){bar_click(b,mouse_y);return 1;}', win)
        self.assertIn('aw_worldui_panel_drag=bar_dragged;', win)
        ui = (Path(SOURCE)/'src/aw_worldui.c').read_text(encoding='utf-8')
        self.assertIn('if(modal==4 && drag==K_MOUSE1 && aw_worldui_panel_drag)', ui)

    def test_prefetch_byte_identity_cancellation_eviction_and_low_memory_fallback(self):
        self.compile_run('aga_stream_test.c', [Path(SOURCE)/'src/aw_stream.c'],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_sprite_scale_frame_bounds_leaf_membership_and_legacy_messages(self):
        self.compile_run('aga_sprite_scale_test.c', [Path(SOURCE)/'src'/n for n in ('r_sprite.c','r_efrag.c','model.c','cl_parse.c','mathlib.c','aw_skel.c','aw_skel_load.c')],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_sprite_scaled_authored_origins_match_pixels_and_occlusion(self):
        self.compile_run('aga_sprite_mapping_test.c',
            [Path(SOURCE)/'src'/n for n in ('r_sprite.c','d_sprite.c','mathlib.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'])

    def test_sprite_stream_matches_generic_pixels_groups_and_bounded_pack_member(self):
        self.compile_run('aga_sprite_stream_test.c', [Path(SOURCE)/'src'/n for n in SKEL_MODEL],
            cflags=['-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_sprite_stream_dispatch_precedes_full_file_staging(self):
        source=(Path(SOURCE)/'src/model.c').read_text(encoding='utf-8')
        self.assertIn('#define AW_STREAM_SPRITES 1',source)
        self.assertLess(source.index('if(Mod_TryStreamSprite(mod))return mod;'),
                        source.index('COM_LoadStackFile (mod->name'))

    def test_optional_alias_budget_default_cap_and_invalid_settings(self):
        self.compile_run('aga_alias_budget_test.c', [Path(SOURCE)/'src'/n for n in SKEL_MODEL])

    def test_gallery_lookup_variants_keys_bounds_and_return_scene(self):
        # aw_cam_rules.c: dbg cam orbit's speed step, the 360 turn's - and + (NPCGALLERY-ORBIT-HOTKEY-70); aw_gallery_view.c
        # and aw_skel.c: the views for stills, the part framed measured on the skeletal block (NPC-FACE-GALLERY-RANKED-73)
        self.compile_run('aga_gallery_test.c', [Path(SOURCE)/'src'/n for n in ('aw_gallery.c','aw_intro.c','aw_story.c','aw_state.c','keys.c','in_amiga.c','aw_cam_rules.c',
                                                                                'aw_gallery_view.c','aw_skel.c')],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_npc_visible_head_close_target_and_bounded_ground_contact(self):
        self.compile_run('aga_npc_contact_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_scene.c', 'mathlib.c')],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_modifier_qualifiers_lost_shift_caps_and_focus_reset(self):
        self.compile_run("aga_modifier_state_test.c", [Path(SOURCE)/"src/keys.c"])

    def test_console_history_arrows_from_native_raw_keys(self):
        self.compile_run("aga_console_history_test.c", [Path(SOURCE)/"src/keys.c"],
            cflags=['-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_configurable_map_desktop_flight_keys_and_literal_console_input(self):
        self.compile_run("aga_keymap_test.c", [Path(SOURCE)/"src/keys.c"])

    def test_legacy_numeric_view_binds_preserve_custom_slots(self):
        self.compile_run('aga_controls_migration_test.c', [Path(SOURCE)/'src/keys.c'])

    def test_console_half_full_closed_and_escape(self):
        self.compile_run('aga_console_cycle_test.c', [Path(SOURCE)/'src/console.c'])

    def test_sprite_background_depth_and_wall_occlusion(self):
        self.compile_run('aga_sprite_depth_test.c', [Path(SOURCE)/'src/d_sprite.c'])

    def test_brush_model_rotation_zero_yaw_and_cached_paths(self):
        self.compile_run('aga_rotate_bmodel_test.c', [Path(SOURCE)/'src'/n for n in
            ('r_bsp.c', 'r_efrag.c', 'mathlib.c')],
            cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])

    def test_engine_text_number_conversion_matches_c_library(self):
        # ENGINE-FPSP-MISSING-31: no C library float parsing/printing in the engine.
        self.compile_run('aga_format_test.c', [Path(SOURCE)/'src/aw_format.c'],
            cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])

    def test_fpu_support_status_line_and_command(self):
        self.compile_run('aga_fpu_status_test.c', [Path(SOURCE)/'src/aw_fpu_status.c'],
            cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])
        host = (Path(SOURCE)/'src/host.c').read_text()
        self.assertEqual(host.count('AW_FpuStatusInit ();'), 1)
        self.assertLess(host.index('AW_FpuCountInit ();'), host.index('AW_FpuStatusInit ();'))

    def test_table_sine_cosine_accuracy_and_exact_quadrants(self):
        self.compile_run('aga_sintable_test.c', [Path(SOURCE)/'src/mathlib.c'],
            cflags=['-fsanitize=undefined,float-cast-overflow', '-fno-sanitize-recover=all'])

    def test_brush_fragments_do_not_use_far_culled_leaf_keys(self):
        self.compile_run('aga_brush_culling_test.c', [Path(SOURCE)/'src'/n for n in
            ('r_bsp.c', 'r_efrag.c', 'mathlib.c')])

    def test_brush_model_face_without_edges_is_left_out_not_fatal(self):
        # CRASH-BMODEL-NO-EDGES-CAVERN-72: the clipped and one-leaf submodel paths leave out a face with no
        # edges (the clipped path also one over its edge buffer), draw the rest and name the model once.
        self.compile_run('aga_bmodel_no_edges_test.c', [Path(SOURCE)/'src'/n for n in
            ('r_bsp.c', 'r_efrag.c', 'mathlib.c')],
            cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])

    def test_dialogue_modes_preserve_panel_and_transparent_names(self):
        self.compile_run('aga_dialogue_test.c', [Path(SOURCE)/'src/aw_ui.c'])

    def test_night_lamps_read_per_cell_and_light_the_nearest_at_night(self):
        self.compile_run('aga_lamps_test.c', [Path(SOURCE)/'src/aw_lamps.c'],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_location_fog_day_night_blend(self):
        self.compile_run('aga_fog_location_test.c', [Path(SOURCE)/'src/aw_fog_location.c'],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_remote_console_command_and_state_files(self):
        # the fixture sees malloc and free (ENGINE-STATIC-BUFFER-AUDIT-75: the buffers held only while aw_remote is on)
        self.compile_run('aga_remote_test.c', [Path(SOURCE)/'src/aw_remote.c'],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all','-Wl,--wrap=malloc,--wrap=free'])

    def test_head_preview_workspace_held_only_while_shown(self):
        # ENGINE-STATIC-BUFFER-AUDIT-75: the character screen's head preview takes its workspace (105,084 bytes) at the
        # first load after a clear, keeps it while faces and hair are cycled, gives it back at the clear; refused memory
        # fails the load and says so; the pictures equal the static buffers' (tests/aga_head_work_test.c)
        self.compile_run('aga_head_work_test.c', [Path(SOURCE)/'src'/n for n in ('aw_head.c', 'mathlib.c')],
                         cflags=['-Wall', '-Wno-unused-function', '-Werror', '-fsanitize=undefined,float-cast-overflow',
                                 '-fno-sanitize-recover=all', '-Wl,--wrap=malloc,--wrap=free'])

    def test_npc_parts_table_held_only_while_on(self):
        # ENGINE-STATIC-BUFFER-AUDIT-75: residents from parts (dbg camera npcs) take their table of 96 assembled
        # residents when switched on and give it back when switched off; refused memory leaves them off and says so
        self.compile_run('aga_npc_parts_cache_test.c',
                         [Path(SOURCE)/'src/aw_npc_parts.c', Path(SOURCE)/'src/aw_player_parts.c'],
                         cflags=['-Wall', '-Wno-unused-function', '-Werror', '-fsanitize=undefined',
                                 '-fno-sanitize-recover=all', '-Wl,--wrap=malloc,--wrap=calloc,--wrap=free'])

    # CHIM-FRAME-SOURCE-CONVERSION-59: callers on a CHIM frame map, through the real shared conversion (aw_world.c)
    # on a disk without the region table: the lighting kind (night lamps, both directions) and the readout kind (the
    # remote state file's GLOBAL line); the script host's map-load decision is in aga_world_regions_test.c (frame_maps),
    # the frame's own half in aga_chim_world_test.c (ring).
    def test_night_lamps_on_a_chim_frame_map(self):
        self.compile_run('aga_lamps_test.c', [Path(SOURCE)/'src/aw_lamps.c', Path(SOURCE)/'src/aw_world.c'],
            defines=['AW_FRAME_MAP'], cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_remote_state_global_line_on_a_chim_frame_map(self):
        self.compile_run('aga_remote_test.c', [Path(SOURCE)/'src/aw_remote.c', Path(SOURCE)/'src/aw_world.c'],
            defines=['AW_FRAME_MAP'],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all','-Wl,--wrap=malloc,--wrap=free'])

    def test_wait_cancel_bounds_calendar_and_debug_time(self):
        for flags in ([],['AW_PIT_LINK']):
            self.compile_run('aga_wait_test.c', [Path(SOURCE)/'src'/n for n in
                ('aw_wait.c','aw_rest_rules.c','aw_clock.c','aw_state.c','view.c','r_sky.c','mathlib.c','aw_questbook.c')],
                defines=flags, cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_scenery_cannot_displace_late_npcs_from_visible_list(self):
        self.compile_run('aga_visible_entities_test.c', [Path(SOURCE)/'src/r_efrag.c', Path(SOURCE)/'src/mathlib.c'],
            cflags=['-fsanitize=address,undefined','-fno-sanitize-recover=all'])

    def test_loading_services_music_without_clearing_dma_or_loading_sfx(self):
        self.compile_run('aga_loading_audio_test.c', [Path(SOURCE)/'src'/n for n in
            ('snd_dma.c', 'snd_mix.c')])

    def test_character_catalogue_and_preview_decoder_bounds(self):
        self.compile_run('aga_character_assets_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_character.c','aw_head.c')],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_character_stats_conditional_state_and_save_corruption(self):
        # aw_levelup_rules.c: a skill book's read mark through a save and load (SKILL-BOOKS-MISSING-62)
        self.compile_run('aga_character_state_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_character.c','aw_story.c','aw_state.c','aw_save_codec.c','aw_clock.c','aw_levelup_rules.c')],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_chargen_class_list_and_review_sheet(self):
        # CHARGEN-CENSUS-57 (a): class list with details; review sheet with derived stats and grouped skills
        self.compile_run('aga_chargen_class_review_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_character.c','aw_story.c','aw_state.c','aw_save_codec.c','aw_clock.c')],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_authored_rotated_barriers_and_release_condition(self):
        self.compile_run('aga_barrier_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_barrier.c','aw_story.c','aw_state.c','mathlib.c')],
            cflags=['-fsanitize=undefined','-fno-sanitize-recover=all'])

    def test_fighting_permissions_survive_office_exit_and_release(self):
        self.compile_run("aga_controls_test.c", [Path(SOURCE)/"src"/n for n in
            ("aw_intro.c", "aw_story.c", "aw_state.c")],
            cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all"])

    def test_dock_automatic_interception_and_speech_gates(self):
        self.compile_run("aga_opening_test.c", [Path(SOURCE)/"src"/n for n in
            ("aw_opening.c", "aw_story.c", "aw_state.c", "mathlib.c")],
            cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all"])

    def test_opening_speaker_faces_the_player_while_speaking(self):
        # NPC-CONVERSATION-FACING-23: the speaker turns after the player for as long as its line plays; walks and the
        # dock guard's own turn at his post keep theirs
        self.compile_run("aga_speaker_face_test.c", [Path(SOURCE)/"src"/n for n in
            ("aw_nav.c", "aw_story.c", "aw_state.c", "mathlib.c")],
            cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all"])

    def test_two_dimensional_arrays_respect_row_bounds(self):
        for mode in ("texinfo", "particles"):
            with self.subTest(mode=mode):
                self.compile_run("aga_array_bounds_test.c",
                    [Path(SOURCE)/"src"/n for n in SKEL_MODEL] + [Path(SOURCE)/"src/r_part.c", Path(SOURCE)/"src/mathlib.c"],
                    cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all"], arguments=[mode])

    def test_ship_ambience_gain_is_local_to_static_prison_channels(self):
        self.compile_run("aga_ship_ambience_test.c", [Path(SOURCE)/"src/snd_dma.c", Path(SOURCE)/"src/mathlib.c"])

    def test_area_sounds_budget_falloff_and_loop(self):
        # SOUND-MARKERS-58: OpenMW's volume curve and falloff, the six mixed sounds (the loudest first, one channel a
        # sound), the fades, the mixer's own loop, a taken light silent, the last map's samples freed at the swap
        self.compile_run("aga_arealoop_test.c", [Path(SOURCE)/"src/aw_arealoop.c"],
                         cflags=["-fsanitize=address,undefined", "-fno-sanitize-recover=all"])

    def test_sound_name_table_never_fills(self):
        # AUDIO-SFX-NAME-TABLE-FULL-58: more than MAX_SFX different sounds in a session, the newest still found
        self.compile_run("aga_sfx_names_test.c", [Path(SOURCE)/"src/snd_dma.c", Path(SOURCE)/"src/mathlib.c"])

    def test_movie_stream_clock_skip_and_bounds(self):
        self.compile_run("aga_movie_test.c", [ROOT/"engine/aga/src/aw_movie.c"])

    def test_quick_test_build_marker_and_missing_movie(self):
        # tools/build.py --exclude: id1/excluded-content.txt (aw_excluded.c) and aw_movie.c without videos.
        self.compile_run("aga_excluded_test.c", [ROOT/"engine/aga/src/aw_movie.c", ROOT/"engine/aga/src/aw_excluded.c"],
            cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all"])

    def test_alias_decode_preserves_hot_cache_with_real_allocator(self):
        self.compile_run("aga_alias_residency_test.c", [Path(SOURCE)/"src"/n for n in SKEL_MODEL] + [Path(SOURCE)/"src/mathlib.c"],
                         cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all", "-Wl,--wrap=malloc"])

    def test_pinned_blocks_leave_the_area_models_one_room(self):
        # FIGHT-FRAMES-REOPEN-MODELS-74: the real cache (zone.c). The player's kept parts pinned between the previous
        # area's models split the cache, and every frame read the new area's actors from their files again; a pinned
        # block now moves to the top end (Cache_Pin, and a hunk's move of it), so each actor is read once and stays
        self.compile_run("aga_cache_pinned_top_test.c", [],
                         cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all"])

    def test_alias_staging_is_released_before_cache_allocation(self):
        self.compile_run("aga_alias_cache_test.c", [Path(SOURCE)/"src"/n for n in SKEL_MODEL] + [Path(SOURCE)/"src/mathlib.c"])

    def test_alias_coarse_frustum_keeps_intersecting_bounds(self):
        self.compile_run("aga_alias_cull_test.c", [Path(SOURCE)/"src/r_alias.c", Path(SOURCE)/"src/aw_skel.c"])

    def test_actor_step_matches_scaled_player_limit(self):
        self.compile_run("aga_actor_step_test.c", [Path(SOURCE)/"src/sv_move.c",Path(SOURCE)/"src/mathlib.c"])

    def test_speech_clock_end_interrupt_and_missing_envelope(self):
        # NPC-TALK-MOUTH-STILL-69: also a pool voice line (a script's Say, the voice table's lines) on a speaker with the
        # talk poses gets its envelope from its samples, and aw_speech_envelope 0 keeps the previous method
        self.compile_run("aga_speech_test.c", [ROOT/"engine/aga/src/aw_speech.c"],
                         cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])

    def test_every_started_sound_hands_its_samples_to_the_speech_tracks(self):
        # NPC-TALK-MOUTH-STILL-69 (broken by 49449ba84, v0.0.62): S_StartSound passes the loaded samples, so a voice line
        # without a .lip beside it (sound/pool/a<hash>.wav) still drives the speaker's talk poses
        source = (Path(SOURCE)/'src/snd_dma.c').read_text(encoding='utf-8')
        self.assertIn('AW_SpeechStartPcm(entnum,entchannel,sfx->name,paintedtime,sc->length,shm->speed,'
                      '(int)target_chan->pos,sc->data,sc->width);', source)
        self.assertNotIn('AW_SpeechStart(entnum,', source)
        speech = (ROOT/'engine/aga/src/aw_speech.c').read_text(encoding='utf-8')
        self.assertIn('cvar_t aw_speech_envelope={"aw_speech_envelope","1",false,false,1};', speech)
        debug = (ROOT/'engine/aga/src/aw_debug.c').read_text(encoding='utf-8')
        self.assertIn('Cvar_RegisterVariable(&aw_speech_envelope);Cmd_AddCommand("aw_speech_status",speech_status);', debug)

    def test_skeletal_npc_mouth_from_the_talk_pack(self):
        # NPC-TALK-MOUTH-STILL-69, NPC-TALK-POSES-ONLY-OPENING-69: a skeletal NPC's head vertices follow the original
        # head's Talk morph from the talk pack (tools/talk_pack.py) while it speaks
        self.compile_run("aga_talkpack_test.c", [ROOT/"engine/aga/src/aw_talkpack.c",
                                                 ROOT/"engine/aga/src/aw_npc_face.c"],
                         cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])

    def test_character_creation_person_from_parts_keeps_its_face(self):
        # NPC-STRIP-ALL-72, NPC-TALK-MOUTH-STILL-69: a character-creation person drawn from parts alive (an item taken
        # from it) maps its own frames onto the parts' table and keeps its own model's face: the copy drawn in its place
        # moves its mouth with the voice, level by level, and its lid with the blink
        self.compile_run("aga_npc_face_test.c", [ROOT/"engine/aga/src/aw_npc_face.c", ROOT/"engine/aga/src/aw_speech.c",
                                                 ROOT/"engine/aga/src/aw_talkpack.c", ROOT/"engine/aga/src/aw_skel.c"],
                         cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])
        parts = (ROOT/'engine/aga/src/aw_npc_parts.c').read_text(encoding='utf-8')
        self.assertIn('aw_talk_face_of=face_of;', parts)
        self.assertIn('if(b->pose==-1 && ok && np_assemble(b,ent->model,h,table,npc.female))b->pose=AW_BODY_NP_FRAMES;',
                      parts)
        self.assertIn('return AW_FaceTableFrame(ent->frame,np->idle0,np->idle1,np->walk0,np->walk1);', parts)
        self.assertIn('aw_npc_face.c', (ROOT/'engine/aga/Makefile').read_text(encoding='utf-8'))

    def test_talk_pack_wired_into_speech_renderer_and_debug(self):
        # the speech tracks ask the pack for a skeletal speaker's head; the alias renderer keys the pose by the talk
        # level and poses the talking vertices again; aw_debug.c sets the hooks (NULL in the other fixtures)
        speech = (ROOT/'engine/aga/src/aw_speech.c').read_text(encoding='utf-8')
        self.assertIn('(talker(entity) || (aw_speech_talker && aw_speech_talker(entity,&head)))', speech)
        alias = (ROOT/'engine/aga/src/r_alias.c').read_text(encoding='utf-8')
        self.assertIn('talk = R_AliasTalkLevel ? R_AliasTalkLevel (currententity) : 0;', alias)
        self.assertIn('R_AliasTalkApply (currententity, paliashdr, &block, (const float (*)[3][4])world, '
                      '(unsigned char *)slot->verts);', alias)
        self.assertIn('bones_key != posed_key', alias)
        debug = (ROOT/'engine/aga/src/aw_debug.c').read_text(encoding='utf-8')
        self.assertIn('aw_speech_talker=AW_TalkTalker;R_AliasTalkLevel=AW_TalkLevelOf;R_AliasTalkApply=AW_TalkApplyOf;',
                      debug)
        self.assertIn('aw_talkpack.c', (ROOT/'engine/aga/Makefile').read_text(encoding='utf-8'))

    def test_path_grid_collision_stop_and_escort_wait(self):
        self.compile_run("aga_nav_test.c", [ROOT/"engine/aga/src/aw_nav.c",Path(SOURCE)/"src/mathlib.c"])

    def test_paper_font_isolated_from_small_ui_and_safe_fallback(self):
        for mode in ("valid", "missing", "corrupt", "wrong-size", "truncated", "oversized", "allocation"):
            with self.subTest(mode=mode):
                self.compile_run("aga_paper_font_test.c", [ROOT/"engine/aga/src/aw_ui.c"],
                    cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all", "-Wl,--wrap=malloc"],
                    arguments=[mode])

    def test_ui_fonts_held_at_their_files_length(self):
        # UI-FONT-BUFFERS-EXACT-75: the menu font and the reading screens' option 1 font each in an allocation of its
        # file's length (aw_ui.c read_font, select_font, small_font_begin), on synthetic fonts: a new font replaces the
        # old only once read and valid; an invalid, too long or unallocatable file keeps the font in use; the readable
        # fallback holds none; no memory for the book font is said once, never retried per frame. Fails on
        # v0.0.75-dev12, whose two fonts were static 26,624-byte arrays.
        self.compile_run("aga_ui_font_buffers_test.c", [Path(SOURCE)/'src/aw_layout.c'],
            cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all", "-Wl,--wrap=malloc", "-Wl,--wrap=free"],
            argument_sets=[("exact",), ("booknomem",)])

    def test_reader_books_and_scrolls_on_the_paper(self):
        # READING-PAPER-BACKGROUNDS-75 (D3): the real book and scroll reader (aw_reader.c) with stubs that record what
        # it draws, on synthetic texts: a book on the open book (x 22 wrapped at 127, x 171 at 129, the journal's
        # rows), a scroll or a note on the scroll (x 25 at 271), a books.awb of before the scroll flag read as books,
        # the word pictures or their text, the paper and its palette hook only while a text is open. Fails on
        # v0.0.75-dev12 (one white page of 8 lines at 274 pixels, no paper). READER-TITLE-SHOWN-TWICE-76: no name over
        # a book's, a scroll's or a book record note's text, a speaker's name kept; READER-BUTTON-WORDS-ILLEGIBLE-76: a
        # book's pictures in three states, a scroll's words at 13 in the dialogue's golds with its inks shown. Both fail
        # on v0.0.76-dev2 (the name as page 0's heading, the book's pictures on the scroll's dark back).
        self.compile_run("aga_reader_paper_test.c", [Path(SOURCE)/'src/aw_reader.c'],
            cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all"])

    def test_ui_fonts_neither_static_nor_on_the_stack(self):
        # UI-FONT-BUFFERS-EXACT-75: aw_ui.c compiled alone. font_storage and book_font are pointers (up to v0.0.75-dev12
        # two 26,624-byte arrays held all game), and select_font's frame is small (it read each candidate into a
        # 26,624-byte local array). The frame is the compiler's own stack usage figure; a function it does not list is
        # unmeasured, which fails.
        tree = Path(SOURCE).resolve()
        with tempfile.TemporaryDirectory() as tmp:
            tree_project_version().generate_native(ROOT/'VERSION', Path(tmp))
            obj = Path(tmp)/'aw_ui.o'
            result = subprocess.run(['cc', '-std=gnu89', '-O1', '-fno-inline', '-fstack-usage', '-c',
                                     '-include', str(ROOT/'tests/aga_test_files.h'), '-I'+tmp, '-I'+str(tree/'src'),
                                     str(tree/'src/aw_ui.c'), '-o', str(obj)], capture_output=True, text=True, cwd=tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            frames = {}
            for line in (Path(tmp)/'aw_ui.su').read_text().splitlines():
                where, size = line.split('\t')[:2]
                frames[where.rsplit(':', 1)[-1]] = int(size)
            self.assertIn('select_font', frames)
            self.assertLess(frames['select_font'], 1024, frames['select_font'])
            symbols = subprocess.run(['nm', '-S', str(obj)], capture_output=True, text=True)
            self.assertEqual(symbols.returncode, 0, symbols.stderr)
            sizes = {p[3]: int(p[1], 16) for p in (line.split() for line in symbols.stdout.splitlines()) if len(p) == 4}
            for name in ('font_storage', 'book_font'):
                self.assertIn(name, sizes)
                self.assertLessEqual(sizes[name], 16, name)

    @staticmethod
    def write_paper_fixture(reading):
        """A synthetic reading paper in READING (no game data), the files tools/prepare_reading.py writes: the bank
        (25 + 1 entries of 225-253 without the window inks), the spread (320 x 200), the bookmark (142 x 184) and the
        word pictures prev, next, topics, quests, cancel, quests_all and quests_active at the original's sizes (idle,
        over and pressed stacked; 240 where the page shows through); close is left out (its text is drawn)."""
        reading.mkdir(parents=True)
        bank = [i for i in range(225, 254) if i not in (236, 240, 253)]
        (reading/'paper-bank.txt').write_text(
            ''.join('%d %d %d %d\n' % (i, 150 + k * 3, 130 + k * 3, 90 + k * 2) for k, i in enumerate(bank)))

        def awi(name, w, h, pixel):
            (reading/name).write_bytes(b'AWI1' + w.to_bytes(2, 'little') + h.to_bytes(2, 'little') +
                                       bytes(pixel(x, y) for y in range(h) for x in range(w)))
        # paper in patches of 21 entries, as the original's paper asks for about 40 paper and ink pairs a frame
        awi('spread.awi', 320, 200, lambda x, y: bank[(x // 24 + (y // 30) * 3) % 21] if 3 < x < 316 else 10 + y % 5)
        awi('index.awi', 142, 184, lambda x, y: bank[(x // 20 + (y // 24) * 2 + 5) % 21])
        sizes = {'prev': (26, 11), 'next': (26, 11), 'topics': (33, 14), 'quests': (32, 12), 'cancel': (31, 11),
                 'quests_all': (41, 10), 'quests_active': (56, 10)}
        for word, (w, h) in sizes.items():
            awi('btn_%s.awi' % word, w, 3 * h, lambda x, y, h=h: 240 if (x + y) % 3 == 0 else 20 + y // h * 7 + x % 5)

    def test_reading_font_option_2_default_tables_links_and_fallbacks(self):
        # READING-FONT-STYLE-2-AA-75 (docs/PAPER_FONT_OPTIONS.md "Font option 2"): the real renderer (aw_ui.c) and the
        # journal's own link boxes (aw_worldui.c linked_line) on fonts the build's converter makes from a synthetic
        # bitmap font: option 2 drawn by default, every advance, line and placement as option 1's, option 1 chosen
        # draws what it drew, one colour table per paper and ink from the palette, never one on a letter's own pixels,
        # the clipping, the console command; a missing file silently, a bad one with one line: option 1
        sys.path[:0] = [str(ROOT/'tools'), str(ROOT/'tests')]
        try:
            import prepare_ui
            import reading_font_aa
            from test_reading_font import write_fnt
        finally:
            del sys.path[:2]
        with tempfile.TemporaryDirectory() as tmp:
            fnt = write_fnt(Path(tmp)/'Fonts')
            option1 = prepare_ui.pack_font(fnt, 12)
            option2 = reading_font_aa.build(option1, None, fnt)[0]
            wider = bytearray(option2)
            wider[8+8*ord('e')+6] += 1
            oversized = bytearray(option2.ljust(26625, b'\0'))
            oversized[6:8] = (26625-2056).to_bytes(2, 'little')
            cases = {'valid': option2, 'missing': None, 'corrupt': b'AWQ1'+option2[4:], 'advance': bytes(wider),
                     'oversized': bytes(oversized), 'truncated': option2, 'allocation': option2}
            for mode, data in cases.items():
                gfx = Path(tmp)/mode/'gfx'
                gfx.mkdir(parents=True)
                (gfx/'magic14.awf').write_bytes(prepare_ui.pack_font(fnt, 14))
                (gfx/'book12.awf').write_bytes(option1)
                if data is not None:
                    (gfx/'reading12.awp').write_bytes(data)
            # READING-FONT-SIZES-75: the reading letters at 13 to 15 (READING_SETS) from the same synthetic font
            # (aga_reading_font_test.c letters_checks; the journal's v5 index in aga_reading_font_links.c
            # journal_v5_checks)
            for size, letters in reading_font_aa.READING_SETS.items():
                at_size = reading_font_aa.build(prepare_ui.pack_font(fnt, size), None, fnt, size=size)[0]
                (Path(tmp)/'valid'/(reading_font_aa.LETTERS_ASSET % size)).write_bytes(
                    reading_font_aa.pack_letters(at_size, letters))
            # READING-PAPER-BACKGROUNDS-75 D2: a fixture paper for the journal (tests/aga_reading_font_links.c
            # journal_paper_checks): the bank's 26 entries, the spread, the bookmark and seven word pictures (no close)
            self.write_paper_fixture(Path(tmp)/'valid'/'reading')
            # JOURNAL-LOOK-NOT-ORIGINAL-75: the journal's draw on a fixture book (the dated view's layout)
            self.compile_run("aga_reading_font_test.c",
                [Path(SOURCE)/'src/aw_layout.c', ROOT/'tests/aga_reading_font_links.c',
                 Path(SOURCE)/'src/aw_questbook.c'],
                cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all", "-Wl,--wrap=malloc"],
                argument_sets=[(str(Path(tmp)/mode), mode) for mode in cases])

    def test_reading_paper_bank_remap_art_and_fallbacks(self):
        # READING-PAPER-BACKGROUNDS-75 (docs/PAPER_FONT_OPTIONS.md "The reading screens' paper"): the real renderer
        # (aw_ui.c AW_UIPaper*) on fixture files: the bank shown exactly over the palette in use, which is never written;
        # no colour pick on the bank while it shows but where it shows the colour exactly (252, the journal's pressed
        # link colour); the cursor and the frame with no pixel in a paper colour, each within
        # the nearest pick's distance of its own colour; the reading font's tables judged in the shown palette; the page
        # art and word pictures drawn and clipped; the bytes held and 0 after close; a missing, bad or unallocated bank
        # or picture leaves the screen as before with one console line (none when missing)
        def awi(w, h, pixel):
            return b'AWI1' + struct.pack('<HH', w, h) + bytes(pixel(x, y) for y in range(h) for x in range(w))
        bank = [i for i in range(225, 254) if i not in (236, 240, 253)]
        good = ''.join('%d %d %d %d\n' % ((i, 112, 126, 207) if i == 252 else (i, 240 - k, 220 - k, 180 - k))
                       for k, i in enumerate(bank))
        def bad(old, new):   # one line of the good bank changed (never one more: 26 is the most a bank holds)
            assert good.count(old) == 1
            return good.replace(old, new)
        texts = {'valid': good, 'picture-allocation': good, 'allocation': good, 'missing': None,
                 'bad-ink': bad('225 240 220 180\n', '240 240 220 180\n'),
                 'bad-range': bad('225 240 220 180\n', '224 240 220 180\n'),
                 'bad-value': bad('226 239 219 179\n', '226 256 219 179 \n'),
                 'bad-dup': bad('226 239 219 179\n', '225 239 219 179\n'),
                 'bad-junk': bad('227 238 218 178\n', '227 238 218\n'),
                 'bad-long': good + ' ' * 1024, 'bad-empty': ''}
        font = bytearray(2057)
        font[0:4] = b'AWF1'
        font[6] = 1
        font[8 + ord('A') * 8 + 2] = 3
        font[8 + ord('A') * 8 + 3] = 1
        font[8 + ord('A') * 8 + 6] = 3
        font[2056] = 0x6c
        skin = bytearray(b'AWU1' + struct.pack('<HH', 64, 64) + bytes(4096))
        for y in range(24):
            for x in range(24):
                skin[8 + y * 64 + x] = (243, 227, 233, 12, 25)[(x + y) % 5]
        cursor = b'AWC1' + bytes((16, 16, 0, 0)) + bytes(
            255 if y == 15 else (227, 233, 10, 20)[(x + y) % 4] for y in range(16) for x in range(16))
        with tempfile.TemporaryDirectory() as tmp:
            for mode, text in texts.items():
                gfx = Path(tmp)/mode/'gfx'
                gfx.mkdir(parents=True)
                font[4], font[5] = 14, 16
                (gfx/'magic14.awf').write_bytes(bytes(font))
                font[4], font[5] = 12, 14
                (gfx/'book12.awf').write_bytes(bytes(font))
                (gfx/'ui.awu').write_bytes(bytes(skin))
                (gfx/'cursor.awc').write_bytes(cursor)
                if text is None:
                    continue
                reading = Path(tmp)/mode/'reading'
                reading.mkdir()
                (reading/'paper-bank.txt').write_text(text, encoding='ascii', newline='')
                (reading/'spread.awi').write_bytes(awi(320, 200, lambda x, y: bank[(x + y) % len(bank)]))
                (reading/'btn_prev.awi').write_bytes(awi(10, 12, lambda x, y: 240 if not x else bank[y // 4 + (x - 1) % 3]))
                (reading/'btn_next.awi').write_bytes(awi(10, 10, lambda x, y: bank[0]))
            self.compile_run("aga_reading_paper_test.c", [Path(SOURCE)/'src/aw_layout.c'],
                cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all", "-Wl,--wrap=malloc"],
                argument_sets=[(str(Path(tmp)/mode), mode) for mode in texts])

    def test_inventory_dedicated_pose_equipment_cache_and_refusal(self):
        self.compile_run('aga_inventory_pose_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_anim.c','aw_view_rules.c')],
            cflags=['-fsanitize=undefined,float-cast-overflow','-fno-sanitize-recover=all'])

    def test_ui_bounds_and_corrupt_fonts(self):
        self.compile_run("aga_ui_test.c", [Path(SOURCE)/'src'/n for n in
            ('aw_ui.c','aw_intro.c','aw_inventory.c','aw_story.c','aw_state.c')],
            cflags=['-Wl,--wrap=malloc','-fsanitize=undefined','-fno-sanitize-recover=all'],
            # CURSOR-MW-58: Morrowind's pointer in the image, none, and a corrupt file (both: AmiWind's cursor)
            argument_sets=[(), ('nocursor',), ('badcursor',)])

    def test_noclip_has_no_bob_or_roll_and_walking_gets_them_back(self):
        # NOCLIP-BOB-DEFAULT-42
        self.compile_run('aga_noclip_bob_test.c', [ROOT/'engine/aga/src/view.c', Path(SOURCE)/'src/mathlib.c'])

    def test_underwater_palette_and_independent_damage(self):
        self.compile_run('aga_palette_test.c', [ROOT/'engine/aga/src/view.c', Path(SOURCE)/'src/mathlib.c'])

    def test_large_visibility_load_uses_one_allocation_and_preserves_bytes(self):
        self.compile_run("aga_bsp_byte_load_test.c", [],
                         cflags=["-O2", "-fwhole-program"])

    def test_scene_links_preserve_state_and_find_hatch_floor(self):
        self.compile_run("aga_scene_test.c", [ROOT/"engine/aga/src/aw_scene.c", ROOT/"engine/aga/src/aw_region.c", ROOT/"engine/aga/src/aw_story.c", ROOT/"engine/aga/src/aw_state.c", Path(SOURCE)/"src/mathlib.c", Path(SOURCE)/"src/cl_main.c", Path(SOURCE)/"src/view.c"])

    def test_first_person_sprite_span_bounds(self):
        self.compile_run("aga_hand_sprites_test.c", [ROOT/"engine/aga/src/aw_hand_sprites.c"], ["AMIWIND_SPRITE_HANDS=1"])

    def test_console_reflow_and_scrolled_log_anchor(self):
        self.compile_run("aga_console_buffer_test.c", [Path(SOURCE)/"src/console.c"])

    def test_console_stream_switch_and_the_lines_that_still_show(self):
        # DEBUG-TEXT-STREAM-SWITCH-73: dbg consolestream on/off/silent/status/bench, saved in config.cfg, on by default;
        # per level what reaches the scrollback, DEBUG.TXT, the remote log and the mailbox's result file. Off, a line
        # nobody asked for is not formatted, logged or drawn; silent, the replies reach only the asker's result file and
        # the remote log; a line to act on prints at every level. The start-up notice box is such a line (Con_NotifyBox).
        self.compile_run("aga_console_stream_test.c", [Path(SOURCE)/"src/console.c", Path(SOURCE)/"src/cvar.c"])
        console = (Path(SOURCE)/"src/console.c").read_text(encoding="latin-1")
        box = console[console.index("void Con_NotifyBox"):]
        box = box[:box.index("\n}\n")]
        self.assertLess(box.index("con_must_show++"), box.index("Con_Printf"))
        self.assertGreater(box.index("con_must_show--"), box.index('Con_Printf ("Press a key.\\n");'))
        # the game event lines are asked for (dbg events on): printed with the stream off, to the asker when silent
        events = (Path(SOURCE)/"src/aw_events.c").read_text(encoding="latin-1")
        self.assertIn('con_asked_reply++;\n    Con_Printf("Event: %s\\n",text);\n    con_asked_reply--;', events)
        # a remote command file's lines run between console.c's marks (aw_remote.c)
        remote = (Path(SOURCE)/"src/aw_remote.c").read_text(encoding="latin-1")
        self.assertIn('Cbuf_InsertText("aw_remote_asked 1\\n");Cbuf_AddText("aw_remote_asked 0\\n");', remote)
        self.assertIn('Cmd_AddCommand ("aw_remote_asked", Con_RemoteAsked_f);', console)

    def test_authored_door_audio_setting_and_catalogue_bounds(self):
        # AWSFX1 (earlier images), AWSFX2 (every load door, AW-20260928-10) and an AWSFX2 table with a bad pair row
        self.compile_run("aga_door_audio_test.c", [ROOT/"engine/aga/src/aw_door_audio.c"],
                         argument_sets=[("v1",), ("v2",), ("v2bad",)])

    def test_hinged_doors_turn_hold_lock_and_follow_chim_placements(self):
        # AW-20260928-12: ordinary hinged doors on the engine's own collision (world.c), 90 degrees in one second.
        # ENDGAME-CHAMBER-COLLAPSE-63: the frames' door hook and the tick ask the animated objects first (aw_trackplay.c,
        # its rules alone here: a room without a track file answers nothing, so the doors behave as before)
        self.compile_run("aga_hinged_door_test.c", [ROOT/"engine/aga/src/aw_hinged_door.c", Path(SOURCE)/"src/world.c",
                                                    Path(SOURCE)/"src/mathlib.c", ROOT/"engine/aga/src/aw_trackplay.c",
                                                    ROOT/"engine/aga/src/aw_track.c"],
                         defines=['AW_TRACKPLAY_HOST_TEST'],
                         argument_sets=[["table"], ["badtable"], ["door"], ["chim"], ["census"], ["locks"], ["kept"], ["movers"], ["turns"],
                                        ["way"], ["keyonly"], ["leafbox"],
                                        ["traps"], ["containerlocks"], ["owners"], ["ownerrules"], ["adopt"],
                                        ["touch"], ["telekinesis"]],
                         cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all"])

    def test_animated_objects_take_playgroup_before_the_pose_table(self):
        # ENDGAME-CHAMBER-COLLAPSE-63: on v0.0.72-dev5 a PlayGroup Death1 on Akulakhan or the rope bridge (CHIM placements
        # without an entity) went to the pose table, found no row and nothing moved. Now the animated objects of the
        # loaded room take it first (aw_trackplay.c; its rules: tests/test_track_native.py TrackPlayNative).
        host = (ROOT/"engine/aga/src/aw_mwhost.c").read_text(encoding="utf-8")
        case = host[host.index('    case AWF_PLAYGROUP:case AWF_LOOPGROUP:{'):]
        case = case[:case.index('    case AWF_GETRACE:')]
        self.assertLess(case.index('AW_TrackPlay(transform_reference(instance,target),group))track_plays++;'),
                        case.index('AW_ObjPosePlay(transform_reference(instance,target),group,group_loops,group_mode)'))
        self.assertIn('int AW_MwscriptSoundAt(const char *id,const float *at,int key){', host)
        self.assertIn('AW_TrackCounts(tc);', host)
        hinged = (ROOT/"engine/aga/src/aw_hinged_door.c").read_text(encoding="utf-8")
        self.assertIn('if(AW_TrackPlacement(pid,reference,origin))return 1;', hinged)
        self.assertIn('if(sv.active)AW_TrackTick();', hinged)
        self.assertIn('AW_TrackInit();', hinged)
        room = (ROOT/"engine/aga/src/chim/chim_room.c").read_text(encoding="utf-8")
        load = room[room.index('static int RoomLoad (const char *name)\n{'):]
        # the track file is read before the placements (the door hook needs its rows), into a block of its own
        self.assertLess(load.index('sprintf (path, "rooms/%s.awt", name);'), load.index('room.count = (int)h.count;'))
        self.assertIn('ChimZone_Alloc (&room.track, (int)tbytes, CHIM_KIND_CHUNK, 0x7f11)', load)
        end = room[room.index('void ChimRoom_End (void)'):]
        self.assertIn('chim_room_track (NULL, 0);', end[:end.index('\n}')])
        # the room's track file is never past what the builder may write (tools/object_movers.py TRACK_MAX)
        self.assertIn('tbytes > 262144', load)
        self.assertIn('aw_track.c aw_trackplay.c', (ROOT/"engine/aga/Makefile").read_text(encoding="utf-8"))
        # chim.h is the world's build key: the hook is declared in chim_room.c and aw_trackplay.c, not there
        self.assertNotIn('chim_room_track', (ROOT/"engine/aga/src/chim/chim.h").read_text(encoding="utf-8"))

    def test_object_poses_end_state_of_a_scripts_group_on_a_placed_object(self):
        # MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68: PlayGroup / LoopGroup on a placed object takes the group's end pose from the
        # store's pose table (aw_objpose.c): the fact at once, the swap when the group has played, mode 0 queued, a
        # base pose swaps back, a pose that draws nothing hides, a room load applies its facts.
        self.compile_run("aga_objpose_test.c", [ROOT/"engine/aga/src/aw_objpose.c"], defines=['AW_OBJPOSE_HOST_TEST'],
                         cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all"])
        host = (ROOT/"engine/aga/src/aw_mwhost.c").read_text(encoding="utf-8")
        # the script host hands a call on an object without an entity to it (before: counted as not carried out)
        self.assertIn('AW_ObjPosePlay(transform_reference(instance,target),group,group_loops,group_mode)', host)
        self.assertIn('AW_ObjPoseInit();', host)
        scene = (ROOT/"engine/aga/src/aw_scene.c").read_text(encoding="utf-8")
        self.assertIn('if(!pending && aw_objpose_tick)aw_objpose_tick();', scene)
        room = (ROOT/"engine/aga/src/chim/chim_room.c").read_text(encoding="utf-8")
        for name in ('int ChimRoom_PoseModel (unsigned reference, int model, const short *box)',
                     'int ChimRoom_Loaded (char *name, int size, unsigned long *serial)', 'room_loads++;'):
            self.assertIn(name, room)
        self.assertIn('aw_objpose.c', (ROOT/"engine/aga/Makefile").read_text(encoding="utf-8"))

    def test_talk_rule_combat_dead_knocked_calm_and_one_read_a_frame(self):
        # TALK-PROMPT-RULES: one predicate for the prompt and E, from flags only (aw_talk.c).
        self.compile_run("aga_talk_test.c", [ROOT/"engine/aga/src/aw_talk.c"],
                         cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all"])
        scene = (ROOT/"engine/aga/src/aw_scene.c").read_text(encoding="utf-8")
        self.assertIn('if(aw_can_talk?target && aw_can_talk(target):voice && voice->string && pr_strings[voice->string])',
                      scene)
        self.assertIn('if(target && aw_can_talk && !aw_can_talk(target))target=NULL;',
                      (ROOT/"engine/aga/src/pr_cmds.c").read_text(encoding="latin-1"))
        self.assertIn('AW_TalkInit();', (ROOT/"engine/aga/src/aw_debug.c").read_text(encoding="latin-1"))
        # NPC-WEREWOLF-TALK-OFFERED-68: the use key and the focus line do not offer Talk on a character in werewolf
        # form, and a werewolf player uses no actor (the fixture's last part); the host gives both answers, and a
        # script's greeting keeps its own rule (the talk rule without the werewolf part)
        host = (ROOT/"engine/aga/src/aw_mwhost.c").read_text(encoding="latin-1")
        self.assertIn('aw_talk_werewolf=AW_MwscriptWerewolfNpc;', host)
        self.assertIn('aw_talk_player_werewolf=player_is_werewolf;', host)
        greeting = host[host.index('static int talk_greeting(edict_t *e){'):]
        greeting = greeting[:greeting.index('\n}\n')]
        self.assertIn('facts.werewolf=facts.player_werewolf=0;', greeting)
        self.assertLess(greeting.index('facts.werewolf=facts.player_werewolf=0;'), greeting.index('AW_TalkAllowed(&facts)'))

    def test_mesh_depth_crossings_and_span_coverage(self):
        self.compile_run("aga_mesh_spans_test.c", [ROOT/"engine/aga/src/r_edge.c"])

    def test_console_dispatch_background_and_palette(self):
        # and the help window (DBG-HELP-WINDOW-73): its rows from the same walk as the console listing; its find and
        # topic index (HELPWIN-SEARCH-TOPICS-73) with the list box's rules
        self.compile_run("aga_console_test.c", [ROOT/"engine/aga/src/aw_console.c", ROOT/"engine/aga/src/aw_console_glyphs.c",
                                                ROOT/"engine/aga/src/aw_helpwin.c", ROOT/"engine/aga/src/aw_listbox_rules.c"],
            arguments=[str(ROOT/"config/debug-commands.txt")],
            cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all"])

    def test_noclip_pitch_vertical_stop_and_speed(self):
        self.compile_run("aga_noclip_test.c", [ROOT/"engine/aga/src/aw_walk.c", Path(SOURCE)/"src/mathlib.c"])

    def test_movement_rules_match_the_original_speed_load_jump_and_fatigue(self):
        self.compile_run("aga_move_rules_test.c", [ROOT/"engine/aga/src/aw_move_rules.c"],
                         cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all"])

    def test_movement_live_sheet_superspeed_old_numbers_fatigue_and_command(self):
        self.compile_run("aga_move_test.c", [ROOT/"engine/aga/src"/n for n in
                         ("aw_move.c", "aw_move_rules.c", "sv_user.c", "mathlib.c", "aw_state.c")],
                         cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all"])

    def test_jump_air_fall_and_levitate_follow_the_original(self):
        # JUMP-LEVITATE-ICARIAN-PHYSICS-72: the engine's own frame (sv_user.c SV_AirMove, aw_move.c, the game code's
        # pre-think, aw_walk.c and sv_phys.c's walk) on a synthetic floor: getJump from the live Acrobatics (307.6
        # original units/s at 35, landing after 0.98 s; 7753.7 under the Scroll of Icarian Flight, the fall held at
        # MaxFallSpeed -4005.5 and the landing's fall damage after the 7 s), the air move x 0.675 and x 1, the running
        # jump, Levitate along the view and DisableLevitation (OpenMW 0.53 character.cpp, movementsolver.cpp,
        # spelleffects.cpp). aw_jump_rules 0, the fixed 150 units/s jump, misses each number.
        self.compile_run("aga_jump_test.c", [ROOT/"engine/aga/src"/n for n in
                         ("aw_move.c", "aw_move_rules.c", "sv_user.c", "aw_walk.c", "sv_phys.c", "mathlib.c",
                          "aw_state.c", "aw_effects.c")],
                         cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all"])
        # the shipped default, the New Game reset of the air inertia, the game's line for a disabled levitation
        import build_aga
        self.assertIn(b"\naw_jump_rules 1\n", build_aga.ACTOR_LOGIC_LINES)
        self.assertIn('AW_ResetRegister("the player\'s air inertia",reset_air,digest_air);',
                      (ROOT/"engine/aga/src/aw_loadfail.c").read_text(encoding="utf-8"))
        self.assertIn("'sLevitateDisabled'", (ROOT/"tools/prepare_levelup.py").read_text(encoding="utf-8"))
        self.assertIn("aw_move_air=air;aw_walk_fall=walk_fall;aw_walk_levitating=walk_levitating;",
                      (ROOT/"engine/aga/src/aw_move.c").read_text(encoding="utf-8"))

    def test_menu_disabled_options_cancel_and_confirm(self):
        # AMIWIND-CREDITS-PAGE-77: the whole menu with config/amiwind-credits.txt, the credits choice without the
        # file, and the engine's reader on every case of tests/test_credits_text.py CASES (the verdicts
        # tools/credits_text.py gives them), each run its own session (the file is read once a session)
        import test_credits_text
        with tempfile.TemporaryDirectory() as cases:
            args = test_credits_text.native_argument_sets(cases)
            # MULTIPLAYER-ARENA-DUEL-76: the whole menu has the Duel page's picture too
            args[0] = [*args[0], str(ROOT/"config/arena-duel.awb")]
            menu = [ROOT/"engine/aga/src/aw_menu.c", ROOT/"engine/aga/src/aw_arena_page.c"]
            self.compile_run("aga_menu_test.c", menu, argument_sets=args)
            self.compile_run("aga_menu_test.c", menu, defines=["AW_PIT_LINK=1"], argument_sets=args[:1])

    def test_coordinate_toggle_and_reserved_strip(self):
        self.compile_run("aga_hud_test.c", [ROOT/"engine/aga/src/aw_hud.c"])

    def test_inspection_click_identity_occlusion_and_attack_restore(self):
        self.compile_run("aga_inspect_test.c", [ROOT/"engine/aga/src/aw_inspect.c", Path(SOURCE)/"src/mathlib.c"],
                         cflags=["-fsanitize=undefined", "-fno-sanitize-recover=all"])

    def test_photo_mode_hides_restores_and_returns_player(self):
        self.compile_run("aga_photo_test.c", [ROOT/"engine/aga/src/aw_photo.c"])

    def test_unsigned_face_plane_indices_and_bounds(self):
        self.compile_run("aga_face_index_test.c", [Path(SOURCE)/"src"/n for n in SKEL_MODEL])

    def test_unsigned_face_texinfo_indices_and_double_precision_extents(self):
        self.compile_run("aga_face_texinfo_test.c", [Path(SOURCE)/"src"/n for n in SKEL_MODEL])

    def test_unsigned_marksurface_and_leaf_mark_indices(self):
        self.compile_run("aga_marksurface_index_test.c", [Path(SOURCE)/"src"/n for n in SKEL_MODEL])

    def test_interaction_only_on_game_key_down(self):
        self.compile_run('aga_interact_test.c', [Path(SOURCE)/'src/cl_input.c'])

    def test_miniwind_notice_file_from_the_builder(self):
        # The file tools/miniwind.py writes for a MiniWind plan parses in the engine.
        sys.path.insert(0, str(ROOT/'tools'))
        import miniwind
        names = ['chim', 'balmora', 'balmora-interiors', 'harvest', 'music', 'media', 'image']
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'miniwind.txt'
            path.write_bytes(miniwind.data_file(miniwind.features_line(names)))
            self.compile_run('aga_miniwind_test.c', [Path(SOURCE)/'src/aw_miniwind.c'],
                             cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'],
                             arguments=[str(path)])

    def test_quick_character_screen_sequence_and_callers(self):
        # aw_quickchar.c: one entry point for New Game (--skip-census), dbg quickchar and test set-ups.
        self.compile_run('aga_quickchar_test.c', [Path(SOURCE)/'src/aw_quickchar.c'],
                         cflags=['-Wall', '-Wno-unused-function', '-Werror', '-fsanitize=undefined',
                                 '-fno-sanitize-recover=all'])

    def test_test_mailbox_drive_and_startup_options(self):
        # TEST-NATIVE-TMPDIR-32: compile_run executes in its private temp folder.
        # Keep the AWTEST drive relative, even when that host folder is very long.
        from unittest.mock import patch
        with tempfile.TemporaryDirectory(prefix='aw-testbox-' + 'x' * 64) as host:
            self.assertGreater(len(host), 64)
            with patch.object(tempfile, 'tempdir', host):
                self.compile_run('aga_testbox_test.c', [Path(SOURCE)/'src/aw_testbox.c'],
                                 cflags=['-Wall', '-Wno-unused-function', '-Werror', '-fsanitize=undefined',
                                         '-fno-sanitize-recover=all'], arguments=['.'])

    def test_balmora_region_round_trip(self):
        self.compile_run('aga_region_test.c', [Path(SOURCE)/'src/aw_region.c'])

    def test_chim_towns_without_the_legacy_town_regions(self):
        # BUILD-LEGACY-ENGINE-PATHS-48: the engine built without the retired legacy town region streaming
        self.compile_run('aga_region_chim_only_test.c', [Path(SOURCE)/'src/aw_region.c'],
                         ['AW_LEGACY_TOWN_REGIONS=0'])

    def test_data_driven_town_table_and_generic_town_directory(self):
        self.compile_run('aga_town_table_test.c', [Path(SOURCE)/'src/aw_region.c'],
            cflags=['-Wall', '-Wno-unused-function', '-Werror', '-fsanitize=undefined', '-fno-sanitize-recover=all'],
            argument_sets=[(), ('prefix',), ('distance',)])

    def test_expansion_room_ids_have_their_own_bases(self):
        # BUILD-EXPANSIONS-31: Tribunal and Bloodmoon rooms take save IDs from their own 4096-ID bases; the shipped
        # empty lists and a two-room list both resolve, and an unnamed ID in a layer's range says what it needs
        flags = ['-Wall', '-Wno-unused-function', '-Werror', '-fsanitize=undefined', '-fno-sanitize-recover=all']
        self.compile_run('aga_layer_rooms_test.c', [], cflags=flags)
        self.compile_run('aga_layer_rooms_test.c', [], ['AW_LAYER_TEST_TWO'], cflags=flags)

    def test_strider_available_destination_and_return(self):
        self.compile_run('aga_scene_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_scene.c', 'aw_region.c', 'aw_story.c', 'aw_state.c', 'mathlib.c', 'cl_main.c', 'view.c')], ['BALMORA_AVAILABLE'])

    def test_strider_offers_his_own_travel_rows(self):
        # BALMORA-STRIDER-TOWN-TABLE-ONLY-75: Seyda Neen's and Balmora's striders with rows of their own in the travel
        # services' table offer those through the travel window (prices, hours, the ride paid); the town table's ride
        # is only for a strider with none (the two builds above, whose image has no travel table)
        self.compile_run('aga_scene_test.c', [Path(SOURCE)/'src'/n for n in
            ('aw_scene.c', 'aw_region.c', 'aw_story.c', 'aw_state.c', 'mathlib.c', 'cl_main.c', 'view.c')],
            ['BALMORA_AVAILABLE', 'STRIDER_OWN_ROWS'])

    def test_scenery_above_edict_limit_and_rotated_collision(self):
        self.compile_run('aga_scenery_test.c', [Path(SOURCE)/'src/world.c', Path(SOURCE)/'src/mathlib.c'])

    def test_entity_exhaustion_recovers_or_fails_as_configured(self):
        self.compile_run('aga_entity_exhaustion_test.c', [Path(SOURCE)/'src/pr_edict.c'])

    def test_dense_flora_signon_round_trip_at_buffer_capacity(self):
        self.compile_run('aga_flora_signon_test.c', [Path(SOURCE)/'src'/n for n in ('net_loop.c','common.c')])

    def test_model_index_over_255_round_trips(self):
        # ENGINE-MODEL-TABLE-58: MAX_MODELS 512, the index a short on the wire, every model table sized by it
        self.compile_run('aga_model_index_test.c', [Path(SOURCE)/'src/common.c'])
        src = Path(SOURCE)/'src'
        for name in ('sv_main.c', 'pr_cmds.c', 'cl_parse.c'):
            text = (src/name).read_text(encoding='utf-8', errors='replace')
            self.assertNotRegex(text, r'MSG_WriteByte\s*\([^;]*(modelindex|SV_ModelIndex)', name)
            self.assertNotRegex(text, r'modelindex\s*=\s*MSG_ReadByte', name)
        self.assertIn('MSG_ReadModel ();\n\t\tif (modnum >= MAX_MODELS)', (src/'cl_parse.c').read_text())

    def compile_run(self, fixture, sources, defines=(), cflags=(), arguments=(),
                    standard='gnu89', argument_sets=None):
        tree = Path(SOURCE).resolve()
        if any(p.name in ("aw_region.c", "aw_scene.c") for p in sources) and not any(p.name=="aw_section.c" for p in sources):
            sources = [*sources, tree/"src/aw_section.c"]
        if any(p.name == "aw_scene.c" for p in sources):
            sources = [*sources, tree/"src/aw_world.c"]
            # the travel services' table rules (TRAVEL-SERVICES-CHIM-51)
            if not any(p.name == "aw_travel_rules.c" for p in sources):
                sources.append(tree/"src/aw_travel_rules.c")
            # the use key's ray and box rules (FOCUS-NPC-OVERRIDES-ITEM-62)
            if not any(p.name == "aw_activate_rules.c" for p in sources):
                sources.append(tree/"src/aw_activate_rules.c")
            # the load errors' kinds, box text and console block (SCENE-LOAD-FAIL-FALLBACK-67)
            if not any(p.name == "aw_loaderr.c" for p in sources):
                sources.append(tree/"src/aw_loaderr.c")
        # The one map path resolver (aw_mappath.c) every map-path builder asks.
        if any(p.name in MAP_PATH_USERS for p in sources) and not any(p.name == "aw_mappath.c" for p in sources):
            sources = [*sources, tree/"src/aw_mappath.c"]
        # The one aim point of the automated aims (aw_aimpoint_rules.c) the callers' box rules are.
        if any(p.name in AIM_POINT_USERS for p in sources) and not any(p.name == "aw_aimpoint_rules.c" for p in sources):
            sources = [*sources, tree/"src/aw_aimpoint_rules.c"]
        # Partial-area builds (aw_miniwind.c): the scene, logo and New Game paths ask it.
        if any(p.name in ("aw_scene.c", "aw_movie.c", "aw_intro.c") for p in sources) and \
                not any(p.name == "aw_miniwind.c" for p in sources):
            sources = [*sources, tree/"src/aw_miniwind.c"]
        if any(p.name == "world.c" for p in sources):
            sources = [*sources, tree/"src/aw_scenery.c"]
        # the file buffer setting common.c, aw_inventory.c and aw_skel_load.c share (TRADEHOUSE-LONG-FRAME-59,
        # FAST-RAM-FALLS-ON-REPEATED-VISITS-75)
        if any(p.name in ("common.c", "aw_inventory.c", "aw_skel_load.c") for p in sources) and \
                not any(p.name == "aw_fopenbuf.c" for p in sources):
            sources = [*sources, tree/"src/aw_fopenbuf.c"]
        # the check command's view of a container (aw_inventory.c aw_placed container aim: AW_AimEye,
        # DBG-CONTAINER-AIM-OUT-OF-REACH-67) is one of the use key's rules
        if any(p.name == "aw_inventory.c" for p in sources) and not any(p.name == "aw_activate_rules.c" for p in sources):
            sources = [*sources, tree/"src/aw_activate_rules.c"]
        if any(p.name in ("aw_scene.c", "aw_scenery.c") for p in sources):
            sources = [*sources, tree/"src/aw_harvest.c", tree/"src/aw_harvest_runtime.c"]
            if not any(p.name == "aw_state.c" for p in sources):
                sources.append(tree/"src/aw_state.c")
        hooked = ("aw_movie.c", "aw_scene.c", "aw_intro.c")
        fixture_text = (ROOT/'tests'/fixture).read_text(encoding='utf-8', errors='replace')
        if ((any(p.name in hooked for p in sources) or any('#include "%s"' % n in fixture_text for n in hooked))
                and not any(p.name == "aw_excluded.c" for p in sources)):
            # Quick-test-build marker (id1/excluded-content.txt) used by these files.
            sources = [*sources, tree/"src/aw_excluded.c"]
        if (any(p.name in LOG_USERS for p in sources) and not any(p.name == "aw_log.c" for p in sources)
                and not includes_aw_log(ROOT/"tests"/fixture)):
            # In-memory diagnostic logs (BOOT-VOLUME-NOT-VALIDATED-33); live when unbound.
            sources = [*sources, tree/"src/aw_log.c"]
        # The music stream reads through the asynchronous reader (HANG-IDLE-DUSK-35).
        if any(p.name == "aw_music.c" for p in sources) and not any(p.name == "aw_aread.c" for p in sources):
            sources = [*sources, tree/"src/aw_aread.c"]
        # UI-NO-SHARED-LAYOUT-67: the shared layout's table and check (aw_layout.c), for the box rules and the UI
        if any(p.name in ("aw_ui.c", "aw_msgbox_rules.c", "aw_character.c") for p in sources) and \
                not any(p.name == "aw_layout.c" for p in sources):
            sources = [*sources, tree/"src/aw_layout.c"]
        # Weak stand-ins for the quick character screen, the test channels and the notice
        # (tests/aga_hook_stubs.c): fixtures that link the real modules keep them.
        sources = [*sources, ROOT/"tests/aga_hook_stubs.c"]
        if not any(p.name == "aw_format.c" for p in sources):
            # Engine text/number conversion (Q_strtod, Q_sscanf, Q_fscanf).
            sources = [*sources, tree/"src/aw_format.c"]
        if not any(p.name == "aw_debuguse.c" for p in sources) and (tree/"src/aw_debuguse.c").exists():
            # The debug-use mark's word (SAVE-ANCESTRY-75): the save, the reset registry and every debug command that
            # stands in for play set or read it; no dependencies of its own.
            sources = [*sources, tree/"src/aw_debuguse.c"]
        if any(p.name == "aw_harvest_runtime.c" for p in sources):
            if not any(p.name == "aw_harvest_proxy.c" for p in sources):
                sources.append(tree/"src/aw_harvest_proxy.c")
        with tempfile.TemporaryDirectory() as tmp:
            tree_project_version().generate_native(ROOT/'VERSION', Path(tmp))
            exe = Path(tmp) / 'check'
            cmd = ['cc', *cflags, *['-D'+d for d in defines], '-std='+standard, '-ffunction-sections', '-fdata-sections',
                   '-include', str(ROOT/'tests/aga_test_files.h'),
                   '-Wl,--gc-sections', '-I'+tmp, '-I'+str(tree/'src'), str(ROOT/'tests'/fixture),
                   *[str(p) for p in sources], '-lm', '-o', str(exe)]
            if os.name == 'nt':
                target = subprocess.run(['cc', '-dumpmachine'], capture_output=True,
                                        text=True).stdout
                if 'cygwin' in target or 'msys' in target:
                    # GCC translates source paths, but cc1's -include/-I paths
                    # need MSYS mount syntax when invoked from native Python.
                    cmd = [re.sub(r'^(-I)?([A-Za-z]):/',
                                  lambda m: (m[1] or '') + '/' + m[2].lower() + '/',
                                  arg.replace('\\', '/')) for arg in cmd]
            result = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            for argv in argument_sets if argument_sets is not None else (arguments,):
                with self.subTest(arguments=argv):
                    result = subprocess.run([str(exe), *argv], cwd=tmp, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_rotated_platform_and_vacated_space(self):
        self.compile_run('aga_collision_test.c', [Path(SOURCE)/'src/world.c', Path(SOURCE)/'src/mathlib.c'])

    def test_far_plane_matches_fog_depth(self):
        self.compile_run('aga_culling_test.c', [ROOT/'engine/aga/src/aw_fog.c',ROOT/'engine/aga/src/aw_horizon.c'])

    def test_draw_distance_one_owner_on_events_only(self):
        # REGIONAL-DRAW-DISTANCE-68: one rule writes the draw distance; every order of the events ends at the rule's
        # value for the final state, quiet frames run the rule 0 times, the region's trial rows are off by default
        self.compile_run('aga_drawdist_test.c', [ROOT/'engine/aga/src/aw_fog.c', ROOT/'engine/aga/src/aw_fog_location.c',
                                                 ROOT/'engine/aga/src/aw_horizon.c'])

    def test_nearby_door_depth_order(self):
        self.compile_run('aga_depth_test.c', [Path(SOURCE)/'src/r_edge.c'])

    def test_standing_spawn_has_ground_and_exits(self):
        self.compile_run('aga_spawn_test.c', [ROOT/'engine/aga/src/aw_spawn.c', Path(SOURCE)/'src/mathlib.c'])

    def test_grounded_walk_drift_steps_and_jump(self):
        self.compile_run('aga_walk_test.c', [ROOT/'engine/aga/src/aw_walk.c', Path(SOURCE)/'src/mathlib.c'])

    def test_step_rules_match_openmw_over_synthetic_stairs_and_slopes(self):
        # STEP-MOVEMENT-OPENMW-RULES-48 (docs/STEP_MOVEMENT.md): the real walk (aw_walk.c, sv_phys.c) over risers,
        # ramps, lips and drops under aw_step_rules 0 (Quake, the default) and 1 (Morrowind's rules as OpenMW's).
        self.compile_run('aga_step_rules_test.c', [ROOT/'engine/aga/src/aw_walk.c', ROOT/'engine/aga/src/sv_phys.c',
                                                   Path(SOURCE)/'src/mathlib.c'])

    def test_actor_step_slides_where_the_player_walks_and_settles_back_on_held_ground(self):
        # CHIM-COLLISION-WALKS-67 / ACTOR-STEP-STEEP-CONTACT-REFUSED-69: the real walk (aw_walk.c, sv_phys.c) at the
        # foot of a too-steep face and off a crate's steep edge: the player slides on, the actor step under
        # aw_actor_steep 0 (the method before) is refused, under 1 (the default) it slides on, never up the face nor off
        # a ledge higher than OpenMW's 64-unit ground test; AW_ActorGroundSettle puts a walker back on held ground.
        self.compile_run('aga_actor_walk_test.c', [ROOT/'engine/aga/src/aw_walk.c', ROOT/'engine/aga/src/sv_phys.c',
                                                   Path(SOURCE)/'src/mathlib.c'],
                         cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])
        ambient = (ROOT/'engine/aga/src/aw_ambient.c').read_text(encoding='utf-8')
        self.assertIn('ground_back(s);', ambient)
        self.assertIn('AW_AmbientGroundMove(ground_at(s->e->v.origin),ground_at(there)', ambient)
        world = (ROOT/'engine/aga/src/chim/chim_world.c').read_text(encoding='utf-8')
        self.assertIn('aw_chim_ground = Ground;', world)

    def test_water_walking_holds_the_player_on_the_surface(self):
        # WATER-WALKING-NOT-ON-SURFACE-68: the real walk (aw_walk.c, sv_phys.c) over a synthetic sea. With a Water
        # Walking magnitude the surface holds the player as ground (OpenMW 0.51 physicssystem.cpp setCanWaterWalk,
        # mtphysics.cpp's lift onto the surface); without it he swims as before. aw_move.c gives the magnitude.
        # ACTOR-WATER-WALKING-NOT-APPLIED-75: every actor's step (AW_ActorStep) the same, with its own magnitude
        # (OpenMW 0.53 physicssystem.cpp 643-665 for every active mobile actor): off a shore onto the water, over the
        # open sea, back up onto the land, lifted from under it; without the effect it wades as before.
        self.compile_run('aga_waterwalk_test.c', [ROOT/'engine/aga/src/aw_walk.c', ROOT/'engine/aga/src/sv_phys.c',
                                                  Path(SOURCE)/'src/mathlib.c'],
                         cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])
        move = (ROOT/'engine/aga/src/aw_move.c').read_text(encoding='utf-8')
        self.assertIn('aw_walk_water_walking=water_walking;', move)
        self.assertIn('aw_combat_effect_magnitude(p,AW_EFFECT_WATER_WALKING)', move)
        # the hook answers per edict: an actor never reads the player's magnitude through the fallback
        self.assertIn('if(p && sv_player && p!=sv_player)return 0;', move)
        # the combat layer's hook (any edict: its effects and its always-active spells) is the one the game sets
        self.assertIn('#define AW_COMBAT_EFFECT_MAGNITUDE 1',
                      (ROOT/'engine/aga/src/aw_combat.h').read_text(encoding='utf-8'))

    def test_overlapping_bodies_walk_apart(self):
        # DOOR-ARRIVAL-INSIDE-ACTOR-66: the player arrived inside the Seyda Neen guard and could not move. world.c's
        # body rule (AW_BodyOverlap, aw_body_overlap 1; OpenMW 0.51 actorconvexcallback.cpp) lets two overlapping
        # bodies walk apart and stops a move toward the other's centre; the stuck search leaves them alone
        # (SV_TestWorldPosition). The arrival's step off an actor is tests/aga_scene_test.c's. Both defaults are
        # written into id1/default-game.cfg.
        self.compile_run('aga_body_overlap_test.c', [Path(SOURCE)/'src/world.c', ROOT/'engine/aga/src/sv_phys.c',
                                                     ROOT/'engine/aga/src/aw_walk.c', Path(SOURCE)/'src/mathlib.c'])
        import build_aga
        self.assertIn(b'\naw_body_overlap 1\naw_arrival_clear 1\n', build_aga.ACTOR_LOGIC_LINES)
        world = (ROOT/'engine/aga/src/world.c').read_text(encoding='utf-8')
        self.assertIn('switch (AW_BodyOverlap (clip->passedict, touch, clip->start, clip->mins, clip->maxs, '
                      'clip->end, &trace))', world)
        physics = (ROOT/'engine/aga/src/sv_phys.c').read_text(encoding='utf-8')
        start = physics.index('void SV_CheckStuck (edict_t *ent)')
        check = physics[start:physics.index('SV_CheckWater', start)]
        self.assertEqual(check.count('SV_TestWorldPosition(ent)'), 3)
        self.assertNotIn('SV_TestEntityPosition', check)
        scene = (ROOT/'engine/aga/src/aw_scene.c').read_text(encoding='utf-8')
        self.assertIn('arrival_clear_tick();', scene)
        self.assertIn('Cvar_RegisterVariable(&aw_arrival_clear);', scene)
        self.assertIn('Cvar_RegisterVariable (&aw_body_overlap);',
                      (ROOT/'engine/aga/src/sv_main.c').read_text(encoding='utf-8'))

    def test_a_special_maps_boundary_walls_hold_the_player_alone(self):
        # COURTYARD-ARRIVAL-STUCK-66: the census courtyard's and the intro docks' four boundary clip walls
        # (tools/chim/frame_map.py build_docks, "aw_clip" "<map> boundary") held every body; a resident inside one failed
        # the stuck search at every step ("player is stuck." twice a step). The real collision (world.c), stuck search
        # (sv_phys.c) and walk (aw_walk.c) over a synthetic courtyard wall: marked, it holds the player alone; the other
        # clip walls ("frame edge", "room edge", "lava bed") hold everybody as before; a body's failed search names itself.
        self.compile_run('aga_boundary_wall_test.c', [Path(SOURCE)/'src/world.c', ROOT/'engine/aga/src/sv_phys.c',
                                                      ROOT/'engine/aga/src/aw_walk.c', Path(SOURCE)/'src/mathlib.c'])
        edict = (ROOT/'engine/aga/src/pr_edict.c').read_text(encoding='utf-8')
        parse = edict[edict.index('char *ED_ParseEdict (char *data, edict_t *ent)'):]
        self.assertLess(parse.index('if (!strcmp (keyname, "aw_clip"))'), parse.index('key = ED_FindField (keyname);'))
        self.assertIn('AW_BoundaryKey (ent, com_token);', parse)
        world = (ROOT/'engine/aga/src/world.c').read_text(encoding='utf-8')
        links = world[world.index('void SV_ClipToLinks'):]
        self.assertLess(links.index('if (AW_BoundaryPasses (clip->passedict, touch))'), links.index('SV_ClipMoveToEntity'))
        clear = world[world.index('void SV_ClearWorld (void)'):]
        self.assertLess(clear.index('aw_boundaries = 0;'), clear.index('SV_CreateAreaNode'))
        # the map builder writes exactly that key on the four walls of both special maps
        frame = (ROOT/'tools/chim/frame_map.py').read_text(encoding='utf-8')
        self.assertIn("'aw_clip': name + ' boundary'", frame)

    def test_an_arrival_far_below_its_asked_height_is_held_until_the_floor_is_loaded(self):
        # MOURNHOLD-BAZAAR-UNDER-WATER-67: a teleport with a height into Mournhold's Great Bazaar set the player down
        # under the street from the first second on (eye at frame-local -53, the street at 74; the same 60 units into
        # the street): the street's collision was not in the ring yet when the first surface at or below the height
        # was searched. The asked height names the floor, so a landing more than 64 below it holds the player at the
        # asked point without gravity while the ring loads, the standing-spot rule is asked each frame, and after
        # 8 seconds without a floor the first landing is kept (a point over deep ground or open water).
        # Since the v0.0.67 release fix (the dev3 image: on the gate wall's top, GetPos 490): the landing first asks the
        # search at the asked point at once, both there and in the hold with the first pass that takes no spot beside
        # the point above the asked height (standing_search BELOW); the behaviour itself: tests/aga_scene_test.c.
        scene = (ROOT/'engine/aga/src/aw_scene.c').read_text(encoding='utf-8')
        begin = scene[scene.index('static void arrival_hold_begin('):scene.index('static void arrival_hold_tick(')]
        self.assertIn('p->v.origin[2]+p->v.mins[2]>=asked[2]-ARRIVAL_HOLD_DROP)return;', begin)
        self.assertIn('if(!aw_arrival_hold.value || p->v.movetype!=MOVETYPE_WALK)return;', begin)
        self.assertIn('p->v.movetype=MOVETYPE_NONE;', begin)
        self.assertLess(begin.index('if(standing_search(p,at,point,1)){'), begin.index('p->v.movetype=MOVETYPE_NONE;'))
        tick = scene[scene.index('static void arrival_hold_tick('):scene.index('int AW_InteriorPlace(')]
        self.assertIn('if(standing_search(p,p->v.origin,point,1)){', tick)
        # every other arrival keeps the search's one pass (standing_spot: BELOW off)
        self.assertIn('return standing_search(p,preferred,point,0);', scene)
        self.assertIn('install_spot(p,arrival_hold.first);p->v.movetype=MOVETYPE_WALK;', tick)
        self.assertIn('#define ARRIVAL_HOLD_DROP 64', scene)
        self.assertIn('#define ARRIVAL_HOLD_SECONDS 8', scene)
        self.assertIn('if(map_jump==2 && placed)arrival_hold_begin(p,next.arrival);', scene)
        self.assertLess(scene.index('arrival_hold_tick();    /*'), scene.index('arrival_clear_tick();   /*'))
        self.assertIn('Cvar_RegisterVariable(&aw_arrival_hold);', scene)
        # a new map, a cancelled transition: no hold is carried over
        self.assertIn('arrival_watch.on=0;arrival_hold.on=0;', scene)

    def test_failed_step_inside_solid_settles_once(self):
        # AMBIENT-UNSTUCK-FLOOD-61: a resident put back inside solid by a failed step searched for a clear spot at
        # every step (ten a walk); aw_walk.c AW_ActorSettle runs the search once and keeps the spot (aw_ambient.c,
        # "chim actors ambient settle on", the default written into id1/default-game.cfg).
        self.compile_run('aga_unstuck_test.c', [ROOT/'engine/aga/src/aw_walk.c', ROOT/'engine/aga/src/sv_phys.c',
                                                Path(SOURCE)/'src/mathlib.c'])
        ambient = (ROOT/'engine/aga/src/aw_ambient.c').read_text(encoding='utf-8')
        self.assertIn('static int settle_on=1;', ambient)
        self.assertIn('if(!stepped && settle_on){', ambient)
        self.assertIn('if(AW_ActorSettle(s->e))st.settled++;', ambient)
        import build_aga
        self.assertIn(b'chim actors ambient settle on\n', build_aga.ACTOR_LOGIC_LINES)
        # CREATURE-FLOATING-62: the walking creatures' placement drop is the shipped default
        self.assertIn(b'\nchim actors ambient drop on\n', build_aga.ACTOR_LOGIC_LINES)
        self.assertIn('static int drop_on=1;', ambient)
        self.assertIn('if(!drop_on || !e || !AW_ActorStateReady()', ambient)
