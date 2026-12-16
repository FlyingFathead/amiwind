# SPDX-License-Identifier: GPL-3.0-only
"""Every spell of the masters is in the game (SPELLS-NOT-NAMED-LEFT-OUT-OF-BUILD-74; docs/ACTOR_STATE.md, the spell
table): the builder's spell table (ASPT, its effects ASPE/AEFF, its names and costs ASPC, its id index ASPX) has a row
for every SPEL record of the masters, not only for the spells an actor, a race, a script, the start rule, a trap or a
birthsign names. Until v0.0.74 the others had no row (286 of the three masters' 1,065 spells: the shrine and Imperial
skill blessings, the Wild, Daedric, Assured, Masterful, Surpassing and Sanguine sets, Fortify X Skill ...), so the
console's AddSpell, dbg give spell, a cast and a saved game could not name them. The rows the old rule gave keep their
numbers, since a saved game names a spell by its row: the others come after them, in the masters' record order.

Synthetic data only (tests/test_actorstate.py's master plus spells no one names); natively the command dbg give spell
itself (cut out of aw_cast.c, as tests/test_trap_cast_native.py cuts the trap's cast out of aw_mwhost.c) on the real
actor table reader (aw_actorstate.c), and a saved game's spell block; with AMIWIND_DATA_FILES set, also the masters."""
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'
# src before tools (TEST-WORKER-SYSPATH-32)
for p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from test_actorstate import build, record, sub  # noqa: E402
from mwscript import awms  # noqa: E402
from mwscript.actors import spell_effects, spell_cost  # noqa: E402

# the rows the builder gave tests/test_actorstate.py's master before every spell had one (read on 3d5e8615b, the
# v0.0.74-dev7 line): the race's power, the actors' spells in the order they were named, then the starting spells
OLD_ROWS = ['race power', 'test spell', 'auto spell', 'other spell', 'rat immunity', 'rat pox', 'rat shield spell',
            'rat power', 'rat gills', 'start fire', 'start always', 'start pricey']
GIVE_HEAD = '/* ---- DBG-GIVE-SPELL-67: dbg give spell'
GIVE_COMMAND = 'static void give_spell_command(int first){'


def unnamed_bytes():
    """Spells no actor, race, script, start rule, trap or birthsign of the master names: a Destruction bolt whose cost
    is worked out (autocalc), a power with its record's own case in its id, an ability."""
    return b''.join((
        record('SPEL', sub('NAME', 'unnamed bolt'), sub('FNAM', 'Unnamed Bolt'), sub('SPDT', struct.pack('<3i', 0, 99, 1)),
               sub('ENAM', struct.pack('<hbbiiiii', 14, -1, -1, 2, 5, 1, 10, 20))),
        record('SPEL', sub('NAME', 'Unnamed Power'), sub('FNAM', 'Unnamed Power'), sub('SPDT', struct.pack('<3i', 5, 0, 0)),
               sub('ENAM', struct.pack('<hbbiiiii', 0, -1, -1, 0, 0, 60, 0, 0))),
        record('SPEL', sub('NAME', 'unnamed ability'), sub('FNAM', 'Unnamed Ability'),
               sub('SPDT', struct.pack('<3i', 1, 0, 0)), sub('ENAM', struct.pack('<hbbiiiii', 98, -1, -1, 0, 0, 0, 25, 25)))))


NEW_ROWS = ['unnamed bolt', 'Unnamed Power', 'unnamed ability']


def awpl(rows):
    """A saved game's player spell block (aw_actorstate.h AWPL version 1): ROWS [(row, change)]."""
    return b'AWPL' + struct.pack('>BBH', 1, 0, len(rows)) + b''.join(struct.pack('>Hh', r, c) for r, c in rows)


class SpellTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prog, cls.raw, cls.sizes = build(unnamed_bytes())
        cls.f = awms.read(cls.raw)
        cls.names = awms.strings(cls.f)
        cls.t = cls.prog.actors

    def ids(self):
        return [self.names[struct.unpack_from('>H', self.f['ASPT'], 4 * i)[0]] for i in range(self.f['ASPT_rows'])]

    def test_every_spell_of_the_master_has_its_row(self):
        # each SPEL record: a row by its id, its type and flags (ASPT), its effects (ASPE/AEFF), its name and its cost
        spel = self.t.records['SPEL']
        self.assertEqual(self.f['ASPT_rows'], len(spel))
        for key, fields in spel.items():
            self.assertIn(key, self.t.spell_index, key)
            row = self.t.spell_index[key]
            self.assertEqual(self.ids()[row].casefold(), key)
            spdt = next(d for t, d in fields if t == 'SPDT')
            self.assertEqual(self.f['ASPT'][4 * row + 2], struct.unpack_from('<i', spdt)[0] & 255, key)
            self.assertEqual(self.f['ASPT'][4 * row + 3], struct.unpack_from('<i', spdt, 8)[0] & 255, key)
            first, count, _ = struct.unpack_from('>HBB', self.f['ASPE'], 4 * row)
            effects = [struct.unpack_from('>hbbBBHHHH', self.f['AEFF'], 14 * (first + i)) for i in range(count)]
            self.assertEqual(effects, spell_effects(fields), key)
            name, cost = struct.unpack_from('>HH', self.f['ASPC'], 4 * row)
            fnam = next((d for t, d in fields if t == 'FNAM'), b'').split(b'\0')[0].decode('cp1252')
            self.assertEqual(self.names[name] if name != 0xFFFF else '', fnam, key)
            self.assertEqual(cost, spell_cost(self.t.records, fields), key)

    def test_the_old_rows_keep_their_numbers_and_the_others_follow_in_record_order(self):
        # a saved game names a spell by its row: every row the old rule gave is where it was
        self.assertEqual(self.ids(), OLD_ROWS + NEW_ROWS)
        self.assertEqual(self.t.report['spells_no_one_names'], len(NEW_ROWS))
        self.assertEqual(self.t.report['spells'], len(OLD_ROWS) + len(NEW_ROWS))
        # the autocalculated bolt is priced by the game's rule ((0.5 x 30) x (0.1 x 5) x 1 s + 0.05 x 5 x 5 = 8.75,
        # x fEffectCostMult 0.5, x 1.5 on target = 6.56: 7), not its record's 99
        bolt = self.t.spell_index['unnamed bolt']
        self.assertEqual(struct.unpack_from('>HH', self.f['ASPC'], 4 * bolt)[1], 7)

    def test_the_console_id_index_finds_them(self):
        # ASPX (the console's AddSpell, a trap's spell, dbg cast spell by id: a binary search) holds every row, sorted
        rows = [struct.unpack_from('>H', self.f['ASPX'], 2 * i)[0] for i in range(self.f['ASPX_rows'])]
        self.assertEqual(sorted(rows), list(range(self.f['ASPT_rows'])))
        keys = [self.ids()[r].casefold().encode('cp1252') for r in rows]
        self.assertEqual(keys, sorted(keys))

    def test_the_tables_stay_on_disk(self):
        # the spell sections are read a row at a time (aw_actorstate.c fetch): nothing new is resident
        resident = awms.RESIDENT
        for tag in ('ASPT', 'ASPC', 'ASPE', 'AEFF', 'ASPX', 'STRS'):
            self.assertNotIn(tag, resident)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class GiveSpellNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import test_aga_native_source as native
        prog, raw, _ = build(unnamed_bytes())
        t = prog.actors
        cast = (SRC / 'aw_cast.c').read_text(encoding='utf-8', errors='replace')
        at = cast.index(GIVE_HEAD)
        end = cast.index('\n}\n', cast.index(GIVE_COMMAND, at)) + 3
        # a save written with the old rows: the race power and a starting spell learnt, the test spell taken away
        old = awpl([(OLD_ROWS.index('race power'), 1), (OLD_ROWS.index('start pricey'), 1),
                    (OLD_ROWS.index('test spell'), -1)])
        cls.rows = t.spell_index
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            native.tree_project_version().generate_native(ROOT / 'VERSION', tmp)
            (tmp / 'give_spell_slice.c').write_text('/* cut from aw_cast.c by tests/test_spell_table_all.py */\n' +
                                                    cast[at:end], encoding='utf-8')
            (tmp / 'a.awm').write_bytes(raw)
            exe = tmp / 'give-spell'
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wno-unused-parameter',
                                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                                    '-I' + str(tmp), '-I' + str(SRC), str(ROOT / 'tests/aga_give_spell_test.c'),
                                    str(SRC / 'aw_actorstate.c'), str(SRC / 'aw_format.c'), '-lm', '-o', str(exe)],
                                   capture_output=True, text=True)
            assert built.returncode == 0, built.stdout + built.stderr
            run = subprocess.run([str(exe), str(tmp / 'a.awm'), 'unnamed bolt', old.hex(), str(len(OLD_ROWS))],
                                 cwd=tmp, capture_output=True, text=True, timeout=60)
            assert run.returncode == 0, run.stdout + run.stderr
            cls.out = run.stdout.splitlines()

    def line(self, key):
        return next(l for l in self.out if l.startswith(key))

    def test_the_spell_no_one_names_is_in_the_table(self):
        self.assertEqual(self.line('open '), 'open 1 rows %d' % (len(OLD_ROWS) + len(NEW_ROWS)))
        self.assertEqual(self.line('row '), 'row after the old rows type 0 cost 7 name Unnamed Bolt')
        self.assertEqual(self.line('effects '), 'effects 1 [14 range 2 10-20 1s]')

    def test_dbg_give_spell_gives_it(self):
        # before v0.0.74: "dbg give spell: no spell unnamed bolt in this build (dbg give spell list)."
        at = self.out.index('> dbg give spell unnamed bolt')
        self.assertEqual(self.out[at + 1:at + 3], ['Learnt Unnamed Bolt (unnamed bolt).', 'say: You learn Unnamed Bolt.'])
        self.assertEqual(self.line('has '), 'has 1')
        again = self.out.index('> dbg give spell unnamed bolt', at + 1)
        self.assertEqual(self.out[again + 1], 'Already known: Unnamed Bolt (unnamed bolt).')

    def test_the_list_counts_every_spell_and_power(self):
        # spells and powers only (abilities and diseases are not given): the old table's eight, the bolt and the power
        self.assertIn(' Unnamed Bolt (unnamed bolt)', self.out)
        self.assertIn(' Unnamed Power [power] (Unnamed Power)', self.out)
        self.assertNotIn(' Unnamed Ability (unnamed ability)', self.out)
        self.assertEqual(self.line('Page '), 'Page 1 of 1 (10 spells and powers; dbg give spell list N, dbg give spell ID, '
                                             'dbg give spell all).')

    def test_a_save_keeps_the_new_spell(self):
        bolt = self.rows.get('unnamed bolt')
        self.assertIsNotNone(bolt, 'no row for the spell no one names')
        self.assertEqual(self.line('player:'), 'player: unnamed bolt/%d/+1' % bolt)
        self.assertEqual(self.line('export '), 'export 12')
        self.assertEqual(self.line('import '), 'import 1')
        self.assertEqual(self.line('loaded:'), 'loaded: unnamed bolt/%d/+1' % bolt)

    def test_a_save_made_with_the_old_table_keeps_its_spells(self):
        # its rows name the same spells they named when it was written
        self.assertEqual(self.line('old import '), 'old import 1')
        self.assertEqual(self.line('old save:'), 'old save: race power/0/+1 start pricey/11/+1 test spell/1/-1')


@unittest.skipUnless(os.environ.get('AMIWIND_DATA_FILES'), "requires the tester's own Morrowind data")
class MastersSpellTableTests(unittest.TestCase):
    """The three masters themselves (AMIWIND_DATA_FILES): every SPEL record has its row, with its effects."""

    def test_every_spell_of_the_masters_has_its_row(self):
        from mwscript.gamedata import GameData
        from mwscript.compiler import compile_program, bindings
        data = GameData().load(Path(os.environ['AMIWIND_DATA_FILES']))
        config = json.loads((ROOT / 'config/mwscript.json').read_text(encoding='utf-8'))
        prog, compiled = compile_program(data, None, handwritten=config['handwritten']['patterns'])
        raw, _ = awms.write(prog, compiled, bindings(prog, compiled))
        f, t = awms.read(raw), prog.actors
        spel = data.records['SPEL']
        self.assertEqual([k for k in spel if k not in t.spell_index], [])
        self.assertEqual(f['ASPT_rows'], len(t.spells))
        for key in ('fortify acrobatics skill', 'shrine speechcraft skill', 'imperial unarmored skill',
                    'sp_rangedheal', "wizard's brand", 'weakness to frost'):
            if key in spel:
                row = t.spell_index[key]
                self.assertEqual(t.spells[row]['effects'], spell_effects(spel[key]), key)
        # every actor's own list still points at rows the old rule gave (before the first row no one names)
        first_new = len(t.spells) - t.report['spells_no_one_names']
        self.assertTrue(all(r < first_new for r in t.spell_list))


if __name__ == '__main__':
    unittest.main()
