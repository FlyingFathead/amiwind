# SPDX-License-Identifier: GPL-3.0-only
"""A ranged fighter shoots at the actor it fights, and a shot hurts the first body on its path
(ACTOR-SHOTS-ONLY-AT-PLAYER-69; read only, no build).

Before, the fight's ranged branch (engine/aga/src/aw_combat.c think) ran only against the player: a bow, crossbow or
thrown fighter set against another actor (COMBAT-ACTOR-VS-ACTOR-62: StartCombat between actors, a guard and a
creature, an ally's join) took the melee branch, walked up and struck it with its bow, and its rounds stayed on its
record; and a shot in flight that met any body other than the player stopped there and hurt nobody. The original: a
ranged action aims at its target, the target's collision box centre (OpenMW apps/openmw/mwworld/worldimp.cpp
aimToTarget), and the projectile hurts the first actor it collides with by projectileHit (mwmechanics/combat.cpp
224-314: the hit chance, the weapon's and the round's chop by the draw, armour; a round that is not enchanted is kept
by a struck actor other than the player in fProjectileThrownStoreChance of the hits, 25 in the masters); the struck
actor fights back when the shooter fights it (mechanicsmanagerimp.cpp actorAttacked 1509-1558: collateral hits are
ignored). Read, not copied.

The behaviour runs natively in tests/aga_combat_test.c (test_combat.CombatNativeTests: an archer fighting an actor
shoots its 3 arrows from where it stands, the actor is hurt, the player is not); these are the wiring contracts.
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


class ShotsAtActorsTests(unittest.TestCase):
    def setUp(self):
        self.combat = code('aw_combat.c')

    def test_the_ranged_branch_takes_an_actor_target(self):
        think = body(self.combat, 'static void think(slot_t *s,edict_t *p,float dt) {')
        self.assertIn('if(AW_COMBAT_RANGED(s->f.weapon) && (s->target_num || !you.dead)){', think)
        self.assertNotIn('if(AW_COMBAT_RANGED(s->f.weapon) && !s->target_num && !you.dead){', think)   # BEFORE
        # the sight to an actor is the point the shot flies at (the action loop (v0.0.74): sight_update, every 0.5 s)
        self.assertIn('if(s->target_num)shot_aim_point(p,to);', body(self.combat, 'static void sight_update('))
        self.assertIn('sight_update(s,p);', think)
        # the actor target's think gets its edict (the caller), alive
        self.assertIn('{slot_t *v=s->target_num?actor_target(s):NULL;if(!s->target_num || v)think(s,v?v->e:p,dt);}',
                      self.combat)

    def test_the_release_fires_at_the_target(self):
        self.assertIn('if(s->target_num){slot_t *v=actor_target(s);if(v)shot_fire(s,v->e);}', self.combat)
        self.assertIn('else if(!you.dead && !((int)p->v.flags&FL_NOTARGET))shot_fire(s,p);', self.combat)
        aim = body(self.combat, 'static void shot_aim_point(edict_t *t,vec3_t out) {')
        self.assertIn('out[2]+=(t->v.mins[2]+t->v.maxs[2])*.5f;', aim)       # an actor's box centre
        self.assertIn('shot_aim_point(p,to);', body(self.combat, 'static void shot_fire(slot_t *s,edict_t *p) {'))

    def test_a_shot_hurts_the_first_body_on_its_path(self):
        update = body(self.combat, 'static void shots_update(edict_t *p,float dt) {')
        self.assertIn('else if(tr.ent==p)shot_hit(s,p,shots[i].strength,shots[i].chop);', update)
        self.assertIn('else if((v=shot_victim(s,tr.ent))!=NULL)shot_hit_actor(s,v,shots[i].strength,shots[i].chop);', update)
        victim = body(self.combat, 'static slot_t *shot_victim(slot_t *s,edict_t *hit) {')
        self.assertIn('if((v=slot_of(hit))!=NULL && !v->f.dead && v->state!=S_DEAD)return v;', victim)
        self.assertIn('hit==s->e', victim)                                     # never its own shooter

    def test_an_actor_is_struck_by_the_shots_one_rule(self):
        hit = body(self.combat, 'static void shot_hit_actor(slot_t *s,slot_t *v,float strength,const unsigned char chop[2]) {')
        self.assertIn('shot_swing(&s->f,chop,s->e,-1,&v->f,v->e,strength,&before,&out);', hit)
        self.assertIn('if(victim_outcome(v,s->e,&out))actor_deaths++;', hit)
        # it fights back only when the shooter fights it (a collateral hit is ignored)
        self.assertIn('fights_it=s->target_num==(short)NUM_FOR_EDICT(v->e);', hit)
        # the round kept: not enchanted, the masters' fProjectileThrownStoreChance, on the struck actor's own record
        self.assertEqual(int(re.search(r'#define SHOT_STORE_CHANCE (\d+)', self.combat).group(1)), 25)
        self.assertIn('rnd.enchant==AW_ACTOR_NONE', hit)
        self.assertIn('AW_CombatRoll100(&rng)<SHOT_STORE_CHANCE', hit)
        self.assertIn('(a=AW_MwscriptActorOf(v->e,NULL))!=NULL', hit)

    def test_the_weapons_are_weighed_against_the_actor_fought(self):
        rerate = body(self.combat, 'static int weapons_weigh(slot_t *s,edict_t *p,weigh_t *w) {')
        self.assertIn('slot_t *foe_slot=s->target_num?actor_target(s):NULL;', rerate)
        # ACTOR-RANGED-RATING-MELEE-REACH-74: beyond that actor's greatest attack distance (rateWeapon 55)
        self.assertIn('enemy_attack_distance(s,p)', rerate)
        distance = body(self.combat, 'static float enemy_attack_distance(slot_t *s,edict_t *p) {')
        self.assertIn('slot_t *v=s->target_num?actor_target(s):NULL;', distance)

    def test_a_stray_shot_hurts_an_actor_in_no_fight(self):
        """SHOT-STRAY-ACTOR-NO-DAMAGE-70: a shot that meets an actor in no fight (a person or a creature) hurts it by the
        shot's one rule on its live record's sheet, the loss onto that record and its death by the scripts' death path;
        it counts as attacked and no fight starts. Before, the shot stopped there and only a counter moved."""
        update = body(self.combat, 'static void shots_update(edict_t *p,float dt) {')
        self.assertIn('else if(shot_bystander(s,tr.ent))shot_hit_bystander(s,tr.ent,shots[i].strength,shots[i].chop);',
                      update)
        self.assertLess(update.index('shot_victim(s,tr.ent)'), update.index('shot_bystander(s,tr.ent)'))
        who = body(self.combat, 'static int shot_bystander(slot_t *s,edict_t *hit) {')
        self.assertIn('slot_of(hit)', who)                                     # in no fight
        self.assertIn('!strcmp(c,"aw_npc") || !strcmp(c,"aw_creature")', who)  # a person or a creature
        hit = body(self.combat,
                   'static void shot_hit_bystander(slot_t *s,edict_t *t,float strength,const unsigned char chop[2]) {')
        self.assertIn('shot_swing(&s->f,chop,s->e,-1,&victim,t,strength,&before,&out);', hit)   # the one rule
        self.assertIn('victim.aware=1;', hit)                                  # an actor's shot is never unaware
        self.assertIn('if(aw_combat_attacked)aw_combat_attacked(t);', hit)
        self.assertIn('aw_combat_bystander_hurt(t,loss)', hit)
        self.assertNotIn('AW_CombatEngage', hit)                               # a collateral hit starts no fight
        self.assertNotIn('target_num', hit)
        self.assertNotIn('aw_combat_assault', hit)                             # no crime: the player's alone
        self.assertIn('AW_CombatRoll100(&rng)<SHOT_STORE_CHANCE', hit)        # the round kept, as on any actor
        host = code('aw_mwhost.c')
        self.assertIn('aw_combat_bystander_sheet=fight_sheet;aw_combat_bystander_hurt=actor_world_hurt;', host)
        sheet = body(host, 'static int fight_sheet(edict_t *e,aw_fighter_t *out){')
        self.assertIn('(a->flags&AWL_DEAD)', sheet)                           # a dead record is not struck
        self.assertIn('to_fighter(a,out);', sheet)                             # the live record's health
        hurt = body(host, 'static int actor_world_hurt(edict_t *e,float loss){')
        self.assertIn('AW_ActorModCurrent(a,AWA_HEALTH,-loss);', hurt)
        self.assertIn('script_death(a,e,0,before);', hurt)

    def test_the_counts_are_shown(self):
        self.assertIn('Shots at actors: fired %lu, hit an actor %lu (rounds kept by it %lu); met an actor in no fight %lu '
                      '(hit %lu, "\n        "killed %lu)', self.combat)


if __name__ == '__main__':
    unittest.main()
