# SPDX-License-Identifier: GPL-3.0-only
"""dbg goto and dbg interact (DBG-INTERACT-ROUTES-73, DBGSCRIPT-GOTO-NPC-INTERACT-73): a test macro reaches one placed
person, creature or object and uses it the way a player does, and reads the result or the named failure from one done
line (engine/aga/src/aw_interact.h).

Natively (tests/aga_goto_test.c, aw_interact_rules.c alone): the words, a reference found in the id table across its
read blocks and in either form, the aim point (a person's upper chest, an object's middle), the view's angles, the
straight walk's verdicts, and what a use changed in the order it is told. Here, the engine's half: the walk holds only
the player's own keys (the forward move and Shift) and turns the view; the teleport is dbg tp id's, awaited by its own
run; the use is the activate key's own command, run only once the frame's focus is the target; every end is one line
with the place and the run's kind; the lines print with the debug text off; the hook costs one pointer test a frame
while nothing runs; New Game stops a run; the debug help rows, the generated page, the automation docs and the build
and release lists carry it."""
import os
import re
import shutil
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
REASONS = ('missing reference', 'not reached', 'no route', 'blocked', 'out of reach', 'refused', 'interrupted',
           'nothing happened')


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, head, end='\n}\n'):
    start = text.index(head)
    return text[start:text.index(end, start) + len(end)]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_words_reference_aim_walk_and_changes(self):
        native.NativeSourceTests().compile_run(
            'aga_goto_test.c', [SRC / 'aw_interact_rules.c', SRC / 'aw_listbox_rules.c', SRC / 'mathlib.c'],
            cflags=UBSAN)


class PlayersOwnWay(unittest.TestCase):
    """Only what a player's keys and mouse do; the teleport only by dbg tp id, said so."""

    def test_the_walk_is_the_forward_key_and_the_view(self):
        glue = uncommented(code('aw_interact.c'))
        walk = function(glue, 'static void walk_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('cmd->forwardmove=cl_forwardspeed.value*(ix.run_held?cl_movespeedkey.value:1);cmd->sidemove=0;',
                      walk)
        self.assertIn('cl.viewangles[1]=(float)(Q_atan2(', walk)
        # run is the player's own Shift (+speed), let go at every end; never the saved always-run setting
        self.assertEqual(glue.count('Cbuf_AddText("+speed\\n");'), 1)
        self.assertIn('static void stop_run_key(void){if(ix.run_held){Cbuf_AddText("-speed\\n");ix.run_held=0;}}', glue)
        self.assertIn('stop_run_key();', function(glue, 'static void finish(const char *outcome,const char *detail){'))
        self.assertNotIn('aw_move_force_run', glue)
        # nothing moves the player but his keys and dbg tp id: no origin written, no noclip, no notarget, no game state
        for word in ('MOVETYPE_NOCLIP', 'FL_NOTARGET', 'noclip', 'notarget', 'movetype', 'SV_LinkEdict', 'v.origin[0]=',
                     'v.origin[1]=', 'v.origin[2]=', 'v.velocity', 'SetJournalIndex', 'AW_InvAdd', 'AW_StateSet',
                     'AW_ObjectDisable(', 'aw_godmode', 'AW_TpBeingGo', 'AW_SceneLoadRoom', 'AW_MapTeleportAt'):
            self.assertNotIn(word, glue, word)

    def test_the_teleport_is_dbg_tp_id_awaited_by_its_own_run(self):
        glue = uncommented(code('aw_interact.c'))
        tp = function(glue, 'static void to_teleport(void){')
        self.assertLess(tp.index('AW_TpIdBusy(&ix.tp_runs);'), tp.index('Cbuf_AddText(line);'))
        self.assertIn('"aw_tp_id \\"%s\\" %ld\\n",ix.id,ix.copy', tp)
        self.assertIn('ix.teleported=1;', tp)
        wait = function(glue, 'static void tp_frame(edict_t *p){')
        self.assertIn('if(runs==ix.tp_runs || busy || AW_SceneStarting() || cls.signon!=SIGNONS){', wait)
        self.assertEqual(glue.count('ix.teleported=1;'), 1)
        self.assertIn('return ix.teleported?"teleport-assisted":ix.route==IX_RK_GRID?"waypoint-assisted":"full gameplay";',
                      glue)
        # dbg tp id counts every run before anything else, and is on its way only while its arrival is wanted
        tpid = uncommented(code('aw_tpplaces.c'))
        command = function(tpid, 'static void tp_id_command(void){')
        self.assertTrue(command.split('\n')[3].strip() == 'tpid_runs++;', command[:300])
        self.assertIn('int AW_TpIdBusy(unsigned long *runs){\n    if(runs)*runs=tpid_runs;\n'
                      '    return tpid.active && tpid.stage==TPID_GOING && want.active;\n}', tpid)
        self.assertEqual(tpid.count('tpid_runs++;'), 1)

    def test_the_use_is_the_activate_keys_command_once_the_focus_is_it(self):
        glue = uncommented(code('aw_interact.c'))
        face = function(glue, 'static void face_frame(edict_t *p){')
        self.assertEqual(glue.count('Cbuf_AddText("+aw_use\\n-aw_use\\n");'), 1)
        use = face.index('Cbuf_AddText("+aw_use\\n-aw_use\\n");')
        # the frame's focus first: a being by the use key's own actor pick, a door and an object by the reference the
        # focus holds
        for check in ('focus=AW_SceneFocusKind();', 'actor=focus==AW_FOCUS_ACTOR?AW_ActivateActor(p,cl.viewangles):NULL;',
                      'if(focus==AW_FOCUS_DOOR)AW_SceneAimedLoadDoor(&aimed,NULL,NULL,0);',
                      'else if(focus==AW_FOCUS_HINGED)AW_HingedDoorAimed(&aimed,NULL,NULL,0,NULL,NULL,NULL);',
                      'aimed=AW_PlacedAimReference();', 'if(focus>=0){', 'look(&ix.before);'):
            self.assertLess(face.index(check), use, check)
        # the view rests on it a few frames first, so the focus is worked out from it; the keys are the game's
        self.assertLess(face.index('if(++ix.frames<IX_FACE_FRAMES || realtime<ix.stage_at+IX_FACE_SECONDS)return;'), use)
        self.assertLess(face.index('if(!game_has_keys()){'), use)
        # the focused placed row's reference, read where the aim sets it
        inventory = uncommented(code('aw_inventory.c'))
        self.assertIn('unsigned AW_PlacedAimReference(void){\n    return aim_is_placed && placed_best>=0 && '
                      'placed_best<focus_count?focus_rows[placed_best].reference:0;\n}', inventory)
        # an object is aimed at its middle, a person or creature at the upper chest
        self.assertIn('AW_InteractAimPoint(e->v.origin,lo[2],hi[2],1,ix.aim);', glue)
        self.assertIn('#define AW_IX_FACE_SHARE 0.75f', code('aw_interact.h'))

    def test_the_engines_fpu_safe_trig_only(self):
        for name in ('aw_interact_rules.c', 'aw_interact.c'):
            self.assertNotRegex(uncommented(code(name)), r'[^_A-Za-z](sin|cos|tan|atan|atan2|pow|exp)\(', name)


class OneLineEachEnd(unittest.TestCase):
    """Every run ends in one done line, with the place and the run's kind; every failure is named."""

    def test_every_end_names_the_place_and_the_kind(self):
        glue = uncommented(code('aw_interact.c'))
        finish = function(glue, 'static void finish(const char *outcome,const char *detail){')
        self.assertIn('place_words(p,place,sizeof(place));', finish)
        self.assertIn('say("%s: done: %s: %s %s; at %s; %s; route %s",verb(),outcome,ix.label,detail,place,run_kind(),'
                      'route);', finish)
        self.assertIn('ix.stage=IX_OFF;aw_interact_frame=NULL;', finish)
        self.assertIn('Q_snprintf(outcome,sizeof(outcome),"failed: %s",reason);',
                      function(glue, 'static void fail(const char *reason,const char *fmt,...){'))
        for reason in REASONS:
            self.assertIn('fail("%s",' % reason, glue, reason)
        self.assertIn('say("%s: done: failed: not found: %s; at %s"', glue)
        # the place as the debug HUD writes it: map, Interior or Exterior, cell, region, local and global, facing
        place = function(glue, 'static void place_words(edict_t *p,char *out,int size){')
        for words in ('Exterior, cell %ld,%ld (%s), local %ld %ld %ld, global %ld %ld %ld, facing %s',
                      'Interior, cell \\"%s\\", local %ld %ld %ld, facing %s'):
            self.assertIn(words, place)
        # the walk's path: its cell changes (the walk's and the route's track) and where it stalled, with what is in
        # the way
        walk = function(glue, 'static void walk_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('track(p);', walk)
        self.assertIn('"%s: cell %ld,%ld to %ld,%ld at local %ld %ld %ld"', function(glue, 'static void track(edict_t *p){'))
        self.assertIn('"%s: walk stopped %ld from %s after %ld units in %ld s: %s, in the way: %s; at %s"', walk)

    def test_lines_print_with_the_debug_text_off(self):
        glue = uncommented(code('aw_interact.c'))
        say = function(glue, 'static void say(const char *fmt,...){')
        self.assertIn('con_asked_reply++;Con_Printf("%s\\n",text);con_asked_reply--;', say)
        self.assertNotRegex(glue.replace(say, ''), r'\bCon_Printf\(')


class HookAndReset(unittest.TestCase):
    def test_one_pointer_test_a_frame_while_nothing_runs(self):
        debug = uncommented(code('aw_debug.c'))
        walk = function(debug, 'static void walkto_move(usercmd_t *cmd){')
        body = walk[walk.index('edict_t *p,*actor;') + len('edict_t *p,*actor;'):].strip().split('\n')
        self.assertTrue(body[0].strip().startswith('if(aw_aimat_follow.on)AW_AimAtFrame();'), body[0])
        self.assertEqual(body[1].strip(), 'if(aw_interact_frame)aw_interact_frame(cmd);')
        self.assertIn('extern void (*aw_interact_frame)(usercmd_t *cmd);', debug)
        glue = uncommented(code('aw_interact.c'))
        self.assertEqual(len(re.findall(r'aw_interact_frame=ix_frame;', glue)), 1)
        self.assertIn('aw_interact_frame=ix_frame;', function(glue, 'static void command(int use){'))

    def test_new_game_stops_a_run(self):
        glue = uncommented(code('aw_interact.c'))
        self.assertIn('AW_ResetRegister("dbg goto and interact",interact_reset,interact_digest);', glue)
        reset = function(glue, 'static void interact_reset(int new_game){')
        self.assertIn('if(ix.run_held)Cbuf_AddText("-speed\\n");', reset)
        self.assertIn('memset(&ix,0,sizeof(ix));aw_interact_frame=NULL;', reset)
        self.assertIn('{void AW_InteractInit(void);AW_InteractInit();}', uncommented(code('aw_debug.c')))
        self.assertIn('Cmd_AddCommand("aw_goto",goto_command);', glue)
        self.assertIn('Cmd_AddCommand("aw_goto_use",use_command);', glue)


class ListedAndDocumented(unittest.TestCase):
    def test_built_and_listed(self):
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_events.c aw_interact_rules.c aw_interact.c', makefile)
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_interact.c', 'engine/aga/src/aw_interact.h', 'engine/aga/src/aw_interact_rules.c',
                     'tests/aga_goto_test.c', 'tests/test_goto_interact.py'):
            self.assertIn('"%s"' % name, files)

    def test_debug_help_rows_and_page(self):
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        for words, handler in (('goto', 'aw_goto'), ('interact', 'aw_goto_use')):
            rows = [l for l in catalogue.splitlines() if '|%s|%s|' % (words, handler) in l]
            self.assertEqual(len(rows), 1, words)
            for part in ('<record id> [N]', 'ref <reference>', 'stop', 'status'):
                self.assertIn(part, rows[0], (words, part))
            self.assertIn('| `dbg %s` |' % words, page)
        interact = [l for l in catalogue.splitlines() if '|interact|aw_goto_use|' in l][0]
        for reason in REASONS:
            self.assertIn(reason, interact, reason)

    def test_automation_docs(self):
        doc = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('- [Go to and use](#go-to-and-use)', doc)
        section = ' '.join(doc[doc.index('### Go to and use'):doc.index('## Which interface does what?')].split())
        for words in ('`dbg goto ID [N] [walk|run|tp|auto] [path]`', '`dbg goto ref REFERENCE', '`full gameplay`',
                      '`teleport-assisted`', 'waitfor line "interact: done" timeout 120', 'one test of a pointer'):
            self.assertIn(words, section, words)
        for reason in REASONS:
            self.assertIn('`%s`' % reason, section, reason)


if __name__ == '__main__':
    unittest.main()
