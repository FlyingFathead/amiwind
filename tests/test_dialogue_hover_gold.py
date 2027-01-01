"""DIALOGUE-HOVER-COLOURS-MISSING-73: the dialogue window's topic rows under the pointer.

The unlit topic rows were drawn in the console letters' own light colour, so the row under the pointer (OpenMW's
color_normal_over 223,201,159) came out darker and pinker than the row it lit. The maintainer picked the fix on
2026-12-13: the unlit rows in the darker gold (OpenMW's color_normal 202,165,96), the row under the pointer a lighter
gold, the held row near white, all three in the same gold hue, and the pane frame one colour in every state.

What reaches the screen is checked natively, after the palette mapping (tests/aga_ui_test.c, run by
tests/test_aga_native_source.py test_ui_bounds_and_corrupt_fonts): v0.0.73-dev11 asked for the right golds and drew the
game palette's nearest entries (a salmon unlit, the hover cream held), and its test read only the constants. This file
checks that the window draws through the window inks and shows its own palette, and keeps the picks themselves.
"""
import colorsys
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'
WIN = SRC / 'aw_dialwin.c'


def source(name='aw_dialwin.c'):
    return (SRC / name).read_text(encoding='utf-8')


def gold(name):
    m = re.search(r'#define\s+' + name + r'\s+0x([0-9a-f]{6})u', source('aw_dial_links.h'))
    if not m:
        raise AssertionError(name + ' is not defined in aw_dial_links.h')
    v = int(m.group(1), 16)
    return (v >> 16 & 255, v >> 8 & 255, v & 255)


def body(text, head):
    return text.split(head, 1)[1].split('\n}', 1)[0]


def luminance(rgb):
    r, g, b = rgb
    return 0.299 * r + 0.587 * g + 0.114 * b


NAMES = ('AW_DIAL_GOLD_UNLIT', 'AW_DIAL_GOLD_OVER', 'AW_DIAL_GOLD_PRESSED')


class DialogueHoverGold(unittest.TestCase):
    def test_three_states_are_the_maintainers_pick(self):
        self.assertEqual(gold('AW_DIAL_GOLD_UNLIT'), (202, 165, 96))
        self.assertEqual(gold('AW_DIAL_GOLD_OVER'), (238, 221, 170))
        self.assertEqual(gold('AW_DIAL_GOLD_PRESSED'), (243, 237, 221))

    def test_each_state_is_brighter_than_the_one_below(self):
        unlit, over, pressed = (gold(n) for n in NAMES)
        self.assertLess(luminance(unlit), luminance(over))
        self.assertLess(luminance(over), luminance(pressed))
        for a, b in ((unlit, over), (over, pressed)):
            self.assertTrue(all(x <= y for x, y in zip(a, b)), (a, b))   # lighter, never a shift to another colour

    def test_all_three_are_gold_not_pink(self):
        for name in NAMES:
            r, g, b = gold(name)
            self.assertTrue(r >= g >= b, name)   # red over green over blue: a yellow-orange hue, no pink (b > g)
            hue = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)[0] * 360
            self.assertTrue(30 <= hue <= 50, (name, round(hue, 1)))

    def test_the_states_are_drawn_in_the_window_inks(self):
        src = source()
        hover = body(src, 'static void hover_colours(void){')
        self.assertIn('hover_normal_col=AW_UIInk(hover_pressed?AW_DIAL_INK_PRESSED:AW_DIAL_INK_OVER);', hover)
        self.assertNotIn('223,201,159', hover)
        self.assertNotIn('aw_dialogue_palette', hover)   # the hook is set once, at the window's init
        # the unlit row: v0.0.73-dev9 drew it by text() in the letters' colour, dev11 in AW_UIColor's pick of the gold
        # (a status-bar salmon 214,154,123), the v0.0.73 release in a bare entry number
        self.assertIn('g=AW_UIInk(AW_DIAL_INK_UNLIT);', src)
        self.assertNotIn('}else text(list_x()+2,y,label(NULL,box.shown[box.top+i]),right);', src)
        self.assertNotIn('AW_UIColor(DIAL_ROW_UNLIT)', src)
        self.assertNotIn('DIAL_UNLIT_ENTRY', src)
        self.assertNotIn('DIAL_PRESSED_ENTRY', src)

    def test_the_window_shows_its_golds_through_its_own_palette(self):
        src = source()
        self.assertIn('static const unsigned long dial_golds[AW_DIAL_INKS]={AW_DIAL_GOLD_UNLIT,AW_DIAL_GOLD_OVER,'
                      'AW_DIAL_GOLD_PRESSED};', src)
        pal = body(src, 'static byte *dialogue_palette(void){')
        # none while no conversation shows, nor under the Enchanting window: its item and effect icons use the ink
        # entries (240 and 253 are in 85 and 220 icons of the v0.0.73 image); nor under the Barter window and its item
        # pictures (BARTER-UI-ICONS-62)
        self.assertIn('if(!active || ew_on() || bw_on())return NULL;', pal)
        self.assertIn('return AW_UIInkPalette(dial_golds,AW_DIAL_INKS);', pal)
        init = body(src, 'void AW_DialWindowInit(void){')
        self.assertIn('aw_dialogue_palette=dialogue_palette;', init)

    def test_the_ui_inks_are_never_picked_and_the_menu_palette_shows_them(self):
        ui = source('aw_ui.c')
        inks = [int(v) for v in re.search(r'static const byte ui_ink\[AW_UI_INKS\]=\{([\d,]+)\};', ui).group(1).split(',')]
        self.assertEqual(len(inks), 3)
        self.assertEqual(len(set(inks)), 3)
        for entry in inks:
            self.assertTrue(225 <= entry <= 253, entry)   # the reserved status-bar bank of tools/ui_palette.py
        refresh = body(ui, 'static void ramp_refresh(void) {')
        self.assertEqual(refresh.count('for(k=0;k<AW_UI_INKS;k++)ramp_skip[ui_ink[k]]=1;'), 2)   # both branches
        menu = body(ui, 'byte *AW_UIMenuPalette(void){')
        self.assertIn('if(aw_dialogue_palette){byte *p=aw_dialogue_palette();if(p)return p;}', menu)
        self.assertLess(menu.index('death_prompt()'), menu.index('aw_dialogue_palette'))
        self.assertIn("the dialogue's three golds", ui)   # the palette command names it (look book MENU-COLOURS-GAME-PALETTE)

    def test_the_native_check_reads_the_colour_after_the_mapping(self):
        native = (ROOT / 'tests/aga_ui_test.c').read_text(encoding='utf-8')
        self.assertIn('assert(shown[e*3]==want[k][0] && shown[e*3+1]==want[k][1] && shown[e*3+2]==want[k][2]);', native)
        self.assertIn('c=AW_UIColor(202,165,96);assert(c==233);', native)   # the old way's salmon, shown failing
        runner = (ROOT / 'tests/test_aga_native_source.py').read_text(encoding='utf-8')
        self.assertIn('self.compile_run("aga_ui_test.c"', runner)

    def test_the_rows_command_reports_the_drawn_colours(self):
        src = source()
        rows = body(src, 'static void rows_command(void){')
        self.assertIn('inks_report();', rows)
        report = body(src, 'static void inks_report(void){')
        self.assertIn('byte *p=AW_UIMenuPalette();', report)
        self.assertIn('Dial ink %s: entry %d shows %d %d %d, gold %d %d %d', report)

    def test_goodbye_lights_up_with_its_whole_row(self):
        """Seen on a slow machine on 1 January 2027: the topics lit up under the pointer, Goodbye stayed as it was."""
        src = source()
        find = body(src, 'static void hover_find(void){')
        self.assertIn('if(on_goodbye(mx,my)){if(!choice_count)hover_kind=HOVER_GOODBYE;return;}', find)
        self.assertLess(find.index('on_goodbye(mx,my)'), find.index('bar_at(mx,my)'))    # as a click: the button first
        draw = body(src, 'static void draw(void){')
        row = draw[draw.index('list_x(),button_y()-1,LIST_W,row_h()'):]
        self.assertIn('hover_kind==HOVER_GOODBYE?AW_UIColor(104,86,50):dark', row.split('\n')[0])
        self.assertLess(row.index('if(choice_count)for('), row.index('else if(hover_kind==HOVER_GOODBYE)for('))  # greyed stays greyed
        self.assertIn('hover_colour(0)', row[row.index('else if(hover_kind==HOVER_GOODBYE)'):].split('\n')[0])
        self.assertIn('Dial hover: goodbye (%s)', body(src, 'static void hover_report(void){'))

    def test_pane_frame_is_one_colour(self):
        src = source()
        start = src.index('DIALOGUE-ARROWS-MOVE-POINTER-60: the pane the keys work in, framed')
        frame = src[start:src.index('}', start)]
        self.assertIn('c=AW_UIColor(150,126,80)', frame)
        self.assertNotIn('hover', frame)


if __name__ == '__main__':
    unittest.main()
