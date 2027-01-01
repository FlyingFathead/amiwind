/* SPDX-License-Identifier: GPL-2.0-or-later
 * Save and export use a sibling scratch file. Never replace a destination in
 * rename: AmigaDOS Rename refuses an existing name, as does the Linux fixture.
 *
 * EDITOR-DISK-SWAP-WRONG-DISK-77: a drive name such as DF0: names whatever disk
 * is in the drive now. Every write, move and delete after the scratch file is
 * made goes through a binding to the volume it was made on (edit_vol_t): on the
 * Amiga a shared lock on the folder, which stays with that volume when another
 * disk is put in the drive, and its volume node's name and creation date; in the
 * Linux fixture, where DF0: is part of a file name, the folder's device and inode.
 * The fixture holds that folder open (a directory descriptor) and makes every
 * call through it, as the Amiga's calls go through the lock: a folder given the
 * drive's name later (another disk) is never reached by them, at the rename and
 * the clean-up included (SAVEGAME-ANY-DRIVE-77).
 * A file's own identity (edit_pin_t) is its header block, date and size on the
 * Amiga and its device, inode, size and last write time in the fixture. A file
 * the game writes is pinned through its open handle (edit_pin_fh), so another
 * disk's file of the same name never passes as it. The callers prove the volume,
 * the file and its bytes before each move or delete, and touch nothing when the
 * proof fails. Include after quakedef.h (MAX_OSPATH). */
#ifndef AW_EDITDISK_H
#define AW_EDITDISK_H
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#ifdef AMIGA
#include <proto/dos.h>
#include <proto/exec.h>
#include <dos/dosextens.h>
#endif

/* No Workbench requester behind the game screen when a disk is absent
 * or write-protected. Restore the process setting on every return path. */
static inline void *edit_quiet(void)
{
#ifdef AMIGA
    struct Process *proc=(struct Process *)FindTask(NULL);
    void *old=proc->pr_WindowPtr;
    proc->pr_WindowPtr=(APTR)-1;
    return old;
#else
    return NULL;
#endif
}
static inline void edit_restore(void *old)
{
#ifdef AMIGA
    ((struct Process *)FindTask(NULL))->pr_WindowPtr=old;
#else
    (void)old;
#endif
}

/* A read-only look by name (the name is resolved again on every call). */
static inline int edit_missing(const char *path)
{
#ifdef AMIGA
    BPTR lk=Lock((CONST_STRPTR)path,ACCESS_READ);
    if(lk){UnLock(lk);SetIoErr(0);errno=0;return 0;}
    return IoErr()==ERROR_OBJECT_NOT_FOUND;
#else
    struct stat st;
    if(lstat(path,&st)==0){errno=0;return 0;}
    return errno==ENOENT;
#endif
}

typedef struct {
    char at[MAX_OSPATH];   /* the folder as given, ending in ':' or '/' (or empty) */
    char vol[32];          /* the volume's name, for the player */
    long id[3];            /* Amiga: the volume's creation date; fixture: the folder's device and inode */
#ifdef AMIGA
    BPTR dir;              /* a shared lock on the folder, bound to that volume */
    int node;              /* the lock names a volume node (a handler without one is never swapped) */
#else
    int dir;               /* the fixture's lock: the folder held open, -1 when unbound */
#endif
} edit_vol_t;
typedef struct {long k[5];} edit_pin_t;
#ifdef AMIGA
typedef BPTR edit_fh;      /* a file written through the binding */
typedef BPTR edit_rh;      /* a file read through the binding */
#else
typedef int edit_fh;
typedef FILE *edit_rh;
#endif

static inline const char *edit_leaf(const char *path)
{
    const char *p=strrchr(path,'/');
    if(!p)p=strchr(path,':');
    return p?p+1:path;
}
/* ASCII names compared as AmigaDOS compares them, without case */
static inline int edit_same_name(const char *a,const char *b)
{
    for(;*a && *b;a++,b++){
        int x=(unsigned char)*a,y=(unsigned char)*b;
        if(x>='a' && x<='z')x-=32;
        if(y>='a' && y<='z')y-=32;
        if(x!=y)return 0;
    }
    return *a==*b;
}

#ifdef AMIGA
static inline void edit_node_read(edit_vol_t *v,char *vol,long *id,int *alive)
{
    struct FileLock *fl=(struct FileLock *)BADDR(v->dir);
    struct DeviceList *dl;const UBYTE *b;int n=0;
    LockDosList(LDF_VOLUMES|LDF_READ);
    dl=(struct DeviceList *)BADDR(fl->fl_Volume);
    if(dl){
        b=(const UBYTE *)BADDR(dl->dl_Name);
        if(b){n=b[0];if(n>31)n=31;memcpy(vol,b+1,n);}
        id[0]=dl->dl_VolumeDate.ds_Days;id[1]=dl->dl_VolumeDate.ds_Minute;id[2]=dl->dl_VolumeDate.ds_Tick;
        *alive=dl->dl_Task!=NULL;
    }
    UnLockDosList(LDF_VOLUMES|LDF_READ);
    vol[n]=0;
}
#else
static inline void edit_folder(const edit_vol_t *v,char *out)
{
    int n=(int)strlen(v->at);
    if(!n || v->at[n-1]==':'){strcpy(out,".");return;}   /* the fixture's VOL:leaf files live in its folder */
    memcpy(out,v->at,n);out[n-1]=0;
}
static inline void edit_full(const edit_vol_t *v,const char *leaf,char *out)
{
    snprintf(out,2*MAX_OSPATH,"%s%s",v->at,leaf);
}
/* LEAF's name in the held folder: in a VOL: folder (the work folder) VOL: is part of the file's name */
static inline void edit_rel(const edit_vol_t *v,const char *leaf,char *out)
{
    int n=(int)strlen(v->at);
    if(!n || v->at[n-1]==':')snprintf(out,2*MAX_OSPATH,"%s%s",v->at,leaf);
    else snprintf(out,2*MAX_OSPATH,"%s",leaf);
}
#endif

/* Bind to the volume PATH's folder is on now; *leaf is PATH's last part. 0 when
 * the folder cannot be reached (IoErr / errno say why). */
static inline int edit_bind(edit_vol_t *v,const char *path,const char **leaf)
{
    const char *l=edit_leaf(path);
    int n=(int)(l-path);
#ifdef AMIGA
    char dir[MAX_OSPATH];int alive=0;
#else
    char dir[MAX_OSPATH];struct stat st;const char *colon;
#endif
    memset(v,0,sizeof(*v));
#ifndef AMIGA
    v->dir=-1;
#endif
    if(n>=MAX_OSPATH){errno=0;return 0;}
    memcpy(v->at,path,n);v->at[n]=0;
    *leaf=l;
#ifdef AMIGA
    memcpy(dir,path,n);dir[n]=0;
    if(n && dir[n-1]=='/')dir[n-1]=0;
    if(!(v->dir=Lock((CONST_STRPTR)dir,ACCESS_READ)))return 0;
    v->node=((struct FileLock *)BADDR(v->dir))->fl_Volume!=0;
    edit_node_read(v,v->vol,v->id,&alive);
    if(!v->vol[0]){
        const char *colon=strchr(path,':');int k=colon && colon-path<31?(int)(colon-path):0;
        memcpy(v->vol,path,k);v->vol[k]=0;
    }
    return 1;
#else
    edit_folder(v,dir);
    if((v->dir=open(dir,O_RDONLY|O_DIRECTORY))<0)return 0;
    if(fstat(v->dir,&st)){close(v->dir);v->dir=-1;return 0;}
    v->id[0]=(long)st.st_dev;v->id[1]=(long)st.st_ino;
    colon=strchr(path,':');
    if(colon && colon-path<32){memcpy(v->vol,path,colon-path);v->vol[colon-path]=0;}
    else strcpy(v->vol,"the game drive");
    return 1;
#endif
}
static inline void edit_unbind(edit_vol_t *v)
{
#ifdef AMIGA
    if(v->dir){UnLock(v->dir);v->dir=0;}
#else
    if(v->dir>=0){close(v->dir);v->dir=-1;}
#endif
}
/* The bound volume is still the one in its drive. */
static inline int edit_here(edit_vol_t *v)
{
#ifdef AMIGA
    char vol[32];long id[3];int alive=0;
    if(!v->node)return 1;
    edit_node_read(v,vol,id,&alive);
    return alive && id[0]==v->id[0] && id[1]==v->id[1] && id[2]==v->id[2];
#else
    char dir[MAX_OSPATH];struct stat st;
    edit_folder(v,dir);
    return !stat(dir,&st) && (long)st.st_dev==v->id[0] && (long)st.st_ino==v->id[1];
#endif
}
/* Two bindings name the same volume: the same name and creation date (Amiga), the same folder (fixture). A disk
 * copied block by block keeps both: the callers' byte checks are what tell such a copy from the original. */
static inline int edit_same_volume(const edit_vol_t *a,const char *vol,const long *id)
{
    return edit_same_name(a->vol,vol) && a->id[0]==id[0] && a->id[1]==id[1] && a->id[2]==id[2];
}

#ifdef AMIGA
static inline LONG edit_done(BPTR old,LONG ok)
{
    LONG e=IoErr();
    CurrentDir(old);SetIoErr(e);
    return ok;
}
#endif
static inline int edit_missing_in(edit_vol_t *v,const char *leaf)
{
#ifdef AMIGA
    BPTR old=CurrentDir(v->dir),lk=Lock((CONST_STRPTR)leaf,ACCESS_READ);
    LONG e=lk?0:IoErr();
    if(lk)UnLock(lk);
    CurrentDir(old);SetIoErr(e);
    if(lk){errno=0;return 0;}
    return e==ERROR_OBJECT_NOT_FOUND;
#else
    char p[2*MAX_OSPATH];struct stat st;
    edit_rel(v,leaf,p);
    if(fstatat(v->dir,p,&st,AT_SYMLINK_NOFOLLOW)==0){errno=0;return 0;}
    return errno==ENOENT;
#endif
}
static inline int edit_create_in(edit_vol_t *v,const char *leaf,edit_fh *fh)
{
#ifdef AMIGA
    BPTR old;
    *fh=0;
    if(!edit_missing_in(v,leaf))return 0;
    AW_KeptDrop();   /* aw_fopenbuf.c: no file its reader closed stays open over a write, a rename or a delete */
    old=CurrentDir(v->dir);
    *fh=Open((CONST_STRPTR)leaf,MODE_NEWFILE);
    return edit_done(old,*fh!=0);
#else
    char p[2*MAX_OSPATH];
    *fh=-1;
    if(!edit_missing_in(v,leaf))return 0;
    edit_rel(v,leaf,p);
    *fh=openat(v->dir,p,O_CREAT|O_WRONLY|O_EXCL,0666);
    return *fh>=0;
#endif
}
static inline int edit_write(edit_fh fh,const void *buf,long n)
{
#ifdef AMIGA
    return Write(fh,(APTR)buf,n)==n;
#else
    return write(fh,buf,(size_t)n)==(ssize_t)n;
#endif
}
static inline int edit_close(edit_fh fh)
{
#ifdef AMIGA
    return Close(fh)!=0;
#else
    return close(fh)==0;
#endif
}
static inline int edit_open_in(edit_vol_t *v,const char *leaf,edit_rh *rh)
{
#ifdef AMIGA
    BPTR old=CurrentDir(v->dir);
    *rh=Open((CONST_STRPTR)leaf,MODE_OLDFILE);
    return edit_done(old,*rh!=0);
#else
    char p[2*MAX_OSPATH];int fd;
    *rh=NULL;
    edit_rel(v,leaf,p);
    if((fd=openat(v->dir,p,O_RDONLY))<0)return 0;
    if(!(*rh=fdopen(fd,"rb")))close(fd);
    return *rh!=NULL;
#endif
}
/* the bytes read, 0 at the end, -1 on an error */
static inline long edit_read(edit_rh rh,void *buf,long n)
{
#ifdef AMIGA
    return Read(rh,buf,n);
#else
    size_t got=fread(buf,1,(size_t)n,rh);
    return ferror(rh)?-1:(long)got;
#endif
}
static inline int edit_close_in(edit_rh rh)
{
#ifdef AMIGA
    return Close(rh)!=0;
#else
    return fclose(rh)==0;
#endif
}
/* LEAF on the bound volume holds exactly the N bytes BYTES, no more and no fewer */
static inline int edit_same_in(edit_vol_t *v,const char *leaf,const char *bytes,long n)
{
    char buf[512];edit_rh rh;long k,got;int ok=1;
    if(n<0 || !edit_open_in(v,leaf,&rh))return 0;
    while(ok && n>0){
        k=n>512?512:n;
        got=edit_read(rh,buf,k);
        if(got!=k || memcmp(buf,bytes,(size_t)k))ok=0;
        else{bytes+=k;n-=k;}
    }
    if(ok && edit_read(rh,buf,1)!=0)ok=0;
    return edit_close_in(rh) && ok;
}
static inline int edit_move_in(edit_vol_t *v,const char *from,const char *to)
{
#ifdef AMIGA
    BPTR old;
    AW_KeptDrop();
    old=CurrentDir(v->dir);
    return edit_done(old,Rename((CONST_STRPTR)from,(CONST_STRPTR)to)!=0);
#else
    char a[2*MAX_OSPATH],b[2*MAX_OSPATH];
    edit_rel(v,from,a);edit_rel(v,to,b);
    if(linkat(v->dir,a,v->dir,b,0))return 0;
    return unlinkat(v->dir,a,0)==0;
#endif
}
static inline int edit_drop_in(edit_vol_t *v,const char *leaf)
{
#ifdef AMIGA
    BPTR old;
    AW_KeptDrop();
    old=CurrentDir(v->dir);
    return edit_done(old,DeleteFile((CONST_STRPTR)leaf)!=0);
#else
    char p[2*MAX_OSPATH];
    edit_rel(v,leaf,p);
    return unlinkat(v->dir,p,0)==0;
#endif
}
/* A file's pin: k[0] and k[1] say which file it is (the Amiga's header block key; the fixture's device and inode),
 * k[2] its size, k[3] and k[4] its date (the Amiga's day and minute*3000+tick; the fixture's last write time). */
#ifdef AMIGA
static inline void edit_pin_fib(const struct FileInfoBlock *fib,edit_pin_t *pin)
{
    pin->k[0]=fib->fib_DiskKey;pin->k[1]=0;pin->k[2]=fib->fib_Size;
    pin->k[3]=fib->fib_Date.ds_Days;pin->k[4]=fib->fib_Date.ds_Minute*3000L+fib->fib_Date.ds_Tick;
}
#else
static inline void edit_pin_stat(const struct stat *st,edit_pin_t *pin)
{
    pin->k[0]=(long)st->st_dev;pin->k[1]=(long)st->st_ino;pin->k[2]=(long)st->st_size;
    pin->k[3]=(long)st->st_mtim.tv_sec;pin->k[4]=(long)st->st_mtim.tv_nsec;
}
#endif
/* LEAF's pin on the bound volume, by its name now */
static inline int edit_pin(edit_vol_t *v,const char *leaf,edit_pin_t *pin)
{
#ifdef AMIGA
    struct FileInfoBlock *fib;BPTR old,lk;int ok=0;
    memset(pin,0,sizeof(*pin));
    if(!(fib=(struct FileInfoBlock *)AllocDosObject(DOS_FIB,NULL)))return 0;
    old=CurrentDir(v->dir);
    if((lk=Lock((CONST_STRPTR)leaf,ACCESS_READ))!=0){
        if(Examine(lk,fib) && fib->fib_DirEntryType<0){edit_pin_fib(fib,pin);ok=1;}
        UnLock(lk);
    }
    edit_done(old,ok);
    FreeDosObject(DOS_FIB,fib);
    return ok;
#else
    char p[2*MAX_OSPATH];struct stat st;
    memset(pin,0,sizeof(*pin));
    edit_rel(v,leaf,p);
    if(fstatat(v->dir,p,&st,0) || !S_ISREG(st.st_mode))return 0;
    edit_pin_stat(&st,pin);
    return 1;
#endif
}
/* The pin of the file FH writes, wherever its name points meanwhile (a disk put in the drive mid-write cannot
 * change which file an open handle writes). Taken after the last write: its size is what the file holds. */
static inline int edit_pin_fh(edit_fh fh,edit_pin_t *pin)
{
#ifdef AMIGA
    struct FileInfoBlock *fib;int ok=0;LONG e=IoErr();
    memset(pin,0,sizeof(*pin));
    if(!(fib=(struct FileInfoBlock *)AllocDosObject(DOS_FIB,NULL)))return 0;
    if(ExamineFH(fh,fib)){edit_pin_fib(fib,pin);ok=1;}
    FreeDosObject(DOS_FIB,fib);
    SetIoErr(e);
    return ok;
#else
    struct stat st;int e=errno;
    memset(pin,0,sizeof(*pin));
    if(fstat(fh,&st) || !S_ISREG(st.st_mode)){errno=e;return 0;}
    edit_pin_stat(&st,pin);
    return 1;
#endif
}
/* The same file. On the Amiga its header block key (its date is set again when a written file is closed, so a pin
 * taken from the handle carries the date before the close); in the fixture its device, inode and last write time
 * (an inode number is soon used again for a new file). The callers check the bytes as well. */
static inline int edit_same_file(const edit_pin_t *a,const edit_pin_t *b)
{
#ifdef AMIGA
    return a->k[0]==b->k[0];
#else
    return a->k[0]==b->k[0] && a->k[1]==b->k[1] && a->k[3]==b->k[3] && a->k[4]==b->k[4];
#endif
}
/* LEAF is the file PIN was taken of and unchanged since: the same file, size and date */
static inline int edit_is(edit_vol_t *v,const char *leaf,const edit_pin_t *pin)
{
    edit_pin_t now;
    return edit_pin(v,leaf,&now) && !memcmp(&now,pin,sizeof(now));
}
/* LEAF is the file PIN was taken of, unchanged or not (see edit_same_file) */
static inline int edit_owns(edit_vol_t *v,const char *leaf,const edit_pin_t *pin)
{
    edit_pin_t now;
    return pin && edit_pin(v,leaf,&now) && edit_same_file(&now,pin);
}
/* A byte sum for a file that is no longer in memory when it is checked again */
static inline unsigned long edit_sum(const char *bytes,long n,unsigned long h)
{
    while(n-->0){h^=(unsigned char)*bytes++;h=(h*16777619UL)&0xffffffffUL;}
    return h;
}
#define EDIT_SUM_START 2166136261UL
static inline int edit_sum_in(edit_vol_t *v,const char *leaf,long *len,unsigned long *sum)
{
    char buf[512];edit_rh rh;long got;
    *len=0;*sum=EDIT_SUM_START;
    if(!edit_open_in(v,leaf,&rh))return 0;
    while((got=edit_read(rh,buf,sizeof(buf)))>0){*sum=edit_sum(buf,got,*sum);*len+=got;}
    return edit_close_in(rh) && got==0;
}
#endif
