/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_blockfile.h: a game file kept on the disk in packed blocks, read as if it were whole (STORAGE-AUDIT-SINGLE-PARTITION-77).
 *
 * The file (tools/chim/filepack.py; every number big-endian, 32 bits): "SFB1", its true length, the block length, the
 * CRC-32 of the rows; a row a block: where it starts after the rows, its form, the CRC-32 of its true bytes; then the
 * blocks, one after another. A packed block is one Zstandard frame (aw_zstd.h).
 * A block's form: bits 0 to 15 its length on the disk; bit 31: kept as it is, no other bit set; else bits 16 to 23 the
 * filter's record length, 2 to 64, or 0 for none, and bit 24 the filter's difference. The filter was laid over the true
 * bytes before they were packed: records of that many bytes put column by column, all first bytes, all second bytes and so
 * on, what is left behind the last whole record at the end; with the difference, every byte from the second record on less
 * the same byte of the record before it.
 *
 * WHETHER a file is packed is never guessed: the caller knows its true length from elsewhere (a CHIM store's index). A file
 * of another length on the disk is opened here, and is refused unless its head says exactly that true length.
 *
 * A read gives the file's own bytes at any place. A block asked for whole is unpacked where it goes; of one asked for in
 * part the unpacked bytes are kept, the AW_BLOCKFILE_KEEP last used of all open files, as the rows of a chunk are read a
 * few at a time. The rows stay in memory while the file is open, one copy for all handles of the same KEY, so no read goes
 * back to the file's start. A block whose CRC does not fit is an error, never handed out as good.
 *
 * Memory: one block of AW_BLOCKFILE_ROOM bytes, taken when the first packed file opens and kept; 10 bytes a block and
 * a small head per open file. */
#ifndef AW_BLOCKFILE_H
#define AW_BLOCKFILE_H
#include <stdio.h>

#define AW_BLOCKFILE_STEP 16384     /* bytes: the one block length read */
#define AW_BLOCKFILE_KEEP 4
#define AW_BLOCKFILE_ROOM 109900    /* bytes; aw_blockfile.c refuses to compile when it needs more */

typedef struct aw_blocktable_s aw_blocktable_t;
typedef struct {
    FILE *file;
    long base;                      /* where the file starts in FILE */
    long at;                        /* FILE's place after the last read, from BASE; -1 unknown */
    aw_blocktable_t *table;         /* NULL: not open */
} aw_blockfile_t;

/* 1 when FILE's STORED bytes from BASE are a packed file of TOTAL true bytes; else 0 with nothing taken (AW_BlockfileWhy).
 * KEY: handles of one file share its rows (the same KEY, 0 or more); below 0 its own. FILE stays the caller's to close */
int AW_BlockfileOpen(aw_blockfile_t *b,FILE *file,long base,long stored,long total,int key);
/* BYTES true bytes from AT into OUT; 0 when they do not lie in the file or cannot be made: OUT then means nothing */
int AW_BlockfileRead(aw_blockfile_t *b,long at,void *out,long bytes);
/* where on the disk, from BASE, the block with the true byte AT starts */
long AW_BlockfileWhere(const aw_blockfile_t *b,long at);
void AW_BlockfileClose(aw_blockfile_t *b);

typedef struct {
    unsigned long unpacked,plain;   /* blocks read from the disk: packed, kept as they are */
    unsigned long kept;             /* reads answered from the kept blocks */
    unsigned long disk,made;        /* bytes read for them, and bytes they made */
    unsigned long asked;            /* bytes the reads wanted: MADE is more where blocks are wanted in part */
    unsigned long failed;
} aw_blockfile_count_t;
extern aw_blockfile_count_t aw_blockfile_count;
const char *AW_BlockfileWhy(void);  /* of the last failure */

/* A packed model (.mdl): its first AW_MODELPACK_HEAD bytes, the whole mdl_t header, are the model's own; behind them lies a
 * packed file as above of all its other bytes. So a reader of the header alone needs to know nothing of this, and the model
 * loader (model.c, model_alias_stream.inc) finds "SFB1" where a plain model has its skin's type. The true length of the
 * whole model: AW_MODELPACK_BYTES of the 8 bytes behind the header. One is open at a time; its rows lie in the room, so a
 * load takes no memory of its own. A load that ended in an error may leave it open: the next one takes it over. */
#define AW_MODELPACK_HEAD 84
/* true bytes behind the header: model.c AW_ALIAS_STREAM_LIMIT. The builder packs a model only up to 512 KiB, header
 * included (tools/chim/modelpack.py), so that a model the stream leaves out has the whole-file loader (AW_AliasFile) */
#define AW_MODELPACK_MOST (768L*1024)
#define AW_MODELPACK_IS(p) ((p)[0]=='S' && (p)[1]=='F' && (p)[2]=='B' && (p)[3]=='1')
#define AW_MODELPACK_BYTES(p) (AW_MODELPACK_HEAD+(long)((unsigned long)(p)[4]<<24|(unsigned long)(p)[5]<<16|(p)[6]<<8|(p)[7]))
typedef struct {
    /* FILE stands behind the four bytes "SFB1" at BASE, STORED bytes long: the true bytes behind the header, or 0 */
    long (*open)(FILE *file,long base,long stored);
    int (*read)(long at,void *out,long bytes);  /* AT counts from the header's end; 0: OUT means nothing */
    void (*close)(void);                        /* FILE stays the caller's to close */
    const char *(*why)(void);                   /* of the last 0 */
} aw_modelpack_t;
extern const aw_modelpack_t aw_modelpack_files; /* aw_blockfile.c */
#ifdef AW_MODELPACK_LENGTH_USED
/* How long a model is that lies STORED bytes long in FILE, at its place now: STORED itself unless it is packed. For a caller
 * that wants to know the memory a load takes before it loads; FILE's place means nothing after it. */
static int AW_ModelpackLength(FILE *file,int stored){
    unsigned char head[AW_MODELPACK_HEAD+8];long total;
    if(stored<=(int)sizeof(head) || fread(head,1,sizeof(head),file)!=sizeof(head) || head[0]!='I' || head[1]!='D' ||
       head[2]!='P' || head[3]!='O' || !AW_MODELPACK_IS(head+AW_MODELPACK_HEAD))return stored;
    total=AW_MODELPACK_BYTES(head+AW_MODELPACK_HEAD);
    return total>stored && total<=AW_MODELPACK_HEAD+AW_MODELPACK_MOST?(int)total:stored;
}
#endif
extern const aw_modelpack_t *aw_modelpack;      /* model.c; NULL: no packed models are read (host tests) */
/* The same for what is packed as a whole, "SFB1" its first bytes: a file COM_LoadFile reads (the sounds), a record of
 * areas.awa (aw_inventory.c). At most AW_MODELPACK_MOST true bytes, and never while a model is open: the loading
 * music's service, which runs between two blocks, loads no sound (snd_mix.c, aw_loading_music) */
extern const aw_modelpack_t *aw_packed_whole;   /* aw_fopenbuf.c; NULL: such a file is read as it lies (host tests) */
#endif
