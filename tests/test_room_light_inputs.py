# SPDX-License-Identifier: GPL-3.0-only
"""The room stage's light bake input (tools/prepare_area.py build_room: the "lighting" of the room's scenery index, which
the CHIM interiors stage bakes each placement's light from, tools/chim/interior.py) holds every placed light of its cell,
whatever the room is called. An earlier map form's rule emptied the lights of one cave of the starting area by its map
name, so its CHIM room was baked with none of its 17 lights (LIGHT-SOURCE-PARITY-SWEEP-76)."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import prepare_area as PA  # noqa: E402
import lava  # noqa: E402

LIGHTS = 17


class Stop(Exception):
    """Raised by the stand-in export once the room stage has handed it the room's metadata."""


def cave(name, lights=LIGHTS):
    """A cell as mwad.interior.read_interior gives it: LIGHTS placed candles that give light, one off, one wall."""
    refs = [{'number': n + 1, 'id': 'light_com_candle_%02d' % n, 'model': 'l\\light_com_candle_02.nif',
             'position': [16.0 * n, 8.0, 32.0], 'rotation_radians': [0.0, 0.0, 0.0], 'scale': 1.0,
             'light': {'radius': 64 + n, 'color': [245, 140, 40], 'flags': 0x8}} for n in range(lights)]
    refs.append({'number': 90, 'id': 'light_com_candle_01_off', 'model': 'l\\light_com_candle_01.nif',
                 'position': [0.0, 0.0, 0.0], 'rotation_radians': [0.0, 0.0, 0.0], 'scale': 1.0,
                 'light': {'radius': 64, 'color': [245, 140, 40], 'flags': 0x21}})
    refs.append({'number': 91, 'id': 'in_moldcave_09', 'model': 'i\\in_moldcave_09.nif', 'position': [0.0, 0.0, -64.0],
                 'rotation_radians': [0.0, 0.0, 0.0], 'scale': 1.0})
    return {'name': name, 'lighting': {'ambient': [20, 20, 20], 'sunlight': [19, 21, 21], 'fog': [22, 44, 44],
                                       'fog_density': 1.0},
            'refs': refs, 'entrances': [], 'master_sha256': '0' * 64, 'water_height': None}


class RoomLightInputTests(unittest.TestCase):
    def bake_input(self, entry, cell):
        """The "lighting" build_room hands the scenery export for ENTRY (its map name) holding CELL."""
        seen = {}

        def export(data, parts, refs, groups, centre, radius, size, metadata, jobs=None):
            seen.update(metadata)
            raise Stop

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(os.environ, {lava.VARIABLE: 'static'}), \
                mock.patch.object(PA, 'read_interior', lambda path, name, **kw: cell), \
                mock.patch.object(PA, 'master_path', lambda data: Path(tmp) / 'Morrowind.esm'), \
                mock.patch.object(PA, 'select_geometry', lambda c, **kw: (list(c['refs']), [])), \
                mock.patch.object(PA, 'export_refs', export):
            with self.assertRaises(Stop):
                PA.build_room((tmp, Path(tmp) / 'scene', dict(entry), 'qbsp', 'vis', 'light', ''))
        return seen['lighting']

    def test_the_cave_keeps_its_lights(self):
        lighting = self.bake_input({'map': 'addamasartus', 'cell': 'Addamasartus', 'interior': True},
                                   cave('Addamasartus'))
        giving = [x for x in lighting['lights'] if not x['flags'] & 0x20]
        self.assertEqual(len(giving), LIGHTS)
        self.assertEqual(len(lighting['lights']), LIGHTS + 1)       # the off one too: the bake skips it itself
        self.assertEqual(sorted(x['radius'] for x in giving), list(range(64, 64 + LIGHTS)))
        self.assertNotIn('shared_ambient', lighting)               # a rule of the compiled map form only
        self.assertEqual(lighting['ambient'], [20, 20, 20])

    def test_no_room_of_the_scene_set_loses_its_lights_by_its_name(self):
        # the starting area's scene set (config/seyda_area.json "scenes"), the rooms the area stage builds
        rooms = [e for e in json.loads((ROOT / 'config' / 'seyda_area.json').read_text(encoding='utf-8'))['scenes']
                 if e.get('interior')]
        self.assertIn('addamasartus', [e['map'] for e in rooms])
        for entry in rooms:
            with self.subTest(room=entry['map']):
                lighting = self.bake_input(entry, cave(entry['cell']))
                self.assertEqual(len([x for x in lighting['lights'] if not x['flags'] & 0x20]), LIGHTS)


if __name__ == '__main__':
    unittest.main()
