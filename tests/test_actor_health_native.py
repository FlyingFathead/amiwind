# SPDX-License-Identifier: GPL-3.0-only
"""The one reading of an actor's health and death (engine aw_actorhealth.c, ACTOR-HEALTH-STATES-74), natively.

An NPC's or creature's health, magicka, fatigue and death are its live record's (aw_actorstate.c), worked on in a fight
through its fight sheet; the entity's own health field is the player's. The module answers for every kind of entity
(aw_actorhealth.h): the player by his entity and character sheet; a placed actor by its sheet while it fights, else its
record (alive and unhurt with no record, its values made from its base when asked); a body placed dead; an actor without
a reference alive with no values out of a fight. The fixture (tests/aga_actorhealth_test.c) runs it on the real records
over a table the builder's own writer made (tests/test_actorstate.py build), with the resident in the fault's shape: its
record at 63 of 80, its entity's health field 0. It also counts the table's reads, hits and searches and times a read
against the script host's old lookup on a pool of 1,024 records (a host build with the sanitizers: the ratio, not the
Amiga's time). Against the engine before v0.0.74 it does not build: the module did not exist, and each reader asked the
fight slot, the entity's health field or its deadflag on its own (tests/test_actor_health_guard.py). The script host's
actor opcode is cut out of the engine around it (host_actor_slice): a script's read of a fighter writes nothing, which
the opcode before the fight sheet's rules (the module's first form, without AW_ActorSheetView) fails. OnDeath through the
same opcode across a death now, a cell's reload, a save's load of the same and of other game data and a joining cell
(MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76): a saved death's body laid down again reads no second 1, keeps its record dead and
its dead count, and reports no new death; the engine before the fix (e6c7e1d3e5, the behaviour since e249b9e1b7) reads 1
again after a load of other game data and at a later joining cell."""
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'


HOST_ACTOR = ('static aw_fighter_t *fighter_of(edict_t *e){',
              'static void from_fighter(aw_actor_t *a,const aw_fighter_t *f){',
              'static void to_fighter(const aw_actor_t *a,aw_fighter_t *f){',
              'static aw_mwcell_t host_actor(int instance,int target,int verb,int stat,aw_mwcell_t value){',
              # MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68: the Hello a spawn and a loaded save take from the record
              'static eval_t *field_of(edict_t *e,int which){',
              'static int record_hello(edict_t *e){',
              'static int spawn_hello(edict_t *e){',
              'static void loaded_hello(edict_t *e){')


def host_actor_slice():
    """The script host's actor opcode and the sheet copies it calls, cut out of the engine (aw_mwhost.c) as they are."""
    text = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
    parts = []
    for head in HOST_ACTOR:
        start = text.index(head)
        depth, at = 0, start + len(head) - 1
        while True:
            depth += {'{': 1, '}': -1}.get(text[at], 0)
            at += 1
            if not depth:
                break
        parts.append(text[start:at])
    return '\n'.join(parts) + '\n'


def vitals(health, of, magicka, mof, fatigue, fof, dead, source, alive, hurt, is_actor=1):
    """The fixture's vitals line after its label."""
    return ('vitals %d source %d health %s of %s magicka %s of %s fatigue %s of %s dead %d | isdead %d alive %d hurt %d '
            'health %s' % (is_actor, source, health, of, magicka, mof, fatigue, fof, dead, dead, alive, hurt, health))


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class ActorHealthNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import struct
        import test_actorstate as ta
        from test_aga_native_source import NativeSourceTests
        # DAGOTH-UR-HEALTH-RULE-TEST-75: a creature with the id the rule names, 300 health, and one with another id
        npdt = struct.pack('<24i', 1, 60, 200, 60, 190, 60, 180, 60, 60, 60, 300, 5000, 900, *([0] * 11))
        _, raw, _ = ta.build(extra=b''.join(
            ta.record('CREA', ta.sub('NAME', name), ta.sub('NPDT', npdt), ta.sub('FLAG', struct.pack('<I', 0x48)),
                      ta.aidt(0, 90, 0, 0)) for name in ('dagoth_ur_1', 'other_ur')))
        with tempfile.TemporaryDirectory(prefix='aw-actorhealth-') as tmp:
            tmp = Path(tmp)
            (tmp / 'a.awm').write_bytes(raw)
            (tmp / 'host_actor_slice.c').write_text(host_actor_slice(), encoding='utf-8')
            out = tmp / 'out.txt'
            case = cls('test_the_resident_reads_its_record')
            NativeSourceTests.compile_run(
                case, 'aga_actorhealth_test.c', [SRC / 'aw_actorhealth.c', SRC / 'aw_actorstate.c'],
                cflags=['-Wall', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I' + str(tmp)],
                arguments=[str(out), str(tmp / 'a.awm')])
            cls.out = out.read_text(encoding='ascii').splitlines()

    def line(self, head, word=''):
        """The rest of the line labelled HEAD whose rest starts with WORD (a label may begin another's)."""
        start = head + ' ' + word
        return next((l[len(head) + 1:] for l in self.out if l.startswith(start)), '(no line %s)' % start)

    def vitals_of(self, head):
        return self.line(head, 'vitals ')

    def counts(self, head):
        return dict((k, int(v)) for k, v in re.findall(r'(\w+) (\d+)', self.line(head, 'reads ')))

    def test_the_resident_reads_its_record(self):
        # EVERY-RESIDENT-SAVED-AS-HURT-74, NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: a resident at 63 of 80 whose entity's
        # health field is 0 (world.qc aw_npc) reads 63 of 80, alive and hurt, from its record
        self.assertIn('done', self.out)
        self.assertEqual(self.vitals_of('resident'), vitals(63, 80, 20, 20, 100, 100, 0, 2, 1, 1))

    def test_the_player_reads_his_entity_and_sheet(self):
        self.assertEqual(self.vitals_of('player'), vitals(50, 90, 30, 40, 150, 200, 0, 1, 1, 1))
        self.assertEqual(self.vitals_of('player-dead'), vitals(0, 90, 30, 40, 150, 200, 1, 1, 0, 1))

    def test_an_untouched_actor_is_alive_and_unhurt_and_no_read_makes_its_record(self):
        # no record: unchanged since the game data (a changed one is never dropped); its values make it from its base
        self.assertEqual(self.line('fresh before'), '0 isdead 0 hurt 0 after 0')
        self.assertEqual(self.vitals_of('fresh'), vitals(50, 50, 20, 20, 100, 100, 0, 2, 1, 0))
        self.assertEqual(self.line('fresh made'), '1')
        # that read made it, and is counted as one (dbg actorstate counts)
        self.assertEqual(self.line('made by'), 'a read 1 by a fight 0')

    def test_a_placed_body_a_role_and_another_entity(self):
        self.assertEqual(self.vitals_of('body'), vitals(0, 0, 0, 0, 0, 0, 1, 0, 0, 0))
        self.assertEqual(self.vitals_of('role'), vitals(0, 0, 0, 0, 0, 0, 0, 0, 1, 0))   # no reference: alive, no values
        self.assertEqual(self.vitals_of('thing'), vitals(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, is_actor=0))

    def test_a_fight_reads_its_sheet_and_after_it_the_record(self):
        self.assertEqual(self.vitals_of('resident-fighting'), vitals(20, 80, 7, 20, 100, 180, 0, 3, 1, 1))
        self.assertEqual(self.vitals_of('resident-fallen'), vitals(0, 80, 7, 20, 100, 180, 1, 3, 0, 1))
        self.assertEqual(self.vitals_of('resident-released'), vitals(63, 80, 20, 20, 100, 100, 0, 2, 1, 1))

    def test_the_records_death(self):
        # marked dead (a script's kill, a body whose slot went: no fight left); under 1 health out of a fight (the
        # original's isDead); while it fights the sheet holds the newer health
        self.assertEqual(self.vitals_of('resident-killed'), vitals(0, 80, 20, 20, 100, 100, 1, 2, 0, 1))
        self.assertEqual(self.vitals_of('fresh-under1'), vitals(0, 50, 20, 20, 100, 100, 1, 2, 0, 1))
        self.assertEqual(self.vitals_of('fresh-under1-fighting'), vitals(12, 50, 0, 20, 0, 0, 0, 3, 1, 1))

    def test_fighters_without_a_record(self):
        self.assertEqual(self.vitals_of('role-fighting'), vitals(33, 40, 0, 0, 0, 0, 0, 3, 1, 1))
        self.assertEqual(self.vitals_of('creature-fighting'), vitals(4, 8, 0, 0, 0, 0, 0, 3, 1, 1))

    def test_no_actor_table(self):
        self.assertEqual(self.vitals_of('notable player'), vitals(50, 90, 30, 40, 150, 200, 0, 1, 1, 1))
        self.assertEqual(self.vitals_of('notable resident'), vitals(0, 0, 0, 0, 0, 0, 0, 0, 1, 0))
        self.assertEqual(self.counts('notable'), {'reads': 5, 'hits': 0, 'searches': 0, 'made': 0, 'notable': 5})

    def test_the_table_searches_once_per_entity_and_record(self):
        before, resident = self.counts('before'), self.counts('resident x1000')
        none, made, reused = self.counts('none x1000'), self.counts('none after a record made'), self.counts('reused')
        self.assertEqual((resident['reads'] - before['reads'], resident['hits'] - before['hits'],
                          resident['searches'] - before['searches']), (1000, 1000, 0))
        # a body placed dead reads no record; an actor without one: one search, then hits until the pool makes one
        self.assertEqual((none['reads'] - resident['reads'], none['searches'] - resident['searches']), (1000, 1))
        self.assertEqual((made['searches'] - none['searches'], made['hits'] - none['hits']), (1, 999))
        self.assertEqual(self.line('generation moved'), '1')
        # the entity given to another actor: searched again, and that actor's record found (dead)
        self.assertEqual((reused['searches'] - made['searches'], self.line('reused isdead')), (1, '1'))
        # the pool emptied: the stale index refused, the record made again from its base
        self.assertEqual(self.vitals_of('dropped'), vitals(50, 50, 20, 20, 100, 100, 0, 2, 1, 0))

    def test_a_scripts_read_in_a_fight_writes_nothing(self):
        # THE OBSERVER EFFECT: before v0.0.74 the script host's actor opcode (aw_mwhost.c host_actor) wrote the fight's
        # sheet into the record before every read, and a fallen sheet killed the record, so a script's GetHealth during a
        # fight was a sync of its own and a look at the record hid what the frame's sync had missed. A read now answers
        # the sheet's newer values over a copy of the record and leaves the record byte for byte as it was.
        expected = {
            'observer read': 'health 50.0 magicka 33.0 fatigue 120.0 ratio 0.532 dead 0 | record same 1 health 63.0 '
                             'magicka 40.0 fatigue 150.0',
            'observer fallen': 'dead 1 health 0.0 | record same 1 dead 0 health 63.0',
            # a change still takes the fight's values onto the record, makes the change, and gives it back to the sheet
            'observer set': 'health record 70.0 of 70.0 sheet 70.0 of 70.0 magicka record 33.0 fatigue record 120.0',
            # a read of an actor with no record makes it from its base (as the original's GetHealth does), counted
            'observer unmade': 'had 0 health 50.0 made 1 reads-made 1',
            'observer calls': '9 misses 0'}
        for head, line in expected.items():
            with self.subTest(head):
                self.assertEqual(self.line(head), line)

    PLACED = 'health 300 of 300 magicka 5000 of 5000 fatigue 900 of 900 strength 200 willpower 190 speed 180 dead 0'

    def test_seven_ash_vampires_dead_leave_dagoth_ur_his_300_health(self):
        # DAGOTH-UR-HEALTH-RULE-TEST-75: the original's ashvampire script takes 50 health from him at each death. Six
        # deaths would leave a player who never met him a Dagoth Ur with none
        self.assertEqual(self.line('far rows'), '1 1')
        self.assertEqual(self.line('far ur placed'), self.PLACED)
        self.assertEqual(self.vitals_of('far ur met'), vitals(300, 300, 5000, 5000, 900, 900, 0, 2, 1, 0))
        self.assertIn('health 300 of 300 magicka 5000 of 5000 fatigue 900 of 900 ', self.line('far ur after-seven'))

    def test_the_same_deaths_lower_his_strength_willpower_and_speed_as_in_openmw(self):
        # OpenMW's exception is in OpModDynamic alone (health, magicka, fatigue); its OpModAttribute changes an actor
        # who is not loaded. Up to v0.0.75-dev12 the engine dropped every stat's change on him
        self.assertTrue(self.line('far ur after-seven').endswith('strength 165 willpower 155 speed 145 dead 0'))

    def test_a_change_while_he_is_loaded_lands_whole(self):
        self.assertEqual(self.line('far ur loaded-one-more'),
                         'health 250 of 250 magicka 4750 of 4750 fatigue 850 of 850 strength 160 willpower 150 '
                         'speed 140 dead 0')
        # a health SET from afar is no part of the exception (OpenMW OpSetDynamic)
        self.assertIn('health 120 of 120 ', self.line('far ur set'))

    def test_the_rule_is_his_alone(self):
        # the control: the same seven deaths on an actor of another id, who is not loaded either, land on every stat, so
        # the test above fails as soon as the rule is gone
        self.assertEqual(self.line('far other placed'), self.PLACED)
        self.assertIn(' of 0 magicka 3250 of 3250 fatigue 550 of 550 strength 165 willpower 155 speed 145 ',
                      self.line('far other after-seven'))

    def test_a_save_and_its_load_keep_health_and_death(self):
        # G: through the engine's own writer and reader of the actor records (aw_mwhost.c actor_records_export and
        # script_import): a resident hurt to 63 of 80, one killed by the record's own kill, one never touched; each read
        # on its entity (health field 0) through the one reading
        expected = {
            'save before': 'hurt dead 0 hurt 1 health 63 | killed dead 1 health 0 | untouched dead 0 hurt 0 made 0',
            # the new game the load starts from: no record, every resident alive and whole (the table's 50)
            'save new-game': 'hurt dead 0 hurt 0 health 50 | killed dead 0 health 50 | untouched dead 0 hurt 0 made 0',
            'save written': '1 records 1 counts 1 | read 1 1',
            # after the load: the hurt one hurt, the killed one dead, the untouched one alive with no record made
            'save loaded': 'hurt dead 0 hurt 1 health 63 | killed dead 1 health 0 | untouched dead 0 hurt 0 made 0',
            'save records': 'hurt 63 of 80 magicka 12 fatigue 90 changed 1 | killed 0 dead 1 died 1'}
        for head, line in expected.items():
            with self.subTest(head):
                self.assertEqual(self.line(head), line)

    def test_a_fighters_sheet_takes_its_records_modified_stats(self):
        # MAGIC-STAT-EFFECTS-IN-RULES-72: OpenMW's combat reads getModified (combat.cpp getHitChance 343-344, the
        # strength's damage 474/499, creaturestats.cpp getEvasion 329-330). A Fortify Strength 50, a Drain Agility 20, a
        # Drain Speed 60 (past the base: 0) and a Fortify Long Blade 25 on the record; before v0.0.76 the sheet kept the
        # base it was loaded with (40, 40, 40, 30). A creature's sheet keeps its own skills.
        self.assertEqual(self.line('sheet npc'), 'strength 90 agility 20 speed 0 longblade 55 luck 40')
        self.assertEqual(self.line('sheet creature'), 'strength 90 longblade 60')

    def test_a_scripts_hello_reaches_the_loaded_actors_greeting(self):
        # MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68 (OpenMW 0.53 actors.cpp updateGreetingState 527-528 reads the Hello each
        # time): SetHello 30 three times (CharGenClassNPC sets it every frame) changes the greeting distance once, on the
        # actor's own entity; ModHello -10 gives 20; SetHello 0 gives 0 (no greeting); a Fight change none; an actor not
        # loaded only its record. Before v0.0.76 the script host passed nothing on: 0 changes.
        expected = {'hello set': '30 sets 1 last 30 on-it 1', 'hello mod': '20 sets 2 last 20',
                    'hello zero': '0 sets 3 last 0', 'hello fight': 'sets 3', 'hello unloaded': '50 sets 0'}
        for head, line in expected.items():
            with self.subTest(head):
                self.assertEqual(self.line(head), line)

    def test_ondeath_once_after_a_load_or_a_cell_reload(self):
        # MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76: Dagoth Gares' script (CorprusOnPC) gives Corprus, a message box and a
        # journal entry on OnDeath 1, with no guard of its own. Killed and his OnDeath read, then the save loaded on a
        # build of other game data: his record and the dead counts were left out, the change list laid his body down
        # again, and since e249b9e1b7 (v0.0.74-dev8: the body's slot stores its fallen sheet on the record, aw_combat.c
        # actor_died) that store was the record's kill: OnDeath 1 again, the death reported again (the soul trap, an
        # essential character's box, the event line). The original's rule (OpenMW 0.51): the mark is set only when a
        # death happens, saved with the actor, read once. Against the engine before the fix (AMIWIND_RUNTIME_SOURCE,
        # e6c7e1d3e5) the lines other-build, join, join-again and kept-laid fail; the rest are its controls.
        expected = {
            # a death now: OnDeath 1 once, counted once, reported once
            'ondeath now': 'first 1 second 0 dead 1 count 1 reports 1 1',
            # his cell loaded again in the same game: no second 1
            'ondeath reload': 'read 0 dead 1 count 1 reports 1 1',
            'ondeath before-save': 'npc 2 creature 1 reports 3 3',
            # a save and its load of the same game data: the read mark stays read, an unread one reads 1 once
            'ondeath same-build': 'gares 0 dead 1 | unread first 1 second 0 dead 1 | npc 2 creature 1 reports 3 3',
            'ondeath left-out': 'records 0 0 0 npc 0 creature 0',
            # the save loaded on another build: the bodies laid down again are dead as saved, no mark, no report, and
            # each counted again as the laying did before
            'ondeath other-build': 'gares mark 0 first 0 second 0 dead 1 | creature 0 dead 1 | npc 1 creature 1 '
                                   'reports 3 3',
            # a cell that joins later, and again: the dead counts back at the save's (npc 2, creature 1)
            'ondeath join': 'read 0 dead 1 | npc 2 creature 1 reports 3 3',
            'ondeath join-again': 'read 0 dead 1 | npc 2 creature 1 reports 3 3',
            # saved again and loaded: the records keep the deaths (dead, no mark) and the counts
            'ondeath kept': 'gares dead 1 died 0 | joined dead 1 died 0 | creature dead 1 died 0 | npc 2 creature 1',
            'ondeath kept-laid': 'gares 0 joined 0 creature 0 | npc 2 creature 1 reports 3 3'}
        for head, line in expected.items():
            with self.subTest(head):
                self.assertEqual(self.line(head), line)

    def test_a_scripts_flee_is_the_one_the_fight_weighs(self):
        # MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68 (OpenMW 0.53 aicombataction.cpp vanillaRateFlee 463: the actor's Flee now):
        # the fight's start and a SetFlee or ModFlee during it put the record's Flee on the sheet; the game data's 30
        # stayed there before v0.0.76 ('sheet 30' in all three)
        expected = {'flee start': 'load 1 sheet 100', 'flee set': 'record 100 sheet 100',
                    'flee mod': 'record 50 sheet 50'}
        for head, line in expected.items():
            with self.subTest(head):
                self.assertEqual(self.line(head), line)

    def test_a_saves_hello_reaches_the_actor_it_loads(self):
        # MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68: the record keeps a script's Hello over a save (ACTOR-HELLO-CLAMPED-61,
        # tests/test_actor_hello.py); a place spawned while the save loads takes none yet (the pool holds the game
        # before it), each loaded actor takes its own once the records are in (aw_save.c AW_SaveSpawn ->
        # aw_mwhost.c loaded_hello), a spawn outside a load at once; an untouched record and the player none (the
        # game data's distance). Before v0.0.76 none of these was there.
        expected = {'hello spawn loading': '-1', 'hello spawned': '30', 'hello loaded': 'sets 1 last 30 on-it 1',
                    'hello untouched': '-1 sets 0', 'hello player': '-1'}
        for head, line in expected.items():
            with self.subTest(head):
                self.assertEqual(self.line(head), line)

    def test_the_engine_calls_the_hello_hooks(self):
        # the three calls the fixture above cannot make: the script host hands its two functions on at start
        # (AW_MwscriptInit), a placement's spawn asks the live one (aw_glut.c AW_GlutPrep), and a save's spawn hands
        # each actor to the loaded one once its records are in (aw_save.c AW_SaveSpawn)
        calls = {'aw_mwhost.c': 'aw_glut_live_hello=spawn_hello;aw_save_actor_loaded=loaded_hello;',
                 'aw_glut.c': 'if(aw_glut_live_hello && (live=aw_glut_live_hello(e))>=0)AW_GlutHelloSet(e,live);',
                 'aw_save.c': 'if(loading && aw_save_actor_loaded)aw_save_actor_loaded(e);'}
        for name, call in calls.items():
            with self.subTest(name):
                self.assertIn(call, (SRC / name).read_text(encoding='utf-8', errors='replace'))

    def test_the_cost_against_the_old_lookup(self):
        cost = re.fullmatch(r'records (\d+) searches (\d+) hits (\d+) of (\d+) \| old (\d+) ns new (\d+) ns per read',
                            self.line('cost'))
        self.assertIsNotNone(cost, self.line('cost'))
        records, searches, hits, reads, old, new = map(int, cost.groups())
        self.assertGreaterEqual(records, 1002)
        self.assertEqual((searches, hits), (0, reads))
        self.assertLess(new, old)


def body(text, head):
    """The C definition starting at HEAD, to its closing brace at column 0, comments out."""
    at = text.index(head)
    return re.sub(r'/\*.*?\*/', '', text[at:text.index('\n}\n', at) + 3], flags=re.S)


def source(name):
    return (SRC / name).read_text(encoding='utf-8', errors='replace')


class SavedDeathWiringTests(unittest.TestCase):
    """MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76: where the engine lays a saved death's body down again, the record takes the
    death as saved before the body's fallen sheet is stored; the native case above (ondeath_load in
    tests/aga_actorhealth_test.c) runs the same order on the real records."""

    def test_the_lay_puts_the_saved_death_on_the_record_before_the_bodys_slot(self):
        combat = source('aw_combat.c')
        lay = body(combat, 'int AW_CombatLayCorpse(edict_t *t) {')
        self.assertIn('aw_combat_saved_death(t)', lay)
        self.assertLess(lay.index('aw_combat_saved_death(t)'), lay.index('AW_CombatTestEngage(t,1)'))
        self.assertIn('\nint (*aw_combat_saved_death)(edict_t *e);', combat)
        # the body's slot still stores its fallen sheet (the store that was the second kill finds the record dead)
        self.assertIn('sheet_store(s,"death");', body(combat, 'static void actor_died(slot_t *s) {'))
        # the hook is declared in aw_mwhost.c, not in aw_combat.h (the CHIM world stage keys that header)
        self.assertNotIn('aw_combat_saved_death', source('aw_combat.h'))

    def test_every_saved_death_laid_down_goes_through_the_lay(self):
        actors = source('aw_actors.c')
        self.assertIn('AW_CombatLayCorpse (e);', actors)        # a load's change list (ApplyLoaded)
        self.assertIn('AW_CombatLayCorpse (ent)', actors)       # a joining cell's or a room's body

    def test_the_script_host_binds_it(self):
        host = source('aw_mwhost.c')
        self.assertIn('extern int (*aw_combat_saved_death)(struct edict_s *e);', host)
        self.assertIn('AW_ActorSavedDeath(e)', body(host, 'static int saved_death(struct edict_s *e){'))
        self.assertIn('aw_combat_saved_death=saved_death;', body(host, 'void AW_MwscriptInit('))

    def test_the_saved_death_is_dead_and_counted_with_no_mark_and_no_report(self):
        saved = body(source('aw_actorstate.c'), 'int AW_ActorKillSaved(aw_actor_t *a){')
        self.assertIn('a->flags|=AWL_DEAD;', saved)
        self.assertIn('a->flags&=~(AWL_DIED|AWL_COMBAT);', saved)
        self.assertIn('st->dead[a->base]++;', saved)
        for report in ('aw_actor_killed', 'aw_actor_died'):
            self.assertNotIn(report, saved)
        health = body(source('aw_actorhealth.c'), 'int AW_ActorSavedDeath(edict_t *e){')
        self.assertIn('AW_ActorHealthRecord(e,1)', health)
        self.assertIn('AW_ActorKillSaved(a)', health)
        self.assertNotIn('AW_ActorKill(', health)


if __name__ == '__main__':
    unittest.main()
