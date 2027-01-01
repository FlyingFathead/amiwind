# SPDX-License-Identifier: GPL-3.0-only
"""Automated fights for scripted play tests: dbg npcattack, dbg npcloot, dbg fightallhostiles and dbg autoheal
(DBG-NPC-ATTACK-LOOT-73, DBG-FIGHTALLHOSTILES-73, DBG-AUTOHEAL-73; docs/COMBAT.md "Automated fights").

One controller plays the player in a real fight through the player's own controls: the commands the keys are bound to
and the view turned as the mouse turns it. It never sets a health, a hit or a death; a body is searched through its
own window's keys and a potion drunk with the inventory window's own keys. Its rules (aw_fight_rules.c) run natively with
the combat layer's movement rule; the wiring, the inputs, the reset and the catalogue are read from the sources."""
import json
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))
import console_commands_doc as doc  # noqa: E402

HANDLERS = {'npcattack': 'aw_npcattack', 'npcloot': 'aw_npcloot', 'fightallhostiles': 'aw_fightallhostiles',
            'autoheal': 'aw_autoheal', 'ready': 'aw_ready', 'readycombat': 'aw_readycombat',
            'readymagic': 'aw_readymagic'}
# every command the controller queues: the commands the player's keys are bound to (aw_menu.c's controls), and the
# magic window's own selection command, nothing else
PLAYER_COMMANDS = {'+forward', '-forward', '+back', '-back', '+moveleft', '-moveleft', '+moveright', '-moveright',
                   '+attack', '-attack', '+aw_alt', '-aw_alt', 'impulse 202', 'aw_magicfx ready', '+aw_use',
                   '-aw_use', 'aw_magic select', '+speed', '-speed'}


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, name):
    m = re.search(r'\n(?:static\s+)?[\w\s\*]*?\b%s\s*\([^)]*\)\s*\{' % re.escape(name), text)
    assert m, name
    start = i = m.end()
    depth = 1
    while depth and i < len(text):
        depth += {'{': 1, '}': -1}.get(text[i], 0)
        i += 1
    return text[start:i]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_the_words_the_moves_the_pick_and_the_lines(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_fight_test.c', [SRC / 'aw_fight_rules.c', SRC / 'aw_combat_rules.c'],
                                               cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])


class Wiring(unittest.TestCase):
    def test_off_costs_one_pointer_test_before_the_frames_commands(self):
        exec_c = uncommented(code('aw_exec.c'))
        frame = function(exec_c, 'AW_ExecFrame')
        # the hook runs first, a batch running or not: before the batch's own early return
        self.assertLess(frame.index('if(aw_fight_frame)aw_fight_frame();'), frame.index('if(!active)return;'))
        self.assertIn('\nvoid (*aw_fight_frame)(void);', exec_c)
        engine = ''.join(uncommented(f.read_text(encoding='latin-1')) for f in sorted(SRC.glob('*.c')))
        self.assertEqual(len(re.findall(r'^void \(\*aw_fight_frame\)\(void\);', engine, flags=re.M)), 1)
        fight = uncommented(code('aw_fight.c'))
        # the hook is set only while a fight, autoheal, a stance request or dbg autorest (PLAYTHROUGH-HEALTH-CHECK-REST-77)
        # is on, and New Game takes it away
        self.assertIn('aw_fight_frame=fight.on || heal.on || stance.on || autorest_on()?frame:NULL;', fight)
        self.assertIn('aw_fight_frame=NULL;', function(fight, 'fight_reset'))
        # the host frame and the combat header (both keyed by build stages) are not touched
        for keyed in ('host.c', 'aw_combat.h', 'quakedef.h'):
            for name in ('aw_fight.h', 'aw_fight_frame', 'AW_Fight'):
                self.assertNotIn(name, code(keyed), keyed)
        debug = code('aw_debug.c')
        self.assertIn('AW_EventsInit();', debug)
        self.assertLess(debug.index('AW_EventsInit();'), debug.index('AW_FightInit();'))

    def test_no_libm_trigonometry_the_68040_lacks(self):
        # FIGHT-ASIN-FPU-UNIMPL-75: the engine build's FPU reach check refused the libm asin (gate 18120) and then sin
        # (gate 18121) in the fight code: its angles go through mathlib.c's FPU-safe forms (Q_SinCosDeg) or atan2
        for name in ('aw_fight.c', 'aw_fight_rules.c'):
            text = uncommented(code(name))
            self.assertEqual(re.findall(r'(?<![A-Za-z_])(sin|cos|tan|asin|acos|atan|sinf|cosf)\(', text), [], name)

    def test_only_the_players_own_controls_never_a_shortcut(self):
        fight = uncommented(code('aw_fight.c'))
        # every text the controller queues: each literal in a Cbuf_AddText call, the held controls' two tables, and
        # the one built line (the magic selection put back after a cast)
        queued = []
        for call in re.findall(r'Cbuf_AddText\((.*?)\);', fight):
            queued += re.findall(r'"((?:[^"\\]|\\.)*)"', call)
        for table in re.findall(r'hold_(?:down|up)\[HOLDS\]=\{([^}]*)\}', fight):
            queued += re.findall(r'"([^"]*)"', table)
        self.assertEqual(re.findall(r'Cbuf_AddText\(([a-z]\w*)\);', fight), ['line'])
        self.assertIn('Q_snprintf(line,sizeof(line),"aw_magic select \\"%s\\"\\n",heal.prev_item);', fight)
        queued.append('aw_magic select')
        commands = set()
        for text in queued:
            for line in text.replace('\\n', '\n').split('\n'):
                if line.strip():
                    commands.add(line.strip())
        self.assertTrue(commands <= PLAYER_COMMANDS, commands - PLAYER_COMMANDS)
        for needed in ('+attack', '-attack', '+aw_alt', '+forward', '+moveleft', '+moveright', '+back', 'impulse 202',
                       '+aw_use', '-aw_use', 'aw_magicfx ready', '+speed', '-speed'):
            self.assertIn(needed, commands)
        # FIGHT-WALKS-AT-ARCHER-79: the run key is held with the forward key only, at a target the combat layer says acts
        # from afar, after the look for an edge (which takes the run away), and let go with every other held key
        self.assertEqual(fight.count('want|=HOLD_RUN'), 1)
        self.assertIn('if(m.run && m.forward>0)want|=HOLD_RUN;', fight)
        self.assertLess(fight.index('keep_off(p,&m);'), fight.index('want|=HOLD_RUN'))
        self.assertIn('v.from_afar=AW_CombatActorFromAfar(t);', fight)
        self.assertEqual(function(fight, 'fight_hold').count('k<HOLDS'), 1)
        self.assertNotIn('AW_CombatActorFromAfar', code('aw_combat.h'))   # the CHIM world stage keys that header
        # no health, death or damage written, no item count set, no kill or give: never a shortcut
        for pattern in (r'v\.health\s*[-+*/]?=(?!=)', r'deadflag\s*=(?!=)', r'AW_CombatDamage', r'T_Damage',
                        r'AW_CombatKill', r'AW_StateSet', r'AW_ItemAdd', r'AW_ContainerTake', r'current\[\d\]\s*=(?!=)',
                        r'maximum\[\d\]\s*=(?!=)'):
            self.assertEqual(re.findall(pattern, fight), [], pattern)
        self.assertEqual([q for q in queued if re.search(r'\b(kill|give|dbg|god|noclip)\b', q)], [])
        # the view turns at a capped rate, as the mouse turns it; the body's window by its own keys
        self.assertIn('AW_FIGHT_TURN_RATE*(float)host_frametime', fight)
        for key in ("AW_CStripKey('1')", "AW_CStripKey('t')", "AW_CStripKey('q')", 'AW_CStripKey(K_ESCAPE)'):
            self.assertIn(key, fight)
        # a potion with the inventory window's own keys (dbg inventory use's run, MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75), a
        # spell by the magic stance and the attack button
        self.assertIn('AW_WinKeysRun(AW_WINKEYS_USE,it.id,1,heal_say)', function(fight, 'drink'))
        self.assertIn('AW_InventoryCarried(potion_row,&c)', function(fight, 'drink'))
        self.assertIn('Cbuf_AddText("+attack\\n")', function(fight, 'cast_step'))

    def test_autoheal_drinks_with_the_inventory_windows_own_keys(self):
        """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: autoheal's potion is drunk as dbg inventory use drinks it (the window opened
        with the key the player bound to it, after its opening's checks, and the potion's row used with its use key:
        aw_winkeys.c AW_WinKeysRun), never by the window's Use called without the window (dbg consume's route, the
        consume shortcut, CONSUME-SHORTCUT-INCONSISTENT-75). What is drunk and when are as before: the same pick, the
        same due test. A window that could not be worked now is tried again at the next due; a refusal of the game's own
        (the window kept shut, the item said no) counts as before, as nothing to drink until the carried items change.
        The window lets go of the held keys, so a fight's held keys are let go first and pressed again by its next step."""
        fight = uncommented(code('aw_fight.c'))
        drink = function(fight, 'drink')
        for call in ('aw_worldui_use', 'aw_inventory_use', 'inventory_action', 'AW_InventoryOpen'):
            self.assertIsNone(re.search(r'\b%s\s*\(' % call, drink), call)
        self.assertLess(drink.index('k=AW_FightHealPick(c.total,c.n,max-hp);'), drink.index('AW_WinKeysRun('))
        self.assertLess(drink.index('if(fight.held)fight_hold(0);'), drink.index('AW_WinKeysRun('))
        self.assertIn('if(r==AW_WINKEYS_FAILED)*later=1;', drink)
        self.assertIn('static void heal_say(void *ctx,const char *line){(void)ctx;Con_Printf("dbg autoheal: %s",line);}',
                      fight)
        self.assertIn('#include "aw_winkeys.h"', code('aw_fight.c'))
        heal = function(fight, 'heal_frame')
        self.assertIn('drink(hp,max,line,&later)', heal)
        self.assertLess(heal.index('if(later)return;'), heal.index('heal.carried=mark;'))
        # the word and autoheal run the same path: the console's word reads its words and hands them to the run
        keys = uncommented(code('aw_winkeys.c'))
        self.assertIn('(void)AW_WinKeysRun(a.what,a.item,a.count,NULL);', function(keys, 'winkeys_command'))
        run = keys[keys.index('int AW_WinKeysRun('):keys.index('static void winkeys_command(')]
        for needle in ('ran=press_open(k);', 'r=AW_WinKeysInventory(&w,what,item,count);', 'w.say=out;', 'm.say=out;',
                       'command=magic?"aw_magicmenu":"aw_inventory";'):
            self.assertIn(needle, run)
        self.assertIn('int AW_WinKeysRun(int what,const char *item,int count,void (*say_line)(void *ctx,const char *line));',
                      code('aw_winkeys.h'))
        # its lines are autoheal's own (each starts "dbg autoheal: "), so a use stage of the quest verdict never takes
        # them for its word's done line; the checker reads dbg autoheal as no shortcut, dbg consume stays consume
        import quest_ladder as ql
        import macro_library as ml
        said = 'dbg autoheal: inventory: use: done: 1 p_restore_health_s ("Standard Restore Health") with the ' \
               'inventory window\'s own keys (row 3 of 9, All; E), carried 2 -> 1; the window said "Drank"; the ' \
               'inventory window closed'
        self.assertIsNone(ql.USE_DONE.match(said))
        self.assertIsNotNone(ql.USE_DONE.match(said[len('dbg autoheal: '):]))
        self.assertEqual(ml.line_shortcuts(['dbg autoheal 50', 'dbg autoheal 40 any', 'dbg consume p_restore_health_s']),
                         [set(), set(), {'consume'}])

    def test_hostiles_by_the_combat_layers_own_state(self):
        fight = uncommented(code('aw_fight.c'))
        nearest = function(fight, 'nearest_hostile')
        self.assertIn('AW_CombatFighterEdicts(list,16)', nearest)
        self.assertIn('AW_CombatTargetOf(e,&fights)', nearest)
        self.assertIn('AW_CombatSlotState(e,NULL)!=1', nearest)

    def test_autoheal_tests_the_health_first_and_the_potions_only_when_due(self):
        heal = function(uncommented(code('aw_fight.c')), 'heal_frame')
        line = heal.index('if(hp>line)return;')
        self.assertLess(line, heal.index('AW_EffectsMagnitude('))
        self.assertLess(line, heal.index('drink('))
        self.assertLess(heal.index('AW_FightHealDue('), heal.index('drink('))
        # "out of potions" said once per change
        self.assertIn('if(heal.carried && heal.carried==mark)return;', heal)
        self.assertIn('heal.out_said=1;', heal)

    def test_new_game_ends_every_run(self):
        fight = uncommented(code('aw_fight.c'))
        self.assertIn('AW_ResetRegister("automated fights and autoheal",fight_reset,fight_digest);', fight)
        reset = function(fight, 'fight_reset')
        self.assertIn('fight_hold(0);', reset)   # every control it held let go
        self.assertIn('memset(&fight,0,sizeof(fight));memset(&heal,0,sizeof(heal));', reset)
        # the stance request and the fights' own hold of the attack button go with them (only their own name: the gym's
        # strike ring lets go of its own, GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74)
        self.assertIn('memset(&stance,0,sizeof(stance));', reset)
        self.assertIn('AW_InspectAttackSwap(&button_owner,NULL);', reset)


class KeepsOffEdges(unittest.TestCase):
    """DBG-NPCATTACK-STRAIGHT-LINE-APPROACH-78: the rule and a simulated landing are in aga_fight_test.c (edges), the real
    presses in aga_fightback_glue_test.c (edge_runs); here that both walks of the fight ask before a step is held."""

    def test_the_floor_is_looked_for_before_a_step_is_held(self):
        fight = uncommented(code('aw_fight.c'))
        for walk in ('fight_step', 'body_step'):
            step = function(fight, walk)
            self.assertEqual(step.count('keep_off(p,&m);'), 1, walk)
            self.assertLess(step.index('keep_off(p,&m);'), step.index('want|=HOLD_FORWARD'), walk)
        # the walks' own probe: a missing floor, or a lower one too steep to stand on with none beside it; a wall, water,
        # by the walks' own rule (aw_localroute.h LEDGES; tests/aga_localroute_test.c ledges), from the
        # next step to the look's end
        look = function(fight, 'edge_on')
        self.assertIn('n=(int)(look/AW_LR_LEDGE_RUN+.99f);', look)
        self.assertIn('for(k=0;k<=n;k++){', look)   # the next step's own place first, then the even ones
        self.assertIn('d=AW_FightEdgePlace(look,step,k,n);', look)
        self.assertEqual(look.count('AW_PathfindLedge('), 1)
        self.assertEqual(fight.count('AW_PathfindLedge('), 1)
        self.assertIn('return edge_on(p,x,y,fight.edge_look,fight.edge_step,fight.edge_down,&fight.edge_fall);',
                      function(fight, 'edge_that_way'))
        # a floor he could not climb back from, unless the target is down there; the walk's last stretch asks for ledges alone
        self.assertIn('if(!down && at>=0 && AW_LocalOneWay(was,z,d-at)){*fall=was-z;return 1;}', look)
        self.assertIn('fight.edge_down=below>AW_LR_STEP_HEIGHT && below<=AW_LR_LEDGE_DROP;', function(fight, 'keep_off'))
        self.assertIn('speed*(float)host_frametime,1,&fall);', function(fight, 'AW_FightEdgeAhead'))
        self.assertNotIn('AW_PathfindFloorUnder(', fight)
        # a fall under way (a drop the walk planned) is not judged, by the fight or by the walk's last stretch
        self.assertIn('((int)p->v.flags&FL_ONGROUND) && p->v.waterlevel<2', function(fight, 'edge_asked'))
        self.assertIn('if(!edge_asked(p) ||', function(fight, 'keep_off'))
        self.assertIn('return edge_asked(p) && edge_on(', function(fight, 'AW_FightEdgeAhead'))


class NoSwingsAimAndStance(unittest.TestCase):
    """DBG-NPCATTACK-NO-SWINGS-73 and DBG-READY-STANCE-73. In play (v0.0.73-dev7, the mudcrab of the West Gash) dbg
    npcattack ran with the inspect HUD on: every attack press became a pin and the fight never swung. Each check below
    fails on the code before the fix."""

    def test_the_inspect_hud_passes_the_fights_attack_button(self):
        fight = uncommented(code('aw_fight.c'))
        # the fight or autoheal owns the button while it plays it; arm() keeps that current, the reset lets go of it.
        # It takes and lets go of its own name only (GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74: the stance request of the
        # gym ring's dbg ready wrote "no owner" over the ring's name; tests/aga_inspect_test.c drives that route)
        self.assertIn('AW_InspectAttackSwap(&button_owner,fight.on?command_names[fight.a.command]:heal.busy?heal_owner:NULL);',
                      fight)
        self.assertIn('static const char heal_owner[]="dbg autoheal";', fight)
        self.assertIn('owner_now();', function(fight, 'arm'))
        buttons = function(uncommented(code('aw_inspect.c')), 'buttons')
        self.assertLess(buttons.index('if(AW_InspectAttackOwner()){held=down;return bits;}'), buttons.index('if(enabled)'))
        # presses that give no swing end the run with the reason, never 80 silent seconds
        step = function(fight, 'fight_step')
        self.assertIn('AW_FightNoSwing(fight.unanswered,', step)
        self.assertIn('no_swing_reason(p);stop(AW_FIGHT_NO_SWING);', step)

    def test_aims_at_the_chest_or_the_body_from_the_live_position_and_strikes_only_on_the_crosshair(self):
        fight = uncommented(code('aw_fight.c'))
        step = function(fight, 'fight_step')
        # the aim point every frame from the target as it is (its origin and box now), turned and tilted to it
        self.assertIn('aim_point(t,mid,&aimed);', step)
        self.assertNotIn('middle(t,mid)', step)           # the box's middle: an NPC's belly, above a mudcrab
        self.assertLess(step.index('aim_point(t,mid,&aimed);'), step.index('face(p,mid,&v.yaw_error,&v.pitch_error);'))
        # the one aim point of the automated aims (AIM-LEVEL-WALK-CENTRE-MASS-74, tests/test_aimpoint.py): a person at
        # three quarters of its drawn height, a creature at its drawn frame's middle (the crosshair's pick box)
        aim = function(fight, 'aim_point')
        self.assertIn('AW_AimPointOf(e,aimed);', aim)
        self.assertIn('AW_InspectFrameCentre(&cl_entities[n],in.frame_centre)', code('aw_aimpoint.c'))
        self.assertIn('cl.viewangles[PITCH]+=e;', function(fight, 'face'))
        # a strike only with the inspect HUD's own pick on the target (a body looked through: the test below)
        self.assertIn('AW_InspectTargetPast(&n,focal,body_in_line)', step)
        # nothing read is no confirmation either: the line's verdict (aga_fight_test.c verdict) is clear only with both
        # on the target, an enemy of the player in front of it aside (test_an_enemy_in_the_line_is_fought below)
        self.assertIn('verdict=AW_FightLineVerdict(line_kind(picked),line_kind(blow));', step)
        self.assertIn('if(verdict==AW_FIGHT_LINE_BLOCKED){', step)
        # and the blow's own rule must take the target (an ally nearer in the crosshair's column took a blow meant
        # for its enemy): asked before the confirmation, said once per actor in the way
        self.assertLess(step.index('blow=AW_CombatBlowTarget(p,&blow_gap,&way);'),
                        step.index('if(verdict==AW_FIGHT_LINE_BLOCKED){'))
        self.assertIn('fight.blow=blow==t?0:blow?NUM_FOR_EDICT(blow):-1;', step)   # another actor, or no one
        self.assertIn('if(fight.blow && fight.blow!=fight.blow_said){', step)
        # FIGHTALL-SWINGS-THROUGH-ALLY-74: the place in the frame of the no-swing, in the debug log only, after the
        # no-swing lines and inside the same once-per-actor block
        said = step.index('if(fight.blow && fight.blow!=fight.blow_said){')
        place = step.index('if(developer.value){', said)
        self.assertLess(step.index('a step aside\\n",', said), place)
        self.assertLess(place, step.index('fight.blow_said=fight.blow;'))
        self.assertIn('AW_InteractViewWords(cl.viewangles[YAW],cl.viewangles[PITCH],facing,sizeof(facing));', step)
        self.assertIn('Con_DPrintf("dbg %s: no swing at: %s %s, the fighter local %ld %ld %ld, facing %s; the target '
                      'local "\n                            "%ld %ld %ld; in the way %s\\n",', step)
        self.assertEqual(fight.count('no swing at:'), 1)
        self.assertNotIn('Con_Printf("dbg %s: no swing at:', fight)   # never in the console's own lines
        self.assertIn('tr.blow=fight.blow;', step)
        # one rule for the blow and the question: the swing's melee_target and AW_CombatBlowTarget both pick by
        # blow_target; only the swing counts and prints
        combat = uncommented(code('aw_combat.c'))
        self.assertIn('edict_t *t=blow_target(p,reach,gap,&way);', function(combat, 'melee_target'))
        question = function(combat, 'AW_CombatBlowTarget')
        self.assertIn('t=blow_target(p,AW_CombatReach(&aw_combat_settings,f)*SCALE,&g,&way);', question)
        self.assertNotIn('melee_', question)
        self.assertNotIn('Con_Printf', question)
        # the reach as the swing's own (player_strike)
        self.assertIn('float reach=AW_CombatReach(&aw_combat_settings,&you)*SCALE', function(combat, 'player_strike'))
        self.assertNotIn('fight.pick>=0 && fight.pick!=NUM_FOR_EDICT(t)', step)
        self.assertLess(step.index('v.off_target=AW_FightLineStep(&fight.line,realtime,looked,blocked,'),
                        step.index('AW_FightDecide(&v,&m);'))
        # one trace line a second with the target's position and the aim point, while the combat readout is on
        self.assertIn('Cvar_VariableValue("aw_combat_readout")', step)
        self.assertIn('VectorCopy(t->v.origin,tr.target);VectorCopy(mid,tr.aim);', step)

    def test_the_blow_waits_only_for_a_block_button_that_blocks(self):
        # FIGHT-HOLDS-BLOW-FOR-AUTO-BLOCK-79: with the automatic block (the default) the button does nothing, and no shot is
        # ever blocked; the fight held its blow for it all the same, whenever a target wound up and a shield was worn
        # (tests/aga_fight_test.c decides the cases)
        step = function(uncommented(code('aw_fight.c')), 'fight_step')
        self.assertIn('v.shield=v.enemy_winding && AW_CombatGuardReady();', step)   # tests/test_fight_guard.py
        combat = code('aw_combat.c')
        self.assertIn('static cvar_t block_cvar={"aw_combat_block","0",true};', combat)
        self.assertIn('return block_cvar.value && combat_on.value &&', function(uncommented(combat), 'AW_CombatGuardReady'))
        self.assertIn('victim->block_off=1;          /* a shot is never blocked */', combat)

    def test_a_body_in_front_of_the_target_never_holds_the_crosshair(self):
        # FIGHTALL-CORPSE-HOLDS-CROSSHAIR-74 (the v0.0.74-dev9 ladder, rung 10, Vivec, Black Shalk Cornerclub): the dead
        # Favel Gobor lay in the view in front of Urven Davor; every confirmation read the body ("crosshair on entity 4,
        # not it") and the fight never swung. The original's blow never meets the dead (OpenMW getHitContact skips them,
        # its line of sight tests the world, the ground and doors), and the blow's rule here passes them (melee_body):
        # the confirmation looks through every dead actor but the target; the HUD's pin and the orbit still pick bodies
        # (tests/aga_inspect_test.c corpse_in_front drives the pick)
        fight = uncommented(code('aw_fight.c'))
        step = function(fight, 'fight_step')
        self.assertIn('if(AW_InspectTargetPast(&n,focal,body_in_line)>0)fight.pick=n;', step)
        self.assertNotIn('AW_InspectTarget(&n,focal)', step)
        self.assertIn('static int body_in_line(edict_t *e){return e!=fight.target && dead(e);}', fight)
        self.assertIn('static int dead(edict_t *e){return AW_ActorIsDead(e);}', fight)
        inspect = uncommented(code('aw_inspect.c'))
        # the HUD's questions take the drawn view and pass no one; the fight's takes the player's own eye
        # (DBG-FIGHT-AIMS-FROM-FILM-CAMERA-79, tests/test_fight_camera_aim.py)
        self.assertIn('int AW_InspectTarget(int *edict,float *focal) {return target(edict,focal,0,NULL);}', inspect)
        self.assertIn('int AW_InspectTargetPast(int *edict,float *focal,int (*pass)(struct edict_s *e)) '
                      '{return target(edict,focal,1,pass);}', inspect)
        # the pass is asked only of an actor the ray meets nearer than the best so far: no cost per actor per frame
        self.assertIn('if(hit>=0 && hit<limit && !(pass && pass(e))){limit=hit;best=e;bounds=1;}', inspect)
        self.assertIn('r=pick(&best,&st,&slot,&bounds,eye,dir,&limit,0,NULL);', function(inspect, 'pin_target'))
        for name in ('aw_cam.c', 'aw_view.c'):     # the orbit's pick is the HUD's: bodies too
            self.assertNotIn('AW_InspectTargetPast', code(name))

    def test_the_lines_clock_runs_in_real_time_and_a_spells_damage_is_taken(self):
        # FIGHTALL-ALLY-IN-LINE-STALL-74: a fight stood 58.7 s in front of an enemy with an ally in the line; the count
        # was the frame time (capped at 0.1 s a frame) and every frame off the aim point set it back to 0. The clock is
        # the rules' (aga_fight_test.c line_held, line_clock), given the host's realtime once a frame, set back only by
        # a clear line read; its end says what held the line and where
        fight = uncommented(code('aw_fight.c'))
        step = function(fight, 'fight_step')
        self.assertIn('v.off_target=AW_FightLineStep(&fight.line,realtime,looked,blocked,', step)
        self.assertIn('v.line_way=fight.line.way;', step)
        # the frame time only in the walk round's own step (its time of play, the movement's), never in the clock
        between = step[step.index('fight.pick=-1;'):step.index('AW_FightDecide(&v,&m);')]
        self.assertEqual(between.count('host_frametime'), 1)
        self.assertIn('!AW_FightArcStep(&fight.line,p->v.origin,t->v.origin,(float)host_frametime, '
                      '(fight.held&(HOLD_LEFT|HOLD_RIGHT))!=0 || (fight.kept&AW_FIGHT_KEPT_SIDE))){',
                      re.sub(r'\s+', ' ', between))   # a step aside the edge took is a way that gets no further round
        self.assertNotIn('off_target=0', step)
        self.assertNotIn('fight.off_target', fight)
        self.assertIn('if(v.off_target>AW_FIGHT_OFF_TARGET){line_end(p,t,v.off_target);stop(AW_FIGHT_OFF_TARGET_END);',
                      step)
        self.assertIn('stayed blocked %.1f s of real time, last by %s; %s; ', function(fight, 'line_end'))
        self.assertIn('AW_FightRoundWords(round,sizeof(round),&fight.line);', function(fight, 'line_end'))
        self.assertIn('the walk round it went %s last, turned back %d time%s, %.1f s of play',
                      function(uncommented(code('aw_fight_rules.c')), 'AW_FightRoundWords'))
        # the place line of the no-swing (a0f7b87) is kept
        self.assertEqual(fight.count('no swing at:'), 1)
        # a spell's damage on the player is taken: each step of a damage effect on him is told (aw_effects.c), and the
        # combat layer adds it to the totals the fight's "taken" reads (aga_combat_test.c "spell damage ok")
        entry = function(uncommented(code('aw_effects.c')), 'act_entry')
        self.assertIn('aw_effects_player_hurt(e->effect,before-a->dyn_cur[0]);', entry)
        combat = uncommented((SRC / 'aw_combat.c').read_text(encoding='latin-1'))
        self.assertIn('totals.taken_health+=health;', function(combat, 'effect_hurt'))
        self.assertIn('aw_effects_player_hurt=effect_hurt;', function(combat, 'AW_CombatInit'))
        self.assertIn('hurt_say();', function(combat, 'AW_CombatPhysics'))
        self.assertIn('c->taken=s->taken_health;', function(fight, 'counts_now'))
        # each cast's outcome said, and each landing on the player by effect
        self.assertIn('"Combat: %s\'s %s %s (roll %d, chance %.0f %%)\\n"', function(combat, 'cast_release'))
        land = function(uncommented((SRC / 'aw_mwhost.c').read_text(encoding='latin-1')), 'AW_MwscriptLandFrom')
        self.assertIn('"Combat: %s\'s %s on you: %s lands, magnitude %.1f for %.0f s (resisted %.0f %%)\\n"', land)
        self.assertIn('"Combat: %s\'s %s on you: %d of %d effects landed, health %.1f -> %.1f\\n"', land)

    def test_a_blocked_line_walks_round_the_target(self):
        # FIGHTALL-ALLY-IN-LINE-STALL-74, come back on the v0.0.75-dev1 image (Vivec, Black Shalk Cornerclub, map
        # vqi005): the one-way sidestep stood 10 s without moving with the follower in the line. The fight walks round
        # the target at its striking reach and turns back when a way gets no further round (aga_fight_test.c
        # line_held, round_rule, round_follower: a closed first way and a follower walking back into the line)
        header = uncommented(code('aw_fight.h'))
        rules = uncommented(code('aw_fight_rules.c'))
        self.assertIn('int AW_FightArcStep(aw_fight_line_t *l,const float *fighter,const float *target,float dt,'
                      'int walking);', header)
        self.assertIn('#define AW_FIGHT_OFF_TARGET 60.0f', header)
        self.assertNotIn('AW_FIGHT_CLOSE_PAST', header + rules)
        decide = function(rules, 'AW_FightDecide')
        self.assertIn('m->phase=AW_FIGHT_PHASE_ROUND;', decide)
        self.assertIn('if(v->gap>v->reach*AW_FIGHT_ROUND_FAR)m->forward=1;', decide)
        self.assertIn('else if(v->gap<v->reach*AW_FIGHT_ROUND_NEAR)m->forward=-1;', decide)
        arc = function(rules, 'AW_FightArcStep')
        self.assertIn('l->way=-l->way;l->turns++;', arc)
        # the player walks round; nothing of the follower is moved or asked
        for word in ('origin[0]=', 'origin[1]=', 'SV_', 'edict'):
            self.assertNotIn(word, arc)

    def test_an_enemy_in_the_line_is_fought_and_the_lines_bound_holds_through_a_flicker(self):
        # FIGHTALL-ALLY-IN-LINE-STALL-74 (the v0.0.75-dev2 image, the check mechanics/tooling/fightall_ally_in_line; Vivec,
        # Black Shalk Cornerclub, map vqi005, the fighter at local 127 -66 0, facing W 286, tilt 11): dbg
        # fightallhostiles stood 300 s walking round Urven Davor while Ethys Savil, then Favel Gobor, both fighting the
        # player, stood pressed against him in the line, never struck; and its line's end never came, set back by every
        # clear frame and every step of the target. The rules are aga_fight_test.c's verdict, foe_in_line, line_flicker
        # and line_clock; here the wiring
        fight = uncommented(code('aw_fight.c'))
        step = function(fight, 'fight_step')
        # what each holds, by the combat layer's own state as nearest_hostile reads it: alive and fighting the player
        kind = function(fight, 'line_kind')
        self.assertIn('if(e==fight.target)return AW_FIGHT_HOLDS_TARGET;', kind)
        self.assertIn('if(AW_CombatSlotState(e,NULL)!=1)return AW_FIGHT_HOLDS_OTHER;', kind)
        self.assertIn('AW_CombatTargetOf(e,&fights);', kind)
        self.assertIn('return fights?AW_FIGHT_HOLDS_FOE:AW_FIGHT_HOLDS_OTHER;', kind)
        # fightallhostiles takes the enemy in the line as its target, after the line was read and before its clock;
        # an enemy that failed before in the run is struck on the way, never chosen again
        switch = 'if(foe && fight.a.command==AW_FIGHT_CMD_ALL && !skipped(ref_of(foe))){foe_first(p,foe);return;}'
        self.assertIn(switch, step)
        self.assertLess(step.index('verdict=AW_FightLineVerdict('), step.index(switch))
        self.assertLess(step.index(switch), step.index('v.off_target=AW_FightLineStep('))
        first = function(fight, 'foe_first')
        self.assertIn('set aside after %.1f s: %s (reference %lu), who fights "\n               "the player too, holds the '
                      'line to it; fought first\\n"', first)
        self.assertIn('enemy_take(p,foe);', first)
        # the target is set aside, neither killed nor failed: no enemy_done, no skipped entry
        for word in ('enemy_done', 'fight.skipped', 'fight.fails'):
            self.assertNotIn(word, first)
        # the one line an enemy is taken on with, its number kept when met again: the summary counts each enemy once
        take = function(fight, 'enemy_take')
        self.assertIn('if(i<fight.mets)fight.number=i+1;', take)
        self.assertIn('else{fight.number=++fight.enemies;if(fight.mets<MET)fight.met[fight.mets++]=ref;}', take)
        self.assertIn('"dbg fightallhostiles: enemy %d: %s (reference %lu, %s), %.0f units away\\n",fight.number,', take)
        self.assertEqual(fight.count('units away\\n"'), 1)    # the one enemy line (the quest ladder's ENEMY reads it)
        self.assertIn('if((t=nearest_hostile(p,fight.a.radius))!=NULL){enemy_take(p,t);return;}',
                      function(fight, 'idle_step'))
        self.assertIn('"fightallhostiles: enemy %d",fight.number);', function(fight, 'enemy_done'))
        # said once per actor in the way, the no-swing words kept for anyone else
        self.assertIn('fights the player too; %s\\n",command_words[fight.a.command],', step)
        self.assertIn('fight.a.command==AW_FIGHT_CMD_ALL?"fought first":"struck on the way");', step)
        # the line starts afresh only when the target is hurt (its health down since the last frame), read before the
        # clock's step; a clear frame and the target's steps no longer set it back (aw_fight_rules.c AW_FightLineStep)
        hurt = 'if(health<fight.target_health)AW_FightLineHurt(&fight.line);'
        self.assertIn(hurt, step)
        self.assertLess(step.index(hurt), step.index('v.off_target=AW_FightLineStep('))
        self.assertIn('health=AW_ActorHealth(t);', step)   # the actor health module's one reading
        self.assertIn('fight.target_health=AW_ActorHealth(t);', function(fight, 'target_set'))
        rules = uncommented(code('aw_fight_rules.c'))
        line = function(rules, 'AW_FightLineStep')
        self.assertNotIn('memset', line)
        self.assertIn('if(read && !blocked){l->on=0;return 0;}', line)
        self.assertIn('void AW_FightLineHurt(aw_fight_line_t *l){memset(l,0,sizeof(*l));}', rules)

    def test_a_knocked_down_player_waits_and_is_never_given_up_for_it(self):
        # the v0.0.75-dev2 main quest run, Ilunibi, Marowak's Spine (map rif29f92c26d, local -420 757 58, facing NE 027,
        # tilt -4): while the player lay knocked down the fight pressed on, counted 36 presses without a swing in 2 s and
        # gave the foe up, three rounds in a row. The rule is aga_fight_test.c knocked_down; here the wiring: the combat
        # layer's own input lock, read before the decide, the presses set back while he is down, the line not read
        fight = uncommented(code('aw_fight.c'))
        step = function(fight, 'fight_step')
        self.assertIn('v.down=aw_combat_input_locked && aw_combat_input_locked();', step)
        # the same step serves dbg npcattack (Soul's Rattle, map ria8bd10187b, given up after 9.0 s on dev2): the wait
        # and its bound sit in fight_step, before the decide; a lasting paralysis ends as its own end, with its line
        self.assertIn('if(!v.down)fight.down_from=0;', step)
        self.assertIn('fight.unanswered=0;\n        if(!fight.down_from)fight.down_from=realtime;', step)
        self.assertIn('if(AW_FightDownTooLong((float)(realtime-fight.down_from))){', step)
        self.assertIn('fight.down_from=0;stop(AW_FIGHT_HELD_DOWN);return;', step)
        self.assertIn('the player knocked down or paralysed for %.1f s of real time without getting up', step)
        self.assertLess(step.index('stop(AW_FIGHT_HELD_DOWN)'), step.index('AW_FightDecide(&v,&m);'))
        self.assertIn('static void stop(int end){if(fight.a.command==AW_FIGHT_CMD_ALL)enemy_done(end);else finish(end);}',
                      fight)
        self.assertIn('if(!v.down && v.gap<=v.reach*AW_FIGHT_IN_REACH', step)
        decide = function(uncommented(code('aw_fight_rules.c')), 'AW_FightDecide')
        self.assertLess(decide.index('if(v->down){m->phase=AW_FIGHT_PHASE_DOWN;return;}'), decide.index('if(v->hands==3){'))

    def test_no_swing_starts_and_none_lands_on_one_the_fight_never_strikes_near_the_blows_way(self):
        # FIGHTALL-SWINGS-THROUGH-ALLY-74 on the v0.0.75-dev2 image (Vivec, Black Shalk Cornerclub, map vqi005, the fighter
        # at local 109 -92 0, facing N 340, tilt 12): a swing started on the one frame whose blow read clear and the
        # companion stepped into it before the hit key. The rule is aga_fight_test.c ally_steps_in; here the wiring
        fight = uncommented(code('aw_fight.c'))
        step = function(fight, 'fight_step')
        near = function(fight, 'ally_near')
        # who counts: alive, not the player, not the target, not fighting the player; her speed measured, the margin hers
        self.assertIn('if(!AW_ActorIsAlive(e) || line_kind(e)!=AW_FIGHT_HOLDS_OTHER)continue;', near)
        self.assertIn('if(e==p || e==fight.target || e->free)continue;', near)
        self.assertIn('if(!(left>0))left=0;', near)
        self.assertIn('AW_FightAllyNear(to,fw,radius,half,fight.reach,speed*left)', near)
        self.assertIn('AW_HandDuration(AW_HAND_PUNCH,.9f)', function(fight, 'hit_time'))
        self.assertIn('Cvar_VariableValue("aw_combat_punch_hit")', function(fight, 'hit_time'))
        # (3) the start: held while she is near, the time to the hit key whole; the line held by her
        start = 'if(v.hands!=3 && (verdict==AW_FIGHT_LINE_CLEAR || (verdict==AW_FIGHT_LINE_FOE && fight.a.command!=AW_FIGHT_CMD_ALL)) &&'
        self.assertIn(start, step)
        self.assertIn('(ally=ally_near(p,aim_yaw,hit_time(),NULL,&ally_gap))!=NULL){\n            verdict=AW_FIGHT_LINE_BLOCKED;foe=NULL;', step)
        self.assertLess(step.index(start), step.index('blocked=1;'))
        self.assertIn('if(ally)holder=ally;\n            else if(blow && blow!=t)holder=blow;', step)
        self.assertIn('whom the fight never strikes, is near the blow\'s way (gap', step)
        # (1) during the swing: the time left, latched once a swing, the view turned off where she will be at the hit
        turn = function(fight, 'swing_off')
        self.assertIn('float left=(float)(field(p,"aw_hand_started",-1)+hit_time()-sv.time)', turn)
        self.assertIn('fight.turn_swing=fight.swings;fight.turn_e=NUM_FOR_EDICT(e);', turn)
        self.assertIn('cl.viewangles[YAW]=AW_FightTurn(yaw0,AW_FightTurnOff(ahead,yaw0,', turn)
        now = 'if(v.hands==3)swing_off(p,aim_yaw,yaw0);'
        # after the decide (a swing's button is held to its hit whatever the view), after the swings' count
        self.assertLess(step.index('AW_FightDecide(&v,&m);'), step.index(now))
        self.assertLess(step.index('if(v.hands==3 && !fight.swinging){'), step.index(now))
        self.assertIn('fight.ally_said=fight.turn_swing=fight.turn_e=0;', function(fight, 'target_set'))
        # the game's own blow, the hands and their clip are left as they are
        combat = code('aw_combat.c')
        self.assertIn('punch_struck=1;player_strike(p);', combat)
        self.assertNotIn('AW_Fight', function(uncommented(combat), 'watch_punch'))

    def test_the_ally_check_fights_with_the_axe_in_hand(self):
        # the v0.0.75-dev2 run of mechanics/tooling/fightall_ally_in_line fought bare-handed: the census office's iron
        # dagger is carried, not equipped (as the original leaves it), the weapon stance with no weapon equipped is the
        # fists ("fists: no weapon equipped"), and all 32 swings went at a hit chance of -1. The check arms Hors as the
        # main quest's ladder does (quests/main/seg_arm_axe), declared, and reads the axe readied before the fight
        macro = (ROOT / 'tests/macros/mechanics/tooling/fightall_ally_in_line.awdbg').read_text(encoding='utf-8')
        shortcuts = re.search(r'^#% shortcuts: (.*)$', macro, re.M).group(1).split(', ')
        for needed in ('give-items', 'console-equip', 'god', 'teleport', 'character-preset'):
            self.assertIn(needed, shortcuts)
        steps = [line for line in macro.splitlines() if line and not line.startswith('#')]
        arm = ['player->additem "iron battle axe" 1', 'waitfor item "iron battle axe" = 1 timeout 10',
               'player->equip "iron battle axe"', 'sleep 1', 'dbg ready weapon',
               'waitfor line "): weapon Iron Battle Axe (iron battle axe)" timeout 30']
        at = steps.index(arm[0])
        self.assertEqual(steps[at:at + len(arm)], arm)
        # in the room, before the thugs start and before the fight
        self.assertLess(steps.index('assert map vqi005'), at)
        self.assertLess(at, steps.index('"urven davor"->StartCombat player'))
        self.assertLess(at, steps.index('dbg fightallhostiles once'))
        # the line waited for is the stance function's own OK line with what it readied (aw_fight.c readied_words: the
        # right hand's weapon by name and record id; with no weapon equipped it reads "fists: no weapon equipped")
        fight = uncommented(code('aw_fight.c'))
        self.assertIn('Con_Printf("%s: %s: OK in %.1f s (%d step%s): %s\\n",stance.who,AW_StanceWord(stance.want),', fight)

    def test_one_stance_function_through_the_players_own_paths(self):
        fight = uncommented(code('aw_fight.c'))
        frame = function(fight, 'stance_frame')
        # F and R as the keys send them, the weapon by the inventory window's own equip; never the hands' fields
        self.assertIn('Cbuf_AddText("impulse 202\\n");', frame)
        self.assertIn('Cbuf_AddText("aw_magicfx ready\\n");', frame)
        self.assertIn('AW_StanceStep(&v,why,sizeof(why))', frame)
        wear = function(fight, 'wear')
        for needed in ('AW_InventoryCanEquip(it)', 'aw_inventory_equip_script(it,0)', 'aw_inventory_equip_script(it,1)',
                       'aw_inventory_equip_script(it,2)', 'AW_CombatEquipmentStore();', 'AW_CombatEquipmentChanged();',
                       'AW_InventoryItemSound(it,on)', 'aw_worldui_sound(sound)'):
            self.assertIn(needed, wear)
        for written in (r'"aw_hand_goal"\)?->_float\s*=', r'"aw_hand_state"\)?->_float\s*=', r'aw_magic_readied\s*=',
                        r'hand_set\(', r'->_float\s*=(?!=)'):
            self.assertEqual(re.findall(written, fight), [], written)
        # the fight and autoheal go through it: no Hands pressed of their own any more
        step = function(fight, 'fight_step')
        self.assertIn('stance_ask(AW_STANCE_WEAPON,command_names[fight.a.command]);', step)
        self.assertNotIn('impulse 202', step)
        self.assertIn('stance_ask(AW_STANCE_MAGIC,"dbg autoheal");', function(fight, 'cast_start'))
        self.assertIn('stance_ask(heal.was_stance,"dbg autoheal");', function(fight, 'cast_end'))
        # the hands hand the settled stance on (one compare a frame) and count each F or R press
        hands = uncommented(code('aw_hands.c'))
        self.assertIn('if(aw_hand_stance_note)aw_hand_stance_note(settled);', hands)
        self.assertIn('aw_hand_presses++;', function(hands, 'AW_HandReadyPress'))
        self.assertIn('aw_hand_stance_note=stance_note;', function(fight, 'AW_FightInit'))
        # the stance line: the console and stance.csv (aw_log.c), what is readied by name and record id
        line = function(fight, 'stance_line')
        self.assertIn('AW_LogPrintf(AW_LOG_STANCE,', line)
        self.assertIn('Con_Printf("Stance: %s -> %s at %.1f s, by %s; readied: %s; right hand: %s; left hand: %s; '
                      'magic selected: %s\\n"', line)
        magic = function(fight, 'magic_words')
        for needed in ('AW_ActorSpellId(index,id,sizeof(id))', '"nothing selected"', 'aw_state.magic.selected'):
            self.assertIn(needed, magic)
        self.assertIn('"fists: no weapon equipped"', function(fight, 'readied_words'))

    def test_a_body_is_searched_as_the_player_searches_it(self):
        # DBG-NPCLOOT-BODY-NOT-OPENED-76: on the v0.0.76-dev3 image (Vivec, Black Shalk Cornerclub, map vqi005) the
        # search walked forward 58 s into the companion in its line, 54 units from Ethys Savil's body (reference 217853),
        # with no stall check and no reason at the limit; and near a body it pressed the use key after 4 s whatever the
        # focus held. The rules (AW_FightBodyStep) run natively in aga_fight_test.c; here the glue that feeds them.
        fight = uncommented(code('aw_fight.c'))
        step = function(fight, 'body_step')
        # the aim: the middle of the body's lying use box (the box the use key's ray meets), the view turned onto it
        self.assertIn('if(!AW_SceneActorAimMiddle(t,fight.body_at))middle(t,fight.body_at);', step)
        self.assertIn('face(p,fight.body_at,&v.yaw_error,&v.pitch_error);', step)
        # the use key's own focus, read as the use key reads it (aw_corpse.c corpse_target, the "Search" hint)
        self.assertIn('v.focus=body_focus(p,t,&held,focus,sizeof(focus));', step)
        # the words of the focus and of what is in the way live in the frame's buffers: none kept in the fight's state
        state = fight[fight.index('static struct {'):fight.index('} fight;')]
        for kept in ('focus_words', 'way_words'):
            self.assertNotIn(kept, state)
        self.assertIn('AW_ActivateActor(p,p->v.v_angle)', function(fight, 'body_focus'))
        self.assertIn('AW_ActivateActor(p,p->v.v_angle)', function(code('aw_corpse.c'), 'corpse_target'))
        # one press, only in the phase the rules give with the focus on the body; nothing pressed "anyway"
        self.assertEqual(fight.count('Cbuf_AddText("+aw_use\\n-aw_use\\n");'), 1)
        self.assertLess(step.index('if(phase==AW_FIGHT_BODY_USE){'), step.index('Cbuf_AddText("+aw_use\\n-aw_use\\n");'))
        for gone in ('BODY_AIM', 'near_since'):
            self.assertNotIn(gone, fight)
        rules = uncommented(code('aw_fight_rules.c'))
        body = function(rules, 'AW_FightBodyStep')
        self.assertEqual(body.count('AW_FIGHT_BODY_USE'), 1)
        self.assertLess(body.index('if(v->focus==AW_FIGHT_FOCUS_BODY){'), body.index('AW_FIGHT_BODY_USE'))
        # every failure of the search says why and where before its end, the limit included
        for end in ('AW_FIGHT_BODY_NOT_REACHED', 'AW_FIGHT_BODY_NO_AIM'):
            self.assertIn(end, step)
        ends = step[step.index('if(phase==AW_FIGHT_BODY_UNREACHED || phase==AW_FIGHT_BODY_UNAIMED){'):
                    step.index('finish(phase==AW_FIGHT_BODY_UNREACHED?')]
        self.assertIn('body_why(reason);', ends)
        self.assertIn('body_why(reason);', function(fight, 'open_step'))
        limit = function(fight, 'fight_frame')
        self.assertLess(limit.index('body_limit_why();'), limit.index('finish(AW_FIGHT_LIMIT);'))
        self.assertIn('AW_FightBodyWhyLine(', function(fight, 'body_why'))
        # one formatter for each part of the line: the place in the walk's own words (the goto lines', dbg events'), the
        # walk round in the fight's blocked line's words, the focus in the rules' words; none of them a copy of its own
        self.assertIn('AW_InteractPlaceWords(place,sizeof(place));', function(fight, 'body_why'))
        self.assertIn('AW_FightRoundWords(round,sizeof(round),w->round);', function(rules, 'AW_FightBodyWhyLine'))
        self.assertIn('AW_FightBodyFocusWord(focus)', function(fight, 'body_focus'))
        for formatter in ('Exterior, cell', 'Interior, cell', 'local %ld %ld %ld, facing'):
            self.assertNotIn(formatter, function(rules, 'AW_FightBodyWhyLine'))
            self.assertNotIn(formatter, function(fight, 'body_why'))
        self.assertEqual((rules + fight).count('the walk round it went %s last'), 1)
        # who stands in the way is named by entity, reference and record id, the companion and followers marked
        words = function(fight, 'actor_words')
        for needed in ('AW_CompanionEdict', 'AW_AmbientLeaderOf', '"the player\'s companion"', '"a follower of the player"'):
            self.assertIn(needed, words)
        # only the window of this body is worked: another's strip is shut with its own key, a dialogue is said
        self.assertIn('AW_CStripReference()==fight.ref', function(fight, 'open_step'))
        self.assertIn('AW_DialWindowSpeaker()', function(fight, 'use_outcome'))
        # the scene's aim point is declared by its maker and its caller, in no header a build stage keys
        self.assertIn('\nint AW_SceneActorAimMiddle(edict_t *e,float *out) {', code('aw_scene.c'))
        for header in sorted(SRC.glob('*.h')):
            self.assertNotIn('AW_SceneActorAimMiddle', uncommented(header.read_text(encoding='latin-1')), header.name)

    def test_with_nothing_in_hand_the_best_carried_weapon_is_equipped_and_readied(self):
        # DBG-FIGHT-FISTS-WEAPON-CARRIED-76: on the v0.0.76-dev3 image (map vf0930, Exterior, cell -1,-6, Ascadian Isles
        # Region, road leg 6 of the opening_seyda_to_caius chain) the player carried the character creation's dagger and
        # fought the Rat (reference 374310) bare-handed: the weapon stance with nothing in hand was the fists. The rules
        # (AW_FightArmRating, AW_FightArmPick, AW_FightArmLine, the stance's put on) run natively in aga_fight_test.c;
        # here the glue that feeds them.
        fight = uncommented(code('aw_fight.c'))
        step = function(fight, 'fight_step')
        # once a run, before the weapon stance is asked: nothing in the right hand = the best carried weapon chosen
        arm = step.index('if(!fight.armed && !stance.on){')
        self.assertLess(arm, step.index('s=AW_StanceOf(v.hands,v.hands_up,v.magic_ready,1);'))
        self.assertIn('if(!right_weapon() && arm_best()){', step)
        self.assertIn('fight.armed=2;stance_ask(AW_STANCE_WEAPON,command_names[fight.a.command]);fight.asked_stance=1;',
                      step)
        # no blow while it is equipped and readied; its failure ends the whole run at once (finish says the place)
        self.assertIn('if(fight.armed==2){fight_hold(0);return;}', step)
        self.assertIn('if(fight.armed==2)finish(AW_FIGHT_NOT_ARMED);else stop(AW_FIGHT_NO_STANCE);', step)
        # rated by the combat layer's port of the original's rule, the condition of the copy an equip takes, in one pass
        # over the carried kinds; the weapon line said; the choice handed to the stance function's put on
        best = function(fight, 'arm_best')
        for needed in ('AW_CombatSettingsLoad()', 'AW_InventoryCarried(arm_row,&a)', 'AW_FightArmLine(',
                       'Q_strcpy_bounded(stance.kept,a.best,sizeof(stance.kept));stance.chosen=1;'):
            self.assertIn(needed, best)
        row = function(fight, 'arm_row')
        for needed in ('AW_FightArmRating(&aw_combat_settings,a->f,&w)', 'AW_InventoryNextCopyCondition(&aw_state,it->id)',
                       'it->category!=AW_INV_WEAPON'):
            self.assertIn(needed, row)
        rules = uncommented(code('aw_fight_rules.c'))
        self.assertIn('AW_CombatRateWeapon(s,player,&none,&it,-1,0,0,1,1,0,0,w->condition,0)',
                      function(rules, 'AW_FightArmRating'))
        for copied in ('fDamageStrength', 'fFatigue', 'weapon_skill'):   # the rule is the combat layer's, never a copy
            self.assertNotIn(copied, rules)
        # put on by the inventory window's own equip; a refusal or a script that takes it off again fails the request
        # at once with its reason, through the rules' words
        frame = function(fight, 'stance_frame')
        self.assertIn('if(wear(&it,1,refused,sizeof(refused)) && !right_weapon())', frame)
        self.assertIn('v.refused=refused;v.put_on=put_on;v.chosen=stance.chosen;', frame)
        refused = frame[frame.index('v.refused=refused;'):]
        refused = refused[:refused.index('}')]
        self.assertIn('AW_StanceStep(&v,why,sizeof(why));', refused)
        self.assertIn('stance_end(AW_STANCE_FAILED,why);return;', refused)
        wear = function(fight, 'wear')
        for reason in ('AW_InventoryEquipRefusal()', '"its script took the equipping (OnPCEquip, PCSkipEquip)"',
                       '"the inventory did not equip it"'):
            self.assertIn(reason, wear)
        # nothing kept: no table of weapons in the fight's or the stance's state, the pass a local
        state = fight[fight.index('static struct {'):fight.index('} fight;')]
        for kept in ('aw_fight_arm_t', 'aw_fight_pick_t', 'arm_pass_t'):
            self.assertNotIn(kept, state)
        self.assertEqual(re.findall(r'static\s+(?:const\s+)?(?:aw_fight_arm_t|aw_fight_pick_t|arm_pass_t)\s', fight), [])


class Catalogue(unittest.TestCase):
    def test_four_rows_four_handlers_registered_once(self):
        rows = doc.entries(doc.CATALOGUE.read_text(encoding='utf-8'))
        mine = sorted((g, w, h) for g, w, h, _ in rows if h in HANDLERS.values())
        self.assertEqual(mine, sorted(('PLAYTESTING', w, h) for w, h in HANDLERS.items()))
        helps = {w: text for g, w, h, text in rows if h in HANDLERS.values()}
        for word, text in helps.items():
            self.assertIn('cost when on', text, word)
        engine = ''.join(f.read_text(encoding='latin-1') for f in sorted(SRC.rglob('*.c')))
        fight = code('aw_fight.c')
        for handler in HANDLERS.values():
            self.assertEqual(engine.count('Cmd_AddCommand("%s"' % handler), 1, handler)
            self.assertIn('Cmd_AddCommand("%s",' % handler, fight)
        page = (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        for word in HANDLERS:
            self.assertIn('| `dbg %s` |' % word, page)

    def test_built_shipped_and_written_down(self):
        # Built: the rules and the code in the engine's source list, the rules first (their place among the
        # other debug units is not this test's business: goto/interact and pathfinding sit after aw_events.c too).
        makefile = (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8')
        srcs = re.search(r'^SRCS = \\\n(.*?)\n\n', makefile, re.S | re.M).group(1).split()
        self.assertIn('aw_fight_rules.c', srcs)
        self.assertIn('aw_fight.c', srcs)
        self.assertEqual(srcs.index('aw_fight_rules.c') + 1, srcs.index('aw_fight.c'))
        shipped = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        for name in ('engine/aga/src/aw_fight.c', 'engine/aga/src/aw_fight.h', 'engine/aga/src/aw_fight_rules.c',
                     'tests/aga_fight_test.c', 'tests/test_fight.py'):
            self.assertIn(name, shipped)
        combat = (ROOT / 'docs/COMBAT.md').read_text(encoding='utf-8')
        self.assertIn('## Automated fights (v0.0.73)', combat)
        for word in HANDLERS:
            self.assertIn('`dbg %s' % word, combat)
        cost = (ROOT / 'docs/performance/DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg npcattack`, `dbg npcloot`, `dbg fightallhostiles`, `dbg autoheal` |', cost)
        self.assertIn('| `dbg ready`, `dbg readycombat`, `dbg readymagic` |', cost)
        self.assertIn('### The stance', combat)
        self.assertIn('automated fights and autoheal', (ROOT / 'docs/GAME_STATE_RESET.md').read_text(encoding='utf-8'))
        self.assertIn('waitfor line "dbg npcattack: OK"',
                      (ROOT / 'docs/FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
