# SPDX-License-Identifier: GPL-3.0-only
"""After a played game and a New Game the census office draws its own hearth fire and candles again
(NEWGAME-STATE-RESET-62, v0.0.72).

The placed flames (aw_guard_torch.c: the aw_flame rows of the loaded map's entity text, its fires and candles) were read
once per world model pointer, and the ordinal links of the map's effect records and the CHIM window's copy were kept
the same way. Once the session has loaded as many models as the model table's static base (model.c Mod_FindName,
ENGINE-MODEL-TABLE-58: 256), a world of another name takes an unreferenced slot, often the last world's own
(ROOM-AIM-ROWS-OUTDOORS-AFTER-COURTYARD-68). A played game and then the opening (the prison ship alone holds 248 models)
take the session past it: on the way through the opening the census office got the docks' slot, its flames were never
read, and it drew the docks' outdoor flames (none in reach): no hearth fire, no candle flame. A fresh game stays within
the base and drew the office's own 51. Now every server spawn forgets the list, its links and the window's copy
(sv_main.c SV_SpawnServer: AW_StaticFlamesClear), and the game-state reset registry has them as a module of their own
(aw_loadfail.c, "placed flames read from the map"), so New Game leaves them as at boot and its check names them when it
does not.

Natively (tests/aga_flame_spawn_test.c) on the real model table cut out of model.c, the real aw_guard_torch.c and the
real registry (aw_reset.c): a fresh game's opening, a played game that takes the table to its base, New Game, and the
opening again, where the docks take the played map's slot and the office the docks'. AMIWIND_RUNTIME_SOURCE selects
another engine tree: on the source before the change (7d81d92e6, the reset and the digest given as empty stand-ins) the
office draws the docks' 4 flames instead of its own 51, and the wiring checks fail."""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))
sys.path.insert(2, str(Path(__file__).resolve().parent))

import test_aga_native_source as native  # noqa: E402
from test_fp_arms_map_change import between, body  # noqa: E402

SRC = Path(native.SOURCE) / 'src'
SANITIZE = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']
MODULE = 'placed flames read from the map'


def code(name):
    return (SRC / name).read_text(encoding='utf-8', errors='replace')


def plain(name):
    return re.sub(r'/\*.*?\*/', '', code(name), flags=re.S)


def write_model_slice(folder):
    """model.c's loaded-model table, cut as tests/test_fp_arms_map_change.py cuts it."""
    model = code('model.c')
    table = (between(model, '#define\tMAX_MOD_KNOWN', '/*\n===============\nMod_Init') +
             body(model, 'void *Mod_Extradata (model_t *mod)\n{') +
             between(model, '/*\n===================\nMod_ClearAll', '/*\n==================\nMod_TouchModel') +
             body(model, 'model_t *Mod_ForName (char *name, qboolean crash)\n{'))
    (folder / 'model_table_slice.c').write_text('/* cut from model.c by tests/test_flame_spawn_reset.py */\n' + table,
                                                encoding='utf-8')


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class FlamesThroughSpawnsAndNewGame(unittest.TestCase):
    def test_every_map_draws_its_own_flames_after_a_played_game_and_new_game(self):
        with tempfile.TemporaryDirectory(prefix='aw-flame-spawn-') as tmp:
            write_model_slice(Path(tmp))
            old = 'void AW_StaticFlamesClear(void)' not in code('aw_guard_torch.c')
            native.NativeSourceTests.compile_run(
                self, 'aga_flame_spawn_test.c', [SRC / 'aw_guard_torch.c', SRC / 'aw_reset.c', SRC / 'mathlib.c'],
                defines=['FLAMES_OLD_SOURCE'] if old else [], cflags=SANITIZE + ['-I' + tmp])


class FlameResetWiring(unittest.TestCase):
    """What the fixture takes as given: where the reset is called and registered, and what it forgets."""

    def test_every_server_spawn_forgets_the_flames_before_the_new_map(self):
        server = plain('sv_main.c')
        spawn = server[server.index('void SV_SpawnServer (char *server)\n#endif\n{'):]
        spawn = spawn[:spawn.index('\n}\n')]
        clear = spawn.index('AW_StaticFlamesClear();')
        # after the flush and the server's clear, before the new map's entities (and so before its first frame links a
        # flame of its effect records)
        self.assertLess(spawn.index('Host_ClearMemory ();'), clear)
        self.assertLess(spawn.index('memset (&sv, 0, sizeof(sv));'), clear)
        self.assertLess(clear, spawn.index('ED_LoadFromFile (sv.worldmodel->entities);'))
        # declared by its caller, not in a header a world or actor stage keys
        self.assertIn('void AW_StaticFlamesClear(void);', spawn)
        for header in SRC.glob('*.h'):
            text = header.read_text(encoding='utf-8', errors='replace')
            for name in ('AW_StaticFlamesClear', 'AW_StaticFlamesDigest'):
                self.assertNotIn(name, text, header.name)

    def test_new_game_resets_them_through_the_registry(self):
        loadfail = plain('aw_loadfail.c')
        self.assertIn('static void reset_flames(int new_game){(void)new_game;AW_StaticFlamesClear();}', loadfail)
        self.assertIn('static unsigned long digest_flames(void){return AW_StaticFlamesDigest();}', loadfail)
        registry = body(loadfail, 'static void register_resets(void){')
        self.assertIn('AW_ResetRegister("%s",reset_flames,digest_flames);' % MODULE, registry)
        # the fixture registers the same module the same way
        fixture = (ROOT / 'tests' / 'aga_flame_spawn_test.c').read_text(encoding='utf-8')
        self.assertIn('AW_ResetRegister("%s",reset_flames,digest_flames)' % MODULE, fixture)
        self.assertIn('static void reset_flames(int new_game){(void)new_game;AW_StaticFlamesClear();}', fixture)

    def test_the_reset_forgets_the_list_its_links_and_the_window_copy(self):
        torch = plain('aw_guard_torch.c')
        clear = body(torch, 'void AW_StaticFlamesClear(void)\n{')
        for state in ('static_flame_world=NULL;', 'static_flame_count=0;', 'flame_link_world=NULL;',
                      'memset(flame_link,0,sizeof(flame_link));', 'own_world=NULL;',
                      'memset(flame_slot,0,sizeof(flame_slot));', 'window_count=0;', 'window_on=0;'):
            self.assertIn(state, clear)
        digest = body(torch, 'unsigned long AW_StaticFlamesDigest(void)\n{')
        for state in ('static_flame_world', 'flame_link_world', 'own_world', 'window_on', 'static_flame_count',
                      'window_count'):
            self.assertIn(state, digest)
        # the list is read again whenever it names no map or another world than the one loaded
        self.assertIn('if(cl.worldmodel!=static_flame_world)static_flames_load(cl.worldmodel);',
                      body(torch, 'const aw_static_flame_t *AW_StaticFlamesList(int *count)\n{'))

    def test_the_page_names_the_module(self):
        self.assertIn(MODULE, (ROOT / 'docs' / 'GAME_STATE_RESET.md').read_text(encoding='utf-8'))

    def test_the_files_ship(self):
        files = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        for name in ('tests/aga_flame_spawn_test.c', 'tests/test_flame_spawn_reset.py'):
            self.assertIn(name, files)


if __name__ == '__main__':
    unittest.main()
