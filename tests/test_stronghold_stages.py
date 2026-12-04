# SPDX-License-Identifier: GPL-3.0-only
"""UVIRITH-STRONGHOLD-PARTS-NOT-CARRIED-72: every stage part of the stronghold the player raises at Uvirith's Grave
(cell 10,1) is carried, and the part's own script shows the stage it belongs to.

In the original the stronghold grows in stages: the masters place every part of every stage in the cell, and each
part's local script compares the Stronghold global with its own stage and enables or disables the part (rule from
OpenMW apps/openmw/mwworld/localscripts.cpp, LocalScripts::addCell: the scripts of an active cell's references run;
apps/openmw/mwworld/worldimp.cpp, World::enable / World::disable). The game's dialogue scripts move the global from 0
to 1, 2, 4 and 6 while the player builds.

Until v0.0.72 the cell's row in config/visual-recipes.json fixed the global at 6 for the conversion
("fixed_visibility_state", tools/import_town.py fixed_state_references, src/mwad/script_visibility.py): the source
selection dropped every part whose script hides it at stage 6, 33 parts of the earlier stages, so no stage but the
last could ever show. The whole-world census (tools/world_parity.py) found them in no table of the v0.0.72-dev1 build.

These tests hold the rule: no shipped cell fixes a script state; the source selection of the areas around Uvirith's
Grave keeps every stage part of a master written in the stronghold's own script form; every such part has the hide
rows the engine shows and hides it by (tools/effect_links.py scripted_placements, OUTDOOR-DISABLE-NOT-HIDDEN-68);
and the fixed state stays a selectable method for an explicit comparison."""
import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

UVIRITH = (10, 1)
# the parts of the synthetic cell: a stage-1 part, a stage-2 part, a part of the finished stronghold, a plain static
STAGE_1, STAGE_2, COMPLETE, PLAIN = 1, 2, 3, 4


def sub(tag, data):
    data = data.encode('cp1252') + b'\0' if isinstance(data, str) else data
    return tag.encode('ascii') + struct.pack('<I', len(data)) + data


def record(tag, *subs, flags=0):
    payload = b''.join(subs)
    return tag.encode('ascii') + struct.pack('<III', len(payload), 0, flags) + payload


def stage_script(name, op, value, shown_when_true=True):
    """A script in the stronghold parts' own form: the part shows while the condition on the global holds (or,
    SHOWN_WHEN_TRUE false, while it does not)."""
    first, second = (('1', 'enable'), ('0', 'disable')) if shown_when_true else (('0', 'disable'), ('1', 'enable'))
    text = ('begin %s\nif ( stronghold %s %s )\n\tif ( getdisabled == %s )\n\t\t%s\n\tendif\nelse\n'
            '\tif ( getdisabled == %s )\n\t\t%s\n\tendif\nendif\nend %s\n'
            % (name, op, value, first[0], first[1], second[0], second[1], name))
    return record('SCPT', sub('SCHD', name.encode('ascii').ljust(32, b'\0') + bytes(20)),
                  sub('SCTX', text.encode('cp1252')))


def master():
    refs = []
    for number, ident in ((STAGE_1, 'hold_part_stage1'), (STAGE_2, 'hold_part_stage2'),
                          (COMPLETE, 'hold_part_done'), (PLAIN, 'plain_rock')):
        refs += [sub('FRMR', struct.pack('<I', number)), sub('NAME', ident),
                 sub('DATA', struct.pack('<6f', UVIRITH[0] * 8192.0 + 100 * number, UVIRITH[1] * 8192.0 + 200,
                                         50.0, 0, 0, 0))]
    return b''.join([
        record('TES3', sub('HEDR', bytes(300))),
        record('GLOB', sub('NAME', 'Stronghold'), sub('FNAM', b's'), sub('FLTV', struct.pack('<f', 0.0))),
        record('ACTI', sub('NAME', 'hold_part_stage1'), sub('MODL', 'x\\part_a.nif'), sub('SCRI', 'strong_stage1')),
        record('ACTI', sub('NAME', 'hold_part_stage2'), sub('MODL', 'x\\part_b.nif'), sub('SCRI', 'strong_stage2')),
        record('ACTI', sub('NAME', 'hold_part_done'), sub('MODL', 'x\\part_c.nif'), sub('SCRI', 'strong_done')),
        record('STAT', sub('NAME', 'plain_rock'), sub('MODL', 'x\\rock.nif')),
        stage_script('strong_stage1', '==', 1),
        stage_script('strong_stage2', '==', 2),
        stage_script('strong_done', '<', 6, shown_when_true=False),
        record('CELL', sub('NAME', ''), sub('DATA', struct.pack('<Iii', 0, *UVIRITH)), *refs)])


class StrongholdStages(unittest.TestCase):
    def setUp(self):
        env = mock.patch.dict(os.environ)          # the base master alone (mwad.masters: AMIWIND_MASTERS unset)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop('AMIWIND_MASTERS', None)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name) / 'data'
        self.data.mkdir()
        (self.data / 'Morrowind.esm').write_bytes(master())
        self.work = Path(self.tmp.name) / 'work'
        self.work.mkdir()
        self.refs = [{'number': n} for n in (STAGE_1, STAGE_2, COMPLETE, PLAIN)]

    def area(self, centre):
        return dict(source_cell=list(centre), source_radius=1, centre=[0, 0], scale=0.25)

    def test_no_shipped_cell_fixes_a_script_state(self):
        doc = json.loads((ROOT / 'config/visual-recipes.json').read_text(encoding='utf-8'))
        fixed = {cell: row['fixed_visibility_state'] for cell, row in doc['cell_settings'].items()
                 if 'fixed_visibility_state' in row}
        self.assertEqual(fixed, {}, 'a fixed script state leaves out the parts its scripts hide at that state')

    def test_the_source_selection_keeps_every_stage_part(self):
        import import_town
        # every area whose source cells take in Uvirith's Grave (its own and the eight around it), as shipped
        for centre in ((9, 0), (10, 1), (11, 2)):
            with self.subTest(area=centre):
                settings = self.area(centre)
                self.assertEqual(import_town.fixed_visibility_cells(settings), [])
                import_town.write_fixed_visibility(self.data, self.work, settings)
                self.assertEqual(import_town.fixed_state_references(self.work, settings, list(self.refs)), self.refs)

    def test_every_stage_part_has_the_rows_that_show_and_hide_it(self):
        import effect_links as L
        from ref_identity import stable_ref
        got = L.scripted_placements(self.data)
        self.assertEqual(sorted(got), sorted(stable_ref('Morrowind.esm', n) for n in (STAGE_1, STAGE_2, COMPLETE)))
        self.assertEqual({v['cell'] for v in got.values()}, {UVIRITH})

    def test_the_scripts_decide_the_stage_as_the_original_does(self):
        from mwad.script_visibility import audit_cell
        raw = master()
        shown = {}
        for value in (0, 1, 2, 4, 6):
            report = audit_cell(raw, UVIRITH, {'stronghold': value})
            shown[value] = sorted(r['reference'] for r in report['references'] if r['enabled_at_requested_state'])
        self.assertEqual(shown, {0: [], 1: [STAGE_1], 2: [STAGE_2], 4: [], 6: [COMPLETE]})

    def test_the_fixed_state_stays_a_method(self):
        # an explicit comparison may still ask for one stage: then the parts of the other stages are left out
        import import_town
        recipe = {'fixed_visibility_state': {'stronghold': 6}}
        with mock.patch('visual_recipes.cell_settings', side_effect=lambda c: recipe if tuple(c) == UVIRITH else {}):
            settings = self.area(UVIRITH)
            import_town.write_fixed_visibility(self.data, self.work, settings)
            kept = import_town.fixed_state_references(self.work, settings, list(self.refs))
        self.assertEqual([r['number'] for r in kept], [COMPLETE, PLAIN])


if __name__ == '__main__':
    unittest.main()
