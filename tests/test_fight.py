# SPDX-License-Identifier: GPL-3.0-only
"""Automated fights for scripted play tests: dbg npcattack, dbg npcloot, dbg fightallhostiles and dbg autoheal
(DBG-NPC-ATTACK-LOOT-73, DBG-FIGHTALLHOSTILES-73, DBG-AUTOHEAL-73; docs/COMBAT.md "Automated fights").

One controller plays the player in a real fight through the player's own controls: the commands the keys are bound to
and the view turned as the mouse turns it. It never sets a health, a hit or a death; a body is searched through its
own window's keys and a potion drunk through the inventory's own Use. Its rules (aw_fight_rules.c) run natively with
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
                   '-aw_use', 'aw_magic select'}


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
        # the hook is set only while a fight, autoheal or a stance request is on, and New Game takes it away
        self.assertIn('aw_fight_frame=fight.on || heal.on || stance.on?frame:NULL;', fight)
        self.assertIn('aw_fight_frame=NULL;', function(fight, 'fight_reset'))
        # the host frame and the combat header (both keyed by build stages) are not touched
        for keyed in ('host.c', 'aw_combat.h', 'quakedef.h'):
            for name in ('aw_fight.h', 'aw_fight_frame', 'AW_Fight'):
                self.assertNotIn(name, code(keyed), keyed)
        debug = code('aw_debug.c')
        self.assertIn('AW_EventsInit();', debug)
        self.assertLess(debug.index('AW_EventsInit();'), debug.index('AW_FightInit();'))

    def test_only_the_players_own_controls_never_a_shortcut(self):
        fight = uncommented(code('aw_fight.c'))
        # every text the controller queues: each literal in a Cbuf_AddText call, the held controls' two tables, and
        # the one built line (the magic selection put back after a cast)
        queued = []
        for call in re.findall(r'Cbuf_AddText\((.*?)\);', fight):
            queued += re.findall(r'"((?:[^"\\]|\\.)*)"', call)
        for table in re.findall(r'hold_(?:down|up)\[6\]=\{([^}]*)\}', fight):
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
                       '+aw_use', '-aw_use', 'aw_magicfx ready'):
            self.assertIn(needed, commands)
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
        # a potion by the inventory's own Use (dbg consume's route), a spell by the magic stance and the attack button
        self.assertIn('aw_worldui_use(&it)', function(fight, 'drink'))
        self.assertIn('AW_InventoryCarried(potion_row,&c)', function(fight, 'drink'))
        self.assertIn('Cbuf_AddText("+attack\\n")', function(fight, 'cast_step'))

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
        self.assertIn('if(fight.pick!=NUM_FOR_EDICT(t) || fight.blow){', step)   # nothing read is no confirmation either
        # and the blow's own rule must take the target (an ally nearer in the crosshair's column took a blow meant
        # for its enemy): asked before the confirmation, said once per actor in the way
        self.assertLess(step.index('blow=AW_CombatBlowTarget(p,&blow_gap,&way);'),
                        step.index('if(fight.pick!=NUM_FOR_EDICT(t) || fight.blow){'))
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
        self.assertIn('int AW_InspectTarget(int *edict,float *focal) {return AW_InspectTargetPast(edict,focal,NULL);}',
                      inspect)
        # the pass is asked only of an actor the ray meets nearer than the best so far: no cost per actor per frame
        self.assertIn('if(hit>=0 && hit<limit && !(pass && pass(e))){limit=hit;best=e;bounds=1;}', inspect)
        self.assertIn('r=pick(&best,&st,&slot,&bounds,eye,dir,&limit,NULL);', function(inspect, 'pin_target'))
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
        self.assertIn('!AW_FightArcStep(&fight.line,p->v.origin,t->v.origin,(float)host_frametime,'
                      '(fight.held&(HOLD_LEFT|HOLD_RIGHT))!=0)){', between)
        self.assertNotIn('off_target=0', step)
        self.assertNotIn('fight.off_target', fight)
        self.assertIn('if(v.off_target>AW_FIGHT_OFF_TARGET){line_end(p,t,v.off_target);stop(AW_FIGHT_OFF_TARGET_END);',
                      step)
        self.assertIn('stayed blocked %.1f s of real time, last by %s; %s; ', function(fight, 'line_end'))
        self.assertIn('the walk round it went %s last, turned back %d time%s, %.1f s of play', function(fight, 'line_end'))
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
