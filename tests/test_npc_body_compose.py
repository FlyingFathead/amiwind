# SPDX-License-Identifier: GPL-3.0-only
"""NPC-PARTS-RUNTIME-59 step S3 (v0.0.72): method 2 of the body. A character keeps its fused model until its record loses
an item its fused model wears; then it is assembled from the player's parts (its recipe: race, sex, the record's own
head and hair, the worn items it still carries) and the parts are composed into one model (engine/aga/src/
aw_npc_body.c AW_BodyCompose, aw_npc_parts.c bodies_update, model.c aw_alias_compose).

Before v0.0.72 a body's look was its fused model whatever was taken from it: a body stripped of its robe, helm and sword
went on wearing them.

Native: the stripped body's drawn part list from its record (aw_actorstate.c AW_ActorItemsTaken, the recipe's worn items
left, aw_player_parts.c AW_PartsAssemble, and the held weapon's own rule of step S1), through a save and a new game, and
the set of bodies a new game or map lets go; the composer on small synthetic part models (the composed model is the sum
of its parts: every face, texture tile, vertex, bone and posed position; and what it refuses). No game data in the repo."""
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

import test_actorstate as base  # noqa: E402
import npc_body_recipes as nbr  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
CC = ['cc', '-std=gnu89', '-Wall', '-Werror', '-Wshadow', '-Wno-unused-parameter', '-fsanitize=undefined,address',
      '-fno-sanitize-recover=all']
# the refusals' numbers (aw_npc_body.h)
NOT_FACE_LOCAL, SEAM, TABLES_DIFFER, SCALES_DIFFER, TOO_BIG, SKIN_FULL = 2, 3, 5, 6, 7, 8


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def body(text, head):
    start = text.index(head)
    return text[start:text.index('\n}\n', start)]


def build(tmp, name, harness, sources, defines=()):
    (tmp / (name + '.c')).write_text(harness, encoding='utf-8')
    built = subprocess.run([*CC, *['-D' + d for d in defines], '-I' + str(SRC), str(tmp / (name + '.c')),
                            *[str(SRC / s) for s in sources], '-lm', '-o', str(tmp / name)],
                           capture_output=True, text=True)
    assert built.returncode == 0, built.stdout + built.stderr
    return tmp / name


# ---- the stripped body ----

def master_bytes():
    sub, record, npco = base.sub, base.record, base.npco
    wpdt = struct.pack('<fihhffh6Bi', 20.0, 100, 1, 500, 1.25, 1.5, 0, 2, 10, 3, 12, 4, 14, 0)

    def armo(name, kind):
        return record('ARMO', sub('NAME', name), sub('MODL', 'a\\%s.nif' % name),
                      sub('AODT', struct.pack('<ifiiii', kind, 5.0, 50, 400, 0, 20)))

    def clot(name, kind):
        return record('CLOT', sub('NAME', name), sub('MODL', 'c\\%s.nif' % name),
                      sub('CTDT', struct.pack('<ifhh', kind, 1.0, 10, 0)))
    return b''.join([
        base.master_bytes(),
        record('WEAP', sub('NAME', 'test_sword'), sub('MODL', 'w\\test_sword.nif'), sub('WPDT', wpdt)),
        armo('test_helm', 0), clot('test_robe', 4), clot('test_shirt', 2), clot('test_pants', 0),
        record('NPC_', sub('NAME', 'body_npc'), sub('RNAM', 'Test Race'), sub('CNAM', 'Test Class'),
               sub('NPDT', struct.pack('<h8B27BB3HBBbBi', 5, *range(50, 58), *range(10, 37), 0, 50, 20, 100, 40,
                                       1, 2, 0, 30)), sub('FLAG', struct.pack('<I', 0)),
               npco(1, 'test_sword'), npco(1, 'test_helm'), npco(1, 'test_robe'), npco(1, 'test_shirt'),
               npco(1, 'test_pants'))])


def actor_table():
    from mwscript.gamedata import GameData
    from mwscript.compiler import compile_program, bindings
    from mwscript import awms
    tmp = Path(tempfile.mkdtemp(prefix='aw-body-table-'))
    try:
        (tmp / 'Morrowind.esm').write_bytes(master_bytes())
        data = GameData().load(tmp)
        prog, compiled = compile_program(data, handwritten=())
        raw, _sizes = awms.write(prog, compiled, bindings(prog, compiled))
        return raw
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


STRIPPED_HARNESS = r'''
#include "aw_items.h"
#include "aw_actorstate.h"
#include "aw_player_parts.h"
#include "aw_npc_body.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
float Q_SinRad(float r) {return (float)sin(r);}
float Q_CosRad(float r) {return (float)cos(r);}
/* declared in aw_items.c, not in aw_items.h (a build stage reads that header) */
typedef struct {short row[AW_ITEMS_KINDS];unsigned char gone;} aw_items_own_t;
void AW_ItemsOwnSet(aw_items_own_t *o,const int rows[AW_ITEMS_KINDS],const int left[AW_ITEMS_KINDS]);
int AW_ItemsOwnChanged(aw_items_own_t *o,int item,int left);
int AW_ItemsOwnShows(const aw_items_own_t *o,int k);
/* the player's part recipe: a dark elf man, his skin parts, the heads and hairs (J and L: the game's NPCs' own), and the
 * worn items with the slots they take (a higher rank takes the slot; "-" covers it) */
static const char *parts =
    "AWPP1\n"
    "T h progs/humanoid.awsk 18 9\n"
    "A h 0 view/parts_hm.txt\n"
    "R dark|elf 0 h 1.0000 1.0000\n"
    "J dark|elf 0 b_v_dark|elf_m_head_01 aaaaaaaaaaaa\n"
    "H dark|elf 0 b_n_dark|elf_m_head_01 111111111111\n"
    "K dark|elf 0 b_n_dark|elf_m_hair_01 222222222222\n"
    "L dark|elf 0 b_n_dark|elf_m_hair_09 bbbbbbbbbbbb\n"
    "S dark|elf 0 3 333333333333\n"
    "S dark|elf 0 4 444444444444\n"
    "S dark|elf 0 15 f00000000000\n"
    "I test_helm 5 0=666666666666/-,- 1=-,-\n"
    "I test_robe 4 3=555555555555/-,- 4=555555555556/-,-\n"
    "I test_shirt 2 3=777777777777/-,-\n"
    "I test_pants 2 4=888888888888/-,-\n"
    "I test_boots 3 15=999999999999/-,-\n";
/* the record's own head and hair (its BNAM and KNAM): a vampire's face no choice offers */
static const char *head = "b_v_dark elf_m_head_01", *hair = "b_n_dark elf_m_hair_09";
/* its recipe's worn items, as the bake put them on; test_boots its record never had (a levelled pick of the bake) */
static const char *recipe[5] = {"test_helm", "test_robe", "test_shirt", "test_pants", "test_boots"};
static unsigned char *file;static long size;
static int rd(void *c,uint32_t off,void *out,uint32_t n){(void)c;if(off+n>(uint32_t)size)return 1;memcpy(out,file+off,n);return 0;}
static unsigned char saved[65536];
static int row_of(aw_actor_t *a,const char *id){
    int items[64],counts[64],eq[64],n,i;char b[64];
    n=AW_ActorItems(a,items,counts,eq,64);
    for(i=0;i<n;i++){AW_ActorItemId(items[i],b,64);if(!strcmp(b,id))return items[i];}
    return -1;
}
static void drawn(const char *label,aw_actor_t *a){
    const char *left[5];unsigned long gone=0;int n=AW_ActorItemsTaken(a,recipe,5,&gone),m,i;aw_parts_body_t b;
    m=AW_BodyWornLeft(recipe,5,gone,left);
    printf("%s taken %d gone %lx left",label,n,gone);
    for(i=0;i<m;i++)printf(" %s",left[i]);
    printf("\n");
    if(!AW_PartsAssemble(parts,(long)strlen(parts),"dark elf",0,head,hair,left,m,&b)){printf("%s-parts refused\n",label);return;}
    printf("%s-parts",label);
    for(i=0;i<b.count;i++)printf(" %d=%s",b.slot[i],b.model[i]+12);
    printf("\n%s-key %08lx\n",label,AW_BodyKey("dark elf",0,head,hair,left,m));
}
int main(int argc,char **argv){
    FILE *f=fopen(argv[1],"rb");aw_actorstate_io_t io={rd,NULL};aw_actor_t *a;aw_items_own_t own;aw_body_set_t set;
    aw_body_t dropped;int row,sword,helm,robe,n,i,rows[AW_ITEMS_KINDS],left[AW_ITEMS_KINDS];
    if(!f)return 2;
    fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);file=malloc(size);
    if(fread(file,1,size,f)!=(size_t)size)return 2;
    fclose(f);
    if(!AW_ActorStateOpen(file,(uint32_t)size,&io))return 3;
    row=AW_ActorFind("body_npc");
    if(!(a=AW_ActorGet(4321,row,1)))return 4;
    printf("any %d\n",AW_ActorItemsTaken(a,NULL,0,NULL));
    drawn("clothed",a);
    sword=row_of(a,"test_sword");helm=row_of(a,"test_helm");robe=row_of(a,"test_robe");
    if(sword<0 || helm<0 || robe<0)return 5;
    /* its held weapon: step S1's own rule */
    for(i=0;i<AW_ITEMS_KINDS;i++){rows[i]=-1;left[i]=1;}
    rows[0]=sword;AW_ItemsOwnSet(&own,rows,left);
    printf("weapon %d\n",AW_ItemsOwnShows(&own,0));
    /* the body stripped of its helm, its robe and its sword */
    AW_ActorRemoveItem(a,helm,1);AW_ActorRemoveItem(a,robe,1);AW_ActorRemoveItem(a,sword,1);
    AW_ItemsOwnChanged(&own,sword,AW_ActorItemCount(a,sword));
    printf("weapon-after %d\n",AW_ItemsOwnShows(&own,0));
    printf("any-after %d\n",AW_ActorItemsTaken(a,NULL,0,NULL));
    drawn("stripped",a);
    /* the robe put back: worn again */
    AW_ActorAddItem(a,robe,1);drawn("robe-back",a);
    AW_ActorRemoveItem(a,robe,1);
    /* a save and its load: what was taken is the record's own changes */
    n=AW_ActorStateExportRecords(saved,(int)sizeof(saved));
    AW_ActorStateClose();
    if(!AW_ActorStateOpen(file,(uint32_t)size,&io))return 6;
    printf("import %d %d\n",n>0,AW_ActorStateImportRecords(saved,n));
    a=AW_ActorGet(4321,row,0);
    drawn("loaded",a);
    /* a new game: no record took anything; the record made again wears its fused model's items */
    AW_ActorStateClose();
    if(!AW_ActorStateOpen(file,(uint32_t)size,&io))return 7;
    a=AW_ActorGet(4321,row,0);
    printf("norecord %d %d\n",a!=NULL,AW_ActorItemsTaken(a,NULL,0,NULL));
    drawn("newgame",AW_ActorGet(4321,row,1));
    /* the set of bodies a frame looks after: a new game or map lets every one go */
    memset(&set,0,sizeof(set));
    AW_BodySetAdd(&set,5,4321,NULL)->model=3;AW_BodySetAdd(&set,6,99,NULL)->model=3;AW_BodySetAdd(&set,7,98,NULL);
    printf("set %d users %d changed %d %d\n",set.count,AW_BodySetUsers(&set,3),AW_BodySetChanged(&set,7),
           AW_BodySetChanged(&set,8));
    /* the next map's actor at edict 5: its entry, the earlier actor's gone */
    AW_BodySetAdd(&set,5,777,&dropped);
    printf("reused %d %d %lu users %d\n",set.count,dropped.edict,(unsigned long)dropped.reference,AW_BodySetUsers(&set,3));
    n=AW_BodySetReset(&set);
    printf("reset %d after %d find %d\n",n,set.count,AW_BodySetFind(&set,6,99)!=NULL);
    /* full: the least recently drawn goes */
    for(i=0;i<AW_BODY_SET;i++)AW_BodySetAdd(&set,10+i,1000+i,NULL);
    AW_BodySetFind(&set,10,1000)->used=set.clock+5;
    AW_BodySetAdd(&set,99,5000,&dropped);
    printf("full %d dropped %d\n",set.count,dropped.edict);
    return 0;
}
'''


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class StrippedBodyNativeTests(unittest.TestCase):
    """A body stripped of its helm, robe and sword, on the record (aw_actorstate.c), the recipe's worn items left
    (aw_npc_body.c), the player's assembly (aw_player_parts.c) and step S1's held rule (aw_items.c)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-body-stripped-'))
        (cls.tmp / 'table.awm').write_bytes(actor_table())
        exe = build(cls.tmp, 'stripped', STRIPPED_HARNESS,
                    ['aw_actorstate.c', 'aw_player_parts.c', 'aw_npc_body.c', 'aw_items.c'], ('AW_ITEMS_HOST_TEST',))
        r = subprocess.run([str(exe), str(cls.tmp / 'table.awm')], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        cls.out = dict(line.split(' ', 1) for line in r.stdout.splitlines())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_a_clothed_body_keeps_its_fused_look(self):
        self.assertEqual(self.out['any'], '0')
        self.assertEqual(self.out['clothed'], 'taken 0 gone 0 left test_helm test_robe test_shirt test_pants test_boots')
        # the helm over the head (the hair covered), the robe over the shirt and the pants
        self.assertEqual(self.out['clothed-parts'], '0=66/6666666666.mdl 3=55/5555555555.mdl 4=55/5555555556.mdl '
                                                    '15=99/9999999999.mdl')

    def test_the_stripped_bodys_drawn_part_list(self):
        self.assertEqual(self.out['any-after'], '1')
        self.assertEqual(self.out['stripped'], 'taken 2 gone 3 left test_shirt test_pants test_boots')
        parts = self.out['stripped-parts'].split()
        # no helmet: the record's own head and hair (a face no choice offers, from the J and L lines)
        self.assertEqual(parts[:2], ['0=aa/aaaaaaaaaa.mdl', '1=bb/bbbbbbbbbb.mdl'])
        self.assertNotIn('0=66/6666666666.mdl', parts)
        # what is under the robe: the shirt and the pants; boots its record never had stay as the bake drew them
        self.assertEqual(parts[2:], ['3=77/7777777777.mdl', '4=88/8888888888.mdl', '15=99/9999999999.mdl'])
        self.assertFalse(any(p.startswith('3=55') or p.startswith('4=55') for p in parts))
        # no held weapon: the sword taken leaves the hand (step S1); it is no part of the body
        self.assertEqual((self.out['weapon'], self.out['weapon-after']), ('1', '0'))
        self.assertNotEqual(self.out['stripped-key'], self.out['clothed-key'])

    def test_an_item_put_back_is_worn_again(self):
        self.assertEqual(self.out['robe-back'], 'taken 1 gone 1 left test_robe test_shirt test_pants test_boots')
        self.assertEqual(self.out['robe-back-parts'], '0=aa/aaaaaaaaaa.mdl 1=bb/bbbbbbbbbb.mdl 3=55/5555555555.mdl '
                                                      '4=55/5555555556.mdl 15=99/9999999999.mdl')

    def test_what_was_taken_goes_through_a_save(self):
        self.assertEqual(self.out['import'], '1 1')
        self.assertEqual(self.out['loaded'], self.out['stripped'])
        self.assertEqual(self.out['loaded-parts'], self.out['stripped-parts'])
        self.assertEqual(self.out['loaded-key'], self.out['stripped-key'])

    def test_a_new_game_takes_nothing_and_lets_every_body_go(self):
        # no record: nothing taken; the record made again wears what the fused model wears
        self.assertEqual(self.out['norecord'], '0 0')
        self.assertEqual(self.out['newgame'], self.out['clothed'])
        self.assertEqual(self.out['newgame-parts'], self.out['clothed-parts'])
        # the set: three bodies, two drawing one composed model; a record's change looks at its body again
        self.assertEqual(self.out['set'], '3 users 2 changed 1 0')
        # the next map's actor at an edict takes the entry of the actor that was there
        self.assertEqual(self.out['reused'], '3 5 4321 users 1')
        self.assertEqual(self.out['reset'], '3 after 0 find 0')
        self.assertEqual(self.out['full'], '%d dropped 11' % 32)


# ---- the composer ----

def part_model(faces, seed, po=(-20.0, -10.0, -5.0), ps=(0.2, 0.15, 0.5), k=0.25, table=b'progs/humanoid.awsk',
               frames=120, seam=False, share=False, same_tiles=None):
    """A part model as the part library bakes them: every face its own three vertices and its own 16 x 16 skin tile
    (512 wide), one rest frame, the skeletal block (positions in bone space, any rest scale)."""
    rnd = random.Random(seed)
    nv, across = 3 * faces, 32
    rows = -(-faces // across) * 16
    skin = bytearray(512 * rows)
    for f in range(faces):
        tx, ty = f % across, f // across
        tile = same_tiles(f) if same_tiles else bytes(rnd.randrange(256) for _ in range(256))
        for r in range(16):
            skin[(ty * 16 + r) * 512 + tx * 16:(ty * 16 + r) * 512 + tx * 16 + 16] = tile[16 * r:16 * r + 16]
    st, tri = bytearray(), bytearray()
    for f in range(faces):
        tx, ty = f % across, f // across
        for s, t in ((tx * 16 + 1, ty * 16 + 2), (tx * 16 + 15, ty * 16 + 3), (tx * 16 + 8, ty * 16 + 16)):
            st += struct.pack('<3i', 1 if seam and f == 0 else 0, s, t)
        v = [3 * f, 3 * f + 1, 3 * f + 2]
        if share and f == 1:
            v[0] = 0
        tri += struct.pack('<4i', f % 2, *v)
    scale = [k * s for s in ps]
    origin = [k * o for o in po]
    pos = []
    for i in range(nv):
        a = [po[x] + rnd.uniform(1, 254) * ps[x] for x in range(3)]
        b = [min(po[x] + 254.5 * ps[x], max(po[x] + 0.5 * ps[x], a[x] + rnd.uniform(-2, 2) * ps[x])) for x in range(3)]
        pos.append((a, b))
    rest = max(abs(c) for a, b in pos for c in a + b) / 32000.0
    rest_verts, block_verts = bytearray(), bytearray()
    lo, hi = [255] * 3, [0] * 3
    for a, b in pos:
        q = [max(0, min(255, round((a[x] - po[x]) / ps[x]))) for x in range(3)]
        for x in range(3):
            lo[x], hi[x] = min(lo[x], q[x]), max(hi[x], q[x])
        rest_verts += struct.pack('<4B', *q, rnd.randrange(162))
        two = rnd.random() < 0.5
        block_verts += struct.pack('>4B3h3h', rnd.randrange(20), rnd.randrange(20) if two else 255,
                                   rnd.randrange(1, 256) if two else 0, 0,
                                   *[round(c / rest) for c in a], *[round(c / rest) for c in (b if two else a)])
    head = struct.pack('<4si3f3ff3f8if', b'IDPO', 6, *scale, *origin, 40.0 + seed, 0, 0, 30, 1, 512, rows, nv, faces,
                       1, 0, 0, 2.0)
    frame = struct.pack('<i', 0) + bytes(lo) + b'\0' + bytes(hi) + b'\0' + b'part'.ljust(16, b'\0') + rest_verts
    block = (b'AWSB' + struct.pack('>HH', 1, 0) + table.ljust(32, b'\0') +
             struct.pack('>fII3f3f', rest, nv, frames, *po, *ps) + block_verts)
    return head + struct.pack('<i', 0) + bytes(skin) + bytes(st) + bytes(tri) + frame + block


def parse(raw):
    """A model file's parts, as the composer and the loader read them."""
    m = struct.unpack_from('<4si3f3ff3f8if', raw, 0)
    scale, origin, sw, sh, nv, nt = m[2:5], m[5:8], m[13], m[14], m[15], m[16]
    at = 88 + sw * sh
    skin = raw[88:at]
    st = [struct.unpack_from('<3i', raw, at + 12 * i) for i in range(nv)]
    at += 12 * nv
    tri = [struct.unpack_from('<4i', raw, at + 16 * i) for i in range(nt)]
    at += 16 * nt
    box = raw[at + 4:at + 12]
    verts = [raw[at + 28 + 4 * i:at + 32 + 4 * i] for i in range(nv)]
    at += 28 + 4 * nv
    b = raw[at:]
    table = b[8:40].rstrip(b'\0')
    rest, count, frames = struct.unpack_from('>fII', b, 40)
    po, ps = struct.unpack_from('>3f', b, 52), struct.unpack_from('>3f', b, 64)
    bv = [struct.unpack_from('>4B3h3h', b, 76 + 16 * i) for i in range(nv)]
    return dict(scale=scale, origin=origin, sw=sw, sh=sh, nv=nv, nt=nt, skin=skin, st=st, tri=tri, box=box,
                verts=verts, table=table, rest=rest, count=count, frames=frames, po=po, ps=ps, bv=bv, size=len(raw),
                radius=m[8])


def tile(model, f):
    """The 16 x 16 skin tile face F's texture points lie in."""
    pts = [model['st'][v] for v in model['tri'][f][1:]]
    tx, ty = min(p[1] for p in pts) // 16, min(p[2] for p in pts) // 16
    return b''.join(model['skin'][(ty * 16 + r) * model['sw'] + tx * 16:(ty * 16 + r) * model['sw'] + tx * 16 + 16]
                    for r in range(16)), (tx, ty)


COMPOSE_HARNESS = r'''
#include "aw_npc_body.h"
#include "aw_skel.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static unsigned char *load(const char *path,long *n){
    FILE *f=fopen(path,"rb");unsigned char *d;
    if(!f)return NULL;
    fseek(f,0,SEEK_END);*n=ftell(f);fseek(f,0,SEEK_SET);d=malloc(*n);
    if(fread(d,1,*n,f)!=(size_t)*n){fclose(f);free(d);return NULL;}
    fclose(f);return d;
}
static long le32(const unsigned char *p){return (long)p[0]|(long)p[1]<<8|(long)p[2]<<16|(long)p[3]<<24;}
static float lef(const unsigned char *p){union{unsigned int u;float f;}v;v.u=(unsigned)le32(p);return v.f;}
int main(int argc,char **argv){
    if(!strcmp(argv[1],"compose")){
        unsigned char *parts[AW_BODY_PARTS+1],*out=NULL;long bytes[AW_BODY_PARTS+1],n_out=0;int i,n=argc-3,ok;
        aw_body_compose_t info;FILE *f;
        for(i=0;i<n;i++)if(!(parts[i]=load(argv[3+i],&bytes[i])))return 2;
        ok=AW_BodyCompose((const unsigned char *const *)parts,bytes,n,&out,&n_out,&info);
        printf("composed %d refused %d part %d verts %d faces %d tiles %d shared %d width %d rows %d bytes %ld %s\n",ok,
               info.refused,info.part,info.verts,info.faces,info.tiles,info.tiles_shared,info.skin_width,info.skin_rows,
               n_out,AW_BodyRefusal(info.refused));
        if(ok){f=fopen(argv[2],"wb");fwrite(out,1,n_out,f);fclose(f);free(out);}
        for(i=0;i<n;i++)free(parts[i]);
        return 0;
    }
    if(!strcmp(argv[1],"pose")){
        /* every vertex posed on the identity skeleton (aw_skel.c, the renderer's own posing), in the model's space */
        static float world[AW_SKEL_MAX_BONES][3][4];
        long n;unsigned char *m=load(argv[2],&n),*out;int sw,sh,nv,nt,i,k;long at;aw_skel_block_t blk;float scale[3],origin[3];
        if(!m)return 2;
        for(i=0;i<AW_SKEL_MAX_BONES;i++){memset(world[i],0,sizeof(world[i]));world[i][0][0]=world[i][1][1]=world[i][2][2]=1;}
        for(k=0;k<3;k++){scale[k]=lef(m+8+4*k);origin[k]=lef(m+20+4*k);}
        sw=(int)le32(m+52);sh=(int)le32(m+56);nv=(int)le32(m+60);nt=(int)le32(m+64);
        at=88+(long)sw*sh+12L*nv+16L*nt;
        if(!AW_SkelBlockParse(m+at+28+4L*nv,n-(at+28+4L*nv),nv,&blk))return 3;
        out=malloc(4L*nv);
        AW_SkelPoseVerts(blk.data,m+at+28+3,4,nv,blk.rest_scale,(const float (*)[3][4])world,blk.pose_origin,blk.pose_step,out);
        for(i=0;i<nv;i++)printf("%.5f %.5f %.5f %d\n",origin[0]+out[4*i]*scale[0],origin[1]+out[4*i+1]*scale[1],
                                origin[2]+out[4*i+2]*scale[2],out[4*i+3]);
        free(out);free(m);return 0;
    }
    if(!strcmp(argv[1],"split")){
        /* NPC-STRIP-ALL-72: the boundary of a body over the cap ARGV[2] (AW_BodySplit), of the part files after it */
        unsigned char *parts[AW_BODY_PARTS+1];long bytes[AW_BODY_PARTS+1];int i,n=argc-3;
        for(i=0;i<n;i++)if(!(parts[i]=load(argv[3+i],&bytes[i])))return 2;
        printf("%d\n",AW_BodySplit((const unsigned char *const *)parts,bytes,n,atoi(argv[2])));
        for(i=0;i<n;i++)free(parts[i]);
        return 0;
    }
    if(!strcmp(argv[1],"width")){
        /* the skin width for each tile count: "tiles=width/rows" */
        int i,rows,w;
        for(i=2;i<argc;i++){w=AW_BodySkinWidth(atoi(argv[i]),&rows);printf("%s=%d/%d ",argv[i],w,rows);}
        printf("\n");
        return 0;
    }
    if(!strcmp(argv[1],"tables")){
        /* a table, its views as aw_skel_load.c AW_SkelTableFor makes them (a copy with a group prefix: "|f", "|d|f"),
         * a paged table and its view, and other tables: the same frames or not */
        static unsigned char groups[64],keys[64],base[64],frames[64],groups2[64],keys2[64],base2[64],frames2[64];
        static aw_skel_table_t t,f,d,other,same_counts,paged,paged_f,paged2;
        static int page_a,page_b;
        memset(&t,0,sizeof(t));
        t.bones=18;t.frames=1200;t.groups=40;t.keys_count=90;t.group_data=groups;t.key_data=keys;t.base=base;t.keys=frames;
        f=t;strcpy(f.prefix,"f:");
        d=t;strcpy(d.prefix,"d:f:");
        /* another file of the very same counts: its own memory */
        same_counts=t;same_counts.group_data=groups2;same_counts.key_data=keys2;same_counts.base=base2;
        same_counts.keys=frames2;
        other=t;other.frames=99;other.group_data=groups2;
        paged=t;paged.keys=NULL;paged.pages=&page_a;
        paged_f=paged;strcpy(paged_f.prefix,"f:");
        paged2=paged;paged2.pages=&page_b;
        printf("self %d view %d dancer %d back %d views %d counts %d other %d paged %d paged2 %d mixed %d null %d\n",
               AW_BodyTablesShareFrames(&t,&t),AW_BodyTablesShareFrames(&f,&t),AW_BodyTablesShareFrames(&d,&t),
               AW_BodyTablesShareFrames(&t,&f),AW_BodyTablesShareFrames(&f,&d),
               AW_BodyTablesShareFrames(&same_counts,&t),AW_BodyTablesShareFrames(&other,&t),
               AW_BodyTablesShareFrames(&paged_f,&paged),AW_BodyTablesShareFrames(&paged2,&paged),
               AW_BodyTablesShareFrames(&paged,&t),AW_BodyTablesShareFrames(NULL,&t));
        return 0;
    }
    if(!strcmp(argv[1],"override")){
        printf("%d\n",AW_BodyOverride(argv[2],(long)strlen(argv[2]),argv[3][0]?argv[3]:NULL,argv[4][0]?argv[4]:NULL));
        return 0;
    }
    if(!strcmp(argv[1],"name")){
        char name[AW_BODY_NAME],half[AW_BODY_NAME];const char *items[2]={"Test Shirt","test_pants"},
            *swapped[2]={"test_pants","test|shirt"};
        unsigned long a=AW_BodyKey("dark elf",0,"b_h","b_k",items,2),b=AW_BodyKey("Dark|Elf",0,"B_H","b_k",swapped,2);
        AW_BodyName(a,name,sizeof(name));AW_BodyHalfName(a,half,sizeof(half));
        printf("%s %d %d %d %d %s\n",name,a==b,a!=AW_BodyKey("dark elf",1,"b_h","b_k",items,2),
               AW_BodyIdSame("Test Shirt","test|shirt"),AW_BodyIdSame("test_shirt","test_shirt2"),half);
        return 0;
    }
    return 1;
}
'''


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class ComposeNativeTests(unittest.TestCase):
    """aw_npc_body.c AW_BodyCompose on synthetic part models; the posing is aw_skel.c's (the renderer's)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-body-compose-'))
        cls.exe = build(cls.tmp, 'compose', COMPOSE_HARNESS, ['aw_npc_body.c', 'aw_skel.c'])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_exe(self, *args):
        r = subprocess.run([str(self.exe), *map(str, args)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def compose(self, name, raws):
        paths = []
        for i, raw in enumerate(raws):
            p = self.tmp / ('%s-%d.mdl' % (name, i))
            p.write_bytes(raw)
            paths.append(p)
        out = self.tmp / (name + '.mdl')
        words = self.run_exe('compose', out, *paths).split()
        info = dict(zip(words[0::2], words[1::2]))
        return info, out, paths

    def posed(self, path):
        return [tuple(float(x) for x in line.split()) for line in self.run_exe('pose', path).splitlines()]

    def test_the_composed_model_is_the_sum_of_its_parts(self):
        raws = [part_model(40, 1), part_model(25, 2, po=(-8, -30, 10), ps=(0.05, 0.3, 0.12)),
                part_model(70, 3, po=(5, 0, -40), ps=(0.1, 0.1, 0.4))]
        # a fourth part whose faces repeat the first's pictures: their tiles are stored once
        first = parse(raws[0])
        raws.append(part_model(12, 4, same_tiles=lambda f: tile(first, f)[0]))
        info, out, paths = self.compose('sum', raws)
        self.assertEqual(info['composed'], '1', info)
        parts = [parse(r) for r in raws]
        c = parse(out.read_bytes())
        self.assertEqual((c['nv'], c['nt']), (sum(p['nv'] for p in parts), sum(p['nt'] for p in parts)))
        self.assertEqual(int(info['shared']), 12)
        self.assertEqual(int(info['tiles']), 40 + 25 + 70)
        self.assertEqual((c['sw'], c['sh']), (512, -(-135 // 32) * 16))
        self.assertEqual((c['table'], c['frames'], c['count']), (b'progs/humanoid.awsk', 120, c['nv']))
        self.assertEqual(c['size'], int(info['bytes']))
        for x in range(3):
            self.assertAlmostEqual(c['scale'][x] / c['ps'][x], 0.25, places=4)
            self.assertLessEqual(c['po'][x], min(p['po'][x] for p in parts) + 1e-4)
            self.assertGreaterEqual(c['po'][x] + 255 * c['ps'][x], max(p['po'][x] + 255 * p['ps'][x] for p in parts) - 1e-3)
        c_posed = self.posed(out)
        base_v = base_f = 0
        for p, path in zip(parts, paths):
            p_posed = self.posed(path)
            for f in range(p['nt']):
                ct = c['tri'][base_f + f]
                # the same face: its vertices, its side, its picture
                self.assertEqual(ct, (p['tri'][f][0], *[base_v + v for v in p['tri'][f][1:]]))
                self.assertEqual(tile(c, base_f + f)[0], tile(p, f)[0])
                for v in p['tri'][f][1:]:
                    # the texture point at the same place in its tile, no seam
                    (_, ps_, pt), (_, cs, ctt) = p['st'][v], c['st'][base_v + v]
                    ptile, ctile = tile(p, f)[1], tile(c, base_f + f)[1]
                    self.assertEqual((c['st'][base_v + v][0], ps_ - 16 * ptile[0], pt - 16 * ptile[1]),
                                     (0, cs - 16 * ctile[0], ctt - 16 * ctile[1]))
            for v in range(p['nv']):
                cv = base_v + v
                # the bones, weights and the light normal
                self.assertEqual(c['bv'][cv][:3], p['bv'][v][:3])
                self.assertEqual(c['verts'][cv][3], p['verts'][v][3])
                # the positions in bone space, in the composed rest scale
                for q in range(6):
                    self.assertLessEqual(abs(c['bv'][cv][4 + q] * c['rest'] - p['bv'][v][4 + q] * p['rest']),
                                         0.51 * c['rest'] + 1e-9)
                # the rest frame and the posed vertex at the same place in the model's space
                for x in range(3):
                    room = 0.5 * c['scale'][x] + 0.5 * p['scale'][x] + 0.25 * c['rest'] + 1e-4
                    self.assertLessEqual(abs((c['origin'][x] + c['verts'][cv][x] * c['scale'][x]) -
                                             (p['origin'][x] + p['verts'][v][x] * p['scale'][x])), room)
                    self.assertLessEqual(abs(c_posed[cv][x] - p_posed[v][x]), room + 0.25 * c['rest'])
                self.assertEqual(c_posed[cv][3], p_posed[v][3])
            base_v += p['nv']
            base_f += p['nt']

    def test_what_the_composer_refuses(self):
        good = part_model(10, 7)
        cases = [('seam', [good, part_model(10, 8, seam=True)], SEAM, 1),
                 ('shared', [part_model(10, 9, share=True)], NOT_FACE_LOCAL, 0),
                 ('table', [good, part_model(10, 10, table=b'progs/humanoid_kna.awsk')], TABLES_DIFFER, 1),
                 ('frames', [good, part_model(10, 11, frames=99)], TABLES_DIFFER, 1),
                 ('scale', [good, part_model(10, 12, k=0.5)], SCALES_DIFFER, 1),
                 ('big', [part_model(600, 13), part_model(600, 14)], TOO_BIG, -1)]
        for name, raws, why, part in cases:
            with self.subTest(name):
                info, out, _ = self.compose(name, raws)
                self.assertEqual((info['composed'], int(info['refused']), int(info['part'])), ('0', why, part), info)
                self.assertFalse(out.exists())
        # the same 990 faces whose pictures repeat: their tiles are stored once, in the narrowest skin
        same = lambda f: bytes([f % 7]) * 256  # noqa: E731
        info, _, _ = self.compose('skin-shared', [part_model(330, 15, same_tiles=same), part_model(330, 16, same_tiles=same),
                                                  part_model(330, 17, same_tiles=same)])
        self.assertEqual((info['composed'], info['tiles'], info['width'], info['rows']), ('1', '7', '512', '16'))

    def test_a_body_of_more_tiles_takes_the_wider_skin(self):
        """v0.0.72: a body of more than 960 distinct tiles (512 x 480 holds 960) composes into a skin 1024 wide; before,
        it was refused (SKIN_FULL) and kept its fused model when looted."""
        raws = [part_model(330, 15), part_model(330, 16), part_model(330, 17)]
        info, out, paths = self.compose('skin-wide', raws)
        self.assertEqual((info['composed'], info['tiles'], info['width'], info['rows']), ('1', '990', '1024', '256'), info)
        c = parse(out.read_bytes())
        self.assertEqual((c['sw'], c['sh'], c['nt']), (1024, 256, 990))
        self.assertEqual(len(c['skin']), 1024 * 256)
        base_v = base_f = 0
        for raw in raws:
            p = parse(raw)
            for f in range(p['nt']):
                # every face's picture in its own tile of the wide skin, its texture points at the same place in it
                self.assertEqual(tile(c, base_f + f)[0], tile(p, f)[0])
                (px, py), (cx, cy) = tile(p, f)[1], tile(c, base_f + f)[1]
                self.assertLess(cx, 64)
                for v in p['tri'][f][1:]:
                    self.assertEqual((p['st'][v][1] - 16 * px, p['st'][v][2] - 16 * py),
                                     (c['st'][base_v + v][1] - 16 * cx, c['st'][base_v + v][2] - 16 * cy))
            base_v += p['nv']
            base_f += p['nt']
        # the tiles 960 and on: past the narrow skin's last row
        self.assertEqual(tile(c, 960)[1], (960 % 64, 960 // 64))

    def test_the_skin_width_for_a_tile_count(self):
        got = dict(w.split('=') for w in self.run_exe('width', 1, 32, 33, 960, 961, 990, 1024, 1920, 1921).split())
        self.assertEqual(got, {'1': '512/16', '32': '512/16', '33': '512/32', '960': '512/480', '961': '1024/256',
                               '990': '1024/256', '1024': '1024/256', '1920': '1024/480', '1921': '0/0'})

    def test_a_view_of_a_table_poses_the_same_frames(self):
        """A woman of the human races draws on the table's "|f" view (aw_skel_load.c AW_SkelTableFor), her parts on the
        table itself: the same frames. Compared as pointers before v0.0.72, every one of them kept her fused model."""
        got = dict(zip(*[iter(self.run_exe('tables').split())] * 2))
        self.assertEqual(got, {'self': '1', 'view': '1', 'dancer': '1', 'back': '1', 'views': '1', 'counts': '0',
                               'other': '0', 'paged': '1', 'paged2': '0', 'mixed': '0', 'null': '0'})

    def test_the_key_name_and_ids(self):
        name, same, sex, alike, other, half = self.run_exe('name').split()
        self.assertRegex(name, r'^\*body/[0-9a-f]{8}\.mdl$')
        self.assertEqual((same, sex, alike, other), ('1', '1', '1', '0'))
        self.assertTrue(name.startswith('*body/'))
        # a split body's second model: the same key, its own path under the composer's prefix (model.c asks for it)
        self.assertEqual(half, name[:-len('.mdl')] + '-2.mdl')
        self.assertLess(len(half), 24)                            # AW_BODY_NAME

    def test_a_body_over_the_face_cap_is_two_models(self):
        """NPC-STRIP-ALL-72: a body of more than 1,024 faces (the renderer's 3,072 vertices: r_local.h MAXALIASVERTS, and
        the model budget's cap) is composed as two models split at the part boundary that leaves the larger half the
        smallest, each under the cap; before, it was refused (TOO_BIG) and kept its fused model when looted (59
        placements of 12 records, 1,025 to 1,080 faces on their rarer strips)."""
        def split(name, faces, cap=1024):
            paths = []
            for i, n in enumerate(faces):
                p = self.tmp / ('%s-%d.mdl' % (name, i))
                p.write_bytes(part_model(n, 300 + 10 * len(paths) + i))
                paths.append(p)
            return int(self.run_exe('split', cap, *paths)), paths
        # the measured worst: 1,080 faces in 23 parts; here 600 + 600 (one boundary), and uneven ones
        self.assertEqual(split('two', [600, 600])[0], 1)
        self.assertEqual(split('even', [300, 300, 300, 300])[0], 2)
        self.assertEqual(split('first', [400, 250, 400])[0], 1)            # 400 | 650 and 650 | 400: the first
        self.assertEqual(split('lopsided', [900, 100, 30])[0], 1)
        self.assertEqual(split('under', [600, 424])[0], 0)                 # 1,024: one model, as before
        self.assertEqual(split('one', [700])[0], 0)
        self.assertEqual(split('tight', [600, 600], cap=500)[0], -1)       # no boundary leaves both under the cap
        k, paths = split('body', [200, 200, 150, 330, 200])                # 1,080 faces: 550 | 530 after part 3
        self.assertEqual(k, 3)
        whole, _, _ = self.compose('body-whole', [p.read_bytes() for p in paths])
        self.assertEqual((whole['composed'], int(whole['refused'])), ('0', TOO_BIG))
        first, out1, _ = self.compose('body-1', [p.read_bytes() for p in paths[:k]])
        second, out2, _ = self.compose('body-2', [p.read_bytes() for p in paths[k:]])
        self.assertEqual((first['composed'], first['faces'], second['composed'], second['faces']), ('1', '550', '1', '530'))
        # every face of the body in one of the two, each half's skeletal block on the same table and frames
        a, b = parse(out1.read_bytes()), parse(out2.read_bytes())
        self.assertEqual(a['nt'] + b['nt'], 1080)
        self.assertEqual((a['table'], a['frames']), (b['table'], b['frames']))


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class ReportComposeTests(unittest.TestCase):
    """tools/npc_body_methods.py: method 2's measurement composes with the engine's own composer."""

    def test_the_report_composes_with_the_engines_composer(self):
        import npc_body_methods as nbm
        tmp = Path(tempfile.mkdtemp(prefix='aw-body-report-'))
        try:
            handle = nbm.engine_assembly(tmp)
            a, b = part_model(20, 21), part_model(30, 22, po=(1, 2, 3))
            got = nbm.compose_facts(handle, [a, b])
            self.assertEqual((got['composed'], got['faces'], got['verts'], got['tiles'], got['skin_width'],
                              got['skin_rows']), (True, 50, 150, 50, 512, 32))
            self.assertEqual(got['parts_bytes'], len(a) + len(b))
            self.assertEqual(got['bytes'], 88 + 512 * 32 + 12 * 150 + 16 * 50 + 28 + 4 * 150 + 76 + 16 * 150)
            refused = nbm.compose_facts(handle, [a, part_model(5, 23, seam=True)])
            self.assertEqual((refused['composed'], refused['refused']), (False, 'a seam in its skin'))
            # a part whose shape the image stores once is read whole, as the loader reads it
            nv, nt = 60, 20
            at = 88 + 512 * 16
            shape = a[at:at + 12 * nv + 16 * nt]
            (tmp / 'progs' / 'shapes').mkdir(parents=True)
            (tmp / 'progs' / 'shapes' / '0123456789abcdef.aws1').write_bytes(shape)
            stored = a[:at] + b'AWSH' + b'0123456789abcdef' + struct.pack('<II', 12 * nv, 16 * nt) + a[at + len(shape):]
            (tmp / 'p.mdl').write_bytes(stored)
            self.assertEqual(nbm.part_file(tmp, 'p.mdl', {}), a)
            self.assertIsNone(nbm.part_file(tmp, 'none.mdl', {}))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


# the strip check's synthetic image: the part recipe (a dark elf man and woman, their heads, hairs and skin, a robe
# and three large pieces whose 990 faces need the wide skin) and the people placed
STRIP_RECIPE = ('AWPP1\n'
                'T h progs/humanoid.awsk 18 9\n'
                'A h 0 view/parts_hm.txt\n'
                'A h 1 view/parts_hf.txt\n'
                'R dark|elf 0 h 1.0000 1.0000\n'
                'R dark|elf 1 h 1.0000 1.0000\n'
                'H dark|elf 0 b_h 111111111111\n'
                'K dark|elf 0 b_k 222222222222\n'
                'H dark|elf 1 b_hf 444444444444\n'
                'K dark|elf 1 b_kf 555555555555\n'
                'S dark|elf 0 3 333333333333\n'
                'S dark|elf 1 3 666666666666\n'
                'I test_robe 4 3=777777777777/-,777777777777/-\n'
                'I test_big1 4 3=888888888888/-,-\n'
                'I test_big2 3 4=999999999999/-,-\n'
                'I test_big3 3 15=bbbbbbbbbbbb/-,-\n'
                'I test_big4 3 5=cccccccccccc/-,-\n')
STRIP_PARTS = {'111111111111': 10, '222222222222': 10, '444444444444': 10, '555555555555': 10, '333333333333': 12,
               '666666666666': 12, '777777777777': 30, '888888888888': 330, '999999999999': 330, 'bbbbbbbbbbbb': 330,
               'cccccccccccc': 40}
# NPC-STRIP-ALL-72: dressed in all four large pieces, 1,050 faces: over the face cap, composed as two models
STRIP_HUGE = ('test huge', 'aw_npc', 'progs/a_big.mdl', 'N test|huge dark|elf 0 b_h b_k test_big1 test_big2 test_big3 test_big4')
# NPC-STRIP-ALL-72: a character-creation person alive (its own 21 baked frames, np_), and a model of 21 baked frames by
# another name (no character-creation person: the engine never maps its frames)
STRIP_NP = ('test census', 'aw_npc', 'progs/np_census.mdl', 'N test|census dark|elf 0 b_h b_k test_robe')
STRIP_BAKED = ('test baked', 'aw_npc', 'progs/a_baked.mdl', 'N test|baked dark|elf 0 b_h b_k test_robe')
STRIP_PEOPLE = (('test man', 'aw_npc', 'progs/a_man.mdl', 'N test|man dark|elf 0 b_h b_k test_robe'),
                ('test woman', 'aw_npc', 'progs/a_woman.mdl', 'N test|woman dark|elf 1 b_hf b_kf test_robe'),
                ('test big', 'aw_npc', 'progs/a_big.mdl', 'N test|big dark|elf 0 b_h b_k test_big1 test_big2 test_big3'),
                ('test dead', 'aw_corpse', 'progs/a_dead.mdl', 'N test|dead dark|elf 0 b_h b_k test_robe'),
                ('test kna', 'aw_npc', 'progs/a_kna.mdl', 'N test|kna dark|elf 0 b_h b_k test_robe'),
                ('test nobody', 'aw_npc', 'progs/a_man.mdl', None))


def strip_image(root, people):
    """A finished image's id1 under ROOT with PEOPLE placed in one room map: the part recipe and the parts, the fused
    models (a man's on the table, a woman's on its "|f" view, a body placed dead in one baked pose, one on another
    table), the person pack of their recipes, and two creatures."""
    import npc_recipes
    from prepare_area_tables import build_recipes
    id1 = Path(root) / 'id1'
    (id1 / 'view').mkdir(parents=True)
    (id1 / 'maps').mkdir()
    (id1 / 'view' / 'parts.txt').write_text(STRIP_RECIPE, encoding='ascii', newline='\n')
    for k, (hexname, faces) in enumerate(sorted(STRIP_PARTS.items())):
        path = id1 / 'progs' / 'parts' / hexname[:2] / (hexname[2:] + '.mdl')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(part_model(faces, 100 + k, po=(-20.0 + k, -10.0, -5.0)))
    one_pose = part_model(20, 60)
    # 21 baked frames, no skeletal block (the frame count in the header is what the check reads)
    own = bytearray(one_pose[:len(one_pose) - (76 + 16 * 60)])
    struct.pack_into('<i', own, 68, 21)
    models = {'progs/a_man.mdl': part_model(20, 50), 'progs/a_woman.mdl': part_model(20, 51, table=b'progs/humanoid.awsk|f'),
              'progs/np_census.mdl': bytes(own), 'progs/a_baked.mdl': bytes(own),
              'progs/a_big.mdl': part_model(20, 52), 'progs/a_kna.mdl': part_model(20, 53, table=b'progs/humanoid_kna.awsk'),
              # a body placed dead: its death pose baked, no skeletal block
              'progs/a_dead.mdl': one_pose[:len(one_pose) - (76 + 16 * 60)],
              'progs/c_crab.mdl': part_model(10, 54, table=b'progs/k_crab.awsk'),
              'progs/c_archer.mdl': part_model(10, 55, table=b'progs/k_archer.awsk')}
    for rel, raw in models.items():
        (id1 / rel).write_bytes(raw)
    rows = [{'classname': 'worldspawn'}]
    for n, (ident, cls, model, _) in enumerate(people):
        rows.append({'classname': cls, 'aw_source_id': ident, 'aw_ref': str(100 + n), 'model': model})
    rows += [{'classname': 'aw_npc', 'aw_source_id': 'test crab', 'aw_ref': '200', 'model': 'progs/c_crab.mdl'},
             {'classname': 'aw_npc', 'aw_source_id': 'test archer', 'aw_ref': '201', 'model': 'progs/c_archer.mdl'}]
    text = ''.join('{\n%s}\n' % ''.join('"%s" "%s"\n' % kv for kv in e.items()) for e in rows).encode('ascii')
    (id1 / 'maps' / 'room.bsp').write_bytes(struct.pack('<iii', 29, 12, len(text)) + text)
    lines = [line for _, _, _, line in people if line]
    pack, _ = build_recipes({7: npc_recipes.table_bytes('AWNP1\n' + ''.join(line + '\n' for line in lines))})
    (id1 / 'npc-parts.awa').write_bytes(pack)
    return id1


def strip_kinds(people):
    def npco(item):
        return ('NPCO', struct.pack('<i', 1) + item.encode('ascii').ljust(32, b'\0'))
    return {'NPC_': {ident: [] for ident, _, _, _ in people},
            'CREA': {'test crab': [('FLAG', struct.pack('<I', 0x8)), npco('test_cuirass')],
                     'test archer': [('FLAG', struct.pack('<I', 0x8 | 0x4)), npco('test_bow'), npco('test_shield')]},
            'ARMO': {'test_cuirass': [('AODT', struct.pack('<i', 1))], 'test_shield': [('AODT', struct.pack('<i', 8))]},
            'CLOT': {}, 'WEAP': {'test_bow': []}, 'LEVI': {}}


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class StripCheckTests(unittest.TestCase):
    """NPC-STRIP-ALL-72: tools/npc_body_methods.py's strip check: every person placed down the engine's own path of
    method 2 (its class, its recipe by the pack's directory, its assembly, the frames its composed body is drawn at,
    the composer on every strip), with the engine's assembly and composer compiled and called."""

    def check(self, people):
        import npc_body_methods as nbm
        tmp = Path(tempfile.mkdtemp(prefix='aw-body-strip-'))
        try:
            id1 = strip_image(tmp, people)
            handle = nbm.engine_assembly(tmp)
            recipe = (id1 / 'view' / 'parts.txt').read_bytes()
            files = {}

            def compose(parts):
                raws = [files.setdefault(p, nbm.part_file(id1, p, {})) for _, p in parts]
                return nbm.compose_body(handle, raws)
            return nbm.strip_check(id1, strip_kinds(people), (id1 / 'npc-parts.awa').read_bytes(),
                                   nbm.assembler(handle, recipe, with_table=True), compose, log=lambda line: None)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_every_person_down_the_engines_path(self):
        import npc_body_methods as nbm
        report = self.check(STRIP_PEOPLE)
        placed = {row[2]: row[5] for row in report['persons']['placed']}
        self.assertEqual(placed['test man'], 'composes')
        # a woman on the "|f" view of the parts' table: the same frames (before v0.0.72: refused, fused when looted)
        self.assertEqual(placed['test woman'], 'composes')
        self.assertEqual(report['persons']['model_tables']['progs/a_woman.mdl'], 'progs/humanoid.awsk|f')
        # 1,010 distinct tiles on every strip of all three: the wide skin (before v0.0.72: refused over 960)
        self.assertEqual(placed['test big'], 'composes')
        big = report['persons']['bodies']['test big']
        self.assertEqual((big['sets'], big['max_faces'], big['max_tiles'], big['refused']), (8, 1010, 1010, {}))
        self.assertIn('1024', report['persons']['skin_widths'])
        # a body placed dead, its model one baked pose: composed at the parts' death pose (before v0.0.72: its class
        # took no body, and it could not be searched)
        self.assertEqual(placed['test dead'], 'composes')
        self.assertEqual(report['persons']['model_tables']['progs/a_dead.mdl'], '')
        self.assertEqual(placed['test kna'], "its model has no frames of the parts' table (progs/humanoid_kna.awsk)")
        self.assertEqual(placed['test nobody'], 'no recipe in the person pack')
        self.assertFalse(report['pass'])
        self.assertTrue(report['line'].startswith('NOT %s: 2 of 6 persons placed do not (' % nbm.PASS_LINE),
                        report['line'])
        # the creatures: no worn piece drawn by any rule; the archer's held pieces by the flag, without an item tag here
        creatures = report['creatures']
        self.assertEqual((creatures['records'], creatures['placements']), (2, 2))
        self.assertEqual(creatures['carry_worn_gear'], ['test crab'])
        self.assertEqual(creatures['worn_gear_drawn'], [])
        self.assertEqual(creatures['held_drawn_by_rule'], ['test archer'])
        self.assertEqual(creatures['held_without_tag'], ['test archer'])
        self.assertEqual(creatures['records_with_gear']['test archer']['held'], ['test_bow', 'test_shield'])

    def test_the_pass_line(self):
        import npc_body_methods as nbm
        report = self.check(STRIP_PEOPLE[:4] + (STRIP_HUGE,))
        self.assertTrue(report['pass'])
        self.assertEqual(report['line'], nbm.PASS_LINE)
        self.assertEqual(report['persons']['composes'], 5)

    def test_a_character_creation_person_alive_composes_by_its_own_frames(self):
        """NPC-STRIP-ALL-72: a character-creation person (the opening's own people, an np_ model of 21 baked frames)
        alive is drawn composed at the parts' table frames its own stand for, its face from its own model; before, it
        kept its fused model when an item was taken (its model has no frames of the parts' table). A model of 21 baked
        frames by any other name is not one: still listed."""
        import npc_body_methods as nbm
        report = self.check((STRIP_PEOPLE[0], STRIP_NP, STRIP_BAKED))
        placed = {row[2]: row[5] for row in report['persons']['placed']}
        self.assertEqual(placed['test census'], 'composes')
        self.assertEqual(report['persons']['own_frames'], 1)
        self.assertEqual(placed['test baked'], "its model has no frames of the parts' table (baked frames)")
        self.assertEqual(report['persons']['model_tables']['progs/np_census.mdl'], '')
        self.assertIn('%d baked frames (%s*)' % (nbm.NP_FRAMES, nbm.NP_PREFIX), report['rule'])
        report = self.check((STRIP_PEOPLE[0], STRIP_NP))
        self.assertTrue(report['pass'])

    def test_a_body_over_the_face_cap_composes_in_two_models(self):
        """NPC-STRIP-ALL-72: its full dress is 1,050 faces (head, hair and four large pieces): two models at the engine's
        boundary (AW_BodySplit), each composed; before, that strip was refused (too many faces) and the body kept its
        fused model when looted."""
        report = self.check((STRIP_PEOPLE[0], STRIP_HUGE))
        placed = {row[2]: row[5] for row in report['persons']['placed']}
        self.assertEqual(placed['test huge'], 'composes')
        huge = report['persons']['bodies']['test huge']
        self.assertEqual((huge['max_faces'], huge['split'], huge['refused']), (1050, 1, {}))
        self.assertEqual(report['persons']['part_sets_split'], 1)
        self.assertTrue(report['pass'])
        # the engine's rule, called as the engine calls it: the two models' faces and the boundary
        import npc_body_methods as nbm
        tmp = Path(tempfile.mkdtemp(prefix='aw-body-split-'))
        try:
            handle = nbm.engine_assembly(tmp)
            raws = [part_model(n, 400 + i) for i, n in enumerate((10, 10, 330, 330, 330, 40))]
            got = nbm.compose_body(handle, raws)
            self.assertEqual((got['composed'], got['models'], got['split_at'], got['faces']), (True, 2, 4, 1050))
            self.assertEqual([h['faces'] for h in got['halves']], [680, 370])
            self.assertTrue(all(h['faces'] <= nbm.BODY_FACES for h in got['halves']))
            one = nbm.compose_body(handle, raws[:5])
            self.assertEqual((one['composed'], one['models'], one['split_at'], one['faces']), (True, 1, 0, 1010))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_the_frame_a_composed_body_draws_at(self):
        # aw_npc_body.c AW_BodyDrawFrame, compiled and called: the fused model's own frame on the parts' table (or a
        # view of it), a dead body at the parts' death pose whatever its model poses, a living one on other frames none
        import ctypes
        import npc_body_methods as nbm
        tmp = Path(tempfile.mkdtemp(prefix='aw-body-frame-'))
        try:
            draw = nbm.engine_assembly(tmp).AW_BodyDrawFrame
            draw.argtypes = [ctypes.c_int] * 4
            own = -2                                               # AW_BODY_OWN_FRAME
            self.assertIn('#define AW_BODY_OWN_FRAME (-2)', (SRC / 'aw_npc_body.h').read_text(encoding='utf-8'))
            self.assertEqual(draw(1, 0, 40, 100), own)            # a living person on the table
            self.assertEqual(draw(1, 1, 40, 100), own)            # a fight's body on it: its own death frame
            self.assertEqual(draw(0, 1, 40, 100), 40)             # placed dead, one baked pose: the parts' death pose
            self.assertEqual(draw(0, 0, 40, 100), -1)             # alive on frames of its own: its fused model
            self.assertEqual(draw(0, 1, -1, 100), -1)             # a table without the death pose
            self.assertEqual(draw(0, 1, 100, 100), -1)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class OverrideTests(unittest.TestCase):
    def test_the_per_character_methods(self):
        tmp = Path(tempfile.mkdtemp(prefix='aw-body-overrides-'))
        try:
            config = tmp / 'o.json'
            config.write_text('{"schema": 1, "overrides": {}}', encoding='utf-8')
            self.assertEqual(nbr.overrides_text(config), '')
            self.assertEqual(nbr.write_overrides(tmp, config), 0)
            self.assertFalse((tmp / nbr.OVERRIDES_FILE).exists())
            config.write_text('{"schema": 1, "overrides": {"Test Guard": 2, "progs/a_b.mdl": 1}}', encoding='utf-8')
            self.assertEqual(nbr.overrides_text(config), 'AWBM1\nprogs/a_b.mdl 1\ntest|guard 2\n')
            self.assertEqual(nbr.write_overrides(tmp, config), 2)
            self.assertEqual((tmp / nbr.OVERRIDES_FILE).read_bytes(), b'AWBM1\nprogs/a_b.mdl 1\ntest|guard 2\n')
            for bad in ('{"schema": 1, "overrides": {"x": 3}}', '{"schema": 1, "overrides": {"x": true}}',
                        '{"schema": 2, "overrides": {}}'):
                config.write_text(bad, encoding='utf-8')
                with self.assertRaises(ValueError):
                    nbr.overrides_text(config)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        # the repository's own: none (every character takes the build's method)
        self.assertEqual(nbr.overrides_text(), '')

    @unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
    def test_the_engine_reads_them_as_written(self):
        tmp = Path(tempfile.mkdtemp(prefix='aw-body-override-c-'))
        try:
            exe = build(tmp, 'o', COMPOSE_HARNESS, ['aw_npc_body.c', 'aw_skel.c'])
            text = 'AWBM1\nprogs/a_b.mdl 1\ntest|guard 2\n'

            def run(*args):
                return subprocess.run([str(exe), 'override', *args], capture_output=True, text=True).stdout.strip()
            self.assertEqual(run(text, 'Test Guard', ''), '2')
            self.assertEqual(run(text, 'nobody', 'progs/a_b.mdl'), '1')
            self.assertEqual(run(text, 'nobody', 'progs/a_c.mdl'), '0')
            self.assertEqual(run('AWBX1\ntest|guard 2\n', 'test guard', ''), '0')
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class WiringTests(unittest.TestCase):
    def setUp(self):
        self.parts = code('aw_npc_parts.c')
        self.model = code('model.c')
        self.host = code('aw_mwhost.c')

    def test_the_loader_asks_the_composer_for_a_composed_body(self):
        alias_file = body(self.model, 'static void *AW_AliasFile(char *name) {')
        self.assertLess(alias_file.index('if(AW_AliasComposed(name)){'), alias_file.index('COM_FOpenFile(name,&f)'))
        self.assertIn('aw_alias_compose(name,&size)', alias_file)
        self.assertIn('return !strncmp(name,"*body/",6);', self.model)
        self.assertIn('"*body/"', (SRC / 'aw_npc_body.h').read_text(encoding='utf-8'))
        # its parts each passed the budget's check; the body takes the face cap, no file line
        self.assertIn('AW_AliasComposed(mod->name)?!AW_AliasBudgetAllows(', self.model)
        self.assertIn('aw_alias_compose=body_file;', self.parts)

    def test_method_2_only_by_the_switch_the_setting_or_a_characters_own_line(self):
        self.assertIn('static cvar_t body_method_cvar={"aw_npc_body_method","2"};', self.parts)   # default since dev2
        method = body(self.parts, 'static int method_of(edict_t *a,entity_t *ent)\n{')
        self.assertIn('AW_BodyOverride(ov_text,ov_size,', method)
        self.assertIn('return m==2?2:1;', method)
        self.assertIn('COM_FOpenFile("npc-body-methods.txt",&f)', self.parts)
        update = body(self.parts, 'void AW_NpcPartsUpdate(void)\n{')
        self.assertIn('if(!npc_parts_on){bodies_update();return;}', update)
        frame = body(self.parts, 'static void bodies_update(void)\n{')
        self.assertIn('if(!watching){nb_fused_last=bodies.count;return;}', frame)
        # a body is looked at once when first seen and again when its record or the method changes; only a take adds it
        self.assertIn('if(method_of(a,ent)!=2){', frame)
        self.assertIn('}else if(aw_npc_body_taken && aw_npc_body_taken(a,NULL,0,NULL)>0 &&', frame)
        self.assertLess(frame.index('if(seen_ref[n]!=ref){'), frame.index('AW_BodySetAdd(&bodies,n,'))
        self.assertIn('memset(seen_ref,0,sizeof(seen_ref));', frame)

    def test_the_composed_body_draws_at_the_fused_models_frame_on_its_table(self):
        assemble = body(self.parts, 'static int body_assemble(edict_t *a,entity_t *ent,aw_body_t *b)\n{')
        self.assertIn('AW_BodyWornLeft(items,npc.count,gone,left)', assemble)
        self.assertIn('AW_PartsAssemble((const char *)text,size,npc.race,npc.female,npc.head,npc.hair,left,n_left,&body)',
                      assemble)
        # the fused model's table, or a view of it (a woman's "|f"): the same frames, never a pointer compare; a dead
        # body on other frames at the parts' death pose (NPC-STRIP-ALL-72)
        self.assertRegex(assemble, r'b->pose=!h\?-1:AW_BodyDrawFrame\(h->aw_skel && AW_BodyTablesShareFrames\(\(const '
                                   r'aw_skel_table_t \*\)h->aw_skel_table,table\),\s+AW_CombatSlotState\(a,NULL\)==2,'
                                   r'death_frame\(table\),table->frames\);')
        self.assertLess(assemble.index('b->pose=!h?-1:'), assemble.index('if(b->pose==-1){'))
        self.assertIn('if((f=AW_SkelKeyFrame(t,g,"stop"))>=0)return f;', body(self.parts, 'static int death_frame('))
        self.assertNotRegex(self.parts, r'aw_skel_table\s*!=')
        # body_assemble, models_ready, the update, and a character-creation person's other model (a fight's mover)
        self.assertEqual(self.parts.count('AW_BodyTablesShareFrames('), 4)
        self.assertIn('nb_last.skin_width,nb_last.skin_rows', self.parts)
        self.assertIn('b->fused=ent->model;', assemble)
        # a take that shows no part (a ring, an amulet) leaves the fused model
        self.assertLess(assemble.index('dressed.count==body.count'), assemble.index('nb_unseen++;body_model_drop(b);'))
        # the old composed model goes at once when no body draws it
        self.assertIn('if(old>=0 && old!=s && !AW_BodySetUsers(&bodies,old))slot_release(old);', assemble)
        frame = body(self.parts, 'static void bodies_update(void)\n{')
        self.assertIn('frame=b->pose==AW_BODY_OWN_FRAME?ent->frame:b->pose;', frame)
        self.assertIn('p->model=c->model;p->frame=frame;', frame)
        self.assertIn('p->aw_sprite_scale=s*c->weight;p->aw_alias_zscale=s*c->height;', frame)
        # per frame no look at the fused model's data: the entity's model against the one checked
        self.assertIn('(const void *)ent->model!=b->fused', frame)
        self.assertNotIn('Mod_Extradata(ent->model)', frame)
        # made again when the cache let it go
        self.assertIn('!Cache_Check(&c->model->cache)', frame)
        job = body(self.parts, 'static void job_step(void)\n{')
        self.assertIn('(Sys_FloatTime()-t0)*1000<NB_BUDGET_MS', job)

    def test_a_body_over_the_face_cap_draws_as_two_entities_at_one_frame(self):
        # NPC-STRIP-ALL-72: the boundary once the parts are read, before the load; the loader asks for each model by its
        # own path; both drawn at the one frame and placement; both let go with the slot
        step = body(self.parts, 'static void job_step(void)\n{')
        self.assertIn('k=AW_BodySplit((const unsigned char *const *)job.image,sizes,c->count,AW_BODY_FACES);', step)
        self.assertLess(step.index('AW_BodySplit('), step.index('body_load(job.slot);'))
        self.assertIn('AW_BodyHalfName(c->key,c->name2,AW_BODY_NAME);', step)
        self.assertIn('m2=Mod_ForName(c->name2,false);', body(self.parts, 'static model_t *body_load(int s)\n{'))
        self.assertIn('from=half?c->split:0;to=!half && c->split?c->split:c->count;',
                      body(self.parts, 'static void *body_file(const char *name,int *bytes)\n{'))
        frame = body(self.parts, 'static void bodies_update(void)\n{')
        self.assertIn('*p=*ent;p->model=c->model;p->frame=frame;', frame)
        self.assertIn('*q=*p;q->model=c->model2;', frame)
        self.assertLess(frame.index('*p=*ent;p->model=c->model;'), frame.index('*q=*p;q->model=c->model2;'))
        self.assertIn('cl_visedicts[cl_numvisedicts++]=q;', frame)
        self.assertIn('Mod_ReleaseAlias(c->model2)', body(self.parts, 'static void slot_release(int s)\n{'))
        self.assertIn('#define AW_BODY_FACES 1024', (SRC / 'aw_npc_body.h').read_text(encoding='utf-8'))

    def test_a_body_drawn_from_parts_speaks_with_its_entitys_voice(self):
        # NPC-TALK-MOUTH-STILL-69 under method 2: every copy drawn in an entity's place is known by that entity, and
        # the talk pack asks for it (tests/aga_talkpack_test.c runs it)
        self.assertIn('aw_talk_original=original_of;', self.parts)
        self.assertEqual(self.parts.count('ent_original[p-ents]=ent;'), 2)
        self.assertIn('ent_original[q-ents]=ent;', self.parts)
        self.assertIn('aw_talk_original && (o=aw_talk_original(e))!=NULL', code('aw_talkpack.c'))

    def test_a_character_creation_person_alive_draws_composed_by_its_own_frames(self):
        # NPC-STRIP-ALL-72: the one living person drawn by frames of its own (an np_ model of 21 baked frames) is
        # drawn composed too, at the parts' table frame its own frame stands for, with its own model's face; killed, at
        # its parts' death pose; in a fight, at its mover's own frame when the mover's table poses the parts' frames
        assemble = body(self.parts, 'static int body_assemble(edict_t *a,entity_t *ent,aw_body_t *b)\n{')
        self.assertLess(assemble.index('b->pose=!h?-1:'), assemble.index('np_assemble(b,ent->model,h,table,npc.female)'))
        self.assertLess(assemble.index('np_assemble('), assemble.index('if(b->pose==-1){'))
        np = body(self.parts, 'static int np_assemble(')
        self.assertIn('np_group(table,"idle",female,"start","stop",&np->idle0,&np->idle1);', np)
        self.assertIn('np_group(table,"walkforward",female,"loop start","loop stop",&np->walk0,&np->walk1);', np)
        self.assertIn('np->death=death_frame(table);', np)
        self.assertIn('m->numframes==AW_FACE_NP_FRAMES && !strncmp(m->name,"progs/np_",9)', self.parts)
        self.assertIn('if(female && strlen(name)+3<=sizeof(f)){sprintf(f,"f:%s",name);', self.parts)
        frame = body(self.parts, 'static void bodies_update(void)\n{')
        self.assertIn('if(b->pose==AW_BODY_NP_FRAMES)frame=np_frame(a,ent,b,c->table,&face,&lie);', frame)
        self.assertIn('ent_face[p-ents].face=(unsigned char)face;', frame)
        self.assertIn('ent_face[q-ents]=ent_face[p-ents];', frame)
        self.assertNotIn('Mod_Extradata(', frame)
        npf = body(self.parts, 'static int np_frame(')
        self.assertIn('if(AW_CombatSlotState(a,NULL)==2){*lie=1;return np->death;}', npf)
        self.assertIn('if((const void *)ent->model!=np->other){', npf)
        # the copies' faces are cleared with the list each frame
        self.assertIn('for(i=0;i<ent_count;i++)ent_face[i].face=0;', body(self.parts, 'static void restore_list(void)\n{'))
        self.assertIn('#define AW_BODY_NP_FRAMES (-3)', (SRC / 'aw_npc_body.h').read_text(encoding='utf-8'))

    def test_a_records_change_reaches_its_body_and_a_new_game_lets_every_body_go(self):
        changed = body(self.host, 'static void actor_item_changed(const aw_actor_t *a,int item){')
        self.assertIn('if(!held && !AW_NpcBodyWatching())return;', changed)
        self.assertIn('AW_NpcBodyRecordChanged(e);', changed)
        self.assertIn('aw_npc_body_ref=npc_body_ref;aw_npc_body_taken=npc_body_taken;', self.host)
        taken = body(self.host, 'static int npc_body_taken(struct edict_s *e,const char *const *ids,int n,unsigned long *gone){')
        # found by its reference alone (no table row looked up for every actor that shows), no record made for asking
        self.assertIn('AW_ActorItemsTaken(AW_ActorGet(ref,AW_ACTOR_NONE,0),ids,n,gone)', taken)
        self.assertNotIn('row_of_edict', taken)
        server = code('sv_main.c')
        spawn = server[server.index('memset (&sv, 0, sizeof(sv));'):]
        self.assertIn('AW_NpcBodyServerReset();', spawn[:3000])
        self.assertIn('void AW_NpcBodyServerReset(void);', spawn[:3000])
        reset = body(self.parts, 'void AW_NpcBodyServerReset(void)\n{')
        self.assertIn('AW_BodySetReset(&bodies)', reset)
        self.assertIn('memset(seen_ref,0,sizeof(seen_ref));', reset)
        for header in ('quakedef.h', 'aw_items.h', 'aw_combat.h'):
            self.assertNotIn('AW_NpcBody', (SRC / header).read_text(encoding='latin-1'))

    def test_the_strip_check_takes_the_engines_classes(self):
        import npc_body_methods as nbm
        resident = body(self.parts, 'static edict_t *resident_of(entity_t *ent)\n{')
        self.assertIn('(strcmp(pr_strings+e->v.classname,"aw_npc") && strcmp(pr_strings+e->v.classname,"aw_corpse"))',
                      resident)
        self.assertEqual(nbm.BODY_CLASSES, ('aw_npc', 'aw_corpse'))
        self.assertEqual(nbm.DEAD_CLASSES, ('aw_corpse',))

    def test_a_body_placed_dead_is_a_dead_actor(self):
        # NPC-STRIP-ALL-72: one rule for a fight's body and a body placed dead (aw_combat.c placed_dead, host tested in
        # aga_combat_test.c): aimed at by the use key, searched, never talked to, struck or put in a fight
        combat = code('aw_combat.c')
        state = body(combat, 'int AW_CombatSlotState(edict_t *e,float *health) {')
        self.assertIn('if(!s){if(placed_dead(e)){if(health)*health=0;return 2;}return 0;}', state)
        self.assertIn('!strcmp(pr_strings+e->v.classname,"aw_corpse")', body(combat, 'static int placed_dead(edict_t *e) {'))
        self.assertIn('if(!s && placed_dead(e))return 0;', body(combat, 'int AW_CombatEngage('))
        self.assertIn('if(t && !(s=slot_of(t)) && !placed_dead(t)){', body(combat, 'static void player_strike(edict_t *p) {'))
        self.assertIn('if(!s && placed_dead(e))return 1;', body(combat, 'int AW_CombatSpellHit('))
        scene = code('aw_scene.c')
        self.assertIn('return !strcmp(c,"aw_npc") || !strcmp(c,"aw_corpse");', body(scene, 'static int actor_edict('))
        target = body(scene, 'edict_t *AW_NPCTargetReach(')
        self.assertEqual(target.count('actor_edict(e)'), 3)
        self.assertNotIn('"aw_npc"', target)
        # CORPSE-LOOT-ONCE-ONLY-78: searched by its actor's death (a body placed dead and one whose slot was let go too)
        self.assertIn('if(!(e=AW_ActivateActor(p,p->v.v_angle)) || !AW_ActorIsDead(e))return NULL;',
                      code('aw_corpse.c'))
        self.assertIn('if((a->flags&AWL_DEAD) || AW_ActorIsDead(target))return 0;',   # ACTOR-HEALTH-STATES-74
                      body(self.host, 'int AW_MwscriptLandFrom('))   # AW_MwscriptLand's body since MAGIC-ABSORB-CASTER-GAINS-NOTHING-72
        # never talked to: the talk facts take aw_npc alone (aw_talk.c)
        self.assertIn('f->actor=!strcmp(pr_strings+e->v.classname,"aw_npc")', code('aw_talk.c'))
        # the report's composer and assembly are the engine's, compiled from its sources
        source = (ROOT / 'tools' / 'npc_body_methods.py').read_text(encoding='utf-8')
        self.assertIn("str(src / 'aw_player_parts.c'),\n                           str(src / 'aw_npc_body.c')", source)

    def test_the_builder_and_the_lists(self):
        source = (ROOT / 'tools' / 'npc_body_recipes.py').read_text(encoding='utf-8')
        step = source[source.index('def image_step('):]
        self.assertLess(step.index('write_config(id1, method())'), step.index('write_overrides(id1)'))
        self.assertIn('aw_npc_body.c', (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8'))
        release = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_npc_body.c', 'engine/aga/src/aw_npc_body.h', 'tests/test_npc_body_compose.py',
                     'config/npc-body-method-overrides.json'):
            self.assertIn('"%s"' % name, release)


if __name__ == '__main__':
    unittest.main()
