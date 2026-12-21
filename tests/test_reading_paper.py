# SPDX-License-Identifier: GPL-3.0-only
"""READING-PAPER-BACKGROUNDS-75: the reading screens' art (tools/prepare_reading.py prepare_paper_backgrounds) from
synthetic art, no game data: the open book's spread, the journal's index patch on the bookmark and the scroll, area
sampled to the screen with transparent edges over the dark back, flattened toward the plain paper by ONE strength
(PAPER_FLATTENING: 1.0 the default, 0.0 the art at full strength); the reading palette (the status-bar bank's 26
entries that are not window inks fitted to the paper); everything quantized onto it by the interface's own rule (never
the window inks 236, 240 and 253, never a palette ramp's entry while the palette holds its colour); the original's word
pictures scaled to the screen, their uncovered pixels the key. Before v0.0.75-dev13 the step wrote only an unused
300 x 150 scroll picture (reading/paper.awi) quantized onto the game palette, where a cream page goes to the bank's
salmon entries."""
import io
import json
from pathlib import Path
import re
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))

import numpy as np
from PIL import Image

import prepare_reading as pr


def ramps_into(pal):
    for name in pr.PAPER_RAMPS:
        for e in json.loads((ROOT / name).read_text(encoding='utf-8'))['entries']:
            pal[e['index'] * 3:e['index'] * 3 + 3] = bytes(e['rgb'])
    return pal


def grey_palette():
    """256 greys, then the two ramps' entries holding their colours (as the game palette does)."""
    pal = bytearray()
    for i in range(256):
        pal += bytes((i, i, i))
    return bytes(ramps_into(pal))


def game_like_palette():
    """As the game palette near a cream page: cool greys below 225, the status-bar bank salmon (the game's 227 is
    219,180,155), the ramps in place."""
    pal = bytearray()
    for i in range(256):
        g = i * 255 // 224 if i < 225 else 0
        pal += bytes((g, g, min(255, g + 6)))
    for i in range(225, 254):
        pal[i * 3:i * 3 + 3] = bytes((219, 180 - (i - 225) % 5 * 8, 155 - (i - 225) % 5 * 8))
    return bytes(ramps_into(pal))


def flat(w, h, rgba):
    a = np.zeros((h, w, 4), dtype=float)
    a[:, :] = rgba
    return a


def textured(w, h, rgb, seed):
    """A cream art with a fixed noise (opaque)."""
    noise = np.random.default_rng(seed).normal(0, 9, (h, w, 1))
    a = np.empty((h, w, 4))
    a[:, :, :3] = np.clip(np.asarray(rgb, dtype=float) + noise, 0, 255)
    a[:, :, 3] = 255
    return np.floor(a)


class FakeAssets:
    """Textures by path as PNG bytes (Pillow reads either through Image.open); a missing one raises KeyError, as the
    archive does."""
    def __init__(self, images):
        self.images = images

    def read(self, path):
        if path not in self.images:
            raise KeyError(path)
        out = io.BytesIO()
        Image.fromarray(self.images[path].astype('uint8'), 'RGBA').save(out, 'PNG')
        return out.getvalue()


def art(word_states=None):
    images = {'textures/tx_menubook.dds': textured(512, 256, (211, 194, 151), 1),
              'textures/tx_menubook_bookmark.dds': textured(256, 256, (205, 185, 138), 2),
              'textures/scroll.dds': textured(256, 256, (206, 190, 147), 3)}
    for word, states in (word_states or {}).items():
        for state, image in zip(pr.BUTTON_STATES, states):
            images['textures/tx_menubook_%s_%s.dds' % (word, state)] = image
    return images


def word(w=64, h=32, box=(0, 0, 40, 20), rgba=(120, 90, 60, 255)):
    a = flat(w, h, (0, 0, 0, 0))
    x0, y0, x1, y1 = box
    a[y0:y1, x0:x1] = rgba
    return a


def awi(raw):
    w, h = struct.unpack('<HH', raw[4:8])
    return w, h, np.frombuffer(raw[8:], dtype=np.uint8).reshape(h, w)


class ReadingPaper(unittest.TestCase):
    def test_spread_is_the_art_at_full_strength_and_the_plain_paper_mix_by_default(self):
        book = flat(512, 256, (100, 60, 20, 255))
        full = pr.compose_paper('spread', book=book, flattening=0.0)
        self.assertEqual(full.shape, (200, 320, 3))
        self.assertTrue((full[100, 80] == (100, 60, 20)).all())    # the art itself, unflattened
        kit = pr.compose_paper('spread', book=book)
        # the left page's middle: the full fade, 41 % of the way to the plain paper (round half up)
        want = np.floor(np.array((100, 60, 20)) + (np.array(pr.PLAIN_PAPER) - (100, 60, 20)) * 0.41 + 0.5)
        self.assertTrue((kit[100, 80] == want).all(), kit[100, 80])
        # the gutter and the outer edges keep the art: no fade there
        self.assertTrue((kit[100, 159] == (100, 60, 20)).all() and (kit[2, 80] == (100, 60, 20)).all())
        self.assertEqual(pr.PAPER_FLATTENING, 1.0)

    def test_one_strength_for_every_view(self):
        book, mark, scroll = flat(512, 256, (90, 70, 50, 255)), flat(256, 256, (60, 40, 30, 255)), flat(256, 256, (120, 100, 80, 255))
        half = {k: pr.compose_paper(k, book=book, mark=mark, scroll=scroll, flattening=0.5) for k in ('spread', 'index', 'scroll')}
        saved = pr.PAPER_FLATTENING
        try:
            pr.PAPER_FLATTENING = 0.5
            for k, image in half.items():
                self.assertTrue((pr.compose_paper(k, book=book, mark=mark, scroll=scroll) == image).all(), k)
        finally:
            pr.PAPER_FLATTENING = saved
        self.assertFalse((half['scroll'] == pr.compose_paper('scroll', scroll=scroll)).all())

    def test_transparent_edges_add_no_hidden_colour(self):
        book = flat(512, 256, (255, 0, 0, 0))   # transparent red: only the back shows
        full = pr.compose_paper('spread', book=book, flattening=0.0)
        self.assertTrue((full == pr.BOOK_BACK).all())
        half = flat(4, 1, (200, 200, 200, 255))
        half[0, 2:] = (255, 0, 0, 0)
        out = pr.area_sample(half, np.array([0.0, 4.0]), np.array([0.0, 1.0]), (0, 0, 0))
        self.assertTrue((out[0, 0] == (100, 100, 100)).all(), out)

    def test_index_patch_is_the_bookmark_over_the_spread(self):
        book, mark = flat(512, 256, (90, 70, 50, 255)), flat(256, 256, (30, 60, 90, 255))
        spread = pr.compose_paper('spread', book=book, flattening=0.0)
        index = pr.compose_paper('index', book=book, mark=mark, flattening=0.0)
        x, y, w, h = pr.INDEX_PATCH
        self.assertEqual((x, y, w, h), (165, 0, 142, 184))
        self.assertTrue((index[y:y + h, x:x + w] == (30, 60, 90)).all())
        outside = np.ones((200, 320), dtype=bool)
        outside[y:y + h, x:x + w] = False
        self.assertTrue((index[outside] == spread[outside]).all())

    def test_scroll_below_its_paper_is_the_back(self):
        scroll = flat(256, 256, (120, 100, 80, 255))
        s = pr.compose_paper('scroll', scroll=scroll, flattening=0.0)
        self.assertTrue((s[169:] == pr.BOOK_BACK).all() and (s[100, 160] == (120, 100, 80)).all())

    def test_quantized_by_the_interface_rule(self):
        pal = bytearray(grey_palette())
        # the window inks hold exact matches for these colours; the interface never picks them
        for i, rgb in ((236, (37, 49, 112)), (240, (153, 0, 0)), (253, (58, 77, 175))):
            pal[i * 3:i * 3 + 3] = bytes(rgb)
        rgb = np.array([[[37, 49, 112], [153, 0, 0], [58, 77, 175], [228, 230, 235], [10, 10, 10]]], dtype=float)
        got = pr.nearest_ui(rgb, bytes(pal))
        self.assertFalse(set(got.ravel()) & {236, 240, 253, 104})   # 104: the ice ramp's cool white, held there
        self.assertEqual(int(got[0, 4]), 10)
        # a palette that no longer holds the ramp's colour at 104: 104 is any entry again
        pal[104 * 3:104 * 3 + 3] = bytes((228, 230, 236))
        self.assertEqual(int(pr.nearest_ui(np.array([[[228, 230, 236]]], dtype=float), bytes(pal))[0, 0]), 104)

    def test_the_journal_index_reds_are_fixed_bank_entries(self):
        # JOURNAL-INDEX-LETTERS-OVERLAP-75: every colour the journal's index (layout 5) draws in red is a fixed entry of
        # the bank, so it shows exactly while the paper is shown; the game palette's reds are bank entries, and without
        # this the hover and the tab in use were drawn as the nearest other entry, a brown (96,67,36 on the
        # v0.0.75-dev11 palette). Read from the engine's own constants, so a red changed there and not here fails.
        source = (ROOT / 'engine' / 'aga' / 'src' / 'aw_worldui.c').read_text(encoding='utf-8')
        reds = re.findall(r'#define V5_(?:HOVER|TAB)_RGB 0x([0-9a-f]{6})UL', source)
        self.assertEqual(len(reds), 2)
        for value in reds:
            rgb = tuple(int(value[k:k + 2], 16) for k in (0, 2, 4))
            self.assertIn(rgb, pr.PAPER_FIXED.values(), value)
        self.assertEqual(source.count('rgb_ink(V5_HOVER_RGB)'), 1)
        self.assertEqual(source.count('rgb_ink(V5_TAB_RGB)'), 1)
        self.assertNotIn('0xaa2012', source.replace('#define V5_HOVER_RGB 0xaa2012UL', ''))
        self.assertNotIn('0x911f15', source.replace('#define V5_TAB_RGB 0x911f15UL', ''))
        # a fixed entry is one of the bank's, a window ink never, each colour once
        self.assertTrue(set(pr.PAPER_FIXED) <= set(pr.PAPER_BANK))
        self.assertEqual(len(set(pr.PAPER_FIXED.values())), len(pr.PAPER_FIXED))

    def test_the_bank_is_fitted_to_the_paper_and_the_page_stays_on_it(self):
        # the bank: 225-253 without the window inks, 26 entries
        self.assertEqual(pr.PAPER_BANK, tuple(i for i in range(225, 254) if i not in (236, 240, 253)))
        self.assertEqual(len(pr.PAPER_BANK), 26)
        game = game_like_palette()
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            report = pr.prepare_paper_backgrounds(FakeAssets(art()), game, dest)
            text = (dest / 'paper-bank.txt').read_text(encoding='ascii')
            self.assertEqual([int(line.split()[0]) for line in text.splitlines()], list(pr.PAPER_BANK))
            shown = pr.read_bank(text, game)
            with self.assertRaises(ValueError):    # an ink or an entry outside the bank is refused
                pr.read_bank('240 1 2 3\n', game)
            with self.assertRaises(ValueError):
                pr.read_bank('224 1 2 3\n', game)
            for i in range(256):   # the game palette outside the bank, the bank refitted
                if i not in pr.PAPER_BANK:
                    self.assertEqual(shown[i * 3:i * 3 + 3], game[i * 3:i * 3 + 3], i)
            self.assertNotEqual([shown[i * 3:i * 3 + 3] for i in pr.PAPER_BANK],
                                [game[i * 3:i * 3 + 3] for i in pr.PAPER_BANK])
            # three bank entries are the journal's pressed link colour and its index's two reds, exactly (the engine's
            # picks find them by their colour); the paper is fitted to the other 23
            self.assertEqual(pr.PAPER_FIXED, {250: (145, 31, 21), 251: (170, 32, 18), 252: (112, 126, 207)})
            paper = {shown[i * 3:i * 3 + 3] for i in pr.PAPER_BANK if i not in pr.PAPER_FIXED}
            self.assertGreater(len(paper), 1)
            for i, rgb in pr.PAPER_FIXED.items():
                self.assertIn('%d %d %d %d\n' % ((i,) + rgb), text)
                self.assertEqual(shown[i * 3:i * 3 + 3], bytes(rgb))
                self.assertNotIn(bytes(rgb), paper)
            for kind, (y0, y1, x0, x1) in pr.PAPER_PAGES.items():
                _, _, q = awi((dest / (kind + '.awi')).read_bytes())
                if kind == 'index':
                    px, py, pw, ph = pr.INDEX_PATCH
                    q = q[y0 - py:y1 - py, x0 - px:x1 - px]
                else:
                    q = q[y0:y1, x0:x1]
                # at most a small share of the page on an entry outside the fitted bank; the inks never
                self.assertGreaterEqual(np.isin(q, pr.PAPER_BANK).mean(), 0.85, kind)
                self.assertFalse(np.isin(q, pr.UI_WINDOW_INKS).any(), kind)
                self.assertGreaterEqual(report['pages'][kind]['on_bank'], 0.85, kind)
                self.assertLess(report['pages'][kind]['mean'], 8, kind)
            # the same page on the game palette alone: the salmon bank takes it (the fault the reading palette ends)
            rgb = pr.compose_paper('spread', book=art()['textures/tx_menubook.dds'])
            old = pr.paper_numbers(rgb, pr.nearest_ui(rgb, game), game, pr.PAPER_PAGES['spread'])
            self.assertGreater(old['mean'], report['pages']['spread']['mean'] * 2)

    def test_word_pictures_scaled_keyed_and_stacked(self):
        tone = (211, 194, 151)
        # a 40 x 20 painted word in a 64 x 32 texture: 23 x 10 on the screen (565 x 390 onto 320 x 200)
        pic = pr.word_picture([word(), word(rgba=(160, 120, 80, 255)), word(rgba=(230, 225, 175, 255))])
        self.assertEqual([c.shape[:2] for c, _ in pic], [(10, 23)] * 3)
        rgb, opaque = pr.button_rgb(pic, tone)
        self.assertEqual(rgb.shape, (30, 23, 3))
        self.assertTrue(opaque.all() and (rgb[0, 0] == (120, 90, 60)).all() and (rgb[25, 5] == (230, 225, 175)).all())
        # a pixel under half covered is the key; one at least half covered keeps its colour mixed with the page tone
        faint = pr.button_rgb(pr.word_picture([word(rgba=(0, 0, 0, 100))] * 3), tone)
        self.assertFalse(faint[1].any())
        strong = pr.button_rgb(pr.word_picture([word(rgba=(0, 0, 0, 204))] * 3), tone)
        self.assertTrue(strong[1].all())
        self.assertTrue((strong[0][0, 0] == np.floor(np.array(tone) * 0.2 + 0.5)).all(), strong[0][0, 0])
        # Next: the English texture's 7-pixel strip right of column 57 is cut before the painted box is taken
        garbage = word(box=(0, 0, 40, 20))
        garbage[:, 57:] = (255, 255, 255, 255)
        cut = pr.word_picture([word(), garbage, word()], pr.BUTTON_TRIM['next'])
        self.assertEqual(cut[0][0].shape[:2], (10, 23))
        self.assertEqual(pr.word_picture([word(), garbage, word()])[0][0].shape[:2], (16, 36))

    def test_files_written_with_buttons_and_text_fallback_words(self):
        states = [word(), word(rgba=(160, 120, 80, 255)), word(rgba=(230, 225, 175, 255))]
        narrow = [word(), word(box=(0, 0, 20, 20), rgba=(160, 120, 80, 255)), word(rgba=(230, 225, 175, 255))]
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            report = pr.prepare_paper_backgrounds(FakeAssets(art({'prev': states, 'close': narrow})), grey_palette(), dest)
            for name, (w, h) in (('spread.awi', (320, 200)), ('index.awi', (142, 184)), ('scroll.awi', (320, 200)),
                                 ('btn_prev.awi', (23, 30)), ('btn_close.awi', (23, 30))):
                raw = (dest / name).read_bytes()
                self.assertEqual(raw[:4], b'AWI1')
                self.assertEqual(struct.unpack('<HH', raw[4:8]), (w, h))
                self.assertEqual(len(raw), 8 + w * h)
                inks = set(raw[8:]) & set(pr.UI_WINDOW_INKS)
                self.assertFalse(inks - ({pr.READING_BUTTON_KEY} if name.startswith('btn_') else set()), name)
                self.assertEqual(report['files']['reading/' + name]['bytes'], 8 + w * h)
            # the 40 x 20 word fills its picture: no key pixel; each state its own 10 rows
            _, _, q = awi((dest / 'btn_prev.awi').read_bytes())
            self.assertFalse((q == pr.READING_BUTTON_KEY).any())
            self.assertEqual(len({int(q[0, 0]), int(q[10, 0]), int(q[20, 0])}), 3)
            # Close's over state paints the left half only: its right half is the key, the page shows there
            _, _, q = awi((dest / 'btn_close.awi').read_bytes())
            key = q == pr.READING_BUTTON_KEY
            self.assertFalse(key[:10].any() or key[20:].any() or key[10:20, :11].any())
            self.assertTrue(key[10:20, 12:].all())
            # a word without its pictures is not written: the engine draws it as text
            self.assertFalse((dest / 'btn_next.awi').exists())
            self.assertEqual(report['buttons_missing'], [w for w in pr.BUTTON_WORDS if w not in ('prev', 'close')])
            self.assertFalse((dest / 'paper.awi').exists())   # the unused scroll picture is no longer written
            self.assertEqual(report['flattening'], 1.0)


if __name__ == '__main__':
    unittest.main()
