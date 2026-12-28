/* SPDX-License-Identifier: GPL-2.0-or-later
 * DBGSCRIPT-EDITOR-IN-GAME-77. A text panel, never a script runner.
 * The draft and the original bytes (to detect changed media) live only while open. */
#include "quakedef.h"
#include "aw_script.h"
#include "aw_scripteditor.h"
#include "aw_listbox.h"
#include "aw_statswin.h"
#include "aw_scriptpath.h"
#include "aw_tryalloc.h"
#ifndef AMIGA
#include <dirent.h>
#endif

extern int aw_editor_freeze,aw_worldui_panel_text,con_asked_reply,keyshift[256];   /* key_repeats: keys.h */
extern qboolean keydown[256];
#define LIMIT 65536
#define NAME_ROOM MAX_OSPATH
#define PAGE_ROWS 7
#define WIN "editor"
#define TITLE "AmiWind Script Editor"
enum {BODY,NEW_DOC,LOAD_DOC,SAVE_DOC,SAVE_AS,CLOSE_DOC,ACTIONS};
enum {EDIT,GET_NAME,PUT_NAME,DISCARD};
typedef struct {
    char text[LIMIT+1],original[LIMIT+1];
    char name[NAME_ROOM],path[MAX_OSPATH],input[NAME_ROOM],msg[240];
    int len,original_len,pos,line,col,top,start,left,dirty,err,errcol;
    int mode,focus,action,field,at,readonly,help;
    int overflow;   /* the name field refused a key as too long: no Load or Save As until it is edited or a row chosen */
    unsigned char held[256];   /* the keys down when the key list closed: inert until let go or pressed afresh */
    char folder[NAME_ROOM],entry[PAGE_ROWS][NAME_ROOM];
    int skip,count,more,selected;
    unsigned long mark;
} draft_t;
static draft_t *ed;
static const char *const labels[ACTIONS]={"Text","New","Load","Save","Save As","Close"};
static const char *const modes[]={"edit","load","saveas","discard"};
/* The Help key (Amiga raw 0x5F, K_PAUSE in keys.c) or F1 lists every key in the window; any key closes the list.
 * An Amiga keyboard has no Home, End or Page keys: its editors' Shift and Ctrl moves come first. */
#define HINT "Help/F1"
static const char *const keys_help[]={
    "Shift-Left/Right  line start/end",
    "Shift-Up/Down     page up/down",
    "Ctrl-Up/Down      file start/end",
    "Ctrl-A/Ctrl-E     line start/end",
    "Home End PgUp PgDn work as well",
    "Ctrl-N new        Ctrl-O load",
    "Ctrl-S save Ctrl-Shift-S save as",
    "Tab/Shift-Tab, Enter: buttons",
    "F2 drive  F3 parent  F5 refresh",
    "Esc/F10 cancels or closes"};
#define HELP_LINES ((int)(sizeof(keys_help)/sizeof(keys_help[0])))
#define HELP_CLOSE "Any key closes this list"

static void message(const char *s){snprintf(ed->msg,sizeof(ed->msg),"%s",s);}
static int fail(const char *s){message(s);return 0;}
static int cw(void){return AW_ConsoleCharWidth();}
static int rh(void){return AW_ConsoleCharHeight()+2;}
static int rows(void){return 104/rh();}
static int cols(void){return 256/cw()-6;}
static int begin_line(int i){while(i && ed->text[i-1]!='\n')i--;return i;}
static int end_line(int i){while(i<ed->len && ed->text[i]!='\n')i++;return i;}
static int advance(int i,int n)
{
    while(n>0 && i<ed->len){i=end_line(i);if(i<ed->len)i++;n--;}
    while(n<0 && i){i=begin_line(i-1);n++;}
    return i;
}
static int column(int i,int n){int end=end_line(i);return i+n>end?end:i+n;}
/* Cache the first visible byte. A repaint only walks the visible rows. */
static void locate(void)
{
    int i,line=1,first=begin_line(ed->pos);
    for(i=0;i<first;i++)if(ed->text[i]=='\n')line++;
    ed->line=line;ed->col=ed->pos-first+1;
    if(ed->top<1 || line<ed->top)ed->top=line;
    if(line>=ed->top+rows())ed->top=line-rows()+1;
    ed->start=advance(first,ed->top-line);
    if(ed->col<=ed->left)ed->left=ed->col-1;
    if(ed->col>ed->left+cols())ed->left=ed->col-cols();
}
static void reset_doc(void)
{
    ed->pos=ed->len=ed->original_len=ed->dirty=ed->err=ed->errcol=ed->left=ed->readonly=0;
    ed->name[0]=ed->path[0]=ed->text[0]=ed->msg[0]=0;
    ed->focus=BODY;ed->mode=EDIT;locate();
}
static int local_path(char *out,const char *name)
{
    int n=snprintf(out,MAX_OSPATH,"%s/awdbg/%s",com_gamedir,name);
    return n>0 && n<MAX_OSPATH;
}
/* Bare names belong to the game first, even if the remote console has a
 * second copy. Never silently substitute a different disk. */
static int resolve_name(const char *input,char *name,char *path,int loading)
{
    int qualified=strchr(input,':')!=NULL,n;
    const char *leaf=leaf_of(input),*dot=strrchr(leaf,'.');
    char alt[72],other[MAX_OSPATH];
    if(qualified){
        const char *error=volume_name(input,name,NAME_ROOM);
        if(error)return fail(error);
        strcpy(path,name);
        if(!filesystem_path(path))return fail(disk_error("Not a mounted file system"));
        return 1;
    }
    if(!path_ok(input) || !*leaf)return fail("Use NAME or VOLUME:NAME");
    if(dot && !script_suffix(leaf))return fail("Use .awdbg or .txt");
    n=snprintf(name,NAME_ROOM,"%s%s",input,dot?"":".awdbg");
    if(n<0 || n>=NAME_ROOM)return fail("Path too long");
    if(!loading && strlen(leaf_of(name))>30)return fail("Name over 30 including suffix");
    if(!AW_ScriptNameOk(name))return fail("Invalid game script name");
    if(!local_path(path,name))return fail("Game path too long");
    if(loading && edit_missing(path)){
        if(AW_ScriptImageName(name,alt,sizeof(alt)) && local_path(other,alt) && !edit_missing(other))
            strcpy(path,other);
        else if(AW_ScriptFindFile(name,other,sizeof(other)))strcpy(path,other);
    }
    return 1;
}
static int remote_first(void)
{
    char other[MAX_OSPATH];
    return !strchr(ed->name,':') && AW_ScriptFindFile(ed->name,other,sizeof(other)) &&
           Q_strcasecmp(other,ed->path);
}
static int read_doc(const char *word)
{
    char name[NAME_ROOM],path[MAX_OSPATH],*buf,game[MAX_OSPATH],alt[72];
    FILE *f;int i,n,ok,used=0;
    if(!resolve_name(word,name,path,1))return 0;
    if(!(f=fopen(path,"rb")))return fail(disk_error("Cannot open file"));
    buf=AW_TryMalloc(LIMIT+1);
    if(!buf){fclose(f);return fail("No room to load");}
    n=(int)fread(buf,1,LIMIT+1,f);ok=!ferror(f) && n<=LIMIT && feof(f);
    if(fclose(f))ok=0;
    for(i=0;ok && i<n;i++){
        unsigned char c=(unsigned char)buf[i];
        if(c<32 && c!='\n' && c!='\t' && !(c=='\r' && i+1<n && buf[i+1]=='\n'))ok=0;
    }
    if(!ok){free(buf);return fail("Read failed, binary or >64 KiB");}
    reset_doc();
    strcpy(ed->name,name);strcpy(ed->path,path);
    ed->original_len=n;memcpy(ed->original,buf,n);
    for(i=0;i<n;i++)if(buf[i]!='\r')ed->text[used++]=buf[i];
    ed->len=used;ed->text[used]=0;free(buf);
    if(!strchr(name,':')){
        ed->readonly=!(local_path(game,name) && !strcmp(path,game));
        if(ed->readonly && AW_ScriptImageName(name,alt,sizeof(alt)) && local_path(game,alt) && !strcmp(path,game))
            ed->readonly=0;
    }
    if(ed->readonly)message("Remote copy: use Save As");
    else if(remote_first())message("Game copy. Run uses remote!");
    else message(strchr(name,':')?"Loaded from named volume":"Loaded from game drive");
    return 1;
}
/* Match Cmd_TokenizeString, including quoted words, punctuation and comments.
 * Leave an extra zero after an unterminated quote (COM_Parse consumes its NUL). */
static int fits_debug(const char *text)
{
    char line[258],*p;int count=1;
    snprintf(line,sizeof(line)-1,"%s",text);line[strlen(line)+1]=0;
    p=COM_Parse(line);
    if(!p || (Q_strcasecmp(com_token,"dbg") && Q_strcasecmp(com_token,"debug") &&
              Q_strcasecmp(com_token,"aw") && Q_strcasecmp(com_token,"amiwind")))return 1;
    while((p=COM_Parse(p))!=NULL)if(++count>20)return 0;
    return 1;
}
static int problem(int line,int col)
{
    ed->err=line;ed->errcol=col;ed->mode=EDIT;ed->focus=BODY;
    ed->pos=column(advance(0,line-1),col-1);locate();return 0;
}
/* EDITOR-DISK-SWAP-WRONG-DISK-77. A save works on the volume its folder was on
 * when it began (aw_editdisk.h). Before each move or delete it proves that volume
 * is still in the drive, that the file is the one this save made (pinned through
 * its handle) or moved, and its bytes; before aw-edit.old goes, that the published
 * script is the save's too: the file its handle wrote, every byte of the draft and
 * nothing after it, read back at once after the publish and again by a later
 * finish. When the script is missing or changed with the disk in the drive,
 * aw-edit.old stays (it may be the only original left), the text stays unsaved and
 * the player is told to recover aw-edit.old. A save that cannot prove it touches nothing more: its files are kept
 * on that volume, the player is told which disk to put back, and the next save or
 * load finishes the work once that volume is in the drive again. Nothing is done
 * to another disk's files, nor to a file whose bytes do not match, even on a disk
 * with the same name and date. Such a copy can claim every identity the first disk's
 * files have (the Amiga's header blocks, the fixture's spoofed inodes): only bytes
 * tell them apart, and a copy whose every checked byte matches too is not told apart
 * at all; nothing here proves which physical disk is in the drive. One kept save at a time: a later one replaces the
 * record, and the files of the earlier one stay where they are. */
static struct {
    char path[MAX_OSPATH],vol[32];   /* the script, and the name of the volume it is on */
    long id[3];
    int restore,drop_old,drop_new;   /* restore: aw-edit.old goes back to the script's name */
    edit_pin_t old_pin,new_pin;      /* aw-edit.old as this save moved it there; the draft as this save wrote it */
    int old_known,new_known;
    long old_len,new_len;            /* the original's bytes; the draft's (all of it, or what a failed write left) */
    unsigned long old_sum,new_sum;
} kept;
enum {GONE,SAME,OTHER};
static void keep(const edit_vol_t *v,const char *path,int restore,int drop_old,int drop_new,
                 const edit_pin_t *old_pin,const edit_pin_t *new_pin,long new_len)
{
    strcpy(kept.path,path);strcpy(kept.vol,v->vol);memcpy(kept.id,v->id,sizeof(kept.id));
    kept.restore=restore;kept.drop_old=drop_old;kept.drop_new=drop_new;
    kept.old_known=old_pin!=NULL;if(old_pin)kept.old_pin=*old_pin;
    kept.new_known=new_pin!=NULL && new_len>=0 && new_len<=ed->len;if(new_pin)kept.new_pin=*new_pin;
    kept.old_len=ed->original_len;kept.old_sum=edit_sum(ed->original,ed->original_len,EDIT_SUM_START);
    kept.new_len=kept.new_known?new_len:0;kept.new_sum=edit_sum(ed->text,kept.new_len,EDIT_SUM_START);
}
/* The save stops with its files kept: the disk to put back, or (the disk in the drive but FILE not provably the
 * save's) the file to recover by hand. */
static int kept_note(edit_vol_t *v,const char *file)
{
    if(!edit_here(v))snprintf(ed->msg,sizeof(ed->msg),"Disk changed: put back %s",v->vol);
    else snprintf(ed->msg,sizeof(ed->msg),"Recover %s on %s",file,v->vol);
    return 0;
}
/* LEAF on the kept save's volume: GONE, SAME (the file the save left there, with the bytes it had) or OTHER.
 * EXACT: unchanged since PIN was taken (a file the save moved); else the same file (one it wrote, see edit_pin_fh). */
static int kept_file(edit_vol_t *v,const char *leaf,const edit_pin_t *pin,int known,int exact,long len,
                     unsigned long sum)
{
    edit_pin_t now;long n;unsigned long s;
    if(edit_missing_in(v,leaf))return GONE;
    if(!known || !edit_pin(v,leaf,&now) || (exact?memcmp(&now,pin,sizeof(now))!=0:!edit_same_file(&now,pin)))
        return OTHER;
    return edit_sum_in(v,leaf,&n,&s) && n==len && s==sum?SAME:OTHER;
}
/* Finish the kept save when its volume is in the drive again. TARGET, a save's path (NULL for a load), is refused
 * while that script's work cannot be done; a load is told. A file is moved or removed only when it is the one the
 * save left and holds the bytes it had; aw-edit.old is removed only once the published script is proven too. A
 * draft that is not provably the save's is left for the player and never holds a save up. */
static const char *settle(const char *target)
{
    static char why[64];
    edit_vol_t v;const char *leaf;int old=GONE,neu=GONE,hold=0,wait=0;
    if(!kept.path[0])return NULL;
    if(!edit_bind(&v,kept.path,&leaf) || !edit_same_volume(&v,kept.vol,kept.id) || !edit_here(&v)){
        edit_unbind(&v);
        snprintf(why,sizeof(why),"Put back %s first",kept.vol);
        return target && edit_same_name(target,kept.path)?why:NULL;
    }
    if(kept.restore || kept.drop_old)
        old=kept_file(&v,"aw-edit.old",&kept.old_pin,kept.old_known,1,kept.old_len,kept.old_sum);
    if(kept.drop_new)neu=kept_file(&v,"aw-edit.new",&kept.new_pin,kept.new_known,0,kept.new_len,kept.new_sum);
    if(old==OTHER)hold=1;
    else if(old==SAME && kept.restore){
        if(!edit_move_in(&v,"aw-edit.old",leaf)){snprintf(why,sizeof(why),"%s",disk_error("Check aw-edit.old"));hold=2;}
    }else if(old==SAME){
        /* the published script missing or not the save's: aw-edit.old may be the only copy left */
        if(kept_file(&v,leaf,&kept.new_pin,kept.new_known,0,kept.new_len,kept.new_sum)!=SAME)hold=1;
        else if(!edit_drop_in(&v,"aw-edit.old")){snprintf(why,sizeof(why),"%s",disk_error("Check aw-edit.old"));hold=2;}
    }
    /* the original neither kept nor back under its name: not this disk after all, or not yet */
    else if(kept.restore && kept_file(&v,leaf,&kept.old_pin,kept.old_known,0,kept.old_len,kept.old_sum)!=SAME)wait=1;
    if(hold==1)snprintf(why,sizeof(why),"Recover aw-edit.old on %s",kept.vol);
    if(!hold && !wait){
        kept.restore=kept.drop_old=0;
        if(neu==SAME)edit_drop_in(&v,"aw-edit.new");
        if(neu!=OTHER)kept.path[0]=0;
    }
    edit_unbind(&v);
    return hold && (!target || edit_same_name(target,kept.path))?why:NULL;
}
/* FILE on the bound volume is the file this save wrote (MADE, from its handle: aw-edit.new, or the script once the
 * draft is published under its name) and holds the text's first N bytes and nothing after them: all of them, or
 * after a failed write what its handle said the file held */
static int draft_in(edit_vol_t *v,const char *file,const edit_pin_t *made,long n)
{
    return made && n>=0 && n<=ed->len && edit_here(v) && edit_owns(v,file,made) &&
           edit_same_in(v,file,ed->text,n);
}
static int draft_ours(edit_vol_t *v,const edit_pin_t *made,long n){return draft_in(v,"aw-edit.new",made,n);}
static int original_ours(edit_vol_t *v,const edit_pin_t *moved)
{
    return moved && edit_here(v) && edit_is(v,"aw-edit.old",moved) &&
           edit_same_in(v,"aw-edit.old",ed->original,ed->original_len);
}
/* Remove this save's draft (see draft_ours); when that cannot be proven it is kept and the player told. */
static int drop_draft(edit_vol_t *v,const char *path,const edit_pin_t *made,long n)
{
    if(draft_ours(v,made,n)){edit_drop_in(v,"aw-edit.new");return 1;}
    keep(v,path,0,0,1,NULL,made,n);return kept_note(v,"aw-edit.new");
}
static int write_bound(edit_vol_t *v,const char *leaf,const char *name,const char *path,int replace)
{
    char draft[MAX_OSPATH+12];const char *error=NULL;
    edit_pin_t made,before,moved;const edit_pin_t *mine=NULL,*backup=NULL;
    edit_fh fd;int line,cleanup=0,wrote;long have=-1;
    if(!edit_missing_in(v,"aw-edit.old"))return fail(disk_error("Check disk and aw-edit.old"));
    if(!edit_create_in(v,"aw-edit.new",&fd))return fail(disk_error("Cannot create aw-edit.new"));
    wrote=edit_write(fd,ed->text,ed->len);
    if(!wrote)error=disk_error("Incomplete write");
    /* the draft is the file this handle wrote, wherever its name points later */
    if(edit_pin_fh(fd,&made)){mine=&made;have=made.k[2];}
    if(!edit_close(fd) && !error){error=disk_error("Cannot close new file");wrote=0;}
    if(!error && !draft_ours(v,mine,ed->len))error=disk_error("Write verification failed");
    /* after a failed write the file holds what its handle said; after a failed readback nothing but the whole draft
     * is the save's */
    if(error)return drop_draft(v,path,mine,wrote?ed->len:have)?fail(error):0;
    snprintf(draft,sizeof(draft),"%saw-edit.new",v->at);
    if(!AW_ScriptCheckDraft(name,draft,fits_debug,ed->msg,sizeof(ed->msg))){
        line=!strncmp(ed->msg,"line ",5)?atoi(ed->msg+5):1;
        drop_draft(v,path,mine,ed->len);
        return problem(line>0?line:1,1);
    }
    if(replace){
        if(!edit_here(v) || !edit_same_in(v,leaf,ed->original,ed->original_len) || !edit_pin(v,leaf,&before) ||
           !edit_move_in(v,leaf,"aw-edit.old")){
            error=disk_error("Changed or locked: Save As");
            return drop_draft(v,path,mine,ed->len)?fail(error):0;
        }
        /* the backup is the original moved: the same file under its new name */
        if(edit_pin(v,"aw-edit.old",&moved) && edit_same_file(&moved,&before))backup=&moved;
    }
    if(!draft_ours(v,mine,ed->len) || !edit_move_in(v,"aw-edit.new",leaf)){
        error=disk_error("Save failed: file kept");
        if(replace){
            if(!original_ours(v,backup)){keep(v,path,1,0,1,backup,mine,ed->len);return kept_note(v,"aw-edit.old");}
            if(!edit_move_in(v,"aw-edit.old",leaf)){
                if(!edit_here(v)){keep(v,path,1,0,1,backup,mine,ed->len);return kept_note(v,"aw-edit.old");}
                drop_draft(v,path,mine,ed->len);return fail("Recover from aw-edit.old");
            }
        }
        return drop_draft(v,path,mine,ed->len)?fail(error):0;
    }
    /* aw-edit.old goes only when, on the bound volume still in its drive, the script is proven the draft this save
     * published (the file its handle wrote, the whole text and nothing after it) and aw-edit.old the original it moved.
     * The disk changed meanwhile (2): the save is done there and aw-edit.old waits for that disk (settle). The script
     * missing, changed or unreadable with the disk in the drive (3): aw-edit.old may be the only original left, so it
     * stays, the text stays unsaved and the player is told to recover it. Kept before the original bytes are replaced
     * in memory. */
    if(replace){
        if(!edit_here(v)){keep(v,path,0,1,0,backup,mine,ed->len);cleanup=2;}
        else if(!draft_in(v,leaf,mine,ed->len)){keep(v,path,0,1,0,backup,mine,ed->len);cleanup=3;}
        else if(!original_ours(v,backup)){keep(v,path,0,1,0,backup,mine,ed->len);cleanup=2;}
        else if(!edit_drop_in(v,"aw-edit.old"))cleanup=1;
    }
    strcpy(ed->name,name);strcpy(ed->path,path);
    memcpy(ed->original,ed->text,ed->len);ed->original_len=ed->len;
    ed->readonly=ed->err=ed->errcol=0;ed->mode=EDIT;ed->focus=BODY;
    ed->dirty=cleanup==3;   /* the discard question keeps guarding a text no file is proven to hold */
    if(cleanup==3)return kept_note(v,"aw-edit.old");
    if(cleanup==2)snprintf(ed->msg,sizeof(ed->msg),"Saved; aw-edit.old kept on %s",v->vol);
    else if(cleanup)message("Saved; check aw-edit.old");
    else if(remote_first())message("Game saved. Run uses remote!");
    else message("Saved and validated");
    return 1;
}
static int write_doc(int as)
{
    char name[NAME_ROOM],path[MAX_OSPATH];
    const char *leaf,*held;edit_vol_t v;
    int i,k=0,line=1,ok,replace;
    if(as){
        if(!resolve_name(ed->input,name,path,0))return 0;
    }else{strcpy(name,ed->name);strcpy(path,ed->path);}
    replace=ed->path[0] && !strcmp(ed->path,path);
    if(strlen(leaf_of(path))>30)return fail("Name over 30 including suffix");
    if(replace && ed->readonly)return fail("Remote: use a local name");
    if((held=settle(path))!=NULL)return fail(held);
    if(!replace && !edit_missing(path))return fail(disk_error("Exists: choose another name"));
    for(i=0;i<ed->len;i++){
        if(ed->text[i]=='\n'){k=0;line++;}
        else if(++k>255){message("Line exceeds 255 characters");return problem(line,256);}
    }
    if(leaf_of(path)-path+12>=MAX_OSPATH)return fail("Path too long for safe save");
    if(!edit_bind(&v,path,&leaf))return fail(disk_error("Cannot create aw-edit.new"));
    ok=write_bound(&v,leaf,name,path,replace);
    edit_unbind(&v);
    return ok;
}

static int load_doc(const char *word)
{
    void *old=edit_quiet();
    const char *held=settle(NULL);
    int ok=read_doc(word);
    if(held)message(held);   /* a kept save that needs the player: said over the load's own line */
    edit_restore(old);return ok;
}
static int save_doc(int as)
{
    void *old=edit_quiet();
    int ok=write_doc(as);
    edit_restore(old);return ok;
}

/* Keep just the visible page. Release the directory lock before returning
 * to the event loop, so DF0: can be ejected between operations. */
static void list_entry(const char *name,int dir,int *skip)
{
    int n;
    if(!*name || name[0]=='.' || strchr(name,':') || strchr(name,'/') || !path_ok(name))return;
    if(!dir && !script_suffix(name))return;
    if(strlen(ed->folder)+strlen(name)+(dir?1:0)>=NAME_ROOM)return;
    if(*skip>0){(*skip)--;return;}
    if(ed->count==PAGE_ROWS){ed->more=1;return;}
    n=ed->count++;
    strcpy(ed->entry[n],name);
    if(dir)strcat(ed->entry[n],"/");
}
static int list_dir(char *dir,int skip)
{
    int n=(int)strlen(dir);
    if(n && dir[n-1]=='/')dir[n-1]=0;
    if(!filesystem_path(dir))return fail(disk_error("Not a mounted file system"));
#ifdef AMIGA
    {
        BPTR lock;
        struct FileInfoBlock info;
        const char *error=NULL;
        if(!(lock=Lock((CONST_STRPTR)dir,ACCESS_READ)))return fail(disk_error("Folder unavailable"));
        if(!Examine(lock,&info) || info.fib_DirEntryType<=0)error=disk_error("Cannot read folder");
        else{
            while(!ed->more && ExNext(lock,&info))
                list_entry((const char *)info.fib_FileName,info.fib_DirEntryType>0,&skip);
            if(!ed->more && IoErr()!=ERROR_NO_MORE_ENTRIES)error=disk_error("Incomplete folder read");
        }
        UnLock(lock);
        if(error)return fail(error);
    }
#else
    {
        /* Native fixtures use files named VOL:leaf and directories VOL:folder. */
        DIR *d;struct dirent *e;struct stat st;char path[2*MAX_OSPATH];
        int root=dir[strlen(dir)-1]==':',len=(int)strlen(dir);
        if(!(d=opendir(root?".":dir)))return fail(disk_error("Folder unavailable"));
        while(!ed->more && (e=readdir(d))!=NULL){
            const char *item=e->d_name;
            if(root && strncmp(item,dir,len))continue;
            if(snprintf(path,sizeof(path),"%s/%s",root?".":dir,item)>=(int)sizeof(path))continue;
            if(lstat(path,&st) || (!S_ISREG(st.st_mode) && !S_ISDIR(st.st_mode)))continue;
            list_entry(item+(root?len:0),S_ISDIR(st.st_mode),&skip);
        }
        closedir(d);
    }
#endif
    return 1;
}
static void refresh(int skip)
{
    char dir[MAX_OSPATH];void *old;int ok;
    int n=(int)(leaf_of(ed->input)-ed->input);
    ed->selected=-1;ed->count=ed->more=0;ed->skip=skip;ed->field=0;
    drive_case(ed->input);memcpy(ed->folder,ed->input,n);ed->folder[n]=0;
    if(n && !path_ok(ed->folder)){message("Invalid folder");return;}
    if(strchr(ed->folder,':'))strcpy(dir,ed->folder);
    else if(!local_path(dir,ed->folder)){message("Folder path too long");return;}
    old=edit_quiet();
    ok=list_dir(dir,skip);
    edit_restore(old);
    if(!ok){ed->count=ed->more=0;return;}
    if(!ed->count && skip){refresh(0);return;}
    message(ed->count?"":"No scripts in folder");
}
static void choose_entry(int index)
{
    const char *name=ed->entry[index];int folder=strchr(name,'/')!=NULL;
    strcpy(ed->input,ed->folder);strcat(ed->input,name);
    ed->at=(int)strlen(ed->input);ed->field=0;ed->selected=-1;ed->overflow=0;
    if(folder)refresh(0);
    else if(ed->mode==GET_NAME)load_doc(ed->input);
    else message("Use a new file name");
}
static void parent_folder(void)
{
    int n=(int)strlen(ed->folder);
    if(!n || ed->folder[n-1]!='/')return;
    ed->folder[n-1]=0;ed->overflow=0;
    ed->at=(int)(leaf_of(ed->folder)-ed->folder);
    memcpy(ed->input,ed->folder,ed->at);ed->input[ed->at]=0;
    refresh(0);
}

/* All gestures (including headless keys and pointer clicks) use these same actions.
 * The prompt never replaces the current document until the new one is readable. */
static int action(int which,int confirmed)
{
    if(ed->dirty && !confirmed && (which==CLOSE_DOC || which==NEW_DOC || which==LOAD_DOC)){
        ed->mode=DISCARD;ed->action=which;ed->field=1;message("Discard unsaved changes?");return 1;
    }
    ed->focus=BODY;ed->mode=EDIT;message("");
    if(which==CLOSE_DOC)return 0;
    if(which==NEW_DOC)reset_doc();
    else if(which==SAVE_DOC && ed->name[0] && !ed->readonly)save_doc(0);
    else if(which!=BODY){
        ed->mode=which==LOAD_DOC?GET_NAME:PUT_NAME;
        ed->field=ed->at=ed->overflow=0;ed->input[0]=0;refresh(0);
    }
    return 1;
}
/* Where a key sends the cursor in a line or the document, before the plain arrows: an Amiga keyboard has no Home,
 * End or Page keys, so Shift-Left/Right are the line's ends and Ctrl-Up/Down the document's (as the Amiga editors),
 * Ctrl-A/Ctrl-E the line's ends too (as the console line, keys.c); Home and End, with Ctrl the document's ends, stay
 * where a keyboard sends them. -1: not such a key. */
static int line_end_key(int k)
{
    int ctrl=keydown[K_CTRL],c=k>='A' && k<='Z'?k-'A'+'a':k;
    if(ctrl && (k==K_HOME || k==K_UPARROW))return 0;
    if(ctrl && (k==K_END || k==K_DOWNARROW))return 3;
    if(k==K_HOME || (keydown[K_SHIFT] && k==K_LEFTARROW) || (ctrl && c=='a'))return 1;
    if(k==K_END || (keydown[K_SHIFT] && k==K_RIGHTARROW) || (ctrl && c=='e'))return 2;
    return -1;
}
static void edit_key(int k)
{
    int i=ed->pos,delta=0,start=begin_line(i),next,n,to=line_end_key(k);
    if(to>=0)i=to==0?0:to==1?start:to==2?end_line(i):ed->len;
    else if(k==K_LEFTARROW){if(i)i--;}
    else if(k==K_RIGHTARROW){if(i<ed->len)i++;}
    else if(k==K_UPARROW || k==K_DOWNARROW || k==K_PGUP || k==K_PGDN || k==K_MWHEELUP || k==K_MWHEELDOWN){
        n=k==K_PGUP?-rows():k==K_PGDN?rows():k==K_MWHEELUP?-3:k==K_MWHEELDOWN?3:k==K_UPARROW?-1:1;
        if(keydown[K_SHIFT] && (k==K_UPARROW || k==K_DOWNARROW))n*=rows();   /* Shift-Up/Down: a page */
        next=advance(start,n);
        if(n>0 && next==ed->len && next && ed->text[next-1]!='\n')next=begin_line(next);
        i=column(next,i-start);
    }
    else if(k==K_BACKSPACE && i){delta=-1;i--;}
    else if(k==K_DEL && i<ed->len)delta=-1;
    else if(k==K_ENTER || (k>=32 && k<127)){
        if(ed->len==LIMIT){message("64 KiB limit");return;}
        delta=1;
    }
    if(delta){
        if(delta<0)memmove(ed->text+i,ed->text+i+1,ed->len-i);
        else{
            memmove(ed->text+i+1,ed->text+i,ed->len-i+1);
            ed->text[i++]=(char)(k==K_ENTER?'\n':k);
        }
        ed->len+=delta;ed->dirty=1;ed->err=ed->errcol=0;message("");
    }
    ed->pos=i;locate();
}
#define LEFT (AW_LISTBOX_X+6)
#define WIDTH (AW_LISTBOX_W-12)
#define BAR 28
#define FIRST 56
#define FIELD 149
#define BUTTONS 162
#define STATUS 162
/* Leave eight large-font columns for Save As. */
static const int edges[]={0,0,44,92,140,204,260};
static int inside(int x,int y,int a,int b,int w,int h)
{
    return x>=a && x<a+w && y>=b && y<b+h;
}
/* The cursor's line and column, and the Help hint at the right end of that row when both fit. */
static void status_line(char *out,int size)
{
    snprintf(out,size,"Ln %d Col %d  %d B",ed->line,ed->col,ed->len);
}
static int hint_width(void){return (int)strlen(HINT)*cw();}
static int hint_shown(void)
{
    char line[64];
    if(ed->mode!=EDIT || ed->help)return 0;
    status_line(line,sizeof(line));
    return (int)strlen(line)+1+(int)strlen(HINT)<=WIDTH/cw();
}
static int prompt_key(int k,int x,int y)
{
    int confirm=ed->mode==DISCARD,last=confirm?1:2,n=(int)strlen(ed->input),i=ed->at;
    if(k==K_MOUSE1){
        if(!confirm && inside(x,y,LEFT,BAR,258,13)){
            i=(x-LEFT)/86;k=i==0?K_F2:i==1?K_F5:K_F3;
        }else if(!confirm && inside(x,y,LEFT,FIRST,WIDTH,ed->count*rh())){
            choose_entry((y-FIRST)/rh());return 1;
        }else if(inside(x,y,LEFT,BUTTONS,WIDTH,13)){ed->field=(x-LEFT)/(WIDTH/2)+last-1;k=K_ENTER;}
        else if(!confirm && inside(x,y,LEFT,FIELD,WIDTH,12)){ed->field=0;ed->selected=-1;ed->at=n;return 1;}
        else return 1;
    }
    if(k==K_ESCAPE || (k==K_ENTER && ed->field==last)){
        ed->mode=EDIT;ed->focus=BODY;message("");return 1;
    }
    if(!confirm && k==K_F5){refresh(0);return 1;}
    if(!confirm && k==K_F3){parent_folder();return 1;}
    /* Resolve modified arrows before the browser can select a different file. */
    if(!confirm && keydown[K_CTRL] && (k==K_UPARROW || k==K_DOWNARROW)){
        if(!ed->field){ed->selected=-1;ed->at=k==K_UPARROW?0:n;}
        return 1;
    }
    if(!confirm && keydown[K_SHIFT]){
        if(k==K_UPARROW)k=K_PGUP;
        else if(k==K_DOWNARROW)k=K_PGDN;
    }
    if(!confirm && (k==K_DOWNARROW || k==K_MWHEELDOWN || k==K_UPARROW || k==K_MWHEELUP ||
                     k==K_PGUP || k==K_PGDN)){
        int down=k==K_DOWNARROW || k==K_PGDN || k==K_MWHEELDOWN;
        ed->field=0;
        if(down && (k==K_PGDN || ed->selected+1>=ed->count) && ed->more){
            refresh(ed->skip+PAGE_ROWS);ed->selected=ed->count?0:-1;
        }else if(!down && (k==K_PGUP || ed->selected<=0) && ed->skip){
            refresh(ed->skip-PAGE_ROWS);ed->selected=ed->count-1;
        }else if(k==K_PGDN){if(ed->count)ed->selected=ed->count-1;}   /* no page after it: its last row */
        else if(k==K_PGUP){if(ed->selected>0)ed->selected=0;}         /* no page before it: its first row */
        else if(down && ed->selected+1<ed->count)ed->selected++;
        else if(!down && ed->selected>=0)ed->selected--;
        return 1;
    }
    if(!confirm && k==K_ENTER && ed->selected>=0){choose_entry(ed->selected);return 1;}
    ed->selected=-1;
    if(k==K_TAB || (ed->field && k==K_RIGHTARROW)){
        ed->field=(ed->field+(keydown[K_SHIFT]?last:1))%(last+1);return 1;}
    if(k==K_ENTER){
        if(confirm)return action(ed->action,1);
        /* the field still holds the name from before the refused key (in Save As it can be the open file's own
         * path, which a save would replace): nothing is loaded or saved until the name is edited or a row chosen */
        if(ed->overflow){message("Name too long: edit it first");return 1;}
        if(!*leaf_of(ed->input)){refresh(0);return 1;}
        if(ed->mode==GET_NAME)load_doc(ed->input);else save_doc(1);
        return 1;
    }
    if(!confirm && k==K_F2){
        if(strchr(ed->input,':')){
            const char *relative=strchr(ed->input,':')+1;
            ed->at=(int)strlen(relative);memmove(ed->input,relative,ed->at+1);
        }
        else if(n+4<NAME_ROOM){memmove(ed->input+4,ed->input,n+1);memcpy(ed->input,"DF0:",4);ed->at=n+4;}
        else{ed->overflow=1;message("Name too long");return 1;}
        ed->overflow=0;refresh(0);return 1;
    }
    if(confirm || ed->field){
        if(k==K_LEFTARROW || k==K_RIGHTARROW)ed->field=last-1+(k==K_RIGHTARROW);
        return 1;
    }
    if(line_end_key(k)>=0)i=line_end_key(k)<2?0:n;   /* the name is one line: its ends */
    else if(k==K_LEFTARROW && i)i--;
    else if(k==K_RIGHTARROW && i<n)i++;
    else if(k==K_BACKSPACE && i){memmove(ed->input+i-1,ed->input+i,n-i+1);i--;ed->overflow=0;}
    else if(k==K_DEL && i<n){memmove(ed->input+i,ed->input+i+1,n-i);ed->overflow=0;}
    else if(k>=32 && k<127){
        if(n>=NAME_ROOM-1){ed->overflow=1;message("Name too long");return 1;}
        memmove(ed->input+i+1,ed->input+i,n-i+1);ed->input[i++]=(char)k;ed->overflow=0;message("");
    }
    ed->at=i;
    n=(int)(leaf_of(ed->input)-ed->input);
    if(n!=(int)strlen(ed->folder) || strncmp(ed->input,ed->folder,n))refresh(0);
    return 1;
}
static int key(int k,int x,int y)
{
    int i,where,c=k&255;
    if(!++ed->mark)ed->mark=1;
    /* the key list: any key (a click too) closes it and does nothing else; a modifier keeps it. Key_Event passes the
     * repeats of Help (K_PAUSE) and Backspace on, so each key that was down when the list closed (the closing key,
     * and one held since before the list opened) stays inert until its own release, after which Key_Event counts its
     * next press from 1, or a fresh press. Another key, a modifier too, never ends that. */
    if(ed->held[c]){
        if(key_repeats[c]>1)return 1;
        ed->held[c]=0;
    }
    if(ed->help){
        if(k!=K_SHIFT && k!=K_CTRL && k!=K_ALT && key_repeats[c]<2){
            ed->help=0;ed->held[c]=1;
            for(i=0;i<256;i++)if(keydown[i])ed->held[i]=1;
        }
        return 1;
    }
    /* Shift, Ctrl or Alt alone: nothing. Their presses reach the window too, and in Load and Save As anything that
     * falls through drops the highlighted row, so Enter would take the typed name instead of the row */
    if(k==K_SHIFT || k==K_CTRL || k==K_ALT)return 1;
    if(k==K_PAUSE || k==K_F1){ed->help=1;return 1;}
    if(k==K_F10 || k==96)k=K_ESCAPE;
    if(keydown[K_SHIFT] && k>=32 && k<127)k=keyshift[k];
    if(ed->mode!=EDIT)return prompt_key(k,x,y);
    if(k==K_ESCAPE)return action(CLOSE_DOC,0);
    if(k==K_MOUSE1){
        if(hint_shown() && inside(x,y,LEFT+WIDTH-hint_width(),STATUS,hint_width(),rh())){ed->help=1;return 1;}
        if(inside(x,y,LEFT,BAR,WIDTH,13)){
            for(i=NEW_DOC;i<ACTIONS;i++)if(x<LEFT+edges[i+1])return action(i,0);
        }
        if(inside(x,y,LEFT,FIRST,WIDTH,rows()*rh())){
            where=(x-LEFT)/cw()-6;i=advance(ed->start,(y-FIRST)/rh());
            ed->pos=column(i,ed->left+(where>0?where:0));ed->focus=BODY;locate();
        }
        return 1;
    }
    if(k==K_TAB){ed->focus=(ed->focus+(keydown[K_SHIFT]?ACTIONS-1:1))%ACTIONS;return 1;}
    if(keydown[K_CTRL]){
        if(k=='s' || k=='S')return action(keydown[K_SHIFT]?SAVE_AS:SAVE_DOC,0);
        if(k=='o' || k=='O')return action(LOAD_DOC,0);
        if(k=='n' || k=='N')return action(NEW_DOC,0);
        if(ed->focus || line_end_key(k)<0)return 1;   /* Ctrl's moves are the text's only */
    }
    if(ed->focus){
        if(k==K_ENTER || k==K_SPACE)return action(ed->focus,0);
        if(k==K_RIGHTARROW)ed->focus=ed->focus==CLOSE_DOC?NEW_DOC:ed->focus+1;
        if(k==K_LEFTARROW)ed->focus=ed->focus==NEW_DOC?CLOSE_DOC:ed->focus-1;
        if(k==K_DOWNARROW)ed->focus=BODY;
    }else edit_key(k);
    return 1;
}
static void letters(int x,int y,const char *p,int count,int muted)
{
    int ink=AW_UIColor(193,152,102);
    while(count-->0 && *p && *p!='\n'){
        int c=*p=='\t'?' ':(unsigned char)*p;
        if(muted)AW_ConsoleCharacterRed(x,y,c,ink);else AW_ConsoleCharacter(x,y,c);
        x+=cw();p++;
    }
}
static void button(int x,int y,int w,const char *s,int selected)
{
    int width=(int)strlen(s)*cw();
    AW_UIFill(x+1,y,w-2,13,selected?AW_UIColor(108,77,39):AW_UIColor(47,36,26));
    letters(x+(w-width)/2,y+2,s,w/cw(),0);
    if(selected)AW_UIFill(x+2,y+11,w-4,1,AW_UIColor(231,186,108));
}
static const char *accept_label(void){return ed->mode==GET_NAME?"Load":ed->mode==PUT_NAME?"Save As":"Discard";}
static const char *const file_buttons[]={"F2 Drive","F5 Refresh","F3 Up"};
static const char *const file_ids[]={"drive","refresh","parent"};
static const char *const file_keys[]={"F2","F5","F3"};
static int picking(void){return ed->mode==GET_NAME || ed->mode==PUT_NAME;}
/* Keep the warning above the file controls and outside the message row.
 * Show it before a drive is chosen, including volume labels. Keep it up
 * when a DF drive document is open, including a direct editor load. */
#define FLOPPY_WARNING "FLOPPY SUPPORT IS EXPERIMENTAL"
#define FLOPPY_CAUTION "Wait until done before ejecting"
#define ALERT_Y 13
#define ALERT_H 14
static int floppy_path(const char *name)
{
    /* DFn: in either case (Q_strncasecmp takes a char *, and name is const) */
    return (name[0]=='d'||name[0]=='D') && (name[1]=='f'||name[1]=='F') && name[2]>='0' && name[2]<='9' && name[3]==':';
}
static int show_floppy_warning(void){return picking() || floppy_path(ed->name);}
static int show_eject_hint(void){return picking() && !ed->help && floppy_path(ed->input);}
static void draw(void)
{
    char line[NAME_ROOM+2],num[16];int i,at=ed->start,end,y,w=cw(),cap=WIDTH/w,left;
    int dark=AW_UIColor(21,17,13),gold=AW_UIColor(237,194,124);
    AW_UIBox(AW_LISTBOX_X,10,AW_LISTBOX_W,180);
    if(show_floppy_warning()){
        int n=(int)strlen(FLOPPY_WARNING);
        AW_UIFill(LEFT,ALERT_Y,WIDTH,ALERT_H,AW_UIColor(128,24,18));
        AW_UIFill(LEFT,ALERT_Y,WIDTH,1,gold);
        AW_UIFill(LEFT,ALERT_Y+ALERT_H-1,WIDTH,1,gold);
        letters(LEFT+(WIDTH-n*w)/2,16,FLOPPY_WARNING,n,0);
    }else letters(LEFT+(WIDTH-21*w)/2,16,TITLE,21,0);
    if(picking()){
        for(i=0;i<3;i++)button(LEFT+86*i,BAR,86,file_buttons[i],0);
        AW_UIFill(LEFT,42,WIDTH,92,dark);
        snprintf(line,sizeof(line),"%s",ed->folder[0]?ed->folder:"Game / awdbg");
        left=(int)strlen(line)-cap;
        letters(LEFT,44,line+(left>0?left:0),cap,1);
        for(i=0;i<ed->count;i++){
            y=FIRST+i*rh();
            if(ed->selected==i)AW_UIFill(LEFT,y-1,WIDTH,rh(),AW_UIColor(90,68,39));
            letters(LEFT,y,ed->entry[i],cap,0);
        }
        if(ed->more || ed->skip){
            snprintf(line,sizeof(line),"Page %d%s  Shift-Up/Down",ed->skip/PAGE_ROWS+1,ed->more?" +":"");
            letters(LEFT,126,line,cap,1);
        }
    }else{
        for(i=1;i<ACTIONS;i++)button(LEFT+edges[i],BAR,edges[i+1]-edges[i],labels[i],ed->focus==i && ed->mode==EDIT);
        snprintf(line,sizeof(line),"%s%s",ed->dirty?"* ":"",ed->name[0]?ed->name:"Untitled");
        letters(LEFT,44,line,cap,0);
        AW_UIFill(LEFT,FIRST-1,WIDTH,105,dark);
        for(i=0;i<rows() && at<=ed->len;i++){
            y=FIRST+i*rh();end=end_line(at);
            if(ed->line==ed->top+i)AW_UIFill(LEFT,y-1,WIDTH,rh(),ed->err==ed->line?AW_UIColor(86,34,20):AW_UIColor(60,47,31));
            snprintf(num,sizeof(num),"%5d",ed->top+i);letters(LEFT,y,num,5,1);
            if(end-at>ed->left)letters(LEFT+6*w,y,ed->text+at+ed->left,cols(),0);
            if(ed->line==ed->top+i && !ed->focus && ed->mode==EDIT)
                AW_UIFill(LEFT+(5+ed->col-ed->left)*w,y,1,rh()-2,gold);
            at=end+1;
        }
    }
    if(ed->help){   /* the key list over the text and the prompt; the title, buttons and file name stay */
        AW_UIFill(LEFT,FIRST-1,WIDTH,128,dark);
        for(i=0;i<HELP_LINES;i++)letters(LEFT,FIRST+i*rh(),keys_help[i],cap,0);
        letters(LEFT,174,HELP_CLOSE,cap,1);
    }else if(ed->mode==EDIT){
        status_line(line,sizeof(line));
        letters(LEFT,STATUS,line,cap,1);
        if(hint_shown())letters(LEFT+WIDTH-hint_width(),STATUS,HINT,cap,0);
        letters(LEFT,174,ed->msg[0]?ed->msg:"Tab buttons   Ctrl-S save   Esc",cap,0);
    }else{
        AW_UIFill(LEFT,134,WIDTH,49,dark);
        if(ed->mode!=DISCARD){
            if(show_eject_hint())letters(LEFT,136,FLOPPY_CAUTION,cap,0);
            else letters(LEFT,136,strchr(ed->input,':')?"Volume path     F2 game drive":"Game   F2 DF0: or type VOLUME:",cap,1);
            left=ed->at>=cap?ed->at-cap+1:0;
            letters(LEFT,FIELD,ed->input+left,cap,0);
            if(!ed->field && ed->selected<0)AW_UIFill(LEFT+(ed->at-left)*w,FIELD,1,rh()-2,gold);
        }else letters(LEFT,FIELD,"Discard unsaved changes?",cap,0);
        button(LEFT,BUTTONS,130,accept_label(),ed->field==(ed->mode==DISCARD?0:1));
        button(LEFT+130,BUTTONS,130,"Cancel",ed->field==(ed->mode==DISCARD?1:2));
        if(ed->mode!=DISCARD)letters(LEFT,176,ed->msg,cap,0);
    }
}

unsigned long AW_ScriptEditorMark(void){return ed?ed->mark:0;}
static void state(char *out,int size)
{
    snprintf(out,size,"line=%d col=%d dirty=%d error=%d:%d mode=%s focus=%d top=%d left=%d help=%d",
             ed->line,ed->col,ed->dirty,ed->err,ed->errcol,modes[ed->mode],
             ed->mode==EDIT?ed->focus:ed->field,ed->top,ed->left,ed->help);
}
void AW_ScriptEditorScreen(const aw_screen_sink_t *s,int x,int y)
{
    int r[4]={AW_LISTBOX_X,10,AW_LISTBOX_W,180},i,at,end;char line[128];
    if(!ed || s->window(s->report,WIN,TITLE,1,r)<0)return;
    s->pointer(s->report,WIN,x,y,keydown[K_MOUSE1]!=0);
    r[0]=LEFT;r[1]=44;r[2]=WIDTH;r[3]=rh();
    s->text(s->report,WIN,"file",r,ed->name[0]?ed->name:"-");

    state(line,sizeof(line));r[1]=162;
    s->text(s->report,WIN,"state",r,line);
    r[1]=174;s->text(s->report,WIN,"message",r,ed->msg);
    if(ed->path[0]){r[1]=44;s->text(s->report,WIN,"path",r,ed->path);}
    if(show_floppy_warning()){
        int band[4]={LEFT,ALERT_Y,WIDTH,ALERT_H};
        s->text(s->report,WIN,"warning",band,FLOPPY_WARNING);
        if(show_eject_hint()){
            band[1]=136;band[3]=rh();
            s->text(s->report,WIN,"warning",band,FLOPPY_CAUTION);
        }
    }
    if(ed->help){   /* the key list covers the text and any prompt: its lines, no targets under it */
        for(i=0;i<HELP_LINES;i++){r[1]=FIRST+i*rh();s->text(s->report,WIN,"help",r,keys_help[i]);}
        r[1]=174;s->text(s->report,WIN,"help",r,HELP_CLOSE);
        return;
    }
    if(hint_shown()){
        r[0]=LEFT+WIDTH-hint_width();r[1]=STATUS;r[2]=hint_width();
        s->target(s->report,WIN,"button",WIN,"help",r,HINT,NULL,1,inside(x,y,r[0],STATUS,r[2],rh()),0,"Help");
        r[0]=LEFT;r[2]=WIDTH;
    }
    if(ed->mode!=EDIT){
        if(ed->mode!=DISCARD){
            r[1]=BAR;r[2]=86;r[3]=13;
            for(i=0;i<3;i++){
                r[0]=LEFT+86*i;
                s->target(s->report,WIN,"button",WIN,file_ids[i],r,file_buttons[i],NULL,1,
                          inside(x,y,r[0],BAR,86,13),0,file_keys[i]);
            }
            r[0]=LEFT;r[1]=44;r[2]=WIDTH;r[3]=rh();
            s->text(s->report,WIN,"folder",r,ed->folder[0]?ed->folder:"Game / awdbg");
            for(i=0;i<ed->count;i++){
                r[1]=FIRST+i*rh();
                snprintf(line,sizeof(line),"entry %d",ed->skip+i+1);
                s->target(s->report,WIN,"row",WIN,line,r,ed->entry[i],NULL,1,
                          inside(x,y,LEFT,r[1],WIDTH,rh()),ed->selected==i,"Enter");
            }
            r[1]=FIELD;
            s->target(s->report,WIN,"field",WIN,"filename",r,ed->input,NULL,1,inside(x,y,LEFT,FIELD,WIDTH,12),!ed->field && ed->selected<0,NULL);
        }
        r[1]=BUTTONS;r[2]=130;r[3]=13;
        for(i=0;i<2;i++){
            r[0]=LEFT+130*i;
            s->target(s->report,WIN,"button",WIN,i?"cancel":"accept",r,i?"Cancel":accept_label(),NULL,1,
                      inside(x,y,r[0],BUTTONS,130,13),ed->field==i+(ed->mode!=DISCARD),i?"Esc":"Enter");
        }
        return;
    }
    r[1]=BAR;r[3]=13;
    for(i=1;i<ACTIONS;i++){
        r[0]=LEFT+edges[i];r[2]=edges[i+1]-edges[i];
        s->target(s->report,WIN,"button",WIN,labels[i],r,labels[i],NULL,1,inside(x,y,r[0],BAR,r[2],13),ed->focus==i,NULL);
    }
    r[0]=LEFT;r[1]=FIRST;r[2]=WIDTH;r[3]=rows()*rh();
    s->target(s->report,WIN,"field",WIN,"text",r,"Script",NULL,1,inside(x,y,LEFT,FIRST,WIDTH,r[3]),!ed->focus,NULL);
    r[3]=rh();at=ed->start;
    for(i=0;i<rows() && at<=ed->len;i++){
        int n;
        end=end_line(at);n=end-at-ed->left;
        if(n>cols())n=cols();
        if(n>0)memcpy(line,ed->text+at+ed->left,n);
        line[n>0?n:0]=0;r[1]=FIRST+i*rh();
        s->text(s->report,WIN,"line",r,line);at=end+1;
    }
}
static void closed(void)
{
    aw_editor_freeze=0;
    free(ed);ed=NULL;
}
static void command(int argc,char **argv)
{
    keydest_t was=key_dest;char line[128];int loading=argc==3 && !Q_strcasecmp(argv[1],"load");
    con_asked_reply++;
    if(argc==2 && !Q_strcasecmp(argv[1],"status")){
        if(ed){state(line,sizeof(line));Con_Printf("editor file=%s %s %s\n",ed->name[0]?ed->name:"-",line,ed->msg);}
        else Con_Printf("editor closed\n");
    }else if(argc!=1 && !loading)Con_Printf("Usage: dbgscript editor [load NAME / status]\n");
    else if(ed)Con_Printf("Editor already open. Use Load.\n");
    else if(!(ed=AW_TryCalloc(1,sizeof(*ed))))Con_Printf("Editor: no room for draft.\n");
    else{
        ed->mark=1;reset_doc();
        if(key_dest==key_console)key_dest=key_game;
        if(AW_WorldUIOpenPanel(draw,key,closed) ||
           (!sv.active && AW_WorldUIOpenTitlePanel(draw,key,closed,was==key_menu?key_menu:key_console))){
            aw_worldui_panel_text=1;aw_editor_freeze=1;
            if(loading && !load_doc(argv[2]))Con_Printf("Editor: %s\n",ed->msg);
        }else{key_dest=was;closed();Con_Printf("Editor cannot open during another window or restricted play.\n");}
    }
    con_asked_reply--;
}
void AW_ScriptEditorInit(void){aw_script_editor=command;}
