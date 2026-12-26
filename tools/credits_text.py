#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The AmiWind credits pages (AMIWIND-CREDITS-PAGE-77): one file, config/amiwind-credits.txt, read the way the engine
reads it, and the credits in the documents written from it.

The title menu's Credits opens a choice: Morrowind plays the original game's credits video, AmiWind shows the pages of
this file (engine/aga/src/aw_menu.c, which reads id1/amiwind-credits.txt at the choice's first opening and keeps it).
tools/build_aga.py copies the file onto the boot disk and refuses one this module refuses.

The format (AWCR1): the first line AWCR1; then lines that start with # or are empty, until the first page; a line
"== Title" starts a page (the title 1 to 31 characters), and every line after it, up to the next line that starts with
"== " or the end of the file, is a line of that page, shown as it is: centred, wrapped at its spaces, an empty line an
empty row. A page's empty lines at its end are dropped; a page holds at least one line. One or two pages. Every
character is printable ASCII (32 to 126); a line may end with \\r\\n; a line is at most 200 characters (the engine draws
a longer one too, wrapped; the limit is the builder's) and the file at most 8192 bytes. The engine refuses the same
files for the same reasons, except the line length.

The documents: docs/ABOUT.md holds both pages as the game shows them, and README.md and docs/LICENSING_AND_CREDITS.md
the page's thanks in one sentence (the lines after the line "Thanks", up to the first empty line after them), each
between BEGIN GENERATED and END GENERATED markers. Their creator line, "Created by **NAME a.k.a. ALIAS**", is the
first page's (its "Created by NAME (...)" and "a.k.a. ALIAS" lines).

  python3 tools/credits_text.py [show]   the pages as the engine reads them, or why the file is refused
  python3 tools/credits_text.py render   write the generated blocks of the documents
  python3 tools/credits_text.py check    exit 1 when a document's block or creator line differs from the file
"""
import argparse
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / 'config' / 'amiwind-credits.txt'
SOURCE = 'config/amiwind-credits.txt'
MAGIC = 'AWCR1'          # aw_menu.c CREDITS_MAGIC
FILE_LIMIT = 8192        # aw_menu.c CREDITS_BYTES
LINE_LIMIT = 200
TITLE_LIMIT = 31         # aw_menu.c CREDITS_TITLE
PAGES_MAX = 2            # aw_menu.c CREDITS_PAGES
PAGE_MARK = '== '
THANKS = 'Thanks'


class CreditsError(ValueError):
    """A refused credits file: LINE is the line refused (1 the first), 0 for the file as a whole."""

    def __init__(self, line, why):
        self.line = line
        super().__init__(f'line {line}: {why}' if line else why)


def parse(raw):
    """[(title, [line, ...]), ...]: the pages of RAW (bytes) as the engine reads them, or CreditsError."""
    if not raw:
        raise CreditsError(0, 'the file is empty')
    if len(raw) > FILE_LIMIT:
        raise CreditsError(0, f'{len(raw)} bytes, at most {FILE_LIMIT}')
    text = raw.replace(b'\r\n', b'\n')
    if b'\r' in text:
        raise CreditsError(0, 'a carriage return that does not end a line')
    lines = text.split(b'\n')
    if lines and lines[-1] == b'':
        lines.pop()
    pages = []
    for number, line in enumerate(lines, 1):
        if any(c < 32 or c > 126 for c in line):
            raise CreditsError(number, 'a character that is not printable ASCII')
        line = line.decode('ascii')
        if len(line) > LINE_LIMIT:
            raise CreditsError(number, f'{len(line)} characters, at most {LINE_LIMIT}')
        if number == 1:
            if line != MAGIC:
                raise CreditsError(1, f'the first line is not {MAGIC}')
            continue
        if line.startswith(PAGE_MARK):
            if len(pages) == PAGES_MAX:
                raise CreditsError(number, f'more than {PAGES_MAX} pages')
            title = line[len(PAGE_MARK):]
            if not 1 <= len(title) <= TITLE_LIMIT:
                raise CreditsError(number, f'a page title of 1 to {TITLE_LIMIT} characters')
            pages.append((title, [], number))
        elif not pages:
            if line and not line.startswith('#'):
                raise CreditsError(number, 'a line before the first page that is neither empty nor a # comment')
        else:
            pages[-1][1].append(line)
    if not pages:
        raise CreditsError(0, 'no page (a line "== Title" starts one)')
    out = []
    for title, body, number in pages:
        while body and not body[-1]:
            body.pop()
        if not body:
            raise CreditsError(number, f'the page {title!r} holds no line')
        out.append((title, body))
    return out


def load(path=PUBLIC):
    return parse(Path(path).read_bytes())


def thanks(pages):
    """The thanks: the lines after the line "Thanks" (empty lines after it skipped), up to the next empty line."""
    for _title, body in pages:
        if THANKS in body:
            rest = body[body.index(THANKS) + 1:]
            while rest and not rest[0]:
                rest = rest[1:]
            names = []
            for line in rest:
                if not line:
                    break
                names.append(line)
            if names:
                return names
    raise CreditsError(0, f'no line "{THANKS}" followed by the names thanked')


def creator(pages):
    """The documents' creator line, from the first page's "Created by NAME (...)" and "a.k.a. ALIAS" lines."""
    body = pages[0][1]
    made = next((line for line in body if line.startswith('Created by ')), None)
    alias = next((line for line in body if line.startswith('a.k.a. ')), None)
    if not made or not alias:
        raise CreditsError(0, 'the first page has no "Created by" or no "a.k.a." line')
    name = re.sub(r'\s*\(.*\)\s*$', '', made[len('Created by '):])
    return f'Created by **{name} {alias}**'


def _sentence_item(line):
    return 'the ' + line[4:] if line.startswith('The ') else line


def thanks_sentence(pages, about):
    """The thanks in one sentence for a document, ABOUT its link to About's credits."""
    names = [_sentence_item(line) for line in thanks(pages)]
    listed = '; '.join(names[:-1]) + '; and ' + names[-1] if len(names) > 1 else names[0]
    return ("The game's own credits (the title menu's Credits, then AmiWind; the full text is in "
            f'[About AmiWind]({about})) thank {listed}.')


PAGES_BLOCK = 'AMIWIND-CREDITS'
THANKS_BLOCK = 'CREDITS-THANKS'


def begin(name):
    return f'<!-- BEGIN GENERATED {name}: tools/credits_text.py render from {SOURCE}; do not edit by hand -->'


def end(name):
    return f'<!-- END GENERATED {name} -->'


def pages_block(pages):
    lines = [begin(PAGES_BLOCK), '',
             "The title menu's Credits opens a choice: Morrowind plays the original game's credits video, and AmiWind "
             'shows these pages, each line centred and wrapped to the screen.', '']
    for title, body in pages:
        lines += [f'### {title}', '', '```text', *body, '```', '']
    lines.append(end(PAGES_BLOCK))
    return lines


def thanks_block(pages, about):
    return [begin(THANKS_BLOCK), thanks_sentence(pages, about), end(THANKS_BLOCK)]


# the documents: (path, block name, the link from it to About's credits, the line the block goes after when it is new)
DOCUMENTS = (
    ('docs/ABOUT.md', PAGES_BLOCK, None, '## Credits in the game'),
    ('docs/LICENSING_AND_CREDITS.md', THANKS_BLOCK, 'ABOUT.md#credits-in-the-game', '**jtsiren** for positive'),
    ('README.md', THANKS_BLOCK, 'docs/ABOUT.md#credits-in-the-game', '**tohtoris** and **jvaltane**'),
)


def block_for(pages, name, about):
    return pages_block(pages) if name == PAGES_BLOCK else thanks_block(pages, about)


def _paragraph_end(lines, index):
    while index + 1 < len(lines) and lines[index + 1].strip():
        index += 1
    return index


def apply(text, pages, name, about, anchor):
    """TEXT with its NAME block made from PAGES: replaced where it is, else put after the paragraph holding ANCHOR."""
    lines = text.split('\n')
    block = block_for(pages, name, about)
    starts = [i for i, line in enumerate(lines) if line.startswith(f'<!-- BEGIN GENERATED {name}:')]
    ends = [i for i, line in enumerate(lines) if line == end(name)]
    if len(starts) > 1 or len(ends) > 1 or len(starts) != len(ends) or (starts and ends[0] < starts[0]):
        raise CreditsError(0, f'the {name} markers are not one pair')
    if starts:
        lines[starts[0]:ends[0] + 1] = block
    else:
        at = next((i for i, line in enumerate(lines) if anchor in line), None)
        if at is None:
            raise CreditsError(0, f'no line holding {anchor!r} to put the {name} block after')
        at = at if anchor.startswith('#') else _paragraph_end(lines, at)
        lines[at + 1:at + 1] = [''] + block
    return '\n'.join(lines)


def problems(root=ROOT, pages=None):
    """[problem]: every document whose block or creator line differs from the credits file."""
    root = Path(root)
    pages = pages if pages is not None else load(root / SOURCE)
    out = []
    made = creator(pages)
    for rel, name, about, anchor in DOCUMENTS:
        text = (root / rel).read_text(encoding='utf-8')
        try:
            if apply(text, pages, name, about, anchor) != text:
                out.append(f'{rel}: its {name} block differs from {SOURCE}: run python3 tools/credits_text.py render')
        except CreditsError as error:
            out.append(f'{rel}: {error}')
        if made not in text:
            out.append(f'{rel}: no creator line "{made}" (from the first page of {SOURCE})')
    return out


def render(root=ROOT):
    root = Path(root)
    pages = load(root / SOURCE)
    for rel, name, about, anchor in DOCUMENTS:
        path = root / rel
        text = path.read_text(encoding='utf-8')
        new = apply(text, pages, name, about, anchor)
        if new != text:
            with open(path, 'w', encoding='utf-8', newline='\n') as handle:
                handle.write(new)
            print(f'wrote {rel}')
    return problems(root, pages)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('command', nargs='?', default='show', choices=('show', 'render', 'check'))
    parser.add_argument('file', nargs='?', default=str(PUBLIC))
    args = parser.parse_args(argv)
    try:
        if args.command == 'show':
            for title, body in load(args.file):
                print(f'== {title} ({len(body)} lines)')
                for line in body:
                    print('  ' + line)
            return 0
        bad = render() if args.command == 'render' else problems()
    except CreditsError as error:
        print(f'{args.file}: refused: {error}')
        return 1
    for line in bad:
        print('FAIL ' + line)
    print('credits: %s' % ('FAILED' if bad else 'current'))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
