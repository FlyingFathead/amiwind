# SPDX-License-Identifier: GPL-3.0-only
"""NPC-NO-SPELLCASTING-65: fighters cast the spells they know. The choice between the weapon and each spell (OpenMW 0.51
aicombataction.cpp prepareNextAction, spellpriority.cpp, weaponpriority.cpp) is host-built (aga_spell_ai_test.c); the
engine wiring (the choice each second, the cast from its range with the spellcast group, the look held to the release,
the delivery as the player's, the switch) is checked in the source."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


class NpcSpellcasting(unittest.TestCase):
    @unittest.skipIf(os.name == 'nt', 'native fixtures run in Linux Docker')
    @unittest.skipUnless(shutil.which('cc'), 'requires a C compiler')
    def test_the_choice_between_weapon_and_spell(self):
        tmp = Path(tempfile.mkdtemp(prefix='aw-spellai-'))
        try:
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wshadow', '-fsanitize=undefined,address',
                                    '-fno-sanitize-recover=all', '-I' + str(SRC), str(ROOT / 'tests/aga_spell_ai_test.c'),
                                    str(SRC / 'aw_cast_rules.c'), str(SRC / 'aw_effects.c'), '-lm', '-o', str(tmp / 't')],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            run = subprocess.run([str(tmp / 't')], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn('spell ai:', run.stdout)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_the_fight_casts(self):
        combat, cast = code('aw_combat.c'), code('aw_cast.c')
        # the switch, on by default, and its console word
        self.assertIn('static int rules[AW_RULE_COUNT]={1,1,1,1};', combat)
        self.assertIn('enum {AW_RULE_FLEE,AW_RULE_SOUNDS,AW_RULE_CONTACT,AW_RULE_SPELLS,AW_RULE_COUNT};', code('aw_combat.h'))
        self.assertIn('!Q_strcasecmp(a,"spells")', combat)
        self.assertIn('/ spells /', (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8'))
        # the choice at each reaction above the weapon and the rest of the same weighing (the action loop (v0.0.74):
        # next_action), by the masters' settings
        self.assertIn('r=AW_SpellAiRateSpell(&c,row,type,e,m,ne,chance);', combat)
        self.assertIn('best_rating=over;', combat)
        self.assertIn('weapon=weighed?weighing.top:weapon_rating(s,foe_slot?&foe_slot->f:&you);', combat)
        self.assertIn('if(spells_on){choose_spell(s,p,top);', combat)
        self.assertIn('c.spell_mult=3;c.range_spell_mult=5;', combat)
        self.assertIn('if(AW_EffectHarmful(e[k].effect))m.flags|=AW_MGEF_HARMFUL;', combat)
        # the cheaper version: the spells are read once per fight (aga_combat_test.c counts the reads)
        self.assertIn('if(!s->spells_cached)cache_spells(s,a);', combat)
        choose = combat[combat.index('static void choose_spell('):combat.index('static int start_cast(')]
        for read in ('AW_ActorSpellEffects(', 'AW_ActorSpellFlags(', 'AW_ActorMagicEffect(', 'AW_ActorSpells('):
            self.assertNotIn(read, choose)
        # the cast: magicka at the start, the spellcast group, the look held to the release, the roll and the delivery
        # NPC-CAST-MAGICKA-NOT-PAID-66: the stat is magicka (stat 1 is Intelligence, which ModCurrent ignores)
        self.assertIn('AW_ActorModCurrent(a,AWA_MAGICKA,-(float)mcost);', combat)
        self.assertNotIn('AW_ActorModCurrent(a,1,', combat)
        # and the fight's sheet pays too: every frame of the fight stores the sheet onto the record, so a cost charged
        # on the record alone came back (aga_combat_test.c "cast pays magicka on the sheet")
        started = combat[combat.index('static int start_cast('):combat.index('static edict_t *cast_target(')]
        self.assertIn('s->f.magicka-=(float)mcost;if(s->f.magicka<0)s->f.magicka=0;', started)
        self.assertIn('r=AW_AnimKitCast(s->e,variant[range]);', combat)
        self.assertIn('s->cast_look=AW_MagicCastLookStart(NUM_FOR_EDICT(s->e),e[0].effect,range,0);', combat)
        # at the player or (since v0.0.74) the actor it fights, never the player instead of a gone actor
        self.assertIn('AW_CastActorRelease(s->e,cast_target(s),s->spell,', combat)
        self.assertIn('if(s->target_num && !cast_target(s))ok=0;', combat)
        self.assertIn('AW_MagicCastLookRelease(s->cast_look,ok);', combat)
        self.assertIn('if(s->cast_look)AW_MagicCastLookRelease(s->cast_look,-1);', combat)   # a released slot
        # the delivery: an actor's bolt flies from its eye at the player and lands on the player
        self.assertIn('b->caster=NUM_FOR_EDICT(caster);', cast)
        self.assertIn('AW_MwscriptLandFrom(by,t==sv_player?NULL:t,b->e,m,b->n,AW_RANGE_TARGET,source,b->cost)', cast)
        self.assertIn('else if(b->caster>0 && tr.ent==sv_player)', cast)

    def test_the_fight_drinks(self):
        """NPC-DRINK-POTIONS-74: the rating is host-built above (aga_spell_ai_test.c) and the turn in the combat fixture
        (aga_combat_test.c: hurt drinks, unhurt and no potion do not, the count leaves the live record); here the wiring
        to the item catalogue, the landing, the Drink sound and the console word."""
        combat, alchemy = code('aw_combat.c'), code('aw_alchemy.c')
        # the potions weighed first at each reaction (the action loop (v0.0.74): next_action), the flight last and never
        # for a potion (its antiFlee rating is the largest float), the next weighing after the potion's cooldown
        act = combat[combat.index('static int next_action('):combat.index('static int action_turn(')]
        self.assertLess(act.index('r=AW_SpellAiRatePotion(&c,e,m,ne);'), act.index('if(flee_weighs(s,p,anti))act=ACT_FLEE;'))
        self.assertIn('if(flee_on && ai_ok && act!=ACT_POTION && act!=ACT_ITEM){', act)
        self.assertIn('s->act_until=(float)sv.time+POTION_COOLDOWN;', act)
        self.assertIn('s->spell_rating=best_rating;', combat)
        # Actor::consume: one leaves the live record (its change list, which the saved game keeps) before it lands
        drink = combat[combat.index('static int potion_drink('):combat.index('static int next_action(')]
        self.assertLess(drink.index('AW_ActorRemoveItem(a,s->pot[best].item,1)'), drink.index('aw_combat_potion_drink(s->e,e,m,ne)'))
        # the catalogue and the landing are aw_alchemy.c's, the player's drink path, with the Drink sound at its place
        self.assertIn('aw_combat_potion_effects=npc_potion_effects;aw_combat_potion_drink=npc_potion_drink;', alchemy)
        land = alchemy[alchemy.index('static int npc_potion_drink('):alchemy.index('void AW_AlchemyInit(')]
        self.assertIn('AW_MwscriptLand(e,fx,m,n,AW_RANGE_SELF,AW_EFFECT_SOURCE_ITEM)', land)
        self.assertIn('d->sound[S_DRINK]', land)
        self.assertIn('S_StartSound(NUM_FOR_EDICT(e),0,sfx,e->v.origin,1,1)', land)
        # the sound's record: SOUN Drink, the one the player's drink plays
        self.assertIn("('drink', 'Drink')", (ROOT / 'tools/prepare_alchemy.py').read_text(encoding='utf-8'))
        # the switch and its documentation
        self.assertIn('!Q_strcasecmp(a,"potions")', combat)
        self.assertIn('potions on/off', combat)   # the command's usage line
        for doc in ('config/debug-commands.txt', 'docs/AMIWIND_CONSOLE_COMMANDS.md'):
            self.assertIn('/ potions /', (ROOT / doc).read_text(encoding='utf-8'))
        self.assertIn('dbg combat potions off', (ROOT / 'docs/COMBAT.md').read_text(encoding='utf-8'))

    def test_the_potion_entry_hurts_him_enough_to_drink(self):
        """The macro library's mechanics/alchemy/fighter_drinks_potion (NPC-DRINK-POTIONS-74 in play) waits for its
        partner to drink a Standard Restore Health potion (10 points for 5 s). The game's rule (OpenMW
        mwmechanics/spellpriority.cpp rateEffect, Restore Health, 410-446; aw_cast_rules.c AW_SpellAiRateEffect, the
        same numbers host-built in aga_spell_ai_test.c) rates it by the health the entry leaves him: the entry's two
        health lines (the record's, then after the script's hurt) are read and rated here. Up to v0.0.74-dev9 it hurt
        him by 25, to 38 of 63, above half: the potion rated under 0 and he kept it, as the original does, and the entry
        waited for a drink that never came."""
        text = (ROOT / 'tests/macros/mechanics/alchemy/fighter_drinks_potion.awdbg').read_text(encoding='utf-8')
        health = [int(n) for n in re.findall(r'^waitfor line "gethealth -> (\d+)"', text, re.M)]
        hurt = [int(n) for n in re.findall(r'^"vodunius nuccius"->modcurrenthealth (-?\d+)$', text, re.M)]
        self.assertEqual(len(health), 2, 'the entry checks his health before and after the hurt')
        self.assertEqual(len(hurt), 1)
        self.assertEqual(health[0] + hurt[0], health[1])
        self.assertIn('"vodunius nuccius"->additem "p_restore_health_s" 1', text)

        def rate(current, modified, magnitude=10, duration=5, priority=4.0):
            to_heal = magnitude * max(1, duration)
            damage = max(modified - current, 0)
            heal, overheal = to_heal, 0.0
            if damage < to_heal and current > modified * 0.5:
                overheal, heal = to_heal - damage, damage
            return (priority - 1) / 2 * (damage / modified + 0.6) ** (priority * 2) \
                + priority * (heal - 2 * overheal) / modified - 0.5
        self.assertGreater(rate(health[1], health[0]), 0)
        self.assertLess(rate(38, 63), 0)          # the hurt of 25 up to v0.0.74-dev9: kept, as in the original
        # the choice turns between 37 (kept) and 36 (drunk), as aga_spell_ai_test.c holds on the engine's rule; the
        # entry's own health stays well inside the drinking side
        self.assertLess(rate(37, 63), 0)
        self.assertGreater(rate(36, 63), 0)
        self.assertLessEqual(health[1], 36)

    def test_the_fight_uses_magic_items(self):
        """NPC-USE-MAGIC-ITEMS-74: the rating is host-built above (aga_spell_ai_test.c) and the turn, the worn rule, the
        charge, the scroll's removal and the cast's gesture and look in the combat fixture (aga_combat_test.c); here the
        wiring to the enchantment table, the charge store, the delivery and the console word."""
        combat, cast = code('aw_combat.c'), code('aw_cast.c')
        turn = combat[combat.index('static int next_action('):combat.index('static int action_turn(')]
        # weighed with the potions (above the best potion), then against the weapon and the spells of the same moment
        self.assertLess(turn.index('r=AW_SpellAiRatePotion(&c,e,m,ne);'), turn.index('item=item_weigh(s,a,p,&c,&item_top)'))
        self.assertLess(turn.index('item=item_weigh(s,a,p,&c,&item_top)'), turn.index('choose_spell(s,p,top);'))
        # the action loop (v0.0.74): against the actor it fights too (enemy_view), its active effects by its reference
        self.assertIn('use_items=items_on && aw_combat_item_magic!=NULL;', turn)
        self.assertNotIn('!s->target_num', turn)
        weigh = combat[combat.index('static int item_weigh('):combat.index('static void item_choose(')]
        self.assertIn('r=AW_SpellAiRateMagicItem(&c,s->mi[k].type,e,m,ne,self_active,enemy_lasts,s->mi[k].worn,charged);',
                      weigh)
        # the cast as a spell's: the spellcast group of the first effect's range, the look held to the release
        start = combat[combat.index('static int item_try('):combat.index('static void item_release(')]
        self.assertIn('r=AW_AnimKitCast(s->e,variant[range]);', start)
        self.assertIn('s->cast_look=AW_MagicCastLookStart(NUM_FOR_EDICT(s->e),e0->effect,range,0);', start)
        self.assertIn('if(s->casting_item)item_release(s);else cast_release(s);', combat)
        self.assertIn('if(react && s->act==ACT_ITEM && item_try(s))return;', combat)
        release = combat[combat.index('static void item_release('):combat.index('static int potion_drink(')]
        cast_at = 'aw_combat_item_cast(s->e,cast_target(s),e,m,ne,use,'
        self.assertLess(release.index('AW_CastItemCharge(now,use)'), release.index(cast_at))
        self.assertLess(release.index('AW_ActorRemoveItem(a,s->mi[k].item,1)'), release.index(cast_at))
        self.assertIn('else if(s->target_num && !cast_target(s))why="has no target left";', release)
        # the enchantment table, the charge store (saved with the game) and the delivery are aw_cast.c's
        self.assertIn('npc_items_connect();', cast[cast.index('void AW_CastFrame(void){'):])
        items = cast[cast.index('static int npc_item_magic('):]
        self.assertIn('AW_ActorEnchant(it.enchant,&en)', items)
        self.assertIn('AW_ActorChargeSet(a->reference,item,full,set);', items)
        # MAGIC-STAT-EFFECTS-IN-RULES-72: the item's own source, keyed as the player's item is, so a second use renews
        # its effects (before v0.0.76 every use landed with the shared item source and stacked)
        self.assertIn('src=AW_EffectsItemSource(id,item);', items)
        self.assertIn('AW_MwscriptLand(caster,e,m,n,AW_RANGE_SELF,src)', items)
        self.assertIn('AW_MwscriptLandFrom(caster,t==sv_player?NULL:t,e,m,n,AW_RANGE_TOUCH,src,cost)', items)
        self.assertIn('bolt_to(caster,eye,t,e,m,n,src);', items)
        # the switch and its documentation
        self.assertIn('!Q_strcasecmp(a,"items")', combat)
        self.assertIn('items on/off', combat)   # the command's usage line
        for doc in ('config/debug-commands.txt', 'docs/AMIWIND_CONSOLE_COMMANDS.md'):
            self.assertIn('/ items /', (ROOT / doc).read_text(encoding='utf-8'))
        self.assertIn('dbg combat items off', (ROOT / 'docs/COMBAT.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
