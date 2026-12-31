/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_zstd.c: one Zstandard frame unpacked (aw_zstd.h: what, its limits and its memory). The section numbers are RFC 8878's.
 *
 * Two bit readers. FORWARD (a table's description, 4.1.1): the lowest bit first. BACKWARD (Huffman streams and the
 * sequences, 4.1 and 4.2.2): from the stream's last byte down, its highest set bit a mark; the bits still to read stand at
 * the top of a 32-bit word, so a look at the next N is one shift. After a refill at least 25 bits stand there or the
 * stream is at its first byte; past that the word fills with zeros and LEFT goes below 0, which the caller looks at (a
 * Huffman code is looked up with more bits than the stream may have left, so this is no error by itself). */
#include <string.h>
#include "aw_zstd.h"

typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;   /* 32 bits here and on the Amiga */

#define LL_LOG 9            /* 3.1.1.3.2.1: the most a table's description may give */
#define OF_LOG 8
#define ML_LOG 9
#define LL_CODES 36
#define OF_CODES 32
#define ML_CODES 53
#define HUF_LOG 11          /* 4.2.1 */
#define WEIGHT_LOG 6
#define BLOCK_MOST (128L*1024)

typedef struct {u16 base;u8 symbol,bits;} fse_t;      /* a state: what it gives, then BITS more bits added to BASE */
typedef struct {
    fse_t ll[1<<LL_LOG],of[1<<OF_LOG],ml[1<<ML_LOG];
    union {
        u16 table[1<<HUF_LOG];                         /* the symbol << 8 | its code's length */
        fse_t weights[1<<WEIGHT_LOG];                  /* only while the tree's description is read */
    } huf;
    u8 weight[256];
    u32 rep[3];
    signed char ll_log,of_log,ml_log,huf_log;          /* -1: none yet */
} work_t;
typedef char aw_zstd_work_is_enough[sizeof(work_t)<=AW_ZSTD_WORK?1:-1];

static int high_bit(u32 v){   /* of V above 0 */
    int n=0;
    if(v>>16){n=16;v>>=16;}
    if(v>>8){n+=8;v>>=8;}
    if(v>>4){n+=4;v>>=4;}
    if(v>>2){n+=2;v>>=2;}
    return n+(int)(v>>1);
}
static u32 le(const u8 *p,int n){u32 v=0;while(n-->0)v=v<<8|p[n];return v;}

/* ---- the backward reader ---- */
typedef struct {const u8 *start,*p;u32 word;int left;} back_t;
#define REFILL(b) while((b).left<=24 && (b).p>(b).start){(b).word|=(u32)*--(b).p<<(24-(b).left);(b).left+=8;}
#define LOOK(b,n) ((b).word>>(32-(n)))                 /* N 1 to 25 */
#define SKIP(b,n) ((b).word<<=(n),(b).left-=(n))
static int back_open(back_t *b,const u8 *p,long n){
    int top;
    if(n<1 || !p[n-1])return 0;
    top=high_bit(p[n-1]);
    b->start=p;b->p=p+n-1;b->left=top;
    b->word=top?(u32)p[n-1]<<(32-top):0;               /* the mark itself shifted out */
    return 1;
}
static u32 back_bits(back_t *b,int n){                 /* 0 to 24 */
    u32 v;
    if(!n)return 0;
    if(b->left<n)REFILL(*b)
    v=LOOK(*b,n);SKIP(*b,n);
    return v;
}
/* 1 when it was read to its first bit and not past it */
#define BACK_DONE(b) ((b).p==(b).start && !(b).left)

/* ---- the tables (4.1.1) ---- */
/* the description at P of at most N bytes into NORM (CODES at most, MOST its accuracy at most): its accuracy, its codes in
 * *COUNT, its length in *USED; -1 when it is none */
static int fse_described(const u8 *p,long n,short *norm,int codes,int most,int *count,long *used){
    long bit=4,end=n*8;int log,left,k=0;
    if(n<1)return -1;
    log=(p[0]&15)+5;
    if(log>most)return -1;
    left=1<<log;
#define FWD(bits) ((int)(le(p+(bit>>3),(bit>>3)+3<=n?3:(int)(n-(bit>>3)))>>(bit&7)&((1u<<(bits))-1)))
    while(left>0){
        int bits=high_bit((u32)left+1)+1,half=(1<<(bits-1))-1,short_ones=(1<<bits)-1-(left+1),v;
        if(k>=codes || bit>=end)return -1;
        v=FWD(bits);
        if((v&half)<short_ones){v&=half;bit+=bits-1;}
        else{if(v>half)v-=short_ones;bit+=bits;}
        v--;                                           /* -1: less than one of the table's places, and it gets one */
        left-=v<0?1:v;
        norm[k++]=(short)v;
        if(!v){
            int more;
            do{
                if(bit>=end)return -1;
                more=FWD(2);bit+=2;
                if(k+more>codes)return -1;
                for(v=0;v<more;v++)norm[k++]=0;
            }while(more==3);
        }
    }
#undef FWD
    if(left || bit>end)return -1;
    *count=k;*used=(bit+7)>>3;
    return log;
}
/* the states of NORM's COUNT codes, 1 << LOG of them, into T. 0 when they do not fill it */
static int fse_built(fse_t *t,const short *norm,int count,int log){
    u16 next[ML_CODES];
    int size=1<<log,high=size,step=(size>>1)+(size>>3)+3,mask=size-1,pos=0,k,i;
    for(k=0;k<count;k++){
        next[k]=(u16)(norm[k]<0?1:norm[k]);
        if(norm[k]<0)t[--high].symbol=(u8)k;
    }
    for(k=0;k<count;k++)for(i=0;i<norm[k];i++){
        t[pos].symbol=(u8)k;
        do pos=(pos+step)&mask;while(pos>=high);
    }
    if(pos)return 0;
    for(i=0;i<size;i++){
        u32 n=next[t[i].symbol]++;
        int bits=log-high_bit(n);
        t[i].bits=(u8)bits;t[i].base=(u16)((n<<bits)-(u32)size);
    }
    return 1;
}
/* 3.1.1.3.2.2: the format's own */
static const signed char ll_norm[LL_CODES]={4,3,2,2,2,2,2,2,2,2,2,2,2,1,1,1,2,2,2,2,2,2,2,2,2,3,2,1,1,1,1,1,-1,-1,-1,-1};
static const signed char ml_norm[ML_CODES]={1,4,3,2,2,2,2,2,2,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,
                                            1,1,1,1,1,1,-1,-1,-1,-1,-1,-1,-1};
static const signed char of_norm[29]={1,1,1,1,1,1,2,2,2,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,-1,-1,-1,-1,-1};
/* 3.1.1.3.2.1.1: a code's least value and how many bits more are added */
static const u32 ll_base[LL_CODES]={0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,18,20,22,24,28,32,40,48,64,128,256,512,1024,2048,
                                    4096,8192,16384,32768,65536};
static const u8 ll_bits[LL_CODES]={0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,1,1,1,2,2,3,3,4,6,7,8,9,10,11,12,13,14,15,16};
static const u32 ml_base[ML_CODES]={3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,
                                    37,39,41,43,47,51,59,67,83,99,131,259,515,1027,2051,4099,8195,16387,32771,65539};
static const u8 ml_bits[ML_CODES]={0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,1,1,1,2,2,3,3,4,4,5,7,8,9,
                                   10,11,12,13,14,15,16};
/* one of the three tables by its MODE (0 the format's own, 1 one code, 2 described, 3 the last again) from *P up to END */
static int sequence_table(int mode,fse_t *t,signed char *log,const signed char *own,int owns,int own_log,int codes,int most,
                          const u8 **p,const u8 *end){
    short norm[ML_CODES];int k,count,l;long used;
    if(mode==3)return *log>=0;
    *log=-1;
    if(!mode){
        for(k=0;k<owns;k++)norm[k]=own[k];
        if(!fse_built(t,norm,owns,own_log))return 0;
        *log=(signed char)own_log;return 1;
    }
    if(mode==1){
        if(*p>=end || **p>=codes)return 0;
        t[0].symbol=*(*p)++;t[0].bits=0;t[0].base=0;*log=0;return 1;
    }
    if((l=fse_described(*p,(long)(end-*p),norm,codes,most,&count,&used))<0 || !fse_built(t,norm,count,l))return 0;
    *p+=used;*log=(signed char)l;
    return 1;
}

/* ---- Huffman (4.2) ---- */
/* the tree at P of at most N bytes: its table made, its length; 0 when it is none */
static long huf_tree(work_t *w,const u8 *p,long n){
    int count=0,k,i,log,at,last;u32 total=0,rest;long used;
    w->huf_log=-1;
    if(n<1)return 0;
    if(p[0]>=128){                                     /* 4.2.1.1: four bits each */
        count=p[0]-127;used=1+(count+1)/2;
        if(used>n)return 0;
        for(k=0;k<count;k++)w->weight[k]=(u8)(k&1?p[1+k/2]&15:p[1+k/2]>>4);
    }
    else{                                              /* 4.2.1.2: two states in turn, until the bits run out */
        short norm[HUF_LOG+2];fse_t *t=w->huf.weights;back_t b;int codes,l;long head;u32 s[2];
        used=1+p[0];
        if(used>n || (l=fse_described(p+1,p[0],norm,HUF_LOG+2,WEIGHT_LOG,&codes,&head))<0 || !fse_built(t,norm,codes,l) ||
           !back_open(&b,p+1+head,p[0]-head))return 0;
        s[0]=back_bits(&b,l);s[1]=back_bits(&b,l);
        if(b.left<0)return 0;
        for(k=0;;k^=1){
            const fse_t *e=&t[s[k]];
            if(count>=254)return 0;                    /* this one and the other state's, and the last is not written */
            w->weight[count++]=e->symbol;
            s[k]=e->base+back_bits(&b,e->bits);
            if(b.left<0){w->weight[count++]=t[s[k^1]].symbol;break;}
        }
    }
    for(k=0;k<count;k++){
        if(w->weight[k]>HUF_LOG)return 0;
        if(w->weight[k])total+=1u<<(w->weight[k]-1);
    }
    if(!total)return 0;
    log=high_bit(total)+1;
    if(log>HUF_LOG)return 0;
    rest=(1u<<log)-total;                              /* the last symbol's weight is what makes the whole a power of two */
    last=high_bit(rest);
    if(rest!=1u<<last)return 0;
    w->weight[count++]=(u8)(last+1);
    for(at=0,k=1;k<=log;k++)for(i=0;i<count;i++)if(w->weight[i]==k){   /* the longest codes first */
        u16 e=(u16)(i<<8|(log+1-k));int m=1<<(k-1);
        while(m--)w->huf.table[at++]=e;
    }
    w->huf_log=(signed char)log;
    return used;
}
/* one stream of N bytes at P into OUT, COUNT symbols: 1 when it held exactly them */
static int huf_stream(const work_t *w,const u8 *p,long n,u8 *out,long count){
    const u16 *t=w->huf.table;int down=32-w->huf_log;back_t b;u32 word,e;int left;const u8 *at,*start;u8 *end=out+count;
    if(!back_open(&b,p,n))return 0;
    word=b.word;left=b.left;at=b.p;start=b.start;
    while(end-out>=2){
        while(left<=24 && at>start){word|=(u32)*--at<<(24-left);left+=8;}
        if(left<22)break;                              /* near its start: one at a time */
        e=t[word>>down];*out++=(u8)(e>>8);word<<=e&15;left-=(int)(e&15);
        e=t[word>>down];*out++=(u8)(e>>8);word<<=e&15;left-=(int)(e&15);
    }
    while(out<end){
        while(left<=24 && at>start){word|=(u32)*--at<<(24-left);left+=8;}
        e=t[word>>down];*out++=(u8)(e>>8);word<<=e&15;left-=(int)(e&15);
        if(left<0)return 0;
    }
    return at==start && !left;
}

/* ---- a compressed block (3.1.1.3) ---- */
/* N bytes at P, its output from OUT (FIRST the frame's first byte, END the buffer's end): where it ended, or NULL with the
 * reason in *ERROR */
static u8 *block(work_t *w,const u8 *p,long n,u8 *first,u8 *out,u8 *end,int *error){
    const u8 *stop=p+n,*lit,*lit_end;int kind,form,fill=-1,behind=0;long size,packed,count;back_t b;u32 sl,so,sm;
    /* its literals (3.1.1.3.1): LIT to LIT_END, or SIZE times FILL */
    *error=AW_ZSTD_LITERALS;
    if(n<1)return NULL;
    kind=p[0]&3;form=p[0]>>2&3;
    if(kind<2){
        int head=form==1?2:form==3?3:1;
        if(n<head)return NULL;
        size=(long)(le(p,head)>>(head==1?3:4));p+=head;
        if(size>end-out)return NULL;
        if(kind){if(p>=stop)return NULL;fill=*p++;lit=lit_end=NULL;}
        else{if(size>stop-p)return NULL;lit=p;p+=size;lit_end=p;}
    }
    else{
        int head=form<2?3:form+2,bits=form<2?10:form==2?14:18,streams=form?4:1,k;u32 low,top;u8 *to;long used=0;
        if(n<head)return NULL;
        low=le(p,4<head?4:head);top=head==5?p[4]:0;    /* 40 bits at the most: 4 of kind and form, then two of BITS */
        size=(long)(low>>4&((1u<<bits)-1));
        packed=(long)(((low>>(4+bits))|(head==5?top<<(28-bits):0))&((1u<<bits)-1));
        p+=head;
        if(packed>stop-p || size>end-out || size<1)return NULL;
        if(kind==2){if(!(used=huf_tree(w,p,packed)))return NULL;}
        else if(w->huf_log<0)return NULL;
        to=end-size;lit=to;lit_end=end;behind=1;       /* into the output's own end (aw_zstd.h) */
        if(streams==1){if(!huf_stream(w,p+used,packed-used,to,size))return NULL;}
        else{
            const u8 *s=p+used;long left=packed-used-6,each=(size+3)/4,part[4];
            if(left<4 || each*3>size)return NULL;
            for(k=0;k<3;k++)left-=part[k]=(long)le(s+2*k,2);
            if((part[3]=left)<1)return NULL;
            s+=6;
            for(k=0;k<4;k++){
                long made=k<3?each:size-3*each;        /* the last makes what is left */
                if(!huf_stream(w,s,part[k],to,made))return NULL;
                s+=part[k];to+=made;
            }
        }
        p+=packed;
    }
    /* how many sequences (3.1.1.3.2.1) */
    *error=AW_ZSTD_SEQUENCE;
    if(p>=stop)return NULL;
    count=*p++;
    if(count>=128){
        if(count<255){if(p>=stop)return NULL;count=((count-128)<<8)+*p++;}
        else{if(stop-p<2)return NULL;count=(long)le(p,2)+0x7F00;p+=2;}
    }
    if(count){
        int modes;
        *error=AW_ZSTD_TABLE;
        if(p>=stop || (modes=*p++)&3)return NULL;
        if(!sequence_table(modes>>6,w->ll,&w->ll_log,ll_norm,LL_CODES,6,LL_CODES,LL_LOG,&p,stop) ||
           !sequence_table(modes>>4&3,w->of,&w->of_log,of_norm,29,5,OF_CODES,OF_LOG,&p,stop) ||
           !sequence_table(modes>>2&3,w->ml,&w->ml_log,ml_norm,ML_CODES,6,ML_CODES,ML_LOG,&p,stop))return NULL;
        *error=AW_ZSTD_SEQUENCE;
        if(!back_open(&b,p,(long)(stop-p)))return NULL;
        sl=back_bits(&b,w->ll_log);so=back_bits(&b,w->of_log);sm=back_bits(&b,w->ml_log);
        for(;;){
            const fse_t *l=&w->ll[sl],*o=&w->of[so],*m=&w->ml[sm];
            u32 run,length,offset;const u8 *from;
            /* the offset's bits, the match's, then the run's (3.1.1.3.2.1.2) */
            if(o->symbol>24)return NULL;               /* farther back than any buffer here is long */
            offset=(1u<<o->symbol)+back_bits(&b,o->symbol);
            length=ml_base[m->symbol]+back_bits(&b,ml_bits[m->symbol]);
            run=ll_base[l->symbol]+back_bits(&b,ll_bits[l->symbol]);
            /* 3.1.1.5: the three last offsets */
            if(offset>3){offset-=3;w->rep[2]=w->rep[1];w->rep[1]=w->rep[0];w->rep[0]=offset;}
            else{
                u32 which=offset-1+!run;
                offset=which<3?w->rep[which]:w->rep[0]-1;
                if(which>1)w->rep[2]=w->rep[1];
                if(which)w->rep[1]=w->rep[0];
                w->rep[0]=offset;
            }
            /* the run of literals, then the match; the literals left keep their room at the end */
            if(run>(u32)(fill<0?lit_end-lit:size) || run+length>(u32)(end-out))return NULL;
            if(fill<0){u8 *to=out+run;while(out<to)*out++=*lit++;}
            else{memset(out,fill,run);out+=run;size-=(long)run;}
            if(!offset || offset>(u32)(out-first))return NULL;
            if(behind && length>(u32)(lit-out))return NULL;
            from=out-offset;
            if(offset>=length){memcpy(out,from,length);out+=length;}
            else{u8 *to=out+length;while(out<to)*out++=*from++;}
            if(!--count)break;
            sl=l->base+back_bits(&b,l->bits);
            sm=m->base+back_bits(&b,m->bits);
            so=o->base+back_bits(&b,o->bits);
            if(b.left<0)return NULL;
        }
        if(b.left<0)return NULL;
        REFILL(b)
        if(!BACK_DONE(b))return NULL;
    }
    else if(p!=stop)return NULL;
    /* the literals no sequence took */
    if(fill<0){
        if(lit_end-lit>end-out)return NULL;
        while(lit<lit_end)*out++=*lit++;
    }
    else{
        if(size>end-out)return NULL;
        memset(out,fill,(size_t)size);out+=size;
    }
    *error=AW_ZSTD_OK;
    return out;
}

int AW_ZstdFrame(void *work,const unsigned char *src,long src_n,unsigned char *dst,long dst_n){
    work_t *w=(work_t *)work;const u8 *p=src,*stop=src+src_n;u8 *out=dst,*end=dst+dst_n;
    int head,sizes,error,last;
    /* 3.1.1.1 */
    if(src_n<6 || dst_n<0)return AW_ZSTD_SHORT;
    if(le(p,4)!=0xFD2FB528u)return AW_ZSTD_FRAME;
    head=p[4];p+=5;
    if(head&8)return AW_ZSTD_FRAME;
    if(head&3)return AW_ZSTD_DICT;
    if(!(head&32))p++;                                 /* the window: the whole output stands in DST */
    sizes=head>>6?1<<(head>>6):head&32?1:0;
    if(stop-p<sizes)return AW_ZSTD_SHORT;
    if(sizes && (le(p,sizes<4?sizes:4)+(sizes==2?256u:0)!=(u32)dst_n || (sizes==8 && le(p+4,4))))return AW_ZSTD_SIZE;
    p+=sizes;
    w->ll_log=w->of_log=w->ml_log=w->huf_log=-1;
    w->rep[0]=1;w->rep[1]=4;w->rep[2]=8;
    do{                                                /* 3.1.1.2 */
        u32 b;long n;
        if(stop-p<3)return AW_ZSTD_SHORT;
        b=le(p,3);p+=3;last=(int)(b&1);n=(long)(b>>3);
        if(n>BLOCK_MOST)return AW_ZSTD_BLOCK;
        switch(b>>1&3){
        case 0:
            if(n>stop-p)return AW_ZSTD_SHORT;
            if(n>end-out)return AW_ZSTD_SIZE;
            memcpy(out,p,(size_t)n);out+=n;p+=n;
            break;
        case 1:
            if(p>=stop)return AW_ZSTD_SHORT;
            if(n>end-out)return AW_ZSTD_SIZE;
            memset(out,*p++,(size_t)n);out+=n;
            break;
        case 2:
            if(n>stop-p)return AW_ZSTD_SHORT;
            if(!(out=block(w,p,n,dst,out,end,&error)))return error;
            p+=n;
            break;
        default:return AW_ZSTD_BLOCK;
        }
    }while(!last);
    if(head&4){if(stop-p<4)return AW_ZSTD_SHORT;p+=4;}  /* the frame's own checksum */
    return p!=stop || out!=end?AW_ZSTD_SIZE:AW_ZSTD_OK;
}
const char *AW_ZstdWhy(int error){
    static const char *const why[]={"unpacked","cut short","not a frame it reads","packed with a dictionary","not the size given",
        "a block of no known kind","its literals are damaged","a table is damaged","its sequences are damaged"};
    return error<=0 && error>=-8?why[-error]:"unknown";
}
