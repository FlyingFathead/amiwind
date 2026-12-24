#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Font option 2 for books, scrolls, notes and the journal: gfx/reading12.awp (READING-FONT-STYLE-2-AA-75), and the
few letters drawn larger, gfx/reading-letters<size>.awr (READING-FONT-SIZES-75: READING_SETS; each made the same way
from option 1 at its size, its own grid and metrics, build(size=); only those letters kept, pack_letters).

The reading font at 16 coverage levels, made from the same inputs as font option 1 (the reading font the build already
writes: gfx/book12.awf from the TrueType Magic Cards font, or gfx/paper12.awf / magic12.awf from its bitmap font). The
engine draws it with a small colour table per paper and ink pair (engine/aga/src/aw_ui.c reading_text), so the edges of
the letters blend from the ink into the paper they stand on, in brown, gold and blue as well as in black.

The file, AWP1, is the AWF1 layout (aw_ui.c AW_UIValidateFont) with 4-bit coverage: b'AWP1', the size (12), the line
height (14), the pixel bytes (u16), then 256 eight-byte metrics '<HBBbbBB' (pixel offset, width, height, left, top,
advance, 0), then the pixels, two to a byte, the high nibble first, each glyph starting on a byte (an odd last pixel
padded with 0). Coverage 0 is paper, 15 is the full ink.

EVERY ADVANCE IS OPTION 1'S, byte for byte: no page re-flows and the journal's link boxes (AW_UIWidth) stay where
they are; the engine refuses a file whose advances differ from the option 1 font it is drawn beside.

The glyphs:
- the signs the TrueType font draws (font_slots.TRUETYPE_SIGNS): the outline rasterized at 16x and each output pixel
  the source coverage integrated over it, on a vertical grid that keeps option 1's cap line, x-height line and
  descender line and moves the baseline one row down, so the lowercase body is 6 rows instead of 5; each sign is fitted
  inside its own advance (the outside review's method: tools/reading_font_aa.py fit);
- an accented letter: that option 2 letter with the original's accent at the original's distance (font_slots.compose,
  the same rule option 1 uses), so it has the same body as the letters around it;
- every other sign (the ornaments, the signs the TrueType font lacks) and every glyph made from the bitmap font: the
  original bitmap glyph option 1 draws, at the same place and size, its coverage kept at 16 levels instead of 4 inside
  option 1's own pixels (no pixel is added around it);
- control codes and the signs drawn as nothing: as option 1.
All coverage goes through the same curve (thin strokes stronger, the counters of e, a, o and s kept) before it is
rounded to 0..15.
"""
import hashlib
import statistics
import struct

import numpy as np
from PIL import Image, ImageFont

import font_slots
from prepare_ui import OriginalFont, pack_font, pack_glyphs, rasterize_truetype

FORMAT = b'AWP1'
SIZE, LINE = 12, 14
# READING-FONT-SIZES-75: the few letters the reading screens draw larger than the body, by size, THE ONE PLACE THEY ARE
# LISTED: each size's letters are option 2 at that size made by build() from the same inputs as the body's (option 1 at
# that size, in memory), only those glyphs kept, in their own small file gfx/reading-letters<size>.awr (pack_letters;
# engine/aga/src/aw_ui.c AW_UIReadingText). Why not whole fonts at these sizes: the maintainer's v5 mockup of the
# journal index (December 2026) sets only its letters and a few words larger; a whole option 2 font at 15 is about
# 9.6 KB (the game's own font, measured), its 26 capitals about 1.8 KB. His decisions (December 2026): the capitals A
# to Z at 15 (the index's letters and a letter's heading; any reading screen may draw them), and the index's words at
# the mockup's sizes, Topics and Quests at 14, Cancel and Back at 13. A word is drawn at its size only when every one
# of its letters is in that size's file; else the whole word at 12 (engine/aga/src/aw_ui.c AW_UIReadingText).
# Another word at a larger size is one more entry here (and its draw call); a new size also needs SIZES and the
# engine's READING_LETTER_SIZES. READER-BUTTON-WORDS-ILLEGIBLE-76: a scroll's buttons at 13 too, the journal's button
# size (engine/aga/src/aw_reader.c scroll_button: Take, Close, Next, Prev, the owned scroll's Steal, the opening notes'
# Duties and Accept; the game's own words for Take and Close come from books.awb and are drawn at 12 when one of their
# letters is not here).
CAPITAL_LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
SCROLL_BUTTON_WORDS = ('Take', 'Close', 'Next', 'Prev', 'Steal', 'Duties', 'Accept')


def letters_of(*words):
    """The distinct letters of WORDS, in byte order (a READING_SETS entry)."""
    return ''.join(sorted(set(''.join(words))))


READING_SETS = {
    13: letters_of('Cancel', 'Back', *SCROLL_BUTTON_WORDS),
    14: letters_of('Topics', 'Quests'),
    15: CAPITAL_LETTERS,
}
SIZES = (SIZE, 13, 14, 15)       # the sizes build() makes (13 to 15: READING_SETS)
LETTERS_ASSET = 'gfx/reading-letters%d.awr'
LETTERS_FORMAT = b'AWR1'
LEVELS = 16
SUPERSAMPLE = 16
# engine/aga/src/aw_ui.c: a reading font is at most FONT_MAX_BYTES, 26624 bytes, with the 2056-byte head
PIXEL_CAP = 26624 - 2056
# The outside review's fit: room left between letters inside each advance (calligraphic overhangs are drawn inside
# their own cell), the cell's centring, and the five sideways nudges tried, the sharpest kept (a nudge costs a little).
GAP, CENTRE = .62, -.08
NUDGES, NUDGE_COST = (0., -.12, .12, -.24, .24), .8
# Its anchors for Magic Cards.ttf at 12 px, in pixels from the baseline: the cap line, the x-height line, the baseline
# and the descender line as the grid places them. Used when the font's measured lines are within ANCHOR_TOLERANCE of
# them (the game's Magic Cards.ttf: measured -8.44, -4.81, 0.19, 3.69); any other font uses its measured lines.
TUNED_ANCHORS = (-8.85, -4.84, .10, 3.82)
ANCHOR_TOLERANCE = .5
CAPITALS = 'ABCDEFGHIKLMNOPRSTUVWXZ'
X_LETTERS = font_slots.BASELINE_LETTERS
DESCENDERS = 'gjpqy'
# A 4-level glyph pixel is ink from source coverage 43 of 255 (prepare_ui OriginalFont.bake: round(a * 3 / 255) > 0;
# the filled paper ink's cut-off is the same 43)
INK_FROM = 43


def curve(coverage):
    """The outside review's ink curve: thin diagonals stronger while the counters of e, a, o and s stay open."""
    return np.clip((np.asarray(coverage, dtype=np.float64) ** .70 - .45) * 1.10 + .45, 0, 1)


def quantize(a):
    return np.floor((LEVELS - 1) * np.asarray(a) + .5).astype(np.uint8)


def unpack(raw):
    """The glyphs of an AWF1 (2-bit) or AWP1 (4-bit) font: dicts with width, height, left, top, advance and 'cover',
    a (height, width) array of coverage levels (0..3 or 0..15)."""
    raw = bytes(raw)
    if raw[:4] not in (b'AWF1', FORMAT) or len(raw) < 2056:
        raise ValueError('not an AWF1 or AWP1 font')
    bits = 2 if raw[:4] == b'AWF1' else 4
    if len(raw) != 2056 + struct.unpack_from('<H', raw, 6)[0]:
        raise ValueError('the font length does not match its header')
    out = []
    for code in range(256):
        offset, width, height, left, top, advance, zero = struct.unpack_from('<HBBbbBB', raw, 8 + 8 * code)
        n = width * height
        k = np.arange(n)
        need = (n * bits + 7) // 8
        if 2056 + offset + need > len(raw):
            raise ValueError('glyph %02X reaches past the pixels' % code)
        data = np.frombuffer(raw, np.uint8, count=need, offset=2056 + offset) if need else np.zeros(0, np.uint8)
        if bits == 2:
            cover = (data[k >> 2] >> (6 - 2 * (k & 3))) & 3
        else:
            cover = (data[k >> 1] >> np.where(k & 1, 0, 4)) & 15
        out.append(dict(code=code, offset=offset, width=width, height=height, left=left, top=top, advance=advance,
                        zero=zero, cover=cover.astype(np.uint8).reshape(height, width)))
    return out


def _median(values):
    return statistics.median(values) if values else None


def option1_lines(glyphs):
    """Option 1's cap line, x-height line, baseline and descender line, as rows from the line top (the medians over
    capitals, the lowercase letters without ascender or descender, and g j p q y)."""
    def extent(chars, end):
        found = []
        for ch in chars:
            g = glyphs[ord(ch)]
            rows = np.nonzero(g['cover'].any(axis=1))[0]
            if len(rows):
                found.append(g['top'] + (int(rows[-1]) + 1 if end else int(rows[0])))
        return _median(found)
    lines = (extent(CAPITALS, False), extent(X_LETTERS, False), extent(X_LETTERS, True), extent(DESCENDERS, True))
    if any(v is None for v in lines):
        raise ValueError('option 1 lacks the letters its lines are measured on')
    return lines


def weights(edges, n):
    """For output cells between EDGES (in source units), the share of each of the N source cells in each output
    cell's area, averaged over the output cell."""
    lo, hi = edges[:-1, None], edges[1:, None]
    column = np.arange(n)
    return np.maximum(0, np.minimum(hi, column + 1) - np.maximum(lo, column)) / (hi - lo)


def row_edges(grid, anchors, first, last):
    """The source positions of the output row edges FIRST .. LAST+1: piecewise linear through (grid row, anchor),
    continued past both ends with the slope of the end segments, so ink above the cap line or below the descender
    line is placed, not cut."""
    rows = np.arange(first, last + 2, dtype=np.float64)
    grid, anchors = np.asarray(grid, np.float64), np.asarray(anchors, np.float64)
    y = np.interp(rows, grid, anchors)
    low, high = rows < grid[0], rows > grid[-1]
    y[low] = anchors[0] + (rows[low] - grid[0]) * (anchors[1] - anchors[0]) / (grid[1] - grid[0])
    y[high] = anchors[-1] + (rows[high] - grid[-1]) * (anchors[-1] - anchors[-2]) / (grid[-1] - grid[-2])
    return y


def fit(alpha, top, width, advance, edges):
    """The outside review's fit: integrate the source coverage ALPHA (rows from TOP, in the units of EDGES) over each
    output pixel of a cell ADVANCE wide, the ink WIDTH pixels wide at most ADVANCE - GAP, centred, nudged sideways to
    the sharpest of NUDGES. Returns (levels, the share of ink outside the rows) or (None, 0)."""
    if not alpha.size or advance < 1:
        return None, 0.
    width = min(advance - GAP, width)
    if width <= 0:
        return None, 0.
    x = (advance - width) * .5 + CENTRE
    y = edges - top
    # SUITE-NUMPY-MODULE-CRASH-SIGSEGV-75: einsum, never "@": the linear algebra library numpy hands "@" to crashes on
    # more than about 300 summed rows or columns (prepare_reading._area_product); a drawn letter here can be that large
    vertical = np.einsum('ts,sc->tc', weights(y, alpha.shape[0]), alpha)
    rows = alpha.sum(axis=1)
    inside = np.clip(np.minimum(y[-1], np.arange(alpha.shape[0]) + 1) - np.maximum(y[0], np.arange(alpha.shape[0])), 0, 1)
    lost = 1. - float((rows * inside).sum() / rows.sum()) if rows.sum() else 0.
    best = None
    for nudge in NUDGES:
        columns = (np.arange(advance + 1) - x + nudge) * alpha.shape[1] / width
        cover = np.einsum('tc,oc->to', vertical, weights(columns, alpha.shape[1]))
        score = float((cover * cover).sum()) - NUDGE_COST * nudge * nudge
        if best is None or score > best[0]:
            best = (score, cover)
    return quantize(curve(best[1])), lost


def truetype_face(path, size):
    """The TrueType font at SIZE with the character map prepare_ui.rasterize_truetype reads it with."""
    for encoding in ('unic', 'symb'):
        try:
            return ImageFont.truetype(str(path), size, encoding=encoding, layout_engine=ImageFont.Layout.BASIC)
        except OSError:
            pass
    raise ValueError('cannot load the character map of ' + str(path))


def outline(face, char):
    """(coverage 0..1 cropped to the ink, its top in source pixels from the baseline) or None without ink."""
    mask, (_, offset) = face.getmask2(char, mode='L', anchor='ls')
    box = mask.getbbox()
    if not box:
        return None
    x0, y0, x1, y1 = box
    alpha = np.frombuffer(bytes(mask), np.uint8).reshape(mask.size[::-1])[y0:y1, x0:x1] / 255.
    return alpha, offset + y0


def measured_anchors(face):
    """The font's own cap line, x-height line, baseline and descender line, in pixels at 12 from the baseline."""
    def extent(chars, end):
        found = []
        for ch in chars:
            drawn = outline(face, ch)
            if drawn is not None:
                found.append((drawn[1] + (drawn[0].shape[0] if end else 0)) / SUPERSAMPLE)
        return _median(found)
    lines = (extent(CAPITALS, False), extent(X_LETTERS, False), extent(X_LETTERS, True), extent(DESCENDERS, True))
    if any(v is None for v in lines):
        raise ValueError('the TrueType font lacks the letters its lines are measured on')
    return tuple(round(v, 3) for v in lines)


def _levels_glyph(levels, left, top, advance, first_row=0):
    """A glyph from an output cell: cropped to its ink; None without ink."""
    rows, columns = np.nonzero(levels)
    if not len(rows):
        return None
    cut = levels[rows.min():rows.max() + 1, columns.min():columns.max() + 1]
    return dict(width=cut.shape[1], height=cut.shape[0], left=left + int(columns.min()),
                top=top + first_row + int(rows.min()), advance=advance, cover=cut)


def _as_mask(glyph):
    """The glyph as font_slots expects it (a PIL 'L' mask, 17 per level)."""
    return dict(glyph, mask=Image.fromarray((glyph['cover'].astype(np.uint16) * 17).astype(np.uint8), 'L'))


def kept_levels(raw, option1_cover):
    """The bitmap glyph's coverage RAW (0..255, the box option 1 was made from) at 16 levels inside option 1's own
    pixels: every pixel option 1 inks keeps ink (at least level 1), none is added."""
    raw = np.asarray(raw, dtype=np.float64)
    levels = np.maximum(quantize(curve(raw / 255.)), 1)
    return np.where(option1_cover > 0, levels, 0).astype(np.uint8)


def pack(glyphs, size=SIZE):
    """The AWP1 bytes of 256 glyphs (width, height, left, top, advance, cover 0..15) at SIZE (lines SIZE + 2)."""
    metrics, pixels = bytearray(), bytearray()
    for g in glyphs:
        cover = np.asarray(g['cover'], np.uint8)
        if g['width'] > 32 or g['height'] > 32 or not -32 <= g['left'] <= 32 or not -32 <= g['top'] <= 32:
            raise ValueError('glyph exceeds native limits')
        if cover.shape != (g['height'], g['width']) or (cover.size and cover.max() >= LEVELS):
            raise ValueError('glyph coverage does not match its box')
        if len(pixels) > PIXEL_CAP:
            raise ValueError('the reading font exceeds the engine\'s %d pixel bytes' % PIXEL_CAP)
        metrics.extend(struct.pack('<HBBbbBB', len(pixels), g['width'], g['height'], g['left'], g['top'],
                                   g['advance'], 0))
        values = cover.ravel()
        if len(values) % 2:
            values = np.append(values, np.uint8(0))
        pixels.extend(((values[::2] << 4) | values[1::2]).astype(np.uint8).tobytes())
    if len(pixels) > PIXEL_CAP:
        raise ValueError('the reading font exceeds the engine\'s %d pixel bytes' % PIXEL_CAP)
    return struct.pack('<4sBBH', FORMAT, size, size + 2, len(pixels)) + bytes(metrics) + bytes(pixels)


def baseline_row(glyphs):
    """The rows from a line's top to its baseline: the last ink row of x (aw_ui.c AW_UIBaseline)."""
    g = glyphs[ord('x')]
    if not g['height']:
        raise ValueError('the font has no x to find its baseline by')
    return g['top'] + g['height'] - 1


def pack_letters(option2, letters):
    """The AWR1 bytes of LETTERS (distinct signs, any order) of OPTION2 (an AWP1 font at 13 to 15): b'AWR1', the size,
    the count, 0, 0, the pixel bytes (u16), then per letter in byte order '<BBBbbBH' (its byte, width, height, left,
    its top row from the baseline (negative above it), advance, pixel offset), then the pixels as AWP1 keeps them
    (4-bit coverage, two a byte, the high nibble first, each letter from a byte). Coverage only: the ink is chosen when
    drawn. Each letter's box is cut to its ink (no empty row or column at its edges), its left and top moved with it,
    so a capital placed by its box is placed by its ink (the journal centres a capital's ink on its cell, as the
    maintainer's mockup does); a word is set by the advances, as option 2's own."""
    option2 = bytes(option2)
    if option2[:4] != FORMAT or not 13 <= option2[4] <= 15 or option2[5] != option2[4] + 2:
        raise ValueError('the letters come from option 2 at 13 to 15')
    codes = sorted({ord(ch) for ch in letters})
    if not codes or len(codes) != len(letters) or codes[0] < 33 or codes[-1] > 255:
        raise ValueError('the letters are distinct signs 33 to 255')
    glyphs = unpack(option2)
    base = baseline_row(glyphs)
    metrics, pixels = bytearray(), bytearray()
    for code in codes:
        g = glyphs[code]
        cover = np.asarray(g['cover'], np.uint8)
        rows, cols = np.flatnonzero(cover.any(axis=1)), np.flatnonzero(cover.any(axis=0))
        if not len(rows):
            raise ValueError('the letter %s has no ink' % chr(code))
        cover = cover[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
        height, width = cover.shape
        left, top = g['left'] + int(cols[0]), g['top'] + int(rows[0]) - base
        if width > 32 or height > 32 or not -32 <= top <= 32 or not -32 <= left <= 32 or g['advance'] > 32:
            raise ValueError('the letter %s does not fit the file' % chr(code))
        metrics.extend(struct.pack('<BBBbbBH', code, width, height, left, top, g['advance'], len(pixels)))
        values = cover.ravel()
        if len(values) % 2:
            values = np.append(values, np.uint8(0))
        pixels.extend(((values[::2] << 4) | values[1::2]).astype(np.uint8).tobytes())
    return struct.pack('<4sBBBBH', LETTERS_FORMAT, option2[4], len(codes), 0, 0, len(pixels)) + bytes(metrics) + \
        bytes(pixels)


def unpack_letters(raw):
    """(the size, {letter: dict(width, height, left, top (from the baseline), advance, cover)}) of an AWR1 file."""
    raw = bytes(raw)
    form, size, count, zero1, zero2, n = struct.unpack_from('<4sBBBBH', raw)
    if form != LETTERS_FORMAT or zero1 or zero2 or len(raw) != 10 + 8 * count + n:
        raise ValueError('not an AWR1 file')
    out = {}
    for i in range(count):
        code, width, height, left, top, advance, offset = struct.unpack_from('<BBBbbBH', raw, 10 + 8 * i)
        k = np.arange(width * height)
        data = np.frombuffer(raw, np.uint8, count=(width * height + 1) // 2, offset=10 + 8 * count + offset)
        out[chr(code)] = dict(width=width, height=height, left=left, top=top, advance=advance,
                              cover=((data[k >> 1] >> np.where(k & 1, 0, 4)) & 15).reshape(height, width))
    return size, out


def _copy(glyph):
    """An option 1 glyph unchanged (its 4 levels spread over 16: 0, 5, 10, 15)."""
    return dict(glyph, cover=(glyph['cover'] * 5).astype(np.uint8))


def build(option1, ttf_path=None, fnt_path=None, paper_ink='original', size=SIZE):
    """(the AWP1 bytes, a report) of font option 2 at SIZE (SIZES) for OPTION1, the AWF1 reading font at that size made
    from TTF_PATH (with FNT_PATH, its bitmap font, or None) or, without TTF_PATH, from FNT_PATH with PAPER_INK. Refuses
    (ValueError) when OPTION1 is not what those inputs make, so option 2 is always made from what option 1 shows."""
    if size not in SIZES:
        raise ValueError('the reading font sizes are %s' % (SIZES,))
    line = size + 2
    base = unpack(option1)
    if option1[:4] != b'AWF1' or option1[4:6] != bytes((size, line)):
        raise ValueError('option 1 must be a %d-pixel AWF1 font with %d-pixel lines' % (size, line))
    original = OriginalFont(fnt_path) if fnt_path is not None else None
    raw = original.bake(size, levels=256) if original is not None else None
    kinds, kept, clipped = {}, [], []
    out = [None] * 256
    report = {'format': 'AmiWind reading font option 2 1', 'levels': LEVELS, 'size_px': size}
    if ttf_path is not None:
        glyphs, unusable = rasterize_truetype(ttf_path, size, any_size=True)   # SIZES checked above
        option1_base = original.bake(size) if original is not None else None
        ttf_glyphs, sources = font_slots.truetype_glyphs(glyphs, unusable, option1_base)
        if pack_glyphs(ttf_glyphs, size) != bytes(option1):
            raise ValueError('option 1 is not the font these TrueType and bitmap inputs make')
        lines = option1_lines(base)
        grid = (lines[0], lines[1], lines[2] + 1, lines[3])
        if not grid[0] < grid[1] < grid[2] < grid[3]:
            raise ValueError('option 1\'s lines %s leave no room for the grid' % (lines,))
        face = truetype_face(ttf_path, size * SUPERSAMPLE)
        measured = measured_anchors(face)
        # the tuned anchors are the 12-pixel font's; every other size uses its own measured lines
        tuned = size == SIZE and all(abs(a - b) <= ANCHOR_TOLERANCE for a, b in zip(measured, TUNED_ANCHORS))
        anchors = TUNED_ANCHORS if tuned else measured
        inked = [g for g in base if g['cover'].any()]
        first = min(0, min(g['top'] for g in inked))
        last = max(line - 1, max(g['top'] + g['height'] - 1 for g in inked))
        edges = row_edges(grid, np.asarray(anchors) * SUPERSAMPLE, first, last)
        report.update(source_mode='ttf', supersample=SUPERSAMPLE, option1_lines=list(lines), grid=list(grid),
                      rows=[first, last], anchors=list(anchors), anchors_source='tuned' if tuned else 'measured',
                      measured_anchors=list(measured))
        # the letters and signs the TrueType font draws, fitted in their option 1 advances
        letters = {}
        for code in range(256):
            slot, g = font_slots.TARGETS[code], base[code]
            if sources[code] != 'truetype' or font_slots.control(code) or slot == 0x20 or not g['cover'].any():
                continue
            drawn = outline(face, bytes([slot]).decode('cp1252'))
            if drawn is None:
                continue
            levels, lost = fit(drawn[0], drawn[1], drawn[0].shape[1] / SUPERSAMPLE, g['advance'], edges)
            glyph = _levels_glyph(levels, 0, 0, g['advance'], first) if levels is not None else None
            if glyph is not None:
                out[code] = glyph
                kinds[code] = 'outline'
                if code == slot:
                    letters[slot] = glyph
                if lost > .02:
                    clipped.append({'byte': '%02X' % code, 'ink_outside': round(lost, 3)})
        # accented letters: the option 2 letter with the original's accent (font_slots.compose, option 1's rule), the
        # accent at 16 levels inside the original's own pixels
        if original is not None:
            accents = []
            for r, o in zip(raw, option1_base):
                if o['mask'] is None:
                    accents.append(dict(r, mask=None))
                else:
                    cover = kept_levels(np.asarray(r['mask']), np.asarray(o['mask']) // 85)
                    accents.append(dict(r, mask=Image.fromarray((cover * 17).astype(np.uint8), 'L')))
            truetype = [_as_mask(letters[c]) if c in letters else dict(font_slots.EMPTY) for c in range(256)]
            for code in range(256):
                if sources[code] != 'composed':
                    continue
                composed = font_slots.compose(font_slots.TARGETS[code], truetype, accents)
                if composed is None:
                    out[code] = _copy(base[code])
                    kinds[code] = 'option 1'
                    kept.append({'byte': '%02X' % code, 'why': 'the original\'s accent does not fit above or below '
                                 'the option 2 letter inside the line (font_slots.compose)'})
                    continue
                cover = (np.asarray(composed['mask'], np.uint16) // 17).astype(np.uint8)
                out[code] = dict(width=composed['width'], height=composed['height'], left=composed['left'],
                                 top=composed['top'], advance=base[code]['advance'], cover=cover)
                kinds[code] = 'composed'
    else:
        if original is None:
            raise ValueError('option 2 needs the TrueType font or the bitmap font option 1 was made from')
        if pack_font(fnt_path, size, paper_ink=paper_ink) != bytes(option1):
            raise ValueError('option 1 is not the font this bitmap font makes with %s paper ink' % paper_ink)
        report.update(source_mode='bitmap', supersample=None, grid=None, anchors=None)
    # every other inked sign: the bitmap glyph option 1 draws, at 16 levels inside its own pixels
    for code in range(256):
        g = base[code]
        if out[code] is not None:
            continue
        if not g['cover'].any() or font_slots.control(code):
            out[code] = _copy(g)
            kinds[code] = 'empty' if not g['cover'].any() else 'control'
            continue
        slot = font_slots.TARGETS[code]
        source = np.asarray(raw[slot]['mask']) if raw is not None and slot is not None and \
            raw[slot]['mask'] is not None else None
        if source is not None and source.shape == g['cover'].shape:
            out[code] = dict(g, cover=kept_levels(source, g['cover']))
            kinds[code] = 'bitmap'
        else:
            out[code] = _copy(g)
            kinds[code] = 'option 1'
            kept.append({'byte': '%02X' % code, 'why': 'the TrueType outline gave no ink and there is no bitmap glyph '
                         'of option 1\'s size to take 16 levels from'})
    for code, g in enumerate(out):
        g['advance'] = base[code]['advance']
    payload = pack(out, size)
    if payload[14:2056:8] != bytes(option1)[14:2056:8]:
        raise ValueError('an advance differs from option 1')
    counts = {}
    for kind in kinds.values():
        counts[kind] = counts.get(kind, 0) + 1
    report.update(asset='gfx/reading%d.awp' % size, sha256=hashlib.sha256(payload).hexdigest(), bytes=len(payload),
                  pixel_bytes=len(payload) - 2056, option1_sha256=hashlib.sha256(bytes(option1)).hexdigest(),
                  advances_equal=True, glyphs=dict(sorted(counts.items())), kept_option1=kept, clipped=clipped)
    return payload, report
