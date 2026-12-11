#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Soul gems and enchanting by the player (ENCHANTING-61; docs/GAME_FORMULAS.md "Enchanting, alchemy, repair and soul
gems"): what the engine needs to trap a soul in a gem, recharge an enchanted item from a filled gem and enchant one
itself as the original does.

id1/enchant/settings.txt (AWEN1; the engine reads it once, at the first soul trap, recharge or self-enchant, and keeps
it: about 1.5 KB), from the user's master file at build time (nothing of the game is kept in the source tree):
  set NAME VALUE     the game settings of SETTINGS
  text NAME LINE     the game's own lines (TEXTS: the engine's key, then the game setting; "sMake Enchantment" has a
                     space in its name and is written under the key sMakeEnchantment)
  sound NAME PATH    the sounds (SOUNDS), sound/enchant/<name>.wav, 11025 Hz 8-bit mono

Rules from OpenMW 0.53 (reference, own code): mwmechanics/actors.cpp soulTrap, spelleffects.cpp (Soultrap's invalid
target), mwmechanics/recharge.cpp, mwmechanics/enchanting.cpp, mwgui/enchantingdialog.cpp and recharge.cpp (the sounds
they play: "conjuration hit" at the trapped creature, "Enchant Success" and "Enchant Fail" for a recharge and an
enchantment, "Menu Click" in the windows); the engine's aw_soulgem_rules.c and aw_dial.c.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))

FORMAT = 'AWEN1'
PATH = 'enchant/settings.txt'
SETTINGS = ('fSoulgemMult', 'fFatigueBase', 'fFatigueMult')
# (the engine's key, the game setting): the soul trap's lines, the soul gem's words, the recharge's and the
# self-enchant's lines and words
TEXTS = (('sSoultrapSuccess', 'sSoultrapSuccess'), ('sMagicInvalidTarget', 'sMagicInvalidTarget'),
         ('sSoulGem', 'sSoulGem'), ('sValue', 'sValue'), ('sInventoryMessage5', 'sInventoryMessage5'),
         ('sNotifyMessage32', 'sNotifyMessage32'), ('sNotifyMessage51', 'sNotifyMessage51'),
         ('sDoYouWantTo', 'sDoYouWantTo'), ('sRechargeEnchantment', 'sRechargeEnchantment'),
         ('sMakeEnchantment', 'sMake Enchantment'), ('sCharges', 'sCharges'),
         ('sSoulGemsWithSouls', 'sSoulGemsWithSouls'), ('sEnchantmentMenu11', 'sEnchantmentMenu11'),
         ('sEnchantmentMenu12', 'sEnchantmentMenu12'), ('sNotifyMessage10', 'sNotifyMessage10'),
         ('sNotifyMessage11', 'sNotifyMessage11'), ('sNotifyMessage29', 'sNotifyMessage29'),
         ('sNotifyMessage34', 'sNotifyMessage34'), ('sNotifyMessage52', 'sNotifyMessage52'), ('sCreate', 'sCreate'),
         ('sCancel', 'sCancel'),
         # the Enchanting window (ENCHANT-WINDOW-73): an eighth effect refused, the same effect twice refused, the item
         # picker's title, the known effects' title, the effect editor's buttons
         ('sNotifyMessage28', 'sNotifyMessage28'), ('sOnetypeEffectMessage', 'sOnetypeEffectMessage'),
         ('sEnchantItems', 'sEnchantItems'), ('sMagicEffects', 'sMagicEffects'), ('sOK', 'sOK'),
         ('sDelete', 'sDelete'))
SOUNDS = (('soul_trap', 'conjuration hit'), ('enchant_success', 'Enchant Success'), ('enchant_fail', 'Enchant Fail'),
          ('menu_click', 'Menu Click'))


def settings_text(kinds, sounds):
    """enchant/settings.txt from the GMSTs (prepare_levelup.load's kinds) and the sounds {name: path under sound/}. A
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
    for key, name in TEXTS:
        try:
            value = clean(gmst_value(kinds, name))
        except ValueError:
            continue
        if value:
            lines.append('text %s %s' % (key, value))
    for name, path in sorted(sounds.items()):
        lines.append('sound %s %s' % (name, path))
    return '\n'.join(lines) + '\n'


def prepare(data, id1, items):
    """Write enchant/settings.txt and its sounds; DATA the resolved data folder, ITEMS prepare_inventory.source_items'
    catalogue (for the report's count of soul gems)."""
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
            (id1 / 'sound/enchant').mkdir(parents=True, exist_ok=True)
            seconds = convert_wav(assets.read(source), id1 / ('sound/enchant/%s.wav' % name))
            sounds[name] = 'enchant/%s.wav' % name
            report['sounds'][name] = {'record': record_id, 'source': source, 'seconds': round(seconds, 3)}
        except (KeyError, OSError, ValueError) as error:
            report['held']['sound ' + name] = str(error)
    (id1 / 'enchant').mkdir(parents=True, exist_ok=True)
    text = settings_text(kinds, sounds)
    (id1 / PATH).write_text(text, encoding='cp1252', newline='\n')
    report['missing_settings'] = [n for n in SETTINGS if ('set %s ' % n) not in text]
    report['missing_texts'] = [k for k, _ in TEXTS if ('text %s ' % k) not in text]
    report['bytes'] = len(text.encode('cp1252'))
    report['soul_gems'] = sorted(k for k in items if k.casefold().startswith('misc_soulgem'))
    return report
