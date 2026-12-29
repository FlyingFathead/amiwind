# SPDX-License-Identifier: GPL-3.0-only
"""The waypoint library's public routes (tools/public_routes.py; docs/TOOLKIT_MAP.md "Public routes"): the paths saved
on the Toolkit map made into routes of tests/macros/waypoints with their points as saved and none of the words of
whoever drew them. Every public route of the library keeps the rules (its head, its kept line kinds, its title and
ends in the game's place names, its index description generated from its points); a planted file that breaks any of
them is refused; a saved folder is made into public routes by the rules (which lines go in, which not, and why), and
a second write adds nothing. A route in a room is never made public; every route of the library but its own is
checked whether or not it carries the public route line, and so are the index's lines and the release list; a write
cut off by a full disk leaves a state the check refuses and the next write completes to the bytes of a write that was
never cut off. The saved folders here are made up for the test: their points and words are not routes of the game."""
import contextlib
import errno
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import macro_library  # noqa: E402
import public_routes as pr  # noqa: E402
import waypoint_index  # noqa: E402

GENERATED = re.compile(r'^[0-9]+ game units \([0-9]+\.[0-9] cells\), [0-9]+ points?(, through .+)?$')
NAMES = pr.Names(ROOT)
OWN_FILES = ('own_route.awpoint',)   # the test library's own route (make_root)
PRIVATE = 'Fixture Private Label'   # a room's name as typed on the page: never in a public file or a refusal

# points made up for the test: from Seyda Neen north along the coast, a short one in Balmora, one near Pelagiad
NORTH = [(-11965, -73535, 50), (-11718, -73282, 41), (-11562, -72951, 94), (-11500, -70000, 160), (-11300, -66000, 200)]
NORTH_CHECKED = NORTH[:3] + [(-11520, -71000, 140)] + NORTH[3:]
BALMORA = [(-20295, -14061, 156), (-19800, -13600, 300), (-15259, -12649, 565)]
TWIN = [(2000, -56000, 1000), (2600, -56300, 1040), (4000, -56500, 1100)]
OWN = [(1, 2, 3), (4, 5, 6)]   # the points of the test library's own route


def saved_file(title, points, head=(), tail=(), crlf=False):
    """A saved path's file as the Map writes one: its title, its page rows, then the points."""
    lines = ['AWPOINT 1', 'TITLE ' + title, '# saved: 2026-12-28 01:02:03 UTC', '# drawn by: the maintainer',
             '# name=path_1 colour=#4da3ff', *head, 'EXTERIOR', 'FOLLOWGROUND on']
    lines += ['%d %d %d' % p for p in points]
    lines += list(tail)
    text = '\n'.join(lines) + '\n'
    return text.replace('\n', '\r\n') if crlf else text


def make_saved(folder):
    """A saved folder with every kind of line the rules tell apart."""
    folder.mkdir(parents=True)
    files = {
        'seyda_neen_north.awpoint': saved_file('Seyda Neen north', NORTH, head=('# note: a walk north of his',)),
        'seyda_neen_north_2.awpoint': saved_file('Seyda Neen north (checked)', NORTH_CHECKED,
                                                 tail=('# comment: 4 a rock passed round',)),
        'to_caius.awpoint': saved_file('To the house', BALMORA, tail=('FIND door ref 32637',), crlf=True),
        'to_caius_2.awpoint': saved_file('To the house', BALMORA[:2] + [(-15260, -12650, 565)],
                                         tail=('FIND door ref 32637',)),
        'gone.awpoint': saved_file('Gone', BALMORA),
        'twin.awpoint': saved_file('By the lake', TWIN, tail=('# comment: the first try',)),
        'twin_2.awpoint': saved_file('By the lake again', TWIN, head=('# note: drawn again',)),
        'like_own.awpoint': saved_file('The test route', OWN),
        'no_line.awpoint': saved_file('No line', BALMORA),
    }
    for name, text in files.items():
        (folder / name).write_bytes(text.encode('ascii'))
    rows = [('r001', 'seyda_neen_north.awpoint', 'Seyda Neen north', 'Seyda Neen', 'Road (nearby)', '',
             'a walk I liked'),
            ('r002', 'seyda_neen_north_2.awpoint', 'Seyda Neen north (checked)', 'Seyda Neen', 'Road (nearby)',
             'r001', 'r001 checked: a rock passed round'),
            ('r003', 'to_caius.awpoint', 'To the house', 'Balmora (central area)', "Caius Cosades' House", '',
             'through the town'),
            ('r004', 'to_caius_2.awpoint', 'To the house', 'Balmora (central area)', "Caius Cosades' House", 'r003',
             'the end moved'),
            ('r005', 'gone.awpoint', 'Gone', 'Balmora', 'Balmora', '', 'a stray'),
            ('r006', 'twin.awpoint', 'By the lake', 'Pelagiad', 'Road', '', 'the first try'),
            ('r007', 'twin_2.awpoint', 'By the lake again', 'Pelagiad', 'Road', '', 'drawn again'),
            ('r008', 'like_own.awpoint', 'The test route', 'Seyda Neen', 'Pelagiad', '', 'the same as the library')]
    text = waypoint_index.HEADER + '\n' + ''.join('\t'.join(r) + '\n' for r in rows)
    text += '# retired\tr005\tgone.awpoint\tretired/gone.awpoint\t2026-12-28 05:10:02 UTC\tthe map page\ta stray\n'
    (folder / 'index.txt').write_text(text, encoding='ascii', newline='\n')
    (folder / 'retired').mkdir()
    shutil.move(str(folder / 'gone.awpoint'), str(folder / 'retired' / 'gone.awpoint'))


def make_root(base):
    """A checkout with a library of one route of its own and the release file list, for write and check."""
    lib = base / pr.LIBRARY
    lib.mkdir(parents=True)
    (lib / 'own_route.awpoint').write_text(
        'AWPOINT 1\nTITLE Seyda Neen to Pelagiad\n# from: Seyda Neen\n# to: Pelagiad\n# drawn by: a macro\n'
        'EXTERIOR\nFOLLOWGROUND on\n' + ''.join('%d %d %d\n' % p for p in OWN), encoding='ascii', newline='\n')
    waypoint_index.add(lib, 'own_route.awpoint', 'Seyda Neen to Pelagiad', 'Seyda Neen', 'Pelagiad', None, 'its own')
    (base / 'tools').mkdir()
    (base / 'tools' / 'release-files.json').write_text('[\n "tools/public_routes.py"\n]\n', encoding='utf-8')
    return lib


def public_files(folder):
    return [p for p in sorted(folder.glob('*' + waypoint_index.EXT)) if pr.PUBLIC_MARK.encode() in p.read_bytes()]


def outputs(repo):
    """Every output of a write into the checkout REPO: each file of its library (its index, its routes, anything
    else) and the release file list, by path, as bytes."""
    lib = repo / pr.LIBRARY
    out = {p.relative_to(repo).as_posix(): p.read_bytes() for p in sorted(lib.rglob('*')) if p.is_file()}
    out[pr.RELEASE_FILES] = (repo / pr.RELEASE_FILES).read_bytes()
    return out


def full_disk_at(call, fail=None):
    """A stand-in for CALL that fails as a full disk does on its call number FAIL (each call after it runs)."""
    count = [0]

    def run(*args, **kwargs):
        count[0] += 1
        if fail is None or count[0] == fail:
            raise OSError(errno.ENOSPC, 'No space left on device')
        return call(*args, **kwargs)
    return run


def inventory(repo):
    """Every file of the checkout REPO, hidden ones too, by path, as bytes: the exact set a write leaves."""
    return {p.relative_to(repo).as_posix(): p.read_bytes() for p in sorted(Path(repo).rglob('*')) if p.is_file()}


def entries(*folders):
    """Every entry under FOLDERS, hidden ones too, links not followed, by path: ('link', where it points), ('file', its
    bytes, its mode) or ('folder',): what a plan written outside the checkout may not change there."""
    out = {}
    for folder in folders:
        for top, dirs, files in os.walk(folder):   # a link to a folder is listed, never followed
            for name in dirs + files:
                path = os.path.join(top, name)
                st = os.lstat(path)
                if stat.S_ISLNK(st.st_mode):
                    out[path] = ('link', os.readlink(path))
                elif stat.S_ISREG(st.st_mode):
                    with open(path, 'rb') as f:
                        out[path] = ('file', f.read(), stat.S_IMODE(st.st_mode))
                else:
                    out[path] = ('folder',)
    return out


def open_fds():
    """The descriptors this process holds open, by number (None where the system does not list them)."""
    try:
        return sorted(os.listdir('/proc/self/fd'))
    except OSError:
        return None


def cut_at_bytes(prefix, nth=1):
    """(a patch of io.open, its state): a file opened to write bytes, by any route (open, Path.write_bytes, os.fdopen),
    writes half of the NTH data that starts with PREFIX and then fails as a full disk does; the rest as it is."""
    real = io.open
    state = {'cut': False, 'seen': 0}

    class Writer:
        def __init__(self, f):
            self._f = f

        def write(self, data):
            if not state['cut'] and bytes(data[:len(prefix)]) == prefix:
                state['seen'] += 1
            if not state['cut'] and state['seen'] == nth and bytes(data[:len(prefix)]) == prefix:
                state['cut'] = True
                self._f.write(bytes(data[:len(data) // 2]))
                self._f.flush()
                raise OSError(errno.ENOSPC, 'No space left on device')
            return self._f.write(data)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return self._f.__exit__(*exc)

        def __getattr__(self, name):
            return getattr(self._f, name)

    def opener(file, mode='r', *args, **kwargs):
        f = real(file, mode, *args, **kwargs)
        return Writer(f) if 'b' in mode and any(c in mode for c in 'wxa+') else f
    return mock.patch('io.open', opener), state


# a write in a process of its own: python3 -c CHILD TREE SAVED REPO PREFIX (PREFIX - for a write that is not cut)
CHILD = '''
import sys
tree, saved, repo, prefix = sys.argv[1:5]
sys.path[:0] = [tree + '/tools', tree + '/tests']
import test_waypoint_library as t
if prefix == '-':
    t.pr.write(saved, repo, t.NAMES)
    print('written')
else:
    patch, state = t.cut_at_bytes(prefix.encode('ascii'))
    try:
        with patch:
            t.pr.write(saved, repo, t.NAMES)
        print('written')
    except OSError as error:
        print('cut' if state['cut'] else 'failed: %s' % error)
'''


def arrive_before(target, data):
    """(patches, state): the file TARGET made by an exclusive create with DATA, as another writer would make it, at the
    moment a write first makes, links, moves or opens to write a file of that path: just before its own step."""
    target = os.path.abspath(target)
    state = {'arrived': False}
    real_open, real_os_open = io.open, os.open

    def arrive(path):
        if not state['arrived'] and not isinstance(path, int) and os.path.abspath(os.fspath(path)) == target:
            state['arrived'] = True
            fd = real_os_open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
            with real_open(fd, 'wb') as f:
                f.write(data)

    def two(real):
        def run(src, dst, *args, **kwargs):
            arrive(dst)
            return real(src, dst, *args, **kwargs)
        return run

    def opener(file, mode='r', *args, **kwargs):
        if any(c in mode for c in 'wxa+'):
            arrive(file)
        return real_open(file, mode, *args, **kwargs)

    def os_opener(path, flags, *args, **kwargs):
        if flags & os.O_CREAT:
            arrive(path)
        return real_os_open(path, flags, *args, **kwargs)
    return [mock.patch('os.replace', two(os.replace)), mock.patch('os.rename', two(os.rename)),
            mock.patch('os.link', two(os.link)), mock.patch('io.open', opener), mock.patch('builtins.open', opener),
            mock.patch('os.open', os_opener)], state


def named_by(fd, candidates):
    """The one of CANDIDATES() that names the file of the open descriptor FD (by its device and inode), else None."""
    st = os.fstat(fd)
    for path in candidates():
        try:
            seen = os.lstat(path)
        except FileNotFoundError:
            continue
        if (seen.st_dev, seen.st_ino) == (st.st_dev, st.st_ino):
            return path
    return None


def overwrite_at_fsync(candidates, full):
    """(a patch of os.fsync, its state): at the first fsync of a file that is one of CANDIDATES(), another writer
    writes over that file in place, through its name, as many bytes as it holds (the same file: its device and inode
    kept, state 'same'); then the fsync fails as a full disk does (FULL) or runs."""
    real = os.fsync
    state = {'path': None, 'bytes': None, 'same': None}

    def run(fd):
        path = named_by(fd, candidates) if state['path'] is None else None
        if path is not None:
            before = os.lstat(path)
            size = os.fstat(fd).st_size
            other = (b'another writer, in place. ' * (size // 26 + 1))[:size]
            with open(path, 'r+b') as f:
                f.write(other)
            after = os.lstat(path)
            state.update(path=Path(path), bytes=other,
                         same=(before.st_dev, before.st_ino) == (after.st_dev, after.st_ino) and size > 0)
            if full:
                raise OSError(errno.ENOSPC, 'No space left on device')
        return real(fd)
    return mock.patch('os.fsync', run), state


def swap_at_fsync(candidates, data, other, full):
    """(a patch of os.fsync, its state): at the first fsync of a file that is one of CANDIDATES() (by its device and
    inode), another writer's file OTHER, holding DATA, is moved to that file's name while the writer still holds its
    descriptor open; then the fsync fails as a full disk does (FULL) or runs."""
    real = os.fsync
    state = {'swapped': None}

    def run(fd):
        path = named_by(fd, candidates) if state['swapped'] is None else None
        if path is not None:
            Path(other).write_bytes(data)
            os.replace(other, path)
            state['swapped'] = Path(path)
            if full:
                raise OSError(errno.ENOSPC, 'No space left on device')
        return real(fd)
    return mock.patch('os.fsync', run), state


def cut_short_at_fsync(candidates, full):
    """(a patch of os.fsync, its state): at the first fsync of a file that is one of CANDIDATES() (by its device and
    inode), every byte the writer wrote flushed into it (state 'whole', read through a second handle), another writer
    cuts that file short in place to its first line, a start of what the writer wrote (the same file, its device and
    inode kept, state 'same'); then the fsync fails as a full disk does (FULL) or runs."""
    real = os.fsync
    state = {'path': None, 'bytes': None, 'whole': None, 'same': None}

    def run(fd):
        path = named_by(fd, candidates) if state['path'] is None else None
        if path is not None:
            before = os.lstat(path)
            with open(path, 'r+b') as f:
                whole = f.read()
                first = whole[:whole.index(b'\n') + 1]
                f.seek(0)
                f.write(first)
                f.truncate()
            after = os.lstat(path)
            state.update(path=Path(path), bytes=first, whole=whole,
                         same=(before.st_dev, before.st_ino) == (after.st_dev, after.st_ino) and first != whole)
            if full:
                raise OSError(errno.ENOSPC, 'No space left on device')
        return real(fd)
    return mock.patch('os.fsync', run), state


class TheLibrary(unittest.TestCase):
    def test_every_public_route_keeps_the_rules(self):
        folder = ROOT / pr.LIBRARY
        public = public_files(folder)
        self.assertGreater(len(public), 100, 'the library holds the routes saved on the map')
        self.assertEqual(pr.check(ROOT, NAMES), [])
        rows = {r['file']: r for r in waypoint_index.read(folder)}
        for p in public:
            self.assertRegex(rows[p.name]['description'], GENERATED, p.name)
        listed = set(json.loads((ROOT / pr.RELEASE_FILES).read_text(encoding='utf-8')))
        self.assertEqual([p.name for p in public if '%s/%s' % (pr.LIBRARY, p.name) not in listed], [],
                         'every public route is a release file')

    def test_a_title_the_console_takes_keeps_its_route(self):
        # dbg goto waypoint "TITLE" walks the newest line of that title: no two lines of the library share one
        titles = [r['title'].casefold() for r in waypoint_index.read(ROOT / pr.LIBRARY)]
        self.assertEqual(sorted({t for t in titles if titles.count(t) > 1}), [])


class Refusals(unittest.TestCase):
    """A planted change in a copy of a library: each break of the rules is named, the unchanged copy passes."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        make_saved(self.tmp / 'saved')
        self.lib = make_root(self.tmp / 'repo')
        pr.write(self.tmp / 'saved', self.tmp / 'repo', NAMES)
        self.rows = {r['file']: r for r in waypoint_index.read(self.lib)}
        self.route = public_files(self.lib)[0]

    def edit(self, old, new):
        text = self.route.read_text(encoding='ascii')
        self.assertIn(old, text)
        self.route.write_text(text.replace(old, new, 1), encoding='ascii', newline='\n')

    def after_first_point(self, line):
        text = self.route.read_text(encoding='ascii').split('\n')
        at = next(i for i, l in enumerate(text) if pr.POINT.match(l))
        text.insert(at + 1, line)
        self.route.write_text('\n'.join(text), encoding='ascii', newline='\n')

    def index(self, field, value):
        rows = waypoint_index.read(self.lib)
        text = waypoint_index.HEADER + '\n' + ''.join(waypoint_index.line_of(
            dict(r, **({field: value} if r['file'] == self.route.name else {}))) + '\n' for r in rows)
        (self.lib / 'index.txt').write_text(text, encoding='ascii', newline='\n')

    def refused(self, words, where=None):
        got = pr.check(self.tmp / 'repo', NAMES, OWN_FILES)
        self.assertTrue(any((where or self.route.name) in p and words in p for p in got), got)
        return got

    def test_the_unchanged_copy_passes(self):
        self.assertEqual(pr.check(self.tmp / 'repo', NAMES, OWN_FILES), [])

    def test_an_interior_line(self):
        # a room's map name is the text typed on the page, which nothing checks: no public route holds one, and the
        # refusal says which line, never its words
        self.edit('\nEXTERIOR\n', '\nINTERIOR "%s"\n' % PRIVATE)
        got = self.refused('line 7: an INTERIOR line')
        self.assertFalse([p for p in got if PRIVATE in p], got)

    def test_a_route_without_its_mark_is_checked_all_the_same(self):
        # the public route line taken out and a comment put in: still a route of the library that is not one of its
        # own, so it is held to the rules
        self.edit(pr.PUBLIC_MARK + '\n', '# comment: %s\n' % PRIVATE)
        got = self.refused('its head is not')
        self.assertFalse([p for p in got if PRIVATE in p], got)

    def test_a_route_that_is_neither_public_nor_own(self):
        extra = self.lib / 'seyda_neen_to_vivec.awpoint'
        extra.write_text('AWPOINT 1\nTITLE Seyda Neen to Vivec\n# %s\nEXTERIOR\n1 2 3\n4 5 6\n' % PRIVATE,
                         encoding='ascii', newline='\n')
        self.refused('no line in the library index', extra.name)
        waypoint_index.add(self.lib, extra.name, 'Seyda Neen to Vivec', 'Seyda Neen', 'Vivec', None, '')
        got = self.refused('its head is not', extra.name)
        self.assertFalse([p for p in got if PRIVATE in p], got)

    def test_a_comment_planted_in_the_index(self):
        # the index's reader passes a comment line over: the check reads the index's own lines
        path = self.lib / 'index.txt'
        lines = path.read_text(encoding='ascii').split('\n')
        lines.insert(2, '# %s, a walk I liked' % PRIVATE)
        path.write_text('\n'.join(lines), encoding='ascii', newline='\n')
        self.assertEqual(len(waypoint_index.read(self.lib)), len(self.rows))
        got = pr.check(self.tmp / 'repo', NAMES, OWN_FILES)
        self.assertIn('%s/index.txt line 3: a comment line: the library\'s index holds its first line and route lines '
                      'only' % pr.LIBRARY, got)
        self.assertFalse([p for p in got if PRIVATE in p or 'liked' in p], got)

    def test_a_route_on_two_index_lines(self):
        # a copy of a public route's line with a planted title, put before its own line: a reader of the index keeps
        # one of the two; the check refuses the second line by its number and never repeats the planted words
        path = self.lib / 'index.txt'
        lines = path.read_text(encoding='ascii').split('\n')
        at = next(n for n, line in enumerate(lines) if line.split('\t')[1:2] == [self.route.name])
        planted = lines[at].split('\t')
        planted[2] = 'Seyda Neen to %s' % PRIVATE
        lines.insert(at, '\t'.join(planted))
        path.write_text('\n'.join(lines), encoding='ascii', newline='\n')
        self.assertTrue([p for p in waypoint_index.check(self.lib) if 'again' in p], 'the index check refuses it too')
        got = pr.check(self.tmp / 'repo', NAMES, OWN_FILES)
        self.assertIn('%s/index.txt line %d: the file of line %d again: a route has one index line' %
                      (pr.LIBRARY, at + 2, at + 1), got)
        self.assertIn('%s/index.txt line %d: the id of line %d again: an id is one route\'s' %
                      (pr.LIBRARY, at + 2, at + 1), got)
        self.assertFalse([p for p in got if PRIVATE in p], got)

    def test_an_id_on_two_index_lines(self):
        # two public routes' lines with one id: refused by the second line's number
        rows = waypoint_index.read(self.lib)
        first, second = [r for r in rows if r['file'] not in OWN_FILES][:2]
        text = waypoint_index.HEADER + '\n' + ''.join(waypoint_index.line_of(
            dict(r, **({'id': first['id']} if r is second else {}))) + '\n' for r in rows)
        (self.lib / 'index.txt').write_text(text, encoding='ascii', newline='\n')
        got = pr.check(self.tmp / 'repo', NAMES, OWN_FILES)
        self.assertIn('%s/index.txt line %d: the id of line %d again: an id is one route\'s' %
                      (pr.LIBRARY, second['line'], first['line']), got)

    def test_each_public_route_is_listed_once(self):
        path = self.tmp / 'repo' / pr.RELEASE_FILES
        where = '%s/%s' % (pr.LIBRARY, self.route.name)
        listed = json.loads(path.read_text(encoding='utf-8'))
        path.write_text(json.dumps([f for f in listed if f != where]), encoding='utf-8')
        self.refused('listed 0 times in %s' % pr.RELEASE_FILES)
        path.write_text(json.dumps(listed + [where]), encoding='utf-8')
        self.refused('listed 2 times in %s' % pr.RELEASE_FILES)

    def test_a_refusal_never_repeats_the_planted_words(self):
        self.after_first_point('# comment: %s' % PRIVATE)   # line 10: after EXTERIOR, FOLLOWGROUND and the first point
        got = self.refused('line 10: a line a public route does not hold')
        self.assertFalse([p for p in got if PRIVATE in p], got)

    def test_a_free_note_in_the_index(self):
        self.index('description', 'a walk I liked, along the coast')
        self.refused('not the one generated from its points')

    def test_a_person_as_who_drew_it(self):
        self.edit(pr.DRAWN_BY, '# drawn by: the maintainer')
        self.refused('its head is not')

    def test_a_comment_after_a_point(self):
        self.after_first_point('# comment: his note on this point')
        self.refused('a line a public route does not hold')

    def test_a_note_line(self):
        self.after_first_point('NOTE my favourite bit')
        self.refused('a line a public route does not hold')

    def test_a_title_with_words_of_its_own(self):
        title = self.rows[self.route.name]['title']
        self.edit('TITLE ' + title + '\n', 'TITLE ' + title + ', the nice way\n')
        self.refused('its title is not')

    def test_an_end_that_is_no_place_of_the_game(self):
        line = next(l for l in self.route.read_text(encoding='ascii').split('\n') if l.startswith('# from: '))
        self.edit(line, line.replace(pr.END_ROW.match(line).group('name'), 'Road (nearby)'))
        self.refused('is not a place name of the game')

    def test_a_name_that_is_not_its_places(self):
        new = self.lib / 'seyda_nee_to_seyda.awpoint'   # a cut word: "nee" is no word of Seyda Neen
        self.index('file', new.name)
        self.route.rename(new)
        self.route = new
        self.refused('its name is not FROM_to_TO')

    def test_an_alternative_without_its_number(self):
        # the alternative 2 renamed to a name of its places without its _2: refused, as its plain title's would be
        alt = next(p for p in public_files(self.lib) if '(alternative 2)' in self.rows[p.name]['title'])
        self.assertTrue(alt.name.endswith('_2.awpoint'), alt.name)
        new = self.lib / 'balmora_to_caius_house.awpoint'
        self.route = alt
        self.index('file', new.name)
        alt.rename(new)
        self.route = new
        path = self.tmp / 'repo' / pr.RELEASE_FILES
        path.write_text(path.read_text(encoding='utf-8').replace(alt.name, new.name), encoding='utf-8')
        self.assertEqual(self.refused('its name is not FROM_to_TO'), [
            '%s/%s: its name is not FROM_to_TO of the words of its title\'s places within 22 characters (an alternative '
            'N\'s ending with _N, and only its)' % (pr.LIBRARY, new.name)])

    def test_a_person_in_the_index(self):
        self.index('to', 'the reviewer')
        self.refused('From and To are not the file')
        self.refused('(a person or a role)')

    def test_a_replaces_that_is_no_id(self):
        # words planted in the replaces column are refused and never repeated; an id that names no route is named
        self.index('replaces', PRIVATE)
        got = self.refused('its index line\'s replaces is no id (r001, r002 ...)')
        self.assertFalse([p for p in got if PRIVATE in p], got)
        self.index('replaces', 'r999')
        self.refused('it replaces r999, which is no route of the library')


class FromASavedFolder(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        make_saved(self.tmp / 'saved')
        self.lib = make_root(self.tmp / 'repo')

    def test_which_lines_go_in_and_why_the_others_do_not(self):
        got = pr.plan(self.tmp / 'saved', NAMES, self.tmp / 'repo')
        self.assertEqual([i['id'] for i in got['in']], ['r002', 'r003', 'r004', 'r007'])
        self.assertEqual({o['file']: o['why'] for o in got['out']}, {
            'no_line.awpoint': 'no index line',
            'seyda_neen_north.awpoint': 'replaced by its checked copy r002',
            'gone.awpoint': 'retired',
            'twin.awpoint': 'the same points as saved r007 twin_2.awpoint, which goes in (its kept lines are the '
                            'same, byte for byte)',
            'like_own.awpoint': 'already in the library as r001 own_route.awpoint (the same points, byte for byte)'})
        r003, r004 = got['in'][1], got['in'][2]
        self.assertEqual((r003['revised_by'], r004['revision_of']), ('r004', 'r003'))   # a plain revision: both in
        self.assertEqual(r003['ends']['from'][1:], ('Balmora', 'its qualifier left out'))
        self.assertEqual(r003['ends']['to'][1:], ("Balmora, Caius Cosades' House", "the interior cell's full name"))
        self.assertTrue(got['in'][0]['ends']['to'][2].startswith('names no place of the game'))

    def test_the_routes_keep_their_points_and_none_of_the_words(self):
        done = pr.write(self.tmp / 'saved', self.tmp / 'repo', NAMES)
        self.assertEqual([(s, w) for s, w, _ in done], [('r002', 'new'), ('r003', 'new'), ('r004', 'new'),
                                                        ('r007', 'new')])
        self.assertEqual(pr.check(self.tmp / 'repo', NAMES, OWN_FILES), [])
        rows = {r['id']: r for r in waypoint_index.read(self.lib)}
        r002 = rows[done[0][2]['id']]
        text = (self.lib / r002['file']).read_text(encoding='ascii')
        self.assertEqual([l for l in text.split('\n') if pr.POINT.match(l)], ['%d %d %d' % p for p in NORTH_CHECKED])
        for words in ('maintainer', 'his', 'rock', 'liked', 'checked', 'nearby', 'colour', 'saved:'):
            self.assertNotIn(words, text + waypoint_index.line_of(r002), words)
        self.assertRegex(r002['description'], GENERATED)
        self.assertEqual(r002['description'], pr.describe(NAMES, NORTH_CHECKED))
        self.assertEqual((r002['from'], r002['title']), ('Seyda Neen', pr.base_title(r002['from'], r002['to'])))
        # a CRLF file keeps its points and its FIND line with LF line ends; the later revision is an alternative
        r003, r004 = rows[done[1][2]['id']], rows[done[2][2]['id']]
        self.assertEqual(r003['title'], "Balmora to Balmora, Caius Cosades' House")
        self.assertEqual(r004['title'], "Balmora to Balmora, Caius Cosades' House (alternative 2)")
        # the names are FROM_to_TO of whole words of the ends; the alternative takes its plain title's name with _2
        self.assertEqual((r003['file'], r004['file']), ('balmora_to_balmora.awpoint', 'balmora_to_balmora_2.awpoint'))
        for r in rows.values():
            if r['id'] != 'r001':
                self.assertTrue(pr.name_keeps_rule(r['file'], r['title']), r)
        raw = (self.lib / r003['file']).read_bytes()
        self.assertNotIn(b'\r', raw)
        self.assertTrue(raw.endswith(b'\n-15259 -12649 565\nFIND door ref 32637\n'), raw[-60:])
        listed = json.loads((self.tmp / 'repo' / pr.RELEASE_FILES).read_text(encoding='utf-8'))
        self.assertEqual(sorted(listed), sorted(['tools/public_routes.py'] + ['%s/%s' % (pr.LIBRARY, r['file'])
                                                                              for r in rows.values() if r['id'] != 'r001']))
        # the next export of the same folder adds nothing
        again = pr.write(self.tmp / 'saved', self.tmp / 'repo', NAMES)
        self.assertEqual([w for _, w, _ in again], ['already'] * 4)
        self.assertEqual(len(waypoint_index.read(self.lib)), 5)

    def test_a_title_in_the_library_is_never_taken_again(self):
        # the library's own route holds the title the first public route would take: it takes an alternative's
        first = pr.plan(self.tmp / 'saved', NAMES, self.tmp / 'repo')['in'][0]
        text = (self.lib / 'index.txt').read_text(encoding='ascii').replace('\tSeyda Neen to Pelagiad\t',
                                                                            '\t%s\t' % first['title_new'], 1)
        (self.lib / 'index.txt').write_text(text, encoding='ascii', newline='\n')
        done = pr.write(self.tmp / 'saved', self.tmp / 'repo', NAMES)
        self.assertEqual(done[0][2]['title'], first['title_new'] + ' (alternative 2)')

    def test_a_route_in_a_room_is_left_out(self):
        # the saved r003 made a route in a room: its INTERIOR line's map name is the text typed on the page. It is left
        # out, and that text reaches neither the library nor the plan
        path = self.tmp / 'saved' / 'to_caius.awpoint'
        raw = path.read_bytes()
        self.assertIn(b'\r\nEXTERIOR\r\n', raw)
        path.write_bytes(raw.replace(b'\r\nEXTERIOR\r\n', b'\r\nINTERIOR "%s"\r\n' % PRIVATE.encode(), 1))
        got = pr.plan(self.tmp / 'saved', NAMES, self.tmp / 'repo')
        self.assertEqual([i['id'] for i in got['in']], ['r002', 'r004', 'r007'])
        self.assertEqual([o['why'] for o in got['out'] if o['id'] == 'r003'],
                         ["a route in a room (an INTERIOR line): no interior is exported, its map name being none "
                          "checked against the game's"])
        self.assertNotIn(PRIVATE, '\n'.join(pr.plan_lines(got, self.tmp / 'repo')))
        done = pr.write(self.tmp / 'saved', self.tmp / 'repo', NAMES)
        self.assertEqual([s for s, _w, _r in done], ['r002', 'r004', 'r007'])
        for rel, data in outputs(self.tmp / 'repo').items():
            self.assertNotIn(PRIVATE.encode(), data, rel)
            self.assertNotIn(b'INTERIOR', data, rel)
        self.assertEqual(pr.check(self.tmp / 'repo', NAMES, OWN_FILES), [])

    def run_main(self, *args):
        """main with ARGS (the test checkout holds no tables of place names: this checkout's are read for it, and plan
        is watched): (its exit, 2 when refused; what it printed; what it said on stderr; how often plan was run)."""
        out, err, real, runs = io.StringIO(), io.StringIO(), pr.plan, []

        def watched(*a, **k):
            runs.append(a)
            return real(*a, **k)
        with mock.patch('sys.stdout', out), mock.patch('sys.stderr', err), \
                mock.patch.object(pr, 'Names', lambda root=None: NAMES), mock.patch.object(pr, 'plan', watched):
            try:
                code = pr.main(list(args))
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue(), len(runs)

    def links(self, *pairs):
        for link, target in pairs:
            os.symlink(os.path.relpath(target, link.parent), link)

    def private_text_in(self, folder):
        return [rel for rel, data in inventory(folder).items()
                if b'seyda_neen_north.awpoint' in data or b'Road (nearby)' in data]

    def out_forms(self):
        """Every kind of --out the plan was once written to, each made here: a new file outside the checkout, a file
        there already, a file in the checkout, a name in the checkout linking out of it (to a file there and to none),
        a name outside linking into it (the same two), a second name of a file in it (a hard link, where the system
        makes one), a file through a link to a folder outside, an empty name."""
        repo, outside, base = self.tmp / 'repo', self.tmp / 'outside', self.tmp / 'links'
        outside.mkdir()
        base.mkdir()
        (outside / 'old.txt').write_bytes(b'an earlier plan\n')
        (repo / 'sample.txt').write_bytes(b'keep\n')
        self.links((repo / 'report', outside / 'old.txt'), (repo / 'report_new', outside / 'absent.txt'),
                   (outside / 'to_sample.txt', repo / 'sample.txt'), (outside / 'to_absent.txt', repo / 'absent.txt'),
                   (base / 'alias', outside))
        forms = [outside / 'new.txt', outside / 'old.txt', repo / 'plan.txt', repo / 'report', repo / 'report_new',
                 outside / 'to_sample.txt', outside / 'to_absent.txt', base / 'alias' / 'plan.txt', '']
        try:
            os.link(repo / 'sample.txt', self.tmp / 'output.txt')
            forms.append(self.tmp / 'output.txt')
        except OSError:
            pass   # no second name for a file here: that form is left out
        return [str(f) for f in forms]

    def test_out_is_refused_whatever_it_names_and_nothing_is_written(self):
        # the plan holds the saved paths' own titles, ends and words: no file this tool could write is sure to stay out
        # of the checkout while it writes (a folder on the way can be moved into it), so it writes none. --out is
        # refused before anything is read, for every command and form: no plan made, nothing printed, no file, link,
        # byte, mode or temporary file changed anywhere, no descriptor left open
        saved, repo = str(self.tmp / 'saved'), str(self.tmp / 'repo')
        forms = self.out_forms()
        before, fds = entries(self.tmp), open_fds()
        calls = [['plan', saved, '--root', repo, '--out', f] for f in forms]
        calls += [['plan', saved, '--root', repo, '--out=' + forms[0]], ['plan', saved, '--root', repo, '--ou', forms[0]],
                  ['write', saved, '--root', repo, '--out', forms[0]], ['check', '--root', repo, '--out', forms[0]]]
        for args in calls:
            with self.subTest(args=' '.join(a for a in args if a not in (saved, repo, '--root'))):
                code, out, err, runs = self.run_main(*args)
                self.assertEqual((code, out, runs), (2, '', 0), err)
                self.assertIn('--out is refused', err)
                self.assertIn('omit --out to print it', err)
                self.assertEqual(entries(self.tmp), before, 'nothing written anywhere')
                self.assertEqual(self.private_text_in(self.tmp / 'repo'), [])
                self.assertEqual(open_fds(), fds, 'no descriptor left open')

    def test_the_plan_is_printed_only(self):
        # without --out the plan is printed: the list an --out file was given (its lines, each with its line end), and
        # nothing is written anywhere; whoever runs it redirects it to a private place of their own
        saved, repo = self.tmp / 'saved', self.tmp / 'repo'
        before, fds = entries(self.tmp), open_fds()
        code, out, err, runs = self.run_main('plan', str(saved), '--root', str(repo))
        self.assertEqual((code, err, runs), (0, '', 1))
        self.assertEqual(entries(self.tmp), before, 'nothing written anywhere')
        self.assertEqual(open_fds(), fds, 'no descriptor left open')
        self.assertEqual(out, '\n'.join(pr.plan_lines(pr.plan(saved, NAMES, repo), repo)) + '\n')
        self.assertIn('(private: it holds the saved paths\' own titles, ends and words; never into the repository)',
                      out.split('\n')[0])
        for private in ('Road (nearby)', 'seyda_neen_north.awpoint'):
            self.assertIn(private, out)
        self.assertEqual(self.private_text_in(repo), [])

    def umask(self, mask):
        old = os.umask(mask)
        self.addCleanup(os.umask, old)

    def test_the_routes_the_index_and_the_release_list_keep_their_mode(self):
        # the public files are readable by all, as before
        self.umask(0o022)
        repo = self.tmp / 'repo'
        pr.write(self.tmp / 'saved', repo, NAMES)
        lib = repo / pr.LIBRARY
        made = [p for p in sorted(lib.glob('*' + waypoint_index.EXT)) if p.name not in OWN_FILES]
        made += [lib / 'index.txt', repo / pr.RELEASE_FILES]   # the files the write made or replaced
        self.assertEqual(len(made), 6, made)
        self.assertEqual({p.name: stat.S_IMODE(os.lstat(p).st_mode) for p in made}, {p.name: 0o644 for p in made})


class ThePlansWords(unittest.TestCase):
    """What the documentation (docs/TOOLKIT_MAP.md "Public routes"), the tool's head, its help and its refusal show of
    plan: printed, and kept only in a private place outside the checkout. A redirection is made by the shell before the
    tool runs, so an example that redirects the plan, copied and run in the checkout, would make the private plan there
    whatever the tool refuses."""

    KEEP = 'a private place of your own, outside the checkout'
    PLAN = 'python3 tools/public_routes.py plan SAVED'

    def section(self):
        text = (ROOT / 'docs' / 'TOOLKIT_MAP.md').read_text(encoding='utf-8')
        start = text.index('\n## Public routes\n')
        return text[start:text.index('\n## ', start + 1)]

    def test_the_copyable_lines_redirect_nothing_into_a_relative_path(self):
        blocks = re.findall(r'^```sh\n(.*?)^```$', self.section(), re.S | re.M)
        lines = [line.split(' #')[0].strip() for block in blocks for line in block.split('\n') if line.strip()]
        for line in lines:
            for target in re.findall(r'>>?\|?\s*([^\s;&|]+)', line):
                self.assertTrue(target.startswith(('/', '~', '$', '&')), 'a redirection into a relative path: ' + line)
            if 'public_routes.py plan' in line:
                self.assertNotRegex(line, r'>|\btee\b', 'the plan printed, never redirected')
        self.assertIn(self.PLAN, lines, 'the plan printed, as it is copied')

    def test_the_warning_comes_before_the_example(self):
        section = ' '.join(self.section().split())
        example = section.index(self.PLAN)
        for warning in ('`--out` is refused', self.KEEP, 'never redirect it into a file in the checkout'):
            self.assertNotEqual(section.find(warning), -1, warning)
            self.assertLess(section.find(warning), example, warning)

    def test_the_head_the_help_and_the_refusal_say_the_same(self):
        doc = pr.__doc__.split('\n')
        first = next(n for n, line in enumerate(doc) if line.startswith('  ' + self.PLAN))
        last = next(n for n in range(first + 1, len(doc)) if not doc[n].startswith(' ' * 20))
        out = io.StringIO()
        with mock.patch('sys.stdout', out), self.assertRaises(SystemExit):
            pr.main(['--help'])
        for what, text in (('the head', '\n'.join(doc[first:last])), ('the help', out.getvalue()),
                           ('the refusal', pr.OUT_REFUSED)):
            self.assertIn(self.KEEP, ' '.join(text.split()), what)
            self.assertNotRegex(text, r'>\s*[A-Za-z]|\btee\b', what)


class Fixture(unittest.TestCase):
    """A saved folder, a checkout it was written into whole (the control) and a checkout to write it into."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.saved = self.tmp / 'saved'
        make_saved(self.saved)
        make_root(self.tmp / 'whole')
        self.assertEqual([w for _s, w, _r in pr.write(self.saved, self.tmp / 'whole', NAMES)], ['new'] * 4)
        self.want = outputs(self.tmp / 'whole')
        self.whole = inventory(self.tmp / 'whole')
        self.repo = self.tmp / 'repo'
        make_root(self.repo)
        self.before = outputs(self.repo)


class CutOff(Fixture):
    """A write cut off by a full disk (the error raised where it is named) leaves a state the check refuses, and the
    next write of the same folder completes it: every output, byte for byte, is that of a write never cut off."""

    def cut_off(self, target, name, fail=None):
        with mock.patch.object(target, name, full_disk_at(getattr(target, name), fail)):
            with self.assertRaises(OSError) as raised:
                pr.write(self.saved, self.repo, NAMES)
        self.assertEqual(raised.exception.errno, errno.ENOSPC)
        got = pr.check(self.repo, NAMES, OWN_FILES)
        self.assertNotEqual(got, [], 'the state the write left is refused')
        return got

    def completed(self, whats):
        listed = []
        done = pr.write(self.saved, self.repo, NAMES, listed)
        self.assertEqual([w for _s, w, _r in done], whats)
        self.assertEqual(outputs(self.repo), self.want)
        self.assertEqual(pr.check(self.repo, NAMES, OWN_FILES), [])
        again = pr.write(self.saved, self.repo, NAMES)
        self.assertEqual([w for _s, w, _r in again], ['already'] * 4)
        self.assertEqual(outputs(self.repo), self.want)
        return listed

    def test_at_the_second_index_line(self):
        got = self.cut_off(waypoint_index, 'add', 2)
        # every route file is in, one of them with its index line: the other three lack it, none is listed
        self.assertEqual(len([p for p in got if 'no line in the library index' in p]), 3, got)
        listed = self.completed(['already', 'indexed', 'indexed', 'indexed'])
        self.assertEqual(len(listed), 4)

    def test_at_the_release_list(self):
        got = self.cut_off(macro_library, 'list_release_files')
        self.assertEqual(len([p for p in got if 'listed 0 times' in p]), 4, got)
        listed = self.completed(['already'] * 4)
        self.assertEqual(len(listed), 4)

    def test_at_the_second_route_file(self):
        got = self.cut_off(pr, 'publish', 2)
        self.assertEqual(len([p for p in got if 'no line in the library index' in p]), 1, got)
        self.completed(['indexed', 'new', 'new', 'new'])

    def test_at_the_first_index_line(self):
        self.cut_off(waypoint_index, 'add', 1)
        self.completed(['indexed'] * 4)

    def test_inside_the_release_list_write(self):
        # the list is written beside itself and moved over it: a disk that fills up mid-write leaves it as it was
        patch, state = cut_at_bytes(b'[')
        with patch, self.assertRaises(OSError):
            pr.write(self.saved, self.repo, NAMES)
        self.assertTrue(state['cut'])
        self.assertEqual((self.repo / pr.RELEASE_FILES).read_bytes(), self.before[pr.RELEASE_FILES])
        self.assertNotEqual(pr.check(self.repo, NAMES, OWN_FILES), [])
        self.completed(['already'] * 4)

    def test_a_staged_route_the_rules_refuse_writes_nothing(self):
        # the whole set is checked before the first file: one route the rules refuse, and nothing is written
        real = pr.route_text

        def wordy(title, frm, to, kept):
            text = real(title, frm, to, kept)
            return text.replace('\nFOLLOWGROUND on\n', '\nFOLLOWGROUND on\n# comment: %s\n' % PRIVATE, 1) \
                if title.startswith('Pelagiad') else text
        with mock.patch.object(pr, 'route_text', wordy), \
                self.assertRaisesRegex(ValueError, 'nothing written: the staged route of saved r007 is refused'):
            pr.write(self.saved, self.repo, NAMES)
        self.assertEqual(outputs(self.repo), self.before)


class OthersFiles(Fixture):
    """A file the write did not make is never written over, cut short or taken away: one that comes at a route's name
    while the write runs, and one there already under a name a writer stages a file by (every writer stages in a
    temporary file of its own). A write cut off in a process of its own leaves no file of its own, so the next write,
    in another process, leaves exactly the files of a write never cut off."""
    LATE = b'AWPOINT 1\nTITLE bytes of another writer, not this write\'s\n'
    SENTINEL = b'sentinel: bytes of another writer, not this write\'s\n'
    FIRST = 'seyda_neen_to_seyda.awpoint'   # the first route file the fixture's write makes

    def late_file(self, extra=()):
        target = self.repo / pr.LIBRARY / self.FIRST
        self.assertIn('%s/%s' % (pr.LIBRARY, self.FIRST), self.want)
        patches, state = arrive_before(target, self.LATE)
        with contextlib.ExitStack() as stack:
            for p in list(patches) + list(extra):
                stack.enter_context(p)
            with self.assertRaises((ValueError, FileExistsError)):
                pr.write(self.saved, self.repo, NAMES)
        self.assertTrue(state['arrived'], 'the other file came just before the write made its own')
        self.assertEqual(target.read_bytes(), self.LATE, 'the other writer\'s bytes are kept')
        self.assertEqual([r for r in waypoint_index.read(self.repo / pr.LIBRARY) if r['file'] == self.FIRST], [],
                         'no index line is given to it')
        got = inventory(self.repo)
        self.assertEqual([k for k in got if k.endswith('.part')], [], 'no temporary file is left')
        self.assertEqual(set(got) - set(self.whole), set(), sorted(got))
        self.assertEqual(got[pr.RELEASE_FILES], self.before[pr.RELEASE_FILES])

    def test_a_file_that_comes_at_a_routes_name_is_kept(self):
        self.late_file()

    def test_a_file_that_comes_is_kept_where_a_file_holds_one_name(self):
        # a file system without a second name for a file (no hard links): the route is made by an exclusive create
        self.late_file([mock.patch('os.link', mock.Mock(side_effect=PermissionError(errno.EPERM, 'no links')))])

    def test_where_a_file_holds_one_name_the_write_is_whole(self):
        with mock.patch('os.link', mock.Mock(side_effect=PermissionError(errno.EPERM, 'no links'))):
            pr.write(self.saved, self.repo, NAMES)
        self.assertEqual(inventory(self.repo), self.whole)

    def planted(self, *where):
        for rel in where:
            path = self.repo / rel
            path.write_bytes(self.SENTINEL)
        done = pr.write(self.saved, self.repo, NAMES)
        self.assertEqual([w for _s, w, _r in done], ['new'] * 4)
        got = inventory(self.repo)
        for rel in where:
            self.assertEqual(got.pop(rel, None), self.SENTINEL, '%s is kept as it was' % rel)
        self.assertEqual(got, self.whole)

    def test_a_route_files_old_staging_name(self):
        self.planted('%s/.%s.part' % (pr.LIBRARY, self.FIRST))

    def test_the_index_old_staging_name(self):
        self.planted('%s/index.txt.%d.part' % (pr.LIBRARY, os.getpid()))

    def test_the_release_lists_old_staging_name(self):
        self.planted('tools/.release-files.json.part')

    def test_the_names_a_writer_tries_first(self):
        pid = os.getpid()
        self.planted('%s/.%s.%d.0.part' % (pr.LIBRARY, self.FIRST, pid), '%s/.index.txt.%d.0.part' % (pr.LIBRARY, pid),
                     'tools/.release-files.json.%d.0.part' % pid)

    def test_the_check_names_a_file_a_write_left(self):
        pr.write(self.saved, self.repo, NAMES)
        where = ('%s/index.txt.123.part' % pr.LIBRARY, '%s/.%s.123.0.part' % (pr.LIBRARY, self.FIRST),
                 'tools/.release-files.json.123.0.part')
        for rel in where:
            (self.repo / rel).write_bytes(self.SENTINEL)
        got = pr.check(self.repo, NAMES, OWN_FILES)
        self.assertEqual(sorted(p.split(':')[0] for p in got), sorted(where), got)
        for rel in where:
            self.assertEqual((self.repo / rel).read_bytes(), self.SENTINEL)

    def in_a_process(self, prefix):
        run = subprocess.run([sys.executable, '-B', '-c', CHILD, str(ROOT), str(self.saved), str(self.repo), prefix],
                             cwd=str(ROOT), capture_output=True, text=True, timeout=600)
        self.assertEqual(run.returncode, 0, run.stderr[-2000:])
        return run.stdout.strip().split('\n')[-1]

    def cut_then_retried(self, prefix):
        self.assertEqual(self.in_a_process(prefix), 'cut')
        self.assertNotEqual(inventory(self.repo), self.whole)
        self.assertEqual(self.in_a_process('-'), 'written')
        got = inventory(self.repo)
        self.assertEqual(sorted(set(got) ^ set(self.whole)), [], 'the same files as a write never cut off')
        self.assertEqual(got, self.whole)
        listed = json.loads(got[pr.RELEASE_FILES].decode('utf-8'))
        lib = [f for f in listed if f.startswith(pr.LIBRARY + '/')]
        self.assertEqual(len(lib), len(set(lib)), 'none listed twice')
        self.assertEqual(len(lib), 4, 'none missing')

    def test_across_processes_cut_in_the_index(self):
        self.cut_then_retried(waypoint_index.HEADER)

    def test_across_processes_cut_in_the_release_list(self):
        self.cut_then_retried('[')

    def test_across_processes_cut_in_a_route_file(self):
        self.cut_then_retried('AWPOINT 1')


class AfterItsMade(Fixture):
    """Another writer's file put at the name of a file this write made, while the write still holds it open (at its
    fsync): through the temporary file a route is given its name from, and, where the file system gives a file one name
    only, at the route's own name; or written over in place there (the same file, the same length). The other writer's
    file is kept whether the write then fails (a full disk) or not, the error names it, and it gets no index line and no
    place in the release list; a partial write of the writer's own is taken away (the controls). A link that fails for
    another reason than the file system's one name stops the write."""
    SENTINEL = b'AWPOINT 1\nTITLE another writer\'s file, put where this write wrote\n'
    FIRST = 'seyda_neen_to_seyda.awpoint'
    ONE_NAME = PermissionError(errno.EPERM, 'Operation not permitted')   # what os.link says without hard links

    def staging(self):
        lib = self.repo / pr.LIBRARY
        return sorted(lib.glob('.%s.*.part' % self.FIRST))

    def the_route(self):
        return [self.repo / pr.LIBRARY / self.FIRST]

    def swapped(self, where, full, extra=()):
        rows = waypoint_index.read(self.repo / pr.LIBRARY)
        patch, state = swap_at_fsync(where, self.SENTINEL, self.tmp / 'other-writer', full)
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch)
            for p in extra:
                stack.enter_context(p)
            with self.assertRaises((OSError, ValueError)) as raised:
                pr.write(self.saved, self.repo, NAMES)
        path = state['swapped']
        self.assertIsNotNone(path, 'the other file was put there')
        self.assertTrue(path.exists(), 'the other writer\'s file is kept: %s' % path)
        self.assertEqual(path.read_bytes(), self.SENTINEL, 'its bytes as it wrote them')
        self.assertIn(str(path), str(raised.exception), 'the error names the path it left')
        self.assertEqual(waypoint_index.read(self.repo / pr.LIBRARY), rows, 'no index line is given')
        self.assertEqual((self.repo / pr.RELEASE_FILES).read_bytes(), self.before[pr.RELEASE_FILES], 'none listed')

    def test_its_staging_file_replaced_then_a_full_disk(self):
        self.swapped(self.staging, True)

    def test_its_route_file_replaced_then_a_full_disk_where_a_file_holds_one_name(self):
        self.swapped(self.the_route, True, [mock.patch('os.link', mock.Mock(side_effect=self.ONE_NAME))])

    def test_its_staging_file_replaced_is_never_given_the_routes_name(self):
        self.swapped(self.staging, False)
        self.assertFalse((self.repo / pr.LIBRARY / self.FIRST).exists())

    def test_its_route_file_replaced_is_never_indexed_where_a_file_holds_one_name(self):
        self.swapped(self.the_route, False, [mock.patch('os.link', mock.Mock(side_effect=self.ONE_NAME))])

    def overwritten(self, where, full, extra=()):
        # another writer writes over the file in place (the same file, the same length): a full disk after it does not
        # make the write take it away; it is kept, named, and gets no index line and no place in the release list
        rows = waypoint_index.read(self.repo / pr.LIBRARY)
        patch, state = overwrite_at_fsync(where, full)
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch)
            for p in extra:
                stack.enter_context(p)
            with self.assertRaises((OSError, ValueError)) as raised:
                pr.write(self.saved, self.repo, NAMES)
        path = state['path']
        self.assertIsNotNone(path, 'the other writer wrote there')
        self.assertTrue(state['same'], 'in place: the same file, its device and inode kept')
        self.assertTrue(path.exists(), 'the file the other writer wrote into is kept: %s' % path)
        self.assertEqual(path.read_bytes(), state['bytes'], 'with the other writer\'s bytes')
        self.assertIsInstance(raised.exception, waypoint_index.ForeignFile)
        self.assertIn(str(path), str(raised.exception), 'the error names the path it left')
        self.assertEqual(waypoint_index.read(self.repo / pr.LIBRARY), rows, 'no index line is given')
        self.assertEqual((self.repo / pr.RELEASE_FILES).read_bytes(), self.before[pr.RELEASE_FILES], 'none listed')

    def test_its_staging_file_overwritten_in_place_then_a_full_disk(self):
        self.overwritten(self.staging, True)

    def test_its_route_file_overwritten_in_place_then_a_full_disk_where_a_file_holds_one_name(self):
        self.overwritten(self.the_route, True, [mock.patch('os.link', mock.Mock(side_effect=self.ONE_NAME))])

    def test_control_its_staging_file_overwritten_in_place_the_fsync_runs(self):
        self.overwritten(self.staging, False)
        self.assertFalse((self.repo / pr.LIBRARY / self.FIRST).exists())

    def test_control_its_route_file_overwritten_in_place_the_fsync_runs_where_a_file_holds_one_name(self):
        self.overwritten(self.the_route, False, [mock.patch('os.link', mock.Mock(side_effect=self.ONE_NAME))])

    def cut_short(self, where, whole, extra=()):
        # every byte flushed, then another writer cuts the file short in place to its first line (a start of what was
        # written) and the sync fails: that is no write of this writer's cut off, so the file is kept, named, and gets
        # no index line and no place in the release list
        index = (self.repo / pr.LIBRARY / 'index.txt').read_bytes()
        patch, state = cut_short_at_fsync(where, True)
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch)
            for p in extra:
                stack.enter_context(p)
            with self.assertRaises((OSError, ValueError)) as raised:
                pr.write(self.saved, self.repo, NAMES)
        path = state['path']
        self.assertIsNotNone(path, 'the other writer cut it short')
        self.assertEqual(state['whole'], whole, 'every byte of it was flushed before')
        self.assertTrue(state['same'], 'in place: the same file, its device and inode kept')
        self.assertTrue(path.exists(), 'the file cut short is kept: %s' % path)
        self.assertEqual(path.read_bytes(), state['bytes'], 'as the other writer left it')
        self.assertIsInstance(raised.exception, waypoint_index.ForeignFile)
        self.assertIn(str(path), str(raised.exception), 'the error names the path it left')
        self.assertEqual((self.repo / pr.LIBRARY / 'index.txt').read_bytes(), index, 'no index line is given')
        self.assertEqual((self.repo / pr.RELEASE_FILES).read_bytes(), self.before[pr.RELEASE_FILES], 'none listed')

    def test_its_staging_file_cut_short_after_its_flush_then_a_full_disk(self):
        self.cut_short(self.staging, self.want['%s/%s' % (pr.LIBRARY, self.FIRST)])

    def test_its_route_file_cut_short_after_its_flush_then_a_full_disk_where_a_file_holds_one_name(self):
        self.cut_short(self.the_route, self.want['%s/%s' % (pr.LIBRARY, self.FIRST)],
                       [mock.patch('os.link', mock.Mock(side_effect=self.ONE_NAME))])

    def test_the_index_staging_file_cut_short_after_its_flush_then_a_full_disk(self):
        # the index's first write in this write: its first line, the library's own route's and the first new route's
        first = b''.join(self.want['%s/index.txt' % pr.LIBRARY].splitlines(True)[:3])
        self.cut_short(lambda: sorted((self.repo / pr.LIBRARY).glob('.index.txt.*.part')), first)

    def sync_fails(self, nth, extra=()):
        # every byte flushed and the sync fails (a full disk), nothing else at the file: it holds exactly what this
        # writer wrote, so it is its own and is taken away
        rows = waypoint_index.read(self.repo / pr.LIBRARY)
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch('os.fsync', full_disk_at(os.fsync, nth)))
            for p in extra:
                stack.enter_context(p)
            with self.assertRaises(OSError) as raised:
                pr.write(self.saved, self.repo, NAMES)
        self.assertEqual(raised.exception.errno, errno.ENOSPC)
        got = inventory(self.repo)
        self.assertEqual([k for k in got if k.endswith('.part')], [], 'its own temporary file is taken away')
        self.assertFalse((self.repo / pr.LIBRARY / self.FIRST).exists(), 'its own route file is taken away')
        self.assertEqual(waypoint_index.read(self.repo / pr.LIBRARY), rows)
        self.assertEqual(got[pr.RELEASE_FILES], self.before[pr.RELEASE_FILES])

    def test_control_a_full_disk_at_the_sync_takes_away_its_own_whole_file(self):
        self.sync_fails(1)   # the first route's temporary file

    def test_control_a_full_disk_at_the_sync_takes_away_its_own_whole_file_where_a_file_holds_one_name(self):
        # its temporary file synced, the link refused, then the route file itself made, flushed whole and its sync fails
        self.sync_fails(2, [mock.patch('os.link', mock.Mock(side_effect=self.ONE_NAME))])

    def partial(self, nth, extra=()):
        # a real partial write of its own (half the route's bytes, then a full disk): its own file is taken away
        rows = waypoint_index.read(self.repo / pr.LIBRARY)
        patch, state = cut_at_bytes(b'AWPOINT 1', nth)
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch)
            for p in extra:
                stack.enter_context(p)
            with self.assertRaises(OSError) as raised:
                pr.write(self.saved, self.repo, NAMES)
        self.assertTrue(state['cut'])
        self.assertEqual(raised.exception.errno, errno.ENOSPC)
        self.assertNotIsInstance(raised.exception, waypoint_index.ForeignFile)
        got = inventory(self.repo)
        self.assertEqual([k for k in got if k.endswith('.part')], [], 'its own temporary file is taken away')
        self.assertEqual(sorted(set(got) - set(inventory(self.tmp / 'whole'))), [])
        self.assertFalse((self.repo / pr.LIBRARY / self.FIRST).exists(), 'its own half-written route is taken away')
        self.assertEqual(waypoint_index.read(self.repo / pr.LIBRARY), rows)
        self.assertEqual(got[pr.RELEASE_FILES], self.before[pr.RELEASE_FILES])

    def test_control_a_partial_write_of_its_own_is_taken_away(self):
        self.partial(1)   # the first route's temporary file

    def test_control_a_partial_write_of_its_own_is_taken_away_where_a_file_holds_one_name(self):
        # its temporary file written whole, the link refused, then the route file itself made and cut half way
        self.partial(2, [mock.patch('os.link', mock.Mock(side_effect=self.ONE_NAME))])

    def test_a_link_that_fails_for_another_reason_stops_the_write(self):
        rows = waypoint_index.read(self.repo / pr.LIBRARY)
        with mock.patch('os.link', mock.Mock(side_effect=OSError(errno.EIO, 'Input/output error'))):
            with self.assertRaises(OSError) as raised:
                pr.write(self.saved, self.repo, NAMES)
        self.assertEqual(raised.exception.errno, errno.EIO)
        got = inventory(self.repo)
        self.assertEqual([k for k in got if k.endswith('.part')], [], 'its temporary file is taken away')
        self.assertFalse((self.repo / pr.LIBRARY / self.FIRST).exists(), 'no route made another way')
        self.assertEqual(waypoint_index.read(self.repo / pr.LIBRARY), rows)
        self.assertEqual(got[pr.RELEASE_FILES], self.before[pr.RELEASE_FILES])


class Names(unittest.TestCase):
    def test_a_name_says_the_places_of_its_title(self):
        for name, title in (('balmora_to_balmora.awpoint', 'Balmora to Balmora'),
                            ('balmora_to_balmora_2.awpoint', 'Balmora to Balmora (alternative 2)'),
                            ('ahanibi_to_kogoruhn.awpoint', 'Ahanibi-Malmus Egg Mine to Kogoruhn'),
                            ('ald_ruhn_to_caius.awpoint', "Ald-ruhn to Balmora, Caius Cosades' House")):
            self.assertTrue(pr.name_keeps_rule(name, title), name)
        for name, title in (('balmora_to_balmora_3.awpoint', 'Balmora to Balmora (alternative 2)'),   # not its N
                            ('balmora_to_balmora.awpoint', 'Balmora to Balmora (alternative 2)'),   # without its _2
                            ('balmora_to_balmora_balmora.awpoint', 'Balmora to Balmora (alternative 2)'),   # no _2
                            # whole words with the _3, 24 characters before .awpoint: over the 22 of the game disk
                            ('ghostgate_to_dagoth_ur_3.awpoint', 'Ghostgate to Dagoth Ur (alternative 3)'),
                            ('seyda_neen_to_balmora_ghostgate.awpoint', 'Seyda Neen to Balmora Ghostgate'),   # 31
                            ('ald_ruhn_to_caius_house.awpoint', "Ald-ruhn to Balmora, Caius Cosades' House"),   # 23
                            ('balmora_to_balmora_2.awpoint', 'Balmora to Balmora'),        # no alternative at all
                            ('ahanibi_malmus_egg_min.awpoint', 'Ahanibi-Malmus Egg Mine to Kogoruhn'),  # a cut slug
                            ('ahanibi_egg_min_to_kogoruhn.awpoint', 'Ahanibi-Malmus Egg Mine to Kogoruhn'),  # cut word
                            ('ahan_to_kogoruhn.awpoint', 'Ahanibi-Malmus Egg Mine to Kogoruhn'),  # cut, whole fits
                            ('fal_to_falensara.awpoint', 'Falensarano to Falensarano'),   # a piece under 4 letters
                            ('ensara_to_falensara.awpoint', 'Falensarano to Falensarano'),  # not a word's start
                            ('balmora_to_2.awpoint', 'Balmora to Balmora (alternative 2)')):   # the number alone
            self.assertFalse(pr.name_keeps_rule(name, title), name)

    def test_a_name_too_long_in_whole_words_is_cut_longest_first(self):
        self.assertEqual(pr.name_stems('Falensarano', 'Falensarano', 22), [])   # falensarano_to_falensarano: 26
        self.assertEqual(pr.cut_stems('Falensarano', 'Falensarano', 22)[0], 'falensara_to_falensara')
        self.assertEqual(pr.cut_stems('Falasmaryon', 'Kogoruhn', 22)[0], 'falasmaryo_to_kogoruhn')
        self.assertEqual(pr.cut_stems('Ashurnabitashpi', 'Ashurnabitashpi', 22)[0], 'ashurnabi_to_ashurnabi')
        self.assertTrue(pr.name_keeps_rule('falensara_to_falensara.awpoint', 'Falensarano to Falensarano'))
        self.assertTrue(pr.name_keeps_rule('falensar_to_falensar_2.awpoint',
                                           'Falensarano to Falensarano (alternative 2)'))

    def test_the_best_name_keeps_the_first_words_and_fits(self):
        stems = pr.name_stems('Ahanibi-Malmus Egg Mine', 'Kogoruhn', 22)   # ahanibi_malmus_to_kogoruhn: 26
        self.assertEqual(stems[0], 'ahanibi_to_kogoruhn')
        self.assertTrue(all(len(s) <= 22 for s in stems))
        self.assertEqual(pr.name_stems('Seyda Neen', 'Pelagiad', 22)[0], 'seyda_neen_to_pelagiad')


class GameNames(unittest.TestCase):
    def test_a_typed_end_takes_the_game_name(self):
        self.assertEqual(NAMES.match("Ald'ruhn"), ('Ald-ruhn', "the game's spelling"))
        self.assertEqual(NAMES.match('Seyda Neen'), ('Seyda Neen', 'as written'))
        self.assertEqual(NAMES.match('Vivec (Silt Strider)'), ('Vivec', 'its qualifier left out'))
        self.assertEqual(NAMES.match('Road (local)'), (None, 'names no place of the game'))
        name, how = NAMES.match('Seyda Neeen')
        self.assertEqual((name, how), ('Seyda Neen', "the game's spelling"))

    def test_an_end_on_open_land_takes_the_cell_or_its_region(self):
        self.assertEqual(NAMES.end_place(-11965, -73535), 'Seyda Neen')
        self.assertIn(NAMES.end_place(-11000, -60000), NAMES.regions | set(NAMES.cell.values()))

    def test_the_regions_take_the_names_the_game_shows(self):
        self.assertIn('Molag Amur Region', NAMES.regions)
        self.assertNotIn('Molag Mar Region', NAMES.regions)
        self.assertIn('Sheogorad Region', NAMES.regions)
        self.assertIn('Solstheim, Isinfier Plains', NAMES.regions)


if __name__ == '__main__':
    unittest.main()
