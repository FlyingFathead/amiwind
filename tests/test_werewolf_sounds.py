"""WEREWOLF-PLAYER-NO-ATTACK-73 (v0.0.74): the player's werewolf attacks with its claws once they are readied, and every
action of the form plays the original's own sound.

The rule (OpenMW 0.51 apps/openmw and files/data/scripts, read for it): the attack (Use) strikes only in the weapon or
spell stance; with nothing readied it does nothing, and the weapon key (F) toggles nothing and the weapon stance
(scripts/omw/input/playercontrols.lua 163-184); the change of form puts only a readied spell away and readies nothing
(mwmechanics/mechanicsmanagerimp.cpp setWerewolf 1890-1892). So, as in the original, a fresh werewolf readies its claws
with F and then strikes with the attack button, first and third person alike; a claw blow is health damage, the
Hand-to-hand skill x (fMinHandToHandMult + (fMaxHandToHandMult - fMinHandToHandMult) x strength) x the global
WerewolfClawMult x fHandtoHandHealthPer (mwmechanics/combat.cpp getHandToHandDamage 478-514; proven natively in
tests/aga_combat_rules_test.c). The sounds, each a SOUN record picked at random among the ids that start with a prefix
(mwworld/store.cpp searchRandom 152-170): WolfEquip when the claws are readied (mwmechanics/character.cpp 1483-1491),
WolfSwing in place of the weapon swish (playSwishSound 3068-3087), WolfHit on the victim of a blow that connected
(combat.cpp 516-523) and WolfRun, looped while the player runs with the claws put away (character.cpp 2516-2544).
Before v0.0.74 the form made none of them. The pure rules are proven in tests/aga_werewolf_sounds_test.c; these tests
hold the wiring between the script stage that interns the records, the engine's player and the moments that ask.
"""
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))

import test_aga_native_source as native  # noqa: E402

# Bloodmoon's records (Bloodmoon.esm SOUN, files under Sound/Cr/were)
WOLF_IDS = ({'WolfEquip%d' % n for n in range(1, 6)} | {'WolfSwing'} | {'WolfSwing%d' % n for n in range(1, 4)} |
            {'WolfHit%d' % n for n in range(1, 4)} | {'WolfRun'})


def code(name):
    return re.sub(r'/\*.*?\*/|//[^\n]*', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def body(text, start):
    """The function that starts with START, to its closing brace at the start of a line."""
    at = text.index(start)
    return text[at:text.index('\n}', at) + 2]


class WerewolfSoundTests(unittest.TestCase):
    def test_the_script_stage_interns_every_wolf_record_the_engine_asks_for(self):
        from mwscript import objectsound
        self.assertTrue(WOLF_IDS <= set(objectsound.ENGINE_SOUNDS), sorted(WOLF_IDS - set(objectsound.ENGINE_SOUNDS)))
        host = code('aw_mwhost.c')
        prefixes = re.search(r'wolf_prefix\[WOLF_PREFIXES\]=\{([^}]*)\}', host).group(1)
        prefixes = re.findall(r'"([^"]+)"', prefixes)
        self.assertEqual(prefixes, ['WolfEquip', 'WolfSwing', 'WolfHit', 'WolfRun'])
        for prefix in prefixes:   # every prefix finds a row (searchRandom), and no more than the table keeps
            found = [i for i in objectsound.ENGINE_SOUNDS if i.casefold().startswith(prefix.casefold())]
            self.assertTrue(1 <= len(found) <= int(re.search(r'#define WOLF_ROWS (\d+)', host).group(1)), prefix)

    def test_the_pick_is_a_random_record_among_the_ids_with_the_prefix(self):
        row = body(code('aw_mwhost.c'), 'static int wolf_row(const char *prefix){')
        self.assertIn('if(!Q_strncasecmp(s,(char *)wolf_prefix[i],len) && wolf_rows[i].count<WOLF_ROWS)', row)
        self.assertIn('return wolf_rows[k].row[(wolf_roll>>8)%(unsigned long)wolf_rows[k].count];', row)
        self.assertIn('if(wolf_rows_of!=(n=AW_MwvmSoundCount())){', row)   # one pass of the table, then kept

    def test_readying_the_claws_plays_a_wolf_equip(self):
        host = code('aw_mwhost.c')
        hands = body(host, 'static void hands_item_sound(int up){')
        self.assertIn('if(aw_move_werewolf){', hands)
        self.assertIn('if(up)Con_DPrintf("Hands: WolfEquip %s\\n",wolf_sound("WolfEquip")?', hands)
        self.assertIn('aw_hands_item_sound=hands_item_sound;', host)
        self.assertIn('static int wolf_sound(const char *prefix){wolf_sounds_asked++;return wolf_play(wolf_row(prefix),0,NULL);}',
                      host)

    def test_a_werewolf_swing_is_a_wolf_swing_and_its_blow_a_wolf_hit(self):
        combat = code('aw_combat.c')
        swing = body(combat, 'static int swing_sounds(const aw_swing_t *out,const aw_fighter_t *victim,int by_player,'
                             'int were) {')
        self.assertIn('if(were && aw_combat_wolf_sound)wolf=AW_CombatWerewolfSwingSounds(out);', swing)
        self.assertIn('if((wolf&AW_WOLF_SWING) && !aw_combat_wolf_sound("WolfSwing"))wolf&=~AW_WOLF_SWING;', swing)
        self.assertIn('for(i=0;i<n;i++)if(list[i]!=AW_SND_SWISH || !(wolf&AW_WOLF_SWING))sound(list[i]);', swing)
        self.assertIn('if(wolf&AW_WOLF_HIT)aw_combat_wolf_sound("WolfHit");', swing)
        # the player in the form, at nobody and at someone; a turned character's blows on the player and on others
        self.assertIn('swing_sounds(NULL,NULL,1,aw_move_werewolf);', combat)
        self.assertIn('mapped=swing_sounds(&out,&s->f,1,aw_move_werewolf);', combat)
        self.assertIn('swing_sounds(NULL,NULL,0,s->were);', combat)
        self.assertIn('mapped=swing_sounds(&out,&you,0,s->were);', combat)
        self.assertIn('swing_sounds(&out,&v->f,0,s->were);', combat)
        self.assertNotRegex(combat, r'swing_sounds\((?:[^(),]*,){2}[^(),]*\)')   # no call without the attacker's form
        self.assertIn('aw_combat_wolf_sound=wolf_sound;', code('aw_mwhost.c'))

    def test_the_wolf_run_loops_while_the_original_rule_holds_and_stops_at_once(self):
        move = code('aw_move.c')
        self.assertIn('wolf_run=wolf_run_now(p);\n    if(!p)return;', body(move, 'static void after(float seconds) {'))
        now = body(move, 'static int wolf_run_now(edict_t *p) {')
        self.assertIn('if(!p || !aw_move_werewolf || last_factor<=0)return 0;', now)   # nothing read out of the form
        self.assertIn('in.swimming=last_swimming;in.running=last_running;in.sneaking=last_sneaking;', now)
        self.assertIn('return AW_MoveWolfRunSound(&in,1);', now)
        host = code('aw_mwhost.c')
        tick = body(host, 'void AW_MwscriptTick(float dt){')
        self.assertIn('wolf_run_tick(aw_move_werewolf && sv.active && cls.signon==SIGNONS && sv_player && !sv.paused && '
                      'key_dest==key_game &&\n                  !AW_ModalWorldFrozen() && AW_MoveWolfRun());', tick)
        run = body(host, 'static void wolf_run_tick(int want){')
        self.assertIn('if(wolf_run_until>0){S_StopSound(cl.viewentity,CHAN_WOLF_RUN);wolf_run_until=0;}', run)
        self.assertIn('if(realtime<wolf_run_until)return;', run)
        self.assertIn('wolf_play(wolf_row("WolfRun"),CHAN_WOLF_RUN,&seconds)', run)

    def test_the_claws_strike_once_readied_first_and_third_person(self):
        """A guard on the path the tests above sound (it held before v0.0.74 too): F readies the claws, the attack
        button strikes from the ready state, the blow carries the claws' multiplier, and the third-person body plays
        the hand-to-hand group for it."""
        hands = code('aw_hands.c')
        self.assertIn('p->v.impulse=0;AW_HandReadyKey(AW_READY_WEAPON_KEY,&g,&aw_magic_readied);', hands)
        self.assertIn('if(state==2){hand_begin(p,3);state=3;}', hands)
        self.assertIn('aw_move_werewolf?claw_mult():-1,&rng,&out);', code('aw_combat.c'))
        self.assertIn('if(in.weapon==AW_PW_NONE && (hand==1 || hand==3 || hand==4 || (hand==2 && goal==1)))'
                      'in.weapon=AW_PW_HANDTOHAND;', code('aw_view.c'))

    def test_the_docs_state_the_rule(self):
        page = (ROOT / 'docs/COMBAT.md').read_text(encoding='utf-8')
        for word in ('WolfEquip', 'WolfSwing', 'WolfHit', 'WolfRun'):
            self.assertIn(word, page)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class WerewolfSoundNativeTests(unittest.TestCase):
    def test_swing_hit_and_run_rules(self):
        native.NativeSourceTests().compile_run('aga_werewolf_sounds_test.c', [SRC / 'aw_combat_rules.c',
                                                                            SRC / 'aw_move_rules.c'], cflags=UBSAN)


if __name__ == '__main__':
    unittest.main()
