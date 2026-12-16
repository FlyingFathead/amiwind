# SPDX-License-Identifier: GPL-3.0-only
"""The actor table: one compact record per NPC and creature record of the three masters (docs/ACTOR_STATE.md).

Built once from the game data by the mwscript stage, written as sections of id1/mwscript.awm that stay on disk
(the engine reads one row when an actor is first needed, aw_actorstate.c):

  ACTB  96 bytes an actor, sorted by its folded id (binary search by id):
          u16 id  u8 kind (0 NPC, 1 creature)  u8 flags (ACTOR_*)  u16 level
          u16 attributes[8]  u8 skills[27]  u8 hello fight flee alarm  u8 disposition  u8 reputation  i8 rank
          u16 health magicka fatigue  u16 race class faction (strings, 0xFFFF none)  u32 gold
          u16 first inventory entry, u16 entries  u16 first spell entry, u16 entries
          u8 weapon (its inventory entry, 0xFF none)  u8 creature type (bits 0-6; bit 7, v0.0.72: a creature whose
          FLAG has "weapon and shield", which has an inventory store as an NPC does: OpenMW creature.cpp
          hasInventoryStore)  u16 attack min/max x3 (creatures)  u16 soul
  AINV  6 bytes an inventory entry: u16 item (AITM row)  i16 count  u8 flags (INV_*)  u8 0
  AITM  32 bytes an item, shared by every actor that carries it and every script that names it:
          u16 id  u8 kind (ITEM_*)  u8 type (weapon or armour type)  u16 condition  u16 armour rating
          u8 damage[6] (chop, slash, thrust: min, max)  u16 flags (1 two-handed)  f32 weight  f32 speed  f32 reach
          u16 enchantment (AENC row, 0xFFFF none; v0.0.61, the engine also reads the 28-byte rows before it)
          u16 held model (string: the model an actor holding the item is drawn with, held_model; 0xFFFF none; a
              weapon's and a shield's; written 0 and read by nothing before v0.0.69)
        A carriable light (a LIGH with the can-carry flag, NPC-CARRIED-LIGHTS-ONLY-GUARDS-69, v0.0.69) is an other
        item of type OTHER_CARRIED_LIGHT with its held model (its own mesh's item model), its record's radius in the
        armour rating's field and LIGHT_FLICKERS / LIGHT_FIRE in the flags: the engine takes it out at night from the
        actor's own inventory (aw_actorstate.c AW_ActorCarriedLight); every other other item keeps type 0.
  ASPT  4 bytes a spell: u16 id  u8 type (0 spell, 1 ability, 2 blight, 3 disease, 4 curse, 5 power)
          u8 the SPDT flags (1 autocalc, 2 a starting spell of the player, 4 always succeeds; 0 before v0.0.61)
        Every SPEL record of the masters has a row (v0.0.74; before, only the spells an actor, a race, a script, the
        start rule, a trap or a birthsign named): first the named ones in the order they were named, then every other
        one in the masters' record order, so a row keeps its number when a spell no one names is added after it.
  AENC  16 bytes an enchantment (every ENCH record), sorted by its folded id (binary search by id; v0.0.61):
          u16 id  u8 type (ENDT: 0 cast once, 1 when strikes, 2 when used, 3 constant)  u8 flags (1 autocalc)
          f32 cast cost (before the caster's Enchant skill)  f32 charge (the item's full charge)
          u16 first AEFF entry  u8 entries  u8 0
  APCS  the starting spells of a new character (v0.0.61, OpenMW autocalcspell.cpp autoCalcPlayerSpells): a 16-byte
        head f32 fPCbaseMagickaMult  f32 fAutoPCSpellChance  u16 iAutoPCSpellMax  u16 iAutoSpellAttSkillMin
        f32 fEffectCostMult, then u16 an ASPT row per spell flagged as a starting spell, in the masters' record order
  ASPL  2 bytes a spell entry: u16 spell (ASPT row)
  ASPE  4 bytes per ASPT row: u16 first AEFF entry, u8 entries, u8 0; AEFF 14 bytes an effect: i16 effect, i8 skill,
        i8 attribute, u8 range, u8 0, u16 area, u16 duration, u16 magnitude min, u16 max (ENAM)
  AMGE  12 bytes per magic effect index 0..142: u32 flags, f32 base cost, u8 school, u8 present (MGEF MEDT),
        u16 name (string: the effect's game setting, effect_names; 0xFFFF none)
  ASPC  4 bytes per ASPT row: u16 name (string, 0xFFFF none)  u16 cost (the game's price rule, spell_cost); the
        spells the dialogue's Spells service sells (on disk)
  OACT  2 bytes per OBJS row: the actor its id names (ACTB row, 0xFFFF none); resident, for the scripts' targets

The stats are the record's own (NPDT); NPCs with autocalculated stats (12-byte NPDT) get them by the original
autocalculation as OpenMW documents it (rule from OpenMW apps/openmw/mwclass/npc.cpp autoCalculateAttributes,
autoCalculateSkills; the same code as the combat sheets, tools/prepare_combat.py autocalc). Creatures' 27 skills are
their combat, magic and stealth values by each skill's specialization (rule from OpenMW mwclass/creature.cpp
getSkill). Carried levelled lists are resolved as the combat sheets do (the highest entry at or below the level),
and the equipped weapon and armour are the combat sheets' (prepare_combat.equipment). Race powers are added to an
NPC's spells (OpenMW mwclass/npc.cpp). Nothing of the game is in the repo: everything is read at build time.
"""
import struct


ACTOR_FEMALE, ACTOR_ESSENTIAL, ACTOR_RESPAWN, ACTOR_AUTOCALC = 1, 2, 4, 8
ACTOR_WALKS, ACTOR_SWIMS, ACTOR_FLIES, ACTOR_BIPEDAL = 16, 32, 64, 128
INV_EQUIPPED, INV_LEVELLED, INV_RESTOCKS = 1, 2, 4
ITEM_UNKNOWN, ITEM_WEAPON, ITEM_ARMOR, ITEM_CLOTHING, ITEM_OTHER, ITEM_LEVELLED = 0, 1, 2, 3, 4, 5
OTHER_ITEMS = ('ALCH', 'APPA', 'BOOK', 'INGR', 'LIGH', 'LOCK', 'MISC', 'PROB', 'REPA')
ACTB_BYTES, AINV_BYTES, AITM_BYTES, ASPT_BYTES, AENC_BYTES = 96, 6, 32, 4, 16
SPELL_PC_START = 2
ENCH_TYPES = 4                  # ENDT 0 cast once, 1 when strikes, 2 when used, 3 constant effect
CREATURE_HOLDS = 0x80           # ACTB creature type byte: the creature has an inventory store (FLAG 0x4, v0.0.72)
# MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.72): the game settings that name the twelve bound items and their values in
# Morrowind.esm, in the engine's order (engine/aga/src/aw_bound.c kinds)
BOUND_ITEMS = (('sMagicBoundDaggerID', 'Bound_Dagger'), ('sMagicBoundLongswordID', 'Bound_Longsword'),
               ('sMagicBoundMaceID', 'Bound_Mace'), ('sMagicBoundBattleAxeID', 'Bound_Battle_Axe'),
               ('sMagicBoundSpearID', 'Bound_Spear'), ('sMagicBoundLongbowID', 'Bound_Longbow'),
               ('sMagicBoundCuirassID', 'Bound_Cuirass'), ('sMagicBoundHelmID', 'Bound_Helm'),
               ('sMagicBoundBootsID', 'Bound_Boots'), ('sMagicBoundShieldID', 'Bound_Shield'),
               ('sMagicBoundRightGauntletID', 'Bound_Gauntlet_Right'),
               ('sMagicBoundLeftGauntletID', 'Bound_Gauntlet_Left'))
NONE = 0xFFFF
TWO_HANDED = {2, 4, 5, 6, 8}
GOLD = 'Gold_001'
GOLD_ALIASES = ('gold_005', 'gold_010', 'gold_025', 'gold_100')


SHIELD_TYPE = 8                 # AODT armour type of a shield
# NPC-CARRIED-LIGHTS-ONLY-GUARDS-69: a carriable light's item row (engine/aga/src/aw_actorstate.c reads the same
# numbers). LHDT: f32 weight, i32 value, i32 time, i32 radius, u8 colour[4], u32 flags (OpenMW esm3 loadligh.hpp:
# dynamic 1, can carry 2, negative 4, flicker 8, fire 16, off by default 32, flicker slow 64, pulse 128, pulse slow
# 256); the original equips only a light that can be carried (OpenMW apps/openmw/mwclass/light.cpp canBeEquipped).
OTHER_CARRIED_LIGHT = 1         # AITM type of an other item that is a carriable light
LIGHT_CARRY = 0x2
LIGHT_FLICKERS = 0x8 | 0x40 | 0x80 | 0x100
LIGHT_FIRE = 0x10
CARRIED_LIGHT_FLICKERS, CARRIED_LIGHT_FIRE = 1, 2     # the AITM flags of a carriable light (held_lights.catalogue_flags)


def held_model(mesh):
    """The model a held weapon or shield is drawn with (ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69): the item model of its
    mesh, the one the player holds and the world shows (the item model table: tools/prepare_item_models.py model_path
    of tools/prepare_inventory.py mesh_key; the two lines are repeated here so this table reaches no baking code, and
    tests/test_actor_held_model.py keeps them equal). '' for no mesh."""
    import hashlib
    key = str(mesh).replace('\\', '/').strip().casefold()
    return 'progs/items/m%s.mdl' % hashlib.sha256(key.encode('utf-8')).hexdigest()[:16] if key else ''


def carried_light(fields):
    """The item row fields of a LIGH record (its subrecords FIELDS) that an actor can carry (NPC-CARRIED-LIGHTS-ONLY-
    GUARDS-69): type OTHER_CARRIED_LIGHT, its held model (the item model of its own mesh, held_model), its radius
    (the armour rating's field) and whether it flickers or is a fire (the flags); {} for a light that cannot be carried
    or a short LHDT (it stays an other item of type 0, as before)."""
    d = _first(fields, 'LHDT')
    if len(d) < 24:
        return {}
    radius, = struct.unpack_from('<i', d, 12)
    flags, = struct.unpack_from('<I', d, 20)
    if not flags & LIGHT_CARRY:
        return {}
    return {'type': OTHER_CARRIED_LIGHT, 'rating': min(0xFFFF, max(0, radius)),
            'flags': (CARRIED_LIGHT_FLICKERS if flags & LIGHT_FLICKERS else 0) |
                     (CARRIED_LIGHT_FIRE if flags & LIGHT_FIRE else 0),
            'held': held_model(_text(_first(fields, 'MODL')))}


def item_id(ident):
    """The item a script's id means: the gold coins are one item (OpenMW containerextensions.cpp)."""
    return GOLD if ident.casefold() in GOLD_ALIASES else ident


def _first(fields, tag, default=b''):
    return next((v for k, v in fields if k == tag), default)


def _text(data):
    return data.split(b'\0', 1)[0].decode('cp1252', 'replace')


def _clamp(v, lo, hi, what, report):
    if v < lo or v > hi:
        report.setdefault('clamped', {}).setdefault(what, 0)
        report['clamped'][what] += 1
        return max(lo, min(hi, v))
    return v


SPELL_AUTOCALC = 1
MGEF_NO_DURATION, MGEF_NO_MAGNITUDE, MGEF_APPLIED_ONCE = 0x4, 0x8, 0x1000
RANGE_TARGET = 2


def _f32(v):
    return struct.unpack('<f', struct.pack('<f', v))[0]


AEFF_BYTES, AMGE_BYTES, MAGIC_EFFECTS = 14, 12, 143


def effect_names(records):
    """The game's name of every magic effect index. The masters keep one sEffect<Name> setting per effect, in the
    effects' own order after sEffects (Morrowind.esm 0..136, then the expansions' new ones), so the n-th such setting
    in load order names effect n. Nothing is listed by hand; the build refuses an effect of the data without a name."""
    keys = [k for k in records.get('GMST', {}) if k.startswith('seffect') and k != 'seffects']
    out = [''] * MAGIC_EFFECTS
    for i, k in enumerate(keys[:MAGIC_EFFECTS]):
        out[i] = _text(_first(records['GMST'][k], 'STRV'))
    return out


def spell_effects(fields):
    """[(effect, skill, attribute, range, 0, area, duration, magnitude min, magnitude max)] of a spell's ENAM
    entries, clamped to the row's 16-bit fields."""
    def c(v):
        return max(0, min(0xFFFF, v))
    out = []
    for tag, d in fields:
        if tag != 'ENAM' or len(d) < 24:
            continue
        effect, skill, attr, rng, area, duration, lo, hi = struct.unpack_from('<hbbiiiii', d)
        out.append((effect, skill, attr, rng & 255, 0, c(area), c(duration), c(lo), c(hi)))
    return out


def spell_cost(records, fields):
    """A spell's cost as the game prices it (rule from OpenMW mwmechanics/spellutil.cpp calcSpellCost and
    calcEffectCost, the game-spell method; our own code): the record's SPDT cost unless it is autocalculated, else the
    sum over its effects (ENAM) of 0.5 (min + max magnitude, each at least 1) x 0.1 base cost x duration (at least 1
    unless applied once) + 0.05 area x base cost, times fEffectCostMult, x 1.5 on target; rounded."""
    spdt = _first(fields, 'SPDT')
    if len(spdt) < 12:
        return 0
    _type, cost, flags = struct.unpack_from('<iii', spdt)
    if not flags & SPELL_AUTOCALC:
        return cost
    g = records.get('GMST', {}).get('feffectcostmult')
    raw = _first(g, 'FLTV') if g else b''
    mult = struct.unpack('<f', raw)[0] if len(raw) == 4 else 0.5
    total = 0.0
    for tag, d in fields:
        if tag != 'ENAM' or len(d) < 24:
            continue
        effect, _skill, _attr, rng, area, duration, lo, hi = struct.unpack_from('<hbbiiiii', d)
        medt = _first(records.get('MGEF', {}).get(effect, []), 'MEDT')
        if len(medt) < 12:
            continue
        _school, base, eflags = struct.unpack_from('<ifi', medt)
        lo, hi = (lo, hi) if not eflags & MGEF_NO_MAGNITUDE else (1, 1)
        lo, hi = max(1, lo), max(1, hi)
        duration = duration if not eflags & MGEF_NO_DURATION else 1
        if not eflags & MGEF_APPLIED_ONCE:
            duration = max(1, duration)
        x = _f32(0.5 * (lo + hi))
        x = _f32(x * _f32(_f32(0.1) * base))
        x = _f32(x * duration)
        x = _f32(x + _f32(_f32(_f32(0.05) * max(0, area)) * base))
        x = max(0.0, _f32(x * mult))
        if rng == RANGE_TARGET:
            x = _f32(x * 1.5)
        total = _f32(total + x)
    return int(total + 0.5)              # std::round of a non-negative cost


class ActorTables:
    """The actor and item tables of the game data; strings interned through STRING (Program.string)."""

    def __init__(self, data, string):
        import prepare_combat   # the autocalculation and equipment rules of the combat sheets (one implementation)
        self.pc = prepare_combat
        self.data = data
        self.string = string
        self.records = data.records
        self.report = {}
        self.items = []            # AITM rows (dicts)
        self.item_index = {}
        self.spells = []           # ASPT rows
        self.spell_index = {}
        self.inventory = []        # AINV rows
        self.spell_list = []       # ASPL rows
        self.rows = []             # ACTB rows (dicts), sorted by id
        self.index = {}            # folded id -> ACTB row
        g = self.records['GMST']
        self.settings = {}
        for name in ('fNPCbaseMagickaMult', 'iBaseArmorSkill', 'fLightMaxMod', 'fMedMaxMod', 'iHelmWeight',
                     'iCuirassWeight', 'iPauldronWeight', 'iGreavesWeight', 'iBootsWeight', 'iGauntletWeight',
                     'iShieldWeight', 'fUnarmoredBase1', 'fUnarmoredBase2'):
            f = g.get(name.casefold())
            if f is None:
                continue
            raw = _first(f, 'FLTV') if name[0] == 'f' else _first(f, 'INTV')
            if len(raw) == 4:
                self.settings[name] = struct.unpack('<f' if name[0] == 'f' else '<i', raw)[0]
        self._enchantments()
        # AITM row 0 is the gold item: an actor's gold (its record's gold value) counts as it (OpenMW: gold_005,
        # gold_010, gold_025 and gold_100 are gold_001 for the scripts' item calls, containerextensions.cpp)
        self.item(GOLD)
        self._build()
        # MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.72): the twelve bound items get their AITM rows after every actor's own
        # items (those rows keep their numbers; the scripts' items follow), so the engine can give one to any person or
        # creature that casts a Bound effect and its fights weigh it (OpenMW 0.53 mwmechanics/spelleffects.cpp
        # addBoundItem 184-217); the id is its game setting's value, else Morrowind.esm's. No actor's own list is meant
        # to name one (the engine counts an actor's bound items from its record's changes): bound_items_carried says.
        bound = []
        for name, default in BOUND_ITEMS:
            f = g.get(name.casefold())
            bound.append(self.item((_text(_first(f, 'STRV')) if f else '') or default))
        self.report['bound_items'] = bound
        self.report['bound_items_carried'] = sum(1 for row, _count, _flags in self.inventory if row in set(bound))
        # the starting spells of a new character (OpenMW autoCalcPlayerSpells walks the spell store in the masters'
        # record order: the records dict keeps the first-seen order, as OpenMW's store does)
        self.pc_start = []
        for key, fields in self.records['SPEL'].items():
            spdt = _first(fields, 'SPDT')
            if len(spdt) >= 12 and struct.unpack_from('<i', spdt)[0] == 0 and \
                    struct.unpack_from('<i', spdt, 8)[0] & SPELL_PC_START:
                self.pc_start.append(self.spell(_text(_first(fields, 'NAME')) or key))
        self.report['pc_start_spells'] = len(self.pc_start)
        self.trap_spells = getattr(data, 'trap_spells', {})

    # --- enchantments (AENC, v0.0.61) ---
    def _enchantments(self):
        """Every ENCH record of the masters, sorted by folded id: type, autocalc flag, the cast cost and the full
        charge by OpenMW 0.51's rules (spellutil.cpp getEffectiveEnchantmentCastCost before the caster's skill, and
        getEnchantmentCharge; the one implementation is prepare_inventory's effect_cost / max_charge), its effects."""
        import prepare_inventory
        rec = self.records
        mgef = {}
        for index, fields in rec.get('MGEF', {}).items():
            medt = _first(fields, 'MEDT')
            if len(medt) >= 12:
                _school, base, flags = struct.unpack_from('<ifi', medt)
                mgef[index] = (base, flags)
        settings = {}
        for name in ('feffectcostmult', 'imagicitemchargeonce', 'imagicitemchargestrike', 'imagicitemchargeuse',
                     'imagicitemchargeconst'):
            f = rec['GMST'].get(name)
            raw = (_first(f, 'FLTV') if name[0] == 'f' else _first(f, 'INTV')) if f else b''
            settings[name] = struct.unpack('<f' if name[0] == 'f' else '<i', raw)[0] if len(raw) == 4 else \
                {'feffectcostmult': 0.5, 'imagicitemchargeonce': 1, 'imagicitemchargestrike': 10,
                 'imagicitemchargeuse': 5, 'imagicitemchargeconst': 10}[name]
        self.enchants = []
        self.enchant_index = {}
        for key in sorted(rec.get('ENCH', {}), key=lambda k: k.encode('cp1252', 'replace')):
            fields = rec['ENCH'][key]
            endt = _first(fields, 'ENDT')
            if len(endt) < 16:
                continue
            typ, cost, charge, flags = struct.unpack_from('<4i', endt)
            if not 0 <= typ < ENCH_TYPES:
                self.report.setdefault('enchantments_bad_type', []).append(key)
                continue
            raw = [struct.unpack_from('<hbbiiiii', d) for t, d in fields if t == 'ENAM' and len(d) >= 24]
            try:
                full = prepare_inventory.max_charge((typ, cost, charge, flags), raw, mgef, settings)
                cast = sum(prepare_inventory.effect_cost(e, mgef, settings['feffectcostmult']) for e in raw) \
                    if flags & 1 else float(cost)
            except ValueError:
                self.report.setdefault('enchantments_unknown_effect', []).append(key)
                continue
            self.enchant_index[key] = len(self.enchants)
            # the id as the engine compares it: the folded key (the rows are sorted by it)
            self.enchants.append({'id': self.string(key), 'type': typ, 'flags': flags & 1,
                                  'cost': _f32(max(0.0, cast)), 'charge': _f32(max(0.0, full)),
                                  'effects': spell_effects(fields)})
        self.report['enchantments'] = len(self.enchants)

    def enchant(self, ident):
        """AENC row of an enchantment id, NONE when the masters have no such record."""
        return self.enchant_index.get((ident or '').casefold(), NONE)

    # --- shared tables ---
    def item(self, ident):
        """AITM row of an item id (any carried record, a levelled list, or a name no record has)."""
        key = ident.casefold()
        if key in self.item_index:
            return self.item_index[key]
        row = {'id': self.string(ident), 'kind': ITEM_UNKNOWN, 'type': 0, 'health': 0, 'rating': 0,
               'damage': bytes(6), 'flags': 0, 'weight': 0.0, 'speed': 0.0, 'reach': 0.0, 'enchant': NONE,
               'held': ''}
        r = self.records
        for tag in ('WEAP', 'ARMO', 'CLOT', 'BOOK'):
            if key in r[tag]:
                row['enchant'] = self.enchant(_text(_first(r[tag][key], 'ENAM')))
                break
        if key in r['WEAP']:
            w = _first(r['WEAP'][key], 'WPDT')
            if len(w) >= 28:
                weight, _value, typ, health, speed, reach = struct.unpack_from('<fihhff', w, 0)[:6]
                row.update(kind=ITEM_WEAPON, type=typ & 255, health=max(0, health), damage=bytes(w[22:28]),
                           flags=1 if typ in TWO_HANDED else 0, weight=weight, speed=speed, reach=reach,
                           held=held_model(_text(_first(r['WEAP'][key], 'MODL'))))
        elif key in r['ARMO']:
            a = _first(r['ARMO'][key], 'AODT')
            if len(a) >= 24:
                typ, weight, _value, health, _enchant, rating = struct.unpack_from('<ifiiii', a, 0)
                row.update(kind=ITEM_ARMOR, type=typ & 255, health=min(0xFFFF, max(0, health)),
                           rating=min(0xFFFF, max(0, rating)), weight=weight)
                if typ == SHIELD_TYPE:
                    row['held'] = held_model(_text(_first(r['ARMO'][key], 'MODL')))
        elif key in r['CLOT']:
            c = _first(r['CLOT'][key], 'CTDT')
            row.update(kind=ITEM_CLOTHING, type=(struct.unpack_from('<i', c)[0] & 255) if len(c) >= 4 else 0,
                       weight=struct.unpack_from('<f', c, 4)[0] if len(c) >= 8 else 0.0)
        elif key in r['LEVI']:
            row['kind'] = ITEM_LEVELLED
        elif any(key in r[t] for t in OTHER_ITEMS):
            row['kind'] = ITEM_OTHER
            if key in r['LIGH']:
                row.update(carried_light(r['LIGH'][key]))
        self.item_index[key] = len(self.items)
        self.items.append(row)
        return self.item_index[key]

    def spell(self, ident):
        key = ident.casefold()
        if key in self.spell_index:
            return self.spell_index[key]
        f = self.records['SPEL'].get(key)
        spdt = _first(f, 'SPDT') if f else b''
        self.spell_index[key] = len(self.spells)
        name = _text(_first(f, 'FNAM')) if f else ''
        self.spells.append({'id': self.string(ident), 'type': struct.unpack_from('<i', spdt)[0] & 255
                            if len(spdt) >= 4 else 255, 'name': self.string(name) if name else NONE,
                            'flags': struct.unpack_from('<i', spdt, 8)[0] & 255 if len(spdt) >= 12 else 0,
                            'cost': min(0xFFFF, max(0, spell_cost(self.records, f))) if f else 0,
                            'effects': spell_effects(f) if f else []})
        return self.spell_index[key]

    # --- one actor ---
    def _carried(self, fields, level):
        """[(item id, count, flags)] of NPCO entries; levelled lists resolved by the combat sheets' rule."""
        out = []
        for tag, d in fields:
            if tag != 'NPCO' or len(d) != 36:
                continue
            count = struct.unpack_from('<i', d)[0]
            if count == 0:
                continue
            name = _text(d[4:])
            flags = INV_RESTOCKS if count < 0 else 0
            if name.casefold() in self.records['LEVI']:
                picked = self.pc.resolve(self.records, name, level)
                if picked is None:
                    continue
                name, flags = picked, flags | INV_LEVELLED
            out.append((name, abs(count), flags))
        return out

    def _spells(self, fields):
        return [_text(d) for tag, d in fields if tag == 'NPCS']

    def _npc(self, key, fields):
        npdt = _first(fields, 'NPDT')
        flag = struct.unpack('<I', _first(fields, 'FLAG', b'\0\0\0\0')[:4])[0]
        level = struct.unpack_from('<h', npdt)[0] if len(npdt) >= 2 else 1
        row = {'kind': 0, 'flags': (ACTOR_FEMALE if flag & 1 else 0) | (ACTOR_ESSENTIAL if flag & 2 else 0) |
               (ACTOR_RESPAWN if flag & 4 else 0)}
        if len(npdt) == 52:
            attributes, skills = list(npdt[2:10]), list(npdt[10:37])
            health, magicka, fatigue = struct.unpack_from('<3H', npdt, 38)
            disposition, reputation, rank = npdt[44], npdt[45], struct.unpack_from('<b', npdt, 46)[0]
            gold = struct.unpack_from('<i', npdt, 48)[0]
        elif len(npdt) == 12:
            row['flags'] |= ACTOR_AUTOCALC
            race = _text(_first(fields, 'RNAM')).casefold()
            clas = _text(_first(fields, 'CNAM')).casefold()
            if race not in self.records['RACE'] or clas not in self.records['CLAS']:
                self.report.setdefault('autocalc_missing_race_or_class', []).append(key)
                return None
            attributes, skills, health = self.pc.autocalc(self.records, fields, level)
            # dynamic stats of an autocalculated NPC: fatigue Strength + Willpower + Agility + Endurance, magicka
            # Intelligence x fNPCbaseMagickaMult (OpenMW creaturestats.cpp, recalculateMagicka)
            fatigue = attributes[0] + attributes[2] + attributes[3] + attributes[5]
            magicka = int(attributes[1] * self.settings.get('fNPCbaseMagickaMult', 2.0))
            disposition, reputation, rank = npdt[2], npdt[3], struct.unpack_from('<b', npdt, 4)[0]
            gold = struct.unpack_from('<i', npdt, 8)[0]
        else:
            self.report.setdefault('malformed', []).append(key)
            return None
        aidt = _first(fields, 'AIDT')
        ai = (min(255, struct.unpack_from('<H', aidt)[0]), aidt[2], aidt[3], aidt[4]) if len(aidt) >= 5 else (0, 0, 0, 0)
        race = _text(_first(fields, 'RNAM'))
        spells = self._spells(fields)
        if race.casefold() in self.records['RACE']:
            spells += [_text(d) for t, d in self.records['RACE'][race.casefold()] if t == 'NPCS']
        row.update(level=level, attributes=[int(a) for a in attributes], skills=[int(s) for s in skills],
                   ai=ai, disposition=disposition, reputation=reputation, rank=rank,
                   dynamic=(int(health), int(magicka), int(fatigue)), race=race,
                   clas=_text(_first(fields, 'CNAM')), faction=_text(_first(fields, 'ANAM')), gold=gold,
                   carried=self._carried(fields, level), spells=spells, attack=(0,) * 6, soul=0, ctype=0)
        weapon, armor = self.pc.equipment(self.records, fields, level, ranged=True)
        row['equipped'] = {weapon[1]} if weapon else set()
        row['equipped'] |= {a for a, _ in armor.values()}
        row['weapon'] = weapon[1] if weapon else None
        return row

    def _creature(self, key, fields):
        d = _first(fields, 'NPDT')
        if len(d) != 96:
            self.report.setdefault('malformed', []).append(key)
            return None
        v = struct.unpack('<24i', d)
        ctype, level, attributes = v[0], v[1], list(v[2:10])
        health, magicka, fatigue, soul, combat, magic, stealth = v[10:17]
        attack, gold = v[17:23], v[23]
        flag = struct.unpack('<I', _first(fields, 'FLAG', b'\0\0\0\0')[:4])[0]
        skills = []
        for index in range(27):
            sk = _first(self.records['SKIL'].get(index, []), 'SKDT')
            spec = struct.unpack_from('<i', sk, 4)[0] if len(sk) >= 8 else 0
            skills.append((combat, magic, stealth)[spec] if 0 <= spec <= 2 else combat)
        aidt = _first(fields, 'AIDT')
        ai = (min(255, struct.unpack_from('<H', aidt)[0]), aidt[2], aidt[3], aidt[4]) if len(aidt) >= 5 else (0, 0, 0, 0)
        carried = self._carried(fields, level)
        # NPC-CREATURE-COMBAT-STYLE-STATS-66 (CREATURE-COMBAT-WEAPON-54): a creature whose FLAG has "weapon and shield"
        # (0x4) fights with the weapon and wears the armour its inventory gives, as an NPC does (OpenMW 0.51
        # mwclass/creature.cpp hit: the weapon's damage when the creature has kWeapon and a weapon equipped;
        # mwworld/inventorystore.cpp autoEquip for creatures with the flag); the same choice as an NPC's
        equipped, weapon = set(), None
        if flag & 4:
            picked, armor = self.pc.equipment(self.records, fields, level, ranged=True)
            weapon = picked[1] if picked else None
            equipped = ({weapon} if weapon else set()) | {a for a, _ in armor.values()}
        return {'kind': 1, 'flags': (ACTOR_ESSENTIAL if flag & 0x80 else 0) | (ACTOR_RESPAWN if flag & 2 else 0) |
                (ACTOR_WALKS if flag & 0x40 else 0) | (ACTOR_SWIMS if flag & 0x10 else 0) |
                (ACTOR_FLIES if flag & 0x20 else 0) | (ACTOR_BIPEDAL if flag & 1 else 0),
                'level': level, 'attributes': attributes, 'skills': skills, 'ai': ai, 'disposition': 0,
                'reputation': 0, 'rank': -1, 'dynamic': (health, magicka, fatigue), 'race': '', 'clas': '',
                'faction': '', 'gold': gold, 'carried': carried, 'spells': self._spells(fields), 'attack': attack,
                'soul': soul, 'ctype': ctype, 'equipped': equipped, 'weapon': weapon, 'holds': bool(flag & 4)}

    def _build(self):
        rec = self.records
        rows = []
        for key, fields in rec['NPC_'].items():
            row = self._npc(key, fields)
            if row:
                rows.append((key, _text(_first(fields, 'NAME')), row))
        for key, fields in rec['CREA'].items():
            row = self._creature(key, fields)
            if row:
                rows.append((key, _text(_first(fields, 'NAME')), row))
        rows.sort(key=lambda r: r[0].encode('cp1252', 'replace'))
        r = self.report
        for key, name, row in rows:
            row['id'] = self.string(name)
            row['attributes'] = [_clamp(a, 0, 0xFFFF, 'attribute', r) for a in row['attributes']]
            row['skills'] = [_clamp(s, 0, 255, 'skill', r) for s in row['skills']]
            row['dynamic'] = [_clamp(x, 0, 0xFFFF, 'dynamic', r) for x in row['dynamic']]
            row['attack'] = [_clamp(x, 0, 0xFFFF, 'attack', r) for x in row['attack']]
            row['inv_first'] = len(self.inventory)
            weapon = 0xFF
            for name_, count, flags in row['carried']:
                if name_.casefold() in {e.casefold() for e in row['equipped']}:
                    flags |= INV_EQUIPPED
                    if row['weapon'] and name_.casefold() == row['weapon'].casefold() and weapon == 0xFF:
                        weapon = len(self.inventory) - row['inv_first']
                self.inventory.append((self.item(item_id(name_)),_clamp(count, 1, 32767, 'count', r), flags))
            row['inv_count'] = len(self.inventory) - row['inv_first']
            row['weapon_entry'] = weapon if weapon < 255 else 0xFF
            row['spell_first'] = len(self.spell_list)
            seen = set()
            for s in row['spells']:
                if s.casefold() not in seen:
                    seen.add(s.casefold())
                    self.spell_list.append(self.spell(s))
            row['spell_count'] = len(self.spell_list) - row['spell_first']
            self.index[key] = len(self.rows)
            self.rows.append(row)
        r['actors'] = len(self.rows)
        r['npcs'] = sum(1 for x in self.rows if x['kind'] == 0)
        r['creatures'] = len(self.rows) - r['npcs']
        r['autocalc'] = sum(1 for x in self.rows if x['flags'] & ACTOR_AUTOCALC)

    def actor(self, ident):
        """ACTB row of an actor id, or None."""
        return self.index.get(ident.casefold())

    def sections(self, objects):
        """{tag: (bytes, rows)} of the actor sections; OBJECTS: the program's object table rows (OACT)."""
        s = self.string
        # TRAPS-WHEN-OPENED-63: every trap spell a placed door or container names gets its ASPT row, after every other
        # row (the actors' and the scripts' rows keep their numbers); the engine finds it by id (ASPX) when a trap
        # springs and casts it with the spell code (aw_cast.c AW_CastOn)
        self.report['trap_spells'] = sum(1 for key, ident in self.trap_spells.items()
                                         if key in self.records['SPEL'] and self.spell(ident) >= 0)
        # CHARGEN-ABILITY-DESCRIPTIONS-STOP-67: every birthsign's spells get their ASPT rows too, after every other row
        # (the numbers above stay as they were). The birthsign window lists a sign's spells by these rows and the new
        # character gets them by the same rows (the shared stats record's birthsign rows, tools/actor_stats.py
        # shared_section); before, a spell no actor, race or start rule named had none: 15 of the 19 spells of the
        # base game's 13 signs (The Steed's Charioteer, The Thief's Akaviri Danger-sense ...) were shown and given as
        # nothing. In the masters' record order; a spell id the masters lack is counted and left out.
        given, unknown = 0, []
        for sign, fields in self.records.get('BSGN', {}).items():
            for tag, data in fields:
                if tag != 'NPCS':
                    continue
                ident = _text(data)
                if ident.casefold() in self.records['SPEL']:
                    self.spell(ident)
                    given += 1
                else:
                    unknown.append('%s: %s' % (sign, ident))
        self.report['birthsign_spells'] = given
        self.report['birthsign_spells_unknown'] = unknown
        actb = bytearray()
        for row in self.rows:
            actb += struct.pack('>HBBH8H27B4BBBbHHHHHHIHHHHBB6HH', row['id'], row['kind'], row['flags'],
                                max(0, min(0xFFFF, row['level'])), *row['attributes'], *row['skills'], *row['ai'],
                                row['disposition'], row['reputation'], max(-128, min(127, row['rank'])),
                                *row['dynamic'], s(row['race']) if row['race'] else NONE,
                                s(row['clas']) if row['clas'] else NONE, s(row['faction']) if row['faction'] else NONE,
                                max(0, min(0xFFFFFFFF, row['gold'])), row['inv_first'], row['inv_count'],
                                row['spell_first'], row['spell_count'], row['weapon_entry'],
                                (row['ctype'] & 127) | (CREATURE_HOLDS if row.get('holds') else 0),
                                *row['attack'], max(0, min(0xFFFF, row['soul'])))
        ainv = b''.join(struct.pack('>HhBB', i, c, f, 0) for i, c, f in self.inventory)
        # the held models' paths are interned here, after every string the tables and the scripts named before
        held = [s(r['held']) if r['held'] else NONE for r in self.items]
        self.report['held_models'] = len({r['held'] for r in self.items if r['held']})
        aitm = b''.join(struct.pack('>HBBHH6sHfffHH', r['id'], r['kind'], r['type'], r['health'], r['rating'],
                                    r['damage'], r['flags'], r['weight'], r['speed'], r['reach'], r['enchant'], h)
                        for r, h in zip(self.items, held))
        aspl = b''.join(struct.pack('>H', i) for i in self.spell_list)
        # APCS (v0.0.61): the settings of the starting-spell rule, then the starting spells
        g = self.records['GMST']

        def setting(name, default):
            f = g.get(name.casefold())
            raw = (_first(f, 'FLTV') if name[0] == 'f' else _first(f, 'INTV')) if f else b''
            return struct.unpack('<f' if name[0] == 'f' else '<i', raw)[0] if len(raw) == 4 else default
        apcs = struct.pack('>ffHHf', setting('fPCbaseMagickaMult', 1.0), setting('fAutoPCSpellChance', 50.0),
                           max(0, min(0xFFFF, setting('iAutoPCSpellMax', 100))),
                           max(0, min(0xFFFF, setting('iAutoSpellAttSkillMin', 70))), setting('fEffectCostMult', 0.5))
        apcs += b''.join(struct.pack('>H', i) for i in self.pc_start)
        # AMGE: the magic effects (Spellmaking, Enchanting, casting)
        mgef = self.records.get('MGEF', {})
        names = effect_names(self.records)
        missing = [i for i in range(MAGIC_EFFECTS) if i in mgef and not names[i]]
        if missing:
            raise ValueError('magic effects without a name in the game settings: %s' % missing[:10])
        amge = bytearray()
        for i in range(MAGIC_EFFECTS):
            medt = _first(mgef.get(i, []), 'MEDT')
            school, base, flags = struct.unpack_from('<ifi', medt) if len(medt) >= 12 else (255, 0.0, 0)
            name = s(names[i]) if names[i] else NONE
            amge += struct.pack('>IfBBH', flags & 0xFFFFFFFF, base, school & 255, 1 if len(medt) >= 12 else 0, name)
        # SPELLS-NOT-NAMED-LEFT-OUT-OF-BUILD-74: every other spell of the masters gets its ASPT row (with its effects,
        # name and cost) after every row above, in the masters' record order. Before, a row existed only for a spell an
        # actor, a race, a script, the start rule, a trap or a birthsign named: 286 of the three masters' 1,065 spells
        # (the shrine and Imperial skill blessings, the Wild, Daedric, Assured, Masterful, Surpassing and Sanguine
        # sets, Fortify X Skill, Weakness to Frost ...) had none, so no console AddSpell, no dbg give spell, no cast and
        # no saved game could name them. The rows above keep their numbers (a saved game names a spell by its row), and
        # their strings are interned here, after every string the tables named before (the held models', the effects'),
        # so every earlier string keeps its number too.
        before = len(self.spells)
        for key, fields in self.records['SPEL'].items():
            if key not in self.spell_index:
                self.spell(_text(_first(fields, 'NAME')) or key)
        self.report['spells_no_one_names'] = len(self.spells) - before
        self.report['spells'] = len(self.spells)
        aspt = b''.join(struct.pack('>HBB', r['id'], r['type'], r['flags']) for r in self.spells)
        aspc = b''.join(struct.pack('>HH', r['name'], r['cost']) for r in self.spells)
        # ASPE / AEFF: each spell's effects
        aspe, aeff = bytearray(), bytearray()
        for r in self.spells:
            aspe += struct.pack('>HBB', len(aeff) // AEFF_BYTES, min(255, len(r['effects'])), 0)
            for e in r['effects'][:255]:
                aeff += struct.pack('>hbbBBHHHH', *e)
        # AENC (v0.0.61): the enchantments, their effects in the same AEFF list after the spells'
        aenc = bytearray()
        for r in self.enchants:
            aenc += struct.pack('>HBBffHBB', r['id'], r['type'], r['flags'], r['cost'], r['charge'],
                                len(aeff) // AEFF_BYTES, min(255, len(r['effects'])), 0)
            for e in r['effects'][:255]:
                aeff += struct.pack('>hbbBBHHHH', *e)
        if len(aeff) // AEFF_BYTES > 0xFFFF:
            raise ValueError('spell and enchantment effects too many for 16-bit indexes')
        oact = b''.join(struct.pack('>H', NONE if self.actor(o['id']) is None else self.actor(o['id']))
                        for o in objects)
        if len(self.rows) > 0xFFFE or len(self.items) > 0xFFFE or len(self.inventory) > 0xFFFF \
                or len(self.spell_list) > 0xFFFF or len(self.spells) > 0xFFFE:
            raise ValueError('actor tables too large for 16-bit indexes')
        assert len(actb) == ACTB_BYTES * len(self.rows)

        def by_id(index):   # v0.0.63 (MW-CONSOLE-COMMANDS-62): the rows sorted by folded id, for a lookup by id
            order = sorted(index.items(), key=lambda kv: kv[0].encode('cp1252', 'replace'))
            return b''.join(struct.pack('>H', row) for _key, row in order), len(order)
        return {'AIDX': by_id(self.item_index), 'ASPX': by_id(self.spell_index),'ACTB': (bytes(actb), len(self.rows)), 'AINV': (ainv, len(self.inventory)),
                'AITM': (aitm, len(self.items)), 'ASPT': (aspt, len(self.spells)), 'ASPL': (aspl, len(self.spell_list)),
                'ASPC': (aspc, len(self.spells)), 'ASPE': (bytes(aspe), len(self.spells)),
                'AEFF': (bytes(aeff), len(aeff) // AEFF_BYTES), 'AMGE': (bytes(amge), MAGIC_EFFECTS),
                'AENC': (bytes(aenc), len(self.enchants)), 'APCS': (apcs, len(self.pc_start)),
                'OACT': (oact, len(objects))}


def read_actor(raw, index):
    """One ACTB row as a dict (tests, the measurement)."""
    v = struct.unpack_from('>HBBH8H27B4BBBbHHHHHHIHHHHBB6HH', raw, ACTB_BYTES * index)
    return {'id': v[0], 'kind': v[1], 'flags': v[2], 'level': v[3], 'attributes': list(v[4:12]),
            'skills': list(v[12:39]), 'hello': v[39], 'fight': v[40], 'flee': v[41], 'alarm': v[42],
            'disposition': v[43], 'reputation': v[44], 'rank': v[45], 'health': v[46], 'magicka': v[47],
            'fatigue': v[48], 'race': v[49], 'class': v[50], 'faction': v[51], 'gold': v[52], 'inv_first': v[53],
            'inv_count': v[54], 'spell_first': v[55], 'spell_count': v[56], 'weapon': v[57], 'type': v[58] & 127,
            'holds': bool(v[58] & CREATURE_HOLDS), 'attack': list(v[59:65]), 'soul': v[65]}
