# SPDX-License-Identifier: GPL-3.0-only
"""Who keeps an animation table (engine/aga/src/aw_skel_release.c, aw_skel_load.c, aw_animkit.c, aw_mwhost.c; v0.0.76,
ANIM-TABLE-RELEASE-KEEPS-ACTOR-STATE-76). Since v0.0.76 the store gives back, at every map change and when no slot is
free in the middle of a stay, the tables no model in memory uses, and gives a slot given back to another kind. Two
things went with that:

- A follower that comes through a door with the player had its table given back at the map change and read again from
  its file when it arrived: its model is flushed with the old area (model.c Mod_ClearAll) before the map change looks,
  and it is spawned only after it (aw_scene.c AW_SceneSpawn -> aw_mwhost.c followers). The same in a stay for anyone
  moving after the player whose model had left the cache.
- An actor out of view whose table slot went to another kind lost what the animation kit kept on that table: a spell
  cast in play was never let go (the actor stood held, its think at 0, until the next map change), and a script's
  LoopGroup ended.

Now the tables of what a crossing takes along (the followers aw_mwhost.c followers() carries and the player's summons)
are kept through the map change; in a stay, the tables of every actor following, escorting or pursuing the player
(aw_ambient.c AW_AmbientChaseOf; not AW_AmbientLeaderOf, the fights' sides, on which a guard's pursuit is not since
GUARDS-FIGHT-EACH-OTHER-65: the native stay pins that the pursuer keeps its table by the chase) or fighting him
(aw_combat.c AW_CombatTargetOf); and a cast or a script's group plays
on when the table comes back. Who goes through a door is unchanged (an escort, a pursuer and anyone fighting the player
stay, as in OpenMW and the original), and nothing here changes whether an actor walks or runs: the tests check that a
pursuer, a fighter and a companion keeping up still run.

Natively (tests/aga_skel_keep_test.c): the real store, its engine side and the real animation kit, over the builder's
own tables. Then the wiring the native test stands in for. The native part fails on the engine before this change."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))
sys.path.insert(2, str(Path(__file__).resolve().parent))

import test_aga_native_source as native  # noqa: E402

SRC = ROOT / 'engine/aga/src'
SANITIZE = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']
COMPILER = shutil.which('cc')
KINDS = 130
# the groups every table here has, in frames (8 a second, tools/skeletal_actor.py TABLE_RATE); the layout's engine
# groups the drivers set frames in are idle 0..9, walk 10..19, run 20..29 (aga_skel_keep_test.c)
GROUPS = {'idle': (0, 19), 'idle2': (20, 39), 'walkforward': (40, 49), 'runforward': (50, 59), 'spellcast': (60, 79),
          'idlehh': (80, 84), 'walkforwardhh': (85, 89), 'runforwardhh': (90, 94), 'handtohand': (95, 99)}
SOURCES = ('aw_skel.c', 'aw_skel_load.c', 'aw_fopenbuf.c', 'aw_skel_release.c', 'aw_animkit.c', 'aw_animkit_rules.c',
           'aw_weather_rules.c')


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def body(text, head):
    at = text.index(head)
    return text[at:text.index('\n}\n', at)]


def write_tables(folder):
    """The player's table and KINDS kinds, each with GROUPS, the groups' start and stop keys, the spellcast's self
    keys (start 60, release 70, stop 79) and the fists' draw and put-away keys."""
    import skeletal_actor as S
    from test_skeletal_actor import Chain
    bones = S.bone_order(Chain.parents, ['fore'])
    parents = [-1 if Chain.parents[b] is None else bones.index(Chain.parents[b]) for b in bones]
    times = S.table_frames(0.0, 9.9, rate=10.0)
    rot, pos = S.sample_table(Chain(), bones, times)
    q, p, scale = S.quantise_table(rot, pos)
    assert len(times) == 100
    keys = []
    for g, (first, last) in enumerate(GROUPS.values()):
        keys += [('start', g, first), ('stop', g, last)]
    cast = list(GROUPS).index('spellcast')
    keys += [('self start', cast, 60), ('self release', cast, 70), ('self stop', cast, 79)]
    fists = list(GROUPS).index('handtohand')
    keys += [('equip start', fists, 95), ('equip attach', fists, 96), ('equip stop', fists, 97),
             ('unequip start', fists, 97), ('unequip detach', fists, 98), ('unequip stop', fists, 99)]
    keys.sort(key=lambda k: (k[1], k[2]))
    progs = Path(folder) / 'progs'
    progs.mkdir()

    def table(reverse):
        qq, pp = (q[::-1], p[::-1]) if reverse else (q, p)
        return S.write_table(parents, GROUPS, qq.copy(), pp.copy(), scale, keys=keys)
    (progs / 'human.awsk').write_bytes(table(False))
    for k in range(KINDS):
        (progs / ('k_%03d.awsk' % k)).write_bytes(table(bool(k % 2)))


def run(case, phase, src=None):
    """Builds tests/aga_skel_keep_test.c on the engine files of SRC (another tree's engine/aga/src, for a comparison with
    an earlier engine) and runs PHASE; returns (exit code, output)."""
    src = Path(src or SRC)
    with tempfile.TemporaryDirectory(prefix='aw-skel-keep-') as tmp:
        tmp = Path(tmp)
        tables = tmp / 'id1'
        tables.mkdir()
        write_tables(tables)
        native.tree_project_version().generate_native(ROOT / 'VERSION', tmp)
        exe = tmp / 'keep'
        # no tests/aga_test_files.h: nothing here makes a temporary file, and its unistd.h names sync(), a static of
        # aw_animkit.c
        built = subprocess.run(['cc', *SANITIZE, '-std=gnu89', '-I' + str(tmp), '-I' + str(src),
                                str(ROOT / 'tests/aga_skel_keep_test.c'),
                                *[str(src / n) for n in SOURCES], '-lm', '-o', str(exe)],
                               capture_output=True, text=True)
        case.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        result = subprocess.run([str(exe), str(tables), phase], cwd=str(tmp), capture_output=True, text=True,
                                timeout=300)
        return result.returncode, result.stdout + result.stderr


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER, 'a host C compiler is required')
class KeepNative(unittest.TestCase):
    def passed(self, phase):
        rc, out = run(self, phase)
        self.assertNotIn('FAILED', out, out)
        self.assertEqual(rc, 0, out)
        self.assertIn('passed: 0 checks failed', out)
        return out

    def test_a_door_keeps_the_tables_of_what_comes_along(self):
        out = self.passed('door')
        self.assertIn("the engine's crossing: present", out)
        self.assertIn("ok: the companion's table kept through the map change (held)", out)
        self.assertIn("ok: the player's summon's table kept through the map change (held)", out)
        self.assertIn("ok: the companion's table file not read again at its arrival (0 reads)", out)
        self.assertIn("ok: the summon's table file not read again at its return (0 reads)", out)
        # the escort and the pursuer go through no door (OpenMW, the original): their tables go with the place left
        self.assertIn("ok: the escort's and the pursuer's tables, left behind with them, given back", out)
        self.assertRegex(out, r'ok: after the door the companion and the summon keeping up play the run group '
                              r'\(runforward, runforward\)')
        # the map change says what it kept for them (the run request reads this line)
        self.assertRegex(out, r'console: Animation tables at the map change: 2 kept for the actors coming along')

    def test_a_stay_keeps_the_tables_of_those_moving_after_the_player(self):
        out = self.passed('stay')
        for who in ('companion', 'escort', 'pursuer', 'fighter'):
            self.assertIn("ok: the %s's table kept while it moves after the player out of view (slot its own, 0 reads "
                          "on its return)" % who, out)
        self.assertIn("ok: the guard's and the stranger's slots went to other kinds (yes, yes)", out)
        self.assertIn('ok: the pursuer plays the run group (runforward)', out)
        self.assertIn('ok: the fighter plays the run group (runforward)', out)
        self.assertIn('ok: the guard pursuing someone plays the run group after its slot went to another kind '
                      '(runforward)', out)
        self.assertIn('ok: the escort walking plays the walk group (walkforward)', out)
        self.assertIn('ok: after the whole store given back, the pursuer plays the run group (runforward)', out)

    def test_an_actor_whose_slot_went_to_another_kind_keeps_its_cast_and_its_loop(self):
        out = self.passed('state')
        self.assertIn('ok: (b)(i) the cast plays on to its stop frame', out)
        self.assertRegex(out, r'ok: \(b\)\(i\) the caster\'s think comes back once its cast is over \(\d')
        self.assertRegex(out, r"ok: \(b\)\(i\) once its think is back, the caster's frames are picked again: its idle "
                              r"\(idle, frame \d+;")
        self.assertIn('ok: (b)(ii) the scripted loop is still on (80 of 80 sends in idle2)', out)
        self.assertIn('ok: (b)(iii) health unchanged (37, 100)', out)
        self.assertIn('ok: after their slots went to other kinds the pursuer and the fighter run, the walker walks '
                      '(80 of 80 sends; runforward, runforwardhh, walkforward)', out)
        self.assertIn("ok: the runners' speed is theirs (the kit writes no velocity)", out)
        self.assertIn('ok: before: the fighter drew its fists once (1)', out)
        self.assertIn("ok: the fighter's fists stay drawn: no second draw after its slot went to another kind (1 draws)",
                      out)


class KeepWiring(unittest.TestCase):
    """What the native test stands in for: who calls the crossing, the reads the stay's set comes from, the clocks."""

    def test_the_door_carries_its_followers_and_the_players_summons_tables(self):
        host = code('aw_mwhost.c')
        followers = body(host, 'static void followers(edict_t *p,int leave){')
        # the crossing is the carry itself: begun at the leave, one call per follower put into crossing[], ended at the
        # arrival and when another map loaded
        self.assertEqual(followers.count('AW_SkelCrossingEnd();'), 3)
        carried = followers[followers.index('crossing[crossing_count++]=ref;') - 200:]
        self.assertIn('AW_SkelCrossing(list[i]);', carried[:400])
        self.assertIn('carry_summons();', followers)
        summons = body(host, 'static void carry_summons(void){')
        self.assertIn('summons[i].owner==AW_ACTOR_PLAYER_REF', summons)
        self.assertIn('AW_SkelCrossing(e);', summons)
        # who goes through a door is the ambient module's choice, unchanged
        self.assertIn('n=aw_mwscript_followers(p,list,CROSSING);', followers)

    def test_the_map_change_and_the_make_room_read_the_crossing_and_the_actors_with_the_player(self):
        release = code('aw_skel_release.c')
        newmap = body(release, 'static void AW_SkelNewMap (void)')
        self.assertIn('skel_used_scan ();', newmap)
        self.assertIn('skel_crossing_scan ();', newmap)
        room = body(release, 'static long AW_SkelMakeRoom (void)')
        for call in ('skel_used_scan ();', 'skel_crossing_scan ();', 'skel_with_player_scan ();',
                     'AW_SkelTablesUnused (AW_SkelUsed)'):
            self.assertIn(call, room)
        self.assertLess(room.index('skel_with_player_scan ();'), room.index('AW_SkelTablesUnused (AW_SkelUsed)'))
        # the stay's set: the engine's own reads of the follow packages and the fights, nothing listed apart
        scan = body(release, 'static void skel_with_player_scan (void)')
        # a pursuit moves after the player but sides with no one (GUARDS-FIGHT-EACH-OTHER-65): the chase, not the side
        self.assertIn('AW_AmbientChaseOf (e) == p', scan)
        self.assertNotIn('AW_AmbientLeaderOf', scan)
        self.assertIn('AW_CombatTargetOf (e, &fights)', scan)
        # an actor whose model left the cache: the table its picks were last made on
        self.assertIn('AW_AnimkitTableOf (e)', body(release, 'static const aw_skel_table_t *actor_table (edict_t *e)'))

    def test_a_cast_lands_by_its_casters_clock_once(self):
        # the spell leaves by the caller's own clock, never by the kit's frames: once, whatever the table does
        combat = code('aw_combat.c')
        magic = code('aw_magic.c')
        self.assertIn('AW_AnimKitCast(', combat)
        self.assertIn('AW_AnimKitCast(', magic)
        kit = code('aw_animkit.c')
        # the kit's own (the build without it has one-line stand-ins of both)
        cast = body(kit, 'float AW_AnimKitCast(edict_t *e,const char *variant) {\n    const')
        self.assertIn('f->cast_rate=t->rate;', cast)
        tick = body(kit, 'void AW_AnimKitTick(void) {\n    float dt;')
        self.assertIn('e->v.frame+=dt*aw_anim_kit_speed*f->cast_rate;', tick)
        forget = body(kit, 'void AW_AnimkitTableForget(const void *t) {')
        self.assertNotIn('casting=0', forget)

    def test_the_walk_and_run_choice_is_the_drivers(self):
        kit = code('aw_animkit.c')
        drive = body(kit, 'static void drive(picker_t *p,edict_t *e,const aw_skel_table_t *t,const aw_anim_t *a,int g,'
                          'int storm,int were) {')
        # run or walk is the engine group the driver (its behaviour, the fight, a script) shows; the kit moves nothing
        self.assertIn('s.run=g==AW_ANIM_RUN;', drive)
        for name in ('aw_animkit.c', 'aw_skel_release.c', 'aw_skel_load.c'):
            self.assertNotRegex(code(name), r'v\.velocity\s*\[?\d?\]?\s*=[^=]', name)

    def test_a_rebind_reaches_only_the_animation_caches(self):
        # a slot given to another table is announced to these alone: no health, effect, package or fight state
        rebound = body(code('aw_skel_release.c'), 'static void AW_SkelRebound (const aw_skel_table_t *t)')
        called = re.findall(r'(\w+) \(t\);', rebound)
        self.assertEqual(sorted(called), sorted(['R_AliasPoseTableForget', 'AW_AnimkitTableForget',
                                                 'AW_ItemsTableForget', 'AW_ViewTableForget',
                                                 'AW_InventoryPreviewTableForget', 'AW_FaceTrackTableForget',
                                                 'AW_HalloweenTableForget', 'AW_SkelCrossingForget']))


if __name__ == '__main__':
    unittest.main()
