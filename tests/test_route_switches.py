# SPDX-License-Identifier: GPL-3.0-only
"""The switches a route uses on its way (tools/route_switches.py, ROUTE-SWITCH-PRESS-77): the table read from a
synthetic plugin (which placed switch moves which placed gate outdoors, the load doors beside a gate), the legs that
pass a gate without a USE of its switch, the switch on the side a leg comes from, the USE lines it proposes, and the
repository's table for the main quest's Ghostgate as the main quest macro uses it."""
import io
import json
import struct
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]

import map_paths as mp  # noqa: E402
import route_switches as rs  # noqa: E402


def sub(tag, data):
    return tag.encode() + struct.pack('<I', len(data)) + data


def record(tag, data, flags=0):
    return tag.encode() + struct.pack('<III', len(data), 0, flags) + data


def z(text):
    return text.encode() + b'\0'


def script(name, text):
    return record('SCPT', sub('SCHD', name.encode().ljust(32, b'\0') + bytes(20)) + sub('SCTX', text.encode()))


def base(tag, identifier, script_name=''):
    return record(tag, sub('NAME', z(identifier)) + sub('MODL', z('x\\a.nif')) +
                  (sub('SCRI', z(script_name)) if script_name else b''))


def ref(number, identifier, x, y, z_, door=False):
    out = sub('FRMR', struct.pack('<I', number)) + sub('NAME', z(identifier))
    if door:
        out += sub('DODT', struct.pack('<6f', 0, 0, 0, 0, 0, 0))
    return out + sub('DATA', struct.pack('<6f', x, y, z_, 0, 0, 0))


def cell(name, *refs, grid=None):
    flags, gx, gy = (0, grid[0], grid[1]) if grid else (1, 0, 0)
    return record('CELL', sub('NAME', z(name)) + sub('DATA', struct.pack('<Iii', flags, gx, gy)) + b''.join(refs))


def plugin():
    raw = script('OpenA', 'begin OpenA\nif ( OnActivate == 1 )\n  "t_portcullis_a"->MoveWorld z 70\nendif\nend')
    raw += script('OpenB', 'begin OpenB\nif ( OnActivate == 1 )\n  "t_portcullis_b"->MoveWorld z 70\nendif\nend')
    raw += script('Crank', 'begin Crank\nif ( OnActivate == 1 )\n  "t_door_l"->Rotate z 90\n'
                  '  "t_door_r"->Rotate z -90\nendif\nend')
    raw += script('Lamp', 'begin Lamp\nif ( OnActivate == 1 )\n  "t_lamp"->Disable\nendif\nend')
    raw += script('Timer', 'begin Timer\n  "t_portcullis_a"->MoveWorld z 1\nend')
    raw += script('Many', 'begin Many\nif ( OnActivate == 1 )\n  "t_post"->MoveWorld z 5\nendif\nend')
    raw += script('Elsewhere', 'begin Elsewhere\nif ( OnActivate == 1 )\n  "t_room_gate"->MoveWorld z 5\nendif\nend')
    for ident, s in (('t_switch_a', 'OpenA'), ('t_switch_b', 'OpenB'), ('t_crank', 'Crank'), ('t_lamp_switch', 'Lamp'),
                     ('t_timer', 'Timer'), ('t_many', 'Many'), ('t_room_lever', 'Elsewhere'),
                     ('t_portcullis_a', ''), ('t_portcullis_b', ''), ('t_lamp', ''), ('t_post', ''),
                     ('t_room_gate', '')):
        raw += base('ACTI', ident, s)
    raw += base('DOOR', 't_door_l') + base('DOOR', 't_door_r') + base('DOOR', 't_load')
    raw += cell('Gate', ref(1, 't_switch_a', 1000, 500, 0), ref(2, 't_portcullis_a', 1000, 1000, 100),
                ref(3, 't_switch_a', 1000, 1300, 0), ref(4, 't_switch_b', 1000, 1600, 0),
                ref(5, 't_portcullis_b', 1000, 2000, 100), ref(6, 't_timer', 900, 900, 0),
                ref(7, 't_lamp_switch', 1100, 900, 0), ref(8, 't_lamp', 1100, 950, 0),
                ref(9, 't_load', 1000, 2400, 0, door=True), ref(10, 't_many', 0, 0, 0), ref(11, 't_post', 10, 0, 0),
                ref(12, 't_post', 20, 0, 0), grid=(0, 0))
    raw += cell('Citadel', ref(20, 't_crank', 5200, 4500, 0), ref(21, 't_door_l', 5000, 5000, 0),
                ref(22, 't_door_r', 5000, 5000, 0), ref(23, 't_load', 4870, 5000, 0, door=True),
                ref(24, 't_load', 9000, 9000, 0, door=True), grid=(0, 1))
    raw += cell('A room', ref(30, 't_room_lever', 0, 0, 0), ref(31, 't_room_gate', 10, 10, 0),
                ref(32, 't_load', 1000, 1000, 100, door=True))
    return raw


TABLE = dict(rs.table_rows(plugin()), schema=rs.SCHEMA)


class Table(unittest.TestCase):
    def test_which_switch_moves_which_gate(self):
        rows = {g['ref']: g for g in TABLE['gates']}
        self.assertEqual(sorted(rows), [2, 5, 21, 22])
        self.assertEqual((rows[2]['id'], rows[2]['verb'], rows[2]['at'], [s['ref'] for s in rows[2]['switches']]),
                         ('t_portcullis_a', 'moves', [1000.0, 1000.0, 100.0], [1, 3]))
        self.assertEqual([s['ref'] for s in rows[5]['switches']], [4])
        self.assertEqual([(rows[k]['verb'], [s['ref'] for s in rows[k]['switches']]) for k in (21, 22)],
                         [('turns', [20]), ('turns', [20])])
        # not a gate: a disable (the lamp), a script without OnActivate (the timer), an id placed twice outdoors
        # (counted apart, never paired by a guess), an activator and its object in a room
        self.assertEqual(TABLE['unpaired'], [{'switch': 't_many', 'moves': 't_post', 'placed': 2}])
        # the load doors near a gate (the room's and the far one are not)
        self.assertEqual([d['ref'] for d in TABLE['doors']], [9, 23])
        self.assertEqual(json.loads(json.dumps(TABLE)), TABLE)        # plain JSON: ids, references, positions only


class Check(unittest.TestCase):
    NORTH = [[1000, 0, 0], [1000, 2200, 0]]

    def test_a_leg_through_both_gates(self):
        found = rs.passes(self.NORTH, None, TABLE)
        self.assertEqual([(p['leg'], p['gate'], p['switch'], p['used']) for p in found],
                         [(0, 2, 1, False), (0, 5, 4, False)])        # in the leg's order; each its south switch
        self.assertEqual(rs.look_texts(found, 2), [
            'leg 1 t_portcullis_a (ref 2) (its switch not used: USE ref 1 before point 2)',
            'leg 1 t_portcullis_b (ref 5) (its switch not used: USE ref 4 before point 2)'])
        # the way back south: the switch on the north side of the first gate it meets
        south = [[1000, 2200, 0], [1000, 0, 0]]
        self.assertEqual([(p['gate'], p['switch']) for p in rs.passes(south, None, TABLE)], [(5, 4), (2, 3)])

    def test_used_by_its_reference_or_its_id(self):
        for uses in ([[], [{'ref': 1}, {'ref': 4}]], [[], [{'ref': 3}, {'record': 'T_Switch_B'}]]):
            self.assertEqual(rs.look_texts(rs.passes(self.NORTH, uses, TABLE), 2), [], uses)
        # a USE before another point does not count for this leg
        three = [[1000, 0, 0], [1000, 200, 0], [1000, 2200, 0]]
        self.assertEqual(len(rs.look_texts(rs.passes(three, [[], [{'ref': 1}, {'ref': 4}], []], TABLE), 3)), 2)

    def test_what_is_not_passed(self):
        self.assertEqual(rs.passes([[1300, 0, 0], [1300, 2200, 0]], None, TABLE), [])    # 300 across: beside it
        self.assertEqual(rs.passes([[1000, 0, 700], [1000, 2200, 700]], None, TABLE), [])  # 600 above it
        self.assertEqual(rs.passes([[1000, 0, 0], [1000, 900, 0]], None, TABLE), [])     # stops in front of it
        self.assertEqual(rs.passes([[1000, 1000, 0], [1000, 1500, 0]], None, TABLE), [])  # sets out from its place
        self.assertEqual(rs.passes([[1000, 0, 0]], None, TABLE), [])
        self.assertEqual(rs.passes(self.NORTH, None, rs.EMPTY), [])

    def test_the_end_to_a_door_behind_a_gate(self):
        points = [[5600, 4000, 0], [5300, 5000, 0]]          # in front of the doors; the load door behind them
        find = {'kind': 'door', 'ref': 23}
        found = rs.passes(points, None, TABLE, find)
        self.assertEqual([(p['leg'], p['gate'], p['end'], p['switch']) for p in found], [(1, 21, 23, 20), (1, 22, 23, 20)])
        self.assertEqual(rs.look_texts(found, 2)[0],
                         'the end (FIND door ref 23) t_door_l (ref 21) (its switch not used: USE ref 20 before point 2)')
        self.assertEqual(rs.look_texts(rs.passes(points, [[], [{'ref': 20}]], TABLE, find), 2), [])
        self.assertEqual(rs.passes(points, None, TABLE, {'kind': 'npc', 'ref': 23}), [])
        self.assertEqual(rs.passes(points, None, TABLE, {'kind': 'door', 'ref': 24}), [])   # not behind a gate

    def test_proposed_uses(self):
        self.assertEqual(rs.propose_uses(self.NORTH, None, TABLE), [[], [{'ref': 1}, {'ref': 4}]])
        self.assertEqual(rs.propose_uses(self.NORTH, [[], [{'ref': 3}]], TABLE), [[], [{'ref': 3}, {'ref': 4}]])
        points = [[5600, 4000, 0], [5300, 5000, 0]]
        self.assertEqual(rs.propose_uses(points, None, TABLE, {'kind': 'door', 'ref': 23}), [[], [{'ref': 20}]])
        text = mp.awpoint_text(self.NORTH, uses=rs.propose_uses(self.NORTH, None, TABLE))
        self.assertIn('1000 0 0\nUSE ref 1\nUSE ref 4\n1000 2200 0\n', text)


class Command(unittest.TestCase):
    def run_check(self, text, table):
        with tempfile.TemporaryDirectory() as tmp:
            f, t = Path(tmp) / 'r.awpoint', Path(tmp) / 'table.json'
            f.write_text(text, encoding='ascii')
            t.write_text(json.dumps(table), encoding='utf-8')
            out = io.StringIO()
            with redirect_stdout(out):
                code = rs.main(['check', str(f), '--table', str(t)])
            return code, out.getvalue()

    def test_check(self):
        bare = 'AWPOINT 1\nEXTERIOR\n1000 0 0\n1000 2200 0\n'
        code, out = self.run_check(bare, TABLE)
        self.assertEqual(code, 1)
        self.assertIn('to look at: leg 1 t_portcullis_a (ref 2) (its switch not used: USE ref 1 before point 2)', out)
        code, out = self.run_check(bare.replace('1000 2200', 'USE ref 1\nUSE ref 4\n1000 2200'), TABLE)
        self.assertEqual((code, 'NOT used' in out), (0, False))
        self.assertEqual(self.run_check('AWPOINT 1\nINTERIOR "x"\n1000 0 0\n1000 2200 0\n', TABLE)[0], 0)
        self.assertEqual(self.run_check(bare, {'schema': 'something else'})[0], 2)


class Repository(unittest.TestCase):
    """config/route-switches.json, written by `route_switches.py make` from the masters: the Ghostgate rows the main
    quest's own macro (tests/macros/quests/main/from_keening_sold_to_facility.awdbg) uses its switches by."""

    def test_ghostgate_as_the_main_quest_uses_it(self):
        table = rs.load()
        self.assertEqual(table['schema'], rs.SCHEMA)
        rows = {g['ref']: g for g in table['gates']}
        self.assertEqual((rows[248226]['id'], rows[248226]['verb'], sorted(s['ref'] for s in rows[248226]['switches'])),
                         ('ex_gg_portcullis_01', 'moves', [296005, 296007]))
        self.assertEqual((rows[248225]['id'], sorted(s['ref'] for s in rows[248225]['switches'])),
                         ('ex_gg_portcullis_02', [296004, 437731]))
        macro = (ROOT / 'tests/macros/quests/main/from_keening_sold_to_facility.awdbg').read_text(encoding='utf-8')
        for r in (296005, 437731, 248226, 248225):
            self.assertIn(str(r), macro)
        # Ghostgate walked north: the south switch, then the one between the gates, as the macro presses them
        bare = [[20769, 38483, 1183], [20792, 42003, 1684]]
        self.assertEqual(rs.propose_uses(bare, None, table), [[], [{'ref': 296005}, {'ref': 437731}]])
        example = mp.parse_awpoint((ROOT / 'tests/macros/waypoints/examples/switch.awpoint').read_text(encoding='ascii'))
        self.assertEqual(example['uses'], [[], [{'ref': 296005}, {'ref': 437731}]])
        self.assertEqual(rs.look_texts(rs.passes(example['points'], example['uses'], table), 2), [])

    def test_the_file_is_the_written_form(self):
        text = rs.TABLE.read_text(encoding='utf-8')
        value = json.loads(text)
        self.assertEqual(text, json.dumps(value, indent=1) + '\n')
        self.assertEqual((value['near'], value['level'], value['door_near']), (rs.NEAR, rs.LEVEL, rs.DOOR_NEAR))
        self.assertEqual(value['masters'], list(rs.MASTERS))


if __name__ == '__main__':
    unittest.main()
