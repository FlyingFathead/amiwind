# SPDX-License-Identifier: GPL-3.0-only
"""ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69 and CORPSE-WEAPON-GONE-AFTER-FIGHT-69 (v0.0.72): what an actor holds follows
its record, and a body keeps what it died holding.

The original draws what the inventory's two slots hold, every time they change (OpenMW 0.51 apps/openmw/mwrender/
npcanimation.cpp updateParts, showWeapons, showCarriedLeft), so a weapon taken from a body leaves its hand at once; and
a dead actor shows its weapon only when it died with it drawn (mwmechanics/weapontype.cpp getActiveWeapon 17-47,
character.cpp 922-943), until it is taken (read, not copied). Before v0.0.72 an actor's held set was chosen at its spawn
and kept until its fight ended: a body went on drawing the sword the player had taken from it, and the set a fighter
died holding went with its fight slot and was not drawn again when its place was loaded.

Native: the pure rule (tests/aga_items_taken_test.c on aw_items.c) and the record side (aw_actorstate.c: the held rows,
the change hook, the died-armed flag through a save) on the small synthetic table of tests/test_actor_held_model.py;
wiring: the engine's shows, hides, deaths, slot releases and lays read in the source. No game data in the repo."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

import test_aga_native_source as native  # noqa: E402
import test_actor_held_model as held  # noqa: E402
from mwscript import awms  # noqa: E402
from mwscript import actors  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def body(text, head):
    start = text.index(head)
    return text[start:text.index('\n}\n', start)]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class OwnRuleNativeTests(unittest.TestCase):
    def test_a_body_stripped_of_its_weapon_holds_its_shield_only(self):
        # the sword taken: the weapon leaves the hand, the shield stays; a second sword keeps it there; a put-back shows
        # again; taken before the place was loaded again: gone from the spawn; nothing known: everything shows
        native.NativeSourceTests().compile_run('aga_items_taken_test.c', [SRC / 'aw_items.c'],
                                               defines=('AW_ITEMS_HOST_TEST',), cflags=UBSAN)


RECORD_HARNESS = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_actorstate.h"
static unsigned char *file;static long size;
static int rd(void *c,uint32_t off,void *out,uint32_t n){(void)c;if(off+n>(uint32_t)size)return 1;memcpy(out,file+off,n);return 0;}
static int calls,last_item;static const aw_actor_t *last_a;
static void changed(const aw_actor_t *a,int item){calls++;last_item=item;last_a=a;}
static unsigned char saved[65536];
int main(int argc,char **argv){
    FILE *f=fopen(argv[1],"rb");aw_actorstate_io_t io={rd,NULL};int rows[2],got,row,n;aw_actor_t *a;
    if(!f)return 2;
    fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);file=malloc(size);
    if(fread(file,1,size,f)!=(size_t)size)return 2;
    fclose(f);
    if(!AW_ActorStateOpen(file,(uint32_t)size,&io))return 3;
    row=AW_ActorFind(argv[2]);
    got=AW_ActorHeldRows(row,rows);printf("rows %d %d %d\n",got,rows[0],rows[1]);
    a=AW_ActorGet(1234,row,1);if(!a)return 4;
    aw_actor_item_changed=changed;
    printf("have %d %d\n",AW_ActorItemCount(a,rows[0]),rows[1]>=0?AW_ActorItemCount(a,rows[1]):-1);
    n=AW_ActorRemoveItem(a,rows[0],1);
    printf("take %d calls %d item %d same %d left %d\n",n,calls,last_item,last_a==a,AW_ActorItemCount(a,rows[0]));
    n=AW_ActorRemoveItem(a,rows[0],1);printf("again %d calls %d\n",n,calls);
    n=AW_ActorAddItem(a,rows[0],1);printf("back %d calls %d left %d\n",n,calls,AW_ActorItemCount(a,rows[0]));
    aw_actor_item_changed=NULL;
    a->flags|=AWL_DIED_ARMED|AWL_DEAD;AW_ActorMarkChanged(a);
    n=AW_ActorStateExportRecords(saved,(int)sizeof(saved));
    AW_ActorStateClose();
    if(!AW_ActorStateOpen(file,(uint32_t)size,&io))return 5;
    printf("import %d %d\n",n>0,AW_ActorStateImportRecords(saved,n));
    a=AW_ActorGet(1234,row,0);
    printf("armed %d dead %d\n",a && (a->flags&AWL_DIED_ARMED)?1:0,a && (a->flags&AWL_DEAD)?1:0);
    got=AW_ActorHeldRows(-1,rows);printf("norow %d %d %d\n",got,rows[0],rows[1]);
    AW_ActorStateClose();
    got=AW_ActorHeldRows(row,rows);printf("closed %d %d %d\n",got,rows[0],rows[1]);
    return 0;
}
'''


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class RecordNativeTests(unittest.TestCase):
    """aw_actorstate.c: the held rows, the change hook a take calls, and the died-armed flag through a save, on the small
    table of tests/test_actor_held_model.py (held_npc: a sword, a twin, a bow, a shield, a cuirass)."""

    @classmethod
    def setUpClass(cls):
        cls.prog, raw = held.build()
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-held-record-'))
        (cls.tmp / 'table.awm').write_bytes(raw)
        (cls.tmp / 'h.c').write_text(RECORD_HARNESS, encoding='utf-8')
        built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wno-unused-parameter', '-Wshadow',
                                '-fsanitize=undefined,address', '-fno-sanitize-recover=all', '-I' + str(SRC),
                                str(cls.tmp / 'h.c'), str(SRC / 'aw_actorstate.c'), '-o', str(cls.tmp / 'h')],
                               capture_output=True, text=True)
        assert built.returncode == 0, built.stdout + built.stderr
        r = subprocess.run([str(cls.tmp / 'h'), str(cls.tmp / 'table.awm'), 'held_npc'], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        cls.out = dict(line.split(' ', 1) for line in r.stdout.splitlines())
        t = cls.prog.actors
        row = actors.read_actor(awms.read(raw)['ACTB'], t.actor('held_npc'))
        inv = t.inventory[row['inv_first']:row['inv_first'] + row['inv_count']]
        cls.weapon = inv[row['weapon']][0]
        shields = [i for i, _c, fl in inv if fl & actors.INV_SHEET and   # the sheet's pieces are drawn (v0.0.74)
                   t.items[i]['held'] == actors.held_model(held.SHIELD_MESH)]
        cls.shield = shields[0] if shields else -1

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_the_rows_are_the_held_models_own_items(self):
        # the same weapon and shield entries AW_ActorHeldModels names, as item rows
        got = 1 | (2 if self.shield >= 0 else 0)
        self.assertEqual(self.out['rows'], '%d %d %d' % (got, self.weapon, self.shield))
        self.assertEqual(self.out['have'].split()[0], '1')

    def test_a_take_tells_the_engine_once_with_what_is_left(self):
        # the take: one call, the record and the item, nothing left; nothing to take: no change, no call; put back: one
        self.assertEqual(self.out['take'], '1 calls 1 item %d same 1 left 0' % self.weapon)
        self.assertEqual(self.out['again'], '0 calls 1')
        self.assertEqual(self.out['back'], '1 calls 2 left 1')

    def test_the_died_armed_flag_goes_through_a_save(self):
        self.assertEqual(self.out['import'], '1 1')
        self.assertEqual(self.out['armed'], '1 dead 1')

    def test_no_row_and_no_table_cannot_say(self):
        self.assertEqual(self.out['norow'], '-1 -1 -1')
        self.assertEqual(self.out['closed'], '-1 -1 -1')


class WiringTests(unittest.TestCase):
    def setUp(self):
        self.items = code('aw_items.c')
        self.combat = code('aw_combat.c')
        self.host = code('aw_mwhost.c')
        self.state = code('aw_actorstate.c')

    def test_every_change_of_a_records_items_is_told(self):
        change = body(self.state, 'static int item_change(aw_actor_t *a,int item,int change){')
        self.assertLess(change.index('changed(a);'), change.index('if(aw_actor_item_changed)aw_actor_item_changed(a,item);'))
        # the flag is saved with the record
        self.assertIn('AWL_BASE_SPELLS|AWL_DIED_ARMED', self.state)

    def test_a_taken_item_leaves_every_set_showing_it(self):
        show = body(self.items, 'int AW_ItemsShow(edict_t *actor,edict_t *out[AW_ITEMS_KINDS]) {')
        self.assertIn('if(own && !AW_ItemsOwnShows(&own_state[own],k))continue;', show)
        wield = body(self.items, 'int AW_ItemsWield(edict_t *actor,edict_t *items[AW_ITEMS_KINDS],int item) {')
        self.assertIn('if(own && !AW_ItemsOwnShows(&own_state[own],0))i=0;', wield)
        changed = body(self.items, 'void AW_ItemsRecordChanged(edict_t *actor,int item,int left) {')
        self.assertIn('AW_ItemsOwnChanged(&own_state[n],item,left)', changed)
        self.assertIn('ED_Free(items[k]);items[k]=NULL;', changed)
        self.assertIn('if(!any)shown_drop(items);', changed)
        self.assertIn('light_free(i);', changed)                 # a light taken from a body lets go of it, dead too
        prep = body(self.items, 'void AW_ItemsPrep(edict_t *actor) {')
        self.assertLess(prep.index('own_known[n]=1;'), prep.index('own_rows(actor,n);'))

    def test_the_host_binds_the_rows_and_the_change(self):
        held_rows = body(self.host, 'static int items_held_rows(struct edict_s *e,int rows[2],int left[2]){')
        self.assertIn('AW_ActorGet(ref,row,0)', held_rows)        # no record is made for asking
        changed = body(self.host, 'static void actor_item_changed(const aw_actor_t *a,int item){')
        # one bit test for any item no actor of the level holds (and, since step S3 of NPC-PARTS-RUNTIME-59, one flag:
        # no body is drawn by method 2), before any edict is looked for; since v0.0.74 (MWSCRIPT-ADDITEM-NO-EQUIP-68) one
        # item row read too: armour or clothing given or taken asks a fighter's sheet to take its worn set again
        self.assertLess(changed.index('held=AW_ItemsHoldsRow(item);'), changed.index('edict_of_ref(a->reference)'))
        self.assertLess(changed.index('if(!held && !dressed && !AW_NpcBodyWatching())return;'),
                        changed.index('edict_of_ref(a->reference)'))
        self.assertLess(changed.index('edict_of_ref(a->reference)'), changed.index('if(dressed)(void)AW_CombatWornAgain(e);'))
        self.assertIn('if(held)AW_ItemsRecordChanged(e,item,AW_ActorItemCount(a,item));', changed)
        self.assertIn('a->reference==AW_ACTOR_PLAYER_REF', changed)
        for line in ('aw_items_held_rows=items_held_rows;aw_actor_item_changed=actor_item_changed;',
                     'aw_combat_died_armed=died_armed;aw_combat_lay_armed=lay_armed;'):
            self.assertIn(line, self.host)

    def test_a_fighter_that_dies_tells_its_record_before_its_death_is_handed_on(self):
        # every death in a fight: the blow of an actor, the player's blow, a spell
        deaths = [m.start() for m in re.finditer(r'set_state\((?:s|v),S_DEAD,G_DEATH\)', self.combat)]
        told = 0
        for at in deaths:
            after = self.combat[at:at + 600]
            # its death handed on by actor_died (the record first, then the change list: ACTOR-HEALTH-STATES-74)
            if 'actor_died(' not in after or 'engage_dead' in after:
                continue
            if 'died_holding(' in after:
                self.assertLess(after.index('died_holding('), after.index('actor_died('))
                told += 1
        self.assertEqual(told, 3)
        holding = body(self.combat, 'static void died_holding(slot_t *s) {')
        self.assertIn('s->item[k]->v.modelindex>0', holding)       # in the hands, not held out of them for the draw

    def test_a_dead_fighters_slot_hands_its_set_to_its_body(self):
        release = body(self.combat, 'static void release(slot_t *s) {')
        self.assertLess(release.index('if(!alive && s->state==S_DEAD)body_keep(s);'),
                        release.index('items_put_away(s,alive);'))
        keep = body(self.combat, 'static void body_keep(slot_t *s) {')
        self.assertIn('s->items_held', keep)                       # a set held out of the hands is not kept
        self.assertIn('AW_ItemsMoveSet(s->item,bodies[i].item);', keep)
        engage = body(self.combat, 'int AW_CombatEngage(edict_t *e,const aw_fighter_t *fighter,const char *layout) {')
        self.assertIn('bodies_drop(e);', engage)
        spare = body(self.combat, 'static int items_spare(void) {')
        self.assertIn('if(body_holds(i))n++;', spare)               # the bodies' sets count with the slots'
        for head in ('void AW_CombatClear(void) {', 'void AW_CombatServerReset(void) {', 'void AW_CombatSceneSpawn(void) {'):
            part = body(self.combat, head)
            self.assertTrue('bodies_drop(NULL);' in part or 'memset(bodies,0,sizeof(bodies));' in part, head)

    def test_a_saved_death_laid_again_holds_what_it_died_holding(self):
        lay = body(self.combat, 'int AW_CombatTestEngage(edict_t *t,int dead) {')
        self.assertIn('aw_combat_lay_armed(s->e) && items_spare() && AW_ItemsShow(s->e,s->item)', lay)
        self.assertLess(lay.index('if(!lay_saved)essential_death(s->e);'), lay.index('aw_combat_lay_armed(s->e)'))
        host = body(self.host, 'static int lay_armed(struct edict_s *e){')
        self.assertIn('AWL_DIED_ARMED', host)


if __name__ == '__main__':
    unittest.main()
