"""READING-FONT-STYLE-2-AA-75: font option 2 of books, scrolls, notes and the journal, on synthetic fonts (no game data).

The converter (tools/reading_font_aa.py) and its build step (tools/prepare_reading.py prepare_paper_font): every advance
and the line as option 1's, 16 coverage levels, the bitmap glyphs inside option 1's own pixels, a refusal when option 1
is not what the inputs make, the file written beside option 1 and taken away when it cannot be made; and the contract
the engine, the Options menu, the console catalogue, the release list and the docs share. The renderer itself is
tests/aga_reading_font_test.c (tests/test_aga_native_source.py test_reading_font_option_2...)."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
import prepare_reading as reading  # noqa: E402
import prepare_ui as ui  # noqa: E402
import reading_font_aa as aa  # noqa: E402

DEJAVU = Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')


def write_fnt(fonts, stem='Magic_Cards_Regular'):
    """A bitmap font of 256 different soft-edged glyphs (a 10x16 cell at size 16, 8x12 at 12, advance 7): each reaches
    one pixel into the next glyph's cell and every third one a row above its line, as far as the game's own fonts reach
    (measured: one pixel to the right, one row up)."""
    fonts.mkdir(parents=True, exist_ok=True)
    name = stem + '_0_Lod_A'
    atlas = Image.new('RGBA', (160, 256), (255, 255, 255, 0))
    records = b''
    for c in range(256):
        x, y = (c % 16) * 10, (c // 16) * 16
        alpha = Image.new('L', (10, 16), 0)
        pixels = alpha.load()
        for j in range(16):
            for i in range(10):
                stroke = max(0, 255 - abs(i - (1 + c % 8)) * 90) if 1 <= j <= 14 else 0
                pixels[i, j] = max(stroke, 255 if j == 2 + c % 11 else 0)
        atlas.paste(Image.merge('RGBA', (Image.new('L', (10, 16), 255),) * 3 + (alpha,)), (x, y))
        f = [0.0] * 14
        f[1], f[2], f[3], f[6] = x / 160, y / 256, (x + 10) / 160, (y + 16) / 256
        f[9:14] = [10., 16., 0., -2 / 3, 17. if c % 3 == 0 else 16.]
        records += struct.pack('<14f', *f)
    fnt = fonts / (stem + '.fnt')
    fnt.write_bytes(struct.pack('<fII', 16, 1, 1) + (name.encode() + b'\0').ljust(284, b'\0') + records)
    (fonts / (name + '.tex')).write_bytes(struct.pack('<II', 160, 256) + atlas.tobytes())
    return fnt


def data_files(root):
    data = root / 'Data Files'
    fnt = write_fnt(data / 'Fonts')
    (data / 'Morrowind.esm').write_bytes(b'fixture')
    (data / 'Morrowind.bsa').write_bytes(b'fixture')
    return data, fnt


def advances(raw):
    return bytes(raw)[14:2056:8]


class Converter(unittest.TestCase):
    def check_option2(self, option1, payload, report):
        self.assertEqual(payload[:4], b'AWP1')
        self.assertEqual(payload[4:6], bytes((12, 14)))
        self.assertEqual(len(payload), 2056 + struct.unpack_from('<H', payload, 6)[0])
        self.assertLessEqual(len(payload), 26624)
        self.assertEqual(advances(payload), advances(option1))
        self.assertTrue(report['advances_equal'])
        self.assertEqual(report['bytes'], len(payload))
        self.assertEqual(report['asset'], 'gfx/reading12.awp')
        glyphs = aa.unpack(payload)
        used = set()
        for g in glyphs:
            self.assertEqual(g['zero'], 0)
            used |= set(np.unique(g['cover']).tolist())
        self.assertGreater(len(used - {0, 5, 10, 15}), 4)   # levels between option 1's four
        return glyphs

    def test_bitmap_font_every_advance_as_option_1_and_16_levels_inside_its_pixels(self):
        with tempfile.TemporaryDirectory() as tmp:
            fnt = write_fnt(Path(tmp) / 'Fonts')
            for ink in ('original', 'filled'):
                with self.subTest(ink=ink):
                    option1 = ui.pack_font(fnt, 12, paper_ink=ink)
                    payload, report = aa.build(option1, None, fnt, ink)
                    glyphs = self.check_option2(option1, payload, report)
                    self.assertEqual(report['source_mode'], 'bitmap')
                    self.assertEqual(report['kept_option1'], [])
                    for one, two in zip(aa.unpack(option1), glyphs):
                        # the same box and place, ink exactly where option 1 inks
                        self.assertEqual([one[k] for k in ('width', 'height', 'left', 'top', 'advance')],
                                         [two[k] for k in ('width', 'height', 'left', 'top', 'advance')])
                        np.testing.assert_array_equal(one['cover'] > 0, two['cover'] > 0)
                    self.assertGreater(report['glyphs']['bitmap'], 150)

    def test_the_same_input_makes_the_same_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            fnt = write_fnt(Path(tmp) / 'Fonts')
            option1 = ui.pack_font(fnt, 12)
            self.assertEqual(aa.build(option1, None, fnt)[0], aa.build(option1, None, fnt)[0])

    def test_refuses_an_option_1_its_inputs_do_not_make(self):
        with tempfile.TemporaryDirectory() as tmp:
            fnt = write_fnt(Path(tmp) / 'Fonts')
            option1 = ui.pack_font(fnt, 12)
            with self.assertRaisesRegex(ValueError, 'option 1 is not'):
                aa.build(ui.pack_font(fnt, 12, paper_ink='filled'), None, fnt, 'original')
            wider = bytearray(option1)
            wider[8 + 8 * ord('A') + 6] += 1
            with self.assertRaisesRegex(ValueError, 'option 1 is not'):
                aa.build(bytes(wider), None, fnt)
            with self.assertRaisesRegex(ValueError, '12-pixel AWF1'):
                aa.build(ui.pack_font(fnt, 14), None, fnt)
            with self.assertRaisesRegex(ValueError, 'needs the TrueType font or the bitmap font'):
                aa.build(option1)

    def test_pack_round_trip_and_limits(self):
        glyph = dict(width=3, height=1, left=0, top=0, advance=4, cover=np.array([[15, 7, 1]], np.uint8))
        payload = aa.pack([glyph] + [dict(width=0, height=0, left=0, top=0, advance=0,
                                          cover=np.zeros((0, 0), np.uint8))] * 255)
        self.assertEqual(payload[2056:], bytes((0xF7, 0x10)))
        self.assertEqual(aa.unpack(payload)[0]['cover'].tolist(), [[15, 7, 1]])
        with self.assertRaisesRegex(ValueError, 'native limits'):
            aa.pack([dict(glyph, width=33, cover=np.zeros((1, 33), np.uint8))] * 256)
        with self.assertRaisesRegex(ValueError, 'pixel bytes'):
            aa.pack([dict(width=32, height=32, left=0, top=0, advance=8, cover=np.ones((32, 32), np.uint8))] * 256)

    def test_curve_and_fit_keep_the_cell(self):
        self.assertEqual(aa.quantize(aa.curve([0., 1.])).tolist(), [0, 15])
        self.assertTrue(np.all(np.diff(aa.curve(np.linspace(0, 1, 50))) >= 0))
        edges = aa.row_edges((0, 4, 10, 13), np.asarray(aa.TUNED_ANCHORS) * aa.SUPERSAMPLE, -1, 13)
        self.assertEqual(len(edges), 16)
        self.assertTrue(np.all(np.diff(edges) > 0))
        bar = np.ones((140, 16))
        levels, lost = aa.fit(bar, -140, 1., 4, edges)
        self.assertEqual(levels.shape, (15, 4))      # rows -1..13, the advance's columns only
        self.assertLess(lost, .02)
        self.assertEqual(aa.fit(np.zeros((0, 0)), 0, 1., 4, edges), (None, 0.))

    def test_reading_letters_are_option_2_at_their_size_those_letters_only(self):
        # READING-FONT-SIZES-75: the maintainer's sizes for the v5 index, in one table: the capitals A to Z at 15,
        # Topics and Quests at 14, Cancel and Back at 13. Each file: those letters of option 2 at its size (made the
        # same way from option 1 at that size), nothing else: each letter's coverage cut to its ink, its left, top
        # (from the baseline, the last ink row of x) and advance as option 2's; a small file; option 2 at 12, a letter
        # twice, a space refused. Fails before (no pack_letters, no READING_SETS).
        # READER-BUTTON-WORDS-ILLEGIBLE-76: a scroll's button words at 13 too (engine/aga/src/aw_reader.c scroll_button)
        self.assertEqual(aa.READING_SETS, {13: 'ABCDNPSTaceiklnoprstuvx', 14: 'QTceiopstu', 15: aa.CAPITAL_LETTERS})
        self.assertEqual(aa.SCROLL_BUTTON_WORDS, ('Take', 'Close', 'Next', 'Prev', 'Steal', 'Duties', 'Accept'))
        self.assertEqual(aa.READING_SETS[13], aa.letters_of('Cancel', 'Back', *aa.SCROLL_BUTTON_WORDS))
        self.assertEqual(aa.READING_SETS[14], aa.letters_of('Topics', 'Quests'))
        self.assertEqual(aa.CAPITAL_LETTERS, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ')
        self.assertEqual(aa.SIZES, (12, 13, 14, 15))
        self.assertEqual(aa.LETTERS_ASSET % 15, 'gfx/reading-letters15.awr')
        with tempfile.TemporaryDirectory() as tmp:
            fnt = write_fnt(Path(tmp) / 'Fonts')
            for ink in ('original', 'filled'):
                for size, wanted in aa.READING_SETS.items():
                    with self.subTest(ink=ink, size=size):
                        at_size, report = aa.build(ui.pack_font(fnt, size, paper_ink=ink), None, fnt, ink, size=size)
                        self.assertEqual(at_size[4:6], bytes((size, size + 2)))
                        packed = aa.pack_letters(at_size, wanted)
                        self.assertEqual(packed[:10], b'AWR1' + bytes((size, len(wanted), 0, 0)) + packed[8:10])
                        self.assertEqual(len(packed), 10 + 8 * len(wanted) + struct.unpack_from('<H', packed, 8)[0])
                        self.assertLess(len(packed), 4096)
                        glyphs, base = aa.unpack(at_size), aa.baseline_row(aa.unpack(at_size))
                        got_size, letters = aa.unpack_letters(packed)
                        self.assertEqual((got_size, ''.join(letters)), (size, wanted))
                        for ch, got in letters.items():
                            # option 2's letter, its box cut to its ink
                            want = glyphs[ord(ch)]
                            rows = np.flatnonzero(want['cover'].any(axis=1))
                            cols = np.flatnonzero(want['cover'].any(axis=0))
                            np.testing.assert_array_equal(
                                got['cover'], want['cover'][rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1])
                            self.assertEqual((got['left'], got['top'], got['advance']),
                                             (want['left'] + cols[0], want['top'] + rows[0] - base, want['advance']))
                            self.assertTrue(got['cover'][0].any() and got['cover'][-1].any())
                            self.assertTrue(got['cover'][:, 0].any() and got['cover'][:, -1].any())
            at15 = aa.build(ui.pack_font(fnt, 15), None, fnt, size=15)[0]
            with self.assertRaisesRegex(ValueError, 'option 2 at 13 to 15'):
                aa.pack_letters(aa.build(ui.pack_font(fnt, 12), None, fnt)[0], 'A')
            with self.assertRaisesRegex(ValueError, 'distinct'):
                aa.pack_letters(at15, 'AA')
            with self.assertRaisesRegex(ValueError, 'distinct'):
                aa.pack_letters(at15, 'A B')
            with self.assertRaisesRegex(ValueError, 'reading font sizes'):
                aa.build(ui.pack_font(fnt, 16), None, fnt, size=16)

    @unittest.skipUnless(DEJAVU.is_file(), 'Optional system test font')
    def test_truetype_outlines_fitted_in_option_1_advances(self):
        with tempfile.TemporaryDirectory() as tmp:
            fnt = write_fnt(Path(tmp) / 'Fonts')
            for bitmap in (None, fnt):
                with self.subTest(bitmap=bitmap is not None):
                    option1 = ui.pack_truetype(DEJAVU, 12, bitmap)
                    payload, report = aa.build(option1, DEJAVU, bitmap)
                    self.check_option2(option1, payload, report)
                    self.assertEqual(report['source_mode'], 'ttf')
                    self.assertEqual(report['anchors_source'], 'measured')   # not the game's font
                    self.assertGreater(report['glyphs']['outline'], 90)
                    self.assertEqual(report['grid'][2], report['option1_lines'][2] + 1)
                    for kept in report['kept_option1']:
                        self.assertTrue(kept['why'])
            with self.assertRaisesRegex(ValueError, 'option 1 is not'):
                aa.build(ui.pack_truetype(DEJAVU, 12), DEJAVU, fnt)


class BuildStep(unittest.TestCase):
    def run_step(self, root, ink='filled'):
        data, _ = data_files(root) if not (root / 'Data Files').exists() else (root / 'Data Files', None)
        with contextlib.redirect_stdout(io.StringIO()) as log:
            report = reading.prepare_paper_font(data, root / 'scene', ink)
        return report, root / 'scene/id1/gfx', log.getvalue()

    def test_option_2_written_beside_option_1_for_both_inks(self):
        for ink, option1_file in (('filled', 'paper12.awf'), ('original', None)):
            with self.subTest(ink=ink), tempfile.TemporaryDirectory() as tmp:
                report, gfx, log = self.run_step(Path(tmp), ink)
                fnt = Path(tmp) / 'Data Files/Fonts/Magic_Cards_Regular.fnt'
                option1 = (gfx / option1_file).read_bytes() if option1_file else ui.pack_font(fnt, 12)
                option2 = (gfx / 'reading12.awp').read_bytes()
                self.assertEqual(option2, aa.build(option1, None, fnt, ink)[0])
                self.assertEqual(advances(option2), advances(option1))
                self.assertEqual(report['option2']['sha256'], hashlib.sha256(option2).hexdigest())
                self.assertEqual(report['option2']['option1_sha256'], report['expected_awf_sha256'])
                self.assertEqual(report, json.loads((gfx / 'paper-font-conversion.json').read_text()))
                self.assertIn('Reading font option 2 (the default): gfx/reading12.awp', log)
                # READING-FONT-SIZES-75: the reading letters beside it, each size from option 1 at that size of the
                # same inputs, one file a size, nothing else
                self.assertEqual(sorted(p.name for p in gfx.glob('reading-letters*')),
                                 ['reading-letters13.awr', 'reading-letters14.awr', 'reading-letters15.awr'])
                for size, wanted in aa.READING_SETS.items():
                    packed = (gfx / ('reading-letters%d.awr' % size)).read_bytes()
                    self.assertEqual(packed, aa.pack_letters(aa.build(ui.pack_font(fnt, size, paper_ink=ink), None,
                                                                      fnt, ink, size=size)[0], wanted))
                    self.assertEqual(report['letters'][str(size)],
                                     {'asset': 'gfx/reading-letters%d.awr' % size, 'letters': wanted,
                                      'bytes': len(packed), 'sha256': hashlib.sha256(packed).hexdigest()})
                    self.assertIn('Reading letters at %d (%s): gfx/reading-letters%d.awr, %d bytes'
                                  % (size, wanted, size, len(packed)), log)

    def test_not_made_leaves_option_1_and_takes_an_old_file_away(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gfx = root / 'scene/id1/gfx'
            gfx.mkdir(parents=True)
            (gfx / 'reading12.awp').write_bytes(b'from an earlier build')
            (gfx / 'reading-letters15.awr').write_bytes(b'from an earlier build')
            (gfx / 'reading-letters16.awr').write_bytes(b'a size no longer made')
            with patch.object(reading.reading_font_aa, 'build', side_effect=ValueError('fixture refusal')):
                report, gfx, log = self.run_step(root)
            self.assertFalse((gfx / 'reading12.awp').exists())
            self.assertEqual(list(gfx.glob('reading-letters*')), [])
            self.assertEqual(report['letters'], {str(size): {'asset': None, 'error': 'option 2 at 12 not made'}
                                                 for size in aa.READING_SETS})
            self.assertTrue((gfx / 'paper12.awf').exists())
            self.assertEqual(report['option2'], {'asset': None, 'error': 'fixture refusal'})
            self.assertIn('[warning] Reading font option 2 not made (fixture refusal)', log)


class Contract(unittest.TestCase):
    """The name of the file, the setting, its default and its words, the same in every place that uses them. Fails on
    the code before font option 2 (none of them there)."""

    def test_engine_builder_menu_console_release_and_docs_agree(self):
        ui_c = (ROOT / 'engine/aga/src/aw_ui.c').read_text(encoding='utf-8')
        self.assertIn('COM_FOpenFile("gfx/reading12.awp",&f)', ui_c)
        # READ-FONT-OLD-HIDDEN-CONSOLE-ONLY-75: the choice is not saved; the name an earlier build saved is read by nothing
        self.assertIn('static cvar_t reading_font={"aw_reading_font_session","2",false};', ui_c)
        self.assertIn('static cvar_t reading_font_retired={"aw_reading_font_option","2",false};', ui_c)
        self.assertEqual(ui_c.count('reading_font_retired'), 2)   # declared and registered, never read
        self.assertIn('Cvar_RegisterVariable(&reading_font);', ui_c)
        self.assertIn('Cvar_RegisterVariable(&reading_font_retired);', ui_c)
        self.assertIn('Cmd_AddCommand("aw_reading_font",reading_command);', ui_c)
        self.assertIn('reading_select();', ui_c[ui_c.index('void AW_UIBookBegin(void)'):])
        self.assertNotIn('reading_select', ui_c[ui_c.index('void AW_UISmallBegin(void)'):
                                                ui_c.index('void AW_UISmallEnd(void)')])
        self.assertIn('gfx / "reading12.awp"', (ROOT / 'tools/prepare_reading.py').read_text(encoding='utf-8'))
        # READ-FONT-OLD-HIDDEN-CONSOLE-ONLY-75: no Options row reads or sets it (tests/aga_menu_test.c walks the rows)
        menu = (ROOT / 'engine/aga/src/aw_menu.c').read_text(encoding='utf-8')
        self.assertNotIn('Reading font:', menu)
        self.assertNotIn('ROW_READING', menu)
        self.assertNotIn('Cvar_SetValue("aw_reading_font', menu)
        self.assertNotIn('Cvar_VariableValue("aw_reading_font', menu)
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('\nUI / CONSOLE|ui readingfont|aw_reading_font|', catalogue)
        line = next(l for l in catalogue.splitlines() if l.startswith('UI / CONSOLE|ui readingfont|'))
        self.assertIn('this session only', line)
        self.assertNotIn('Options', line)
        self.assertIn('`dbg ui readingfont`', (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        features = json.loads((ROOT / 'config/release-features.json').read_text(encoding='utf-8'))['features']
        self.assertIn('id1/gfx/reading12.awp', next(f for f in features if f['id'] == 'reading')['patterns'])
        # READING-FONT-SIZES-75: the reading letters: one name and one list of sizes for the builder, the engine and
        # the release list; let go with the paper
        self.assertEqual(aa.LETTERS_ASSET, 'gfx/reading-letters%d.awr')
        self.assertIn('sprintf(name,"gfx/reading-letters%d.awr",size);', ui_c)
        sizes = sorted(aa.READING_SETS)
        self.assertEqual(sizes, list(aa.SIZES[1:]))
        self.assertIn('#define READING_LETTER_SIZES %d ' % len(sizes), ui_c)
        self.assertIn('#define READING_LETTER_FIRST %d\n' % sizes[0], ui_c)
        self.assertEqual(sizes, list(range(sizes[0], sizes[0] + len(sizes))))
        self.assertIn('id1/gfx/reading-letters*.awr', next(f for f in features if f['id'] == 'reading')['patterns'])
        self.assertIn('letters_release();', ui_c[ui_c.index('void AW_UIPaperClose(void){'):])
        worldui = (ROOT / 'engine/aga/src/aw_worldui.c').read_text(encoding='utf-8')
        for name, size in (('V5_TAB_SIZE', 14), ('V5_CANCEL_SIZE', 13), ('V5_LETTER_SIZE', 15)):
            self.assertRegex(worldui, r'#define %s %d\b' % (name, size))
        self.assertTrue(set('TopicsQuests') <= set(aa.READING_SETS[14]))
        self.assertTrue(set('CancelBack') <= set(aa.READING_SETS[13]))
        # READER-BUTTON-WORDS-ILLEGIBLE-76: the scroll's button words are the reader's own, at the size it draws them
        reader = (ROOT / 'engine/aga/src/aw_reader.c').read_text(encoding='utf-8')
        self.assertRegex(reader, r'#define SCROLL_BUTTON_SIZE 13\b')
        boxes = reader[reader.index('reader_buttons[RB_COUNT]={'):]
        boxes = boxes[:boxes.index('};')]
        words = re.findall(r'"[a-z]+","([A-Za-z]+)"', boxes)
        self.assertEqual(words, ['Prev', 'Take', 'Close', 'Next'])
        acts = reader[reader.index('static const char *reader_button_word('):]
        acts = re.findall(r'"(Steal|Duties|Accept)"', acts[:acts.index('\n}\n')])
        self.assertEqual(set(aa.SCROLL_BUTTON_WORDS), set(words) | set(acts))
        self.assertTrue(set(''.join(aa.SCROLL_BUTTON_WORDS)) <= set(aa.READING_SETS[13]))
        page = (ROOT / 'docs/PAPER_FONT_OPTIONS.md').read_text(encoding='utf-8')
        for words in ('Font option 2', 'gfx/reading12.awp', 'dbg ui readingfont', 'this session only'):
            self.assertIn(words, page)
        self.assertNotIn('Options > Prefs > Reading font', page)
        self.assertNotIn('Prefs > Reading font', (ROOT / 'docs/KEYMAPS.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
