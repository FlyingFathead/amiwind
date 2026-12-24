/* SPDX-License-Identifier: GPL-2.0-or-later
 * The recorder's benchmark segments (engine/aga/src/aw_segment_rules.c; GAME-RECORDER-61 slice 2), host-tested by
 * tests/test_recorder_segments.py: marks begin and end, the stop ends an open one, the limits, the file's block
 * written and read back and the damaged ones refused, a playback's measures and its lines. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_segment_rules.h"

static aw_seg_t s,back;
static unsigned char block[256];

static void marks(void)
{
    int i;
    AW_SegClear(&s);
    assert(AW_SegMark(&s,120)==1 && s.open && s.count==1);
    assert(AW_SegMark(&s,120)==0 && s.open);          /* an end at its own first frame: no frame, refused */
    assert(AW_SegMark(&s,480)==2 && !s.open && s.from[0]==120 && s.to[0]==480);
    assert(AW_SegMark(&s,480)==1 && s.from[1]==480);   /* the next may begin where the last ended */
    AW_SegClose(&s,900);
    assert(!s.open && s.count==2 && s.to[1]==900);     /* the stop ends the open one */
    AW_SegClose(&s,1000);assert(s.to[1]==900);         /* nothing open: nothing changes */
    AW_SegClear(&s);
    assert(AW_SegMark(&s,50)==1);AW_SegClose(&s,50);assert(s.count==0);   /* begun at the last frame: dropped */
    AW_SegClear(&s);
    for(i=0;i<AW_SEG_MAX;i++){assert(AW_SegMark(&s,(uint32_t)(i*10))==1);assert(AW_SegMark(&s,(uint32_t)(i*10+5))==2);}
    assert(AW_SegMark(&s,1000)==0 && s.count==AW_SEG_MAX && !s.open);   /* full */
}
static void file(void)
{
    int n;
    AW_SegClear(&s);
    assert(AW_SegBlockPut(block,sizeof(block),&s)==0);   /* no segment: no block, the file as it was */
    AW_SegMark(&s,120);
    assert(AW_SegBlockPut(block,sizeof(block),&s)==0);   /* only an open one: not a segment yet */
    AW_SegMark(&s,480);AW_SegMark(&s,600);AW_SegMark(&s,601);
    n=AW_SegBlockPut(block,sizeof(block),&s);
    assert(n==AW_SEG_BLOCK_BYTES(2) && n==24 && !memcmp(block,"AWS1",4));
    assert(block[4]==2 && !block[5] && block[8]==120 && block[12]==0xe0 && block[13]==1);   /* 480 = 0x1e0 */
    assert(AW_SegBlockPut(block,23,&s)==-1);
    assert(AW_SegBlockGet(block,(unsigned long)n,601,&back)==1);
    assert(back.count==2 && back.from[0]==120 && back.to[0]==480 && back.from[1]==600 && back.to[1]==601 && !back.open);
    assert(AW_SegBlockGet(block,0,601,&back)==1 && back.count==0);   /* no block: no segments */
    /* refused: too short, the tag, the count, a segment past the frames, back to front, overlapping, a size off */
    assert(!AW_SegBlockGet(block,7,601,&back));
    assert(!AW_SegBlockGet(block,(unsigned long)n,600,&back) && back.count==0);
    assert(!AW_SegBlockGet(block,(unsigned long)n-1,601,&back));
    assert(!AW_SegBlockGet(block,(unsigned long)n+8,601,&back));
    block[0]='X';assert(!AW_SegBlockGet(block,(unsigned long)n,601,&back));block[0]='A';
    block[4]=0;assert(!AW_SegBlockGet(block,(unsigned long)n,601,&back));block[4]=2;
    block[4]=17;assert(!AW_SegBlockGet(block,8+8*17,601,&back));block[4]=2;
    block[16]=100;block[17]=1;   /* segment 2 from 356, before segment 1's end: overlapping */
    assert(!AW_SegBlockGet(block,(unsigned long)n,601,&back));
    block[16]=0x58;block[17]=2;   /* from 600 again */
    block[20]=0x58;block[21]=2;   /* to 600: no frame */
    assert(!AW_SegBlockGet(block,(unsigned long)n,601,&back));
}
static void measures(void)
{
    char line[AW_SEG_LINE];uint32_t f;
    AW_SegClear(&s);
    AW_SegMark(&s,10);AW_SegMark(&s,20);AW_SegMark(&s,30);AW_SegMark(&s,40);AW_SegMark(&s,50);AW_SegMark(&s,60);
    for(f=0;f<55;f++){
        float real=f==15?0.14f:0.05f;
        AW_SegFrame(&s,f,0.04f,real,f>=35);   /* the playback differs from frame 35 */
    }
    assert(s.played[0]==10 && s.played[1]==10 && s.played[2]==5);
    assert(AW_SegLine(&s,0,line,sizeof(line))>0);
    assert(!strcmp(line,"RECORDER SEGMENT 1/3 frames 10-20: replayed 10 frames in 0.6 s, mean 59.0 ms (16.9 fps), "
                        "worst 140.0 ms; recorded 0.4 s, mean 40.0 ms"));
    AW_SegLine(&s,1,line,sizeof(line));
    assert(strstr(line,"frames 30-40: replayed 10 frames in 0.5 s, mean 50.0 ms (20.0 fps), worst 50.0 ms") &&
           !strstr(line,"not comparable"));   /* began before the playback differed */
    AW_SegLine(&s,2,line,sizeof(line));
    assert(strstr(line,"frames 50-60: replayed 5 frames") && strstr(line,"; cut: 5 of 10 frames played") &&
           strstr(line,"; after the playback differed: not comparable"));
    assert(AW_SegLine(&s,3,line,sizeof(line))==0 && AW_SegLine(&s,-1,line,sizeof(line))==0);
    AW_SegClear(&s);AW_SegMark(&s,10);AW_SegMark(&s,20);
    AW_SegLine(&s,0,line,sizeof(line));
    assert(!strcmp(line,"RECORDER SEGMENT 1/1 frames 10-20: not played; cut: 0 of 10 frames played"));
    assert(AW_SegLine(&s,0,line,20)==19 && strlen(line)==19);   /* cut to fit, ended */
}
int main(void)
{
    marks();
    file();
    measures();
    puts("aga_segment_test: ok");
    return 0;
}
