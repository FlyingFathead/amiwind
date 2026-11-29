# SPDX-License-Identifier: GPL-3.0-only
"""The regions' random sounds (REGION-AMBIENT-SOUNDS-SILENT-70, v0.0.70): the RSND section of id1/mwscript.awm.

Rule from OpenMW 0.53 (read, not copied): outdoors (an exterior cell, or a room that behaves as one) and while no region
sound plays, the time runs; when it reaches the wait, a new wait is drawn between the minimum and the maximum time
between environmental sounds and the list of the player's cell's region is walked in its order: the first sound whose
roll 0..99 is under its chance plays once, with no place, at its record's volume; when none passes there is silence
until the next roll (apps/openmw/mwsound/regionsoundselector.cpp getNextRandom; soundmanagerimp.cpp updateRegionSound:
not in a room, never a second one while one plays). The times are Morrowind.ini's [Weather] lines as the game ships
them (Minimum Time Between Environmental Sounds=1.0, Maximum ...=5.0; OpenMW's fallbacks
Weather_Minimum/Maximum_Time_Between_Environmental_Sounds), MIN_SECONDS and MAX_SECONDS here, the engine's
AW_REGIONSND_MIN and AW_REGIONSND_MAX (engine/aga/src/aw_regionsnd.h; tests/test_region_sounds.py keeps them equal).
The engine plays the sounds as 2D one-shots of the area sounds (aw_regionsnd.c on aw_arealoop.c's route: the six-sound
budget, never one of the eight entity channels, so never a voice cut).

The lists are the REGN records' SNAM (a 32-byte sound id, a 1-byte chance), the last master's record of a region
winning (gamedata.region_sounds). Counted on 29 November 2026: 16 regions of the three masters (Thirsk has no list),
172 sounds in the lists, 42 different ones.

RSND: 6 bytes a sound of a region's list: u16 the region's catalogue index (the RGNS row, gamedata.region_catalogue:
the index the engine's per-cell region lookup gives), u16 the sound's SNDS row (0xFFFF: no converted file; the row
stays, so the walk's odds stay the original's and that sound is silence), u8 the chance (0..100), u8 0. Sorted by the
region, then in the record's order. Resident, optional (an older file: no region sound).
"""
import struct

from .gamedata import region_catalogue

NONE = 0xFFFF
ROW_BYTES = 6
MIN_SECONDS = 1.0
MAX_SECONDS = 5.0


def region_sound_rows(program):
    """[(region index, SNDS row or NONE, chance)] in the region catalogue's order, each list in its record's order, each
    sound interned in PROGRAM's sound table (program.sound, as a script's sound is); and a report {'regions': regions
    with a list, 'rows', 'sounds': different sounds, 'not_mapped': [ids without a converted file]}."""
    data = program.data
    lists = getattr(data, 'region_sounds', None) or {}
    rows, report = [], {'regions': 0, 'rows': 0, 'sounds': 0, 'not_mapped': []}
    seen = set()
    for index, ident in enumerate(region_catalogue(data)):
        entries = lists.get(ident, [])
        if entries:
            report['regions'] += 1
        for sound_id, chance in entries:
            row = program.sound(sound_id, '(the region %s)' % ident)
            seen.add(sound_id.casefold())
            if not program.sounds.rows[row].get('resolved'):
                if sound_id not in report['not_mapped']:
                    report['not_mapped'].append(sound_id)
                row = NONE
            rows.append((index, row, max(0, min(100, int(chance)))))
    report['rows'] = len(rows)
    report['sounds'] = len(seen)
    return rows, report


def region_sound_section(rows):
    """(bytes, rows) of RSND: ROWS as region_sound_rows gives them (checked: sorted by region, in range)."""
    if [r[0] for r in rows] != sorted(r[0] for r in rows):
        raise ValueError('RSND rows are not sorted by region')
    out = bytearray()
    for region, sound, chance in rows:
        if not 0 <= region < NONE or not 0 <= sound <= NONE or not 0 <= chance <= 100:
            raise ValueError('RSND row out of range: %r' % ((region, sound, chance),))
        out += struct.pack('>HHBB', region, sound, chance, 0)
    return bytes(out), len(rows)
