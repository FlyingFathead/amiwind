# SPDX-License-Identifier: GPL-3.0-only
"""An object a script moves, turns or scales keeps it over a map load and a saved game (WORLD-OBJECT-STATE-NOT-SAVED-59,
its part that was left; SAVE-STATE-FIXED-CAPS-66).

OpenMW 0.51 keeps a changed reference's position and rotation (components/esm3/objectstate.cpp, POS_ when it differs
from the reference's own) and its scale (cellref.cpp XSCL); a script's SetAtStart puts the position and rotation back.
Here an object with its own entity that SetPos, SetAngle, Move, MoveWorld, Rotate, RotateWorld, Position,
PositionCell (within its place) or SetScale / ModScale changed keeps, on the world change list, its MOVED row (the
place, the position, the yaw) and its pose (pitch, roll, scale; aw_ledger.h, the ninth saved form, written only when a
pose is kept): set at each such call, read by its map at the next load (aw_mwhost.c poses_attach) and by a saved game.
An actor keeps its place through the actor rows instead (aw_actors.c). The list's own rules run natively
(tests/aga_ledger_poses_test.c); the engine's wiring is read from the source. Synthetic data only.
"""
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'src', ROOT / 'tools', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
SRC = ROOT / 'engine/aga/src'


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def body(text, head):
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def case(text, head, end):
    at = text.index(head)
    return text[at:text.index(end, at)]


class LedgerPoseTests(unittest.TestCase):
    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
    def test_poses_through_the_list_and_its_saved_form(self):
        from test_aga_native_source import NativeSourceTests
        NativeSourceTests.compile_run(self, 'aga_ledger_poses_test.c', [SRC / 'aw_ledger.c'],
                                      cflags=['-Wall', '-Wextra', '-Werror', '-Wno-unused-function',
                                              '-Wno-unused-parameter', '-fsanitize=undefined,address',
                                              '-fno-sanitize-recover=all'])


class EngineWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.host = code('aw_mwhost.c')

    def test_every_transform_of_an_object_keeps_it(self):
        host = self.host
        self.assertIn('else{e->v.angles[k]=q;SV_LinkEdict(e,false);pose_keep(e);}',
                      case(host, 'case AWF_SETANGLE:{', 'case AWF_MOVE:case AWF_MOVEWORLD:{'))
        self.assertIn('VectorAdd(e->v.origin,diff,e->v.origin);SV_LinkEdict(e,false);transforms++;pose_keep(e);',
                      body(host, 'static void move_by(edict_t *e,const vec3_t diff){'))
        self.assertIn('VectorAdd(e->v.origin,local,e->v.origin);SV_LinkEdict(e,false);transforms++;pose_keep(e);',
                      case(host, 'case AWF_SETPOS:{', 'case AWF_SETATSTART:{'))
        self.assertIn('pose_restart(e);', case(host, 'case AWF_SETATSTART:{', 'case AWF_FACE:{'))
        self.assertIn('SV_LinkEdict(e,false);transforms++;pose_keep(e);return 1;}',
                      case(host, 'case AWF_ROTATEWORLD:{', 'case AWF_GETPCSNEAKING:'))
        self.assertIn('pose_keep(e);rotations++;return 1;}', case(host, 'case AWF_ROTATE:{', 'case AWF_GETEFFECT:{'))
        self.assertIn('VectorCopy(local,e->v.origin);SV_LinkEdict(e,false);pose_keep(e);positions++;',
                      case(host, 'case AWF_POSITION:{', 'case AWF_POSITIONCELL:'))
        self.assertIn('VectorCopy(local,e->v.origin);e->v.angles[1]=yaw;SV_LinkEdict(e,false);pose_keep(e);poscells++;',
                      body(host, 'static int position_cell(int instance,int target,const aw_mwcell_t *numbers,int count){'))
        self.assertIn('pose_keep(e);transforms++;return 1;}',
                      case(host, 'case AWF_SETSCALE:case AWF_MODSCALE:case AWF_GETSCALE:{', 'case AWF_GETPCTRAVELING:'))

    def test_only_an_object_with_a_reference_on_the_list_and_never_an_actor(self):
        keep = body(self.host, 'static void pose_keep(edict_t *e){')
        self.assertIn('if(!aw_ledger_on || !e || e->free || e==sv_player || is_actor(e)', keep)
        self.assertIn('if(!AW_PlacedWhere(e->v.origin,&at,&where,game))return;', keep)
        self.assertIn('was=r->fields;r->fields|=AW_LEDGER_MOVED;', keep)
        self.assertIn('AW_LedgerPoseSet(&aw_ledger,ref,anglemod(e->v.angles[0]),anglemod(e->v.angles[2]),', keep)
        self.assertLess(keep.index('AW_LedgerPoseSet('), keep.index('AW_LedgerSetPlace(&aw_ledger,r,at,where);'))
        # refused: the row as it was (an earlier kept place stays), and the console says so (the first, then counted)
        self.assertIn('r->fields=was;if(!was)AW_LedgerTidy(&aw_ledger,ref);', keep)
        self.assertEqual(keep.count('pose_refused(ref);return;'), 2)
        self.assertIn('Con_Printf("Objects moved by scripts:', body(self.host, 'static void pose_refused(uint32_t ref){'))

    def test_the_map_load_gives_each_object_its_kept_place(self):
        host = self.host
        attach = body(host, 'static void poses_attach(void){')
        self.assertIn('if(!AW_PlacedLocal(r->at,r->where,r->extra->position,local))continue;', attach)
        self.assertLess(attach.index('start_keep(e);'), attach.index('VectorCopy(local,e->v.origin);'))
        self.assertIn('is_actor(e)', attach)
        self.assertIn('AW_LedgerPose(&aw_ledger,r->key,&p)', attach)
        tick = body(host, 'void AW_MwscriptTick(float dt){')
        self.assertLess(tick.index('map_visit();'), tick.index('if(poses_map!=attached_map){poses_map=attached_map;poses_attach();}'))
        self.assertLess(tick.index('poses_attach();'), tick.index('if(!mwscript.value)'))

    def test_setatstart_gives_the_game_data_back(self):
        restart = body(self.host, 'static void pose_restart(edict_t *e){')
        self.assertIn('AW_LedgerPoseDrop(&aw_ledger,ref);', restart)
        self.assertIn('r->fields&=~AW_LEDGER_MOVED;AW_LedgerTidy(&aw_ledger,ref);', restart)

    def test_the_status_counts_them(self):
        status = body(self.host, 'void AW_MwscriptLedgerStatus(void){')
        self.assertIn('objects moved by scripts:', status)


if __name__ == '__main__':
    unittest.main()
