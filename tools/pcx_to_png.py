#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The game's own pictures as PNG: the PCX files of `dbg screenshot`, `aw_test_shot` and the `screenshot` command, each
in the palette it was written with (since v0.0.76-dev3 the palette shown on the screen, so a book, a scroll or the
journal comes out in its paper's colours). Needs Pillow.

  pcx_to_png.py PATH [PATH ...] [--out DIR]

PATH is a .pcx file or a folder; a folder is searched with its subfolders, so the game folder's shots/ gives the shots
of every dbg logtofile segment (shots/SEGMENT/) too. Without --out each PNG is written next to its PCX (NAME.pcx gives
NAME.png). With --out DIR the PNGs go into DIR: a folder's pictures under their path inside it (start.pcx of shots/run1
in the folder shots gives DIR/run1/start.png), a file named by itself as DIR/NAME.png. Folders are made when missing.

An 8-bit picture stays an 8-bit PNG with the same colour numbers and the same palette, so a colour can still be
looked up by its palette entry; any other picture is written as RGB. A PNG already there is replaced and its line
says so; two pictures that would give the same PNG in one run are refused after the first.

One line per picture: `PCX -> PNG (WIDTH x HEIGHT, MODE)`. Exit status 0 when every picture was written, 1 when one
could not be read or written (the others are still written), 2 when no picture was found.
"""
import argparse
from pathlib import Path
import sys

from PIL import Image


def pictures(paths):
    """[(PCX path, PNG path relative to the output folder)] for every path: a folder's .pcx files (any case) with
    their subfolders' in name order, a file as given; a path that does not exist as (path, None)."""
    found = []
    for given in paths:
        path = Path(given)
        if path.is_dir():
            for pcx in sorted(p for p in path.rglob('*') if p.is_file() and p.suffix.lower() == '.pcx'):
                found.append((pcx, pcx.relative_to(path).with_suffix('.png')))
        elif path.is_file():
            found.append((path, Path(path.name).with_suffix('.png')))
        else:
            found.append((path, None))
    return found


def convert(pcx, png):
    """Writes PCX as PNG; returns (width, height, mode written). Raises OSError or ValueError when PCX is not a PCX
    picture or PNG cannot be written."""
    with Image.open(pcx) as image:
        if image.format != 'PCX':
            raise ValueError('not a PCX picture (%s)' % (image.format or 'unknown format'))
        image.load()
        out = image if image.mode in ('P', 'L', 'RGB') else image.convert('RGB')
        png.parent.mkdir(parents=True, exist_ok=True)
        out.save(png, 'PNG')
        return image.size[0], image.size[1], out.mode


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='The game\'s PCX pictures (dbg screenshot, aw_test_shot, screenshot) as PNG.')
    parser.add_argument('paths', nargs='+', metavar='PATH', help='a .pcx file, or a folder searched with its subfolders')
    parser.add_argument('--out', '-o', metavar='DIR',
                        help='the folder for the PNGs (default: each next to its PCX)')
    args = parser.parse_args(argv)
    out = Path(args.out) if args.out else None
    status, written, count = 0, {}, 0
    for pcx, relative in pictures(args.paths):
        if relative is None:
            print('%s: no such file or folder' % pcx, file=sys.stderr)
            status = 1
            continue
        count += 1
        png = (out / relative) if out else pcx.with_suffix('.png')
        key = png.resolve()
        if key in written:
            print('%s: refused, %s was already written from %s' % (pcx, png, written[key]), file=sys.stderr)
            status = 1
            continue
        existed = png.exists()
        try:
            width, height, mode = convert(pcx, png)
        except (OSError, ValueError) as error:
            print('%s: %s' % (pcx, error), file=sys.stderr)
            status = 1
            continue
        written[key] = pcx
        print('%s -> %s (%d x %d, %s)%s' % (pcx, png, width, height, mode, ' (replaced)' if existed else ''))
    if not count:
        print('no PCX pictures in: ' + ', '.join(args.paths), file=sys.stderr)
        return 2
    return status


if __name__ == '__main__':
    sys.exit(main())
