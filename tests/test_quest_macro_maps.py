# SPDX-License-Identifier: GPL-3.0-only
"""Every map a quest macro names is a map the build ships (QUEST-LADDER-MAP-IDS-NOT-SHIPPED-74).

A quest macro's `assert map` and `waitfor map` steps, its header's `#% expect: ... map` and its `#% place: map` rows
name the map the engine has loaded when the step runs. A run on an image stops at once when the name is one the build
never stages, even with the player standing in the right room. The names come from the builder's own rule:

- an interior room ships under the name tools/mwscript/rooms.py room_table gives it (after tools/room_batches.py
  build_map: a room a town or scene list holds keeps that list's name, Vivec's rooms vpi011 and so on; every other
  room its batch name). The build stages every interior under that name and writes it into the image's
  cell-numbers.json ("maps": map, number, cell). The "map" field of config/room-batches.json read alone is not that
  rule: a room a town lists is never built under it;
- an exterior frame ships under its town's map name (the town registry, config/towns.json, and the fixed towns), a
  scene's (tools/area_config.py SCENES), or as an open-world frame named after its row of the image's world directory
  (world/regions.awr: tools/prepare_world_regions.py plan, the frozen survey's regions in cell order and then the
  refinements of config/world-region-refinements.json; a CHIM region frame is installed under its row's name too,
  tools/chim/frame_map.py region_map_names), vf and four digits below 4096 by the engine's own rule (aw_maps.h
  AW_TerrainId, tools/door_audit.py terrain_id). Which row is a cell's comes from the survey, a build output, so the
  test holds such a name to that rule only; the image's own travel table and directory name the row, and the run's
  map step reads it back. A divided cell has several rows with one place; the engine loads the first (a v0.0.74-dev9
  run reports cell -1,-3 as vf0940, the first of vf0940 to vf0943). The region frame's area name of a cell
  (tools/chim_inclusion.py region_name: -1,-7 is rcm1_m7) is a name of the CHIM records, never a map the engine
  loads, so a macro that names one is refused (the Urshilaku camp's leg waited for rcm4_p18, where the camp loads as
  vf0747: QUEST-LADDER-MAP-IDS-NOT-SHIPPED-74);
- the test rooms every image holds (tools/build_aga.py: gym, torchtest, lighttest).

A place row that names its cell is held to that cell's own name; a step that names only a map is held to the names
the build gives at all. A segment's step that names its argument (`assert map $2`) is held to the map each call
of it passes there (`call quests/main/seg_dream_rest dream voi016 1 10`). The verdict (tools/quest_ladder.py)
takes its rooms' maps from the same rule.
"""
import re
import shlex
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from mwscript.rooms import room_table  # noqa: E402
import area_config  # noqa: E402
import chim_inclusion  # noqa: E402
import door_audit  # noqa: E402
import town_config  # noqa: E402

QUESTS = ROOT / 'tests' / 'macros' / 'quests'
TEST_ROOMS = ('gym', 'torchtest', 'lighttest')     # tools/build_aga.py: the test rooms of every image
CELL = re.compile(r'^(-?\d+),(-?\d+)$')
STEP = re.compile(r'^(?:try \d+/\d+: )?(?:assert|waitfor) map (\S+)')
EXPECT = re.compile(r'(?:^|;)\s*map ([^\s;]+)')


def exterior_frames():
    """The exterior frame maps: the fixed towns, every registered town's map, every scene's map."""
    names = set(town_config.FIXED_TOWNS)
    for row in town_config.load_registry()['towns']:
        if row['id'] in town_config.FIXED_TOWNS:
            continue
        names.add(town_config.town_field(town_config.load_settings(row['id']), 'map'))
    names.update(s['map'] for s in area_config.SCENES if s.get('map'))
    return names


def region_frame(cell):
    m = CELL.match(cell or '')
    return chim_inclusion.region_name(cell) if m else None


def world_frame(name):
    """True for an open-world frame of Vvardenfell by the engine's rule: vf and four digits below 4096."""
    return (name or '').startswith('vf') and door_audit.terrain_id(name) >= 0


def macro_lines():
    """(file, line number, text) of every line of every quest macro and session file."""
    for path in sorted(QUESTS.rglob('*')):
        if path.is_file() and path.suffix in ('.awdbg', '.session'):
            for no, text in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
                yield path.relative_to(ROOT).as_posix(), no, text.strip()


def place_row(value):
    words, out, i = shlex.split(value), {}, 0
    while i < len(words):
        if words[i] in ('map', 'cell') and i + 1 < len(words):
            out[words[i]] = words[i + 1]
            i += 2
            continue
        if words[i] in ('interior', 'exterior'):
            out['type'] = words[i]
        i += 1
    return out


class QuestMacroMapsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rooms = {k: v['map'] for k, v in room_table().items() if v.get('map')}
        cls.frames = exterior_frames()
        cls.shipped = set(cls.rooms.values()) | cls.frames | set(TEST_ROOMS)

    def test_the_rule_reads_the_repo_lists(self):
        # the builder's rule names the rooms the ladder has met: Vivec's by their district lists, Balmora's by its own,
        # a room no list holds by its batch name
        self.assertEqual(self.rooms['vivec, library of vivec'], 'vpi011')
        self.assertEqual(self.rooms['vivec, black shalk cornerclub'], 'vqi005')
        self.assertEqual(self.rooms['vivec, st. olms underworks'], 'voi016')
        self.assertEqual(self.rooms["balmora, caius cosades' house"], 'bmcaius')
        self.assertEqual(self.rooms['andrano ancestral tomb'], 'ri8c361151ce')
        self.assertNotIn('rif10106a691', self.shipped, 'a town-listed room\'s batch name is not a shipped map')
        self.assertTrue({'seyda', 'balmora', 'vivec_city'} <= self.frames)
        self.assertEqual(region_frame('-1,-7'), 'rcm1_m7')
        # the open world's frames by the engine's rule (the dev9 image's travel table names vf2419 for the dock of
        # Holamayan's island, cell 19,-5); never a Solstheim or Mournhold frame name, nor one past the directory
        self.assertTrue(world_frame('vf2419') and world_frame('vf0000') and world_frame('vf4095'))
        self.assertFalse(world_frame('vf4096') or world_frame('sl0075') or world_frame('vf24') or world_frame('rcp19_m5'))
        # a cell's region area name is no loaded map: neither a shipped name nor an open-world frame
        self.assertNotIn(region_frame('-4,18'), self.shipped)
        self.assertFalse(world_frame(region_frame('-4,18')))

    def test_a_region_area_name_is_refused(self):
        # the Urshilaku camp's door leg as it was: its place row and its map step named the cell's region area name
        from unittest import mock
        made = [('tests/macros/quests/main/seg_made.awdbg', 10,
                 '#% place: map rcm4_p18 exterior base cell "-4,18" local -27305.0 149540.0 791.0 ref 130270'),
                ('tests/macros/quests/main/seg_made.awdbg', 36, 'waitfor map rcm4_p18 timeout 30')]
        with mock.patch.object(sys.modules[__name__], 'macro_lines', lambda: iter(made)):
            for test in ('test_every_place_row_names_a_shipped_map', 'test_every_map_step_names_a_shipped_map'):
                with self.assertRaises(AssertionError) as caught:
                    getattr(self, test)()
                self.assertIn('rcm4_p18', str(caught.exception))
        made = [('tests/macros/quests/main/seg_made.awdbg', 10,
                 '#% place: map vf0747 exterior base cell "-4,18" local -27305.0 149540.0 791.0 ref 130270'),
                ('tests/macros/quests/main/seg_made.awdbg', 36, 'waitfor map vf0747 timeout 30')]
        with mock.patch.object(sys.modules[__name__], 'macro_lines', lambda: iter(made)):
            self.test_every_place_row_names_a_shipped_map()
            self.test_every_map_step_names_a_shipped_map()

    def test_every_place_row_names_a_shipped_map(self):
        bad = []
        for where, no, text in macro_lines():
            if not text.startswith('#% place:') or text[len('#% place:'):].strip() == 'anywhere':
                continue
            row = place_row(text[len('#% place:'):])
            name, cell = row.get('map'), row.get('cell')
            if not name:
                continue
            if row.get('type') == 'interior' and cell:
                want = self.rooms.get(cell.casefold())
                if name != want:
                    bad.append('%s:%d: map %s, but the room "%s" ships as %s' % (where, no, name, cell, want))
            elif row.get('type') == 'exterior' and region_frame(cell):
                if name not in self.frames and not world_frame(name):
                    bad.append('%s:%d: map %s of cell %s is neither a town or scene frame nor an open-world frame%s' % (
                        where, no, name, cell, ' (it is the cell\'s region area name, which no image loads)'
                        if name == region_frame(cell) else ''))
            elif name not in self.shipped:
                bad.append('%s:%d: map %s is not a map the build ships' % (where, no, name))
        self.assertEqual(bad, [], '\n'.join(bad))

    def map_steps(self):
        """(file, line, map name) of every map a quest macro's lines name, a segment's argument ($N) replaced by
        what each call of it passes (file and line of the call), and the (segment, argument) pairs read."""
        lines = list(macro_lines())
        names, args = [], set()
        for where, no, text in lines:
            found = []
            m = STEP.match(text)
            if m:
                found.append(m.group(1))
            if text.startswith('#% expect:'):
                found += EXPECT.findall(text[len('#% expect:'):])
            for name in found:
                arg = re.match(r'^\$(\d+)$', name)
                if arg:
                    args.add((where.split('/', 2)[2].rsplit('.', 1)[0], int(arg.group(1))))
                else:
                    names.append((where, no, name))
        for where, no, text in lines:
            words = text.split()
            if 'call' not in words or text.startswith('#'):
                continue
            at = words.index('call')
            for seg, n in args:
                passed = words[at + 1 + n] if words[at + 1:at + 2] == [seg] and len(words) > at + 1 + n else None
                if passed is not None and not passed.startswith('$'):
                    names.append((where, no, passed))
        return names, args

    def test_every_map_step_names_a_shipped_map(self):
        bad = []
        names, args = self.map_steps()
        for where, no, name in names:
            if name not in self.shipped and not world_frame(name):
                bad.append('%s:%d: map %s is not a map the build ships' % (where, no, name))
        self.assertEqual(bad, [], '\n'.join(bad))

    def test_a_segments_map_argument_is_held_where_it_is_called(self):
        names, args = self.map_steps()
        self.assertIn(('quests/main/seg_dream_rest', 2), args)
        self.assertIn(('quests/main/seg_door_leg', 5), args)
        calls = [(where, name) for where, no, name in names
                 if where == 'tests/macros/quests/main/dream_three_from_mehra_milo.awdbg']
        # the walked road's five doors (the map behind each), then the two rests
        self.assertEqual([name for _, name in calls], ['vpi008', 'vivec_city', 'voi024', 'voi008', 'voi016',
                                                       'voi016', 'voi016'])
        # a call that passes a map the build never ships is read as that map, at the call's own line
        from unittest import mock
        made = [('tests/macros/quests/main/seg_made.awdbg', 3, 'assert map $1'),
                ('tests/macros/quests/main/made_entry.awdbg', 7, 'call quests/main/seg_made nosuchmap 1')]
        with mock.patch.object(sys.modules[__name__], 'macro_lines', lambda: iter(made)):
            self.assertEqual(self.map_steps(), ([('tests/macros/quests/main/made_entry.awdbg', 7, 'nosuchmap')],
                                                {('quests/main/seg_made', 1)}))

    def test_the_verdict_takes_its_maps_from_the_rule(self):
        # a stage's map is a room's map by the rule, or an exterior frame's where the stage stands outdoors (Alvela
        # Saram at the Ministry of Truth's entrance, in Vivec's frame); never a name the build does not ship
        import quest_ladder as ql
        rooms, bad = set(self.rooms.values()) | self.frames, []
        for quest, spec in ql.QUESTS.items():
            for stage in spec['stages']:
                for key in ('map', 'from_map'):
                    if key in stage and stage[key] not in rooms and not world_frame(stage[key]):
                        bad.append('%s stage %s %s %s is not a shipped room or frame map' % (
                            quest, stage['id'], key, stage[key]))
        self.assertEqual(bad, [], '\n'.join(bad))
        alvela = [s for s in ql.QUESTS['quests/main/from_caius_recalled_to_ministry_key']['stages']
                  if s['id'] == 'alvela']
        self.assertEqual([s['map'] for s in alvela], ['vivec_city'])
        self.assertEqual(ql.room_map('Vivec, Library of Vivec'), 'vpi011')
        with self.assertRaises(KeyError):
            ql.room_map('No Such Room Anywhere')


if __name__ == '__main__':
    unittest.main()
