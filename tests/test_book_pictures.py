# SPDX-License-Identifier: GPL-3.0-only
"""The pictures of the books (BOOK-PICTURE-MARKER-SHOWN-67), on hand-made pictures, fonts, palettes and tables (no game
data): tools/book_pictures.py (a picture looked up as the original looks it up; the original art at its own size on the
game palette, its soft edges laid over the reader's page; the map view: the drawing's ink coverage masked and
area-averaged once into the screen box, the place names set afterwards at screen resolution from the table and checked
against the map's ink, the leaders and each other, a failing table refused), the books stage's card lines
(tools/prepare_books.py), the image step (tools/build_aga.py install_books) and the reader's view in the real reader
(tests/aga_bookpictures_test.c)."""
import json
import io
import os
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))

import book_pictures as bp  # noqa: E402


def palette(entries):
    """768 bytes: ENTRIES {index: (r, g, b)}, the rest a dark grey that no test colour is near."""
    raw = bytearray(bytes((7, 7, 7)) * 256)
    for i, rgb in entries.items():
        raw[i * 3:i * 3 + 3] = bytes(rgb)
    return bytes(raw)


def awr(width, height, pixels):
    return b'AWR1' + struct.pack('<HH', width, height) + b''.join(bytes(p) for p in pixels)


def block_font(width=3, height=5, advance=4):
    """An AWF1 font whose every printable glyph is a WIDTH x HEIGHT block of full coverage (3), top at 0."""
    pixels = bytes([0xFF]) * ((width * height * 2 + 7) // 8)
    head = b'AWF1' + bytes([12, 0]) + struct.pack('<H', len(pixels))
    records = b''.join(struct.pack('<HBBbbBB', 0, width, height, 0, 0, advance, 0) if 33 <= c < 127 else
                       struct.pack('<HBBbbBB', 0, 0, 0, 0, 0, advance, 0) for c in range(256))
    return head + records + pixels


class ResolveTests(unittest.TestCase):
    def test_lookup_as_the_original(self):
        files = {'bookart/map.dds', 'bookart/seal.tga', 'bookart/wide_377_253.dds', 'bookart/sub/deep.dds'}
        exists = files.__contains__
        self.assertEqual(bp.resolve('Map.tga', 377, 253, exists), 'bookart/map.dds')          # .dds first
        self.assertEqual(bp.resolve('seal.tga', 96, 96, exists), 'bookart/seal.tga')          # then its own
        self.assertEqual(bp.resolve('BookArt\\Map.TGA', 1, 1, exists), 'bookart/map.dds')     # case, slashes, prefix
        self.assertEqual(bp.resolve('wide.tga', 377, 253, exists), 'bookart/wide_377_253.dds')  # the size suffix
        self.assertEqual(bp.resolve('sub/deep.tga', 1, 1, exists), 'bookart/sub/deep.dds')
        self.assertIsNone(bp.resolve('wide.tga', 300, 200, exists))                            # no such size
        self.assertIsNone(bp.resolve('missing.tga', 10, 10, exists))
        self.assertIsNone(bp.resolve('', 10, 10, exists))


class ArtTests(unittest.TestCase):
    def png(self, size, pixels):
        from PIL import Image
        image = Image.new('RGBA', size)
        image.putdata(pixels)
        buffer = io.BytesIO()
        image.save(buffer, format='PNG')
        return buffer.getvalue()

    def test_the_texture_at_its_own_size(self):
        raw = bp.art(self.png((2, 1), [(200, 0, 0, 255), (0, 0, 0, 0)]))
        self.assertEqual(bp.parse_awr(raw), (2, 1, bytes((200, 0, 0, 255, 0, 0, 0, 0))))
        self.assertEqual(bp.awr_rgba(raw).shape, (1, 2, 4))

    def test_bad_pictures_refused(self):
        from PIL import Image
        buffer = io.BytesIO()
        Image.new('RGBA', (bp.ART_SIDE + 1, 1)).save(buffer, format='PNG')
        with self.assertRaises(ValueError):
            bp.art(buffer.getvalue())
        with self.assertRaises(ValueError):
            bp.parse_awr(b'AWR1' + struct.pack('<HH', 2, 2) + bytes(4))
        with self.assertRaises(ValueError):
            bp.parse_awr(b'XXXX' + struct.pack('<HH', 1, 1) + bytes(4))


class OriginalArtTests(unittest.TestCase):
    PAGE = (238, 221, 170)

    def pal(self):
        # 10 the page's cream, 11 the ink, 12 the colour between them, 236/240/253 the window inks (near-white and
        # near-ink: a pick that took them would be wrong), 255 black
        return palette({10: self.PAGE, 11: (40, 30, 20), 12: (139, 126, 95), 236: (250, 250, 250),
                        240: (41, 30, 20), 253: (139, 126, 96), 255: (0, 0, 0)})

    def test_page_colour_is_the_engines_pick(self):
        # nearest to white, the window inks skipped (236 is nearer white than 10)
        self.assertEqual(bp.page_colour(self.pal()), self.PAGE)
        self.assertEqual(bp.page_entry(self.pal()), 10)

    def test_soft_edges_over_the_page_clear_is_the_page_no_ink(self):
        pixels = [(40, 30, 20, 255),        # the pen: ink
                  (40, 30, 20, 128),        # half its edge: between ink and page, never cut away
                  (40, 30, 20, 0),          # clear: the reader's page
                  (40, 30, 20, bp.CLEAR - 1),
                  (238, 221, 170, 255)]     # the parchment colour itself
        out = bp.original_art(awr(5, 1, pixels), self.pal())
        self.assertEqual(out[:8], b'AWI1' + struct.pack('<HH', 5, 1))
        self.assertEqual(list(out[8:]), [11, 12, 10, 10, 10])
        self.assertFalse(set(out[8:]) & (set(bp.INKS) | {bp.TRANSPARENT}))

    def test_half_transparency_cut_would_lose_the_stroke(self):
        # the first conversion cut at half: a stroke whose edge is under it vanished; laid over the page it stays
        out = bp.original_art(awr(1, 1, [(40, 30, 20, 100)]), self.pal())
        self.assertNotEqual(out[8], 10)

    def test_usable_entries(self):
        usable = bp.usable(self.pal())
        self.assertNotIn(bp.TRANSPARENT, usable)
        for ink in bp.INKS:
            self.assertNotIn(ink, usable)
        with self.assertRaises(ValueError):
            bp.usable(b'\0' * 10)


class CardTests(unittest.TestCase):
    def test_card_round_trip(self):
        line = bp.card(7, 'Map: The Empire')
        self.assertEqual(line, '\x1c007Map: The Empire')
        self.assertEqual(bp.cards_of('text\n' + line + '\nmore\n' + bp.card(12, 'Picture')), [(7, 'Map: The Empire'),
                                                                                             (12, 'Picture')])
        for bad in ((1000, 'Map'), (-1, 'Map'), (1, ''), (1, 'x' * (bp.CARD_TEXT + 1)), (1, 'tab\there'),
                    (1, 'caf\xe9')):
            with self.assertRaises(ValueError):
                bp.card(*bad)

    def test_the_books_stage_writes_a_card_line_of_its_own(self):
        import prepare_books
        seen = []

        def picture(src, width, height, align):
            seen.append((src, width, height, align))
            return bp.card(3, 'Picture') if src != 'gone.tga' else None
        text, count = prepare_books.reduce_markup(
            '<DIV ALIGN="CENTER">Above<BR><IMG SRC="seal.tga" WIDTH="96" HEIGHT="96">Below<BR>'
            '<IMG SRC=\'gone.tga\' WIDTH=10 HEIGHT=10><BR>End', picture)
        self.assertEqual(count, 2)
        self.assertEqual(seen, [('seal.tga', 96, 96, 'C'), ('gone.tga', 10, 10, 'C')])
        self.assertEqual(text, 'Above\n\x1c003Picture\nBelow\n\nEnd')
        # inside a line a card still takes a line of its own; a paragraph before it keeps its blank line
        self.assertEqual(prepare_books.reduce_markup('A <IMG SRC="s.tga" WIDTH=1 HEIGHT=1> B<P><IMG SRC="s.tga" '
                                                     'WIDTH=1 HEIGHT=1>', picture)[0],
                         'A\n\x1c003Picture\nB\n\n\x1c003Picture')
        self.assertEqual(bp.cards_of(text), [(3, 'Picture')])
        # without a lookup every picture is left out (a picture with no file is left out, as the original does)
        self.assertNotIn('\x1c', prepare_books.reduce_markup('A<IMG SRC="seal.tga" WIDTH="9" HEIGHT="9">B')[0])

    def test_a_picture_aligned_as_the_original_aligns_it(self):
        # v0.0.76-dev3: the alignment of the DIV or P before a picture with an ALIGN, left before any; a DIV without
        # one, and a closing tag, leave it as it was (OpenMW 0.53 formatting.cpp BookFormatter::handleDiv)
        import prepare_books
        seen = []
        prepare_books.reduce_markup('<IMG SRC="a" WIDTH=1 HEIGHT=1><DIV ALIGN="right">x<IMG SRC="b" WIDTH=1 HEIGHT=1>'
                                    '</DIV><DIV>y<IMG SRC="c" WIDTH=1 HEIGHT=1><P ALIGN=Left><IMG SRC="d" WIDTH=1 '
                                    'HEIGHT=1><P align="CENTER"><IMG SRC="e" WIDTH=1 HEIGHT=1><DIV ALIGN="justify">'
                                    '<IMG SRC="f" WIDTH=1 HEIGHT=1>',
                                    lambda src, width, height, align: seen.append((src, align)))
        self.assertEqual(seen, [('a', 'L'), ('b', 'R'), ('c', 'R'), ('d', 'L'), ('e', 'C'), ('f', 'C')])

    def test_pictures_numbered_by_texture_and_named_by_the_table(self):
        import prepare_books
        raw = {'bookart/map.dds': b'map', 'bookart/seal.dds': b'seal'}

        class Art:
            exists = raw.__contains__

            @staticmethod
            def read(path):
                return raw[path]
        tables = {'maps': [{'key': 'map', 'sha256': [bp.digest(b'map')], 'card': 'Map: Somewhere'}]}
        pictures = prepare_books.Pictures(Art, tables)
        one = pictures.for_book('bk_one')
        # v0.0.76-dev3: the seal fits every page at its tag's size and no table names it: drawn in the text (up to
        # v0.0.76-dev2 its card, bp.card(0, 'Picture'), and never drawn)
        self.assertEqual(one('seal.tga', 96, 96), bp.inline(0, 96, 96, 'L', 'Picture'))
        self.assertEqual(one('Map.tga', 377, 253), bp.card(1, 'Map: Somewhere'))
        self.assertIsNone(one('missing.tga', 10, 10))
        self.assertIsNone(one('seal.tga', 0, 96))         # no size: the original skips the tag
        # a map stays a card at any size (its lettered view), and so does a texture at a second size in the text (the
        # image holds one inline picture a number) and a picture too large for the page at its tag's size
        self.assertEqual(pictures.for_book('bk_two')('map.tga', 1, 1), bp.card(1, 'Map: Somewhere'))
        self.assertEqual(pictures.for_book('bk_two')('seal.tga', 64, 64, 'C'), bp.card(0, 'Picture'))
        self.assertEqual(pictures.for_book('bk_two')('seal.tga', 240, 240, 'C'), bp.card(0, 'Picture'))
        self.assertEqual(pictures.for_book('sc_three', 1)('seal.tga', 96, 96, 'C'), bp.inline(0, 96, 96, 'C', 'Picture'))
        self.assertEqual(pictures.numbers, {'bookart/seal.dds': 0, 'bookart/map.dds': 1})
        self.assertEqual(pictures.books['bookart/map.dds'], ['bk_one', 'bk_two'])
        self.assertEqual(pictures.missing, {'missing.tga': ['bk_one']})
        self.assertEqual(pictures.lines, 6)
        self.assertEqual(pictures.inline, {'bookart/seal.dds': (96, 96)})
        self.assertEqual(pictures.papers, {'bookart/seal.dds': {0, 1}})     # on a book's page and a scroll's


class InlineTests(unittest.TestCase):
    """BOOK-PICTURE-MARKER-SHOWN-67, v0.0.76-dev3: a picture small enough for the page at its tag's size drawn in the
    text (the maintainer's design: the 96 x 96 seal drawn as it is)."""

    def test_inline_line_round_trip_and_the_rows(self):
        line = bp.inline(19, 96, 96, 'C', 'Picture')
        self.assertEqual(line, '\x1d019096096CPicture')
        text = 'personage.\n\n' + line + '\n' + bp.card(3, 'Map: Balmora') + '\n' + bp.inline(4, 127, 138, 'R', 'Seal')
        self.assertEqual(bp.inlines_of(text), [(19, 'Picture', 96, 96, 'C'), (4, 'Seal', 127, 138, 'R')])
        self.assertEqual(bp.cards_of(text), [(3, 'Map: Balmora')])
        # the rows: a card's 26 pixels take 2, the seal's 96 take 7 (each keeps 4 pixels to the next line's letters)
        self.assertEqual([bp.inline_rows(h) for h in (1, 12, 26, 27, 96, 138, 139)], [1, 1, 2, 3, 7, 10, 11])
        self.assertTrue(bp.fits_inline(127, 138))
        for width, height in ((128, 10), (127, 139), (0, 5), (5, 0), (240, 240), (377, 253)):
            self.assertFalse(bp.fits_inline(width, height), (width, height))
        for bad in ((1000, 9, 9, 'C', 'P'), (1, 128, 9, 'C', 'P'), (1, 9, 139, 'C', 'P'), (1, 9, 9, 'X', 'P'),
                    (1, 9, 9, 'LC', 'P'), (1, 9, 9, 'C', ''), (1, 9, 9, 'C', 'x' * (bp.CARD_TEXT + 1)),
                    (1, 9, 9, 'C', 'caf\xe9')):
            with self.assertRaises(ValueError):
                bp.inline(*bad)

    def test_the_rules_agree_with_the_reader(self):
        reader = (SRC / 'aw_reader.c').read_text(encoding='utf-8')
        self.assertIn('#define READER_PICTURE %d ' % ord(bp.INLINE_MARK), reader)
        self.assertIn('#define READER_CLEAR %d ' % bp.TRANSPARENT, reader)
        self.assertIn('#define READER_LEFT_W %d\n' % bp.INLINE_WIDTH, reader)
        widths = [int(v) for v in re.findall(r'#define (?:READER_LEFT_W|READER_RIGHT_W|SCROLL_W) (\d+)\n', reader)]
        self.assertEqual(min(widths), bp.INLINE_WIDTH)
        rows = re.search(r'book_rows=\{(\d+),(\d+),(\d+),(\d+),\d+,\d+\},scroll_rows=\{(\d+),(\d+),(\d+),(\d+),', reader)
        book_rows, scroll_rows = [int(v) for v in rows.groups()[:4]], [int(v) for v in rows.groups()[4:]]
        self.assertEqual(book_rows[3], bp.ROW)
        self.assertEqual(scroll_rows[3], bp.ROW)
        self.assertEqual(min((r[2] - r[1]) // r[3] + 1 for r in (book_rows, scroll_rows)), bp.INLINE_ROWS)
        self.assertIn('sprintf(path,"bookart/%03d.awd",number%1000);', reader)
        # the paper's entries: its bank and the window inks among it (tools/prepare_reading.py)
        import prepare_reading
        self.assertEqual(set(bp.PAPER_ENTRIES), set(prepare_reading.PAPER_BANK) | set(bp.INKS))

    def pal(self):
        # 20 the seal's red laid over the page by half, 21 the same over black (a pick that blended over black), 30
        # the seal's red, 230 the half red again but a paper entry (shown as paper on the page: never a pick)
        return palette({20: (216, 124, 100), 21: (100, 15, 10), 30: (200, 30, 20), 230: (216, 124, 100),
                        236: (200, 30, 20), 255: (200, 30, 20)})

    def test_the_picture_for_the_page(self):
        # area-averaged in premultiplied alpha: a clear pixel's colour (white here) never bleeds in; a soft edge over
        # the paper's colour, never over black; a clear part transparent; never the paper's entries or the inks
        red, clear, white_clear = (200, 30, 20, 255), (0, 0, 0, 0), (255, 255, 255, 0)
        raw = awr(4, 2, [red, red, red, white_clear, red, red, red, clear])
        out = bp.inline_art(raw, self.pal(), 2, 1, bp.PLAIN_PAGE)
        self.assertEqual(out[:8], b'AWI1' + struct.pack('<HH', 2, 1))
        self.assertEqual(out[8], 30)                      # all red
        self.assertEqual(out[9], 20)                      # half red over the page (216, 123.5, 99.5)
        out = bp.inline_art(awr(2, 1, [red, white_clear]), self.pal(), 1, 1)
        self.assertEqual(list(out[8:]), [20])
        self.assertEqual(list(bp.inline_art(awr(2, 1, [clear, clear]), self.pal(), 1, 1)[8:]), [bp.TRANSPARENT])
        # the edge of clear: an average alpha just under CLEAR is transparent, at CLEAR it is drawn
        faint = (200, 30, 20, 2 * bp.CLEAR - 2)
        self.assertEqual(bp.inline_art(awr(2, 1, [faint, clear]), self.pal(), 1, 1)[8], bp.TRANSPARENT)
        faint = (200, 30, 20, 2 * bp.CLEAR)
        self.assertNotEqual(bp.inline_art(awr(2, 1, [faint, clear]), self.pal(), 1, 1)[8], bp.TRANSPARENT)
        usable = bp.inline_usable(self.pal())
        self.assertFalse(set(usable) & (set(bp.PAPER_ENTRIES) | set(bp.INKS) | {bp.TRANSPARENT}))
        with self.assertRaises(ValueError):
            bp.inline_art(raw, self.pal(), 128, 1)       # wider than the narrowest column

    def test_the_paper_tone_from_the_images_reading_art(self):
        with tempfile.TemporaryDirectory() as tmp:
            id1 = Path(tmp)
            self.assertEqual(bp.paper_tone(id1, True), bp.PLAIN_PAGE)           # an image without the paper
            (id1 / 'gfx').mkdir()
            (id1 / 'reading').mkdir()
            (id1 / 'gfx/palette.lmp').write_bytes(palette({}))
            screen = bytearray([227]) * (320 * 200)
            for y in range(17, 167):
                screen[y * 320 + 25:y * 320 + 296] = bytes([228]) * 271
                screen[y * 320 + 25:y * 320 + 60] = bytes([229]) * 35     # a darker part, under half of the column
            (id1 / 'reading/scroll.awi').write_bytes(b'AWI1' + struct.pack('<HH', 320, 200) + bytes(screen))
            (id1 / 'reading/paper-bank.txt').write_text('227 0 0 0\n228 207 190 147\n229 100 90 70\n', encoding='ascii')
            self.assertEqual(bp.paper_tone(id1, True), (207, 190, 147))
            self.assertEqual(bp.paper_tone(id1, False), bp.PLAIN_PAGE)          # no spread.awi here


class MapViewTests(unittest.TestCase):
    def test_area_average_is_exact(self):
        import numpy as np
        weights = bp.area_weights(512, 298)
        self.assertTrue(np.allclose(weights.sum(axis=1), 1))
        self.assertTrue(np.allclose(bp.area_weights(4, 2), [[.5, .5, 0, 0], [0, 0, .5, .5]]))
        alpha = np.zeros((2, 4), dtype=np.uint8)
        alpha[:, :2] = 255
        self.assertTrue(np.allclose(bp.coverage(alpha, 2, 1), [[1, 0]]))

    def test_ink_shades(self):
        import numpy as np
        self.assertEqual(bp.ink_shades(np.array([0, .5, 1, 2])).tolist(), [0, 8, 15, 15])

    def test_masks_clear_inclusive_boxes(self):
        import numpy as np
        alpha = np.full((4, 4), 9, dtype=np.uint8)
        out = bp.masked(alpha, [[1, 1, 2, 2]])
        self.assertEqual(int((out == 0).sum()), 4)
        self.assertEqual(int(alpha.min()), 9)                    # the input kept
        with self.assertRaises(ValueError):
            bp.masked(alpha, [[0, 0, 4, 1]])

    def test_console_letters_set_proportionally(self):
        normal, small = bp.console_font(ROOT, 'normal'), bp.console_font(ROOT, 'small')
        self.assertEqual(normal.ink('I').shape[0], 7)
        self.assertEqual(small.ink('I').shape[0], 5)
        # cut to their ink, one pixel between glyphs, three for a space, a kern per gap
        i = normal.ink('I').shape[1]
        self.assertEqual(normal.ink('II').shape[1], 2 * i + 1)
        self.assertEqual(normal.ink('I I').shape[1], 2 * i + 1 + bp.CONSOLE_SPACE)
        self.assertEqual(normal.ink('III', [1, 2]).shape[1], 3 * i + 2 + 3)
        with self.assertRaises(ValueError):
            normal.ink('III', [1, 2, 3, 4])
        with self.assertRaises(ValueError):
            normal.ink('\x7f')

    def test_cell_font(self):
        font = bp.CellFont(block_font())
        self.assertEqual(font.ink('AB').tolist(), [[15, 15, 15, 0, 15, 15, 15]] * 5)
        with self.assertRaises(ValueError):
            bp.CellFont(block_font()[:-1])

    def fonts(self):
        return {'large': bp.CellFont(block_font()), 'small': bp.console_font(ROOT, 'normal')}

    def table(self, labels, leaders=()):
        fonts = self.fonts()
        labels = [dict(label, kern=0) for label in labels]
        for label in labels:
            label['box'] = bp.label_box(fonts, label)
        return {'box': [10, 0, 300, 200], 'masks': [], 'leaders': [list(x) for x in leaders], 'labels': labels}

    def test_labels_centred_on_their_ink(self):
        self.assertEqual(bp.label_box(self.fonts(), {'style': 'large', 'text': 'AB', 'x': 100, 'y': 50, 'shade': 15}),
                         [97, 48, 103, 52])

    def test_a_clean_table_sets_its_labels(self):
        import numpy as np
        table = self.table([{'style': 'large', 'text': 'AB', 'x': 100, 'y': 50, 'shade': 15},
                            {'style': 'small', 'text': 'Vivec', 'x': 200, 'y': 150, 'shade': 12}],
                           leaders=[(150, 180, 100)])
        self.assertEqual(bp.table_problems(table), [])
        view = np.zeros((200, 320), dtype=np.uint8)
        out, problems = bp.set_labels(view, table, self.fonts())
        self.assertEqual(problems, [])
        self.assertEqual(out[50, 97:104].tolist(), [15, 15, 15, 0, 15, 15, 15])
        self.assertEqual(int(out.max()), 15)
        self.assertEqual(set(out[150 - 4:150 + 4, 180:220].flatten().tolist()) - {0}, {12})
        self.assertEqual(out[100, 150:181].tolist(), [bp.LEADER_SHADE] * 31)

    def test_a_colliding_table_fails(self):
        # two labels whose boxes overlap; a leader through a label; a label off the screen
        overlap = self.table([{'style': 'large', 'text': 'AB', 'x': 100, 'y': 50, 'shade': 15},
                              {'style': 'small', 'text': 'Vivec', 'x': 104, 'y': 52, 'shade': 12}])
        self.assertEqual(bp.table_problems(overlap), ['AB and Vivec overlap'])
        leader = self.table([{'style': 'large', 'text': 'AB', 'x': 100, 'y': 50, 'shade': 15}], leaders=[(90, 120, 50)])
        self.assertEqual(bp.table_problems(leader), ['leader [90, 120, 50] through AB'])
        outside = self.table([{'style': 'large', 'text': 'AB', 'x': 318, 'y': 50, 'shade': 15}])
        self.assertEqual(bp.table_problems(outside), ['AB: outside the screen'])
        import numpy as np
        out, problems = bp.set_labels(np.zeros((200, 320), dtype=np.uint8), overlap, self.fonts())
        self.assertIn('AB and Vivec overlap', problems)
        self.assertTrue(any(p.startswith('Vivec: ') and p.endswith('pixels on ink') for p in problems))

    def test_a_label_on_the_maps_ink_or_a_changed_font_fails(self):
        import numpy as np
        table = self.table([{'style': 'large', 'text': 'AB', 'x': 100, 'y': 50, 'shade': 15}])
        view = np.zeros((200, 320), dtype=np.uint8)
        view[50, 99] = 3
        self.assertEqual(bp.set_labels(view, table, self.fonts())[1], ['AB: 1 pixels on ink'])
        wider = {'large': bp.CellFont(block_font(width=4, advance=5)), 'small': self.fonts()['small']}
        self.assertEqual(bp.set_labels(np.zeros((200, 320), dtype=np.uint8), table, wider)[1],
                         ['AB: measures [96, 48, 104, 52], the table records [97, 48, 103, 52]'])

    def test_map_view_and_its_picture(self):
        import numpy as np
        alpha = np.zeros((256, 512), dtype=np.uint8)
        alpha[:, :8] = 255                                  # a band of ink at the left edge
        alpha[100:110, 300:320] = 255                       # baked lettering, masked out
        table = dict(self.table([{'style': 'large', 'text': 'AB', 'x': 160, 'y': 100, 'shade': 15}]),
                     masks=[[300, 100, 319, 109]])
        shades, problems = bp.map_view(alpha, table, self.fonts())
        self.assertEqual(problems, [])
        self.assertEqual(shades.shape, (200, 320))
        self.assertEqual(int(shades[100, 10]), 15)           # the band, inside the box
        self.assertEqual(int(shades[100, 9]), 0)             # the page outside the box
        # the baked lettering (texture rows 100-109, columns 300-319: screen rows 78-85, columns 185-197) is gone
        self.assertEqual(int(shades[78:86, 185:198].max()), 0)
        self.assertGreater(int(bp.map_view(alpha, dict(table, masks=[]), self.fonts())[0][78:86, 185:198].max()), 0)
        with self.assertRaises(ValueError):
            bp.map_view(alpha, dict(table, box=[30, 0, 300, 200]), self.fonts())
        entries = {10: (238, 221, 170), 11: (40, 30, 20)}
        entries.update({20 + i: (238 - i * 14, 221 - i * 13, 170 - i * 10) for i in range(14)})
        pal = palette(entries)
        ramp = bp.shade_ramp(pal, (40, 30, 20))
        self.assertEqual((len(ramp), ramp[0], ramp[-1]), (16, 10, 11))
        data = bp.awi(shades, ramp)
        self.assertEqual(len(data), 8 + 320 * 200)
        self.assertEqual(data[:8], b'AWI1' + struct.pack('<HH', 320, 200))
        self.assertEqual(data[8 + 100 * 320 + 10], 11)
        self.assertEqual(data[8], 10)

    def test_lettered_view_from_the_images_fonts_or_refused(self):
        import numpy as np
        rgba = np.zeros((256, 512, 4), dtype=np.uint8)
        rgba[:, :8] = (40, 30, 20, 255)
        raw = b'AWR1' + struct.pack('<HH', 512, 256) + rgba.tobytes()
        pal = palette({10: (238, 221, 170), 11: (40, 30, 20)})
        doc = {'fonts': {'title': 'gfx/magic16.awf', 'large': 'gfx/magicclear12.awf'}}
        entry = dict(self.table([{'style': 'large', 'text': 'AB', 'x': 160, 'y': 100, 'shade': 15}]), console='small')
        with tempfile.TemporaryDirectory() as tmp:
            data, problems = bp.lettered(raw, doc, entry, tmp, pal)
            self.assertIsNone(data)
            self.assertTrue(problems[0].startswith('font: '))   # the image has no such font: the original art alone
            (Path(tmp) / 'gfx').mkdir()
            (Path(tmp) / 'gfx/magicclear12.awf').write_bytes(block_font())
            data, problems = bp.lettered(raw, doc, entry, tmp, pal)
            self.assertEqual((len(data), problems), (64008, []))
            on_ink = dict(entry, labels=[dict(entry['labels'][0], x=11, box=[8, 98, 14, 102])])
            data, problems = bp.lettered(raw, doc, on_ink, tmp, pal)
            self.assertIsNone(data)
            self.assertEqual(len(problems), 1)
            self.assertRegex(problems[0], r'^AB: \d+ pixels on ink$')
            # a table's own ink colour is shade 15 (the stone map's brown on its coloured picture)
            entries = {10: (238, 221, 170), 11: (40, 30, 20), 12: (36, 24, 11)}
            data, problems = bp.lettered(raw, doc, dict(entry, ink=[36, 24, 11]), tmp, palette(entries))
            self.assertEqual(data[8 + 100 * 320 + 10], 12)

    def test_joins_repair_a_cut_line(self):
        # layout v2.2's joins: a feathered stroke between the ends a mask left, the darker of the two kept
        import numpy as np
        alpha = np.zeros((20, 40), dtype=np.uint8)
        alpha[10, 30] = 250
        out = bp.joined(alpha, [[2.6, .95, [5, 10, 30, 10]]])
        self.assertEqual(int(out[10, 15]), 242)               # on the line: round(255 * .95 * 1)
        self.assertEqual(int(out[11, 15]), 170)               # one pixel off: (1.3 + .75 - 1) / 1.5 of it
        self.assertEqual(int(out[12, 15]), 8)                 # two off: the faded edge, (2.05 - 2) / 1.5
        self.assertEqual(int(out[13, 15]), 0)
        self.assertEqual(int(out[10, 30]), 250)               # darker ink kept
        self.assertEqual(int(alpha[10, 15]), 0)               # the input kept
        with self.assertRaises(ValueError):
            bp.joined(alpha, [[2, 1, [1, 10, 30, 10]]])       # its pen leaves the texture
        with self.assertRaises(ValueError):
            bp.joined(alpha, [[2, 1, [5, 10, 5, 10]]])        # a segment of no length

    def test_lines_of_any_slope_only_on_the_page(self):
        # BookArt v2.3.0's leader lines: each segment stepped along its longer side, points rounded half up
        import numpy as np
        self.assertEqual(bp.line_points([120, 119, 123, 119, 133, 111])[:5],
                         [(120, 119), (121, 119), (122, 119), (123, 119), (123, 119)])
        self.assertEqual(bp.line_points([123, 119, 133, 111])[1:4], [(124, 118), (125, 117), (126, 117)])
        self.assertEqual(bp.line_points([271, 76, 268, 76]), [(271, 76), (270, 76), (269, 76), (268, 76)])
        with self.assertRaises(ValueError):
            bp.line_points([0, 0, 3])
        table = self.table([{'style': 'large', 'text': 'AB', 'x': 100, 'y': 50, 'shade': 15}], leaders=[(150, 160, 100)])
        table['lines'] = [[150, 100, 145, 105, 140, 105]]
        view = np.zeros((200, 320), dtype=np.uint8)
        view[100, 155] = 3
        out, problems = bp.set_labels(view, dict(table, leader_shade=8), self.fonts())
        self.assertEqual(problems, [])
        self.assertEqual(out[100, 154:157].tolist(), [8, 3, 8])          # only where the map has no ink
        self.assertEqual(out[105, 140:146].tolist(), [8] * 6)
        self.assertEqual(int(out[103, 147]), 8)
        through = dict(table, lines=[[90, 45, 100, 50]])
        self.assertEqual(bp.table_problems(through), ['line [90, 45, 100, 50] through AB'])
        outside = dict(table, lines=[[310, 10, 330, 10]])
        self.assertEqual(bp.table_problems(outside), ['line [310, 10, 330, 10]: outside the screen'])

    def test_the_reading_font_and_a_boosted_heading(self):
        # an AWP1 font (reading font option 2): its 16 levels drawn as they are; a boost of 1.13 for a heading
        import numpy as np
        pixels = bytes([0xAE, 0xF0])                                       # a 3 x 1 glyph: levels 10, 14, 15
        head = b'AWP1' + bytes([12, 14]) + struct.pack('<H', len(pixels))
        records = b''.join(struct.pack('<HBBbbBB', 0, 3, 1, 0, 0, 4, 0) if c == ord('A') else
                           struct.pack('<HBBbbBB', 0, 0, 0, 0, 0, 4, 0) for c in range(256))
        font = bp.CellFont(head + records + pixels)
        fonts = {'reading': font}
        plain = {'style': 'reading', 'text': 'A', 'x': 10, 'y': 10, 'shade': 15}
        self.assertEqual(bp.label_ink(fonts, plain)[0].tolist(), [[10, 14, 15]])
        self.assertEqual(bp.label_ink(fonts, dict(plain, boost=1.13))[0].tolist(), [[11, 15, 15]])
        self.assertEqual(bp.label_ink(fonts, dict(plain, shade=14))[0].tolist(), [[9, 13, 14]])
        self.assertIn('boost', bp.entry_problem({'labels': [dict(plain, boost=3, box=[9, 10, 11, 10])]}))
        self.assertIsNone(bp.entry_problem({'labels': [dict(plain, boost=1.13, box=[9, 10, 11, 10])]}))
        self.assertTrue(np.array_equal(font.ink('AA'), [[10, 14, 15, 0, 10, 14, 15]]))

    def test_a_coloured_map_read_as_one_ink(self):
        # the stone map: its ink is the alpha times a density read from the luminance, its own gamma
        import numpy as np
        tone = {'weights': [.3, .6, .1], 'dark_below': .37, 'dark': .91, 'line': [2.48, -2.85], 'clamp': [.08, .96]}
        rgb = np.array([[[40, 40, 40], [128, 128, 128], [230, 230, 230]]], dtype=np.float64)
        self.assertTrue(np.allclose(bp.tone_density(rgb, tone), [[.91, .96, .08]]))
        alpha = np.full((512, 512), 255, dtype=np.uint8)
        colour = np.full((512, 512, 3), 128, dtype=np.uint8)
        table = dict(self.table([]), box=[83, 0, 154, 200], gamma=.81, tone=tone)
        shades, problems = bp.map_view(alpha, table, self.fonts(), colour)
        self.assertEqual(problems, [])
        self.assertEqual(int(shades[100, 100]), int(15 * .96 ** .81 + .5))
        self.assertEqual((int(shades[100, 82]), int(shades[100, 237])), (0, 0))
        with self.assertRaises(ValueError):
            bp.map_view(alpha, table, self.fonts())                       # the colour is needed

    def test_a_maps_own_narrow_letters(self):
        narrow = {'F': [7, 4, 4, 6, 4, 4, 4], 'i': [1, 0, 1, 1, 1, 1, 1]}
        entry = {'narrow': narrow,
                 'labels': [{'style': 'narrow', 'text': 'Fi', 'x': 50, 'y': 50, 'shade': 12, 'box': [48, 47, 52, 53]}]}
        fonts = bp.map_fonts({}, entry, '/nonexistent')
        self.assertEqual(fonts['narrow'].ink('Fi').tolist(), [[15, 15, 15, 0, 15], [15, 0, 0, 0, 0],
                                                             [15, 0, 0, 0, 15], [15, 15, 0, 0, 15],
                                                             [15, 0, 0, 0, 15], [15, 0, 0, 0, 15],
                                                             [15, 0, 0, 0, 15]])
        self.assertEqual(bp.label_box(fonts, entry['labels'][0]), [48, 47, 52, 53])
        self.assertIn('no glyph', bp.entry_problem(dict(entry, labels=[dict(entry['labels'][0], text='Fa')])))


class TableTests(unittest.TestCase):
    """config/book-map-labels.json: the Empire, Balmora and the Bloodmoon stone map lettered by layout v2.2 (the small
    names in the 5 x 7 console letters, the 3 x 5 a table option, the Empire's Falinesti in its own narrow letters),
    Red Mountain (both of its books), Vivec, Ald'ruhn and Sadrith Mora by BookArt v2.3.0 (their large names in the
    reading font, option 2), every other map texture of the books with its card only."""
    def test_the_repo_table(self):
        doc = bp.map_tables()
        self.assertEqual(doc['awf_shades'], [0, 5, 12, 15])
        self.assertEqual(doc['fonts']['reading'], 'gfx/reading12.awp')
        lettered = {e['key']: e for e in doc['maps'] if 'labels' in e}
        self.assertEqual(set(lettered), {'empire', 'balmora', 'redmountain', 'vivec', 'aldruhn', 'sadrithmora',
                                         'stones'})
        for key, entry in lettered.items():
            with self.subTest(key=key):
                self.assertEqual(entry.get('console', 'normal'), 'normal')
                self.assertEqual(bp.table_problems(entry), [])
                self.assertIsNone(bp.entry_problem(entry))
                self.assertTrue(entry['card'].startswith('Map'))
                left, top, width, height = entry['box']
                self.assertTrue(0 <= left and left + width <= bp.VIEW_WIDTH and top + height <= bp.VIEW_HEIGHT)
                # the small and narrow names measure as recorded with the letters the table names
                fonts = {'small': bp.console_font(ROOT, entry.get('console', 'normal'))}
                if 'narrow' in entry:
                    fonts['narrow'] = bp.BitFont(dict(entry['narrow'], **{' ': [0] * 7}), 3)
                for label in entry['labels']:
                    if label['style'] in fonts:
                        self.assertEqual(bp.label_box(fonts, label), label['box'], label['text'])
        # v2.2: the Empire's Falinesti below its marker in the narrow letters, no leader; Red Mountain for both books
        falinesti = next(l for l in lettered['empire']['labels'] if l['text'] == 'Falinesti')
        self.assertEqual((falinesti['style'], falinesti['x'], falinesti['y']), ('narrow', 138, 136))
        self.assertEqual(lettered['empire']['leaders'], [])
        self.assertEqual(lettered['redmountain']['books'], ['bk_guide_to_vvardenfell', 'bk_red_mountain_map'])
        self.assertEqual(len(lettered['stones']['labels']), 6)
        # v2.3.0: 42 lines of lettering on the four maps, the headings boosted; Ald'ruhn's map moved 9 pixels left
        v230 = ['redmountain', 'vivec', 'aldruhn', 'sadrithmora']
        self.assertEqual(sum(len(lettered[k]['labels']) for k in v230), 42)
        self.assertEqual(sorted(l['text'] for k in v230 for l in lettered[k]['labels'] if 'boost' in l),
                         ['Red Mountain', 'Region', 'Sadrith Mora', 'Vivec'])
        self.assertEqual(lettered['aldruhn']['box'], [2, 0, 298, 200])
        self.assertTrue(all(l['style'] in ('reading', 'small') for k in v230 for l in lettered[k]['labels']))
        self.assertGreaterEqual(len(doc['maps']), 7)
        self.assertEqual(bp.card_text(bp.map_entry(doc, doc['maps'][2]['sha256'][0])), doc['maps'][2]['card'])
        self.assertEqual(bp.card_text(bp.map_entry(doc, '0' * 64)), bp.PICTURE_CARD)
        text = (ROOT / bp.MAP_LABELS).read_text(encoding='utf-8')
        self.assertEqual(bp.dumps_tables(json.loads(text)), text)         # kept in the form measure writes
        self.assertFalse(re.search(r'[^\x20-\x7e\n]', text))

    def test_bad_tables_refused(self):
        good = json.loads((ROOT / bp.MAP_LABELS).read_text(encoding='utf-8'))
        cases = []
        twice = json.loads(json.dumps(good))
        twice['maps'][1]['sha256'] = twice['maps'][0]['sha256']
        cases.append(twice)
        style = json.loads(json.dumps(good))
        style['maps'][0]['labels'][0]['style'] = 'huge'
        cases.append(style)
        console = json.loads(json.dumps(good))
        console['maps'][0]['console'] = 'tiny'
        cases.append(console)
        card = json.loads(json.dumps(good))
        card['maps'][0]['card'] = 'x' * 41
        cases.append(card)
        narrow = json.loads(json.dumps(good))
        del narrow['maps'][0]['narrow']['F']                    # Falinesti's F
        cases.append(narrow)
        line = json.loads(json.dumps(good))
        line['maps'][2]['lines'] = [[198, 150, 190]]              # half a point
        cases.append(line)
        reading = json.loads(json.dumps(good))
        reading['fonts']['reading'] = 'gfx/reading12.awf'         # the reading font is an AWP1 file
        cases.append(reading)
        join = json.loads(json.dumps(good))
        join['maps'][2]['joins'][0][1] = 2                       # a strength over 1
        cases.append(join)
        shades = json.loads(json.dumps(good))
        shades['awf_shades'] = [0, 12, 5, 15]
        cases.append(shades)
        for doc in cases:
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / 'config').mkdir()
                (Path(tmp) / bp.MAP_LABELS).write_text(json.dumps(doc), encoding='utf-8')
                with self.assertRaises((ValueError, KeyError)):
                    bp.map_tables(tmp)

    def test_the_small_console_letters_are_an_option(self):
        doc = bp.map_tables()
        entry = dict(next(e for e in doc['maps'] if e['key'] == 'empire'), console='small')
        fonts = {'small': bp.console_font(ROOT, 'small')}
        labels = [dict(label, box=bp.label_box(fonts, label)) for label in entry['labels'] if label['style'] == 'small']
        self.assertEqual(bp.table_problems(dict(entry, labels=labels)), [])


class ImageStepTests(unittest.TestCase):
    def test_every_picture_as_its_original_art(self):
        import build_aga
        pal = palette({10: (238, 221, 170), 11: (40, 30, 20)})
        picture = awr(2, 1, [(40, 30, 20, 255), (0, 0, 0, 0)])
        with tempfile.TemporaryDirectory() as tmp:
            stage, id1 = Path(tmp) / 'books', Path(tmp) / 'id1'
            (stage / 'id1').mkdir(parents=True)
            (stage / 'bookart').mkdir()
            (id1 / 'gfx').mkdir(parents=True)
            (id1 / 'gfx/palette.lmp').write_bytes(pal)
            awb = b'AWB1' + bytes(36)
            (stage / 'id1/books.awb').write_bytes(awb)
            (stage / 'bookart/000.awr').write_bytes(picture)
            row = {'number': 0, 'file': 'bookart/000.awr', 'texture': 'bookart/seal.dds', 'texture_sha256': '0' * 64,
                   'card': 'Picture', 'map': None, 'sha256': bp.digest(picture)}
            receipt = {'sha256': bp.digest(awb), 'books': 0, 'picture_files': [row]}
            (stage / 'books-receipt.json').write_text(json.dumps(receipt), encoding='utf-8')
            report = build_aga.install_books(stage, id1)
            self.assertEqual((id1 / 'bookart/000.awi').read_bytes(), b'AWI1' + struct.pack('<HH', 2, 1) + bytes((11, 10)))
            self.assertFalse((id1 / 'bookart/000.awm').exists())
            self.assertEqual(report['pictures'], [{'number': 0, 'texture': 'bookart/seal.dds', 'card': 'Picture',
                                                   'awi_bytes': 10}])
            # a map row whose table entry is gone: the original art, and the reason in the report
            (stage / 'books-receipt.json').write_text(json.dumps(dict(receipt, picture_files=[dict(row, map='gone')])),
                                                      encoding='utf-8')
            report = build_aga.install_books(stage, id1)
            self.assertIn('lettering_refused', report['pictures'][0])
            # a picture that differs from its receipt stops the image
            (stage / 'bookart/000.awr').write_bytes(picture[:-1] + b'\1')
            with self.assertRaises(ValueError):
                build_aga.install_books(stage, id1)

    def test_an_inline_picture_for_the_page(self):
        # v0.0.76-dev3: a row the texts draw inline also as id1/bookart/NNN.awd at its size in the text, its clear part
        # transparent, its soft edges over the paper it lies on (here an image without the paper: the plain page)
        import build_aga
        pal = palette({10: (238, 221, 170), 30: (200, 30, 20), 20: (216, 124, 100)})
        picture = awr(4, 2, [(200, 30, 20, 255)] * 2 + [(200, 30, 20, 255), (0, 0, 0, 0)] + [(200, 30, 20, 255)] * 3 +
                      [(0, 0, 0, 0)])
        with tempfile.TemporaryDirectory() as tmp:
            stage, id1 = Path(tmp) / 'books', Path(tmp) / 'id1'
            (stage / 'id1').mkdir(parents=True)
            (stage / 'bookart').mkdir()
            (id1 / 'gfx').mkdir(parents=True)
            (id1 / 'gfx/palette.lmp').write_bytes(pal)
            awb = b'AWB1' + bytes(36)
            (stage / 'id1/books.awb').write_bytes(awb)
            (stage / 'bookart/019.awr').write_bytes(picture)
            row = {'number': 19, 'file': 'bookart/019.awr', 'texture': 'bookart/moragtong.dds',
                   'texture_sha256': '0' * 64, 'card': 'Picture', 'map': None, 'sha256': bp.digest(picture),
                   'inline': [2, 1], 'paper': 'scroll'}
            receipt = {'sha256': bp.digest(awb), 'books': 0, 'picture_files': [row]}
            (stage / 'books-receipt.json').write_text(json.dumps(receipt), encoding='utf-8')
            report = build_aga.install_books(stage, id1)
            self.assertEqual((id1 / 'bookart/019.awd').read_bytes(), b'AWI1' + struct.pack('<HH', 2, 1) + bytes((30, 20)))
            self.assertTrue((id1 / 'bookart/019.awi').is_file())            # the full view's original art as before
            self.assertEqual(report['pictures'], [{'number': 19, 'texture': 'bookart/moragtong.dds', 'card': 'Picture',
                                                   'awi_bytes': 16, 'inline': [2, 1], 'paper': 'scroll',
                                                   'tone': list(bp.PLAIN_PAGE), 'awd_bytes': 10}])
            self.assertEqual((report['inline_pictures'], report['picture_bytes']), ([19], 26))

    def test_the_release_coverage_knows_the_pictures(self):
        # the image's picture files belong to the books feature (tools/payload_coverage.py: no unexplained file)
        import fnmatch
        table = json.loads((ROOT / 'config/release-features.json').read_text(encoding='utf-8'))
        books = next(f for f in table['features'] + table['new_features'] if f['id'] == 'books')
        for name in ('id1/bookart/006.awi', 'id1/bookart/006.awm', 'id1/bookart/019.awd', 'id1/books.awb'):
            self.assertTrue(any(fnmatch.fnmatchcase(name, p) for p in books['patterns']), name)


class ReaderTests(unittest.TestCase):
    def test_the_reader_shows_cards_and_pictures(self):
        # the real reader with the image's files: cards laid out whole, Tab or a click shows the picture, Tab again,
        # the arrows, Page Up and Down, back to the same page, refusals named, nothing held after
        # (tests/aga_bookpictures_test.c); the card names no fixed letter key (PROMPT-KEYS-BOUND-75,
        # tests/test_tutorial_texts.py KeyHintCheck)
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_bookpictures_test.c', [SRC / 'aw_reader.c'],
                                               cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all',
                                                       '-Wl,--wrap=malloc', '-Wl,--wrap=free'])

    # READING-PAPER-BACKGROUNDS-75 (D3) with BOOK-PICTURE-MARKER-SHOWN-67: the cards on the paper (a book's two pages a
    # screen, a scroll's one), the real reader with stubs that record each line, frame and box
    # (tests/aga_reader_cards_test.c), one case a test. Up to v0.0.75-dev13 a card had one place, x 40 and 240 wide on
    # the one white page, which on the open book crosses the gutter, and a click on the page halves turned no page.
    def paper_case(self, case):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_reader_cards_test.c', [SRC / 'aw_reader.c'],
                                               cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'],
                                               arguments=[case])

    def test_a_card_on_the_left_page(self):
        # in the left page's column from 2 pixels above its first row's letters, its two rows taken; Tab shows it on the
        # game's palette (the paper's palette hook answers none while it is shown), Esc back to the paper
        self.paper_case('left')

    def test_a_card_on_the_right_page(self):
        # one whose second row would pass the left page's last row starts the right page whole; Tab and a click show it
        self.paper_case('right')

    def test_a_card_on_a_scroll(self):
        # in the scroll's column and rows, one page a screen; one that does not fit starts the next page whole
        self.paper_case('scroll')

    def test_a_click_on_a_card_is_not_a_page_turn(self):
        # a click on a card on either page shows it, to its frame's last pixel; one pixel past it, the page half turns
        # the pages; the buttons keep their clicks
        self.paper_case('click')

    # v0.0.76-dev3: a picture small enough for the page at its tag's size drawn in the text (the writs' seal), the real
    # reader with stubs that record each line, frame and pixel (tests/aga_reader_inline_test.c), one case a test; up to
    # v0.0.76-dev2 every picture was a card
    def inline_case(self, case):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_reader_inline_test.c', [SRC / 'aw_reader.c'],
                                               cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all',
                                                       '-Wl,--wrap=malloc', '-Wl,--wrap=free'],
                                               arguments=[case])

    def test_an_inline_picture_drawn_in_the_text(self):
        # centred, right- and left-aligned in the column from 2 pixels above its first row's letters, its clear pixels
        # the paper, its rows kept, one that does not fit below the last line starting the next page; status, the
        # information box and the screen report
        self.inline_case('layout')

    def test_an_inline_picture_read_with_its_page(self):
        # read at its page's first draw, freed on a page turn, a full-screen picture and the close; Tab and a click show
        # its original art
        self.inline_case('memory')

    def test_an_inline_picture_refused(self):
        # no file, the wrong picture, no memory: its frame, text and why at its place; too wide or too tall: a card
        self.inline_case('refused')

    def test_a_held_key_sends_one_press(self):
        # the view takes the key that closes it; the engine drops a held key's repeats before the reader sees them
        # (all but Backspace and Pause), so a key still held when the view closes never takes or closes the book
        keys = (SRC / 'keys.c').read_text(encoding='utf-8')
        repeat = keys.index('if (key != K_BACKSPACE && key != K_PAUSE && key_repeats[key] > 1')
        self.assertRegex(keys[repeat:repeat + 400], r'return;\s*// ignore most autorepeats')
        self.assertLess(repeat, keys.index('if (down && AW_IntroKey('))
        intro = (SRC / 'aw_intro.c').read_text(encoding='utf-8')
        self.assertIn('if(AW_ReaderKey(key)', intro)

    def test_the_picture_names_agree(self):
        reader = (SRC / 'aw_reader.c').read_text(encoding='utf-8')
        self.assertIn('#define READER_CARD %d ' % ord(bp.MARK), reader)
        self.assertIn('#define CARD_LINES %d ' % bp.CARD_LINES, reader)
        self.assertIn('#define CARD_TEXT %d ' % bp.CARD_TEXT, reader)
        self.assertIn('#define VIEW_SIDE %d ' % bp.ART_SIDE, reader)
        # READING-PAPER-BACKGROUNDS-75: no READER_LINES since v0.0.75-dev13 (the paper's pages are the journal's rows)
        self.assertIn('sprintf(path,"bookart/%03d.%s",number%1000,lettered?"awm":"awi");', reader)
        self.assertIn('AW_TryMalloc((size_t)n)', reader)        # read when shown, freed when the view or book closes
        self.assertIn('static void book_free(void){view_free();', reader)


if __name__ == '__main__':
    unittest.main()
