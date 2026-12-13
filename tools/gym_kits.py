#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The gym kits file (dbg gym kits / give / ditch; DBG-GYM-KITS-73, docs/STATS_GYM.md "Kits"), checked the way the
engine reads it.

The kits by training type are config/gym-kits.txt, copied onto the boot disk as id1/gym-kits.txt by tools/build_aga.py
(which refuses a file this module refuses). The engine reads the file when a kit command runs and frees it when the
command ends (engine/aga/src/aw_gym_kits.c AW_GymKitsParse, aw_gym.c kits_read): nothing of the kits stays in memory.
Both readers refuse the same files at the same line (tests/test_stats_gym.py KitsFile runs every case through both).

The format (AWGK1): the first line AWGK1; then one kit a line,
  name|training type|skill|source|class or strip|what it holds|more search words
in the order they are listed; empty lines and lines starting with # are skipped; a line may end with \\r\\n. A kit's
name is 1 to 15 of a-z and 0-9, no two the same; its training type 1 to 31 characters; its skill the original's index
0 to 26 (one or two digits); its source tools, set, weapons or strip; the next field light, medium or heavy for a set,
armour or hand for a strip, - for the others; what it holds at least one character; its search words any. Every line
is printable ASCII (32 to 126) and at most 255 characters; 1 to 32 kits; the file at most 8192 bytes.

  python3 tools/gym_kits.py [FILE]      the kits of FILE (default config/gym-kits.txt), or why it is refused
"""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / 'config' / 'gym-kits.txt'
MAGIC = 'AWGK1'                    # aw_gym_kits.h AW_GYM_KITS_MAGIC
FILE_LIMIT = 8192                  # AW_GYM_KITS_BYTES
LINE_LIMIT = 255                   # AW_GYM_KITS_LINE
KITS_MAX = 32                      # AW_GYM_KITS_MAX
NAME_LIMIT = 15                    # AW_GYM_KIT_NAME
GROUP_LIMIT = 31                   # AW_GYM_KIT_GROUP
SKILLS = 27
SOURCES = ('tools', 'set', 'weapons', 'strip')        # AW_GK_TOOLS .. AW_GK_STRIP
CLASSES = ('light', 'medium', 'heavy')
STRIPS = ('armour', 'hand')                           # AW_GK_STRIP_ARMOUR, AW_GK_STRIP_HAND
NAME_CHARACTERS = frozenset('abcdefghijklmnopqrstuvwxyz0123456789')
FIELDS = ('name', 'group', 'skill', 'source', 'arg', 'holds', 'words')


class KitsError(ValueError):
    """A refused kits file: LINE is the line refused (1 the first), 0 for the file as a whole."""

    def __init__(self, line, why):
        self.line = line
        super().__init__(f'line {line}: {why}' if line else why)


def _kit(text, line):
    fields = text.split('|')
    if len(fields) != 7:
        raise KitsError(line, f'{len(fields)} fields, not 7')
    name, group, skill, source, arg, holds, words = fields
    if not 1 <= len(name) <= NAME_LIMIT or set(name) - NAME_CHARACTERS:
        raise KitsError(line, f'the name {name!r}: 1 to {NAME_LIMIT} of a-z and 0-9')
    if not 1 <= len(group) <= GROUP_LIMIT:
        raise KitsError(line, f'the training type: 1 to {GROUP_LIMIT} characters')
    if not 1 <= len(skill) <= 2 or not all('0' <= c <= '9' for c in skill) or int(skill) >= SKILLS:
        raise KitsError(line, f'the skill {skill!r}: 0 to {SKILLS - 1}')
    if source not in SOURCES:
        raise KitsError(line, f'the source {source!r}: one of {", ".join(SOURCES)}')
    words_of = {'set': CLASSES, 'strip': STRIPS}.get(source, ('-',))
    if arg not in words_of:
        raise KitsError(line, f'a {source} kit takes {" or ".join(words_of)}, not {arg!r}')
    if not holds:
        raise KitsError(line, 'what it holds is empty')
    return {'name': name, 'group': group, 'skill': int(skill), 'source': SOURCES.index(source),
            'arg': words_of.index(arg) if source in ('set', 'strip') else 0, 'holds': holds, 'words': words}


def parse(raw):
    """The kits of the file's bytes RAW, a list of dicts (FIELDS; source and arg as the engine's numbers); KitsError
    when the engine would refuse the file."""
    if not raw or len(raw) > FILE_LIMIT:
        raise KitsError(0, f'the file has {len(raw or b"")} bytes: 1 to {FILE_LIMIT}')
    kits, names = [], set()
    lines = raw.split(b'\n')
    if raw.endswith(b'\n'):
        lines.pop()                # the engine reads no line after the file's last line end
    for number, line in enumerate(lines, 1):
        if line.endswith(b'\r'):
            line = line[:-1]
        if len(line) > LINE_LIMIT:
            raise KitsError(number, f'{len(line)} characters, at most {LINE_LIMIT}')
        if any(byte < 32 or byte > 126 for byte in line):
            raise KitsError(number, 'a character that is not printable ASCII')
        text = line.decode('ascii')
        if number == 1:
            if text != MAGIC:
                raise KitsError(1, f'not {MAGIC}')
            continue
        if not text or text.startswith('#'):
            continue
        if len(kits) >= KITS_MAX:
            raise KitsError(number, f'more than {KITS_MAX} kits')
        kit = _kit(text, number)
        if kit['name'] in names:
            raise KitsError(number, f'the name {kit["name"]} twice')
        names.add(kit['name'])
        kits.append(kit)
    if not kits:
        raise KitsError(0, 'no kit')
    return kits


def row_line(kit):
    """A kit as tests/aga_gym_kits_test.c same writes it: the fields with source and arg as numbers."""
    return '|'.join(str(kit[field]) for field in FIELDS)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('file', nargs='?', default=str(PUBLIC))
    args = parser.parse_args(argv)
    try:
        kits = parse(Path(args.file).read_bytes())
    except KitsError as error:
        print(f'{args.file}: refused: {error}', file=sys.stderr)
        return 1
    for kit in kits:
        arg = (CLASSES if kit['source'] == 1 else STRIPS if kit['source'] == 3 else ('-',))[kit['arg']]
        print(f"{kit['group']:22} {kit['name']:12} skill {kit['skill']:2} {SOURCES[kit['source']]:8} {arg:7} {kit['holds']}")
    print(f'{len(kits)} kits')
    return 0


if __name__ == '__main__':
    sys.exit(main())
