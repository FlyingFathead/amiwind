# SPDX-License-Identifier: GPL-3.0-only
"""SFB1 builder controls. No game, image or compiler required."""
import argparse
import contextlib
import hashlib
import json
import os
import random
import struct
import sys
import tempfile
import threading
import unittest
import zlib
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for folder in ('tools', 'src'):
    sys.path.insert(0, str(ROOT / folder))

from chim import disk, filepack as P, format as F  # noqa: E402


class Blocks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / 'chim'
        self.out = self.base / 'mirror'
        self.data = {'frames/f.ccf': b'Frame' * 6000, 'frames/s.ccs': b'Sector' * 12000}
        for name, value in self.data.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(value)
        self.index()

    def index(self, **override):
        settings = dict(draw_distance=540, hysteresis=0, collision_margin=0, prefetch_margin=0,
                        grain=1, terrain_light=0, placements=0, models=0, textures=0, frames=1, sector_chunks=1)
        rows = [dict(kind=kind, sector=0, cell=(0, 0), bytes=len(raw), crc=zlib.crc32(raw), entries=1, path=path)
                for kind, (path, raw) in zip((b'FRAM', b'SECT'), self.data.items())]
        rows[0].update(override)
        (self.root / 'world.cwi').write_bytes(F.index_file(settings, rows, [], []))

    def test_raw(self):
        for source in (b'', b'SFB1' + bytes(511), random.Random(7).randbytes(68000)):
            self.assertEqual(P.pack(source), source)
            self.assertEqual(P.unpack(source, len(source)), source)

    def test_threshold(self):
        with mock.patch.object(P, '_compress', return_value=bytes(20)):
            self.assertEqual(len(P.pack(bytes(559))), 559)
            self.assertEqual(len(P.pack(bytes(560))), 48)

    def test_mixed_and_tail(self):
        for step in P.STEPS:
            raw = random.Random(19).randbytes(step) + b'a' * step + b'!'
            packed = P.pack(raw, step)
            self.assertEqual(P.unpack(packed, len(raw)), raw)
            magic, total, size, crc = struct.unpack_from('>4sIII', packed)
            self.assertEqual((magic, total, size, crc), (b'SFB1', len(raw), step, zlib.crc32(packed[16:52])))
            self.assertEqual(struct.unpack_from('>II', packed, 16), (0, (1 << 31) | step))
            self.assertEqual(struct.unpack_from('>I', packed, 28)[0], step)
            self.assertEqual(packed[52 + step:56 + step], b'\x28\xb5\x2f\xfd')

    def test_damage(self):
        raw = b'x' * 16000
        packed = P.pack(raw)
        for variant in (packed[:-1], packed + b'!', b'bad', packed[:10], bytes(5) + packed[5:]):
            with self.assertRaises(ValueError):
                P.unpack(variant, len(raw))
        for pos in (8, 12, 16, 20, 24, 28, 32, len(packed) - 1):
            changed = bytearray(packed)
            changed[pos] ^= 128
            if 16 <= pos < 28:
                struct.pack_into('>I', changed, 12, zlib.crc32(changed[16:28]))
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                P.unpack(bytes(changed), len(raw))
        with self.assertRaises(ValueError):
            P.unpack(packed, len(raw) + 1)
        with self.assertRaises(ValueError):
            P._decode(packed[28:] * 2, len(raw))

    def test_true_byte_filters(self):
        data = random.Random(987).randbytes(1685)
        for width in range(2, 65):
            for delta in (False, True):
                n = (len(data) // width) * width
                golden = bytes((data[i] - (data[i-width] if delta and i >= width else 0)) % 256
                               for k in range(width) for i in range(k, n, width)) + data[n:]
                self.assertEqual(P._filter(data, width, delta), golden)
                self.assertEqual(P._filter(golden, width, delta, reverse=True), data)
                self.assertEqual(P._filter(b'!', width, delta), b'!')

    def test_all_filtered_frames_and_crc(self):
        raw = bytes(range(233))*135 + b'abc'
        for width, delta in (*P.FILTERS, (2, True), (64, False)):
            with mock.patch.object(P, 'FILTERS', ((width, delta),)):
                packed = P.pack(raw)
            self.assertEqual(P.unpack(packed, len(raw)), raw)
            for j in (0, 1):
                _, word, crc = P.ROW.unpack_from(packed, 16 + j*12)
                self.assertEqual(word >> 16, width + (256 if delta else 0))
                self.assertEqual(crc, zlib.crc32(raw[16384*j:16384*(j+1)]))
        with mock.patch.object(P, '_compress', side_effect=[b'a', b'b', b'c', b'd', b'e']):
            self.assertEqual(P._best_frame(b'ABCD'), (b'a', 1))
        with mock.patch.object(P, '_compress', side_effect=[b'aa', b'b', b'c', b'd', b'e']):
            self.assertEqual(P._best_frame(b'ABCD'), (b'b', 4 << 16 | 1))
        with mock.patch.object(P, '_compress', return_value=b'1234'):
            self.assertEqual(P._best_frame(b'ABCD'), (b'ABCD', P.RAW | 4))

    def test_bad_filter_flags_and_removed_step(self):
        self.assertEqual(P.STEPS, (16384,))
        raw = bytes(range(81))*116
        with mock.patch.object(P, 'FILTERS', ((0, False),)):
            good = P.pack(raw)
        with self.assertRaises(ValueError):
            P.pack(raw, 32768)
        with self.assertRaises(ValueError):
            P.unpack(good[:8] + struct.pack('>I', 32768) + good[12:], len(raw))
        for bits in [1 << 16, 65 << 16, P.DIFFERENCE, P.RAW | 4 << 16, 4 << 16,
                     *(1 << i for i in range(25, 31))]:
            bad = bytearray(good)
            struct.pack_into('>I', bad, 20, struct.unpack_from('>I', bad, 20)[0] | bits)
            struct.pack_into('>I', bad, 12, zlib.crc32(bad[16:28]))
            with self.assertRaises(ValueError):
                P.unpack(bytes(bad), len(raw))
        parser = argparse.ArgumentParser()
        P.add_option(parser)
        for a in parser._actions:
            if a.dest.endswith('_blocks'):
                self.assertEqual(tuple(a.choices), (16384,))

    def test_file_table_versions(self):
        # The shared table layout is unchanged. Use the version field on disk
        # so no encoder import registers the optional readers for this test.
        index = self.root / 'world.cwi'
        data = bytearray(index.read_bytes())
        for minor in (11, 12, 13, 65535):
            with self.subTest(minor=minor):
                struct.pack_into('>HH', data, 8, 0, minor)
                index.write_bytes(data)
                target = self.base / ('out-%d' % minor)
                if minor == 65535:
                    with self.assertRaisesRegex(ValueError, 'CHIM world format'):
                        P.pack_store(self.root, target, 1)
                    self.assertFalse(target.exists())
                else:
                    self.assertEqual(P.pack_store(self.root, target, 1)['packed'], 2)
                    self.assertEqual((target / 'world.cwi').read_bytes(), data)

    def test_bad_index(self):
        for override in (dict(bytes=90), dict(crc=1), dict(path='../external'), dict(path='frames/s.ccs')):
            self.index(**override)
            with self.assertRaises(ValueError):
                P.pack_store(self.root, self.out, 1)
            self.assertFalse(self.out.exists())

    def test_no_overwrite_or_nested_output(self):
        for target in (self.root, self.root / 'out', self.base):
            with self.assertRaises(ValueError):
                P.pack_store(self.root, target, 1)
        self.assertFalse((self.root / 'out').exists())

    def test_unlisted_and_parallel(self):
        extra = self.root / 'extra.ccs'
        extra.write_bytes(bytes(2000))
        receipt = P.pack_store(self.root, self.out, 2, 16384)
        self.assertEqual(receipt, P.pack_store(self.root, self.base / 'second', 1, 16384))
        self.assertEqual((receipt['count'], receipt['packed']), (4, 2))
        for entry in receipt['files']:
            name = entry['path']
            source = (self.root / name).read_bytes()
            result = (self.out / name).read_bytes()
            self.assertEqual(hashlib.sha256(source).hexdigest(), entry['source_sha256'])
            self.assertEqual(hashlib.sha256(result).hexdigest(), entry['result_sha256'])
            self.assertEqual(P.unpack(result, len(source)) if name in self.data else result, source)
        self.assertLess(receipt['after'], receipt['before'])

    def test_default_keeps_original_ops(self):
        from build_font_options import add_builder_options
        parser = argparse.ArgumentParser()
        add_builder_options(parser)
        args = parser.parse_args([])
        args.chim_world = self.base
        steps = [('image', ['image', '--chim-world', 'x'])]
        self.assertIs(P.image_steps(steps, args.chim_file_blocks), steps)
        before = disk.partition_ops(self.root)
        with mock.patch.object(P, '_library', side_effect=AssertionError), P.image_store(args, self.base, 1) as root:
            self.assertIsNone(root)
            self.assertEqual(before, disk.partition_ops(root or self.root))
        self.assertFalse((self.base / 'chim-file-blocks.json').exists())

    def test_opt_in(self):
        args = argparse.Namespace(chim_world=self.base, chim_file_blocks=16384)
        steps = [('world', ['a']), ('image', ['image', '--chim-world', 'x'])]
        wired = P.image_steps(steps, args.chim_file_blocks)
        self.assertEqual(wired[0], steps[0])
        self.assertEqual(wired[1][1][-2:], ['--chim-file-blocks', '16384'])
        with self.assertRaises(ValueError):
            P.image_steps([('image', [])], 16384)
        with P.image_store(args, self.base, 1) as root:
            files = [op for op in disk.partition_ops(root) if op[0] == 'file']
            self.assertEqual([op[2] for op in files], ['chim/world.cwi', 'chim/frames/f.ccf', 'chim/frames/s.ccs'])
            self.assertTrue(all(root in Path(op[1]).parents for op in files))
            self.assertEqual(Path(files[1][1]).read_bytes()[:4], b'SFB1')
        self.assertFalse(root.exists())
        self.assertEqual(json.loads((self.base / 'chim-file-blocks.json').read_bytes())['packed'], 2)

    def make_stores(self, names):
        import shutil
        boot = self.base / 'boot'
        for name in names:
            store = boot / 'id1' / name
            shutil.copytree(self.root, store)
            (store / 'loose.ccs').write_bytes(b'loose' * 1000)
            (store / 'room.crm').write_bytes(b'room' * 1000)
            if name == 'chimi':
                index = store / 'world.cwi'
                data = bytearray(index.read_bytes())
                struct.pack_into('>HH', data, 8, 0, 13)
                index.write_bytes(data)
        return boot

    def test_store_switch_and_base_only(self):
        parser = argparse.ArgumentParser()
        P.add_option(parser)
        steps = [('prepare', ['x']), ('image', ['image', '--chim-world', 'x'])]
        args = parser.parse_args(['--chim-file-blocks', '16384'])
        self.assertIsNone(args.chim_store_blocks)
        with P.image_stores(args, self.base / 'missing', self.base, 2) as r:
            self.assertIsNone(r)
        self.assertEqual(P.image_steps(steps, 16384, None), P.image_steps(steps, 16384))
        for base in (None, 16384):
            args = parser.parse_args(['--chim-store-blocks', '16384'])
            wired = P.image_steps(steps, base, args.chim_store_blocks)
            self.assertEqual(wired[0], steps[0])
            self.assertEqual(wired[1][1][-2:], ['--chim-store-blocks', '16384'])
            self.assertEqual('--chim-file-blocks' in wired[1][1], base is not None)
        with self.assertRaises(ValueError):
            P.image_steps(steps, None, 0)

    def test_stores_on_boot_and_world(self):
        import layout_plan
        import shutil
        boot = self.make_stores(P.BOOT_STORES)
        def snapshot():
            return {p.relative_to(boot).as_posix(): p.read_bytes() for p in boot.rglob('*') if p.is_file()}
        raw = snapshot()
        for step in P.STEPS:
            args = argparse.Namespace(chim_store_blocks=step)
            with P.image_stores(args, boot, self.base, 2) as r:
                self.assertEqual(set(r['stores']), set(P.BOOT_STORES))
                physical = snapshot()
                self.assertEqual(physical.keys(), raw.keys())
                for rel, data in physical.items():
                    if '/frames/' in rel:
                        self.assertLess(len(data), len(raw[rel]))
                        self.assertEqual(P.unpack(data, len(raw[rel])), raw[rel])
                    else:
                        self.assertEqual(data, raw[rel])
                # The writer moves a store as a unit. Its extra-file paths must
                # refer to the same physical bytes as a boot partition would.
                source = boot / 'id1/chimi'
                pairs = [(p, p.relative_to(boot).as_posix()) for p in source.rglob('*') if p.is_file()]
                ops = disk.partition_ops(self.root, 'id1/chim', pairs)
                extra = {op[2]: Path(op[1]).read_bytes() for op in ops if op[0] == 'file'
                         and op[2].startswith('id1/chimi/')}
                self.assertEqual(extra, {p: v for p, v in physical.items() if p.startswith('id1/chimi/')})
                self.assertEqual(len({layout_plan.movable_unit(p) for p in extra}), 1)
                shutil.move(str(source), str(self.base / ('world-' + str(step))))
            self.assertEqual(snapshot(), raw)
            report = (self.base / r['receipt']).read_bytes()
            self.assertEqual(hashlib.sha256(report).hexdigest(), r['sha256'])
            for name, record in json.loads(report)['stores'].items():
                self.assertEqual(record['packed'], 2)
                for row in record['files']:
                    rel = 'id1/' + name + '/' + row['path']
                    self.assertEqual(hashlib.sha256(physical[rel]).hexdigest(), row['result_sha256'])
                    self.assertEqual(hashlib.sha256(raw[rel]).hexdigest(), row['source_sha256'])

    def test_store_failure_restores_sources(self):
        args = argparse.Namespace(chim_store_blocks=16384)
        boot = self.make_stores(('chimi', 'chimsol'))
        frame = boot / 'id1/chimi/frames/f.ccf'
        original = frame.read_bytes()
        with self.assertRaisesRegex(RuntimeError, 'layout failed'):
            with P.image_stores(args, boot, self.base, 2):
                self.assertNotEqual(frame.read_bytes(), original)
                raise RuntimeError('layout failed')
        self.assertEqual(frame.read_bytes(), original)
        (boot / 'id1/chimsol/frames/f.ccf').write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError, 'length mismatch'):
            with P.image_stores(args, boot, self.base, 2):
                self.fail('bad second store was accepted')
        self.assertEqual(frame.read_bytes(), original)
        self.assertFalse((self.base / 'chim-store-blocks.json').exists())
        self.assertFalse(list(self.base.glob('.store-blocks-*')))

    def test_store_requires_installed_data(self):
        args = argparse.Namespace(chim_store_blocks=16384)
        boot = self.make_stores(('other',))
        with self.assertRaisesRegex(ValueError, 'at least one installed'):
            with P.image_stores(args, boot, self.base, 1):
                self.fail('silent no-op')
        (boot / 'id1/chimi').symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'linked'):
            with P.image_stores(args, boot, self.base, 1):
                self.fail('linked store')

    def test_single_flag(self):
        import build_aga
        parser = argparse.ArgumentParser()
        P.add_option(parser)
        cmd = [('logical', []), ('image', ['--chim-world', 'stage'])]
        args = parser.parse_args([])
        self.assertFalse(args.chim_single_volume)
        self.assertNotIn('single_volume', build_aga.disk_layout_settings(args))
        args = parser.parse_args(['--chim-single-volume'])
        with self.assertRaisesRegex(ValueError, 'chim-world'):
            build_aga.disk_layout_settings(args)
        args.chim_world = self.base
        self.assertTrue(build_aga.disk_layout_settings(args)['single_volume'])
        self.assertEqual(P.image_steps(cmd, None, None, True),
                         [cmd[0], ('image', cmd[1][1] + ['--chim-single-volume'])])
        with self.assertRaises(ValueError):
            P.image_steps([('image', [])], None, None, True)
        args.disk_layout = 'legacy'
        with self.assertRaisesRegex(ValueError, 'compact'):
            build_aga.disk_layout_settings(args)
        args.disk_layout, args.boot_partition_headroom_mib = 'compact', 99
        with self.assertRaisesRegex(ValueError, '100 MiB'):
            build_aga.disk_layout_settings(args)

    def test_single_limit(self):
        import layout_plan as L
        from chim import single_volume as S
        S.check_size(1999872000, 100 * L.MIB)
        for size, free in [(1999872001, S.MIN_SAVES), (1999872000, S.MIN_SAVES - 1)]:
            with self.assertRaises(ValueError):
                S.check_size(size, free)
        with self.assertRaisesRegex(ValueError, 'no spill'):
            S.plan({'id1/chimi/a.ccs': 990000000}, [], [('world.cwi', 950000000)], L.resolve())
        with self.assertRaisesRegex(ValueError, 'conflicts'):
            S.plan({'ID1/CHIM/a': 4}, [], [('world.cwi', 11)], L.resolve())
        with self.assertRaisesRegex(ValueError, 'incompatible'):
            S.plan({}, [], [('world.cwi', 11)], L.resolve(), planned=L.plan_compact({}))

    def test_single_drive_readback(self):
        import layout_plan as L
        import world_volumes as W
        from chim import single_volume as S
        plan = S.plan({}, [], [('world.cwi', 11)], L.resolve())
        row = plan['partitions'][0]
        size = W.ide_cylinder_bytes(row['bytes'] + W.RDB_BYTES)
        drive = dict(partitions=['DH0'], readback='passed', bytes=size, bootable=True)
        self.assertEqual(S.check_readback([row], [drive], plan)['disk_bytes'], size)
        for rows, drives in (([row, row], [drive]), ([row], [drive, drive]),
                             ([row], [dict(drive, bytes=size - 1)]),
                             ([row], [dict(drive, bootable=False)]),
                             ([dict(row, free_bytes=S.MIN_SAVES - 1)], [drive])):
            with self.assertRaises(ValueError):
                S.check_readback(rows, drives, plan)

    def test_single_preflight_and_physical_agree(self):
        import layout_plan as L
        import payload_preflight as T
        import world_volumes as W
        from chim import single_volume as S
        cfg = dict(L.resolve(), single_volume=True, base_step=16384, store_step=None)
        maps = [W.PlannedMap('vf0001.chim', 108)]
        files = {'id1/test': 30000, L.VOLUMES_FILE: 5}
        report = T.compact_disk_layout(self.base, files, maps, self.base, cfg)
        P.pack_store(self.root, self.out, 1)
        actual = S.plan(files, [('id1/maps/vf0001.chim', 108)], L.walk(self.out), cfg, report['layout_plan'])
        self.assertEqual(actual['partitions'], report['layout_plan']['partitions'])
        self.assertEqual((report['bytes'], report['partitions'], actual['world_volumes']),
                         (actual['ide_bytes'], 1, 0))
        self.assertEqual(actual['partitions'][0]['files'], 5)
        self.assertEqual(W.plan_drives(actual['partitions'][0] | {'files': []}, [])[0]['ide_bytes'],
                         report['bytes'])
        paths = [self.base / 'id1/maps/vf0001.chim']
        self.assertEqual(L.assign(actual, paths), {'DH0': paths})

    def test_single_store_sizing(self):
        import layout_plan as L
        from chim import single_volume as S
        boot = self.make_stores(('chimi',))
        sizes = dict(L.walk(boot))
        S.measure_stores(sizes, boot, None, None, 16384)
        for rel, data in self.data.items():
            self.assertEqual(sizes['id1/chimi/' + rel], len(P.pack(data)))
        (boot / 'id1/chimi/frames/f.ccf').write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError, 'mismatch'):
            S.measure_stores(dict(L.walk(boot)), boot, None, None, 16384)

    def test_fixed_overflow_refuses_before_compression(self):
        import layout_plan as L
        import payload_preflight as T
        from chim import single_volume as S
        cfg = dict(L.resolve(), single_volume=True, base_step=16384, store_step=None)
        # The fixed payload can be the boot files, maps or the additional reserve.
        fixed = {'id1/a': 995000000, 'id1/b': 995000000}
        with mock.patch.object(P, 'pack', side_effect=AssertionError('late rejection')):
            with self.assertRaisesRegex(ValueError, '0/2 files, no spill'):
                T.compact_disk_layout(self.base, fixed, [], self.base, cfg)
            with self.assertRaisesRegex(ValueError, '0/2 files, no spill'):
                T.compact_disk_layout(self.base, {}, [], self.base, dict(cfg, boot_headroom_mib=1907))
            sizes = dict(L.walk(self.root))
            with self.assertRaisesRegex(ValueError, '0/2 files, no spill'):
                S.measure_stores({}, self.base, None, None, None, world=sizes, base=self.root,
                                 base_step=16384, maps=list(fixed.items()))
        self.assertEqual(sizes, dict(L.walk(self.root)))

    # Count calls to the injected encoder without a disk cache serving previous fixtures.
    @mock.patch.dict('os.environ', AMIWIND_PASS_CACHE='off')
    def test_running_minimum_stops_without_touching_the_remainder(self):
        import layout_plan as L
        from chim import single_volume as S
        sizes = dict(L.walk(self.root))
        # The next measurement would exceed the available allocation.
        with mock.patch.object(S, '_budget', return_value=0), \
                mock.patch.object(P, 'pack', side_effect=lambda x, step: x) as pack, \
                mock.patch.object(S, '_lengths', {}):
            with self.assertRaisesRegex(ValueError, '1/2 files, no spill'):
                S.measure_stores({}, self.base, None, None, None, world=sizes, base=self.root,
                                 base_step=16384, workers=1)
            self.assertEqual(pack.call_count, 1)
        self.assertEqual(sizes, dict(L.walk(self.root)))

    # Count calls to the injected encoder without a disk cache serving previous fixtures.
    @mock.patch.dict('os.environ', AMIWIND_PASS_CACHE='off')
    def test_preflight_reuses_only_identical_content_and_settings(self):
        import layout_plan as L
        from chim import single_volume as S
        def run(step=16384, workers=1):
            sizes = dict(L.walk(self.root))
            S.measure_stores({}, self.base, None, None, None, world=sizes, base=self.root,
                             base_step=step, workers=workers)
            return sizes
        with mock.patch.object(S, '_lengths', {}), mock.patch.object(P, 'pack', wraps=P.pack) as pack:
            serial = run()
            self.assertEqual(pack.call_count, 2)
            self.assertEqual(run(workers=2), serial)
            self.assertEqual(pack.call_count, 2)
            with mock.patch.object(P, 'FILTERS', ((0, False),)):
                run()
            self.assertEqual(pack.call_count, 4)
            name = 'frames/f.ccf'
            old = self.data[name]
            self.data[name] = random.Random(838).randbytes(len(old))
            (self.root / name).write_bytes(self.data[name])
            with self.assertRaisesRegex(ValueError, 'mismatch'):
                run()
            self.index()
            self.assertEqual(run()[name], len(old))
            self.assertEqual(pack.call_count, 5)

    def test_cached_layout_and_placement_are_the_plain_run_byte_for_byte(self):
        import layout_plan as L
        import payload_preflight as T
        from chim import assetpack as A, modelpack as M, pack_cache as C, single_volume as S

        boot = self.make_stores(('chimi',))
        item = b'AWB1' + bytes(16400)
        files = {'id1/sound/dir/a.wav': self.wave(6000), 'id1/progs/m.mdl': self.model(),
                 A.AREA: self.area_table(item, item)}
        for name, contents in files.items():
            path = boot / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
        args = argparse.Namespace(chim_world=self.base, chim_single_volume=True, chim_file_blocks=16384,
                                  chim_store_blocks=16384, sound_blocks=16384, area_blocks=16384, model_blocks=16384)
        cfg = S.settings(args, dict(L.resolve(), sound_step=16384, area_step=16384, model_step=16384))

        def run():
            # Drop the in-process length table each time: a second invocation starting from disk.
            with mock.patch.object(S, '_lengths', {}):
                plan = T.check_disk_layout(boot, set(), [], self.base, cfg, layout_workers=2)['layout_plan']
            with P.image_store(args, self.base, 2) as mirror, P.image_stores(args, boot, self.base, 2), \
                    M.image_models(args, boot, self.base, 2), A.image_sounds(args, boot, self.base, 2), \
                    A.image_areas(args, boot, self.base, 2):
                actual = S.plan(dict(L.walk(boot)), [], L.walk(mirror), cfg, plan)
                self.assertEqual(plan['partitions'], actual['partitions'])
                mounted = {key: (boot / key).read_bytes() for key in files}
            for key, data in files.items():
                self.assertEqual((boot / key).read_bytes(), data)
            manifests = {p.name: p.read_bytes() for p in self.base.glob('*-blocks.json')}
            self.assertEqual(len(manifests), 5)
            return plan['partitions'], mounted, manifests

        with mock.patch.dict('os.environ', AMIWIND_PASS_CACHE='off'):
            expected = run()
        with mock.patch.dict('os.environ', AMIWIND_PASS_CACHE=str(self.base / 'cache'), AMIWIND_CACHE_FALLBACK=''), \
                mock.patch.object(C, '_counts', {}):
            self.assertEqual(run(), expected)
            first = C.counts()
            self.assertEqual(set(first), {'base', 'store', 'sound', 'model', 'area-record'})
            self.assertEqual(sum(row['misses'] for row in first.values()), 7)
            with mock.patch.object(P, '_compress', side_effect=AssertionError('packed twice')):
                self.assertEqual(run(), expected)
            for kind, row in C.counts().items():
                self.assertEqual(row['misses'], first[kind]['misses'])
                self.assertGreater(row['hits'], first[kind]['hits'])

    def test_pack_cache_repair_and_inputs(self):
        from concurrent.futures import ThreadPoolExecutor
        from chim import pack_cache as C

        cache = self.base / 'cache'
        raw = self.data['frames/f.ccf']
        plain = bytes(87)
        make = mock.Mock(wraps=P.pack)

        def encode(data):
            return C.encode('store', data, 16384, make)

        with mock.patch.dict('os.environ', AMIWIND_PASS_CACHE=str(cache), AMIWIND_CACHE_FALLBACK=''):
            with ThreadPoolExecutor(max_workers=2) as pool:
                self.assertEqual(list(pool.map(encode, (raw, raw))), [P.pack(raw)] * 2)
            self.assertEqual(make.call_count, 1)
            blob, = (cache / 'sfb1').rglob('*.bin')
            blob.write_bytes(blob.read_bytes()[:-1])
            self.assertEqual(encode(raw), P.pack(raw))
            self.assertEqual(encode(raw), P.pack(raw))
            self.assertEqual(make.call_count, 2)
            self.assertEqual(encode(plain), plain)
            self.assertEqual(encode(plain), plain)
            self.assertEqual(make.call_count, 3)
            row, = [p for p in (cache / 'sfb1').rglob('*.json') if json.loads(p.read_bytes())['row'][1] == 'plain']
            row.write_bytes(b'[]')
            self.assertEqual(encode(plain), plain)
            self.assertEqual(make.call_count, 4)
            self.assertEqual(C.encode('base', raw, 16384, make), P.pack(raw))
            with mock.patch.object(P, 'FILTERS', ((0, False),)):
                self.assertEqual(encode(raw), P.pack(raw))
            with mock.patch.object(P, 'LEVEL', 7):
                self.assertEqual(encode(raw), P.pack(raw))
            version = P._library().ZSTD_versionNumber()
            with mock.patch.object(P._library(), 'ZSTD_versionNumber', return_value=version + 1):
                self.assertEqual(encode(raw), P.pack(raw))
            self.assertEqual(make.call_count, 8)
            with mock.patch.dict('os.environ', AMIWIND_PASS_CACHE='off'):
                encode(raw)
                encode(raw)
            self.assertEqual(make.call_count, 10)

    def test_two_writers_with_one_process_number_never_publish_half_a_file(self):
        # Two containers on one cache can both be process 1. The second opens its temporary file at the worst moment:
        # when the first has written its own and is about to rename it.
        from chim import pack_cache as C

        cache = self.base / 'cache-two-writers'
        raw = self.data['frames/f.ccf']
        packed = P.pack(raw)
        first = threading.current_thread()
        written, opened, published = threading.Event(), threading.Event(), threading.Event()
        replace, results = os.replace, []

        def encode():
            return C.encode('store', raw, 16384, P.pack)

        def late_open(path, mode):
            if threading.current_thread() is first or opened.is_set():
                return open(path, mode)
            self.assertTrue(written.wait(30))
            stream = open(path, mode)
            opened.set()
            self.assertTrue(published.wait(30))
            return stream

        def slow_replace(source, target):
            if threading.current_thread() is first and not written.is_set():
                written.set()
                self.assertTrue(opened.wait(30))
            replace(source, target)

        def entry_is_whole():
            blob, = (cache / 'sfb1').rglob('*.bin')
            self.assertEqual(blob.read_bytes(), packed)
            with mock.patch.object(P, 'pack', side_effect=AssertionError('packed again')) as again:
                self.assertEqual(C.encode('store', raw, 16384, again), packed)

        with mock.patch.dict('os.environ', AMIWIND_PASS_CACHE=str(cache), AMIWIND_CACHE_FALLBACK=''):
            C._sources('store')     # its digest is worked out before P.pack is replaced
            with mock.patch.object(C, '_locks', [contextlib.nullcontext()] * 256), \
                    mock.patch.object(C, 'open', late_open, create=True), mock.patch.object(C.os, 'replace', slow_replace):
                second = threading.Thread(target=lambda: results.append(encode()))
                second.start()
                try:
                    results.append(encode())
                    entry_is_whole()
                finally:
                    published.set()
                    second.join(60)
            self.assertEqual(results, [packed, packed])
            entry_is_whole()
            self.assertEqual([p.name for p in cache.rglob('*.tmp')], [])

    def test_a_failed_write_leaves_the_entry_as_it_was(self):
        from chim import pack_cache as C

        target = self.base / 'published' / 'entry.bin'
        target.parent.mkdir()
        C._publish(target, b'first')
        with mock.patch.object(C.os, 'replace', side_effect=OSError('disk')), self.assertRaises(OSError):
            C._publish(target, b'second')
        self.assertEqual(target.read_bytes(), b'first')
        C._publish(target, b'third')
        self.assertEqual(target.read_bytes(), b'third')

    def test_warm_lengths_still_stop_on_first_overflow(self):
        import layout_plan as L
        from chim import single_volume as S
        with mock.patch.dict('os.environ', AMIWIND_PASS_CACHE=str(self.base / 'cache'), AMIWIND_CACHE_FALLBACK=''):
            def run(sizes):
                with mock.patch.object(S, '_lengths', {}):
                    S.measure_stores({}, self.base, None, None, None, world=sizes, base=self.root,
                                     base_step=16384, workers=1)
            run(dict(L.walk(self.root)))
            # Both warm files must count against the limit. A zero-byte budget
            # permits only the first block already reserved for each file.
            for name in self.data:
                self.data[name] = random.Random(97).randbytes(len(self.data[name]))
                (self.root / name).write_bytes(self.data[name])
            self.index()
            run(dict(L.walk(self.root)))
            sizes = dict(L.walk(self.root))
            with mock.patch.object(S, '_budget', return_value=0), \
                    mock.patch.object(P, '_compress', side_effect=AssertionError('unexpected miss')), \
                    mock.patch.object(S, '_length', wraps=S._length) as measure:
                with self.assertRaisesRegex(ValueError, '1/2 files, no spill'):
                    run(sizes)
                self.assertEqual(measure.call_count, 1)
            self.assertEqual(sizes, dict(L.walk(self.root)))

    def test_new_bound_matches_exact_block_arithmetic(self):
        import layout_plan as L
        from chim import single_volume as S
        from world_volumes import ide_cylinder_bytes, RDB_BYTES
        rng = random.Random(838)
        for reserve in (100, 110, 330):
            for _ in range(32):
                rows = {L.VOLUMES_FILE: 5, 'id1/fixed': rng.randrange(700000000, 999999999),
                        'id1/other': rng.randrange(700000000, 999999999)}
                folded = {'id1/chim/frame%d' % i: n for i, n in enumerate(
                    [0, 1, 512, 513, 72*512, 72*512+1, rng.randrange(1, 16000000)])}
                rows.update(folded)
                budget = S._budget(rows, set(folded), reserve)
                extra = sum(L.file_blocks(n) - L.file_blocks(min(n, 1)) for n in folded.values()) * L.BLOCK
                p = L.Part('DH0', 'AMIWIND', 'boot', reserve)
                p.add([(k, n) for k, n in rows.items() if k != L.VOLUMES_FILE])
                self.assertEqual(budget - extra, L.free_bytes(1907, p.blocks) - p.headroom)
                self.assertEqual(budget >= extra, ide_cylinder_bytes(p.mib_with()*L.MIB + RDB_BYTES) <= S.LIMIT)

    def test_preflight_and_packed_boot_with_both_options(self):
        import layout_plan as L
        import payload_preflight as T
        from chim import single_volume as S
        boot = self.make_stores(('chimi', 'chimsea'))
        cfg = dict(L.resolve(), single_volume=True, base_step=16384, store_step=16384)
        args = argparse.Namespace(chim_file_blocks=16384, chim_store_blocks=16384, chim_world=self.base)
        untouched = dict(L.walk(boot))
        with mock.patch.object(S, '_lengths', {}):
            report = T.check_disk_layout(boot, set(), [], self.base, cfg, layout_workers=2)
        self.assertEqual(dict(L.walk(boot)), untouched)
        with P.image_store(args, self.base, 1) as disk_root, P.image_stores(args, boot, self.base, 1):
            actual = S.plan(dict(L.walk(boot)), [], L.walk(disk_root), cfg, report['layout_plan'])
            self.assertEqual(report['layout_plan']['partitions'], actual['partitions'])
            self.assertEqual(actual['ide_bytes'], report['bytes'])
        self.assertEqual(dict(L.walk(boot)), untouched)

    @staticmethod
    def model():
        # Version 6 mdl_t, one 128 x 128 skin, one triangle and one simple frame.
        header = struct.pack('<4si3f3ff3f8if', b'IDPO', 6, 1, 1, 1, 0, 0, 0, 4, 0, 0, 0,
                             1, 128, 128, 3, 1, 1, 0, 0, 1)
        skin = bytes(4) + b's' * 16384
        coords = struct.pack('<9i', 0, 0, 0, 0, 127, 0, 0, 0, 127)
        tri = struct.pack('<4i', 1, 0, 1, 2)
        frame = struct.pack('<I4B4B16s', 0, 0, 0, 0, 0, 1, 1, 0, 0, b'idle') + bytes.fromhex(
            '00 00 00 00 01 00 00 00 00 01 00 00')
        return header + skin + coords + tri + frame

    def test_model_options_only_rekey_image(self):
        from build_font_options import add_builder_options
        import build_aga
        from chim import modelpack as M
        p = argparse.ArgumentParser()
        add_builder_options(p)
        args = p.parse_args([])
        self.assertIsNone(args.model_blocks)
        steps = [('actor', ['a']), ('image', ['image'])]
        self.assertIs(P.image_steps(steps, None), steps)
        with mock.patch.object(P, '_library', side_effect=AssertionError), M.image_models(
                args, self.base, self.base, 1) as r:
            self.assertIsNone(r)
        for step in P.STEPS:
            args = p.parse_args(['--model-blocks', str(step)])
            self.assertEqual(build_aga.disk_layout_settings(args)['model_step'], step)
            changed = P.image_steps(steps, None, model_step=step)
            self.assertEqual(changed[0], steps[0])
            self.assertEqual(changed[1][1][-2:], ['--model-blocks', str(step)])
        with self.assertRaises(ValueError):
            P.image_steps(steps, None, model_step=4096)

    def test_model_header_and_row_integrity(self):
        from chim import modelpack as M
        raw = self.model()
        for step in P.STEPS:
            body = M.packed(raw, step)
            self.assertEqual(body[:84], raw[:84])
            self.assertEqual(struct.unpack_from('>4sII', body, 84), (b'SFB1', len(raw)-84, step))
            self.assertEqual(M.decoded(body, len(raw)), raw)
            with self.assertRaises(ValueError):
                M.packed(body, step)
            for pos in (0, 84, 88, 100, len(body)-1):
                changed = bytearray(body)
                changed[pos] ^= 1
                with self.assertRaises(ValueError):
                    M.decoded(bytes(changed), len(raw))
        for src in (b'NOPE' + raw[4:], raw[:590], raw[:84]+random.Random(84).randbytes(24000)):
            self.assertEqual(M.packed(src, 16384), src)

    def test_model_body_reader_ceiling(self):
        # what the engine's whole-file model loader takes, the header included (model.c AW_AliasFile): a packed model the
        # stream leaves out has no other way in, so both sides of that length
        from chim import modelpack as M
        source = (ROOT / 'engine/aga/src/model.c').read_text(encoding='utf-8')
        self.assertIn('size>512*1024){fclose(f);return NULL;}', source)
        self.assertIn('rest>512*1024-AW_MODELPACK_HEAD', source)
        header = self.model()[:84]
        for step in P.STEPS:
            body = b'x' * (512 * 1024 - 84)
            at = M.packed(header + body, step)
            self.assertEqual(at[84:88], b'SFB1')
            self.assertEqual(M.decoded(at, 84 + len(body)), header + body)
            over = header + body + b'x'
            self.assertEqual(M.packed(over, step), over)
            with self.assertRaisesRegex(ValueError, 'invalid packed IDPO'):
                M.decoded(header + P.pack(over[84:], step), len(over))

    def test_model_preflight_workers_preserve_sizes_and_errors(self):
        from chim import single_volume as S, modelpack as M
        tasks, expected = {}, {}
        raw = self.model()
        for k in range(43):
            path = self.base / ('m%d.mdl' % k)
            data = raw + k.to_bytes(4, 'big') if k else b'plain'
            path.write_bytes(data)
            tasks[path.name] = path, len(data), None, 16384
            expected[path.name] = len(M.packed(data, 16384))
        for count in (1, 2, 33):
            sizes = {}
            with mock.patch.object(S, '_lengths', {}), mock.patch.object(
                    S, 'ThreadPoolExecutor', wraps=S.ThreadPoolExecutor) as pool:
                S.measure_models(sizes, tasks, count)
                if count == 1:
                    pool.assert_not_called()
                else:
                    pool.assert_called_once_with(max_workers=count)
            self.assertEqual(sizes, expected)
        (self.base/'m0.mdl').write_bytes(b'shorter')
        for count in (1, 2):
            sizes = {'other': 5}
            with self.assertRaisesRegex(ValueError, 'mismatch'):
                S.measure_models(sizes, tasks, count)
            self.assertEqual(sizes, {'other': 5})

    def test_models_restore_and_verify_moved_files(self):
        from chim import modelpack as M
        args = argparse.Namespace(model_blocks=16384)
        boot = self.base/'boot'
        raw = self.model()
        files = {'id1/progs/a.mdl': raw, 'id1/items/b.MDL': b'NOPE' + raw, 'id1/x.awsk': raw,
                 'id1/progs/a.awtp': raw, 'id1/c.spr': raw}
        for rel, data in files.items():
            (boot/rel).parent.mkdir(exist_ok=True, parents=True)
            (boot/rel).write_bytes(data)
        with M.image_models(args, boot, self.base, 2) as report:
            self.assertEqual((report['count'], report['packed']), (2, 1))
            for name in files:
                if name != 'id1/progs/a.mdl':
                    self.assertEqual((boot/name).read_bytes(), files[name])
            rows = [dict(path=r['path'], bytes=r['after'], sha256=r['result_sha256']) for r in report['files']]
            M.check_rows(report, rows[:1], [dict(files=rows[1:])])
            with self.assertRaises(ValueError):
                M.check_rows(report, rows[:1], [])
            with self.assertRaises(ValueError):
                M.check_rows(report, [dict(x, sha256='bad') for x in rows], [])
            (boot/'id1/progs/a.mdl').unlink()
        self.assertEqual(json.loads((self.base/'model-blocks.json').read_bytes())['files'], report['files'])
        for rel, data in files.items():
            self.assertEqual((boot/rel).read_bytes(), data)
        with self.assertRaisesRegex(RuntimeError, 'interrupted'):
            with M.image_models(args, boot, self.base, 1):
                raise RuntimeError('interrupted')
        self.assertEqual((boot/'id1/progs/a.mdl').read_bytes(), raw)

    def test_capped_models_use_later_actor_override(self):
        from chim import modelpack as M, single_volume as S
        import layout_plan as L
        import payload_preflight as T
        boot = self.make_stores(('chimi',))
        name = 'id1/progs/m.mdl'
        actor = self.base/'actors'
        raw = self.model()
        for root, data in ((boot, b'NOPE'+raw[4:]), (actor, raw)):
            (root/name).parent.mkdir(parents=True, exist_ok=True)
            (root/name).write_bytes(data)
        args = argparse.Namespace(chim_file_blocks=16384, chim_store_blocks=16384, chim_world=self.base,
                                  model_blocks=16384, chim_single_volume=True)
        cfg = S.settings(args, dict(L.resolve(), model_step=16384))
        report = T.check_disk_layout(boot, set(), [], self.base, cfg, actor_library=actor, layout_workers=2)
        (boot/name).write_bytes(raw)
        with (P.image_store(args, self.base, 1) as disk_root, P.image_stores(args, boot, self.base, 1),
              M.image_models(args, boot, self.base, 1)):
            actual = S.plan(dict(L.walk(boot)), [], L.walk(disk_root), cfg, report['layout_plan'])
        self.assertEqual(actual['partitions'], report['layout_plan']['partitions'])
        self.assertEqual((boot/name).read_bytes(), raw)
        with mock.patch.object(P, 'pack', side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, '0/'):
                T.check_disk_layout(boot, set(), [], self.base, dict(cfg, boot_headroom_mib=1907))


    @staticmethod
    def wave(n):
        fmt = struct.pack('<4sIHHIIHH', b'fmt ', 16, 1, 1, 11025, 11025, 1, 8)
        return b'RIFF' + struct.pack('<I', n - 8) + b'WAVE' + fmt + b'data' + struct.pack('<I', n - 44) + bytes(n - 44)

    @staticmethod
    def area_table(*records):
        # Index in key order, records physically reversed. Real directories and one head.
        pos = 24 + 12 * len(records)
        head = b'AWA1' + struct.pack('<5I', len(records), pos, 1, pos + 8, 1)
        dirs = struct.pack('<IHHIHHI', 7, 0, 0, 13, len(records)-1, 0, 13)
        at = pos + len(dirs)
        rows = []
        for i in reversed(range(len(records))):
            rows.append(struct.pack('<III', i + 1, at, len(records[i])))
            at += len(records[i])
        return head + b''.join(reversed(rows)) + dirs + b''.join(reversed(records))

    def test_sound_and_area_options(self):
        from chim import assetpack as A
        import build_aga
        parser = argparse.ArgumentParser()
        P.add_option(parser)
        empty = parser.parse_args([])
        self.assertEqual((empty.area_blocks, empty.sound_blocks), (None, None))
        with mock.patch.object(P, '_library', side_effect=AssertionError), A.image_sounds(
                empty, self.base, self.base, 1) as s, A.image_areas(empty, self.base, self.base, 1) as a:
            self.assertIsNone(s)
            self.assertIsNone(a)
        steps = [('other', ['a']), ('image', ['image'])]
        for kind in ('area', 'sound'):
            for size in P.STEPS:
                opts = ['--' + kind + '-blocks', str(size)]
                args = parser.parse_args(opts)
                self.assertEqual(build_aga.disk_layout_settings(args)[kind + '_step'], size)
                self.assertEqual(P.image_steps(steps, None, **{kind + '_step': size}),
                                 [steps[0], ('image', ['image'] + opts)])
            with self.assertRaises(ValueError):
                P.image_steps(steps, None, **{kind + '_step': 128})

    def test_wav_reader_limit_and_integrity(self):
        from chim import assetpack as A
        raw = self.wave(786432)
        for step in P.STEPS:
            enc = A.sound(raw, step)
            self.assertTrue(enc.startswith(b'SFB1'))
            self.assertEqual(A.unsound(enc, len(raw)), raw)
            with self.assertRaises(ValueError):
                A.unsound(enc[:-1], len(raw))
            for bad in (self.wave(786433), self.wave(512), raw[:-2], raw[:12] + bytes(len(raw)-12),
                        b'RIFF' + raw[4:8] + b'nope' + raw[12:]):
                self.assertEqual(A.sound(bad, step), bad)
            with self.assertRaises(ValueError):
                A.sound(enc, step)

    def test_area_offsets_limits_and_integrity(self):
        from chim import assetpack as A
        records = [b'AWB1' + bytes(n - 4) for n in (786432, 16, 786433, 188)]
        raw = self.area_table(*records)
        for step in P.STEPS:
            disk = A.areas(raw, step)
            base, entries = A._records(disk)
            self.assertEqual(disk[:24], raw[:24])
            self.assertEqual(disk[24 + 48:base], raw[24 + 48:base])
            self.assertEqual([e[2] for e in entries], [60, 48, 36, 24])
            at = base
            for i, (off, n, row) in enumerate(entries):
                self.assertEqual(off, at)
                self.assertEqual(struct.unpack_from('<III', disk, row), (4-i, off, n))
                if i in (0, 3):
                    self.assertLess(n, len(records[3-i]))
                    self.assertEqual(disk[off:off+4], b'SFB1')
                else:
                    self.assertEqual(disk[off:off+n], records[3-i])
                at += n
            self.assertEqual(at, len(disk))
            self.assertEqual(A.unareas(disk, len(raw)), raw)
            for index in (0, 8, 28, base+5, base+12, len(disk)-1):
                bad = bytearray(disk)
                bad[index] ^= 1
                with self.assertRaises(ValueError):
                    A.unareas(bytes(bad), len(raw))
            with self.assertRaises(ValueError):
                A.areas(disk, step)
            with self.assertRaises(ValueError):
                A.areas(raw + b'!', step)

    def test_assets_rollback_readback_and_preflight(self):
        from chim import assetpack as A, modelpack as M, single_volume as S
        import layout_plan as L
        import payload_preflight as T
        boot = self.make_stores(('chimi',))
        sound = 'id1/sound/dir/a.WAV'
        outside = 'id1/music/song.wav'
        data = {sound: self.wave(6000), outside: self.wave(5000), A.AREA: self.area_table(b'AWB1'+bytes(16400))}
        for name, raw in data.items():
            (boot/name).parent.mkdir(parents=True, exist_ok=True)
            (boot/name).write_bytes(raw)
        args = argparse.Namespace(chim_world=self.base, chim_single_volume=True, sound_blocks=16384, area_blocks=16384)
        cfg = S.settings(args, dict(L.resolve(), sound_step=16384, area_step=16384))
        plan = T.check_disk_layout(boot, set(), [], self.base, cfg, layout_workers=2)['layout_plan']
        with self.assertRaisesRegex(RuntimeError, 'intentional'):
            with A.image_sounds(args, boot, self.base, 2), A.image_areas(args, boot, self.base, 1):
                raise RuntimeError('intentional')
        self.assertFalse((self.base/'sound-blocks.json').exists())
        self.assertFalse((self.base/'area-blocks.json').exists())
        with A.image_sounds(args, boot, self.base, 2) as sr, A.image_areas(args, boot, self.base, 1) as ar:
            self.assertEqual((boot/outside).read_bytes(), data[outside])
            actual = S.plan(dict(L.walk(boot)), [], L.walk(self.base/'chim'), cfg, plan)
            self.assertEqual(plan['partitions'], actual['partitions'])
            for report, select, name in ((sr, A.is_sound, sound), (ar, A.is_area, A.AREA)):
                self.assertEqual((report['count'], report['packed']), (1, 1))
                body = (boot/name).read_bytes()
                row = dict(path=name, bytes=len(body), sha256=hashlib.sha256(body).hexdigest())
                M.check_rows(report, [], [dict(files=[row])], select)
                with self.assertRaises(ValueError):
                    M.check_rows(report, [dict(row, bytes=12)], [], select)
        for name, raw in data.items():
            self.assertEqual((boot/name).read_bytes(), raw)
        for report in (sr, ar):
            digest = hashlib.sha256((self.base/report['receipt']).read_bytes()).hexdigest()
            self.assertEqual(digest, report['sha256'])

    def test_sound_preflight_measures_late_catalogue(self):
        from chim import assetpack as A, single_volume as S
        import layout_plan as L
        import payload_preflight as T
        boot = self.make_stores(('chimi',))
        media = self.base/'media'
        name = 'id1/sound/pool/sample.wav'
        raw = self.wave(44000)
        (media/name).parent.mkdir(parents=True)
        (media/name).write_bytes(raw)
        entries = [dict(status='included', path=name[4:], bytes=len(raw)),
                   dict(status='excluded', path='sound/no.wav', bytes=120)]
        (media/'media-coverage.json').write_text(json.dumps(dict(format='AWMEDIA1', entries=entries)),
                                                encoding='utf-8', newline='\n')
        args = argparse.Namespace(chim_world=self.base, chim_single_volume=True, sound_blocks=16384)
        for single in (False, True):
            cfg = dict(L.resolve(), sound_step=16384)
            if single:
                cfg = S.settings(args, cfg)
            table = T.check_disk_layout(boot, set(), [], self.base, cfg, media=media, layout_workers=2)
            (boot/name).parent.mkdir(parents=True, exist_ok=True)
            (boot/name).write_bytes(raw)
            staged = T.check_disk_layout(boot, set(), [], self.base, cfg, media=media, layout_workers=2)
            self.assertEqual(table['layout_plan']['partitions'], staged['layout_plan']['partitions'])
            if single:
                with A.image_sounds(args, boot, self.base, 1):
                    plan = S.plan(dict(L.walk(boot)), [], L.walk(self.base/'chim'), cfg, table['layout_plan'])
                self.assertEqual(table['layout_plan']['partitions'], plan['partitions'])
            (boot/name).unlink()
        (media/name).write_bytes(raw[:-1])
        with self.assertRaisesRegex(ValueError, 'mismatch'):
            T.check_disk_layout(boot, set(), [], self.base, cfg, media=media)
        (media/name).unlink()
        with self.assertRaisesRegex(ValueError, 'missing|linked'):
            T.check_disk_layout(boot, set(), [], self.base, cfg, media=media)

    def test_first_preflight_sounds_use_installer_sources(self):
        from chim import assetpack as A, single_volume as S
        import layout_plan as L
        import payload_preflight as T
        import room_batches
        boot = self.make_stores(('chimi',))
        rooms, actors = self.base/'rooms', self.base/'actors'
        oil, foot, extra = ('id1/sound/env/oil_bubbly.wav', 'id1/sound/aw/foot.wav', 'id1/sound/aw/call.wav')
        for root, data in ((rooms, {oil: 53106, foot: 7200}), (actors, {foot: 18244, extra: 5500})):
            for name, length in data.items():
                (root/name).parent.mkdir(parents=True, exist_ok=True)
                (root/name).write_bytes(self.wave(length))
        record = dict(files={k[4:]: {} for k in (oil, foot)})
        (rooms/room_batches.RECORD).write_text(json.dumps(record), encoding='utf-8', newline='\n')
        args = argparse.Namespace(chim_world=self.base, chim_single_volume=True, sound_blocks=16384)
        selected = {oil: rooms, foot: actors, extra: actors}
        for single in (False, True):
            cfg = dict(L.resolve(), sound_step=16384)
            if single:
                cfg = S.settings(args, cfg)
            pre = T.check_disk_layout(boot, set(), [], self.base, cfg, actor_library=actors, room_batches=rooms,
                                      layout_workers=2)['layout_plan']
            for name, root in selected.items():
                (boot/name).parent.mkdir(parents=True, exist_ok=True)
                (boot/name).write_bytes((root/name).read_bytes())
            staged = T.check_disk_layout(boot, set(), [], self.base, cfg, layout_workers=1)['layout_plan']
            self.assertEqual(pre['partitions'], staged['partitions'])
            if single:
                with A.image_sounds(args, boot, self.base, 2):
                    actual = S.plan(dict(L.walk(boot)), [], L.walk(self.base/'chim'), cfg, pre)
                self.assertEqual(pre['partitions'], actual['partitions'])
            for name in selected:
                (boot/name).unlink()
        (rooms/oil).unlink()
        (rooms/oil).symlink_to(actors/foot)
        with self.assertRaisesRegex(ValueError, 'linked sound'):
            T.check_disk_layout(boot, set(), [], self.base, cfg, actor_library=actors, room_batches=rooms)

    def test_single_ops_and_gate(self):
        from chim import single_volume as S
        extra = self.root / 'another'
        extra.write_bytes(b'plain')
        ops = S.add_world_ops([('dir', 'id1')], self.root)
        self.assertEqual(ops.count(('dir', 'id1')), 1)
        self.assertEqual([op[-1] for op in ops if op[0] == 'file'],
                         ['id1/chim/' + name for name in disk.pack_order(self.root) + ['another']])
        with self.assertRaisesRegex(ValueError, 'already'):
            S.add_world_ops(ops, self.root)
        with mock.patch('ffs_readback.read_back', return_value=([], [], 'world.cwi')):
            with self.assertRaisesRegex(ValueError, 'mismatch'):
                S.read_world('dummy', self.root, 1)
        with mock.patch('ffs_readback.read_back', return_value=([], [], None)), \
                mock.patch.object(disk, 'layout_gate', return_value={'ok': False, 'failures': ['order']}):
            with self.assertRaisesRegex(ValueError, 'order'):
                S.read_world('dummy', self.root, 1)

    def test_single_compact_path_no_image(self):
        import build_aga as B
        import world_volumes as W
        import payload_preflight as T
        from chim import single_volume as S
        boot = self.base / 'boot'
        id1 = boot / 'id1'
        id1.mkdir(parents=True)
        self.out.mkdir()
        W.write_volumes_file(id1, 1)
        for name in ('receipt', 'stats', 'validate'):
            (self.base / ('chim-' + name + '.json')).write_bytes(b'{}')
        args = argparse.Namespace(chim_single_volume=True, chim_world=self.base, xdftool='unused')
        cfg = B.disk_layout_settings(args)
        pre = T.compact_disk_layout(boot, {}, [], self.base, cfg)
        (self.out / 'layout-plan.json').write_text(json.dumps(pre['layout_plan']), encoding='utf-8', newline='\n')
        rows = [dict(path=name, bytes=p.stat().st_size) for p, name in S.world_pairs(self.root)]
        frames = dict(receipt={'builder': 'fixture'}, areas=[], frame_maps=[])
        actual = []
        with mock.patch.object(W, 'write_boot_partition', return_value='boot') as writer, \
                mock.patch.object(S, 'read_world', return_value=(rows, {'ok': True})):
            worlds, rec, drives, _, _, _ = B.compact_layout(
                args, boot, self.out, 'dummy', [], frames, cfg, 1, lambda _: 'test.hdf', boot_world_files=actual)
        self.assertEqual(writer.call_args.kwargs['boot_world'], str(self.root))
        self.assertEqual((worlds, rec['partition'], rec['volume'], rec['files']), ([], 'DH0', 'AMIWIND', 3))
        self.assertEqual(actual, rows)
        self.assertEqual(len(drives), 1)
        self.assertFalse((id1 / 'world/volumes.awv').exists())
        self.assertEqual(rec['stats_sha256'], hashlib.sha256(b'{}').hexdigest())


class PhysicalSizeLedger(unittest.TestCase):
    """The logical staging tree can differ from DH0 in both directions."""

    def collect(self, single=True, moved=False, corrupt=None):
        import size_ledger as L
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder) / 'image'
            boot = image / 'boot'
            # The plain store is restored after writing, even if moved to DW0.
            (boot / 'id1/chimi').mkdir(parents=True)
            (boot / 'id1/chimi/a.ccs').write_bytes(bytes(8000))
            (boot / 'AmiWind').write_bytes(bytes(100))
            (boot / 'id1/music').mkdir()
            (boot / 'id1/music/t1').write_bytes(bytes(1000))
            data = {'AmiWind': 100, 'id1/music/t1': 1000}
            if not moved:
                data['id1/chimi/a.ccs'] = 1000
            if single:
                data['id1/chim/world.cwi'] = 2000
            rows = [dict(partition='DH0', payload_bytes=sum(data.values()), files=len(data), readback='passed')]
            measured = L.physical_boot_groups([dict(path=p, bytes=n) for p, n in data.items()], rows)
            if corrupt is not None:
                corrupt(measured)
            if not single:
                rows.append(dict(partition='DW0', payload_bytes=2000 + 1000 * moved, files=1 + int(moved)))
            if moved:
                manifest = dict(partitions=[dict(partition='DW0', files=[dict(path='id1/chimi/a.ccs', bytes=1000)])])
                (image / 'world-partitions.json').write_text(json.dumps(manifest), encoding='utf-8', newline='\n')
            record = dict(partitions=rows, payload_bytes=4100,
                          chim_world=dict(partition='DH0' if single else 'DW0', payload_bytes=2000),
                          disk_layout_plan=dict(boot_groups=measured, store_blocks=dict(step=16384)))
            (image / 'build.json').write_text(json.dumps(record), encoding='utf-8', newline='\n')
            return L.collect(folder)

    def test_both_placements_and_moved_store(self):
        for single, moved in ((True, False), (False, False), (False, True)):
            with self.subTest(single=single, moved=moved):
                r = self.collect(single, moved)
                self.assertEqual((r['status'], r['payload_bytes']), ('complete', 4100))
                self.assertEqual({k: v['bytes'] for k, v in r['groups'].items() if v['bytes']},
                                 {'other': 1100, 'music': 1000, 'chim-world': 2000})
                self.assertEqual(sum(v['files'] for v in r['groups'].values()), 4)

    def test_invalid_measures_are_refused(self):
        for change in (lambda g: g.pop('other'), lambda g: g['other'].update(bytes=1101),
                       lambda g: g['music'].update(files=0), lambda g: g['music'].update(files=True),
                       lambda g: g['other'].update(bytes=-1)):
            with self.assertRaisesRegex(ValueError, 'DH0'):
                self.collect(corrupt=change)

    def test_readback_required_before_recording(self):
        from size_ledger import physical_boot_groups
        ok = dict(partition='DH0', readback='passed', payload_bytes=8, files=1)
        for rows in ([], [ok, ok], [dict(ok, readback='failed')], [dict(ok, files=0)], [dict(ok, payload_bytes=0)]):
            with self.assertRaisesRegex(ValueError, 'DH0'):
                physical_boot_groups([dict(path='AmiWind', bytes=8)], rows)
