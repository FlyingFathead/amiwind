"""Palette sets per area (PALETTE-PER-AREA-72): the config, the set files, the frame maps' worldspawn key and the
room rows, as the image step writes them (tools/palette_sets.py) and the engine reads them (engine/aga/src/aw_palset.c)."""
import hashlib
import json
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import palette_sets as P  # noqa: E402
from chim import format as F  # noqa: E402
from map_files import worldspawn  # noqa: E402

ICE = 'config/scene-palette-ramp.json'
RED = 'config/scene-palette-red-ramp.json'


def entity_lump(rows):
    return (''.join('{\n' + ''.join('"%s" "%s"\n' % kv for kv in row) + '}\n' for row in rows) + '\0').encode('latin-1')


def frame_map(rows):
    lumps = [b''] * 15
    lumps[0] = entity_lump(rows)
    return F.brush_image(lumps)[0]


def shared_palette():
    """A palette with every entry distinct and both ramps written where the image's palette holds them."""
    raw = bytearray()
    for i in range(256):
        raw += bytes(((i * 7) % 256, (i * 13 + 5) % 256, (255 - i) % 256))
    for rel in (ICE, RED):
        for index, rgb in P.ramp_entries(rel):
            raw[index * 3:index * 3 + 3] = bytes(rgb)
    return bytes(raw)


def awf2(rows):
    """world/interior-fog.awf in its second form: (map name, rgb, density, flags, set) rows, sorted by name."""
    out = b'AWF2' + struct.pack('<I', len(rows))
    for name, rgb, density, flags, index in sorted(rows):
        out += name.encode('ascii').ljust(16, b'\0') + bytes(rgb) + bytes((density, flags, index)) + bytes(2)
    return out


class PaletteSetConfigTests(unittest.TestCase):
    def test_the_two_sets_of_this_release(self):
        sets = P.load()
        self.assertEqual([s['index'] for s in sets], [1, 2])
        sol, chamber = sets
        self.assertEqual((sol['kind'], sol['stores'], sol['rooms'], sol['ramps'], sol['red_tint_floor']),
                         ('whole', ['chimsol', 'chimsea'], [], [ICE], False))
        self.assertEqual((chamber['kind'], chamber['stores'], chamber['rooms'], chamber['ramps'],
                          chamber['red_tint_floor']), ('tables', [], ["Akulakhan's Chamber"], [RED], True))
        self.assertEqual({s['palette'] for s in sets}, {'shared'})
        # the red tint floor is the chamber set's property: the room list is empty, so no other room gets it
        floor = json.loads((ROOT / 'config' / 'red-tint-floor-rooms.json').read_text(encoding='utf-8'))
        self.assertEqual(floor['rooms'], [])
        self.assertEqual([s['index'] for s in sets if s['red_tint_floor']], [2])

    def test_the_world_ui_stage_reads_the_same_rooms(self):
        from prepare_world_ui import palette_set_rooms
        self.assertEqual(palette_set_rooms(), {room.casefold(): s['index'] for s in P.load() for room in s['rooms']})

    def refused(self, sets, words):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'palette-sets.json'
            path.write_text(json.dumps({'format': 1, 'sets': sets}), encoding='utf-8')
            with self.assertRaises(ValueError) as caught:
                P.load(path)
            self.assertIn(words, str(caught.exception))

    def test_refusals(self):
        good = {'index': 3, 'name': 'Test', 'kind': 'tables', 'rooms': ['Some Room'], 'palette': 'shared'}
        for index in (0, 256, -1, True, '3', None):
            self.refused([dict(good, index=index)], 'index is not 1..255')
        self.refused([good, dict(good, name='Other', rooms=['Other Room'])], 'used twice')
        self.refused([dict(good, colours=1)], 'unknown keys colours')
        self.refused([dict(good, kind='half')], 'the kind is one of')
        self.refused([dict(good, rooms=[], stores=[])], 'names no store and no room')
        self.refused([dict(good, kind='whole')], 'a whole set names stores only')
        self.refused([dict(good, palette='fitted')], 'the palette is one of shared')
        self.refused([dict(good, red_tint_floor=1)], 'red_tint_floor is true or false')
        self.refused([dict(good, rooms=['Some Room', 'some room'])], 'twice')
        self.refused([dict(good, rooms=[' Some Room'])], 'must be a list of names')
        self.refused([good, dict(good, index=4, rooms=['SOME ROOM'])], 'the room SOME ROOM is in two sets')
        self.refused([dict(good, kind='whole', rooms=[], stores=['chimx']),
                      dict(good, index=4, kind='whole', rooms=[], stores=['ChimX'])], 'the store ChimX is in two sets')
        self.refused([dict(good, name='')], 'every set has a name')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'palette-sets.json'
            path.write_text(json.dumps({'format': 2, 'sets': []}), encoding='utf-8')
            self.assertRaises(ValueError, P.load, path)

    def test_the_release_ships_the_set_files_as_base_graphics(self):
        from payload_coverage import feature_of, load_features
        config = load_features()
        features = config['features'] + config.get('new_features', [])
        self.assertEqual(feature_of('id1/gfx/palset001.aps', features), ['base-graphics'])
        self.assertEqual(feature_of('id1/gfx/palset255.aps', features), ['base-graphics'])
        listed = set(json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')))
        for rel in ('tools/palette_sets.py', 'config/palette-sets.json', 'engine/aga/src/aw_palset.c',
                    'tests/aga_palset_test.c', 'tests/test_palette_sets.py'):
            self.assertIn(rel, listed)


class PaletteSetFileTests(unittest.TestCase):
    def test_the_file_is_what_the_engine_reads(self):
        engine = (ROOT / 'engine' / 'aga' / 'src' / 'aw_palset.c').read_text(encoding='utf-8')
        for line in ('#define PALSET_HEAD %d' % P.HEAD_BYTES, '#define PALSET_PALETTE %d' % P.PALETTE_BYTES,
                     '#define PALSET_COLORMAP %d' % P.COLORMAP_BYTES, '#define PALSET_FOG %d' % P.FOG_BYTES,
                     '#define PALSET_WHOLE %d' % P.KINDS['whole'], '#define PALSET_TABLES %d' % P.KINDS['tables'],
                     '#define PALSET_FLAGS_KNOWN %d' % P.FLAG_RED_TINT_FLOOR,
                     '#define PALSET_KEY "\\"%s\\""' % P.KEY, 'memcmp(head,"APS1",4)',
                     'snprintf(path,sizeof path,"gfx/palset%03d.aps",index)'):
            self.assertIn(line, engine)
        self.assertEqual(P.SET_BYTES, 21264)
        self.assertEqual(P.set_file(7), 'gfx/palset007.aps')
        # the room's set is byte 21 of its AWF2 row, as the engine reads it
        fog = (ROOT / 'engine' / 'aga' / 'src' / 'aw_fog.c').read_text(encoding='utf-8')
        self.assertIn('interior_fog_set=stride==INTERIOR_FOG_ROW2?row[21]:0;', fog)

    def test_round_trip_and_refusals(self):
        palette, colormap, fog = bytes(range(256)) * 3, bytes(range(256)) * 64, bytes(reversed(range(256))) * 16
        entry = {'index': 2, 'kind': 'tables', 'red_tint_floor': True}
        raw = P.set_bytes(entry, palette, colormap, fog)
        self.assertEqual(len(raw), P.SET_BYTES)
        self.assertEqual(raw[:16], b'APS1' + bytes((2, 2, 1)) + bytes(9))
        self.assertEqual(P.read_set(raw), (2, 2, 1, palette, colormap, fog))
        whole = P.set_bytes({'index': 255, 'kind': 'whole'}, palette, colormap, fog)
        self.assertEqual(P.read_set(whole)[:3], (255, 1, 0))
        for at, value in ((0, ord('B')), (4, 0), (5, 3), (5, 0), (6, 2), (6, 0x81), (7, 1), (15, 1)):
            bad = bytearray(raw)
            bad[at] = value
            self.assertRaises(ValueError, P.read_set, bytes(bad))
        self.assertRaises(ValueError, P.read_set, raw[:-1])
        self.assertRaises(ValueError, P.read_set, raw + b'\0')
        self.assertRaises(ValueError, P.set_bytes, entry, palette[:-3], colormap, fog)
        self.assertRaises(ValueError, P.set_bytes, entry, palette, colormap, fog + b'\0')

    def test_the_worldspawn_key_beside_the_store(self):
        rows = [[('classname', 'worldspawn'), ('message', 'Solstheim'), ('_chim_world', 'chimsol'),
                 ('_chim_frame', '-20 20')], [('classname', 'info_player_start'), ('_chim_world', 'chimsol')]]
        lump = entity_lump(rows)
        marked, changed = P.mark_entities(lump, 1)
        self.assertTrue(changed)
        self.assertEqual(len(marked) - len(lump), 20)
        self.assertIn(b'"_chim_world" "chimsol"\n"_chim_palette" "1"\n"_chim_frame" "-20 20"', marked)
        self.assertEqual(marked.count(b'_chim_palette'), 1)       # the worldspawn only
        self.assertEqual(marked.replace(b'\n"_chim_palette" "1"', b''), lump)
        self.assertEqual(P.mark_entities(marked, 1), (marked, False))
        with self.assertRaises(ValueError) as caught:
            P.mark_entities(marked, 2)
        self.assertIn('already names palette set 1', str(caught.exception))
        with self.assertRaises(ValueError):
            P.mark_entities(entity_lump([[('classname', 'worldspawn'), ('_chim_frame', '0 0')]]), 1)
        self.assertEqual(P.mark_entities(entity_lump(rows), 12)[0].count(b'"_chim_palette" "12"'), 1)


class PaletteSetImageTests(unittest.TestCase):
    def image(self, tmp, rooms=(('rifa4ef181ed', (47, 1, 2), 255, 0, 2), ('plainroom', (9, 9, 9), 40, 0, 0)),
              palette=None):
        id1 = Path(tmp) / 'id1'
        (id1 / 'gfx').mkdir(parents=True)
        (id1 / 'maps').mkdir()
        (id1 / 'world').mkdir()
        (id1 / 'gfx' / 'palette.lmp').write_bytes(palette or shared_palette())
        (id1 / 'gfx' / 'colormap.lmp').write_bytes(bytes((i * 5) % 256 for i in range(P.COLORMAP_BYTES)))
        (id1 / 'gfx' / 'fog.lmp').write_bytes(bytes((i * 3) % 256 for i in range(P.FOG_BYTES)))
        if rooms is not None:
            (id1 / 'world' / 'interior-fog.awf').write_bytes(awf2(list(rooms)))
        for name, store, cell in (('sol0000', 'chimsol', '-20 20'), ('sol0001', 'chimsol', '-21 20'),
                                  ('sea0000', 'chimsea', '-40 30'), ('mh0000', 'chimmh', '0 -9')):
            (id1 / store).mkdir(exist_ok=True)
            (id1 / 'maps' / (name + '.chim')).write_bytes(frame_map([
                [('classname', 'worldspawn'), ('message', 'x'), ('_chim_world', store), ('_chim_frame', cell)],
                [('classname', 'info_player_start'), ('origin', '0 0 0')]]))
        (id1 / 'maps' / 'vf0001.chim').write_bytes(frame_map([[('classname', 'worldspawn'), ('_chim_frame', '1 1')]]))
        (id1 / 'maps' / 'rifa4ef181ed.chim').write_bytes(frame_map([
            [('classname', 'worldspawn'), ('_chim_world', 'chimsol'), ('_chim_room', 'rifa4ef181ed')]]))
        return id1

    def test_the_image_step_marks_the_stores_and_writes_the_sets(self):
        with tempfile.TemporaryDirectory() as tmp:
            id1 = self.image(tmp)
            before = {p.name: p.read_bytes() for p in (id1 / 'maps').iterdir()}
            records = [{'map': 'maps/sol0000.chim', 'bytes': 1, 'sha256': 'x'}, {'file': 'sea0000.chim', 'bytes': 1},
                       {'map': 'maps/mh0000.chim', 'bytes': 1, 'sha256': 'x'}]
            receipt = P.install(id1, records=records)
            after = {p.name: p.read_bytes() for p in (id1 / 'maps').iterdir()}
            for name, index in (('sol0000.chim', '1'), ('sol0001.chim', '1'), ('sea0000.chim', '1')):
                self.assertEqual(worldspawn(after[name]).get('_chim_palette'), index)
                self.assertEqual(F.read_brush_image(after[name])[1:], F.read_brush_image(before[name])[1:])
                self.assertEqual(len(F.read_brush_image(after[name])[0]) - len(F.read_brush_image(before[name])[0]), 20)
            # another store, a frame map of the base world and a room map keep every byte
            for name in ('mh0000.chim', 'vf0001.chim', 'rifa4ef181ed.chim'):
                self.assertEqual(after[name], before[name])
            shared = [(id1 / rel).read_bytes() for rel in P.SHARED]
            for index, kind, flags in ((1, 1, 0), (2, 2, 1)):
                found = P.read_set((id1 / P.set_file(index)).read_bytes())
                self.assertEqual(found[:3], (index, kind, flags))
                # the set's tables are the image's shared ones, byte for byte: nothing looks different yet
                self.assertEqual(list(found[3:]), shared)
            self.assertEqual(sorted(p.name for p in (id1 / 'gfx').glob('palset*')), ['palset001.aps', 'palset002.aps'])
            sol, chamber = receipt['sets']
            self.assertEqual(sol['stores'], {'chimsol': 2, 'chimsea': 1})
            self.assertEqual((sol['frame_maps_marked'], sol['rooms'], sol['ramps']), (3, [], {ICE: 'carried'}))
            self.assertEqual((chamber['rooms'], chamber['flags'], chamber['ramps']), (['rifa4ef181ed'], 1, {RED: 'carried'}))
            self.assertEqual(chamber['sha256'], hashlib.sha256((id1 / P.set_file(2)).read_bytes()).hexdigest())
            self.assertEqual(receipt['not_in_image'], [])
            # the stores' records follow the rewritten maps; another store's record is left
            self.assertEqual(receipt['records_updated'], 2)
            self.assertEqual(records[0], {'map': 'maps/sol0000.chim', 'bytes': len(after['sol0000.chim']),
                                          'sha256': hashlib.sha256(after['sol0000.chim']).hexdigest()})
            self.assertEqual(records[1], {'file': 'sea0000.chim', 'bytes': len(after['sea0000.chim'])})
            self.assertEqual(records[2], {'map': 'maps/mh0000.chim', 'bytes': 1, 'sha256': 'x'})
            self.assertIn('[palette-sets] set 1 Solstheim: whole, flags 0, gfx/palset001.aps (21264 bytes)',
                          P.text(receipt))
            # a second run changes nothing
            again = P.install(id1)
            self.assertEqual({p.name: p.read_bytes() for p in (id1 / 'maps').iterdir()}, after)
            self.assertEqual([s['frame_maps_marked'] for s in again['sets']], [0, 0])
            self.assertEqual([s['sha256'] for s in again['sets']], [s['sha256'] for s in receipt['sets']])

    def test_no_area_no_set_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            id1 = self.image(tmp, rooms=None)
            for name in ('sol0000', 'sol0001', 'sea0000'):
                (id1 / 'maps' / (name + '.chim')).rename(id1 / (name + '.away'))
            for store in ('chimsol', 'chimsea'):
                (id1 / store).rename(id1 / (store + '.away'))
            receipt = P.install(id1)
            self.assertEqual((receipt['sets'], receipt['not_in_image']), ([], [1, 2]))
            self.assertEqual(list((id1 / 'gfx').glob('palset*')), [])

    def test_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            # a set's palette that lacks an entry of its ramp: the set would not carry it
            palette = bytearray(shared_palette())
            index = P.ramp_entries(ICE)[3][0]
            palette[index * 3] ^= 1
            id1 = self.image(tmp, palette=bytes(palette))
            with self.assertRaises(ValueError) as caught:
                P.install(id1)
            self.assertIn('its palette lacks 1 entries of config/scene-palette-ramp.json', str(caught.exception))
        for rows, words in (([('lostroom', (0, 0, 0), 0, 0, 9)], 'asks for palette set 9'),
                            ([('solroom', (0, 0, 0), 0, 0, 1)], 'asks for palette set 1')):
            with tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(ValueError) as caught:
                    P.install(self.image(tmp, rooms=rows))
                self.assertIn(words, str(caught.exception))
        with tempfile.TemporaryDirectory() as tmp:
            id1 = self.image(tmp)
            (id1 / 'maps' / 'sea0000.chim').rename(id1 / 'sea0000.away')
            with self.assertRaises(ValueError) as caught:
                P.install(id1)
            self.assertIn('the store chimsea is in the image but no frame map of it was marked', str(caught.exception))
        with tempfile.TemporaryDirectory() as tmp:
            id1 = self.image(tmp)
            (id1 / 'gfx' / 'fog.lmp').write_bytes(bytes(100))
            with self.assertRaises(ValueError) as caught:
                P.install(id1)
            self.assertIn('gfx/fog.lmp is missing or short', str(caught.exception))

    def test_the_image_step_calls_it_after_the_stores(self):
        build = (ROOT / 'tools' / 'build_aga.py').read_text(encoding='utf-8')
        install = build.index('palette_sets = install_palette_sets(')
        self.assertLess(build.index('sol = install_chim_sol('), install)
        self.assertLess(build.index('layer_stores = install_layer_stores('), install)
        # the stores' records are written after the maps were marked, so their sizes and hashes are the files'
        self.assertLess(install, build.index("(out/'chim-sol-image.json').write_text("))
        self.assertLess(install, build.index("(out/'chim-layer-stores.json').write_text("))
        self.assertLess(install, build.index('write_door_check(args, boot/\'id1\', out)'))
        self.assertTrue(re.search(r"\(out/'palette-sets\.json'\)\.write_text", build))


class PaletteSetEarlyCheckTests(unittest.TestCase):
    """What the image step would refuse on the checkout alone is tried in the build's first minute."""

    def test_registered_and_named_in_the_last_parts_table(self):
        import build_preflight
        import finalize_checks
        self.assertIn(('palette-sets', 'inputs', 'palette_sets:early'), build_preflight.EARLY_CHECKS)
        self.assertEqual(finalize_checks.CHECKS['install_palette_sets']['early'], 'palette-sets')
        self.assertIn('palette_sets_text', finalize_checks.WORK)

    def test_this_checkout_passes_without_game_data(self):
        self.assertEqual(P.early(None), [])

    def test_problems(self):
        good = {'index': 3, 'name': 'Test', 'kind': 'whole', 'stores': ['chimsol'], 'palette': 'shared',
                'ramps': ['config/scene-palette-ramp.json']}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'palette-sets.json'

            def problems(sets):
                path.write_text(json.dumps({'format': 1, 'sets': sets}), encoding='utf-8')
                return P.early(None, config=path)

            self.assertEqual(problems([good]), [])
            self.assertEqual(problems([dict(good, stores=['chim'])]), [])
            found = problems([dict(good, stores=['chimxyz'])])
            self.assertEqual(len(found), 1)
            self.assertIn('chimxyz is no store the image installs', found[0])
            found = problems([dict(good, ramps=['config/no-such-ramp.json'])])
            self.assertEqual(len(found), 1)
            self.assertIn('the ramp config/no-such-ramp.json cannot be read', found[0])
            found = problems([dict(good, index=0)])
            self.assertEqual(len(found), 1)
            self.assertIn('index is not 1..255', found[0])


if __name__ == '__main__':
    unittest.main()
