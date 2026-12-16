# SPDX-License-Identifier: GPL-3.0-only
"""A living resident's AI package through the script host's own opcode path (ACTOR-HEALTH-STATES-74).

NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: on v0.0.74-dev6 the script host answered GetCurrentAIPackage -1 (no package)
for every living resident: its death test read the entity's health field, and a resident's entity carries none (world.qc
aw_npc sets none). A script that asks GetAIPackageDone inside "if ( GetCurrentAIPackage == 1 )", as Mehra Milo's does,
never saw its walk end. The fix in v0.0.74-dev7 asks the actor's death, since v0.0.74-dev8 through the one reading
(aw_actorhealth.c AW_ActorIsDead): its record's death, or a fight's dead body.

The fixture (tests/aga_resident_package_test.c) takes the real path: a file the builder's own compiler and writer made
from a synthetic master (the actor table of tests/test_actorstate.py plus the walker and the two scripts below), the real
interpreter, the real actor records and health module, and aw_mwhost.c's own actor_of, actor_dead, host_ai_package,
host_wander and AITravel case cut out unchanged. Its one field: the walker's entity health, 0 as the game has it, 50 a
SYNTHETIC control with every other input the same.

The v0.0.74-dev6 death test is a RECONSTRUCTION: this tree's host_ai_package with its death line replaced by the line
v0.0.74-dev6 shipped (aw_mwhost.c host_ai_package, the development snapshot's source, line 2408):
"if((a && (a->flags&AWL_DEAD)) || e->v.health<=0)return -1;". Everything else is this tree's. On it the real-shape
resident (health 0) reads -1 and the Mehra nesting never ends, while the synthetic 50 passes: the one-field comparison
of the outside review, run on this machine."""
import os
import re
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

from test_actorstate import master_bytes, record, sub, aidt  # noqa: E402
from test_mwscript import scpt, cell_exterior  # noqa: E402
from mwscript.gamedata import GameData  # noqa: E402
from mwscript.compiler import compile_program, bindings  # noqa: E402
from mwscript import awms  # noqa: E402

WALKER, LOOKOUT = 702, 703
# the walker's own script: Done asked inside Current (Mehra Milo's nesting)
MEHRA = '''Begin ResidentWalk
short state
short travelling
short seen
short lastread
if ( state == 0 )
    AiTravel 4000 0 0
    set state to 1
elseif ( state == 1 )
    set lastread to GetCurrentAIPackage
    if ( GetCurrentAIPackage == 1 )
        set travelling to travelling + 1
        if ( GetAIPackageDone == 1 )
            set seen to seen + 1
            set state to 2
        endif
    endif
else
    set lastread to GetCurrentAIPackage
endif
End'''
# another object's script: Current asked inside Done (lookoutScript's nesting)
LOOKOUT_SCRIPT = '''Begin LookoutWalk
short state
short travelling
short seen
short lastread
if ( state == 0 )
    "resident_walker"->AiTravel 4000 0 0
    set state to 1
elseif ( state == 1 )
    set lastread to "resident_walker"->GetCurrentAIPackage
    if ( "resident_walker"->GetCurrentAIPackage == 1 )
        set travelling to travelling + 1
    endif
    if ( "resident_walker"->GetAiPackageDone == 1 )
        if ( "resident_walker"->GetCurrentAIPackage == 1 )
            set seen to seen + 1
        endif
        set state to 2
    endif
else
    set lastread to "resident_walker"->GetCurrentAIPackage
endif
End'''
# the v0.0.74-dev6 death line of host_ai_package (the development snapshot's aw_mwhost.c line 2408)
DEV6_DEATH = 'if((a && (a->flags&AWL_DEAD)) || e->v.health<=0)return -1;'
DEATH = 'if(actor_dead(a,e))return -1;'


def walker_bytes():
    # a person of the test race and class, health 80, magicka 20, fatigue 100, with its own script
    npdt = struct.pack('<h8B27BB3HBBbBi', 5, *range(50, 58), *range(10, 37), 0, 80, 20, 100, 40, 1, 2, 0, 30)
    return b''.join((
        scpt('ResidentWalk', MEHRA), scpt('LookoutWalk', LOOKOUT_SCRIPT),
        record('NPC_', sub('NAME', 'resident_walker'), sub('RNAM', 'Test Race'), sub('CNAM', 'Test Class'),
               sub('NPDT', npdt), sub('FLAG', struct.pack('<I', 0)), aidt(30, 0, 0, 0), sub('SCRI', 'ResidentWalk')),
        record('ACTI', sub('NAME', 'resident_lookout'), sub('SCRI', 'LookoutWalk')),
        cell_exterior(0, 0, [(WALKER, 'resident_walker', (0, 0, 0)), (LOOKOUT, 'resident_lookout', (8, 0, 0))])))


def compiled():
    tmp = Path(tempfile.mkdtemp(prefix='aw-resident-package-'))
    try:
        (tmp / 'Morrowind.esm').write_bytes(master_bytes() + walker_bytes())
        data = GameData().load(tmp)
        prog, comp = compile_program(data, None, handwritten=(), rooms={})
        raw, _ = awms.write(prog, comp, bindings(prog, comp), {'ops_per_run': 500})
        return raw
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def function(text, head):
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def host_slice(host, dev6=False):
    """aw_mwhost.c's actor_of, host_wander, actor_dead and host_ai_package, cut unchanged (DEV6: the death line of
    host_ai_package replaced by v0.0.74-dev6's)."""
    actor = function(host, 'static aw_actor_t *actor_of(int instance,int target,edict_t **edict){')
    query = function(host, 'static int32_t host_ai_package(int instance,int target,int verb){')
    if dev6:
        assert query.count(DEATH) == 1, query
        query = query.replace(DEATH, DEV6_DEATH)
    made = ''.join('static unsigned long %s;\n' % n for n in ('actor_records_made',) if n in actor)
    return ('/* cut from aw_mwhost.c by tests/test_resident_package_native.py%s */\n'
            % (' (host_ai_package\'s death line: v0.0.74-dev6\'s, a reconstruction)' if dev6 else '')
            + 'unsigned long AW_ActorStateGeneration(void);\n' + made + actor
            + function(host, 'static void host_wander(int instance,int target,const int32_t *values,int count){')
            + 'static unsigned long ai_queries;\n'
            + function(host, 'static int actor_dead(const aw_actor_t *a,edict_t *e){') + query)


RUNS = [(n, h) for n in ('mehra', 'lookout') for h in (0, 50)]


def run_matrix(test, dev6):
    from test_aga_native_source import NativeSourceTests
    from test_script_ai_package_done import slices
    host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
    _, travel, wire = slices(host, (SRC / 'aw_ambient.c').read_text(encoding='utf-8', errors='replace'))
    results = {}
    with tempfile.TemporaryDirectory(prefix='aw-resident-package-native-') as tmp:
        tmp = Path(tmp)
        (tmp / 'test.awm').write_bytes(compiled())
        (tmp / 'host_slice.c').write_text(host_slice(host, dev6), encoding='utf-8')
        (tmp / 'travel_slice.c').write_text(travel, encoding='utf-8')
        (tmp / 'wire_slice.c').write_text(wire, encoding='utf-8')
        sources = [SRC / 'aw_mwvm.c', SRC / 'aw_ambient.c', SRC / 'aw_actorstate.c']
        if (SRC / 'aw_actorhealth.c').exists():
            sources.append(SRC / 'aw_actorhealth.c')
        outs = {key: tmp / ('out_%s_%d.txt' % key) for key in RUNS}
        NativeSourceTests.compile_run(
            test, 'aga_resident_package_test.c', sources,
            defines=['AW_AMBIENT_HOST_TEST', 'AW_ACTORHEALTH_HOST_FIELDS'],
            cflags=['-I' + str(tmp), '-Wall', '-Wno-unused-function', '-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all'],
            argument_sets=[[str(outs[key]), str(tmp / 'test.awm'), str(WALKER), str(LOOKOUT), str(key[1]), key[0]]
                           for key in RUNS])
        for key in RUNS:
            results[key] = outs[key].read_text(encoding='ascii').splitlines()
    return results


def line(out, head):
    return next((l for l in out if l.startswith(head + ' ')), head + ' (none)')


def walk(out):
    words = line(out, 'walk').split()
    return dict(zip(words[1::2], words[2::2]))


def reads(out):
    return [l for l in out if l.startswith('read ')]


ALIVE_READS = ['read alive 1', 'read record-killed -1', 'read record-alive 1', 'read body-dead -1',
               'read alive-again 1']


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class ResidentPackageNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tree = run_matrix(cls('test_a_living_resident_reads_its_travel_on_this_tree'), dev6=False)
        cls.dev6 = run_matrix(cls('test_the_dev6_death_line_fails_the_real_shape_and_passes_the_synthetic_control'),
                              dev6=True)

    def test_the_fixture_is_the_real_shape(self):
        for (nesting, health), out in self.tree.items():
            with self.subTest(nesting=nesting, health=health):
                self.assertIn('done', out, out)
                self.assertEqual(line(out, 'setup'), 'setup entity health %d%s nesting %s row %s' % (
                    health, ' (synthetic)' if health else '', nesting, line(out, 'setup').split()[-1]), out)
                self.assertGreaterEqual(int(line(out, 'setup').split()[-1]), 0, out)   # the walker has its table row
                # no record before a script asks: the game data's resident
                self.assertEqual(line(out, 'before'), 'before record none', out)
                self.assertEqual(line(out, 'attached'), 'attached 1', out)

    def test_a_living_resident_reads_its_travel_on_this_tree(self):
        for (nesting, health), out in self.tree.items():
            with self.subTest(nesting=nesting, health=health):
                w = walk(out)
                # the walk ends, its end seen while the package still reads travel (1), and travel read all along
                self.assertEqual((w['state'], w['seen'], w['arrivals'], w['travels'], w['refused']),
                                 ('2', '1', '1', '1', '0'), out)
                self.assertGreater(int(w['travelling']), 100, out)
                # the script's read made the record, from the table: alive, full
                self.assertEqual(line(out, 'walked'), 'walked record health 80 of 80 dead 0', out)
                self.assertEqual(reads(out), ALIVE_READS, out)

    def test_the_dev6_death_line_fails_the_real_shape_and_passes_the_synthetic_control(self):
        for (nesting, health), out in self.dev6.items():
            with self.subTest(nesting=nesting, health=health):
                w = walk(out)
                if health:
                    # the synthetic control: the walk and the record's death as on this tree; a fight's dead body with
                    # health in its entity field reads alive on the dev6 line (it never asked the fight)
                    self.assertEqual((w['state'], w['seen']), ('2', '1'), out)
                    self.assertGreater(int(w['travelling']), 100, out)
                    self.assertEqual(reads(out), ALIVE_READS[:3] + ['read body-dead 1'] + ALIVE_READS[4:], out)
                    continue
                # the real shape: travel never read; the Mehra nesting never ends its walk, the lookout's ends unseen
                self.assertEqual(w['travelling'], '0', out)
                self.assertEqual(w['seen'], '0', out)
                self.assertEqual(w['state'], '1' if nesting == 'mehra' else '2', out)
                self.assertEqual(reads(out)[0], 'read alive -1', out)


class ResidentPackageWiringTests(unittest.TestCase):
    def test_the_query_asks_the_one_death_test(self):
        host = re.sub(r'/\*.*?\*/', '', (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace'), flags=re.S)
        query = function(host, 'static int32_t host_ai_package(int instance,int target,int verb){')
        self.assertEqual(query.count(DEATH), 1)
        self.assertNotIn('v.health', query)
        self.assertIn('return AW_ActorIsDead(e);', function(host, 'static int actor_dead(const aw_actor_t *a,edict_t *e){'))


if __name__ == '__main__':
    unittest.main()
