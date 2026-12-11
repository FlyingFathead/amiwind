"""FONT-TTF-COVERAGE-32 / FONT-BITMAP-INDEX-32: the glyph each game byte draws, slot by slot.

The expected tables below were checked slot by slot against OpenMW 0.51 (components/fontloader/fontloader.cpp and the
iconv-made Windows-1252 and code page 437 tables in components/toutf8/tablesgen.hpp). The fonts here are synthetic:
every slot a different picture, so a slot that takes another slot's glyph shows as a changed slot.
"""
from pathlib import Path
import struct
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import font_slots as fs  # noqa: E402
import prepare_ui as ui  # noqa: E402

# Byte -> the bitmap font slot OpenMW draws (None: nothing).
EXPECTED_TARGETS = list(range(128)) + [
    95, 32, 44, 159, 44, 46, 43, 216, 94, 37, 83, 60, 79, 32, 90, 32,              # 80-8F
    32, 39, 39, 34, 34, None, 45, 45, 126, 84, 115, 62, 111, 32, 122, 89,          # 90-9F
    255, 173, 155, 156, None, 157, 221, None, 34, 99, 166, 174, 170, 45, 114, 95,  # A0-AF
    248, 241, 253, 51, 39, 230, None, 250, 44, 49, 167, 175, 172, 171, 95, 168,    # B0-BF
    65, 65, 65, 65, 142, 143, 146, 128, 69, 144, 69, 69, 73, 73, 73, 73,           # C0-CF
    68, 165, 79, 79, 79, 79, 153, 120, 79, 85, 85, 85, 154, 89, 95, 225,           # D0-DF
    133, 160, 131, 97, 132, 134, 145, 135, 138, 130, 136, 137, 141, 161, 140, 139,  # E0-EF
    100, 164, 149, 162, 147, 111, 148, 246, 111, 151, 163, 150, 129, 121, 95, 152,  # F0-FF
]
# The slots of a TrueType-made font that change: the eight ASCII codes Magic Cards.ttf draws as ornaments or another
# mark, and every byte from 80 on but the five Windows-1252 leaves undefined (a space before and after).
EXPECTED_TRUETYPE_CHANGED = [0x5B, 0x5C, 0x5D, 0x5F, 0x60, 0x7B, 0x7C, 0x7D] + [
    b for b in range(0x80, 0x100) if b not in (0x81, 0x8D, 0x8F, 0x90, 0x9D)]
# The slots of a font made from the bitmap font that change: every byte from 80 on (slot = byte before).
EXPECTED_BITMAP_CHANGED = list(range(0x80, 0x100))


def pattern(n, width, height):
    """A distinct ink picture for N: its bits row by row above the bottom row, which is always inked."""
    mask = Image.new('L', (width, height))
    for i in range(width * (height - 1)):
        if n >> i & 1:
            mask.putpixel((i % width, i // width), 255)
    for x in range(width):
        mask.putpixel((x, height - 1), 255)
    return mask


def original_glyphs():
    """The bitmap font's glyphs in its own slot order, as OriginalFont.bake gives them: each slot different."""
    return [dict(code=c, width=8, height=8, left=0, top=4, advance=9, mask=pattern(c, 8, 8)) for c in range(256)]


def truetype_char(code):
    """The character prepare_ui.rasterize_truetype draws for a byte (a space for control and undefined bytes)."""
    char = bytes([code]).decode('cp1252', errors='replace')
    return ' ' if code < 32 or code == 127 or char == '�' else char


def truetype_glyphs():
    """A TrueType font's glyphs by byte: one picture per character, so bytes drawn as the same character match."""
    out = []
    for code in range(256):
        char = truetype_char(code)
        if char == ' ':
            out.append(dict(code=code, width=0, height=0, left=0, top=0, advance=4, mask=None))
        else:
            out.append(dict(code=code, width=6, height=9, left=0, top=1, advance=7, mask=pattern(ord(char), 6, 9)))
    return out


def write_fnt(root):
    """A bitmap font (.fnt and its .tex) whose 256 slots each hold a different 8x8 picture."""
    fonts = root / 'Fonts'
    fonts.mkdir(parents=True)
    name = 'Synthetic_0_Lod_A'
    atlas = Image.new('RGBA', (128, 128), (255, 255, 255, 0))
    glyphs = b''
    for c in range(256):
        x, y = (c % 16) * 8, (c // 16) * 8
        atlas.paste(Image.merge('RGBA', (Image.new('L', (8, 8), 255),) * 3 + (pattern(c, 8, 8),)), (x, y))
        f = [0.0] * 14
        f[1], f[2], f[3], f[6] = x / 128, y / 128, (x + 8) / 128, (y + 8) / 128
        f[9:14] = [8., 8., 0., 1., 12.]
        glyphs += struct.pack('<14f', *f)
    fnt = fonts / 'Synthetic.fnt'
    fnt.write_bytes(struct.pack('<fII', 16, 1, 1) + (name.encode() + b'\0').ljust(284, b'\0') + glyphs)
    (fonts / (name + '.tex')).write_bytes(struct.pack('<II', 128, 128) + atlas.tobytes())
    return fnt


class TargetTable(unittest.TestCase):
    def test_every_byte_draws_the_slot_openmw_draws(self):
        self.assertEqual(list(fs.TARGETS), EXPECTED_TARGETS)

    def test_named_cases(self):
        self.assertEqual(fs.target(0x5B), 0x5B)     # [ stays [: the record's bracket
        self.assertEqual(fs.target(0x93), 34)       # left curly quote -> straight quote
        self.assertEqual(fs.target(0x92), 39)       # right single quote -> apostrophe
        self.assertEqual(fs.target(0xAD), 45)       # soft hyphen -> hyphen
        self.assertEqual(fs.target(0x85), 46)       # ellipsis -> full stop
        self.assertEqual(fs.target(0xE9), 130)      # e acute -> its code page 437 slot
        self.assertIsNone(fs.target(0x95))          # bullet: nothing
        self.assertEqual(fs.target(0x80), 95)       # euro sign: no glyph, the underscore
        self.assertEqual(fs.target(0x81), 32)       # undefined byte: a space


class TrueTypePath(unittest.TestCase):
    def setUp(self):
        self.truetype, self.original = truetype_glyphs(), original_glyphs()
        self.today = ui.pack_glyphs(self.truetype, 16)
        glyphs, self.sources = fs.truetype_glyphs(self.truetype, set(), self.original)
        self.glyphs = glyphs
        self.fixed = ui.pack_glyphs(glyphs, 16)

    def test_exactly_the_listed_slots_change(self):
        self.assertEqual(fs.check_changed(self.today, self.fixed, EXPECTED_TRUETYPE_CHANGED),
                         EXPECTED_TRUETYPE_CHANGED)

    def test_todays_font_fails_the_check(self):
        with self.assertRaises(ValueError):
            fs.check_changed(self.today, self.today, EXPECTED_TRUETYPE_CHANGED)

    def test_one_extra_changed_slot_fails_the_check(self):
        glyphs = [dict(g) for g in self.glyphs]
        glyphs[ord('A')]['advance'] += 1
        with self.assertRaises(ValueError):
            fs.check_changed(self.today, ui.pack_glyphs(glyphs, 16), EXPECTED_TRUETYPE_CHANGED)

    def test_brackets_take_the_original_glyph_on_the_truetype_baseline(self):
        shift = (1 + 9) - (4 + 8)   # the TrueType letters' ink ends on row 10, the original's on row 12
        for byte in b'[\\]_`{|}':
            self.assertEqual(self.sources[byte], 'original')
            self.assertEqual(self.glyphs[byte]['mask'].tobytes(), self.original[byte]['mask'].tobytes())
            self.assertEqual(self.glyphs[byte]['top'], self.original[byte]['top'] + shift)

    def test_the_baseline_is_the_lowercase_median_not_a_hanging_letter(self):
        original = [dict(g) for g in self.original]
        for c in 'ac':      # two letters hang lower; capitals are not counted at all
            original[ord(c)]['top'] += 2
        original[ord('H')]['top'] += 3
        self.assertEqual(fs.baseline_shift(self.truetype, original), -2)

    def test_curly_quotes_draw_the_truetype_straight_quote(self):
        for byte, sign in ((0x93, '"'), (0x94, '"'), (0x91, "'"), (0x92, "'"), (0x96, '-'), (0xAD, '-')):
            self.assertEqual(self.sources[byte], 'truetype')
            self.assertEqual(self.glyphs[byte]['mask'].tobytes(), self.truetype[ord(sign)]['mask'].tobytes())

    def test_accented_letters_are_composed_or_take_the_original_glyph(self):
        for byte, slot in ((0xE9, 130), (0xEF, 139), (0xFA, 163)):
            composed = fs.compose(slot, self.truetype, self.original)
            if composed is None:
                self.assertEqual(self.sources[byte], 'original')
                self.assertEqual(self.glyphs[byte]['mask'].tobytes(), self.original[slot]['mask'].tobytes())
            else:
                self.assertEqual(self.sources[byte], 'composed')
                self.assertEqual(self.glyphs[byte]['mask'].tobytes(), composed['mask'].tobytes())
        self.assertEqual(self.sources[0xC0], 'truetype')       # A grave: the original draws A
        self.assertEqual(self.sources[0x95], 'nothing')
        self.assertEqual(self.glyphs[0x95]['advance'], 0)

    def test_a_truetype_letter_without_ink_takes_the_original(self):
        glyphs, sources = fs.truetype_glyphs(self.truetype, {ord('A')}, self.original)
        for byte in (0x41, 0xC0, 0xC1, 0xC2, 0xC3):
            self.assertEqual(sources[byte], 'original')
            self.assertEqual(glyphs[byte]['mask'].tobytes(), self.original[0x41]['mask'].tobytes())

    def test_without_a_bitmap_font_an_ornament_is_never_drawn(self):
        glyphs, sources = fs.truetype_glyphs(self.truetype, set(), None)
        for byte in b'[\\]_`{|}':
            self.assertEqual(sources[byte], 'missing')
            self.assertIsNone(glyphs[byte]['mask'])
        self.assertEqual(sources[ord('A')], 'truetype')

    def test_control_codes_keep_their_glyph(self):
        for byte in list(range(32)) + [127]:
            self.assertIs(self.glyphs[byte]['mask'], self.truetype[byte]['mask'])
            self.assertEqual(self.glyphs[byte]['advance'], self.truetype[byte]['advance'])


def drawn(width, height, rows, top, left=0, advance=None):
    """A glyph from ROWS, strings of ' ' (no ink) and '#' (full ink), its first row at TOP from the line top."""
    mask = Image.new('L', (width, height))
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c == '#':
                mask.putpixel((x, y), 255)
    return dict(width=width, height=height, left=left, top=top, advance=advance or width + 1, mask=mask)


def ink(glyph):
    """{(x, y)} of a glyph's ink from the pen position and the line top."""
    return set(fs.pixels(glyph))


class Compose(unittest.TestCase):
    """An accented letter: the TrueType plain letter with the original's accent at the original's distance."""

    def setUp(self):
        blank = dict(width=0, height=0, left=0, top=0, advance=4, mask=None)
        self.truetype = [dict(blank) for _ in range(256)]
        self.original = [dict(blank) for _ in range(256)]
        body5 = ['#####'] * 5
        # TrueType: x-height on row 5, letters of five rows (5-9); its i has a dot on row 2.
        self.truetype[ord('x')] = drawn(5, 5, body5, 5)
        self.truetype[ord('e')] = drawn(5, 5, ['#####', '#   #', '#####', '#    ', '#####'], 5)
        self.truetype[ord('i')] = drawn(1, 8, ['#', ' ', ' ', '#', '#', '#', '#', '#'], 2)
        self.truetype[ord('E')] = drawn(5, 8, ['#####'] * 8, 0)
        # The original: x-height on row 6, letters of six rows (6-11); its e acute has a smaller body (rows 7-11)
        # and the acute on rows 3-4 at columns 3-4; its i diaeresis has dots on row 4 at columns 0 and 2.
        self.original[ord('x')] = drawn(6, 6, ['######'] * 6, 6)
        self.original[ord('e')] = drawn(6, 6, ['######'] * 6, 6)
        self.original[130] = drawn(6, 9, ['    #', '   # ', '      ', '      '] + ['######'] * 5, 3)
        self.original[ord('i')] = drawn(3, 8, [' # ', '   ', ' # ', ' # ', ' # ', ' # ', ' # ', ' # '], 4)
        self.original[139] = drawn(3, 8, ['# #', '   ', ' # ', ' # ', ' # ', ' # ', ' # ', ' # '], 4)
        self.original[ord('E')] = drawn(6, 9, ['######'] * 9, 3)
        self.original[144] = drawn(6, 12, ['  #   ', '      ', '      '] + ['######'] * 9, 0)

    def test_e_acute_is_the_truetype_e_with_the_original_acute_moved_by_the_x_height(self):
        glyph = fs.compose(130, self.truetype, self.original)
        letter = ink(self.truetype[ord('e')])
        accent = ink(glyph) - letter
        # The acute sat on rows 3-4, above the original's x-height (row 6): it moves up with the x-height (row 5
        # here), and keeps its place across the body's middle (the body is columns 0-5 there, 0-4 here).
        dx = round((0 + 4) / 2 - (0 + 5) / 2)
        self.assertEqual(accent, {(4 + dx, 3 - 1), (3 + dx, 4 - 1)})
        self.assertTrue(letter <= ink(glyph))
        self.assertEqual(glyph['advance'], self.truetype[ord('e')]['advance'])

    def test_i_diaeresis_drops_the_truetype_dot(self):
        glyph = fs.compose(139, self.truetype, self.original)
        got = ink(glyph)
        self.assertNotIn((0, 2), got)                       # the TrueType dot is gone
        self.assertTrue({(0, y) for y in range(5, 10)} <= got)
        self.assertEqual(got - {(0, y) for y in range(5, 10)}, {(-1, 3), (1, 3)})

    def test_no_accent_above_or_below_gives_nothing(self):
        self.original[130] = dict(self.original[ord('e')])
        self.assertIsNone(fs.compose(130, self.truetype, self.original))

    def test_a_capital_accent_above_the_line_top_falls_back_to_the_original(self):
        # E acute: the accent 3 rows above the original's capital, whose top is row 3; the TrueType E's top is row 0
        self.assertIsNone(fs.compose(144, self.truetype, self.original))
        glyphs, sources = fs.truetype_glyphs(self.truetype, set(), self.original)
        self.assertEqual(sources[0xC9], 'original')

    def test_not_an_accented_letter(self):
        for slot in (ord('e'), 0x9F, 0xE1, 0xAE):           # e, the f hook, sharp s, a guillemet
            self.assertIsNone(fs.base_letter(slot))
        self.assertEqual(fs.base_letter(130), 'e')
        self.assertEqual(fs.base_letter(128), 'C')

    def test_the_font_uses_the_composed_letter(self):
        glyphs, sources = fs.truetype_glyphs(self.truetype, set(), self.original)
        self.assertEqual(sources[0xE9], 'composed')
        self.assertEqual(ink(glyphs[0xE9]), ink(fs.compose(130, self.truetype, self.original)))
        glyphs, sources = fs.truetype_glyphs(self.truetype, {ord('e')}, self.original)
        self.assertEqual(sources[0xE9], 'original')         # no usable TrueType e: the original's glyph


class BitmapPath(unittest.TestCase):
    def test_exactly_the_listed_slots_change_in_a_baked_bitmap_font(self):
        with tempfile.TemporaryDirectory() as tmp:
            fnt = write_fnt(Path(tmp))
            today = ui.pack_glyphs(ui.OriginalFont(fnt).bake(16), 16)
            fixed = ui.pack_font(fnt, 16)
            self.assertEqual(fs.check_changed(today, fixed, EXPECTED_BITMAP_CHANGED), EXPECTED_BITMAP_CHANGED)
            with self.assertRaises(ValueError):
                fs.check_changed(today, today, EXPECTED_BITMAP_CHANGED)
            slots = fs.slot_hashes(fixed)
            base = fs.slot_hashes(today)
            self.assertEqual(slots[0x93], base[34])
            self.assertEqual(slots[0xE9], base[130])
            self.assertEqual(slots[0xC0], base[65])
            self.assertNotEqual(slots[0x95], base[0x95])
            self.assertEqual(struct.unpack_from('<HBBbbBB', fixed, 8 + 0x95 * 8)[1:], (0, 0, 0, 0, 0, 0))

    def test_one_extra_changed_slot_fails_the_check(self):
        glyphs = fs.bitmap_glyphs(original_glyphs())
        today = ui.pack_glyphs(original_glyphs(), 16)
        glyphs[0x5B] = dict(glyphs[0x5B], advance=glyphs[0x5B]['advance'] + 1)
        with self.assertRaises(ValueError):
            fs.check_changed(today, ui.pack_glyphs(glyphs, 16), EXPECTED_BITMAP_CHANGED)


class RealTrueTypeFile(unittest.TestCase):
    def test_a_system_font_with_a_bitmap_font_keeps_letters_and_takes_the_brackets_from_the_original(self):
        path = Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
        if not path.is_file():
            self.skipTest('Optional system test font')
        with tempfile.TemporaryDirectory() as tmp:
            fnt = write_fnt(Path(tmp))
            plain = ui.pack_truetype(path, 16)
            mixed = ui.pack_truetype(path, 16, fnt)
            glyphs, unusable = ui.rasterize_truetype(path, 16)
            self.assertNotIn(ord('A'), unusable)
            a, b = fs.slot_hashes(plain), fs.slot_hashes(mixed)
            for byte in b'AZaz09.,':
                self.assertEqual(a[byte], b[byte])
            for byte in b'[]{}':
                self.assertNotEqual(a[byte], b[byte])
                offset, w, h = struct.unpack_from('<HBB', mixed, 8 + byte * 8)
                self.assertEqual((w, h), (8, 8))
                self.assertEqual(struct.unpack_from('<HBB', plain, 8 + byte * 8)[1:], (0, 0))


if __name__ == '__main__':
    unittest.main()
