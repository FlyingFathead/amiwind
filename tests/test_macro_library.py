# SPDX-License-Identifier: GPL-3.0-only
"""The macro library (tests/macros/README.md, tools/macro_library.py; MACRO-LIBRARY-73).

The real library passes its check and its index is current; the checker refuses, on libraries made here, a file
without a valid header, a duplicate name or test, a broken reference (a call, a stack's run, a save, a file, a page),
an undeclared shortcut or a declared one no step runs, a level the shortcuts rule out, and a step the game's executor refuses (its Python rules are
held against the C rules, engine/aga/src/aw_exec_rules.c, compiled here when a C compiler is at hand). The harness's
run path (tools/engine_smoke.py: the awdbg and script words, --macro) is checked with its shell block run on stubs.
"""
import base64
import contextlib
import io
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
sys.path.insert(0, str(ROOT / 'tools'))
import macro_library as ml   # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
# the library's recorded macro, written by the recorder's own code (tests/test_game_recorder.py --write-sample)
SAMPLE = ROOT / 'tests/macros/mechanics/tooling/recorded_sample.awdbg'
SAMPLE_AWR = SAMPLE.with_suffix('.awr')
SAMPLE_NAME = 'mechanics/tooling/recorded_sample'


def head(**rows):
    """A header for a test entry: the fields below unless ROWS change them (None leaves one out)."""
    base = {'what': 'A test entry of the checker, nothing more', 'feature': 'tooling', 'register': 'none',
            'kind': 'full-gameplay', 'level': 'A', 'shortcuts': 'none', 'start': 'in-play', 'place': 'anywhere',
            'expect': 'in-play', 'budget': '60', 'last_pass': 'unrecorded'}
    base.update(rows)
    lines = ['#% macro 1']
    for key, value in base.items():
        if value is not None:
            lines.append('#% ' + key.replace('_', '-') + ': ' + value)
    return lines + ['#% end']


class Fixture:
    """A library folder of its own, checked against the tree's tables."""

    def __init__(self, case):
        self.dir = Path(tempfile.mkdtemp(prefix='macros-'))
        case.addCleanup(shutil.rmtree, self.dir, True)

    def add(self, name, lines):
        p = self.dir / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
        return self

    def check(self, partial=False):
        return ml.Library(ROOT, library=self.dir, partial=partial).check()


GOOD = head() + ['waitfor loaded timeout 10', 'echo macro test']


class RealLibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = ml.Library(ROOT)

    def test_the_library_passes(self):
        self.assertEqual(self.lib.check(), [])

    def test_the_old_over_declared_rows_of_the_main_quest_are_refused(self):
        """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: up to v0.0.74 rungs 31 and 34 were teleport-assisted with no teleport step,
        and 22 parts of rungs 10 and 28 to 36 declared force-target with no step that forces a target (since interact
        presses the use key only on the game's own focus). Each such row put back is refused; as they are, they pass."""
        lib = ml.Library(ROOT)
        old = {'quests/main/from_holamayan_to_prophecies': ('teleport-assisted', 'force-target, teleport'),
               'quests/main/from_prophecies_told_to_kogoruhn_orders': ('teleport-assisted', 'force-target, teleport')}
        for seg in ('seg_huleeya_jobasha', 'seg_huleeya_escort', 'seg_alvela_key', 'seg_wisdom_out_south',
                    'seg_amaya_note', 'seg_wisdom_milo_door', 'seg_mehra_scroll', 'seg_unseen_door_leg',
                    'from_milo_freed_to_holamayan', 'seg_vevrana_dock', 'seg_gilvas_prophecies',
                    'from_prophecies_to_ebonheart_back', 'seg_vevrana_return', 'seg_nibani_prophecies_told',
                    'seg_navam_strider', 'seg_flacassia_guide', 'seg_sul_matuul_trial', 'seg_nibani_judgement',
                    'seg_kogoruhn_tokens', 'seg_fought_door_leg'):
            old['quests/main/' + seg] = ('waypoint-assisted', 'force-target')
        self.assertEqual(len(old), 22)
        for name, (kind, extra) in old.items():
            h = lib.get(name)['header']
            self.assertEqual((h['kind'], h['shortcuts']), ('waypoint-assisted', ['waypoint']), name)
            h['kind'] = kind
            h['shortcuts'] = h['shortcuts'] + extra.split(', ')
        errors = '\n'.join(lib.check())
        for name, (kind, extra) in old.items():
            self.assertIn('tests/macros/%s.awdbg: its shortcuts row declares %s, which no step of its runs'
                          % (name, extra), errors)

    def test_a_quoted_console_target_is_read_as_the_console_reads_it(self):
        """NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: an id with a space is quoted before the arrow, as the engine's
        console parses it (aw_mwconsole.c token); the function after the arrow is what is checked."""
        known = self.lib.command_known
        for line in ('"mehra milo"->getpos y', '"mehra milo" -> showvars', '"mehra milo"->GetAIPackageDone',
                     'player->additem "iron battle axe" 1', 'player -> equip "iron battle axe"', 'menumode',
                     'getjournalindex A1_10_MehraMilo', 'developer 1'):
            self.assertTrue(known(line), line)
        for line in ('"mehra milo"->nosuchfunction', '"mehra milo"', '"mehra milo" getpos y',
                     'nosuchcommand 1'):
            self.assertFalse(known(line), line)

    def test_every_type_folder_has_an_entry_or_is_listed_empty(self):
        self.assertTrue(self.lib.entries)
        for e in self.lib.entries.values():
            self.assertIn(e['type'], ml.TYPES, e['path'])

    def test_the_index_is_current(self):
        page = (ROOT / ml.INDEX).read_text(encoding='utf-8')
        self.assertEqual(ml.index_body(page), ml.index_body(ml.render_index(self.lib)),
                         'run tools/macro_library.py index write')

    def test_every_library_file_ships(self):
        listed = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        for p in (ROOT / ml.LIBRARY).rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts:
                self.assertIn(p.relative_to(ROOT).as_posix(), listed)
        for name in ('tools/macro_library.py', 'tests/test_macro_library.py', ml.INDEX):
            self.assertIn(name, listed)

    def test_every_regression_entry_is_a_fixed_regression_of_the_register(self):
        reg = self.lib.register()
        for e in self.lib.entries.values():
            if e['type'] == 'regression':
                rid = e['name'].split('/')[-1]
                self.assertEqual(reg[rid].get('state'), 'fixed', rid)

    def test_the_schema_is_json_schema(self):
        schema = json.loads((ROOT / ml.SCHEMA).read_text(encoding='utf-8'))
        self.assertEqual(schema['$schema'], 'https://json-schema.org/draft/2020-12/schema')
        self.assertEqual(set(schema['$defs']['header']['properties']['shortcuts']['items']['enum']), set(ml.SHORTCUTS))


class InteriorPlaceRuleTests(unittest.TestCase):
    """An interior place row's local is in the game's own units: its reference's position in the master, less its
    room's recentre, divided by 4 (tools/place_refs.py; tests/macros/place-refs.json holds the masters' positions)."""

    @classmethod
    def setUpClass(cls):
        import place_refs
        import town_interiors
        cls.pr, cls.offsets = place_refs, town_interiors.room_offsets()
        doc = json.loads(place_refs.OUT.read_text(encoding='utf-8'))
        cls.doc = doc
        cls.entries = {'%d %s' % (e['ref'], e['cell']): e for e in doc['refs']}

    def test_arrilles_row_is_the_place_the_game_printed(self):
        # Morrowind.esm places Arrille (331473) at -257.1 -261.0 135.1 in his tradehouse; the v0.0.75-dev4 image printed
        # "interact: start: person arrille, reference 331473, base game, map tradehouse (Interior) at -64 -65 34"
        e = self.entries["331473 Seyda Neen, Arrille's Tradehouse"]
        self.assertEqual(e['position'], [-257.1, -261.0, 135.1])
        self.assertEqual(self.pr.expected(e, self.offsets), [-64.275, -65.25, 33.775])
        row = [pl for f, _, pl in self.pr.interior_rows() if pl['ref'] == 331473
               and f.endswith('barter/barter_arrille_offered.awdbg')]
        self.assertEqual(len(row), 1)
        for got, printed in zip(row[0]['local'], (-64, -65, 34)):
            self.assertLessEqual(abs(got - printed), 0.5)
        # the master's position unscaled is no interior local
        self.assertNotEqual([round(v) for v in row[0]['local']], [-257, -261, 135])

    def test_every_interior_row_is_its_reference_at_a_quarter(self):
        rows = self.pr.interior_rows()
        self.assertGreater(len(rows), 300)
        self.assertEqual(self.pr.off_rule(rows, self.entries, self.offsets), [])

    def test_a_row_moved_by_a_script_takes_the_scripts_place(self):
        # Mehra Milo (294923) stands in the Library of Vivec; her dialogue result moves her with PositionCell -680 -363
        # 88 into the Ministry of Truth's Holding Cells, where rung 25's row names her
        e = self.entries['294923 Ministry of Truth, Holding Cells']
        self.assertEqual((e['from'], e['position']), ('PositionCell', [-680.0, -363.0, 88.0]))
        self.assertEqual(self.pr.expected(e, self.offsets), [-170.0, -90.75, 22.0])

    def test_a_recentred_room_takes_its_recentre_off_first(self):
        e = {'cell': 'Vivec, Arena Waistworks', 'position': [400.0, -800.0, 18432.0 + 128.0]}
        self.assertEqual(self.pr.expected(e, self.offsets), [100.0, -200.0, 32.0])

    def test_the_check_refuses_the_masters_position_unscaled_and_a_row_it_does_not_hold(self):
        cell = "Seyda Neen, Arrille's Tradehouse"
        rows = [('a.awdbg', 1, {'ref': 331473, 'cell': cell, 'local': [-257.1, -261.0, 135.1]}),
                ('b.awdbg', 1, {'ref': 331473, 'cell': cell, 'local': [-64.3, -65.3, 33.8]}),
                ('c.awdbg', 1, {'ref': 99999999, 'cell': 'Nowhere', 'local': [0, 0, 0]})]
        bad = self.pr.off_rule(rows, self.entries, self.offsets)
        self.assertEqual(len(bad), 2)
        self.assertIn('a.awdbg:1 ref 331473', bad[0])
        self.assertIn('the rule -64.3 -65.2 33.8', bad[0])
        self.assertIn('c.awdbg:1 ref 99999999: not in place-refs.json', bad[1])

    def test_the_fixture_names_its_masters_and_holds_only_rows_of_the_library(self):
        self.assertEqual(self.doc['format'], 'AmiWind place refs 2')
        # the masters its interior rows' references come from (Tribunal.esm too since the Tribunal ladder's rooms),
        # and all three for the exterior rows' references, read from the merged masters
        self.assertLessEqual({self.pr.MASTERS[pl.get('game', 'base')] for _, _, pl in self.pr.interior_rows()},
                             set(self.doc['game_data']))
        self.assertEqual(set(self.doc['game_data']), {'Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm'})
        used = {'%d %s' % (pl['ref'], pl['cell']) for _, _, pl in self.pr.interior_rows()}
        self.assertEqual(set(self.entries), used)


class ExteriorPlaceRuleTests(unittest.TestCase):
    """An exterior place row's local is in the game's own units too, by the engine's one rule for every outdoor map
    (engine/aga/src/aw_world.c AW_RegionSourceToWorld): its point at a quarter, less its map's origin, z included. Its
    point is its reference's position when it names one (where the masters place it; a door placed in a room: its
    destination outside), else its global. tools/place_refs.py; tests/macros/place-refs.json holds the masters'
    positions and the maps' origins: a town's centre at a quarter, an open-world frame's row of the image's world
    directory (MACRO-PLACE-EXTERIOR-LOCAL-Z-75: rows written in the cell's own frame or with the global's z)."""

    @classmethod
    def setUpClass(cls):
        import place_refs
        cls.pr = place_refs
        cls.doc = json.loads(place_refs.OUT.read_text(encoding='utf-8'))
        cls.rows = place_refs.exterior_rows()
        cls.refs = {e['ref']: e for e in cls.doc.get('exterior', [])}
        cls.origins = {m['map']: m['origin'] for m in cls.doc.get('maps', {}).get('origins', [])}

    def test_every_exterior_row_keeps_its_maps_rule(self):
        self.assertGreater(len(self.rows), 1500)
        # every entry of the library: a macro, a session file, a stack
        self.assertEqual({Path(f).suffix for f, _, _ in self.rows}, {'.awdbg', '.session', '.stack'})
        self.assertEqual(self.pr.outdoor_off(self.rows, self.doc), [])

    def test_selvils_row_is_in_balmoras_frame_not_the_cells(self):
        # Morrowind.esm places Selvil Sareloth (270749) at -21226.6 -18292.2 1097.3 in Balmora (cell -3,-3). Balmora's
        # origin is its centre -20480 -12288 at a quarter, so his local is -186.6 -1501.1 274.3; his rows had
        # 3349.4 6283.8 1097.3, the cell's own frame and the global's z
        e = self.refs[270749]
        self.assertEqual((e['position'], e['from'], e['cell']), ([-21226.6, -18292.2, 1097.3], 'placed', '-3,-3'))
        self.assertEqual(self.origins['balmora'], [-5120.0, -3072.0, 0.0])
        want = self.pr.outdoor_local(e['position'], self.origins['balmora'])
        for got, value in zip(want, (-186.65, -1501.05, 274.325)):
            self.assertAlmostEqual(got, value, places=6)
        rows = {f: pl for f, _, pl in self.rows if pl.get('ref') == 270749 and pl.get('local') is not None}
        self.assertIn('tests/macros/mechanics/travel/striders_own_rows.awdbg', rows)
        self.assertIn('tests/macros/mechanics/spell-effects/mark_recall_outside.awdbg', rows)
        for pl in rows.values():
            for got, value in zip(pl['local'], want):
                self.assertLessEqual(abs(got - value), 0.06)   # written to a tenth
            self.assertNotEqual(pl['local'][2], pl['global'][2])

    def test_a_doors_row_is_its_destination_at_a_quarter(self):
        # the Census and Excise Office's exit door (119659, placed in the room) brings the player out to -10198.9
        # -71534.2 232.0, its destination; Seyda Neen's origin is its centre -11264 -71680 at a quarter, so the rows'
        # local is 266.3 36.5 58.0 (they had z 74.9, the arrival's origin 16.875 above that point)
        e = self.refs[119659]
        self.assertEqual((e['from'], e['position'], e['cell']),
                         ('door', [-10198.9, -71534.2, 232.0], 'Seyda Neen, Census and Excise Office'))
        self.assertEqual(self.origins['seyda'], [-2816.0, -17920.0, 0.0])
        rows = [pl for _, _, pl in self.rows if pl.get('ref') == 119659 and pl.get('local') is not None]
        self.assertGreaterEqual(len(rows), 14)
        for pl in rows:
            self.assertEqual(pl['local'], [266.3, 36.5, 58.0])

    def test_an_open_world_row_is_in_its_frame(self):
        # Red Mountain at global 21662 43999 3366 (cell 2,5) in vf1185, origin 5120 11264 0: local 295.5 -264.2 841.5;
        # the row had 295 1783 841, the frame of vf1184 (cell 2,4, origin 5120 9216 0)
        self.assertEqual(self.origins['vf1185'], [5120.0, 11264.0, 0.0])
        self.assertEqual(self.origins['vf1184'], [5120.0, 9216.0, 0.0])
        rows = [pl for f, _, pl in self.rows
                if f.endswith('weather/red_mountain_blight_kept.awdbg') and pl.get('map') == 'vf1185']
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]['global'], rows[0]['local']), ([21662, 43999, 3366], [295.5, -264.2, 841.5]))

    def test_a_spot_near_its_reference_and_the_reference_are_two_rows(self):
        # Nels Llendo's sighting spot (global 6700 -68667 695) is not where Morrowind.esm places him (204678, at 6582.4
        # -68928.8 536.1): the spot names no ref, and the reference's own row, from the master, follows it
        f = 'tests/macros/mechanics/death-corpses/dispose_corpse_gold_carrier.awdbg'
        mine = [pl for g, _, pl in self.rows if g == f]
        spot = [pl for pl in mine if pl.get('global') == [6700, -68667, 695]]
        own = [pl for pl in mine if pl.get('ref') == 204678]
        self.assertEqual(len(spot), 1)
        self.assertNotIn('ref', spot[0])
        self.assertEqual(len(own), 1)
        self.assertEqual((own[0]['global'], own[0]['local']), ([6582.4, -68928.8, 536.1], [4461.6, 687.8, 134.0]))

    def test_the_town_origins_are_their_configs_and_the_frames_the_directorys(self):
        self.assertEqual(self.pr.town_origins_off(self.doc), [])
        self.assertEqual(self.pr.town_origins()['vivec_city'], [8192.0, -23040.0, 0.0])
        towns = {m['map'] for m in self.doc['maps']['origins'] if m['from'] == 'town'}
        self.assertLessEqual({'seyda', 'balmora', 'vivec_city'}, towns)
        directory = self.doc['maps']['directory']
        self.assertEqual(len(directory['sha256']), 64)
        self.assertGreater(directory['rows'], 3000)
        for m in self.doc['maps']['origins']:
            if m['from'] != 'town':
                self.assertEqual(m['from'], 'world directory')
                self.assertRegex(m['map'], r'^vf\d{4}$')
                self.assertLess(int(m['map'][2:]), directory['rows'])
                self.assertEqual(m['origin'][2], 0.0)   # the CHIM frames' z (tools/chim/frame_map.py)

    def test_the_check_refuses_the_cells_frame_the_globals_z_a_spot_a_wrong_cell_and_what_it_does_not_hold(self):
        g = [-21226.6, -18292.2, 1097.3]
        rows = [('a.awdbg', 1, {'map': 'balmora', 'cell': '-3,-3', 'local': [3349.4, 6283.8, 1097.3], 'global': g,
                                'ref': 270749}),
                ('b.awdbg', 1, {'map': 'balmora', 'local': [-186.6, -1501.1, 1097.3], 'global': g}),
                ('c.awdbg', 1, {'map': 'balmora', 'global': [-21000.0, -18292.2, 1097.3], 'ref': 270749}),
                ('d.awdbg', 1, {'map': 'balmora', 'cell': '-2,-2', 'local': [-186.6, -1501.1, 274.3], 'global': g}),
                ('e.awdbg', 1, {'map': 'nowhere', 'local': [0, 0, 0], 'global': [0, 0, 0]}),
                ('f.awdbg', 1, {'ref': 99999999, 'global': [0, 0, 0]}),
                ('g.awdbg', 1, {'map': 'balmora', 'cell': '-3,-3', 'local': [-186.6, -1501.1, 274.3], 'global': g,
                                'ref': 270749})]
        bad = self.pr.outdoor_off(rows, self.doc)
        self.assertEqual(len(bad), 6, bad)
        self.assertIn('a.awdbg:1 ref 270749 selvil sareloth, map balmora: local 3349.4 6283.8 1097.3, the rule '
                      '-186.6 -1501.1 274.3', bad[0])
        self.assertIn('b.awdbg:1 map balmora: local -186.6 -1501.1 1097.3, the rule -186.6 -1501.1 274.3', bad[1])
        self.assertIn('c.awdbg:1 ref 270749 selvil sareloth: global -21000.0 -18292.2 1097.3, its reference -21226.6 '
                      '-18292.2 1097.3', bad[2])
        self.assertIn('d.awdbg:1: cell "-2,-2", its point -21226.6 -18292.2 1097.3 lies in "-3,-3"', bad[3])
        self.assertIn('e.awdbg:1 map nowhere: no origin in place-refs.json', bad[4])
        self.assertIn('f.awdbg:1 ref 99999999: not in place-refs.json', bad[5])

    def test_the_fixture_holds_every_exterior_rows_reference_and_map(self):
        self.assertEqual(self.doc['format'], self.pr.FORMAT)
        self.assertEqual(set(self.refs), {self.pr.game_ref(pl) for _, _, pl in self.rows if pl.get('ref') is not None})
        self.assertEqual(set(self.origins),
                         {pl['map'] for _, _, pl in self.rows if pl.get('map') and pl.get('local') is not None})
        # an expansion's reference by the game's number: Apelles Matius, 7294 of Tribunal.esm, is the game's 4201598
        self.assertEqual(self.pr.game_ref({'ref': 7294, 'game': 'tribunal'}), 4201598)
        self.assertEqual(self.pr.game_ref({'ref': 8420845, 'game': 'bloodmoon'}), 8420845)
        # and by its stable id (tools/ref_identity.py): Erlendr's stone, 13916 of Bloodmoon.esm, is 2111068 there
        self.assertEqual(self.pr.game_ref({'ref': 2111068, 'game': 'bloodmoon'}), 8402524)
        self.assertEqual(self.refs[8402524]['object'], 'Act_BM_stone_erlendr')
        self.assertEqual(self.pr.game_ref({'ref': 270749, 'game': 'base'}), 270749)
        self.assertEqual(self.refs[4201598]['master'], 'Tribunal.esm')
        self.assertEqual(self.refs[8420845]['master'], 'Bloodmoon.esm')

    def test_a_recorded_macros_rows_are_left_to_its_recording(self):
        left = {f for f, _, _ in self.pr.recorded_rows()}
        self.assertIn(SAMPLE.relative_to(ROOT).as_posix(), left)
        self.assertFalse(left & {f for f, _, _ in self.rows})


class RefusalTests(unittest.TestCase):
    def assertRefused(self, errors, *words):
        self.assertTrue(errors, 'nothing refused')
        text = '\n'.join(errors)
        for w in words:
            self.assertIn(w, text)

    def test_a_good_entry_passes(self):
        self.assertEqual(Fixture(self).add('smoke/ok.awdbg', GOOD).check(), [])

    def test_no_header(self):
        self.assertRefused(Fixture(self).add('smoke/bare.awdbg', ['echo hello']).check(), 'line 1 must be "#% macro 1"')

    def test_notify_header(self):
        """MACRO-SHOT-AND-DONE-NOTIFY-74: '#% notify: done, stuck' asks the session harness for its end notice; done and
        stuck in either order, each once; any other word is refused with the rule."""
        body = ['waitfor loaded timeout 10', 'echo macro test']
        self.assertEqual(Fixture(self).add('smoke/n1.awdbg', head(notify='done, stuck') + body).check(), [])
        self.assertEqual(Fixture(self).add('smoke/n2.awdbg', head(notify='stuck') + body).check(), [])
        self.assertEqual(ml.parse_notify('stuck,done done'), ['done', 'stuck'])
        self.assertRefused(Fixture(self).add('smoke/n3.awdbg', head(notify='always') + body).check(),
                           'notify: done and/or stuck, comma separated, not always')

    def test_an_echo_text_the_console_splits(self):
        """MACRO-SMOKE-IN-PLAY-COLON-SPLIT-74: the console prints 'echo a: b' as 'a : b', so a waitfor line of the text
        as written never matches; the library refuses such an echo text and passes the text without it."""
        bad = Fixture(self).add('smoke/colon.awdbg', head() + ['echo macro smoke: in play',
                                                                'waitfor line macro smoke: in play timeout 10']).check()
        self.assertRefused(bad, "it waits for its own echo text 'macro smoke: in play', which holds ':'")
        for c in '{}()\'':
            self.assertRefused(Fixture(self).add('smoke/tok.awdbg', head() + [
                'echo a %s b' % c, 'waitfor line "a %s b" timeout 5' % c]).check(), 'which holds %r' % c)
        self.assertEqual(Fixture(self).add('smoke/plain.awdbg', head() + [
            'echo macro smoke in play', 'waitfor line macro smoke in play timeout 10']).check(), [])
        # an echo nobody waits for is a label; a wait for an engine line with a colon is not an echo's
        self.assertEqual(Fixture(self).add('smoke/label.awdbg', head() + ['echo ladder gift: a label']).check(), [])
        self.assertEqual(ml.echo_token_problems('x', [
            {'kind': 'command', 'text': 'echo hi', 'line': 1},
            {'kind': 'waitfor', 'condition': {'cond': 'line', 'arg': '"interact: done"'}, 'line': 2}]), [])

    def test_a_fight_limit_the_engine_refuses(self):
        """MACRO-NPCATTACK-LIMIT-BELOW-FLOOR-74: dbg npcattack takes a limit of 5 to 3600 seconds (aw_fight_rules.c);
        a limit outside it is refused by the engine, whose usage line never matches the macro's wait for 'at map'."""
        self.assertEqual(ml.npcattack_limit_range(ROOT), (5, 3600))
        for value in ('2', '4', '3601', 'x'):
            self.assertRefused(Fixture(self).add('smoke/fight.awdbg', head() + [
                'dbg npcattack 129177 noloot limit %s' % value, 'waitfor line "dbg npcattack: at map" timeout 120']).check(),
                'dbg npcattack limit %s: the engine takes 5 to 3600 seconds' % value)
        for value in ('5', '300', '3600'):
            self.assertEqual(ml.npcattack_limit_problems('x', [
                {'kind': 'command', 'text': 'dbg npcattack 129177 noloot limit %s' % value, 'line': 1}], (5, 3600)), [])
        self.assertEqual(ml.npcattack_limit_problems('x', [
            {'kind': 'command', 'text': 'dbg npcattack fargoth', 'line': 1}], (5, 3600)), [])   # no limit: its default

    def test_a_dbg_word_its_route_refuses(self):
        """RECORDER-MACRO-NAME-SLASH-REFUSED-74: the dbg route passes letters, digits, - + . _ (and, in a command's word,
        a space, an apostrophe, a comma and a colon) plus what a route takes of its own (engine/aga/src/aw_console.c
        route_format); a word with another character is answered "Unknown debug command" though its first word is a
        row. The recorder's steps name a macro TYPE/NAME: refused until the recorder's route took '/' (the
        v0.0.74-dev8 wave: recorded_sample failed at its first step, and the check of the first word passed it)."""
        self.assertEqual(ml.route_extra_chars(ROOT), {'aw_autodialogue': {'='}, 'aw_recorder': {'/'}})
        self.assertRefused(Fixture(self).add('smoke/slash.awdbg', head() + ['dbg spawn a/b']).check(),
                           "the word 'a/b' holds '/', which the dbg route of chim refuses")
        self.assertRefused(Fixture(self).add('smoke/semi.session', head() + ['cmd dbg tp seyda+neen=1']).check(),
                           "holds '='")
        rows, sample = ml.Library(ROOT).route_rows(), ['dbg recorder begin mechanics/tooling/recorded_sample']
        for line in ('dbg recorder repeat mechanics/tooling/recorded_sample here', 'dbg autodialogue guided ring=22579',
                     'dbg tp "Mournhold, Royal Palace: Reception Area"', 'dbg npcs talk "agronian guy"',
                     'dbg script run gym/ring_partner', 'dbg hud on'):
            self.assertEqual(ml.dbg_route_problems('x', [line], rows, ml.route_extra_chars(ROOT)), [], line)
        # the base engine's route: '=' for the autodialogue only; the recorder's own steps refused
        self.assertRefused(ml.dbg_route_problems('x', sample, rows, {'aw_autodialogue': {'='}}),
                           "holds '/', which the dbg route of aw_recorder refuses")
        self.assertEqual(ml.dbg_route_problems('x', sample, rows, ml.route_extra_chars(ROOT)), [])
        self.assertEqual(ml.dbg_route_problems('x', sample, rows, None), [])   # an unread engine judges nothing
        self.assertEqual(ml.console_words('dbg tp "a b: c" x/y'), ['dbg', 'tp', 'a b: c', 'x/y'])

    def test_god_mode_before_a_new_game(self):
        """The New Game reset of dbg aw hors turns god mode off (engine/aga/src/aw_debug.c godmode_reset): god mode
        turned on before it and never after is refused (the v0.0.74-dev8 wave: container_strip_both_opens's player died
        to the residents its theft set on him); on after the reset, off before it, or on again later passes."""
        h = head(kind='debug-intervention', shortcuts='character-preset god')
        self.assertRefused(Fixture(self).add('smoke/lost.session', h + ['cmd dbg god on', 'cmd dbg aw hors',
                                                                         'wait 60']).check(),
                           'god mode is turned on (dbg god on) before dbg aw hors')
        self.assertRefused(Fixture(self).add('smoke/lost.awdbg', h + ['dbg god on', 'dbg aw hors 0',
                                                                       'waitfor loaded timeout 60']).check(),
                           'before dbg aw hors 0, whose New Game reset turns it off')
        self.assertEqual(Fixture(self).add('smoke/kept.session', h + ['cmd dbg aw hors', 'wait 60',
                                                                      'cmd dbg god on']).check(), [])
        for lines in (['dbg god on', 'dbg aw hors', 'dbg god on'], ['god', 'aw_debug_hors', 'tgm'],
                      ['dbg god on', 'dbg god off', 'dbg aw hors'], ['dbg aw hors', 'dbg god']):
            self.assertEqual(ml.god_reset_problems('x', lines), [], lines)
        for lines in (['dbg godmode on', 'dbg aw nerevarine'], ['tgm', 'aw_debug_hors'],
                      ['dbg god on', 'dbg newgame skipintro'], ['dbg god on', 'dbg completegamerestart'],
                      ['dbg god on', 'dbg aw hors', 'dbg god on', 'dbg aw hors 0']):
            self.assertTrue(ml.god_reset_problems('x', lines), lines)

    def test_a_quicksave_from_the_debug_start_needs_a_character(self):
        """The debug start (start: map ID) has no character and the game writes no save without one (aw_save.c
        quicksave: "Choose a character in Load game first"): a quick save before a New Game or a load is refused (the
        v0.0.74-dev9 wave: actor_health_kill and actor_health_part1 waited 120 s for "Saved Quicksave"); after dbg aw
        hors, after a load, or from a save, the title or in play it passes."""
        h = head(kind='debug-intervention', start='map seyda', expect='loaded; map seyda')
        self.assertRefused(Fixture(self).add('smoke/nosave.awdbg', h + ['waitfor loaded timeout 60', 'aw_quicksave',
                                                                         'waitfor line "Saved Quicksave" timeout 120'])
                           .check(), 'a quick save (aw_quicksave) from the debug start', 'call smoke/hors_new_game')
        h = head(kind='debug-intervention', shortcuts='character-preset', start='map seyda', expect='loaded; map seyda')
        self.assertEqual(Fixture(self).add('smoke/saves.awdbg', h + ['dbg aw hors 0', 'waitfor loaded timeout 60',
                                                                      'aw_quicksave']).check(), [])
        for lines in (['dbg aw nerevarine', 'aw_quicksave'], ['aw_quickload p0000abcd 0', 'aw_quicksave'],
                      ['aw_new_game', 'key Escape', 'aw_quicksave'],
                      # DBG-NEWGAME-MAINMENU-ALIASES-77: dbg newgame is dbg completegamerestart
                      ['dbg completegamerestart skipintro', 'aw_quicksave'], ['dbg newgame', 'aw_quicksave'],
                      ['aw_debug_hors', 'aw_quicksave'], ['dbg god on', 'echo no save here']):
            self.assertEqual(ml.quicksave_character_problems('x', lines, {'kind': 'map', 'map': 'seyda'}), [], lines)
        for start in ({'kind': 'save', 'save': 'w', 'from': 'e'}, {'kind': 'title'}, {'kind': 'in-play'}, None):
            self.assertEqual(ml.quicksave_character_problems('x', ['aw_quicksave'], start), [], start)
        for lines in (['aw_quicksave'], ['dbg tp x', 'AW_QuickSave', 'dbg aw hors 0'], ['aw_quicksave', 'aw_quickload']):
            self.assertTrue(ml.quicksave_character_problems('x', lines, {'kind': 'map', 'map': 'seyda'}), lines)
        # the console's own save commands (DBG-SAVE-LOAD-CONSOLE-75) are saves and loads to it as well; dbg loadgame
        # alone only lists the saves
        for lines in (['dbg quicksave'], ['dbg savegame'], ['dbg savegame 2'], ['dbg savegame file run-1'],
                      ['dbg loadgame', 'dbg quicksave']):
            self.assertTrue(ml.quicksave_character_problems('x', lines, {'kind': 'map', 'map': 'seyda'}), lines)
        for lines in (['dbg quickload', 'dbg quicksave'], ['dbg loadgame manual 1', 'dbg savegame'],
                      ['dbg loadgame file run-1', 'dbg quicksave'], ['dbg aw hors', 'dbg savegame file run-1']):
            self.assertEqual(ml.quicksave_character_problems('x', lines, {'kind': 'map', 'map': 'seyda'}), [], lines)
        # the library's own entries that quick save from the debug start make the character first
        lib = ml.Library(ROOT)
        for name in ('mechanics/death-corpses/actor_health_kill', 'mechanics/melee-ranged/actor_health_part1'):
            e = lib.get(name)
            self.assertEqual(e['header']['start']['kind'], 'map', name)
            self.assertIn('call smoke/hors_new_game', Path(e['abs']).read_text(encoding='utf-8'), name)

    def test_a_line_wait_never_opens_a_part_after_its_line(self):
        """The executor cuts a script into parts of 64 steps and a line wait sees only the lines printed while the step
        before it and itself ran, in its own part: a line wait opening a part right after a command or a line wait of
        the part before never sees the line printed there (the v0.0.74-dev8 wave: quests/main/opening_seyda_to_caius's
        "Autodialogue: done: OK" wait opened part 3 after its line had printed in part 2)."""
        pad = ['echo %d' % i for i in range(62)]
        self.assertRefused(Fixture(self).add('smoke/cut.awdbg', head() + pad + [
            'echo ready', 'waitfor line "ready" timeout 5', 'waitfor line "ready" timeout 1']).check(),
            'waitfor line "ready" timeout 1 opens a part of its own', 'after waitfor line "ready" timeout 5')
        # a wait after a macro call's last command: the game cuts there too (only a line of the file's own stays)
        self.assertRefused(Fixture(self).add('smoke/say.awdbg', GOOD[:-2] + ['echo ready']).add(
            'smoke/cut.awdbg', head() + pad + ['echo a', 'call smoke/say', 'waitfor line "ready" timeout 5']).check(),
            'waitfor line "ready" timeout 5 opens a part of its own', 'after echo ready in the part before')
        self.assertEqual(ml.part_start_line_waits('x', [['echo a', 'echo ready'], ['waitfor line "ready" timeout 5']]),
                         ['x: waitfor line "ready" timeout 5 opens a part of its own (the executor\'s parts of 64 steps, '
                          'aw_script.c fill_part) after echo ready in the part before: it never sees a line printed '
                          'there; keep the two in one part (wait once, on the outcome, or move the cut)'])
        # one wait on the outcome before the cut, or a state wait or a sleep opening the part, or a wait right after a
        # command line of the file's own (the two open the next part together, as the game cuts them): passes
        for tail in (['echo ready', 'waitfor line "ready" timeout 5', 'waitfor loaded timeout 1'],
                     ['echo ready', 'sleep 1', 'waitfor line "later" timeout 5'],
                     ['echo ready', 'waitfor line "ready" timeout 5'],
                     ['echo a', 'echo ready', 'waitfor line "ready" timeout 5']):
            self.assertEqual(Fixture(self).add('smoke/cut.awdbg', head() + pad + tail).check(), [], tail)
        self.assertEqual(ml.part_start_line_waits('x', [['echo a'], ['waitfor loaded timeout 5']]), [])

    def cut_of(self, steps, *more):
        """The parts the library cuts the entry smoke/cut of STEPS into (each part's step texts), and the library's
        refusals; MORE: (name, lines) of other entries beside it."""
        f = Fixture(self).add('smoke/cut.awdbg', head() + steps)
        for name, lines in more:
            f.add(name, lines)
        lib = ml.Library(ROOT, library=f.dir)
        e = lib.get('smoke/cut')
        cut, errors = [], []
        lib.parts(e, lib.expand(e, errors), errors, cut)
        self.assertEqual(errors, [])
        return cut, lib.check()

    def test_a_wait_stays_with_its_command_as_the_game_cuts(self):
        """DBGSCRIPT-PART-CUTS-COMMAND-FROM-WAIT-77 (round 2): the game (aw_script.c fill_part) ends a part that is
        full at a waitfor line of the file right after a command line of the file before that command, so the next
        part starts with the two; the library cuts the same parts and accepts them. tests/aga_exec_test.c runs the same
        four files through the game's own code and finds the same parts: 63 + 2, 16 + 2 (the text pool full), 63 + 3
        (a second line wait after it) and 64 + 1 (a wait after a wait: a split the game makes too, refused here)."""
        pad = ['echo s-%d' % i for i in range(63)]
        cut, errors = self.cut_of(pad + ['echo tok-64', 'waitfor line tok-64 timeout 1'])
        self.assertEqual([len(p) for p in cut], [63, 2])
        self.assertEqual(cut[1], ['echo tok-64', 'waitfor line tok-64 timeout 1'])
        self.assertEqual(errors, [])
        # the text pool (4096 bytes) full before 64 steps: 16 lines of 253 characters, then the command and its wait
        pool = ['echo %02d%s' % (i, 'x' * 246) for i in range(16)]
        self.assertEqual({len(x) for x in pool}, {253})
        cut, errors = self.cut_of(pool + ['echo tok-pool', 'waitfor line tok-pool timeout 1'])
        self.assertEqual([len(p) for p in cut], [16, 2])
        self.assertEqual(errors, [])
        # a second line wait after it: the three open the next part
        cut, errors = self.cut_of(pad + ['echo tok-a', 'waitfor line tok-a timeout 1', 'waitfor line tok-a timeout 1'])
        self.assertEqual([len(p) for p in cut], [63, 3])
        self.assertEqual(errors, [])
        # the cut falls at the second wait: the command is not right before it, and the split stays refused
        cut, errors = self.cut_of(pad[:62] + ['echo tok-b', 'waitfor line tok-b timeout 5',
                                              'waitfor line tok-b timeout 1'])
        self.assertEqual([len(p) for p in cut], [64, 1])
        self.assertTrue(any('waitfor line tok-b timeout 1 opens a part of its own' in x for x in errors), errors)
        # a retry of a wait is no waitfor line to fill_part (is_wait): the part ends at it, the command before stays
        cut, errors = self.cut_of(pad + ['echo tok-r', 'retry 2 waitfor line tok-r timeout 1'])
        self.assertEqual([len(p) for p in cut], [64, 1])
        # a macro call's steps are never the command a wait stays with
        cut, errors = self.cut_of(pad + ['call smoke/say', 'waitfor line ready timeout 1'],
                                  ('smoke/say.awdbg', GOOD[:-2] + ['echo ready']))
        self.assertEqual([len(p) for p in cut], [64, 1])
        self.assertTrue(any('waitfor line ready timeout 1 opens a part of its own' in x for x in errors), errors)

    def test_a_door_leg_never_ends_on_the_done_line_alone(self):
        """OPENING-PLAYED-FROM-RESTART-75: on the v0.0.75-dev3 image the opening's hatch walk (map prison, Interior,
        "Imperial Prison Ship", local 32 54 43, facing S 164, P:0) ended "interrupted" by the tutorial box; the leg's
        `waitfor line "interact: done"` took that failed done line as its end and `waitfor map seyda` ran out 120 s
        later. A door leg ends by its scene: until map MAP around the use (quests/main/seg_door_leg's form)."""
        bare = ['dbg interact chargen_shipdoor walk path', 'waitfor line "interact: done" timeout 300',
                'waitfor map seyda timeout 120', 'waitfor loaded timeout 300']
        errs = ml.done_line_leg_problems('quests/main/x.awdbg', bare)
        self.assertEqual(len(errs), 1, errs)
        self.assertIn('until map MAP tries N', errs[0])
        self.assertEqual(len(ml.done_line_leg_problems('x', ['dbg goto ref 1 walk path', 'waitfor line "goto: done"',
                                                              'waitfor map census timeout 60'])), 1)
        # the scene's own loop, or a done line followed by its outcome's wait: passes
        looped = ['until map seyda tries 3', 'dbg interact chargen_shipdoor walk path',
                  'waitfor line "interact: done" timeout 300', 'sleep 1', 'waitfor loaded timeout 300', 'end',
                  'waitfor loaded timeout 300', 'waitfor map seyda timeout 300']
        self.assertEqual(ml.done_line_leg_problems('x', looped), [])
        outcome = ['dbg interact ref 172859 walk path', 'waitfor line "interact: done" timeout 300',
                   'waitfor line "interact: done: book opened" timeout 1']
        self.assertEqual(ml.done_line_leg_problems('x', outcome), [])
        # another loop round the leg is no scene loop
        other = ['until line "x" tries 2'] + bare + ['end']
        self.assertEqual(len(ml.done_line_leg_problems('x', other)), 1)
        # the library's own opening segments end each door leg by its scene
        for name in ('seg_ship_hatch', 'seg_restart_pier', 'seg_restart_release'):
            text = (ROOT / 'tests/macros/quests/main' / (name + '.awdbg')).read_text(encoding='utf-8').split('\n')
            self.assertEqual(ml.done_line_leg_problems(name, text), [], name)
            self.assertIn('until map ', '\n'.join(text), name)

    def test_an_unclosed_header(self):
        self.assertRefused(Fixture(self).add('smoke/open.awdbg', head()[:-1] + ['echo hello']).check(),
                           'a header line is')

    def test_a_field_missing_or_wrong(self):
        f = Fixture(self).add('smoke/a.awdbg', head(kind='sometimes') + ['echo a'])
        f.add('smoke/b.awdbg', head(budget=None) + ['echo b'])
        f.add('smoke/c.awdbg', head(place='map seyda local 1 2') + ['echo c'])
        f.add('smoke/d.awdbg', head(feature='no-such-row') + ['echo d'])
        f.add('smoke/e.awdbg', head(register='NO-SUCH-ENTRY-99') + ['echo e'])
        self.assertRefused(f.check(), "'sometimes' is not one of", 'budget is missing', 'place: local takes 3 values',
                           'feature no-such-row names no row', 'NO-SUCH-ENTRY-99 is not in docs/bugs/bugs.json')

    def test_a_duplicate_name(self):
        f = Fixture(self).add('smoke/twice.awdbg', GOOD).add('smoke/twice.session', head() + ['cmd echo x'])
        self.assertRefused(f.check(), 'the name smoke/twice twice')
        f = Fixture(self).add('smoke/same.awdbg', GOOD).add('gym/same.awdbg', head() + ['echo other'])
        self.assertRefused(f.check(), 'the short name same twice')

    def test_the_same_test_under_two_names(self):
        f = Fixture(self).add('smoke/one.awdbg', GOOD).add('smoke/two.awdbg', GOOD)
        self.assertRefused(f.check(), 'the same steps and register ids as')
        f = Fixture(self).add('smoke/p1.session', head(expect='target', file='tests/sessions/census_tray.txt'))
        f.add('smoke/p2.session', head(expect='target', file='tests/sessions/census_tray.txt'))
        self.assertRefused(f.check(), 'is already run whole by')

    def test_broken_references(self):
        f = Fixture(self)
        f.add('smoke/caller.awdbg', head() + ['call smoke/nothing_here'])
        f.add('smoke/stacked.stack', head(expect='target') + ['run smoke/not_there'])
        f.add('smoke/loader.awdbg', head(shortcuts='checkpoint', kind='debug-intervention') + ['load never_made'])
        f.add('smoke/from_save.awdbg', head(start='save s1 from smoke/missing') + ['echo from the save'])
        f.add('smoke/pointer.session', head(expect='target', file='tests/sessions/no_such_session.txt'))
        f.add('smoke/page.session', head(expect='target', file='tests/lookbook/robe_worn.txt', page='NO-SUCH-PAGE'))
        self.assertRefused(f.check(), 'no macro smoke/nothing_here', 'run smoke/not_there: no such entry',
                           'load never_made: no save never_made before it', 'start save s1 from smoke/missing',
                           'does not exist (a broken reference)', 'page NO-SUCH-PAGE is no look book session page')

    def test_the_consoles_saves_and_loads_are_read_like_the_quick_ones(self):
        """DBG-SAVE-LOAD-CONSOLE-75: dbg quicksave and dbg savegame write a save the entry made, dbg quickload and dbg
        loadgame SLOT (or file NAME) load one: a load of a kind the entry never wrote is the checkpoint shortcut, as
        aw_quickload without aw_quicksave is; dbg loadgame alone only lists the saves."""
        lib = ml.Library(ROOT)
        own = (['dbg quicksave', 'dbg quickload'], ['aw_quicksave', 'dbg quickload 0'],
               ['dbg quicksave', 'dbg loadgame quicksave'], ['dbg savegame', 'dbg loadgame 2'],
               ['dbg savegame manual 3', 'dbg loadgame "Manual 3"'], ['dbg savegame file run-1', 'dbg loadgame file run-1'],
               ['dbg loadgame'], ['dbg savegame', 'dbg loadgame'])
        for lines in own:
            self.assertNotIn('checkpoint', lib.shortcuts_in(lines), lines)
        made = (['dbg quickload'], ['dbg savegame', 'dbg quickload'], ['dbg quicksave', 'dbg loadgame 1'],
                ['dbg quicksave', 'dbg loadgame autosave 3'], ['dbg savegame file run-1', 'dbg loadgame file run-2'],
                ['dbg savegame 9', 'dbg loadgame 9'], ['dbg quickload', 'dbg quicksave'])
        for lines in made:
            self.assertIn('checkpoint', lib.shortcuts_in(lines), lines)
        kinds = {'': 'quick', '0': 'quick', 'quicksave': 'quick', ' 1': 'manual', 'manual 4': 'manual',
                 '"manual 2"': 'manual', '5': 'auto', 'autosave 16': 'auto', '20': 'auto', 'file run-1': 'file:run-1',
                 '21': 'other', 'manual 5': 'other', 'autosave 17': 'other', 'bogus': 'other'}
        for words, kind in kinds.items():
            self.assertEqual(ml.console_save_kind(words), kind, words)
        # the wrappers the library's macros call for a quick save and its load: the dbg form on an engine that says
        # "Console saves:" in dbg save status, the old one otherwise, each waiting for its line right after it
        for name, new, old, line in (('console_quicksave', 'dbg quicksave', 'aw_quicksave', 'Saved Quicksave'),
                                     ('console_quickload', 'dbg quickload', 'aw_quickload', 'Game restored')):
            e = lib.get('mechanics/saves/' + name)
            self.assertEqual(e['errors'], [], name)
            texts = [s['text'] for s in e['steps'] if s.get('text')]
            at = texts.index('if line "Console saves:"')
            self.assertEqual(texts[at - 1], 'dbg save status', name)
            self.assertEqual(texts[at + 1], new, name)
            self.assertTrue(texts[at + 2].startswith('waitfor line "'), name)
            self.assertEqual(texts[at + 3:at + 5], ['else', old], name)
            self.assertEqual(texts[at + 5], 'waitfor line "%s" timeout %s' % (line, texts[at + 5].split()[-1]), name)
            self.assertEqual(texts[at + 6], 'end', name)
        # the named save's: dbg savegame file and dbg loadgame file of the same name, each waited for by its line, and
        # the old image's quick save and load in its else branch, each waited for (its own steps: a rung's kept segment
        # stays within the executor's 64 steps a call)
        e = lib.get('mechanics/saves/console_named_save')
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['args'], ['NAME'])
        texts = [s['text'] for s in e['steps'] if s.get('text')]
        self.assertEqual(texts, ['dbg save status', 'if line "Console saves:"', 'dbg savegame file $1',
                                 'waitfor line "dbg savegame: saved file saves/files/$1.aws" timeout 120',
                                 'dbg loadgame file $1', 'waitfor line "Game restored" timeout 300', 'else',
                                 'aw_quicksave', 'waitfor line "Saved Quicksave" timeout 120', 'aw_quickload',
                                 'waitfor line "Game restored" timeout 300', 'end'])
        # no macro of the library saves or loads with a bare aw_quicksave or aw_quickload any more: the wrappers
        wrappers = {'mechanics/saves/console_quicksave', 'mechanics/saves/console_quickload',
                    'mechanics/saves/console_named_save'}
        for e in lib.entries.values():
            if e['path'].endswith('.awdbg') and e['name'] not in wrappers:
                for s in e['steps']:
                    self.assertNotIn((s.get('text') or '').strip().lower(), ('aw_quicksave', 'aw_quickload'),
                                     e['path'])

    def test_a_save_made_first_is_a_reference_that_holds(self):
        f = Fixture(self).add('smoke/saver.awdbg', head() + ['save here1', 'load here1', 'echo back'])
        self.assertEqual(f.check(), [])

    def test_an_undeclared_shortcut(self):
        f = Fixture(self).add('smoke/godly.awdbg', head() + ['dbg god on', 'echo with god mode'])
        self.assertRefused(f.check(), 'its steps use god, not declared')
        f = Fixture(self).add('smoke/godly.awdbg', head(shortcuts='god') + ['dbg god on', 'echo with god mode'])
        self.assertRefused(f.check(), 'kind full-gameplay with shortcuts (god)')
        f = Fixture(self).add('smoke/godly.awdbg', head(shortcuts='god', kind='debug-intervention') +
                              ['dbg god on', 'echo with god mode'])
        self.assertEqual(f.check(), [])

    def test_a_declared_shortcut_no_step_runs(self):
        """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: a shortcuts row says what stood in for the player, and the kind follows
        it, so a shortcut no step runs is refused as an undeclared one is: in a script (its calls in place, its
        handlers' macros too), and in a macro with an args row once every call of it in the library is read (its own
        lines with any word, the rows of the macros it calls, its lines as each call runs them)."""
        walk = ['dbg goto ref 1 walk', 'waitfor line "goto: done" timeout 60']
        f = Fixture(self).add('smoke/walk.awdbg', head(shortcuts='waypoint, teleport', kind='teleport-assisted') + walk)
        self.assertRefused(f.check(), 'smoke/walk.awdbg: its shortcuts row declares teleport, which no step of its '
                                      'runs')
        f = Fixture(self).add('smoke/walk.awdbg', head(shortcuts='waypoint, force-target', kind='forced-target') + walk)
        self.assertRefused(f.check(), 'declares force-target, which no step')
        f = Fixture(self).add('smoke/walk.awdbg', head(shortcuts='waypoint', kind='waypoint-assisted') + walk)
        self.assertEqual(f.check(), [])
        f = Fixture(self).add('smoke/walk.awdbg', head(shortcuts='waypoint, teleport', kind='teleport-assisted') +
                              ['dbg goto ref 1 tp'] + walk[1:])
        self.assertEqual(f.check(), [])
        # a shortcut run by a handler's macro only is run by the script
        f = Fixture(self).add('smoke/hgod.awdbg', head(shortcuts='god', kind='debug-intervention') + ['dbg god on'])
        f.add('smoke/main.awdbg', head(shortcuts='god', kind='debug-intervention') + [
            'on death call smoke/hgod', 'echo the handler turns god mode on'])
        self.assertEqual(f.check(), [])
        # a macro with an args row: a word decides; read at the calls in the library
        leg = head(shortcuts='waypoint, teleport', kind='teleport-assisted', args='REF HOW') + [
            'dbg goto ref $1 $2', 'waitfor line "goto: done" timeout 60']
        f = Fixture(self).add('smoke/leg.awdbg', leg)
        f.add('smoke/run.awdbg', head(shortcuts='waypoint, teleport', kind='teleport-assisted') + ['call smoke/leg 5 tp'])
        self.assertEqual(f.check(), [])
        f = Fixture(self).add('smoke/leg.awdbg', leg)
        f.add('smoke/run.awdbg', head(shortcuts='waypoint', kind='waypoint-assisted') + ['call smoke/leg 5 walk'])
        self.assertRefused(f.check(), 'smoke/leg.awdbg: its shortcuts row declares teleport, which no step')
        self.assertRefused(Fixture(self).add('smoke/leg.awdbg', leg).check(), 'declares teleport, which no step')
        # with no call: what its lines run whatever the words (a walk); the rows of the macros it calls
        f = Fixture(self).add('smoke/leg.awdbg', head(shortcuts='waypoint', kind='waypoint-assisted', args='REF HOW') +
                              leg[-2:])
        self.assertEqual(f.check(), [])
        f.add('smoke/outer.awdbg', head(shortcuts='waypoint', kind='waypoint-assisted', args='REF') + [
            'call smoke/leg $1 walk'])
        self.assertEqual(f.check(), [])
        f.add('smoke/outer.awdbg', head(shortcuts='waypoint, god', kind='debug-intervention', args='REF') + [
            'call smoke/leg $1 walk'])
        self.assertRefused(f.check(), 'smoke/outer.awdbg: its shortcuts row declares god, which no step')

    def test_the_teleport_words_and_the_landed_summon_are_shortcuts(self):
        """dbg tp id ID [N] god / vanish turns god mode or vanish on at the arrival (engine/aga/src/aw_tpplaces.c); the
        script host's summon (aw_mwscript_status summon, dbg mwscript summon) lands a summoning effect on the player with
        no cast (aw_mwhost.c): both read as what they are (the over-declared check found the god and force-cast rows of
        scroll_first_barrier_cast and summon_takes_attacker run by them, unread)."""
        lib = ml.Library(ROOT)
        for line, found in (('dbg tp id sc_firstbarrier 4 god', {'teleport', 'god'}),
                            ('dbg tp id fargoth vanish', {'teleport', 'vanish'}),
                            ('dbg tp id fargoth 1 god vanish use', {'teleport', 'god', 'vanish'}),
                            ('dbg tp id goddess_statue 1', {'teleport'}), ('dbg tp id fargoth use', {'teleport'}),
                            ('aw_mwscript_status summon 102 120', {'force-cast'}),
                            ('dbg mwscript summon 102 30', {'force-cast'}), ('aw_mwscript_status', set()),
                            # a dialogue answer's result script run without the conversation: state-set since
                            # v0.0.76-dev1 (MACRO-SHORTCUT-RULE-MISSES-DBG-KILL-76), never force-cast
                            ('dbg mwscript result topic npc', {'state-set'})):
            self.assertEqual(lib.shortcuts_in([line]), found, line)

    def test_the_debug_kill_is_the_kill_shortcut(self):
        """dbg kill REF (chim actors kill REF) and dbg kill's crosshair pick kill an actor with no fight (engine/aga/src/
        aw_actors.c): the kill shortcut, as a console kill (CORPSE-DISPOSE-MISSING-65's macro declares it); dbg npcloot
        and dbg npcattack search and fight as a player does, and chim actors near only reads."""
        lib = ml.Library(ROOT)
        for line, found in (('dbg kill 204678', {'kill'}), ('dbg kill', {'kill'}), ('dbg kill crime', {'kill'}),
                            ('chim actors kill 204678', {'kill'}), ('chim actors killpick', {'kill'}),
                            ('dbg npcloot 204678 count 1 gold_001', set()), ('dbg npcloot 204678 dispose', set()),
                            ('dbg npcattack 204678 noloot', set()), ('chim actors near', set()), ('chim actors', set())):
            self.assertEqual(lib.shortcuts_in([line]), found, line)

    def test_the_fight_switched_off_is_the_calm_shortcut(self):
        """dbg combat calm ends the fights once and dbg combat off keeps every fight from starting: both calm;
        dbg combat alone (the status) and dbg combat on bypass nothing."""
        lib = ml.Library(ROOT)
        for line, found in (('dbg combat calm', {'calm'}), ('dbg combat off', {'calm'}), ('dbg combat 0', {'calm'}),
                            ('dbg combat false', {'calm'}), ('dbg combat', set()), ('dbg combat on', set()),
                            ('dbg combat readout off', set())):
            self.assertEqual(lib.shortcuts_in([line]), found, line)

    def test_the_scripted_walk_and_talk_are_shortcuts(self):
        """dbg goto and dbg interact walk by script (waypoint), teleport with tp or auto; interact's use is the player's
        own use key on the game's own focus (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: pressed only when the frame's focus is
        the target, refused otherwise), so it forces no target; dbg autodialogue id opens a conversation without that
        focus (force-target), as a console activate of a reference does (no reach, no focus) and as an aim set by the
        console does; dbg autodialogue alone clicks the open window as a player does."""
        lib = ml.Library(ROOT)
        for line, found in (('dbg goto fargoth', {'waypoint'}), ('dbg goto ref 363698 walk path', {'waypoint'}),
                            ('dbg goto ref 363698 auto path', {'waypoint', 'teleport'}),
                            ('aw_goto fargoth tp', {'waypoint', 'teleport'}),
                            ('dbg interact ref 67647 walk', {'waypoint'}),
                            ('dbg interact ref 67647 walk path', {'waypoint'}),
                            ('aw_goto_use ref 32637 auto', {'waypoint', 'teleport'}),
                            ('aw_aim follow fargoth', {'force-target'}), ('dbg npcs talk fargoth', {'force-target'}),
                            ('aw_placed 2 aim', {'force-target'}),
                            ('dbg autodialogue id fargoth walk guided ring', {'waypoint', 'force-target'}),
                            ('dbg autodialogue id fargoth tp guided ring', {'waypoint', 'teleport', 'force-target'}),
                            ('dbg autodialogue guided topic:orders choice:1', set()),
                            ('misc_dwrv_ark_cube00->activate', {'force-target'}),
                            ('"ex_gg_gateswitch_01"->Activate', {'force-target'}), ('activate', {'force-target'}),
                            ('dbg goto status', set()), ('dbg interact stop', set())):
            self.assertEqual(lib.shortcuts_in([line]), found, line)
        # the numbered debug marks: setting one and going back to one are shortcuts; the two reports are not
        for line, found in (('dbg mark', {'mark-recall'}), ('dbg mark door', {'mark-recall'}),
                            ('dbg recall 2', {'mark-recall'}), ('dbg mark del 2', {'mark-recall'}),
                            ('dbg mark spell', set()), ('dbg mark list', set()), ('dbg cast now', {'force-cast'})):
            self.assertEqual(lib.shortcuts_in([line]), found, line)
        steps = ['dbg interact ref 67647 auto path', 'waitfor line "interact: done" timeout 60']
        f = Fixture(self).add('mechanics/tooling/walker.awdbg', head() + steps)
        self.assertRefused(f.check(), 'teleport, waypoint, not declared')
        f = Fixture(self).add('mechanics/tooling/walker.awdbg', head(
            shortcuts='teleport, waypoint', kind='teleport-assisted') + steps)
        self.assertEqual(f.check(), [])
        # a walk-only entry: waypoint-assisted, played; the interact with the focus forced by an aim set first is still
        # force-target
        steps = ['dbg interact ref 67647 walk path', 'waitfor line "interact: done" timeout 60']
        f = Fixture(self).add('mechanics/tooling/walker.awdbg', head(shortcuts='waypoint', kind='waypoint-assisted') +
                              steps)
        self.assertEqual(f.check(), [])
        self.assertEqual(ml.kind_class('waypoint-assisted'), 'played')
        f = Fixture(self).add('mechanics/tooling/walker.awdbg', head(shortcuts='waypoint', kind='waypoint-assisted') +
                              ['aw_placed 2 aim'] + steps)
        self.assertRefused(f.check(), 'its steps use force-target, not declared')
        f = Fixture(self).add('mechanics/tooling/walker.awdbg', head(shortcuts='waypoint, force-target',
                                                                      kind='forced-target') + ['aw_placed 2 aim'] + steps)
        self.assertEqual(f.check(), [])
        self.assertEqual([ml.kind_class(k) for k in ('full-gameplay', 'waypoint-assisted', 'recorded',
                                                      'teleport-assisted', 'forced-target', 'debug-intervention')],
                         ['played'] * 3 + ['assisted'] * 3)

    def test_a_strike_is_aimed_first(self):
        """GYM-RING-AIM-CENTRE-MASS-74 (aim for the centre of mass by default, pan and tilt): the attack pressed by the
        console with no aim at the target before it is refused; the view follow, the automated fight and the gym's ring
        (it keeps the view on its partner) aim first; an aim turned off is no aim; an aim after the strike is late."""
        self.assertEqual(ml.strikes_without_aim(['+attack', 'wait 1', '-attack']), ['+attack'])
        self.assertEqual(ml.strikes_without_aim(['aw_press attack 1']), ['aw_press attack 1'])
        self.assertEqual(ml.strikes_without_aim(['dbg aim follow off', '+attack']), ['+attack'])
        self.assertEqual(ml.strikes_without_aim(['+attack', 'dbg aim follow mudcrab']), ['+attack'])
        # with magic readied the attack key casts the selected spell or item (a scroll read), never a strike; another
        # stance readied after it makes the key a strike again
        self.assertEqual(ml.strikes_without_aim(['dbg ready magic', '+attack', 'sleep 1', '-attack']), [])
        self.assertEqual(ml.strikes_without_aim(['dbg ready magic', 'dbg ready weapon', '+attack']), ['+attack'])
        self.assertEqual(ml.strikes_without_aim(['dbg ready magic', 'dbg ready none', '+attack']), ['+attack'])
        for aim in ('dbg aim follow mudcrab', 'aw_aim follow mudcrab', 'dbg aim actor fargoth', 'aw_aim actor',
                    'dbg fight mudcrab', 'dbg fightallhostiles once', 'dbg gym ring strike 10', 'aimed mudcrab',
                    'face 0.7 967.5 -46'):
            self.assertEqual(ml.strikes_without_aim([aim, '+attack']), [], aim)
        f = Fixture(self).add('smoke/swing.awdbg', head() + ['+attack', 'wait 1', '-attack'])
        self.assertRefused(f.check(), 'smoke/swing', 'it strikes (+attack) with no aim at the target first')
        f = Fixture(self).add('smoke/swing.awdbg', head() + ['dbg aim follow mudcrab', '+attack', 'wait 1', '-attack'])
        self.assertFalse([x for x in f.check() if 'with no aim' in x])

    def test_a_level_the_shortcuts_rule_out(self):
        steps = ['dbg tp balmora', 'waitfor loaded timeout 60']
        f = Fixture(self).add('mechanics/doors-travel/tp.awdbg', head(
            feature='doors-travel', shortcuts='teleport', kind='teleport-assisted', level='B') + steps)
        self.assertRefused(f.check(), 'level B with a shortcut on the mechanic under test (teleport on doors-travel)')
        f = Fixture(self).add('mechanics/doors-travel/tp.awdbg', head(
            feature='doors-travel', shortcuts='teleport', kind='teleport-assisted', level='A') + steps)
        self.assertEqual(f.check(), [])
        f = Fixture(self).add('smoke/whole.awdbg', head(level='C', start='map seyda') + ['echo all of it'])
        self.assertRefused(f.check(), 'level C is an end-to-end playthrough')
        f = Fixture(self).add('mechanics/doors-travel/tp.awdbg', head(feature='tooling') + ['echo x'])
        self.assertRefused(f.check(), 'mechanics/<its feature>/')

    def test_the_executors_own_rules(self):
        f = Fixture(self)
        f.add('smoke/semi.awdbg', head() + ['echo a; echo b'])
        f.add('smoke/open.awdbg', head() + ['if loaded', 'echo x'])
        f.add('smoke/long.awdbg', head() + ['if loaded'] + ['echo %d' % i for i in range(64)] + ['end'])
        f.add('smoke/unknown.awdbg', head() + ['no_such_command_anywhere 1'])
        f.add('smoke/nested.awdbg', head() + ['until loaded', 'until loaded', 'end', 'end'])
        f.add('smoke/script.awdbg', head() + ['dbg script run other'])
        self.assertRefused(f.check(), "';' in a step", 'an if without its end',
                           'a block (if ... end) longer than one part of 64 steps',
                           "'no_such_command_anywhere' is no console command", 'an until inside an until',
                           'a script inside a script')

    def test_the_script_browsers_titles(self):
        """DBG-SCRIPT-MENU-PLAYTHROUGH-76: every entry the game's script browser lists (an .awdbg entry that runs alone:
        no args row, no seg_ name, not a draft, no menu: no) has a title of its own, 3 to 30 characters of plain ASCII
        without '|'; a macro, a part and a helper with menu: no need none; menu: yes only where the browser lists the
        entry. The tree's library is held to it; a test's own library when it asks (titles=True)."""
        body = ['waitfor loaded timeout 10', 'echo macro test']

        def check(f):
            return ml.Library(ROOT, library=f.dir, titles=True).check()
        self.assertEqual(check(Fixture(self).add('smoke/t1.awdbg', head(title='A test entry') + body)), [])
        self.assertRefused(check(Fixture(self).add('smoke/t2.awdbg', head() + body)), 'the script browser lists it',
                           'a title row')
        self.assertEqual(check(Fixture(self).add('smoke/t3.awdbg', head(menu='no') + body)), [])
        self.assertEqual(check(Fixture(self).add('smoke/seg_t4.awdbg', head() + body)), [])
        self.assertEqual(check(Fixture(self).add('smoke/t5.awdbg', head(args='WHAT') + ['echo $1'])), [])
        self.assertEqual(check(Fixture(self).add('smoke/t6.awdbg', head(status='draft') + body)), [])
        self.assertRefused(check(Fixture(self).add('smoke/t7.awdbg', head(args='WHAT', menu='yes') + ['echo $1'])),
                           'a menu row, but the browser lists only')
        self.assertRefused(check(Fixture(self).add('smoke/t8.awdbg', head(title='x' * 31) + body)),
                           'title: 3 to 30 characters')
        self.assertRefused(check(Fixture(self).add('smoke/t9.awdbg', head(title='One | two') + body)),
                           'without "|"')
        self.assertRefused(check(Fixture(self).add('smoke/t10.awdbg', head(menu='maybe') + body)),
                           "menu: yes or no, not 'maybe'")
        f = Fixture(self).add('smoke/a1.awdbg', head(title='Same name') + body)
        f.add('smoke/a2.awdbg', head(title='same NAME') + ['waitfor loaded timeout 10', 'echo other test'])
        self.assertRefused(check(f), "the title 'same NAME' twice")
        # a test's own library is not held to the titles unless it asks; the tree's always is
        self.assertEqual(Fixture(self).add('smoke/t2.awdbg', head() + body).check(), [])
        self.assertTrue(ml.Library(ROOT).titles)
        self.assertTrue(ml.menu_listed({'format': 'awdbg', 'name': 'smoke/x', 'header': {}}))
        self.assertFalse(ml.menu_listed({'format': 'session', 'name': 'smoke/x', 'header': {}}))

    def test_a_long_file_is_cut_into_parts_before_its_blocks(self):
        steps = ['echo %d' % i for i in range(60)] + ['if loaded'] + ['echo in %d' % i for i in range(10)] + ['end']
        self.assertEqual(Fixture(self).add('smoke/parts.awdbg', head() + steps).check(), [])

    def test_macros_and_their_words(self):
        macro = head(args='WHAT') + ['echo $1', 'waitfor line $1 timeout 5']
        f = Fixture(self).add('smoke/say.awdbg', macro).add('smoke/user.awdbg', head() + ['call smoke/say hello'])
        self.assertEqual(f.check(), [])
        f = Fixture(self).add('smoke/say.awdbg', macro).add('smoke/user.awdbg', head() + ['call smoke/say a b'])
        self.assertRefused(f.check(), 'call smoke/say gives 2 words; its args row names 1')
        f = Fixture(self).add('smoke/say.awdbg', head() + ['echo $1'])
        self.assertRefused(f.check(), 'it uses $1..$9: a macro, with its args row')
        f = Fixture(self).add('smoke/say.awdbg', macro).add('smoke/run.stack', head(expect='target') + ['run smoke/say'])
        self.assertRefused(f.check(), 'is a macro (called with its words), not run alone')
        f = Fixture(self).add('smoke/loop.awdbg', head() + ['call smoke/loop'])
        self.assertRefused(f.check(), 'is the script itself')

    def test_a_stack_claims_no_more_than_its_entries(self):
        f = Fixture(self).add('smoke/ok.awdbg', GOOD)
        f.add('smoke/all.stack', head(expect='target', level='B') + ['run smoke/ok'])
        self.assertRefused(f.check(), 'the stack claims level B; smoke/ok reaches A at most')
        f = Fixture(self).add('smoke/ok.awdbg', GOOD).add('smoke/all.stack', head(expect='target') +
                                                          ['run smoke/ok steps 3'])
        self.assertRefused(f.check(), 'steps select the steps of a journey')

    def test_every_session_file_has_its_entry(self):
        lib = ml.Library(ROOT, library=Fixture(self).add('smoke/ok.awdbg', GOOD).dir)
        lib.coverage = True
        errors = lib.check()
        self.assertIn('tests/sessions/census_tray.txt has no library entry', '\n'.join(errors))
        self.assertIn('look book page ROBE-WORN (tests/lookbook/robe_worn.txt) has no library entry', '\n'.join(errors))

    def test_an_unread_table_is_never_a_pass(self):
        root = Path(tempfile.mkdtemp(prefix='macro-root-'))
        self.addCleanup(shutil.rmtree, root, True)
        (root / 'tests/macros/smoke').mkdir(parents=True)
        shutil.copyfile(ROOT / ml.SCHEMA, root / ml.SCHEMA)
        (root / 'tests/macros/smoke/ok.awdbg').write_text('\n'.join(GOOD) + '\n', encoding='utf-8')
        errors = '\n'.join(ml.Library(root).check())
        self.assertIn('docs/complete-game.json cannot be read', errors)
        self.assertIn('docs/bugs/bugs.json cannot be read', errors)
        self.assertIn('the console tables', errors)
        self.assertIn("'echo' is no console command", errors)


class RecordedMacroTests(unittest.TestCase):
    """A recorded macro (kind recorded, GAME-RECORDER-61): accepted with its recording beside it, its place rows the
    game's and its steps the recorder's; refused without them; imported from a game folder."""

    def assertRefused(self, errors, *words):
        self.assertTrue(errors, 'nothing refused')
        text = '\n'.join(errors)
        for w in words:
            self.assertIn(w, text)

    def sample(self, text=None, awr=None, name=SAMPLE_NAME):
        """A library of its own holding the sample, its macro text or recording changed when given."""
        f = Fixture(self)
        f.add(name + '.awdbg', (text if text is not None else SAMPLE.read_text(encoding='utf-8')).splitlines())
        if awr is not False:
            (f.dir / (name + '.awr')).write_bytes(awr if awr is not None else SAMPLE_AWR.read_bytes())
        return f

    def test_the_sample_passes_and_reads_back(self):
        self.assertEqual(self.sample().check(), [])
        data = ml.recording_bytes(SAMPLE_AWR.read_bytes())
        head = ml.recording_head(data)
        self.assertEqual((head['frames'], head['checks'], head['save'], head['version']), (5, 2, 0, '0.0.73'))
        frames, lines = ml.stream_records(data[head['stream_at']:head['stream_at'] + head['stream']])
        self.assertEqual((frames, lines), (5, ['echo recorded sample']))
        place = ml.recording_place(data)
        self.assertEqual(place, ml.Library(ROOT).get(SAMPLE_NAME)['header']['place'][0])

    def test_a_recording_with_mouse_moves(self):
        """A frame keeps the mouse's moves after its keys (flag 16: a count, then for each the key events before it, dx
        and dy; aw_macro_rules.c AW_MacroRecordRead): read past, and refused where the engine refuses them."""
        def with_moves(*moves):
            data = ml.recording_bytes(SAMPLE_AWR.read_bytes())
            at = ml.recording_head(data)['stream_at']
            self.assertEqual(data[at], 1)       # the first frame: its move and view alone
            part = bytes([len(moves)]) + b''.join(struct.pack('<Bhh', *m) for m in moves)
            data = data[:60] + struct.pack('<I', struct.unpack_from('<I', data, 60)[0] + len(part)) + data[64:at] + \
                bytes([1 | 16]) + data[at + 1:at + 15] + part + data[at + 15:]
            body = base64.b64encode(data).decode()
            return ('AWR2 %d\n' % len(data) + ''.join(body[i:i + ml.AWR_LINE] + '\n' for i in range(
                0, len(body), ml.AWR_LINE))).encode()
        self.assertEqual(self.sample(awr=with_moves((0, 12, -3), (0, -300, 7))).check(), [])
        self.assertEqual(self.sample(awr=with_moves(*[(0, 1, 1)] * 32)).check(), [])
        for moves in ((), [(0, 1, 1)] * 33, [(1, 1, 1)]):
            self.assertRefused(self.sample(awr=with_moves(*moves)).check(),
                               'recorded_sample.awr: its frames are damaged at byte 0 of the stream')

    def test_its_recording_missing_damaged_or_alone(self):
        self.assertRefused(self.sample(awr=False).check(), 'its recording recorded_sample.awr is missing beside it')
        lines = SAMPLE_AWR.read_text(encoding='ascii').splitlines()
        broken = '\n'.join(lines[:2] + ['*' + lines[2][1:]] + lines[3:]) + '\n'
        self.assertRefused(self.sample(awr=broken.encode()).check(), 'recorded_sample.awr: damaged at line 3')
        cut = '\n'.join(lines[:-1]) + '\n'
        self.assertRefused(self.sample(awr=cut.encode()).check(), 'recorded_sample.awr: damaged:', 'its first line says')
        self.assertRefused(self.sample(awr=b'AWR1 data\n').check(), 'not a macro\'s recording')
        f = Fixture(self).add('smoke/ok.awdbg', GOOD)
        (f.dir / 'smoke/lost.awr').write_bytes(SAMPLE_AWR.read_bytes())
        self.assertRefused(f.check(), 'smoke/lost.awr: a recording without its macro')
        f = Fixture(self).add('smoke/ok.awdbg', head(recording='ok.awr') + GOOD[len(head()):])
        self.assertRefused(f.check(), 'a recording row belongs to a recorded macro (kind recorded)')
        self.assertRefused(self.sample(SAMPLE.read_text(encoding='utf-8').replace(
            'recording: recorded_sample.awr', 'recording: other.awr')).check(),
            'names its recording in its recording row: recorded_sample.awr')

    def test_its_place_rows_are_the_games(self):
        text = SAMPLE.read_text(encoding='utf-8')
        row = re.search(r'^#% place: .*$', text, re.M).group(0)
        self.assertRefused(self.sample(text.replace(row, '#% place: anywhere')).check(),
                           'carries its start place as the game wrote it')
        self.assertRefused(self.sample(text.replace(row, '#% place: map seyda exterior base')).check(),
                           'carries its start place as the game wrote it')
        self.assertRefused(self.sample(text.replace('facing 270 tilt 0', 'facing 90 tilt 0')).check(),
                           'its place row and its recording\'s start place differ (facing 90, recorded 270)')
        # the game leaves the region, then the cell, out of a line too long: an absent name is no difference
        self.assertEqual(self.sample(text.replace(' region "Bitter Coast Region"', '')).check(), [])

    def test_its_steps_are_the_recorders(self):
        text = SAMPLE.read_text(encoding='utf-8')
        name = SAMPLE_NAME
        self.assertRefused(self.sample(text.replace(
            'waitfor line Recorder: %s begins timeout 300\n' % name, '')).check(),
            'its begin step is followed by its wait (waitfor line Recorder: %s begins' % name)
        self.assertRefused(self.sample(text.replace(
            'dbg recorder frames %s 3 5\nwaitfor line Recorder: %s frames 3-5 done timeout 61\n' % (name, name),
            '')).check(), 'its stretches play frames 0-3 of the 5 its recording holds')
        self.assertRefused(self.sample(text.replace('frames %s 3 5' % name, 'frames %s 2 5' % name).replace(
            'frames 3-5 done', 'frames 2-5 done')).check(), 'the stretches follow each other from frame 0')
        self.assertRefused(self.sample(text.replace('dbg recorder end %s' % name, 'dbg recorder end gym/other')).check(),
                           'dbg recorder end gym/other names another macro')
        self.assertRefused(self.sample(text.replace('dbg recorder begin %s\n' % name, 'echo first\n')).check(),
                           'its first step is the recorder\'s begin')
        # a console command added or taken out by hand is the macro's to keep: the text is editable
        edited = text.replace('echo recorded sample\n', 'echo recorded sample\necho one more\n')
        self.assertEqual(self.sample(edited).check(), [])

    def test_a_long_recordings_part_names_its_next_part(self):
        """RECORDER-150-COMMAND-PARTS-77: a part of a long recording ends with dbg recorder next NAME NEXT after its
        end step (aw_macro_rules.c AW_MacroWrite); the checker takes it there only, naming this macro and another."""
        text = SAMPLE.read_text(encoding='utf-8')
        name = SAMPLE_NAME
        nxt = 'dbg recorder next %s %s-002\n' % (name, name)
        part = text + nxt
        # alone it passes only as a partial library (an import's own folder); a library is refused without its next part
        self.assertEqual(self.sample(part).check(partial=True), [])
        self.assertRefused(self.sample(part).check(), 'its next part %s-002 is not in the library' % name)
        self.assertRefused(self.sample(text.replace('dbg recorder end %s\n' % name, nxt + 'dbg recorder end %s\n'
                                                    % name)).check(), 'a next step before its end step')
        self.assertRefused(self.sample(part + 'echo after\n').check(), 'a step after its next step')
        self.assertRefused(self.sample(text + 'dbg recorder next gym/other %s-002\n' % name).check(),
                           'dbg recorder next gym/other names another macro')
        self.assertRefused(self.sample(text + 'dbg recorder next %s %s\n' % (name, name)).check(),
                           'the next part is another macro\'s name')
        self.assertRefused(self.sample(text + 'dbg recorder next %s Routes/x\n' % name).check(),
                           'the next part is another macro\'s name')

    def part(self, name, then=None):
        """The sample as the part NAME of a long recording (its recording NAME's own .awr), its last step naming THEN"""
        text = SAMPLE.read_text(encoding='utf-8').replace(SAMPLE_NAME, name).replace('recorded_sample',
                                                                                    name.split('/')[-1])
        return text + ('dbg recorder next %s %s\n' % (name, then) if then else '')

    def chain(self, *parts):
        """A library of its own holding PARTS, each (name, the next part it names or None) with its recording"""
        f = Fixture(self)
        for name, then in parts:
            f.add(name + '.awdbg', self.part(name, then).splitlines())
            (f.dir / (name + '.awr')).write_bytes(SAMPLE_AWR.read_bytes())
        return f

    def test_a_long_recordings_parts_are_all_there_and_end(self):
        """RECORDER-150-COMMAND-PARTS-77 (round 2): one run follows a long recording's parts (aw_script.c AW_ScriptGoOn),
        so the library holds every next part its parts name, each a recorded macro, and the links end at a last part:
        parts that name each other would run for ever (the game refuses the revisit at its run as well)."""
        a, b, c = ('mechanics/tooling/long', 'mechanics/tooling/long-002', 'mechanics/tooling/long-003')
        self.assertEqual(self.chain((a, b), (b, c), (c, None)).check(), [])
        # a missing next part: refused in the library, accepted in a partial one (an import of the parts one by one)
        for parts in (((a, b),), ((a, b), (c, None)), ((a, b), (b, c))):
            f = self.chain(*parts)
            missing = [x for x in f.check() if 'is not in the library' in x]
            self.assertEqual(len(missing), 1, f.check())
            self.assertEqual(f.check(partial=True), [], parts)
        # a next part that is no recorded macro
        f = self.chain((a, b)).add(b + '.awdbg', GOOD)
        self.assertRefused(f.check(), 'its next part %s is not a recorded macro' % b)
        # A -> B -> A, and a ring of three: refused once each, partial or not
        for parts, ring in ((((a, b), (b, a)), '%s -> %s -> %s' % (a, b, a)),
                            (((a, b), (b, c), (c, a)), '%s -> %s -> %s -> %s' % (a, b, c, a)),
                            (((b, c), (c, b), (a, b)), '%s -> %s -> %s' % (b, c, b))):
            for partial in (False, True):
                errors = self.chain(*parts).check(partial=partial)
                rounds = [x for x in errors if 'its parts go round' in x]
                self.assertEqual(len(rounds), 1, errors)
                self.assertIn('its parts go round: ' + ring + ' (', rounds[0])
        # longer than one run goes through (aw_script.h AW_SCRIPT_FILES_MAX, here 2)
        with mock.patch.object(ml, 'PARTS_MAX', 2):
            self.assertRefused(self.chain((a, b), (b, c), (c, None)).check(), 'its parts run through 3 files, over '
                                                                              'the 2 one run goes through')
            self.assertEqual(self.chain((a, b), (b, None)).check(), [])

    def test_the_parts_limit_is_the_games(self):
        """The library's PARTS_MAX is the recorder's most parts and the most files one script run goes through"""
        rules = (SRC / 'aw_macro_rules.h').read_text(encoding='utf-8')
        script = (SRC / 'aw_script.h').read_text(encoding='utf-8')
        self.assertEqual(int(re.search(r'#define AW_MACRO_PARTS_MAX ([0-9]+)', rules).group(1)), ml.PARTS_MAX)
        self.assertEqual(int(re.search(r'#define AW_SCRIPT_FILES_MAX ([0-9]+)', script).group(1)), ml.PARTS_MAX)
        # the recorder holds the two equal where it includes both (a compile-time check)
        self.assertIn('AW_SCRIPT_FILES_MAX==AW_MACRO_PARTS_MAX', (SRC / 'aw_recorder.c').read_text(encoding='utf-8'))

    def test_import_renames_a_parts_next_part(self):
        f = Fixture(self).add('smoke/ok.awdbg', GOOD)
        source = self.game_folder()
        text = source.read_text(encoding='utf-8')
        text = text.replace('(docs/GAME_RECORDER.md, macros).\n', '(docs/GAME_RECORDER.md, macros).\n# Part 1 of the '
                            'recording mechanics/census-door; it goes on in mechanics/census-door-002.\n')
        source.write_text(text + 'dbg recorder next mechanics/census-door mechanics/census-door-002\n',
                          encoding='utf-8', newline='\n')
        ml.import_recorded(ml.Library(ROOT, library=f.dir), source, feature='doors-travel')
        out = (f.dir / 'mechanics/doors-travel/census-door.awdbg').read_text(encoding='utf-8')
        self.assertIn('# Part 1 of the recording mechanics/doors-travel/census-door; it goes on in '
                      'mechanics/doors-travel/census-door-002.\n', out)
        self.assertTrue(out.endswith('dbg recorder next mechanics/doors-travel/census-door '
                                     'mechanics/doors-travel/census-door-002\n'), out[-200:])
        self.assertNotIn('mechanics/census-door', out)
        # imported alone, as a partial library has it; the library itself waits for its next part
        self.assertEqual(ml.Library(ROOT, library=f.dir, partial=True).check(), [])
        missing = [x for x in ml.Library(ROOT, library=f.dir).check() if 'census-door' in x]
        self.assertEqual(len(missing), 1, missing)
        self.assertIn('census-door.awdbg: its next part mechanics/doors-travel/census-door-002 is not in the library',
                      missing[0])
        # its second part: renamed as the first, its own next part too
        second = source.with_name('census-door-002.awdbg')
        body = text.replace('mechanics/census-door', 'mechanics/census-door-002').replace(
            'census-door.awr', 'census-door-002.awr').replace(
            '# Part 1 of the recording mechanics/census-door-002; it goes on in mechanics/census-door-002-002.',
            '# Part 2 of the recording mechanics/census-door; it goes on in mechanics/census-door-003.')
        second.write_text(body + 'dbg recorder next mechanics/census-door-002 mechanics/census-door-003\n',
                          encoding='utf-8', newline='\n')
        second.with_suffix('.awr').write_bytes(SAMPLE_AWR.read_bytes())
        ml.import_recorded(ml.Library(ROOT, library=f.dir), second, feature='doors-travel')
        out = (f.dir / 'mechanics/doors-travel/census-door-002.awdbg').read_text(encoding='utf-8')
        self.assertIn('# Part 2 of the recording mechanics/doors-travel/census-door; it goes on in '
                      'mechanics/doors-travel/census-door-003.\n', out)
        self.assertTrue(out.endswith('dbg recorder next mechanics/doors-travel/census-door-002 '
                                     'mechanics/doors-travel/census-door-003\n'), out[-200:])
        # a third part that names the second again: its parts would go round, nothing is written
        third = source.with_name('census-door-003.awdbg')
        body = text.replace('mechanics/census-door', 'mechanics/census-door-003').replace(
            'census-door.awr', 'census-door-003.awr').replace(
            '# Part 1 of the recording mechanics/census-door-003; it goes on in mechanics/census-door-003-002.',
            '# Part 3 of the recording mechanics/census-door; it goes on in mechanics/census-door-002.')
        third.write_text(body + 'dbg recorder next mechanics/census-door-003 mechanics/census-door-002\n',
                         encoding='utf-8', newline='\n')
        third.with_suffix('.awr').write_bytes(SAMPLE_AWR.read_bytes())
        with self.assertRaises(ml.MacroError) as refused:
            ml.import_recorded(ml.Library(ROOT, library=f.dir), third, feature='doors-travel')
        self.assertIn('its parts would go round: mechanics/doors-travel/census-door-003 -> '
                      'mechanics/doors-travel/census-door-002 -> mechanics/doors-travel/census-door-003',
                      str(refused.exception))
        self.assertFalse((f.dir / 'mechanics/doors-travel/census-door-003.awdbg').exists())
        # its last part: the three parts end, and the library passes
        third.write_text(body.replace('; it goes on in mechanics/census-door-002.', ', its last.'), encoding='utf-8',
                         newline='\n')
        ml.import_recorded(ml.Library(ROOT, library=f.dir), third, feature='doors-travel')
        out = (f.dir / 'mechanics/doors-travel/census-door-003.awdbg').read_text(encoding='utf-8')
        self.assertIn('# Part 3 of the recording mechanics/doors-travel/census-door, its last.\n', out)
        self.assertNotIn('dbg recorder next', out)
        self.assertEqual(ml.Library(ROOT, library=f.dir).check(), [])

    def game_folder(self, steps=(), feature=True):
        """A session's game folder with the sample as the game writes it: awdbg/mechanics/census-door.awdbg and .awr."""
        game = Path(tempfile.mkdtemp(prefix='macro-game-'))
        self.addCleanup(shutil.rmtree, game, True)
        text = SAMPLE.read_text(encoding='utf-8').replace(SAMPLE_NAME, 'mechanics/census-door').replace(
            'recorded_sample.awr', 'census-door.awr')
        if not feature:
            text = text.replace('#% feature: tooling\n', '')
        text = text.replace('echo recorded sample\n', 'echo recorded sample\n' + ''.join(s + '\n' for s in steps))
        (game / 'awdbg/mechanics').mkdir(parents=True)
        (game / 'awdbg/mechanics/census-door.awdbg').write_text(text, encoding='utf-8', newline='\n')
        (game / 'awdbg/mechanics/census-door.awr').write_bytes(SAMPLE_AWR.read_bytes())
        return game / 'awdbg/mechanics/census-door.awdbg'

    def test_import_from_a_game_folder(self):
        f = Fixture(self).add('smoke/ok.awdbg', GOOD)
        lib = ml.Library(ROOT, library=f.dir)
        report = ml.import_recorded(lib, self.game_folder(['dbg tp seyda', 'waitfor loaded timeout 60']),
                                    feature='doors-travel')
        self.assertIn('imported mechanics/doors-travel/census-door', report[0])
        text = (f.dir / 'mechanics/doors-travel/census-door.awdbg').read_text(encoding='utf-8')
        self.assertIn('#% what: A format sample of a recorded macro, written by the recorder\'s own code from a test '
                      'fixture\n#% feature: doors-travel\n', text)
        self.assertIn('#% recording: census-door.awr\n', text)
        self.assertIn('#% shortcuts: teleport\n', text)
        self.assertIn('#% level: A\n', text)   # a teleport on the feature under test: A at most
        self.assertIn('dbg recorder frames mechanics/doors-travel/census-door 3 5\nwaitfor line Recorder: '
                      'mechanics/doors-travel/census-door frames 3-5 done timeout 61\n', text)
        self.assertIn('# census-door.awr beside it;', text)
        self.assertNotIn('mechanics/census-door', text)
        self.assertEqual((f.dir / 'mechanics/doors-travel/census-door.awr').read_bytes(), SAMPLE_AWR.read_bytes())
        self.assertEqual(ml.Library(ROOT, library=f.dir).check(), [])
        # again: refused unless replaced; a new name and type
        with self.assertRaises(ml.MacroError) as caught:
            ml.import_recorded(ml.Library(ROOT, library=f.dir), self.game_folder(), feature='doors-travel')
        self.assertIn('--replace', str(caught.exception))
        report = ml.import_recorded(ml.Library(ROOT, library=f.dir), self.game_folder(), kind_type='routes',
                                    name='census_walk', feature='doors-travel')
        self.assertIn('imported routes/census_walk', report[0])
        text = (f.dir / 'routes/census_walk.awdbg').read_text(encoding='utf-8')
        self.assertIn('#% level: B\n', text)
        self.assertIn('#% shortcuts: none\n', text)
        self.assertEqual(ml.Library(ROOT, library=f.dir).check(), [])

    def test_import_refuses(self):
        lib = ml.Library(ROOT, library=Fixture(self).add('smoke/ok.awdbg', GOOD).dir)
        for args, words in (
                (dict(source=self.game_folder(feature=False)), 'the feature it tests: --feature KEY'),
                (dict(source=self.game_folder(), feature='no-such-row'), 'feature no-such-row names no row'),
                (dict(source=self.game_folder(['dbg script run x'])), "a script inside a script"),
                (dict(source=self.game_folder(), name='ok', kind_type='gym'), 'the short name ok is smoke/ok'),
                (dict(source=self.game_folder(), kind_type='Gym'), 'is not a library name'),
                (dict(source=ROOT / 'tests/macros/smoke/in_play.awdbg'), 'is not a recorded macro')):
            with self.subTest(args=args), self.assertRaises(ml.MacroError) as caught:
                ml.import_recorded(lib, **args)
            self.assertIn(words, str(caught.exception))
        self.assertEqual(sorted(p.relative_to(lib.base).as_posix() for p in lib.base.rglob('*') if p.is_file()),
                         ['smoke/ok.awdbg'])   # nothing written

    def test_import_lists_both_files_for_the_release(self):
        root = Path(tempfile.mkdtemp(prefix='macro-root-'))
        self.addCleanup(shutil.rmtree, root, True)
        (root / 'tools').mkdir()
        listing = root / 'tools/release-files.json'
        listing.write_text(json.dumps(['README.md', 'tests/macros/gym/a.awdbg', 'tests/macros/smoke/z.awdbg',
                                       'tools/x.py'], indent=1) + '\n', encoding='utf-8', newline='\n')
        self.assertEqual(ml.list_release_files(root, ['tests/macros/routes/r.awr', 'tests/macros/routes/r.awdbg']),
                         ['tests/macros/routes/r.awdbg', 'tests/macros/routes/r.awr'])
        self.assertEqual(listing.read_text(encoding='utf-8'), json.dumps(
            ['README.md', 'tests/macros/gym/a.awdbg', 'tests/macros/routes/r.awdbg', 'tests/macros/routes/r.awr',
             'tests/macros/smoke/z.awdbg', 'tools/x.py'], indent=1) + '\n')
        self.assertEqual(ml.list_release_files(root, ['tests/macros/routes/r.awdbg']), [])

    def test_a_recording_ships_as_source_text(self):
        import release
        self.assertEqual(ml.RECORDING_MAX, release.text_limit('tests/macros/routes/x.awr'))
        # and the route presets beside the library (tests/macros/waypoints, DBG-READMAP-ROUTE-77)
        self.assertEqual(set(release.MACRO_LIBRARY_SUFFIXES), set(ml.SUFFIXES) | {ml.RECORDING, ml.WAYPOINT_EXT})
        self.assertIn('tests/macros/mechanics/tooling/recorded_sample.awr', release.allowed_files(ROOT))
        self.assertIn('tests/macros/waypoints/seyda_neen_to_pelagiad.awpoint', release.allowed_files(ROOT))


class StepRuleTests(unittest.TestCase):
    """The Python step rules against the C rules (engine/aga/src/aw_exec_rules.c AW_ExecAddStep), line by line."""
    CASES = [
        ['echo a; echo b', 'echo "a; b"', 'cmd echo', 'awbatch x', 'dbgscript run x', 'dbg script run x',
         'DBG Script x', 'call x', 'on death call x', 'echo a | b', 'echo a >> b', 'echo\ttab'],
        ['retry 1 echo', 'retry 2 echo', 'retry 99 echo', 'retry 100 echo', 'retry 2.5 echo', 'retry 3 if loaded',
         'retry 3 sleep 1', 'retry 3', 'retry x echo'],
        ['sleep 0', 'sleep 0.5', 'sleep 3600', 'sleep 3601', 'sleep 1 2', 'sleep', 'sleep -1'],
        ['waitfor loaded', 'waitfor loaded timeout 5', 'waitfor loaded x', 'assert loaded timeout 5',
         'waitfor map', 'waitfor map a b', 'waitfor map seyda', 'waitfor screen game timeout 3600',
         'waitfor screen game timeout 3601', 'waitfor line a b c timeout 5', 'waitfor line ""', 'waitfor line "a b"',
         'waitfor clock 23:59', 'waitfor clock 24:00', 'waitfor clock 9:30', 'waitfor health > 5',
         'waitfor health => 5', 'waitfor health > -5', 'waitfor health == 5', 'waitfor health > 1234567890',
         'waitfor item gold_001 >= 100', 'waitfor item >= 100', 'waitfor journal a b c = 10', 'waitfor nothing x',
         'waitfor hostile', 'waitfor hostile now', 'waitfor dead fargoth', 'waitfor target "Fargoth"',
         'assert bounty < 1', 'assert magicka != 0.5', 'waitfor fatigue > 1.2.3'],
        ['assert health >= 100%', 'waitfor fatigue > 50% timeout 20', 'assert magicka < 12.5%', 'assert health > %',
         'assert health > 5%%', 'assert health > x%', 'assert bounty < 5%', 'assert item gold_001 >= 5%',
         'assert skill athletics > 5%', 'assert health >= 100 %'],
        ['else', 'end', 'if loaded', 'else', 'else', 'end', 'end x', 'endif'],
        ['until loaded tries 5', 'until loaded', 'echo x', 'end', 'until loaded tries 0', 'until loaded tries 100',
         'until loaded timeout 5', 'until map seyda tries 2', 'retry 2 echo', 'end'],
        ['if loaded', 'if loaded', 'if loaded', 'if loaded', 'if loaded', 'if loaded', 'if loaded', 'if loaded',
         'if loaded', 'until loaded'],
        ['x' * 255, 'x' * 256, '   ', 'echo ' + 'w ' * 20],
        ['waitfor skill Light Armor >= 30 timeout 5', 'assert attribute strength > 50', 'until skill athletics = 40',
         'end', 'waitfor skill >= 30', 'if skill light armor 30', 'assert attribute strength', 'waitfor skill x >= -1'],
    ]
    DRIVER = r'''
#include <stdio.h>
#include <string.h>
#include "aw_exec_rules.h"
static aw_exec_batch_t b;
int main(void){
    char line[2048],why[256];int fresh=1;
    while(fgets(line,sizeof(line),stdin)){
        size_t n=strlen(line);
        while(n && (line[n-1]=='\n' || line[n-1]=='\r'))line[--n]=0;
        if(!strcmp(line,"@@")){fresh=1;continue;}
        if(fresh){AW_ExecBatchInit(&b,"t","file");fresh=0;}
        why[0]=0;
        if(AW_ExecAddStep(&b,line,why,sizeof(why)))printf("OK\n");else printf("NO %s\n",why);
    }
    return 0;
}
'''

    def python_verdicts(self):
        out = []
        for group in self.CASES:
            walk = ml.Walk()
            for line in group:
                try:
                    rec = ml.parse_step(line)
                    walk.add(rec)
                    out.append('OK')
                except ml.StepError as e:
                    out.append('NO ' + str(e))
        return out

    def test_the_python_rules_refuse_what_they_should(self):
        got = {}
        for line, verdict in zip([l for g in self.CASES for l in g], self.python_verdicts()):
            got.setdefault(line, verdict)     # the first time a line is seen (a later one may be inside a block)
        for line in ('echo a; echo b', 'cmd echo', 'dbg script run x', 'retry 100 echo', 'sleep 0',
                     'waitfor health => 5', 'x' * 256):
            self.assertTrue(got[line].startswith('NO'), line)
        for line in ('echo "a; b"', 'retry 2 echo', 'waitfor line a b c timeout 5', 'waitfor journal a b c = 10',
                     'waitfor skill Light Armor >= 30 timeout 5', 'assert attribute strength > 50'):
            self.assertEqual(got[line], 'OK', line)
        for line in ('waitfor skill >= 30', 'if skill light armor 30', 'assert attribute strength'):
            self.assertTrue(got[line].startswith('NO'), line)
        # the skill's name as written, its words kept (the repeat's target of the macro recorder)
        self.assertEqual(ml.parse_step('waitfor skill Light Armor >= 30 timeout 5')['condition'],
                         {'cond': 'skill', 'arg': 'Light Armor', 'op': '>=', 'number': 30.0})

    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
    def test_the_python_rules_agree_with_the_executor(self):
        work = Path(tempfile.mkdtemp(prefix='macro-rules-'))
        self.addCleanup(shutil.rmtree, work, True)
        (work / 'driver.c').write_text(self.DRIVER, encoding='utf-8')
        subprocess.run(['cc', '-std=gnu99', '-O0', '-I', str(SRC), str(work / 'driver.c'), str(SRC / 'aw_exec_rules.c'),
                        '-o', str(work / 'rules')], check=True)
        lines = []
        for group in self.CASES:
            lines += group + ['@@']
        # every step of the real library (its macros' lines in place), each .awdbg file in the parts the executor
        # sends it in (aw_script.c fill_part: up to 64 steps, never cutting a block), each part one batch
        lib = ml.Library(ROOT)
        library = []
        for e in lib.entries.values():
            if e['format'] == 'awdbg' and not e['header'].get('args'):
                cut = []
                lib.parts(e, lib.expand(e, []), [], cut)
                self.assertEqual(sum(len(p) for p in cut), len(lib.expand(e, [])), e['name'])
                for steps in cut:
                    library.append(steps)
                    lines += steps + ['@@']
        run = subprocess.run([str(work / 'rules')], input='\n'.join(lines) + '\n', capture_output=True, text=True,
                             check=True)
        native = run.stdout.splitlines()
        mine = self.python_verdicts()
        for steps in library:
            walk = ml.Walk()
            for line in steps:
                rec = ml.parse_step(line)
                walk.add(rec)
                mine.append('OK')
        cases = [l for g in self.CASES for l in g] + [l for s in library for l in s]
        self.assertEqual(len(native), len(cases))
        for line, py, c in zip(cases, mine, native):
            self.assertEqual(py.split(' ')[0], c.split(' ')[0], '%r: python %r, executor %r' % (line, py, c))


class RunPathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = ml.Library(ROOT)
        import engine_smoke
        cls.probe = engine_smoke.PROBE

    def test_an_awdbg_entry_goes_with_its_macros_and_runs_by_name(self):
        text, start = self.lib.session_text('gym/security_session')
        self.assertIsNone(start)
        lines = text.split('\n')
        files = {}
        i = 0
        while i < len(lines):
            m = re.match(r'^awdbg (\S+) ([0-9]+)$', lines[i])
            if m:
                files[m.group(1)] = lines[i + 1:i + 1 + int(m.group(2))]
                i += 1 + int(m.group(2))
                continue
            i += 1
        self.assertEqual(sorted(files), ['gym/security_both', 'gym/security_session'])
        for name, body in files.items():
            self.assertEqual('\n'.join(body) + '\n', (ROOT / ml.LIBRARY / (name + '.awdbg')).read_text(encoding='utf-8'))
        self.assertIn('script gym/security_session timeout 1800', lines)
        self.assertIn('batch macroexpect timeout 60', lines)

    def test_a_pointer_runs_its_file_as_it_stands(self):
        text, start = self.lib.session_text('mechanics/owned-things/census_tray')
        self.assertEqual(start, 'seyda')
        self.assertTrue(text.endswith((ROOT / 'tests/sessions/census_tray.txt').read_text(encoding='utf-8')))

    def test_journeys_stacks_and_macros_go_through_the_plan(self):
        for name, why in (('routes/journey_opening', 'plan'), ('smoke/checkup', 'plan'),
                          ('gym/security_both', 'never run alone')):
            with self.assertRaises(ml.MacroError) as caught:
                self.lib.session_text(name)
            self.assertIn(why, str(caught.exception))
        runs = self.lib.plan('regression/WANDER-DOOR-RULE-66')
        self.assertEqual([r['runner'] for r in runs], ['journey'])
        self.assertEqual(runs[0]['steps'], [9])
        self.assertEqual(runs[0]['commands'][-1]['argv'][-2:], ['--steps', '9'])
        runs = self.lib.plan('smoke/checkup')
        self.assertEqual([r['runner'] for r in runs], ['dbgscript', 'lookbook'])
        self.assertEqual(runs[1]['page'].split(','), ['HELD-LIGHT-IN-HAND', 'MENU-COLOURS-GAME-PALETTE', 'ROBE-WORN',
                                                      'TELEPORT-ARRIVALS'])

    def test_a_recorded_macro_goes_with_its_recording(self):
        text, start = self.lib.session_text('mechanics/tooling/recorded_sample')
        self.assertIsNone(start)
        lines = text.split('\n')
        at = lines.index('awrec mechanics/tooling/recorded_sample %d' % len(SAMPLE_AWR.read_text(encoding='ascii')
                                                                             .splitlines()))
        self.assertGreater(at, lines.index('awdbg mechanics/tooling/recorded_sample %d' % len(
            SAMPLE.read_text(encoding='utf-8').splitlines())))
        body = lines[at + 1:at + 1 + int(lines[at].split()[2])]
        self.assertEqual('\n'.join(body) + '\n', SAMPLE_AWR.read_text(encoding='ascii'))
        # RECORDED-SAMPLE-RUN-BY-ITS-STEPS-74: the sample's recording holds no save, so its own begin step, run alone,
        # is refused (aw_recorder.c run_begin); it runs as the recorder's repeat from where the player stands, judged by
        # the repeat's result line (the v0.0.74-dev8 wave ran it by its steps)
        self.assertNotIn('script mechanics/tooling/recorded_sample timeout 121', lines)
        at = lines.index('cmd dbg recorder repeat mechanics/tooling/recorded_sample here')
        self.assertEqual(lines[at - 1], 'mark')
        self.assertEqual(lines[at + 1], 'saw 121 RECORDER RESULT repeat mechanics/tooling/recorded_sample: 1 of 1 '
                                        'passes match')
        # a recording that holds its save runs by its steps, its begin loading the save
        from unittest import mock
        with mock.patch.object(ml.Library, 'recording_saved', return_value=True):
            lines = self.lib.session_text('mechanics/tooling/recorded_sample')[0].split('\n')
        self.assertIn('script mechanics/tooling/recorded_sample timeout 121', lines)
        self.assertNotIn('cmd dbg recorder repeat mechanics/tooling/recorded_sample here', lines)
        self.assertFalse(self.lib.recording_saved(self.lib.get('mechanics/tooling/recorded_sample')))

    def test_the_verdict_of_some_steps_of_a_journey(self):
        judge = 'PASS step 1 (the opening): a\nFAIL step 2 (the hall): b\nPASS step 9 (a door): c\nJOURNEY RESULT FAIL'
        self.assertTrue(ml.verdict([9], judge)[0])
        self.assertTrue(ml.verdict([1, 9], judge)[0])
        self.assertFalse(ml.verdict([2], judge)[0])
        self.assertFalse(ml.verdict([5], judge)[0])

    @classmethod
    def probe_loop(cls):
        import engine_smoke
        probe = engine_smoke.PROBE
        return probe[probe.index('while IFS= read -r line <&3'):probe.index('done 3< $R/script.txt')]

    def test_the_session_words_are_the_probes(self):
        loop = self.probe_loop()
        words = set(re.findall(r'^\s+([a-z]+)(?:\\ \*)?\)', loop, re.M))
        self.assertTrue({'awdbg', 'awrec', 'script', 'until', 'batch'} <= words)
        for name in ('smoke/in_play', 'gym/security_session', 'mechanics/tooling/recorded_sample'):
            text, _ = self.lib.session_text(name)
            lines, i = text.split('\n'), 0
            while i < len(lines):
                w = lines[i].split(' ')[0]
                if w in ('awdbg', 'awrec'):
                    i += 1 + int(lines[i].split()[2])
                    continue
                if w == 'batch':
                    i = lines.index('end', i) + 1
                    continue
                if lines[i] and not lines[i].startswith('#'):
                    self.assertIn(w, words, lines[i])
                i += 1

    def test_the_harness_takes_a_macro_by_name(self):
        import engine_smoke
        src = (ROOT / 'tools/engine_smoke.py').read_text(encoding='utf-8')
        self.assertIn("ap.add_argument('--macro'", src)
        self.assertIn("lib = macro_library.Library()", src)
        self.assertIn("lib.session_text(args.macro, saves=args.saves_in, equiv=args.equiv)", src)
        with self.assertRaises(SystemExit), contextlib.redirect_stdout(io.StringIO()) as shown:
            engine_smoke.main(['--help'])
        self.assertIn('--macro NAME', shown.getvalue())

    @unittest.skipIf(os.name == 'nt', 'the probe is a POSIX shell script')
    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_the_probe_writes_the_files_and_judges_the_run(self):
        block = self.probe[self.probe.index('# MACRO-STEPS-BEGIN'):self.probe.index('# MACRO-STEPS-END')]
        stubs = r'''
R=$1; K=1
log(){ echo "LOG $*"; }
finish(){ echo "FINISH $*"; exit 0; }
alive(){ return 0; }
shot(){ echo "SHOT $1"; }
st(){ echo x; }
clines(){ n=$(wc -l < $R/awctl/console.log 2>/dev/null); echo "${n:-0}" | tr -d ' '; }
since(){ tail -n +$((${1:-0}+1)) $R/awctl/console.log 2>/dev/null; }
rc(){ echo "$1" >> $R/sent
  case "$1" in
    "dbgscript run smoke/ok") printf 'dbgscript smoke/ok.awdbg started: 1 steps from X\ndbgscript smoke/ok.awdbg done: completed (1 of 1 steps ended, 0 not completed) in 0.1 s\n' >> $R/awctl/console.log;;
    "dbgscript run smoke/bad"*) printf 'dbgscript smoke/bad.awdbg refused: an empty step (nothing of it runs)\n' >> $R/awctl/console.log;;
    "dbgscript run smoke/fail --continue") printf 'dbgscript smoke/fail.awdbg done: failed (1 of 2 steps ended, 1 not completed) in 1 s\n' >> $R/awctl/console.log;;
    "dbgscript run smoke/file") printf 'dbgscript smoke/file.awdbg started\nend\n' > $R/awctl/smoke-file.awdbg.result
      printf 'dbgscript smoke/file.awdbg done: completed (2 of 2 steps ended, 0 not completed) in 2 s\n' >> $R/awctl/smoke-file.awdbg.result;;
    "dbgscript run smoke/twice") again=$((${again:-0}+1))
      if [ $again = 1 ]; then w='completed (2 of 2 steps ended, 0 not completed) in 48.297 s'; else w=$SECOND; fi
      ( [ $again = 1 ] || sleep 2
        printf 'dbgscript smoke/twice.awdbg started\ndbgscript smoke/twice.awdbg done: %s\nend\n' "$w" > $R/awctl/new
        mv $R/awctl/new $R/awctl/smoke-twice.awdbg.result ) & ;;
    "dbgscript run smoke/late") again=$((${again:-0}+1)); l='dbgscript smoke/late.awdbg'; o='completed (2 of 2 steps ended, 0 not completed) in 48.297 s'
      if [ $again = 1 ]; then echo "$l started: 2 steps from X" >> $R/awctl/console.log
        printf '%s started\n%s done: %s\nend\n' "$l" "$l" "$o" > $R/awctl/smoke-late.awdbg.result
      else echo "$l done: $o" >> $R/awctl/console.log
        [ -z "$STARTED" ] || echo "$l started: 2 steps from X" >> $R/awctl/console.log
        [ -n "$NONE" ] || ( sleep 1
          printf '%s started\n%s done: failed (1 of 2 steps ended, 1 not completed) in 9 s\nend\n' "$l" "$l" > $R/awctl/new
          mv $R/awctl/new $R/awctl/smoke-late.awdbg.result ) & fi;;
  esac; }
'''

        def run(script_lines, call):
            work = Path(tempfile.mkdtemp(prefix='macro-probe-'))
            self.addCleanup(shutil.rmtree, work, True)
            (work / 'awctl').mkdir()
            (work / 'logs').mkdir()
            (work / 'awctl/console.log').write_text('', encoding='utf-8')
            (work / 'script.txt').write_text('\n'.join(script_lines) + '\n', encoding='utf-8')
            sh = 'exec 3< "$1/script.txt"\n' + stubs + block + '\n' + call + '\necho DONE\n'
            out = subprocess.run(['sh', '-c', sh, 'probe', str(work)], capture_output=True, text=True, timeout=60)
            return work, out.stdout + out.stderr

        work, out = run(['#% macro 1', '  indented line kept', 'last'], 'awdbg_file smoke/ok 3')
        self.assertIn('LOG awdbg smoke/ok: 3 lines', out)
        self.assertEqual((work / 'awctl/awdbg/smoke/ok.awdbg').read_text(encoding='utf-8'),
                         '#% macro 1\n  indented line kept\nlast\n')
        _, out = run(['one'], 'awdbg_file smoke/ok 3')
        self.assertIn('FINISH FAIL awdbg smoke/ok: the script ended after 1 of its 3 lines', out)
        # a recorded macro's recording goes beside it, as it stands (awrec NAME N)
        work, out = run(['AWR2 3', 'TWFu', 'echo after'], 'awdbg_file mechanics/tooling/x 2 awr')
        self.assertIn('LOG awdbg mechanics/tooling/x: 2 lines in awdbg/mechanics/tooling/x.awr', out)
        self.assertEqual((work / 'awctl/awdbg/mechanics/tooling/x.awr').read_text(encoding='utf-8'), 'AWR2 3\nTWFu\n')
        self.assertIn('awrec\\ *) set -- ${line#awrec }; awdbg_file "$1" "$2" awr;;', self.probe)
        _, out = run([], 'awdbg_file ../etc 1')
        self.assertIn('FINISH FAIL awdbg: not a script name: ../etc', out)
        _, out = run([], 'script_run smoke/ok timeout 30')
        self.assertIn('LOG script smoke/ok: PASS', out)
        self.assertIn('DONE', out)
        _, out = run([], 'script_run smoke/bad')
        self.assertIn('FINISH FAIL script smoke/bad: dbgscript smoke/bad.awdbg refused: an empty step', out)
        work, out = run([], 'script_run smoke/fail continue')
        self.assertIn('FINISH FAIL script smoke/fail: dbgscript smoke/fail.awdbg done: failed', out)
        self.assertEqual((work / 'sent').read_text(encoding='utf-8'), 'dbgscript run smoke/fail --continue\n')
        work, out = run([], 'script_run smoke/file')
        self.assertIn('LOG script smoke/file: PASS', out)
        self.assertTrue((work / 'logs/script-smoke-file.result').is_file())
        # a second run of the same script waits for its own end: the first run's finished file is still there when it
        # starts (SESSION-SCRIPT-STALE-RESULT-79), and the second ends two seconds later, by its file only
        for second, want in (('failed (1 of 2 steps ended, 1 not completed) in 9 s',
                              'FINISH FAIL script smoke/twice: dbgscript smoke/twice.awdbg done: failed (1 of 2'),
                             ('completed (2 of 2 steps ended, 0 not completed) in 9 s',
                              'LOG script smoke/twice: dbgscript smoke/twice.awdbg done: completed (2 of 2 steps '
                              'ended, 0 not completed) in 9 s')):
            work, out = run([], "SECOND='%s'; script_run smoke/twice; script_run smoke/twice" % second)
            self.assertIn(want, out)
            self.assertEqual(out.count('in 48.297 s'), 1, out)
            kept = sorted((work / 'awctl').glob('smoke-twice.awdbg.result.before-*'))
            self.assertEqual(len(kept), 1)
            self.assertIn('48.297', kept[0].read_text(encoding='utf-8'))
        # a third run, the console no further than at the second: both earlier results are kept, each under its own name
        work, out = run([], "SECOND='completed (2 of 2 steps ended, 0 not completed) in 9 s'; script_run smoke/twice; "
                            'script_run smoke/twice; script_run smoke/twice')
        self.assertEqual(out.count('LOG script smoke/twice: PASS'), 3, out)
        kept = sorted((work / 'awctl').glob('smoke-twice.awdbg.result.before-*'))
        self.assertEqual(sorted('48.297' in k.read_text(encoding='utf-8') for k in kept), [False, True])
        # the first run's done line reaches the console only after the second run was sent, with and without the second's
        # own started line: the second is still judged by its new result file, and without one it has no end
        for started in ('', '1'):
            work, out = run([], "STARTED='%s'; script_run smoke/late; script_run smoke/late" % started)
            self.assertEqual(out.count('LOG script smoke/late: PASS'), 1, out)
            self.assertIn('FINISH FAIL script smoke/late: dbgscript smoke/late.awdbg done: failed (1 of 2', out)
            self.assertIn('failed (1 of 2', (work / 'logs/script-smoke-late.result').read_text(encoding='utf-8'))
            _, out = run([], "STARTED='%s'; NONE=1; script_run smoke/late; sleep(){ :; }; script_run smoke/late timeout 1"
                         % started)
            self.assertIn('FINISH FAIL script smoke/late: no end in', out)
        _, out = run([], 'K=0; script_run smoke/silent timeout 1')
        self.assertIn('FINISH FAIL script smoke/silent: no end in', out)
        _, out = run([], 'script_run smoke/ok sometimes')
        self.assertIn('FINISH FAIL script smoke/ok: not an option: sometimes', out)


class SaveStartTests(unittest.TestCase):
    """A waypoint: an entry that starts from a save another entry leaves (start: save NAME from ENTRY; the other's
    saves row). The harness keeps a run's saves (tools/engine_smoke.py --saves-out, RUN/saves) and writes them into
    the next run (--saves-in); the session loads the character's quicksave before the script runs."""

    def setUp(self):
        self.fix = Fixture(self)
        # its New Game first: the debug start has no character to save (quicksave_character_problems)
        self.fix.add('smoke/leaves.awdbg', head(saves='here', start='map seyda', kind='debug-intervention',
                                                shortcuts='character-preset') + ['dbg aw hors 0', 'aw_quicksave'])
        self.fix.add('smoke/waypoint.awdbg', head(start='save here from smoke/leaves') + ['echo from the save'])
        self.lib = ml.Library(ROOT, library=self.fix.dir)
        self.assertEqual(self.fix.check(), [])

    def saves(self, *folders):
        d = Path(tempfile.mkdtemp(prefix='saves-'))
        self.addCleanup(shutil.rmtree, d, True)
        for name, files in folders:
            (d / name).mkdir()
            for f in files:
                (d / name / f).write_bytes(b'AWS')
        return d

    def test_the_waypoint_loads_the_newest_characters_quicksave_first(self):
        d = self.saves(('p5c144bf4', ['m00a.aws', 'a01a.aws']), ('p0000ffff', ['m00a.aws']), ('loose', []),
                       ('p5c144bf5', ['m00b.aws', 'name.txt']))
        text, start = self.lib.session_text('smoke/waypoint', saves=d)
        self.assertIsNone(start)
        lines = text.split('\n')
        at = [lines.index(l) for l in ('until loaded 180', 'mark', 'cmd aw_quickload p5c144bf5 0',
                                       'saw 300 Game restored', 'until loaded 300', 'script smoke/waypoint timeout 60')]
        self.assertEqual(at, sorted(at))
        self.assertIn('the save here, left by a run of smoke/leaves', text)
        # every word of it is one the harness's probe reads
        words = set(re.findall(r'^\s+([a-z]+)(?:\\ \*)?\)', RunPathTests.probe_loop(), re.M))
        for line in lines[at[0]:]:
            if line and not line.startswith('#'):
                self.assertIn(line.split(' ')[0], words, line)

    def test_no_saves_no_character_or_no_quicksave_is_refused(self):
        with self.assertRaises(ml.MacroError) as caught:
            self.lib.session_text('smoke/waypoint')
        self.assertIn('--saves DIR', str(caught.exception))
        for folders, said in (((), 'no saved character'), ((('loose', ['m00a.aws']),), 'no saved character'),
                              ((('p00000010', ['m00a.aws']), ('p00000020', ['a01a.aws'])),
                               'p00000020 in %s has no quicksave')):
            d = self.saves(*folders)
            with self.assertRaises(ml.MacroError) as caught:
                self.lib.session_text('smoke/waypoint', saves=d)
            self.assertIn(said.replace('%s', str(d)), str(caught.exception))
        self.assertEqual(ml.save_character(self.saves(('p00000010', ['m00b.aws']))), 'p00000010')
        with self.assertRaises(ml.MacroError) as caught:
            self.lib.session_text('smoke/leaves', saves=self.saves(('p00000010', ['m00a.aws'])))
        self.assertIn('not from a save', str(caught.exception))

    def test_the_plan_keeps_and_hands_on_the_saves(self):
        leaves = self.lib.plan('smoke/leaves')[0]['commands'][0]['argv']
        self.assertIn('--saves-out', leaves)
        self.assertNotIn('--saves-in', leaves)
        argv = self.lib.plan('smoke/waypoint')[0]['commands'][0]['argv']
        self.assertEqual(argv[argv.index('--saves-in') + 1], '{saves}')
        self.assertNotIn('--saves-out', argv)
        self.assertNotIn('--map', argv)

    def test_a_save_nobody_leaves_is_a_broken_reference(self):
        self.fix.add('smoke/orphan.awdbg', head(start='save elsewhere from smoke/leaves') + ['echo x'])
        self.assertTrue(any('smoke/orphan.awdbg: start save elsewhere from smoke/leaves' in e
                            for e in self.fix.check()))


class NamedSaveStartTests(unittest.TestCase):
    """A named waypoint save: ENTRY writes saves/files/NAME.aws (dbg savegame file NAME, by call
    mechanics/saves/console_named_save NAME), its saves row names exactly the files it writes, and an entry with
    start: save file NAME from ENTRY has the session load that file by its name. The form decides: the quicksave form
    never loads a file that is there, the file form never the quicksave or a file of another name."""

    saves = SaveStartTests.saves

    def setUp(self):
        SaveStartTests.setUp(self)
        # the library's own macro
        self.fix.add('mechanics/saves/console_named_save.awdbg',
                     (ROOT / 'tests/macros/mechanics/saves/console_named_save.awdbg').read_text(encoding='utf-8')
                     .splitlines())
        self.fix.add('smoke/leavesfile.awdbg', head(saves='kept_here', start='map seyda', kind='debug-intervention',
                                                    shortcuts='character-preset')
                     + ['dbg aw hors 0', 'call mechanics/saves/console_named_save kept_here'])
        self.fix.add('smoke/fromfile.awdbg', head(start='save file kept_here from smoke/leavesfile')
                     + ['echo from the file'])
        self.lib = ml.Library(ROOT, library=self.fix.dir)
        self.assertEqual(self.fix.check(), [])

    def test_the_file_form_is_read_and_its_name_is_the_games(self):
        self.assertEqual(ml.parse_start('save file sinnammu_asked from quests/main/x'),
                         {'kind': 'save', 'save': 'sinnammu_asked', 'from': 'quests/main/x', 'file': True})
        self.assertEqual(ml.parse_start('save sinnammu_asked from quests/main/x'),
                         {'kind': 'save', 'save': 'sinnammu_asked', 'from': 'quests/main/x'})
        for bad in ('Sinnammu', 'a.b', 'x' * 25, 'a/b'):
            with self.assertRaises(ml.MacroError) as caught:
                ml.parse_start('save file %s from quests/main/x' % bad)
            self.assertIn('1 to 24 of a-z 0-9 - _', str(caught.exception))
        self.assertEqual(ml.parse_start('save file %s from e' % ('x' * 24))['save'], 'x' * 24)

    def test_the_file_waypoint_loads_its_named_file_by_name(self):
        d = self.saves(('p5c144bf4', ['m00a.aws']), ('files', ['kept_here.aws', 'other.aws']))
        text, start = self.lib.session_text('smoke/fromfile', saves=d)
        self.assertIsNone(start)
        lines = text.split('\n')
        at = [lines.index(l) for l in ('until loaded 180', 'mark', 'cmd dbg loadgame file kept_here',
                                       'saw 300 Game restored', 'until loaded 300', 'script smoke/fromfile timeout 60')]
        self.assertEqual(at, sorted(at))
        self.assertNotIn('aw_quickload', text)
        self.assertIn('the named file saves/files/kept_here.aws', text)
        words = set(re.findall(r'^\s+([a-z]+)(?:\\ \*)?\)', RunPathTests.probe_loop(), re.M))
        for line in lines[at[0]:]:
            if line and not line.startswith('#'):
                self.assertIn(line.split(' ')[0], words, line)
        # the plan hands the kept saves on as for the quicksave form
        argv = self.lib.plan('smoke/fromfile')[0]['commands'][0]['argv']
        self.assertEqual(argv[argv.index('--saves-in') + 1], '{saves}')
        self.assertIn('--saves-out', self.lib.plan('smoke/leavesfile')[0]['commands'][0]['argv'])

    def test_the_form_decides_which_save_is_loaded(self):
        # the file form: its own file or nothing (not the quicksave, not a file of another name)
        for folders in ((('p5c144bf4', ['m00a.aws']),), (('p5c144bf4', ['m00a.aws']), ('files', ['other.aws']))):
            with self.assertRaises(ml.MacroError) as caught:
                self.lib.session_text('smoke/fromfile', saves=self.saves(*folders))
            self.assertIn('holds no files/kept_here.aws', str(caught.exception))
        # the quicksave form: the quicksave, whatever file lies beside it
        text, _ = self.lib.session_text('smoke/waypoint',
                                        saves=self.saves(('p5c144bf4', ['m00a.aws']), ('files', ['here.aws'])))
        self.assertIn('cmd aw_quickload p5c144bf4 0', text)
        self.assertNotIn('loadgame file', text)

    def test_the_saves_row_is_the_named_files_written(self):
        self.assertEqual(self.lib.files_written(self.lib.get('smoke/leavesfile')), {'kept_here'})
        self.assertEqual(self.lib.files_written(self.lib.get('smoke/leaves')), set())
        self.fix.add('smoke/rowother.awdbg', head(saves='two', start='map seyda', kind='debug-intervention',
                                                  shortcuts='character-preset')
                     + ['dbg aw hors 0', 'call mechanics/saves/console_named_save one'])
        self.fix.add('smoke/rowmore.awdbg', head(saves='one, two', start='map seyda', kind='debug-intervention',
                                                 shortcuts='character-preset')
                     + ['dbg aw hors 0', 'call mechanics/saves/console_named_save one'])
        # a file start whose ENTRY leaves only its quicksave
        self.fix.add('smoke/fromquick.awdbg', head(start='save file here from smoke/leaves') + ['echo x'])
        errors = self.fix.check()
        self.assertTrue(any('smoke/rowother.awdbg: its saves row (two) is not the named save files its steps write '
                            '(dbg savegame file one)' in e for e in errors), errors)
        self.assertTrue(any('smoke/rowmore.awdbg: its saves row (one, two)' in e for e in errors), errors)
        self.assertTrue(any('smoke/fromquick.awdbg: start save file here from smoke/leaves: smoke/leaves names it in '
                            'its saves row but writes no named file of it' in e for e in errors), errors)
        self.assertFalse([e for e in errors if 'leavesfile' in e or 'fromfile.awdbg' in e], errors)


FLAP_PLACE ='map bmmeldor cell "Balmora, Meldor: Armorer" interior base local 38 73 17 ref 41661 object Active_De_Bar_Door'


class SweepTests(unittest.TestCase):
    """The seen-in-play sweep list (SEEN-IN-PLAY-SWEEP-73, tests/macros/sweep.json): it names only entries and rows that
    exist, its places and proofs are its entries' own, a row moved to seen in play leaves it, every row not checked in
    play is on it, and a run folder is read into SEEN or NOT SEEN."""

    @classmethod
    def setUpClass(cls):
        cls.lib = ml.Library(ROOT)
        cls.sweep = cls.lib.sweep()
        cls.stages = cls.lib.row_stages()

    def refusals(self, sweep=None, stages=None, coverage=True):
        return ml.sweep_problems(self.lib, json.loads(json.dumps(sweep or self.sweep)), stages or self.stages,
                                 coverage)

    def test_the_list_names_only_entries_and_rows_that_exist(self):
        self.assertTrue(self.sweep and self.sweep['rows'], 'tests/macros/sweep.json')
        self.assertTrue(self.stages, 'docs/complete-game.json unread')
        self.assertEqual(self.refusals(), [])
        for r in self.sweep['rows']:
            e = self.lib.get(r['macro'])
            self.assertIsNotNone(e, r['macro'])
            self.assertEqual(e['header']['feature'], r['row'])
            self.assertIn(r['row'], self.stages)
            self.assertNotIn(self.stages[r['row']][0], ml.SEEN_STAGES, r['row'])
        for r in self.sweep['left']:
            self.assertIn(r['row'], self.stages)
        sweep = json.loads(json.dumps(self.sweep))
        sweep['rows'][0]['macro'] = 'sweep/no_such_entry'
        sweep['left'][0]['row'] = 'no-such-row'
        bad = self.refusals(sweep)
        self.assertTrue(any('sweep/no_such_entry is not in the library' in x for x in bad), bad)
        self.assertTrue(any('no-such-row names no row' in x for x in bad), bad)

    def test_a_row_moved_to_seen_in_play_leaves_the_list(self):
        for at, kind in ((self.sweep['rows'][0], 'seen'), (self.sweep['left'][-1], 'plays')):
            stages = dict(self.stages)
            stages[at['row']] = (kind, stages[at['row']][1])
            bad = self.refusals(stages=stages)
            self.assertTrue(any('row %s has moved to %s: it leaves the sweep list' % (at['row'], kind) in x
                                for x in bad), bad)

    def test_every_row_not_checked_in_play_is_on_the_list(self):
        sweep = json.loads(json.dumps(self.sweep))
        gone = sweep['left'].pop()['row']
        self.assertTrue(any('row %s is not checked in play and not on the list' % gone in x
                            for x in self.refusals(sweep)))
        sweep['left'].append({'row': sweep['rows'][0]['row'], 'why': 'Named twice on purpose by this test.'})
        self.assertTrue(any('is on the list twice' in x for x in self.refusals(sweep)))
        self.assertFalse(any('not checked in play' in x for x in self.refusals(sweep, coverage=False)))

    def test_a_place_or_proof_that_is_not_the_entrys_is_refused(self):
        sweep = json.loads(json.dumps(self.sweep))
        row = sweep['rows'][0]
        row['place'] = re.sub(r' ref ([0-9]+)', lambda m: ' ref %d' % (int(m.group(1)) + 1), row['place'])
        row['proof'] = ['waitfor line "not in the entry" timeout 1', 'dbg tp id fargoth 1']
        bad = self.refusals(sweep)
        self.assertTrue(any('is not one of entry' in x for x in bad), bad)
        self.assertTrue(any('is not a step of entry' in x for x in bad), bad)
        self.assertTrue(any('is not a waitfor or assert step' in x for x in bad), bad)
        row['place'] = 'interior base cell "Somewhere" object thing'
        self.assertTrue(any('its place has no ref, local or global X Y Z' in x for x in self.refusals(sweep)))

    def test_a_sweep_entrys_batch_steps_by_the_executors_rules(self):
        f = Fixture(self).add('sweep/flap.session', head(feature='bar-flaps', kind='teleport-assisted',
                                                         shortcuts='teleport', place=FLAP_PLACE, budget='300')
                              + ['batch flapgo timeout 60', 'dbg tp id Active_De_Bar_Door 2', 'dbg nosuchword here',
                                 'waitfor line "interact: done: lever moved" timeout 1', 'end'])
        f.add('sweep.json', [json.dumps({'schema': 'sweep 1', 'rows': [
            {'row': 'bar-flaps', 'macro': 'sweep/flap', 'place': FLAP_PLACE,
             'proof': ['waitfor line "interact: done: lever moved" timeout 1']}], 'left': []})])
        bad = f.check()
        self.assertTrue(any("batch step 'dbg nosuchword here' is no console command" in x for x in bad), bad)
        self.assertEqual([x for x in bad if 'nosuchword' not in x], [])
        f.add('sweep.json', ['{"schema": "sweep 1", "rows": ['])
        self.assertTrue(any('does not read as JSON' in x for x in f.check()))

    def test_a_line_a_key_brings_is_never_waited_for_in_the_next_batch(self):
        """SEEN-IN-PLAY-SWEEP-73 (the shrine's second box on v0.0.74-dev2): the harness's key acts between two batches,
        so the lines it brings are printed before the next batch starts and a waitfor line first in that batch never
        sees them. The batch reads the screen (dbg screen, waitfor screen) or the state instead; a line asked for by a
        command of the batch itself is seen."""
        old = ['batch use timeout 60', 'dbg interact ref 243391', 'waitfor line "receive a blessing" timeout 5', 'end',
               'key 1', 'batch ask timeout 60', 'waitfor line "What blessing do you ask for" timeout 10', 'end',
               'key 4', '# the gold', 'batch grace timeout 60', 'waitfor screen game timeout 10',
               'waitfor line "Event: Item removed" timeout 10', 'end']
        self.assertEqual(ml.blind_line_waits('\n'.join(old)), ['waitfor line "What blessing do you ask for" timeout 10',
                                                               'waitfor line "Event: Item removed" timeout 10'])
        new = ['batch use timeout 60', 'dbg interact ref 243391', 'waitfor line "receive a blessing" timeout 5', 'end',
               'key 1', 'batch ask timeout 60', 'waitfor screen messagebox timeout 10', 'dbg screen',
               'waitfor line "What blessing do you ask for" timeout 10', 'end', 'shot x', 'batch after timeout 9',
               'waitfor line "no key before this batch" timeout 1', 'end']
        self.assertEqual(ml.blind_line_waits('\n'.join(new)), [])
        f = Fixture(self).add('sweep/flap.session', head(feature='bar-flaps', kind='teleport-assisted',
                                                         shortcuts='teleport', place=FLAP_PLACE, budget='300')
                              + ['batch flapgo timeout 60', 'dbg tp id Active_De_Bar_Door 2',
                                 'waitfor line "dbg tp id: facing" timeout 60', 'end', 'key e',
                                 'batch flapuse timeout 60', 'waitfor line "interact: done: lever moved" timeout 1',
                                 'end'])
        f.add('sweep.json', [json.dumps({'schema': 'sweep 1', 'rows': [
            {'row': 'bar-flaps', 'macro': 'sweep/flap', 'place': FLAP_PLACE,
             'proof': ['waitfor line "interact: done: lever moved" timeout 1']}], 'left': []})])
        bad = f.check()
        self.assertEqual(len(bad), 1, bad)
        self.assertIn('batch step \'waitfor line "interact: done: lever moved" timeout 1\' comes after a key', bad[0])
        # every entry of the real list
        for r in self.sweep['rows']:
            e = self.lib.get(r['macro'])
            self.assertEqual(ml.blind_line_waits(Path(e['abs']).read_text(encoding='utf-8')), [], r['macro'])

    def test_every_sweep_entry_is_a_session_of_harness_words(self):
        import engine_smoke
        probe = engine_smoke.PROBE
        loop = probe[probe.index('while IFS= read -r line <&3'):probe.index('done 3< $R/script.txt')]
        words = set(re.findall(r'^\s+([a-z]+)(?:\\ \*)?\)', loop, re.M))
        for r in self.sweep['rows']:
            text, start = self.lib.session_text(r['macro'])
            self.assertTrue(start, r['macro'])
            lines = text.split('\n')
            i = 0
            while i < len(lines):
                w = lines[i].split(' ')[0]
                if w == 'batch':
                    i = lines.index('end', i) + 1
                    continue
                if lines[i] and not lines[i].startswith('#'):
                    self.assertIn(w, words, '%s: %s' % (r['macro'], lines[i]))
                i += 1
            self.assertTrue(ml.sweep_media(self.lib, self.lib.get(r['macro'])), r['macro'])
            plan = self.lib.plan(r['macro'])
            self.assertEqual(plan[-1]['commands'][-1]['argv'][1:], ['tools/macro_library.py', 'sweep', 'verdict',
                                                                     self.lib.get(r['macro'])['name'], '{out}'])

    def write_run(self, row, done=True, media=True):
        run = Path(tempfile.mkdtemp(prefix='sweeprun-'))
        self.addCleanup(shutil.rmtree, run, True)
        (run / 'logs').mkdir()
        (run / 'shots').mkdir()
        console = ['dbg tp id: at Bar Door: map bmmeldor, Interior, base game, cell "Balmora, Meldor: Armorer", local '
                   '30 70 17, facing E 92 P 12']
        trace = []
        for k, p in enumerate(row['proof'], 1):
            m = re.match(r'^waitfor line "(.*)"', p)
            if m:
                console.append(m.group(1) + ': at the place')
            trace.append('awx1 sweepx %d/%d running t=1 f=1 took=0 | %s | |' % (k, len(row['proof']), p))
            trace.append('awx1 sweepx %d/%d %s t=2 f=9 took=1 | %s | ok | -' % (
                k, len(row['proof']), 'completed' if done or k > 1 else 'timed-out', p))
        (run / 'logs/console.log').write_text('\n'.join(console) + '\n', encoding='utf-8')
        (run / 'logs/batch-sweepx.trace').write_text('\n'.join(trace) + '\n', encoding='utf-8')
        if media:
            for word, stem in ml.sweep_media(self.lib, self.lib.get(row['macro'])):
                (run / 'shots' / (stem + ('.png' if word == 'shot' else '.mp4'))).write_bytes(b'x')
        return run

    def test_the_verdict_reads_a_run_folder(self):
        row = next(r for r in self.sweep['rows'] if r['row'] == 'bar-flaps')
        seen, lines = ml.sweep_verdict(self.lib, row['macro'], self.write_run(row))
        self.assertTrue(seen, lines)
        self.assertIn('PLACE listed: ' + row['place'], lines)
        self.assertTrue(any(x.startswith('PLACE run: dbg tp id: at Bar Door') for x in lines), lines)
        self.assertTrue(lines[-1].startswith('SWEEP RESULT SEEN row bar-flaps'), lines)
        seen, lines = ml.sweep_verdict(self.lib, row['macro'], self.write_run(row, done=False))
        self.assertFalse(seen)
        self.assertTrue(lines[-1].startswith('SWEEP RESULT NOT SEEN row bar-flaps'), lines)
        seen, lines = ml.sweep_verdict(self.lib, row['macro'], self.write_run(row, media=False))
        self.assertFalse(seen)
        self.assertIn('missing rec sweep_bar_flap; shot sweep_bar_flap', lines[-1])
        self.assertIn('STILL sweep_bar_flap: missing', lines)
        with self.assertRaises(ml.MacroError):
            ml.sweep_verdict(self.lib, 'smoke/in_play', self.write_run(row))

    def test_the_sweep_schema_is_json_schema(self):
        schema = json.loads((ROOT / ml.SWEEP_SCHEMA).read_text(encoding='utf-8'))
        self.assertEqual(schema['$schema'], 'https://json-schema.org/draft/2020-12/schema')
        self.assertEqual(set(schema['$defs']['row']['properties']), set(ml.SWEEP_ROW_KEYS))
        self.assertEqual(set(schema['$defs']['left']['properties']), set(ml.SWEEP_LEFT_KEYS))
        self.assertEqual(schema['properties']['schema']['const'], self.sweep['schema'])


class CommandLineTests(unittest.TestCase):
    def run_tool(self, *args):
        return subprocess.run([sys.executable, '-B', str(ROOT / 'tools/macro_library.py')] + list(args),
                              capture_output=True, text=True, cwd=ROOT)

    def test_check_list_show_and_index(self):
        out = self.run_tool('check')
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertIn('entries, ok', out.stdout)
        out = self.run_tool('list', '--register', 'WANDER-DOOR-RULE-66', '--json')
        names = [r['name'] for r in json.loads(out.stdout)]
        self.assertIn('regression/WANDER-DOOR-RULE-66', names)
        self.assertIn('routes/journey_opening', names)
        out = self.run_tool('show', 'smoke/in_play')
        self.assertEqual(json.loads(out.stdout)['header']['expect'], [{'cond': 'loaded'},
                                                                      {'cond': 'health', 'op': '>', 'number': 0.0}])
        self.assertEqual(self.run_tool('index', 'check').returncode, 0)

    def test_record_writes_the_last_pass_row_only(self):
        f = Fixture(self).add('smoke/ok.awdbg', GOOD)
        lib = ml.Library(ROOT, library=f.dir)
        ml.record(lib, 'smoke/ok', 'v0.0.73-dev6', '94e299a2c', 'run1', '2026-12-12')
        text = (f.dir / 'smoke/ok.awdbg').read_text(encoding='utf-8')
        self.assertIn('#% last-pass: v0.0.73-dev6 94e299a2c 2026-12-12 run1\n', text)
        self.assertEqual(ml.Library(ROOT, library=f.dir).check(), [])
        with self.assertRaises(ml.MacroError):
            ml.record(lib, 'smoke/ok', 'later', 'xyz', 'run2', 'today')


class ShotNameTests(unittest.TestCase):
    """dbg screenshot NAME and dbg logtofile NAME take A-Z a-z 0-9 - and _, up to the engine's AW_SHOTLOG_NAME
    characters (engine/aga/src/aw_shotlog.c AW_ShotNameOk); the check refuses a name the engine would refuse, which
    writes no still (SEEN-IN-PLAY-SWEEP-73)."""

    def errors(self, *steps):
        f = Fixture(self)
        f.add('mechanics/followers/shots.awdbg', head(feature='followers') + list(steps))
        return [e for e in ml.Library(ROOT, library=f.dir).check() if 'the engine takes a name' in e]

    def test_the_engine_limit_is_read_from_the_tree(self):
        self.assertEqual(ml.shot_name_limit(ROOT), 26)

    def test_a_name_the_engine_refuses_is_refused(self):
        self.assertEqual(self.errors('dbg screenshot a_still-name_of_26_chars_x', 'dbg logtofile off',
                                     'dbg logtofile segment_1', 'dbg screenshot'), [])
        self.assertEqual(len(self.errors('dbg screenshot werewolf_fp_sneak_paws_after_switch')), 1)
        self.assertEqual(len(self.errors('dbg screenshot a_still-name_of_27_chars_xy')), 1)
        self.assertEqual(len(self.errors('dbg screenshot still.name')), 1)
        self.assertEqual(len(self.errors('dbg logtofile my/segment')), 1)


class ReportWaitTests(unittest.TestCase):
    """A report command prints all its lines while it runs; a waitfor line sees the lines of the step before it and its
    own, so a second wait in a row for the same report's lines never sees them (SEEN-IN-PLAY-SWEEP-73: the two fighter
    entries timed out on the combat report's "Actions:" line in the v0.0.74 release runs)."""

    def errors(self, *steps):
        f = Fixture(self)
        f.add('mechanics/followers/report.awdbg', head(feature='followers') + list(steps))
        return [e for e in ml.Library(ROOT, library=f.dir).check() if 'the second wait in a row' in e]

    def test_a_second_wait_for_one_report_is_refused(self):
        self.assertEqual(len(self.errors('dbg combat', 'waitfor line "Potions: " timeout 5',
                                         'waitfor line "Actions: weighed " timeout 5')), 1)
        self.assertEqual(len(self.errors('fargoth->GetCurrentAIPackage', 'waitfor line "-> 3" timeout 5',
                                         'waitfor line "-> 3" timeout 5')), 1)

    def test_the_report_asked_again_passes(self):
        self.assertEqual(self.errors('dbg combat', 'waitfor line "Potions: " timeout 5', 'dbg combat',
                                     'waitfor line "Actions: weighed " timeout 5'), [])
        self.assertEqual(self.errors('dbg interact ref 113973 walk path', 'waitfor line "comes along" timeout 300',
                                     'waitfor line "started again" timeout 180'), [])


class FeatureRowCountTests(unittest.TestCase):
    """The checks of each feature row (docs/macros/features.md and the summary of docs/macros/README.md;
    SEEN-IN-PLAY-SWEEP-73): counted from the entries' features, the sweep list and the claims list, each check's state
    as the quest chart's rungs (a pass in play from the tries ledger or a last-pass row written before it), never typed;
    and the claims list's refusals."""
    NOTES = 'docs/releases/notes/RELEASE-v0.0.74.md#company'
    STEP = 'waitfor line "comes along" timeout 10'

    def claim(self, cid, macro, **rows):
        c = {'id': cid, 'source': self.NOTES, 'what': 'A follower goes through a load door with the player',
             'row': 'followers', 'register': [], 'todo': ['SEEN-IN-PLAY-SWEEP-73'], 'macro': macro,
             'proof': [self.STEP] if macro else []}
        if not macro:
            c['why'] = 'no entry yet: one that walks a follower through a door is to be written'
        c.update(rows)
        return c

    def library(self, claims):
        f = Fixture(self)
        f.add('mechanics/followers/passed.awdbg',
              head(feature='followers', last_pass='v0.0.74-dev4 7b698c2c0 2026-12-15 run_a') + [self.STEP, 'echo a'])
        f.add('mechanics/followers/written.awdbg', head(feature='followers') + [self.STEP, 'echo b'])
        f.add('claims.json', [json.dumps({'schema': 'claims 1', 'claims': claims}, indent=1)])
        return ml.Library(ROOT, library=f.dir)

    def good(self):
        return self.library([self.claim('through-a-door', 'mechanics/followers/written'),
                             self.claim('no-entry-yet', None)])

    def test_each_row_counts_its_checks_passed_written_and_missing(self):
        lib = self.good()
        self.assertEqual(lib.check(), [])
        items = {it['row']: it for it in ml.row_checks(lib, [])}
        self.assertEqual(sorted(items), ['followers'])
        it = items['followers']
        self.assertEqual(it['counts'], {'PASSED': 1, 'WRITTEN': 1, 'MISSING': 1})
        states = {c['name']: (c['state'], c['from']) for c in it['checks']}
        self.assertEqual(states['mechanics/followers/passed'], ('PASSED', ['its feature']))
        self.assertEqual(states['mechanics/followers/written'], ('WRITTEN', ['its feature', 'claim through-a-door']))
        self.assertEqual(states['claim no-entry-yet'], ('MISSING', ['claim no-entry-yet']))
        passed = [c for c in it['checks'] if c['state'] == 'PASSED'][0]
        self.assertIn('v0.0.74-dev4, run run_a, 2026-12-15', passed['text'])

    def test_the_pages_show_each_row_and_the_total_line(self):
        lib = self.good()
        total = '3 checks: 1 passed in play, 1 written, 1 missing'
        self.assertEqual(ml.counts_text(3, {'PASSED': 1, 'WRITTEN': 1, 'MISSING': 1}), total)
        index = ml.render_pages_index(lib, [], [], 'v0.0.75')
        self.assertIn('## Checks per feature row', index)
        self.assertIn('| Followers and companions (`followers`) | 3 | 1 | 1 | 1 |', index)
        self.assertIn('**All rows: %s.**' % total, index)
        page = ml.render_features_page(lib, [], 'v0.0.75')
        self.assertIn('## Followers and companions (`followers`)', page)
        self.assertIn(total + '.', page)
        self.assertIn('| `claim no-entry-yet` | claim no-entry-yet | **MISSING**: no entry yet: ', page)
        self.assertIn(ml.FEATURES_PAGE, ml.render_pages(lib, 'v0.0.75'))

    def test_the_claims_list_refuses_a_claim_that_breaks_it(self):
        cases = {
            'needs why': self.claim('a', None, why=None),
            'is not a step of entry': self.claim('b', 'mechanics/followers/written',
                                                 proof=['waitfor line "never there" timeout 10']),
            'names no row of docs/complete-game.json': self.claim('c', 'mechanics/followers/written', row='no-row'),
            'is no entry of docs/bugs/bugs.json': self.claim('d', 'mechanics/followers/written',
                                                             register=['NO-SUCH-ENTRY-99']),
            'is not in the library': self.claim('e', 'mechanics/followers/nothing'),
            'is no file of the tree': self.claim('f', 'mechanics/followers/written', source='docs/nothing.md'),
        }
        for words, c in cases.items():
            c = {k: v for k, v in c.items() if not (k == 'why' and v is None)}
            errors = self.library([c]).check()
            self.assertTrue(any(words in e for e in errors), (words, errors))
        errors = self.library([self.claim('twice', None), self.claim('twice', None)]).check()
        self.assertTrue(any('id twice twice' in e for e in errors), errors)

    def test_the_real_claims_list_ships_with_its_schema(self):
        listed = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        for name in (ml.CLAIMS, ml.CLAIMS_SCHEMA, ml.FEATURES_PAGE):
            self.assertIn(name, listed)
        schema = json.loads((ROOT / ml.CLAIMS_SCHEMA).read_text(encoding='utf-8'))
        self.assertEqual(schema['$defs']['claim']['required'], list(ml.CLAIM_KEYS))
        claims = ml.Library(ROOT).claims()
        self.assertEqual(claims['schema'], 'claims 1')
        self.assertTrue(claims['claims'])


class GymAssistedKindTests(unittest.TestCase):
    """STORYLINE-SMOKE-STACK-73 (v0.0.76): gym-assisted, a side run whose character the stats gym levelled, beside the
    played ladder: an assisted kind, never played; it visits the gym (gym/gym_enter among the macros its run calls) or
    starts from a save a gym-assisted entry keeps, and an entry from such a save is gym-assisted too; a try's verdict
    INTERVENED by gym-levelled (tools/quest_ladder.py Verdict.stage_gym) is read as gym-assisted, and any other
    intervention of the same run names it first."""

    ENTER = head(what='The stats gym entered for the checker', kind='debug-intervention', shortcuts='teleport',
                 args='TAG SEED') + ['dbg gym', 'waitfor map gym timeout 120', 'dbg gym log on $1', 'dbg gym seed $2']

    def fixture(self):
        return Fixture(self).add('gym/gym_enter.awdbg', self.ENTER)

    def test_the_kind_is_assisted_and_last(self):
        self.assertEqual(ml.ASSISTED_KINDS[-1], 'gym-assisted')
        self.assertEqual(ml.kind_class('gym-assisted'), 'assisted')
        self.assertNotIn('gym-assisted', ml.PLAYED_KINDS)
        self.assertEqual(ml.KIND_LETTERS['gym-assisted'], 'd')   # the browser's assisted letters: t, x and d
        schema = json.loads((ROOT / 'tests' / 'macros' / 'macro.schema.json').read_text(encoding='utf-8'))
        self.assertIn('gym-assisted', json.dumps(schema))

    def test_a_gym_assisted_entry_visits_the_gym(self):
        f = self.fixture().add('smoke/nogym.awdbg', head(kind='gym-assisted', shortcuts='set-stats') +
                               ['dbg setlvl 30', 'echo levelled'])
        self.assertRefused(f.check(), 'smoke/nogym.awdbg: kind gym-assisted without a visit to the stats gym')
        f = self.fixture().add('smoke/gym.awdbg', head(kind='gym-assisted', shortcuts='set-stats, teleport') +
                               ['call gym/gym_enter t 4', 'dbg setlvl 30', 'echo levelled'])
        self.assertEqual(f.check(), [])

    def test_an_entry_from_a_gym_save_is_gym_assisted_too(self):
        def lib(kind):
            return self.fixture().add('smoke/levels.awdbg', head(
                kind='gym-assisted', shortcuts='character-preset, set-stats, teleport', saves='strong',
                start='map seyda') + ['dbg aw hors 0', 'call gym/gym_enter t 4', 'dbg setlvl 30', 'aw_quicksave']).add(
                'smoke/after.awdbg', head(kind=kind, start='save strong from smoke/levels') + ['echo from the save'])
        self.assertRefused(lib('full-gameplay').check(), 'smoke/after.awdbg: kind full-gameplay from the save strong '
                           'of smoke/levels, which is gym-assisted')
        self.assertEqual(lib('gym-assisted').check(), [])

    def test_a_try_intervened_by_gym_levelled_is_gym_assisted(self):
        line = ('QUEST RESULT INTERVENED: stage gym by gym-levelled (needs: level 30); the road 3 legs, 3 without a '
                'teleport')
        self.assertEqual(ml.run_kind({'ladder': line})[:2], ('assisted', 'gym-assisted'))
        both = line.replace('; the road', '; stage manorroad by teleport (the walk stopped); the road')
        self.assertEqual(ml.run_kind({'ladder': both})[:2], ('assisted', 'teleport-assisted'))

    def test_the_tribunal_side_run_is_gym_assisted(self):
        lib = ml.Library(ROOT)
        e = lib.get('quests/tribunal/gym_from_db_hideout_to_db_contract')
        self.assertEqual(e['header']['kind'], 'gym-assisted')
        self.assertIn('gym/gym_enter', [m['name'] for m in lib.closure(e)])

    assertRefused = RefusalTests.assertRefused


if __name__ == '__main__':
    unittest.main()
