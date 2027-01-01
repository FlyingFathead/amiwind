# SPDX-License-Identifier: GPL-3.0-only
"""PLAYER-MELEE-MISSES-LOW-CREATURE-73: standing, the player's melee blows missed a low creature (a mudcrab, a rat, a
kwama forager), looked at level and at times looked down at; sneaking they hit. The opening blow on an actor in no fight
yet took the view's thin ray alone (aw_scene.c AW_NPCTargetReach from the server's eye, 31 over the feet), which passes
over every low creature looked at level and ran out before a far one looked down at; the fighters' cone came only after
a fight had started. Three hit modes, a saved setting (Options > Controls "Melee hits", the console's dbg combat melee):
the exact test stays the default and takes the crosshair's column with the original's vertical tolerance (aw_combat.c
melee_target, aw_scene.c AW_NPCMeleeTarget, aw_activate_rules.c AW_MeleeColumn); the Morrowind cone takes the nearest
actor in reach inside the original's cone around the facing (cone_target, after OpenMW 0.53 getHitContact). Larger hitboxes tries Exact first, then a wider column."""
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
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


def function(text, start):
    at = text.index(start)
    depth, i = 0, text.index('{', at)
    for j in range(i, len(text)):
        depth += {'{': 1, '}': -1}.get(text[j], 0)
        if depth == 0:
            return text[at:j + 1]
    raise AssertionError('unbalanced ' + start)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class MeleeColumnNativeTests(unittest.TestCase):
    def test_a_low_creature_in_reach_is_struck_looked_at_level_and_down_at(self):
        # mudcrab, rat, kwama forager and scrib boxes, facing and side-on, gaps 0 to 32, standing and sneaking, level
        # and looking down; today's ray missed every level case and the far ones looked down at
        native.NativeSourceTests().compile_run('aga_melee_reach_test.c', [SRC / 'aw_activate_rules.c'], cflags=UBSAN)


class MeleeHitModeSourceTests(unittest.TestCase):
    def test_the_blow_takes_its_target_by_the_hit_mode(self):
        combat = code('aw_combat.c')
        strike = function(combat, 'static void player_strike(edict_t *p) {')
        self.assertIn('t=melee_target(p,reach,&gap);', strike)
        self.assertIn('if(!s || s->f.dead || gap>reach){', strike)
        self.assertNotIn('AW_NPCTargetReach', strike)
        self.assertNotIn('gap_to(', strike)
        # the rule is blow_target's, which the swing (melee_target) and the automated fight's question before a swing
        # (AW_CombatBlowTarget, aw_fight.c) both use; the swing alone counts and prints
        swing = function(combat, 'static edict_t *melee_target(edict_t *p,float reach,float *gap){')
        self.assertIn('edict_t *t=blow_target(p,reach,gap,&way);', swing)
        target = function(combat, 'static edict_t *blow_target(edict_t *p,float reach,float *gap,int *way){')
        # exact: the column, then the ray, then the fighters' cone; the cone mode: the original's cone alone
        order = [target.index(s) for s in ('if(melee_cvar.value && melee_cvar.value!=2){', 'cone_target(p,reach,gap)', 'AW_NPCMeleeTarget(p,drop,',
                                           'AW_NPCTargetReach(p,p->v.v_angle,reach+16)', 'contact_target(p,reach)', 'melee_body,&near,1)')]
        self.assertEqual(order, sorted(order))
        self.assertIn('aw_combat_settings.fCombatAngleZ/90.0f,melee_body,&near,0', target)
        body = function(combat, 'static int melee_body(edict_t *e){')
        self.assertIn('placed_dead(e) || ((s=slot_of(e))!=NULL && (s->f.dead || s->state==S_DEAD))', body)
        # the column's gap: never farther than the measure before (nothing struck before is out of reach now)
        self.assertIn('g=gap_to(p,t,&dz);*gap=near-half<g?near-half:g;', target)
        # the readout says how the blow found its target
        self.assertIn('"Combat: your blow finds %s by %s (gap %ld, reach %ld)\\n"', swing)
        self.assertNotIn('Con_Printf', target)

    def test_the_sneak_drop_is_the_drawn_cameras(self):
        combat = code('aw_combat.c')
        view = (SRC / 'view.c').read_text(encoding='latin-1')
        drop = re.search(r'#define SNEAK_EYE_DROP ([0-9.]+)f', combat)
        drawn = re.search(r'#define SNEAK_DROP ([0-9.]+)f?', view)
        self.assertTrue(drop and drawn)
        self.assertEqual(float(drop.group(1)), float(drawn.group(1)))
        self.assertIn('drop=AW_MoveSneaking()?SNEAK_EYE_DROP*(p->v.view_ofs[2]-p->v.mins[2]):0;', combat)

    def test_the_cone_is_the_originals_over_every_live_actor(self):
        cone = function(code('aw_combat.c'), 'static edict_t *cone_target(edict_t *p,float reach,float *gap_out){')
        # every aw_npc, not only the fighters; the dead skipped; the distance between the bounds; the original's
        # contact test (fCombatAngleXY, fCombatAngleZ, isInMeleeReach) with the eye at 0.85 of the height; no vertical
        # check while swimming; in sight
        self.assertIn('strcmp(pr_strings+e->v.classname,"aw_npc")', cone)
        self.assertIn('s->f.dead || s->state==S_DEAD', cone)
        self.assertIn('-half_depth(p)-half_depth(e)', cone)
        self.assertIn('eye=.85f*(p->v.maxs[2]-p->v.mins[2]);', cone)
        self.assertIn('AW_CombatContact(rules_z,to,eye,AW_CreatureContactHeight(e),gap,to[2],reach,', cone)
        self.assertIn('if(p->v.waterlevel>=2){free_z=aw_combat_settings;free_z.fCombatAngleZ=1000;', cone)
        self.assertIn('SV_Move(from,vec3_origin,vec3_origin,at,MOVE_NOMONSTERS,p)', cone)
        self.assertNotIn('slot_of(e)==NULL', cone)

    def test_the_column_looks_from_the_players_eye_and_the_local_view(self):
        scene = code('aw_scene.c')
        column = function(scene, 'edict_t *AW_NPCMeleeTarget(edict_t *p,float drop,float limit,float reach,float angle_z,'
                                 'int (*dead)(edict_t *e),\n                           float *near_hit,int large) {')
        self.assertIn('if(dead && dead(e))continue;', column)   # a body never stands in the blow's way
        # the eye and the view come from one function, which the automated fight's crosshair asks too
        # (DBG-FIGHT-AIMS-FROM-FILM-CAMERA-79): the column takes no view of its own
        self.assertIn('AW_PlayerBlowView(p,drop,eye,angles);', column)
        self.assertNotIn('viewangles', column)
        view = function(scene, 'void AW_PlayerBlowView(edict_t *p,float drop,float *eye,float *angles) {')
        self.assertIn('VectorAdd(p->v.origin,p->v.view_ofs,eye);eye[2]-=drop;', view)
        self.assertIn('VectorCopy(cl.viewangles,angles);', view)
        self.assertIn('sv.active && svs.maxclients==1', view)
        self.assertNotIn('r_refdef', view)
        self.assertIn('AW_MeleeColumn(&a,mins,maxs,&near,aim)', column)
        self.assertIn('SV_Move(eye,vec3_origin,vec3_origin,at,MOVE_NOMONSTERS,p)', column)
        self.assertIn('actor_aim_box(e,m,mins,maxs);', column)
        extra = column.index('AW_LargeMeleeColumn(&a,mins,maxs,&near,point)')
        self.assertLess(column.index('else if(large)continue;'), extra)
        self.assertLess(extra, column.index('tr=SV_Move('))
        self.assertLess(column.index('if(tr.fraction<1 || tr.startsolid || tr.allsolid)continue;'), column.index('best=e;'))
        # the view's ray (the use key's and the opening blow's before) is unchanged
        reach = function(scene, 'edict_t *AW_NPCTargetReach(edict_t *p,vec3_t angles,float reach) {')
        self.assertNotIn('AW_MeleeColumn', reach)

    def test_one_saved_setting_for_the_options_and_the_console(self):
        combat = (SRC / 'aw_combat.c').read_text(encoding='latin-1')
        self.assertIn('static cvar_t melee_cvar={"aw_combat_melee","0",true};', combat)
        self.assertIn('Cvar_RegisterVariable(&melee_cvar);', combat)
        self.assertIn('!Q_strcasecmp(a,"melee")', combat)
        self.assertIn('| melee exact/cone/large |', combat)
        menu = (SRC / 'aw_menu.c').read_text(encoding='latin-1')
        self.assertIn('Cvar_SetValue("aw_combat_melee",(float)((index+(direction<0?2:1))%3));', menu)
        self.assertIn('"Melee hits: Larger hitboxes":mode?"Melee hits: Morrowind cone":"Melee hits: Exact"', menu)
        self.assertIn('#define CONTROL_MELEE (CONTROL_STYLE+5)', menu)
        # dbg combat melee exact/cone/large keeps its word on the way to the command (else it got the mode alone)
        self.assertIn('(!strcmp(r->command,"aw_combat_cmd") && !strcmp(r->words,"combat melee"))',
                      (SRC / 'aw_console.c').read_text(encoding='latin-1'))
        commands = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('\nPLAYTESTING|combat melee|aw_combat_cmd|[exact / cone / large] ', commands)
        self.assertIn(' / contact / melee / ', commands)
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg combat melee` | - | [exact / cone / large] ', page)   # a row of its own, with its help
        docs = (ROOT / 'docs' / 'COMBAT.md').read_text(encoding='utf-8')
        self.assertIn('Melee hits', docs)
        self.assertIn('dbg combat melee cone', docs)
        keys = (ROOT / 'docs' / 'KEYMAPS.md').read_text(encoding='utf-8')
        self.assertIn('Melee hits', keys)


if __name__ == '__main__':
    unittest.main()
