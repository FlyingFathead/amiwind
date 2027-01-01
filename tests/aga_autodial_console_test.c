/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg autodialogue's guided steps through the console's own route (AUTODIAL-STEP-COLON-SPLIT-BY-CONSOLE-74,
 * AUTODIALOGUE-STEP-EQUALS-REFUSED-74; DBG-AUTODIALOGUE-73). The real command buffer and tokenizer (cmd.c Cbuf_Execute,
 * Cmd_TokenizeString, Cmd_ExecuteString with common.c COM_Parse), the real dbg command and its router (aw_console.c, the
 * catalogue config/debug-commands.txt read through common.c's own file search) and the real command (aw_autodial.c with
 * its rules): a line goes in as typed at the console, or as a debug script's step puts it in the command buffer
 * (aw_exec.c start_command), and the run's first line, which names every step the command parsed with its INFO entry, is
 * read back. Quake's parser makes ':' and '\'' words of their own, so up to v0.0.74-dev3 topic:NAME reached the command
 * as 'topic' ':' 'NAME' and every such step was refused. The engine around the command (the window, the pointer, the
 * server) is stood in for here; the run's frames are tests/aga_autodial_test.c's. Argument 1: the config folder; the
 * others: lines every one of which must start a run (the quest macros' own dbg autodialogue lines).
 * And the same way in for the catalogue's rows of more than one word (rows_keep_their_words): each reaches its command
 * with its own word. */
#include "quakedef.h"
#include <assert.h>
#include <stdarg.h>
#include "aw_autodial.h"
#include "aw_reset.h"
/* every check runs, the calls inside it included, whatever NDEBUG says */
#undef assert
#define assert(x) do{if(!(x)){printf("%s:%d: check failed: %s\nprinted:\n%s\n",__FILE__,__LINE__,#x,printed);exit(1);}}while(0)

static char printed[65536];
/* ---- the engine around the console and the command ---- */
qboolean host_initialized;
double realtime=10.0;
server_t sv;
client_static_t cls;
viddef_t vid;
int scr_copyeverything;
int con_linewidth=38;
byte *host_basepal;
byte *draw_chars;
keydest_t key_dest=key_game;
qboolean keydown[256];
int con_asked_reply;
void (*aw_autodial_frame)(void);                  /* aw_exec.c */
void (*aw_interact_frame)(usercmd_t *cmd);        /* aw_interact.c */
int (*aw_console_help_draw)(void);
int (*aw_console_help_mouse)(int dx,int dy);
int (*aw_console_pager_key)(int key);
int (*aw_title_bar)(int x,int y,int w,const char *title);
int (*aw_worldui_sound)(const char *id);

void Sys_Error(char *error,...){va_list a;va_start(a,error);vprintf(error,a);va_end(a);printf("\n");exit(2);}
void Sys_Printf(char *fmt,...){(void)fmt;}
void Con_Printf(char *fmt,...){
    va_list a;size_t n=strlen(printed);
    va_start(a,fmt);vsnprintf(printed+n,sizeof(printed)-n,fmt,a);va_end(a);
}
void Con_DPrintf(char *fmt,...){(void)fmt;}
void Con_CheckResize(void){}
void Con_ToggleConsole_f(void){key_dest=key_dest==key_console?key_game:key_console;}
/* the zone and the hunk: the tokenizer's words and the search path */
void *Z_Malloc(int size){void *p=calloc(1,(size_t)size);assert(p);return p;}
void Z_Free(void *p){free(p);}
void *Hunk_Alloc(int size){void *p=calloc(1,(size_t)size);assert(p);return p;}
void *Hunk_AllocName(int size,char *name){(void)name;return Hunk_Alloc(size);}
/* the settings: none here (a dbg route onto a setting is aga_console_test.c's) */
cvar_t *Cvar_FindVar(char *name){(void)name;return NULL;}
float Cvar_VariableValue(char *name){(void)name;return 0;}
char *Cvar_VariableString(char *name){(void)name;return "";}
void Cvar_RegisterVariable(cvar_t *v){v->value=(float)atof(v->string);}
void Cvar_SetValue(char *name,float value){(void)name;(void)value;}
qboolean Cvar_Command(void){return false;}
int AW_MwConsoleLine(char *text){(void)text;return 0;}
static char unknown[64];
void AW_ExecUnknown(const char *command){snprintf(unknown,sizeof unknown,"%s",command);}
/* the files: the catalogue from the config folder, as the game reads it from its own folder */
int Sys_FileTime(char *path){FILE *f=fopen(path,"rb");if(!f)return -1;fclose(f);return 1;}
static FILE *opened[8];
int Sys_FileOpenRead(char *path,int *handle){
    FILE *f=fopen(path,"rb");long n;int i;
    *handle=-1;if(!f)return -1;
    for(i=0;i<8 && opened[i];i++);
    assert(i<8);opened[i]=f;*handle=i;
    fseek(f,0,SEEK_END);n=ftell(f);fseek(f,0,SEEK_SET);return (int)n;
}
void Sys_FileClose(int handle){if(handle>=0 && handle<8 && opened[handle]){fclose(opened[handle]);opened[handle]=NULL;}}
void Sys_FileSeek(int handle,int position){if(handle>=0 && handle<8 && opened[handle])fseek(opened[handle],position,SEEK_SET);}
int Sys_FileRead(int handle,void *dest,int count){
    return handle>=0 && handle<8 && opened[handle]?(int)fread(dest,1,(size_t)count,opened[handle]):-1;}
/* no cache folder and no pack here: never called */
void Sys_mkdir(char *path){(void)path;assert(0);}
int Sys_FileOpenWrite(char *path){(void)path;assert(0);return -1;}
int Sys_FileWrite(int handle,void *data,int count){(void)handle;(void)data;(void)count;assert(0);return -1;}
void CRC_Init(unsigned short *crc){(void)crc;assert(0);}
void CRC_ProcessByte(unsigned short *crc,byte data){(void)crc;(void)data;assert(0);}
unsigned short CRC_Value(unsigned short crc){(void)crc;assert(0);return 0;}
int AW_GalleryOmitted(void){return 0;}
int AW_RemoteLogging(void){return 0;}
/* the drawing the console's other commands reach (never called here) */
void Draw_Character(int x,int y,int c){(void)x;(void)y;(void)c;}
int AW_UIColor(int r,int g,int b){return (r+g+b)%251;}
int AW_UIColorUsable(int i){(void)i;return 1;}
void AW_UIFill(int x,int y,int w,int h,int color){(void)x;(void)y;(void)w;(void)h;(void)color;}
void AW_UITextCentred(int x,int y,int w,int h,const char *text,int color){(void)x;(void)y;(void)w;(void)h;(void)text;(void)color;}
void AW_UIScrollbar(int x,int y,int h,int total,int visible,int top){(void)x;(void)y;(void)h;(void)total;(void)visible;(void)top;}
int AW_UIClickSound(void){return 0;}
void AW_LayoutRecord(int kind,int x,int y,int w,int h,const char *label){(void)kind;(void)x;(void)y;(void)w;(void)h;(void)label;}
void AW_HeapAuditReport(const char *where){(void)where;}
/* the conversation, open (the run's frames are not run here) */
static int dial_open=1;
int AW_DialWindowActive(void){return dial_open;}
int AW_WorldUIActive(void){return dial_open;}
void AW_WorldUIPointer(int *x,int *y){*x=160;*y=100;}
int AW_MsgBoxActive(void){return 0;}
void IN_AWMouseEvent(int dx,int dy){(void)dx;(void)dy;}
void Key_Event(int key,qboolean down){(void)key;(void)down;}
void AW_DialScreen(const aw_screen_sink_t *k){(void)k;}
unsigned long AW_DialScreenMark(void){return 1;}
unsigned long AW_DialAsked(int *choice_row,long *entry,char *topic,int capacity){
    *choice_row=0;*entry=-1;if(capacity>0)topic[0]=0;return 0;}
unsigned long AW_DialServed(char *name,int capacity,int *refused,long *entry){   /* DBG-TRAVEL-SERVICE-75 */
    if(capacity>0)name[0]=0;*refused=0;*entry=-1;return 0;}
unsigned long AW_DialPersuaded(aw_ad_persuasion_t *p,int *disposition,long *gold){   /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 */
    memset(p,0,sizeof(*p));*disposition=40;*gold=0;return 0;}
const char *AW_DialPersuasionLabel(int row){(void)row;return "";}
unsigned long AW_DialPicked(aw_ad_pick_t *p){memset(p,0,sizeof(*p));return 0;}   /* AUTODIAL-NO-SERVICE-ROW-STEP-76 */
int AW_DialPage(void){return AW_AD_PAGE_TOPICS;}
int AW_DialHoverRow(char *label,int capacity){if(capacity>0)label[0]=0;return -1;}
/* New Game's register: the command's reset is kept to end a run between the checks */
static aw_reset_fn autodial_reset;
int AW_ResetRegister(const char *name,aw_reset_fn reset,aw_reset_digest_fn digest){(void)name;(void)digest;autodial_reset=reset;return 1;}
unsigned long AW_ResetHash(unsigned long seed,const void *bytes,unsigned long size){(void)bytes;return seed^size;}

/* ---- the checks ---- */
/* a line typed at the console: Key_Console puts it in the command buffer with its line end, the frame runs it */
static void typed(const char *line){
    char text[512];
    snprintf(text,sizeof text,"%s\n",line);
    printed[0]=0;unknown[0]=0;
    Cbuf_AddText(text);Cbuf_Execute();
}
/* a debug script's step: aw_exec.c start_command puts the step and its end marker in front of the buffer */
static void scripted(const char *line){
    char text[512];
    snprintf(text,sizeof text,"%s\naw_batch end-step 1\n",line);
    printed[0]=0;unknown[0]=0;
    Cbuf_InsertText(text);Cbuf_Execute();
}
/* the run started with exactly these steps (the start line names each parsed step, its INFO entry after '='), then
 * ended (New Game's reset: nothing left on for the next check) */
static void started(const char *steps){
    char want[512];
    assert(!strstr(printed,"REFUSED") && !strstr(printed,"Unknown debug command"));
    snprintf(want,sizeof want,"Autodialogue: guided, %s\n",steps);
    if(!strstr(printed,want)){printf("wanted: %s",want);assert(0);}
    assert(aw_autodial_frame!=NULL);
    autodial_reset(1);assert(aw_autodial_frame==NULL);
}
static void refused(const char *why){
    assert(aw_autodial_frame==NULL);
    if(!strstr(printed,why)){printf("wanted: %s\n",why);assert(0);}
}
/* ---- the rows of more than one word ---- */
static char reached[256];
static int reaches;
/* any other command of the catalogue: the line that reached it */
static void reached_command(void){
    int i;size_t n=0;
    if(!strcmp(Cmd_Argv(1),"end-step"))return;      /* a script's end marker, aw_batch, is a row's command too */
    reached[0]=0;reaches++;
    for(i=0;i<Cmd_Argc() && n<sizeof reached-1;i++){
        snprintf(reached+n,sizeof reached-n,"%s%s",i?" ":"",Cmd_Argv(i));n=strlen(reached);
    }
}
/* LINE typed and as a script's step: both reach one command, with the same line, left in `reached` ("": none reached) */
static void reach(const char *line){
    char first[256];int n;
    reached[0]=0;reaches=0;typed(line);n=reaches;snprintf(first,sizeof first,"%s",reached);
    reached[0]=0;reaches=0;scripted(line);
    if(n>1 || reaches!=n || strcmp(first,reached)){
        printf("%s: typed %d \"%s\", as a script's step %d \"%s\"\n",line,n,first,reaches,reached);assert(0);}
}
static void reaches_as(const char *line,const char *want){
    reach(line);
    if(strcmp(reached,want)){printf("%s reaches \"%s\", not \"%s\"\n",line,reached,want);assert(0);}
}
/* A row whose words begin with another row's words (combat ways, beside combat) never does what the shorter row does with
 * the same words after it, bare, with on and with off: a route that drops the row's own word makes dbg combat ways off
 * the line of dbg combat off, which ends the fights. Read from the catalogue, so a new row is in it with no line here. */
static void rows_keep_their_words(const char *config){
    static char words[500][48],handler[500][48];
    static const char *const after[]={""," on"," off"};
    char line[512],*a,*b;int rows=0,i,k,t,pairs=0,lines=0;
    FILE *f;
    snprintf(line,sizeof line,"%s/debug-commands.txt",config);f=fopen(line,"rb");assert(f);
    while(fgets(line,sizeof line,f)){
        if(line[0]=='#' || !(a=strchr(line,'|')) || !(b=strchr(a+1,'|')) || !strchr(b+1,'|'))continue;
        *b=0;*strchr(b+1,'|')=0;assert(rows<500);
        snprintf(words[rows],sizeof words[0],"%s",a+1);snprintf(handler[rows],sizeof handler[0],"%s",b+1);
        if(!Cmd_Exists(handler[rows]))Cmd_AddCommand(handler[rows],reached_command);
        rows++;
    }
    fclose(f);
    for(i=0;i<rows;i++)for(k=0;k<rows;k++){
        size_t n=strlen(words[k]);
        if(strncmp(words[i],words[k],n) || words[i][n]!=' ')continue;
        /* dbg mwscript status takes no words (its help): what follows it is no word of its own */
        for(t=0;t<(strcmp(words[i],"mwscript status")?3:1);t++){
            char typed_line[160],own[256];
            snprintf(typed_line,sizeof typed_line,"dbg %s%s",words[i],after[t]);reach(typed_line);
            if(!*reached)continue;      /* the help's and the conversation's own commands, or a word the row refuses */
            snprintf(own,sizeof own,"%s",reached);
            snprintf(typed_line,sizeof typed_line,"dbg %s%s",words[k],after[t]);reach(typed_line);
            if(!strcmp(own,reached)){
                printf("dbg %s%s and dbg %s%s both reach \"%s\"\n",words[i],after[t],words[k],after[t],own);assert(0);}
            lines++;
        }
        pairs++;
    }
    assert(pairs>=40 && lines>=100);
    /* the fighters' ways over a room's path grid (ARCHER-WAITS-UNDER-PLAYER-79): on and off, and not the fights' own */
    reaches_as("dbg combat ways on","aw_combat_cmd ways on");
    reaches_as("dbg combat ways off","aw_combat_cmd ways off");
    reaches_as("dbg combat ways","aw_combat_cmd ways");
    reaches_as("dbg combat off","aw_combat_cmd off");
    printf("rows that begin with another row's words keep their own: %d pairs, %d lines\n",pairs,lines);
}
int main(int count,char **values){
    int i;
    assert(count>=2);
    COM_AddGameDirectory(values[1]);   /* debug-commands.txt from the config folder, through COM_FOpenFile */
    Cbuf_Init();
    AW_ConsoleInit();AW_AutodialInit();
    assert(autodial_reset!=NULL);
    sv.active=true;

    /* the quest macro's line (tests/macros/quests/main/opening_seyda_to_caius.awdbg 151): typed and scripted */
    typed("dbg autodialogue guided topic:report_to_caius_cosades");
    started("1 step: topic:report to caius cosades");
    scripted("dbg autodialogue guided topic:report_to_caius_cosades");
    started("1 step: topic:report to caius cosades");
    assert(!strcmp(unknown,"aw_batch"));   /* the end marker ran after it, as its own line */
    /* every documented form, with an INFO entry after '=' (AUTODIALOGUE-STEP-EQUALS-REFUSED-74) */
    typed("dbg autodialogue guided ring=22579");
    started("1 step: topic:ring=22579");
    typed("dbg autodialogue guided topic:ring=22579 link:caius_cosades=5 choice:1 choice:12=7 goodbye");
    started("5 steps: topic:ring=22579 link:caius cosades=5 choice:1 choice:12=7 button:goodbye");
    scripted("debug autodialogue guided Topic:Little_Secret LINK:ring choice:2");
    started("3 steps: topic:little secret link:ring choice:2");
    typed("amiwind debug autodialogue guided topic:orders");
    started("1 step: topic:orders");
    /* AUTODIAL-NO-SERVICE-ROW-STEP-76: a row of the Training, Spells or Repair page by its name, typed and scripted */
    typed("dbg autodialogue guided service:training row:Long_Blade");
    started("2 steps: service:training row:long blade");
    scripted("dbg autodialogue guided row:Iron_War_Axe row:back");
    started("2 steps: row:iron war axe row:back");
    /* an apostrophe is a word of its own to Quake's parser as well: the step keeps it */
    typed("dbg autodialogue guided topic:vivec's_palace");
    started("1 step: topic:vivec's palace");
    /* a quoted step is the same step */
    typed("dbg autodialogue guided \"topic:report_to_caius_cosades\"");
    started("1 step: topic:report to caius cosades");
    /* the conversation reached first: dbg interact's words, then the steps */
    dial_open=0;
    typed("dbg autodialogue id fargoth walk guided topic:ring=22579");
    started("1 step: topic:ring=22579");
    typed("dbg autodialogue id ref 67647 auto guided topic:report_to_caius_cosades choice:1");
    started("2 steps: topic:report to caius cosades choice:1");
    dial_open=1;
    /* a step is a word as typed: a blank ends it, nothing joins two (a step left without its name is refused, never
     * joined to the next word) */
    typed("dbg autodialogue guided topic: goodbye");
    refused("Autodialogue: REFUSED: topic:: expected topic:NAME, link:NAME, choice:N, service:NAME, row:NAME, persuade:ACTION "
            "or goodbye");
    typed("dbg autodialogue guided topic :report_to_caius_cosades");
    refused("Autodialogue: REFUSED: :report_to_caius_cosades: expected topic:NAME");
    typed("dbg autodialogue guided choice:x");
    refused("Autodialogue: REFUSED: choice:x: a Choice row is a number from 1");
    typed("dbg autodialogue guided topic:ring=x");
    refused("Autodialogue: REFUSED: topic:ring=x: the INFO entry after = must be a number");
    /* no separator, quote or new command gets through the route */
    typed("dbg autodialogue guided topic:ring=\"22579\"");
    refused("Unknown debug command");
    typed("dbg autodialogue guided topic:ring{x}");
    refused("Unknown debug command");
    /* the dbg command's 20-word cap counts the console's words, a step with a colon three: five such steps after
     * dbg autodialogue guided fit, a sixth is refused with its line (docs/FS-UAE-DEVELOPMENT.md) */
    typed("dbg autodialogue guided choice:1 choice:2 choice:3 choice:4 choice:5 goodbye");
    started("6 steps: choice:1 choice:2 choice:3 choice:4 choice:5 button:goodbye");
    typed("dbg autodialogue guided choice:1 choice:2 choice:3 choice:4 choice:5 choice:6");
    refused("Too many arguments; use debug help");
    /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the persuasion step, its goal and its try limit, through the console's route
     * (until and max are words of their own, after the step) */
    typed("dbg autodialogue guided persuade:admire until 70 max 12");
    started("1 step: persuade:admire until 70 max 12");
    scripted("dbg autodialogue guided persuade:bribe_100 max 3 persuade:taunt until 20 goodbye");
    started("3 steps: persuade:bribe100 max 3 persuade:taunt until 20 max 25 button:goodbye");
    typed("dbg autodialogue guided persuade:Intimidate topic:orders");
    started("2 steps: persuade:intimidate max 1 topic:orders");
    typed("dbg autodialogue guided persuade:flatter");
    refused("Autodialogue: REFUSED: persuade:flatter: expected persuade:admire, intimidate, taunt, bribe10, bribe100 or bribe1000");
    typed("dbg autodialogue guided persuade:admire until 101");
    refused("Autodialogue: REFUSED: persuade:admire: until takes a disposition from 0 to 100");
    typed("dbg autodialogue guided persuade:admire max 0");
    refused("Autodialogue: REFUSED: persuade:admire: max takes a number of tries from 1 to 99");
    typed("dbg autodialogue guided persuade:admire=5");
    refused("Autodialogue: REFUSED: persuade:admire=5: a persuasion has no answer to check");
    /* the other forms are as they were */
    typed("dbg autodialogue status");
    assert(!strstr(printed,"REFUSED") && strstr(printed,"Autodialogue"));
    typed("dbg autodialogue");
    refused("Autodialogue: REFUSED: expected guided STEP");
    printf("typed and scripted guided steps reach the command whole: ok\n");

    /* the quest macros' own lines, each as a script puts it in the buffer */
    for(i=2;i<count;i++){
        dial_open=strstr(values[i]," id ")==NULL;   /* with id the conversation is opened by the run itself */
        scripted(values[i]);
        assert(!strstr(printed,"REFUSED") && !strstr(printed,"Unknown debug command") && aw_autodial_frame!=NULL);
        autodial_reset(1);
    }
    printf("the macros' dbg autodialogue lines start their runs: %d\n",count-2);
    rows_keep_their_words(values[1]);
    return 0;
}
