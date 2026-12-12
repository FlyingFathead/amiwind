# SPDX-License-Identifier: GPL-3.0-only
"""The stats gym (STATS-GYM-73, DBG-GYM-KITS-73; docs/STATS_GYM.md).

The engine side read as source: the gym is entered and left as the same character, its hooks cost one pointer test
each while it is off, its driver goes through the game's own paths (the strike key's pick and probe, the use key's
open) and never works out a result itself, its log writes no float through the C library, its New Game reset is
registered, and the room the image step builds matches the engine's numbers. The reference model
(tools/gym_reference.py) passes a log made by the rules and fails each deliberately broken one: a result against its
roll, a missing or extra skill use, a wrong progress gain, a wrong chance, a biased roll stream, a state that changed on
the way back, a cut log; no log and missing game values are UNVERIFIED, never a pass. The room compiles where the BSP
tools are (ERICW_BIN)."""
import math
import os
import random
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import gym_reference as ref  # noqa: E402

SRC = ROOT / 'engine/aga/src'
TOOLS = Path(os.environ['ERICW_BIN']) if os.environ.get('ERICW_BIN') else None


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


VALUES = {'gmst': {'fPickLockMult': -1.0, 'fTrapCostMult': 0.0, 'fFatigueBase': 1.25, 'fFatigueMult': 0.5,
                   'fMajorSkillBonus': 0.75, 'fMinorSkillBonus': 1.0, 'fMiscSkillBonus': 1.25,
                   'fSpecialSkillBonus': 0.8},
          'skills': {'18': {'specialization': 2, 'use': [2.0, 1.0, 0.0, 0.0]}}}
CLASS_SKILLS = [8, 18, 22, 21, 23, 24, 20, 19, 17, 4]   # Security (18) at an odd place: a major skill


def make_log(tries=400, seed=7, level=10, bias=0, mode='gym', fatigue=(300.0, 300.0)):
    """A gym log as the engine writes it, its numbers made by the rules (the reference's, written out again here)."""
    rng = random.Random(seed)
    lines = ['# AWGYM1,stats gym log', '# engine,v0.0.73-test', '# image,test', '# tag,unit', '# seed,7,dbg gym seed',
             '# setting,fPickLockMult,-1.000000', '# class,test_class,2,' + ' '.join(map(str, CLASS_SKILLS))]
    seq = [0]

    def row(kind, *fields):
        seq[0] += 1
        lines.append(','.join([kind, str(seq[0]), '%.4f' % (seq[0] / 1000.0), mode] + [str(f) for f in fields]))

    def state(tag, checksum, security, progress):
        row('state', tag, 1, 0, checksum, '40 40 40 40 40 40 40 40', ' '.join(['5'] * 18 + [str(security)] + ['5'] * 8),
            '%.6f' % progress, '100.0', '50.0', '300.0')
    skill, progress, uses_left = 15, 0.0, 25
    state('enter', '0000aaaa', skill, progress)
    term = 1.25 - 0.5 * (1 - fatigue[0] / fatigue[1])
    for _ in range(tries):
        chance = (0.2 * 40 + 0.1 * 40 + skill) * 1.0 * term - level
        roll = min(99, max(0, rng.randrange(100) - bias))
        result = 'impossible' if chance <= 0 else 'success' if roll <= chance else 'fail'
        row('try', 'pick', 'aw_gym_pick_apprentice_01', '1.0000', uses_left, 25, 16776960, level, '', 0,
            '40.000', '40.000', '%.3f' % skill, '%.6f' % term, '%.3f' % fatigue[0], '%.3f' % fatigue[1],
            '%.5f' % chance, roll, result)
        uses_left = uses_left - 1 if uses_left > 1 else 25
        if result == 'success':
            if skill >= 100:
                row('skilluse', 18, 1, '1.000', skill, '%.6f' % progress, skill, '%.6f' % progress, -1, 1)
                continue
            need = (skill + 1) * 0.75 * 0.8                                  # major, and Stealth is the class's own
            before, after = progress, progress + 1.0 / need
            raised = after >= 1
            skill, progress = (skill + 1, 0.0) if raised else (skill, after)
            row('skilluse', 18, 1, '1.000', skill - raised, '%.6f' % before, skill, '%.6f' % progress, int(raised), 1)
    state('leave', '0000bbbb', skill, progress)
    row('event', 'leave', 'back to seyda_neen, with a comma')
    state('back', '0000bbbb', skill, progress)
    state('reload', '0000bbbb', skill, progress)
    lines.append('# end,0000bbbb,%d' % (len(lines) + 1))
    return '\n'.join(lines) + '\n'


class Reference(unittest.TestCase):
    def judge(self, text):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'gym-001.csv'
            path.write_text(text, encoding='utf-8', newline='\n')
            return ref.judge(path, VALUES)

    def test_a_log_made_by_the_rules_passes(self):
        report = self.judge(make_log())
        self.assertEqual(report['verdict'], 'pass', report)
        self.assertEqual(report['mechanical']['faults'], 0)
        self.assertGreater(report['mechanical']['successes'], 20)
        self.assertEqual(report['mechanical']['successes'], report['mechanical']['skilluses'])
        self.assertEqual([c['check'] for c in report['persistence']['checks']], ['leave = back', 'back = reload'])
        self.assertEqual(report['gym_world']['verdict'], 'unverified')        # no try at a real lock in this log

    def test_a_result_against_its_roll_fails(self):
        text = make_log()
        bad = re.sub(r'^(try,.*,)(\d+),fail$', lambda m: m.group(1) + m.group(2) + ',success', text, count=1, flags=re.M)
        self.assertNotEqual(bad, text)
        self.assertEqual(self.judge(bad)['mechanical']['verdict'], 'fail')

    def test_a_missing_skill_use_fails(self):
        text = make_log()
        bad = re.sub(r'^skilluse,.*\n', '', text, count=1, flags=re.M)
        report = self.judge(bad)
        self.assertEqual(report['mechanical']['verdict'], 'fail')
        self.assertTrue(any('without its skill use' in f for f in report['mechanical']['first_faults']))

    def test_a_wrong_progress_gain_fails(self):
        text = make_log()

        def tenth(m):
            return '%s%.6f%s' % (m.group(1), float(m.group(2)) * 1.1 + 0.001, m.group(3))
        bad = re.sub(r'^(skilluse,(?:[^,]*,){9})([0-9.]+)(,0,1)$', tenth, text, count=1, flags=re.M)
        self.assertNotEqual(bad, text)
        self.assertEqual(self.judge(bad)['mechanical']['verdict'], 'fail')

    def test_a_wrong_chance_fails(self):
        text = make_log(level=10)
        bad = text.replace(',10,,0,40.000', ',30,,0,40.000', 1)                # the lock level logged is not the one used
        self.assertNotEqual(bad, text)
        self.assertEqual(self.judge(bad)['mechanical']['verdict'], 'fail')

    def test_a_tool_that_spends_no_use_fails(self):
        bad = make_log().replace(',aw_gym_pick_apprentice_01,1.0000,24,', ',aw_gym_pick_apprentice_01,1.0000,25,', 1)
        self.assertEqual(self.judge(bad)['mechanical']['verdict'], 'fail')

    def test_a_biased_roll_stream_fails_the_statistics_only(self):
        report = self.judge(make_log(tries=1500, bias=12))
        self.assertEqual(report['mechanical']['verdict'], 'pass')
        self.assertEqual(report['statistical']['verdict'], 'fail')
        self.assertEqual(report['verdict'], 'fail')

    def test_a_changed_state_on_the_way_back_fails(self):
        text = make_log()
        lines = text.split('\n')
        at = next(i for i, line in enumerate(lines) if line.startswith('state,') and ',back,' in line)
        lines[at] = lines[at].replace('0000bbbb', '0000cccc')
        report = self.judge('\n'.join(lines))
        self.assertEqual(report['persistence']['verdict'], 'fail')
        self.assertEqual(report['verdict'], 'fail')

    def test_a_cut_log_fails_and_no_log_is_unverified(self):
        text = make_log()
        cut = text[:text.index('# end,')]
        self.assertEqual(self.judge(cut)['integrity']['verdict'], 'fail')
        self.assertEqual(ref.judge(Path('/nonexistent/gym-404.csv'), VALUES)['verdict'], 'unverified')
        self.assertEqual(self.judge('not a log\n')['verdict'], 'unverified')
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'gym-001.csv'
            path.write_text(text, encoding='utf-8')
            self.assertEqual(ref.judge(path, {'gmst': {}, 'skills': {}})['verdict'], 'unverified')

    def test_tired_tries_use_the_fatigue_term(self):
        self.assertEqual(self.judge(make_log(fatigue=(75.0, 300.0)))['verdict'], 'pass')
        self.assertAlmostEqual(ref.fatigue_term(VALUES['gmst'], 0.4, 0.5), 1.25)   # a maximum under 1 counts as full

    def test_the_plan_sizes_a_run(self):
        self.assertEqual(ref.plan(None, 0.05), math.ceil(3.29 ** 2 * 0.25 / 0.0025))
        self.assertEqual(ref.plan(0.2, 0.05), math.ceil(3.29 ** 2 * 0.16 / 0.0025))
        self.assertEqual(ref.success_probability(23.75), 0.24)
        self.assertEqual(ref.success_probability(0), 0.0)
        self.assertEqual(ref.success_probability(150), 1.0)


class Engine(unittest.TestCase):
    def test_built_and_registered(self):
        self.assertIn('aw_gym.c', (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))
        self.assertIn('AW_CycleItemsInit();AW_GymInit();', code('aw_debug.c'))
        gym = code('aw_gym.c')
        self.assertIn('Cmd_AddCommand("aw_gym",command);', gym)
        self.assertIn('AW_ResetRegister("gym",gym_reset,gym_digest);', gym)
        # the settings a New Game puts back (pace) are reset and in the digest
        reset = gym[gym.index('static void gym_reset('):]
        self.assertIn('pace=1;', reset[:reset.index('\n}\n')])
        digest = gym[gym.index('gym_digest('):]
        self.assertIn('=pace;', digest[:digest.index('\n}\n')])
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('PLAYTESTING|gym|aw_gym|', catalogue)
        self.assertIn('`dbg gym`', (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))

    def test_off_costs_one_pointer_test_a_hook(self):
        self.assertIn('if(!aw_security_try)return;', code('aw_security.c'))
        self.assertIn('if(aw_levelup_use_seen)aw_levelup_use_seen(', code('aw_levelup.c'))
        self.assertIn('if(aw_gym_spawn)aw_gym_spawn(p);', code('aw_scene.c'))
        self.assertEqual(code('aw_animkit.c').count('if(aw_gym_frame)aw_gym_frame();'), 2)
        self.assertIn('aw_gym_key && aw_gym_key(key)', code('keys.c'))
        self.assertIn('if(!t)return aw_trap_extra?aw_trap_extra(reference):NULL;', code('aw_hinged_door.c'))
        self.assertIn('if(aw_inventory_gym_item && !strncmp(id,"aw_gym_",7))', code('aw_inventory.c'))
        gym = code('aw_gym.c')
        init = gym[gym.index('void AW_GymInit(void){'):]
        self.assertNotIn('chain()', init)                                    # the game's hooks chained at a visit only
        self.assertNotRegex(init, r'aw_\w+=(gym_spawn|frame|gym_key|on_try|on_use|box_trap|gym_item|own_rows);')
        arm = gym[gym.index('static void arm(void){'):gym.index('void AW_GymInit(void){')]
        for hook, when in (('aw_gym_spawn', 'session'), ('aw_gym_key', 'session'), ('aw_trap_extra', 'session'),
                           ('aw_inventory_gym_item', 'session'), ('aw_focus_own_rows', 'session'),
                           ('aw_gym_frame', 'listen'), ('aw_security_try', 'listen'), ('aw_levelup_use_seen', 'listen')):
            self.assertRegex(arm, r'%s=%s\?\w+:NULL;' % (hook, when))
        self.assertIn('int listen=wo.on || log_file;', arm)
        for where in ('log_on', 'log_off', 'workout_start', 'world_start', 'workout_end', 'session_end', 'enter',
                      'gym_reset'):
            body = gym[gym.index('static void %s(' % where):]
            body = body[:body.index('\n}\n')]
            self.assertIn('arm();', body, where)

    def test_the_driver_goes_through_the_games_own_paths(self):
        gym = code('aw_gym.c')
        self.assertIn('AW_SecurityStrike();', gym)
        self.assertIn('"aw_placed container %u open"', gym)
        for rule in ('AW_SecurityPickChance', 'AW_SecurityProbeChance', 'AW_SecurityRoll', 'AW_Roll(',
                     'AW_LevelupSkillUsed', 'AW_LevelupRequirement', 'AW_LevelupUse('):
            self.assertNotIn(rule, gym)                                      # the gym never works out a result
        self.assertIn('int AW_SecurityStrike(void){return tool_strike();}', code('aw_security.c'))
        security = code('aw_security.c')
        self.assertLess(security.index('tried(it,t,0,s,roll,r,0);'), security.index('AW_LevelupUse(SKILL_SECURITY,USE_PICK_LOCK,1)'))
        self.assertLess(security.index('tried(it,t,1,s,roll,r,cost);'), security.index('AW_LevelupUse(SKILL_SECURITY,USE_DISARM_TRAP,1)'))

    def test_sound_parity_every_action_asks_for_its_sound(self):
        security = code('aw_security.c')
        self.assertIn('sound_at(r==AW_SEC_SUCCESS?S_OPEN:S_OPEN_FAIL,t->origin);', security)
        self.assertIn('sound_at(r==AW_SEC_SUCCESS?S_DISARM:S_DISARM_FAIL,t->origin);', security)
        self.assertIn('if(aw_trap_sound)aw_trap_sound(reference,1);', code('aw_hinged_door.c'))
        self.assertIn('if(aw_container_locked){', code('aw_inventory.c'))
        from prepare_security import SOUNDS
        for pair in (('open', 'Open Lock'), ('open_fail', 'Open Lock Fail'), ('disarm', 'Disarm Trap'),
                     ('disarm_fail', 'Disarm Trap Fail'), ('locked_chest', 'LockedChest')):
            self.assertIn(pair, SOUNDS)

    def test_the_log_is_written_without_c_library_floats_and_flushed_per_frame(self):
        gym = code('aw_gym.c')
        self.assertIn('Q_vsnprintf(line,sizeof(line),format,ap)', gym)
        self.assertNotRegex(gym, r'[^_]vsnprintf\(|[^_]sscanf\(')
        self.assertIn('"%s/gym-%03d.csv"', gym)
        self.assertIn('if(wo.on)workout_frame();\n    log_flush();', gym)
        joined = re.sub(r'"\s*\n\s*"', '', gym)                               # the C string literals joined
        for name, columns in ref.COLUMNS.items():                             # the engine's header names the same columns
            self.assertIn('"# columns,%s,%s\\n"' % (name, ','.join(columns)), joined)

    def test_kits_are_gym_copies_and_taken_out(self):
        gym = code('aw_gym.c')
        self.assertIn('snprintf(name,sizeof(name),"Gym: %.80s",out->name);', gym)
        self.assertIn('out->value=0;', gym)
        for why in ('clean("leave");', 'clean("reset");', 'session_end("left",1);'):
            self.assertIn(why, gym)

    def test_the_room_matches_the_engine(self):
        from build_gym import BOX, BOX_REF, STATION
        header = (SRC / 'aw_gym.h').read_text(encoding='latin-1')
        self.assertIn('#define AW_GYM_BOX_REF %du' % BOX_REF, header)
        centre = [(BOX[0][i] + BOX[1][i]) // 2 for i in range(3)]
        for axis, value in zip('XYZ', centre):
            self.assertRegex(header, r'#define AW_GYM_BOX_%s \(?%d\)?\n' % (axis, value))
        for axis, value in zip('XYZ', STATION):
            self.assertRegex(header, r'#define AW_GYM_STATION_%s \(?%d\)?\n' % (axis, value))
        self.assertEqual(float(BOX_REF), BOX_REF)
        self.assertLess(BOX_REF, 1 << 24)                                     # exact as an entity field
        self.assertGreaterEqual(BOX_REF, 3 << 22)                             # above every master's references
        build = (ROOT / 'tools/build_aga.py').read_text(encoding='utf-8')
        self.assertLess(build.index('build_lighttest('), build.index('build_gym('))
        self.assertIn("'stats_gym':gym_report", build)
        self.assertIn("('torchtest', 'lighttest', 'gym')", build)
        self.assertIn('!strcmp(sv.name,"gym")', code('aw_scene.c'))          # a room, as the other test rooms

    def test_no_engine_header_includes_the_gym(self):
        # the CHIM world's stage keys follow the include closure of the engine files their readers name
        # (tools/build_cache.py C_HEADER_READERS; chim/chim_world.c): the headers the gym added to or changed are
        # included by .c files only
        for path in SRC.rglob('*.h'):
            for header in ('"aw_gym.h"', '"aw_security.h"'):
                self.assertNotIn(header, path.read_text(encoding='latin-1'), path.name)
        users = sorted(p.name for p in SRC.rglob('*.c') if '"aw_gym.h"' in p.read_text(encoding='latin-1'))
        self.assertEqual(users, ['aw_debug.c', 'aw_gym.c'])


@unittest.skipIf(os.name == 'nt', 'compiler checks run in Linux Docker')
@unittest.skipUnless(TOOLS and all((TOOLS / name).is_file() for name in ('qbsp', 'vis', 'light')),
                     'set ERICW_BIN to the cached BSP tools')
class Room(unittest.TestCase):
    def test_compiled_lit_room_with_its_box(self):
        from build_gym import BOX_REF, build, validate
        from player_hull import lumps, pack_lumps
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            palette = root / 'palette.lmp'
            palette.write_bytes(bytes(v for i in range(256) for v in (i, i, i)))
            output = root / 'id1/maps/gym.bsp'
            report = build(palette, output, root / 'work', *(TOOLS / name for name in ('qbsp', 'vis', 'light')))
            data = lumps(output.read_bytes())
            self.assertTrue(data[8] and any(data[8]))                       # lit
            self.assertEqual(len(data[14]) // 64, 2)                         # the world and the box
            self.assertIn(b'"aw_ref" "%d"' % BOX_REF, bytes(data[0]))
            self.assertEqual(report['box_reference'], BOX_REF)
            data[8] = bytearray(len(data[8]))
            with self.assertRaisesRegex(ValueError, 'must be lit'):
                validate(pack_lumps(data))


if __name__ == '__main__':
    unittest.main()
