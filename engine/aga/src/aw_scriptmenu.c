/* SPDX-License-Identifier: GPL-2.0-or-later
 * The script browser in the game (aw_scriptmenu.h; DBG-SCRIPT-MENU-PLAYTHROUGH-76): dbg scriptmenu, dbg script menu
 * and dbg scripts open the console-font list box (aw_listbox.c, wide) over the game or, typed in the title's console,
 * over the title: every script of this copy by its title, the category buttons All / MSQ / Quests / Tests / Gym / User,
 * the search (its title, its file name, its main quest rung), and under the list where the selected one starts and
 * what it leaves. Enter on one opens its confirmation: Load checkpoint and run (dim when this copy cannot get to its
 * start itself), Run from the current game, View the script's information, Back. A run is the console's own
 * "dbgscript run NAME" (aw_script.c), after the map or the save it starts from (--loaded: its steps wait for the game).
 *   dbg scriptmenu [all / msq / quests / tests / gym / user] [N] [WORDS] [last]
 * N selects the main quest's rung N, WORDS open with that search, last the script the browser ran last.
 * THE CHAIN (aw_scriptmenu.h THE CHAIN): the browser's first main quest row, "The whole main quest", and
 *   dbg scripts chain FROM [TO] / all / stop
 * play the main quest's rungs in order in one session: each rung's script (and its bridge) started where the last one
 * ended by the console's own dbgscript run, one result line a rung (PASS, INTERVENED, FAILED) to the console and so to
 * the log (DEBUG.TXT, and the remote console's log while it is on), a stop at the first rung that fails; dbg
 * watchpace and dbg menudelay kept over New Game and loads while it runs (aw_menudelay_keep, aw_watchpace_keep).
 * COST: closed, nothing (no frame work, nothing held). Open: menu.idx as read (23,094 bytes on 23 December 2026), one
 * row record per script and the box's shown list (one int a row), and in play the box's copy of the view behind it
 * (aw_listbox.c, one byte a pixel); the opening's line says the bytes; all freed when the browser closes. A chain
 * holds menu.idx and the row records while it runs (its start line says the bytes) and frees them when it ends.
 */
#include "quakedef.h"
#include "aw_exec.h"
#include "aw_listbox.h"
#include "aw_menudelay.h"
#include "aw_script.h"
#include "aw_scriptmenu.h"
#include "aw_tryalloc.h"
#include "aw_watchpace.h"

extern int con_asked_reply;            /* console.c: > 0 while a reply the user asked for prints */

#define USER_MAX 64                    /* the folders' own scripts listed at most */

typedef struct {char name[AW_SM_NAME];char title[AW_SM_TITLE];} user_t;

static const char *const category_names[AW_SM_CATEGORIES]={"All","MSQ","Quests","Tests","Gym","User"};
enum {NEXT_FREE=0,NEXT_CONFIRM,NEXT_INFO,NEXT_BACK};

static struct {
    int open;                          /* the browser's rows are held (its list, its confirmation, its Back) */
    char *text;long text_bytes;        /* menu.idx as read, parsed in place (NULL: none on this disk) */
    aw_sm_catalogue_t cat;             /* its entries, then the folders' own scripts as rows of category User */
    user_t *users;int user_count,user_room;
    void *block;unsigned long block_bytes;
    int count;                         /* the box's rows */
    int chosen,category;char search[AW_LISTBOX_SEARCH+1];   /* the row the confirmation is for; the box as it was */
    int next;                          /* what the box's close does next */
    int has_whole;aw_sm_entry_t whole;char whole_name[24];   /* the whole main quest's row, the box's first */
} sm;
static struct {int on;aw_sm_chain_t ch;} chain;   /* the chain running (it holds the browser's rows meanwhile) */
static char last[AW_SM_NAME];          /* the script the browser ran last (dbg scriptmenu last) */
static char label_text[AW_SM_NAME+AW_SM_TITLE+16],detail_text[96],title_text[64];

static void say(const char *text){con_asked_reply++;Con_Printf("%s",text);con_asked_reply--;}

static void sm_free(void){
    free(sm.text);free(sm.block);
    memset(&sm,0,sizeof(sm));
}
static void sm_release(void){if(!chain.on)sm_free();}   /* the browser is done with its rows; a chain keeps them */
static void user_count(void *ctx,int remote,const char *file){(void)ctx;(void)remote;(void)file;sm.user_room++;}
static void user_add(void *ctx,int remote,const char *file){
    user_t *u;int i,n=(int)strlen(file)-6;aw_sm_entry_t *e;(void)ctx;(void)remote;
    if(sm.user_count>=sm.user_room || sm.user_count>=USER_MAX || n<1 || n>=AW_SM_NAME)return;
    u=&sm.users[sm.user_count];memcpy(u->name,file,(size_t)n);u->name[n]=0;
    for(i=0;i<sm.user_count;i++)if(!Q_strcasecmp(sm.users[i].name,u->name))return;   /* the remote folder's first */
    if(!AW_ScriptTitleOf(file,u->title,sizeof(u->title)))AW_SmReadable(u->name,u->title,sizeof(u->title));
    e=&sm.cat.entries[sm.cat.entry_count+sm.user_count];memset(e,0,sizeof(*e));
    e->name=u->name;e->title=u->title;e->place="";e->leaves="-";e->category=AW_SM_USER;e->rung=-1;
    e->start=AW_SM_START_PLAY;e->kind=0;
    sm.user_count++;
}
/* menu.idx and the folders' scripts read into one block; 0 when there is nothing to list */
static int sm_load(void){
    char path[MAX_OSPATH],why[120],line[200];FILE *f;long size=0;int entries=0,steps=0;unsigned long bytes;
    aw_sm_entry_t *e;
    sm_free();
    if(AW_ScriptFindFile("menu.idx",path,sizeof(path)) && (f=fopen(path,"rb"))!=NULL){
        fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);
        if(size>AW_SM_FILE_MAX){snprintf(line,sizeof(line),"Scripts: awdbg/menu.idx is %ld bytes, over %d: left out\n",size,
                                         AW_SM_FILE_MAX);say(line);}
        else if(size>0 && (sm.text=(char *)AW_TryMalloc((unsigned long)size+1))!=NULL){
            if(fread(sm.text,1,(size_t)size,f)!=(size_t)size){free(sm.text);sm.text=NULL;}
            else{sm.text[size]=0;sm.text_bytes=size+1;}
        }
        fclose(f);
    }
    if(sm.text && AW_SmCount(sm.text,size,&entries,&steps)<0){
        say("Scripts: awdbg/menu.idx is no script catalogue (AWSM1): left out\n");
        free(sm.text);sm.text=NULL;sm.text_bytes=0;
    }
    AW_ScriptFolderWalk(user_count,NULL);
    if(sm.user_room>USER_MAX)sm.user_room=USER_MAX;
    bytes=(unsigned long)(entries+sm.user_room)*sizeof(aw_sm_entry_t)+(unsigned long)steps*sizeof(aw_sm_step_t)+
          (unsigned long)sm.user_room*sizeof(user_t);
    if(!bytes){say("No scripts on this disk: no awdbg/menu.idx and no script in awdbg/.\n");return 0;}
    if(!(sm.block=AW_TryCalloc(1,(size_t)bytes))){say("Scripts: not enough memory for the list.\n");sm_free();return 0;}
    sm.block_bytes=bytes;
    e=(aw_sm_entry_t *)sm.block;
    sm.cat.entries=e;sm.cat.steps=(aw_sm_step_t *)(e+entries+sm.user_room);
    sm.users=(user_t *)(sm.cat.steps+steps);
    if(sm.text && !AW_SmParse(sm.text,size,&sm.cat,why,sizeof(why))){
        snprintf(line,sizeof(line),"Scripts: awdbg/menu.idx refused (%s): only the folder's own scripts\n",why);say(line);
        sm.cat.entry_count=sm.cat.step_count=0;sm.cat.whole=NULL;
    }
    AW_ScriptFolderWalk(user_add,NULL);
    sm.has_whole=AW_SmWholeEntry(&sm.cat,&sm.whole,sm.whole_name,sizeof(sm.whole_name));
    sm.count=sm.has_whole+sm.cat.entry_count+sm.user_count;
    if(!sm.count){say("No scripts on this disk: no awdbg/menu.idx and no script in awdbg/.\n");sm_free();return 0;}
    sm.open=1;
    return 1;
}

/* ---- the list ---- */
/* the box's rows: the whole main quest first (when the catalogue has it), then menu.idx's rows, then the folders' */
static const aw_sm_entry_t *row_entry(int row){
    if(row<0 || row>=sm.count)return NULL;
    if(sm.has_whole && !row)return &sm.whole;
    return &sm.cat.entries[row-sm.has_whole];
}
static int entry_row(int entry){return entry<0?-1:entry+sm.has_whole;}   /* a row of menu.idx's in the box */
static const char *row_label(void *ctx,int row){
    const aw_sm_entry_t *e=row_entry(row);(void)ctx;
    if(!e)return "";
    AW_SmLabel(e,label_text,sizeof(label_text));return label_text;
}
static int row_category(void *ctx,int row){const aw_sm_entry_t *e=row_entry(row);(void)ctx;return e?e->category:0;}
static const char *row_detail(void *ctx,int row){
    const aw_sm_entry_t *e=row_entry(row);(void)ctx;
    if(!e)return "";
    AW_SmDetail(e,detail_text,sizeof(detail_text));return detail_text;
}
static void row_chosen(void *ctx,int row){
    (void)ctx;
    if(!row_entry(row))return;
    sm.chosen=row;sm.category=AW_ListBoxActiveSearch(sm.search,sizeof(sm.search));
    if(sm.category<0)sm.category=0;
    sm.next=NEXT_CONFIRM;
    Cbuf_AddText("dbgscriptmenu confirm\n");   /* once this box has closed (one box at a time) */
}
static void list_closed(void *ctx){
    (void)ctx;
    if(sm.next!=NEXT_FREE){sm.next=NEXT_FREE;return;}   /* the confirmation follows: the rows stay */
    sm_release();
}
static int list_open(int category,int row,const char *search){
    aw_listbox_spec_t s;char line[240];unsigned long held;
    memset(&s,0,sizeof(s));
    snprintf(title_text,sizeof(title_text),"Scripts: type to find, Enter picks");
    s.title=title_text;s.count=sm.count;s.label=row_label;s.chosen=row_chosen;s.closed=list_closed;
    s.category_names=category_names;s.categories=AW_SM_CATEGORIES;s.category=row_category;
    s.detail=row_detail;s.wide=1;s.anywhere=1;
    s.search=search;s.start_category=category>0?category:0;s.start_row=row>=0?row+1:0;
    sm.next=NEXT_FREE;   /* Esc on the list frees the browser (a Back left NEXT_BACK) */
    if(!AW_ListBoxOpen(&s)){
        say("dbg scriptmenu: the list cannot open now (a window is open, or the opening keeps it shut).\n");
        sm_free();return 0;
    }
    held=(unsigned long)sm.text_bytes+sm.block_bytes+(unsigned long)sm.count*sizeof(int);
    snprintf(line,sizeof(line),"Scripts: %d of the library, %d of your own%s, %lu bytes held while open (menu.idx %ld, "
             "rows %lu, the list %lu)%s; freed on close\n",sm.cat.entry_count,sm.user_count,
             sm.has_whole?", the whole main quest":"",held,sm.text_bytes,sm.block_bytes,(unsigned long)sm.count*sizeof(int),
             sv.active?", and the copy of the view behind it":"");
    say(line);
    return 1;
}

/* ---- the confirmation ---- */
static const char *const confirm_rows[]={"Load checkpoint and run","Run from the current game",
                                         "View the script's information","Back"};
#define CONFIRM_ROWS 4
static int file_there(const aw_sm_entry_t *e){
    char path[MAX_OSPATH];FILE *f;
    if(e->start!=AW_SM_START_FILE || snprintf(path,sizeof(path),"%s/saves/files/%s.aws",com_gamedir,e->place)>=
       (int)sizeof(path))return 0;
    if((f=fopen(path,"rb"))==NULL)return 0;
    fclose(f);return 1;
}
static int can_start(const aw_sm_entry_t *e,char *lines,int size,char *why,int why_size){
    return AW_SmStartLines(e,sv.active!=0,file_there(e),lines,size,why,why_size);
}
static int can_run_here(const aw_sm_entry_t *e){return sv.active || (e->kind!='c' && e->start==AW_SM_START_TITLE);}
static const char *confirm_label(void *ctx,int row){(void)ctx;return row>=0 && row<CONFIRM_ROWS?confirm_rows[row]:"";}
static int confirm_usable(void *ctx,int row){
    const aw_sm_entry_t *e=row_entry(sm.chosen);char lines[160];(void)ctx;
    if(!e)return row==3;
    if(row==0)return can_start(e,lines,sizeof(lines),NULL,0);
    if(row==1)return can_run_here(e);
    return 1;
}
static const char *confirm_detail(void *ctx,int row){
    const aw_sm_entry_t *e=row_entry(sm.chosen);char lines[160];(void)ctx;
    if(!e)return "";
    switch(row){
    case 0:
        if(e->start==AW_SM_START_SAVE){   /* a character's quick save: the run that keeps it, by its title */
            int k=AW_SmLeaverOf(&sm.cat,e->place);
            if(k>=0)snprintf(detail_text,sizeof(detail_text),"Run first: %s",sm.cat.entries[k].title);
            else snprintf(detail_text,sizeof(detail_text),"Needs %s, a run's quick save",e->place);
            return detail_text;
        }
        if(!can_start(e,lines,sizeof(lines),detail_text,sizeof(detail_text)))return detail_text;
        if(e->kind=='c')snprintf(detail_text,sizeof(detail_text),"%s %s, then %s",e->start==AW_SM_START_MAP?"Map":
                                 e->start==AW_SM_START_FILE?"Load":"From",e->place,e->name);
        else if(e->start==AW_SM_START_MAP)snprintf(detail_text,sizeof(detail_text),"Map %s, then the script",e->place);
        else if(e->start==AW_SM_START_FILE)snprintf(detail_text,sizeof(detail_text),"Load %s, then the script",e->place);
        else if(e->start==AW_SM_START_TITLE)snprintf(detail_text,sizeof(detail_text),"To the title, then the script");
        else snprintf(detail_text,sizeof(detail_text),"Runs it in this game");
        return detail_text;
    case 1:return !can_run_here(e)?"No game in play":e->kind=='c'?"The rungs from the game as it is":
                  "Runs it now, from the game as it is";
    case 2:return "Where it starts, what it leaves";
    default:return "Back to the list";
    }
}
static int chain_begin(int from,int to,int mode);
static void run(const aw_sm_entry_t *e,int from_start){
    char lines[320],why[96];int n;
    if(e->kind=='c'){chain_begin(sm.cat.whole_from,sm.cat.whole_to,from_start);return;}   /* the whole main quest */
    lines[0]=0;
    if(from_start && !can_start(e,lines,sizeof(lines),why,sizeof(why)))return;
    n=(int)strlen(lines);
    /* after a map or a load the script's steps wait for the game in play (--loaded); a title start runs at the title */
    snprintf(lines+n,sizeof(lines)-n,"dbgscript run %s%s\n",e->name,
             n && (e->start==AW_SM_START_MAP || e->start==AW_SM_START_FILE)?" --loaded":"");
    snprintf(last,sizeof(last),"%s",e->name);
    Cbuf_AddText(lines);
}
static void confirm_chosen(void *ctx,int row){
    const aw_sm_entry_t *e=row_entry(sm.chosen);(void)ctx;
    if(!e){sm.next=NEXT_FREE;return;}
    if(row==0 || row==1){sm.next=NEXT_FREE;run(e,row==0);}
    else sm.next=row==2?NEXT_INFO:NEXT_BACK;
}
static void confirm_closed(void *ctx){
    (void)ctx;
    if(sm.next==NEXT_INFO){Cbuf_AddText("dbgscriptmenu info\n");return;}
    if(sm.next==NEXT_FREE && !sm.open)return;
    if(sm.next==NEXT_FREE){sm_release();return;}   /* a run: the browser is done (a chain keeps the rows) */
    Cbuf_AddText("dbgscriptmenu back\n");       /* Back, or Esc: the list as it was */
}
static int confirm_open(void){
    aw_listbox_spec_t s;const aw_sm_entry_t *e=row_entry(sm.chosen);
    if(!sm.open || !e){say("dbg scriptmenu: the script browser is not open.\n");return 0;}
    memset(&s,0,sizeof(s));
    snprintf(title_text,sizeof(title_text),"%s",e->title);
    s.title=title_text;s.count=CONFIRM_ROWS;s.label=confirm_label;s.chosen=confirm_chosen;s.closed=confirm_closed;
    s.detail=confirm_detail;s.usable=confirm_usable;s.wide=1;s.anywhere=1;s.no_search=1;
    s.start_row=confirm_usable(NULL,0)?1:confirm_usable(NULL,1)?2:3;
    sm.next=NEXT_BACK;   /* Esc goes back to the list */
    if(!AW_ListBoxOpen(&s)){say("dbg scriptmenu: the confirmation cannot open now.\n");sm_free();return 0;}
    return 1;
}

/* the chain's steps between the rungs FROM and TO */
static int chain_steps(int from,int to){
    int i,n=0;
    for(i=0;i<sm.cat.step_count;i++)if(sm.cat.steps[i].rung>=from && sm.cat.steps[i].rung<=to)n++;
    return n;
}

/* ---- the information ---- */
#define INFO_ROWS 8
static char info_text[INFO_ROWS][72];static int info_count;
static const char *info_label(void *ctx,int row){(void)ctx;return row>=0 && row<info_count?info_text[row]:"";}
static void info_chosen(void *ctx,int row){(void)ctx;(void)row;}
static void info_closed(void *ctx){(void)ctx;if(sm.open)Cbuf_AddText("dbgscriptmenu confirm\n");}
static int info_open(void){
    aw_listbox_spec_t s;const aw_sm_entry_t *e=row_entry(sm.chosen);const char *kind;
    if(!sm.open || !e){say("dbg scriptmenu: the script browser is not open.\n");return 0;}
    info_count=0;
    if(e->kind=='c'){   /* the whole main quest */
        snprintf(info_text[info_count++],72,"The main quest, %s, in one session",e->name);
        snprintf(info_text[info_count++],72,"%d scripts: each rung's, and a bridge where one plays on",
                 chain_steps(sm.cat.whole_from,sm.cat.whole_to));
        snprintf(info_text[info_count++],72,"Starts: %s %s",e->start==AW_SM_START_MAP?"map":e->start==AW_SM_START_FILE?
                 "file":"save",e->place);
        snprintf(info_text[info_count++],72,"Leaves: %s",strcmp(e->leaves,"-")?e->leaves:"no save");
        snprintf(info_text[info_count++],72,"A line a rung: PASS, INTERVENED or FAILED");
        snprintf(info_text[info_count++],72,"It stops at the first rung that fails");
        snprintf(info_text[info_count++],72,"Enter or Esc: back");
    }else{
    snprintf(info_text[info_count++],72,"Script: %s",e->name);
    kind=AW_SmKindWords(e->kind);
    snprintf(info_text[info_count++],72,"Kind: %s",*kind?kind:"your own script");
    switch(e->start){
    case AW_SM_START_MAP:snprintf(info_text[info_count++],72,"Starts: map %s",e->place);break;
    case AW_SM_START_SAVE:snprintf(info_text[info_count++],72,"Starts: save %s",e->place);break;
    case AW_SM_START_FILE:snprintf(info_text[info_count++],72,"Starts: file %s",e->place);break;
    case AW_SM_START_TITLE:snprintf(info_text[info_count++],72,"Starts: the title");break;
    default:snprintf(info_text[info_count++],72,"Starts: in play");break;
    }
    snprintf(info_text[info_count++],72,"Leaves: %s",strcmp(e->leaves,"-")?e->leaves:"no save");
    if(e->rung>=0)snprintf(info_text[info_count++],72,"Main quest rung %d",e->rung);
    snprintf(info_text[info_count++],72,"In: %s",category_names[e->category>0 && e->category<AW_SM_CATEGORIES?
                                                               e->category:0]);
    snprintf(info_text[info_count++],72,"Enter or Esc: back");
    }
    memset(&s,0,sizeof(s));
    snprintf(title_text,sizeof(title_text),"%s",e->title);
    s.title=title_text;s.count=info_count;s.label=info_label;s.chosen=info_chosen;s.closed=info_closed;
    s.wide=1;s.anywhere=1;s.no_search=1;
    if(!AW_ListBoxOpen(&s)){say("dbg scriptmenu: the information cannot open now.\n");sm_free();return 0;}
    return 1;
}

/* ---- the chain (aw_scriptmenu.h THE CHAIN) ---- */
static void chain_finish(void){
    chain.on=0;aw_menudelay_keep=0;aw_watchpace_keep=0;
    sm_free();   /* the browser does not open while a chain runs: its rows were the chain's */
}
/* the running step ended with OUTCOME: its rung's line, the next step queued, or the chain's end */
static void chain_step_end(int outcome,const char *state){
    char line[320],end[240];int more;
    more=AW_SmChainEnded(&chain.ch,&sm.cat,outcome,state,(long)realtime,line,sizeof(line),end,sizeof(end));
    if(line[0])say(line);
    if(more){Cbuf_AddText("dbgscriptmenu chain next\n");return;}   /* once this script's end has run its course */
    if(end[0])say(end);
    chain_finish();
}
/* the running step's script started (LOADED: its steps wait for the game in play first); refused: the chain fails */
static void chain_next(int loaded){
    char words[AW_SM_NAME+24];const char *name;
    if(!chain.on)return;
    if(!(name=AW_SmChainStep(&chain.ch,&sm.cat))){chain_finish();return;}
    snprintf(words,sizeof(words),"run %s%s",name,loaded?" --loaded":"");
    AW_ScriptCommand(words);
    if(!AW_ScriptRunning())chain_step_end(AW_SM_FAILED,"not started: the line above says why");
}
/* aw_script.c's end hook: the end of a script of the chain's */
static void script_ended(const char *name,int state){
    char want[AW_SM_NAME+8];const char *step;
    if(!chain.on || !(step=AW_SmChainStep(&chain.ch,&sm.cat)))return;
    snprintf(want,sizeof(want),"%s.awdbg",step);
    if(Q_strcasecmp(want,(char *)name))return;   /* another script's end (one typed between two steps) */
    chain_step_end(state==AW_EXEC_COMPLETED?AW_SM_PASS:state==AW_EXEC_CANCELLED?AW_SM_STOPPED:AW_SM_FAILED,
                   AW_ExecStateName(state));
}
/* the chain of the rungs FROM to TO; MODE 1 from the first rung's checkpoint, 0 from the game as it is, 2 the
 * checkpoint when this copy can get there itself, else the game in play. 1 started */
static int chain_begin(int from,int to,int mode){
    char why[120],lines[200],line[320];const aw_sm_entry_t *e;int k,loaded=0,held=sm.open;
    if(chain.on){say("dbg scripts chain: a chain runs; dbg scripts chain stop ends it\n");return 0;}
    if(AW_ScriptRunning() || AW_ExecActive()){say("dbg scripts chain: a script or batch is running; dbgscript stop\n");
                                              return 0;}
    if(!held && !sm_load())return 0;
    if(!AW_SmChainStart(&chain.ch,&sm.cat,from,to,(long)realtime,why,sizeof(why))){
        snprintf(line,sizeof(line),"dbg scripts chain: %s\n",why);say(line);
        if(!held)sm_free();
        return 0;
    }
    k=AW_SmFind(&sm.cat,AW_SmChainStep(&chain.ch,&sm.cat));e=&sm.cat.entries[k];
    lines[0]=0;
    if(mode && can_start(e,lines,sizeof(lines),why,sizeof(why)))loaded=lines[0]!=0;
    else if(mode==1 || !sv.active){
        if(mode!=1 && !sv.active)snprintf(why,sizeof(why),"rung %d starts in play: load its game first",chain.ch.from);
        snprintf(line,sizeof(line),"dbg scripts chain: rung %d (%s) cannot start here: %s\n",chain.ch.from,e->title,why);
        say(line);
        if(!held)sm_free();
        return 0;
    }else lines[0]=0;
    chain.on=1;aw_menudelay_keep=1;aw_watchpace_keep=1;
    snprintf(line,sizeof(line),"Chain: rungs %d to %d, %d scripts in one session, %s; a line a rung; the pace kept over "
             "New Game and loads; dbg scripts chain stop ends it; %lu bytes held while it runs\n",chain.ch.from,
             chain.ch.to,chain.ch.last-chain.ch.first+1,loaded?"from its checkpoint":"from the game as it is",
             (unsigned long)sm.text_bytes+sm.block_bytes);
    say(line);
    if(lines[0])Cbuf_AddText(lines);
    Cbuf_AddText(loaded?"dbgscriptmenu chain next loaded\n":"dbgscriptmenu chain next\n");
    return 1;
}
static void chain_command(int argc,char **argv){
    char line[240];long v[2];int n=0,i;char *end;
    if(argc>=1 && !Q_strcasecmp(argv[0],"next")){chain_next(argc>1 && !Q_strcasecmp(argv[1],"loaded"));return;}
    if(argc==1 && !Q_strcasecmp(argv[0],"stop")){
        if(!chain.on){say("No chain is running.\n");return;}
        if(AW_ScriptRunning())AW_ScriptStop();   /* its end hook ends the chain */
        if(chain.on)chain_step_end(AW_SM_STOPPED,"dbg scripts chain stop");
        return;
    }
    if(!argc){
        const char *step=chain.on?AW_SmChainStep(&chain.ch,&sm.cat):NULL;
        if(step)snprintf(line,sizeof(line),"Chain: rungs %d to %d, at rung %d (%s), %d PASS, %d INTERVENED so far, "
                         "%ld s\n",chain.ch.from,chain.ch.to,sm.cat.steps[chain.ch.at].rung,step,chain.ch.passed,
                         chain.ch.intervened,(long)realtime-chain.ch.started);
        else snprintf(line,sizeof(line),"dbg scripts chain FROM [TO] / all / stop: the main quest's rungs in order in "
                      "one session, a line a rung; no chain is running\n");
        say(line);return;
    }
    if(argc==1 && !Q_strcasecmp(argv[0],"all")){chain_begin(-1,-1,2);return;}
    for(i=0;i<argc && n<2;i++){
        v[n]=strtol(argv[i],&end,10);
        if(*end || v[n]<0 || v[n]>32767){n=-1;break;}
        n++;
    }
    if(n<1 || i<argc){say("Usage: dbg scripts chain FROM [TO] (rungs), dbg scripts chain all, dbg scripts chain stop\n");
                      return;}
    chain_begin((int)v[0],n>1?(int)v[1]:-1,2);
}

/* ---- the command ---- */
static int open_with(int argc,char **argv){
    int category,rung,row=-1;char search[AW_LISTBOX_SEARCH+1];
    if(AW_ListBoxActive()){say("dbg scriptmenu: a list is open.\n");return 0;}
    if(chain.on){say("dbg scriptmenu: the main quest chain runs (dbg scripts chain: where; dbg scripts chain stop "
                     "ends it)\n");return 0;}
    if(argc==1 && !Q_strcasecmp(argv[0],"last")){
        if(!last[0]){say("dbg scriptmenu last: the browser has run no script yet.\n");return 0;}
        if(!sm_load())return 0;
        row=entry_row(AW_SmFind(&sm.cat,last));
        return list_open(0,row,NULL);
    }
    AW_SmArgs(argc,argv,&category,&rung,search,sizeof(search));
    if(!sm_load())return 0;
    if(rung>=0){
        row=entry_row(AW_SmRungEntry(&sm.cat,rung));
        if(row<0){char line[96];snprintf(line,sizeof(line),"dbg scriptmenu: no main quest rung %d in this copy\n",rung);
                  say(line);}
        else if(category<0)category=AW_SM_MSQ;
    }
    return list_open(category,row,search);
}
void AW_ScriptMenuCommand(const char *words){
    char work[200],*argv[8],*p;int argc=0;
    snprintf(work,sizeof(work),"%s",words?words:"");
    for(p=work;*p && argc<8;){
        while(*p==' ')*p++=0;
        if(!*p)break;
        argv[argc++]=p;
        while(*p && *p!=' ')p++;
    }
    /* the browser's own steps, queued by its boxes (one box at a time) */
    if(argc==1 && !Q_strcasecmp(argv[0],"confirm")){confirm_open();return;}
    if(argc==1 && !Q_strcasecmp(argv[0],"info")){info_open();return;}
    if(argc==1 && !Q_strcasecmp(argv[0],"back")){
        if(!sm.open){say("dbg scriptmenu: the script browser is not open.\n");return;}
        list_open(sm.category,sm.chosen,sm.search);return;
    }
    if(argc>=1 && !Q_strcasecmp(argv[0],"chain")){chain_command(argc-1,argv+1);return;}   /* dbg scripts chain ... */
    open_with(argc,argv);
}
static void scriptmenu_command(void){AW_ScriptMenuCommand(Cmd_Argc()>1?Cmd_Args():"");}

/* dbg script list WORDS (aw_script.c): the library's scripts by title; without WORDS their count */
int AW_ScriptMenuList(const char *words){
    char path[MAX_OSPATH],why[120],line[200];FILE *f;long size;int entries=0,steps=0,i,shown=0;char *text;
    aw_sm_catalogue_t c;void *block;
    if(!AW_ScriptFindFile("menu.idx",path,sizeof(path)) || (f=fopen(path,"rb"))==NULL)return 0;
    fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);
    if(size<1 || size>AW_SM_FILE_MAX || !(text=(char *)AW_TryMalloc((unsigned long)size+1))){fclose(f);return 0;}
    if(fread(text,1,(size_t)size,f)!=(size_t)size){fclose(f);free(text);return 0;}
    fclose(f);text[size]=0;
    if(AW_SmCount(text,size,&entries,&steps)<0 ||
       !(block=AW_TryCalloc(1,(size_t)(entries+1)*sizeof(aw_sm_entry_t)+(size_t)(steps+1)*sizeof(aw_sm_step_t)))){
        free(text);return 0;}
    memset(&c,0,sizeof(c));c.entries=(aw_sm_entry_t *)block;c.steps=(aw_sm_step_t *)(c.entries+entries+1);
    if(!AW_SmParse(text,size,&c,why,sizeof(why))){
        snprintf(line,sizeof(line),"library: awdbg/menu.idx refused (%s)\n",why);say(line);free(block);free(text);return 0;}
    if(!words || !*words){
        snprintf(line,sizeof(line),"library: %d scripts in awdbg/ by title (dbg script list WORDS finds them; dbg "
                 "scriptmenu browses them)\n",c.entry_count);say(line);
        shown=c.entry_count;
    }else for(i=0;i<c.entry_count;i++){
        AW_SmLabel(&c.entries[i],label_text,sizeof(label_text));
        if(!AW_ListBoxMatches(label_text,words))continue;
        snprintf(line,sizeof(line),"library: %-34s %s\n",c.entries[i].title,c.entries[i].name);say(line);shown++;
    }
    free(block);free(text);
    return shown;
}

void AW_ScriptMenuInit(void){
    Cmd_AddCommand("dbgscriptmenu",scriptmenu_command);
    aw_script_menu=AW_ScriptMenuCommand;aw_script_menu_list=AW_ScriptMenuList;aw_script_ended=script_ended;
}
