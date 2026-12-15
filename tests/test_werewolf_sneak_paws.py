# SPDX-License-Identifier: GPL-3.0-only
"""In werewolf form, sneaking with the claws put away, the first person shows the werewolf's paws on its own sneak
groups, as the original does (WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74, v0.0.74; tools/werewolf_sneak.py,
aw_hand_models.h AW_HAND_WERE_SNEAK_STANCE).

The builder: the werewolf's first-person table gains two stances after the lockpick's, idlesneak's 8 frames and each
sneak gait's lead-in and loop, every frame seen from its own camera; a synthetic rig (tests/test_player_fp_parts.py
FakeSkeleton, whose camera moves with the time), no game files. The engine: natively
(tests/aga_werewolf_sneak_paws_test.c) on the real code, the server's hands (aw_hands.c), the part sets and the sneak
hook cut out of aw_view.c, the real aw_hand_models.c and r_main.c R_DrawViewModel. Before v0.0.74 the server sent no
arms with the hands put away in werewolf form, so the sneak drew nothing: the fixture's first sneaking frame fails
there."""
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))
sys.path.insert(2, str(Path(__file__).resolve().parent))

import test_aga_native_source as native  # noqa: E402
from test_fp_arms_map_change import write_slices, code, SRC, SANITIZE  # noqa: E402
from test_werewolf_change import body  # noqa: E402


def write_sneak_slices(folder):
    """aw_view.c's sneak paws: the clock's statics, the werewolf hook and the sneak hook; aw_animpick_rules.inc's
    sneak rate."""
    view = code('aw_view.c')
    statics = view[view.index("/* WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74: the werewolf's sneak paws' clock"):]
    statics = statics[:statics.index('static int were_sneak_frame=-1;\n') + len('static int were_sneak_frame=-1;\n')]
    at = view.index('static int hand_werewolf(void)')
    hooks = view[at:view.index('\n}\n', view.index('static int hand_were_sneak(int advance) {')) + 3]
    (folder / 'view_sneak_slice.c').write_text('/* cut from aw_view.c */\n' + statics + hooks, encoding='utf-8')
    rate = body(code('aw_animpick_rules.inc'), 'float AW_PickSneakRate(float speed) {')
    (folder / 'sneak_rate_slice.c').write_text('/* cut from aw_animpick_rules.inc */\n' + rate, encoding='utf-8')


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class SneakPawsDrawn(unittest.TestCase):
    def test_the_sneak_shows_the_paws_on_the_sneak_groups(self):
        with tempfile.TemporaryDirectory(prefix='aw-were-sneak-') as tmp:
            write_slices(Path(tmp))
            write_sneak_slices(Path(tmp))
            native.NativeSourceTests.compile_run(
                self, 'aga_werewolf_sneak_paws_test.c',
                [SRC / 'aw_hands.c', SRC / 'aw_hand_models.c', SRC / 'r_main.c', SRC / 'mathlib.c',
                 SRC / 'aw_player_parts.c', SRC / 'aw_state.c'],
                cflags=SANITIZE + ['-I' + tmp])


def sneak_rig():
    """FakeSkeleton with the werewolf's first-person sneak keys at the original's durations (idlesneak 2 s, each gait's
    lead-in and loop 4/3 s)."""
    from test_player_fp_parts import FakeSkeleton
    import werewolf_sneak as WS
    sk = FakeSkeleton()
    sk.events['idlesneak: start'], sk.events['idlesneak: stop'] = 60.0, 62.0
    for i, gait in enumerate(WS.SNEAK_GAITS):
        start = 63.0 + 4 * i
        sk.events.update({gait + ': start': start, gait + ': loop start': start + 4 / 3,
                          gait + ': loop stop': start + 8 / 3, gait + ': stop': start + 3.2})
    return sk


HAND_TIMES = [k * 0.1 for k in range(28)]


class SneakStancesBuilt(unittest.TestCase):
    def test_the_sneak_times_are_the_groups_in_the_engines_order(self):
        import numpy as np
        import werewolf_sneak as WS
        sk = sneak_rig()
        times = WS.sneak_times(sk)
        self.assertEqual(len(times), 56)
        self.assertTrue(np.allclose(times[:8], np.linspace(60.0, 62.0, 8, endpoint=False)))
        for i, gait in enumerate(WS.SNEAK_GAITS):
            block = times[8 + 12 * i:8 + 12 * (i + 1)]
            start, loop = sk.events[gait + ': start'], sk.events[gait + ': loop start']
            self.assertTrue(np.allclose(block[:4], np.linspace(start, loop, 4, endpoint=False)), gait)
            self.assertTrue(np.allclose(block[4:], np.linspace(loop, loop + 4 / 3, 8, endpoint=False)), gait)

    def test_a_missing_or_other_length_group_is_refused(self):
        import werewolf_sneak as WS
        sk = sneak_rig()
        del sk.events['sneakleft: loop stop']
        with self.assertRaisesRegex(ValueError, "sneakleft 'loop start' .. 'loop stop' is missing"):
            WS.sneak_times(sk)
        sk = sneak_rig()
        sk.events['idlesneak: stop'] = 61.5
        with self.assertRaisesRegex(ValueError, 'idlesneak .* is 1.500 s, not the 2.000 s'):
            WS.sneak_times(sk)

    def test_the_table_holds_the_sneak_stances_each_frame_on_its_own_camera(self):
        import numpy as np
        import prepare_player_fp_parts as fp
        import skeletal_actor as sa
        import werewolf_parts as WW
        import werewolf_sneak as WS
        sk = sneak_rig()
        with mock.patch.object(WW, 'hand_times', lambda rig: list(HAND_TIMES)):
            data, bones, view0, times = WW.first_person_table(sk)
        table = sa.read_table(data)
        self.assertEqual(table['frames'], fp.FRAMES * 14)
        self.assertEqual(table['groups']['sneak'], (12 * fp.FRAMES, 13 * fp.FRAMES - 1))
        self.assertEqual(table['groups']['sneakgait'], (13 * fp.FRAMES, 14 * fp.FRAMES - 1))
        sneak = WS.sneak_times(sk)
        self.assertEqual(times[12 * fp.FRAMES:], sneak)
        # the hand-to-hand view, unchanged
        self.assertTrue(np.allclose(view0, fp.view_matrix(fp.camera_at(sk, HAND_TIMES[0]))))
        moved = 0
        for k in (0, 5, 8, 11, 12, 19, 27, 28, 40, 55):
            t = sneak[k]
            own = fp.view_matrix(fp.camera_at(sk, t))
            first = fp.view_matrix(fp.camera_at(sk, sneak[(k // fp.FRAMES) * fp.FRAMES]))
            world = sa.table_world(table, 12 * fp.FRAMES + k)
            for name in ('bip01 r hand', 'weapon bone', 'bip01 l forearm', 'bip01 neck'):
                want = np.asarray(sk.pose(t)(name)) @ own
                got = world[bones.index(name)]
                self.assertTrue(np.allclose(got, want, atol=2e-2), (k, name, got, want))
                if not np.allclose(got, np.asarray(sk.pose(t)(name)) @ first, atol=2e-2):
                    moved += 1
        self.assertGreater(moved, 0)          # the synthetic camera moves: the first frame's camera would differ

    def test_the_other_stances_are_as_before(self):
        import numpy as np
        import prepare_player_fp_parts as fp
        import skeletal_actor as sa
        import werewolf_parts as WW
        import werewolf_sneak as WS
        sk = sneak_rig()
        hh = list(HAND_TIMES)
        with mock.patch.object(WW, 'hand_times', lambda rig: list(hh)):
            new = sa.read_table(WW.first_person_table(sk)[0])
        old = sa.read_table(fp.fp_table(sk, stances=[(s, hh) for s in fp.STANCES],
                                        spells=[(s, hh) for s in fp.SPELL_STANCES], light=hh,
                                        tools=[(s, hh) for s in fp.TOOL_STANCES])[0])
        self.assertEqual(old['frames'], 12 * fp.FRAMES)
        for f in range(0, old['frames'], 7):
            self.assertTrue(np.allclose(sa.table_world(new, f), sa.table_world(old, f), atol=2e-2), f)
        self.assertEqual({k: v for k, v in new['groups'].items() if k not in WS.SNEAK_STANCES}, old['groups'])

    def test_the_engine_reads_the_same_layout(self):
        import prepare_player_fp_parts as fp
        import werewolf_sneak as WS
        header = code('aw_hand_models.h')

        def define(name):
            return re.search(r'#define %s (\S+)' % name, header).group(1)
        self.assertEqual(int(define('AW_HAND_WERE_SNEAK_STANCE')),
                         len(fp.STANCES) + 1 + len(fp.SPELL_STANCES) + len(fp.TOOL_STANCES))
        self.assertEqual(int(define('AW_HAND_WERE_SNEAK_STANCES')), len(WS.SNEAK_STANCES))
        self.assertEqual(int(define('AW_HAND_WERE_SNEAK_IDLE_FRAMES')), WS.SNEAK_IDLE[1])
        self.assertEqual(float(define('AW_HAND_WERE_SNEAK_IDLE_SECONDS').rstrip('f')), WS.SNEAK_IDLE[2])
        self.assertEqual(int(define('AW_HAND_WERE_SNEAK_LEAD_FRAMES')), WS.SNEAK_LEAD)
        self.assertEqual(int(define('AW_HAND_WERE_SNEAK_LOOP_FRAMES')), WS.SNEAK_LOOP)
        self.assertEqual(define('AW_HAND_WERE_SNEAK_GAIT_SECONDS'), '(4.0f/3.0f)')
        self.assertAlmostEqual(WS.SNEAK_GAIT_SECONDS, 4 / 3)
        self.assertEqual(WS.SNEAK_IDLE[0], 'idlesneak')
        self.assertEqual(WS.SNEAK_IDLE[1] + len(WS.SNEAK_GAITS) * (WS.SNEAK_LEAD + WS.SNEAK_LOOP),
                         len(WS.SNEAK_STANCES) * fp.FRAMES)
        # the engine's movements in the builder's gait order
        self.assertIn('enum {AW_WERE_SNEAK_STILL,AW_WERE_SNEAK_FORWARD,AW_WERE_SNEAK_BACK,AW_WERE_SNEAK_LEFT,'
                      'AW_WERE_SNEAK_RIGHT};', header)
        self.assertEqual(WS.SNEAK_GAITS, ('sneakforward', 'sneakback', 'sneakleft', 'sneakright'))
        view = code('aw_view.c')
        self.assertIn('#define HAND_PART_STANCES 14', view)
        self.assertIn('"sneakforward","sneakback","sneakleft","sneakright"', view)


class OnlyTheArmsBakedAgain(unittest.TestCase):
    def test_the_arms_key_carries_the_sneak_and_the_body_key_does_not(self):
        """The sneak stances re-key the werewolf's arms unit (werewolf_parts.unit_code('bake_first_person') reaches
        werewolf_sneak.py, OwnCamera included), never the werewolf's body unit or the player's other first-person
        parts (prepare_player_fp_parts' key: werewolf_sneak is imported only inside werewolf_parts' functions)."""
        import pass_cache
        from build_cache import SourceIndex
        index = SourceIndex(pass_cache.ROOT, top_format=pass_cache.PASS_KEY_FORM)
        script = (ROOT / 'tools/werewolf_parts.py').resolve()
        arms, _, uncertain, units = index.entry_units(script, 'bake_first_person')
        self.assertFalse(uncertain)
        self.assertIn('tools/werewolf_sneak.py', arms)
        self.assertIn('table_stances', units['tools/werewolf_sneak.py'])
        body, _, uncertain, _ = index.entry_units(script, 'bake_body')
        self.assertFalse(uncertain)
        self.assertNotIn('tools/werewolf_sneak.py', body)
        selected, _ = index.selection((ROOT / 'tools/prepare_player_fp_parts.py').resolve())
        self.assertNotIn('tools/werewolf_sneak.py', selected)
        top = (ROOT / 'tools/werewolf_parts.py').read_text(encoding='utf-8')
        self.assertNotRegex(top, r'(?m)^(import|from) werewolf_sneak')


class SneakPawsWiring(unittest.TestCase):
    """What the fixture takes as given: the hook installed, reset at a new map, the arms sent by the server and read by
    dbg werewolf."""

    def test_installed_reset_sent_and_reported(self):
        view, hands = code('aw_view.c'), code('aw_hands.c')
        self.assertIn('aw_hand_were_sneak=hand_were_sneak;', body(view, 'void AW_ViewInit(void) {'))
        self.assertIn('were_sneak.move=-1;were_sneak_at=-1;were_sneak_frame=-1;',
                      body(view, 'void AW_ViewSceneSpawn(void) {'))
        down = body(hands, 'static void hands_down(edict_t *p) {')
        self.assertIn('int paws=!held && aw_hand_were_sneak && aw_hand_were_sneak(0)>=0;', down)
        self.assertIn('hand_show(p,held || paws);', down)
        apply = body(code('aw_hand_models.c'), 'int AW_HandModelsApply(void)\n{')
        self.assertIn('int sneak=aw_hand_were_sneak?aw_hand_were_sneak(1):-1;', apply)
        self.assertLess(apply.index('aw_hand_were_sneak(1)'), apply.index('view=AW_HandView('))
        status = body(view, 'void AW_ViewWerewolfStatus(void) {')
        self.assertIn('"  sneaking with the claws put away: the paws on %s%s, sneak frame %d (stance %d, frame %d)\\n"',
                      status)
        self.assertIn('no paws drawn now (sneaking %s; the werewolf\'s arms\' table %s)', status)
        self.assertIn('WEAK int (*aw_hand_were_sneak)(int advance);',
                      (ROOT / 'tests/aga_hook_stubs.c').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
