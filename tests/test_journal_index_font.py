# SPDX-License-Identifier: GPL-3.0-only
"""JOURNAL-INDEX-LETTERS-OVERLAP-75: the journal's Topics letter index measured in the game's own reading font.

The letters' boxes come from the journal's own drawing (aw_worldui.c, through tests/aga_worldui_test.c
journal_index_centred, which logs each centred text with its box); each is then drawn alone by the real renderer
(aw_ui.c, through tests/aga_reading_font_test.c centred1 / centred2) in the reading font the build makes from the
player's data (tools/prepare_reading.py prepare_paper_font: option 1 and option 2), and its inked rows and columns are
read back. Checked for both options: the 26 letters alone (A to Z, no parentheses), two columns of 13 (A to M, N to
Z), no letter's ink running into the next letter's in its column; every letter's ink inside the bookmark (x 165 to
306), on the page's paper (from row 5) and above row 160. Fails on the engine before v0.0.75-dev13 (the "( A )" rows of
11 pixels from row 12, whose ink overlapped the next row's by up to 2 rows in option 2).
READING-PAPER-BACKGROUNDS-75 D2b: the buttons Topics, Quests and Cancel in each of the four layouts (aw_journal_buttons
1 to 4), as their words (the image without the paper): no button's ink meeting a letter's or another button's, every
one on the page's paper (from row 5) above the line of keys at row 188; v1's Topics and Quests level, below the
letters; v2 to v4 under each other in that order (v2 Topics, Quests, Cancel; v3 and v4 Topics and Quests above the
letters' third row, Cancel under the last letters' rows). Fails on D2's places (Topics' ink one row under M's, with
nothing of that kind checked).
READING-PAPER-BACKGROUNDS-75 v5 (the default layout, aw_journal_buttons 5): the reading capitals at 15 made from this
data, each inside its grid cell and between the rules, I and W centred; the tabs at 14 and Cancel / Back at 13 inside
their boxes and clear of the rules (test_v5_capitals_inside_their_cells_and_centred).
READER-BUTTON-WORDS-ILLEGIBLE-76: a scroll's button words (engine/aga/src/aw_reader.c scroll_button) at 13 in the same
data, each placed as the reader places it (its ink centred in its unchanged box, baseline 183): inside its box's
columns, on the scroll's dark back (from row 168) and above the line of keys (row 188)
(test_scroll_button_words_inside_their_boxes). Before, the scroll drew the book's word pictures there, and there were no
such letters at 13.
"""
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import test_aga_native_source as native

BOOKMARK_LEFT, BOOKMARK_RIGHT, BUTTONS_ROW = 165, 306, 160
PAGE_TOP = 5   # the pages' paper from row 5 (aw_worldui.c journal_draw)
KEYS_ROW = 188  # the line of keys under the pages
LAYOUTS = (1, 2, 3, 4)   # aw_journal_buttons (D2b)
WORDS = ('Topics', 'Quests', 'Cancel')


def apart(a, b):
    """the inks of two drawn texts share no pixel"""
    return a['right'] < b['left'] or b['right'] < a['left'] or a['bottom'] < b['top'] or b['bottom'] < a['top']


def data_folder():
    """The folder with the player's Morrowind data (AMIWIND_DATA_FILES, else /owned where the build containers mount
    it), when it holds the reading font's sources; None without it."""
    from mwad import font_sources
    for value in (os.environ.get('AMIWIND_DATA_FILES'), '/owned'):
        if value and Path(value).is_dir():
            try:
                if font_sources.usable(font_sources.discover(Path(value))['magic']):
                    return Path(value)
            except (OSError, KeyError, ValueError):
                continue
    return None


def read_out(path):
    rows = []
    for line in path.read_text(encoding='utf-8').splitlines():
        x, y, w, h, left, top, right, bottom, text = line.split(' ', 8)
        rows.append({'box': tuple(map(int, (x, y, w, h))), 'left': int(left), 'top': int(top),
                     'right': int(right), 'bottom': int(bottom), 'text': text})
    return rows


@unittest.skipIf(os.name == 'nt' or not shutil.which('cc'), 'Linux host C fixtures')
@unittest.skipUnless(data_folder(), "requires the player's own Morrowind data with the reading font "
                                    "(AMIWIND_DATA_FILES, or /owned)")
class JournalIndexFont(unittest.TestCase):
    def test_letters_apart_in_both_reading_fonts(self):
        import prepare_reading
        import prepare_ui
        from mwad import font_sources
        data = data_folder()
        src = Path(native.SOURCE) / 'src'
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            # the reading fonts exactly as the build makes them from this data (option 1: gfx/book12.awf from the
            # TrueType font, or gfx/paper12.awf from the bitmap one; option 2: gfx/reading12.awp)
            prepare_reading.prepare_paper_font(data, tmp / 'scene')
            gfx = tmp / 'scene' / 'id1' / 'gfx'
            self.assertTrue((gfx / 'reading12.awp').is_file(), 'option 2 was not made from this data')
            magic = font_sources.discover(data)['magic']
            if not (gfx / 'book12.awf').is_file() and magic['bitmap_ready']:
                # the small UI's own font from the bitmap one (the UI converter's gfx/magic12.awf), under paper12
                (gfx / 'magic12.awf').write_bytes(prepare_ui.pack_font(magic['bitmap_path'], 12))
            # the index's boxes as the journal draws them, in each of the buttons' layouts; one file for the renderer
            id1 = tmp / 'scene' / 'id1'
            native.NativeSourceTests().compile_run(
                'aga_worldui_test.c', [src / n for n in (
                    'aw_worldui.c', 'aw_mapfog.c', 'aw_mapmarks.c', 'aw_listbox_rules.c', 'aw_msgbox_rules.c',
                    'aw_questbook.c', 'aw_jhist.c', 'aw_ledger.c', 'aw_textdef.c', 'aw_inventory.c', 'aw_state.c',
                    'aw_save_codec.c', 'mathlib.c')],
                defines=['AW_INVENTORY_RULES_ONLY', 'AW_TEXTDEF_HOST_TEST'],
                cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'],
                argument_sets=[('journal_index_centred', str(id1 / ('centred_v%d.txt' % v)), str(v))
                               for v in LAYOUTS])
            logged = [(id1 / ('centred_v%d.txt' % v)).read_text(encoding='utf-8').splitlines() for v in LAYOUTS]
            (id1 / 'centred.txt').write_text(''.join(line + '\n' for lines in logged for line in lines),
                                             encoding='utf-8')
            # each drawn again by the real renderer, in option 1 and option 2
            native.NativeSourceTests().compile_run(
                'aga_reading_font_test.c',
                [src / 'aw_layout.c', ROOT / 'tests' / 'aga_reading_font_links.c', src / 'aw_questbook.c'],
                cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all', '-Wl,--wrap=malloc'],
                argument_sets=[(str(tmp / 'scene' / 'id1'), 'centred1'), (str(tmp / 'scene' / 'id1'), 'centred2')])
            for option in (1, 2):
                every = read_out(id1 / ('centred_out%d.txt' % option))
                self.assertEqual(len(every), sum(len(lines) for lines in logged))
                for v, lines in zip(LAYOUTS, logged):
                    drawn, every = every[:len(lines)], every[len(lines):]
                    index = [d for d in drawn if d['box'][0] >= BOOKMARK_LEFT and d['box'][1] < BUTTONS_ROW
                             and d['text'] not in WORDS]
                    buttons = {d['text']: d for d in drawn if d['text'] in WORDS}
                    with self.subTest(option=option, layout=v):
                        # the letters alone, A to Z, in the journal's order
                        self.assertEqual([d['text'] for d in index], [chr(65 + k) for k in range(26)])
                        columns = (index[:13], index[13:])
                        self.assertTrue(all(len({d['box'][0] for d in c}) == 1 for c in columns))
                        self.assertLess(columns[0][0]['box'][0], columns[1][0]['box'][0])
                        for d in index:
                            self.assertGreaterEqual(d['top'], PAGE_TOP, d)
                            self.assertGreaterEqual(d['left'], BOOKMARK_LEFT, d)
                            self.assertLessEqual(d['right'], BOOKMARK_RIGHT, d)
                            self.assertLess(d['bottom'], BUTTONS_ROW, d)
                        # no letter's ink runs into the next one's (0 empty rows between them is the least)
                        for c in columns:
                            for above, below in zip(c, c[1:]):
                                self.assertGreaterEqual(below['top'] - above['bottom'] - 1, 0,
                                                        '%s and %s overlap' % (above['text'], below['text']))
                        # the buttons: inked, on the page above the keys' line, apart from every letter and each other
                        self.assertEqual(sorted(buttons), sorted(WORDS))
                        for word in WORDS:
                            b = buttons[word]
                            self.assertGreaterEqual(b['left'], 0, b)
                            self.assertGreaterEqual(b['top'], PAGE_TOP, b)
                            self.assertLess(b['bottom'], KEYS_ROW, b)
                            for d in index:
                                self.assertTrue(apart(b, d), '%s meets %s: %s %s' % (word, d['text'], b, d))
                        for a, b in ((0, 1), (0, 2), (1, 2)):
                            self.assertTrue(apart(buttons[WORDS[a]], buttons[WORDS[b]]))
                        topics, quests, cancel = (buttons[w] for w in WORDS)
                        if v == 1:   # level, under the letters
                            self.assertEqual(topics['box'][1], quests['box'][1])
                            self.assertGreater(topics['top'], max(d['bottom'] for d in index))
                        else:        # under each other, in that order
                            self.assertLess(topics['bottom'], quests['top'])
                            self.assertLess(quests['bottom'], cancel['top'])
                        if v >= 3:   # Topics and Quests in the first three rows' height, Cancel in the last rows'
                            self.assertLess(quests['bottom'], columns[0][3]['top'] + 1)
                            self.assertGreaterEqual(cancel['top'], columns[0][12]['top'] - 1)

    def test_v5_capitals_inside_their_cells_and_centred(self):
        # READING-PAPER-BACKGROUNDS-75 v5 (READING-FONT-SIZES-75): the reading capitals at 15 the build makes from this
        # data, placed as the journal places them (aw_worldui.c capital_on_base: the ink's left at the cell's centre less
        # half its width, its baseline 5 under the cell's centre row; tests/aga_reading_font_test.c shows the renderer
        # draws each exactly in that box): every letter's ink inside its 18 x 24 cell and between the two rules (rows 36
        # and 138), one free column at least between neighbours, the narrow I and the wide W centred on their cells
        # within half a pixel. The words at their sizes (Topics and Quests at 14, baseline 24, Cancel and Back at 13,
        # baseline 159, each centred by its width as aw_worldui.c sized_on_base centres it): inside their boxes, the
        # tabs and Topics' underline (6 under the baseline) above the upper rule's diamond (rows 34 to 38), Cancel and
        # Back under the lower one's (rows 136 to 140). Before v5 there were no letters at these sizes.
        import prepare_reading
        import reading_font_aa
        data = data_folder()
        with tempfile.TemporaryDirectory() as tmp:
            prepare_reading.prepare_paper_font(data, Path(tmp) / 'scene')
            sets = {size: reading_font_aa.unpack_letters(
                (Path(tmp) / 'scene' / 'id1' / (reading_font_aa.LETTERS_ASSET % size)).read_bytes())
                for size in reading_font_aa.READING_SETS}
        self.assertEqual({size: got[0] for size, got in sets.items()}, {13: 13, 14: 14, 15: 15})
        for size, word, cx, base, box in ((14, 'Topics', 204, 24, (176, 9, 56, 23)),
                                          (14, 'Quests', 266, 24, (238, 9, 56, 23)),
                                          (13, 'Cancel', 235, 159, (204, 145, 62, 20)),
                                          (13, 'Back', 235, 159, (204, 145, 62, 20))):
            glyphs = sets[size][1]
            pen = sum(glyphs[ch]['advance'] for ch in word)
            x, inks = cx - pen // 2, []
            for ch in word:
                g = glyphs[ch]
                inks.append((x + g['left'], base + g['top'], x + g['left'] + g['width'] - 1,
                             base + g['top'] + g['height'] - 1))
                x += g['advance']
            left, top = min(i[0] for i in inks), min(i[1] for i in inks)
            right, bottom = max(i[2] for i in inks), max(i[3] for i in inks)
            with self.subTest(word=word):
                self.assertGreaterEqual(left, box[0])
                self.assertLess(right, box[0] + box[2])
                self.assertGreaterEqual(top, box[1])
                self.assertLess(bottom, box[1] + box[3])
                if base == 24:
                    self.assertLess(bottom, base + 6)   # the underline under the ink, not through it
                    self.assertLess(base + 6, 34)
                else:
                    self.assertGreater(top, 140)
        letters = sets[15][1]
        rows = ('ABCDEFG', 'HIJKLM', 'NOPQRST', 'UVWXYZ')
        for r, row in enumerate(rows):
            cy, previous = 51 + 24 * r, None
            for i, ch in enumerate(row):
                cx = 235 + (2 * i - (len(row) - 1)) * 9
                g = letters[ch]
                left, top = cx - g['width'] // 2, cy + 5 + g['top']
                right, bottom = left + g['width'] - 1, top + g['height'] - 1
                with self.subTest(letter=ch):
                    self.assertGreaterEqual(left, cx - 9)
                    self.assertLess(right, cx + 9)
                    self.assertGreaterEqual(top, max(cy - 12, 37))
                    self.assertLess(bottom, min(cy + 12, 138))
                    self.assertTrue(g['cover'][:, 0].any() and g['cover'][:, -1].any())   # the box is the ink's
                    if previous is not None:
                        self.assertGreater(left - previous, 1)
                    if ch in 'IW':
                        self.assertLessEqual(abs((left + right) / 2 - cx), .5)
                previous = right

    def test_scroll_button_words_inside_their_boxes(self):
        import prepare_reading
        import reading_font_aa
        data = data_folder()
        with tempfile.TemporaryDirectory() as tmp:
            prepare_reading.prepare_paper_font(data, Path(tmp) / 'scene')
            size, glyphs = reading_font_aa.unpack_letters(
                (Path(tmp) / 'scene' / 'id1' / (reading_font_aa.LETTERS_ASSET % 13)).read_bytes())
        self.assertEqual(size, 13)
        # aw_reader.c reader_buttons: Prev, Take (and Steal, Duties, Accept in its place), Close, Next
        boxes = {'Prev': (14, 36), 'Take': (60, 40), 'Steal': (60, 40), 'Duties': (60, 40), 'Accept': (60, 40),
                 'Close': (196, 36), 'Next': (270, 32)}
        self.assertEqual(set(boxes), set(reading_font_aa.SCROLL_BUTTON_WORDS))
        for word, (bx, bw) in boxes.items():
            pen, lo, hi, top, bottom = 0, None, None, None, None
            for ch in word:   # aw_ui.c AW_UIReadingMeasure: the ink's left and width from the pen's start
                g = glyphs[ch]
                left = pen + g['left']
                lo = left if lo is None else min(lo, left)
                hi = left + g['width'] if hi is None else max(hi, left + g['width'])
                top = g['top'] if top is None else min(top, g['top'])
                bottom = g['top'] + g['height'] - 1 if bottom is None else max(bottom, g['top'] + g['height'] - 1)
                pen += g['advance']
            x = bx + (bw - (hi - lo)) // 2 - lo   # scroll_button's pen start
            with self.subTest(word=word):
                self.assertGreaterEqual(x + lo, bx)
                self.assertLessEqual(x + hi, bx + bw)
                self.assertLessEqual(abs((x + lo) - bx - (bx + bw - (x + hi))), 1)   # centred within a pixel
                self.assertGreaterEqual(183 + top, 168)
                self.assertLess(183 + bottom, KEYS_ROW)


if __name__ == '__main__':
    unittest.main()
