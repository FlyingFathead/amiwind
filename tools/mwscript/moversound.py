# SPDX-License-Identifier: GPL-3.0-only
"""The animated objects' sound keys (ENDGAME-CHAMBER-COLLAPSE-63): the sounds a CHIM room's animated object plays as
its group's track passes them (the collapse of Akulakhan's Chamber: endboom1 to endboom4 on Akulakhan's Death1,
ropebridge on the rope bridge's), interned in SNDS so the engine finds them by name (aw_mwhost.c AW_MwscriptSoundAt,
called by aw_trackplay.c).

Rule from OpenMW 0.53 (read, not copied): an object's group text key 'sound: ID' plays the SOUN record ID once at the
object as the group passes it (apps/openmw/mwmechanics/character.cpp handleTextKey, playSound3D), whichever group it
is. The ids are config/object-movers.json's 'sounds' lists; the CHIM room stage refuses a list that differs from the
keyframe file's keys (tools/object_movers.py check_sounds), so the script stage needs no keyframe file.
"""
import json
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[2] / 'config' / 'object-movers.json'


def mover_sound_ids(path=CONFIG):
    """[(sound id, the object's model)] of every listed object's 'sounds', in the list's order (an id once)."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    out, seen = [], set()
    for model, row in data.get('objects', {}).items():
        for sound_id in row.get('sounds') or ():
            if sound_id.casefold() not in seen:
                seen.add(sound_id.casefold())
                out.append((sound_id, model))
    return out


def intern_mover_sounds(program, path=CONFIG):
    """Interns every listed sound in PROGRAM's SNDS (program.sound). Returns the stage report's part: {'sounds' (the
    ids interned with a converted file), 'not_mapped' [{'name', 'reason'}]}."""
    report = {'sounds': [], 'not_mapped': []}
    for sound_id, model in mover_sound_ids(path):
        index = program.sound(sound_id, '(the animated object %s)' % model)
        row = program.sounds.rows[index]
        if row.get('resolved'):
            report['sounds'].append(sound_id)
        else:
            report['not_mapped'].append({'name': sound_id, 'reason': row.get('reason')})
    return report


__all__ = ['CONFIG', 'mover_sound_ids', 'intern_mover_sounds']
