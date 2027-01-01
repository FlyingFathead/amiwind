# SPDX-License-Identifier: GPL-3.0-only
"""The player's view (docs/THIRD_PERSON.md): first/third person on the chase camera, the held orbit,
the vanity orbit, the wheel zoom, the player's body and the death scene (PLAYER-DEATH-LIMBO-35,
COMBAT-PLAYER-DEATH-FALL-33). The rules run as host C; the engine wiring and the builder's data are
checked as source contracts and with synthetic records."""
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def body(text, name):
    start = text.index(name)
    start = text.index('{', start)
    depth = 0
    for i in range(start, len(text)):
        depth += {'{': 1, '}': -1}.get(text[i], 0)
        if depth == 0:
            return text[start:i + 1]
    raise ValueError(name)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class ViewRulesNativeTests(unittest.TestCase):
    def test_toggle_orbit_vanity_zoom_obstacle_and_death_sequence(self):
        native.NativeSourceTests().compile_run('aga_view_test.c', [SRC / 'aw_view_rules.c', SRC / 'aw_anim.c'],
                                               defines=('AW_VIEW_HOST_TEST', 'AW_ANIM_HOST_TEST'), cflags=UBSAN)

    def test_player_dead_predicate(self):
        native.NativeSourceTests().compile_run('aga_player_dead_test.c', [], cflags=UBSAN)


class BodyMotionRestartWiring(unittest.TestCase):
    """PLAYER-VANITY-WALK-STUCK-67: after the idle vanity orbit the walk and run stuck until a map load; every camera or
    control change restarts the body's animation state now (the rules: tests/aga_view_test.c body_restart)."""

    def test_the_frame_checks_the_signature_after_the_views_changes(self):
        view = code('aw_view.c')
        frame = body(view, 'void AW_ViewFrame(void)')
        self.assertTrue(frame.rstrip('}').rstrip().endswith('body_motion_check(p);'), 'the check is not the last step')
        self.assertLess(frame.index('set_chase(AW_ViewBehind(&view));'), frame.index('body_motion_check(p);'))
        check = body(view, 'static void body_motion_check(edict_t *p)')
        for field in ('now.mode=view.mode', 'now.movetype=', 'now.swimming=', 'now.playing=', 'now.drawn=owned'):
            self.assertIn(field, check)
        # the player's fall plays on (DEATH-VIEW-FULL-SCREEN-79, tests/test_death_camera.py)
        self.assertIn('!(death.stage!=AW_DEATH_NONE && body_play.group==AW_ANIM_DEATH))', check)
        restart = body(view, 'static void body_motion_restart(const char *why)')
        # PLAYER-READY-MOVEMENT-39: the stance's picks and the clocks of its groups
        for reset in ('AW_ViewBodyRestart(&body_play,&body_air);', 'memset(&stance.body,0,sizeof(stance.body));',
                      'memset(&stance.clock,0,sizeof(stance.clock));', 'memset(&turn,0,sizeof(turn));'):
            self.assertIn(reset, restart)

    def test_a_new_map_restarts_it_and_the_status_shows_it(self):
        view = code('aw_view.c')
        self.assertIn('body_sig.valid=0;', body(view, 'void AW_ViewSceneSpawn(void)'))
        self.assertIn('body_motion_count(air,speed);', body(view, 'entity_t *AW_ViewBody(entity_t *ent)'))
        self.assertIn('"Body motion: speed %.1f, on ground %d, air %s, group changes %lu in the last second', view)


class ViewEngineContracts(unittest.TestCase):
    def test_first_person_is_the_default_and_the_settings_come_from_the_image(self):
        view = (SRC / 'aw_view.c').read_text(encoding='utf-8')
        self.assertIn('static cvar_t view_cvar={"aw_view_third","0"};', view)
        rules = code('aw_view_rules.c')
        self.assertIn('v->mode=v->primary=AW_VIEW_FIRST;', rules)
        # fVanityDelay and the prompt's text are read from the image (the master's game settings).
        self.assertIn('COM_FOpenFile("view/settings.txt"', view)
        for name in ('"fVanityDelay"', '"sLoadLastSaveMsg"', '"sYes"', '"sNo"'):
            self.assertIn(name, view)

    def test_dead_player_cannot_talk_activate_attack_or_move(self):
        intro = code('aw_intro.c')
        self.assertIn('int (*aw_death_input_locked)(void);', intro)
        for name in ('void AW_IntroMove(', 'int AW_IntroButtons(', 'int AW_IntroImpulse('):
            self.assertIn('dead_locked()', body(intro, name), name)
        self.assertIn('dead_locked()', intro[intro.index('int AW_IntroUse(void)'):][:200])
        # E (talk, activate) goes through AW_IntroUse; the QuakeC impulse 201 through AW_IntroImpulse.
        self.assertIn('if (AW_IntroUse()) return;', body((SRC / 'cl_input.c').read_text(encoding='utf-8'),
                                                          'void IN_AWUseDown'))
        self.assertIn('aw_death_input_locked=AW_DeathLocked;', code('aw_view.c'))

    def test_chase_camera_hooks_hands_body_keys_and_prompt(self):
        view = code('view.c')
        self.assertIn('if (chase_active.value && !(aw_view_camera && aw_view_camera ()))', view)
        self.assertIn('Chase_Update ();', view)                       # the previous method stays
        self.assertIn('r_refdef.viewangles[ROLL] = 80;', view)        # the first-person death view stays
        self.assertIn('aw_view_frame ();', body(view, 'void V_RenderView'))
        self.assertIn('aw_view_hide_hands && aw_view_hide_hands ()', body(code('r_main.c'), 'void R_DrawViewModel'))
        self.assertIn('aw_view_body (ent)', code('cl_main.c'))
        keys = code('keys.c')
        event = body(keys, 'void Key_Event')
        self.assertLess(event.index('aw_view_input (key, down)'), event.index('keydown[key] = down;'))
        self.assertGreater(event.index('aw_view_key(key)'), event.index('AW_IntroKey('))
        self.assertIn('aw_view_draw ();', code('screen.c'))
        self.assertIn('AW_ViewInit();', code('aw_debug.c'))
        make = (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_view_rules.c aw_view.c', make)

    def test_a_turn_the_game_makes_survives_the_idle_orbit(self):
        # VIEW-VANITY-UNDOES-SET-VIEW-67: the server's set-angle message marks the frame (cl_parse.c), and the orbit's hold
        # (aw_view_rules.c AW_ViewOrbitHold, tested natively) takes the new heading as its anchor instead of copying the
        # old anchor back over it; only an orbit holds the view.
        parse = code('cl_parse.c')
        setangle = parse[parse.index('case svc_setangle:'):parse.index('case svc_setview:')]
        self.assertIn('if (aw_view_turned)', setangle)
        self.assertLess(setangle.index('MSG_ReadAngle'), setangle.index('aw_view_turned ();'))
        self.assertIn('void (*aw_view_turned)(void);', parse)
        view = code('aw_view.c')
        frame = body(view, 'void AW_ViewFrame(void)')
        self.assertIn('forced=view_forced;', frame)
        self.assertLess(frame.index('view_forced=0;'), frame.index('if(!ready)load_settings();'))
        orbit = frame[frame.index('if(view.mode==AW_VIEW_PREVIEW || view.mode==AW_VIEW_VANITY){'):]
        self.assertIn('AW_ViewOrbitHold(&view,cl.viewangles,anchor,mode_before!=view.mode,forced);',
                      orbit[:orbit.index('}')])
        self.assertEqual(frame.count('AW_ViewOrbitHold('), 1)
        self.assertNotIn('VectorCopy(anchor,cl.viewangles);', frame[:frame.index('else if(mode_before==AW_VIEW_PREVIEW)')])
        self.assertIn('aw_view_turned=view_turned;', body(view, 'void AW_ViewInit(void)'))

    def test_relink_keeps_its_cursor_and_draws_the_body_through_its_own_pointer(self):
        # CAMERA-THIRDPERSON-COMBAT-NPC-HIDDEN-36: `ent = aw_view_body (ent)` moved CL_RelinkEntities'
        # cursor onto aw_view.c's static body, so in third person every later entity (every NPC) was
        # read and written past that body and never drawn.
        relink = body(code('cl_main.c'), 'void CL_RelinkEntities')
        self.assertIn('draw = aw_view_body (ent)', relink)
        self.assertIn('cl_visedicts[cl_numvisedicts] = draw;', relink)
        loop = relink[relink.index('for (i=1,ent=cl_entities+1'):]
        self.assertIsNone(re.search(r'(?<![\w.>=!<])\bent\s*=(?!=)', loop[loop.index('{'):]))

    def test_the_body_is_drawn_on_the_frame_the_camera_moves_out(self):
        # WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73: the frame's list is made (CL_RelinkEntities) before the view decides its
        # camera (AW_ViewFrame, from V_RenderView), and it takes the player's body only while chase_active is already
        # on: on the death camera's first frame the body was missing. The view's hook now runs AW_ViewFrame and then
        # puts the body, its parts and items into that frame's list when the camera moved out after the list was made
        # (the rule AW_ViewBodyJoin: tests/aga_view_test.c body_join).
        view = code('aw_view.c')
        init = body(view, 'void AW_ViewInit(void)')
        self.assertIn('aw_view_frame=view_frame;', init)
        self.assertNotIn('aw_view_frame=AW_ViewFrame;', init)
        frame = body(view, 'static void view_frame(void)')
        self.assertLess(frame.index('int behind_at_list=owned'), frame.index('AW_ViewFrame();'))
        self.assertLess(frame.index('AW_ViewFrame();'), frame.index('AW_ViewBodyJoin(behind_at_list,owned,'))
        self.assertIn('ent && ent->model && ent->msgtime==cl.mtime[0],join_draw,join_further,join_add,ent);', frame)
        self.assertIn('return AW_ViewBody((entity_t *)ctx);', body(view, 'static void *join_draw(void *ctx)'))
        self.assertIn('return view_held((entity_t *)drawn);', body(view, 'static void *join_further(void *ctx,void *drawn)'))
        add = body(view, 'static int join_add(void *ctx,void *entry)')
        self.assertIn('if(cl_numvisedicts>=MAX_VISEDICTS){AW_VisedictDropped();return 0;}', add)
        self.assertIn('cl_visedicts[cl_numvisedicts++]=(entity_t *)entry;', add)
        # the list's own rules the join mirrors, and the order that makes it needed
        relink = body(code('cl_main.c'), 'void CL_RelinkEntities')
        self.assertIn('cl_numvisedicts = 0;', relink)
        self.assertIn('if (ent->msgtime != cl.mtime[0])', relink)
        self.assertIn('if (i == cl.viewentity && !chase_active.value)', relink)
        self.assertIn('for(held=0;held<32;held++){', relink)
        render = body(code('view.c'), 'void V_RenderView')
        self.assertLess(render.index('aw_view_frame ();'), render.index('V_CalcRefdef ();'))
        self.assertLess(render.index('aw_view_frame ();'), render.index('V_RenderCameraView ();'))
        status = body(view, 'static void command(void)')
        self.assertIn('put into that frame\'s list %lu times (%lu entries the "', status)

    def test_the_body_leaves_the_list_on_the_frame_the_camera_moves_in(self):
        # WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73, the way back: when the camera moves into the player after the list was
        # made (a retry ends the death camera, a switch back to first person), that frame's list held the body, its
        # parts and items, drawn from the first-person eye beside the hands. The hook takes the view's own entities
        # out after the view decided (the rule AW_ViewBodyLeave: tests/aga_view_test.c body_leave).
        view = code('aw_view.c')
        frame = body(view, 'static void view_frame(void)')
        self.assertLess(frame.index('AW_ViewFrame();'),
                        frame.index('count=AW_ViewBodyLeave(behind_at_list,owned,cl_numvisedicts,leave_own,leave_move,NULL);'))
        self.assertIn('if(count<cl_numvisedicts){body_leaves++;body_leave_last=(unsigned long)(cl_numvisedicts-count);'
                      'cl_numvisedicts=count;}', frame)
        self.assertIn('return own_entity(cl_visedicts[i]);', body(view, 'static int leave_own(void *ctx,int i)'))
        self.assertIn('cl_visedicts[to]=cl_visedicts[from];', body(view, 'static void leave_move(void *ctx,int to,int from)'))
        # the view's own entities are exactly those view_held and AW_ViewBody hand out
        own = body(view, 'static int own_entity(const entity_t *e)')
        for text in ('e==&body', 'e==&held_body', 'e>=part_ents && e<part_ents+AW_PARTS_MAX',
                     'e>=inventory_held && e<inventory_held+2'):
            self.assertIn(text, own)
        handed = set(re.findall(r'held_draws\[held_draw_count\+\+\]=([^;]+);', view))
        self.assertEqual(handed, {'&part_ents[i]', 'out', '&held_body'})
        self.assertEqual(set(re.findall(r'entity_t \*out=([^;]+);', view)), {'&inventory_held[kind]'})
        self.assertIn('return &body;', body(view, 'entity_t *AW_ViewBody(entity_t *ent)'))
        status = body(view, 'static void command(void)')
        self.assertIn('taken out of that frame\'s list %lu times (%lu entries "', status)

    def test_dbg_drawlist_writes_one_frames_list_as_drawn(self):
        # WEREWOLF-DEATH-SHOWS-NORMAL-BODY-73: to name what the death camera's first frame drew, dbg drawlist writes one
        # frame's draw list (every entity: what it is, its model, origin, angles, frame, skin, its drawn box and the
        # part of the frame that listed it) to the console and drawlist.txt in the remote folder, for the next frame or
        # the frame the death camera starts (the rules: tests/aga_view_test.c drawlist)
        view = code('aw_view.c')
        init = body(view, 'void AW_ViewInit(void)')
        self.assertIn('Cmd_AddCommand("aw_drawlist",drawlist_command);aw_drawlist_hook=drawlist_frame;', init)
        # the renderer writes it after the entities are drawn: the NPCs' copies from parts are in the list then, and a
        # skeletal model's box is the pose of that frame
        rmain = code('r_main.c')
        self.assertIn('void (*aw_drawlist_hook)(void);', rmain)
        render = body(rmain, 'void R_RenderView_ (void)')
        self.assertLess(render.index('R_DrawEntitiesOnList ();'), render.index('aw_drawlist_hook ();'))
        self.assertLess(render.index('aw_drawlist_hook ();'), render.index('R_DrawViewModel();'))
        # armed in the view's hook: the marks of the frame (relink, the body join) and the death camera's start
        frame = body(view, 'static void view_frame(void)')
        self.assertIn('death_at_list=view.mode==AW_VIEW_DEATH', frame)
        self.assertIn('drawlist_join_end=cl_numvisedicts;drawlist_relink_end=cl_numvisedicts-n;drawlist_why=drawlist_mode;',
                      frame)
        self.assertLess(frame.index('AW_ViewBodyLeave('), frame.index('drawlist_due=AW_DrawListDue(&drawlist_mode,'
                                                                       'view.mode==AW_VIEW_DEATH && !death_at_list);'))
        write = body(view, 'static void drawlist_frame(void)')
        self.assertLess(write.index('if(!drawlist_due)return;'), write.index('AW_RemotePath('))
        self.assertLess(write.index('drawlist_due=0;'), write.index('drawlist_put('))
        for text in ('drawn=AW_GuardTorchEntity(listed);', 'drawlist_who(who,sizeof who,listed,drawn);',
                     'drawlist_model(what,sizeof what,drawn);', 'e->origin[0],e->origin[1],e->origin[2],e->angles[0],'
                     'e->angles[1],e->angles[2],e->frame,e->skinnum', 'drawlist_flush(&out);', 'r_refdef.vieworg[0]',
                     'cl.worldmodel?cl.worldmodel->name:"none"'):
            self.assertIn(text, write)
        who = body(view, 'static void drawlist_who(char *out,int size,const entity_t *listed,const entity_t *drawn)')
        for text in ('listed>=cl_entities && listed<cl_entities+MAX_EDICTS', 'cl_static_entities+MAX_STATIC_ENTITIES',
                     'cl_temp_entities+MAX_TEMP_ENTITIES', 'own_entity(listed)', 'aw_talk_original(listed)'):
            self.assertIn(text, who)
        model = body(view, 'static void drawlist_model(char *out,int size,const entity_t *e)')
        self.assertIn('m->needload==VIEW_NL_UNREFERENCED?", its slot released":""', model)
        self.assertIn('R_AliasEntityBox(e,lo,hi)', model)
        self.assertIn('AW_RemoteAppend(DRAWLIST_FILE,o->buf,o->len);', body(view, 'static void drawlist_flush('))
        self.assertIn('#define DRAWLIST_FILE "drawlist.txt"', view)
        # least memory: nothing allocated, the 2 KB buffer only on the stack of a write, a few numbers kept
        names = re.findall(r'^static [^(\n=;]*?\b(drawlist_\w+)\(', view, flags=re.M)
        self.assertEqual(sorted(names), ['drawlist_command', 'drawlist_flush', 'drawlist_frame', 'drawlist_model',
                                         'drawlist_put', 'drawlist_who'])
        for name in names:
            text = body(view, name + '(')
            for alloc in ('malloc', 'calloc', 'realloc', 'Z_Malloc', 'Hunk_', 'Cache_Alloc', 'AW_TryMalloc', 'strdup'):
                self.assertNotIn(alloc, text, name)
        self.assertEqual(re.findall(r'\bdrawlist_out_t\s+(\w+)\s*;', view), ['out'])
        self.assertNotIn('static drawlist_out_t', view)
        command = body(view, 'static void drawlist_command(void)')
        for word in ('"next"', '"death"', '"off"'):
            self.assertIn(word, command)
        # the help, the commands page and the feature page in the same change
        rows = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        row = next(line for line in rows.splitlines() if line.startswith('DIAGNOSTICS|drawlist|aw_drawlist|'))
        for words in ('next', 'death', 'off', 'drawlist.txt', 'remote folder'):
            self.assertIn(words, row)
        page = (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn(row.split('|', 3)[3], page)
        self.assertIn('`dbg drawlist death`', (ROOT / 'docs/THIRD_PERSON.md').read_text(encoding='utf-8'))

    def test_held_torch_comes_back_after_eviction_and_shows_in_the_inventory(self):
        # PLAYER-TORCH-THIRDPERSON-38: the held torch alias was drawn only while Cache_Check found it;
        # after any eviction the raised arm stayed (the renderer reloads the body) and the torch never
        # returned. The inventory picture never drew it at all.
        view = code('aw_view.c')
        held = body(view, 'static entity_t *view_held')
        self.assertIn('held_ready()', held)
        self.assertNotIn('Cache_Check(&held_model->cache)', held)
        ready = body(view, 'static int held_ready')
        self.assertIn('AW_ViewHeldRetry(', ready)
        self.assertIn('Mod_ForName(held_path,false)', ready)
        self.assertIn('held_ready()', body(view, 'int AW_ViewInventoryHeld'))
        self.assertIn('AW_ViewInventoryHeld(', body(code('aw_head.c'), 'int AW_InventoryPreviewDraw'))

    def test_no_engine_loop_moves_its_pointer_cursor(self):
        # Island-wide sweep: a `for (...,p=array...; ...; ...,p++)` loop never reassigns p in its body.
        offenders = []
        for path in sorted(SRC.glob('*.c')):
            text = re.sub(r'/\*.*?\*/|//[^\n]*', '', path.read_text(encoding='utf-8', errors='replace'), flags=re.S)
            for m in re.finditer(r'\bfor\s*\(([^;]*);[^;]*;[^)]*,\s*(\w+)\s*\+\+\s*\)\s*\{', text):
                cursor = m.group(2)
                if not re.search(r'\b' + cursor + r'\s*=\s*&?[A-Za-z_]', m.group(1)):
                    continue                                   # an index, not a pointer cursor
                start, depth = m.end() - 1, 0
                for i in range(start, len(text)):
                    depth += {'{': 1, '}': -1}.get(text[i], 0)
                    if depth == 0:
                        break
                if re.search(r'(?<![\w.>=!<+\-*/&|^%])\b' + cursor + r'\s*=(?!=)', text[start:i]):
                    offenders.append('%s:%d %s' % (path.name, text[:m.start()].count('\n') + 1, cursor))
        self.assertEqual(offenders, [])

    def test_vanity_full_view_hides_the_interface_and_comes_back(self):
        # Maintainer request 2026-10-11: the vanity orbit shows the world alone, full screen (photo mode's view
        # without its notices); default on, saved, aw_vanity_fullview 0 keeps the HUD.
        view = (SRC / 'aw_view.c').read_text(encoding='utf-8')
        self.assertIn('static cvar_t fullview_cvar={"aw_vanity_fullview","1",true};', view)
        self.assertIn('Cvar_RegisterVariable(&fullview_cvar);', view)
        self.assertIn('aw_view_fullscreen=AW_ViewVanityFullscreen;', code('aw_view.c'))
        full = body(code('aw_view.c'), 'int AW_ViewVanityFullscreen')
        for part in ('owned', 'view.mode==AW_VIEW_VANITY', 'death.stage==AW_DEATH_NONE', 'fullview_cvar.value'):
            self.assertIn(part, full)
        screen = code('screen.c')
        # (and the hidden HUD, Ctrl+Alt+H: UI-HUD-TOGGLE-KEY-51)
        self.assertIn('return AW_PhotoModeActive () || (aw_view_fullscreen && aw_view_fullscreen ()) || aw_hud_hidden;',
                      body(screen, 'static int SCR_AWFullView'))
        calc = body(screen, 'static void SCR_CalcRefdef')
        self.assertIn('if (cl.intermission || SCR_AWFullView ())', calc)
        self.assertNotIn('AW_PhotoModeActive', calc)
        update = body(screen, 'void SCR_UpdateScreen')
        # the view size follows the orbit without a cvar change: entering and leaving recalculate the view
        self.assertIn('if (SCR_AWFullView () != scr_aw_full_view)', update)
        self.assertLess(update.index('scr_aw_full_view = SCR_AWFullView ();'), update.index('SCR_CalcRefdef ();'))
        self.assertIn('vanity = SCR_AWFullView () && !AW_PhotoModeActive ();', update)
        # DEATH-VIEW-FULL-SCREEN-79: 'bare' is that full view without a death (the next test)
        for draw, flag in (('Sbar_Draw ();', 'vanity'), ('AW_SceneDraw();', 'vanity'), ('AW_UIDraw();', 'bare'),
                           ('AW_GalleryDraw();', 'bare'), ('AW_UIOuterFrame();', 'vanity')):
            tail = update[update.index('vanity = SCR_AWFullView ()'):]
            guard = tail[:tail.index(draw)].rsplit('if (', 1)[1]
            self.assertIn('!' + flag, guard, draw)
        help_text = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('fullview on/off', help_text)
        self.assertIn('aw_vanity_fullview', (ROOT / 'docs/THIRD_PERSON.md').read_text(encoding='utf-8'))

    def test_a_death_is_full_screen_without_the_bars(self):
        # DEATH-VIEW-FULL-SCREEN-79: the death camera takes the orbit's full view whatever aw_vanity_fullview says; the
        # first-person death view (aw_view_death 0) keeps the bars. What a dead player still reads stays on the picture.
        full = body(code('aw_view.c'), 'int AW_ViewVanityFullscreen')
        # asked before this frame's camera step (V_RenderView's aw_view_frame), so it foresees that step: a death that
        # begins in it, and for a living player nothing of a scene left over; before the orbit, which a death ends
        for part in ('local_player() && AW_PlayerDead()', 'AW_StoryViewAllowed()', 'death_camera()',
                     'view.mode==AW_VIEW_DEATH'):
            self.assertIn(part, full)
            self.assertLess(full.index(part), full.index('orbit.active'), part)
        frame = body(code('aw_view.c'), 'void AW_ViewFrame')
        self.assertLess(frame.index('if(!AW_StoryViewAllowed()){'), frame.index('begin_death();'))
        self.assertIn('if(!dead && death_over){death_over=0;death_rect[1]=r_refdef.vrect;}', frame)
        self.assertIn('if(death.stage!=AW_DEATH_NONE)death_over=1;', body(code('aw_view.c'), 'static void end_death'))
        self.assertIn('if(death.stage==AW_DEATH_NONE)view.mode=view.primary;', code('aw_view.c'))   # dbg setpov off
        begin = body(code('aw_view.c'), 'static void begin_death')
        self.assertIn('if(death_camera())view.mode=AW_VIEW_DEATH;', begin)
        # every end of a death leaves the death camera, and the bars come back with the next frame's full view test
        self.assertIn('if(view.mode==AW_VIEW_DEATH)view.mode=view.primary;', body(code('aw_view.c'), 'static void end_death'))
        update = body(code('screen.c'), 'void SCR_UpdateScreen')
        self.assertIn('bare = vanity && !AW_PlayerDead ();', update)
        after = update[update.index('bare = vanity'):]
        # the death box: no full view test between it and the drawing
        box = after[:after.index('aw_view_draw ();')]
        self.assertNotIn('vanity', box.rsplit('if (!clean)', 1)[1])
        # the Arena's result and rematch screen are the gallery's drawing, its taunt line the notice's
        self.assertIn('if(arena){AW_ArenaDraw();return;}', body(code('aw_gallery.c'), 'void AW_GalleryDraw(void)'))
        self.assertIn('| not shown: the picture fills the screen',
                      (ROOT / 'docs/THIRD_PERSON.md').read_text(encoding='utf-8'))

    DEATH_STUBS = r"""
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <stdint.h>
#include "aw_view.h"
#include "aw_savelist.h"
#define VectorCopy(a,b) ((b)[0]=(a)[0],(b)[1]=(a)[1],(b)[2]=(a)[2])
#define ROLL 2
#define AW_PARTS_MAX PARTS_MAX_OF_THE_ENGINE
typedef struct {const char *name,*string;int archive;float value;} cvar_t;
static cvar_t death_cvar={"d","1",1,1},death_pause_cvar={"p","1.5",1,1.5f},retry_cvar={"r","1",0,0},fullview_cvar={"f","1",1,1};
static struct {int mode,primary;float orbit_yaw,orbit_pitch;} view;
static struct {int active,photo;} orbit,fight;
static struct {float viewangles[3];} cl;
static struct {char name[32];} aw_story={"Hors"};
static struct {int group;} body_play;
static float death_angles[3];static aw_death_t death;static int owned=1,death_arena,acted,death_over,save_slot=-1;
static int death_mouse_x,death_mouse_y;static char save_label[64];
static int host_framecount=1,dead;
static double host_frametime=.1;
static int parts_left,parts_exist=1,asked_body;      /* the body: PARTS_LEFT of it still loading, one a call */
static int old_body;                                 /* the clothes before are drawn while the new ones load */
static int body_ready(void){asked_body++;if(!parts_exist)return 0;if(parts_left>0)parts_left--;return old_body || parts_left==0;}
static int parts_pending(void){return parts_exist && parts_left>0;}
static void *local_player(void){return &cl;}
static int AW_PlayerDead(void){return dead;}
static int AW_StoryViewAllowed(void){return 1;}
static int AW_ArenaActive(void){return 0;}
static int AW_CombatRetryAvailable(void){return 0;}
static int AW_CombatRetry(void){return 0;}
static int AW_CombatDeathMusicPlayed(void){return 1;}
static void AW_MusicDeath(void){}
static void IN_AWClearButtons(void){}
static void AW_UISubtitle(const char *a,const char *b,int c){(void)a;(void)b;(void)c;}
static void Cbuf_AddText(const char *t){(void)t;}
static void Con_Printf(const char *f,...){(void)f;}
static float death_seconds(void){return 1.6666f;}
/* the question and its save: tests/test_death_question.py */
static aw_save_head_t death_save;static int death_unseen;
static int death_find_save(void){save_slot=3;return 1;}
"""
    DEATH_MAIN = r"""
/* a screen update as the engine runs it: the picture sized (screen.c asks twice when the answer changed), then the camera step */
static int full;
static void update(void){
    if(AW_ViewVanityFullscreen()!=full)full=AW_ViewVanityFullscreen();
    if(dead && death.stage==AW_DEATH_NONE)begin_death();
    else if(!dead && death.stage!=AW_DEATH_NONE)end_death();
    host_framecount++;
}
static void start(int left,int exist){
    memset(&death,0,sizeof(death));view.mode=view.primary=AW_VIEW_FIRST;full=dead=0;parts_left=left;parts_exist=exist;asked_body=0;
    host_framecount++;update();dead=1;}
int main(void){
    int i,left[]={0,1,2,5,21};
    for(i=0;i<5;i++){start(left[i],1);update();printf("left %d: full %d camera %d\n",left[i],full,view.mode==AW_VIEW_DEATH);
        update();printf("next: full %d camera %d\n",full,view.mode==AW_VIEW_DEATH);}
    start(0,0);update();printf("no body: full %d camera %d asked %d\n",full,view.mode==AW_VIEW_DEATH,asked_body);
    death_cvar.value=0;start(0,1);update();printf("off: full %d camera %d\n",full,view.mode==AW_VIEW_DEATH);death_cvar.value=1;
    /* screen updates that draw no world (a window over it): asked, no camera step; the body is ready in a later one */
    start(0,0);for(i=0;i<3;i++){full=AW_ViewVanityFullscreen();host_framecount++;}
    parts_exist=1;update();printf("later: full %d camera %d\n",full,view.mode==AW_VIEW_DEATH);
    /* the camera step without the question before it */
    start(3,1);begin_death();printf("step alone: camera %d\n",view.mode==AW_VIEW_DEATH);
    dead=0;update();update();printf("alive: full %d camera %d\n",full,view.mode==AW_VIEW_DEATH);
    /* the question 1.5 s after the fall; 0 at once; a setting past its range at its end */
    start(0,1);update();printf("fall %.2f pause %.2f\n",death.fall,death.pause);
    death_pause_cvar.value=0;start(0,1);update();printf("pause %.2f\n",death.pause);
    death_pause_cvar.value=99;start(0,1);update();printf("pause %.2f\n",death.pause);
    death_pause_cvar.value=-2;start(0,1);update();printf("pause %.2f\n",death.pause);
    /* new clothes still loading over a body that can be drawn: the death camera at once, with nothing loaded to the end */
    old_body=1;start(9,1);update();printf("old body: full %d camera %d asked %d\n",full,view.mode==AW_VIEW_DEATH,asked_body);
    return 0;}
"""

    def test_the_picture_and_the_death_camera_agree_from_the_first_frame(self):
        # DEATH-VIEW-FULL-SCREEN-79: the screen sizes the picture before the camera step, and asking whether the body is
        # there loads some of it: a body whose last part came between the two gave the death camera in the small picture.
        # The engine's own functions, run in the engine's order, with bodies that need 0 to 21 more parts.
        view = (SRC / 'aw_view.c').read_text(encoding='utf-8')

        def whole(*names):
            return [name + body(view, name)[1:] + '\n' for name in names]
        parts = [view[view.index('static int death_camera_frame=-1,'):view.index('static int death_camera(void) {')]]
        parts += whole('static int death_camera(void) {', 'int AW_ViewVanityFullscreen(void) {', 'static float death_pause(void) {')
        most = re.search(r'#define AW_PARTS_MAX (\d+)', (SRC / 'aw_player_parts.h').read_text(encoding='utf-8')).group(1)
        stubs = self.DEATH_STUBS.replace('PARTS_MAX_OF_THE_ENGINE', most)
        parts += whole('static void begin_death(void) {', 'static void end_death(void) {')
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'death.c').write_text(stubs + ''.join(parts) + self.DEATH_MAIN, encoding='utf-8')
            subprocess.run(['cc', '-Wall', '-Wno-unused-function', *UBSAN, '-I', str(SRC), '-o', tmp + '/death', tmp + '/death.c',
                            str(SRC / 'aw_view_rules.c'), '-lm'], check=True)
            rows = subprocess.run([tmp + '/death'], check=True, capture_output=True, text=True).stdout.splitlines()
        want = []
        for left in (0, 1, 2, 5, 21):
            want += ['left %d: full 1 camera 1' % left, 'next: full 1 camera 1']
        want += ['no body: full 0 camera 0 asked 1', 'off: full 0 camera 0', 'later: full 1 camera 1', 'step alone: camera 1',
                 'alive: full 0 camera 0', 'fall 1.67 pause 1.50', 'pause 0.00', 'pause 10.00', 'pause 0.00',
                 'old body: full 1 camera 1 asked 1']
        self.assertEqual(rows, want)

    def test_the_death_camera_looks_down_after_the_body(self):
        # the body falls towards the camera: with the player's own pitch it left the picture and the pause showed a bare floor
        view = (SRC / 'aw_view.c').read_text(encoding='utf-8')
        self.assertIn('static cvar_t death_follow_cvar={"aw_death_follow","1",true};', view)
        self.assertIn('Cvar_RegisterVariable(&death_follow_cvar);', view)
        camera = body(view, 'int AW_ViewCamera(void) {')
        # after the obstacle's pull-in: the camera's place is the previous one, only the pitch turns
        turn = camera.index('death_body_pitch(r_refdef.vieworg)')
        self.assertLess(camera.index('VectorMA(focal,-d,forward,r_refdef.vieworg);'), turn)
        self.assertLess(turn, camera.index('VectorCopy(angles,r_refdef.viewangles);'))
        self.assertIn('AW_DeathPitch(angles[PITCH],to,fallen,1)', camera)   # driven in tests/test_death_camera.py
        self.assertIn('deathfollow on/off', (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8'))
        self.assertIn('`aw_death_follow`', (ROOT / 'docs/THIRD_PERSON.md').read_text(encoding='utf-8'))

    def test_the_pause_before_the_question_is_a_saved_setting(self):
        view = (SRC / 'aw_view.c').read_text(encoding='utf-8')
        self.assertIn('static cvar_t death_pause_cvar={"aw_death_pause","1.5",true};', view)
        self.assertIn('Cvar_RegisterVariable(&death_pause_cvar);', view)
        self.assertIn('if(!Q_strcasecmp(a,"deathpause") && Cmd_Argc()<=3){', body(view, 'static void command(void)'))
        self.assertIn('deathpause N', (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8'))
        page = (ROOT / 'docs/THIRD_PERSON.md').read_text(encoding='utf-8')
        self.assertIn('`dbg camera deathpause N`', page)
        self.assertIn('`aw_death_pause`', page)

    def test_a_full_view_is_the_whole_screen_at_every_view_size(self):
        # DEATH-VIEW-FULL-SCREEN-79: a full view at viewsize 80 left a frame of 32 and 20 pixels round the picture
        calc = body(code('screen.c'), 'static void SCR_CalcRefdef')
        full = calc.index('r_full_view = SCR_AWFullView ();')
        self.assertLess(full, calc.index('R_SetVrect (&vrect, &scr_vrect, sb_lines);'))
        self.assertLess(full, calc.index('R_ViewChanged (&vrect, sb_lines, vid.aspect);'))
        text = (SRC / 'r_main.c').read_text(encoding='latin-1')
        start = text.index('int\t\tr_full_view;')
        source = text[start:text.index('\n}\n', start) + 3]
        cases = ((0, 100, 48), (1, 100, 0), (0, 80, 48), (1, 80, 0), (1, 80, 48), (1, 30, 0), (1, 120, 0))
        program = ('#include <stdio.h>\ntypedef struct {int x,y,width,height;} vrect_t;\n'
                   'typedef struct {float value;} cvar_t;\ncvar_t scr_viewsize,lcd_x;struct {int intermission;} cl;\n' + source +
                   'int main(void){vrect_t in={0,0,320,200},out;\n' +
                   ''.join('r_full_view=%d;scr_viewsize.value=%d;R_SetVrect(&in,&out,%d);'
                           'printf("%%d %%d %%d %%d\\n",out.x,out.y,out.width,out.height);\n' % c for c in cases) +
                   'return 0;}\n')
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'vrect.c').write_text(program, encoding='latin-1')
            subprocess.run(['cc', '-Wall', *UBSAN, '-o', tmp + '/vrect', tmp + '/vrect.c'], check=True)
            rows = subprocess.run([tmp + '/vrect'], check=True, capture_output=True, text=True).stdout.splitlines()
        whole = '0 0 320 200'
        self.assertEqual(rows, ['0 0 320 152', whole, '32 0 256 152', whole, whole, whole, whole])

    def test_the_hidden_hud_never_stops_the_arena(self):
        # DEATH-VIEW-FULL-SCREEN-79: the Arena's setup, title, result and rematch run in its drawing, which the hidden HUD
        # (Ctrl+Alt+H) skipped: a rematch after a lost fight never started. It hides the fight's lines only.
        update = body(code('screen.c'), 'void SCR_UpdateScreen')
        self.assertRegex(update, r'if \(!AW_PhotoModeActive\(\) && \(!bare \|\| \(aw_hud_hidden && AW_ArenaActive \(\)\)\)\)\s*'
                                 r'AW_GalleryDraw\(\);')
        draw = body(code('aw_arena.c'), 'void AW_ArenaDraw')
        fight = draw[draw.index('phase==PHASE_FIGHT'):]
        hidden = fight.index('if(aw_hud_hidden){')
        self.assertLess(fight.index('aggro_tick();'), hidden)
        self.assertLess(hidden, fight.index('text_at('))
        self.assertIn('if(mode==MODE_SOUNDS)sounds_tick(label,sizeof(label));', fight[hidden:fight.index('text_at(')])
        # the help asked for with F1 holds the keys, so it shows with the HUD hidden too, until it is closed
        self.assertIn('if(!help)return;', fight[hidden:fight.index('text_at(')])
        self.assertNotIn('aw_hud_hidden', draw[:draw.index('phase==PHASE_FIGHT')])

    def test_vanity_full_view_changes_no_render_setting(self):
        # Maintainer 2026-10-11 14:39: "that does NOT mean you disable fog and such": only the interface hides and
        # the view grows; fog, lighting, sky, draw distance and noclip stay exactly as in play.
        view = code('aw_view.c')
        full = body(view, 'int AW_ViewVanityFullscreen')
        screen_full = body(code('screen.c'), 'static int SCR_AWFullView')
        for text in (full, screen_full):
            for setting in ('aw_fog', 'photomode', 'noclip', 'Cvar_Set', 'r_draw', 'aw_draw'):
                self.assertNotIn(setting, text)
        self.assertNotIn('Cvar_Set', body(view, 'void AW_ViewFrame').split('set_chase(AW_ViewBehind(&view));')[0]
                         .replace('Cvar_SetValue(view_cvar.name', '').replace('Cvar_SetValue(distance_cvar.name', ''))
        # photo mode keeps its own overrides; the orbit never enters photo mode
        self.assertNotIn('AW_PhotoModeSet', view)

    def test_the_game_screen_never_moves_and_clicks_carry_no_amiga_qualifier(self):
        # UI-MAP-CLICK-DRAGS-SCREEN-36: a click (map drags, right+left combos) with an Amiga qualifier, held or
        # latched by a crashed program, dragged the game screen down over the AmigaDOS screen.
        vid = code('vid_amiga.c')
        self.assertIn('SA_Draggable,   FALSE,', vid)
        sys_c = code('sys_amiga.c')
        mouse = body(sys_c, 'struct InputEvent *AW_InputGuardMouse')
        self.assertIn('IntuitionBase->FirstScreen==video_window->WScreen', mouse)
        self.assertIn('if(e->ie_Class==IECLASS_RAWMOUSE)e->ie_Qualifier&=~(IEQUALIFIER_LCOMMAND|IEQUALIFIER_RCOMMAND);', mouse)
        entry = sys_c[sys_c.index('_AW_InputGuardEntry:'):]
        self.assertLess(entry.index('jsr _AW_InputGuardMouse'), entry.index('jsr _AW_InputGuardEvents'))
        self.assertIn('move.l %d0,-(%sp)', entry[:entry.index('jsr _AW_InputGuardEvents')])

    def test_a_toggle_pov_tap_between_frames_still_switches(self):
        # CAMERA-POV-TAP-LOST-36: press and release before the next frame lost the switch.
        view = code('aw_view.c')
        self.assertIn('pov_down=pov_tapped=1;', view)
        frame = body(view, 'void AW_ViewFrame')
        self.assertIn('if(pov_tapped && !pov_down)AW_ViewPOVTap(&view,&rules);', frame)
        self.assertIn('pov_tapped', frame[frame.index('input=input_seen'):])
        self.assertIn('input_seen=pov_tapped=0;', frame)

    def test_default_bindings_toggle_pov_tab_and_wheel_zoom(self):
        keymaps = (ROOT / 'config/keymaps.cfg').read_text(encoding='utf-8')
        self.assertIn('bind "TAB" +aw_pov', keymaps)
        self.assertIn('bind "MWHEELUP" "aw_view_zoom 1"', keymaps)
        self.assertIn('bind "MWHEELDOWN" "aw_view_zoom -1"', keymaps)
        migrate = body(code('keys.c'), 'void AW_ControlsMigrate')
        self.assertIn('Key_SetBinding(K_TAB,"+aw_pov")', migrate)
        self.assertIn('Key_SetBinding(K_MWHEELUP,"aw_view_zoom 1")', migrate)
        view = code('aw_view.c')
        for command in ('"+aw_pov"', '"-aw_pov"', '"aw_view_zoom"', '"aw_camera"'):
            self.assertIn('Cmd_AddCommand(' + command, view)

    def test_console_aliases_and_docs(self):
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        for word in ('camera', 'pov', 'thirdperson'):
            self.assertIn('VIDEO|' + word + '|aw_camera|', catalogue)
        # the engine reads catalogue lines of at most 383 characters (aw_console.c DEBUG_LINE)
        self.assertTrue(all(len(line) < 384 for line in catalogue.splitlines()))
        page = (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('`dbg camera`', page)
        doc = (ROOT / 'docs/THIRD_PERSON.md').read_text(encoding='utf-8')
        for text in ('fVanityDelay', 'Tab', 'aw_death_retry', '--player-body', 'dbg camera'):
            self.assertIn(text, doc)

    def test_vanity_camera_command(self):
        view = code('aw_view.c')
        self.assertIn('Cmd_AddCommand("aw_vanitycam",vanity_command);', view)
        command = body(view, 'static void vanity_command(void)')
        for word in ('"on"', '"now"', '"auto"', '"off"', '"delay"', '"default"'):
            self.assertIn(word, command)
        self.assertIn('Cvar_SetValue(vanity_cvar.name,1)', command)      # auto = the original (aw_view_vanity 1)
        self.assertIn('Cvar_SetValue(vanity_cvar.name,0)', command)      # off (saved cvar)
        self.assertIn('vanity_start()', command)
        self.assertIn('rules.vanity_delay=d;', command)                  # test delay: the rules, not the cvar or file
        self.assertIn('rules.vanity_delay=vanity_delay_setting=v;', view)  # the game's own fVanityDelay is kept
        # an orbit started by hand runs also with the automatic orbit off, until any input
        # and never while the combat playground or an Arena fight runs (CREATURE-SOUNDS-CLIFFRACER-SILENT-58)
        # and the automatic one not while dbg vanish photo holds the view (DBG-VANISH-PHOTO-MODE-72; the rule's table:
        # tests/aga_view_test.c)
        self.assertIn('AW_ViewVanityAllowed(AW_ViewVanityEnabled(vanity_cvar.value!=0,vanity_forced,\n'
                      '                    AW_VANISH_PHOTO_HELD()),body_ready(),AW_ArenaActive())', view)
        self.assertIn('vanity_start();', body(view, 'static void command(void)'))   # dbg camera vanity now stays
        # console keys are not play input (the orbit started from the console survives closing it)
        self.assertIn('if(down && key_dest==key_game)input_seen=1;', body(view, 'void AW_ViewInput'))
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('VIDEO|vanitycamera|aw_vanitycam|', catalogue)
        self.assertIn('VIDEO|vanitycam|aw_vanitycam|same as vanitycamera', catalogue)
        self.assertIn('`dbg vanitycamera`', (ROOT / 'docs/THIRD_PERSON.md').read_text(encoding='utf-8'))

    def test_one_fight_check_for_battle_music_and_waiting(self):
        """WAIT-DURING-COMBAT-36: the battle music asks the fighter rule (fights_you: alive, the player's, within
        OpenMW's actors processing range; COMBAT-MUSIC-NEVER-ENDS-65), and the music alone adds its hold for a fighter
        that fled (music_counts). The wait refusal asks the rest's one check (aw_wait.c AW_RestEnemiesNear,
        REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75: getEnemiesNearby, the same range, no pure water creature)."""
        combat = code('aw_combat.c')
        in_combat = body(combat, 'int AW_PlayerInCombat(void) {')
        self.assertIn('if(you.dead)return 0;', in_combat)
        self.assertIn('if(fights_you(&slots[i],p,NULL))return 1;', in_combat)
        self.assertIn('if(!fights_you(&slots[i],p,beyond))continue;',
                      body(combat, 'static int music_counts(edict_t *p,int *beyond,int *away) {'))
        self.assertIn('int want=!you.dead && music_counts(p,NULL,NULL)>0;', body(combat, 'void AW_CombatPhysics'))
        wait = code('aw_wait.c')
        self.assertIn('if(AW_RestEnemiesNear(svs.clients?svs.clients[0].edict:NULL,NULL,0)>0){enemies_notice();return;}',
                      body(wait, 'static void wait_open'))
        self.assertIn('AW_RestEnemiesNear(svs.clients[0].edict,NULL,0)>0){close_modal();return 1;}', wait)
        # the same range for both: OpenMW's actors processing range in original units
        self.assertIn('#define PROCESSING_RANGE 7168.0f', combat)
        self.assertIn('#define AW_REST_ENEMY_RANGE 7168.0f', (SRC / 'aw_rest.h').read_text(encoding='utf-8'))
        self.assertIn('"sNotifyMessage2 "', body(wait, 'static void enemies_notice'))
        import prepare_player_view
        self.assertIn('sNotifyMessage2', prepare_player_view.STRINGS)

    def test_death_scene_music_retry_and_choices(self):
        view = code('aw_view.c')
        begin = body(view, 'static void begin_death')
        self.assertIn('if(!AW_CombatDeathMusicPlayed())AW_MusicDeath();', begin)
        self.assertIn('AW_CombatRetryAvailable()', begin)
        self.assertIn('retry_cvar.value', begin)
        find = body(view, 'static int death_find_save')
        self.assertIn('death_find_save();', begin)
        # DEATH-BOX-SAVE-MAP-ID-79: the save by the save list's own name, as long as the box draws whole; no map ID
        self.assertIn('AW_SaveLatest(AW_SaveProfile(),NULL,0)', find)
        self.assertIn('AW_SaveSlotName(AW_SaveProfile(),slot,death_question_fits,name,sizeof(name),&head)', find)
        self.assertNotIn('AW_SaveDescription(', view)
        fits = body(view, 'static int death_question_fits')
        self.assertIn('AW_UILine(p,AW_DEATHBOX_W-12-16,line,sizeof(line))', fits)
        self.assertIn('return n<4;', fits)
        self.assertIn('else death_question(save_label,text,sizeof(text));', body(view, 'void AW_ViewDraw(void)'))
        name = body(code('aw_savemenu.c'), 'int AW_SaveSlotName(')
        self.assertIn('AW_SaveSlotCheck(profile,slot,&h)!=AW_SLOT_OK', name)   # the save a load takes
        self.assertIn('fill_row(&r,&h,slot);', name)                           # the list's own row
        choose = body(view, 'static void choose')
        self.assertIn('AW_CombatRetry()', choose)
        self.assertIn('AW_SaveReadChecked(AW_SaveProfile(),save_slot,&death_save)', choose)   # the save it named
        self.assertIn('"disconnect\\naw_main_menu\\n"', choose)
        self.assertIn('static cvar_t retry_cvar={"aw_death_retry","1"};', (SRC / 'aw_view.c').read_text(encoding='utf-8'))


class DeadPlayerShowsAndDoesNothing(unittest.TestCase):
    """Project rule (PLAYER-DEATH-LIMBO-35): dead in a fight, you cannot talk to anyone or interact, and no names or
    hints show. One predicate (quakedef.h AW_PlayerDead) that every such path asks."""

    def test_one_predicate_behind_the_input_lock(self):
        quake = (SRC / 'quakedef.h').read_text(encoding='utf-8')
        self.assertIn('static inline int AW_PlayerDead(void)', quake)
        self.assertIn('svs.clients[0].edict->v.health<=0', body(quake, 'static inline int AW_PlayerDead'))
        self.assertIn('AW_PlayerDead()', body(code('aw_view.c'), 'int AW_DeathLocked'))
        self.assertIn('AW_UISubtitle("","",0);', body(code('aw_view.c'), 'static void begin_death'))

    def test_no_name_no_hint_no_prompt_no_use(self):
        scene = code('aw_scene.c')
        self.assertIn('AW_PlayerDead()', body(scene, 'const char *AW_SceneTargetName(void)'))   # names, driver, harvest
        self.assertIn('AW_PlayerDead()', body(scene, 'void AW_SceneDraw(void)'))              # door/opening/NPC prompts
        use = body(scene, 'int AW_SceneUse(void)')
        self.assertLess(use.index('AW_PlayerDead()'), use.index('travel_use()'))               # before any use
        self.assertLess(use.index('AW_PlayerDead()'), use.index('sight_plant_use()'))   # AW_HarvestUse (TREES-DEPTH-56)
        # E, attack, jump and impulses (talk to NPCs: impulse 201) go through the input lock
        intro = code('aw_intro.c')
        for name in ('int AW_IntroButtons(', 'int AW_IntroImpulse(', 'void AW_IntroMove('):
            self.assertIn('dead_locked()', body(intro, name), name)

    def test_no_crosshair_no_enemy_bar_no_pick(self):
        view = code('view.c')
        draw = view[view.index('AW_TorchDraw ();'):]
        # dead (or the HUD hidden, or an orbit: PHOTO-CROSSHAIR-51) = no crosshair and no inspect mark
        self.assertIn('int clean = AW_PlayerDead () || aw_hud_hidden || (aw_view_orbiting && aw_view_orbiting ());',
                      draw[:900])
        self.assertIn('if (inspect && !clean && crosshair.value)', draw[:1200])
        self.assertIn('if (!clean && !chase_active.value)', draw[:1400])
        self.assertIn('AW_PlayerDead()', body(code('aw_combat.c'), 'int AW_CombatEnemyBar'))
        self.assertIn('AW_PlayerDead()', body(code('aw_combat.c'), 'static void alt_down'))
        self.assertIn('AW_PlayerDead()', body(code('aw_companion.c'), 'static edict_t *pick_target'))

    def test_no_greeting_no_voice_line(self):
        # nobody talks to a dead player; only the player's own death line still plays (COMBAT-VOICES-SILENT-33)
        self.assertIn('if(AW_PlayerDead() && e!=p)return 0;', body(code('aw_anim.c'), 'int AW_VoiceSay'))
        qc = (ROOT / 'engine/aga/qc/world.qc').read_text(encoding='utf-8')
        # the automatic greeting (QuakeC) skips a dead player, as OpenMW Actors::updateGreetingState
        self.assertIn('aw_player.health <= 0', qc[qc.index('void() aw_npc_idle'):qc.index('float(entity actor) aw_npcfloor')])


class PlayerViewBuilderTests(unittest.TestCase):
    def kinds(self):
        def fields(**values):
            return list(values.items())
        gmst = {
            'fvanitydelay': [('NAME', b'fVanityDelay'), ('FLTV', struct.pack('<f', 30.0))],
            'sloadlastsavemsg': [('NAME', b'sLoadLastSaveMsg'),
                                 ('STRV', b"The most recent Save Game is '%s'. \nWould you like to load it?")],
            'syes': [('NAME', b'sYes'), ('STRV', b'Yes')],
            'sno': [('NAME', b'sNo'), ('STRV', b'No')],
            'snotifymessage2': [('NAME', b'sNotifyMessage2'), ('STRV', b'Test: enemies near.')],
        }
        playable = struct.pack('<4fI', 1, 1, 1, 1, 1)
        races = {'dark elf': [('RADT', b'\0' * 120 + playable)], 'nopc': [('RADT', b'\0' * 120 + struct.pack('<4fI', 1, 1, 1, 1, 0))]}
        bodyparts = {
            'b_n_dark elf_m_head_02': [('BYDT', bytes((0, 0, 0, 0))), ('FNAM', b'Dark Elf\0')],
            'b_n_dark elf_m_head_01': [('BYDT', bytes((0, 0, 0, 0))), ('FNAM', b'Dark Elf\0')],
            'b_n_dark elf_f_head_01': [('BYDT', bytes((0, 0, 1, 0))), ('FNAM', b'Dark Elf\0')],
            'b_v_dark elf_m_head_01': [('BYDT', bytes((0, 1, 0, 0))), ('FNAM', b'Dark Elf\0')],
        }
        return {'GMST': gmst, 'RACE': races, 'BODY': bodyparts, 'NPC_': {}}

    def test_settings_from_the_master(self):
        import prepare_player_view as v
        text = v.settings_text(self.kinds())
        self.assertEqual(text.splitlines(), ['AWVS1', 'fVanityDelay 30',
                                             "sLoadLastSaveMsg The most recent Save Game is '%s'. \\nWould you like to load it?",
                                             'sYes Yes', 'sNo No', 'sNotifyMessage2 Test: enemies near.'])
        bad = self.kinds()
        bad['GMST']['sloadlastsavemsg'] = [('STRV', b'No placeholder')]
        with self.assertRaises(ValueError):
            v.settings_text(bad)
        missing = self.kinds()
        del missing['GMST']['fvanitydelay']
        with self.assertRaises(ValueError):
            v.settings_text(missing)

    def test_races_paths_heads_and_catalogue(self):
        import prepare_player_view as v
        kinds = self.kinds()
        self.assertEqual(v.playable_races(kinds), ['dark elf'])
        self.assertEqual(v.body_path('dark elf', False), 'progs/body/dark_elf_m.mdl')
        self.assertEqual(v.body_path('Khajiit', True), 'progs/body/khajiit_f.mdl')
        self.assertTrue(all(len(Path(v.body_path(r, f)).name) <= 30 for r in ('dark elf', 'high elf', 'redguard') for f in (0, 1)))
        self.assertEqual(v.first_part(kinds, 'dark elf', False, 0), 'b_n_dark elf_m_head_01')   # first by ID, no vampire
        self.assertEqual(v.first_part(kinds, 'dark elf', True, 0), 'b_n_dark elf_f_head_01')
        self.assertIsNone(v.first_part(kinds, 'dark elf', False, 1))
        text = v.bodies_text([('dark elf', False, 'progs/body/dark_elf_m.mdl'), ('dark elf', True, 'progs/body/dark_elf_f.mdl')])
        self.assertEqual(text, 'AWPB1\ndark elf\t0\tprogs/body/dark_elf_m.mdl\ndark elf\t1\tprogs/body/dark_elf_f.mdl\n')
        with self.assertRaises(ValueError):
            v.bodies_text([('dark elf', False, 'a.mdl'), ('dark elf', False, 'b.mdl')])

    def test_switches_default_on_and_image_arguments_only_when_off(self):
        import prepare_player_view as v
        on = v.configure(SimpleNamespace(player_body=None, death_retry=None))
        self.assertEqual(on, {'player_body': True, 'death_retry': True, 'source': 'default'})
        self.assertEqual(v.image_arguments(on), [])
        off = v.configure(SimpleNamespace(player_body='off', death_retry='off'))
        self.assertEqual(v.image_arguments(off), ['--no-player-body', '--no-death-retry'])
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'default-game.cfg').write_bytes(b'aw_world_bounds 1')
            self.assertEqual(v.stage_death_retry(False, tmp), {'on': True})
            self.assertEqual((Path(tmp) / 'default-game.cfg').read_bytes(), b'aw_world_bounds 1')
            record = v.stage_death_retry(True, tmp)
            self.assertFalse(record['on'])
            self.assertTrue((Path(tmp) / 'default-game.cfg').read_bytes().endswith(b'\naw_death_retry 0\n'))

    def test_builder_wiring(self):
        image = (ROOT / 'tools/build_aga.py').read_text(encoding='utf-8')
        self.assertIn("view_job=Background(prepare_player_view_image,args.data_files,boot/'id1',jobs,\n"
                      "                        not getattr(args,'no_player_body',False),jobs=jobs)", image)
        self.assertIn("i.add_argument('--no-player-body'", image)
        self.assertIn("i.add_argument('--no-death-retry'", image)
        build = (ROOT / 'tools/build.py').read_text(encoding='utf-8')
        self.assertIn('add_player_view_options(p)', build)
        self.assertIn("args.player_view_record = __import__('prepare_player_view').configure(args)", build)
        files = (ROOT / 'tools/release-files.json').read_text(encoding='utf-8')
        for name in ('tools/prepare_player_view.py', 'engine/aga/src/aw_view.c', 'engine/aga/src/aw_view_rules.c',
                     'engine/aga/src/aw_view.h', 'tests/aga_view_test.c', 'tests/test_third_person.py',
                     'docs/THIRD_PERSON.md'):
            self.assertIn('"' + name + '"', files)


class PlayerBodyBudgetTests(unittest.TestCase):
    """Small synthetic geometry; the real byte fitter runs at a controlled test limit."""
    def groups(self):
        groups, base = [], 0
        for name, count, kind in (('idle', 8, 'loop'), ('walk', 6, 'loop'),
                                  ('jump', 4, 'hold'), ('land', 4, 'hold')):
            groups.append(dict(name=name, count=count, kind=kind, base=base, step=0.1, events=[]))
            base += count
        return groups

    def mesh(self, vertices):
        import numpy as np
        return (np.zeros((22, vertices, 3)), np.array([[0, 1, 2]]),
                np.zeros((vertices, 2)), SimpleNamespace(size=(128, 128)))

    def fit(self, attempts, byte_limit):
        import npc_anim as anim
        import prepare_player_view as view
        real_fit = anim.fit
        def limited_fit(groups, nv, nt, sw, sh):
            return real_fit(groups, nv, nt, sw, sh, budget=byte_limit)
        source = iter(attempts)
        def labeled_bake(*args, **kwargs):
            result = next(source)
            if isinstance(result, Exception):
                raise result
            kwargs['face_parts'].extend([17] * len(result[1]))
            return result
        with patch('npc_geometry.bake', side_effect=labeled_bake) as bake, \
             patch('npc_anim.fit', side_effect=limited_fit):
            result = view._fit_body('synthetic body', [], [], [], b'', self.groups())
        budget, frames, faces, _, skin, groups, index = result
        self.assertLessEqual(anim.alias_bytes(len(index), frames.shape[1], len(faces), *skin.size), byte_limit)
        self.assertEqual(frames[index].shape[0], sum(g['count'] for g in groups))
        self.assertEqual([g['count'] for g in groups if g['name'] == 'idle'], [8])
        self.assertTrue(all(g['count'] >= 2 for g in groups if g['name'] in ('jump', 'land')))
        return budget, groups, bake

    def test_minimum_frames_overflow_tries_smaller_mesh_and_stops_at_full_fit(self):
        import prepare_player_view as view
        budget, groups, bake = self.fit([self.mesh(600), self.mesh(100)], 48 * 1024)
        self.assertEqual(budget, view.BUDGETS[1])
        self.assertEqual([g['count'] for g in groups], [8, 6, 4, 4])
        self.assertEqual([c.kwargs['budget'] for c in bake.call_args_list], list(view.BUDGETS[:2]))

    def test_reduced_fit_keeps_searching_for_full_action_sampling(self):
        import prepare_player_view as view
        budget, groups, bake = self.fit([self.mesh(600), self.mesh(100)], 64 * 1024)
        self.assertEqual(budget, view.BUDGETS[1])
        self.assertEqual([g['count'] for g in groups], [8, 6, 4, 4])
        self.assertEqual(bake.call_count, 2)

    def test_valid_reduced_fit_survives_all_later_geometry_failures(self):
        from npc_geometry import AliasOverflow
        import prepare_player_view as view
        attempts = [self.mesh(600)] + [AliasOverflow('Alias vertex budget exceeded')] * 15
        budget, groups, bake = self.fit(attempts, 64 * 1024)
        self.assertEqual(budget, view.BUDGETS[0])
        self.assertLess(sum(g['count'] for g in groups), 22)
        self.assertEqual(bake.call_count, 4 * len(view.BUDGETS))

    def test_fallback_keeps_more_animation_samples_then_first_equal_fit(self):
        from npc_geometry import AliasOverflow
        import prepare_player_view as view
        attempts = [self.mesh(600), self.mesh(550), self.mesh(550)]
        attempts += [AliasOverflow('Alias vertex budget exceeded')] * 13
        budget, groups, bake = self.fit(attempts, 64 * 1024)
        self.assertEqual(budget, view.BUDGETS[1])
        self.assertEqual(sum(g['count'] for g in groups), 19)
        self.assertEqual(bake.call_count, 4 * len(view.BUDGETS))

    def test_leg_section_guard_checks_union_not_hidden_fragment(self):
        import numpy as np
        from npc_geometry import player_leg_section_ok
        points = np.array([[x, y, z] for z in (0., 1.) for x, y in
                           ((-2., -1.), (-1., -1.), (-1., 1.), (-2., 1.))])
        faces = np.array([[0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5],
                          [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
        right = points.copy(); right[:, 0] += 3
        hidden = points.copy(); hidden[:, 0] = -1.4 + .1 * (hidden[:, 0] + 2)
        # A complete mesh keeps the visible outer trouser outline even when
        # an inner fragment is reduced. The validator sees the complete union.
        def joined(*meshes):
            return np.concatenate(meshes), np.concatenate([faces + 8 * i for i in range(len(meshes))])
        original, original_faces = joined(points, right, hidden)
        self.assertTrue(player_leg_section_ok(original, original_faces, original, original_faces))
        # The inner fragment can collapse without changing the outer outline.
        collapsed = hidden.copy(); collapsed[:, 0] = -1.45
        candidate, candidate_faces = joined(points, right, collapsed)
        self.assertTrue(player_leg_section_ok(original, original_faces, candidate, candidate_faces))
        thin = points.copy(); thin[:, 0] = -1.5 + .6 * (thin[:, 0] + 1.5)
        candidate, candidate_faces = joined(thin, right, collapsed)
        self.assertFalse(player_leg_section_ok(original, original_faces, candidate, candidate_faces))

    def test_leg_guard_ignores_tail_but_still_catches_narrowed_leg(self):
        import numpy as np
        from npc_geometry import player_leg_section_ok
        cube = np.array([[x,y,z] for z in (0.,1.) for x,y in
                         ((-2.,-1.),(-1.,-1.),(-1.,1.),(-2.,1.))])
        quads = np.array([[0,1,5],[0,5,4],[1,2,6],[1,6,5],
                          [2,3,7],[2,7,6],[3,0,4],[3,4,7]])
        right=cube.copy();right[:,0]+=3
        tail=cube.copy();tail[:,1]-=5
        def joined(left, tailpiece):
            return (np.concatenate((left,right,tailpiece)),
                    np.concatenate((quads,quads+8,quads+16)))
        original,faces=joined(cube,tail)
        tailgone=tail.copy();tailgone[:,1]+=4
        candidate,candidate_faces=joined(cube,tailgone)
        labels=np.array([17]*8+[22]*8+[26]*8)
        self.assertTrue(player_leg_section_ok(original,faces,candidate,candidate_faces,
            reference_parts=labels,candidate_parts=labels))
        thin=cube.copy();thin[:,0]=-1.5+.6*(thin[:,0]+1.5)
        candidate,candidate_faces=joined(thin,tailgone)
        self.assertFalse(player_leg_section_ok(original,faces,candidate,candidate_faces,
            reference_parts=labels,candidate_parts=labels))

    def test_vertex_overflow_also_retries_a_smaller_mesh(self):
        from npc_geometry import AliasOverflow
        import prepare_player_view as view
        budget, _, bake = self.fit([AliasOverflow('Alias vertex budget exceeded'), self.mesh(100)], 48 * 1024)
        self.assertEqual(budget, view.BUDGETS[1])
        self.assertEqual(bake.call_count, 2)

    def test_compact_contour_fallback_only_after_plain_paths_fail(self):
        from npc_geometry import AliasOverflow
        import prepare_player_view as view
        unavailable = AliasOverflow('Player visible leg silhouette narrowed')
        attempts = [self.mesh(600)] + [unavailable] * (2 * len(view.BUDGETS) - 1)
        attempts += [unavailable, self.mesh(100)]
        budget, groups, bake = self.fit(attempts, 48 * 1024)
        self.assertEqual(budget, view.BUDGETS[1])
        self.assertEqual(bake.call_count, 2 * len(view.BUDGETS) + 2)
        self.assertTrue(bake.call_args.kwargs['body_leg_contour'])
        self.assertEqual(bake.call_args.kwargs['body_skin_rows'], 80)
        self.assertEqual([g['count'] for g in groups], [8, 6, 4, 4])

    def test_upper_thigh_fallback_runs_only_after_knee_path_fails(self):
        from npc_geometry import AliasOverflow
        import prepare_player_view as view
        unavailable=AliasOverflow('Player visible leg silhouette narrowed')
        attempts=[self.mesh(600)]+[unavailable]*(3*len(view.BUDGETS)-1)
        attempts += [unavailable,self.mesh(100)]
        budget,_,bake=self.fit(attempts,48*1024)
        self.assertEqual(budget,view.BUDGETS[1])
        self.assertEqual(bake.call_count,3*len(view.BUDGETS)+2)
        self.assertEqual(bake.call_args.kwargs['body_leg_contour'],2)

    def test_all_budget_failures_report_appearance_and_attempts(self):
        import npc_anim as anim
        import prepare_player_view as view
        real_fit = anim.fit
        def labeled_bake(*args, **kwargs):
            result=self.mesh(600)
            kwargs['face_parts'].extend([17] * len(result[1]))
            return result
        with patch('npc_geometry.bake', side_effect=labeled_bake) as bake, \
             patch('npc_anim.fit', side_effect=lambda *args: real_fit(*args, budget=48 * 1024)), \
             patch.dict('os.environ', {'AMIWIND_NPC_HEAD_REDUCER': 'default', 'AMIWIND_NPC_HAIR_SHARE': 'plain'}):
            with self.assertRaisesRegex(ValueError, 'synthetic body: no body fits') as caught:
                # the search with the configured rules (_fit_body adds the dev1-rules retry on top: tested below)
                view._fit_body_rules('synthetic body', [], [], [], b'', self.groups())
        self.assertEqual(bake.call_count, 4 * len(view.BUDGETS))
        for budget in view.BUDGETS:
            self.assertIn('%d/96/plain: Alias byte budget exceeded' % budget, str(caught.exception))
        self.assertEqual([c.kwargs['body_skin_rows'] for c in bake.call_args_list],
                         [96] * len(view.BUDGETS) + [80] * (3 * len(view.BUDGETS)))
        self.assertEqual([c.kwargs['body_leg_contour'] for c in bake.call_args_list],
                         [0] * (2 * len(view.BUDGETS)) + [1] * len(view.BUDGETS) +
                         [2] * len(view.BUDGETS))

    def test_no_fit_retries_once_with_the_dev1_body_rules(self):
        """The v0.0.62 final build stopped on a player body that fit no budget with the new body rules: _fit_body
        searches once more with the v0.0.62-dev1 body rules, then gives up with the same error; the environment is
        restored."""
        import os
        import npc_geometry
        import prepare_player_view as view
        seen = []

        def search(*args, **kwargs):
            seen.append({k: os.environ.get(k) for k in npc_geometry.DEV1_BODY_RULES})
            raise ValueError('synthetic body: no body fits the existing budgets (none)')

        with patch.object(view, '_fit_body_rules', side_effect=search), patch.dict('os.environ', {}, clear=False):
            for k in npc_geometry.DEV1_BODY_RULES:
                os.environ.pop(k, None)
            with self.assertRaisesRegex(ValueError, 'no body fits'):
                view._fit_body('synthetic body', [], [], [], b'', self.groups())
            self.assertEqual(len(seen), 2)
            self.assertEqual(seen[1], npc_geometry.DEV1_BODY_RULES)
            for k in npc_geometry.DEV1_BODY_RULES:
                self.assertNotIn(k, os.environ)

    def test_locked_head_reducer_falls_back_to_the_previous_reducer(self):
        """NPC-HEAD-DECIMATION-33 (v0.0.44-dev1 image step): when no body fits with the locked head reducer, the
        whole search runs again with the previous head reducer, and the environment is restored afterwards."""
        import os
        import prepare_player_view as view
        seen = []
        def search(*args):
            seen.append(os.environ.get('AMIWIND_NPC_HEAD_REDUCER'))
            if len(seen) == 1:
                raise ValueError('synthetic body: no body fits the existing budgets (480/96/plain: over)')
            return 'fitted'
        # the hair share's own fallback (NPC-HAIR-BACK-MISSING-53) runs first unless the share is the previous one
        with patch.object(view, '_fit_body_search', side_effect=search), \
             patch.dict('os.environ', {'AMIWIND_NPC_HEAD_REDUCER': 'locked', 'AMIWIND_NPC_HAIR_SHARE': 'plain'}):
            self.assertEqual(view._fit_body('synthetic body', [], [], [], b'', self.groups()), 'fitted')
            self.assertEqual(os.environ['AMIWIND_NPC_HEAD_REDUCER'], 'locked')
        self.assertEqual(seen, ['locked', 'default'])
        with patch.object(view, '_fit_body_search', side_effect=ValueError('synthetic body: malformed source')), \
             patch.dict('os.environ', {'AMIWIND_NPC_HEAD_REDUCER': 'locked'}):
            with self.assertRaisesRegex(ValueError, 'malformed source'):
                view._fit_body('synthetic body', [], [], [], b'', self.groups())

    def test_unrelated_geometry_error_aborts_before_a_later_fit(self):
        import npc_anim as anim
        import prepare_player_view as view
        real_fit = anim.fit
        with patch('npc_geometry.bake', side_effect=[ValueError('malformed source'), self.mesh(600)]) as bake, \
             patch('npc_anim.fit', side_effect=lambda *args: real_fit(*args, budget=64 * 1024)):
            with self.assertRaisesRegex(ValueError, 'synthetic body: malformed source'):
                view._fit_body('synthetic body', [], [], [], b'', self.groups())
        self.assertEqual(bake.call_count, 1)


class PlayerTorchDataTests(unittest.TestCase):
    def test_paths_and_frame_aligned_fixed_point_emitters(self):
        import numpy as np
        import prepare_player_view as view
        self.assertEqual(view.torch_paths('progs/body/nord_m.mdl'),
                         ('progs/body/nord_m_t.mdl', 'progs/body/nord_m_h.mdl',
                          'progs/body/nord_m_t.awt'))
        raw = view.torch_emitters([[1.25, -2.5, 0], [0, 3, 127.5]])
        self.assertEqual(raw[:8], struct.pack('>4sHH', b'AWBT', 2, 0))
        self.assertEqual(len(raw), 8 + 2 * 12)
        self.assertEqual(np.frombuffer(raw[8:], dtype='>i4').reshape(-1, 3).tolist(),
                         [[81920, -163840, 0], [0, 196608, 8355840]])

    def test_emitter_bounds_are_rejected_before_pack(self):
        import prepare_player_view as view
        for points in ([], [[float('nan'), 0, 0]], [[129, 0, 0]], [[0, 0]],
                       [[0, 0, 0]] * 257):
            with self.subTest(points=len(points)), self.assertRaises(ValueError):
                view.torch_emitters(points)


class PlayerSwimDataTests(unittest.TestCase):
    def test_water_alias_path_and_full_original_groups(self):
        import prepare_player_view as view
        self.assertEqual(view.swim_path('progs/body/nord_m.mdl'), 'progs/body/nord_m_w.mdl')
        self.assertEqual(view.BODY_SWIM, (('idle', 8), ('swimidle', 8), ('swim', 8), ('death', 2)))
        for invalid in ('progs/other/nord_m.mdl', 'progs/body/nord_m.anm'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                view.swim_path(invalid)


if __name__ == '__main__':
    unittest.main()
