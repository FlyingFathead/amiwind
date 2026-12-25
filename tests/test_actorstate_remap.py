# SPDX-License-Identifier: GPL-3.0-only
"""SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76 (v0.0.76): a save's changed actor records, dead counts, the player's spell
changes and the levelled picks are read on another build's actor table by what does not change between builds (the
reference and the record id), never by the saved table's row numbers. Two actor tables built from the same small
synthetic game data (no game data in the repo) in different orders: table B has an actor whose id sorts first and an
item and a spell first met in it, so every actor, item and spell row moves; an actor and an item of table A are not in
B. The engine's aw_actorstate.c runs natively on both (docs/SAVEGAME_PLAN.md "Saves of another actor table")."""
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

from test_actorstate import build, master_bytes, npco, npcs, record, sub  # noqa: E402


def npc(ident, *carried):
    return record('NPC_', sub('NAME', ident), sub('RNAM', 'Test Race'), sub('CNAM', 'Test Class'),
                  sub('NPDT', struct.pack('<hBBb3si', 3, 60, 0, -1, b'\0' * 3, 7)), sub('FLAG', struct.pack('<I', 0x18)),
                  *carried)


def table_a():
    """The older build: the synthetic game data and an NPC (zzz_gone) carrying an item (gone_ring) the later one lacks."""
    return build(record('MISC', sub('NAME', 'gone_ring')) + npc('zzz_gone', npco(1, 'gone_ring')))


def table_b():
    """The later build: an NPC whose id sorts first (every actor row one on) carrying an item and knowing a spell first
    met in it (every item and spell row after them moved), the game data after it."""
    first = (record('MISC', sub('NAME', 'aaa_coin')) + record('SPEL', sub('NAME', 'aaa spell'),
                                                               sub('SPDT', struct.pack('<3i', 0, 5, 0))) +
             npc('aaa_first', npco(1, 'aaa_coin'), npco(1, 'test_ring'), npcs('aaa spell'), npcs('other spell')))
    return build(first + master_bytes(), base=False)


HARNESS = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include "aw_actorstate.h"
static unsigned char *file,*fa,*fb;static long size,sa,sb;
static int rd(void *c,uint32_t off,void *out,uint32_t n){(void)c;if(off+n>(uint32_t)size)return 1;memcpy(out,file+off,n);return 0;}
static const aw_actorstate_io_t io={rd,NULL};
#define P(...) printf(__VA_ARGS__)
static unsigned char *load(const char *path,long *n){
    FILE *f=fopen(path,"rb");unsigned char *b;
    if(!f)exit(2);
    fseek(f,0,SEEK_END);*n=ftell(f);fseek(f,0,SEEK_SET);b=malloc(*n);
    if(fread(b,1,*n,f)!=(size_t)*n)exit(2);
    fclose(f);return b;
}
static void use(unsigned char *f,long n){file=f;size=n;if(!AW_ActorStateOpen(file,(uint32_t)size,&io))exit(3);}
/* the open table's item and spell rows by id, by a scan (the engine asks the build's sorted indexes, AIDX and ASPX) */
static int item_row(void *c,const char *id){
    char s[64];int r;(void)c;
    for(r=0;AW_ActorItemId(r,s,sizeof(s));r++)if(!strcasecmp(s,id))return r;
    return -1;
}
static int spell_row(void *c,const char *id){
    char s[64];int r;(void)c;
    for(r=0;r<AW_ActorSpellCount();r++)if(AW_ActorSpellId(r,s,sizeof(s)) && !strcasecmp(s,id))return r;
    return -1;
}
/* the later game's placed references (the build's identity table: key -> record id); 999 is gone from it, 1235 is
 * another record now */
static const struct {uint32_t ref;const char *id;} refs[]={{77,"test_rat"},{1234,"fixed_npc"},{555,"zzz_gone"},
                                                          {4000,"fixed_npc"},{1235,"test_rat"},{0,NULL}};
static int ref_ok(void *c,uint32_t r,const char *id){
    int i;(void)c;
    for(i=0;refs[i].id;i++)if(refs[i].ref==r)return !strcasecmp(refs[i].id,id);
    return 0;
}
static const char *base_id(const aw_actor_t *a){
    static char s[64];aw_actor_base_t b;
    strcpy(s,"-");
    if(a && AW_ActorBase(a->base,&b))AW_ActorString((int)b.id,s,sizeof(s));
    return s;
}
static float health(const aw_actor_t *a){return a?AW_ActorStat(a,AWA_HEALTH):-1.0f;}
static unsigned u32be(const unsigned char *p){return ((unsigned)p[0]<<24)|((unsigned)p[1]<<16)|((unsigned)p[2]<<8)|p[3];}
int main(int argc,char **argv){
    static unsigned char counts[8192],recs[65536],pl[1024],ids[16384],ids2[64],one[4096],dup[8192],ids3[4096],ids4[16384];
    char line[720];aw_actor_t *x,*y;int nc,nr,np,ni,n1,nid,k,k1,k2,k3,extra[2],at,i;unsigned long left;
    int a_fixed,a_rat,a_gone,a_auto,a_player,ring_a,gone_ring_a,spell_a,other_a,auto_a;
    int b_fixed,b_rat,b_auto,b_player,ring_b,spell_b,other_b,auto_b;
    aw_actor_remap_io_t rio={item_row,spell_row,ref_ok,NULL};
    fa=load(argv[1],&sa);fb=load(argv[2],&sb);
    /* the older build: a dead rat, a hurt NPC with an item and spell change, an NPC of an id the later build lacks, two
     * records whose references will not be there as these records, the player's own spell, two levelled picks */
    use(fa,sa);
    a_fixed=AW_ActorFind("fixed_npc");a_rat=AW_ActorFind("test_rat");a_gone=AW_ActorFind("zzz_gone");
    a_auto=AW_ActorFind("auto_npc");a_player=AW_ActorFind("player");
    ring_a=item_row(NULL,"test_ring");gone_ring_a=item_row(NULL,"gone_ring");
    spell_a=spell_row(NULL,"test spell");other_a=spell_row(NULL,"other spell");auto_a=spell_row(NULL,"auto spell");
    AW_ActorKill(AW_ActorGet(77,a_rat,1));
    y=AW_ActorGet(1234,a_fixed,1);AW_ActorModCurrent(y,AWA_HEALTH,-20);AW_ActorAddItem(y,ring_a,3);
    AW_ActorAddItem(y,gone_ring_a,1);AW_ActorRemoveSpell(y,spell_a);AW_ActorAddSpell(y,other_a);
    AW_ActorRemoveItem(y,item_row(NULL,"test_cuirass"),1);   /* its worn set differs: the cuirass slot empty */
    {int s[AW_ACTOR_SLOTS];AW_ActorWornSlots(y,s);
     P("A worn cuirass %d right %d\n",s[AW_ACTOR_SLOT_CUIRASS],s[AW_ACTOR_SLOT_RIGHT]==item_row(NULL,"test_sword"));}
    AW_ActorModCurrent(AW_ActorGet(555,a_gone,1),AWA_HEALTH,-5);
    AW_ActorModCurrent(AW_ActorGet(999,a_fixed,1),AWA_HEALTH,-6);
    AW_ActorModCurrent(AW_ActorGet(1235,a_fixed,1),AWA_HEALTH,-7);
    AW_ActorAddSpell(AW_ActorPlayer(),auto_a);
    nc=AW_ActorStateExportCounts(counts,sizeof(counts));nr=AW_ActorStateExportRecords(recs,sizeof(recs));
    np=AW_ActorPlayerSpellsExport(pl,sizeof(pl));
    extra[0]=a_auto;extra[1]=a_gone;   /* the rows two levelled lists rolled (the world change list's picks) */
    ni=AW_ActorStateIdsExport(ids,sizeof(ids),extra,2);
    P("A rows %d %d %d %d %d items %d %d spells %d %d %d | rat dead %.0f count %d | 1234 health %.0f ring %d gone %d "
      "spells %d %d | blocks %d %d %d ids %d small %d none %d same %d bytes %d\n",
      a_fixed,a_rat,a_gone,a_auto,a_player,ring_a,gone_ring_a,spell_a,other_a,auto_a,
      AW_ActorStat(AW_ActorGet(77,a_rat,0),AWA_DEAD),AW_ActorDeadCount(a_rat),health(y),AW_ActorItemCount(y,ring_a),
      AW_ActorItemCount(y,gone_ring_a),AW_ActorHasSpell(y,spell_a),AW_ActorHasSpell(y,other_a),nc,nr,np,ni,
      AW_ActorStateIdsExport(ids2,20,extra,2),AW_ActorStateIdsBytes(counts,nc),AW_ActorStateIdsSame(ids,ni),
      AW_ActorStateIdsBytes(ids,ni));
    {int c[3];for(k=0;k<3;k++)c[k]=(ids[2+2*k]<<8)|ids[3+2*k];
     P("ids version %d actors %d items %d spells %d file %u rows %u %u %u end %.4s length %u\n",ids[0],c[0],c[1],c[2],
       u32be(ids+8),(ids[12]<<8)|ids[13],(ids[14]<<8)|ids[15],(ids[16]<<8)|ids[17],ids+ni-4,u32be(ids+ni-8));}
    /* the same table reopened: its own ids, read as they are */
    use(fa,sa);k=AW_ActorStateRemapBegin(ids,ni,&rio);
    P("A again same %d identity %d\n",AW_ActorStateIdsSame(ids,ni),k && AW_ActorStateRemapIdentity());
    (void)AW_ActorStateRemapEnd(NULL,0);
    /* the later build. First the route without ids, as a save made before v0.0.76 still takes: the saved rows read as
     * this table's put the records and counts on other actors, so they are dropped whole */
    use(fb,sb);
    b_fixed=AW_ActorFind("fixed_npc");b_rat=AW_ActorFind("test_rat");b_auto=AW_ActorFind("auto_npc");
    b_player=AW_ActorFind("player");
    ring_b=item_row(NULL,"test_ring");spell_b=spell_row(NULL,"test spell");other_b=spell_row(NULL,"other spell");
    auto_b=spell_row(NULL,"auto spell");
    P("B rows %d %d %d %d gone %d items %d gone %d spells %d %d %d same %d\n",b_fixed,b_rat,b_auto,b_player,
      AW_ActorFind("zzz_gone")==AW_ACTOR_NONE,ring_b,item_row(NULL,"gone_ring"),spell_b,other_b,auto_b,
      AW_ActorStateIdsSame(ids,ni));
    k1=AW_ActorStateImport(counts,nc);k2=AW_ActorStateImportRecords(recs,nr);
    x=AW_ActorGet(77,AW_ACTOR_NONE,0);y=AW_ActorGet(1234,AW_ACTOR_NONE,0);
    P("rows as saved %d %d | 77 is %s",k1,k2,base_id(x));P(" 1234 is %s | dead counts rat %d player %d",base_id(y),
      AW_ActorDeadCount(b_rat),AW_ActorDeadCount(b_player));
    AW_ActorStateDropAll();
    P(" | dropped: rat dead %.0f count %d 1234 %d\n",AW_ActorGet(77,b_rat,0)?AW_ActorStat(AW_ActorGet(77,b_rat,0),AWA_DEAD):0.0f,
      AW_ActorDeadCount(b_rat),AW_ActorGet(1234,AW_ACTOR_NONE,0)!=NULL);
    /* with the save's ids: by reference and record id */
    k=AW_ActorStateRemapBegin(ids,ni,&rio);
    P("remap %d open %d identity %d picks %d %d %d %d %d\n",k,AW_ActorStateRemapOpen(),AW_ActorStateRemapIdentity(),
      AW_ActorStateRemapPick(2+a_rat)-2==b_rat,
      AW_ActorStateRemapPick(2+a_auto)-2==b_auto,AW_ActorStateRemapPick(2+a_gone),AW_ActorStateRemapPick(1),
      AW_ActorStateRemapPick(0));
    k1=AW_ActorStateImport(counts,nc);k2=AW_ActorStateImportRecords(recs,nr);k3=AW_ActorPlayerSpellsImport(pl,np);
    x=AW_ActorGet(77,AW_ACTOR_NONE,0);y=AW_ActorGet(1234,AW_ACTOR_NONE,0);
    P("by id %d %d %d | 77 is %s dead %.0f | dead counts rat %d player %d",k1,k2,k3,base_id(x),
      x?AW_ActorStat(x,AWA_DEAD):-1.0f,AW_ActorDeadCount(b_rat),AW_ActorDeadCount(b_player));
    P(" | 1234 is %s health %.0f ring %d spells %d %d",base_id(y),health(y),y?AW_ActorItemCount(y,ring_b):-1,
      y?AW_ActorHasSpell(y,spell_b):-1,y?AW_ActorHasSpell(y,other_b):-1);
    {int s[AW_ACTOR_SLOTS];if(y)AW_ActorWornSlots(y,s);
     P(" | worn cuirass %d right %d",y?s[AW_ACTOR_SLOT_CUIRASS]:-9,y && s[AW_ACTOR_SLOT_RIGHT]==item_row(NULL,"test_sword"));}
    P(" | 555 %d 999 %d 1235 %d | player auto %d\n",AW_ActorGet(555,AW_ACTOR_NONE,0)!=NULL,
      AW_ActorGet(999,AW_ACTOR_NONE,0)!=NULL,AW_ActorGet(1235,AW_ACTOR_NONE,0)!=NULL,
      AW_ActorHasSpell(AW_ActorPlayer(),auto_b));
    left=AW_ActorStateRemapEnd(line,sizeof(line));
    P("end %lu open %d row %d\n%s\n",left,AW_ActorStateRemapOpen(),AW_ActorStateRemapRow(a_rat),line);
    /* a save made before v0.0.76 (no ids): no remap; the dead counts block is not an id table */
    P("old save begin %d open %d same %d\n",AW_ActorStateRemapBegin(counts,nc,&rio),AW_ActorStateRemapOpen(),
      AW_ActorStateIdsSame(counts,nc));
    /* two records of one reference and base in a block: which is meant cannot be told, both left out */
    use(fa,sa);
    AW_ActorModCurrent(AW_ActorGet(4000,a_fixed,1),AWA_HEALTH,-3);
    n1=AW_ActorStateExportRecords(one,sizeof(one));nid=AW_ActorStateIdsExport(ids3,sizeof(ids3),NULL,0);
    memcpy(dup,one,(size_t)n1);memcpy(dup+n1,one+12,(size_t)(n1-12));dup[11]=2;
    use(fb,sb);
    k=AW_ActorStateRemapBegin(ids3,nid,&rio);k1=AW_ActorStateImportRecords(dup,2*n1-12);
    P("twice %d %d 4000 %d",k,k1,AW_ActorGet(4000,AW_ACTOR_NONE,0)!=NULL);
    left=AW_ActorStateRemapEnd(line,sizeof(line));P(" left %lu\n%s\n",left,line);
    /* the save's ids name one saved row twice (another table's two ids): its records match nothing */
    memcpy(ids4,ids,(size_t)ni);
    for(at=18,i=0;i<((ids4[2]<<8)|ids4[3]);i++,at+=3+ids4[at+2])
        if(ids4[at+2]==8 && !memcmp(ids4+at+3,"zzz_gone",8)){ids4[at]=(unsigned char)(a_fixed>>8);ids4[at+1]=(unsigned char)a_fixed;}
    AW_ActorStateImport(NULL,0);
    k=AW_ActorStateRemapBegin(ids4,ni,&rio);k1=AW_ActorStateImportRecords(recs,nr);
    P("ambiguous %d %d 1234 %d 77 %d",k,k1,AW_ActorGet(1234,AW_ACTOR_NONE,0)!=NULL,AW_ActorGet(77,AW_ACTOR_NONE,0)!=NULL);
    left=AW_ActorStateRemapEnd(line,sizeof(line));P(" left %lu\n%s\n",left,line);
    /* a cut block is no id table, and nothing opens */
    P("cut %d %d\n",AW_ActorStateIdsBytes(ids,ni-1),AW_ActorStateRemapBegin(ids+1,ni-1,&rio));
    AW_ActorStateClose();free(fa);free(fb);(void)argc;return 0;
}
'''


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class OtherTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a, raw_a, _ = table_a()
        cls.b, raw_b, _ = table_b()
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-actorstate-remap-'))
        (cls.tmp / 'a.awm').write_bytes(raw_a)
        (cls.tmp / 'b.awm').write_bytes(raw_b)
        (cls.tmp / 'h.c').write_text(HARNESS, encoding='utf-8')
        src = ROOT / 'engine/aga/src'
        built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wno-unused-parameter', '-Wshadow',
                                '-fsanitize=undefined,address', '-fno-sanitize-recover=all', '-I' + str(src),
                                str(cls.tmp / 'h.c'), str(src / 'aw_actorstate.c'), '-o', str(cls.tmp / 'h')],
                               capture_output=True, text=True)
        assert built.returncode == 0, built.stdout + built.stderr
        r = subprocess.run([str(cls.tmp / 'h'), str(cls.tmp / 'a.awm'), str(cls.tmp / 'b.awm')],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        cls.out = r.stdout.splitlines()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def line(self, start):
        return next(l for l in self.out if l.startswith(start))

    def test_the_two_tables_differ_in_every_row_kind(self):
        # the fixture's point: what a save names by row is another thing in the later table
        a, b = self.a.actors, self.b.actors
        for ident in ('fixed_npc', 'test_rat', 'auto_npc', 'player'):
            self.assertNotEqual(a.actor(ident), b.actor(ident), ident)
        self.assertNotEqual(a.item_index['test_ring'], b.item_index['test_ring'])
        self.assertNotEqual(a.spell_index['other spell'], b.spell_index['other spell'])
        self.assertIsNone(b.actor('zzz_gone'))
        self.assertNotIn('gone_ring', b.item_index)
        A = self.line('A rows ').split()
        self.assertEqual([int(v) for v in A[2:7]], [a.actor(i) for i in ('fixed_npc', 'test_rat', 'zzz_gone',
                                                                          'auto_npc', 'player')])
        B = self.line('B rows ').split()
        self.assertEqual([int(v) for v in B[2:6]], [b.actor(i) for i in ('fixed_npc', 'test_rat', 'auto_npc', 'player')])
        self.assertEqual(B[7], '1')   # zzz_gone is not in the later table

    def test_the_ids_block(self):
        # the saved rows' ids: the changed records' bases, items and spells, the dead count's actor, the player's
        # spell change and the two picks; this table's file size and row counts; closed by its length and "AWID"
        A = self.line('A rows ')
        self.assertIn('rat dead 1 count 1', A)
        self.assertTrue(A.endswith(' small -1 none -1 same 1 bytes %s' % A.split(' ids ')[1].split()[0]), A)
        ids = self.line('ids ')
        a = self.a.actors
        # the actors: fixed_npc, test_rat, zzz_gone, auto_npc (its pick) and the player is not named (its spells
        # are rows of spells); the items: test_ring, gone_ring and test_cuirass (the item change taking it off; its
        # worn record's empty slot names none, the sword it holds as its start set is not saved; gold never); the
        # spells: test spell, other spell and auto spell (the player's)
        self.assertTrue(ids.startswith('ids version 1 actors 4 items 3 spells 3 file '), ids)
        self.assertIn(' rows %d %d %d end AWID' % (len(a.rows), len(a.items), len(a.spells)), ids)
        # the same table: its ids say so, and a remap of them changes nothing (a build whose scripts changed and
        # whose actor table did not reads the save as it is)
        self.assertEqual(self.line('A again '), 'A again same 1 identity 1')
        self.assertTrue(self.line('B rows ').endswith(' same 0'))

    def test_without_ids_the_rows_name_other_actors_and_are_dropped(self):
        # the route of a save made before v0.0.76 (and before it of every save of another build): read as this
        # table's rows the dead rat's record is the player's base and the hurt NPC's another NPC's, the rat's dead
        # count lands on the player's row; so every record and count is dropped, and who is dead and hurt is lost
        line = self.line('rows as saved ')
        self.assertEqual(line, 'rows as saved 1 1 | 77 is player 1234 is auto_npc | dead counts rat 0 player 1 '
                               '| dropped: rat dead 0 count 0 1234 0')

    def test_by_reference_and_record_id(self):
        # OpenMW's rule (cellstore.cpp readReferenceCollection): a state goes to the reference with the same key AND
        # the same record id. The rat is dead again, its dead count on its own row; the NPC hurt as saved, its three
        # rings and its spell changes on this table's rows; the player's spell; the picks mapped (a gone one 0, a
        # "nothing rolled" kept)
        self.assertEqual(self.line('remap '), 'remap 1 open 1 identity 0 picks 1 1 0 1 0')
        line = self.line('by id ')
        A = self.line('A rows ')
        hurt = A.split('1234 health ')[1].split()[0]
        rings = A.split(' ring ')[1].split()[0]
        self.assertEqual((hurt, rings), ('30', '4'))   # 50 - 20; the levelled ring and the three given
        # its worn record (AWAR version 3): the cuirass taken off stays off, the sword held is this table's sword
        self.assertEqual(self.line('A worn '), 'A worn cuirass -1 right 1')
        self.assertEqual(line, 'by id 1 1 1 | 77 is test_rat dead 1 | dead counts rat 1 player 0 | 1234 is Fixed_NPC '
                               'health %s ring %s spells 0 1 | worn cuirass -1 right 1 | 555 0 999 0 1235 0 '
                               '| player auto 1' % (hurt, rings))

    def test_what_is_left_out_is_counted_and_named(self):
        self.assertEqual(self.line('end '), 'end 4 open 0 row -1')
        report = self.out[self.out.index(self.line('end ')) + 1]
        # kept: the rat and the NPC 1234; left out: the record of an id the later build lacks, one whose reference is
        # not in its game, one whose reference holds another record now, the item the later build lacks, the pick
        # of the gone id (the picks are counted on the world change list's line too, not in END's count)
        self.assertEqual(report, 'Actor records matched by reference and record id: 2 kept, 3 left out; dead counts 1 '
                                 'kept, 0 left out; item and spell changes left out 1; levelled rolls 3 kept, 1 left '
                                 'out; left out: zzz_gone levelled roll (no longer in the game data), gone_ring change '
                                 '(no longer in the game data), zzz_gone reference 555 (no longer in the game data), '
                                 'fixed_npc reference 999 (its reference is not in this game or holds another record), '
                                 'fixed_npc reference 1235 (its reference is not in this game or holds another '
                                 'record).')

    def test_a_save_without_ids_opens_nothing(self):
        self.assertEqual(self.line('old save '), 'old save begin 0 open 0 same -1')
        self.assertEqual(self.line('cut '), 'cut -1 0')

    def test_two_records_of_one_reference_are_both_left_out(self):
        self.assertEqual(self.line('twice '), 'twice 1 1 4000 0 left 2')
        report = self.out[self.out.index(self.line('twice ')) + 1]
        self.assertIn('0 kept, 2 left out', report)
        self.assertIn('fixed_npc reference 4000 (two records of one reference), fixed_npc reference 4000 (two records '
                      'of one reference)', report)

    def test_a_saved_row_named_twice_matches_nothing(self):
        # the ids name fixed_npc's saved row twice: its four records go (never onto either id), the rat stays
        self.assertEqual(self.line('ambiguous '), 'ambiguous 1 1 1234 0 77 1 left 4')
        report = self.out[self.out.index(self.line('ambiguous ')) + 1]
        self.assertIn('1 kept, 4 left out', report)
        self.assertIn('fixed_npc reference 1234 (ambiguous)', report)


class SourceTests(unittest.TestCase):
    """The engine's wiring: the ids last in the actor block, read before the list migrates, the remap closed at the
    spawn's end with its line, the 256 KB block leaves them out with a line."""

    @staticmethod
    def code(name):
        return (ROOT / 'engine/aga/src' / name).read_text(encoding='utf-8', errors='replace')

    def test_the_spawn_order(self):
        save = self.code('aw_save.c')
        spawn = save[save.index('void AW_SaveSpawn(void)'):]
        spawn = spawn[:spawn.index('\n}\n')]
        self.assertLess(spawn.index('aw_save_actor_ids(pending_changes.actors,pending_changes.actor_bytes,pending_other)'),
                        spawn.index('if(pending_other)migrate_loaded();'))
        self.assertLess(spawn.index('aw_save_script_import(&aw_ledger);'), spawn.index('aw_save_drop_actor_records()'))
        self.assertIn('if(pending_other || remapped){', spawn)

    def test_the_host(self):
        host = self.code('aw_mwhost.c')
        export = host[host.index('static int actors_export(unsigned char *out,int capacity){'):]
        export = export[:export.index('\n}\n')]
        self.assertLess(export.index('aw_mwscript_packages_export(out+n+s+t'), export.index('actor_ids_export(out+n+s+t'))
        self.assertIn('if(ids==-1 && capacity<AW_SAVE_ACTOR_MAX_BYTES)', export)
        self.assertIn('Saved actor table ids left out (%s): a later build drops this save\'s changed actors.', export)
        self.assertIn('if(ids>0 && (unsigned long)ids<=tail)tail-=(unsigned long)ids;', host)
        self.assertIn('aw_save_actor_ids=save_actor_ids;', host)
        self.assertIn('io.reference_ok=other?remap_reference_ok:NULL;', host)
        self.assertIn('if(!other && AW_ActorStateRemapIdentity()){(void)AW_ActorStateRemapEnd(NULL,0);return 0;}', host)
        self.assertIn('return (flags&AW_REFS_LEVELLED) || record==AW_LedgerNameHash(base_id);', host)
        self.assertIn('if(other)aw_ledger_pick_map=AW_ActorStateRemapPick;', host)
        self.assertIn('(!aw_save_migrating || AW_ActorStateRemapOpen())', host)
        ledger = self.code('aw_ledger.c')
        self.assertIn('int pick=aw_ledger_pick_map?aw_ledger_pick_map(a->pick):0;', ledger)


if __name__ == '__main__':
    unittest.main()
