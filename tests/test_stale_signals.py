# SPDX-License-Identifier: GPL-3.0-only
"""tools/stale_signals.py: the signals of the register's stale entries, read from a small register in a throwaway git
repository: a code name that still exists, one that vanished, a duplicate pair, an entry with no code names, the
commits since the last look, the work items and macros that name an entry, and the page's SHA-256."""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import stale_signals as S  # noqa: E402

FACTS = dict(state='open', fixed_in=None, owner_accepted=None, reported_by='test', found_date='2026-10-01',
             found_in='v0.0.1', reproduction='always', duplicate_of=None, persists_in=['v0.0.1'], severity='low',
             severity_reason='A test entry.', family='game-logic', related=[], feature='tooling')
RELEASES = (('v0.0.1', '1 October 2026'), ('v0.0.2', '2 October 2026'), ('v0.0.3', '3 October 2026'),
            ('v0.0.4', '4 October 2026'))


def entry(bug_id, title, where, **kw):
    b = dict(id=bug_id, title=title, where=where, status='Open.', report='bugs/%s.md' % bug_id)
    b.update(FACTS)
    b.update(kw)
    return b


ENTRIES = [
    entry('FIX-KEPT-01', 'The kept helper returns the wrong count', 'tools/kept.py kept_helper'),
    entry('FIX-GONE-02', 'The retired helper writes a stray file', 'tools/gone.py gone_helper'),
    entry('FIX-LAMP-03', 'The hall lamp flickers at night in the tower', 'in play'),
    entry('FIX-LAMP-04', 'The hall lamp flickers at night in the tower again', 'in play'),
    entry('FIX-PLAIN-05', 'Something about a door', 'in play'),
    # names that this history never held (another project's code): outside, never vanished
    entry('FIX-OUTSIDE-07', 'Another project logger fills the disk', 'tools/never.py never_helper'),
    # seen in the newest release: open, not stale
    entry('FIX-NEW-06', 'A new fault', 'in play', found_date='2026-10-04', found_in='v0.0.4', persists_in=['v0.0.4']),
]


# The signals are read from a git history (tools/stale_signals.py), so the module needs git; the gate's test image has
# none (its skips are listed with this reason in the gate's skip allowlist) and the hosted CI runs them.
@unittest.skipUnless(shutil.which('git'), 'no git in this image: the stale signals are read from a git history')
class StaleSignalsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        repo = cls.repo = Path(cls.tmp.name) / 'repo'
        (repo / 'tools').mkdir(parents=True)
        (repo / 'docs' / 'bugs').mkdir(parents=True)
        (repo / 'docs' / 'releases' / 'notes').mkdir(parents=True)
        (repo / 'config').mkdir()
        (repo / 'tests' / 'macros' / 'mechanics' / 'tooling').mkdir(parents=True)
        (repo / 'tools' / 'kept.py').write_text('def kept_helper():\n    return 1\n', encoding='utf-8')
        (repo / 'tools' / 'gone.py').write_text('def gone_helper():\n    return 0\n', encoding='utf-8')
        (repo / 'docs' / 'bugs' / 'bugs.json').write_text(json.dumps(ENTRIES, indent=1), encoding='utf-8')
        for b in ENTRIES:
            (repo / 'docs' / b['report']).write_text('# %s: %s\n' % (b['id'], b['title']), encoding='utf-8')
        for v, day in RELEASES:
            (repo / 'docs' / 'releases' / 'notes' / ('RELEASE-%s.md' % v)).write_text(
                '# AmiWind %s\n\nRelease, %s.\n' % (v, day), encoding='utf-8')
        (repo / 'config' / 'debug-commands.txt').write_text('# Group|debug words|handler|help\nTEST|hud|h|x\n',
                                                             encoding='utf-8')
        (repo / 'tests' / 'macros' / 'mechanics' / 'tooling' / 'kept_count.awdbg').write_text(
            '#% macro 1\n#% feature: tooling\n#% register: FIX-KEPT-01\n#% end\n', encoding='utf-8')
        cls.git('init', '-q')
        cls.git('add', '-A')
        cls.git('commit', '-q', '-m', 'The first state', date='2026-09-30T12:00:00')
        # after the entries' last look (1 October): the kept helper changes, the retired one moves away rewritten
        (repo / 'tools' / 'kept.py').write_text('def kept_helper():\n    return 2\n', encoding='utf-8')
        (repo / 'tools' / 'gone.py').rename(repo / 'tools' / 'moved.py')
        (repo / 'tools' / 'moved.py').write_text('def other_helper():\n    return 0\n', encoding='utf-8')
        cls.git('add', '-A')
        cls.git('commit', '-q', '-m', 'Kept: the right count (FIX-KEPT-01)', date='2026-10-05T12:00:00')
        # a register commit names an entry but changes only its page: it is no sign of a fix
        (repo / 'docs' / 'bugs' / 'FIX-PLAIN-05.md').write_text('# FIX-PLAIN-05: Something about a door\n\nA step.\n',
                                                                 encoding='utf-8')
        cls.git('commit', '-q', '-a', '-m', 'Bug pages: a step on FIX-PLAIN-05', date='2026-10-06T12:00:00')
        work = Path(cls.tmp.name) / 'worklist.json'
        work.write_text(json.dumps({'schema': 2, 'items': [
            {'id': 'GONE-HELPER-01', 'state': 'done', 'register': ['FIX-GONE-02'], 'public': 'Retired.'},
            {'id': 'LAMP-PARITY-SWEEP-01', 'state': 'open', 'register': ['FIX-LAMP-03', 'FIX-LAMP-04']}]}),
            encoding='utf-8')
        with redirect_stdout(io.StringIO()):
            cls.doc = S.collect(root=repo, ref='HEAD', todo_files=[str(work)], today='2026-10-10')

    @classmethod
    def git(cls, *args, date=None):
        env = dict(os.environ, GIT_AUTHOR_NAME='test', GIT_AUTHOR_EMAIL='test@example.invalid',
                   GIT_COMMITTER_NAME='test', GIT_COMMITTER_EMAIL='test@example.invalid')
        for k in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE'):
            env.pop(k, None)
        if date:
            env.update(GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
        subprocess.run(['git', '-C', str(cls.repo), '-c', 'commit.gpgsign=false'] + list(args), check=True, env=env,
                       stdout=subprocess.DEVNULL)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def e(self, bug_id):
        return self.doc['entries'][bug_id]

    def test_the_stale_entries_alone_are_taken(self):
        self.assertEqual(sorted(self.doc['entries']), ['FIX-GONE-02', 'FIX-KEPT-01', 'FIX-LAMP-03', 'FIX-LAMP-04',
                                                       'FIX-OUTSIDE-07', 'FIX-PLAIN-05'])
        self.assertEqual(self.doc['count'], 6)
        self.assertEqual(self.doc['format'], S.FORMAT)
        self.assertEqual(self.doc['counts']['groups'], {'unknown-stale': 6, 'open': 1})
        self.assertEqual(self.e('FIX-KEPT-01')['age']['releases_since_look'], 3)
        self.assertEqual(self.e('FIX-KEPT-01')['age']['days_since_look'], 9)

    def test_a_code_name_that_exists_and_its_commits_since_the_look(self):
        e = self.e('FIX-KEPT-01')
        self.assertEqual([(x['name'], x['exists']) for x in e['code']['files']], [('tools/kept.py', True)])
        self.assertEqual([(x['name'], x['exists']) for x in e['code']['functions']], [('kept_helper', True)])
        self.assertEqual(e['code_counts']['vanished'], 0)
        self.assertEqual(e['commits']['count'], 1)
        self.assertEqual(e['commits']['newest'][0]['subject'], 'Kept: the right count (FIX-KEPT-01)')
        self.assertEqual(e['commits']['naming_entry_count'], 1)
        self.assertTrue(e['commits']['history_complete'])
        self.assertEqual(e['macros']['naming'], ['mechanics/tooling/kept_count'])

    def test_a_code_name_that_vanished(self):
        e = self.e('FIX-GONE-02')
        self.assertEqual([(x['name'], x['exists']) for x in e['code']['files']], [('tools/gone.py', False)])
        self.assertEqual([(x['name'], x['exists']) for x in e['code']['functions']], [('gone_helper', False)])
        self.assertEqual(e['code']['files'][0]['history'], 'deleted')
        self.assertEqual(e['code']['functions'][0]['history'], 'removed since the last look')
        self.assertEqual(e['code_counts'], {'named': 2, 'existing': 0, 'vanished': 2, 'outside': 0, 'records': 0})
        self.assertEqual(self.doc['counts']['all_code_vanished'], 1)
        self.assertEqual([(t['id'], t['state'], t['kind']) for t in e['todo']], [('GONE-HELPER-01', 'done', 'item')])

    def test_names_this_history_never_held_are_outside_not_vanished(self):
        e = self.e('FIX-OUTSIDE-07')
        self.assertEqual([(x['name'], x['exists'], x['history']) for x in e['code']['files']],
                         [('tools/never.py', None, 'never in this history')])
        self.assertEqual([(x['name'], x['exists'], x['history']) for x in e['code']['functions']],
                         [('never_helper', None, 'not in the code at the last look')])
        self.assertEqual(e['code_counts'], {'named': 2, 'existing': 0, 'vanished': 0, 'outside': 2, 'records': 0})
        self.assertEqual(self.doc['counts']['with_vanished_code'], 1)
        self.assertEqual(self.doc['counts']['with_names_outside_history'], 1)

    def test_a_duplicate_pair_is_found_both_ways_and_clustered(self):
        self.assertEqual(self.e('FIX-LAMP-03')['duplicates'], ['FIX-LAMP-04'])
        self.assertEqual(self.e('FIX-LAMP-04')['duplicates'], ['FIX-LAMP-03'])
        best = self.e('FIX-LAMP-03')['similar'][0]
        self.assertEqual(best['id'], 'FIX-LAMP-04')
        self.assertGreaterEqual(best['words'], 0.8)
        self.assertIn({'members': ['FIX-LAMP-03', 'FIX-LAMP-04'], 'edges': [['FIX-LAMP-03', 'FIX-LAMP-04',
                                                                            best['score']]]}, self.doc['clusters'])
        self.assertEqual(self.e('FIX-LAMP-03')['umbrellas'], ['LAMP-PARITY-SWEEP-01'])

    def test_an_entry_with_no_code_names(self):
        e = self.e('FIX-PLAIN-05')
        self.assertEqual(e['code_counts'], {'named': 0, 'existing': 0, 'vanished': 0, 'outside': 0, 'records': 0})
        self.assertEqual(e['commits']['count'], 0)
        self.assertEqual(e['commits']['naming_entry_count'], 0)
        self.assertEqual(e['duplicates'], [])

    def test_the_page_sha256(self):
        e = self.e('FIX-KEPT-01')
        page = (self.repo / 'docs' / 'bugs' / 'FIX-KEPT-01.md').read_bytes()
        self.assertEqual(e['page'], {'path': 'docs/bugs/FIX-KEPT-01.md', 'exists': True, 'bytes': len(page),
                                     'sha256': hashlib.sha256(page).hexdigest()})

    def test_code_names_of_a_text(self):
        names = S.code_names('aw_mwhost.c summon_spawn: dbg hud on, then mechanics/tooling/kept_count; '
                             'GetDisposition and light_com_lantern_02 in docs/bugs/X-01.md')
        self.assertEqual(names['files'], ['aw_mwhost.c'])
        self.assertEqual(names['identifiers'], ['summon_spawn', 'light_com_lantern_02', 'GetDisposition'])
        self.assertEqual(names['commands'], ['hud'])
        self.assertEqual(names['macros'], ['mechanics/tooling/kept_count'])
        self.assertTrue(S.record_like('light_com_lantern_02'))
        self.assertFalse(S.record_like('summon_spawn'))

    def test_the_command_line_writes_the_file(self):
        out = Path(self.tmp.name) / 'signals.json'
        with redirect_stdout(io.StringIO()) as said:
            self.assertEqual(S.main(['--root', str(self.repo), '--ids', 'FIX-PLAIN-05', '--out', str(out)]), 0)
        doc = json.loads(out.read_text(encoding='utf-8'))
        self.assertEqual(list(doc['entries']), ['FIX-PLAIN-05'])
        self.assertIn('=== PHASE 7/7', said.getvalue())


if __name__ == '__main__':
    unittest.main()
