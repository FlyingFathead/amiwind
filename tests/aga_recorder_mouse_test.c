/* SPDX-License-Identifier: GPL-2.0-or-later
 * The recorder's mouse in windows (engine/aga/src/aw_macro_rules.c, the frame stream's F_MOUSE part; GAME-RECORDER-61),
 * host-tested by tests/test_recorder_mouse.py: a frame's moves kept with the key events before each, written and read
 * back in their order; a frame without a move written as before (byte for byte); the damaged parts refused. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_macro_rules.h"

static aw_macro_record_t r,back;
static unsigned char buf[4096];

static void frame_with_moves(void)
{
    int n,i;
    memset(&r,0,sizeof(r));
    r.flags=AW_MACRO_F_MOVE|AW_MACRO_F_KEYS|AW_MACRO_F_MOUSE|AW_MACRO_F_LINE;r.dt=500;
    r.keys=2;r.key[0][0]=200;r.key[0][1]=1;r.key[1][0]=200;r.key[1][1]=0;   /* the left button down, up */
    /* two moves before the press (to the button), one between press and release (a drag), one after */
    r.mice=4;
    r.mouse[0][0]=0;r.mouse[0][1]=-12;r.mouse[0][2]=7;
    r.mouse[1][0]=0;r.mouse[1][1]=32767;r.mouse[1][2]=-32768;
    r.mouse[2][0]=1;r.mouse[2][1]=3;r.mouse[2][2]=0;
    r.mouse[3][0]=2;r.mouse[3][1]=0;r.mouse[3][2]=-1;
    strcpy(r.text,"echo x\n");r.line=7;
    n=AW_MacroFramePut(buf,sizeof(buf),&r);
    assert(n==3+12+1+4+1+5*4+2+7 && n==AW_MacroFrameBytes(&r));
    assert(AW_MacroRecordRead(buf,(unsigned long)n,&back)==(unsigned long)n);
    assert(back.flags==r.flags && back.keys==2 && back.mice==4 && back.line==7 && !strcmp(back.text,"echo x\n"));
    for(i=0;i<4;i++)assert(back.mouse[i][0]==r.mouse[i][0] && back.mouse[i][1]==r.mouse[i][1] &&
                           back.mouse[i][2]==r.mouse[i][2]);
    for(i=1;i<n;i++)assert(AW_MacroRecordRead(buf,(unsigned long)i,&back)==0);   /* cut anywhere: no record */
    assert(AW_MacroFramePut(buf,n-1,&r)==0);                                      /* no room */
    /* refused when written: no move, too many, after more keys than the frame has, out of order */
    r.mice=0;assert(AW_MacroFramePut(buf,sizeof(buf),&r)==0);
    r.mice=AW_MACRO_MICE+1;assert(AW_MacroFramePut(buf,sizeof(buf),&r)==0);
    r.mice=4;r.mouse[3][0]=3;assert(AW_MacroFramePut(buf,sizeof(buf),&r)==0);
    r.mouse[3][0]=2;r.mouse[2][0]=0;r.mouse[1][0]=1;assert(AW_MacroFramePut(buf,sizeof(buf),&r)==0);
    r.mouse[1][0]=0;
    /* the most a frame keeps */
    r.mice=AW_MACRO_MICE;for(i=0;i<AW_MACRO_MICE;i++){r.mouse[i][0]=(short)(i<16?0:2);r.mouse[i][1]=(short)i;r.mouse[i][2]=(short)-i;}
    n=AW_MacroFramePut(buf,sizeof(buf),&r);
    assert(n==AW_MacroFrameBytes(&r) && AW_MacroRecordRead(buf,(unsigned long)n,&back)==(unsigned long)n &&
           back.mice==AW_MACRO_MICE && back.mouse[31][1]==31 && back.mouse[31][2]==-31);
}
static void damaged(void)
{
    int n,at;
    memset(&r,0,sizeof(r));
    r.flags=AW_MACRO_F_KEYS|AW_MACRO_F_MOUSE;r.dt=1;r.keys=1;r.key[0][0]='a';r.key[0][1]=1;
    r.mice=2;r.mouse[0][0]=0;r.mouse[0][1]=5;r.mouse[1][0]=1;r.mouse[1][1]=6;
    n=AW_MacroFramePut(buf,sizeof(buf),&r);
    assert(n==3+1+2+1+10);
    at=3+1+2;   /* the mouse part: its count, then 5 bytes a move */
    assert(buf[at]==2 && buf[at+1]==0 && buf[at+6]==1);
    assert(AW_MacroRecordRead(buf,(unsigned long)n,&back)==(unsigned long)n);
    buf[at]=0;assert(AW_MacroRecordRead(buf,(unsigned long)n,&back)==0);                 /* a part of no move */
    buf[at]=AW_MACRO_MICE+1;assert(AW_MacroRecordRead(buf,sizeof(buf),&back)==0);         /* too many */
    buf[at]=2;buf[at+6]=2;assert(AW_MacroRecordRead(buf,(unsigned long)n,&back)==0);       /* after keys it lacks */
    buf[at+6]=0;buf[at+1]=1;assert(AW_MacroRecordRead(buf,(unsigned long)n,&back)==0);     /* out of order */
    buf[at+1]=0;buf[at+6]=1;
    assert(AW_MacroRecordRead(buf,(unsigned long)n,&back)==(unsigned long)n);              /* mended: read again */
}
static void without_moves(void)
{
    /* a frame without a move: the bytes of before (the stream of every older recording reads the same) */
    int n;
    memset(&r,0,sizeof(r));
    r.flags=AW_MACRO_F_MOVE|AW_MACRO_F_KEYS;r.dt=1234;r.move[0]=200;r.angle[1]=16384;
    r.keys=1;r.key[0][0]='w';r.key[0][1]=1;
    n=AW_MacroFramePut(buf,sizeof(buf),&r);
    assert(n==3+12+1+2);
    assert(buf[0]==(AW_MACRO_F_MOVE|AW_MACRO_F_KEYS) && buf[16]=='w' && buf[17]==1);
    assert(AW_MacroRecordRead(buf,(unsigned long)n,&back)==(unsigned long)n && back.mice==0);
    back.mice=9;   /* a record read again starts with none */
    assert(AW_MacroRecordRead(buf,(unsigned long)n,&back)==(unsigned long)n && back.mice==0);
}
int main(void)
{
    frame_with_moves();
    damaged();
    without_moves();
    puts("aga_recorder_mouse_test: ok");
    return 0;
}
