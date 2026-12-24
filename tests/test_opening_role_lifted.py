# SPDX-License-Identifier: GPL-3.0-only
"""OPENING-SHIP-DOCK-ACTORS-ROLE-EXCLUDED-69: a person with a part in the opening (the prison ship's and the dock's
five) shows its name, greets and speaks idle lines by its record and gets the engage check like anyone. Only the use
key stays refused for it, as in the original, where each of their scripts reads OnActivate and returns. Read from the
engine's source."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


def strip_comments(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


class OpeningRoleLiftedTests(unittest.TestCase):
    def test_the_idle_think_no_longer_ends_at_the_role(self):
        qc = strip_comments((ROOT / 'engine/aga/qc/world.qc').read_text(encoding='utf-8'))
        idle = qc[qc.index('void() aw_npc_idle = {'):qc.index('float(entity actor) aw_npcfloor')]
        self.assertIn('if (aw_player == world) return;', idle)
        self.assertNotIn('self.aw_intro_role) return;', idle)
        # the greeting and the idle line are reached by a person with a role
        self.assertIn('aw_bark(self,3,0.15);', idle)
        self.assertIn('aw_greet(self,aw_player,1);', idle)
        # a scripted walk is never turned toward the player by the greeting's facing
        self.assertIn('if (time < self.aw_face_until && !(self.aw_intro_role && self.aw_moving)) {', idle)

    def test_the_use_key_stays_refused_as_their_scripts_refuse_it(self):
        qc = strip_comments((ROOT / 'engine/aga/qc/world.qc').read_text(encoding='utf-8'))
        use = qc[qc.index('void() aw_interact = {'):qc.index('void() worldspawn = {')]
        self.assertIn('!npc.aw_intro_role', use)
        talk = strip_comments((SRC / 'aw_talk.c').read_text(encoding='latin-1'))
        self.assertIn('!number(e,"aw_intro_role")', talk)

    def test_the_name_shows(self):
        scene = strip_comments((SRC / 'aw_scene.c').read_text(encoding='latin-1'))
        hint = scene[scene.index('static const char *npc_hint(void)'):scene.index('int (*aw_cstrip_open_now)(void);')]
        self.assertNotIn('aw_intro_role', hint)
        self.assertIn('return pr_strings+e->v.netname;', hint)

    def test_the_engage_check_but_never_a_walking_package(self):
        amb = strip_comments((SRC / 'aw_ambient.c').read_text(encoding='latin-1'))
        scan = amb[amb.index('static void scan(edict_t *p)'):amb.index('static const aw_skel_table_t *table_of(')]
        self.assertIn('if(ref<=0){slot_of[i]=0;continue;}', scan)
        # a role goes to the standing slot (the engage check alone), whatever row its reference has
        self.assertIn('if(field(e,"aw_intro_role",0) || !find_actor(e,&r)){', scan)
        self.assertIn('slot_t *s=aggro_on?start(e,NULL):NULL;', scan)
        # nor its record's package list (ACTOR-PACKAGES-NOT-HELD-66, since v0.0.69): the opening moves it
        self.assertNotIn('field(e,"aw_intro_role",0)){slot_of[i]=0;continue;}', scan)
        role_held = scan.index('if(!field(e,"aw_intro_role",0)){')
        self.assertLess(role_held, scan.index('int count=seq_find(e,&first);'))
        self.assertLess(scan.index('seq_begin(s,first,count);continue;'),
                        scan.index('if(field(e,"aw_intro_role",0) || !find_actor(e,&r)){'))

    def test_none_of_the_five_can_start_a_fight_during_character_creation(self):
        """The engage rule (OpenMW mechanicsmanagerimp.cpp isAggressive; aw_combat_rules.c AW_CombatFightRating):
        Fight + int(iFightDistanceBase - fFightDistanceMultiplier x distance + (50 - disposition) x fFightDispMult),
        a fight from 100. The game's settings and the five records' Fight are in the repository's and the build's
        tables; the highest is the deck guard's 70. This fails if any of them could reach 100 at a distance over 0,
        and if the engine's hold for them during character creation goes."""
        base, per_unit, disp_mult = 20, 0.005, 0.2          # the masters' game settings (id1/combat/settings.txt)
        fights = {'chargen name': 30, 'chargen boat guard 2': 40, 'chargen boat guard 3': 40,
                  'chargen boat guard 1': 70, 'chargen dock guard': 40}   # the records' fight values (combat/actors.txt)

        def rating(fight, disposition, distance):
            return fight + int(base - per_unit * distance + (50.0 - disposition) * disp_mult)

        for ident, fight in fights.items():
            worst = max(rating(fight, disposition, distance) for disposition in range(0, 101)
                        for distance in (1, 4, 30, 180, 1000))
            self.assertLess(worst, 100, ident)
        self.assertEqual(rating(70, 0, 1), 99)              # the deck guard at his worst: one short
        # the engine's rule is this formula
        rules = strip_comments((SRC / 'aw_combat_rules.c').read_text(encoding='latin-1'))
        self.assertIn('return fight+(int)(distance_bias(a,distance)+(50.0f-(float)disposition)*a->fFightDispMult);', rules)
        self.assertIn('return a->iFightDistanceBase-a->fFightDistanceMultiplier*distance;', rules)
        # and the hold: no fight from this check for a person with a part while character creation runs
        amb = strip_comments((SRC / 'aw_ambient.c').read_text(encoding='latin-1'))
        aggro = amb[amb.index('static void aggro(slot_t *s) {'):]
        hold = aggro.index('if(AW_StoryRestricted() && field(s->e,"aw_intro_role",0))return;')
        self.assertLess(hold, aggro.index('AW_CombatAggro('))
        self.assertLess(hold, aggro.index('st.aggro_checks++;'))

    def test_no_greeting_or_idle_line_over_a_line_of_the_opening(self):
        pr = strip_comments((SRC / 'pr_cmds.c').read_text(encoding='latin-1'))
        holds = pr[pr.index('static int opening_line_holds(edict_t *actor)'):pr.index('static void PF_aw_bark(void)')]
        self.assertIn('"aw_intro_role"', holds)
        self.assertIn('AW_SpeechRemaining()>0', holds)
        bark = pr[pr.index('static void PF_aw_bark(void)'):pr.index('static void PF_aw_glut_prep(void)')]
        self.assertIn('if(opening_line_holds(G_EDICT(OFS_PARM0))){G_FLOAT(OFS_RETURN)=0;return;}', bark)
        say = pr[pr.index('static void PF_aw_glut_say(void)'):pr.index('static void PF_aw_glut_text(void)')]
        self.assertIn('if(opening_line_holds(e)){G_FLOAT(OFS_RETURN)=0;return;}', say)


if __name__ == '__main__':
    unittest.main()
