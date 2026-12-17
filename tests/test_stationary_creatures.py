# SPDX-License-Identifier: GPL-3.0-only
"""HEART-OF-LORKHAN-FOLLOWS-DAGOTH-65: a creature whose record can move by no means (no walk, swim, fly or biped flag)
never moves in AmiWind: the actor table carries the record's movement flags (tools/mwscript/actors.py), the engine's
rule AW_ActorBaseStationary (aw_actorstate.h) reads them, the ambient walk and the combat chase, flee and dodge ask
AW_ActorStationary (aw_ambient.c) first.

Morrowind.esm's creatures that move by no means (CREA FLAG without 0x01, 0x10, 0x20, 0x40; read from the original
data on 13 November 2026): heart_akulakhan (0x08) and the Kwama Queens (0x08 / 0x0A)."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

from mwscript import actors  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'

# (record id, CREA FLAG) from Morrowind.esm
SAMPLES = {
    'heart_akulakhan': (0x08, True),
    'Kwama Queen': (0x0A, True),
    'kwama queen_shurdan': (0x08, True),
    'dagoth_ur_2': (0x48, False),        # walks
    'skeleton': (0x40D, False),          # bipedal
    'vivec_god': (0x89, False),          # bipedal
    'slaughterfish': (0x10, False),      # swims
    'cliff racer': (0x20, False),        # flies
}


def table_flags(flag):
    """The ACTB flags actors.py writes for a CREA FLAG (the movement bits)."""
    return ((actors.ACTOR_WALKS if flag & 0x40 else 0) | (actors.ACTOR_SWIMS if flag & 0x10 else 0) |
            (actors.ACTOR_FLIES if flag & 0x20 else 0) | (actors.ACTOR_BIPEDAL if flag & 1 else 0))


class StationaryCreatureTests(unittest.TestCase):
    def setUp(self):
        self.header = (SRC / 'aw_actorstate.h').read_text(encoding='utf-8')

    def define(self, name):
        return int(re.search(r'#define %s (\d+)' % name, self.header).group(1))

    def test_engine_bits_match_the_table_writer(self):
        for name in ('WALKS', 'SWIMS', 'FLIES', 'BIPEDAL'):
            self.assertEqual(self.define('AWR_' + name), getattr(actors, 'ACTOR_' + name), name)
        src = (ROOT / 'tools' / 'mwscript' / 'actors.py').read_text(encoding='utf-8')
        for bit, name in ((0x40, 'WALKS'), (0x10, 'SWIMS'), (0x20, 'FLIES'), (1, 'BIPEDAL')):
            self.assertRegex(src, r'ACTOR_%s if flag & %s' % (name, hex(bit) if bit > 1 else '1'))

    def test_rule_names_every_movement_flag(self):
        rule = re.search(r'#define AW_ActorBaseStationary\(kind,flags\) (.*)', self.header).group(1)
        for name in ('AWR_WALKS', 'AWR_SWIMS', 'AWR_FLIES', 'AWR_BIPEDAL'):
            self.assertIn(name, rule)
        self.assertIn('(kind)==1', rule)

    def test_the_original_creatures(self):
        moving = (self.define('AWR_WALKS') | self.define('AWR_SWIMS') | self.define('AWR_FLIES') |
                  self.define('AWR_BIPEDAL'))
        for rid, (flag, still) in SAMPLES.items():
            self.assertEqual(not (table_flags(flag) & moving), still, rid)

    def test_walk_and_chase_ask_first(self):
        amb = (SRC / 'aw_ambient.c').read_text(encoding='utf-8')
        walk = amb.split('static void walk(slot_t *s,float dt) {')[1]
        self.assertLess(walk.index('AW_ActorStationary(s->e)'), walk.index('if(s->manual_walk)'))
        com = (SRC / 'aw_combat.c').read_text(encoding='utf-8')
        # the chase, the melee closing (v0.0.74), the flight, the dodge, the potions and items
        self.assertEqual(com.count('AW_ActorStationary(s->e)'), 5)
        self.assertLess(com.index('if(AW_ActorStationary(s->e)){'), com.index('A flying fighter (COMBAT-FLYER-FLEES-57)'))


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def function(text, head):
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


class CannotFightTests(unittest.TestCase):
    """HEART-SWINGS-AFTER-DAGOTH-DEAD-72: an actor that cannot fight (a four-legged creature with no weapon, every attack
    value 0, and Fight 0 or no movement: the Heart of Lorkhan) never enters combat (OpenMW 0.51 combat.cpp
    isAggressionCapable, aicombat.cpp: no actions for a totally static creature). Its behaviour runs natively in
    tests/aga_combat_test.c (tests/test_combat.py); here the wiring: the rule, the places that ask it, the console line
    of every move into combat and its causes, the script's health route, and the world stage's header untouched."""

    def setUp(self):
        self.c = code('aw_combat.c')
        self.h = code('aw_mwhost.c')

    def test_the_rule(self):
        rule = function(self.c, 'int AW_CombatCannotFight(const aw_fighter_t *f,int stationary) {')
        self.assertIn('if(!f || f->creature!=1 || f->weapon)return 0;', rule)
        self.assertIn('for(i=0;i<6;i++)if(f->damage[i/2][i%2])return 0;', rule)   # a Kwama Queen's attacks: it fights
        self.assertIn('return !f->fight || stationary;', rule)

    def test_no_fight_on_sight_and_a_passive_slot(self):
        aggro = function(self.c, 'int AW_CombatAggro(edict_t *e,const aw_fighter_t *sheet,const char *layout,'
                                 'int disposition,int *rating,float *distance) {')
        self.assertLess(aggro.index('if(AW_CombatCannotFight(sheet,AW_ActorStationary(e))){passive_aggro++;return 0;}'),
                        aggro.index('AW_CombatEngage(e,&f,layout)'))
        engage = function(self.c, 'int AW_CombatEngage(edict_t *e,const aw_fighter_t *fighter,const char *layout) {')
        order = [engage.index(s) for s in (
            'passive=!engage_dead && AW_CombatCannotFight(&start,AW_ActorStationary(e));',
            'if(!engage_dead && !passive && !AW_CombatHostiles())begin_encounter();',
            's->passive=(unsigned char)passive;', 'if(!passive)voice(e,AW_VOICE_START);')]
        self.assertEqual(order, sorted(order))
        # no hostile, no target, no think of the fight, no combat state but its idle and its death
        self.assertIn('!slots[i].target_num && !slots[i].passive)n++;', function(self.c, 'int AW_CombatHostiles(void) {'))
        self.assertIn('*fights_player=s && !s->f.dead && !s->target_num && !s->passive;',
                      function(self.c, 'edict_t *AW_CombatTargetOf(edict_t *e,int *fights_player) {'))
        phys = function(self.c, 'void AW_CombatPhysics(void) {')
        self.assertLess(phys.index('if(s->passive){s->f.knocked=0;s->f.staggered=0;s->f.attacking=0;passive_frames++;}'),
                        phys.index('think(s,v?v->e:p,dt)'))
        self.assertIn('if(s->passive && !(state==S_DEAD || (state==S_CHASE && group==G_IDLE))){passive_states++;return;}',
                      function(self.c, 'static void set_state(slot_t *s,int state,int group) {'))
        against = function(self.c, 'int AW_CombatEngageAgainst(edict_t *e,const aw_fighter_t *a,edict_t *v,'
                                   'const aw_fighter_t *b) {')
        self.assertIn('if(se->passive)se->target_num=0;', against)
        self.assertIn('if(sv_->passive)sv_->target_num=0;', against)

    def test_one_console_line_for_every_move_into_combat(self):
        engage = function(self.c, 'int AW_CombatEngage(edict_t *e,const aw_fighter_t *fighter,const char *layout) {')
        self.assertEqual(engage.count('if(readout.value)Con_Printf('), 1)   # one line, the actor's level and seed kept
        self.assertIn('started by %s; target %s', engage)
        for cause in ("the player's blow", "the player's shot", "the player's harmful spell", 'on sight'):
            self.assertIn('"%s' % cause, self.c)
        for cause in ('its conversation', 'a crime it saw or suffered', 'a kept StartCombat order, taken up now',
                      'a fight kept on the change list, resumed', 'it joins a fight'):
            self.assertIn('AW_CombatEngageCause("%s' % cause, self.h)
        host = function(self.h, 'static void host_combat(int instance,int target,int verb,int other){')
        self.assertLess(host.index('if(combat_cause)combat_cause(instance,a);'), host.index('fight_order(a,e,NULL,NULL);'))
        self.assertIn("script %.39s's StartCombat (run on ref %lu, the actor ref %lu)", self.h)
        self.assertIn('combat_cause=script_cause;', function(self.h, 'void AW_MwscriptInit(void){'))

    def test_the_scripts_health_reaches_the_slot(self):
        # LorkhanHeart's SetHealth 5000 every frame: the record from the slot's sheet, the set, the sheet from the record
        host = function(self.h, 'static aw_mwcell_t host_actor(int instance,int target,int verb,int stat,aw_mwcell_t value){')
        # (since v0.0.74 a read writes nothing: the sheet onto the record only for a change, ACTOR-HEALTH-STATES-74)
        order = [host.index(s) for s in ('f=fighter_of(e);', 'from_fighter(a,f);',
                                          'if(verb==AWV_SET)AW_ActorSetStat(a,stat,v);', 'to_fighter(a,f);')]
        self.assertEqual(order, sorted(order))
        self.assertIn('AW_ActorRecordToSheet(a,f);',
                      function(self.h, 'static void to_fighter(const aw_actor_t *a,aw_fighter_t *f){'))
        self.assertIn('f->health=a->dyn_cur[0];f->health_max=a->dyn_base[0];',
                      (SRC / 'aw_actorhealth.c').read_text(encoding='utf-8'))
        # its health and death reach its record while no one fights the player: since v0.0.74 every fight every frame,
        # whoever it is against (ACTOR-HEALTH-STATES-74 H1; tests/test_fight_sheet.py)
        sync = function(self.h, 'static void actors_from_fights(void){')
        self.assertNotIn('AW_CombatHostiles()', sync)
        self.assertIn('AW_ActorSheetStore(e,f);', sync)

    def test_the_world_stage_header_is_untouched(self):
        header = (SRC / 'aw_combat.h').read_text(encoding='utf-8', errors='replace')
        for name in ('AW_CombatCannotFight', 'AW_CombatEngageCause', 'AW_CombatPassives'):
            self.assertNotIn(name, header)


if __name__ == '__main__':
    unittest.main()
