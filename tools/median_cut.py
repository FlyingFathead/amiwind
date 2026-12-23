# SPDX-License-Identifier: GPL-3.0-only
"""The scene palette's colour picker: the median cut of an image's colours to at most N entries, giving the same
palette, byte for byte, as Pillow 12.3.0's Image.quantize(colors=N) on an RGB image (its default method for RGB, the
median cut, without k-means) on every machine (BUILD-PALETTE-RAMP-PILLOW-VERSION-75; docs/PALETTE_PER_AREA.md, "The
frozen scene palette"). tools/prepare_quake.py takes the scene palette's sampled colours from here, so the palette no
longer depends on the Pillow installed.

Ported by hand from Pillow 12.3.0 (src/libImaging/Quant.c, QuantHash.c and QuantHeap.c: written by Toby J Sargeant,
Copyright (c) 1998 by Toby J Sargeant, Copyright (c) 1998-2004 by Secret Labs AB), whose licence, the MIT-CMU licence
of PIL and Pillow, asks for this notice:

    The Python Imaging Library (PIL) is

        Copyright © 1997-2011 by Secret Labs AB
        Copyright © 1995-2011 by Fredrik Lundh and contributors

    Pillow is the friendly PIL fork. It is

        Copyright © 2010 by Jeffrey 'Alex' Clark and contributors

    Like PIL, Pillow is licensed under the open source MIT-CMU License:

    By obtaining, using, and/or copying this software and/or its associated
    documentation, you agree that you have read, understood, and will comply
    with the following terms and conditions:

    Permission to use, copy, modify and distribute this software and its
    documentation for any purpose and without fee is hereby granted,
    provided that the above copyright notice appears in all copies, and that
    both that copyright notice and this permission notice appear in supporting
    documentation, and that the name of Secret Labs AB or the author not be
    used in advertising or publicity pertaining to distribution of the software
    without specific, written prior permission.

    SECRET LABS AB AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH REGARD TO THIS
    SOFTWARE, INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS.
    IN NO EVENT SHALL SECRET LABS AB OR THE AUTHOR BE LIABLE FOR ANY SPECIAL,
    INDIRECT OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM
    LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE
    OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR
    PERFORMANCE OF THIS SOFTWARE.

What the port keeps, step by step (the names are the source's):

  create_pixel_hash   every colour counted in a hash table keyed by PIXEL_HASH of the colour; two colours with the
                      same hash value are one entry (the table compares hash values). Past MAX_HASH_ENTRIES entries
                      the colours lose one low bit (the scale) and the table is rebuilt at the same length, merging
                      entries. The table's length grows and shrinks by _hashtable_resize and _findPrime, whose test
                      for a prime never rejects a candidate (the source's `!start % t`), so it takes the first number
                      whose low four bits are 1, 3, 7, 9, 11 or 13.
  hash_to_list        the entries in the table's order (bucket by bucket, each chain by ascending hash value), each
                      put at the front of the three lists, so the lists start in the reverse order.
  mergesort_pixels    each list sorted on its channel, highest first; equal values come out in the reverse of
                      their order before (the merge takes the second half's element on a tie): a stable ascending
                      sort, reversed.
  median_cut          a binary heap of boxes by pixel count (the source's heap, its handling of ties included); the
                      box on top is split unless its colour volume is 1 (then dropped), N - 1 times at most.
  split, splitlists   the axis with the largest weighted range (77, 150, 29; the first on a tie), cut where the
                      pixel count first passes half, equal values kept on the left, the tail's value moved right
                      when nothing is left for it.
  annotate_hash_table the leaves numbered left first.
  compute_palette_from_median_cut
                      each entry the rounded mean of its box's pixels, (int)(.5 + (double)sum / (double)count), the
                      sums 32-bit unsigned as in the source.

Integer arithmetic throughout (numpy integers); the one floating-point operation is that division, one IEEE double
division per value as in the source, so the result does not depend on the machine or on any summation order.
"""
import numpy as np

MAX_HASH_ENTRIES = 65536
MIN_LENGTH = 11               # QuantHash.c: the table's starting and smallest length
RESIZE_FACTOR = 3
_UNIT = (0, 1, 0, 1, 0, 0, 0, 1, 0, 1, 0, 1, 0, 1, 0, 0)
_WEIGHTS = (77, 150, 29)      # split: the weighted ranges
_MASK32 = 0xffffffff


def pixel_hash(rgb):
    """PIXEL_HASH of colours (an N x 3 integer array): r * 463 ^ (g << 8) * 10069 ^ (b << 16) * 64997, each product
    and the result modulo 2**32 (unsigned int), as uint64."""
    c = np.asarray(rgb, np.uint64).reshape(-1, 3)
    r, g, b = c[:, 0], c[:, 1], c[:, 2]
    return (((r * np.uint64(463)) & np.uint64(_MASK32))
            ^ (((g << np.uint64(8)) * np.uint64(10069)) & np.uint64(_MASK32))
            ^ (((b << np.uint64(16)) * np.uint64(64997)) & np.uint64(_MASK32)))


def find_prime(start, direction):
    """_findPrime: the first number from START, stepping by DIRECTION, whose low four bits are in the unit table
    (its trial division never rejects one); START itself when it is 1 or less."""
    while start > 1 and not _UNIT[start & 0x0f]:
        start += direction
    return start


def resized(length, count):
    """_hashtable_resize: the table's length after an insert that left COUNT entries in a table of LENGTH."""
    new = length
    if count * RESIZE_FACTOR < length:
        new = find_prime(length // 2 - 1, -1)
    elif length * RESIZE_FACTOR < count:
        new = find_prime(length * 2 + 1, +1)
    return length if new < MIN_LENGTH else new


class PixelTable:
    """create_pixel_hash over PIXELS (N x 3, uint8, in the image's order). SCALE: the low bits each channel lost;
    LENGTH: the table's length; per entry its HASH (of its scaled colour), KEY (the colour it keeps: the first one
    counted, or after a merge the last one merged) and COUNT (its pixels)."""

    def __init__(self, pixels):
        pixels = np.ascontiguousarray(pixels, np.uint8).reshape(-1, 3)
        self.scale, self.length = 0, MIN_LENGTH
        self.hash = np.zeros(0, np.uint64)
        self.key = np.zeros((0, 3), np.uint8)
        self.count = np.zeros(0, np.int64)
        start = 0
        while start < len(pixels):
            start += self._insert(pixels[start:])
            while len(self.hash) > MAX_HASH_ENTRIES:
                self.scale += 1
                self._rehash()

    def _entries(self, hashes):
        sorter = np.argsort(self.hash, kind='stable')
        at = np.minimum(np.searchsorted(self.hash, hashes, sorter=sorter), max(len(self.hash) - 1, 0))
        entry = sorter[at] if len(self.hash) else np.zeros(len(hashes), np.int64)
        return entry, (self.hash[entry] == hashes) if len(self.hash) else np.zeros(len(hashes), bool)

    def _insert(self, rest):
        """Counts pixels from the start of REST until all are in, or until the one whose new entry takes the table
        past MAX_HASH_ENTRIES (that one included); returns how many it counted."""
        h = pixel_hash(rest >> self.scale)
        _, known = self._entries(h)
        values, first = np.unique(h[~known], return_index=True)
        position = np.flatnonzero(~known)[first]
        order = np.argsort(position, kind='stable')
        position, values = position[order], values[order]
        room = MAX_HASH_ENTRIES - len(self.hash)
        if len(position) <= room:
            take, end = len(position), len(rest)
        else:
            take, end = room + 1, int(position[room]) + 1
        count = len(self.hash)
        for _ in range(take):                       # each new entry: the count, then _hashtable_resize
            count += 1
            self.length = resized(self.length, count)
        self.hash = np.concatenate([self.hash, values[:take]])
        self.key = np.concatenate([self.key, rest[position[:take]]])
        self.count = np.concatenate([self.count, np.zeros(take, np.int64)])
        entry, _ = self._entries(h[:end])
        np.add.at(self.count, entry, 1)
        return end

    def order(self):
        """The entries in the table's order: bucket (hash % length) by bucket, each chain by ascending hash."""
        return np.lexsort((self.hash, self.hash % np.uint64(self.length)))

    def _rehash(self):
        """hashtable_rehash_compute with rehash_collide, at the same length (no resize): the entries re-inserted in
        the table's order under the new scale; one whose new hash is there already adds its count to that entry and
        leaves its own key there (nv->key = node->key)."""
        old = self.order()
        h = pixel_hash(self.key[old] >> self.scale)
        values, inverse = np.unique(h, return_inverse=True)
        last = np.zeros(len(values), np.int64)
        np.maximum.at(last, inverse.reshape(-1), np.arange(len(old)))   # the last of each group in the old order
        count = np.zeros(len(values), np.int64)
        np.add.at(count, inverse.reshape(-1), self.count[old])
        self.hash, self.key, self.count = values, self.key[old][last], count

    def lookup(self, pixels):
        """hashtable_lookup of each pixel under the table's scale: its entry. ValueError when a pixel has none
        (possible only after a merge of colours whose hash values collide; the source's quantize fails there too)."""
        entry, known = self._entries(pixel_hash(np.ascontiguousarray(pixels, np.uint8).reshape(-1, 3) >> self.scale))
        if not known.all():
            raise ValueError("a colour has no entry in the median cut's table (the reference fails on it too)")
        return entry


class _Box:
    __slots__ = ('lists', 'pixel_count', 'volume', 'left', 'right')

    def __init__(self, lists, pixel_count):
        self.lists, self.pixel_count, self.volume = lists, int(pixel_count), -1
        self.left = self.right = None


class _Heap:
    """QuantHeap.c: a binary heap from index 1 that removes the box with the most pixels (box_heap_cmp), with the
    source's comparisons, so equal counts come out in the same order."""

    def __init__(self):
        self.heap = [None]

    @staticmethod
    def _cmp(a, b):
        return a.pixel_count - b.pixel_count

    def add(self, value):
        heap = self.heap
        heap.append(None)
        k = len(heap) - 1
        while k != 1:
            if self._cmp(value, heap[k // 2]) <= 0:
                break
            heap[k] = heap[k // 2]
            k >>= 1
        heap[k] = value

    def remove(self):
        heap = self.heap
        if len(heap) == 1:
            return None
        top = heap[1]
        value = heap.pop()
        count = len(heap) - 1
        if not count:
            return top
        k = 1
        while k * 2 <= count:
            child = k * 2
            if child < count and self._cmp(heap[child], heap[child + 1]) < 0:
                child += 1
            if self._cmp(value, heap[child]) > 0:
                break
            heap[k] = heap[child]
            k = child
        heap[k] = value
        return top


def _volume(box, colour):
    """compute_box_volume: the product of the box's inclusive ranges (each list's head minus its tail, plus one)."""
    if box.volume < 0:
        if not len(box.lists[0]):
            box.volume = 0
        else:
            volume = 1
            for axis in range(3):
                values = colour[box.lists[axis], axis]
                volume *= int(values[0]) - int(values[-1]) + 1
            box.volume = volume
    return box.volume


def _split(box, colour, count):
    """split and splitlists: the two halves of BOX on its widest weighted axis."""
    weighted = [(int(colour[box.lists[axis][0], axis]) - int(colour[box.lists[axis][-1], axis])) * _WEIGHTS[axis]
                for axis in range(3)]
    axis = 0
    for i in (1, 2):
        if weighted[axis] < weighted[i]:
            axis = i
    order = box.lists[axis]
    values = colour[order, axis]
    counts = count[order]
    total = np.cumsum(counts)
    passed = np.flatnonzero(total * 2 > box.pixel_count)
    cut = int(passed[0]) + 1 if len(passed) else len(order)       # the first nodes, to the one that passes half
    if cut < len(order):                                          # and those with that one's value after it
        same = np.flatnonzero(values[cut:] != values[cut - 1])
        cut = cut + int(same[0]) if len(same) else len(order)
    right = np.zeros(len(order), bool)
    right[cut:] = True
    if not right.any():                                           # nothing on the right: the tail's value moves
        same = np.flatnonzero(values != values[-1])
        right[(int(same[-1]) + 1) if len(same) else 0:] = True
    on_right = np.zeros(int(count.shape[0]), bool)               # the flag, per list node
    on_right[order[right]] = True
    lefts, rights = [], []
    for i in range(3):                                            # each list split in its own order
        nodes = box.lists[i]
        mask = on_right[nodes]
        lefts.append(nodes[~mask])
        rights.append(nodes[mask])
    box.left = _Box(lefts, int(counts[~right].sum()))
    box.right = _Box(rights, int(counts[right].sum()))


def _leaves(box, out):
    """annotate_hash_table: the leaves left first (an empty leaf takes no number)."""
    stack = [box]
    while stack:
        node = stack.pop()
        if node.left is not None and node.right is not None:
            stack.append(node.right)
            stack.append(node.left)
        elif len(node.lists[0]):
            out.append(node)
    return out


def median_cut(pixels, colors):
    """The palette (a list of 3 x entries values, at most COLORS entries) that Pillow 12.3.0's
    Image.fromarray(PIXELS as one row, 'RGB').quantize(colors=COLORS).getpalette() gives; PIXELS: N x 3 uint8."""
    if not 1 <= colors <= 256:
        raise ValueError('bad number of colors')
    pixels = np.ascontiguousarray(pixels, np.uint8).reshape(-1, 3)
    if not len(pixels):
        raise ValueError('no pixels to quantize')
    table = PixelTable(pixels)
    listed = table.order()[::-1]                                  # hash_to_list: each at the front
    colour = (table.key >> table.scale).astype(np.int64)          # the list nodes hold the scaled colour
    count = table.count
    lists = [listed[np.argsort(colour[listed, axis], kind='stable')][::-1] for axis in range(3)]
    root = _Box(lists, len(pixels))
    heap = _Heap()
    heap.add(root)
    for _ in range(colors - 1):                                   # while (--nPixels)
        box = heap.remove()
        while box is not None and _volume(box, colour) == 1:
            box = heap.remove()
        if box is None:
            break
        _split(box, colour, count)
        heap.add(box.left)
        heap.add(box.right)
    leaves = _leaves(root, [])
    box_of_entry = np.zeros(len(table.hash), np.int64)
    for index, leaf in enumerate(leaves):
        box_of_entry[leaf.lists[0]] = index
    box = box_of_entry[table.lookup(pixels)]
    entries = len(leaves)
    pixel_count = np.bincount(box, minlength=entries).astype(np.int64) & _MASK32
    palette = np.zeros((entries, 3), np.int64)
    for channel in range(3):
        sums = np.zeros(entries, np.int64)
        np.add.at(sums, box, pixels[:, channel].astype(np.int64))
        sums &= _MASK32
        palette[:, channel] = (0.5 + sums.astype(np.float64) / pixel_count.astype(np.float64)).astype(np.int64)
    return [int(v) & 0xff for v in palette.reshape(-1)]
