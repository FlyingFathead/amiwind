# SPDX-License-Identifier: GPL-3.0-only
"""Per-node movers of animated world objects (tools/object_movers.py, ENDGAME-CHAMBER-COLLAPSE-63, DOOR-MOVERS-56).

Synthetic data only (the model and keyframe files of tests/test_creature_pose.py): a group that moves one node is
found with how far it moves, the still nodes are not movers, the track record round-trips within its steps, sound
keys land on their frames, and a bad record is refused."""
import math
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# src/ ahead of tools/: tools/mwad.py would hide the src/mwad package (BUILD-ACTOR-LIBRARY-MWAD-PATH-47)
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

import object_movers as M  # noqa: E402


class Rig(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from test_creature_pose import FILES, model, kf, reader
        import creature_pose
        from prepare_scenery import nif_reader
        files = dict(FILES)
        files['meshes/i/xthing.nif'] = model()
        files['meshes/i/xthing.kf'] = kf(
            [(0.0, 'idle: start'), (0.0, 'idle: stop'), (0.0, 'death1: start'), (0.5, 'sound: endboom1'),
             (2.0, 'death1: stop')],
            [(b'Bone', (1, [(0.0, (0, 0, 0)), (2.0, (80, 0, 0))]))])
        files['meshes/i/thing.nif'] = b'plain'
        cls.rig = creature_pose.CreatureRig(nif_reader(), reader(files), 'meshes/i/thing.nif', False)

    def test_window(self):
        self.assertEqual(M.group_window(self.rig, 'death1')[1:], (0.0, 2.0))
        with self.assertRaises(ValueError):
            M.group_window(self.rig, 'death2')

    def test_only_the_keyed_node_moves(self):
        nodes = M.moved_nodes(self.rig, 'death1')
        self.assertEqual([n['name'] for n in nodes], ['bone'])
        self.assertAlmostEqual(nodes[0]['move'], 80.0, places=1)
        self.assertLess(nodes[0]['turn'], 0.5)

    def test_track_and_record_round_trip(self):
        nodes = M.moved_nodes(self.rig, 'death1')
        track = M.tracks(self.rig, 'death1', nodes)
        n = nodes[0]['node']
        self.assertEqual(len(track[n]), 17)                     # 2 s at 8 frames a second, both ends
        self.assertAlmostEqual(track[n][-1][0] - track[n][0][0], 80.0, places=3)
        sounds = M.sound_keys(self.rig, 'death1')
        self.assertEqual(sounds, [(4, 'endboom1')])
        data = M.pack({n: 'bone'}, track, sounds=sounds)
        back = M.unpack(data)
        self.assertEqual((back['names'], back['sounds'], back['rate']), ({n: 'bone'}, sounds, 8.0))
        for a, b in zip(track[n], back['track'][n]):
            for x, y in zip(a[:3], b[:3]):
                self.assertLessEqual(abs(x - y), back['unit'])
            for x, y in zip(a[3:], b[3:]):
                self.assertLessEqual(abs(x - y), 1.0 / M.Q)
        sheet = M.budget(data, nodes)
        self.assertEqual((sheet['movers'], sheet['frames'], sheet['seconds']), (1, 17, 2.0))
        self.assertEqual(sheet['record_bytes'], len(data))


class Riders(unittest.TestCase):
    """A geometry node fixed on a moving limb rides the limb (one track); a node turning on it stays a mover."""

    def rig(self, child_turns):
        import numpy as np

        class Fake:
            model = 'fake'
            nodes = [('root', -1), ('limb', 0), ('piece', 1)]
            sources = [{'events': {'death1: start': 0.0, 'death1: stop': 1.0}, 'keys': []}]

            def worlds(self, si, t):
                def m(angle, x):
                    c, s = math.cos(angle), math.sin(angle)
                    out = np.eye(4)
                    out[:3, :3] = [[c, s, 0], [-s, c, 0], [0, 0, 1]]
                    out[3, :3] = [x, 0, 0]
                    return out
                limb = m(0.0, 100.0 * t)
                piece = m(child_turns * t, 0.0) @ limb
                return [np.eye(4), limb, piece]
        return Fake()

    def test_fixed_piece_rides(self):
        riders = []
        movers = M.moved_nodes(self.rig(0.0), 'death1', riders=riders)
        self.assertEqual([n['name'] for n in movers], ['limb'])
        self.assertEqual([(n['name'], n['rides']) for n in riders], [('piece', 'limb')])

    def test_turning_piece_is_a_mover(self):
        movers = M.moved_nodes(self.rig(1.0), 'death1')
        self.assertEqual([n['name'] for n in movers], ['limb', 'piece'])

    def test_ride_off_keeps_every_moved_node(self):
        self.assertEqual(len(M.moved_nodes(self.rig(0.0), 'death1', ride=False)), 2)


class Format(unittest.TestCase):
    def test_quaternion_of_a_quarter_turn(self):
        c, s = math.cos(math.pi / 2), math.sin(math.pi / 2)
        row = [[c, s, 0], [-s, c, 0], [0, 0, 1]]                # p @ row turns +x to +y: 90 degrees about z
        q = M.quaternion(row)
        self.assertAlmostEqual(q[0], math.sqrt(.5), places=6)
        self.assertAlmostEqual(q[3], math.sqrt(.5), places=6)

    def test_bad_records_refused(self):
        with self.assertRaises(ValueError):
            M.pack({}, {})
        with self.assertRaises(ValueError):
            M.pack({1: 'a', 2: 'b'}, {1: [(0,) * 7] * 3, 2: [(0,) * 7] * 4})
        good = M.pack({1: 'a'}, {1: [(1, 2, 3, 1, 0, 0, 0)] * 2})
        with self.assertRaises(ValueError):
            M.unpack(b'XXXX' + good[4:])
        with self.assertRaises(ValueError):
            M.unpack(good + b'\0')
        with self.assertRaises(ValueError):
            M.unpack(good[:4] + struct.pack('>H', 9) + good[6:])

    def test_record_size(self):
        data = M.pack({1: 'a'}, {1: [(0, 0, 0, 1, 0, 0, 0)] * 214}, sounds=[(0, 'endboom1')])
        self.assertEqual(len(data), 20 + 36 + 32 + 214 * 14)


def _square(x0, material):
    """Two faces of a unit square at X0 (positions, uv, colour), MATERIAL for both."""
    v = [(x0, 0.0, 0.0, 0.0, 0.0, 255, 255, 255, 255), (x0 + 1, 0.0, 0.0, 1.0, 0.0, 255, 255, 255, 255),
         (x0 + 1, 1.0, 0.0, 1.0, 1.0, 255, 255, 255, 255), (x0, 1.0, 0.0, 0.0, 1.0, 255, 255, 255, 255)]
    return v, [(0, 1, 2, material), (0, 2, 3, material)]


class Cut(unittest.TestCase):
    """cut_room (ENDGAME-CHAMBER-COLLAPSE-63): a listed object's placement becomes one placement per mover part, each
    part its nodes' own faces unreduced; the collision follows the original (an authored one stays on the still part,
    a model without one keeps each part's own faces, which turn with it: the row's SOLID flag). On the builder of
    v0.0.72-dev5 there was no cut at all: the object stayed one placed model that nothing moves."""

    CHAINS = {'root[0]/children[0]': [(0, 'root')],
              'root[0]/children[1]/children[0]': [(0, 'root'), (1, 'arm')],
              'root[0]/children[1]/children[1]/children[0]': [(0, 'root'), (1, 'arm'), (2, 'hand')],
              'root[0]/children[2]/children[0]': [(0, 'root'), (3, 'leg')]}

    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def room(self, collision=False, still=True, nonsolid=False):
        import hashlib
        from mwad.scene import pack_geometry
        shapes = list(self.CHAINS) if still else list(self.CHAINS)[1:]
        vertices, faces = [], []
        for k, _ in enumerate(shapes):
            v, f = _square(2.0 * k, k)
            faces += [(a + len(vertices), b + len(vertices), c + len(vertices), m) for a, b, c, m in f]
            vertices += v
        packet = pack_geometry(vertices, faces, len(shapes))
        other = pack_geometry(*_square(0.0, 0), 1)
        archive = self.dir / 'scenery.mwpak'
        with open(archive, 'wb') as out:
            out.write(packet + bytes(-len(packet) % 512))
            at = out.tell()
            out.write(other)
            if collision:
                out.write(bytes(-out.tell() % 512))
                coll_at = out.tell()
                out.write(other)

        def rec(offset, raw):
            return {'offset': offset, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        model = dict(rec(0, packet), source='meshes\\i\\thing.nif', vertices=len(vertices), triangles=len(faces),
                     materials=[{'source_shape_path': s, 'texture_index': k} for k, s in enumerate(shapes)],
                     textures=list(range(len(shapes))), collision=rec(coll_at, other) if collision else None,
                     source_collision={'mode': 'nonsolid' if nonsolid else 'unchanged'}, flames=[{'at': [0, 0, 0]}])
        crate = dict(rec(at, other), source='meshes\\o\\crate.nif', vertices=4, triangles=2,
                     materials=[{'source_shape_path': 'root[0]', 'texture_index': 0}], textures=[0], collision=None)
        models = [model, crate]
        selected = [{'number': 197818, 'model_index': 0, 'position': [1, 2, 3], 'scale': 1.0},
                    {'number': 5, 'model_index': 1, 'position': [0, 0, 0], 'scale': 1.0}]
        plan = {'i/thing.nif': {'chains': self.CHAINS, 'movers': [{'node': 3, 'name': 'leg'}, {'node': 1, 'name': 'arm'}],
                                'riders': [{'node': 2, 'name': 'hand', 'rides': 'arm'}], 'rest_offsets': {1: (0.0, 0.0)}}}
        return models, selected, archive, plan, (vertices, faces)

    def faces_of(self, models, archive, index):
        from mwad.scene import read_asset, unpack_geometry
        with open(models[index]['_archive'], 'rb') as f:
            v, fs, _ = unpack_geometry(read_asset(f, models[index]))
        return {tuple(sorted(tuple(round(c, 6) for c in v[i][:3]) for i in face[:3])) for face in fs}

    def test_parts_hold_the_source_faces_unreduced(self):
        models, selected, archive, plan, (sv, sf) = self.room()
        out, rows, report = M.cut_room(models, selected, archive, self.dir / 'movers.mwpak', plan)
        parts = [r for r in out if r.get('mover_of') == 197818]
        self.assertEqual(len(parts), 3)                      # the still part, the arm (with its hand), the leg
        self.assertEqual([r for r in out if r['number'] == 5], [selected[1]])   # the crate is left as it is
        source = {tuple(sorted(tuple(round(c, 6) for c in sv[i][:3]) for i in f[:3])) for f in sf}
        held = set()
        for r in parts:
            got = self.faces_of(models, archive, r['model_index'])
            self.assertFalse(held & got)                     # every face in exactly one part
            held |= got
            self.assertEqual(r['position'], [1, 2, 3])       # every part at the object's own spot
        self.assertEqual(held, source)
        sheet = report['meshes\\i\\thing.nif']
        self.assertEqual(sum(p['triangles'] for p in sheet['parts']), sheet['source_triangles'])
        self.assertEqual([p['part'] for p in sheet['parts']], ['still', '1 arm', '3 leg'])
        self.assertEqual([p['triangles'] for p in sheet['parts']], [2, 4, 2])   # the hand rides on the arm
        # rows: the placement number, the object, the mover (STILL, then the movers in node order), the flags
        self.assertEqual([(n - M.MOVER_BASE, ref, mover) for n, ref, mover, _ in rows],
                         [(0, 197818, M.STILL), (1, 197818, 0), (2, 197818, 1)])
        self.assertEqual([len(models[r['model_index']]['flames']) for r in parts], [1, 0, 0])

    def test_authored_collision_stays_on_the_still_part(self):
        models, selected, archive, plan, _ = self.room(collision=True)
        out, rows, report = M.cut_room(models, selected, archive, self.dir / 'movers.mwpak', plan)
        parts = [models[r['model_index']] for r in out if r.get('mover_of')]
        self.assertEqual(parts[0]['collision'], models[0]['collision'])
        for part in parts[1:]:
            self.assertIsNone(part['collision'])
            self.assertEqual(part['source_collision']['mode'], 'nonsolid')
        self.assertEqual([flags for *_, flags in rows], [0, 0, 0])
        self.assertEqual([p['collision'] for p in report['meshes\\i\\thing.nif']['parts']],
                         ['authored', 'none', 'none'])

    def test_drawn_collision_turns_with_each_part(self):
        """The rope bridge: no authored collision, so every part (the bridge's one moving part) collides with its own
        faces, solid (not nonsolid, no collision of the whole model), flagged SOLID for the engine."""
        models, selected, archive, plan, _ = self.room(collision=False, still=False)
        out, rows, report = M.cut_room(models, selected, archive, self.dir / 'movers.mwpak', plan)
        parts = [models[r['model_index']] for r in out if r.get('mover_of')]
        self.assertEqual(len(parts), 2)
        for part in parts:
            self.assertFalse(part.get('collision'))
            self.assertNotEqual(part['source_collision']['mode'], 'nonsolid')
        self.assertEqual([flags for *_, flags in rows], [M.SOLID, M.SOLID])
        self.assertEqual({p['collision'] for p in report['meshes\\i\\thing.nif']['parts']}, {'own faces'})

    def test_a_nonsolid_model_stays_nonsolid(self):
        models, selected, archive, plan, _ = self.room(nonsolid=True)
        _, rows, report = M.cut_room(models, selected, archive, self.dir / 'movers.mwpak', plan)
        self.assertEqual([flags for *_, flags in rows], [0, 0, 0])
        self.assertEqual(report['meshes\\i\\thing.nif']['collision'], 'none')

    def test_authored_collision_without_a_still_part_is_refused(self):
        models, selected, archive, plan, _ = self.room(collision=True, still=False)
        with self.assertRaises(ValueError):
            M.cut_room(models, selected, archive, self.dir / 'movers.mwpak', plan)

    def test_nothing_listed_writes_nothing(self):
        models, selected, archive, _, _ = self.room()
        out, rows, report = M.cut_room(models, selected, archive, self.dir / 'movers.mwpak', {})
        self.assertEqual((out, rows, report), (selected, [], {}))
        self.assertFalse((self.dir / 'movers.mwpak').exists())


class TrackFile(unittest.TestCase):
    def test_round_trip_with_flags(self):
        record = M.pack({1: 'a'}, {1: [(0, 0, 0, 1, 0, 0, 0), (4, 0, 0, 1, 0, 0, 0)]}, sounds=[(1, 'ropebridge')])
        rows = [(M.MOVER_BASE + 1, 197672, 0, M.SOLID), (M.MOVER_BASE, 197818, M.STILL, 0)]
        data = M.room_track_file({197672: record, 197818: record}, rows)
        back = M.read_room_track_file(data)
        self.assertEqual(back['rows'], sorted(rows))
        self.assertEqual(back['records'], {197672: record, 197818: record})
        self.assertEqual(data[:4], b'AWRT')
        self.assertEqual(len(data), 12 + 2 * M.ROW.size + 4 + 2 * (8 + len(record) + (-len(record) % 4)))
        with self.assertRaises(ValueError):
            M.read_room_track_file(data + b'\0\0\0\0')

    def test_over_the_engine_limit_is_refused(self):
        big = M.pack({1: 'a'}, {1: [(0, 0, 0, 1, 0, 0, 0)] * 20000})
        with self.assertRaises(ValueError):
            M.room_track_file({1: big}, [(M.MOVER_BASE, 1, 0, 0)])

    def test_scaled_record_moves_its_pieces_as_far(self):
        record = M.pack({1: 'a'}, {1: [(0, 0, 0, 1, 0, 0, 0), (8, 0, 0, 1, 0, 0, 0)]})
        twice = M.unpack(M.scaled_record(record, 2.0))
        self.assertAlmostEqual(twice['track'][1][-1][0], 16.0, delta=twice['unit'])
        self.assertIs(M.scaled_record(record, 1.0), record)


class Listed(unittest.TestCase):
    def test_the_repo_list(self):
        rows = M.listed()
        self.assertEqual(sorted(rows), ['i/in_akulakhan00.nif', 'i/in_dagoth_bridge00.nif'])
        self.assertEqual({k: r['group'] for k, r in rows.items()}, dict.fromkeys(rows, 'death1'))
        self.assertEqual(rows['i/in_akulakhan00.nif']['sounds'], ['endboom1', 'endboom2', 'endboom3', 'endboom4'])
        self.assertEqual(rows['i/in_dagoth_bridge00.nif']['sounds'], ['ropebridge'])

    def test_an_object_needs_its_sound_list(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'movers.json'
            path.write_text(json.dumps({'format': 1, 'objects': {'i/x.nif': {'group': 'death1', 'reason': 'r'}}}))
            with self.assertRaises(ValueError):
                M.listed(path)

    def test_the_sounds_must_be_the_groups_keys(self):
        M.check_sounds('x', [(2, 'endboom1'), (4, 'EndBoom2'), (78, 'endboom1')], ['endboom2', 'endboom1'])
        with self.assertRaises(ValueError):
            M.check_sounds('x', [(2, 'endboom1')], ['endboom1', 'endboom2'])
        with self.assertRaises(ValueError):
            M.check_sounds('x', [(0, 'ropebridge')], [])


class MoverSounds(unittest.TestCase):
    """tools/mwscript/moversound.py: the listed sound ids interned in the script file's sound rows, so the engine finds
    each key's sound by name (on v0.0.72-dev5 none of them was a row: the collapse could not have sounded)."""

    def test_ids_of_the_repo_list(self):
        from mwscript.moversound import mover_sound_ids
        self.assertEqual([s for s, _ in mover_sound_ids()],
                         ['endboom1', 'endboom2', 'endboom3', 'endboom4', 'ropebridge'])

    def test_interned_through_the_program(self):
        from mwscript.moversound import intern_mover_sounds

        class Sounds:
            def __init__(self):
                self.rows = []

        class Program:
            def __init__(self):
                self.sounds = Sounds()

            def sound(self, name, why):
                self.sounds.rows.append({'id': name, 'resolved': name != 'ropebridge', 'reason': 'not converted'})
                return len(self.sounds.rows) - 1
        program = Program()
        report = intern_mover_sounds(program)
        self.assertEqual([r['id'] for r in program.sounds.rows],
                         ['endboom1', 'endboom2', 'endboom3', 'endboom4', 'ropebridge'])
        self.assertEqual(report['sounds'], ['endboom1', 'endboom2', 'endboom3', 'endboom4'])
        self.assertEqual(report['not_mapped'], [{'name': 'ropebridge', 'reason': 'not converted'}])

    def test_the_stage_interns_them_and_keys_the_list(self):
        stage = (ROOT / 'tools/prepare_mwscript.py').read_text(encoding='utf-8')
        self.assertIn('intern_mover_sounds(program)', stage)
        self.assertLess(stage.index('intern_mover_sounds(program)'), stage.index('awms.write(program'))
        self.assertIn("inputs['object-movers.json']", stage)


class StageArchive(unittest.TestCase):
    """The parts' geometry goes to the interiors stage's own work folder, one file per record: the room stage's work
    folder it reads is another stage's output, and the four types of a room are cut side by side (a shared file there
    was written by each type's task at once, and into the earlier run's folder)."""

    def test_room_input_needs_a_file_of_its_own(self):
        import tempfile
        from chim import interior
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / 'room'
            (work / 'source').mkdir(parents=True)
            (work / 'source/scenery-index.json').write_text('{"models": [], "references": [], "textures": []}')
            (work / interior.PLACEMENTS_FILE).write_text('[]')
            with self.assertRaisesRegex(ValueError, 'a file of their own'):
                interior.room_input(work, b'', 'qbsp', 1, None, None, Path(tmp), movers={'x': {}})
            self.assertEqual(sorted(p.name for p in (work / 'source').iterdir()), ['scenery-index.json'])

    def test_the_task_names_it_under_the_stage_work_per_record(self):
        source = (ROOT / 'tools/chim/interior.py').read_text(encoding='utf-8')
        task = source[source.index('def _room_task'):]
        task = task[:task.index('\ndef ')]
        self.assertIn('Path(task[9]).parent / MOVERS_DIR', task)
        self.assertIn('TYPE_SUFFIX', task)
        self.assertIn('movers_archive=movers_archive', task)
        self.assertNotIn("work / 'source' / ", source[source.index('def room_input'):source.index('def _room_task')])


if __name__ == '__main__':
    unittest.main()
