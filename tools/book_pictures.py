# SPDX-License-Identifier: GPL-3.0-only
"""Pictures inside books, scrolls and notes (BOOK-PICTURE-MARKER-SHOWN-67).

A book's text may hold <IMG SRC="name.tga" WIDTH="w" HEIGHT="h">: the maps of the guides, the Morag Tong seal on the
writs, the drawings of the illustrated books. The original draws the whole texture stretched to WIDTH x HEIGHT, as a
block in the text flow (OpenMW 0.53 apps/openmw/mwgui/formatting.cpp BookFormatter::markupToWidget and ImageElement);
the texture is looked up as bookart/<name>, .dds first, and when it is missing as bookart/<name>_<w>_<h>
(components/misc/resourcehelpers.cpp correctBookartPath); a picture with no file is left out.

WHAT THE READER SHOWS. A picture scaled down to the reader's page is not readable at 320 x 200 (the place names of the
maps blur into the drawing), while the original at its own size, one texture pixel per screen pixel, reads. So a
picture that fits the page at its tag's size and no map table names is DRAWN IN THE TEXT where the original draws it
(an INLINE picture: the Morag Tong seal of the writs, 96 x 96), and every other picture is a CARD in its place: a
framed line naming it ("Map: The Empire", "Picture") with the key that opens it. Either opens full screen:
- a map whose texture a table names (config/book-map-labels.json, by its SHA-256) as its LETTERED VIEW: one 320 x 200
  picture whose place names are set at screen resolution (THE MAP VIEW below);
- every picture, a lettered map too (Tab in the view), as its ORIGINAL ART: the texture at its own size, moved with
  the arrow keys where it is larger than the screen.

The steps:
- the books stage (tools/prepare_books.py) resolves each picture as the original does, writes its inline line
  (inline()) or its card line (card()) into the text, and the texture at its own size as a true-colour picture (art():
  AWR1, bookart/NNN.awr) under a number, with the key of its map table when a table names the texture and the size it
  is drawn at in the text when it is inline;
- the image step (tools/build_aga.py install_books), on the image's final palette: every picture's original art as
  id1/bookart/NNN.awi (original_art()), an inline picture at its tag's size for the paper as id1/bookart/NNN.awd
  (inline_art()) and, for a map with a table, the lettered view as id1/bookart/NNN.awm (lettered()) when every label
  passes its checks; otherwise the original art alone, with the reason in its receipt;
- the reader (engine/aga/src/aw_reader.c) draws the card, or the inline picture read when its page is shown and freed
  when the page turns or the book closes, reads the view's file when it opens and frees it when it closes: nothing is
  resident beyond the pictures shown.

THE CARD LINE in a book text: MARK, the picture's number as three digits, the card's text (printable ASCII, at most
CARD_TEXT bytes), then the line break (none at the very end of the text). It takes CARD_LINES lines of the page.

THE INLINE LINE in a book text: INLINE_MARK, the picture's number, its width and its height on the page (its tag's
WIDTH and HEIGHT), each as three digits, its alignment in the text column (L, C or R: the original's DIV or P ALIGN
before it, left when none), the card's text (a card's when the reader cannot draw it), then the line break. It takes
inline_rows(height) rows of the page, from 2 pixels above its first row's letters as a card, and keeps the card's 4
pixels to the next line's letters. Only a picture that fits every page at that size is written so (fits_inline: the
narrowest column, a book's left page, and the fewest rows, a scroll's); one that does not fit below the page's last
line starts the next page, as the original starts the next page with a picture that does not fit (OpenMW 0.53
formatting.cpp ImageElement::pageSplit).

AWR1 (the books stage's output, private game art): "AWR1" u16 width, u16 height (little-endian), then width x height
RGBA pixels.
AWI1 (in the image, private game art; aw_reader.c's picture): "AWI1" u16 width, u16 height, then width x height
palette indexes, the texture's clear part the reader's page colour (NNN.awi, NNN.awm) or TRANSPARENT, where the page's
paper shows through (NNN.awd).
"""
import argparse
import hashlib
import io
import json
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MARK = '\x1c'                 # the card line's first byte (aw_reader.c READER_CARD)
CARD_LINES = 2                # the lines a card takes, rows of its page (aw_reader.c CARD_LINES; since v0.0.75-dev13
                              # the paper's pages are counted in the journal's rows, not 8 lines: READING-PAPER-
                              # BACKGROUNDS-75)
CARD_TEXT = 40                # the card's text, bytes (aw_reader.c CARD_TEXT)
NUMBERS = 1000
ART_SIDE = 1024               # the largest side of an original the reader reads (aw_reader.c VIEW_SIDE)
TRANSPARENT = 255             # never a picture's entry (the engine's transparent index)
INKS = (236, 240, 253)        # aw_ui.c ui_ink: a window's own colours while it is open; never a picture's
CLEAR = 8                     # alpha under it: the page shows through; at or above: drawn over the page's colour
PICTURE_CARD = 'Picture'      # the card of a picture no table names
INLINE_MARK = '\x1d'          # an inline picture's line's first byte (aw_reader.c READER_PICTURE)
ROW = 14                      # a page's rows apart (aw_reader.c book_rows and scroll_rows: text)
INLINE_WIDTH = 127            # the narrowest text column, a book's left page (aw_reader.c READER_LEFT_W)
INLINE_ROWS = 10              # the fewest rows a page holds, a scroll's: 31 to 157 (aw_reader.c scroll_rows)
ALIGNS = 'LCR'                # left, centre, right in the text column (OpenMW 0.53 formatting.cpp ImageElement)
# The entries a page shows as its paper's while it is shown (tools/prepare_reading.py PAPER_BANK, with the window
# inks among them): an inline picture never uses them, so it shows the same over the paper and over a plain page
PAPER_ENTRIES = tuple(range(225, 254))
PLAIN_PAGE = (232, 217, 179)  # the page of an image without the paper (aw_reader.c reader_background)


def card(number, text):
    """The card line of picture NUMBER with TEXT ("Map: The Empire")."""
    if not 0 <= number < NUMBERS or not text or len(text) > CARD_TEXT or any(not ' ' <= c <= '~' for c in text):
        raise ValueError('Invalid card line')
    return '%s%03d%s' % (MARK, number, text)


_CARD = re.compile(re.escape(MARK) + r'([0-9]{3})([ -~]{1,%d})(?=\n|$)' % CARD_TEXT)


def cards_of(text):
    """[(number, card text)] of the card lines in TEXT, in order (a test's and the receipt's reading)."""
    return [(int(m.group(1)), m.group(2)) for m in _CARD.finditer(text)]


def inline_rows(height):
    """The page rows an inline picture HEIGHT pixels high takes: from 2 pixels above its first row's letters, with the
    4 pixels a card keeps to the next line's letters (a card's 26 pixels take 2 rows, the seal's 96 take 7)."""
    return (height + 2 + ROW - 1) // ROW


def fits_inline(width, height):
    """True when a picture WIDTH x HEIGHT fits every page at that size: the narrowest column and the fewest rows."""
    return 0 < width <= INLINE_WIDTH and 0 < height and inline_rows(height) <= INLINE_ROWS


def inline(number, width, height, align, text):
    """The inline line of picture NUMBER drawn WIDTH x HEIGHT, ALIGN (L, C, R) in the column, TEXT its card's."""
    if (not 0 <= number < NUMBERS or not fits_inline(width, height) or len(align) != 1 or align not in ALIGNS or
            not text or len(text) > CARD_TEXT or any(not ' ' <= c <= '~' for c in text)):
        raise ValueError('Invalid inline picture line')
    return '%s%03d%03d%03d%s%s' % (INLINE_MARK, number, width, height, align, text)


_INLINE = re.compile(re.escape(INLINE_MARK) + r'([0-9]{3})([0-9]{3})([0-9]{3})([LCR])([ -~]{1,%d})(?=\n|$)' %
                     CARD_TEXT)


def inlines_of(text):
    """[(number, card text, width, height, align)] of the inline lines in TEXT, in order."""
    return [(int(m.group(1)), m.group(5), int(m.group(2)), int(m.group(3)), m.group(4)) for m in _INLINE.finditer(text)]


def inline_usable(palette):
    """The entries an inline picture may use: every one but TRANSPARENT, the window inks and the paper's entries."""
    return [i for i in usable(palette) if i not in PAPER_ENTRIES]


def inline_art(raw, palette, width, height, tone=PLAIN_PAGE):
    """AWI1 of the AWR1 picture RAW at WIDTH x HEIGHT on PALETTE, for the page (the original stretches the whole texture
    to its tag's size): area-averaged once in premultiplied alpha (area_weights: exact, and a clear pixel's colour
    never bleeds into its neighbours); a pixel whose alpha is then under CLEAR is TRANSPARENT, where the paper shows
    through; any other is its colour over TONE (the paper's colour) by its alpha, then the nearest inline_usable entry
    by the distance aw_ui.c AW_UIColor measures."""
    import numpy as np
    w, h, rgba = parse_awr(raw)
    if not fits_inline(width, height):
        raise ValueError('An inline picture that does not fit the page: %dx%d' % (width, height))
    pixels = np.frombuffer(rgba, dtype=np.uint8).reshape(h, w, 4).astype(np.float64)
    alpha = pixels[..., 3:4] / 255
    layers = np.concatenate([pixels[..., :3] * alpha, alpha], axis=2)
    # SUITE-NUMPY-MODULE-CRASH-SIGSEGV-75: einsum, never "@" (coverage())
    layers = np.einsum('ts,sxc->txc', area_weights(h, height), layers)
    layers = np.einsum('ysc,ts->ytc', layers, area_weights(w, width))
    cover = layers[..., 3]
    rgb = layers[..., :3] + np.array(tone, dtype=np.float64)[None, None, :] * (1 - cover)[..., None]
    rgb = np.clip(np.floor(rgb + .5), 0, 255).reshape(-1, 3).astype(np.int32)
    drawn = (np.floor(cover * 255 + .5) >= CLEAR).reshape(-1)
    entries = np.array(inline_usable(palette), dtype=np.int32)
    colours = np.frombuffer(palette, dtype=np.uint8).reshape(256, 3).astype(np.int32)[entries]
    out = np.full(width * height, TRANSPARENT, dtype=np.uint8)
    if drawn.any():
        part = rgb[drawn]
        best = np.empty(len(part), dtype=np.int32)
        for at in range(0, len(part), 4096):
            d = ((part[at:at + 4096, None, :] - colours[None, :, :]) ** 2).sum(axis=2)
            best[at:at + 4096] = d.argmin(axis=1)
        out[drawn] = entries[best].astype(np.uint8)
    return b'AWI1' + struct.pack('<HH', width, height) + out.tobytes()


def paper_tone(id1, scroll):
    """The colour an inline picture's soft edges are laid over: the median colour of the text column of the paper it
    lies on (SCROLL: the scroll's, x 25 to 295, else the open book's two, x 22 to 148 and 171 to 299; the rows 17 to
    166) in the image ID1's reading art (reading/scroll.awi or reading/spread.awi, 320 x 200, on the palette with
    reading/paper-bank.txt written in); PLAIN_PAGE when the image has no paper."""
    import numpy as np
    id1 = Path(id1)
    art_file = id1 / ('reading/scroll.awi' if scroll else 'reading/spread.awi')
    bank_file, palette_file = id1 / 'reading/paper-bank.txt', id1 / 'gfx/palette.lmp'
    if not (art_file.is_file() and bank_file.is_file() and palette_file.is_file()):
        return PLAIN_PAGE
    raw = art_file.read_bytes()
    if raw[:4] != b'AWI1' or struct.unpack_from('<HH', raw, 4) != (320, 200) or len(raw) != 8 + 320 * 200:
        return PLAIN_PAGE
    colours = np.frombuffer(palette_file.read_bytes()[:768], dtype=np.uint8).reshape(256, 3).copy()
    for line in bank_file.read_text(encoding='ascii').split('\n'):
        if line.strip():
            i, r, g, b = (int(v) for v in line.split())
            colours[i] = (r, g, b)
    screen = np.frombuffer(raw, dtype=np.uint8, offset=8).reshape(200, 320)
    columns = [(25, 296)] if scroll else [(22, 149), (171, 300)]
    index = np.concatenate([screen[17:167, a:b].reshape(-1) for a, b in columns])
    return tuple(int(v) for v in np.median(colours[index].astype(np.float64), axis=0))


def resolve(src, width, height, exists):
    """The asset path of the picture SRC (WIDTH x HEIGHT) as the original finds it, or None; EXISTS(path) -> bool
    answers for a normalized path (lower case, forward slashes)."""
    path = src.replace('\\', '/').strip().lower()
    if not path or path.startswith('img://'):
        return None
    if not (path.startswith('bookart/') or '/bookart/' in path):
        path = 'bookart/' + path
    else:
        path = path[path.index('bookart/'):]

    def look(p):
        stem, dot, ext = p.rpartition('.')
        candidates = [stem + '.dds', p] if dot else [p + '.dds', p]
        candidates.append('bookart/' + candidates[0].rsplit('/', 1)[-1])
        candidates.append('bookart/' + p.rsplit('/', 1)[-1])
        for c in candidates:
            if exists(c):
                return c
        return None
    found = look(path)
    if found is None:
        stem, dot, ext = path.rpartition('.')
        found = look('%s_%d_%d.%s' % (stem, width, height, ext) if dot else '%s_%d_%d' % (path, width, height))
    return found


def art(raw):
    """AWR1 of the texture RAW (any format Pillow reads: DDS, TGA) at its own size, its top row first."""
    from PIL import Image
    image = Image.open(io.BytesIO(raw)).convert('RGBA')
    if not 0 < max(image.size) <= ART_SIDE:
        raise ValueError('A picture larger than the reader reads: %dx%d' % image.size)
    return b'AWR1' + struct.pack('<HH', *image.size) + image.tobytes()


def parse_awr(raw):
    if len(raw) < 8 or raw[:4] != b'AWR1':
        raise ValueError('Not an AWR1 picture')
    width, height = struct.unpack_from('<HH', raw, 4)
    if not width or not height or len(raw) != 8 + width * height * 4:
        raise ValueError('Invalid AWR1 picture size')
    return width, height, raw[8:]


def awr_rgba(raw):
    """The AWR1 picture RAW as an (height, width, 4) uint8 array."""
    import numpy as np
    width, height, rgba = parse_awr(raw)
    return np.frombuffer(rgba, dtype=np.uint8).reshape(height, width, 4)


def usable(palette):
    """The palette entries a picture may use: every one but TRANSPARENT and the window inks."""
    if len(palette) != 768:
        raise ValueError('Expected a 256-colour palette')
    return [i for i in range(256) if i != TRANSPARENT and i not in INKS]


def ui_skip(palette):
    """The entries aw_ui.c AW_UIColor never picks on PALETTE: the window inks, and each ramp entry while the palette
    holds the ramp's colour there (config/scene-palette-ramp.json and config/scene-palette-red-ramp.json)."""
    if len(palette) != 768:
        raise ValueError('Expected a 256-colour palette')
    skip = set(INKS)
    for name in ('config/scene-palette-ramp.json', 'config/scene-palette-red-ramp.json'):
        for row in json.loads((ROOT / name).read_text(encoding='utf-8'))['entries']:
            if tuple(palette[row['index'] * 3:row['index'] * 3 + 3]) == tuple(row['rgb']):
                skip.add(row['index'])
    return skip


def ui_colour(palette, rgb, skip=None):
    """The entry aw_ui.c AW_UIColor(r, g, b) picks on PALETTE: the nearest by squared distance, the first on a tie."""
    skip = ui_skip(palette) if skip is None else skip
    return min((sum((palette[i * 3 + k] - rgb[k]) ** 2 for k in range(3)), i) for i in range(256) if i not in skip)[1]


def page_entry(palette):
    """The entry of the reader's page on PALETTE, picked as the engine picks it (aw_reader.c fills the page with
    AW_UIColor(255,255,255); aw_ui.c skips the window inks and each ramp entry while the palette holds the ramp's
    colour there, config/scene-palette-ramp.json and config/scene-palette-red-ramp.json; the first nearest wins)."""
    return ui_colour(palette, (255, 255, 255))


def page_colour(palette):
    """The colour of the reader's page on PALETTE (page_entry)."""
    best = page_entry(palette)
    return tuple(palette[best * 3:best * 3 + 3])


def original_art(raw, palette):
    """AWI1 of the AWR1 picture RAW on PALETTE (768 bytes). A pixel the texture leaves clear (alpha under CLEAR) is
    the reader's page entry. Any other pixel is the texture's colour over the page's colour by its alpha (the soft
    edge of a stroke keeps its weight instead of breaking up), then the nearest usable entry by the distance aw_ui.c
    AW_UIColor measures."""
    import numpy as np
    width, height, rgba = parse_awr(raw)
    pixels = np.frombuffer(rgba, dtype=np.uint8).reshape(-1, 4).astype(np.int32)
    entries = np.array(usable(palette), dtype=np.int32)
    colours = np.frombuffer(palette, dtype=np.uint8).reshape(256, 3).astype(np.int32)[entries]
    page = np.array(page_colour(palette), dtype=np.int32)
    out = np.full(len(pixels), page_entry(palette), dtype=np.uint8)
    drawn = pixels[:, 3] >= CLEAR
    if drawn.any():
        alpha = pixels[drawn, 3:4]
        rgb = (pixels[drawn, :3] * alpha + page[None, :] * (255 - alpha) + 127) // 255
        best = np.empty(len(rgb), dtype=np.int32)
        for at in range(0, len(rgb), 4096):
            part = rgb[at:at + 4096]
            d = ((part[:, None, :] - colours[None, :, :]) ** 2).sum(axis=2)
            best[at:at + 4096] = d.argmin(axis=1)
        out[drawn] = entries[best].astype(np.uint8)
    return b'AWI1' + struct.pack('<HH', width, height) + out.tobytes()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


# ------------------------------------------------------------------------------------------------------------------
# THE MAP VIEW (the maintainer's label overlay, 2026-12-20). A map scroll's place names are drawn into its texture
# with a pen too fine to survive any reduction to 320 x 200. So: the baked lettering is masked out of the texture's
# ink coverage (its alpha: these maps are one brown ink on a clear ground), the drawing is shrunk once by
# area-averaging that coverage into the map's box on the 320 x 200 screen, and the place names are set afterwards at
# screen resolution from a table (config/book-map-labels.json: masks, labels and leader lines, keyed by the texture's
# SHA-256; coordinates and place names only, no pixels of the game), never resampled. The whole view is baked into
# one picture on the PC side; the reader only shows it. A texture no table names, a font that does not measure as
# the table recorded, or a label that lands on ink keeps the original art alone.
#
# Shades: 0 is the page, 15 the full ink, the fourteen between their mix. The image step maps them to palette entries
# as the engine maps a reading font's 16 coverage levels (aw_ui.c reading_ramp) on the image's final palette.
# A label's style names its font: the title and the large names in the image's own Magic Cards conversions
# (tools/prepare_ui.py: gfx/magic16.awf, gfx/magicclear12.awf; AWF1, four coverage levels, drawn as the table's
# "awf_shades"), the "reading" names in the image's reading font option 2 (tools/reading_font_aa.py: gfx/reading12.awp;
# AWP1, 16 coverage levels drawn as they are; a label's "boost" multiplies them, rounded and held at 15, for a heavier
# heading), the small names in the engine's console letters (the table's "console": the 5 x 7 of tools/debug_font.py,
# "normal", the default, or the 3 x 5 of aw_console_glyphs.c, "small"), a "narrow" name in the 3-pixel letters its map
# entry carries, each glyph cut to its ink with one pixel between glyphs.
#
# A map entry may also carry (layouts v2.2 and BookArt v2.3.0, all optional): "joins", short feathered strokes drawn
# into the texture's ink behind a mask where its old lettering cut a coast, a road or a wall ([pen diameter, strength
# 0..1, [x, y, x, y, ...]] in texture pixels); "lines", leader lines of any slope ([x, y, x, y, ...] on the screen,
# each segment stepped along its longer side, every point rounded half up); "leader_shade" (LEADER_SHADE by
# default; leaders and lines are drawn only where the map has no ink); "gamma" (the shade curve, INK_GAMMA by
# default); "tone" (a coloured picture's ink: its alpha times a density read from each pixel's luminance, instead of
# its alpha alone); "ink" (the colour of shade 15, instead of the mean colour of the picture's ink).

VIEW_WIDTH, VIEW_HEIGHT = 320, 200
SHADES = 16
INK_GAMMA = .87               # coverage k drawn as shade 15 * k ** INK_GAMMA: a thin pen line keeps its weight
LEADER_SHADE = 7              # a leader line from a moved label to its place, drawn where the map has no ink
AWF_LEVELS = (0, 5, 10, 15)   # AWF1 coverage 0..3 as shades when a table names none: aw_ui.c AW_UIBookBegin's inks
CONSOLE_SPACE = 3             # the pen's move for a space in console letters set proportionally
NARROW_COLUMNS, NARROW_ROWS = 3, 7   # a map's own narrow letters ("narrow"): 3 pixels wide, 7 rows
MAP_LABELS = 'config/book-map-labels.json'
CONSOLE_GLYPHS = 'engine/aga/src/aw_console_glyphs.c'
STYLES = ('title', 'large', 'reading', 'small', 'narrow')
FONT_FILES = {'title': r'gfx/[a-z0-9]+\.awf', 'large': r'gfx/[a-z0-9]+\.awf', 'reading': r'gfx/[a-z0-9]+\.awp'}


def texture_rgba(raw):
    """The texture RAW (DDS, TGA: anything Pillow reads) as an (height, width, 4) uint8 array, its top row first."""
    import numpy as np
    from PIL import Image
    return np.asarray(Image.open(io.BytesIO(raw)).convert('RGBA'), dtype=np.uint8)


def masked(alpha, boxes):
    """ALPHA (height, width) with every [left, top, right, bottom] box cleared; the boxes are inclusive, in texture
    pixels, top-left origin. A box outside the texture is refused."""
    out = alpha.copy()
    height, width = out.shape
    for box in boxes:
        left, top, right, bottom = box
        if not (0 <= left <= right < width and 0 <= top <= bottom < height):
            raise ValueError('A mask box outside the %dx%d texture: %r' % (width, height, list(box)))
        out[top:bottom + 1, left:right + 1] = 0
    return out


def joined(alpha, joins):
    """ALPHA (height, width; 0..255) with each join drawn into it: a polyline [diameter, strength, [x, y, x, y, ...]]
    in texture pixels, each segment a stroke of that pen diameter whose edge fades over 1.5 pixels, at STRENGTH of
    full ink; a pixel keeps the darker of its own ink and the stroke's. A short repair of a coast or a road the old
    lettering's mask cut, between the ends left visible. A join outside the texture is refused."""
    import math
    out = alpha.copy()
    height, width = out.shape
    for diameter, strength, points in joins:
        if len(points) < 4 or len(points) % 2:
            raise ValueError('A join needs two points or more: %r' % (points,))
        for i in range(0, len(points) - 3, 2):
            x, y, u, v = points[i:i + 4]
            dx, dy = u - x, v - y
            length = dx * dx + dy * dy
            if not length:
                raise ValueError('A join segment of no length at %d,%d' % (x, y))
            for j in range(min(y, v) - 2, max(y, v) + 3):
                for k in range(min(x, u) - 2, max(x, u) + 3):
                    if not (0 <= j < height and 0 <= k < width):
                        raise ValueError('A join outside the %dx%d texture at %d,%d' % (width, height, k, j))
                    d = min(1, max(0, ((k - x) * dx + (j - y) * dy) / length))
                    r = math.hypot(k - x - d * dx, j - y - d * dy)
                    s = max(0, min(1, (diameter / 2 + .75 - r) / 1.5))
                    out[j, k] = max(int(out[j, k]), math.floor(255 * strength * s + .5))
    return out


def tone_density(rgb, tone):
    """The ink density 0..1 of each pixel of RGB ((height, width, 3)) by TONE: its luminance (the weights of red,
    green and blue) under "dark_below" is "dark", above it the line "line" [a, b] (a + b * luminance) held within
    "clamp" [low, high]. A coloured picture drawn as one ink: its bright parts light, its dark marks dark."""
    import numpy as np
    weights = tone['weights']
    value = (rgb[..., 0] * weights[0] + rgb[..., 1] * weights[1] + rgb[..., 2] * weights[2]) / 255
    low, high = tone['clamp']
    return np.where(value < tone['dark_below'], tone['dark'],
                    np.clip(tone['line'][0] + tone['line'][1] * value, low, high))


def area_weights(source, target):
    """The (target, source) matrix of exact area-averaging: target pixel t covers source pixels from t*s/t to
    (t+1)*s/t, each source pixel weighted by the part of it inside, the weights of a row summing to 1."""
    import numpy as np
    out = np.zeros((target, source))
    step = source / target
    for t in range(target):
        a, b = t * step, (t + 1) * step
        s = int(a)
        while s < b and s < source:
            out[t, s] = min(b, s + 1) - max(a, s)
            s += 1
    return out / step


def coverage(alpha, width, height, density=None):
    """ALPHA (height, width; 0..255), times DENSITY (0..1 a pixel) when given, area-averaged once to WIDTH x HEIGHT:
    each pixel's ink coverage, 0..1."""
    import numpy as np
    rows, columns = alpha.shape
    ink = alpha.astype(np.float64) / 255
    if density is not None:
        ink = ink * density
    # SUITE-NUMPY-MODULE-CRASH-SIGSEGV-75: einsum, never "@": numpy hands "@" to OpenBLAS, whose one-thread matrix
    # product crashed the process here (a segmentation fault, by where the arrays lie in memory); einsum's own loops
    # give the same shades.
    ink = np.einsum('ts,sc->tc', area_weights(rows, height), ink)
    return np.einsum('ts,cs->tc', ink, area_weights(columns, width))


def ink_shades(cover, gamma=INK_GAMMA):
    """Ink coverage 0..1 as shades 0..15: 15 * cover ** GAMMA, rounded half up."""
    import numpy as np
    return np.floor((SHADES - 1) * np.power(np.clip(cover, 0, 1), gamma) + .5).astype(np.uint8)


def _gaps(kern, text):
    """The extra pixels after each character: KERN one number for all, or a list with one per gap (the last
    character's entry, when given, is ignored)."""
    if isinstance(kern, (list, tuple)):
        if not len(text) - 1 <= len(kern) <= len(text):
            raise ValueError('Kerning of %r: %d entries for %d gaps' % (text, len(kern), len(text) - 1))
        return [int(k) for k in kern] + [0] * (len(text) - len(kern))
    return [int(kern or 0)] * len(text)


def _tight(points):
    """The POINTS [(x, y, level)] as an array cut to the bounds of their ink."""
    import numpy as np
    points = [p for p in points if p[2]]
    if not points:
        raise ValueError('No ink')
    x0, y0 = min(p[0] for p in points), min(p[1] for p in points)
    width, height = max(p[0] for p in points) - x0 + 1, max(p[1] for p in points) - y0 + 1
    out = np.zeros((height, width), dtype=np.uint8)
    for x, y, level in points:
        out[y - y0, x - x0] = max(out[y - y0, x - x0], level)
    return out


class BitFont:
    """The engine's one-bit console letters, {character: [row bits, top row first, the leftmost pixel the highest
    of COLUMNS bits]}, set proportionally: each glyph cut to its own ink, one pixel between glyphs, CONSOLE_SPACE for
    a space."""
    def __init__(self, glyphs, columns):
        self.glyphs, self.columns = glyphs, columns

    def ink(self, text, kern=0):
        """The text's coverage (0 or 15) cut to its ink."""
        points, pen = [], 0
        for ch, gap in zip(text, _gaps(kern, text)):
            rows = self.glyphs.get(ch)
            if rows is None:
                raise ValueError('The console letters have no %r' % ch)
            cols = [a for a in range(self.columns) if any(r & (1 << (self.columns - 1 - a)) for r in rows)]
            if not cols:
                pen += CONSOLE_SPACE
                continue
            for y, bits in enumerate(rows):
                for a in cols:
                    if bits & (1 << (self.columns - 1 - a)):
                        points.append((pen + a - cols[0], y, SHADES - 1))
            pen += cols[-1] - cols[0] + 2 + gap
        return _tight(points)


def console_font(root=ROOT, size='normal'):
    """The engine's console letters: SIZE 'normal' (debug console font normal: tools/debug_font.py GLYPHS, 5 x 7) or
    'small' (the console's default: aw_console_glyphs.c, 3 x 5), read from their own tables."""
    if size == 'small':
        source = (Path(root) / CONSOLE_GLYPHS).read_text(encoding='utf-8')
        table = source[source.index('glyphs[95][5]={'):]
        rows = [[int(v) for v in m.group(1).split(',')]
                for m in re.finditer(r'\{([0-9,]+)\}', table[:table.index('};')])]
        if len(rows) != 95 or any(len(r) != 5 for r in rows):
            raise ValueError('The console glyph table is not 95 glyphs of 5 rows')
        return BitFont({chr(32 + i): r for i, r in enumerate(rows)}, 3)
    if size != 'normal':
        raise ValueError('The console letters are normal or small')
    import importlib.util
    spec = importlib.util.spec_from_file_location('debug_font', Path(root) / 'tools' / 'debug_font.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    glyphs = dict(module.GLYPHS)
    glyphs.setdefault(' ', [0] * 7)
    return BitFont(glyphs, 5)


class CellFont:
    """One of the image's converted fonts: AWF1 (tools/prepare_ui.py: magic16.awf, magicclear12.awf; coverage 0..3,
    drawn as LEVELS) or AWP1 (tools/reading_font_aa.py: reading12.awp; coverage 0..15). A glyph's pixels sit at
    the pen plus its signed left and top, and the pen moves by its advance (aw_ui.c AW_UIText, reading_text)."""
    def __init__(self, raw, levels=AWF_LEVELS):
        raw = bytes(raw)
        if raw[:4] not in (b'AWF1', b'AWP1') or len(raw) < 2056 or \
                len(raw) != 2056 + struct.unpack_from('<H', raw, 6)[0]:
            raise ValueError('Not an AWF1 or AWP1 font')
        self.raw, self.size, self.bits, self.levels = raw, raw[4], 2 if raw[:4] == b'AWF1' else 4, tuple(levels)
        self.metrics = [struct.unpack_from('<HBBbbBB', raw, 8 + 8 * c) for c in range(256)]
        for offset, w, h, *_ in self.metrics:
            if w > 32 or h > 32 or 2056 + offset + (w * h * self.bits + 7) // 8 > len(raw):
                raise ValueError('A glyph outside the font')

    def ink(self, text, kern=0):
        """The text's coverage (0..15) cut to its ink."""
        points, pen = [], 0
        for ch, gap in zip(text, _gaps(kern, text)):
            offset, w, h, left, top, advance, _ = self.metrics[ch.encode('cp1252')[0]]
            data = self.raw[2056 + offset:]
            drawn = 0
            for k in range(w * h):
                if self.bits == 2:
                    level = self.levels[(data[k >> 2] >> (6 - 2 * (k & 3))) & 3]
                else:
                    level = (data[k >> 1] >> (0 if k & 1 else 4)) & 15
                if level:
                    points.append((pen + left + k % w, top + k // w, level))
                    drawn += 1
            if not drawn and ch != ' ':
                raise ValueError('The font has no %r' % ch)
            pen += advance + gap
        return _tight(points)


def label_ink(fonts, label):
    """(levels, left, top): the LABEL's ink in its shade, and the screen place of its top-left. Its x, y is the centre
    of its ink's bounds (half the width and height rounded down: left = x - width // 2)."""
    import numpy as np
    levels = fonts[label['style']].ink(label['text'], label.get('kern', 0)).astype(np.int32)
    if 'boost' in label:
        levels = np.minimum(SHADES - 1, np.floor(levels * float(label['boost']) + .5)).astype(np.int32)
    shaded = ((levels * int(label['shade']) + 7) // (SHADES - 1)).astype(np.uint8)
    height, width = levels.shape
    return shaded, label['x'] - width // 2, label['y'] - height // 2


def label_box(fonts, label):
    """[left, top, right, bottom] (inclusive) of the label's ink on the screen."""
    levels, left, top = label_ink(fonts, label)
    return [left, top, left + levels.shape[1] - 1, top + levels.shape[0] - 1]


def line_points(line):
    """The screen pixels of a leader line [x, y, x, y, ...]: each segment stepped along its longer side, one pixel a
    step, every point rounded half up (BookArt v2.3.0's leader lines)."""
    import math
    if len(line) < 4 or len(line) % 2:
        raise ValueError('A line needs two points or more: %r' % (list(line),))
    out = []
    for i in range(0, len(line) - 3, 2):
        x, y, u, v = line[i:i + 4]
        steps = max(abs(u - x), abs(v - y))
        for n in range(steps + 1):
            out.append((math.floor(x + n * (u - x) / (steps or 1) + .5), math.floor(y + n * (v - y) / (steps or 1) + .5)))
    return out


def table_problems(table):
    """Every collision of the table's own lines, from the boxes it records (no font or texture needed): a label or
    leader outside the screen, two labels whose boxes overlap, a leader or a line through a label's box. Empty = the
    table passes. (set_labels checks the pixels themselves, and that each recorded box is the measured one.)"""
    out = []
    labels = table['labels']
    for label in labels:
        left, top, right, bottom = label['box']
        if not (0 <= left <= right < VIEW_WIDTH and 0 <= top <= bottom < VIEW_HEIGHT):
            out.append('%s: outside the screen' % label['text'])
    for i, a in enumerate(labels):
        for b in labels[i + 1:]:
            p, q = a['box'], b['box']
            if p[0] <= q[2] and q[0] <= p[2] and p[1] <= q[3] and q[1] <= p[3]:
                out.append('%s and %s overlap' % (a['text'], b['text']))
    for x0, x1, y in table['leaders']:
        if not (0 <= x0 <= x1 < VIEW_WIDTH and 0 <= y < VIEW_HEIGHT):
            out.append('leader %r: outside the screen' % ([x0, x1, y],))
        for label in labels:
            left, top, right, bottom = label['box']
            if top <= y <= bottom and x0 <= right and x1 >= left:
                out.append('leader %r through %s' % ([x0, x1, y], label['text']))
    for line in table.get('lines', []):
        points = line_points(line)
        if not all(0 <= x < VIEW_WIDTH and 0 <= y < VIEW_HEIGHT for x, y in points):
            out.append('line %r: outside the screen' % (list(line),))
        for label in labels:
            left, top, right, bottom = label['box']
            if any(left <= x <= right and top <= y <= bottom for x, y in points):
                out.append('line %r through %s' % (list(line), label['text']))
    return out


def set_labels(view, table, fonts):
    """(shades, problems): VIEW with the table's leaders and lines and its labels set on it. A leader or a line is
    drawn at the table's leader_shade (LEADER_SHADE by default) where the view has no ink. A problem is a label outside
    the screen, a label pixel on the map's ink, a leader, a line or an earlier label, or a box that differs from the
    one the table records (its font changed)."""
    import numpy as np
    out = view.copy()
    problems = list(table_problems(table))
    shade = int(table.get('leader_shade', LEADER_SHADE))

    def lead(x, y):
        if 0 <= x < VIEW_WIDTH and 0 <= y < VIEW_HEIGHT and not out[y, x]:
            out[y, x] = shade
    for x0, x1, y in table['leaders']:
        for x in range(x0, x1 + 1):
            lead(x, y)
    for line in table.get('lines', []):
        for x, y in line_points(line):
            lead(x, y)
    for label in table['labels']:
        levels, left, top = label_ink(fonts, label)
        box = [left, top, left + levels.shape[1] - 1, top + levels.shape[0] - 1]
        if box != list(label['box']):
            problems.append('%s: measures %r, the table records %r' % (label['text'], box, label['box']))
        if left < 0 or top < 0 or box[2] >= VIEW_WIDTH or box[3] >= VIEW_HEIGHT:
            problems.append('%s: outside the screen' % label['text'])
            continue
        under = out[top:box[3] + 1, left:box[2] + 1]
        hits = int(((levels > 0) & (under > 0)).sum())
        if hits:
            problems.append('%s: %d pixels on ink' % (label['text'], hits))
        np.maximum(under, levels, out=under)
    return out, problems


def map_view(alpha, table, fonts, rgb=None):
    """(shades, problems): the map whose ink coverage is ALPHA ((height, width), 0..255) as its full-screen view by
    TABLE (masks, then joins, the box, the gamma, leaders, lines, labels); a table with a tone reads its density from
    RGB ((height, width, 3)). Every pixel outside the map's box is the page (0). Problems as set_labels; the caller
    keeps the original art alone on any."""
    import numpy as np
    left, top, width, height = table['box']
    if left < 0 or top < 0 or left + width > VIEW_WIDTH or top + height > VIEW_HEIGHT:
        raise ValueError('The map box is outside the screen')
    ink = joined(masked(alpha, table['masks']), table.get('joins', []))
    density = None
    if 'tone' in table:
        if rgb is None:
            raise ValueError('The table reads the ink from the colour: no colour given')
        density = tone_density(rgb.astype(np.float64), table['tone'])
    view = np.zeros((VIEW_HEIGHT, VIEW_WIDTH), dtype=np.uint8)
    view[top:top + height, left:left + width] = ink_shades(coverage(ink, width, height, density),
                                                           table.get('gamma', INK_GAMMA))
    return set_labels(view, table, fonts)


def ink_rgb(rgba):
    """The ink colour of the picture RGBA ((height, width, 4)): the mean colour of its pixels of alpha 128 and over,
    rounded."""
    import numpy as np
    ink = rgba[rgba[:, :, 3] >= 128][:, :3]
    if not len(ink):
        raise ValueError('The picture has no ink')
    return tuple(int(v) for v in np.floor(ink.mean(axis=0) + .5))


def shade_ramp(palette, ink):
    """The 16 palette entries of the shades on PALETTE, as aw_ui.c reading_ramp builds a reading font's table: entry 0
    the page (AW_UIColor(255,255,255), the reader's page), 15 the ink (AW_UIColor of INK), entry i the entry AW_UIColor
    picks for i/15 of the ink mixed into the page."""
    skip = ui_skip(palette)
    page, fg = ui_colour(palette, (255, 255, 255), skip), ui_colour(palette, ink, skip)
    b, f = palette[page * 3:page * 3 + 3], palette[fg * 3:fg * 3 + 3]
    ramp = [page]
    for i in range(1, SHADES - 1):
        ramp.append(ui_colour(palette, [((SHADES - 1 - i) * b[k] + i * f[k] + 7) // (SHADES - 1) for k in range(3)],
                              skip))
    return ramp + [fg]


def awi(shades, ramp):
    """The view SHADES (VIEW_HEIGHT x VIEW_WIDTH, 0..15) as AWI1 through RAMP (shade_ramp)."""
    import numpy as np
    table = np.array(ramp, dtype=np.uint8)
    return b'AWI1' + struct.pack('<HH', VIEW_WIDTH, VIEW_HEIGHT) + table[shades].tobytes()


# --- the table ----------------------------------------------------------------------------------------------------

def map_tables(root=ROOT):
    """config/book-map-labels.json, checked: {"fonts": {style: gfx file}, "awf_shades": [4 shades], "maps": [entry]}.
    An entry names a map texture by its SHA-256 values (the archive's DDS and the loose TGA of the same art) and its
    card; a lettered one also carries its "box" ([left, top, width, height] on the screen), "masks", "leaders",
    "labels" and "console", and may carry the layout's optional fields (THE MAP VIEW above)."""
    doc = json.loads((Path(root) / MAP_LABELS).read_text(encoding='utf-8'))
    if doc.get('schema') != 1 or not isinstance(doc.get('maps'), list):
        raise ValueError('%s: not schema 1' % MAP_LABELS)
    shades = doc.get('awf_shades', list(AWF_LEVELS))
    if len(shades) != 4 or shades[0] != 0 or sorted(shades) != shades or shades[-1] >= SHADES:
        raise ValueError('%s: awf_shades are 4 rising shades from 0' % MAP_LABELS)
    keys, hashes = set(), set()
    for entry in doc['maps']:
        if entry['key'] in keys or any(h in hashes or not re.fullmatch('[0-9a-f]{64}', h) for h in entry['sha256']):
            raise ValueError('%s: %s repeats a key or a hash, or has a bad hash' % (MAP_LABELS, entry['key']))
        keys.add(entry['key'])
        hashes.update(entry['sha256'])
        card(0, entry['card'])
        if 'labels' in entry:
            problem = entry_problem(entry)
            if problem:
                raise ValueError('%s: %s: %s' % (MAP_LABELS, entry['key'], problem))
    for style, pattern in FONT_FILES.items():
        if not re.fullmatch(pattern, doc['fonts'].get(style, '')):
            raise ValueError('%s: the %s font is a %s file' % (MAP_LABELS, style, pattern))
    return doc


def entry_problem(entry):
    """What is wrong with a lettered map ENTRY's fields, or None."""
    if entry.get('console', 'normal') not in ('normal', 'small'):
        return 'console is normal or small'
    for label in entry['labels']:
        if label['style'] not in STYLES or not 0 < int(label['shade']) < SHADES or len(label['box']) != 4:
            return 'bad label %r' % label.get('text')
        if label['style'] == 'narrow' and any(ch != ' ' and ch not in entry.get('narrow', {}) for ch in label['text']):
            return 'the narrow letters have no glyph for %r' % label['text']
        if not 1 <= label.get('boost', 1) <= 2:
            return 'a boost is 1..2: %r' % label['text']
    for ch, rows in entry.get('narrow', {}).items():
        if len(ch) != 1 or len(rows) != NARROW_ROWS or not all(0 <= r < 1 << NARROW_COLUMNS for r in rows):
            return 'the narrow glyph %r is not %d rows of %d bits' % (ch, NARROW_ROWS, NARROW_COLUMNS)
    for join in entry.get('joins', []):
        if len(join) != 3 or not 0 < join[0] <= 8 or not 0 < join[1] <= 1:
            return 'a join is [diameter up to 8, strength 0..1, points]: %r' % (join,)
    try:
        for line in entry.get('lines', []):
            line_points(line)
    except ValueError as error:
        return str(error)
    if not 0 < int(entry.get('leader_shade', LEADER_SHADE)) < SHADES or not 0 < entry.get('gamma', INK_GAMMA) <= 2:
        return 'leader_shade is 1..15 and gamma 0..2'
    tone = entry.get('tone')
    if tone is not None and (sorted(tone) != ['clamp', 'dark', 'dark_below', 'line', 'weights'] or
                             len(tone['weights']) != 3 or len(tone['line']) != 2 or len(tone['clamp']) != 2):
        return 'a tone has weights, dark_below, dark, line and clamp'
    if 'ink' in entry and (len(entry['ink']) != 3 or not all(0 <= v <= 255 for v in entry['ink'])):
        return 'ink is an RGB colour'
    return None


def map_entry(doc, sha256):
    """The table entry whose texture has the SHA-256 SHA256, or None."""
    return next((entry for entry in doc['maps'] if sha256 in entry['sha256']), None)


def card_text(entry):
    """The card of a picture: its map entry's, or PICTURE_CARD."""
    return entry['card'] if entry else PICTURE_CARD


def map_fonts(doc, entry, id1, root=ROOT):
    """{style: font} of the styles ENTRY's labels use: the title, large and reading fonts from the image's ID1 folder
    (the files the table names, an AWF1 drawn in the table's awf_shades), the small ones the console letters the entry
    names, the narrow ones the entry's own narrow letters."""
    fonts = {}
    for style in sorted({label['style'] for label in entry['labels']}):
        if style == 'small':
            fonts[style] = console_font(root, entry.get('console', 'normal'))
        elif style == 'narrow':
            fonts[style] = BitFont(dict(entry['narrow'], **{' ': [0] * NARROW_ROWS}), NARROW_COLUMNS)
        else:
            fonts[style] = CellFont((Path(id1) / doc['fonts'][style]).read_bytes(),
                                    doc.get('awf_shades', AWF_LEVELS))
    return fonts


def lettered(awr, doc, entry, id1, palette, root=ROOT):
    """(AWI1 or None, problems): the lettered view of the map picture AWR (AWR1) by its table ENTRY, its fonts read
    from the image's ID1 folder, on PALETTE. None with the problems when a font is missing or bad or a label fails.
    Shade 15 is the entry's ink colour, or the mean colour of the picture's ink."""
    rgba = awr_rgba(awr)
    try:
        fonts = map_fonts(doc, entry, id1, root)
    except (OSError, ValueError) as error:
        return None, ['font: %s' % error]
    try:
        shades, problems = map_view(rgba[:, :, 3], entry, fonts, rgba[:, :, :3])
    except ValueError as error:
        return None, [str(error)]
    if problems:
        return None, problems
    return awi(shades, shade_ramp(palette, tuple(entry['ink']) if 'ink' in entry else ink_rgb(rgba))), []


def measure(gfx, root=ROOT):
    """Record each label's measured box in the table (a new table, or after its fonts or its console changed), the
    title, large and reading fonts read from GFX (an image's id1 folder); prints each table's collisions."""
    path = Path(root) / MAP_LABELS
    doc = map_tables(root)
    for entry in doc['maps']:
        if 'labels' not in entry:
            continue
        fonts = map_fonts(doc, entry, gfx, root)
        for label in entry['labels']:
            label['box'] = label_box(fonts, label)
        print('%s: %s' % (entry['key'], '; '.join(table_problems(entry)) or 'no collisions'))
    path.write_text(dumps_tables(doc), encoding='utf-8', newline='\n')


def dumps_tables(doc):
    """The table as the repo keeps it: one line per mask, leader and label."""
    def compact(value):
        return json.dumps(value, ensure_ascii=False, separators=(', ', ': '))
    lines = ['{']
    lines += [' %s: %s,' % (json.dumps(k), compact(v)) for k, v in doc.items() if k != 'maps']
    lines.append(' "maps": [')
    for i, entry in enumerate(doc['maps']):
        lines.append('  {')
        items = list(entry.items())
        for j, (k, v) in enumerate(items):
            end = ',' if j + 1 < len(items) else ''
            if isinstance(v, list) and v and isinstance(v[0], (list, dict)):
                lines.append('   %s: [' % json.dumps(k))
                lines += ['    %s%s' % (compact(x), ',' if n + 1 < len(v) else '') for n, x in enumerate(v)]
                lines.append('   ]' + end)
            else:
                lines.append('   %s: %s%s' % (json.dumps(k), compact(v), end))
        lines.append('  }' + (',' if i + 1 < len(doc['maps']) else ''))
    return '\n'.join(lines + [' ]', '}']) + '\n'


def main(argv=None):
    p = argparse.ArgumentParser(description='The map label table (config/book-map-labels.json).')
    sub = p.add_subparsers(dest='command', required=True)
    m = sub.add_parser('measure', help="record each label's box, measured with an image's fonts")
    m.add_argument('--id1', required=True, type=Path, help="an image's id1 folder (its gfx/*.awf and *.awp fonts)")
    a = p.parse_args(argv)
    if a.command == 'measure':
        measure(a.id1)


if __name__ == '__main__':
    main()
