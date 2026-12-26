# SPDX-License-Identifier: GPL-3.0-only
"""Every shipped map leaves the room play needs in the entity table (ENTITY-HEADROOM-TYPICAL-PLAYTHROUGH-77).

tools/entity_headroom.py adds what the image gate's count (tools/map_engine_limits.py) leaves out: a room's levelled
creatures (an aw_levelled entity has no QuakeC spawn function, so that count takes it as freed, while aw_actors.c
LevelledEntity spawns a creature for it at the load), the window's actors around a home map (the actor table's largest
2 x 2 block) and the play reserve, against the line where the engine refuses an actor (MAX_EDICTS less the runtime
reserve: aw_actors.c ActorRoom). These tests hold the module to the engine's numbers and refuse a map over its line.
Synthetic maps only."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for folder in ('tests', 'tools', 'src'):
    sys.path.insert(0, str(ROOT / folder))   # src first, then tools

import entity_headroom as eh  # noqa: E402
import map_engine_limits as mel  # noqa: E402
from test_map_engine_limits import bsp, world  # noqa: E402

SRC = ROOT / 'engine/aga/src'


def walls(n):
    return [{'classname': 'func_wall', 'model': '*1'}] * n


def levelled(n):
    return [{'classname': 'aw_levelled', 'origin': '0 0 0', 'aw_ref': str(900 + i), 'sounds': '0'} for i in range(n)]


def actor_table():
    from chim import actors as A
    import test_chim_levelled as L
    data, _ = A.build_table(A.exterior_actors(L.MASTER), {}, A.levelled_lists(L.MASTER), A.creature_ids(L.MASTER),
                            L.LIBRARY)
    return data


class EntityHeadroomTests(unittest.TestCase):
    def test_the_line_and_the_reserve_are_the_engines(self):
        table = mel.limits()
        self.assertEqual(eh.actor_keep(), mel.runtime_edicts())
        # aw_actors.c keeps the same sum free for the runtime reserve; its 4 is aw_combat.c SLOTS
        actors = (SRC / 'aw_actors.c').read_text(encoding='utf-8', errors='replace')
        self.assertRegex(actors, r'#define ACTORS_EDICTS_KEPT\t\(2 \+ 4 \* AW_ITEMS_KINDS \+ AW_INVENTORY_DROPS \+ '
                                 r'AW_ITEMS_CARRIERS\)')
        self.assertEqual(int(re.search(r'#define\s+SLOTS\s+(\d+)', (SRC / 'aw_combat.c').read_text(
            encoding='utf-8', errors='replace')).group(1)), 4)
        self.assertEqual(eh.play_reserve(), 64)
        self.assertEqual(eh.play_reserve(), sum(n for _, n, _ in eh.PLAY_RESERVE))
        # the summons' part is the engine's own bound
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
        self.assertEqual(int(re.search(r'#define\s+SUMMONS\s+(\d+)', host).group(1)), eh.PLAY_RESERVE[0][1])
        self.assertLess(eh.play_reserve(), table['max_edicts'] - eh.actor_keep())

    def test_levelled_creatures_count_at_the_load(self):
        data = bsp(world({'classname': 'light'}, *walls(3), *levelled(5)), 2)
        gate = mel.count(data)
        self.assertEqual(gate['edicts_peak'], mel.count(bsp(world({'classname': 'light'}, *walls(3)), 2))['edicts_peak'])
        self.assertEqual(eh.map_levelled(data), (5, None))

    def maps(self, temp, rows, home=False, table=None):
        maps = Path(temp) / 'id1/maps'
        maps.mkdir(parents=True, exist_ok=True)
        head = {'classname': 'worldspawn', '_chim_frame': '0 0'} if home else {'classname': 'worldspawn'}
        (maps / 'vf0001.bsp').write_bytes(bsp([head] + world(*rows)[1:], 2))
        if table is not None:
            (maps / 'chim-actors.cca').write_bytes(table)
        return maps, mel.audit_maps(maps)

    def test_a_map_over_the_line_is_refused_and_one_at_it_passes(self):
        line = mel.limits()['max_edicts'] - eh.actor_keep()
        base = mel.count(bsp(world({'classname': 'light'}), 2))['edicts_peak']
        fit = line - eh.play_reserve() - base       # kept entities that put the map exactly on its line
        with tempfile.TemporaryDirectory() as temp:
            maps, report = self.maps(temp, [{'classname': 'light'}] + walls(fit - 4) + levelled(4))
            out = eh.check_maps(maps, report, Path(temp) / 'r.json')
            self.assertEqual(out['per_map']['vf0001']['room'], 0)
            self.assertEqual(json.loads((Path(temp) / 'r.json').read_text())['actor_line'], line)
        with tempfile.TemporaryDirectory() as temp:
            # one levelled creature more: the gate's own count is unchanged and passes it, this refuses it
            maps, report = self.maps(temp, [{'classname': 'light'}] + walls(fit - 4) + levelled(5))
            self.assertEqual(report['refused'], [])
            with self.assertRaisesRegex(ValueError, r'vf0001: load peak \d+ \(\d+ by the gate count \+ 5 levelled '
                                                    r'creatures\) \+ play reserve 64 = %d, over the %d' % (line + 1, line)):
                eh.check_maps(maps, report)

    def test_a_home_map_takes_the_window_block(self):
        data = actor_table()
        block, at, cells = eh.table_block(data)
        self.assertGreater(block, 0)
        self.assertTrue(at is not None and cells >= 1)
        line = mel.limits()['max_edicts'] - eh.actor_keep()
        base = mel.count(bsp(world({'classname': 'light'}), 2))['edicts_peak']
        fit = line - eh.play_reserve() - base
        with tempfile.TemporaryDirectory() as temp:
            # the same map: passes as a room, refused as a home map whose window brings the block
            maps, report = self.maps(temp, [{'classname': 'light'}] + walls(fit), table=data)
            self.assertEqual(eh.audit(maps, report)['refused'], [])
        with tempfile.TemporaryDirectory() as temp:
            maps, report = self.maps(temp, [{'classname': 'light'}] + walls(fit), home=True, table=data)
            out = eh.audit(maps, report)
            self.assertEqual(out['per_map']['vf0001']['window_block'], block)
            self.assertEqual(len(out['refused']), 1)
            self.assertIn('+ window block %d' % block, out['refused'][0])
        with tempfile.TemporaryDirectory() as temp:
            maps, report = self.maps(temp, [{'classname': 'light'}] + walls(fit - block), home=True, table=data)
            self.assertEqual(eh.audit(maps, report)['refused'], [])

    def test_the_image_step_runs_it_after_the_gate_count(self):
        build = (ROOT / 'tools/build_aga.py').read_text(encoding='utf-8')
        self.assertLess(build.index('engine_map_limits = check_engine_map_limits('),
                        build.index("check_entity_headroom(boot/'id1/maps', engine_map_limits, out/'entity-headroom.json'"))


if __name__ == '__main__':
    unittest.main()
