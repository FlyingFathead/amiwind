#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The book texts (BOOK-READER-58): what the reader shows when a book, scroll or letter is read where it lies.

Every live BOOK record of the base master WITHOUT an enchantment (a magic scroll is taken, never read; the focus
table marks it, tools/prepare_focus.py ACT_MAGIC_SCROLL): its display name and its TEXT. The game's HTML-like markup
is reduced to plain text: <BR> ends a line, <P> and </P> start a paragraph (a blank line), <DIV> starts a line,
<FONT> and other tags are dropped, character references are decoded. A picture (<IMG>, BOOK-PICTURE-MARKER-SHOWN-67)
becomes a line of its own when its texture is in the game data, and is left out when it is not or its tag has no size,
as the original leaves it out: an inline line (tools/book_pictures.py inline: drawn in the text at its tag's size,
aligned as the DIV or P ALIGN before it says, left when none, as the original aligns it) when it fits every page at
that size and no map table names it, else a card line (tools/book_pictures.py card: its number and its card's text);
its texture is written at its own size as bookart/NNN.awr beside the texts, with its map table's key when
config/book-map-labels.json names the texture and its size in the text when it is inline (the image step puts it on
the game palette, letters the map and draws the inline picture for the paper: tools/build_aga.py install_books). Runs of
blank lines are cut to one and spaces inside a line to one. The engine lays the text out into pages (aw_reader.c); a
form feed (12) in the text would start a new page (not written by this stage today).

The output is private game text and art: id1/books.awb, read on demand by record id, and the pictures; only the open
book and the picture shown full screen are held in memory.

Format AWB1 (little-endian):
  "AWB1" u32 books
  char take[16], char close[16]   the reader's button words, GMST sTake and sClose (NUL-padded printable ASCII;
                                  empty when the game data has none: the engine then says "Take" and "Close")
  books x { char id[32] (the record id, folded, NUL-padded), u32 offset (from the file start), u32 length }
          ascending id (byte order); the length's top bit (SCROLL_FLAG) set for a scroll or letter (the record's
          BKDT scroll flag, its third 32-bit field): the reader shows it on the original's scroll, a book on its open
          book (READING-PAPER-BACKGROUNDS-75). A file written before the flag has the bit clear in every entry (a
          text is at most MAX_TEXT bytes), and the engine reads it as all books.
  the texts: cp1252, each "title\\n" then the body; no NUL; a text define the engine knows is written as byte 1 and
  1 + its number (tools/text_defines.py, engine/aga/src/aw_textdef.c), the rest as written
A book whose id does not fit 32 printable bytes, or whose text is longer than MAX_TEXT, is left out (reported).
A stage of its own, depending on nothing: no other stage's input or cache key changes.
"""
import argparse, hashlib, html, json, re, struct, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from mwad.esm import records, subrecords, string, first, read_bsa_asset
from mwad.paths import resolve_data_files, child_ci
from mwad.masters import master_path
sys.path.insert(0, str(ROOT / 'tools'))
import text_defines   # tools/text_defines.py
import book_pictures  # tools/book_pictures.py (BOOK-PICTURE-MARKER-SHOWN-67)

IDENT = 32
MAX_TEXT = 40000        # bytes per book: the engine's bound (aw_reader.c BOOK_TEXT; the longest is about 39 KB)
TITLE = 95              # the reader's title line (aw_reader.c title[96])
SCROLL_FLAG = 0x80000000   # an index entry's length bit: a scroll (aw_reader.c AWB_SCROLL)

_TAG = re.compile(r'<\s*(/?)\s*([a-zA-Z]+)[^>]*>')
_ATTRIBUTE = re.compile(r'([a-zA-Z]+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s>]+))')
_HOLD = 0xE000          # a card's place while the text is reduced: private-use characters, never in a book's text
_STARTS, _ENDS = '\uf8fe', '\uf8ff'     # the card's own line start and end, kept only where the markup has none


def attributes(tag):
    """{NAME: value} of a tag's attributes, names in upper case."""
    return {m.group(1).upper(): next(v for v in m.groups()[1:] if v is not None) for m in _ATTRIBUTE.finditer(tag)}


def number(value):
    """A tag's number as the original reads it (MyGUI utility::parseInt): its leading digits, 0 when none."""
    m = re.match(r'\s*([0-9]+)', value or '')
    return int(m.group(1)) if m else 0


_ALIGN = {'left': 'L', 'center': 'C', 'right': 'R'}


def reduce_markup(source, picture=None):
    """The book's markup as plain text with line breaks; returns (text, pictures), PICTURES the number of IMG tags.
    PICTURE(src, width, height, align) gives an IMG's line (tools/book_pictures.py inline or card), or None to leave it
    out; ALIGN is L, C or R, the alignment the last DIV or P with an ALIGN set (left before any: OpenMW 0.53
    formatting.cpp BookFormatter::handleDiv, which a tag without the attribute leaves as it was). Without PICTURE every
    picture is left out."""
    parts, pictures, at, held, align = [], 0, 0, [], 'L'
    source = source.replace('\r\n', '\n').replace('\r', '\n').replace('\n', ' ')
    for match in _TAG.finditer(source):
        parts.append(html.unescape(source[at:match.start()]))
        at = match.end()
        tag = match.group(2).lower()
        if tag in ('p', 'div'):
            align = _ALIGN.get(attributes(match.group(0)).get('ALIGN', '').lower(), align)
        if tag == 'br':
            parts.append('\n')
        elif tag == 'p':
            parts.append('\n\n')
        elif tag == 'div' and not match.group(1):
            parts.append('\n')
        elif tag == 'img':
            pictures += 1
            found = attributes(match.group(0))
            line = picture(found.get('SRC', ''), number(found.get('WIDTH')), number(found.get('HEIGHT')), align) \
                if picture else None
            if line:
                parts.append(_STARTS + chr(_HOLD + len(held)) + _ENDS)
                held.append(line)
    parts.append(html.unescape(source[at:]))
    # a card is a line of its own: it starts one unless the markup just did, and ends it unless the markup does next
    joined = re.sub(r'\n([ \t\xa0]*)' + _STARTS, r'\n\1', ''.join(parts)).replace(_STARTS, '\n')
    joined = re.sub(_ENDS + r'([ \t\xa0]*)\n', r'\1\n', joined).replace(_ENDS, '\n')
    lines = [re.sub(r'[ \t\xa0]+', ' ', line).strip() for line in joined.split('\n')]
    text = re.sub(r'\n{3,}', '\n\n', '\n'.join(lines)).strip('\n')
    text = ''.join(c for c in text if c == '\n' or ord(c) >= 32)
    for k, line in enumerate(held):
        text = text.replace(chr(_HOLD + k), line)
    return text, pictures


LABEL = 16
LABELS = ('sTake', 'sClose')


def label(word):
    """A button word as the header keeps it: printable ASCII that fits, else empty (the engine's own word)."""
    raw = word.encode('ascii', 'replace') if isinstance(word, str) else b''
    if len(raw) >= LABEL or any(b < 32 or b > 126 for b in raw):
        raw = b''
    return raw + b'\0' * (LABEL - len(raw))


def labels_of(raw):
    """{GMST name: string value} of the reader's button words (sTake, sClose)."""
    want, out = {name.casefold(): name for name in LABELS}, {}
    for tag, flags, payload in records(raw):
        if tag != 'GMST' or flags & 0x20:
            continue
        fields = list(subrecords(payload))
        name = string(first(fields, 'NAME'), 'NAME', errors='replace').casefold()
        if name in want and first(fields, 'STRV'):
            out[want[name]] = string(first(fields, 'STRV'), 'STRV', errors='replace').strip()
    return out


def is_scroll(bkdt):
    """1 when a BKDT (weight, value, scroll, skill, enchantment points: five 32-bit fields) marks a scroll"""
    return 1 if len(bkdt) >= 12 and struct.unpack_from('<i', bkdt, 8)[0] else 0


class Pictures:
    """The pictures of the books (BOOK-PICTURE-MARKER-SHOWN-67): each IMG resolved as the original resolves it,
    numbered by its texture in the order the books name them, its card from the map table (TABLES, the
    config/book-map-labels.json of tools/book_pictures.py map_tables) by the texture's SHA-256. A picture that fits
    every page at its tag's size (tools/book_pictures.py fits_inline) and no table names is drawn in the text at that
    size: INLINE {path: (width, height)}, one size a texture (the image holds one inline file a number; a later tag of
    the same texture at another size is a card), PAPERS {path: {0 book, 1 scroll}} the pages it is drawn on. ART:
    exists(path) and read(path) for a normalized asset path."""
    def __init__(self, art, tables):
        self.art, self.tables = art, tables
        self.numbers, self.books, self.missing, self.cards, self.hashes, self.lines = {}, {}, {}, {}, {}, 0
        self.inline, self.papers, self.entries = {}, {}, {}

    def for_book(self, ident, scroll=0):
        def picture(src, width, height, align='L'):
            if width <= 0 or height <= 0:
                return None             # the original skips such a tag (OpenMW formatting.cpp: no width or height)
            path = book_pictures.resolve(src, width, height, self.art.exists)
            if path is None:
                self.missing.setdefault(src, []).append(ident)
                return None
            if path not in self.numbers:
                if len(self.numbers) >= book_pictures.NUMBERS:
                    raise ValueError('More book pictures than the card line can number')
                self.numbers[path] = len(self.numbers)
                self.hashes[path] = book_pictures.digest(self.art.read(path))
                self.entries[path] = book_pictures.map_entry(self.tables, self.hashes[path])
                self.cards[path] = book_pictures.card_text(self.entries[path])
            self.books.setdefault(path, []).append(ident)
            self.lines += 1
            if (self.entries[path] is None and book_pictures.fits_inline(width, height) and
                    self.inline.setdefault(path, (width, height)) == (width, height)):
                self.papers.setdefault(path, set()).add(1 if scroll else 0)
                return book_pictures.inline(self.numbers[path], width, height, align, self.cards[path])
            return book_pictures.card(self.numbers[path], self.cards[path])
        return picture


def books_of(raw, pictures=None):
    """[(folded id, title, text, pictures, scroll)] of every readable book (no enchantment), and the magic scroll
    count. PICTURES: a Pictures table that numbers each book's pictures (None: every picture is left out); the fourth
    field counts the book's IMG tags. SCROLL: 1 for a scroll or letter (is_scroll, READING-PAPER-BACKGROUNDS-75)."""
    out, scrolls = [], 0
    for tag, flags, payload in records(raw):
        if tag != 'BOOK':
            continue
        fields = list(subrecords(payload))
        if flags & 0x20 or any(k == 'DELE' for k, _ in fields):
            continue
        if first(fields, 'ENAM'):
            scrolls += 1
            continue
        ident = string(first(fields, 'NAME'), 'NAME', errors='replace').casefold()
        title = string(first(fields, 'FNAM'), 'FNAM', errors='replace') if first(fields, 'FNAM') else ''
        source = string(first(fields, 'TEXT'), 'TEXT', errors='replace') if first(fields, 'TEXT') else ''
        scroll = is_scroll(first(fields, 'BKDT') or b'')
        text, count = reduce_markup(source, pictures.for_book(ident, scroll) if pictures else None)
        text, _ = text_defines.encode(text)     # %PCName ... as the engine's codes (BOOK-TEXT-MACROS-58)
        out.append((ident, title.strip(), text, count, scroll))
    return out, scrolls


def encode(books, words=None):
    """The AWB1 file and what was left out: {id: reason}. BOOKS: books_of's rows (a row without its fifth field, the
    scroll flag, is a book). WORDS: {GMST name: value} for the button words."""
    words = words or {}
    rows, left = [], {}
    for book in books:
        ident, title, text = book[:3]
        scroll = len(book) > 4 and book[4]
        key = ident.encode('ascii', 'replace')
        if not key or len(key) > IDENT or any(b < 32 or b > 126 for b in key):
            left[ident] = 'id'
            continue
        body = (title.encode('cp1252', 'replace')[:TITLE] + b'\n' + text.encode('cp1252', 'replace'))
        if len(body) > MAX_TEXT:
            left[ident] = 'length %d' % len(body)
            continue
        rows.append((key, body, SCROLL_FLAG if scroll else 0))
    rows.sort()
    head = 8 + 2 * LABEL + len(rows) * (IDENT + 8)
    index, blobs, offset = [], [], head
    for key, body, flag in rows:
        index.append(key + b'\0' * (IDENT - len(key)) + struct.pack('<II', offset, len(body) | flag))
        blobs.append(body)
        offset += len(body)
    return (b'AWB1' + struct.pack('<I', len(rows)) + label(words.get('sTake')) + label(words.get('sClose')) +
            b''.join(index) + b''.join(blobs)), left


class GameArt:
    """The game's book art as the original's file system sees it: the loose files of the data folder's BookArt
    folder over the selected masters' archives (mwad.archives.layered_bsa)."""
    def __init__(self, data):
        from mwad.archives import layered_bsa
        from mwad.audit import normpath
        self.bsa = layered_bsa(data)
        folder = child_ci(data, 'BookArt', required=False)
        self.loose = {}
        if folder is not None and folder.is_dir():
            self.loose = {normpath('bookart/' + p.relative_to(folder).as_posix()): p
                          for p in sorted(folder.rglob('*')) if p.is_file()}

    def exists(self, path):
        return path in self.loose or path in self.bsa.entries

    def read(self, path):
        return self.loose[path].read_bytes() if path in self.loose else read_bsa_asset(self.bsa, path)


def build(data_files):
    """(the AWB1 file, {number: AWR1 picture}, the receipt)."""
    data = resolve_data_files(Path(data_files))
    master = master_path(data).read_bytes()
    art, tables = GameArt(data), book_pictures.map_tables()
    pictures = Pictures(art, tables)
    books, scrolls = books_of(master, pictures)
    words = labels_of(master)
    payload, left = encode(books, words)
    longest = max((len(b[2].encode('cp1252', 'replace')) for b in books), default=0)
    files, rows = {}, []
    for path, n in sorted(pictures.numbers.items(), key=lambda item: item[1]):
        raw = book_pictures.art(art.read(path))
        entry = book_pictures.map_entry(tables, pictures.hashes[path])
        files[n] = raw
        rows.append({'number': n, 'file': 'bookart/%03d.awr' % n, 'texture': path,
                     'texture_sha256': pictures.hashes[path], 'width': struct.unpack_from('<H', raw, 4)[0],
                     'height': struct.unpack_from('<H', raw, 6)[0], 'card': pictures.cards[path],
                     'map': entry['key'] if entry and 'labels' in entry else None, 'bytes': len(raw),
                     'sha256': book_pictures.digest(raw), 'books': sorted(set(pictures.books[path])),
                     # drawn in the text at this size (tools/book_pictures.py inline), on a scroll's paper or a book's
                     'inline': list(pictures.inline[path]) if path in pictures.papers else None,
                     'paper': (None if path not in pictures.papers else
                               'scroll' if pictures.papers[path] == {1} else 'book')})
    report = {'format': 'AWB1', 'books': len(books) - len(left), 'left_out': left,
              'scrolls': sum(1 for b in books if b[4] and b[0] not in left),
              'magic_scrolls_not_read': scrolls, 'words': words,
              'books_with_pictures': sum(1 for b in books if b[3]),
              'pictures': sum(b[3] for b in books), 'longest_text': longest,
              'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest(),
              'master_sha256': hashlib.sha256(master).hexdigest(),
              # BOOK-PICTURE-MARKER-SHOWN-67: the cards in the texts, their pictures, and the pictures whose texture the
              # game data does not hold (left out, as the original leaves them out)
              'picture_lines': pictures.lines, 'picture_files': rows,
              'inline_lines': sum(len(book_pictures.inlines_of(b[2])) for b in books if b[0] not in left),
              'pictures_missing': {src: sorted(set(ids)) for src, ids in sorted(pictures.missing.items())}}
    return payload, files, report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data-files', required=True, type=Path)
    p.add_argument('--out', required=True, type=Path)
    a = p.parse_args()
    payload, files, report = build(a.data_files)
    (a.out / 'id1').mkdir(parents=True, exist_ok=True)
    (a.out / 'id1/books.awb').write_bytes(payload)
    if files:
        (a.out / 'bookart').mkdir(exist_ok=True)
    for n, raw in files.items():
        (a.out / ('bookart/%03d.awr' % n)).write_bytes(raw)
    (a.out / 'books-receipt.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')
    print('[books] %d readable books (%d scrolls, %d with pictures, %d left out), %d bytes' %
          (report['books'], report['scrolls'], report['books_with_pictures'], len(report['left_out']), report['bytes']),
          flush=True)
    print('[books] %d pictures in the texts (%d of them drawn in the text) for %d pictures (%d bytes, %d of them '
          'lettered maps); %d picture names not in the game data' %
          (report['picture_lines'], report['inline_lines'], len(files), sum(len(r) for r in files.values()),
           sum(1 for r in report['picture_files'] if r['map']), len(report['pictures_missing'])), flush=True)


if __name__ == '__main__':
    main()
