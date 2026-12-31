/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_blockfile.c on the files tests/test_blockfile.py makes.
 *   read PACKED PLAIN BASE   every way of reading gives the plain file's bytes, through one handle and through two
 *   open PACKED TOTAL        says whether it opens, and why not
 *   damage PACKED PLAIN      a read of every block: how many fail; a block given out is never wrong
 *   fuzz FRAMES ROUNDS       the decoder alone (aw_zstd.h) on frames in buffers of exactly their size: each gives its own
 *                            bytes; cut anywhere, with bytes changed, or into a buffer of another size it stays inside them
 */
#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include "quakedef.h"
#include "aw_blockfile.h"
#include "aw_zstd.h"

qboolean aw_loading_music;
static int ticks;
static void tick(void){ticks++;}
void (*aw_load_audio_tick)(void)=tick;

static byte *whole(const char *name,long *n){
    FILE *f=fopen(name,"rb");byte *p;
    assert(f);fseek(f,0,SEEK_END);*n=ftell(f);rewind(f);
    p=(byte *)malloc((size_t)*n+1);assert(p && fread(p,1,(size_t)*n,f)==(size_t)*n);fclose(f);return p;
}
static unsigned long state=79;
static long any(long most){state=state*1103515245UL+12345UL;return most>0?(long)((state>>8)%(unsigned long)most):0;}

static void same(aw_blockfile_t *b,const byte *plain,long at,long n){
    byte *got=(byte *)malloc((size_t)n+2);
    assert(got);got[0]=got[n+1]=0xa5;
    if(!AW_BlockfileRead(b,at,got+1,n)){printf("read %ld at %ld: %s\n",n,at,AW_BlockfileWhy());exit(3);}
    assert(!memcmp(got+1,plain+at,(size_t)n) && got[0]==0xa5 && got[n+1]==0xa5);free(got);
}

/* the frame's N bytes into TOTAL bytes, each in a block of its own of exactly that size: one byte past either is seen */
static int unpack(const byte *frame,long n,long total,const byte *plain){
    byte *in=(byte *)malloc((size_t)n),*out=(byte *)malloc((size_t)total);void *work=malloc(AW_ZSTD_WORK);int error;
    assert(in && out && work);memcpy(in,frame,(size_t)n);memset(work,0xa5,AW_ZSTD_WORK);
    error=AW_ZstdFrame(work,in,n,out,total);
    assert(error<=0 && error>=-8 && (!plain || (error==AW_ZSTD_OK && !memcmp(out,plain,(size_t)total))));
    free(in);free(out);free(work);
    return error==AW_ZSTD_OK;
}
static long word(const byte *p){return p[0]|(long)p[1]<<8|(long)p[2]<<16|(long)p[3]<<24;}
static void fuzz(const byte *all,long bytes,int rounds){
    const byte *p=all;long n,total,at,cut,tried=0,passed=0;int i,k,frames=0;byte *bad;
    for(;p<all+bytes;p+=8+n+total,frames++){
        n=word(p);total=word(p+4);
        assert(unpack(p+8,n,total,p+8+n));
        assert(!unpack(p+8,n,total+1,NULL) && (total<2 || !unpack(p+8,n,total-1,NULL)));
        for(at=1;at<n;at+=n>600 && at>300 && at<n-300?1+any(n/40):1,tried++)assert(!unpack(p+8,at,total,NULL));  /* cut */
        bad=(byte *)malloc((size_t)n+8);assert(bad);
        for(i=0;i<rounds;i++){
            memcpy(bad,p+8,(size_t)n);memset(bad+n,0,8);
            for(k=1+(int)any(4);k;k--){                 /* mostly where the lengths and tables stand */
                at=any(any(3)?n:n<60?n:60);
                if(any(2))bad[at]^=(byte)(1<<any(8));else bad[at]=(byte)any(256);
            }
            cut=any(8)?n:any(2)?1+any(n):n+1+any(7);
            passed+=unpack(bad,cut,total,NULL);tried++;
        }
        free(bad);
    }
    assert(p==all+bytes);
    printf("fuzz ok: %d frames, %ld damaged, %ld of them still a frame\n",frames,tried,passed);
}

int main(int argc,char **argv){
    long stored,total,base,at,n;int i;byte *packed,*plain,x;FILE *f,*g;aw_blockfile_t b,c,d;aw_blockfile_count_t before;
    assert(argc>3);
    packed=whole(argv[2],&stored);
    if(!strcmp(argv[1],"open")){
        f=fopen(argv[2],"rb");total=atol(argv[3]);
        i=AW_BlockfileOpen(&b,f,0,stored,total,-1);
        printf("%s%s\n",i?"opens":"refused: ",i?"":AW_BlockfileWhy());
        assert(i==(b.table!=NULL));AW_BlockfileClose(&b);assert(!b.table);
        AW_BlockfileClose(&b);                                              /* a second time: nothing */
        return 0;
    }
    if(!strcmp(argv[1],"fuzz")){fuzz(packed,stored,atoi(argv[3]));return 0;}
    plain=whole(argv[3],&total);
    if(!strcmp(argv[1],"damage")){
        long bad=0,good=0,step;byte *got=(byte *)malloc((size_t)total);
        f=fopen(argv[2],"rb");
        if(!AW_BlockfileOpen(&b,f,0,stored,total,-1)){printf("refused: %s\n",AW_BlockfileWhy());return 0;}
        step=(long)packed[10]<<8;
        for(at=0;at<total;at+=step){
            n=total-at<step?total-at:step;
            if(!AW_BlockfileRead(&b,at,got,n)){bad++;assert(!AW_BlockfileRead(&b,at,&x,1));}   /* part of it neither */
            else{good++;assert(!memcmp(got,plain+at,(size_t)n));}
        }
        printf("blocks good %ld, bad %ld: %s\n",good,bad,AW_BlockfileWhy());
        assert(aw_blockfile_count.failed>=(unsigned long)bad);
        return 0;
    }
    assert(argc>4);base=atol(argv[4]);stored-=base;
    f=fopen(argv[2],"rb");g=fopen(argv[2],"rb");
    assert(AW_BlockfileOpen(&b,f,base,stored,total,7));
    before=aw_blockfile_count;
    same(&b,plain,0,total);                                                 /* whole: no block kept, none read twice */
    assert(aw_blockfile_count.made-before.made==(unsigned long)total && aw_blockfile_count.kept==before.kept &&
        aw_blockfile_count.asked-before.asked==(unsigned long)total);
    same(&b,plain,total,0);assert(!AW_BlockfileRead(&b,total,&x,1) && !AW_BlockfileRead(&b,-1,&x,1) &&
        !AW_BlockfileRead(&b,0,&x,total+1));
    /* few bytes at a time, one after another, as a chunk's rows are read: each block is made once */
    before=aw_blockfile_count;
    for(at=0;at<total && at<200000;at+=n){n=total-at<56?total-at:56;same(&b,plain,at,n);}
    assert(aw_blockfile_count.made-before.made<=(unsigned long)at+AW_BLOCKFILE_STEP);
    /* a second handle of the same file has the same rows and the same kept blocks; a file of another key its own */
    assert(AW_BlockfileOpen(&c,g,base,stored,total,7) && c.table==b.table);
    same(&b,plain,0,1);before=aw_blockfile_count;same(&c,plain,0,1);
    assert(aw_blockfile_count.kept==before.kept+1 && aw_blockfile_count.disk==before.disk);
    assert(AW_BlockfileOpen(&d,g,base,stored,total,8) && d.table!=b.table);AW_BlockfileClose(&d);
    for(i=0;i<3000;i++){
        aw_loading_music=(i>>6)&1;
        at=any(total+1);n=any(i%5?300:90000);if(n>total-at)n=total-at;
        same(i&1?&c:&b,plain,at,n);
        assert(AW_BlockfileWhere(&b,at)>=16 && AW_BlockfileWhere(&b,at)<=stored && AW_BlockfileWhere(&b,0)<=AW_BlockfileWhere(&b,at));
    }
    AW_BlockfileClose(&b);assert(!b.table);
    same(&c,plain,0,total<100?total:100);                                   /* the other handle's rows stay */
    AW_BlockfileClose(&c);
    assert(ticks>0);
    printf("read ok: %lu unpacked, %lu as they are, %lu from kept blocks, %lu failed\n",aw_blockfile_count.unpacked,
        aw_blockfile_count.plain,aw_blockfile_count.kept,aw_blockfile_count.failed);
    return 0;
}
