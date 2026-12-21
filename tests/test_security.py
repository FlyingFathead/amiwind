# SPDX-License-Identifier: GPL-3.0-only
"""Locks and the tools used on them (LOCKPICK-OPEN-67, LOCKED-CONTAINERS-NEVER-OPEN-67; docs/GAME_FORMULAS.md "Crime,
sneaking, locks and detection"): the rules in host C against numbers worked out from the original's (OpenMW 0.53
mwmechanics/security.cpp, spelleffects.cpp), the engine side on stand-ins (aw_security.c: the pick on the lock of the
focus, the use spent, the crime, the Open and Lock spells, LockedChest), the catalogue's tool rows and
security/settings.txt from a synthetic master (tools/prepare_security.py), and the source contracts that wire the pick
into the strike, the spells into Touch and the sound into the locked container."""
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
for p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):   # src first (TEST-WORKER-SYSPATH-32)
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import test_aga_native_source as native  # noqa: E402


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def record(kind, fields):
    data = b''.join(k.encode() + struct.pack('<I', len(v)) + v for k, v in fields)
    return kind.encode() + struct.pack('<III', len(data), 0, 0) + data


def text(value):
    return value.encode() + b'\0'


def gmst(name, value):
    if name[0] == 'f':
        return record('GMST', [('NAME', text(name)), ('FLTV', struct.pack('<f', value))])
    return record('GMST', [('NAME', text(name)), ('STRV', value.encode('cp1252'))])


def master():
    """A lockpick, a probe, a repair hammer and a plain Misc item (the records' own layouts: LKDT and PBDT weight,
    value, quality, uses; RIDT weight, value, uses, quality), and some of the game settings."""
    raw = record('LOCK', [('NAME', text('pick_test')), ('FNAM', text('Test Lockpick')),
                          ('LKDT', struct.pack('<fifi', .25, 6, 1.25, 25))])
    raw += record('PROB', [('NAME', text('probe_test')), ('FNAM', text('Test Probe')),
                           ('PBDT', struct.pack('<fifi', .25, 6, 1.5, 20))])
    raw += record('REPA', [('NAME', text('hammer_test')), ('FNAM', text('Test Hammer')),
                           ('RIDT', struct.pack('<fiif', 2., 10, 15, 1.3))])
    raw += record('MISC', [('NAME', text('misc_test')), ('MCDT', struct.pack('<fii', .1, 1, 0))])
    for name, value in (('fPickLockMult', -1.), ('fTrapCostMult', 0.), ('fRepairAmountMult', 3.),
                        ('sLockSuccess', 'Lock pick success!'), ('sLockFail', 'Lock pick failed.')):
        raw += gmst(name, value)
    return raw


def build(tmp):
    import prepare_inventory as inv
    base = Path(tmp)
    (base / 'Morrowind.esm').write_bytes(master())
    with patch.object(inv, 'resolve_data_files', return_value=base):
        report = inv.prepare(base, base / 'id1', palette=b'\0' * 768, models=False)
    return base / 'id1', report


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class SecurityNativeTests(unittest.TestCase):
    def test_rules_pick_probe_open_lock_trespass_uses(self):
        native.NativeSourceTests().compile_run('aga_security_test.c', [SRC / 'aw_security_rules.c'], cflags=UBSAN)

    def test_engine_pick_on_the_focus_lock_spells_and_the_locked_chest(self):
        native.NativeSourceTests().compile_run('aga_security_glue_test.c',
                                               [SRC / 'aw_security.c', SRC / 'aw_security_rules.c'], cflags=UBSAN)

    # GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74: the same two fixtures as an emulator's JIT FPU runs the 68040 code
    # (FS-UAE 3.1.66 jit/compemu_fpp.cpp: FSADD and FSMUL rounded to single only with fpu_strict, off by default): x87
    # extended precision with the steps kept in registers. The chances near 0 must still be the original's single
    # precision ones; the rules before each step was rounded gave a roll at exactly 0 and a step below it here.
    def test_rules_and_the_pick_near_0_in_extended_precision(self):
        machine = subprocess.run(['cc', '-dumpmachine'], capture_output=True, text=True).stdout
        if not re.match(r'(x86_64|i[3-6]86)-', machine):
            self.skipTest('x87 extended precision needs an x86 host compiler, not %s' % machine.strip())
        x87 = ['-O1', '-mfpmath=387', '-fexcess-precision=fast', *UBSAN]
        tests = native.NativeSourceTests()
        tests.compile_run('aga_security_test.c', [SRC / 'aw_security_rules.c'], defines=('AW_TEST_X87=1',), cflags=x87)
        tests.compile_run('aga_security_glue_test.c', [SRC / 'aw_security.c', SRC / 'aw_security_rules.c'],
                          defines=('AW_TEST_X87=1',), cflags=x87)


class SecurityBuilderTests(unittest.TestCase):
    def test_tool_numbers_from_the_records_layouts(self):
        import prepare_security as sec
        self.assertEqual(sec.tool_numbers('LOCK', struct.pack('<fifi', .25, 6, 1.25, 25)), (0, 25, 1.25))
        self.assertEqual(sec.tool_numbers('PROB', struct.pack('<fifi', .25, 6, 1.5, 20)), (1, 20, 1.5))
        self.assertEqual(sec.tool_numbers('REPA', struct.pack('<fiif', 2., 10, 15, 1.25)), (2, 15, 1.25))
        self.assertIsNone(sec.tool_numbers('MISC', struct.pack('<fii', .1, 1, 0) + b'\0' * 4))
        self.assertIsNone(sec.tool_numbers('LOCK', b'\0' * 12))
        self.assertEqual(sec.tool_numbers('LOCK', struct.pack('<fifi', .25, 6, 1., 0))[1], 1)   # at least one use
        with self.assertRaises(ValueError):
            sec.tool_numbers('LOCK', struct.pack('<fifi', .25, 6, 0., 25))

    def test_the_catalogue_rows_and_the_settings_file(self):
        import prepare_security as sec
        with tempfile.TemporaryDirectory() as tmp:
            id1, report = build(tmp)
            items = (id1 / 'inventory/items.awi').read_bytes()
            settings = (id1 / sec.PATH).read_text(encoding='cp1252')
        rows = {items[8 + i * 512:8 + i * 512 + 64].split(b'\0')[0].decode(): items[8 + i * 512:8 + (i + 1) * 512]
                for i in range(struct.unpack_from('<I', items, 4)[0])}
        def numbers(ident):
            row = rows[ident]
            category, subtype, _, _, slots, flags = struct.unpack_from('<iiifII', row, 160)
            health, armor = struct.unpack_from('<ff', row, 480)
            return category, subtype, slots, flags, health, round(armor, 4)
        # the lockpick: a tool (512), held in the right hand (slot 16: equip 1, supported 4), 25 uses, quality 1.25
        self.assertEqual(numbers('pick_test'), (7, 0, 1 << 16, 512 | 1 | 4, 25., 1.25))
        # the probe: held in the right hand as the pick (TRAPS-WHEN-OPENED-63); the hammer: a tool, not held
        self.assertEqual(numbers('probe_test'), (7, 1, 1 << 16, 512 | 1 | 4, 20., 1.5))
        self.assertEqual(numbers('hammer_test'), (7, 2, 0, 512, 15., 1.3))
        self.assertEqual(numbers('misc_test'), (7, -1, 0, 0, 0., 0.))
        self.assertTrue(settings.startswith(sec.FORMAT + '\n'))
        self.assertIn('set fPickLockMult -1\n', settings)
        self.assertIn('text sLockSuccess Lock pick success!\n', settings)
        # the synthetic master has no archive: the sounds are held, named in the report, and the file still written
        self.assertNotIn('sound ', settings)
        self.assertIn('sound open', report['security']['held'])
        self.assertEqual(report['security']['tools'], {'LOCK': 1, 'PROB': 1, 'REPA': 1})
        self.assertIn('sLockImpossible', report['security']['missing_texts'])

    def test_the_image_step_writes_it_beside_the_catalogue(self):
        source = (ROOT / 'tools/prepare_inventory.py').read_text(encoding='utf-8')
        self.assertIn("report['security']=prepare_security(data,id1,items)", source)


class SecuritySourceContracts(unittest.TestCase):
    def test_the_pick_takes_the_strike_and_never_strikes(self):
        combat = code('aw_combat.c')
        strike = combat[combat.index('static void player_strike(edict_t *p)'):]
        strike = strike[:strike.index('\n}\n')]
        # after the ranged refusal, before any target is looked for
        self.assertLess(strike.index('aw_combat_player_ranged()'), strike.index('aw_combat_player_tool()'))
        # the target by the hit mode (PLAYER-MELEE-MISSES-LOW-CREATURE-73: melee_target asks the column, the ray, the cone)
        self.assertLess(strike.index('aw_combat_player_tool()'), strike.index('t=melee_target(p,reach,&gap);'))
        self.assertIn('aw_combat_player_tool=tool_strike', code('aw_security.c'))

    def test_touch_open_and_the_locked_chest_are_wired(self):
        cast = code('aw_cast.c')
        touch = cast[cast.index('static void touch_effects('):]
        touch = touch[:touch.index('\n}\n')]
        self.assertIn('if(!t && aw_cast_touch_lock && aw_cast_touch_lock(e,n))', touch)
        inventory = code('aw_inventory.c')
        opened = inventory[inventory.index('static int container_open(focus_row_t *row)'):]
        self.assertIn('aw_container_locked(at)', opened[:opened.index('\n}\n')])
        security = code('aw_security.c')
        self.assertIn('aw_cast_touch_lock=touch_lock', security)
        self.assertIn('aw_container_locked=container_locked', security)

    def test_a_target_bolt_lands_open_and_lock_on_the_lock_in_its_line(self):
        # OPEN-SPELL-TARGET-BOLT-LOCKS-70 (OpenMW 0.53 spelleffects.cpp 1269-1322 on the object a bolt hits): the player's
        # bolt (a spell or a magic item's use) asks for the first lock along its line as it leaves, within its flight
        cast = code('aw_cast.c')
        launch = cast[cast.index('static void launch_effects('):]
        launch = launch[:launch.index('\n}\n')]
        self.assertIn('aw_cast_bolt_lock(i,bolts[i].e,bolts[i].n,BOLT_SPEED_DEFAULT*SCALE*BOLT_SECONDS,&d)', launch)
        self.assertIn('bolts[i].lock=1;bolts[i].lock_dist=d;', launch)
        # in flight it lands there when it gets there (or stops just short: the lock's collision), the nearer of the
        # aimed actor and the lock first; the area at that point
        flight = cast[cast.index('static void bolts_frame(float dt){'):]
        flight = flight[:flight.index('\n}\n')]
        self.assertIn('int lock=b->lock && AW_SecurityBoltReaches(b->flown,step,tr.fraction<1 || tr.allsolid,b->lock_dist);',
                      flight)
        self.assertIn('if(actor && lock){if(b->lock_dist<b->target_dist)actor=0;else lock=0;}', flight)
        self.assertIn('if(aw_cast_bolt_lock_land && aw_cast_bolt_lock_land((int)(b-bolts),b->e,b->n))landed++;', flight)
        self.assertIn('area_land(b,at,NULL);', flight)
        # an actor's bolt is aimed at its target only (no lock); no bolt outlives New Game
        actor = cast[cast.index('int AW_CastActorRelease('):]
        self.assertNotIn('aw_cast_bolt_lock', actor[:actor.index('\n}\n')])
        reset = cast[cast.index('static void ready_reset(int new_game)'):]
        self.assertIn('memset(bolts,0,sizeof(bolts));', reset[:reset.index('\n')+120])
        # one kept lock for each bolt in flight
        security = code('aw_security.c')
        self.assertEqual(re.search(r'#define BOLTS (\d+)', cast).group(1),
                         re.search(r'#define BOLT_LOCKS (\d+)', security).group(1))
        self.assertIn('aw_cast_bolt_lock=bolt_aim;aw_cast_bolt_lock_land=bolt_reached;', security)
        # each kind asked along the longer line by its own ray test, the use's own reach kept for the crosshair
        hinged = code('aw_hinged_door.c')
        # TELEKINESIS-EFFECT-73: the use's own reach and what Telekinesis adds (0 without it; tests/test_telekinesis.py)
        self.assertIn('static hd_door_t *aimed(void){return aimed_in(HD_REACH+use_extra);}', hinged)
        self.assertIn('hd_door_t *d=aimed_in(reach);', hinged)
        scene = code('aw_scene.c')
        self.assertIn('float closest;int best=door_along(USE_DOOR_REACH+use_extra,USE_DOOR_REACH,&closest);', scene)
        self.assertIn('#define USE_DOOR_REACH 56.0f', scene)
        self.assertIn('if((i=door_along(reach,reach,&closest))<0 || !links[i].reference)return 0;', scene)
        inventory = code('aw_inventory.c')
        self.assertIn("placed_reach=reach;placed_only='C';i=placed_target();placed_reach=0;placed_only=0;", inventory)
        self.assertIn('float reach=placed_reach>0?placed_reach:AW_ActivateDistance()', inventory)

    def test_repair_tool_use_and_the_shared_repair_list(self):
        # REPAIR-WITH-TOOLS-70: the repair tool's use goes through the inventory's hooks the alchemy sets first (its
        # init runs before the doors' init, which starts the security part), and the window's Use of it is a Use
        debug = code('aw_debug.c')
        self.assertLess(debug.index('AW_AlchemyInit();'), debug.index('AW_HingedDoorInit();'))
        security = code('aw_security.c')
        for hook in ('use_before=aw_inventory_use;aw_inventory_use=inventory_use;',
                     'worldui_use_before=aw_worldui_use;aw_worldui_use=worldui_use;',
                     'window_open_before=aw_worldui_alchemy_open;aw_worldui_alchemy_open=window_open;',
                     'command_before=aw_inventory_command;aw_inventory_command=inventory_command;'):
            self.assertIn(hook, security)
        header = code('aw_inventory.h')
        usable = header[header.index('#define AW_INV_USABLE_KIND(it)'):]
        self.assertIn('(it)->tool_kind==AW_TOOL_REPAIR', usable[:400])
        # a repair tool opens its window, it is not drunk: the count box is for potions and ingredients only
        self.assertIn('(item->alchemy_kind==AW_ALCHEMY_POTION || item->alchemy_kind==AW_ALCHEMY_INGREDIENT)',
                      code('aw_worldui.c'))
        # REPAIR-WORN-COPY-NOT-LISTED-70: one list for the merchant's Repair and the tools': a worn copy of its own is
        # its own row (its slot), read and mended as that copy
        host = code('aw_mwhost.c')
        listed = host[host.index('int AW_MwscriptRepairables('):]
        listed = listed[:listed.index('\n}\n')]
        self.assertIn('AW_InventorySlotCondition(&aw_state,s)', listed)
        self.assertIn('out[k].row=s;', listed)
        # REPAIR-ROW-CONDITION-POINT-LOST-73: both readings in whole points, rounded as the information shows them (a cut
        # of the float share listed 1800/2000 as 1799 and lost the point a repair added); never the cut again
        self.assertIn('now=AW_InventoryConditionPoints(AW_InventorySlotCondition(&aw_state,s),it.health);', listed)
        self.assertIn('now=AW_InventoryConditionPoints(AW_InventoryCondition(v->id),it.health);', listed)
        self.assertNotIn('*it.health);', listed)
        self.assertIn('AW_InventorySlotSetCondition(&aw_state,row,share)', host)
        self.assertIn('AW_MwscriptMendCopy(wares[k].id,wares[k].row,1)', code('aw_dialwin.c'))

    def test_the_repair_amount_rounds_each_step_as_the_original(self):
        # REPAIR-AMOUNT-EXTENDED-PRECISION-75: fRepairAmountMult x quality, then x the roll, each step a float (OpenMW 0.53
        # mwmechanics/repair.cpp 57), through single() as the chances beside it (GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74).
        # The numbers are tests/aga_security_test.c's (every tool of the masters at every roll); this host's x87 build
        # cannot show the old cut, as it turns a float into a whole number through a single-precision store, which rounds
        # first; the emulator's JIT FPU keeps the product in its register, so 3 x 1.3 x 10 came out 38, not 39
        rules = code('aw_security_rules.c')
        amount = rules[rules.index('int AW_SecurityRepairAmount('):]
        amount = amount[:amount.index('\n}\n')]
        self.assertIn('float y=single(single(s->repair_amount_mult*quality)*(float)roll);', amount)

    def test_a_mend_gives_the_fight_sheet_the_repaired_gear(self):
        # REPAIR-HELD-GEAR-UNDONE-BY-FIGHT-SHEET-75: the player's fight sheet holds the weapon's and the shield's condition
        # while it is kept (a fight, a weapon readied, fatigue below full) and writes them back into the worn copies before
        # every swing's wear, change of gear and save (AW_CombatEquipmentStore, aw_inventory.c inv_store). A mend, the
        # tools' and the merchant's alike (both go through AW_MwscriptMendCopy), reads the gear into the sheet at once;
        # before, it did not, so the sheet's old condition undid the repair. No store before the mend: a store could make
        # a plain worn copy its own instance ahead of a mend of the kind's copies
        store = code('aw_inventory.c')
        store = store[store.index('static void inv_store(const aw_fighter_t *sheet){'):]
        store = store[:store.index('\n}\n')]
        self.assertIn('current=kind?sheet->shield_health:sheet->weapon_health;', store)
        self.assertIn('AW_InventorySlotSetCondition(&aw_state,slot,value);', store)
        host = code('aw_mwhost.c')
        mend = host[host.index('int AW_MwscriptMendCopy(const char *id,int row,float share){'):]
        mend = mend[:mend.index('\n}\n')]
        self.assertLess(mend.index('AW_InventorySlotSetCondition(&aw_state,row,share)'),
                        mend.index('if(ok)AW_CombatEquipmentChanged();'))
        self.assertLess(mend.index('AW_InventorySetCondition(id,share)'), mend.index('if(ok)AW_CombatEquipmentChanged();'))
        self.assertNotIn('AW_CombatEquipmentStore', mend)
        self.assertIn('AW_MwscriptMendCopy(x->ware.id,x->ware.row,(float)points/(float)x->max);', code('aw_security.c'))
        self.assertIn('AW_MwscriptMendCopy(wares[k].id,wares[k].row,1)', code('aw_dialwin.c'))
        self.assertNotIn('AW_InventorySlotSetCondition', code('aw_dialwin.c'))   # the merchant's one way
        # the sheet's refresh takes the condition and the rating from the inventory again
        combat = code('aw_combat.c')
        changed = combat[combat.index('void AW_CombatEquipmentChanged(void) {'):]
        changed = changed[:changed.index('\n}\n')]
        self.assertIn('you.weapon_health=changed.weapon_health;', changed)
        self.assertIn('you.shield_health=changed.shield_health;', changed)
        self.assertIn('you.armor=changed.armor;', changed)

    def test_the_repair_window_stays_and_each_try_asks_for_its_sound(self):
        # GEAR-DURABILITY-REPAIR-PLAY-73: the window stays open between tries (one try per click; before, the list closed
        # and was opened again a frame later through the console, so a quick second click fell on the world), with the
        # line of what decides a try under the rows
        security = code('aw_security.c')
        opened = security[security.index('static int repair_open(const char *id){'):]
        opened = opened[:opened.index('\n}\n')]
        self.assertIn('s.detail=repair_detail;s.stays=1;', opened)
        chosen = security[security.index('static void repair_chosen(void *ctx,int row){'):]
        chosen = chosen[:chosen.index('\n}\n')]
        self.assertNotIn('Cbuf_AddText', chosen)
        self.assertIn('AW_ListBoxRows(repair_count);', chosen)
        self.assertIn('else{AW_ListBoxRows(0);return;}', chosen)
        listbox = code('aw_listbox.c')
        choose = listbox[listbox.index('static int choose(void){'):]
        self.assertIn('return spec.stays && active && box.count>0;', choose[:choose.index('\n}\n')])
        # each action asks for its own sound key, and the image step maps each key to the game's sound record
        # (OpenMW 0.53 mwmechanics/repair.cpp 75 and 80: Repair, Repair Fail; 107 and mwgui/repair.cpp 66: Item Repair Up)
        self.assertIn('repaired++;ui_sound(S_REPAIR);say(T_REPAIR_SUCCESS);', chosen)
        self.assertIn('}else{ui_sound(S_REPAIR_FAIL);say(T_REPAIR_FAILED);}', chosen)
        self.assertIn('AW_InventorySetCondition(tool.id,1);ui_sound(S_REPAIR_UP);', chosen)
        # one line with its return: the sound map's anchor (config/sound-parity.json plays_at) names it so
        self.assertIn('ui_sound(S_REPAIR_UP);return 1;', opened)
        self.assertIn('static const char *const sound_keys[S_COUNT]={"open","open_fail","disarm","disarm_fail",'
                      '"locked_chest","repair",\n    "repair_fail","repair_up"};', security)
        import prepare_security as sec
        sounds = dict(sec.SOUNDS)
        self.assertEqual((sounds['repair'], sounds['repair_fail'], sounds['repair_up']),
                         ('Repair', 'Repair Fail', 'Item Repair Up'))

    def test_started_with_the_doors_and_built(self):
        self.assertIn('AW_SecurityInit();', code('aw_hinged_door.c'))
        makefile = (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_security_rules.c aw_security.c', makefile)
        files = (ROOT / 'tools/release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_security.c', 'engine/aga/src/aw_security.h', 'engine/aga/src/aw_security_rules.c',
                     'tools/prepare_security.py', 'tests/aga_security_test.c', 'tests/aga_security_glue_test.c'):
            self.assertIn('"%s"' % name, files)


if __name__ == '__main__':
    unittest.main()
