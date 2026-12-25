# SPDX-License-Identifier: GPL-3.0-only
"""The animation table store's slots (engine/aga/src/aw_skel_load.c, v0.0.76, ANIM-TABLE-SLOTS-RUN-OUT-76): after
about 18 creature kinds met in one session, every new kind drew its rest frame. The store had 24 slots and each was named for the whole session: a table
given back (no loaded model used it) kept its slot for its own name, so a session that met 24 table names, the humanoid
tables and their views included, had none left for the next kind until a room's growth gave the whole store back.

Natively: the real store over a journey of 30 places with three new kinds each, one long stay meeting 90 kinds, and more
kinds in use at once than there are slots (tests/aga_skel_slots_test.c, on the builder's own tables): every kind met has
its own table and poses as at its first sight, the kept kinds keep theirs, a refusal is said once and counted, and every
slot given to another table is announced first. Then the wiring the native test cannot reach: the engine's make-room and
announcement hooks (aw_skel_release.c), every table pointer kept across calls forgotten when its slot changes table, the
slot count against the in-use list, and the dbg memcensus line. The native part fails on the engine before v0.0.76."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))
sys.path.insert(2, str(Path(__file__).resolve().parent))

import test_aga_native_source as native  # noqa: E402

SRC = ROOT / 'engine/aga/src'
SANITIZE = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']
COMPILER = shutil.which('cc')
KINDS = 100
BASE2_FRAMES = 60


def code(name):
    return (SRC / name).read_text(encoding='utf-8', errors='replace')


def body(text, head):
    at = text.index(head)
    return text[at:text.index('\n}\n', at)]


def write_tables(folder):
    """The builder's tables: the common table (100 frames, a woman's view group) and 100 creature kinds, kind D with
    20 + D % 37 frames of its own, every tenth from the fifth met through a view, every tenth from the tenth an appended
    table resting on a second base table of 60 frames (as the aga_skel_slots_test.c kind_* functions expect)."""
    import skeletal_actor as S
    import creature_tables as T
    from test_skeletal_actor import Chain
    bones = S.bone_order(Chain.parents, ['fore'])
    parents = [-1 if Chain.parents[b] is None else bones.index(Chain.parents[b]) for b in bones]
    times = S.table_frames(0.0, 9.9, rate=10.0)
    rot, pos = S.sample_table(Chain(), bones, times)
    q, p, scale = S.quantise_table(rot, pos)
    assert len(times) == 100

    def table(frames, reverse=False):
        qq, pp = (q[::-1], p[::-1]) if reverse else (q, p)
        last = frames - 1
        return S.write_table(parents, {'idle': (0, last)}, qq[:frames].copy(), pp[:frames].copy(), scale,
                             keys=[('start', 0, 0), ('stop', 0, last)])
    human = S.write_table(parents, {'idle': (0, 47), 'f:idle': (48, 99)}, q, p, scale,
                          keys=[('start', 0, 0), ('stop', 0, 47), ('start', 1, 48), ('stop', 1, 99)])
    progs = Path(folder) / 'progs'
    progs.mkdir()
    (progs / 'human.awsk').write_bytes(human)
    (progs / 'base2.awsk').write_bytes(table(BASE2_FRAMES, reverse=True))
    for d in range(KINDS):
        own = table(20 + d % 37, reverse=bool(d % 2))
        (progs / ('k_%03d.awsk' % d)).write_bytes(T.to_appended(own, 'progs/base2.awsk') if d % 10 == 9 else own)


def run_slots(case, store=None):
    """Builds tests/aga_skel_slots_test.c on the real store (STORE: another aw_skel_load.c, for a comparison with an
    earlier engine) and runs it; returns (exit code, output)."""
    with tempfile.TemporaryDirectory(prefix='aw-skel-slots-') as tmp:
        tmp = Path(tmp)
        tables = tmp / 'id1'
        tables.mkdir()
        write_tables(tables)
        native.tree_project_version().generate_native(ROOT / 'VERSION', tmp)
        exe = tmp / 'slots'
        built = subprocess.run(['cc', *SANITIZE, '-std=gnu89', '-include', str(ROOT / 'tests/aga_test_files.h'),
                                '-I' + str(tmp), '-I' + str(SRC), str(ROOT / 'tests/aga_skel_slots_test.c'),
                                str(SRC / 'aw_skel.c'), str(store or SRC / 'aw_skel_load.c'),
                                str(SRC / 'aw_fopenbuf.c'), '-Wl,--wrap=malloc,--wrap=free,--wrap=fclose', '-lm',
                                '-o', str(exe)], capture_output=True, text=True)
        case.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        run = subprocess.run([str(exe), str(tables)], cwd=str(tmp), capture_output=True, text=True, timeout=300)
        return run.returncode, run.stdout + run.stderr


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER, 'a host C compiler is required')
class SlotsNative(unittest.TestCase):
    def test_more_kinds_than_slots_each_with_its_table(self):
        rc, out = run_slots(self)
        self.assertEqual(rc, 0, out)
        self.assertIn('the store\'s slot reuse: present', out)
        self.assertIn('passed: 0 checks failed', out)
        self.assertIn('(1) the kind met last on the journey\'s first pass, progs/k_090.awsk: its table', out)
        self.assertIn('(1) the first five places again: every kind its table, posed as at its first sight', out)
        self.assertIn('(2) the kind met last in the long stay, progs/k_094.awsk: its table, posed; every kind of the '
                      'stay had its table', out)
        self.assertIn('(3) after the map change, progs/k_099.awsk: its table', out)
        # the census: the slots in use, free and reused, and the refused lookups (one refusal said, three counted)
        self.assertRegex(out, r'\(3\) census: Memory census \(full\): animation tables \d+ held, .*; slots: (\d+) of '
                              r'(\d+) in use, 0 free, \d+ unreadable, \d+ reused, 3 refused')
        self.assertRegex(out, r'\(4\) slots given to another table: [1-9]\d*, announced while a loaded model used them: '
                              r'0; make-room runs: [1-9]')
        self.assertRegex(out, r'whole store given back: (\d+) files opened, \1 closed, 0 heap bytes held')


class SlotsWiring(unittest.TestCase):
    """What the native test cannot reach: the engine's hooks, the caches keyed by a table pointer, the slot count."""

    def test_the_slot_count_is_the_measured_need_and_the_in_use_list_holds_every_slot(self):
        load = code('aw_skel_load.c')
        slots = int(re.search(r'#define AW_SKEL_TABLES\s+(\d+)', load).group(1))
        self.assertEqual(slots, 64)
        used = int(re.search(r'#define SKEL_USED_MAX\s+(\d+)', code('aw_skel_release.c')).group(1))
        # the map change's in-use list keeps every table when it overflows: it holds every slot, so it never does
        self.assertGreaterEqual(used, slots)

    def test_a_name_the_store_does_not_hold_gets_a_freed_slot(self):
        load = code('aw_skel_load.c')
        lookup = body(load, 'const aw_skel_table_t *AW_SkelTableFor (const char *name)')
        self.assertIn('if (i == AW_SKEL_TABLES && (i = slot_for (name)) < 0)', lookup)
        self.assertIn('tables[i].released = 0;', lookup)        # its own name again: loaded into its own slot
        slot = body(load, 'static int slot_for (const char *name)')
        # given back first, then a name that failed, then the make-room; announced before it means another table
        self.assertLess(slot.index('free_slot (0)'), slot.index('free_slot (1)'))
        self.assertLess(slot.index('free_slot (1)'), slot.index('aw_skel_make_room ()'))
        self.assertLess(slot.index('aw_skel_rebound (&tables[i].table);'), slot.index('strncpy (tables[i].name'))
        self.assertIn('slots_refused++;', slot)
        # a table being loaded (its view's file or its appended base looked up) is never given back under it
        self.assertIn('if (tables[i].busy)\n\t\treturn -1;', body(load, 'long AW_SkelTableRelease (const char *name, '
                                                                         'int (*in_use) (const aw_skel_table_t *t))\n{'))
        self.assertEqual(lookup.count('tables[i].busy = 1;'), 2)
        self.assertEqual(lookup.count('tables[i].busy = 0;'), 2)
        self.assertIn('aw_skel_rebound (NULL);', body(load, 'unsigned long AW_SkelTablesRelease (void)'))

    def test_the_engine_sets_the_hooks(self):
        release = code('aw_skel_release.c')
        init = body(release, 'void AW_SkelReleaseInit (void)')
        self.assertIn('aw_skel_make_room = AW_SkelMakeRoom;', init)
        self.assertIn('aw_skel_rebound = AW_SkelRebound;', init)
        room = body(release, 'static long AW_SkelMakeRoom (void)')
        self.assertIn('skel_used_scan ();', room)
        self.assertIn('AW_SkelTablesUnused (AW_SkelUsed)', room)
        self.assertIn('skel_used_scan ();', body(release, 'static void AW_SkelNewMap (void)'))

    # every table pointer an engine file keeps across calls (a static), and where it is forgotten when its slot is given
    # to another table; the two current tables of the player's body are no caches (in use while its parts are pinned)
    FORGOTTEN = {
        'r_alias.c': ('R_AliasPoseTableForget', ['posed_table']),
        'aw_animkit.c': ('AW_AnimkitTableForget', ['cache[i].t', 'pickers[i].table', 'forced[i].table']),
        # FIGHT-FRAMES-REOPEN-MODELS-74: the table each entry's held sets were posed on last (bones_table)
        'aw_items.c': ('AW_ItemsTableForget', ['storm_memo_table', 'rows_memo_table', 'table[i].bones']),
        'aw_view.c': ('AW_ViewTableForget', ['tag_posed_table', 'storm_keyed_table', 'light_seen_table',
                                             'parts_posed_table', 'hparts_left_table', 'stance.body.table',
                                             'stance.legs.table',
                                             # ATTACK-TYPE-ANIMS-62: the first-person swing groups' table
                                             'swing_table']),
        'aw_head.c': ('AW_InventoryPreviewTableForget', ['inventory_posed_table']),
        'aw_facetrack.c': ('AW_FaceTrackTableForget', ['ft.ref_table']),
        'aw_halloween.c': ('AW_HalloweenTableForget', ['hw.actor[i].table']),
        # ANIM-TABLE-RELEASE-KEEPS-ACTOR-STATE-76: the tables of what crosses a door with the player
        'aw_skel_release.c': ('AW_SkelCrossingForget', ['skel_crossing_table[i]']),
    }
    # the player's body and arms tables now (set at their assembly, in use while their parts are pinned), and the map
    # change's in-use list (filled again at every scan)
    NOT_CACHES = {('aw_view.c', 'parts_table'), ('aw_view.c', 'hparts_table'), ('aw_skel_release.c', 'skel_used_table')}

    def test_every_kept_table_pointer_is_forgotten_when_its_slot_changes_table(self):
        rebound = body(code('aw_skel_release.c'), 'static void AW_SkelRebound (const aw_skel_table_t *t)')
        for name, (forget, fields) in self.FORGOTTEN.items():
            self.assertIn(forget + ' (t);', rebound, name)
            text = code(name)
            head = re.search(r'\nvoid %s ?\(const void \*t\) ?\{?\n' % forget, text)
            self.assertIsNotNone(head, '%s: void %s (const void *t)' % (name, forget))
            fn = text[head.end():text.index('\n}\n', head.end())]
            for field in fields:
                self.assertRegex(fn, re.escape(field) + r'\s*=\s*NULL', '%s %s' % (name, field))
        # a new cache of a table pointer is a decision: forgotten above, or named here as no cache
        kept = set()
        for path in sorted(SRC.glob('*.c')):
            text = path.read_text(encoding='utf-8', errors='replace')
            for pattern in (r'static\s+const\s+aw_skel_table_t\s*\*\s*(\w+)\s*[;,=\[]',
                            r'static\s+const\s+void\s*\*\s*(\w*table\w*)\s*[;,=\[]'):
                for m in re.finditer(pattern, text):
                    kept.add((path.name, m.group(1)))
        listed = {(n, f.split('.')[0].split('[')[0]) for n, (_, fs) in self.FORGOTTEN.items() for f in fs}
        unknown = sorted(k for k in kept if k not in listed and k not in self.NOT_CACHES)
        self.assertEqual(unknown, [], 'a static table pointer neither forgotten nor named as no cache')

    def test_memcensus_names_the_slots(self):
        load = code('aw_skel_load.c')
        census = body(load, 'void AW_SkelTablesCensusPrint (const char *map)')
        self.assertIn('slots: %d of %d in use, %d free, %d unreadable, %lu reused, %lu refused', census)
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        line = next(x for x in catalogue.splitlines() if x.startswith('PLAYTESTING|memcensus|aw_memcensus|'))
        self.assertIn('the table slots in use, free and reused', line)
        page = (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn(line.split('|', 3)[3], page)


if __name__ == '__main__':
    unittest.main()
