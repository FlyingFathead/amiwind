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
  scene's (tools/area_config.py SCENES), or as a region frame named after its cell (tools/chim_inclusion.py
  region_name: -1,-7 is rcm1_m7);
- the test rooms every image holds (tools/build_aga.py: gym, torchtest, lighttest).

A place row that names its cell is held to that cell's own name; a step that names only a map is held to the names
the build gives at all. The verdict (tools/quest_ladder.py) takes its rooms' maps from the same rule.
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
                if name not in self.frames and name != region_frame(cell):
                    bad.append('%s:%d: map %s is neither a town or scene frame nor the region frame %s of cell %s'
                               % (where, no, name, region_frame(cell), cell))
            elif name not in self.shipped:
                bad.append('%s:%d: map %s is not a map the build ships' % (where, no, name))
        self.assertEqual(bad, [], '\n'.join(bad))

    def test_every_map_step_names_a_shipped_map(self):
        bad = []
        for where, no, text in macro_lines():
            names = []
            m = STEP.match(text)
            if m:
                names.append(m.group(1))
            if text.startswith('#% expect:'):
                names += EXPECT.findall(text[len('#% expect:'):])
            for name in names:
                if name not in self.shipped and not re.match(r'^rc[mp]\d+_[mp]\d+$', name):
                    bad.append('%s:%d: map %s is not a map the build ships' % (where, no, name))
        self.assertEqual(bad, [], '\n'.join(bad))

    def test_the_verdict_takes_its_maps_from_the_rule(self):
        import quest_ladder as ql
        rooms, bad = set(self.rooms.values()), []
        for quest, spec in ql.QUESTS.items():
            for stage in spec['stages']:
                for key in ('map', 'from_map'):
                    if key in stage and stage[key] not in rooms:
                        bad.append('%s stage %s %s %s is not a shipped room map' % (quest, stage['id'], key,
                                                                                  stage[key]))
        self.assertEqual(bad, [], '\n'.join(bad))
        self.assertEqual(ql.room_map('Vivec, Library of Vivec'), 'vpi011')
        with self.assertRaises(KeyError):
            ql.room_map('No Such Room Anywhere')


if __name__ == '__main__':
    unittest.main()
