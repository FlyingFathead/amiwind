# SPDX-License-Identifier: GPL-3.0-only
"""Melee combat for every NPC and the Vivec Arena debug minigame (docs/COMBAT.md):
the rules (host C), the engine layer and the minigame with synthetic servers, the
builder's combat data, and the source contracts that keep the layer shared, cheap,
deterministic and wired in."""
import io
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


class LiveSheetTests(unittest.TestCase):
    """HAND-TO-HAND-NO-HIT-64: the player's fight sheet was taken at the fight's start and kept, so dbg maxstats (or a
    level, a potion) during a fight changed neither the hit chance nor the damage of the fists."""

    def test_the_fight_reads_the_live_attributes_and_skills_each_frame(self):
        combat = code('aw_combat.c')
        refresh = combat[combat.index('static void you_refresh(aw_fighter_t *o) {'):]
        refresh = refresh[:refresh.index('\n}\n')]
        for part in ('o->attributes[i]=', 'o->skills[i]=', 'o->level=', 'o->health_max=', 'o->fatigue_max='):
            self.assertIn(part, refresh)
        self.assertIn('if(!aw_character.valid || aw_combat_player_preset)return;', refresh)   # the arena keeps its fighter
        for kept in ('o->health=', 'o->fatigue=', 'o->knocked', 'aw_combat_equipment'):
            self.assertNotIn(kept, refresh)                    # the fight's own state stays
        block = combat[combat.index('    if(you_valid){\n        you_refresh(&you);'):]
        self.assertLess(block.index('you_refresh(&you);'), block.index('watch_punch(p);'))

    def test_hand_to_hand_damage_follows_the_original(self):
        # OpenMW 0.51 combat.cpp getHandToHandDamage: Hand-to-hand skill x (fMin + (fMax - fMin) x strength), fatigue
        # damage unless the victim is down or paralysed (NPCs and creatures alike), then x fHandtoHandHealthPer
        rules = code('aw_combat_rules.c')
        self.assertIn('d=a->skills[AW_SK_H2H]*(s->fMinHandToHandMult+(s->fMaxHandToHandMult-s->fMinHandToHandMult)*strength);',
                      rules)
        self.assertIn('health=v->knocked!=0 || v->paralyzed;', rules)   # paralysed too since v0.0.66 (row 4)

    def test_every_swing_of_the_player_leaves_its_line(self):
        # HAND-TO-HAND-NO-HIT-64 (2026-11-30, v0.0.70-dev7): a swing that met no one in reach printed nothing, and the
        # hit line did not say what the victim had left, so the fists' fatigue blows on a standing victim read as no
        # damage at all (the rule itself is the original's: aga_combat_rules_test.c, the Ulummusa case)
        combat = code('aw_combat.c')
        strike = combat[combat.index('static void player_strike(edict_t *p) {'):]
        strike = strike[:strike.index('\n}\n')]
        # PLAYER-MELEE-MISSES-LOW-CREATURE-73: the gap is the one the hit mode measured (melee_target)
        whiff = strike[strike.index('if(!s || s->f.dead || gap>reach){'):]
        whiff = whiff[:whiff.index('return;')]
        self.assertIn('"Combat: You -> %s: out of reach (gap %ld, reach %ld; swing %ld%%)\\n"', whiff)
        self.assertIn('else if(AW_CombatHostiles())Con_Printf("Combat: You swing at no one in reach (swing %ld%%)\\n"', whiff)
        self.assertIn('print_swing_at("You",s->f.name,attack,0,&out,&s->f);', strike)
        printer = combat[combat.index('static void print_swing_at('):]
        printer = printer[:printer.index('\n}\n')]
        self.assertIn('if(left && s->outcome>=AW_HIT_FATIGUE)', printer)
        self.assertIn('" [fatigue %ld of %ld, health %ld of %ld%s]"', printer)


class OwnStatsWiringTests(unittest.TestCase):
    """ACTOR-MECHANICS-USE-STATS-66: the fight layer uses the rules each fighter's own stats are weighed by (OpenMW
    0.53, read, not copied); the rules themselves: aga_combat_rules_test.c, the weighing in play: aga_combat_test.c."""

    def test_every_attack_pays_its_fatigue_with_the_load(self):
        # ACTOR-LOAD-NOT-COUNTED-66: combat.cpp applyFatigueLoss 532-554 (npc.cpp hit 582, weaponanimation.cpp 119): the
        # swings that reach no one and the shots charged it without the load term, the player's swing in the air the
        # base alone
        combat = code('aw_combat.c')
        self.assertNotIn('fFatigueAttackBase', combat)
        self.assertGreaterEqual(combat.count('AW_CombatAttackFatigue(&aw_combat_settings,'), 5)
        rules = code('aw_combat_rules.c')
        self.assertIn('a->fatigue-=AW_CombatAttackFatigue(s,a,strength);', rules)

    def test_every_decision_weighs_every_carried_weapon(self):
        # ACTOR-FIGHT-WEAPON-NEVER-RERATED-69: aicombataction.cpp prepareNextAction 202-229
        combat = code('aw_combat.c')
        decide = combat[combat.index('static int next_action(slot_t *s,edict_t *p,float gap) {'):]
        decide = decide[:decide.index('\n}\n')]
        self.assertIn('weapons_weigh(s,p,&weighing)', decide)
        self.assertIn('if(weighed && act==ACT_WEAPON && weapon_changes(s,&weighing))weapons_take(s,&weighing,1);', decide)
        self.assertIn('weapon_anti_flee(s,p,weighed && act==ACT_WEAPON?&weighing:NULL)', decide)

    def test_ranged_weapons_rate_beyond_the_enemys_attack_distance(self):
        # ACTOR-RANGED-RATING-MELEE-REACH-74: weaponpriority.cpp rateWeapon 55 asks getMaxAttackDistance(enemy)
        combat = code('aw_combat.c')
        weigh = combat[combat.index('static int weapons_weigh(slot_t *s,edict_t *p,weigh_t *w) {'):]
        weigh = weigh[:weigh.index('\n}\n')]
        self.assertIn('beyond=gap_to(s->e,p,&dz)>=enemy_attack_distance(s,p)*SCALE;', weigh)
        self.assertNotIn('AW_CombatReach', weigh)

    def test_a_fleeing_fighter_runs_again_by_its_pursuers_attack_distance_in_sight(self):
        # COMBAT-FLEE-RULE-PARTIAL-66: aicombat.cpp updateFleeing 393-395
        combat = code('aw_combat.c')
        self.assertIn('if(AW_CombatFleeRunsOn(enemy_attack_distance(s,p),gap/SCALE,s->sight) && sv.time<s->act_until){',
                      combat)
        self.assertNotIn('if(gap<=reach && sv.time<s->act_until){s->state_time=0;return;}', combat)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class CombatNativeTests(unittest.TestCase):
    def test_rules_hit_chance_damage_armour_block_knockdown_fatigue_and_rolls(self):
        native.NativeSourceTests().compile_run('aga_combat_rules_test.c', [SRC / 'aw_combat_rules.c'], cflags=UBSAN)

    def test_engine_layer_chase_swings_punch_bar_music_death_and_residents(self):
        for flags in (('AW_ANIM_HOST_TEST',), ('AW_ANIM_HOST_TEST', 'AW_PIT_LINK')):
            native.NativeSourceTests().compile_run(
                'aga_combat_test.c', [SRC / n for n in ('aw_combat.c', 'aw_combat_rules.c', 'aw_move_rules.c', 'aw_npcpath.c',
                                                        'mathlib.c', 'aw_anim.c', 'aw_cast_rules.c', 'aw_effects.c')],
                defines=flags, cflags=UBSAN)

    def test_actual_no_dice_readout_and_negative_sentinels(self):
        native.NativeSourceTests().compile_run(
            'aga_combat_readout_test.c', [SRC / 'aw_combat_rules.c'], cflags=UBSAN)

    def test_carried_item_tags_parse_and_pose(self):
        native.NativeSourceTests().compile_run('aga_items_test.c', [SRC / 'aw_items.c'],
                                               defines=('AW_ITEMS_HOST_TEST',), cflags=UBSAN)

    def test_arena_minigame_choice_map_spawn_title_fight_result_and_keys(self):
        native.NativeSourceTests().compile_run('aga_arena_test.c', [SRC / n for n in ('aw_arena.c', 'mathlib.c')],
                                               defines=('_GNU_SOURCE',), cflags=UBSAN)


class CombatSourceContractTests(unittest.TestCase):
    def test_no_allocation_and_no_unseeded_randomness(self):
        for name in ('aw_combat.c', 'aw_combat_rules.c', 'aw_arena.c'):
            with self.subTest(name=name):
                text = code(name)
                self.assertIsNone(re.search(r'\b(malloc|calloc|realloc|Hunk_\w+|Z_Malloc|Cache_Alloc)\s*\(', text))
                self.assertIsNone(re.search(r'\b(rand|srand|random)\s*\(', text))

    def test_one_decision_per_reaction_in_range_and_in_sight(self):
        """The action loop (v0.0.74; OpenMW 0.53 aicombat.cpp execute and attack, aicombataction.cpp prepareNextAction,
        steering.cpp smoothTurn): the behaviour is the combat fixture's (aga_combat_test.c "action loop" a to f, each
        failing on the engine before); here the wiring."""
        combat = code('aw_combat.c')

        def body(head):
            at = combat.index(head)
            return combat[at:combat.index('\n}\n', at) + 3]
        # the separate clocks are gone: the spells' once a second, the potions' and items' own, the flight's every think
        for gone in ('decide_at', 'spell_at', 'potion_at', 'potion_hold', 'potion_turn', 'SPELL_DECIDE', 'POTION_REACTION'):
            self.assertNotIn(gone, combat)
        # the reaction (aitimer.hpp: 0.25 s +- 0.1) from its own generator seeded with the encounter; the cooldowns
        # (aicombataction.hpp: a flight 3 s, a potion and an item 0.75 s); the sight every 0.5 s; 64 units; 900 a second
        for define in (r'#define THINK_REACTION \.25f', r'#define REACTION_DEVIATION \.1f', r'#define FLEE_COOLDOWN 3\.0f',
                       r'#define POTION_COOLDOWN \.75f', r'#define ITEM_COOLDOWN \.75f', r'#define SIGHT_EVERY \.5f',
                       r'#define CLOSE_GAP 64\.0f', r'#define TURN_RATE 900\.0f'):
            self.assertRegex(combat, define)
        self.assertIn('react_seed=seed;', body('static void begin_encounter(void) {'))
        # the reaction: no new decision while the ready fighter turns, then none before the cooldown ran out
        turn = body('static int action_turn(slot_t *s,edict_t *p,float gap,float dz) {')
        self.assertLess(turn.index('if(s->ready && !facing(s,p))'), turn.index('if(sv.time<s->react_at)return 0;'))
        self.assertLess(turn.index('if(sv.time<s->react_at)return 0;'), turn.index('if(sv.time<s->act_until)return 0;'))
        self.assertLess(turn.index('if(sv.time<s->act_until)return 0;'), turn.index('next_action(s,p,gap)'))
        # one weighing: potions and items, the weapon, the spells over all before them, then the flight
        act = body('static int next_action(slot_t *s,edict_t *p,float gap) {')
        order = [act.index(part) for part in ('r=AW_SpellAiRatePotion(&c,e,m,ne);', 'item=item_weigh(s,a,p,&c,&item_top)',
                                              'weapon=weighed?weighing.top:weapon_rating(s,foe_slot?&foe_slot->f:&you);',
                                              'choose_spell(s,p,top);', 'flee_weighs(s,p,anti)')]
        self.assertEqual(order, sorted(order))
        # ready: an attacking action within its range and in sight, melee too
        ready = body('static int action_ready(const slot_t *s,float gap,float dz) {')
        self.assertIn('if(!s->sight || s->act==ACT_POTION || s->act==ACT_FLEE || gap>action_range(s))return 0;', ready)
        think = body('static void think(slot_t *s,edict_t *p,float dt) {')
        self.assertLess(think.index('sight_update(s,p);'), think.index('if((react=action_turn(s,p,gap,dz))<0)return;'))
        start = think.index('if((react=action_turn(s,p,gap,dz))<0)return;')
        for action in ('start_cast(s,p)', 'item_try(s)', 'melee_swing(s);'):
            self.assertLess(start, think.index(action), action)
        self.assertIn('if(s->ready && s->act==ACT_WEAPON && !AW_COMBAT_RANGED(s->f.weapon) && react &&', think)
        # out of range it closes in to the action's range; a melee fighter that came up keeps closing to 64 units
        self.assertIn('keep=CLOSE_GAP*SCALE;closing_steps++;', think)
        self.assertIn('if(s->sight && s->act!=ACT_FLEE && action_range(s)*.9f>keep)keep=action_range(s)*.9f;', think)
        # turned at its own rate each frame, never snapped in the chase (the flight's watch keeps its face)
        self.assertEqual(think.count('face_player('), 1)
        self.assertIn('turn_frame(s,v?v->e:p,(float)host_frametime);', body('void AW_CombatPhysics(void) {'))
        # against any enemy: its spells' and items' releases at the actor it fights, whatever became of the player
        self.assertIn('if(s->target_num || !you.dead){b0=Sys_FloatTime();', body('void AW_CombatPhysics(void) {'))
        # the count of dbg combat
        self.assertIn('"Actions: weighed %lu times at the reactions', combat)

    def test_attack_delay_by_kind_and_the_attack_line(self):
        """Slice f of the action loop (v0.0.74; OpenMW 0.53 aicombat.cpp startAttackIfReady 677-699): a creature waits
        fCombatDelayCreature after an attack, a person fCombatDelayNPC; the attack line at a cast only for a spell whose
        first effect is on Target, at a shot as at a swing. The behaviour is the combat fixture's (aga_combat_test.c
        "attack delays", "action loop c", "ranged"), each failing on the engine before; here the wiring."""
        import prepare_combat
        combat = code('aw_combat.c')

        def body(head):
            at = combat.index(head)
            return combat[at:combat.index('\n}\n', at) + 3]
        # the creature's delay: its own line of combat/settings.txt, read apart from the counted settings (aw_combat.h,
        # which the CHIM world stage keys, is not touched), cleared with them, the person's delay when the image has none
        self.assertNotIn('fCombatDelayCreature', (SRC / 'aw_combat.h').read_text())
        self.assertNotIn('fCombatDelayCreature', code('aw_combat_rules.c'))
        load = body('int AW_CombatSettingsLoad(void) {')
        self.assertIn('delay_creature=-1;', load)
        self.assertLess(load.index('if(Q_sscanf(line,"fCombatDelayCreature %f",&value)==1)'),
                        load.index('if(Q_sscanf(line,"%63s %f",name,&value)==2 && AW_CombatSettingSet('))
        delay = body('static float attack_delay(slot_t *s) {')
        self.assertIn('float base=s->f.creature && delay_creature>=0?delay_creature:aw_combat_settings.fCombatDelayNPC;',
                      delay)
        self.assertIn('return d>base+.9f?base+.9f:d;', delay)
        # both ends of an attack set it (the swing's or shot's, the cast's); no other delay is set from the person's
        self.assertEqual(combat.count('s->cooldown=attack_delay(s);'), 2)
        self.assertNotIn('s->cooldown=aw_combat_settings.fCombatDelayNPC', combat)
        # the line: a cast's only on Target, a shot's at its draw
        cast = body('static int start_cast(slot_t *s,edict_t *p) {')
        self.assertIn('if(e[0].range==AW_RANGE_TARGET)voice(s->e,AW_VOICE_SWING);', cast)
        think = body('static void think(slot_t *s,edict_t *p,float dt) {')
        self.assertLess(think.index('shot_sound(s->e,s->f.weapon,0);'), think.index('voice(s->e,AW_VOICE_SWING);'))
        self.assertIn('"Attack delays: %lu after a person', combat)
        # the builder writes the line from the game setting, inside prepare (not the module's lists, which the actor
        # units' code keys reach), and none when the masters lack it
        self.assertNotIn('fCombatDelayCreature', prepare_combat.SETTINGS + prepare_combat.WEREWOLF_SETTINGS)
        prepare = (ROOT / 'tools' / 'prepare_combat.py').read_text()
        prepare = prepare[prepare.index('\ndef prepare(data_files, id1'):]
        self.assertIn("lines.append(f'fCombatDelayCreature {gmst(kinds, \"fCombatDelayCreature\"):.6g}')", prepare)
        kinds = {'GMST': {'fcombatdelaycreature': [('NAME', b'fCombatDelayCreature\0'), ('FLTV', struct.pack('<f', .1))]}}
        self.assertAlmostEqual(prepare_combat.gmst(kinds, 'fCombatDelayCreature'), .1, places=6)
        with self.assertRaises(ValueError):
            prepare_combat.gmst({'GMST': {}}, 'fCombatDelayCreature')

    def test_attack_delay_counts_down_at_ready_reactions(self):
        """COMBAT-ATTACK-DELAY-CUT-BY-THINK-74 (v0.0.74; OpenMW 0.53 aicombat.cpp 523, startAttackIfReady 662-702,
        character.cpp 3034-3040): the attack delay counts down by the reaction time at a reaction that finds the fighter
        ready to attack with its weapon out, and that reaction starts nothing; no think takes its time off it; a fight
        starts with none. The behaviour is the combat fixture's ("attack delays": the person's shortest wait between
        swings at least the shortest reaction, 0.06 s on the engine before); here the wiring."""
        combat = code('aw_combat.c')

        def body(head):
            at = combat.index(head)
            return combat[at:combat.index('\n}\n', at) + 3]
        step = body('static int delay_step(slot_t *s) {')
        self.assertIn('if(s->cooldown<=0)return 0;', step)
        self.assertIn('if(AW_AnimKitDrawing(s->e) || s->stowing)return 1;', step)
        self.assertIn('s->cooldown-=THINK_REACTION;delay_steps++;', step)
        think = body('static void think(slot_t *s,edict_t *p,float dt) {')
        self.assertNotIn('cooldown-=dt', think)
        self.assertLess(think.index('if((react=action_turn(s,p,gap,dz))<0)return;'),
                        think.index('if(react && delay_step(s))react=0;'))
        self.assertLess(think.index('if(react && delay_step(s))react=0;'), think.index('start_cast(s,p)'))
        # the strike ring of the stats gym keeps its own clock (no reactions there)
        self.assertEqual(combat.count('cooldown-=dt'), 1)
        self.assertIn('if(s->cooldown>0)s->cooldown-=dt;', body('static void ring_think(slot_t *s,edict_t *p,int ring,float dt) {'))
        self.assertIn('s->next_think=s->last_think=(float)sv.time;s->cooldown=0;', combat)
        self.assertIn('counted down at %lu reactions', combat)

    def test_can_fight_at_each_reaction(self):
        """Slice g of the action loop (v0.0.74; OpenMW 0.53 aicombataction.cpp canFight 378-455,
        aicombat.cpp attack 226-243, actors.cpp engageCombat 709-714, npc.cpp and creature.cpp onHit): at each reaction,
        fleeing or not, a fighter asks whether it can fight its target at all, in the original's order; when it cannot it
        flees from the player after a hit attempt between them, else its fight ends; and none starts on sight against a
        player hidden by magic or one it cannot fight. The behaviour is the combat fixture's ("can fight", every case of
        which goes on on the engine before); here the wiring."""
        combat = code('aw_combat.c')

        def body(head):
            at = combat.index(head)
            return combat[at:combat.index('\n}\n', at) + 3]
        can = body('static int can_fight(edict_t *e,int kinds,float reach,int sight,edict_t *t,int t_player) {')
        order = ['return CF_HIDDEN;', 'return CF_DRY;', 'if(reach*SCALE>d-halves && reach*SCALE>dz && sight)return CF_YES;',
                 'return CF_ON_WATER;', 'return CF_SWIMS;', 'return CF_ABOVE;',
                 "if(!(kinds&(MOVES_WALK|MOVES_BIPED)) || magnitude(e,AW_EFFECT_LEVITATE)>0 || swims(e))return CF_YES;",
                 'return d-dz-halves<=0?CF_OVER:CF_YES;']
        at = [can.index(line) for line in order]
        self.assertEqual(at, sorted(at))
        self.assertIn('PURE(kinds,MOVES_SWIM) && !under_water(t,WADE_HEIGHT)', can)
        self.assertIn('!AW_Interior()', can)
        check = body('static int fight_check(slot_t *s,edict_t *p) {')
        self.assertIn('s->tried_with==NUM_FOR_EDICT(p) || player_tried==NUM_FOR_EDICT(s->e)', check)
        self.assertIn('s->act=ACT_FLEE;s->act_until=(float)sv.time+FLEE_COOLDOWN;', check)
        self.assertIn('cannot_ends++;s->give_up=1;', check)
        turn = body('static int action_turn(slot_t *s,edict_t *p,float gap,float dz) {')
        self.assertLess(turn.index('react_next(s);'), turn.index('if(fight_check(s,p)<1)return -1;'))
        self.assertLess(turn.index('if(fight_check(s,p)<1)return -1;'), turn.index('if(sv.time<s->act_until)return 0;'))
        think = body('static void think(slot_t *s,edict_t *p,float dt) {')
        self.assertIn('if(sv.time>=s->react_at){react_next(s);if(fight_check(s,p)<0)return;}', think)
        self.assertIn('if(s->give_up){if(enemy==s->e)enemy=NULL;release(s);continue;}', combat)
        # the hit attempts: the player's blow, shot and harmful spell, a fighter's blow and shot at the player or an actor;
        # the bare call only: SUMMONED-CREATURES-62's hook aw_combat_hit_attempt is called at the same six places
        def calls(text):
            return len(re.findall(r'(?<![\w])hit_attempt\(%s\);' % re.escape(text), combat))
        self.assertEqual(calls('p,t'), 2)
        self.assertIn('if(harmful)hit_attempt(player(),e);', combat)
        self.assertEqual(calls('s->e,p'), 2)
        self.assertEqual(calls('s->e,v->e'), 2)
        self.assertEqual(combat.count('if(aw_combat_hit_attempt)aw_combat_hit_attempt('), 6)
        self.assertIn('if(s->e && player_tried==NUM_FOR_EDICT(s->e))player_tried=0;', body('static void release(slot_t *s) {'))
        aggro = combat[combat.index('int AW_CombatAggro('):]
        self.assertIn('if(target_hidden(p)){hidden_aggro++;return 0;}', aggro)
        self.assertIn('if(can_fight(e,kinds_of(e),attack_distance(ACT_WEAPON,sheet,0),1,p,0)!=CF_YES){cannot_aggro++;return 0;}',
                      aggro)
        self.assertIn('Can fight: asked %lu times at the reactions', combat)

    def test_a_fighters_harmful_spell_is_a_hit_attempt(self):
        """DAGOTH-UR-NO-ATTACK-NO-FOLLOW-75 (OpenMW 0.53 spelleffects.cpp 365-368 calls onHit, npc.cpp 699-712,
        creature.cpp 374-387): an actor's harmful spell that lands on the player or an actor is its hit attempt, as a
        blow's and a shot's are, so a fighter that then cannot fight the player (straight above or below it) flees and
        comes back instead of ending its fight. The landing is the host's, which knows the caster; before, it told only
        the summons' note, and Dagoth Ur, who fights with spells from his balcony, ended his fight when the player dropped
        to the bridge under it. The behaviour is the combat fixture's ("can fight", case f)."""
        combat = code('aw_combat.c')
        attempt = combat[combat.index('void AW_CombatHitAttempt(edict_t *a,edict_t *v) {'):]
        attempt = attempt[:attempt.index('\n}\n')]
        self.assertIn('a==player())return;', attempt)          # the player's own spell: AW_CombatSpellHit counts it
        self.assertIn('hit_attempt(a,v);', attempt)
        host = code('aw_mwhost.c')
        land = host[host.index('int AW_MwscriptLandFrom('):]
        land = land[:land.index('\n}\n')]
        # never on the caster itself (spelleffects.cpp 367: target != caster; SPELL-EFFECTS-57: a reflected effect)
        call = ('if(harmful && !own && caster && caster!=sv_player && !caster->free)AW_CombatHitAttempt(caster,'
                'on_player?sv_player:target);')
        self.assertIn(call, land)
        self.assertLess(land.index('if(harmful && !own)summon_hit_attempt('), land.index(call))
        self.assertLess(land.index(call), land.index('if(on_player)player_store(a);'))
        fixture = (ROOT / 'tests' / 'aga_combat_test.c').read_text(encoding='utf-8')
        self.assertIn('can fight, the player straight above after its spell reached him', fixture)

    def test_incomplete_settings_are_read_once_per_load(self):
        """COMBAT-SETTINGS-REREAD-63: an incomplete combat/settings.txt was opened again on every actor spawn (16 opens in
        one frame after an arrival); it is read once per load, the scene spawn clears the mark for the next map."""
        text = code('aw_combat.c')
        load = text[text.index('int AW_CombatSettingsLoad(void) {'):]
        load = load[:load.index('\n}\n')]
        self.assertLess(load.index('if(settings_tried)return 0;'), load.index('COM_FOpenFile("combat/settings.txt"'))
        self.assertIn('settings_tried=1;', load)
        spawn = text[text.index('void AW_CombatSceneSpawn(void) {'):]
        self.assertIn('settings_tried=0;', spawn[:spawn.index('\n}\n')])

    def test_combat_sounds_on_and_flee_on_by_default(self):
        # COMBAT-SOUNDS-RULE-OFF-58: the swing sounds as OpenMW plays them are a shipped feature, default on;
        # the flee rule is on by default since v0.0.66 (ACTOR-MECHANICS-USE-STATS-66 row 16, the original's rule as
        # OpenMW plays it; `dbg combat flee off` keeps the earlier one). Order follows the enum in aw_combat.h.
        # ENEMY-HEALTH-BAR-62: the hit contact (the original's hit cone when the crosshair misses) is on by default too.
        self.assertIn('enum {AW_RULE_FLEE,AW_RULE_SOUNDS,AW_RULE_CONTACT,AW_RULE_SPELLS,AW_RULE_COUNT};', (SRC / 'aw_combat.h').read_text())
        self.assertRegex(code('aw_combat.c'), r'static int rules\[AW_RULE_COUNT\]=\{1,1,1,1\};')
        # the werewolf case and a spell's anti-flee rating reach the decision; since MAGIC-FIGHT-FLEE-EFFECTS-NONE-72 it
        # reads the sheet with the Demoralize, Rally and Turn Undead on the fighter (fl, the sheet itself without them)
        self.assertIn('AW_CombatFleeDecisionVs(&aw_combat_ai,fl,d,were,anti)', code('aw_combat.c'))
        self.assertIn('const aw_fighter_t *fl=&s->f;', code('aw_combat.c'))
        self.assertIn('werewolf %63s %f', code('aw_combat.c'))

    def test_cannot_reach_line_carries_its_numbers(self):
        # CREATURE-HOSTILE-FLEES-67: a fighter that gives up the chase prints where (its place and the player's), the
        # gap and the height of the player's feet over its own, so a sighting in play is read by number; since v0.0.76
        # also one that gives up beyond the collision (LOST, tests/test_combat_reach.py)
        combat = code('aw_combat.c')
        lost = combat[combat.index('if((lost || s->path.mode==AW_PATH_LOST) && !way_goal(s,p,dz,1,goal)){'):]
        lost = lost[:lost.index('set_state(s,S_FLEE,G_RUN)')]
        self.assertIn('"Combat: %s cannot reach you and flees (at %ld %ld %ld, you at %ld %ld %ld; gap %ld, "', lost)
        self.assertIn('(long)gap,(long)dz', lost)

    def test_best_attack_off_by_default_in_prefs_and_migrated_once(self):
        # BEST-ATTACK-OPTION-62: off by default (the original's default, the maintainer's decision of 29 December 2026),
        # one saved value shown on Options > Prefs, and a configuration saved while it was on by default (defaults
        # level below 6) takes the default off once.
        self.assertIn('static cvar_t best_cvar={"aw_combat_best_attack","0",true};', code('aw_combat.c'))
        self.assertIn('void AW_CombatDefaultsMigrate(int level) {\n    if(level<6)Cvar_SetValue(best_cvar.name,0);\n}',
                      code('aw_combat.c'))
        menu = code('aw_menu.c')
        # PLANT-PICK-DIRECT-DEFAULT-69 beside it; the difficulty after them (COMBAT-DIFFICULTY-NOT-SCALED-69), then
        # the console stream (DEBUG-TEXT-STREAM-SWITCH-73), then the title menu's style, the last row
        # (TITLE-MENU-STYLE-SETTING-77)
        self.assertIn('ROW_LABELS,ROW_BEST,ROW_PLANTS,ROW_AUTOSAVE,\n    ROW_DIFFICULTY,ROW_STREAM,ROW_TITLE,ROW_ADDITIONAL};', menu)

    def test_the_difficulty_scales_the_players_hits(self):
        # COMBAT-DIFFICULTY-NOT-SCALED-69 (OpenMW 0.53 combat/common.lua adjustDamageForDifficulty): one saved value
        # (aw_difficulty, -100 to 100, 0 by default) the Options > Prefs row and the console both set; the factor on the
        # health damage after armour, set around the swings between the player and another only
        combat = code('aw_combat.c')
        self.assertIn('static cvar_t difficulty_cvar={"aw_difficulty","0",true};', combat)
        self.assertIn('Cvar_RegisterVariable(&difficulty_cvar);', combat)
        self.assertEqual(combat.count('difficulty_on('), 4)          # the definition and three swings
        self.assertEqual(combat.count('difficulty_off();'), 3)
        self.assertIn('difficulty_on(ae==player(),ve==player());', combat)
        rules = code('aw_combat_rules.c')
        self.assertIn('if(health && d>0 && aw_combat_difficulty!=1 && aw_combat_difficulty>0)d*=aw_combat_difficulty;',
                      rules)
        menu = code('aw_menu.c')
        self.assertIn('case ROW_DIFFICULTY:sprintf(line,"Difficulty: %ld",(long)Cvar_VariableValue("aw_difficulty"));',
                      menu)
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('\nPLAYTESTING|difficulty|aw_difficulty|', catalogue)
        self.assertIn('Cvar_SetValue("aw_combat_best_attack",Cvar_VariableValue("aw_combat_best_attack")?0:1)', menu)
        self.assertIn('aw_defaults_migrate=AW_CombatDefaultsMigrate;', code('aw_combat.c'))
        # the defaults level 2 hands a configuration to the combat options; level 4 (v0.0.70) the falling weather on;
        # level 6 (v0.0.78) best attack off again; level 8 (v0.0.79) photo mode keeps the fog
        self.assertIn('#define DEFAULTS_LEVEL 8',(SRC / 'aw_fog.c').read_text(encoding='utf-8'))

    def test_settings_names_match_the_builder(self):
        names = re.findall(r'"(\w+)"', code('aw_combat_rules.c').split('names[AW_COMBAT_SETTING_COUNT]={')[1].split('};')[0])
        import prepare_combat
        self.assertEqual(tuple(names), prepare_combat.SETTINGS)
        count = int(re.search(r'#define AW_COMBAT_SETTING_COUNT (\d+)', code('aw_combat.h')).group(1))
        self.assertEqual(count, len(names))

    def test_sidestep_keeps_the_player_on_his_footing(self):
        """COMBAT-MISS-SIDESTEP-OFF-LEDGE-75: the player's sidestep on a missed blow (the AmiWind style, which stays the
        default) ends only on walkable ground within a step down (sStepSizeDown 62, OpenMW's walkable slope), else it
        goes the other way, else none; swimming or flying no ground is asked. The behaviour is the combat fixture's
        ("sidestep on a ledge": it fails on the code before, which walked the player off a ledge); here the wiring. And
        the cannot-fight lines carry their numbers (COMBAT-ABOVE-BELOW-FLEE-SAME-FLOOR-75)."""
        combat = code('aw_combat.c')

        def body(head):
            at = combat.index(head)
            return combat[at:combat.index('\n}\n', at) + 3]
        self.assertIn('#define DODGE_DROP 15.5f', combat)
        foot = body('static int dodge_footing(edict_t *p,vec3_t end) {')
        self.assertIn('if(p->v.movetype!=MOVETYPE_WALK || p->v.waterlevel>=2)return 1;', foot)
        self.assertIn('tr=SV_Move(end,p->v.mins,p->v.maxs,down,MOVE_NOMONSTERS,p);', foot)
        self.assertIn('tr.fraction<1 && tr.plane.normal[2]>AW_OPENMW_WALKABLE_Z', foot)
        step = body('static void player_dodge_step(edict_t *p,float dt) {')
        self.assertIn('tr.fraction==1 && dodge_footing(p,end)', step)
        check = body('static int fight_check(slot_t *s,edict_t *p) {')
        self.assertEqual(check.count('cannot_numbers(s,p,reach);'), 2)
        numbers = body('static void cannot_numbers(slot_t *s,edict_t *p,float reach) {')
        self.assertIn('(long)(gap/SCALE),(long)(dz/SCALE),s->sight?"yes":"no",(long)reach', numbers)

    def test_miss_presentation_never_changes_the_resolved_swing(self):
        # docs/ROADMAP.md miss feedback: resolve once at contact, react only from
        # the chase state, no block effects for a cosmetic block, block clip on contact.
        combat = code('aw_combat.c')
        react = combat[combat.index('static void npc_react_miss'):combat.index('static void player_react_miss')]
        self.assertIn("s->state!=S_CHASE", react)
        self.assertIn('start_block(s)', react)
        self.assertNotIn('AW_CombatSwing', react)
        self.assertNotIn('shield_health', react)
        player = combat[combat.index('static void player_react_miss'):combat.index('static void player_dodge_step')]
        self.assertIn('punch_started>=0 && !punch_struck', player)
        self.assertNotIn('AW_CombatSwing', player)
        start = combat[combat.index('static void start_block'):combat.index('static void npc_react_miss')]
        self.assertIn('*block_hit', start)
        # one per strike, at the hit key: the player's, an actor's on the player, and since v0.0.63 an actor's on
        # another actor (COMBAT-ACTOR-VS-ACTOR-62), and since v0.0.66 a shot's on the player when it lands
        # (ACTOR-RANGED-COMBAT-MISSING-66, shot_hit); since v0.0.68 the three melee strikes carry the werewolf's claws
        # (AW_CombatSwingClaws, NPC-WEREWOLF-FIGHTS-ARMED-68: -1 for a fighter in its own form, tests/test_werewolf_fight.py)
        # since v0.0.70-dev7 the shot's swing is the rules' own (AW_CombatShotSwing, SHOT-UNAWARE-MELEE-CRITICAL-70: the
        # shot's multiplier on an unaware or downed victim), so no AW_CombatSwing is left in the engine layer
        self.assertEqual(combat.count('AW_CombatSwing('), 0)
        self.assertEqual(combat.count('AW_CombatSwingClaws('), 3)
        # since v0.0.70 the shot's one swing (shot_swing) serves every shot: an actor's at the player and at an actor
        # (ACTOR-SHOTS-ONLY-AT-PLAYER-69), the player's at an actor (PLAYER-RANGED-SHOT-MISSING-70)
        shot = combat[combat.index('static void shot_swing'):combat.index('static void shots_update')]
        self.assertEqual(shot.count('AW_CombatShotSwing('), 1)
        self.assertIn('victim->block_off=1', shot)
        # ACTOR-WEAPON-ALWAYS-ORDINARY-69: an actor's shot is judged by its own launcher and round (-1: shot_normal)
        self.assertIn('shot_swing(&s->f,chop,s->e,-1,&you,p,strength,&before,&out);', shot)
        self.assertIn('shot_swing(&s->f,chop,s->e,-1,&v->f,v->e,strength,&before,&out);', shot)
        self.assertIn('shot_swing(&you,chop,p,you.weapon_normal,&s->f,t,strength,&victim_before,&out);', shot)

    def test_right_mouse_button_default_bind(self):
        # COMPANION-PICK-RMB-33: the Amiga right button arrives as MOUSE3 (vid_amiga.c maps
        # IECODE_RBUTTON to K_MOUSE3, the middle button to K_MOUSE2); the default keymap and the
        # saved-config migration bind it to the context action +aw_alt, which picks in pick mode.
        video = code('vid_amiga.c')
        self.assertLess(video.index('IECODE_RBUTTON:'), video.index('Key_Event (K_MOUSE3, true)'))
        self.assertIn('bind "MOUSE3" +aw_alt', (ROOT / 'config' / 'keymaps.cfg').read_text(encoding='utf-8'))
        self.assertIn('Key_SetBinding(K_MOUSE3,"+aw_alt")', code('keys.c'))
        combat = code('aw_combat.c')
        self.assertIn('Cmd_AddCommand("+aw_alt",alt_down)', combat)
        self.assertIn('if(AW_CompanionPickAim())return;', combat)
        self.assertIn('int AW_CompanionPickAim(void)', code('aw_companion.c'))

    def test_blocking_automatic_default_and_hold_to_block_kept(self):
        # COMBAT-BLOCKING-36 / COMBAT-BLOCK-DEFAULT-62: the right button (+aw_alt) is the block button;
        # aw_combat_block 0 (the original automatic block) is the default, 1 (hold to block, an AmiWind
        # extension) is an option; the original formula decides every blow (rules: AW_CombatCanBlock
        # checks block_off, the player's readiness). The visible dodge on a miss (aw_combat_miss) stays on.
        combat = code('aw_combat.c')
        self.assertIn('static cvar_t block_cvar={"aw_combat_block","0",true};', combat)
        self.assertIn('static cvar_t miss_cvar={"aw_combat_miss","1",true};', combat)
        self.assertIn('you.block_off=(unsigned char)(block_cvar.value && !AW_CombatGuarding());', combat)
        self.assertIn('svs.clients[0].cmd.forwardmove<=0', combat)   # fBlockStillBonus: not moving forward
        self.assertIn('aw_combat_buttons=guard_buttons', combat)
        self.assertIn('v->block_off', code('aw_combat_rules.c').split('int AW_CombatCanBlock')[1].split('}')[0])
        self.assertIn('bits = aw_combat_buttons (bits);', code('cl_input.c'))
        self.assertIn('AW_CombatGuarding()', code('aw_view.c'))      # the body's block group
        # The Guard marker is drawn at the lower right, under the viewport (maintainer 2026-10-15: "underneath the
        # viewport on the lower right where it is usually"), never under the crosshair; target names remain.
        self.assertIn('aw_combat_guard_marker()', code('aw_ui.c'))
        self.assertIn('AW_UIText(vid.width-6-AW_UIWidth("Guard"),gy,"Guard",-1);', code('aw_ui.c'))
        self.assertIn('aw_combat_guard_marker=AW_CombatGuarding', combat)
        self.assertIn('blocks: you', combat)
        self.assertIn('void AW_UITargetName', code('aw_ui.c'))
        menu = code('aw_menu.c')
        self.assertIn('{"Block","+aw_alt"}', menu)
        self.assertIn('"Blocking: Hold to block":"Blocking: Automatic"', menu)
        self.assertIn('block hold/auto', (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8'))
        sys.path.insert(0, str(ROOT / 'tools'))
        import prepare_player_view
        self.assertIn(('block', 5), prepare_player_view.BODY_EXTRA)

    def test_world_loadout_uses_the_arena_sheets(self):
        combat = code('aw_combat.c')
        world = combat[combat.index('static void loadout_command'):combat.index('static void command')]
        self.assertIn('AW_CombatLoadout(name,&world_loadout,used)', world)
        self.assertIn('aw_combat_player_preset==&world_loadout', world)   # off never clears the arena's sheet
        self.assertIn('loadout NAME/off', (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8'))

    def test_shared_layer_is_wired_in(self):
        physics = code('sv_phys.c')
        self.assertLess(physics.index('AW_CompanionPhysics ()'), physics.index('AW_CombatPhysics ()'))
        scene = code('aw_scene.c')
        self.assertLess(scene.index('if(aw_combat_scene)aw_combat_scene();'), scene.index('AW_GallerySpawn(p);'))
        self.assertIn('AW_CombatInit();', code('aw_debug.c'))
        self.assertIn('aw_combat_enemy_bar(&fraction,&alpha))AW_UIEnemyBar(fraction,alpha);', code('aw_ui.c'))
        self.assertIn('y=vid.height-26-9', code('aw_ui.c'))   # just above the health bar
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_companion.c aw_combat_rules.c aw_combat.c aw_items.c aw_arena.c', makefile)
        gallery = code('aw_gallery.c')
        self.assertIn('AW_ArenaInit();', gallery)
        self.assertIn('arena_here());', gallery)               # attacks are not stripped in the arena
        # the combat layer acts on any resident, not an arena-only path
        combat = code('aw_combat.c')
        self.assertIn('GetEdictFieldValue(t,"aw_source_id")', combat)
        self.assertIn('AW_CombatActorLoad(id,&sheet)', combat)

    def test_battle_music_rule_and_death_track(self):
        music = code('aw_music.c')
        body = music[music.index('void AW_MusicCombat(int on)'):]
        body = body[:body.index('\n}')]
        for guard in ('!available', 'held', 'title_playing', 'counts[want]<1'):
            self.assertIn(guard, body)
        self.assertIn('advance(want?"combat":"combat-end")', body)
        death = music[music.index('void AW_MusicDeath(void)'):]
        # the death track is looked up once at start, never read during play (HANG-IDLE-DUSK-35)
        self.assertIn('open_track(death_id,"death")', death[:600])
        self.assertNotIn('manual_lookup', death[:600])
        self.assertIn('death_id=manual_lookup("mw_death",&group)', music[music.index('int CDAudio_Init(void)'):])
        combat = code('aw_combat.c')
        self.assertIn('AW_MusicCombat(want)', combat)
        self.assertIn('AW_MusicDeath()', combat)

    def test_commands_aliases_and_docs(self):
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        routes = {line.split('|')[1]: line.split('|')[2] for line in catalogue.splitlines()
                  if line.count('|') == 3 and not line.startswith('#')}
        for word in ('arenapit', 'battlearena', 'arenatest', 'arena'):
            self.assertEqual(routes[word], 'aw_arenapit', word)
        self.assertEqual(routes['combattest'], 'aw_combattest')
        self.assertEqual(routes['combat'], 'aw_combat_cmd')   # not the cvar aw_combat (CONSOLE-COMMAND-SHADOWED-BY-CVAR-36)
        self.assertIn('combattest gallery', catalogue)
        arena = code('aw_arena.c')
        for handler in ('aw_arenapit', 'dbgmode', 'testarena'):
            self.assertIn('Cmd_AddCommand("%s",' % handler, arena)
        self.assertIn('Cmd_AddCommand("aw_combat_cmd",', code('aw_combat.c'))
        docs = (ROOT / 'docs' / 'COMBAT.md').read_text(encoding='utf-8')
        for words in ('dbgmode arenapit', 'dbg battlearena', 'dbg arenatest', 'testarena', 'dbg arena',
                      'dbg combattest gallery', 'dbg combat readout', 'aw_combat_seed', 'fNPCHealthBarTime',
                      'battle', 'OpenMW'):
            self.assertIn(words, docs)
        changelog = (ROOT / 'docs' / 'CHANGELOG.md').read_text(encoding='utf-8')
        unreleased = changelog[changelog.index('## v0.0.33: '):]
        unreleased = unreleased[:unreleased.index('\n## ', 5)]
        self.assertIn('dbgmode arenapit', unreleased)
        self.assertIn('dbg combattest gallery', unreleased)
        shipped = set(json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')))
        for path in ('engine/aga/src/aw_combat.c', 'engine/aga/src/aw_combat_rules.c', 'engine/aga/src/aw_combat.h',
                     'engine/aga/src/aw_arena.c', 'tools/prepare_combat.py', 'config/arena_fighters.json',
                     'docs/COMBAT.md', 'tests/test_combat.py', 'tests/aga_combat_rules_test.c',
                     'tests/aga_combat_test.c', 'tests/aga_arena_test.c'):
            self.assertIn(path, shipped)

    def test_image_step_builds_the_combat_data_by_default(self):
        build = (ROOT / 'tools' / 'build_aga.py').read_text(encoding='utf-8')
        self.assertIn("combat_report=prepare_combat(args.data_files,boot/'id1',jobs=jobs)", build)
        self.assertIn("'combat_data':combat_summary(combat_data)", build)
        import build_aga
        self.assertEqual(build_aga.combat_summary(None), {'status': 'not_built'})
        summary = build_aga.combat_summary({'actors': {'count': 2}, 'sounds': {'miss': {}, 'health': {}},
                                            'fighters': {'a': {'model': 'arena/f.mdl', 'bytes': 9, 'frames': 31, 'x': 1}}})
        self.assertEqual(summary['sounds'], ['health', 'miss'])
        self.assertEqual(summary['fighters']['a'], {'model': 'arena/f.mdl', 'bytes': 9, 'frames': 31})
        ui = (ROOT / 'tools' / 'prepare_ui.py').read_text(encoding='utf-8')
        self.assertIn("atlas.paste(yellow, (48,32), yellow)", ui)

    def test_the_struck_armour_piece_wears_and_breaks(self):
        """ARMOUR-PIECE-NO-WEAR-73 (OpenMW 0.53 files/data-mw/scripts/omw/combat/local.lua applyArmor 20-51, mechanics/
        globalcontroller.lua onModifyItemCondition 25-33): the slot a blow lands on is the one its armour hit sound names,
        drawn with the sounds off too; that slot's Armor skill trains and the piece worn there loses condition through the
        inventory's hook; a shot lands on a piece the same way and plays that piece's armour hit sound (it played the
        health sound alone); a weapon or shield the sheet shows broken is put down at 0 at the store; a broken piece is
        refused with the original's line. Before it only the shield wore, and a broken weapon came back."""
        combat = code('aw_combat.c')
        sounds = combat[combat.index('static int swing_sounds('):]
        sounds = sounds[:sounds.index('\n}\n')]
        self.assertLess(sounds.index('sound_state=x;'), sounds.index('if(!sounds_on)return 0;'))
        self.assertIn('static int struck_slot(void) {return AW_CombatArmorHitSlot((int)((sound_state>>8)%100));}', combat)
        self.assertIn('n=AW_CombatSwingSounds(out,victim,by_player,x>>8,list);', sounds)   # the same roll, x>>8
        strike = combat[combat.index('static void npc_strike(slot_t *s,edict_t *p) {'):]
        strike = strike[:strike.index('\n}\n')]
        self.assertIn('player_armour_struck(&s->f,struck_slot());', strike)
        # WEREWOLF-PLAYER-NO-ATTACK-73: the swing's sounds know the attacker's form (a turned character's WolfSwing)
        self.assertLess(strike.index('mapped=swing_sounds(&out,&you,0,s->were);'), strike.index('player_armour_struck('))
        shot = combat[combat.index('static void shot_hit(slot_t *s,edict_t *p,'):]
        shot = shot[:shot.index('\n}\n')]
        for needle in ('int slot=struck_draw(),c=AW_HIT_CLASS(&you,slot);', 'if(sounds_on && c>=1 && c<=3)sound(SND_LIGHT+c-1);',
                       'player_armour_struck(&s->f,slot);'):
            self.assertIn(needle, shot)
        struck = combat[combat.index('static void player_armour_struck('):]
        struck = struck[:struck.index('\n}\n')]
        self.assertLess(struck.index('AW_LevelupUse('), struck.index('if(!c){armour_struck_empty++;return;}'))
        self.assertIn('if(attacker && attacker->creature && !attacker->weapon){armour_unarmed++;return;}', struck)
        self.assertIn('points=AW_CombatArmorWear(&aw_combat_settings,aw_combat_unarmoured,', struck)
        store = combat[combat.index('static void you_store(edict_t *p) {'):]
        self.assertIn('gear_broken_check();', store[:store.index('\n}\n')])
        inventory = code('aw_inventory.c')
        self.assertIn('aw_combat_gear_wear=AW_InventoryGearWear;', inventory)
        self.assertIn('return AW_InventorySlotWear(&aw_state,slot,item.health,points);', inventory)
        self.assertEqual(inventory.count('equip_refusal="sInventoryMessage1";return 0;'), 2)
        rules = code('aw_combat_rules.c')
        self.assertIn('if(health && d>0)aw_combat_unarmoured=d;', rules)
        self.assertLess(rules.index('if(health && d>0)aw_combat_unarmoured=d;'),
                        rules.index('d*=x>s->fCombatArmorMinMult?x:s->fCombatArmorMinMult;'))


def rec(tag, data):
    return (tag, data)


class CombatBuilderTests(unittest.TestCase):
    def test_carried_weapon_and_shield_parts(self):
        # NPC-WEAPON-MESH-33: weapon = its own model on Weapon Bone; shield = the armour's
        # Shield body part (female CNAM for women), else its ground model, on Shield Bone.
        from mwad.npc import carried_parts
        z = lambda s: s.encode() + b'\0'
        kinds = {'WEAP': {'sword': [('NAME', z('sword')), ('MODL', z('w\\sword.nif'))]},
                 'ARMO': {'shield': [('NAME', z('shield')), ('MODL', z('a\\shield_gnd.nif')), ('INDX', bytes([10])),
                                     ('BNAM', z('shield_m')), ('CNAM', z('shield_f'))],
                          'buckler': [('NAME', z('buckler')), ('MODL', z('a\\buckler_gnd.nif'))]},
                 'BODY': {'shield_m': [('MODL', z('a\\shield_m.nif'))], 'shield_f': [('MODL', z('a\\shield_f.nif'))]}}
        parts = carried_parts(kinds, {'weapon': 'Sword', 'shield': 'shield'}, female=False)
        self.assertEqual([(p['attach'], p['mesh'], p['slot']) for p in parts],
                         [('Weapon Bone', 'w\\sword.nif', 25), ('Shield Bone', 'a\\shield_m.nif', 10)])
        self.assertEqual(carried_parts(kinds, {'shield': 'shield'}, female=True)[0]['mesh'], 'a\\shield_f.nif')
        self.assertEqual(carried_parts(kinds, {'shield': 'buckler'}, female=False)[0]['mesh'], 'a\\buckler_gnd.nif')
        self.assertEqual(carried_parts(kinds, {'weapon': None, 'shield': None}, female=False), [])
        with self.assertRaises(ValueError):
            carried_parts(kinds, {'weapon': 'nothing'}, female=False)
        bake = (ROOT / 'tools' / 'prepare_combat.py').read_text(encoding='utf-8')
        self.assertIn("appearance = outfit(kinds, identifier, carried=carried)", bake)   # the rules' own pick
        self.assertIn("b'rootcollisionnode'", (ROOT / 'tools' / 'npc_geometry.py').read_text(encoding='utf-8'))

    def test_item_tags_angles_and_file(self):
        # tools/npc_items.py: Quake angles round trip (AngleVectors convention), tag rows from a
        # bone pose (scaled like the vertices), the tag file the engine parses (aw_items.c).
        import numpy as np
        import npc_items
        for angles in ((0, 0, 0), (10, 20, 30), (-45, 170, -60), (80, -90, 5)):
            back = npc_items.quake_angles(npc_items.angle_matrix(*angles))
            np.testing.assert_allclose(back, angles, atol=1e-6)

        class Pose:
            N = None
            def pose(self, t):
                def bone(name):
                    m = np.eye(4)
                    m[:3, :3] = npc_items.angle_matrix(0, 90, 0)
                    m[3, :3] = (4.0 * (t + 1), 8.0, 12.0)
                    return m
                return bone
        rows = npc_items.bone_tags(Pose(), [0, 1], {'weight': 1.0, 'height': 2.0}, {'weapon': True})
        np.testing.assert_allclose(rows[0][:6], [1.0, 2.0, 6.0, 0.0, 90.0, 0.0], atol=1e-6)
        np.testing.assert_allclose(rows[1][:3], [2.0, 2.0, 6.0], atol=1e-6)
        self.assertEqual(rows[0][6:], [0.0] * 6)                       # no shield
        text = npc_items.tag_text(rows, {'weapon': 'items/w0123456789ab.mdl'})
        self.assertTrue(text.startswith('AWTG1 2\nweapon items/w0123456789ab.mdl\nshield -\n'))
        self.assertEqual(len(text.splitlines()), 5)
        self.assertEqual(npc_items.item_stem('weapon', 'W\\Mace.nif'), npc_items.item_stem('weapon', 'w\\mace.nif'))
        area = (ROOT / 'tools' / 'prepare_area.py').read_text(encoding='utf-8')
        town = (ROOT / 'tools' / 'import_town.py').read_text(encoding='utf-8')
        # one tag row per frame of the model beside it: the standing model's and the mover's (ANIMKIT-ITEM-TAG-FRAMES-35)
        self.assertIn('npc_items.resident_items(assets,palette,appearance,kit or skeleton,item_times)', area)
        self.assertIn('npc_items.resident_items(assets,palette,appearance,kit,item_times,mover_item_times)', area)
        # the room stages publish into each resident's unit folder, installed into the scene (resident-bake units)
        self.assertIn('npc_items.publish(folder', area)
        self.assertIn('npc_items.publish(scene', town)
        for source in (area, town):
            self.assertIn('npc_items.attach_items(kinds', source)
        combat = code('aw_combat.c')
        self.assertIn('AW_ItemsShow(e,s->item)', combat)
        self.assertIn('AW_ItemsUpdate(s->e,s->item)', combat)
        self.assertIn('AW_ItemsPrep(G_EDICT(OFS_PARM0))', code('pr_cmds.c'))

    def test_actor_file_index_reaches_every_row(self):
        import prepare_combat
        rows = sorted(['1st guard\tA\t1', 'a guard\tB\t1', 'ab\tC\t1', 'mevil molor\tD\t9', 'zz top\tE\t2'])
        text = prepare_combat.actor_file(rows)
        lines = text.split('\n')
        self.assertEqual(lines[0], 'AWCA1 5')
        offsets = [int(v) for v in lines[1].split()[1:]]
        self.assertEqual(len(offsets), 27)
        self.assertEqual(len(lines[1]), 1 + 27 * 9)
        data = text.encode('ascii')[len(lines[0]) + len(lines[1]) + 2:]
        for row in rows:
            identifier = row.split('\t')[0]
            start = offsets[prepare_combat.bucket(identifier)]
            found = None
            for line in data[start:].decode('ascii').split('\n'):
                key = line.split('\t')[0]
                if key > identifier:
                    break
                if key == identifier:
                    found = line
                    break
            self.assertEqual(found, row)
        # an empty letter reads nothing: it points at the next letter's rows
        self.assertEqual(offsets[1], offsets[12])           # b..l empty -> m
        self.assertEqual(prepare_combat.actor_file([]).split('\n')[0], 'AWCA1 0')

    def test_autocalculated_sheet_follows_the_original_rules(self):
        import prepare_combat
        race = struct.pack('<14i', 4, 10, -1, 0, -1, 0, -1, 0, -1, 0, -1, 0, -1, 0)
        race += b''.join(struct.pack('<2i', 40, 30) for _ in range(8)) + struct.pack('<4fI', 1, 1, 1, 1, 0)
        cls = struct.pack('<3i', 0, 5, 0) + b''.join(struct.pack('<2i', a, b) for a, b in
                                                     ((1, 4), (2, 5), (3, 6), (7, 8), (9, 10))) + struct.pack('<2i', 1, 0)
        kinds = {'RACE': {'test': [rec('RADT', race)]}, 'CLAS': {'warrior': [rec('CLDT', cls)]},
                 'SKIL': {i: [rec('SKDT', struct.pack('<2i4f', i % 8, i % 3, 0, 0, 0, 0))] for i in range(27)}}
        npc = [rec('FLAG', struct.pack('<I', 0)), rec('RNAM', b'Test\0'), rec('CNAM', b'Warrior\0')]
        attributes, skills, health = prepare_combat.autocalc(kinds, npc, 1)
        self.assertEqual(attributes, [50, 40, 40, 40, 40, 50, 40, 40])
        self.assertEqual(health, 50)
        self.assertEqual((skills[4], skills[1], skills[0]), (40, 15, 10))
        attributes, skills, health = prepare_combat.autocalc(kinds, npc, 5)
        self.assertEqual((attributes[0], attributes[5]), (56, 56))   # 50 + 4 x 1.6 and 50 + 4 x 1.4, halves to even
        self.assertEqual(health, 80)                                 # 56 + (3 + 2 combat + 1 endurance) x 4
        self.assertEqual((skills[4], skills[0]), (44, 12))
        self.assertEqual(prepare_combat.round_even(2.5), 2.0)
        self.assertEqual(prepare_combat.round_even(3.5), 4.0)

    def test_arena_player_preset_sheet(self):
        import prepare_combat
        race = struct.pack('<14i', 26, 10, -1, 0, -1, 0, -1, 0, -1, 0, -1, 0, -1, 0)
        race += b''.join(struct.pack('<2i', 40, 30) for _ in range(8)) + struct.pack('<4fI', 1, 1, 1, 1, 0)
        cls = struct.pack('<3i', 0, 5, 0) + b''.join(struct.pack('<2i', a, b) for a, b in
                                                     ((1, 26), (2, 5), (3, 6), (7, 8), (9, 10))) + struct.pack('<2i', 1, 0)
        helm = struct.pack('<ifiiii', 0, 3.0, 10, 100, 0, 10)
        shield = struct.pack('<ifiiii', 8, 3.0, 10, 100, 0, 10)
        kinds = {'RACE': {'nord': [rec('RADT', race)]}, 'CLAS': {'monk': [rec('CLDT', cls)]},
                 'SKIL': {i: [rec('SKDT', struct.pack('<2i4f', i % 8, i % 3, 0, 0, 0, 0))] for i in range(27)},
                 'ARMO': {'helm': [rec('AODT', helm)], 'shield': [rec('AODT', shield)]}}
        settings = {'fUnarmoredBase1': .1, 'fUnarmoredBase2': .065, 'iBaseArmorSkill': 30, 'fLightMaxMod': .6,
                    'fMedMaxMod': .9, 'iHelmWeight': 5, 'iShieldWeight': 9, 'fNPCbaseMagickaMult': 2}
        for name in ('iCuirassWeight', 'iPauldronWeight', 'iGreavesWeight', 'iBootsWeight', 'iGauntletWeight'):
            settings[name] = 10
        sword = struct.pack('<fihhffh6Bi', 20.0, 50, 1, 900, 1.35, 1.0, 0, 2, 14, 1, 20, 4, 18, 0)
        claymore = struct.pack('<fihhffh6Bi', 30.0, 90, 2, 2100, 1.0, 1.0, 0, 1, 27, 1, 23, 1, 16, 0)
        kinds['WEAP'] = {'sword': [rec('WPDT', sword)], 'claymore': [rec('WPDT', claymore)]}
        preset = {'name': 'Tester', 'race': 'Nord', 'class': 'Monk', 'level': 1, 'skills': {'Block': 77},
                  'attributes': {'agility': 61}, 'loadout': 'fists',
                  'loadouts': {'fists': {'weapon': None, 'armor': ['helm']},
                               'sword_shield': {'weapon': 'sword', 'armor': ['helm', 'shield']}}}
        row, report = prepare_combat.player_sheet(kinds, settings, preset)
        fields = row.split('\t')
        self.assertEqual(fields[:3], ['loadout:fists', 'Tester', '1'])
        skills = [int(v) for v in fields[4].split()]
        self.assertEqual(skills[0], 77)                                  # override
        self.assertEqual(skills[26], 25 + 5 + 10 + 0)                     # major + base + race bonus
        self.assertEqual([int(v) for v in fields[3].split()][3], 61)
        self.assertEqual(fields[7], '0 26 0 0 0 0 0 0 0 0 0')              # fists
        self.assertEqual(fields[10], '0 0 0')
        self.assertGreater(report['armor_rating'], 0)
        row, report = prepare_combat.player_sheet(kinds, settings, preset, 'sword_shield')
        fields = row.split('\t')
        self.assertEqual(fields[7].split()[:8], ['2', '5', '2', '14', '1', '20', '4', '18'])   # long blade one-handed
        self.assertEqual(fields[8].split()[1], '1')                       # shield carried
        self.assertEqual(fields[10], '900 100 0')                         # conditions; 3 kg shield of a 9 kg class: light
        text, reports = prepare_combat.player_file(kinds, settings, preset)
        self.assertTrue(text.startswith('AWAP2\ndefault fists\nloadout:fists\t'))
        self.assertEqual(sorted(reports), ['fists', 'sword_shield'])
        for bad in ({**preset, 'loadouts': {'x': {'weapon': None, 'armor': ['shield']}}, 'loadout': 'x'},      # fists + shield
                    {**preset, 'loadouts': {'x': {'weapon': 'claymore', 'armor': ['shield']}}, 'loadout': 'x'},  # two-handed + shield
                    {**preset, 'loadout': 'nothing'}, {**preset, 'race': 'nobody'}, {**preset, 'level': 0}):
            with self.assertRaises(ValueError):
                prepare_combat.player_sheet(kinds, settings, bad)
        config = json.loads((ROOT / 'config' / 'arena_player.json').read_text(encoding='utf-8'))
        self.assertEqual((config['race'], config['class']), ('nord', 'monk'))

    def test_combat_playground_casts_and_ai_settings(self):
        import prepare_combat
        kinds = {'NPC_': {'ken': [], 'delvam andarys': [], 'agrob gra-bogharz': [], 'depusanis denian': []}}
        config = json.loads((ROOT / 'config' / 'arena_fighters.json').read_text(encoding='utf-8'))
        text, report = prepare_combat.casts_file(kinds, config['playground_casts'])
        self.assertEqual(text, 'AWAC1\naggro\tdelvam andarys, agrob gra-bogharz, depusanis denian, ken\n')
        self.assertEqual(report['aggro'][-1], 'ken')
        with self.assertRaisesRegex(ValueError, 'not an NPC record: fargoth'):
            prepare_combat.casts_file(kinds, {'aggro': [{'id': 'fargoth'}]})
        with self.assertRaisesRegex(ValueError, '1 to 4'):
            prepare_combat.casts_file(kinds, {'group': [{'id': 'ken'}] * 5})
        with self.assertRaisesRegex(ValueError, 'unknown mode'):
            prepare_combat.casts_file(kinds, {'duel': [{'id': 'ken'}]})
        self.assertEqual(prepare_combat.casts_file(kinds, {}), ('AWAC1\n', {}))
        # the engine's ai settings are the builder's, in the same order (aw_combat.h aw_combat_ai_t)
        names = re.findall(r'"(\w+)"', code('aw_combat_rules.c').split('ai_names[AW_COMBAT_AI_COUNT]={')[1].split('};')[0])
        self.assertEqual(tuple(names), prepare_combat.AI_SETTINGS)
        count = int(re.search(r'#define AW_COMBAT_AI_COUNT (\d+)', code('aw_combat.h')).group(1))
        self.assertEqual(count, len(prepare_combat.AI_SETTINGS))
        # the Flee and sounds rules are plain switches (no console variables: the resident registry budget); Flee
        # on since v0.0.66, sounds on since v0.0.58 (COMBAT-SOUNDS-RULE-OFF-58, test_combat_sounds_on_and_flee_on)
        self.assertIn('static int rules[AW_RULE_COUNT]={1,1,1,1};', code('aw_combat.c'))   # + spells on (v0.0.66)   # + hit contact on (v0.0.63)
        # the werewolf flee settings come from the expansions' masters, as their own optional lines
        # (and since v0.0.71 the rest the engine reads: the attack on sight, the reach, the change's health and bounty,
        # WEREWOLF-FORM-NO-REACTION-71)
        self.assertEqual(prepare_combat.WEREWOLF_SETTINGS, ('iWereWolfLevelToAttack', 'iWereWolfFleeMod', 'iWerewolfFightMod',
                                                            'fCombatDistanceWerewolfMod', 'fWereWolfHealth', 'iWereWolfBounty'))
        self.assertNotIn('aw_combat_flee', code('aw_combat.c'))

    def test_sound_generators_follow_openmw(self):
        # mwclass/creature.cpp getSoundIdFromSndGen: own generators, else the first other creature with the same model,
        # else the generic ones (no creature named); a random one of a type's sounds (the engine picks)
        import prepare_combat

        def sndg(name, kind, creature, sound):
            return [rec('NAME', name.encode() + b'\0'), rec('DATA', struct.pack('<i', kind)),
                    rec('CNAM', creature.encode() + b'\0'), rec('SNAM', sound.encode() + b'\0')]
        kinds = {'SNDG': {'d4': sndg('d4', 4, 'Daedroth', 'daedroth moan'), 'd5': sndg('d5', 5, 'daedroth', 'daedroth roar'),
                          'd5b': sndg('d5b', 5, 'daedroth', 'daedroth roar 2'),
                          'g0': sndg('g0', 0, '', 'FootBareLeft'), 'g5': sndg('g5', 5, '', 'Default Roar'),
                          'bad': sndg('bad', 9, '', 'nothing')},
                 'CREA': {'daedroth': [rec('MODL', b'r\\Daedroth.NIF\0')], 'daedroth_summon': [rec('MODL', b'r\\daedroth.nif\0')],
                          'mudcrab': [rec('MODL', b'r\\crab.nif\0')]}}
        table = prepare_combat.sound_generators(kinds)
        self.assertEqual(table['daedroth'][4], ['daedroth moan'])
        self.assertEqual(table['daedroth'][5], ['daedroth roar', 'daedroth roar 2'])
        self.assertEqual(table['daedroth'][0], ['footbareleft'])                 # generic left foot
        self.assertEqual(table['daedroth_summon'][5], ['daedroth roar', 'daedroth roar 2'])   # the same model's
        self.assertEqual(table['mudcrab'][5], ['default roar'])
        self.assertEqual(table['mudcrab'][6], [])                                # no scream at all
        text, names = prepare_combat.generators_file(table)
        self.assertEqual(text.split('\n')[0], 'AWSG1 3')
        self.assertIn('daedroth\tfootbareleft\t-\t-\t-\tdaedrothmoan\tdaedrothroar,daedrothroar2\t-\t-', text.split('\n'))
        self.assertEqual(names['daedrothroar2'], 'daedroth roar 2')
        self.assertEqual(len(prepare_combat.SNDG_TYPES), 8)
        # the engine's playground reads the same eight types
        self.assertIn('#define GENERATORS 8', code('aw_arena.c'))

    def test_hit_armour_classes_and_swing_sound_keys(self):
        # sheet field 12: the armour class of each slot a blow can land on (local.lua pickRandomArmor order)
        import prepare_combat
        kinds = {'ARMO': {'boots': [rec('AODT', struct.pack('<ifiiii', 5, 30.0, 10, 100, 0, 10))],
                          'cuirass': [rec('AODT', struct.pack('<ifiiii', 1, 10.0, 10, 100, 0, 10))]}}
        settings = {'fLightMaxMod': .6, 'fMedMaxMod': .9, 'iBootsWeight': 20, 'iCuirassWeight': 30}
        armor = {'boots': ('boots', 5), 'cuirass': ('cuirass', 1)}
        self.assertEqual(prepare_combat.hit_field(kinds, armor, settings), 'l--h-----')
        self.assertEqual(prepare_combat.HIT_SLOTS[0], 'cuirass')
        self.assertEqual(prepare_combat.HIT_SLOTS[-1], 'shield')
        # the engine's keys are the builder's, in the same order (aw_combat.h AW_SND_*)
        keys = re.findall(r'"(\w+)"', code('aw_combat.c').split('sound_key[AW_SND_COUNT]={')[1].split('};')[0])
        self.assertEqual(tuple(keys), tuple(k for k, _ in prepare_combat.SOUNDS))
        self.assertEqual(dict(prepare_combat.SOUNDS)['swish'], 'Weapon Swish')

    def test_worn_armour_slots_match_the_engine(self):
        # every armour type is equippable in its own slot, the builder's table and the engine's the same
        # (OpenMW mwclass/armor.cpp getEquipmentSlots; aw_inventory.c AW_InventoryArmourSlot)
        import prepare_inventory
        names = re.search(r'slot\[11\]=\{([^}]*)\}', code('aw_inventory.c')).group(1)
        enum = re.search(r'enum \{(AW_SLOT_HELMET[^}]*)\}', code('aw_inventory.h')).group(1)
        index = {n.strip(): i for i, n in enumerate(enum.split(','))}
        engine = [index[n.strip()] for n in names.split(',')]
        self.assertEqual(engine, [prepare_inventory.ARMOUR_SLOTS[t] for t in range(11)])
        inventory = code('aw_inventory.c')
        self.assertIn('aw_inventory_hand_item=AW_InventoryEquippedItem;', inventory)
        self.assertIn('int AW_InventoryEquippedWeaponType(void)', inventory)

    def test_sounds_become_11025_hz_8_bit_mono(self):
        import prepare_combat
        source = io.BytesIO()
        with wave.open(source, 'wb') as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(22050)
            w.writeframes(struct.pack('<%dh' % 2000, *([1000, -1000] * 1000)))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'x.wav'
            seconds = prepare_combat.convert_wav(source.getvalue(), out)
            with wave.open(str(out)) as w:
                self.assertEqual((w.getnchannels(), w.getsampwidth(), w.getframerate()), (1, 1, 11025))
                self.assertEqual(w.getnframes(), 500)
            self.assertAlmostEqual(seconds, 500 / 11025, places=4)

    def test_fighter_frames_fit_the_alias_limit_and_hold_the_hit_key(self):
        import prepare_combat
        from npc_geometry import alias_frame_bytes, ALIAS_FRAME_BYTES
        self.assertLessEqual(alias_frame_bytes(sum(n for _, n in prepare_combat.FRAME_GROUPS), 1999), ALIAS_FRAME_BYTES)

        class Fake:
            events = {'idle: start': 0, 'idle: stop': 2, 'runforward1h: loop start': 10, 'runforward1h: loop stop': 11,
                      'weapononehand: chop start': 20, 'weapononehand: chop large follow stop': 21,
                      'weapononehand: chop hit': 20.8, 'hit1: start': 30, 'hit1: stop': 31,
                      'knockdown: start': 40, 'knockdown: stop': 42, 'death1: start': 50, 'death1: stop': 51}

            def idle_times(self, count):
                import numpy as np
                return np.linspace(0, 2, count, endpoint=False), 2 / count
        groups, hit = prepare_combat.frame_times(Fake(), 'weapononehand')
        self.assertAlmostEqual(hit, .8)
        counts = dict(prepare_combat.FRAME_GROUPS)
        for name, count in counts.items():
            self.assertEqual(len(groups[name][0]), count, name)
        self.assertEqual(groups['death'][0][-1], 51)          # the last frame is the death pose
        self.assertEqual(groups['run'][0][0], 10)
        config = json.loads((ROOT / 'config' / 'arena_fighters.json').read_text(encoding='utf-8'))
        self.assertEqual(config['fighters'][0]['id'], 'mevil molor')   # the default opponent


class HitOnMeWiring(unittest.TestCase):
    """MWSCRIPT-INVENTORY-HITONME-62: a landed weapon blow keeps the weapon per victim (OpenMW Creature/Npc::onHit,
    setLastHitObject), at both landing points beside the strike enchantment, and HitOnMe reads and clears it."""

    def test_both_landing_points_call_the_hook_and_the_host_reads_it(self):
        combat = code('aw_combat.c')
        self.assertIn('aw_combat_weapon_hit(p,t);', combat)
        self.assertIn('aw_combat_weapon_hit(s->e,p);', combat)
        self.assertLess(combat.index('aw_combat_strike_enchant(p,t);'), combat.index('aw_combat_weapon_hit(p,t);'))
        host = code('aw_mwhost.c')
        self.assertIn('aw_combat_weapon_hit=weapon_hit;', host)
        self.assertIn('if(function==AWF_HITONME)', host)
        self.assertIn('AW_CombatLastHitTake(ref,id_hash(weapon))', host)
        imports = host[host.index('static void actors_import('):]
        self.assertIn('AW_CombatLastHitReset();', imports[:imports.index('\n}\n')])   # New Game and a save load

    def test_hitonme_compiles_to_a_host_read_asked_every_frame(self):
        from mwscript.functions import FUNCTION_NUMBERS, HOST
        self.assertIn('hitonme', HOST)
        header = (SRC / 'aw_mwcode.h').read_text(encoding='utf-8')
        self.assertIn('#define AWF_HITONME %d' % FUNCTION_NUMBERS['hitonme'], header)
        codegen = (ROOT / 'tools' / 'mwscript' / 'codegen.py').read_text(encoding='utf-8')
        self.assertRegex(codegen, r"'hassoulgem', 'hitonme'[^)]*\) or")   # in the every-frame (volatile) list


if __name__ == '__main__':
    unittest.main()
