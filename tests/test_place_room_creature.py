# SPDX-License-Identifier: GPL-3.0-only
"""A creature a script places whose placed template stands in a room (MWSCRIPT-PLACE-ROOM-CREATURE-NOTHING-70, the
cause of MARKS-SUMMON-CARRIERS-NOT-LIVE-63).

The original makes a placed reference from the record (OpenMW 0.51 apps/openmw/mwscript/transformationextensions.cpp
OpPlaceAt: World::placeObject of a new ManualRef of the id; rule read, our own code). The compiler hands the engine a
template of the record, the first reference in a room when one has it (tools/mwscript/codegen.py _place_add); a room's
creature is written in its room map as an aw_levelled stand-in (a list of one the actor table rolls, TOMB-NO-CREATURES-61),
and the engine (aw_mwhost.c placed_text) gave that block to the actor spawner, which takes only aw_npc and aw_creature
(aw_actors.c SpawnOne IsActor): the place call made nothing. On the v0.0.70-dev2 image the Glass Dagger at the Ramimilk
shrine was taken and no Dremora Lord appeared. Four creatures a script places have such a template: dremora_lord
(BILL_MarksDaedraSummon, 33 offerings and chests at the Daedric shrines), dwarven ghost (BILL_MarksDwvGhostSummon, the
cursed Dwemer coins of Ald Sotha), ancestor_ghost (BILL_MarksSpiritSummon, the silver daggers of Ibar-Dad, and a
dialogue result) and ash_zombie (Sleepers: the attack on a sleeping player). Now the template is taken only when its
block is an actor's own entity; else the record's base in the actor table, as a template outdoors.

The behaviour runs natively: placed_text and its helper cut out of aw_mwhost.c (file-static in an engine file too large
to link alone) with aw_mwvm.c AW_MwvmEntityBlock, over the room maps' entity text as the converter writes it
(tests/aga_place_template_test.c). AMIWIND_RUNTIME_SOURCE selects another engine tree: against the engine before the
change the Dremora Lord's text is the stand-in (class aw_levelled) and the checks fail."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
COMPILER = os.environ.get('CC') or shutil.which('cc') or shutil.which('gcc')


def function(text, head):
    """The C definition starting at HEAD, to its closing brace at column 0."""
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def line(text, head):
    at = text.index('\n' + head) + 1
    return text[at:text.index('\n', at) + 1]


def place_slice(host, vm):
    parts = [line(host, '#define PLACE_ACTOR '), line(host, '#define PLACE_ITEM '), line(host, '#define PLACE_OTHER '),
             line(host, 'typedef struct {int id,home,script,kind,carried,point,levelled;uint32_t template_ref;} place_row_t;'),
             function(vm, 'const char *AW_MwvmEntityBlock(const char *text,unsigned long length,uint32_t ref,'
                          'unsigned long *block){')]
    if 'static int actor_block(const char *text,unsigned long n){' in host:   # the engine before the change has none
        parts.append(function(host, 'static int actor_block(const char *text,unsigned long n){'))
    parts.append(function(host, 'static char *placed_text(const place_row_t *r,uint32_t key,unsigned long *length,'
                                'unsigned *picked){'))
    return '/* cut from aw_mwhost.c and aw_mwvm.c by tests/test_place_room_creature.py */\n' + ''.join(parts)


@unittest.skipUnless(COMPILER, 'a host C compiler is required')
class PlaceRoomCreatureNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
        vm = (SRC / 'aw_mwvm.c').read_text(encoding='utf-8', errors='replace')
        with tempfile.TemporaryDirectory(prefix='amiwind-place-template-') as tmp:
            tmp = Path(tmp)
            (tmp / 'place_slice.c').write_text(place_slice(host, vm), encoding='utf-8')
            exe, out = tmp / 'check', tmp / 'out.txt'
            cmd = [COMPILER, '-std=gnu89', '-O1', '-g', '-Wall', '-Wno-unused-function', '-fsanitize=address,undefined',
                   '-fno-sanitize-recover=all', '-I' + str(tmp), str(ROOT / 'tests/aga_place_template_test.c'), '-o',
                   str(exe)]
            built = subprocess.run(cmd, capture_output=True, text=True)
            cls.build = built.stdout + built.stderr
            cls.rc = built.returncode
            cls.lines = {}
            if built.returncode == 0:
                run = subprocess.run([str(exe), str(out)], cwd=tmp, capture_output=True, text=True, timeout=120)
                cls.rc = run.returncode
                cls.build += run.stdout + run.stderr
                for l in out.read_text(encoding='ascii').splitlines():
                    m = re.match(r'CASE (\S+) (.*)', l)
                    if m:
                        cls.lines[m.group(1)] = m.group(2)

    def case(self, name):
        self.assertEqual(self.rc, 0, self.build)
        return self.lines.get(name, '(none)')

    def test_a_room_creature_is_made_from_its_records_base(self):
        # the Dremora Lord's template is the room's stand-in: the base is asked and its own text spawned, under the
        # new reference; before the change the text was the stand-in, which the spawner refuses
        self.assertEqual(self.case('room-creature-home'), 'class aw_creature ref 4026535937 base 1 home 1')
        self.assertEqual(self.case('room-creature-loaded'), 'class aw_creature ref 4026535937 base 1 home 0')

    def test_an_actors_own_template_and_the_other_routes_stay(self):
        self.assertEqual(self.case('no-template'), 'class aw_creature ref 4026535937 base 1 home 0')
        self.assertEqual(self.case('room-npc'), 'class aw_npc ref 4026535937 base 0 home 1')
        self.assertEqual(self.case('object'), 'class func_wall ref 4026535937 base 0 home 1')


class PlaceRoomCreatureSourceTests(unittest.TestCase):
    def test_the_spawner_takes_what_the_check_lets_through(self):
        # actor_block names exactly the classnames the actor spawner takes (aw_actors.c IsActor)
        actors = (SRC / 'aw_actors.c').read_text(encoding='utf-8', errors='replace')
        is_actor = actors[actors.index('static int IsActor (edict_t *e)'):]
        is_actor = is_actor[:is_actor.index('\n}\n')]
        self.assertIn('!strcmp (c, "aw_npc") || !strcmp (c, "aw_creature")', is_actor)
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
        check = function(host, 'static int actor_block(const char *text,unsigned long n){')
        self.assertIn('!memcmp(text+start,"aw_npc",6)', check)
        self.assertIn('!memcmp(text+start,"aw_creature",11)', check)
        text = function(host, 'static char *placed_text(const place_row_t *r,uint32_t key,unsigned long *length,'
                              'unsigned *picked){')
        self.assertLess(text.index('if(text && r->kind==PLACE_ACTOR && !actor_block(text,n))'),
                        text.index('if(!text && read_string(r->id,id,sizeof(id)))text=own=AW_ActorsBaseText(id,&n);'))


if __name__ == '__main__':
    unittest.main()
