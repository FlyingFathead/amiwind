"""The changelog links every bug register entry it names.

The maintainer, 13 December 2026: the changelog no longer linked to the bugs. Entries named their register IDs as plain
text in brackets, such as "(DIALOGUE-HOVER-COLOURS-MISSING-73)", so a reader had to search the register by hand. Every
register ID in docs/CHANGELOG.md that has a page in docs/bugs is written as a link to that page; an ID inside inline code
or inside a link's own text or target counts as linked. This test fails on the unlinked form.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHANGELOG = ROOT / 'docs' / 'CHANGELOG.md'
BUGS = ROOT / 'docs' / 'bugs'
# an existing link, an image, or inline code: left as it is
KEEP = re.compile(r'!?\[[^\]]*\]\([^)]*\)|`[^`]*`')
ID = re.compile(r'(?<![\w/.\[-])([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{2,3})(?![\w-]|\.md|\]\()')


def unlinked(text):
    """Every register ID with a page that stands outside a link or inline code, as (line number, ID)."""
    out = []
    at = 0
    pieces = []
    for m in KEEP.finditer(text):
        pieces.append((at, text[at:m.start()]))
        at = m.end()
    pieces.append((at, text[at:]))
    for start, piece in pieces:
        for m in ID.finditer(piece):
            if (BUGS / (m.group(1) + '.md')).is_file():
                out.append((text.count('\n', 0, start + m.start()) + 1, m.group(1)))
    return out


def link_all(text):
    """The text with every unlinked register ID (with a page) written as a link to its page (docs/ relative)."""
    out = []
    at = 0
    for m in KEEP.finditer(text):
        out.append(_link(text[at:m.start()]))
        out.append(m.group(0))
        at = m.end()
    out.append(_link(text[at:]))
    return ''.join(out)


def _link(piece):
    return ID.sub(lambda m: '[%s](bugs/%s.md)' % (m.group(1), m.group(1))
                  if (BUGS / (m.group(1) + '.md')).is_file() else m.group(0), piece)


class ChangelogBugLinks(unittest.TestCase):
    def test_every_named_entry_is_linked(self):
        bare = unlinked(CHANGELOG.read_text(encoding='utf-8'))
        self.assertEqual(bare, [], 'register IDs named in docs/CHANGELOG.md without a link to their page '
                                   '(tests/test_changelog_bug_links.py link_all writes them): %s' % bare[:10])

    def test_the_check_fails_on_the_plain_form_and_passes_on_the_link(self):
        page = sorted(BUGS.glob('*-7[0-9].md'))[0].stem
        self.assertEqual(unlinked('- A fix. (%s)\n' % page), [(1, page)])
        self.assertEqual(unlinked('- A fix. ([%s](bugs/%s.md))\n' % (page, page)), [])
        self.assertEqual(unlinked('- A fix. `%s`\n' % page), [])
        self.assertEqual(link_all('- A fix. (%s)\n' % page), '- A fix. ([%s](bugs/%s.md))\n' % (page, page))
        self.assertEqual(unlinked('- NOT-A-REAL-ENTRY-99 stays plain\n'), [])


if __name__ == '__main__':
    unittest.main()
