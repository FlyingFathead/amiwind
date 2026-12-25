# SPDX-License-Identifier: GPL-3.0-only
"""Who is on whose side in a fight, and the player's friendly hits (GUARDS-FIGHT-EACH-OTHER-65, v0.0.76).

Two guards in Seyda Neen came after the player for a crime and then struck each other. The cause: a guard's pursuit
to arrest runs as a follow of the player in the ambient module (aw_ambient.c pursue: an active follow, travel 4), and
AW_AmbientLeaderOf, the fights' sides, read every follow of the player as the player's follower. Once a second
aw_mwhost.c join_fights makes the player's follower an enemy of anyone fighting the player, so the pursuing guard
joined against the other guard of the same crime, who was fighting the player, and kept striking him. In the original
only an AiFollow and an AiEscort side with their target (OpenMW 0.53 apps/openmw/mwmechanics/aifollow.hpp 61,
aiescort.hpp 41; aipackage.hpp 41 false for every other package, AiPursue's too; actors.cpp getActorsSidingWith 2175
and engageCombat 778 read it; read, not copied). A swing cannot stray onto another actor here (aw_combat.c npc_strike:
an actor's blow resolves on its own target only, as combat.cpp getHitContact 703-706).

Now a pursuit is on no side (AW_AmbientLeaderOf gives NULL for it); it still moves after the player
(AW_AmbientChaseOf, which the animation tables in a stay read: tests/test_anim_table_keep.py pins that). And the
player's melee blow or harmful spell on his own follower or escort in no fight is a friendly hit, as on his summons
(combat.cpp friendlyHit 783-804): the fourth turns it on him; a fight of its own that ends sets the count back to 0
(aisequence.cpp 86-89, 258-262); the count is not saved (creaturestats.cpp 524), emptied at a load and New Game.

Natively (tests/aga_guard_sides_test.c): the real AW_AmbientLeaderOf (and AW_AmbientChaseOf), join_fights,
summon_friendly_blow (with follower_friendly_blow and follower_hits_look) cut out of the engine, linked with the real
rules (aw_summon_rules.c), on stand-ins for the slots, the crime rows and the fights. AMIWIND_RUNTIME_SOURCE selects
another engine tree: against the engine before the change, the pursuing guard joins against the guard fighting the
player, its side is the player's, and the first hit on a follower is an attack; the controls (a follower and an escort
join against the guard fighting the player, a guard joins against a fighting creature, a stranger and a pursuing guard
hit by the player fight back, the summons' friendly hits) pass on both."""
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
    """The C definition starting at HEAD, to its closing brace at column 0."""
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def raw(name):
    return (SRC / name).read_text(encoding='utf-8', errors='replace')


def slice_text():
    """The cut: the chase and the side (aw_ambient.c), the followers' friendly hits where the tree has them, the
    summons' hook and the joins (aw_mwhost.c); the defines saying which parts the tree has."""
    ambient, host = raw('aw_ambient.c'), raw('aw_mwhost.c')
    parts, defines = [], []
    chase = 'edict_t *AW_AmbientChaseOf(edict_t *e) {'
    if chase in ambient:
        parts += ['edict_t *AW_AmbientChaseOf(edict_t *e);', function(ambient, chase)]
        defines.append('HAVE_CHASE')
    parts.append(function(ambient, 'edict_t *AW_AmbientLeaderOf(edict_t *e) {'))
    start = 'static aw_summon_follower_t follower_hits['
    if start in host:
        at = host.index(start)
        parts.append(host[at:host.index('static int summon_friendly_blow(edict_t *victim,int reached){', at)])
        defines.append('HAVE_FOLLOWER_HITS')
    parts.append(function(host, 'static int summon_friendly_blow(edict_t *victim,int reached){'))
    parts.append(function(host, 'static void join_fights(float dt){'))
    return '/* cut from aw_ambient.c and aw_mwhost.c by tests/test_guard_sides.py */\n' + '\n'.join(parts), defines


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class SidesNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import subprocess
        from test_aga_native_source import tree_project_version
        text, cls.defines = slice_text()
        with tempfile.TemporaryDirectory(prefix='aw-guard-sides-') as tmp:
            tmp = Path(tmp)
            (tmp / 'sides_slice.c').write_text(text, encoding='utf-8')
            tree_project_version().generate_native(ROOT / 'VERSION', tmp)
            exe = tmp / 'sides'
            built = subprocess.run(
                ['cc', '-std=gnu89', '-Wall', '-Wno-unused-function', '-fsanitize=address,undefined',
                 '-fno-sanitize-recover=all', *['-D' + d for d in cls.defines], '-I' + str(tmp), '-I' + str(SRC),
                 str(ROOT / 'tests/aga_guard_sides_test.c'), str(SRC / 'aw_summon_rules.c'), '-lm', '-o', str(exe)],
                capture_output=True, text=True)
            cls.built = built
            if built.returncode == 0:
                run = subprocess.run([str(exe)], cwd=str(tmp), capture_output=True, text=True, timeout=120)
                cls.rc, cls.out = run.returncode, run.stdout + run.stderr
            else:
                cls.rc, cls.out = -1, ''

    def setUp(self):
        self.assertEqual(self.built.returncode, 0, self.built.stdout + self.built.stderr)

    def line(self, text):
        self.assertIn('ok: ' + text, self.out, self.out)

    def test_the_whole_fixture_passes(self):
        self.assertNotIn('FAILED', self.out, self.out)
        self.assertIn('passed: 0 checks failed', self.out, self.out)
        self.assertEqual(self.rc, 0, self.out)

    def test_a_guard_pursuing_the_player_sides_with_no_one(self):
        self.line('a guard pursuing the player sides with no one (leader none; aipackage.hpp 41, AiPursue)')
        self.line('the follower\'s side is the player\'s (leader the player)')
        self.line('the escort\'s side is the player\'s (leader the player)')
        self.assertIn('HAVE_CHASE', self.defines)
        self.line('the pursuing guard still moves after the player (chase the player)')

    def test_guard_on_guard(self):
        # the maintainer's case: guard A fights the player, guard B pursues him; B never joins against A
        self.line('the guard pursuing the player does not join against the guard fighting him (joins: 4>2 5>2)')
        self.line('the player\'s follower joins against the guard fighting him (joins: 4>2 5>2)')
        self.line('the player\'s escort joins against the guard fighting him (joins: 4>2 5>2)')

    def test_the_guards_rule_against_a_fighting_creature_stays(self):
        self.line('the pursuing guard joins against the creature fighting (joins: 2>7 3>7 4>7 5>7)')
        self.line('the follower joins against the creature fighting the player (joins: 2>7 3>7 4>7 5>7)')

    def test_the_players_hits_on_his_follower(self):
        self.line('the player\'s first hit on his follower (in no fight) is a friendly hit (1)')
        self.line('the second and the third too (1 1)')
        self.line('the fourth is an attack: it fights him (0; combat.cpp 797-799)')
        self.line('the player\'s hit on his escort is a friendly hit')
        self.assertIn('console: Follower: your hit on a follower, who follows you, is a friendly hit (1 of 3)', self.out)
        self.assertIn('console: Follower: your hit on a follower, who follows you, is an attack (friendly hit 4 of 3): '
                      'it fights you', self.out)

    def test_a_non_ally_hit_still_fights_back(self):
        self.line('the player\'s hit on a stranger is an attack: it fights back')
        self.line('the player\'s hit on a guard pursuing him is an attack (no side)')
        self.line('the player\'s summon: three friendly hits, the fourth an attack (1 1 1 0)')

    def test_the_count_goes_back_to_0_when_a_fight_ends(self):
        self.line('after a fight of the follower\'s has ended, three more hits are friendly again (aisequence.cpp 86-89)')
        self.line('and the fourth after it is an attack')
        self.line('with no fight in between, the fourth hit half a minute later is an attack')
        self.assertIn('HAVE_FOLLOWER_HITS', self.defines)
        self.line('a ninth follower takes the row with the fewest hits (row 200)')


class Wiring(unittest.TestCase):
    """What the native fixture stands in for."""

    def test_the_load_and_new_game_empty_the_counts(self):
        host = code('aw_mwhost.c')
        imp = function(host, 'static void actors_import(const unsigned char *data,int bytes){')
        self.assertIn('memset(follower_hits,0,sizeof(follower_hits));', imp)
        self.assertIn('actors_import(NULL,0);', function(host, 'void AW_MwscriptNewGameReset(void){'))

    def test_the_hook_and_its_callers(self):
        host, combat = code('aw_mwhost.c'), code('aw_combat.c')
        self.assertIn('aw_combat_friendly_blow=summon_friendly_blow;', host)
        self.assertIn('return follower_friendly_blow(victim,reached);',
                      function(host, 'static int summon_friendly_blow(edict_t *victim,int reached){'))
        self.assertIn('follower_hits_look();', function(host, 'static void join_fights(float dt){'))
        # a melee blow and a harmful spell ask it; a shot never (npc.cpp 692: no friendly fire at range)
        self.assertIn('aw_combat_friendly_blow(t,gap<=reach)', function(combat, 'static void player_strike(edict_t *p) {'))
        self.assertIn('aw_combat_friendly_blow(e,1)', function(combat, 'int AW_CombatSpellHit(edict_t *e,float health,int harmful) {'))
        self.assertNotIn('aw_combat_friendly_blow', function(combat, 'static void player_shot_hit(edict_t *p,'))

    def test_the_status_line(self):
        # the joins (counted since v0.0.63, shown since v0.0.76) and the followers' friendly hits
        status = function(code('aw_mwhost.c'), 'static void status_counts(void){')
        self.assertIn('Fights joined: %lu by an ally', status)
        self.assertIn('friendly hits on your followers %lu, turned on you %lu', status)
        self.assertIn('joins_allies,', status)

    def test_the_counts_stay_out_of_the_chim_key(self):
        # aw_ambient.h is reached through quakedef.h (the CHIM world's key): the chase is declared in aw_ambient.c only
        self.assertNotIn('AW_AmbientChaseOf', raw('aw_ambient.h'))
        self.assertIn('edict_t *AW_AmbientChaseOf (edict_t *e);', raw('aw_skel_release.c'))


if __name__ == '__main__':
    unittest.main()
