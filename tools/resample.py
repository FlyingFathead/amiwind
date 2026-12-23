# SPDX-License-Identifier: GPL-3.0-only
"""The two resamplings the scene palette's colours pass through, done by the builder itself, so the palette no longer
depends on which Pillow is installed (BUILD-PALETTE-RAMP-PILLOW-VERSION-75).

The scenery stage makes a 64-pixel thumbnail of every scenery texture (thumbnail_rgba, LANCZOS) and the scene stage a
32 x 32 copy of every ground texture (resize_box); the scene palette is quantized from their colours, and its ice and
dark red ramps were chosen on the palette Pillow 12.3.0 makes. Another Pillow resamples differently (13.0.0 gave other
pixels in 98 of 183 scenery textures), the palette then lacks both ramps, and the build stopped in its last stage.

This module computes exactly what Pillow 12.3.0 computes for these two calls, in integer arithmetic on numpy arrays:

- the filter weights in double precision with the C library's sine (math.sin, as Pillow's C code calls it), each
  output pixel's weights divided by their sum and rounded to 22 fractional bits (Pillow's PRECISION_BITS for 8-bit
  images);
- a horizontal pass, then a vertical pass, each rounding to 8 bits and clipping to 0..255; for an image more than
  100 times as tall as it is wide the vertical pass first, as Pillow 12.3.0 orders them (measured);
- RGBA resampled premultiplied: the colour times the alpha (MULDIV255) before, divided by the alpha after;
- the thumbnail's size from Pillow's own aspect rounding; a texture already within the size stays as it is.

The weights are exact integers and the sums are integer sums, tap by tap, so the result is the same on every machine
and every numpy (no floating point product, no matrix library); only the weights' sines come from the C library, and a
different last bit of a sine changes a 22-bit weight only when the weight lies within about 1e-16 of a rounding
boundary. Measured against Pillow 12.3.0 on 22 December 2026: 0 of 8,990 LANCZOS RGBA thumbnails (widths and heights
from 1 to 1024 in 30 steps, six alpha patterns, targets 32, 64 and 128) and 0 of 2,697 BOX resizes differ, nor any of
4,000 random shapes besides.
tests/test_resample.py compares the results with the installed Pillow when it is the reference one, and keeps the
hashes of fixed made-up results for any other; tools/scene_palette_ramps.py fingerprint runs these functions on its
made-up textures, and tools/build-reference.json keeps their hashes ("thumbnail-lanczos", "resize-box"), which every
build compares at its start.

The image decoding and the palette quantizer are still Pillow's (the fingerprints "dds-dxt1", "dds-dxt5",
"quantize-224" and "remap-palette"): the pinned version, checked at every build's start.
"""
import math

PRECISION_BITS = 32 - 8 - 2           # Pillow's fixed-point fraction for 8-bit images (libImaging/Resample.c)
VERTICAL_FIRST = 100                  # an image taller than this many times its width: the vertical pass first
_COEFFICIENTS = {}


def _sinc(x):
    if x == 0.0:
        return 1.0
    x = x * math.pi
    return math.sin(x) / x


def _lanczos(x):
    if -3.0 <= x < 3.0:
        return _sinc(x) * _sinc(x / 3)
    return 0.0


def _box(x):
    if -0.5 < x <= 0.5:
        return 1.0
    return 0.0


FILTERS = {'lanczos': (_lanczos, 3.0), 'box': (_box, 0.5)}


def _float32(value):
    """VALUE rounded to single precision (Pillow passes the box to its coefficient code as C floats)."""
    import struct
    return struct.unpack('<f', struct.pack('<f', value))[0]


def coefficients(in_size, out_size, kind, in0=0.0, in1=None):
    """(bounds, weights): for each output pixel its first input pixel, its count of input pixels and its fixed-point
    weights (a list of ints), as Pillow 12.3.0's precompute_coeffs and normalize_coeffs_8bpc make them."""
    key = (in_size, out_size, kind, in0, in1)
    if key in _COEFFICIENTS:
        return _COEFFICIENTS[key]
    function, filter_support = FILTERS[kind]
    in0 = _float32(in0)
    in1 = _float32(float(in_size) if in1 is None else in1)
    scale = _float32(in1 - in0) / out_size
    filterscale = max(scale, 1.0)
    support = filter_support * filterscale
    ss = 1.0 / filterscale
    out = []
    for xx in range(out_size):
        center = in0 + (xx + 0.5) * scale
        xmin = int(center - support + 0.5)
        if xmin < 0:
            xmin = 0
        xmax = int(center + support + 0.5)
        if xmax > in_size:
            xmax = in_size
        xmax -= xmin
        weights = [function((x + xmin - center + 0.5) * ss) for x in range(xmax)]
        total = 0.0
        for w in weights:
            total += w
        if total != 0.0:
            weights = [w / total for w in weights]
        fixed = [int(-0.5 + w * (1 << PRECISION_BITS)) if w < 0 else int(0.5 + w * (1 << PRECISION_BITS))
                 for w in weights]
        out.append((xmin, xmax, fixed))
    _COEFFICIENTS[key] = out
    return out


def _band(in_size, out_size, kind):
    """The fixed-point weights as two (out_size, taps) arrays: the input pixel of each tap and its int64 weight; an
    output pixel with fewer taps than the widest repeats its first input pixel at weight 0."""
    import numpy as np
    rows = coefficients(in_size, out_size, kind)
    taps = max(count for _, count, _ in rows)
    index = np.zeros((out_size, taps), dtype=np.intp)
    weight = np.zeros((out_size, taps), dtype=np.int64)
    for xx, (xmin, count, fixed) in enumerate(rows):
        index[xx, :] = xmin
        index[xx, :count] = np.arange(xmin, xmin + count)
        weight[xx, :count] = fixed
    return index, weight


def _clip8(sums):
    """Pillow's clip8: the sum's 8-bit value, 0 below, 255 above."""
    import numpy as np
    return np.clip(sums >> PRECISION_BITS, 0, 255).astype(np.uint8)


def resample(pixels, size, kind):
    """PIXELS (an (height, width, channels) uint8 array) resampled to SIZE (width, height) as Pillow 12.3.0's
    Image.resize(size, filter) does for an 8-bit image without a box: the horizontal pass (when the width changes)
    and the vertical pass (when the height changes), each rounded and clipped to 8 bits, the horizontal one first
    unless the image is more than VERTICAL_FIRST times as tall as it is wide."""
    import numpy as np
    pixels = np.ascontiguousarray(pixels, dtype=np.uint8)
    height, width = pixels.shape[:2]
    out_width, out_height = size
    if out_width < 1 or out_height < 1:
        raise ValueError('resample: size %r' % (size,))
    half = 1 << (PRECISION_BITS - 1)
    work = pixels

    # integer sums, tap by tap (no floating point and no matrix library): exact in any order
    def horizontal(work):
        index, weight = _band(width, out_width, kind)
        work = work.astype(np.int64)
        sums = np.full((work.shape[0], out_width, work.shape[2]), half, dtype=np.int64)
        for tap in range(index.shape[1]):
            sums += work[:, index[:, tap], :] * weight[None, :, tap, None]
        return _clip8(sums)

    def vertical(work):
        index, weight = _band(height, out_height, kind)
        work = work.astype(np.int64)
        sums = np.full((out_height,) + work.shape[1:], half, dtype=np.int64)
        for tap in range(index.shape[1]):
            sums += work[index[:, tap]] * weight[:, tap, None, None]
        return _clip8(sums)

    if out_width != width and out_height != height and height > VERTICAL_FIRST * width:
        # Pillow 12.3.0 takes the vertical pass first for an image more than 100 times as tall as it is wide
        # (measured: the first height that does is 100 x width + 1 for every width from 2 to 20, whatever the target)
        return np.ascontiguousarray(horizontal(vertical(work)))
    if out_width != width:
        work = horizontal(work)
    if out_height != height:
        work = vertical(work)
    return np.ascontiguousarray(work)


def premultiply(rgba):
    """RGBA to Pillow's RGBa: each colour times the alpha, MULDIV255 (libImaging/Convert.c rgbA2rgba)."""
    import numpy as np
    rgba = np.asarray(rgba, dtype=np.uint8)
    alpha = rgba[..., 3:4].astype(np.uint32)
    tmp = rgba[..., :3].astype(np.uint32) * alpha + 128
    colour = ((tmp >> 8) + tmp) >> 8
    return np.concatenate([colour.astype(np.uint8), rgba[..., 3:4]], axis=-1)


def unpremultiply(rgba):
    """Pillow's RGBa back to RGBA: each colour times 255, divided by the alpha (truncated, clipped); alpha 0 and 255
    unchanged (libImaging/Convert.c rgba2rgbA)."""
    import numpy as np
    rgba = np.asarray(rgba, dtype=np.uint8)
    alpha = rgba[..., 3:4].astype(np.uint32)
    colour = rgba[..., :3].astype(np.uint32)
    divided = np.minimum((255 * colour) // np.maximum(alpha, 1), 255)
    keep = (alpha == 0) | (alpha == 255)
    return np.concatenate([np.where(keep, colour, divided).astype(np.uint8), rgba[..., 3:4]], axis=-1)


def thumbnail_size(width, height, size):
    """The size Pillow 12.3.0's Image.thumbnail(SIZE) gives a WIDTH x HEIGHT image, None when it stays as it is."""
    x, y = (math.floor(v) for v in size)
    if x >= width and y >= height:
        return None

    def round_aspect(number, key):
        return max(min(math.floor(number), math.ceil(number), key=key), 1)

    aspect = width / height
    if x / y >= aspect:
        x = round_aspect(y * aspect, key=lambda n: abs(aspect - n / y))
    else:
        y = round_aspect(x / aspect, key=lambda n: 0 if n == 0 else abs(aspect - x / n))
    if (x, y) == (width, height):
        return None
    return x, y


def thumbnail_rgba(rgba, size):
    """RGBA (an (height, width, 4) uint8 array) as Pillow 12.3.0's image.thumbnail(SIZE, LANCZOS) leaves it: within
    SIZE, the aspect kept, resampled premultiplied. The same array when it already fits."""
    import numpy as np
    rgba = np.asarray(rgba, dtype=np.uint8)
    height, width = rgba.shape[:2]
    target = thumbnail_size(width, height, size)
    if target is None:
        return rgba
    return unpremultiply(resample(premultiply(rgba), target, 'lanczos'))


def resize_box(rgb, size):
    """RGB (an (height, width, 3) uint8 array) as Pillow 12.3.0's image.resize(SIZE, BOX) gives it."""
    import numpy as np
    rgb = np.asarray(rgb, dtype=np.uint8)
    if rgb.shape[1::-1] == tuple(size):
        return rgb
    return resample(rgb, size, 'box')
