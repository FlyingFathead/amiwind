# SPDX-License-Identifier: GPL-3.0-only
"""The actor record (docs/ACTOR_STATE.md): the builder's actor table on a small synthetic game data set (fixed and
autocalculated NPCs, a creature, items, a levelled list, spells; no game data in the repo), and the engine's
aw_actorstate.c natively on that file: lookup, the stats' OpenMW rules, inventory, spells, death, saved games."""
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]

from mwscript.gamedata import GameData  # noqa: E402
from mwscript.compiler import compile_program, bindings  # noqa: E402
from mwscript import awms  # noqa: E402
from mwscript.actors import read_actor, INV_EQUIPPED, INV_LEVELLED, ACTOR_FEMALE, ACTOR_AUTOCALC, ACTOR_WALKS  # noqa: E402
from mwscript.actors import INV_SHEET, INV_RESTOCKS, ITEM_CLOTHING, ACTB_BYTES  # noqa: E402


def sub(tag, data):
    if isinstance(data, str):
        data = data.encode('cp1252') + b'\0'
    return tag.encode('ascii') + struct.pack('<I', len(data)) + data


def record(tag, *subs, flags=0):
    payload = b''.join(subs)
    return tag.encode('ascii') + struct.pack('<III', len(payload), 0, flags) + payload


def npco(count, name):
    return sub('NPCO', struct.pack('<i', count) + name.encode('ascii').ljust(32, b'\0'))


def npcs(name):
    return sub('NPCS', name.encode('ascii').ljust(32, b'\0'))


def aidt(hello, fight, flee, alarm):
    return sub('AIDT', struct.pack('<HBBB3sI', hello, fight, flee, alarm, b'\0' * 3, 0))


RESULT_CHOICE = 'Choice "Yes" 1 "No" 2'

def master_bytes():
    out = [record('GMST', sub('NAME', 'fNPCbaseMagickaMult'), sub('FLTV', struct.pack('<f', 2.0)))]
    for i in range(27):   # skill i: governed by attribute i % 8, specialization i % 3
        out.append(record('SKIL', sub('INDX', struct.pack('<i', i)), sub('SKDT', struct.pack('<ii4f', i % 8, i % 3, 1, 1, 1, 1))))
    radt = struct.pack('<14i', 5, 10, 6, 5, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)          # +10 Long Blade, +5 Axe
    radt += b''.join(struct.pack('<2i', 40 + i, 30 + i) for i in range(8)) + struct.pack('<4fi', 1, 1, 1, 1, 0)
    out.append(record('RACE', sub('NAME', 'Test Race'), sub('RADT', radt), npcs('race power')))
    cldt = struct.pack('<3i', 0, 5, 0) + b''.join(struct.pack('<2i', m, M) for m, M in ((8, 5), (9, 6), (10, 7), (11, 4), (12, 0)))
    out.append(record('CLAS', sub('NAME', 'Test Class'), sub('CLDT', cldt + struct.pack('<2i', 0, 0))))
    out.append(record('SPEL', sub('NAME', 'test spell'), sub('FNAM', 'Spell of Testing'), sub('SPDT', struct.pack('<3i', 0, 5, 0))))
    # an autocalculated spell (SPDT flags 1): its cost from its effect and the magic effect's base cost (MGEF 14)
    # the effects' names: one sEffect<Name> setting per effect index, in order after sEffects (effect 14 Fire Damage)
    out.append(record('GMST', sub('NAME', 'sEffects'), sub('STRV', 'Effects')))
    for i in range(14):
        out.append(record('GMST', sub('NAME', 'sEffectTest%d' % i), sub('STRV', 'Test Effect %d' % i)))
    out.append(record('GMST', sub('NAME', 'sEffectFireDamage'), sub('STRV', 'Fire Damage')))
    out.append(record('MGEF', sub('INDX', struct.pack('<i', 14)), sub('MEDT', struct.pack('<ifi', 2, 5.0, 0) + bytes(24))))
    out.append(record('SPEL', sub('NAME', 'auto spell'), sub('FNAM', 'Auto Spell'), sub('SPDT', struct.pack('<3i', 0, 99, 1)),
                      sub('ENAM', struct.pack('<hbbiiiii', 14, -1, -1, 2, 0, 5, 10, 20))))
    out.append(record('SPEL', sub('NAME', 'race power'), sub('SPDT', struct.pack('<3i', 5, 0, 0))))
    out.append(record('SPEL', sub('NAME', 'other spell'), sub('SPDT', struct.pack('<3i', 1, 0, 0))))
    # RESIST-NORMAL-WEAPONS-61 (v0.0.62): always-active spells carry Resist (98) and Weakness (36) to Normal Weapons:
    # an ability 100 (the game's "immune to normal weapons"), a disease 20-40 (the middle, 30, counts), and a castable
    # spell and a power with 98 that must not count until cast
    out.append(record('SPEL', sub('NAME', 'rat immunity'), sub('SPDT', struct.pack('<3i', 1, 0, 0)),
                      sub('ENAM', struct.pack('<hbbiiiii', 98, -1, -1, 0, 0, 0, 100, 100))))
    out.append(record('SPEL', sub('NAME', 'rat pox'), sub('SPDT', struct.pack('<3i', 3, 0, 0)),
                      sub('ENAM', struct.pack('<hbbiiiii', 36, -1, -1, 0, 0, 0, 20, 40)),
                      sub('ENAM', struct.pack('<hbbiiiii', 98, -1, -1, 0, 0, 0, 5, 5))))
    out.append(record('SPEL', sub('NAME', 'rat shield spell'), sub('SPDT', struct.pack('<3i', 0, 5, 0)),
                      sub('ENAM', struct.pack('<hbbiiiii', 98, -1, -1, 0, 0, 10, 50, 50))))
    out.append(record('SPEL', sub('NAME', 'rat power'), sub('SPDT', struct.pack('<3i', 5, 0, 0)),
                      sub('ENAM', struct.pack('<hbbiiiii', 98, -1, -1, 0, 0, 10, 50, 50))))
    # UNDERWATER-BREATH-62 (v0.0.63-dev3): Water Breathing (0) has the NoMagnitude flag (0x8) and an ability with it
    # stores magnitude 0 (the Argonian's): it counts 1
    out.append(record('MGEF', sub('INDX', struct.pack('<i', 0)), sub('MEDT', struct.pack('<ifi', 1, 5.0, 0x8) + bytes(24))))
    out.append(record('SPEL', sub('NAME', 'rat gills'), sub('SPDT', struct.pack('<3i', 1, 0, 0)),
                      sub('ENAM', struct.pack('<hbbiiiii', 0, -1, -1, 0, 0, 0, 0, 0))))
    # v0.0.61 (PLAYER-CASTING-59): three starting spells (SPDT flags 2; one always succeeds, flag 4; one too dear for
    # any magicka) and two enchantments: a Cast When Strikes one on the sword, an autocalculated Cast When Used one
    out.append(record('SPEL', sub('NAME', 'start fire'), sub('SPDT', struct.pack('<3i', 0, 5, 2)),
                      sub('ENAM', struct.pack('<hbbiiiii', 14, -1, -1, 2, 0, 1, 2, 4))))
    out.append(record('SPEL', sub('NAME', 'start always'), sub('SPDT', struct.pack('<3i', 0, 50, 6)),
                      sub('ENAM', struct.pack('<hbbiiiii', 14, -1, -1, 1, 0, 1, 2, 4))))
    out.append(record('SPEL', sub('NAME', 'start pricey'), sub('SPDT', struct.pack('<3i', 0, 500, 2)),
                      sub('ENAM', struct.pack('<hbbiiiii', 14, -1, -1, 1, 0, 1, 2, 4))))
    out.append(record('ENCH', sub('NAME', 'strike_en'), sub('ENDT', struct.pack('<4i', 1, 4, 100, 0)),
                      sub('ENAM', struct.pack('<hbbiiiii', 14, -1, -1, 1, 0, 1, 3, 6))))
    out.append(record('ENCH', sub('NAME', 'auto_en'), sub('ENDT', struct.pack('<4i', 2, 0, 0, 1)),
                      sub('ENAM', struct.pack('<hbbiiiii', 14, -1, -1, 0, 0, 2, 2, 4))))
    wpdt = struct.pack('<fihhffh6Bi', 20.0, 100, 1, 500, 1.25, 1.5, 0, 2, 10, 3, 12, 4, 14, 0)
    out.append(record('WEAP', sub('NAME', 'test_sword'), sub('WPDT', wpdt), sub('ENAM', 'strike_en')))
    out.append(record('ARMO', sub('NAME', 'test_cuirass'), sub('AODT', struct.pack('<ifiiii', 1, 30.0, 50, 400, 0, 20))))
    out.append(record('MISC', sub('NAME', 'test_ring')))
    out.append(record('MISC', sub('NAME', 'Gold_001')))
    out.append(record('LEVI', sub('NAME', 'test_list'), sub('DATA', struct.pack('<i', 0)), sub('NNAM', b'\0'),
                      sub('INDX', struct.pack('<i', 1)), sub('INAM', 'test_ring'), sub('INTV', struct.pack('<H', 1))))
    npdt = struct.pack('<h8B27BB3HBBbBi', 5, *range(50, 58), *range(10, 37), 0, 50, 20, 100, 40, 1, 2, 0, 30)
    out.append(record('NPC_', sub('NAME', 'Fixed_NPC'), sub('RNAM', 'Test Race'), sub('CNAM', 'Test Class'),
                      sub('NPDT', npdt), sub('FLAG', struct.pack('<I', 1)), aidt(30, 90, 10, 5),
                      npco(2, 'test_sword'), npco(1, 'test_cuirass'), npco(5, 'gold_005'), npco(1, 'test_list'),
                      npcs('test spell'), npcs('auto spell')))
    out.append(record('NPC_', sub('NAME', 'auto_npc'), sub('RNAM', 'Test Race'), sub('CNAM', 'Test Class'),
                      sub('NPDT', struct.pack('<hBBb3si', 3, 60, 0, -1, b'\0' * 3, 7)), sub('FLAG', struct.pack('<I', 0x18))))
    out.append(record('NPC_', sub('NAME', 'player'), sub('RNAM', 'Test Race'), sub('CNAM', 'Test Class'),
                      sub('NPDT', npdt), sub('FLAG', struct.pack('<I', 0))))
    # a dialogue topic with result scripts (DIALOGUE-COMPLETE-58): each compiled as a _dlg_ script, found by DRSC
    out.append(record('DIAL', sub('NAME', 'test topic'), sub('DATA', b'\0')))
    out.append(record('INFO', sub('INAM', '1'), sub('ONAM', 'Fixed_NPC'), sub('NAME', 'Well?'),
                      sub('BNAM', RESULT_CHOICE)))
    out.append(record('INFO', sub('INAM', '2'), sub('NAME', 'Bye.'), sub('BNAM', 'Goodbye')))
    crea = struct.pack('<24i', 0, 4, *([20] * 8), 30, 0, 60, 10, 40, 5, 15, 1, 3, 2, 4, 0, 0, 0)
    out.append(record('CREA', sub('NAME', 'test_rat'), sub('NPDT', crea), sub('FLAG', struct.pack('<I', 0x48)),
                      aidt(0, 100, 0, 0), npcs('other spell'), npcs('rat immunity'), npcs('rat pox'),
                      npcs('rat shield spell'), npcs('rat power'), npcs('rat gills')))
    return b''.join(out)


def bound_bytes():
    """MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.72), added to master_bytes() by the one test that needs them: the data's own
    Bound Dagger id by its game setting (the other eleven settings missing, so Morrowind.esm's ids stand) and a humanoid
    creature (type 3) whose FLAG has "weapon and shield" (0x4), which has an inventory store as an NPC does."""
    wpdt = struct.pack('<fihhffh6Bi', 1.0, 0, 0, 500, 1.0, 1.0, 0, 1, 5, 1, 5, 1, 5, 0)
    crea = struct.pack('<24i', 3, 4, *([20] * 8), 30, 0, 60, 10, 40, 5, 15, 1, 3, 2, 4, 0, 0, 0)
    return b''.join((record('WEAP', sub('NAME', 'test_bound_dagger'), sub('WPDT', wpdt)),
                     record('GMST', sub('NAME', 'sMagicBoundDaggerID'), sub('STRV', 'test_bound_dagger')),
                     record('CREA', sub('NAME', 'warrior_rat'), sub('NPDT', crea), sub('FLAG', struct.pack('<I', 0x44)),
                            aidt(0, 100, 0, 0))))


def build(extra=b'', base=True):
    tmp = Path(tempfile.mkdtemp(prefix='aw-actors-'))
    try:
        (tmp / 'Morrowind.esm').write_bytes((master_bytes() if base else b'') + extra)
        data = GameData().load(tmp)
        prog, compiled = compile_program(data, handwritten=())
        raw, sizes = awms.write(prog, compiled, bindings(prog, compiled))
        return prog, raw, sizes
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class ActorTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prog, cls.raw, cls.sizes = build()
        cls.f = awms.read(cls.raw)
        cls.names = awms.strings(cls.f)
        cls.t = cls.prog.actors

    def row(self, ident):
        return read_actor(self.f['ACTB'], self.t.actor(ident))

    def test_rows_sorted_and_counted(self):
        ids = [self.names[read_actor(self.f['ACTB'], i)['id']].casefold() for i in range(self.f['ACTB_rows'])]
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(ids, ['auto_npc', 'fixed_npc', 'player', 'test_rat'])
        self.assertEqual(self.t.report['autocalc'], 1)
        self.assertEqual(self.sizes['ACTB'], 98 * 4)   # v0.0.76: + u16 Hello (ACTOR-HELLO-CLAMPED-61); 96 before
        self.assertLess(self.sizes['resident'], self.f['BIND_rows'] * 24 + self.sizes['resident'] + 1)

    def test_fixed_npc_keeps_its_record(self):
        r = self.row('fixed_npc')
        self.assertEqual((r['level'], r['attributes'], r['skills'][:3]), (5, list(range(50, 58)), [10, 11, 12]))
        self.assertEqual((r['health'], r['magicka'], r['fatigue']), (50, 20, 100))
        self.assertEqual((r['hello'], r['fight'], r['flee'], r['alarm']), (30, 90, 10, 5))
        self.assertEqual((r['disposition'], r['reputation'], r['rank'], r['gold']), (40, 1, 2, 30))
        self.assertEqual(r['flags'] & ACTOR_FEMALE, ACTOR_FEMALE)
        self.assertEqual(self.names[r['race']], 'Test Race')

    def test_inventory_shared_items_levelled_and_gold(self):
        r = self.row('fixed_npc')
        inv = self.t.inventory[r['inv_first']:r['inv_first'] + r['inv_count']]
        named = {self.names[self.t.items[i]['id']]: (c, fl) for i, c, fl in inv}
        # its fight sheet's pieces (INV_SHEET) and its start set by the original's autoEquip (INV_EQUIPPED, v0.0.74):
        # here the same two; each start entry's last byte its slot + 1 (the right hand 16, the cuirass 1)
        self.assertEqual(named['test_sword'], (2, INV_SHEET | INV_EQUIPPED))
        self.assertEqual(named['test_cuirass'], (1, INV_SHEET | INV_EQUIPPED))
        self.assertEqual(named['test_ring'], (1, INV_LEVELLED))      # the levelled list's pick
        self.assertEqual([self.f['AINV'][6 * (r['inv_first'] + k) + 5] for k in range(r['inv_count'])], [17, 2, 0, 0])
        self.assertFalse(r['apart'])
        self.assertEqual(self.t.items[0]['flags'], 0x40)              # the gold row: the table marks the sheet apart
        self.assertEqual(named['Gold_001'][0], 5)                     # gold_005 is the gold item
        self.assertEqual(self.t.items[0]['id'], self.prog.string('Gold_001'))
        self.assertEqual(inv[r['weapon']][0], self.t.item_index['test_sword'])
        sword = self.t.items[self.t.item_index['test_sword']]
        self.assertEqual((sword['type'], sword['health'], sword['damage']), (1, 500, bytes([2, 10, 3, 12, 4, 14])))
        spells = [self.names[self.t.spells[s]['id']] for s in self.t.spell_list[r['spell_first']:r['spell_first'] + r['spell_count']]]
        self.assertEqual(spells, ['test spell', 'auto spell', 'race power'])   # the race's powers join (OpenMW)
        # ASPC: the names and the game's price cost (fixed SPDT 5; autocalculated 0.5 x 30 x 0.5 x 5 x 0.5 x 1.5 = 28.1)
        info = {self.names[s['id']]: (self.names[s['name']] if s['name'] != 0xFFFF else None, s['cost'])
                for s in self.t.spells}
        self.assertEqual(info['test spell'], ('Spell of Testing', 5))
        self.assertEqual(info['auto spell'], ('Auto Spell', 28))
        self.assertEqual(len(self.f['ASPC']), 4 * len(self.t.spells))

    def test_autocalculated_npc_by_the_original_rule(self):
        import prepare_combat
        r = self.row('auto_npc')
        self.assertEqual(r['flags'] & ACTOR_AUTOCALC, ACTOR_AUTOCALC)
        attributes, skills, health = prepare_combat.autocalc(self.t.records, self.t.records['NPC_']['auto_npc'], 3)
        self.assertEqual((r['attributes'], r['skills'], r['health']), (attributes, skills, int(health)))
        self.assertEqual(r['fatigue'], attributes[0] + attributes[2] + attributes[3] + attributes[5])
        self.assertEqual(r['magicka'], int(attributes[1] * 2.0))
        self.assertEqual((r['disposition'], r['gold']), (60, 7))

    def test_creature_skills_by_specialization(self):
        r = self.row('test_rat')
        self.assertEqual(r['kind'], 1)
        self.assertEqual(r['skills'], [(40, 5, 15)[i % 3] for i in range(27)])   # combat, magic, stealth
        self.assertEqual(r['attack'], [1, 3, 2, 4, 0, 0])
        self.assertEqual((r['health'], r['fatigue'], r['fight']), (30, 60, 100))
        self.assertTrue(r['flags'] & ACTOR_WALKS)

    def test_bound_items_have_rows_and_creatures_say_whether_they_hold(self):
        # MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.72; OpenMW 0.53 spelleffects.cpp addBoundItem 184-217 for any actor with
        # an inventory store, creature.cpp hasInventoryStore: the weapon and shield flag): the twelve bound items have
        # their AITM rows, in the engine's order, by their game settings or else Morrowind.esm's ids, so the engine finds
        # them by id (AIDX) for any caster; no actor's own list names one; a creature's row says whether it holds items
        # (bit 7 of its type byte, which the reader masks off the type). Before, none of this was in the table.
        from mwscript import actors as AC
        prog, raw, _ = build(bound_bytes())
        f, t = awms.read(raw), prog.actors
        names = awms.strings(f)
        bound = t.report['bound_items']
        self.assertEqual(len(bound), 12)
        self.assertEqual(bound[0], t.item_index['test_bound_dagger'])
        self.assertEqual(t.items[bound[0]]['kind'], AC.ITEM_WEAPON)
        self.assertEqual([names[t.items[r]['id']] for r in bound[1:]],
                         ['Bound_Longsword', 'Bound_Mace', 'Bound_Battle_Axe', 'Bound_Spear', 'Bound_Longbow',
                          'Bound_Cuirass', 'Bound_Helm', 'Bound_Boots', 'Bound_Shield', 'Bound_Gauntlet_Right',
                          'Bound_Gauntlet_Left'])
        self.assertEqual(t.report['bound_items_carried'], 0)
        self.assertEqual(len(set(bound)), 12)
        self.assertTrue(all(r < f['AITM_rows'] for r in bound))
        rat, warrior = (read_actor(f['ACTB'], t.actor(i)) for i in ('test_rat', 'warrior_rat'))
        self.assertEqual((rat['type'], rat['holds'], warrior['type'], warrior['holds']), (0, False, 3, True))
        self.assertEqual((f['ACTB'][ACTB_BYTES * t.actor('warrior_rat') + 81],
                          f['ACTB'][ACTB_BYTES * t.actor('test_rat') + 81]), (0x83, 0))
        # the base data set (no settings) gets Morrowind.esm's twelve ids
        self.assertEqual(self.names[self.t.items[self.t.report['bound_items'][0]]['id']], 'Bound_Dagger')

    def test_every_magic_effect_has_the_games_name(self):
        # the n-th sEffect setting names effect n (no hand list); an effect of the data without one stops the build
        from mwscript import actors as AC
        names = AC.effect_names(self.prog.actors.records)
        self.assertEqual((names[0], names[13], names[14], names[15]), ('Test Effect 0', 'Test Effect 13', 'Fire Damage', ''))
        mgef = dict(self.prog.actors.records['MGEF'])
        mgef[15] = []
        records = dict(self.prog.actors.records, MGEF=mgef)
        self.assertEqual([i for i in range(AC.MAGIC_EFFECTS) if i in records['MGEF'] and not AC.effect_names(records)[i]], [15])

    def test_dialogue_results_compiled_and_keyed(self):
        # each result text a _dlg_ script (Choice and Goodbye carried by the host), DRSC sorted by (hash, length)
        from mwscript.codegen import fnv1a, SCRIPT_DIALOGUE
        rows = [struct.unpack_from('>IHHHH', self.f['DRSC'], 12 * i) for i in range(self.f['DRSC_rows'])]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows, sorted(rows))
        for text in (RESULT_CHOICE, 'Goodbye'):
            raw = text.encode('cp1252')
            match = [r for r in rows if r[0] == fnv1a(raw) and r[1] == len(raw)]
            self.assertEqual(len(match), 1, text)
            self.assertEqual(match[0][2], 0xFFFF)       # the speakers have no script: no locals
            self.assertEqual(match[0][4], 0)            # compiled
        flags = [s['flags'] for s in awms.scripts(self.f)]
        self.assertEqual(sum(1 for x in flags if x & SCRIPT_DIALOGUE), 2)

    def test_enchantments_and_starting_spells(self):
        # PLAYER-CASTING-59: AENC sorted by folded id; the record's cost and charge as authored, the autocalculated
        # one by the game enchantment rule: 0.5 x (2 + 4) x 0.1 x 5 x 2 s = 3.0 x fEffectCostMult 0.5 = 1.5, its charge
        # round(1.5) = 2 x iMagicItemChargeUse 5 = 10; AITM's sword names its row; ASPT carries the SPDT flags; APCS
        # the settings (the masters' defaults here) and the starting spells in record order
        rows = [struct.unpack_from('>HBBffHBB', self.f['AENC'], 16 * i) for i in range(self.f['AENC_rows'])]
        self.assertEqual([self.names[r[0]] for r in rows], ['auto_en', 'strike_en'])
        self.assertEqual([r[1:5] + (r[6],) for r in rows], [(2, 1, 1.5, 10.0, 1), (1, 0, 4.0, 100.0, 1)])
        aeff = struct.unpack_from('>hbbBBHHHH', self.f['AEFF'], 14 * rows[1][5])
        self.assertEqual(aeff, (14, -1, -1, 1, 0, 0, 1, 3, 6))
        sword = self.t.item_index['test_sword']
        self.assertEqual(struct.unpack_from('>H', self.f['AITM'], 32 * sword + 28)[0], 1)
        self.assertEqual(struct.unpack_from('>H', self.f['AITM'], 32 * self.t.item_index['test_ring'] + 28)[0], 0xFFFF)
        self.assertEqual(len(self.f['AITM']), 32 * self.f['AITM_rows'])
        flags = {self.names[self.t.spells[i]['id']]: self.f['ASPT'][4 * i + 3] for i in range(len(self.t.spells))}
        self.assertEqual((flags['start fire'], flags['start always'], flags['auto spell'], flags['test spell']), (2, 6, 1, 0))
        head = struct.unpack_from('>ffHHf', self.f['APCS'])
        self.assertEqual(head, (1.0, 50.0, 100, 70, 0.5))
        start = [struct.unpack_from('>H', self.f['APCS'], 16 + 2 * i)[0] for i in range(self.f['APCS_rows'])]
        self.assertEqual([self.names[self.t.spells[i]['id']] for i in start], ['start fire', 'start always', 'start pricey'])

    def test_file_reads_back(self):
        f = awms.read(self.raw)
        for tag in ('OACT', 'ACTB', 'AINV', 'AITM', 'ASPT', 'ASPL', 'ASPC', 'AENC', 'APCS'):
            self.assertIn(tag, f)
        self.assertLess(f['resident'], [16 + 16 * i for i in range(1)][0] + len(self.raw))


HARNESS = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_actorstate.h"
static unsigned char *file;static long size;
static int rd(void *c,uint32_t off,void *out,uint32_t n){(void)c;if(off+n>(uint32_t)size)return 1;memcpy(out,file+off,n);return 0;}
#define P(...) printf(__VA_ARGS__)
static void *no_alloc(unsigned long bytes){return NULL;}    /* SAVE-EXPORT-FAILURE-ACCEPTED-65: memory refused */
static void *host_alloc(unsigned long bytes){return malloc(bytes);}
int main(int argc,char **argv){
    FILE *f=fopen(argv[1],"rb");aw_actorstate_io_t io={rd,NULL};aw_actor_t *a,*r;int row,i;unsigned char save[8192];int n;
    int sword=atoi(argv[2]),ring=atoi(argv[3]),spell=atoi(argv[4]),other=atoi(argv[5]),auto_spell=atoi(argv[6]);
    fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);file=malloc(size);if(fread(file,1,size,f)!=(size_t)size)return 2;fclose(f);
    n=AW_ActorStateOpen(file,(uint32_t)size,&io);P("open %d count %d\n",n,AW_ActorCount());
    P("find %d %d %d %d\n",AW_ActorFind("FIXED_npc"),AW_ActorFind("test_rat"),AW_ActorFind("nobody"),AW_ActorFind("auto_npc"));
    row=AW_ActorFind("fixed_npc");a=AW_ActorGet(1234,row,1);
    P("get %.0f %.0f %.0f %.0f lvl %.0f fight %.0f\n",AW_ActorStat(a,AWA_ATTRIBUTE),AW_ActorStat(a,AWA_SKILL+2),
      AW_ActorStat(a,AWA_HEALTH),AW_ActorStat(a,AWA_FATIGUE),AW_ActorStat(a,AWA_LEVEL),AW_ActorStat(a,AWA_FIGHT));
    P("same %d\n",AW_ActorGet(1234,row,0)==a);
    /* modStat: base 50 +60 -> capped at 100 (not fortified); then -120 -> 0 */
    AW_ActorModStat(a,AWA_ATTRIBUTE,60);P("mod %.0f\n",AW_ActorStat(a,AWA_ATTRIBUTE));
    AW_ActorModStat(a,AWA_ATTRIBUTE,-120);P("mod %.0f\n",AW_ActorStat(a,AWA_ATTRIBUTE));
    AW_ActorSetStat(a,AWA_ATTRIBUTE+1,150);P("set %.0f\n",AW_ActorStat(a,AWA_ATTRIBUTE+1));
    /* dynamics */
    AW_ActorModCurrent(a,AWA_HEALTH,-20);P("health %.0f ratio %.2f\n",AW_ActorStat(a,AWA_HEALTH),AW_ActorRatio(a,AWA_HEALTH));
    AW_ActorModCurrent(a,AWA_HEALTH,100);P("health %.0f\n",AW_ActorStat(a,AWA_HEALTH));
    AW_ActorModStat(a,AWA_HEALTH,10);P("health %.0f\n",AW_ActorStat(a,AWA_HEALTH));
    AW_ActorSetStat(a,AWA_MAGICKA,5);P("magicka %.0f\n",AW_ActorStat(a,AWA_MAGICKA));
    AW_ActorModCurrent(a,AWA_FATIGUE,-150);P("fatigue %.0f\n",AW_ActorStat(a,AWA_FATIGUE));
    AW_ActorModCurrent(a,AWA_MAGICKA,-50);P("magicka %.0f\n",AW_ActorStat(a,AWA_MAGICKA));
    AW_ActorSetStat(a,AWA_FIGHT,100);AW_ActorModStat(a,AWA_HELLO,-5);P("ai %.0f %.0f\n",AW_ActorStat(a,AWA_FIGHT),AW_ActorStat(a,AWA_HELLO));
    /* inventory */
    P("items %d %d %d\n",AW_ActorItemCount(a,sword),AW_ActorItemCount(a,ring),AW_ActorItemCount(a,0));
    AW_ActorAddItem(a,ring,3);P("ring %d\n",AW_ActorItemCount(a,ring));
    n=AW_ActorRemoveItem(a,sword,5);P("removed %d sword %d equipped %d\n",n,AW_ActorItemCount(a,sword),AW_ActorEquipped(a,0));
    AW_ActorAddItem(a,ring,-65535);P("ring %d\n",AW_ActorItemCount(a,ring));
    AW_ActorAddItem(a,ring,0);P("ring %d\n",AW_ActorItemCount(a,ring));
    /* spells */
    P("spells %d %d\n",AW_ActorHasSpell(a,spell),AW_ActorHasSpell(a,other));
    AW_ActorRemoveSpell(a,spell);AW_ActorAddSpell(a,other);P("spells %d %d n %d\n",AW_ActorHasSpell(a,spell),AW_ActorHasSpell(a,other),a->nspells);
    AW_ActorAddSpell(a,spell);P("spells %d n %d\n",AW_ActorHasSpell(a,spell),a->nspells);
    /* death */
    r=AW_ActorGet(77,AW_ActorFind("test_rat"),1);
    P("skill %.0f\n",AW_ActorStat(r,AWA_SKILL+1));
    AW_ActorSetStat(r,AWA_SKILL+1,99);P("skill %.0f\n",AW_ActorStat(r,AWA_SKILL+1));
    AW_ActorModCurrent(r,AWA_HEALTH,-100);
    {int first=AW_ActorOnDeath(r),second=AW_ActorOnDeath(r);
     P("dead %.0f ondeath %d %d count %d\n",AW_ActorStat(r,AWA_DEAD),first,second,AW_ActorDeadCount(AW_ActorFind("test_rat")));}
    /* save and load */
    n=AW_ActorStateExport(save,sizeof(save));P("export %d\n",n);
    P("import %d\n",AW_ActorStateImport(save,n));
    a=AW_ActorGet(1234,row,0);
    P("after %.0f %.0f ring %d spells %d %d count %d\n",AW_ActorStat(a,AWA_ATTRIBUTE+1),AW_ActorStat(a,AWA_HEALTH),
      AW_ActorItemCount(a,ring),AW_ActorHasSpell(a,spell),AW_ActorHasSpell(a,other),AW_ActorDeadCount(AW_ActorFind("test_rat")));
    P("small %d\n",AW_ActorStateExport(save+4096,20));
    save[4]=9;P("bad %d\n",AW_ActorStateImport(save,n));
    {char name[48];int type,cost,held[8],k,m;aw_actor_t *x=AW_ActorGet(4321,row,1);
     k=AW_ActorSpellInfo(spell,&type,name,sizeof(name),&cost);P("aspc %d %d %s %d\n",k,type,name,cost);
     m=AW_ActorSpells(x,held,8);P("held %d",m);for(k=0;k<m;k++)P(" %d",held[k]);P("\n");
     {int it[8],ct[8],eq[8];char id[40];m=AW_ActorItems(x,it,ct,eq,8);P("stock %d",m);
      for(k=0;k<m;k++){AW_ActorItemId(it[k],id,sizeof(id));P(" %s:%d",id,ct[k]);}P("\n");}}
    /* the pool: unchanged records give way, changed ones stay; when every record is changed the pool takes a new
     * block (ACTOR-STATE-POOL-LIMITS-54: it used to refuse the 129th) */
    AW_ActorStateImport(NULL,0);
    for(i=0;i<AW_ACTOR_POOL+10;i++)if(!AW_ActorGet(5000+i,row,1))break;
    P("pool %d evicted %lu\n",i,AW_ActorStateStats()->evicted);
    for(i=0;i<AW_ACTOR_POOL;i++){aw_actor_t *x=AW_ActorGet(9000+i,row,1);if(!x)break;AW_ActorSetStat(x,AWA_LEVEL,9);}
    P("changed %d full %d\n",i,AW_ActorGet(99999,row,1)==NULL);
    P("player %d resident %lu\n",AW_ActorPlayer()!=NULL && AW_ActorPlayer()->base==(uint16_t)AW_ActorFind("player"),AW_ActorStateResident());
    /* sold to a merchant that does not stock it: kept, carried through a save, bought back (BARTER-SOLD-ITEM-LOST-58) */
    {unsigned char blob[256];int k,m,count;uint32_t ref;char id[40];
     k=AW_SoldAdd(1234,"misc_vase",1);k+=AW_SoldAdd(1234,"MISC_Vase",1);k+=AW_SoldAdd(77,"misc_vase",1);
     m=AW_SoldExport(blob,sizeof(blob));AW_SoldReset();P("sold %d export %d after-reset %d",k,m,AW_SoldCount());
     k=AW_SoldImport(blob,m);P(" import %d count %d",k,AW_SoldCount());
     for(k=0;k<AW_SoldCount();k++){AW_SoldAt(k,&ref,id,sizeof(id),&count);P(" %u:%s:%d",(unsigned)ref,id,count);}
     {int b1=AW_SoldAdd(1234,"misc_vase",-1),b2=AW_SoldAdd(1234,"misc_vase",-1),b3=AW_SoldAdd(1234,"misc_vase",-1);
      P(" back %d %d %d left %d",b1,b2,b3,AW_SoldCount());}
     blob[5]=9;k=AW_SoldImport(blob,m);P(" bad %d %d\n",k,AW_SoldCount());AW_SoldReset();}
    /* the magic effects and a spell's effects (Spellmaking, Enchanting) */
    {aw_mgef_t me;aw_spell_effect_t se[4];int k=AW_ActorMagicEffect(14,&me),m=AW_ActorSpellEffects(auto_spell,se,4);
     P("mgef %d %u %.1f %d %s none %d effects %d",k,(unsigned)me.flags,me.base_cost,me.school,me.name,AW_ActorMagicEffect(3,&me),m);
     if(m>0)P(" %d %d %d %u %u %u %u",se[0].effect,se[0].skill,se[0].range,se[0].area,se[0].duration,se[0].magnitude_min,se[0].magnitude_max);
     P("\n");}
    /* the bound: past AW_SoldMax kinds the oldest is forgotten, never refused */
    {char id[40];int k,ok=1,count;uint32_t ref;
     for(k=0;k<=AW_SoldMax();k++){sprintf(id,"thing_%d",k);ok&=AW_SoldAdd(5,id,1);}
     AW_SoldAt(0,&ref,id,sizeof(id),&count);
     P("cap %d ok %d count %d first %s\n",AW_SoldMax(),ok,AW_SoldCount(),id);AW_SoldReset();}
    /* made spells and enchanted items: added, carried through a save, bounded at 64 each */
    {aw_made_spell_t s;aw_made_item_t m;unsigned char blob[32768];int k,len,full=0;
     memset(&s,0,sizeof(s));strcpy(s.name,"My Fire");s.effects=2;s.effect[0].effect=14;s.effect[0].range=2;
     s.effect[0].magnitude_min=5;s.effect[0].magnitude_max=10;s.effect[1].effect=1;s.effect[1].duration=30;
     memset(&m,0,sizeof(m));strcpy(m.base,"steel_longsword");strcpy(m.name,"Biter");m.charge=40;m.charge_max=40;
     m.cast_type=2;m.effects=1;m.effect[0].effect=14;m.effect[0].magnitude_max=7;
     k=AW_MadeSpellAdd(&s);k+=AW_MadeItemAdd(&m);len=AW_MadeExport(blob,sizeof(blob));AW_MadeReset();
     P("made %d export %d",k,len);k=AW_MadeImport(blob,len);
     P(" import %d spells %d items %d %s %d %u %s %s %.0f",k,AW_MadeSpellCount(),AW_MadeItemCount(),AW_MadeSpellAt(0)->name,
       AW_MadeSpellAt(0)->effects,(unsigned)AW_MadeSpellAt(0)->effect[1].duration,AW_MadeItemAt(0)->base,AW_MadeItemAt(0)->name,
       AW_MadeItemAt(0)->charge);
     for(k=0;k<70;k++)if(AW_MadeSpellAdd(&s)<0)full++;
     blob[4]=200;k=AW_MadeImport(blob,len);P(" full %d bad %d %d",full,k,AW_MadeSpellCount());AW_MadeReset();
     /* SAVE-MADE-RECORDS-64-CAP-66: 300 of each: the first blocks hold 255, the rest ride in AWM2/AWE2 and come back;
      * a cut AWM2 block leaves the first 255 */
     {static unsigned char big[65536];int more,k2,cut;
      for(k=0;k<300;k++){if(AW_MadeSpellAdd(&s)<0 || AW_MadeItemAdd(&m)<0)break;}
      len=AW_MadeExport(big,sizeof(big));more=AW_MadeExportMore(big+len,sizeof(big)-len);AW_MadeReset();
      k=AW_MadeImport(big,len);k2=AW_MadeImportMore(big+len,more);
      P(" many %d old %d more %d back %d %d spells %d items %d",k==len,len,more,k,k2,AW_MadeSpellCount(),AW_MadeItemCount());
      AW_MadeReset();k=AW_MadeImport(big,len);cut=AW_MadeImportMore(big+len,more-20);
      P(" cut %d spells %d items %d\n",cut,AW_MadeSpellCount(),AW_MadeItemCount());AW_MadeReset();}}
    /* filled soul gems: the soul from the creature record, through a save */
    {unsigned char blob[512];int k,len,creature;char gem[40];
     k=AW_GemAdd("misc_soulgem_petty",AW_ActorFind("test_rat"));len=AW_GemsExport(blob,sizeof(blob));AW_GemsReset();
     P("gem %d export %d",k,len);k=AW_GemsImport(blob,len);AW_GemAt(0,gem,sizeof(gem),&creature);
     P(" import %d %s soul %d",k,gem,AW_GemSoul(0));k=AW_GemRemove(0);P(" removed %d left %d",k,AW_GemCount());AW_GemsReset();
     /* SAVE-MADE-RECORDS-64-CAP-66: 300 gems: 255 in AWSG, the rest in AWG2, all back */
     {static unsigned char big[16384];int more,k2;
      for(k=0;k<300;k++)if(AW_GemAdd("misc_soulgem_petty",AW_ActorFind("test_rat"))<0)break;
      len=AW_GemsExport(big,sizeof(big));more=AW_GemsExportMore(big+len,sizeof(big)-len);AW_GemsReset();
      k=AW_GemsImport(big,len);k2=AW_GemsImportMore(big+len,more);
      P(" many %d %d %d gems %d\n",len,more,k==len && k2==more,AW_GemCount());AW_GemsReset();}}
    /* places revealed by ShowMap: once each (any case), through a save */
    {unsigned char blob[512];int k,len;
     k=AW_RevealedAdd("Tel Fyr");k+=AW_RevealedAdd("TEL FYR");k+=AW_RevealedAdd("Gnaar Mok");
     len=AW_RevealedExport(blob,sizeof(blob));AW_RevealedReset();
     P("revealed %d count",k);k=AW_RevealedImport(blob,len);P(" %d export %d import %d %s %s",AW_RevealedCount(),len,k,
       AW_RevealedAt(0),AW_RevealedAt(1));AW_RevealedReset();}
    /* SAVE-REVEALED-PLACES-128-CAP-66: 300 places (was 128 at most): AWMP holds the first 255, AWP2 the rest, all back;
     * a cut AWP2 block adds nothing and leaves the first 255 */
    {static unsigned char big[16384];int k,len,more,k2,n2;char name[32];
     for(n2=0;n2<300;n2++){sprintf(name,"Place %d",n2);if(!AW_RevealedAdd(name))break;}
     len=AW_RevealedExport(big,sizeof(big));more=AW_RevealedExportMore(big+len,(int)sizeof(big)-len);AW_RevealedReset();
     k=AW_RevealedImport(big,len);k2=AW_RevealedImportMore(big+len,more);
     P(" many %d %d %d %d places %d %s",n2,len,more,k==len && k2==more,AW_RevealedCount(),AW_RevealedAt(299));
     AW_RevealedReset();k=AW_RevealedImport(big,len);k2=AW_RevealedImportMore(big+len,more-1);
     P(" cut %d places %d\n",k2,AW_RevealedCount());AW_RevealedReset();}
    /* slice 6 (CELL-CHANGES-59, ACTOR-STATE-POOL-LIMITS-54): every record changed up to AW_ACTOR_POOL_MAX (the game:
     * 3,437 actor bases, 2,673 NPCs placed), half killed, half hurt, a third hostile, each with an item change; the
     * next one refused; the records as "AWAR" and the dead counts alone as AWAS1, read back after an emptied pool;
     * refusals add nothing */
    {static unsigned char big[2200000];int k,m,changed,live,rat=AW_ActorFind("test_rat");aw_actor_t *x;
     AW_ActorStateImport(NULL,0);
     for(i=0;i<AW_ACTOR_POOL_MAX;i++){x=AW_ActorGet(20000+(uint32_t)i,i%2?row:rat,1);if(!x)break;
         if(i%2)AW_ActorModCurrent(x,AWA_HEALTH,-7);else AW_ActorKill(x);
         if(!AW_ActorAddItem(x,ring,1))break;
         if(i%3==0)AW_ActorSetStat(x,AWA_FIGHT,100);}
     k=AW_ActorGet(99999,row,1)==NULL;live=AW_ActorStateLive(&changed);
     m=AW_ActorStateExportRecords(big,sizeof(big));n=AW_ActorStateExportCounts(save,sizeof(save));
     P("big %d full %d live %d changed %d records %d need %d counts %d",i,k,live,changed,m,AW_ActorStateExportRecords(NULL,0),n);
     k=AW_ActorStateImport(save,n);live=AW_ActorStateLive(&changed);P(" emptied %d live %d deadcount %d",k,live,AW_ActorDeadCount(rat));
     k=AW_ActorStateImportRecords(big,m);live=AW_ActorStateLive(&changed);
     x=AW_ActorGet(20001,row,0);
     P(" import %d live %d changed %d health %.0f",k,live,changed,x?AW_ActorStat(x,AWA_HEALTH):-1.0f);
     x=AW_ActorGet(20000,rat,0);
     P(" dead %.0f fight %.0f ring %d",x?AW_ActorStat(x,AWA_DEAD):-1.0f,x?AW_ActorStat(x,AWA_FIGHT):-1.0f,x?AW_ActorItemCount(x,ring):-1);
     x=AW_ActorGet(20000+AW_ACTOR_POOL_MAX-1,row,0);P(" last %d",x!=NULL);
     /* refusals: cut, a longer block, a wrong version, no records, a block that is not AWAR; nothing added */
     AW_ActorStateImport(save,n);
     k=AW_ActorStateImportRecords(big,m-1)+AW_ActorStateImportRecords(big,m+1);
     big[4]=3;k+=AW_ActorStateImportRecords(big,m);big[4]=1;
     memcpy(save+4096,"AWAR\1\0\0\0\0\0\0\0",12);k+=AW_ActorStateImportRecords(save+4096,12);
     k+=AW_ActorStateImportRecords(save,n);
     live=AW_ActorStateLive(&changed);P(" refused %d live %d",k,live);
     /* one bad record among good ones (an item past the table) refuses the whole block */
     big[12+186+182]=0xFF;big[12+186+183]=0xFF;k=AW_ActorStateImportRecords(big,m);live=AW_ActorStateLive(&changed);
     P(" badrecord %d live %d empty %d\n",k,live,AW_ActorStateImportRecords(NULL,0));}
    /* v0.0.61 (PLAYER-CASTING-59): an enchantment found by id (any case, again from the kept answers), its row, the
     * sword's link, the NPC's held weapon's enchantment, the spells' flags and the starting spells */
    {aw_enchant_t en;aw_item_t it;aw_start_settings_t set;int k,item,rows[8],m,
         e1=AW_ActorEnchantFind("STRIKE_EN"),e2=AW_ActorEnchantFind("strike_en"),e3=AW_ActorEnchantFind("no_such");
     k=AW_ActorEnchant(e1,&en);AW_ActorItem(sword,&it);
     P("ench %d %d %d %d type %d flags %d cost %.1f charge %.1f n %d %d %d %u %u item %d",AW_ActorEnchantCount(),e1,e2,
       e3==AW_ACTOR_NONE,en.type,en.flags,en.cost,en.charge,en.n,k,en.effect[0].range,en.effect[0].magnitude_min,
       en.effect[0].magnitude_max,it.enchant);
     k=AW_ActorWeaponEnchant(AW_ActorFind("fixed_npc"),&item);
     P(" npc %d %d",k,item==sword);
     P(" none %d",AW_ActorWeaponEnchant(AW_ActorFind("test_rat"),&item)==AW_ACTOR_NONE);
     P(" flags %d %d",AW_ActorSpellFlags(spell),AW_ActorSpellFlags(auto_spell));
     m=AW_ActorStartSpells(&set,rows,8);
     P(" start %d %.1f %.1f %d %d %.1f",m,set.magicka_mult,set.chance,set.max,set.skill_min,set.cost_mult);
     for(k=0;k<m;k++)P(" %d:%d",rows[k],AW_ActorSpellFlags(rows[k]));
     P("\n");}
    /* RESIST-NORMAL-WEAPONS-61 (v0.0.62): the always-active spells' magnitudes: the rat's ability 100 + its disease's
     * 5 = 105 resist, the disease's weakness 30 (the middle of 20-40), its castable spell and power not counted; the
     * immunity removed by a script leaves 5; the NPC with no such spell 0 */
    {aw_actor_t *x;int rat=AW_ActorFind("test_rat"),immunity=atoi(argv[7]);
     AW_ActorStateImport(NULL,0);x=AW_ActorGet(31337,rat,1);
     P("passive %.0f %.0f %.0f",AW_ActorPassiveMagnitude(x,98),AW_ActorPassiveMagnitude(x,36),AW_ActorPassiveMagnitude(x,14));
     AW_ActorRemoveSpell(x,immunity);
     P(" removed %.0f npc %.0f none %.0f",AW_ActorPassiveMagnitude(x,98),
       AW_ActorPassiveMagnitude(AW_ActorGet(31338,row,1),98),AW_ActorPassiveMagnitude(NULL,98));
     /* UNDERWATER-BREATH-62: the NoMagnitude ability (stored magnitude 0) counts 1 */
     P(" water breathing %.0f",AW_ActorPassiveMagnitude(x,0));
     /* AMBIENT-SOUND-READ-IN-FRAME-68: every always-acting effect in one read of the list, the same numbers as the
      * single questions for all 143 effects; the kept lists: seven fighters asked seven effects each, five blows:
      * the table is read in the first round only; a changed list is read again; a list with more kinds than kept
      * still answers right (asked one by one) */
     {aw_actor_t *r2=AW_ActorGet(31339,rat,1),*fg[7];aw_passive_sum_t sums[8];int more=9,k,nsum,same=1,e,j;
      unsigned long r0,r1=0,r3,c0[3],c1[3];static const int fx[7]={98,36,14,0,45,3,39};float k98,k14,gone,small;
      nsum=AW_ActorPassiveSums(r2,sums,8,&more);
      for(e=0;e<143;e++){float want=AW_ActorPassiveMagnitude(r2,e),got=0;
          for(k=0;k<nsum;k++)if(sums[k].effect==e)got=sums[k].value;
          if(want!=got)same=0;}
      for(j=0;j<7;j++)fg[j]=AW_ActorGet(40000+j,j&1?rat:row,1);
      AW_ActorPassiveCounts(c0);r0=AW_ActorStateStats()->reads;
      for(k=0;k<5;k++){
          for(j=0;j<7;j++)for(e=0;e<7;e++)if(AW_ActorPassiveKept(fg[j],40000+j,fx[e],1)!=AW_ActorPassiveMagnitude(fg[j],fx[e]))same=0;
          if(!k){r1=AW_ActorStateStats()->reads;
                 for(j=0;j<7;j++)for(e=0;e<7;e++)(void)AW_ActorPassiveKept(fg[j],40000+j,fx[e],1);
                 r1=AW_ActorStateStats()->reads-r1;}
      }
      AW_ActorPassiveCounts(c1);(void)r0;
      r3=AW_ActorStateStats()->reads;
      for(j=0;j<7;j++)for(e=0;e<7;e++)(void)AW_ActorPassiveKept(fg[j],40000+j,fx[e],1);
      r3=AW_ActorStateStats()->reads-r3;
      k98=AW_ActorPassiveKept(r2,31339,98,1);k14=AW_ActorPassiveKept(r2,31339,14,1);
      AW_ActorRemoveSpell(r2,immunity);gone=AW_ActorPassiveKept(r2,31339,98,1);
      nsum=AW_ActorPassiveSums(fg[1],sums,1,&more);small=more?1:0;
      P(" | sums same %d lists read %lu table reads of a kept blow %lu and %lu kept %.0f %.0f list changed %.0f small %d more %.0f"
        " generation %.0f\n",same,c1[0]-c0[0],r1,r3,k98,k14,gone,nsum,small,AW_ActorPassiveKept(fg[1],40001,98,2));}}
    /* UNDERWATER-BREATH-62 (v0.0.63-dev5 release check): an ability added to the player's record (the race's) is gone
     * after a load, since the player's record is not in the actor block; the pool's epoch moves so the host adds it
     * again */
    {aw_actor_t *p;unsigned long e0;int imm=atoi(argv[7]);
     AW_ActorStateImport(NULL,0);p=AW_ActorPlayer();AW_ActorAddSpell(p,imm);e0=AW_ActorStateEpoch();
     P("player ability %d",AW_ActorHasSpell(p,imm));
     n=AW_ActorStateExport(save,sizeof(save));AW_ActorStateImport(save,n>0?n:0);p=AW_ActorPlayer();
     P(" after load %d epoch moved %d\n",AW_ActorHasSpell(p,imm),AW_ActorStateEpoch()!=e0);}
    /* SAVE-EXPORT-FAILURE-ACCEPTED-65: the save's copy of the changed records: none changed (good, nothing), a killed
     * actor with the allocation refused, with too small a limit (both refuse the save, nothing handed out), then kept */
    {unsigned char *b=(unsigned char *)1;int bytes=-1,k0,k1,k2,k3;
     AW_ActorStateImport(NULL,0);
     k0=AW_ActorStateRecordsCopy(host_alloc,1000000,&b,&bytes);P("recordscopy empty %d %d %d",k0,b==NULL,bytes);
     AW_ActorKill(AW_ActorGet(4242,AW_ActorFind("test_rat"),1));
     k1=AW_ActorStateRecordsCopy(no_alloc,1000000,&b,&bytes);P(" noalloc %d %d %d",k1,b==NULL,bytes);
     k2=AW_ActorStateRecordsCopy(host_alloc,8,&b,&bytes);P(" small %d %d",k2,b==NULL);
     k3=AW_ActorStateRecordsCopy(host_alloc,1000000,&b,&bytes);
     P(" kept %d %d %d\n",k3,bytes==AW_ActorStateExportRecords(NULL,0),b && !memcmp(b,"AWAR",4));free(b);}
    /* MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68: the fight orders. An order against the player alone leaves the block at
     * version 1 (the bytes a save always had); one against another actor makes it version 2 (4 bytes a record more);
     * the walk by cursor; a death ends the order; both versions read back with their targets (a version 1 order is the
     * player's); a cut or longer block, an unknown version and version 2 bytes named version 1 add nothing; the end of
     * every order */
    {static unsigned char v1[4096],v2[4096];int n1,n2,k,cur=0,c1,c2,ch;uint32_t refs[4],tg[4];aw_actor_t *x,*y,*z;
     int rat=AW_ActorFind("test_rat");
     AW_ActorStateImport(NULL,0);
     x=AW_ActorGet(501,row,1);y=AW_ActorGet(502,rat,1);z=AW_ActorGet(503,rat,1);
     AW_ActorOrder(x,AW_ACTOR_PLAYER_REF);
     P("orders count %d changed %d",AW_ActorOrderCount(),(x->flags&AWL_CHANGED)!=0);
     n1=AW_ActorStateExportRecords(v1,sizeof(v1));P(" v1 %d bytes %d",v1[4],n1);
     AW_ActorOrder(y,501);AW_ActorOrder(z,502);
     n2=AW_ActorStateExportRecords(v2,sizeof(v2));P(" v2 %d bytes %d need %d",v2[4],n2,AW_ActorStateExportRecords(NULL,0));
     c1=AW_ActorOrders(&cur,refs,tg,2);
     P(" walk %d %u>%u %u>%u",c1,(unsigned)refs[0],tg[0]==AW_ACTOR_PLAYER_REF?0u:(unsigned)tg[0],(unsigned)refs[1],(unsigned)tg[1]);
     c2=AW_ActorOrders(&cur,refs,tg,2);P(" then %d %u>%u cursor %d",c2,(unsigned)refs[0],(unsigned)tg[0],cur);
     AW_ActorKill(z);P(" killed %d %d",(z->flags&AWL_COMBAT)!=0,AW_ActorOrderCount());
     AW_ActorStateImport(NULL,0);k=AW_ActorStateImportRecords(v2,n2);
     x=AW_ActorGet(501,row,0);y=AW_ActorGet(502,rat,0);z=AW_ActorGet(503,rat,0);
     P(" back2 %d %d %u %u",k,x && x->fight_ref==AW_ACTOR_PLAYER_REF,y?(unsigned)y->fight_ref:0u,z?(unsigned)z->fight_ref:0u);
     AW_ActorStateImport(NULL,0);k=AW_ActorStateImportRecords(v1,n1);x=AW_ActorGet(501,row,0);
     P(" back1 %d %d %d",k,x && (x->flags&AWL_COMBAT),x && x->fight_ref==AW_ACTOR_PLAYER_REF);
     AW_ActorStateImport(NULL,0);
     k=AW_ActorStateImportRecords(v2,n2-1)+AW_ActorStateImportRecords(v2,n2+1);
     v2[4]=3;k+=AW_ActorStateImportRecords(v2,n2);v2[4]=1;k+=AW_ActorStateImportRecords(v2,n2);v2[4]=2;
     P(" refused %d live %d",k,AW_ActorStateLive(&ch));
     k=AW_ActorStateImportRecords(v2,n2);c1=AW_ActorOrdersEnd();P(" again %d end %d %d\n",k,c1,AW_ActorOrderCount());}
    /* DIALOGUE-COMPANION-SHARE-MISSING-68 (v0.0.70): the Companion Share window's view of a companion. A fresh record
     * of the fixed NPC: its sword (2) and cuirass, not its levelled list, and the 5 gold it carries beyond its record's
     * pool of 30 (OpenMW keeps the pool out of the inventory). Taking 9 gold gives 5 and leaves the pool; a ring no row
     * of its record names is kept for it (a vase, 2), a ring onto the row its levelled entry gave it, a sword onto its own
     * row, gold onto the gold row; taking back caps at what it holds, any case; the record and the kept list come back
     * through a save; nothing for a bad count. */
    {static unsigned char rec[65536],kept[1024];int m,k,t1,t2,t3,g1,g2,g3,g4,bad,nr,nk;aw_actor_t *x;aw_share_item_t s[16];
     AW_ActorStateImport(NULL,0);AW_SoldReset();x=AW_ActorGet(6000,row,1);
     m=AW_ActorShareItems(x,6000,s,16);P("share %d",m);for(k=0;k<m;k++)P(" %s:%d%s",s[k].id,s[k].count,s[k].row==AW_SHARE_KEPT?"k":"");
     t1=AW_ActorShareTake(x,6000,"Gold_001",9);P(" | took %d gold %d pool left %d",t1,AW_ActorShareCount(x,6000,"gold_001"),
       AW_ActorItemCount(x,0));
     g1=AW_ActorShareGive(x,6000,"misc_vase",2)+10*AW_ActorShareGive(x,6000,"test_ring",2);
     g2=AW_ActorShareGive(x,6000,"test_sword",1);g3=AW_ActorShareGive(x,6000,"gold_001",7);
     m=AW_ActorShareItems(x,6000,s,16);P(" | gave %d %d %d share %d",g1,g2,g3,m);
     for(k=0;k<m;k++)P(" %s:%d%s",s[k].id,s[k].count,s[k].row==AW_SHARE_KEPT?"k":"");
     P(" sword record %d ring record %d",AW_ActorItemCount(x,sword),AW_ActorItemCount(x,ring));
     t2=AW_ActorShareTake(x,6000,"MISC_VASE",1);t3=AW_ActorShareTake(x,6000,"test_sword",5);
     P(" | took %d %d vase %d sword %d none %d",t2,t3,AW_ActorShareCount(x,6000,"misc_vase"),AW_ActorShareCount(x,6000,"test_sword"),
       AW_ActorShareTake(x,6000,"test_sword",1));
     bad=AW_ActorShareGive(x,6000,"test_ring",0)+AW_ActorShareGive(x,6000,"test_ring",40000)+AW_ActorShareGive(x,6000,"",1)+
         AW_ActorShareTake(x,6000,"nothing",1);
     nr=AW_ActorStateExportRecords(rec,sizeof(rec));nk=AW_SoldExport(kept,sizeof(kept));
     AW_ActorStateImport(NULL,0);AW_SoldReset();
     g4=AW_ActorStateImportRecords(rec,nr)+(AW_SoldImport(kept,nk)==nk);x=AW_ActorGet(6000,row,0);
     m=x?AW_ActorShareItems(x,6000,s,16):-1;P(" | bad %d back %d share %d",bad,g4,m);
     for(k=0;k<m;k++)P(" %s:%d%s",s[k].id,s[k].count,s[k].row==AW_SHARE_KEPT?"k":"");
     P("\n");AW_SoldReset();}
    /* BODY-SEARCH-NOT-ACTOR-RECORD-70 (v0.0.71): a body's things are its record's; a save of v0.0.70 or before kept
     * its body's changes apart (taken, put in, its levelled entry rolled), and they move onto the record once. The fixed
     * NPC (sword 2, cuirass, the levelled ring, 5 gold beyond the pool of 30) was given a ring by a script; its old body
     * had the levelled entry rolled into a vase, the cuirass and 3 gold taken and a sword put in: after the merge the
     * record holds 3 swords, the script's ring only (its own pick gave way to the roll), 2 gold, the vase kept for it.
     * Without a roll its pick stays and a take of it holds; nothing for no record. */
    {aw_actor_t *x,*y;aw_share_item_t s[16],c[4];int m,k,made,made2,bad;
     AW_ActorStateImport(NULL,0);AW_SoldReset();
     x=AW_ActorGet(7000,row,1);AW_ActorAddItem(x,ring,1);
     strcpy(c[0].id,"misc_vase");c[0].count=1;strcpy(c[1].id,"test_cuirass");c[1].count=-1;
     strcpy(c[2].id,"gold_001");c[2].count=-3;strcpy(c[3].id,"test_sword");c[3].count=1;
     made=AW_ActorBodyMerge(x,7000,c,4,1);AW_ActorKill(x);
     m=AW_ActorShareItems(x,7000,s,16);P("bodymerge %d share %d",made,m);
     for(k=0;k<m;k++)P(" %s:%d%s",s[k].id,s[k].count,s[k].row==AW_SHARE_KEPT?"k":"");
     y=AW_ActorGet(7001,row,1);strcpy(c[0].id,"test_ring");c[0].count=-1;
     made2=AW_ActorBodyMerge(y,7001,c,1,0);
     bad=AW_ActorBodyMerge(NULL,7002,c,1,1)+AW_ActorBodyMerge(y,7001,NULL,0,0);
     P(" | unrolled %d ring %d sword %d changed %d bad %d\n",made2,AW_ActorItemCount(y,ring),AW_ActorItemCount(y,sword),
       (y->flags&AWL_CHANGED)!=0,bad);
     AW_SoldReset();}
    /* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.72): an NPC holds items; a creature only with the weapon and shield flag (bit 7
     * of its row's type byte, kept off its type): the rat without it, then the same row with the bit set in the file
     * (argv[8]: that byte's offset) */
    {aw_actor_base_t b0,b1,b2;int k0,k1,k2;long poke=atol(argv[8]);
     k0=AW_ActorBase(AW_ActorFind("fixed_npc"),&b0);k1=AW_ActorBase(AW_ActorFind("test_rat"),&b1);
     file[poke]|=128;k2=AW_ActorBase(AW_ActorFind("test_rat"),&b2);file[poke]&=127;
     P("holds %d %d %d | %d %d %d | type %d %d kind %d %d %d\n",k0,k1,k2,b0.holds,b1.holds,b2.holds,b1.type,b2.type,
       b0.kind,b1.kind,b2.kind);}
    /* ALCHEMY-NAME-AND-REPEAT-74: made potions keep the names the player typed through a save: two names for the same
     * effects are two records; a name of 31 characters (the most) with spaces and punctuation comes back whole */
    {aw_made_item_t m;unsigned char blob[4096];int k,p1,p2,p3,len;
     memset(&m,0,sizeof(m));strcpy(m.base,"p_test_s");m.charge=.75f;m.charge_max=29;m.cast_type=AW_MADE_POTION;m.effects=1;
     m.effect[0].effect=77;m.effect[0].skill=-1;m.effect[0].attribute=-1;m.effect[0].duration=29;
     m.effect[0].magnitude_min=m.effect[0].magnitude_max=10;
     strcpy(m.name,"Tonic");p1=AW_MadeItemAdd(&m);
     strcpy(m.name,"Morning Draught");p2=AW_MadeItemAdd(&m);
     strcpy(m.name,"Ald'ruhn Bitter Tea, Steeped 3x");p3=AW_MadeItemAdd(&m);
     len=AW_MadeExport(blob,sizeof(blob));AW_MadeReset();
     P("potions %d %d %d export %d after-reset %d",p1,p2,p3,len,AW_MadeItemCount());
     k=AW_MadeImport(blob,len);P(" import %d items %d",k,AW_MadeItemCount());
     for(k=0;k<AW_MadeItemCount();k++)P(" [%s|%s|%d|%d|%u]",AW_MadeItemAt(k)->name,AW_MadeItemAt(k)->base,
                                         AW_MadeItemAt(k)->cast_type,AW_MadeItemAt(k)->effects,
                                         (unsigned)AW_MadeItemAt(k)->effect[0].magnitude_max);
     P("\n");AW_MadeReset();}
    /* ACTOR-BASE-SPELL-ASK-READS-DISK-76: an ask about a spell outside the changed list reads the base list once; the
     * same base list asked again reads nothing; a changed list still wins; another actor's list misses (its own reads),
     * the player's keeps its own slot; the whole list as before */
    {aw_actor_t *x,*y,*z,*p;unsigned long r0,r1,r2,r3,r4,r5,r6,r7,r8;int h1,h2,h3,h4,h5,h6,h7,h8,rows[8],m,k;
     AW_ActorStateImport(NULL,0);
     x=AW_ActorGet(7001,row,1);z=AW_ActorGet(7003,row,1);   /* two records of the NPC's base */
     y=AW_ActorGet(7002,AW_ActorFind("test_rat"),1);p=AW_ActorPlayer();
     r0=AW_ActorStateStats()->reads;h1=AW_ActorHasSpell(x,spell);                        /* its row and list read */
     r1=AW_ActorStateStats()->reads;h2=AW_ActorHasSpell(x,spell);h3=AW_ActorHasSpell(x,other);
     h4=AW_ActorHasSpell(z,spell);                                                          /* the same base list */
     r2=AW_ActorStateStats()->reads;
     AW_ActorRemoveSpell(x,spell);AW_ActorAddSpell(x,other);h5=AW_ActorHasSpell(x,spell);h6=AW_ActorHasSpell(x,other);
     r3=AW_ActorStateStats()->reads;h7=AW_ActorHasSpell(y,spell);                        /* another base: read */
     r4=AW_ActorStateStats()->reads;(void)AW_ActorHasSpell(p,spell);                     /* the player's slot */
     r5=AW_ActorStateStats()->reads;(void)AW_ActorHasSpell(y,spell);h8=AW_ActorHasSpell(z,spell);   /* rat kept, NPC again */
     r6=AW_ActorStateStats()->reads;(void)AW_ActorHasSpell(p,spell);                     /* still in its own slot */
     r7=AW_ActorStateStats()->reads;m=AW_ActorBaseSpells(z,rows,8);r8=AW_ActorStateStats()->reads;
     P("basememo first %d reads %lu again %d %d same base %d reads %lu changed %d %d reads %lu other actor %d reads %lu "
       "back %d reads %lu player kept reads %lu list reads %lu",h1,r1-r0,h2,h3,h4,r2-r1,h5,h6,r3-r2,h7,r4-r3,h8,r6-r5,
       r7-r6,r8-r7);
     for(k=0;k<m;k++)P(" %d",rows[k]);
     P(" player first %lu\n",r5-r4);}
    AW_ActorStateClose();free(file);return 0;
}
'''


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prog, raw, _ = build()
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-actorstate-'))
        (cls.tmp / 'a.awm').write_bytes(raw)
        (cls.tmp / 'h.c').write_text(HARNESS, encoding='utf-8')
        src = ROOT / 'engine/aga/src'
        built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wno-unused-parameter', '-Wshadow',
                                '-fsanitize=undefined,address', '-fno-sanitize-recover=all', '-I' + str(src),
                                str(cls.tmp / 'h.c'), str(src / 'aw_actorstate.c'), '-o', str(cls.tmp / 'h')],
                               capture_output=True, text=True)
        assert built.returncode == 0, built.stdout + built.stderr
        t = cls.prog.actors
        args = [str(t.item_index['test_sword']), str(t.item_index['test_ring']), str(t.spell_index['test spell']),
                str(t.spell_index['other spell']), str(t.spell_index['auto spell']), str(t.spell_index['rat immunity']),
                # the rat's creature type byte in the file (the holds line sets its bit 7 there, then clears it)
                str(raw.index(awms.read(raw)['ACTB']) + ACTB_BYTES * t.actor('test_rat') + 81)]
        r = subprocess.run([str(cls.tmp / 'h'), str(cls.tmp / 'a.awm'), *args], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        cls.out = r.stdout.splitlines()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_save_copy_of_the_records_fails_loudly(self):
        # SAVE-EXPORT-FAILURE-ACCEPTED-65: nothing changed is a good copy of nothing; a refused allocation and a block
        # over the limit return 0 (the save is refused) and hand out nothing; then the AWAR block is kept whole
        line = next(l for l in self.out if l.startswith('recordscopy '))
        self.assertEqual(line, 'recordscopy empty 1 1 0 noalloc 0 1 0 small 0 1 kept 1 1 1')

    def test_fight_orders_and_the_record_block_versions(self):
        # MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68: an order marks its record changed (kept and saved). With orders against
        # the player only the block stays version 1, 12 + 182 bytes, as every save before; an order against another
        # actor makes it version 2, 12 + 3 x 186. The walk gives two, then the third and wraps; a death ends the order.
        # Version 2 reads back with each target, version 1 with the player as the target; a cut or longer block, an
        # unknown version and version 2 bytes named version 1 add nothing; all three orders end at once.
        line = next(l for l in self.out if l.startswith('orders '))
        self.assertEqual(line, 'orders count 1 changed 1 v1 1 bytes 194 v2 2 bytes 570 need 570 '
                               'walk 2 501>0 502>501 then 1 503>502 cursor 0 killed 0 2 '
                               'back2 1 1 501 502 back1 1 1 1 refused 0 live 0 again 1 end 3 0')

    def test_companion_share_view_of_the_record(self):
        # DIALOGUE-COMPANION-SHARE-MISSING-68 (v0.0.70; OpenMW 0.53 companionitemmodel.cpp over the actor's inventory,
        # npc.cpp 376 the gold pool apart): the companion's things are its record's (the store its scripts use) and the
        # ones kept for it that no row of its record names; gold beyond the record's pool only, the pool never taken;
        # a give onto its own row, gold onto the gold row, else kept; takes cap at what it holds; all of it through a
        # save. Before v0.0.70 there was no such view (these calls did not exist).
        # the fixture's levelled entry gives the NPC its ring (test_ring:1, an own row)
        line = next(l for l in self.out if l.startswith('share '))
        self.assertEqual(line, 'share 4 test_sword:2 test_cuirass:1 test_ring:1 gold_001:5 | took 5 gold 0 pool left 30 '
                               '| gave 22 1 7 share 5 test_sword:3 test_cuirass:1 test_ring:3 gold_001:7 misc_vase:2k '
                               'sword record 3 ring record 3 | took 1 3 vase 1 sword 0 none 0 '
                               '| bad 0 back 2 share 4 test_cuirass:1 test_ring:3 gold_001:7 misc_vase:1k')

    def test_an_old_saves_body_changes_move_onto_the_record(self):
        # BODY-SEARCH-NOT-ACTOR-RECORD-70 (v0.0.71; tests/test_body_search.py): a body's search reads and changes the
        # record (OpenMW 0.51 npc.cpp 846-855: a dead actor's container is its inventory store); what a save of v0.0.70
        # or before kept of a body apart is made on the record once: the levelled entry's roll in place of the record's
        # own pick, the takes and the puts, the record's own changes (the script's ring) kept. This call did not exist.
        line = next(l for l in self.out if l.startswith('bodymerge '))
        self.assertEqual(line, 'bodymerge 4 share 4 test_sword:3 test_ring:1 gold_001:2 misc_vase:1k '
                               '| unrolled 1 ring 0 sword 2 changed 1 bad 0')

    def test_who_holds_items(self):
        # MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.72; OpenMW 0.53 creature.cpp hasInventoryStore): the engine gives a bound
        # item only to an actor with an inventory store; the creature type stays the original's (0 creature, 3 humanoid)
        line = next(l for l in self.out if l.startswith('holds '))
        self.assertEqual(line, 'holds 1 1 1 | 1 0 1 | type 0 0 kind 0 1 1')

    def test_lookup_and_base(self):
        self.assertEqual(self.out[0], 'open 1 count 4')
        self.assertEqual(self.out[1], 'find 1 3 65535 0')
        self.assertEqual(self.out[2], 'get 50 12 50 100 lvl 5 fight 90')
        self.assertEqual(self.out[3], 'same 1')

    def test_stats_follow_openmw(self):
        self.assertEqual(self.out[4:7], ['mod 100', 'mod 0', 'set 150'])
        self.assertEqual(self.out[7:13], ['health 30 ratio 0.60', 'health 50', 'health 60', 'magicka 5',
                                          'fatigue -50', 'magicka 0'])
        self.assertEqual(self.out[13], 'ai 100 25')

    def test_inventory(self):
        self.assertEqual(self.out[14], 'items 2 1 35')                  # gold: the record's 30 and the 5 carried
        self.assertEqual(self.out[15], 'ring 4')
        self.assertEqual(self.out[16], 'removed 2 sword 0 equipped 0')
        self.assertEqual(self.out[17:19], ['ring 5', 'ring 5'])         # -65535 is 1 (unsigned 16 bits); 0 nothing

    def test_spells(self):
        self.assertEqual(self.out[19:22], ['spells 1 0', 'spells 0 1 n 2', 'spells 1 n 1'])

    def test_creature_and_death(self):
        self.assertEqual(self.out[22:24], ['skill 5', 'skill 5'])        # magic skill; creatures' skills not set
        self.assertEqual(self.out[24], 'dead 1 ondeath 1 0 count 1')

    def test_saved_games(self):
        self.assertTrue(int(self.out[25].split()[1]) > 0)
        self.assertEqual(self.out[26], 'import 1')
        self.assertEqual(self.out[27], 'after 150 60 ring 5 spells 1 1 count 1')
        self.assertEqual(self.out[28:30], ['small -1', 'bad 0'])

    def test_spell_info_and_held_spells(self):
        # ASPC read back natively: the name and cost; a fresh record of the NPC holds its base list (its two spells
        # and the race power)
        t = self.prog.actors
        self.assertEqual(self.out[30], 'aspc 1 0 Spell of Testing 5')
        want = [t.spell_index[k] for k in ('test spell', 'auto spell', 'race power')]
        self.assertEqual(self.out[31], 'held 3 ' + ' '.join(map(str, want)))

    def test_stock(self):
        # a merchant's stock for Barter: its things with counts, gold aside (a fresh record: the base list)
        self.assertEqual(self.out[32], 'stock 3 test_sword:2 test_cuirass:1 test_ring:1')

    def test_sold_things_survive_a_save_and_are_bought_back(self):
        # BARTER-SOLD-ITEM-LOST-58: sell twice (any case) to merchant 1234 and once to 77, save, reopen, buy back
        self.assertEqual(self.out[36], 'sold 3 export 38 after-reset 0 import 38 count 2 1234:misc_vase:2 77:misc_vase:1 '
                                       'back 1 1 0 left 1 bad -1 0')

    def test_magic_and_spell_effects(self):
        # AMGE 14 (school 2, base 5.0), an effect index the master lacks, and the autocalculated spell's one effect
        self.assertEqual(self.out[37], 'mgef 1 0 5.0 2 Fire Damage none 0 effects 1 14 -1 2 0 5 10 20')

    def test_sold_things_are_bounded(self):
        # 1025 kinds: all taken, the list stays at 1024, the oldest (thing_0) forgotten
        self.assertEqual(self.out[38], 'cap 1024 ok 1 count 1024 first thing_1')

    def test_made_things_survive_a_save_and_are_bounded(self):
        # 5 + 33 + 2 x 14 + 5 + 82 + 14 = 167 bytes; the lists grow (70 more spells all fit; SAVE-MADE-RECORDS-64-CAP-66,
        # was 64 at most); a bad count refused; 300 of each: the first blocks hold 255 (40,045 bytes), AWM2/AWE2 the rest
        # (7,077), all 300 back; a cut AWM2 block leaves the first 255
        self.assertEqual(self.out[39], 'made 0 export 167 import 167 spells 1 items 1 My Fire 2 30 steel_longsword Biter 40 '
                                       'full 0 bad -1 0 many 1 old 40045 more 7077 back 40045 7077 spells 300 items 300 '
                                       'cut -1 spells 255 items 255')

    def test_made_potions_keep_typed_names_through_a_save(self):
        # ALCHEMY-NAME-AND-REPEAT-74: a potion the player named (aw_alchemy.c potion_record: a made item of cast type 4)
        # keeps that name through a save (the AWEN block's 32-byte name): two names for the same effects are two
        # records, a 31-character name with spaces and punctuation whole; 5 + 5 + 3 x (82 + 14) = 298 bytes
        line = next(l for l in self.out if l.startswith('potions '))
        self.assertEqual(line, "potions 0 1 2 export 298 after-reset 0 import 298 items 3 [Tonic|p_test_s|4|1|10] "
                               "[Morning Draught|p_test_s|4|1|10] [Ald'ruhn Bitter Tea, Steeped 3x|p_test_s|4|1|10]")

    def test_soul_gems(self):
        # the rat's soul (its record's soul, 10) read through the creature row; 5 + 1 + 18 + 2 = 26 bytes
        # 300 gems: AWSG holds 255 (5,360 bytes), AWG2 the rest (951), all back (SAVE-MADE-RECORDS-64-CAP-66)
        self.assertEqual(self.out[40], 'gem 0 export 26 import 26 misc_soulgem_petty soul 10 removed 1 left 0 many 5360 951 1 gems 300')

    def test_revealed_places(self):
        # ShowMap's places: kept once (any case), 5 + 8 + 10 = 23 bytes saved; 300 places (SAVE-REVEALED-PLACES-128-CAP-66):
        # AWMP holds 255 (5 + 2,440 bytes), AWP2 the other 45 (6 + 450), all 300 back; a cut AWP2 leaves the first 255
        self.assertEqual(self.out[41], 'revealed 3 count 2 export 23 import 23 Tel Fyr Gnaar Mok '
                                       'many 300 2445 456 1 places 300 Place 299 cut -1 places 255')

    def test_pool(self):
        self.assertEqual(self.out[33], 'pool %d evicted 10' % (128 + 10))
        # ACTOR-STATE-POOL-LIMITS-54: 128 changed records and one more: a second block, not a refusal
        self.assertEqual(self.out[34], 'changed 128 full 0')
        self.assertTrue(self.out[35].startswith('player 1 resident '))
        self.assertLess(int(self.out[35].split()[3]), 2 * 128 * 300 + 4000)

    def test_enchantments_and_starting_spells_natively(self):
        # PLAYER-CASTING-59: two enchantments; strike_en is row 1 by any case (the second ask from the kept answers),
        # an unknown id none; type 1, cost 4, charge 100, its touch Fire Damage 3-6; the sword names it, so does the
        # NPC holding it, the rat holds no weapon; flags of a plain and an autocalculated spell; three starting spells
        t = self.prog.actors
        start = ' '.join('%d:%d' % (t.spell_index[k], f) for k, f in (('start fire', 2), ('start always', 6), ('start pricey', 2)))
        self.assertEqual(self.out[43], 'ench 2 1 1 1 type 1 flags 0 cost 4.0 charge 100.0 n 1 1 1 3 6 item 1 npc 1 1 none 1 '
                                       'flags 0 1 start 3 1.0 50.0 100 70 0.5 ' + start)

    def test_always_active_spells_magnitudes(self):
        # RESIST-NORMAL-WEAPONS-61 (v0.0.62, OpenMW 0.51 activespells.cpp): abilities, blights, diseases and curses of
        # the actor's list act always (the ability's 100 + the disease's 5; the disease's weakness 30, the middle of
        # 20-40); a castable spell and a power only when cast; a removed ability no longer counts; no record, nothing
        self.assertEqual(self.out[44].split(' | ')[0], 'passive 105 30 0 removed 5 npc 0 none 0 water breathing 1')

    def test_a_blow_asks_the_kept_ability_lists_not_the_disk(self):
        # AMBIENT-SOUND-READ-IN-FRAME-68: a blow asks about seven effects of each of its fighters; the host kept the
        # last 8 single answers, so every blow of a fight read the lists from disk again (50 to 220 ms a blow in the
        # v0.0.68-dev9 session). One read of an actor's list now answers every effect (the same numbers as the single
        # questions, for all 143 effects), kept for 24 actors: seven fighters' lists are read once (7), a blow's
        # questions after that read nothing from the table (0 and 0); the rat's 105 and 0 from its kept list; a list a
        # script changed is read again (5); a list with more kinds than are kept says so; another generation (a
        # loaded game) reads again and answers the same (105)
        self.assertEqual(self.out[44].split(' | ')[1],
                         'sums same 1 lists read 7 table reads of a kept blow 0 and 0 kept 105 0 list changed 5 '
                         'small 1 more 1 generation 105')

    def test_an_ask_about_the_same_base_list_reads_nothing_again(self):
        # ACTOR-BASE-SPELL-ASK-READS-DISK-76: every ask about a spell outside the actor's changed list read its table row
        # and base list again (two reads; the player's about nine times a script frame in a v0.0.76-dev2 conversation).
        # A short base list is kept: the first ask reads the two (2), asks about the same base list again read nothing
        # (another record of the same base too: 0; before the change 6); a changed list still answers first (the removed
        # spell 0, the added one 1) and reads nothing (before: 4); another actor's base misses and reads its own (2);
        # the NPC's list asked after the rat's reads again (one slot for the others: 2), while the player's stays in its
        # own slot (0; before: 2); the whole list as the table holds it, from memory (0 reads)
        t = self.prog.actors
        line = next(l for l in self.out if l.startswith('basememo '))
        want = ' '.join(str(t.spell_index[k]) for k in ('test spell', 'auto spell', 'race power'))
        self.assertEqual(line.split(' player first ')[0],
                         'basememo first 1 reads 2 again 1 0 same base 1 reads 0 changed 0 1 reads 0 other actor 0 '
                         'reads 2 back 1 reads 2 player kept reads 0 list reads 0 ' + want)

    def test_a_load_empties_the_player_record_and_moves_the_epoch(self):
        # UNDERWATER-BREATH-62 (v0.0.63-dev5): the race's ability added to the player is gone after a load; the
        # epoch tells the host to add the character's spells again
        self.assertEqual(self.out[45], 'player ability 1 after load 0 epoch moved 1')

    def test_pool_at_the_games_counts(self):
        # CELL-CHANGES-59 slice 6: 8,192 changed records (the game: 3,437 actor bases, 2,673 NPCs placed), each with an
        # item change: 12 + 8,192 x (182 + 4) bytes of AWAR; the dead counts alone 10 + 4; an emptied pool takes them
        # back whole; every refusal adds nothing; one bad record refuses the block
        self.assertEqual(self.out[42], 'big 8192 full 1 live 8192 changed 8192 records 1523724 need 1523724 counts 14 '
                                       'emptied 1 live 0 deadcount 4096 import 1 live 8192 changed 8192 health 43 '
                                       'dead 1 fight 100 ring 1 last 1 refused 0 live 0 badrecord 0 live 0 empty 1')


BOUND_IDS = ('Bound_Dagger', 'Bound_Longsword', 'Bound_Mace', 'Bound_Battle_Axe', 'Bound_Spear', 'Bound_Longbow',
             'Bound_Cuirass', 'Bound_Helm', 'Bound_Boots', 'Bound_Shield', 'Bound_Gauntlet_Right', 'Bound_Gauntlet_Left')
KIT_IDS = ('kit_sword', 'kit_cuirass', 'kit_helm', 'kit_boots', 'kit_shield', 'kit_gauntlet_left', 'kit_gauntlet_right')


def bound_kit_bytes():
    """MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74), added to master_bytes() by BoundWearTests: a character with a full kit
    (a long sword, a cuirass, a helm, boots, a shield and both gauntlets) that knows a spell with Bound Dagger and Bound
    Shield and a power with Bound Longsword, a character with nothing, and the twelve bound items under Morrowind.esm's
    ids (no game setting names others), weighing nothing as the game's do."""
    def weap(ident, typ, weight, damage, flags=0):
        return record('WEAP', sub('NAME', ident),
                      sub('WPDT', struct.pack('<fihhffh6Bi', weight, 10, typ, 500, 1.0, 1.0, 0, *damage, flags)))

    def armo(ident, typ, weight, rating):
        return record('ARMO', sub('NAME', ident), sub('AODT', struct.pack('<ifiiii', typ, weight, 10, 400, 0, rating)))

    def enam(effect):
        return sub('ENAM', struct.pack('<hbbiiiii', effect, -1, -1, 0, 0, 30, 1, 1))

    out = [weap('Bound_Dagger', 0, 0.0, (9, 20, 9, 20, 10, 20), 1), weap('Bound_Longsword', 1, 0.0, (2, 32, 1, 44, 4, 40), 1),
           weap('Bound_Mace', 3, 0.0, (5, 30, 5, 30, 1, 4), 1), weap('Bound_Battle_Axe', 8, 0.0, (1, 80, 1, 60, 1, 8), 1),
           weap('Bound_Spear', 6, 0.0, (2, 9, 2, 9, 6, 40), 1), weap('Bound_Longbow', 9, 0.0, (2, 50, 0, 0, 0, 0), 1),
           armo('Bound_Cuirass', 1, 0.0, 80), armo('Bound_Helm', 0, 0.0, 75), armo('Bound_Boots', 5, 0.0, 80),
           armo('Bound_Shield', 8, 0.0, 80), armo('Bound_Gauntlet_Right', 7, 0.0, 80),
           armo('Bound_Gauntlet_Left', 6, 0.0, 80),
           # MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74): every piece rated above the character's unarmoured rating (Unarmored
           # 27: 4.74), so the original's rule, which puts the set on again when a bound item goes, wears the whole kit
           # (the helm, heavy at 13: 20 x 13 / 30 = 8.7; the shield, medium at 12: 8.0; at 10 each was under it)
           weap('kit_sword', 1, 20.0, (2, 10, 3, 12, 4, 14)), armo('kit_cuirass', 1, 30.0, 20), armo('kit_helm', 0, 5.0, 20),
           armo('kit_boots', 5, 10.0, 10), armo('kit_shield', 8, 10.0, 20), armo('kit_gauntlet_left', 6, 3.0, 5),
           armo('kit_gauntlet_right', 7, 3.0, 5),
           record('SPEL', sub('NAME', 'kit bound spell'), sub('SPDT', struct.pack('<3i', 0, 20, 0)), enam(120), enam(130)),
           record('SPEL', sub('NAME', 'kit bound power'), sub('SPDT', struct.pack('<3i', 5, 0, 0)), enam(121))]
    npdt = struct.pack('<h8B27BB3HBBbBi', 5, *range(50, 58), *range(10, 37), 0, 50, 20, 100, 40, 1, 2, 0, 30)
    out.append(record('NPC_', sub('NAME', 'kit_npc'), sub('RNAM', 'Test Race'), sub('CNAM', 'Test Class'),
                      sub('NPDT', npdt), sub('FLAG', struct.pack('<I', 0)), aidt(30, 90, 10, 5),
                      *[npco(1, i) for i in KIT_IDS], npcs('kit bound spell'), npcs('kit bound power')))
    out.append(record('NPC_', sub('NAME', 'bare_npc'), sub('RNAM', 'Test Race'), sub('CNAM', 'Test Class'),
                      sub('NPDT', npdt), sub('FLAG', struct.pack('<I', 0)), aidt(30, 90, 10, 5), npcs('test spell')))
    return b''.join(out)


BOUND_HARNESS = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_actorstate.h"
static unsigned char *file;static long size;
static int rd(void *c,uint32_t off,void *out,uint32_t n){(void)c;if(off+n>(uint32_t)size)return 1;memcpy(out,file+off,n);return 0;}
#define P(...) printf(__VA_ARGS__)
static int bound[12],kit[7];
/* what A wears: its slots taken by bound items, each kit piece and bound item (AW_ActorWearsItem), then the ids the
 * marks of AW_ActorItems call equipped */
static void wear(const char *what,const aw_actor_t *a){
    int i,items[64],counts[64],eq[64],n;char id[64];
    P("%s slots %lx kit",what,AW_ActorBoundSlots(a));
    for(i=0;i<7;i++)P(" %d",AW_ActorWearsItem(a,kit[i]));
    P(" bound");
    for(i=0;i<12;i++)P(" %d",AW_ActorWearsItem(a,bound[i]));
    n=AW_ActorItems(a,items,counts,eq,64);P(" items");
    for(i=0;i<n;i++)if(eq[i] && AW_ActorItemId(items[i],id,sizeof(id)))P(" %s",id);
    P("\n");
}
int main(int argc,char **argv){
    FILE *f=fopen(argv[1],"rb");aw_actorstate_io_t io={rd,NULL};aw_actor_t *a;int i,k,kit_row,bare_row;char what[32];
    for(i=0;i<12;i++)bound[i]=atoi(argv[2+i]);
    for(i=0;i<7;i++)kit[i]=atoi(argv[14+i]);
    fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);file=malloc(size);if(fread(file,1,size,f)!=(size_t)size)return 2;fclose(f);
    if(!AW_ActorStateOpen(file,(uint32_t)size,&io))return 3;
    kit_row=AW_ActorFind("kit_npc");bare_row=AW_ActorFind("bare_npc");
    /* the first slot of every weapon, armour and clothing type, and of another kind and of none */
    {aw_item_t it;memset(&it,0,sizeof(it));
     P("slot weapon");it.kind=AWK_WEAPON;for(k=0;k<15;k++){it.type=(unsigned char)k;P(" %d",AW_ActorItemSlot(&it));}
     P(" armour");it.kind=AWK_ARMOR;for(k=0;k<12;k++){it.type=(unsigned char)k;P(" %d",AW_ActorItemSlot(&it));}
     P(" clothing");it.kind=AWK_CLOTHING;for(k=0;k<11;k++){it.type=(unsigned char)k;P(" %d",AW_ActorItemSlot(&it));}
     it.kind=AWK_OTHER;it.type=0;P(" other %d none %d\n",AW_ActorItemSlot(&it),AW_ActorItemSlot(NULL));}
    /* before the host names the bound rows, a bound dagger is only carried */
    a=AW_ActorGet(9000,kit_row,1);AW_ActorAddItem(a,bound[0],1);wear("unnamed",a);
    /* the host names them (one twice, a bad row, one beyond the table): the twelve */
    for(i=0;i<12;i++)AW_ActorBoundItem(bound[i]);
    AW_ActorBoundItem(bound[0]);AW_ActorBoundItem(-1);AW_ActorBoundItem(100000);
    P("named");
    for(i=0;i<12;i++)P(" %d",AW_ActorIsBoundItem(bound[i]));
    P(" kit %d none %d\n",AW_ActorIsBoundItem(kit[0]),AW_ActorIsBoundItem(-1));
    wear("dagger",a);
    /* each kind on a fresh record of the kit: given (Bound Gloves: both gauntlets), then taken at the effect's end */
    {static const int give[7][2]={{0,-1},{5,-1},{6,-1},{7,-1},{8,-1},{9,-1},{10,11}};
     static const char *const name[7]={"dagger","longbow","cuirass","helm","boots","shield","gloves"};
     for(k=0;k<7;k++){
         a=AW_ActorGet((uint32_t)(9100+k),kit_row,1);
         for(i=0;i<2;i++)if(give[k][i]>=0)AW_ActorAddItem(a,bound[give[k][i]],1);
         sprintf(what,"give %s",name[k]);wear(what,a);
         for(i=0;i<2;i++)if(give[k][i]>=0)AW_ActorRemoveItem(a,bound[give[k][i]],1);
         sprintf(what,"end %s",name[k]);wear(what,a);
     }}
    /* nothing before: every bound item on a bare character (the later bound weapon in the hand), then all gone */
    a=AW_ActorGet(9200,bare_row,1);
    for(i=0;i<12;i++)AW_ActorAddItem(a,bound[i],1);
    wear("bare all",a);
    for(i=0;i<12;i++)AW_ActorRemoveItem(a,bound[i],1);
    wear("bare end",a);
    /* two bound weapons: the later given is in the hand; the earlier one when the later goes */
    a=AW_ActorGet(9300,kit_row,1);AW_ActorAddItem(a,bound[0],1);AW_ActorAddItem(a,bound[1],1);wear("two",a);
    AW_ActorRemoveItem(a,bound[1],1);wear("two end",a);
    /* its own list's entries (the sword first, in the record's order): the cuirass's and the sword's give way */
    a=AW_ActorGet(9400,kit_row,1);P("entries");
    for(i=0;i<7;i++)P(" %d",AW_ActorEquipped(a,i));
    AW_ActorAddItem(a,bound[6],1);AW_ActorAddItem(a,bound[0],1);P(" |");
    for(i=0;i<7;i++)P(" %d",AW_ActorEquipped(a,i));
    P("\n");
    /* a saved game keeps it: the records exported and taken back, the record still wears them */
    {static unsigned char rec[65536];int nr=AW_ActorStateExportRecords(rec,sizeof(rec)),ok;
     AW_ActorStateImport(NULL,0);ok=AW_ActorStateImportRecords(rec,nr);a=AW_ActorGet(9400,kit_row,0);
     P("saved %d\n",ok);if(a)wear("loaded",a);else P("loaded none\n");}
    /* the player's record: its equipment is the inventory's (aw_bound.c), the rule leaves it */
    a=AW_ActorPlayer();AW_ActorAddItem(a,bound[0],1);P("player slots %lx wears %d\n",AW_ActorBoundSlots(a),AW_ActorWearsItem(a,bound[0]));
    /* the spells: Bound Dagger and Bound Shield of its spell (bits 0 and 10), not its power's Bound Longsword; none for
     * the bare character; the second ask reads only the spell list (the effects kept) */
    {const aw_actorstate_stats_t *s=AW_ActorStateStats();unsigned long r0,r1,r2;int x,y,z;
     aw_actor_t *k1=AW_ActorGet(9500,kit_row,1),*b1=AW_ActorGet(9501,bare_row,1);
     r0=s->reads;x=AW_ActorBoundEffects(k1);r1=s->reads;y=AW_ActorBoundEffects(k1);r2=s->reads;z=AW_ActorBoundEffects(b1);
     P("effects %x %x %x reads %lu %lu\n",x,y,z,r1-r0,r2-r1);}
    AW_ActorStateClose();free(file);return 0;
}
'''


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class BoundWearTests(unittest.TestCase):
    """MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74; OpenMW 0.53 apps/openmw/mwmechanics/spelleffects.cpp addBoundItem
    184-217 and removeBoundItem 219-276, mwworld/actionequip.cpp 19-111, inventorystore.cpp equip 162-195 and autoEquip;
    read, not copied): a person or creature other than the player that carries a bound item wears or holds it in the
    item's first slot at once, and what its own list wore there gives way; at the effect's end its own piece is worn
    again. Before, the record carried the bound item and wore its own list (aw_actorstate.c AW_ActorWearsItem read the
    base list only): these calls did not exist and the harness does not compile on the base."""

    @classmethod
    def setUpClass(cls):
        cls.prog, raw, _ = build(bound_kit_bytes())
        cls.raw = raw
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-boundwear-'))
        (cls.tmp / 'a.awm').write_bytes(raw)
        (cls.tmp / 'h.c').write_text(BOUND_HARNESS, encoding='utf-8')
        src = ROOT / 'engine/aga/src'
        built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wno-unused-parameter', '-Wshadow',
                                '-fsanitize=undefined,address', '-fno-sanitize-recover=all', '-I' + str(src),
                                str(cls.tmp / 'h.c'), str(src / 'aw_actorstate.c'), '-o', str(cls.tmp / 'h')],
                               capture_output=True, text=True)
        assert built.returncode == 0, built.stdout + built.stderr
        t = cls.prog.actors
        cls.bound = t.report['bound_items']
        args = [str(r) for r in cls.bound] + [str(t.item_index[k]) for k in KIT_IDS]
        r = subprocess.run([str(cls.tmp / 'h'), str(cls.tmp / 'a.awm'), *args], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        cls.out = {}
        for line in r.stdout.splitlines():
            key = line.split(' slots ')[0] if ' slots ' in line else line.split()[0]
            cls.out[key] = line

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def wear(self, key, kit, bound, items):
        # the line of wear(): the slots' bits, each kit piece and bound item worn, the ids AW_ActorItems marks
        bits = sum(1 << s for s in {BOUND_SLOTS[i] for i, worn in enumerate(bound) if worn})
        return '%s slots %x kit %s bound %s items%s' % (key, bits, ' '.join(map(str, kit)), ' '.join(map(str, bound)),
                                                       ''.join(' ' + i.casefold() for i in items))

    def test_the_fixture_has_the_bound_items_in_the_engines_order(self):
        names = awms.strings(awms.read(self.raw))
        self.assertEqual([names[self.prog.actors.items[r]['id']] for r in self.bound], list(BOUND_IDS))

    def test_every_item_type_has_openmws_first_slot(self):
        # weapon types 0-11 the right hand (16), arrows and bolts the ammunition (18), 14 none; armour: helmet 0,
        # cuirass 1, pauldrons 3 4, greaves 2, boots 7, gauntlets 5 6, shield the left hand 17, bracers 5 6, 11 none;
        # clothing: pants 9, shoes the boots 7, shirt 8, belt 15, robe 11, gloves 6 5, skirt 10, ring the left ring 12,
        # amulet 14, 10 none; another kind none
        self.assertEqual(self.out['slot'],
                         'slot weapon ' + ' '.join(['16'] * 12) + ' 18 18 -1 armour 0 1 3 4 2 7 5 6 17 5 6 -1 '
                         'clothing 9 7 8 15 11 6 5 10 12 14 -1 other -1 none -1')

    def test_the_slots_are_openmws_and_the_inventorys(self):
        # the slot numbers are OpenMW's InventoryStore order, the player's inventory's too (aw_inventory.h)
        inv = (ROOT / 'engine/aga/src/aw_inventory.h').read_text(encoding='utf-8')
        own = (ROOT / 'engine/aga/src/aw_actorstate.h').read_text(encoding='utf-8')
        names = lambda text, start: [w.strip() for w in text[text.index(start):].split('}')[0].split('{')[1].split(',')]
        theirs = names(inv, 'enum {AW_SLOT_HELMET')
        ours = names(own, 'enum {AW_ACTOR_SLOT_HELMET')
        self.assertEqual([w.replace('AW_SLOT_', '') for w in theirs], [w.replace('AW_ACTOR_SLOT_', '') for w in ours])

    def test_named_by_the_host(self):
        self.assertEqual(self.out['named'], 'named ' + ' '.join(['1'] * 12) + ' kit 0 none 0')
        # before the host named the rows, the dagger was carried only, the kit worn as before
        self.assertEqual(self.out['unnamed'], self.wear('unnamed', [1] * 7, [0] * 12, KIT_IDS))

    def test_a_bound_weapon_is_held_and_the_own_weapon_comes_back(self):
        for key, n in (('dagger', 0), ('give dagger', 0), ('give longbow', 5)):
            bound = [0] * 12
            bound[n] = 1
            self.assertEqual(self.out[key], self.wear(key, [0, 1, 1, 1, 1, 1, 1], bound, KIT_IDS[1:] + (BOUND_IDS[n],)))
        for key in ('end dagger', 'end longbow'):
            self.assertEqual(self.out[key], self.wear(key, [1] * 7, [0] * 12, KIT_IDS))

    def test_each_bound_armour_piece_is_worn_and_its_own_piece_comes_back(self):
        # cuirass, helm, boots and shield each in place of its own piece; Bound Gloves both gauntlets
        for name, given, kit in (('cuirass', (6,), 1), ('helm', (7,), 2), ('boots', (8,), 3), ('shield', (9,), 4),
                                 ('gloves', (10, 11), (5, 6))):
            kit = kit if isinstance(kit, tuple) else (kit,)
            bound = [1 if i in given else 0 for i in range(12)]
            worn = [0 if i in kit else 1 for i in range(7)]
            items = tuple(k for i, k in enumerate(KIT_IDS) if i not in kit) + tuple(BOUND_IDS[i] for i in given)
            self.assertEqual(self.out['give ' + name], self.wear('give ' + name, worn, bound, items))
            self.assertEqual(self.out['end ' + name], self.wear('end ' + name, [1] * 7, [0] * 12, KIT_IDS))

    def test_a_character_with_nothing_wears_every_bound_item_then_nothing(self):
        # the later bound weapon (the bow) is in the hand; every armour piece worn; at the end nothing is worn
        bound = [0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1]
        self.assertEqual(self.out['bare all'],
                         self.wear('bare all', [0] * 7, bound, tuple(BOUND_IDS[i] for i in range(12) if bound[i])))
        self.assertEqual(self.out['bare end'], self.wear('bare end', [0] * 7, [0] * 12, ()))

    def test_two_bound_weapons(self):
        bound = [0, 1] + [0] * 10
        self.assertEqual(self.out['two'], self.wear('two', [0, 1, 1, 1, 1, 1, 1], bound, KIT_IDS[1:] + (BOUND_IDS[1],)))
        bound = [1] + [0] * 11
        self.assertEqual(self.out['two end'], self.wear('two end', [0, 1, 1, 1, 1, 1, 1], bound,
                                                        KIT_IDS[1:] + (BOUND_IDS[0],)))

    def test_its_own_entries_give_way(self):
        self.assertEqual(self.out['entries'], 'entries 1 1 1 1 1 1 1 | 0 0 1 1 1 1 1')

    def test_a_saved_game_keeps_it(self):
        self.assertEqual(self.out['saved'], 'saved 1')
        bound = [1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0]
        self.assertEqual(self.out['loaded'], self.wear('loaded', [0, 0, 1, 1, 1, 1, 1], bound,
                                                       KIT_IDS[2:] + ('Bound_Cuirass', 'Bound_Dagger')))

    def test_the_players_record_is_left_to_the_inventory(self):
        self.assertEqual(self.out['player'], 'player slots 0 wears 0')

    def test_the_spells_bound_effects_are_read_once(self):
        # Bound Dagger (120) and Bound Shield (130) of its spell: bits 0 and 10; the power's Bound Longsword not; the
        # second ask reads the spell list only (its base run and the record's row: 2 reads)
        line = self.out['effects'].split()
        self.assertEqual(line[1:4], ['401', '401', '0'])
        self.assertGreater(int(line[5]), int(line[6]))
        self.assertLessEqual(int(line[6]), 2)


BOUND_SLOTS = (16, 16, 16, 16, 16, 16, 1, 0, 7, 17, 6, 5)   # the bound items' slots, in the engine's order


# MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74): the rows of Morrowind.esm, Tribunal.esm and Bloodmoon.esm these tests use, copied
# field for field (CTDT, AODT, WPDT and the body parts' INDX; the persons' lists in their order; for a person the masters
# autocalculate, the level, attributes and skills the builder works out for it, as a fixed record). FROZEN: the saved
# game OLD_SAVE below was written against the table built from these bytes; a new case gets records of its own.
WORN_ITEMS = (
    ('CLOT', 'common_ring_04', '08000000cdcccc3d02000a00', ()),
    ('CLOT', 'common_shirt_04', '020000000000004004001400', (3, 14, 13, 12, 11, 9, 8)),
    ('CLOT', 'common_shoes_04', '010000000000404002000a00', (16, 15)),
    ('CLOT', 'common_pants_04', '000000000000004004001400', (4, 17, 22, 21, 20, 19, 18)),
    ('WEAP', 'steel broadsword of hewing', '000040414b000000010084030000a03f0000803f3200040e020e020e01000000', ()),
    ('CLOT', 'common_pants_03', '000000000000004004001400', (4, 22, 21, 20, 19, 18, 17)),
    ('ARMO', 'imperial right gauntlet', '070000000000a0402100000050000000c800000010000000', (6, 8)),
    ('ARMO', 'imperial left gauntlet', '060000000000a0402100000050000000c800000010000000', (7, 9)),
    ('ARMO', 'imperial boots', '050000000000984132000000aa0000005800000010000000', (15, 18, 17, 16)),
    ('ARMO', 'imperial_greaves', '040000000000884162000000aa0000001900000010000000', (4, 22, 21, 20, 19)),
    ('ARMO', 'imperial right pauldron', '030000000000204135000000a00000001400000010000000', (23, 13)),
    ('ARMO', 'imperial left pauldron', '020000000000204135000000a00000001400000010000000', (24, 14)),
    ('ARMO', 'silver_dukesguard_cuirass', '010000000000f0415e01000058020000a000000014000000', (3,)),
    ('CLOT', 'common_shirt_02', '020000000000004004001400', (3, 14, 13, 12, 11)),
    ('CLOT', 'common_shoes_03', '010000000000404002000a00', (16, 15)),
    ('CLOT', 'common_pants_03_b', '000000000000004004001400', (4, 17, 19, 21, 18, 20, 22)),
    ('CLOT', 'common_shirt_03_c', '020000000000004004001400', (3, 14, 13, 12, 11, 9, 8)),
    ('CLOT', 'common_pants_05', '000000000000004004001400', (4, 17, 22, 21, 20, 19, 18)),
    ('CLOT', 'common_skirt_02', '070000000000004004001400', (5,)),
    ('WEAP', 'imperial broadsword', '000040413c000000010058020000a03f0000803f4600060c040c040c00000000', ()),
    ('WEAP', 'imperial shortsword severio', '000010411e0000000000bc02000000400000803f3200040a040a060a01000000', ()),
    ('ARMO', 'imperial shield', '08000000000060414e00000040010000f401000010000000', (10,)),
    ('ARMO', 'imperial_chain_pauldron_right', '03000000000020411c000000c80000004600000014000000', (13,)),
    ('ARMO', 'imperial_chain_pauldron_left', '02000000000020411c000000c80000004600000014000000', (14,)),
    ('ARMO', 'imperial cuirass_armor', '010000000000e84196000000cc010000c800000010000000', (3,)),
    ('ARMO', 'imperial helmet armor', '000000000000a04046000000a0000000fa00000010000000', (1,)),
    ('CLOT', 'expensive_robe_02_a', '04000000000040400a003200', (3, 18, 17)),
    ('CLOT', 'common_shoes_02', '010000000000404002000a00', (16, 15)),
    ('CLOT', 'ring_keley', '08000000cdcccc3d1e000a00', ()),
    ('ARMO', 'lords_cuirass_unique', '010000000000f04130e60200b80b00005802000064000000', (3,)),
    ('ARMO', 'BM bear cuirass', '010000000000c84196000000450100003c0000000f000000', (3,)),
    ('ARMO', 'BM bear greaves', '040000000000204178000000dc0000002d0000000f000000', (4, 22, 21, 20, 19)),
    ('WEAP', 'BM huntsman war axe', '000000427d000000070020030000a03f0000803f3200011e0114010500000000', ()),
    ('CLOT', 'exquisite_shirt_01', '020000000000004078005802', (3, 14, 13, 12, 11, 9, 8)),
    ('CLOT', 'exquisite_skirt_01', '070000000000004078005802', (5,)),
    ('CLOT', 'exquisite_shoes_01', '010000000000404050009001', (16, 15)),
    ('ARMO', 'fur_colovian_helm_white', '000000000000004019000000460000004b00000007000000', (1,)),
    ('WEAP', 'crosierstllothis', '9a999940881300000500b4000000e03f0000c03f2a00020c030c010901000000', ()),
    ('WEAP', 'cleaverstfelms', '00004042e02e0000070060090000a03f0000803f640001250114010501000000', ()),
    ('CLOT', 'expensive_shirt_hair', '020000000000004064004b00', (3, 14, 13, 12, 11, 9, 8)),
)
WORN_GIFTS = ('ring_keley', 'lords_cuirass_unique', 'BM bear cuirass', 'BM bear greaves', 'BM huntsman war axe',
              'exquisite_shirt_01', 'exquisite_skirt_01', 'exquisite_shoes_01', 'fur_colovian_helm_white',
              'crosierstllothis', 'cleaverstfelms', 'expensive_shirt_hair')
NORD_SKILLS = (78, 64, 88, 32, 88, 32, 88, 32, 78, 8, 8, 8, 8, 8, 8, 8, 8, 44, 8, 8, 44, 44, 8, 44, 8, 8, 8)
# id, race, FLAG, NPDT (level, attributes, skills; or the record's own bytes), its list
WORN_PERSONS = (
    ('fargoth', 'Wood Elf', 0x18, (2, (31, 41, 31, 51, 54, 41, 52, 40),
                                   (16, 5, 5, 5, 5, 5, 5, 5, 31, 5, 5, 5, 5, 5, 5, 5, 10, 31, 22, 32, 26, 21, 22, 26, 36,
                                    36, 36)),
     ('common_ring_04', 'common_shirt_04', 'common_shoes_04', 'common_pants_04')),
    ('varus vatinius', 'Imperial', 0x18, (23, (100, 58, 48, 72, 75, 100, 63, 40),
                                          (68, 53, 68, 68, 58, 78, 53, 53, 68, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 12, 7,
                                           37, 17, 17, 12)),
     ('steel broadsword of hewing', 'common_pants_03', 'imperial right gauntlet', 'imperial left gauntlet',
      'imperial boots', 'imperial_greaves', 'imperial right pauldron', 'imperial left pauldron',
      'silver_dukesguard_cuirass')),
    ('bryngrim', 'Nord', 0x18, (30, (100, 53, 63, 94, 100, 91, 47, 40), NORD_SKILLS),
     ('common_shirt_02', 'common_shoes_03', 'common_pants_03_b')),
    ('toralf', 'Nord', 0x18, (30, (100, 53, 63, 94, 100, 91, 47, 40), NORD_SKILLS),
     ('common_shirt_03_c', 'common_shoes_03', 'common_pants_05')),
    ('falura llervu', 'Dark Elf', 0x0b,
     '0500322c38285a39243214140623060a06064b06100606060a1406060826260d120d1616260051005800cb003200000000000000',
     ('common_skirt_02', 'common_shirt_02')),
    ('severia gratius', 'Imperial', 0x19, (25, (100, 66, 59, 68, 64, 100, 72, 40),
                                           (71, 24, 71, 71, 76, 81, 24, 24, 56, 7, 7, 7, 7, 7, 7, 7, 7, 7, 39, 7, 39, 12,
                                            7, 7, 17, 49, 44)),
     ('imperial broadsword', 'imperial shortsword severio', 'imperial shield', 'imperial right gauntlet',
      'imperial left gauntlet', 'imperial boots', 'imperial_greaves', 'imperial_chain_pauldron_right',
      'imperial_chain_pauldron_left', 'imperial cuirass_armor', 'imperial helmet armor')),
    ('uvoo llaren', 'Dark Elf', 0x09,
     '13004e363c5f6429332821070707210c07073507110707070c210730153e3e341f340a153e0083006c0012013212080000000000',
     ('expensive_robe_02_a', 'common_shoes_02')),
    # a person of a beast race (Argonian): no game person; Severia's numbers, a shirt and trousers
    ('beast_hunter', 'Argonian', 0x18, (25, (100, 66, 59, 68, 64, 100, 72, 40),
                                        (71, 24, 71, 71, 76, 81, 24, 24, 56, 7, 7, 7, 7, 7, 7, 7, 7, 7, 39, 7, 39, 12, 7,
                                         7, 17, 49, 44)),
     ('common_shirt_02', 'common_pants_03')),
)


def worn_bytes():
    """The game data of the worn-set tests (WORN_ITEMS, WORN_PERSONS): their races (Argonian a beast race, RADT flags
    2), one class, gold and the twelve bound items under Morrowind.esm's ids; built alone (build(..., base=False))."""
    out = [record('MISC', sub('NAME', 'Gold_001'))]
    for race, flags in (('Wood Elf', 1), ('Imperial', 1), ('Nord', 1), ('Dark Elf', 1), ('Argonian', 3)):
        radt = bytes(56) + b''.join(struct.pack('<2i', 40, 40) for _ in range(8)) + struct.pack('<4fi', 1, 1, 1, 1, flags)
        out.append(record('RACE', sub('NAME', race), sub('RADT', radt)))
    cldt = struct.pack('<3i', 0, 5, 0) + b''.join(struct.pack('<2i', m, M) for m, M in ((8, 5), (9, 6), (10, 7), (11, 4), (12, 0)))
    out.append(record('CLAS', sub('NAME', 'Worn Class'), sub('CLDT', cldt + struct.pack('<2i', 0, 0))))
    data = {'CLOT': 'CTDT', 'ARMO': 'AODT', 'WEAP': 'WPDT'}
    for tag, ident, hexdata, parts in WORN_ITEMS:
        out.append(record(tag, sub('NAME', ident), sub(data[tag], bytes.fromhex(hexdata)),
                          *[sub('INDX', bytes((p,))) + sub('BNAM', 'part') for p in parts]))
    for ident, typ, rating in (('Bound_Cuirass', 1, 80), ('Bound_Helm', 0, 75), ('Bound_Boots', 5, 80),
                               ('Bound_Shield', 8, 80), ('Bound_Gauntlet_Right', 7, 80), ('Bound_Gauntlet_Left', 6, 80)):
        out.append(record('ARMO', sub('NAME', ident), sub('AODT', struct.pack('<ifiiii', typ, 0.0, 10, 400, 0, rating))))
    for ident, typ in (('Bound_Dagger', 0), ('Bound_Longsword', 1), ('Bound_Mace', 3), ('Bound_Battle_Axe', 8),
                       ('Bound_Spear', 6), ('Bound_Longbow', 9)):
        out.append(record('WEAP', sub('NAME', ident),
                          sub('WPDT', struct.pack('<fihhffh6Bi', 0.0, 10, typ, 500, 1.0, 1.0, 0, 2, 30, 2, 30, 2, 30, 1))))
    # the gifts have item rows as the game's scripts give them (an item no list and no script names has none)
    text = 'Begin worn_gifts\n' + ''.join('AddItem "%s" 1\n' % i for i in WORN_GIFTS) + 'End\n'
    out.append(record('SCPT', sub('SCHD', b'worn_gifts'.ljust(32, b'\0') + bytes(20)), sub('SCTX', text.encode('cp1252'))))
    for ident, race, flag, npdt, carried in WORN_PERSONS:
        if isinstance(npdt, str):
            npdt = bytes.fromhex(npdt)
        else:
            level, attributes, skills = npdt
            npdt = struct.pack('<h8B27BB3HBBbBi', level, *attributes, *skills, 0, 100, 50, 200, 50, 0, 0, 0, 0)
        out.append(record('NPC_', sub('NAME', ident), sub('RNAM', race), sub('CNAM', 'Worn Class'), sub('NPDT', npdt),
                          sub('FLAG', struct.pack('<I', flag & ~0x10)), aidt(30, 0, 0, 0),
                          *[npco(1, i) for i in carried]))
    return b''.join(out)


# A merchant (a new case, records of its own: the rows above stay as OLD_SAVE was written against them): Milie Hastien,
# the clothier of Balmora, her Morrowind.esm record and her list's items field for field, her two levelled clothing lists
# left out. Her trousers are stock (a restocking entry): she wears the first pair, as the original's autoEquip puts
# clothing on from the list in its order, by value.
MERCHANT_ITEMS = (
    ('CLOT', 'exquisite_ring_01', '08000000cdcccc3df000b004', ()),
    ('CLOT', 'exquisite_skirt_01', '070000000000004078005802', (5,)),
    ('CLOT', 'exquisite_belt_01', '030000000000803f50009001', ()),
    ('CLOT', 'extravagant_belt_02', '030000000000803f2800c800', ()),
    ('CLOT', 'extravagant_belt_01', '030000000000803f2800c800', ()),
    ('CLOT', 'exquisite_shirt_01', '020000000000004078005802', (3, 14, 13, 12, 11, 9, 8)),
    ('CLOT', 'extravagant_shirt_01', '02000000000000403c002c01', (3, 14, 13, 12, 11, 9, 8)),
    ('CLOT', 'extravagant_shirt_01_h', '02000000000000403c002c01', (3, 14, 13, 12, 11, 9, 8)),
    ('CLOT', 'extravagant_shirt_02', '02000000000000403c002c01', (3, 14, 13, 12, 11, 9, 8)),
    ('CLOT', 'exquisite_shoes_01', '010000000000404050009001', (16, 15)),
    ('CLOT', 'extravagant_pants_01', '00000000000000403c002c01', (4, 17, 22, 21, 20, 19, 18)),
    ('CLOT', 'extravagant_pants_02', '00000000000000403c002c01', (4, 17, 22, 21, 20, 19, 18)),
)
MERCHANT = ('milie hastien', 'Breton', 0x09,
            '0f003b523d473c2647281d0606061d0606060606060b0b1010100b1d383838291212233829006800a400e50032000000b0040000',
            ((1, 'exquisite_ring_01'), (1, 'exquisite_skirt_01'), (1, 'exquisite_belt_01'), (-1, 'extravagant_belt_02'),
             (-1, 'extravagant_belt_01'), (1, 'exquisite_shirt_01'), (-1, 'extravagant_shirt_01'),
             (-1, 'extravagant_shirt_01_h'), (-1, 'extravagant_shirt_02'), (1, 'exquisite_shoes_01'),
             (-1, 'extravagant_pants_01'), (-1, 'extravagant_pants_02')))


def merchant_bytes():
    """The game data of the merchant case (MERCHANT_ITEMS, MERCHANT), built alone like worn_bytes()"""
    out = [record('MISC', sub('NAME', 'Gold_001'))]
    radt = bytes(56) + b''.join(struct.pack('<2i', 40, 40) for _ in range(8)) + struct.pack('<4fi', 1, 1, 1, 1, 1)
    out.append(record('RACE', sub('NAME', MERCHANT[1]), sub('RADT', radt)))
    cldt = struct.pack('<3i', 0, 5, 0) + b''.join(struct.pack('<2i', m, M) for m, M in ((8, 5), (9, 6), (10, 7), (11, 4), (12, 0)))
    out.append(record('CLAS', sub('NAME', 'Worn Class'), sub('CLDT', cldt + struct.pack('<2i', 0, 0))))
    for tag, ident, hexdata, parts in MERCHANT_ITEMS:
        out.append(record(tag, sub('NAME', ident), sub('CTDT', bytes.fromhex(hexdata)),
                          *[sub('INDX', bytes((p,))) + sub('BNAM', 'part') for p in parts]))
    ident, race, flag, npdt, carried = MERCHANT
    out.append(record('NPC_', sub('NAME', ident), sub('RNAM', race), sub('CNAM', 'Worn Class'),
                      sub('NPDT', bytes.fromhex(npdt)), sub('FLAG', struct.pack('<I', flag)), aidt(30, 0, 0, 0),
                      *[npco(c, i) for c, i in carried]))
    return b''.join(out)


WORN_HARNESS = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_actorstate.h"
static unsigned char *file;static long size;
static int rd(void *c,uint32_t off,void *out,uint32_t n){(void)c;if(off+n>(uint32_t)size)return 1;memcpy(out,file+off,n);return 0;}
static unsigned char rec[65536];
/* what A carries: each item, its count, whether AW_ActorItems marks it worn, whether AW_ActorWearsItem says so */
static void show(const char *tag,const aw_actor_t *a){
    int items[64],counts[64],eq[64],n,i;char id[64];
    n=AW_ActorItems(a,items,counts,eq,64);
    printf("%s",tag);
    for(i=0;i<n;i++)printf("|%s=%d/%d/%d",AW_ActorItemId(items[i],id,sizeof(id))?id:"?",counts[i],eq[i]>0,
                           AW_ActorWearsItem(a,items[i]));
    printf("\n");
#ifdef WORN_NOW
    /* (v0.0.74) the set it wears by slot, its armour rating, its fight sheet's change, the worn copies */
    {int s[AW_ACTOR_SLOTS],k,r=AW_ActorWornSlots(a,s);unsigned char sk[27];aw_actor_worn_change_t w;
     printf("%s+|record %d",tag,r);
     for(k=0;k<AW_ACTOR_SLOTS;k++)if(s[k]>=0)printf("|%d=%s",k,AW_ActorItemId(s[k],id,sizeof(id))?id:"?");
     for(k=0;k<27;k++)sk[k]=(unsigned char)AW_ActorStat(a,AWA_SKILL+k);
     (void)AW_ActorWornChange(a,sk,AW_ActorUnarmoredRating(a),1,NULL,&w);
     printf("|armor %.2f|unarmored %.4f|sheet %.2f %x %x %d %d|copies",AW_ActorArmorRating(a,s),
            AW_ActorUnarmoredRating(a),w.armor,w.mask,w.hits,w.shield,w.shield_class);
     for(i=0;i<n;i++)printf(" %d",eq[i]);
     printf("\n");}
#endif
}
int main(int argc,char **argv){
    FILE *f=fopen(argv[1],"rb"),*cmd=fopen(argv[2],"r"),*io_file;aw_actorstate_io_t io={rd,NULL};aw_actor_t *a=NULL;
    char op[16],arg[512];int x,y,n;
    if(argc<3 || !f || !cmd)return 2;
    fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);file=malloc(size);
    if(fread(file,1,size,f)!=(size_t)size)return 2;
    fclose(f);
    if(!AW_ActorStateOpen(file,(uint32_t)size,&io))return 3;
    while(fscanf(cmd,"%15s",op)==1){
        if(!strcmp(op,"get")){if(fscanf(cmd,"%d %d",&x,&y)!=2 || !(a=AW_ActorGet((uint32_t)x,y,1)))return 4;}
        else if(!strcmp(op,"add")){if(fscanf(cmd,"%d %d",&x,&y)!=2)return 5;AW_ActorAddItem(a,x,y);}
        else if(!strcmp(op,"del")){if(fscanf(cmd,"%d %d",&x,&y)!=2)return 5;(void)AW_ActorRemoveItem(a,x,y);}
#ifdef WORN_NOW
        else if(!strcmp(op,"spare")){if(fscanf(cmd,"%d %d %511s",&x,&y,arg)!=3)return 5;
                                     printf("%s %d\n",arg,AW_ActorRemoveSpare(a,x,y));}
        else if(!strcmp(op,"auto")){   /* the set the rule chooses from what it carries now, and the sheet apart */
            int s[AW_ACTOR_SLOTS],k;char id[64];
            if(fscanf(cmd,"%511s",arg)!=1 || !AW_ActorAutoSlots(a,s))return 5;
            printf("%s|apart %d",arg,AW_ActorSheetApart(a));
            for(k=0;k<AW_ACTOR_SLOTS;k++)if(s[k]>=0)printf("|%d=%s",k,AW_ActorItemId(s[k],id,sizeof(id))?id:"?");
            printf("\n");}
#endif
        else if(!strcmp(op,"bound")){if(fscanf(cmd,"%d",&x)!=1)return 5;AW_ActorBoundItem(x);}
        else if(!strcmp(op,"show")){if(fscanf(cmd,"%511s",arg)!=1)return 5;show(arg,a);}
        else if(!strcmp(op,"save")){
            if(fscanf(cmd,"%511s",arg)!=1 || (n=AW_ActorStateExportRecords(rec,sizeof(rec)))<=0 || !(io_file=fopen(arg,"wb")))
                return 7;
            if(fwrite(rec,1,(size_t)n,io_file)!=(size_t)n)return 7;
            fclose(io_file);printf("saved %d version %d\n",n,rec[4]);
        }else if(!strcmp(op,"load")){
            if(fscanf(cmd,"%511s",arg)!=1 || !(io_file=fopen(arg,"rb")))return 8;
            n=(int)fread(rec,1,sizeof(rec),io_file);fclose(io_file);
            AW_ActorStateImport(NULL,0);printf("loaded %d\n",AW_ActorStateImportRecords(rec,n));
        }else return 6;
    }
    AW_ActorStateClose();free(file);return 0;
}
'''


def worn_table():
    """(prog, raw): the table of worn_bytes() as this tree's builder makes it"""
    prog, raw, _ = build(worn_bytes(), base=False)
    return prog, raw


def worn_run(tmp, src, raw, script, now=True):
    """Compile WORN_HARNESS against the engine's aw_actorstate.c in SRC (WORN_NOW: this tree's calls too), run SCRIPT
    (its lines) on the table RAW in TMP; {tag: line} of its output."""
    tmp = Path(tmp)
    (tmp / 'w.awm').write_bytes(raw)
    (tmp / 'w.c').write_text(WORN_HARNESS, encoding='utf-8')
    (tmp / 'w.txt').write_text('\n'.join(script) + '\n', encoding='utf-8')
    built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wno-unused-parameter', '-Wshadow',
                            *(['-DWORN_NOW'] if now else []), '-fsanitize=undefined,address',
                            '-fno-sanitize-recover=all', '-I' + str(src), str(tmp / 'w.c'), str(Path(src) / 'aw_actorstate.c'),
                            '-o', str(tmp / 'w')], capture_output=True, text=True)
    assert built.returncode == 0, built.stdout + built.stderr
    r = subprocess.run([str(tmp / 'w'), str(tmp / 'w.awm'), str(tmp / 'w.txt')], capture_output=True, text=True)
    assert r.returncode == 0, (r.returncode, r.stdout, r.stderr)
    out = {}
    for line in r.stdout.splitlines():
        out[line.split('|')[0] if '|' in line else line.split()[0]] = line
    return out


def worn_script(prog, steps):
    """Harness lines from STEPS: ('get', ref, actor id), ('add'|'del', item id, count), ('spare', item id, count, tag),
    ('bound',) names the twelve bound items, ('show', tag), ('save'|'load', path); ids to the table's rows."""
    t = prog.actors
    lines = []
    for step in steps:
        op = step[0]
        if op == 'get':
            lines.append('get %d %d' % (step[1], t.index[step[2].casefold()]))
        elif op in ('add', 'del'):
            lines.append('%s %d %d' % (op, t.item_index[step[1].casefold()], step[2]))
        elif op == 'spare':
            lines.append('spare %d %d %s' % (t.item_index[step[1].casefold()], step[2], step[3]))
        elif op == 'bound':
            lines += ['bound %d' % r for r in t.report['bound_items']]
        else:
            lines.append('%s %s' % step)
    return lines


# MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74): a saved game of the build before the worn record (a5cf480, the bound items
# worn: part a), made once by its own code: WORN_HARNESS without WORN_NOW compiled against that commit's aw_actorstate.c,
# OLD_SAVE_STEPS run on the table that commit's builder makes of worn_bytes() (the same rows as this tree's), the saved
# records written out (OLD_SAVE, its "AWAR" block) and what it then showed for each person (OLD_SAVE_SHOWN).
OLD_SAVE_STEPS = (('bound',),
                  ('get', 1, 'fargoth'), ('add', 'ring_keley', 1), ('show', 'old.fargoth'),
                  ('get', 2, 'varus vatinius'), ('del', 'silver_dukesguard_cuirass', 1), ('add', 'lords_cuirass_unique', 1),
                  ('show', 'old.varus'),
                  ('get', 3, 'toralf'), ('add', 'BM huntsman war axe', 1), ('add', 'BM bear cuirass', 1),
                  ('add', 'BM bear greaves', 1), ('show', 'old.toralf'),
                  ('get', 4, 'uvoo llaren'), ('add', 'crosierstllothis', 1), ('add', 'expensive_shirt_hair', 1),
                  ('show', 'old.uvoo'),
                  ('get', 5, 'severia gratius'), ('add', 'Bound_Helm', 1), ('show', 'old.severia'),
                  ('get', 6, 'falura llervu'), ('add', 'exquisite_shirt_01', 1), ('show', 'old.falura'),
                  ('get', 7, 'beast_hunter'), ('add', 'imperial boots', 1), ('show', 'old.beast'))
OLD_SAVE = (
    '41574152010000000000000700000001000300020002001f000000290000001f000000330000003600000029000000340000'
    '002800000010000000050000000500000005000000050000000500000005000000050000001f000000050000000500000005'
    '000000050000000500000005000000050000000a0000001f00000016000000200000001a00000015000000160000001a0000'
    '00240000002400000024000042c8000042c80000424800004248000043480000434800001e00000000320100002900010000'
    '000200070002001700640000003a00000030000000480000004b000000640000003f00000028000000440000003500000044'
    '000000440000003a0000004e0000003500000035000000440000000700000007000000070000000700000007000000070000'
    '000700000007000000070000000700000007000000070000000c000000070000002500000011000000110000000c000042c8'
    '000042c80000424800004248000043480000434800001e00000000320200001cffff002a00010000000300050002001e0064'
    '000000350000003f0000005e000000640000005b0000002f000000280000004e000000400000005800000020000000580000'
    '002000000058000000200000004e00000008000000080000000800000008000000080000000800000008000000080000002c'
    '00000008000000080000002c0000002c000000080000002c000000080000000800000008000042c8000042c8000042480000'
    '4248000043480000434800001e00000000320300002d0001002b0001002c000100000004000600020013004e000000360000'
    '003c0000005f0000006400000029000000330000002800000021000000070000000700000007000000210000000c00000007'
    '000000070000003500000007000000110000000700000007000000070000000c000000210000000700000030000000150000'
    '003e0000003e000000340000001f000000340000000a000000150000003e0000430300004303000042d8000042d800004389'
    '0000438900001e000000003202000032000100340001000000050004000200190064000000420000003b0000004400000040'
    '000000640000004800000028000000470000001800000047000000470000004c000000510000001800000018000000380000'
    '000700000007000000070000000700000007000000070000000700000007000000070000002700000007000000270000000c'
    '000000070000000700000011000000310000002c000042c8000042c80000424800004248000043480000434800001e000000'
    '00320100002400010000000600020002000500320000002c00000038000000280000005a0000003900000024000000320000'
    '0014000000140000000600000023000000060000000a00000006000000060000004b00000006000000100000000600000006'
    '000000060000000a0000001400000006000000060000000800000026000000260000000d000000120000000d000000160000'
    '001600000026000042a2000042a2000042b0000042b00000434b0000434b00001e00000000320100002e0001000000070000'
    '000200190064000000420000003b000000440000004000000064000000480000002800000047000000180000004700000047'
    '0000004c00000051000000180000001800000038000000070000000700000007000000070000000700000007000000070000'
    '0007000000070000002700000007000000270000000c000000070000000700000011000000310000002c000042c8000042c8'
    '0000424800004248000043480000434800001e00000000320100000f0001')
OLD_SAVE_SHOWN = {
    'old.fargoth':
        'old.fargoth|common_ring_04=1/0/0|common_shirt_04=1/0/0|common_shoes_04=1/0/0|common_pants_04=1/0/0'
        '|ring_keley=1/0/0',
    'old.varus':
        'old.varus|steel broadsword of hewing=1/1/1|common_pants_03=1/0/0|imperial right gauntlet=1/1/1'
        '|imperial left gauntlet=1/1/1|imperial boots=1/1/1|imperial_greaves=1/1/1'
        '|imperial right pauldron=1/1/1|imperial left pauldron=1/1/1|lords_cuirass_unique=1/0/0',
    'old.toralf':
        'old.toralf|common_shirt_03_c=1/0/0|common_shoes_03=1/0/0|common_pants_05=1/0/0'
        '|bm huntsman war axe=1/0/0|bm bear cuirass=1/0/0|bm bear greaves=1/0/0',
    'old.uvoo':
        'old.uvoo|expensive_robe_02_a=1/0/0|common_shoes_02=1/0/0|crosierstllothis=1/0/0'
        '|expensive_shirt_hair=1/0/0',
    'old.severia':
        'old.severia|imperial broadsword=1/1/1|imperial shortsword severio=1/0/0|imperial shield=1/1/1'
        '|imperial right gauntlet=1/1/1|imperial left gauntlet=1/1/1|imperial boots=1/1/1'
        '|imperial_greaves=1/1/1|imperial_chain_pauldron_right=1/1/1|imperial_chain_pauldron_left=1/1/1'
        '|imperial cuirass_armor=1/1/1|imperial helmet armor=1/0/0|bound_helm=1/1/1',
    'old.falura':
        'old.falura|common_skirt_02=1/0/0|common_shirt_02=1/0/0|exquisite_shirt_01=1/0/0',
    'old.beast':
        'old.beast|common_shirt_02=1/0/0|common_pants_03=1/0/0|imperial boots=1/0/0',
}


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class WornSetTests(unittest.TestCase):
    """MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74; OpenMW 0.53 apps/openmw/mwworld/inventorystore.cpp add 139-160, autoEquip
    506-537 with autoEquipWeapon 233-388 and autoEquipArmor 390-504, remove 567-600; mwclass/armor.cpp, clothing.cpp and
    weapon.cpp canBeEquipped; mwclass/npc.cpp getArmorRating 1025-1070; read, not copied), on the masters' own rows:
    armour or clothing given to a person puts its set on again by the original's rule (a weapon given is not taken up
    until then), a worn piece taken leaves its slot empty, and the set is kept in a saved game. Before, a person wore
    its start set whatever it was given or lost (aw_actorstate.c AW_ActorWearsItem read the base list only): these
    calls did not exist and the harness does not compile on the base."""

    STEPS = (('bound',),
             # Fargoth (Seyda Neen): the ring Keley's is his right ring, his own the left (clothing.cpp: a ring the
             # left hand, then the right; the left only when the right is worth more)
             ('get', 101, 'fargoth'), ('show', 'fargoth.start'), ('add', 'ring_keley', 1), ('show', 'fargoth.ring'),
             # Varus Vatinius (Grand Council Chambers): the Lord's Mail over his own cuirass, then taken off again
             ('get', 102, 'varus vatinius'), ('show', 'varus.start'), ('add', 'lords_cuirass_unique', 1),
             ('show', 'varus.lords'), ('del', 'lords_cuirass_unique', 1), ('show', 'varus.off'),
             # the Skaal hunters (Bloodmoon): the axe given last is not taken up; given first, it is with the armour
             ('get', 103, 'bryngrim'), ('add', 'BM bear cuirass', 1), ('add', 'BM bear greaves', 1),
             ('add', 'BM huntsman war axe', 1), ('show', 'bryngrim.axe'),
             ('get', 104, 'toralf'), ('add', 'BM huntsman war axe', 1), ('show', 'toralf.axe'),
             ('add', 'BM bear cuirass', 1), ('add', 'BM bear greaves', 1), ('show', 'toralf.armour'),
             # Falura Llervu (Tel Aruhn): finer clothes are worn by their value; one taken leaves its slot empty, and
             # the order of what she was given is kept
             ('get', 105, 'falura llervu'), ('add', 'exquisite_shirt_01', 1), ('add', 'exquisite_skirt_01', 1),
             ('add', 'exquisite_shoes_01', 1), ('show', 'falura.dressed'), ('del', 'exquisite_shirt_01', 1),
             ('show', 'falura.shirtless'),
             # Severia Gratius (Fort Frostmoth): a light fur helm does not beat her heavy imperial helmet
             ('get', 106, 'severia gratius'), ('add', 'fur_colovian_helm_white', 1), ('show', 'severia.fur'),
             # Uvoo Llaren (Ghostgate): the crosier is taken up when the shirt is given; taken away, her hand is empty
             # and the cleaver is not taken up
             ('get', 107, 'uvoo llaren'), ('add', 'crosierstllothis', 1), ('add', 'cleaverstfelms', 1),
             ('show', 'uvoo.weapons'), ('add', 'expensive_shirt_hair', 1), ('show', 'uvoo.shirt'),
             ('del', 'crosierstllothis', 1), ('show', 'uvoo.taken'),
             # a beast race: no boots and no shoes; a helmet over the hair only is worn
             ('get', 108, 'beast_hunter'), ('add', 'imperial boots', 1), ('add', 'common_shoes_03', 1),
             ('add', 'imperial helmet armor', 1), ('show', 'beast.dressed'),
             # a bound helm over Severia's own, and her own again at its end
             ('get', 109, 'severia gratius'), ('add', 'Bound_Helm', 1), ('show', 'severia.bound'),
             ('del', 'Bound_Helm', 1), ('show', 'severia.unbound'),
             # a trader (the barter window offers what it does not wear): its spare copies are sold first, the worn
             # one stays worn
             ('get', 110, 'falura llervu'), ('add', 'exquisite_shirt_01', 3), ('show', 'trader.three'),
             ('spare', 'exquisite_shirt_01', 2, 'trader.sold'), ('show', 'trader.one'),
             # a companion's share: the worn shirt the player takes is replaced by what is left (a script's RemoveItem
             # of it, above, leaves the slot empty)
             ('get', 111, 'falura llervu'), ('add', 'exquisite_shirt_01', 1), ('show', 'share.given'),
             ('spare', 'exquisite_shirt_01', 1, 'share.took'), ('show', 'share.taken'),
             # a saved game keeps every set: written, emptied, read again
             ('save', 'SAVE'), ('load', 'SAVE'),
             ('get', 101, 'fargoth'), ('show', 'L.fargoth.ring'), ('get', 102, 'varus vatinius'), ('show', 'L.varus.off'),
             ('get', 104, 'toralf'), ('show', 'L.toralf.armour'), ('get', 105, 'falura llervu'),
             ('show', 'L.falura.shirtless'), ('get', 107, 'uvoo llaren'), ('show', 'L.uvoo.taken'),
             ('get', 108, 'beast_hunter'), ('show', 'L.beast.dressed'), ('get', 109, 'severia gratius'),
             ('show', 'L.severia.unbound'), ('get', 110, 'falura llervu'), ('show', 'L.trader.one'))

    @classmethod
    def setUpClass(cls):
        cls.prog, cls.raw = worn_table()
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-worn-'))
        steps = [tuple(str(cls.tmp / 'w.save') if x == 'SAVE' else x for x in s) for s in cls.STEPS]
        cls.out = worn_run(cls.tmp, ROOT / 'engine/aga/src', cls.raw, worn_script(cls.prog, steps))
        cls.save = (cls.tmp / 'w.save').read_bytes()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def items(self, tag):
        """{id: (count, marked, worn)} of a show line (ids folded: the table keeps a script's ids so)"""
        return {k.split('=')[0].casefold(): tuple(int(x) for x in k.split('=')[1].split('/'))
                for k in self.out[tag].split('|')[1:]}

    def slots(self, tag, out=None):
        """({slot: id}, {field: value}) of a show line's worn set"""
        line = (out or self.out)[tag + '+'].split('|')[1:]
        slots = {int(k.split('=')[0]): k.split('=', 1)[1].casefold() for k in line if k[0].isdigit()}
        fields = {k.split(' ', 1)[0]: k.split(' ', 1)[1] for k in line if not k[0].isdigit()}
        return slots, fields

    def worn(self, tag):
        return sorted(i for i, (_c, _m, w) in self.items(tag).items() if w)

    def test_the_fixture_is_the_masters_rows(self):
        t = self.prog.actors
        self.assertTrue(t.rows[t.index['beast_hunter']]['beast'])
        self.assertFalse(t.rows[t.index['fargoth']]['beast'])
        # the classes by the original's weights: the dukesguard and the Lord's Mail heavy, the bear cuirass medium,
        # the fur helm light
        klass = lambda ident: (t.items[t.item_index[ident.casefold()]]['flags'] >> 2) & 3
        self.assertEqual([klass(i) for i in ('silver_dukesguard_cuirass', 'lords_cuirass_unique', 'BM bear cuirass',
                                             'fur_colovian_helm_white', 'imperial helmet armor', 'Bound_Helm')],
                         [3, 3, 2, 1, 3, 0])

    def test_fargoths_ring(self):
        # his start set: his clothes and his ring, put on by the original's autoEquip of his list (v0.0.74; before, the
        # fight sheet's pieces, none)
        self.assertEqual(self.worn('fargoth.start'), ['common_pants_04', 'common_ring_04', 'common_shirt_04',
                                                      'common_shoes_04'])
        slots, f = self.slots('fargoth.start')
        self.assertEqual(slots, {7: 'common_shoes_04', 8: 'common_shirt_04', 9: 'common_pants_04', 12: 'common_ring_04'})
        self.assertEqual(f['record'], '0')
        slots, _ = self.slots('fargoth.ring')
        self.assertEqual(slots, {7: 'common_shoes_04', 8: 'common_shirt_04', 9: 'common_pants_04', 12: 'common_ring_04',
                                 13: 'ring_keley'})

    def test_varus_in_the_lords_mail(self):
        start, f0 = self.slots('varus.start')
        lords, f1 = self.slots('varus.lords')
        off, f2 = self.slots('varus.off')
        self.assertEqual(start[1], 'silver_dukesguard_cuirass')
        self.assertEqual(lords[1], 'lords_cuirass_unique')
        self.assertEqual(lords[16], 'steel broadsword of hewing')
        self.assertNotIn(1, off)          # taken off: the cuirass slot is empty, his own is not put on again
        self.assertIn('silver_dukesguard_cuirass', self.items('varus.off'))
        self.assertEqual(self.items('varus.off')['silver_dukesguard_cuirass'], (1, 0, 0))
        # Heavy Armor 68: the Lord's Mail 100 x 68 / 30 = 226.67 against his own 20 x 68 / 30 = 45.33; his fight sheet
        # (made with his own) gains 0.3 x the difference, and with none 0.3 x (his unarmoured rating less his own)
        unarmored = float(f0['unarmored'])
        self.assertAlmostEqual(unarmored, (0.1 * 7) * (0.065 * 7), places=4)
        self.assertAlmostEqual(float(f1['armor']) - float(f0['armor']), 0.3 * (226.67 - 45.33), places=1)
        self.assertEqual(f0['sheet'], '0.00 0 0 -2 0')
        self.assertEqual(f1['sheet'], '54.40 3 3 -2 0')       # the cuirass's hit slot, heavy
        self.assertEqual(f2['sheet'], '%.2f 3 0 -2 0' % (0.3 * (unarmored - 20 * 68 / 30)))

    def test_the_skaal_hunters_axe(self):
        self.assertEqual(self.items('bryngrim.axe')['bm huntsman war axe'], (1, 0, 0))
        slots, f = self.slots('bryngrim.axe')
        self.assertNotIn(16, slots)
        self.assertEqual((slots[1], slots[2]), ('bm bear cuirass', 'bm bear greaves'))
        self.assertEqual(self.items('toralf.axe')['bm huntsman war axe'], (1, 0, 0))
        slots, f2 = self.slots('toralf.armour')
        self.assertEqual((slots[16], slots[1], slots[2]), ('bm huntsman war axe', 'bm bear cuirass', 'bm bear greaves'))
        # Medium Armor 88: each bear piece 15 x 88 / 30 = 44 against the unarmoured rating (Unarmored 44: 12.58), the
        # cuirass 0.3 and the greaves 0.1 of it, both medium (their shoes are no armour: the sheet's own there)
        for fields in (f, f2):
            self.assertEqual(fields['sheet'], '%.2f 33 22 -2 0' % (0.4 * (44 - (0.1 * 44) * (0.065 * 44))))

    def test_falura_by_value_and_what_is_taken(self):
        slots, _ = self.slots('falura.dressed')
        self.assertEqual((slots[8], slots[10], slots[7]), ('exquisite_shirt_01', 'exquisite_skirt_01', 'exquisite_shoes_01'))
        self.assertEqual(self.items('falura.dressed')['common_shirt_02'], (1, 0, 0))
        slots, _ = self.slots('falura.shirtless')
        self.assertNotIn(8, slots)        # her own shirt is not put on again
        # the order of what she was given kept: the skirt, then the shoes
        given = [k.split('=')[0] for k in self.out['falura.shirtless'].split('|')[1:]]
        self.assertEqual(given, ['common_skirt_02', 'common_shirt_02', 'exquisite_skirt_01', 'exquisite_shoes_01'])

    def test_severia_keeps_her_helmet(self):
        slots, _ = self.slots('severia.fur')
        self.assertEqual(slots[0], 'imperial helmet armor')
        self.assertEqual(self.items('severia.fur')['fur_colovian_helm_white'], (1, 0, 0))

    def test_uvoos_crosier(self):
        # her start set (her robe and shoes); the weapons given are carried, not taken up
        self.assertEqual(self.worn('uvoo.weapons'), ['common_shoes_02', 'expensive_robe_02_a'])
        self.assertEqual((self.items('uvoo.weapons')['crosierstllothis'], self.items('uvoo.weapons')['cleaverstfelms']),
                         ((1, 0, 0), (1, 0, 0)))
        slots, _ = self.slots('uvoo.shirt')
        self.assertEqual((slots[16], slots[8], slots[11]), ('crosierstllothis', 'expensive_shirt_hair', 'expensive_robe_02_a'))
        slots, _ = self.slots('uvoo.taken')
        self.assertNotIn(16, slots)
        self.assertEqual(self.items('uvoo.taken')['cleaverstfelms'], (1, 0, 0))

    def test_a_beast_race(self):
        slots, _ = self.slots('beast.dressed')
        self.assertEqual(slots.get(0), 'imperial helmet armor')   # over the hair only (INDX 1), not the head (0)
        self.assertNotIn(7, slots)
        self.assertEqual(self.items('beast.dressed')['imperial boots'], (1, 0, 0))
        self.assertEqual(self.items('beast.dressed')['common_shoes_03'], (1, 0, 0))

    def test_a_bound_helm_and_its_end(self):
        slots, f = self.slots('severia.bound')
        self.assertEqual(slots[0], 'imperial helmet armor')       # the record's set; the bound helm over it
        self.assertEqual(self.items('severia.bound')['bound_helm'], (1, 1, 1))
        self.assertEqual(self.items('severia.bound')['imperial helmet armor'], (1, 0, 0))
        # her sheet: the helm slot 0.1 x (the bound helm's own 75, it weighs nothing: light) less her helmet's 16 x
        # Heavy Armor 71 / 30
        self.assertEqual(f['sheet'], '%.2f c 4 -2 0' % (0.1 * (75 - 16 * 71 / 30)))
        # at its end her set is put on again: her own helmet back, the set her start set (no record)
        self.assertEqual(self.items('severia.unbound')['imperial helmet armor'], (1, 1, 1))
        self.assertEqual(self.slots('severia.unbound')[1]['record'], '0')
        self.assertEqual(self.slots('severia.unbound')[1]['sheet'], '0.00 0 0 -2 0')

    def test_a_traders_worn_copy_stays(self):
        _slots, f = self.slots('trader.three')
        self.assertEqual(self.items('trader.three')['exquisite_shirt_01'], (3, 1, 1))
        # one worn copy of three: the other two are offered (mwgui/tradeitemmodel.cpp leaves the worn one out)
        self.assertEqual(f['copies'].split()[list(self.items('trader.three')).index('exquisite_shirt_01')], '1')
        self.assertEqual(self.out['trader.sold'], 'trader.sold 2')
        self.assertEqual(self.items('trader.one')['exquisite_shirt_01'], (1, 1, 1))

    def test_a_worn_piece_the_player_takes_is_replaced(self):
        # OpenMW 0.53 inventorystore.cpp remove 588-598 with equipReplacement (mwgui/inventoryitemmodel.cpp removeItem)
        slots, _ = self.slots('share.given')
        self.assertEqual(slots[8], 'exquisite_shirt_01')
        self.assertEqual(self.out['share.took'], 'share.took 1')
        slots, _ = self.slots('share.taken')
        self.assertEqual(slots[8], 'common_shirt_02')
        self.assertEqual(self.items('share.taken')['common_shirt_02'], (1, 1, 1))

    def test_a_saved_game_keeps_every_set(self):
        self.assertEqual(self.save[:5], b'AWAR\x03')
        self.assertEqual(self.out['saved'].split()[2:], ['version', '3'])
        self.assertEqual(self.out['loaded'], 'loaded 1')
        for tag in ('fargoth.ring', 'varus.off', 'toralf.armour', 'falura.shirtless', 'uvoo.taken', 'beast.dressed',
                    'severia.unbound', 'trader.one'):
            for half in ('', '+'):
                self.assertEqual(self.out['L.' + tag + half], 'L.' + self.out[tag + half], tag)

    def test_a_saved_game_of_the_build_before_loads_as_it_was(self):
        # the persons carry what they carried in that build, item for item and count for count, and wear their start
        # set of what each still carries (no worn record), a bound item over it; the fixture names the rows of this
        # table. Since the start set is the original's autoEquip (v0.0.74), a piece of clothing of it is worn where
        # that build's start set (the fight sheet's pieces) left it in the pack; nothing else differs.
        self.assertEqual(bytes.fromhex(OLD_SAVE)[:5], b'AWAR\x01')
        t = self.prog.actors
        person = dict((tag, step[2]) for step, tag in zip(
            [s for s in OLD_SAVE_STEPS if s[0] == 'get'], [s[1] for s in OLD_SAVE_STEPS if s[0] == 'show']))
        tmp = Path(tempfile.mkdtemp(prefix='aw-oldsave-'))
        try:
            (tmp / 'old.save').write_bytes(bytes.fromhex(OLD_SAVE))
            script = worn_script(self.prog, [('bound',), ('load', str(tmp / 'old.save'))] +
                                 [s for s in OLD_SAVE_STEPS if s[0] in ('get', 'show')])
            out = worn_run(tmp, ROOT / 'engine/aga/src', self.raw, script)
            self.assertEqual(out['loaded'], 'loaded 1')
            for tag, line in OLD_SAVE_SHOWN.items():
                self.assertTrue(out[tag + '+'].startswith(tag + '+|record 0'), tag)
                row = t.rows[t.index[person[tag]]]
                ident_of = {r: i for i, r in t.item_index.items()}
                start = {ident_of[i] for i, _c, fl in t.inventory[row['inv_first']:row['inv_first'] + row['inv_count']]
                         if fl & INV_EQUIPPED}
                was = [k.split('=') for k in line.split('|')[1:]]
                now = [k.split('=') for k in out[tag].split('|')[1:]]
                self.assertEqual([(i, w.split('/')[0]) for i, w in was], [(i, w.split('/')[0]) for i, w in now], tag)
                for (ident, w), (_i, n) in zip(was, now):
                    if w != n:
                        self.assertEqual((w[2:], n[2:]), ('0/0', '1/1'), (tag, ident))
                        self.assertIn(ident, start, (tag, ident))
                        self.assertEqual(t.items[t.item_index[ident]]['kind'], ITEM_CLOTHING, (tag, ident))
            # Fargoth: his clothes and his ring, the ring Keley's in his pack as that build left it
            slots, _ = self.slots('old.fargoth', out)
            self.assertEqual(slots, {7: 'common_shoes_04', 8: 'common_shirt_04', 9: 'common_pants_04', 12: 'common_ring_04'})
            # Varus: his own cuirass taken in that game stays off, the Lord's Mail in his pack
            slots, _ = self.slots('old.varus', out)
            self.assertNotIn(1, slots)
            self.assertEqual(out['old.varus'].split('|')[-1], 'lords_cuirass_unique=1/0/0')
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_the_rule_and_the_builder_agree(self):
        # every person's start set, as the builder wrote it, is the set the engine's own rule chooses from its list
        # (AW_ActorAutoSlots; tools/mwscript/actors.py start_slots_of); and the sheet's pieces equal the start set's
        # armour here (no person of these is apart)
        t = self.prog.actors
        people = [ident for ident, *_rest in WORN_PERSONS]
        steps = []
        for n, ident in enumerate(people):
            steps += [('get', 300 + n, ident), ('show', 'rule%d' % n), ('auto', 'auto%d' % n)]
        tmp = Path(tempfile.mkdtemp(prefix='aw-rule-'))
        try:
            out = worn_run(tmp, ROOT / 'engine/aga/src', self.raw, worn_script(self.prog, steps))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        for n, ident in enumerate(people):
            start, _ = self.slots('rule%d' % n, out)
            rule = out['auto%d' % n].split('|')[1:]
            self.assertEqual(rule[0], 'apart 0', ident)
            self.assertEqual({int(k.split('=')[0]): k.split('=', 1)[1].casefold() for k in rule[1:]}, start, ident)
            row = t.rows[t.index[ident]]
            ident_of = {r: i for i, r in t.item_index.items()}
            built = t.start_set(row)
            self.assertEqual({s: ident_of[i] for i, slots in built.items() for s in slots}, start, ident)


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class MerchantWornTests(unittest.TestCase):
    """MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74): a merchant wears its start set by the original's autoEquip (OpenMW 0.53
    mwclass/npc.cpp 383-389), its stock included, and never offers what it wears (mwgui/tradeitemmodel.cpp update
    197-203). Before, a person's start set was its fight sheet's pieces only, so Milie Hastien wore no clothes and offered
    the trousers she now wears."""

    @classmethod
    def setUpClass(cls):
        cls.prog, cls.raw, _ = build(merchant_bytes(), base=False)
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-merchant-'))
        cls.out = worn_run(cls.tmp, ROOT / 'engine/aga/src', cls.raw, worn_script(cls.prog, (
            ('get', 201, 'milie hastien'), ('show', 'milie.start'), ('auto', 'milie.rule'),
            ('spare', 'extravagant_pants_02', 1, 'milie.sold02'), ('show', 'milie.after'))))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_her_list_as_the_table_holds_it(self):
        t = self.prog.actors
        row = t.rows[t.index['milie hastien']]
        ident_of = {r: i for i, r in t.item_index.items()}
        flags = {ident_of[i]: fl for i, _c, fl in t.inventory[row['inv_first']:row['inv_first'] + row['inv_count']]}
        self.assertEqual(flags['extravagant_pants_01'], INV_RESTOCKS | INV_EQUIPPED)
        self.assertEqual(flags['extravagant_pants_02'], INV_RESTOCKS)
        self.assertFalse(any(fl & INV_SHEET for fl in flags.values()))   # no weapon, no armour: an empty sheet

    def test_she_wears_her_clothes_and_the_first_trousers_of_her_stock(self):
        line = self.out['milie.start+'].split('|')[1:]
        slots = {int(k.split('=')[0]): k.split('=', 1)[1] for k in line if k[0].isdigit()}
        self.assertEqual(slots, {7: 'exquisite_shoes_01', 8: 'exquisite_shirt_01', 9: 'extravagant_pants_01',
                                 10: 'exquisite_skirt_01', 12: 'exquisite_ring_01', 15: 'exquisite_belt_01'})
        self.assertIn('record 0', line)
        self.assertEqual(self.out['milie.rule'].split('|', 1)[1],
                         'apart 0|7=exquisite_shoes_01|8=exquisite_shirt_01|9=extravagant_pants_01'
                         '|10=exquisite_skirt_01|12=exquisite_ring_01|15=exquisite_belt_01')

    def test_her_barter_offers_what_she_does_not_wear(self):
        # the barter list (aw_mwhost.c AW_MwscriptStock) offers each item's count less its worn copies (the copies
        # field): her worn trousers are not offered, the second pair is, and its sale leaves her dressed
        items = [k.split('=')[0] for k in self.out['milie.start'].split('|')[1:]]
        counts = dict(k.split('=') for k in self.out['milie.start'].split('|')[1:])
        copies = dict(zip(items, self.out['milie.start+'].split('|copies ')[1].split()))
        offered = {i: int(counts[i].split('/')[0]) - int(copies[i]) for i in items}
        self.assertEqual((offered['extravagant_pants_01'], offered['extravagant_pants_02']), (0, 1))
        self.assertEqual((offered['exquisite_shirt_01'], offered['extravagant_shirt_01']), (0, 1))
        self.assertEqual(sum(1 for i in items if offered[i] == 0), 6)     # the six pieces she wears
        self.assertEqual(self.out['milie.sold02'], 'milie.sold02 1')
        after = dict(k.split('=') for k in self.out['milie.after'].split('|')[1:])
        self.assertEqual(after['extravagant_pants_01'], '1/1/1')
        self.assertNotIn('extravagant_pants_02', after)


if __name__ == '__main__':
    unittest.main()
