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
"""
import re
import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / p) for p in ('tests', 'src', 'tools')]
from quest_ladder_data import (BED, BED_PLACE, BEHIND, BRIBES, BRIBES_PAID, LLEVULE_SKULL, PLACES,  # noqa: E402
                               ROOMS, ROOT, STRIDER_ROWS, LevelRun, SafeRun, StriderRun, chain_lines, judge, ledger,
                               saved_gold, script_lines)
import quest_ladder as ql  # noqa: E402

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
    TR_DBAttack 10), read dead by his record id; his body emptied by dbg npcloot's Take All, the dart among it when
    DART (the dart's own script then writes TR_DBAttack 20)."""

    def __init__(self, rests=('full', 'dream', 'assassin'), dart=True, **kw):
        super().__init__(quest=ATTACK, total=len(chain_lines(MACRO)), saved=SAVED, **kw)
        self.rests, self.dart, self.dead = list(rests), dart, False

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
                    'Event: Death (id: db_assassin1b, reference %d)' % KEY] + self.journal(10)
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
            self.assertTrue(any(name in r['rungs'] for r in ql.TRIBUNAL_CHART), name)
        # TR_DBAttack as the master writes it (Tribunal.esm, read on v0.0.76-dev2): 40 has no setter, 100 finishes
        self.assertEqual(rows['dbattack']['journals'], (('TR_DBAttack', (10, 20, 30, 40, 50, 60, 100)),))
        self.assertEqual(ql.TRIBUNAL_REFERENCE[0], 'Tribunal:Main Quest')


if __name__ == '__main__':
    unittest.main()
