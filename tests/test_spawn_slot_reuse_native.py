# SPDX-License-Identifier: GPL-3.0-only
"""A reused dbg spawn slot starts as a new reference (DBG-SPAWN-SLOT-REUSE-KEEPS-HEALTH-74).

dbg spawn (engine aw_mwhost.c AW_MwscriptSpawn: the debug spawn menu and command, the stats gym's ring partners, a
cut-short rest's creature) keys each actor AW_ACTORS_SPAWNED | slot, 256 slots; from the 257th spawn of a session
spawn_slot hands out a slot whose actor is gone again. Before, the slot's old row of the actors' change list and its
script values were dropped, but not its live record, which is the one authority for health, magicka, fatigue and death
since ACTOR-HEALTH-STATES-74: the stats gym's 257th mudcrab came in at the worn-out health of the slot's first one (3 of
15), and the ring ended every round at its twenty partner resets. As the original makes a new reference of the record
(OpenMW 0.51 mwscript/transformationextensions.cpp PlaceAtPC/PlaceAtMe, mwclass/creature.cpp and npc.cpp
ensureCustomData), a key that comes free is now forgotten whole (aw_mwhost.c key_forget): the record, its effects,
always-active spells and charges, the fight orders against it, what was sold to it, and on the world change list its
body's changes, disposition, rank, row and pose, and this map's hidden entry. The same forget ends a summon (a slot's
next summon after one died) and a deleted script-made placement.

The fixture (tests/aga_spawn_slot_test.c) runs spawn_slot and the functions it calls, cut unchanged out of
AMIWIND_RUNTIME_SOURCE's aw_mwhost.c, over the real actor records (aw_actorstate.c, on a table the builder's own writer
made from tests/test_actorstate.py's master), effects (aw_effects.c), always-active spells (aw_spellstore.c) and world
change list (aw_ledger.c). Against the engine before the fix (its tree at the v0.0.74 release head) the checks of the
reused slots fail: the 257th rat comes back at health 3, drained, fighting, and the 258th person dead."""
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]


def function(text, head):
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def line(text, head):
    at = text.index(head)
    return text[at:text.index('\n', at) + 1]


def slot_slice():
    host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
    actors = (SRC / 'aw_actors.h').read_text(encoding='utf-8', errors='replace')
    out = ['/* cut from aw_mwhost.c and aw_actors.h by tests/test_spawn_slot_reuse_native.py */\n',
           line(actors, '#define AW_ACTORS_SPAWNED '), line(actors, '#define AW_ACTORS_SPAWNED_SLOTS '),
           line(host, 'typedef struct {uint32_t ref;int entity,map;float model,solid;} hidden_t;'),
           line(host, 'static hidden_t *hidden;static int hidden_count,hidden_capacity;'),
           function(host, 'static hidden_t *hidden_find(uint32_t ref,int create){'),
           function(host, 'static aw_ledger_row_t *ledger_row(uint32_t ref){'),
           function(host, 'static int actor_forget(uint32_t reference){')]
    if 'static void reputation_forget(uint32_t key){' in host:   # a person's reputation (MWSCRIPT-REPUTATION-DISPOSITION-PARTIAL-68)
        out += [line(host, 'static int disposition_key_ok(uint32_t ref){'),
                line(host, 'static void reputation_fact(uint32_t reference,char id[32]){'),
                function(host, 'static void reputation_forget(uint32_t key){')]
    if 'static void key_forget(uint32_t key){' in host:
        out.append(function(host, 'static void key_forget(uint32_t key){'))
    out.append(function(host, 'static int spawn_slot(void){'))
    return ''.join(out)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class SpawnSlotReuseNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import test_actorstate
        from test_aga_native_source import NativeSourceTests
        prog, raw, _ = test_actorstate.build()
        spells = prog.actors.spell_index
        with tempfile.TemporaryDirectory(prefix='aw-spawn-slot-') as tmp:
            tmp = Path(tmp)
            (tmp / 'a.awm').write_bytes(raw)
            (tmp / 'spawn_slot_slice.c').write_text(slot_slice(), encoding='utf-8')
            NativeSourceTests.compile_run(
                cls('test_the_257th_spawn_is_a_new_reference'), 'aga_spawn_slot_test.c',
                [SRC / 'aw_actorstate.c', SRC / 'aw_effects.c', SRC / 'aw_spellstore.c', SRC / 'aw_ledger.c'],
                cflags=['-I' + str(tmp), '-Wall', '-Wno-unused-function', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all'],
                arguments=[str(tmp / 'out.txt'), str(tmp / 'a.awm'), str(spells['test spell']), str(spells['rat pox'])])
            cls.out = (tmp / 'out.txt').read_text(encoding='ascii').splitlines()

    def line(self, head):
        return next((l for l in self.out if l.startswith(head + ' ')), head + ' (none)')

    def test_the_slots_go_round(self):
        self.assertIn('done', self.out)
        self.assertEqual(self.line('spawn 1'), 'spawn 1 slot 0', self.out)
        self.assertEqual(self.line('spawn 256'), 'spawn 256 slot 255', self.out)
        self.assertEqual(self.line('spawn 258'), 'spawn 258 slot 1', self.out)
        # a slot whose actor is still in the loaded world is passed over, its record kept as it is
        self.assertEqual(self.line('spawn 259'), 'spawn 259 slot 3', self.out)
        self.assertEqual(self.line('here kept'), 'here kept health 7', self.out)

    def test_the_first_ones_wear_out_as_in_the_ring(self):
        # the fixture's own set-up, read back: what a reused slot must not bring back
        self.assertEqual(self.line('spawn 1 health'), 'spawn 1 health 30 of 30 magicka 0 of 0 fatigue 60 of 60 dead 0 '
                         'strength 20 of 20 spells 0 effects 0 order 0', self.out)
        worn = self.line('worn health')
        self.assertTrue(worn.startswith('worn health 3 of 30 magicka 0 of 0 fatigue 5 of 60 dead 0 strength 10 of 20 '
                                        'spells 1 effects 1 order 1'), self.out)
        self.assertEqual(self.line('worn orders'), 'worn orders 2 sold 1 charges 1 content 1 disposition -1 rank -1 row 1 '
                         'pose 1 hidden 1', self.out)
        self.assertTrue(self.line('killed health').startswith('killed health 0 of 50 magicka 4 of 20 fatigue 10 of 100 '
                                                              'dead 1'), self.out)
        self.assertIn('disposition 90 rank 4', self.line('killed orders'), self.out)

    def test_the_257th_spawn_is_a_new_reference(self):
        # the rat of the reused slot 0: its record's health, magicka and fatigue, alive, nothing on it, no fight order;
        # the old engine: health 3 of 30, fatigue 5, drained to 10, its spell, its effect and its order kept
        self.assertEqual(self.line('spawn 257 health'), 'spawn 257 health 30 of 30 magicka 0 of 0 fatigue 60 of 60 dead 0 '
                         'strength 20 of 20 spells 0 effects 0 order 0', self.out)
        # nothing else of the old one under the key: the other actor's order against it, the sold thing, the charge,
        # its body's taken thing, its world row (disabled) with its scale, this map's hidden entry
        self.assertEqual(self.line('spawn 257 orders'), 'spawn 257 orders 0 sold 0 charges 0 content 0 disposition -1 '
                         'rank -1 row 0 pose 0 hidden 0', self.out)
        # the actors' change-list row and the script values are forgotten as before
        self.assertEqual(self.line('spawn 257 slot'), 'spawn 257 slot 0 row forgets 1 script forgets 1', self.out)

    def test_the_258th_spawn_in_a_killed_ones_slot_is_alive(self):
        # the person of slot 1, killed with a disease, its disposition and rank changed: whole and alive, as its record
        self.assertEqual(self.line('spawn 258 health'), 'spawn 258 health 50 of 50 magicka 20 of 20 fatigue 100 of 100 '
                         'dead 0 strength 50 of 50 spells 0 effects 0 order 0', self.out)
        self.assertEqual(self.line('spawn 258 orders'), 'spawn 258 orders 0 sold 0 charges 0 content 0 disposition -1 '
                         'rank -1 row 0 pose 0 hidden 0', self.out)


class KeyForgetWiringTests(unittest.TestCase):
    """Every way a script-made key comes free goes through the one forget (these read the engine's own source)."""

    @classmethod
    def setUpClass(cls):
        cls.host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')

    def body(self, head):
        return function(self.host, head)

    def test_the_forget_drops_every_store_kept_under_the_key(self):
        forget = self.body('static void key_forget(uint32_t key){')
        for call in ('AW_ActorsPlacedForget(key);', 'AW_MwvmForget(key);', '(void)actor_forget(key);',
                     '(void)AW_ActorOrdersAgainst(key);', '(void)AW_SoldForget(key);',
                     '(void)AW_LedgerContentDrop(&aw_ledger,key);',
                     'AW_LedgerValueDrop(&aw_ledger,AW_LEDGER_DISPOSITIONS,key);', '(void)AW_LedgerRankDrop(&aw_ledger,key);',
                     'r->fields=0;AW_LedgerTidy(&aw_ledger,key);', '*h=hidden[--hidden_count];'):
            with self.subTest(call=call):
                self.assertIn(call, forget)
        # the respawn's own forget: the record, its always-active spells, its effects and its items' charges
        respawn = self.body('static int actor_forget(uint32_t reference){')
        for call in ('AW_ChargesForget(reference)', 'AW_SpellStoreForget(reference)', 'AW_EffectsForget(reference)',
                     'AW_ActorForget(reference)'):
            with self.subTest(call=call):
                self.assertIn(call, respawn)

    def test_every_free_key_goes_through_it(self):
        self.assertIn('key_forget(key);', self.body('static int spawn_slot(void){'))
        self.assertNotIn('AW_MwvmForget', self.body('static int spawn_slot(void){'))
        remove = self.body('static void spawn_remove(edict_t *e){')
        self.assertLess(remove.index('AW_ActorsRemove(e);'), remove.index('if(spawned_key(key))key_forget(key);'))
        despawn = self.body('void AW_MwscriptDespawnAll(void){')
        self.assertIn('spawned_key(key=v->_float>0?(uint32_t)v->_float:0)', despawn)   # read before the edict goes
        self.assertLess(despawn.index('AW_ActorsRemove(e);'), despawn.index('key_forget(key);'))
        end = self.body('static void summon_end(summon_t *s,int flash){')
        self.assertLess(end.index('AW_ActorsRemove(e);'), end.index('key_forget(s->key);'))
        self.assertIn('key_forget(ref);', self.body('static void placed_gone(uint32_t ref){'))
        # declared before its first caller, defined once
        self.assertLess(self.host.index('static void key_forget(uint32_t key){'),
                        self.host.index('static void placed_gone(uint32_t ref){'))
        self.assertEqual(len(re.findall(r'static void key_forget\(uint32_t key\)\{', self.host)), 1)


if __name__ == '__main__':
    unittest.main()
