# SPDX-License-Identifier: GPL-3.0-only
"""An actor's fight sheet and its record (ACTOR-HEALTH-STATES-74; FIGHT-START-HEALS-HURT-RESIDENT-74, H1, H2).

An NPC's or creature's health, magicka, fatigue and death are its live record's; a fight works on a copy, the fight
slot's sheet (engine/aga/src/aw_actorhealth.h "THE FIGHT SHEET"). Before this change a fight started from whatever
sheet its caller had read: the player's blow, his shot, his harmful spell, sight and a resumed fight read the actor
table's row, so a hurt resident got its full health, magicka and fatigue back when a fight started; only a script's
StartCombat, a crime and an ally's join copied the record first. The sheet reached the record once a frame only while
someone fought the player (a fight between two actors that both lived never did), and a slot let go in the same frame
as a blow, a place left or a fighter past the slot limit lost the blow.

The behaviour runs natively through the real combat layer (aw_combat.c) and the real module (aw_actorhealth.c),
around the combat fixture's synthetic server, with the script host's own frame sync cut out of aw_mwhost.c (file-static
in an engine file too large to link alone) into a slice tests/aga_fight_sheet_test.c includes. AMIWIND_RUNTIME_SOURCE
selects another engine tree: against the engine before the change (the v0.0.74-dev7 line, and the actor health
module's first step without the sheet) the fixture builds and fails at its checks C1-C5, C7, C8, H1 and H2a-H2e.

dbg actorstate (aw_actorhealth_dbg.c) runs on the same fixture: its readout of a resident out of and in a fight reads
the record and the sheet directly and changes neither (D1); its trace gives a line for every fight sheet load and
store with its reason (engage, frame, release, death, all), a frame's store only when it changed the record or is
the first after a load; off, the default, nothing is traced. The engine before it has no such command: the checks
D1-D3 are not run there.

A spell's effects on a fighter reach its sheet (MAGIC-ACTOR-MAGICKA-NOT-LOWERED-74, E1-E8): the script host's step of
one actor's effects (npc_effects_step, with record_onto_sheet, cut from aw_mwhost.c into the same slice) after each
frame's store. Before it the step changed the record alone, which the next frame's store wrote over: a fighter's Damage
or Absorb of its magicka or fatigue took nothing, and a Drain's end gave nothing back (in v0.0.74-dev6 the gym partner's
magicka read 16 before, during and after every such cast). Against that engine the fixture runs the old loop's own body
for the step and fails at E2-E6 and E8.

The hours of a rest, a wait, a training, a paid ride or a jail stay age every actor's effects near the player
(REST-HOURS-NPC-EFFECTS-NOT-RUN-75, R1-R6): AW_MwscriptEffectsAdvance and npc_effects_rest cut from aw_mwhost.c, run as
AW_RestPass runs them, 3600 / 30 seconds an hour. Before it only the player's effects aged: in v0.0.75-dev9 a summoner's
60-second summon still fought after a training's two hours. Against the engine before it (750b692df) the fixture fails
at R2, R3, R5 and R6."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
COMPILER = os.environ.get('CC') or shutil.which('cc') or shutil.which('gcc')
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))


def function(text, head):
    """The C definition starting at HEAD, to its closing brace at column 0."""
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


SYNC_FROM = 'static int compare_edicts(const void *a,const void *b){'
SYNC = 'static void actors_from_fights(void){'
ONTO = 'static void record_onto_sheet(edict_t *e,const aw_actor_t *a){'
STEP = 'static int npc_effects_step(edict_t *e,aw_actor_t *a,uint32_t owner,float dt){'
REST = 'static unsigned long rest_passes,rest_aged,rest_far;\nstatic int npc_effects_rest(float seconds){'
ADVANCE = 'void AW_MwscriptEffectsAdvance(float seconds){'


def sync_slice(text):
    """from_fighter, and everything from compare_edicts to the end of actors_from_fights (the frame's sync and, on an
    engine before v0.0.74, its gate fights_dead_unread), cut unchanged; then, where the engine has them, record_onto_sheet
    and npc_effects_step (one actor's effects' step, MAGIC-ACTOR-MAGICKA-NOT-LOWERED-74), with AW_NPC_EFFECTS_STEP
    defined so the fixture does not give its own; then the hours' step of the effects, AW_MwscriptEffectsAdvance, and
    where the engine has it (REST-HOURS-NPC-EFFECTS-NOT-RUN-75) the others' step it runs, npc_effects_rest with its
    counters."""
    end = text.index('\n}\n', text.index(SYNC)) + 3
    step = ''
    if STEP in text:
        step = '#define AW_NPC_EFFECTS_STEP 1\n' + function(text, ONTO) + function(text, STEP)
    if REST in text:
        step += function(text, REST)
    return ('/* cut from aw_mwhost.c by tests/test_fight_sheet.py */\n'
            + function(text, 'static void from_fighter(aw_actor_t *a,const aw_fighter_t *f){')
            + text[text.index(SYNC_FROM):end] + step + function(text, ADVANCE))


def compile_and_run(test):
    with tempfile.TemporaryDirectory(prefix='amiwind-fightsheet-') as tmp:
        tmp = Path(tmp)
        native.tree_project_version().generate_native(ROOT / 'VERSION', tmp)
        (tmp / 'fight_sync_slice.c').write_text(
            sync_slice((SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')), encoding='utf-8')
        exe = tmp / 'check'
        names = ['aw_combat.c', 'aw_combat_rules.c', 'aw_move_rules.c', 'aw_npcpath.c', 'mathlib.c', 'aw_anim.c',
                 'aw_cast_rules.c', 'aw_effects.c', 'aw_format.c', 'aw_debuguse.c']
        if (SRC / 'aw_actorhealth.c').exists():
            names.append('aw_actorhealth.c')
        if (SRC / 'aw_actorhealth_dbg.c').exists():
            names.append('aw_actorhealth_dbg.c')
        cmd = [COMPILER, '-fsanitize=undefined', '-fno-sanitize-recover=all', '-DAW_ANIM_HOST_TEST',
               '-DAW_ACTORHEALTH_HOST_FIELDS', '-std=gnu89', '-ffunction-sections', '-fdata-sections',
               '-include', str(ROOT / 'tests/aga_test_files.h'), '-Wl,--gc-sections', '-I' + str(tmp),
               '-I' + str(SRC), '-I' + str(ROOT / 'tests'), str(ROOT / 'tests/aga_fight_sheet_test.c'),
               *[str(SRC / n) for n in names], str(ROOT / 'tests/aga_hook_stubs.c'), '-lm', '-o', str(exe)]
        built = subprocess.run(cmd, capture_output=True, text=True)
        test.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        return subprocess.run([str(exe)], cwd=tmp, capture_output=True, text=True, timeout=120)


_RUN = {}


def fixture_run(test):
    """The fixture built and run once for the module's native tests."""
    if 'run' not in _RUN:
        _RUN['run'] = compile_and_run(test)
    return _RUN['run']


CHECKS = (
    'PASS  C1 the player\'s blow: the fight starts from the record (magicka 40, health 63 at most)',
    'PASS  C2 the player\'s shot: the fight starts from the record (magicka 40, health under 63 after the hit)',
    'PASS  C3 sight: the fight starts from the record',
    'PASS  C4 the player\'s harmful spell: health 55 from the spell, magicka 40 and fatigue 150 from the record',
    'PASS  C5 a resumed fight starts from the record',
    'PASS  C6 control: StartCombat (the host\'s own copy) starts from the record',
    'PASS  C7 an actor engaged again keeps its fight\'s health (50), not the table\'s',
    'PASS  C8 a record marked dead starts no fight',
    'PASS  C9 its body\'s slot is laid',
    'PASS  C10 a start reads the record and writes nothing to it',
    'PASS  H1 one frame\'s sync carries both fighters\' health to their records',
    'PASS  H2a a blow then a disengage in the same frame: the record keeps it (40)',
    'PASS  H2b a blow then a place left: the record keeps it (41)',
    'PASS  H2c a blow then a save: the record the save copies holds it (42), the fight goes on',
    'PASS  H2d a killing blow then its slot taken past the limit: the record is dead, once',
    'PASS  H2e a death reaches the record at once, before any frame\'s sync',
    'PASS  H2f the next frame\'s sync does not count it again',
    'PASS  D1 the readout in a fight leaves the record and the sheet as they were',
    'PASS  D2 trace on sets the trace',
    'PASS  D3 trace off clears it (the default)',
    'PASS  E1 control: out of a fight, Damage Magicka 5 for 3 s takes 15 from the record (40 to 25)',
    'PASS  E2 a fighter\'s Damage Magicka 5 for 3 s takes 15 (40 to 25), on its sheet and its record',
    'PASS  E3 a fighter\'s Absorb Magicka 4 for 2 s takes 8 (40 to 32)',
    'PASS  E4 a fighter\'s Damage Magicka stops at 0, never below',
    'PASS  E5 a fighter\'s Drain Magicka 10 for 2 s: 30 while it runs, back to 40 at its end',
    'PASS  E6 a fighter\'s Drain Magicka 50 for 2 s: -10 while it runs, back to 40 at its end',
    'PASS  E7 control: a fighter\'s Damage Health 5 for 2 s takes 10 (63 to 53)',
    'PASS  E8 a fighter\'s Damage Fatigue 10 for 2 s takes 20 (150 to 130)',
    'PASS  R1 control: the player\'s own effects age once by the two hours (Light 20 s ended, Night Eye 300 s runs on)',
    'PASS  R2 the summoner beside the player: his Calm Humanoid 20 s has ended with the training\'s two hours',
    'PASS  R3 his Summon Skeletal Minion 60 s has ended too (the summon goes at the next frame)',
    'PASS  R4 an actor beyond the actors processing range keeps its Calm (not aged)',
    'PASS  R5 a Calm of 600 s runs on after the two hours (240 s) and ends after three hours more (360 s)',
    'PASS  R6 a dead actor\'s effects go with the hours',
)
NUMBER = r'[\d.]+'
DBG_LINES = (
    # out of a fight: the record (63 of 94), no slot, the entity's own field 0 (never filled for an actor)
    r'actorstate 1003 record health 63\.0 of 94\.0 magicka 40\.0 of 112\.0 fatigue 150\.0 of 208\.0 dead 0 died 0 '
    r'changed 1 combat 0',
    r'actorstate 1003 entity 3 aw_npc mevil molor "Mevil Molor" at 200 0 0 health field 0\.0 deadflag 0',
    r'actorstate 1003 slot 0 none \(not fighting\)',
    r'actorstate 1003 reading dead 0 alive 1 hurt 1 share 67',
    # its package as a script reads it: travel (1) while it lives
    r'actorstate 1003 package 1 done 0, a script reads 1',
    r'actorstate trace on',
    # the fight's start: the incoming sheet is the table's, the sheet the record's
    r'actorstate trace 1003 t [\d.]+ load: incoming sheet 94\.0 112\.0 208\.0 \| record 63\.0 of 94\.0 magicka '
    r'40\.0 fatigue 150\.0 of 208\.0 -> sheet 63\.0 of 94\.0 magicka 40\.0 fatigue 150\.0 of 208\.0',
    r'actorstate 1003 slot 1 sheet health 63\.0 of 94\.0 magicka 40\.0 fatigue 150\.0 of 208\.0 dead 0',
    # the spell's 50: the first frame's store carries it
    r'actorstate trace 1003 t [\d.]+ store frame \(the first after its load\): sheet 50\.0 of 94\.0 magicka 40\.0 '
    r'fatigue [\d.]+ dead 0 \| record 63\.0 40\.0 150\.0 dead 0 -> 50\.0 40\.0 [\d.]+ dead 0',
    r'actorstate trace 1003 t [\d.]+ store release: sheet 50\.0 of 94\.0 magicka 40\.0 fatigue [\d.]+ dead 0 \| '
    r'record 50\.0 40\.0 [\d.]+ dead 0 -> 50\.0 40\.0 [\d.]+ dead 0',
    r'actorstate trace 1004 t [\d.]+ store death: sheet 0\.0 of 94\.0 magicka 40\.0 fatigue [\d.]+ dead 1 \| '
    r'record 63\.0 40\.0 150\.0 dead 0 -> 0\.0 40\.0 [\d.]+ dead 1',
    r'actorstate trace 1005 t [\d.]+ store all: sheet 63\.0 of 94\.0 magicka 40\.0 fatigue [\d.]+ dead 0 \| record '
    r'63\.0 40\.0 150\.0 dead 0 -> 63\.0 40\.0 [\d.]+ dead 0',
    r'actorstate 1004 slot 2 sheet health 0\.0 of 94\.0 magicka 40\.0 fatigue [\d.]+ of 208\.0 dead 1',
    r'actorstate 1004 reading dead 1 alive 0 hurt 1 share 0',
    # dead: none (-1), whatever the ambient tables hold
    r'actorstate 1004 package 1 done 0, a script reads -1',
    r'actorstate counts frame \d+ \| reads \d+ hits \d+ searches \d+ notable \d+ \| records made by the reading 0 \(by a read 0, '
    r'by a fight 0\) by the scripts 0 \(by a read 0\) \| sheets loaded \d+ none \d+ dead \d+ stored \d+ changed '
    r'\d+ \| fights loaded \d+ stored \d+ refused \d+',
    r'actorstate trace off',
)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER, 'a host C compiler is required')
class FightSheetNativeTests(unittest.TestCase):
    def test_every_start_from_the_record_and_every_last_blow_kept(self):
        run = fixture_run(self)
        for line in CHECKS:
            with self.subTest(check=line[6:9].strip()):
                self.assertIn(line, run.stdout, run.stdout + run.stderr)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn('VERDICT: 37 passed, 0 failed', run.stdout)

    def test_dbg_actorstate_reads_directly_and_traces_every_load_and_store(self):
        run = fixture_run(self)
        lines = [l for l in run.stdout.splitlines() if l.startswith('actorstate')]
        for pattern in DBG_LINES:
            with self.subTest(pattern=pattern[:40]):
                self.assertTrue(any(re.fullmatch(pattern, l) for l in lines), pattern + '\n' + '\n'.join(lines))
        # the frame's store of an unchanged sheet is not shown: one frame line for 1003, the second frame silent
        self.assertEqual(sum(' store frame' in l for l in lines if l.startswith('actorstate trace 1003 ')), 1)
        # off: the fight started after it is not traced
        self.assertFalse([l for l in lines if l.startswith('actorstate trace 1006 ')])


class FightSheetWiringTests(unittest.TestCase):
    """The boundaries the native fixture drives by their first step: the engine's own callers make that step."""

    def test_every_fight_start_takes_the_record_in_the_one_engage(self):
        combat = code('aw_combat.c')
        engage = function(combat, 'int AW_CombatEngage(edict_t *e,const aw_fighter_t *fighter,const char *layout) {')
        load = engage.index('aw_combat_sheet_load(e,&start)')
        self.assertLess(engage.index('s=&slots[i];}'), load)                   # the slot chosen first
        self.assertLess(load, engage.index('memset(s,0,sizeof(*s));s->e=e;s->f=start;'))
        self.assertIn('if(s->e==e)sheet_store(s,"engage");', engage)                     # engaged again: its newer values first
        self.assertEqual(combat.count('memset(s,0,sizeof(*s));s->e=e;'), 1, 'every slot is taken in AW_CombatEngage')
        host = code('aw_mwhost.c')
        self.assertIn('aw_combat_sheet_load=AW_ActorSheetLoad;aw_combat_sheet_store=AW_ActorSheetStore;', host)

    def test_every_slot_let_go_stores_its_sheet_first(self):
        combat = code('aw_combat.c')
        release = function(combat, 'static void release(slot_t *s) {')
        self.assertLess(release.index('sheet_store(s,"release");'), release.index('memset('))
        self.assertEqual(combat.count('aw_combat_actor_died('), 1, 'a death reaches the change list only by actor_died')
        died = function(combat, 'static void actor_died(slot_t *s) {')
        self.assertLess(died.index('sheet_store(s,"death");'), died.index('aw_combat_actor_died(s->e);'))
        # the place unloads: the fights stored before anything is captured; the slots are emptied after it
        leave = function(code('aw_save.c'), 'int AW_SaveLeave(void)\n{')
        self.assertLess(leave.index('AW_CombatSheetsStore();'), leave.index('AW_SaveCapture();'))
        # a save: the fights stored before the records are copied
        export = function(code('aw_mwhost.c'), 'static int actor_records_export(aw_ledger_t *l){')
        self.assertLess(export.index('AW_CombatSheetsStore();'), export.index('AW_ActorStateRecordsCopy('))
        # a capture (a place left, a room's tick, an actor let go by the actor window): a fighter's sheet first
        actors = (SRC / 'aw_actors.c').read_text(encoding='utf-8', errors='replace')
        capture = actors[actors.index('\tint state = AW_CombatSlotState (e, NULL), dead;'):]
        self.assertLess(capture.index('AW_ActorSheetSync (e);'), capture.index('AW_ActorVitals (e, &v);'))

    def test_the_frame_sync_has_no_gate_on_the_players_fights(self):
        sync = function(code('aw_mwhost.c'), SYNC)
        self.assertNotIn('AW_CombatHostiles()', sync)
        self.assertNotIn('fights_dead_unread', code('aw_mwhost.c'))
        self.assertIn('AW_ActorSheetStore(e,f);', sync)

    def test_every_effect_step_on_a_fighter_reaches_its_sheet(self):
        """MAGIC-ACTOR-MAGICKA-NOT-LOWERED-74: the fixture runs npc_effects_step after the frame's store; the engine runs
        them in that order every frame, the step is the one place the actors' effects tick, and the landing and the step
        both end with record_onto_sheet."""
        host = code('aw_mwhost.c')
        tick = function(host, 'static void npc_effects_tick(float dt){')
        self.assertIn('npc_effects_step(e,a,owners[i],dt);', tick)
        self.assertNotIn('AW_EffectsTick(', tick)
        step = function(host, STEP)
        self.assertLess(step.index('AW_EffectsTick(a,dt)'), step.index('AW_CombatSpellHit('))
        self.assertLess(step.index('AW_CombatSpellHit('), step.index('record_onto_sheet(e,a);'))
        self.assertIn('record_onto_sheet(target,a);', function(host, 'int AW_MwscriptLandFrom('))
        # the frame's order, read from the one call of actors_from_fights (the effect pool's bound may stand between
        # it and the effects' tick: AW_EffectsBounded, the cvar aw_fx_bound)
        frame = host[host.index('    actors_from_fights();\n'):]
        self.assertEqual(host.count('    actors_from_fights();\n'), 1)
        self.assertLess(frame.index('actors_from_fights();'), frame.index('if(AW_EffectsCount()){'))
        self.assertLess(frame.index('if(AW_EffectsCount()){'), frame.index('npc_effects_tick(dt);'))

    def test_every_hour_passed_ages_the_others_effects(self):
        """REST-HOURS-NPC-EFFECTS-NOT-RUN-75: the fixture runs AW_MwscriptEffectsAdvance (R1-R6); every path that passes
        hours runs it once an hour with the hour's seconds (the rest window, AW_RestPass for the training, the paid ride
        and the jail), and the others' step is the frame's own (npc_effects_step) within OpenMW's actors processing
        range, 7168 original units (1792 local)."""
        host = code('aw_mwhost.c')
        advance = function(host, ADVANCE)
        self.assertIn('npc_effects_rest(seconds);', advance)
        self.assertIn('(p=player_record()) && AW_EffectsTick(p,seconds)', advance)   # the player's as before
        rest = function(host, REST)
        self.assertIn('const float range=1792.0f;', rest)
        self.assertIn('npc_effects_step(e,a,owners[i],seconds);', rest)
        self.assertIn('if(a->flags&AWL_DEAD){AW_EffectsForget(owners[i]);continue;}', rest)
        self.assertNotIn('AW_EffectsTick(', rest)
        wait = code('aw_wait.c')
        self.assertEqual(wait.count('AW_MwscriptEffectsAdvance(3600.0f/timescale.value);'), 2)   # the window, AW_RestPass
        self.assertIn('AW_RestPass(2,0);', code('aw_dialwin.c'))                                 # the training
        self.assertIn('AW_RestPass(jail.days*24,1);', code('aw_crime.c'))                         # the jail
        self.assertIn('AW_RestPass(travel_hours[i]>720?720:travel_hours[i],1);', code('aw_scene.c'))   # the ride

    def test_the_training_session_reads_the_summon_cast_anew_after_the_hours(self):
        """DISPOSITION-MAGIC-IN-PLAY-75, REST-HOURS-NPC-EFFECTS-NOT-RUN-75: Qorwynn's spell list (Morrowind.esm) holds
        Summon Skeletal Minion, and the original's fighter rates a summon above his other effects only while none of
        his summons is out (OpenMW spellpriority.cpp rateEffect 577-586, rateSpell 159-162; aw_cast_rules.c the same).
        So once the training's two hours have ended the first summon and the Calm, the fight that comes back opens
        with the summon cast anew, and his summon effect then reads 1, the new one's (the v0.0.75-dev11 run: "geteffect
        sEffectSummonSkeletalMinion -> 1" after "Qorwynn's Summon Skeletal Minion is cast"). The session asked for 0 and
        stopped there; it now reads that cast after the training's mark and the effect at 1."""
        rules = code('aw_cast_rules.c')
        self.assertIn('for(k=102;k<=142;k++)if(AW_EffectSummon(k) && has_on(c,0,k)>0)return 0;\n        rating=3;', rules)
        self.assertIn('if((ranges&(1<<AW_RANGE_SELF)) && c->active(c->ctx,0,row))return 0;', rules)
        lines = [x.strip() for x in (ROOT / 'tests/macros/mechanics/training/calm_qorwynn_training.session').read_text(
            encoding='utf-8').splitlines() if x.strip() and not x.lstrip().startswith('#')]
        back = lines.index('saw 60 Qorwynn attacks on sight')
        # read from the mark set before the training is bought (the key that buys it comes after that mark)
        mark = max(i for i in range(back) if lines[i] == 'mark')
        self.assertEqual(lines[mark + 1], 'key Return')
        self.assertEqual(lines[back + 1], 'saw 30 Summon Skeletal Minion is cast')
        self.assertNotIn('mark', lines[mark + 1:back + 1])
        checks = {lines[i]: lines[i + 1] for i in range(back, len(lines) - 1) if lines[i].startswith('cmd qorwynn->')}
        self.assertEqual(checks, {'cmd qorwynn->GetEffect sEffectCalmHumanoid': 'saw 5 sEffectCalmHumanoid -> 0',
                                  'cmd qorwynn->GetEffect sEffectSummonSkeletalMinion':
                                  'saw 5 sEffectSummonSkeletalMinion -> 1'})
        # the rest of the session still runs to its end: the gold and the skill after the training
        self.assertIn('saw 5 getitemcount gold_001 -> 232', lines[back:])
        self.assertIn('saw 5 getenchant -> 6', lines[back:])

    def test_the_hooks_are_declared_by_their_users(self):
        header = (SRC / 'aw_combat.h').read_text(encoding='utf-8')
        for name in ('aw_combat_sheet_load', 'aw_combat_sheet_store', 'AW_CombatSheetsStore', 'AW_CombatSheetCounts'):
            self.assertNotIn(name, header)       # aw_combat.h is keyed by the CHIM world stage


if __name__ == '__main__':
    unittest.main()
