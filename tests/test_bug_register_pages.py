# SPDX-License-Identifier: GPL-3.0-only
"""Every register entry has its report page, made by the tool (TRACKER-ENTRIES-WITHOUT-PAGES-67).

tools/bug_register.py: `add` and `render` create docs/bugs/<ID>.md for every entry that lacks one (the title line;
the facts, the timeline and the category are rendered from bugs.json) and list it in tools/release-files.json;
`check` fails every entry without a page and every page missing from that list. Archived entries are covered the
same way, and `check` also names an ID whose page docs/BUGS.md does not link."""
import json
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import bug_register as R  # noqa: E402


def entry(identifier, title='A title', report=None, found='v0.0.67-dev3', **extra):
    b = {'id': identifier, 'title': title, 'state': 'open', 'fixed_in': None, 'owner_accepted': None,
         'status': 'Reported.', 'report': report, 'found_in': found}
    b.update(extra)
    return b


class PageTests(unittest.TestCase):
    def test_check_names_every_live_entry_without_a_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            pages = Path(tmp)
            (pages / 'HAS-PAGE-67.md').write_text('# HAS-PAGE-67: t\n', encoding='utf-8')
            bugs = [entry('HAS-PAGE-67', report='bugs/HAS-PAGE-67.md'), entry('NO-PAGE-67'),
                    entry('LOST-PAGE-67', report='bugs/LOST-PAGE-67.md')]
            problems = R.page_problems(bugs, pages)
            self.assertEqual(len(problems), 2)
            self.assertTrue(problems[0].startswith('NO-PAGE-67: no report page'))
            self.assertTrue(problems[1].startswith('LOST-PAGE-67: report page missing'))
            (pages / 'NO-PAGE-67.md').write_text('# NO-PAGE-67: t\n', encoding='utf-8')
            self.assertIn('the file exists', R.page_problems(bugs, pages)[0])

    def test_ensure_pages_makes_the_page_and_links_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            pages = Path(tmp)
            bugs = [entry('NEW-ONE-67', title='Something broke'), entry('KEEP-ONE-67')]
            (pages / 'KEEP-ONE-67.md').write_text('# KEEP-ONE-67: A title\n\nHand text.\n', encoding='utf-8')
            self.assertEqual(R.ensure_pages(bugs, pages), ['NEW-ONE-67'])
            self.assertEqual((pages / 'NEW-ONE-67.md').read_text(encoding='utf-8'), '# NEW-ONE-67: Something broke\n')
            self.assertEqual([b['report'] for b in bugs], ['bugs/NEW-ONE-67.md', 'bugs/KEEP-ONE-67.md'])
            self.assertIn('Hand text.', (pages / 'KEEP-ONE-67.md').read_text(encoding='utf-8'))
            self.assertEqual(R.page_problems(bugs, pages), [])
            self.assertEqual(R.ensure_pages(bugs, pages), [], 'a second run made pages again')

    def test_render_fills_a_made_page(self):
        b = entry('FILL-IT-67', title='Page to fill', reproduction='always', reported_by='owner',
                  found_date='2026-11-19', where='somewhere', duplicate_of=None, persists_in=['v0.0.67-dev3'],
                  severity='low', severity_reason='Cosmetic.', family=None, related=[],
                  history=[{'at': '2026-11-19', 'note': 'The cause was found.'}])
        with tempfile.TemporaryDirectory() as tmp:
            R.ensure_pages([b], Path(tmp))
            text = (Path(tmp) / 'FILL-IT-67.md').read_text(encoding='utf-8')
            out = R.rendered_page(text, b, [b], {b['id']: b}, {})
            self.assertTrue(out.startswith('# FILL-IT-67: Page to fill\n'))
            self.assertIn(R.FACTS_BEGIN, out)
            self.assertIn('## Timeline', out)
            self.assertEqual(R.rendered_page(out, b, [b], {b['id']: b}, {}), out)

    def test_list_pages_puts_each_page_in_its_sorted_place(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'tools').mkdir()
            start = ['README.md', 'docs/bugs/A-1.md', 'docs/bugs/C-3.md', 'docs/bugs/archive/x.json', 'tools/y.py']
            (root / 'tools' / 'release-files.json').write_text(json.dumps(start, indent=2) + '\n', encoding='utf-8')
            bugs = [entry('B-2', report='bugs/B-2.md'), entry('D-4', report='bugs/D-4.md'),
                    entry('A-1', report='bugs/A-1.md'), entry('E-5')]
            self.assertEqual(R.list_pages(bugs, root), ['docs/bugs/B-2.md', 'docs/bugs/D-4.md'])
            got = json.loads((root / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
            self.assertEqual(got, ['README.md', 'docs/bugs/A-1.md', 'docs/bugs/B-2.md', 'docs/bugs/C-3.md',
                                   'docs/bugs/D-4.md', 'docs/bugs/archive/x.json', 'tools/y.py'])
            self.assertEqual(R.unshipped_pages(bugs, root), [])
            self.assertEqual(R.list_pages(bugs, root), [], 'a second run listed again')

    def test_list_pages_keeps_the_lists_own_indent_and_line_ending(self):
        """REGISTER-LIST-PAGES-REINDENT-72: the list in the one-space form was written back with an indent of two, so
        one page added changed all 6,777 lines and blocked a merge. A page added is one added line, in any form."""
        start = ['README.md', 'docs/bugs/A-1.md', 'docs/bugs/C-3.md', 'tools/y.py']
        after = ['README.md', 'docs/bugs/A-1.md', 'docs/bugs/B-2.md', 'docs/bugs/C-3.md', 'tools/y.py']
        bugs = [entry('B-2', report='bugs/B-2.md'), entry('A-1', report='bugs/A-1.md')]
        for indent, newline in ((1, '\n'), (2, '\n'), ('\t', '\n'), (1, '\r\n')):
            with self.subTest(indent=indent, newline=newline), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / 'tools').mkdir()
                listing = root / 'tools' / 'release-files.json'
                old = json.dumps(start, indent=indent).replace('\n', newline) + newline
                listing.write_bytes(old.encode('utf-8'))
                self.assertEqual(R.list_pages(bugs, root), ['docs/bugs/B-2.md'])
                new = listing.read_bytes().decode('utf-8')
                self.assertEqual(new, json.dumps(after, indent=indent).replace('\n', newline) + newline)
                old_lines, new_lines = old.split(newline), new.split(newline)
                self.assertEqual(len(new_lines), len(old_lines) + 1)
                added = [i for i, line in enumerate(new_lines) if line not in old_lines]
                self.assertEqual(len(added), 1, 'more than the one page line changed')
                self.assertEqual(new_lines[:added[0]] + new_lines[added[0] + 1:], old_lines)
        self.assertEqual(R.list_layout('[\n "a",\n "b"\n]\n'), (' ', '\n'))
        self.assertEqual(R.list_layout('[\r\n  "a"\r\n]\r\n'), ('  ', '\r\n'))
        self.assertEqual(R.list_layout('[]\n'), (' ', '\n'))

    def test_the_repositorys_own_list_is_written_back_byte_for_byte(self):
        """The list's own form is what list_pages writes: its text, read and dumped again in its own layout, is the same
        bytes, so a page added there is one added line (REGISTER-LIST-PAGES-REINDENT-72)."""
        text = (ROOT / 'tools' / 'release-files.json').read_bytes().decode('utf-8')
        indent, newline = R.list_layout(text)
        body = json.dumps(json.loads(text), indent=indent)
        self.assertEqual((body.replace('\n', newline) if newline != '\n' else body) + newline, text)

    def test_the_commands_wire_it_in(self):
        source = (ROOT / 'tools' / 'bug_register.py').read_text(encoding='utf-8')
        self.assertIn('made = ensure_pages(bugs, only=scope)', source)
        self.assertIn('for path in list_pages(bugs):', source)
        self.assertIn("missing = page_problems(bugs, only=scope) + ", source)
        self.assertIn('missing += link_problems(bugs, only=scope)', source)

    def test_every_entry_of_the_register_has_its_page(self):
        bugs = R.load()
        self.assertEqual(R.page_problems(bugs), [])
        self.assertEqual(R.unshipped_pages(bugs), [])


def archived(**extra):
    """An entry the register rotates into an archive file: fixed, first found long ago, no report page."""
    b = entry('OLD-FIXED-32', title='Old fault', found='v0.0.32', state='fixed', fixed_in='v0.0.33', status='Fixed.')
    b.update(extra)
    return b


class ArchivedPageTests(unittest.TestCase):
    """The page of an archived entry, on a small register in a folder of its own."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pages = self.root / 'docs' / 'bugs'
        self.pages.mkdir(parents=True)
        (self.root / 'tools').mkdir()
        self.listing = self.root / 'tools' / 'release-files.json'
        self.listing.write_text(json.dumps(['docs/BUGS.md'], indent=1) + '\n', encoding='utf-8')
        self.bug = archived()
        self.assertTrue(R.split([self.bug])[1], 'the entry must be an archived one')

    def render(self):
        """The page steps of `render`: make the pages, list them, fill them; the index links what has a page."""
        made = R.ensure_pages([self.bug], self.pages)
        R.list_pages([self.bug], self.root)
        if self.bug['report']:
            page = self.pages / (self.bug['id'] + '.md')
            page.write_text(R.rendered_page(page.read_text(encoding='utf-8'), self.bug, [self.bug],
                                            {self.bug['id']: self.bug}, {}), encoding='utf-8')
        return made, '| %s |\n' % R.link(self.bug)

    def test_an_archived_entry_without_a_report_gets_its_page(self):
        self.assertEqual(len(R.page_problems([self.bug], self.pages)), 1)
        made, _ = self.render()
        self.assertEqual(made, ['OLD-FIXED-32'])
        self.assertEqual(self.bug['report'], 'bugs/OLD-FIXED-32.md')
        text = (self.pages / 'OLD-FIXED-32.md').read_text(encoding='utf-8')
        self.assertTrue(text.startswith('# OLD-FIXED-32: Old fault\n'))
        self.assertIn(R.FACTS_BEGIN, text)
        self.assertEqual(R.page_problems([self.bug], self.pages), [])

    def test_a_deleted_archived_page_is_named(self):
        _, index = self.render()
        (self.pages / 'OLD-FIXED-32.md').rename(self.root / 'moved-out.md')
        problems = R.page_problems([self.bug], self.pages)
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith('OLD-FIXED-32: report page missing'), problems)

    def test_a_page_whose_index_link_is_gone_is_named(self):
        _, index = self.render()
        self.assertEqual(R.link_problems([self.bug], index, self.pages), [])
        problems = R.link_problems([self.bug], '| OLD-FIXED-32 |\n', self.pages)
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith('OLD-FIXED-32: docs/BUGS.md does not link'), problems)

    def test_a_link_without_an_entry_is_named(self):
        _, index = self.render()
        (self.pages / 'OLD-FIXED-32.md').write_text('[a](GONE-ONE-31.md) [readme](README.md)\n', encoding='utf-8')
        problems = R.link_problems([self.bug], index + '[GONE-TWO-31](bugs/GONE-TWO-31.md)\n', self.pages)
        self.assertEqual([p.split(':')[0] for p in problems], ['GONE-TWO-31', 'GONE-ONE-31'])

    def test_the_index_points_to_a_page_only_when_it_holds_the_whole_status(self):
        # a closed entry: its page does not take the status text by itself
        self.bug.update(state='closed', status='Closed after a long hunt. ' + 'word ' * 100)
        self.render()
        page = self.pages / 'OLD-FIXED-32.md'
        with mock.patch.object(R, 'REGISTER', self.root / 'docs' / 'BUGS.md'):
            cell = R.status_cell(self.bug)
            self.assertTrue(cell.endswith('(more in the register data)'), cell)
            self.assertNotIn(self.bug['status'], page.read_text(encoding='utf-8'))
            cut_only = page.read_text(encoding='utf-8') + self.bug['status'][:300]
            self.assertTrue(R.status_cell(self.bug, cut_only).endswith('(more in the register data)'))
            page.write_text(page.read_text(encoding='utf-8') + self.bug['status'] + '\n', encoding='utf-8')
            self.assertTrue(R.status_cell(self.bug).endswith('(more on its page)'))

    def test_a_second_render_changes_no_byte_and_makes_no_second_page(self):
        self.render()
        before = {p.name: p.read_bytes() for p in self.pages.iterdir()}
        listed = self.listing.read_bytes()
        made, _ = self.render()
        self.assertEqual(made, [])
        self.assertEqual(sorted(before), ['OLD-FIXED-32.md'])
        self.assertEqual({p.name: p.read_bytes() for p in self.pages.iterdir()}, before)
        self.assertEqual(self.listing.read_bytes(), listed)

    def test_the_release_list_holds_the_page_after_the_render(self):
        self.render()
        files = json.loads(self.listing.read_text(encoding='utf-8'))
        self.assertIn('docs/bugs/OLD-FIXED-32.md', files)
        self.assertEqual(R.unshipped_pages([self.bug], self.root), [])

    # ACTOR-AMBIENT-STALE-EDICT-57 as its archived row stands: a check in the status text, no typed step
    ACCOUNT = ('Fixed in v0.0.57-dev2 (05ae7f1e): checked in game on run 2026_10_30_v0.0.57-dev2_full-dev2_d725e23 at '
               '32 MB Fast, FS-UAE JIT: teleports Seyda Neen to the Ascadian Isles (vf1017) and back load without a '
               'crash; 35 actors registered across the maps.')

    def page_text(self, **fields):
        self.bug.update(fields)
        self.render()
        return (self.pages / (self.bug['id'] + '.md')).read_text(encoding='utf-8')

    def test_an_account_in_the_status_text_is_not_called_unrecorded_and_is_on_the_page(self):
        text = self.page_text(id='ACTOR-AMBIENT-STALE-EDICT-57', state='fixed', fixed_in='v0.0.57-dev2',
                              found_in='v0.0.57-dev1', status=self.ACCOUNT)
        self.assertNotIn('no check of the fix is recorded.', text)
        self.assertIn('no check of the fix is recorded as a step of its own. The account written at the time stands in '
                      'the status text, on this page.', text)
        self.assertEqual(text.count(self.ACCOUNT), 1)
        self.assertTrue(R.status_cell(self.bug, text).endswith('(more on its page)'))
        self.render()
        self.assertEqual((self.pages / (self.bug['id'] + '.md')).read_text(encoding='utf-8'), text)

    def test_an_entry_with_no_account_at_all_says_no_check_is_recorded(self):
        text = self.page_text(state='fixed', status='')
        self.assertIn('no check of the fix is recorded.', text)
        self.assertNotIn(R.ACCOUNT_BEGIN, text)
        self.render()
        self.assertEqual((self.pages / 'OLD-FIXED-32.md').read_text(encoding='utf-8'), text)

    def test_an_account_the_page_holds_already_is_not_repeated(self):
        self.render()
        page = self.pages / 'OLD-FIXED-32.md'
        page.write_text(page.read_text(encoding='utf-8') + '\n' + self.ACCOUNT + '\n', encoding='utf-8')
        text = self.page_text(state='fixed', status=self.ACCOUNT)
        self.assertEqual(text.count(self.ACCOUNT), 1)
        self.assertNotIn(R.ACCOUNT_BEGIN, text)
        self.assertIn('in the status text, on this page.', text)

    def test_a_live_entry_names_the_file_that_holds_its_account(self):
        b = entry('NEW-FIXED-79', state='fixed', found='v0.0.79-dev3', fixed_in='v0.0.79-dev3', status=self.ACCOUNT)
        self.assertIn('in the status text, in `docs/bugs/bugs.json`.', R.reason_text(b))

    def test_links_and_angle_brackets_of_an_account_work_from_the_page(self):
        shown = R.account_text('1. Read <model>.anm, `<kept>`. [Record](bugs/A-01.md), [all](BUGS.md#x), '
                               '[old](history/b.md), [out](https://example.org/).')
        self.assertEqual(shown, '1\\. Read &lt;model>.anm, `<kept>`. [Record](A-01.md), [all](../BUGS.md#x), '
                                '[old](../history/b.md), [out](https://example.org/).')


if __name__ == '__main__':
    unittest.main()
