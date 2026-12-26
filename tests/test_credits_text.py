# SPDX-License-Identifier: GPL-3.0-only
"""The AmiWind credits pages (AMIWIND-CREDITS-PAGE-77): config/amiwind-credits.txt, read as the engine reads it
(tools/credits_text.py; the engine's own reader runs every case of CASES in tests/aga_menu_test.c through
tests/test_aga_native_source.py), its first page the maintainer's text word for word, the documents written from it,
and the image carrying it."""
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest
from unittest import mock

import build_aga
import credits_text
import release

ROOT = Path(__file__).resolve().parents[1]

# The first page as the maintainer approved it, line for line ('' an empty line). Its "/" in the Bethesda line is
# part of the line.
PAGE_ONE = [
    'AmiWind',
    '',
    'An unofficial Amiga port of Morrowind',
    'Created by FlyingFathead (Harry Horsperg)',
    'a.k.a. Horstator',
    '',
    'Project home page: github.com/FlyingFathead/amiwind',
    'Copyright (C) 2026 Harry Horsperg',
    '',
    "AmiWind's own code is free software under the GNU GPL v3",
    "Engine built on Quake, (C) id Software, under the GPL; with the AmiQuake authors' work",
    'Thanks to ChaosWhisperer and the SAKU community',
    'Morrowind (C) Bethesda Softworks / ZeniMax Media',
    '',
    'Not affiliated with or endorsed by Bethesda Softworks or ZeniMax',
    'The game data comes from your own copy of Morrowind',
]
THANKED = ['ChaosWhisperer and the SAKU community (Finnish Amiga Users Group)', 'The OpenMW project',
           'UESP, the Unofficial Elder Scrolls Pages', 'The beta testers']

_BIG = b'AWCR1\n== One\n' + (b'x' * 99 + b'\n') * 82
_LIMIT = b'AWCR1\n== One\n' + (b'x' * 99 + b'\n') * 81 + b'y' * 78 + b'\n'
# Files and the verdict both readers give: 'refuse', or ('accept', the tabs drawn as the native test notes them, the
# first row drawn).
CASES = {
    'crlf': (b'AWCR1\r\n# a comment\r\n\r\n== One\r\nalpha\r\n\r\n\r\n== Two\r\nbeta\r\n', ('accept', 'One|Two|', 'alpha')),
    'no-final-line-end': (b'AWCR1\n== One\nalpha', ('accept', 'One|', 'alpha')),
    'empty-lines-kept-inside': (b'AWCR1\n== One\n\nalpha\n\n\n', ('accept', 'One|', 'alpha')),
    'title-31': (b'AWCR1\n== ' + b'T' * 31 + b'\nalpha\n', ('accept', 'T' * 31 + '|', 'alpha')),
    'at-the-size-limit': (_LIMIT, ('accept', 'One|', 'xxxx')),
    'magic': (b'AWCR2\n== One\nalpha\n', 'refuse'),
    'bare-carriage-return': (b'AWCR1\n== One\nal\rpha\n', 'refuse'),
    'tab': (b'AWCR1\n== One\nal\tpha\n', 'refuse'),
    'not-ascii': (b'AWCR1\n== One\nal\xe9pha\n', 'refuse'),
    'text-before-the-pages': (b'AWCR1\nhello\n== One\nalpha\n', 'refuse'),
    'three-pages': (b'AWCR1\n== One\nalpha\n== Two\nbeta\n== Three\ngamma\n', 'refuse'),
    'empty-page': (b'AWCR1\n== One\n\n\n== Two\nbeta\n', 'refuse'),
    'empty-last-page': (b'AWCR1\n== One\nalpha\n== Two\n\n', 'refuse'),
    'no-page': (b'AWCR1\n# only a comment\n', 'refuse'),
    'empty-title': (b'AWCR1\n== \nalpha\n', 'refuse'),
    'title-32': (b'AWCR1\n== ' + b'T' * 32 + b'\nalpha\n', 'refuse'),
    'over-the-size-limit': (_BIG, 'refuse'),
    'empty-file': (b'', 'refuse'),
}


def native_argument_sets(folder):
    """The argument sets of tests/aga_menu_test.c: the shipped file, no file, and every case written into FOLDER."""
    sets = [[str(ROOT / 'config' / 'amiwind-credits.txt')], ['missing']]
    for name, (raw, verdict) in CASES.items():
        path = Path(folder) / f'{name}.txt'
        path.write_bytes(raw)
        sets.append(['case', str(path), 'refuse'] if verdict == 'refuse' else ['case', str(path), *verdict])
    return sets


class CreditsFile(unittest.TestCase):
    def setUp(self):
        self.pages = credits_text.load()

    def test_first_page_is_the_approved_text(self):
        self.assertEqual(self.pages[0][0], 'AmiWind')
        self.assertEqual(self.pages[0][1], PAGE_ONE)

    def test_second_page_lists_the_licences_and_the_thanks(self):
        self.assertEqual(len(self.pages), 2)
        title, body = self.pages[1]
        self.assertEqual(title, 'Based on and thanks')
        self.assertEqual(credits_text.thanks(self.pages), THANKED)
        text = '\n'.join(body)
        licensing = (ROOT / 'docs' / 'LICENSING_AND_CREDITS.md').read_text(encoding='utf-8')
        # every licence and notice the licensing page names, and its upstreams
        for words in ('GNU GPL v3 only', 'GNU GPL v2 or later', 'Quake by id Software', 'Peter McGavin', 'NovaCoder',
                      'Stephen Leary', 'meshoptimizer 1.3 by Arseny Kapoulkine: MIT', 'OpenMW (GNU GPL v3)',
                      'LICENSE (GNU GPL v3)', 'engine/aga/COPYING (GNU GPL v2)', 'ericw-tools 0.18.1',
                      'fast-simplification 0.2.0 (MIT)', 'SciPy and NumPy (BSD)', 'PyFFI', 'DejaVu Sans Mono',
                      'not endorsed by Bethesda/ZeniMax, id Software, Commodore, Cloanto or OpenMW',
                      'Quake is a trademark of id Software', 'Jeremy Soule', 'Timo Heimonen'):
            self.assertIn(words, text)
        for upstream in ('meshoptimizer', 'PyFFI', 'ericw-tools', 'fast-simplification', 'DejaVu Sans Mono',
                         'Timo Heimonen', 'Jeremy Soule'):
            self.assertIn(upstream, licensing)
        self.assertTrue((ROOT / 'engine' / 'aga' / 'COPYING').read_text(encoding='utf-8').lstrip()
                        .startswith('GNU GENERAL PUBLIC LICENSE'))
        self.assertIn('Version 3', (ROOT / 'LICENSE').read_text(encoding='utf-8')[:200])

    def test_no_tester_is_named(self):
        """The beta testers are thanked as that; none of the names the front page's thanks credits is in the pages."""
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        paragraph = readme[readme.index('Thanks to: '):]
        paragraph = paragraph[:paragraph.index('\n\n')]
        names = set(re.findall(r'\*\*([^*]+)\*\*', paragraph)) - {'ChaosWhisperer'}
        self.assertTrue(names)
        raw = (ROOT / 'config' / 'amiwind-credits.txt').read_text(encoding='ascii')
        for name in names:
            self.assertNotIn(name, raw)

    def test_both_readers_give_each_case_its_verdict(self):
        for name, (raw, verdict) in CASES.items():
            with self.subTest(case=name):
                if verdict == 'refuse':
                    with self.assertRaises(credits_text.CreditsError):
                        credits_text.parse(raw)
                else:
                    pages = credits_text.parse(raw)
                    self.assertEqual(''.join(title + '|' for title, _ in pages), verdict[1])
                    first = next(line for line in pages[0][1] if line)
                    self.assertTrue(first.startswith(verdict[2]))
        self.assertEqual(len(_LIMIT), credits_text.FILE_LIMIT)
        self.assertEqual(len(_BIG), credits_text.FILE_LIMIT + 21)

    def test_the_builder_refuses_a_line_over_200_characters(self):
        credits_text.parse(b'AWCR1\n== One\n' + b'x' * 200 + b'\n')
        with self.assertRaises(credits_text.CreditsError) as caught:
            credits_text.parse(b'AWCR1\n== One\n' + b'x' * 201 + b'\n')
        self.assertEqual(caught.exception.line, 3)

    def test_the_engine_limits_are_the_module_s(self):
        source = (ROOT / 'engine' / 'aga' / 'src' / 'aw_menu.c').read_text(encoding='utf-8')
        for macro, value in (('CREDITS_FILE', '"amiwind-credits.txt"'), ('CREDITS_MAGIC', f'"{credits_text.MAGIC}"'),
                             ('CREDITS_BYTES', str(credits_text.FILE_LIMIT)),
                             ('CREDITS_PAGES', str(credits_text.PAGES_MAX)),
                             ('CREDITS_TITLE', str(credits_text.TITLE_LIMIT))):
            self.assertIn(f'#define {macro} {value}\n', source)


class CreditsDocuments(unittest.TestCase):
    def test_the_documents_agree_with_the_file(self):
        self.assertEqual(credits_text.problems(), [])
        about = (ROOT / 'docs' / 'ABOUT.md').read_text(encoding='utf-8')
        self.assertIn('## Credits in the game', about)
        for line in PAGE_ONE:
            self.assertIn(line, about)
        sentence = ("thank ChaosWhisperer and the SAKU community (Finnish Amiga Users Group); the OpenMW project; UESP, "
                    'the Unofficial Elder Scrolls Pages; and the beta testers.')
        for rel in ('README.md', 'docs/LICENSING_AND_CREDITS.md'):
            self.assertIn(sentence, (ROOT / rel).read_text(encoding='utf-8'))
        self.assertIn('Created by **FlyingFathead a.k.a. Horstator**', about)

    def _copy(self, tmp):
        root = Path(tmp)
        for rel in ('README.md', 'docs/ABOUT.md', 'docs/LICENSING_AND_CREDITS.md', 'config/amiwind-credits.txt'):
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, root / rel)
        return root

    def test_a_document_that_differs_fails_and_render_writes_it_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._copy(tmp)
            about = root / 'docs' / 'ABOUT.md'
            about.write_text(about.read_text(encoding='utf-8').replace('a.k.a. Horstator\n', 'a.k.a. Someone\n', 1),
                             encoding='utf-8')
            readme = root / 'README.md'
            readme.write_text(readme.read_text(encoding='utf-8').replace('; and the beta testers.', '.'),
                              encoding='utf-8')
            bad = credits_text.problems(root)
            self.assertEqual(len(bad), 2, bad)
            self.assertTrue(bad[0].startswith('docs/ABOUT.md: its AMIWIND-CREDITS block differs'))
            self.assertTrue(bad[1].startswith('README.md: its CREDITS-THANKS block differs'))
            with mock.patch('builtins.print'):
                self.assertEqual(credits_text.render(root), [])
            self.assertEqual(credits_text.problems(root), [])
            for rel in ('README.md', 'docs/ABOUT.md', 'docs/LICENSING_AND_CREDITS.md'):
                self.assertEqual((root / rel).read_bytes(), (ROOT / rel).read_bytes())

    def test_a_changed_file_makes_the_documents_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._copy(tmp)
            source = root / 'config' / 'amiwind-credits.txt'
            source.write_bytes(source.read_bytes().replace(b'The beta testers\n', b'The beta testers and players\n'))
            bad = credits_text.problems(root)
            self.assertEqual(len(bad), 3, bad)   # About's pages and both thanks sentences

    def test_a_creator_line_that_differs_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._copy(tmp)
            licensing = root / 'docs' / 'LICENSING_AND_CREDITS.md'
            licensing.write_text(licensing.read_text(encoding='utf-8').replace(
                'Created by **FlyingFathead a.k.a. Horstator**', 'Created by **FlyingFathead**'), encoding='utf-8')
            self.assertEqual(credits_text.problems(root), [
                'docs/LICENSING_AND_CREDITS.md: no creator line "Created by **FlyingFathead a.k.a. Horstator**" '
                '(from the first page of config/amiwind-credits.txt)'])


class CreditsInTheImage(unittest.TestCase):
    def test_the_image_carries_the_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            receipt = build_aga.stage_debug_catalogues(Path(tmp))
            self.assertIn('amiwind-credits.txt', receipt)
            self.assertEqual((Path(tmp) / 'amiwind-credits.txt').read_bytes(),
                             (ROOT / 'config' / 'amiwind-credits.txt').read_bytes())

    def test_the_builder_stops_on_a_refused_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / 'config', root / 'config')
            (root / 'config' / 'amiwind-credits.txt').write_bytes(b'AWCR1\n== One\n\n')
            with mock.patch.object(build_aga, 'ROOT', root), self.assertRaises(ValueError) as caught:
                build_aga.stage_debug_catalogues(root / 'out')
            self.assertIn('Invalid credits', str(caught.exception))

    def test_the_release_lists_the_files(self):
        self.assertIn('config/amiwind-credits.txt', release.DEBUG_CATALOGUES)
        listed = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        for rel in ('config/amiwind-credits.txt', 'tools/credits_text.py', 'tests/test_credits_text.py'):
            self.assertIn(rel, listed)


if __name__ == '__main__':
    unittest.main()
