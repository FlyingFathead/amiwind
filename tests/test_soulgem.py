# SPDX-License-Identifier: GPL-3.0-only
"""Soul gems (ENCHANTING-61; docs/GAME_FORMULAS.md "Enchanting, alchemy, repair and soul gems", docs/MAGIC_EFFECTS.md
Soultrap): the rules in host C against numbers worked out from the original's (OpenMW 0.53 mwmechanics/actors.cpp soulTrap,
mwclass/misc.cpp, spelleffects.cpp 621-629, mwmechanics/recharge.cpp) and the masters' records, the engine side on
stand-ins (aw_soulgem.c: the trap at a creature's death, its line and its sound, the invalid target, the gem's
information lines, a filled gem's use: the choice, the recharge with its roll, sounds and lines, the self-enchant page
in aw_dialwin.c with its roll, sounds and lines), the effect pool
keeping a Soultrap's caster (aw_effects.c), enchant/settings.txt from a synthetic master (tools/prepare_enchant.py), and
the source contracts that wire the trap into every death, the refusal into the landing, and the first AddSoulGem
(ADDSOULGEM-FIRST-GEM-73)."""
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
NATIVE = os.name != 'nt' and shutil.which('cc') is not None
for p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):   # src first (TEST-WORKER-SYSPATH-32)
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import test_aga_native_source as native  # noqa: E402


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def body(text, head):
    """The body of the C function whose definition starts with HEAD (to its closing brace at column 0)."""
    start = text.index(head)
    end = text.index('\n}\n', start)
    return text[start:end + 2]


def record(kind, fields):
    data = b''.join(k.encode() + struct.pack('<I', len(v)) + v for k, v in fields)
    return kind.encode() + struct.pack('<III', len(data), 0, 0) + data


def text(value):
    return value.encode() + b'\0'


def gmst(name, value):
    if name[0] == 'f':
        return record('GMST', [('NAME', text(name)), ('FLTV', struct.pack('<f', value))])
    return record('GMST', [('NAME', text(name)), ('STRV', value.encode('cp1252'))])


def master():
    """Two soul gems (MCDT weight, value, flags), a plain Misc item, and some of the game settings (the masters' own
    words: sSoultrapSuccess's spelling is the game's)."""
    raw = record('MISC', [('NAME', text('Misc_SoulGem_Petty')), ('FNAM', text('Petty Soul Gem')),
                          ('MCDT', struct.pack('<fii', .2, 10, 0))])
    raw += record('MISC', [('NAME', text('Misc_SoulGem_Common')), ('FNAM', text('Common Soul Gem')),
                           ('MCDT', struct.pack('<fii', 1., 40, 0))])
    raw += record('MISC', [('NAME', text('misc_test')), ('MCDT', struct.pack('<fii', .1, 1, 0))])
    for name, value in (('fSoulgemMult', 3.), ('fFatigueBase', 1.25), ('sSoultrapSuccess', 'Your have trapped a soul'),
                        ('sMake Enchantment', 'Make an Enchanted Item '), ('sValue', 'Value')):
        raw += gmst(name, value)
    return raw


EFFECTS_HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "aw_effects.h"
static aw_actor_t crab;static int asked;
static aw_actor_t *caster_of(uint32_t ref,int *dead){(void)ref;(void)dead;asked++;return NULL;}
static void show(const char *what){
    uint32_t c[4];int n=AW_EffectsTrapCasters(0x10,c,4),i;
    printf("%s %d",what,n);
    for(i=0;i<n;i++)printf(" %lx",(unsigned long)c[i]);
    printf("\n");
}
int main(void){
    unsigned char b[512];int n,k;
    aw_effects_caster=caster_of;
    memset(&crab,0,sizeof(crab));crab.reference=0x10;crab.kind=1;crab.dyn_base[0]=crab.dyn_cur[0]=20;
    /* 1. the player's Soultrap 10 for 60 s keeps its caster; one with no caster, one of magnitude 0, a worn one and
     * one cast on itself keep none */
    AW_EffectsLandBy(&crab,AW_EFFECT_SOULTRAP,AW_EFFECT_NO_ARG,10,60,7,AW_ACTOR_PLAYER_REF);
    AW_EffectsLandBy(&crab,AW_EFFECT_SOULTRAP,AW_EFFECT_NO_ARG,10,60,7,AW_EFFECT_NO_CASTER);
    AW_EffectsLandBy(&crab,AW_EFFECT_SOULTRAP,AW_EFFECT_NO_ARG,0,60,7,0x20);
    AW_EffectsLandBy(&crab,AW_EFFECT_SOULTRAP,AW_EFFECT_NO_ARG,5,AW_EFFECT_CONSTANT,AW_EFFECT_SOURCE_CONSTANT+1,0x20);
    AW_EffectsLandBy(&crab,AW_EFFECT_SOULTRAP,AW_EFFECT_NO_ARG,5,60,7,0x10);
    show("landed");
    /* 2. the clock: it acts on no stat, no caster is asked; it lasts */
    AW_EffectsTick(&crab,30);
    printf("ticked %d asked %d health %.0f\n",AW_EffectsCountOn(0x10),asked,crab.dyn_cur[0]);
    /* 3. the save: version 4 with the caster; loaded back, the caster kept */
    n=AW_EffectsExport(b,sizeof(b));
    k=AW_EffectsImport(b,n);
    printf("saved v%d %d loaded %d\n",b[4],n,k);
    show("loaded");
    /* 4. its end on the clock and the death's forgetting ask nothing of a caster */
    AW_EffectsTick(&crab,31);show("ended");
    AW_EffectsLandBy(&crab,AW_EFFECT_SOULTRAP,AW_EFFECT_NO_ARG,10,60,7,AW_ACTOR_PLAYER_REF);
    AW_EffectsForget(0x10);
    printf("forgotten %d asked %d\n",AW_EffectsCountOn(0x10),asked);
    return 0;
}
'''


@unittest.skipUnless(NATIVE, 'native fixtures run on Linux, including the Docker gate')
class SoulGemNativeTests(unittest.TestCase):
    def test_rules_pick_value_fatigue(self):
        native.NativeSourceTests().compile_run('aga_soulgem_test.c', [SRC / 'aw_soulgem_rules.c'], cflags=UBSAN)

    def test_engine_trap_at_death_invalid_target_and_lines(self):
        native.NativeSourceTests().compile_run('aga_soulgem_glue_test.c',
                                               [SRC / 'aw_soulgem.c', SRC / 'aw_soulgem_rules.c'], cflags=UBSAN)

    def test_the_pool_keeps_a_soultraps_caster(self):
        """A Soultrap another cast keeps its caster (actors.cpp soulTrap reads params.getCaster()), saved as an Absorb's
        (version 4), and asks nothing of it while it lasts or ends. Before ENCHANTING-61 the pool kept the caster of an
        Absorb only: 'landed 0'."""
        tmp = Path(tempfile.mkdtemp(prefix='aw-soulgem-effects-'))
        try:
            (tmp / 'h.c').write_text(EFFECTS_HARNESS, encoding='utf-8')
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wshadow', '-fsanitize=undefined,address',
                                    '-fno-sanitize-recover=all', '-I' + str(SRC), str(tmp / 'h.c'),
                                    str(SRC / 'aw_effects.c'), '-o', str(tmp / 'h')], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            out = subprocess.run([str(tmp / 'h')], capture_output=True, text=True, check=True).stdout.splitlines()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertEqual(out[0], 'landed 1 ffffffff')
        self.assertEqual(out[1], 'ticked 5 asked 0 health 20')   # all five last; the 0-magnitude one uncounted
        self.assertEqual(out[2], 'saved v4 111 loaded 1')        # 6 + 5 x 21 bytes
        self.assertEqual(out[3], 'loaded 1 ffffffff')
        self.assertEqual(out[4], 'ended 0')
        self.assertEqual(out[5], 'forgotten 0 asked 0')


class SoulGemBuilderTests(unittest.TestCase):
    def test_the_settings_file_lines_and_sounds(self):
        import prepare_enchant as ench
        import prepare_inventory as inv
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / 'Morrowind.esm').write_bytes(master())
            with patch.object(inv, 'resolve_data_files', return_value=base):
                report = inv.prepare(base, base / 'id1', palette=b'\0' * 768, models=False)
            settings = (base / 'id1' / ench.PATH).read_text(encoding='cp1252')
        self.assertTrue(settings.startswith(ench.FORMAT + '\n'))
        self.assertIn('set fSoulgemMult 3\n', settings)
        self.assertIn('text sSoultrapSuccess Your have trapped a soul\n', settings)
        # the game setting with a space in its name, under the engine's key
        self.assertIn('text sMakeEnchantment Make an Enchanted Item\n', settings)
        # the synthetic master has no archive: the sounds are held, named in the report, and the file still written
        self.assertNotIn('sound ', settings)
        self.assertIn('sound soul_trap', report['enchant']['held'])
        self.assertEqual(report['enchant']['soul_gems'], ['misc_soulgem_common', 'misc_soulgem_petty'])
        self.assertIn('sNotifyMessage34', report['enchant']['missing_texts'])

    def test_each_action_names_the_games_sound(self):
        """Sound parity (SFX-ALL-MAPPED-73): the trapped soul plays "conjuration hit" (actors.cpp 225-226), a recharge's
        and an enchantment's success and failure "Enchant Success" / "Enchant Fail" (recharge.cpp 78, 84;
        enchantingdialog.cpp 376, 382), the windows' click "Menu Click" (recharge.cpp 148)."""
        import prepare_enchant as ench
        self.assertEqual(dict(ench.SOUNDS), {'soul_trap': 'conjuration hit', 'enchant_success': 'Enchant Success',
                                             'enchant_fail': 'Enchant Fail', 'menu_click': 'Menu Click'})
        glue = code('aw_soulgem.c')
        trap = body(glue, 'int AW_SoulGemTrap(')
        self.assertIn('sound_at(S_SOUL_TRAP,origin);', trap)
        self.assertIn('{"soul_trap","enchant_success","enchant_fail","menu_click"}', glue)
        # a recharge: success or failure (recharge.cpp 78, 84); the choice box's answer: the click (mousemanager.cpp 184)
        chosen = body(glue, 'static void recharge_chosen(void *ctx,int row){')   # the definition, not its prototype
        self.assertIn('ui_sound(S_SUCCESS);', chosen)
        self.assertIn('else ui_sound(S_FAIL);', chosen)
        self.assertIn('ui_sound(S_CLICK);', body(glue, 'void AW_SoulGemTick('))
        # an enchantment made: at an enchanter "Enchant Success" (it always succeeds there); by the player himself success
        # or failure (enchantingdialog.cpp 376, 382). Before: the service made the item without a sound.
        dial = code('aw_dialwin.c')
        self.assertIn('AW_SoulGemPlay(AW_SOULGEM_SOUND_SUCCESS);', body(dial, 'static void en_buy('))
        made = body(dial, 'static void en_self_create(')
        self.assertIn('AW_SoulGemPlay(AW_SOULGEM_SOUND_SUCCESS);', made)
        self.assertIn('AW_SoulGemPlay(AW_SOULGEM_SOUND_FAIL);', made)
        self.assertIn('enum {AW_SOULGEM_SOUND_SOUL_TRAP,AW_SOULGEM_SOUND_SUCCESS,AW_SOULGEM_SOUND_FAIL,'
                      'AW_SOULGEM_SOUND_CLICK,AW_SOULGEM_SOUNDS};', code('aw_soulgem.h'))

    def test_self_enchanting_from_a_filled_gem(self):
        """ENCHANTING-61's self-enchant (OpenMW mwgui/enchantingdialog.cpp setPtr with a soul gem and onBuyButtonClicked,
        mwmechanics/enchanting.cpp create and getEnchantChance): "Make an Enchanted Item" opens the enchant page with the
        player as the enchanter and the gem preset; Create in place of Buy, no price and no gold check; the gem is spent
        either way, the chance is the player's (Enchant, Intelligence, Luck, the fatigue term) against a roll 0..99; made:
        the Enchant skill's create use (2), the game's line, the page closes; failed: the game's line, the item kept.
        Before: the answer printed "not in this build yet"."""
        tick = body(code('aw_soulgem.c'), 'void AW_SoulGemTick(')
        self.assertIn('AW_DialEnchantSelfOpen(entry_of(choice_gem,choice_creature))', tick)
        self.assertNotIn('not in this build yet', tick)
        dial = code('aw_dialwin.c')
        buy = body(dial, 'static void en_buy(')
        self_at = buy.index('if(self_enchant){en_self_create(e);return;}')
        self.assertLess(buy.index('AW_DialEnchantCapacity('), self_at)          # the checks of both pages first
        self.assertLess(self_at, buy.index('AW_MwscriptPlayerGold(0)<price'))   # no gold asked of the player himself
        made = body(dial, 'static void en_self_create(')
        self.assertIn('chance=AW_DialEnchantChance(&table,e,en->effects,en_constant(),enchant,intelligence,luck,'
                      'player.fatigue);', made)
        self.assertIn('AW_SoulGemPlayerStats(&enchant,&intelligence,&luck);', made)
        self.assertIn('roll=AW_Roll(100);', made)
        success = made.index('if(AW_SoulGemSelfSucceeds(chance,roll)){')
        failure = made[success:]
        self.assertIn('AW_MwscriptEnchant(en,en_gem)', failure[:failure.index('leave_after=1;return;')])
        self.assertIn('AW_LevelupUse(9,2,1);', made)
        self.assertIn('AW_MsgBoxShow(AW_SoulGemWord(AW_SOULGEM_WORD_DONE),NULL,0);', made)
        self.assertIn('AW_SoulGemSpend(en_gem);', made)
        self.assertIn('append(AW_SoulGemWord(AW_SOULGEM_WORD_FAILED),0);', made)
        labels = body(dial, 'static void en_labels(')
        self.assertIn('AW_SoulGemWord(AW_SOULGEM_WORD_CREATE)', labels)
        self.assertIn('if(list[r]==CODE_BACK && self_enchant && mode==9){leave_after=1;return;}', dial)
        opened = body(dial, 'int AW_DialEnchantSelfOpen(int gem){')
        for piece in ('speaker=NULL;', 'self_enchant=1;', 'enchanting_open();',
                      'en_gem=gem>=0 && gem<AW_GemCount()?gem:-1;', 'AW_WorldUIOpenDialoguePanel(draw,key,closed)'):
            self.assertIn(piece, opened)
        self.assertIn('self_enchant=0;', body(dial, 'static void release('))
        import prepare_enchant as ench
        texts = dict(ench.TEXTS)
        for key in ('sCreate', 'sNotifyMessage34', 'sEnchantmentMenu12'):
            self.assertEqual(texts[key], key)


class SoulGemSourceTests(unittest.TestCase):
    def test_every_death_reports_the_soul_before_its_spells_go(self):
        host = code('aw_mwhost.c')
        # the death report traps the soul, beside the essential box
        killed = body(host, 'static void actor_killed(const aw_actor_t *a){')
        self.assertIn('AW_SoulGemTrap(a,', killed)
        self.assertIn('AW_EffectsHasOn(a->reference,AW_EFFECT_SOULTRAP)', killed)
        self.assertIn('AW_SoulGemSetup();', host)
        # a spell's killing landing and the effects' clock: the death first, then the spells go (before ENCHANTING-61
        # the spells went first, so a Soultrap was gone when the death was reported)
        self.assertIn('if(AW_ACTOR_HEALTH_DEAD(a->dyn_cur[0])){if(!(a->flags&AWL_DEAD))AW_ActorKill(a);'
                      'AW_EffectsForget(a->reference);}', host)
        self.assertIn('if(AW_ACTOR_HEALTH_DEAD(a->dyn_cur[0])){if(!(a->flags&AWL_DEAD))AW_ActorKill(a);'
                      'AW_EffectsForget(owners[i]);}', host)
        self.assertNotIn('{AW_EffectsForget(a->reference);if(!(a->flags&AWL_DEAD))AW_ActorKill(a);}', host)
        self.assertNotIn('{AW_EffectsForget(owners[i]);if(!(a->flags&AWL_DEAD))AW_ActorKill(a);}', host)

    def test_a_fight_death_with_no_hostile_left_reaches_the_record(self):
        """Seen in play 2026-12-11 (session s3): a mudcrab under the player's Soultrap, killed by a guard 30 s into the
        60, filled no gem. The guard's blow left no hostile of the player (the dead slot and the guard's actor-against-
        actor slot are not counted by AW_CombatHostiles), so actors_from_fights returned before carrying the death to
        the record: no AW_ActorKill, no actor_killed, no trap. Now a dead fighter whose record is not dead yet lets the
        frame through, and the death goes through from_fighter to AW_ActorKill as any other."""
        host = code('aw_mwhost.c')
        fights = body(host, 'static void actors_from_fights(void){')
        self.assertIn('if(!AW_CombatHostiles() && !AW_CombatPassives() && !fights_dead_unread())return;', fights)
        self.assertNotIn('if((!AW_CombatHostiles() && !AW_CombatPassives()) || !AW_ActorStateReady())return;', fights)
        self.assertIn('from_fighter(a,f);', fights)
        self.assertIn('if(f->dead && !(a->flags&AWL_DEAD))AW_ActorKill(a);',
                      body(host, 'static void from_fighter(aw_actor_t *a,const aw_fighter_t *f){'))
        unread = body(host, 'static int fights_dead_unread(void){')
        self.assertIn('n=AW_CombatFighterEdicts(fighting,AW_COMBAT_FIGHTERS_MAX);', unread)   # dead slots included
        self.assertIn('!f->dead', unread)
        self.assertIn('if(!(a=AW_ActorGet(ref,row,0)) || !(a->flags&AWL_DEAD))return 1;', unread)
        # the fighter list hands out every occupied slot, the dead ones too (AW_CombatHostiles skips them)
        self.assertIn('if(slots[i].e && !slots[i].e->free)out[n++]=slots[i].e;',
                      body(code('aw_combat.c'), 'int AW_CombatFighterEdicts(edict_t **out,int max) {'))
        # the frame's order: the fights' deaths reach their records before the effects' clock forgets the dead's spells
        tick = host.index('    actors_from_fights();\n')
        self.assertLess(tick, host.index('    if(AW_EffectsCount()){', tick))

    def test_an_invalid_soultrap_does_not_land(self):
        land = body(code('aw_mwhost.c'), 'int AW_MwscriptLandFrom(')
        refusal = land.index('AW_SoulGemTrapInvalid(on_player?NULL:a,by==AW_ACTOR_PLAYER_REF)')
        self.assertLess(refusal, land.index('AW_EffectsLandBy('))

    def test_the_first_addsoulgem_gives_the_gem(self):
        """ADDSOULGEM-FIRST-GEM-73: AW_GemAdd gives the entry's index (0 for the first), -1 when refused."""
        host = code('aw_mwhost.c')
        self.assertIn('if(!gem || AW_GemAdd(gem,row)<0){uncalled_refused++;return 1;}', host)
        self.assertNotIn('!AW_GemAdd(', host)
        self.assertIn('return gem_count++;', body(code('aw_actorstate.c'), 'int AW_GemAdd('))

    def test_the_information_box_asks_for_a_gems_souls(self):
        ui = code('aw_worldui.c')
        self.assertIn('else if(aw_worldui_soul_lines)aw_worldui_soul_lines(item,magic,INV_INFO_MAGIC);', ui)
        self.assertIn('aw_worldui_soul_lines=soul_lines;', code('aw_soulgem.c'))

    def test_a_soul_gem_is_used_from_the_inventory(self):
        """A soul gem is a usable kind (OpenMW mwclass/misc.cpp use: ActionSoulgem), marked by the row reader from its id
        (never a catalogue flag, so the shipped catalogue reads the same); its use goes through the hooks the alchemy and
        the repair tools set first, kept for every other item; the choice box's answer is taken every frame of play,
        before the scripts' turn (they share the box). Before: a soul gem had no action in the inventory."""
        header = code('aw_inventory.h')
        usable = header[header.index('#define AW_INV_USABLE_KIND(it)'):]
        self.assertIn('((it)->flags&AW_INV_SOUL_GEM)', usable[:500])
        self.assertIn('#define AW_INV_SOUL_GEM 2048U', header)
        row = body(code('aw_inventory.c'), 'static int inv_parse_row(')
        mark = row.index('inv_soul_gem(value.id))value.flags|=AW_INV_SOUL_GEM;')
        self.assertGreater(mark, row.index('AW_INV_TOOL|AW_INV_KEY)) ||'))    # after the catalogue's flags are checked
        setup = body(code('aw_soulgem.c'), 'void AW_SoulGemSetup(')
        for hook, mine in (('aw_inventory_use', 'inventory_use'), ('aw_worldui_use', 'worldui_use'),
                           ('aw_worldui_alchemy_open', 'window_open'), ('aw_inventory_command', 'inventory_command')):
            self.assertRegex(setup, r'\w+_before=%s;%s=%s;' % (hook, hook, mine))
        tick = body(code('aw_mwhost.c'), 'void AW_MwscriptTick(float dt){')
        guard = tick.index('if(!sv.active || cls.signon!=SIGNONS || !sv_player){AW_MsgBoxClear();return;}')
        self.assertLess(guard, tick.index('AW_SoulGemTick();'))
        self.assertLess(tick.index('AW_SoulGemTick();'), tick.index('if(!mwscript.value)'))

    def test_the_readout_reads_the_settings_first(self):
        """aw_inventory soulgem before any trap or use: the settings file is read before the fatigue term and the
        settings word are worked out. Seen in play 2026-12-11 (branch v0.0.73-enchant at 54d8c85af): "fatigue term 0.00,
        recharge chance 0.0; settings not on this disk" from the table not yet read."""
        cmd = body(code('aw_soulgem.c'), 'static int inventory_command(')
        readout = cmd[cmd.index('"soulgem"'):]
        self.assertIn('load();', readout)
        self.assertLess(readout.index('load();'), readout.index('fatigue_term()'))

    def test_the_enchant_page_names_the_gem_and_its_soul(self):
        """The enchanting window's soul row and gem list show the gem's name and its soul's creature ("Common Soul Gem
        (Scamp) 100"), as the original's item shows them; seen in play 2026-12-11: the record id "misc_soulgem_common"."""
        win = code('aw_dialwin.c')
        label = body(win, 'static int en_gem_label(')
        self.assertIn('AW_SoulGemSoulName(creature,soul,sizeof(soul))', label)
        self.assertIn('AW_InventoryRead(gem,&it) && it.name[0]?it.name:gem', label)
        labels = body(win, 'static void en_labels(void){')
        self.assertIn('en_gem_label(en_gem,gem,sizeof(gem))', labels)
        self.assertIn('en_gem_label(i,en_label[44+i],64)', labels)
        self.assertNotIn('"%s (%d)",gem,AW_GemSoul(i)', labels)

    def test_ranged_and_thrown_weapons_take_their_cast_styles(self):
        """OpenMW mwmechanics/enchanting.cpp nextCastStyle by the weapon's class: a bow or crossbow (Ranged) when used,
        then constant with a soul of iSoulAmountForConstantEffect, never when strikes; a thrown weapon, an arrow or a
        bolt (Thrown, Ammo) when strikes only; a melee weapon as before. Before: every weapon took the melee styles, so a
        bow could be made Cast When Strikes and an arrow Cast When Used or Constant."""
        import dialogue_lut as D
        t = {'settings': {'iSoulAmountForConstantEffect': 400}}
        ranged, projectile, melee = D.ENCHANT_RANGED, D.ENCHANT_PROJECTILE, D.ENCHANT_WEAPON
        self.assertEqual([D.next_cast_style(t, ranged, s, 100) for s in (0, 1, 2, 3)], [2, 2, 2, 2])
        self.assertEqual([D.next_cast_style(t, ranged, s, 400) for s in (0, 1, 2, 3)], [2, 2, 3, 2])
        self.assertEqual({D.next_cast_style(t, projectile, s, soul) for s in (0, 1, 2, 3) for soul in (0, 400, 1000)},
                         {1})
        self.assertEqual([D.next_cast_style(t, melee, s, 400) for s in (0, 1, 2, 3)], [1, 2, 3, 1])
        self.assertEqual([D.next_cast_style(t, melee, s, 100) for s in (0, 1, 2, 3)], [1, 2, 1, 1])
        # the engine's own rule (aw_dial.c, compared with this one natively in tests/test_dialogue_lut.py) and the kinds
        # the player's enchantable things get (it.weapon = 1 + the original type: 9 bow, 10 crossbow, 11 thrown, 12
        # arrow, 13 bolt)
        rule = body(code('aw_dial.c'), 'int AW_DialNextCastStyle(')
        self.assertIn('if(item==AW_DIAL_ENCHANT_RANGED)return style==2 && powerful?3:2;', rule)
        self.assertIn('if(item==AW_DIAL_ENCHANT_PROJECTILE)return 1;', rule)
        self.assertIn('enum {AW_DIAL_ENCHANT_WORN,AW_DIAL_ENCHANT_WEAPON,AW_DIAL_ENCHANT_BOOK,AW_DIAL_ENCHANT_RANGED,'
                      'AW_DIAL_ENCHANT_PROJECTILE};', code('aw_dial.h'))
        kinds = body(code('aw_mwhost.c'), 'int AW_MwscriptEnchantables(')
        self.assertIn('if(it.category==AW_INV_WEAPON && (it.weapon==10 || it.weapon==11))kind[k]=AW_DIAL_ENCHANT_RANGED;',
                      kinds)
        self.assertIn('if(it.category==AW_INV_WEAPON && it.weapon>=12 && it.weapon<=14)'
                      'kind[k]=AW_DIAL_ENCHANT_PROJECTILE;', kinds)

    def test_the_files_are_built_and_shipped(self):
        self.assertIn('aw_soulgem_rules.c aw_soulgem.c', (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))
        release = (ROOT / 'tools/release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_soulgem.c', 'engine/aga/src/aw_soulgem.h', 'engine/aga/src/aw_soulgem_rules.c',
                     'tests/aga_soulgem_test.c', 'tests/aga_soulgem_glue_test.c', 'tests/test_soulgem.py',
                     'tools/prepare_enchant.py'):
            self.assertIn('"%s"' % name, release)
        self.assertIn('from prepare_enchant import prepare as prepare_enchant',
                      (ROOT / 'tools/prepare_inventory.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
