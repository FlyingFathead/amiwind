# SPDX-License-Identifier: GPL-3.0-only
"""A summoned creature takes its summoner's foes (SUMMONED-CREATURES-62, COMBAT-SUMMON-ALLY-62; engine aw_summon.h,
aw_summon_rules.c, aw_mwhost.c summons_fight, summon_hit_attempt and summon_friendly_blow, aw_combat.c
aw_combat_hit_attempt and aw_combat_friendly_blow; docs/MAGIC_EFFECTS.md "Summoning").

The rule is OpenMW 0.53's (read, not copied): a summon follows its summoner (apps/openmw/mwmechanics/summoning.cpp
126-128) and so sides with it; an actor keeps the first one it struck or was struck by as its hit attempt actor
(apps/openmw/mwclass/npc.cpp onHit 699-712), dropped when that one is gone, dead, in no fight or out of range
(apps/openmw/mwmechanics/actors.cpp 1553-1589); a summon fights its summoner's hit attempt actor at once and one its
summoner fights once it sees and notices it, never its summoner (actors.cpp engageCombat 618-803); the player's blows on
his own summon while it fights no one are friendly hits until the fourth (combat.cpp friendlyHit 783-804). The rules run
natively (tests/aga_summon_test.c); here the engine's wiring: where the hit attempts are reported, where the summons
take their foes, the NPCs' own summons, the friendly hits, the New Game reset and the build's file lists.
"""
import json
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'src', ROOT / 'tools', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
NATIVE = os.name != 'nt' and shutil.which('cc')


def code(name):
    return (SRC / name).read_text(encoding='utf-8', errors='replace')


def body(text, start, end):
    """The text from START up to END (both must be there)."""
    i = text.index(start)
    return text[i:text.index(end, i + len(start))]


@unittest.skipUnless(NATIVE, 'needs a C compiler')
class Rules(unittest.TestCase):
    def test_the_foe_the_records_and_the_friendly_hits(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_summon_test.c', [SRC / 'aw_summon_rules.c'], cflags=UBSAN)


class HitAttempts(unittest.TestCase):
    """npc.cpp onHit: every blow, shot or harmful spell that reaches its victim, a hit or a miss, is reported."""

    def test_the_combat_layer_reports_each_one(self):
        combat = code('aw_combat.c')
        self.assertIn('void (*aw_combat_hit_attempt)(struct edict_s *attacker,struct edict_s *victim);', combat)
        self.assertNotIn('aw_combat_hit_attempt', code('aw_combat.h'))     # the CHIM world's key stays as it is
        self.assertNotIn('aw_combat_friendly_blow', code('aw_combat.h'))
        # an actor's blow on the player and on an actor: after the reach test, before the swing's roll
        npc = body(combat, 'static void npc_strike(slot_t *s,edict_t *p) {', 'you.staggered=0;')
        self.assertLess(npc.index('if(gap>reach'), npc.index('aw_combat_hit_attempt(s->e,p);'))
        actor = body(combat, 'static void npc_strike_actor(slot_t *s,slot_t *v) {', 'AW_CombatSwingClaws(')
        self.assertLess(actor.index('if(gap>reach'), actor.index('aw_combat_hit_attempt(s->e,v->e);'))
        # the shots: an actor's on the player and on an actor, the player's on an actor
        self.assertIn('aw_combat_hit_attempt(s->e,p);', body(combat, 'static void shot_hit(slot_t *s,edict_t *p,',
                                                             'shot_swing('))
        self.assertIn('aw_combat_hit_attempt(s->e,v->e);', body(combat, 'static void shot_hit_actor(slot_t *s,',
                                                                'shot_swing('))
        self.assertIn('aw_combat_hit_attempt(p,t);', body(combat, 'static void player_shot_hit(edict_t *p,',
                                                          'shot_swing('))
        # the player's blow: at the moment OnPCHitMe is set (an attempt in reach)
        strike = body(combat, 'static void player_strike(edict_t *p) {', 'AW_CombatSwingClaws(')
        self.assertLess(strike.index('if(aw_combat_pc_hit)aw_combat_pc_hit(t);'),
                        strike.index('if(aw_combat_hit_attempt)aw_combat_hit_attempt(p,t);'))
        # a harmful spell: where it lands, its caster on the one it landed on (spelleffects.cpp 365-368), never on the
        # caster itself (367: target != caster; SPELL-EFFECTS-57: its own effects a Reflect sent back)
        land = body(code('aw_mwhost.c'), 'int AW_MwscriptLandFrom(edict_t *caster,', 'AW_MwvmStateChanged();\n')
        self.assertIn('if(harmful && !own)summon_hit_attempt(caster?caster:sv_player,on_player?sv_player:target);', land)

    def test_the_records(self):
        host = code('aw_mwhost.c')
        hit = body(host, 'static void summon_hit_attempt(edict_t *attacker,edict_t *victim){', '\n}\n')
        # a blow counts when the attacker is the player or fights the victim; the player's record and an NPC summoner's
        self.assertIn('counts=attacker==sv_player || (victim==sv_player?pl:t==victim);', hit)
        self.assertIn('AW_SummonHitNote(&summon_player_hit,a,counts)', hit)
        self.assertIn('AW_SummonHitNote(&summon_player_hit,v,counts)', hit)
        self.assertIn('AW_SummonHitNote(&s->hit,a,counts)', hit)
        self.assertIn('AW_SummonHitNote(&s->hit,v,counts)', hit)
        self.assertIn('aw_combat_hit_attempt=summon_hit_attempt;aw_combat_friendly_blow=summon_friendly_blow;', host)
        stays = body(host, 'static int summon_hit_stays(edict_t *owner,edict_t *x){', '\n}\n')
        self.assertIn('return AW_SummonHitKept(', stays)


class Foes(unittest.TestCase):
    def test_the_summons_take_their_summoners_foes(self):
        host = code('aw_mwhost.c')
        fight = body(host, 'static void summons_fight(double dt){', '\n}\n')
        self.assertIn('how=AW_SummonFoe(&v,&foe);', fight)
        # the player's summon: his hit attempt record; an NPC's: its own, and the one the NPC fights
        self.assertIn('if(s->owner==AW_ACTOR_PLAYER_REF)v.hit=summon_player_hit;', fight)
        self.assertIn('v.target=summon_ref_of(t);', fight)
        # the hit attempt actor at once; only the one the summoner fights waits for sight and notice (actors.cpp 798)
        self.assertIn('if(how==AW_SUMMON_ON_SIGHT && (!AW_CrimeSight(e,x) || !detected(e,x)))continue;', fight)
        self.assertNotIn('how==AW_SUMMON_AT_ONCE && (!AW_CrimeSight', fight)
        self.assertIn('if(!x || x==e || x==o)continue;', fight)              # never itself or its summoner
        self.assertIn('v.calm=(ai_effects_edict(e,mod)&AW_AI_FX_CALM)!=0;', fight)
        # four times a second while a summon stands
        tick = body(host, 'void AW_MwscriptTick(', 'join_fights(dt);')
        self.assertIn('if(standing)summons_fight(dt);', tick)
        self.assertIn('#define SUMMON_FOE_SECONDS 0.25', host)
        # the fight starts as an ally's join does, with the console's cause
        join = body(host, 'static int summon_join(edict_t *e,edict_t *x,const char *why){', '\n}\n')
        self.assertIn('AW_CombatEngageAgainst(e,&sheet,x,b)', join)
        self.assertIn('AW_CombatEngageCause(why);', join)

    def test_the_allies_join_leaves_the_summons_to_their_rule(self):
        # join_fights' follower rule takes anyone fighting the player on sight: a summon takes its summoner's foes by
        # its own rule instead (summons_fight)
        join = body(code('aw_mwhost.c'), 'static void join_fights(float dt){', '\n}\n')
        self.assertIn('if(r>=AW_ACTORS_SUMMONED && r<AW_ACTORS_SUMMONED+AW_ACTORS_SUMMONED_SLOTS)continue;', join)
        self.assertLess(join.index('AW_ACTORS_SUMMONED_SLOTS)continue;'), join.index('leader=AW_AmbientLeaderOf(e);'))

    def test_an_npcs_summon(self):
        host = code('aw_mwhost.c')
        tick = body(host, 'static void summons_tick(void){', '\n}\n')
        self.assertNotIn('fx.owner!=AW_ACTOR_PLAYER_REF || !AW_EffectSummon', tick)   # the player's alone before
        self.assertIn('summons[i].owner==fx.owner', tick)
        self.assertIn('used>=SUMMONS-2', tick)                               # two slots kept for the player's own
        self.assertIn('if(!AW_EffectsHasOn(s->owner,s->effect))', tick)
        self.assertIn('AW_EffectsEnd(NULL,s->owner,s->effect);', tick)
        spawn = body(host, 'static int summon_spawn(summon_t *s){', '\n}\n')
        self.assertIn('yaw=o==sv_player?o->v.v_angle[1]:o->v.angles[1];', spawn)
        self.assertIn('aw_mwscript_follow(e,o,0,NULL);', spawn)


class FriendlyHits(unittest.TestCase):
    def test_the_players_blows_and_spells_on_his_own_summon(self):
        combat = code('aw_combat.c')
        strike = body(combat, 'static void player_strike(edict_t *p) {', 's=t?slot_of(t):NULL;')
        # before the assault and the fight's start
        self.assertLess(strike.index('aw_combat_friendly_blow(t,gap<=reach)'), strike.index('aw_combat_assault(t)'))
        spell = body(combat, 'int AW_CombatSpellHit(edict_t *e,float health,int harmful) {', 'if(s->f.dead)return 1;')
        self.assertLess(spell.index('if(!dead && aw_combat_friendly_blow && aw_combat_friendly_blow(e,1))'),
                        spell.index('aw_combat_assault(e)'))
        # a shot is never friendly (npc.cpp 692)
        self.assertNotIn('aw_combat_friendly_blow', body(combat, 'static void player_shot_hit(edict_t *p,', '\n}\n'))
        friendly = body(code('aw_mwhost.c'), 'static int summon_friendly_blow(edict_t *victim,int reached){', '\n}\n')
        self.assertIn('s->owner!=AW_ACTOR_PLAYER_REF', friendly)
        self.assertIn('friendly=AW_SummonFriendlyHit(0,&s->friendly);', friendly)


class Lifecycle(unittest.TestCase):
    def test_new_game_and_the_status(self):
        host = code('aw_mwhost.c')
        reset = body(host, 'void AW_MwscriptNewGameReset(void){', '\n}\n')
        self.assertIn('memset(summons,0,sizeof(summons));summon_player_hit=0;summon_player_hit_num=0;', reset)
        self.assertIn('Summons\' foes: %lu taken at once', host)
        self.assertIn('Con_Printf("Summon: %s (effect %d, reference %lu) by %s.\\n"', host)

    def test_the_build_lists_the_files(self):
        self.assertIn('aw_summon_rules.c', (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8'))
        shipped = set(json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')))
        for path in ('engine/aga/src/aw_summon.h', 'engine/aga/src/aw_summon_rules.c', 'tests/aga_summon_test.c',
                     'tests/test_summon_fight.py', 'tests/macros/mechanics/spell-effects/summon_takes_attacker.awdbg'):
            self.assertIn(path, shipped)

    def test_the_parity_rows(self):
        evidence = json.loads((ROOT / 'config' / 'magic-parity-evidence.json').read_text(encoding='utf-8'))
        rows = {k: v for k, v in evidence['effects'].items() if k.startswith('Summon')}
        self.assertEqual(len(rows), 22)
        for key, row in rows.items():
            self.assertFalse([g for g in row.get('gaps', []) if g.get('register') == 'COMBAT-SUMMON-ALLY-62'], key)
            self.assertIn('test_the_foe_the_records_and_the_friendly_hits', [t['test'] for t in row['tests']], key)


if __name__ == '__main__':
    unittest.main()
