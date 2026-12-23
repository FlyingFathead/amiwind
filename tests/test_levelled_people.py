# SPDX-License-Identifier: GPL-3.0-only
"""Levelled creature lists that name people, and the run-time path of the levelled points the frames defer to the
actor table (v0.0.76, SOL-ACTORS-860-DEFERRED-76: tools/chim/actors.py build_table PEOPLE, tools/actor_library.py plan,
tools/chim/levelled_paths.py, tools/actor_spec_check.py store_cells, tools/expansion_actor_check.py exterior_placed,
tools/actor_early_checks.py entries_without_model).

A build's log read "202 actors placed in 43 frame maps, 860 deferred" for Solstheim's store of frames. The 860 are the
levelled creature points its frames defer to the actor table, which the engine rolls at the player's level when their
cell loads. The table wrote every list entry naming a person (Bloodmoon's reavers, smugglers, berserkers, fryse hags and
wilderness werewolves; Tribunal's assassins; the vampires' cattle) as "gives nothing", while the original places
whatever record a roll gives (OpenMW 0.51 mwmechanics/levelledlist.cpp getLevelledItem returns any record that is not a
list; mwclass/creaturelevlist.cpp places it). No check said so: the image step's actor spec check set Solstheim's cells
aside as held by no map, the expansion check counted a deferred point as not placed without stopping, and the early
check read the base game's outdoor lists only.

Checked here, each failing on the code before: a person a list names gets an NPC base with its model and the roll
gives it; only an entry naming no record gives nothing; the actor library bakes the people the lists give (and the
creatures of the lists the engine rolls by id); the levelled path check passes a table and frames that give the
original's rolls and refuses each missing part (the table or the window off, no record, another list, no map, a frame
that cannot hold the window, a list entry that gives nothing or another record or has no model); the spec check counts
the stores' cells; the expansion check counts a point in a store's cell as placed; the early check names a list person
without a model. Synthetic data only.
"""
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'src', ROOT / 'tools', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from test_entity_tracker import base, cell, record, sub, z  # noqa: E402
from test_chim_actor_table import ref  # noqa: E402
from test_chim_levelled import LIBRARY, MASTER, crea, levc  # noqa: E402

CELL = 8192.0
MASTER_PEOPLE = MASTER + b''.join([
    base('NPC_', 'reaver'), base('NPC_', 'smuggler'), base('NPC_', 'dreamer'), base('NPC_', 'hermit'),
    crea('ghoul', 'r\\ghoul.nif', 'Ghoul'),
    levc('reavers', 1, 20, [('reaver', 1)]),                                 # a list of one person, chance none 20
    levc('coast', 1, 0, [('rat', 1), ('smuggler', 1), ('nobody_at_all', 1)]),  # a creature, a person, no record
    levc('sleepers', 1, 0, [('dreamer', 1), ('ghoul', 1)]),                  # only a region's sleep list names it
    record('REGN', sub('NAME', z('Test Region')), sub('BNAM', z('sleepers'))),
    cell('', False, 3, 0, ref(51, 'reavers', (3 * CELL + 100.0, 50.0, 0.0)) +
         ref(52, 'coast', (3 * CELL + 300.0, 70.0, 0.0))),
])


def npc_text(ident):
    return '"classname" "aw_npc"\n"model" "progs/n_%s.mdl"\n' % ident


def creature_text(ident):
    return '"classname" "aw_npc"\n"model" "progs/c_%s.mdl"\n' % ident


# every creature and person of the lists with a model (test_chim_levelled's LIBRARY leaves three without on purpose)
LIBRARY_ALL = dict(LIBRARY, **{i: creature_text(i) for i in ('racer', 'rat_diseased', 'fish', 'ghoul')},
                   **{i: npc_text(i) for i in ('reaver', 'smuggler', 'dreamer')})


class Fixture:
    """A temporary folder with the master file and the table written from it (write_table, as the image step does)."""

    @classmethod
    def setUpClass(cls):
        from chim import actors as A
        cls.A = A
        cls._tmp = tempfile.TemporaryDirectory(prefix='aw-levelled-people-')
        cls.tmp = Path(cls._tmp.name)
        cls.master = cls.tmp / 'Merged.esm'
        cls.master.write_bytes(MASTER_PEOPLE)
        (cls.tmp / 'maps').mkdir()
        cls.tables = A.master_tables(cls.master)
        cls.data, cls.report = cls.table(LIBRARY_ALL)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    @classmethod
    def table(cls, library, name='chim-actors.cca'):
        path = cls.tmp / name
        report = cls.A.write_table(path, cls.master, cls.tmp / 'maps', library=library, tables=cls.tables)
        return path.read_bytes(), report

    @classmethod
    def old_table(cls, library):
        """The table as the builder wrote it before v0.0.76: no NPC bases for list entries (PEOPLE empty)."""
        refs, levelled, creatures, scales, room_roots, placed, script_placed, summoned, named, _people = cls.tables
        return cls.A.build_table(refs, {}, levelled, creatures, library, scales, room_roots, placed, script_placed,
                                 summoned=summoned.values(), named=named)[0]

    def list_of(self, data, lid):
        _h, _c, _r, bases, _t = self.A.read_table(data)
        return next(b['list'] for b in bases if b['kind'] == self.A.KINDS['LEVC'] and b['hash'] == self.A.fnv(lid))

    def set_target(self, data, lid, k, target):
        """DATA with entry K of list LID pointing at TARGET (a damaged table)."""
        v = self.A.HEADER.unpack_from(data)
        at = v[12]
        n = struct.unpack_from('>I', data, at)[0]
        index = self.list_of(data, lid)
        first = self.A.LIST.unpack_from(data, at + 4 + index * self.A.LIST.size)[0]
        where = at + 4 + n * self.A.LIST.size + (first + k) * self.A.ENTRY.size + 2
        out = bytearray(data)
        struct.pack_into('>H', out, where, target)
        return bytes(out)


class TablePeopleTests(Fixture, unittest.TestCase):
    def test_a_list_entry_naming_a_person_gives_that_person(self):
        """The reavers' list gives its reaver at 80 % (chance none 20), as the original's roll does; before, the entry
        was 0xFFFF and the list gave nobody at any level."""
        A = self.A
        _h, _c, _r, bases, _t = A.read_table(self.data)
        lists = A.read_lists(self.data)
        index = self.list_of(self.data, 'reavers')
        (level, target), = lists[index][2]
        self.assertNotEqual(target, 0xFFFF, 'the person entry gives nothing')
        self.assertEqual((bases[target]['kind'], bases[target]['hash'], bases[target]['text']),
                         (A.KINDS['NPC_'], A.fnv('reaver'), npc_text('reaver')))
        for lv in (1, 10, 30):
            self.assertEqual({k: round(p, 9) for k, p in A.levelled_distribution(lists, index, lv).items()},
                             {target: 0.8, A.PICK_NONE: 0.2})

    def test_only_an_entry_naming_no_record_gives_nothing(self):
        A = self.A
        _h, _c, _r, bases, _t = A.read_table(self.data)
        entries = A.read_lists(self.data)[self.list_of(self.data, 'coast')][2]
        kinds = [None if t == 0xFFFF else (bases[t]['kind'], bases[t]['hash']) for _lv, t in entries]
        self.assertEqual(kinds, [(A.KINDS['CREA'], A.fnv('rat')), (A.KINDS['NPC_'], A.fnv('smuggler')), None])
        lev = self.report['levelled']
        self.assertEqual(lev['entries_naming_nothing'], 2)                # 'late' > ghost_that_is_not, 'coast' > nobody
        self.assertEqual((lev['person_bases'], lev['person_bases_with_model']), (3, 3))   # reaver, smuggler, dreamer
        self.assertEqual(lev['creature_bases'], 6)                         # MASTER's five and the sleep list's ghoul

    def test_a_person_without_a_model_is_kept_as_without_a_model(self):
        """A person the library has no model for keeps its base without text (the engine counts the pick "without a
        model"), never 0xFFFF: the shortfall stays visible to the checks."""
        A = self.A
        library = {k: v for k, v in LIBRARY_ALL.items() if k != 'smuggler'}
        data, report = self.table(library, 'no-smuggler.cca')
        _h, _c, _r, bases, _t = A.read_table(data)
        _lv, target = A.read_lists(data)[self.list_of(data, 'coast')][2][1]
        self.assertEqual((bases[target]['kind'], bases[target]['text']), (A.KINDS['NPC_'], ''))
        self.assertEqual(report['levelled']['person_bases_with_model'], 2)

    def test_master_tables_names_the_people(self):
        self.assertEqual(self.tables[9], {'villager', 'reaver', 'smuggler', 'dreamer', 'hermit'})


class PlanPeopleTests(unittest.TestCase):
    def test_the_library_bakes_the_people_and_creatures_the_lists_give(self):
        """The actor library plans a model for every person a used list gives, and for the people and creatures of a
        list only the engine rolls by its id (a region's sleep list); a person no list or reference names gets none."""
        import actor_library as AL
        meshes, _, _, npcs, _, _ = AL.plan(MASTER_PEOPLE)
        self.assertTrue({'reaver', 'smuggler', 'dreamer'} <= set(npcs), npcs)
        self.assertNotIn('hermit', npcs)
        self.assertIn('ghoul', [i for ids in meshes.values() for i in ids])
        self.assertEqual(AL.plan(MASTER)[3], ['villager'])                # a master without such lists: as before


class ListVerdictTests(Fixture, unittest.TestCase):
    def verdict(self, data):
        from chim import levelled_paths as LP
        return LP.list_verdict(self.tables, data)

    def test_a_table_that_gives_what_the_lists_give_passes(self):
        report, lines = self.verdict(self.data)
        self.assertEqual(lines, [])
        self.assertEqual(report['counts']['entries naming a person'], 3)
        self.assertEqual(report['counts']['entries naming a person with a model'], 3)

    def test_the_table_before_fails(self):
        """The table as written before v0.0.76 (every person entry 0xFFFF) is refused, entry by entry."""
        report, lines = self.verdict(self.old_table(LIBRARY_ALL))
        self.assertEqual(report['failures'], {'an entry naming a person that gives nothing': 3})
        self.assertIn('reavers > reaver', lines[0])

    def test_a_person_without_a_model_fails(self):
        data, _ = self.table({k: v for k, v in LIBRARY_ALL.items() if k != 'smuggler'}, 'no-smuggler-2.cca')
        report, lines = self.verdict(data)
        self.assertEqual(report['failures'], {'an entry naming a person without a model in this build': 1})
        self.assertIn('coast > smuggler', lines[0])

    def test_damaged_entries_fail(self):
        A = self.A
        _h, _c, _r, bases, _t = A.read_table(self.data)
        rat = next(i for i, b in enumerate(bases) if b['hash'] == A.fnv('rat') and b['kind'] == A.KINDS['CREA'])
        for k, target, why in ((0, 0xFFFF, 'an entry naming a creature that gives nothing'),
                               (1, rat, 'an entry naming a record that gives another'),
                               (2, rat, 'an entry naming no record that gives something')):
            with self.subTest(why=why):
                report, lines = self.verdict(self.set_target(self.data, 'coast', k, target))
                self.assertEqual(report['failures'], {why: 1})


class PathVerdictTests(Fixture, unittest.TestCase):
    LAYOUT = {'cell': (3, 0), 'centre': (3 * CELL + 4096.0, 4096.0), 'low': (-1280, -1280), 'grain': 256, 'nx': 10,
              'ny': 10, 'sector_chunks': 5, 'count': 100}
    ROWS = [('chimsol', ((3, 0),), 51, 'reavers'), ('chimsol', ((3, 0),), 52, 'coast')]

    def setUp(self):
        self.id1 = Path(tempfile.mkdtemp(prefix='aw-levelled-id1-', dir=self.tmp))
        (self.id1 / 'world').mkdir()
        self.cfg('chim actors table 1\nchim crossing 1\n')
        self.rows_file([('sl0000', (0.0, 0.0, 0.0), (6144.0, 0.0, 8192.0, 2048.0))])

    def cfg(self, text):
        (self.id1 / 'default-game.cfg').write_text(text, encoding='ascii')

    def rows_file(self, rows):
        raw = b'AWS1' + struct.pack('<I', len(rows))
        for name, origin, core in rows:
            raw += name.encode().ljust(8, b'\0') + struct.pack('<3f', *origin) + struct.pack('<4f', *core)
            raw += struct.pack('<4f', core[0] - 1024, core[1] - 1024, core[2] + 1024, core[3] + 1024)
        (self.id1 / 'world' / 'regions-sl.awr').write_bytes(raw)

    def verdict(self, rows=None, layouts=None, data=None):
        from chim import levelled_paths as LP
        layouts = {'chimsol': {(3, 0): self.LAYOUT}} if layouts is None else layouts
        return LP.path_verdict(self.ROWS if rows is None else rows, self.data if data is None else data, self.id1,
                               layouts, LP.settings(self.id1))

    def test_every_deferred_point_with_its_path_passes(self):
        report, lines = self.verdict()
        self.assertEqual(lines, [])
        self.assertEqual((report['chimsol']['deferred'], report['chimsol']['with a run-time path']), (2, 2))
        spawns = report['chimsol']['expected spawns (a roll at the player level, each point once)']
        self.assertEqual(spawns['level 1'], round(0.8 + 2 / 3, 1))         # reaver 0.8; coast: rat, smuggler, nothing

    def test_each_missing_part_fails(self):
        bad_centre = dict(self.LAYOUT, centre=(3 * CELL, 4096.0))
        cases = (
            ('the actor table is off', lambda: self.cfg('chim actors table 1\nchim crossing 1\nchim actors table 0\n'),
             {}),
            ('the window is off', lambda: self.cfg('chim actors table 1\nchim crossing on\n'), {}),
            ('no open-world row names a map for its cell',
             lambda: self.rows_file([('sl0000', (0.0, 0.0, 0.0), (0.0, 0.0, 2048.0, 2048.0))]), {}),
            ('no frame of its store holds the cell', None, {'layouts': {'chimsol': {}}}),
            ('its frame cannot hold the window', None, {'layouts': {'chimsol': {(3, 0): bad_centre}}}),
            ('no record in the actor table in its cell', None, {'rows': [('chimsol', ((3, 0),), 99, 'reavers')]}),
            ('no record in the actor table in its cell', None, {'rows': [('chimsol', ((4, 0),), 51, 'reavers')]}),
            ('its record in the actor table names another list', None,
             {'rows': [('chimsol', ((3, 0),), 51, 'coast')]}),
        )
        for why, change, kwargs in cases:
            with self.subTest(why=why):
                self.setUp()
                if change:
                    change()
                report, lines = self.verdict(**kwargs)
                self.assertEqual(len(lines), 1)
                self.assertIn(why, lines[0])
                self.assertLess(report['chimsol']['with a run-time path'], report['chimsol']['deferred'])

    def test_settings_are_read_as_the_engine_reads_them(self):
        from chim import levelled_paths as LP
        for text, want in (('chim actors table 1\nchim crossing 1\n', {'table': True, 'crossing': True}),
                           ('chim actors table on\nchim crossing 1\n', {'table': False, 'crossing': True}),
                           ('chim actors table 2 // on\nchim crossing 1 // the window\n', {'table': True,
                                                                                         'crossing': True}),
                           ('chim crossing 1\nchim crossing 0\n', {'table': False, 'crossing': False}),
                           ('', {'table': False, 'crossing': False})):
            with self.subTest(text=text):
                self.cfg(text)
                self.assertEqual(LP.settings(self.id1), want)

    def test_frame_ids_round_trip(self):
        from chim import levelled_paths as LP
        from chim.regions import frame_id
        for c in ((0, 0), (-7, 2), (12, -30), (-24, 23)):
            self.assertEqual(LP.frame_cell(frame_id(c)), c)
        self.assertIsNone(LP.frame_cell('seyda'))

    def test_the_deferred_rows_of_both_records(self):
        """The region frames' record (an older run's frame names its cell only by its id) and the stores of frames'."""
        from chim import levelled_paths as LP
        image = Path(tempfile.mkdtemp(prefix='aw-levelled-image-', dir=self.tmp))
        (image / 'chim-region-actors.json').write_text(json.dumps({'frames': [
            {'frame': 'rcm2_p3', 'deferred': [{'reference': 7, 'id': 'All_Lev', 'type': 'LEVC', 'reason': 'x'}]},
            {'frame': 'rcp1_p0', 'cells': [[1, 0]], 'deferred': [{'reference': 8, 'id': 'maybe'}]}]}))
        (image / 'chim-layer-stores.json').write_text(json.dumps([
            {'store': 'chimsol', 'maps': [{'cell': [3, 0], 'actors': {'deferred': [{'reference': 51, 'id': 'reavers'}]}},
                                          {'cell': [4, 0]}]}]))
        self.assertEqual(LP.deferred_rows(image), [('chim', ((-2, 3),), 7, 'all_lev'), ('chim', ((1, 0),), 8, 'maybe'),
                                                   ('chimsol', ((3, 0),), 51, 'reavers')])

    def test_no_table_with_deferred_points_fails(self):
        from chim import levelled_paths as LP
        run = Path(tempfile.mkdtemp(prefix='aw-levelled-run-', dir=self.tmp))
        (run / 'image' / 'boot' / 'id1' / 'maps').mkdir(parents=True)
        (run / 'image' / 'chim-layer-stores.json').write_text(json.dumps([
            {'store': 'chimsol', 'maps': [{'cell': [3, 0], 'actors': {'deferred': [{'reference': 51, 'id': 'reavers'}]}}]}]))
        report = LP.check(run, self.master, tables=self.tables)
        self.assertEqual(len(report['failures']), 1)
        self.assertIn('1 deferred levelled points can never be rolled', report['failures'][0])


class ChecksCountTheStoresTests(Fixture, unittest.TestCase):
    def test_the_spec_check_counts_the_stores_cells(self):
        """A store's frame holds its cell: its actors are counted, not set aside as held by no map."""
        import actor_spec_check as asc
        image = Path(tempfile.mkdtemp(prefix='aw-spec-image-', dir=self.tmp))
        (image / 'chim-layer-stores.json').write_text(json.dumps([
            {'store': 'chimsol', 'maps': [{'cell': [3, 0]}, {'cell': [4, -1]}, {'map': 'no cell'}]}]))
        self.assertEqual(asc.store_cells(image), {(3, 0), (4, -1)})
        self.assertEqual(asc.store_cells(image / 'nothing'), set())
        tags, _flags, _lists, refs = asc.read_original(MASTER_PEOPLE, numbers=True)
        moved = [(i, xy, ident, n + 2 * asc.ADDON_KEY_STRIDE, c) for i, xy, ident, n, c in refs]   # Bloodmoon's
        _inside, outside, aside = asc.sort_refs(tags, moved, set(), {}, {(0, 0), (1, 0)})
        self.assertNotIn(((3, 0), 'reavers', 'LEVC'), outside)            # the plan alone: set aside
        self.assertEqual(list(aside), [('exterior', None, 'Bloodmoon.esm', 'unplanned_exterior')])
        _inside, outside, aside = asc.sort_refs(tags, moved, set(), {}, {(0, 0), (1, 0)} | asc.store_cells(image))
        self.assertIn(((3, 0), 'reavers', 'LEVC'), outside)
        self.assertEqual(aside, {})

    def test_the_expansion_check_counts_a_point_in_a_stores_cell(self):
        import expansion_actor_check as eac
        table = {51: 'reavers'}
        self.assertTrue(eac.exterior_placed(51, (3, 0), table, set(), {(3, 0)}, set()))
        self.assertTrue(eac.exterior_placed(51, (3, 0), table, {'exterior:3,0'}, set(), set()))
        self.assertFalse(eac.exterior_placed(51, (3, 0), table, set(), set(), set()))
        self.assertFalse(eac.exterior_placed(52, (3, 0), table, set(), {(3, 0)}, set()))
        self.assertTrue(eac.exterior_placed(52, (3, 0), table, set(), set(), {52}))

    def test_the_early_check_names_a_list_person_without_a_model(self):
        import actor_early_checks as aec
        texts = {k: v for k, v in LIBRARY_ALL.items() if k != 'smuggler'}
        bare, counts = aec.entries_without_model(MASTER_PEOPLE, texts, self.A.named_lists(MASTER_PEOPLE))
        self.assertEqual(bare, [('coast', 'smuggler', 'NPC_')])
        self.assertEqual(counts['person entries'], 3)
        bare, _ = aec.entries_without_model(MASTER_PEOPLE, texts)            # without the sleep list: no dreamer
        self.assertEqual(bare, [('coast', 'smuggler', 'NPC_')])
        bare, _ = aec.entries_without_model(MASTER_PEOPLE, {k: v for k, v in texts.items() if k != 'dreamer'},
                                            self.A.named_lists(MASTER_PEOPLE))
        self.assertEqual(bare, [('coast', 'smuggler', 'NPC_'), ('sleepers', 'dreamer', 'NPC_')])


if __name__ == '__main__':
    unittest.main()
