#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The clean-room scene palette (PALETTE-CLEAN-ROOM-OPTION-76, docs/PALETTE_PER_AREA.md "Two choices of scene
palette"): the scene's 256 colours made by a formula of the project's own, reading no colour from the game, the
second choice beside the default palette sampled from the player's own game files (tools/prepare_quake.py).

    python3 tools/clean_room_palette.py write OUT        the 768 bytes (an RGB .lmp) to OUT
    python3 tools/clean_room_palette.py show             every entry: index, RGB, the ramp it comes from
    python3 tools/clean_room_palette.py scene ARGS...    the scene stage with this palette (the arguments of
                                                         tools/prepare_quake.py without --palette); the builder runs
                                                         it for --scene-palette clean-room

THE LAYOUT is the one the builder and the engine read; it is the default palette's, entry for entry:
  0..223    the scene's colours. Among them the 32 ramp entries the image step requires at their own indices with
            their own values: the ice ramp (config/scene-palette-ramp.json) and the dark red ramp
            (config/scene-palette-red-ramp.json), read from those files and kept as they are (tools/palette_sets.py
            refuses a set palette that lacks one; engine/aga/src/aw_ui.c keeps the same 32 entries out of its
            interface picks). The other 192 entries come from the ramps of RAMPS below.
  224..253  the fog grey 102 119 136, thirty times (prepare_quake.scene_palette; the image step writes its
            interface bank over 225..253 and refuses a scene palette whose 225..253 differ from 224,
            tools/ui_palette.py).
  254       the cream 238 221 170 the console font is drawn with.
  255       black, the transparent index of sprites and skins.
The engine has no fullbright range (engine/aga/src/vid_amiga.c sets vid.fullbright to 256), so no entry is set
aside for it. The light table (colormap.lmp) and the fog table are made from this palette by the scene stage exactly
as from the default one (prepare_quake.colormap_bytes, the fog rows toward entry 224).

THE FORMULA: each ramp is one kind of surface (stone, earth, wood, plant green, skin, metal, water, sky, lava and
fire, cloth colours): a hue in degrees, a saturation in thousandths and a value 0..255 at its dark end and at its
light end, and a number of steps. Step k of n lies on the straight line between the two ends (each of the three
numbers rounded half up), and is turned into red, green and blue by the integer form of the usual
hue-saturation-value rule (hsv_rgb). The ramps fill the free entries of 0..223 in the order of RAMPS, each from its
dark end to its light end, so entry 0 is the darkest grey. The hues, saturations and values are chosen by the
project from how such surfaces look in general; none was read, sampled or fitted from the game's files. Whole
numbers only and no package beyond the standard library: the same 768 bytes on every machine and every Python
(tests/test_clean_room_palette.py pins their SHA-256).

Kept free of numpy and PIL (the scene stage's own imports come in only with the "scene" command)."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
RAMP_FILES = (ROOT / 'config' / 'scene-palette-ramp.json', ROOT / 'config' / 'scene-palette-red-ramp.json')
SCENE_ENTRIES = 224                 # 0..223: the scene's colours (prepare_quake.scene_palette: 672 sampled bytes)
FOG_GREY = (102, 119, 136)          # 224..253 (prepare_quake.scene_palette)
FOG_COPIES = 30
CREAM = (238, 221, 170)             # 254: the console font's ink
BLACK = (0, 0, 0)                   # 255: transparent in sprites and skins
PALETTE_BYTES = 768
NAME = 'clean-room'

# (name, steps, dark end (hue, saturation, value), light end (hue, saturation, value)); hue in degrees (a hue past
# 359 wraps round), saturation in thousandths, value 0..255. 192 steps in all: the free entries of 0..223.
RAMPS = (
    ('neutral grey, dark', 6, (0, 0, 4), (0, 0, 80)),
    ('neutral grey, light', 6, (0, 0, 156), (0, 0, 252)),
    ('stone, warm grey', 16, (36, 150, 30), (44, 110, 236)),
    ('earth', 16, (24, 540, 24), (32, 400, 204)),
    ('sand and ash', 12, (38, 380, 64), (46, 250, 242)),
    ('wood', 16, (22, 660, 30), (30, 520, 218)),
    ('plant green', 16, (100, 640, 20), (90, 480, 214)),
    ('moss and olive', 14, (64, 480, 26), (72, 380, 200)),
    ('skin', 10, (12, 450, 70), (24, 330, 246)),
    ('metal, gold and bronze', 10, (36, 750, 44), (46, 600, 248)),
    ('water', 10, (196, 560, 24), (182, 380, 210)),
    ('sky', 10, (222, 600, 60), (204, 380, 250)),
    ('lava and fire', 12, (2, 960, 120), (52, 420, 255)),
    ('red', 8, (356, 700, 90), (362, 620, 236)),
    ('purple', 10, (272, 520, 36), (282, 380, 226)),
    ('blue', 8, (232, 760, 50), (224, 620, 252)),
    ('bright green', 5, (126, 720, 60), (118, 560, 244)),
    ('rose', 4, (340, 460, 90), (334, 340, 246)),
    ('orange', 3, (26, 820, 120), (30, 760, 252)),
)


def rdiv(a, b):
    """a / b rounded half up, for a >= 0 and b > 0: whole numbers only."""
    return (2 * a + b) // (2 * b)


def hsv_rgb(hue, saturation, value):
    """(r, g, b) of a hue in degrees, a saturation in thousandths (0..1000) and a value 0..255; whole numbers."""
    if not (0 <= saturation <= 1000 and 0 <= value <= 255 and hue >= 0):
        raise ValueError('hue >= 0, saturation 0..1000, value 0..255: %r' % ((hue, saturation, value),))
    sector, rest = divmod(hue % 360, 60)
    p = rdiv(value * (1000 - saturation), 1000)
    q = rdiv(value * (60000 - saturation * rest), 60000)
    t = rdiv(value * (60000 - saturation * (60 - rest)), 60000)
    return ((value, t, p), (q, value, p), (p, value, t), (p, q, value), (t, p, value), (value, p, q))[sector]


def ramp_steps(steps, dark, light):
    """The ramp's (hue, saturation, value) from its dark end to its light end, STEPS of them."""
    if steps < 2:
        raise ValueError('a ramp has at least two steps')
    last = steps - 1
    return [tuple(rdiv(d * (last - k) + l * k, last) for d, l in zip(dark, light)) for k in range(steps)]


def ramp_entries(paths=RAMP_FILES):
    """{index: (r, g, b)} of the ramp files, checked as tools/prepare_quake.py palette_ramp checks them: 16 distinct
    entries of 1..223 with an RGB triple each, no entry in two files."""
    out = {}
    for path in paths:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
        if data.get('schema') != 1 or not isinstance(data.get('entries'), list) or not data['entries']:
            raise ValueError('%s: a ramp file of schema 1 with its entries' % Path(path).name)
        for row in data['entries']:
            index, rgb = row.get('index'), row.get('rgb')
            if type(index) is not int or not 1 <= index < SCENE_ENTRIES or index in out:
                raise ValueError('%s: the entries are distinct indices 1..223 (%r)' % (Path(path).name, index))
            if not isinstance(rgb, list) or len(rgb) != 3 or any(type(v) is not int or not 0 <= v <= 255 for v in rgb):
                raise ValueError('%s: entry %d needs an RGB triple' % (Path(path).name, index))
            out[index] = tuple(rgb)
    return out


def ramp_colours(ramps=RAMPS):
    """[((r, g, b), ramp name)] of the formula's ramps, in the order they fill the free entries."""
    return [(hsv_rgb(*step), name) for name, steps, dark, light in ramps for step in ramp_steps(steps, dark, light)]


def layout(made, paths=RAMP_FILES):
    """[(index, (r, g, b), what)] of all 256 entries, in index order: MADE [((r, g, b), what)] in the free entries of
    0..223 in their order, the ramp files' entries at their own indices, then the fog grey, the cream and black."""
    kept = ramp_entries(paths)
    free = [i for i in range(SCENE_ENTRIES) if i not in kept]
    if len(made) != len(free):
        raise ValueError('%d colours for %d free entries' % (len(made), len(free)))
    out = [None] * 256
    for index, rgb in kept.items():
        out[index] = (index, rgb, 'ramp kept from the ramp files')
    for index, (rgb, name) in zip(free, made):
        out[index] = (index, rgb, name)
    for index in range(SCENE_ENTRIES, SCENE_ENTRIES + FOG_COPIES):
        out[index] = (index, FOG_GREY, 'fog grey')
    out[254] = (254, CREAM, 'font cream')
    out[255] = (255, BLACK, 'black (transparent in sprites and skins)')
    return out


def entries(paths=RAMP_FILES):
    """[(index, (r, g, b), what)] of the clean-room palette's 256 entries, in index order."""
    return layout(ramp_colours(), paths)


def to_bytes(rows):
    """The 768 bytes of [(index, (r, g, b), what)] in index order."""
    raw = bytes(v for _, rgb, _ in rows for v in rgb)
    if len(raw) != PALETTE_BYTES:
        raise ValueError('the palette is %d bytes, not %d' % (len(raw), PALETTE_BYTES))
    return raw


def palette(paths=RAMP_FILES):
    """The 768 bytes of the clean-room palette."""
    return to_bytes(entries(paths))


def scene(argv):
    """The scene stage with the clean-room palette: tools/prepare_quake.py prepare() given this palette whole (its
    --palette route; the scene writes it as gfx/palette.lmp and makes the light and fog tables from it), handed over
    as a file in a scratch folder of its own (tools/build_scratch.py: the run's scratch in a build, never the system
    temp) that is gone again afterwards. The scene report's palette_source names the formula beside the palette's
    SHA-256."""
    started = time.perf_counter()
    raw = palette()
    made = time.perf_counter() - started
    sys.path.insert(0, str(ROOT / 'tools'))
    from build_jobs import add_jobs
    from build_scratch import scratch_dir
    import prepare_quake
    p = argparse.ArgumentParser(prog='clean_room_palette.py scene',
                                description='the scene stage (tools/prepare_quake.py) with the clean-room palette')
    p.add_argument('--workspace', type=Path, required=True)
    p.add_argument('--scene', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--fallback-font', type=Path, help='Explicit DejaVuSansMono.ttf path for generated console graphics')
    add_jobs(p)
    a = p.parse_args(argv)
    print('Scene palette: %s formula, %d bytes, SHA-256 %s, made in %.1f ms'
          % (NAME, len(raw), hashlib.sha256(raw).hexdigest(), made * 1000), flush=True)
    with scratch_dir('clean-room-palette-', near=a.out.parent, keep_on_failure=False) as folder:
        given = folder / 'palette.lmp'                 # the scene report keeps its SHA-256, never this path
        given.write_bytes(raw)
        report = prepare_quake.prepare(a.workspace, a.scene, a.out, a.jobs, a.fallback_font, given)
    report['palette_source']['formula'] = '%s (tools/clean_room_palette.py)' % NAME
    (a.out / 'scene-report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')
    return report


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ['scene']:
        scene(argv[1:])
        return 0
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('write', help='write the 768 bytes to OUT').add_argument('out', type=Path)
    sub.add_parser('show', help='every entry: index, RGB and the ramp it comes from')
    a = p.parse_args(argv)
    if a.command == 'write':
        raw = palette()
        a.out.write_bytes(raw)
        print('%s: %d bytes, SHA-256 %s' % (a.out, len(raw), hashlib.sha256(raw).hexdigest()))
    else:
        for index, rgb, what in entries():
            print('%3d  %3d %3d %3d  %s' % (index, rgb[0], rgb[1], rgb[2], what))
    return 0


if __name__ == '__main__':
    sys.exit(main())
