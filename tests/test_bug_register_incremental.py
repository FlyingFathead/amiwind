# SPDX-License-Identifier: GPL-3.0-only
"""One write renders its own pages, and they are the whole render's pages (REGISTER-INTAKE-QUEUE-SLOW-73).

tools/bug_register.py add, set, report, reopen, step, note, link and checked validate and render only what the write
changed: the entries it touched, the pages that show them, BUGS.md, README.md and the CHIM tracker for a CHIM entry;
`render --touched ID...` and `check --touched ID...` do the same for named entries. These tests show, on a small
checkout of their own:
- after a write of every kind, the whole render changes nothing (every file the write left is, byte for byte, the whole
  render's), and the whole check passes;
- the same write with --all leaves the same bytes;
- a write that does not change what other pages show writes its own page, BUGS.md and bugs.json only, and one that
  does (a title) renders the pages of its family and the pages that name it;
- a write that breaks a rule between entries is refused as the whole check refuses it;
- what an incremental check cannot see, the whole check still finds: a hand edit of an untouched page, an untouched
  entry made invalid outside the tool, a new CHIM version (the tracker page). The gates run the whole check.

Each command runs in a process of its own, as the intake runs it. BUG_REGISTER_TOOL_UNDER_TEST names another copy of
the tool to run them on (default: this checkout's own).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import bug_register as R  # noqa: E402

TOOL = Path(os.environ.get('BUG_REGISTER_TOOL_UNDER_TEST') or ROOT / 'tools' / 'bug_register.py')
ENV = {k: v for k, v in os.environ.items() if k not in (R.LOCK_TOKEN_ENV, R.LOCK_WAIT_ENV)}
ENV.update(PYTHONPATH=os.pathsep.join([str(ROOT / 'src'), str(ROOT / 'tools')]), PYTHONDONTWRITEBYTECODE='1')
COMMIT = '0123456789abcdef0123456789abcdef01234567'
V = 'v0.0.69-dev5'
AT = '2026-11-20 10:00 +0200'


def families():
    keys = [f['key'] for f in json.loads((ROOT / 'docs' / 'bugs' / 'families.json').read_text(encoding='utf-8'))]
    rest = [k for k in keys if k not in ('tracker-tooling', R.CHIM_FAMILY)]
    return 'tracker-tooling', rest[0], rest[1]


F1, F2, F3 = families()


def checkout(tmp):
    """A small checkout of the register: the tool under test, an empty register and the frames it renders into."""
    root = Path(tmp) / 'checkout'
    (root / 'tools').mkdir(parents=True)
    (root / 'docs' / 'bugs').mkdir(parents=True)
    shutil.copyfile(str(TOOL), str(root / 'tools' / 'bug_register.py'))
    for name in ('VERSION', 'CHIM_VERSION'):
        shutil.copyfile(str(ROOT / name), str(root / name))
    shutil.copyfile(str(ROOT / 'docs' / 'bugs' / 'families.json'), str(root / 'docs' / 'bugs' / 'families.json'))
    shutil.copyfile(str(ROOT / 'docs' / 'complete-game.json'), str(root / 'docs' / 'complete-game.json'))
    (root / 'docs' / 'BUGS.md').write_text('# Bugs\n\n%s\n%s\n' % (R.BEGIN, R.END), encoding='utf-8')
    (root / 'docs' / 'bugs' / 'README.md').write_text('# Bug reports\n\n%s\n%s\n' % (R.FAM_BEGIN, R.FAM_END),
                                                      encoding='utf-8')
    (root / 'docs' / 'bugs' / 'bugs.json').write_text('[]\n', encoding='utf-8')
    (root / 'tools' / 'release-files.json').write_text(json.dumps(
        ['docs/BUGS.md', 'docs/bugs/CHIM_TRACKER.md', 'docs/bugs/README.md', 'docs/bugs/bugs.json',
         'docs/bugs/families.json'], indent=2) + '\n', encoding='utf-8')
    return root


def add(bug_id, title, family, *extra):
    return ['add', bug_id, '--title', title, '--found', V, '--reported-by', 'test',
            '--where', 'the register tool on a test checkout', '--severity', 'low',
            '--severity-reason', 'a test entry', '--family', family, '--build-name', 'source',
            '--source-commit', COMMIT, '--feature', 'tooling'] + list(extra)


def run(root, args):
    return subprocess.run([sys.executable, '-B', str(root / 'tools' / 'bug_register.py')] + list(args), cwd=str(root),
                          env=ENV, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)


def files(root):
    """{path under docs/: bytes} of the checkout's register files and pages."""
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted((root / 'docs').rglob('*')) if p.is_file()}


# the seed register: two entries of one family (A, B), one of another family related to A (C), one linked to A (D),
# a duplicate of A (Y), a closed one (X) and a CHIM entry (K)
A, B, C, D, X, Y, K = ('TEST-INC-ALPHA-69', 'TEST-INC-BRAVO-69', 'TEST-INC-CHARLIE-69', 'TEST-INC-DELTA-69',
                       'TEST-INC-XRAY-69', 'TEST-INC-YANKEE-69', 'TEST-INC-KILO-69')
SEED = [
    add(A, 'Lanterns on the harbour dock flicker at dusk', F1),
    add(B, 'The cellar door of the inn opens the wrong way', F1),
    add(C, 'A rope bridge sways without wind', F2, '--related', A),
    add(D, 'The ferry timetable shows yesterday', F2),
    ['link', D, A, '--kind', 'variant', '--why', 'the same lamp timer seen from the water'],
    add(X, 'A well bucket that cannot be lowered', F3),
    ['set', X, '--state', 'closed', '--reason', 'not-a-bug', '--role', 'worker', '--approved', 'not-asked',
     '--closed-in', V],
    add(Y, 'Dock lanterns flicker when the tide turns', F3, '--not-duplicate'),
    ['set', Y, '--state', 'closed', '--reason', 'duplicate', '--duplicate-of', A, '--role', 'worker', '--approved',
     'not-asked', '--closed-in', V],
    add(K, 'A world cell streams in twice near the harbour', R.CHIM_FAMILY, '--chim', 'streaming', '--chim-version',
        '0.1.0', '--chim-format', '0.4', '--world-commit', COMMIT),
    ['render'],
]
# one write of every kind, with what it names
WRITES = [
    (['report', A, '--version', V, '--at', AT, '--note', 'seen again at the dock', '--who', 'tester'], [A]),
    (['step', B, '--stage', 'fixed in source', '--who', 'a gated commit', '--where', V + ' (0123456)', '--when',
      '2026-11-20', '--how', 'a test module', '--why', 'the door opens inward again'], [B]),
    (['note', C, '--at', AT, '--note', 'the sway follows the frame timer', '--version', V], [C]),
    (['checked', D, '--at', AT, '--version', V, '--how', 'a test', '--seen', 'no'], [D]),
    (['set', C, '--severity', 'medium', '--severity-reason', 'the bridge sways under the player too'], [C]),
    (['set', B, '--family', F2], [B]),
    (['link', B, D, '--kind', 'related', '--why', 'both read the clock of the harbour'], [B, D]),
    (['set', D, '--state', 'closed', '--reason', 'duplicate', '--duplicate-of', A, '--role', 'worker', '--approved',
      'not-asked', '--closed-in', V], [D]),
    (['reopen', X, '--version', V, '--at', AT, '--role', 'worker', '--note', 'the bucket stuck again'], [X]),
    (['set', K, '--status', 'Streams in twice when the camera turns fast; cause unknown.'], [K]),
    (add('TEST-INC-ECHO-69', 'A gull circles inside the lighthouse', F1, '--related', C), ['TEST-INC-ECHO-69', C]),
]


class IncrementalWriteTest(unittest.TestCase):
    seed = None

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.seed = checkout(cls.tmp.name)
        for args in SEED:
            r = run(cls.seed, args)
            if r.returncode != 0:
                raise AssertionError('seed %s: %s' % (' '.join(args[:2]), r.stdout + r.stderr))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        self.root = Path(self.work.name) / 'checkout'
        shutil.copytree(str(self.seed), str(self.root))

    def tearDown(self):
        self.work.cleanup()

    def ok(self, args, root=None):
        r = run(root or self.root, args)
        self.assertEqual(r.returncode, 0, '%s: %s' % (' '.join(args), r.stdout + r.stderr))
        return r

    def assert_whole_render_changes_nothing(self, what):
        before = files(self.root)
        r = self.ok(['render'])
        self.assertIn('(0 files changed)', r.stdout, '%s: the whole render changed files the write left' % what)
        after = files(self.root)
        self.assertEqual(sorted(k for k in after if before.get(k) != after[k]), [],
                         '%s: the write left files that differ from the whole render' % what)
        self.ok(['check'])

    def test_the_seed_is_the_whole_render(self):
        self.assert_whole_render_changes_nothing('the seed')

    def test_every_write_leaves_the_whole_render_byte_for_byte(self):
        for args, named in WRITES:
            with self.subTest(write=' '.join(args[:2])):
                r = self.ok(args)
                self.assertIn('touched', r.stdout, 'the write did not render incrementally')
                self.ok(['render', '--touched'] + named)
                self.ok(['check', '--touched'] + named)
                self.assert_whole_render_changes_nothing(' '.join(args[:2]))

    def test_a_write_and_the_same_write_with_all_leave_the_same_bytes(self):
        twin = Path(self.work.name) / 'twin'
        shutil.copytree(str(self.seed), str(twin))
        # writes without a time of now in them (add and a closing write the UTC time of the command)
        for args, _ in WRITES:
            if args[0] == 'add' or '--state' in args:
                continue
            with self.subTest(write=' '.join(args[:2])):
                self.ok(args)
                self.ok(args + ['--all'], root=twin)
                mine, whole = files(self.root), files(twin)
                self.assertEqual(sorted(set(mine) ^ set(whole)), [])
                self.assertEqual(sorted(k for k in mine if mine[k] != whole[k]), [],
                                 '%s: the write and the write with --all left different files' % ' '.join(args[:2]))

    def test_a_sighting_writes_its_own_page_and_the_lists_only(self):
        before = files(self.root)
        self.ok(['report', B, '--version', V, '--at', AT, '--note', 'the door again', '--who', 'tester'])
        after = files(self.root)
        changed = sorted(k for k in after if before.get(k) != after[k])
        self.assertEqual(changed, ['docs/BUGS.md', 'docs/bugs/%s.md' % B, 'docs/bugs/bugs.json'])

    def test_a_family_move_renders_both_families(self):
        before = files(self.root)
        r = self.ok(['set', A, '--family', F3])
        after = files(self.root)
        changed = {k for k in after if before.get(k) != after[k]}
        # B no longer lists it in their family, X and Y now do
        for other in (A, B, X, Y):
            self.assertIn('docs/bugs/%s.md' % other, changed, r.stdout)
        self.assertNotIn('docs/bugs/%s.md' % K, changed)
        self.assertIn('docs/bugs/README.md', changed, 'the families table counts')
        self.assert_whole_render_changes_nothing('set --family')

    def test_a_closing_renders_the_pages_that_show_its_state(self):
        before = files(self.root)
        r = self.ok(['set', A, '--state', 'closed', '--reason', 'outdated', '--role', 'worker', '--approved',
                     'not-asked', '--closed-in', V])
        after = files(self.root)
        changed = {k for k in after if before.get(k) != after[k]}
        self.assertIn('docs/bugs/%s.md' % D, changed, 'D shows its state in Possibly related: ' + r.stdout)
        self.assertNotIn('docs/bugs/%s.md' % K, changed)
        self.assert_whole_render_changes_nothing('set --state closed')

    def test_a_write_that_breaks_a_rule_between_entries_is_refused_as_the_whole_check_refuses_it(self):
        twin = Path(self.work.name) / 'twin'
        shutil.copytree(str(self.seed), str(twin))
        # related inside one family: the family already links them
        args = ['set', B, '--related', A]
        mine, whole = run(self.root, args), run(twin, args + ['--all'])
        self.assertEqual(mine.returncode, 1, mine.stdout + mine.stderr)
        self.assertEqual(whole.returncode, 1, whole.stdout + whole.stderr)
        self.assertIn('is in the same family', mine.stderr)
        self.assertEqual(sorted(set(mine.stderr.splitlines())), sorted(set(whole.stderr.splitlines())))
        self.assertEqual(files(self.root), files(self.seed), 'a refused write wrote files')

    def test_touched_names_known_entries_only(self):
        r = run(self.root, ['check', '--touched', 'TEST-INC-NOWHERE-69'])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('unknown IDs', r.stdout + r.stderr)

    # what an incremental check cannot see, and the whole check (the gates') still finds

    def test_the_whole_check_finds_a_hand_edit_of_an_untouched_page(self):
        page = self.root / 'docs' / 'bugs' / ('%s.md' % D)
        text = page.read_text(encoding='utf-8')
        self.assertIn(R.FACTS_BEGIN, text)
        page.write_text(text.replace(R.FACTS_BEGIN, R.FACTS_BEGIN + '\n| Edited | by hand |', 1), encoding='utf-8')
        self.ok(['check', '--touched', B])
        r = run(self.root, ['check'])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('docs/bugs/%s.md' % D, r.stderr)

    def test_the_whole_check_finds_a_rule_between_untouched_entries_broken_outside_the_tool(self):
        data = self.root / 'docs' / 'bugs' / 'bugs.json'
        rows = json.loads(data.read_text(encoding='utf-8'))
        for b in rows:
            if b['id'] == C:
                b['related'] = sorted(b['related'] + [X])          # X does not list C
        data.write_text(R.live_text(rows), encoding='utf-8', newline='\n')
        self.ok(['check', '--touched', B])
        r = run(self.root, ['check'])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('%s: related lists %s, but %s does not list %s' % (C, X, X, C), r.stderr)

    def test_the_whole_check_finds_an_added_entry_a_look_book_page_already_names(self):
        # the regression guards are compared by the whole check only (they read every REGRESSION marker of the code);
        # only backfill-since writes a guard, so the one write that can make them differ is this add
        book = self.root / 'tests' / 'lookbook' / 'pages.json'
        book.parent.mkdir(parents=True)
        book.write_text(json.dumps({'pages': [{'id': 'HARBOUR-GULL', 'register': ['TEST-INC-GULL-69']}]}),
                        encoding='utf-8')
        self.ok(['check'])                                  # a page may name an entry not filed yet
        self.ok(add('TEST-INC-GULL-69', 'A gull walks through the harbour wall', F1))
        self.ok(['check', '--touched', 'TEST-INC-GULL-69'])
        r = run(self.root, ['check'])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('TEST-INC-GULL-69: the look book page HARBOUR-GULL names it', r.stderr)

    def test_the_whole_check_finds_a_new_chim_version_on_the_tracker(self):
        (self.root / 'CHIM_VERSION').write_text('9.9.9\n', encoding='utf-8')
        self.ok(['check', '--touched', B])          # not a CHIM entry: the tracker is not its page
        r = run(self.root, ['check'])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('docs/bugs/CHIM_TRACKER.md', r.stderr)
        r = run(self.root, ['check', '--touched', K])  # a CHIM entry: the tracker is checked with it
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('docs/bugs/CHIM_TRACKER.md', r.stderr)

    def test_validate_only_checks_the_pairs_a_write_touches(self):
        rows = json.loads((self.root / 'docs' / 'bugs' / 'bugs.json').read_text(encoding='utf-8'))
        fams = R.load_families(self.root / 'docs' / 'bugs' / 'families.json')
        by = {b['id']: b for b in rows}
        by[A]['related'] = [r for r in by[A]['related'] if r != C]          # C lists A, A no longer lists C

        def problems(only=None):
            # the page rows aside: this module's own checkout has no pages of these entries
            return [e for e in R.validate(rows, fams, only=only) if 'report page missing' not in e]
        self.assertTrue(any('both ways' in e for e in problems()), 'the whole check')
        self.assertTrue(any('both ways' in e for e in problems({A})), 'A touched')
        self.assertTrue(any('both ways' in e for e in problems({C})), 'C touched')
        self.assertEqual(problems({B}), [], 'a pair the write did not touch')
        by[B]['severity'] = 'enormous'
        self.assertTrue(any(e.startswith(B) for e in problems({B})), 'the touched entry\'s own checks')
        self.assertFalse(any(e.startswith(B) for e in problems({D})), 'an untouched entry\'s own checks')
        self.assertTrue(any(e.startswith(B) for e in problems()), 'the whole check')


class TouchedSetTest(unittest.TestCase):
    """The functions the incremental write is made of, on entries in memory."""

    def entry(self, i, family, **kw):
        b = {'id': i, 'title': 'Title of %s' % i, 'state': 'open', 'fixed_in': None, 'report': 'bugs/%s.md' % i,
             'family': family}
        b.update(kw)
        return b

    def test_touched_ids_are_the_entries_that_differ(self):
        a, b = self.entry('A-1', 'f'), self.entry('B-1', 'f')
        before = R.entry_texts([a, b])
        b2 = dict(b, status='changed')
        new = self.entry('N-1', 'g')
        self.assertEqual(R.touched_ids(before, R.entry_texts([a, b2, new])), {'B-1', 'N-1'})
        self.assertEqual(R.touched_ids(before, R.entry_texts([dict(reversed(list(a.items()))), b])), set(),
                         'the order of the keys is not a change')

    def test_affected_follows_what_pages_show(self):
        a = self.entry('A-1', 'f')
        same = self.entry('S-1', 'f')
        far = self.entry('F-1', 'g', related=['A-1'])
        named = self.entry('N-1', 'h', duplicate_of='A-1')
        alone = self.entry('L-1', 'h')
        bugs = [a, same, far, named, alone]
        before = R.entry_texts(bugs)
        # a sighting: nothing another page shows changed
        a['reports'] = [{'version': V, 'at': AT}]
        self.assertEqual(R.affected(bugs, {'A-1'}, before), {'A-1'})
        # its title: its family and every entry that names it
        a['title'] = 'A new title'
        self.assertEqual(R.affected(bugs, {'A-1'}, before), {'A-1', 'S-1', 'F-1', 'N-1'})
        # its state alone: the entries that name it ("Possibly related" shows the state); a family list does not
        a['title'] = 'Title of A-1'
        a['state'] = 'closed'
        self.assertEqual(R.affected(bugs, {'A-1'}, before), {'A-1', 'F-1', 'N-1'})
        a['state'] = 'open'
        # a move to another family: the old family and the new one (no page shows an entry's family otherwise)
        a.pop('reports')
        a['family'] = 'h'
        self.assertEqual(R.affected(bugs, {'A-1'}, before), {'A-1', 'S-1', 'N-1', 'L-1'})

    def test_touches_chim(self):
        a, k = self.entry('A-1', 'f'), self.entry('K-1', R.CHIM_FAMILY, chim='streaming')
        before = R.entry_texts([a, k])
        self.assertFalse(R.touches_chim([a, k], {'A-1'}, before))
        self.assertTrue(R.touches_chim([a, k], {'K-1'}, before))
        a2 = dict(a, chim='builder')
        self.assertTrue(R.touches_chim([a2, k], {'A-1'}, before), 'a newly marked CHIM entry')

    def test_save_leaves_a_file_with_the_same_bytes_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'bugs.json'
            rows = [self.entry('A-1', 'f')]
            data.write_text(R.live_text(rows), encoding='utf-8', newline='\n')
            stamp = os.stat(str(data)).st_mtime_ns
            os.utime(str(data), ns=(stamp - 10 ** 9, stamp - 10 ** 9))
            expect = {R._key(data): R._sha(data.read_bytes())}
            R.save(rows, path=data, expect=expect)
            self.assertEqual(os.stat(str(data)).st_mtime_ns, stamp - 10 ** 9, 'the same bytes were written again')
            R.save(rows + [self.entry('B-1', 'f')], path=data, expect=expect)
            self.assertIn('B-1', data.read_text(encoding='utf-8'))

    def test_a_note_head_is_what_the_whole_read_gives(self):
        """The release dates are read from each note's first twelve lines only, in 4 KiB pieces: the lines are what
        reading the whole file gives, for every kind of line end, a line longer than a piece, a character cut by a
        piece's end, a short note and an empty one."""
        long_line = 'Release, 3 December 2026: ' + 'x' * 5000
        cut = 'a' * 4095 + '\u00e4' + '\n'      # the two bytes of the letter fall on both sides of the first piece's end
        texts = {
            'lf': 'title\nRelease, 3 December 2026\n' + 'line\n' * 30,
            'crlf': 'title\r\nRelease, 3 December 2026\r\n' + 'line\r\n' * 30,
            'cr': 'title\rRelease, 3 December 2026\r' + 'line\r' * 30,
            'long': long_line + '\n' + 'line\n' * 20,
            'cut': cut * 3 + 'Release, 3 December 2026\n' + 'line\n' * 20,
            'crlf at the cut': 'a' * 4095 + '\r\n' + 'line\r\n' * 20,
            'short': 'title\nDevelopment snapshot, 1 May 2026',
            'empty': '',
            'bad bytes': None}
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in texts.items():
                p = Path(tmp) / ('%s.md' % name.replace(' ', '-'))
                data = text.encode('utf-8') if text is not None else b'title\n\xff\xfe broken\n' + b'line\n' * 20
                p.write_bytes(data)
                for n in (1, 2, 12, 40):
                    self.assertEqual(R._note_head(p, n),
                                     p.read_text(encoding='utf-8', errors='replace').split('\n')[:n], (name, n))


if __name__ == '__main__':
    unittest.main()
