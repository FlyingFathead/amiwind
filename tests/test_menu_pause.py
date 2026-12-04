# SPDX-License-Identifier: GPL-3.0-only
"""LOOT-WINDOW-GAME-NOT-PAUSED-72: every window holds the world, as in the original, by one rule (aw_ui.c
AW_ModalWorldFrozen). The original's rule as OpenMW keeps it (read, not copied): every GUI mode pauses
(files/data/scripts/omw/ui.lua modePause), the console and a box waiting for a choice too
(apps/openmw/mwworld/datetimemanager.cpp updateIsPaused), and a paused frame updates no actor, physics, world or clock
(apps/openmw/engine.cpp); a voice already playing goes on with its speaker's head animation
(apps/openmw/mwrender/npcanimation.cpp HeadAnimationTime).

The frame itself runs natively in tests/aga_menu_pause_test.c (test_aga_native_source.py
test_every_window_holds_the_world_and_a_speakers_mouth_moves); here the wiring the fixtures do not compile: the actors'
animation clock in aw_animkit.c, the autosave status in aw_save.c."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def body(text, start):
    i = text.index(start)
    return text[i:text.index('\n}', i) + 2]


class OneRuleTests(unittest.TestCase):
    def test_the_container_window_and_the_console_are_windows_and_keep_the_view(self):
        ui = code('aw_ui.c')
        window = body(ui, 'static int window_open(void) {')
        self.assertIn('return modal_world_active() || key_dest==key_console || (aw_cstrip_open_now && aw_cstrip_open_now()) ||',
                      window)
        # SHIP-PROMPTS-WORLD-NOT-HELD-72: the ship's name entry and movement box are windows too
        self.assertIn('AW_IntroPromptActive();', window)
        frozen = body(ui, 'int AW_ModalWorldFrozen(void) {')
        self.assertIn('window_open()', frozen)
        self.assertNotIn('modal_world_ready()', frozen)
        # the blackout keeps its own list: the container window and the console are drawn over the frozen view
        hidden = body(ui, 'int AW_ModalWorldHidden(void) {')
        self.assertIn('modal_world_ready()', hidden)
        self.assertNotIn('window_open()', hidden)
        # the ship's name entry and movement box hold the world (window_open) but are not on the blackout's list: the
        # frozen ship stays drawn behind them, as the original draws its name window over the world
        self.assertNotIn('AW_IntroPromptActive', body(ui, 'static int modal_world_active(void) {'))

    def test_the_actors_animation_runs_on_the_worlds_clock(self):
        kit = code('aw_animkit.c')
        self.assertIn('double AW_WorldClock(void);', kit)
        self.assertIn('pick_now=AW_WorldClock();', body(kit, 'void AW_AnimPickPreSend(void) {'))
        drive = body(kit, 'static void drive(picker_t *p,edict_t *e,const aw_skel_table_t *t,')
        self.assertIn('float dt=(float)(pick_now-p->last_time),progress;', drive)
        self.assertIn('p->last_time=pick_now;', drive)
        self.assertIn('p->idle_until=pick_now+5+AW_Roll(5);', drive)
        self.assertIn('p->turn_until=pick_now+TURN_HOLD;', drive)
        self.assertIn('p->storm_time=pick_now;', body(kit, 'static void storm_step(picker_t *p,edict_t *e,const aw_skel_table_t *t,int were) {'))
        tick = kit[kit.rindex('void AW_AnimKitTick(void) {'):]   # the kit's own (the other is the build without it)
        self.assertIn('{double now=AW_WorldClock();dt=(float)(now-last);last=now;}', body(tick, 'void AW_AnimKitTick(void) {'))
        # the clock sees every frame's window state
        self.assertIn('AW_WorldClock();', body(code('aw_ui.c'), 'void AW_ModalFrame(void) {'))

    def test_the_mouth_moves_under_a_window_and_nothing_else_is_relinked(self):
        read = body(code('cl_main.c'), 'int CL_ReadFromServer (void)')
        self.assertIn('} else AW_SpeechRelink();', read)
        frozen = read[read.index('if(!AW_ModalWorldFrozen()) {'):read.index('} else AW_SpeechRelink();')]
        self.assertIn('CL_RelinkEntities ();', frozen)
        self.assertIn('AW_SpeechRelink();', frozen)   # the same order as before when nothing is open

    def test_dbg_save_status_does_not_count_its_own_console(self):
        status = body(code('aw_save.c'), 'static void save_status(void)')
        self.assertIn('status_asked=1;if(typed_in==key_console)key_dest=key_game;', status)
        self.assertIn('key_dest=typed_in;status_asked=0;', status)
        self.assertLess(status.index('if(typed_in==key_console)key_dest=key_game;'), status.index('hold=autosave_hold();'))
        self.assertLess(status.index('hold=autosave_hold();'), status.index('key_dest=typed_in;'))


if __name__ == '__main__':
    unittest.main()
