# SPDX-License-Identifier: GPL-3.0-only
"""Every area change frees the previous area (AREA-CHANGE-MEMORY-64, the area change rule): a room's loaded data is
freed in full on leaving it, the exterior stays only as a purgeable cache, and nothing else is kept across an area change
but the player's kept parts.

Before, model.c Mod_ClearAll (host.c Host_ClearMemory, at every door, teleport, ride, load and new game) handed every
model slot back with its alias data kept in the cache (only the gallery's inspection models were freed), so a room
entered from a town met a cache still holding the town's models, and its people were placed into what the LRU gave back
one block at a time during its first frames. Now Mod_ClearAll frees every alias model whose block is not pinned
(zone.c Cache_Pinned); the pinned ones are the player's kept parts (aw_view.c part_pin). And a room map's CHIM models and
textures are evicted in full at its end (chim/chim_world.c MapEnd), where before those in the persistent banks stayed
(a door into another room of the same store kept them).

Natively (tests/aga_area_change_cache_test.c) on the real zone.c, the model table cut out of model.c and host.c
Host_ClearMemory: a town, then a door into a room: no block of the town's models remains after the area change, the
room's people are read once each, and the kept parts are untouched; then 12 door cycles, where every visit has the
cache's bytes, blocks, largest free piece and the hunk's marks of the first visit to its area and reads each of its
models once. The CHIM side is tests/test_chim_engine_native.py (roomfree). AMIWIND_RUNTIME_SOURCE selects another
engine tree for the cut pieces."""
import os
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

ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
SANITIZE = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='utf-8', errors='replace')


def body(text, head):
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def between(text, start, end):
    at = text.index(start)
    return text[at:text.index(end, at)]


def write_slices(folder):
    """The real pieces the fixture includes: the model table of model.c and host.c Host_ClearMemory."""
    model = code('model.c')
    table = (between(model, '#define\tMAX_MOD_KNOWN', '/*\n===============\nMod_Init') +
             body(model, 'void *Mod_Extradata (model_t *mod)\n{') +
             between(model, '/*\n===================\nMod_ClearAll', '/*\n==================\nMod_TouchModel') +
             body(model, 'model_t *Mod_ForName (char *name, qboolean crash)\n{'))
    (folder / 'model_table_slice.c').write_text('/* cut from model.c by tests/test_area_change_cache.py */\n' + table,
                                                encoding='utf-8')
    (folder / 'host_clear_slice.c').write_text(
        '/* cut from host.c */\n' + body(code('host.c'), 'void Host_ClearMemory (void)\n{'), encoding='utf-8')


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class AreaChangeFreesThePreviousArea(unittest.TestCase):
    def test_town_models_gone_after_the_door_and_counts_back_at_every_visit(self):
        with tempfile.TemporaryDirectory(prefix='aw-area-change-') as tmp:
            write_slices(Path(tmp))
            native.NativeSourceTests.compile_run(self, 'aga_area_change_cache_test.c', [], cflags=SANITIZE + ['-I' + tmp])


class AreaChangeWiring(unittest.TestCase):
    """What the fixture takes as given: where the flush runs, what it keeps, and the CHIM room's end."""

    def test_the_flush_frees_every_unpinned_alias_model(self):
        clear = between(code('model.c'), 'void Mod_ClearAll (void)\n{', '/*\n==================\nMod_FindName')
        self.assertIn('if (mod->type == mod_alias && mod->cache.data && !Cache_Pinned (&mod->cache))\n'
                      '            Cache_Free (&mod->cache);', clear)
        self.assertNotIn('gallery/', clear)   # the gallery's rule is the general one now

    def test_every_area_change_runs_the_flush_before_the_hunk_goes_back(self):
        host = body(code('host.c'), 'void Host_ClearMemory (void)\n{')
        self.assertLess(host.index('Mod_ClearAll ();'), host.index('Hunk_FreeToLowMark (host_hunklevel);'))
        spawn = code('sv_main.c')
        spawn = spawn[spawn.index('void SV_SpawnServer'):]
        self.assertLess(spawn.index('    Host_ClearMemory ();\n'), spawn.index('AW_ViewPartsKeep();'))

    def test_the_pinned_test_lives_beside_its_caller_only(self):
        zone = code('zone.c')
        self.assertIn('int Cache_Pinned (cache_user_t *c)\n{', zone)
        self.assertIn('int Cache_Pinned (cache_user_t *c);', code('model.c'))
        # declared beside its caller only: the headers are read by the world stages' keys
        for header in list(SRC.glob('*.h')) + list((SRC / 'chim').glob('*.h')):
            self.assertNotIn('Cache_Pinned', header.read_text(encoding='utf-8', errors='replace'), header.name)

    def test_a_room_map_is_freed_in_full_at_its_end(self):
        world = code('chim/chim_world.c')
        end = body(world, 'static void MapEnd (void)\n{')
        self.assertIn('int room_ended = map_room;\n\tmap_room = 0;', end)
        self.assertIn('ChimZone_EvictKind (CHIM_KIND_MODEL, room_ended ? KeepNothing : KeepModel);', end)
        self.assertIn('ChimZone_EvictKind (CHIM_KIND_TEXTURE, room_ended ? KeepNothing : KeepPersistent);', end)
        # set from the map's own key before anything of it loads, so a failed room load is freed in full too
        begin = body(world, 'static void MapBeginWork (const char *entities, double spike_t0)\n{')
        flag = begin.index('map_room = is_room;')
        self.assertLess(begin.index('is_room = WorldspawnKey (entities, "_chim_room", room_name, sizeof(room_name));'),
                        flag)
        self.assertLess(flag, begin.index('Chim_StoreSelect (store)'))
        self.assertLess(flag, begin.index('ChimRoom_Begin (room_name)'))


if __name__ == '__main__':
    unittest.main()
