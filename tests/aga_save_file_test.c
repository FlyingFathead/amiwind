/* SPDX-License-Identifier: GPL-2.0-or-later
 * DBG-SAVE-LOAD-CONSOLE-75: a save in a named file (dbg savegame file NAME, dbg loadgame file NAME): the name check
 * (letters, digits, - and _, 1 to 24, never a path), the file in the game folder's saves/files, and the round trip
 * through aw_save.c's own encoder and decoder (AW_SaveWriteFile, AW_SaveFileInfo, AW_SaveReadFile, AW_SaveSpawn): the
 * place, a global and the gold come back; a missing file, a damaged file and a write inside a script step are refused
 * with the current game kept. The stand-ins are tests/aga_chim_save_test.c's legacy disk. No original game data. */
#include <assert.h>
#include <stdarg.h>
#include "aw_save.c"
static int equipment_stores;
void AW_CombatEquipmentStore(void){equipment_stores++;}
#include "aw_region.h"
#include "aw_world.h"
#ifndef VectorSet
#define VectorSet(v,x,y,z) ((v)[0]=(x),(v)[1]=(y),(v)[2]=(z))
#endif
server_t sv;server_static_t svs;client_state_t cl;
double realtime;char com_gamedir[MAX_OSPATH];int pr_edict_size;
char *pr_strings;vec3_t vec3_origin;keydest_t key_dest;
static char strings[64]="\0progs/v_nord.mdl\0aw_npc";
static eval_t field_values[5];
static const char *field_names[]={"aw_hand_goal","aw_hand_state","aw_torch","aw_hand_started","aw_attack_latched"};
static edict_t player;static client_t client;
edict_t *EDICT_NUM(int n){assert(n==1);return &player;}
aw_story_t aw_story;
eval_t *GetEdictFieldValue(edict_t *p,char *name){int i;assert(p==&player);for(i=0;i<5;i++)if(!strcmp(name,field_names[i]))return &field_values[i];return NULL;}
char *ED_NewString(char *s){int i;for(i=0;i<60;i++)if(!strcmp(pr_strings+i,s))return pr_strings+i;assert(0);return NULL;}
void ED_Free(edict_t *e){e->free=true;}
static char said[4096];
void Con_Printf(char *fmt,...)
{
    va_list a;int n=(int)strlen(said);
    va_start(a,fmt);if(n<(int)sizeof(said)-1)vsnprintf(said+n,sizeof(said)-n,fmt,a);va_end(a);
    va_start(a,fmt);vprintf(fmt,a);va_end(a);
}
int AW_BarrierLoad(void){return 1;}void AW_OpeningSpawn(void){}
int AW_NPCFloor(edict_t *p){return 1;}
void SV_LinkEdict(edict_t *p,qboolean b){}int AW_ReaderActive(void){return 0;}
int AW_IntroPromptActive(void){return 0;}
#ifndef AW_HORS_TEST
int AW_SectionSelect(const char *name,const float *p){return 0;}
int AW_SectionContains(const char *name,const float *p){return 0;}
#endif
void IN_AWClearButtons(void){}
float anglemod(float a){return a;}
static char command[64];
void Cbuf_InsertText(char *text){strncpy(command,text,sizeof(command)-1);}
static int stepping;
static int script_step(void){return stepping;}

/* The legacy disk of tests/aga_chim_save_test.c: every town map exists. */
#ifdef AW_HORS_TEST
static const char *hors_path,*hors_id1;
#endif
int COM_FOpenFile(char *name,FILE **f){
#ifdef AW_HORS_TEST
    {
        char path[1024];int size;
        snprintf(path,sizeof(path),"%s/%s",hors_id1,name);
        *f=fopen(!strcmp(name,"hors-super.aws")?hors_path:path,"rb");if(!*f)return -1;
        fseek(*f,0,SEEK_END);size=(int)ftell(*f);rewind(*f);return size;
    }
#endif
    const char *table="AWBR1 4 96 540 50 50 30 90 -500 12 20 66\n"
        "bm000 -512 -512 1024 1024 -512 -512 2048 2048\n"
        "bm001 1024 0 2048 1024 0 0 2048 2048\n"
        "bm002 0 1024 1024 2048 0 0 2048 2048\n"
        "bm003 1024 1024 2048 2048 0 0 2048 2048\n";
    int i;
    *f=NULL;
    if(!strcmp(name,"world/regions-sl.awr") || !strcmp(name,"world/regions-mh.awr"))return -1;
    if(!strcmp(name,"world/regions.awr")){
        static const float slots[2][7]={{0,0,0,-2000,-2000,2000,2000},{10000,0,0,-2000,-2000,2000,2000}};
        static const float region[11]={20000,0,0,-1000,-1000,1000,1000,-1900,-1900,1900,1900};
        unsigned char b[4];int k;
        *f=tmpfile();assert(*f);
        fwrite("AWR2",1,4,*f);b[0]=1;b[1]=b[2]=b[3]=0;fwrite(b,1,4,*f);
        for(i=0;i<2;i++)fwrite(slots[i],4,7,*f);
        fwrite("vf0000\0\0",1,8,*f);fwrite(region,4,11,*f);
        k=(int)ftell(*f);assert(k==64+52);rewind(*f);return k;
    }
    if(!strcmp(name,"balmora-regions.txt") || !strcmp(name,"seyda-regions.txt") || !strcmp(name,"vivec_arena-regions.txt")){
        const char *prefix=name[0]=='s'?"sn":name[0]=='v'?"va":"bm";
        *f=tmpfile();assert(*f);
        for(i=0;table[i];i++)fputc(table[i]=='b' && table[i+1]=='m'?prefix[0]:table[i]=='m' && i && table[i-1]=='b'?prefix[1]:table[i],*f);
        rewind(*f);return (int)strlen(table);
    }
    if(!strncmp(name,"maps/",5)){*f=tmpfile();assert(*f);for(i=0;i<200;i++)fputc(0,*f);rewind(*f);return 200;}
    return -1;
}

static void setup(void)
{
    aw_race_count=aw_class_count=aw_birth_count=1;aw_part_count=2;
    strcpy(aw_races[0].id,"test_race");strcpy(aw_classes[0].id,"test_class");
    strcpy(aw_births[0].id,"test_sign");strcpy(aw_parts[0].id,"test_head");
    strcpy(aw_parts[1].id,"test_hair");aw_parts[1].kind=1;
    memset(&world,0,sizeof(world));world.profile=2;
    aw_story.stage=AW_STAGE_RELEASED;aw_story.ship_disabled=1;aw_story.captain=-1;strcpy(aw_story.name,"Synthetic");
    memset(&aw_character,0,sizeof(aw_character));aw_character.level=1;aw_character.hair=1;aw_character.valid=1;
    aw_character.current[0]=aw_character.maximum[0]=50;
    AW_StateReset();
    assert(AW_StateSet(&aw_state,AW_GLOBAL,"chargenstate",-1));
    assert(AW_StateSet(&aw_state,AW_GLOBAL,"savefiletest",7));
    assert(AW_ItemAdd(&aw_state,"gold_001",87));
    pr_strings=strings;sv.active=1;sv.num_edicts=1;sv.time=10;sv.model_precache[1]="progs/v_nord.mdl";
    svs.maxclients=1;svs.clients=&client;client.edict=&player;
    memset(&player,0,sizeof(player));player.v.health=50;player.v.movetype=MOVETYPE_WALK;
    memset(field_values,0,sizeof(field_values));
    content_ready=1;memset(content_id,7,32);loading=0;key_dest=key_game;
    strcpy(sv.name,"balmora");strcpy(sv.modelname,"maps/bm000.bsp");
}
static int ends_with(const char *text,const char *end)
{
    size_t a=strlen(text),b=strlen(end);
    return a>=b && !strcmp(text+a-b,end);
}
static long file_size(const char *path)
{
    FILE *f=fopen(path,"rb");long n;
    if(!f)return -1;
    fseek(f,0,SEEK_END);n=ftell(f);fclose(f);return n;
}

/* SAVEGAME-ANY-DRIVE-77: a save on a drive the player names (aw_savedisk.h, aw_savemenu.c's path field), from the
 * regular menu, no debug console, even without a local profile. In this fixture a drive name is part of a file name in
 * the work folder ("DF0:Hors.aws"), and a disk change is two folders renamed under the drive's name. */
#include <unistd.h>
const char *AW_UIGameText(const char *k,const char *fallback,char *out,int size)
{
    snprintf(out,size,"%s",fallback);return out;
}
int shift_down,keyshift[256];   /* keys.c's: no Shift held */
/* the save list's rows: no clock and no date names in this fixture (aw_clock.c, aw_questbook.c, aw_wait.c) */
int AW_ClockReady(void){return 0;}
int AW_ClockDays(void){return 0;}
int AW_DateText(int form,int32_t days,int hour,int minute,char *out,int capacity){if(capacity>0)out[0]=0;return 0;}
void AW_DateNamesEnsure(void){}
static int full_disk,change_disk;
/* EDITOR-DISK-SWAP-WRONG-DISK-77: a copy the Amiga takes for disk A (the same name and creation date) put in DF5:
 * during the write, so the binding's lock reaches the copy: here the held folder's aw-save.new is put aside and the
 * copy's own aw-save.new, the first half of these very bytes, takes its place; then the write fails. */
static int copy_disk_write;
static unsigned char *copy5_bytes;
static int copy5_n;
ssize_t __real_write(int fd,const void *data,size_t size);
ssize_t __wrap_write(int fd,const void *data,size_t size)
{
    if(copy_disk_write){
        FILE *f;
        copy_disk_write=0;
        copy5_n=(int)(size/2);
        assert(copy5_n>0 && (copy5_bytes=malloc(copy5_n))!=NULL);
        memcpy(copy5_bytes,data,copy5_n);
        assert(!rename("DF5:slot/aw-save.new","copy-a5.new"));
        f=fopen("DF5:slot/aw-save.new","wb");
        assert(f && fwrite(copy5_bytes,1,copy5_n,f)==(size_t)copy5_n && !fclose(f));
        errno=ENOSPC;
        return -1;
    }
    /* The old handle still refers to disk A. Subsequent DF2: lookups
     * resolve to disk B, including its unrelated recovery file. */
    if(change_disk){
        change_disk=0;
        assert(!rename("DF2:slot","disk-a"));
        assert(!rename("disk-b","DF2:slot"));
        errno=ENOSPC;
        return -1;
    }
    if(full_disk){errno=ENOSPC;return -1;}
    return __real_write(fd,data,size);
}
static void menu_type(const char *s){while(*s)assert(AW_SaveMenuKey(*s++));}
/* Keep the original profile's manual slot and the removable copy byte for byte. */
static byte *disk_snapshot(const char *filename,int *n)
{
    FILE *f=fopen(filename,"rb");byte *buf;
    assert(f);buf=read_whole(f,n);assert(!fclose(f) && buf);return buf;
}
static void disk_unchanged(const char *filename,byte *before,int n)
{
    int size;byte *after=disk_snapshot(filename,&size);
    assert(size==n && !memcmp(before,after,n));free(after);free(before);
}
/* Change the volume after readback succeeds and before publication. */
static int swap_after_check;
static byte *verified_copy;
static int verified_size;
int __real_fclose(FILE *stream);
static int readback_swap(FILE *stream);
int __wrap_fclose(FILE *stream)
{
    struct stat opened, scratch;
    if(readback_swap(stream))return 0;
    if(swap_after_check && feof(stream) && !ferror(stream) &&
       !fstat(fileno(stream),&opened) && !stat("DF3:slot/aw-save.new",&scratch) &&
       opened.st_dev==scratch.st_dev && opened.st_ino==scratch.st_ino){
        swap_after_check=0;
        assert(!__real_fclose(stream));
        verified_copy=disk_snapshot("DF3:slot/aw-save.new",&verified_size);
        assert(!rename("DF3:slot","first-disk"));
        assert(!rename("second-disk","DF3:slot"));
        return 0;
    }
    return __real_fclose(stream);
}
/* The reviewer's boundaries (SAVEGAME-ANY-DRIVE-77): disk A in DF4: is changed for disk B, whose files differ and which
 * holds its own recovery file aw-save.new, after the read-back (aw-save.new read back and closed), at the rename
 * (before aw-save.new is linked to the save's name), between the rename's two steps (linked, aw-save.new not yet
 * removed) and at the clean-up after a failed write; and after the read-back and at the rename for a byte-identical
 * copy of disk A made at that moment, aw-save.new included (a disk copied block by block). Disk B is checked byte for
 * byte afterwards, every file of it, and must hold nothing new. fclose, link, linkat, unlink and unlinkat are wrapped:
 * the change happens inside the call, after every proof before it. */
#include <dirent.h>
enum {AT_NONE,AT_READBACK,AT_RENAME,AT_RENAME_END,AT_ROLLBACK};
static int swap_at,swap_clone,swap_linked,swap_done;
static struct {char name[64];byte *bytes;int n;} b_disk[4];
static int b_count;
static byte *a_scratch;   /* disk A's aw-save.new at the change (complete: read back, or the rename's) */
static int a_scratch_n;
static int disk_names(const char *folder,char names[][64],int most)
{
    DIR *d=opendir(folder);struct dirent *e;int k=0;
    assert(d);
    while((e=readdir(d))!=NULL){
        if(e->d_name[0]=='.')continue;
        assert(k<most && strlen(e->d_name)<64);
        strcpy(names[k++],e->d_name);
    }
    assert(!closedir(d));
    return k;
}
static int disk_files(const char *folder){char names[8][64];return disk_names(folder,names,8);}
static void disk_record(const char *folder)
{
    char names[4][64],p[160];int i;
    b_count=disk_names(folder,names,4);
    for(i=0;i<b_count;i++){
        strcpy(b_disk[i].name,names[i]);
        snprintf(p,sizeof(p),"%s/%s",folder,names[i]);
        b_disk[i].bytes=disk_snapshot(p,&b_disk[i].n);
    }
}
static void disk_same(const char *folder)
{
    char p[160];int i;
    assert(disk_files(folder)==b_count);
    for(i=0;i<b_count;i++){
        snprintf(p,sizeof(p),"%s/%s",folder,b_disk[i].name);
        assert(file_size(p)>=0);
        disk_unchanged(p,b_disk[i].bytes,b_disk[i].n);
    }
}
static void disk_clear(const char *folder)
{
    char names[8][64],p[160];int i,k=disk_names(folder,names,8);
    for(i=0;i<k;i++){snprintf(p,sizeof(p),"%s/%s",folder,names[i]);assert(!remove(p));}
    assert(!rmdir(folder));
}
static void swap_disks(int keep_scratch)
{
    int full=full_disk;
    full_disk=0;
    if(keep_scratch && file_size("DF4:slot/aw-save.new")>0)a_scratch=disk_snapshot("DF4:slot/aw-save.new",&a_scratch_n);
    if(swap_clone){
        char names[8][64],from[160],to[160];int i,k=disk_names("DF4:slot",names,8),n;byte *b;FILE *f;
        for(i=0;i<k;i++){
            snprintf(from,sizeof(from),"DF4:slot/%s",names[i]);snprintf(to,sizeof(to),"disk-b4/%s",names[i]);
            b=disk_snapshot(from,&n);f=fopen(to,"wb");
            assert(f && fwrite(b,1,n,f)==(size_t)n && !fclose(f));free(b);
        }
        disk_record("disk-b4");
    }
    assert(!rename("DF4:slot","disk-a4") && !rename("disk-b4","DF4:slot"));
    swap_done=1;full_disk=full;
}
/* the read-back's own close: aw-save.new on DF4: read to its end, then the disk changed */
static int readback_swap(FILE *stream)
{
    struct stat opened,scratch;
    if(swap_at!=AT_READBACK || !feof(stream) || ferror(stream) || fstat(fileno(stream),&opened) ||
       stat("DF4:slot/aw-save.new",&scratch) || opened.st_dev!=scratch.st_dev || opened.st_ino!=scratch.st_ino)return 0;
    assert(!__real_fclose(stream));
    swap_at=AT_NONE;swap_disks(1);
    return 1;
}
static int scratch_leaf(const char *p){const char *l=strrchr(p,'/');return !strcmp(l?l+1:p,"aw-save.new");}
static void swap_before(const char *p,int unlinking)
{
    int at=swap_at;
    if(!scratch_leaf(p))return;
    if((!unlinking && at==AT_RENAME) || (unlinking && ((at==AT_RENAME_END && swap_linked) || at==AT_ROLLBACK))){
        swap_at=AT_NONE;swap_disks(at!=AT_ROLLBACK);
    }
}
static void swap_after_link(const char *from,int r){if(!r && swap_at==AT_RENAME_END && scratch_leaf(from))swap_linked=1;}
int __real_link(const char *from,const char *to);
int __real_linkat(int fromdir,const char *from,int todir,const char *to,int flags);
int __real_unlink(const char *p);
int __real_unlinkat(int dir,const char *p,int flags);
int __wrap_link(const char *from,const char *to)
{
    int r;swap_before(from,0);r=__real_link(from,to);swap_after_link(from,r);return r;
}
int __wrap_linkat(int fromdir,const char *from,int todir,const char *to,int flags)
{
    int r;swap_before(from,0);r=__real_linkat(fromdir,from,todir,to,flags);swap_after_link(from,r);return r;
}
int __wrap_unlink(const char *p){swap_before(p,1);return __real_unlink(p);}
int __wrap_unlinkat(int dir,const char *p,int flags){swap_before(p,1);return __real_unlinkat(dir,p,flags);}
static void boundary_case(int at,int clone)
{
    char msg[96],label[sizeof(world.label)];
    int saved;FILE *f;
    uint32_t was=world.profile,seq=world.sequence;
    memcpy(label,world.label,sizeof(label));
    assert(!mkdir("DF4:slot",0700) && !mkdir("disk-b4",0700));
    b_count=0;
    if(!clone){
        f=fopen("disk-b4/aw-save.new","wb");
        assert(f && fwrite("disk B: its own recovery",1,24,f)==24 && !fclose(f));
        f=fopen("disk-b4/notes.txt","wb");
        assert(f && fwrite("disk B: other files",1,19,f)==19 && !fclose(f));
        disk_record("disk-b4");
    }
    swap_at=at;swap_clone=clone;swap_linked=swap_done=0;a_scratch=NULL;
    full_disk=at==AT_ROLLBACK;
    saved=AW_SaveDisk("DF4:slot/trip",0,msg,sizeof(msg));
    full_disk=0;
    printf("disk change %s%s: saved %d, \"%s\"; disk B now %d files, disk A %d files\n",
           at==AT_READBACK?"after the read-back":at==AT_RENAME?"at the rename":
           at==AT_RENAME_END?"between the rename's two steps":"at the clean-up",
           clone?" (a copy of disk A)":"",saved,msg,disk_files("DF4:slot"),disk_files("disk-a4"));
    assert(swap_done && swap_at==AT_NONE && b_count>0);
    /* disk B, in DF4: now: every file byte for byte as it was, its recovery file included, nothing added */
    disk_same("DF4:slot");
    /* never "saved and verified" while the disk in DF4: is not the one the save is on */
    assert(!strstr(msg,"Saved and verified"));
    assert(world.profile==was && world.sequence==seq);
    if(at==AT_ROLLBACK){
        /* refused; the clean-up stayed on disk A, left without aw-save.new; the last save's title kept */
        assert(!saved && strstr(msg,"Disk full") && !disk_files("disk-a4") && !a_scratch);
        assert(!memcmp(world.label,label,sizeof(label)));
    }else if(at==AT_READBACK){
        /* refused before the rename: nothing renamed or deleted on either disk; disk A keeps the copy it read back */
        assert(!saved && strstr(msg,"Put DF4 back") && disk_files("disk-a4")==1 && a_scratch);
        disk_unchanged("disk-a4/aw-save.new",a_scratch,a_scratch_n);
        assert(!memcmp(world.label,label,sizeof(label)));
    }else{
        /* published on disk A, the volume it was written on, and said so: the save there is the copy read back */
        assert(saved && strstr(msg,"Saved on DF4, now out of the drive"));
        assert(disk_files("disk-a4")==1 && a_scratch);
        disk_unchanged("disk-a4/trip.aws",a_scratch,a_scratch_n);
    }
    a_scratch=NULL;
    disk_clear("DF4:slot");disk_clear("disk-a4");
}
static void test_disk(void)
{
    char msg[96];
    static aw_save_t slot;
    char original[384];byte *copy_before,*slot_before;
    int side,copy_n,slot_n;
    uint32_t first,second;
    uint32_t was=world.profile,seq=world.sequence;
    char previous[sizeof(world.label)];
    long n;
    /* held, the shipped default: no copy is written, the save list offers no drive, the load list does */
    aw_save_disk_writes=0;
    assert(!AW_SaveDisk("DF0:held",0,msg,sizeof(msg)) && strstr(msg,"on hold"));
    assert(file_size("DF0:held.aws")<0 && file_size("DF0:aw-save.new")<0 && world.profile==was && world.sequence==seq);
    assert(!AW_SaveDisk("DF0:absent",1,msg,sizeof(msg)) && !strstr(msg,"hold") && !loading);
    key_dest=key_menu;
    assert(AW_SaveMenuOpen(0));AW_SaveMenuKey('f');AW_SaveMenuKey(K_ESCAPE);assert(!AW_SaveMenuActive());
    assert(AW_SaveMenuOpen(1));AW_SaveMenuKey('f');AW_SaveMenuKey(K_ESCAPE);assert(AW_SaveMenuActive());
    AW_SaveMenuKey(K_ESCAPE);assert(!AW_SaveMenuActive());
    key_dest=key_game;
    aw_save_disk_writes=1;
    assert(!AW_SaveDisk("DF0:../file",0,msg,sizeof(msg)));
    assert(!AW_SaveDisk("DH1:file.txt",0,msg,sizeof(msg)));
    assert(!AW_SaveDisk("DF0:123456789012345678901234567",0,msg,sizeof(msg)));
    assert(!AW_SaveDisk("DF0:absent",1,msg,sizeof(msg)) && !loading);
    strcpy(world.label,"Before the road");
    memcpy(previous,world.label,sizeof(previous));
    {
        FILE *other;
        int saved;
        byte *before;
        int length;
        assert(!mkdir("DF3:slot",0700) && !mkdir("second-disk",0700));
        other=fopen("second-disk/aw-save.new","wb");
        assert(other && fwrite("foreign-recovery",1,16,other)==16 && !fclose(other));
        before=disk_snapshot("second-disk/aw-save.new",&length);
        swap_after_check=1;
        saved=AW_SaveDisk("DF3:slot/trip",0,msg,sizeof(msg));
        assert(!swap_after_check && verified_copy && verified_size>12);
        assert(file_size("DF3:slot/trip.aws")<0);
        disk_unchanged("DF3:slot/aw-save.new",before,length);
        if(saved){
            disk_unchanged("first-disk/trip.aws",verified_copy,verified_size);
            assert(!remove("first-disk/trip.aws"));
        }else{
            assert(file_size("first-disk/trip.aws")<0);
            free(verified_copy);
        }
        verified_copy=NULL;
        if(file_size("first-disk/aw-save.new")>=0)assert(!remove("first-disk/aw-save.new"));
        assert(!remove("DF3:slot/aw-save.new") && !rmdir("DF3:slot") && !rmdir("first-disk"));
        /* refused, both disks kept: the player is told which disk to put back, the label and numbers as they were */
        assert(!saved && strstr(msg,"Put DF3 back"));
        assert(!memcmp(world.label,previous,sizeof(previous)) && world.profile==was && world.sequence==seq);
    }
    full_disk=1;assert(!AW_SaveDisk("DF1:full",0,msg,sizeof(msg)));full_disk=0;
    assert(!memcmp(world.label,previous,sizeof(previous)));
    assert(world.profile==was && world.sequence==seq);
    assert(strstr(msg,"Disk full") && file_size("DF1:full.aws")<0 && file_size("DF1:aw-save.new")<0);
    {
        FILE *f;
        char copy[8];
        assert(!mkdir("DF2:slot",0700) && !mkdir("disk-b",0700));
        f=fopen("disk-b/aw-save.new","wb");
        assert(f && fwrite("recovery",1,sizeof(copy),f)==sizeof(copy) && !fclose(f));
        change_disk=1;
        assert(!AW_SaveDisk("DF2:slot/trip",0,msg,sizeof(msg)) && !change_disk);
        assert(world.profile==was && world.sequence==seq && !loading);
        assert(!memcmp(world.label,previous,sizeof(previous)));
        assert(file_size("DF2:slot/trip.aws")<0 && file_size("disk-a/trip.aws")<0);
        f=fopen("DF2:slot/aw-save.new","rb");
        assert(f && fread(copy,1,sizeof(copy),f)==sizeof(copy));
        assert(!memcmp(copy,"recovery",sizeof(copy)) && fgetc(f)==EOF && !ferror(f));
        assert(!fclose(f));
        assert(!remove("DF2:slot/aw-save.new") && !rmdir("DF2:slot"));
        if(file_size("disk-a/aw-save.new")>=0)assert(!remove("disk-a/aw-save.new"));
        assert(!rmdir("disk-a"));
    }
    {
        /* the copy's own aw-save.new holds the first part of this save: never removed as this save's (it is not the
         * file this save's handle wrote), the copy left as it was, the player told to check it */
        assert(!mkdir("DF5:slot",0700));
        copy_disk_write=1;
        assert(!AW_SaveDisk("DF5:slot/trip",0,msg,sizeof(msg)) && !copy_disk_write);
        printf("disk taken for the same one during the write: \"%s\"; its aw-save.new %ld bytes of %d, no trip.aws %d\n",
               msg,file_size("DF5:slot/aw-save.new"),copy5_n,file_size("DF5:slot/trip.aws")<0);
        assert(file_size("DF5:slot/trip.aws")<0);
        assert(file_size("DF5:slot/aw-save.new")==copy5_n);
        disk_unchanged("DF5:slot/aw-save.new",copy5_bytes,copy5_n);copy5_bytes=NULL;
        assert(!strstr(msg,"Saved") && world.profile==was && world.sequence==seq);
        assert(!memcmp(world.label,previous,sizeof(previous)));
        assert(!remove("DF5:slot/aw-save.new") && !remove("copy-a5.new") && !rmdir("DF5:slot"));
    }
    {
        static const int cases[][2]={{AT_READBACK,0},{AT_RENAME,0},{AT_RENAME_END,0},{AT_ROLLBACK,0},
                                     {AT_READBACK,1},{AT_RENAME,1}};
        int k;
        for(k=0;k<(int)(sizeof(cases)/sizeof(cases[0]));k++)boundary_case(cases[k][0],cases[k][1]);
    }
    key_dest=key_menu;
    assert(AW_SaveMenuOpen(0));menu_type("fHors");AW_SaveMenuKey(K_ENTER);
    assert(AW_SaveMenuActive());n=file_size("DF0:Hors.aws");assert(n>12);
    assert(!AW_SaveDisk("DF0:Hors.aws",0,msg,sizeof(msg)) && file_size("DF0:Hors.aws")==n);
    assert(!mkdir("Work Disk:saves",0777));
    menu_type("f");AW_SaveMenuKey(K_DEL);menu_type("Work Disk:saves/test");AW_SaveMenuKey(K_ENTER);
    assert(file_size("Work Disk:saves/test.aws")==n && world.profile==was && world.sequence==seq);
    side=AW_SaveSlotNewest(was,1,&slot);
    assert(side>=0 && slot.sequence==seq && slot.position[0]==123);
    assert(path(original,sizeof(original),was,1,side));
    slot_before=disk_snapshot(original,&slot_n);
    copy_before=disk_snapshot("DF0:Hors.aws",&copy_n);
    {
        /* 127 bytes form a valid .aws file. One extra character makes a
         * different request and must never save or load the prefix. */
        char path[]="DF0:123456789012345678901234567890/123456789012345678901234567890/"
                    "123456789012345678901234567890/abcdefghijklmnopqrstuvwxyz.aws";
        char *p;
        assert(sizeof(path)==MAX_OSPATH);
        for(p=path;*p;p++)if(*p=='/'){
            *p=0;assert(!mkdir(path,0777));*p='/';
        }
        menu_type("f");menu_type(path+4);menu_type("x");AW_SaveMenuKey(K_ENTER);
        assert(file_size(path)<0 && AW_SaveMenuActive());
        AW_SaveMenuKey(K_BACKSPACE);menu_type("s");AW_SaveMenuKey(K_ENTER);
        assert(file_size(path)==n);
        assert(AW_SaveMenuOpen(1));menu_type("f");menu_type(path+4);menu_type("x");
        AW_SaveMenuKey(K_ENTER);AW_SaveMenuKey(K_ENTER);
        assert(!loading && AW_SaveMenuActive());
        AW_SaveMenuKey(K_DEL);menu_type("DF0:Hors.aws");
        assert(!remove(path));
        while((p=strrchr(path,'/'))!=NULL){*p=0;assert(!rmdir(path));}
    }
    VectorSet(player.v.origin,0,0,0);
    AW_SaveMenuKey(K_ENTER);
    assert(!loading);AW_SaveMenuKey(K_ESCAPE);assert(!loading);
    AW_SaveMenuKey(K_ENTER);AW_SaveMenuKey(K_ENTER);
    assert(loading && !AW_SaveMenuActive());AW_SaveSpawn();
    assert(!world.profile && !loading && player.v.origin[0]==123 && player.v.origin[1]==-45);
    assert(AW_StateGet(&aw_state,AW_ITEM,"gold_001")==87);
    /* Import the same bytes twice, then write Manual 1 on each new character.
     * A zero profile at spawn alone does not prove the next write is isolated. */
    assert(!world.sequence);
    player.v.origin[0]=321;
    assert(AW_SaveWrite(1)==1);
    first=AW_SaveProfile();assert(first && first!=was && world.sequence==1);
    assert(AW_SaveDisk("DF0:Hors.aws",1,msg,sizeof(msg))==1 && loading);
    AW_SaveSpawn();
    assert(!loading && !world.profile && !world.sequence && player.v.origin[0]==123);
    player.v.origin[0]=456;
    assert(AW_SaveWrite(1)==1);
    second=AW_SaveProfile();assert(second && second!=was && second!=first && world.sequence==1);
    assert(AW_SaveSlotNewest(was,1,&slot)==side && slot.sequence==seq && slot.position[0]==123);
    assert(AW_SaveSlotNewest(first,1,&slot)>=0 && slot.sequence==1 && slot.position[0]==321);
    assert(AW_SaveSlotNewest(second,1,&slot)>=0 && slot.sequence==1 && slot.position[0]==456);
    disk_unchanged(original,slot_before,slot_n);
    disk_unchanged("DF0:Hors.aws",copy_before,copy_n);
    assert(!remove("DF0:Hors.aws") && !remove("Work Disk:saves/test.aws") && !rmdir("Work Disk:saves"));
    key_dest=key_game;
}

/* HORS-SUPER-OVER-ENCUMBERED-78: a running game's named facts (aw_state_fact_get / aw_state_fact_set) that already hold
 * the outfit mark; the outfit's own writes are counted */
static int live_has_outfit,live_outfit_sets;static int32_t live_outfit_value;
static int live_get(const char *id,int32_t *out){
    if(strcmp(id,"amiwind:inventory:outfit") || !live_has_outfit)return 0;
    if(out)*out=live_outfit_value;
    return 1;
}
static int live_set(const char *id,int32_t value){
    if(!strcmp(id,"amiwind:inventory:outfit")){live_outfit_sets++;live_has_outfit=1;live_outfit_value=value;}
    return 1;
}
static int32_t inline_global(const aw_state_t *s,const char *id){
    int i;
    for(i=0;i<s->count[AW_GLOBAL];i++)if(!strcmp(s->values[AW_GLOBAL][i].id,id))return s->values[AW_GLOBAL][i].value;
    return -1;
}
/* the full preset's outfit mark goes into the waiting load's own table, never the running game's facts: with that fact
 * already there, again, and refused with the table full (nothing written anywhere) */
static void test_outfit_mark(void)
{
    static aw_state_t s;int i;
    int (*was_get)(const char *,int32_t *)=aw_state_fact_get;int (*was_set)(const char *,int32_t)=aw_state_fact_set;
    aw_state_fact_get=live_get;aw_state_fact_set=live_set;
    live_has_outfit=1;live_outfit_value=0;live_outfit_sets=0;
    /* the route it replaces: AW_StateSet hands the name to the running game and leaves the load's table empty */
    memset(&s,0,sizeof s);
    assert(AW_StateSet(&s,AW_GLOBAL,"amiwind:inventory:outfit",1)==1);
    assert(live_outfit_sets==1 && live_outfit_value==1 && !s.count[AW_GLOBAL]);
    live_outfit_value=0;live_outfit_sets=0;
    assert(pending_global_mark(&s,"amiwind:inventory:outfit",1) && s.count[AW_GLOBAL]==1);
    assert(inline_global(&s,"amiwind:inventory:outfit")==1 && !live_outfit_sets && live_outfit_value==0);
    assert(pending_global_mark(&s,"amiwind:inventory:outfit",1) && s.count[AW_GLOBAL]==1 && !live_outfit_sets);
    memset(&s,0,sizeof s);
    for(i=0;i<AW_STATE_VALUES;i++){
        snprintf(s.values[AW_GLOBAL][i].id,sizeof(s.values[AW_GLOBAL][i].id),"filler%d",i);s.values[AW_GLOBAL][i].value=i;
    }
    s.count[AW_GLOBAL]=AW_STATE_VALUES;
    assert(!pending_global_mark(&s,"amiwind:inventory:outfit",1) && s.count[AW_GLOBAL]==AW_STATE_VALUES);
    assert(inline_global(&s,"amiwind:inventory:outfit")==-1 && !live_outfit_sets && live_outfit_value==0);
    for(i=0;i<AW_STATE_VALUES;i++)assert(s.values[AW_GLOBAL][i].value==i);
    aw_state_fact_get=was_get;aw_state_fact_set=was_set;
}

int main(int argc,char **argv)
{
    static const char *bad[]={"","a.b","../up","a/b","a\\b","a b","x:y","dh0:x","name.aws","\xe4","1234567890123456789012345"};
    char path[512],other[512];aw_save_t info;size_t i;FILE *f;
    setvbuf(stdout,NULL,_IONBF,0);
    assert(argc==2);strcpy(com_gamedir,argv[1]);
    setup();
    /* the name: letters, digits, - and _, 1 to 24 of them, in the game folder's saves/files */
    assert(AW_SaveFilePath("run-1_A",path,sizeof path));
    snprintf(other,sizeof other,"%s/saves/files/run-1_A.aws",com_gamedir);assert(!strcmp(path,other));
    assert(AW_SaveFilePath("123456789012345678901234",path,sizeof path) && ends_with(path,"/saves/files/123456789012345678901234.aws"));
    assert(!AW_SaveFilePath("run",path,8));   /* no room: refused, never cut */
    for(i=0;i<sizeof(bad)/sizeof(bad[0]);i++){
        said[0]=0;
        assert(!AW_SaveFilePath(bad[i],path,sizeof path));
        assert(!AW_SaveWriteFile(bad[i]) && strstr(said,"Save refused: a save file's name is 1 to 24 letters, digits, - and _."));
        said[0]=0;
        assert(!AW_SaveReadFile(bad[i]) && strstr(said,"Load refused: a save file's name") && !loading);
        assert(!AW_SaveFileInfo(bad[i],&info));
    }
    assert(file_size(other)<0);
    /* the round trip: saved here, the game changed, the file loaded, the saved game back */
    VectorSet(player.v.origin,123,-45,60);
    said[0]=0;
    assert(AW_SaveWriteFile("round-trip"));
    assert(AW_SaveFilePath("round-trip",path,sizeof path) && file_size(path)>12);
    snprintf(other,sizeof other,"Saved File round-trip (%ld bytes, generation 1) to %s.\n",file_size(path),path);
    assert(strstr(said,other));
    assert(!strncmp(last_save,"File round-trip written",23));
    memset(&info,0,sizeof info);
    assert(AW_SaveFileInfo("round-trip",&info) && info.profile==2 && !strcmp(info.scene,"balmora"));
    assert(info.position[0]==123 && info.position[1]==-45 && info.position[2]==60 && !strcmp(info.story.name,"Synthetic"));
    assert(!strcmp(info.label,"File round-trip"));
    /* written again: the same file, a newer generation */
    assert(AW_SaveWriteFile("round-trip") && world.sequence==2);
    assert(AW_SaveFileInfo("round-trip",&info) && info.sequence==2);
    VectorSet(player.v.origin,0,0,0);
    assert(AW_StateSet(&aw_state,AW_GLOBAL,"savefiletest",9));
    assert(AW_ItemAdd(&aw_state,"gold_001",-80));
    command[0]=0;
    assert(AW_SaveReadFile("round-trip")==1 && !strcmp(command,"map balmora\n") && loading);
    AW_SaveSpawn();
    assert(!loading && player.v.origin[0]==123 && player.v.origin[1]==-45 && player.v.origin[2]==60);
    assert(AW_StateGet(&aw_state,AW_GLOBAL,"savefiletest")==7);
    assert(AW_StateGet(&aw_state,AW_ITEM,"gold_001")==87);
    /* a slot's save and the file's hold the same game: the slot reads back as the file does */
    assert(AW_SaveWrite(1));
    {
        aw_save_t slot;memset(&slot,0,sizeof slot);
        assert(AW_SaveSlotNewest(2,1,&slot)>=0 && AW_SaveFileInfo("round-trip",&info));
        assert(!strcmp(slot.scene,info.scene) && slot.position[0]==info.position[0] && slot.character.level==info.character.level);
    }
    /* refused, the current game kept: no such file, a damaged file, a write inside a script step (never queued) */
    said[0]=0;command[0]=0;
    assert(!AW_SaveReadFile("nothere") && !loading && !command[0] && strstr(said,"there is no save file"));
    assert(!AW_SaveFileInfo("nothere",&info));
    assert(AW_SaveFilePath("damaged",path,sizeof path));
    f=fopen(path,"wb");assert(f);fputs("AWS4 not a save at all",f);fclose(f);
    said[0]=0;
    assert(!AW_SaveReadFile("damaged") && !loading && !command[0] && !AW_SaveFileInfo("damaged",&info));
    stepping=1;aw_save_busy=script_step;said[0]=0;
    assert(!AW_SaveWriteFile("in-a-step") && queued_slot<0 && strstr(said,"inside a script step"));
    assert(AW_SaveFilePath("in-a-step",path,sizeof path) && file_size(path)<0);
    stepping=0;aw_save_busy=NULL;
    /* the save's own rule first: no save while flying through walls (noclip), named */
    player.v.movetype=MOVETYPE_NOCLIP;said[0]=0;
    assert(!AW_SaveWriteFile("noclip"));
    player.v.movetype=MOVETYPE_WALK;
    test_disk();
    test_outfit_mark();
    printf("save file ok\n");
    return 0;
}
