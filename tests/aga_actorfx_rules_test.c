/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_actorfx_rules.c alone: a skeletal actor's effects record and its sprite as the engine reads them (aw_actorfx.h).
 * argv[1]: a record written by tools/actor_effects.py (tests/test_heart_effects.py's model: a shell shown from 1.0 to
 * 2.0 s, a card from 2.125 to 2.875 s, a burst of 50 from 1.0 to 1.5 s, on a table of 25 frames at 8 a second);
 * argv[2]: its sprite. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_actorfx.h"

static unsigned char *load(const char *path,long *size) {
    FILE *f=fopen(path,"rb");unsigned char *raw;
    assert(f);
    fseek(f,0,SEEK_END);*size=ftell(f);fseek(f,0,SEEK_SET);
    raw=malloc((size_t)*size+1);
    assert(raw && fread(raw,1,(size_t)*size,f)==(size_t)*size);
    fclose(f);
    return raw;
}
static int near(float a,float b) {return fabsf(a-b)<.07f;}

/* tan of the angle the card covers against tan(asin(h/len)), the angle the shell's ball covers */
static double card_tan(float width,float push,float len) {
    float step,w=AW_AfxCardWidth(width,push,len,&step);
    return (w*0.5)/(len-step);
}
static void cards(void) {
    /* the fire shell's numbers: 40.56 across, radius 20.78, its card 0.9 of the radius toward the view */
    const float width=40.56f,h=20.28f,push=18.70f;
    const float lens[]={24.0f,33.7f,63.9f,100.0f,1000.0f};
    float step,w;int k;
    for(k=0;k<5;k++){
        double want=h/sqrt((double)lens[k]*lens[k]-(double)h*h),got=card_tan(width,push,lens[k]);
        assert(fabs(got-want)<=want*1e-4);
    }
    /* the view at the session's place in front of the Heart (33.7 from the shell's middle): the card 15 from the
     * view, 22.6 across; as baked it covered 53.5 degrees each way where the ball covers 37 */
    w=AW_AfxCardWidth(width,push,33.7f,&step);
    assert(step==push && w>22.5f && w<22.7f);
    w=AW_AfxCardWidth(width,push,23.0f,&step);     /* within 1.25 of its push: at the middle, still the ball's angle */
    assert(step==0 && fabs(w*0.5/23.0-h/sqrt(23.0*23.0-(double)h*h))<1e-4);
    assert(AW_AfxCardWidth(width,push,20.0f,&step)==width && step==0);      /* inside the ball: as baked */
    assert(AW_AfxCardWidth(width,push,h*1.06f,&step)==width && step==0);    /* at its edge: as baked */
    assert(AW_AfxCardWidth(30.0f,0,40.0f,&step)==30.0f && step==0);         /* a glow: a flat card, as baked */
    assert(AW_AfxCardWidth(0,push,40.0f,&step)==0 && AW_AfxCardWidth(width,push,0,&step)==width);
    w=AW_AfxCardWidth(width,push,1000.0f,&step);    /* far off: the card stands 18.7 closer, so a little narrower */
    assert(step==push && w<width && w>width*0.98f);
}
static void rules(void) {
    char path[AW_AFX_PATH];int k,total;
    /* the layout's word: found among the groups, skipped when it is not a record */
    assert(AW_AfxLayoutWord("idle:0:102:0.0418 death:515:103:0.0418 *progs/c_a30106d862b5_k.afx\n",path,sizeof(path)));
    assert(!strcmp(path,"progs/c_a30106d862b5_k.afx"));
    assert(!AW_AfxLayoutWord("idle:0:102:0.0418 death:515:103:0.0418\n",path,sizeof(path)));
    assert(!AW_AfxLayoutWord("idle:0:8:0.1 *progs/x.mdl",path,sizeof(path)));
    assert(!AW_AfxLayoutWord("idle:0:8:0.1 *progs/a_path_longer_than_the_record_takes.afx",path,sizeof(path)));
    /* a burst's particles: its count over the share it grew, all of it once over its window, again when replayed */
    for(k=0,total=0;k<=AW_AFX_OUT;k+=5)total+=AW_AfxBurst(149,k?k-5:0,k);
    assert(total==149);
    assert(AW_AfxBurst(149,0,AW_AFX_OUT)==149 && AW_AfxBurst(149,AW_AFX_OUT,AW_AFX_OUT)==0);
    assert(AW_AfxBurst(125,AW_AFX_OUT,32)==125*32/AW_AFX_OUT);    /* the group played again: from 0 */
    assert(AW_AfxBurst(0,0,AW_AFX_OUT)==0 && AW_AfxBurst(10,0,999)==10);
    /* the sprite loader's blocks: the header and every frame, each 8-aligned */
    assert(AW_AfxSpriteBytes(2,64,1,40,8,24)==48+2*(24+4096)+8);
    assert(AW_AfxSpriteBytes(1,64,2,36,8,20)==40+((20+8192+7)&~7L)+8);
    assert(AW_AfxSpriteBytes(0,64,1,40,8,24)<0 && AW_AfxSpriteBytes(2,64,3,40,8,24)<0);
    cards();
}

static void record(const char *rec_path,const char *spr_path) {
    static aw_afx_t a;char why[48];long size,ssize;int i,first,last,shown,sprite_frames;
    unsigned char *raw=load(rec_path,&size),*spr=load(spr_path,&ssize),*bad;
    assert(AW_AfxRead(&a,raw,size,why,sizeof(why)));
    sprite_frames=a.sprite_frames;
    assert(a.parts==3 && a.frames==25 && a.side==64 && !strcmp(a.sprite,"progs/c_0123456789ab_k_fx.spr"));
    assert(a.part[0].kind==AW_AFX_KIND_SPRITE && !strcmp(a.part[0].name,"Tri Shell"));
    assert(a.part[1].kind==AW_AFX_KIND_SPRITE && !strcmp(a.part[1].name,"Tri Glow"));
    assert(a.part[2].kind==AW_AFX_KIND_BURST && !strcmp(a.part[2].name,"burst1") && a.part[2].count==50);
    assert(near(a.part[0].offset[2],20) && near(a.part[0].offset[0],0) && near(a.part[0].push,4.5f));
    assert(near(a.part[2].speed,25) && near(a.part[2].life,1) && a.part[2].ramp[0][0]>200);
    /* the shell on frames 8 .. 15 (1.0 .. 1.875 s), the card on 17 .. 23 (2.125 .. 2.875 s) */
    for(first=-1,last=-1,shown=0,i=0;i<a.frames;i++)
        if(AW_AfxByte(&a,0,i)!=AW_AFX_HIDDEN){if(first<0)first=i;last=i;shown++;}
    assert(first==8 && last==15 && shown==8);
    for(first=-1,last=-1,i=0;i<a.frames;i++)if(AW_AfxByte(&a,1,i)!=AW_AFX_HIDDEN){if(first<0)first=i;last=i;}
    assert(first==17 && last==23);
    /* the burst: nothing before 1.0 s, all of it out by 1.5 s; a frame past the table holds its last */
    assert(AW_AfxByte(&a,2,7)==0 && AW_AfxByte(&a,2,8)==0 && AW_AfxByte(&a,2,12)==AW_AFX_OUT);
    assert(AW_AfxByte(&a,2,9999)==AW_AFX_OUT && AW_AfxByte(&a,2,-3)==0 && AW_AfxByte(&a,7,0)==AW_AFX_HIDDEN);
    assert(AW_AfxSpriteCheck(spr,ssize,a.sprite_frames,a.side));
    assert(!AW_AfxSpriteCheck(spr,ssize-1,a.sprite_frames,a.side));
    assert(!AW_AfxSpriteCheck(spr,ssize,a.sprite_frames+1,a.side));
    /* a damaged record is refused, each for its reason */
    assert(!AW_AfxRead(&a,raw,size-1,why,sizeof(why)) && !strcmp(why,"record size"));
    bad=malloc((size_t)size);memcpy(bad,raw,(size_t)size);
    bad[4]=2;assert(!AW_AfxRead(&a,bad,size,why,sizeof(why)) && !strcmp(why,"another record version"));
    memcpy(bad,raw,(size_t)size);
    bad[AW_AFX_HEAD+3*AW_AFX_PART+8]=200;           /* the shell's frame 8 names a sprite frame past the sprite */
    assert(!AW_AfxRead(&a,bad,size,why,sizeof(why)) && !strcmp(why,"sprite frame past the sprite"));
    memcpy(bad,raw,(size_t)size);bad[AW_AFX_HEAD]=9;
    assert(!AW_AfxRead(&a,bad,size,why,sizeof(why)) && !strcmp(why,"part kind"));
    free(bad);free(raw);free(spr);
    printf("record read: %d parts, %d frames, %d sprite frames\n",3,25,sprite_frames);
}

int main(int argc,char **argv) {
    rules();
    if(argc>2)record(argv[1],argv[2]);
    printf("aga_actorfx_rules_test: ok\n");
    return 0;
}
