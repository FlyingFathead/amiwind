# SPDX-License-Identifier: GPL-3.0-only
"""A script's Cast and ExplodeSpell by OpenMW 0.53's rules (MWSCRIPT-CAST-PARTIAL-68, v0.0.70; miscextensions.cpp OpCast
1260-1307 and OpExplodeSpell 1310-1349, aicast.cpp, spellcasting.cpp CastSpell::cast, spelleffects.cpp 445-459): every
Cast goes to the engine with the spell's actor-table row, the player's as the target too; the player as the caster
selects the spell; an actor casts it as its own cast (Self on itself, Touch within reach, Target as a bolt); an object
(a shrine) lands its Touch effects on the target and sends its Target effects as a bolt; the landing is the effect
system's (resistances, the cures, GetSpellEffects by the spell's row). These read the compiler's and the engine's own
source; the compiled form is kept by tests/test_mwscript.py (CastUser, GapUser64)."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'


def body(text, start, end='\n}\n'):
    i = text.index(start)
    return text[i:text.index(end, i)]


class CompilerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = (ROOT / 'tools/mwscript/codegen.py').read_text(encoding='utf-8')

    def test_every_cast_goes_to_the_host_with_its_row(self):
        i = self.code.index("if fn.name == 'cast':")
        part = self.code[i:self.code.index("if fn.name == 'removespelleffects'", i)]
        self.assertIn('return self.cast_on(fn, ref, args, spell, who)', part)
        self.assertNotIn('spell_effects(spell)', part)      # no SPFX row for a Cast at the player any more
        self.assertNotIn("if who != 'player'", part)

    def test_the_players_own_cast_is_compiled(self):
        part = body(self.code, '    def cast_on(', '\n    def position_cell(')
        self.assertNotIn("ref.casefold() == 'player'", part)  # was "not yet": now the engine selects the spell
        self.assertIn('self.p.spell(spell)', part)


class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
        cls.cast = (SRC / 'aw_cast.c').read_text(encoding='utf-8', errors='replace')

    def test_cast_selects_for_the_player_and_casts_by_the_caster(self):
        part = body(self.host, '    case AWF_CAST:{', '\n    case AWF_PLAYGROUP:')
        self.assertIn('numbers[1].i==AWM_NONE?AW_MWVM_PLAYER', part)   # the compiled player target
        self.assertIn('AW_CastSelect(0,numbers[0].i)', part)
        self.assertIn('AW_CastScripted(caster,t==sv_player?NULL:t,numbers[0].i)', part)
        self.assertNotIn('AW_CastOn(caster,', part)

    def test_explodespell_by_the_caster(self):
        part = body(self.host, '    case AWF_EXPLODESPELL:{', '\n    case AWF_CAST:')
        self.assertIn('AW_CastSelect(0,numbers[0].i)', part)
        self.assertIn('AW_CastScripted(e,e,numbers[0].i)', part)
        self.assertIn('AW_CastExplodeFrom(e,at,numbers[0].i)', part)

    def test_the_cures_of_a_cast(self):
        part = body(self.host, 'int AW_MwscriptLandFrom(')   # AW_MwscriptLand's body (MAGIC-ABSORB-CASTER-GAINS-NOTHING-72)
        self.assertIn('e[i].effect==100', part)              # Remove Curse: the curses go, undone
        self.assertIn('AW_SpellStoreRemoveType(a,e[i].effect==69?3:e[i].effect==70?2:4)', part)
        self.assertIn('e[i].effect==72?AW_EFFECT_POISON:AW_EFFECT_PARALYZE', part)

    def test_an_object_sends_its_target_effects_as_a_bolt(self):
        part = body(self.cast, 'int AW_CastScripted(')
        self.assertIn('AW_CastActorRelease(caster,target,row,', part)   # an actor: its own cast
        self.assertIn('AW_MwscriptLand(target,e,m,n,AW_RANGE_TOUCH,row)', part)
        self.assertIn('bolt_to(caster,from,t,pick,pm,k,row)', part)
        self.assertIn('return AW_CastOn(NULL,target,row)', part)       # no object: as a trap
        part = body(self.cast, 'int AW_CastExplodeFrom(')
        self.assertIn('AngleVectors(ent->v.angles,fwd,right,up)', part)


if __name__ == '__main__':
    unittest.main()
