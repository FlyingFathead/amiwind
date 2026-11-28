# SPDX-License-Identifier: GPL-3.0-only
"""CREATURE-OWN-TABLE-NO-ITEM-BONES-69: a creature on an animation table of its own keeps the bones its weapon and
shield hang on, so its item tag can name them and it holds what its record has equipped.

The original attaches a creature's weapon to its skeleton's "Weapon Bone" and its shield to its "Shield Bone" (rule
from OpenMW apps/openmw/mwrender/creatureanimation.cpp CreatureWeaponAnimation::updatePart). A table of a creature's
own kept only the bones its keys move, merged under the drift limit: the riekling's skeleton has both item bones and
its table kept neither (no key moves the weapon bone; the shield bone moves too little to be kept by its drift), so
the ten riekling records could hold nothing; Barilzar's (`lich_barilzar`) kept the weapon bone only because its keys
move it. Now the actor library builds such a table with every item bone the skeleton has, never merged
(creature_tables.own_table on own_bones, through library_unit), its record names their places, and the item tag of
an armed creature on a table of its own names them (creature_held_tags.write).

Checked on made-up files (no game data in the repo): the old table drops both item bones, the new one keeps them and
names their places, with the same groups and frames; a skeleton without item bones gets exactly the old table; the
whole route keeps them too; the tag of a table of its own names its bones (-1 for a bone the skeleton lacks) and the
engine reads it; a flagged record the library does not plan still gives its mesh's model a tag; the actor library's
worker is unit() line for line but for the item bones, and the room and area stages' worker keeps its keys (none of
the new code is in its reach).
"""
import ast
import difflib
import inspect
import io
import os
import shutil
import struct
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
SRC = ROOT / 'engine' / 'aga' / 'src'

ITEM_KEYS = [(0.0, 'idle: start'), (1.0, 'idle: stop'), (1.0, 'death1: start'), (2.0, 'death1: stop')]


def armed_model():
    """Root -> Bone (a box) holding 'Weapon Bone' 5 units up, and Arm (a box) holding 'Shield Bone' 3 units up."""
    from prepare_scenery import nif_reader
    from test_creature_pose import box, node
    N = nif_reader()
    d = N.Data(version=0x04000002)
    weapon = node(N, b'Weapon Bone', [], z=5.0)
    shield = node(N, b'Shield Bone', [], z=3.0)
    d.roots = [node(N, b'Root', [node(N, b'Bone', [box(N, b'Tri Bone', 0), weapon]),
                                 node(N, b'Arm', [box(N, b'Tri Arm', 20), shield])])]
    s = io.BytesIO()
    d.write(s)
    return s.getvalue()


def armed_files():
    """The made-up armed creature r/armed.nif: its keys move Bone and Arm, and the Shield Bone by a hair (a drift far
    under the limit, as the riekling's); nothing moves the Weapon Bone."""
    from test_creature_pose import FILES, kf, model
    files = dict(FILES)
    files['meshes/r/xbeast.nif'] = model()
    files['meshes/r/xbeast.kf'] = kf(ITEM_KEYS, [(b'Bone', (1, [(0.0, (0, 0, 0)), (2.0, (8, 0, 0))])),
                                                 (b'Dummy', (1, [(0.0, (0, 0, 50)), (2.0, (0, 0, 50))]))])
    files['meshes/r/armed.nif'] = b'plain'
    files['meshes/r/xarmed.nif'] = armed_model()
    files['meshes/r/xarmed.kf'] = kf(ITEM_KEYS, [(b'Bone', (1, [(0.0, (0, 0, 0)), (2.0, (8, 0, 0))])),
                                                 (b'Arm', (1, [(0.0, (0, 0, 0)), (2.0, (0, 8, 0))])),
                                                 (b'Shield Bone', (1, [(0.0, (0, 0, 3)), (2.0, (0, 0, 3.0001))]))])
    return files


class OwnTableItemBoneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = armed_files()

    def rig(self, mesh='r/armed.nif'):
        import creature_tables as T
        from prepare_scenery import nif_reader
        from test_creature_pose import reader
        return T.open_rig(nif_reader(), reader(self.files), mesh, False)

    def test_the_old_own_table_drops_both_item_bones(self):
        """BEFORE (the table the rieklings had): the weapon bone is no animated bone at all and the shield bone is
        merged into its arm by its drift, so the table names neither."""
        import creature_tables as T
        rig = self.rig()
        self.assertEqual(T.item_bones(rig), ['weapon bone', 'shield bone'])
        self.assertNotIn('weapon bone', T.animated_bones(rig))
        self.assertIn('shield bone', T.animated_bones(rig))
        _data, rep = T.table(rig, 'own')
        self.assertNotIn('weapon bone', rep['bone_names'])
        self.assertNotIn('shield bone', rep['bone_names'])
        self.assertIn(('shield bone', 'arm'), [(b, a) for b, a, _ in rep['bones_left_out']])

    def test_the_own_table_keeps_the_item_bones_and_names_their_places(self):
        import creature_tables as T
        import skeletal_actor
        rig = self.rig()
        old, old_rep = T.table(rig, 'own')
        data, rep = T.own_table(rig)
        names = list(rep['bone_names'])
        self.assertIn('weapon bone', names)
        self.assertIn('shield bone', names)
        self.assertEqual(rep['item_bones'], {'weapon bone': names.index('weapon bone'),
                                             'shield bone': names.index('shield bone')})
        # each rides the bone it hangs on in the original skeleton
        parents = skeletal_actor.read_table(data)['parents']
        self.assertEqual(names[parents[names.index('weapon bone')]], 'bone')
        self.assertEqual(names[parents[names.index('shield bone')]], 'arm')
        # the same groups on the same frames: only the two bones are added
        self.assertEqual((rep['names'], rep['frames'], rep['keys']), (old_rep['names'], old_rep['frames'], old_rep['keys']))
        self.assertEqual(rep['bones'], old_rep['bones'] + 2)
        self.assertNotIn('shield bone', [b for b, _, _ in rep['bones_left_out']])
        self.assertNotEqual(data, old)

    def test_item_bones_are_never_merged_even_to_fit(self):
        import creature_tables as T
        rig = self.rig()
        animated = T.animated_bones(rig)
        kept, merged, before = T.own_bones(rig, limit=3)
        self.assertEqual(before, len(animated))
        self.assertIn('weapon bone', kept)
        self.assertIn('shield bone', kept)
        self.assertFalse({'weapon bone', 'shield bone'} & {b for b, _, _ in merged})

    def test_a_skeleton_without_item_bones_gets_exactly_the_old_table(self):
        """Every creature without item bones (Dagoth Ur, the Heart of Lorkhan and most others) keeps its table and its
        model byte for byte, whichever worker builds it."""
        import creature_tables as T
        rig = self.rig('r/beast.nif')
        self.assertEqual(T.item_bones(rig), [])
        old, old_rep = T.table(rig, 'own')
        data, rep = T.own_table(rig)
        self.assertEqual(data, old)
        self.assertEqual(rep['bone_names'], old_rep['bone_names'])
        self.assertEqual(rep['bones_left_out'], old_rep['bones_left_out'])
        self.assertEqual(rep['item_bones'], {})
        self.assertEqual(T.own_bones(rig)[:2], T.merge_plan(rig, T.animated_bones(rig), T.MAX_BONES))

    def test_the_whole_route_keeps_them_too(self):
        import creature_whole
        _data, rep = creature_whole.table(self.rig())
        self.assertEqual(sorted(rep['item_bones']), ['shield bone', 'weapon bone'])
        self.assertEqual(rep['item_bones']['weapon bone'], list(rep['bone_names']).index('weapon bone'))


def _body(function):
    """The lines of FUNCTION after its docstring, stripped."""
    source = textwrap.dedent(inspect.getsource(function))
    tree = ast.parse(source).body[0]
    first = tree.body[1].lineno if isinstance(tree.body[0], ast.Expr) else tree.body[0].lineno
    return [line.strip() for line in source.splitlines()[first - 1:]]


class LibraryWorkerTests(unittest.TestCase):
    def test_the_library_worker_is_unit_but_for_the_item_bones(self):
        """creature_tables.library_unit is unit() line for line except the own table and the item bones' places, so
        a later fix of one cannot leave the other behind unnoticed."""
        import creature_tables as T
        diff = [line for line in difflib.ndiff(_body(T.unit), _body(T.library_unit)) if line[:2] in ('- ', '+ ')]
        self.assertEqual(diff, [
            "- tdata, report = table(rig, 'own')",
            '+ tdata, report = own_table(rig)',
            "+ rep['item_bones'] = {b: list(report['bone_names']).index(b) for b in ITEM_BONES if b in "
            "report['bone_names']}"])

    def test_the_actor_library_bakes_with_it_and_records_the_places(self):
        import creature_library
        source = inspect.getsource(creature_library.bake_skeletal)
        self.assertIn('creature_tables.library_unit((', source)
        self.assertNotIn('creature_tables.unit((', source)
        self.assertIn("'item_bones': rep['item_bones']", source)
        import creature_tables as T
        self.assertIn('ordered_map(library_unit,', inspect.getsource(T.build))

    def test_the_room_and_area_residents_keep_their_worker_and_keys(self):
        """The room and area stages bake their skeletal residents with unit() (creature_residents.skeletal_task); none
        of the item-bone code is in that worker's reach, so their stage keys hold (a change of table() or unit() would
        re-key every room and area stage)."""
        import build_cache
        import creature_residents
        self.assertIn('creature_tables.unit((', inspect.getsource(creature_residents.skeletal_task))
        index = build_cache.SourceIndex(ROOT, top_format=build_cache.STAGE_TOP_FORMAT)
        _python, _data, uncertain, reached = index.entry_units(ROOT / 'tools' / 'creature_residents.py',
                                                                'skeletal_task')
        self.assertFalse(uncertain)
        units = set(reached.get('tools/creature_tables.py', ()))
        self.assertIn('unit', units)
        self.assertIn('table', units)
        self.assertFalse(units & {'library_unit', 'own_table', 'own_bones', 'item_bones', 'ITEM_BONES'}, units)


def skeletal_model(frames):
    """The smallest file actor_frames.skeletal_frames reads as a skeletal model of FRAMES table frames."""
    head = bytearray(84)
    head[:4] = b'IDPO'
    struct.pack_into('<i', head, 4, 6)
    struct.pack_into('<i', head, 60, 1)
    struct.pack_into('<i', head, 68, 1)
    block = bytearray(76)
    block[:4] = b'AWSB'
    struct.pack_into('>I', block, 48, frames)
    return bytes(head) + bytes(block) + bytes(16)


FRAMES = 553


class OwnTableTagTests(unittest.TestCase):
    def setUp(self):
        import creature_held_tags as H
        self.tmp = Path(tempfile.mkdtemp(prefix='aw-creature-own-tags-'))
        (self.tmp / 'progs').mkdir()
        own = b'AWSK' + struct.pack('>H', 2) + bytes(18) + b'frames'
        self.models = {}
        for name, items in (('iceminion', {'weapon bone': 40, 'shield bone': 21}), ('liche_king', {'weapon bone': 28}),
                            ('plain_own', {}), ('goblin03', None)):
            model = 'progs/c_%s_k.mdl' % name
            (self.tmp / model).write_bytes(skeletal_model(FRAMES))
            record = {'model': model, 'method': 'skeletal', 'table': 'progs/k_%s.awsk' % name}
            if name == 'goblin03':
                import creature_tables
                (self.tmp / record['table']).write_bytes(creature_tables.to_appended(own, creature_tables.HUMANOID_TABLE))
            else:
                (self.tmp / record['table']).write_bytes(own)
                record['item_bones'] = items
            self.models['r/%s.nif' % name] = record
        flag = H.WEAPON_AND_SHIELD
        self.planned = {'bases': {
            'bm_riekling': {'flags': flag, 'mesh': 'r/iceminion.nif'},
            'bm_riekling_boarmaster': {'flags': flag, 'mesh': 'r/iceminion.nif'},
            'lich_barilzar': {'flags': flag | 1, 'mesh': 'r/liche_king.nif'},
            'plain thing': {'flags': flag, 'mesh': 'r/plain_own.nif'},
            'goblin_footsoldier': {'flags': 0, 'mesh': 'r/goblin03.nif'},
            'goblin_officeruni': {'flags': flag, 'mesh': 'r/goblin03.nif'},
            'goblin_dead': {'flags': flag, 'mesh': 'r/goblin03.nif', 'dead': True}}}
        # the ids the library plans per mesh: the goblin officer is placed nowhere, so it is not among them
        self.meshes = {'r/iceminion.nif': ['bm_riekling', 'bm_riekling_boarmaster'], 'r/liche_king.nif': ['lich_barilzar'],
                       'r/plain_own.nif': ['plain thing'], 'r/goblin03.nif': ['goblin_footsoldier']}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self):
        import creature_held_tags as H
        bones = ['bip01', 'bip01 l hand', 'shield bone', 'bip01 r hand', 'weapon bone']
        return H.write(None, self.planned, self.meshes, self.models, self.tmp, humanoid_bones=bones)

    def test_a_table_of_its_own_gets_the_tag_of_its_item_bones(self):
        """BEFORE: 'a table of its own: the weapon and shield bones are not in it' for every such mesh, no tag."""
        import skeletal_actor
        written, left = self.write()
        text = (self.tmp / 'progs/c_iceminion_k.tag').read_text(encoding='ascii')
        self.assertEqual(text, 'AWTS1 %d\nweapon -\nshield -\nbones 40 21\nscale 0.250000 0.250000 0.250000\n' % FRAMES)
        self.assertEqual(written['r/iceminion.nif']['records'], ['bm_riekling', 'bm_riekling_boarmaster'])
        self.assertEqual((written['r/iceminion.nif']['bones'], written['r/iceminion.nif']['table']), ([40, 21], 'own'))
        self.assertEqual(skeletal_actor.read_skeletal_tag(text)['bones'], [40, 21])

    def test_a_skeleton_without_a_shield_bone_names_minus_one(self):
        written, _left = self.write()
        text = (self.tmp / 'progs/c_liche_king_k.tag').read_text(encoding='ascii')
        self.assertIn('\nbones 28 -1\n', text)
        self.assertEqual(written['r/liche_king.nif']['records'], ['lich_barilzar'])

    def test_a_table_of_its_own_without_item_bones_is_listed(self):
        written, left = self.write()
        self.assertNotIn('r/plain_own.nif', written)
        self.assertIn('without the weapon and shield bones', left['r/plain_own.nif'])

    def test_a_flagged_record_the_library_does_not_plan_still_tags_its_mesh(self):
        """BEFORE: only the planned ids counted, so r/goblin03.nif (its one flagged record placed nowhere) had no tag.
        A dead record is drawn with the corpse model and is not listed."""
        import creature_held_tags as H
        flagged = H.flagged_meshes(self.planned, self.meshes)
        self.assertEqual(flagged['r/goblin03.nif'], ['goblin_officeruni'])
        written, _left = self.write()
        self.assertEqual((written['r/goblin03.nif']['table'], written['r/goblin03.nif']['bones']), ('appended', [4, 2]))


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class EngineReadsTheOwnTagTests(unittest.TestCase):
    def test_the_engine_reads_a_tag_without_a_shield_bone(self):
        import creature_held_tags as H
        import test_aga_native_source as native
        tmp = Path(tempfile.mkdtemp(prefix='aw-creature-own-tag-native-'))
        try:
            path = tmp / 'c.tag'
            path.write_text(H.tag_text(FRAMES, H.own_bone_names({'weapon bone': 28})), encoding='ascii', newline='\n')
            native.NativeSourceTests().compile_run(
                'aga_items_bare_tag_test.c', [SRC / 'aw_items.c'], defines=('AW_ITEMS_HOST_TEST',),
                cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'],
                arguments=(str(path), str(FRAMES), '28', '-1'))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
