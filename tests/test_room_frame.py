# SPDX-License-Identifier: GPL-3.0-only
"""A room map is attached in its own frame, read from the cell table (ROOM-SHIFT-ACTOR-ANCHOR-72, FOCUS-REACH-ITEM-ORIGIN-58).

A room map holds its cell's positions at a quarter scale after the room's recentring (two rooms of Vivec are recentred).
The engine places the room's loose items, the focus box, script positions, sound markers and the water level in that
frame (aw_mwhost.c attach_map, AW_MwscriptRoomShift). Up to v0.0.72-dev7 the frame was taken from the room's first
scripted edict (its origin minus its source position / 4). That edict is often an actor the room bake stood on the floor
or an effect moved off its record: on the v0.0.72-dev7 image the frame was off by more than one unit in 268 of 1,323
room maps. In Dagoth Ur, Facility Cavern it came from Dagoth Ur's first form (3527 against 3541.9), so the Heart Ring
(ref 425530) was drawn and aimed 14.8 units under the entrance floor it lies on, 49.3 units from the eye at a reach of 48:
the end of the main quest could not take it. Vivec, Redoran Temple Shrine has no such edict and was 4096 units off.
Now the frame is the room's own row of the compiled file's cell table (CELN): map units = game units / 4 - recentring / 4.

The behaviour runs natively: attach_map, its frame and AW_MwscriptRoomShift are cut out of aw_mwhost.c (file-static in an
engine file too large to link alone) into a slice that tests/aga_room_frame_test.c includes, with the console's cell
table reader (aw_mwconsole.c) and a script file written with the builder's own cell-table writer (awms.cell_sections).
The rooms, references, source positions and edict origins are the v0.0.72-dev7 image's (its mwscript.awm BIND and CELN
rows, the room maps' entity text). On the old host (no room_frame) the cavern, the Library of Vivec, the Arena
Waistworks and the Redoran Temple Shrine come out in the edict's frame and the checks fail. AMIWIND_RUNTIME_SOURCE
selects another engine tree for that comparison."""
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
COMPILER = os.environ.get('CC') or shutil.which('cc') or shutil.which('gcc')
sys.path.insert(0, str(ROOT / 'tools'))

# (map, room number, cell, recentring, BIND rows (reference, flags, source game units), edicts (reference, origin))
# from the v0.0.72-dev7 image: flags 1 the room, 2 an actor, 4 no model of its own (a sound or an activator)
ROOMS = (
    ('ri71c3339d8b', 293, 'Dagoth Ur, Facility Cavern', (0.0, 0.0, 0.0),
     ((258093, 3, (3866, 3952, 14168)), (371348, 5, (4068, 4781, 14418))),
     ((258093, (966.44916, 987.92072, 3527.15860)),)),
    ('census', 763, 'Seyda Neen, Census and Excise Office', (0.0, 0.0, 0.0),
     ((119577, 1, (520, 709, 267)), (119636, 3, (242, -111, 211))),
     ((119577, (129.88481, 177.20427, 66.79707)), (119636, (60.57521, -27.76455, 48.45)))),
    ('vpi011', 998, 'Vivec, Library of Vivec', (0.0, 0.0, 0.0),
     ((294923, 3, (-3, 489, -95)), (422798, 1, (283, -55, -48))),
     ((294923, (-0.81176, 122.30195, -31.55)),)),
    ('vri008', 1021, 'Vivec, Redoran Temple Shrine', (0.0, 0.0, 16384.0),
     ((241817, 5, (3847, 3638, 15930)), (241858, 1, (4663, 4377, 15985))),
     ()),
    ('vci000', 957, 'Vivec, Arena Waistworks', (0.0, 0.0, 18432.0),
     ((287902, 3, (3496, 4149, 18085)), (406611, 5, (4443, 3605, 18122))),
     ((287902, (874.11566, 1037.19043, -95.55)),)),
)
SCRIPT = 7          # any script row: attach_map only passes it on
HEART_RING = (4702.153, 3876.656, 14132.828)          # placed item 425530, game units (progs/items/placed.awp)
ENTRANCE_FLOOR = 3533.0     # the converted Dwemer entrance (ref 258094) under the ring, measured on the room's collision
EYE = (1164.0, 968.0, 3566.0)                          # the v0.0.72-dev7 run's eye at the ring (aw_placed aim)
REACH = 192 * 0.25          # GMST iMaxActivateDist, map units (aw_inventory.c AW_ActivateDistance)
CENSUS_DAGGER = (519.539, 708.817, 267.188)            # placed item 119577 on the Census and Excise Office table


def cut(text, head):
    """The C definition starting at HEAD, to its closing brace (comments, strings and characters skipped)."""
    at = text.index(head)
    i, depth = text.index('{', at), 0
    while True:
        if text.startswith('/*', i):
            i = text.index('*/', i + 2) + 2
            continue
        c = text[i]
        if c in '"\'':
            k = i + 1
            while text[k] != c:
                k += 2 if text[k] == '\\' else 1
            i = k + 1
            continue
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return text[at:i + 1] + '\n'
        i += 1


def line(text, head):
    """The whole line of TEXT that starts with HEAD."""
    at = text.index('\n' + head) + 1
    return text[at:text.index('\n', at) + 1]


def host_slice(text):
    """aw_mwhost.c's room attach, as one C text (definitions before their use)."""
    parts = [line(text, '#define FILE_NAME '), cut(text, 'static long map_cell_number(void){')]
    if 'static int room_frame(' in text:
        parts += [cut(text, 'static int map_cell_name(char *out,int capacity){'),
                  cut(text, 'static int cells_read(void *user,unsigned long offset,unsigned char *out,unsigned long bytes){'),
                  cut(text, 'static int cells_string(void *user,int index,char *out,int capacity){'),
                  cut(text, 'static int console_cells(aw_mwcon_cells_t *t){'),
                  'static unsigned long frames_table,frames_edict,frames_none;\n',
                  cut(text, 'static int room_frame(long room,float shift[3]){')]
    parts += [cut(text, 'static void attach_map(void){'), cut(text, 'void AW_MwscriptRoomShift(float shift[3]){')]
    return '/* cut from aw_mwhost.c by tests/test_room_frame.py */\n' + ''.join(parts)


def script_file(path, with_cells=True):
    """The test's script file: its head, the BIND rows (ascending by reference), the CELN rows, the strings."""
    from mwscript import awms
    strings = []

    def string(s):
        if s not in strings:
            strings.append(s)
        return strings.index(s)
    binds = sorted((ref, flags, number, source) for _, number, _, _, rows, _ in ROOMS for ref, flags, source in rows)
    bind = b''.join(struct.pack('>IHH', ref, SCRIPT, flags) + struct.pack('>Hh', number, 0) + struct.pack('>iii', *source)
                    for ref, flags, number, source in binds)
    cells = sorted((awms.cell_hash(cell), cell, awms.CELL_ROOM, 0, number, name, offset)
                   for name, number, cell, offset, _, _ in ROOMS)
    cells.sort(key=lambda r: (r[0], awms.cell_fold(r[1])))
    celn, _ = awms.cell_sections(cells, [], string)
    blob = b''.join(s.encode('cp1252') + b'\0' for s in strings)
    head = 20
    path.write_bytes(struct.pack('>IIIII', head, len(binds), head + len(bind), len(cells) if with_cells else 0,
                                 head + len(bind) + len(celn)) + bind + celn + blob)


def maps_file(path, rooms):
    path.write_text(''.join('%s|%d|%s|%s\n' % (name, number, cell, ';'.join('%d %r %r %r' % ((ref,) + origin)
                                                                         for ref, origin in edicts))
                            for name, number, cell, edicts in rooms), encoding='ascii')


def run(with_cells=True, rooms=None):
    """{map: {'shift': (x, y, z), 'place': {ref: (x, y, z)}}} as the cut attach_map leaves them."""
    rooms = rooms or [(name, number, cell, edicts) for name, number, cell, _, _, edicts in ROOMS]
    with tempfile.TemporaryDirectory(prefix='amiwind-roomframe-') as tmp:
        tmp = Path(tmp)
        native.tree_project_version().generate_native(ROOT / 'VERSION', tmp)
        (tmp / 'room_frame_slice.c').write_text(
            host_slice((SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')), encoding='utf-8')
        script_file(tmp / 'script.bin', with_cells)
        maps_file(tmp / 'maps.txt', rooms)
        exe = tmp / 'check'
        cmd = [COMPILER, '-std=gnu89', '-O1', '-g', '-Wall', '-Wno-unused-function', '-Wno-unused-variable',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-include', str(ROOT / 'tests/aga_test_files.h'),
               '-I' + str(tmp), '-I' + str(SRC), str(ROOT / 'tests/aga_room_frame_test.c'), str(SRC / 'aw_mwconsole.c'),
               str(SRC / 'aw_debuguse.c'), '-lm', '-o', str(exe)]
        built = subprocess.run(cmd, capture_output=True, text=True)
        if built.returncode:
            raise AssertionError('the room attach does not build:\n' + built.stdout + built.stderr)
        done = subprocess.run([str(exe), str(tmp / 'script.bin'), str(tmp / 'maps.txt')], cwd=tmp, capture_output=True,
                              text=True, timeout=120)
    if done.returncode:
        raise AssertionError('the room attach stopped:\n' + done.stdout + done.stderr)
    out, now = {}, None
    for line in done.stdout.splitlines():
        word = line.split()
        if word[0] == 'map':
            now = out.setdefault(word[1], {'place': {}})
        elif word[0] == 'shift':
            now['shift'] = tuple(float(v) for v in word[2:5])
        elif word[0] == 'place':
            now['place'][int(word[1])] = tuple(float(v) for v in word[2:5])
    return out


def local(game, shift):
    return tuple(game[i] / 4.0 + shift[i] for i in range(3))


@unittest.skipUnless(COMPILER, 'a host C compiler is required')
class RoomFrameTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.out = run()

    def test_each_room_is_attached_in_its_own_frame(self):
        for name, number, cell, offset, _, _ in ROOMS:
            want = tuple(-v / 4.0 for v in offset)
            got = self.out[name]['shift']
            for i in range(3):
                self.assertAlmostEqual(got[i], want[i], delta=0.001,
                                       msg='%s (%s): frame %s, its recentring says %s' % (cell, name, got, want))

    def test_the_heart_ring_lies_on_the_entrance_floor_within_reach(self):
        ring = local(HEART_RING, self.out['ri71c3339d8b']['shift'])
        self.assertGreaterEqual(ring[2], ENTRANCE_FLOOR - 0.01,
                                'the Heart Ring is drawn at %.2f, under the entrance floor at %.1f' % (ring[2], ENTRANCE_FLOOR))
        far = sum((ring[i] - EYE[i]) ** 2 for i in range(3)) ** 0.5
        self.assertLessEqual(far, REACH, 'the Heart Ring is %.1f from the eye at a reach of %.0f' % (far, REACH))

    def test_the_census_table_dagger_stays_on_its_table(self):
        # the opening's room the maintainer plays: the dagger of ITEM-AIM-UNDER-OTHERS-69 is drawn where the room's own
        # edict of it stands, and less than 0.15 from where the edict frame drew it (the integer source positions of
        # the bindings), so whatever reached it still does
        shift = self.out['census']['shift']
        dagger = local(CENSUS_DAGGER, shift)
        edict = dict(ROOMS[1][5])[119577]
        source = dict((ref, s) for ref, _, s in ROOMS[1][4])[119577]
        before = local(CENSUS_DAGGER, tuple(edict[i] - source[i] / 4.0 for i in range(3)))
        for i in range(3):
            self.assertAlmostEqual(dagger[i], edict[i], delta=0.01)
        self.assertLess(sum((dagger[i] - before[i]) ** 2 for i in range(3)) ** 0.5, 0.15)

    def test_a_placement_of_a_recentred_room_lands_in_its_room(self):
        # Vivec, Redoran Temple Shrine: the shrine activator (241817, no edict) at its source / 4 less the recentring
        got = self.out['vri008']['place'][241817]
        want = (3847 / 4.0, 3638 / 4.0, (15930 - 16384) / 4.0)
        for i in range(3):
            self.assertAlmostEqual(got[i], want[i], delta=0.001, msg='the shrine at %s, its room says %s' % (got, want))

    def test_without_the_cell_table_or_the_cell_name_the_edict_still_tells_it(self):
        # an older script file (no CELN) or a room map without _aw_cell_id: the first scripted edict, as before
        cavern = ROOMS[0]
        anchored = tuple(cavern[5][0][1][i] - cavern[4][0][2][i] / 4.0 for i in range(3))
        out = run(with_cells=False)
        nameless = run(rooms=[(cavern[0], cavern[1], '-', cavern[5])])
        for got in (out['ri71c3339d8b']['shift'], nameless['ri71c3339d8b']['shift']):
            for i in range(3):
                self.assertAlmostEqual(got[i], anchored[i], delta=0.001)


if __name__ == '__main__':
    unittest.main()
