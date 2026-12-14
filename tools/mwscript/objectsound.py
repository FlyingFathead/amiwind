# SPDX-License-Identifier: GPL-3.0-only
"""The animated objects' own sounds (ACTIVATOR-OWN-SOUND-SILENT-70, v0.0.70): the OSND section of id1/mwscript.awm.

Rule from OpenMW 0.53 (read, not copied): an activator, a container, a door and a light are drawn with their model's
own keyframes (apps/openmw/mwclass useAnim; the keyframe file is the model's x<name>.kf, components/misc/
resourcehelpers.cpp correctActorModelPath) and get a character controller whose idle state plays the group 'idle'
from its start key to its stop key with no end of loops (apps/openmw/mwmechanics/character.cpp: a non-actor's
controller takes CharState_Idle, refreshIdleAnims plays it). Every text key of the group fires as it passes
(handleTextKey): 'sound: ID' plays the SOUN record ID once at the object, playSound3D at volume 1 (the record's volume
through OpenMW's curve, its hearing distances). So a silt strider calls twice in each 26.6 s of its idle (the
whale-like call of the ports: the activator record has no sound field of its own, its call is its animation's), and
a spike trap of the Clockwork City clatters four times in its 2.5 s. An activator's 'soundgen: KIND' key would play a
sound generator (activator.cpp getSoundIdFromSndGen); no idle group of the three masters has one (scan refuses it).

SHIPPED: the idle sound keys of the three masters' animated object models, read from their keyframe files (scan;
tests/test_object_sounds.py compares it with the game data when it is at hand): the model (its MODL as the asset paths
are keyed: forward slashes, lower case) -> (the idle group's length, ((the key's time after the group's start, the
SOUN id), ...)), seconds. Counted on 29 November 2026: 181 such records have an own keyframe file, 6 have sound keys
in their idle group, on these 4 models. The repo's default, as the weathers' sound ids are (weathersound.py): the
script stage's staged inputs carry no keyframe files.

OSND: 28 bytes a sound key of a placed object (object_sounds): an LSND row with the sound's SNDS row in the script's
place, then the idle group's length and the key's time after its start in hundredths of a second: u32 reference u16
sound u16 flags (1 a room, 16 a presented district's place) i16 cell x (or u16 the room's stable number) i16 cell y
i32 x y z (game units) u16 period u16 offset. Sorted as LSND (compiler.light_sound_order), then by the key's time:
the engine reads an outdoor map's outdoor rows and a room's own rows found by a binary search, at the map change
(aw_mwhost.c attach_object_sounds), and each becomes a timed one-shot of the area sounds (aw_arealoop.h
AW_AreaLoopPulse): the six-sound budget, OpenMW's curve and falloff, never one of the eight entity channels. On disk,
optional (an older file: no object sounds).
"""
import struct

from .gamedata import ANIMATED

SHIPPED = {
    'r/siltstrider.nif': (26.6, ((6.533, 'Silt_1'), (13.2, 'Silt_2'))),
    'i/act_sotha_spikes.nif': (2.5, ((0.0, 'sothaspikes'), (0.5, 'sothaspikes'), (1.0, 'sothaspikes'),
                                     (1.5, 'sothaspikes'))),
    'were_morph.nif': (2.0, ((0.133, 'werehowl'),)),
    'were_morph01.nif': (2.0, ((0.133, 'werehowl'),)),
}
ROW_BYTES = 28
CENTIS = 100


def centis(seconds):
    """Hundredths of a second, as OSND keeps a time (u16)."""
    value = int(round(seconds * CENTIS))
    if not 0 <= value <= 0xFFFF:
        raise ValueError('a time of %r s does not fit OSND' % seconds)
    return value


def object_sound_order(row):
    """The OSND rows' order: LSND's (outdoors first, then the rooms by number; by reference), then the key's time."""
    from .compiler import light_sound_order
    return light_sound_order(row) + (row['offset'],)


def object_sounds(program, addons=(), shipped=SHIPPED):
    """One row per sound key of every placed activator, container, door and light whose model is in SHIPPED, of
    Morrowind.esm and of the ADDONS whose world the image carries (as compiler.light_sounds takes them): [{'reference',
    'sound' (the SNDS row, interned here), 'flags' (BIND_INTERIOR, BIND_PRESENTED), 'cell' (the room's stable number,
    or (x, y)), 'position' (source units), 'period', 'offset' (hundredths of a second), 'id'}] in object_sound_order.
    A key whose sound has no converted file is left out (the media catalogue's reason is in the stage report).
    Returns (rows, counts)."""
    from .compiler import BIND_INTERIOR, BIND_PRESENTED, presented_spot
    data = program.data
    models = getattr(data, 'object_models', None) or {}
    wanted = {m.casefold() for m in addons}
    placed = list(getattr(data, '_placed_mw', ()) or ()) + [
        r for r in getattr(data, '_placed_addon', ()) or () if r['master'].casefold() in wanted]
    rows, counts = [], {}
    for ref in placed:
        model = models.get(ref['id'].casefold())
        schedule = shipped.get(model) if model else None
        if schedule is None:
            continue
        period, keys = schedule
        flags = BIND_INTERIOR if ref['interior'] else 0
        position = ref['position']
        moved = presented_spot(program, ref)
        if moved is not None:
            flags |= BIND_PRESENTED
            position = moved
        made = 0
        for at, sound_id in keys:
            index = program.sound(sound_id, '(the object %s)' % ref['id'])
            if not program.sounds.rows[index].get('resolved'):
                counts['keys_not_mapped'] = counts.get('keys_not_mapped', 0) + 1
                continue
            rows.append({'reference': ref['reference'], 'sound': index, 'flags': flags,
                         'cell': data.interior_numbers.get(ref['cell'].casefold(), 0) if ref['interior']
                         else tuple(ref['cell']),
                         'position': [int(round(v)) for v in position], 'period': centis(period),
                         'offset': centis(at), 'id': ref['id']})
            made += 1
        if made:
            where = 'rooms' if ref['interior'] and moved is None else 'outdoors'
            counts[where] = counts.get(where, 0) + 1
    rows.sort(key=object_sound_order)
    return rows, counts


def object_sound_section(rows):
    """(bytes, rows) of OSND: ROWS as object_sounds gives them, in their order (checked)."""
    keys = [object_sound_order(r) for r in rows]
    if keys != sorted(keys):
        raise ValueError('OSND rows are not in object_sound_order')
    out = bytearray()
    for r in rows:
        if not 0 < r['period'] <= 0xFFFF or not 0 <= r['offset'] < r['period']:
            raise ValueError('OSND row %r: the key must lie inside its group' % r.get('id'))
        if isinstance(r['cell'], tuple):
            cx, cy = r['cell']
            cell = struct.pack('>hh', max(-32768, min(32767, cx)), max(-32768, min(32767, cy)))
        else:
            cell = struct.pack('>Hh', r['cell'], 0)
        out += struct.pack('>IHH', r['reference'], r['sound'], r['flags']) + cell + \
            struct.pack('>iiiHH', *r['position'], r['period'], r['offset'])
    return bytes(out), len(rows)


def idle_schedule(keys):
    """(period, ((offset, sound id), ...)) of a keyframe file's text keys [(time, line)] (lines lower case, as
    creature_pose.load_kf reads them): the idle group's window and its 'sound:' keys, times in seconds to the
    millisecond; None when the file has no idle group or no sound key in it. A 'soundgen:' key there is refused (the
    three masters have none: a data that has one needs the sound generators' rule first)."""
    start = stop = None
    for t, line in keys:
        if line == 'idle: start' and start is None:
            start = t
        elif line == 'idle: stop' and start is not None and stop is None:
            stop = t
    if start is None or stop is None or not stop > start:
        return None
    out = []
    for t, line in keys:
        if not start <= t <= stop:
            continue
        if line.startswith('soundgen:'):
            raise ValueError('an idle group with a soundgen key (%s): not handled' % line)
        if line.startswith('sound:'):
            out.append((round(t - start, 3), line.split(':', 1)[1].strip()))
    return (round(stop - start, 3), tuple(out)) if out else None


def scan(read, models):
    """{model: idle_schedule} of MODELS (the animated objects' MODL paths) whose own keyframe file has idle sound keys.
    READ(path) returns an asset's bytes or raises (the game's loose files first, then its archives, the last archive
    winning). Needs the NIF reader (pyffi): run where the game data is, never in the build's stage."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from creature_pose import actor_files, load_kf
    from prepare_scenery import nif_reader
    N = nif_reader()
    out = {}
    for model in sorted(set(models)):
        if not model:
            continue
        _, kf = actor_files(read, model)
        if not kf:
            continue
        schedule = idle_schedule(load_kf(N, read(kf), kf)['keys'])
        if schedule:
            out[model] = schedule
    return out


# HEART-OF-LORKHAN-LOOK-62: the 'sound: ID' keys of the scripted actors' own animation groups, played when a script's
# PlayGroup passes them (OpenMW 0.53 character.cpp handleTextKey; the engine's aw_animkit.c over_sounds finds the
# SNDS row by its id, aw_mwhost.c AW_MwscriptKeySound). No script names these sounds, so the compiler interns them
# here, as it does the weathers' (weathersound.py). Read from r/xheart_akulakhan.kf (5 December 2026): hearthit1 at
# idle2's start (4.333 s), hearthit2 at idle3's (8.667 s), hearthit3 at idle4's (13.0 s), hearthit4 at idle5's (17.333 s)
# and heartdead at death1's (21.667 s), the Heart of Lorkhan's.
ACTOR_KEY_SOUNDS = ('hearthit1', 'hearthit2', 'hearthit3', 'hearthit4', 'heartdead')
# PLAYER-LIGHT-WATER-SOUND-73: the sounds the engine itself plays by their SOUN id, which no script and no record field
# names, interned likewise so the engine finds the row by its id (aw_mwhost.c AW_MwscriptKeySound). 'Torch Out'
# (Fx\envrn\trch_out.wav, Morrowind.esm): the player's held light put out by the water (OpenMW 0.53
# mwmechanics/actors.cpp updateEquippedLight 1137-1146: playSound "torch out" for the player only; read, not copied).
# SOUND PARITY (DBG-WINDOW-TARGETS-73): the inventory window's sounds (aw_inventory.c AW_InventoryItemSound, aw_worldui.c
# inventory_sound, played by aw_mwhost.c ui_sound): every item kind's up and down sound as OpenMW 0.51 names them
# (mwclass/<kind>.cpp getUpSoundId and getDownSoundId; the weapon types' mwworld/store.cpp 896-922), equipping (up),
# taking off (down) and a drop (up, then down), and the buttons' Menu Click (mwinput/mousemanager.cpp 178-185). Each is a
# Morrowind.esm SOUN record with a file under Fx\item (Menu Click: Fx\menu click.wav).
INVENTORY_SOUNDS = tuple('Item %s %s' % (kind, way) for kind in (
    'Weapon Shortblade', 'Weapon Longblade', 'Weapon Blunt', 'Weapon Spear', 'Weapon Bow', 'Weapon Crossbow', 'Ammo',
    'Armor Light', 'Armor Medium', 'Armor Heavy', 'Clothes', 'Ring', 'Gold', 'Misc', 'Book', 'Potion', 'Ingredient',
    'Apparatus', 'Lockpick', 'Probe', 'Repair') for way in ('Up', 'Down')) + ('Menu Click',)
# WEREWOLF-PLAYER-NO-ATTACK-73: the werewolf's own sounds, every Bloodmoon SOUN record whose id starts with one of the
# four prefixes the original asks for (OpenMW 0.51, read not copied: mwworld/store.cpp searchRandom 152-170 picks one at
# random among the ids that start with the prefix): WolfEquip when the claws are readied (mwmechanics/character.cpp
# 1483-1491), WolfSwing in place of the weapon swish (character.cpp playSwishSound 3068-3087), WolfHit on the victim of a
# landed claw blow (mwmechanics/combat.cpp getHandToHandDamage 516-523) and WolfRun, looped while the player runs with
# the claws put away (character.cpp 2516-2544). Played by aw_mwhost.c wolf_sound by prefix; a build without Bloodmoon
# has none of them, and the engine then plays the weapon swish and nothing else, as the original does without the records.
WEREWOLF_SOUNDS = (tuple('WolfEquip%d' % n for n in range(1, 6)) + ('WolfSwing',) +
                   tuple('WolfSwing%d' % n for n in range(1, 4)) + tuple('WolfHit%d' % n for n in range(1, 4)) +
                   ('WolfRun',))
ENGINE_SOUNDS = ('torch out',) + INVENTORY_SOUNDS + WEREWOLF_SOUNDS


def actor_key_sounds(program, ids=ACTOR_KEY_SOUNDS):
    """Intern IDS in PROGRAM's sound table (program.sound, as a script's sound is): {'sounds': [ids with a converted
    file], 'not_mapped': [ids without]} (program.unresolved names the reason)."""
    report = {'sounds': [], 'not_mapped': []}
    for ident in ids:
        index = program.sound(ident, '(an actor\'s animation key)')
        report['sounds' if program.sounds.rows[index].get('resolved') else 'not_mapped'].append(ident)
    return report


__all__ = ['ANIMATED', 'SHIPPED', 'ROW_BYTES', 'ACTOR_KEY_SOUNDS', 'INVENTORY_SOUNDS', 'ENGINE_SOUNDS', 'centis',
           'object_sound_order',
           'object_sounds', 'object_sound_section', 'idle_schedule', 'scan', 'actor_key_sounds']
