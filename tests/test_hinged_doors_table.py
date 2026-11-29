# SPDX-License-Identifier: GPL-3.0-only
"""The hinged door table (AW-20260928-12): tools/prepare_door_audio.py writes id1/hinged-doors.txt (AWHD1) for the
engine's ordinary hinged doors (engine/aga/src/aw_hinged_door.c). Synthetic master records only."""
from pathlib import Path
import re
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]

from prepare_door_audio import (HINGED_BASES, HINGED_KEY_POOL, HINGED_LOCKS, HINGED_NAME, HINGED_ROWS,  # noqa: E402
                                HINGED_MOVERS, HINGED_SOUNDS, door_locks, hinged_catalogue, hinged_text,
                                mover_catalogue, sample_name)


def sub(tag, data):
    return tag.encode() + struct.pack('<I', len(data)) + data


def record(tag, data):
    return tag.encode() + struct.pack('<III', len(data), 0, 0) + data


def z(text):
    return text.encode() + b'\0'


def door(identifier, name, open_sound='', close_sound='', script=''):
    data = sub('NAME', z(identifier)) + sub('MODL', z('d\\x.nif')) + sub('FNAM', z(name))
    if script:
        data += sub('SCRI', z(script))
    if open_sound:
        data += sub('SNAM', z(open_sound))
    if close_sound:
        data += sub('ANAM', z(close_sound))
    return record('DOOR', data)


def sound(identifier, source, volume=255):
    return record('SOUN', sub('NAME', z(identifier)) + sub('FNAM', z(source)) + sub('DATA', bytes((volume, 0, 255))))


def ref(number, identifier, *extra):
    data = sub('FRMR', struct.pack('<I', number)) + sub('NAME', z(identifier)) + sub('DATA', struct.pack('<6f', 1, 2, 3, 0, 0, 1.5))
    for tag, value in extra:
        data += sub(tag, value)
    return data


def cell(name, *refs):
    return record('CELL', sub('NAME', z(name)) + sub('DATA', struct.pack('<Iii', 1, 0, 0)) + b''.join(refs))


def master():
    raw = door('in_door', 'Door', 'Door Open', 'Door Close') + door('gate', 'Old Gate', 'Gate Open', '', script='gateScript')
    raw += door('load_door', 'Load', 'Door Open', 'Door Close') + door('unused', 'Unused', 'Missing Sound')
    raw += sound('Door Open', 'Fx\\door_open.wav', 204) + sound('Door Close', 'Fx\\door_close.wav', 102)
    raw += sound('Gate Open', 'Fx\\gate.wav') + sound('LockedDoor', 'Fx\\trans\\lockeddoor.wav')
    raw += cell('Town, Room',
                ref(30, 'in_door'),
                ref(10, 'in_door', ('FLTV', struct.pack('<i', 50))),
                ref(20, 'in_door', ('KNAM', z('key_room')), ('FLTV', struct.pack('<i', 0))),
                ref(40, 'gate', ('TNAM', z('poison'))),
                ref(50, 'load_door', ('DODT', struct.pack('<6f', 0, 0, 0, 0, 0, 0)), ('DNAM', z('Town'))),
                ref(60, 'in_door', ('DELE', struct.pack('<i', 0))),
                ref(70, 'some_static'))
    return raw


class HingedDoorTable(unittest.TestCase):
    def test_doors_without_destination_with_lock_key_trap_and_script(self):
        bases, rows, sounds = hinged_catalogue(master())
        self.assertEqual([r['reference'] for r in rows], [10, 20, 30, 40])	# load door, deleted, static: out
        self.assertEqual(sorted(bases), ['gate', 'in_door'])			# the unused record's sound is never asked
        by = {r['reference']: r for r in rows}
        self.assertEqual((by[10]['lock'], by[10]['key']), (50, ''))
        self.assertEqual((by[20]['lock'], by[20]['key']), (0, 'key_room'))
        self.assertEqual(by[40]['trap'], 'poison')
        self.assertEqual(by[30]['cell'], 'Town, Room')

    def test_table_text_follows_the_engine_format(self):
        bases, rows, sounds = hinged_catalogue(master())
        asked = []
        text = hinged_text(bases, rows, sounds, lambda source: (asked.append(source) or sample_name(source), 0.75))
        lines = text.splitlines()
        self.assertEqual(lines[0], 'AWHD1')
        self.assertTrue(text.endswith('\n') and '\r' not in text)
        samples = [l for l in lines if l.startswith('W ')]
        records = [l for l in lines if l.startswith('B ')]
        placed = [l for l in lines if l.startswith('D ')]
        # one sample per sound record, converted through the shared namer (door-sounds.txt uses the same names)
        self.assertEqual(sorted(asked), sorted(['Fx\\door_open.wav', 'Fx\\door_close.wav', 'Fx\\gate.wav',
                                                'Fx\\trans\\lockeddoor.wav']))
        for line in samples:
            path, volume, seconds = line.split()[1:]
            self.assertRegex(path, r'^doors/d[0-9a-f]{16}\.wav$')
            self.assertTrue(0 <= float(volume) <= 1 and float(seconds) == .75)
        self.assertIn('W %s 0.800000 0.750000' % sample_name('Fx\\door_open.wav'), lines)
        self.assertIn('W %s 0.400000 0.750000' % sample_name('Fx\\door_close.wav'), lines)
        # records in name order: gate (open only, no close), in_door
        self.assertEqual(records, ['B 0 -1 Old Gate', 'B 1 2 Door'])
        # placed doors ascending: base, lock level, flags (1 locked, 2 key, 4 trap, 8 script)
        self.assertEqual(placed, ['D 10 1 50 1', 'D 20 1 0 3', 'D 30 1 0 0', 'D 40 0 0 12'])
        self.assertEqual(lines[-1], 'L 3')
        # every index a row names exists before it (the engine drops the table otherwise)
        for line in records:
            for value in map(int, line.split()[1:3]):
                self.assertTrue(-1 <= value < len(samples))

    def test_lock_rows_for_load_doors_and_keyed_doors(self):
        # DEBUG-GOD-LOCKED-DOORS-51: K rows for every locked load door and every hinged door naming a key; U = sKeyUsed
        raw = master() + record('GMST', sub('NAME', z('sKeyUsed')) + sub('STRV', b'used to open lock'))
        raw += cell('Town',
                    ref(80, 'load_door', ('DODT', struct.pack('<6f', 0, 0, 0, 0, 0, 0)), ('FLTV', struct.pack('<i', 30))),
                    ref(90, 'load_door', ('DODT', struct.pack('<6f', 0, 0, 0, 0, 0, 0)), ('KNAM', z('key_Private Quarters'))),
                    ref(95, 'load_door', ('DODT', struct.pack('<6f', 0, 0, 0, 0, 0, 0)), ('FLTV', struct.pack('<i', 40)),
                        ('DELE', struct.pack('<i', 0))))
        bases, rows, sounds = hinged_catalogue(raw)
        locks, key_used = door_locks(raw, rows)
        self.assertEqual(key_used, 'used to open lock')
        # 50: an unlocked load door, 95: deleted, 10: a hinged door without a key (its D row has the lock): no K row
        self.assertEqual([(k['reference'], k['lock'], k['flags'], k['key']) for k in locks],
                         [(20, 0, 3, 'key_room'), (80, 30, 1, ''), (90, 0, 3, 'key_Private Quarters')])
        lines = hinged_text(bases, rows, sounds, lambda s: (sample_name(s), 1), locks, key_used).splitlines()
        self.assertEqual([l for l in lines if l[:2] in ('K ', 'U ')],
                         ['K 20 0 3 key_room', 'K 80 30 1', 'K 90 0 3 key_Private Quarters', 'U used to open lock'])
        source = (ROOT / 'engine/aga/src/aw_hinged_door.c').read_text(encoding='utf-8')
        defines = dict(re.findall(r'#define (HD_\w+) (\d+)', source))
        self.assertEqual((int(defines['HD_LOCKS']), int(defines['HD_KEY_POOL'])), (HINGED_LOCKS, HINGED_KEY_POOL))

    def test_bounds_and_name_length_are_the_engines(self):
        source = (ROOT / 'engine/aga/src/aw_hinged_door.c').read_text(encoding='utf-8')
        defines = dict(re.findall(r'#define (HD_\w+) (\d+)', source))
        self.assertEqual((int(defines['HD_ROWS']), int(defines['HD_BASES']), int(defines['HD_SOUNDS']),
                          int(defines['HD_NAME']) - 1), (HINGED_ROWS, HINGED_BASES, HINGED_SOUNDS, HINGED_NAME))
        raw = door('d', 'A' * 80 + '\x01', 'Door Open') + sound('Door Open', 'a.wav') + cell('Room', ref(1, 'd'))
        bases, rows, sounds = hinged_catalogue(raw)
        line = [l for l in hinged_text(bases, rows, sounds, lambda s: (sample_name(s), 1)).splitlines()
                if l.startswith('B ')][0]
        self.assertEqual(line, 'B 0 -1 ' + 'A' * HINGED_NAME)

    def test_scripted_movers_are_the_m_rows(self):
        # WORLD-BUTTONS-62: the Ghostgate's switch script moves the portcullis by name; a bar door's own script moves
        # itself; a lever that only rotates, an NPC and a hinged door are not rows; the engine's bound is the tool's
        def script(name, text):
            return record('SCPT', sub('SCHD', name.encode().ljust(32, b'\0') + bytes(20)) + sub('SCTX', text.encode()))
        def acti(identifier, script_name=''):
            data = sub('NAME', z(identifier)) + sub('MODL', z('x\\a.nif'))
            return record('ACTI', data + (sub('SCRI', z(script_name)) if script_name else b''))
        raw = master()
        raw += script('GG_OpenGate1', 'begin GG_OpenGate1\nif ( OnActivate == 1 )\n  ; "ex_gg_portcullis_01"->MoveWorld z 1\n'
                      'endif\n\t"ex_gg_portcullis_01"->MoveWorld z 70\n"ex_gg_portcullis_01"->SetAtStart\nend')
        raw += script('BarDoor', 'begin BarDoor\nif ( OnActivate == 1 )\nsetatstart\nendif\nRotate z 90\nend')
        # a sign that swings on its own (no OnActivate): its object is not a row (its cost per frame); a named
        # target that is not a placed record (an NPC) is not either
        raw += script('Lever', 'begin Lever\nRotate y 45\n"guard"->MoveWorld x 5\nend')
        raw += acti('ex_gg_portcullis_01') + acti('ex_gg_gateswitch_01', 'GG_OpenGate1') + acti('bar_door', 'BarDoor')
        raw += acti('lever', 'Lever')
        raw += cell('Ghostgate', ref(500, 'ex_gg_portcullis_01'), ref(400, 'ex_gg_portcullis_01'), ref(501, 'ex_gg_gateswitch_01'),
                    ref(502, 'bar_door'), ref(503, 'lever'), ref(504, 'guard'), ref(505, 'bar_door', ('DELE', struct.pack('<i', 0))))
        bases, rows, sounds = hinged_catalogue(raw)
        refs, moved = mover_catalogue(raw, {r['reference'] for r in rows} | {502})
        self.assertEqual(refs, [400, 500])
        self.assertEqual(moved, {'bar_door': ['bardoor'], 'ex_gg_portcullis_01': ['gg_opengate1']})
        lines = hinged_text(bases, rows, sounds, lambda s: (sample_name(s), 1), movers=[500, 400]).splitlines()
        self.assertEqual(lines[-2:], ['M 400', 'M 500'])
        source = (ROOT / 'engine/aga/src/aw_hinged_door.c').read_text(encoding='utf-8')
        self.assertEqual(int(dict(re.findall(r'#define (HD_\w+) (\d+)', source))['HD_MOVERS']), HINGED_MOVERS)

    def test_a_crate_that_floats_on_the_water_is_an_m_row(self):
        # MWSCRIPT-WATER-LEVEL-STATIC-67: a script that moves its own object to the water level a crank raises (the
        # Forgotten Sewer's floating crates: SetPos by GetWaterLevel, no OnActivate) makes its object a row; a script
        # that moves its object on its own with no water and no use (a swinging sign) still does not
        def script(name, text):
            return record('SCPT', sub('SCHD', name.encode().ljust(32, b'\0') + bytes(20)) + sub('SCTX', text.encode()))
        def cont(identifier, script_name):
            return record('CONT', sub('NAME', z(identifier)) + sub('MODL', z('x\\c.nif')) + sub('SCRI', z(script_name)))
        raw = master()
        raw += script('FloatOnWater', 'begin FloatOnWater\nfloat level\nset level to GetWaterLevel\n'
                      'if ( level > ( GetStartingPos z ) )\n\tSetPos z level\nendif\nend')
        raw += script('SwingSign', 'begin SwingSign\nRotate x 5\nend')
        raw += cont('crate_float', 'FloatOnWater') + cont('sign_swing', 'SwingSign')
        raw += cell('Sewer', ref(700, 'crate_float'), ref(701, 'crate_float'), ref(702, 'sign_swing'))
        refs, moved = mover_catalogue(raw)
        self.assertEqual(refs, [700, 701])
        self.assertEqual(moved, {'crate_float': ['floatonwater']})

    def test_trapped_doors_and_containers_are_the_t_rows(self):
        # TRAPS-WHEN-OPENED-63: every placed door (hinged or load) and container naming a trap spell; a deleted one,
        # a static and a trapless one are not rows; the engine's bounds are the tool's
        from prepare_door_audio import HINGED_TRAPS, HINGED_TRAP_POOL, HINGED_TRAP_SPELLS, trap_catalogue
        raw = master() + record('CONT', sub('NAME', z('chest')) + sub('MODL', z('c\\x.nif')))
        raw += cell('Tomb',
                    ref(90, 'chest', ('TNAM', z('trap_fire00'))),
                    ref(91, 'chest'),
                    ref(92, 'chest', ('TNAM', z('trap_fire00')), ('DELE', struct.pack('<i', 0))),
                    ref(55, 'load_door', ('DODT', struct.pack('<6f', 0, 0, 0, 0, 0, 0)), ('TNAM', z('dread curse: health'))),
                    ref(93, 'some_static', ('TNAM', z('trap_fire00'))))
        traps = trap_catalogue(raw)
        self.assertEqual(traps, [(40, 'poison'), (55, 'dread curse: health'), (90, 'trap_fire00')])
        bases, rows, sounds = hinged_catalogue(raw)
        lines = hinged_text(bases, rows, sounds, lambda s: (sample_name(s), 1), traps=reversed(traps)).splitlines()
        self.assertEqual(lines[-3:], ['T 40 poison', 'T 55 dread curse: health', 'T 90 trap_fire00'])
        source = (ROOT / 'engine/aga/src/aw_hinged_door.c').read_text(encoding='utf-8')
        defines = dict(re.findall(r'#define (HD_\w+) (\d+)', source))
        self.assertEqual((int(defines['HD_TRAPS']), int(defines['HD_TRAP_SPELLS']), int(defines['HD_TRAP_POOL'])),
                         (HINGED_TRAPS, HINGED_TRAP_SPELLS, HINGED_TRAP_POOL))

    def test_an_expansion_container_trap_is_keyed_by_its_stable_id(self):
        # REF-IDENTITY-MERGED-MASTER-66: the merged master numbers an expansion's reference master index * 2**22 + its
        # own number; the engine looks a container's trap up by its use-table reference, the stable id (index * 2**20 +
        # number), and a door's by the number its door rows and maps carry (the merged one)
        from prepare_door_audio import trap_catalogue
        tribunal = 1 << 22
        raw = master() + record('CONT', sub('NAME', z('chest')) + sub('MODL', z('c\\x.nif')))
        raw += cell('Hall of Winds',
                    ref(90, 'chest', ('TNAM', z('trap_fire00'))),
                    ref(tribunal + 23219, 'chest', ('TNAM', z('trap_fire00'))),
                    ref(tribunal + 55, 'load_door', ('DODT', struct.pack('<6f', 0, 0, 0, 0, 0, 0)),
                        ('TNAM', z('dread curse: health'))))
        self.assertEqual(trap_catalogue(raw), [(40, 'poison'), (90, 'trap_fire00'), ((1 << 20) + 23219, 'trap_fire00'),
                                               (tribunal + 55, 'dread curse: health')])

    def test_the_base_game_trap_rows_do_not_move(self):
        # the control: with the base game alone every key is the reference's own number, as before
        from prepare_door_audio import trap_catalogue
        raw = master() + record('CONT', sub('NAME', z('chest')) + sub('MODL', z('c\\x.nif')))
        raw += cell('Tomb', ref(90, 'chest', ('TNAM', z('trap_fire00'))),
                    ref(55, 'load_door', ('DODT', struct.pack('<6f', 0, 0, 0, 0, 0, 0)), ('TNAM', z('x'))))
        self.assertEqual([n for n, _ in trap_catalogue(raw)], [40, 55, 90])

    def test_locked_or_trapped_doors_owners_are_the_o_rows(self):
        # LOCKPICK-OPEN-67: a locked (level or key) or trapped door with an owner (ANAM, faction 0) or else an owning
        # faction (CNAM, faction 1) is an O row: whom a pick, a probe or Open on it trespasses against; an unlocked
        # owned door, a deleted one and a container are not; the engine's bounds are the tool's
        from prepare_door_audio import HINGED_OWNERS, HINGED_OWNER_POOL, door_owners
        raw = master() + record('CONT', sub('NAME', z('chest')) + sub('MODL', z('c\\x.nif')))
        raw += cell('Balmora',
                    ref(301, 'in_door', ('FLTV', struct.pack('<i', 30)), ('ANAM', z('Nine-Toes'))),
                    ref(302, 'load_door', ('DODT', struct.pack('<6f', 0, 0, 0, 0, 0, 0)), ('KNAM', z('key_x')),
                        ('CNAM', z('Thieves Guild'))),
                    ref(303, 'in_door', ('TNAM', z('trap_fire00')), ('ANAM', z('nine-toes')), ('CNAM', z('x'))),
                    ref(304, 'in_door', ('ANAM', z('Unlocked Owner'))),
                    ref(305, 'in_door', ('FLTV', struct.pack('<i', 30)), ('ANAM', z('gone')), ('DELE', struct.pack('<i', 0))),
                    ref(306, 'chest', ('FLTV', struct.pack('<i', 30)), ('ANAM', z('a chest owner'))),
                    ref(307, 'in_door', ('FLTV', struct.pack('<i', 30))))
        owners = door_owners(raw)
        self.assertEqual(owners, [(301, 0, 'nine-toes'), (302, 1, 'thieves guild'), (303, 0, 'nine-toes')])
        bases, rows, sounds = hinged_catalogue(raw)
        lines = hinged_text(bases, rows, sounds, lambda s: (sample_name(s), 1), owners=reversed(owners)).splitlines()
        self.assertEqual(lines[-3:], ['O 301 0 nine-toes', 'O 302 1 thieves guild', 'O 303 0 nine-toes'])
        source = (ROOT / 'engine/aga/src/aw_hinged_door.c').read_text(encoding='utf-8')
        defines = dict(re.findall(r'#define (HD_\w+) (\d+)', source))
        self.assertEqual((int(defines['HD_OWNERS']), int(defines['HD_OWNER_POOL'])), (HINGED_OWNERS, HINGED_OWNER_POOL))

    def test_a_missing_authored_sound_stops_the_build(self):
        raw = door('d', 'Door', 'Nowhere') + cell('Room', ref(1, 'd'))
        with self.assertRaises(ValueError):
            hinged_catalogue(raw)

    def test_the_release_ships_the_table(self):
        import json
        features = json.loads((ROOT / 'config/release-features.json').read_text(encoding='utf-8'))
        patterns = [p for f in (features if isinstance(features, list) else features.get('features', []))
                    if 'door-audio' in f.get('steps', []) for p in f.get('patterns', [])]
        self.assertIn('id1/hinged-doors.txt', patterns)


if __name__ == '__main__':
    unittest.main()
