# SPDX-License-Identifier: GPL-3.0-only
"""SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72 (v0.0.76): the width of the smoke's and the steam's puffs is the saved setting
aw_puff_width. 1, the default, draws what the game drew before the setting; 2 draws each puff twice its particle size
across, as the original draws a particle, and a steam puff 112 of 256 in the first half of its life. The rules (the
width, the levels, the plumes and the bubbles unchanged) are native-tested in tests/aga_efx_test.c puff_width_setting
(run by tests/test_effect_kinds.py); here: the see-through tables with width 1 are built, kept and handed out exactly
as before (the function of before compiled beside today's and asked the same in the same frames), the 112 table is
right, the setting is saved, read every frame and reaches the smoke table's puffs, and its help, the console page and
the effects checklist name it. None of this existed before: every check fails on the old code."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


def body(text, head):
    start = text.index(head)
    return text[start:text.index('\n}\n', start) + 3]


# AW_EfxSeeThrough as it was before the setting (aw_efx_world.c up to v0.0.76; v0.0.72 d4674c093), its names prefixed
OLD_SEE_THROUGH = r'''
typedef struct {unsigned char rgb[3],used;int built;double last;unsigned char table[2][256];} old_see_t;
static old_see_t old_sees[AW_EFX_SEE_COLOURS];
static int old_see_frame=-1,old_see_spent;
static const unsigned char *old_see_through(const unsigned char rgb[3],int level)
{
    int i,slot=-1,oldest=-1,e,lv,mix,k,c[3],base;old_see_t *s;
    if(!rgb || !host_basepal)return NULL;
    for(i=0;i<AW_EFX_SEE_COLOURS && slot<0;i++)
        if(old_sees[i].used && old_sees[i].rgb[0]==rgb[0] && old_sees[i].rgb[1]==rgb[1] && old_sees[i].rgb[2]==rgb[2])slot=i;
    if(slot<0){
        for(i=0;i<AW_EFX_SEE_COLOURS && slot<0;i++)if(!old_sees[i].used)slot=i;
        for(i=0;i<AW_EFX_SEE_COLOURS && slot<0;i++)
            if(old_sees[i].last<realtime && (oldest<0 || old_sees[i].last<old_sees[oldest].last))oldest=i;
        if(slot<0)slot=oldest;
        if(slot<0)return NULL;
        s=&old_sees[slot];s->rgb[0]=rgb[0];s->rgb[1]=rgb[1];s->rgb[2]=rgb[2];s->used=1;s->built=0;
    }
    s=&old_sees[slot];s->last=realtime;
    if(host_framecount!=old_see_frame){old_see_frame=host_framecount;old_see_spent=0;}
    while(s->built<512 && old_see_spent<AW_EFX_SEE_STEPS){
        e=s->built++;old_see_spent++;
        lv=e>>8;i=e&255;mix=lv?AW_EFX_SEE_33:AW_EFX_SEE_66;
        for(k=0;k<3;k++){base=host_basepal[i*3+k];c[k]=base+(rgb[k]-base)*mix/256;}
        s->table[lv][i]=(unsigned char)AW_UIColor(c[0],c[1],c[2]);
    }
    if(s->built<512)return NULL;
    return s->table[level==AW_EFX_SEE_66?0:1];
}
'''

HARNESS = r'''
#include <stdio.h>
#include <string.h>
#include "aw_efx.h"
typedef unsigned char byte;
byte *host_basepal;double realtime;int host_framecount;
int AW_UIColor(int r,int g,int b){return (r*3+g*5+b*7+(r>>2))&255;}   /* a fixed map of a colour to an index */
%(new)s
%(old)s
static void colour(int n,unsigned char rgb[3]){rgb[0]=(unsigned char)(n*20);rgb[1]=(unsigned char)(255-n*13);rgb[2]=(unsigned char)((n*71)&255);}
int main(void)
{
    static byte pal[768];unsigned char rgb[3],want[256];const unsigned char *a,*b;
    unsigned long calls=0,differ=0,ready=0,waits=0;unsigned seed=1;int f,k,i,c[3],frames;
    for(i=0;i<768;i++)pal[i]=(byte)((i*37+11)&255);
    host_basepal=pal;
    /* width 1: colours asked at the two levels, a few a frame, in the same order of both functions and the same
     * frames: the same answer every time, NULL or the same 256 entries. Long spells of five colours (each built in
     * time) and spells of twelve (more than the AW_EFX_SEE_COLOURS kept: colours replaced half built and when ready) */
    for(f=0;f<12000;f++){
        host_framecount=f;realtime=f*0.02;
        for(k=0;k<1+f%%3;k++){
            int level;
            seed=seed*1103515245u+12345u;
            colour((int)((seed>>16)%%(f%%1000<700?5:12)),rgb);level=(seed>>8)&1?AW_EFX_SEE_66:AW_EFX_SEE_33;
            a=AW_EfxSeeThrough(rgb,level);b=old_see_through(rgb,level);
            calls++;
            if((a==NULL)!=(b==NULL) || (a && memcmp(a,b,256)))differ++;
            if(a)ready++;else waits++;
        }
    }
    printf("width1 calls %%lu differ %%lu ready %%lu waits %%lu\n",calls,differ,ready,waits);
    /* width 2: a new colour's 112 table, asked every frame alone, is ready after 768 entries (the 66 and 33 ones
     * first, then its own) and holds the colour 112/256 of the way from each colour behind */
    colour(40,rgb);frames=0;
    for(f=100000;;f++){
        host_framecount=f;realtime=f*0.02;frames++;
        if((a=AW_EfxSeeThrough(rgb,AW_EFX_SEE_44))!=NULL)break;
        if(frames>1000)break;
    }
    for(i=0;i<256;i++){
        for(k=0;k<3;k++)c[k]=pal[i*3+k]+(rgb[k]-pal[i*3+k])*112/256;
        want[i]=(unsigned char)AW_UIColor(c[0],c[1],c[2]);
    }
    printf("wide frames %%d table %%s\n",frames,a && !memcmp(a,want,256)?"right":"wrong");
    /* and the same colour's 66 and 33 tables are still those of before */
    b=AW_EfxSeeThrough(rgb,AW_EFX_SEE_66);
    for(i=0;i<256;i++){
        for(k=0;k<3;k++)c[k]=pal[i*3+k]+(rgb[k]-pal[i*3+k])*171/256;
        want[i]=(unsigned char)AW_UIColor(c[0],c[1],c[2]);
    }
    printf("keeps 66 %%s\n",b && !memcmp(b,want,256)?"right":"wrong");
    return 0;
}
'''


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class SeeThroughTables(unittest.TestCase):
    def test_width_one_builds_and_hands_out_the_tables_of_before(self):
        text = (SRC / 'aw_efx_world.c').read_text(encoding='latin-1')
        start = text.index('typedef struct {unsigned char rgb[3],used;int built;double last;')
        new = text[start:text.index('\n}\n', text.index('const unsigned char *AW_EfxSeeThrough(', start)) + 3]
        with tempfile.TemporaryDirectory() as tmp:
            c = Path(tmp) / 'see.c'
            c.write_text(HARNESS % {'new': new, 'old': OLD_SEE_THROUGH}, encoding='utf-8')
            exe = Path(tmp) / 'see'
            subprocess.run(['cc', '-std=gnu89', '-O1', '-I', str(SRC), str(c), '-o', str(exe)], check=True,
                           capture_output=True, text=True)
            out = subprocess.run([str(exe)], check=True, capture_output=True, text=True).stdout
        lines = dict(line.split(' ', 1) for line in out.splitlines())
        words = lines['width1'].split()
        calls, differ, ready, waits = (int(words[i]) for i in (1, 3, 5, 7))
        self.assertEqual(differ, 0, out)
        self.assertGreater(calls, 15000)
        self.assertGreater(ready, 0)
        self.assertGreater(waits, 0)          # colours were built and replaced along the way, not only handed out
        self.assertEqual(lines['wide'], 'frames 48 table right', out)     # 768 entries, 16 a frame
        self.assertEqual(lines['keeps'], '66 right', out)


class TheSetting(unittest.TestCase):
    def test_saved_default_one_read_every_frame_indoors_too(self):
        atmos = (SRC / 'aw_atmos.c').read_text(encoding='latin-1')
        self.assertIn('static cvar_t aw_puff_width={"aw_puff_width","1",true};', atmos)
        self.assertIn('Cvar_RegisterVariable(&aw_puff_width);', body(atmos, 'void AW_AtmosInit(void)'))
        update = body(atmos, 'void AW_AtmosUpdate(void)')
        self.assertLess(update.index('AW_EfxPuffWidthSet((int)aw_puff_width.value);'),
                        update.index('if(cls.state!=ca_connected'))

    def test_the_smoke_tables_puffs_keep_their_width_of_before_at_one(self):
        draw = body((SRC / 'aw_atmos.c').read_text(encoding='latin-1'), 'static void smoke_draw(void)')
        self.assertIn('e->width=s->size*0.25f*scale;e->frame=frame;e->kind=s->faint?AW_EFX_STEAM:AW_EFX_SMOKE;\n'
                      '            if(AW_EfxPuffWidth()==2)e->width*=2.0f;', draw)
        self.assertIn('e->blend=AW_EfxSeeThrough(s->rgb,AW_EfxPuffLevel(frame,SMOKE_FRAMES,s->faint));', draw)

    def test_the_rules_hold_it(self):
        rules = (SRC / 'aw_efx_rules.c').read_text(encoding='latin-1')
        self.assertIn('void AW_EfxPuffWidthSet(int width) {puff_width=width==2?2:1;}', rules)
        emit = body(rules, 'int AW_EfxEmitTurned(')
        self.assertIn('w=d->width*AW_EFX_LOCAL*scale*(1.0f+age*AW_EFX_PUFF_GROW);\n'
                      '            if(puff_width==2)w*=2.0f;', emit)
        self.assertIn('#define AW_EFX_SEE_44 112', (SRC / 'aw_efx.h').read_text(encoding='latin-1'))

    def test_status_names_it(self):
        status = body((SRC / 'aw_efx_world.c').read_text(encoding='latin-1'), 'void AW_EfxWorldStatus(void)')
        self.assertIn('aw_puff_width', status)
        self.assertIn('AW_EfxPuffWidth()', status)


class TheDocs(unittest.TestCase):
    def test_help_line_console_page_and_checklist(self):
        rows = [line for line in (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
                if line.startswith('VIDEO|puff width|aw_puff_width|')]
        self.assertEqual(len(rows), 1)
        self.assertIn('(saved; default 1)', rows[0])
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('`dbg puff width`', page)
        history = json.loads((ROOT / 'docs' / 'world-effects.json').read_text(encoding='utf-8'))['history']
        for kind in ('steam', 'smoke'):
            methods = [m for m in history[kind] if m.get('needle') == 'if(puff_width==2)w*=2.0f;']
            self.assertEqual(len(methods), 1, kind)
            self.assertEqual(methods[0]['code'][0], 'engine/aga/src/aw_efx_rules.c')
        self.assertIn('`aw_puff_width`', (ROOT / 'docs' / 'DAY_NIGHT_AND_SKY.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
