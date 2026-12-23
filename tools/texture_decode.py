# SPDX-License-Identifier: GPL-3.0-only
"""The game textures decoded to colours on the scene palette's path, by the builder's own decoder
(BUILD-PALETTE-RAMP-PILLOW-VERSION-75; docs/PALETTE_PER_AREA.md, "The frozen scene palette").

The scenery stage decodes its textures to RGBA (tools/prepare_scenery.py export_refs) and the scene stage its ground
textures to RGB (tools/prepare_quake.py ground_copy). The palette is sampled from them, so their colours must be the
same bytes on every machine: decode_rgba and decode_rgb give exactly what Pillow 12.3.0 gives for
Image.open(...).convert('RGBA') and convert('RGB'), with integer arithmetic only, whatever Pillow is installed.

The block-compressed DDS textures (DXT1, DXT3, DXT5) follow Pillow 12.3.0's decoder (src/libImaging/BcnDecode.c,
"decoder for DXTn-compressed data", whose contents are in the public domain, CC0) and its DDS reader
(src/PIL/DdsImagePlugin.py, also released in the public domain, CC0): only the top-level image is decoded; DXT1 opens
as RGBA (its three-colour blocks give a transparent black entry), DXT3 and DXT5 take their colours from a DXT1 block
always read in its four-colour form, and their alpha from the 4-bit values (DXT3) or the 3-bit interpolated table
(DXT5); a block's pixels past the image's right or bottom edge are dropped.
"""
import io

import numpy as np

DDS_MAGIC = b'DDS '
DDS_HEADER = 124
DDPF_FOURCC, DDPF_PALETTEINDEXED8, DDPF_RGB, DDPF_LUMINANCE = 0x4, 0x20, 0x40, 0x20000
BCN = {b'DXT1': 1, b'DXT3': 2, b'DXT5': 3}      # DdsImagePlugin: the bcn decoder's block kind


def _565(x):
    """decode_565: a 16-bit colour to 8-bit R, G, B (each channel's high bits repeated into its low bits)."""
    r = (x & 0xf800) >> 8
    g = (x & 0x7e0) >> 3
    b = (x & 0x1f) << 3
    return r | (r >> 5), g | (g >> 6), b | (b >> 5)


def _bc1_colours(blocks, separate_alpha):
    """decode_bc1_color for every block (BLOCKS: n x 8 bytes): n x 16 x 4 RGBA, the pixels row by row."""
    c0 = blocks[:, 0].astype(np.int32) | (blocks[:, 1].astype(np.int32) << 8)
    c1 = blocks[:, 2].astype(np.int32) | (blocks[:, 3].astype(np.int32) << 8)
    p0, p1 = np.stack(_565(c0), 1), np.stack(_565(c1), 1)           # n x 3
    four = (c0 > c1) | bool(separate_alpha)
    p2 = np.where(four[:, None], (2 * p0 + p1) // 3, (p0 + p1) // 2)
    p3 = np.where(four[:, None], (p0 + 2 * p1) // 3, 0)
    alpha = np.full((len(blocks), 1), 0xff, np.int32)
    table = np.stack([np.concatenate([p0, alpha], 1), np.concatenate([p1, alpha], 1),
                      np.concatenate([p2, alpha], 1),
                      np.concatenate([p3, np.where(four[:, None], 0xff, 0)], 1)], 1)   # n x 4 x 4
    rows = blocks[:, 4:8].astype(np.int32)                           # one byte per row, 2 bits per column
    index = (rows[:, :, None] >> (2 * np.arange(4))[None, None, :]) & 3              # n x 4 rows x 4 columns
    return np.take_along_axis(table, index.reshape(len(blocks), 16)[:, :, None], 1)  # n x 16 x 4


def _bc2_alpha(blocks):
    """decode_bc2_block's alpha: 4 bits a pixel, low nibble first, repeated into 8 bits."""
    nibble = (blocks[:, :8, None].astype(np.int32) >> np.array([0, 4])[None, None, :]) & 0xf
    nibble = nibble.reshape(len(blocks), 16)
    return (nibble << 4) | nibble


def _bc3_alpha(blocks):
    """decode_bc3_alpha: two end values, six or four values between them (integer division), 3 bits a pixel."""
    a0 = blocks[:, 0].astype(np.int32)
    a1 = blocks[:, 1].astype(np.int32)
    more = (a0 > a1)[:, None]
    k = np.arange(1, 7)[None, :]                                   # a[2..7] when a0 > a1
    seven = ((7 - k) * a0[:, None] + k * a1[:, None]) // 7
    five = np.concatenate([((5 - k[:, :4]) * a0[:, None] + k[:, :4] * a1[:, None]) // 5,
                           np.zeros((len(blocks), 1), np.int32), np.full((len(blocks), 1), 0xff, np.int32)], 1)
    table = np.concatenate([a0[:, None], a1[:, None], np.where(more, seven, five)], 1)   # n x 8
    lut = blocks[:, 2:8].astype(np.int64)
    lut1 = lut[:, 0] | (lut[:, 1] << 8) | (lut[:, 2] << 16)
    lut2 = lut[:, 3] | (lut[:, 4] << 8) | (lut[:, 5] << 16)
    shifts = 3 * np.arange(8)[None, :]
    index = np.concatenate([(lut1[:, None] >> shifts) & 7, (lut2[:, None] >> shifts) & 7], 1)
    return np.take_along_axis(table, index.astype(np.intp), 1)


def bcn_pixels(data, width, height, kind):
    """The top-level image of block-compressed DATA (the bytes after the DDS header) of KIND 1, 2 or 3 (DXT1, DXT3,
    DXT5) as a height x width x 4 uint8 RGBA array."""
    size = 8 if kind == 1 else 16
    across, down = (width + 3) // 4, (height + 3) // 4
    count = across * down
    if len(data) < count * size:
        raise ValueError('image file is truncated (%d of %d bytes of compressed blocks)' % (len(data), count * size))
    blocks = np.frombuffer(data, np.uint8, count * size).reshape(count, size)
    if kind == 1:
        pixels = _bc1_colours(blocks, False)
    else:
        pixels = _bc1_colours(blocks[:, 8:], True)
        pixels[:, :, 3] = _bc2_alpha(blocks) if kind == 2 else _bc3_alpha(blocks)
    image = pixels.reshape(down, across, 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(down * 4, across * 4, 4)
    return np.ascontiguousarray(image[:height, :width].astype(np.uint8))


def dds_kind(raw):
    """(width, height, BCN kind) of a DDS texture that is DXT1, DXT3 or DXT5; None for any other file."""
    if len(raw) < 4 + DDS_HEADER or raw[:4] != DDS_MAGIC:
        return None
    if int.from_bytes(raw[4:8], 'little') != DDS_HEADER:
        return None
    flags = int.from_bytes(raw[80:84], 'little')
    if flags & (DDPF_RGB | DDPF_LUMINANCE | DDPF_PALETTEINDEXED8) or not flags & DDPF_FOURCC:
        return None                                  # DdsImagePlugin tests those three before the FourCC
    kind = BCN.get(bytes(raw[84:88]))
    if kind is None:
        return None
    height = int.from_bytes(raw[12:16], 'little')
    width = int.from_bytes(raw[16:20], 'little')
    return width, height, kind


def decode_rgba(raw):
    """The texture file RAW (its bytes) as an RGBA array (height x width x 4, uint8)."""
    found = dds_kind(raw)
    if found is not None:
        width, height, kind = found
        return bcn_pixels(memoryview(raw)[4 + DDS_HEADER:], width, height, kind)
    return _other(raw, 'RGBA')


def decode_rgb(raw):
    """The texture file RAW as an RGB array (height x width x 3, uint8)."""
    found = dds_kind(raw)
    if found is not None:
        width, height, kind = found
        return np.ascontiguousarray(bcn_pixels(memoryview(raw)[4 + DDS_HEADER:], width, height, kind)[:, :, :3])
    return _other(raw, 'RGB')


def _other(raw, mode):
    import numpy as np
    from PIL import Image
    with Image.open(io.BytesIO(raw)) as image:
        return np.asarray(image.convert(mode))
