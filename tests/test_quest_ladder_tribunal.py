# SPDX-License-Identifier: GPL-3.0-only
"""The Tribunal main quest's ladder (tools/quest_ladder.py QUESTS, the Tribunal section; STORYLINE-SMOKE-STACK-73).

Rung 0, the Dark Brotherhood's first attack (tests/macros/quests/tribunal/from_blades_apprentice_to_db_attacked): from
the base game's save blades_apprentice in Caius's house, his bed rested in by the rest window's own rules until
Tribunal's dbattackScript places its assassin, the assassin fought and read dead (TR_DBAttack 10 by his OnDeath), his
body emptied (TR_DBAttack 20 when his dart was still on him), and the journal kept over the save db_attacked. The
macro's own steps are played against the model of tests/quest_ladder_data.py (LevelRun: dbg rest, the level-up box,
the dream's box and its handler), with the attack's lines in the forms of engine/aga/src/aw_wait.c rest_end_line,
aw_mwhost.c's sleep scripts lines and placed_tell, and aw_fight.c's dbg fightallhostiles and dbg npcloot. One run
passes; the broken ones fail at the stage and evidence step that lacks its evidence.

Rung 1, the guard's word (tests/macros/quests/tribunal/from_db_attacked_to_guard_word): from the save db_attacked, out
of Caius's house and across Balmora into The Razor Hole, whose guard's first greeting after the attack sets
TR_DBAttack 30 as the window opens (a greeting's talk stage), kept over the save db_guard_word.

Rung 2, to Mournhold (tests/macros/quests/tribunal/from_db_guard_word_to_mournhold): from the save db_guard_word, out of
The Razor Hole and across Balmora to Selvil Sareloth's silt strider to Vivec, down the shore to Ano Andaram's boat to
Ebonheart, up to Apelles Matius (TR_DBAttack 50), into the Grand Council Chambers to Asciene Rane, whose answer (60)
starts MHTransportScript: its PositionCell moves the player into the Royal Palace's Reception Area (a stage of kind
moved: no step of the run's own moves him), where a Royal Guard, his disposition raised to 40 by a bribe, answers on the
Dark Brotherhood (100); kept over the save mournhold_arrived.

Rung 3, to the hideout (tests/macros/quests/tribunal/from_mournhold_arrived_to_db_hideout): from the save
mournhold_arrived, down from the Reception Area by four doors through Old Mournhold's sewers to the Manor District,
where the walk past a hideout marker lets its dbHideoutScript write TR_DBHunt 1 (a stage of kind near: the script's
index after the player's own walk, nothing of the run writing it); kept over the save db_hideout.

Rung 4 as a gym-assisted side run (tests/macros/quests/tribunal/gym_from_db_hideout_to_db_contract): from the save
db_hideout, the character levelled in the stats gym (a stage of kind gym: the run's verdict INTERVENED by gym-levelled,
never a played pass), the door into Moril Manor's North Building, the hall's hinged door opened with the use key and
the straight walk through it where the path grid has no join, Dandras Vules fought until his script greets the player
from his deathbed (TR_DBHunt 100), the contract taken from his body (110), kept over the save db_contract_gym.

The played levelling block's second rung (tests/macros/quests/tribunal/from_hideout_jumps_to_db_gear_sold): from the
save hideout_jumps, three of the Manor District's assassins fought or found dead and their bodies emptied (a stage of
kind bodies), the walk by five doors to Godsreach's Craftsmen's Hall, their armour sold to the smith Bols Indalen with
the purse read before the first sale and after the last (a sell stage with spec purse), kept over the save db_gear_sold.

The block's third rung (tests/macros/quests/tribunal/from_db_gear_sold_to_light_armor_trained): from the save
db_gear_sold, on foot by Godsreach to The Winged Guar, five lessons of Light Armor paid to Bakh gro-Sham on his Training
page, the skill's row picked by its name (a stage of kind paidtrain: the price the original's, the purse and the clock
read around each lesson), kept over the save light_armor_trained.
"""
import re
import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / p) for p in ('tests', 'src', 'tools')]
from quest_ladder_data import (BED, BED_PLACE, BEHIND, BRIBES, BRIBES_PAID, LLEVULE_SKULL, PLACES,  # noqa: E402
                               ROOMS, ROOT, SOLD, STRIDER_ROWS, TRAINED_FROM, TRAINING_MOD, LevelRun, SafeRun,
                               StriderRun, asked, chain_lines, judge, ladder_gold, ledger, saved_gold, script_lines,
                               stage_sales)
import quest_ladder as ql  # noqa: E402
import macro_library as ml  # noqa: E402

ATTACK = 'quests/tribunal/from_blades_apprentice_to_db_attacked'
MACRO = ROOT / 'tests' / 'macros' / (ATTACK + '.awdbg')
# the save blades_apprentice as the base game's rungs leave it (tests/test_quest_ladder.py InformantsTests.SAVED,
# written out here so that its test cases are not collected twice): Caius's house, Sharn's notes given back, the
# Blades' scrolls carried, TR_DBAttack not begun
SAVED = {'map': 'bmcaius', 'journal': dict(LLEVULE_SKULL['journal'], A1_4_MuzgobInformant=55),
         'items': dict(LLEVULE_SKULL['items'], misc_skull_llevule=0, bk_a1_4_sharnsnotes=0, sc_divineintervention=1,
                       sc_almsiviintervention=1)}
KEY = 4194305     # the model's reference of the placed assassin (a reference the run makes, none of the master's)
ROLL_OVER = ('sleep scripts: dbAttackScript rolled 63 of 0..99 (1 draw), chance 20 (20 for level band 1, less 0 for '
             'earlier attacks): over it: no assassin this sleep')
ROLL_UNDER = ('sleep scripts: dbAttackScript rolled 7 of 0..99 (1 draw), chance 20 (20 for level band 1, less 0 for '
              'earlier attacks): at or under it: the assassin comes')
OK = 'dbg rest: OK (kind: full gameplay: the rest window\'s own code, its clicks skipped)'
GEAR = ('silver dagger', 'darkbrotherhood gauntlet_r', 'darkbrotherhood gauntlet_l', 'darkbrotherhood boots',
        'darkbrotherhood greaves', 'darkbrotherhood pauldron_r', 'darkbrotherhood pauldron_l',
        'darkbrotherhood cuirass', 'darkbrotherhood helm')


class AttackRun(LevelRun):
    """LevelRun with Tribunal's dbattackScript in Caius's bed: RESTS the rests in order, each 'full' (a full night, the
    roll over the chance), 'dream' (the base game's first dream wakes it, a box with Ok; the roll over the chance) or
    'assassin' (the roll at or under it: WakeUpPC, a notice with no buttons, db_assassin1b placed, who attacks); after
    the list, every rest is a full night. The assassin fought by dbg fightallhostiles (his death and its OnDeath:
    TR_DBAttack 10), read dead by his record id, killed by the player (KILLED None: no line of the player's kill; an
    int: that line for that reference); his body emptied by dbg npcloot's Take All, the dart among it when DART (the
    dart's own script then writes TR_DBAttack 20)."""

    def __init__(self, rests=('full', 'dream', 'assassin'), dart=True, killed=KEY, **kw):
        super().__init__(quest=ATTACK, total=len(chain_lines(MACRO)), saved=SAVED, **kw)
        self.rests, self.dart, self.dead, self.killed = list(rests), dart, False, killed

    def command(self, text, n):
        g = self.game
        if text == 'dbg rest 8 bed %d' % BED:
            kind = self.rests.pop(0) if self.rests else 'full'
            out = ['dbg rest reach: the bed %d is 40.0 from the eye, within the use reach 48.0' % BED,
                   'dbg rest 8: resting 8 hours in the bed from 9 Last Seed 427, 10:00; before: health 80/80']
            if kind == 'full':
                return out + ['rest: ended: a full rest of 8 hours, no level-up box; at %s' % BED_PLACE,
                              'dbg rest: after: health 80/80; 8 of 8 hours passed; now 9 Last Seed 427, 18:00; 240 '
                              'frames, 240 of them asleep (GetPCSleep 1)',
                              'sleep scripts: WakeUpPC 0, placements 0 during the hours', ROLL_OVER, OK]
            if kind == 'dream':
                g['screen'] = 'messagebox'
                return out + ['rest: ended: woken by a WakeUpPC from global script Sleepers after 2 of 8 hours; at %s'
                              % BED_PLACE,
                              'dbg rest: after: health 80/80; woken after 2 of 8 hours (a script\'s WakeUpPC); now 9 '
                              'Last Seed 427, 12:00; 1 frame, 1 of them asleep (GetPCSleep 1)',
                              'sleep scripts: WakeUpPC 1, placements 0 during the hours', ROLL_OVER, OK]
            g['hostile'] = True
            return out + ['rest: ended: woken by a WakeUpPC from global script dbattackScript after 3 of 8 hours; '
                          'placed during the rest: db_assassin1b (reference %d) by PlaceAtPC from global script '
                          'dbattackScript; at %s' % (KEY, BED_PLACE),
                          'dbg rest: after: health 80/80; woken after 3 of 8 hours (a script\'s WakeUpPC); now 9 Last '
                          'Seed 427, 13:00; 1 frame, 1 of them asleep (GetPCSleep 1)',
                          'sleep scripts: WakeUpPC 1, placements 1 during the hours', ROLL_UNDER, OK]
        if text == 'dbg fightallhostiles once' and g.get('hostile'):
            g['hostile'], self.dead = False, True
            return ['dbg fightallhostiles: enemy 1: Assassin (reference %d, db_assassin1b), 90 units away' % KEY,
                    'dbg fightallhostiles: OK: all enemies down after 24.0 s: 1 enemy, 1 killed, 0 failed: 15 swings, '
                    '9 hits, 6 misses, 60 health dealt, 31 taken, 2 blocked, 1 heals; once',
                    'Event: Death (id: db_assassin1b, reference %d)' % KEY] + (
                ['Event: Killed by the player (id: db_assassin1b, reference %d)' % self.killed]
                if self.killed is not None else []) + self.journal(10)
        if text == 'dbg npcloot db_assassin1b' and self.dead:
            items = ((ql.TR_DART,) if self.dart else ()) + GEAR
            out = ['dbg npcloot: Assassin (reference %d, db_assassin1b), 60 units away; the limit 60 s' % KEY,
                   'dbg npcloot: Assassin\'s body is open after 2.1 s']
            for i in items:
                g['items'][i] = g['items'].get(i, 0) + 1
                out.append('Event: Item added (id: %s, count 1, now %d)' % (i, g['items'][i]))
            if self.dart:
                out += self.journal(20)
            return out + ['dbg npcloot: OK: Assassin (reference %d) looted after 6.2 s: 0 swings, 0 hits, 0 misses, '
                          '0 health dealt, 0 taken, 0 blocked, 0 heals; looted %d items (%d kinds); normal play' % (
                              KEY, len(items), len(items)), 'dbg npcloot: at %s' % BED_PLACE]
        return super().command(text, n)

    @staticmethod
    def journal(index):
        return ['Event: Journal notice (text: Your journal has been updated., shown)',
                'Event: Journal updated (id: TR_DBAttack, index %d)' % index,
                'Event: Journal entry (id: TR_DBAttack, index %d, text: the model\'s line)' % index]

    def condition(self, cond, out):
        c = re.sub(r' (timeout|tries) [0-9.]+$', '', cond)
        if c == 'dead "db_assassin1b"':
            return self.dead, 'db_assassin1b: %s' % ('dead (dead count 1)' if self.dead else 'alive (dead count 0)')
        return super().condition(cond, out)


def run(**kw):
    return AttackRun(**kw).log()


def rest_lines(kind):
    """The lines the model's rest of KIND prints (a run's change rows start from them)."""
    m = AttackRun(rests=[kind])
    return m.command('dbg rest 8 bed %d' % BED, 1)


class AttackTests(unittest.TestCase):
    def assertFails(self, lines, rung, stage, *words):
        v, line = judge(lines)
        self.assertIsNotNone(v, 'no run read')
        prefix = ('QUEST RESULT FAIL evidence step %d %s (stage %s): ' % (rung, ql.RUNGS[rung], stage)
                  if rung is not None else 'QUEST RESULT FAIL ')
        self.assertTrue(line.startswith(prefix), '%s\nexpected: %s' % ('\n'.join(v.lines()), prefix))
        self.assertIn(stage, line)
        for w in words:
            self.assertIn(w, line)
        return v

    def test_the_macros_stages_are_the_verdicts(self):
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in chain_lines(MACRO)
                 if re.match(r'^echo ladder [a-z]+:', t)]
        self.assertEqual(marks, [s['id'] for s in ql.QUESTS[ATTACK]['stages']])
        header = MACRO.read_text(encoding='utf-8')
        self.assertIn('#% feature: quest-tribunal-main', header)
        self.assertIn('#% start: save blades_apprentice from quests/main/from_sharn_notes_to_blades_apprentice',
                      header)
        self.assertIn('#% saves: db_attacked', header)
        # the start save is the base game's, kept by the rung that ends there, before any rung that rests
        kept = ROOT / 'tests' / 'macros' / 'quests' / 'main' / 'from_sharn_notes_to_blades_apprentice.awdbg'
        self.assertIn('#% saves: blades_apprentice', kept.read_text(encoding='utf-8'))

    def test_the_attack_passes(self):
        lines = run()
        v, line = judge(lines)
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 0 legs, 0 without a teleport; '
                               'fights played: assassin (1 of 1 foes fought)')
        report = '\n'.join(v.lines())
        self.assertIn('3 rests by the rest window\'s own code', report)
        self.assertIn('db_assassin1b (reference %d) placed by PlaceAtPC from global script dbattackScript after 3 of 8 '
                      'hours; the 2 rests before it ended: a full rest of 8 hours, no level-up box | woken by a '
                      'WakeUpPC from global script Sleepers' % KEY, report)
        self.assertIn('ebony dart_db_unique on the body, taken', report)
        # the dream's box answered by the run's handler, never a stop
        self.assertIn('batch q1 event messagebox: handler quests/main/seg_box_ok.awdbg', lines)

    def test_the_assassin_dead_by_another_hand_fails_the_fight(self):
        # QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: the placed assassin's death needs the engine's line of the player's own
        # kill of him (dbg events death), by the reference the fight engaged him under; up to v0.0.76-dev4 the dead
        # read alone passed the fight
        for killed in (None, KEY + 1):
            lines = run(killed=killed)
            v, line = judge(lines)
            self.assertTrue(line.startswith('QUEST RESULT FAIL (stage assassin, outside the ladder): '),
                            '\n'.join(v.lines()))
            self.assertIn('dead, but not by the player\'s own blow, shot or spell', line)
            self.assertIn('for db_assassin1b %d' % KEY, line)
        said = [t for s, r, ok, t in judge(run())[0].report if s == 'assassin' and ok]
        self.assertIn('each killed by the player\'s own blow, shot or spell', said[0])

    def test_the_attack_on_the_first_rest_passes(self):
        v, line = judge(run(rests=['assassin']))
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertIn('1 rest by the rest window\'s own code', '\n'.join(v.lines()))

    def test_the_dart_thrown_in_the_fight_passes_at_10(self):
        v, line = judge(run(dart=False))
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertIn('ebony dart_db_unique not on the body (the Take All took the rest); assert journal TR_DBAttack '
                      '= 10', '\n'.join(v.lines()))

    def test_no_attack_in_thirty_rests_fails_at_the_script(self):
        self.assertFails(run(rests=['full'] * 30), 6, 'ambush', 'until line "the assassin comes" tries 30: not '
                         'true after 30 tries')

    def test_a_refused_rest_fails_at_the_rest(self):
        refused = ['dbg rest: REFUSED: the bed 57329 is 90.0 from the eye, beyond the use reach 48.0']
        self.assertFails(run(change={('dbg rest 8 bed %d' % BED, 1): {'out': refused}}), 2, 'ambush',
                         'waitfor line "dbg rest: OK"', 'beyond the use reach')

    def test_the_journal_begun_before_the_rest_fails_at_the_start_state(self):
        # a save whose journal has the attack already (the base game's rung 8 rests in the same bed): not this rung's
        m = AttackRun(rests=['assassin'])
        m.game['journal'] = dict(SAVED['journal'], TR_DBAttack=10)
        self.assertFails(m.log(), 0, 'ambush', 'assert journal TR_DBAttack = 0')

    def test_another_placement_fails_at_the_script(self):
        # the roll's line says the assassin comes, but the rest's end line names another placement: no evidence of
        # dbattackScript's own assassin
        out = [x.replace('db_assassin1b (reference', 'ex_wanderer (reference') for x in rest_lines('assassin')]
        self.assertFails(run(rests=['assassin'], change={('dbg rest 8 bed %d' % BED, 1): {'out': out,
                                                                                          'game': {'hostile': True}}}),
                         6, 'ambush', 'no rest end line names db_assassin1b placed by dbattackScript')

    def test_another_foe_fought_fails_the_fight(self):
        out = ['dbg fightallhostiles: enemy 1: Wanderer (reference 9001, ex_wanderer), 90 units away',
               'dbg fightallhostiles: OK: all enemies down after 24.0 s: 1 enemy, 1 killed, 0 failed: 15 swings, 9 '
               'hits, 6 misses, 60 health dealt, 31 taken, 2 blocked, 1 heals; once'] + AttackRun.journal(10)
        self.assertFails(run(rests=['assassin'], change={('dbg fightallhostiles once', 1): {'out': out}}), None,
                         'assassin', 'none of the 1 placed foes fought (db_assassin1b)')

    def test_the_dart_taken_without_its_journal_fails_the_search(self):
        m = AttackRun(rests=['assassin'])
        m.dead = True
        out = [x for x in m.command('dbg npcloot db_assassin1b', 1) if 'TR_DBAttack' not in x
               and 'Journal notice' not in x]
        self.assertFails(run(rests=['assassin'], change={('dbg npcloot db_assassin1b', 1): {'out': out}}), None,
                         'dart', 'waitfor journal TR_DBAttack = 20')

    def test_the_verdicts_lines_are_the_engines(self):
        # the forms the stages read, as the engine's sources print them
        src = {n: (ROOT / 'engine' / 'aga' / 'src' / n).read_text(encoding='latin-1')
               for n in ('aw_wait.c', 'aw_fight.c', 'aw_mwhost.c')}
        self.assertIn('"rest: ended: woken by a WakeUpPC from %s after %ld of %ld hour%s"', src['aw_wait.c'])
        self.assertIn('"; placed during the rest: %s%s"', src['aw_wait.c'])
        self.assertIn('"%s%s by %s from %s"', src['aw_wait.c'])
        self.assertIn('"%s (reference %lu)"', src['aw_mwhost.c'])
        self.assertIn('"dbg fightallhostiles: enemy %d: %s (reference %lu, %s), %.0f units away\\n",fight.number,'
                      'fight.name,\n               fight.ref,id_of(t)', src['aw_fight.c'])
        self.assertIn('at or under it: the assassin comes', src['aw_mwhost.c'])
        m = ql.PLACED_REST.match('rest: ended: woken by a WakeUpPC from global script dbattackScript after 3 of 8 '
                                 'hours; placed during the rest: db_assassin1b (reference 4194305) by PlaceAtPC from '
                                 'global script dbattackScript; at %s' % BED_PLACE)
        self.assertEqual([p.group('id', 'ref', 'verb', 'who') for p in ql.PLACED_ONE.finditer(m.group('placed'))],
                         [('db_assassin1b', '4194305', 'PlaceAtPC', 'global script dbattackScript')])

    def test_the_segments_rest_and_search_as_the_stages_read(self):
        steps = [t for _, t in script_lines(ROOT / 'tests/macros/quests/tribunal/seg_db_ambush.awdbg')]
        at = steps.index('until line "the assassin comes" tries 30')
        # the loop's end reads its last two steps: the rest and the wait for its OK line (the whole report in it)
        self.assertEqual(steps[at + 1:at + 5], ['sleep 2', 'dbg rest 8 bed %d' % BED,
                                                'waitfor line "dbg rest: OK" timeout 300', 'end'])
        self.assertEqual(ql.QUESTS[ATTACK]['stages'][1]['most'], 30)
        dart = [t for _, t in script_lines(ROOT / 'tests/macros/quests/tribunal/seg_db_dart.awdbg')]
        self.assertIn('dbg npcloot db_assassin1b', dart)      # Take All: no item named
        self.assertIn('if line "Item added (id: %s"' % ql.TR_DART, dart)


GUARD = 'quests/tribunal/from_db_attacked_to_guard_word'
GUARD_MACRO = ROOT / 'tests' / 'macros' / (GUARD + '.awdbg')
GUARD_REF = 440509   # Morrowind.esm: NPC hlaalu guard in Balmora, The Razor Hole (class Guard, no wander)
PLACES[GUARD_REF] = ('person', 'hlaalu guard', 'bmrazorhole', None, None, '34 23 -61', None)
# the save db_attacked as rung 0 leaves it: Caius's house, the assassin dead, his dart and gear carried (TR_DBAttack 20)
ATTACKED = {'map': 'bmcaius', 'journal': dict(SAVED['journal'], TR_DBAttack=20),
            'items': dict(SAVED['items'], **{ql.TR_DART: 1}, **{g: 1 for g in GEAR})}


class GuardRun(LevelRun):
    """LevelRun from the save db_attacked (TR_DBAttack AT): the two door legs of the model (Caius's door, The Razor
    Hole's), the guard used, and his greeting's journal line (TR_DBAttack 30) between the use's start line and its
    "dialogue opened" line when GREETS and the index is 10 or 20 (the master's Greeting 0 rows for a guard after the
    attack); Goodbye closes the window."""

    def __init__(self, greets=True, at=20, **kw):
        saved = dict(ATTACKED, journal=dict(ATTACKED['journal'], TR_DBAttack=at))
        if at == 10:
            saved['items'] = dict(saved['items'], **{ql.TR_DART: 0})
        super().__init__(quest=GUARD, total=len(chain_lines(GUARD_MACRO)), saved=saved, talks=((None, -1, []),),
                         **kw)
        self.greets = greets

    def command(self, text, n):
        g = self.game
        before = g['journal'].get('TR_DBAttack', 0)
        out = super().command(text, n)
        if text == 'dbg interact ref %d walk path' % GUARD_REF and self.greets and 10 <= before < 30:
            g['journal']['TR_DBAttack'] = 30
            out = out[:1] + AttackRun.journal(30) + out[1:]
        return out


class GuardTests(unittest.TestCase):
    assertFails = AttackTests.assertFails

    def test_the_macros_stages_are_the_verdicts(self):
        marks = []
        for _, t in chain_lines(GUARD_MACRO):
            m = re.match(r'^echo ladder ([a-z]+):', t)
            if m and (not marks or marks[-1] != m.group(1)):
                marks.append(m.group(1))
        self.assertEqual(marks, [s['id'] for s in ql.QUESTS[GUARD]['stages']])
        header = GUARD_MACRO.read_text(encoding='utf-8')
        self.assertIn('#% start: save db_attacked from quests/tribunal/from_blades_apprentice_to_db_attacked', header)
        self.assertIn('#% saves: db_guard_word', header)
        self.assertIn('#% saves: db_attacked', MACRO.read_text(encoding='utf-8'))
        self.assertIn('ref 440509 object "hlaalu guard"', header)

    def test_the_guards_word_passes(self):
        v, line = judge(GuardRun().log())
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertIn('the road 2 legs, 2 without a teleport', line)
        self.assertIn('Event: Journal updated (id: TR_DBAttack, index 30), set as the window opened (the greeting',
                      '\n'.join(v.lines()))

    def test_the_guards_word_without_the_dart_passes(self):
        v, line = judge(GuardRun(at=10).log())
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))

    def test_no_greeting_fails_at_the_greeting(self):
        self.assertFails(GuardRun(greets=False).log(), 5, 'guard', 'no TR_DBAttack index 30 set by the greeting')

    def test_the_index_set_after_the_window_opened_fails_at_the_greeting(self):
        # the journal line after the "dialogue opened" line: not the greeting's (a topic's or a script's afterwards)
        m = GuardRun()
        lines = m.command('dbg interact ref %d walk path' % GUARD_REF, 1)
        late = [lines[0]] + lines[4:] + lines[1:4]
        self.assertFails(GuardRun(change={('dbg interact ref %d walk path' % GUARD_REF, 1): {'out': late}}).log(), 5,
                         'guard', 'no TR_DBAttack index 30 set by the greeting')

    def test_a_save_before_the_attack_fails_at_the_start(self):
        self.assertFails(GuardRun(at=0).log(), 0, 'start')


MOURNHOLD = 'quests/tribunal/from_db_guard_word_to_mournhold'
MOURNHOLD_MACRO = ROOT / 'tests' / 'macros' / (MOURNHOLD + '.awdbg')
# the game's references of the merged masters (a Tribunal.esm reference is 4194304 plus its own number: Apelles Matius
# 7294, Asciene Rane 7404, the Reception Area's guard_helseth 25593; tests/test_ref_identity.py), and Morrowind.esm's
SHIPMASTER, APELLES, CHAMBERS_DOOR, ASCIENE, ROYAL_GUARD = 470781, 4201598, 125670, 4201708, 4219897
PLACES[SHIPMASTER] = ('person', 'ano andaram', 'vivec_city', '4,-10', 'Ascadian Isles Region', '731 4456 25',
                      '35693 -74336 101')
PLACES[APELLES] = ('person', 'apelles matius', 'vivec_city', '1,-13', 'Ascadian Isles Region', '-4789 -2066 297',
                   '13613 -100424 1188')
PLACES[CHAMBERS_DOOR] = ('door', 'ex_imp_loaddoor_03', 'vivec_city', '1,-13', 'Ascadian Isles Region', '-5654 -2119 369',
                         '10151 -100634 1478')
BEHIND[CHAMBERS_DOOR] = (ql.TR_CHAMBERS, 'map %s, Interior, cell "Ebonheart, Grand Council Chambers", local 154 73 -7, '
                                         'facing W' % ql.TR_CHAMBERS)
ROOMS[ql.TR_CHAMBERS] = 'Ebonheart, Grand Council Chambers'
ROOMS[ql.TR_RECEPTION] = 'Mournhold, Royal Palace: Reception Area'
PLACES[ASCIENE] = ('person', 'asciene rane', ql.TR_CHAMBERS, None, None, '318 163 -31', None)
PLACES[ROYAL_GUARD] = ('person', 'guard_helseth', ql.TR_RECEPTION, None, None, '-62 188 -26', None)
# the save db_guard_word as rung 1 leaves it: The Razor Hole, TR_DBAttack 30, the ledger's purse
GUARD_WORD = {'map': 'bmrazorhole', 'journal': dict(ATTACKED['journal'], TR_DBAttack=30),
              'items': dict(ATTACKED['items'], gold_001=saved_gold(MOURNHOLD))}


def journal(index):
    return AttackRun.journal(index)


# the conversations of the run, in order (the model's INFO numbers): Apelles Matius's three answers (the last sets 50)
# and Goodbye; Asciene Rane's "transport to Mournhold" and its first choice (60; her answer's own Goodbye closes the
# window); the Royal Guard's "Dark Brotherhood" (100) and Goodbye. The rides are the caravaner's and the shipmaster's
# Travel rows (StriderRun), the bribe the Persuasion window's (SafeRun.persuade)
MOURNHOLD_TALKS = (
    ('Dark Brotherhood', 7201, []), ('the mainland', 7202, []), ('Asciene Rane', 7203, journal(50)), (None, -1, []),
    ('transport to Mournhold', 7211, []), ('transport to Mournhold', 7212, journal(60)),
    ('Dark Brotherhood', 7221, journal(100)), (None, -1, []))


class MournholdRun(StriderRun):
    """StriderRun from the save db_guard_word: Selvil Sareloth's and Ano Andaram's Travel rows (STRIDER_ROWS), the road
    points walked (POINT), the doors of the model (BEHIND), the talks of MOURNHOLD_TALKS; the Persuasion window of
    SafeRun (BRIBES: each try a success or a failure and its rise) from the guard's derived 39; MOVES: Asciene Rane's
    first choice, once its answer's Goodbye has closed the window, puts the player in the Reception Area (the model's
    MHTransportScript: no line of its own, as the engine's PositionCell prints none on success)."""

    persuade = SafeRun.persuade

    def __init__(self, bribes=BRIBES, moves=True, **kw):
        kw.setdefault('talks', MOURNHOLD_TALKS)
        super().__init__(quest=MOURNHOLD, total=len(chain_lines(MOURNHOLD_MACRO)), saved=GUARD_WORD, **kw)
        self.bribes, self.paid, self.moves = bribes, None, moves

    def persuade_start(self):
        """The guard's derived disposition toward the character (seg_tr_royal_guard: 40, less 10, more 9)."""
        return 39

    def command(self, text, n):
        g = self.game
        if text == 'dbg levelup':
            return ['Level 1, level progress 0/10']
        if text.startswith('dbg autodialogue guided persuade:'):
            return self.persuade(text.split(' ', 3)[3])
        out = super().command(text, n)
        if text == 'dbg autodialogue guided choice:1' and g.get('speaker_ref') == ASCIENE:
            g['screen'] = 'game'
            if self.moves:
                g['map'] = ql.TR_RECEPTION
        return out


def mournhold(**kw):
    return MournholdRun(**kw).log()


def stage_steps(name, macro=MOURNHOLD_MACRO):
    """The steps of the rung's stage NAME, as chain_lines gives them (from its echo ladder line to the next one)."""
    steps, inside = [], False
    for no, t in chain_lines(macro):
        m = re.match(r'^echo ladder ([a-z]+):', t)
        if m:
            inside = m.group(1) == name
        if inside:
            steps.append((no, t))
    return steps


class MournholdTests(unittest.TestCase):
    assertFails = AttackTests.assertFails

    def test_the_macros_stages_are_the_verdicts(self):
        marks = []
        for _, t in chain_lines(MOURNHOLD_MACRO):
            m = re.match(r'^echo ladder ([a-z]+):', t)
            if m and (not marks or marks[-1] != m.group(1)):
                marks.append(m.group(1))
        self.assertEqual(marks, [s['id'] for s in ql.QUESTS[MOURNHOLD]['stages']])
        header = MOURNHOLD_MACRO.read_text(encoding='utf-8')
        self.assertIn('#% start: save db_guard_word from quests/tribunal/from_db_attacked_to_guard_word', header)
        self.assertIn('#% saves: mournhold_arrived', header)
        self.assertIn('#% saves: db_guard_word', GUARD_MACRO.read_text(encoding='utf-8'))
        self.assertEqual([r for r in ql.TRIBUNAL_CHART if r['id'] == 'dbattack'][0]['rungs'][-1], MOURNHOLD)

    def test_to_mournhold_passes(self):
        v, line = judge(mournhold())
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertIn('the road 5 legs, 5 without a teleport', line)
        report = '\n'.join(v.lines())
        self.assertIn('moved by MHTransportScript, no step of the run\'s own and no door: assert journal TR_DBAttack = '
                      '60', report)
        self.assertIn('waitfor map %s timeout 60' % ql.TR_RECEPTION, report)

    def test_the_rides_and_the_bribe_are_the_ledgers(self):
        # the fares of the travel tables as the two ask them, and the guard's bribe as the model's run pays it
        rows = dict(ledger(MOURNHOLD))[MOURNHOLD]
        self.assertEqual([st for st, _, _, _ in rows], ['strider', 'boat', 'royalguard'])
        self.assertTrue(all(c < 0 for _, c, _, _ in rows), rows)
        self.assertEqual(rows[-1][1], -10 * BRIBES_PAID[(MOURNHOLD, 'royalguard')])
        m = MournholdRun()
        m.log()
        tries = [t for t in m.lines if re.match(r'^Autodialogue step 1/1 persuade:bribe10: try \d+/10: .*: success', t)]
        self.assertEqual(len(tries), BRIBES_PAID[(MOURNHOLD, 'royalguard')])
        self.assertEqual(STRIDER_ROWS['Ano Andaram'][1], ('Ebonheart', 'vivec_city', 7, 1))

    def test_no_move_fails_at_the_script(self):
        # the answer set 60 and the window closed, but the player is still in the Chambers: the wait for the room fails
        self.assertFails(mournhold(moves=False), 6, 'transport', 'waitfor map %s' % ql.TR_RECEPTION)

    def test_a_door_used_in_the_move_fails_at_the_script(self):
        door = ['interact: done: door used: in_impsmall_door_01 (reference 9002); at map %s, Interior; full gameplay; '
                'route straight' % ql.TR_RECEPTION]
        self.assertFails(mournhold(change={('dbg screenshot tr2-mournhold-arrived', 1): {'out': door}}), 6,
                         'transport', 'a door was used in a script\'s move')

    def test_a_move_of_the_runs_own_fails_at_the_script(self):
        # a run that walked the player there itself (a goto in the stage) proves nothing of the script's move
        m = MournholdRun()
        at = [i for i, (_, t) in enumerate(m.steps) if t == 'waitfor map %s timeout 60' % ql.TR_RECEPTION][0]
        m.steps.insert(at, (m.steps[at][0], 'dbg goto ref %d walk path' % ROYAL_GUARD))
        self.assertFails(m.log(), 6, 'transport', 'a step of the run moves the player in a script\'s move',
                         'dbg goto ref %d walk path' % ROYAL_GUARD)

    def test_the_guard_unpersuaded_fails_at_the_persuasion(self):
        self.assertFails(mournhold(bribes=((False, 0),) * 10), 4, 'royalguard', 'persuade:bribe10')

    def test_asciene_without_her_journal_fails_at_her_answer(self):
        m = MournholdRun()
        m.talk = [t[1] for t in MOURNHOLD_TALKS].index(7212)     # her first choice's answer, as the run reaches it
        quiet = [x for x in m.command('dbg autodialogue guided choice:1', 1) if 'TR_DBAttack' not in x
                 and 'Journal notice' not in x]
        self.assertFails(mournhold(change={('dbg autodialogue guided choice:1', 1): {'out': quiet}}), 7, 'asciene')

    def test_the_moved_kinds_lines_are_the_engines(self):
        # the engine's move by a script's PositionCell: the room loaded the way a door loads it, its cause recorded, and
        # nothing printed on success (the refusal's line only)
        scene = (ROOT / 'engine' / 'aga' / 'src' / 'aw_scene.c').read_text(encoding='latin-1')
        host = (ROOT / 'engine' / 'aga' / 'src' / 'aw_mwhost.c').read_text(encoding='latin-1')
        self.assertIn('via("script PositionCell",0);load_scene(&r,1);', scene)
        self.assertIn('PositionCell of the player not possible here', host)
        for text in ('dbg goto ref 1 walk path', 'dbg interact ref 1 walk path', 'dbg travel ride vivec', 'coc "x"'):
            self.assertTrue(ql.MOVER.match(text), text)
        for _, text in stage_steps('transport'):
            self.assertFalse(ql.MOVER.match(text), text)


HIDEOUT = 'quests/tribunal/from_mournhold_arrived_to_db_hideout'
HIDEOUT_MACRO = ROOT / 'tests' / 'macros' / (HIDEOUT + '.awdbg')
# the way down by its doors (Tribunal.esm references 17879, 20967, 10809 and 9693: the game's are 4194304 plus their
# own), each with the room it stands in and the room behind it as the model's door table holds them
RECEPTION_DOOR, TRAPDOOR, PALACE_SEWERS_DOOR, BAZAAR_SEWERS_DOOR = 4212183, 4215271, 4205113, 4203997
MARKER_POINT = 'dbg goto point 438 -73 197 walk path'      # the Manor District grid's point 21, beside marker 24794
for _ref, _oid, _room, _local, _behind, _cell, _there in (
        (RECEPTION_DOOR, 'in_mh_door_02', ql.TR_RECEPTION, '-32 -48 -64', ql.TR_BASEMENT,
         'Mournhold, Royal Palace: Basement', '-2 6 -8'),
        (TRAPDOOR, 'ex_mh_sewer_trapdoor_01', ql.TR_BASEMENT, '128 128 -32', ql.TR_PALACE_SEWERS,
         'Old Mournhold: Palace Sewers', '-489 -400 121'),
        (PALACE_SEWERS_DOOR, 'door_cavern_doors10', ql.TR_PALACE_SEWERS, '592 515 24', ql.TR_BAZAAR_SEWERS,
         'Old Mournhold: Bazaar Sewers', '-79 2306 -217'),
        (BAZAAR_SEWERS_DOOR, 'in_m_sewer_door_01', ql.TR_BAZAAR_SEWERS, '-465 1192 8', ql.TR_MANOR,
         'Old Mournhold: Manor District', '54 22 253')):
    PLACES[_ref] = ('door', _oid, _room, None, None, _local, None)
    BEHIND[_ref] = (_behind, 'map %s, Interior, cell "%s", local %s, facing N' % (_behind, _cell, _there))
    ROOMS[_behind] = _cell
# the save mournhold_arrived as rung 2 leaves it: the Reception Area, TR_DBAttack 100, the ledger's purse
ARRIVED = {'map': ql.TR_RECEPTION, 'journal': dict(GUARD_WORD['journal'], TR_DBAttack=100),
           'items': dict(GUARD_WORD['items'], gold_001=saved_gold(HIDEOUT))}


def hunt_journal(index):
    return ['Event: Journal notice (text: Your journal has been updated., shown)',
            'Event: Journal updated (id: TR_DBHunt, index %d)' % index,
            'Event: Journal entry (id: TR_DBHunt, index %d, text: the model\'s line)' % index]


class HideoutRun(LevelRun):
    """LevelRun from the save mournhold_arrived (TR_DBAttack AT): the four door legs of the model (BEHIND), then the walk
    in the Manor District to the grid's point beside the hideout marker; when FINDS, the marker's dbHideoutScript writes
    TR_DBHunt 1 as the walk passes within 512 units of it (its lines before the walk's done line: the script runs on
    the frames of the walk). A console Journal step writes the index the way the engine's console does."""

    def __init__(self, finds=True, at=100, **kw):
        saved = dict(ARRIVED, journal=dict(ARRIVED['journal'], TR_DBAttack=at))
        super().__init__(quest=HIDEOUT, total=len(chain_lines(HIDEOUT_MACRO)), saved=saved, talks=((None, -1, []),),
                         **kw)
        self.finds = finds

    def command(self, text, n):
        g = self.game
        if text == 'dbg levelup':
            return ['Level 1, level progress 0/10']
        m = re.match(r'^journal (\w+) (\d+)$', text)
        if m:
            g['journal'][m.group(1)] = int(m.group(2))
            return hunt_journal(int(m.group(2))) if m.group(1) == 'TR_DBHunt' else []
        if text == MARKER_POINT and g['map'] == ql.TR_MANOR:
            out = ['goto: start: point 438 -73 197, Interior, local units; by walk over the path grid']
            if self.finds and g['journal'].get('TR_DBHunt', 0) < 1 and g['journal'].get('TR_DBAttack', 0) >= 100:
                g['journal']['TR_DBHunt'] = 1
                out += hunt_journal(1)
            return out + ['goto: done: reached: point 438 -73 197 (walked 1440 units in 9 s; 20 from it on the level, '
                          'within a route point\'s reach 28); at map %s, Interior, cell "Old Mournhold: Manor District", '
                          'local 438 -73 197, facing E; waypoint-assisted; route grid, 9 of 9 points walked, 0 seams, 0 '
                          'side steps, 0 times round' % ql.TR_MANOR]
        return super().command(text, n)


def hideout(**kw):
    return HideoutRun(**kw).log()


class HideoutTests(unittest.TestCase):
    assertFails = AttackTests.assertFails

    def test_the_macros_stages_are_the_verdicts(self):
        marks = []
        for _, t in chain_lines(HIDEOUT_MACRO):
            m = re.match(r'^echo ladder ([a-z]+):', t)
            if m and (not marks or marks[-1] != m.group(1)):
                marks.append(m.group(1))
        self.assertEqual(marks, [s['id'] for s in ql.QUESTS[HIDEOUT]['stages']])
        header = HIDEOUT_MACRO.read_text(encoding='utf-8')
        self.assertIn('#% start: save mournhold_arrived from quests/tribunal/from_db_guard_word_to_mournhold', header)
        self.assertIn('#% saves: db_hideout', header)
        self.assertEqual([r for r in ql.TRIBUNAL_CHART if r['id'] == 'dbhunt'][0]['rungs'], (HIDEOUT,))
        # every door leg's reference is the game's for the master's door on the place rows (4194304 plus its own)
        rows = re.findall(r'^#% place: map \S+ interior tribunal .* ref (\d+) object (\S+)$', header, re.M)
        legs = re.findall(r'^call quests/main/seg_door_leg sewerroad \d \d (\d+) ', header, re.M)
        self.assertEqual([int(r) + 4194304 for r, _ in rows[:4]], [int(x) for x in legs])

    def test_to_the_hideout_passes(self):
        v, line = judge(hideout())
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertIn('the road 4 legs, 4 without a teleport', line)
        self.assertIn('set by dbHideoutScript on active_dbhideout (reference 24794) with the player within 512 units',
                      '\n'.join(v.lines()))

    def test_no_index_from_the_marker_fails_at_the_script(self):
        self.assertFails(hideout(finds=False), 6, 'hideout', 'waitfor journal TR_DBHunt = 1')

    def test_the_index_written_by_the_run_fails_at_the_script(self):
        # a console Journal in the stage writes the index itself: it shows nothing of the marker's script
        m = HideoutRun(finds=False)
        at = [i for i, (_, t) in enumerate(m.steps) if t.startswith('waitfor journal TR_DBHunt = 1')][0]
        m.steps.insert(at, (m.steps[at][0], 'journal TR_DBHunt 1'))
        self.assertFails(m.log(), 6, 'hideout', 'a step of the run writes the journal itself', 'journal TR_DBHunt 1')

    def test_a_teleport_in_the_walk_fails_at_the_walk(self):
        m = HideoutRun()
        m.game['map'] = ql.TR_MANOR
        tele = [x.replace('waypoint-assisted', 'teleport-assisted') for x in m.command(MARKER_POINT, 1)]
        self.assertFails(hideout(change={(MARKER_POINT, 1): {'out': tele}}), 2, 'hideout', 'taken over by a teleport')

    def test_a_save_before_the_transport_fails_at_the_start(self):
        self.assertFails(hideout(at=60), 0, 'start')

    def test_the_near_kinds_own_writes_are_the_consoles(self):
        for text in ('journal TR_DBHunt 1', 'Player->Journal TR_DBHunt 1', 'setjournalindex TR_DBHunt 1',
                     'dbg quest TR_DBHunt 1'):
            self.assertTrue(ql.WRITES_JOURNAL.match(text), text)
        for text in ('waitfor journal TR_DBHunt = 1 timeout 30', 'assert journal TR_DBHunt = 0', 'dbg quest TR_DBHunt'):
            self.assertFalse(ql.WRITES_JOURNAL.match(text), text)
        for _, text in stage_steps('hideout', HIDEOUT_MACRO):
            self.assertFalse(ql.WRITES_JOURNAL.match(text), text)


GYM_CONTRACT = ql.GYM_CONTRACT
GYM_MACRO = ROOT / 'tests' / 'macros' / (GYM_CONTRACT + '.awdbg')
# the doors of the way (Tribunal.esm references 10316 and 10779: the game's are 4194304 plus their own)
MANOR_DOOR, HALL_DOOR = 4204620, 4205083
NORTH_CELL = 'Old Mournhold: Moril Manor, North Building'
NORTH_AT = 'map %s, Interior, cell "%s"' % (ql.TR_NORTH, NORTH_CELL)
HALL_POINT = 'dbg goto point -113 657 -16 walk'     # the grid's point 2, past the hall's door: no grid joins it
PLACES[MANOR_DOOR] = ('door', 'in_db_door_oval', ql.TR_MANOR, None, None, '1543 328 128', None)
BEHIND[MANOR_DOOR] = (ql.TR_NORTH, '%s, local 14 41 4, facing N' % NORTH_AT)
PLACES[HALL_DOOR] = ('door', 'in_db_door_oval_02', ql.TR_NORTH, None, None, '-132 612 10', None)
ROOMS[ql.TR_NORTH] = NORTH_CELL
# the save db_hideout as rung 3 leaves it: the Manor District by the hideout marker, TR_DBHunt 1
HUNT_SAVED = {'map': ql.TR_MANOR, 'journal': dict(ARRIVED['journal'], TR_DBHunt=1), 'items': dict(ARRIVED['items'])}
# the skills the gym raises, as the level-1 character has them (a Nord Barbarian's start: the model's numbers)
GYM_SKILLS = {'axe': ('Axe', 45), 'block': ('Block', 35), 'athletics': ('Athletics', 35), 'unarmored': ('Unarmored', 15)}


class HuntGymRun(LevelRun):
    """LevelRun from the save db_hideout: the stats gym (engine/aga/src/aw_gym.c's lines: in, the log, the seed, the
    report, the state, back), each skill raise (aw_levelup.c: "Axe: 46, progress 0%; 1 raise; level progress 1/10"),
    dbg setattr, dbg setlvl (its sheet lines; SETS false: refused, the level kept), dbg restorestats; the door into the
    North Building (the model's door table), the hall's hinged door opened by the use (its done line), the straight
    walk to the grid's point 2; Dandras Vules, who attacks on the first walk to him, fought until his script greets the
    player (the window opens in the fight, which ends without the keys; WRITES: the greeting writes TR_DBHunt 100), his
    death after its Goodbye; his body emptied by dbg npcloot (CONTRACT: the contract on it, which writes 110)."""

    def __init__(self, sets=True, writes=True, contract=True, **kw):
        super().__init__(quest=GYM_CONTRACT, total=len(chain_lines(GYM_MACRO)), saved=HUNT_SAVED,
                         talks=((None, -1, []),), **kw)
        self.sets, self.writes, self.contract = sets, writes, contract
        self.skills = {k: list(v) for k, v in GYM_SKILLS.items()}
        self.walks, self.walking, self.dead, self.back = 0, False, False, None

    def command(self, text, n):
        g = self.game
        if text == 'dbg gym':
            self.back, g['map'] = g['map'], 'gym'
            return ['Gym: in the stats gym. dbg gym or F2: the menu; dbg gym leave: back with every gain.']
        m = re.match(r'^dbg gym (log on|seed|state) (\S+)$', text)
        if m:
            return [{'log on': 'Gym: logging to saves/gym-001.csv', 'seed': 'Gym: random seed %s (as aw_seed)',
                     'state': 'Gym state %%s: level %d, written to the log' % g['level']}[m.group(1)].replace(
                         '%s', m.group(2))]
        if text == 'dbg gym report':
            return ['Gym: since the entry: level 1 -> %d' % g['level'], '13 values differ']
        if text == 'dbg gym log off':
            return ['Gym: log closed']
        if text == 'dbg gym leave':
            g['map'] = self.back
            return ['Gym: back in %s; Security 5, level %d (dbg gym state compares).' % (self.back, g['level'])]
        m = re.match(r'^dbg levelup raise (\w+) 1$', text)
        if m:
            row = self.skills[m.group(1)]
            row[1] += 1
            g['progress'] += 1
            return ['%s: %d, progress 0%%; 1 raise; level progress %d/10' % (row[0], row[1], g['progress'])]
        if text.startswith('dbg setattr '):
            return ['dbg setattr: OK, 8 set (kind: debug intervention: the original console\'s Set<Attribute> on the '
                    'player)']
        sheet = '%s: level %d, health %s, magicka 106/106, fatigue 345/345; attributes Str 100 Int 53 Wil 63 Agi 94'
        if text == 'dbg setlvl 30':
            if not self.sets:
                return ['Usage: dbg setlvl N (1 to 83, the highest level the game\'s levelling reaches)']
            before = sheet % ('Before', g['level'], '80/80')
            g['level'], g['progress'] = 30, 0
            return [before, sheet % ('After', 30, '318/318')]
        if text == 'dbg restorestats':
            return [sheet % ('Before', g['level'], '300/318'), sheet % ('After', g['level'], '318/318')]
        if text in ('dbg view walk -111 587', 'dbg view walk -115 547'):
            return ['Walk to: reached.']
        if text == 'dbg interact ref %d walk path' % HALL_DOOR:   # the hinged door: opened, the player stays
            return ['interact: start: door in_db_door_oval_02, reference %d, base; by walk over the path grid' % HALL_DOOR,
                    'interact: done: door opened: in_db_door_oval_02 (reference %d); at %s, local -111 587 -16, facing '
                    'N; waypoint-assisted; route grid, 1 of 1 points walked, 0 seams, 0 side steps, 0 times round'
                    % (HALL_DOOR, NORTH_AT)]
        if text == 'dbg goto ref %d walk path' % HALL_DOOR:
            return ['goto: start: door in_db_door_oval_02, reference %d, base, map %s (Interior) at -132 612 10; by '
                    'walk over the path grid' % (HALL_DOOR, ql.TR_NORTH),
                    'goto: done: reached: in_db_door_oval_02 faced, 40 from the eye (use reach 48); at %s, local -112 '
                    '570 -16, facing N; waypoint-assisted; route grid, 6 of 6 points walked, 0 seams, 0 side steps, 0 '
                    'times round' % NORTH_AT]
        if text == HALL_POINT:
            return ['goto: start: point -113 657 -16, Interior, local units; by walk',
                    'goto: done: reached: point -113 657 -16 (walked 110 units in 2 s; 6 from it on the level, within '
                    'a route point\'s reach 28); at %s, local -113 657 -16, facing N; waypoint-assisted; route '
                    'straight' % NORTH_AT]
        start = 'goto: start: npc dandras vules, reference %d, base, map %s (Interior) at 1 801 -5; by walk over the ' \
                'path grid' % (ql.DANDRAS, ql.TR_NORTH)
        if text == 'dbg goto ref %d walk path' % ql.DANDRAS:
            self.walks += 1
            if self.walks == 1:      # aw_interact.c: the start line, the walk going on; he attacks on sight
                self.walking, g['hostile'] = True, True
                return [start]
            return [start, 'goto: done: reached: dandras vules faced, 40 from the eye (use reach 48); at %s, local -30 '
                    '790 -5, facing E; waypoint-assisted; route grid, 4 of 4 points walked, 0 seams, 0 side steps, 0 '
                    'times round' % NORTH_AT]
        if text == 'dbg goto stop':
            if not self.walking:
                return ['goto: nothing runs']
            self.walking = False
            return ['goto: done: failed: interrupted: dandras vules stopped by dbg goto stop; at %s, local -90 700 -16, '
                    'facing NE; waypoint-assisted; route grid, 2 of 4 points walked, 0 seams, 0 side steps, 0 times '
                    'round' % NORTH_AT]
        if text == 'dbg fightallhostiles once' and g.get('hostile'):
            # dandrasScript holds him at 50 health or less and greets the player: the window opens in the fight, which
            # holds for the keys and ends without them (aw_fight.c KEYS_WAIT); the greeting's result writes 100
            g['hostile'] = False
            g.update(screen='dialogue', speaker='Dandras Vules', speaker_ref=ql.DANDRAS)
            out = ['dbg fightallhostiles: enemy 1: Dandras Vules (reference %d, npc), 300 units away' % ql.DANDRAS,
                   'Event: Dialogue opened (by script dandrasScript on reference %d: ForceGreeting; speaker: Dandras '
                   'Vules, reference %d; greeting: INFO entry 2736297202775214789, topic Greeting 1; at %s, local -20 '
                   '790 -5, facing E)' % (ql.DANDRAS, ql.DANDRAS, NORTH_AT)]
            if self.writes:
                g['journal']['TR_DBHunt'] = 100
                out += hunt_journal(100)
            return out + ['dbg fightallhostiles: waiting for the game to have the keys (close the console or the '
                          'window)',
                          'dbg fightallhostiles: FAILED: the game never got the keys (the console or a window stayed '
                          'open) after 98.0 s: 1 enemy, 0 killed, 1 failed: 51 swings, 30 hits, 21 misses, 352 health '
                          'dealt, 140 taken, 6 blocked, 1 heals; once']
        if text == 'dbg autodialogue guided goodbye' and g['screen'] == 'dialogue' and g['speaker'] == 'Dandras Vules':
            g['screen'], self.dead = 'game', True
            return ['Autodialogue: guided, 1 step: button:goodbye',
                    'Autodialogue: conversation open (Dandras Vules), generation 1',
                    'Autodialogue step 1/1 button:goodbye: OK: the conversation closed',
                    'Autodialogue: done: OK (1 step, Dandras Vules)',
                    'Event: Death (id: dandras vules, reference %d)' % ql.DANDRAS]
        if text == 'dbg npcloot %d' % ql.DANDRAS and self.dead:
            items = ('bk_dbcontract',) if self.contract else ()
            out = ['dbg npcloot: Dandras Vules (reference %d, dandras vules), 40 units away; the limit 60 s' % ql.DANDRAS,
                   'dbg npcloot: Dandras Vules\'s body is open after 2.1 s']
            for i in items:
                g['items'][i] = g['items'].get(i, 0) + 1
                out.append('Event: Item added (id: %s, count 1, now %d)' % (i, g['items'][i]))
            if self.contract:
                g['journal']['TR_DBHunt'] = 110
                out += hunt_journal(110)
            return out + ['dbg npcloot: OK: Dandras Vules (reference %d) looted after 6.2 s: 0 swings, 0 hits, 0 '
                          'misses, 0 health dealt, 0 taken, 0 blocked, 0 heals; looted %d items (%d kinds); normal '
                          'play' % (ql.DANDRAS, len(items), len(items)),
                          'dbg npcloot: at %s, local -10 795 -5, facing E' % NORTH_AT]
        return super().command(text, n)

    def condition(self, cond, out):
        c = re.sub(r' (timeout|tries) [0-9.]+$', '', cond)
        if c in ('dead "dandras vules"', 'alive "dandras vules"'):
            ok = self.dead if c.startswith('dead') else not self.dead
            return ok, 'dandras vules: %s' % ('dead (dead count 1)' if self.dead else 'alive (dead count 0)')
        return super().condition(cond, out)


def hunt_gym(**kw):
    return HuntGymRun(**kw).log()


class HuntGymTests(unittest.TestCase):
    assertFails = AttackTests.assertFails

    def test_the_macros_stages_are_the_verdicts(self):
        marks = []
        for _, t in chain_lines(GYM_MACRO):
            m = re.match(r'^echo ladder ([a-z]+):', t)
            if m and (not marks or marks[-1] != m.group(1)):
                marks.append(m.group(1))
        self.assertEqual(marks, [s['id'] for s in ql.QUESTS[GYM_CONTRACT]['stages']])
        header = GYM_MACRO.read_text(encoding='utf-8')
        self.assertIn('#% start: save db_hideout from ' + HIDEOUT, header)
        self.assertIn('#% saves: db_contract_gym', header)
        self.assertIn('#% kind: gym-assisted', header)
        # a side run over the dbhunt row, never its rung
        row = [r for r in ql.TRIBUNAL_CHART if r['id'] == 'dbhunt'][0]
        self.assertEqual(row['side'], (GYM_CONTRACT,))
        self.assertNotIn(GYM_CONTRACT, row['rungs'])
        # the references of the way are the game's for the master's on the place rows (4194304 plus their own)
        rows = dict(re.findall(r'^#% place: map \S+ interior tribunal .* ref (\d+) object (.+)$', header, re.M))
        self.assertEqual({int(r) + 4194304 for r in rows}, {MANOR_DOOR, HALL_DOOR, ql.DANDRAS})
        self.assertIn('call quests/main/seg_door_leg manorroad 1 3 %d %s ' % (MANOR_DOOR, ql.TR_NORTH), header)

    def test_the_side_run_is_intervened_by_the_gym_never_passed(self):
        v, line = judge(hunt_gym())
        self.assertEqual(v.result(), 'INTERVENED', '\n'.join(v.lines()))
        self.assertIn('by gym-levelled', line)
        self.assertIn('; gym levelling: gym (level 30, Axe 88, Block 78, Athletics 78, Unarmored 44; level 30, '
                      'health 318/318', line)
        self.assertIn('the road 3 legs, 3 without a teleport', line)
        self.assertEqual(ml.run_kind({'ladder': line})[:2], ('assisted', 'gym-assisted'))
        # the gym's own shortcuts (its teleport there and back, the levels set) are named by the gym stage alone
        self.assertEqual({s for s, _, _, _ in v.intervened}, {'gym'})
        text = '\n'.join(v.lines())
        self.assertIn('Dandras Vules (reference %d)' % ql.DANDRAS, text)
        self.assertIn('bk_dbcontract on the body, taken', text)

    def test_the_level_not_set_fails_in_the_gym(self):
        self.assertFails(hunt_gym(sets=False), None, 'gym', '(stage gym, outside the ladder): step failed: waitfor line "After: level 30, "')

    def test_no_index_at_his_greeting_fails_the_fight(self):
        self.assertFails(hunt_gym(writes=False), None, 'dandras', '(stage dandras, outside the ladder): step failed: waitfor journal TR_DBHunt = 100')

    def test_no_contract_on_the_body_fails_the_search(self):
        self.assertFails(hunt_gym(contract=False), None, 'contract', '(stage contract, outside the ladder): step failed: waitfor journal TR_DBHunt = 110')

    def test_a_teleport_through_the_hall_fails_the_road(self):
        tele = [x.replace('waypoint-assisted', 'teleport-assisted') for x in HuntGymRun().command(HALL_POINT, 1)]
        self.assertFails(hunt_gym(change={(HALL_POINT, 1): {'out': tele}}), 2, 'manorroad',
                         'teleported where the walk is played')

    def test_a_search_without_its_item_never_passes(self):
        # the contract is no thrown weapon: a search stage with no 'without' fails when the item is not taken
        spec = [s for s in ql.QUESTS[GYM_CONTRACT]['stages'] if s['id'] == 'contract'][0]
        self.assertNotIn('without', spec)


JUMPS = ql.TR_JUMPS
JUMPS_MACRO = ROOT / 'tests' / 'macros' / (JUMPS + '.awdbg')


class HuntJumpsRun(LevelRun):
    """LevelRun from the save db_hideout at the Manor District's arrival: the jump loop as LevelRun plays it, the rest
    on the spot with no bed (dbg rest 8: the rest window's rest, aw_wait.c; its lines as the bed's without the bed's
    reach and name), each level-up box played with the pointer."""

    def __init__(self, **kw):
        super().__init__(quest=JUMPS, total=len(chain_lines(JUMPS_MACRO)), saved=HUNT_SAVED,
                         talks=((None, -1, []),), **kw)

    def command(self, text, n):
        if text == 'dbg rest 8':
            out = super().command('dbg rest 8 bed %d' % BED, n)
            return [t.replace(' in the bed', '').replace(BED_PLACE, '%s, local 53.6 22.5 253.1' % NORTH_AT)
                    for t in out if not t.startswith('dbg rest reach:')]
        return super().command(text, n)


def hunt_jumps(**kw):
    return HuntJumpsRun(**kw).log()


class HuntJumpsTests(unittest.TestCase):
    """The played levelling block's first rung (ql.TR_JUMPS): levels 2 to 9 by the player's own jumps at the Manor
    District's arrival, each level-up rested on the spot; played, never the gym, and no rung of the chart's rows."""
    assertFails = AttackTests.assertFails

    def test_the_macros_stages_are_the_verdicts(self):
        marks = []
        for _, t in chain_lines(JUMPS_MACRO):
            m = re.match(r'^echo ladder ([a-z]+):', t)
            if m and (not marks or marks[-1] != m.group(1)):
                marks.append(m.group(1))
        self.assertEqual(marks, [s['id'] for s in ql.QUESTS[JUMPS]['stages']])
        header = JUMPS_MACRO.read_text(encoding='utf-8')
        self.assertIn('#% start: save db_hideout from ' + HIDEOUT, header)
        self.assertIn('#% saves: hideout_jumps', header)
        lib = ml.Library(ROOT)
        self.assertIn(lib.get(JUMPS)['header']['kind'], ml.PLAYED_KINDS)
        # the gym never: no step of the entry or a macro it calls enters it, sets a level or raises a skill by hand
        steps = [t for _, t in chain_lines(JUMPS_MACRO)]
        self.assertFalse([t for t in steps if re.match(r'^(dbg gym|call gym/|dbg setlvl|dbg setattr|dbg levelup raise|'
                                                       r'dbg give|dbg tp)\b', t)])
        self.assertEqual(sum(t == '+jump' for t in steps), 8)
        self.assertEqual(sum(t == 'dbg rest 8' for t in steps), 8)
        row = [r for r in ql.TRIBUNAL_CHART if r['id'] == 'dbhunt'][0]
        self.assertEqual(row['levelling'][0], JUMPS)     # the block's first rung
        self.assertNotIn(JUMPS, row['rungs'] + row['side'])

    def test_the_levels_are_played(self):
        v, line = judge(hunt_jumps())
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertIn('skills trained in play: jumptwo (Acrobatics 15 to 25, ', line)
        self.assertIn('jumpnine (Acrobatics 85 to 95, ', line)
        self.assertNotIn('gym', line)

    def test_a_woken_rest_is_taken_again(self):
        v, line = judge(hunt_jumps(woken=('assassin',)))
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))

    def test_no_progress_never_reaches_the_rest(self):
        self.assertFails(hunt_jumps(gain=0), None, 'jumptwo',
                         '(stage jumptwo, outside the ladder): step failed: end (until line "(level-up due: rest)"')


GEAR_SOLD = ql.TR_GEAR_SOLD
GEAR_MACRO = ROOT / 'tests' / 'macros' / (GEAR_SOLD + '.awdbg')
# the road's doors (Tribunal.esm references 10315, 25557, 25107, 24400 and 20839: the game's are 4194304 plus their
# own), each with the room it stands in and the room behind it, as the model's door table holds them
GEAR_DOORS = (4204619, 4219861, 4219411, 4218704, 4215143)
for _ref, _oid, _room, _local, _behind, _cell, _there in (
        (4204619, 'door_cavern_doors10', ql.TR_MANOR, '649 1390 -168', ql.TR_BAZAAR_SEWERS,
         'Old Mournhold: Bazaar Sewers', '752 1968 -10'),
        (4219861, 'in_m_sewer_trapdoor_01', ql.TR_BAZAAR_SEWERS, '688 -559 -112', 'ri547dd8c80e',
         'Mournhold, Great Bazaar', '757 -850 98'),
        (4219411, 'ex_mh_pav_gate_door', 'ri547dd8c80e', '-135 -666 109', 'ri1122b892ad',
         'Mournhold, Plaza Brindisi Dorom', '766 400 66'),
        (4218704, 'ex_mh_pav_gate_door', 'ri1122b892ad', '-793 431 81', 'ri896f24c5df', 'Mournhold, Godsreach',
         '-626 -58 40'),
        (4215143, 'ex_mh_door_02', 'ri896f24c5df', '0 -440 108', ql.TR_CRAFTSMEN, 'Mournhold, Craftsmen\'s Hall',
         '-1 2 -12')):
    PLACES[_ref] = ('door', _oid, _room, None, None, _local, None)
    BEHIND[_ref] = (_behind, 'map %s, Interior, cell "%s", local %s, facing N' % (_behind, _cell, _there))
    ROOMS[_behind] = _cell
BOLS = 4219995     # Bols Indalen, Tribunal.esm reference 25691
PLACES[BOLS] = ('npc', 'bols indalen', ql.TR_CRAFTSMEN, None, None, '20 355 -25', None)
# the three assassins where the master places them (map local units)
BODY_AT = {4218865: '784 96 198', 4218866: '750 54 197', 4219096: '1035 941 -181'}
ASSASSIN = 'Dark Brotherhood Apprentice'      # db_assassin1c, the leveled list's one entry of level 1
# the save hideout_jumps as the block's first rung leaves it: the Manor District's arrival, TR_DBHunt 1, level 9, the
# ladder's purse, the Dark Brotherhood armour worn since rung 0 (one of each piece)
JUMPS_SAVED = {'map': ql.TR_MANOR, 'journal': dict(HUNT_SAVED['journal']),
               'items': dict(HUNT_SAVED['items'], gold_001=saved_gold(GEAR_SOLD), **{p: 1 for p in ql.TR_DB_GEAR})}


class GearSoldRun(LevelRun):
    """LevelRun from the save hideout_jumps at level 9: the district's three assassins of the stage bodies walked to
    (DEAD: the ones lying dead already, whose bodies dbg npcloot empties; one alive refuses the search, attacks, and dbg
    npcattack fights him and empties his body; SHORT: bodies whose cuirass is gone), each body's Take All an Item added
    line a piece (aw_events.c); the road's five doors (the model's door table); Bols Indalen's Barter page (the
    model's barter: his record's terms and gold, the armour's values); the purse read by getitemcount."""

    def __init__(self, dead=(4218865, 4218866, 4219096), short=(), **kw):
        super().__init__(quest=GEAR_SOLD, total=len(chain_lines(GEAR_MACRO)), saved=JUMPS_SAVED,
                         talks=((None, -1, []),), **kw)
        self.game['level'] = 9
        self.dead = set(dead)
        self.bodies = {r: [p for p in ql.TR_DB_GEAR if not (r in short and p == 'darkbrotherhood cuirass')]
                       for r in ql.TR_DB_BODIES}

    @staticmethod
    def at(ref):
        return 'at map %s, Interior, cell "Old Mournhold: Manor District", local %s, facing E 090 P:0' % (
            ql.TR_MANOR, BODY_AT[ref])

    def take(self, ref):
        """The Take All of REF's body: an Item added line a piece, the body emptied; (the lines, the count)."""
        out = []
        for p in self.bodies[ref]:
            self.game['items'][p] = self.game['items'].get(p, 0) + 1
            out.append('Event: Item added (id: %s, count 1, now %d)' % (p, self.game['items'][p]))
        n, self.bodies[ref] = len(self.bodies[ref]), []
        return out, n

    def command(self, text, n):
        g = self.game
        m = re.match(r'^dbg (goto ref|npcloot|npcattack) (\d+)( walk path| limit 300)?$', text)
        ref = int(m.group(2)) if m else None
        if ref not in ql.TR_DB_BODIES:
            if text in ('dbg goto status', 'dbg goto stop'):
                return ['goto: nothing runs']
            return super().command(text, n)
        if m.group(1) == 'goto ref':
            return ['goto: start: npc db_assassin1c, reference %d, base, map %s (Interior) at %s; by walk over the '
                    'path grid' % (ref, ql.TR_MANOR, BODY_AT[ref]),
                    'goto: done: reached: db_assassin1c faced, 40 from the eye (use reach 48); %s; waypoint-assisted; '
                    'route grid, 12 of 12 points walked, 0 seams, 0 side steps, 0 times round' % self.at(ref)]
        if m.group(1) == 'npcloot':
            if ref not in self.dead:    # aw_fight.c start: the search refused; he attacks on sight (Fight 100)
                g['hostile'] = True
                return ['dbg npcloot: REFUSED: reference %d is not dead' % ref]
            items, k = self.take(ref)
            return (['dbg npcloot: %s (reference %d, db_assassin1c), 40 units away; the limit 60 s' % (ASSASSIN, ref),
                     'dbg npcloot: %s\'s body is open after 2.1 s' % ASSASSIN] + items +
                    ['dbg npcloot: OK: %s (reference %d) looted after 6.2 s: 0 swings, 0 hits, 0 misses, 0 health '
                     'dealt, 0 taken, 0 blocked, 0 heals; looted %d items (%d kinds); normal play' % (ASSASSIN, ref, k, k),
                     'dbg npcloot: %s' % self.at(ref)])
        if ref in self.dead:
            return ['dbg npcattack: REFUSED: reference %d is dead already (dbg npcloot searches it)' % ref]
        self.dead.add(ref)
        g['hostile'] = False
        items, k = self.take(ref)
        return (['dbg npcattack: %s (reference %d, db_assassin1c), 120 units away; the limit 300 s' % (ASSASSIN, ref),
                 'Event: Death (id: db_assassin1c, reference %d)' % ref] + items +
                ['dbg npcattack: OK: %s (reference %d) looted after 31.0 s: 21 swings, 14 hits, 7 misses, 64 health '
                 'dealt, 22 taken, 3 blocked, 0 heals; looted %d items (%d kinds); normal play' % (ASSASSIN, ref, k, k),
                 'dbg npcattack: %s' % self.at(ref)])


def gear_sold(**kw):
    return GearSoldRun(**kw).log()


class GearSoldTests(unittest.TestCase):
    """The played levelling block's second rung (ql.TR_GEAR_SOLD): the district's assassins fought or found dead and
    their bodies emptied, the walk to the Craftsmen's Hall, their armour sold to Bols Indalen with the purse read before
    and after; played, never the gym, and no rung of the chart's rows."""
    assertFails = AttackTests.assertFails

    def test_the_macros_stages_are_the_verdicts(self):
        marks = []
        for _, t in chain_lines(GEAR_MACRO):
            m = re.match(r'^echo ladder ([a-z]+):', t)
            if m and (not marks or marks[-1] != m.group(1)):
                marks.append(m.group(1))
        self.assertEqual(marks, [s['id'] for s in ql.QUESTS[GEAR_SOLD]['stages']])
        header = GEAR_MACRO.read_text(encoding='utf-8')
        self.assertIn('#% start: save hideout_jumps from ' + JUMPS, header)
        self.assertIn('#% saves: db_gear_sold', header)
        self.assertIn(ml.Library(ROOT).get(GEAR_SOLD)['header']['kind'], ml.PLAYED_KINDS)
        steps = [t for _, t in chain_lines(GEAR_MACRO)]
        self.assertFalse([t for t in steps if re.match(r'^(dbg gym|call gym/|dbg setlvl|dbg setattr|dbg levelup raise|'
                                                       r'dbg give|dbg tp|player->additem)\b', t)])
        row = [r for r in ql.TRIBUNAL_CHART if r['id'] == 'dbhunt'][0]
        self.assertEqual(row['levelling'][:2], (JUMPS, GEAR_SOLD))     # the block's first two rungs
        self.assertNotIn(GEAR_SOLD, row['rungs'] + row['side'])
        # the place rows' references are the game's for the master's (4194304 plus their own)
        rows = re.findall(r'^#% place: map \S+ interior tribunal .* ref (\d+) object ', header, re.M)
        self.assertEqual({int(r) + 4194304 for r in rows}, set(ql.TR_DB_BODIES) | set(GEAR_DOORS) | {BOLS})
        self.assertEqual([int(x) for x in re.findall(r'^call quests/main/seg_door_leg bazaarroad \d 5 (\d+) ',
                                                     header, re.M)], list(GEAR_DOORS))
        self.assertEqual([int(x) for x in re.findall(r'^call quests/tribunal/seg_tr_db_body bodies \d 3 (\d+) ',
                                                     header, re.M)], sorted(ql.TR_DB_BODIES))
        # every piece sold three times, the cheapest first (each trade raises his disposition for the next)
        sold = [re.match(r'^dbg barter sell "([^"]+)" 3$', t).group(1) for t in steps if t.startswith('dbg barter sell')]
        self.assertEqual(tuple(sold), ql.TR_DB_GEAR)
        self.assertEqual([SOLD[p][1] for p in sold], sorted(SOLD[p][1] for p in sold))
        # the purse read on each side of the sales, in the sale's stage
        sale = [t for _, t in stage_steps('gearsale', GEAR_MACRO)]
        reads = [i for i, t in enumerate(sale) if t == 'player->getitemcount gold_001']
        sells = [i for i, t in enumerate(sale) if t.startswith('dbg barter sell')]
        self.assertTrue(reads[0] < sells[0] and reads[-1] > sells[-1], sale)

    def test_the_gear_is_sold_and_the_purse_rises_by_the_sales(self):
        v, line = judge(gear_sold())
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertIn('the road 5 legs, 5 without a teleport', line)
        paid = sum(sum(each) for _, _, each in stage_sales(GEAR_SOLD, 'gearsale'))
        start = saved_gold(GEAR_SOLD)
        text = '\n'.join(v.lines())
        self.assertIn('the purse read %d before the first sale and %d after the last, %d gold more, the sales\' sum'
                      % (start, start + paid, paid), text)
        self.assertEqual(text.count('found dead and emptied: dbg npcloot: OK: '), 3)
        for p in ql.TR_DB_GEAR:
            self.assertIn('%s 3' % p, text)
        self.assertNotIn('gym', line)

    def test_one_alive_is_fought_after_his_attack(self):
        v, line = judge(gear_sold(dead=(4218865, 4218866)))
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        text = '\n'.join(v.lines())
        self.assertIn('reference 4219096 (%s), fought and emptied: dbg npcattack: OK: ' % ql.TR_DB_BODIES[4219096],
                      text)

    def test_a_body_whose_ok_line_names_another_fails_the_bodies(self):
        out = [x.replace('(reference 4218865)', '(reference 4218866)')
               for x in GearSoldRun().command('dbg npcloot 4218865', 1)]
        self.assertFails(gear_sold(change={('dbg npcloot 4218865', 1): {'out': out}}), None, 'bodies',
                         'names reference 4218865')

    def test_too_few_pieces_fails_the_bodies(self):
        self.assertFails(gear_sold(short=(4219096,)), None, 'bodies', 'darkbrotherhood cuirass 2 of 3')

    def test_a_teleported_leg_fails_the_road(self):
        m = GearSoldRun()
        m.game['map'] = 'ri547dd8c80e'
        tele = [x.replace('waypoint-assisted', 'teleport-assisted')
                for x in m.command('dbg interact ref 4219411 auto path', 1)]
        self.assertFails(gear_sold(change={('dbg interact ref 4219411 walk path', 1): {'out': tele}}), 2, 'bazaarroad',
                         'teleported where the walk is played')

    def test_the_purse_unread_after_the_sales_fails_the_sale(self):
        m = GearSoldRun()
        reads = [i for i, (_, t) in enumerate(m.steps) if t == 'player->getitemcount gold_001']
        del m.steps[reads[1]]      # the read after the last sale (the next is the kept stage's)
        self.assertFails(m.log(), None, 'gearsale', 'is not read before the first sale and after the last')

    def test_a_purse_risen_by_another_sum_fails_the_sale(self):
        low = {('player->getitemcount gold_001', 2): {'out': ['getitemcount gold_001 -> 5']}}
        self.assertFails(gear_sold(change=low), None, 'gearsale', 'the player\'s purse rose by ')


TRAINED = ql.TR_TRAINED
TRAINED_MACRO = ROOT / 'tests' / 'macros' / (TRAINED + '.awdbg')
# the road's doors (Tribunal.esm references 25695 and 20840) and the trainer (18048): the game's are 4194304 plus theirs
OUT_DOOR, GUAR_DOOR, BAKH = 4219999, 4215144, 4212352
GUAR_CELL = 'Mournhold, The Winged Guar'
PLACES[OUT_DOOR] = ('door', 'in_mh_door_01', ql.TR_CRAFTSMEN, None, None, '0 -36 0', None)
BEHIND[OUT_DOOR] = ('ri896f24c5df', 'map ri896f24c5df, Interior, cell "Mournhold, Godsreach", local 0 -398 86, facing N')
PLACES[GUAR_DOOR] = ('door', 'ex_mh_door_02', 'ri896f24c5df', None, None, '275 -187 101', None)
BEHIND[GUAR_DOOR] = (ql.TR_WINGED_GUAR, 'map %s, Interior, cell "%s", local 1 -5 -10, facing N' % (
    ql.TR_WINGED_GUAR, GUAR_CELL))
ROOMS[ql.TR_WINGED_GUAR] = GUAR_CELL
PLACES[BAKH] = ('npc', 'bakh gro-sham', ql.TR_WINGED_GUAR, None, None, '-120 -44 -89', None)
LESSON = 'dbg autodialogue guided service:training row:light_armor'
# the save db_gear_sold as the block's second rung leaves it: by Bols Indalen, TR_DBHunt 1, level 9, the armour's gold
GEAR_SAVED = {'map': ql.TR_CRAFTSMEN, 'journal': dict(HUNT_SAVED['journal']),
              'items': dict(HUNT_SAVED['items'], gold_001=saved_gold(TRAINED))}


class TrainedRun(LevelRun):
    """LevelRun from the save db_gear_sold at level 9: the road's two doors (the model's door table) and Godsreach's two
    points (the model's road point), Bakh gro-Sham's conversation opened by the use (the model's npc place), dbg time
    (aw_wait.c report_time: the model's clock, from 14:00), and the guided run of his Training row and the Light Armor
    row (aw_autodial_rules.c: the service's OK line, the row's steps, the lesson's OK line): the price as his page asks
    it (the model's asked with fare: iTrainingMod times the base through AW_DialBarterOffer; MARKUP gold more), the gold
    taken, the skill up by one, two hours on the clock, the conversation ended. BASE the player's Light Armor at the
    first lesson (the model's TRAINED_FROM)."""

    def __init__(self, base=None, markup=0, **kw):
        super().__init__(quest=TRAINED, total=len(chain_lines(TRAINED_MACRO)), saved=GEAR_SAVED,
                         talks=((None, -1, []),), **kw)
        self.game['level'] = 9
        self.skill = TRAINED_FROM[(TRAINED, 'lessons')] if base is None else base
        self.markup, self.clock = markup, 14 * 60

    def command(self, text, n):
        g = self.game
        if text == 'dbg time':   # aw_wait.c report_time
            day, minute = divmod(self.clock, 1440)
            return ['Time %02d:%02d, %d Second Seed, 3E 427 (%02d/05/427, day/month/year)' % (
                minute // 60, minute % 60, 2 + day, 2 + day)]
        if text != LESSON:
            return super().command(text, n)
        price = asked('bakh gro-sham', TRAINING_MOD * self.skill, fare=True) + self.markup
        label, gold = 'Light Armor - %dgp' % price, g['items'].get('gold_001', 0)
        g['items']['gold_001'], g['screen'] = gold - price, 'game'
        self.clock += 120
        out = ['Autodialogue: guided, 2 steps: service:training row:light armor',
               'Autodialogue: conversation open (Bakh gro-Sham), generation 1',
               'Autodialogue step 1/2 service:training: OK: service "Training" chosen, the conversation still open, '
               'generation 2',
               'Autodialogue step 2/2 row:light armor: "%s" at 202 69 104 8, generation 2: pointer 160 100 to 254 73'
               % label,
               'Autodialogue step 2/2 row:light armor: lit under the pointer at 254 73 (Dial hover: list row 2 %s), '
               'generation 2: press' % label,
               'Autodialogue step 2/2 row:light armor: release',
               'Autodialogue step 2/2 row:light armor: OK: trained "%s": skill %d to %d, gold %d to %d (%d paid), 2.0 '
               'hours passed, the conversation closed, generation 3' % (label, self.skill, self.skill + 1, gold,
                                                                          gold - price, price),
               'Autodialogue: done: OK (2 steps, Bakh gro-Sham)']
        self.skill += 1
        g['progress'] += 1
        return out


def trained(**kw):
    return TrainedRun(**kw).log()


class TrainedTests(unittest.TestCase):
    """The played levelling block's third rung (ql.TR_TRAINED): on foot to The Winged Guar, five lessons of Light Armor
    paid to Bakh gro-Sham, his Training page's row picked by its name, the price the original's, the purse and the clock
    read around each; played, never the gym, and no rung of the chart's rows."""
    assertFails = AttackTests.assertFails

    def test_the_macros_stages_are_the_verdicts(self):
        marks = []
        for _, t in chain_lines(TRAINED_MACRO):
            m = re.match(r'^echo ladder ([a-z]+):', t)
            if m and (not marks or marks[-1] != m.group(1)):
                marks.append(m.group(1))
        self.assertEqual(marks, [s['id'] for s in ql.QUESTS[TRAINED]['stages']])
        header = TRAINED_MACRO.read_text(encoding='utf-8')
        self.assertIn('#% start: save db_gear_sold from ' + GEAR_SOLD, header)
        self.assertIn('#% saves: light_armor_trained', header)
        self.assertIn(ml.Library(ROOT).get(TRAINED)['header']['kind'], ml.PLAYED_KINDS)
        steps = [t for _, t in chain_lines(TRAINED_MACRO)]
        self.assertFalse([t for t in steps if re.match(r'^(dbg gym|call gym/|dbg setlvl|dbg setattr|dbg levelup raise|'
                                                       r'dbg give|dbg tp|player->additem)\b', t)])
        # the row is picked by its name: no pointer position worked out by the macro
        self.assertFalse([t for t in steps if t.startswith('dbg pointer')])
        row = [r for r in ql.TRIBUNAL_CHART if r['id'] == 'dbhunt'][0]
        self.assertEqual(row['levelling'], (JUMPS, GEAR_SOLD, TRAINED))
        self.assertNotIn(TRAINED, row['rungs'] + row['side'])
        rows = re.findall(r'^#% place: map \S+ interior tribunal .* ref (\d+) object ', header, re.M)
        self.assertEqual({int(r) + 4194304 for r in rows}, {BOLS, OUT_DOOR, GUAR_DOOR, BAKH})
        self.assertEqual([int(x) for x in re.findall(r'^call quests/main/seg_door_leg guarroad \d 4 (\d+) ', header,
                                                     re.M)], [OUT_DOOR, GUAR_DOOR])
        spec = [s for s in ql.QUESTS[TRAINED]['stages'] if s['id'] == 'lessons'][0]
        self.assertEqual(len(re.findall(r'^call quests/tribunal/seg_tr_lesson \d %d$' % spec['lessons'], header, re.M)),
                         spec['lessons'])
        # each lesson: the purse and the clock read on each side of the guided run of the Training row and the row
        lesson = [t for _, t in stage_steps('lessons', TRAINED_MACRO)]
        self.assertEqual(lesson.count(LESSON), spec['lessons'])
        at = [i for i, t in enumerate(lesson) if t == LESSON]
        for k, i in enumerate(at):
            gap = lesson[at[k - 1] if k else 0:i]
            self.assertIn('player->getitemcount gold_001', gap)
            self.assertIn('dbg time', gap)
            self.assertIn('dbg interact ref %d walk path' % BAKH, gap)
        tail = lesson[at[-1]:]
        self.assertIn('player->getitemcount gold_001', tail)
        self.assertIn('dbg time', tail)

    def test_the_rate_is_the_originals_price(self):
        # iTrainingMod times the base through Bakh gro-Sham's barter offer toward the preset character, at every base
        # his page can teach from (his Light Armor is 86)
        for base in range(1, 86):
            self.assertEqual(asked('bakh gro-sham', TRAINING_MOD * base, fare=True), ql.TR_TRAIN_RATE * base, base)

    def test_the_lessons_are_paid_and_the_hours_pass(self):
        v, line = judge(trained())
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertIn('the road 4 legs, 4 without a teleport', line)
        base = TRAINED_FROM[(TRAINED, 'lessons')]
        cost = sum(asked('bakh gro-sham', TRAINING_MOD * (base + k), fare=True) for k in range(5))
        self.assertIn('paid training played: lessons (5 lessons of Light Armor from %d to %d by bakh gro-sham for %d '
                      'gold)' % (base, base + 5, cost), line)
        text = '\n'.join(v.lines())
        self.assertEqual(text.count('the clock 14:00 to 16:00') + text.count('the clock 16:00 to 18:00'), 2)
        self.assertNotIn('gym', line)
        # the ledger counts the lessons at the page's prices
        rows = dict(ladder_gold(TRAINED))[TRAINED]
        self.assertIn(('lessons', -cost, '5 lessons of Light Armor from %d by bakh gro-sham at %d to %d' % (
            base, ql.TR_TRAIN_RATE * base, ql.TR_TRAIN_RATE * (base + 4))), rows)

    def test_a_price_not_the_originals_fails_the_lessons(self):
        self.assertFails(trained(markup=5), None, 'lessons', 'lesson 1 of 5: 305 gold for base 20, not the original\'s '
                                                             '300')

    def test_the_purse_unread_after_the_last_lesson_fails_the_lessons(self):
        # between two lessons the read before the next is the read after the one before; after the last, only its own
        m = TrainedRun()
        at = [i for i, (_, t) in enumerate(m.steps) if t == LESSON][-1]
        reads = [i for i, (_, t) in enumerate(m.steps) if t == 'player->getitemcount gold_001' and i > at]
        del m.steps[reads[0]]
        self.assertFails(m.log(), None, 'lessons', 'lesson 5 of 5: the purse is not read before and after it')

    def test_a_purse_down_by_another_sum_fails_the_lessons(self):
        low = {('player->getitemcount gold_001', 3): {'out': ['getitemcount gold_001 -> 5']}}
        self.assertFails(trained(change=low), None, 'lessons', 'lesson 1 of 5: the purse read ')

    def test_a_clock_short_of_the_hours_fails_the_lessons(self):
        early = {('dbg time', 2): {'out': ['Time 14:30, 2 Second Seed, 3E 427 (02/05/427, day/month/year)']}}
        self.assertFails(trained(change=early), None, 'lessons', '30 minutes, not the 2 hours a lesson passes')

    def test_another_row_trained_fails_the_lessons(self):
        out = [x.replace('Light Armor', 'Sneak') for x in TrainedRun().command(LESSON, 1)]
        self.assertFails(trained(change={(LESSON, 1): {'out': out}}), None, 'lessons', 'trained Sneak, not Light Armor')

    def test_a_row_not_found_fails_the_lessons(self):
        greyed = ['Autodialogue: guided, 2 steps: service:training row:light armor',
                  'Autodialogue: done: FAILED step 2/2 row:light armor: TARGET NOT FOUND: expected row:light armor, '
                  'shown but greyed: "Light Armor - 360gp" costs more than the player\'s gold (generation 2, pointer 160 '
                  '100)']
        self.assertFails(trained(change={(LESSON, 5): {'out': greyed}}), None, 'lessons', 'TARGET NOT FOUND')


class SparTests(unittest.TestCase):
    """The measuring spars of the levelling target (ql.TR_SPARS): each from the save db_hideout, the character's own
    weapon and the Dark Brotherhood armour put on with the inventory window's keys, the sheet set in the stats gym, ten
    rounds at the ring with the bounty read before and after every spar; a measure only: debug-intervention, no
    verdict, no stage, never a row's rung or side run."""

    def test_each_spar_measures_and_never_counts(self):
        lib = ml.Library(ROOT)
        rungs = {n for r in ql.TRIBUNAL_CHART for n in r['rungs'] + tuple(r.get('side', ()))}
        self.assertEqual([s[1] for s in ql.TR_SPARS], ['dandras vules', 'goblin_warchief1', 'armion', 'yarnar'])
        for name, ident, level, weapon in ql.TR_SPARS:
            e = lib.get(name)
            self.assertEqual(e['header']['kind'], 'debug-intervention', name)
            self.assertEqual(ml.kind_class(e['header']['kind']), 'assisted')
            self.assertNotIn(name, ql.QUESTS)
            self.assertNotIn(name, rungs)
            header = (ROOT / 'tests' / 'macros' / (name + '.awdbg')).read_text(encoding='utf-8')
            self.assertIn('#% start: save db_hideout from ' + HIDEOUT, header)
            steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (name + '.awdbg'))]
            spars = [i for i, t in enumerate(steps) if t.startswith('dbg gym spar ')]
            self.assertEqual([steps[i] for i in spars], ['dbg gym spar "%s" rounds 10' % ident], name)
            for i in spars:
                self.assertEqual(steps[i - 1], 'assert bounty = 0', name)
                self.assertIn('assert bounty = 0', steps[i + 1:i + 4], name)
            # the gear first, then the gym and the sheet of the model's line
            self.assertIn('dbg inventory equip "%s"' % weapon, steps)
            self.assertLess(steps.index('dbg inventory equip "%s"' % weapon), steps.index('dbg gym'))
            self.assertIn('dbg setlvl %d' % level, steps)
            self.assertLess(steps.index('dbg setlvl %d' % level), spars[0])
            self.assertEqual(steps[-2:], ['assert bounty = 0', 'assert health > 0'])

    def test_the_goblins_weapon_is_the_ladders_own(self):
        """The warchiefs resist normal weapons: the goblins row names the weapon that hits them, bought by a played
        stage of the base ladder and put on by the inventory window's keys."""
        w = [r for r in ql.TRIBUNAL_CHART if r['id'] == 'goblins'][0]['weapon']
        self.assertIs(w, ql.TR_GOBLIN_WEAPON)
        entry, stage = w['bought']
        spec = [s for s in ql.QUESTS[entry]['stages'] if s['id'] == stage][0]
        self.assertEqual((spec['kind'], spec['item']), ('buy', w['item']))
        lib = ml.Library(ROOT)
        self.assertIn(lib.get(entry)['header']['kind'], ml.PLAYED_KINDS)
        self.assertEqual(lib.get(w['equip'])['header']['kind'], 'full-gameplay')
        steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (w['equip'] + '.awdbg'), args=(w['item'],))]
        self.assertEqual(steps[:2], ['assert item "silver war axe" >= 1', 'dbg inventory equip "silver war axe"'])
        warchief = [s for s in ql.TR_SPARS if s[1] == 'goblin_warchief1'][0]
        self.assertEqual(warchief[3], w['item'])


class TribunalChartTests(unittest.TestCase):
    def test_the_chart_rows_hold_what_the_rungs_set(self):
        rows = {r['id']: r for r in ql.TRIBUNAL_CHART}
        self.assertEqual(len(rows), len(ql.TRIBUNAL_CHART))
        known = {(q.lower(), i) for r in ql.TRIBUNAL_CHART for q, ids in r['journals'] for i in ids}
        for r in ql.TRIBUNAL_CHART:
            for name in r['rungs']:
                self.assertIn(name, ql.QUESTS)
                self.assertTrue(name.startswith('quests/tribunal/'), name)
        for name, spec in ql.QUESTS.items():
            if not name.startswith('quests/tribunal/'):
                continue
            set_here = {(s['journal'][0].lower(), s['journal'][1]) for s in spec['stages'] if s.get('journal')}
            self.assertLessEqual(set_here, known, name)
            self.assertTrue(any(name in r['rungs'] + r.get('side', ()) + r.get('levelling', ())
                                for r in ql.TRIBUNAL_CHART), name)
        # a row's side runs are gym-assisted entries, never its rungs (tools/macro_library.py ASSISTED_KINDS)
        lib = ml.Library(ROOT)
        for r in ql.TRIBUNAL_CHART:
            for name in r.get('side', ()):
                self.assertNotIn(name, r['rungs'])
                self.assertEqual(lib.get(name)['header']['kind'], 'gym-assisted', name)
        # TR_DBAttack as the master writes it (Tribunal.esm, read on v0.0.76-dev2): 40 has no setter, 100 finishes
        self.assertEqual(rows['dbattack']['journals'], (('TR_DBAttack', (10, 20, 30, 40, 50, 60, 100)),))
        self.assertEqual(ql.TRIBUNAL_REFERENCE[0], 'Tribunal:Main Quest')


if __name__ == '__main__':
    unittest.main()
