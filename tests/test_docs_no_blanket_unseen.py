"""No public page of the current release line says in one sentence that nothing of a snapshot has been seen in play.

Whether a change has been seen in play is the bug tracker's own record (a closure step "confirmed in play"), change by
change. A blanket sentence such as "none of it seen in a running build yet" written before the builds ran goes false the
day a test session sees one change work, so the main page, the changelog's sections and the release notes of the line
being made may not carry one. The notes of earlier releases are history, written about their own snapshots, and are not
read here.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

BLANKET = [re.compile(p, re.I) for p in (
    r'none\s+of\s+it\s+(?:has\s+been\s+|is\s+)?seen',
    r'none\s+of\s+them\s+(?:has|have)\s+been\s+seen',
    r'none\s+of\s+(?:the|these|those)\s+changes\s+(?:is|are|has\s+been|have\s+been)\s+seen',
    r'nothing\s+in\s+it\s+has\s+been\s+seen',
)]


def line_base():
    """The release line being made, from VERSION: 0.0.73 for 0.0.73-dev9."""
    text = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
    return re.match(r'v?(\d+\.\d+\.\d+)', text).group(1)


def changelog_sections(text, base):
    """The changelog's own sections of the line (a heading '## vBASE...') and nothing else."""
    parts = re.split(r'(?m)^(?=## )', text)
    return [p for p in parts if p.startswith('## v%s' % base)]


def texts():
    base = line_base()
    out = [('README.md', (ROOT / 'README.md').read_text(encoding='utf-8'))]
    log = (ROOT / 'docs' / 'CHANGELOG.md').read_text(encoding='utf-8')
    for sec in changelog_sections(log, base):
        out.append(('docs/CHANGELOG.md: ' + sec.split('\n', 1)[0], sec))
    for p in sorted((ROOT / 'docs' / 'releases' / 'notes').glob('RELEASE-v%s*.md' % base)):
        out.append((str(p.relative_to(ROOT)), p.read_text(encoding='utf-8')))
    return out


def blanket_sentences(text):
    """Every blanket not-seen sentence in the text; line breaks inside a sentence do not hide it."""
    flat = re.sub(r'\s+', ' ', text)
    found = []
    for pat in BLANKET:
        for m in pat.finditer(flat):
            found.append(flat[max(0, m.start() - 40):m.end() + 40])
    return found


class BlanketUnseenTests(unittest.TestCase):
    def test_the_line_has_its_pages(self):
        names = [n for n, _ in texts()]
        self.assertIn('README.md', names)
        self.assertTrue(any(n.startswith('docs/CHANGELOG.md') for n in names))
        self.assertTrue(any('releases/notes/RELEASE-v' in n for n in names))

    def test_no_page_has_a_blanket_not_seen_sentence(self):
        bad = {}
        for name, text in texts():
            hits = blanket_sentences(text)
            if hits:
                bad[name] = hits
        self.assertEqual(bad, {}, 'a blanket not-seen sentence: say per change what the bug tracker shows (seen in play '
                                  'in a build, or not yet seen in play)')

    def test_the_detector_finds_each_wording(self):
        for text in ('none of it seen in a\nrunning build yet', 'None of them has been seen in a running build yet',
                     'None of the changes is seen in a running build yet.', 'Nothing in it has been seen in play'):
            self.assertTrue(blanket_sentences(text), text)

    def test_the_detector_leaves_a_per_change_line(self):
        for text in ('Not yet seen in play.', 'Seen in play in v0.0.73-dev9.',
                     'The other changes are made and tested but not yet seen in play.'):
            self.assertEqual(blanket_sentences(text), [], text)


if __name__ == '__main__':
    unittest.main()
