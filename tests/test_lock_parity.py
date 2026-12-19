# SPDX-License-Identifier: GPL-3.0-only
"""Lock parity (tools/lock_parity.py, LOCKS-TRAPS-VS-MASTERS-CHECK-75): every door's and container's lock level, key,
trap and owner of the masters against the image's tables, one object at a time. A synthetic master and image tables:
the good tables match; a table with a lock level changed, a key dropped, a trap dropped, an owner dropped or a door
missing fails, naming that object; the original's level-0 and ownership rules; the Tribunal numbering; the build check
wiring (tools/build_preflight.py EARLY_CHECKS)."""
import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

import build_preflight     # noqa: E402
import lock_parity as lp   # noqa: E402

TRIBUNAL_DOOR = (1 << 22) | 5          # the merged master's number of Tribunal.esm's own reference 5
TRIBUNAL_STABLE = (1 << 20) | 5        # its stable id (tools/ref_identity.py)


def sub(tag, data):
    if isinstance(data, str):
        data = data.encode('cp1252') + b'\0'
    return tag.encode('ascii') + struct.pack('<I', len(data)) + data


def record(tag, *subs, flags=0):
    payload = b''.join(subs)
    return tag.encode('ascii') + struct.pack('<III', len(payload), 0, flags) + payload


def ref(number, base, **fields):
    out = [sub('FRMR', struct.pack('<I', number)), sub('NAME', base)]
    for tag, value in fields.items():
        out.append(sub(tag, struct.pack('<i', value) if isinstance(value, int) else value))
    return out


def master(extra=()):
    """Morrowind.esm alone: two DOOR records, a CONT, and one room holding every case."""
    refs = [ref(10, 'door_a', FLTV=30, KNAM='key_a', TNAM='trap_x', ANAM='npc_a'),      # hinged: locked, keyed, trapped
            ref(11, 'door_a', FLTV=0, TNAM='trap_y'),                                     # hinged: level 0, a trap alone
            ref(12, 'door_load', DODT=bytes(24), FLTV=20, CNAM='faction_f', INDX=-1),     # load door, any member
            ref(13, 'chest_a', FLTV=40, KNAM='key_c', TNAM='trap_z', ANAM='npc_b'),       # container
            ref(15, 'chest_a', DELE=bytes(4)),                                            # deleted: not compared
            ref(TRIBUNAL_DOOR, 'door_a', FLTV=15)] + list(extra)                          # an expansion's door
    cell = [sub('NAME', 'Test Room'), sub('DATA', struct.pack('<Iii', 1, 0, 0))] + [s for r in refs for s in r]
    return (record('TES3', sub('HEDR', bytes(300))) + record('DOOR', sub('NAME', 'door_a')) +
            record('DOOR', sub('NAME', 'door_load')) + record('CONT', sub('NAME', 'chest_a')) + record('CELL', *cell))


GOOD_DOORS = ['AWHD1', 'B -1 -1 Door',
              'D 10 0 30 7', 'D 11 0 0 4', 'D %d 0 15 1' % TRIBUNAL_DOOR,
              'K 10 30 3 key_a', 'K 12 20 1',
              'T 10 trap_x', 'T 11 trap_y', 'T 13 trap_z',
              'O 10 0 npc_a', 'O 12 1 faction_f']


def packed_item(ident):
    return bytes(96) + bytes([len(ident)]) + ident.encode('ascii') + bytes(5)


def areas(containers, owned=(), owners=()):
    """An AWA1 file of one area: CONTAINERS [(reference, lock, flags, key id or '')], OWNED [(reference, owner index,
    faction[, rank, global's index + 1])], OWNERS [ids]."""
    rows = b''.join(b'C\0\0' + bytes([lock]) + struct.pack('<I', r) + bytes(88) for r, lock, _f, _k in containers)
    keys = [k for _r, _l, _f, k in containers if k]
    body = (b''.join(o.encode('ascii').ljust(32, b'\0') for o in owners) +
            b''.join(struct.pack('<IBBBB', *(tuple(o) + (0, 0))[:5]) for o in sorted(owned)) +
            b''.join(struct.pack('<IHHBBH', r, 0, 0, f, lock, keys.index(k) + 1 if k else 0)
                     for r, lock, f, k in sorted(containers)))
    head = b'AWB1' + struct.pack('<6H', len(containers), len(owners), len(owned), len(containers), 0, len(keys))
    at = len(head) + len(rows) + len(body) + 4 * len(keys)
    offsets, items = b'', b''
    for k in keys:
        offsets += struct.pack('<I', at + len(items))
        items += packed_item(k)
    rec = head + rows + body + offsets + items
    return b'AWA1' + struct.pack('<I', 1) + bytes(16) + struct.pack('<III', 0, 36, len(rec)) + rec


GOOD_AREAS = dict(containers=[(13, 40, 8, 'key_c')], owned=[(13, 0, 0)], owners=['npc_b'])
GOOD_BANK = 'AWD3\ntestroom other 12 0 0 0 0 0 0 0 0 0 0 Out\n'


class LockParityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        lp._ORIGINALS.clear()

    def tearDown(self):
        self.tmp.cleanup()

    def image(self, doors=None, area=None, bank=GOOD_BANK, name=None):
        self.images = getattr(self, 'images', 0) + 1
        id1 = self.root / (name or 'id1-%d' % self.images)          # a folder of its own for every table set
        id1.mkdir(parents=True)
        (id1 / 'hinged-doors.txt').write_text('\n'.join(GOOD_DOORS if doors is None else doors) + '\n')
        (id1 / 'areas.awa').write_bytes(areas(**(GOOD_AREAS if area is None else area)))
        (id1 / 'doors-testroom.txt').write_text(bank)
        return id1

    def diffs(self, raw=None, **image):
        rows = lp.original(master() if raw is None else raw)
        view, held = lp.image_view(rows, **lp.tables_of_id1(self.image(**image)))
        return lp.compare(rows, view, held)

    def facets(self, diffs):
        return sorted((d['stable'], d['facet']) for d in diffs)

    # ------------------------------------------------------------------------------------------- the good tables
    def test_good_tables_match_every_object_and_facet(self):
        rows = lp.original(master())
        self.assertEqual(sorted(rows), [10, 11, 12, 13, TRIBUNAL_STABLE])              # 15 is deleted
        view, held = lp.image_view(rows, **lp.tables_of_id1(self.image()))
        self.assertEqual(held['container'], lp.FACETS)
        self.assertEqual(held['hinged door'], lp.FACETS)
        self.assertEqual(lp.compare(rows, view, held), [])

    # ------------------------------------------------------------------------------------------- broken tables
    def test_a_lock_level_changed_fails(self):
        doors = [line.replace('D 10 0 30 7', 'D 10 0 31 7') for line in GOOD_DOORS]
        self.assertEqual(self.facets(self.diffs(doors=doors)), [(10, 'level')])
        area = dict(GOOD_AREAS, containers=[(13, 35, 8, 'key_c')])
        self.assertEqual(self.facets(self.diffs(area=area)), [(13, 'level')])
        doors = [line.replace('K 12 20 1', 'K 12 25 1') for line in GOOD_DOORS]
        self.assertEqual(self.facets(self.diffs(doors=doors)), [(12, 'level')])

    def test_a_lock_dropped_fails(self):
        doors = [line for line in GOOD_DOORS if line != 'K 12 20 1']                 # the load door unlocked
        self.assertEqual(self.facets(self.diffs(doors=doors)), [(12, 'level'), (12, 'locked')])
        doors = [line.replace('D 10 0 30 7', 'D 10 0 30 6') for line in GOOD_DOORS]   # the locked flag dropped
        self.assertEqual(self.facets(self.diffs(doors=doors)), [(10, 'locked')])

    def test_a_key_dropped_fails(self):
        doors = [line for line in GOOD_DOORS if line != 'K 10 30 3 key_a']
        found = self.diffs(doors=doors)
        self.assertEqual(self.facets(found), [(10, 'key')])
        self.assertIn('key_a', lp.describe(found[0]))
        area = dict(GOOD_AREAS, containers=[(13, 40, 8, '')])
        self.assertEqual(self.facets(self.diffs(area=area)), [(13, 'key')])

    def test_a_trap_dropped_fails(self):
        doors = [line for line in GOOD_DOORS if line != 'T 10 trap_x']
        self.assertEqual(self.facets(self.diffs(doors=doors)), [(10, 'trap')])
        doors = [line for line in GOOD_DOORS if line != 'T 13 trap_z']              # a container's trap row
        self.assertEqual(self.facets(self.diffs(doors=doors)), [(13, 'trap')])
        area = dict(GOOD_AREAS, containers=[(13, 40, 0, 'key_c')])                   # its area flag
        self.assertEqual(self.facets(self.diffs(area=area)), [(13, 'trap')])

    def test_an_owner_dropped_fails(self):
        doors = [line for line in GOOD_DOORS if line != 'O 10 0 npc_a']
        self.assertEqual(self.facets(self.diffs(doors=doors)), [(10, 'owner')])
        doors = [line.replace('O 12 1 faction_f', 'O 12 0 faction_f') for line in GOOD_DOORS]   # a faction as an NPC
        self.assertEqual(self.facets(self.diffs(doors=doors)), [(12, 'owner')])
        area = dict(GOOD_AREAS, owned=[], owners=[])
        self.assertEqual(self.facets(self.diffs(area=area)), [(13, 'owner')])

    def test_a_door_or_container_missing_fails(self):
        doors = [line for line in GOOD_DOORS if line != 'D 11 0 0 4']
        self.assertEqual(self.facets(self.diffs(doors=doors)), [(11, 'present')])
        self.assertEqual(self.facets(self.diffs(bank='AWD3\n')), [(12, 'present')])
        area = dict(containers=[], owned=[], owners=[])
        self.assertEqual(self.facets(self.diffs(area=area)), [(13, 'present')])

    def test_a_row_the_engine_drops_is_missing(self):
        # aw_hinged_door.c load(): a row out of order is left out, as world_parity.hinged_table reads it
        doors = [line for line in GOOD_DOORS if not line.startswith('D ')]
        doors[2:2] = ['D 11 0 0 4', 'D 10 0 30 7', 'D %d 0 15 1' % TRIBUNAL_DOOR]
        self.assertEqual(self.facets(self.diffs(doors=doors)), [(10, 'present')])

    def test_the_focus_stage_tables_alone(self):
        # right after the focus stage: the containers' rows, owners and keys (focus-extras.json); no door yet
        rows = lp.original(master())
        focus = ({13: 40}, {13: (0, 'npc_b')})
        view, held = lp.image_view(rows, focus=focus, extras={'13': [True, 'key_c']})
        self.assertEqual(held['hinged door'], ())
        self.assertNotIn('trap', held['container'])
        self.assertEqual(lp.compare(rows, view, held), [])
        view, held = lp.image_view(rows, focus=focus, extras={'13': [True, '']})
        self.assertEqual(self.facets(lp.compare(rows, view, held)), [(13, 'key')])
        view, held = lp.image_view(rows, focus=({}, {}), extras={})
        self.assertEqual(self.facets(lp.compare(rows, view, held)), [(13, 'present')])

    # ------------------------------------------------------------------------------------------- the rules
    def test_the_tribunal_numbering(self):
        rows = lp.original(master())
        door = rows[TRIBUNAL_STABLE]
        self.assertEqual((door['merged'], door['master'], door['kind']), (TRIBUNAL_DOOR, 'Tribunal.esm', 'hinged door'))
        # the door table keeps the merged number; a row with the expansion's own number names another object
        doors = [line.replace('D %d ' % TRIBUNAL_DOOR, 'D 5 ') for line in GOOD_DOORS]
        doors = doors[:2] + sorted(doors[2:5], key=lambda line: int(line.split()[1])) + doors[5:]
        self.assertEqual(self.facets(self.diffs(doors=doors)), [(TRIBUNAL_STABLE, 'present')])
        self.assertEqual(lp.stable_of_merged(TRIBUNAL_DOOR), TRIBUNAL_STABLE)
        self.assertEqual(lp.stable_of_merged(TRIBUNAL_STABLE), TRIBUNAL_STABLE)   # a stable id stays itself

    def test_the_level_zero_rule(self):
        # OpenMW cellref.cpp: locked = a key or a level above 0; level 0 alone is no lock; ZeroLock and below 0 read 0
        extra = [ref(20, 'chest_a', FLTV=0), ref(21, 'chest_a', FLTV=0, KNAM='key_z'), ref(22, 'chest_a'),
                 ref(23, 'chest_a', FLTV=lp.ZERO_LOCK), ref(24, 'chest_a', FLTV=-5)]
        rows = lp.original(master(extra))
        self.assertEqual([(rows[n]['level'], rows[n]['locked']) for n in (20, 21, 22, 23, 24)],
                         [(0, False), (0, True), (0, False), (0, False), (0, False)])
        zero = lp.level_zero(rows)
        self.assertEqual(zero['container'], {'key, no trap': 1, 'no key, no trap': 1})
        self.assertEqual(zero['hinged door'], {'no key, trap': 1})

    def test_a_keyed_level_zero_container_is_locked_in_the_original(self):
        # CONTAINER-KEY-ONLY-LOCK-OPENS-75: the engine (aw_inventory.c container_lock) locks a container whose area
        # record names a key whatever its level, as the original: the masters' keyed level-0 tomb chests match; the rule
        # of before (its level alone) is a difference, and so is a keyed level-0 chest whose table lost its key
        raw = master([ref(14, 'chest_a', FLTV=0, KNAM='key_d')])
        area = dict(GOOD_AREAS, containers=[(13, 40, 8, 'key_c'), (14, 0, 0, 'key_d')])
        self.assertTrue(lp.CONTAINER_KEY_LOCKS)
        self.assertEqual(self.diffs(raw=raw, area=area), [])
        lp._ORIGINALS.clear()
        with mock.patch.object(lp, 'CONTAINER_KEY_LOCKS', False):
            self.assertEqual(self.facets(self.diffs(raw=raw, area=area, name='id1b')), [(14, 'locked')])
        area = dict(GOOD_AREAS, containers=[(13, 40, 8, 'key_c'), (14, 0, 0, '')])
        self.assertEqual(self.facets(self.diffs(raw=raw, area=area, name='id1c')), [(14, 'key'), (14, 'locked')])
        engine = (ROOT / 'engine/aga/src/aw_inventory.c').read_text(encoding='utf-8')
        self.assertIn('return (c=area_container_loaded(row->reference,&a))!=NULL && (c[10]|(c[11]<<8))>0;', engine)

    def test_the_ownership_rule(self):
        # OpenMW isOwned: the player as owner owns nothing; a faction's rank above 0 asks something of a member;
        # -1 and none do not; a global variable frees the placement from its owner
        extra = [ref(30, 'chest_a', ANAM='player'), ref(31, 'chest_a', CNAM='faction_f', INDX=3),
                 ref(32, 'chest_a', CNAM='faction_f', INDX=0), ref(33, 'chest_a', ANAM='npc_c', INDX=3),
                 ref(34, 'chest_a', ANAM='npc_c', BNAM='rent_x'), ref(35, 'chest_a', BNAM='rent_y')]
        rows = lp.original(master(extra))
        self.assertEqual([(rows[n]['owner'], rows[n]['rank'], rows[n]['global']) for n in range(30, 36)],
                         [(None, None, ''), ((1, 'faction_f'), 3, ''), ((1, 'faction_f'), None, ''),
                          ((0, 'npc_c'), None, ''), ((0, 'npc_c'), None, 'rent_x'), (None, None, '')])

    def test_a_rank_or_a_global_the_table_drops_is_a_difference(self):
        # OWNED-FACTION-RANK-GLOBAL-IGNORED-67: the area owned row's rank (byte 6) and global (byte 7, the id's index +
        # 1) are compared: carried, they match; dropped or another, a difference naming the object
        raw = master([ref(31, 'chest_a', CNAM='faction_f', INDX=3), ref(34, 'chest_a', ANAM='npc_c', BNAM='rent_x')])
        containers = [(13, 40, 8, 'key_c'), (31, 0, 0, ''), (34, 0, 0, '')]
        owners = ['npc_b', 'faction_f', 'npc_c', 'rent_x']
        area = dict(containers=containers, owned=[(13, 0, 0), (31, 1, 1), (34, 2, 0)], owners=owners)
        self.assertEqual(self.facets(self.diffs(raw=raw, area=area)), [(31, 'rank'), (34, 'global')])
        area = dict(containers=containers, owned=[(13, 0, 0), (31, 1, 1, 3, 0), (34, 2, 0, 0, 4)], owners=owners)
        self.assertEqual(self.diffs(raw=raw, area=area, name='id1b'), [])
        area = dict(containers=containers, owned=[(13, 0, 0), (31, 1, 1, 2, 0), (34, 2, 0, 0, 3)], owners=owners)
        found = self.diffs(raw=raw, area=area, name='id1c')
        self.assertEqual(self.facets(found), [(31, 'rank'), (34, 'global')])
        self.assertIn('the original 3, the image 2', lp.describe(found[0]))

    def test_a_doors_rank_or_global_is_its_r_row(self):
        # OWNED-FACTION-RANK-GLOBAL-IGNORED-67: a door's owner's rank and global ride its R row (world_parity.hinged_table
        # reads it as the engine's loader does: an R row of no O row, or out of range, is left out)
        raw = master([ref(17, 'door_a', FLTV=60, CNAM='faction_t', INDX=8), ref(18, 'door_a', ANAM='npc_e', BNAM='rent_y')])
        doors = GOOD_DOORS[:4] + ['D 17 0 60 1', 'D 18 0 0 0'] + GOOD_DOORS[4:] + ['O 17 1 faction_t', 'O 18 0 npc_e']
        self.assertEqual(self.facets(self.diffs(raw=raw, doors=doors)), [(17, 'rank'), (18, 'global')])
        good = doors + ['R 17 8 -', 'R 18 0 rent_y']
        self.assertEqual(self.diffs(raw=raw, doors=good, name='id1b'), [])
        self.assertEqual(self.facets(self.diffs(raw=raw, doors=doors + ['R 17 7 -', 'R 18 0 rent_z'], name='id1c')),
                         [(17, 'rank'), (18, 'global')])
        self.assertEqual(self.facets(self.diffs(raw=raw, doors=doors + ['R 17 300 -', 'R 19 0 rent_y'], name='id1d')),
                         [(17, 'rank'), (18, 'global')])

    def test_an_owned_door_the_data_leave_open_still_needs_its_owner(self):
        # DOOR-OWNER-OPEN-IN-DATA-NOT-CARRIED-75: the Lock effect and scripts lock a door the data leave open; picking it
        # is then the trespass (OpenMW unlockAttempted), so the door table must name its owner too
        raw = master([ref(16, 'door_a', ANAM='npc_d')])
        doors = GOOD_DOORS[:4] + ['D 16 0 0 0'] + GOOD_DOORS[4:]
        found = self.diffs(raw=raw, doors=doors)
        self.assertEqual(self.facets(found), [(16, 'owner')])
        doors = doors + ['O 16 0 npc_d']
        self.assertEqual(self.diffs(raw=raw, doors=doors, name='id1b'), [])

    def test_the_builders_own_rows_pass(self):
        # the builder's writers against the check: prepare_door_audio.door_owners and hinged_text (O and R rows: every
        # owned door, its rank and global) and prepare_focus.owner_list through prepare_area_tables.area (the owned
        # rows' rank and global) give tables with no owner, rank or global difference. Fails on the code before: the
        # open owned door had no O row, no rank or global was written
        import prepare_area_tables as pat
        import prepare_door_audio as pda
        import prepare_focus as pf
        extra = [ref(16, 'door_a', ANAM='npc_d'), ref(17, 'door_a', FLTV=60, CNAM='faction_t', INDX=8),
                 ref(18, 'door_a', ANAM='npc_e', BNAM='rent_y'), ref(31, 'chest_a', CNAM='faction_f', INDX=3),
                 ref(34, 'chest_a', ANAM='npc_c', BNAM='rent_x')]
        raw = master(extra)
        written = pda.hinged_text({}, [], {}, lambda s: (s, 0), owners=pda.door_owners(raw)).splitlines()
        owner_rows = [line for line in written if line[:2] in ('O ', 'R ')]
        self.assertEqual(owner_rows, ['O 10 0 npc_a', 'O 12 1 faction_f', 'O 16 0 npc_d', 'O 17 1 faction_t',
                                      'O 18 0 npc_e', 'R 17 8 -', 'R 18 0 rent_y'])
        doors = [line for line in GOOD_DOORS if not line.startswith('O ')]
        doors = doors[:4] + ['D 16 0 0 0', 'D 17 0 60 1', 'D 18 0 0 0'] + doors[4:] + owner_rows
        refs = {13: ('npc_b', 0, 0, ''), 31: ('faction_f', 1, 3, ''), 34: ('npc_c', 0, 0, 'rent_x')}
        focus = b'AWF3' + struct.pack('<I', 0) + pf.owner_list(refs) + b'AWC1' + struct.pack('<II', 0, 0)
        owners = pat.read_focus(focus)[1]
        rules = pat.read_owner_rules(focus)
        rows = [b'C\0\0' + bytes([lock]) + struct.pack('<I', r) + bytes(88) for r, lock in ((13, 40), (31, 0), (34, 0))]
        record, _ = pat.area(rows, owners, {}, {}, {}, {}, {}, rules=rules)
        # the builder's record's owned rows and ids, into this test's area file
        nowners, nowned = struct.unpack_from('<HH', record, 6)
        at = 16 + 3 * 96
        ids = [record[at + 32 * j:at + 32 * (j + 1)].split(b'\0', 1)[0].decode() for j in range(nowners)]
        owned = [struct.unpack_from('<IBBBB', record, at + 32 * nowners + 8 * j) for j in range(nowned)]
        self.assertEqual(ids, ['npc_b', 'faction_f', 'npc_c', 'rent_x'])
        self.assertEqual(owned, [(13, 0, 0, 0, 0), (31, 1, 1, 3, 0), (34, 2, 0, 0, 4)])
        diffs = self.diffs(raw=raw, doors=doors, name='id1b',
                           area=dict(containers=[(13, 40, 8, 'key_c'), (31, 0, 0, ''), (34, 0, 0, '')],
                                     owned=owned, owners=ids))
        self.assertEqual(diffs, [])

    # ------------------------------------------------------------------------------------------- the build check
    def test_the_build_runs_it_after_each_stage_that_makes_its_tables_and_on_stored_ones(self):
        entries = {(phase, target) for name, phase, target in build_preflight.EARLY_CHECKS if name == 'lock-parity'}
        self.assertEqual(entries, {('stored', 'lock_parity:stored'),
                                   (build_preflight.AFTER + 'focus', 'lock_parity:after'),
                                   (build_preflight.AFTER + 'door-audio', 'lock_parity:after'),
                                   (build_preflight.AFTER + 'image', 'lock_parity:after')})

    def run_folder(self, name, doors=None):
        """A run folder NAME whose build-state.json names a data folder holding the synthetic master, and its image."""
        data = self.root / name / 'data'
        data.mkdir(parents=True)
        (data / 'Morrowind.esm').write_bytes(master())
        run = self.root / name / 'run'
        self.image(doors=doors, name='%s/run/image/boot/id1' % name)
        (run / 'build-state.json').write_text(json.dumps({'data_files': str(data)}))
        return run

    def after(self, stage, run):
        """The builder's checks after STAGE, this one alone (other checks of that phase need a real image)."""
        mine = [entry for entry in build_preflight.EARLY_CHECKS if entry[0] == 'lock-parity']
        with mock.patch.dict(os.environ, {'AMIWIND_MASTERS': ''}):
            return build_preflight.after_stage_problems(stage, run, log=lambda *a: None, checks=mine)

    def test_after_the_image_step_a_difference_stops_the_build(self):
        self.assertEqual(self.after('image', self.run_folder('good')), [])
        broken = self.run_folder('broken', doors=[line for line in GOOD_DOORS if line != 'K 10 30 3 key_a'])
        problems = self.after('image', broken)
        self.assertEqual(len(problems), 1, problems)
        self.assertTrue(problems[0].startswith('lock-parity: hinged door door_a (stable 10, merged 10, '
                                               'Morrowind.esm) in Test Room: key, the original key_a'), problems)

    def test_a_stage_without_its_tables_is_a_problem_not_a_pass(self):
        run = self.run_folder('empty')
        (run / 'focus').mkdir()
        problems = self.after('focus', run)
        self.assertEqual(len(problems), 1)
        self.assertIn('focus/id1/focus.awf', problems[0])


if __name__ == '__main__':
    unittest.main()
