# SPDX-License-Identifier: GPL-3.0-only
"""dbg vanish [on/off] (DBG-VANISH-72): the player unseen for clean shots. No damage (as god), free flight through
walls (as noclip), and no actor notices the player, while the world goes on as with no player near (OpenMW treats a
fully invisible player as not there in every awareness check).

The rules and the switch natively (tests/aga_vanish_test.c, the real aw_vanish.c: the words, the console lines, one
state of its own that never writes the player's flags or movetype, the effective values, god, notarget, noclip, photo
mode and the debug cameras in every order with vanish, the three camera orders, a map change keeps it, a load and New
Game end it, the actors' own scripts see no player, the HUD mark's place); the consumers natively where their fixtures
run (tests/aga_combat_test.c, tests/aga_crime_glue_test.c, tests/aga_console_test.c); and the engine's wiring here:
every reader that honours it, the model copies in the native fixture against the engine's own lines, the debug help row
and its page, the build and release lists."""
import os
import re
import shutil
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def squash(text):
    return re.sub(r'\s+', '', text)


def function(text, head, end='\n}\n'):
    start = text.index(head)
    return text[start:text.index(end, start) + len(end)]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_switch_state_modes_cameras_and_mark(self):
        native.NativeSourceTests().compile_run('aga_vanish_test.c', [SRC / 'aw_vanish.c', SRC / 'aw_vanish_rules.c'],
                                               cflags=UBSAN)

    def test_vanish_photo_one_switch_and_no_idle_orbit(self):
        # DBG-VANISH-PHOTO-MODE-72: dbg vanish photo with the real photo mode and the view's idle rule
        native.NativeSourceTests().compile_run('aga_vanish_photo_test.c',
                                               [SRC / 'aw_vanish.c', SRC / 'aw_vanish_rules.c', SRC / 'aw_photo.c',
                                                SRC / 'aw_view_rules.c'], cflags=UBSAN)


class OwnState(unittest.TestCase):
    def test_never_writes_the_players_flags_or_movetype(self):
        glue = uncommented(code('aw_vanish.c'))
        for word in ('v.flags=', 'v.flags =', 'v.movetype=', 'v.movetype =', 'noclip_anglehack=', 'FL_GODMODE|',
                     'Cmd_AddCommand(', 'Cvar_RegisterVariable(', 'Cvar_Set(', 'S_StartSound', 'SV_StartSound',
                     'S_LocalSound', 'Cbuf_AddText(', 'Cbuf_InsertText('):
            self.assertNotIn(word, glue, word)
        # off: only the flight vanish itself gave stops where it is (Host_Noclip_f's own end), and the game's aw_player
        self.assertIn('if(p && AW_VanishMovetype(p)==MOVETYPE_NOCLIP && (int)p->v.movetype!=MOVETYPE_NOCLIP){', glue)
        self.assertIn('VectorCopy(vec3_origin,p->v.velocity);', glue)
        self.assertIn('VectorCopy(p->v.origin,p->v.oldorigin);', glue)

    def test_effective_values(self):
        header = code('aw_vanish.h')
        self.assertIn('#define AW_Vanished(e) ((e) && (struct edict_s *)(e)==AW_VANISHED_EDICT())', header)
        self.assertIn('#define AW_VanishFlags(e) ((int)(e)->v.flags|(AW_Vanished(e)?(FL_GODMODE|FL_NOTARGET):0))',
                      header)
        self.assertIn('(int)(e)->v.movetype==MOVETYPE_FLY)?MOVETYPE_NOCLIP:(int)(e)->v.movetype)', header)
        # the Amiga links aw_vanish.c; a host program without it sees nothing vanished
        self.assertIn('struct edict_s *AW_VanishedEdict(void) __attribute__((weak));', header)

    def test_not_saved_load_and_new_game_end_it_map_change_keeps_it(self):
        glue = code('aw_vanish.c')
        self.assertIn('AW_ResetRegister("vanish",vanish_reset,vanish_digest);', glue)
        self.assertIn('aw_save_load_started=load_started;', glue)
        save = code('aw_save.c')
        queue = function(save, 'static int load_queue(aw_save_t *candidate)\n{')   # the body, not its prototype
        self.assertLess(queue.index('pending=*candidate;loading=1;scheduled=0;'),
                        queue.index('if(aw_save_load_started)aw_save_load_started();'))
        self.assertIn('if(AW_Vanished(p))return "vanish is on";', save)
        # nothing on a map change: no scene or spawn hook reads it
        for name in ('aw_scene.c', 'aw_spawn.c', 'sv_main.c', 'host_cmd.c'):
            self.assertNotIn('AW_Vanish', code(name), name)

    def test_the_actors_own_scripts_see_no_player(self):
        phys = code('sv_phys.c')
        body = function(phys, 'void SV_Physics (void)\n{')
        self.assertLess(body.index('PR_ExecuteProgram (pr_global_struct->StartFrame)'), body.index('AW_VANISH_FRAME ();'))
        self.assertLess(body.index('AW_VANISH_FRAME ();'), body.index('// treat each object in turn'))
        glue = uncommented(code('aw_vanish.c'))
        self.assertIn('d=ED_FindGlobal("aw_player");', glue)
        self.assertIn('if(global_progs!=progs || global_crc!=progs->crc){', glue)
        # the game program is not changed for it (CHIM-keyed)
        world_qc = ROOT / 'engine' / 'aga' / 'qc' / 'world.qc'
        self.assertNotIn('vanish', world_qc.read_text(encoding='latin-1').lower())

    def test_keyed_headers_untouched(self):
        for name in ('quakedef.h', 'server.h', 'client.h', 'render.h', 'model.h', 'bspfile.h', 'aw_crime.h',
                     'aw_combat.h', 'aw_hinged_door.h'):
            self.assertNotIn('vanish', code(name).lower(), name)


class Readers(unittest.TestCase):
    """Every path where the engine asks about the player and vanish counts (one line each in the hand-back)."""
    WIRING = {
        'sv_phys.c': ('switch (AW_VanishMovetype (ent))',),
        'sv_user.c': ('if (AW_VanishMovetype (sv_player) == MOVETYPE_NOCLIP) {',),
        'view.c': ('AW_VanishMovetype (svs.clients[0].edict) == MOVETYPE_NOCLIP;',
                   '(AW_VANISHED_EDICT () && AW_VanishMovetype ((edict_t *)AW_VANISHED_EDICT ()) == MOVETYPE_NOCLIP))'),
        'world.c': ('clip.gone = AW_VANISHED_EDICT ();',),
        'pr_cmds.c': ('if (AW_Vanished (ent))',
                      'if(target && AW_Vanished(player)){Con_Printf("Talk: no one sees you while vanish is on (dbg '
                      'vanish off ends it).\\n");target=NULL;}',
                      'if((int)G_FLOAT(OFS_PARM1)==3 && sv.active && svs.clients && '
                      'AW_Vanished(svs.clients[0].edict)){G_FLOAT(OFS_RETURN)=0;return;}'),
        'aw_breath.c': ('if(p->v.health<=0 || AW_VanishMovetype(p)==MOVETYPE_NOCLIP){left=-1;return;}',),
        'aw_lava.c': ('feet_in=lava_on.value!=0 && AW_VanishMovetype(p)!=MOVETYPE_NOCLIP &&',),
        'aw_move.c': ('if(p && AW_VanishMovetype(p)==MOVETYPE_NOCLIP)return;',
                      'AW_VanishMovetype(p)==MOVETYPE_WALK && p->v.waterlevel<2 &&',
                      'in->godmode=p && (AW_VanishFlags(p)&FL_GODMODE);'),
        'aw_cast.c': ('gone=AW_Vanished(sv_player);',
                      'if(!cast_allowed(p,(AW_VanishFlags(sv_player)&FL_GODMODE)!=0))return;',
                      'god=(AW_VanishFlags(sv_player)&FL_GODMODE)!=0;',
                      'if(AW_Vanished(sv_player) && (ranges&((1<<AW_RANGE_TOUCH)|(1<<AW_RANGE_TARGET)))){'),
        'aw_combat.c': ('if(!engage_dead && !target[0] && AW_Vanished(player())){vanish_refused++;return 0;}',
                        'if(AW_VanishFlags(p)&FL_GODMODE){AW_CombatGodVictim(&you,&before,&out);god_blows++;}',
                        'if(AW_Vanished(p) && AW_CombatGodWorldDamage(1,damage,&world_god_damage)){world_god_held++;'
                        'return 0;}',
                        'if(AW_Vanished(p)){vanish_blows++;return;}',
                        'if(AW_Vanished(p)){shots_missed++;vanish_blows++;return;}',
                        'if(!s->target_num && AW_Vanished(p)){if(s->group!=G_IDLE)set_state(s,S_CHASE,G_IDLE);return;}',
                        'if(AW_Vanished(p))return 0;',
                        'int AW_CombatVanishEnd(void) {'),
        'aw_crime.c': ('if(AW_Vanished(p)){if(!dry)crimes_vanished++;return 0;}',
                       'if(AW_Vanished(p)){sight_vanished++;return;}',
                       'if(AW_Vanished(actor))return 0;'),
        'aw_mwhost.c': ('if(AW_Vanished(sv_player))return;',
                        'if(AW_Vanished(sv_player))h=AW_CombatGodHealth(1,sv_player->v.health,h,',
                        'e->v.movetype==MOVETYPE_NOCLIP || AW_Vanished(e))continue;',
                        'if(!AW_Vanished(sv_player))script_greeting(n>0?edict_of(n):NULL);'),
        'aw_hinged_door.c': ('if(sv.active && svs.clients && AW_Vanished(svs.clients[0].edict))return 0;',
                             'if(AW_Vanished(p)){AW_UISubtitle("",strstr(god,"container")?AW_CONTAINER_VANISH_TEXT:'
                             'AW_DOOR_VANISH_TEXT,4);return 1;}',
                             'e->v.movetype==MOVETYPE_NOCLIP || AW_Vanished(e))continue;'),
        'aw_view.c': ('if(AW_Vanished(p))return NULL;',
                      'else if(AW_Vanished(sv_player))Con_Printf("Vanish is on: no death (dbg vanish off first).\\n");'),
        'aw_hud.c': ('if(AW_Vanished(e))',),
        'aw_fxrow.c': ('if(aw_fxrow_vanish_reserve)width-=aw_fxrow_vanish_reserve();',),
        'aw_ui.c': ('if(aw_hud_vanish_draw)aw_hud_vanish_draw(r_refdef.vrect.y+r_refdef.vrect.height,hud_lift(),',),
        'aw_debug.c': ('if(AW_VanishCommand())return;', 'AW_VanishInit();'),
    }

    def test_every_reader_is_wired(self):
        for name, lines in self.WIRING.items():
            text = code(name)
            if name not in ('aw_fxrow.c', 'aw_ui.c'):     # those two only hold the hooks aw_vanish.c binds
                self.assertIn('#include "aw_vanish.h"', text, name)
            for line in lines:
                self.assertIn(line, text, (name, line))

    def test_the_body_is_no_obstacle(self):
        world = code('world.c')
        clip = function(world, 'void SV_ClipToLinks', '\n}\n')
        self.assertLess(clip.index('if (touch == clip->passedict)'), clip.index('if (touch == clip->gone)'))
        self.assertIn('edict_t\t\t*gone;', world)
        # the pushers (lifts, doors, platforms) neither move nor are blocked by it
        self.assertEqual(code('sv_phys.c').count('if (AW_Vanished (check))'), 2)
        # Quake's monster target check skips it (PF_checkclient's client)
        cmds = code('pr_cmds.c')
        self.assertIn('if (AW_Vanished (ent))', function(cmds, 'int PF_newcheckclient (int check)', '\n}\n'))

    def test_the_players_blow_and_shot(self):
        combat = code('aw_combat.c')
        strike = function(combat, 'static void player_strike(edict_t *p) {')
        # the strike's own order kept (tests/test_security.py, tests/test_player_shot.py): the shot, the pick or probe
        # (which works its lock while vanished), then vanish, before any target is looked for
        steps = ('if(aw_combat_player_ranged && aw_combat_player_ranged()){player_shoot(p);return;}',
                 'if(aw_combat_player_tool && aw_combat_player_tool())return;',
                 'if(AW_Vanished(p)){vanish_blows++;return;}',
                 't=melee_target(p,reach,&gap);')   # the target by the hit mode (PLAYER-MELEE-MISSES-LOW-CREATURE-73)
        order = [strike.index(s) for s in steps]
        self.assertEqual(order, sorted(order))
        self.assertEqual(strike.count('aw_combat_player_tool()'), 1)
        # no shot is loosed: nothing spent, no sound, before the round is looked for
        shoot = function(combat, 'static void player_shoot(edict_t *p) {')
        self.assertLess(shoot.index('if(AW_Vanished(p)){vanish_blows++;return;}'), shoot.index('aw_combat_player_round('))
        self.assertLess(shoot.index('if(AW_Vanished(p)){vanish_blows++;return;}'), shoot.index('shot_sound(p,'))

    def test_the_hud_mark_goes_with_the_hud(self):
        ui = code('aw_ui.c')
        hud = function(ui, 'void AW_UIHud(void) {')
        self.assertLess(hud.index('if(!ui_hud.value)return;'), hud.index('if(aw_hud_vanish_draw)aw_hud_vanish_draw('))
        glue = uncommented(code('aw_vanish.c'))
        self.assertIn('AW_SmallString(x,y,"VANISH");', glue)
        self.assertIn('if(!AW_VanishedEdict() || AW_DebugCoordsEnabled())return;', glue)
        # the debug strip's cheat marks show it beside GOD and NOCLIP instead
        hud_c = code('aw_hud.c')
        self.assertIn('if(AW_Vanished(e))', hud_c)
        self.assertIn('VANISH', hud_c)

    def test_the_command_goes_through_the_god_command(self):
        debug = uncommented(code('aw_debug.c'))
        god = function(debug, 'static void godmode_command(void)\n{')
        self.assertLess(god.index('if(AW_VanishCommand())return;'), god.index('if(Cmd_Argc()>2'))
        console = code('aw_console.c')
        self.assertIn('if(!strcmp(r->command,"aw_godmode") && !strcmp(r->words,"vanish")){', console)
        self.assertIn('strcpy(out+used," vanish");used+=7;', console)
        # dbg vanish photo (DBG-VANISH-PHOTO-MODE-72): its own row, the same god command's word with photo after it
        self.assertIn('if(!strcmp(r->command,"aw_godmode") && !strcmp(r->words,"vanish photo")){', console)
        self.assertIn('strcpy(out+used," vanish photo");used+=13;', console)

    def test_vanish_photo_switches_each_part_by_its_own_code(self):
        # DBG-VANISH-PHOTO-MODE-72: on is vanish's own on, then photo mode's own on; off is photo mode's own off first,
        # then vanish's own off; no setting or command of its own; the view asks the hold for the automatic orbit only
        glue = uncommented(code('aw_vanish.c'))
        part = function(glue, 'static void vanish_photo(edict_t *p,int word) {')
        self.assertLess(part.index('if(!vanish_on)enter();'), part.index('if(!AW_PhotoModeActive())AW_PhotoModeSet(1);'))
        self.assertLess(part.index('if(photo)AW_PhotoModeSet(0);'), part.index('if(vanish_on && !off(p))return;'))
        self.assertIn('vanish_on=photo_held=0;', function(glue, 'static void leave(edict_t *p) {'))
        self.assertIn('int AW_VanishPhotoHeld(void) __attribute__((weak));', code('aw_vanish.h'))
        rules = code('aw_view_rules.c')
        self.assertIn('int AW_ViewVanityEnabled(int automatic,int forced,int held) {return forced || (automatic && !held);}',
                      rules)


class ModelCopies(unittest.TestCase):
    """tests/aga_vanish_test.c drives god, notarget, noclip, photo mode and the debug cameras with copies of the
    engine's own lines; an engine change to one of them fails here until the copy follows."""
    PAIRS = (
        ('host_cmd.c', 'sv_player->v.flags = (int)sv_player->v.flags ^ FL_GODMODE;',
         'player->v.flags=(float)((int)player->v.flags^FL_GODMODE);'),
        ('host_cmd.c', 'sv_player->v.flags = (int)sv_player->v.flags ^ FL_NOTARGET;',
         'player->v.flags=(float)((int)player->v.flags^FL_NOTARGET);'),
        ('host_cmd.c', 'if (sv_player->v.movetype != MOVETYPE_NOCLIP) { noclip_anglehack = true; '
                       'sv_player->v.movetype = MOVETYPE_NOCLIP;',
         'if(player->v.movetype!=MOVETYPE_NOCLIP){noclip_anglehack=true;player->v.movetype=MOVETYPE_NOCLIP;}'),
        ('host_cmd.c', 'noclip_anglehack = false; sv_player->v.movetype = MOVETYPE_WALK;',
         'else{noclip_anglehack=false;player->v.movetype=MOVETYPE_WALK;}'),
        ('aw_photo.c', 'start_movetype=p->v.movetype;start_anglehack=noclip_anglehack;',
         'start_movetype=p->v.movetype;start_anglehack=noclip_anglehack;'),
        ('aw_photo.c', 'p->v.movetype=MOVETYPE_NOCLIP;noclip_anglehack=true;placed=1;',
         'p->v.movetype=MOVETYPE_NOCLIP;noclip_anglehack=true;photo_on=1;'),
        ('aw_photo.c', 'if(!p || p->v.movetype!=MOVETYPE_NOCLIP)return;',
         'if(!p || p->v.movetype!=MOVETYPE_NOCLIP)return;'),
        ('aw_photo.c', 'p->v.movetype=start_movetype;noclip_anglehack=start_anglehack;',
         'p->v.movetype=start_movetype;noclip_anglehack=start_anglehack;'),
        ('aw_view.c', 'if(!orbit.active){', 'if(!orbit.active){'),
        ('aw_view.c', 'orbit.movetype=p->v.movetype;orbit.flags=p->v.flags;orbit.anglehack=noclip_anglehack;',
         'orbit.movetype=p->v.movetype;orbit.flags=p->v.flags;orbit.anglehack=noclip_anglehack;'),
        ('aw_view.c', 'p->v.movetype=MOVETYPE_NOCLIP;noclip_anglehack=true; '
                      'p->v.flags=(float)((int)p->v.flags|FL_GODMODE|FL_NOTARGET);',
         'p->v.movetype=MOVETYPE_NOCLIP;noclip_anglehack=true; p->v.flags=(float)((int)p->v.flags|FL_GODMODE|FL_NOTARGET);'),
        ('aw_view.c', 'p->v.movetype=orbit.movetype;p->v.flags=orbit.flags;noclip_anglehack=orbit.anglehack;',
         'p->v.movetype=orbit.movetype;p->v.flags=orbit.flags;noclip_anglehack=orbit.anglehack;'),
    )

    def test_the_fixture_copies_the_engine(self):
        fixture = squash((ROOT / 'tests' / 'aga_vanish_test.c').read_text(encoding='latin-1'))
        view = code('aw_view.c')
        engine = {
            'host_cmd.c': squash(function(code('host_cmd.c'), 'void Host_God_f (void)', '\nvoid Host_Fly_f')),
            'aw_photo.c': squash(code('aw_photo.c')),
            'aw_view.c': squash(function(view, 'static void camera_detach(edict_t *p) {') +
                                function(view, 'void AW_ViewOrbitEnd(int say) {')),
        }
        for name, line, copy in self.PAIRS:
            self.assertIn(squash(line), engine[name], (name, line))
            self.assertIn(squash(copy), fixture, (name, copy))


class Listed(unittest.TestCase):
    def test_built_and_listed(self):
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_aimat.c aw_vanish_rules.c aw_vanish.c', makefile)
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_vanish.c', 'engine/aga/src/aw_vanish.h', 'engine/aga/src/aw_vanish_rules.c',
                     'tests/aga_vanish_test.c', 'tests/aga_vanish_photo_test.c', 'tests/test_vanish.py',
                     'tests/macros/mechanics/tooling/vanish_photo_held_view.awdbg'):
            self.assertIn('"%s"' % name, files)

    def test_debug_help_row_and_page(self):
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        row = [l for l in catalogue.splitlines() if '|vanish|aw_godmode|' in l]
        self.assertEqual(len(row), 1)
        self.assertLessEqual(len(row[0]), 382)        # the help line's buffer (aw_debug.c DEBUG_LINE 384)
        for words in ('[on/off, true/false or 1/0; no argument toggles]', 'no damage', 'flight through walls',
                      'attacks you', 'HUD shows VANISH', 'not saved'):
            self.assertIn(words, row[0])
        self.assertIn("OWN_ROUTES.add(('aw_godmode', 'vanish'))",
                      (ROOT / 'tools' / 'console_commands_doc.py').read_text(encoding='utf-8'))
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg vanish` |', page)
        self.assertIn('| `dbg god` |', page)
        # dbg vanish photo (DBG-VANISH-PHOTO-MODE-72): a row and a page line of its own
        row = [l for l in catalogue.splitlines() if '|vanish photo|aw_godmode|' in l]
        self.assertEqual(len(row), 1)
        self.assertLessEqual(len(row[0].encode('utf-8')), 382)
        for words in ('[on/off, true/false or 1/0; no argument toggles]', 'no idle orbit camera', 'off ends both',
                      'not saved'):
            self.assertIn(words, row[0])
        self.assertIn("OWN_ROUTES.add(('aw_godmode', 'vanish photo'))",
                      (ROOT / 'tools' / 'console_commands_doc.py').read_text(encoding='utf-8'))
        self.assertIn('| `dbg vanish photo` |', page)


if __name__ == '__main__':
    unittest.main()
