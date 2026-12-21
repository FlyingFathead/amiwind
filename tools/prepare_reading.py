#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Private registration pages, dialogue and birthsign art from owned inputs."""
import argparse
from html.parser import HTMLParser
import io
import hashlib
import os
import tempfile
import json
from pathlib import Path, PurePosixPath
import re
import struct
import sys
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from mwad.audit import records, subrecords, string
from mwad.archives import layered_bsa
from mwad.npc import load_master,text
from mwad.paths import child_ci,resolve_data_files,ensure_external
from mwad.masters import master_path
from mwad import font_sources
from npc_geometry import Assets
from prepare_ui import pack_truetype, pack_font
from build_font_options import INK_MODES, add_font_options, resolve_font_options
import reading_font_aa


class BookText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag.lower() in ('p','br','div'):self.parts.append('\n')
    def handle_data(self,data):self.parts.append(data)
    def value(self):return re.sub(r'\n{3,}','\n\n',''.join(self.parts).replace('\r','')).strip()


# READING-PAPER-BACKGROUNDS-75: the reading screens' paper, from the original's art (OpenMW 0.53 openmw_journal.layout,
# openmw_book.layout and openmw_scroll.layout): the journal and a bound book on textures/tx_menubook.dds (the open book,
# two pages), the journal's index on the bookmark textures/tx_menubook_bookmark.dds over the right page, a scroll or
# note on textures/scroll.dds. Each is area-sampled to the 320 x 200 screen with its transparent edges over the dark
# back, then flattened toward a plain paper so small letters stay legible: PAPER_FLATTENING is the one strength, 1.0
# the default (a page 41 %, the bookmark 49 %, the scroll 56 % of the way to PLAIN_PAPER, faded in over 8 or 9 pixels
# from the page's edges), 0.0 the original art at full strength.
# THE READING PALETTE: the game palette holds no warm cream near the paper (its nearest are greys and the status-bar
# bank's salmons: under the interface's rule alone 72 % of the spread's page went to salmon entries, a mean distance of
# 19 from the wanted colour, measured on the v0.0.75-dev11 palette). The status-bar bank's entries that are not window
# inks (PAPER_BANK, 26 of 225-253; the bars are not drawn behind a reading screen) are given the paper's own colours,
# fitted once over the three views' pages and the word pictures (median cut), but for PAPER_FIXED's three (the
# journal's pressed link colour and its index's two reds, below). A reading screen shows the palette in use
# with those entries set from reading/paper-bank.txt (one 'INDEX R G B' line each) while it is open, as the journal
# shows its inks: the rest of the palette stays the one in use (an area's set, the sky overlay's entries), so the
# pages' few pixels outside the bank show what every other picture's do. Everything is quantized onto it with the
# interface's own rule (the engine's AW_UIColor): never a window ink (236, 240, 253), never a palette ramp's entry.
PAPER_FLATTENING = 1.0
PLAIN_PAPER = (232, 217, 179)
BOOK_BACK = (27, 23, 17)
PAPER_STRENGTH = {'book': 0.41, 'bookmark': 0.49, 'scroll': 0.56}
PAPER_SCREEN = (320, 200)
INDEX_PATCH = (165, 0, 142, 184)     # x, y, w, h of the index's bookmark over the right page
UI_WINDOW_INKS = (236, 240, 253)     # aw_ui.c ui_ink
PAPER_RAMPS = ('config/scene-palette-ramp.json', 'config/scene-palette-red-ramp.json')
PAPER_BANK = tuple(i for i in range(225, 254) if i not in UI_WINDOW_INKS)    # tools/ui_palette.py RESERVED
# Three bank entries are not paper. 252: the original's journal link colour while pressed (Morrowind.ini [FontColor]
# color_journal_link_pressed, 112,126,207). The game palette's nearest is 54 away, and 72 while the paper is shown (the
# interface's picks then skip the bank: a grey-blue), so it is shown exactly there (aw_ui.c AW_UIColor gives a bank
# entry that shows the colour asked exactly). 250 and 251: the journal index's reds (JOURNAL-INDEX-LETTERS-OVERLAP-75,
# layout 5 after the maintainer's mockup: the tab in use and a letter's page head 145,31,21, a box under the pointer or
# the keys' highlight 170,32,18; aw_worldui.c V5_TAB_RGB, V5_HOVER_RGB). The palette's reds are bank entries (249
# 150,53,43 and 250 134,57,29), so while the paper was shown both were drawn as the nearest other entry, a brown
# (96,67,36, 63 and 84 away; on the v0.0.75-dev11 palette, December 2026) beside the other tab's brown 92,53,30, and the
# hover and the tab in use did not show red. The paper is fitted to the other 23 entries: measured on the same palette,
# its mean / 95th percentile distance from the wanted page went 4.73 / 17.15 to 4.97 / 21.24 (spread), 6.06 / 16.31 to
# 6.37 / 18.47 (index), 2.94 / 8.72 to 3.08 / 9.17 (scroll); one fixed red alone cost the same.
PAPER_FIXED = {250: (145, 31, 21), 251: (170, 32, 18), 252: (112, 126, 207)}
PAPER_PAGES = {'spread': (4, 196, 6, 314), 'index': (0, 184, 165, 307), 'scroll': (16, 165, 15, 305)}   # y0 y1 x0 x1
# The original's word pictures (OpenMW 0.53 bookwindow.cpp, scrollwindow.cpp, journalwindow.cpp: each shown at its
# texture's own size in a 565 x 390 window): idle, over and pressed, stacked in one AWI1 per word, scaled to the
# screen; READING_BUTTON_KEY marks a pixel the picture leaves to the page (under half covered). The English Next has a
# 7-pixel strip of garbage on its right edge, cut as OpenMW cuts it.
BUTTON_WORDS = ('prev', 'next', 'close', 'take', 'journal', 'topics', 'quests', 'cancel', 'options', 'quests_active',
                'quests_all')
BUTTON_STATES = ('idle', 'over', 'pressed')
BUTTON_WINDOW = (565, 390)
BUTTON_TRIM = {'next': 57}
READING_BUTTON_KEY = 240


def ui_usable(palette):
    """The entries the interface may pick in PALETTE (768 bytes), as aw_ui.c AW_UIColor: not a window ink, not a ramp
    entry while the palette holds that ramp's colour there."""
    import numpy as np
    usable = np.ones(256, dtype=bool)
    usable[list(UI_WINDOW_INKS)] = False
    root = Path(__file__).resolve().parents[1]
    for name in PAPER_RAMPS:
        for entry in json.loads((root / name).read_text(encoding='utf-8'))['entries']:
            i = entry['index']
            if tuple(palette[i * 3:i * 3 + 3]) == tuple(entry['rgb']):
                usable[i] = False
    return usable


def nearest_ui(rgb, palette):
    """Each RGB of RGB (an H x W x 3 array) as the interface's nearest palette entry (the lowest of equals)."""
    import numpy as np
    pal = np.frombuffer(bytes(palette), dtype=np.uint8).reshape(256, 3).astype(np.int64)
    usable = ui_usable(palette)
    flat = rgb.reshape(-1, 3).astype(np.int64)
    colours, inverse = np.unique(flat, axis=0, return_inverse=True)
    best = np.empty(len(colours), dtype=np.int64)
    for start in range(0, len(colours), 2048):   # in blocks: a 2048 x 256 table at a time
        d = ((colours[start:start + 2048, None, :] - pal[None, :, :]) ** 2).sum(2)
        d[:, ~usable] = np.iinfo(np.int64).max
        best[start:start + 2048] = d.argmin(1)
    return best[inverse.reshape(-1)].reshape(rgb.shape[:2]).astype(np.uint8)


def _overlap(edges, size):
    """The weight of each source column (or row) in each output one, between EDGES (n + 1 increasing floats)."""
    import numpy as np
    weights = np.zeros((len(edges) - 1, size))
    for o in range(len(edges) - 1):
        a, b = edges[o], edges[o + 1]
        for s in range(max(0, int(a)), min(size, int(np.ceil(b)))):
            weights[o, s] = max(0.0, min(b, s + 1) - max(a, s))
    return weights


def _area_product(wy, values, wx):
    """WY . VALUES . WX transposed: the source cells VALUES summed into the output cells by the weights of each axis.

    SUITE-NUMPY-MODULE-CRASH-SIGSEGV-75: einsum, never "@": numpy hands "@" to OpenBLAS, whose double-precision matrix
    product (0.3.34, the kernel family tools/blas_kernel.py pins) crashes the process when more than about 300 source
    rows or columns are summed. A book page is 512 of them. einsum's own loops add the same numbers."""
    import numpy as np
    return np.einsum('tc,oc->to', np.einsum('ts,sc->tc', wy, values), wx)


def _round(values):
    import numpy as np
    return np.floor(values + 0.5)


def area_sample(rgba, xedges, yedges, back):
    """RGBA (H x W x 4, 0-255) area-sampled into the cells between XEDGES and YEDGES, its colour weighted by its
    alpha (a transparent pixel's hidden colour adds nothing) and the rest of each cell BACK (3, or one per cell)."""
    import numpy as np
    wx = _overlap(xedges, rgba.shape[1])
    wy = _overlap(yedges, rgba.shape[0])
    alpha = rgba[:, :, 3].astype(float) / 255
    covered = _area_product(wy, alpha, wx)
    area = np.outer(np.diff(yedges), np.diff(xedges))
    out = np.empty(covered.shape + (3,))
    back = np.broadcast_to(np.asarray(back, dtype=float), covered.shape + (3,))
    for c in range(3):
        out[:, :, c] = (_area_product(wy, alpha * rgba[:, :, c], wx) + back[:, :, c] * (area - covered)) / area
    return _round(out)


def _smooth(t):
    import numpy as np
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def _mix(colour, toward, amount):
    import numpy as np
    return _round(colour + (np.asarray(toward, dtype=float) - colour) * amount[:, :, None])


def _stretch(t, src, dst):
    import numpy as np
    return np.interp(t, src, dst)


def compose_paper(kind, book=None, mark=None, scroll=None, flattening=None):
    """The 320 x 200 RGB screen (a float array) of KIND: 'spread' (the open book: the journal and a bound book),
    'index' (the spread with the bookmark over the right page) or 'scroll'; FLATTENING the strength (PAPER_FLATTENING
    when None)."""
    import numpy as np
    weight = PAPER_FLATTENING if flattening is None else flattening
    w, h = PAPER_SCREEN
    x = np.arange(w, dtype=float)[None, :].repeat(h, 0)
    y = np.arange(h, dtype=float)[:, None].repeat(w, 1)
    if kind in ('spread', 'index'):
        c = area_sample(book, 50 + np.arange(w + 1) * 412 / w, np.arange(h + 1) * 256 / h, BOOK_BACK)
        d = np.minimum.reduce([x - 6, 312 - x, np.abs(x - 159.5) - 2, y - 3, 196 - y])
        c = _mix(c, PLAIN_PAPER, PAPER_STRENGTH['book'] * weight * _smooth(d / 8))
        if kind == 'index':
            px, py, pw, ph = INDEX_PATCH
            under = c[py:py + ph, px:px + pw]
            t = area_sample(mark, np.arange(pw + 1) * 164 / pw, np.arange(ph + 1) * 256 / ph, under)
            xx, yy = x[py:py + ph, px:px + pw], y[py:py + ph, px:px + pw]
            fade = np.minimum.reduce([xx - 168, 304 - xx, yy - 1, 174 - yy - np.abs(xx - 236) * 0.55])
            c[py:py + ph, px:px + pw] = _mix(t, PLAIN_PAPER, PAPER_STRENGTH['bookmark'] * weight * _smooth(fade / 9))
        return c
    if kind == 'scroll':
        c = np.empty((h, w, 3))
        c[:, :] = BOOK_BACK
        rows = 169
        xe = _stretch(np.arange(w + 1, dtype=float), [0, 19, 301, 320], [0, 15, 244, 256])
        ye = _stretch(np.arange(rows + 1, dtype=float), [0, 22, 158, 169], [0, 55, 226, 256])
        s = area_sample(scroll, xe, ye, BOOK_BACK)
        d = np.minimum.reduce([x[:rows] - 15, 305 - x[:rows], y[:rows] - 16, 164 - y[:rows]])
        c[:rows] = _mix(s, PLAIN_PAPER, PAPER_STRENGTH['scroll'] * weight * _smooth(d / 8))
        return c
    raise ValueError('Unknown reading paper ' + kind)


def awi(indices):
    """AWI1: 'AWI1', width, height (16-bit little-endian), then the rows of palette indices."""
    h, w = indices.shape
    return b'AWI1' + struct.pack('<HH', w, h) + indices.astype('uint8').tobytes()


def _texture(assets, path):
    import numpy as np
    return np.asarray(Image.open(io.BytesIO(assets.read(path))).convert('RGBA'), dtype=float)


def word_picture(states, trim=None):
    """STATES (idle, over, pressed: H x W x 4 arrays) cut to the union of their painted boxes (and to TRIM columns),
    scaled to the screen (BUTTON_WINDOW onto PAPER_SCREEN) by area: (colour, coverage) per state, colour the covered
    part's own colour (a transparent pixel's hidden colour adds nothing), coverage 0..1."""
    import numpy as np
    if trim:
        states = [s[:, :trim] for s in states]
    painted = np.zeros(states[0].shape[:2], dtype=bool)
    for s in states:
        painted |= s[:, :, 3] > 0
    ys, xs = np.nonzero(painted)
    if not len(xs):
        raise ValueError('Word picture has no painted pixel')
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    w = max(1, int(_round((x1 - x0) * PAPER_SCREEN[0] / BUTTON_WINDOW[0])))
    h = max(1, int(_round((y1 - y0) * PAPER_SCREEN[1] / BUTTON_WINDOW[1])))
    out = []
    for s in states:
        s = s[y0:y1, x0:x1]
        wx = _overlap(np.linspace(0, s.shape[1], w + 1), s.shape[1])
        wy = _overlap(np.linspace(0, s.shape[0], h + 1), s.shape[0])
        alpha = s[:, :, 3] / 255
        covered = _area_product(wy, alpha, wx)
        area = np.outer(wy.sum(1), wx.sum(1))
        colour = np.zeros((h, w, 3))
        for c in range(3):
            colour[:, :, c] = _area_product(wy, alpha * s[:, :, c], wx) / np.maximum(covered, 1e-9)
        out.append((colour, covered / area))
    return out


def button_rgb(picture, tone):
    """A word picture's states (word_picture) over the page tone TONE: (rgb, opaque) stacked idle, over, pressed; a
    pixel at least half covered is opaque, its colour mixed with TONE by its coverage."""
    import numpy as np
    rgb = np.concatenate([_round(c * a[:, :, None] + np.asarray(tone, dtype=float) * (1 - a[:, :, None]))
                          for c, a in picture])
    opaque = np.concatenate([a >= 0.5 for _, a in picture])
    return rgb, opaque


def read_bank(text, palette):
    """PALETTE (768 bytes) with the 'INDEX R G B' lines of TEXT (reading/paper-bank.txt) written in: the palette a
    reading screen shows."""
    out = bytearray(palette)
    for line in text.splitlines():
        i, r, g, b = (int(v) for v in line.split())
        if i not in PAPER_BANK or not all(0 <= v <= 255 for v in (r, g, b)):
            raise ValueError('reading/paper-bank.txt: not a reading bank line: ' + line)
        out[i * 3:i * 3 + 3] = bytes((r, g, b))
    return bytes(out)


def fit_bank(samples, palette):
    """The reading palette: PALETTE (768 bytes) with PAPER_BANK's entries other than PAPER_FIXED's given the colours
    fitted to SAMPLES (N x 3, 0-255), and PAPER_FIXED's their own."""
    free = [i for i in PAPER_BANK if i not in PAPER_FIXED]
    fitted = Image.fromarray(samples.reshape(1, -1, 3).astype('uint8'), 'RGB').quantize(
        colors=len(free), method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).getpalette()
    out = bytearray(palette)
    for n, i in enumerate(free):
        rgb = fitted[n * 3:n * 3 + 3] if n * 3 + 3 <= len(fitted) else fitted[:3]
        out[i * 3:i * 3 + 3] = bytes(rgb)
    for i, rgb in PAPER_FIXED.items():
        out[i * 3:i * 3 + 3] = bytes(rgb)
    return bytes(out)


def paper_numbers(rgb, indices, palette, area):
    """The distance wanted -> shown over AREA (y0, y1, x0, x1) of a view: mean, 95th percentile, and the share of its
    pixels on PAPER_BANK."""
    import numpy as np
    y0, y1, x0, x1 = area
    pal = np.frombuffer(bytes(palette), dtype=np.uint8).reshape(256, 3).astype(float)
    q = indices[y0:y1, x0:x1]
    d = np.sqrt(((pal[q] - rgb[y0:y1, x0:x1]) ** 2).sum(2))
    return {'mean': round(float(d.mean()), 1), 'p95': round(float(np.percentile(d, 95)), 1),
            'on_bank': round(float(np.isin(q, PAPER_BANK).mean()), 3)}


def prepare_paper_backgrounds(assets, palette, dest, flattening=None):
    """Write the reading screens' art from the data set's: reading/paper-bank.txt (PAPER_BANK's fitted colours, one
    'INDEX R G B' line each), reading/spread.awi (320 x 200), reading/index.awi (the bookmark patch, INDEX_PATCH's
    142 x 184, drawn at x 165, y 0 over the spread), reading/scroll.awi (320 x 200) and reading/btn_WORD.awi (each word
    picture's idle, over and pressed stacked; READING_BUTTON_KEY where the page shows); returns their report."""
    import numpy as np
    book = _texture(assets, 'textures/tx_menubook.dds')
    mark = _texture(assets, 'textures/tx_menubook_bookmark.dds')
    scroll = _texture(assets, 'textures/scroll.dds')
    views = {k: compose_paper(k, book=book, mark=mark, scroll=scroll, flattening=flattening)
             for k in ('spread', 'index', 'scroll')}
    y0, y1, x0, x1 = PAPER_PAGES['spread']
    tone = views['spread'][y0:y1, x0:x1].reshape(-1, 3).mean(0)
    buttons = {}
    for word in BUTTON_WORDS:
        try:
            states = [_texture(assets, 'textures/tx_menubook_%s_%s.dds' % (word, s)) for s in BUTTON_STATES]
        except (KeyError, OSError):
            continue    # the engine draws that word as text
        buttons[word] = button_rgb(word_picture(states, BUTTON_TRIM.get(word)), tone)
    samples = [views[k][a:b, c:d].reshape(-1, 3) for k, (a, b, c, d) in PAPER_PAGES.items()]
    samples += [rgb[opaque] for rgb, opaque in buttons.values()]
    shown = fit_bank(np.clip(np.concatenate(samples), 0, 255), palette)
    report = {'flattening': PAPER_FLATTENING if flattening is None else flattening, 'files': {}, 'pages': {}}
    files = {'paper-bank.txt': ''.join('%d %d %d %d\n' % (i, *shown[i * 3:i * 3 + 3]) for i in PAPER_BANK).encode()}
    px, py, pw, ph = INDEX_PATCH
    for kind, rgb in views.items():
        indices = nearest_ui(rgb, shown)
        report['pages'][kind] = paper_numbers(rgb, indices, shown, PAPER_PAGES[kind])
        files[kind + '.awi'] = awi(indices[py:py + ph, px:px + pw] if kind == 'index' else indices)
    for word, (rgb, opaque) in buttons.items():
        indices = nearest_ui(rgb, shown)
        indices[~opaque] = READING_BUTTON_KEY
        files['btn_%s.awi' % word] = awi(indices)
    for name, payload in files.items():
        _write_generated(dest / name, payload)
        entry = {'bytes': len(payload)}
        if name.endswith('.awi'):
            entry['size'] = list(struct.unpack('<HH', payload[4:8]))
        report['files']['reading/' + name] = entry
    report['buttons_missing'] = [w for w in BUTTON_WORDS if w not in buttons]
    return report


def _write_generated(path, payload):
    """Replace one generated output only after its complete bytes are written."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".paper-font-", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(payload)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def prepare_paper_font(data_files, scene, bitmap_paper_ink="filled"):
    """Keep the preferred TTF, or bake the approved paper-only bitmap candidate.

    The normal book12/magic12 assets remain the small-UI font sources. The
    optional paper12 asset is selected only inside the native paper renderer.
    Font option 2 of the reading screens, gfx/reading12.awp, is made from the
    reading font chosen here (tools/reading_font_aa.py).
    """
    if bitmap_paper_ink not in INK_MODES:
        raise ValueError("Bitmap paper ink must be filled or original")
    data_files = resolve_data_files(data_files)
    scene = ensure_external(Path(scene), "reading conversion")
    gfx = scene / "id1/gfx"
    gfx.mkdir(parents=True, exist_ok=True)
    fonts = font_sources.discover(data_files)
    magic = fonts["magic"]
    payload = None
    ttf_error = None
    if magic["ttf_path"] is not None:
        try:
            payload = pack_truetype(magic["ttf_path"], 12, magic["bitmap_path"] if magic["bitmap_ready"] else None)
        except (OSError, ValueError) as exc:
            ttf_error = str(exc)
            print(f"[warning] Preferred paper TTF could not be converted safely: {ttf_error}", flush=True)
    if payload is not None:
        source = magic["ttf_path"]
        mode = "ttf"
        treatment = "not applied (TTF)"
        asset = "gfx/book12.awf"
        output = gfx / "book12.awf"
        legacy = payload
        stale = [gfx / "paper12.awf"]
    elif magic["bitmap_ready"]:
        source = magic["bitmap_path"]
        mode = "bitmap-fallback" if ttf_error else "bitmap"
        treatment = bitmap_paper_ink
        legacy = pack_font(source, 12)
        payload = pack_font(source, 12, paper_ink="filled") if treatment == "filled" else legacy
        # The correction changes coverage only: preserve all 256 metrics and size.
        if payload[:2056] != legacy[:2056] or len(payload) != len(legacy):
            raise ValueError("Paper correction changed font metrics or payload size")
        asset = "gfx/paper12.awf" if treatment == "filled" else "gfx/magic12.awf"
        output = gfx / "paper12.awf" if treatment == "filled" else None
        # A rerun must not retain a TTF or filled asset from the previous choice.
        stale = [gfx / "book12.awf"]
        if output is None:
            stale.append(gfx / "paper12.awf")
        for warning in font_sources.fallback_warnings(fonts):
            print("[warning] " + warning, flush=True)
    else:
        reason = f" TTF conversion error: {ttf_error}." if ttf_error else ""
        raise ValueError(
            "No usable Magic Cards paper font: provide BookArt/Magic Cards.ttf "
            "or the complete Fonts/Magic_Cards_Regular.fnt + TEX pair." + reason)
    report = {
        "format": "AmiWind paper font conversion 1",
        "source_mode": mode,
        "source": source.relative_to(data_files).as_posix(),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "atlas_sha256": (hashlib.sha256(magic["atlas_path"].read_bytes()).hexdigest()
                         if mode != "ttf" else None),
        "requested_bitmap_paper_ink": bitmap_paper_ink,
        "effective_paper_ink": treatment,
        "runtime_asset": asset,
        "generated_asset": asset if output is not None else None,
        "expected_awf_sha256": hashlib.sha256(payload).hexdigest(),
        "ordinary_awf_sha256": hashlib.sha256(legacy).hexdigest(),
        "awf_bytes": len(payload),
        "size_px": 12,
        "ttf_error": ttf_error,
        "dialogue_and_menu_assets_changed": False,
    }
    # READING-FONT-STYLE-2-AA-75: font option 2 of books, scrolls, notes and the journal (the default in the game),
    # made from exactly the font above (option 1) and its inputs, every advance the same. Not made (an input the
    # converter refuses): a warning, no file, and the game draws option 1.
    try:
        if mode == "ttf":
            option2, option2_report = reading_font_aa.build(
                payload, magic["ttf_path"], magic["bitmap_path"] if magic["bitmap_ready"] else None)
        else:
            option2, option2_report = reading_font_aa.build(payload, None, source, treatment)
    except (OSError, ValueError) as exc:
        option2, option2_report = None, {"asset": None, "error": str(exc)}
        print(f"[warning] Reading font option 2 not made ({exc}); books and the journal draw option 1.", flush=True)
    report["option2"] = option2_report
    # READING-FONT-SIZES-75: the few letters drawn larger (reading_font_aa.READING_SETS: the capitals A to Z at 15, the
    # journal index's words at 13 and 14), each size's option 2 made the same way from option 1 at that size (made here
    # in memory, never written), only its letters kept, one small file a size. Only beside a made reading12.awp; a size
    # not made: the engine draws those letters and words at 12. A file of a size no longer made is removed.
    letters, report["letters"] = {}, {}
    for size, wanted in sorted(reading_font_aa.READING_SETS.items()):
        if option2 is None:
            report["letters"][str(size)] = {"asset": None, "error": "option 2 at 12 not made"}
            continue
        try:
            if mode == "ttf":
                bitmap = magic["bitmap_path"] if magic["bitmap_ready"] else None
                at_size, _ = reading_font_aa.build(pack_truetype(magic["ttf_path"], size, bitmap, any_size=True),
                                                   magic["ttf_path"], bitmap, size=size)
            else:
                at_size, _ = reading_font_aa.build(pack_font(source, size, paper_ink=treatment), None, source,
                                                   treatment, size=size)
            letters[size] = reading_font_aa.pack_letters(at_size, wanted)
            report["letters"][str(size)] = {"asset": reading_font_aa.LETTERS_ASSET % size, "letters": wanted,
                                            "bytes": len(letters[size]),
                                            "sha256": hashlib.sha256(letters[size]).hexdigest()}
        except (OSError, ValueError) as exc:
            report["letters"][str(size)] = {"asset": None, "error": str(exc)}
            print(f"[warning] Reading letters at {size} not made ({exc}); they are drawn at 12.", flush=True)
    for size, payload_at in letters.items():
        _write_generated(scene / "id1" / (reading_font_aa.LETTERS_ASSET % size), payload_at)
    stale.extend(old for old in gfx.glob("reading-letters*.awr")
                 if old.name not in {(reading_font_aa.LETTERS_ASSET % size).split("/")[-1] for size in letters})
    if output is not None:
        _write_generated(output, payload)
    if option2 is not None:
        _write_generated(gfx / "reading12.awp", option2)
    else:
        stale.append(gfx / "reading12.awp")
    for old in stale:
        old.unlink(missing_ok=True)
    _write_generated(gfx / "paper-font-conversion.json",
                     (json.dumps(report, indent=2) + "\n").encode("utf-8"))
    print(f"[font] Paper source: {report['source']} ({mode})", flush=True)
    print(f"[font] Bitmap paper ink: {treatment}; reading uses {asset}", flush=True)
    if option2 is not None:
        print(f"[font] Reading font option 2 (the default): gfx/reading12.awp, {len(option2)} bytes, "
              f"{option2_report['levels']} levels, every advance as {asset}", flush=True)
    for size, payload_at in sorted(letters.items()):
        print(f"[font] Reading letters at {size} ({reading_font_aa.READING_SETS[size]}): "
              f"{reading_font_aa.LETTERS_ASSET % size}, {len(payload_at)} bytes", flush=True)
    if output is None:
        print("[font] Original paper treatment: magic12.awf is supplied by the UI conversion stage.", flush=True)
    print("[font] Dialogue/menu font coverage unchanged.", flush=True)
    return report


def prepare(data_files,scene,bitmap_paper_ink="filled"):
    data_files=resolve_data_files(data_files);scene=ensure_external(scene,'reading conversion')
    from mwad.paths import unshare_tree
    unshare_tree(scene)  # in place: BUILD-POOL-READONLY-SCENE-WRITE-35
    font_report=prepare_paper_font(data_files,scene,bitmap_paper_ink)
    master=master_path(data_files);assets=Assets(data_files,layered_bsa(data_files))
    dest=scene/'id1/reading';dest.mkdir(exist_ok=True)
    palette=(scene/'id1/gfx/palette.lmp').read_bytes();pal=Image.new('P',(1,1));pal.putpalette(palette)
    def art(path,out,size):
        raw=assets.read(path);im=Image.open(io.BytesIO(raw)).convert('RGB').resize(size,Image.Resampling.BOX)
        (dest/out).write_bytes(b'AWI1'+struct.pack('<HH',*size)+im.quantize(palette=pal,dither=Image.Dither.NONE).tobytes())
    def page(out,title,source):
        parser=BookText();parser.feed(source)
        raw=(title+'\n'+parser.value()).encode('cp1252')+b'\0'
        if len(raw)>8192:raise ValueError('Reading page exceeds bounded text budget')
        (dest/(out+'.txt')).write_bytes(raw)
    signs=[]
    for tag,flags,raw in records(master.read_bytes()):
        if tag not in ('BSGN','BOOK'):continue
        f=dict(subrecords(raw));identifier=string(f['NAME']).casefold()
        if tag=='BSGN':signs.append((identifier,f))
        elif identifier in ('chargen statssheet','bk_a1_1_directionscaiuscosades'):
            page('papers' if identifier=='chargen statssheet' else 'directions',string(f['FNAM']),string(f['TEXT']))
    kinds,_,topics=load_master(master)
    for i,(identifier,f) in enumerate(sorted(signs)):
        path='textures/'+str(PurePosixPath(string(f['TNAM']).replace('\\','/')).with_suffix('.dds'))
        art(path,f'birth{i:02d}.awi',(96,112))
        page(f'birth{i:02d}',string(f['FNAM']),string(f.get('DESC',b'')))
    paper_report=prepare_paper_backgrounds(assets,palette,dest)
    for topic,stem in [('greeting 1','captain_greeting'),('duties','captain_duties')]:
        candidates=[f for f in topics[topic] if text(f,'ONAM').casefold()=='chargen captain' and
                    ('removeitem' if topic=='greeting 1' else 'additem') in text(f,'BNAM').casefold()]
        if len(candidates)!=1:raise ValueError('Ambiguous captain dialogue branch: '+topic)
        page(stem,'Sellus Gravius',text(candidates[0],'NAME').replace('%name',text(kinds['NPC_']['chargen captain'],'FNAM')))
    return {'birthsign_images':len(signs),
            'book_font':font_report['runtime_asset'], 'paper_font':font_report, 'paper':paper_report}



if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data-files',type=Path,required=True);p.add_argument('--scene',type=Path,required=True)
    add_font_options(p)
    a=p.parse_args()
    try:
        options=resolve_font_options(a)
        print(json.dumps(prepare(a.data_files,a.scene,options["bitmap_paper_ink"]),indent=2))
    except (OSError, ValueError) as exc:
        p.exit(1, f"Error: {exc}\n")
