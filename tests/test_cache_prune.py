# SPDX-License-Identifier: GPL-3.0-only
"""The cache prune (tools/cache_prune.py): keep exactly what the kept build runs use, list the rest, apply only a fresh
list, verify that nothing a kept run uses is dropped (BUILD-RUN-RETENTION-71, BUILD-CACHE-NO-RETENTION-55)."""
import contextlib
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
for _path in (ROOT / 'tools', ROOT / 'src'):
    sys.path.insert(0, str(_path))
import cache_prune  # noqa: E402

DAY = 86400
NOW = time.time()
OLD = NOW - 30 * DAY
HARD_LINKS = hasattr(os, 'link') and os.name == 'posix'


def key(n):
    return hashlib.sha256(str(n).encode()).hexdigest()


def iso(seconds):
    return time.strftime('%Y-%m-%dT%H:%M:%S+00:00', time.gmtime(seconds))


def quiet(*_, **__):
    pass


class Workspace(unittest.TestCase):
    """A small workspace: one kept run whose CHIM stage came from a retired run, the unit caches, the pool."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temp.name) / 'ws'
        self.cache = self.workspace / 'cache'
        self.cache.mkdir(parents=True)
        self.out = Path(self.temp.name) / 'out'
        self.out.mkdir()
        self.lines = {}
        self.kept = self.run_folder('2026_11_30_v0.0.71-dev1_full_aaaaaaa', NOW - 2 * DAY)
        self.origin = time.strftime('%Y_%m_%d', time.gmtime(OLD)) + '_v0.0.68-dev1_full_bbbbbbb'   # retired
        ran = self.kept / 'profile' / 'manifests-ran'
        ran.mkdir(parents=True)
        (ran / 'chim.json').write_text(json.dumps({'provenance': {'run': self.origin, 'created_at': iso(OLD + 3600)}}))
        self.files = {}

    def tearDown(self):
        self.temp.cleanup()

    def run_folder(self, name, started, status='passed'):
        folder = self.workspace / 'build' / name
        folder.mkdir(parents=True)
        (folder / 'build-state.json').write_text(json.dumps({'status': status, 'build_started_at': iso(started),
                                                             'elapsed_seconds': 3600, 'runtime_version': '0.0.71'}))
        return folder

    def touch(self, path, written, data=b'x'):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        os.utime(path, (written, written))
        return path

    def use(self, cache, sub, entry, run, at=None):
        self.lines.setdefault(cache, []).append(json.dumps(
            {'at': iso(OLD - 5 * DAY if at is None else at), 'cache': sub, 'job': None, 'key': entry, 'run': run},
            sort_keys=True, separators=(',', ':')))

    def write_logs(self):
        for cache, lines in self.lines.items():
            log = self.cache / cache / '.provenance' / 'reuse.jsonl'
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text(''.join(line + '\n' for line in lines), encoding='utf-8')

    def unit(self, cache, kind, entry, written, writer=None, size=1000):
        folder = self.cache / cache / kind / entry[:2]
        pickle = self.touch(folder / (entry + '.pickle'), written, b'u' * size)
        found = [pickle]
        if writer:
            meta = folder / (entry + '.meta.json')
            meta.write_text(json.dumps({'schema': 'aw-cache-provenance-1', 'run': writer, 'key': entry}))
            os.utime(meta, (written, written))
            found.append(meta)
        return found

    def build(self):
        """The fixture; returns the relative paths a dry run must list."""
        expect = set()
        rel = lambda paths: {p.relative_to(self.cache).as_posix() for p in paths}       # noqa: E731
        # the CHIM unit cache
        expect |= rel(self.unit('chim-units', 'mesh', key(1), OLD - 10 * DAY, 'a-run-nobody-keeps'))   # unused
        self.files['used'] = self.unit('chim-units', 'mesh', key(2), OLD - 10 * DAY, 'a-run-nobody-keeps')
        self.use('chim-units', 'mesh', key(2), self.kept.name)                                         # a kept run
        self.files['origin'] = self.unit('chim-units', 'mesh', key(3), OLD + 1800, self.origin)       # its stage's run
        self.files['untold'] = self.unit('chim-units', 'mesh', key(4), OLD + 1800)                    # writer unknown
        self.files['other'] = self.unit('chim-units', 'variant', key(5), OLD - 10 * DAY, 'another-run')
        expect |= rel(self.files['other'])
        self.use('chim-units', 'variant', key(5), '2026_11_29_v0.0.70-dev2_full_ccccccc')              # not kept
        self.files['grace'] = self.unit('chim-units', 'mesh', key(6), NOW - DAY, 'a-check')            # in the grace
        # an old entry whose writer is not recorded, written while no named run ran: listed. The builder's .startup
        # folder (the start-up watch's records) is no run: kept as one, with no start time, it kept such entries
        expect |= rel(self.unit('chim-units', 'mesh', key(9), OLD - 10 * DAY))
        self.touch(self.workspace / 'build' / '.startup' / self.kept.name / 'startup.json', OLD, b'{}')
        self.touch(self.cache / 'chim-units' / 'heap' / 'ab' / 'frame.json', OLD)                      # kept whole
        # an expansion module's unit cache (same form)
        expect |= rel(self.unit('bloodmoon-solstheim-units', 'mesh', key(7), OLD - 10 * DAY, 'old-run'))
        self.files['module'] = self.unit('bloodmoon-solstheim-units', 'mesh', key(8), OLD - 10 * DAY, 'old-run')
        self.use('bloodmoon-solstheim-units', 'mesh', key(8), self.origin)
        # the image pass unit cache: entries name shared files
        blobs = {name: '%064x' % (100 + n) for n, name in enumerate('abc')}
        passes = self.cache / 'image-passes' / 'player-parts'
        kept = passes / key(11)[:2] / (key(11) + '.json')
        self.touch(kept, OLD - 10 * DAY, json.dumps({'format': 'x', 'row': {'row': {}, 'files': {
            'a': blobs['a'], 'b': blobs['b']}}}).encode())
        self.use('image-passes', 'player-parts', key(11), self.kept.name)
        gone = self.touch(passes / key(12)[:2] / (key(12) + '.json'), OLD - 10 * DAY, json.dumps(
            {'format': 'x', 'row': {'row': {}, 'files': {'b': blobs['b'], 'c': blobs['c']}}}).encode())
        for sha in blobs.values():
            self.touch(passes / 'files' / sha[:2] / (sha + '.bin'), OLD, b'b' * 10)
        expect |= rel([gone, passes / 'files' / blobs['c'][:2] / (blobs['c'] + '.bin')])
        self.files['blobs'] = [passes / 'files' / blobs[n][:2] / (blobs[n] + '.bin') for n in 'ab']
        self.touch(self.cache / 'image-passes' / 'stair-walk' / 'ab' / (key(13) + '.json'), OLD)    # records: whole
        # the world terrain cache: one folder per entry
        terrain = self.cache / 'world-terrain-v1'
        self.touch(terrain / key(14)[:2] / key(14) / 'conversion.json', OLD - 10 * DAY, b'{}')
        self.use('world-terrain-v1', 'world-terrain', key(14), self.origin)
        self.touch(terrain / key(15)[:2] / key(15) / 'conversion.json', OLD - 10 * DAY, b'{}')
        os.utime(terrain / key(15)[:2] / key(15), (OLD - 10 * DAY, OLD - 10 * DAY))
        expect.add(f'world-terrain-v1/{key(15)[:2]}/{key(15)}')
        # a cache without a use log: kept whole, counted
        self.touch(self.cache / 'npc-gallery-v1' / 'ab' / key(16) / 'model.mdl', OLD, b'g' * 100)
        # the storage pool
        pool = self.cache / 'asset-pool-v1'
        objects = {n: '%064x' % (200 + n) for n in range(1, 5)}

        def obj(n):
            return self.touch(pool / 'objects' / objects[n][:2] / objects[n], OLD, b'o' * (50 + n))

        def pool_key(namespace, n, sha):
            return self.touch(pool / 'keys' / namespace / key(n)[:2] / (key(n) + '.json'), OLD - 10 * DAY,
                              json.dumps({'sha256': sha, 'key': key(n)}).encode())

        expect |= rel([obj(1)])                                                    # nothing names or links it
        obj(2)
        pool_key('chim-unit', 22, objects[2])                                      # read without a use line: kept
        expect |= rel([obj(3), pool_key('sound', 23, objects[3])])                 # only an unused key names it
        self.files['linked'] = obj(4)
        if HARD_LINKS:
            os.link(self.files['linked'], self.kept / 'linked.bin')               # a run holds it
        else:
            expect |= rel([self.files['linked']])
        old_tmp = self.touch(pool / 'objects' / 'ab' / ('x' + '.pool-tmp'), OLD)
        expect |= rel([old_tmp])
        self.lines.setdefault('asset-pool-v1', [])
        self.write_logs()
        return expect

    def dry(self, name='plan', **kwargs):
        kwargs.setdefault('jobs', 1)
        path = self.out / (name + '.list.gz')
        summary = cache_prune.dry_run(self.workspace, list_path=path, out=quiet, **kwargs)
        return path, summary


class DryRunTest(Workspace):
    def test_kept_entries_stay_and_unused_ones_are_listed(self):
        expect = self.build()
        path, summary = self.dry()
        header, rows = cache_prune.read_list(path)
        self.assertEqual(set(rows), expect)
        self.assertEqual(len(rows), len(expect))
        self.assertEqual(header['kept_runs'], [self.kept.name])
        self.assertIn(self.origin, header['named_runs'])                    # the run the kept run's stage came from
        self.assertEqual(header['newest_run'], self.kept.name)
        for name in ('used', 'origin', 'untold', 'grace', 'module', 'blobs'):
            for found in self.files[name]:
                self.assertNotIn(found.relative_to(self.cache).as_posix(), rows, name)
        self.assertNotIn('.startup', header['runs_present'])
        caches = {row['cache']: row for row in summary['report']['caches']}
        self.assertEqual(caches['chim-units']['dropped'], 3)
        self.assertEqual(caches['chim-units']['unattributed'], 1)          # written while a named run ran: kept
        self.assertEqual(summary['totals']['unattributed_kept'], 1)
        whole = {Path(item['path']).name for item in summary['report']['whole']}
        self.assertTrue({'npc-gallery-v1', 'heap', 'stair-walk'} <= whole)
        pool = summary['report']['pool']
        self.assertEqual((pool['keys_dropped'], pool['named']), (1, 1))
        self.assertIn('chim-unit', pool['keys_whole'])
        if HARD_LINKS:
            self.assertEqual(pool['linked'], 1)
        self.assertTrue(summary['verify']['pass'])
        self.assertEqual(summary['verify']['conflicts'], 0)
        self.assertEqual(summary['verify']['referenced'], 4)               # by the kept run and its stage's run
        self.assertEqual(summary['verify']['missing'], 0)
        self.assertGreater(summary['totals']['frees'], 0)
        self.assertTrue(cache_prune.summary_path(path).is_file())
        # the dry run removed nothing
        for found in expect:
            self.assertTrue((self.cache / found).exists(), found)

    def test_an_entry_only_a_run_that_is_not_kept_used_is_dropped(self):
        self.build()
        other = self.run_folder('2026_11_29_v0.0.70-dev2_full_ccccccc', NOW - DAY)
        variant = self.files['other'][0].relative_to(self.cache).as_posix()
        _, rows = cache_prune.read_list(self.dry('all')[0])
        self.assertNotIn(variant, rows)                                     # every run folder kept: it used it
        _, rows = cache_prune.read_list(self.dry('one', keep=[self.kept.name])[0])
        self.assertIn(variant, rows)                                        # only the other run used it
        with self.assertRaises(ValueError):
            self.dry('missing', keep=['no-such-run'])
        self.assertTrue(other.is_dir())

    def test_an_unattributable_cache_is_kept_whole_and_counted(self):
        self.touch(self.cache / 'chim-units' / 'mesh' / key(1)[:2] / (key(1) + '.pickle'), OLD - 10 * DAY)
        self.touch(self.cache / 'npc-gallery-v1' / 'ab' / key(16) / 'model.mdl', OLD, b'g' * 100)
        path, summary = self.dry()                                          # no use logs at all
        self.assertEqual(cache_prune.read_list(path)[1], [])
        whole = {Path(item['path']).name: item for item in summary['report']['whole']}
        self.assertIn('no use log', whole['chim-units']['why'])
        self.assertEqual(whole['npc-gallery-v1']['bytes'], 100)


class ApplyTest(Workspace):
    def test_apply_refuses_a_stale_list_and_changed_run_folders(self):
        expect = self.build()
        path, _ = self.dry()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cache_prune.apply(path, max_age_minutes=240, now_seconds=time.time() + 5 * 3600,
                                               out=quiet), 2)
            self.run_folder('2026_12_01_v0.0.71-dev2_full_ddddddd', NOW)
            self.assertEqual(cache_prune.apply(path, out=quiet), 2)
        for found in expect:
            self.assertTrue((self.cache / found).exists(), found)          # refused: nothing touched

    def test_apply_removes_exactly_the_list_and_keeps_what_was_used_since(self):
        expect = self.build()
        path, _ = self.dry()
        late = self.files['other'][0].relative_to(self.cache).as_posix()
        with open(self.cache / 'chim-units' / '.provenance' / 'reuse.jsonl', 'a', encoding='utf-8') as log:
            log.write(json.dumps({'at': iso(time.time()), 'cache': 'variant', 'job': None, 'key': key(5),
                                  'run': 'a-check-after-the-dry-run'}, sort_keys=True, separators=(',', ':')) + '\n')
        self.assertEqual(cache_prune.apply(path, jobs=1, out=quiet), 0)    # 0: the verify after it passed
        for found in expect:
            self.assertEqual((self.cache / found).exists(), found in {late, late.replace('.pickle', '.meta.json')},
                             found)
        for name in ('used', 'origin', 'untold', 'grace', 'module', 'blobs'):
            for found in self.files[name]:
                self.assertTrue(found.exists(), found)
        self.assertTrue(self.files['linked'].exists() or not HARD_LINKS)
        journal = sorted(self.out.glob('plan.list.gz.applied-*.gz'))
        self.assertEqual(len(journal), 1)
        with gzip.open(journal[0], 'rt', encoding='utf-8') as stream:
            text = stream.read()
        self.assertIn('skipped\tused since the dry run\t' + late, text)
        self.assertTrue(cache_prune.verify(path, jobs=1, out=quiet)['pass'])

    def test_move_to_moves_the_listed_paths(self):
        expect = self.build()
        path, _ = self.dry()
        target = Path(self.temp.name) / 'moved'
        self.assertEqual(cache_prune.apply(path, move_to=target, jobs=1, out=quiet, verify_after=False), 0)
        for found in expect:
            self.assertFalse((self.cache / found).exists(), found)
            self.assertTrue((target / found).exists(), found)


class VerifyTest(Workspace):
    def test_verify_fails_when_a_used_entry_is_on_the_list(self):
        self.build()
        path, _ = self.dry()
        header, rows = cache_prune.read_list(path)
        used = self.files['used'][0].relative_to(self.cache).as_posix()
        bad = self.out / 'bad.list.gz'
        with gzip.open(bad, 'wt', encoding='utf-8', newline='\n') as stream:
            stream.write('# ' + json.dumps(header) + '\n' + ''.join(r + '\n' for r in rows + [used]))
        record = cache_prune.verify(bad, jobs=1, out=quiet)
        self.assertFalse(record['pass'])
        self.assertEqual(record['conflicts'], 1)
        self.assertIn(key(2), record['conflict_sample'][0])
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            self.assertEqual(cache_prune.main(['--verify', str(bad), '--jobs', '1']), 1)
        self.assertIn('VERIFY: FAIL', printed.getvalue())

    def test_the_newest_run_chain_resolves(self):
        self.build()
        path, summary = self.dry()
        record = summary['verify']
        self.assertEqual(record['newest_run'], self.kept.name)
        self.assertGreaterEqual(record['newest_referenced'], 4)            # its own uses and its stage's run's
        self.assertEqual(record['newest_resolving'], record['newest_referenced'])
        self.assertEqual(record['newest_conflicts'], 0)
        self.files['used'][0].unlink()                                    # a used entry gone: the verify says so
        again = cache_prune.verify(path, jobs=1, out=quiet)
        self.assertFalse(again['pass'])
        self.assertEqual(again['new_missing'], 1)


class CommandTest(Workspace):
    def test_command_line_dry_run_writes_the_list_and_summary(self):
        self.build()
        path = self.out / 'cli.list.gz'
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            code = cache_prune.main([str(self.workspace), '--list', str(path), '--jobs', '1'])
        self.assertEqual(code, 0)
        self.assertIn('VERIFY: PASS', printed.getvalue())
        self.assertIn('=== PHASE 5/5', printed.getvalue())
        data = json.loads(cache_prune.summary_path(path).read_text(encoding='utf-8'))
        self.assertEqual(data['list_rows'], len(cache_prune.read_list(path)[1]))
        self.assertEqual(data['list_sha256'], hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == '__main__':
    unittest.main()
