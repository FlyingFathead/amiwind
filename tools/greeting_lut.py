#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The NPC voice and greeting table (AWGL2, id1/npc-voices.lut): every NPC record's voice lines and conversation
greeting, resolved at build time as far as the game's rules are static, for the engine to look up by record
(NPC-GREETINGS-LIBRARY-MUTE-48; docs/NPC_VOICE_TABLE.md). The creatures that have lines get rows too, by a creature's
rule (CreatureContext; DIALOGUE-CREATURE-SPEAKERS-66).

For every NPC record of Morrowind.esm and every Voice topic of the data (Hello, Idle, Intruder, Thief, Hit, Attack,
Flee, and any other) plus the conversation greeting (the Greeting 0-9 topics in OpenMW's order), each INFO record
is compiled for each NPC with the filter the town residents' conversation greeting uses (mwad.dialogue.Context,
the rule of OpenMW's mwdialogue/filter.cpp): the tests that only read the speaker's record (actor id, race, class,
faction and rank, sex, NotId/NotRace/NotClass/NotFaction, level, reputation, Hello/Fight/Flee/Alarm settings, script locals declared or
not, the cell when the NPC is placed in one cell only) are decided here; an INFO that fails one is never a
candidate for that NPC. What can change while the game runs (globals, journal, items, the dead, the player's state
and faction, the speaker's health and disposition, Random100, the cell otherwise) is compiled into fixed 8-byte
condition records the engine evaluates at greet time (engine/aga/src/aw_glut.c).

Sharing (an inverted index): an entry is one INFO as some NPCs see it (its text with the speaker's defines filled,
its sound, its run-time conditions); its audience is the set of NPCs that see it so. The entries of a topic with
the same audience form one list, in the original's order, cut after its first entry without a run-time condition
(nothing after it can ever be said: first match, OpenMW Filter::search). An NPC's candidates for a topic are the
merge, in the original's order, of the few lists whose audience holds it (a list set); the engine walks that merge
and stops at the first entry whose conditions hold. Equal list sets, topic vectors (an NPC row's set), texts and
sounds are stored once. A sound is the converted voice file's pool name, sound/pool/a<16 hex>.wav, the media
catalogue's own (tools/prepare_media_assets.py sound_output): no voice is converted or stored again.

  python3 tools/greeting_lut.py --data-files DIR --out npc-voices.lut [--report report.json] [--jobs N]
"""
import argparse
import hashlib
import json
import struct
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tools', ROOT / 'src'):
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))

import text_defines  # noqa: E402  (the engine's define codes, aw_textdef.c)
from mwad.dialogue import Context as _Context  # noqa: E402  (the shared filter; CreatureContext below)

MAGIC = b'AWGL'
VERSION = 2                      # 2: the creature sound rows and the named sound slots (docs/NPC_DEFAULTS.md)
NAME = 'npc-voices.lut'
HEADER = 80
# after the magic: version, topics, then the counts of npcs, sets, list sets, list set items, lists, list items,
# entries, conditions, sounds, globals, names, string bytes, text bytes; reset distance, greet seconds, functions,
# the greeting multiplier (iGreetDistanceMultiplier, greet_multiplier; 0 in a table made before
# MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68, which the engine reads as "no live greeting distance"); then (version 2) the
# counts of creature rows and named slots, SOUN rows, 0
HEADER_FORMAT = '>HH13IHHHHHHII'
# A Sounds row (version 2): the pool file's 8 bytes, u16 length (1/100 s), u16 flags (SOUND_MAPPED: the build has it)
SOUND_ROW = '>8sHH'
SOUND_MAPPED = 1
# A SOUN row, one per SOUN record of the three masters sorted by the folded id (soun_order()): the pool file's 8 bytes
# (zero when not mapped), u16 length (1/100 s), u8 volume, u8 flags (SOUND_MAPPED), u16 near, u16 far (hearing
# distances: the record's min/max times fAudioMinDistanceMult/fAudioMaxDistanceMult, rule from OpenMW
# apps/openmw/mwsound/soundbuffer.cpp, mwscript.gamedata.GameData.sound_range). The compiled scripts' sounds index it.
SOUN_ROW = '>8sHBBHH'
# THE SOUND TABLE CONTRACT: the same order as engine/aga/src/aw_glut.h AW_SNDG_* and AW_SLOT_* (checked name by name
# by tests/test_greeting_lut.py). A creature row: u32 id string offset, 8 x u16 Sounds index. A slot: u16 Sounds index.
CREATURE_ROW = '>I8H'
SNDG_MOMENTS = ('LEFT_FOOT', 'RIGHT_FOOT', 'SWIM_LEFT', 'SWIM_RIGHT', 'MOAN', 'ROAR', 'SCREAM', 'LAND')
# The magic schools in the original's order (ESM::MagicEffect school index; OpenMW spellcasting.cpp)
SPELL_SCHOOLS = ('Alteration', 'Conjuration', 'Destruction', 'Illusion', 'Mysticism', 'Restoration')
# (slot, the SOUN record the engine plays by name: rule from OpenMW mwmechanics/combat.cpp, character.cpp and the
# mwclass item classes' getUpSoundId/getDownSoundId)
SOUND_SLOTS = (
    ('WEAPON_SWISH', 'Weapon Swish'), ('MISS', 'miss'), ('LIGHT_ARMOR_HIT', 'Light Armor Hit'),
    ('MEDIUM_ARMOR_HIT', 'Medium Armor Hit'), ('HEAVY_ARMOR_HIT', 'Heavy Armor Hit'),
    ('HAND_TO_HAND_HIT', 'Hand To Hand Hit'), ('HAND_TO_HAND_HIT_2', 'Hand To Hand Hit 2'),
    ('HEALTH_DAMAGE', 'Health Damage'), ('BOW_PULL', 'bowPull'), ('BOW_SHOOT', 'bowShoot'),
    ('CROSSBOW_PULL', 'crossbowPull'), ('CROSSBOW_SHOOT', 'crossbowShoot'), ('DEFAULT_LAND', 'DefaultLand'),
    ('DEFAULT_LAND_WATER', 'DefaultLandWater'), ('BODY_FALL_SMALL', 'Body Fall Small'),
    ('BODY_FALL_MEDIUM', 'Body Fall Medium'), ('BODY_FALL_LARGE', 'Body Fall Large'),
    ('FOOT_BARE_LEFT', 'FootBareLeft'), ('FOOT_BARE_RIGHT', 'FootBareRight'), ('FOOT_LIGHT_LEFT', 'FootLightLeft'),
    ('FOOT_LIGHT_RIGHT', 'FootLightRight'), ('FOOT_MED_LEFT', 'FootMedLeft'), ('FOOT_MED_RIGHT', 'FootMedRight'),
    ('FOOT_HEAVY_LEFT', 'FootHeavyLeft'), ('FOOT_HEAVY_RIGHT', 'FootHeavyRight'),
    ('FOOT_WATER_LEFT', 'FootWaterLeft'), ('FOOT_WATER_RIGHT', 'FootWaterRight'), ('SWIM_LEFT', 'Swim Left'),
    ('SWIM_RIGHT', 'Swim Right'),
) + tuple(('ITEM_%s_%s' % (kind.upper().replace(' ', '_'), way.upper()), 'Item %s %s' % (kind, way))
          for kind in ('Ammo', 'Apparatus', 'Armor Light', 'Armor Medium', 'Armor Heavy', 'Bodypart', 'Book',
                       'Clothes', 'Gold', 'Ingredient', 'Lockpick', 'Misc', 'Potion', 'Probe', 'Repair', 'Ring',
                       'Weapon Blunt', 'Weapon Bow', 'Weapon Crossbow', 'Weapon Longblade', 'Weapon Shortblade',
                       'Weapon Spear')
          for way in ('Up', 'Down')) + (
    # a critical strike (OpenMW mwmechanics/combat.cpp) and each school's cast, hit and failure (OpenMW
    # mwmechanics/spellcasting.cpp, the magic effect's school sounds; VOICE-COVERAGE-58: the sound events of v0.0.60's
    # casting, proven through the hook before then)
    ('CRITICAL_DAMAGE', 'critical damage'),
) + tuple(item for school in SPELL_SCHOOLS for item in (
    ('%s_CAST' % school.upper(), '%s cast' % school), ('%s_HIT' % school.upper(), '%s hit' % school),
    ('%s_FAIL' % school.upper(), 'Spell Failure %s' % school)))
SOUND_MASTERS = ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm')
NONE16 = 0xFFFF
NONE32 = 0xFFFFFFFF
# The Voice topics the engine knows by name first (engine/aga/src/aw_glut.h AW_GLUT_*), then any other in ID order;
# the conversation greeting (Greeting 0-9) is the last topic, named GREETING.
KNOWN_VOICE_TOPICS = ('hello', 'idle', 'intruder', 'thief', 'hit', 'attack', 'flee', 'alarm')
GREETING = 'greeting'
SCALE = 0.25                     # original units to Quake units (tools/prepare_quake.py SCALE)
NO_CELL = '\0'                   # the cell of an NPC with no single home cell: no cell name starts with it
# Opcodes of a condition record (docs/NPC_VOICE_TABLE.md "Condition records"; operand classes shared with the
# compiled scripts of the roadmap's MWScript step: a global by its index in the globals table, a journal, item,
# dead, local, cell or faction by its index in the names table, a function by the original's SCVR function number).
OP_FUNC, OP_GLOBAL, OP_LOCAL, OP_NOTLOCAL, OP_JOURNAL, OP_ITEM, OP_DEAD, OP_CELL, OP_DISP, OP_PCFACTION, \
    OP_RANDOM100 = range(1, 12)
OPCODES = {'Global': OP_GLOBAL, 'Local': OP_LOCAL, 'NotLocal': OP_NOTLOCAL, 'Journal': OP_JOURNAL, 'Item': OP_ITEM,
           'Dead': OP_DEAD, 'Cell': OP_CELL, 'NotCell': OP_CELL, 'Disposition': OP_DISP, 'PcFaction': OP_PCFACTION}
NAMED = (OP_LOCAL, OP_NOTLOCAL, OP_JOURNAL, OP_ITEM, OP_DEAD, OP_CELL, OP_PCFACTION)
FLOAT = 0x80                     # comparison byte: the value is an IEEE single (FLTV), else a 32-bit integer
ENTRY_LAST = 1                   # entry flags: no run-time condition (its list ends here)
# The functions the engine reads live (aw_glut.c value()); the rest take the fixture value or fail when unknown.
LIVE_FUNCTIONS = ('Health_Percent', 'PcHealthPercent', 'PcHealth', 'TalkedToPc', 'FactionRankDifference')


# ---- the game data

def topic_names(kinds, topics):
    """The topics of the table: the Voice topics (DIAL type 1) present, the engine's known ones first, then GREETING."""
    types = kinds.get('DIAL', {})
    voice = [t for t in topics if types.get(t) == 1]
    return ([t for t in KNOWN_VOICE_TOPICS if t in voice] + sorted(t for t in voice if t not in KNOWN_VOICE_TOPICS)
            + [GREETING])


def topic_infos(kinds, topics, name):
    """The INFO records of a table topic in the original's order (GREETING: Greeting 0 .. 9 in turn)."""
    if name != GREETING:
        return list(topics.get(name, ()))
    from mwad.dialogue import greeting_topics
    return [fields for t in greeting_topics(topics, kinds.get('DIAL')) for fields in topics[t]]


def home_cells(path, kinds, creatures=()):
    """{npc id: cell name} for NPC records placed in exactly one cell (the name the cell filter sees: an interior's
    name; an exterior cell's own name, else its region's name); NPCs placed in several cells or nowhere are absent.
    CREATURES (creature_speakers()) are looked for the same way."""
    from mwad.audit import cell_data
    from mwad.esm import records, subrecords, text
    seen = {}
    npcs = set(kinds['NPC_']) | set(creatures)
    for tag, _flags, raw in records(Path(path).read_bytes()):
        if tag != 'CELL':
            continue
        cell = cell_data(list(subrecords(raw)))
        name = cell['name']
        if not cell['flags'] & 1 and not name and cell.get('region'):
            region = kinds.get('REGN', {}).get(cell['region'].casefold(), [])
            name = text(region, 'FNAM') or cell['region']
        for ref in cell['refs']:
            ident = ref.get('id', '').casefold()
            if ident in npcs and not ref.get('deleted'):
                seen.setdefault(ident, {}).setdefault(name.casefold(), name)
    return {i: next(iter(names.values())) for i, names in seen.items()
            if len(names) == 1 and next(iter(names.values()))}


def greet_settings(kinds):
    """(iGreetDistanceMultiplier, reset distance in Quake units, greet duration in seconds) from the GMSTs."""
    from mwad.esm import first

    def value(name, tag, fmt, default):
        raw = first(kinds.get('GMST', {}).get(name.casefold(), []), tag)
        return struct.unpack(fmt, raw)[0] if len(raw) == 4 else default
    return (value('iGreetDistanceMultiplier', 'INTV', '<i', 6), value('fGreetDistanceReset', 'FLTV', '<f', 512.) * SCALE,
            value('iGreetDuration', 'INTV', '<i', 4))


def greet_multiplier(kinds, data=None):
    """iGreetDistanceMultiplier as the game has it once its masters are loaded (MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68), for
    the table's header: the masters in load order (SOUND_MASTERS: Morrowind.esm's records in KINDS, then each add-on
    DATA holds), the last that sets it wins, as the game's store keeps the last record of an id. When no master sets
    it: the game's own default, 6 (the Construction Set's value, OpenMW apps/opencs/model/world/defaultgmsts.cpp
    1929; Morrowind.esm sets the same). The engine reads it from the header and works out an actor's greeting
    distance from its Hello as it is now (OpenMW 0.53 mwmechanics/actors.cpp updateGreetingState 527-528: Hello times
    the multiplier; aw_glut.c AW_GlutHelloUnits), so a SetHello or ModHello reaches it."""
    from mwad.esm import first, records as esm_records, subrecords as esm_subrecords, string as esm_string
    from mwad.paths import child_ci
    name, default = 'igreetdistancemultiplier', 6
    raw = first(kinds.get('GMST', {}).get(name, []), 'INTV')
    found = struct.unpack('<i', raw)[0] if len(raw) == 4 else None
    for master in SOUND_MASTERS[1:]:
        path = child_ci(Path(data), master, required=False) if data is not None else None
        if path is None:
            continue
        for tag, _flags, payload in esm_records(path.read_bytes()):
            if tag != 'GMST':
                continue
            fields = dict(esm_subrecords(payload))
            if esm_string(fields.get('NAME', b''), errors='replace').casefold() == name and \
                    len(fields.get('INTV', b'')) == 4:
                found = struct.unpack('<i', fields['INTV'])[0]
    value = default if found is None else found
    if not 0 <= value <= NONE16:
        raise ValueError('Unsupported greeting setting iGreetDistanceMultiplier %d' % value)
    return value


def sound_resolver(data):
    """(resolve, sources, missing): resolve(SNAM) = the pool name ('pool/a<16 hex>.wav' under sound/) of the file the
    media stage converts for it (prepare_media_assets resolve_sound and sound_output: a requested .wav found only as
    .mp3 is that .mp3); sources = the sound sources DATA has (None without DATA: the requested name,
    npc_anim.voice_pool_name); missing collects the SNAMs with no source."""
    import prepare_media_assets as M
    from npc_anim import voice_pool_name
    missing = set()
    if data is None:
        return voice_pool_name, None, missing
    from mwad.audit import BSA
    from mwad.paths import child_ci
    from mwad.masters import master_path
    data = Path(data)
    assets = {}
    for name in M.MASTERS:
        archive = child_ci(data, Path(name).with_suffix('.bsa').name, required=False)
        if archive is not None:
            for entry in BSA(archive).entries:
                path = M.key(entry)
                if path.startswith('sound/') and Path(path).suffix in M.AUDIO_SUFFIXES:
                    assets[path] = True
    folder = child_ci(data, 'Sound', required=False)
    if folder is not None:
        for source in folder.rglob('*'):
            if source.is_file() and source.suffix.casefold() in M.AUDIO_SUFFIXES:
                assets[M.key(source.relative_to(data).as_posix())] = True

    def resolve(sound):
        found = M.resolve_sound(sound, assets)
        if not found:
            missing.add(sound.replace(chr(92), '/').casefold())
        return M.sound_output(found)[len('sound/'):] if found else voice_pool_name(sound)
    return resolve, set(assets), missing


def sound_records(data):
    """({folded SOUN id: {'id', 'file', 'volume', 'min', 'max'}}, [(creature id, folded original, folded model)],
    {(folded creature, moment): [SOUN id]}, {folded GMST: float}) of the three masters in load order (a later record
    of an id replaces the earlier; SNDG keep load order)."""
    from mwad.esm import is_deleted, records as esm_records, subrecords as esm_subrecords, string as esm_string
    from mwad.paths import child_ci
    from mwad.masters import master_path
    sounds, creatures, gens, gmst = {}, {}, {}, {}
    for name in SOUND_MASTERS:
        path = child_ci(Path(data), name, required=False) if data is not None else None
        if path is None:
            continue
        for tag, flags, payload in esm_records(path.read_bytes()):
            if tag not in ('SOUN', 'SNDG', 'CREA', 'GMST'):
                continue
            parts = list(esm_subrecords(payload))
            f = dict(parts)
            ident = esm_string(f.get('NAME', b''), errors='replace')
            if tag == 'GMST':
                if len(f.get('FLTV', b'')) == 4:
                    gmst[ident.casefold()] = struct.unpack('<f', f['FLTV'])[0]
                continue
            if is_deleted(flags, parts):
                {'SOUN': sounds, 'SNDG': gens, 'CREA': creatures}[tag].pop(ident.casefold(), None)
                continue
            if tag == 'SOUN':
                d = f.get('DATA', b'\xff\0\0')
                sounds[ident.casefold()] = {'id': ident, 'file': esm_string(f.get('FNAM', b''), errors='replace'),
                                            'volume': d[0] if d else 255, 'min': d[1] if len(d) > 1 else 0,
                                            'max': d[2] if len(d) > 2 else 0}
            elif tag == 'CREA':
                creatures[ident.casefold()] = (ident, esm_string(f.get('CNAM', b''), errors='replace').casefold(),
                                               esm_string(f.get('MODL', b''), errors='replace').casefold())
            else:
                data_ = f.get('DATA', b'')
                moment = struct.unpack('<i', data_[:4])[0] if len(data_) >= 4 else -1
                if 0 <= moment < len(SNDG_MOMENTS):
                    gens[ident.casefold()] = (esm_string(f.get('CNAM', b''), errors='replace').casefold(), moment,
                                              esm_string(f.get('SNAM', b''), errors='replace').casefold())
    by = {}
    for creature, moment, sound in gens.values():
        by.setdefault((creature, moment), []).append(sound)
    # sorted as the engine's binary search compares (ASCII case-insensitive bytes, aw_glut.c idcmp)
    return (sounds, sorted(creatures.values(), key=lambda c: c[0].casefold().encode('cp1252', 'replace')), by,
            gmst)


def soun_order(sounds):
    """The SOUN rows' order: the folded SOUN ids sorted by their bytes (the compiled scripts index the same order)."""
    return sorted(sounds, key=lambda k: k.encode('cp1252', 'replace'))


def media_lengths(media):
    """{pool hex: centiseconds} of the files the media stage converted (its media-coverage.json), {} without one."""
    if media is None:
        return {}
    path = Path(media) / 'media-coverage.json'
    if not path.is_file():
        return {}
    out = {}
    for row in json.loads(path.read_text(encoding='utf-8')).get('entries', []):
        name = (row.get('path') or '').rsplit('/', 1)[-1]
        if row.get('status') == 'included' and name.startswith('a') and name.endswith('.wav') and len(name) == 21:
            out[name[1:17]] = max(0, min(NONE16, int(round((row.get('frames') or 0) / 11025 * 100))))
    return out


def sound_table(data, resolve, media=None):
    """([(creature id, [pool name or None] x 8)], [pool name or None] per SOUND_SLOTS, [SOUN row bytes], report) of
    DATA's three masters. A moment: the creature's own generator, else its original's, else one of a creature with
    the same model, else the generic one (rule from OpenMW mwclass/creature.cpp getSoundIdFromSndGen; OpenMW picks at
    random when several match, the table keeps the first in load order). MEDIA: the media stage's folder, for the
    SOUN rows' lengths and mapped flags (the compiled scripts' sounds, mwscript.media.MediaMap's resolution)."""
    sounds, creatures, gens, gmst = sound_records(data)
    by_model = {}
    for ident, original, model in creatures:
        if model:
            by_model.setdefault(model, []).append(original or ident.casefold())

    def pool(soun):
        rec = sounds.get((soun or '').casefold())
        return resolve(rec['file']) if rec and rec['file'] else None
    rows, own, generic_used, none, unmapped_moments = [], 0, 0, 0, []
    for ident, original, model in creatures:
        row = []
        for moment in range(len(SNDG_MOMENTS)):
            pick = gens.get((ident.casefold(), moment)) or (gens.get((original, moment)) if original else None)
            if pick:
                own += 1
            else:
                for other in by_model.get(model, ()):
                    if gens.get((other, moment)):
                        pick = gens[(other, moment)]
                        break
            if not pick and gens.get(('', moment)):
                pick, generic_used = gens[('', moment)], generic_used + 1
            row.append(pool(pick[0]) if pick else None)
            if row[-1] is None:
                none += 1
                unmapped_moments.append('%s:%s' % (ident, SNDG_MOMENTS[moment]))
        rows.append((ident, row))
    slots = [pool(soun) for _slot, soun in SOUND_SLOTS]
    # the SOUN rows: the compiled scripts' sounds (PlaySound, PlayLoopSound, StopSound ...) by the same resolution
    # as mwscript.media.MediaMap (a .wav the data has only as .mp3, the catalogue's converted file)
    from types import SimpleNamespace
    from mwscript.hearing import sound_range      # GameData.sound_range's rule, without the scripts' game data
    mapper = None
    catalogue = Path(media) / 'media-coverage.json' if media is not None else None
    if catalogue is not None and catalogue.is_file():
        from mwscript.media import MediaMap
        mapper = MediaMap.from_files(SimpleNamespace(sounds=sounds), catalogue)
    soun_rows, mapped, soun_unmapped = [], 0, []
    for key in soun_order(sounds):
        rec = sounds[key]
        near, far = sound_range(gmst, rec)
        if mapper is not None:
            r = mapper.sound(rec['id'])
            name = (r.get('path_pool') or '').rsplit('/', 1)[-1] if r.get('resolved') else ''
            hash8 = bytes.fromhex(name[1:17]) if name else bytes(8)
            centis = max(0, min(NONE16, int(round(r.get('seconds', 0) * 100)))) if name else 0
        else:
            name = resolve(rec['file']).rsplit('/', 1)[-1] if rec['file'] else ''
            hash8, centis = (bytes.fromhex(name[1:17]) if name else bytes(8)), 0
        flag = SOUND_MAPPED if mapper is not None and name else 0
        mapped += bool(flag)
        if mapper is not None and not flag:
            soun_unmapped.append(rec['id'])
        soun_rows.append(struct.pack(SOUN_ROW, hash8, centis, rec['volume'] & 255, flag, min(near, NONE16),
                                     min(far, NONE16)))
    report = {'creatures': len(rows), 'generators': sum(len(v) for v in gens.values()),
              'moments_own': own, 'moments_generic': generic_used, 'moments_none': none,
              'slots': len(slots), 'slots_missing': [s for (s, _), p in zip(SOUND_SLOTS, slots) if p is None],
              'soun_rows': len(soun_rows), 'soun_mapped': mapped, 'catalogue': mapper is not None,
              # VOICE-COVERAGE-58: named, for the coverage line (SOUN rows only with a media catalogue to judge by)
              'moments_unmapped': unmapped_moments, 'soun_unmapped': soun_unmapped if mapper is not None else None}
    return rows, slots, soun_rows, report


# ---- per NPC (the worker unit: a chunk of NPC records)

_MASTER = {}


def load(path):
    """(kinds with the dialogue records, topics) of a master, once per process."""
    key = str(Path(path).resolve())
    if key not in _MASTER:
        from mwad.npc import load_master
        from mwad.dialogue import dialogue_records
        kinds, _cells, topics = load_master(Path(path))
        _MASTER.clear()
        _MASTER[key] = (dialogue_records(Path(path), kinds), topics)
    return _MASTER[key]


def rank_without_faction(npc, fields):
    """True when the INFO FIELDS ask for a faction rank without naming a faction and the speaker NPC (mwad.dialogue
    speaker()) has no faction: such an INFO is never said by them (DIALOGUE-RANK-WITHOUT-FACTION-67). The original's
    rule as OpenMW 0.51 keeps it (mwdialogue/filter.cpp testActor: a rank with no faction is tested in the speaker's
    own faction; npc.cpp getPrimaryFactionRank: -1 without one); mwad.dialogue's Context.compile reads the record's
    rank field instead, which is 0 for every NPC without a faction in Morrowind.esm (1,926 records), so the faction
    members' Background line ("I am %Name, %Class and %Rank of the %Faction.") was given to all of them with two empty
    words. The voice and dialogue tables ask this before compile. The shared filter stays as it is for the residents'
    build-time conversation greeting (mwad.dialogue.talk_greeting): no greeting of the masters differs by it (the two
    rank-only greetings need PcExpelled), and a change there keys the CHIM towns again."""
    from mwad.dialogue import _parsed
    parsed = _parsed(fields)
    return parsed is not None and not npc['faction'] and not parsed[7] and parsed[1] != -1


# ---- creature speakers (DIALOGUE-CREATURE-SPEAKERS-66)
# The creatures that talk (Almalexia, Vivec, Yagrum Bagarn, the Dagoth brothers, the Glenmoril raven, ...) are creature
# records (CREA), not NPC records. Both tables give them rows too, sorted with the NPCs' rows (the engine finds a row
# by its id with one binary search, aw_glut.c AW_GlutFind); only the creatures some line names get a row. The
# original's rule for a creature speaker (OpenMW 0.51 mwdialogue/filter.cpp, our own code): it says only the INFOs
# that name its id; on those its race, class, faction and rank filters and the sex are not tested; its disposition
# is never tested; it has no race, sex or faction, so what reads them has one value; its level, AI settings and
# script are its record's. The record's type (creature, daedra, undead, humanoid) changes none of it: the filter
# only asks whether the speaker is an NPC.
DIAL_JOURNAL = 4                 # a journal dialogue (DIAL type 4) names no actor
CREATURE_TYPES = ('creature', 'daedra', 'undead', 'humanoid')      # CREA NPDT type 0 .. 3
# the select functions with one value for every creature (filter.cpp: no sex, race or faction, not a werewolf)
CREATURE_FIXED = {'SameSex': 0, 'SameRace': 0, 'SameFaction': 0, 'Werewolf': 0, 'PcExpelled': 0,
                  'FactionRankDifference': 0, 'RankRequirement': 0, 'FacReactionLowest': 0, 'FacReactionHighest': 0}


def is_creature(kinds, ident):
    """True for the id of a creature record that no NPC record shares (an NPC's id always names the NPC)."""
    return ident not in kinds.get('NPC_', {}) and ident in kinds.get('CREA', {})


def creature_speakers(kinds, topics):
    """[creature id] the actor field (ONAM) of some INFO names, in id_bytes order: the creatures that have lines in a
    topic, voice, greeting or persuasion dialogue. Every other creature record has no row."""
    from mwad.esm import text
    types = kinds.get('DIAL', {})
    found = set()
    for name, infos in topics.items():
        if types.get(name) == DIAL_JOURNAL:
            continue
        for fields in infos:
            actor = text(fields, 'ONAM').casefold()
            if actor and is_creature(kinds, actor):
                found.add(actor)
    return sorted(found, key=id_bytes)


def creature_speaker(kinds, ident):
    """What the filter reads of a creature record, in mwad.dialogue.speaker()'s form: no race, class or faction (rank
    -1), reputation 0 (filter.cpp: a creature's), its level (NPDT), its AI settings (AIDT) and its script (SCRI);
    'type' is its record type's name (CREATURE_TYPES)."""
    from mwad.esm import first, text
    fields = kinds['CREA'][ident.casefold()]
    stats = first(fields, 'NPDT')
    if len(stats) < 8:
        raise ValueError('Malformed creature NPDT for ' + ident)
    kind, level = struct.unpack_from('<ii', stats)
    ai = first(fields, 'AIDT')
    hello, fight, flee, alarm = struct.unpack_from('<HBBB', ai) if len(ai) >= 5 else (0, 0, 0, 0)
    return {'id': ident.casefold(), 'race': '', 'class': '', 'faction': '', 'rank': -1, 'level': level,
            'reputation': 0, 'female': False, 'ai': {'Hello': hello, 'Fight': fight, 'Flee': flee, 'Alarm': alarm},
            'script': text(fields, 'SCRI').casefold(),
            'type': CREATURE_TYPES[kind] if 0 <= kind < len(CREATURE_TYPES) else str(kind)}


def speaker_of(kinds, ident):
    """The filter's view of a speaker's record: mwad.dialogue.speaker() for an NPC, creature_speaker() for a creature."""
    if is_creature(kinds, ident):
        return creature_speaker(kinds, ident)
    from mwad.dialogue import speaker
    return speaker(kinds, ident)


class CreatureContext(_Context):
    """mwad.dialogue.Context for a creature speaker (the rule above): the speaker is creature_speaker(); compile() runs
    the original's tests in their order with a creature's answers; static() decides the CREATURE_FIXED functions."""

    def __init__(self, kinds, actor_id, cell=None, disposition=50, talked_to=False):
        from mwad.dialogue import globals_of, script_locals, starting_clothing_value
        from mwad.esm import text
        self.npc = creature_speaker(kinds, actor_id)
        self.globals = kinds.get('_globals')
        if self.globals is None:
            self.globals = kinds['_globals'] = globals_of(kinds)
        script = self.npc['script']
        source = text(kinds.get('SCPT', {}).get(script, []), 'SCTX') if script else ''
        self.locals = script_locals(source) if script else None
        self.cell = cell.casefold() if cell else None
        self.disposition = disposition
        self.talked_to = talked_to
        if '_clothing' not in kinds:
            kinds['_clothing'] = starting_clothing_value(kinds)
        self.clothing = kinds['_clothing']

    def static(self, function, variable, op, value):
        if function in CREATURE_FIXED:
            from mwad.dialogue import _compare
            return _compare(CREATURE_FIXED[function], op, value)
        return _Context.static(self, function, variable, op, value)

    def compile(self, fields):
        from mwad.dialogue import RUNTIME, _parsed
        parsed = _parsed(fields)
        if parsed is None:
            return None
        _disposition, _rank, _sex, pcrank, actor, _race, _cls, _faction, pc_faction, cell, rules = parsed
        # testActor: only the INFOs that name this creature; their race, class, faction and rank filters and the sex
        # are not tested for a creature
        if actor != self.npc['id']:
            return None
        runtime = []
        # testPlayer: the player's faction and rank; a rank with no faction named is in the speaker's faction, which a
        # creature has not: never
        if pc_faction or pcrank != -1:
            if not pc_faction:
                return None
            runtime.append(('PcFaction', pc_faction, '3', pcrank))
        if cell:
            if self.cell is None:
                runtime.append(('Cell', cell, '0', 1))
            elif not self.cell.startswith(cell):
                return None
        # testSelectStructs
        for condition in rules:
            result = self.static(*condition)
            if result is False:
                return None
            if result is RUNTIME:
                runtime.append(condition)
        # testDisposition: a creature always passes (no Disposition condition)
        return runtime


def creature_fillable(kinds, ident, line, cell=None):
    """True when a creature speaker can fill every define of LINE by mwad.dialogue.fill_defines' rule with a creature's
    values: %Name is its name, %Cell its home cell (CELL); %Class and %Race are an NPC's only and %Faction and %Rank
    need a faction (OpenMW mwscript/interpretercontext.cpp); a word after '%' that is no define fails as there."""
    from mwad.dialogue import PLAYER_DEFINES, SPEAKER_DEFINES
    from mwad.esm import text
    values = {'name': text(kinds['CREA'][ident], 'FNAM'), 'cell': cell or ''}
    names = sorted(list(PLAYER_DEFINES) + list(SPEAKER_DEFINES), key=len, reverse=True)
    at = line.find('%')
    while at >= 0:
        rest = line[at + 1:].casefold()
        key = next((k for k in names if rest.startswith(k)), None)
        if key is None or (key in SPEAKER_DEFINES and not values.get(key)):
            return False
        at = line.find('%', at + 1 + len(key))
    return True


def speaker_entries(kinds, infos, ident, home):
    """[(topic index, INFO index, text, SNAM, run-time conditions)] of one NPC: every INFO of every table topic
    (infos: [[fields]] per topic) it can ever say. The cell test is decided here against the NPC's home cell
    (HOME, home_cells()); an NPC placed in several cells or in none has no cell a test could name (NO_CELL: Cell
    fails, NotCell passes). A text keeps its defines for the engine (the speaker's from the NPC row, the player's
    from the game), '' when one of them cannot be filled for this speaker (mwad.dialogue.fill_defines: the line
    is then said without text), so NPCs share entries. An INFO that asks for a rank without a faction is never a
    factionless NPC's (rank_without_faction). A creature speaker (is_creature) is compiled by its own rule
    (CreatureContext, creature_fillable), never the NPC's."""
    from mwad.dialogue import Context, fill_defines
    from mwad.esm import text
    creature = is_creature(kinds, ident)
    context = (CreatureContext if creature else Context)(kinds, ident, cell=home or NO_CELL)
    out = []
    for t, fields_list in enumerate(infos):
        for i, fields in enumerate(fields_list):
            if not creature and rank_without_faction(context.npc, fields):
                continue
            runtime = context.compile(fields)
            if runtime is None:
                continue
            line = text(fields, 'NAME')
            if '%' in line and not (creature_fillable(kinds, ident, line, home) if creature
                                    else fill_defines(kinds, ident, line, home) is not None):
                line = ''
            out.append((t, i, line, text(fields, 'SNAM'), tuple(tuple(c) for c in runtime)))
    return out


def audiences(kinds, topics, names, homes, ids, index):
    """{entry key: audience bit mask over the NPC indices INDEX ({id: bit})} of the NPCs IDS, and {id: reason}
    for those left out."""
    infos = [topic_infos(kinds, topics, n) for n in names]
    out, left = {}, {}
    for ident in ids:
        try:
            entries = speaker_entries(kinds, infos, ident, homes.get(ident))
        except (ValueError, KeyError, struct.error) as error:
            left[ident] = str(error)
            continue
        bit = 1 << index[ident]
        for key in entries:
            out[key] = out.get(key, 0) | bit
    return out, left


def _chunk(task):
    """Worker: (master path, home cells, topic names, NPC index, ids) -> audiences()."""
    path, homes, names, index, ids = task
    kinds, topics = load(path)
    return audiences(kinds, topics, names, homes, ids, index)


# ---- the table

DEFINE_FIELDS = ('class', 'race', 'faction', 'rank', 'cell')     # the NPC row's define names, in row order
# NPC row (24 bytes): id string, hello distance, disposition, rank, set, the defines' names, two reserved
NPC_ROW = '>IHBbH5H2H'
NPC_ROW_BYTES = struct.calcsize(NPC_ROW)


def npc_facts(kinds, ident, multiplier, home=None):
    """(hello distance in Quake units, base disposition 0..100, faction rank or -1, {define: display text}) of an
    NPC record: the speaker's text defines as mwad.dialogue.fill_defines fills them (%Name is the entity's name),
    the home cell (HOME, also what the cell test reads) or ''."""
    from mwad.dialogue import speaker, _display, _rank_name
    from mwad.esm import first
    npc = speaker(kinds, ident)
    stats = first(kinds['NPC_'][ident], 'NPDT')
    disposition = stats[44] if len(stats) == 52 else stats[2] if len(stats) == 12 else 50
    hello = min(NONE16 - 1, int(round(npc['ai']['Hello'] * multiplier * SCALE)))
    defines = {'class': _display(kinds, 'CLAS', npc['class']), 'race': _display(kinds, 'RACE', npc['race']),
               'faction': _display(kinds, 'FACT', npc['faction']),
               'rank': _rank_name(kinds, npc['faction'], npc['rank']), 'cell': home or ''}
    return hello, max(0, min(100, disposition)), npc['rank'] if npc['faction'] else -1, defines


def creature_facts(kinds, ident, multiplier, home=None):
    """npc_facts() of a creature speaker: its Hello distance by the NPCs' rule (OpenMW actors.cpp
    updateGreetingState greets for every actor), disposition 0 (a creature has none; filter.cpp testDisposition never
    tests one), rank -1 and no define but the home cell (no class, race or faction; %Name is the entity's name)."""
    s = creature_speaker(kinds, ident)
    hello = min(NONE16 - 1, int(round(s['ai']['Hello'] * multiplier * SCALE)))
    return hello, 0, -1, {'class': '', 'race': '', 'faction': '', 'rank': '', 'cell': home or ''}


def fixture_values(kinds):
    """{function number: value} of the functions whose start-of-game value is known (mwad.dialogue FIXTURE plus
    the starting clothing value); the engine reads the live value of LIVE_FUNCTIONS and these for the rest."""
    from mwad.dialogue import FIXTURE, FUNCTIONS, starting_clothing_value
    values = {FUNCTIONS.index(name): int(value) for name, value in FIXTURE.items() if name in FUNCTIONS}
    values[FUNCTIONS.index('PcClothingModifier')] = starting_clothing_value(kinds)
    return values


class Strings:
    def __init__(self):
        self.data, self.at = bytearray(), {}

    def add(self, value):
        raw = value.encode('cp1252', errors='replace')
        if raw not in self.at:
            self.at[raw] = len(self.data)
            self.data += raw + b'\0'
        return self.at[raw]


def _sort_key(key):
    t, i, line, sound, runtime = key
    return (t, i, line, sound, repr(runtime))


def tables(kinds, names, masks, order, facts, resolve, settings, creature_rows=(), slots=None, soun_rows=(),
           lengths=None):
    """The deduplicated tables: masks {entry key: audience mask}, order [npc id] (bit i = order[i]),
    facts {id: npc_facts()}; creature_rows, slots, soun_rows: sound_table()'s (pool names, sharing the Sounds table;
    SOUN rows packed); lengths: media_lengths() (None: no catalogue, every Sounds row length 0 and not marked)."""
    from mwad.dialogue import FUNCTIONS, globals_of
    strings, texts, name_ids, globals_ = Strings(), Strings(), {}, {}
    glob_values = kinds.get('_globals') or globals_of(kinds)
    sounds, conds = {}, []
    topic_offsets = [strings.add(n) for n in names]

    def name_index(value):
        if value not in name_ids:
            name_ids[value] = len(name_ids)
            strings.add(value)
        return name_ids[value]

    def condition(function, variable, op, value):
        if function == 'Global' and variable == 'random100':
            code, operand = OP_RANDOM100, 0
        elif function == 'Global':
            if variable not in globals_:
                globals_[variable] = len(globals_)
                strings.add(variable)
            code, operand = OP_GLOBAL, globals_[variable]
        elif function in OPCODES:
            code = OPCODES[function]
            operand = name_index(variable) if code in NAMED and variable else NONE16 if code in NAMED else 0
            if function == 'Cell':
                value, op = 1, '0'
            elif function == 'NotCell':
                value, op = 0, '0'
        elif function in FUNCTIONS:
            code, operand = OP_FUNC, FUNCTIONS.index(function)
        else:
            raise ValueError('No run-time opcode for condition ' + function)
        is_float = isinstance(value, float)
        raw = struct.pack('>f', value) if is_float else struct.pack('>i', int(value))
        return struct.pack('>BBH', code, int(op) | (FLOAT if is_float else 0), operand) + raw

    # lists: one per (topic, audience), its keys in the original's order, cut after the first unconditional one
    grouped = {}
    for key in sorted(masks, key=_sort_key):
        grouped.setdefault((key[0], masks[key]), []).append(key)
    kept = {}
    for group, keys in grouped.items():
        cut = next((n for n, k in enumerate(keys) if not k[4]), len(keys) - 1)
        kept[group] = keys[:cut + 1]
    entry_keys = sorted({k for keys in kept.values() for k in keys}, key=_sort_key)
    entry_index = {k: n for n, k in enumerate(entry_keys)}
    if len(entry_keys) >= NONE16:
        raise ValueError('Voice table entries past 16 bits')
    entries = []
    for line, sound, runtime in ((k[2], k[3], k[4]) for k in entry_keys):
        first = len(conds)
        if len(runtime) > 255:
            raise ValueError('More than 255 run-time conditions in one INFO')
        for c in runtime:
            conds.append(condition(*c))
        s = NONE16
        if sound:
            pool = resolve(sound)
            s = sounds.setdefault(pool, len(sounds))
        # the defines as the engine's codes (TEXT-MACROS-DIALOGUE-CODES-59): filled in one pass (aw_textdef.c)
        entries.append(struct.pack('>IIHBB', texts.add(text_defines.encode(line)[0]) if line else NONE32, first, s,
                                   len(runtime),
                                   0 if runtime else ENTRY_LAST))
    list_rows, list_items, list_of = [], [], {}
    for group in sorted(kept, key=lambda g: (g[0], entry_index[kept[g][0]], g[1])):
        list_of[group] = len(list_rows)
        list_rows.append(struct.pack('>IHH', len(list_items), len(kept[group]), 0))
        list_items += [entry_index[k] for k in kept[group]]
    if len(list_rows) >= NONE16:
        raise ValueError('Voice table lists past 16 bits')
    # list sets: per NPC and topic, the lists whose audience holds it
    per_npc = [[[] for _ in names] for _ in order]
    for (t, mask), number in list_of.items():
        bit = 0
        while mask:
            if mask & 1:
                per_npc[bit][t].append(number)
            mask >>= 1
            bit += 1
    sets_of, set_rows, listsets_of, listset_rows, listset_items = {}, [], {}, [], []
    rows = []
    for n, ident in enumerate(order):
        vector = []
        for t in range(len(names)):
            numbers = tuple(sorted(per_npc[n][t]))
            if not numbers:
                vector.append(NONE16)
                continue
            if numbers not in listsets_of:
                listsets_of[numbers] = len(listset_rows)
                listset_rows.append(struct.pack('>IHH', len(listset_items), len(numbers), 0))
                listset_items += numbers
            vector.append(listsets_of[numbers])
        vector = tuple(vector)
        if vector not in sets_of:
            sets_of[vector] = len(set_rows)
            set_rows.append(struct.pack('>%dH' % len(vector), *vector))
        hello, disposition, rank, defines = facts[ident]
        rows.append(struct.pack(NPC_ROW, strings.add(ident), hello, disposition, rank, sets_of[vector],
                                *(name_index(defines[k]) if defines[k] else NONE16 for k in DEFINE_FIELDS), 0, 0))
    # the sound table (version 2): creature moments and named slots, as indexes into the same Sounds table
    def sound_index(pool):
        return NONE16 if pool is None else sounds.setdefault(pool, len(sounds))
    creatures = [struct.pack(CREATURE_ROW, strings.add(ident), *(sound_index(p) for p in row))
                 for ident, row in creature_rows]
    slot_values = [sound_index(p) for p in (slots if slots is not None else [None] * len(SOUND_SLOTS))]
    if len(slot_values) != len(SOUND_SLOTS) or len(creatures) >= NONE16:
        raise ValueError('Voice table sound slots or creature rows out of range')
    if len(set_rows) >= NONE16 or len(listset_rows) >= NONE16 or len(sounds) >= NONE16:
        raise ValueError('Voice table index past 16 bits')
    if len(soun_rows) >= NONE16:
        raise ValueError('Voice table SOUN rows past 16 bits')

    def sound_row(pool_name):
        key = pool_name[6:22]
        flag = SOUND_MAPPED if lengths is not None and key in lengths else 0
        return struct.pack(SOUND_ROW, bytes.fromhex(key), (lengths or {}).get(key, 0), flag)
    return {'topics': topic_offsets, 'npcs': rows, 'creatures': creatures, 'slots': slot_values,
            'soun': list(soun_rows), 'sets': set_rows, 'listsets': listset_rows,
            'listset_items': listset_items, 'lists': list_rows, 'list_items': list_items, 'entries': entries,
            'conds': conds, 'sounds': [sound_row(p) for p in sorted(sounds, key=sounds.get)],
            'sound_names': sorted(sounds, key=sounds.get),
            'globals': [struct.pack('>If', strings.add(g), float(glob_values.get(g, 0.)))
                        for g in sorted(globals_, key=globals_.get)],
            'names': [struct.pack('>I', strings.add(n)) for n in sorted(name_ids, key=name_ids.get)],
            'strings': bytes(strings.data), 'texts': bytes(texts.data), 'functions': len(FUNCTIONS),
            'fixture': fixture_values(kinds),
            'settings': settings}


def _u16s(values):
    raw = struct.pack('>%dH' % len(values), *values)
    return raw + bytes(-len(raw) % 4)


def pack(t):
    """The AWGL2 file of tables(): big-endian, every table 4-byte aligned (docs/NPC_VOICE_TABLE.md)."""
    multiplier, reset, duration = t['settings']
    if not 0 <= multiplier <= NONE16:
        raise ValueError('Voice table greeting multiplier %r past 16 bits' % (multiplier,))
    count = t['functions']
    strings = t['strings'] + bytes(-len(t['strings']) % 4)
    head = MAGIC + struct.pack(HEADER_FORMAT, VERSION, len(t['topics']), len(t['npcs']), len(t['sets']),
                               len(t['listsets']), len(t['listset_items']), len(t['lists']), len(t['list_items']),
                               len(t['entries']), len(t['conds']), len(t['sounds']), len(t['globals']),
                               len(t['names']), len(strings), len(t['texts']), min(NONE16, int(round(reset))),
                               duration, count, multiplier, len(t['creatures']), len(t['slots']), len(t['soun']), 0)
    head += bytes(HEADER - len(head))
    body = bytearray(head)
    body += b''.join(struct.pack('>I', o) for o in t['topics'])
    body += b''.join(struct.pack('>i', t['fixture'].get(i, 0)) for i in range(count))
    bits = bytearray((count + 7) // 8)
    for i in t['fixture']:
        bits[i >> 3] |= 1 << (i & 7)
    body += bits + bytes(-len(bits) % 4)
    body += b''.join(t['npcs'])
    sets = b''.join(t['sets'])
    body += sets + bytes(-len(sets) % 4)
    body += b''.join(t['listsets']) + _u16s(t['listset_items'])
    body += b''.join(t['lists']) + _u16s(t['list_items'])
    for name in ('entries', 'conds', 'sounds', 'globals', 'names', 'creatures'):
        body += b''.join(t[name])
    body += _u16s(t['slots'])
    body += b''.join(t['soun'])
    body += strings
    body += t['texts']        # last: the engine keeps everything before it in memory and reads a text when said
    return bytes(body)


def read(raw):
    """The tables of an AWGL2 file as Python values (tests, the measurement)."""
    if raw[:4] != MAGIC:
        raise ValueError('Not an AWGL file')
    (version, topics, npcs, sets, listsets, listset_items, lists, list_items, entries, conds, sounds, globals_, names,
     string_bytes, text_bytes, reset, duration, functions, multiplier, creatures, slots, souns,
     _zero) = struct.unpack_from(HEADER_FORMAT, raw, 4)
    if version != VERSION:
        raise ValueError('AWGL version %d' % version)
    at = HEADER

    def take(size, align=False):
        nonlocal at
        value = raw[at:at + size]
        at += size + (-size % 4 if align else 0)
        return value
    topic_offsets = struct.unpack('>%dI' % topics, take(4 * topics))
    fixture_raw = struct.unpack('>%di' % functions, take(4 * functions))
    bits = take((functions + 7) // 8, True)
    npc_raw = take(NPC_ROW_BYTES * npcs)
    set_raw = take(2 * topics * sets, True)
    listset_raw, listset_item_raw = take(8 * listsets), take(2 * listset_items, True)
    list_raw, list_item_raw = take(8 * lists), take(2 * list_items, True)
    entry_raw, cond_raw = take(12 * entries), take(8 * conds)
    sound_raw = take(struct.calcsize(SOUND_ROW) * sounds)
    global_raw, name_raw = take(8 * globals_), take(4 * names)
    creature_raw = take(struct.calcsize(CREATURE_ROW) * creatures)
    slot_raw = take(2 * slots, True)
    soun_raw = take(struct.calcsize(SOUN_ROW) * souns)
    strings = take(string_bytes)
    texts = take(text_bytes)
    if at != len(raw):
        raise ValueError('AWGL size mismatch')

    def s(offset, block=strings):
        return None if offset == NONE32 else block[offset:block.index(b'\0', offset)].decode('cp1252')

    def u16(data):
        return list(struct.unpack('>%dH' % (len(data) // 2), data))
    out = {'topics': [s(o) for o in topic_offsets], 'reset': reset, 'duration': duration, 'multiplier': multiplier,
           'fixture': {i: v for i, v in enumerate(fixture_raw) if bits[i >> 3] >> (i & 7) & 1},
           'sounds': [h.hex() for h, _, _ in struct.iter_unpack(SOUND_ROW, sound_raw)],
           'sound_rows': list(struct.iter_unpack(SOUND_ROW, sound_raw)),
           'soun': list(struct.iter_unpack(SOUN_ROW, soun_raw)),
           'globals': [(s(o), v) for o, v in struct.iter_unpack('>If', global_raw)],
           'names': [s(o) for (o,) in struct.iter_unpack('>I', name_raw)], 'bytes': len(raw),
           'listsets': [struct.unpack_from('>IH', listset_raw, i) for i in range(0, len(listset_raw), 8)],
           'listset_items': u16(listset_item_raw),
           'lists': [struct.unpack_from('>IH', list_raw, i) for i in range(0, len(list_raw), 8)],
           'list_items': u16(list_item_raw),
           'entries': [struct.unpack_from('>IIHBB', entry_raw, i) for i in range(0, len(entry_raw), 12)],
           'conds': [struct.unpack_from('>BBHi', cond_raw, i) for i in range(0, len(cond_raw), 8)],
           'sets': [struct.unpack_from('>%dH' % topics, set_raw, i) for i in range(0, len(set_raw), 2 * topics)]}
    out['npcs'] = {}
    for i in range(0, len(npc_raw), NPC_ROW_BYTES):
        ident, hello, disposition, rank, vset, *rest = struct.unpack_from(NPC_ROW, npc_raw, i)
        out['npcs'][s(ident)] = {'hello': hello, 'disposition': disposition, 'rank': rank, 'set': vset,
                                 'defines': {k: None if n == NONE16 else out['names'][n]
                                             for k, n in zip(DEFINE_FIELDS, rest)}}
    row_bytes = struct.calcsize(CREATURE_ROW)
    out['creatures'] = [(s(v[0]), list(v[1:])) for v in (struct.unpack_from(CREATURE_ROW, creature_raw, i)
                                                         for i in range(0, len(creature_raw), row_bytes))]
    out['slots'] = u16(slot_raw)[:slots]
    out['string'] = s
    out['text'] = lambda offset: s(offset, texts)
    out['resident_bytes'] = len(raw) - text_bytes
    return out


def candidates(table, ident, topic):
    """The entry indices an NPC's topic walks, in the original's order (the merge of its list set, as the engine
    walks it), up to and including the first entry without a run-time condition."""
    npc = table['npcs'][ident]
    listset = table['sets'][npc['set']][table['topics'].index(topic)]
    if listset == NONE16:
        return []
    first, count = table['listsets'][listset]
    merged = sorted(e for number in table['listset_items'][first:first + count]
                    for e in table['list_items'][table['lists'][number][0]:
                                                 table['lists'][number][0] + table['lists'][number][1]])
    out = []
    for e in merged:
        out.append(e)
        if table['entries'][e][4] & ENTRY_LAST:
            break
    return out


def lines(table, ident, topic):
    """[(text, sound hex or None, [(op, cmp, operand, value)])] an NPC's topic walks (candidates())."""
    out = []
    for e in candidates(table, ident, topic):
        text, cond, sound, n, _ = table['entries'][e]
        out.append((table['text'](text), None if sound == NONE16 else table['sounds'][sound],
                    table['conds'][cond:cond + n]))
    return out


def id_bytes(ident):
    """A record id as the engine compares it: its Windows-1252 bytes (the game data's own encoding, as the world's
    entity text carries aw_source_id), ASCII letters lowered and every other byte as it is (aw_glut.c idcmp)."""
    return ident.encode('cp1252', errors='replace').lower()


def plan_npcs(kinds, homes=None, creatures=()):
    """([speaker id] in table order (by id_bytes), {id: npc_facts() or creature_facts()}, {id: reason left out}):
    every NPC record and the CREATURES (creature_speakers()), sorted together (the engine's binary search over the
    rows needs one order, so an NPC's row number moves past a creature's id; nothing keeps a row number). Ids with
    accented letters (atúlg gro-largúm, yatúr gro-shak) are kept: the strings are Windows-1252 bytes and the engine
    looks them up with the same bytes (NPC-VOICE-NONASCII-IDS-48)."""
    multiplier = greet_settings(kinds)[0]
    homes = homes or {}
    order, facts, left = [], {}, {}
    ids = list(kinds['NPC_']) + [c for c in dict.fromkeys(creatures) if is_creature(kinds, c)]
    for ident in sorted(ids, key=id_bytes):
        try:
            facts[ident] = (creature_facts if is_creature(kinds, ident) else npc_facts)(
                kinds, ident, multiplier, homes.get(ident))
            order.append(ident)
        except (ValueError, KeyError, struct.error, IndexError) as error:
            left[ident] = str(error)
    return order, facts, left


def build(kinds, topics, homes=None, resolve=None, masks=None, left=None, sound=None, lengths=None, multiplier=None):
    """(AWGL2 bytes, report) from loaded records (kinds with the dialogue records, topics); masks: the audiences
    already made (the worker pool's, with left), else made here; sound: sound_table()'s (rows, slots, SOUN rows,
    report), else no creature or SOUN rows and every slot empty; lengths: media_lengths(); multiplier: the header's
    greeting multiplier (greet_multiplier of the masters), else KINDS' own."""
    from npc_anim import voice_pool_name
    resolve = resolve or voice_pool_name
    homes = homes or {}
    names = topic_names(kinds, topics)
    settings = greet_settings(kinds)
    multiplier = greet_multiplier(kinds) if multiplier is None else multiplier
    settings = (multiplier,) + tuple(settings[1:])
    order, facts, early = plan_npcs(kinds, homes, creature_speakers(kinds, topics))
    left = dict(early, **(left or {}))
    index = {i: n for n, i in enumerate(order)}
    if masks is None:
        masks, gone = audiences(kinds, topics, names, homes, order, index)
        left.update(gone)
    keep = [i for i in order if i not in left]
    if len(keep) != len(order):
        # renumber the audiences onto the NPCs kept
        remap = {index[i]: n for n, i in enumerate(keep)}
        masks = {k: sum(1 << remap[b] for b in range(len(order)) if m >> b & 1 and b in remap)
                 for k, m in masks.items()}
        masks = {k: m for k, m in masks.items() if m}
    rows, slots, soun_rows, sound_report = sound or ((), None, (), {})
    t = tables(kinds, names, masks, keep, facts, resolve, settings, rows, slots, soun_rows, lengths)
    raw = pack(t)
    report = {'format': 'AWGL%d' % VERSION, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
              'greet_multiplier': multiplier,
              'sound_table': dict(sound_report, creature_bytes=sum(len(r) for r in t['creatures']),
                                  slot_bytes=2 * len(t['slots']), soun_bytes=sum(len(r) for r in t['soun']),
                                  sounds_with_length=sum(1 for r in t['sounds'] if r[8:10] != b'\0\0')),
              'npcs': len(t['npcs']), 'creature_rows': sum(1 for i in keep if is_creature(kinds, i)),
              'sets': len(t['sets']), 'list_sets': len(t['listsets']),
              'lists': len(t['lists']), 'entries': len(t['entries']), 'conditions': len(t['conds']),
              'sounds': len(t['sounds']), 'globals': len(t['globals']), 'names': len(t['names']),
              'string_bytes': len(t['strings']), 'text_bytes': len(t['texts']),
              'resident_bytes': len(raw) - len(t['texts']),
              'topics': names, 'sound_names': t['sound_names'], 'left_out': left,
              'table_bytes': {k: sum(len(r) for r in t[k]) for k in ('npcs', 'sets', 'listsets', 'lists', 'entries',
                                                                      'conds', 'sounds', 'globals', 'names')}}
    report['table_bytes'].update(listset_items=2 * len(t['listset_items']), list_items=2 * len(t['list_items']),
                                 strings=len(t['strings']), texts=len(t['texts']))
    report['coverage'] = coverage(kinds, keep, masks, left, rows)
    if sound_report:
        # the creature moments, named slots and SOUN rows without a sound, named (VOICE-COVERAGE-58)
        report['coverage'].update(moments_unmapped=list(sound_report.get('moments_unmapped') or ()),
                                  slots_unmapped=list(sound_report.get('slots_missing') or ()),
                                  soun_unmapped=sound_report.get('soun_unmapped'),
                                  soun_total=sound_report.get('soun_rows', 0))
    report['player_voices'] = player_voices(kinds, keep, hit_sets_of(raw))
    return raw, report


def hit_sets_of(raw):
    """{npc id: the list set of its Hit topic} of a packed table."""
    t = read(raw)
    hit = t['topics'].index('hit') if 'hit' in t['topics'] else None
    return {} if hit is None else {i: t['sets'][n['set']][hit] for i, n in t['npcs'].items()}


def player_voices(kinds, keep, hit_sets):
    """{'race/sex': npc id} (sex 'f' or 'm'): for the player's pain and death lines (COMBAT-VOICES-SILENT-33; OpenMW
    plays the player's Hit voice by his race and sex, npc.cpp onHit): of the NPCs of that race and sex without a
    faction, the one whose Hit lines are the commonest set (the race and sex's own lines, no unique character's),
    the first by id on a tie."""
    from mwad.dialogue import speaker
    groups = {}
    for ident in keep:
        if is_creature(kinds, ident):
            continue                     # a creature speaker's lines are its own, never the player's
        try:
            s = speaker(kinds, ident)
        except (ValueError, KeyError, struct.error):
            continue
        if s['faction'] or hit_sets.get(ident, NONE16) == NONE16:
            continue
        groups.setdefault('%s/%s' % (s['race'], 'f' if s['female'] else 'm'), []).append(ident)
    out = {}
    for key, idents in sorted(groups.items()):
        counts = {}
        for i in idents:
            counts[hit_sets[i]] = counts.get(hit_sets[i], 0) + 1
        best = max(counts.values())
        out[key] = sorted((i for i in idents if counts[hit_sets[i]] == best), key=id_bytes)[0]
    return out


PLAYER_VOICES = 'npc-voice-player.txt'


def player_voices_text(mapping):
    """The engine's file (id1/npc-voice-player.txt): 'AWPV1', then 'race<TAB>f|m<TAB>npc id' lines, Windows-1252."""
    lines = ['AWPV1'] + ['%s\t%s\t%s' % (k.rsplit('/', 1)[0], k.rsplit('/', 1)[1], v) for k, v in sorted(mapping.items())]
    return ('\n'.join(lines) + '\n').encode('cp1252', errors='replace')


# Characters the original itself gives no sound, with the written reason (id casefolded: reason). Empty: in the
# Morrowind master every NPC record has a voiced line and every creature a sound (v0.0.57 release table).
SILENT_BY_DESIGN = {}
# Sound files the table names that the game data itself does not have (path casefolded, '/' separated: reason).
# The line is shown and stays quiet, as in the original. Checked against the GOG and Steam editions on 31 October 2026.
MISSING_IN_GAME_DATA = {
    'vo/d/f/hit_df007.mp3': 'missing in the game data itself: the Dark Elf female hit voices run Hit_DF006 then '
                            'Hit_DF008 (GOG and Steam loose files; none of the three archives has it)'}


def unexplained_missing(missing):
    """Missing sound sources without a written reason (MISSING_IN_GAME_DATA)."""
    return sorted(m for m in missing or () if m.replace('\\', '/').casefold() not in MISSING_IN_GAME_DATA)


def coverage(kinds, keep, masks, left, creature_rows):
    """The coverage of a voice table: NPCs with at least one voiced line / NPC records, creatures with at least one
    sound / creature rows, and every character without a sound named, with its reason (left out by the table, or
    SILENT_BY_DESIGN) or None when nothing explains it (unexplained(): a build stops on those)."""
    voiced = 0
    for key, mask in masks.items():
        if key[3]:
            voiced |= mask
    unmapped, speakers, speakers_voiced, speakers_left = {}, 0, 0, {}
    for bit, ident in enumerate(keep):
        if is_creature(kinds, ident):
            # a creature speaker's sounds are its creature row's (below); its voiced lines are counted apart: many
            # of the original's talking creatures have text only
            speakers += 1
            speakers_voiced += voiced >> bit & 1
        elif not voiced >> bit & 1:
            unmapped[ident] = SILENT_BY_DESIGN.get(ident.casefold())
    for ident, reason in left.items():
        if is_creature(kinds, ident):
            speakers_left[ident] = str(reason)
        else:
            unmapped[ident] = 'left out of the table: ' + str(reason)
    silent_creatures = {ident: SILENT_BY_DESIGN.get(ident.casefold()) for ident, row in creature_rows
                        if all(p is None for p in row)}
    npcs_total = len(kinds['NPC_'])
    return {'npcs_total': npcs_total, 'npcs_voiced': npcs_total - len(unmapped),
            'creatures_total': len(creature_rows), 'creatures_sounded': len(creature_rows) - len(silent_creatures),
            'npcs_unmapped': unmapped, 'creatures_unmapped': silent_creatures,
            'creature_speakers': speakers, 'creature_speakers_voiced': speakers_voiced,
            'creature_speakers_left': speakers_left}


def coverage_line(c):
    """One line for the build log and the report: 'Voice coverage: NPCs 2675/2675 voiced, creatures ...'."""
    named = sorted(list(c['npcs_unmapped']) + list(c['creatures_unmapped']))
    line = 'Voice coverage: NPCs %d/%d voiced, creatures %d/%d with sounds, unmapped: %s' % (
        c['npcs_voiced'], c['npcs_total'], c['creatures_sounded'], c['creatures_total'],
        ', '.join('%s (%s)' % (i, c['npcs_unmapped'].get(i) or c['creatures_unmapped'].get(i) or 'NO REASON')
                  for i in named) or 'none')
    if 'creature_speakers' in c:
        # DIALOGUE-CREATURE-SPEAKERS-66: the creatures with rows of their own lines, how many have a voiced one, and
        # any left out (named with the reason)
        line += '; creature speakers %d (%d voiced), left out: %s' % (
            c['creature_speakers'], c['creature_speakers_voiced'],
            ', '.join('%s (%s)' % x for x in sorted(c['creature_speakers_left'].items())) or 'none')
    # the sound table's part (a table built with the sound table): creature moments without a sound, named slots
    # whose SOUN record the data lacks, SOUN rows the media stage did not convert; each named
    if 'moments_unmapped' in c:
        line += '; moments unmapped: %s' % (', '.join(c['moments_unmapped']) or 'none')
        line += '; named sounds unmapped: %s' % (', '.join(c['slots_unmapped']) or 'none')
        if c.get('soun_unmapped') is None:
            line += '; SOUN rows: %d, not judged (no media catalogue)' % c.get('soun_total', 0)
        else:
            line += '; SOUN rows %d/%d mapped, unmapped: %s' % (
                c.get('soun_total', 0) - len(c['soun_unmapped']), c.get('soun_total', 0),
                ', '.join(c['soun_unmapped']) or 'none')
    return line


def unexplained(c):
    """Characters without a sound and without a written reason (sorted ids)."""
    return sorted(i for part in ('npcs_unmapped', 'creatures_unmapped') for i, r in c[part].items() if not r)


def build_master(path, data=None, jobs=1, resolver=None, media=None):
    """(AWGL2 bytes, report) of a master file, the NPC records compiled in chunks on JOBS processes; resolver:
    sound_resolver(data), when already made; media: the media stage's folder (lengths, mapped flags)."""
    from build_parallel import ordered_map
    t0 = time.time()
    kinds, topics = load(path)
    creatures = creature_speakers(kinds, topics)
    homes = home_cells(path, kinds, creatures)
    names = topic_names(kinds, topics)
    order, _facts, _left = plan_npcs(kinds, homes, creatures)
    index = {i: n for n, i in enumerate(order)}
    size = max(16, len(order) // max(1, jobs * 4))
    chunks = [order[i:i + size] for i in range(0, len(order), size)]
    print('Voice table: %d NPC records and %d creature speakers, %d topics (%s), %d units on %d jobs' % (
        len(order) - len(creatures), len(creatures), len(names), ', '.join(names), len(chunks), jobs), flush=True)
    masks, left, done = {}, {}, 0
    for out, gone in ordered_map(_chunk, [(str(path), homes, names, index, c) for c in chunks], jobs=max(1, jobs),
                                 cost=lambda task: len(task[4])):
        for key, mask in out.items():
            masks[key] = masks.get(key, 0) | mask
        left.update(gone)
        done += 1
        if done % max(1, len(chunks) // 8) == 0 or done == len(chunks):
            print('Voice table: %d/%d units' % (done, len(chunks)), flush=True)
    resolve, available, missing = resolver or sound_resolver(data)
    # the creature generators and the engine's named sounds, from all three masters (SNDG-TRIBUNAL-BLOODMOON)
    sound = sound_table(data if data is not None else Path(path).parent, resolve, media)
    r = sound[3]
    print('Voice table: sound table: %d creature rows (%d moments own, %d generic, %d none), %d named slots '
          '(%d missing), %d SOUN rows (%d mapped%s)' % (
              r['creatures'], r['moments_own'], r['moments_generic'], r['moments_none'], r['slots'],
              len(r['slots_missing']), r['soun_rows'], r['soun_mapped'],
              '' if r['catalogue'] else ', no media catalogue'), flush=True)
    lengths = media_lengths(media) if media is not None else None
    # the greeting multiplier of the masters as the game loads them (MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68)
    multiplier = greet_multiplier(kinds, data if data is not None else Path(path).parent)
    raw, report = build(kinds, topics, homes, resolve, masks, left, sound, lengths, multiplier)
    report['home_cells'] = len(homes)
    # sounds named whose source file the data does not have: the engine shows the line and stays quiet
    report['missing_sources'] = sorted(missing) if available is not None else None
    if report['missing_sources']:
        report['coverage']['missing_sources'] = {
            m: MISSING_IN_GAME_DATA.get(m.replace('\\', '/').casefold()) for m in report['missing_sources']}
    report['seconds'] = round(time.time() - t0, 1)
    print('Voice table: %d NPCs, %d sets, %d list sets, %d lists, %d entries, %d conditions, %d sounds, %d bytes '
          '(%.1f s)' % (report['npcs'], report['sets'], report['list_sets'], report['lists'], report['entries'],
                        report['conditions'], report['sounds'], report['bytes'], report['seconds']), flush=True)
    report['coverage_line'] = coverage_line(report['coverage'])
    print(report['coverage_line'], flush=True)
    return raw, report


def image_step(data, id1, out=None, jobs=1, media=None):
    """The image step: id1/npc-voices.lut from DATA's masters, through the unit cache (pass_cache.UnitCache, keyed by
    the masters' SHA-256, the sound sources the data offers, the media stage's converted files and lengths (MEDIA)
    and this module's sources); the report beside it in OUT (npc-voice-table.json). Returns the report."""
    from build_scratch import scratch_dir
    from mwad.esm import sha256_file
    from mwad.paths import child_ci
    from mwad.masters import master_path
    master = master_path(Path(data))
    resolver = sound_resolver(data)
    inputs = {'master_sha256': sha256_file(master),
              'sound_sources_sha256': hashlib.sha256('\n'.join(sorted(resolver[1] or ())).encode()).hexdigest()}
    for name in SOUND_MASTERS[1:]:    # the sound table reads the add-ons' creatures and generators too
        addon = child_ci(Path(data), name, required=False)
        inputs[name.casefold() + '_sha256'] = sha256_file(addon) if addon is not None else None
    # what the table reads of the media catalogue: the converted files and their lengths (not the whole catalogue)
    lengths = media_lengths(media) if media is not None else None
    inputs['media_lengths_sha256'] = None if lengths is None else hashlib.sha256(
        json.dumps(lengths, sort_keys=True).encode()).hexdigest()
    import pass_cache
    import unit_store
    # keyed on what the bake runs (build_master, sound_resolver and their reach), not the whole files: the whole-file
    # key counted the script compiler's game data (mwscript/gamedata.py) and re-keyed the table in every build that
    # changed it (BUILD-TABLE-UNITS-REBAKE-63); units stored under the whole-file keys of the v0.0.63 dev builds are
    # found while the bake code is unchanged (unit_store.LEGACY_SOURCES)
    cache = unit_store.bake_keyed_cache(
        'npc-voice-table', {'format': 'AWGL%d' % VERSION},
        pass_cache.source_digest((__file__, 'build_master'), (__file__, 'sound_resolver')),
        pass_cache.previous_digests((__file__, 'build_master'), (__file__, 'sound_resolver')),
        (__file__, text_defines.__file__),
        pass_cache.covered_lines((__file__, 'build_master'), (__file__, 'sound_resolver')))
    target = Path(id1) / NAME
    t0 = time.time()
    print('Voice table: start (1 unit cache lookup, then %d jobs if built)' % jobs, flush=True)
    with scratch_dir(prefix='voice-table-', near=out if out is not None else Path(id1).parent,
                     keep_on_failure=False) as tmp:
        folder = Path(tmp) / 'unit'
        row = cache.restore_unit(inputs, folder) if cache else None
        if row is not None:
            report = json.loads((folder / 'report.json').read_text(encoding='utf-8'))
            raw = (folder / NAME).read_bytes()
            report['reused'] = True
        else:
            raw, report = build_master(master, data, jobs, resolver, media)
            folder.mkdir(parents=True)
            (folder / NAME).write_bytes(raw)
            (folder / 'report.json').write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8',
                                                newline='\n')
            if cache:
                cache.store_unit(inputs, {'bytes': len(raw)}, folder)
            report['reused'] = False
    if hashlib.sha256(raw).hexdigest() != report['sha256']:
        raise ValueError('Voice table: SHA-256 differs from its report')
    # VOICE-COVERAGE-58: a character without any sound needs a written reason (left out, or SILENT_BY_DESIGN);
    # a table without a single sound (data with no voiced line at all, a text-only fixture) is not judged
    missing = unexplained(report['coverage']) if report.get('sounds') else []
    if missing:
        raise ValueError('Voice table: %d characters have no sound and no written reason: %s' % (
            len(missing), ', '.join(missing)))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
    # the player's own voice lines by race and sex (COMBAT-VOICES-SILENT-33)
    (Path(id1) / PLAYER_VOICES).write_bytes(player_voices_text(report.get('player_voices') or {}))
    if out is not None:
        Path(out).mkdir(parents=True, exist_ok=True)
        (Path(out) / 'npc-voice-table.json').write_text(json.dumps(report, indent=1, sort_keys=True) + '\n',
                                                        encoding='utf-8', newline='\n')
    print('Voice table: %s %s, %d bytes, %d NPCs (took %.1f s, %s)' % (
        'reused' if report['reused'] else 'built', NAME, len(raw), report['npcs'], time.time() - t0,
        '1 core' if report['reused'] else '%d jobs' % jobs), flush=True)
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--data-files', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True, help='the AWGL2 file to write')
    p.add_argument('--media', type=Path, help="the media stage's folder (media-coverage.json): lengths, mapped flags")
    p.add_argument('--report', type=Path)
    p.add_argument('--jobs', type=int, default=1)
    a = p.parse_args(argv)
    from mwad.paths import child_ci
    from mwad.masters import master_path
    raw, report = build_master(master_path(a.data_files), a.data_files, a.jobs, media=a.media)
    a.out.write_bytes(raw)
    if a.report:
        a.report.write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
