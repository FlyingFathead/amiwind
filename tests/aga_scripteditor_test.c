/* SPDX-License-Identifier: GPL-2.0-or-later
 * Reuse the executor fixture's simulated engine, with the real common.c
 * tokenizer, editor, file loader, step parser and screen targets. */
#include <dirent.h>
typedef DIR folder_t;   /* the executor fixture names its remote folder DIR */
#define main exec_fixture_main
#define Q_atoi fixture_atoi
#define com_gamedir fixture_gamedir
#define Q_strncasecmp fixture_strncasecmp
#include "aga_exec_test.c"
#undef Q_strncasecmp
#undef com_gamedir
#undef main
#undef Q_atoi
#include "../src/aw_scripteditor.h"
#ifdef AW_EDITOR_FAULT_TESTS
#include <errno.h>
static int disk_fault;
static int swap_on_publish;
/* EDITOR-DISK-SWAP-WRONG-DISK-77: another disk put in the drive at one step of a save. The first disk's folder is
 * swap_dir (DF0:sN), the second's waits as swap_other and the first one is put aside as swap_away. The editor's
 * binding holds the first disk's folder (aw_editdisk.h, as the Amiga's lock), so another disk is two folders renamed
 * and its calls stay with the first one. swap_clone puts in a copy the Amiga takes for the first disk (its name and
 * creation date): the lock then reaches the copy, so here the held folder's files change, the first disk's put aside
 * in swap_away and the copy's put in, and each of the copy's files claims the identity of the first disk's file of
 * that name (its device and inode here, its header block there); only the bytes tell them apart. */
static const char *swap_at;   /* "write", "old" (moving the script to aw-edit.old), "new" (publishing), "drop" */
static char swap_dir[16],swap_other[16],swap_away[16];
static int swap_clone,spoof;
static void move_files(const char *from,const char *to)
{
    folder_t *d=opendir(from);struct dirent *e;char *names[16],a[64],b[64];int n=0,i;
    assert(d);
    while((e=readdir(d))!=NULL)if(e->d_name[0]!='.'){assert(n<16);names[n++]=strdup(e->d_name);}
    closedir(d);
    for(i=0;i<n;i++){
        snprintf(a,sizeof(a),"%s/%s",from,names[i]);snprintf(b,sizeof(b),"%s/%s",to,names[i]);
        assert(!rename(a,b));free(names[i]);
    }
}
static void swap_disks(void)
{
    swap_at=NULL;
    if(swap_clone){
        assert(!mkdir(swap_away,0777));
        move_files(swap_dir,swap_away);move_files(swap_other,swap_dir);
    }else{
        assert(!rename(swap_dir,swap_away));
        assert(!rename(swap_other,swap_dir));
    }
    spoof=swap_clone;
}
static void put_back(void)
{
    if(spoof){
        spoof=0;
        move_files(swap_dir,swap_other);move_files(swap_away,swap_dir);
        assert(!rmdir(swap_away));
        return;
    }
    assert(!rename(swap_dir,swap_other));
    assert(!rename(swap_away,swap_dir));
}
/* DIR (a descriptor) is the folder named swap_dir now */
static int held_is_swap_dir(int dir)
{
    struct stat a,b;
    return dir>=0 && !fstat(dir,&a) && !stat(swap_dir,&b) && a.st_dev==b.st_dev && a.st_ino==b.st_ino;
}
static int swap_step(const char *step,const char *path,const char *leaf)
{
    char want[48];
    if(!swap_at || strcmp(swap_at,step))return 0;
    snprintf(want,sizeof(want),"%s/%s",swap_dir,leaf);
    return !strcmp(path,want);
}
/* the same for a call through the held folder: LEAF in it */
static int swap_step_at(const char *step,int dir,const char *path,const char *leaf)
{
    return swap_at && !strcmp(swap_at,step) && !strcmp(path,leaf) && held_is_swap_dir(dir);
}
ssize_t __real_write(int,const void *,size_t);
ssize_t __wrap_write(int fd,const void *buf,size_t len)
{
    ssize_t r;
    if(disk_fault==ENOSPC){errno=disk_fault;return -1;}
    r=__real_write(fd,buf,len);
    if(swap_at && !strcmp(swap_at,"write"))swap_disks();   /* the draft written, the disk changed before it is checked */
    return r;
}
int __real_lstat(const char *,struct stat *);
int __wrap_lstat(const char *path,struct stat *st)
{
    if(disk_fault==ENOMEDIUM || disk_fault==EROFS){errno=disk_fault;return -1;}
    return __real_lstat(path,st);
}
int __real_stat(const char *,struct stat *);
/* the copy's files claim the identity of the first disk's file of the same name, where it has one */
int __wrap_stat(const char *path,struct stat *st)
{
    size_t n=strlen(swap_dir);
    char real[64];
    if(spoof && !strncmp(path,swap_dir,n) && path[n]=='/'){
        snprintf(real,sizeof(real),"%s%s",swap_away,path+n);
        if(!__real_stat(real,st))return 0;
    }
    return __real_stat(path,st);
}
int __real_fstatat(int,const char *,struct stat *,int);
int __wrap_fstatat(int dir,const char *path,struct stat *st,int flags)
{
    char real[64];
    if(disk_fault==ENOMEDIUM || disk_fault==EROFS){errno=disk_fault;return -1;}
    if(spoof && !strchr(path,'/') && held_is_swap_dir(dir)){
        snprintf(real,sizeof(real),"%s/%s",swap_away,path);
        if(!__real_stat(real,st))return 0;
    }
    return __real_fstatat(dir,path,st,flags);
}
int __real_link(const char *,const char *);
int __wrap_link(const char *from,const char *to)
{
    /* Replace the directory binding as publication fails, before rollback. */
    if(swap_on_publish && !strcmp(from,"DF0:roll/aw-edit.new") && !strcmp(to,"DF0:roll/route.awdbg")){
        swap_on_publish=0;
        assert(!rename("DF0:roll","roll-original"));
        assert(!rename("roll-other","DF0:roll"));
        errno=EIO;
        return -1;
    }
    /* the disk changed as the script is moved to aw-edit.old, or as the draft is published: the move fails */
    if(swap_step("old",from,"route.awdbg") || swap_step("new",from,"aw-edit.new")){swap_disks();errno=EIO;return -1;}
    if(disk_fault==EIO && strstr(from,"aw-edit.new")){errno=disk_fault;return -1;}
    return __real_link(from,to);
}
int __real_linkat(int,const char *,int,const char *,int);
int __wrap_linkat(int fromdir,const char *from,int todir,const char *to,int flags)
{
    /* the same through the held folder: the rollback case's publish, the two moves, the publish fault */
    if(swap_on_publish && !strcmp(from,"aw-edit.new") && !strcmp(to,"route.awdbg")){
        swap_on_publish=0;
        assert(!rename("DF0:roll","roll-original"));
        assert(!rename("roll-other","DF0:roll"));
        errno=EIO;
        return -1;
    }
    if(swap_step_at("old",fromdir,from,"route.awdbg") || swap_step_at("new",fromdir,from,"aw-edit.new")){
        swap_disks();errno=EIO;return -1;
    }
    if(disk_fault==EIO && strstr(from,"aw-edit.new")){errno=disk_fault;return -1;}
    return __real_linkat(fromdir,from,todir,to,flags);
}
int __real_unlink(const char *);
int __wrap_unlink(const char *path)
{
    /* the draft published (its old name let go), the disk changed before aw-edit.old is removed */
    int r=__real_unlink(path);
    if(swap_step("drop",path,"aw-edit.new"))swap_disks();
    return r;
}
/* at the drop step, instead of a disk change: the published script changed on the same disk (publish_case) */
static void (*at_drop)(void);
int __real_unlinkat(int,const char *,int);
int __wrap_unlinkat(int dir,const char *path,int flags)
{
    int at=swap_step_at("drop",dir,path,"aw-edit.new"),r=__real_unlinkat(dir,path,flags);
    if(at && at_drop){swap_at=NULL;at_drop();}
    else if(at)swap_disks();
    return r;
}
static int by_name(const void *a,const void *b){return strcmp(*(char *const *)a,*(char *const *)b);}
/* a whole folder (a disk in this fixture): every file in name order with its bytes, "name=bytes;" */
static void folder_text(const char *dir,char *out,size_t size)
{
    folder_t *d=opendir(dir);struct dirent *e;char *names[16],path[96];int n=0,i,c;size_t k=0;FILE *f;
    assert(d);
    while((e=readdir(d))!=NULL)if(e->d_name[0]!='.'){assert(n<16);names[n++]=strdup(e->d_name);}
    closedir(d);qsort(names,n,sizeof(*names),by_name);
    out[0]=0;
    for(i=0;i<n;i++){
        k+=(size_t)snprintf(out+k,size-k,"%s=",names[i]);assert(k<size);
        snprintf(path,sizeof(path),"%s/%s",dir,names[i]);f=fopen(path,"rb");assert(f);
        while((c=fgetc(f))!=EOF){assert(k+2<size);out[k++]=(char)c;}
        out[k++]=';';out[k]=0;fclose(f);free(names[i]);
    }
}
static void folder_is(const char *dir,const char *want)
{
    char now[1024];
    folder_text(dir,now,sizeof(now));
    if(strcmp(now,want)){fprintf(stderr,"%s holds %s, expected %s\n",dir,now,want);assert(!"folder contents");}
}
#endif
extern char com_gamedir[MAX_OSPATH];
int aw_worldui_panel_text,aw_editor_freeze,keyshift[256],key_repeats[256];
extern qboolean keydown[256];
#define NAME_ROOM_TEST 64
static int (*press)(int,int,int);
static void (*paint)(void),(*done)(void);
static aw_screen_t snapshot;
static int floppy_band;
int AW_UIColor(int r,int g,int b){return r+g+b;}
void AW_UIFill(int x,int y,int w,int h,int colour)
{
    if(x==30 && y==13 && w==260 && h==14 && colour==AW_UIColor(128,24,18))floppy_band=1;
    (void)colour;assert(x>=24 && y>=10 && x+w<=296 && y+h<=190);
}
int AW_WorldUIOpenPanel(void (*d)(void),int (*k)(int,int,int),void (*c)(void))
{
    if(!sv.active)return 0;
    paint=d;press=k;done=c;key_dest=key_menu;return 1;
}
int AW_WorldUIOpenTitlePanel(void (*d)(void),int (*k)(int,int,int),void (*c)(void),int back)
{
    (void)back;paint=d;press=k;done=c;key_dest=key_menu;return 1;
}
static void shot_editor(void)
{
    aw_screen_sink_t sink;
    assert(press && aw_worldui_panel_text && aw_editor_freeze && AW_ScriptEditorMark());
    floppy_band=0;paint();AW_ScreenReset(&snapshot);AW_ScreenSink(&sink,&snapshot);
    AW_ScriptEditorScreen(&sink,0,0);
    assert(snapshot.windows==1 && !strcmp(snapshot.window[0].title,"AmiWind Script Editor"));
}
static void hit(int k,int x,int y)
{
    assert(press);
    if(!press(k,x,y)){aw_worldui_panel_text=0;done();press=NULL;key_dest=key_game;}
}
static void tap(int k){hit(k,0,0);}
static void type_editor(const char *s){while(*s){tap(*s=='\n'?K_ENTER:*s);s++;}}
static void click_editor(const char *id)
{
    int i,*r;
    shot_editor();
    for(i=0;i<snapshot.targets;i++)if(!strcmp(snapshot.target[i].id,id)){
        r=snapshot.target[i].rect;hit(K_MOUSE1,r[0]+r[2]/2,r[1]+r[3]/2);return;
    }
    assert(!"missing editor target");
}
static void expect_selected(const char *id,const char *label)
{
    int i;
    shot_editor();
    for(i=0;i<snapshot.targets;i++)if(!strcmp(snapshot.target[i].id,id)){
        assert(snapshot.target[i].sel && !strcmp(snapshot.target[i].label,label));
        return;
    }
    assert(!"missing selected editor target");
}
static void expect_editor(const char *s)
{
    int i;
    shot_editor();
    for(i=0;i<snapshot.texts;i++)if(strstr(snapshot.text[i].text,s))return;
    fprintf(stderr,"expected %s, got %s %s %s\n",s,snapshot.text[0].text,snapshot.text[1].text,snapshot.text[2].text);
    assert(!"screen state");
}
static void expect_floppy_warning(int visible,int hint)
{
    int i,banner=0,eject=0;
    shot_editor();
    for(i=0;i<snapshot.texts;i++){
        if(strcmp(snapshot.text[i].kind,"warning"))continue;
        if(!strcmp(snapshot.text[i].text,"FLOPPY SUPPORT IS EXPERIMENTAL"))banner++;
        if(!strcmp(snapshot.text[i].text,"Wait until done before ejecting"))eject++;
    }
    assert(floppy_band==visible && banner==visible && eject==hint);
}
static void bytes_are(const char *path,const char *s)
{
    FILE *f=fopen(path,"rb");assert(f);
    while(*s)assert(fgetc(f)==(unsigned char)*s++);
    assert(fgetc(f)==EOF);fclose(f);
}
static void put_editor(const char *path,const char *s)
{
    FILE *f=fopen(path,"wb");assert(f);fputs(s,f);assert(!fclose(f));
}
/* one key as Key_Event gives it to the window: down, its press counted from 1 and a repeat from 2, and up, which the
 * window never sees (Key_Event clears keydown and the count) */
static void key_press(int k,int count){keydown[k]=1;key_repeats[k]=count;tap(k);}
static void key_release(int k){keydown[k]=0;key_repeats[k]=0;}
/* a key with one or two qualifiers held, as the keyboard gives them: each qualifier's own press reaches the window
 * first and keeps keydown set until it is let go */
static void with(int a,int b,int k)
{
    key_press(a,1);if(b)key_press(b,1);
    tap(k);
    key_release(a);if(b)key_release(b);
}
#ifdef AW_EDITOR_FAULT_TESTS
/* EDITOR-DISK-SWAP-WRONG-DISK-77: a save of DF0:sN/route.awdbg with another disk put in at STEP. VARIANT 0: another
 * disk; 1: a copy that claims the first disk's identity (the same name and date, and its files' identities), with
 * other bytes; 2: the same name and another date, holding byte copies of the first disk's left files; 3: as 1, its
 * aw-edit.new holding "echo", the first part of the draft. Every time: the second disk stays exactly as it was (the
 * whole folder), the first keeps the save's files, the player is told which disk to put back (or, on a copy that
 * claims the first one's identity, which file to recover), the save is refused while the other disk is in, and once
 * the first disk is back the next save finishes the work there. */
static void swap_case(int n,const char *step,int variant)
{
    static const char *const other="aw-edit.new=echo other draft;aw-edit.old=echo other backup;"
                                   "route.awdbg=echo other route;";
    static const char *const other3="aw-edit.new=echo;aw-edit.old=echo other backup;route.awdbg=echo other route;";
    char path[48],cmd[64],second[1024],first_left[160];
    int dropped=!strcmp(step,"drop"),moved=!strcmp(step,"new"),clone=variant==1 || variant==3;
    snprintf(swap_dir,sizeof(swap_dir),"DF0:s%d",n);
    snprintf(swap_other,sizeof(swap_other),"s%d-other",n);
    snprintf(swap_away,sizeof(swap_away),"s%d-away",n);
    assert(!mkdir(swap_dir,0777) && !mkdir(swap_other,0777));
    snprintf(path,sizeof(path),"%s/route.awdbg",swap_dir);put_editor(path,"echo original");
    if(moved)strcpy(first_left,"aw-edit.new=echo original changed;aw-edit.old=echo original;");
    else if(dropped)strcpy(first_left,"aw-edit.old=echo original;route.awdbg=echo original changed;");
    else strcpy(first_left,"aw-edit.new=echo original changed;route.awdbg=echo original;");
    if(variant==2){
        snprintf(path,sizeof(path),"%s/aw-edit.old",swap_other);if(moved || dropped)put_editor(path,"echo original");
        snprintf(path,sizeof(path),"%s/aw-edit.new",swap_other);if(!dropped)put_editor(path,"echo original changed");
        snprintf(path,sizeof(path),"%s/route.awdbg",swap_other);
        if(!moved)put_editor(path,dropped?"echo original changed":"echo original");
    }else{
        snprintf(path,sizeof(path),"%s/aw-edit.new",swap_other);put_editor(path,variant==3?"echo":"echo other draft");
        snprintf(path,sizeof(path),"%s/aw-edit.old",swap_other);put_editor(path,"echo other backup");
        snprintf(path,sizeof(path),"%s/route.awdbg",swap_other);put_editor(path,"echo other route");
    }
    folder_text(swap_other,second,sizeof(second));
    assert(!strcmp(second,variant==2?first_left:variant==3?other3:other));
    snprintf(cmd,sizeof(cmd),"editor load %s/route",swap_dir);AW_ScriptCommand(cmd);
    expect_editor("echo original");tap(K_END);type_editor(" changed");
    swap_at=step;swap_clone=clone;
    click_editor("editor:save");
    assert(!swap_at);
    /* both disks first: nothing of the second one touched, the first one's files kept */
    folder_is(swap_dir,second);
    folder_is(swap_away,first_left);
    /* the draft published and the disk changed: the save is done on the first disk, its aw-edit.old waits there */
    if(dropped && !clone){expect_editor("dirty=0");expect_editor("kept on DF0");}
    else{
        expect_editor("dirty=1");expect_editor("echo original changed");
        /* a copy claiming the first disk's identity: in the drive, its file not the save's (after the publish its
         * script is not the draft: never a clean save, the text stays unsaved) */
        expect_editor(!clone?"put back DF0":moved || dropped?"Recover aw-edit.old on DF0":"Recover aw-edit.new on DF0");
    }
    /* the other disk still in: the save is refused and touches nothing */
    if(dropped)type_editor(" again");
    click_editor("editor:save");expect_editor("dirty=1");
    expect_editor(clone?"aw-edit.old":"Put back DF0 first");
    folder_is(swap_dir,second);
    folder_is(swap_away,first_left);
    /* the first disk back: the save finishes the kept work there, then saves */
    put_back();
    click_editor("editor:save");expect_editor("Saved and validated");expect_editor("dirty=0");
    snprintf(cmd,sizeof(cmd),"route.awdbg=%s;",dropped?"echo original changed again":"echo original changed");
    folder_is(swap_dir,cmd);
    folder_is(swap_other,second);
    click_editor("editor:close");
}
/* EDITOR-DISK-SWAP-WRONG-DISK-77: the disk changed just after the publish (the new script published on the first
 * disk, its aw-edit.old kept there), and before that disk is back its published script is removed (HOW "gone"),
 * rewritten in place with other bytes ("changed"), or its aw-edit.old replaced by another file with the same bytes
 * ("replaced"). Loading the script there keeps aw-edit.old, which may be the only copy of the original, and says it
 * needs recovering; a save of it is refused and touches nothing; once the player has moved aw-edit.old, loading finds
 * nothing left to do. The second disk stays as it was throughout. */
static void recover_case(int n,const char *how)
{
    static const char *const other="aw-edit.new=echo other draft;aw-edit.old=echo other backup;"
                                   "route.awdbg=echo other route;";
    char path[48],aside[48],cmd[64],second[1024],want[160];struct stat was,now;
    int gone=!strcmp(how,"gone"),changed=!strcmp(how,"changed");
    snprintf(swap_dir,sizeof(swap_dir),"DF0:s%d",n);
    snprintf(swap_other,sizeof(swap_other),"s%d-other",n);
    snprintf(swap_away,sizeof(swap_away),"s%d-away",n);
    assert(!mkdir(swap_dir,0777) && !mkdir(swap_other,0777));
    snprintf(path,sizeof(path),"%s/route.awdbg",swap_dir);put_editor(path,"echo original");
    snprintf(path,sizeof(path),"%s/aw-edit.new",swap_other);put_editor(path,"echo other draft");
    snprintf(path,sizeof(path),"%s/aw-edit.old",swap_other);put_editor(path,"echo other backup");
    snprintf(path,sizeof(path),"%s/route.awdbg",swap_other);put_editor(path,"echo other route");
    folder_text(swap_other,second,sizeof(second));assert(!strcmp(second,other));
    snprintf(cmd,sizeof(cmd),"editor load %s/route",swap_dir);AW_ScriptCommand(cmd);
    expect_editor("echo original");tap(K_END);type_editor(" changed");
    swap_at="drop";swap_clone=0;
    click_editor("editor:save");
    assert(!swap_at);expect_editor("dirty=0");expect_editor("kept on DF0");
    folder_is(swap_away,"aw-edit.old=echo original;route.awdbg=echo original changed;");
    click_editor("editor:close");
    /* the first disk's script changes while the second disk is in */
    snprintf(path,sizeof(path),"%s/route.awdbg",swap_away);
    if(gone){assert(!unlink(path));strcpy(want,"aw-edit.old=echo original;");}
    else if(changed){
        assert(!stat(path,&was));put_editor(path,"echo edited elsewhere");
        assert(!stat(path,&now) && now.st_ino==was.st_ino);   /* the same file, rewritten in place */
        strcpy(want,"aw-edit.old=echo original;route.awdbg=echo edited elsewhere;");
    }else{
        snprintf(aside,sizeof(aside),"%s/copy.tmp",swap_away);put_editor(aside,"echo original");
        snprintf(path,sizeof(path),"%s/aw-edit.old",swap_away);assert(!rename(aside,path));
        strcpy(want,"aw-edit.old=echo original;route.awdbg=echo original changed;");
    }
    snprintf(path,sizeof(path),"%s/aw-edit.old",swap_away);assert(!stat(path,&was));
    put_back();
    /* the first disk back: loading the script keeps aw-edit.old and says so */
    AW_ScriptCommand(cmd);
    folder_is(swap_dir,want);
    snprintf(path,sizeof(path),"%s/aw-edit.old",swap_dir);assert(!stat(path,&now) && now.st_ino==was.st_ino);
    expect_editor("Recover aw-edit.old on DF0");
    if(!gone){
        tap(K_END);type_editor(" again");
        click_editor("editor:save");
        folder_is(swap_dir,want);
        expect_editor("dirty=1");expect_editor("Recover aw-edit.old on DF0");
    }
    folder_is(swap_other,second);
    click_editor("editor:close");
    if(!gone)click_editor("editor:accept");
    /* the player recovers it by hand: then nothing is left to do */
    snprintf(aside,sizeof(aside),"%s/%s",swap_dir,gone?"route.awdbg":"route-old.txt");assert(!rename(path,aside));
    AW_ScriptCommand(cmd);expect_editor("Loaded from named volume");expect_editor("dirty=0");
    click_editor("editor:close");
    folder_is(swap_other,second);
}
/* EDITOR-DISK-SWAP-WRONG-DISK-77 (review 20261228T090544Z): the published script changes at the drop step, just after
 * the draft's old name aw-edit.new is let go and before aw-edit.old is removed. With the disk in the drive, HOW:
 * "gone" (removed), "replaced" (another file with other bytes put under its name), "rewritten" (the same file, other
 * bytes of the same length), "longer" (the same file, the draft and more after it), "shorter" (the same file, cut
 * inside the draft); or "clone", a disk put in that claims the first one's identity (its name and date, and each file
 * the identity of the first disk's file of that name), its aw-edit.old holding the original's very bytes and its
 * script other bytes. Every time: aw-edit.old stays on the first disk (it may be the only original left), the other
 * disk keeps every file, the text stays unsaved and the message line says to recover aw-edit.old; both disks' whole
 * folders are checked at once and again after a second save, which is refused and touches nothing. Then the first
 * disk back (clone) finishes the save there, or (the others) the player moves aw-edit.old aside by hand and saves
 * the text under a new name; the other disk still as it was. */
static char publish_leaf[48];
static void publish_gone(void){assert(!unlink(publish_leaf));}
static void publish_replaced(void)
{
    char aside[48];
    snprintf(aside,sizeof(aside),"%s/copy.tmp",swap_dir);put_editor(aside,"echo another script");
    assert(!rename(aside,publish_leaf));
}
static void publish_rewritten(void)
{
    struct stat was,now;
    assert(!stat(publish_leaf,&was));put_editor(publish_leaf,"echo ORIGINAL CHANGED");
    assert(!stat(publish_leaf,&now) && now.st_ino==was.st_ino && now.st_size==was.st_size);
}
static void publish_longer(void)
{
    FILE *f=fopen(publish_leaf,"ab");assert(f);fputs(" more",f);assert(!fclose(f));
}
static void publish_shorter(void){assert(!truncate(publish_leaf,13));}
static void publish_case(int n,const char *how)
{
    static const char *const other="aw-edit.old=echo original;route.awdbg=echo other route;";
    char path[48],cmd[64],second[1024],left[96],want[256];
    const char *first;
    int clone=!strcmp(how,"clone");
    snprintf(swap_dir,sizeof(swap_dir),"DF0:s%d",n);
    snprintf(swap_other,sizeof(swap_other),"s%d-other",n);
    snprintf(swap_away,sizeof(swap_away),"s%d-away",n);
    assert(!mkdir(swap_dir,0777) && !mkdir(swap_other,0777));
    snprintf(publish_leaf,sizeof(publish_leaf),"%s/route.awdbg",swap_dir);put_editor(publish_leaf,"echo original");
    snprintf(path,sizeof(path),"%s/aw-edit.old",swap_other);put_editor(path,"echo original");
    snprintf(path,sizeof(path),"%s/route.awdbg",swap_other);put_editor(path,"echo other route");
    folder_text(swap_other,second,sizeof(second));assert(!strcmp(second,other));
    if(!strcmp(how,"gone")){at_drop=publish_gone;left[0]=0;}
    else if(!strcmp(how,"replaced")){at_drop=publish_replaced;strcpy(left,"route.awdbg=echo another script;");}
    else if(!strcmp(how,"rewritten")){at_drop=publish_rewritten;strcpy(left,"route.awdbg=echo ORIGINAL CHANGED;");}
    else if(!strcmp(how,"longer")){at_drop=publish_longer;strcpy(left,"route.awdbg=echo original changed more;");}
    else if(!strcmp(how,"shorter")){at_drop=publish_shorter;strcpy(left,"route.awdbg=echo original;");}
    else{assert(clone);at_drop=NULL;strcpy(left,"route.awdbg=echo original changed;");}
    snprintf(want,sizeof(want),"aw-edit.old=echo original;%s",left);
    first=clone?swap_away:swap_dir;   /* where the first disk's files are while the copy is in */
    snprintf(cmd,sizeof(cmd),"editor load %s/route",swap_dir);AW_ScriptCommand(cmd);
    expect_editor("echo original");expect_editor("dirty=0");tap(K_END);type_editor(" changed");
    swap_at="drop";swap_clone=clone;
    click_editor("editor:save");
    assert(!swap_at);at_drop=NULL;
    /* at once: aw-edit.old kept on the first disk, the other disk whole, the text unsaved, recovery said */
    folder_is(first,want);
    folder_is(clone?swap_dir:swap_other,other);
    expect_editor("dirty=1");expect_editor("echo original changed");expect_editor("Recover aw-edit.old on DF0");
    /* a typed and removed character leaves the text unsaved: Close still asks before discarding it, although the
     * text now equals the bytes the failed publication copied in memory */
    tap(K_END);tap('x');expect_editor("echo original changedx");
    expect_editor("line=1 col=23 dirty=1");
    tap(K_BACKSPACE);expect_editor("line=1 col=22 dirty=1");
    click_editor("editor:close");expect_editor("mode=discard");
    click_editor("editor:cancel");expect_editor("mode=edit");
    expect_editor("line=1 col=22 dirty=1");expect_editor("echo original changed");
    folder_is(first,want);folder_is(clone?swap_dir:swap_other,other);
    /* a second save: refused, nothing touched on either disk */
    type_editor(" again");click_editor("editor:save");
    expect_editor("dirty=1");expect_editor("original changed again");expect_editor("Recover aw-edit.old on DF0");
    folder_is(first,want);
    folder_is(clone?swap_dir:swap_other,other);
    if(clone){
        put_back();
        click_editor("editor:save");expect_editor("Saved and validated");expect_editor("dirty=0");
        folder_is(swap_dir,"route.awdbg=echo original changed again;");
    }else{
        snprintf(path,sizeof(path),"%s/aw-edit.old",swap_dir);snprintf(cmd,sizeof(cmd),"%s/route-old.txt",swap_dir);
        assert(!rename(path,cmd));
        snprintf(cmd,sizeof(cmd),"%s/kept",swap_dir);
        click_editor("editor:save as");type_editor(cmd);tap(K_ENTER);
        expect_editor("Saved and validated");expect_editor("dirty=0");
        snprintf(want,sizeof(want),"kept.awdbg=echo original changed again;route-old.txt=echo original;%s",left);
        folder_is(swap_dir,want);
    }
    folder_is(swap_other,other);
    click_editor("editor:close");
}
/* one swap case, or (AW_SWAP_ONLY set) only the one named, to see each one's result on its own; each one that runs
 * is named on stdout (its "passed" line follows only when every check of it held) */
static int swap_wanted(const char *name)
{
    const char *only=getenv("AW_SWAP_ONLY");
    if(only && strcmp(only,name))return 0;
    printf("swap case %s\n",name);fflush(stdout);
    return 1;
}
static void swap_passed(const char *name){printf("swap case %s passed\n",name);fflush(stdout);}
#endif
/* An Amiga keyboard has no Home, End or Page keys: the moves on Shift and Ctrl in the text and the name field,
 * the PC keys where a keyboard sends them, and the key list on Help (K_PAUSE) or F1. */
static void amiga_keys(void)
{
    static char want[400];int i;
    for(i=0;i<30;i++)strcat(want,"echo line\n");
    strcat(want,"echo last");
    AW_ScriptCommand("editor");expect_editor("line=1 col=1 dirty=0");
    type_editor(want);expect_editor("line=31 col=10 ");
    with(K_SHIFT,0,K_LEFTARROW);expect_editor("line=31 col=1 ");
    with(K_SHIFT,0,K_RIGHTARROW);expect_editor("line=31 col=10 ");
    with(K_CTRL,0,K_UPARROW);expect_editor("line=1 col=1 ");
    with(K_SHIFT,0,K_DOWNARROW);expect_editor("line=11 col=1 ");
    with(K_SHIFT,0,K_DOWNARROW);expect_editor("line=21 col=1 ");
    with(K_SHIFT,0,K_UPARROW);expect_editor("line=11 col=1 ");
    with(K_CTRL,0,K_DOWNARROW);expect_editor("line=31 col=10 ");
    with(K_CTRL,0,'a');expect_editor("line=31 col=1 ");
    with(K_CTRL,0,'e');expect_editor("line=31 col=10 ");
    with(K_CTRL,K_SHIFT,K_UPARROW);expect_editor("line=1 col=1 ");
    tap(K_END);expect_editor("line=1 col=10 ");tap(K_PGDN);expect_editor("line=11 col=10 ");
    tap(K_HOME);expect_editor("line=11 col=1 ");tap(K_PGUP);expect_editor("line=1 col=1 ");
    with(K_CTRL,0,K_END);expect_editor("line=31 col=10 ");with(K_CTRL,0,K_HOME);expect_editor("line=1 col=1 ");
    tap(K_DOWNARROW);expect_editor("line=2 col=1 ");tap(K_RIGHTARROW);expect_editor("line=2 col=2 ");
    with(K_CTRL,0,K_LEFTARROW);expect_editor("line=2 col=2 ");
    /* on the button row Ctrl's moves do nothing and Shift-Left still steps the buttons */
    tap(K_TAB);with(K_CTRL,0,K_DOWNARROW);expect_editor("focus=1 ");
    with(K_SHIFT,0,K_LEFTARROW);expect_editor("focus=5 ");tap(K_DOWNARROW);expect_editor("focus=0 ");
    /* the name field: Shift-Left/Right and Ctrl-A/Ctrl-E reach its ends, Ctrl-Up/Down too */
    click_editor("editor:save as");type_editor("named");
    with(K_SHIFT,0,K_LEFTARROW);type_editor("re");
    with(K_SHIFT,0,K_RIGHTARROW);type_editor("x");
    with(K_CTRL,0,'a');type_editor("p");
    with(K_CTRL,0,'e');tap(K_BACKSPACE);
    with(K_CTRL,0,K_UPARROW);type_editor("k");with(K_CTRL,0,K_DOWNARROW);type_editor("s");
    expect_selected("editor:filename","kprenameds");
    tap(K_ENTER);expect_editor("Saved and validated");expect_editor("dirty=0");
    bytes_are("game/awdbg/kprenameds.awdbg",want);
    /* the key list: Help or F1 opens it over the text, any key closes it and does nothing else */
    expect_editor("help=0");tap(K_PAUSE);expect_editor("help=1");expect_editor("Shift-Left/Right  line start/end");
    expect_editor("Ctrl-Up/Down      file start/end");expect_editor("Any key closes");
    shot_editor();
    for(i=0;i<snapshot.targets;i++)assert(strcmp(snapshot.target[i].id,"editor:text"));
    tap('x');expect_editor("help=0");expect_editor("dirty=0");
    tap(K_F1);expect_editor("help=1");tap(K_ESCAPE);expect_editor("help=0");assert(press);
    /* a held Help neither closes the list nor opens it again; a Backspace held after closing it deletes nothing */
    tap(K_PAUSE);key_repeats[K_PAUSE]=2;tap(K_PAUSE);expect_editor("help=1");key_repeats[K_PAUSE]=1;
    tap(K_PAUSE);expect_editor("help=0");key_repeats[K_PAUSE]=2;tap(K_PAUSE);expect_editor("help=0");
    key_repeats[K_PAUSE]=0;
    with(K_CTRL,0,K_DOWNARROW);tap(K_F1);key_repeats[K_BACKSPACE]=1;tap(K_BACKSPACE);
    key_repeats[K_BACKSPACE]=2;tap(K_BACKSPACE);tap(K_BACKSPACE);key_repeats[K_BACKSPACE]=0;
    expect_editor("help=0");expect_editor("dirty=0");
    /* Key_Event passes the repeats of Help and Backspace on, and a qualifier pressed while one is held reaches the
     * window too: every key down when the list closed stays inert until its own release or a fresh press */
    tap(K_F1);expect_editor("help=1");
    key_press(K_BACKSPACE,1);expect_editor("help=0");
    key_press(K_SHIFT,1);key_press(K_BACKSPACE,2);key_release(K_SHIFT);key_press(K_BACKSPACE,3);
    key_press(K_CTRL,1);key_press(K_BACKSPACE,4);key_release(K_CTRL);key_release(K_BACKSPACE);
    expect_editor("line=31 col=10 dirty=0");expect_editor("help=0");expect_editor("echo last");
    key_press(K_BACKSPACE,1);key_release(K_BACKSPACE);expect_editor("line=31 col=9 dirty=1");   /* a fresh press */
    type_editor("t");
    tap(K_F1);key_press(K_PAUSE,1);expect_editor("help=0");
    key_press(K_SHIFT,1);key_press(K_PAUSE,2);key_release(K_SHIFT);key_press(K_PAUSE,3);key_release(K_PAUSE);
    expect_editor("help=0");key_press(K_PAUSE,1);key_release(K_PAUSE);expect_editor("help=1");
    /* a Backspace held from before the list opened stays inert when another key closes it */
    tap(K_ESCAPE);key_press(K_BACKSPACE,1);tap(K_F1);key_press(K_BACKSPACE,2);
    tap(K_ENTER);key_press(K_BACKSPACE,3);key_release(K_BACKSPACE);
    expect_editor("help=0");expect_editor("line=31 col=9 dirty=1");type_editor("t");
    with(K_CTRL,0,'s');expect_editor("Saved and validated");bytes_are("game/awdbg/kprenameds.awdbg",want);
    /* the same over the name field of Save As and Load */
    click_editor("editor:save as");type_editor("held");tap(K_F1);
    key_press(K_BACKSPACE,1);key_press(K_SHIFT,1);key_press(K_BACKSPACE,2);key_release(K_SHIFT);
    key_press(K_BACKSPACE,3);key_release(K_BACKSPACE);
    expect_editor("help=0");expect_editor("mode=saveas");expect_selected("editor:filename","held");
    key_press(K_BACKSPACE,1);key_release(K_BACKSPACE);expect_selected("editor:filename","hel");tap(K_ESCAPE);
    click_editor("editor:load");type_editor("kprenameds");tap(K_PAUSE);expect_editor("help=1");
    key_press(K_PAUSE,1);key_press(K_SHIFT,1);key_press(K_PAUSE,2);key_release(K_SHIFT);key_release(K_PAUSE);
    expect_editor("help=0");expect_editor("mode=load");
    tap(K_F1);key_press(K_BACKSPACE,1);key_press(K_CTRL,1);key_press(K_BACKSPACE,2);key_release(K_CTRL);
    key_release(K_BACKSPACE);expect_editor("help=0");expect_selected("editor:filename","kprenameds");
    tap(K_ENTER);expect_editor("Loaded");expect_editor("dirty=0");
    /* a qualifier alone keeps it, a click closes it; the hint at the bottom right opens it */
    tap(K_F1);tap(K_SHIFT);tap(K_CTRL);expect_editor("help=1");hit(K_MOUSE1,100,100);expect_editor("help=0");
    click_editor("editor:help");expect_editor("help=1");tap(K_ENTER);expect_editor("help=0");
    /* over a prompt the list closes and the prompt stays as it was (F2 closing it does not switch the drive) */
    click_editor("editor:load");tap(K_F1);expect_editor("mode=load");expect_editor("help=1");
    tap(K_F2);expect_editor("help=0");type_editor("kprenameds");tap(K_ENTER);expect_editor("Loaded");
    with(K_CTRL,0,K_DOWNARROW);expect_editor("echo last");expect_editor("line=31 col=10 ");
    tap(K_ESCAPE);assert(!press);
}
/* the browser of Load and Save As: the row N is the highlighted one; its file name */
static const char *row_is(int n)
{
    static char label[NAME_ROOM_TEST];char id[32];const char *got="no row";int i;
    sprintf(id,"editor:entry %d",n);shot_editor();
    for(i=0;i<snapshot.targets;i++){
        if(!snapshot.target[i].sel || strncmp(snapshot.target[i].id,"editor:entry ",13))continue;
        got=snapshot.target[i].id;
        if(!strcmp(got,id)){snprintf(label,sizeof(label),"%s",snapshot.target[i].label);return label;}
    }
    fprintf(stderr,"expected %s highlighted, got %s\n",id,got);
    assert(!"highlighted row");return NULL;
}
/* Shift, Ctrl and Alt pressed and let go alone keep the highlighted row N */
static void qualifiers_alone(int n)
{
    static const int qualifier[]={K_SHIFT,K_CTRL,K_ALT};char keep[NAME_ROOM_TEST];int i;
    snprintf(keep,sizeof(keep),"%s",row_is(n));
    for(i=0;i<3;i++){key_press(qualifier[i],1);key_release(qualifier[i]);assert(!strcmp(row_is(n),keep));}
}
/* the script DF0:sel/NAME holds "echo sel D", D the digit in its name */
static void sel_script(char *path,char *text,const char *name)
{
    sprintf(path,"DF0:sel/%s",name);sprintf(text,"echo sel %c",name[1]);
}
/* A qualifier pressed alone in Load or Save As keeps the highlighted row, so Enter takes the row and not the name
 * typed before it; Page Up/Down (Shift-Up/Down) stop at the first page's first row and the last page's last row. Ten
 * scripts of different contents: seven rows on the first page, three on the second. */
static void browser_keys(void)
{
    char path[64],text[32],typed[NAME_ROOM_TEST],row[NAME_ROOM_TEST],field[96];int i;
    assert(!mkdir("DF0:sel",0777));
    for(i=0;i<10;i++){sprintf(text,"s%d.awdbg",i);sel_script(path,field,text);put_editor(path,field);}
    AW_ScriptCommand("editor");expect_editor("line=1 col=1 dirty=0");
    /* Load: a valid name typed (the third row's file), then a row of the second page highlighted */
    click_editor("editor:load");type_editor("DF0:sel/");
    tap(K_DOWNARROW);tap(K_DOWNARROW);tap(K_DOWNARROW);snprintf(typed,sizeof(typed),"%s",row_is(3));
    tap(K_UPARROW);tap(K_UPARROW);tap(K_UPARROW);expect_selected("editor:filename","DF0:sel/");
    type_editor(typed);sprintf(field,"DF0:sel/%s",typed);expect_selected("editor:filename",field);
    tap(K_DOWNARROW);assert(strcmp(row_is(1),typed));qualifiers_alone(1);
    with(K_SHIFT,0,K_DOWNARROW);row_is(8);with(K_SHIFT,0,K_DOWNARROW);snprintf(row,sizeof(row),"%s",row_is(10));
    qualifiers_alone(10);
    tap(K_ENTER);expect_editor("mode=edit");expect_editor("dirty=0");
    sel_script(path,text,row);expect_editor(path);expect_editor(text);bytes_are(path,text);
    sel_script(path,text,typed);bytes_are(path,text);
    /* Save As: a new name typed, then a row highlighted; Enter puts the row's name in the field and saves nothing */
    click_editor("editor:save as");type_editor("DF0:sel/fresh");
    tap(K_DOWNARROW);snprintf(typed,sizeof(typed),"%s",row_is(1));qualifiers_alone(1);
    tap(K_ENTER);expect_editor("mode=saveas");expect_editor("Use a new file name");
    assert(access("DF0:sel/fresh.awdbg",F_OK));
    sel_script(path,text,typed);expect_selected("editor:filename",path);bytes_are(path,text);
    /* the page ends, with the plain arrows between them */
    with(K_SHIFT,0,K_DOWNARROW);row_is(8);with(K_SHIFT,0,K_DOWNARROW);row_is(10);
    tap(K_PGDN);row_is(10);tap(K_DOWNARROW);row_is(10);tap(K_UPARROW);row_is(9);
    with(K_SHIFT,0,K_UPARROW);row_is(7);with(K_SHIFT,0,K_UPARROW);row_is(1);
    tap(K_PGUP);row_is(1);tap(K_UPARROW);expect_selected("editor:filename",path);
    tap(K_PGUP);expect_selected("editor:filename",path);
    tap(K_PGDN);row_is(8);   /* from the name field into the list: the next page's first row */
    tap(K_ESCAPE);expect_editor("mode=edit");tap(K_ESCAPE);assert(!press);
    for(i=0;i<10;i++){sprintf(text,"s%d.awdbg",i);sel_script(path,field,text);bytes_are(path,field);}
}
/* SCRIPT-EDITOR-SAVEAS-OVERFLOW-OVERWRITES-77: the open file's own path fills the Save As field (127 bytes: DF0:
 * under three folders of 30 characters), one more key is refused as too long and the field keeps that path. Enter
 * and the accept button then save nothing: the file on disk and the changed draft stay. A corrected new name saves;
 * in Load a refused key blocks Enter the same way until the name is edited. */
static void long_name_keys(void)
{
    char folder[NAME_ROOM_TEST*2],path[NAME_ROOM_TEST*2],fresh[NAME_ROOM_TEST*2],cmd[NAME_ROOM_TEST*3];int i;
    strcpy(folder,"DF0:");
    for(i=0;i<3;i++){
        size_t n=strlen(folder);
        memset(folder+n,'a'+i,30);folder[n+30]=0;assert(!mkdir(folder,0777));strcat(folder,"/");
    }
    sprintf(path,"%sabcdefghijklmnopqrstuvwx.awdbg",folder);assert(strlen(path)==127);
    sprintf(fresh,"%sabcdefghijklmnopqrstuvwy.awdbg",folder);
    put_editor(path,"echo keep");
    sprintf(cmd,"editor load %s",path);AW_ScriptCommand(cmd);expect_editor("echo keep");expect_editor("dirty=0");
    with(K_CTRL,0,K_DOWNARROW);type_editor(" now");expect_editor("dirty=1");
    /* Save As, the same file's row chosen to fill the field, one more key refused */
    click_editor("editor:save as");type_editor(folder);tap(K_DOWNARROW);row_is(1);
    tap(K_ENTER);expect_editor("Use a new file name");expect_selected("editor:filename",path);
    tap('x');expect_editor("Name too long");expect_selected("editor:filename",path);
    tap(K_ENTER);expect_editor("mode=saveas");expect_editor("Name too long");bytes_are(path,"echo keep");
    click_editor("editor:accept");expect_editor("mode=saveas");expect_editor("dirty=1");bytes_are(path,"echo keep");
    assert(access(fresh,F_OK));
    /* corrected: "x.awdbg" off and "y" on, a new name of its own: saved, the original kept */
    click_editor("editor:filename");for(i=0;i<7;i++)tap(K_BACKSPACE);type_editor("y");
    tap(K_ENTER);expect_editor("Saved and validated");expect_editor("mode=edit");expect_editor("dirty=0");
    bytes_are(fresh,"echo keep now");bytes_are(path,"echo keep");
    /* Load: the whole path typed, one more key refused, Enter loads nothing until the name is edited */
    click_editor("editor:load");type_editor(path);tap('x');expect_editor("Name too long");
    tap(K_ENTER);expect_editor("mode=load");expect_editor("Name too long");
    tap(K_BACKSPACE);type_editor("g");tap(K_ENTER);expect_editor("mode=edit");expect_editor("echo keep");
    expect_editor("dirty=0");expect_editor(path);
    tap(K_ESCAPE);assert(!press);
}
int main(void)
{
    int i;
    for(i=0;i<256;i++)keyshift[i]=i;
    strcpy(com_gamedir,"game");mkdir("game",0777);mkdir("game/awdbg",0777);
    AW_RemoteInit();AW_ExecInit();AW_ScriptInit();AW_ScriptEditorInit();
    key_dest=key_console;sv.active=1;sv.paused=1;
    AW_ScriptCommand("editor");expect_editor("line=1 col=1 dirty=0");
    type_editor("echo first\nsleep nope");
    tap(K_TAB);tap(K_RIGHTARROW);tap(K_RIGHTARROW);tap(K_ENTER);
    expect_editor("mode=saveas");type_editor("route");tap(K_ENTER);
    expect_editor("line=2 col=1 dirty=1 error=2:1");
    assert(access("game/awdbg/route.awdbg",F_OK));
    tap(K_END);for(i=0;i<4;i++)tap(K_BACKSPACE);
    type_editor("1");click_editor("editor:save");type_editor("route");click_editor("editor:accept");
    expect_editor("dirty=0");bytes_are("game/awdbg/route.awdbg","echo first\nsleep 1");
    tap(K_END);type_editor("0");click_editor("editor:save");
    bytes_are("game/awdbg/route.awdbg","echo first\nsleep 10");
    expect_floppy_warning(0,0);
    click_editor("editor:save as");expect_floppy_warning(1,0);type_editor("route");
    tap(K_F2);expect_floppy_warning(1,1);
    tap(K_F1);expect_floppy_warning(1,0);tap(K_F1);expect_floppy_warning(1,1);
    tap(K_ENTER);expect_floppy_warning(1,0);
    bytes_are("DF0:route.awdbg","echo first\nsleep 10");
    click_editor("editor:new");expect_editor("line=1 col=1 dirty=0");
    expect_floppy_warning(0,0);
    click_editor("editor:load");type_editor("df0:route");expect_floppy_warning(1,1);
    tap(K_ENTER);expect_editor("echo first");expect_floppy_warning(1,0);
    tap(K_END);type_editor("!");tap(K_ESCAPE);expect_editor("mode=discard");
    tap(K_ENTER);expect_editor("dirty=1");tap(K_F10);click_editor("editor:cancel");
    put_editor("DF0:route.awdbg","another disk");click_editor("editor:save");
    expect_editor("Changed or locked");bytes_are("DF0:route.awdbg","another disk");
    click_editor("editor:close");click_editor("editor:accept");
    assert(!aw_editor_freeze && sv.paused && !AW_ScriptEditorMark());
    AW_ScriptCommand("editor load route");expect_editor("sleep 10");
    tap(K_HOME);tap(K_DEL);click_editor("editor:load");click_editor("editor:accept");
    type_editor("DH0:bad");tap(K_ENTER);expect_editor("Cannot open file");tap(K_ESCAPE);expect_editor("cho first");
    click_editor("editor:new");tap(K_LEFTARROW);tap(K_ENTER);
    type_editor("dbg goto");for(i=0;i<19;i++)type_editor(" 1");
    click_editor("editor:save as");type_editor("limit");tap(K_ENTER);
    expect_editor("over 20 debug words");assert(access("game/awdbg/limit.awdbg",F_OK));
    click_editor("editor:new");click_editor("editor:accept");
    for(i=0;i<75;i++)type_editor("echo ok\n");
    type_editor("if");click_editor("editor:save");type_editor("long");tap(K_ENTER);
    expect_editor("error=76:1");tap(K_DEL);tap(K_DEL);type_editor("echo done");
    click_editor("editor:save");type_editor("long");tap(K_ENTER);expect_editor("Saved and validated");
    click_editor("editor:save as");tap(K_F2);type_editor("long");tap(K_ENTER);
    expect_editor("DF0:long.awdbg");expect_editor("Saved and validated");
    tap(K_ESCAPE);assert(!press && sv.paused);
    /* An interrupted save never replaces the input or a leftover backup. */
    put_editor("game/awdbg/old.awdbg","echo keep\r\n");
    AW_ScriptCommand("editor load old");tap(K_END);type_editor(" me");
    put_editor("game/awdbg/aw-edit.old","recover");
    click_editor("editor:save");expect_editor("aw-edit.old");
    bytes_are("game/awdbg/old.awdbg","echo keep\r\n");bytes_are("game/awdbg/aw-edit.old","recover");
    assert(!remove("game/awdbg/aw-edit.old"));
    put_editor("game/awdbg/aw-edit.new","interrupted");
    click_editor("editor:save");expect_editor("aw-edit.new");
    bytes_are("game/awdbg/aw-edit.new","interrupted");assert(!remove("game/awdbg/aw-edit.new"));
    click_editor("editor:save");bytes_are("game/awdbg/old.awdbg","echo keep me\n");
    click_editor("editor:save as");type_editor("DF0:route");tap(K_ENTER);
    expect_editor("Exists");bytes_are("DF0:route.awdbg","another disk");tap(K_ESCAPE);
    click_editor("editor:load");type_editor("DF0:../oops");tap(K_ENTER);expect_editor("Use NAME");tap(K_ESCAPE);
    click_editor("editor:new");for(i=0;i<256;i++)tap('a');
    click_editor("editor:save");type_editor("over");tap(K_ENTER);expect_editor("error=1:256");
    click_editor("editor:new");click_editor("editor:accept");
    type_editor("call absent");click_editor("editor:save");type_editor("macro");tap(K_ENTER);
    expect_editor("no macro");assert(access("game/awdbg/macro.awdbg",F_OK));
    click_editor("editor:new");click_editor("editor:accept");
    type_editor("echo test\nif health < 30");click_editor("editor:save");type_editor("block");tap(K_ENTER);
    expect_editor("error=2:1");assert(access("game/awdbg/block.awdbg",F_OK));
    tap(K_ESCAPE);click_editor("editor:accept");
    /* The editor can open any mounted filesystem without allowing device
     * paths in executable script names. Same stem, independent destinations. */
    {
        static const char *const paths[]={"DF1:trip","DH0:awdbg/trip","Work Disk:trip","RAM:trip",
                                         "AWCTL:trip","DF0:folder/trip","DH2:trip"};
        char path[160],cmd[192],content[32];
        mkdir("DF0:folder",0777);mkdir("DH0:awdbg",0777);
        AW_ScriptCommand("editor");
        for(i=0;i<7;i++){
            sprintf(content,"echo disk%d",i);
            sprintf(path,"%s.awdbg",paths[i]);
            type_editor(content);
            click_editor("editor:save as");type_editor(paths[i]);tap(K_ENTER);
            expect_editor("Saved and validated");bytes_are(path,content);
            tap(K_END);tap('x');strcat(content,"x");click_editor("editor:save");
            bytes_are(path,content);assert(!AW_ScriptNameOk(path));
            tap(K_ESCAPE);
            sprintf(cmd,"editor load \"%s\"",path);AW_ScriptCommand(cmd);
            expect_editor(content);expect_floppy_warning(i==0 || i==5,0);
            click_editor("editor:new");
        }
        bytes_are("DF1:trip.awdbg","echo disk0x");bytes_are("DH0:awdbg/trip.awdbg","echo disk1x");
        /* An Amiga keyboard can page through a folder without PC page keys. */
        assert(!mkdir("DF0:pages",0777));
        for(i=0;i<8;i++){
            sprintf(path,"DF0:pages/t%d.awdbg",i);
            put_editor(path,"echo page");
        }
        click_editor("editor:load");type_editor("DF0:pages/");
        with(K_SHIFT,0,K_DOWNARROW);shot_editor();
        for(i=0;i<snapshot.targets;i++)if(!strcmp(snapshot.target[i].id,"editor:entry 8"))break;
        assert(i<snapshot.targets && snapshot.target[i].sel);
        with(K_SHIFT,0,K_UPARROW);shot_editor();
        for(i=0;i<snapshot.targets;i++)if(!strcmp(snapshot.target[i].id,"editor:entry 7"))break;
        assert(i<snapshot.targets && snapshot.target[i].sel);
        tap(K_ESCAPE);
        put_editor("DF0:aw-edit.new","occupied root");
        AW_ScriptCommand("editor status");
        click_editor("editor:load");type_editor("DF0:folder/");click_editor("editor:refresh");
        /* Cursor keys with Ctrl edit the field even when the folder has a row.
         * Opening Help over that row must not accept it or lose the selection. */
        type_editor("tr");with(K_CTRL,0,K_DOWNARROW);
        expect_selected("editor:filename","DF0:folder/tr");
        with(K_CTRL,0,K_UPARROW);tap('x');tap(K_BACKSPACE);
        with(K_CTRL,0,K_DOWNARROW);type_editor("ip");
        expect_selected("editor:filename","DF0:folder/trip");
        tap(K_DOWNARROW);expect_selected("editor:entry 1","trip.awdbg");
        tap(K_F1);expect_editor("help=1");assert(!snapshot.targets);
        tap(K_ENTER);expect_editor("mode=load");expect_editor("DF0:folder/");
        expect_selected("editor:entry 1","trip.awdbg");
        tap(K_PAUSE);expect_editor("help=1");assert(!snapshot.targets);
        hit(K_MOUSE1,60,58);expect_editor("mode=load");
        expect_selected("editor:entry 1","trip.awdbg");
        tap(K_ENTER);expect_editor("echo disk5x");
        click_editor("editor:load");type_editor("DF0:folder/");click_editor("editor:refresh");
        click_editor("editor:entry 1");expect_editor("echo disk5x");
        tap(K_END);tap('!');click_editor("editor:save");bytes_are("DF0:folder/trip.awdbg","echo disk5x!");
        bytes_are("DF0:aw-edit.new","occupied root");assert(!remove("DF0:aw-edit.new"));
        click_editor("editor:load");type_editor("DH0:awdbg/");tap(K_DOWNARROW);tap(K_ENTER);
        expect_editor("echo disk1x");
        click_editor("editor:load");type_editor("DF0:folder/");click_editor("editor:parent");
        expect_editor("DF0:");tap(K_ESCAPE);
        click_editor("editor:load");type_editor("DF1:");put_editor("DF1:swap.awdbg","echo swapped");
        tap(K_F5);type_editor("swap");tap(K_ENTER);expect_editor("echo swapped");
        click_editor("editor:save as");type_editor("DF1:1234567890123456789012345");tap(K_ENTER);
        expect_editor("Name over 30");tap(K_BACKSPACE);tap(K_ENTER);expect_editor("Saved and validated");
        bytes_are("DF1:123456789012345678901234.awdbg","echo swapped");
        click_editor("editor:load");type_editor("DF1:folder//bad");tap(K_ENTER);expect_editor("Use NAME");
        tap(K_ESCAPE);click_editor("editor:close");
#ifdef AW_EDITOR_FAULT_TESTS
        {
            static const int faults[]={ENOMEDIUM,EROFS,ENOSPC,EIO};
            static const char *const errors[]={"No disk","write-protected","Disk full","Save failed"};
            AW_ScriptCommand("editor load DF1:trip");tap(K_END);tap('!');
            for(i=0;i<4;i++){
                disk_fault=faults[i];click_editor("editor:save");disk_fault=0;
                expect_editor(errors[i]);expect_editor("dirty=1");expect_editor("echo disk0x!");
                bytes_are("DF1:trip.awdbg","echo disk0x");
                assert(access("DF1:aw-edit.new",F_OK) && access("DF1:aw-edit.old",F_OK));
            }
            click_editor("editor:save");expect_editor("dirty=0");bytes_are("DF1:trip.awdbg","echo disk0x!");
            tap(K_ESCAPE);
        }
        /* DBGSCRIPT-EDITOR-IN-GAME-77: a failed publish must never restore a
         * different disk's backup or remove its draft. The preceding EIO
         * case covers rollback on unchanged media. */
        assert(!mkdir("DF0:roll",0777));
        assert(!mkdir("roll-other",0777));
        put_editor("DF0:roll/route.awdbg","echo original");
        put_editor("roll-other/aw-edit.old","echo other backup");
        put_editor("roll-other/aw-edit.new","echo other draft");
        AW_ScriptCommand("editor load DF0:roll/route");
        expect_editor("echo original");tap(K_END);type_editor(" changed");
        swap_on_publish=1;
        click_editor("editor:save");
        assert(!swap_on_publish);
        expect_editor("dirty=1");expect_editor("echo original changed");
        bytes_are("DF0:roll/aw-edit.old","echo other backup");
        bytes_are("DF0:roll/aw-edit.new","echo other draft");
        errno=0;assert(access("DF0:roll/route.awdbg",F_OK)==-1 && errno==ENOENT);
        if(!access("roll-original/route.awdbg",F_OK))bytes_are("roll-original/route.awdbg","echo original");
        else bytes_are("roll-original/aw-edit.old","echo original");
        click_editor("editor:close");click_editor("editor:accept");
        /* EDITOR-DISK-SWAP-WRONG-DISK-77: the whole second disk as it was, the first one keeping the save's files;
         * the first disk back, loading the script there finishes the kept save (the draft was discarded) */
        folder_is("DF0:roll","aw-edit.new=echo other draft;aw-edit.old=echo other backup;");
        folder_is("roll-original","aw-edit.new=echo original changed;aw-edit.old=echo original;");
        assert(!rename("DF0:roll","roll-other") && !rename("roll-original","DF0:roll"));
        AW_ScriptCommand("editor load DF0:roll/route");expect_editor("echo original");expect_editor("dirty=0");
        folder_is("DF0:roll","route.awdbg=echo original;");
        folder_is("roll-other","aw-edit.new=echo other draft;aw-edit.old=echo other backup;");
        click_editor("editor:close");
        {
            static const char *const steps[]={"write","old","new","drop"},*const hows[]={"gone","changed","replaced"};
            static const char *const published[]={"gone","replaced","rewritten","longer","shorter","clone"};
            int s,variant,n=0;char name[24];
            for(s=0;s<4;s++)for(variant=0;variant<4;variant++){
                snprintf(name,sizeof(name),"%s-%d",steps[s],variant);
                if(swap_wanted(name)){swap_case(n+1,steps[s],variant);swap_passed(name);}
                n++;
            }
            for(s=0;s<3;s++){
                snprintf(name,sizeof(name),"recover-%s",hows[s]);
                if(swap_wanted(name)){recover_case(n+1,hows[s]);swap_passed(name);}
                n++;
            }
            for(s=0;s<6;s++){
                snprintf(name,sizeof(name),"publish-%s",published[s]);
                if(swap_wanted(name)){publish_case(n+1,published[s]);swap_passed(name);}
                n++;
            }
        }
#endif
        /* Game first for editing, remote first for running. */
        mkdir("aw-exec",0777);mkdir("aw-exec/awdbg",0777);
        Cvar_Set("aw_remote","1");Cvar_Set("aw_remote_dir",DIR);
        put_editor("aw-exec/awdbg/route.awdbg","echo remote");
        AW_ScriptCommand("editor load route");expect_editor("echo first");expect_editor("Run uses remote");
        assert(AW_ScriptFindFile("route.awdbg",path,sizeof(path)) && !strcmp(path,"aw-exec/awdbg/route.awdbg"));
        tap(K_ESCAPE);Cvar_Set("aw_remote","0");
    }
    sv.active=0;sv.paused=0;
    AW_ScriptCommand("editor load DF0:route.awdbg");expect_editor("another disk");
    click_editor("editor:close");assert(!aw_editor_freeze && !sv.paused);
    amiga_keys();assert(!aw_editor_freeze && !sv.paused);
    browser_keys();assert(!aw_editor_freeze && !sv.paused);
    long_name_keys();assert(!aw_editor_freeze && !sv.paused);
    assert(!AW_ScriptRunning() && !AW_ExecActive() && !cmd_text.cursize);
    puts("editor: modal, keys, Amiga moves, key list, screen targets, file and DF0, validation, no execution");
    return 0;
}
