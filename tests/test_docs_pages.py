# SPDX-License-Identifier: GPL-3.0-only
"""The kind of every public page (config/docs-pages.json) and the check that a page which says what the project is now
cannot fall behind unnoticed (tools/docs_pages.py): the real tree passes, and fixtures that must fail do."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'tools'))
import docs_pages  # noqa: E402


def stamp(version):
    return '_Last updated with AmiWind v%s (18 December 2026)._\n' % version


class Fixture:
    """A small tree: releases v0.0.1 to v0.0.3 as notes, one page of each kind, a tool and a test."""

    def __init__(self, test):
        self.tmp = tempfile.TemporaryDirectory(prefix='amiwind-docs-pages-test-')
        test.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for n in (1, 2, 3):
            self.put('docs/releases/notes/RELEASE-v0.0.%d.md' % n, '# Release %d\n\n' % n + stamp('0.0.%d' % n))
        self.put('docs/releases/notes/RELEASE-v0.0.4-dev1.md', '# A snapshot\n')
        self.put('README.md', '# Front\n\n' + stamp('0.0.3'))
        self.put('docs/STATE.md', '# State\n\n' + stamp('0.0.2'))
        self.put('docs/HOWTO.md', '# How\n\n' + stamp('0.0.1'))
        self.put('docs/TABLE.md', '# Table\n\n_Generated from data._\n')
        self.put('docs/history/OLD.md', '# Old\n')
        self.put('docs/OLDER.md', '# Older\n\nHistory: kept as it stood.\n')
        self.put('tools/make_table.py', '')
        self.put('tests/test_table.py', '')
        self.config = {
            'schema': 1,
            'kinds': {k: k for k in docs_pages.KINDS},
            'frozen_folders': ['docs/history/', 'docs/releases/'],
            'entries': [
                {'glob': 'docs/releases/notes/*.md', 'kind': 'history', 'group': 'the notes'},
                {'glob': 'docs/history/*.md', 'kind': 'history'},
                {'path': 'README.md', 'kind': 'current'},
                {'path': 'docs/STATE.md', 'kind': 'current'},
                {'path': 'docs/HOWTO.md', 'kind': 'reference'},
                {'path': 'docs/TABLE.md', 'kind': 'generated', 'tool': 'tools/make_table.py', 'check': 'test_table'},
                {'path': 'docs/OLDER.md', 'kind': 'history'},
            ],
        }
        self.save()

    def put(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding='utf-8', newline='\n')

    def save(self):
        self.put('config/docs-pages.json', json.dumps(self.config))

    def problems(self):
        return docs_pages.check(self.root)


class RealTreeTest(unittest.TestCase):
    def test_every_public_page_has_its_kind_and_no_current_page_is_stale(self):
        self.assertEqual(docs_pages.check(ROOT), [])

    def test_the_release_list_is_read_from_the_notes(self):
        rels = docs_pages.releases(ROOT)
        self.assertGreaterEqual(len(rels), 2)
        self.assertEqual(rels, sorted(rels))

    def test_the_project_state_page_is_current_and_the_old_one_is_history(self):
        doc = docs_pages.load(ROOT)
        kinds = {docs_pages.entry_of(doc, p)[0]['kind'] for p in ('docs/PROJECT_STATE.md',)}
        self.assertEqual(kinds, {'current'})
        self.assertEqual(docs_pages.entry_of(doc, 'docs/history/superseded/PROJECT_STATE_v0.0.69.md')[0]['kind'], 'history')

    def test_the_schema_file_names_every_field_an_entry_may_have(self):
        schema = json.loads((ROOT / 'config' / 'schemas' / 'docs-pages-1.json').read_text(encoding='utf-8'))
        fields = set(schema['$defs']['entry']['properties'])
        used = set()
        for e in docs_pages.load(ROOT)['entries']:
            used |= set(e)
        self.assertLessEqual(used, fields)
        self.assertEqual(set(schema['$defs']['entry']['properties']['kind']['enum']), set(docs_pages.KINDS))


class FixtureTest(unittest.TestCase):
    def test_the_fixture_tree_passes(self):
        self.assertEqual(Fixture(self).problems(), [])

    def test_an_unlisted_page_fails(self):
        f = Fixture(self)
        f.put('docs/NEW.md', '# New\n')
        self.assertTrue(any('docs/NEW.md' in p and 'no entry' in p for p in f.problems()), f.problems())

    def test_a_listed_page_that_is_gone_fails(self):
        f = Fixture(self)
        f.config['entries'].append({'path': 'docs/GONE.md', 'kind': 'reference'})
        f.save()
        self.assertTrue(any('docs/GONE.md' in p for p in f.problems()), f.problems())

    def test_a_stale_current_page_fails(self):
        f = Fixture(self)
        f.put('docs/STATE.md', '# State\n\n' + stamp('0.0.1'))   # the previous release is v0.0.2
        self.assertTrue(any('docs/STATE.md' in p and 'behind the previous release' in p for p in f.problems()), f.problems())

    def test_a_current_page_one_release_behind_passes_and_a_development_line_counts_by_its_version(self):
        f = Fixture(self)
        f.put('docs/STATE.md', '# State\n\n' + stamp('0.0.2-dev5'))
        self.assertEqual(f.problems(), [])
        f.put('docs/STATE.md', '# State\n\n' + stamp('0.0.4-dev1'))
        self.assertEqual(f.problems(), [])

    def test_a_current_page_that_names_the_wrong_newest_release_fails(self):
        f = Fixture(self)
        f.put('docs/STATE.md', '# State\n\n' + stamp('0.0.3') + '\n**Latest release:** v0.0.2, a title.\n')
        self.assertTrue(any('docs/STATE.md' in p and 'newest release' in p for p in f.problems()), f.problems())
        f.put('docs/STATE.md', '# State\n\n' + stamp('0.0.3') + '\nThe newest release is **v0.0.3: A title.**\n')
        self.assertEqual(f.problems(), [])
        f.put('docs/STATE.md', '# State\n\n' + stamp('0.0.3') + '\nAs of today the latest release is v0.0.1.\n')
        self.assertTrue(any('docs/STATE.md' in p and 'newest release' in p for p in f.problems()), f.problems())

    def test_a_current_page_without_the_line_fails(self):
        f = Fixture(self)
        f.put('docs/STATE.md', '# State\n')
        self.assertTrue(any('docs/STATE.md' in p and 'Last updated' in p for p in f.problems()), f.problems())

    def test_the_previous_release_follows_the_newest_note(self):
        f = Fixture(self)
        f.put('docs/releases/notes/RELEASE-v0.0.4.md', '# Release 4\n')
        # v0.0.4 is now the newest release, v0.0.3 the previous one: a page at v0.0.2 is two behind and fails
        self.assertTrue(any('docs/STATE.md' in p for p in f.problems()), f.problems())
        f.put('docs/STATE.md', '# State\n\n' + stamp('0.0.3'))
        self.assertEqual(f.problems(), [])

    def test_a_generated_page_whose_tool_is_gone_fails(self):
        f = Fixture(self)
        (f.root / 'tools' / 'make_table.py').unlink()
        self.assertTrue(any('make_table.py' in p and 'does not exist' in p for p in f.problems()), f.problems())

    def test_a_generated_page_whose_test_is_gone_fails(self):
        f = Fixture(self)
        (f.root / 'tests' / 'test_table.py').unlink()
        self.assertTrue(any('test_table' in p for p in f.problems()), f.problems())

    def test_a_generated_page_names_its_tool_and_its_test(self):
        f = Fixture(self)
        f.config['entries'][5] = {'path': 'docs/TABLE.md', 'kind': 'generated'}
        f.save()
        out = f.problems()
        self.assertTrue(any('names the tool' in p for p in out), out)
        self.assertTrue(any('test module' in p for p in out), out)

    def test_a_history_page_outside_a_folder_of_records_says_so_at_its_top(self):
        f = Fixture(self)
        f.put('docs/OLDER.md', '# Older\n\nSome text.\n')
        self.assertTrue(any('docs/OLDER.md' in p and 'history page' in p for p in f.problems()), f.problems())

    def test_a_page_in_two_entries_fails(self):
        f = Fixture(self)
        f.config['entries'].append({'path': 'docs/HOWTO.md', 'kind': 'reference'})
        f.save()
        self.assertTrue(any('listed 2 times' in p for p in f.problems()), f.problems())
        f = Fixture(self)
        f.config['entries'].append({'glob': 'docs/history/*.md', 'kind': 'reference'})
        f.save()
        self.assertTrue(any('matched by 2 globs' in p for p in f.problems()), f.problems())

    def test_a_listed_path_beats_a_glob(self):
        f = Fixture(self)
        f.put('docs/history/README.md', '# Index\n\n_Generated from data._\n')
        f.config['entries'].append({'path': 'docs/history/README.md', 'kind': 'generated', 'tool': 'tools/make_table.py',
                                    'check': 'test_table'})
        f.save()
        self.assertEqual(f.problems(), [])

    def test_a_glob_that_matches_nothing_fails(self):
        f = Fixture(self)
        f.config['entries'].append({'glob': 'docs/nothing/*.md', 'kind': 'reference'})
        f.save()
        self.assertTrue(any('matches no page' in p for p in f.problems()), f.problems())

    def test_a_wrong_kind_and_an_entry_with_both_path_and_glob_fail(self):
        f = Fixture(self)
        f.config['entries'].append({'path': 'docs/HOWTO.md', 'glob': 'docs/*.md', 'kind': 'stale'})
        f.save()
        out = f.problems()
        self.assertTrue(any('exactly one of path and glob' in p for p in out), out)
        self.assertTrue(any('kind must be one of' in p for p in out), out)

    def test_glob_matching(self):
        m = docs_pages.glob_match
        self.assertTrue(m('docs/history/**/*.md', 'docs/history/a/b.md'))
        self.assertTrue(m('docs/history/**/*.md', 'docs/history/b.md'))
        self.assertTrue(m('docs/bugs/*.md', 'docs/bugs/X.md'))
        self.assertFalse(m('docs/bugs/*.md', 'docs/bugs/sub/X.md'))
        self.assertFalse(m('docs/bugs/*.md', 'docs/bugsX/X.md'))


if __name__ == '__main__':
    unittest.main()
