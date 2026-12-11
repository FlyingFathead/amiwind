# SPDX-License-Identifier: GPL-3.0-only
"""ENCHANT-WINDOW-73: the Enchanting window (engine/aga/src/aw_enchwin.c, docs/ENCHANTING_WINDOW.md) for the enchanting
service and for enchanting from a filled soul gem. Its choices natively (tests/aga_enchwin_test.c: every key and click
and what it gives the caller, the screen report's targets equal to the click test); what it draws is measured by
tests/aga_ui_layout_test.c (tests/test_ui_layout.py). Here also the wiring in aw_dialwin.c: the window replaces only the
drawing and the input of page 9, the enchanting logic stays there (en_add, en_change, en_buy), and the rules of the
original's effect list (OpenMW 0.53 mwgui/spellcreationdialog.cpp EffectEditorBase) are kept: AllowEnchanting, eight
effects at most, the same effect once unless it names a skill or an attribute, an effect with no range passed over.
Seconds."""
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'tools'))


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class EnchantingWindowNativeTests(unittest.TestCase):
    def test_the_choices(self):
        native.NativeSourceTests().compile_run('aga_enchwin_test.c',
                                               [SRC / 'aw_enchwin.c', SRC / 'aw_layout.c', SRC / 'aw_listbox_rules.c'],
                                               cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])


class EnchantingWindowWiringTests(unittest.TestCase):
    def setUp(self):
        self.dial = code('aw_dialwin.c')
        self.win = code('aw_enchwin.c')

    def test_the_window_takes_the_drawing_and_the_keys_of_page_9(self):
        # its own Esc stack: the world window's Esc is held while it is open
        self.assertIn('if(active && ew_on())aw_worldui_panel_holds_escape=1;', self.dial)
        self.assertIn('static int ew_on(void){return ew && ew_view && en && mode==9;}', self.dial)
        self.assertIn('if(ew_on()){ew_draw();return;}', self.dial)
        self.assertIn('if(ew_on())return ew_key(k,mouse_x,mouse_y);', self.dial)
        self.assertIn('if(active && ew_on()){ew_dragged(mouse_x,mouse_y);return;}', self.dial)
        # opened with the page, for the service and for the filled gem alike
        self.assertIn('ew_open();', self.dial)

    def test_the_logic_stays_in_the_page(self):
        # the window's choices are carried out by the page's own functions
        for line in ('case AW_EW_CREATE:en_buy();break;', 'case AW_EW_STYLE:en_set_style();break;',
                     'en_add(k);', 'if(a.value!=now)en_change(field_of[a.field],a.value-now);'):
            self.assertIn(line, self.dial)
        # the window holds no enchanting rule: no cost, chance, price or soul gem of its own
        for name in ('AW_DialEnchant', 'AW_SoulGem', 'AW_Mwscript', 'AW_Gem'):
            self.assertNotIn(name, self.win)

    def test_the_original_effect_list_rules(self):
        # AllowEnchanting (OpenMW EffectEditorBase::startEditing), each effect once in the list
        self.assertIn('#define EW_ALLOW_ENCHANTING 0x400u', self.dial)
        self.assertIn('if(ok && !(m.flags&EW_ALLOW_ENCHANTING))continue;', self.dial)
        # onAvailableEffectClicked: eight at most (sNotifyMessage28), an effect with no range here passed over, the
        # same effect twice only when it names a skill or an attribute (sOnetypeEffectMessage)
        self.assertIn('if(en->effects>=AW_MADE_EFFECTS){ew_status(AW_SoulGemWord(AW_SOULGEM_WORD_TOO_MANY));return;}',
                      self.dial)
        self.assertIn('if(!en_constant() && !sm_range_ok(&m,0) && !sm_range_ok(&m,1) && !sm_range_ok(&m,2))return;',
                      self.dial)
        self.assertIn('if(!(m.flags&(AW_EFFECT_FIXED_SKILL|AW_EFFECT_FIXED_ATTRIBUTE)))', self.dial)
        self.assertIn('ew_status(AW_SoulGemWord(AW_SOULGEM_WORD_ONE_TYPE));return;', self.dial)
        # EditEffectDialog::exit: Cancel takes a new effect off again and puts an edited one back
        self.assertIn('if(ew_new)en_remove(en_edit);else en->effect[en_edit]=ew_saved;', self.dial)
        # a constant effect is on Self; on Self no area
        self.assertIn('if(x->range==0)x->area=0;', self.dial)
        self.assertIn('if(en_constant())for(k=0;k<en->effects;k++)en->effect[k].range=0;', self.dial)
        # the chance is not shown (the original shows none; OpenMW only with a setting that is off by default)
        self.assertIn('v->charge=en_soul();v->chance=-1;', self.dial)

    def test_the_refusals_reach_the_window(self):
        # the window covers the conversation: every refusal of Create and the failed enchantment show in its box
        self.assertIn('static void en_say(const char *s){append(s,0);ew_status(s);}', self.dial)
        self.assertIn('ew_status(AW_SoulGemWord(AW_SOULGEM_WORD_FAILED));', self.dial)
        self.assertNotIn('{append(T(AW_DIAL_TEXT_TOO_MUCH', self.dial)

    def test_the_game_words(self):
        import prepare_enchant
        keys = {key for key, _ in prepare_enchant.TEXTS}
        for key in ('sNotifyMessage28', 'sOnetypeEffectMessage', 'sEnchantItems', 'sMagicEffects', 'sOK', 'sDelete'):
            self.assertIn(key, keys)
            self.assertIn('"%s"' % key, code('aw_soulgem.c'))

    def test_the_screen_report(self):
        # aw_dial_rows names the screen and lists its targets from the same rectangles the clicks test
        self.assertIn('Con_Printf("Dial window: %s, %d targets\\n",AW_EnchWinName(ew),count);', self.dial)
        for name in ('"enchanting"', '"enchant-item"', '"enchant-soul"', '"enchant-effect"', '"enchant-customize"'):
            self.assertIn(name, self.win)
        doc = (ROOT / 'docs' / 'ENCHANTING_WINDOW.md').read_text(encoding='utf-8')
        for name in ('enchanting', 'enchant-item', 'enchant-soul', 'enchant-effect', 'enchant-customize'):
            self.assertIn('`%s`' % name, doc)

    def test_the_effects_fixed_flags(self):
        """EFFECT-FIXED-FLAGS-MISSING-73: the flags the original engine fixes for each effect, which the effect records do
        not carry (they hold only Spellmaking, Enchanting and Negative; OpenMW 0.53 components/esm3/loadmgef.cpp masks a
        record to those and adds its fixed list): the bits the effect editors and the effect line read. Before, an effect
        that names a skill or an attribute was not known as one, and the editors offered ranges the effect never has."""
        table = re.search(r'fixed_flags\[AW_EFFECT_COUNT\]=\{(.*?)\};', code('aw_effects.c'), re.S).group(1)
        flags = [int(value, 16) for value in re.findall(r'0x[0-9a-f]+', table)]
        self.assertEqual(len(flags), 143)
        skill, attribute, no_duration, no_magnitude, self_, touch, target = 1, 2, 4, 8, 0x40, 0x80, 0x100
        ranges = self_ | touch | target
        for effect in (17, 22, 74, 79, 85):      # Drain, Damage, Restore, Fortify and Absorb Attribute
            self.assertEqual(flags[effect] & (skill | attribute), attribute, effect)
        for effect in (21, 26, 78, 83, 89):      # the same of a skill
            self.assertEqual(flags[effect] & (skill | attribute), skill, effect)
        self.assertEqual(sum(1 for value in flags if value & (skill | attribute)), 10)
        for effect in (60, 61, 62, 63):          # Mark, Recall, Divine and Almsivi Intervention: on Self, at once
            self.assertEqual(flags[effect] & (no_duration | no_magnitude | ranges), no_duration | no_magnitude | self_)
        for effect in range(102, 117):           # the summons: on Self, no magnitude
            self.assertEqual(flags[effect] & (no_magnitude | ranges), no_magnitude | self_, effect)
        self.assertEqual(flags[85] & ranges, touch | target)                      # an Absorb is never on Self
        self.assertEqual(flags[12] & (no_duration | ranges), no_duration | touch | target)   # Lock
        self.assertTrue(flags[0] & no_magnitude)                                  # Water Breathing
        self.assertIn('unsigned AW_EffectFixedFlags(int effect){return effect>=0 && effect<AW_EFFECT_COUNT?'
                      'fixed_flags[effect]:0u;}', code('aw_effects.c'))

    def test_built_and_shipped(self):
        self.assertRegex((ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8'), r'\saw_enchwin\.c\s')
        self.assertRegex((ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8'), r'\saw_dialwin\.c\s')
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_enchwin.c', 'engine/aga/src/aw_enchwin.h', 'docs/ENCHANTING_WINDOW.md',
                     'tests/aga_enchwin_test.c', 'tests/test_enchwin.py'):
            self.assertIn('"%s"' % name, files)


if __name__ == '__main__':
    unittest.main()
