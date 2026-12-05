# SPDX-License-Identifier: GPL-3.0-only
"""BUILD-IMAGE-QUEUE-STALL-62: the image step's actor ground check (tools/check_actor_ground.py audit) on the stage's
pool.

Measured on the v0.0.72-dev4 full build (the check alone, on its own inputs put back together from the build's
payload digests): 53-58 s for 2,743 actors. The map reads waited on the parent, which asked owner() (the town table,
every town's settings) for every actor, 7.3 s on one core; the contact measurements went out in map order, the long
CHIM rooms late, 40.7-45.2 s for 651-745 s of work on 24 workers.

- every actor's owner() is asked on the workers beside its map's read (_scan_owned), never on the parent, and a
  refusal of owner() lands in that actor's row with the same text, through real worker processes too;
- the contact measurements are handed out largest first (cost=), their results still in map order;
- the report is the serial one byte for byte (tests/test_build_jobs_workers.py: the serial path and the reference
  audit)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):   # src before tools, as the builder has it
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
import build_parallel  # noqa: E402
import check_actor_ground as cag  # noqa: E402
from test_actor_ground import actor, alias, bsp  # noqa: E402
from test_build_jobs_workers import actor_world  # noqa: E402


def in_process(inside):
    """An ordered_map stand-in that runs each item here and marks INSIDE while the mapped function runs."""
    def ordered_map(function, items, jobs=None, **kw):
        for item in list(items):
            inside.append(function)
            try:
                value = function(item)
            finally:
                inside.pop()
            yield value
    return ordered_map


def refusal_world(root):
    """Maps whose actors owner() refuses three ways: a town core table naming a core map that is not there, a spot no
    core holds, and a town map without its core table."""
    id1 = Path(root); maps = id1 / 'maps'; maps.mkdir()
    (id1 / 'progs').mkdir(); (id1 / 'progs/test.mdl').write_bytes(alias())
    (id1 / 'balmora-regions.txt').write_text('AWBR1\nbm001 -10 -10 10 10 -20 -20 20 20\n')
    far = actor(ref='2').replace('"origin" "0 0 0.25"', '"origin" "50 50 0.25"')
    assert '"50 50 0.25"' in far
    (maps / 'balmora.bsp').write_bytes(bsp(actor(ref='1') + far, 0))
    (maps / 'seyda.bsp').write_bytes(bsp(actor(ref='3'), 0))
    (maps / 'room.bsp').write_bytes(bsp(actor(ref='4'), 0))
    return maps


class ActorGroundPoolTests(unittest.TestCase):
    def setUp(self):
        # spawned workers inherit sys.path: src (the mwad package) before tools (the mwad.py command), as the builder
        src = str(ROOT / 'src')
        order = patch.object(sys, 'path', [src] + [p for p in sys.path if p != src])
        order.start()
        self.addCleanup(order.stop)

    def test_owners_are_asked_on_the_workers(self):
        inside, calls = [], []
        real = cag.owner

        def counted(*args, **kwargs):
            calls.append([getattr(f, '__name__', '?') for f in inside])
            return real(*args, **kwargs)
        with tempfile.TemporaryDirectory() as temp, patch.object(cag, 'owner', counted), \
                patch.object(build_parallel, 'ordered_map', in_process(inside)):
            report = cag.audit(actor_world(Path(temp)), jobs=4)
        self.assertGreaterEqual(len(calls), 6)
        self.assertEqual([c for c in calls if c != ['_scan_owned']], [], 'owner() asked outside the map workers')
        self.assertIn('bm000', {row.get('owner') for row in report['rows']})

    def test_contact_measurements_go_out_largest_first(self):
        seen = {}
        real = build_parallel.ordered_map

        def recording(function, items, jobs=None, **kw):
            items = list(items)
            if function.__name__ == '_measure_target':
                seen.update(items=items, cost=kw.get('cost'))
            return real(function, items, 1, **kw)
        with tempfile.TemporaryDirectory() as temp:
            id1 = Path(temp); maps = id1 / 'maps'; maps.mkdir()
            (id1 / 'progs').mkdir(); (id1 / 'progs/test.mdl').write_bytes(alias())
            (maps / 'aa.bsp').write_bytes(bsp(actor(ref='1'), 0))
            (maps / 'zz.bsp').write_bytes(bsp(actor(ref='2') + actor(ref='3') + actor(ref='4'), 0))
            with patch.object(build_parallel, 'ordered_map', recording):
                report = cag.audit(maps, jobs=4)
            serial = cag.audit(maps, jobs=1)
        self.assertIsNotNone(seen.get('cost'), 'the measurements go out in map order')
        first = sorted(seen['items'], key=lambda task: -seen['cost'](task))[0]
        self.assertEqual(Path(first[0]).name, 'zz.bsp')
        self.assertEqual(json.dumps(report, indent=2), json.dumps(serial, indent=2))   # results in map order
        self.assertEqual([row['map'] for row in report['rows']], ['aa', 'zz', 'zz', 'zz'])

    def test_owner_refusals_land_in_their_rows_through_workers(self):
        with tempfile.TemporaryDirectory() as temp:
            maps = refusal_world(temp)
            serial = json.dumps(cag.audit(maps, jobs=1), indent=2)
            pooled = json.dumps(cag.audit(maps, jobs=3), indent=2)
        self.assertEqual(pooled, serial)
        errors = {row['reference']: row.get('error') for row in json.loads(serial)['rows']}
        self.assertEqual(errors['1'], 'Missing owner BSP: bm001')
        self.assertEqual(errors['2'], 'No owning core for actor in balmora')
        self.assertEqual(errors['3'], 'Missing owner directory: seyda')
        self.assertIsNone(errors['4'])


if __name__ == '__main__':
    unittest.main()
