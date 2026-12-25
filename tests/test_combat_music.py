# SPDX-License-Identifier: GPL-3.0-only
"""The battle music ends when the fight is over (COMBAT-MUSIC-NEVER-ENDS-65).

Seen in play: the battle music played on long after a fight, with hostiles that could not reach the player (a
slaughterfish in the water beside a player on the shore, wolves on Solstheim that kept fleeing because their path to the
player was lost) or that were left far behind.

OpenMW's rule (OpenMW 0.51, read): the battle playlist plays while any actor within the actors processing range of the
player has a combat target (files/data/scripts/omw/music/actor.lua 14-22, files/data-mw/scripts/omw/music/music.lua
55-63 and 122-123); the range is 7168 original units, the whole 3D distance (files/settings-default.cfg,
apps/openmw/mwlua/types/actor.cpp 388-405). A fleeing or unreachable actor keeps its combat package (aicombat.cpp
201-204, 345-354) and so the music while it stays within the range; the explore playlist returns the frame after the
last one (music.lua 125-146).

The change: a fighter of the player's counts only within that range (AW_PlayerInCombat: the battle music, books, saves
and waiting), and the battle music alone has an AmiWind hold on top: a fighter that fled stops holding it 10 s after its
flight unless it attacked, a blow or spell passed between it and the player, or it came nearer since
(`dbg combat music hold N`, 0 = OpenMW's rule alone). `dbg combat music` prints the state.

The behaviour runs natively (tests/aga_combat_music_test.c around the combat fixture's synthetic server).
AMIWIND_RUNTIME_SOURCE selects another engine tree: against the engine before the change the fixture fails at its checks
R2 to R5, H1, H3, D1, D2, S1, S2, A1, O2 and O3 (13 of its 25)."""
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


def compile_and_run(test):
    with tempfile.TemporaryDirectory(prefix='amiwind-combatmusic-') as tmp:
        tmp = Path(tmp)
        native.tree_project_version().generate_native(ROOT / 'VERSION', tmp)
        exe = tmp / 'check'
        sources = [SRC / n for n in ('aw_combat.c', 'aw_combat_rules.c', 'aw_move_rules.c', 'aw_npcpath.c', 'mathlib.c',
                                     'aw_anim.c', 'aw_cast_rules.c', 'aw_effects.c', 'aw_format.c', 'aw_debuguse.c')]
        cmd = [COMPILER, '-fsanitize=undefined', '-fno-sanitize-recover=all', '-DAW_ANIM_HOST_TEST', '-std=gnu89',
               '-ffunction-sections', '-fdata-sections', '-include', str(ROOT / 'tests/aga_test_files.h'),
               '-Wl,--gc-sections', '-I' + str(tmp), '-I' + str(SRC), '-I' + str(ROOT / 'tests'),
               str(ROOT / 'tests/aga_combat_music_test.c'), *[str(p) for p in sources],
               str(ROOT / 'tests/aga_hook_stubs.c'), '-lm', '-o', str(exe)]
        built = subprocess.run(cmd, capture_output=True, text=True)
        test.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        return subprocess.run([str(exe)], cwd=tmp, capture_output=True, text=True, timeout=120)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER, 'a host C compiler is required')
class CombatMusicNativeTests(unittest.TestCase):
    def test_the_battle_music_ends_with_the_range_and_the_hold(self):
        run = compile_and_run(self)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        for line in ('PASS  R2 one 7180 units away does not count; its fight goes on (its slot)',
                     'PASS  R3 the player taken 12,000 units away (a dbg tp): the battle music ends in the next frame',
                     'PASS  R5 the readout says why it ended: the fighter is beyond the range',
                     'PASS  H1 the battle music ends 10 s after the later flight (the hold\'s default)',
                     'PASS  H2 the fight goes on as OpenMW\'s: both still count for books, saves and waiting',
                     'PASS  H3 the readout says why it ended: both fled 10 s ago',
                     'PASS  D1 dbg combat music: the state, the counts and the hold',
                     'PASS  S1 your harmful spell reaches one: it holds the battle music again',
                     'PASS  A1 the walls gone, they come at you: the battle music plays again before their first swing',
                     'PASS  K2 control: the last dies: the battle music ends',
                     'PASS  C1 control: a door\'s new map ends it at once',
                     'PASS  O1 control: two fighters that cannot reach you keep the battle music 15 s after their '
                     'flight, as OpenMW\'s'):
            self.assertIn(line, run.stdout)
        self.assertIn('VERDICT: 25 passed, 0 failed', run.stdout)


class CombatMusicContractTests(unittest.TestCase):
    def test_the_rule_is_openmws_range_and_the_music_has_the_hold(self):
        combat = code('aw_combat.c')
        self.assertIn('#define PROCESSING_RANGE 7168.0f', combat)          # OpenMW's actors processing range
        self.assertIn('if(dx*dx+dy*dy+dz*dz>r*r)', function(combat, 'static int fights_you('))   # the whole 3D distance
        self.assertIn('fights_you(&slots[i],p,NULL)', function(combat, 'int AW_PlayerInCombat(void) {'))
        counts = function(combat, 'static int music_counts(edict_t *p,int *beyond,int *away) {')
        self.assertIn('fights_you(&slots[i],p,beyond)', counts)
        self.assertIn('away_long(&slots[i])', counts)
        self.assertIn('#define MUSIC_HOLD_DEFAULT 10.0f', combat)
        # the music asks the range and the hold every frame; nothing else about the fight follows the hold
        physics = function(combat, 'void AW_CombatPhysics(void) {')
        self.assertIn('int want=!you.dead && music_counts(p,NULL,NULL)>0;', physics)
        self.assertNotIn('away_long', function(combat, 'int AW_PlayerInCombat(void) {'))
        # each of the three flights starts the hold; an attack, a hit attempt and an approach end it
        self.assertEqual(combat.count('away_mark(s,p,AWAY_'), 3)
        self.assertIn('if(state==S_SWING || state==S_CAST)s->away=0;', function(combat, 'static void set_state('))
        attempt = function(combat, 'static void hit_attempt(edict_t *a,edict_t *v) {')
        self.assertIn('if(a==p && sb)sb->away=0;', attempt)
        self.assertIn('if(v==p && sa)sa->away=0;', attempt)
        self.assertIn('if(s->away && gap<s->away_gap-AWAY_NEARER)s->away=0;', combat)
        # the marks live in the slot (cleared with it: release, the map, New Game's clear) and a retry clears them
        self.assertIn('s->away=0;', function(combat, 'int AW_CombatRetry(void) {'))
        # declared in the file: aw_combat.h is keyed by the CHIM world stage
        header = (SRC / 'aw_combat.h').read_text(encoding='utf-8')
        for name in ('music_hold', 'PROCESSING_RANGE', 'away_at', 'away_mark'):
            self.assertNotIn(name, header)

    def test_the_debug_line_is_in_the_catalogue_its_page_and_the_combat_page(self):
        combat = code('aw_combat.c')
        self.assertIn('music [on/off | hold N]', function(combat, 'static void command(void) {'))
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        line = next(x for x in catalogue.splitlines() if x.startswith('PLAYTESTING|combat|aw_combat_cmd|'))
        self.assertIn(' / music [hold N] / ', line)
        self.assertIn('| `dbg combat` | - | [on/off / seed N / readout / music [hold N] / ',
                      (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        page = (ROOT / 'docs/COMBAT.md').read_text(encoding='utf-8')
        self.assertIn('`dbg combat music hold N`', page)
        self.assertIn('7,168 original units', page)


if __name__ == '__main__':
    unittest.main()
