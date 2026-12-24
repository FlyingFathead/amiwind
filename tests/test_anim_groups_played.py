# SPDX-License-Identifier: GPL-3.0-only
"""Every person's, woman's, dancer's and turned NPC's animation groups played in third person by the game's own
callers (ACTOR-ANIM-GROUPS-NEVER-PLAYED-76, home TODO ANIM-ALL-CHARACTERS-57; docs/ANIMKIT.md "The game's own callers").

One class a step, each failing on the engine and tools of v0.0.76-dev2 (c4fc599d6b):

(a) The wander idles. A resident's Wander package plays idle2 to idle9 by its record's chances (aw_ambient.c choose
    and play_idle; OpenMW 0.53 aiwander.cpp getRandomIdle, playIdle and checkIdle 719-768, read, not copied): a
    person's own table, a woman's and a dancer's own variants first. A turned NPC is drawn at its picks on the
    werewolf's table, where the send stood it on the werewolf's idle whatever the package played, so the werewolf's
    idle2 to idle9 never showed; it now plays the werewolf's own idleN once (aw_animkit.c AW_AnimPickWereIdle), and
    its idle ends when that group plays no more (AW_AnimPickWereIdlePlaying, checkIdle). The mode report
    (tools/anim_modes.py) no longer lists the wander idles of the NPC kinds as not played; the player, who has no
    Wander package, still stands with idle.
(b) Sneaking by a script. ForceSneak and ClearForceSneak on an NPC kept only a flag the detection read, so the
    actor walked upright (MWSCRIPT-FORCED-STANCE-ACTORS-68). The send now sneaks it (OpenMW creaturestats.cpp
    getStance: the sneak stance is the sneak flag or Flag_ForceSneak; character.cpp: never in water): the sneak
    gaits and idlesneak by its motion and drawn weapon (tests/aga_animpick_test.c holds those rules), and its walk is
    the sneak's (npc.cpp getWalkSpeed: times fSneakSpeedMultiplier; a creature's keeps its speed).
(c) The spell stance. An NPC cast its spells from its weapon's stance: the cast group played over it and nothing
    readied, held or lowered the spell. Now, as OpenMW's Spell draw state (aicombataction.cpp ActionSpell::prepare,
    ActionEnchantedItem::prepare; character.cpp updateWeaponState and readyToStartAttack), a fighter whose action is a
    spell or a magic item puts its weapon away and readies the spell (spellcast equip), stands in idlespell, turns
    with spellturnleft and spellturnright, walks with idlespell on its torso, casts by the first effect's range, and
    lowers the spell (spellcast unequip) before it draws its weapon again; no cast or blow starts before the stance
    is up (the combat fixture's "stance wait"), the weapon is out of its hand meanwhile and the shield stays.
(d) Jumping. The original's walk side-steps at an obstacle and never jumps, its fight never jumps, and an NPC jumps
    only under a script's ForceJump or ForceMoveJump, which no script of the masters uses: written down in the mode
    report and docs/ANIMKIT.md, not played.
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import anim_coverage  # noqa: E402
import anim_modes  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'


def code(name):
    return (SRC / name).read_text(encoding='utf-8', errors='replace')


def body(text, head):
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def comments_out(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


class WanderIdles(unittest.TestCase):
    """(a) idle2 to idle9 by the record's chances, a turned NPC's on the werewolf's table."""

    def test_the_package_rolls_each_idle_by_the_chances_as_one_ends(self):
        amb = comments_out(code('aw_ambient.c'))
        choose = body(amb, 'static void choose(slot_t *s) {')
        self.assertIn('int idle=AW_AmbientPickIdle(s->cdf,roll16()),played;', choose)     # getRandomIdle, one draw
        self.assertIn('if((played=play_idle(s,idle))>0){s->state=S_IDLE;st.idles++;return;}', choose)
        # a turned NPC not yet on the werewolf's table chooses again; it is no bad idle (mBadIdles is for good)
        self.assertLess(choose.index('if(played<0)return;'), choose.index('s->bad|=(unsigned char)(1<<(idle-2));'))
        think = amb[amb.index('    case S_IDLE:'):amb.index('    case S_WALK:')]
        self.assertIn('if(idle_over(s)){', think)
        self.assertIn('s->state=S_CHOOSE;', think[:think.index('else if(sv.time>=s->check_at){')])

    def test_a_turned_npc_plays_the_werewolf_s_own_idle(self):
        amb = comments_out(code('aw_ambient.c'))
        play = body(amb, 'static int play_idle(slot_t *s,int idle) {')
        were = play.index('if(AW_MwscriptWerewolfNpc(s->e)){')
        # asked before its own table is looked at: its body is the werewolf's (a baked actor's too)
        self.assertLess(were, play.index('if(!t)return 0;'))
        self.assertIn('float secs=AW_AnimPickWereIdle(s->e,name);', play)
        self.assertIn('if(secs<0){st.were_idle_waits++;return -1;}', play)
        self.assertIn('if(!(secs>0))return 0;', play)                                    # a bad idle
        self.assertIn('s->were_idle=1;s->idle_secs=secs;', play)
        self.assertLess(play.index('s->were_idle=0;'), were)                             # a person: its own frames
        over = body(amb, 'static int idle_over(slot_t *s) {')
        self.assertIn('if(s->were_idle)return s->t>=s->idle_secs+1 || !AW_AnimPickWereIdlePlaying(s->e);', over)
        self.assertIn('s->e->v.frame=(float)(s->skel_first+(int)(s->t*s->skel_rate));', over)
        kit = comments_out(code('aw_animkit.c'))
        idle = body(kit, 'float AW_AnimPickWereIdle(edict_t *e,const char *group) {')
        # only once the send picked it on the werewolf's table (src -1), never its own body's
        self.assertIn('if(!p || !(t=p->table) || p->src!=-1 || !(t->rate>0) || !AW_MwscriptWerewolfNpc(e))return -1;', idle)
        self.assertIn('AW_SkelGroup(t,group))<0 || !AW_AnimPickScripted(e,group,0))return 0;', idle)   # once
        self.assertIn('p->rule=were_idle_rule;', idle)
        self.assertIn('return (float)(gg.last-gg.first+1)/t->rate/', idle)
        playing = body(kit, 'int AW_AnimPickWereIdlePlaying(edict_t *e) {')
        self.assertIn('return p && p->over_from>=0 && p->rule==were_idle_rule;', playing)
        # the scripted group's table is the werewolf's for a turned NPC (NPC-WEREWOLF-NO-MODEL-66)
        self.assertIn('pick_table(e)', body(kit, 'int AW_AnimPickScripted(edict_t *e,const char *group,int count) {'))
        # counted where the console shows the picks and the packages
        self.assertIn("Wander idles of turned NPCs on the werewolf's table: %lu.", kit)
        self.assertIn("turned NPCs: %lu idles on the werewolf's table, %lu chosen again before its first send", amb)

    def test_the_mode_report_counts_the_wander_idles_played(self):
        for n in range(2, 10):
            group = 'idle%d' % n
            self.assertEqual(anim_coverage.pending_for(group), '', group)
            for kind in ('npc', 'npc_beast', 'npc_female', 'npc_own', 'werewolf_3p'):
                self.assertEqual(anim_modes.driven(kind, group), '', (kind, group))
            # the player has no Wander package: the original's player stands with idle
            self.assertTrue(anim_modes.driven('player_3p', group))
        self.assertTrue(anim_coverage.pending_for('inventoryhandtohand'))                # still the player's only


class ScriptSneak(unittest.TestCase):
    """(b) ForceSneak / ClearForceSneak on an NPC: the sneak gaits and idlesneak, the sneak's walk."""

    def test_the_send_sneaks_an_npc_a_script_forced(self):
        kit = comments_out(code('aw_animkit.c'))
        drive = body(kit, 'static void drive(picker_t *p,edict_t *e,const aw_skel_table_t *t,const aw_anim_t *a,int g,'
                          'int storm,int were) {')
        self.assertIn('s.sneak=(unsigned char)(p->sneak || (!s.swim && AW_MwscriptForcedSneak(e)));', drive)
        self.assertLess(drive.index('s.swim=g==AW_ANIM_SWIM || g==AW_ANIM_SWIMIDLE;'), drive.index('s.sneak=(unsigned char)'))
        self.assertNotIn('s.sneak=p->sneak;', drive)                    # the console's flag alone, before
        # the state the pick reads (AW_AnimPick: sneak gaits by motion and stance, idlesneak, no turning while sneaking)
        self.assertLess(drive.index('s.sneak=(unsigned char)'), drive.index('AW_AnimPick(&s,has_of(p,e),(void *)t,&o)'))
        self.assertIn('int AW_MwscriptForcedSneak(struct edict_s *e);', kit)
        self.assertIn("a script's ForceSneak", code('aw_animkit.c'))          # dbg animkit pick says so

    def test_the_script_host_answers_for_its_forced_list_in_one_test_when_empty(self):
        host = comments_out(code('aw_mwhost.c'))
        self.assertIn('int AW_MwscriptForcedSneak(struct edict_s *e){return forced_sneak_n>0 && '
                      'forced_find(ref_of_edict(e))>=0;}', host)
        # the count follows every change of the list: the script's call both ways, a load, a new game
        case = host[host.index('case AWF_FORCESNEAK:case AWF_CLEARFORCESNEAK:case AWF_GETFORCESNEAK:{'):
                    host.index('case AWF_FORCERUN:case AWF_CLEARFORCERUN:case AWF_GETFORCERUN:{')]
        self.assertIn('forced_sneak[i]=ref;forced_sneak_count();', case)
        self.assertIn('forced_sneak[i]=0;forced_sneak_count();', case)
        load = body(host, 'static int forced_import(const unsigned char *p,int bytes){')
        self.assertLess(load.index('AW_ForcedUnpack('), load.index('forced_sneak_count();'))
        self.assertIn('memset(forced_sneak,0,sizeof(forced_sneak));aw_move_force_sneak=0;forced_sneak_n=0;',
                      body(host, 'static void forced_reset(void){'))
        self.assertIn('t->sneaking=forced_find(ref)>=0;', host)            # the detection reads it as before

    def test_a_sneaking_npc_walks_at_the_sneak_speed(self):
        amb = comments_out(code('aw_ambient.c'))
        walk = body(amb, 'static float walk_speed(slot_t *s) {')
        self.assertIn('in.sneaking=!(s->flags&AW_AMBIENT_CREATURE) && AW_MwscriptForcedSneak(s->e);', walk)
        self.assertLess(walk.index('in.sneaking='), walk.index('return AW_MoveWalkSpeed(&move_defaults,&in)'))
        self.assertIn('if(in->sneaking)walk*=s->fSneakSpeedMultiplier;',
                      body(code('aw_move_rules.c'), 'float AW_MoveWalkSpeed(const aw_move_settings_t *s,const aw_move_inputs_t *in) {'))

    def test_the_functions_page_counts_force_sneak_in_full(self):
        import json
        rows = json.loads((ROOT / 'config' / 'mwscript-effects.json').read_text(encoding='utf-8'))['functions']
        for name in ('forcesneak', 'clearforcesneak'):
            self.assertEqual((rows[name]['effect'], rows[name]['missing'], rows[name]['basis']), ('full', '', 'test'), name)
            self.assertIn('MWSCRIPT-FORCED-STANCE-ACTORS-68', rows[name]['register'])
        self.assertEqual(rows['forcerun']['effect'], 'part')                   # its run is still to come
        for group in ('idlesneak', 'sneakforward', 'sneakback1h', 'sneakleft2c'):
            self.assertEqual(anim_coverage.pending_for(group), '', group)
            for kind in ('npc', 'npc_beast', 'werewolf_3p'):
                self.assertEqual(anim_modes.driven(kind, group), '', (kind, group))


class SpellStance(unittest.TestCase):
    """(c) an NPC's spell stance: readied, held, turned in, cast from, lowered."""

    def test_the_fight_s_action_is_the_stance(self):
        cmb = comments_out(code('aw_combat.c'))
        self.assertIn('return !s->were && (s->state==S_CAST || (s->act==ACT_SPELL && s->spell>=0) || '
                      '(s->act==ACT_ITEM && s->mitem>0));', body(cmb, 'static int spell_stance(const slot_t *s) {'))
        self.assertIn('int AW_CombatSpellStance(edict_t *e) {slot_t *s=e?slot_of(e):NULL;return s && spell_stance(s);}', cmb)

    def test_no_cast_or_blow_starts_before_the_stance_is_up(self):
        cmb = comments_out(code('aw_combat.c'))
        turn = body(cmb, 'static int action_turn(slot_t *s,edict_t *p,float gap,float dz) {')
        wait = 'if(AW_AnimKitStanceWaits(s->e,spell_stance(s))){stance_waits++;return 0;}'
        self.assertLess(turn.index('if(!s->ready){s->approach=1;return 0;}'), turn.index(wait))
        self.assertLess(turn.index(wait), turn.index('return 1;'))
        kit = comments_out(code('aw_animkit.c'))
        waits = body(kit, 'int AW_AnimKitStanceWaits(edict_t *e,int spell) {')
        # not driven by the send now: the fight as before
        self.assertIn('if(!p || !p->fighting || p->send+1<pick_sends || p->src<0 || p->over_hold)return 0;', waits)
        self.assertIn('return p->rearm || (p->over_from>=0 && p->over_event==AW_PE_EQUIP) || '
                      '(p->weapon==AW_PW_SPELL)!=(spell!=0);', waits)
        fixture = (ROOT / 'tests' / 'aga_combat_test.c').read_text(encoding='utf-8')
        self.assertIn('assert(!magicka_changes && AW_CombatStats()->npc_swings==swings0 && kit_stance_asked>0 && '
                      'kit_stance_spell==1);', fixture)

    def test_the_send_puts_the_weapon_away_readies_the_spell_and_lowers_it_again(self):
        kit = comments_out(code('aw_animkit.c'))
        drive = body(kit, 'static void drive(picker_t *p,edict_t *e,const aw_skel_table_t *t,const aw_anim_t *a,int g,'
                          'int storm,int were) {')
        self.assertIn('if(AW_CombatSpellStance(e))w=AW_PW_SPELL;', drive)
        self.assertIn('else if(w==-100 && p->weapon==AW_PW_SPELL)w=weapon_of(e);', drive)
        change = drive[drive.index('else if(w!=-100 && w!=p->weapon && (w==AW_PW_SPELL || p->weapon==AW_PW_SPELL)){'):]
        # the stance up goes first, its put-away played, then the next one's draw (rearm)
        self.assertLess(change.index('s.weapon=(signed char)p->weapon;s.event=AW_PE_UNEQUIP;over(p,t,s);'),
                        change.index('p->weapon=w;'))
        self.assertIn('if(p->over_from>=0 && p->over_event==AW_PE_UNEQUIP)p->rearm=1;', change)
        self.assertIn('if(p->rearm){p->rearm=0;s.weapon=(signed char)p->weapon;s.event=AW_PE_EQUIP;over(p,t,s);}', drive)
        # the weapon after the spell: out of the hand to its draw's attach key
        self.assertIn('if(drew && p->weapon>=0){', drive)
        # standing and turning in it: the pick's own rules (idlespell; spellturnleft and spellturnright)
        self.assertIn('s.weapon=(signed char)(fighting?p->weapon:AW_PW_NONE);', drive)
        rules = (SRC / 'aw_animpick_rules.inc').read_text(encoding='utf-8')
        self.assertIn('if(s->weapon==AW_PW_SPELL && turning)put(w,sizeof(w),sg,name);', rules)
        self.assertIn('"1h","hh","spell"', rules)
        # the put-away into it takes the weapon out of the hand at its detach key
        self.assertIn('if(p->over_event==AW_PE_UNEQUIP && p->weapon==AW_PW_SPELL)AW_CombatSpellHand(p->e,0);',
                      body(kit, 'static void over_items(picker_t *p,int frame,int ending) {'))
        # no draw left over from a fight before
        self.assertGreaterEqual(drive.count('p->rearm=0;'), 3)

    def test_the_weapon_leaves_the_hand_and_the_shield_stays(self):
        cmb = comments_out(code('aw_combat.c'))
        hand = body(cmb, 'void AW_CombatSpellHand(edict_t *e,int in_hand) {')
        self.assertIn('if(!s || !(w=s->item[0]) || w->free)return;', hand)       # the set's first item: the weapon
        self.assertNotIn('item[1]', hand)
        self.assertIn('s->item_model[0]=(short)model_index_of(w);w->v.modelindex=0;', hand)
        # the kit no longer driving the actor: back in the hand once the fight holds it again
        self.assertIn('if(s->item_model[0]>0 && !s->items_held && s->f.weapon && !spell_stance(s) && '
                      '!AW_AnimKitStanceWaits(s->e,0))', cmb)

    def test_a_gait_on_the_legs_keeps_the_stance_on_the_torso(self):
        kit = comments_out(code('aw_animkit.c'))
        drive = body(kit, 'static void drive(picker_t *p,edict_t *e,const aw_skel_table_t *t,const aw_anim_t *a,int g,'
                          'int storm,int were) {')
        self.assertIn('if(o.upper[0] && (p->ugi=AW_SkelGroup(t,o.upper))>=0){', drive)
        self.assertIn('if(p->ugi>=0 && p->torso_root<0 && !were && s.move!=AW_PM_NONE && s.event==AW_PE_NONE){', drive)
        self.assertIn('p->torso_frame=AW_AnimKitSpanFrame((unsigned)p->ufrom,(unsigned)p->uto,t->rate,&p->ut,', drive)

    def test_the_mode_report_counts_the_spell_groups_played(self):
        for group in ('spellcast', 'idlespell', 'spellturnleft', 'spellturnright'):
            self.assertEqual(anim_coverage.pending_for(group), '', group)
            for kind in ('npc', 'npc_beast'):
                self.assertEqual(anim_modes.driven(kind, group), '', (kind, group))


class JumpWhyNot(unittest.TestCase):
    """(d) jumping: the original's walk has no jump at an obstacle, so it is written down, not played."""

    def test_the_report_says_why_an_npc_never_jumps(self):
        for group in ('jump', 'jumphh', 'jump1h', 'jump2c', 'jump2w'):
            why = anim_coverage.pending_for(group)
            self.assertIn('ForceJump or ForceMoveJump', why)
            self.assertIn('side-steps at an obstacle', why)
            self.assertNotIn('jumps over obstacles', why)     # the old reason, which the original does not do
            self.assertEqual(anim_modes.driven('npc', group), why)

    def test_the_host_keeps_force_jump_for_the_player(self):
        host = comments_out(code('aw_mwhost.c'))
        self.assertIn('case AWF_GETFORCEJUMP:result->i=target==AW_MWVM_PLAYER && aw_move_force_jump;', host)
        doc = (ROOT / 'docs' / 'ANIMKIT.md').read_text(encoding='utf-8')
        self.assertIn('### Why an NPC never jumps', doc)


class InPlay(unittest.TestCase):
    """The playtest macro that shows the groups in play: its places and each expected line the engine prints."""

    MACRO = ROOT / 'tests' / 'macros' / 'mechanics' / 'animation' / 'npc_groups_in_play.awdbg'

    def test_the_macro_waits_for_lines_the_engine_prints(self):
        text = self.MACRO.read_text(encoding='utf-8')
        places = [l for l in text.splitlines() if l.startswith('#% place: ')]
        self.assertEqual(len(places), 3)
        self.assertIn('ref 270748 object "darvame hleran"', places[0])
        self.assertIn('ref 128964 object fargoth', places[1])
        self.assertIn('map gym interior local -60 80 17 facing 90 tilt 0', places[2])
        amb = code('aw_ambient.c')
        kit = code('aw_animkit.c')
        cmb = code('aw_combat.c')
        # (a) the traced resident's idle: atrace_note prints "ai: " before it
        self.assertIn('waitfor line "ai: plays idle" timeout 180', text)
        self.assertIn('snprintf(b,sizeof(b),"plays %s, a wander idle by its record\'s chances%s",name,', amb)
        self.assertIn('snprintf(b,sizeof(b),"ai: %s",text);', amb)
        self.assertEqual(code('aw_ambient.c').count('atrace_idle(s,name,'), 2)   # the werewolf's table and the own
        # (b) the script's sneak on the pick line
        self.assertIn('waitfor line "sneak 1 (a script\'s ForceSneak)" timeout 10', text)
        self.assertIn('waitfor line ", sneak 0, wander idle " timeout 10', text)
        self.assertIn('"%s: %s (%s), stance %d, sneak %d%s, wander idle %d%s.\\n"', kit)
        self.assertIn('" (a script\'s ForceSneak)"', kit)
        # (c) the spell stance (AW_PW_SPELL -2) and the fight's count
        self.assertIn('waitfor line "), stance -2, sneak " timeout 10', text)
        self.assertRegex((SRC / 'aw_animpick.h').read_text(encoding='utf-8'), r'AW_PW_SPELL\s*=?\s*\(?-2\b')
        self.assertIn('waitfor line "Spell stance: the weapon put away for it " timeout 10', text)
        self.assertIn('Con_Printf("Spell stance: the weapon put away for it %lu times', cmb)


if __name__ == '__main__':
    unittest.main()
