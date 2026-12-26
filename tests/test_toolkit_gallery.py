# SPDX-License-Identifier: GPL-3.0-only
"""The Toolkit's Gallery: the gallery index format (config/schemas/amiwind-gallery-1.json, docs/GALLERY_INDEX.md), its
intake tools/gallery_index.py, the reader in tools/monitor_read.py, the /gallery/ endpoints of tools/toolkit_serve.py
and the pages (gallery.html, live.html, the shared page list in header.js)."""
import inspect
import io
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import gallery_index  # noqa: E402
import monitor_read  # noqa: E402
import toolkit_serve  # noqa: E402

KIT = ROOT / 'amiwind-toolkit'
PNG = b'\x89PNG\r\n\x1a\n' + b'\0' * 64
MP4 = bytes(range(256)) * 40        # 10240 bytes: enough for byte ranges


def form(media, **extra):
    f = {'media': str(media), 'what': 'The repair window with a worn cuirass', 'who': 'repair-run',
         'where': {'map': 'seyda', 'space': 'interior', 'cell': "Arrille's Tradehouse", 'local': [1, 2, 3],
                   'facing': 90, 'tilt': -5},
         'why': {'todo': ['MY-REPAIR-CHECK']}, 'going_on': 'Confirm repair in play'}
    f.update(extra)
    return f


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.media = self.tmp / 'media'
        (self.media / 'run1' / 'shots').mkdir(parents=True)
        self.still = self.media / 'run1' / 'shots' / 'step 1.png'
        self.clip = self.media / 'run1' / 'shots' / 'walk.mp4'
        self.still.write_bytes(PNG)
        self.clip.write_bytes(MP4)
        (self.media / 'run1' / 'SESSION-REPORT.json').write_text('{"result": "PASS"}', encoding='utf-8')
        self.index = self.tmp / 'gallery' / 'index.json'
        self.auto = {'epoch': 1765400000.0, 'version': '0.0.73-test', 'commit': 'abc1234', 'added_by': 'test'}

    def tearDown(self):
        shutil.rmtree(self.tmp, True)

    def add(self, forms, **kw):
        kw.setdefault('thumbs', False)
        return gallery_index.add(self.index, self.media, forms, kw.pop('auto', self.auto), **kw)

    def data(self):
        return json.loads(self.index.read_text(encoding='utf-8'))


class IntakeTests(Folder):
    def test_the_export_carries_the_marked_entries_and_their_captions_only(self):
        # TOOLKIT-PROGRESS-GALLERY-73: a private gallery, the cool ones published: only the file (under a public name)
        # and the public caption leave; who, where, why, the paths and the session stay
        self.add([form(self.still, public={'caption': 'The repair window in Seyda Neen, v0.0.73', 'publish': True}),
                  form(self.clip, public={'caption': 'Walking the dock', 'publish': False})])
        out, page = self.tmp / 'public' / 'images', self.tmp / 'public' / 'GALLERY.md'
        page.parent.mkdir(parents=True)
        page.write_text('# The gallery\n\nKept text.\n', encoding='utf-8')
        done = gallery_index.export(self.index, self.media, out, page, 'New in v0.0.73')
        self.assertEqual(len(done), 1)
        entry_id, name, how = done[0]
        self.assertEqual(how, 'copied')
        self.assertRegex(name, r'^amiwind-v0\.0\.73-test-the-repair-window-in-seyda-neen-v0-0-73-[0-9a-f]{6}\.png$')
        self.assertEqual((out / name).read_bytes(), PNG)
        self.assertEqual(sorted(p.name for p in out.iterdir()), sorted([name, 'gallery-export.json']))
        manifest = json.loads((out / 'gallery-export.json').read_text(encoding='utf-8'))
        self.assertEqual((manifest['format'], manifest['schema']), ('amiwind-gallery-export', 1))
        self.assertEqual(set(manifest['files'][0]), {'file', 'kind', 'caption', 'version', 'bytes', 'sha256'})
        text = page.read_text(encoding='utf-8')
        self.assertIn('Kept text.', text)
        self.assertIn('## New in v0.0.73', text)
        self.assertIn('![The repair window in Seyda Neen, v0.0.73](images/%s)' % name, text)
        for private in ('repair-run', 'MY-REPAIR-CHECK', 'Arrille', 'run1', 'step 1', str(self.tmp)):
            self.assertNotIn(private, text + json.dumps(manifest), private)
        # again: the same content is left, the section written again (not twice)
        self.assertEqual(gallery_index.export(self.index, self.media, out, page, 'New in v0.0.73')[0][2], 'same')
        self.assertEqual(page.read_text(encoding='utf-8').count('## New in v0.0.73'), 1)
        # a file there with other content is never overwritten, and nothing is copied
        (out / name).write_bytes(b'other')
        with self.assertRaises(gallery_index.Refused):
            gallery_index.export(self.index, self.media, out, page)
        self.assertEqual((out / name).read_bytes(), b'other')
        # the command line
        with redirect_stdout(io.StringIO()) as said:
            rc = gallery_index.main(['export', '--index', str(self.index), '--media-root', str(self.media),
                                     '--out', str(self.tmp / 'second')])
        self.assertEqual(rc, 0)
        self.assertIn('EXPORTED %s %s (copied)' % (entry_id, name), said.getvalue())

    def test_a_still_and_a_clip_with_their_automatic_fields(self):
        done = self.add([form(self.still, links=['session report=%s' % (self.media / 'run1' / 'SESSION-REPORT.json'),
                                                  'source=tools/x.py:12']),
                         form(self.clip, run='run1', macro='walk-the-dock', result='pass',
                              session={'id': 'run1', 'folder': str(self.media / 'run1')})])
        self.assertEqual([how for _, how in done], ['added', 'added'])
        data = self.data()
        self.assertEqual((data['format'], data['schema']), ('amiwind-gallery', 1))
        still, clip = data['entries']
        self.assertEqual((still['media'], still['kind']), ('run1/shots/step 1.png', 'still'))
        self.assertEqual((clip['media'], clip['kind'], clip['run'], clip['macro']), ('run1/shots/walk.mp4', 'clip', 'run1', 'walk-the-dock'))
        self.assertEqual(clip['session'], {'id': 'run1', 'folder': 'run1'})
        self.assertEqual(still['when']['version'], '0.0.73-test')
        self.assertEqual(still['when']['commit'], 'abc1234')
        self.assertEqual(still['when']['epoch'], 1765400000.0)
        self.assertIn('added', still['when'])                  # given a time: the writing time is kept apart
        self.assertEqual(len(still['sha256']), 64)
        self.assertEqual(still['bytes'], len(PNG))
        self.assertEqual(still['links'], [{'label': 'session report', 'path': 'run1/SESSION-REPORT.json'},
                                          {'label': 'source', 'ref': 'tools/x.py:12'}])
        self.assertNotEqual(still['id'], clip['id'])
        # no description typed: written from the fields in the guide's pattern (what; for what; where; who)
        self.assertTrue(still['description_composed'])
        self.assertEqual(still['description'], "The repair window with a worn cuirass, taken to confirm repair in play for "
                                               "MY-REPAIR-CHECK; Arrille's Tradehouse; taken by repair-run.")
        self.assertIn("repair-run's session run1", clip['description'])
        self.assertEqual(gallery_index.check(self.index, self.media), [])

    def test_a_typed_description_is_kept(self):
        self.add([form(self.still, description='The window, open on a worn cuirass.')])
        e = self.data()['entries'][0]
        self.assertEqual(e['description'], 'The window, open on a worn cuirass.')
        self.assertNotIn('description_composed', e)

    def test_refusals_write_nothing(self):
        bad = [form(self.still, what=''), form(self.still, where={}), form(self.still, why={}),
               form(self.tmp / 'outside.png'), form(self.media / 'missing.png'), form(self.still, when={'epoch': 1}),
               form(self.still, public={'caption': '', 'publish': True}), form(self.still, where={'map': 'x', 'space': 'cave'}),
               form(self.still, who=''), form(self.still, colour='red'), form(self.still, why={'todo': ['not an id!']})]
        (self.tmp / 'outside.png').write_bytes(PNG)
        for f in bad:
            with self.assertRaises(gallery_index.Refused, msg=repr(f)):
                self.add([form(self.clip), f])
        self.assertFalse(self.index.exists(), 'a refused batch writes nothing')

    def test_an_automated_run_without_its_fields_is_listed_incomplete(self):
        self.add([{'media': str(self.still), 'who': 'a-run'}], allow_incomplete=True)
        e = self.data()['entries'][0]
        self.assertEqual(e['incomplete'], ['where', 'why', 'what', 'description'])
        self.assertTrue(e['description'])                      # never empty
        self.assertIn('none', e['where'])
        row = monitor_read.Gallery(self.index, self.media).row(e, 0)
        self.assertNotIn('error', row)                         # incomplete, not broken

    def test_again_refused_skipped_or_replaced_keeping_the_id(self):
        self.add([form(self.still)])
        first = self.data()['entries'][0]['id']
        with self.assertRaises(gallery_index.Refused):
            self.add([form(self.still)])
        self.assertEqual([h for _, h in self.add([form(self.still), form(self.clip)], skip_existing=True)], ['skipped', 'added'])
        self.assertEqual(len(self.data()['entries']), 2)
        self.add([form(self.still, what='Again')], update=True)
        entries = self.data()['entries']
        self.assertEqual((entries[0]['id'], entries[0]['what']), (first, 'Again'))

    def test_one_time_per_file(self):
        self.add([form(self.still), form(self.clip)], auto=[dict(self.auto, epoch=1000.0), dict(self.auto, epoch=2000.0)])
        self.assertEqual([e['when']['epoch'] for e in self.data()['entries']], [1000.0, 2000.0])
        rows = gallery_index.listing(self.index)
        self.assertEqual([e['kind'] for e in rows], ['clip', 'still'])        # newest first

    def test_a_named_extra_folder(self):
        docs = self.tmp / 'docs-images'
        docs.mkdir()
        (docs / 'shot.png').write_bytes(PNG)
        roots = [str(self.media), 'docs=%s' % docs]
        gallery_index.add(self.index, roots, [form(docs / 'shot.png')], self.auto, thumbs=False)
        e = self.data()['entries'][0]
        self.assertEqual(e['media'], '@docs/shot.png')
        g = monitor_read.Gallery(self.index, self.media, {'docs': docs})
        self.assertEqual(g.media_file('@docs/shot.png'), (docs / 'shot.png').resolve())
        self.assertNotIn('error', g.row(e, 0))
        with self.assertRaises(monitor_read.Refused):
            monitor_read.Gallery(self.index, self.media).media_file('@docs/shot.png')

    def test_the_commit_and_version_of_a_checkout(self):
        repo = self.tmp / 'repo'
        (repo / '.git' / 'refs' / 'heads').mkdir(parents=True)
        (repo / '.git' / 'HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
        (repo / '.git' / 'refs' / 'heads' / 'main').write_text('a' * 40 + '\n', encoding='utf-8')
        (repo / 'VERSION').write_text('0.0.99-dev1\n', encoding='utf-8')
        self.assertEqual(gallery_index.repo_head(repo), 'a' * 40)
        self.assertEqual(gallery_index.repo_version(repo), '0.0.99-dev1')
        # a worktree: .git is a file naming its folder, the branch ref lives in the common folder (packed here)
        wt = self.tmp / 'wt'
        admin = repo / '.git' / 'worktrees' / 'wt'
        admin.mkdir(parents=True)
        wt.mkdir()
        (wt / '.git').write_text('gitdir: %s\n' % admin, encoding='utf-8')
        (admin / 'HEAD').write_text('ref: refs/heads/side\n', encoding='utf-8')
        (admin / 'commondir').write_text('../..\n', encoding='utf-8')
        (repo / '.git' / 'packed-refs').write_text('# pack-refs\n%s refs/heads/side\n' % ('b' * 40), encoding='utf-8')
        self.assertEqual(gallery_index.repo_head(wt), 'b' * 40)

    def test_check_finds_a_broken_entry(self):
        self.add([form(self.still)])
        data = self.data()
        data['entries'].append({'id': 'broken-1', 'kind': 'still', 'media': 'run1/shots/gone.png', 'who': 'x'})
        self.index.write_text(json.dumps(data), encoding='utf-8')
        problems = gallery_index.check(self.index, self.media)
        self.assertEqual(len(problems), 1)
        self.assertIn('broken-1', problems[0])
        self.assertIn('no such file', problems[0])

    def test_the_command_line(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = gallery_index.main(['add', '--index', str(self.index), '--media-root', str(self.media), '--media', str(self.still),
                                     '--who', 'me', '--what', 'A still', '--where-map', 'balmora', '--where-global', '1 2 3',
                                     '--why-todo', 'MY-CHECK', '--version', '0.0.1', '--commit', 'c0ffee', '--no-thumbs'])
        self.assertEqual(rc, 0)
        self.assertRegex(out.getvalue(), r'GALLERY ADDED \S+ still run1/shots/step 1\.png')
        e = self.data()['entries'][0]
        self.assertEqual((e['where']['global'], e['why']['todo'], e['when']['commit']), ([1.0, 2.0, 3.0], ['MY-CHECK'], 'c0ffee'))
        with redirect_stdout(io.StringIO()):
            self.assertEqual(gallery_index.main(['check', '--index', str(self.index), '--media-root', str(self.media)]), 0)
            self.assertEqual(gallery_index.main(['add', '--index', str(self.index), '--media-root', str(self.media),
                                                 '--media', str(self.clip), '--who', 'me', '--no-thumbs']), 2)

    def test_a_batch_with_its_own_times_kept_going_past_a_refusal(self):
        # an import of older files: each file its own time and version, an unknown field written N/A, one bad form listed and
        # the others added; run again, nothing is added twice
        batch = {'forms': [{'media': str(self.still), 'who': 'N/A', 'what': 'A still of the dock'},
                           {'media': str(self.media / 'gone.png'), 'who': 'N/A'},
                           {'media': str(self.clip), 'who': 'a-job', 'where': {'none': 'N/A: no record gives the place'}}],
                 'auto': [{'epoch': 1000.0, 'version': 'v0.0.56', 'version_from': 'the folder name'}, {'epoch': 1500.0},
                          {'epoch': 2000.0, 'commit': 'abc', 'commit_from': 'the image name'}]}
        args = ['add', '--index', str(self.index), '--media-root', str(self.media), '--form', str(self.tmp / 'batch.json'),
                '--allow-incomplete', '--skip-existing', '--keep-going', '--no-thumbs']
        (self.tmp / 'batch.json').write_text(json.dumps(batch), encoding='utf-8')
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(gallery_index.main(args), 0)
        self.assertIn('GALLERY REFUSED %s' % (self.media / 'gone.png'), out.getvalue())
        still, clip = self.data()['entries']
        self.assertEqual((still['when']['epoch'], still['when']['version'], still['when']['version_from']), (1000.0, 'v0.0.56', 'the folder name'))
        self.assertEqual((clip['when']['epoch'], clip['when']['commit'], clip['when']['commit_from']), (2000.0, 'abc', 'the image name'))
        self.assertEqual(still['description'], 'A still of the dock.')            # N/A is never written into the description
        self.assertEqual(clip['description'], "A clip; taken by a-job.")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(gallery_index.main(args), 0)
        self.assertEqual(len(self.data()['entries']), 2, 'run again: nothing twice')
        (self.tmp / 'batch.json').write_text(json.dumps({'forms': batch['forms'], 'auto': [{'colour': 'red'}] * 3}), encoding='utf-8')
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(gallery_index.main(args), 2)                       # only automatic fields in "auto"

    def test_an_auto_filled_entry_a_written_one_and_one_written_over_it(self):
        # TOOLKIT-PROGRESS-GALLERY-73: an auto-filler indexes a file that had no entry and says how it found each field; it
        # never replaces a written entry; a written entry put over its entry is "written" and keeps that history
        filled = {'tagger': 'my-filler 1', 'at': '2026-12-10 23:50 +0200 / 2026-12-10 21:50 UTC',
                  'sources': {'who': 'from the path: run1', 'where': 'from the session: the shot line'}}
        auto = {'media': str(self.still), 'who': 'run1', 'where': {'map': 'seyda', 'local': [1, 2, 3]},
                'indexed_by': 'auto-filler', 'was_unindexed': True, 'auto_filled': filled}
        self.add([auto], allow_incomplete=True, skip_existing=True)
        self.add([form(self.clip)])
        a, w = self.data()['entries']
        self.assertEqual((a['indexed_by'], a['was_unindexed'], a['auto_filled']['sources']['who']), ('auto-filler', True, 'from the path: run1'))
        self.assertIn('what', a['incomplete'])                             # what it shows needs eyes: description missing
        self.assertNotIn('indexed_by', w)                                  # a written entry
        # the auto-filler never replaces a written entry (with --skip-existing it leaves it; with --update it is refused)
        over = dict(auto, media=str(self.clip))
        self.assertEqual(self.add([over], allow_incomplete=True, skip_existing=True)[0][1], 'skipped')
        with self.assertRaises(gallery_index.Refused):
            self.add([over], allow_incomplete=True, update=True)
        # written over the auto-filled one: written now, first indexed by the auto-filler, its sources kept, the id kept
        self.add([form(self.still, description='The dock at dusk, for MY-REPAIR-CHECK.')], update=True)
        now = self.data()['entries'][0]
        self.assertEqual((now['id'], now['indexed_by'], now['first_indexed_by'], now['was_unindexed']), (a['id'], 'written', 'auto-filler', True))
        self.assertEqual(now['auto_filled'], a['auto_filled'])
        self.assertNotIn('incomplete', now)
        # the reader hands the page all of it, as a row without an error
        doc = monitor_read.Gallery(self.index, self.media).answer(monitor_read.MediaScan(self.media).files(), 3)
        row = {r['media']: r for r in doc['entries']}['run1/shots/step 1.png']
        self.assertEqual((row['indexed_by'], row['first_indexed_by'], row['was_unindexed']), ('written', 'auto-filler', True))
        self.assertEqual(row['auto_filled']['sources']['who'], 'from the path: run1')
        self.assertNotIn('error', row)
        # the form is checked
        for bad in ({'indexed_by': 'robot'}, {'was_unindexed': 'yes'}, {'auto_filled': filled},
                    {'indexed_by': 'auto-filler'}, {'indexed_by': 'auto-filler', 'auto_filled': {'colour': 'x'}}):
            with self.assertRaises(gallery_index.Refused, msg=bad):
                gallery_index.make_entry(dict(form(self.still), **bad), self.media, self.auto)


class ReaderTests(Folder):
    def test_error_rows_newest_first_and_unindexed(self):
        self.add([form(self.still)], auto=dict(self.auto, epoch=1000.0))
        data = self.data()
        data['entries'].append({'id': 'bad', 'kind': 'still', 'media': '../x.png', 'description': 'x'})
        data['entries'].append(dict(data['entries'][0], id='newer', when=dict(data['entries'][0]['when'], epoch=3000.0)))
        self.index.write_text(json.dumps(data), encoding='utf-8')
        g = monitor_read.Gallery(self.index, self.media)
        now = time.time()
        old = self.media / 'run1' / 'old.png'
        old.write_bytes(PNG)
        os.utime(old, (now - 10 * 86400, now - 10 * 86400))
        doc = g.answer(monitor_read.MediaScan(self.media).files(), 3)
        self.assertEqual([r['id'] for r in doc['entries']], ['newer', 'g' + doc['entries'][1]['id'][1:], 'bad'])
        self.assertEqual(doc['errors'], 1)
        bad = doc['entries'][2]
        self.assertIn('invalid media path', bad['error'])
        self.assertIn('no time', bad['error'])
        self.assertEqual([f['media'] for f in doc['unindexed']['files']], ['run1/shots/walk.mp4'])
        self.assertEqual(doc['unindexed']['older'], 1)
        self.assertEqual(g.entry('newer')['id'], 'newer')
        with self.assertRaises(monitor_read.Refused):
            g.entry('../x')

    def test_the_local_path_of_a_file_in_each_folder(self):
        # the viewer's Copy path: the file as the server's machine names it, for the main folder and two named ones
        inbox, docs = self.tmp / 'inbox', self.tmp / 'docs'
        for folder in (inbox / '2026-12-10', docs):
            folder.mkdir(parents=True)
        (inbox / '2026-12-10' / 'from a phone.jpg').write_bytes(PNG)
        (docs / 'map.png').write_bytes(PNG)
        g = monitor_read.Gallery(self.index, self.media, {'inbox': inbox, 'docs': docs})
        self.assertEqual(g.local_path('run1/shots/step 1.png'), str(self.media.resolve() / 'run1' / 'shots' / 'step 1.png'))
        self.assertEqual(g.local_path('@inbox/2026-12-10/from a phone.jpg'), str(inbox.resolve() / '2026-12-10' / 'from a phone.jpg'))
        self.assertEqual(g.local_path('@docs/map.png'), str(docs.resolve() / 'map.png'))
        for bad in ('@nothing/x.png', '../x.png', '@docs'):
            self.assertIsNone(g.local_path(bad), bad)
        # on Windows the path has its drive letter and backslashes, ready for an upload dialog
        from pathlib import PureWindowsPath
        g.media = PureWindowsPath('E:/Media/clips')
        g.roots = {'inbox': PureWindowsPath('E:/Media/inbox'), 'docs': PureWindowsPath('E:/Work/docs/images')}
        self.assertEqual(g.local_path('v0.0.72-dev9/run 3/x.png'), 'E:\\Media\\clips\\v0.0.72-dev9\\run 3\\x.png')
        self.assertEqual(g.local_path('@inbox/2026-12-10/a.mp4'), 'E:\\Media\\inbox\\2026-12-10\\a.mp4')
        self.assertEqual(g.local_path('@docs/map.png'), 'E:\\Work\\docs\\images\\map.png')
        # every row the page gets carries it: an entry and an unindexed file
        self.add([form(self.still)])
        doc = monitor_read.Gallery(self.index, self.media).answer(monitor_read.MediaScan(self.media).files(), 3)
        self.assertEqual(doc['entries'][0]['local_path'], str(self.media.resolve() / 'run1' / 'shots' / 'step 1.png'))
        self.assertEqual(doc['unindexed']['files'][0]['local_path'], str(self.media.resolve() / 'run1' / 'shots' / 'walk.mp4'))

    def test_posters_by_name_in_the_page_order_and_in_the_rows(self):
        # the poster cache: one name per media path, size and whole-second time; made in the page's order (the recent files
        # without an entry, the entries newest first, the older loose files); each row names its poster once it exists
        name = monitor_read.poster_name('run1/shots/walk.mp4', 10240, 1765400000.9)
        self.assertRegex(name, monitor_read.POSTER_NAME)
        self.assertRegex(name, monitor_read.THUMB_NAME)
        self.assertEqual(name, monitor_read.poster_name('run1/shots/walk.mp4', 10240, 1765400000))
        self.assertNotEqual(name, monitor_read.poster_name('run1/shots/walk.mp4', 10241, 1765400000))
        self.assertNotEqual(name, monitor_read.poster_name('run1/shots/walk.mp4', 10240, 1765400001))
        now = time.time()
        old = self.media / 'run1' / 'old.png'
        old.write_bytes(PNG)
        os.utime(old, (now - 10 * 86400, now - 10 * 86400))
        self.add([form(self.still)], auto=dict(self.auto, epoch=now - 100))
        plan = gallery_index.poster_plan(self.index, [str(self.media)], 3, now)
        self.assertEqual([p[3] for p in plan], ['run1/shots/walk.mp4', 'run1/shots/step 1.png', 'run1/old.png'])
        st = self.clip.stat()
        self.assertEqual(plan[0][0], monitor_read.poster_name('run1/shots/walk.mp4', st.st_size, st.st_mtime))
        self.assertEqual([p[2] for p in plan], ['clip', 'still', 'still'])
        g = monitor_read.Gallery(self.index, self.media)
        doc = g.answer(monitor_read.MediaScan(self.media).files(), 3)
        self.assertEqual((doc['entries'][0]['poster'], doc['unindexed']['files'][0]['poster']), (None, None))
        self.assertEqual(doc['posters'], {'made': 0, 'missing': 2, 'failed': 0})
        before = g.poster_stamp()
        thumbs = self.index.parent / 'thumbs'
        thumbs.mkdir(exist_ok=True)
        for p in plan[:2]:
            (thumbs / p[0]).write_bytes(b'\xff\xd8\xff')
        g._posters = (None, 0.0, frozenset(), frozenset())          # as after POSTER_RELIST_S
        doc = g.answer(monitor_read.MediaScan(self.media).files(), 3)
        self.assertEqual(doc['entries'][0]['poster'], plan[1][0])
        self.assertEqual(doc['unindexed']['files'][0]['poster'], plan[0][0])
        self.assertEqual(doc['posters'], {'made': 2, 'missing': 0, 'failed': 0})
        self.assertNotEqual(g.poster_stamp(), before)
        self.assertEqual(g.thumb_file(plan[0][0]).name, plan[0][0])
        # the server's media scan of every folder: no stat per entry; before it has finished, the entry's recorded size and
        # time name its poster, so the pictures show at once after a restart
        sizes = {rel: (size, mtime) for rel, size, mtime in monitor_read.MediaScan(self.media).files()}
        for given in (sizes, 'unknown'):
            got = g.answer(monitor_read.MediaScan(self.media).files(), 3, sizes=given, slim=True)
            self.assertEqual(got['entries'][0]['poster'], plan[1][0], given)
            self.assertNotIn('error', got['entries'][0])
        self.assertEqual(g.answer(None, 3, sizes={}, slim=True)['entries'][0]['error'], 'media run1/shots/step 1.png: no such file')
        # a file the maker could not read is in its failed list: its row says so instead of "not made yet"
        (thumbs / plan[0][0]).rename(thumbs / (plan[0][0] + '.moved'))
        (thumbs / monitor_read.POSTERS_FAILED).write_text(json.dumps({plan[0][0]: {'media': plan[0][3], 'kind': 'clip'}}),
                                                         encoding='utf-8')
        g._posters = (None, 0.0, frozenset(), frozenset())
        doc = g.answer(monitor_read.MediaScan(self.media).files(), 3)
        self.assertEqual((doc['unindexed']['files'][0]['poster'], doc['unindexed']['files'][0].get('poster_failed')), (None, True))
        self.assertNotIn('poster_failed', doc['entries'][0])
        self.assertEqual(doc['posters'], {'made': 1, 'missing': 0, 'failed': 1})

    def test_posters_are_made_for_stills_and_clips(self):
        ffmpeg = shutil.which('ffmpeg')
        if not ffmpeg:
            self.skipTest('ffmpeg is not installed')
        import subprocess
        # a real still and a real one-second clip (the fixtures above are only headers)
        still, clip = self.media / 'run1' / 'real still.png', self.media / 'run1' / 'real clip.mp4'
        for out, args in ((still, ['-f', 'lavfi', '-i', 'testsrc=size=640x360:rate=1', '-frames:v', '1']),
                          (clip, ['-f', 'lavfi', '-i', 'testsrc=size=320x240:rate=10', '-t', '1', '-pix_fmt', 'yuv420p'])):
            subprocess.run([ffmpeg, '-loglevel', 'error', '-y'] + args + [str(out)], check=True, timeout=120)
        made, there, failed = gallery_index.fill_posters(self.index, [str(self.media)], ffmpeg, jobs=2)
        self.assertEqual((made, there), (2, 0))
        self.assertEqual(sorted(f[0] for f in failed), ['run1/shots/step 1.png', 'run1/shots/walk.mp4'])   # header-only fixtures
        for f, rel in ((still, 'run1/real still.png'), (clip, 'run1/real clip.mp4')):
            st = f.stat()
            poster = self.index.parent / 'thumbs' / monitor_read.poster_name(rel, st.st_size, st.st_mtime)
            self.assertTrue(poster.is_file() and poster.read_bytes()[:3] == b'\xff\xd8\xff', rel)
        kept = gallery_index.read_failed_posters(self.index.parent / 'thumbs')
        self.assertEqual(sorted(v['media'] for v in kept.values()), ['run1/shots/step 1.png', 'run1/shots/walk.mp4'])
        made, there, failed = gallery_index.fill_posters(self.index, [str(self.media)], ffmpeg, jobs=2)
        self.assertEqual((made, there, failed), (0, 2, []))                    # nothing made twice, the failures not retried
        made, there, failed = gallery_index.fill_posters(self.index, [str(self.media)], ffmpeg, jobs=2, retry=True)
        self.assertEqual((made, len(failed)), (0, 2))                         # tried again on request, still unreadable
        # a failed file that is written again gets a new poster name, and is tried again
        subprocess.run([ffmpeg, '-loglevel', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=size=320x240:rate=10', '-t', '1',
                        '-pix_fmt', 'yuv420p', str(self.clip)], check=True, timeout=120)
        made, there, failed = gallery_index.fill_posters(self.index, [str(self.media)], ffmpeg, jobs=2)
        self.assertEqual((made, there, failed), (1, 2, []))
        kept = gallery_index.read_failed_posters(self.index.parent / 'thumbs')
        self.assertEqual([v['media'] for v in kept.values()], ['run1/shots/step 1.png'])     # the old name left the list

    def test_a_watching_posters_run_leaves_out_a_round_when_nothing_changed(self):
        # GALLERY-POSTERS-FULL-RESCAN-77: a watching run planned and checked every file of the gallery on every round
        # (28,659 files, about 82 s, for no new poster); now a round runs only when the index, the thumbs folder or a
        # still or clip changed since the last one, the Toolkit server's own rule (posters_round)
        rounds, sleeps = [], []

        class Done(Exception):
            pass

        def fake_fill(index, root, ffmpeg, limit=None, jobs=None, report=None, retry=False, files=None, **kw):
            rounds.append(sorted(files))
            return 0, len(files), []

        def fake_sleep(seconds):
            sleeps.append(seconds)
            if len(sleeps) == 2:            # a new clip arrives after two rounds' worth of waiting
                (self.media / 'run1' / 'new clip.mp4').write_bytes(MP4)
            if len(sleeps) == 4:
                raise Done()

        with mock.patch.object(gallery_index, 'fill_posters', fake_fill), \
                mock.patch.object(gallery_index.time, 'sleep', fake_sleep), \
                mock.patch.object(gallery_index.shutil, 'which', lambda name: '/usr/bin/ffmpeg'), \
                redirect_stdout(io.StringIO()):
            gallery_index._SCANS.clear()
            with self.assertRaises(Done):
                gallery_index.main(['posters', '--index', str(self.index), '--media-root', str(self.media),
                                    '--watch', '1'])
        gallery_index._SCANS.clear()
        # the first round; the second and third looks saw nothing new and made no plan; the new clip made one round
        self.assertEqual(rounds, [['run1/shots/step 1.png', 'run1/shots/walk.mp4'],
                                  ['run1/new clip.mp4', 'run1/shots/step 1.png', 'run1/shots/walk.mp4']])
        self.assertEqual(len(sleeps), 4)

    def test_the_posters_key_follows_the_index_the_thumbs_and_the_files(self):
        gallery_index._SCANS.clear()
        files = gallery_index.scan_media([str(self.media)])
        key = gallery_index.posters_key(self.index, files)
        self.assertEqual(gallery_index.posters_key(self.index, gallery_index.scan_media([str(self.media)])), key)
        self.index.parent.mkdir(parents=True, exist_ok=True)
        self.index.write_text('{}', encoding='utf-8')                      # the index written
        key2 = gallery_index.posters_key(self.index, files)
        self.assertNotEqual(key2, key)
        (self.index.parent / 'thumbs').mkdir()                              # a thumbs folder made (a poster written)
        key3 = gallery_index.posters_key(self.index, files)
        self.assertNotEqual(key3, key2)
        self.clip.write_bytes(MP4 + b'more')                                # a clip written again
        os.utime(self.clip, (time.time() + 5, time.time() + 5))
        changed = dict(files)
        changed['run1/shots/walk.mp4'] = (self.clip, self.clip.stat().st_size, self.clip.stat().st_mtime)
        self.assertNotEqual(gallery_index.posters_key(self.index, changed), key3)
        gallery_index._SCANS.clear()

    def test_paths_that_are_refused(self):
        for bad in ('', '/etc/x.png', 'a/../b.png', './a.png', 'a\\b.png', '@docs', '@/x.png', 'a//b.png', '.hidden/x.png'):
            with self.assertRaises(monitor_read.Refused, msg=bad):
                monitor_read.gallery_parts(bad)
        self.assertEqual(monitor_read.gallery_parts("v1/b (2) [x]'s & co.png"), ['v1', "b (2) [x]'s & co.png"])

    def test_the_scan_sees_a_new_file_and_skips_home_and_hidden_folders(self):
        scan = monitor_read.MediaScan(self.media)
        self.assertEqual(sorted(f[0] for f in scan.files()), ['run1/shots/step 1.png', 'run1/shots/walk.mp4'])
        for skipped in ('home', '.cache'):
            (self.media / 'run1' / skipped).mkdir()
            (self.media / 'run1' / skipped / 'x.png').write_bytes(PNG)
        (self.media / 'run2').mkdir()
        (self.media / 'run2' / 'new.webm').write_bytes(MP4)
        self.assertEqual(sorted(f[0] for f in scan.files()), ['run1/shots/step 1.png', 'run1/shots/walk.mp4', 'run2/new.webm'])
        # a clip that grows in place (still being recorded) leaves its folder's time alone: a recent file is looked at again
        with open(self.clip, 'ab') as f:
            f.write(b'\0' * 1000)
        self.assertEqual({f[0]: f[1] for f in scan.files()}['run1/shots/walk.mp4'], self.clip.stat().st_size)
        # one that has been still for longer than FRESH_S is not (one stat per folder for the old ones)
        old = time.time() - 2 * monitor_read.MediaScan.FRESH_S
        os.utime(self.still, (old, old))
        scan = monitor_read.MediaScan(self.media)
        scan.files()
        with open(self.still, 'ab') as f:
            f.write(b'\0' * 10)
        os.utime(self.still, (old, old))
        self.assertEqual({f[0]: f[1] for f in scan.files()}['run1/shots/step 1.png'], len(PNG))


class FillingTests(Folder):
    """Filling the index from what is there and looking it up (tools/gallery_intake.py): records, the auto-filler, the
    lookup of one task, the receipt check, the per-version digest, and a session's batch with one auto object for all."""

    def setUp(self):
        super().setUp()
        import gallery_intake
        self.gi = gallery_intake
        self.got = self.tmp / 'received'
        self.got.mkdir()
        self.roots = [str(self.media), 'got=%s' % self.got]

    def records(self, *recs, name='recs.jsonl'):
        p = self.tmp / name
        p.write_text(''.join(json.dumps(r) + '\n' for r in recs), encoding='utf-8')
        return p

    def entry(self, media):
        return next(e for e in self.data()['entries'] if e['media'] == media)

    def test_records_go_in_once_with_their_sources_and_a_received_picture_under_its_kept_copy(self):
        (self.got / 'photo.jpg').write_bytes(PNG)
        kept = self.media / 'kept' / 'photo.jpg'
        kept.parent.mkdir()
        kept.write_bytes(PNG)
        recs = self.records(
            {'media': {'value': str(self.still), 'source': 'the run folder'},
             'when': {'value': '2026-12-04 14:31:10 +02:00 (message time)', 'source': 'the session log'},
             'who': {'value': 'repair-run', 'source': 'the job list'}, 'what': {'value': 'The repair window', 'source': 'x'},
             'where': {'value': 'map id seyda; local XYZ 1 2 3; facing 90; tilt N/A', 'source': 'the HUD'},
             'why': {'value': 'MY-REPAIR-73, N/A', 'source': 'the brief'}, 'version': {'value': '0.0.73-dev2 (the image)'}},
            {'media': {'value': str(self.still)}, 'what': {'value': 'a second record of the same file'}},
            {'media': {'value': str(self.got / 'photo.jpg')}, 'who': {'value': 'the maintainer'},
             'links': {'value': [str(kept)]}, 'by': {'value': 'his pictures'}},
            {'media': {'value': str(self.media / 'gone.png')}})
        counts = self.gi.import_records(self.index, self.roots, [recs], copies_from=('got',), say=lambda line: None)
        self.assertEqual((counts['added'], counts['not_sent'], counts['refused']), (2, 2, 0))
        e = self.entry('run1/shots/step 1.png')
        self.assertEqual((e['who'], e['what'], e['why'], e['when']['version']),
                         ('repair-run', 'The repair window', {'todo': ['MY-REPAIR-73']}, 'v0.0.73-dev2'))
        import calendar
        self.assertEqual(e['when']['epoch'], calendar.timegm((2026, 12, 4, 12, 31, 10, 0, 0, 0)))   # its offset kept
        self.assertEqual((e['where']['map'], e['where']['local'], e['where']['facing']), ('seyda', [1.0, 2.0, 3.0], 90.0))
        self.assertIn('the session log; as recorded', e['provenance']['sources']['when'])
        self.assertEqual(e['provenance']['by'], 'records (recs.jsonl)')
        his = self.entry('kept/photo.jpg')                         # under its kept copy, the received file a link
        self.assertEqual((his['who'], his['provenance']['by']), ('the maintainer', 'his pictures'))
        self.assertIn('entered under its kept copy', his['provenance']['sources']['media'])
        again = self.gi.import_records(self.index, self.roots, [recs], copies_from=('got',), say=lambda line: None)
        self.assertEqual((again['added'], again['written_again'], again['had_entry']), (0, 0, 2))

    def test_a_record_writes_over_the_auto_filler_and_a_changed_record_is_written_again(self):
        rep, _ = self.gi.autofill(self.index, self.roots, write=True, git=False, say=lambda line: None)
        self.assertEqual(rep['added'], 2)
        self.assertEqual(self.entry('run1/shots/walk.mp4')['indexed_by'], 'auto-filler')
        rec = {'media': {'value': str(self.clip)}, 'who': {'value': 'the maintainer'}, 'what': {'value': 'the dock walk'},
               'why': {'value': 'DOCK-73'}}
        recs = self.records(rec)
        left = self.gi.import_records(self.index, self.roots, [recs], say=lambda line: None)
        self.assertEqual(left['had_entry'], 1)                     # without --over-auto the auto-filled entry stays
        over = self.gi.import_records(self.index, self.roots, [recs], over_auto=True, say=lambda line: None)
        self.assertEqual(over['written_again'], 1)
        e = self.entry('run1/shots/walk.mp4')
        self.assertEqual((e['indexed_by'], e['first_indexed_by'], e['what']), ('written', 'auto-filler', 'the dock walk'))
        rec['why'] = {'value': 'DOCK-73, PIER-73'}
        recs = self.records(rec)
        self.assertEqual(self.gi.import_records(self.index, self.roots, [recs], say=lambda line: None)['written_again'], 0)
        self.assertEqual(self.gi.import_records(self.index, self.roots, [recs], refresh=True,
                                                say=lambda line: None)['written_again'], 1)
        self.assertEqual(self.entry('run1/shots/walk.mp4')['why'], {'todo': ['DOCK-73', 'PIER-73']})

    def test_a_run_resolves_each_folder_once_and_still_follows_a_link_out(self):
        dirs = {}
        rel, path = gallery_index.resolve_in(str(self.still), [str(self.media)], dirs)
        self.assertEqual((rel, path), ('run1/shots/step 1.png', self.still.resolve()))
        self.assertIn(str(self.still.parent), dirs)
        self.assertIsNone(gallery_index.resolve_in(str(self.media / 'run1' / '..' / '..'), [str(self.media)], dirs))
        outside = self.tmp / 'outside.png'
        outside.write_bytes(PNG)
        link = self.media / 'run1' / 'shots' / 'link.png'
        try:
            link.symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest('no symbolic links here')
        self.assertIsNone(gallery_index.resolve_in(str(link), [str(self.media)], dirs))   # its file is outside

    def test_the_auto_filler_reads_the_path_the_session_the_hints_and_the_time(self):
        run = self.media / 'v0.0.73' / 'markrecall73' / 'run1'
        (run / 'logs').mkdir(parents=True)
        (run / 'shots').mkdir()
        (run / 'SESSION-REPORT.json').write_text(json.dumps({
            'tag': 'run1', 'map': 'seyda', 'result': 'PASS: 3 shots',
            'image': 'build/2026_12_10_v0.0.73-dev2_full_62148d27a/image'}), encoding='utf-8')
        clock = lambda s: ':'.join(('12', '00', '%02d' % s))  # noqa: E731
        (run / 'session-places.json').write_text(json.dumps({'format': 'amiwind-session-places', 'version': 1, 'events': [
            {'kind': 'command', 'at': clock(1), 'command': 'coc seyda'},
            {'kind': 'in play', 'at': clock(5), 'map': 'seyda', 'map_file': 'maps/seyda-chim.chim', 'local': [1, 2, 3]},
            {'kind': 'command', 'at': clock(9), 'command': 'dbg hud on'},
            {'kind': 'shot', 'at': clock(10), 'name': 'dock', 'local': [4, 5, 6.5]},
            {'kind': 'shot', 'at': clock(11), 'name': 'bad', 'local': [4, 5]}]}), encoding='utf-8')
        # a log beside it is never read: its other place for the same shot must not appear
        (run / 'logs' / 'steps.log').write_text('%s shot dock at local 9 9 9\n' % clock(12), encoding='utf-8')
        (run / 'script.txt').write_text('# the event lines (DBG-EVENTS-73)\ncmd x\n', encoding='utf-8')
        for n in ('dock', 'map1', 'menu'):
            (run / 'shots' / (n + '.png')).write_bytes(PNG)
        (self.media / 'mine').mkdir()
        (self.media / 'mine' / 'sent.png').write_bytes(PNG)
        (self.got / 'x.png').write_bytes(PNG)
        t = (run / 'shots' / 'dock.png').stat().st_mtime
        hints = {'folders': {'mine': 'the maintainer', '@got': 'the maintainer'},
                 'jobs': [{'name': 'markrecall73', 'who': 'markrecall73', 'items': ['TOOLKIT-X-73'], 'source': 'the job list'},
                          {'name': 'busy', 'since': t - 10, 'until': t + 10}],
                 'builds': [{'since': t - 5, 'until': t + 5, 'who': 'nightly'}]}
        rep, forms = self.gi.autofill(self.index, self.roots, hints, write=True, git=False, say=lambda line: None)
        by = {Path(f['media']).name: f for f in forms}
        dock = by['dock.png']
        self.assertEqual((dock['who'], dock['why'], dock['run'], dock['result']),
                         ('markrecall73', {'todo': ['TOOLKIT-X-73']}, 'run1', 'PASS'))
        self.assertEqual((dock['where']['map'], dock['where']['local']), ('seyda', [4.0, 5.0, 6.5]))
        self.assertIn('session-places.json, the shot "dock"', dock['auto_filled']['sources']['where'])
        self.assertIn('after the console command "dbg hud on"', dock['auto_filled']['sources']['where'])
        self.assertEqual([Path(x.split('=', 1)[1]).name for x in dock['links'] if x.startswith('places=')],
                         ['session-places.json'])
        self.assertFalse([x for x in dock['links'] if x.endswith('.log')])
        self.assertEqual(dock['going_on'], 'the event lines (DBG-EVENTS-73)')
        self.assertEqual(by['map1.png']['where']['local'], [1.0, 2.0, 3.0])
        self.assertEqual(by['menu.png']['where']['scene'], 'the start menu')
        self.assertEqual((by['sent.png']['who'], by['x.png']['who']), ('the maintainer', 'the maintainer'))
        e = self.entry('v0.0.73/markrecall73/run1/shots/dock.png')
        self.assertEqual((e['indexed_by'], e['was_unindexed'], e['when']['version'], e['when']['commit']),
                         ('auto-filler', True, 'v0.0.73', '62148d27a'))
        self.assertEqual(rep['written'], True)
        # a file nothing names: the time names the jobs and builds that ran then
        self.assertEqual(by['walk.mp4']['who'], 'one of: busy, build nightly')
        lone = self.gi.Hints({'jobs': [{'name': 'busy', 'since': 0, 'until': 1}]})
        self.assertEqual(lone.at_time(0.5), ['busy'])
        self.assertIsNone(lone.for_folder('nobody73', 'v0.0.73'))

    def test_the_lookup_of_a_task_puts_the_chosen_persons_stills_first(self):
        self.add([form(self.still, who='the maintainer', what='the door frame floats')])
        self.add([form(self.clip)], auto=dict(self.auto, epoch=self.auto['epoch'] + 60))
        lines = self.gi.item_lines(self.index, self.roots, 'MY-REPAIR-CHECK', first_who='The Maintainer',
                                   page='http://x/gallery.html?item=%s')
        self.assertTrue(lines[0].startswith('GALLERY: 2 (1 stills, 1 clips), newest'))
        self.assertTrue(lines[0].endswith('; http://x/gallery.html?item=MY-REPAIR-CHECK'))
        self.assertTrue(lines[1].lstrip().startswith('FIRST') and 'the door frame floats' in lines[1])
        self.assertIn("map seyda, interior, cell Arrille's Tradehouse", lines[1])
        self.assertTrue(lines[1].endswith(self.still.resolve().as_posix()))     # the media folder as resolved
        self.assertEqual(self.gi.item_lines(self.index, self.roots, 'NONE-73'), ['GALLERY: no still or clip names NONE-73'])

    def test_a_receipt_naming_a_still_without_an_entry_is_caught(self):
        self.add([form(self.still), form(self.clip)])
        (self.media / 'run1' / 'shots' / 'new.png').write_bytes(PNG)
        main = self.media.resolve().as_posix()                    # the main folder's own path, as the index resolves it
        missing, notes = self.gi.receipt(self.index, self.roots, 'stills: %s/run1/shots/step 1.png and %s/run1/shots/new.png'
                                         % (main, main))
        self.assertEqual(missing, ['run1/shots/new.png'])
        missing, _ = self.gi.receipt(self.index, self.roots, 'every still in clips\\run1\\shots\\ (all)', names=['clips'])
        self.assertEqual(missing, ['run1/shots/new.png'])          # a folder named is walked; another way of naming it
        self.assertEqual(self.gi.receipt(self.index, self.roots, 'clips/run1/shots/*.png', names=['clips'])[0], [])
        missing, notes = self.gi.receipt(self.index, self.roots, 'clips/run1/shots/gone.png', names=['clips'])
        self.assertEqual((missing, notes), ([], ['run1/shots/gone.png is named but not there']))
        with redirect_stdout(io.StringIO()) as out:
            rc = gallery_index.main(['receipt', '--index', str(self.index), '--media-root', str(self.media),
                                     '--names', 'clips', 'see clips/run1/shots/new.png'])
        self.assertEqual(rc, 1)
        self.assertIn('NO ENTRY run1/shots/new.png', out.getvalue())

    def test_the_digest_is_a_page_per_version_without_the_provenance_and_only_when_the_index_moved(self):
        self.add([form(self.still, provenance={'by': 'SECRET-SOURCE'}), form(self.clip, what='N/A')],
                 auto=dict(self.auto, version='v0.0.73-dev2'))
        out = self.tmp / 'digest'
        written, why = self.gi.digest(self.index, out, now=1000)
        self.assertEqual((written, why), (['v0.0.73-dev2.md'], 'made'))
        page = (out / 'v0.0.73-dev2.md').read_text(encoding='utf-8')
        self.assertIn('- run1/shots/step 1.png (still, ', page)
        self.assertIn("The repair window with a worn cuirass | place: map seyda, interior, cell Arrille's Tradehouse", page)
        self.assertIn('for MY-REPAIR-CHECK', page)
        self.assertNotIn('SECRET-SOURCE', page)
        self.assertIn('- run1/shots/walk.mp4 (clip, ', page)
        self.assertNotIn('N/A', page.split('walk.mp4', 1)[1].splitlines()[0])
        self.assertIsNone(self.gi.digest(self.index, out, now=2000)[0])            # the index has not moved
        self.index.write_text(self.index.read_text(encoding='utf-8') + ' ', encoding='utf-8')
        self.assertIsNone(self.gi.digest(self.index, out, now=1300)[0])            # moved, but under ten minutes
        self.assertEqual(self.gi.digest(self.index, out, now=1700), ([], 'made'))  # made; no page changed

    def test_a_sessions_batch_with_one_auto_object_gives_each_file_its_own_time(self):
        os.utime(self.still, (1765000000, 1765000000))
        os.utime(self.clip, (1765000100, 1765000100))
        batch = self.tmp / 'batch.json'
        batch.write_text(json.dumps({'forms': [form(self.still), form(self.clip)],
                                     'auto': {'version': 'v0.0.73-dev2', 'commit': 'abc1234', 'commit_from': 'the image'}}),
                         encoding='utf-8')
        with redirect_stdout(io.StringIO()):
            rc = gallery_index.main(['add', '--index', str(self.index), '--media-root', str(self.media), '--form', str(batch),
                                     '--no-thumbs'])
        self.assertEqual(rc, 0)
        still, clip = self.entry('run1/shots/step 1.png'), self.entry('run1/shots/walk.mp4')
        self.assertEqual((still['when']['epoch'], clip['when']['epoch']), (1765000000, 1765000100))
        self.assertEqual((clip['when']['version'], clip['when']['commit']), ('v0.0.73-dev2', 'abc1234'))


class ServerPosterTests(Folder):
    """The previews made by the Toolkit server itself, on a thread of its own, whenever a gallery is set."""

    def setUp(self):
        super().setUp()
        H = toolkit_serve.Handler
        self.saved = (H.gallery, H.gallery_files, H._posters_key, H.posters_jobs, H.posters_status, H.posters_ffmpeg)

    def tearDown(self):
        H = toolkit_serve.Handler
        H.gallery, H.gallery_files, H._posters_key, H.posters_jobs, H.posters_status, H.posters_ffmpeg = self.saved
        super().tearDown()

    def test_the_server_makes_the_missing_previews_from_its_own_scan(self):
        H = toolkit_serve.Handler
        self.add([form(self.still)])
        made = []

        def fake_poster(ffmpeg, src, dest, kind):           # no ffmpeg needed: the round, not the picture, is tested
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(b'\xff\xd8\xff')
            made.append((kind, Path(src).name))
            return True
        H.gallery = monitor_read.Gallery(self.index, self.media)
        H.gallery_files = toolkit_serve.GalleryFiles(self.media)
        H._posters_key, H.posters_jobs = None, 2
        with mock.patch.object(gallery_index, 'poster', fake_poster), \
                mock.patch.object(gallery_index.monitor_read, 'MediaScan', side_effect=AssertionError('a second scan')):
            self.assertIsNone(H.posters_round('ffmpeg'))           # before the server's first scan: nothing to look at
        H.gallery_files.once()
        with mock.patch.object(gallery_index, 'poster', fake_poster), \
                mock.patch.object(gallery_index.monitor_read, 'MediaScan', side_effect=AssertionError('a second scan')):
            done = H.posters_round('ffmpeg')
            self.assertEqual((done['made'], done['there'], done['failed']), (2, 0, 0))
            self.assertEqual(sorted(made), [('clip', 'walk.mp4'), ('still', 'step 1.png')])
            self.assertIsNone(H.posters_round('ffmpeg'))           # nothing changed since: no round at all
            (self.media / 'run1' / 'new.png').write_bytes(PNG)
            H.gallery_files.once()
            done = H.posters_round('ffmpeg')
            self.assertEqual((done['made'], done['there']), (1, 2))
        # the cache is the thumbs folder beside the index, named by each file's path, size and time: kept across restarts
        thumbs = self.index.parent / 'thumbs'
        for f in (self.still, self.clip, self.media / 'run1' / 'new.png'):
            st = f.stat()
            rel = f.relative_to(self.media).as_posix()
            self.assertTrue((thumbs / monitor_read.poster_name(rel, st.st_size, st.st_mtime)).is_file(), rel)
        H._posters_key = None                                       # a restart: nothing is made again
        with mock.patch.object(gallery_index, 'poster', fake_poster):
            self.assertEqual(H.posters_round('ffmpeg')['made'], 0)

    def test_without_ffmpeg_the_server_says_so_and_stops(self):
        H = toolkit_serve.Handler
        self.add([form(self.still)])
        H.posters_ffmpeg, H.gallery = None, monitor_read.Gallery(self.index, self.media)
        with mock.patch('shutil.which', return_value=None), redirect_stdout(io.StringIO()) as out:
            H.gallery_posters()                                    # returns at once: no thread left looping
        self.assertEqual(H.posters_status['on'], False)
        self.assertIn('no ffmpeg', H.posters_status['error'])
        self.assertIn('no ffmpeg', out.getvalue())

    def test_the_setting_turns_it_off_or_sets_its_pace(self):
        every = toolkit_serve.Handler.POSTERS_EVERY
        self.assertEqual(toolkit_serve.posters_setting({}), (every, None))
        self.assertEqual(toolkit_serve.posters_setting({'gallery_posters': False}), (0.0, None))
        self.assertEqual(toolkit_serve.posters_setting({'gallery_posters': {'every': 120, 'jobs': 2}}), (120.0, 2))
        self.assertEqual(toolkit_serve.posters_setting({'gallery_posters': {'every': 120}}, 0, None), (0.0, None))
        self.assertEqual(toolkit_serve.posters_setting({'gallery_posters': {'every': 'x', 'jobs': 'y'}}), (every, None))
        html = (KIT / 'gallery.html').read_text(encoding='utf-8')
        self.assertIn('S.posters = c.body.posters || null;', html)
        self.assertIn('the server makes them, looking again every', html)


class ServerTests(unittest.TestCase):
    """The /gallery/ endpoints through a real server on a free port of this machine."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        media = cls.tmp / 'media'
        (media / 'run').mkdir(parents=True)
        (media / 'run' / 'a.png').write_bytes(PNG)
        (media / 'run' / 'b.mp4').write_bytes(MP4)
        (media / 'run' / 'steps.log').write_text('shot a at local 1 2 3\n', encoding='utf-8')
        (media / 'run' / 'late.png').write_bytes(PNG)
        # names with spaces, older than the unindexed window (so the list above stays one file): the download test's
        old = time.time() - 10 * 86400
        for name, body in (('my shot 1.png', PNG), ('a walk.webm', MP4)):
            (media / 'run' / name).write_bytes(body)
            os.utime(media / 'run' / name, (old, old))
        cls.index = cls.tmp / 'g' / 'index.json'
        auto = {'epoch': time.time(), 'version': '0.0.73-test', 'commit': 'abc1234'}
        gallery_index.add(cls.index, media, [form(media / 'run' / 'a.png', links=['steps=%s' % (media / 'run' / 'steps.log')]),
                                             form(media / 'run' / 'b.mp4')], auto, thumbs=False)
        data = json.loads(cls.index.read_text(encoding='utf-8'))
        data['entries'].append({'id': 'broken', 'kind': 'clip', 'media': 'run/none.mp4'})
        cls.index.write_text(json.dumps(data), encoding='utf-8')
        (cls.index.parent / 'thumbs').mkdir()
        (cls.index.parent / 'thumbs' / 'x.jpg').write_bytes(b'\xff\xd8\xff')
        H = toolkit_serve.Handler
        cls.saved = (H.gallery, H.gallery_files, H.gallery_days)
        H.gallery = monitor_read.Gallery(cls.index, media)
        H.gallery_files = toolkit_serve.GalleryFiles(media)
        H.gallery_files.once()
        H.gallery_days = 3.0
        cls.server = toolkit_serve.ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = 'http://127.0.0.1:%d' % cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        toolkit_serve.Handler.gallery, toolkit_serve.Handler.gallery_files, toolkit_serve.Handler.gallery_days = cls.saved
        shutil.rmtree(cls.tmp, True)

    def get(self, path, headers=None):
        req = urllib.request.Request(self.base + path, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()

    def test_index_with_a_still_a_clip_an_error_row_and_an_unindexed_file(self):
        status, _, body = self.get('/gallery/index.json')
        doc = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual(sorted(r['kind'] for r in doc['entries']), ['clip', 'clip', 'still'])
        self.assertEqual(doc['errors'], 1)
        self.assertEqual([r['id'] for r in doc['entries'] if r.get('error')], ['broken'])
        self.assertEqual([f['media'] for f in doc['unindexed']['files']], ['run/late.png'])
        self.assertNotIn('known', doc)
        self.assertNotIn('raw', doc)
        # the SLIM list: what the table shows and filters by; the place, the links and the what come with the entry
        self.assertTrue(doc['slim'])
        self.assertEqual(doc['checked'], 'scan')
        still = [r for r in doc['entries'] if r['kind'] == 'still'][0]
        for key in ('links', 'where', 'what', 'session', '_problems', 'file'):
            self.assertNotIn(key, still)
        self.assertEqual(set(still['when']), {'epoch', 'version', 'commit'})
        self.assertTrue(still['description'] and still['id'] and still['local_path'])
        self.assertNotIn('poster', still)                     # none made yet: the slim row leaves an empty field out
        self.assertIn('media run/none.mp4: no such file', [r for r in doc['entries'] if r.get('error')][0]['error'])
        stamp = json.loads(self.get('/gallery/stamp.json')[2])
        self.assertTrue(stamp['ok'] and stamp['index'] and stamp['scan'] >= 1)
        cfg = json.loads(self.get('/gallery/config.json')[2])
        self.assertTrue(cfg['index'])
        self.assertIn('on', cfg['posters'])                   # the server's own preview maker, as the page shows it
        entry = json.loads(self.get('/gallery/entry/%s.json' % still['id'])[2])
        self.assertEqual(len(entry['entry']['sha256']), 64)
        self.assertEqual(entry['row']['links'][0], {'label': 'steps', 'path': 'run/steps.log'})
        self.assertEqual((entry['row']['what'], entry['row']['where']['map']), (entry['entry']['what'], entry['entry']['where']['map']))
        self.assertEqual(entry['row']['file'], [len(PNG), int((self.tmp / 'media' / 'run' / 'a.png').stat().st_mtime)])

    def test_the_list_is_made_once_sent_compressed_and_revalidated(self):
        # TOOLKIT-PROGRESS-GALLERY-73: the list was composed again for every request, a stat per entry, and sent whole
        # (21 MB in 105 s at 12,000 entries): it is made once per version of the index, the scan and the posters, kept
        # with its gzip form, and a page that has it gets a 304
        status, headers, body = self.get('/gallery/index.json')
        etag = headers['ETag']
        self.assertEqual((status, headers['Cache-Control']), (200, 'no-cache'))
        status, headers, packed = self.get('/gallery/index.json', {'Accept-Encoding': 'gzip'})
        import gzip
        self.assertEqual((status, headers['Content-Encoding'], headers['ETag']), (200, 'gzip', etag))
        self.assertEqual(gzip.decompress(packed), body)
        self.assertEqual(self.get('/gallery/index.json', {'If-None-Match': etag})[0], 304)
        made = toolkit_serve.Handler.gallery_cache[1]
        self.get('/gallery/index.json')
        self.assertIs(toolkit_serve.Handler.gallery_cache[1], made)                 # not made again
        # a new entry is a new version of the index: a new list, a new ETag
        data = json.loads(self.index.read_text(encoding='utf-8'))
        data['entries'].append(dict(data['entries'][0], id='copy-of-a'))
        self.index.write_text(json.dumps(data), encoding='utf-8')
        try:
            # while the warm-up thread runs, a page's request gets the list as last made at once (never waits for a
            # new one) and the list says its version, so the page asks again until it has the newest
            self.assertEqual(toolkit_serve.Handler.make_gallery_list(stale_ok=True)[0], etag)
            ready = toolkit_serve.Handler.make_gallery_list()       # what the warm-up thread does soon after a change
            status, headers, body = self.get('/gallery/index.json', {'If-None-Match': etag})
            self.assertEqual(status, 200)
            self.assertNotEqual(headers['ETag'], etag)
            self.assertEqual((headers['ETag'], body), ready[:2])                # the page got the list made beforehand
            made = json.loads(body)
            self.assertEqual(made['version'], json.loads(self.get('/gallery/stamp.json')[2])['version'])
            self.assertEqual(set(made['made']), {'at', 'read_s', 'list_s'})
            self.assertIn('copy-of-a', [r.get('id') for r in json.loads(body)['entries']])
        finally:
            data['entries'].pop()
            self.index.write_text(json.dumps(data), encoding='utf-8')

    def test_the_slim_row(self):
        row = {'n': 3, 'id': 'x', 'kind': 'clip', 'media': 'a/b.mp4', 'what': 'w' * 50, 'who': 'job', 'description': 'd' * 900,
               'when': {'epoch': 1.0, 'stamp': 's', 'version': 'v1', 'commit': 'c', 'build': 'b'}, 'where': {'map': 'm'},
               'why': {'todo': ['T-1'], 'register': [], 'note': None}, 'links': [{'label': 'l', 'path': 'p'}],
               'provenance': {'by': 'someone', 'confidence': 'high'}, 'indexed_by': 'auto-filler', 'was_unindexed': True,
               'auto_filled': {'tagger': 't', 'at': 'when', 'sources': {'who': 'from the path: x', 'where': 'from the session: y'}},
               'poster': 'p-0123456789abcdef0123.jpg', 'thumb': None, 'file': [1, 2], 'incomplete': []}
        s = monitor_read.slim_row(row)
        self.assertEqual(sorted(s), ['auto_filled', 'description', 'description_cut', 'id', 'indexed_by', 'kind', 'media', 'n',
                                     'poster', 'provenance', 'was_unindexed', 'when', 'who', 'why'])
        self.assertEqual(len(s['description']), monitor_read.SLIM_TEXT)
        self.assertEqual(s['when'], {'epoch': 1.0, 'version': 'v1', 'commit': 'c'})
        self.assertEqual(s['why'], {'todo': ['T-1']})
        self.assertEqual(s['auto_filled'], {'at': 'when', 'kinds': ['from the path', 'from the session'],
                                            'sources': {'who': 'from the path: x'}})

    def test_media_with_byte_ranges_and_content_types(self):
        status, headers, body = self.get('/gallery/media/run/b.mp4')
        self.assertEqual((status, headers['Content-Type'], headers['Accept-Ranges'], body), (200, 'video/mp4', 'bytes', MP4))
        status, headers, body = self.get('/gallery/media/run/b.mp4', {'Range': 'bytes=100-199'})
        self.assertEqual((status, headers['Content-Range'], body), (206, 'bytes 100-199/%d' % len(MP4), MP4[100:200]))
        status, headers, body = self.get('/gallery/media/run/b.mp4', {'Range': 'bytes=-16'})
        self.assertEqual((status, body), (206, MP4[-16:]))
        status, headers, _ = self.get('/gallery/media/run/b.mp4', {'Range': 'bytes=99999-'})
        self.assertEqual((status, headers['Content-Range']), (416, 'bytes */%d' % len(MP4)))
        status, headers, _ = self.get('/gallery/media/run/b.mp4', {'If-None-Match': headers.get('ETag') or self.get('/gallery/media/run/b.mp4')[1]['ETag']})
        self.assertEqual(status, 304)
        self.assertEqual(self.get('/gallery/media/run/a.png')[1]['Content-Type'], 'image/png')
        self.assertEqual(self.get('/gallery/text/run/steps.log')[1]['Content-Type'], 'text/plain; charset=utf-8')
        self.assertEqual(self.get('/gallery/thumb/x.jpg')[1]['Content-Type'], 'image/jpeg')

    def test_download_saves_and_open_shows(self):
        # the viewer's Download (?download=1: an attachment under the file's own name) and Open file (the plain address:
        # shown in the browser), for a still and a clip, names with spaces included
        for path, name, ctype, body in (('run/a.png', 'a.png', 'image/png', PNG), ('run/b.mp4', 'b.mp4', 'video/mp4', MP4),
                                        ('run/my%20shot%201.png', 'my shot 1.png', 'image/png', PNG),
                                        ('run/a%20walk.webm', 'a walk.webm', 'video/webm', MP4)):
            status, headers, got = self.get('/gallery/media/' + path)
            self.assertEqual((status, headers['Content-Type'], got), (200, ctype, body), path)
            self.assertNotIn('Content-Disposition', headers, path)
            status, headers, got = self.get('/gallery/media/' + path + '?download=1')
            self.assertEqual((status, got), (200, body), path)
            self.assertEqual(headers['Content-Disposition'], toolkit_serve.content_disposition(name), path)
            self.assertIn('filename="%s"' % name, headers['Content-Disposition'])
            self.assertNotIn('Content-Disposition', self.get('/gallery/media/' + path + '?download=0')[1], path)
        status, headers, got = self.get('/gallery/media/run/b.mp4?download=1', {'Range': 'bytes=0-9'})
        self.assertEqual((status, got, headers['Content-Disposition'][:11]), (206, MP4[:10], 'attachment;'))
        cd = toolkit_serve.content_disposition
        self.assertEqual(cd('my shot 1.png'), 'attachment; filename="my shot 1.png"; filename*=UTF-8\'\'my%20shot%201.png')
        self.assertEqual(cd('Café "x".png'), 'attachment; filename="Caf_ _x_.png"; filename*=UTF-8\'\'Caf%C3%A9%20%22x%22.png')

    def test_nothing_outside_the_folders(self):
        for path in ('/gallery/media/../g/index.json', '/gallery/media/run/steps.log', '/gallery/text/run/a.png%2f..%2f..%2fx',
                     '/gallery/media/%2e%2e/x.png', '/gallery/thumb/../index.json', '/gallery/media/run/none.png',
                     '/gallery/entry/..%2fx.json', '/gallery/nothing'):
            status = self.get(path)[0]
            self.assertIn(status, (400, 404), path)

    def test_without_an_index(self):
        H = toolkit_serve.Handler
        saved = H.gallery
        H.gallery = None
        try:
            self.assertFalse(json.loads(self.get('/gallery/config.json')[2])['index'])
            self.assertEqual(self.get('/gallery/index.json')[0], 404)
        finally:
            H.gallery = saved

    def test_byte_range_parsing(self):
        br = toolkit_serve.byte_range
        self.assertEqual(br('bytes=0-9', 100), (0, 9))
        self.assertEqual(br('bytes=90-', 100), (90, 99))
        self.assertEqual(br('bytes=95-200', 100), (95, 99))
        self.assertEqual(br('bytes=-10', 100), (90, 99))
        self.assertIsNone(br(None, 100))
        self.assertIsNone(br('bytes=0-1,4-5', 100))
        self.assertEqual(br('bytes=100-', 100), 'unsatisfiable')
        self.assertEqual(br('bytes=5-2', 100), 'unsatisfiable')


class SettingsTests(unittest.TestCase):
    """A Toolkit started without --gallery serves the gallery its settings file names. The file is written by the settings
    command (tools/gallery_index.py settings, tools/gallery_intake.py write_settings), never by the server: every gallery
    endpoint is read only, and a page of another site cannot change anything there. (The server's one write is the Faces
    page's rankings file, with --faces only: tests/test_face_gallery.py.)"""

    SAVED = ('gallery', 'gallery_files', 'gallery_days', 'gallery_fixed', 'gallery_settings', 'gallery_cache',
             'settings_seen', 'settings_looked', 'settings_error')

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.media = cls.tmp / 'my media'
        (cls.media / 'run').mkdir(parents=True)
        (cls.media / 'run' / 'a.png').write_bytes(PNG)
        cls.index = cls.tmp / 'my gallery' / 'index.json'
        gallery_index.add(cls.index, cls.media, [form(cls.media / 'run' / 'a.png')],
                          {'epoch': time.time(), 'version': '0.0.73-test', 'commit': 'abc1234'}, thumbs=False)
        cls.settings = cls.tmp / 'settings' / 'settings.json'
        H = toolkit_serve.Handler
        cls.saved = {name: getattr(H, name) for name in cls.SAVED}
        H.gallery, H.gallery_files, H.gallery_fixed, H.gallery_settings = None, None, False, cls.settings
        H.settings_seen = H.settings_looked = H.settings_error = None
        cls.server = toolkit_serve.ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = 'http://127.0.0.1:%d' % cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        H = toolkit_serve.Handler
        if H.gallery_files is not None and H.gallery_files is not cls.saved['gallery_files']:
            H.gallery_files.stopped = True
        for name, value in cls.saved.items():
            setattr(H, name, value)
        shutil.rmtree(cls.tmp, True)

    def call(self, path, method='GET', body=None):
        data = json.dumps(body).encode('utf-8') if body is not None else None
        headers = {'Content-Type': 'text/plain', 'Origin': 'http://example.org'} if body is not None else {}
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            text = e.read()
            try:
                return e.code, json.loads(text)
            except ValueError:
                return e.code, {'page': text.decode('utf-8', 'replace')}

    @staticmethod
    def look_again():
        toolkit_serve.Handler.settings_looked = None       # the two seconds between looks at the file, skipped here

    def set_gallery(self, *args):
        with redirect_stdout(io.StringIO()) as out:
            rc = gallery_index.main(['settings', '--index', str(self.index), '--settings', str(self.settings)] + list(args))
        return rc, out.getvalue()

    def test_the_settings_command_sets_the_gallery_and_the_server_follows_the_file(self):
        import gallery_intake
        self.look_again()
        cfg = self.call('/gallery/config.json')[1]
        self.assertEqual((cfg['index'], cfg['can_set'], cfg['settings'], cfg['chosen']), (False, True, str(self.settings), None))
        # the page shows the command; a settings file other than the default is named in it
        self.assertIn('python3 tools/gallery_index.py settings --index ', cfg['set_command'])
        self.assertIn('--settings ', cfg['set_command'])
        self.assertNotIn('--settings', toolkit_serve.settings_command(toolkit_serve.default_settings()))
        # what is wrong is said, and nothing is kept
        for index, media, says in (('my gallery/index.json', [str(self.media)], 'full path'),
                                   (str(self.tmp / 'my gallery' / 'index.txt'), [], '.json file'),
                                   (str(self.tmp / 'nowhere' / 'index.json'), [], 'does not exist'),
                                   (str(self.index), [str(self.tmp / 'no such folder')], 'existing folder'),
                                   ('', [], 'missing')):
            with self.assertRaises(monitor_read.Refused) as refused:
                gallery_intake.write_settings(index, media, self.settings)
            self.assertIn(says, str(refused.exception))
        self.assertFalse(self.settings.exists())
        # nothing can be written through the server: a POST (as a page of any site can send one, text/plain and no
        # preflight) or any other method is not taken anywhere, and no file appears
        for path in ('/gallery/settings.json', '/gallery/index.json', '/monitor/runs.json'):
            for method in ('POST', 'PUT', 'DELETE', 'PATCH'):
                self.assertIn(self.call(path, method, {'index': str(self.index), 'media': [str(self.media)]})[0],
                              (405, 501), (path, method))
        self.assertFalse(self.settings.exists())
        # the command keeps the file's other keys and writes the gallery's location
        self.settings.parent.mkdir(parents=True)
        self.settings.write_text('{"gallery_posters": {"every": 0}}\n', encoding='utf-8', newline='\n')
        rc, out = self.set_gallery('--media-root', str(self.media))
        self.assertEqual(rc, 0, out)
        self.assertIn('gallery settings: the gallery', out)
        kept = json.loads(self.settings.read_text(encoding='utf-8'))
        self.assertEqual(kept, {'gallery': {'index': str(self.index.resolve()), 'media': [str(self.media)]},
                                'gallery_posters': {'every': 0}})
        # the running server serves it without a restart
        self.look_again()
        cfg = self.call('/gallery/config.json')[1]
        self.assertTrue(cfg['index'] and cfg['media'])
        self.assertEqual(cfg['chosen'], kept['gallery'])
        listed = self.call('/gallery/index.json')[1]
        self.assertEqual([r['media'] for r in listed['entries']], ['run/a.png'])
        # a file the server reads again but cannot use: the reason is shown and nothing is served
        first_scan = toolkit_serve.Handler.gallery_files
        self.settings.write_text(json.dumps({'gallery': {'index': str(self.tmp / 'nowhere' / 'index.json'), 'media': []}}),
                                 encoding='utf-8', newline='\n')
        self.look_again()
        cfg = self.call('/gallery/config.json')[1]
        self.assertFalse(cfg['index'])
        self.assertIn('does not exist', cfg['settings_error'])
        self.assertTrue(first_scan.stopped)                                   # the old gallery's scan ended
        # a settings file that cannot be read is left as it is
        self.settings.write_text('{not json', encoding='utf-8', newline='\n')
        rc, out = self.set_gallery('--media-root', str(self.media))
        self.assertEqual(rc, 1)
        self.assertIn('REFUSED: the settings file cannot be read', out)
        self.assertEqual(self.settings.read_text(encoding='utf-8'), '{not json')
        # a server started with --gallery keeps its own: the file is not read and the page offers no command
        toolkit_serve.Handler.gallery_fixed = True
        try:
            cfg = self.call('/gallery/config.json')[1]
            self.assertEqual((cfg['can_set'], cfg['set_command']), (False, None))
        finally:
            toolkit_serve.Handler.gallery_fixed = False

    def test_the_page_shows_the_command_and_writes_nothing(self):
        html = (KIT / 'gallery.html').read_text(encoding='utf-8')
        self.assertIn('<div id="setgal" hidden>', html)
        self.assertIn("if (c.body.can_set) showSettingsCommand(c.body);", html)
        self.assertNotIn('method:', html)
        self.assertNotIn('<form', html)
        source = (ROOT / 'tools' / 'toolkit_serve.py').read_text(encoding='utf-8')
        self.assertNotRegex(source, r'def do_(PUT|DELETE|PATCH)\b')
        # the POSTs the server takes: the Faces page's ranking, and a relay's live stream (POST /live/feed/<session>),
        # which is kept in memory only; every other path answers 405 and writes nothing. The live stream route came with
        # the Live Feed's video relay and this count was left at 2 (it failed on the dev12 line from then on).
        post = inspect.getsource(toolkit_serve.Handler.do_POST)
        self.assertIn("if parts == ['faces', 'rankings.json']:", post)
        self.assertIn("parts[:2] == ['live', 'feed']", post)
        # and the Playtest page's start, retry and stop, which write request.json and stop.json into the --playtest folder
        self.assertIn("if parts in (['playtest', 'start'], ['playtest', 'retry'], ['playtest', 'stop']):", post)
        # and the Dev Tracker's paths, which take nothing: every POST under /tracker/ answers 404 and writes nothing
        self.assertIn("if parts and parts[0] == 'tracker':\n            return self.tracker_post(parts[1:])", post)
        tracker = inspect.getsource(toolkit_serve.Handler.tracker_post)
        for write in ('write_text', 'write_bytes', "open(", 'os.replace'):
            self.assertNotIn(write, tracker, 'a POST to the Dev Tracker writes nothing')
        self.assertIn("return self.send_json({'ok': False, 'error': 'not found'}, 404)", tracker)
        self.assertEqual(post.count('return self.'), 5)
        take = inspect.getsource(toolkit_serve.Handler.live_feed_take)
        for write in ('write_text', 'write_bytes', "open(", 'os.replace'):
            self.assertNotIn(write, take, 'the live stream is kept in memory, never written to disk')


class LocalOnlyTests(unittest.TestCase):
    def test_the_server_listens_on_this_machine_only_by_default(self):
        self.assertEqual(toolkit_serve.check_bind('127.0.0.1'), '127.0.0.1')
        self.assertEqual(toolkit_serve.check_bind('localhost'), '127.0.0.1')
        for every in ('0.0.0.0', '::'):
            with self.assertRaises(ValueError):
                toolkit_serve.check_bind(every)
        source = (ROOT / 'tools' / 'toolkit_serve.py').read_text(encoding='utf-8')
        self.assertIn("p.add_argument('--bind', default='127.0.0.1'", source)


class PageTests(unittest.TestCase):
    def test_the_gallery_page(self):
        html = (KIT / 'gallery.html').read_text(encoding='utf-8')
        self.assertIn("AmiWindToolkitHeader.mount('Gallery')", html)
        self.assertIn('<th>Preview</th><th>Date</th><th>Time</th><th>Description</th><th>Version</th><th>Commit</th>', html)
        self.assertIn('/gallery/stamp.json', html)            # it reads the rows again by itself
        self.assertIn('setInterval(poll, POLL_MS)', html)
        self.assertIn('/gallery/index.json', html)
        self.assertIn('Unindexed', html)
        self.assertIn("'err'", html)                           # an entry that breaks the format: an error row
        self.assertIn('<details', html)                        # the structured fields: a row's details
        self.assertNotRegex(html, r'(?i)(src|href)\s*=\s*["\']?(https?:)?//')     # nothing from outside this server
        self.assertNotRegex(html, r"fetch\(\s*['\"]https?:")
        # every request is a plain GET: the page writes nothing (the gallery's location is set by a command)
        self.assertEqual(re.findall(r"fetch\('([^']+)', \{method: '(\w+)'", html), [])
        self.assertEqual(html.count('method:'), 0)
        # the viewer's file controls: Download (D), Open file, the caption's file name as a link, Copy path (P) on this
        # machine only, with the clipboard and its fallback and a short note that it was copied
        for needle in ('id="v-download"', '>Download</a>', 'id="v-open"', 'target="_blank" rel="noopener"', '>Open file</a>',
                       'id="v-copypath"', '>Copy path</button>', "d.href = src + '?download=1'", "d.setAttribute('download', name)",
                       "['localhost', '127.0.0.1'", 'c.hidden = !(LOCAL && r.local_path)', 'navigator.clipboard.writeText(text)',
                       "document.execCommand('copy')", "'path copied'", "k === 'd'", "k === 'p'", 'id="v-toast"'):
            self.assertIn(needle, html)

    def test_the_page_sorts_both_ways_and_notes_how_a_row_was_indexed(self):
        # TOOLKIT-PROGRESS-GALLERY-73: newest or oldest first by the time taken, the unindexed rows on top or among the rest
        # by their file time; the row note of an auto-filled entry, a written one and one written over an auto-filled one;
        # the media type buttons, the sort and the indexed filter on the page. The page's own functions, run with node.
        node = shutil.which('node')
        if not node:
            self.skipTest('node is not installed')
        import subprocess
        html = (KIT / 'gallery.html').read_text(encoding='utf-8')
        for needle in ('id="f-type"', '>View All</button>', '>Images</button>', '>Videos</button>', 'id="f-sort"',
                       '<option value="new">Newest first</option><option value="old">Oldest first</option>', 'Unindexed on top',
                       'id="f-indexed"', '<option value="auto-filler">auto-filler</option>', "'amiwind-gallery-type-1'"):
            self.assertIn(needle, html)
        self.assertNotRegex(html.split('</style>')[0], r'#3f3714|#4a3b1|brown|amber')         # no brown rows
        part = lambda a, b: html[html.index(a):html.index(b)]
        code = '\n'.join([re.search(r'function esc\(t\).*', html).group(0), re.search(r'function na\(v\).*', html).group(0),
                          part('function autoKinds(r)', 'function rowKey(r)'), part('function takenAt(r)', 'function matches(')])
        code += r'''
const rows = [{media: 'a', when: {epoch: 100}}, {media: 'u', unindexed: true, mtime: 150}, {media: 'b', when: {epoch: 200}},
              {media: 'v', unindexed: true, mtime: 50}];
const order = (s, top) => ordered(rows, s, top).map(r => r.media).join('');
const filled = {tagger: 't 1', at: '2026-12-10 23:50 +0200 / 2026-12-10 21:50 UTC', sources: {who: 'from the path: run1', where: 'from the session: x'}};
console.log(JSON.stringify({newTop: order('new', true), oldTop: order('old', true), newMixed: order('new', false), oldMixed: order('old', false),
  auto: autoNote({indexed_by: 'auto-filler', auto_filled: filled}), written: autoNote({}),
  over: autoNote({indexed_by: 'written', first_indexed_by: 'auto-filler', auto_filled: filled}),
  kinds: [indexedAs({unindexed: true}), indexedAs({indexed_by: 'auto-filler'}), indexedAs({}), indexedAs({indexed_by: 'written', first_indexed_by: 'auto-filler'})],
  who: whoLine({who: 'run1', auto_filled: filled}), nobody: whoLine({who: 'N/A'})}));
'''
        got = json.loads(subprocess.run([node, '-e', code], capture_output=True, text=True, check=True).stdout)
        self.assertEqual((got['newTop'], got['oldTop'], got['newMixed'], got['oldMixed']), ('uvba', 'vuab', 'buav', 'vaub'))
        self.assertEqual(got['auto'], '<div class="autonote">Was unindexed; indexed by the auto-filler on 2026-12-10 23:50 +0200 / '
                                      '2026-12-10 21:50 UTC (from the path / from the session)</div>')
        self.assertEqual(got['written'], '')
        self.assertIn('Written; first indexed by the auto-filler on 2026-12-10', got['over'])
        self.assertEqual(got['kinds'], ['unindexed', 'auto-filler', 'written', 'written'])
        self.assertIn('who: <b>run1</b> <span class="small">(from the path: run1)</span>', got['who'])
        self.assertIn('who: <b>unknown</b>', got['nobody'])

    def test_a_long_list_is_split_into_pages_with_a_bar_above_and_below(self):
        # TOOLKIT-GALLERY-PAGINATION-73: thousands of rows were shown 200 at a time with one "Show more" button under the
        # table, nothing above it and nothing kept across the page's own reloads; now pages of PAGE rows, the same bar of
        # First / Previous / numbers / a page box / Next / Last above and below the table, the page in the address and kept
        # for the tab under the same filters, a filter change back to page 1
        html = (KIT / 'gallery.html').read_text(encoding='utf-8')
        for needle in ('<nav class="pager" id="pager-top"', '<nav class="pager" id="pager-bottom"', 'PAGE = 200;',
                       "q.set('page', String(S.page + 1))", "S.page = 0; keepPage(); render();", 'function goPage(p)',
                       "for (const id of ['pager-top', 'pager-bottom'])", 'S.wantPage.sig === filterSig()'):
            self.assertIn(needle, html)
        for gone in ('morebar', 'S.limit', "id=\"more\""):
            self.assertNotIn(gone, html)
        top, bottom = html.index('id="pager-top"'), html.index('id="pager-bottom"')
        self.assertLess(top, html.index('<table>'))
        self.assertGreater(bottom, html.index('</table>'))
        node = shutil.which('node')
        if not node:
            self.skipTest('node is not installed')
        import subprocess
        code = '\n'.join([re.search(r'function esc\(t\).*', html).group(0),
                          html[html.index('function pagerHtml('):html.index('function goPage(')]])
        code += r'''
console.log(JSON.stringify([pagerHtml(0, 112, 22304, 0, 200), pagerHtml(49, 112, 22304, 9800, 10000), pagerHtml(111, 112, 22304, 22200, 22304)]));
'''
        first, middle, last = json.loads(subprocess.run([node, '-e', code], capture_output=True, text=True, check=True).stdout)
        self.assertIn('data-page="0" title="Page 1 of 112" aria-current="page" disabled>1<', first)
        self.assertIn('data-page="0" title="The first page" disabled>&laquo; First<', first)
        self.assertIn('data-page="1" title="The next page">Next &rsaquo;<', first)
        self.assertIn('data-page="111" title="Page 112 of 112">112<', first)
        self.assertIn('rows 1&ndash;200 of 22304', first)
        for p in (0, 47, 48, 49, 50, 51, 111):                                      # the ends and two either side
            self.assertIn('data-page="%d" title="Page %d of 112"' % (p, p + 1), middle)
        self.assertNotIn('data-page="46" title="Page 47', middle)
        self.assertEqual(middle.count('&hellip;'), 2)
        self.assertIn('aria-current="page" disabled>50<', middle)
        self.assertIn('value="50"', middle)
        self.assertIn('rows 9801&ndash;10000 of 22304', middle)
        self.assertIn('data-page="112" title="The next page" disabled>', last)
        self.assertIn('rows 22201&ndash;22304 of 22304', last)

    def test_the_table_shows_pictures_only_and_redraws_rows_in_place(self):
        # TOOLKIT-PROGRESS-GALLERY-73: a table of live video players lost its previews while scrolling and grew slower with
        # every "Show more"; the table shows the cached poster, an older thumbnail or a placeholder, never a video, and
        # its rows are kept by key and redrawn in place, not while the viewer is open or the page is being scrolled
        html = (KIT / 'gallery.html').read_text(encoding='utf-8')
        table = html[html.index('function preview('):html.index('function show(')]
        self.assertNotIn('<video', table)
        self.assertNotIn('preload="metadata"', html)
        self.assertEqual(html.count('<video'), 1)                                   # the viewer's own player only
        for needle in ("'<img loading=\"lazy\" decoding=\"async\" alt=\"\" src=\"'", 'preview not made yet', 'function placeRows(rows)',
                       'got.el.replaceWith(el)', 'function renderSoon()', "!$('viewer').hidden || Date.now() - S.scrolled < BUSY_MS",
                       "r.body.index + '|' + r.body.scan + '|' + r.body.posters", 'id="pager-top"', 'S.pos.get(box.dataset.key)'):
            self.assertIn(needle, html)
        self.assertNotIn("$('rows').innerHTML", html)                             # the table is never rebuilt whole
        node = shutil.which('node')
        if not node:
            self.skipTest('node is not installed')
        import subprocess
        code = '\n'.join([re.search(r'function esc\(t\).*', html).group(0), re.search(r'function url\(kind, path\).*', html).group(0),
                          html[html.index('function preview('):html.index('// Every place row is shown')]])
        code += r'''
console.log(JSON.stringify([preview({media: 'a/b c.mp4', kind: 'clip', poster: 'p-0123456789abcdef0123.jpg'}, 'e:x'),
  preview({media: 'a/b.mp4', kind: 'clip'}, 'u:a/b.mp4'), preview({media: 'a/s.png', kind: 'still', thumb: 'g1.jpg'}, 'e:y'),
  preview({media: 'a/t.png', kind: 'still'}, 'e:z'), preview({media: 'a/cut.mp4', kind: 'clip', poster_failed: true}, 'e:w')]));
'''
        clip, waiting, older, still, cut = json.loads(subprocess.run([node, '-e', code], capture_output=True, text=True,
                                                                     check=True).stdout)
        self.assertIn('<span class="ph bad">clip: cannot be read', cut)            # the maker could not read it
        self.assertIn('src="/gallery/thumb/p-0123456789abcdef0123.jpg"', clip)
        self.assertIn('&#9654; clip', clip)
        self.assertIn('data-key="e:x"', clip)
        self.assertIn('<span class="ph">clip: preview not made yet</span>', waiting)
        self.assertIn('src="/gallery/thumb/g1.jpg"', older)
        self.assertIn('<span class="ph">still: preview not made yet</span>', still)

    def test_the_viewer_links_a_still_and_a_clip_with_spaces(self):
        # the page's own fileLinks, run with node: the Download and Open file addresses, the download name, the caption's
        # link, and Copy path shown only on this machine and only with a path
        node = shutil.which('node')
        if not node:
            self.skipTest('node is not installed')
        import subprocess
        html = (KIT / 'gallery.html').read_text(encoding='utf-8')
        code = '\n'.join([re.search(r'function esc\(t\).*', html).group(0), re.search(r'function url\(kind, path\).*', html).group(0)])
        code = 'const els = {}; const $ = id => els[id] || (els[id] = {dataset: {}, setAttribute(k, v) { this[k] = v; }});\n' + code
        code += '\n' + html[html.index('const LOCAL ='):html.index('function toast(')]
        code += r'''
const out = [];
for (const r of [{media: 'v1/run 3/my shot 1.png', local_path: 'E:\\Media\\clips\\v1\\run 3\\my shot 1.png'},
                 {media: '@inbox/2026-12-10/a walk.mp4', unindexed: true, local_path: 'E:\\Media\\inbox\\2026-12-10\\a walk.mp4'},
                 {media: 'v1/x.png'}]) {
  const cap = fileLinks(r);
  out.push({dl: $('v-download').href, name: $('v-download').download, open: $('v-open').href, cap,
            copy: !$('v-copypath').hidden, path: $('v-copypath').dataset.path});
}
console.log(JSON.stringify(out));
'''
        for host, local in (('localhost', True), ('127.0.0.1', True), ('example.org', False)):
            got = json.loads(subprocess.run([node, '-e', 'const location = {hostname: %s};\n' % json.dumps(host) + code],
                                            capture_output=True, text=True, check=True).stdout)
            still, clip, bare = got
            self.assertEqual((still['dl'], still['name'], still['open']),
                             ('/gallery/media/v1/run%203/my%20shot%201.png?download=1', 'my shot 1.png',
                              '/gallery/media/v1/run%203/my%20shot%201.png'))
            self.assertEqual(still['cap'], '<a href="/gallery/media/v1/run%203/my%20shot%201.png" target="_blank" rel="noopener" '
                                           'title="Open the file itself">my shot 1.png</a>')
            self.assertEqual((clip['dl'], clip['name']), ('/gallery/media/%40inbox/2026-12-10/a%20walk.mp4?download=1', 'a walk.mp4'))
            self.assertIn('>@inbox/2026-12-10/a walk.mp4</a>', clip['cap'])          # an unindexed file shows its whole path
            self.assertEqual((still['copy'], clip['copy'], bare['copy']), (local, local, False), host)
            self.assertEqual(still['path'], 'E:\\Media\\clips\\v1\\run 3\\my shot 1.png')

    def test_the_live_feed_page_and_the_main_page(self):
        live = (KIT / 'live.html').read_text(encoding='utf-8')
        self.assertIn("AmiWindToolkitHeader.mount('Live Feed')", live)
        self.assertIn('No live feed is running', live)
        index = (KIT / 'index.html').read_text(encoding='utf-8')
        game = (KIT / 'game.html').read_text(encoding='utf-8')
        self.assertIn("AmiWindToolkitHeader.mount('Game')", game)
        self.assertIn('Not in this version of the Toolkit yet', game)
        for tab, label in (('monitor', 'Build Monitor'), ('gallery', 'Gallery'), ('live', 'Live Feed'), ('seam', 'Seam Check'),
                           ('game', 'Game'), ('faces', 'Faces'), ('playtest', 'Playtest'), ('tracker', 'Dev Tracker')):
            self.assertRegex(index, r'<button role="tab" id="tab-%s" aria-selected="false">%s</button>' % (tab, label))
            self.assertIn('<iframe id="%s"' % tab, index)
        header = (KIT / 'header.js').read_text(encoding='utf-8')
        for page in ('index.html', 'map-inspector.html', 'monitor.html', 'mesh-compare.html', 'seam-check.html',
                     'gallery.html', 'live.html', 'game.html', 'faces.html', 'playtest.html', 'tracker.html', 'world-map.html'):
            self.assertTrue((KIT / page).is_file(), page)
            self.assertTrue(page in header or page == 'world-map.html', page)

    def test_the_schema_and_the_tool_agree(self):
        schema = json.loads((ROOT / 'config' / 'schemas' / 'amiwind-gallery-1.json').read_text(encoding='utf-8'))
        entry = schema['$defs']['entry']
        self.assertEqual(schema['properties']['format']['const'], gallery_index.FORMAT)
        self.assertEqual(schema['properties']['schema']['const'], gallery_index.SCHEMA)
        allowed = set(entry['properties'])
        self.assertEqual(set(gallery_index.TYPED) | set(gallery_index.AUTOMATIC) | {'incomplete'}, allowed)
        self.assertEqual(set(entry['properties']['where']['properties']),
                         set(gallery_index.WHERE_TEXT + gallery_index.WHERE_NUM + gallery_index.WHERE_XYZ))
        self.assertEqual(set(monitor_read.WHEN_KEYS), set(entry['properties']['when']['properties']))
        tmp = Path(tempfile.mkdtemp())
        try:
            (tmp / 'm').mkdir()
            (tmp / 'm' / 'a.png').write_bytes(PNG)
            gallery_index.add(tmp / 'i.json', tmp / 'm', [form(tmp / 'm' / 'a.png', run='r', session={'id': 'r'},
                                                              public={'caption': 'A worn cuirass', 'publish': False})],
                              {'version': 'v', 'commit': 'c'}, thumbs=False)
            made = json.loads((tmp / 'i.json').read_text(encoding='utf-8'))['entries'][0]
            for key in entry['required']:
                self.assertIn(key, made)
            self.assertLessEqual(set(made), allowed)
            self.assertRegex(made['media'], entry['properties']['media']['pattern'])
        finally:
            shutil.rmtree(tmp, True)

    def test_the_new_files_are_public(self):
        listed = set(json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')))
        for name in ('tools/gallery_index.py', 'tools/gallery_intake.py', 'config/schemas/amiwind-gallery-1.json',
                     'docs/GALLERY_INDEX.md',
                     'amiwind-toolkit/gallery.html', 'amiwind-toolkit/live.html', 'amiwind-toolkit/game.html',
                     'tests/test_toolkit_gallery.py'):
            self.assertIn(name, listed)
        doc = (ROOT / 'docs' / 'GALLERY_INDEX.md').read_text(encoding='utf-8')
        self.assertRegex(doc.splitlines()[2], r'^_Last updated with AmiWind v[0-9.]+(-\w+)? \(\d+ \w+ \d{4}\)\._$')
        # no drive letter in the public page or its docs (the other private words are the privacy gate's to refuse)
        for text in (doc, (KIT / 'gallery.html').read_text(encoding='utf-8')):
            self.assertIsNone(re.search(r'\b[A-Z]:[\\/]', text))


if __name__ == '__main__':
    unittest.main()
