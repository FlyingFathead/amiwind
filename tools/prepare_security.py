#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Locks, traps and repair with tools (LOCKPICK-OPEN-67, TRAPS-WHEN-OPENED-63, REPAIR-WITH-TOOLS-70; docs/GAME_FORMULAS.md
"Crime, sneaking, locks and detection" and "Enchanting, alchemy, repair and soul gems"): what the engine needs to pick a
lock, probe a trap, cast Open or Lock on one and repair with a hammer or tongs as the original does.

Two parts, both from the user's master file at build time (nothing of the game is kept in the source tree):

1. The tool numbers of an inventory catalogue row (tools/prepare_inventory.py, catalogue flag FLAG_TOOL): a lockpick
   (LOCK), a probe (PROB) or a repair tool (REPA) keeps, in the row's numbers such an item has no other use for,
     subtype   TOOL_PICK 0, TOOL_PROBE 1, TOOL_REPAIR 2
     health    its uses (LKDT and PBDT: weight, value, quality, uses; RIDT: weight, value, uses, quality)
     armor     its quality
   The engine reads them with the row (aw_inventory.c inv_parse_row): no file of its own, no extra read per use. A
   lockpick and a probe are held in the right hand, as the original's (OpenMW 0.53 mwclass/lockpick.cpp and probe.cpp
   getEquipmentSlots: CarriedRight); a repair tool is used from the inventory (mwclass/repair.cpp use: the repair window).
2. id1/security/settings.txt (AWSE1; the engine reads it once, when a tool, a trap or the Open spell is first used, and
   keeps it: about 1 KB):
     set NAME VALUE     the game settings of SETTINGS
     text NAME LINE     the game's own lines (TEXTS)
     sound NAME PATH    the sounds (SOUNDS), sound/security/<name>.wav, 11025 Hz 8-bit mono

Rules from OpenMW 0.53 (reference, own code): components/esm3/loadlock.cpp, loadprob.cpp, loadrepa.cpp; the rolls are
mwmechanics/security.cpp and repair.cpp (the engine's aw_security_rules.c).
"""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))

FORMAT = 'AWSE1'
PATH = 'security/settings.txt'
FLAG_TOOL = 512                       # catalogue flag (aw_inventory.h AW_INV_TOOL)
TOOL_PICK, TOOL_PROBE, TOOL_REPAIR = 0, 1, 2
TOOL_KINDS = {'LOCK': TOOL_PICK, 'PROB': TOOL_PROBE, 'REPA': TOOL_REPAIR}
SLOT_RIGHT = 16                       # aw_inventory.h AW_SLOT_RIGHT
# The tools held in the right hand (equipped as the original's, OpenMW 0.53 lockpick.cpp and probe.cpp: CarriedRight):
# the lockpick (LOCKPICK-OPEN-67) and the probe (TRAPS-WHEN-OPENED-63)
HELD_TOOLS = (TOOL_PICK, TOOL_PROBE)
SETTINGS = ('fPickLockMult', 'fTrapCostMult', 'fRepairAmountMult', 'fFatigueBase', 'fFatigueMult')
# The lines the engine shows (aw_security.c): a pick's, a probe's and the Open and Lock spells' results, a used-up
# tool, the repair's results, the tooltip words.
TEXTS = ('sLockSuccess', 'sLockFail', 'sLockImpossible', 'sTrapSuccess', 'sTrapFail', 'sTrapImpossible',
         'sMagicOpenSuccess', 'sMagicLockSuccess', 'sRepairSuccess', 'sRepairFailed', 'sNotifyMessage51', 'sRepair',
         'sUses', 'sQuality', 'sTrapped', 'sUnlocked', 'sCondition')
SOUNDS = (('open', 'Open Lock'), ('open_fail', 'Open Lock Fail'), ('disarm', 'Disarm Trap'),
          ('disarm_fail', 'Disarm Trap Fail'), ('locked_chest', 'LockedChest'), ('repair', 'Repair'),
          ('repair_fail', 'Repair Fail'), ('repair_up', 'Item Repair Up'))
MAX_USES = 65535                      # the catalogue row's health bound (aw_inventory.c inv_parse_row)


def tool_numbers(kind, raw):
    """(subtype, uses, quality) of a LOCK, PROB or REPA record's data (LKDT, PBDT: weight, value, quality, uses; RIDT:
    weight, value, uses, quality), or None for another kind or data that is not 16 bytes."""
    if kind not in TOOL_KINDS or len(raw) != 16:
        return None
    if kind == 'REPA':
        _, _, uses, quality = struct.unpack('<fiif', raw)
    else:
        _, _, quality, uses = struct.unpack('<fifi', raw)
    if not (quality == quality and 0 < quality <= 100):
        raise ValueError('Tool quality out of range: %r' % (quality,))
    return TOOL_KINDS[kind], max(1, min(MAX_USES, int(uses))), float(quality)


def settings_text(kinds, sounds):
    """security/settings.txt from the GMSTs (prepare_levelup.load's kinds) and the sounds {name: path under sound/}. A
    setting or line the master lacks is left out (the engine keeps the masters' own value and words then); the report
    names it."""
    from prepare_levelup import clean, gmst_value
    lines = [FORMAT]
    for name in SETTINGS:
        try:
            value = gmst_value(kinds, name)
        except ValueError:
            continue
        lines.append('set %s %.6g' % (name, value))
    for name in TEXTS:
        try:
            value = clean(gmst_value(kinds, name))
        except ValueError:
            continue
        if value:
            lines.append('text %s %s' % (name, value))
    for name, path in sorted(sounds.items()):
        lines.append('sound %s %s' % (name, path))
    return '\n'.join(lines) + '\n'


def prepare(data, id1, items):
    """Write security/settings.txt and its sounds; DATA the resolved data folder, ITEMS prepare_inventory.source_items'
    catalogue (for the report's counts)."""
    from mwad.audit import string
    from mwad.archives import layered_bsa
    from mwad.masters import master_path
    from prepare_levelup import load
    data = Path(data)
    id1 = Path(id1)
    kinds = load(master_path(data))
    report = {'held': {}, 'sounds': {}}
    sounds = {}
    try:
        from npc_geometry import Assets
        from prepare_combat import convert_wav
        assets = Assets(data, layered_bsa(data))
    except (ImportError, OSError, KeyError, ValueError) as error:
        assets, report['held']['sounds'] = None, str(error)
    for name, record_id in SOUNDS:
        record = kinds['SOUN'].get(record_id.casefold())
        if not record or assets is None:
            report['held'].setdefault('sound ' + name, 'no record or no archive')
            continue
        source = 'sound/' + string(record['FNAM']).replace('\\', '/').casefold()
        try:
            (id1 / 'sound/security').mkdir(parents=True, exist_ok=True)
            seconds = convert_wav(assets.read(source), id1 / ('sound/security/%s.wav' % name))
            sounds[name] = 'security/%s.wav' % name
            report['sounds'][name] = {'record': record_id, 'source': source, 'seconds': round(seconds, 3)}
        except (KeyError, OSError, ValueError) as error:
            report['held']['sound ' + name] = str(error)
    (id1 / 'security').mkdir(parents=True, exist_ok=True)
    text = settings_text(kinds, sounds)
    (id1 / PATH).write_text(text, encoding='cp1252', newline='\n')
    report['missing_settings'] = [n for n in SETTINGS if ('set %s ' % n) not in text]
    report['missing_texts'] = [n for n in TEXTS if ('text %s ' % n) not in text]
    report['bytes'] = len(text.encode('cp1252'))
    report['tools'] = {k: sum(1 for i in items.values() if i['kind'] == k) for k in TOOL_KINDS}
    return report
