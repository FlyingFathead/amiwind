#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Combat data from the user's own master file (docs/COMBAT.md).

Writes into the image's id1:
  combat/settings.txt  the game settings the melee rules read, and the combat sounds
  combat/actors.txt    one combat sheet per NPC record (fixed or autocalculated stats,
                       best melee weapon, armour rating, Fight/Flee)
  sound/combat/*.wav   the original hit, miss, swish and fall sounds (11025 Hz, 8-bit mono)
  arena/fighters.txt   the Vivec Arena minigame's baked fighters (config/arena_fighters.json)
  arena/f*.mdl         their models with combat frames

Independent readers of the original record layouts; the autocalculation follows the
original game's rules as the OpenMW engine documents them (apps/openmw/mwclass/npc.cpp
autoCalculateAttributes/autoCalculateSkills, mwclass/npc.cpp getArmorRating,
files/data-mw/scripts/omw/combat/local.lua). No values are embedded here: everything is
read from the master at build time.
"""
import argparse
import hashlib
import json
import struct
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import numpy as np
from mwad.audit import records, subrecords, string
from mwad.archives import layered_bsa
from mwad.paths import child_ci, resolve_data_files
from mwad.masters import master_path

SETTINGS = ('fFatigueBase', 'fFatigueMult', 'fCombatDistance', 'fHandToHandReach',
            'fMinHandToHandMult', 'fMaxHandToHandMult', 'fHandtoHandHealthPer',
            'fDamageStrengthBase', 'fDamageStrengthMult', 'fCombatArmorMinMult', 'fCombatKODamageMult',
            'fCombatCriticalStrikeMult', 'fKnockDownMult', 'iKnockDownOddsBase', 'iKnockDownOddsMult',
            'fFatigueAttackBase', 'fFatigueAttackMult', 'fWeaponFatigueMult',
            'fFatigueReturnBase', 'fFatigueReturnMult', 'fUnarmoredBase1', 'fUnarmoredBase2',
            'iBlockMinChance', 'iBlockMaxChance', 'fSwingBlockBase', 'fSwingBlockMult', 'fBlockStillBonus',
            'fFatigueBlockBase', 'fFatigueBlockMult', 'fWeaponFatigueBlockMult',
            'fCombatBlockLeftAngle', 'fCombatBlockRightAngle', 'fCombatDelayNPC',
            'fNPCHealthBarTime', 'fNPCHealthBarFade', 'fWeaponDamageMult',
            # v0.0.63 (HIT-CHANCE-CHECK-62, ENEMY-HEALTH-BAR-62): the hit contact's angles, the Chameleon/Invisibility defence
            'fCombatAngleXY', 'fCombatAngleZ', 'fCombatInvisoMult')
# The player's movement rules (engine/aga/src/aw_move.h, the same order; docs/PLAYER_MOVEMENT.md):
# written as "move NAME VALUE" lines, which the combat loader skips.
MOVE_SETTINGS = ('fMinWalkSpeed', 'fMaxWalkSpeed', 'fEncumberedMoveEffect', 'fBaseRunMultiplier',
                 'fAthleticsRunBonus', 'fSwimRunBase', 'fSwimRunAthleticsMult', 'fSneakSpeedMultiplier',
                 'fEncumbranceStrMult', 'fMinFlySpeed', 'fMaxFlySpeed',
                 'fJumpAcrobaticsBase', 'fJumpAcroMultiplier', 'fJumpEncumbranceBase', 'fJumpEncumbranceMultiplier',
                 'fJumpRunMultiplier', 'fJumpMoveBase', 'fJumpMoveMult',
                 'fFatigueRunBase', 'fFatigueRunMult', 'fFatigueSwimWalkBase', 'fFatigueSwimWalkMult',
                 'fFatigueSwimRunBase', 'fFatigueSwimRunMult', 'fFatigueSneakBase', 'fFatigueSneakMult',
                 'fFatigueJumpBase', 'fFatigueJumpMult', 'fFatigueBase', 'fFatigueMult',
                 # fall damage (v0.0.62, SCRIPTED-EVENT-FALLING-MAGE-61; aw_move.h AW_MoveFallDamage)
                 'fFallDamageDistanceMin', 'fFallDistanceBase', 'fFallDistanceMult', 'fFallAcroBase', 'fFallAcroMult',
                 # the werewolf's run (v0.0.63, WEREWOLF-RUN-SPEED-63; aw_move.h AW_MoveRunSpeed): Bloodmoon's
                 'fWerewolfRunMult',
                 # a creature's walk (v0.0.66, ACTOR-MECHANICS-USE-STATS-66; aw_move.h AW_MoveActorSpeed)
                 'fMinWalkSpeedCreature', 'fMaxWalkSpeedCreature')
# Settings only an add-on master defines: name -> the master (prepare_combat.addon_settings)
ADDON_SETTINGS = {'fWerewolfRunMult': 'Bloodmoon.esm', 'iWereWolfLevelToAttack': 'Bloodmoon.esm',
                  'iWereWolfFleeMod': 'Bloodmoon.esm', 'iWerewolfFightMod': 'Bloodmoon.esm',
                  'fCombatDistanceWerewolfMod': 'Bloodmoon.esm', 'fWereWolfHealth': 'Bloodmoon.esm',
                  'iWereWolfBounty': 'Bloodmoon.esm'}
# ACTOR-MECHANICS-USE-STATS-66 row 16 (OpenMW 0.51 aicombataction.cpp vanillaRateFlee): an NPC below the level flees a
# werewolf by the mod; in the expansions' masters only, written as optional "werewolf NAME VALUE" lines (aw_combat.c).
# WEREWOLF-FORM-NO-REACTION-71: the rest of the form's settings the engine reads from those lines: iWerewolfFightMod
# (combat.cpp isAggressive: a person attacks a werewolf on sight; aw_combat.c), fCombatDistanceWerewolfMod (the
# werewolf's reach, aw_combat.c), fWereWolfHealth and iWereWolfBounty (the change of form and its witnesses, aw_crime.c);
# the engine read them since v0.0.68 and v0.0.69 but the image never carried them (its fallbacks were the masters' values).
# The last master wins in the game: Bloodmoon's (iWereWolfBounty 1000 there, 10000 in Tribunal's).
WEREWOLF_SETTINGS = ('iWereWolfLevelToAttack', 'iWereWolfFleeMod', 'iWerewolfFightMod', 'fCombatDistanceWerewolfMod',
                     'fWereWolfHealth', 'iWereWolfBounty')
# The aggro and flee ratings (engine/aga/src/aw_combat.h aw_combat_ai_t, the same order; docs/COMBAT.md "Combat
# playground"): written as "ai NAME VALUE" lines, which the melee settings' loader skips.
AI_SETTINGS = ('iFightDistanceBase', 'fFightDistanceMultiplier', 'fFightDispMult',
               'fAIFleeHealthMult', 'fAIFleeFleeMult', 'fAIMeleeWeaponMult', 'fAIMeleeArmorMult')
# The crime rules (engine/aga/src/aw_crime.h aw_crime_settings_t, the same order; STEAL-WITNESSED-NO-CRIME-61):
# written as "crime NAME VALUE" lines, which the melee settings' loader skips.
CRIME_SETTINGS = ('fAlarmRadius', 'fCrimeStealing', 'fDispStealing', 'fFightStealing',
                  'fSneakSkillMult', 'fSneakBootMult', 'fSneakDistanceBase', 'fSneakDistanceMultiplier',
                  'fSneakNoViewMult', 'fSneakViewMult', 'iCrimeThreshold',
                  # v0.0.62 (CRIME-59): the other crimes' bounties, disposition changes and Fight, the arrest and jail
                  'iCrimeAttack', 'iCrimeKilling', 'iCrimeTresspass', 'iCrimePickPocket',
                  'iDispAttackMod', 'fDispAttacking', 'iDispKilling', 'iDispTresspass', 'fDispPickPocketMod',
                  'iFightAttack', 'iFightAttacking', 'iFightKilling', 'iFightTrespass', 'iFightPickpocket',
                  'iDaysinPrisonMod', 'iCrimeThresholdMultiplier', 'fCrimeGoldDiscountMult', 'fCrimeGoldTurnInMult')
# Breath and drowning under water (engine/aga/src/aw_breath.h, UNDERWATER-BREATH-62; OpenMW 0.51 actors.cpp
# updateDrowning): written as "breath NAME VALUE" lines, which the other loaders skip; the "drown" sound record as
# "breath sound PATH SECONDS" (OpenMW plays it while the actor drowns).
BREATH_SETTINGS = ('fHoldBreathTime', 'fSuffocationDamage')
BREATH_SOUND = ('drown', 'drown')
# UNDERWATER-SOUND-SILENT-70 (v0.0.73): the "Underwater" sound record, which OpenMW 0.53 plays looped while the camera is
# under water (mwsound/soundmanagerimp.cpp), as "breath underwater PATH VOLUME" (its file, and its record's volume byte:
# the engine hears it through OpenMW's curve, aw_arealoop.h AW_AreaLoopRecordVolume).
UNDERWATER_SOUND = ('underwater', 'Underwater')
# NEAR-WATER-SOUND-SILENT-70 (v0.0.73): the sound OpenMW 0.53 loops near water (mwsound/watersoundupdater.cpp,
# soundmanagerimp.cpp updateWaterSound) by Morrowind.ini's [Water] values (OpenMW's fallback Water_NearWater*): the
# outdoor and the indoor record as "breath nearwater out|in PATH VOLUME" (its file, its record's volume byte), the
# numbers as "breath nearrules RADIUS POINTS INDOOR OUTDOOR" (original units). The values as Morrowind.ini ships them,
# used where the data folder and its parent hold no Morrowind.ini or a value is not readable:
NEAR_WATER_FALLBACK = {'nearwaterradius': 1000.0, 'nearwaterpoints': 8, 'nearwaterindoortolerance': 512.0,
                       'nearwateroutdoortolerance': 1024.0, 'nearwaterindoorid': 'Water Layer',
                       'nearwateroutdoorid': 'Water Layer'}
# Settings only the builder needs (armour classes, magicka).
BUILD_SETTINGS = ('iBaseArmorSkill', 'fLightMaxMod', 'fMedMaxMod', 'iHelmWeight', 'iCuirassWeight',
                  'iPauldronWeight', 'iGreavesWeight', 'iBootsWeight', 'iGauntletWeight', 'iShieldWeight',
                  'fNPCbaseMagickaMult')
# The swing's sounds (engine/aga/src/aw_combat.h AW_SND_*, AW_CombatSwingSounds; docs/COMBAT.md "Sounds"), by the sound
# record OpenMW 0.51 plays: 'Weapon Swish' for every melee swing (mwmechanics/character.cpp playSwishSound), the armour
# hit sounds and 'Health Damage' / 'miss' (files/data-mw/scripts/omw/combat/local.lua applyArmor, onHit), the two punch
# sounds (combat.cpp getHandToHandDamage), 'critical damage' (mwclass/npc.cpp hit). 'Body Fall Medium' is the earlier
# knockdown and death sound.
SOUNDS = (('health', 'Health Damage'), ('miss', 'miss'), ('punch', 'Hand To Hand Hit'),
          ('light', 'Light Armor Hit'), ('medium', 'Medium Armor Hit'), ('heavy', 'Heavy Armor Hit'),
          ('swish', 'Weapon Swish'), ('critical', 'critical damage'), ('fall', 'Body Fall Medium'),
          ('punch2', 'Hand To Hand Hit 2'))
# The slots a blow can land on, in the order of OpenMW's pickRandomArmor bands (local.lua; aw_combat_rules.c
# AW_CombatArmorHitSlot): sheet field 12 gives each one's armour class (- none, l light, m medium, h heavy).
HIT_SLOTS = ('cuirass', 'helmet', 'greaves', 'boots', 'lpauldron', 'rpauldron', 'lgauntlet', 'rgauntlet', 'shield')
# A creature's sound generator types (OpenMW components/esm3/loadsndg.hpp, the SNDG record's DATA value 0..7).
SNDG_TYPES = ('left', 'right', 'swimleft', 'swimright', 'moan', 'roar', 'scream', 'land')
# Original weapon types 0..8 are melee; skill each uses; two-handed (no shield).
WEAPON_SKILL = {0: 22, 1: 5, 2: 5, 3: 4, 4: 4, 5: 4, 6: 7, 7: 6, 8: 6}
TWO_HANDED = {2, 4, 5, 6, 8}
# ACTOR-RANGED-COMBAT-MISSING-66: 9 bow, 10 crossbow, 11 thrown use Marksman (23); a bow shoots arrows (12), a
# crossbow bolts (13), a thrown weapon is its own ammunition (OpenMW 0.51 weapontype.cpp).
RANGED_SKILL = {9: 23, 10: 23, 11: 23}
RANGED_AMMO = {9: 12, 10: 13, 11: None}
# fAIRangeMeleeWeaponMult / fAIMeleeWeaponMult (the masters' game settings 5 and 2): the original rates a ranged
# weapon with the first while its enemy is out of reach, as every fight starts (weaponpriority.cpp rateWeapon).
RANGED_OPENING_MULT = 5.0 / 2.0
# Animation group suffix per weapon type for the fighters' frames.
STANCE = {None: 'handtohand', 0: 'weapononehand', 1: 'weapononehand', 3: 'weapononehand', 7: 'weapononehand',
          2: 'weapontwohand', 8: 'weapontwohand', 4: 'weapontwowide', 5: 'weapontwowide', 6: 'weapontwowide'}
MOVE_SUFFIX = {'handtohand': 'hh', 'weapononehand': '1h', 'weapontwohand': '2c', 'weapontwowide': '2w'}
# Armour type -> rating weight (Npc::getArmorRating slots; bracers sit in the gauntlet slots).
ARMOR_WEIGHT = {0: .1, 1: .3, 2: .1, 3: .1, 4: .1, 5: .1, 6: .05, 7: .05, 8: .1, 9: .05, 10: .05}
ARMOR_SLOT = {0: 'helmet', 1: 'cuirass', 2: 'lpauldron', 3: 'rpauldron', 4: 'greaves', 5: 'boots',
              6: 'lgauntlet', 7: 'rgauntlet', 8: 'shield', 9: 'lgauntlet', 10: 'rgauntlet'}
SLOT_WEIGHT = {'helmet': .1, 'cuirass': .3, 'lpauldron': .1, 'rpauldron': .1, 'greaves': .1, 'boots': .1,
               'lgauntlet': .05, 'rgauntlet': .05, 'shield': .1}
ARMOR_TYPE_GMST = {0: 'iHelmWeight', 1: 'iCuirassWeight', 2: 'iPauldronWeight', 3: 'iPauldronWeight',
                   4: 'iGreavesWeight', 5: 'iBootsWeight', 6: 'iGauntletWeight', 7: 'iGauntletWeight',
                   8: 'iShieldWeight', 9: 'iGauntletWeight', 10: 'iGauntletWeight'}
# 42 frames, inside the alias writer's byte budget (npc_geometry.ALIAS_FRAME_BYTES, TOOL-ALIAS-FRAMES-33).
FRAME_GROUPS = (('idle', 8), ('run', 8), ('attack', 8), ('hit', 4), ('knock', 6), ('death', 8))


def first(fields, tag, default=b''):
    return next((v for k, v in fields if k == tag), default)


def load(master):
    kinds = {k: {} for k in ('NPC_', 'RACE', 'CLAS', 'SKIL', 'WEAP', 'ARMO', 'LEVI', 'GMST', 'SOUN', 'SNDG', 'CREA')}
    for tag, flags, raw in records(master.read_bytes()):
        if tag not in kinds:
            continue
        fields = list(subrecords(raw))
        if tag in ('SNDG', 'CREA'):
            # kept with only what the sound generators need (the ID, the type, the creature, the sound; the model)
            if flags & 0x20 or first(fields, 'DELE'):
                continue
            kinds[tag][string(first(fields, 'NAME')).casefold()] = [(k, v) for k, v in fields
                                                                     if k in ('NAME', 'DATA', 'CNAM', 'SNAM', 'MODL')]
            continue
        if tag == 'SKIL':
            kinds[tag][struct.unpack('<i', first(fields, 'INDX'))[0]] = fields
            continue
        if flags & 0x20 or first(fields, 'DELE'):
            continue
        kinds[tag][string(first(fields, 'NAME')).casefold()] = fields
    return kinds


def addon_master(data, master, loaded):
    """The add-on MASTER's records, read once per prepare (LOADED keeps them by name); {} when it is not there."""
    if master not in loaded:             # each add-on master read once, whatever number of its settings
        try:
            loaded[master] = load(child_ci(data, master))
        except (OSError, FileNotFoundError, KeyError, ValueError):
            loaded[master] = {}
    return loaded[master]


def addon_settings(data, kinds, loaded=None):
    """The settings an add-on master defines (ADDON_SETTINGS: the name and its master): Morrowind.esm's value when it
    has one, else the add-on's, read only for these names; a setting neither has is left out (the engine keeps the
    original's value, aw_move_rules.c)."""
    out, loaded = {}, {} if loaded is None else loaded
    for name, master in ADDON_SETTINGS.items():
        if kinds['GMST'].get(name.casefold()) is not None:
            out[name] = gmst(kinds, name)
            continue
        extra = addon_master(data, master, loaded)
        if extra.get('GMST', {}).get(name.casefold()) is not None:
            out[name] = gmst(extra, name)
    return out


def addon_texts(data, kinds, loaded=None):
    """The text settings an add-on master defines (ADDON_TEXTS), as addon_settings reads the numbers: Morrowind.esm's
    when it has one, else the add-on's; one plain line each (gmst_text), a text neither has is left out (the engine then
    says it on the console only). WEREWOLF-FORM-NO-REACTION-71."""
    out, loaded = {}, {} if loaded is None else loaded
    for name, master in ADDON_TEXTS.items():
        text = gmst_text(kinds, name)
        if not text:
            extra = addon_master(data, master, loaded)
            text = gmst_text(extra, name) if extra.get('GMST') else ''
        if text:
            out[name] = text
    return out


def gmst(kinds, name):
    fields = kinds['GMST'].get(name.casefold())
    if fields is None:
        raise ValueError('Missing game setting ' + name)
    if name[0] == 'f':
        return struct.unpack('<f', first(fields, 'FLTV'))[0]
    return float(struct.unpack('<i', first(fields, 'INTV'))[0])


def gmst_text(kinds, name):
    """A text game setting (STRV) as one plain ASCII line, or '' when the data has none or it is not plain ASCII
    (the engine then says it on the console only)."""
    fields = kinds['GMST'].get(name.casefold())
    if fields is None:
        return ''
    try:
        raw = first(fields, 'STRV')
    except (KeyError, IndexError, ValueError):
        return ''
    words = raw.split(b'\0', 1)[0].decode('latin-1').replace('\r', ' ').replace('\n', ' ').strip()
    # the engine reads combat/settings.txt in lines of up to 127 characters ("text NAME " is 32 of them)
    return words if words.isascii() and words.isprintable() and len(words) <= 90 else ''


# The texts the combat layer shows (RESIST-NORMAL-WEAPONS-61: a weapon with no effect on a target that resists it)
# and the crime rules (STEAL-WITNESSED-NO-CRIME-61: the bounty rose; CRIME-59: the release from jail after one day or
# more, a skill that fell there)
TEXT_SETTINGS = ('sMagicTargetResistsWeapons', 'sCrimeMessage', 'sNotifyMessage42', 'sNotifyMessage43',
                 'sNotifyMessage44', 'sExpelledMessage')   # FACTION-EXPEL-MESSAGE-64: the expulsion's message box
# The texts only an add-on master defines (WEREWOLF-FORM-NO-REACTION-71): the werewolf's alarm when a witness saw the
# change of form (mechanicsmanagerimp.cpp setWerewolf 1968, aw_crime.c), and its refusal of every use (class.cpp
# getWerewolfRefusalAction; carried for the refusal box, which the use key does not show yet)
ADDON_TEXTS = {'sWerewolfAlarmMessage': 'Bloodmoon.esm', 'sWerewolfRefusal': 'Bloodmoon.esm'}


def movement_lines(kinds, settings):
    """The movement rules' settings and each race's male/female weight (RADT: heights, weights, flags at the
    end), which scales an NPC's horizontal movement (OpenMW character.cpp, normalise race speed off)."""
    lines = [f'move {name} {settings[name]:.6g}' for name in MOVE_SETTINGS if name in settings]
    for key in sorted(kinds['RACE']):
        radt = first(kinds['RACE'][key], 'RADT')
        if len(radt) < 20 or not key.isascii() or len(key) > 63:
            continue
        male, female = struct.unpack_from('<2f', radt, len(radt) - 12)
        lines.append(f'moverace {male:.6g} {female:.6g} {key}')
    return lines


def round_even(value):
    return float(round(value))          # Python rounds halves to even, as round_ieee_754


def autocalc(kinds, npc, level):
    """Attributes, skills and health of an NPC with autocalculated stats."""
    female = bool(struct.unpack('<I', first(npc, 'FLAG'))[0] & 1)
    race = first(kinds['RACE'][string(first(npc, 'RNAM')).casefold()], 'RADT')
    bonus = dict(struct.unpack_from('<14i', race, 0)[i:i + 2] for i in range(0, 14, 2))
    attributes = [struct.unpack_from('<2i', race, 56 + 8 * i)[female] for i in range(8)]
    cldt = first(kinds['CLAS'][string(first(npc, 'CNAM')).casefold()], 'CLDT')
    favoured = struct.unpack_from('<2i', cldt, 0)
    specialization = struct.unpack_from('<i', cldt, 8)[0]
    pairs = [struct.unpack_from('<2i', cldt, 12 + 8 * i) for i in range(5)]   # (minor, major)
    for a in favoured:
        if 0 <= a < 8:
            attributes[a] += 10
    skill_data = {i: struct.unpack_from('<2i', first(f, 'SKDT'), 0) for i, f in kinds['SKIL'].items()}
    for a in range(8):
        total = 0.
        for index, (governing, _) in skill_data.items():
            if governing != a:
                continue
            add = .2
            for minor, major in pairs:
                if minor == index:
                    add = .5
                if major == index:
                    add = 1.
            total += add
        attributes[a] = min(round_even(attributes[a] + (level - 1) * total), 100.)
    multiplier = 3 + (2 if specialization == 0 else 1 if specialization == 2 else 0) + (1 if 5 in favoured else 0)
    health = (attributes[0] + attributes[5]) // 2 + multiplier * (level - 1)
    skills = [0.] * 27
    for i, bonus_points in ((0, 10), (1, 25)):
        for pair in pairs:
            if 0 <= pair[i] < 27:
                skills[pair[i]] += bonus_points
    for index, (_, spec) in skill_data.items():
        if not 0 <= index < 27:
            continue
        major = 1. if any(index in pair for pair in pairs) else .1
        same = spec == specialization
        skills[index] = min(round_even(skills[index] + 5 + bonus.get(index, 0) + (5 if same else 0) +
                                       (level - 1) * (major + (.5 if same else 0.))), 100.)
    return [int(a) for a in attributes], [int(s) for s in skills], float(health)


def resolve(kinds, identifier, level, depth=0):
    """A leveled list as a fixed pick: the highest entry at or below the level
    (no chance roll, so every build picks the same item)."""
    key = identifier.casefold()
    if key not in kinds['LEVI'] or depth > 8:
        return key if key not in kinds['LEVI'] else None
    entries, pending = [], None
    for tag, data in kinds['LEVI'][key]:
        if tag == 'INAM':
            pending = string(data).casefold()
        elif tag == 'INTV' and pending is not None:
            lev = struct.unpack('<H', data)[0]
            if lev <= level:
                entries.append((lev, pending))
            pending = None
    if not entries:
        return None
    return resolve(kinds, max(entries)[1], level, depth + 1)


def weapon_rating(w):
    """OpenMW 0.51 weaponpriority.cpp rateWeapon without the enemy (no resistances, hit chance or enchantment): a
    melee weapon (slash^2 + thrust^2 + chop^2) / (slash + thrust + chop) of the mean damages, a thrown weapon twice its
    mean chop, a bow or crossbow its mean chop (the ammunition's is added by the caller), ammunition its mean chop;
    times the weapon's speed (not for ammunition)."""
    typ = struct.unpack_from('<h', w, 8)[0]
    speed = struct.unpack_from('<f', w, 12)[0]
    chop, slash, thrust = ((w[22 + 2 * i] + w[23 + 2 * i]) / 2. for i in range(3))
    if typ in AMMO_TYPES:
        return chop
    if typ == 11:
        rating = chop * 2
    elif typ in RANGED_SKILL:
        rating = chop
    else:
        rating = (slash * slash + thrust * thrust + chop * chop) / (slash + thrust + chop) if slash + thrust + chop else 0.
    return rating * speed


AMMO_TYPES = {12, 13}


def ranged_choice(kinds, items):
    """(rating, item, type, WPDT, ammo item or None) of the best ranged weapon ITEMS can shoot (a bow with arrows, a
    crossbow with bolts, a thrown weapon), None when none can: OpenMW rates a bow or crossbow 0 without its ammunition
    and adds the best ammunition's rating (rateAmmo)."""
    ammo = {}
    for item in items:
        if item in kinds['WEAP']:
            w = first(kinds['WEAP'][item], 'WPDT')
            typ = struct.unpack_from('<h', w, 8)[0]
            if typ in AMMO_TYPES:
                r = weapon_rating(w)
                if typ not in ammo or r > ammo[typ][0]:
                    ammo[typ] = (r, item)
    best = None
    for item in items:
        if item not in kinds['WEAP']:
            continue
        w = first(kinds['WEAP'][item], 'WPDT')
        typ = struct.unpack_from('<h', w, 8)[0]
        if typ not in RANGED_SKILL:
            continue
        need = RANGED_AMMO[typ]
        if need is not None and need not in ammo:
            continue
        rating = weapon_rating(w) + (ammo[need][0] if need is not None else 0.)
        if best is None or rating > best[0]:
            best = (rating, item, typ, w, ammo[need][1] if need is not None else None)
    return best


def fighter_stats(kinds, actor, level):
    """(skills[27], agility, luck, combat) of an NPC_ or CREA record as the weapon choice reads them, or None when the
    record does not give them (the choice then counts every skill as 50, OpenMW rateWeapon's value without a skill).
    An NPC: its stored skills or the auto-calculated ones, combat None. A creature: each skill is its Combat, Magic or
    Stealth value by the skill's specialization (OpenMW 0.51 mwclass/creature.cpp getSkill), combat its Combat value
    (rateWeapon's hit chance of a creature)."""
    try:
        npdt = first(actor, 'NPDT')
        if len(npdt) == 96:
            v = struct.unpack('<24i', npdt)
            combat, magic, stealth = v[14:17]
            skills = []
            for index in range(27):
                sk = first(kinds['SKIL'].get(index, []), 'SKDT')
                spec = struct.unpack_from('<i', sk, 4)[0] if len(sk) >= 8 else 0
                skills.append((combat, magic, stealth)[spec] if 0 <= spec <= 2 else combat)
            return skills, v[2 + 3], v[2 + 7], combat
        if len(npdt) == 52:
            return list(npdt[10:37]), npdt[2 + 3], npdt[2 + 7], None
        if len(npdt) == 12:
            attributes, skills, _ = autocalc(kinds, actor, level)
            return list(skills), attributes[3], attributes[7], None
    except (KeyError, IndexError, struct.error, ValueError, TypeError):
        pass
    return None


def _setting(kinds, name, default):
    try:
        return gmst(kinds, name)
    except (KeyError, ValueError, struct.error, TypeError):
        return default


def combat_rating(kinds, w, stats, mult, ammo_rating=0.):
    """OpenMW 0.51 weaponpriority.cpp rateWeapon of a weapon record's WPDT W for a fighter of STATS (fighter_stats)
    at the start of a fight, without the enemy: the damage term (weapon_rating's, before the speed), a bow's or
    crossbow's best round added (AMMO_RATING, already rated; 0 without one = the weapon rates 0), then 0 when the
    fighter's skill of that weapon is 0 (it prefers its fists), times the hit chance (the skill, or a creature's Combat,
    + Agility / 5 + Luck / 10, times the fresh fatigue term fFatigueBase, as a share clamped to 0.01..1; the enemy's
    evasion is not known when the builder chooses, so it is left out), times the weapon's speed (not for a round),
    times MULT (fAIMeleeWeaponMult, or fAIRangeMeleeWeaponMult for a ranged weapon out of the enemy's reach)."""
    typ = struct.unpack_from('<h', w, 8)[0]
    speed = struct.unpack_from('<f', w, 12)[0]
    chop, slash, thrust = ((w[22 + 2 * i] + w[23 + 2 * i]) / 2. for i in range(3))
    if typ in AMMO_TYPES:
        rating = chop
    elif typ == 11:
        rating = chop * 2
    elif typ in RANGED_SKILL:
        if ammo_rating <= 0:
            return 0.
        rating = chop + ammo_rating
    else:
        rating = (slash * slash + thrust * thrust + chop * chop) / (slash + thrust + chop) if slash + thrust + chop else 0.
    skill = {**WEAPON_SKILL, **RANGED_SKILL, 12: 23, 13: 23}.get(typ)
    value, hit_value, agility, luck = 50, 50, 0, 0
    if stats is not None:
        skills, agility, luck, combat = stats
        value = skills[skill] if skill is not None else 50
        hit_value = value if combat is None else combat
    if value <= 0:
        return 0.
    hit = round((hit_value + agility / 5. + luck / 10.) * _setting(kinds, 'fFatigueBase', 1.25))
    rating *= min(max(hit / 100., .01), 1.)
    if typ not in AMMO_TYPES:
        rating *= speed
    return rating * mult


def best_weapon(kinds, items, stats, ranged):
    """(rating, item, type, WPDT) of the weapon a fighter of STATS takes into a fight from ITEMS by combat_rating, or
    None (its fists, a creature its own attacks): the melee weapons at fAIMeleeWeaponMult; with RANGED a bow or
    crossbow with its best round, or a thrown weapon, at fAIRangeMeleeWeaponMult (every fight starts with the enemy
    out of reach). A rating of 0 never wins."""
    melee_mult = _setting(kinds, 'fAIMeleeWeaponMult', 2.)
    range_mult = _setting(kinds, 'fAIRangeMeleeWeaponMult', 5.)
    weapons = [(item, first(kinds['WEAP'][item], 'WPDT')) for item in items if item in kinds['WEAP']]
    ammo = {}
    if ranged:
        for item, w in weapons:
            typ = struct.unpack_from('<h', w, 8)[0]
            if typ in AMMO_TYPES:
                r = combat_rating(kinds, w, stats, range_mult)
                ammo[typ] = max(ammo.get(typ, 0.), r)
    best = None
    for item, w in weapons:
        typ = struct.unpack_from('<h', w, 8)[0]
        if typ in WEAPON_SKILL:
            r = combat_rating(kinds, w, stats, melee_mult)
        elif ranged and typ in RANGED_SKILL:
            need = RANGED_AMMO[typ]
            r = combat_rating(kinds, w, stats, range_mult, ammo.get(need, 0.) if need is not None else 0.)
        else:
            continue
        if r > 0 and (best is None or r > best[0]):
            best = (r, item, typ, w)
    return best


def equipment(kinds, npc, level, ranged=False):
    """(weapon, armour): weapon (best, item, type, WPDT) the weapon the actor takes into a fight
    (NPC-CREATURE-COMBAT-STYLE-STATS-66: OpenMW 0.51 weaponpriority.cpp rateWeapon with the actor's own skills, see
    best_weapon: a weapon whose skill is 0 is never taken, a low skill lowers its rating by the hit chance); without
    RANGED only the melee weapons are weighed (the held models of the arena fighters); with RANGED
    (ACTOR-RANGED-COMBAT-MISSING-66, the actor table and the combat sheets) a bow, crossbow or thrown weapon the
    inventory can shoot is weighed too, at the opening of a fight (fAIRangeMeleeWeaponMult against
    fAIMeleeWeaponMult). BEST is the weapon's highest maximum damage, as before."""
    items = []
    for tag, data in npc:
        if tag == 'NPCO' and len(data) == 36 and struct.unpack_from('<i', data)[0] != 0:
            item = resolve(kinds, string(data[4:]), level)
            if item:
                items.append(item)
    weapon = best_weapon(kinds, items, fighter_stats(kinds, npc, level), ranged)
    if weapon:
        w = weapon[3]
        weapon = (max(w[23], w[25], w[27]), weapon[1], weapon[2], w)
    armor = {}
    for item in items:
        if item in kinds['ARMO']:
            typ = struct.unpack_from('<i', first(kinds['ARMO'][item], 'AODT'))[0]
            armor.setdefault(ARMOR_SLOT.get(typ), (item, typ))
    if weapon and (weapon[2] in TWO_HANDED or weapon[2] in (9, 10)):    # bows and crossbows are two-handed
        armor.pop('shield', None)
    armor.pop(None, None)
    return weapon, armor


def armor_rating(kinds, armor, skills, settings):
    unarmored = skills[17]
    rating = 0.
    for slot, weight in SLOT_WEIGHT.items():
        if slot not in armor:
            rating += weight * (settings['fUnarmoredBase1'] * unarmored) * (settings['fUnarmoredBase2'] * unarmored)
            continue
        item, typ = armor[slot]
        _, wt, _, _, _, base = struct.unpack_from('<ifiiii', first(kinds['ARMO'][item], 'AODT'))
        limit = settings[ARMOR_TYPE_GMST[typ]]
        if wt == 0:
            value = base
        else:
            skill = skills[21] if wt <= limit * settings['fLightMaxMod'] + .0005 else \
                skills[2] if wt <= limit * settings['fMedMaxMod'] + .0005 else skills[3]
            value = base * skill / settings['iBaseArmorSkill']
        rating += weight * value
    return rating


def text(value):
    return ''.join(c if 32 <= ord(c) < 127 and c not in '\t|' else '?' for c in value)


def sheet(kinds, identifier, settings):
    npc = kinds['NPC_'][identifier]
    npdt = first(npc, 'NPDT')
    level = struct.unpack_from('<h', npdt)[0]
    if len(npdt) == 52:
        attributes = list(npdt[2:10])
        skills = list(npdt[10:37])
        health, magicka, fatigue = struct.unpack_from('<3h', npdt, 38)
        source = 'f'
    elif len(npdt) == 12:
        attributes, skills, health = autocalc(kinds, npc, level)
        fatigue = attributes[0] + attributes[2] + attributes[3] + attributes[5]
        magicka = int(attributes[1] * settings['fNPCbaseMagickaMult'])
        source = 'a'
    else:
        raise ValueError('Malformed NPC NPDT ' + identifier)
    aidt = first(npc, 'AIDT')
    fight, flee = (aidt[2], aidt[3]) if len(aidt) == 12 else (30, 30)
    weapon, armor = equipment(kinds, npc, level, ranged=True)
    if weapon:
        _, item, typ, w = weapon
        weight, speed, reach = struct.unpack_from('<f', w, 0)[0], struct.unpack_from('<f', w, 12)[0], \
            struct.unpack_from('<f', w, 16)[0]
        wfield = [1 + typ, {**WEAPON_SKILL, **RANGED_SKILL}[typ], *w[22:28], round(reach, 4), round(speed, 4),
                  round(weight, 4)]
    else:
        item, typ = '', None
        wfield = [0, 26, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    rating = armor_rating(kinds, armor, skills, settings)
    name = text(string(first(npc, 'FNAM')))
    row = [identifier, name, level, ' '.join(map(str, attributes)), ' '.join(map(str, skills)),
           f'{health} {magicka} {fatigue}', f'{fight} {flee}', ' '.join(map(str, wfield)),
           f'{rating:.3f} {1 if "shield" in armor else 0}', source,
           condition_field(kinds, weapon[3] if weapon else None, armor, settings), hit_field(kinds, armor, settings)]
    return '\t'.join(map(str, row)), {'weapon': item, 'weapon_type': typ, 'armor': sorted(a for a, _ in armor.values()),
                                       'level': level, 'source': source, 'name': name}


ATTRIBUTE_NAMES = ('strength', 'intelligence', 'willpower', 'agility', 'speed', 'endurance', 'personality', 'luck')
SKILL_NAMES = ('block', 'armorer', 'medium armor', 'heavy armor', 'blunt weapon', 'long blade', 'axe', 'spear',
               'athletics', 'enchant', 'destruction', 'alteration', 'illusion', 'conjuration', 'mysticism',
               'restoration', 'alchemy', 'unarmored', 'security', 'sneak', 'acrobatics', 'light armor',
               'short blade', 'marksman', 'mercantile', 'speechcraft', 'hand to hand')


def armor_class(kinds, item, typ, settings):
    """'l', 'm' or 'h': the armour skill of a piece by its weight against its type's weight setting (OpenMW
    mwclass/armor.cpp getEquipmentSkill: up to fLightMaxMod x the setting light, up to fMedMaxMod medium)."""
    weight = struct.unpack_from('<f', first(kinds['ARMO'][item], 'AODT'), 4)[0]
    limit = settings[ARMOR_TYPE_GMST[typ]]
    return 'l' if weight <= limit * settings['fLightMaxMod'] + .0005 else \
        'm' if weight <= limit * settings['fMedMaxMod'] + .0005 else 'h'


def hit_field(kinds, armor, settings):
    # Field 12 of a sheet row: the armour class of every slot a blow can land on (HIT_SLOTS), - for an empty slot.
    return ''.join(armor_class(kinds, *armor[slot], settings) if slot in armor else '-' for slot in HIT_SLOTS)


def condition_field(kinds, wpdt, armor, settings):
    # Field 11 of a sheet row: weapon condition, shield condition, shield armour class (0 light,
    # 1 medium, 2 heavy: its block sound). Condition = the records' full health (WPDT/AODT).
    weapon_health = struct.unpack_from('<h', wpdt, 10)[0] if wpdt else 0
    shield_health, shield_class = 0, 0
    if 'shield' in armor:
        item, _ = armor['shield']
        _, weight, _, health, _, _ = struct.unpack_from('<ifiiii', first(kinds['ARMO'][item], 'AODT'))
        limit = settings['iShieldWeight']
        shield_health = health
        shield_class = 0 if weight <= limit * settings['fLightMaxMod'] + .0005 else \
            1 if weight <= limit * settings['fMedMaxMod'] + .0005 else 2
    return f'{weapon_health} {shield_health} {shield_class}'


def weapon_field(kinds, item):
    # (sheet field 8, WPDT bytes) for a weapon record ID, or fists.
    if not item:
        return [0, 26, 0, 0, 0, 0, 0, 0, 0, 0, 0], None
    key = item.casefold()
    if key not in kinds['WEAP']:
        raise ValueError('Arena player: unknown weapon ' + item)
    w = first(kinds['WEAP'][key], 'WPDT')
    typ = struct.unpack_from('<h', w, 8)[0]
    if typ not in WEAPON_SKILL:
        raise ValueError('Arena player: not a melee weapon ' + item)
    weight, speed, reach = (struct.unpack_from('<f', w, o)[0] for o in (0, 12, 16))
    return [1 + typ, WEAPON_SKILL[typ], *w[22:28], round(reach, 4), round(speed, 4), round(weight, 4)], w


def player_sheet(kinds, settings, preset, loadout=None):
    # The arena player's sheet (config/arena_player.json): the original autocalculation for the
    # race, class and level, then the overrides, then one loadout (weapon or fists, armour, shield).
    # One row in the combat/actors.txt format, id "loadout:NAME".
    race, cls = preset['race'].casefold(), preset['class'].casefold()
    if race not in kinds['RACE'] or cls not in kinds['CLAS']:
        raise ValueError('Arena player: unknown race or class')
    level = int(preset['level'])
    if not 1 <= level <= 100:
        raise ValueError('Arena player: level 1..100')
    loadouts = preset.get('loadouts') or {'fists': {'weapon': None, 'armor': preset.get('armor', [])}}
    loadout = loadout or preset.get('loadout') or next(iter(loadouts))
    if loadout not in loadouts or not loadout.isascii() or ' ' in loadout or len(loadout) > 22:
        raise ValueError('Arena player: unknown or bad loadout name ' + str(loadout))
    gear = loadouts[loadout]
    npc = [('FLAG', struct.pack('<I', 1 if preset.get('female') else 0)), ('RNAM', race.encode() + b'\0'),
           ('CNAM', cls.encode() + b'\0')]
    attributes, skills, health = autocalc(kinds, npc, level)
    for name, value in preset.get('attributes', {}).items():
        attributes[ATTRIBUTE_NAMES.index(name.casefold())] = int(value)
    for name, value in preset.get('skills', {}).items():
        skills[SKILL_NAMES.index(name.casefold())] = int(value)
    if any(not 0 <= v <= 255 for v in attributes + skills):
        raise ValueError('Arena player: values 0..255')
    wfield, wpdt = weapon_field(kinds, gear.get('weapon'))
    armor = {}
    for item in gear.get('armor', []):
        key = item.casefold()
        if key not in kinds['ARMO']:
            raise ValueError('Arena player: unknown armour ' + item)
        typ = struct.unpack_from('<i', first(kinds['ARMO'][key], 'AODT'))[0]
        armor[ARMOR_SLOT[typ]] = (key, typ)
    if 'shield' in armor and (wfield[0] == 0 or wfield[0] - 1 in TWO_HANDED):
        raise ValueError('Arena player: a shield needs a one-handed weapon (fists and two-handed weapons cannot block)')
    fatigue = attributes[0] + attributes[2] + attributes[3] + attributes[5]
    magicka = int(attributes[1] * settings['fNPCbaseMagickaMult'])
    rating = armor_rating(kinds, armor, skills, settings)
    row = ['loadout:' + loadout, text(preset.get('name', 'Arena Challenger'))[:31], level,
           ' '.join(map(str, attributes)), ' '.join(map(str, skills)), f'{health} {magicka} {fatigue}', '0 0',
           ' '.join(map(str, wfield)), f'{rating:.3f} {1 if "shield" in armor else 0}', 'p',
           condition_field(kinds, wpdt, armor, settings), hit_field(kinds, armor, settings)]
    return '\t'.join(map(str, row)), {'loadout': loadout, 'level': level, 'race': race, 'class': cls,
                                      'health': health, 'fatigue': fatigue, 'armor_rating': round(rating, 3),
                                      'hand_to_hand': skills[26], 'agility': attributes[3],
                                      'weapon': gear.get('weapon'), 'shield': 'shield' in armor}


def player_file(kinds, settings, preset):
    # arena/player.txt: "AWAP2", the default loadout's name, then one row per loadout.
    loadouts = preset.get('loadouts') or {'fists': {}}
    default = preset.get('loadout') or next(iter(loadouts))
    rows, report = [], {}
    for name in loadouts:
        row, report[name] = player_sheet(kinds, settings, preset, name)
        rows.append(row)
    return 'AWAP2\n' + 'default ' + default + '\n' + '\n'.join(rows) + '\n', report


def bucket(identifier):
    c = identifier[:1]
    return ord(c) - 97 if 'a' <= c <= 'z' else 26


def write_actors(kinds, settings, path):
    """AWCA1 count, then an index line of 27 fixed-width offsets (a..z, other)
    into the sorted rows that follow, so the engine reads only one bucket."""
    rows, skipped = [], []
    for identifier in sorted(kinds['NPC_']):
        # The console types ASCII: records with other IDs are left out (counted).
        if any(c in identifier for c in '\t\n|') or len(identifier) > 31 or not identifier.isascii():
            skipped.append(identifier)
            continue
        rows.append(sheet(kinds, identifier, settings)[0])
    text = actor_file(rows)
    path.write_text(text, encoding='ascii', newline='\n')
    return len(rows), len(text.encode('ascii')), len(skipped)


def actor_file(rows):
    """The file text for sorted rows: header, index line, rows. A letter with
    no rows points at the next letter's start (or the end), so a lookup reads
    nothing; IDs not starting with a letter are bucket 26."""
    offsets = [None] * 27
    at = 0
    for row in rows:
        b = bucket(row.split('\t', 1)[0])
        if offsets[b] is None:
            offsets[b] = at
        at += len(row.encode('ascii')) + 1
    following = at
    for b in range(25, -1, -1):
        if offsets[b] is None:
            offsets[b] = following
        following = offsets[b]
    if offsets[26] is None:
        offsets[26] = at
    body = '\n'.join(rows) + '\n' if rows else ''
    return f'AWCA1 {len(rows)}\n' + 'I' + ''.join(f' {o:08d}' for o in offsets) + '\n' + body


def near_water_settings(data_files=None, ini_text=None):
    """NEAR-WATER-SOUND-SILENT-70: Morrowind.ini's [Water] NearWater* values (the data folder's, else its parent's),
    each checked; NEAR_WATER_FALLBACK for a missing or unreadable one. Returns (values, notes): notes names every
    value taken from the fallback, and the file when there is none."""
    notes = []
    if ini_text is None:
        ini = None
        for parent in ((Path(data_files), Path(data_files).parent) if data_files is not None else ()):
            for p in sorted(parent.iterdir()) if parent.is_dir() else ():
                if p.name.casefold() == 'morrowind.ini':
                    ini = p
                    break
            if ini is not None:
                break
        if ini is None:
            notes.append('Morrowind.ini')
        ini_text = ini.read_bytes().decode('cp1252', 'replace') if ini is not None else ''
    fields, section = {}, ''
    for line in ini_text.splitlines():
        line = line.strip()
        if line.startswith('['):
            section = line.strip('[]').casefold()
        elif section == 'water' and '=' in line and not line.startswith(';'):
            name, value = line.split('=', 1)
            fields[name.strip().casefold()] = value.strip()
    values = {}
    for name, fallback in NEAR_WATER_FALLBACK.items():
        raw = fields.get(name)
        try:
            if isinstance(fallback, str):
                value = raw if raw and len(raw) <= 31 and raw.isprintable() else None
            elif name == 'nearwaterpoints':
                value = int(raw) if raw is not None and 1 <= int(raw) <= 16 else None
            else:
                value = float(raw) if raw is not None and 0 < float(raw) <= 8192 else None
        except ValueError:
            value = None
        if value is None:
            notes.append(name)
            value = fallback
        values[name] = value
    return values, notes


def near_water_lines(kinds, assets, id1, values):
    """The near-water lines and their files (sound/combat/nearwater.wav, nearwater_in.wav when the indoor record is
    another): [lines], {place: record}. A record missing from the masters leaves its place out."""
    lines, records, converted = [], {}, {}
    for place, name in (('out', 'nearwateroutdoorid'), ('in', 'nearwaterindoorid')):
        record = values[name]
        fields = kinds['SOUN'].get(record.casefold())
        if not fields or not first(fields, 'DATA'):
            continue
        key = converted.get(record.casefold())
        if key is None:
            key = 'nearwater' if not converted else 'nearwater_in'
            source = 'sound/' + string(first(fields, 'FNAM')).replace('\\', '/').casefold()
            convert_wav(assets.read(source), id1 / 'sound/combat' / f'{key}.wav')
            converted[record.casefold()] = key
        lines.append(f'breath nearwater {place} combat/{key}.wav {first(fields, "DATA")[0]}')
        records[place] = record
    if lines:
        lines.append('breath nearrules %.6g %d %.6g %.6g' % (
            values['nearwaterradius'], values['nearwaterpoints'], values['nearwaterindoortolerance'],
            values['nearwateroutdoortolerance']))
    return lines, records


def convert_wav(raw, out):
    """Original PCM WAV -> 11025 Hz 8-bit mono, linear resampling (deterministic)."""
    import io
    with wave.open(io.BytesIO(raw)) as w:
        channels, width, rate, frames = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        data = w.readframes(frames)
    if width == 1:
        samples = (np.frombuffer(data, np.uint8).astype(np.float64) - 128) / 128
    elif width == 2:
        samples = np.frombuffer(data, '<i2').astype(np.float64) / 32768
    else:
        raise ValueError('Unsupported WAV sample width')
    samples = samples.reshape(-1, channels).mean(axis=1)
    count = max(1, int(round(len(samples) * 11025 / rate)))
    resampled = np.interp(np.arange(count) * rate / 11025, np.arange(len(samples)), samples)
    pcm = np.clip(np.rint(resampled * 127 + 128), 0, 255).astype(np.uint8)
    with wave.open(str(out), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(1); w.setframerate(11025); w.writeframes(pcm.tobytes())
    return count / 11025


def frame_times(skeleton, stance):
    """Sample times per group; a missing group repeats the idle start."""
    ev = skeleton.events
    counts = dict(FRAME_GROUPS)
    idle_times, idle_step = skeleton.idle_times(counts['idle'])
    suffix = MOVE_SUFFIX[stance]

    def span(start, stop, count, fallback):
        if start in ev and stop in ev and ev[stop] > ev[start]:
            a, b = ev[start], ev[stop]
            return list(np.linspace(a, b, count, endpoint=False)), (b - a) / count, a, b
        return [fallback] * count, 0.1, None, None
    groups = {'idle': (list(idle_times), idle_step, None, None)}
    run = span(f'runforward{suffix}: loop start', f'runforward{suffix}: loop stop', counts['run'], idle_times[0])
    if run[2] is None:
        run = span('runforward: loop start', 'runforward: loop stop', counts['run'], idle_times[0])
    groups['run'] = run
    groups['attack'] = span(f'{stance}: chop start', f'{stance}: chop large follow stop', counts['attack'], idle_times[0])
    groups['hit'] = span('hit1: start', 'hit1: stop', counts['hit'], idle_times[0])
    groups['knock'] = span('knockdown: start', 'knockdown: stop', counts['knock'], idle_times[0])
    death = span('death1: start', 'death1: stop', counts['death'] - 1, idle_times[0])
    groups['death'] = (death[0] + [ev.get('death1: stop', idle_times[0])], death[1], death[2], death[3])
    hit_key = ev.get(f'{stance}: chop hit')
    a, b = groups['attack'][2], groups['attack'][3]
    hit_fraction = (hit_key - a) / (b - a) if hit_key is not None and a is not None else .5
    return groups, hit_fraction


def bake_fighter(task):
    data, palette, identifier, stance = task
    from mwad.npc import load_master, outfit
    from npc_geometry import Assets, Skeleton, assemble, bake, animated_mdl
    kinds, _, _ = _master(data)
    # The fighter holds what the rules use (equipment(): best melee weapon, the shield
    # unless the weapon is two-handed); NPC-WEAPON-MESH-33.
    npc = kinds['NPC_'][identifier.casefold()]
    weapon, armor = equipment(kinds, npc, struct.unpack_from('<h', first(npc, 'NPDT'))[0])
    carried = {'weapon': weapon[1] if weapon else None, 'shield': armor.get('shield', (None,))[0]}
    appearance = outfit(kinds, identifier, carried=carried)
    assets = Assets(data, layered_bsa(data))
    skeleton = Skeleton(assets, appearance['skeleton'])
    groups, hit_fraction = frame_times(skeleton, stance)
    # Run frames in place (the root's forward motion removed, as the original does; npc_anim.py).
    import npc_anim
    entries = [(t, name == 'run' and groups['run'][2] is not None) for name, _ in FRAME_GROUPS for t in groups[name][0]]
    kit = npc_anim.in_place(skeleton, entries)
    shapes, materials, textures = assemble(assets, appearance, kit, np.arange(len(entries), dtype=float))
    for budget in (480, 384, 320, 256, 192):
        try:
            frames, faces, uv, skin = bake(shapes, materials, textures, palette, budget=budget, reference_frames=8)
            break
        except ValueError as error:
            if str(error) != 'Alias vertex budget exceeded' or budget == 192:
                raise ValueError(identifier + ': ' + str(error)) from error
    raw = animated_mdl(frames, faces, uv, skin)
    layout, at = [], 0
    for name, count in FRAME_GROUPS:
        step = groups[name][1]
        layout.append(f'{name}:{at}:{count}:{step:.4f}' + (f':{hit_fraction:.3f}' if name == 'attack' else ''))
        at += count
    return identifier, raw, {'name': appearance['name'], 'layout': ' '.join(layout), 'frames': len(frames),
                             'vertices': int(frames.shape[1]), 'triangles': len(faces), 'bytes': len(raw),
                             'sha256': hashlib.sha256(raw).hexdigest()}


_masters = {}


NL_ = chr(10)


def _master(data):
    key = str(Path(data).resolve())
    if key not in _masters:
        from mwad.npc import load_master
        _masters[key] = load_master(master_path(data))
    return _masters[key]


def generator_records(kinds):
    """[(type, creature or '', sound)] of the master's SNDG records, in record ID order."""
    out = []
    for key in sorted(kinds['SNDG']):
        fields = kinds['SNDG'][key]
        data = first(fields, 'DATA')
        if len(data) != 4:
            continue
        kind = struct.unpack('<i', data)[0]
        if 0 <= kind < len(SNDG_TYPES):
            out.append((kind, string(first(fields, 'CNAM')).casefold(), string(first(fields, 'SNAM')).casefold()))
    return out


def sound_generators(kinds):
    """{creature ID: [[sound record IDs] per SNDG_TYPES type]} for every creature record, by OpenMW 0.51's rule
    (mwclass/creature.cpp getSoundIdFromSndGen): the generators naming the creature; when it has none of a type, those
    of the first other creature with the same model (records in ID order, as OpenMW's store holds them); else the
    generic ones (no creature named). The engine picks one of a type's sounds at random, as OpenMW does."""
    records_ = generator_records(kinds)
    own, generic = {}, [[] for _ in SNDG_TYPES]
    for kind, creature, sound in records_:
        if creature:
            own.setdefault(creature, [[] for _ in SNDG_TYPES])[kind].append(sound)
        else:
            generic[kind].append(sound)
    model = {key: string(first(fields, 'MODL')).casefold() for key, fields in kinds['CREA'].items()}
    order = sorted(kinds['CREA'])
    by_model = {}
    for creature in order:
        by_model.setdefault(model[creature], []).append(creature)
    table, empty = {}, [[] for _ in SNDG_TYPES]
    for creature in order:
        mine = own.get(creature, empty)
        # OpenMW looks at the same-model creature only when the creature has no sound of the type itself
        other = next((c for c in by_model[model[creature]] if c != creature), None) if model[creature] else None
        row = []
        for kind in range(len(SNDG_TYPES)):
            sounds = list(mine[kind]) or (list(own.get(other, empty)[kind]) if other else [])
            row.append(sounds or list(generic[kind]))
        table[creature] = row
    return table


def generator_name(sound):
    """The file name (without .wav, under sound/combat/g/) of a sound record: its letters and digits, at most 16."""
    return ''.join(c for c in sound.casefold() if c.isalnum())[:16]


def generators_file(table):
    """combat/sndg.txt: "AWSG1 N", then one sorted row per creature: the ID and the eight types' sound names (comma
    lists, '-' for none). Returns the text and the sound records it names {name: record}."""
    names, rows = {}, []
    for creature in sorted(table):
        if not creature.isascii() or any(c in creature for c in '\t\n') or len(creature) > 31:
            continue
        cells = []
        for sounds in table[creature]:
            words = []
            for sound in sounds:
                name = generator_name(sound)
                if names.setdefault(name, sound) != sound:
                    raise ValueError('Two sound records share the file name %s: %s, %s' % (name, names[name], sound))
                if name not in words:
                    words.append(name)
            cells.append(','.join(words) or '-')
        rows.append('\t'.join([creature] + cells))
    return 'AWSG1 %d\n' % len(rows) + ''.join(r + '\n' for r in rows), names


PLAYGROUND_MODES = ('aggro', 'group')


def casts_file(kinds, casts):
    """arena/casts.txt: "AWAC1", then one "MODE<tab>id, id, ..." line per combat playground mode with a default cast
    (config/arena_fighters.json playground_casts; the engine's aw_arena.c reads it when no names are given). Every
    id must be an NPC record of the master (the sheet comes from combat/actors.txt); at most four per mode, the
    combat layer's slots."""
    lines, report = ['AWAC1'], {}
    for mode in sorted(casts):
        if mode not in PLAYGROUND_MODES:
            raise ValueError('Combat playground cast for an unknown mode: %s (modes: %s)' % (mode, ', '.join(PLAYGROUND_MODES)))
        ids = [str(row['id']).casefold() for row in casts[mode]]
        if not 1 <= len(ids) <= 4:
            raise ValueError('Combat playground cast %s: 1 to 4 NPC records, not %d' % (mode, len(ids)))
        for identifier in ids:
            if identifier not in kinds['NPC_'] or ',' in identifier or '\t' in identifier or not identifier.isascii():
                raise ValueError('Combat playground cast %s: not an NPC record: %s' % (mode, identifier))
        lines.append(mode + '\t' + ', '.join(ids))
        report[mode] = ids
    return '\n'.join(lines) + '\n', report


def prepare(data_files, id1, jobs=None, fighters=None):
    data = resolve_data_files(Path(data_files))
    id1 = Path(id1)
    kinds = load(master_path(data))
    settings = {name: gmst(kinds, name) for name in SETTINGS + BUILD_SETTINGS + MOVE_SETTINGS + AI_SETTINGS +
                CRIME_SETTINGS + BREATH_SETTINGS if name not in ADDON_SETTINGS}
    addons = {}                          # the add-on masters, each read once for the numbers and the texts
    settings.update(addon_settings(data, kinds, addons))
    texts = addon_texts(data, kinds, addons)
    (id1 / 'combat').mkdir(parents=True, exist_ok=True)
    (id1 / 'sound/combat').mkdir(parents=True, exist_ok=True)
    from npc_geometry import Assets
    assets = Assets(data, layered_bsa(data))
    lines = ['AWCS1']
    lines += [f'{name} {settings[name]:.6g}' for name in SETTINGS]
    lines += movement_lines(kinds, settings)
    lines += [f'ai {name} {settings[name]:.6g}' for name in AI_SETTINGS]
    lines += [f'werewolf {name} {settings[name]:.6g}' for name in WEREWOLF_SETTINGS if name in settings]
    # A creature's attack delay (OpenMW 0.53 aicombat.cpp startAttackIfReady 697-699: fCombatDelayCreature for a
    # creature, fCombatDelayNPC for a person): its own line, which aw_combat.c reads apart from the counted settings.
    # Read here, in this function, not in the module's lists, which the actor units' code keys reach (prepare_icons.py
    # says the same of this file). A master without it: no line, and a creature waits the person's delay.
    try:
        lines.append(f'fCombatDelayCreature {gmst(kinds, "fCombatDelayCreature"):.6g}')
    except (KeyError, IndexError, ValueError, struct.error):
        pass
    # WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69: the werewolf's first-person field of view and eye (tools/werewolf_view.py)
    from werewolf_view import combat_lines as werewolf_view_lines
    were_lines, were_view = werewolf_view_lines(data_files, assets)
    lines += were_lines
    lines += [f'crime {name} {settings[name]:.6g}' for name in CRIME_SETTINGS]
    lines += [f'breath {name} {settings[name]:.6g}' for name in BREATH_SETTINGS]
    sounds = {}
    for key, record in SOUNDS:
        fields = kinds['SOUN'].get(record.casefold())
        if not fields:
            continue
        source = 'sound/' + string(first(fields, 'FNAM')).replace('\\', '/').casefold()
        raw = assets.read(source)
        seconds = convert_wav(raw, id1 / 'sound/combat' / f'{key}.wav')
        lines.append(f'sound {key} combat/{key}.wav')
        sounds[key] = {'record': record, 'source': source, 'seconds': round(seconds, 3)}
    # the drowning sound (UNDERWATER-BREATH-62): its own line, not one of the swing's sounds (aw_combat.h AW_SND_*)
    key, record = BREATH_SOUND
    fields = kinds['SOUN'].get(record.casefold())
    if fields:
        source = 'sound/' + string(first(fields, 'FNAM')).replace('\\', '/').casefold()
        seconds = convert_wav(assets.read(source), id1 / 'sound/combat' / f'{key}.wav')
        lines.append(f'breath sound combat/{key}.wav {seconds:.3f}')
    # the camera's underwater loop (UNDERWATER-SOUND-SILENT-70): its file and the record's volume byte (DATA's first)
    key, record = UNDERWATER_SOUND
    fields = kinds['SOUN'].get(record.casefold())
    if fields and first(fields, 'DATA'):
        source = 'sound/' + string(first(fields, 'FNAM')).replace('\\', '/').casefold()
        convert_wav(assets.read(source), id1 / 'sound/combat' / f'{key}.wav')
        lines.append(f'breath underwater combat/{key}.wav {first(fields, "DATA")[0]}')
    # the near-water loop (NEAR-WATER-SOUND-SILENT-70): its records and the original's [Water] numbers
    near_values, near_notes = near_water_settings(data_files)
    near_lines, near_records = near_water_lines(kinds, assets, id1, near_values)
    lines += near_lines
    # Every creature's sound generators (combat/sndg.txt, the sounds under sound/combat/g/): the combat playground's
    # sounds mode plays them; creature fights and the creatures' own animation keys will use the same table.
    generator_text, generator_sounds = generators_file(sound_generators(kinds))
    (id1 / 'combat/sndg.txt').write_text(generator_text, encoding='ascii', newline='\n')
    (id1 / 'sound/combat/g').mkdir(parents=True, exist_ok=True)
    converted, missing, generator_bytes = 0, [], 0
    for name, record in sorted(generator_sounds.items()):
        fields = kinds['SOUN'].get(record)
        source = 'sound/' + string(first(fields, 'FNAM')).replace('\\', '/').casefold() if fields else None
        try:
            raw = assets.read(source) if source else None
        except (KeyError, FileNotFoundError, ValueError):
            raw = None
        if raw is None:
            missing.append(record)
            continue
        convert_wav(raw, id1 / 'sound/combat/g' / f'{name}.wav')
        generator_bytes += (id1 / 'sound/combat/g' / f'{name}.wav').stat().st_size
        converted += 1
    # Clip lengths the engine times states by (the player's knockdown, a block without frames):
    # the original base_anim text keys.
    from npc_geometry import Skeleton
    events = Skeleton(assets).events
    clips = {}
    for key, start, stop, extra in (('knockdown', 'knockdown: start', 'knockdown: stop', None),
                                    ('block', 'shield: block start', 'shield: block stop', 'shield: block hit')):
        if start in events and stop in events and events[stop] > events[start]:
            length = events[stop] - events[start]
            hit = (events[extra] - events[start]) / length if extra and extra in events else 0
            lines.append(f'anim {key} {length:.4f} {hit:.4f}')
            clips[key] = round(length, 4)
    for name in TEXT_SETTINGS:
        setting = gmst_text(kinds, name)
        if setting:
            lines.append('text %s %s' % (name, setting))
    lines += ['text %s %s' % (name, texts[name]) for name in ADDON_TEXTS if name in texts]
    (id1 / 'combat/settings.txt').write_text('\n'.join(lines) + '\n', encoding='ascii', newline='\n')
    count, size, skipped = write_actors(kinds, settings, id1 / 'combat/actors.txt')
    report = {'settings': {k: settings[k] for k in SETTINGS + AI_SETTINGS + CRIME_SETTINGS}, 'sounds': sounds, 'clips': clips,
              'sound_generators': {'creatures': generator_text.count('\n') - 1, 'sounds': converted,
                                   'bytes': generator_bytes, 'missing': missing},
              'actors': {'count': count, 'bytes': size, 'skipped_non_ascii_or_long_ids': skipped},
              'near_water': {'records': near_records, 'values': near_values, 'fallback': near_notes},
              'werewolf_view': were_view}
    preset = json.loads((ROOT / 'config/arena_player.json').read_text(encoding='utf-8'))
    player_text, report['arena_player'] = player_file(kinds, settings, preset)
    (id1 / 'arena').mkdir(parents=True, exist_ok=True)
    (id1 / 'arena/player.txt').write_text(player_text, encoding='ascii', newline='\n')
    config = json.loads((ROOT / 'config/arena_fighters.json').read_text(encoding='utf-8'))
    text_casts, report['playground_casts'] = casts_file(kinds, config.get('playground_casts') or {})
    (id1 / 'arena/casts.txt').write_text(text_casts, encoding='ascii', newline='\n')
    # Levelling (LEVEL-UP-58, docs/CHARACTER_CREATION.md "Levelling"): the stats the rolls above read rise by the
    # original's levelling rules; their settings, skill records, level-up pictures and sound, in the same step.
    from prepare_levelup import prepare as prepare_levelup
    report['levelup'] = prepare_levelup(data_files, id1)
    chosen = fighters if fighters is not None else [row['id'] for row in config['fighters']]
    if chosen:
        from build_jobs import resolve_jobs
        palette = (id1 / 'gfx/palette.lmp').read_bytes()
        tasks = []
        for identifier in chosen:
            key = identifier.casefold()
            if key not in kinds['NPC_']:
                raise ValueError('Arena fighter is not an NPC record: ' + identifier)
            weapon, _ = equipment(kinds, kinds['NPC_'][key], struct.unpack_from('<h', first(kinds['NPC_'][key], 'NPDT'))[0])
            tasks.append((data, palette, key, STANCE[weapon[2] if weapon else None]))
        (id1 / 'arena').mkdir(parents=True, exist_ok=True)
        rows, baked = [f'AWAF1 {len(tasks)}'], {}
        # every fighter from the unit cache arena-fighter when it was baked before with the same record, stance,
        # palette, bake code and settings; the rest baked and each kept the moment it is back (tools/actor_units.py,
        # NPC-LIBRARY-NO-UNIT-CACHE-63: the image step baked all of them again in every build)
        import actor_units
        import pass_cache
        cache = actor_units.open_cache(actor_units.FIGHTER_CACHE, ((__file__, 'bake_fighter'),),
                                       pass_cache.source_digest((__file__, 'bake_fighter')),
                                       pass_cache.previous_digests((__file__, 'bake_fighter')),
                                       pass_cache.covered_lines((__file__, 'bake_fighter')))
        made, cached = actor_units.bake_fighters(tasks, min(resolve_jobs(jobs), len(tasks)), cache,
                                                 actor_units.fighter_inputs,
                                                 log=lambda *a, **k: print(*a, file=sys.stderr, **k))
        print('Arena fighters: %d (%d from the unit cache %s, %d baked)' % (
            len(tasks), cached, actor_units.FIGHTER_CACHE, len(tasks) - cached), file=sys.stderr, flush=True)
        for identifier, raw, record in made:
            record = dict(record)
            stem = 'f' + hashlib.sha256(identifier.encode()).hexdigest()[:12]
            (id1 / 'arena' / f'{stem}.mdl').write_bytes(raw)
            # Voice lines beside the model (the animation kit's layout file; docs/ANIMATION.md "Voices"):
            # the Pit's fights say their original attack, hit, flee and death lines.
            import npc_anim
            from mwad.npc import outfit
            master = _master(data)
            voices = npc_anim.voices_of(master[2], outfit(master[0], identifier))
            (id1 / 'arena' / f'{stem}.anm').write_text(record['layout'] + ' ' + npc_anim.voice_words(voices) + NL_,
                                                       encoding='ascii', newline=NL_)
            record['voice_lines'] = {t: len(v) for t, v in voices.items()}
            rows.append('\t'.join((identifier, f'arena/{stem}.mdl', text(record['name']), record['layout'])))
            baked[identifier] = {**record, 'model': f'arena/{stem}.mdl'}
            print('Arena fighter ready:', identifier, record['bytes'], 'bytes', file=sys.stderr, flush=True)
        (id1 / 'arena/fighters.txt').write_text('\n'.join(rows) + '\n', encoding='ascii', newline='\n')
        report['fighters'] = baked
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--data-files', type=Path, required=True)
    p.add_argument('--id1', type=Path, required=True, help='image id1 folder (needs gfx/palette.lmp for fighters)')
    p.add_argument('--fighter', action='append', help='bake only these NPC records (default: config/arena_fighters.json)')
    p.add_argument('--no-fighters', action='store_true', help='combat sheets and sounds only')
    p.add_argument('--jobs', type=int)
    from npc_geometry import add_root_rule_arg, apply_root_rule
    add_root_rule_arg(p)
    a = p.parse_args()
    apply_root_rule(a)
    print(json.dumps(prepare(a.data_files, a.id1, a.jobs, [] if a.no_fighters else a.fighter), indent=2))
