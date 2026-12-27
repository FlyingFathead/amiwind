# SPDX-License-Identifier: GPL-3.0-only
"""The debug-use mark (SAVE-ANCESTRY-75, the second witness; engine/aga/src/aw_debuguse.h, docs/SAVEGAME_PLAN.md
"The debug-use mark").

One bit per kind of debug command that stands in for play, set where such a command takes effect, carried by every
later save and never cleared by the game: New Game starts clean, a load takes the loaded save's mark, a save of a build
that keeps no mark reads as unknown, never as clean. In the save it is the label's two last bytes (no reader of any build
reads past the label's end), and a kind in it adds AWS4 feature bit 65536, which every older build refuses by name.

The native fixture (tests/aga_debuguse_test.c) runs the word and this tree's codec; the source tests hold the save, the
reset registry and the console's command families to it: every catalogue row whose shortcut kind stands in for play
(tests/test_macro_shortcut_catalogue.py ROWS, tools/macro_library.py BYPASSES) has a handler that sets its bit."""
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'src', ROOT / 'tools', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
SRC = ROOT / 'engine/aga/src'
SOURCES = ('aw_debuguse.c', 'aw_save_codec.c', 'aw_story.c', 'aw_state.c', 'aw_inventory.c', 'aw_ledger.c',
           'aw_ledger_drops.c', 'aw_jhist.c', 'aw_mapfog.c', 'aw_mwconsole.c')
# Where each debug command of the catalogue whose shortcut kind stands in for play (tests/test_macro_shortcut_catalogue.py
# ROWS, tools/macro_library.py BYPASSES) sets its bit: the handler -> (file, the definition of the function that sets
# it, the kind). A command reaches the site by its own handler or by the route it takes (dbg scene, dbg tp, dbg recall
# and the scene menu load through load_scene with the debug teleport's flag; the galleries, the arena, the light and
# torch tests through the gallery's reload; dbg god through the engine's god command)
LOAD = ('aw_scene.c', 'static void load_scene(aw_scene_link_t *link,int immediate)', 'TELEPORT')
RELOAD = ('aw_gallery.c', 'static void reload(void)', 'TELEPORT')
SITES = {
    'amiwind_debug_reset_location': [('aw_debug.c', 'static void recover(void)', 'TELEPORT'), LOAD],
    'aw_24hrcycle': [('aw_wait.c', 'static void cycle_command(void)', 'TIME')],
    'aw_arenapit': [RELOAD],
    'aw_cam': [('aw_cam.c', 'static int recall_command(const char *name)', 'TELEPORT')],
    'aw_charplane': [RELOAD],
    'aw_combat_cmd': [('aw_combat.c', 'static void command(void)', 'WORLD')],
    'aw_combattest': [RELOAD],
    'aw_companion': [('aw_companion.c', 'static void pick_npc(edict_t *e)', 'WORLD'),
                     ('aw_companion.c', 'static int start_test(void)', 'WORLD')],
    'aw_companiontest': [('aw_companion.c', 'static int start_test(void)', 'WORLD')],
    'aw_consume': [('aw_alchemy.c', 'static void consume_command(void)', 'ITEMS')],
    'aw_cycleitems': [RELOAD, ('aw_cycleitems.c', 'static void command(void)', 'ITEMS')],
    'aw_daynight_set': [('aw_wait.c', 'static void daynight_command(void)', 'TIME')],
    'aw_dbattack': [('aw_mwhost.c', 'static void dbattack_command(void)', 'WORLD')],
    'aw_dbgrecall': [LOAD],
    'aw_debug_hors': [('aw_scene.c', 'static void hors_census(int at_centre)', k) for k in ('STATS', 'QUEST', 'TELEPORT')],
    'aw_debug_nerevarine': [('aw_scene.c', 'static void nerevarine_start(aw_scene_link_t *door)', k)
                            for k in ('STATS', 'QUEST', 'ITEMS', 'TELEPORT')],
    'aw_facetrack': [('aw_facetrack.c', 'static void facetrack_command(void)', 'TELEPORT')],
    'aw_godmode': [('host_cmd.c', 'void Host_God_f (void)', 'GOD'), ('aw_vanish.c', 'static void enter(void)', 'VANISH')],
    'aw_gym': [('aw_gym.c', 'static void enter(void)', 'GYM')],
    'aw_hinged_door': [('aw_hinged_door.c', 'static void command(void)', 'WORLD'),
                       ('aw_hinged_door.c', 'static void command(void)', 'TELEPORT')],
    'aw_inventory': [('aw_inventory.c', 'int AW_InventoryGive(const char *id,long count)', 'ITEMS'),
                     ('aw_inventory.c', 'int AW_WeaponKitGrant(aw_state_t *s,const aw_kit_row_t *rows,int n)', 'ITEMS'),
                     ('aw_inventory.c', 'void AW_InventoryGrantCommand(void)', 'ITEMS'),
                     ('aw_inventory.c', 'static void noburden_command(void)', 'STATS'),
                     ('aw_security.c', 'static void condition_command(void)', 'ITEMS'),
                     ('aw_debug_torch.c', 'void AW_DebugTorchGive(void)', 'ITEMS'),
                     ('aw_gearbox.c', 'static void chosen(void *ctx,int row)', 'ITEMS')],
    'aw_levelup': [('aw_levelup.c', 'static void stats_before(void)', 'STATS'),
                   ('aw_levelup.c', 'static void levelup_command(void)', 'STATS')],
    'aw_levitate': [('aw_move.c', 'static void levitate_command(void)', 'WORLD')],
    'aw_lighttest': [RELOAD],
    'aw_magicfx': [('aw_cast.c', 'int AW_CastCommand(void)', 'WORLD'), ('aw_cast.c', 'static void spell_command(int A)', 'ITEMS')],
    'aw_mwscript_status': [('aw_mwhost.c', 'static void status(void)', 'QUEST'), ('aw_mwhost.c', 'static void status(void)', 'WORLD'),
                           ('aw_mwhost.c', 'static void werewolf_command(void)', 'STATS'),
                           ('aw_questdbg.c', 'int AW_QdSet(const aw_qd_host_t *h,const char *id,int32_t index,int quiet)',
                            'QUEST')],
    'aw_pickcompanion': [('aw_companion.c', 'static void pick_npc(edict_t *e)', 'WORLD')],
    'aw_quickchar': [('aw_quickchar.c', 'static void quickchar_command(void)', 'STATS')],
    'aw_quickchar_set': [('aw_quickchar.c', 'static void set_command(void)', 'STATS')],
    'aw_race': [('aw_quickchar.c', 'static void swap_command(void)', 'STATS')],
    'aw_recover': [('aw_debug.c', 'static void recover(void)', 'TELEPORT')],
    'aw_scene': [LOAD],
    'aw_scene_menu': [LOAD],
    'aw_set_time': [('aw_wait.c', 'static void set_time(void)', 'TIME')],
    'aw_setattr': [('aw_levelup.c', 'static void setattr_command(void)', 'STATS')],
    'aw_shroompicker': [('aw_scene.c', 'static void shroompicker_command(void)', 'TELEPORT')],
    'aw_smite': [('aw_smite.c', 'static void smite_command(void)', 'WORLD')],
    'aw_teleport': [LOAD],
    'aw_teleport_map': [('aw_worldui.c', 'static void confirm_teleport(void)', 'TELEPORT')],
    'aw_timeofday': [('aw_wait.c', 'static void timeofday(void)', 'TIME')],
    'aw_torchtest': [RELOAD],
    'aw_tp_id': [('aw_tpplaces.c', 'static void tp_id_command(void)', 'TELEPORT')],
    'aw_tpscene': [('aw_intro.c', 'static void debug_scene_command(void)', 'TELEPORT')],
    'aw_unstuck': [('aw_debug.c', 'static void unstuck(void)', 'TELEPORT')],
    'aw_view': [('aw_debug.c', 'static void view(void)', 'TELEPORT')],
    'aw_weather_set': [('aw_weather.c', 'static void weather_command(void)', 'WORLD')],
    'aw_worldbounds': [('aw_bounds.c', 'static void command(void)', 'WORLD')],
    'chim': [('aw_actors.c', 'static void Command (void)', 'WORLD')],
    'noclip': [('host_cmd.c', 'void Host_Noclip_f (void)', 'NOCLIP'), ('host_cmd.c', 'void Host_Fly_f (void)', 'NOCLIP')],
    'superspeed': [('aw_move.c', 'static void superspeed_command(void)', 'STATS')],
}
# the catalogue's stand-ins that set no bit, and why
NO_MARK = {
    'aw_dbgmark': 'dbg mark records a place and moves nothing; dbg recall, which moves, sets the teleport bit',
    'aw_daynightcycle': 'a setting (a variable): no command runs when it is set, and the clock\'s check of it runs '
                        'every frame',
    'aw_dbg_quickload': 'a load: the loaded save\'s mark comes with it',
    'aw_loadgame': 'a load: the loaded save\'s mark comes with it',
}
STRICT = ['-Wall', '-Wextra', '-Werror', '-Wno-unused-function', '-Wno-unused-parameter',
          '-fsanitize=undefined,address', '-fno-sanitize-recover=all']


def native(test, arguments=None, argument_sets=None):
    from test_aga_native_source import NativeSourceTests
    NativeSourceTests.compile_run(test, 'aga_debuguse_test.c', [SRC / n for n in SOURCES],
                                  defines=['AW_INVENTORY_RULES_ONLY'], cflags=STRICT, arguments=arguments or (),
                                  argument_sets=argument_sets)


def read(name):
    return (SRC / name).read_text(encoding='utf-8', errors='replace')


def body(text, head):
    """the braces of the function whose definition starts with HEAD in TEXT at a line's start (HEAD ending in "(": the
    rest of its parameters), its brace next: never a declaration"""
    m = re.search(r'(?m)^' + re.escape(head) + (r'[^;{]*?\)\s*\{' if head.endswith('(') else r'\s*\{'), text)
    if not m:
        raise AssertionError('no definition ' + head)
    at = text.index('{', m.start())
    depth = 0
    for i in range(at, len(text)):
        if text[i] == '{':
            depth += 1
        elif text[i] == '}':
            depth -= 1
            if not depth:
                return text[at:i + 1]
    raise AssertionError('no end of ' + head)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class DebugUseNativeTests(unittest.TestCase):
    def test_the_word_and_the_mark_in_the_save(self):
        native(self, ['rules'])

    def test_the_original_console_marks_what_ran_and_never_a_read(self):
        native(self, ['console'])


class DebugUseCommandSiteTests(unittest.TestCase):
    """every catalogue command that stands in for play sets its bit where it takes effect"""

    def test_every_stand_in_of_the_catalogue_has_its_site(self):
        import macro_library
        from test_macro_shortcut_catalogue import ROWS, catalogue
        handlers = {}
        for _, words, handler, _ in catalogue():
            cls = ROWS.get(words.lower())
            if cls in macro_library.BYPASSES:
                handlers.setdefault(handler, set()).add(cls)
        self.assertGreater(len(handlers), 40)
        missing = sorted(h for h in handlers if h not in SITES and h not in NO_MARK)
        self.assertEqual(missing, [], 'a debug command that stands in for play and sets no bit of the mark')
        stale = sorted(h for h in set(SITES) | set(NO_MARK) if h not in handlers)
        self.assertEqual(stale, [], 'a site for a command the catalogue no longer lists as a stand-in')
        # a load is the only stand-in without a bit (its mark is the loaded save's), besides the two named apart
        for h in NO_MARK:
            if h not in ('aw_dbgmark', 'aw_daynightcycle'):
                self.assertEqual(handlers[h], {'checkpoint'}, h)

    def test_each_site_sets_its_kind(self):
        kinds = re.findall(r'#define AW_DEBUG_USE_([A-Z]+) +(\d+)\b', read('aw_debuguse.h'))
        known = {k for k, v in kinds if int(v) < 10}
        texts = {}
        for handler, sites in sorted(SITES.items()):
            for name, head, kind in sites:
                self.assertIn(kind, known, (handler, kind))
                text = texts.setdefault(name, read(name))
                code = body(text, head)
                self.assertRegex(code, r'AW_DebugUse ?\(AW_DEBUG_USE_%s\)' % kind, (handler, name, head))

    def test_the_teleport_route_marks_only_the_debug_teleports_load(self):
        scene = read('aw_scene.c')
        load = body(scene, 'static void load_scene(aw_scene_link_t *link,int immediate)')
        self.assertIn('if(tp_cmd)AW_DebugUse(AW_DEBUG_USE_TELEPORT);', load)
        # dbg scene and dbg tp set the flag; dbg recall sets it, the game's Recall spell does not (typed 0)
        self.assertIn('tp_cmd=1;scene_command();tp_cmd=0;', scene)
        self.assertIn('tp_cmd=1;teleport_command();tp_cmd=0;', scene)
        self.assertIn('return recall_to(global,map,point,yaw,pitch,how,1);', body(scene, 'int AW_SceneDebugRecall('))

    def test_the_marks_are_bits_never_work_per_frame(self):
        # the word is set by a call that ORs one bit: no list, no allocation, no log line
        code = body(read('aw_debuguse.c'), 'void AW_DebugUse(int kind)')
        self.assertNotIn('printf', code)
        self.assertNotIn('alloc', code)
        self.assertEqual(code.count(';'), 1)
        # no function that runs every frame (its name says frame) sets a bit itself
        frames = 0
        for path in sorted(SRC.glob('*.c')):
            text = path.read_text(encoding='utf-8', errors='replace')
            if 'AW_DebugUse' not in text or path.name == 'aw_debuguse.c':
                continue
            for m in re.finditer(r'(?m)^((?:static )?(?:void|int) \w*[Ff]rame\w* ?\()', text):
                frames += 1
                self.assertNotIn('AW_DebugUse', body(text, m.group(1)), (path.name, m.group(1)))
        self.assertGreater(frames, 3)


class DebugUseSaveWiringTests(unittest.TestCase):
    def test_every_save_carries_the_sessions_word_kept(self):
        save = read('aw_save.c')
        encode = body(save, 'static byte *encode_world(')
        label = encode.index('strcpy(world.label,label);')
        mark = encode.index('AW_SaveSetDebugMarks(&world,AW_DebugUseWord()|AW_DEBUG_USE_KEPT);')
        self.assertLess(label, mark, 'the mark goes in after the label is written')
        self.assertLess(mark, encode.index('AW_SaveEncodeChanges('))

    def test_a_load_takes_the_saves_mark_and_new_game_empties_it(self):
        save = read('aw_save.c')
        spawn = body(save, 'void AW_SaveSpawn(void)')
        self.assertLess(spawn.index('world=pending;'), spawn.index('AW_DebugUseLoaded(AW_SaveDebugMarks(&world));'))
        self.assertIn('AW_DebugUseReset();', body(save, 'void AW_SaveReset(void)'))
        # the gym's snapshot and its restore never touch the word (it is not in the save record)
        self.assertNotIn('AW_DebugUse', body(save, 'void AW_SaveSnapshotRestore('))
        self.assertNotIn('AW_DebugUse', body(save, 'int AW_SaveSnapshot('))
        loadfail = read('aw_loadfail.c')
        self.assertIn('AW_ResetRegister("the debug-use mark",reset_debug_use,digest_debug_use);',
                      body(loadfail, 'static void register_resets(void)'))

    def test_dbg_save_status_names_the_mark(self):
        status = body(read('aw_save.c'), 'static void save_status(void)')
        self.assertIn('Debug-use mark: 0x%04x %s (the next save carries it)', status)

    def test_the_codec_keeps_the_mark_in_the_labels_last_two_bytes(self):
        codec = read('aw_save_codec.c')
        self.assertIn('return (unsigned)(unsigned char)s->label[30]|((unsigned)(unsigned char)s->label[31]<<8);', codec)
        self.assertIn('(debugged?AW_SAVE_FEATURE_DEBUG_USE:0U)', body(codec, 'int AW_SaveEncodeChanges('))
        self.assertIn('features>0x1ffff', codec)
        self.assertIn('#define AW_SAVE_FEATURE_DEBUG_USE 65536U', read('aw_save.h'))

    def test_the_unit_is_built_and_shipped(self):
        make = (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8')
        self.assertIn(' aw_save_codec.c aw_debuguse.c aw_save.c ', make)
        files = (ROOT / 'tools/release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_debuguse.c', 'engine/aga/src/aw_debuguse.h', 'tests/aga_debuguse_test.c',
                     'tests/test_debug_use_mark.py'):
            self.assertIn('"%s"' % name, files)


if __name__ == '__main__':
    unittest.main()
