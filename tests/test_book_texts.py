"""The book texts stage (BOOK-READER-58): tools/prepare_books.py on hand-made records (no game data), its place in
the build (a stage of its own beside the focus table, depending on nothing, read by the image only) and the engine
side (aw_reader.c reads books.awb by record id; the hook switches "E: Read" on)."""
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))


def sub(tag, data):
    return tag.encode('ascii') + struct.pack('<I', len(data)) + data


def record(tag, *fields, flags=0):
    body = b''.join(fields)
    return tag.encode('ascii') + struct.pack('<IiI', len(body), 0, flags) + body


def book(ident, name, text, enchant=b'', scroll=0):
    fields = [sub('NAME', ident + b'\0'), sub('FNAM', name + b'\0'),
              sub('BKDT', struct.pack('<fiiii', 1, 5, scroll, -1, 0)), sub('TEXT', text)]
    if enchant:
        fields.append(sub('ENAM', enchant + b'\0'))
    return record('BOOK', *fields)


def gmst(name, value):
    return record('GMST', sub('NAME', name + b'\0'), sub('STRV', value))


def entries(payload, flags=None):
    """{id: text} of an AWB1 file; FLAGS (a dict, when given) gets each entry's scroll bit"""
    count = struct.unpack_from('<I', payload, 4)[0]
    out = {}
    for i in range(count):
        e = payload[40 + 40 * i: 80 + 40 * i]
        offset, length = struct.unpack_from('<II', e, 32)
        ident = e[:32].rstrip(b'\0').decode()
        if flags is not None:
            flags[ident] = bool(length & 0x80000000)
        out[ident] = payload[offset:offset + (length & 0x7fffffff)]
    return out


class BookStageTests(unittest.TestCase):
    def test_markup_reduced_to_lines_and_pictures(self):
        import prepare_books
        source = ('<DIV ALIGN="CENTER"><FONT COLOR="000000" SIZE="3" FACE="Magic Cards">Title<BR>by Someone<P>'
                  'First  line &amp; more.<BR>\r\n<IMG SRC="tx_menubook_firmament.dds" WIDTH="200" HEIGHT="100"><BR>End'
                  '</FONT>')
        # BOOK-PICTURE-MARKER-SHOWN-67: a picture is its card line or its inline line (tests/test_book_pictures.py), on
        # a line of its own
        text, pictures = prepare_books.reduce_markup(source, lambda src, w, h, align: '\x1c000Picture')
        self.assertEqual(pictures, 1)
        self.assertEqual(text, 'Title\nby Someone\n\nFirst line & more.\n\x1c000Picture\nEnd')
        self.assertNotIn('<', text)
        # a picture whose texture the game data does not have is left out, as the original leaves it out
        text, pictures = prepare_books.reduce_markup(source, lambda src, w, h, align: None)
        self.assertEqual((text, pictures), ('Title\nby Someone\n\nFirst line & more.\n\nEnd', 1))

    def test_readable_books_only_sorted_with_words(self):
        import prepare_books
        raw = (record('TES3', sub('HEDR', b'\0' * 300)) + gmst(b'sTake', b'Take') + gmst(b'sClose', b'Close') +
               book(b'bk_Zeta', b'Zeta', b'Z<BR>text') + book(b'bk_alpha', b'Alpha', b'A text') +
               book(b'sc_magic', b'Magic Scroll', b'words', enchant=b'sc_ench'))
        books, scrolls = prepare_books.books_of(raw)
        self.assertEqual(scrolls, 1)
        payload, left = prepare_books.encode(books, prepare_books.labels_of(raw))
        self.assertEqual(left, {})
        self.assertEqual(payload[:4], b'AWB1')
        self.assertEqual(payload[8:24].rstrip(b'\0'), b'Take')
        self.assertEqual(payload[24:40].rstrip(b'\0'), b'Close')
        found = entries(payload)
        self.assertEqual(list(found), ['bk_alpha', 'bk_zeta'])         # folded, byte order (the engine's search)
        self.assertEqual(found['bk_zeta'], b'Zeta\nZ\ntext')
        self.assertNotIn(b'\0', b''.join(found.values()))

    def test_a_scroll_is_marked_in_its_length(self):
        # READING-PAPER-BACKGROUNDS-75 (D3): the record's BKDT scroll flag as the index length's top bit, so the reader
        # shows a scroll or letter on the original's scroll and a book on its open book; a book's entry stays as it was
        # (a file written before the flag reads as all books: tests/aga_reader_paper_test.c)
        import prepare_books
        raw = (record('TES3', sub('HEDR', b'\0' * 300)) + book(b'bk_tome', b'Tome', b'Pages') +
               book(b'sc_note', b'A Note', b'Meet me<BR>at dusk', scroll=1))
        books, _ = prepare_books.books_of(raw)
        self.assertEqual({b[0]: b[4] for b in books}, {'bk_tome': 0, 'sc_note': 1})
        payload, left = prepare_books.encode(books)
        self.assertEqual(left, {})
        flags = {}
        found = entries(payload, flags)
        self.assertEqual(flags, {'bk_tome': False, 'sc_note': True})
        self.assertEqual(found['sc_note'], b'A Note\nMeet me\nat dusk')
        self.assertEqual(found['bk_tome'], b'Tome\nPages')
        self.assertEqual(prepare_books.SCROLL_FLAG, 0x80000000)
        self.assertGreater(prepare_books.SCROLL_FLAG, prepare_books.MAX_TEXT)     # never a length
        reader = (ROOT / 'engine/aga/src/aw_reader.c').read_text(encoding='utf-8')
        self.assertIn('#define AWB_SCROLL 0x80000000UL', reader)
        self.assertIn('scroll=(size&AWB_SCROLL)!=0;size&=~AWB_SCROLL;', reader)
        # a row without the flag (the four fields of before) is a book
        payload, _ = prepare_books.encode([('bk_old', 'Old', 'Text', 0)])
        flags = {}
        entries(payload, flags)
        self.assertEqual(flags, {'bk_old': False})

    def test_a_writs_seal_is_drawn_in_its_text(self):
        # BOOK-PICTURE-MARKER-SHOWN-67 (v0.0.76-dev3): the Morag Tong writs' markup (a scroll: its last lines, the
        # centred seal at 96 x 96) gives the seal's inline line, centred as its DIV says, on a scroll's paper; up to
        # v0.0.76-dev2 it was a card line ('\x1c000Picture') and the seal was never drawn on the page
        import book_pictures
        import prepare_books
        art = {'bookart/moragtong.tga': b'seal'}

        class Art:
            exists = art.__contains__

            @staticmethod
            def read(path):
                return art[path]
        markup = (b'The afore-mentioned personage.<BR>\r\n<BR>\r\n<DIV ALIGN="CENTER">\r\n'
                  b'<IMG SRC="MoragTong.tga" WIDTH="96" HEIGHT="96"><BR>')
        raw = record('TES3', sub('HEDR', b'\0' * 300)) + book(b'writ_test', b'Writ', markup, scroll=1)
        pictures = prepare_books.Pictures(Art, {'maps': []})
        books, _ = prepare_books.books_of(raw, pictures)
        self.assertEqual(books[0][2], 'The afore-mentioned personage.\n\n\x1d000096096CPicture')
        self.assertEqual(book_pictures.inlines_of(books[0][2]), [(0, 'Picture', 96, 96, 'C')])
        self.assertEqual(book_pictures.cards_of(books[0][2]), [])
        self.assertEqual((pictures.inline, pictures.papers), ({'bookart/moragtong.tga': (96, 96)},
                                                              {'bookart/moragtong.tga': {1}}))

    def test_overlong_book_is_left_out(self):
        import prepare_books
        payload, left = prepare_books.encode([('bk_long', 'Long', 'x' * prepare_books.MAX_TEXT, 0)])
        self.assertIn('bk_long', left)
        self.assertEqual(struct.unpack_from('<I', payload, 4)[0], 0)

    def test_a_stage_of_its_own_read_by_the_image_only(self):
        import build_parallel
        self.assertEqual(build_parallel.DEPENDENCIES['books'], ())
        for name, deps in build_parallel.DEPENDENCIES.items():
            if name != 'image':
                self.assertNotIn('books', deps, name)
        source = (ROOT / 'tools/build.py').read_text(encoding='utf-8')
        self.assertIn("('books', tool('prepare_books.py', '--data-files', args.data_files, '--out', run / 'books'))",
                      source)
        self.assertIn("if name == 'image' and 'books' in names:",
                      (ROOT / 'tools/build_parallel.py').read_text(encoding='utf-8'))

    def test_engine_reads_by_id_and_switches_read_on(self):
        reader = (ROOT / 'engine/aga/src/aw_reader.c').read_text(encoding='utf-8')
        self.assertIn('COM_FOpenFile("books.awb",&f)', reader)
        self.assertIn('if(!aw_book_reader)aw_book_reader=book_open;', reader)
        self.assertIn('book=(char *)AW_TryMalloc(size+1)', reader)          # only the open book is held
        self.assertIn('#define BOOK_TEXT 40000', reader)
        inventory = (ROOT / 'engine/aga/src/aw_inventory.c').read_text(encoding='utf-8')
        self.assertIn('(row->action&3)==FOCUS_ACT_READ && aw_book_reader && aw_book_reader(row->reference)', inventory)


if __name__ == '__main__':
    unittest.main()
