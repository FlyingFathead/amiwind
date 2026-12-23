#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Levelling data from the player's own game files (LEVEL-UP-58; docs/CHARACTER_CREATION.md "Levelling").

Writes into the image's id1:
  levelup/settings.txt   AWLU1: the levelling game settings, each skill's governing attribute, specialization and
                         four use values (SKIL SKDT), the skill-raise sound, the game's own lines (GMST strings), a
                         few game settings other rules read (GAME_VALUES, "gmst" lines) and, when the install has a
                         Morrowind.ini, each level's own sentence ([Level Up] LevelN)
  levelup/books.txt      AWLB1: the skill books (BOOK records with a skill), their skill and their place in the read
                         list a save keeps (SKILL-BOOKS-MISSING-62)
  levelup/<name>.awi     the level-up pictures (textures/levelup/<name>.dds), 128 x 64, the game palette (AWI1)
  levelup/coin.awi       the gold coin the box places on a picked attribute (8 x 8)
  sound/levelup/skillraise.wav   the "skillraise" sound record (11025 Hz, 8-bit mono)

The engine reads them in engine/aga/src/aw_levelup.c; the rules are the original's as OpenMW 0.51 implements them
(files/data-mw/scripts/omw/playerskillhandlers.lua, apps/openmw/mwgui/levelupdialog.cpp, mwmechanics/npcstats.cpp).
Nothing of the game is kept in the source tree: every value is read from the master at build time.
"""
import hashlib
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))      # ahead of tools/: src/mwad is the package (tools/mwad.py is its CLI)

# The engine's order (aw_levelup_rules.c setting_names); the misspelt name is the master file's own.
SETTINGS = ('fMajorSkillBonus', 'fMinorSkillBonus', 'fMiscSkillBonus', 'fSpecialSkillBonus', 'fLevelUpHealthEndMult',
            'iLevelupTotal', 'iLevelupMajorMult', 'iLevelupMinorMult', 'iLevelupMajorMultAttribute',
            'iLevelupMinorMultAttribute', 'iLevelupMiscMultAttriubte', 'iLevelupSpecialization') + tuple(
            'iLevelUp%02dMult' % n for n in range(1, 11))
# The game's lines the engine shows (aw_levelup.c game_text).
# sNotifyMessage59: the over-encumbered line (aw_move.c, ENCUMBRANCE-INCOMPLETE-61).
# sNotifyMessage60-63: an item a dialogue result added or removed (aw_mwhost.c item_notice, DIALOGUE-ITEM-NOTICE-MISSING-61).
# sBookSkillMessage: the line before a skill book's raise (SKILL-BOOKS-MISSING-62).
# sNotifyMessage13-15: a beast race refused a helmet over the head, armour boots, shoes (aw_inventory.c, OpenMW 0.51
# mwclass/armor.cpp and clothing.cpp canBeEquipped; EQUIP-ACTION-REGRESSION-62).
# sInventoryMessage4: a carried book or scroll read during a fight (aw_worldui.c, OpenMW 0.53 mwworld/actionread.cpp
# 30-38; BOOK-READ-IN-COMBAT-70). sMagicCorprusWorsens: Corprus worsened on the player (aw_mwhost.c, OpenMW 0.53
# mwmechanics/spelleffects.cpp 1249-1250; ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70).
# sCompanionShare, sProfitValue, sCompanionWarningMessage and sCompanionWarningButtonOne/Two: the talk window's Companion
# Share entry and its share window's profit line and closing question (aw_dialwin.c, aw_cstrip.c; OpenMW 0.53
# mwgui/dialogue.cpp 619-620, companionwindow.cpp 179-206; DIALOGUE-COMPANION-SHARE-MISSING-68). Tribunal and Bloodmoon
# carry them, Morrowind.esm does not: a build of the base game alone writes none (the engine's English then).
# sLevitateDisabled: a Levitate effect taken off while a script disables levitation (aw_move.c, OpenMW 0.53
# mwmechanics/spelleffects.cpp 965-977; JUMP-LEVITATE-ICARIAN-PHYSICS-72).
# sInventoryMessage1: a broken weapon, shield or armour piece refused (aw_inventory.c AW_InventoryCanEquip, OpenMW 0.53
# mwclass/weapon.cpp 293-294 and armor.cpp 351-352; ARMOUR-PIECE-NO-WEAR-73).
# sTeleportDisabled: Mark or Recall refused while a script disables teleporting (aw_spellmark.c, OpenMW 0.53
# mwmechanics/spelleffects.cpp 503-536; MARK-RECALL-73). Tribunal and Bloodmoon carry it, Morrowind.esm does not.
TEXTS = ('sNotifyMessage39', 'sLevelUpMsg', 'sLevelUpMenu1', 'sLevelUpMenu2', 'sNotifyMessage36', 'sNotifyMessage59',
         'sNotifyMessage60', 'sNotifyMessage61', 'sNotifyMessage62', 'sNotifyMessage63', 'sBookSkillMessage',
         'sNotifyMessage13', 'sNotifyMessage14', 'sNotifyMessage15', 'sInventoryMessage4', 'sMagicCorprusWorsens',
         'sCompanionShare', 'sProfitValue', 'sCompanionWarningMessage', 'sCompanionWarningButtonOne',
         'sCompanionWarningButtonTwo', 'sLevitateDisabled', 'sInventoryMessage1', 'sTeleportDisabled',
         'sBarterDialog1', 'sBarterDialog2', 'sSellerGold', 'sOffer', 'sNotifyMessage9',
         'sAllTab', 'sWeaponTab', 'sApparelTab', 'sMagicTab', 'sMiscTab', 'sTotalCost', 'sTotalSold', 'sYourGold',
         'sBarterDialog8', 'sCancel', 'sMaxSale', 'sInventory', 'sBarterDialog11', 'sNotifyMessage49',
         'sBarterDialog4', 'sBarterDialog9', 'sQuanityMenuMessage01', 'sQuanityMenuMessage02',
         'sDisposeofCorpse', 'sDisposeCorpseFail', 'sTake')
# sDisposeofCorpse and sDisposeCorpseFail: the loot window's button over a dead actor's body and the line of a body that
# must stay (aw_cstrip.c; OpenMW 0.51 files/data/mygui/openmw_container_window.layout and mwgui/container.cpp 280-291;
# CORPSE-DISPOSE-MISSING-65). sTake: the count box's question over a stack's name in the loot window, both ways
# (aw_cstrip.c; OpenMW 0.51 mwgui/container.cpp onItemSelected and inventorywindow.cpp; LOOT-STACK-TAKEN-ONE-BY-ONE-76).
# BARTER-UI-ICONS-62: the Barter window's words (aw_dialwin.c bw_open, read in one pass of this file when it opens;
# BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75): the tabs (sAllTab ... sMiscTab), the total's word (sTotalCost while the
# player pays, sTotalSold while he is paid), Your Gold, Offer (sBarterDialog8), Cancel, Max Sale, the player's grid
# (sInventory), the refusal of an empty offer (sBarterDialog11) and of a thing stolen from the merchant (sNotifyMessage49);
# OpenMW 0.53 files/data/mygui/openmw_trade_window.layout and mwgui/tradewindow.cpp use the same settings.
# sBarterDialog4 and sBarterDialog9: a thing of the player's the merchant does not buy, and a summoned one, refused when
# chosen in the player's grid (aw_dialwin.c bw_refuse; OpenMW 0.53 mwgui/inventorywindow.cpp 304-322;
# BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75). sQuanityMenuMessage01 and sQuanityMenuMessage02 (the game's own
# spelling): the count box's question over the thing's name, selling and buying (aw_dialwin.c bw_take; OpenMW 0.53
# mwgui/inventorywindow.cpp 343-344 and tradewindow.cpp 306; BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75).
# sBarterDialog1, sBarterDialog2 and sSellerGold: a trade the player cannot pay for, one the merchant cannot pay for,
# and the merchant's gold beside the wares (aw_dialwin.c; OpenMW 0.53 mwgui/tradewindow.cpp 412-424 and the trade
# window's seller gold line; TRANSACTIONS-AS-ORIGINAL-75); sOffer and sNotifyMessage9: the offer's word on the barter
# pages and the line of an offer refused (tradewindow.cpp 458-463, the haggle).
# Game settings other engine rules read from this file as "gmst NAME VALUE" lines (aw_levelup.c AW_LevelupGameValue),
# apart from the levelling "set" lines: fMagicSunBlockedMult, the share of a vampire's Sun Damage that still lands
# under clouds (OpenMW 0.53 mwmechanics/spelleffects.cpp 767-770; ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70);
# fBarterGoldResetDelay, the hours after which a merchant's gold is its record's again (OpenMW 0.53 mwgui/dialogue.cpp
# 525-541, at the conversation's start; TRANSACTIONS-AS-ORIGINAL-75); iBarterSuccessDisposition, an NPC merchant's
# disposition change for the conversation after an accepted trade, iBarterFailDisposition after a refused offer
# (mwgui/tradewindow.cpp 449-456, mwdialogue/dialoguemanagerimp.cpp applyBarterDispositionChange;
# TRANSACTIONS-AS-ORIGINAL-75).
GAME_VALUES = ('fMagicSunBlockedMult', 'fBarterGoldResetDelay', 'iBarterSuccessDisposition', 'iBarterFailDisposition')
BOOKS_MAX = 512           # the engine's read list (aw_character.h AW_BOOKS_READ_MAX)
# The level-up pictures by name (aw_levelup_rules.c AW_LevelupClassImage; OpenMW getLevelupClassImage).
PICTURES = ('acrobat', "agent", 'archer', 'assassin', 'barbarian', 'bard', 'battlemage', 'crusader', 'healer',
            'knight', 'mage', 'monk', 'pilgrim', 'rogue', 'scout', 'sorcerer', 'spellsword', 'thief', 'warrior',
            'witchhunter')
PICTURE = (128, 64)
COIN = 8
COIN_SOURCES = ('icons/tx_goldicon.dds', 'icons/gold.dds')
MAX_TEXT = 380            # the engine's line buffer (aw_levelup.c box_state_t text, game_text)
LEVELS = range(2, 101)


def load(master):
    """GMST, SKIL and SOUN records of the master: {tag: {key: {sub: bytes}}}; SKIL keyed by INDX."""
    from mwad.audit import records, subrecords, string
    kinds = {'GMST': {}, 'SKIL': {}, 'SOUN': {}}
    for tag, flags, raw in records(Path(master).read_bytes()):
        if tag not in kinds or flags & 0x20:
            continue
        fields = dict(subrecords(raw))
        if 'DELE' in fields:
            continue
        if tag == 'SKIL':
            kinds[tag][struct.unpack('<i', fields['INDX'])[0]] = fields
        else:
            kinds[tag][string(fields['NAME']).casefold()] = fields
    return kinds


def gmst_value(kinds, name):
    from mwad.audit import string
    fields = kinds['GMST'].get(name.casefold())
    if fields is None:
        raise ValueError('Missing game setting ' + name)
    if name[0] == 'f':
        return struct.unpack('<f', fields['FLTV'])[0]
    if name[0] == 'i':
        return struct.unpack('<i', fields['INTV'])[0]
    return string(fields.get('STRV', b''))


def clean(text):
    """One line of game text for the data file: printable cp1252, at most MAX_TEXT bytes."""
    text = ' '.join(''.join(c if ord(c) >= 32 else ' ' for c in text).split())
    raw = text.encode('cp1252', 'replace')[:MAX_TEXT]
    return raw.decode('cp1252')


def ini_levels(data_files):
    """{level: sentence} from Morrowind.ini [Level Up] LevelN (OpenMW Fallback Level_Up_LevelN), {} without the ini."""
    from prepare_chargen import ini_sections
    for parent in (Path(data_files), Path(data_files).parent):
        for p in parent.iterdir() if parent.is_dir() else ():
            if p.name.casefold() == 'morrowind.ini':
                section = ini_sections(p.read_bytes().decode('cp1252', 'replace')).get('level up', {})
                return {n: clean(section['level%d' % n]) for n in LEVELS if section.get('level%d' % n)}
    return {}


def settings_text(kinds, levels, sound):
    lines = ['AWLU1']
    for name in SETTINGS:
        value = gmst_value(kinds, name)
        lines.append('set %s %s' % (name, ('%.6g' % value) if name[0] == 'f' else '%d' % value))
    for index in range(27):
        fields = kinds['SKIL'].get(index)
        if fields is None or len(fields.get('SKDT', b'')) != 24:
            raise ValueError('Missing or short skill record %d' % index)
        attribute, special, *use = struct.unpack('<ii4f', fields['SKDT'])
        lines.append('skill %d %d %d %s' % (index, attribute, special, ' '.join('%.6g' % u for u in use)))
    if sound:
        lines.append('sound skillraise ' + sound)
    for name in TEXTS:
        try:
            value = clean(gmst_value(kinds, name))
        except ValueError:
            continue
        if value:
            lines.append('text %s %s' % (name, value))
    for name in GAME_VALUES:
        try:
            value = gmst_value(kinds, name)
        except ValueError:
            continue
        lines.append('gmst %s %s' % (name, ('%.6g' % value) if name[0] == 'f' else '%d' % value))
    for level in sorted(levels):
        lines.append('level %d %s' % (level, levels[level]))
    return '\n'.join(lines) + '\n'


def books_text(raw):
    """levelup/books.txt (AWLB1): every live BOOK record of the master with a skill (BKDT skill id 0..26), one line
    "book INDEX SKILL ID" in ascending folded ID; INDEX is the book's bit in the save's read list (aw_levelup.c
    AW_LevelupBookRead; OpenMW 0.51 mwworld/actionread.cpp: the first read raises the skill)."""
    from mwad.audit import records, subrecords, string
    books = {}
    for tag, flags, payload in records(raw):
        if tag != 'BOOK' or flags & 0x20:
            continue
        fields = dict(subrecords(payload))
        if 'DELE' in fields or len(fields.get('BKDT', b'')) != 20:
            continue
        skill = struct.unpack_from('<i', fields['BKDT'], 12)[0]
        ident = string(fields['NAME']).casefold()
        if 0 <= skill < 27 and ident and ident == ident.strip() and all(32 <= ord(c) < 127 for c in ident) \
                and len(ident) <= 64:
            books[ident] = skill
    if len(books) > BOOKS_MAX:
        raise ValueError('%d skill books, the engine remembers %d' % (len(books), BOOKS_MAX))
    lines = ['AWLB1'] + ['book %d %d %s' % (i, books[k], k) for i, k in enumerate(sorted(books))]
    return '\n'.join(lines) + '\n', len(books)


# Resting and waiting (REST-WAIT-59, docs/RESTING.md; rules of OpenMW 0.51 mwgui/waitdialog.cpp, mwworld/worldimp.cpp
# canRest, mwmechanics/actors.cpp restoreDynamicStats, mechanicsmanagerimp.cpp sleepInBed/isOwned).
REST_SETTINGS = ('fRestMagicMult', 'fEndFatigueMult', 'fFatigueReturnBase', 'fFatigueReturnMult', 'fSleepRandMod',
                 'fSleepRestMod', 'fEncumbranceStrMult')
REST_TEXTS = ('sNotifyMessage1', 'sNotifyMessage2', 'sNotifyMessage64', 'sRestIllegal', 'sRestMenu3', 'sRestMenu2',
              'sRest', 'sWait', 'sUntilHealed', 'sSleepInterrupt') + (
              # LORE-DATE-FORMAT-62: the calendar's names for the shared date layout (aw_questbook.c AW_DateText)
              'sMonthMorningstar', 'sMonthSunsdawn', 'sMonthFirstseed', 'sMonthRainshand', 'sMonthSecondseed',
              'sMonthMidyear', 'sMonthSunsheight', 'sMonthLastseed', 'sMonthHeartfire', 'sMonthFrostfall',
              'sMonthSunsdusk', 'sMonthEveningstar', 'sDay')
NO_SLEEP = 0x04            # CELL DATA flags: sleeping is illegal here without a bed
STUNTED_MAGICKA = 136      # the magic effect that stops magicka coming back while resting


def rest_text(raw, kinds):
    """levelup/rest.txt (AWRS1): the rest settings and lines, the cells where sleeping is illegal ("nosleep X Y" for an
    exterior grid cell, "nosleepi ID" for an interior, the ID folded), the regions whose wilderness rest can be cut
    short ("sleepregion LIST NAME", the region's display name), the beds with an owner ("bed REF RANK|FACTION|GLOBAL|OWNER",
    ids may hold spaces, '-' for an empty field; the Morrowind.esm reference number is its stable id, tools/ref_identity.py)
    and the birthsigns whose ability stunts magicka ("stunted ID")."""
    from mwad.audit import records, subrecords, string
    lines = ['AWRS1']
    for name in REST_SETTINGS:
        lines.append('set %s %.6g' % (name, gmst_value(kinds, name)))
    for name in REST_TEXTS:
        try:
            value = clean(gmst_value(kinds, name))
        except ValueError:
            continue
        if value:
            lines.append('text %s %s' % (name, value))
    beds_script, spells, regions, signs = set(), {}, [], {}
    for tag, flags, payload in records(raw):
        if flags & 0x20 or tag not in ('ACTI', 'SPEL', 'BSGN', 'REGN', 'CELL'):
            continue
        fields = list(subrecords(payload))
        f = dict(fields)
        if 'DELE' in f:
            continue
        if tag == 'ACTI' and string(f.get('SCRI', b'')).casefold().startswith('bed'):
            beds_script.add(string(f['NAME']).casefold())
        elif tag == 'SPEL':
            spells[string(f['NAME']).casefold()] = [struct.unpack_from('<H', v)[0] for k, v in fields if k == 'ENAM']
        elif tag == 'BSGN':
            signs[string(f['NAME']).casefold()] = [string(v).casefold() for k, v in fields if k == 'NPCS']
        elif tag == 'REGN' and f.get('BNAM') and string(f['BNAM']):
            regions.append((string(f['BNAM']), string(f.get('FNAM', b''))))
    for sign, powers in sorted(signs.items()):
        if any(STUNTED_MAGICKA in spells.get(p, ()) for p in powers):
            lines.append('stunted ' + sign)
    for sleep_list, name in sorted(regions):
        if name:
            lines.append('sleepregion %s %s' % (sleep_list.casefold(), name))
    from prepare_focus import cells_of
    for tag, flags, payload in records(raw):
        if tag != 'CELL' or flags & 0x20:
            continue
        head = {}
        for k, v in subrecords(payload):
            if k == 'FRMR':
                break
            head.setdefault(k, v)
        data = head.get('DATA', b'')
        if len(data) == 12 and struct.unpack('<I', data[:4])[0] & NO_SLEEP:
            cell_flags, x, y = struct.unpack('<Iii', data)
            name = string(head.get('NAME', b''))
            lines.append(('nosleepi ' + name.casefold()) if cell_flags & 1 else 'nosleep %d %d' % (x, y))
    for _, _, _, _, refs in cells_of(raw):
        for ref in refs:
            base = string(ref.get('NAME', b'')).casefold()
            if base not in beds_script or 'DELE' in ref:
                continue
            owner = string(ref.get('ANAM', b'')).casefold() or '-'
            faction = string(ref.get('CNAM', b'')).casefold() or '-'
            rank = struct.unpack('<i', ref['INDX'])[0] if len(ref.get('INDX', b'')) == 4 else -2
            glob = string(ref.get('BNAM', b'')).casefold() or '-'
            if owner == '-' and faction == '-':
                continue
            if '|' in owner + faction + glob:
                continue
            lines.append('bed %d %d|%s|%s|%s' % (ref['number'], rank, faction, glob, owner))
    return '\n'.join(lines) + '\n'


def picture(raw, palette, size):
    """A DDS picture scaled to size over black and put on the game palette (AWI1, as tools/prepare_icons.py
    writes)."""
    from prepare_icons import awi, premultiplied, rgba
    rgb, _ = premultiplied(rgba(raw), size)
    return awi(rgb, palette, size)


def prepare(data_files, id1):
    from mwad.audit import string
    from mwad.archives import layered_bsa
    from mwad.paths import child_ci, resolve_data_files
    from mwad.masters import master_path
    from npc_geometry import Assets
    from prepare_combat import convert_wav
    data = resolve_data_files(Path(data_files))
    id1 = Path(id1)
    kinds = load(master_path(data))
    assets = Assets(data, layered_bsa(data))
    (id1 / 'levelup').mkdir(parents=True, exist_ok=True)
    report = {'pictures': {}, 'held': {}}
    sound = None
    record = kinds['SOUN'].get('skillraise')
    if record:
        source = 'sound/' + string(record['FNAM']).replace('\\', '/').casefold()
        try:
            (id1 / 'sound/levelup').mkdir(parents=True, exist_ok=True)
            seconds = convert_wav(assets.read(source), id1 / 'sound/levelup/skillraise.wav')
            sound = 'levelup/skillraise.wav'
            report['sound'] = {'record': 'skillraise', 'source': source, 'seconds': round(seconds, 3)}
        except (KeyError, OSError, ValueError) as error:
            report['held']['sound'] = str(error)
    palette = (id1 / 'gfx/palette.lmp').read_bytes() if (id1 / 'gfx/palette.lmp').is_file() else b''
    if len(palette) != 768:
        report['held']['pictures'] = 'no game palette in the image yet'
    for name in PICTURES if len(palette) == 768 else ():
        source = 'textures/levelup/%s.dds' % name
        try:
            raw = picture(assets.read(source), palette, PICTURE)
        except (KeyError, OSError, ValueError) as error:
            report['held'][name] = str(error)
            continue
        (id1 / 'levelup' / (name + '.awi')).write_bytes(raw)
        report['pictures'][name] = {'source': source, 'sha256': hashlib.sha256(raw).hexdigest()}
    for source in COIN_SOURCES if len(palette) == 768 else ():
        try:
            raw = picture(assets.read(source), palette, (COIN, COIN))
        except (KeyError, OSError, ValueError) as error:
            report['held']['coin:' + source] = str(error)
            continue
        (id1 / 'levelup/coin.awi').write_bytes(raw)
        report['coin'] = source
        break
    rest = rest_text(master_path(data).read_bytes(), kinds)
    (id1 / 'levelup/rest.txt').write_bytes(rest.encode('cp1252'))
    report['rest'] = {'lines': rest.count('\n'), 'no_sleep_cells': rest.count('\nnosleep'),
                      'owned_beds': rest.count('\nbed '), 'sleep_regions': rest.count('\nsleepregion ')}
    books, book_count = books_text(master_path(data).read_bytes())
    (id1 / 'levelup/books.txt').write_bytes(books.encode('cp1252'))
    report['skill_books'] = book_count
    levels = ini_levels(data_files)
    text = settings_text(kinds, levels, sound)
    (id1 / 'levelup/settings.txt').write_bytes(text.encode('cp1252'))
    report['settings'] = {name: gmst_value(kinds, name) for name in SETTINGS}
    report['level_texts'] = len(levels)
    report['settings_sha256'] = hashlib.sha256(text.encode('cp1252')).hexdigest()
    print('Levelling data: %d settings, 27 skills, %d pictures (%d held), %d level texts%s' % (
          len(SETTINGS), len(report['pictures']), len(report['held']), len(levels),
          '' if sound else ', no skill-raise sound'), flush=True)
    return report
