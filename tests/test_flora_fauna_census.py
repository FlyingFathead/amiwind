# SPDX-License-Identifier: GPL-3.0-only
"""The flora and fauna census (tools/flora_fauna_census.py, FLORA-FAUNA-PARITY-SWEEP-76): every plant and creature the
game masters place, per land and region, against what a build carries, judged on synthetic masters and judged
references: what counts as flora and fauna, the land and region of a reference, the states (placed, run time, deferred,
left out, partly missing, missing), the share of a levelled list's roll the build loses (an entry naming an actor the
build's actor table has no spawnable base for, the table written by the builder's own writer), the deferred points
stated per list, the gap groups of the config and the verdict that refuses an unexplained gap, the builder's step and
its exit code (tools/build.py, tools/aw_service.py), and the frame-by-frame piece reader of tools/room_item_census.py
against the whole-world reader it replaces. Synthetic data only."""
import json
import re
import struct
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(p) for p in (ROOT / 'src', ROOT / 'tools', ROOT / 'tests') if str(p) not in sys.path]

import flora_fauna_census as ffc  # noqa: E402
from chim.actors import fnv  # noqa: E402
from test_chim_levelled import crea, levc  # noqa: E402
from test_entity_tracker import record, sub, z  # noqa: E402


def npc(ident):
    return record('NPC_', sub('NAME', z(ident)), sub('MODL', z('b\\b_n_dark elf_m_skins.nif')))


def regn(ident, name):
    return record('REGN', sub('NAME', z(ident)), sub('FNAM', z(name)))


def exterior(x, y, region):
    return record('CELL', sub('NAME', z('')), sub('DATA', struct.pack('<Iii', 0, x, y)), sub('RGNN', z(region)))


def room(name):
    return record('CELL', sub('NAME', z(name)), sub('DATA', struct.pack('<Iii', 1, 0, 0)))


def cont(ident, organic):
    return record('CONT', sub('NAME', z(ident)), sub('MODL', z('o\\x.nif')),
                  sub('FLAG', struct.pack('<I', 0x1 if organic else 0x8)))


MORROWIND = b''.join([
    regn('ascadian isles region', 'Ascadian Isles Region'), exterior(0, 0, 'ascadian isles region'),
    room('Seyda Neen, Census Office'), cont('flora_comberry_01', True), cont('barrel_01', False),
    crea('crab', 'r\\mudcrab.nif', 'Mudcrab'), npc('bandit'),
    levc('l_mix', 1, 0, [('crab', 1), ('bandit', 1)]),
])
BLOODMOON = b''.join([
    regn('isinfier plains', 'Isinfier Plains'), exterior(-20, 20, 'isinfier plains'), room('Bjorn'),
    crea('bm_wolf_grey', 'r\\wolf.nif', 'Grey Wolf'), npc('bm_berserker_m1'),
    levc('bm_people', 1, 0, [('bm_berserker_m1', 1)]),                 # names only a person
    levc('bm_wolves_20', 1, 0, [('bm_wolf_grey', 20)]),               # gives from level 20 only, as in the original
    levc('bm_mixed', 1, 50, [('bm_wolf_grey', 1), ('bm_berserker_m1', 1)]),
])
MASTERS = ('Morrowind.esm', 'Bloodmoon.esm')
SPAWNABLE = {fnv('crab'), fnv('bm_wolf_grey')}                          # the people have no base in the build


def facts():
    return ffc.source_facts([('Morrowind.esm', MORROWIND), ('Bloodmoon.esm', BLOODMOON)])


def layers(cells=None, deferred=None, left_out=None):
    return {'cells': cells or {}, 'deferred': deferred or {}, 'left_out': left_out or {}, 'placed': {}, 'read': True}


def ref(number, ident, kind='creature', routes=(), master='bloodmoon.esm', grid=(-20, 20), interior=False, cell='',
        reason='', tag=None, model='', presented=False):
    return {'reference': number, 'master': master, 'id': ident, 'tag': tag or {'creature': 'CREA',
                                                                               'levelled creature': 'LEVC'}.get(kind),
            'kind': kind, 'model': model, 'cell': cell, 'grid': list(grid) if grid else None, 'interior': interior,
            'presented': presented, 'position': [0.0, 0.0, 0.0], 'routes': list(routes), 'state': 'in build',
            'reason': reason}


class SourceFactsTests(unittest.TestCase):
    def test_regions_rooms_organic_actors_and_lists(self):
        f = facts()
        self.assertEqual(f['regions']['isinfier plains'], ('Isinfier Plains', 'bloodmoon.esm'))
        self.assertEqual(f['cells'][(-20, 20)], 'isinfier plains')
        self.assertEqual(f['rooms']['bjorn'], 'bloodmoon.esm')
        self.assertEqual(f['organic'], {'flora_comberry_01'})
        self.assertEqual((f['actors']['bandit'], f['actors']['crab']), ('NPC_', 'CREA'))
        self.assertEqual(f['lists']['bm_mixed'], (1, 50, [('bm_wolf_grey', 1), ('bm_berserker_m1', 1)]))


class ClassTests(unittest.TestCase):
    def test_what_counts(self):
        organic = {'flora_comberry_01'}
        cases = [({'kind': 'creature'}, ffc.FAUNA), ({'kind': 'levelled creature'}, ffc.FAUNA),
                 ({'kind': 'static', 'model': 'f\\Flora_tree_ai_01.nif'}, ffc.FLORA),
                 ({'kind': 'static', 'model': 'x\\terrain_bc_scum_01.nif'}, ffc.FLORA),
                 ({'kind': 'harvest plant', 'model': 'o\\x.nif'}, ffc.FLORA),
                 ({'kind': 'container', 'tag': 'CONT', 'id': 'Flora_Comberry_01', 'model': 'o\\x.nif'}, ffc.FLORA),
                 ({'kind': 'container', 'tag': 'CONT', 'id': 'barrel_01', 'model': 'o\\x.nif'}, None),
                 ({'kind': 'flora', 'model': 'marker_flora_01.nif'}, None),            # an editor marker draws nothing
                 ({'kind': 'static', 'model': 'x\\ex_rock_01.nif'}, None)]
        for p, want in cases:
            self.assertEqual(ffc.class_of(p, organic), want, p)


class PlaceTests(unittest.TestCase):
    def test_land_by_the_master_that_first_defines_the_region_or_room(self):
        f, lay = facts(), layers(cells={(-20, 20): 'chimsol'})
        self.assertEqual(ffc.place_of(ref(1, 'crab', master='morrowind.esm', grid=(0, 0)), f, lay),
                         ('Vvardenfell', 'Ascadian Isles Region', None))
        self.assertEqual(ffc.place_of(ref(2, 'bm_wolf_grey'), f, lay), ('Solstheim', 'Isinfier Plains', 'chimsol'))
        self.assertEqual(ffc.place_of(ref(3, 'x', interior=True, cell='Bjorn', grid=None), f, lay),
                         ('Solstheim interiors', 'interiors', None))
        # a later master's reference in a room the first master defines stays that land's
        self.assertEqual(ffc.place_of(ref(4, 'x', master='tribunal.esm', interior=True, cell='Seyda Neen, Census Office',
                                          grid=None), f, lay), ('Vvardenfell interiors', 'interiors', None))
        self.assertEqual(ffc.place_of(ref(5, 'x', master='tribunal.esm', interior=True, presented=True,
                                          cell='Mournhold, Plaza Brindisi Dorom', grid=(3, 3)), f, lay),
                         ('Mournhold', 'Mournhold districts', None))
        # an open sea cell without a region: the reference's master
        self.assertEqual(ffc.place_of(ref(6, 'x', master='bloodmoon.esm', grid=(9, 9)), f, lay),
                         ('Solstheim', 'no region', None))


class ListLossTests(unittest.TestCase):
    LISTS = {'top': (0, 0, [('wolf', 1), ('bandit', 10)]), 'all': (1, 0, [('wolf', 1), ('bandit', 10)]),
             'half': (1, 50, [('wolf', 1), ('bandit', 1)]), 'outer': (1, 0, [('half', 1), ('wolf', 1)]),
             'people': (1, 0, [('bandit', 1)]), 'late': (1, 0, [('wolf', 20)]), 'self': (1, 0, [('self', 1)]),
             'unknown': (1, 0, [('wolf', 1), ('ghost', 1)])}
    ACTORS = {'wolf': 'CREA', 'bandit': 'NPC_'}

    def loss(self, spawnable=frozenset({fnv('wolf')})):
        return ffc.ListLoss(self.LISTS, self.ACTORS, None if spawnable is None else set(spawnable))

    def test_the_share_follows_the_engines_roll(self):
        loss = self.loss()
        self.assertEqual(loss.share('top', 1), 0.0)
        self.assertEqual(loss.share('top', 10), 1.0)                     # only the highest level's entries
        self.assertEqual(loss.share('all', 10), 0.5)                     # every entry at or below the level
        self.assertEqual(loss.share('half', 1), 0.25)                    # chance none first
        self.assertEqual(loss.gives_some('half', 1), 0.5)
        self.assertEqual(loss.share('outer', 1), 0.125)                  # a list inside a list
        self.assertEqual(loss.share('unknown', 1), 0.0)                  # an id that names no record: nothing lost
        self.assertEqual(loss.gives_some('unknown', 1), 0.5)
        self.assertEqual(loss.share('self', 1), 0.0)                     # a list naming itself ends (MAX_DEPTH)
        self.assertEqual(loss.levels('self'), {1})

    def test_whole_partly_and_the_first_level(self):
        loss = self.loss()
        people = loss('people')
        self.assertTrue(people['whole'])
        self.assertEqual(people['entries'], {'bandit': 'NPC_'})
        self.assertEqual((loss.first_level('people'), loss.first_level('people', build=False)), (None, 1))
        top = loss('top')
        self.assertFalse(top['whole'])
        self.assertEqual((top['worst'], top['level']), (1.0, 10))
        self.assertEqual(loss.first_level('top'), 1)
        self.assertIsNone(loss('late'))
        self.assertEqual((loss.first_level('late'), loss.first_level('late', build=False)), (20, 20))
        self.assertIsNone(loss('self'))
        self.assertIsNone(self.loss(spawnable=None)('people'))           # no table read: every entry counted given

    def test_the_builders_own_table_says_what_spawns(self):
        from chim import actors as A
        from test_chim_levelled import LIBRARY, MASTER
        data, _ = A.build_table(A.exterior_actors(MASTER), {}, A.levelled_lists(MASTER), A.creature_ids(MASTER),
                                LIBRARY)
        with tempfile.TemporaryDirectory(prefix='amiwind-ffc-table-') as tmp:
            self.assertIsNone(ffc.spawnable_hashes(tmp))
            path = Path(tmp) / ffc.ACTOR_TABLE
            path.parent.mkdir(parents=True)
            path.write_bytes(data)
            spawnable = ffc.spawnable_hashes(tmp)
        self.assertIn(fnv('crab'), spawnable)
        self.assertIn(fnv('rat'), spawnable)
        self.assertNotIn(fnv('racer'), spawnable)                        # a creature without a library text
        self.assertNotIn(fnv('villager'), spawnable)                     # a person without a base text
        f = ffc.source_facts([('Morrowind.esm', MASTER)])
        loss = ffc.ListLoss(f['lists'], f['actors'], spawnable)
        all_lev = loss('all_lev')
        self.assertAlmostEqual(all_lev['worst'], round(1 / 3, 4))
        self.assertEqual((all_lev['level'], all_lev['whole'], all_lev['entries']), (5, False, {'racer': 'CREA'}))
        late = loss('late')
        self.assertTrue(late['whole'])
        self.assertEqual((loss.first_level('late'), loss.first_level('late', build=False)), (None, 4))


class JudgeTests(unittest.TestCase):
    def setUp(self):
        f = facts()
        self.loss = ffc.ListLoss(f['lists'], f['actors'], SPAWNABLE)

    def judge(self, p, store=None, lay=None):
        return ffc.judge_one(p, ffc.class_of(p, {'flora_comberry_01'}), store, lay or layers(), self.loss)

    def test_plants(self):
        plant = dict(ref(1, 'flora_tree', kind='flora', model='f\\flora_tree_01.nif'))
        self.assertEqual(self.judge(dict(plant, routes=['CHIM piece'])), (ffc.PLACED, ''))
        self.assertEqual(self.judge(dict(plant, reason='its master is not read')),
                         (ffc.LEFT_OUT, 'its master is not read'))
        self.assertEqual(self.judge(plant), (ffc.MISSING, 'no route of the build carries it'))

    def test_creatures_and_levelled_points(self):
        self.assertEqual(self.judge(ref(1, 'bm_wolf_grey', routes=['map entity'])), (ffc.PLACED, ''))
        point = ref(2, 'bm_mixed', kind='levelled creature', routes=['room placement'], interior=True, cell='Bjorn')
        state, reason = self.judge(point)
        self.assertEqual(state, ffc.PARTLY)
        self.assertIn('1 NPC', reason)
        state, reason = self.judge(dict(point, id='bm_people'))
        self.assertEqual(state, ffc.MISSING)
        self.assertRegex(reason, r"^its levelled list gives 1 NPC the build's actor table has no base for "
                                 r"\(bm_berserker_m1\): all it gives")
        self.assertEqual(self.judge(dict(point, id='bm_wolves_20')), (ffc.RUN_TIME, ''))
        table = ref(3, 'bm_wolves_20', kind='levelled creature', routes=[ffc.TABLE])
        self.assertEqual(self.judge(table), (ffc.RUN_TIME, ''))            # no land store: the island table rolls it
        state, reason = self.judge(table, store='chimsol')
        self.assertEqual(state, ffc.DEFERRED)
        self.assertIn('carried by the actor table only', reason)

    def test_the_images_record_and_the_deferred_points_per_list(self):
        lay = layers(deferred={3: ('chimsol', 'no frame map row'), 4: ('chimsol', 'no frame map row'),
                               5: ('chimsol', 'no frame map row')},
                     left_out={6: ('chimsol', 'over budget')})
        rolled = ref(3, 'bm_wolves_20', kind='levelled creature', routes=[ffc.TABLE])
        self.assertEqual(self.judge(rolled, 'chimsol', lay),
                         (ffc.DEFERRED, 'the frame maps of chimsol defer it; the actor table rolls its list '
                                        'bm_wolves_20 at run time from player level 20'))
        state, reason = self.judge(dict(rolled, reference=4, id='bm_people'), 'chimsol', lay)
        self.assertEqual(state, ffc.DEFERRED)
        self.assertIn('its list bm_people gives nothing in this build', reason)
        self.assertIn('(bm_berserker_m1)', reason)
        state, reason = self.judge(dict(rolled, reference=5, id='bm_mixed'), 'chimsol', lay)
        self.assertIn('from player level 1; 25 % of its roll gives nothing', reason)
        self.assertEqual(self.judge(ref(6, 'bm_wolf_grey', routes=['map entity']), 'chimsol', lay),
                         (ffc.LEFT_OUT, "the image's record leaves it out (chimsol): over budget"))

    def test_the_plant_count_disagreeing_is_a_gap(self):
        f = facts()
        plant = dict(ref(7, 'flora_tree', kind='flora', model='f\\flora_tree_01.nif', master='morrowind.esm',
                         grid=(0, 0)), routes=['CHIM piece'])
        rows = ffc.judge([plant], f, layers(), plants={7: []}, spawnable=SPAWNABLE)
        self.assertEqual(rows[0]['state'], ffc.MISSING)
        self.assertTrue(rows[0]['disagrees'])
        rows = ffc.judge([plant], f, layers(), plants={7: ['chim static']}, spawnable=SPAWNABLE)
        self.assertEqual(rows[0]['state'], ffc.PLACED)


GROUPS = {'gaps': [
    {'name': 'people', 'register': 'SOME-ENTRY-76', 'reason': 'lists that name people', 'class': 'fauna',
     'state': 'missing', 'match': '^its levelled list gives', 'most': 1},
    {'name': 'island', 'register': 'OTHER-ENTRY-76', 'reason': 'the island store', 'class': 'fauna',
     'state': 'deferred', 'lands': ['Solstheim'], 'most': 5}]}


class VerdictTests(unittest.TestCase):
    def rows(self, *refs):
        return ffc.judge(list(refs), facts(), layers(cells={(-20, 20): 'chimsol'}), spawnable=SPAWNABLE)

    def test_a_gap_without_a_group_is_refused_and_a_group_covers_up_to_its_most(self):
        people = ref(1, 'bm_people', kind='levelled creature', routes=['room placement'], interior=True, cell='Bjorn')
        island = ref(2, 'bm_wolves_20', kind='levelled creature', routes=[ffc.TABLE])
        rows = self.rows(people, island, ref(3, 'bm_wolf_grey', routes=['map entity']))
        self.assertEqual([r['state'] for r in rows], [ffc.MISSING, ffc.DEFERRED, ffc.PLACED])
        bare = ffc.tally(rows)
        self.assertEqual(len(ffc.verdict(bare)), 2)
        self.assertTrue(all('no gap group' in p for p in ffc.verdict(bare)))
        held = ffc.tally(rows, GROUPS)
        self.assertEqual(ffc.verdict(held), [])
        self.assertEqual(held['groups']['people'], {'count': 1, 'most': 1, 'register': 'SOME-ENTRY-76'})
        self.assertEqual(held['totals']['fauna'], {'all': 3, ffc.MISSING: 1, ffc.DEFERRED: 1, ffc.PLACED: 1})
        two = ffc.tally(self.rows(people, dict(people, reference=4)), GROUPS)
        self.assertEqual(len(ffc.verdict(two)), 1)
        self.assertIn('past its most 1 (SOME-ENTRY-76)', ffc.verdict(two)[0])
        page = ffc.markdown(held)
        self.assertIn('Isinfier Plains', page)
        self.assertIn('Deferred levelled points, by list', page)
        self.assertEqual(held['deferred_lists']['bm_wolves_20']['from_level'], 20)

    def test_a_missing_plant_without_a_group_is_refused(self):
        plant = ref(5, 'flora_tree', kind='flora', model='f\\flora_tree_01.nif', master='morrowind.esm', grid=(0, 0))
        problems = ffc.verdict(ffc.tally(self.rows(plant), GROUPS))
        self.assertEqual(len(problems), 1)
        self.assertIn('flora references missing', problems[0])


class ConfigTests(unittest.TestCase):
    def write(self, tmp, groups):
        path = Path(tmp) / 'c.json'
        path.write_text(json.dumps({'gaps': groups}), encoding='utf-8')
        return path

    def test_every_group_states_its_reason_register_and_most(self):
        good = dict(GROUPS['gaps'][0])
        with tempfile.TemporaryDirectory(prefix='amiwind-ffc-config-') as tmp:
            self.assertEqual(ffc.load_config(self.write(tmp, [good]))['gaps'][0]['name'], 'people')
            bad = [dict(good, reason=''), dict(good, register=''), dict(good, register='not an id'),
                   dict(good, most=None), dict(good, most=-1), dict(good, most=1.5), dict(good, state=ffc.PLACED),
                   dict(good, state=ffc.RUN_TIME), dict(good, **{'class': 'rocks'}), dict(good, match='(')]
            for group in bad:
                with self.assertRaises((ValueError, re.error), msg=group):
                    ffc.load_config(self.write(tmp, [group]))
            with self.assertRaises(ValueError):
                ffc.load_config(self.write(tmp, [good, dict(good)]))      # two groups of one name

    def test_the_shipped_groups_match_the_reasons_the_census_writes(self):
        config = ffc.load_config()
        for g in config['gaps']:
            self.assertRegex(g['register'], ffc.REGISTER_ID)
            self.assertGreater(len(g['reason']), 40, g['name'])
        f = facts()
        loss = ffc.ListLoss(f['lists'], f['actors'], SPAWNABLE)
        nothing = {'class': ffc.FAUNA, 'state': ffc.DEFERRED, 'land': 'Solstheim',
                   'reason': ffc.deferred_text('bm_people', 'chimsol', loss), 'id': 'bm_people'}
        rolled = dict(nothing, reason=ffc.deferred_text('bm_wolves_20', 'chimsol', loss), id='bm_wolves_20')
        room_point = {'class': ffc.FAUNA, 'state': ffc.MISSING, 'land': 'Solstheim interiors', 'id': 'bm_people',
                      'reason': ffc.lost_text(loss('bm_people'))}
        self.assertEqual(ffc.group_of(nothing, config)['register'], 'LEVELLED-LISTS-NPC-ENTRIES-GIVE-NOTHING-76')
        self.assertEqual(ffc.group_of(rolled, config)['register'], 'SOL-ACTORS-860-DEFERRED-76')
        self.assertEqual(ffc.group_of(room_point, config)['register'], 'LEVELLED-LISTS-NPC-ENTRIES-GIVE-NOTHING-76')
        self.assertIsNone(ffc.group_of(dict(rolled, land='Vvardenfell'), config))
        self.assertIsNone(ffc.group_of(dict(rolled, reason="the image's record defers it (chimsol): x"), config))


class BuildStepTests(unittest.TestCase):
    def test_the_step_writes_the_record_and_says_the_verdict(self):
        f = facts()
        refs = [ref(1, 'bm_wolf_grey'), ref(2, 'bm_wolf_grey', routes=['map entity'])]       # 1: no route carries it
        lost = {'name': 'lost', 'register': 'SOME-ENTRY-76', 'reason': 'a creature no route carries, in this test',
                'class': 'fauna', 'state': 'missing', 'most': 1}
        log = []
        with tempfile.TemporaryDirectory(prefix='amiwind-ffc-step-') as tmp:
            config = Path(tmp) / 'c.json'
            config.write_text(json.dumps({'gaps': [lost]}), encoding='utf-8')
            problems = ffc.build_step(tmp, None, refs, log.append, config, source=(MASTERS, f))
            self.assertEqual(problems, [])
            record = json.loads((Path(tmp) / ffc.FILE_NAME).read_text(encoding='utf-8'))
            self.assertEqual(record['schema'], ffc.SCHEMA)
            self.assertTrue((Path(tmp) / ffc.MD_NAME).is_file())
            self.assertEqual(len(json.loads((Path(tmp) / ffc.FULL_NAME).read_text(encoding='utf-8'))['rows']), 2)
            self.assertTrue(any(line.endswith(ffc.FILE_NAME + ')') and 'holds' in line for line in log), log)
            config.write_text(json.dumps({'gaps': []}), encoding='utf-8')
            self.assertEqual(len(ffc.build_step(tmp, None, refs, log.append, config, source=(MASTERS, f))), 1)

    def test_a_census_it_cannot_make_says_so(self):
        log = []
        self.assertIsNone(ffc.build_step('/nonexistent', None, [], log.append))
        self.assertIn('NOT MADE', log[-1])
        self.assertIsNone(ffc.build_step('/nonexistent', None, [{'no': 'reference'}], log.append,
                                         source=(MASTERS, facts())))
        self.assertIn('NOT MADE', log[-1])


class BuilderTests(unittest.TestCase):
    SOURCE = (ROOT / 'tools/build.py').read_text(encoding='utf-8')

    def test_the_census_follows_the_parity_report_and_fails_the_result(self):
        s = self.SOURCE
        exits = dict(re.findall(r'^([A-Z_]+_EXIT) = (\d+)', s, re.M))
        self.assertEqual(exits['FLORA_FAUNA_GUARD_EXIT'], '7')
        self.assertEqual(len(set(exits.values())), len(exits), exits)
        order = [s.index(text) for text in ('        world_parity_step(args, run, parity_refs)\n',
                                              '        fauna_verdict = flora_fauna_count_step(args, run, parity_refs)\n',
                                              '        model_census_step(args, run)\n')]
        self.assertEqual(order, sorted(order))
        self.assertIn("FLORA_FAUNA_GUARD_EXIT if fauna_verdict == 'failed'", s)
        self.assertIn('return code or FLORA_FAUNA_GUARD_EXIT', s)
        service = (ROOT / 'tools/aw_service.py').read_text(encoding='utf-8')
        self.assertIn('FLORA_FAUNA_GUARD_EXIT = %s' % exits['FLORA_FAUNA_GUARD_EXIT'], service)

    def test_the_step_fails_unless_the_census_holds(self):
        import build
        args = types.SimpleNamespace(stage='aga', dry_run=False, data_files='/data', miniwind=False)
        for got, want in ((None, 'failed'), ([], 'passed'), (['a gap'], 'failed')):
            with mock.patch.object(ffc, 'build_step', return_value=got):
                self.assertEqual(build.flora_fauna_count_step(args, Path('/run'), []), want)
        with mock.patch.object(ffc, 'build_step', side_effect=AssertionError('not called')):
            self.assertIsNone(build.flora_fauna_count_step(types.SimpleNamespace(**dict(vars(args), miniwind=True)),
                                                           Path('/run'), []))
            self.assertIsNone(build.flora_fauna_count_step(types.SimpleNamespace(**dict(vars(args), dry_run=True)),
                                                           Path('/run'), []))


class PieceReaderTests(unittest.TestCase):
    def test_frame_by_frame_gives_the_whole_world_readers_ids(self):
        import room_item_census as ric
        from chim.validate import Failures, load_world
        from chim_fixture import REGION_PLACEMENTS, write_region_world
        with tempfile.TemporaryDirectory(prefix='amiwind-ffc-pieces-') as tmp:
            write_region_world(tmp, [(0, 0), (1, 0), (0, 1)])
            # the region fixture shares terrain records across frames, which the world's structure check names; the
            # placements are what both readers read
            whole = ric.world_pieces({'frames': load_world(tmp, Failures(), jobs=1)[5]})
            self.assertEqual(len(whole), 3 * len(REGION_PLACEMENTS))
            self.assertEqual(ric.load_pieces([tmp], jobs=1), whole)
            self.assertEqual(ric.load_pieces([tmp], jobs=2), whole)
            frame = sorted((Path(tmp) / 'chim').rglob('frame.ccf'))[0]
            frame.rename(frame.with_name('frame.ccf.moved'))
            with self.assertRaisesRegex(ValueError, 'lacks'):
                ric.load_pieces([tmp], jobs=1)


if __name__ == '__main__':
    unittest.main()
