# SPDX-License-Identifier: GPL-3.0-only
"""The weathers' sounds for the engine (WEATHER-SOUNDS-MISSING-68, v0.0.70): the WSND section of id1/mwscript.awm.

Rule from OpenMW 0.53 (read, not copied): files/data-mw/scripts/omw/esmfallbacks.lua generateDefaultWeathers takes each
weather's sounds from the settings Morrowind.ini gives: Weather_<Name>_Ambient_Loop_Sound_ID ("None": none), for a
weather Using Precip its Weather_<Name>_Rain_Loop_Sound_ID ("rain" when it gives none, "None": none), and
Weather_<Name>_Thunder_Sound_ID_0 to _3; apps/openmw/mwworld/weather.cpp plays the ambient and the rain loop of the
weather in effect and, at a strike, one of the four thunders (the engine's rules: aw_weather.h). The ids here are the
[Weather NAME] lines of Morrowind.ini as the game ships it (the GOTY edition's file, checked by
tests/test_weather_sounds.py against the game data when it is at hand): the repo's default, as the builder's other
Morrowind.ini values are (tools/prepare_world_ui.py WEATHER_FALLBACK); the staged inputs carry no Morrowind.ini.

WSND: one row of 12 bytes a weather, in the weathers' order (Clear .. Blizzard, a region record's WEAT order): u16 the
SNDS row of its ambient loop, of its rain loop, of its four thunders (0 the nearest .. 3 the farthest), 0xFFFF none (no
such sound, or one without a converted file: the media catalogue's reason is in the stage report). Resident: the engine
reads a weather's row when its sounds start (aw_mwvm.c AW_MwvmWeatherSound). An older file has none: no weather sound.
"""
import struct

WEATHERS = ('Clear', 'Cloudy', 'Foggy', 'Overcast', 'Rain', 'Thunderstorm', 'Ashstorm', 'Blight', 'Snow', 'Blizzard')
COLUMNS = ('ambient', 'rain', 'thunder0', 'thunder1', 'thunder2', 'thunder3')
NONE = 0xFFFF
ROW_BYTES = 12
# Morrowind.ini as it ships: [Weather NAME] Ambient Loop Sound ID (None for the others), Rain Loop Sound ID (the two
# weathers Using Precip=1), Thunder Sound ID 0 to 3 (the thunderstorm alone)
SHIPPED = {
    'Rain': {'rain': 'Rain'},
    'Thunderstorm': {'rain': 'rain heavy', 'thunder0': 'Thunder0', 'thunder1': 'Thunder1', 'thunder2': 'Thunder2',
                     'thunder3': 'Thunder3'},
    'Ashstorm': {'ambient': 'ashstorm'},
    'Blight': {'ambient': 'Blight'},
    'Blizzard': {'ambient': 'BM Blizzard'},
}


def weather_sound_rows(program, settings=SHIPPED):
    """The ten weathers' rows: [[SNDS row or NONE] x 6] in WEATHERS order, each sound interned in PROGRAM's sound table
    (program.sound, as a script's sound is), and a report {'sounds': {weather: {column: id}}, 'not_mapped': [ids]} (a
    sound with no converted file stays NONE; program.unresolved names its reason)."""
    rows, report = [], {'sounds': {}, 'not_mapped': []}
    for name in WEATHERS:
        ids = settings.get(name, {})
        row = []
        for column in COLUMNS:
            ident = ids.get(column)
            if not ident:
                row.append(NONE)
                continue
            index = program.sound(ident, '(the weather %s)' % name)
            if program.sounds.rows[index].get('resolved'):
                row.append(index)
                report['sounds'].setdefault(name, {})[column] = ident
            else:
                row.append(NONE)
                report['not_mapped'].append(ident)
        rows.append(row)
    return rows, report


def weather_sound_section(rows):
    """(bytes, rows) of WSND: ROWS as weather_sound_rows gives them (checked: ten rows of six)."""
    if rows and (len(rows) != len(WEATHERS) or any(len(r) != len(COLUMNS) for r in rows)):
        raise ValueError('WSND needs one row of %d sounds for each of the %d weathers' % (len(COLUMNS), len(WEATHERS)))
    if any(not 0 <= v <= NONE for r in rows for v in r):
        raise ValueError('WSND row out of range')
    return b''.join(struct.pack('>6H', *r) for r in rows), len(rows)
