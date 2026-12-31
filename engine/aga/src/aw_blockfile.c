/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_blockfile.c: a packed game file read as if it were whole (aw_blockfile.h: the file, the rules and the memory). */
#include <string.h>
#include "quakedef.h"
#include "aw_tryalloc.h"
#include "aw_blockfile.h"
#include "aw_zstd.h"

#define HEAD 16                     /* bytes before the rows */
#define ROW 12                      /* bytes a row */
#define AS_IT_IS 0x80000000UL
#define BLOCKS_MOST 131072L         /* 2 GiB of blocks: more is no file of ours */
#define FILTER_DIFF 256             /* in form[]: the filter with its difference; its record length below that */

typedef unsigned int u32;           /* 32 bits here and on the Amiga */

struct aw_blocktable_s {
    aw_blocktable_t *next;
    int key,refs;
    long total,step,count,data;     /* DATA: where the blocks start, from the file's start */
    u32 *start,*crc;                /* COUNT+1 places from DATA (the last: the end), COUNT sums; behind this head */
    unsigned short *form;           /* COUNT filters */
};
#define MODEL_BLOCKS (AW_MODELPACK_MOST/AW_BLOCKFILE_STEP)
#define ROWS_ROOM(n) ((2*(n)+1)*sizeof(u32)+(n)*sizeof(unsigned short))
typedef struct {
    long work[(AW_ZSTD_WORK+sizeof(long)-1)/sizeof(long)];
    long model[(sizeof(aw_blocktable_t)+ROWS_ROOM(MODEL_BLOCKS)+sizeof(long)-1)/sizeof(long)];  /* the open model's rows */
    const aw_blocktable_t *of[AW_BLOCKFILE_KEEP];
    long block[AW_BLOCKFILE_KEEP];
    unsigned long used[AW_BLOCKFILE_KEEP],clock;
    u32 sums[256];
    byte in[AW_BLOCKFILE_STEP];
    byte columns[AW_BLOCKFILE_STEP];                        /* an unpacked block with its filter still on */
    byte out[AW_BLOCKFILE_KEEP][AW_BLOCKFILE_STEP];
} blockroom_t;
typedef char aw_blockfile_room_is_enough[sizeof(blockroom_t)<=AW_BLOCKFILE_ROOM?1:-1];
AW_RESIDENT_GROWS("packed files: the decoder, one block on its way and the kept blocks (STORAGE-AUDIT-SINGLE-PARTITION-77)",1,AW_BLOCKFILE_ROOM);

aw_blockfile_count_t aw_blockfile_count;
extern void (*aw_load_audio_tick)(void);    /* model.c: the loading music's service */

static blockroom_t *room;
static aw_blocktable_t *tables;
static const char *why="";

const char *AW_BlockfileWhy(void){return why;}
static int fail(const char *text){why=text;aw_blockfile_count.failed++;return 0;}

static u32 be(const byte *p){return (u32)p[0]<<24|(u32)p[1]<<16|(u32)p[2]<<8|p[3];}

/* CRC-32 as zlib's, continued from SUM (0 to start); its table lies in the room */
static void crc_table(u32 *sums){
    u32 k,v;int bit;
    for(k=0;k<256;k++){for(v=k,bit=0;bit<8;bit++)v=v&1?v>>1^0xedb88320u:v>>1;sums[k]=v;}
}
static u32 crc_more(u32 sum,const byte *p,long n){
    const u32 *sums=room->sums;
    for(sum=~sum;n>3;n-=4,p+=4){
        sum=sum>>8^sums[(sum^p[0])&255];
        sum=sum>>8^sums[(sum^p[1])&255];
        sum=sum>>8^sums[(sum^p[2])&255];
        sum=sum>>8^sums[(sum^p[3])&255];
    }
    for(;n>0;n--)sum=sum>>8^sums[(sum^*p++)&255];
    return ~sum;
}

/* N bytes at AT of the file. In slices with the music served between them, as chim_world.c's own disk reads */
static int read_disk(aw_blockfile_t *b,long at,byte *out,long n){
    long take,most;
    if(at!=b->at && fseek(b->file,b->base+at,SEEK_SET)){b->at=-1;return 0;}
    b->at=-1;
    for(at+=n;n>0;n-=take,out+=take){
        most=aw_loading_music?4096:65536;
        take=n>most?most:n;
        if(fread(out,1,(size_t)take,b->file)!=(size_t)take)return 0;
        if(aw_load_audio_tick)aw_load_audio_tick();
    }
    b->at=at;
    return 1;
}

static void forget(const aw_blocktable_t *t){
    int i;
    for(i=0;room && i<AW_BLOCKFILE_KEEP;i++)if(room->of[i]==t)room->of[i]=NULL;
}

/* The rows of the file, checked: each block starts where the one before ends, the last ends the file. KNOWN: the first HEAD
 * bytes when the caller has read them, else NULL. INTO: where the rows go when they are at most MODEL_BLOCKS, else NULL */
static aw_blocktable_t *table_read(aw_blockfile_t *b,long stored,long total,int key,const byte *known,aw_blocktable_t *into){
    aw_blocktable_t *t;byte head[HEAD];long step,count,k,rows,j;u32 sum=0,expect,end=0;
    if(stored<=HEAD+ROW || stored>=total){fail("not shorter than its true length");return NULL;}
    if(known)memcpy(head,known,HEAD);
    else if(!read_disk(b,0,head,HEAD)){fail("short read");return NULL;}
    if(memcmp(head,"SFB1",4)){fail("not a packed file");return NULL;}
    if(be(head+4)!=(u32)total){fail("of another true length");return NULL;}
    step=(long)be(head+8);expect=be(head+12);
    if(step!=AW_BLOCKFILE_STEP){fail("a block length not read here");return NULL;}
    count=1+(total-1)/step;
    if(count>(into?MODEL_BLOCKS:BLOCKS_MOST) || stored<=HEAD+count*ROW){fail("too short for its rows");return NULL;}
    t=into?into:(aw_blocktable_t *)AW_TryMalloc(sizeof(*t)+(unsigned long)ROWS_ROOM(count));
    if(!t){fail("no memory for its rows");return NULL;}
    t->key=key;t->refs=1;t->total=total;t->step=step;t->count=count;t->data=HEAD+count*ROW;
    t->start=(u32 *)(t+1);t->crc=t->start+count+1;t->form=(unsigned short *)(t->crc+count);
    for(k=0;k<count;k+=rows){
        rows=count-k;if(rows>AW_BLOCKFILE_STEP/ROW)rows=AW_BLOCKFILE_STEP/ROW;
        if(!read_disk(b,HEAD+k*ROW,room->in,rows*ROW)){fail("short read");if(!into)free(t);return NULL;}
        sum=crc_more(sum,room->in,rows*ROW);
        for(j=0;j<rows;j++){
            const byte *p=room->in+j*ROW;long want=total-(k+j)*step;u32 form=be(p+4),n=form&65535,record=form>>16&255;
            if(want>step)want=step;
            /* a block is kept as it is exactly when packing did not make it shorter */
            if(be(p)!=end || !n || n>(u32)want || !(form&(u32)AS_IT_IS)!=(n<(u32)want) || n>(u32)(stored-t->data)-end ||
               form&0x7e000000 || (form&(u32)AS_IT_IS?form>>16&511:form>>24&1?record<2:record==1) || record>64){
                fail("damaged rows");if(!into)free(t);return NULL;
            }
            t->start[k+j]=end;t->crc[k+j]=be(p+8);t->form[k+j]=(unsigned short)(form>>16&511);end+=n;
        }
    }
    t->start[count]=end;
    if(sum!=expect || end!=(u32)(stored-t->data)){fail("damaged rows");if(!into)free(t);return NULL;}
    return t;
}

static int room_ready(void){
    if(room)return 1;
    room=(blockroom_t *)AW_TryMalloc(sizeof(*room));
    if(!room)return fail("no memory for the unpacked blocks");
    memset(room,0,(size_t)((byte *)room->in-(byte *)room));
    crc_table(room->sums);
    return 1;
}

int AW_BlockfileOpen(aw_blockfile_t *b,FILE *file,long base,long stored,long total,int key){
    aw_blocktable_t *t;
    memset(b,0,sizeof(*b));
    if(!file || base<0 || total<=0)return fail("no file");
    if(!room_ready())return 0;
    b->file=file;b->base=base;b->at=-1;
    for(t=key<0?NULL:tables;t;t=t->next)if(t->key==key && t->total==total && (long)t->start[t->count]+t->data==stored)break;
    if(t)t->refs++;
    else{
        t=table_read(b,stored,total,key,NULL,NULL);
        if(!t){memset(b,0,sizeof(*b));return 0;}
        t->next=tables;tables=t;
    }
    b->table=t;
    return 1;
}

void AW_BlockfileClose(aw_blockfile_t *b){
    aw_blocktable_t *t=b->table,**p;
    memset(b,0,sizeof(*b));
    if(!t || --t->refs>0)return;
    forget(t);
    for(p=&tables;*p!=t;p=&(*p)->next);
    *p=t->next;
    free(t);
}

long AW_BlockfileWhere(const aw_blockfile_t *b,long at){
    const aw_blocktable_t *t=b->table;
    return t->data+(long)t->start[at>=t->total?t->count:at/t->step];
}

/* A block's filter undone: N bytes of FROM, column by column, into OUT, record by record, so that both are walked forwards */
static void columns_back(const byte *from,byte *out,long n,int form){
    const int record=form&255;const long rows=n/record;long row;int k;const byte *p;byte *to=out;
    for(row=0;row<rows;row++){
        p=from+row;k=record;                           /* P moves on only while a column follows: never past FROM's end */
        if(row && form&FILTER_DIFF)for(;;){*to=(byte)(*p+to[-record]);to++;if(!--k)break;p+=rows;}
        else for(;;){*to++=*p;if(!--k)break;p+=rows;}
    }
    if(n>rows*record)memcpy(to,from+rows*record,(size_t)(n-rows*record));
}

/* Block K's WANT true bytes into OUT */
static int block_make(aw_blockfile_t *b,long k,long want,byte *out){
    const aw_blocktable_t *t=b->table;long n=(long)(t->start[k+1]-t->start[k]);int error;
    if(!read_disk(b,t->data+(long)t->start[k],n<want?room->in:out,n))return fail("short read");
    aw_blockfile_count.disk+=n;aw_blockfile_count.made+=want;
    if(n<want){
        aw_blockfile_count.unpacked++;
        error=AW_ZstdFrame(room->work,room->in,n,t->form[k]?room->columns:out,want);
        if(aw_load_audio_tick)aw_load_audio_tick();
        if(error!=AW_ZSTD_OK)return fail(AW_ZstdWhy(error));
        if(t->form[k])columns_back(room->columns,out,want,t->form[k]);
    }else aw_blockfile_count.plain++;
    if(crc_more(0,out,want)!=t->crc[k])return fail("a block's sum does not fit its bytes");
    return 1;
}

int AW_BlockfileRead(aw_blockfile_t *b,long at,void *out,long bytes){
    const aw_blocktable_t *t=b->table;byte *to=(byte *)out;long k,within,want,take;int i,old;
    if(!t || at<0 || bytes<0 || at>t->total || bytes>t->total-at)return fail("a read outside the file");
    aw_blockfile_count.asked+=bytes;
    for(;bytes>0;at+=take,to+=take,bytes-=take){
        k=at/t->step;within=at-k*t->step;want=t->total-k*t->step;
        if(want>t->step)want=t->step;
        take=want-within;if(take>bytes)take=bytes;
        for(i=0;i<AW_BLOCKFILE_KEEP && (room->of[i]!=t || room->block[i]!=k);i++);
        if(i<AW_BLOCKFILE_KEEP)aw_blockfile_count.kept++;
        else if(take==want){                        /* whole: straight to where it goes */
            if(!block_make(b,k,want,to))return 0;
            continue;
        }else{
            for(i=0,old=1;old<AW_BLOCKFILE_KEEP;old++)
                if(!room->of[old]?room->of[i]!=NULL:room->of[i] && room->used[old]<room->used[i])i=old;
            room->of[i]=NULL;
            if(!block_make(b,k,want,room->out[i]))return 0;
            room->of[i]=t;room->block[i]=k;
        }
        room->used[i]=++room->clock;
        memcpy(to,room->out[i]+within,(size_t)take);
    }
    return 1;
}

/* the open model (aw_blockfile.h): its rows in the room, not in the list of the open files */
static aw_blockfile_t model;

static void model_close(void){
    if(model.table)forget(model.table);
    memset(&model,0,sizeof(model));
}
static long model_open(FILE *file,long base,long stored){
    byte head[HEAD];long total;
    if(!room_ready())return 0;
    model_close();
    memcpy(head,"SFB1",4);
    if(stored<=HEAD+ROW || fread(head+4,1,HEAD-4,file)!=HEAD-4)return fail("short read");
    total=(long)be(head+4);
    if(total<=0 || total>AW_MODELPACK_MOST)return fail("of no model's length");
    model.file=file;model.base=base;model.at=HEAD;
    model.table=table_read(&model,stored,total,-1,head,(aw_blocktable_t *)room->model);
    if(!model.table){memset(&model,0,sizeof(model));return 0;}
    return total;
}
static int model_read(long at,void *out,long bytes){return AW_BlockfileRead(&model,at,out,bytes);}
const aw_modelpack_t aw_modelpack_files={model_open,model_read,model_close,AW_BlockfileWhy};
