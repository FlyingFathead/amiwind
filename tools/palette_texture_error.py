#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""How far the clean-room scene palette moves the game's texture colours, against the default palette
(PALETTE-CLEAN-ROOM-OPTION-76, docs/PALETTE_PER_AREA.md "Two choices of scene palette").

Every texture of the game's archives (textures/*.dds, .tga, .bmp of Morrowind.bsa and the selected masters' archives,
a later archive winning as in the game) is remapped onto each palette the way the scene stage remaps a picture
(tools/prepare_quake.py: Pillow's quantize onto the whole 256-entry palette, no dithering), and every remapped texel
is compared with its source colour by the CIE 1976 colour difference (dE*ab: sRGB with the D65 white to CIE Lab, the
distance there; about 2.3 is the smallest difference most eyes see side by side). Texels with an alpha under 128 are
left out (the builder draws them as holes).

    python3 tools/palette_texture_error.py --data-files DIR --default-palette FILE [--masters M,...]
        [--size N] [--stride S] [--limit N] [--jobs N] [--out FILE.json]

  --default-palette  the default build's scene palette, 768 bytes: the scene stage's
                     RUN/alias-scene/id1/gfx/palette.lmp, or an image's gfx/palette.lmp (its interface bank
                     225..253 is set back to the fog grey copies of entry 224 first, as the scene stage remaps)
  --size N           remap each texture at most N texels a side (the builder's BOX resampling, tools/resample.py;
                     the scene's own copies are small), 0 (the default): as stored
  --stride S         every S-th texel of each texture (1, the default: all)
  --limit N          the first N textures by name only (a quick look)

Three palettes are measured: "default" (the given file), "clean-room" (tools/clean_room_palette.py) and "cube"
(a plain colour cube in the same layout: 6 x 6 x 5 levels of red, green and blue and 12 greys in the 192 free
entries; the generic way to make a palette without reading any picture, as a yardstick for the formula's ramps).
The remap's seconds per palette are summed over the textures (each texture's Pillow quantize, timed in its worker).

Prints numbers and the textures' file names only, never a picture or a colour value; writes the same as JSON to
--out. Run it where the game files are (the build's container), never on files copied out of it."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from build_jobs import add_jobs, resolve_jobs  # noqa: E402
import clean_room_palette  # noqa: E402

SUFFIXES = ('.dds', '.tga', '.bmp')
NAMES = ('default', 'clean-room', 'cube')
WORST = 20


def cube_colours():
    """192 colours: the 6 x 6 x 5 cube (levels spread evenly over 0..255) and 12 greys between its corners."""
    levels6 = [round(255 * k / 5) for k in range(6)]
    levels5 = [round(255 * k / 4) for k in range(5)]
    made = [((r, g, b), 'cube') for r in levels6 for g in levels6 for b in levels5]
    made += [((v, v, v), 'cube grey') for v in (round(255 * k / 13) for k in range(1, 13))]
    return made


def scene_layout(raw):
    """RAW (768 bytes) as the scene stage has it: 225..253 the fog grey copies of entry 224."""
    raw = bytearray(raw)
    raw[225 * 3:254 * 3] = bytes(raw[224 * 3:225 * 3]) * 29
    return bytes(raw)


def lab(rgb):
    """CIE Lab (D65) of an (N, 3) array of sRGB bytes."""
    import numpy as np
    c = rgb.astype(np.float64) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124564, 0.3575761, 0.1804375],
                  [0.2126729, 0.7151522, 0.0721750],
                  [0.0193339, 0.1191920, 0.9503041]])
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883])
    d = 6.0 / 29.0
    f = np.where(xyz > d ** 3, np.cbrt(xyz), xyz / (3 * d * d) + 4.0 / 29.0)
    return np.stack([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], axis=1)


def measure(item):
    """One texture: {name, texels, palette name: {mean, p95, seconds}} or {name, error}."""
    import numpy as np
    from PIL import Image
    name, archive, offset, size, palettes, side, stride = item
    out = {'name': name}
    try:
        with open(archive, 'rb') as stream:
            stream.seek(offset)
            raw = stream.read(size)
        with Image.open(io.BytesIO(raw)) as image:
            rgba = np.asarray(image.convert('RGBA'))
        if side and max(rgba.shape[:2]) > side:
            from resample import resize_box
            h, w = rgba.shape[:2]
            scale = side / max(h, w)
            rgba = np.ascontiguousarray(resize_box(rgba, (max(1, round(w * scale)), max(1, round(h * scale)))))
        keep = rgba[..., 3] >= 128
        if not keep.any():
            out['error'] = 'no texel with alpha 128 or more'
            return out
        rgb = np.ascontiguousarray(rgba[..., :3])
        picture = Image.fromarray(rgb, 'RGB')
        source = rgb[keep][::stride]
        packed = (source[:, 0].astype(np.int64) << 16) | (source[:, 1].astype(np.int64) << 8) | source[:, 2]
        unique, inverse = np.unique(packed, return_inverse=True)
        colours = np.stack([(unique >> 16) & 255, (unique >> 8) & 255, unique & 255], axis=1).astype(np.uint8)
        source_lab = lab(colours)[inverse]
        out['texels'] = int(len(source))
        for pname, praw in palettes:
            pal = Image.new('P', (1, 1))
            pal.putpalette(list(praw))
            started = time.perf_counter()
            index = np.asarray(picture.quantize(palette=pal, dither=Image.Dither.NONE))
            seconds = time.perf_counter() - started
            entries = np.frombuffer(praw, np.uint8).reshape(256, 3)
            dE = np.linalg.norm(source_lab - lab(entries)[index[keep][::stride]], axis=1)
            out[pname] = {'mean': round(float(dE.mean()), 3), 'p95': round(float(np.percentile(dE, 95)), 3),
                          'seconds': round(seconds, 5)}
    except Exception as exc:  # noqa: BLE001 - a texture that does not decode is listed, the rest goes on
        out['error'] = '%s: %s' % (type(exc).__name__, str(exc)[:160])
    return out


def textures(data_files, masters):
    """[(name, archive path, offset, bytes)] of the archives' textures, by name."""
    from mwad.archives import layered_bsa
    from mwad.paths import resolve_data_files
    bsa = layered_bsa(resolve_data_files(data_files), masters)
    return [(name, str(entry.get('path', bsa.path)), entry['offset'], entry['bytes'])
            for name, entry in sorted(bsa.entries.items())
            if name.startswith('textures/') and name.endswith(SUFFIXES)]


def summary(rows):
    """The whole set: texel-weighted and texture-weighted means, the share of textures each palette does better."""
    done = [r for r in rows if 'error' not in r]
    texels = sum(r['texels'] for r in done) or 1
    out = {'textures': len(done), 'texels': texels, 'unreadable': len(rows) - len(done)}
    for name in NAMES:
        out[name] = {
            'mean_per_texel': round(sum(r[name]['mean'] * r['texels'] for r in done) / texels, 3),
            'mean_per_texture': round(sum(r[name]['mean'] for r in done) / max(1, len(done)), 3),
            'p95_per_texture_mean': round(sum(r[name]['p95'] for r in done) / max(1, len(done)), 3),
            'remap_seconds': round(sum(r[name]['seconds'] for r in done), 3)}
    out['clean_room_better'] = sum(r['clean-room']['mean'] < r['default']['mean'] for r in done)
    out['cube_better_than_clean_room'] = sum(r['cube']['mean'] < r['clean-room']['mean'] for r in done)
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('--data-files', type=Path, required=True)
    p.add_argument('--default-palette', type=Path, required=True)
    p.add_argument('--masters', help='the masters whose archives are read (default: AMIWIND_MASTERS, else the base game)')
    p.add_argument('--size', type=int, default=0)
    p.add_argument('--stride', type=int, default=1)
    p.add_argument('--limit', type=int, default=0)
    p.add_argument('--out', type=Path)
    add_jobs(p)
    a = p.parse_args(argv)
    if a.stride < 1 or a.size < 0 or a.limit < 0:
        p.error('--stride 1 or more, --size and --limit 0 or more')
    default = a.default_palette.read_bytes()
    if len(default) != clean_room_palette.PALETTE_BYTES:
        p.error('--default-palette: %d bytes, not 768' % len(default))
    scene = scene_layout(default)
    if scene != default:
        print('the default palette\'s 225..253 were set back to the fog grey copies of entry 224 (the scene '
              'stage\'s layout)', flush=True)
    started = time.perf_counter()
    clean = clean_room_palette.palette()
    made = time.perf_counter() - started
    cube = clean_room_palette.to_bytes(clean_room_palette.layout(cube_colours()))
    palettes = (('default', scene), ('clean-room', clean), ('cube', cube))
    for name, raw in palettes:
        print('palette %-10s SHA-256 %s' % (name, hashlib.sha256(raw).hexdigest()), flush=True)
    print('the clean-room palette made in %.2f ms' % (made * 1000), flush=True)
    found = textures(a.data_files, a.masters)
    if a.limit:
        found = found[:a.limit]
    jobs = resolve_jobs(a.jobs)
    print('[1/2] remapping %d textures onto 3 palettes on %d workers' % (len(found), jobs), flush=True)
    from build_parallel import ordered_map
    items = [(n, arc, off, size, palettes, a.size, a.stride) for n, arc, off, size in found]
    rows, wall = [], time.perf_counter()
    for i, row in enumerate(ordered_map(measure, items, jobs, cost=lambda item: item[3]), 1):
        rows.append(row)
        if i % 500 == 0 or i == len(items):
            print('  %d of %d textures (%.0f s)' % (i, len(items), time.perf_counter() - wall), flush=True)
    print('[2/2] the numbers', flush=True)
    total = summary(rows)
    done = [r for r in rows if 'error' not in r]
    worse = sorted(done, key=lambda r: r['clean-room']['mean'] - r['default']['mean'], reverse=True)[:WORST]
    worst = sorted(done, key=lambda r: r['clean-room']['mean'], reverse=True)[:WORST]
    print('textures %d (unreadable %d), texels %d' % (total['textures'], total['unreadable'], total['texels']))
    print('%-11s %15s %17s %21s %14s' % ('palette', 'mean dE/texel', 'mean dE/texture', 'mean p95 dE/texture',
                                          'remap seconds'))
    for name in NAMES:
        s = total[name]
        print('%-11s %15.2f %17.2f %21.2f %14.2f' % (name, s['mean_per_texel'], s['mean_per_texture'],
                                                     s['p95_per_texture_mean'], s['remap_seconds']))
    print('clean-room nearer than default on %d of %d textures; cube nearer than clean-room on %d'
          % (total['clean_room_better'], total['textures'], total['cube_better_than_clean_room']))
    for title, rows_ in (('the %d textures the clean-room palette moves most past the default' % WORST, worse),
                         ('the %d textures with the largest clean-room error' % WORST, worst)):
        print(title + ' (mean / p95 dE: default, clean-room, cube):')
        for r in rows_:
            print('  %-48s %6.2f/%6.2f %6.2f/%6.2f %6.2f/%6.2f' % (
                r['name'][len('textures/'):], r['default']['mean'], r['default']['p95'], r['clean-room']['mean'],
                r['clean-room']['p95'], r['cube']['mean'], r['cube']['p95']))
    unreadable = [r for r in rows if 'error' in r]
    if unreadable:
        print('unreadable: %s' % ', '.join('%s (%s)' % (r['name'], r['error']) for r in unreadable[:10]))
    if a.out:
        a.out.write_text(json.dumps({'summary': total, 'worse_than_default': [r['name'] for r in worse],
                                     'largest_error': [r['name'] for r in worst], 'textures': rows,
                                     'palettes': {n: hashlib.sha256(raw).hexdigest() for n, raw in palettes},
                                     'size': a.size, 'stride': a.stride}, indent=1) + '\n',
                         encoding='utf-8', newline='\n')
        print('written', a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
