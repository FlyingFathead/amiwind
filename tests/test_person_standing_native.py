# SPDX-License-Identifier: GPL-3.0-only
"""A person's GetDisposition and its own reputation (MWSCRIPT-REPUTATION-DISPOSITION-PARTIAL-68).

GetDisposition on a person returns its derived disposition toward the player, as OpenMW 0.53
apps/openmw/mwscript/statsextensions.cpp OpGetDisposition 777-789 does (MechanicsManager::getDerivedDisposition,
mwmechanics/mechanicsmanagerimp.cpp 475-560: the own disposition and the crime's temporary change, the race, the
player's modified Personality, the faction reaction by rank, the bounty, a disease, a drawn weapon, a Charm; held to
0 .. 100), and 0 on anything that is not a person. The engine returned the record's own disposition (aw_mwhost.c
host_actor: AW_ActorStat), so the console's "arrille->GetDisposition" and the conversation's bar (the barter window's
"disposition D") agreed only when every other term was 0.

ModReputation, SetReputation and GetReputation on a person act on that person's own reputation, as OpenMW 0.53
mwscript/dialogueextensions.cpp 202-239 (on the reference's NpcStats; a dialogue result's implicit reference is the
speaker: Ingwold's greeting "modReputation 1" raises his own), held to 0 .. 255 (mwmechanics/npcstats.cpp
setReputation) and saved with the game (components/esm3/npcstats.cpp REPU); the persuasion ratings read it
(mechanicsmanagerimp.cpp 47-76). The engine did nothing on a person's Set and ModReputation and read the record's
value. The masters: Morrowind.esm 15 scripts and 216 dialogue results call ModReputation (all on the player but one
result, Ingwold's "Greeting 5" line, INFO 2520856961659030093), Tribunal and Bloodmoon one script each (EndGame) and
3 results; no master calls SetReputation or GetReputation; 47 lines test the speaker's Reputation and 37 the player's.

The fixture (tests/aga_person_standing_test.c) runs the script host's own code cut out of aw_mwhost.c as it is, over
the live actor records of a table the builder's own writer made, the world change list and its codec, and the
dialogue rule (aw_dial.c). Before this change aw_mwhost.c had none of these functions: the cut fails on it."""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'

HEADS = ('static int disposition_key_ok(uint32_t ref){',
         'static void disposition_keep(aw_actor_t *a){',
         'static aw_actor_t *disposition_restore(aw_actor_t *a){',
         'static int disposition_kept(unsigned long reference,int base){',
         'static void reputation_fact(uint32_t reference,char id[32]){',
         'static int person_reputation(const aw_actor_t *a){',
         'static int person_reputation_set(const aw_actor_t *a,int value){',
         'static void reputation_forget(uint32_t key){',
         'static int disposition_derived(const aw_actor_t *a){')


def cut(text, head):
    """HEAD's function, from its head to its closing brace, as the engine has it."""
    start = text.index(head)
    depth, at = 0, text.index('{', start)
    while True:
        depth += {'{': 1, '}': -1}.get(text[at], 0)
        at += 1
        if not depth:
            return text[start:at]


def host():
    return (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')


def person_slice():
    text = host()
    return '\n'.join(cut(text, head) for head in HEADS) + '\n'


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class PersonStandingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import test_actorstate
        from test_aga_native_source import NativeSourceTests
        _, raw, _ = test_actorstate.build()
        with tempfile.TemporaryDirectory(prefix='aw-person-standing-') as tmp:
            tmp = Path(tmp)
            (tmp / 'a.awm').write_bytes(raw)
            (tmp / 'person_slice.c').write_text(person_slice(), encoding='utf-8')
            out = tmp / 'out.txt'
            case = cls('test_get_disposition_is_the_derived_one')
            NativeSourceTests.compile_run(
                case, 'aga_person_standing_test.c',
                [SRC / 'aw_actorstate.c', SRC / 'aw_ledger.c', SRC / 'aw_ledger_drops.c', SRC / 'aw_dial.c'],
                cflags=['-Wall', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I' + str(tmp)],
                arguments=[str(out), str(tmp / 'a.awm')])
            cls.out = out.read_text(encoding='ascii').splitlines()

    def line(self, head):
        return next((l[len(head) + 1:] for l in self.out if l.startswith(head + ' ')), '(no line %s)' % head)

    # The figures: own 40 (Fixed) and 60 (Auto) + fDispRaceMod 5 (the player's race is theirs) + fDispPersonalityMult
    # 0.5 x (Personality 30 - fDispPersonalityBase 50); the record's own value alone was 40 and 60
    def test_get_disposition_is_the_derived_one(self):
        self.assertIn('done', self.out)
        self.assertEqual(self.line('start'), 'fixed 35 auto 55 rat 0')

    def test_every_term_counts(self):
        self.assertEqual(self.line('charm'), 'fixed 55 auto 55 rat 0')            # a Charm of 20 on Fixed
        self.assertEqual(self.line('bad'), 'fixed 10 auto 30 rat 0')              # bounty 1000 x 0.01, drawn, diseased
        self.assertEqual(self.line('crime'), 'fixed 15 auto 35 rat 0')            # the crime's temporary -20
        self.assertEqual(self.line('other-race'), 'fixed 30 auto 50 rat 0')
        self.assertEqual(self.line('personality'), 'fixed 60 auto 80 rat 0')      # a modified Personality of 80

    def test_held_to_0_and_100(self):
        self.assertEqual(self.line('bounds'), 'fixed 100 auto 0 rat 0')           # own 120 and -75

    def test_figures_match_the_mirror(self):
        sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
        import dialogue_lut as D
        table = {'settings': {'fFatigueBase': 1.25, 'fFatigueMult': 0.5, 'fDispRaceMod': 5.0,
                              'fDispPersonalityMult': 0.5, 'fDispPersonalityBase': 50.0, 'fDispFactionMod': 3.0,
                              'fDispFactionRankBase': 1.0, 'fDispFactionRankMult': 0.5, 'fDispCrimeMod': 0.01,
                              'fDispDiseaseMod': -10.0, 'fDispWeaponDrawn': -5.0}, 'factions': [], 'reactions': []}
        rows = {'start': dict(), 'charm': dict(charm=20.0), 'bad': dict(bounty=1000, diseased=True, weapon_drawn=True),
                'crime': dict(crime=-20), 'other-race': dict(same_race=False), 'personality': dict(personality=80)}
        for name, k in rows.items():
            got = []
            for own, who in ((40, 'fixed'), (60, 'auto')):
                got.append(D.derived_disposition(table, own + k.get('crime', 0), k.get('same_race', True),
                                                 k.get('personality', 30), k.get('bounty', 0), None, {},
                                                 diseased=k.get('diseased', False),
                                                 weapon_drawn=k.get('weapon_drawn', False),
                                                 charm=k.get('charm', 0.0) if who == 'fixed' else 0.0))
            self.assertEqual(self.line(name), 'fixed %d auto %d rat 0' % tuple(got), name)

    def test_a_persons_reputation_is_its_own_and_changes(self):
        self.assertEqual(self.line('rep-start'), 'fixed 1 auto 0 rat -1 made 0')    # the records'; a creature none
        self.assertEqual(self.line('rep-changes'), '1 1 0 1')
        self.assertEqual(self.line('rep-set'), 'fixed 2 auto 255 rat -1 made 9')    # +1; 300 held to 255
        self.assertEqual((self.line('rep-mod'), self.line('rep-low')), ('1', 'fixed 2 auto 0 rat -1 made 9'))
        self.assertEqual(self.line('rep-facts'), '2')                              # Auto back at its own: no fact

    def test_it_is_kept_saved_and_reset_at_new_game(self):
        self.assertEqual(self.line('rep-kept'), 'fixed 3 auto 7 rat -1 made 9')
        self.assertEqual(self.line('rep-forget'), 'fixed 3 auto 7 rat -1 made 0')  # the placed key came free
        self.assertEqual(self.line('rep-pool'), 'fixed 3 auto 7 rat -1 made 0')    # the record pool let them go
        self.assertEqual(self.line('rep-fresh'), 'fixed 1 auto 0 rat -1 made 0')   # a restart before the load
        self.assertEqual((self.line('rep-load'), self.line('rep-loaded')), ('1', 'fixed 3 auto 7 rat -1 made 0'))
        self.assertEqual(self.line('rep-newgame'), 'fixed 1 auto 0 rat -1 made 0')

    def test_a_freed_key_forgets_it(self):
        forget = cut(host(), 'static void key_forget(uint32_t key){')
        self.assertIn('reputation_forget(key);', forget)

    def test_the_host_uses_them(self):
        text = host()
        actor = cut(text, 'static aw_mwcell_t host_actor(int instance,int target,int verb,int stat,aw_mwcell_t value){')
        self.assertIn('else if(stat==AWA_DISPOSITION)out.i=(int32_t)disposition_derived(r);', actor)
        start = text.index('case AWF_GETREPUTATION:case AWF_SETREPUTATION:case AWF_MODREPUTATION:')
        calls = text[start:text.index('case AWF_GETPCRANK:', start)]
        self.assertIn('int now=person_reputation(a);', calls)
        self.assertIn('person_reputation_set(a,function==AWF_SETREPUTATION?value:now+value)', calls)
        self.assertNotIn('result->i=b.reputation;', calls)
        persons = cut(text, 'int AW_MwscriptPersons(')
        self.assertIn('person_reputation(a)', persons)
        self.assertNotIn('npc->reputation=(float)b.reputation;', persons)
        window = (SRC / 'aw_dialwin.c').read_text(encoding='utf-8', errors='replace')
        self.assertIn('return AW_DialDisposition(&table,f,1);', cut(window, 'int AW_DialWindowDerived('))


if __name__ == '__main__':
    unittest.main()
