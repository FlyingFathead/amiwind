# SPDX-License-Identifier: GPL-3.0-only
"""What the hands show in first person stays the same through every map change (VIEW-FIRST-PERSON-OWN-BODY-SHOWN-72,
v0.0.72): the race's own arms, every worn piece shown on them (a robe's or a shirt's sleeves, gloves, gauntlets, bracers)
and the readied weapon on them.

Since the arms came from parts (v0.0.59-dev5) they kept their model slot pointers through a new map's flush (model.c
Mod_ClearAll hands every slot back, its name kept, its data then too; since AREA-CHANGE-MEMORY-64 only a pinned block's,
as the arms' parts are) without claiming them again; once the session had loaded as
many models as the table's static base (256), model.c Mod_FindName gave each new name the first handed-back slot and
freed its data, so a later model took an arm slot and first person drew that model at the arms' place (pieces of a body
fixed on the screen) with the weapon on it, until a race change assembled the arms again. Now the arms are remembered:
SV_SpawnServer claims their slots again right after the flush (aw_view.c AW_ViewPartsKeep), every frame that draws them
asks each held slot by name first (a part gone from its slot is assembled again by name), and they are assembled anew
only when the race, the form or what is worn changes, never by a map change or a view switch.

Natively (tests/aga_fp_arms_map_test.c) on the real code cut out of model.c, aw_view.c, host.c and sv_main.c, with the
real aw_hand_models.c and r_main.c R_DrawViewModel: 12 map changes with the table past its static base, a robe, a
gauntlet and a bracer worn and the dagger readied; every frame draws exactly the arms' parts and the dagger. The readied
state through doors is the server's (HANDS-STATE-LOST-THROUGH-DOORS-67, tests/test_hands_through_doors.py).
AMIWIND_RUNTIME_SOURCE selects another engine tree: against the engine before the change (15f8132db) the fixture fails
at its drawing checks (the map's own models drawn as the arms), and the wiring checks fail."""
import json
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
from test_werewolf_change import view_slice  # noqa: E402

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


def spawn_server(server):
    return server[server.index('void SV_SpawnServer'):]


def write_slices(folder):
    """The real pieces the fixture includes: the model table, the first-person arms, the flush and the spawn's clear."""
    model = code('model.c')
    table = (between(model, '#define\tMAX_MOD_KNOWN', '/*\n===============\nMod_Init') +
             body(model, 'void *Mod_Extradata (model_t *mod)\n{') +
             between(model, '/*\n===================\nMod_ClearAll', '/*\n==================\nMod_TouchModel') +
             body(model, 'model_t *Mod_ForName (char *name, qboolean crash)\n{'))
    (folder / 'model_table_slice.c').write_text('/* cut from model.c by tests/test_fp_arms_map_change.py */\n' + table,
                                                encoding='utf-8')
    view = code('aw_view.c')
    hands = between(view, '/* aw_hand_models.c (aw_hand_parts_apply): the view model becomes the first part',
                    '/* aw_hand_models.c (aw_hand_parts_bone_tag;')
    (folder / 'view_parts_slice.c').write_text(view_slice(view) + hands, encoding='utf-8')
    (folder / 'host_clear_slice.c').write_text(
        '/* cut from host.c */\n' + body(code('host.c'), 'void Host_ClearMemory (void)\n{'), encoding='utf-8')
    spawn = spawn_server(code('sv_main.c'))
    start = spawn.index('    Host_ClearMemory ();\n')
    clear = spawn[start:spawn.index('    AW_HeapAuditBegin();', start)]
    (folder / 'spawn_clear_slice.c').write_text(
        '/* cut from sv_main.c SV_SpawnServer: from the flush to the heap audit */\nstatic void spawn_clear(void) {\n' +
        clear + '}\n', encoding='utf-8')


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class ArmsThroughMapChanges(unittest.TestCase):
    def test_arms_worn_pieces_and_weapon_drawn_after_every_map_change(self):
        with tempfile.TemporaryDirectory(prefix='aw-fp-arms-map-') as tmp:
            write_slices(Path(tmp))
            native.NativeSourceTests.compile_run(
                self, 'aga_fp_arms_map_test.c',
                [SRC / 'aw_hand_models.c', SRC / 'r_main.c', SRC / 'mathlib.c', SRC / 'aw_player_parts.c',
                 SRC / 'aw_state.c'],
                cflags=SANITIZE + ['-I' + tmp])


class ArmsKeptWiring(unittest.TestCase):
    """What the fixture takes as given: where the keep is called, and that nothing else forgets the arms."""

    def test_the_spawn_claims_the_arms_right_after_the_flush(self):
        spawn = spawn_server(code('sv_main.c'))
        flush = spawn.index('    Host_ClearMemory ();\n')
        keep = spawn.index('AW_ViewPartsKeep();')
        # right after the flush, before the new map's first model (the heap audit, the world's load)
        self.assertLess(flush, keep)
        self.assertLess(keep, spawn.index('AW_HeapAuditBegin();'))
        self.assertLess(keep, spawn.index('Mod_ForName'))
        self.assertIn('void AW_ViewPartsKeep(void);', spawn[flush:keep])
        # declared beside its caller only: the headers are read by the world stages' keys
        for header in SRC.glob('*.h'):
            self.assertNotIn('AW_ViewPartsKeep', header.read_text(encoding='utf-8', errors='replace'), header.name)

    def test_the_arms_are_remembered_not_forgotten(self):
        view = code('aw_view.c')
        keep = body(view, 'void AW_ViewPartsKeep(void) {')
        self.assertIn('again=Mod_ForName(hparts.model[i],false);', keep)   # its own slot by its own name
        self.assertIn('part_pin(again,1);', keep)
        # a map change forgets the body's parts (looked up again by name), never the arms
        spawn = body(view, 'void AW_ViewSceneSpawn(void) {')
        self.assertIn('memset(part_models,0,sizeof(part_models));', spawn)
        self.assertNotIn('hpart_models', spawn)
        self.assertNotIn('hparts.count', spawn)
        self.assertNotIn('hparts_sig', spawn)
        # the held set is drawn only while each part is still in its own slot, by name
        ready = view[view.index('static int hand_parts_ready('):view.index('static int hand_parts_apply(')]
        self.assertIn('if(hparts_current(sig))return 1;', ready)
        self.assertIn('!strcmp(sig,hparts_sig) && hparts_hold();', body(view, 'static int hparts_current(const char *sig) {'))
        holds = body(view, 'static int hpart_holds(int i) {')
        self.assertIn('m->needload!=VIEW_NL_UNREFERENCED && !strcmp(m->name,hparts.model[i]);', holds)
        # what the set is assembled for: the race, the sex and what is worn (the form through the race), nothing of the
        # map or the view
        self.assertIn('snprintf(sig,sizeof(sig),"%s|%d",race,female);', ready)
        self.assertIn('for(s=AW_SLOT_HELMET;s<=AW_SLOT_ROBE && n<AW_PARTS_ITEMS && !were;s++)', ready)
        # a slot another model has taken is let go of untouched: never unpinned or released as the arms'
        unload = body(view, 'void AW_ViewPartsUnload(void) {')
        self.assertIn('if(hpart_models[i] && i<hparts.count && !strcmp(hpart_models[i]->name,hparts.model[i]))'
                      'gone[g++]=hpart_models[i];', unload)

    def test_dbg_camera_says_the_arms_slots(self):
        view = code('aw_view.c')
        self.assertIn("First-person arms' model slots: %d of %d held by name; kept through %lu map changes", view)

    def test_the_files_ship(self):
        files = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        for name in ('tests/aga_fp_arms_map_test.c', 'tests/test_fp_arms_map_change.py'):
            self.assertTrue(name in files, name + ' is not in tools/release-files.json')


if __name__ == '__main__':
    unittest.main()
