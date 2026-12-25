# SPDX-License-Identifier: GPL-3.0-only
"""The census office loaded a second time, back in from its courtyard, draws the first person's arms and goes on
(CENSUS-COURTYARD-REENTRY-CRASH-68, filed in v0.0.68-dev1): that run ended the game with "Mod_Extradata: caching
failed" on the office's second load, after the street door, the captain's room door to the courtyard and the courtyard
door back in.

The cause read on the engine of that run: since the arms came from parts (v0.0.59-dev5) they kept their model slot
pointers through a new map's flush without claiming the slots again (model.c Mod_ClearAll hands every slot back), and
nothing asked whether a slot still held its part. Once the session had loaded as many models as the table's static base
(256; the office's first load was the run's first time past it), model.c Mod_FindName gave a new name a handed-back
slot and freed its data. When that new name is a submodel of the map being loaded (model.c AW_BrushFinish: "*N" becomes
a copy of the map's brush, present, with no data in the cache) and the slot was an arm part's, the next first-person
frame asks Mod_Extradata for that part (r_alias.c R_AliasDrawModel), finds a present brush without data and ends the
game with exactly that message. Since v0.0.72-dev3 (14b14a57, VIEW-FIRST-PERSON-OWN-BODY-SHOWN-72) SV_SpawnServer claims
the arms' slots again right after the flush (aw_view.c AW_ViewPartsKeep) and every frame asks each held slot by name
(hparts_hold), so no new name is given an arm slot and a part gone from its slot is assembled again by name.

Natively (tests/aga_census_reentry_test.c) on the real code: the model table, Mod_LoadModel's rule for a model present
or in memory, the submodel loop of a map's load, the first-person arms of aw_view.c, host.c Host_ClearMemory and the
clear of sv_main.c SV_SpawnServer, with the real aw_hand_models.c and r_main.c R_DrawViewModel; every alias drawn goes
through Mod_Extradata. The route has the run's table numbers; the slot order is constructed (the run's log prints no
slot numbers): see the fixture's header. AMIWIND_RUNTIME_SOURCE selects another engine tree: against the engine before
14b14a57 (15f8132db) the fixture ends with "Mod_Extradata: caching failed" on the office's second load."""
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
from test_fp_arms_map_change import write_slices  # noqa: E402

ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
SANITIZE = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='utf-8', errors='replace')


def body(text, head):
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def load_rule(model):
    """Mod_LoadModel to the read of a file: a model in memory (an alias in the cache) or present (any other) is not
    read again; the fixture's own reader takes over where model.c opens the file."""
    start = model.index('model_t *Mod_LoadModel (model_t *mod, qboolean crash)\n{')
    rule = model[start:model.index('//\n// because the world is so huge', start)]
    head = ''
    if 'static model_t *Mod_ReadModel (model_t *mod, qboolean crash)\n{' in rule:
        head = 'static model_t *Mod_ReadModel (model_t *mod, qboolean crash);\n'
    return ('/* cut from model.c by tests/test_census_reentry_crash.py */\n' + head + rule +
            '    return test_read (mod, crash);\n}\n')


def submodels(model):
    """AW_BrushFinish's submodel loop: each "*N" of the map takes its slot by Mod_FindName and becomes a copy of the
    map's brush."""
    finish = body(model, 'static void AW_BrushFinish (model_t *mod)\n{')
    loop = body(finish, '//\n// set up the submodels')
    return ('/* cut from model.c AW_BrushFinish by tests/test_census_reentry_crash.py */\n'
            'static void brush_submodels (model_t *mod)\n{\n    int i, j;\n    dmodel_t *bm;\n\n' + loop)


def write_all(folder):
    write_slices(folder)
    model = code('model.c')
    (folder / 'load_rule_slice.c').write_text(load_rule(model), encoding='utf-8')
    (folder / 'submodel_slice.c').write_text(submodels(model), encoding='utf-8')


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class CensusReentry(unittest.TestCase):
    def test_census_office_again_from_the_courtyard_draws_the_arms(self):
        with tempfile.TemporaryDirectory(prefix='aw-census-reentry-') as tmp:
            write_all(Path(tmp))
            native.NativeSourceTests.compile_run(
                self, 'aga_census_reentry_test.c',
                [SRC / 'aw_hand_models.c', SRC / 'r_main.c', SRC / 'mathlib.c', SRC / 'aw_player_parts.c',
                 SRC / 'aw_state.c'],
                cflags=SANITIZE + ['-I' + tmp])


class CensusReentryWiring(unittest.TestCase):
    """What the fixture takes as given about the real load."""

    def test_a_submodel_takes_its_slot_by_name_as_a_copy_of_the_brush(self):
        loop = submodels(code('model.c'))
        self.assertIn('loadmodel = Mod_FindName (name);', loop)
        self.assertIn('*loadmodel = *mod;', loop)

    def test_a_present_brush_is_never_read_again(self):
        rule = load_rule(code('model.c'))
        self.assertIn('if (mod->needload == NL_PRESENT)\n            return mod;', rule)

    def test_the_files_ship(self):
        files = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        for name in ('tests/aga_census_reentry_test.c', 'tests/test_census_reentry_crash.py',
                     'tests/macros/mechanics/doors-travel/census_reentry_courtyard.awdbg'):
            self.assertTrue(name in files, name + ' is not in tools/release-files.json')


if __name__ == '__main__':
    unittest.main()
