/* SPDX-License-Identifier: GPL-2.0-or-later
 * SAVE-SLOT-TITLES-SHOWN-77: the Save game and Load game lists, driven through the menu's own keys and drawn, with the
 * real save writer and reader (aw_save.c, aw_save_codec.c) on real files: every row shows its slot and its title (or
 * "Empty") and the character, level, place and game time; a manual save asks for a title and the list shows it right
 * after the save; an older save without a title shows the default made from its own head; the list reads each file's
 * head only. Only the menu's and the writer's public calls are used here, so the same file builds against an engine
 * before the change, where its first check fails (tests/test_save_titles.py).
 * Round 2 (the checks after the first list's): a slot whose head could not be read (no memory, a disk error) or whose
 * files are damaged is asked about before it is written, and the writer never writes over a file it could not read;
 * the load question names the save the load takes (a newer generation with a good head over a damaged body falls back
 * to the one before it, and the question says so) and a save changed between the question and the yes is asked about
 * again; a head's values outside the codec's ranges are never drawn; another slot's name is a title like any other.
 * These build against the first list's engine (12abde6f53), where the first of them fails.
 * Round 3: an allocation of a save's decode that fails (the item table's rows, names or instances) is a file not read,
 * never a damaged one, so the writer writes over neither file of the slot, whichever holds the only good save or the
 * newest; the save list reads the running character's own slots whatever the folder listing gives (it failed, or left
 * the character out); the load runs only the save the question named, compared on the bytes the load decodes. These
 * build against the round 2 engine (7f53e883cc), where each fails.
 * Round 4: the save written after a load is the slot's newest and loads at its place, though the load's look over the
 * character's saves could not read one file whole (no memory for its item table, a disk error; either side, and at the
 * very number the save takes); a save into another slot is numbered above that file's too, and the writer never
 * writes a missing file beside one it could not read under that file's number. These build against the round 3 engine
 * (64fb761051), where each fails. With them, the first list's two faults at their edges (fixed in round 2, checked
 * here again): one preview allocation refused for one slot alone, which is asked about and never taken as free; and a
 * newer save that does not decode, changed at the first byte past the head (the one the head's reader takes only to see
 * the file go on), at the head's last byte, or cut right after the head, whose slot asks about and loads the older
 * save, or says it cannot be read.
 * Round 5: a save whose look over the character's saves still cannot read one of them is refused, nothing opened for
 * writing, and once they read it is numbered above them all and is the character's latest; a file whose number is
 * damaged (FFFFFFFF, FEFFFFFF) and could not be read whole now gives no number, at a load or at a save, so the game's
 * number goes on and every later save is written; a character whose saves have used every number is still refused.
 * These build against the round 4 engine (42c46a4d05), where the first two fail. */
#include "quakedef.h"
#include "aw_save.h"
#include "aw_savelist.h"
#include "aw_state.h"
#include <assert.h>
#include <ctype.h>
#include <dirent.h>
#include <errno.h>
#include <stdarg.h>
#include <sys/stat.h>
#include <unistd.h>

char com_gamedir[MAX_OSPATH];
aw_story_t aw_story;
aw_character_t aw_character;
aw_race_t aw_races[16];
aw_class_t aw_classes[32];
aw_birth_t aw_births[16];
aw_part_t aw_parts[384];
int aw_race_count,aw_class_count,aw_birth_count,aw_part_count;
server_t sv;server_static_t svs;client_static_t cls;client_state_t cl;
double realtime;keydest_t key_dest=key_menu;
char *pr_strings="";
int shift_down,keyshift[256];
static client_t client;static edict_t player;

/* the named values and the item table are aw_state.c's own (linked: a save that carries an item decodes into the real
 * table, whose allocations the checks below fail); the clock reads its own three */
int AW_ClockReady(void){return AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ready")==1;}
int AW_ClockDays(void){int d=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:days");return d<0?0:d;}
void AW_DateNamesEnsure(void){}
int AW_CharacterLoad(void)
{
    if(!aw_race_count){
        strcpy(aw_races[0].id,"race");strcpy(aw_classes[0].id,"class");strcpy(aw_births[0].id,"birth");
        strcpy(aw_parts[0].id,"head");aw_parts[0].kind=0;
        strcpy(aw_parts[1].id,"hair");aw_parts[1].kind=1;
        aw_race_count=aw_class_count=aw_birth_count=1;aw_part_count=2;
    }
    return 1;
}
int COM_FOpenFile(char *name,FILE **out)
{
    char path[MAX_OSPATH*2];FILE *f;long size;
    if(strcmp(name,"save-content.bin")){*out=NULL;return -1;}
    snprintf(path,sizeof(path),"%s/save-content.bin",com_gamedir);
    f=fopen(path,"rb");if(!f){*out=NULL;return -1;}
    fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);*out=f;return (int)size;
}
/* the engine around the writer, as aga_autosave_safety_test.c has it */
void (*aw_view_restored)(float *angles);   /* cl_parse.c: the view after a load */
int AW_CharacterActive(void){return 0;}
int AW_ReaderActive(void){return 0;}
int AW_ModalWorldFrozen(void){return 0;}
int AW_LoadingScreen(void){return 0;}
int AW_PhotoModeActive(void){return 0;}
int AW_PlayerInCombat(void){return 0;}
double AW_SpeechRemaining(void){return 0;}
void AW_UISubtitle(const char *a,const char *b,double t){(void)a;(void)t;fprintf(stderr,"%s\n",b);assert(0);}
void Con_Printf(char *s,...){va_list args;va_start(args,s);vfprintf(stderr,s,args);va_end(args);}
void Cvar_RegisterVariable(cvar_t *c){c->value=atof(c->string);}
void Cmd_AddCommand(char *s,void(*f)(void)){(void)s;(void)f;}
int Cmd_Argc(void){return 1;}
char *Cmd_Argv(int i){(void)i;return "";}
int Q_atoi(char *s){return atoi(s);}
eval_t *GetEdictFieldValue(edict_t *e,char *name){static eval_t hidden;(void)e;(void)name;return &hidden;}
edict_t *EDICT_NUM(int n){(void)n;assert(0);return NULL;}
/* a load from the list (the last checks): every scene is in this build; the map it queues is kept */
int AW_SceneMapSize(const char *name,char *map,int capacity){snprintf(map,(size_t)capacity,"maps/%s.bsp",name);return 200;}
int AW_RegionSelect(const char *name,const float *position,int variant){(void)name;(void)position;(void)variant;return 1;}
void IN_AWClearButtons(void){}
/* round 4: a load from the list ends at its spawn (AW_SaveSpawn), as the map change ends it in the game; the place has
 * no actor of its own here, so the spawn takes the player's place and the load's tables only */
int AW_BarrierLoad(void){return 1;}
void AW_OpeningSpawn(void){}
void SV_LinkEdict(edict_t *e,qboolean touch){(void)e;(void)touch;}
int AW_RegionContains(const float *p){(void)p;return 1;}
int AW_NPCFloor(edict_t *e){(void)e;return 1;}
void ED_Free(edict_t *e){(void)e;}
char *ED_NewString(char *s){(void)s;return "";}
static char queued[64];
void Cbuf_InsertText(char *text){snprintf(queued,sizeof(queued),"%s",text);}
/* outdoors: the original's name of the cell there (aw_world.c AW_CellNameAt) */
int AW_WorldToSource(const char *name,const float *local,float *world)
{(void)name;world[0]=local[0]+1000;world[1]=local[1];world[2]=local[2];return 1;}
const char *AW_CellNameAt(const float *position){return position[0]>500?"Molag Amur Region":NULL;}

/* what the menu draws, one line a text, read back */
static char drawn[16384];
static void record(const char *t)
{
    size_t n=strlen(drawn),k=strlen(t);
    if(n+k+2<sizeof(drawn)){memcpy(drawn+n,t,k);drawn[n+k]='\n';drawn[n+k+1]=0;}
}
int AW_UIColor(int r,int g,int b){return (r+g+b)&255;}
void AW_UIFill(int x,int y,int w,int h,int c){(void)x;(void)y;(void)w;(void)h;(void)c;}
void AW_UITextBox(int x,int y,int w,int h,const char *t,int c){(void)x;(void)y;(void)w;(void)h;(void)c;record(t);}
void AW_UIText(int x,int y,const char *t,int c){(void)x;(void)y;(void)c;record(t);}
void AW_SmallStringColor(int x,int y,int w,const char *t,int c){(void)x;(void)y;(void)w;(void)c;record(t);}
void AW_UICenteredLinesUpTo(int x,int y,int w,int h,const char *t,int most){(void)x;(void)y;(void)w;(void)h;(void)most;record(t);}
int AW_UIWidth(const char *t){return 5*(int)strlen(t);}
static const char *draw(void){drawn[0]=0;AW_SaveMenuDraw();return drawn;}
/* the line drawn that starts with TEXT, NULL when none */
static const char *line_from(const char *text)
{
    const char *p=drawn;size_t n=strlen(text);
    for(;;){
        if(!strncmp(p,text,n))return p;
        if(!(p=strchr(p,'\n')) || !*++p)return NULL;
    }
}
/* a line drawn that is TEXT */
static int drawn_line(const char *text)
{
    const char *p=drawn;size_t n=strlen(text);
    for(;;){
        if(!strncmp(p,text,n) && p[n]=='\n')return 1;
        if(!(p=strchr(p,'\n')) || !*++p)return 0;
    }
}
static void show(void){fprintf(stderr,"--- drawn:\n%s---\n",drawn);}
#define CHECK(c) do{if(!(c)){show();fprintf(stderr,"failed: %s (line %d)\n",#c,__LINE__);abort();}}while(0)

/* the bytes the list asks the disk for (-Wl,--wrap=fread: every fread of the linked files) */
size_t __real_fread(void *p,size_t size,size_t n,FILE *f);
static unsigned long asked;static int counting;
size_t __wrap_fread(void *p,size_t size,size_t n,FILE *f){if(counting)asked+=(unsigned long)(size*n);return __real_fread(p,size,n,f);}
/* SAVE-SLOT-TITLES-SHOWN-77: a file that is there but cannot be opened now (-Wl,--wrap=fopen: the next FAIL_OPENS opens
 * of a path holding FAIL_OPEN fail with a disk error), and no memory for a head (-Wl,--wrap=malloc: the next FAIL_HEADS
 * allocations of a head's 2,936 bytes fail) */
FILE *__real_fopen(const char *path,const char *mode);
static const char *fail_open;static int fail_opens,failed_opens;
/* the next allocation of ARM_SIZE bytes fails once a read of a path holding ARM_PATH has opened (-Wl,--wrap=malloc);
 * every open for writing of a path holding WATCH is counted, its name kept, and its writes cut short (-Wl,--wrap=fwrite:
 * the worst a write over that file could leave) */
static const char *arm_path,*watch;static size_t arm_size;static int armed,arm_fired,watched_writes;
static FILE *watched;static char watched_name[MAX_OSPATH*3];
/* round 5: WATCH_WHOLE 1 counts the opens for writing and leaves their writes whole (so a write the writer should not
 * make shows what it then does) */
static int watch_whole;
/* round 3: ARM_REALLOC 1 arms a realloc of ARM_SIZE (the item table's instances grow by it), 0 a malloc; and a file
 * changed between the reads of a load: the SWAP_AT-th open for reading of a path holding SWAP_PATH, from when it is
 * set, finds SWAP_SIZE bytes of SWAP_BYTES written there just before */
static int arm_realloc,swap_at,swap_seen,swapped;static const char *swap_path;
static const unsigned char *swap_bytes;static size_t swap_size;
size_t __real_fwrite(const void *p,size_t size,size_t n,FILE *f);
FILE *__wrap_fopen(const char *path,const char *mode)
{
    FILE *f;
    if(fail_opens && fail_open && strstr(path,fail_open)){fail_opens--;failed_opens++;errno=EIO;return NULL;}
    if(swap_path && mode[0]=='r' && strstr(path,swap_path) && ++swap_seen==swap_at){
        FILE *w=__real_fopen(path,"wb");
        assert(w && __real_fwrite(swap_bytes,1,swap_size,w)==swap_size && !fclose(w));
        swap_path=NULL;swapped++;
    }
    if(arm_path && mode[0]=='r' && strstr(path,arm_path)){armed=1;arm_path=NULL;}
    f=__real_fopen(path,mode);
    if(watch && mode[0]=='w' && strstr(path,watch)){
        watched_writes++;if(!watch_whole)watched=f;snprintf(watched_name,sizeof(watched_name),"%s",path);}
    return f;
}
size_t __wrap_fwrite(const void *p,size_t size,size_t n,FILE *f)
{
    if(f && f==watched && size*n>16){__real_fwrite(p,1,size*n/2,f);return n/2;}
    return __real_fwrite(p,size,n,f);
}
void *__real_malloc(size_t n);
void *__real_realloc(void *p,size_t n);
static int fail_heads,failed_heads;
void *__wrap_malloc(size_t n)
{
    if(fail_heads && n==2936){fail_heads--;failed_heads++;return NULL;}
    if(armed && !arm_realloc && n==arm_size){armed=0;arm_fired++;return NULL;}
    return __real_malloc(n);
}
void *__wrap_realloc(void *p,size_t n)
{
    if(armed && arm_realloc && n==arm_size){armed=0;arm_fired++;return NULL;}
    return __real_realloc(p,n);
}
/* round 3: the saves folder's listing (-Wl,--wrap=opendir, readdir): the next FAIL_LISTING opens of it fail with a
 * disk error; CROWDED lists the running character's folder last, after the others (as when 32 or more come before
 * it: the listing holds 32) */
DIR *__real_opendir(const char *path);
struct dirent *__real_readdir(DIR *d);
static int fail_listing,crowded,holding;static struct dirent held;
DIR *__wrap_opendir(const char *path){if(fail_listing){fail_listing--;errno=EIO;return NULL;}holding=0;return __real_opendir(path);}
struct dirent *__wrap_readdir(DIR *d)
{
    struct dirent *e=__real_readdir(d);
    if(crowded && e && !strcmp(e->d_name,"p00000002")){held=*e;holding=1;e=__real_readdir(d);}
    if(!e && holding==1){holding=2;return &held;}
    return e;
}

static void make_dir(const char *p){if(mkdir(p,0777) && errno!=EEXIST){perror(p);abort();}}
static void write_bytes(const char *p,const void *data,size_t n)
{FILE *f=fopen(p,"wb");assert(f);assert(fwrite(data,1,n,f)==n);assert(!fclose(f));}
static void set_value(aw_state_t *s,const char *id,int32_t value)
{
    int i;
    for(i=0;i<s->count[AW_GLOBAL];i++)if(!strcmp(s->values[AW_GLOBAL][i].id,id)){s->values[AW_GLOBAL][i].value=value;return;}
    assert(s->count[AW_GLOBAL]<AW_STATE_VALUES);
    strcpy(s->values[AW_GLOBAL][i].id,id);s->values[AW_GLOBAL][i].value=value;s->count[AW_GLOBAL]++;
}
/* a save as a build before the titles wrote it: the label is the slot's name */
static aw_save_t base_save(uint32_t sequence,const char *scene,const char *label,int32_t days,int32_t hour)
{
    aw_save_t save;
    memset(&save,0,sizeof(save));save.sequence=sequence;save.profile=2;memset(save.content,0x42,32);
    strcpy(save.scene,scene);strcpy(save.label,label);strcpy(save.story.name,"Hors");
    save.story.stage=AW_STAGE_RELEASED;save.story.ship_disabled=1;save.story.captain=-1;
    save.character.valid=1;save.character.level=1;save.character.head=0;save.character.hair=1;
    save.character.maximum[0]=50;save.character.current[0]=42;
    save.state.harvest.slots=AW_HARVEST_SLOTS;memset(save.state.harvest.catalogue,0x42,32);
    set_value(&save.state,"amiwind:clock:ready",1);set_value(&save.state,"amiwind:clock:days",days);
    set_value(&save.state,"amiwind:clock:ms",hour*3600000);
    /* character creation over, as the codec takes a released story's save (aw_character.c) */
    assert(AW_StateSet(&save.state,AW_GLOBAL,"CharGenState",-1));
    return save;
}
static int put_save(const char *file,const aw_save_t *save)
{
    static unsigned char raw[AW_SAVE_BYTES];char path[MAX_OSPATH*3];int n=AW_SaveEncode(raw,sizeof(raw),save);
    if(n<=0)fprintf(stderr,"%s not encoded: %s\n",file,AW_SaveRefusedField());
    assert(n>0 && !memcmp(raw,"AWS4",4));
    snprintf(path,sizeof(path),"%s/saves/p00000002/%s",com_gamedir,file);write_bytes(path,raw,(size_t)n);
    return n;
}
/* the label the newest generation of manual slot SLOT holds, read from its file's bytes (the field at byte 68) */
static void file_label(int slot,char *out)
{
    unsigned char raw[AW_SAVE_BYTES];char path[64];int g,n;uint32_t best=0;aw_save_t save;FILE *f;
    out[0]=0;
    for(g=0;g<2;g++){
        snprintf(path,sizeof(path),"saves/p00000002/m%02d%c.aws",slot,g?'b':'a');
        if(!(f=fopen(path,"rb")))continue;
        n=(int)fread(raw,1,sizeof(raw),f);fclose(f);
        /* the reader every build has: the label is a plain field of every save format, AWS1 to AWS4; a damaged file
         * (the round 2 fixtures) holds no save */
        if(!AW_SaveDecode(raw,n,&save))continue;
        if(save.sequence>best){best=save.sequence;strcpy(out,save.label);assert(!memcmp(raw+68,save.label,strlen(save.label)+1));}
        AW_SaveRelease(&save);
    }
}
static void type_text(const char *s)
{
    for(;*s;s++){
        int c=(unsigned char)*s;
        if(isupper(c)){shift_down=1;AW_SaveMenuKey(tolower(c));shift_down=0;}
        else AW_SaveMenuKey(c);
    }
}
static int saved_size(const aw_save_t *save){static unsigned char raw[AW_SAVE_BYTES];return AW_SaveEncode(raw,sizeof(raw),save);}
/* SAVE-SLOT-TITLES-SHOWN-77 round 2: the fixtures of the slots the list must not take as free, of the load question
 * and of the head's values */
static void save_path(char *out,int size,const char *file){snprintf(out,(size_t)size,"%s/saves/p00000002/%s",com_gamedir,file);}
/* FILE's bytes into OUT (SIZE at most): their count, -1 no file */
static long file_bytes(const char *file,unsigned char *out,long size)
{
    char path[MAX_OSPATH*3];FILE *f;long n;
    save_path(path,sizeof(path),file);
    if(!(f=fopen(path,"rb")))return -1;
    n=(long)fread(out,1,(size_t)size,f);fclose(f);return n;
}
/* FILE as it was when KEPT took it (its bytes, or no file) */
typedef struct {const char *file;long n;unsigned char bytes[AW_SAVE_BYTES];} kept_t;
static kept_t keep_a,keep_b;
static void keep(kept_t *k,const char *file){k->file=file;k->n=file_bytes(file,k->bytes,sizeof(k->bytes));}
static int unchanged(const kept_t *k)
{
    static unsigned char now[AW_SAVE_BYTES];long n=file_bytes(k->file,now,sizeof(now));
    return n==k->n && (n<0 || !memcmp(now,k->bytes,(size_t)n));
}
/* a save that goes on past the head's 2,936 bytes: all 32 named values used (aga_save_titles_test.c a_save) */
static aw_save_t long_save(uint32_t sequence,const char *scene,const char *label)
{
    aw_save_t save=base_save(sequence,scene,label,2,9);char id[64];int i;
    for(i=save.state.count[AW_GLOBAL];i<AW_STATE_VALUES;i++){snprintf(id,sizeof(id),"test:pad:%d",i);set_value(&save.state,id,i);}
    return save;
}
/* SAVE written to FILE with its byte AT changed, its checksum not: past the head (from 2,936), or the head's last bytes,
 * the head reads and the whole does not */
static void put_damaged_at(const char *file,const aw_save_t *save,int at)
{
    static unsigned char raw[AW_SAVE_BYTES];char path[MAX_OSPATH*3];aw_save_t back;int n=AW_SaveEncode(raw,sizeof(raw),save);
    assert(n>2944 && at<n);raw[at]^=0x5a;
    assert(!AW_SaveDecode(raw,n,&back));
    save_path(path,sizeof(path),file);write_bytes(path,raw,(size_t)n);
}
static void put_damaged(const char *file,const aw_save_t *save){put_damaged_at(file,save,2940);}
/* SAVE written to FILE cut after its first N bytes */
static void put_cut(const char *file,const aw_save_t *save,int n)
{
    static unsigned char raw[AW_SAVE_BYTES];char path[MAX_OSPATH*3];int whole=AW_SaveEncode(raw,sizeof(raw),save);
    assert(whole>n);save_path(path,sizeof(path),file);write_bytes(path,raw,(size_t)n);
}
/* FILE's head with N bytes at AT replaced by BYTES (a head-only fixture: the whole no longer decodes) */
static void patch(const char *file,int at,const void *bytes,int n)
{
    static unsigned char raw[AW_SAVE_BYTES];char path[MAX_OSPATH*3];long size=file_bytes(file,raw,sizeof(raw));
    assert(size>at+n);memcpy(raw+at,bytes,(size_t)n);
    save_path(path,sizeof(path),file);write_bytes(path,raw,(size_t)size);
}
static void patch_f32(const char *file,int at,float v){unsigned char b[4];uint32_t n;memcpy(&n,&v,4);
    b[0]=(unsigned char)n;b[1]=(unsigned char)(n>>8);b[2]=(unsigned char)(n>>16);b[3]=(unsigned char)(n>>24);patch(file,at,b,4);}
/* the named value ID of FILE's head set to V (the count at byte 756, rows of 64 + 4 bytes from 760) */
static void patch_value(const char *file,const char *id,int32_t v)
{
    static unsigned char raw[AW_SAVE_BYTES];int i,count;uint32_t n=(uint32_t)v;unsigned char b[4];
    assert(file_bytes(file,raw,sizeof(raw))>760);count=raw[756]|(raw[757]<<8);
    b[0]=(unsigned char)n;b[1]=(unsigned char)(n>>8);b[2]=(unsigned char)(n>>16);b[3]=(unsigned char)(n>>24);
    for(i=0;i<count;i++)if(!strcmp((const char *)raw+760+68*i,id)){patch(file,760+68*i+64,b,4);return;}
    assert(0);
}
/* the list open on slot ROW (LOADING: the load list) */
static void open_at(int loading,int at){int i;key_dest=key_menu;assert(AW_SaveMenuOpen(loading));for(i=0;i<at;i++)AW_SaveMenuKey(K_DOWNARROW);}
/* round 3: the save carrying one iron dagger (WITH_COPY: one copy of its own, a marked condition, so the item table's
 * instances are read too) */
static aw_save_t dagger_save(uint32_t sequence,const char *scene,const char *label,int with_copy)
{
    aw_save_t save=base_save(sequence,scene,label,4,23);
    assert(AW_ItemAppend(&save.state,"iron dagger",1));
    if(with_copy)assert(AW_ItemInstMake(&save.state,0,1,AW_ITEM_CONDITION,0.5f,0,0)==0);
    return save;
}
/* the save written over manual slot SLOT, as offered, at the yes, with one allocation of SIZE bytes failing (a realloc
 * when REALLOCATED) in the decode of the file holding ARMED (its read opened first) during the writer's own read of
 * the slot: no file of the slot is opened for writing (a write over one is cut short here: the worst a write could
 * leave), both keep their bytes, and the list says it could not be done */
static void no_write_at_fault(int slot,const char *armed_file,size_t size,int reallocated)
{
    char files[2][16],question[48],slot_files[8];
    snprintf(files[0],sizeof(files[0]),"m%02da.aws",slot);snprintf(files[1],sizeof(files[1]),"m%02db.aws",slot);
    snprintf(question,sizeof(question),"Write over the save in Manual %d?",slot);
    snprintf(slot_files,sizeof(slot_files),"/m%02d",slot);
    keep(&keep_a,files[0]);keep(&keep_b,files[1]);CHECK(keep_a.n>0 && keep_b.n>0);
    open_at(0,slot);AW_SaveMenuKey(K_ENTER);AW_SaveMenuKey(K_ENTER);draw();CHECK(drawn_line(question));
    arm_path=armed_file;arm_size=size;arm_realloc=reallocated;armed=0;arm_fired=0;
    watch=slot_files;watched_writes=0;watched_name[0]=0;
    AW_SaveMenuKey('y');
    arm_path=NULL;armed=0;arm_realloc=0;watch=NULL;watched=NULL;
    if(watched_writes)fprintf(stderr,"written over: %s\n",watched_name);
    CHECK(arm_fired==1);   /* the fault met the writer's own read */
    CHECK(!watched_writes);
    CHECK(unchanged(&keep_a) && unchanged(&keep_b));
    draw();CHECK(drawn_line("Unable to complete. Previous saves retained."));
    AW_SaveMenuKey(K_ESCAPE);AW_SaveMenuKey(K_ESCAPE);
}
/* with the fault gone, manual slot SLOT's save that loads is LABEL in GENERATION's file: the load's own whole read and
 * check, as the load list's question takes it (AW_SaveSlotCheck) */
static void loads_whole(int slot,int generation,const char *label)
{
    aw_save_head_t h;
    memset(&h,0,sizeof(h));
    CHECK(AW_SaveSlotCheck(2,slot,&h)==AW_SLOT_OK && h.generation==generation && !strcmp(h.label,label));
}
/* round 4: 1 when FILE holds a save that decodes with the label LABEL */
static int file_holds(const char *file,const char *label)
{
    static unsigned char raw[AW_SAVE_BYTES];aw_save_t save;long n=file_bytes(file,raw,sizeof(raw));int same;
    if(n<=0 || !AW_SaveDecode(raw,(int)n,&save))return 0;
    same=!strcmp(save.label,label);AW_SaveRelease(&save);return same;
}
/* FILE moved to TO in the character's folder (when it is there) */
static void move_aside(const char *file,const char *to)
{
    char from[MAX_OSPATH*3],there[MAX_OSPATH*3];
    save_path(from,sizeof(from),file);save_path(there,sizeof(there),to);
    CHECK(!rename(from,there) || errno==ENOENT);
}
/* manual slot SLOT saved from the Save game list as TITLE (asked first when it holds a save, and the yes given): the
 * list says so and its row shows the new save */
static void save_titled(int slot,const char *title)
{
    char line[48];
    open_at(0,slot);AW_SaveMenuKey(K_ENTER);type_text(title);AW_SaveMenuKey(K_ENTER);draw();
    snprintf(line,sizeof(line),"Write over the save in Manual %d?",slot);
    if(drawn_line(line)){AW_SaveMenuKey('y');draw();}
    snprintf(line,sizeof(line),"Saved in Manual %d.",slot);CHECK(drawn_line(line));
    snprintf(line,sizeof(line),"Manual %d: %s",slot,title);CHECK(drawn_line(line));   /* the row shows the new save */
    AW_SaveMenuKey(K_ESCAPE);CHECK(!AW_SaveMenuActive());
}
/* manual slot SLOT loaded from the Load game list, asked about as LABEL, to its spawn: the load ends as in the game,
 * and the character may save again. FAULT (when set): at the yes, OPENS opens of a path holding it fail with a disk
 * error, or (OPENS 0) the block of item rows of its decode is refused once; gone after the yes */
static void loaded(int slot,const char *label,const char *fault,int opens)
{
    char line[48];
    open_at(1,slot);AW_SaveMenuKey(K_ENTER);draw();
    snprintf(line,sizeof(line),"Manual %d: %s",slot,label);CHECK(line_from("Enter / ") && drawn_line(line));
    failed_opens=0;arm_fired=0;
    if(fault && opens){fail_open=fault;fail_opens=opens;}
    else if(fault){arm_path=fault;arm_size=sizeof(aw_item_row_t)*AW_ITEM_BLOCK;arm_realloc=0;armed=0;}
    queued[0]=0;AW_SaveMenuKey('y');
    fail_open=NULL;fail_opens=0;arm_path=NULL;armed=0;
    if(fault)CHECK(opens?failed_opens>0:arm_fired==1);   /* the fault met the load */
    CHECK(!strcmp(queued,"map seyda\n") && !AW_SaveMenuActive());
    AW_SaveSpawn();CHECK(AW_SaveAllowed());
}
/* round 4: the save written after a load is the slot's newest. Manual 1's save "Loaded" (generation 110, above every
 * save of the character but Manual 2's) is loaded with Manual 2's a file at generation A and its b file at B ("Above"
 * the higher, "Below" the other; DAGGER the file whose save carries an iron dagger, its decode taking a block of item
 * rows: 0 the a file, 1 the b file) and, at the yes, that block refused once in the load's look over the character's
 * saves. The fault gone and the load ended, Manual 2 is saved with a title of its own at another place, then again:
 * each save is the slot's newest, the one its row and its question name, it loads at its place, and the second keeps
 * the first in the other file. Before: the load kept a number below the save it could not read, the save went to the
 * other file under it and read back fine, Manual 2 still loaded the older save, and the second save wrote over the
 * first. */
static void newest_after_fault(uint32_t a,uint32_t b,int dagger)
{
    aw_save_t save;aw_save_head_t h;vec3_t place={321,-45,12},away={-80,640,4};
    const char *fault=dagger?"/m02b.aws":"/m02a.aws";
    save=base_save(110,"seyda","Loaded",2,9);put_save("m01a.aws",&save);
    save=base_save(108,"seyda","Older",2,9);put_save("m01b.aws",&save);
    save=dagger?base_save(a,"seyda",a>b?"Above":"Below",2,9):dagger_save(a,"seyda",a>b?"Above":"Below",0);
    put_save("m02a.aws",&save);AW_SaveRelease(&save);
    save=dagger?dagger_save(b,"seyda",b>a?"Above":"Below",0):base_save(b,"seyda",b>a?"Above":"Below",2,9);
    put_save("m02b.aws",&save);AW_SaveRelease(&save);
    loaded(1,"Loaded",fault,0);
    VectorCopy(place,player.v.origin);
    save_titled(2,"Saved after the load");
    memset(&h,0,sizeof(h));
    CHECK(AW_SaveSlotCheck(2,2,&h)==AW_SLOT_OK && !strcmp(h.label,"Saved after the load"));
    CHECK(h.sequence>(a>b?a:b));
    fprintf(stderr,"Manual 2 after a %lu, b %lu: generation %lu\n",(unsigned long)a,(unsigned long)b,(unsigned long)h.sequence);
    /* it loads, at the place it was saved */
    VectorCopy(away,player.v.origin);
    loaded(2,"Saved after the load",NULL,0);
    CHECK(VectorCompare(player.v.origin,place));
    /* and the next save keeps it */
    save_titled(2,"Saved again");
    CHECK(AW_SaveSlotCheck(2,2,&h)==AW_SLOT_OK && !strcmp(h.label,"Saved again"));
    CHECK((file_holds("m02a.aws","Saved after the load") && file_holds("m02b.aws","Saved again")) ||
          (file_holds("m02b.aws","Saved after the load") && file_holds("m02a.aws","Saved again")));
}
int main(int argc,char **argv)
{
    aw_save_t save,titled;char path[MAX_OSPATH*3],label[32];unsigned char content[32];int i;
    (void)argv;assert(argc==1);assert(getcwd(com_gamedir,sizeof(com_gamedir)));
    for(i=0;i<256;i++)keyshift[i]=i>='a' && i<='z'?i-'a'+'A':i;
    snprintf(path,sizeof(path),"%s/saves",com_gamedir);make_dir(path);
    snprintf(path,sizeof(path),"%s/saves/p00000002",com_gamedir);make_dir(path);
    memset(content,0x42,sizeof(content));
    snprintf(path,sizeof(path),"%s/save-content.bin",com_gamedir);write_bytes(path,content,sizeof(content));
    snprintf(path,sizeof(path),"%s/saves/p00000002/name.txt",com_gamedir);write_bytes(path,"Hors",4);
    assert(AW_CharacterLoad());
    /* the saves of a build before the titles: the quicksave in Seyda Neen, Manual 2 outdoors in the Molag Amur, an
     * autosave */
    save=base_save(1,"seyda","Quicksave",2,9);put_save("m00a.aws",&save);
    save=base_save(2,"vf0001","Manual 2",4,23);save.character.level=3;put_save("m02a.aws",&save);
    save=base_save(3,"seyda","Autosave 1",5,6);put_save("a01a.aws",&save);
    /* a title costs no byte: the save is as long with a title as with the slot's name */
    titled=base_save(1,"seyda","Before the talk with Caius",2,9);save=base_save(1,"seyda","Manual 1",2,9);
    CHECK(saved_size(&titled)==saved_size(&save));
    /* the game: Hors in Seyda Neen, 18 Last Seed 9 a.m. */
    save=base_save(1,"seyda","Quicksave",2,9);
    AW_SaveSnapshotRestore(&save);AW_SaveInit();
    sv.active=true;sv.num_edicts=1;strcpy(sv.name,"seyda");
    svs.maxclients=1;svs.clients=&client;client.edict=&player;
    cls.state=ca_connected;cls.signon=SIGNONS;
    player.v.health=42;player.v.movetype=MOVETYPE_WALK;player.v.flags=FL_ONGROUND;player.v.watertype=CONTENTS_EMPTY;
    assert(AW_SaveAllowed());

    /* the save list opens reading each file's head only, never a whole save (before: every file read whole and
     * decoded, up to a megabyte a slot in a long game) */
    asked=0;counting=1;assert(AW_SaveMenuOpen(0));counting=0;
    fprintf(stderr,"save list open: %lu bytes asked of the disk\n",asked);
    /* every row: its slot and title, else Empty; under it the character and level, the place and the time */
    draw();
    CHECK(drawn_line("Quicksave: Hors, Seyda Neen, 18 Last Seed 9 a.m."));
    CHECK(drawn_line("Hors, level 1, Seyda Neen, 18 Last Seed 9 a.m."));
    CHECK(drawn_line("Manual 1: Empty"));
    CHECK(drawn_line("Manual 2: Hors, Molag Amur Region, 20 Last Seed 11 p.m."));   /* outdoors: the region */
    CHECK(drawn_line("Hors, level 3, Molag Amur Region, 20 Last Seed 11 p.m."));
    CHECK(drawn_line("Manual 3: Empty") && drawn_line("Manual 4: Empty"));
    CHECK(!line_from("Autosave"));   /* the save list holds the quicksave and the manual slots */
    /* the selected row's details on the info line */
    CHECK(drawn_line("Quicksave: Hors, level 1, health 42 of 50, day 3"));
    /* at most the head of each generation's file of the five slots (2,936 bytes each), the content's fingerprint and
     * the character's name.txt */
    CHECK(asked>0 && asked<=5UL*2*2936+64);

    /* a manual save asks for its title: offered as the game now ("character, place, time"); the first key typed
     * replaces the offer, w a s d are letters there, Shift gives capitals */
    AW_SaveMenuKey(K_DOWNARROW);AW_SaveMenuKey(K_ENTER);draw();
    CHECK(drawn_line("Manual 1: Hors, Seyda Neen, 18 Last Seed 9 a.m._"));
    type_text("Before the talk with Caius");draw();
    CHECK(drawn_line("Manual 1: Before the talk with Caius_"));
    AW_SaveMenuKey(K_ENTER);
    /* the list right after the save shows it, the row kept on it */
    draw();
    CHECK(drawn_line("Manual 1: Before the talk with Caius"));
    CHECK(drawn_line("Saved in Manual 1."));
    file_label(1,label);CHECK(!strcmp(label,"Before the talk with Caius"));
    /* the same save written over: its own title offered; the first Backspace clears it; the slot holds a save, so
     * the list asks first, naming the slot and showing the new title */
    AW_SaveMenuKey(K_ENTER);draw();
    CHECK(drawn_line("Manual 1: Before the talk with Caius_"));
    AW_SaveMenuKey(K_BACKSPACE);draw();CHECK(drawn_line("Manual 1: _"));
    type_text("Sword of Tharn");AW_SaveMenuKey(K_BACKSPACE);type_text("n!");
    AW_SaveMenuKey(K_ENTER);draw();
    CHECK(drawn_line("Write over the save in Manual 1?"));
    CHECK(drawn_line("Manual 1: Sword of Tharn!"));
    AW_SaveMenuKey(K_ESCAPE);draw();CHECK(drawn_line("Manual 1: Sword of Tharn!_"));   /* back to the title */
    AW_SaveMenuKey(K_ENTER);AW_SaveMenuKey('y');draw();
    CHECK(drawn_line("Manual 1: Sword of Tharn!") && drawn_line("Saved in Manual 1."));
    file_label(1,label);CHECK(!strcmp(label,"Sword of Tharn!"));
    /* the offer left as it is: no title is written, the list shows the default made from the save's head */
    AW_SaveMenuKey(K_DOWNARROW);AW_SaveMenuKey(K_DOWNARROW);AW_SaveMenuKey(K_ENTER);AW_SaveMenuKey(K_ENTER);draw();
    CHECK(drawn_line("Manual 3: Hors, Seyda Neen, 18 Last Seed 9 a.m."));
    file_label(3,label);CHECK(!strcmp(label,"Manual 3"));
    /* at most 29 characters: the label's last two bytes are the save's debug-use mark */
    AW_SaveMenuKey(K_ENTER);type_text("A title that goes on and on and on");draw();
    CHECK(drawn_line("Manual 3: A title that goes on and on a_"));
    AW_SaveMenuKey(K_ENTER);AW_SaveMenuKey(K_ENTER);   /* the slot holds the save just made: asked, then yes */
    file_label(3,label);CHECK(!strcmp(label,"A title that goes on and on a"));
    /* Esc in the title field goes back to the list and writes nothing */
    AW_SaveMenuKey(K_DOWNARROW);AW_SaveMenuKey(K_ENTER);type_text("Never written");AW_SaveMenuKey(K_ESCAPE);draw();
    CHECK(drawn_line("Manual 4: Empty"));
    AW_SaveMenuKey(K_ESCAPE);CHECK(!AW_SaveMenuActive());

    /* a save asked for inside a script step is written when the step ends, with the title it was given */
    aw_save_busy=AW_SaveAllowed;   /* any step "running" */
    assert(AW_SaveMenuOpen(0));for(i=0;i<4;i++)AW_SaveMenuKey(K_DOWNARROW);
    AW_SaveMenuKey(K_ENTER);type_text("Queued in a step");AW_SaveMenuKey(K_ENTER);
    CHECK(!AW_SaveMenuActive());
    aw_save_busy=NULL;AW_SaveTick();
    file_label(4,label);CHECK(!strcmp(label,"Queued in a step"));

    /* the Load game list: the same rows, the autosaves too */
    assert(AW_SaveMenuOpen(1));draw();
    CHECK(drawn_line("Load game: Hors"));
    CHECK(drawn_line("Quicksave: Hors, Seyda Neen, 18 Last Seed 9 a.m."));
    CHECK(drawn_line("Manual 1: Sword of Tharn!"));
    CHECK(drawn_line("Manual 2: Hors, Molag Amur Region, 20 Last Seed 11 p.m."));
    CHECK(drawn_line("Manual 3: A title that goes on and on a"));
    CHECK(drawn_line("Manual 4: Queued in a step"));
    for(i=0;i<5;i++)AW_SaveMenuKey(K_DOWNARROW);
    draw();
    CHECK(drawn_line("Autosave 1: Hors, Seyda Neen, 21 Last Seed 6 a.m."));
    CHECK(drawn_line("Autosave 2: Empty"));
    /* a damaged file says why */
    snprintf(path,sizeof(path),"%s/saves/p00000002/a02a.aws",com_gamedir);write_bytes(path,"AWS4 not a save",15);
    assert(AW_SaveMenuOpen(1));for(i=0;i<6;i++)AW_SaveMenuKey(K_DOWNARROW);draw();
    CHECK(drawn_line("Autosave 2 (unreadable)"));
    AW_SaveMenuKey(K_ESCAPE);

    /* SAVE-SLOT-TITLES-SHOWN-77 round 2. An occupied slot whose head could not be read when the list opened is never
     * taken as free: no memory for the head's 2,936 bytes (before: "unreadable", and written over unasked) */
    keep(&keep_a,"m01a.aws");keep(&keep_b,"m01b.aws");CHECK(keep_a.n>0 && keep_b.n>0);
    fail_heads=1000;open_at(0,1);fail_heads=0;CHECK(failed_heads>0);draw();
    CHECK(drawn_line("Manual 1 (could not be read)"));
    CHECK(drawn_line("Manual 1: could not be read now; it may hold a save."));
    AW_SaveMenuKey(K_ENTER);type_text("Over it unasked");AW_SaveMenuKey(K_ENTER);draw();
    CHECK(drawn_line("Manual 1 could not be read. Write over it?"));
    CHECK(drawn_line("Manual 1: Over it unasked"));
    CHECK(unchanged(&keep_a) && unchanged(&keep_b));   /* nothing written before the yes */
    AW_SaveMenuKey(K_ESCAPE);draw();CHECK(drawn_line("Manual 1: Over it unasked_"));   /* the title again */
    AW_SaveMenuKey(K_ESCAPE);AW_SaveMenuKey(K_ESCAPE);CHECK(!AW_SaveMenuActive());
    CHECK(unchanged(&keep_a) && unchanged(&keep_b));
    /* ... a disk error opening its files (before: "Empty", and written over unasked) */
    fail_open="/m01";fail_opens=1000;failed_opens=0;open_at(0,1);fail_opens=0;CHECK(failed_opens>0);draw();
    CHECK(drawn_line("Manual 1 (could not be read)"));
    AW_SaveMenuKey(K_ENTER);AW_SaveMenuKey(K_ENTER);draw();   /* the offer as it is */
    CHECK(drawn_line("Manual 1 could not be read. Write over it?"));
    AW_SaveMenuKey(K_ESCAPE);AW_SaveMenuKey(K_ESCAPE);AW_SaveMenuKey(K_ESCAPE);CHECK(!AW_SaveMenuActive());
    CHECK(unchanged(&keep_a) && unchanged(&keep_b));
    /* ... and at the yes the writer reads the slot again: a file it cannot read then is never written over (the b file
     * holds Manual 1's newest save; before, the write went into it) */
    file_label(1,label);CHECK(!strcmp(label,"Sword of Tharn!"));
    open_at(0,1);AW_SaveMenuKey(K_ENTER);AW_SaveMenuKey(K_BACKSPACE);type_text("Not over it");AW_SaveMenuKey(K_ENTER);draw();
    CHECK(drawn_line("Write over the save in Manual 1?"));
    fail_open="/m01b.aws";fail_opens=1;failed_opens=0;AW_SaveMenuKey('y');fail_opens=0;CHECK(failed_opens==1);draw();
    CHECK(drawn_line("Unable to complete. Previous saves retained."));
    CHECK(unchanged(&keep_a) && unchanged(&keep_b));
    file_label(1,label);CHECK(!strcmp(label,"Sword of Tharn!"));
    AW_SaveMenuKey(K_ESCAPE);

    /* a slot whose only file has a good head over a damaged body: the list shows its head and asks; the yes writes the
     * other file, the damaged one kept (before: written over it) */
    save=long_save(2,"seyda","Manual 2");put_damaged("m02a.aws",&save);
    keep(&keep_a,"m02a.aws");keep(&keep_b,"m02b.aws");CHECK(keep_a.n>2936 && keep_b.n<0);
    open_at(0,2);draw();CHECK(drawn_line("Manual 2: Hors, Seyda Neen, 18 Last Seed 9 a.m."));
    AW_SaveMenuKey(K_ENTER);type_text("Kept apart");AW_SaveMenuKey(K_ENTER);draw();
    CHECK(drawn_line("Write over the save in Manual 2?"));
    CHECK(unchanged(&keep_a) && unchanged(&keep_b));
    AW_SaveMenuKey('y');draw();
    CHECK(drawn_line("Saved in Manual 2.") && drawn_line("Manual 2: Kept apart"));
    CHECK(unchanged(&keep_a));
    file_label(2,label);CHECK(!strcmp(label,"Kept apart"));   /* the b file, read whole */
    AW_SaveMenuKey(K_ESCAPE);
    /* a slot whose two files are both damaged: asked about as a damaged save; Esc keeps both */
    snprintf(path,sizeof(path),"%s/saves/p00000002/m03a.aws",com_gamedir);write_bytes(path,"AWS4 not a save",15);
    snprintf(path,sizeof(path),"%s/saves/p00000002/m03b.aws",com_gamedir);write_bytes(path,"AWS4 damaged too",16);
    keep(&keep_a,"m03a.aws");keep(&keep_b,"m03b.aws");
    open_at(0,3);draw();CHECK(drawn_line("Manual 3 (unreadable)"));
    AW_SaveMenuKey(K_ENTER);type_text("Over both");AW_SaveMenuKey(K_ENTER);draw();
    CHECK(drawn_line("Write over the damaged save in Manual 3?"));
    AW_SaveMenuKey(K_ESCAPE);AW_SaveMenuKey(K_ESCAPE);AW_SaveMenuKey(K_ESCAPE);CHECK(!AW_SaveMenuActive());
    CHECK(unchanged(&keep_a) && unchanged(&keep_b));
    /* a slot whose one file is damaged and whose other is not there: asked; Esc keeps it; the yes writes the file that
     * was not there */
    snprintf(path,sizeof(path),"%s/saves/p00000002/m04a.aws",com_gamedir);write_bytes(path,"AWS4 not a save",15);
    keep(&keep_a,"m04a.aws");keep(&keep_b,"m04b.aws");CHECK(keep_b.n<0);
    open_at(0,4);draw();CHECK(drawn_line("Manual 4 (unreadable)"));
    AW_SaveMenuKey(K_ENTER);type_text("Beside it");AW_SaveMenuKey(K_ENTER);draw();
    CHECK(drawn_line("Write over the damaged save in Manual 4?"));
    AW_SaveMenuKey(K_ESCAPE);AW_SaveMenuKey(K_ESCAPE);CHECK(unchanged(&keep_a) && unchanged(&keep_b));
    AW_SaveMenuKey(K_ENTER);type_text("Beside it");AW_SaveMenuKey(K_ENTER);AW_SaveMenuKey('y');draw();
    CHECK(drawn_line("Manual 4: Beside it") && unchanged(&keep_a));
    file_label(4,label);CHECK(!strcmp(label,"Beside it"));
    AW_SaveMenuKey(K_ESCAPE);

    /* another slot's name typed as a title is a title like any other: shown at the question and after the save (before:
     * the question showed it, the list then the default) */
    open_at(0,1);AW_SaveMenuKey(K_ENTER);AW_SaveMenuKey(K_BACKSPACE);type_text("Quicksave");AW_SaveMenuKey(K_ENTER);draw();
    CHECK(drawn_line("Write over the save in Manual 1?") && drawn_line("Manual 1: Quicksave"));
    AW_SaveMenuKey('y');draw();
    CHECK(drawn_line("Saved in Manual 1.") && drawn_line("Manual 1: Quicksave"));
    file_label(1,label);CHECK(!strcmp(label,"Quicksave"));
    AW_SaveMenuKey(K_ESCAPE);open_at(0,1);draw();CHECK(drawn_line("Manual 1: Quicksave"));   /* read again: the same */
    /* the slot's own name cannot be told from no title: the field says it is kept as none, and the question and the
     * list show the default, as the save will */
    AW_SaveMenuKey(K_ENTER);AW_SaveMenuKey(K_BACKSPACE);type_text("Manual 1");draw();
    CHECK(drawn_line("Manual 1: Manual 1_"));
    CHECK(drawn_line("\"Manual 1\" is this slot's own name: kept as no title."));
    AW_SaveMenuKey(K_ENTER);draw();
    CHECK(drawn_line("Write over the save in Manual 1?") && drawn_line("Manual 1: Hors, Seyda Neen, 18 Last Seed 9 a.m."));
    CHECK(drawn_line("\"Manual 1\" is this slot's own name: kept as no title."));
    AW_SaveMenuKey('y');draw();
    CHECK(drawn_line("Manual 1: Hors, Seyda Neen, 18 Last Seed 9 a.m."));
    file_label(1,label);CHECK(!strcmp(label,"Manual 1"));
    AW_SaveMenuKey(K_ESCAPE);

    /* a head's values are the codec's ranges before anything draws them (header-only fixtures). A day past the ones
     * the clock keeps: no date and no day (before: the date's sums overflowed) */
    save=base_save(40,"seyda","Autosave 3",2,9);put_save("a03a.aws",&save);patch_value("a03a.aws","amiwind:clock:days",2147483647);
    /* a health that is not a number: not a save's head (before: turned into a whole number) */
    save=base_save(41,"seyda","Autosave 4",2,9);put_save("a04a.aws",&save);patch_f32("a04a.aws",692,0.0f/0.0f);
    /* a place past the codec's range: not a save's head (before: drawn, the region of it) */
    save=base_save(42,"vf0001","Autosave 5",2,9);put_save("a05a.aws",&save);patch_f32("a05a.aws",132,2000000.0f);
    open_at(1,7);draw();
    CHECK(drawn_line("Autosave 3: Hors, Seyda Neen") && drawn_line("Hors, level 1, Seyda Neen"));
    CHECK(drawn_line("Autosave 3: Hors, level 1, health 42 of 50"));   /* no day */
    CHECK(drawn_line("Autosave 4 (unreadable)") && drawn_line("Autosave 5 (unreadable)"));
    AW_SaveMenuKey(K_ESCAPE);

    /* the writer never picks a file when it could not read the other: Manual 3's a file damaged, its b file the only
     * good save, carrying an item. On the writer's pass the a file's open fails (a disk error) and the b file's
     * first item block cannot be had (no memory): neither loads, neither is missing, one was not read. Nothing is
     * written (before: the b file was opened for writing; its write cut short here, the slot's one save was lost) */
    snprintf(path,sizeof(path),"%s/saves/p00000002/m03a.aws",com_gamedir);write_bytes(path,"AWS4 not a save",15);
    save=base_save(50,"vf0001","One item",4,23);
    CHECK(AW_ItemAppend(&save.state,"iron dagger",1));put_save("m03b.aws",&save);AW_SaveRelease(&save);
    keep(&keep_a,"m03a.aws");keep(&keep_b,"m03b.aws");
    open_at(0,3);draw();CHECK(drawn_line("Manual 3: One item"));
    AW_SaveMenuKey(K_ENTER);AW_SaveMenuKey(K_ENTER);draw();CHECK(drawn_line("Write over the save in Manual 3?"));
    fail_open="/m03a.aws";fail_opens=1;failed_opens=0;
    arm_path="/m03b.aws";arm_size=sizeof(aw_item_row_t)*AW_ITEM_BLOCK;arm_fired=0;   /* aw_state.c rows_room's block */
    watch="/m03";watched_writes=0;watched_name[0]=0;
    AW_SaveMenuKey('y');
    fail_opens=0;arm_path=NULL;armed=0;watch=NULL;watched=NULL;
    CHECK(failed_opens==1 && arm_fired==1);   /* both faults met the writer's own read */
    if(watched_writes)fprintf(stderr,"written over: %s\n",watched_name);
    CHECK(!watched_writes);
    CHECK(unchanged(&keep_b) && unchanged(&keep_a));
    draw();CHECK(drawn_line("Unable to complete. Previous saves retained."));
    AW_SaveMenuKey(K_ESCAPE);

    /* round 3: one allocation of a decode that fails is a file not read, never a damaged one. Manual 4's a file is the
     * slot's only good save (one iron dagger), its b file a good head over a damaged body, both open. Only the a file's
     * first item block cannot be had (aw_state.c rows_room): nothing is written (before: the refusal read as damage,
     * both files looked damaged, and the a file, the only save, was opened for writing) */
    save=dagger_save(61,"vf0001","Only one",0);put_save("m04a.aws",&save);AW_SaveRelease(&save);
    save=long_save(60,"seyda","Damaged");put_damaged("m04b.aws",&save);
    no_write_at_fault(4,"/m04a.aws",sizeof(aw_item_row_t)*AW_ITEM_BLOCK,0);
    loads_whole(4,0,"Only one");   /* the fault gone: the load's own check takes it (and the list loads it below) */
    /* the other way round: Manual 2's b file the only good save, its a file damaged (before: the a file was opened for
     * writing as the damaged one, the b file's refusal read as damage too) */
    save=long_save(62,"seyda","Damaged");put_damaged("m02a.aws",&save);
    save=dagger_save(63,"vf0001","Only one",0);put_save("m02b.aws",&save);AW_SaveRelease(&save);
    no_write_at_fault(2,"/m02b.aws",sizeof(aw_item_row_t)*AW_ITEM_BLOCK,0);
    loads_whole(2,1,"Only one");
    /* a healthy older save beside the newest, whose item block cannot be had: the newest is never written over, in
     * either file (before: it was taken as damaged and written over, the older one kept) */
    save=base_save(64,"seyda","Older",2,9);put_save("m02a.aws",&save);
    save=dagger_save(65,"vf0001","Newest",0);put_save("m02b.aws",&save);AW_SaveRelease(&save);
    no_write_at_fault(2,"/m02b.aws",sizeof(aw_item_row_t)*AW_ITEM_BLOCK,0);
    loads_whole(2,1,"Newest");
    save=dagger_save(67,"vf0001","Newest",0);put_save("m02a.aws",&save);AW_SaveRelease(&save);
    save=base_save(66,"seyda","Older",2,9);put_save("m02b.aws",&save);
    no_write_at_fault(2,"/m02a.aws",sizeof(aw_item_row_t)*AW_ITEM_BLOCK,0);
    loads_whole(2,0,"Newest");
    /* the item table's name pool (aw_state.c names_room's first 512 bytes) and its instances (inst_room's first 8),
     * the same: the a file the only good save, the b file damaged */
    save=dagger_save(68,"vf0001","Only one",0);put_save("m02a.aws",&save);AW_SaveRelease(&save);
    save=long_save(60,"seyda","Damaged");put_damaged("m02b.aws",&save);
    no_write_at_fault(2,"/m02a.aws",512,0);
    loads_whole(2,0,"Only one");
    save=dagger_save(69,"vf0001","Its own copy",1);put_save("m02a.aws",&save);AW_SaveRelease(&save);
    no_write_at_fault(2,"/m02a.aws",sizeof(aw_item_inst_t)*8,1);
    loads_whole(2,0,"Its own copy");

    /* round 3: the save list reads the running character's own slots, whatever the folder listing gives. Manual 1
     * holds two titled saves and the quicksave two saves; the listing fails once (a disk error): the rows are this
     * character's and an occupied slot asks first (before: every row read Empty, and Enter wrote over Manual 1 or the
     * quicksave unasked) */
    save=base_save(72,"seyda","Titled first",2,9);put_save("m01a.aws",&save);
    save=base_save(73,"vf0001","Titled second",4,23);put_save("m01b.aws",&save);
    save=base_save(74,"seyda","Quicksave",2,9);put_save("m00a.aws",&save);
    save=base_save(75,"vf0001","Quicksave",4,23);put_save("m00b.aws",&save);
    for(i=0;i<2;i++){
        static kept_t quick_a,quick_b;
        keep(&keep_a,"m01a.aws");keep(&keep_b,"m01b.aws");keep(&quick_a,"m00a.aws");keep(&quick_b,"m00b.aws");
        watch="/saves/p";watched_writes=0;watched_name[0]=0;
        /* the first time the listing fails; the second, 32 other characters come before this one in it, their Manual
         * 1 empty (before: the rows were the first listed character's, and the save went into this one's) */
        if(i){
            char crowd[MAX_OSPATH*3];int k;
            for(k=3;k<35;k++){snprintf(crowd,sizeof(crowd),"%s/saves/p%08x",com_gamedir,k);make_dir(crowd);}
        }
        fail_listing=!i;crowded=i;open_at(0,1);fail_listing=crowded=0;draw();
        CHECK(drawn_line("Manual 1: Titled second") && line_from("Quicksave: Hors"));
        AW_SaveMenuKey(K_ENTER);AW_SaveMenuKey(K_ENTER);draw();
        CHECK(drawn_line("Write over the save in Manual 1?"));
        AW_SaveMenuKey(K_ESCAPE);AW_SaveMenuKey(K_ESCAPE);AW_SaveMenuKey(K_ESCAPE);
        fail_listing=!i;crowded=i;open_at(0,0);fail_listing=crowded=0;AW_SaveMenuKey(K_ENTER);draw();
        CHECK(drawn_line("Write over the save in Quicksave?"));
        AW_SaveMenuKey(K_ESCAPE);AW_SaveMenuKey(K_ESCAPE);
        if(watched_writes)fprintf(stderr,"written over: %s\n",watched_name);
        watch=NULL;watched=NULL;
        CHECK(!watched_writes);
        CHECK(unchanged(&keep_a) && unchanged(&keep_b) && unchanged(&quick_a) && unchanged(&quick_b));
    }
    /* the crowd named as no character's folder again, for the load lists below */
    for(i=3;i<35;i++){
        char from[MAX_OSPATH*3],to[MAX_OSPATH*3];
        snprintf(from,sizeof(from),"%s/saves/p%08x",com_gamedir,i);snprintf(to,sizeof(to),"%s/saves/x%08x",com_gamedir,i);
        assert(!rename(from,to));
    }

    /* the faults gone, the b file loads: the load list asks about it and the yes queues its map */
    open_at(1,3);AW_SaveMenuKey(K_ENTER);draw();CHECK(line_from("Enter / ") && drawn_line("Manual 3: One item"));
    queued[0]=0;AW_SaveMenuKey('y');CHECK(!strcmp(queued,"map vf0001\n") && !AW_SaveMenuActive());
    /* and Manual 4's only save, read whole and loaded */
    open_at(1,4);AW_SaveMenuKey(K_ENTER);draw();CHECK(line_from("Enter / ") && drawn_line("Manual 4: Only one"));
    queued[0]=0;AW_SaveMenuKey('y');CHECK(!strcmp(queued,"map vf0001\n") && !AW_SaveMenuActive());

    /* the load question names the save that loads. Autosave 6: "Before" (generation 7, the a file) and "After"
     * (generation 8, the b file) whose body past the head is damaged: the list shows the newest head, the question the
     * save the load takes and why (before: it asked about "After" and loaded "Before") */
    save=long_save(7,"seyda","Before");put_save("a06a.aws",&save);
    save=long_save(8,"vf0001","After");put_damaged("a06b.aws",&save);
    open_at(1,10);draw();CHECK(drawn_line("Autosave 6: After"));
    AW_SaveMenuKey(K_ENTER);draw();
    CHECK(line_from("Enter / ") && drawn_line("Autosave 6: Before"));
    CHECK(drawn_line("The newest save here cannot be read; this is the one that loads."));
    queued[0]=0;AW_SaveMenuKey('y');CHECK(!strcmp(queued,"map seyda\n") && !AW_SaveMenuActive());
    /* the same question, then the newer file written again whole between it and the yes ("Later", generation 9):
     * nothing is loaded unasked; asked again about the one that loads now */
    open_at(1,10);AW_SaveMenuKey(K_ENTER);draw();CHECK(drawn_line("Autosave 6: Before"));
    save=long_save(9,"vf0001","Later");put_save("a06b.aws",&save);
    queued[0]=0;AW_SaveMenuKey('y');draw();
    CHECK(!queued[0] && AW_SaveMenuActive());
    CHECK(line_from("Enter / ") && drawn_line("Autosave 6: Later"));
    CHECK(drawn_line("The save here changed since; this is the one that loads now."));
    AW_SaveMenuKey('y');CHECK(!strcmp(queued,"map vf0001\n") && !AW_SaveMenuActive());
    /* both damaged past their heads: no question; the row and the line say why */
    save=long_save(10,"seyda","Before");put_damaged("a07a.aws",&save);
    save=long_save(11,"vf0001","After");put_damaged("a07b.aws",&save);
    open_at(1,11);draw();CHECK(drawn_line("Autosave 7: After"));
    queued[0]=0;AW_SaveMenuKey(K_ENTER);draw();
    CHECK(!line_from("Enter / ") && drawn_line("Autosave 7 (unreadable)"));
    CHECK(drawn_line("Autosave 7: this save cannot be read (damaged or another format)."));
    AW_SaveMenuKey('y');CHECK(!queued[0] && AW_SaveMenuActive());
    AW_SaveMenuKey(K_ESCAPE);
    /* a row whose head was not read when the list opened (no memory for it) is read whole when chosen */
    fail_heads=1000;open_at(1,10);fail_heads=0;draw();CHECK(drawn_line("Autosave 6 (could not be read)"));
    AW_SaveMenuKey(K_ENTER);draw();CHECK(line_from("Enter / ") && drawn_line("Autosave 6: Later"));
    AW_SaveMenuKey(K_ESCAPE);AW_SaveMenuKey(K_ESCAPE);

    /* round 3: the load runs only the save the question named, compared on the bytes the load itself decodes.
     * Autosave 8: asked about "Chosen"; at the yes, between the load's check and its own read, the file is written
     * again with another good save, a later one: nothing loads and no map is queued until it is asked about and a
     * second yes given (before: the load took it, unasked) */
    save=base_save(80,"seyda","Chosen",2,9);put_save("a08a.aws",&save);
    {
        static unsigned char later_bytes[AW_SAVE_BYTES];aw_save_t later=base_save(85,"vf0001","Swapped in",4,23);
        int n=AW_SaveEncode(later_bytes,sizeof(later_bytes),&later);
        CHECK(n>0);
        open_at(1,12);AW_SaveMenuKey(K_ENTER);draw();CHECK(line_from("Enter / ") && drawn_line("Autosave 8: Chosen"));
        swap_path="/a08a.aws";swap_at=2;swap_seen=0;swapped=0;swap_bytes=later_bytes;swap_size=(size_t)n;
        queued[0]=0;AW_SaveMenuKey('y');swap_path=NULL;
        CHECK(swapped==1);   /* the second read of the yes (the first is its check) found the other save */
        draw();CHECK(!queued[0] && AW_SaveMenuActive());
        CHECK(line_from("Enter / ") && drawn_line("Autosave 8: Swapped in"));
        CHECK(drawn_line("The save here changed since; this is the one that loads now."));
        AW_SaveMenuKey('y');CHECK(!strcmp(queued,"map vf0001\n") && !AW_SaveMenuActive());
    }
    /* Autosave 9: asked about "First"; before the yes its file is written again with another save of the same file,
     * character and generation number, "Second" in another place: asked about again (before: the file and the
     * number matched, and the load took "Second" unasked) */
    save=base_save(90,"seyda","First",2,9);put_save("a09a.aws",&save);
    open_at(1,13);AW_SaveMenuKey(K_ENTER);draw();CHECK(line_from("Enter / ") && drawn_line("Autosave 9: First"));
    save=base_save(90,"vf0001","Second",4,23);put_save("a09a.aws",&save);
    queued[0]=0;AW_SaveMenuKey('y');draw();
    CHECK(!queued[0] && AW_SaveMenuActive());
    CHECK(line_from("Enter / ") && drawn_line("Autosave 9: Second"));
    CHECK(drawn_line("The save here changed since; this is the one that loads now."));
    AW_SaveMenuKey('y');CHECK(!strcmp(queued,"map vf0001\n") && !AW_SaveMenuActive());

    /* round 4: the save after a load is the slot's newest, whichever file of the slot the load could not read whole
     * (newest_after_fault): the newer save in the b file, then in the a file, then the slot's newest at the very
     * number the save takes, in the a file (before: the same number in the b file lost to it) and in the b file */
    newest_after_fault(109,200,1);
    newest_after_fault(200,109,0);
    newest_after_fault(111,109,0);
    newest_after_fault(109,111,1);
    /* ... and when that file could not be read even so (its read and its second read both met a disk error), the load
     * goes on and the next save reads the character's files again before it is numbered. Round 5: Manual 3 empty, and
     * at that save Manual 2's b file not read again either (both its reads failing once more): the save is refused and
     * nothing is opened for writing (before: Manual 3 was saved at 111, under Manual 2's 200, and the character's
     * latest save, the one a death's "load your last save" and the autosave recovery take, was still Manual 2's); the
     * files read again, the same save is numbered above Manual 2's newest (201) and is the character's latest */
    {
        aw_save_head_t h;
        save=base_save(110,"seyda","Loaded",2,9);put_save("m01a.aws",&save);
        save=base_save(108,"seyda","Older",2,9);put_save("m01b.aws",&save);
        save=base_save(109,"seyda","Below",2,9);put_save("m02a.aws",&save);
        save=base_save(200,"seyda","Above",2,9);put_save("m02b.aws",&save);
        move_aside("m03a.aws","x03a.aws");move_aside("m03b.aws","x03b.aws");
        loaded(1,"Loaded","/m02b.aws",2);
        open_at(0,3);AW_SaveMenuKey(K_ENTER);type_text("Elsewhere");
        fail_open="/m02b.aws";fail_opens=2;failed_opens=0;watch="/m03";watch_whole=1;watched_writes=0;watched_name[0]=0;
        AW_SaveMenuKey(K_ENTER);
        fail_open=NULL;fail_opens=0;watch=NULL;watched=NULL;watch_whole=0;
        if(watched_writes)fprintf(stderr,"written: %s\n",watched_name);
        CHECK(failed_opens==2 && !watched_writes);
        draw();CHECK(drawn_line("Unable to complete. Previous saves retained."));
        AW_SaveMenuKey(K_ESCAPE);AW_SaveMenuKey(K_ESCAPE);CHECK(!AW_SaveMenuActive());
        memset(&h,0,sizeof(h));i=AW_SaveSlotCheck(2,3,&h)==AW_SLOT_OK;
        fprintf(stderr,"Manual 3 after a save whose look could not read Manual 2's b file again: %s %lu, latest slot %d\n",
                i?"a save numbered":"no save",(unsigned long)h.sequence,AW_SaveLatest(2,label,sizeof(label)));
        keep(&keep_a,"m03a.aws");keep(&keep_b,"m03b.aws");CHECK(keep_a.n<0 && keep_b.n<0);
        save_titled(3,"Elsewhere");
        memset(&h,0,sizeof(h));
        CHECK(AW_SaveSlotCheck(2,3,&h)==AW_SLOT_OK && !strcmp(h.label,"Elsewhere") && h.sequence==201);
        CHECK(AW_SaveLatest(2,label,sizeof(label))==3);
        fprintf(stderr,"Manual 3 after a load that could not read Manual 2's b file: generation %lu\n",
                (unsigned long)h.sequence);
    }
    /* the writer's own read, Manual 4 with no a file and its b file "Far above" (generation 300, an iron dagger): the
     * b file's block of item rows refused at the yes, the save goes to the a file numbered above its head's (before:
     * under it, and Manual 4 loaded "Far above"); then the b file's read and its head's both failing: refused, nothing
     * written (before: the a file written, its number not known to be the newest) */
    {
        aw_save_head_t h;
        move_aside("m04a.aws","x04a.aws");
        save=dagger_save(300,"seyda","Far above",0);put_save("m04b.aws",&save);AW_SaveRelease(&save);
        open_at(0,4);AW_SaveMenuKey(K_ENTER);type_text("Beside it");AW_SaveMenuKey(K_ENTER);draw();
        CHECK(drawn_line("Write over the save in Manual 4?"));
        arm_path="/m04b.aws";arm_size=sizeof(aw_item_row_t)*AW_ITEM_BLOCK;arm_realloc=0;armed=0;arm_fired=0;
        AW_SaveMenuKey('y');arm_path=NULL;armed=0;
        CHECK(arm_fired==1);
        draw();CHECK(drawn_line("Saved in Manual 4."));AW_SaveMenuKey(K_ESCAPE);
        memset(&h,0,sizeof(h));
        CHECK(AW_SaveSlotCheck(2,4,&h)==AW_SLOT_OK && !strcmp(h.label,"Beside it") && h.sequence>300 && !h.generation);
        move_aside("m04a.aws","x04b.aws");
        keep(&keep_a,"m04a.aws");keep(&keep_b,"m04b.aws");CHECK(keep_a.n<0 && keep_b.n>0);
        open_at(0,4);AW_SaveMenuKey(K_ENTER);type_text("Not numbered");AW_SaveMenuKey(K_ENTER);draw();
        CHECK(drawn_line("Write over the save in Manual 4?"));
        fail_open="/m04b.aws";fail_opens=2;failed_opens=0;watch="/m04";watched_writes=0;watched_name[0]=0;
        AW_SaveMenuKey('y');
        fail_open=NULL;fail_opens=0;watch=NULL;watched=NULL;
        if(watched_writes)fprintf(stderr,"written: %s\n",watched_name);
        CHECK(failed_opens==2 && !watched_writes);
        CHECK(unchanged(&keep_a) && unchanged(&keep_b));
        draw();CHECK(drawn_line("Unable to complete. Previous saves retained."));
        AW_SaveMenuKey(K_ESCAPE);AW_SaveMenuKey(K_ESCAPE);CHECK(!AW_SaveMenuActive());
        loads_whole(4,1,"Far above");
    }
    /* round 5: Manual 4's only file holds a save whose number is damaged (its bytes 12 to 15 made FFFFFFFF, then
     * FEFFFFFF, its checksum not changed with them), and its read fails once at a load and once at the save into the
     * slot: its number is never taken (its bytes do not check whole, so it holds no save that loads). The save goes to
     * the a file numbered as the game goes on; with every read well again, a save into an empty slot follows it, the
     * slot is saved again, and again after a load of it, each numbered one above the last (before: FFFFFFFF became the
     * game's number at the load and at the save, the save was refused as all numbers used, and so was every later one;
     * FEFFFFFF had the save written at the last number, which a load of it then kept) */
    {
        static const uint32_t bad[2]={0xffffffffU,0xfffffffeU};aw_save_head_t h;unsigned char b[4];int k;uint32_t at;
        for(k=0;k<2;k++){
            move_aside("m04a.aws",k?"x04d.aws":"x04c.aws");
            save=base_save(300,"seyda","Damaged number",2,9);put_save("m04b.aws",&save);
            b[0]=(unsigned char)bad[k];b[1]=(unsigned char)(bad[k]>>8);
            b[2]=(unsigned char)(bad[k]>>16);b[3]=(unsigned char)(bad[k]>>24);
            patch("m04b.aws",12,b,4);
            loaded(1,"Loaded","/m04b.aws",1);
            open_at(0,4);AW_SaveMenuKey(K_ENTER);type_text("Past it");AW_SaveMenuKey(K_ENTER);draw();
            CHECK(drawn_line("Write over the save in Manual 4?") || drawn_line("Write over the damaged save in Manual 4?"));
            fail_open="/m04b.aws";fail_opens=1;failed_opens=0;
            AW_SaveMenuKey('y');
            fail_open=NULL;fail_opens=0;
            CHECK(failed_opens==1);
            draw();CHECK(drawn_line("Saved in Manual 4."));AW_SaveMenuKey(K_ESCAPE);CHECK(!AW_SaveMenuActive());
            memset(&h,0,sizeof(h));
            CHECK(AW_SaveSlotCheck(2,4,&h)==AW_SLOT_OK && !strcmp(h.label,"Past it") && !h.generation);
            at=h.sequence;
            fprintf(stderr,"Manual 4 beside a number made %08lx: generation %lu\n",(unsigned long)bad[k],(unsigned long)at);
            CHECK(at<0x10000);
            move_aside("m03a.aws",k?"x03e.aws":"x03c.aws");move_aside("m03b.aws",k?"x03f.aws":"x03d.aws");
            save_titled(3,"After it");
            memset(&h,0,sizeof(h));
            CHECK(AW_SaveSlotCheck(2,3,&h)==AW_SLOT_OK && h.sequence==at+1);
            save_titled(4,"Again");
            memset(&h,0,sizeof(h));
            CHECK(AW_SaveSlotCheck(2,4,&h)==AW_SLOT_OK && !strcmp(h.label,"Again") && h.generation==1 && h.sequence==at+2);
            loaded(4,"Again",NULL,0);
            save_titled(3,"After the load");
            memset(&h,0,sizeof(h));
            CHECK(AW_SaveSlotCheck(2,3,&h)==AW_SLOT_OK && h.sequence==at+3);
        }
    }
    /* the first list's two faults at their edges. One allocation of a preview refused, for Manual 1 alone (its head's
     * 2,936 bytes, taken right after the quicksave's files are read): its row says it could not be read, never Empty,
     * and a save there is asked about first, nothing written before the yes (in the first list the row was
     * "unreadable", taken as free, and written over at Enter) */
    keep(&keep_a,"m01a.aws");keep(&keep_b,"m01b.aws");CHECK(keep_a.n>0 && keep_b.n>0);
    arm_path="/m00b.aws";arm_size=2936;arm_realloc=0;armed=0;arm_fired=0;
    open_at(0,1);arm_path=NULL;armed=0;
    CHECK(arm_fired==1);draw();
    CHECK(drawn_line("Manual 1 (could not be read)") && !drawn_line("Manual 1: Empty"));
    AW_SaveMenuKey(K_ENTER);type_text("Over it unasked");AW_SaveMenuKey(K_ENTER);draw();
    CHECK(drawn_line("Manual 1 could not be read. Write over it?"));
    CHECK(unchanged(&keep_a) && unchanged(&keep_b));
    AW_SaveMenuKey(K_ESCAPE);AW_SaveMenuKey(K_ESCAPE);AW_SaveMenuKey(K_ESCAPE);CHECK(!AW_SaveMenuActive());
    CHECK(unchanged(&keep_a) && unchanged(&keep_b));
    /* ... and a newer save whose whole does not decode at the head's edge: changed at the first byte past the head
     * (byte 2,936, which the list's reader takes only to see whether the file goes on), changed at the head's last byte
     * (2,935), and cut right after the head (2,936 bytes, the reader's one byte more finding the end). The list's rows
     * are the heads' preview; whenever one names the newer save, Enter reads the slot whole before anything is asked,
     * and the row and the question are the save that loads, the older one, said so; the yes loads it. With no older
     * save the row says the slot cannot be read and nothing is asked (in the first list the newer one was offered by
     * name and the load took the older) */
    {
        static const char *shown[3];int k,named;
        for(k=0;k<3;k++){
            save=long_save(400+2*k,"seyda","Older one");put_save("a06a.aws",&save);
            save=long_save(401+2*k,"vf0001","Newer damaged");
            if(k<2)put_damaged_at("a06b.aws",&save,k?2935:2936);else put_cut("a06b.aws",&save,2936);
            open_at(1,10);draw();named=drawn_line("Autosave 6: Newer damaged");
            shown[k]=named?"the newer head":drawn_line("Autosave 6: Older one")?"the older save":"neither";
            CHECK(named || drawn_line("Autosave 6: Older one"));
            AW_SaveMenuKey(K_ENTER);draw();
            CHECK(line_from("Enter / ") && drawn_line("Autosave 6: Older one") && !drawn_line("Autosave 6: Newer damaged"));
            CHECK(drawn_line("The newest save here cannot be read; this is the one that loads.")==named);
            queued[0]=0;AW_SaveMenuKey('y');CHECK(!strcmp(queued,"map seyda\n") && !AW_SaveMenuActive());
            AW_SaveSpawn();CHECK(AW_SaveAllowed());
            move_aside("a06a.aws",k==0?"x06a.aws":k==1?"x06b.aws":"x06c.aws");
            open_at(1,10);queued[0]=0;AW_SaveMenuKey(K_ENTER);draw();
            CHECK(!line_from("Enter / ") && drawn_line("Autosave 6 (unreadable)"));
            CHECK(drawn_line("Autosave 6: this save cannot be read (damaged or another format)."));
            AW_SaveMenuKey('y');CHECK(!queued[0] && AW_SaveMenuActive());
            AW_SaveMenuKey(K_ESCAPE);CHECK(!AW_SaveMenuActive());
        }
        printf("at the head's edge the list showed: byte 2936 changed: %s; byte 2935 changed: %s; cut at 2936: %s\n",
               shown[0],shown[1],shown[2]);
    }
    /* round 5: a character whose saves have used every number is still refused. Manual 4's b file holds a save numbered
     * FFFFFFFF, whole, with an iron dagger: loaded, the save after it is refused as all numbers used and nothing is
     * opened for writing; and so after a load of another save at which that file's block of item rows is refused (its
     * number then from its bytes, checked whole) */
    {
        int k;
        move_aside("m03a.aws","x03g.aws");move_aside("m03b.aws","x03h.aws");
        save=dagger_save(0xffffffffU,"seyda","Last number",0);put_save("m04b.aws",&save);AW_SaveRelease(&save);
        loaded(4,"Last number",NULL,0);
        for(k=0;k<2;k++){
            if(k)loaded(1,"Loaded","/m04b.aws",0);
            open_at(0,3);AW_SaveMenuKey(K_ENTER);type_text("Not after the last");
            watch="/m03";watch_whole=1;watched_writes=0;watched_name[0]=0;
            AW_SaveMenuKey(K_ENTER);
            watch=NULL;watched=NULL;watch_whole=0;
            if(watched_writes)fprintf(stderr,"written: %s\n",watched_name);
            CHECK(!watched_writes);
            draw();CHECK(drawn_line("Unable to complete. Previous saves retained."));
            CHECK(strstr(AW_SaveLastOutcome(),"all are used")!=NULL);
            AW_SaveMenuKey(K_ESCAPE);CHECK(!AW_SaveMenuActive());
        }
    }
    puts("the save and load lists show each slot's title, character, level, place and time; a manual save asks for "
         "its title and the list shows it right after the save; the list reads each file's head only; a slot not "
         "read or damaged is asked about and never written over unasked; the load question names the save that loads");
    return 0;
}
