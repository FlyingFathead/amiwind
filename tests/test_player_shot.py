# SPDX-License-Identifier: GPL-3.0-only
"""The player shoots a bow, crossbow or thrown weapon (PLAYER-RANGED-SHOT-MISSING-70; read only, no build).

Before, the player's swing with a ranged weapon in the right hand ended at its hit key with the console line that the
shot was not in this engine (engine/aga/src/aw_combat.c player_strike). The original (OpenMW 0.53, read, not copied):
mwmechanics/character.cpp updateWeaponState (no round of the weapon's kind in the ammunition slot: the attack is
cancelled, no message; the draw's bowPull / crossbowPull, the release's bowShoot / crossbowShoot, a throw's Weapon
Swish), mwrender/weaponanimation.cpp releaseArrow (the round leaves from the head along the view at
fProjectileMinSpeed .. fProjectileMaxSpeed by the draw; one round off the slot, a thrown weapon one off its stack),
mwworld/projectilemanager.cpp (it falls at GravityUnits x 0.1 = 62.72 units a second squared and strikes the first body
it meets), mwmechanics/combat.cpp projectileHit (the hit chance by Marksman, the weapon's and the round's chop by the
draw, armour; Marksman's use on a hit). The round comes from the inventory through two hooks aw_inventory.c sets (the
ammunition slot's item for a bow or crossbow, the right hand's stack for a thrown weapon); NULL: no round, no shot.

The behaviour runs natively in tests/aga_combat_test.c (test_combat.CombatNativeTests: 2 arrows shot at an actor 150
units ahead, both drawn and loosed with their sounds, the actor hurt, the third swing without a round shoots nothing);
these are the wiring contracts.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


def body(text, head):
    start = text.index(head)
    return text[start:text.index('\n}\n', start)]


class PlayerShotTests(unittest.TestCase):
    def setUp(self):
        self.combat = code('aw_combat.c')

    def test_a_ranged_swing_shoots(self):
        strike = body(self.combat, 'static void player_strike(edict_t *p) {')
        self.assertIn('if(aw_combat_player_ranged && aw_combat_player_ranged()){player_shoot(p);return;}', strike)
        self.assertNotIn('is not in this engine yet', self.combat)                    # BEFORE

    def test_no_round_no_shot_and_one_round_spent_a_shot(self):
        shoot = body(self.combat, 'static void player_shoot(edict_t *p) {')
        self.assertIn('if(!aw_combat_player_round || !aw_combat_player_round(chop,&enchanted,&count) || count<1){', shoot)
        self.assertIn('if(aw_combat_player_spend_round && !aw_combat_player_spend_round())return;', shoot)
        self.assertIn('AngleVectors(p->v.v_angle,f,r,u);', shoot)                    # along the view
        self.assertIn('VectorAdd(p->v.origin,p->v.view_ofs,from);', shoot)           # from the head
        # by the draw, a thrown weapon at its own speeds (ACTOR-SHOT-FLIGHT-NUMBERS-69)
        self.assertIn('speed=shot_speed(you.weapon,strength)*SCALE;', shoot)
        self.assertIn('shot_sound(p,you.weapon,1);', shoot)                          # the release
        # the hooks are the inventory's, NULL until it sets them
        self.assertIn('int (*aw_combat_player_round)(unsigned char chop[2],int *enchanted,int *count);', self.combat)
        self.assertIn('int (*aw_combat_player_spend_round)(void);', self.combat)

    def test_the_draw_sounds_at_the_swings_start(self):
        watch = body(self.combat, 'static void watch_punch(edict_t *p) {')
        self.assertIn('if(aw_combat_player_ranged && aw_combat_player_ranged() && you_valid)shot_sound(p,you.weapon,0);', watch)
        snd = body(self.combat, 'static void shot_sound(edict_t *e,int weapon,int release) {')
        for event in ('AW_SE_BOW_SHOOT', 'AW_SE_BOW_DRAW', 'AW_SE_CROSSBOW_SHOOT', 'AW_SE_CROSSBOW_DRAW', 'AW_SE_THROW'):
            self.assertIn(event, snd)
        glut = code('aw_glut.c')
        self.assertIn('aw_combat_sound_event=AW_SoundEvent;', body(glut, 'void AW_GlutInit(void) {'))

    def test_a_shot_of_the_player_strikes_as_the_players_blow(self):
        update = body(self.combat, 'static void shots_update(edict_t *p,float dt) {')
        self.assertIn('if(shots[i].player)player_shot_hit(p,tr.ent,shots[i].strength,shots[i].chop,shots[i].round);',
                      update)
        hit = body(self.combat, 'static void player_shot_hit(edict_t *p,edict_t *t,float strength,'
                                'const unsigned char chop[2],const char *round) {')
        self.assertIn('if(aw_combat_assault)aw_combat_assault(t);', hit)             # an NPC's assault, a crime
        self.assertIn('if(aw_combat_pc_hit)aw_combat_pc_hit(t);', hit)               # OnPCHitMe
        self.assertIn('AW_LevelupUse(you.weapon?you.weapon_skill:AW_SK_MARKSMAN,0,1);', hit)
        self.assertIn('if(victim_outcome(s,p,&out)){', hit)

    def test_a_struck_actor_keeps_the_players_round_as_an_actors(self):
        # PLAYER-SHOT-ROUND-NOT-KEPT-70 (OpenMW 0.53 combat.cpp projectileHit 295-309): a round that is not enchanted
        # turns up in the struck actor's inventory in fProjectileThrownStoreChance (25) of the hits, the id taken before
        # the round is spent; the host gives it to the actor's live record (aw_mwhost.c keep_round). Before: never.
        shoot = body(self.combat, 'static void player_shoot(edict_t *p) {')
        self.assertIn('if(!enchanted && aw_combat_player_round_id && !aw_combat_player_round_id(round,(int)sizeof(round)))'
                      'round[0]=0;', shoot)
        self.assertLess(shoot.index('aw_combat_player_round_id(round'), shoot.index('aw_combat_player_spend_round()'))
        hit = body(self.combat, 'static void player_shot_hit(edict_t *p,edict_t *t,float strength,'
                                'const unsigned char chop[2],const char *round) {')
        self.assertIn('if(round && round[0] && aw_combat_keep_round && AW_CombatRoll100(&rng)<SHOT_STORE_CHANCE &&', hit)
        self.assertIn('#define SHOT_STORE_CHANCE 25', self.combat)
        inventory = code('aw_inventory.c')
        self.assertIn('aw_combat_player_round_id=inv_round_id;', inventory)
        host = code('aw_mwhost.c')
        self.assertIn('aw_combat_keep_round=keep_round;', host)
        keep = body(host, 'static int keep_round(edict_t *e,const char *id){')
        self.assertIn('AW_ActorAddItem(a,row,1)', keep)                              # the record's own row
        self.assertIn('AW_SoldAdd(ref,id,1)', keep)                                  # else beside its rows
        self.assertNotIn('aw_combat_keep_round', (SRC / 'aw_combat.h').read_text(encoding='utf-8'))

    def test_the_shot_leaves_at_its_groups_release_key(self):
        # PLAYER-SHOT-RELEASE-AT-SWING-HIT-70 (OpenMW 0.53 character.cpp handleTextKey 1150-1157: the round leaves at
        # "shoot release"): the swing's strike share is set at its start, a ranged weapon's from the animation kit's
        # share of its group (aw_animkit.c shot_release: the common table's keys while it is in memory, never loaded for
        # this; aw_combat_rules.c AW_CombatShotReleaseShare: the pose nearest the key of the hands' 10). Before: every
        # shot at the punch's hit moment.
        watch = body(self.combat, 'static void watch_punch(edict_t *p) {')
        self.assertIn('swing_hit=swing_strike_share();', watch)
        self.assertIn('if(sv.time<started+length*(swing_hit>0?swing_hit:punch_hit.value))return;', watch)
        share = body(self.combat, 'static float swing_strike_share(void) {')
        self.assertIn('aw_combat_shot_release && (r=aw_combat_shot_release(you.weapon))>0 && r<1', share)
        strength = body(self.combat, 'static float player_strength(void) {')
        self.assertIn('(swing_hit>0?swing_hit:punch_hit.value)', strength)       # the draw up to the release
        kit = code('aw_animkit.c')
        release = body(kit, 'static float shot_release(int weapon) {')
        self.assertIn('AW_SkelTableLoaded("progs/humanoid.awsk")', release)      # in memory only
        self.assertNotIn('AW_SkelTableFor', release)
        self.assertIn('key_frame(t,g,"shoot release")', release)
        self.assertIn('aw_combat_shot_release=shot_release;', body(kit, 'void AW_AnimPickInit(void) {'))
        loaded = body(code('aw_skel_load.c'), 'const aw_skel_table_t *AW_SkelTableLoaded (const char *name)\n{')
        self.assertIn('return tables[i].released || tables[i].failed ? NULL : &tables[i].table;', loaded)
        self.assertNotIn('AW_SkelTableLoaded', (SRC / 'aw_skel.h').read_text(encoding='utf-8'))   # keys stages
        self.assertNotIn('aw_combat_shot_release', (SRC / 'aw_combat.h').read_text(encoding='utf-8'))

    def test_a_shot_on_the_unaware_takes_the_shots_multiplier(self):
        # SHOT-UNAWARE-MELEE-CRITICAL-70 (OpenMW 0.53 combat.cpp projectileHit 278-289): a shot on a victim down or
        # unaware takes fCombatKODamageMult once, the critical sound only when it is not down; never the blow's
        # fCombatCriticalStrikeMult. Before: every shot took the melee blow's rule (x 4 unaware, x 6 unaware and down).
        swing = body(self.combat, 'static void shot_swing(aw_fighter_t *a,const unsigned char chop[2],edict_t *ae,int normal,'
                                  'aw_fighter_t *victim,edict_t *ve,')
        self.assertIn('AW_CombatShotSwing(&aw_combat_settings,&shooter,victim,strength,&rng,out);', swing)
        self.assertNotIn('AW_CombatSwing(', swing)
        rules = code('aw_combat_rules.c')
        self.assertIn('if(v->knocked || !v->aware){d*=s->fCombatKODamageMult;if(!v->knocked)out->critical=1;}', rules)
        self.assertIn('swing(s,a,v,0,strength,0,1,-1,1,r,out);', rules)
        self.assertNotIn('AW_CombatShotSwing', (SRC / 'aw_combat.h').read_text(encoding='utf-8'))

    def test_the_rounds_fall_as_the_originals(self):
        self.assertIn('#define SHOT_GRAVITY (627.2f*.1f*SCALE)', self.combat)

    def test_the_flight_numbers_are_the_originals(self):
        # ACTOR-SHOT-FLIGHT-NUMBERS-69: a thrown weapon at fThrownWeaponMinSpeed .. MaxSpeed (weaponanimation.cpp
        # releaseArrow 133-135), an actor aiming straight at its target (worldimp.cpp aimToTarget; the drop allowance
        # kept as dbg combat shotaim raised), no lifetime, a shot far from the player cleared (projectilemanager.cpp
        # periodicCleanup: 72,000 units). Before: thrown weapons at the bow's speeds, the aim raised, a 5 s lifetime.
        speed = body(self.combat, 'static float shot_speed(int weapon,float strength) {')
        self.assertIn('return weapon==12?AW_CombatThrowSpeed(strength):AW_CombatShotSpeed(strength);', speed)
        fire = body(self.combat, 'static void shot_fire(slot_t *s,edict_t *p) {')
        self.assertIn('speed=shot_speed(s->f.weapon,s->strength)*SCALE;', fire)
        self.assertIn('if(shot_aim_raised)AW_CombatShotAim(from,to,speed,SHOT_GRAVITY,dir);', fire)
        self.assertIn('else AW_CombatShotAimStraight(from,to,dir);', fire)
        self.assertIn('static int shot_aim_raised;', self.combat)                      # straight by default
        self.assertNotIn('SHOT_LIFE', self.combat)
        self.assertIn('#define SHOT_FAR (72000.0f*SCALE)', self.combat)
        update = body(self.combat, 'static void shots_update(edict_t *p,float dt) {')
        self.assertIn('if(DotProduct(far,far)>SHOT_FAR*SHOT_FAR){shots_far_cleared++;shots[i].used=0;continue;}', update)
        rules = code('aw_combat_rules.c')
        self.assertIn('#define THROWN_MIN_SPEED 300.0f', rules)
        self.assertIn('#define THROWN_MAX_SPEED 1000.0f', rules)

    def test_the_counts_are_shown(self):
        self.assertIn('Your shots: %lu fired, %lu hit; refused for want of a round %lu; draw and release sounds %lu',
                      self.combat)
        self.assertIn('Your rounds kept by the actors they struck', self.combat)   # PLAYER-SHOT-ROUND-NOT-KEPT-70


if __name__ == '__main__':
    unittest.main()
