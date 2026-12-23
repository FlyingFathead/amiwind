# SPDX-License-Identifier: GPL-3.0-only
"""A creature is aimed at and struck in its own box (CREATURE-RACER-BODY-ABOVE-POSITION-69, v0.0.70).

The cliff racer's model is drawn as the original draws it, its body 49 to 75 units over its origin; every actor stood in
the person box (world.qc aw_npc_floor: 0 .. 33.25), so the aim and the focus named the racer under its body where
nothing is drawn, and the player's melee contact took 33.25 as its height: a swing at the drawn body could not connect.
The original gives a creature the box of its model's "Bounding Box" node (OpenMW 0.53 bulletnifloader.cpp 85-108,
physicssystem.cpp 555-568, actor.cpp 28-29 and 175-201) and measures the melee contact up to twice its half height
(combat.cpp getHitContact 735-749). The builder writes every creature record's box (tools/creature_boxes.py), the engine
finds a creature's row after its spawn box and aims at and measures it in that box (aw_actor_clip.c; tests/
aga_creature_box_test.c runs it natively with the racer's measured box: the view on its body names it and the swing
connects only with aw_creature_box 1). The source contracts: every reader asks the own box, the table is read once at
start-up, the default is written into the game's settings, the console entry exists, the actor library writes the table
beside the bake, and the builder's table is the one the fixture reads."""
import os
import re
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tools', ROOT / 'src'):          # src first: tools/mwad.py is a command, src/mwad the package
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))

import creature_boxes as B  # noqa: E402
import test_aga_native_source as native  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
# the racer's box in its NIF (meshes/r/xcliffracer.nif 'Bounding Box', game units) and the rat's (meshes/r/rat.nif)
RACER = ((-0.8, -5.6, 291.6), (102.2, 81.6, 147.2))
RAT = ((0.0, 0.0, 29.75), (22.0, 59.76, 29.75))


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def body(name, head):
    text = code(name)
    text = text[text.index(head):]
    return text[:text.index('\n}\n')]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class CreatureBoxNativeTests(unittest.TestCase):
    def test_the_view_on_the_racers_body_names_it_and_the_swing_connects(self):
        native.NativeSourceTests().compile_run(
            'aga_creature_box_test.c', [SRC / 'aw_actor_clip.c', SRC / 'aw_combat_rules.c',
                                        SRC / 'aw_activate_rules.c'], cflags=UBSAN)


class _Vec:
    def __init__(self, *v):
        self.v = list(v)

    def as_list(self):
        return list(self.v)


class _Nif:
    """A stand-in for the NIF reader: nodes with a name, children and a bounding volume (pyffi's field names)."""
    class NiAVObject:
        def __init__(self, name, box=None, kind=1):
            self.name = name.encode('cp1252')
            self.has_bounding_box = box is not None
            if box is not None:
                self.bounding_box = type('BB', (), {'unknown_int': kind, 'translation': _Vec(*box[0]),
                                                     'radius': _Vec(*box[1])})()

    class NiNode(NiAVObject):
        def __init__(self, name, children=(), box=None, kind=1):
            _Nif.NiAVObject.__init__(self, name, box, kind)
            self.children = list(children)

    files = {}

    class Data:
        def read(self, stream):
            self.roots = _Nif.files[stream.getvalue()]


def nif(*roots):
    raw = os.urandom(8)
    _Nif.files[raw] = list(roots)
    return raw


class CreatureBoxBuilderTests(unittest.TestCase):
    def test_the_key_is_the_engines(self):
        # aw_actor_clip.c AW_CreatureBoxKey: FNV-1a over the id, A-Z lowered (the fixture asserts the same numbers)
        self.assertEqual(B.key('cliff racer'), 0x32e8dc84)
        self.assertEqual(B.key('Cliff Racer'), 0x32e8dc84)
        self.assertEqual(B.key('rat'), 0x40ff0e38)

    def test_the_first_bounding_box_node_depth_first_as_the_original_finds_it(self):
        N = _Nif
        racer = nif(N.NiNode('CliffRacer.NIF', [N.NiNode('Root Bone', [N.NiNode('Body Bone')]),
                                                N.NiNode('Bounding Box', box=RACER),
                                                N.NiNode('Bounding Box', box=RAT)]))
        self.assertEqual(B.nif_box(N, racer), RACER)
        # the name in any case; nested under another node
        self.assertEqual(B.nif_box(N, nif(N.NiNode('x', [N.NiNode('a', [N.NiNode('BOUNDING BOX', box=RAT)])]))), RAT)
        # the first one decides: a box with a zero extent, or a volume that is no box, is no box (and stops the search)
        flat = ((0, 0, 0), (1, 0, 1))
        self.assertEqual(B.nif_box(N, nif(N.NiNode('x', [N.NiNode('Bounding Box', box=flat),
                                                          N.NiNode('Bounding Box', box=RAT)]))), 'invalid')
        self.assertEqual(B.nif_box(N, nif(N.NiNode('x', [N.NiNode('Bounding Box', box=RAT, kind=0)]))), 'invalid')
        self.assertIsNone(B.nif_box(N, nif(N.NiNode('x', [N.NiNode('y')]))))

    def test_the_animated_model_first_then_the_records_own(self):
        N = _Nif
        with_box, without = nif(N.NiNode('x', [N.NiNode('Bounding Box', box=RAT)])), nif(N.NiNode('x'))
        files = {'meshes/r/xrat.nif': without, 'meshes/r/xrat.kf': b'', 'meshes/r/rat.nif': with_box}
        read = lambda name: files[name]  # noqa: E731
        self.assertEqual(B.mesh_box(N, read, 'r/rat.nif'), (RAT, 'meshes/r/rat.nif'))
        files['meshes/r/xrat.nif'] = nif(N.NiNode('x', [N.NiNode('Bounding Box', box=RACER)]))
        self.assertEqual(B.mesh_box(N, read, 'r/rat.nif'), (RACER, 'meshes/r/xrat.nif'))
        files['meshes/r/xrat.nif'] = files['meshes/r/rat.nif'] = without
        box, why = B.mesh_box(N, read, 'r/rat.nif')
        self.assertIsNone(box)
        self.assertIn('no Bounding Box', why)

    def test_the_table_is_the_one_the_fixture_reads(self):
        planned = {'bases': {'cliff racer': {'mesh': 'r/cliffracer.nif', 'dead': False},
                             'rat': {'mesh': 'r/rat.nif', 'dead': False},
                             'dead rat': {'mesh': 'r/rat.nif', 'dead': True},
                             'ghost': {'mesh': 'r/nobox.nif', 'dead': False}}}
        found = {'r/cliffracer.nif': (RACER, 'meshes/r/xcliffracer.nif'), 'r/rat.nif': (RAT, 'meshes/r/xrat.nif')}
        raw, rows = B.table(planned, found)
        self.assertEqual(sorted(rows), ['cliff racer', 'rat'])      # the dead one and the one without a box are left out
        self.assertEqual(rows['cliff racer'], ((-0.1875, -1.375, 72.875), (25.5625, 20.375, 36.8125)))
        fixture = (ROOT / 'tests/aga_creature_box_test.c').read_text(encoding='utf-8')
        array = fixture[fixture.index('static const byte table[12 + 32] = {'):]
        array = re.sub(r'/\*.*?\*/', '', array[array.index('{') + 1:array.index('};')], flags=re.S)
        values = [int(v, 0) if not v.startswith("'") else ord(v[1]) for v in re.findall(r"'.'|0x[0-9a-f]+|\d+", array)]
        self.assertEqual(bytes(values), raw)
        self.assertEqual(B.read_table(raw)[B.key('rat')], rows['rat'])

    def test_two_ids_of_one_key_are_refused(self):
        planned = {'bases': {'a': {'mesh': 'm', 'dead': False}, 'b': {'mesh': 'm', 'dead': False}}}
        real = B.key
        try:
            B.key = lambda ident: 7
            with self.assertRaisesRegex(ValueError, 'share the box key'):
                B.table(planned, {'m': (RAT, 'm')})
        finally:
            B.key = real

    def test_the_file_and_format_are_the_engines(self):
        clip = code('aw_actor_clip.c')
        self.assertIn('COM_LoadHunkFile ("%s")' % B.FILE, clip)
        self.assertIn('memcmp (raw, "%s", 4)' % B.MAGIC.decode(), clip)
        header = (SRC / 'aw_actor_clip.h').read_text(encoding='utf-8')
        self.assertIn('#define AW_CREATURE_BOX_VERSION %d' % B.VERSION, header)
        self.assertIn('#define AW_CREATURE_BOX_FIXED %d ' % B.FIXED, header)
        # a payload extension the image step's palette overlay passes without reading pixels
        import sky_palette_overlay
        self.assertEqual(sky_palette_overlay.unknown_formats(['id1/' + B.FILE]), [])
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / 'progs').mkdir()
            (out / B.FILE).write_bytes(B.table({'bases': {}}, {})[0])
            self.assertEqual(B.read_table((out / B.FILE).read_bytes()), {})


class CreatureBoxSourceTests(unittest.TestCase):
    def test_a_creature_finds_its_row_after_every_new_box(self):
        clip = body('aw_actor_clip.c', 'void AW_ActorClipSet(edict_t *e)')
        self.assertLess(clip.index('box_model[n] = NULL;'), clip.index('creature = is_creature (e);'))
        self.assertIn('creature_box_set (e, n, m, scale);', clip)
        init = body('aw_actor_clip.c', 'void AW_ActorClipInit(void)')
        self.assertIn('Cvar_RegisterVariable (&aw_creature_box);', init)
        self.assertIn('AW_CreatureBoxLoad ();', init)

    def test_every_reader_asks_the_own_box(self):
        use = body('aw_scene.c', 'static int actor_use_box(')
        self.assertLess(use.index('if(AW_CreatureOwnBox(e,out_mins,out_maxs))return AW_USEBOX_STORED;'),
                        use.index('AW_ActorPersonHull'))
        target = body('aw_scene.c', 'edict_t *AW_NPCTargetReach(')
        self.assertIn('AW_CreatureOwnBox(e,NULL,NULL)', target[:target.index('for(i=1;i<sv.num_edicts;i++)')])
        self.assertIn('if(AW_CreatureOwnBox(e,fmins,fmaxs))', target)
        contact = body('aw_combat.c', 'static edict_t *contact_target(')
        self.assertIn('AW_CombatContact(&aw_combat_settings,to,eye,AW_CreatureContactHeight(e),', contact)
        self.assertNotIn('e->v.maxs[2]-e->v.mins[2],gap', contact)
        # aw_aim's view takes the one aim point of the automated aims (AIM-LEVEL-WALK-CENTRE-MASS-74), which asks a
        # creature's own box when its drawn body is not known
        aim = body('aw_aimat.c', 'static float aimat_view(')
        self.assertIn('AW_AimPointOf(e,aimed);', aim)
        point = body('aw_aimpoint.c', 'int AW_AimPointOf(')
        self.assertIn('if(in.kind==AW_AIMPOINT_CREATURE && AW_CreatureOwnBox(e,lo,hi)){in.zmin=lo[2];in.zmax=hi[2];in.own_box=1;}',
                      point)
        self.assertIn('contact height %.1f', code('aw_aimat.c'))

    def test_the_default_is_in_the_game_settings_and_the_console(self):
        import build_aga
        self.assertIn(b'\naw_creature_box 1\n', build_aga.ACTOR_LOGIC_LINES)
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('DIAGNOSTICS|creaturebox|aw_creature_box|[on/off, true/false or 1/0; no argument toggles]',
                      catalogue)
        self.assertIn('`dbg creaturebox`', (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))

    def test_the_actor_library_writes_the_table_beside_the_bake(self):
        lib = (ROOT / 'tools/actor_library.py').read_text(encoding='utf-8')
        main = lib[lib.index('def main(argv=None):'):lib.index('def install(')]
        self.assertLess(main.index('creature_held_tags.write('), main.index('creature_boxes.write(a.data_files, planned, id1, a.jobs)'))
        self.assertLess(main.index('creature_boxes.write('), main.index("(a.out / 'creature-library.json')"))
        # no creature unit reads it: their code keys stay (the unit workers do not import it)
        for name in ('creature_library.py', 'creature_tables.py', 'creature_whole.py', 'creature_residents.py'):
            self.assertNotIn('creature_boxes', (ROOT / 'tools' / name).read_text(encoding='utf-8'), name)


if __name__ == '__main__':
    unittest.main()
