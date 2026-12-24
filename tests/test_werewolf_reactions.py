# SPDX-License-Identifier: GPL-3.0-only
"""The people's reactions to a werewolf, in every place of the game (v0.0.71: WEREWOLF-FORM-NO-REACTION-71).

Rules from OpenMW 0.53 (read, not copied):
  mwmechanics/combat.cpp isAggressive 632-646: a person's Fight rating toward a target in werewolf form, or toward the
    player while the global PCKnownWerewolf is set, gains iWerewolfFightMod (100 in Tribunal's and Bloodmoon's masters):
    every person who sees a werewolf attacks it, in a town, a room, the wilderness, Mournhold or Solstheim alike;
  mwmechanics/aicombataction.cpp vanillaRateFlee 473-481: a person below iWereWolfLevelToAttack (20) fighting a werewolf
    rates iWereWolfFleeMod (100) and flees (aw_combat.c, in place since ACTOR-MECHANICS-USE-STATS-66 row 16);
  mwmechanics/actors.cpp updateCrimePursuit 1164-1167: no crime pursuit and no arrest talk while the player is a
    werewolf; engageCombat 765-790: a guard joins against a character in werewolf form in a fight;
  mwmechanics/mechanicsmanagerimp.cpp setWerewolf 1966-1976: a witness of the change shows sWerewolfAlarmMessage and
    makes the player known; one with an Alarm above 0 reports it (iWereWolfBounty).

The behaviour is proven natively: tests/aga_combat_rules_test.c (the rating with the werewolf's Fight;
test_combat.CombatNativeTests) and tests/aga_crime_glue_test.c section (e) (a werewolf seen and reported is neither
pursued nor talked to, and is arrested again in his own form; test_crime.CrimeNativeTests). Here the wiring those
fixtures cannot reach. Each test fails on the engine before:
  - no aggression rating ever added iWerewolfFightMod (in no engine or builder file before v0.0.71), and the ambient
    tables cut every actor whose Fight could not reach 100 for good: nobody attacked a werewolf, nobody fled;
  - REGRESSION since 5328203f9 (v0.0.69, the witnesses' bounty): with the reported 1000 a guard on sight pursued the
    werewolf and opened the arrest talk, whose prisoner-state greeting paid the fine (the crime level read 0);
  - the builder never wrote sWerewolfAlarmMessage, iWereWolfBounty, fWereWolfHealth, fCombatDistanceWerewolfMod nor
    iWerewolfFightMod into the image, though the engine read the first four since v0.0.68 and v0.0.69."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))     # src before tools (TEST-WORKER-SYSPATH-32)


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def body(text, head):
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


class WerewolfAttackOnSight(unittest.TestCase):
    def test_the_rule_and_its_setting(self):
        rules = code('aw_combat_rules.c')
        self.assertIn('return attacker_npc && (target_werewolf || target_known)?mod:0;',
                      body(rules, 'int AW_CombatWerewolfFightMod('))
        were = (SRC / 'aw_combat_were.h').read_text(encoding='utf-8')
        self.assertIn('#define AW_WERE_FIGHT_MOD_DEFAULT 100.0f', were)
        self.assertIn('int AW_CombatWerewolfFightAdd(int npc);', were)
        # kept out of aw_combat.h, which the CHIM world stage keys
        header = (SRC / 'aw_combat.h').read_text(encoding='utf-8')
        for name in ('AW_CombatWerewolfFightAdd', 'AW_CombatWerewolfFightMod', 'aw_combat_known_werewolf'):
            self.assertNotIn(name, header)
        combat = code('aw_combat.c')
        load = body(combat, 'int AW_CombatSettingsLoad(void) {')
        self.assertIn('if(!Q_strcasecmp(name,"iWerewolfFightMod"))were_fight_mod=value;', load)
        self.assertIn('were_fight_mod=AW_WERE_FIGHT_MOD_DEFAULT;', load)
        add = body(combat, 'int AW_CombatWerewolfFightAdd(int npc) {')
        self.assertIn('aw_move_werewolf', add)
        self.assertIn('aw_combat_known_werewolf && aw_combat_known_werewolf()', add)

    def test_every_rating_against_the_player_adds_it(self):
        combat = code('aw_combat.c')
        aggro = body(combat, 'int AW_CombatAggro(edict_t *e,const aw_fighter_t *sheet,const char *layout,int disposition,')
        self.assertIn('were=sheet->creature?0:AW_CombatWerewolfFightAdd(1);', aggro)
        self.assertIn('r=AW_CombatFightRating(&aw_combat_ai,sheet->fight,disposition,d)+were;', aggro)
        host = code('aw_mwhost.c')
        witness = body(host, 'static int crime_witness(edict_t *e,aw_crime_witness_t *w){')
        self.assertIn('+AW_CombatWerewolfFightAdd(1)>=100', witness)          # isAggressive of the crime rules
        pair = body(host, 'static int speaker_pair(const aw_glut_cond_t *c,unsigned fn,long *out){')
        self.assertIn('AW_CombatWerewolfFightAdd(1);', pair)                  # the dialogue's ShouldAttack
        self.assertIn('aw_combat_known_werewolf=pc_known_werewolf;', host)
        known = body(host, 'static int pc_known_werewolf(void){')
        self.assertIn('if(!global_names || global_count!=AW_MwvmGlobalCount())return 0;', known)   # never a file read
        self.assertNotIn('global_names_load', known)
        self.assertIn('"pcknownwerewolf"', body(host, 'static void claw_global_find(void){'))

    def test_the_world_checks_every_person_in_range(self):
        amb = code('aw_ambient.c')
        reach = body(amb, 'static int can_reach(const slot_t *s) {')
        self.assertIn('(npc?AW_CombatWerewolfFightAdd(1):0)>=100', reach)
        aggro = body(amb, 'static void aggro(slot_t *s) {')
        self.assertIn('if(!can_reach(s))return;', aggro)
        self.assertIn('were=npc?AW_CombatWerewolfFightAdd(1):0;', aggro)
        self.assertIn(',(float)Length(d)/AW_MOVE_UNIT_SCALE)+were<100)return;', aggro)
        # the Fight is kept whatever it is (no longer cut for good when it cannot reach 100 without the werewolf)
        self.assertIn('return (short)(fight>0?fight:1);', body(amb, 'static short fight_kept(int fight) {'))
        facts = body(amb, 'static void aggro_facts(slot_t *s) {')
        self.assertIn('if(npc && can_reach(s))AW_DialNpcPrepare(s->e,&s->disp);', facts)
        # an actor without a package, looked up before, gets its standing slot once the werewolf's Fight is in force,
        # a few a scan; a change of the werewolf's Fight tries them all again
        scan = amb[amb.index('static void scan(edict_t *p) {'):amb.index('static const aw_skel_table_t *table_of(')]
        self.assertIn('if(were!=were_seen){were_seen=were;memset(were_ref,0,sizeof(were_ref));}', scan)
        self.assertIn('if(were>0 && aggro_on && were_ref[i]!=ref && budget>0){', scan)
        self.assertIn('if(can_reach(s)){s->state=S_OFF;s->standing=1;st.standing++;st.were_standing++;}', scan)
        self.assertIn('#define WERE_STANDING_PER_SCAN 3', amb)
        self.assertIn('memset(were_ref,0,sizeof(were_ref));', body(amb, 'static void reset_all(void) {'))

    def test_guards_join_against_a_turned_character(self):
        j = body(code('aw_mwhost.c'), 'static void join_fights(float dt){')
        self.assertIn('((ff->creature && !fights[j].leader) || (!ff->creature && AW_MwscriptWerewolfNpc(f))) && alarm>0', j)


class WerewolfNotArrested(unittest.TestCase):
    def test_no_pursuit_and_no_arrest_talk_in_the_form(self):
        crime = code('aw_crime.c')
        sight = body(crime, 'static void guards_on_sight(void){')
        self.assertLess(sight.index('if(aw_move_werewolf){sight_werewolf++;return;}'), sight.index('aw_crime_pursue(e,1)'))
        pursue = body(crime, 'static void pursuers(void){')
        self.assertLess(pursue.index('if(aw_move_werewolf){pursue_werewolf++;continue;}'),
                        pursue.index('if(aw_crime_greet && aw_crime_greet(e)){'))
        # a character in werewolf form is no crime's victim (canCommitCrimeAgainst 1566; the argument was always 0)
        # (since v0.0.76 a vampire is no victim either, the argument after it: SPELL-EFFECTS-57)
        self.assertIn('aw_combat_werewolf && aw_combat_werewolf(victim),\n', body(crime, 'int AW_CrimeCanCommit(edict_t *victim){'))
        # the change's witnesses and bounty are kept as they were (setWerewolf 1966-1976)
        seen = body(crime, 'int AW_CrimeWerewolfSeen(void){')
        self.assertIn('if(reported){', seen)
        self.assertIn('AW_StandingModCrime(were_bounty);', seen)


class WerewolfSettingsInTheImage(unittest.TestCase):
    def test_the_builder_writes_the_forms_settings_and_texts(self):
        import prepare_combat as pc
        for name in ('iWerewolfFightMod', 'fCombatDistanceWerewolfMod', 'fWereWolfHealth', 'iWereWolfBounty'):
            self.assertIn(name, pc.WEREWOLF_SETTINGS)
            self.assertEqual(pc.ADDON_SETTINGS[name], 'Bloodmoon.esm')       # the last master wins in the game
        self.assertEqual(pc.ADDON_TEXTS, {'sWerewolfAlarmMessage': 'Bloodmoon.esm', 'sWerewolfRefusal': 'Bloodmoon.esm'})
        text = (ROOT / 'tools/prepare_combat.py').read_text(encoding='utf-8')
        self.assertIn("lines += ['text %s %s' % (name, texts[name]) for name in ADDON_TEXTS if name in texts]", text)
        # the add-on's text when Morrowind.esm has none, read from the master already loaded for the numbers
        kinds = {'GMST': {}}
        bloodmoon = {'GMST': {'swerewolfalarmmessage': [('STRV', b'You have been detected as a known werewolf.\0')],
                              'swerewolfrefusal': [('STRV', b'You cannot do this as a werewolf.\0')]}}
        loaded = {'Bloodmoon.esm': bloodmoon}
        self.assertEqual(pc.addon_texts(None, kinds, loaded),
                         {'sWerewolfAlarmMessage': 'You have been detected as a known werewolf.',
                          'sWerewolfRefusal': 'You cannot do this as a werewolf.'})
        self.assertEqual(pc.addon_texts(None, kinds, {'Bloodmoon.esm': {}}), {})   # no Bloodmoon: no line
        # the lines fit the engine's settings reader (127 characters a line)
        self.assertLessEqual(len('text sWerewolfAlarmMessage ') + 90, 127)
        crime = code('aw_crime.c')
        self.assertIn('if(!strncmp(line,"text sWerewolfAlarmMessage ",27))', crime)
        self.assertIn('else if(!Q_strcasecmp(name,"iWereWolfBounty") && value>=0)were_bounty=(int)value;', crime)

    def test_the_tests_and_docs_are_listed(self):
        files = (ROOT / 'tools/release-files.json').read_text(encoding='utf-8')
        self.assertIn('"tests/test_werewolf_reactions.py"', files)
        combat = (ROOT / 'docs/COMBAT.md').read_text(encoding='utf-8')
        self.assertIn('WEREWOLF-FORM-NO-REACTION-71', combat)


if __name__ == '__main__':
    unittest.main()
