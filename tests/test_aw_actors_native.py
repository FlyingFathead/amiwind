# SPDX-License-Identifier: GPL-3.0-only
"""The type 1 window's actors (engine aw_actors.c, EXPERIMENTAL, "chim crossing 1"), compiled natively with small
stubs (tests/aga_actors_test.c): the spawn queue and its per-tick budget, the warm step's order (warm 0 and 1),
the client lists keeping mover models lazy, actor-table queue entries (placement, id and instance scale from the
record) and the levelled roll (the same picks for the same seed, kept for a later join). The frame maps and the
actor table are real files: the table is built by the builder (tools/chim/actors.py) from the synthetic master of
tests/test_chim_levelled.py with one instance scale. Synthetic data only. AMIWIND_RUNTIME_SOURCE names another
engine tree to compile (an older one, to see a check fail before its fix).
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'src', ROOT / 'tools', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
SRC = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga'))) / 'src'

ACTORS = [  # (model, origin, ref, voice): the nearest to the player (at 0 0) first when spawned one per tick
    ('progs/a_far_mover.mdl', (900, 0, 0), 503, 'npc/far.wav'),
    ('progs/a_near.mdl', (100, 0, 0), 501, 'npc/near.wav'),
    ('progs/a_mid.mdl', (400, 0, 0), 502, 'npc/mid.wav'),
]
SCALED = {14: 1.5}  # the crab reference of test_chim_levelled's master


def frame_map(actors):
    text = '{\n"classname" "worldspawn"\n}\n{\n"classname" "light"\n"origin" "0 0 64"\n}\n'
    for model, origin, ref, voice in actors:
        text += ('{\n"classname" "aw_npc"\n"model" "%s"\n"origin" "%d %d %d"\n"aw_ref" "%d"\n"aw_voice" "%s"\n}\n'
                 % (model, *origin, ref, voice))
    body = text.encode('latin1')
    return b'CHIM' + struct.pack('<ii', 12, len(body)) + body


# "chim actors hash" in the fixture's hashrows case, as the base commit 336e02e83 (static rows) printed it
# (ENGINE-STATIC-BUFFER-AUDIT-75): the lines are sorted by reference, the dead listed apart, the refusal prints no hash
HASH_LINES = [
    'hash first actor ref 501 at 60 32 0 state 0 health -1',
    'hash first actor ref 503 at 35 32 0 state 0 health -1',
    'hash first dead 502',
    'hash first = fd9d7a9a (2 actors, player cell 0 0)',
    'hash rows: 1 block(s) taken, 1 given back',
    'hash refused: no memory',
    'hash again actor ref 501 at 60 32 0 state 0 health -1',
    'hash again actor ref 503 at 35 32 0 state 0 health -1',
    'hash again dead 502',
    'hash again = fd9d7a9a (2 actors, player cell 0 0)',
    'hash noplayer: no player or no CHIM region frame',
    'hash rows passed',
]


def actor_table():
    from chim import actors as A
    import test_chim_levelled as L
    data, _ = A.build_table(A.exterior_actors(L.MASTER), {}, A.levelled_lists(L.MASTER), A.creature_ids(L.MASTER),
                            L.LIBRARY, scales=SCALED)
    return A, data


@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class ActorsNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from test_aga_native_source import tree_project_version
        cls.A, data = actor_table()
        cls.lists = cls.A.read_lists(data)
        cls.head, cls.cells, cls.records, cls.bases, _ = cls.A.read_table(data)
        cls.tmp = tempfile.TemporaryDirectory(prefix='amiwind-actors-c-')
        tmp = Path(cls.tmp.name)
        (tmp / 'chim-actors.cca').write_bytes(data)
        (tmp / 'frame.chim').write_bytes(frame_map(ACTORS))
        (tmp / 'frame2.chim').write_bytes(frame_map([(m, o, r + 100, v) for m, o, r, v in ACTORS]))
        tree_project_version().generate_native(ROOT / 'VERSION', tmp)
        cls.exe = tmp / 'check'
        cmd = ['cc', '-std=gnu89', '-O1', '-Wall', '-Wno-unused', '-fsanitize=undefined', '-fno-sanitize-recover=all',
               '-include', str(ROOT / 'tests/aga_test_files.h'), '-I' + str(tmp), '-I' + str(SRC),
               str(ROOT / 'tests/aga_actors_test.c'), str(SRC / 'aw_actors.c'), str(SRC / 'chim/chim_actor_table.c'),
               str(SRC / 'chim/chim_format.c'), str(SRC / 'mathlib.c'), str(SRC / 'aw_format.c'),
               str(SRC / 'aw_ledger.c'),   # CELL-CHANGES-59 slice 6: the actors' rows are on the world change list
               str(SRC / 'aw_debuguse.c'),   # SAVE-ANCESTRY-75: the debug-use mark dbg kill and despawn set
               str(ROOT / 'tests/aga_hook_stubs.c'), '-lm',
               # ENGINE-STATIC-BUFFER-AUDIT-75: the fixture sees every malloc and free (aga_actors_test.c __wrap_malloc)
               '-Wl,--wrap=malloc,--wrap=free', '-o', str(cls.exe)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_check(self, mode, seed=0, *extra):
        tmp = Path(self.tmp.name)
        result = subprocess.run([str(self.exe), mode, str(tmp / 'chim-actors.cca'), str(tmp / 'frame.chim'), str(seed),
                                 str(tmp / 'frame2.chim'), *map(str, extra)], capture_output=True, text=True, cwd=tmp)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_queue_and_budget(self):
        self.assertIn('queue and budget passed', self.run_check('queue'))

    def test_a_full_entity_table_refuses_an_actor_and_the_session_goes_on(self):
        """ENTITY-HEADROOM-TYPICAL-PLAYTHROUGH-77: every actor's spawn (aw_actors.c SpawnOne: a window cell's, a room's
        levelled creature, and through AW_ActorsSpawnVisitor the summons, followers, script placements, rest creatures,
        resurrections and dbg spawn) leaves the slots kept for the runtime reserve free; one that would not is refused
        with a console line naming it, its place and the table's use. The engine before took the slot (the first case
        spawns: 'full alive 1') and, with the table full, ended the session in ED_Alloc (the fixture aborts)."""
        import map_engine_limits as mel
        limit = mel.limits()['max_edicts']
        keep = mel.runtime_edicts()
        out = self.run_check('full')
        lines = out.splitlines()
        self.assertIn('full table passed', out)
        # the engine keeps exactly the slots the map gate counts as the runtime reserve (aw_combat.c ITEMS_KEPT too)
        self.assertIn('full keep %d of %d' % (keep, limit), lines)
        self.assertIn('full alive 0 used %d' % (limit - keep), lines)            # waits in the queue
        self.assertIn('full freed alive 1 used %d' % (limit - keep), lines)      # a freed slot taken, no growth
        self.assertIn('full waiting alive 1', lines)                             # freed 0.2 s ago: waits
        self.assertIn('full waited alive 2 used %d' % (limit - keep), lines)
        self.assertIn('full placed refused used %d' % limit, lines)
        self.assertIn('full levelled refused used %d' % limit, lines)
        said = [l for l in lines if l.startswith('actors: no entity slot to spare for ')]
        # what and where: the kind, the reference and model from its text, its place, the map and the table's use;
        # the same actor named again only after 5 s (the second tick's refusal is not repeated)
        self.assertEqual(said[0], "actors: no entity slot to spare for a window cell's actor ? (ref 501, model "
                         "progs/a_near.mdl) at 100 0 0 in fullmap: %d of %d used, %d live; refused, the session goes "
                         "on (%d kept free for items, lights, drops, companion and arena)"
                         % (limit - keep, limit, limit - keep, keep))
        self.assertEqual([l.split('(ref ')[1].split(',')[0] for l in said], ['501', '502', '502', '503', '777', said[-1]
                         .split('(ref ')[1].split(',')[0]])
        self.assertTrue(said[-1].startswith("actors: no entity slot to spare for a room's levelled creature "), said)
        self.assertIn('placed_one (ref 777, model progs/a_placed.mdl) at 5 6 7 in fullmap: %d of %d used' % (limit, limit),
                      said[4])
        self.assertIn('chim actors: 7 refused for want of an entity slot (%d of %d kept free' % (keep, limit), out)

    def test_a_disabled_actor_is_not_spawned(self):
        # v0.0.51 object state: a script's Disable keeps the window from spawning it; Enable lets the next join do it
        self.assertIn('disabled actor passed', self.run_check('disabled'))

    def test_warm_order(self):
        out = self.run_check('warm')
        self.assertIn('warm 0 order passed', out)
        self.assertIn('warm 1 order passed', out)

    def test_a_fight_before_the_first_think_stands_the_actor_up_first(self):
        # GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74: the combat layer's hook runs a fresh actor's first think (on the
        # floor, its box, solid) before its fight holds it; before, the stats gym's partner put back after a kill was
        # fought with no box and every shot passed through it
        out = self.run_check('firstthink')
        self.assertIn('an actor engaged before its first think: 1 first think(s) run, solid 3, height 33.25', out)
        self.assertIn('first think before a fight passed', out)

    def test_client_lists_keep_movers_lazy(self):
        self.assertIn('lazy mover models passed', self.run_check('lazy'))

    def test_actors_hash_takes_its_rows_when_run(self):
        # ENGINE-STATIC-BUFFER-AUDIT-75: "chim actors hash" holds its rows only while it runs (they were 79,200 bytes of
        # static memory on the m68k build): the same lines and hash as the static tables gave (HASH_LINES, the base
        # commit's output), every block it takes given back, and without memory it says so and prints no hash line
        out = self.run_check('hashrows')
        self.assertEqual([line for line in out.splitlines() if line.startswith('hash ')], HASH_LINES)

    def test_change_list_survives_a_save(self):
        # the save's export and a load's import (aw_save_changes_export/import): a killed actor stays dead, a moved
        # one stands where it was left
        self.assertIn('save round trip passed', self.run_check('save'))

    def test_the_dead_stay_dead_across_a_room_and_a_save(self):
        # ACTOR-DEAD-RESPAWN-INTERIOR-65: killed outdoors (a fight, and a script on the actor record), a room entered and
        # left twice, then a save and a load: the town's map spawns them again inside the player's scene set-up, which
        # empties the combat slots; the change list is applied after it, so both bodies lie dead and the third lives
        self.assertIn('dead stay dead passed', self.run_check('deadstay'))

    def test_a_load_holds_what_the_save_held(self):
        """SAVE-LOAD-ACTOR-ROWS-GROW-75: a save at Seyda Neen's start held 97 rows of the world change list and the
        town map's 17 actors alive then as the save's own entries; its load kept all 114 as rows, so dbg savecheck
        found the actors part changed, and a save after that load wrote 114 rows and no entry. Now an entry becomes a
        scene row that its actor takes at the load and that goes then (a death, a fight, a pick stay rows); one no
        actor took yet is written back as its entry. In small: four residents alive at the save (one walked), two rows,
        one entry of an actor the load does not spawn: after the load each resident stands where it was saved, the
        list holds 3 rows (before: 7) with the save's bytes, and a save at once writes the same five entries (before:
        none)."""
        out = self.run_check('loadrows')
        self.assertIn('load rows: list 3 rows, entries 5 then 5\n', out)
        self.assertIn('load rows passed', out)

    def test_respawn_and_corpse_clearing_follow_the_original_over_time(self):
        # ACTOR-RESPAWN-CORPSE-RULES-66 (OpenMW 0.51 CellStore::respawn / clearCorpse; Morrowind.esm fCorpseRespawnDelay
        # 72, fCorpseClearDelay 72): with the game clock moved forward, an ordinary NPC's body is cleared after 72 h and
        # it stays dead for good, a Respawn-flagged one comes back, a Persistent one's body stays; through a save too
        self.assertIn('corpse rules passed', self.run_check('corpse'))

    def test_a_disposed_body_is_gone_for_good_unless_it_respawns(self):
        # CORPSE-DISPOSE-MISSING-65 (OpenMW 0.51 container.cpp onDisposeCorpseButtonClicked, npc.cpp / creature.cpp
        # respawn): Dispose of Corpse frees a dead actor's body at once, its row dead and cleared with its death time; a
        # Persistent one is refused and stays; no body is laid down again; a Respawn-flagged one is back alive at
        # fCorpseClearDelay from its death, an ordinary one never, through a save and a load too
        self.assertIn('dispose rules passed', self.run_check('dispose'))

    def test_an_outdoor_body_lies_there_until_its_clear_delay(self):
        # OUTDOOR-DEAD-BODY-GONE-66: a joining outdoor cell's dead actor is spawned as its body (laid down, lootable)
        # until fCorpseClearDelay, then cleared for good; "chim actors corpses 0" keeps the older method (not spawned)
        self.assertIn('outdoor corpse passed', self.run_check('outdoorcorpse'))

    def test_creatures_near_the_player_alive_sent_and_drawn(self):
        # OUTDOOR-CREATURES-MISSING-66 (v0.0.71): "chim actors creatures near" (dbg creatures near; the smoke's wild stops
        # read it) counts the creatures as the player meets them, where "chim actors creatures" counts every creature of
        # the map: alive within the range, how many the client got in the last frame and draws, the dead there, the
        # alive farther away and the nearest; a person is never counted; without the client's answer it says so
        out = self.run_check('near')
        self.assertIn("Creatures near: the client's side is not known in this build", out)
        self.assertIn('Creatures near: 3 alive within 2048 units of the player (2 sent to the client in the last frame, 1 '
                      'in its draw list); 1 dead there, 1 alive farther away; the nearest Mudcrab at 300 units, 0 units '
                      "above the player's feet", out)
        self.assertIn('Creatures near: 1 alive within 1000 units of the player (1 sent to the client in the last frame, 1 '
                      'in its draw list); 1 dead there, 3 alive farther away; the nearest Mudcrab at 300 units', out)
        self.assertIn('near passed', out)

    def test_summon_takes_an_optional_reference(self):
        # JOURNEY-STEP7-FIGHTER-NEAREST-66: "chim actors summon REF" copies the living resident of that reference, the
        # bare form still the nearest; an unknown or dead reference copies nobody and says so
        out = self.run_check('summonref')
        self.assertIn('summon by reference passed', out)
        self.assertIn('chim actors summon: no living actor of reference 999 here', out)

    def test_home_frame_keeps_its_own_actors(self):
        # CHIM-ACTORS-TOWN-RETURN-EMPTY-47: a town frame's residents beside its own cell stay while the frame is held
        self.assertIn('home frame actors passed', self.run_check('home'))

    def test_table_entries_take_the_record(self):
        out = [l.split() for l in self.run_check('table').splitlines() if l.startswith('table ref ')]
        got = {int(l[2]): l for l in out}
        cell = next(c for c in self.cells if tuple(c[0]) == (0, 0))
        first, count = cell[1], cell[2]
        crab = next(r for r in self.records[first:first + count] if r['key'] == 14)
        line = got[14]
        self.assertAlmostEqual(float(line[4]), crab['origin'][0] + 2048, places=2)
        self.assertAlmostEqual(float(line[5]), crab['origin'][1], places=2)
        self.assertAlmostEqual(float(line[6]), crab['origin'][2], places=2)
        self.assertAlmostEqual(float(line[8]), crab['yaw'], places=2)
        self.assertEqual(line[10], 'progs/c_crab.mdl')
        self.assertAlmostEqual(float(line[12]), 1.5, places=3)          # the instance scale reaches the entity
        self.assertNotIn(13, got)                                          # the villager: no model in this build
        for key, l in got.items():
            if key != 14:
                self.assertAlmostEqual(float(l[12]), 1.0, places=3)     # unscaled references stay at 1

    def test_room_levelled_entity_rolls_spawns_there_and_keeps_its_pick(self):
        """CREATURE-ROOM-LEVELLED-54: a room map's aw_levelled entity is rolled from the table's list (its index in
        'sounds'), the creature spawned at the entity's place under its reference, the same one again when the room
        loads again (the C side asserts place and pick); at level 30 a list gives at least as much as at level 1."""
        out = self.run_check('room')
        self.assertIn('room levelled passed', out)
        rows = [l.split() for l in out.splitlines() if l.startswith('room ') and len(l.split()) == 5]
        self.assertTrue(rows)
        self.assertTrue(any(r[4] != 'none' for r in rows))

    def test_record_id_gives_its_world_model(self):
        # COMBAT-PLAYGROUND-CREATURE-HUMANOID-61: the combat playground draws a creature record with the model its
        # actor table base names (the mudcrab's), none for one without a model in this build
        out = self.run_check('basemodel')
        self.assertIn('base model progs/c_crab.mdl', out)
        self.assertIn('base model passed', out)

    def test_spawn_list_reads_every_living_base_with_its_name(self):
        # DBG-SPAWN-MENU-67: dbg spawn's list is every base of the table that spawns a living actor, with the record id
        # and the name its text holds (the creature and NPC libraries write aw_source_id and netname, as here); a base
        # without an id, a body (aw_corpse) and a creature without a model in this build are left out
        import test_chim_levelled as L
        library = {'crab': '"aw_source_id" "crab"\n"classname" "aw_npc"\n"model" "progs/c_crab.mdl"\n"netname" "Mudcrab"\n',
                   'rat': '"aw_source_id" "rat"\n"classname" "aw_npc"\n"model" "progs/c_rat.mdl"\n',
                   'rat_diseased': '"classname" "aw_npc"\n"model" "progs/c_rat.mdl"\n"netname" "Diseased Rat"\n',
                   'dead_rat': '"aw_source_id" "dead_rat"\n"classname" "aw_corpse"\n"model" "progs/c_rat.mdl"\n'}
        data, _ = self.A.build_table(self.A.exterior_actors(L.MASTER), {}, self.A.levelled_lists(L.MASTER),
                                     self.A.creature_ids(L.MASTER), library)
        tmp = Path(self.tmp.name)
        (tmp / 'spawn-actors.cca').write_bytes(data)
        result = subprocess.run([str(self.exe), 'baseeach', str(tmp / 'spawn-actors.cca'), str(tmp / 'frame.chim'), '0',
                                 str(tmp / 'frame2.chim')], capture_output=True, text=True, cwd=tmp)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        given = sorted(set(l[5:] for l in result.stdout.splitlines() if l.startswith('each ')))
        self.assertEqual(given, ['crab|Mudcrab|1', 'rat||1'])
        count = int(next(l for l in result.stdout.splitlines() if l.startswith('base each ') and 'seen' not in l)[10:])
        seen = int(next(l for l in result.stdout.splitlines() if l.startswith('base each seen '))[15:])
        self.assertEqual(count, seen)
        self.assertGreaterEqual(count, 2)

    def test_a_named_list_is_rolled_by_its_id(self):
        # v0.0.67 (REST-CUT-NO-CREATURE-67, MWSCRIPT-PLACE-OTHER-KINDS-62): the builder's named lists (a region's sleep
        # list, a list a script places) are in the table with a levelled base of their own, last among the bases; the
        # engine rolls one by its id for a reference and keeps the pick (aw_actors.c AW_ActorsLevelledText). Before
        # v0.0.67 a list no exterior reference names had no base: the engine could not find it by id at all.
        import test_chim_levelled as L
        refs = self.A.exterior_actors(L.MASTER)
        data, report = self.A.build_table(refs, {}, self.A.levelled_lists(L.MASTER), self.A.creature_ids(L.MASTER),
                                          L.LIBRARY, named=('UNUSED', 'late', 'not_a_list'))
        self.assertEqual((report['levelled']['named_lists'], report['levelled']['named_lists_added']), (2, 1))
        _, _, _, bases, _ = self.A.read_table(data)
        lists = self.A.read_lists(data)
        tail = bases[-2:]
        self.assertEqual([b['hash'] for b in tail], [self.A.fnv('late'), self.A.fnv('unused')])
        self.assertTrue(all(b['kind'] == self.A.KINDS['LEVC'] and not b['text'] for b in tail))
        unused = lists[tail[1]['list']]
        self.assertEqual(len(unused[2]), 1)
        self.assertEqual(bases[unused[2][0][1]]['text'], L.LIBRARY['crab'])      # the crab, with its model
        tmp = Path(self.tmp.name)
        (tmp / 'named-actors.cca').write_bytes(data)
        result = subprocess.run([str(self.exe), 'named', str(tmp / 'named-actors.cca'), str(tmp / 'frame.chim'), '0',
                                 str(tmp / 'frame2.chim')], capture_output=True, text=True, cwd=tmp)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('named unused progs/c_crab.mdl', result.stdout)
        self.assertIn('named lists passed', result.stdout)
        # without names the table is byte for byte the table of before
        plain, _ = self.A.build_table(refs, {}, self.A.levelled_lists(L.MASTER), self.A.creature_ids(L.MASTER),
                                      L.LIBRARY)
        self.assertEqual(plain, self.A.build_table(refs, {}, self.A.levelled_lists(L.MASTER),
                                                   self.A.creature_ids(L.MASTER), L.LIBRARY, named=())[0])

    def test_home_cell_joins_its_levelled_points(self):
        """OUTDOOR-CREATURES-HOME-CELL-67: the region frame map the session loads brings its cell's people and placed
        creatures but no levelled point (tools/chim/region_actors.py defers them), and the window's home frame never
        joins, so the arrival cell had none of its levelled creatures. A new map's first window tick joins the home
        cell's levelled points from the table: exactly the builder's roll for them at the player's level (the crab and
        the villager of the cell are not joined twice). A map change drops the queue of the map before (its places are
        that map's)."""
        import re
        for seed in (7, 8):
            out = self.run_check('homejoin', seed)
            self.assertIn('home join passed', out)
            self.assertIn('home cells joined 1', out)
            self.assertIn('home cells joined 2', out)
            self.assertIn('queued actors of the map before dropped', out)
            got = {int(l.split()[2]): l.split()[3] for l in out.splitlines() if l.startswith('homejoin ref ')}
            want = {}
            for r in self.records:
                b = self.bases[r['base']]
                if r['key'] not in (11, 12) or 'list' not in b:
                    continue
                pick, _ = self.A.levelled_pick(self.lists, b['list'], 1, self.A.rng_seed(r['key'], seed))
                m = re.search(r'"model" "([^"]+)"', self.bases[pick]['text']) if pick >= 0 else None
                if m:
                    want[r['key']] = m.group(1)
            self.assertEqual(got, want, seed)

    def test_same_map_reload_and_save_load_join_again(self):
        """ACTOR-TABLE-SAME-MAP-RELOAD-67: the map the player stands in spawned again under the same name (a save made
        there loaded, dbg aw hors 0) joined none of its cells, because the ticks told a new map by its name alone. Every
        server spawn now resets that (AW_ActorsServerReset, called by sv_main.c SV_SpawnServer): the reload and the
        save's load give the same creatures as the first spawn (the builder's roll, the picks kept), and a room spawned
        again takes its set-up again."""
        import re
        src = (SRC / 'sv_main.c').read_text(encoding='latin-1')
        spawn = src.split('void SV_SpawnServer', 1)[1]
        self.assertLess(spawn.index('memset (&sv, 0, sizeof(sv));'), spawn.index('AW_ActorsServerReset();'))
        for seed in (7, 8):
            out = self.run_check('samemap', seed)
            self.assertIn('same map passed', out)
            self.assertIn('home cells joined 3', out)
            passes = {}
            for line in out.splitlines():
                if line.startswith('samemap ') and ' ref ' in line:
                    w = line.split()
                    passes.setdefault(w[1], {})[int(w[3])] = w[4]
            self.assertEqual(set(passes), {'first', 'reload', 'load'})
            self.assertEqual(passes['first'], passes['reload'])
            self.assertEqual(passes['first'], passes['load'])
            want = {}
            for r in self.records:
                b = self.bases[r['base']]
                if r['key'] not in (11, 12) or 'list' not in b:
                    continue
                pick, _ = self.A.levelled_pick(self.lists, b['list'], 1, self.A.rng_seed(r['key'], seed))
                m = re.search(r'"model" "([^"]+)"', self.bases[pick]['text']) if pick >= 0 else None
                if m:
                    want[r['key']] = m.group(1)
            self.assertEqual(passes['first'], want, seed)

    def test_a_point_that_rolled_nothing_rolls_again_at_its_next_load(self):
        """LEVELLED-NOTHING-NEVER-ROLLED-AGAIN-71: a levelled creature point that rolled nothing kept that nothing in the
        change list for good, and with the fixed seed the same points stayed empty in every game (17 of 29 around the
        maintainer's v0.0.70-dev7 spot). The original rolls an empty levelled list again at every load of its cell
        (OpenMW 0.51 apps/openmw/mwworld/cellstore.cpp CellStore::respawn, apps/openmw/mwclass/creaturelevlist.cpp
        CreatureLevList::respawn). Cell 1 0 joins and leaves twelve times with a seed whose first roll of reference 21
        (the list 'outer': 'maybe', chance none 25, at level 1) gives nothing: it gives a creature at a later load and
        keeps it from then on; reference 22 ('late': nothing below level 4) rolls again at every load and stays empty.
        With "chim actors reroll 0" (the method before) reference 21 stays empty in all twelve: this test fails there."""
        import re
        outer = next(b['list'] for b in self.bases if b.get('kind') == self.A.KINDS['LEVC'] and
                     b['hash'] == self.A.fnv('outer'))
        seed = next(s for s in range(500)
                    if self.A.levelled_pick(self.lists, outer, 1, self.A.rng_seed(21, s))[0] == self.A.PICK_NONE)
        out = self.run_check('reroll', seed)
        self.assertIn('reroll 1 passed', out)
        self.assertIn('reroll 0 passed', out)
        rows = {}
        for line in out.splitlines():
            w = line.split()
            if len(w) == 10 and w[0] == 'reroll' and w[2] == 'pass':      # reroll R pass N ref 21 M21 ref 22 M22
                rows.setdefault(w[1], []).append((w[6], w[9]))
        self.assertEqual(len(rows['1']), 12)
        self.assertEqual(len(rows['0']), 12)
        got21 = [a for a, _ in rows['1']]
        self.assertEqual(got21[0], 'none')                                   # the seed's first roll: nothing
        later = [i for i, m in enumerate(got21) if m != 'none']
        self.assertTrue(later, got21)                                        # a later load gives a creature
        self.assertIn(got21[later[0]], ('progs/c_rat.mdl', 'progs/c_crab.mdl'))
        self.assertEqual(set(got21[later[0]:]), {got21[later[0]]})           # and keeps it from then on
        self.assertEqual({b for _, b in rows['1']}, {'none'})                # 'late' has nothing at level 1
        counts = [(int(a), int(b)) for a, b in
                  re.findall(r'empty points rolled again (\d+) \((\d+) gave a creature; reroll 1\)', out)]
        self.assertTrue(counts, out)
        again, gave = max(counts)                                            # the table line after the twelve loads
        self.assertGreaterEqual(again, 11 + later[0])                        # 22 every later load, 21 until its creature
        self.assertEqual(gave, 1)
        # the method before: a nothing kept for good
        self.assertEqual(rows['0'], [('none', 'none')] * 12)

    def test_a_load_gives_back_the_saved_levelled_points(self):
        """LOAD-JOINS-READ-OLD-LIST-REROLL-75: a save's load spawns its map, and the window's joins ran there before the
        save's spawn made the save's world change list the session's: they read the list of the game before the load,
        and a point that had rolled nothing rolled again (Seyda Neen: 53 creatures queued at the save, 62 after its
        load, the list itself equal). Now the joins of a load read the save's list and roll nothing again; the creatures
        they queue wait for the save's spawn (OpenMW 0.51 loads a saved game's cells without their respawn). A save with
        reference 21 empty, then play gives 21 a rat, then twelve loads of the save: after each the place holds the
        save's actors, 21 stays empty on the list, and the levelled points that give a creature are the save's (the
        same count waiting while the load waits for its spawn). Before, the first load spawned the rat at 21."""
        import re
        outer = next(b['list'] for b in self.bases if b.get('kind') == self.A.KINDS['LEVC'] and
                     b['hash'] == self.A.fnv('outer'))
        seed = next(s for s in range(500)
                    if self.A.levelled_pick(self.lists, outer, 1, self.A.rng_seed(21, s))[0] == self.A.PICK_NONE)
        rat = next(i for i, b in enumerate(self.bases) if b.get('kind') == self.A.KINDS['CREA'] and
                   'progs/c_rat.mdl' in b.get('text', ''))
        out = self.run_check('loadjoin', seed, rat + 2)
        self.assertIn('load join passed', out)
        self.assertIn('loadjoin: 0 differences from the save in 12 loads', out)
        saved = re.search(r'^loadjoin at the save:(.*)$', out, re.M).group(1).split()
        self.assertNotIn('21=progs/c_rat.mdl', saved)
        after = re.findall(r'^loadjoin after a load, as at the save:(.*)$', out, re.M)
        self.assertEqual(after, [' ' + ' '.join(saved)] * 12 if saved else [''] * 12)
        self.assertEqual(re.findall(r'^loadjoin pass \d+: list ref 21 pick (\d+)$', out, re.M), ['1'] * 12)
        points = re.findall(r'^loadjoin (at the save|while the load waits|after a load): (\d+) levelled points give a '
                            r'creature \((\d+) standing, (\d+) waiting\)$', out, re.M)
        at_save = [p for p in points if p[0] == 'at the save']
        waits = [p for p in points if p[0] == 'while the load waits']
        loads = [p for p in points if p[0] == 'after a load']
        self.assertEqual(len(at_save), 1)
        self.assertEqual(waits, [('while the load waits', at_save[0][1], '0', at_save[0][1])])
        self.assertEqual(loads, [('after a load', at_save[0][1], at_save[0][1], '0')] * 12)
        kept = re.findall(r"kept empty at a save's load (\d+)", out)
        self.assertTrue(kept and int(kept[-1]) >= 12, out)                    # 21 at each of the twelve loads

    def test_the_town_seam_joins_each_point_once_on_both_sides(self):
        """OUTDOOR-CREATURES-MISSING-66, the town seam (v0.0.77): a town map joined only the cells of its core, and a
        town's cells have no frame in the world, so in the window nothing joined them: the creatures within a cell of
        the town's edge were missing on both sides of it (Seyda Neen's road: 37 levelled points of the town's cells on
        the wild frames' bands and 31 of the wild cells on the town's band, in the v0.0.76 table). Cell 0 0 is a town's
        cell here (tests/aga_actors_test.c seam_case). The town map joins its core and the points of cell 1 0 on its
        ground beside the core (21, 25 units past the edge, and 22); the window joins the town cell's points with the
        frame that owns each (12 and 14 the home frame south of it, 11 the west frame), each once, with the town's
        picks, and no empty point rolls again across the level change (the original keeps the cells beside the player
        loaded). A frame leaving while another holds the point's ground keeps it, the same frame joining again spawns
        nothing twice, and with no frame holding its ground it goes; a save and its load give the same place; an empty
        point rolls again once its cell unloaded (a leave, a room), as since v0.0.71. The engine before has none of
        this: the town map has no 21, the window none of 11, 12 and 14."""
        import re
        outer = next(b['list'] for b in self.bases if b.get('kind') == self.A.KINDS['LEVC'] and
                     b['hash'] == self.A.fnv('outer'))
        seeds = {}
        for s in range(500):
            pick = self.A.levelled_pick(self.lists, outer, 1, self.A.rng_seed(21, s))[0]
            seeds.setdefault('none' if pick == self.A.PICK_NONE else 'creature', (s, pick))
            if len(seeds) == 2:
                break

        def model(pick):
            return re.search(r'"model" "([^"]+)"', self.bases[pick]['text']).group(1)

        def number(text, pattern):
            m = re.search(pattern, text)
            return int(m.group(1)) if m else -1                                 # -1: an engine without the field
        rat, crab = 'progs/c_rat.mdl', 'progs/c_crab.mdl'
        for kind, (seed, pick21) in sorted(seeds.items()):
            out = self.run_check('seam', seed)
            self.assertIn('seam passed', out)
            lines = out.splitlines()
            places, tables = {}, {}
            for i, line in enumerate(lines):
                m = re.match(r'^seam ([a-z ]+):((?: \d+=\S+)*)$', line)
                if m:
                    places[m.group(1)] = dict(w.split('=') for w in m.group(2).split())
                    tables[m.group(1)] = lines[i + 1]
            again = {k: number(t, r'empty points rolled again (\d+)') for k, t in tables.items()}
            carried = {k: number(t, r'(\d+) empty points kept across a level change') for k, t in tables.items()}
            town = {'11': rat, '12': rat, '14': crab}
            if kind == 'creature':
                town['21'] = model(pick21)
            self.assertEqual(places['town'], town, (kind, out))                # the core and, beside it, 21
            self.assertIn("2 points in 1 cells on a town map's ground", tables['town'])
            self.assertEqual(places['window'], town, kind)                     # out of the town: the same, once
            self.assertIn("3 points in 2 cells on a window frame's ground", tables['window'])
            self.assertEqual(again['window'], 0, kind)                         # no empty point rolled again
            self.assertEqual(carried['window'], 2 if kind == 'none' else 1)   # 22 (and 21) kept empty
            self.assertEqual(places['south left'], town)                       # the west frame holds their ground
            self.assertIn('3 actors kept on another frame', tables['south left'])
            self.assertEqual(places['south again'], town)                      # joined again: nothing twice
            self.assertIn("5 points in 3 cells on a window frame's ground", tables['south again'])
            self.assertEqual(places['both left'], {k: v for k, v in town.items() if k == '21'})
            self.assertEqual(places['joined again'], town)
            self.assertIn('seam load: as at the save', out)
            self.assertEqual(places['after a load'], town)
            self.assertEqual(again['after a load'], 0)                         # the load rolls no empty point
            self.assertEqual(places['town again'], town)
            self.assertEqual(places['window again'], town)
            self.assertEqual(again['window again'], 0)
            self.assertEqual(carried['window again'], 3 * carried['window'])   # kept at each of the 3 level changes
            # a leave unloads the cell: its empty points roll again at its next join (22, and 21 while empty)
            self.assertEqual(again['east again'], 1 + (kind == 'none'))
            east = places['east again']
            self.assertEqual({k: v for k, v in east.items() if k != '21'}, {k: v for k, v in town.items() if k != '21'})
            if kind == 'creature':
                self.assertEqual(east.get('21'), town['21'])                   # a creature is kept
            else:
                self.assertIn(east.get('21', rat), (rat, crab))
            # a room unloads the open world: on the way out they roll again
            self.assertEqual(again['window after a room'],
                             again['east again'] + 1 + (kind == 'none' and '21' not in east))
            self.assertNotIn('no town seam hooks', out)
        src = (SRC / 'aw_debug.c').read_text(encoding='latin-1')
        for hook in ('aw_actors_cell_map=AW_CellMap', 'aw_actors_slot_ground=seam_slot_ground',
                     'aw_actors_held_ground=seam_held_ground', 'aw_actors_frame_ground=seam_frame_ground'):
            self.assertIn(hook, src)                                            # the engine sets the hooks

    def run_places(self, mode):
        """The check's MODE on the frame beside Seyda Neen, cell -4 -9 (its centre -7168 -17408 on the island): the town's
        references at their own points there (the town map's place, plus the town's origin -2816 -17920, less the
        frame's). Its output and its lines of places, none of them wrong."""
        tmp = Path(self.tmp.name)
        text = '{\n"classname" "worldspawn"\n}\n'
        for ref, x, y in ((363395, -4400, 500), (363396, -4200, 300), (363397, -4100, 100), (363399, -4000, 0)):
            text += ('{\n"classname" "aw_creature"\n"model" "progs/a_near.mdl"\n"origin" "%d %d 0"\n"aw_ref" "%d"\n}\n'
                     % (x - 2816 + 7168, y - 17920 + 17408, ref))
        body = text.encode('latin1')
        (tmp / 'vf0690.chim').write_bytes(b'CHIM' + struct.pack('<ii', 12, len(body)) + body)
        result = subprocess.run([str(self.exe), mode, str(tmp / 'chim-actors.cca'), str(tmp / 'vf0690.chim'), '0'],
                                capture_output=True, text=True, cwd=tmp)
        out = result.stdout
        places = [line for line in out.splitlines() if line.startswith('town places: ') and ', wanted ' in line]
        self.assertEqual([line for line in places if line.endswith(' WRONG')], [])
        self.assertEqual(result.returncode, 0, out + result.stderr)
        return out, places

    def test_an_earlier_saves_places_on_a_town_map_are_put_right(self):
        """OUTDOOR-CREATURES-REGRESSION-66 (v0.0.79): an earlier version's save made on a town's map holds its actors' places
        in that map's own units, and a save does not say which version wrote it. Read as the island's they put every
        resident of Seyda Neen 18,140 units away, out of the town. A stored place is put right when only the town's
        reading puts the actor within 4,096 units of its own point (a follower: of the player), in the town and in the
        wild beside it; an island's place, one neither reading fits and a script's creature stay as stored, and a place
        play wrote is not judged. Balmora's map is centred on a cell: that version kept the island's places there, and none
        is moved, its resident 500001 led 4,096 or 4,097 units to the north-east of its own point alike (read as the map's
        numbers too, the second came back 5,971 units off). With the repair of the places alone this test fails
        (tests/aga_actors_test.c old_places)."""
        out, places = self.run_places('oldplaces')
        self.assertIn('old places passed', out)
        self.assertEqual(len(places), 48)
        for line in ('town places: old save: ref 363399 at -3900 40, wanted -3900 40',
                     'town places: old save, Balmora: ref 500002 at 3620 2572, wanted 3620 2572',
                     'town places: old save, Balmora, led away 1: ref 500001 at 3522 2127, wanted 3522 2127',
                     'town places: old save, Balmora, led away 2: ref 500001 at 3523 2128, wanted 3523 2128',
                     'town places: old save, Balmora, led away 3: ref 500001 at 5130 3092, wanted 5130 3092'):
            self.assertIn(line, out.splitlines())
        # what each load put right, in order: Seyda Neen 5, its second save none, Balmora none, the creature met only after
        # it 1, Vivec 2, its one quarter 1 (the wild's 3 as their cell joins: no line of their own)
        said = [int(line.split()[1]) for line in out.splitlines()
                if line.startswith('actors: ') and line.endswith(", in a town map's own units, put right")]
        self.assertEqual(said, [5, 1, 2, 1])
        # "chim actors": after the old save, after its second save (no second correction), and at the end
        counts = [int(line.split()[2]) for line in out.splitlines()
                  if line.endswith("places of an earlier version's save put right (kept in a town map's own units)")]
        self.assertEqual(counts, [5, 5, 11])

    def test_a_town_map_centred_on_a_cell_has_an_origin_cell(self):
        """OUTDOOR-CREATURES-REGRESSION-66 (v0.0.79): an earlier version kept the island's places on a map that has an
        origin cell, and a town map's own numbers on one that has none. The engine gives a map an origin cell by its whole
        frame (chim_chunks.c WindowFits); what is left to judge an old place by is the town's origin in the world's directory
        (aw_actors.c CellCentred: a cell's centre on both axes). For the frame the builder makes of every town in
        config/towns.json the two say the same. A town for which they do not fails here: its old places would be read the
        wrong way."""
        import json
        import town_config
        from chim.world import DEFAULT_SETTINGS
        cell, grain = 2048, DEFAULT_SETTINGS['grain']
        chunks = (SRC / 'chim/chim_chunks.c').read_text(encoding='latin-1')
        self.assertIn("""	return f->grain > 0 && !(CHIM_CELL_UNITS % f->grain) && f->nx == f->ny && f->nx * f->grain > CHIM_CELL_UNITS &&
		f->centre[0] == f->cx * 4.0f * CHIM_CELL_UNITS + 2.0f * CHIM_CELL_UNITS &&
		f->centre[1] == f->cy * 4.0f * CHIM_CELL_UNITS + 2.0f * CHIM_CELL_UNITS;""", chunks)
        has = {}
        for row in town_config.load_registry()['towns']:
            s = json.loads((ROOT / 'config' / row['config']).read_text(encoding='utf-8'))
            (x0, y0), (x1, y1) = town_config.frame_ground_bounds(s)
            fits = (cell % grain == 0 and x1 - x0 == y1 - y0 and x1 - x0 > cell
                    and all(s['centre'][k] == s['source_cell'][k] * 4 * cell + 2 * cell for k in (0, 1)))
            has[row['id']] = all((s['centre'][k] * s['scale'] - cell / 2) % cell == 0 for k in (0, 1))
            self.assertEqual(has[row['id']], fits, row['id'])
        self.assertEqual([has[k] for k in ('seyda', 'balmora', 'vivec_city', 'vivec_foreign')], [False, True, False, False])

    def test_this_versions_places_are_never_read_as_an_earlier_saves(self):
        """OUTDOOR-CREATURES-REGRESSION-66 (v0.0.79): what an earlier version stored on a town's map is put right at a load,
        and the places this engine wrote must not be taken for it. Seyda Neen's 363396, moved by a script to -4190 310 of
        the island, 14 units from its own point's numbers on the town's map, would come back 18,140 units off. Here it,
        Balmora's resident 500001, lured from 10 20 to 5130 3092 of the town's map (10 20 of the island), and one alive at
        the save without a row stay where they were through three saves and loads, 4,096 and 4,097 units from the own point
        alike; an earlier save's creatures that nobody
        has met wait beside them through two saves and are put right when they are met; a resident a script moved near the
        island's zero and a creature a script made hold; and a save that an earlier engine loaded and wrote again in
        between comes back with every place and facing as it was. What that engine wrote on a town's map in between, and an
        old place whose mark it took off, stay as stored, counted, until "dbg oldplaces next" has one load judge them;
        Balmora's without a mark stays even then (tests/aga_actors_test.c new_places). With every row of a save judged at
        its load this test fails."""
        import re
        out, places = self.run_places('newplaces')
        self.assertIn('new places passed', out)
        self.assertIn('town places: new save: ref 500001 at 5130 3092, wanted 5130 3092', places)
        self.assertIn('town places: 4097 units from its point: ref 500001 at 4107 20, wanted 4107 20', places)
        # "dbg oldplaces" along the way: (put right, waiting for their actors, without a mark), and the request's own words
        put = [int(line.split()[2]) for line in out.splitlines() if line.endswith("(kept in a town map's own units)")]
        rows = re.findall(r"^chim actors: (\d+) places of an earlier version's save wait for their actors; (\d+) without a mark, "
                          r'written by an earlier version after this one, stay as stored(.*)$', out, re.M)
        self.assertEqual([(n, int(wait), int(bare)) for n, (wait, bare, _) in zip(put, rows)],
                         [(0, 0, 0), (0, 2, 0), (2, 0, 0), (2, 1, 1), (3, 1, 3), (4, 0, 1), (4, 0, 1), (4, 1, 0), (5, 0, 0),
                          (5, 0, 0)])
        self.assertEqual([said for _, _, said in rows if said],
                         ['; the next load judges those of its save too (dbg oldplaces cancel)'] * 2)
        self.assertIn('Usage: dbg oldplaces [next / cancel]', out.splitlines())
        # the request says what it can do wrong, once: at each of the two requests
        self.assertEqual(out.count('chim actors: that can also move a creature a script has put somewhere: load a copy of '
                                   'the save'), 2)

    def test_the_mark_of_a_place_in_its_facing(self):
        """OUTDOOR-CREATURES-REGRESSION-66 (v0.0.79, aw_placemark.h): a moved actor's facing in the save says whose place it
        is: 360 up to below 720 the island's, -360 up to below 0 an earlier save's still to be judged, 0 up to below 360
        unsaid. At the edges of each band in the list's rows (359.99997 and 360 make 720 in a float: 719.99994 is written),
        both ways, the same bytes from the second save on, and none for a room's place. A facing of 721, -721, no number or
        infinite is refused with either mark as without one, and both marks at once are, the row left as it was. The
        change entries' side: tests/test_save_changes.py."""
        out = self.run_check('placemarks')
        self.assertIn('place marks passed', out)
        self.assertEqual(out.count('place mark: '), 20)
        self.assertIn('place marks: 42 refused, 6 written', out.splitlines())

    def test_places_hold_between_a_town_and_the_wild_beside_it(self):
        """OUTDOOR-CREATURES-REGRESSION-66 (v0.0.79): a place on a town's map (Seyda Neen, Vivec: an origin that is no
        cell's centre, and no window) went into the world change list in the town map's own units and was read as an
        island place by the next map: around Seyda Neen 75 creatures were alive, on the frame beside it three, the others
        let go at once as out of the window. The towns' real origins, one creature of that session with its real numbers
        (reference 363395: -4429 555 of the town's map, -7245 -17365 on the island, -77 43 of the frame), a killed one, a
        fighter, a calm one without a row, a follower and a script's creature (tests/aga_actors_test.c town_places): each
        keeps its place on the island within a unit from the town into the wild and back, in the same town again, into
        another town and back, through a save and a load; a room's place and a script's island place are read as they are.
        The state print ("chim actors hash") works on a town's map and gives the same lines on both sides of the edge, and
        "chim actors list" names the island's cell there. The engine before: this test fails (the check counts the wrong
        places and aborts)."""
        out, places = self.run_places('townplaces')
        self.assertIn('town places passed', out)
        self.assertGreaterEqual(len(places), 50)
        self.assertIn('town places: town: ref 363395 at -4429 555, wanted -4429 555', places)
        self.assertIn('town places: the list: ref 363395 at -7245 -17365, wanted -7245 -17365', places)
        self.assertIn('town places: wild: ref 363395 at -77 43, wanted -77 43', places)

        def hashed(label):
            return [line[len('hash %s ' % label):] for line in out.splitlines() if line.startswith('hash %s ' % label)]
        # the town's map and the frame: the same actors, places (a 32-unit grid of the island), states and number
        self.assertEqual(hashed('town'), hashed('wild'))
        self.assertIn('actor ref 363395 at -226 -543 -1 state 0 health -1', hashed('town'))
        self.assertIn('actor ref 363397 at -219 -556 0 state 1 health 25', hashed('town'))
        self.assertTrue(hashed('town')[-1].endswith('player cell -4 -9)'), hashed('town'))
        self.assertIn('hash room: no player or no CHIM region frame', out.splitlines())
        # the list: the island's cell on a town's map; outside where the map has no ground; a room as before
        plain, ground = out.split('list with the ground\'s hook')
        fish = 'ref 363395 cell -4 -9%s at -4429 555 -20'
        self.assertIn(fish % '', plain)
        self.assertIn(fish % ' (outside)', ground)
        self.assertIn('ref 363397 cell -4 -9 at -4180 130 0 FIGHTING', ground)
        self.assertIn('ref 700001 cell 0 0 (outside) at 1 2 3', out)
        # the engine gives the town maps' origins to the actors
        self.assertIn('aw_town_frame=AW_TownFrame;', (SRC / 'aw_debug.c').read_text(encoding='latin-1'))

    def test_an_arrival_reads_only_the_worldspawn_for_the_room_number(self):
        """CHIM-CROSSING-SLUGGISH-43 (v0.0.72): the first frame after an arrival in a town map applies the change list to
        the map's own residents, two room-number lookups for every moved row, and each lookup read the whole map text
        (Seyda Neen's town map: 231,449 bytes without the key), so 15 to 17 rows made the long frame of every crossing
        into the town (654 ms in the maintainer's v0.0.67 game, the music stopped 512 ms). Sixteen residents with moved
        rows arrive on a town map whose text runs into a page the check may not read: every row is applied, 32 lookups
        are counted, and none reads past the worldspawn; a room's number is still read (77, 763), a key outside the
        worldspawn still counts for nothing, with either method. The method before reads into that page: this test fails
        there (the check dies)."""
        import re
        out = self.run_check('arrivalroom')
        self.assertIn('arrival room lookups passed', out)
        m = re.search(r"actors: the save's changes applied to (\d+) of the scene's actors in [\d.]+ ms "
                      r"\(room lookups (\d+), [\d.]+ ms; roomlookup 1\)", out)
        self.assertTrue(m, out)
        self.assertEqual((int(m.group(1)), int(m.group(2))), (16, 32))
        self.assertIn('roomlookup 0 (the whole map text searched for the room number, the method before v0.0.72)', out)

    def test_levelled_roll_is_deterministic_and_kept(self):
        def picks(seed):
            out = [l.split() for l in self.run_check('roll', seed).splitlines() if l.startswith('pick pass ')]
            return {(int(l[2]), int(l[4])): l[5] for l in out}
        first, again, other = picks(7), picks(7), picks(8)
        self.assertEqual(first, again)                                     # the same seed: the same picks
        self.assertTrue(first)
        for (p, ref), model in first.items():
            if p == 0:
                self.assertEqual(first.get((1, ref)), model)               # a later join keeps the creature
        # every creature of the first join is there again; a point that gave nothing may give one at the later join
        # (it rolls again, as the original's: LEVELLED-NOTHING-NEVER-ROLLED-AGAIN-71)
        self.assertLessEqual({r for p, r in first if p == 0}, {r for p, r in first if p == 1})
        self.assertTrue(other)
        # the engine's picks are the builder's roll (tools/chim/actors.py levelled_pick) for that key and seed, at the
        # player's level (1 here); a pick of nothing spawns nothing
        import re
        for seed, got in ((7, first), (8, other)):
            want = {}
            for r in self.records:
                b = self.bases[r['base']]
                if 'list' not in b:
                    continue
                pick, _ = self.A.levelled_pick(self.lists, b['list'], 1, self.A.rng_seed(r['key'], seed))
                if pick >= 0:
                    m = re.search(r'"model" "([^"]+)"', self.bases[pick]['text'])
                    if m:
                        want[r['key']] = m.group(1)
            self.assertEqual({ref: model for (p, ref), model in got.items() if p == 0}, want, seed)


if __name__ == '__main__':
    unittest.main()
