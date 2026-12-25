# SPDX-License-Identifier: GPL-2.0-or-later
"""FIGHT-FRAMES-REOPEN-MODELS-74: a frame after a fight's deaths reads no model file again.

Every fight frame poses every fighter's held set, the fallen fighters' too (aw_combat.c AW_CombatPhysics, until the
fight ends), and the send and the carried lights pose theirs (aw_items.c AW_ItemsPreSend, AW_ItemsCarriedUpdate). The
pose asked the actor's model for its animation table through Mod_Extradata, so a model nobody saw was made the newest in
the cache and read from its file again whenever the cache had let it go; with the view's models it was more than the
cache held, and the cache's least-recently-used rule then read every one of them again every frame (at 32 MB the Black
Shalk Cornerclub after a fight, about a hundred file lookups a frame). At aw_cache_peek 1 (the default) aw_items.c
bones_table looks at the model only when it is in memory (zone.c Cache_Resident), else takes the table the set was posed
on last while the table store holds it (aw_skel_load.c AW_SkelTableLive); zone.c keeps this frame's blocks apart from the
previous frame's (Cache_FrameBegin, every frame, host.c _Host_Frame) so a frame that asks for more than the cache holds
reads only the overflow again. At 0 both are as before. tests/aga_fight_frames_cache_test.c runs the real cache."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import test_aga_native_source as native  # noqa: E402

SRC = Path(native.SOURCE) / 'src'
UBSAN = ['-Werror=implicit-function-declaration', '-fsanitize=address,undefined', '-fno-sanitize-recover=all']


def read(name):
    return (SRC / name).read_text(encoding='utf-8')


def body(text, head):
    part = text[text.index(head):]
    return part[:part.index('\n}\n')]


def code(text):
    """TEXT without its comments."""
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


class FightFramesCache(unittest.TestCase):
    def test_real_cache_and_the_table_rule(self):
        native.NativeSourceTests().compile_run('aga_fight_frames_cache_test.c', [SRC / 'aw_items.c'],
                                               defines=('AW_ITEMS_HOST_TEST',), cflags=UBSAN)

    def test_pose_reads_no_model_at_one(self):
        items = read('aw_items.c')
        table = code(body(items, 'static int bones_table(int t,const aw_skel_table_t **tab) {'))
        # Mod_Extradata only at 0 or for a set made now (its entities have no place yet)
        self.assertEqual(table.count('Mod_Extradata('), 1)
        self.assertLess(table.index('if(aw_cache_peek.value<=0 || rows_first){'), table.index('Mod_Extradata('))
        self.assertIn('hdr=(const aliashdr_t *)Cache_Resident(&table[t].model->cache);', table)
        self.assertIn('table[t].bones && AW_SkelTableLive(table[t].bones)', table)
        rows = code(body(items, 'static int skel_rows(int t,int f,edict_t *actor,float rows[AW_ITEMS_ROW]) {'))
        self.assertIn('if((k=bones_table(t,&tab))<=0)return k;', rows)
        for call in ('Mod_Extradata(', 'Cache_Check(', 'Mod_ForName('):
            self.assertNotIn(call, rows)
        update = code(body(items, 'void AW_ItemsUpdate(edict_t *actor,edict_t *items[AW_ITEMS_KINDS]) {'))
        self.assertLess(update.index('if((k=skel_rows(t,f,actor,skel))<0)return;'), update.index('if(!k){AW_ItemsHide'))
        self.assertIn('if(skel_rows(t,(int)a->v.frame<0 || (int)a->v.frame>=table[t].frames?0:(int)a->v.frame,a,rows)<=0)'
                      'return;', code(body(items, 'static void carried_pose(int i) {')))
        # the sets made now are posed from the model
        self.assertIn('rows_first=1;AW_ItemsUpdate(actor,out);rows_first=0;',
                      body(items, 'int AW_ItemsShow(edict_t *actor,edict_t *out[AW_ITEMS_KINDS]) {'))
        self.assertIn('rows_first=1;AW_ItemsUpdate(actor,items);rows_first=0;',
                      body(items, 'int AW_ItemsWield(edict_t *actor,edict_t *items[AW_ITEMS_KINDS],int item) {'))
        self.assertIn('rows_first=made;carried_pose(i);rows_first=0;', body(items, 'void AW_ItemsCarriedUpdate(void) {'))
        # the kept table goes with its slot
        self.assertIn('for(i=0;i<used;i++)if(!t || table[i].bones==t)table[i].bones=NULL;',
                      body(items, 'void AW_ItemsTableForget(const void *t) {'))

    def test_table_store_look(self):
        live = code(body(read('aw_skel_load.c'), 'int AW_SkelTableLive (const void *t)\n{'))
        self.assertIn('if ((const void *)&tables[i].table == t)', live)
        self.assertIn('return tables[i].name[0] && !tables[i].released && !tables[i].failed && !tables[i].busy;', live)
        for call in ('fopen', 'COM_', 'malloc', 'free'):
            self.assertNotIn(call, live)

    def test_frame_marks(self):
        zone = read('zone.c')
        alloc = code(body(zone, 'void *Cache_Alloc (cache_user_t *c, int size, char *name)\n{'))
        self.assertIn('if (!(victim = Cache_Victim ()))', alloc)
        self.assertIn('Cache_Free ( victim->user );', alloc)
        self.assertNotIn('cache_head.lru_prev', alloc)
        victim = code(body(zone, 'static cache_system_t *Cache_Victim (void)\n{'))
        # Classic: the LRU tail, marks passed over
        self.assertIn('if (!cache_frames_on || aw_cache_peek.value <= 0)', victim)
        self.assertIn('while (cs != &cache_head && CACHE_MARK (cs))', victim)
        begin = code(body(zone, 'void Cache_FrameBegin (void)\n{'))
        self.assertIn('if (aw_cache_peek.value <= 0)', begin)
        init = code(body(zone, 'void Cache_Init (void)\n{'))
        self.assertIn('cache_frames_on = 0;', init)
        # the block header keeps its size (check_world_map_heap's probe mirrors it)
        self.assertRegex(zone, r'typedef struct cache_system_s\s*\{\s*int\s+size;[^\n]*\n\s*cache_user_t\s+\*user;\s*'
                               r'char\s+name\[16\];\s*struct cache_system_s\s+\*prev, \*next;\s*'
                               r'struct cache_system_s\s+\*lru_prev, \*lru_next;[^\n]*\n\}\s*cache_system_t;')
        # once a frame that runs, declared by its caller, never in zone.h (a header a world stage keys)
        host = body(read('host.c'), 'void _Host_Frame (float time)\n{')
        self.assertLess(host.index('if (!Host_FilterTime (time))'), host.index('Cache_FrameBegin ();'))
        self.assertLess(host.index('Cache_FrameBegin ();'), host.index('AW_RecorderFrame ();'))
        self.assertIn('void Cache_FrameBegin (void);', read('host.c'))
        for header in ('zone.h', 'aw_skel.h', 'aw_items.h'):
            text = read(header)
            for name in ('Cache_FrameBegin', 'Cache_Victim', 'AW_SkelTableLive', 'AW_ItemsBonesTable'):
                self.assertNotIn(name, text, header)


if __name__ == '__main__':
    unittest.main()
