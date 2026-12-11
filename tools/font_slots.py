#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Which glyph of a Morrowind font each game byte shows (FONT-TTF-COVERAGE-32, FONT-BITMAP-INDEX-32).

The game's text is Windows-1252 and the engine draws byte b with the font's slot b (engine/aga/src/aw_ui.c AW_UIText),
so the builder puts in slot b the glyph the original shows for byte b. The rule is OpenMW's
(components/fontloader/fontloader.cpp, the ToUTF8 tables): a Morrowind bitmap font (.fnt) holds its 256 glyphs in
the order of code page 437; a text byte is read as Windows-1252, and the glyph drawn is the slot whose code page 437
character is the same one; else one of OpenMW's substitutions (curly quotes to straight ones, dashes to a hyphen,
accented capitals to the plain letter, ...); four signs are drawn as nothing; anything else draws the underscore. The
five bytes Windows-1252 leaves undefined read as a space.

A TrueType font (the loose BookArt Magic Cards.ttf) is used only where it draws the same sign: printable ASCII except
the eight codes where Magic Cards.ttf draws ornaments or another mark ([ \\ ] _ ` { | }), and only when the font
really has a glyph there. An accented letter is the TrueType font's plain letter with the original's accent, set at
the original's distance from the letter (so it has the same face and size as the letters around it, as the original's
accented letters have beside its own); every other slot takes the original bitmap font's glyph, aligned to the
TrueType baseline. Bytes 0-31 and 127 are control codes and keep what they had.
"""
import hashlib
import struct
import unicodedata

UNDERSCORE = 95
# OpenMW's substitutions: the Unicode character, the code page 437 slot drawn for it (fontloader.cpp "additional").
SUBSTITUTES = {
    0x201A: 44, 0x201E: 44, 0x2026: 46, 0x2020: 43, 0x2021: 216, 0x02C6: 94, 0x2030: 37, 0x0160: 83, 0x2039: 60,
    0x0152: 79, 0x017D: 90, 0x2018: 39, 0x2019: 39, 0x201C: 34, 0x201D: 34, 0x2013: 45, 0x2014: 45, 0x02DC: 126,
    0x2122: 84, 0x0161: 115, 0x203A: 62, 0x0153: 111, 0x017E: 122, 0x0178: 89, 0x00A6: 221, 0x00A8: 34, 0x00A9: 99,
    0x00AD: 45, 0x00AE: 114, 0x00AF: 95, 0x00B3: 51, 0x00B4: 39, 0x00B8: 44, 0x00B9: 49, 0x00C0: 65, 0x00C1: 65,
    0x00C2: 65, 0x00C3: 65, 0x00C8: 69, 0x00CA: 69, 0x00CB: 69, 0x00CC: 73, 0x00CD: 73, 0x00CE: 73, 0x00CF: 73,
    0x00D0: 68, 0x00D2: 79, 0x00D3: 79, 0x00D4: 79, 0x00D5: 79, 0x00D7: 120, 0x00D8: 79, 0x00D9: 85, 0x00DA: 85,
    0x00DB: 85, 0x00DD: 89, 0x00E3: 97, 0x00F0: 100, 0x00F5: 111, 0x00F8: 111, 0x00FD: 121,
    0x0401: 69, 0x0451: 137,
}
# Drawn as nothing (fontloader.cpp "omitted"): bullet, currency sign, section sign, pilcrow.
OMITTED = (0x2022, 0x00A4, 0x00A7, 0x00B6)
# The signs a TrueType font is used for: printable ASCII but the eight codes Magic Cards.ttf draws as ornaments
# (5B skull, 5C curl, 5D tree, 5F disc, 7B swirl, 7C drop, 7D star) or as another mark (60: a straight tick where the
# original has a grave accent).
TRUETYPE_SIGNS = frozenset(chr(c) for c in range(0x20, 0x7F)) - frozenset('[\\]_`{|}')
EMPTY = {'width': 0, 'height': 0, 'left': 0, 'top': 0, 'advance': 0, 'mask': None}


def _index():
    """Unicode character -> slot (or None: drawn as nothing), written in OpenMW's order: slot by slot its own code
    page 437 character, then the substitutions drawn with it; the omitted signs last. A later entry wins."""
    by_slot = {}
    for code, slot in SUBSTITUTES.items():
        by_slot.setdefault(slot, []).append(code)
    index = {}
    for slot in range(256):
        index[ord(bytes([slot]).decode('cp437'))] = slot
        for code in by_slot.get(slot, ()):
            index[code] = slot
    for code in OMITTED:
        index[code] = None
    return index


_INDEX = _index()


def target(byte):
    """The bitmap font slot the original draws for game byte BYTE (0-255), or None when it draws nothing."""
    try:
        code = ord(bytes([byte]).decode('cp1252'))
    except UnicodeDecodeError:
        code = 0x20  # OpenMW's Windows-1252 table reads the five undefined bytes as a space
    return _INDEX.get(code, UNDERSCORE)


TARGETS = tuple(target(byte) for byte in range(256))


def control(byte):
    return byte < 0x20 or byte == 0x7F


def bitmap_glyphs(original):
    """The 256 glyphs of a font made from the bitmap font, slot b = what the original draws for byte b.
    ORIGINAL: the bitmap font's glyphs in its own slot order (prepare_ui.OriginalFont.bake)."""
    return [dict(EMPTY if TARGETS[b] is None else original[TARGETS[b]], code=b) for b in range(256)]


def ink_bottom(glyph):
    """The row under the glyph's lowest ink, from the line top; None without ink."""
    box = glyph['mask'].getbbox() if glyph.get('mask') is not None else None
    return None if not box else glyph['top'] + box[3]


BASELINE_LETTERS = 'acemnorsuvwxz'


def baseline_shift(truetype, original):
    """How far the bitmap glyphs move down to sit on the TrueType baseline: the median, over the lowercase letters
    without a descender, of where their ink ends in the two fonts (the capitals of the Magic Cards bitmap font hang
    one or two rows below its baseline, so H is no measure)."""
    moves = sorted(a - b for a, b in ((ink_bottom(truetype[ord(c)]), ink_bottom(original[ord(c)]))
                                      for c in BASELINE_LETTERS) if a is not None and b is not None)
    return moves[len(moves) // 2] if moves else 0


def pixels(glyph):
    """A glyph's ink as {(x, y): value}: x from the pen position, y from the line top."""
    mask = glyph.get('mask')
    if mask is None:
        return {}
    width = mask.width
    return {(glyph['left'] + i % width, glyph['top'] + i // width): v for i, v in enumerate(mask.getdata()) if v}


def base_letter(slot):
    """The plain ASCII letter of the accented letter in code page 437 slot SLOT, or None when it is not one."""
    parts = unicodedata.normalize('NFD', bytes([slot]).decode('cp437'))
    if len(parts) > 1 and parts[0].isascii() and parts[0].isalpha() and all(map(unicodedata.combining, parts[1:])):
        return parts[0]
    return None


def compose(slot, truetype, original):
    """The accented letter of bitmap slot SLOT as the TrueType font's plain letter with the original's accent, or None
    (not an accented letter, or a part has no ink, or it would reach above the line top: the original's glyph is
    used then). The accent is the ink of the original's accented letter above the top of the letter's body (the
    x-height for a small letter, the plain letter's top for a capital) or below the plain letter's lowest ink (a
    cedilla); it keeps its distance from that line and its place across the letter's middle. The TrueType i and j
    lose their dot under the accent."""
    base = base_letter(slot)
    if base is None:
        return None
    letter, plain, accented = pixels(truetype[ord(base)]), pixels(original[ord(base)]), pixels(original[slot])
    small = base.islower()
    x_t, x_o = pixels(truetype[ord('x')]), pixels(original[ord('x')])
    if not letter or not plain or not accented or (small and (not x_t or not x_o)):
        return None
    top_t = min(y for _, y in (x_t if small else letter))
    top_o = min(y for _, y in (x_o if small else plain))
    bottom_t, bottom_o = max(y for _, y in letter) + 1, max(y for _, y in plain) + 1
    above = {p: v for p, v in accented.items() if p[1] < top_o}
    below = {p: v for p, v in accented.items() if p[1] >= bottom_o}
    body_o = [p for p in accented if top_o <= p[1] < bottom_o]
    if not (above or below) or not body_o:
        return None
    out = {p: v for p, v in letter.items() if not (base in 'ij' and p[1] < top_t)}
    dx = round((min(x for x, _ in out) + max(x for x, _ in out)) / 2
               - (min(x for x, _ in body_o) + max(x for x, _ in body_o)) / 2)
    for marks, dy in ((above, top_t - top_o), (below, bottom_t - bottom_o)):
        for (x, y), v in marks.items():
            out[(x + dx, y + dy)] = max(out.get((x + dx, y + dy), 0), v)
    left, top = min(x for x, _ in out), min(y for _, y in out)
    width, height = max(x for x, _ in out) - left + 1, max(y for _, y in out) - top + 1
    if top < 0 or width > 32 or height > 32:
        return None
    from PIL import Image
    mask = Image.new('L', (width, height))
    for (x, y), v in out.items():
        mask.putpixel((x - left, y - top), v)
    return {'width': width, 'height': height, 'left': left, 'top': top,
            'advance': truetype[ord(base)]['advance'], 'mask': mask}


def truetype_glyphs(truetype, unusable, original=None):
    """The 256 glyphs of a font made from a TrueType font, with the original's glyph wherever the TrueType font does
    not draw the same sign. TRUETYPE: glyphs by byte as rasterized from the Windows-1252 character; UNUSABLE: the
    bytes whose TrueType glyph is the font's missing-glyph box or has no ink; ORIGINAL: the bitmap font's glyphs in
    its own slot order at the same size, or None when the data has no bitmap font.
    Returns (glyphs, sources): sources[b] is 'truetype', 'composed' (the TrueType letter with the original's accent,
    compose), 'original', 'nothing' (the original draws nothing) or 'missing' (the original's glyph is needed but
    there is no bitmap font)."""
    shift = baseline_shift(truetype, original) if original is not None else 0
    glyphs, sources = [], []
    for b in range(256):
        slot = TARGETS[b]
        base = base_letter(slot) if slot is not None and not control(b) else None
        composed = (compose(slot, truetype, original)
                    if original is not None and base is not None and ord(base) not in unusable else None)
        if control(b):
            glyph, source = truetype[b], 'truetype'
        elif slot is None:
            glyph, source = EMPTY, 'nothing'
        elif chr(slot) in TRUETYPE_SIGNS and (slot == 0x20 or slot not in unusable):
            glyph, source = truetype[slot], 'truetype'
        elif composed is not None:
            glyph, source = composed, 'composed'
        elif original is not None:
            glyph, source = dict(original[slot], top=original[slot]['top'] + shift), 'original'
        else:
            glyph, source = EMPTY, 'missing'
        glyphs.append(dict(glyph, code=b))
        sources.append(source)
    return glyphs, sources


def slot_hashes(awf):
    """Per slot of an AWF1 font: a hash of its metrics (width, height, left, top, advance) and its pixels."""
    if awf[:4] != b'AWF1' or len(awf) < 2056:
        raise ValueError('not an AWF1 font')
    out = []
    for c in range(256):
        offset, w, h, left, top, advance, _ = struct.unpack_from('<HBBbbBB', awf, 8 + c * 8)
        pixels = awf[2056 + offset:2056 + offset + (w * h + 3) // 4]
        out.append(hashlib.sha256(struct.pack('<BBbbB', w, h, left, top, advance) + pixels).hexdigest())
    return out


def changed_slots(before, after):
    """The slots whose metrics or pixels differ between two AWF1 fonts."""
    return [c for c, (x, y) in enumerate(zip(slot_hashes(before), slot_hashes(after))) if x != y]


def check_changed(before, after, expected):
    """Refuse unless exactly the EXPECTED slots differ between the fonts BEFORE and AFTER."""
    changed = changed_slots(before, after)
    if changed != sorted(expected):
        extra = sorted(set(changed) - set(expected))
        lacking = sorted(set(expected) - set(changed))
        raise ValueError('font slots changed: %d, expected %d; unexpected %s; unchanged %s'
                         % (len(changed), len(expected), ' '.join('%02X' % c for c in extra) or '-',
                            ' '.join('%02X' % c for c in lacking) or '-'))
    return changed
