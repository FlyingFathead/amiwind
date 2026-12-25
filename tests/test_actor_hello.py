# SPDX-License-Identifier: GPL-3.0-only
"""ACTOR-HELLO-CLAMPED-61 (v0.0.76): an actor's Hello is kept whole, 0..65535, as the record's AIDT holds it (OpenMW 0.53
components/esm3/aipackage.hpp mHello; mwmechanics/creaturestats.cpp setAiSetting and mwscript/aiextensions.cpp
OpGetAiSetting, OpSetAiSetting, OpModAiSetting keep it a whole number; read, not copied). The game data reaches 300 (one
person of the three masters). Before, the actor table, the live record and the saved record kept it in a byte, cut at
255, so that person's GetHello read 255.

Checked on test_actorstate's synthetic data set and a person of Hello 300 (no game data in the repo): the builder's
table row (the u16 at its end; the byte cut at 255 stays where tables before it had it) and its reader on a table of
either size; the engine natively: GetHello from the table (both sizes), from an area's stat block, SetHello and
ModHello, a saved game with such a person (AWAR version 4, written only then) read back, the refusals, and the saves of
the build before (OLD_SAVES, made once by its own code) read with their values unchanged."""
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src'), str(ROOT / 'tests')]

from mwscript import awms, actors  # noqa: E402
from test_actorstate import build, record, sub, aidt  # noqa: E402


def hello_bytes():
    """A person of Hello 300 (the game data's highest), otherwise test_actorstate's fixed NPC."""
    npdt = struct.pack('<h8B27BB3HBBbBi', 5, *range(50, 58), *range(10, 37), 0, 50, 20, 100, 40, 1, 2, 0, 30)
    return record('NPC_', sub('NAME', 'hello_npc'), sub('RNAM', 'Test Race'), sub('CNAM', 'Test Class'),
                  sub('NPDT', npdt), sub('FLAG', struct.pack('<I', 0)), aidt(300, 30, 10, 5))


def old_table(raw):
    """RAW (an mwscript.awm of this tree) with its actor table as a table before v0.0.76 writes it: 96-byte rows, Hello
    the byte cut at 255. The rows go to the file's end, the section's directory entry names them there and the head's
    file size counts them (awms.write's layout: u16 sections at 6, u32 file size at 8, 16 bytes a directory entry)."""
    n = struct.unpack_from('>H', raw, 6)[0]
    for i in range(n):
        at = 16 + 16 * i
        if raw[at:at + 4] == b'ACTB':
            offset, rows, size = struct.unpack_from('>III', raw, at + 4)
            stride = size // rows
            old = b''.join(raw[offset + stride * r:offset + stride * r + 96] for r in range(rows))   # the old rows
            out = bytearray(raw)
            struct.pack_into('>III', out, at + 4, len(raw), rows, len(old))
            struct.pack_into('>I', out, 8, len(raw) + len(old))
            return bytes(out) + old
    raise ValueError('no ACTB section')


HARNESS = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_actorstate.h"
#include "aw_stats.h"
static unsigned char *file;static long size;
static int rd(void *c,uint32_t off,void *out,uint32_t n){(void)c;if(off+n>(uint32_t)size)return 1;memcpy(out,file+off,n);return 0;}
#define P(...) printf(__VA_ARGS__)
/* the loaded area's stat block of reference 900 (aw_mwhost.c in the game): a stored NPC of Hello 300 */
static int source(uint32_t reference,struct aw_stat_block_s *out){
    if(reference!=900)return 0;
    memset(out,0,sizeof(*out));out->valid=1;out->kind=AWS_KIND_STORED;out->level=3;out->hello=300;out->fight=40;
    out->dynamic[0]=50;return 1;}
static float hello(uint32_t reference,int row){aw_actor_t *a=AW_ActorGet(reference,row,0);return a?AW_ActorStat(a,AWA_HELLO):-1.0f;}
static void hex(const char *tag,const unsigned char *b,int n){int i;P("%s",tag);for(i=0;i<n;i++)P("%02x",b[i]);P("\n");}
static int load(const char *path,unsigned char *buf,int max){
    FILE *f=fopen(path,"rb");int n;if(!f)return -1;n=(int)fread(buf,1,(size_t)max,f);fclose(f);return n;}
int main(int argc,char **argv){
    FILE *f=fopen(argv[1],"rb");aw_actorstate_io_t io={rd,NULL};static unsigned char b1[8192],b2[8192];
    int n,k,fixed,hello_row,rat;aw_actor_t *x,*y,*z,*w;
    if(!f || argc<3)return 2;
    fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);file=malloc(size);if(fread(file,1,size,f)!=(size_t)size)return 2;fclose(f);
    if(!AW_ActorStateOpen(file,(uint32_t)size,&io))return 3;
    fixed=AW_ActorFind("fixed_npc");hello_row=AW_ActorFind("hello_npc");rat=AW_ActorFind("test_rat");
    /* the table's row (no area stat block: the actor table's route) */
    P("table %.0f %.0f\n",AW_ActorStat(AW_ActorGet(700,hello_row,1),AWA_HELLO),AW_ActorStat(AW_ActorGet(701,fixed,1),AWA_HELLO));
    if(!strcmp(argv[2],"table"))return 0;
    if(!strcmp(argv[2],"old")){   /* the saves of a build: four persons, their records as versions 1, 2 and 3 and AWAS1 */
        int cuirass=atoi(argv[3]);
        AW_ActorStateImport(NULL,0);
        x=AW_ActorGet(601,hello_row,1);AW_ActorSetStat(x,AWA_HELLO,200);
        y=AW_ActorGet(602,rat,1);AW_ActorSetStat(y,AWA_HELLO,77);
        z=AW_ActorGet(603,fixed,1);AW_ActorModStat(z,AWA_ATTRIBUTE,5);
        w=AW_ActorGet(604,hello_row,1);AW_ActorModStat(w,AWA_ATTRIBUTE,5);
        n=AW_ActorStateExportRecords(b1,sizeof(b1));hex("old v1 ",b1,n);
        AW_ActorOrder(y,601);n=AW_ActorStateExportRecords(b1,sizeof(b1));hex("old v2 ",b1,n);
        k=AW_ActorRemoveItem(z,cuirass,1);n=AW_ActorStateExportRecords(b1,sizeof(b1));P("removed %d\n",k);hex("old v3 ",b1,n);
        n=AW_ActorStateExport(b1,sizeof(b1));hex("old awas ",b1,n);
        return 0;
    }
    if(!strcmp(argv[2],"load")){   /* each file read alone into an emptied pool */
        for(k=3;k<argc;k++){
            n=load(argv[k],b1,sizeof(b1));AW_ActorStateImport(NULL,0);
            n=n>4 && !memcmp(b1,"AWAS",4)?AW_ActorStateImport(b1,n):AW_ActorStateImportRecords(b1,n);
            P("load %d %.0f %.0f %.0f %.0f\n",n,hello(601,hello_row),hello(602,rat),hello(603,fixed),hello(604,hello_row));
        }
        return 0;
    }
    /* an area's stat block (the route of every placed person whose area is loaded) */
    aw_actor_stats_source=source;
    P("block %.0f\n",AW_ActorStat(AW_ActorGet(900,fixed,1),AWA_HELLO));
    aw_actor_stats_source=NULL;
    /* SetHello and ModHello (the value whole within the record's 16 bits, ModHello base + value); Fight a byte */
    {float s[6];x=AW_ActorGet(702,fixed,1);
     AW_ActorSetStat(x,AWA_HELLO,300);s[0]=AW_ActorStat(x,AWA_HELLO);
     AW_ActorSetStat(x,AWA_HELLO,70000);s[1]=AW_ActorStat(x,AWA_HELLO);
     AW_ActorSetStat(x,AWA_HELLO,-5);s[2]=AW_ActorStat(x,AWA_HELLO);
     AW_ActorSetStat(x,AWA_HELLO,300);AW_ActorModStat(x,AWA_HELLO,100);s[3]=AW_ActorStat(x,AWA_HELLO);
     AW_ActorModStat(x,AWA_HELLO,-1000);s[4]=AW_ActorStat(x,AWA_HELLO);
     AW_ActorSetStat(x,AWA_FIGHT,300);s[5]=AW_ActorStat(x,AWA_FIGHT);
     P("set %.0f %.0f %.0f mod %.0f %.0f fight %.0f\n",s[0],s[1],s[2],s[3],s[4],s[5]);}
    /* a saved game: without a Hello above 255 the block is the one of before (version 1, 12 + 182 a record); with the
     * person of Hello 300 changed it is version 4 (183 a record, with the order and worn fields of 2 and 3) */
    {int n1,n2,need,ch;
     AW_ActorStateImport(NULL,0);
     x=AW_ActorGet(801,fixed,1);AW_ActorModStat(x,AWA_ATTRIBUTE,5);
     n1=AW_ActorStateExportRecords(b1,sizeof(b1));
     y=AW_ActorGet(802,hello_row,1);AW_ActorModStat(y,AWA_ATTRIBUTE,5);
     need=AW_ActorStateExportRecords(NULL,0);n2=AW_ActorStateExportRecords(b2,sizeof(b2));
     P("save v%d bytes %d | v%d bytes %d need %d",b1[4],n1,b2[4],n2,need);
     AW_ActorStateImport(NULL,0);k=AW_ActorStateImportRecords(b2,n2);
     P(" back %d %.0f %.0f",k,hello(801,fixed),hello(802,hello_row));
     /* refused, nothing added: named version 3 or 5, cut by a byte or a byte longer */
     AW_ActorStateImport(NULL,0);
     b2[4]=3;k=AW_ActorStateImportRecords(b2,n2);b2[4]=5;k+=AW_ActorStateImportRecords(b2,n2);b2[4]=4;
     k+=AW_ActorStateImportRecords(b2,n2-1)+AW_ActorStateImportRecords(b2,n2+1);
     P(" refused %d live %d",k,AW_ActorStateLive(&ch));
     /* an AWAS1 block (the older save's whole actor block) keeps version 1 records: Hello at most 255 there */
     AW_ActorStateImportRecords(b2,n2);n=AW_ActorStateExport(b1,sizeof(b1));AW_ActorStateImport(b1,n);
     P(" awas %.0f\n",hello(802,hello_row));}
    return 0;
}
'''

# The saves of the build before (0caa78b49, v0.0.76-dev4), made once by its own code: this file and HARNESS in a tree of
# that commit, make_old_saves() run there (the table its builder makes of hello_bytes(), Hello 300 cut to 255 in it).
# Persons 601 (hello_npc, SetHello 200), 602 (test_rat, SetHello 77), 603 (fixed_npc, Hello 30) and 604 (hello_npc, its
# table's 255): as records of version 1, 2 (602 ordered against 601), 3 (603's cuirass taken off) and the AWAS1 block.
OLD_SAVES = {
    'v1': (
        '41574152010000000000000400000259000200020005003200000033000000340000003500000036000000370000003800000039'
        '0000000a0000000b0000000c0000000d0000000e0000000f00000010000000110000001200000013000000140000001500000016'
        '0000001700000018000000190000001a0000001b0000001c0000001d0000001e0000001f00000020000000210000002200000023'
        '000000240000424800004248000041a0000041a0000042c8000042c80000c81e0a05002800000000025a00040002000400140000'
        '001400000014000000140000001400000014000000140000001400000028000000050000000f00000028000000050000000f0000'
        '0028000000050000000f00000028000000050000000f00000028000000050000000f00000028000000050000000f000000280000'
        '00050000000f00000028000000050000000f00000028000000050000000f000041f0000041f00000000000000000000042700000'
        '427000004d640000000000000000025b000100020005003700000033000000340000003500000036000000370000003800000039'
        '0000000a0000000b0000000c0000000d0000000e0000000f00000010000000110000001200000013000000140000001500000016'
        '0000001700000018000000190000001a0000001b0000001c0000001d0000001e0000001f00000020000000210000002200000023'
        '000000240000424800004248000041a0000041a0000042c8000042c800001e5a0a05002800000000025c00020002000500370000'
        '00330000003400000035000000360000003700000038000000390000000a0000000b0000000c0000000d0000000e0000000f0000'
        '00100000001100000012000000130000001400000015000000160000001700000018000000190000001a0000001b0000001c0000'
        '001d0000001e0000001f00000020000000210000002200000023000000240000424800004248000041a0000041a0000042c80000'
        '42c80000ff1e0a0500280000'),
    'v2': (
        '41574152020000000000000400000259000200020005003200000033000000340000003500000036000000370000003800000039'
        '0000000a0000000b0000000c0000000d0000000e0000000f00000010000000110000001200000013000000140000001500000016'
        '0000001700000018000000190000001a0000001b0000001c0000001d0000001e0000001f00000020000000210000002200000023'
        '000000240000424800004248000041a0000041a0000042c8000042c80000c81e0a0500280000000000000000025a000400120004'
        '00140000001400000014000000140000001400000014000000140000001400000028000000050000000f00000028000000050000'
        '000f00000028000000050000000f00000028000000050000000f00000028000000050000000f00000028000000050000000f0000'
        '0028000000050000000f00000028000000050000000f00000028000000050000000f000041f0000041f000000000000000000000'
        '42700000427000004d64000000000000000002590000025b00010002000500370000003300000034000000350000003600000037'
        '00000038000000390000000a0000000b0000000c0000000d0000000e0000000f0000001000000011000000120000001300000014'
        '00000015000000160000001700000018000000190000001a0000001b0000001c0000001d0000001e0000001f0000002000000021'
        '0000002200000023000000240000424800004248000041a0000041a0000042c8000042c800001e5a0a0500280000000000000000'
        '025c0002000200050037000000330000003400000035000000360000003700000038000000390000000a0000000b0000000c0000'
        '000d0000000e0000000f000000100000001100000012000000130000001400000015000000160000001700000018000000190000'
        '001a0000001b0000001c0000001d0000001e0000001f000000200000002100000022000000230000002400004248000042480000'
        '41a0000041a0000042c8000042c80000ff1e0a050028000000000000'),
    'v3': (
        '41574152030000000000000400000259000200020005003200000033000000340000003500000036000000370000003800000039'
        '0000000a0000000b0000000c0000000d0000000e0000000f00000010000000110000001200000013000000140000001500000016'
        '0000001700000018000000190000001a0000001b0000001c0000001d0000001e0000001f00000020000000210000002200000023'
        '000000240000424800004248000041a0000041a0000042c8000042c80000c81e0a050028000000000000000000025a0004001200'
        '0400140000001400000014000000140000001400000014000000140000001400000028000000050000000f000000280000000500'
        '00000f00000028000000050000000f00000028000000050000000f00000028000000050000000f00000028000000050000000f00'
        '000028000000050000000f00000028000000050000000f00000028000000050000000f000041f0000041f0000000000000000000'
        '0042700000427000004d6400000000000000000259000000025b0001000200050037000000330000003400000035000000360000'
        '003700000038000000390000000a0000000b0000000c0000000d0000000e0000000f000000100000001100000012000000130000'
        '001400000015000000160000001700000018000000190000001a0000001b0000001c0000001d0000001e0000001f000000200000'
        '00210000002200000023000000240000424800004248000041a0000041a0000042c8000042c800001e5a0a050028010000000000'
        '0002ffff0101ffff0000025c0002000200050037000000330000003400000035000000360000003700000038000000390000000a'
        '0000000b0000000c0000000d0000000e0000000f0000001000000011000000120000001300000014000000150000001600000017'
        '00000018000000190000001a0000001b0000001c0000001d0000001e0000001f0000002000000021000000220000002300000024'
        '0000424800004248000041a0000041a0000042c8000042c80000ff1e0a05002800000000000000'),
    'awas': (
        '41574153010000040000000002590002000200050032000000330000003400000035000000360000003700000038000000390000'
        '000a0000000b0000000c0000000d0000000e0000000f000000100000001100000012000000130000001400000015000000160000'
        '001700000018000000190000001a0000001b0000001c0000001d0000001e0000001f000000200000002100000022000000230000'
        '00240000424800004248000041a0000041a0000042c8000042c80000c81e0a05002800000000025a000400120004001400000014'
        '00000014000000140000001400000014000000140000001400000028000000050000000f00000028000000050000000f00000028'
        '000000050000000f00000028000000050000000f00000028000000050000000f00000028000000050000000f0000002800000005'
        '0000000f00000028000000050000000f00000028000000050000000f000041f0000041f000000000000000000000427000004270'
        '00004d640000000000000000025b0001000200050037000000330000003400000035000000360000003700000038000000390000'
        '000a0000000b0000000c0000000d0000000e0000000f000000100000001100000012000000130000001400000015000000160000'
        '001700000018000000190000001a0000001b0000001c0000001d0000001e0000001f000000200000002100000022000000230000'
        '00240000424800004248000041a0000041a0000042c8000042c800001e5a0a05002801000002ffff0000025c0002000200050037'
        '000000330000003400000035000000360000003700000038000000390000000a0000000b0000000c0000000d0000000e0000000f'
        '000000100000001100000012000000130000001400000015000000160000001700000018000000190000001a0000001b0000001c'
        '0000001d0000001e0000001f00000020000000210000002200000023000000240000424800004248000041a0000041a0000042c8'
        '000042c80000ff1e0a0500280000'),
}


def compile_harness(tmp, src):
    (tmp / 'h.c').write_text(HARNESS, encoding='utf-8')
    built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wno-unused-parameter', '-Wshadow',
                            '-fsanitize=undefined,address', '-fno-sanitize-recover=all', '-I' + str(src),
                            str(tmp / 'h.c'), str(src / 'aw_actorstate.c'), '-o', str(tmp / 'h')],
                           capture_output=True, text=True)
    assert built.returncode == 0, built.stdout + built.stderr
    return tmp / 'h'


def run(binary, *args):
    r = subprocess.run([str(binary), *[str(a) for a in args]], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout.splitlines()


def make_old_saves():
    """The OLD_SAVES lines of the tree this file sits in (run once in a tree of the build before)."""
    prog, raw, _ = build(hello_bytes())
    tmp = Path(tempfile.mkdtemp(prefix='aw-hello-old-'))
    try:
        (tmp / 'a.awm').write_bytes(raw)
        for line in run(compile_harness(tmp, ROOT / 'engine/aga/src'), tmp / 'a.awm', 'old',
                        prog.actors.item_index['test_cuirass']):
            print(line)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class HelloTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prog, cls.raw, _ = build(hello_bytes())
        cls.f = awms.read(cls.raw)
        cls.t = cls.prog.actors

    def test_the_row_keeps_hello_whole(self):
        actb, rows = self.f['ACTB'], self.f['ACTB_rows']
        self.assertEqual(len(actb), actors.ACTB_BYTES * rows)
        self.assertEqual(actors.ACTB_BYTES, 98)
        row = self.t.actor('hello_npc')
        self.assertEqual(actors.read_actor(actb, row, rows)['hello'], 300)
        at = actors.ACTB_BYTES * row
        self.assertEqual((actb[at + 49], struct.unpack_from('>H', actb, at + 96)[0]), (255, 300))
        self.assertEqual(actors.read_actor(actb, self.t.actor('fixed_npc'), rows)['hello'], 30)

    def test_a_table_before_it_reads_as_it_did(self):
        f = awms.read(old_table(self.raw))
        actb, rows = f['ACTB'], f['ACTB_rows']
        self.assertEqual(actors.actb_row_bytes(actb, rows), 96)
        new = actors.read_actor(self.f['ACTB'], self.t.actor('hello_npc'), rows)
        old = actors.read_actor(actb, self.t.actor('hello_npc'), rows)
        self.assertEqual(old['hello'], 255)
        self.assertEqual(dict(old, hello=300), new)


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class HelloEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prog, raw, _ = build(hello_bytes())
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-hello-'))
        (cls.tmp / 'a.awm').write_bytes(raw)
        (cls.tmp / 'old.awm').write_bytes(old_table(raw))
        h = compile_harness(cls.tmp, ROOT / 'engine/aga/src')
        cls.out = run(h, cls.tmp / 'a.awm', 'test')
        cls.old_table = run(h, cls.tmp / 'old.awm', 'table')
        names = []
        for tag in ('v1', 'v2', 'v3', 'awas'):
            (cls.tmp / tag).write_bytes(bytes.fromhex(OLD_SAVES[tag]))
            names.append(cls.tmp / tag)
        cls.loaded = run(h, cls.tmp / 'a.awm', 'load', *names)[1:]   # (after its table line)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_get_hello_from_the_table(self):
        # the actor table's route: 300 whole (the build before: 255); a table before v0.0.76 still reads its byte
        self.assertEqual(self.out[0], 'table 300 30')
        self.assertEqual(self.old_table, ['table 255 30'])

    def test_get_hello_from_the_area_stat_block(self):
        # the stat block has kept Hello in 16 bits since v0.0.61; the live record now takes it whole (before: 255)
        self.assertEqual(self.out[1], 'block 300')

    def test_set_and_mod_hello(self):
        # SetHello 300 and 70000 (the record's range: 65535), -5 (0); ModHello +100 on 300, then -1000; SetFight 300
        # stays a byte (255). The build before: 255 255 0, 255 0, 255.
        self.assertEqual(self.out[2], 'set 300 65535 0 mod 400 0 fight 255')

    def test_a_saved_game_keeps_hello_whole(self):
        # no Hello above 255: version 1, 12 + 182 bytes, the bytes a save always had; with the person of Hello 300:
        # version 4, 12 + 2 x (183 + 4 + 1); read back whole; the refusals add nothing; an AWAS1 block keeps 255
        self.assertEqual(self.out[3], 'save v1 bytes 194 | v4 bytes 388 need 388 back 1 30 300 refused 0 live 0 awas 255')

    def test_the_saves_of_the_build_before_load_unchanged(self):
        self.assertEqual([bytes.fromhex(OLD_SAVES[t])[:5] for t in ('v1', 'v2', 'v3', 'awas')],
                         [b'AWAR\x01', b'AWAR\x02', b'AWAR\x03', b'AWAS\x01'])
        # 601 SetHello 200, 602 SetHello 77, 603 its 30, 604 the 255 that build's table held: each as it was saved
        self.assertEqual(self.loaded, ['load 1 200 77 30 255'] * 4)


if __name__ == '__main__':
    unittest.main()
