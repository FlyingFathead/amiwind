/* SPDX-License-Identifier: GPL-2.0-or-later
 * SAVE-SLOT-TITLES-SHOWN-77: the Save game and Load game lists, driven through the menu's own keys and drawn, with the
 * real save writer and reader (aw_save.c, aw_save_codec.c) on real files: every row shows its slot and its title (or
 * "Empty") and the character, level, place and game time; a manual save asks for a title and the list shows it right
 * after the save; an older save without a title shows the default made from its own head; the list reads each file's
 * head only. Only the menu's and the writer's public calls are used here, so the same file builds against an engine
 * before the change, where its first check fails (tests/test_save_titles.py). */
#include "quakedef.h"
#include "aw_save.h"
#include "aw_state.h"
#include <assert.h>
#include <ctype.h>
#include <errno.h>
#include <stdarg.h>
#include <sys/stat.h>
#include <unistd.h>

char com_gamedir[MAX_OSPATH];
aw_story_t aw_story;
aw_state_t aw_state;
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

/* the named values as aw_state.c keeps them (the clock reads its own three) */
int32_t AW_StateGet(const aw_state_t *s,int kind,const char *id)
{
    int i;
    if(kind<0 || kind>1)return -1;
    for(i=0;i<s->count[kind];i++)if(!strcmp(s->values[kind][i].id,id))return s->values[kind][i].value;
    return -1;
}
int AW_ClockReady(void){return AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ready")==1;}
int AW_ClockDays(void){int d=AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:days");return d<0?0:d;}
void AW_DateNamesEnsure(void){}
/* the item table (aw_state.c is not linked here; these saves carry no items) */
int AW_ItemIndex(const aw_state_t *s,const char *id){(void)s;(void)id;return -1;}
int AW_ItemAppend(aw_state_t *s,const char *id,int32_t value){(void)s;(void)id;(void)value;return 0;}
void AW_ItemsFree(aw_state_t *s){memset(&s->items,0,sizeof(s->items));}
int AW_ItemsClone(aw_items_t *out,const aw_items_t *in){(void)in;memset(out,0,sizeof(*out));return 1;}
int AW_ItemInstFind(const aw_state_t *s,uint32_t serial){(void)s;(void)serial;return -1;}
int AW_ItemPlain(const aw_state_t *s,int row){(void)s;(void)row;return 0;}
int AW_ItemInstAppend(aw_state_t *s,const aw_item_inst_t *x){(void)s;(void)x;return 0;}
const aw_item_inst_t *AW_ItemInst(const aw_state_t *s,int i){(void)s;(void)i;return NULL;}
void (*aw_save_items_loaded)(void);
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
int AW_SceneMapSize(const char *name,char *map,int capacity){(void)name;(void)map;(void)capacity;assert(0);return 0;}
int AW_RegionSelect(const char *name,const float *position,int variant){(void)name;(void)position;(void)variant;assert(0);return 0;}
void IN_AWClearButtons(void){}
void Cbuf_InsertText(char *text){(void)text;assert(0);}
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
static int drawn_line(const char *text)
{
    const char *p=line_from(text);size_t n=strlen(text);
    return p && p[n]=='\n';
}
static void show(void){fprintf(stderr,"--- drawn:\n%s---\n",drawn);}
#define CHECK(c) do{if(!(c)){show();fprintf(stderr,"failed: %s (line %d)\n",#c,__LINE__);abort();}}while(0)

/* the bytes the list asks the disk for (-Wl,--wrap=fread: every fread of the linked files) */
size_t __real_fread(void *p,size_t size,size_t n,FILE *f);
static unsigned long asked;static int counting;
size_t __wrap_fread(void *p,size_t size,size_t n,FILE *f){if(counting)asked+=(unsigned long)(size*n);return __real_fread(p,size,n,f);}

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
    return save;
}
static int put_save(const char *file,const aw_save_t *save)
{
    static unsigned char raw[AW_SAVE_BYTES];char path[MAX_OSPATH*3];int n=AW_SaveEncode(raw,sizeof(raw),save);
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
        /* the reader every build has: the label is a plain field of every save format, AWS1 to AWS4 */
        assert(AW_SaveDecode(raw,n,&save));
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
    puts("the save and load lists show each slot's title, character, level, place and time; a manual save asks for "
         "its title and the list shows it right after the save; the list reads each file's head only");
    return 0;
}
