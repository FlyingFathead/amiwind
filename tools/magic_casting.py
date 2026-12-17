#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The casting tracker (MAGIC-CAST-TRACKER-74; docs/MAGIC_CASTING.md): every spell, power and scroll of the three
masters checked for its intended effect by automated runs, one sealed ledger row a try.

  catalog --data-files DIR    the casts of the masters (SPEL spells and powers, BOOK scrolls with their ENCH) written
                              to config/magic-casting-catalog.json, so that the batches, the pages and the checks are
                              made again without the game data
  measures                    what a run reads for each effect, the original's rule and where it is written
  batches                     the batches, their tries and their expected run time: the scrolls on self and on the gym
                              partner (touch, target), the spells the same way, the powers
  batch NAME [--out FILE]     the harness session of one batch (tests/magic/batches/NAME.session as written)
  write                       the batch files kept in tests/magic/batches (the scroll batches and the retry batches,
                              RETRY) written again; the spell and power batches are written on demand with batch NAME
                              --out FILE
  verdict RUN                 each try of a run folder judged, nothing written
  try RUN --version V --commit C [--date D]
                              the run's tries sealed into tests/magic/casts.json, the pages written again
  render                      the pages of docs/magic-casting/ written from the ledger
  check                       the catalog, the batch files, the ledger (form, seals, one try a run) and the pages

A try reads numbers the game itself shows: the step lines of the script (`assert skill acrobatics >= 0` names what it
saw: "Acrobatics 1035"), the active effect lines of `dbg cast spell` (" effect 83 arg 20 magnitude 1000 6 s left") and
the place line of `dbg goto` (the place words every done line carries). Each effect gets PASS, FAILED or NOT
MEASURABLE YET with its numbers; a try is PASS only when its cast rule and every effect passed. Nothing unmeasured is
ever a pass."""
import argparse
import datetime
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))      # the mwad package, before tools/mwad.py (its command line)
sys.path.insert(1, str(ROOT / 'tools'))
CATALOG ='config/magic-casting-catalog.json'
LEDGER = 'tests/magic/casts.json'
BATCH_DIR = 'tests/magic/batches'
PAGES = 'docs/magic-casting'
PARITY = 'docs/magic-parity.json'
CATALOG_FORMAT = 'aw-magic-casting-catalog-1'
LEDGER_SCHEMA = 'casts 1'
LEDGER_ABOUT = ('The casting tracker: one sealed row a try of a spell, power or scroll, read from a run folder by '
                'tools/magic_casting.py try. A row is never typed or edited: the seal is the SHA-256 of the row without '
                'it, and tools/magic_casting.py check refuses a row whose seal does not hold.')
LEDGER_END = 'the end of the casts ledger: tools/magic_casting.py try writes rows above this line, never by hand'
MASTERS = ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm')
SKILLS = ['Block', 'Armorer', 'Medium Armor', 'Heavy Armor', 'Blunt Weapon', 'Long Blade', 'Axe', 'Spear', 'Athletics',
          'Enchant', 'Destruction', 'Alteration', 'Illusion', 'Conjuration', 'Mysticism', 'Restoration', 'Alchemy',
          'Unarmored', 'Security', 'Sneak', 'Acrobatics', 'Light Armor', 'Short Blade', 'Marksman', 'Mercantile',
          'Speechcraft', 'Hand-to-hand']
ATTRS = ['Strength', 'Intelligence', 'Willpower', 'Agility', 'Speed', 'Endurance', 'Personality', 'Luck']
RANGES = ['self', 'touch', 'target']
SPELL_KIND = {0: 'spell', 5: 'power'}
KINDS = ('scroll', 'spell', 'power')
SCHOOLS = ('Alteration', 'Conjuration', 'Destruction', 'Illusion', 'Mysticism', 'Restoration')
PASS, FAILED, UNMEASURED = 'PASS', 'FAILED', 'NOT MEASURABLE YET'
NOT_REACHED = 'the run never reached this try (no step of it ran)'
NOT_SELECTED = 'the spell was not selected (dbg give spell, dbg cast spell ID)'
NEVER_GIVEN = 'the scroll was never given (dbg give)'
# a try whose cast never ran: its effects are not judged (v0.0.74-dev6: "dbg give spell: no spell drain mercantile in
# this build", and the cast that followed was the spell selected before it, whose Drain Skill is GetEffect 21 too)
NOT_CAST = (NOT_REACHED, NOT_SELECTED, NEVER_GIVEN, 'the run never reached the cast', 'none carried before the cast')
DEATH = 'You have died.'   # the engine's line when the player dies (aw_view.c begin_death)
DIED_BEFORE = 'the player died before this try (console: "You have died.", before script line %d): not counted'
DIED_DURING = ('the player died before its last read (console: "You have died.", before script line %d): the reads '
               'after it are not counted')
RESULTS = (PASS, FAILED, UNMEASURED)
SPELLEFFECTS = 'apps/openmw/mwmechanics/spelleffects.cpp'
SPELLCASTING = 'apps/openmw/mwmechanics/spellcasting.cpp'

# ---- what each effect does in the original, and what a run reads of it ----
# Which effects name a skill or an attribute, which have no duration, and which are applied once when they land and
# taken off at their end (the rest act each second, magnitude x the frame time): the original's fixed flags,
# components/esm3/loadmgef.cpp:14-24 (HardcodedFlags: 0x1 skill, 0x2 attribute, 0x4 no duration, 0x1000 applied
# once) and loadmgef.hpp:35-56; the per-second magnitude: spelleffects.cpp:1359-1371.
SKILL_FX = {83: 'fortify', 21: 'drain', 26: 'damage', 78: 'restore', 89: 'absorb'}
ATTR_FX = {79: 'fortify', 17: 'drain', 22: 'damage', 74: 'restore', 85: 'absorb'}
BAR_FX = {80: ('health', 'fortify'), 81: ('magicka', 'fortify'), 82: ('fatigue', 'fortify'),
          75: ('health', 'restore'), 76: ('magicka', 'restore'), 77: ('fatigue', 'restore'),
          18: ('health', 'drain'), 19: ('magicka', 'drain'), 20: ('fatigue', 'drain'),
          23: ('health', 'damage'), 24: ('magicka', 'damage'), 25: ('fatigue', 'damage'),
          84: ('magicka', 'fortify-maximum')}
# the bound items (spelleffects.cpp:396-406, the GMST ids sMagicBound...ID of Morrowind.esm; gloves: both gauntlets,
# :660-676)
BOUND_FX = {120: ['bound_dagger'], 121: ['bound_longsword'], 122: ['bound_mace'], 123: ['bound_battle_axe'],
            124: ['bound_spear'], 125: ['bound_longbow'], 127: ['bound_cuirass'], 128: ['bound_helm'],
            129: ['bound_boots'], 130: ['bound_shield'], 131: ['bound_gauntlet_left', 'bound_gauntlet_right']}
# the effects the script functions Get<Name> read as the magnitude on the actor, a weakness taken off its resistance
# (OpenMW apps/openmw/mwscript/statsextensions.cpp:1584-1609, components/compiler/extensions0.cpp:385-389):
# {effect: (the function's name after Get, the sign of the effect in it)}; the engine's own table is aw_mwhost.c's
# resists[]. Left out: the elemental shields, which OpenMW and the engine add to GetResistFire, Frost and Shock (their
# own measure is the landing; a cast that carries one shares that function, SHIELD_OF), and Sound, whose
# GetCastPenalty is minus its magnitude in OpenMW and plus it in the engine (not checked against the original).
MAGIC_FX = {93: ('ResistMagicka', 1), 31: ('ResistMagicka', -1), 90: ('ResistFire', 1), 28: ('ResistFire', -1),
            91: ('ResistFrost', 1), 29: ('ResistFrost', -1), 92: ('ResistShock', 1), 30: ('ResistShock', -1),
            94: ('ResistDisease', 1), 32: ('ResistDisease', -1), 95: ('ResistBlight', 1), 33: ('ResistBlight', -1),
            96: ('ResistCorprus', 1), 34: ('ResistCorprus', -1), 97: ('ResistPoison', 1), 35: ('ResistPoison', -1),
            99: ('ResistParalysis', 1), 98: ('ResistNormalWeapons', 1), 36: ('ResistNormalWeapons', -1),
            0: ('WaterBreathing', 1), 40: ('Chameleon', 1), 2: ('WaterWalking', 1), 1: ('SwimSpeed', 1),
            9: ('SuperJump', 1), 10: ('Flying', 1), 3: ('ArmorBonus', 1), 46: ('Silence', 1),
            47: ('Blindness', 1), 45: ('Paralysis', 1), 39: ('Invisible', 1), 117: ('AttackBonus', 1),
            42: ('DefendBonus', 1)}
SHIELD_OF = {4: 'ResistFire', 5: 'ResistShock', 6: 'ResistFrost'}
# A Paralyze on the partner is judged by what it does: no swing while it holds (OpenMW aicombat.cpp:146: a paralysed
# actor's combat does nothing; creaturestats.cpp:207-214: paralysed while its magnitude is above 0). A try on the
# partner with one of at least HELD_MIN seconds waits HELD_MIN - 3 of them in a step of its own, whose lines hold the
# swings while it is held; the swings after it, in the round's wait, show the partner was fighting at all.
PARALYZE = 45
HELD_MIN = 8
SWING = re.compile(r'^Combat: (?P<who>.+?) -> you: ')
RESIST_COUNTS = re.compile(r'^Resistance: (?P<seen>\d+) resistible effects landed on, (?P<full>\d+) resisted in full, '
                           r'(?P<part>\d+) reduced(?:; last effect (?P<last>-?\d+) at (?P<pct>-?\d+) %)?')
# What resists an effect cast at an actor: {effect: (its resistance, its weakness, its elemental shield)}, -1 for none
# (OpenMW components/esm3/loadmgef.cpp:288-346 makeResistancesMap, :365-418 makeWeaknessesMap; the shields:
# apps/openmw/mwmechanics/spellresistance.cpp:87-92; the engine's own table: aw_cast_rules.c AW_CastResistEffects)
RESISTED_BY = dict([(i, (93, 31, -1)) for i in list(range(17, 27)) + list(range(28, 37)) + list(range(85, 90)) +
                    [7, 44] + list(range(46, 57)) + [101]] +
                   [(37, (42, -1, -1)), (38, (42, -1, -1)), (14, (90, 28, 4)), (15, (92, 30, 5)),
                    (16, (91, 29, 6)), (27, (97, 35, -1)), (45, (99, -1, -1)), (132, (96, 34, -1)),
                    (133, (94, 32, -1))])
# the resisted effects with no magnitude: all or nothing (loadmgef.cpp:14-25 HardcodedFlags, 0x8 NoMagnitude;
# spellresistance.cpp:58-66)
NO_MAGNITUDE = {45, 46, 132, 133}
# The gym partner's own resistances: Vori is a Nord (Morrowind.esm NPC_ vori, RNAM Nord), whose race's abilities are
# "immune to frost" (Resist Frost 100) and "resist shock_50" (Resist Shock 50) (RACE Nord NPCS and their SPEL records).
# Nothing else resists or weakens a cast on it: no birthsign, no other ability, no active effect at its spawn.
PARTNER_RESISTS = {91: 100, 92: 50}
# The partner's own roll: (Willpower + Luck / 10) x its fatigue term (spellresistance.cpp:45-47). A try whose effects
# on it meet a resistance sets both to 0 first, so that x = 0 and the roll takes nothing (:61-62): the resistance is
# its attribute alone (:71), and an effect with no magnitude lands whenever that attribute is at most 0 (:58-62).
FIX_ROLL = ('SetWillpower', 'SetLuck')
RESIST_SOURCE = ('OpenMW apps/openmw/mwmechanics/spellresistance.cpp:29-95 (the resistance: the partner\'s Resist, '
                 'Weakness and shield; its Willpower and Luck add below 1 % to an effect with a magnitude, :61-68)')
NO_DURATION = {12, 13, 57, 60, 61, 62, 63, 69, 70, 71, 72, 73}
SUMMONS = set(range(102, 117)) | {134} | set(range(137, 143))
# an effect that acts on the other effects or moves the player: its try is alone in its round
SOLO = {57, 67, 68, 60, 61, 62, 63, 118, 119} | SUMMONS
SOURCES = {
    'fortify skill': SPELLEFFECTS + ':855 (applied once as it lands), :1176 (taken off at its end)',
    'drain skill': SPELLEFFECTS + ':849 (applied once), :1171 (given back at its end)',
    'damage skill': SPELLEFFECTS + ':728 (each second, magnitude x frame time, :1359-1371; it stays)',
    'restore skill': SPELLEFFECTS + ':746 (each second, up to the base value)',
    'absorb skill': SPELLEFFECTS + ':1200 (applied once, given back at its end)',
    'fortify attribute': SPELLEFFECTS + ':835 (applied once), :1157 (taken off at its end)',
    'drain attribute': SPELLEFFECTS + ':829 (applied once), :1155 (given back at its end)',
    'damage attribute': SPELLEFFECTS + ':723 (each second; it stays)',
    'restore attribute': SPELLEFFECTS + ':744 (each second, up to the base value)',
    'absorb attribute': SPELLEFFECTS + ':1193 (applied once, given back at its end)',
    'fortify bar': SPELLEFFECTS + ':808-828 (maximum and current up, applied once), :1134-1154 (both down at its end)',
    'restore bar': SPELLEFFECTS + ':751-758 (current up each second, up to the maximum)',
    'drain bar': SPELLEFFECTS + ':777-807 (current down, applied once), :1128-1133 (given back at its end)',
    'damage bar': SPELLEFFECTS + ':697-722 (current down each second; it stays)',
    'fortify-maximum bar': SPELLEFFECTS + ':870 (maximum magicka up by a tenth of the magnitude x Intelligence), :1191',
    'bound': SPELLEFFECTS + ':660-696 (the item given and worn or held), :1100-1127 (taken back at its end)',
    'landed': 'the active effect line of dbg cast spell (aw_cast.c): it landed, with its magnitude and time left',
    'magic': 'apps/openmw/mwscript/statsextensions.cpp:1276-1303 (Get<Effect>: the magnitude of the effect on the '
             'actor, a weakness taken off its resistance), :1584-1609 (the effect each function reads)',
    'cure': SPELLEFFECTS + ':445-448 (the diseases of its kind purged as it lands)',
    'scroll': SPELLCASTING + ':288-292 (a Cast Once item is used up by its cast, unless god mode is on)',
    'spell': 'apps/openmw/mwworld/worldimp.cpp:2846-2869 (refused when the cost is over the magicka, else the cost '
             'paid before the roll), ' + SPELLCASTING + ':349-357 (the success roll)',
    'power': 'apps/openmw/mwworld/worldimp.cpp:2857-2863 (refused when used in the last 24 hours), ' + SPELLCASTING +
             ':369-371 and apps/openmw/mwmechanics/spells.cpp:200-210 (once a day: canUsePower, usePower)',
}
BAR_LOWER = {'health': 30, 'magicka': 30}      # taken off before a Restore is cast, so that it has room to show
SLACK = 5                                     # seconds after the longest effect of a round before its after read
TRY_SECONDS = 10                              # a try's give, select, cast and reads (expected, a guess until runs)
START_SECONDS = 150                           # the new game, the gym and the first reads (expected)
BATCH_SECONDS = 900                           # a batch is cut after about this many seconds
# The seconds from a try's cast ('dbg cast now') to its first read of the partner, at the least (write_try): a spell's
# 3 for its cast and 1 more once god mode is back on, a power's second cast 3 more, a scroll's 1 once it is used up (it
# lands as it is used up). An effect cast at the partner that lasts no longer is over by then, so its absence at that
# read tells nothing (v0.0.74-dev6: Weeping Wound's 3 s Drain Health, cast at 0 s and read at 4 s, was failed as never
# on the partner); a try with such an effect of more than 1 s reads the partner EARLY_READ s after its cast instead, and
# its plan keeps it (first_read; a plan without it read at FIRST_READ).
CAST_WAIT = 3
FIRST_READ = {'spell': CAST_WAIT + 1, 'power': CAST_WAIT * 2 + 1, 'scroll': 1}
EARLY_READ = 1
ROUND_TRIES = 6
PLACE_ID = 'magiccast_place'                  # an id that names no placement: dbg goto's done line says where we stand


def rel(path):
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


# ---- the catalog ----

def z(raw):
    return raw.split(b'\0')[0].decode('cp1252', 'replace')


def effects_of(fields):
    out = []
    for tag, v in fields:
        if tag == 'ENAM' and len(v) >= 24:
            eff, skill, attr = struct.unpack_from('<hbb', v)
            rng, area, dur, lo, hi = struct.unpack_from('<5i', v, 4)
            out.append({'effect': eff, 'skill': skill if eff in SKILL_FX else -1,
                        'attribute': attr if eff in ATTR_FX else -1,
                        'range': RANGES[rng] if 0 <= rng < 3 else str(rng), 'area': area, 'duration': dur,
                        'min': lo, 'max': hi})
    return out


def read_catalog(data_files):
    """The spells, powers and scrolls of the three masters, a later master's record in place of an earlier one."""
    from mwad.esm import records, subrecords, is_deleted
    from mwad.paths import child_ci
    spells, books, ench = {}, {}, {}
    for master in MASTERS:
        path = child_ci(Path(data_files), master, required=True)
        for kind, flags, payload in records(path.read_bytes()):
            if kind not in ('SPEL', 'BOOK', 'ENCH'):
                continue
            fields = list(subrecords(payload))
            ident = next((z(v) for t, v in fields if t == 'NAME'), '')
            if not ident:
                continue
            table = {'SPEL': spells, 'BOOK': books, 'ENCH': ench}[kind]
            if is_deleted(flags, fields):
                table.pop(ident.casefold(), None)
                continue
            name = next((z(v) for t, v in fields if t == 'FNAM'), '')
            if kind == 'SPEL':
                d = next((v for t, v in fields if t == 'SPDT'), b'')
                stype, cost, sflags = struct.unpack_from('<3i', d) if len(d) >= 12 else (-1, 0, 0)
                table[ident.casefold()] = {'id': ident, 'name': name, 'type': stype, 'cost': cost, 'flags': sflags,
                                           'effects': effects_of(fields), 'master': master}
            elif kind == 'ENCH':
                d = next((v for t, v in fields if t == 'ENDT'), b'')
                etype, ecost, charge, eflags = struct.unpack_from('<4i', d) if len(d) >= 16 else (-1, 0, 0, 0)
                table[ident.casefold()] = {'id': ident, 'type': etype, 'cost': ecost, 'effects': effects_of(fields)}
            else:
                d = next((v for t, v in fields if t == 'BKDT'), b'')
                scroll = struct.unpack_from('<i', d, 12)[0] if len(d) >= 16 else 0
                enam = next((z(v) for t, v in fields if t == 'ENAM'), '')
                table[ident.casefold()] = {'id': ident, 'name': name, 'scroll': scroll, 'ench': enam, 'master': master}
    casts = []
    for s in spells.values():
        kind = SPELL_KIND.get(s['type'])
        if kind:
            casts.append({'id': s['id'], 'kind': kind, 'name': s['name'], 'master': s['master'], 'cost': s['cost'],
                          'autocalc': bool(s['flags'] & 1), 'always': bool(s['flags'] & 4), 'effects': s['effects']})
    for b in books.values():
        en = ench.get(b['ench'].casefold()) if b['scroll'] and b['ench'] else None
        if en:
            casts.append({'id': b['id'], 'kind': 'scroll', 'name': b['name'], 'master': b['master'],
                          'enchantment': en['id'], 'cast_type': en['type'], 'cost': en['cost'],
                          'effects': en['effects']})
    casts.sort(key=lambda c: (KINDS.index(c['kind']), c['id'].casefold()))
    return casts


def catalog_text(casts):
    counts = {k: sum(c['kind'] == k for c in casts) for k in KINDS}
    lines = ['{', ' "format": %s,' % json.dumps(CATALOG_FORMAT),
             ' "about": %s,' % json.dumps('Every spell, power and scroll of the three masters, read by '
                                          'tools/magic_casting.py catalog (SPEL records of type spell and power, BOOK '
                                          'records with the scroll flag and their ENCH enchantment). Effects: the '
                                          'effect index, its skill or attribute (-1 when it names none), range, area, '
                                          'duration in seconds and magnitude.'),
             ' "masters": %s,' % json.dumps(list(MASTERS)), ' "counts": %s,' % json.dumps(counts), ' "casts": [']
    lines += ['  %s%s' % (json.dumps(c, ensure_ascii=False), ',' if i < len(casts) - 1 else '')
              for i, c in enumerate(casts)]
    return '\n'.join(lines + [' ]', '}']) + '\n'


def catalog():
    data = load(CATALOG)
    return data['casts']


def effect_names():
    rows = load(PARITY)['rows']
    return {r['effect']: r for r in rows}


def effect_text(e, names):
    row = names.get(e['effect'])
    n = (row and row['masters'].get('name')) or 'effect %d' % e['effect']
    if e['skill'] >= 0:
        n += ' ' + SKILLS[e['skill']]
    if e['attribute'] >= 0:
        n += ' ' + ATTRS[e['attribute']]
    mag = '' if (e['min'], e['max']) == (0, 0) else (' %d' % e['min'] if e['min'] == e['max']
                                                     else ' %d-%d' % (e['min'], e['max']))
    dur = ' for %d s' % e['duration'] if e['duration'] > 1 else ''
    area = ' in %d ft' % e['area'] if e['area'] else ''
    return '%s%s%s%s on %s' % (n, mag, dur, area, e['range'])


# ---- the measures ----

def stat_word(name):
    return name.lower().replace(' ', '_').replace('-', '_')


GOD_COST = 100      # a spell that costs more is cast in god mode (free): a character's magicka at 100 Intelligence
PARTNER = 'vori'    # Morrowind.esm: a level 3 Nord with no script and Fight 0, spawned anew at the gym's ring per try
PARTNER_KIND = 'person'
# the effects that act on one kind of actor only: OpenMW returns Flag_Invalid for them on the other kind, and the
# effect leaves that actor at once (apps/openmw/mwmechanics/spelleffects.cpp): {effect: (the kind it acts on, lines)};
# Calm, Frenzy, Demoralize and Rally through modifyAiSetting (56-66: a Creature effect on a person or a Humanoid one on
# a creature is invalid)
ONE_KIND = {44: ('person', '616-619'),                                                   # Charm
            49: ('person', '56-66, 595-607'), 50: ('creature', '56-66, 595-607'),        # Calm
            51: ('person', '56-66, 591-594'), 52: ('creature', '56-66, 591-594'),        # Frenzy
            53: ('person', '56-66, 608-611'), 54: ('creature', '56-66, 608-611'),        # Demoralize
            55: ('person', '56-66, 612-615'), 56: ('creature', '56-66, 612-615'),        # Rally
            101: ('undead creature', '578-582'),                                         # Turn Undead
            58: ('creature', '621-627'),                                                 # Soultrap
            118: ('creature', '537-542'), 119: ('person', '537-542')}                    # Command
ONE_KIND_SOURCE = 'OpenMW apps/openmw/mwmechanics/spelleffects.cpp:%s drops it there'
# the effects that take a bar of their target down each second: the elemental damage, poison and the absorbs
HARMFUL_BAR = {14: 'health', 15: 'health', 16: 'health', 27: 'health', 86: 'health', 87: 'magicka', 88: 'fatigue'}
# what takes health off: each second (the elemental damage, Damage Health, Poison, Absorb Health) or once (Drain
# Health). A try that can take off more than its target holds raises that target's health first (ModHealth: the
# maximum and the current up, OpenMW statsextensions.cpp:288-297, the engine's AW_ActorModStat), so that no death
# stops the reads (scrolls-self-2 on v0.0.74-dev5: the Scroll of the Ninth Barrier's Poison killed the player).
HEALTH_EACH_SECOND = {14, 15, 16, 23, 27, 86}
HEALTH_ONCE = {18}
HEALTH_SPARE = 30          # above the loss, for the Restore tries' 30 taken off and the rounding
PARTNER_HEALTH = 40        # the partner's health assumed (Vori: 61 at the full; a guess with room)
# A Cure Common or Blight Disease purges the diseases of its kind as it lands (spelleffects.cpp:445-448; the engine's
# AW_SpellStoreRemoveType): its target is given one first (AddSpell) and read with GetCommonDisease or
# GetBlightDisease before and after the cast. The diseases: Morrowind.esm's Greenspore (common) and Ash-Chancre
# (blight), each one Drain Personality and nothing else, so that no other read moves; a cure that leaves it is followed
# by RemoveSpell at the round's end.
CURES = {69: ('greenspore', 'GetCommonDisease'), 70: ('ash-chancre', 'GetBlightDisease')}
# A Restore of the partner's skill or attribute needs a lowered value: before the try the player casts at the partner,
# in god mode (free), one spell of the masters per value with that one effect: a Damage Attribute (it stays) for an
# attribute; for a skill a Drain Skill (no Damage Skill spell exists), the longest first so that each lasts past the
# after read. The value is read before these casts too: what they took off is the room the Restore shows.
HELPER_FX = {74: 22, 78: 21}
HELPER_SECONDS = 4         # a helper's give, select, cast and the wait for its bolt (expected)
# A spell try's magicka topped up before its cast, before any lowering of its own (ModCurrentMagicka: the current only,
# never above the maximum; the engine's AW_ActorModCurrent, OpenMW apps/openmw/mwscript/statsextensions.cpp:304-343):
# the other tries of its round spent theirs. No try that reads the magicka shares a round with a cast (clashes), so
# the top-up moves no read of another try. Only where the round's casts before it and its own cost more than
# ROUND_MAGICKA, the magicka each round starts with (dbg restorestats; 100 after dbg maxstats, read so on v0.0.74-dev6).
TOP_UP = 'player->ModCurrentMagicka %d' % GOD_COST
ROUND_MAGICKA = 100


def getter(name):
    """The partner's console read of a skill, attribute or bar: "partner GetAcrobatics" (its answer: getacrobatics ->
    N)."""
    return 'partner Get' + name.replace(' ', '').replace('-', '')


def measure_of(e):
    """(kind, what, probes {phase: [probe]}, lower [(bar, amount)], source key) of one effect. A probe on the player is
    the words after "assert" and before the operator: "skill acrobatics", "health", "item bound_dagger"; a probe on
    the gym partner (touch and target) starts with "partner" and is a console read: "partner GetHealth",
    "partner GetEffect 14"."""
    i = e['effect']
    if e['range'] != 'self':
        return partner_measure(e)
    if i in SKILL_FX:
        how, p = SKILL_FX[i], 'skill ' + stat_word(SKILLS[e['skill']])
        if how in ('fortify', 'drain', 'absorb'):
            return how, p, {'before': [p], 'during': [p], 'after': [p]}, [], how + ' skill'
        return how, p, {'before': [p], 'after': [p]}, [], how + ' skill'
    if i in ATTR_FX:
        how, p = ATTR_FX[i], 'attribute ' + stat_word(ATTRS[e['attribute']])
        if how in ('fortify', 'drain', 'absorb'):
            return how, p, {'before': [p], 'during': [p], 'after': [p]}, [], how + ' attribute'
        return how, p, {'before': [p], 'after': [p]}, [], how + ' attribute'
    if i in BAR_FX:
        bar, how = BAR_FX[i]
        if how == 'fortify-maximum':
            return how, bar, {'before': [bar, 'attribute intelligence'], 'during': [bar], 'after': [bar]}, [], \
                'fortify-maximum bar'
        if how in ('fortify', 'drain'):
            return how, bar, {'before': [bar], 'during': [bar], 'after': [bar]}, [], how + ' bar'
        lower = [(bar, BAR_LOWER[bar])] if how == 'restore' and bar in BAR_LOWER else []
        return how, bar, {'before': [bar], 'after': [bar]}, lower, how + ' bar'
    if i in BOUND_FX:
        ps = ['item ' + x for x in BOUND_FX[i]]
        return 'bound', ' '.join(BOUND_FX[i]), {'before': ps, 'during': ps, 'after': ps}, [], 'bound'
    if i in MAGIC_FX:
        p = 'player Get' + MAGIC_FX[i][0]
        return 'magic', p, {'before': [p], 'during': [p], 'after': [p]}, [], 'magic'
    if i in CURES:
        p = 'player ' + CURES[i][1]
        return 'cure', p, {'before': [p], 'after': [p]}, [], 'cure'
    return 'landed', 'the active effect line', {}, [], 'landed'


def partner_measure(e):
    """The measure of an effect cast on touch or target at the gym partner: its value read with the console's getters
    before, during and after, and whether the effect is on it (GetEffect N) during and after."""
    i = e['effect']
    land = 'partner GetEffect %d' % i
    if i in SKILL_FX:
        how, p, src = SKILL_FX[i], getter(SKILLS[e['skill']]), SKILL_FX[i] + ' skill'
    elif i in ATTR_FX:
        how, p, src = ATTR_FX[i], getter(ATTRS[e['attribute']]), ATTR_FX[i] + ' attribute'
    elif i in BAR_FX and BAR_FX[i][1] != 'fortify-maximum':
        bar, how = BAR_FX[i]
        p, src = getter(bar.capitalize()), how + ' bar'
    elif i in HARMFUL_BAR:
        how, p, src = 'damage', getter(HARMFUL_BAR[i].capitalize()), 'damage bar'
    elif i in MAGIC_FX:
        how, p, src = 'magic', getter(MAGIC_FX[i][0]), 'magic'
    elif i in CURES:
        how, p, src = 'cure', 'partner ' + CURES[i][1], 'cure'
    else:
        return 'landed', 'whether the effect is on the partner', {'during': [land], 'after': [land]}, [], 'landed'
    if how in ('fortify', 'drain', 'absorb', 'magic'):
        probes = {'before': [p], 'during': [p, land], 'after': [p, land]}
    else:
        probes = {'before': [p], 'during': [land], 'after': [p, land]}
    lower = [(p, 30)] if how == 'restore' and src == 'restore bar' else []
    return how, p, probes, lower, src


def on_partner(c):
    return any(e['range'] != 'self' for e in c['effects'])


def fixes_roll(c):
    """A try whose effects on the partner meet a resistance sets the partner's Willpower and Luck to 0 first (FIX_ROLL),
    unless one of them reads or changes either."""
    fx = [e for e in c['effects'] if e['range'] != 'self']
    return any(e['effect'] in RESISTED_BY for e in fx) and not any(e['attribute'] in (2, 7) for e in fx)


_HELPERS = {}


def helper_spell(effect, arg):
    """The id of the spell the player casts at the partner to lower ARG (an attribute or skill index) before a Restore
    (HELPER_FX[EFFECT]), and its duration: one effect, on touch or target, a spell of the masters; a Damage Attribute the
    cheapest, a Drain Skill the longest. None when the masters hold none."""
    if not _HELPERS:
        for c in catalog():
            if c['kind'] != 'spell' or len(c['effects']) != 1 or not batchable(c):
                continue
            e = c['effects'][0]
            if e['range'] == 'self' or e['effect'] not in HELPER_FX.values():
                continue
            key = (e['effect'], max(e['skill'], e['attribute']))
            rank_of = (c['cost'], c['id'].casefold()) if e['effect'] == 22 else (-e['duration'], c['cost'],
                                                                                   c['id'].casefold())
            if key not in _HELPERS or rank_of < _HELPERS[key][0]:
                _HELPERS[key] = (rank_of, c['id'], e['duration'])
    got = _HELPERS.get((HELPER_FX[effect], arg))
    return (got[1], got[2]) if got else None


def restore_helpers(c):
    """[(the partner's probe, the helper spell id)] of the Restores of skills and attributes cast C lands on the
    partner, in the order they are cast: the Damage Attributes first, then the Drain Skills, the longest first."""
    out, seen = [], set()
    for e in c['effects']:
        if e['range'] == 'self' or e['effect'] not in HELPER_FX:
            continue
        arg = max(e['skill'], e['attribute'])
        h = helper_spell(e['effect'], arg)
        p = partner_measure(e)[1]
        if h and p not in seen:
            seen.add(p)
            out.append((0 if e['effect'] == 74 else 1, -h[1], p, h[0]))
    return [(p, hid) for _, _, p, hid in sorted(out, key=lambda x: (x[0], x[1]))]


def diseases(c):
    """[(who, the disease's id, its read)] a cure of cast C needs on its target first (CURES): who is 'player' on self,
    the partner on touch or target."""
    out = []
    for e in c['effects']:
        if e['effect'] in CURES:
            who = 'player' if e['range'] == 'self' else PARTNER
            item = (who, CURES[e['effect']][0], CURES[e['effect']][1])
            if item not in out:
                out.append(item)
    return out


def health_loss(c, player=True):
    """The most health the cast C can take off the player (PLAYER: its effects on self, and those of an area, which
    can reach him at the partner's distance) or off the partner (the effects on touch or target)."""
    out = 0
    for e in c['effects']:
        if player and not (e['range'] == 'self' or e['area']):
            continue
        if not player and e['range'] == 'self':
            continue
        top = max(e['min'], e['max'])
        if e['effect'] in HEALTH_EACH_SECOND:
            out += top * max(1, e['duration'])
        elif e['effect'] in HEALTH_ONCE:
            out += top
    return out


def probe_step(p):
    """The script step of a probe."""
    if p.startswith('partner '):
        return '%s->%s' % (PARTNER, p[len('partner '):])
    if p.startswith('player '):
        return 'player->%s' % p[len('player '):]
    return 'assert %s >= 0' % p


def console_read(p):
    """A probe read from a console line's answer (the partner's, or a script function's on the player)."""
    return p.startswith(('partner ', 'player '))


def lower_step(target, amount):
    if target.startswith('partner Get'):
        return '%s->ModCurrent%s -%d' % (PARTNER, target[len('partner Get'):], amount)
    return 'player->ModCurrent%s -%d' % (target.capitalize(), amount)


def domains(c):
    """What a try reads or changes: two tries that share one never share a round."""
    out = {('item', c['id'].lower())}
    if on_partner(c):   # each try on the partner spawns its own: alone in its round
        out.add(('solo',))
    if c['kind'] != 'scroll':   # its magicka is read around its own cast
        out.add(('casts',))
    for e in c['effects']:
        out.add(('fx', e['effect'], max(e['skill'], e['attribute'])))
        if e['effect'] in SOLO or (e['effect'] in CURES and e['range'] == 'self'):   # a cure: a disease on the player
            out.add(('solo',))
        kind, what, probes, lower, _ = measure_of(e)
        for ps in probes.values():
            out.update(('read', p) for p in ps)
        out.update(('read', b) for b, _ in lower)
        if health_loss({'effects': [e]}):   # it moves the player's health, which another try may read
            out.add(('read', 'health'))
        if e['effect'] in SHIELD_OF and e['range'] == 'self':   # a shield moves its resistance's function too
            out.add(('read', 'player Get' + SHIELD_OF[e['effect']]))
        if e['effect'] in ATTR_FX and e['attribute'] >= 0:   # the bars an attribute sets the maximum of
            a = ATTRS[e['attribute']]
            if a == 'Intelligence':
                out.add(('read', 'magicka'))
            if a in ('Strength', 'Willpower', 'Agility', 'Endurance'):
                out.add(('read', 'fatigue'))
    if ('read', 'magicka') in out:
        out.add(('magicka-effect',))
    return out


def clashes(a, b):
    """Two tries share no round when either is alone, they read or change the same thing, or one moves the magicka
    another's cast is judged by."""
    if ('solo',) in a or ('solo',) in b:
        return True
    if (('casts',) in a and ('magicka-effect',) in b) or (('casts',) in b and ('magicka-effect',) in a):
        return True
    return bool((a & b) - {('casts',), ('magicka-effect',)})


WAIT_CAP = 240    # a round waits out effects up to this long (the longest scroll's); a longer one's end is not read


def lingers(e):
    """An effect that outlasts any round's wait: its rise is read, its end is not, and it is taken off after."""
    return e['duration'] > WAIT_CAP


def seconds(c):
    """How long the round waits for the try's effects: the longest that ends within WAIT_CAP (a lingering one is not
    waited for: its end is not read)."""
    return max([1 if lingers(e) else max(1, e['duration']) for e in c['effects']] or [1])


def batchable(c):
    """A cast a batch can name: an id in plain ASCII (the console reads its own code page; an id with another
    character, as the one with a typographic apostrophe, is left for a later pass and shows as not tried)."""
    return all(32 <= ord(ch) < 127 and ch not in '"|;' for ch in c['id'])


def qid(cid):
    """An id as a console word: in quotes when it holds a space."""
    return '"%s"' % cid if ' ' in cid else cid


# ---- the batches ----

def selfcast(c):
    return c['effects'] and all(e['range'] == 'self' for e in c['effects'])


FIRST = 'sc_icarianflight'
MOVERS = {60, 61, 62, 63}     # Mark, Recall and the Interventions: the player may leave the gym, so they come last


def rank(c):
    """The order of the batches: every effect read (0), some read (1), none read yet (2), the movers last (3)."""
    if any(e['effect'] in MOVERS for e in c['effects']):
        return 3
    read = [reads_it(e) for e in c['effects']]
    return 0 if all(read) else 1 if any(read) else 2


def reads_it(e):
    """Whether a run can judge what the effect does (not only that it landed): a Restore of fatigue, or a loss of the
    partner's, is not told apart from fatigue coming back by itself, and a Restore of the player's skill or attribute
    needs a damaged value first (the partner's is lowered by a helper cast)."""
    kind, what = measure_of(e)[:2]
    if kind == 'landed' or (kind == 'restore' and e['effect'] == 77):
        return False
    if kind == 'restore' and e['effect'] in HELPER_FX:   # a helper cast lowers the partner's value; the player's not yet
        return e['range'] != 'self' and bool(helper_spell(e['effect'], max(e['skill'], e['attribute'])))
    if e['range'] != 'self' and kind in ('damage', 'drain', 'absorb'):   # fatigue comes back by itself
        return what != getter('Fatigue')
    return True


GROUPS = (('scrolls-self', 'scroll', False), ('scrolls-partner', 'scroll', True), ('spells-self', 'spell', False),
          ('spells-partner', 'spell', True), ('powers', 'power', None))
COMMITTED = ('scrolls-self', 'scrolls-partner')   # the batch files kept in tests/magic/batches; the rest on demand
# THE RETRY BATCHES (MAGIC-ACTOR-MAGICKA-NOT-LOWERED-74, MAGIC-DAMAGE-ATTRIBUTE-SHORT-74): casts tried again together on
# a new image, kept in tests/magic/batches beside the scroll batches. retry-dev6: the casts of the 36 effect rows the
# v0.0.74-dev6 runs left FAILED once judged again by the tracker of 3abbc1491 (Damage Attribute 14, Drain Magicka 6,
# Damage Magicka 4, Drain Health 3, Shock Damage 2, Absorb Magicka 2, Fire Damage, Damage Health, Poison, Paralyze and
# Drain Attribute 1 each): a Damage Attribute that took far less than its magnitude each second, an actor's magicka
# that a Damage, Drain or Absorb left as it was, and the effects over before their first read (FIRST_READ). Each is
# cast at the gym partner from the place every batch reads (dbg goto): map gym, Interior, local -36 0 16, facing E 090,
# pitch 0.
RETRY = {'retry-dev6': (
    ('scroll', 'sc_blackdespair'), ('scroll', 'sc_blackfate'), ('scroll', 'sc_blackmind'),
    ('scroll', 'sc_blackscorn'), ('scroll', 'sc_blacksloth'), ('scroll', 'sc_blackstorm'),
    ('scroll', 'sc_blackweakness'), ('scroll', 'sc_manarape'),
    ('spell', 'absorb spell points'), ('spell', 'ash curse: spell points'), ('spell', 'curse spell points'),
    ('spell', 'dratha_spite'), ('spell', 'drain blood'), ('spell', 'dread curse: intelligence'),
    ('spell', 'dread curse: spell points'), ('spell', 'dread curse: strength'), ('spell', 'flay spirit'),
    ('spell', 'gash spirit'), ('spell', 'magicka leech'), ('spell', 'prox_mine_life'), ('spell', 'shockbite'),
    ('spell', 'sp_glyphofweakness'), ('spell', 'spell drain'), ('spell', 'spider touch'),
    ('spell', 'trap_fire00'), ('spell', 'trap_health00'), ('spell', 'trap_shock00'), ('spell', 'viperbolt'),
    ('spell', 'weeping wound'), ('spell', 'wild flay spirit'), ('spell', 'wild strain'),
    ('spell', 'wounding touch'), ('spell', 'wrath of araynys'), ('spell', 'wrath of gilvoth'),
    ('spell', 'wrath of tureynul'))}
RETRY_PLACE = 'map gym, Interior, local -36 0 16, facing E 090, pitch 0'


def batch_plan(casts=None, groups=None):
    """{batch name: [rounds]}: per group (the scrolls cast on self, the scrolls with an effect on touch or target, the
    same for spells, the powers) the tries in rounds of tries that read nothing in common, each batch about
    BATCH_SECONDS long. The Scroll of Icarian Flight comes alone first; then the tries whose every effect is read,
    those with some read, those with none, the ones that may move the player last; in each, the longest first."""
    casts = catalog() if casts is None else casts
    out = {}
    for prefix, kind, partner in GROUPS:
        if groups is not None and prefix not in groups:
            continue
        todo = [c for c in casts if c['kind'] == kind and c['effects'] and batchable(c) and
                (partner is None or on_partner(c) == partner)]
        out.update(group_plan(prefix, todo))
    return out


def retry_plan(casts=None):
    """{batch name: [rounds]} of the retry batches (RETRY), and the RETRY casts that are no batchable cast of the
    catalog: (plans, missing)."""
    casts = catalog() if casts is None else casts
    by = {(c['kind'], c['id'].lower()): c for c in casts if c['effects'] and batchable(c)}
    plans, missing = {}, []
    for prefix, keys in RETRY.items():
        missing += ['%s %s' % k for k in keys if k not in by]
        plans.update(group_plan(prefix, [by[k] for k in keys if k in by]))
    return plans, missing


def group_plan(prefix, todo):
    first = [c for c in todo if c['id'].lower() == FIRST]
    rest = sorted((c for c in todo if c['id'].lower() != FIRST), key=lambda c: (rank(c), -seconds(c),
                                                                                c['id'].casefold()))
    rounds = [[c] for c in first]
    open_rounds = []
    for c in rest:
        d = domains(c)
        for r in open_rounds:
            if len(r) < ROUND_TRIES and rank(r[0]) == rank(c) and seconds(c) <= seconds(r[0]) and \
                    not any(clashes(d, domains(x)) for x in r):
                r.append(c)
                break
        else:
            r = [c]
            open_rounds.append(r)
            rounds.append(r)
    batches, cur, t = {}, [], START_SECONDS
    for r in rounds:
        rt = round_seconds(r)
        if cur and t + rt > BATCH_SECONDS:
            batches['%s-%d' % (prefix, len(batches) + 1)] = cur
            cur, t = [], START_SECONDS
        cur.append(r)
        t += rt
    if cur:
        batches['%s-%d' % (prefix, len(batches) + 1)] = cur
    return batches


def paid(c):
    """The magicka try C spends: a spell's cost, unless it is cast in god mode (over GOD_COST). A try the round's
    earlier ones leave short tops the player's magicka up first (TOP_UP), so that none is refused for the magicka they
    spent (v0.0.74-dev6: 54 spell tries refused so, 55 effects not landed)."""
    return c.get('cost', 0) if c['kind'] == 'spell' and c.get('cost', 0) <= GOD_COST else 0


def round_seconds(r):
    return sum(try_seconds(c) for c in r) + max(seconds(c) for c in r) + SLACK + 2


def try_seconds(c):
    """A try's own steps (expected): the give, reads, select and cast; a partner's spawn; a power's second cast; the
    helper casts before a Restore on the partner; a cure's disease given."""
    return TRY_SECONDS + (5 if on_partner(c) else 0) + (5 if c['kind'] == 'power' else 0) + \
        HELPER_SECONDS * len(restore_helpers(c) if on_partner(c) else []) + (1 if diseases(c) else 0)


def batch_seconds(rounds):
    return START_SECONDS + sum(round_seconds(r) for r in rounds)


LINE_MAX = 255           # a script file's line, its comments included (docs/FS-UAE-DEVELOPMENT.md "Scripts")
FILE_MAX = 64 * 1024     # a script file's size
COMMENT_WIDTH = 116


class Script:
    def __init__(self):
        self.lines = []

    def add(self, text):
        self.lines.append(text)
        return len(self.lines)

    def comment(self, text):
        """TEXT as comment lines of at most COMMENT_WIDTH characters each (the engine refuses a whole script for one
        line over LINE_MAX, a comment's too)."""
        import textwrap
        for part in textwrap.wrap(text, COMMENT_WIDTH - 2, break_long_words=True, break_on_hyphens=False) or ['']:
            self.add('# ' + part)


def write_try(s, c, n, ri, names, spent=0):
    """The steps of try N (cast C, round RI) into the script S; its plan: the script line of every read, the give, the
    cast and the reports. A scroll: given, selected as a magic item, cast, used up. A spell or power: learnt,
    selected, its counts and magicka read around the cast; a power cast twice (the second refused: once a day). On
    touch or target: a new gym partner first, god mode off for the cast only (a struck partner fights back); its
    Willpower and Luck at 0 when a resistance meets the cast (FIX_ROLL), its values lowered by helper casts before a
    Restore (HELPER_FX). A cure: a disease on its target first (CURES). A spell or power with an effect on the partner
    that is over before the first read (FIRST_READ): its reads EARLY_READ s after the cast, in its wait."""
    cid = c['id'].lower()
    partner = on_partner(c)
    early = bool(EARLY_READ) and partner and c['kind'] != 'scroll' and any(
        e['range'] != 'self' and EARLY_READ < e['duration'] <= FIRST_READ[c['kind']] for e in c['effects'])
    t = {'try': n, 'round': ri, 'kind': c['kind'], 'id': c['id'], 'name': c['name'],
         'effects': c['effects'], 'reads': {'before': [], 'during': [], 'after': []}, 'lower': []}
    s.comment('try %d: %s (%s): %s' % (n, c['name'], c['id'], '; '.join(effect_text(e, names)
                                                                        for e in c['effects'])))
    if partner:
        s.add('dbg despawn all')
        t['partner'] = [PARTNER, s.add('dbg gym spawn %s' % PARTNER)]
        s.add('sleep 3')
        loss = health_loss(c, player=False)
        if loss >= PARTNER_HEALTH:   # the partner lives through the cast, so its reads after it answer
            t['partner_health_up'] = [loss + HEALTH_SPARE, s.add('%s->ModHealth %d' % (PARTNER, loss + HEALTH_SPARE))]
        if fixes_roll(c):   # its own roll takes nothing: the resistance is its attribute alone (FIX_ROLL)
            t['fixed_roll'] = [s.add('%s->%s 0' % (PARTNER, f)) for f in FIX_ROLL]
            for f in FIX_ROLL:   # read back: a set the console did not keep leaves the roll as it was
                p = 'partner Get' + f[len('Set'):]
                t['reads']['before'].append([p, s.add(probe_step(p))])
        helpers = restore_helpers(c)
        if helpers:   # each value a Restore of the try raises is lowered first (HELPER_FX), read before and after
            t['reads']['base'] = [[p, s.add(probe_step(p))] for p, _ in helpers]
            s.add('dbg godmode on')
            t['helpers'] = []
            for p, hid in helpers:
                s.add('dbg give spell %s' % qid(hid.lower()))
                s.add('sleep 1')
                s.add('dbg cast spell %s' % qid(hid.lower()))
                s.add('waitfor line "Selected " timeout 5')
                t['helpers'].append([p, hid, s.add('dbg cast now')])
                s.add('sleep 2')
    loss = health_loss(c)
    if loss:   # the player lives through his own cast (its health read after the raise)
        t['health_up'] = [loss + HEALTH_SPARE, s.add('player->ModHealth %d' % (loss + HEALTH_SPARE)),
                          s.add('assert health >= 0')]
    if c['kind'] == 'scroll':
        t['give'] = s.add('dbg give %s 1' % cid)
        s.add('waitfor item %s >= 1 timeout 10' % cid)
    else:
        t['give'] = s.add('dbg give spell %s' % qid(cid))
        s.add('sleep 1')
        if spent and spent + paid(c) > ROUND_MAGICKA:   # what the round's earlier tries spent, back first (TOP_UP)
            t['topped_up'] = s.add(TOP_UP)
    probes = {'before': [], 'during': [], 'after': []}
    for e in c['effects']:
        _, _, ps, lower, _ = measure_of(e)
        for phase, xs in ps.items():
            probes[phase] += [x for x in xs if x not in probes[phase]]
        for target, amount in lower:
            if target not in [b for b, _, _ in t['lower']]:
                t['lower'].append([target, amount, s.add(lower_step(target, amount))])
    if diseases(c):   # a cure's disease on its target first (CURES), read before the cast
        t['diseases'] = [[who, d, s.add('%s->AddSpell %s' % (who, d))] for who, d, _ in diseases(c)]
        s.add('sleep 1')
    if c['kind'] == 'scroll':
        t['reads']['before'].append(['item ' + cid, s.add('assert item %s >= 0' % cid)])
    for p in probes['before']:
        t['reads']['before'].append([p, s.add(probe_step(p))])
    if c['kind'] == 'scroll':
        s.add('aw_magic select %s' % cid)
        s.add('sleep 1')
    else:
        t['select'] = s.add('dbg cast spell %s' % qid(cid))
        s.add('waitfor line "Selected " timeout 5')
        t['report_before'] = s.add('dbg cast spell')
        t['reads']['before'].append(['magicka', s.add('assert magicka >= 0')])
    costly = c['kind'] != 'scroll' and c.get('cost', 0) > GOD_COST
    if costly:   # more than the magicka a character at 100 Intelligence holds: cast free, its effects still read
        t['godmode'] = s.add('dbg godmode on')
    elif partner:
        s.add('dbg godmode off')
    t['cast'] = s.add('dbg cast now')
    if c['kind'] == 'scroll':
        t['used'] = s.add('waitfor item %s = 0 timeout 20' % cid)
    elif early:   # the partner read before its short effect is over, the cast's wait kept
        t['used'] = s.add('sleep %d' % EARLY_READ)
        for p in probes['during']:
            t['reads']['during'].append([p, s.add(probe_step(p))])
        s.add('sleep %d' % (CAST_WAIT - EARLY_READ))
        t['reads']['during'].append(['magicka', s.add('assert magicka >= 0')])
    else:
        t['used'] = s.add('sleep %d' % CAST_WAIT)
        t['reads']['during'].append(['magicka', s.add('assert magicka >= 0')])
    if costly and not partner:
        s.add('dbg godmode off')
    if c['kind'] == 'power':   # the same power again at once, god mode still off: refused, once a day
        t['report_first'] = s.add('dbg cast spell')
        s.add('dbg cast now')
        s.add('sleep 3')
    if partner:
        s.add('dbg godmode on')
        s.add('sleep 1')
    if early:
        t['first_read'] = EARLY_READ   # else FIRST_READ by its kind (first_read)
    else:
        for p in probes['during']:
            t['reads']['during'].append([p, s.add(probe_step(p))])
    t['report_during'] = s.add('dbg cast spell')
    held = max([e['duration'] for e in c['effects'] if e['effect'] == PARALYZE and e['range'] != 'self'] or [0])
    if partner and held >= HELD_MIN:   # the partner's swings while it is held are this step's lines
        t['held'] = [held - 3, s.add('sleep %d' % (held - 3))]
    t['probes_after'] = probes['after']
    return t


def batch_text(name, rounds):
    """(the session text of batch NAME, its plan): the script magic/NAME and the harness lines that run it."""
    names = effect_names()
    s = Script()
    script = 'magic/' + name
    if all(c['kind'] == 'scroll' for r in rounds for c in r):
        how = 'given, read, selected, cast, used up, read again with the active effects'
    else:
        how = 'learnt, read, selected, its counts and magicka read, cast, read again with the active effects'
    s.comment('%s: the casting tracker\'s batch %s (tools/magic_casting.py batch %s; do not edit: regenerate). A new '
              'game as Hors, the stats gym, god mode off; then each round: the tries one after the other (%s), the '
              'longest effect waited out, every try read a last time. The verdict: tools/magic_casting.py verdict '
              'RUN.' % (script, name, name, how))
    s.add('dbg aw hors 0')
    s.add('waitfor line "walked out of the census office, at Seyda Neen" timeout 120')
    s.add('sleep 2')
    s.add('waitfor loaded timeout 300')
    s.add('dbg gym')
    s.add('waitfor map gym timeout 120')
    s.add('waitfor line "Gym: in the stats gym" timeout 120')
    s.add('waitfor loaded timeout 120')
    s.add('dbg godmode off')
    s.add('waitfor line "godmode OFF" timeout 5')
    head = {'ver': s.add('dbg ver')}
    head['place'] = s.add('dbg goto %s' % PLACE_ID)
    s.add('waitfor line "goto: done: " timeout 10')
    if any(c['kind'] != 'scroll' for r in rounds for c in r):
        # every skill and attribute at 100, so that a spell's roll and its magicka rarely stop its effect from being
        # read; the roll itself is the casting station's (docs/STATS_GYM.md)
        head['maxstats'] = s.add('dbg maxstats')
    tries, n = [], 0
    for ri, r in enumerate(rounds, 1):
        wait = max(seconds(c) for c in r) + SLACK
        s.comment('round %d: %s; %d s after the last cast' % (ri, ', '.join(c['id'] for c in r), wait))
        s.add('dbg restorestats')
        mine, spent = [], 0
        for c in r:
            n += 1
            t = write_try(s, c, n, ri, names, spent)
            spent += paid(c)
            mine.append(t)
        t_wait = s.add('sleep %d' % max(1, wait - sum(t.get('held', [0])[0] for t in mine)))
        for t in mine:
            t['wait'] = [wait, t_wait]
            for p in t.pop('probes_after'):
                t['reads']['after'].append([p, s.add(probe_step(p))])
        after = s.add('dbg cast spell')
        for t in mine:
            t['report_after'] = after
        for c, t in zip(r, mine):   # an effect that outlasts the wait is taken off, so no later read sees it
            if c['kind'] != 'scroll' and any(lingers(e) for e in c['effects']):
                t['removed'] = s.add('player->RemoveSpellEffects %s' % qid(c['id'].lower()))
            for who, d, _ in t.get('diseases', []):   # a disease no cure took stays off the later rounds
                if who == 'player':
                    t.setdefault('cleared', []).append(s.add('player->RemoveSpell %s' % d))
        tries += mine
    expected = batch_seconds(rounds)
    plan = {'batch': name, 'script': script + '.awdbg', 'tries': len(tries), 'expected_s': expected, 'head': head}
    out = ['# tests/magic/batches/%s.session: the casting tracker\'s batch %s, %d tries in %d rounds, about %d min '
           '(generated by tools/magic_casting.py batch %s; do not edit: regenerate)' % (
               name, name, len(tries), len(rounds), (expected + 59) // 60, name),
           '# Run from map seyda at 32 MB Fast, remote console on; read with tools/magic_casting.py verdict RUN.']
    if any(name.startswith(prefix + '-') for prefix in RETRY):
        out.append('# A retry batch (RETRY in tools/magic_casting.py): the casts at the gym partner from %s.' % RETRY_PLACE)
    out += ['# magiccast batch %s' % json.dumps(plan, separators=(',', ':'))]
    out += ['# magiccast try %s' % json.dumps(t, separators=(',', ':'), ensure_ascii=False) for t in tries]
    out.append('awdbg %s %d' % (script, len(s.lines)))
    out += s.lines
    out += ['until loaded 180', 'script %s timeout %d continue' % (script, int(expected * 2 + 600))]
    text = '\n'.join(out) + '\n'
    bad = script_problems(text)
    if bad:   # never a batch the engine would refuse whole
        raise ValueError('batch %s: %s' % (name, '; '.join(bad)))
    return text, plan, tries


def batch_files(casts=None):
    """{relative path: text} of every batch file kept in the tree (the scroll batches and the retry batches, RETRY; the
    spell and power batches are written on demand with tools/magic_casting.py batch NAME --out FILE)."""
    plans = dict(batch_plan(casts, COMMITTED))
    plans.update(retry_plan(casts)[0])
    return {'%s/%s.session' % (BATCH_DIR, name): batch_text(name, rounds)[0] for name, rounds in plans.items()}


def script_problems(text):
    """What the engine would refuse in the script files of a batch text, before anything of it runs
    (docs/FS-UAE-DEVELOPMENT.md "Scripts"): a line over LINE_MAX characters, a comment's too, a file over FILE_MAX
    bytes, an awdbg count that does not hold. A list of lines naming the file line and the script line."""
    problems, lines, at = [], text.split('\n'), 0
    while at < len(lines):
        line = lines[at]
        at += 1
        if not line.startswith('awdbg '):
            continue
        words = line.split()
        if len(words) != 3 or not words[2].isdigit():
            problems.append('line %d: an awdbg line without NAME and a count' % at)
            continue
        count = int(words[2])
        body = lines[at:at + count]
        if len(body) != count:
            problems.append('line %d: awdbg %s counts %d lines, %d follow' % (at, words[1], count, len(body)))
        for k, x in enumerate(body, 1):
            if len(x) > LINE_MAX:
                problems.append('line %d (script %s line %d): %d characters, over %d: the engine refuses the whole '
                                'script' % (at + k, words[1], k, len(x), LINE_MAX))
        size = len(('\n'.join(body) + '\n').encode('utf-8'))
        if size > FILE_MAX:
            problems.append('script %s: %d bytes, over %d' % (words[1], size, FILE_MAX))
        at += count
    return problems


def check_steps(text):
    """Problems of the script of a batch text: what the engine refuses whole (script_problems), then every step by the
    macro library's step reader."""
    from macro_library import parse_step, StepError
    problems, lines, inside = script_problems(text), text.split('\n'), 0
    for no, line in enumerate(lines, 1):
        if line.startswith('awdbg '):
            inside = int(line.split()[2])
            continue
        if inside:
            inside -= 1
            if line.startswith('#') or line.startswith('//') or not line.strip():
                continue
            try:
                parse_step(line)
            except StepError as error:
                problems.append('line %d: %s: %s' % (no, line, error))
    return problems


# ---- the verdict ----

STEP = re.compile(r'batch (?P<batch>\S+) step (?P<k>\d+)/(?P<n>\d+) (?P<state>[a-z-]+) in (?P<secs>[0-9.]+) s: '
                  r'(?P<body>.*) at (?P<script>\S+?):(?P<line>\d+)(?P<again>, again)?\s*$')
EFFECT_LINE = re.compile(r'^ effect (?P<effect>\d+) arg (?P<arg>-?\d+) magnitude (?P<mag>-?\d+)'
                         r'(?: (?P<left>-?\d+) s left(?P<item> \(an item\'s\))?| worn| debug)?')
PLACE = re.compile(r'\bmap \S+, (?:Interior|Exterior), .*?local -?\d+ -?\d+ -?\d+(?:, global -?\d+ -?\d+ -?\d+)?'
                   r'(?:, facing [A-Z]{1,2} \d{3} P:-?\d+)?')
NUMBER = re.compile(r'-?\d+(?:\.\d+)?')
BUILD_RUN = re.compile(r'(?P<date>\d{4}_\d\d_\d\d)_(?P<version>v\d+\.\d+\.\d+(?:-(?:dev|rc)\d+)?)_\S*?_(?P<commit>[0-9a-f]{7,40})$')
RUN_STAMP = re.compile(r'(?P<date>\d{4}-\d\d-\d\d) (?P<hm>\d\d:\d\d) [+-]\d{4} / (?P<udate>\d{4}-\d\d-\d\d) '
                       r'(?P<utime>\d\d:\d\d) UTC')


def split_body(body):
    """(the step's text, its detail) of a step line's body "TEXT (DETAIL)"."""
    if not body.endswith(')'):
        return body, ''
    depth = 0
    for i in range(len(body) - 1, -1, -1):
        if body[i] == ')':
            depth += 1
        elif body[i] == '(':
            depth -= 1
            if depth == 0:
                return body[:i].rstrip(), body[i + 1:-1]
    return body, ''


def read_console(lines, script):
    """({script line: step record}, {script line: [the lines printed before that step's line]}) of the steps of the
    script SCRIPT in the console lines LINES; a step seen twice keeps its last line; a step after the player's death
    (the engine's "You have died.") is marked dead."""
    steps, printed, since, dead = {}, {}, [], False
    for raw in lines:
        m = STEP.search(raw)
        if not m:
            since.append(raw.rstrip('\r\n'))
            dead = dead or raw.strip().startswith(DEATH)
            continue
        before = raw[:m.start()]
        if before.strip():
            since.append(before)
            dead = dead or before.strip().startswith(DEATH)
        if m.group('script') != script:
            since = []
            continue
        text, detail = split_body(m.group('body'))
        no = int(m.group('line'))
        steps[no] = {'state': m.group('state'), 'secs': float(m.group('secs')), 'text': text, 'detail': detail,
                     'again': bool(m.group('again'))}
        if dead:   # the player died before this step's line
            steps[no]['dead'] = True
        printed[no] = since
        since = []
    return steps, printed


def seen_values(step):
    """The numbers the step saw (its detail, an "assert failed: " one too): [current, maximum] for a bar, [count] for
    an item, [value] for a skill or attribute; None when the step never ran or saw nothing it can read."""
    if not step:
        return None
    d = step['detail']
    if d.startswith('assert failed: '):
        d = d[len('assert failed: '):]
    if d.startswith('item '):
        m = re.search(r': (-?\d+) carried', d)
        return [float(m.group(1))] if m else None
    m = re.fullmatch(r'(health|magicka|fatigue) (-?[\d.]+) of (-?[\d.]+)', d)
    if m:
        return [float(m.group(2)), float(m.group(3))]
    m = re.search(r' (-?[\d.]+)$', d)
    if m and not d.startswith(('no ', 'the ')):
        return [float(m.group(1))]
    return None


def partner_value(printed, probe):
    """[value] of the partner's console read PROBE ("partner GetHealth", "partner GetEffect 14") from the lines its
    step printed ("gethealth -> 28", "geteffect 14 -> 1"); None when it printed no answer (no such actor here)."""
    words = probe.split()
    name, arg = words[1].lower(), ' '.join(words[2:])
    rx = re.compile(r'^\s*%s(?: %s)? -> (-?[\d.]+)\s*$' % (re.escape(name), re.escape(arg.lower()) if arg else r'\S+'),
                    re.I)
    for line in printed or []:
        m = rx.match(line)
        if m:
            return [float(m.group(1))]
    return None


COUNTS = re.compile(r'^Selected: .*; (?P<cast>\d+) cast, (?P<failed>\d+) failed, (?P<refused>\d+) refused, '
                    r'(?P<landed>\d+) landed')
SELECTED = re.compile(r'^Selected (?P<name>.+?)(?: \(m\d+\))?: cost (?P<cost>\d+), chance (?P<chance>\d+) %')


def counts_of(printed):
    for line in printed or []:
        m = COUNTS.match(line.strip())
        if m:
            return {k: int(v) for k, v in m.groupdict().items()}
    return None


def effect_lines(printed):
    out = []
    for line in printed or []:
        m = EFFECT_LINE.match(line)
        if m:
            out.append({'effect': int(m.group('effect')), 'arg': int(m.group('arg')), 'magnitude': int(m.group('mag')),
                        'left': int(m.group('left')) if m.group('left') else None})
    return out


def fmt(x):
    return '%d' % x if x == int(x) else '%.1f' % x


END_WORDS = ('not back', 'still active', 'not taken back', 'still on the partner', 'did not end')
ENDS_READ = ('fortify', 'drain', 'absorb', 'bound', 'magic')


def judge_effect(e, t, reads, during, after, names):
    """{effect, name, range, magnitude, duration, measure, result, numbers, why} of one effect of a try. An effect
    that outlasts the round's wait (lingers) has its rise judged and its end not: a pass that rests on its end, or a
    failure of its end, is NOT MEASURABLE YET."""
    out = judge_now(e, t, reads, during, after, names)
    if not lingers(e):
        return out
    end = 'its end (after %d s) is not read: the round waits at most %d s' % (e['duration'], WAIT_CAP)
    if out['result'] != UNMEASURED and measure_of(e)[0] in ('restore', 'damage'):
        out.update(result=UNMEASURED, why='a change each second for %d s: the time it ran before the read is not '
                                          'known' % e['duration'])
    elif out['result'] == FAILED and any(w in out['why'] for w in END_WORDS):
        out.update(result=UNMEASURED, why='as expected while it ran; ' + end)
    elif out['result'] == PASS and (measure_of(e)[0] in ENDS_READ or e['effect'] in BAR_FX):
        out.update(result=UNMEASURED, why='as expected while it ran; ' + end)
    elif out['result'] == UNMEASURED and 'ended' in out['why']:
        out.update(why='it landed; ' + end)
    return out


def judge_magic(e, t, val, mag, lo, hi, wait, done, partner=False, harmful=False, on=''):
    """An effect read with its Get<Effect> script function: up (a weakness: down) by the magnitude that landed while
    it runs, back after its end."""
    name, sign = MAGIC_FX[e['effect']]
    p = ('partner Get' if partner else 'player Get') + name
    shared = [x for x in t['effects'] if x is not e and x['range'] == e['range'] and
              name in (MAGIC_FX.get(x['effect'], ('',))[0], SHIELD_OF.get(x['effect']))]
    b, d, a = (val(ph, p) for ph in ('before', 'during', 'after'))
    if b is None or d is None or a is None:
        return done(UNMEASURED, (on + '; ' if on else '') + 'Get%s not read before, during and after' % name,
                    'a read is missing')
    change = d[0] - b[0]
    nums = '%sGet%s %s before, %s during (%+d), %s after %d s' % (on + '; ' if on else '', name, fmt(b[0]),
                                                                  fmt(d[0]), change, fmt(a[0]), wait)
    if shared:
        return done(UNMEASURED, nums, 'another effect of the cast is read by Get%s too' % name)
    want = [mag] if mag is not None else list(range(lo, hi + 1))
    r = resist_range(e, t) if partner and harmful else None
    if isinstance(r, tuple):   # the magnitude less the resistance the original gives, read as a whole number
        nums += '; ' + resist_words(e, t, r)
        if r[0] >= 100:
            return done(FAILED, nums, 'on the partner, where the original resists it in full')
        k_lo, k_hi = 1 - r[1] / 100.0, 1 - r[0] / 100.0
        if not lo * k_lo - 1 < sign * change <= hi * k_hi + 0.5:
            return done(FAILED, nums, '%s by %s expected while it ran, less the resistance' % (
                'up' if sign > 0 else 'down', span(lo * k_lo, hi * k_hi)))
    elif not any(abs(change - sign * m) < 1 for m in want):
        if partner and harmful and 0 <= sign * change < lo:   # a magnitude cut by a resistance (a fraction reads 0)
            met = t.get('_resisted')
            if met is None:
                return done(UNMEASURED, nums, 'less than its magnitude; the resistance counts around the cast are '
                                              'not read')
            if met:
                return done(UNMEASURED, nums, 'less than its magnitude: %d effect(s) of the cast met the partner\'s '
                                              'resistance (dbg cast spell\'s counts; which one is not told)' % met)
            return done(FAILED, nums, 'less than its magnitude while no effect of the cast met a resistance (dbg '
                                      'cast spell\'s counts)')
        return done(FAILED, nums, '%s by %s expected while it ran' % ('up' if sign > 0 else 'down',
                                                                     fmt(mag) if mag is not None else
                                                                     ('%d' % lo if lo == hi else '%d-%d' % (lo, hi))))
    if abs(a[0] - b[0]) >= 1:
        return done(FAILED, nums, 'not back to %s after its end' % fmt(b[0]))
    if e['effect'] == PARALYZE and partner and t.get('_swings'):
        held, n_held, n_after = t['_swings']
        nums += '; the partner swung %d times in the %d s it was held, %d times after' % (n_held, held, n_after)
        if n_held:
            return done(FAILED, nums, 'a paralysed partner swung: it should be held (OpenMW '
                                      'apps/openmw/mwmechanics/aicombat.cpp:146, creaturestats.cpp:207-214)')
        if not n_after:
            return done(UNMEASURED, nums, 'the partner did not swing after it either: no fight to stop')
        return done(PASS, nums)
    # the function reads the magnitude on the actor, never what that does (unseen, held, silenced, the armour):
    # never a PASS on its own (a Paralyze read 1 while the partner kept swinging, scrolls-partner-1 on v0.0.74-dev5)
    return done(UNMEASURED, nums, 'it ran with its magnitude (Get%s reads it on the actor); what it does is not read '
                                  'yet' % name)


def judge_now(e, t, reads, during, after, names):
    i = e['effect']
    kind, what, probes, lower, source = measure_of(e)
    read = {p for xs in t['reads'].values() for p, _ in xs}
    if kind in ('magic', 'cure') and what not in read:   # a run made before this measure: judged by what it read
        kind, what, probes, lower, source = 'landed', 'the active effect line', {}, [], 'landed'
        if e['range'] != 'self':
            land = 'partner GetEffect %d' % i
            probes = {'during': [land], 'after': [land]}
    arg = max(e['skill'], e['attribute'])
    out = {'effect': i, 'name': (names.get(i) or {}).get('masters', {}).get('name', 'effect %d' % i),
           'arg': SKILLS[e['skill']] if e['skill'] >= 0 else ATTRS[e['attribute']] if e['attribute'] >= 0 else '',
           'range': e['range'], 'magnitude': '%d' % e['min'] if e['min'] == e['max'] else '%d-%d' % (e['min'], e['max']),
           'duration': e['duration'], 'measure': SOURCES[source], 'result': UNMEASURED, 'numbers': '', 'why': ''}
    line = next((x for x in during if x['effect'] == i and x['arg'] == arg), None)
    still = next((x for x in after if x['effect'] == i and x['arg'] == arg), None)
    landed = ('landed with magnitude %d, %s s left' % (line['magnitude'], line['left'])) if line else \
        'no active effect line after the cast'
    mag = line['magnitude'] if line else None
    lo, hi = e['min'], e['max']
    wait = t.get('wait', [0])[0]
    dur = max(1, e['duration'])

    def done(result, numbers, why=''):
        out.update(result=result, numbers=numbers, why=why)
        return out

    def val(phase, probe):
        v = reads.get(phase, {}).get(probe)
        return v

    if e['range'] != 'self':
        return judge_partner(e, out, kind, what, probes, lower, val, dur, wait, names, done, t)
    if kind == 'magic':
        return judge_magic(e, t, val, mag, lo, hi, wait, done)
    if kind == 'cure':
        return judge_cure(e, what, val, '', done)
    if kind == 'landed':
        if e['range'] != 'self':
            return done(UNMEASURED, landed, what)
        if i in NO_DURATION or e['duration'] <= 1:
            return done(UNMEASURED, landed, 'an instant effect: what it does is not read yet')
        if line is None and dur >= 5:
            return done(FAILED, landed, 'it never showed among the active effects after the cast')
        if still is not None:
            return done(FAILED, '%s; still active %d s after the cast (%s s left)' % (landed, wait, still['left']),
                        'it did not end after its duration')
        return done(UNMEASURED, landed + ('; gone %d s after the cast' % wait),
                    'it landed and ended; what it does is not read yet')
    if kind == 'bound':
        items = BOUND_FX[i]
        nums, bad = [], []
        for x in items:
            b, d, a = (val(p, 'item ' + x) for p in ('before', 'during', 'after'))
            if None in (b, d, a):
                return done(UNMEASURED, 'item %s not read before, during and after' % x, 'a read is missing')
            nums.append('%s %s before, %s during, %s after' % (x, fmt(b[0]), fmt(d[0]), fmt(a[0])))
            if d[0] != b[0] + 1:
                bad.append('%s not given while the effect ran' % x)
            elif a[0] != b[0]:
                bad.append('%s not taken back at its end' % x)
        return done(FAILED if bad else PASS, '; '.join(nums), '; '.join(bad))
    if kind in ('fortify', 'drain', 'absorb', 'damage', 'restore') and (i in SKILL_FX or i in ATTR_FX):
        b, d, a = (val(p, what) for p in ('before', 'during', 'after'))
        label = out['arg']
        if b is None or a is None or ('during' in probes and d is None):
            return done(UNMEASURED, '%s not read %s' % (label, 'before, during and after' if 'during' in probes
                                                         else 'before and after'), 'a read is missing')
        b, a = b[0], a[0]
        if kind in ('fortify', 'drain', 'absorb'):
            d = d[0]
            sign = 1 if kind == 'fortify' else -1
            change = d - b
            nums = '%s %s before, %s during (%+d), %s after %d s' % (label, fmt(b), fmt(d), change, fmt(a), wait)
            want = [mag] if mag is not None else list(range(lo, hi + 1))
            ok = any(change == sign * m for m in want) or (kind != 'fortify' and d == 0 and b <= min(want))
            if not ok:
                return done(FAILED, nums, '%s by %s expected while it ran (%s)' % (
                    'up' if sign > 0 else 'down', fmt(mag) if mag is not None else out['magnitude'], landed))
            if a != b:
                return done(FAILED, nums, 'not back to %s after its end' % fmt(b))
            return done(PASS, nums)
        sign = 1 if kind == 'restore' else -1
        change = a - b
        nums = '%s %s before, %s after %d s (%+d)' % (label, fmt(b), fmt(a), wait, change)
        m_lo, m_hi = ((mag, mag) if mag is not None else (lo, hi))
        if sign < 0 and not (abs(change) >= m_lo * dur - 1 or a == 0):
            return done(FAILED, nums, 'down by %s x %d s expected' % (out['magnitude'], dur))
        if sign > 0:
            return done(UNMEASURED, nums, 'a Restore needs a damaged value first: not set up yet')
        return done(PASS, nums)
    if i in BAR_FX:
        bar, how = BAR_FX[i]
        b, d, a = (val(p, bar) for p in ('before', 'during', 'after'))
        if b is None or a is None or ('during' in probes and d is None):
            return done(UNMEASURED, '%s not read before%s and after' % (bar, ', during' if 'during' in probes else ''),
                        'a read is missing')
        if how == 'fortify':
            nums = '%s %s/%s before, %s/%s during, %s/%s after %d s' % (bar, fmt(b[0]), fmt(b[1]), fmt(d[0]),
                                                                       fmt(d[1]), fmt(a[0]), fmt(a[1]), wait)
            want = [mag] if mag is not None else list(range(lo, hi + 1))
            up = d[1] - b[1]
            if not any(abs(up - m) < 1 for m in want):
                return done(FAILED, nums, 'maximum up by %s expected while it ran (%s)' % (
                    fmt(mag) if mag is not None else out['magnitude'], landed))
            if bar != 'fatigue' and abs((d[0] - b[0]) - up) >= 1:
                return done(FAILED, nums, 'current up by %s expected with the maximum' % fmt(up))
            if abs(a[1] - b[1]) >= 1:
                return done(FAILED, nums, 'maximum not back to %s after its end' % fmt(b[1]))
            return done(PASS, nums)
        if how == 'fortify-maximum':
            intel = val('before', 'attribute intelligence')
            nums = 'magicka maximum %s before, %s during, %s after %d s' % (fmt(b[1]), fmt(d[1]), fmt(a[1]), wait)
            if intel is None:
                return done(UNMEASURED, nums, 'Intelligence not read')
            want = [m * intel[0] / 10.0 for m in ([mag] if mag is not None else range(lo, hi + 1))]
            if not any(abs((d[1] - b[1]) - w) < 1 for w in want):
                return done(FAILED, nums, 'maximum up by a tenth of %s x Intelligence %s expected' % (
                    fmt(mag) if mag is not None else out['magnitude'], fmt(intel[0])))
            if abs(a[1] - b[1]) >= 1:
                return done(FAILED, nums, 'maximum not back after its end')
            return done(PASS, nums)
        if how == 'restore':
            nums = '%s %s/%s before, %s/%s after %d s (%+d)' % (bar, fmt(b[0]), fmt(b[1]), fmt(a[0]), fmt(a[1]), wait,
                                                                a[0] - b[0])
            if bar == 'fatigue':
                return done(UNMEASURED, nums, 'fatigue comes back by itself each second: the restore is not told apart')
            m_lo, m_hi = ((mag, mag) if mag is not None else (lo, hi))
            room = b[1] - b[0]
            if room <= 0:
                return done(UNMEASURED, nums, 'the %s was full before the cast: no room to show it' % bar)
            got = a[0] - b[0]
            if a[0] >= b[1] - 0.5 and m_hi * dur >= room - 1:
                return done(PASS, nums + ', back to the maximum')
            if m_lo * dur - 1.5 <= got <= m_hi * dur + 1.5:
                return done(PASS, nums)
            return done(FAILED, nums, 'up by %s x %d s expected (up to the maximum)' % (
                fmt(mag) if mag is not None else out['magnitude'], dur))
        nums = '%s %s/%s before, %s after %d s' % (bar, fmt(b[0]), fmt(b[1]), fmt(a[0]), wait)
        return done(UNMEASURED, nums, 'a %s of %s is not cast on self by any batch yet' % (how, bar))
    return done(UNMEASURED, landed, 'no reader')


def judge_spell_rule(t, steps, printed, reads):
    """(the rule, whether the cast landed) of a spell or power: the magicka paid, the roll's outcome counted
    (worldimp.cpp:2846-2869: the cost paid before the roll, refused when it is over the magicka; spellcasting.cpp:
    349-357 the roll); a power: once a day (worldimp.cpp:2857-2863, spellcasting.cpp:369-371)."""
    power = t['kind'] == 'power'
    out = {'rule': 'once a day' if power else 'the magicka paid, the roll counted', 'measure': SOURCES[t['kind']],
           'result': UNMEASURED, 'numbers': '', 'why': ''}
    if not steps.get(t['give']):
        out.update(why=NOT_REACHED)
        return out, None
    sel = next((SELECTED.match(x.strip()) for x in printed.get(t['select'], []) if SELECTED.match(x.strip())), None)
    if not sel:
        out.update(why=NOT_SELECTED)
        return out, None
    cost, chance = int(sel.group('cost')), int(sel.group('chance'))
    before = counts_of(printed.get(t['report_before']))
    first = counts_of(printed.get(t['report_first' if power else 'report_during']))
    mb, md = reads.get('before', {}).get('magicka'), reads.get('during', {}).get('magicka')
    if not before or not first or mb is None or md is None:
        out.update(why='the counts or the magicka around the cast were not read', numbers='cost %d, chance %d %%' % (
            cost, chance))
        return out, None
    d = {k: first[k] - before[k] for k in before}
    paid = mb[0] - md[0]
    out['numbers'] = 'cost %d, chance %d %%, magicka %s before, %s after (paid %s); %d cast, %d failed, %d refused' % (
        cost, chance, fmt(mb[0]), fmt(md[0]), fmt(paid), d['cast'], d['failed'], d['refused'])
    if t.get('godmode'):
        out['why'] = 'cast in god mode (free; it costs more than %d): the magicka and the roll are not read' % GOD_COST
        return out, (True if d['cast'] else False if (d['failed'] or d['refused']) else None)
    if d['refused']:
        if cost > mb[0]:
            out.update(result=PASS, why='refused: the cost is over the magicka')
        else:
            out.update(result=FAILED, why='refused with enough magicka')
        return out, False
    if d['failed']:
        if chance >= 100:
            out.update(result=FAILED, why='failed its roll at a chance of 100 %')
        elif abs(paid - cost) >= 1:
            out.update(result=FAILED, why='a failed cast pays its cost too; paid %s' % fmt(paid))
        else:
            out.update(result=PASS if not power else UNMEASURED, why='failed its roll at a chance of %d %%' % chance)
        return out, False
    if not d['cast']:
        out.update(why='the cast was not counted')
        return out, None
    if abs(paid - cost) >= 1:
        out.update(result=FAILED, why='paid %s for a cost of %d' % (fmt(paid), cost))
        return out, True
    if not power:
        out['result'] = PASS
        return out, True
    second = counts_of(printed.get(t['report_during']))
    if not second:
        out.update(why='the second cast was not read')
        return out, True
    again = {k: second[k] - first[k] for k in first}
    out['numbers'] += '; the second cast: %d cast, %d refused' % (again['cast'], again['refused'])
    if again['refused'] and not again['cast']:
        out['result'] = PASS
    else:
        out.update(result=FAILED, why='a second cast the same day was not refused')
    return out, True


RESIST_ROLL = ('the partner\'s own resist roll (its Willpower and Luck against the cast, OpenMW '
               'apps/openmw/mwmechanics/spellresistance.cpp:29-60) is not read yet, so the loss is not judged')


def resist_range(e, t):
    """The resistance in percent the original gives effect E of try T on the gym partner, (lowest, highest)
    (spellresistance.cpp:29-95); None when nothing resists E (:32-34); 'roll' when the partner's own roll decides an
    effect with no magnitude (all or nothing, :58-66). The attribute: the partner's own (PARTNER_RESISTS) and, as
    bounds, what another effect of the same cast may add or take as it lands first (a Weakness, a Resist, a shield);
    an effect with a magnitude meets below 1 % more by the roll (:61-68: the roll / min(x, 100)), none when the try set
    the partner's Willpower and Luck to 0 and read them back (x = 0)."""
    i = e['effect']
    if i not in RESISTED_BY:
        return None
    rs, wk, sh = RESISTED_BY[i]
    lo = hi = PARTNER_RESISTS.get(rs, 0) + PARTNER_RESISTS.get(sh, 0) - PARTNER_RESISTS.get(wk, 0)
    for x in t['effects']:
        if x is e or x['range'] == 'self':
            continue
        top = max(x['min'], x['max'])
        if x['effect'] in (rs, sh):
            hi += top
        elif x['effect'] == wk:
            lo -= top
    fixed = bool(t.get('_fixed'))
    if i in NO_MAGNITUDE:
        if lo >= 100:
            return 100, 100
        if fixed and hi <= 0:   # x = 0 <= the roll less the attribute: it lands, nothing taken off
            return lo, hi
        return 'roll'
    return min(lo, 100), min(hi + (0 if fixed else 1), 100)


def resist_told(e, t):
    """What dbg cast spell's resistance counts around the cast (aw_mwhost.c AW_MwscriptResistReport, read before and
    after it) tell of effect E of try T: {'met': a resistance was rolled for it, 'full': resisted in full, 'p': the
    percent it met}, each None when the counts do not tell it apart from another resistible effect of the cast;
    None when the counts were not read, or hold more landings than the cast has resistible effects (another cast)."""
    c = t.get('_counts')
    if c is None:
        return None
    res = [x for x in t['effects'] if x['effect'] in RESISTED_BY]
    if not 0 <= c['seen'] <= max(1, sum(2 if x['area'] else 1 for x in res)):   # an area may reach the player too
        return None
    out = {'met': None, 'full': None, 'p': None}
    if c['seen'] == 0:   # no resistance rolled at all: nothing of the cast reached an actor
        out.update(met=False, full=False)
        return out
    if len(res) == 1 and res[0] is e and c['seen'] == 1:
        if not c['full'] and c.get('landed') == 0:   # met and not resisted in full, yet no cast of the player landed:
            return out                                 # the landing counted was not this cast's
        out.update(met=True, full=c['full'] > 0)
        if not c['full']:   # reduced: the last effect's percent (rounded); not reduced: exactly 0
            out['p'] = float(c['pct']) if c['part'] and c.get('last') == e['effect'] and c.get('pct') is not None \
                else (0.0 if not c['part'] else None)
        return out
    if not c['full'] and not c['part']:   # every effect of the cast that met a resistance met exactly 0
        out.update(full=False, p=0.0)
    return out


def span(lo, hi):
    return fmt(lo) if abs(hi - lo) < 0.05 else '%s-%s' % (fmt(lo), fmt(hi))


def resist_words(e, t, r):
    """The resistance the original gives E on the partner, in words, for a result's numbers."""
    if r is None:
        return 'nothing resists it'
    if r == 'roll':
        return 'all or nothing by the partner\'s roll (no magnitude)'
    rs = RESISTED_BY[e['effect']][0]
    own = PARTNER_RESISTS.get(rs, 0)
    return 'the original resists %s %% (the partner\'s %s %d%s%s)' % (
        span(*r), {93: 'Resist Magicka', 90: 'Resist Fire', 91: 'Resist Frost', 92: 'Resist Shock',
                   97: 'Resist Poison', 99: 'Resist Paralysis', 42: 'Sanctuary', 96: 'Resist Corprus Disease',
                   94: 'Resist Common Disease'}.get(rs, 'resistance'), own,
        ', its race\'s' if own else '', '; its Willpower and Luck at 0' if t.get('_fixed') else '')


def count_words(c):
    out = 'dbg cast spell: %d resistible effect(s) landed on, %d resisted in full, %d reduced' % (
        c['seen'], c['full'], c['part'])
    if c.get('landed') is not None:
        out += ', %d cast(s) landed' % c['landed']
    return out


MISS = 'a miss: no resistance was rolled on anyone, so the cast reached no one'


def first_read(t):
    """The seconds from try T's cast to its first read of the partner: its plan's (write_try), FIRST_READ for its kind
    in a plan written before the plans kept it (v0.0.74-dev6 and earlier)."""
    t = t or {}
    return t['first_read'] if t.get('first_read') is not None else FIRST_READ.get(t.get('kind'))


def ended_unread(e, t):
    """Effect E of try T was over before T's first read of the partner: it lasts no longer than first_read (cast at
    once; a bolt's flight only makes it later)."""
    gap = first_read(t)
    return gap is not None and e['duration'] <= gap


def ended_why(e, t):
    return ('over before the first read: it lasts %d s, and the partner was first read %d s after the cast, so what '
            'it did while it ran is not read' % (e['duration'], first_read(t)))


def judge_not_on(e, t, on, done):
    """A harmful effect that lasts and is not on the partner after the cast: resisted in full, a miss or no landing,
    told apart by the original's resistance (resist_range) and the counts around the cast (counted)."""
    c = t.get('_counts')
    if c is None:
        return done(UNMEASURED, on, 'not on the partner: a miss, a full resist or no landing are not told apart yet')
    r, seen = resist_range(e, t), resist_told(e, t) or {'met': None, 'full': None, 'p': None}
    nums = '%s; %s; %s' % (on, resist_words(e, t, r), count_words(c))
    if seen['met'] is False:
        return done(UNMEASURED, nums, MISS)
    if isinstance(r, tuple) and r[0] >= 100:
        if seen['full']:
            return done(PASS, nums)
        if seen['full'] is False:
            return done(FAILED, nums, 'not resisted in full, which the original does here, and not on the partner')
        return done(UNMEASURED, nums, 'the counts do not tell which effect of the cast was resisted in full')
    if seen['full']:
        if r == 'roll':
            return done(UNMEASURED, nums, 'resisted in full by the partner\'s roll: an effect with no magnitude is '
                                          'all or nothing (spellresistance.cpp:58-66) while its Willpower and Luck '
                                          'are not 0')
        return done(FAILED, nums, 'resisted in full, where the original takes at most %s %% off' % fmt(r[1])
                    if isinstance(r, tuple) else 'resisted in full, where nothing resists it')
    if seen['met'] and seen['full'] is False:
        return done(FAILED, nums, 'it met the partner and was not resisted in full, yet it is not on it')
    return done(UNMEASURED, nums, 'not on the partner: the counts do not tell a miss from a resistance of another '
                                  'effect of the cast')


LOSS_KINDS = ('damage', 'drain', 'absorb')
# the Drains of a bar may take it below 0 (spelleffects.cpp:783, 794, 804: "Unlike Absorb and Damage effects Drain
# effects can bring stats below zero"); every other loss stops at 0: a bar's current (stat.cpp:81-85, adjustDynamicStat
# without allowDecreaseBelowZero), an attribute's or a skill's value as read (stat.cpp:126-129, max(0, ...))
BELOW_ZERO = {18, 19, 20}


def loss_group(e, t, what):
    """The effects of try T on the partner that take WHAT down, E among them: one value is read for all of them, so
    their losses are judged together (v0.0.74-dev6: the Scroll of Hellfire's two Fire Damage effects and Firefist's
    Damage Health and Fire Damage were each failed against the move of both)."""
    out = []
    for x in (t or {}).get('effects', [e]):
        if x['range'] != 'self':
            k, w = partner_measure(x)[:2]
            if k in LOSS_KINDS and w == what:
                out.append(x)
    return out if any(x is e for x in out) else [e]


def is_once(x):
    """A Drain or an Absorb of a skill, an attribute, or a Drain of a bar: at once, back at its end; the rest (the
    Damages, the elements, Poison, the bars' Absorbs) each second for the duration."""
    return partner_measure(x)[0] in ('drain', 'absorb') and x['effect'] not in HARMFUL_BAR


def floor_of(group, b):
    """The most the value read B can fall by: all of it, unless a Drain of a bar may take it below 0 (BELOW_ZERO)."""
    return None if any(x['effect'] in BELOW_ZERO for x in group) else b


def judge_loss_group(e, t, group, what, val, wait, on, done, names=None):
    """Several Damage, Drain or Absorb effects of one cast on the same value of the partner: its move judged against
    their summed expectations, each effect with its own resistance (resist_range); every effect of the group gets the
    same verdict. Drains and Absorbs of a skill or an attribute only: the move during; with a Damage of the same value
    among them: the move after, once those are back."""
    b, d, a = (val(p, what) for p in ('before', 'during', 'after'))
    label = what[len('partner Get'):]
    parts, words = [], []
    for x in group:
        r = resist_range(x, t)
        if r is None:   # nothing resists it (:32-34)
            r = (0, 0)
        if not isinstance(r, tuple):
            return done(UNMEASURED, on + '; ' + label + ' judged with the cast\'s other effects on it', RESIST_ROLL)
        p_lo, p_hi = r
        seen = resist_told(x, t) or {'p': None}
        if seen['p'] is not None:
            if not p_lo - 0.5 <= seen['p'] <= p_hi + 0.5:
                return done(FAILED, on + '; the engine took %s %% off effect %d, the original %s %%' % (
                    fmt(seen['p']), x['effect'], span(p_lo, p_hi)),
                    'the engine\'s resistance is not the original\'s (%s)' % RESIST_SOURCE)
            p_lo, p_hi = max(p_lo, seen['p'] - 0.5), min(p_hi, seen['p'] + 0.5)
        k_lo, k_hi = max(0.0, 1 - p_hi / 100.0), max(0.0, 1 - p_lo / 100.0)
        once = is_once(x)
        n = 1 if once else max(1, x['duration'])
        parts.append((once, x['min'] * k_lo * n, x['max'] * k_hi * n, x))
        name = ((names or {}).get(x['effect']) or {}).get('masters', {}).get('name') or 'effect %d' % x['effect']
        words.append('%s %s%s: %s (resisted %s %%)' % (name, span(x['min'], x['max']), '' if once else ' x %d s' % n,
                                                      span(x['min'] * k_lo * n, x['max'] * k_hi * n),
                                                      span(p_lo, p_hi)))
    per = [p for p in parts if not p[0]]
    if per:
        if b is None or a is None:
            return done(UNMEASURED, on + '; %s not read before and after' % label, 'a read is missing')
        nums = '%s; %s %s before, %s after %d s (%+d)' % (on, label, fmt(b[0]), fmt(a[0]), wait, a[0] - b[0])
    else:
        if b is None or d is None or a is None:
            return done(UNMEASURED, on + '; %s not read before, during and after' % label, 'a read is missing')
        nums = '%s; %s %s before, %s during (%+d), %s after %d s' % (on, label, fmt(b[0]), fmt(d[0]), d[0] - b[0],
                                                                    fmt(a[0]), wait)
    nums += '; judged together, %d effects of the cast on %s: %s' % (len(group), label, ', '.join(words))
    moved = abs(a[0] - b[0]) >= 1 or (d is not None and abs(d[0] - b[0]) >= 1)
    if (resist_told(e, t) or {}).get('met') is False and not moved:   # no resistance rolled at all: reached no one
        return done(UNMEASURED, nums + '; ' + count_words(t['_counts']), MISS)
    if what == getter('Fatigue'):
        return done(UNMEASURED, nums, 'fatigue comes back by itself each second: the loss is not told apart')
    short = next((p[3] for p in parts if p[0] and ended_unread(p[3], t)), None)
    if not per and short is not None:   # the during read after the end of one of them: only their end is read
        if abs(a[0] - b[0]) >= 1:
            return done(FAILED, nums, 'not back to %s after their end' % fmt(b[0]))
        return done(UNMEASURED, nums, ended_why(short, t))
    if any(p[3]['duration'] > wait for p in parts if not p[0]):
        return done(UNMEASURED, nums, 'one of them still ran at the last read: the loss it made is not all in')
    if per and any(p[3]['duration'] > wait for p in parts if p[0]):
        return done(UNMEASURED, nums, 'a Drain or an Absorb of the same value still ran at the last read')
    use = per or parts
    want_lo, want_hi = sum(p[1] for p in use), sum(p[2] for p in use)
    loss = b[0] - (a if per else d)[0]
    cap = floor_of(group, b[0])
    if cap is not None:
        want_lo, want_hi = min(want_lo, cap), min(want_hi, cap)
    tol = (1.5 + 0.5 * (len(use) - 1) + 0.01 * want_hi) if per else 1.0 * len(use)
    if not want_lo - tol <= loss <= want_hi + tol:
        return done(FAILED, nums, 'down by %s expected together%s' % (
            span(want_lo, want_hi), (', at most the %s it had' % fmt(cap)) if cap is not None and want_hi >= cap
            else ''))
    if not per and any(p[3]['duration'] > wait for p in parts):
        return done(UNMEASURED, nums, 'as expected while they ran; the end of one is not read')
    if not per and abs(a[0] - b[0]) >= 1:
        return done(FAILED, nums, 'not back to %s after their end' % fmt(b[0]))
    return done(PASS, nums)


def judge_loss(e, t, kind, what, val, dur, wait, on, ld, done, names=None):
    """A Damage, Drain or Absorb on the partner: its value down by the magnitude less the resistance the original
    gives (resist_range; the engine's own percent, when the counts tell it, within it); a Drain or an Absorb of a skill,
    attribute or Drain of a bar at once and back at its end (spelleffects.cpp:829, 849, 777-807, 1193, 1200; their ends
    :1128-1133, 1155, 1171), a Damage and the bars' Absorbs each second for its duration (:697-727, 872-907). Never
    more than the value had (floor_of); several effects of the cast on one value together (judge_loss_group)."""
    group = loss_group(e, t, what)
    if len(group) > 1:
        return judge_loss_group(e, t, group, what, val, wait, on, done, names)
    b, d, a = (val(p, what) for p in ('before', 'during', 'after'))
    label = what[len('partner Get'):]
    lo, hi = e['min'], e['max']
    once = kind in ('drain', 'absorb') and e['effect'] not in HARMFUL_BAR
    if once:
        nums = '%s; %s %s before, %s during (%+d), %s after %d s' % (on, label, fmt(b[0]), fmt(d[0]), d[0] - b[0],
                                                                    fmt(a[0]), wait)
    else:
        nums = '%s; %s %s before, %s after %d s (%+d)' % (on, label, fmt(b[0]), fmt(a[0]), wait, a[0] - b[0])
    r = resist_range(e, t)
    if not isinstance(r, tuple):
        return done(UNMEASURED, nums, RESIST_ROLL)
    p_lo, p_hi = r
    seen = resist_told(e, t) or {'met': None, 'full': None, 'p': None}
    nums += '; ' + resist_words(e, t, r)
    if seen['p'] is not None:
        nums += '; the engine took %s %% off (dbg cast spell)' % fmt(seen['p'])
        if not p_lo - 0.5 <= seen['p'] <= p_hi + 0.5:
            return done(FAILED, nums, 'the engine\'s resistance is not the original\'s (%s)' % RESIST_SOURCE)
        p_lo, p_hi = max(p_lo, seen['p'] - 0.5), min(p_hi, seen['p'] + 0.5)
    moved = ld[0] or abs(a[0] - b[0]) >= 1 or (once and abs(d[0] - b[0]) >= 1)
    if seen['met'] is False and not moved:   # no resistance rolled at all, nothing moved: the cast reached no one
        return done(UNMEASURED, nums + '; ' + count_words(t['_counts']), MISS)
    ended = once and not ld[0] and ended_unread(e, t)   # its during read came after its end
    if p_lo >= 100:   # resisted in full by the original
        if seen['full'] is False and seen['met']:
            return done(FAILED, nums, 'not resisted in full (dbg cast spell\'s counts), which the original does here')
        if moved:
            return done(FAILED, nums, 'resisted in full by the original, yet it took %s' % fmt(b[0] - (d if once else a)[0]))
        if ended and not seen['full']:
            return done(UNMEASURED, nums, ended_why(e, t))
        return done(PASS, nums)
    if seen['full']:
        return done(FAILED, nums, 'resisted in full (dbg cast spell\'s counts), where the original takes at most %s %% '
                                  'off' % fmt(p_hi))
    if ended:   # only its end is read
        if abs(a[0] - b[0]) >= 1:
            return done(FAILED, nums, 'not back to %s after its end' % fmt(b[0]))
        return done(UNMEASURED, nums, ended_why(e, t))
    if what == getter('Fatigue'):
        return done(UNMEASURED, nums, 'fatigue comes back by itself each second: the loss is not told apart')
    k_lo, k_hi = 1 - p_hi / 100.0, 1 - p_lo / 100.0
    if once:
        loss = b[0] - d[0]
        want_lo, want_hi = lo * k_lo, hi * k_hi
    else:
        loss = b[0] - a[0]
        want_lo, want_hi = lo * k_lo * dur, hi * k_hi * dur
    cap = floor_of([e], b[0])   # never more than the value had (a Drain of a bar excepted)
    clamped = cap is not None and want_hi > cap
    if cap is not None:
        want_lo, want_hi = min(want_lo, cap), min(want_hi, cap)
    tol = 1.0 if once else 1.5 + 0.01 * want_hi
    if not want_lo - tol <= loss <= want_hi + tol:
        return done(FAILED, nums, 'down by %s expected%s (the magnitude %s less the resistance%s)' % (
            span(want_lo, want_hi), '' if once else ' over its %d s' % dur, span(lo, hi),
            ', at most the %s it had' % fmt(cap) if clamped else ''))
    if once and abs(a[0] - b[0]) >= 1:
        return done(FAILED, nums, 'not back to %s after its end' % fmt(b[0]))
    return done(PASS, nums)


def judge_cure(e, what, val, on, done):
    """A cure: the disease given first (CURES) carried before the cast, gone after it (spelleffects.cpp:445-448)."""
    b, a = val('before', what), val('after', what)
    label = what.split()[1]
    if b is None or a is None:
        return done(UNMEASURED, (on + '; ' if on else '') + '%s not read before and after' % label,
                    'a read is missing')
    nums = '%s%s %s before (the disease given), %s after' % (on + '; ' if on else '', label, fmt(b[0]), fmt(a[0]))
    if b[0] < 1:
        return done(UNMEASURED, nums, 'the disease was not carried before the cast (AddSpell)')
    if a[0] >= 1:
        return done(FAILED, nums, 'the disease is still carried after the cast')
    return done(PASS, nums)


def judge_partner(e, out, kind, what, probes, lower, val, dur, wait, names, done, t=None):
    """An effect cast on touch or target at the gym partner: whether it is on the partner during and after
    (GetEffect), and its value read with the console's getters."""
    i = e['effect']
    land = 'partner GetEffect %d' % i
    harmful = bool(((names.get(i) or {}).get('engine') or {}).get('harmful'))
    ld, la = val('during', land), val('after', land)
    if ld is None or la is None:
        return done(UNMEASURED, 'GetEffect %d not read during and after' % i, 'a read is missing (no partner?)')
    on = 'on the partner after the cast: %s; after %d s: %s' % ('yes' if ld[0] else 'no', wait,
                                                                 'yes' if la[0] else 'no')
    only, lines = ONE_KIND.get(i, (PARTNER_KIND, ''))
    if only != PARTNER_KIND:
        source = ONE_KIND_SOURCE % lines
        if ld[0] or la[0]:
            return done(FAILED, on, 'on the partner, a %s: %s' % (PARTNER_KIND, source))
        return done(UNMEASURED, on, 'not on the partner, a %s, as in OpenMW (%s); what it does on a %s is not read '
                                    'yet' % (PARTNER_KIND, source, only))
    ended = not ld[0] and ended_unread(e, t)   # over before the first read (FIRST_READ): its absence tells nothing
    if not ld[0] and not (i in NO_DURATION or e['duration'] <= 1 or ended):
        if harmful:
            return judge_not_on(e, t, on, done)
        return done(FAILED, on, 'never on the partner after the cast')
    if la[0]:
        return done(FAILED, on, 'still on the partner after its duration')
    if kind == 'cure':
        return judge_cure(e, what, val, on, done)
    if kind == 'magic':
        if not ld[0]:
            return done(UNMEASURED, on, ended_why(e, t) if ended and e['duration'] > 1 and i not in NO_DURATION
                        else 'an instant effect: what it does is not read yet')
        return judge_magic(e, t, val, None, e['min'], e['max'], wait, done, partner=True, harmful=harmful, on=on)
    if kind == 'landed':
        if i in NO_DURATION or e['duration'] <= 1:
            return done(UNMEASURED, on, 'an instant effect: what it does is not read yet')
        return done(UNMEASURED, on, 'it landed on the partner and ended; what it does is not read yet')
    b, d, a = (val(p, what) for p in ('before', 'during', 'after'))
    label = what[len('partner Get'):]
    if b is None or a is None or ('during' in probes and what in probes['during'] and d is None):
        return done(UNMEASURED, on + '; %s not read' % label, 'a read is missing')
    lo, hi = e['min'], e['max']
    if kind in ('damage', 'drain', 'absorb'):
        return judge_loss(e, t, kind, what, val, dur, wait, on, ld, done, names)
    if kind == 'fortify':
        nums = '%s; %s %s before, %s during, %s after' % (on, label, fmt(b[0]), fmt(d[0]), fmt(a[0]))
        if ended:   # only its end is read
            if abs(a[0] - b[0]) >= 1:
                return done(FAILED, nums, 'not back to %s after its end' % fmt(b[0]))
            return done(UNMEASURED, nums, ended_why(e, t))
        if not lo - 0.5 <= d[0] - b[0] <= hi + 0.5:
            return done(FAILED, nums, 'up by %s expected while it ran' % out['magnitude'])
        if abs(a[0] - b[0]) >= 1:
            return done(FAILED, nums, 'not back to %s after its end' % fmt(b[0]))
        return done(PASS, nums)
    helper = next((h for h in (t or {}).get('helpers', []) if h[0] == what), None)
    if kind == 'restore' and helper and not lower:   # lowered by a helper cast (HELPER_FX): the room is what it took
        got = a[0] - b[0]
        base = val('base', what)
        if base is None:
            return done(UNMEASURED, on + '; %s not read before the helper cast' % label, 'a read is missing')
        room = base[0] - b[0]
        nums = '%s; %s %s before %s was cast at it, %s before the cast (%+d), %s after %d s (%+d)' % (
            on, label, fmt(base[0]), helper[1], fmt(b[0]), -room, fmt(a[0]), wait, got)
        if room < 1:
            return done(UNMEASURED, nums, 'the helper cast took nothing off: no room to show the Restore')
        want_lo, want_hi = min(room, lo * dur), min(room, hi * dur)
        if want_lo - 1.5 <= got <= want_hi + 1.5:
            return done(PASS, nums)
        return done(FAILED, nums, 'up by %s x %d s expected (up to the %s taken off)' % (out['magnitude'], dur,
                                                                                      fmt(room)))
    if kind == 'restore' and lower:
        got = a[0] - b[0]
        room = lower[0][1]
        nums = '%s; %s %s before (lowered by %d), %s after %d s (%+d)' % (on, label, fmt(b[0]), room, fmt(a[0]), wait,
                                                                         got)
        want_lo, want_hi = min(room, lo * dur), min(room, hi * dur)
        if want_lo - 1.5 <= got <= want_hi + 1.5:
            return done(PASS, nums)
        return done(FAILED, nums, 'up by %s x %d s expected (up to the %d taken off)' % (out['magnitude'], dur, room))
    return done(UNMEASURED, on, 'a %s on the partner needs a lowered value first: not set up yet' % kind)


def judge_rule(t, steps, reads):
    """The cast's own rule: a scroll is used up by its cast (the item count 1 before, 0 after)."""
    give = steps.get(t['give'])
    b = reads.get('before', {}).get('item ' + t['id'].lower())
    used = steps.get(t['used'])
    out = {'rule': 'used up by its cast', 'measure': SOURCES['scroll'], 'result': UNMEASURED, 'numbers': '', 'why': ''}
    if not give:
        out.update(why=NOT_REACHED, numbers='no count before the cast')
        return out
    if b is None:
        out.update(why=NEVER_GIVEN, numbers='no count before the cast')
        return out
    after = seen_values(used)
    if not used or after is None:
        out.update(why='the run never reached the cast', numbers='%s carried before' % fmt(b[0]))
        return out
    out['numbers'] = '%s carried before the cast, %s after (%s in %.1f s)' % (fmt(b[0]), fmt(after[0]), used['state'],
                                                                         used['secs'])
    if b[0] < 1:
        out.update(why='none carried before the cast')
    elif after[0] == 0 and used['state'] == 'completed':
        out['result'] = PASS
    else:
        out.update(result=FAILED, why='not used up by its cast within 20 s')
    return out


def last_counts(printed):
    """The last resistance counts of dbg cast spell (aw_mwhost.c AW_MwscriptResistReport: every resistible effect
    landed, those resisted in full and those whose magnitude a resistance or weakness changed) in PRINTED."""
    out = None
    for line in printed or []:
        m = RESIST_COUNTS.match(line.strip())
        if m:
            out = {k: int(v) for k, v in m.groupdict().items() if v is not None}
    return out


def swings(printed):
    """The swings at the player in PRINTED (the combat line "Combat: NAME -> you: ...")."""
    return sum(1 for line in printed or [] if SWING.match(line.strip()))


def run_files(run):
    run = Path(run)
    session = run / 'script.txt'
    console = run / 'logs' / 'console.log'
    if not session.is_file():
        raise SystemExit('%s: no script.txt: not a run folder of the harness' % run)
    if not console.is_file():
        raise SystemExit('%s: no logs/console.log: a try is read from the run\'s own lines' % run)
    return session, console


def plan_of(text):
    batch, tries = None, []
    for line in text.split('\n'):
        if line.startswith('# magiccast batch '):
            batch = json.loads(line[len('# magiccast batch '):])
        elif line.startswith('# magiccast try '):
            tries.append(json.loads(line[len('# magiccast try '):]))
    return batch, tries


def verdict(run, names=None):
    """(the batch plan, [the judged tries], the place line, the console's SHA-256) of the run folder RUN."""
    names = effect_names() if names is None else names
    session, console = run_files(run)
    batch, tries = plan_of(session.read_text(encoding='utf-8', errors='replace'))
    if not batch:
        raise SystemExit('%s: its script.txt holds no "# magiccast batch" line: not a casting tracker batch' % run)
    raw = console.read_bytes()
    lines = raw.decode('utf-8', 'replace').split('\n')
    result = Path(run) / 'logs' / ('script-%s.result' % batch['script'][:-len('.awdbg')].replace('/', '-'))
    steps, printed = read_console(lines, batch['script'])
    # the script runs its lines in order: from the first step after the player's death, nothing it reads counts
    died = min((no for no, st in steps.items() if st.get('dead')), default=None)
    if result.is_file():   # every step's line, whatever the console's level: the steps the console lost
        more, _ = read_console(result.read_text(encoding='utf-8', errors='replace').split('\n'), batch['script'])
        for no, st in more.items():
            steps.setdefault(no, st)
    batch['steps_seen'] = len(steps)
    batch['died'] = died
    if died is not None:
        steps = {no: st for no, st in steps.items() if no < died}
        printed = {no: xs for no, xs in printed.items() if no < died}
    batch['refused'] = next((x.strip() for x in lines if ('dbgscript %s refused' % batch['script']) in x), '')
    place = ''
    for line in printed.get(batch['head']['place'] + 1, []) + printed.get(batch['head']['place'], []):
        m = PLACE.search(line)
        if m:
            place = m.group(0)
    judged = []
    counted = sorted((no, m) for no, xs in printed.items() for m in [last_counts(xs)] if m)
    for t in tries:
        t = dict(t)
        before = [m for no, m in counted if no < t['cast']]
        now = last_counts(printed.get(t['report_during']))
        if before and now:   # the effects of this cast that met a resistance (reduced or resisted in full)
            t['_resisted'] = (now['full'] - before[-1]['full']) + (now['part'] - before[-1]['part'])
            t['_counts'] = {k: now[k] - before[-1][k] for k in ('seen', 'full', 'part')}
            t['_counts'].update(last=now.get('last'), pct=now.get('pct'))
            c0 = counts_of(printed.get(t.get('report_before')))
            c1 = counts_of(printed.get(t.get('report_first') or t['report_during']))
            if c0 and c1:   # the casts of the player that landed on someone (dbg cast spell's "N landed")
                t['_counts']['landed'] = c1['landed'] - c0['landed']
        if t.get('held'):
            t['_swings'] = (t['held'][0], swings(printed.get(t['held'][1])), swings(printed.get(t['wait'][1])))
        reads = {}
        for phase, xs in t['reads'].items():
            reads[phase] = {}
            for probe, no in xs:
                v = partner_value(printed.get(no), probe) if console_read(probe) else seen_values(steps.get(no))
                if v is not None:
                    reads[phase][probe] = v
        if t.get('fixed_roll'):   # the partner's Willpower and Luck read back at 0: its roll takes nothing
            t['_fixed'] = all((reads['before'].get('partner Get' + f[len('Set'):]) or [None])[0] == 0 for f in FIX_ROLL)
        during = effect_lines(printed.get(t['report_during']))
        after = effect_lines(printed.get(t['report_after']))
        if t['kind'] == 'scroll':
            rule, landed = judge_rule(t, steps, reads), None
        else:
            rule, landed = judge_spell_rule(t, steps, printed, reads)
        effects = [judge_effect(e, t, reads, during, after, names) for e in t['effects']]
        if landed is False:   # a failed or refused cast: its effects are not there to read
            for e in effects:
                e.update(result=UNMEASURED, why='the cast did not land (%s)' % rule['why'])
        elif rule['why'] in NOT_CAST:   # this try's cast never ran: what its reads show is another cast's, or none
            for e in effects:
                e.update(result=UNMEASURED, why='not cast: %s' % rule['why'])
        last = max([t['report_after']] + [no for xs in t['reads'].values() for _, no in xs])
        if died is not None and t['give'] >= died:   # nothing of this try ran while the player lived
            rule.update(result=UNMEASURED, why=DIED_BEFORE % died)
            for e in effects:
                e.update(result=UNMEASURED, why=DIED_BEFORE % died)
        elif died is not None and last >= died:
            if t['used'] >= died:
                rule.update(result=UNMEASURED, why=DIED_DURING % died)
            for pe, e in zip(t['effects'], effects):   # only what was read while the player lived
                line = next((x for x in during if x['effect'] == pe['effect'] and
                             x['arg'] == max(pe['skill'], pe['attribute'])), None)
                e.update(result=UNMEASURED, why=DIED_DURING % died,
                         numbers=('landed with magnitude %d, %s s left' % (line['magnitude'], line['left'])) if line
                         else 'no active effect line after the cast')
        parts = [rule['result']] + [e['result'] for e in effects]
        result = FAILED if FAILED in parts else PASS if all(p == PASS for p in parts) else UNMEASURED
        judged.append({'try': t['try'], 'kind': t['kind'], 'id': t['id'], 'name': t['name'], 'result': result,
                       'rule': rule, 'effects': effects})
    return batch, judged, place, hashlib.sha256(raw).hexdigest()


def verdict_lines(batch, judged, place):
    out = ['batch %s: %d tries; place: %s' % (batch['batch'], len(judged), place or 'no place line in the run')]
    if batch.get('died') is not None:
        out.append('the player died (console: "%s") before script line %d: no read from there on counts, and the '
                   'tries after it are not sealed' % (DEATH, batch['died']))
    for j in judged:
        out.append('try %d %s %s (%s): %s' % (j['try'], j['kind'], j['name'], j['id'], j['result']))
        r = j['rule']
        out.append('  cast rule, %s: %s %s%s' % (r['rule'], r['result'], r['numbers'], (' (' + r['why'] + ')')
                                                if r['why'] else ''))
        for e in j['effects']:
            out.append('  %s%s on %s: %s %s%s' % (e['name'], (' ' + e['arg']) if e['arg'] else '', e['range'],
                                                  e['result'], e['numbers'], (' (' + e['why'] + ')') if e['why'] else ''))
    return out


# ---- the ledger ----

def seal_of(row):
    body = {k: v for k, v in row.items() if k != 'seal'}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
                          .encode('utf-8')).hexdigest()


def ledger_line(row):
    return '  %s,' % json.dumps(row, ensure_ascii=False)


def ledger_text(rows):
    return '\n'.join(['{', ' "schema": %s,' % json.dumps(LEDGER_SCHEMA), ' "about": %s,' % json.dumps(LEDGER_ABOUT),
                      ' "casts": ['] + [ledger_line(r) for r in rows] + ['  %s' % json.dumps(LEDGER_END), ' ]', '}']) \
        + '\n'


ROW_KEYS = ('cast', 'kind', 'name', 'batch', 'try', 'run', 'build', 'version', 'commit', 'date', 'time', 'result',
            'rule', 'effects', 'place', 'stills', 'console', 'seal')


def row_problems(row, n):
    """What is wrong with ledger row N (a list of lines)."""
    where = 'row %d' % n
    if not isinstance(row, dict):
        return ['%s: not an object' % where]
    bad = []
    if tuple(row) != ROW_KEYS:
        bad.append('%s: its fields are not %s in that order' % (where, ', '.join(ROW_KEYS)))
        return bad
    if row['seal'] != seal_of(row):
        bad.append('%s (%s): the seal does not hold: the row was typed or edited after the tool wrote it' % (
            where, row['cast']))
    if row['kind'] not in KINDS:
        bad.append('%s: kind %r' % (where, row['kind']))
    if row['result'] not in RESULTS:
        bad.append('%s: result %r' % (where, row['result']))
    if not re.fullmatch(r'v\d+\.\d+\.\d+(?:-(?:dev|rc)\d+)?', str(row['version'])):
        bad.append('%s: version %r' % (where, row['version']))
    if not re.fullmatch(r'[0-9a-f]{7,40}', str(row['commit'])):
        bad.append('%s: commit %r' % (where, row['commit']))
    if not re.fullmatch(r'\d{4}-\d\d-\d\d', str(row['date'])):
        bad.append('%s: date %r' % (where, row['date']))
    if not re.fullmatch(r'[0-9a-f]{64}', str(row['console'])):
        bad.append('%s: console %r is no SHA-256' % (where, row['console']))
    parts = [row['rule'].get('result')] + [e.get('result') for e in row['effects']]
    if any(p not in RESULTS for p in parts):
        bad.append('%s: a part without PASS, FAILED or NOT MEASURABLE YET' % where)
    elif row['result'] != (FAILED if FAILED in parts else PASS if all(p == PASS for p in parts) else UNMEASURED):
        bad.append('%s: result %s does not follow from its parts (%s)' % (where, row['result'], ', '.join(parts)))
    if not row['effects']:
        bad.append('%s: no effect' % where)
    return bad


def ledger(path=None):
    """(rows, problems) of the ledger file."""
    path = ROOT / LEDGER if path is None else Path(path)
    if not path.is_file():
        return [], []
    text = path.read_text(encoding='utf-8')
    try:
        data = json.loads(text)
    except ValueError as error:
        return [], ['%s: not JSON (%s)' % (LEDGER, error)]
    if data.get('schema') != LEDGER_SCHEMA or not isinstance(data.get('casts'), list) or \
            not data['casts'] or data['casts'][-1] != LEDGER_END:
        return [], ['%s: not a "%s" ledger ending in its end line' % (LEDGER, LEDGER_SCHEMA)]
    rows = data['casts'][:-1]
    bad = []
    for n, row in enumerate(rows, 1):
        bad += row_problems(row, n)
    seen = {}
    for n, row in enumerate(rows, 1):
        if isinstance(row, dict) and 'cast' in row:
            key = (str(row['cast']).lower(), row.get('console'))
            if key in seen:
                bad.append('row %d: the same try as row %d (%s, the same console log)' % (n, seen[key], row['cast']))
            seen[key] = n
    if not bad and ledger_text(rows) != text:
        bad.append('%s: not in the form the tool writes (a row edited by hand, or its lines moved)' % LEDGER)
    return rows, bad


def run_build(run):
    report = Path(run) / 'SESSION-REPORT.json'
    data = json.loads(report.read_text(encoding='utf-8')) if report.is_file() else {}
    image = str(data.get('image') or '')
    parts = image.strip('/').split('/')
    build = parts[-2] if len(parts) >= 2 and parts[-1] == 'image' else (parts[-1] if parts else '')
    return build, data


def try_rows(run, version, commit, date=None, names=None):
    batch, judged, place, sha = verdict(run, names)
    if not batch['steps_seen']:   # a harness or script failure, not a try of any cast: nothing to seal
        raise SystemExit('the run %s holds no step of %s%s: no cast was tried, nothing written' % (
            Path(run).name, batch['script'], (' (' + batch['refused'] + ')') if batch['refused'] else ''))
    build, report = run_build(run)
    b = BUILD_RUN.search(build)
    if b and (b.group('version') != version or not (commit.startswith(b.group('commit')) or
                                                     b.group('commit').startswith(commit))):
        raise SystemExit('the run %s played the image of build %s (version %s, commit %s): --version %s --commit %s '
                         'do not agree' % (Path(run).name, build, b.group('version'), b.group('commit'), version,
                                           commit))
    stamp = RUN_STAMP.search(str(report.get('stamp_end') or report.get('stamp_start') or ''))
    if stamp and date and date != stamp.group('udate'):
        raise SystemExit('the run ended on %s UTC (SESSION-REPORT.json): --date %s does not agree' % (
            stamp.group('udate'), date))
    when = stamp.group('udate') if stamp else (date or datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d'))
    shots = Path(run) / 'shots'
    stills = sorted(p.relative_to(run).as_posix() for p in shots.rglob('*') if p.is_file() and
                    p.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp')) if shots.is_dir() else []
    rows = []
    name = re.sub(r'^magiccast-', '', str(report.get('tag') or '')) or Path(run).resolve().name
    for j in judged:
        if j['rule'].get('why') in (NOT_REACHED, DIED_BEFORE % (batch.get('died') or 0)):
            continue   # the run stopped, or the player died, before this try: no try of it, nothing sealed
        row = {'cast': j['id'], 'kind': j['kind'], 'name': j['name'], 'batch': batch['batch'], 'try': j['try'],
               'run': name, 'build': build, 'version': version, 'commit': commit, 'date': when,
               'time': (stamp.group('utime') + ' UTC') if stamp else '', 'result': j['result'], 'rule': j['rule'],
               'effects': j['effects'], 'place': place, 'stills': stills, 'console': sha}
        row['seal'] = seal_of(row)
        rows.append(row)
    return rows


def record(run, version, commit, date=None, path=None):
    path = ROOT / LEDGER if path is None else Path(path)
    rows, bad = ledger(path)
    if bad:
        raise SystemExit('%s is refused, nothing written:\n  %s' % (LEDGER, '\n  '.join(bad)))
    new = try_rows(run, version, commit, date)
    have = {(r['cast'].lower(), r['console']) for r in rows}
    for r in new:
        if (r['cast'].lower(), r['console']) in have:
            raise SystemExit('this run\'s try of %s is in %s already (the same console log)' % (r['cast'], LEDGER))
    for r in new:
        bad = row_problems(r, len(rows) + 1)
        if bad:
            raise SystemExit('a try does not fit, nothing written: ' + '; '.join(bad))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(ledger_text(rows + new), encoding='utf-8', newline='\n')
    return new


def rejudge(run, path=None):
    """The rows of a run already sealed, judged again from the same run folder (its console log by its SHA-256) by
    today's verdict, with the rows' own version, commit and date, each sealed anew and written in its place. A row is
    still never typed or edited: the tool writes it from the run. Returns (the rows judged, [(old, new)] of the rows
    whose verdict changed)."""
    path = ROOT / LEDGER if path is None else Path(path)
    rows, bad = ledger(path)
    if bad:
        raise SystemExit('%s is refused, nothing written:\n  %s' % (LEDGER, '\n  '.join(bad)))
    sha = verdict(run)[3]
    at = {(r['cast'].lower(), r['try']): n for n, r in enumerate(rows) if r['console'] == sha}
    if not at:
        raise SystemExit('the run %s has no row in %s (no row holds its console log): seal it with try' % (
            Path(run).name, LEDGER))
    first = rows[min(at.values())]
    new = try_rows(run, first['version'], first['commit'], first['date'])
    if sorted(at) != sorted((r['cast'].lower(), r['try']) for r in new):
        raise SystemExit('the run %s judged again gives other tries than its %d rows in %s, nothing written' % (
            Path(run).name, len(at), LEDGER))
    changed = []
    for r in new:
        n = at[(r['cast'].lower(), r['try'])]
        bad = row_problems(r, n + 1)
        if bad:
            raise SystemExit('a try does not fit, nothing written: ' + '; '.join(bad))
        if any(r[k] != rows[n][k] for k in ('result', 'rule', 'effects')):
            changed.append((rows[n], r))
        rows[n] = r
    path.write_text(ledger_text(rows), encoding='utf-8', newline='\n')
    return len(new), changed


# ---- the pages ----

def last_tries(rows):
    """{(kind, cast id in lower case): its last try in the ledger}."""
    out = {}
    for r in rows:
        out[(r['kind'], r['cast'].lower())] = r
    return out


def parity_facts(rows=None):
    """{effect number: {'play': [sighting], 'missing': [line]}} for docs/magic-parity.json (tools/magic_parity.py),
    from the last try of each spell, power and scroll in the ledger: one sighting per effect that passed in any of
    them (how many casts passed it, the newest one's version, date and numbers), one missing line per effect that
    failed in any (how many, the newest one's why)."""
    rows = ledger()[0] if rows is None else rows
    by = {}
    for key, r in last_tries(rows).items():
        for e in r['effects']:
            if e['result'] in (PASS, FAILED):
                by.setdefault((e['effect'], e['result']), []).append((r['date'], r['time'], key, r, e))
    out = {}
    for (effect, result), xs in sorted(by.items()):
        xs.sort(key=lambda x: (x[0], x[1], x[3]['run'], x[3]['try']))
        date, _, key, r, e = xs[-1]
        what = '%s %s (%s), batch %s try %d' % (r['kind'], r['name'] or r['cast'], r['cast'], r['batch'], r['try'])
        f = out.setdefault(effect, {'play': [], 'missing': []})
        if result == PASS:
            f['play'].append({'version': r['version'], 'date': date, 'from': 'casts', 'casts': len(xs),
                              'seen': '%d cast%s passed it in the casting tracker (docs/magic-casting/); the newest, '
                                      '%s: %s' % (len(xs), '' if len(xs) == 1 else 's', what, e['numbers'])})
        else:
            f['missing'].append('%d cast%s failed it in the casting tracker (docs/magic-casting/); the newest, %s in %s '
                                '(%s): %s' % (len(xs), '' if len(xs) == 1 else 's', what, r['version'], date,
                                              e['why']))
    return out


def schools_of(c, names):
    return sorted({(names.get(e['effect']) or {}).get('masters', {}).get('school', '') for e in c['effects']} - {''})


def md(text):
    return str(text).replace('|', '\\|').replace('\n', ' ')


def page_text(title, intro, casts, last, names):
    groups = {FAILED: [], PASS: [], UNMEASURED: [], None: []}
    for c in casts:
        r = last.get((c['kind'], c['id'].lower()))
        groups[r['result'] if r else None].append((c, r))
    out = ['# %s' % title, '', '_Generated by `tools/magic_casting.py render` from `%s` and `%s`; do not edit._' % (
        LEDGER, CATALOG), '', intro, '',
           '%d in all: %d passed, %d failed, %d not measurable yet, %d not tried.' % (
               len(casts), len(groups[PASS]), len(groups[FAILED]), len(groups[UNMEASURED]), len(groups[None]))]
    for result, head in ((FAILED, 'Failed'), (PASS, 'Passed'), (UNMEASURED, 'Not measurable yet')):
        if not groups[result]:
            continue
        out += ['', '## %s' % head, '', '| Name | Id | Effects | Last try | What was measured |', '| --- | --- | --- | --- | --- |']
        for c, r in sorted(groups[result], key=lambda x: x[0]['name'].casefold()):
            parts = ['cast rule (%s): %s%s' % (r['rule']['rule'], r['rule']['result'],
                                               (', ' + r['rule']['why']) if r['rule']['why'] else '')]
            parts += ['%s%s: %s, %s%s' % (e['name'], (' ' + e['arg']) if e['arg'] else '', e['result'], e['numbers'],
                                          (' (' + e['why'] + ')') if e['why'] else '') for e in r['effects']]
            out.append('| %s | %s | %s | %s %s, batch %s try %d | %s |' % (
                md(c['name']), md(c['id']), md('; '.join(effect_text(e, names) for e in c['effects'])), r['version'],
                r['date'], r['batch'], r['try'], md('; '.join(parts))))
    if groups[None]:
        out += ['', '## Not tried yet', '', '| Name | Id | Effects |', '| --- | --- | --- |']
        for c, _ in sorted(groups[None], key=lambda x: x[0]['name'].casefold()):
            out.append('| %s | %s | %s |' % (md(c['name'] or '(no name)'), md(c['id']),
                                             md('; '.join(effect_text(e, names) for e in c['effects']))))
    import doc_toc   # a long page gets the contents list every long document carries (tools/doc_toc.py)
    return doc_toc.render('\n'.join(out) + '\n')


def pages(rows=None, casts=None, names=None):
    """{relative path: text} of every generated page."""
    rows = ledger()[0] if rows is None else rows
    casts = catalog() if casts is None else casts
    names = effect_names() if names is None else names
    last = last_tries(rows)
    out = {}
    for kind in KINDS:
        mine = [c for c in casts if c['kind'] == kind]
        out['%s/%ss.md' % (PAGES, kind)] = page_text(
            'Casting tracker: %ss' % kind, 'Every %s of the three masters with the result of its last try. A try '
            'reads what the game shows before, during and after the cast; see [the casting tracker]'
            '(../MAGIC_CASTING.md).' % kind, mine, last, names)
    for school in SCHOOLS:
        mine = [c for c in casts if school in schools_of(c, names)]
        out['%s/school-%s.md' % (PAGES, school.lower())] = page_text(
            'Casting tracker: %s' % school, 'Every spell, power and scroll with an effect of the school of %s, with '
            'the result of its last try; see [the casting tracker](../MAGIC_CASTING.md).' % school, mine, last, names)
    return out


def write_pages():
    changed = []
    for path, text in pages().items():
        p = ROOT / path
        if not p.is_file() or p.read_text(encoding='utf-8') != text:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding='utf-8', newline='\n')
            changed.append(path)
    return changed


# ---- the check ----

def check():
    problems = []
    try:
        data = load(CATALOG)
    except (OSError, ValueError) as error:
        return ['%s: %s' % (CATALOG, error)]
    casts = data.get('casts', [])
    if data.get('format') != CATALOG_FORMAT or catalog_text(casts) != (ROOT / CATALOG).read_text(encoding='utf-8'):
        problems.append('%s: not in the form tools/magic_casting.py catalog writes' % CATALOG)
    for path, text in batch_files(casts).items():
        p = ROOT / path
        if not p.is_file():
            problems.append('%s: missing: run tools/magic_casting.py write' % path)
        elif p.read_text(encoding='utf-8') != text:
            problems.append('%s: stale or edited: run tools/magic_casting.py write' % path)
        problems += ['%s: %s' % (path, x) for x in check_steps(text)]
    problems += ['RETRY: %s is no batchable cast of the catalog' % x for x in retry_plan(casts)[1]]
    rows, bad = ledger()
    problems += bad
    ids = {c['id'].lower() for c in casts}
    for n, r in enumerate(rows, 1):
        if isinstance(r, dict) and str(r.get('cast', '')).lower() not in ids:
            problems.append('row %d: %s is no cast of the catalog' % (n, r.get('cast')))
    if not bad:
        for path, text in pages(rows, casts).items():
            p = ROOT / path
            if not p.is_file() or p.read_text(encoding='utf-8') != text:
                problems.append('%s: stale: run tools/magic_casting.py render' % path)
    return problems


def not_planned(casts=None):
    """The session files in the batch folder that no batch of the plan writes: named by the check, never judged (a
    file of an older plan, a hand-made one); only the plan's batches are."""
    folder = ROOT / BATCH_DIR
    if not folder.is_dir():
        return []
    known = set(batch_files(casts))
    return [rel(p) for p in sorted(folder.glob('*.session')) if rel(p) not in known]


# ---- the command line ----

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('catalog')
    p.add_argument('--data-files', required=True)
    sub.add_parser('measures')
    sub.add_parser('batches')
    p = sub.add_parser('batch')
    p.add_argument('name')
    p.add_argument('--out')
    sub.add_parser('write')
    p = sub.add_parser('verdict')
    p.add_argument('run')
    p = sub.add_parser('try')
    p.add_argument('run')
    p.add_argument('--version', required=True)
    p.add_argument('--commit', required=True)
    p.add_argument('--date')
    p = sub.add_parser('rejudge')
    p.add_argument('run')
    sub.add_parser('render')
    sub.add_parser('check')
    a = ap.parse_args(argv)
    if a.cmd == 'catalog':
        casts = read_catalog(a.data_files)
        (ROOT / CATALOG).write_text(catalog_text(casts), encoding='utf-8', newline='\n')
        print('magic_casting: %s written: %s' % (CATALOG, ', '.join(
            '%d %ss' % (sum(c['kind'] == k for c in casts), k) for k in KINDS)))
        return 0
    if a.cmd == 'measures':
        names = effect_names()
        for i in sorted(names):
            e = {'effect': i, 'skill': 20 if i in SKILL_FX else -1, 'attribute': 0 if i in ATTR_FX else -1,
                 'range': 'self', 'area': 0, 'duration': 10, 'min': 1, 'max': 1}
            kind, what, probes, lower, source = measure_of(e)
            print('%3d %-26s %-16s %s; %s' % (i, names[i]['openmw'], kind, 'reads ' + what if probes else what,
                                              SOURCES[source]))
        return 0
    if a.cmd == 'batches':
        for name, rounds in batch_plan().items():
            print('%s: %d tries in %d rounds, about %d min: %s' % (
                name, sum(len(r) for r in rounds), len(rounds), (batch_seconds(rounds) + 59) // 60,
                ', '.join(c['id'] for r in rounds for c in r)))
        return 0
    if a.cmd == 'batch':
        plan = batch_plan()
        if a.name not in plan:
            raise SystemExit('magic_casting: no batch %s (batches: %s)' % (a.name, ', '.join(plan)))
        text = batch_text(a.name, plan[a.name])[0]
        bad = check_steps(text)
        if bad:
            raise SystemExit('magic_casting: the batch does not pass the step reader:\n  ' + '\n  '.join(bad))
        if a.out:
            Path(a.out).write_text(text, encoding='utf-8', newline='\n')
            print('magic_casting: %s written' % a.out)
        else:
            sys.stdout.write(text)
        return 0
    if a.cmd == 'write':
        files = batch_files()
        for path, text in files.items():
            bad = check_steps(text)
            if bad:
                raise SystemExit('magic_casting: %s does not pass the step reader:\n  %s' % (path, '\n  '.join(bad)))
            (ROOT / path).parent.mkdir(parents=True, exist_ok=True)
            (ROOT / path).write_text(text, encoding='utf-8', newline='\n')
        print('magic_casting: %d batch files written' % len(files))
        return 0
    if a.cmd == 'verdict':
        batch, judged, place, _ = verdict(a.run)
        print('\n'.join(verdict_lines(batch, judged, place)))
        return 0
    if a.cmd == 'try':
        new = record(a.run, a.version, a.commit, a.date)
        for r in new:
            print('TRY %s %s: %s (%s, batch %s try %d)' % (r['kind'], r['cast'], r['result'], r['version'], r['batch'],
                                                          r['try']))
        changed = write_pages()
        print('magic_casting: %d rows written to %s; pages %s' % (len(new), LEDGER, ', '.join(changed) or 'unchanged'))
        return 0
    if a.cmd == 'rejudge':
        count, changed = rejudge(a.run)
        for old, r in changed:
            parts = ['%s %s -> %s' % (e['name'], o['result'], e['result'])
                     for o, e in zip(old['effects'], r['effects']) if o['result'] != e['result']]
            print('REJUDGED %s %s: %s -> %s (batch %s try %d)%s' % (
                r['kind'], r['cast'], old['result'], r['result'], r['batch'], r['try'],
                (': ' + '; '.join(parts)) if parts else ''))
        pages = write_pages()
        print('magic_casting: %d rows of %s judged again, %d changed; pages %s' % (
            count, Path(a.run).name, len(changed), ', '.join(pages) or 'unchanged'))
        return 0
    if a.cmd == 'render':
        changed = write_pages()
        print('magic_casting: pages %s' % (', '.join(changed) or 'unchanged'))
        return 0
    problems = check()
    for x in problems:
        print('magic_casting: ' + x)
    for x in not_planned():
        print('magic_casting: note: %s: not generated by this plan (not judged)' % x)
    if problems:
        return 1
    rows, _ = ledger()
    print('magic_casting: ok: %d casts in the catalog, %d tries in the ledger' % (len(catalog()), len(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
