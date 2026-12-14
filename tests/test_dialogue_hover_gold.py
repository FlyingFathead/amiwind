"""DIALOGUE-HOVER-COLOURS-MISSING-73: the dialogue window's topic rows under the pointer.

The unlit topic rows were drawn in the console letters' own light colour, so the row under the pointer (OpenMW's
color_normal_over 223,201,159) came out darker and pinker than the row it lit. The maintainer picked the fix on
2026-12-13: the unlit rows in the darker gold (OpenMW's color_normal 202,165,96), the row under the pointer a lighter
gold, the held row near white, all three in the same gold hue, and the pane frame one colour in every state.
This test fails on the old code (the unlit rows drawn by text() in the letters' colour, the over colour 223,201,159).
"""
import colorsys
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WIN = ROOT / 'engine/aga/src/aw_dialwin.c'


def source():
    return WIN.read_text(encoding='utf-8')


def define(name):
    m = re.search(r'#define\s+' + name + r'\s+(\d+),(\d+),(\d+)', source())
    if not m:
        raise AssertionError(name + ' is not defined in aw_dialwin.c')
    return tuple(int(v) for v in m.groups())


def luminance(rgb):
    r, g, b = rgb
    return 0.299 * r + 0.587 * g + 0.114 * b


class DialogueHoverGold(unittest.TestCase):
    def test_three_states_are_the_maintainers_pick(self):
        self.assertEqual(define('DIAL_ROW_UNLIT'), (202, 165, 96))
        self.assertEqual(define('DIAL_ROW_OVER'), (238, 221, 170))
        self.assertEqual(define('DIAL_ROW_PRESSED'), (243, 237, 221))

    def test_each_state_is_brighter_than_the_one_below(self):
        unlit, over, pressed = (define(n) for n in ('DIAL_ROW_UNLIT', 'DIAL_ROW_OVER', 'DIAL_ROW_PRESSED'))
        self.assertLess(luminance(unlit), luminance(over))
        self.assertLess(luminance(over), luminance(pressed))
        for a, b in ((unlit, over), (over, pressed)):
            self.assertTrue(all(x <= y for x, y in zip(a, b)), (a, b))   # lighter, never a shift to another colour

    def test_all_three_are_gold_not_pink(self):
        for name in ('DIAL_ROW_UNLIT', 'DIAL_ROW_OVER', 'DIAL_ROW_PRESSED'):
            r, g, b = define(name)
            self.assertTrue(r >= g >= b, name)   # red over green over blue: a yellow-orange hue, no pink (b > g)
            hue = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)[0] * 360
            self.assertTrue(30 <= hue <= 50, (name, round(hue, 1)))

    def test_hover_uses_the_three_states(self):
        body = source().split('static void hover_colours(void){', 1)[1].split('}', 1)[0]
        self.assertIn('lit(DIAL_UNLIT_ENTRY,DIAL_ROW_OVER)', body)
        self.assertIn('hover_pressed?DIAL_PRESSED_ENTRY:normal', body)
        self.assertIn('aw_dialogue_palette=dialogue_palette', body)
        self.assertNotIn('223,201,159', body)

    def test_unlit_topic_row_is_drawn_in_the_darker_gold(self):
        src = source()
        self.assertNotIn('}else text(list_x()+2,y,label(NULL,box.shown[box.top+i]),right);', src)
        self.assertIn('g=DIAL_UNLIT_ENTRY', src)
        # v0.0.73-dev11 drew AW_UIColor(DIAL_ROW_UNLIT): the game palette's nearest entry, a status-bar salmon
        # 214,154,123, measured off the dev11 dialogue stills; the rows now draw the dialogue palette's own entries
        self.assertNotIn('g=AW_UIColor(DIAL_ROW_UNLIT)', src)

    def test_dialogue_palette_holds_the_picks_in_free_bank_entries(self):
        src = source()
        unlit = int(re.search(r'#define\s+DIAL_UNLIT_ENTRY\s+(\d+)', src).group(1))
        pressed = int(re.search(r'#define\s+DIAL_PRESSED_ENTRY\s+(\d+)', src).group(1))
        for entry in (unlit, pressed):
            self.assertTrue(225 <= entry <= 253, entry)   # the reserved bar bank of tools/ui_palette.py
        self.assertNotEqual(unlit, pressed)
        body = src.split('static byte *dialogue_palette(void){', 1)[1].split('\n}', 1)[0]
        self.assertIn('unlit[3]={DIAL_ROW_UNLIT}', body)
        self.assertIn('pressed[3]={DIAL_ROW_PRESSED}', body)
        self.assertIn('memcpy(dial_palette,host_basepal,768)', body)
        self.assertIn('dial_palette+DIAL_UNLIT_ENTRY*3,unlit,3', body)
        self.assertIn('dial_palette+DIAL_PRESSED_ENTRY*3,pressed,3', body)
        self.assertIn('if(!active || !host_basepal)return NULL;', body)

    def test_the_ui_shows_the_dialogue_palette_while_it_is_open(self):
        ui = (ROOT / 'engine/aga/src/aw_ui.c').read_text(encoding='utf-8')
        body = ui.split('byte *AW_UIMenuPalette(void){', 1)[1].split('\n}', 1)[0]
        self.assertIn('if(aw_dialogue_palette){byte *p=aw_dialogue_palette();if(p)return p;}', body)
        self.assertLess(body.index('death_prompt()'), body.index('aw_dialogue_palette'))
        self.assertIn("the dialogue's two golds", ui)   # the palette command names it (look book MENU-COLOURS-GAME-PALETTE)

    def test_pane_frame_is_one_colour(self):
        src = source()
        start = src.index('DIALOGUE-ARROWS-MOVE-POINTER-60: the pane the keys work in, framed')
        frame = src[start:src.index('}', start)]
        self.assertIn('c=AW_UIColor(150,126,80)', frame)
        self.assertNotIn('hover', frame)


if __name__ == '__main__':
    unittest.main()
