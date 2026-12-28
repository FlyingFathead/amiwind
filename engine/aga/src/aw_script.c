/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbgscript, also "dbg script" (DBG-SCRIPT-LOADFILE-73, the script half of DBG-TP-TARGET-SCRIPT-73): debug steps run by
 * the step executor (aw_exec.c), never a second interpreter. A step is what a batch step is (a console line as typed,
 * "sleep S", "waitfor CONDITION [timeout S]", "assert CONDITION"), with the same states, result lines and trace. One
 * command, its first word picks the handler:
 *   dbgscript                         the script entry: the console's lines become steps; "run" runs them, "cancel"
 *                                     drops them
 *   dbgscript STEP | STEP | ...       a one-line script, run at once ('|' between the steps, never ';')
 *   dbgscript loadfile NAME [--quiet|--silent] [--continue]   (also "run NAME") a script file: one step a line, '#'
 *                                     and '//' lines and blank lines left out; looked for first in the remote folder's
 *                                     awdbg/ (the test harness's own, only while the remote console is on), then in
 *                                     the game's awdbg/ folder
 *   dbgscript status / list / stop (or cancel)
 * A FILE: a name relative to the script folders (no device, no absolute path, no ".."), at most 64 KiB, lines of at
 * most 255 characters. It is read once whole to check every step before any runs (a bad line refuses the script, named
 * by its line), then fed to the executor in parts of up to 64 steps (its batch limit), each part read line by line from
 * where the last stopped; one script at a time, no script inside a script (a macro, "call NAME WORDS", is read into
 * its place: MACROS below; a handler, "on EVENT call NAME WORDS", answers an event: HANDLERS below). Its step lines
 * name NAME:LINE. With the
 * remote console on, <remote folder>NAME.result gets every step's line (whatever the console's level), one append a
 * part, and the end line; the host reads it.
 * THE CONSOLE'S LEVEL: --quiet and --silent set aw_consolestream (the debug text switch, DEBUG-TEXT-STREAM-SWITCH-73) to
 * 1 or 0 for the script; whatever the script does to it, its level before the script is put back when the script ends,
 * fails or is stopped. A build without that setting runs the script at its level, said once.
 * COST: with no script running, nothing runs here (no frame work; one int test in the console's Enter key). */
#include "quakedef.h"
#include "aw_exec.h"
#include "aw_remote.h"
#include "aw_script.h"
#include "aw_scriptpath.h"
#include "aw_scriptmenu.h"
#include "aw_tryalloc.h"             /* the macro names' table (WHICH MACRO RUNS) */
#ifdef AMIGA
#include <proto/dos.h>                 /* dbgscript list: the folder's entries (as aw_save.c lists its saves) */
#else
#include <dirent.h>
#endif

extern int con_asked_reply;            /* console.c: > 0 while a reply a script asked for prints (the debug text switch) */

#include "aw_serial_source.h"
#define SCRIPT_FILE_MAX 65536          /* the largest script file */
#define SCRIPT_NAME 64
#define SCRIPT_RESULT 4096             /* the result lines kept for one append (a part's end, or when full) */

static struct {
    int on,has_level,stopped,keep_going,part,steps,ended,failed_steps,worst,line,wait_loaded;
    float level;
    unsigned long *checked;
    int parts,capacity;
    long offset;   /* where the next part starts in the file */
    double started;
    char name[MAX_OSPATH],path[MAX_OSPATH],result_name[SCRIPT_NAME+8];   /* result_name: in the remote folder */
    char next[SCRIPT_NAME];   /* the file the run goes on with when this one ends ("" none: AW_ScriptGoOn) */
} script;
static char result[SCRIPT_RESULT];static int result_len;
/* A RUN GOES THROUGH A FILE ONCE (aw_script.h AW_ScriptGoOn): the files the run went through, each the path the
 * script folders gave it (find_file: the same file under another name is the same path), a NUL after each, compared
 * without case (the Amiga's names); taken at the run's first go-on (a run in one file holds nothing), given back at
 * its end. WENT_FILES counts them, the first file included. */
static char *went;static long went_used,went_size;static int went_files;
static int sequence;                   /* the batch names: dbgsN-P (script N, part P); a name never runs twice */
static aw_exec_batch_t entry;static int entry_on;
void (*aw_script_editor)(int argc,char **argv);
typedef struct macro_table macro_table_t;   /* WHICH MACRO RUNS (below) */
static macro_table_t *macros;                /* NULL while no script runs */

/* A name a script file may have: letters, digits, '_', '-', '.' and '/' between folder names; no device (':'), no
 * absolute path, no "..". 1 when NAME is one. */
int AW_ScriptNameOk(const char *name)
{
    const char *p;int n=name?(int)strlen(name):0;
    if(n<1 || n>=SCRIPT_NAME || name[0]=='/' || name[n-1]=='/' || strstr(name,"..") || strstr(name,"//"))return 0;
    for(p=name;*p;p++)
        if(!((*p>='a' && *p<='z') || (*p>='A' && *p<='Z') || (*p>='0' && *p<='9') || *p=='_' || *p=='-' || *p=='.' ||
             *p=='/'))return 0;
    return 1;
}

/* Device paths are opt-in for script input only. Other users of
 * AW_ScriptNameOk and AW_ScriptFindFile keep relative names. */
static const char *input_name(const char *input,char *out)
{
    if(strchr(input,':'))return volume_name(input,out,MAX_OSPATH);
    if(snprintf(out,SCRIPT_NAME,"%s%s",input,strchr(input,'.')?"":".awdbg")>=SCRIPT_NAME ||
       !AW_ScriptNameOk(out))return "use a relative name or VOLUME:folder/file";
    return NULL;
}
static const char *origin_name(void)
{
    return strlen(script.name)<64?script.name:leaf_of(script.name);
}

/* One line of a script file: 0 = left out (blank, '#', "//"), 1 = a step (LINE trimmed in place) */
int AW_ScriptStepLine(char *line)
{
    int n;char *p=line;
    while(*p==' ' || *p=='\t')p++;
    n=(int)strlen(p);
    while(n>0 && (p[n-1]=='\n' || p[n-1]=='\r' || p[n-1]==' ' || p[n-1]=='\t'))n--;
    p[n]=0;
    if(p!=line)memmove(line,p,n+1);
    return n>0 && line[0]!='#' && !(line[0]=='/' && line[1]=='/');
}

static void say(const char *text)   /* a line the user asked for (the debug text switch lets it through) */
{
    con_asked_reply++;Con_Printf("%s",text);con_asked_reply--;
}

static void result_flush(void)
{
    if(result_len && script.result_name[0])AW_RemoteAppend(script.result_name,result,result_len);
    result_len=0;
}
static void result_add(const char *line)
{
    int n=(int)strlen(line);
    if(!script.result_name[0])return;
    if(result_len+n>SCRIPT_RESULT)result_flush();
    if(n>SCRIPT_RESULT){AW_RemoteAppend(script.result_name,line,n);return;}
    memcpy(result+result_len,line,n);result_len+=n;
}

static void level_restore(void)
{
    if(script.has_level)Cvar_SetValue("aw_consolestream",script.level);
    script.has_level=0;
}

void (*aw_script_ended)(const char *name,int state);   /* aw_script.h: the browser's chain (aw_scriptmenu.c) */
static void script_end(int state,const char *why)
{
    char text[400],t[24],name[MAX_OSPATH];
    snprintf(text,sizeof(text),"dbgscript %s done: %s (%d of %d steps ended, %d not completed)%s%s in %s s\n",
             script.name,AW_ExecStateName(state),script.ended,script.steps,script.failed_steps,why?"; ":"",why?why:"",
             AW_ExecSeconds(t,sizeof(t),realtime-script.started));
    result_add(text);result_add("end\n");result_flush();
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
    free(serial_text);serial_text=NULL;
#endif
    script.on=0;script.result_name[0]=0;
    free(script.checked);script.checked=NULL;
    if(macros){free(macros);macros=NULL;}   /* WHICH MACRO RUNS: nothing held once it ends */
    if(went)free(went);   /* the files it went through */
    went=NULL;went_used=went_size=0;went_files=0;
    level_restore();   /* the console's level from before the script, after the end line went out */
    say(text);
    snprintf(name,sizeof(name),"%s",script.name);   /* the chain may start the next script from its hook */
    if(aw_script_ended)aw_script_ended(name,state);
}

/* MACROS (the coordinator 2026-12-11): "call NAME [WORD ...]" in a script file puts the script file NAME (in the same
 * folders) in its place: its lines become steps there, each "$1" .. "$9" replaced by the call's words (a word in quotes
 * keeps its spaces), and a macro may call macros, up to 4 deep, never one already in its chain (the script itself
 * included). A macro closes the blocks it opens. Its steps report the call's line; a part never cuts a call (a call
 * that does not fit starts the next part; one longer than a part is refused). Expanded as the file is read, so the
 * check before the run sees every macro line. */
#define MACRO_DEPTH 4
#define MACRO_WORDS 9
static char macro_words[MACRO_DEPTH][AW_EXEC_STEP_TEXT+1],macro_line[MACRO_DEPTH][AW_EXEC_STEP_TEXT+3],
            macro_out[MACRO_DEPTH][AW_EXEC_STEP_TEXT+1],macro_name[MACRO_DEPTH][MAX_OSPATH];
static int find_file(const char *name,char *path,int size);
static int is_call(const char *line){return !strncmp(line,"call ",5) || !strcmp(line,"call");}

/* WHICH MACRO RUNS (DBGSCRIPT-SAYS-WHICH-SCRIPT-75). As a part fills, each call read into it is kept as the span of its
 * steps (the macro, the call as written, its line in the script); as a step of the part starts (aw_exec.h
 * AW_ExecStartHook) the macros it is outside of end and the ones it is in begin, outermost first. With the console's
 * level on (aw_consolestream 2: dbg verbose on, the default) each is one line, on the console and in the result file,
 * printed as the executor's own lines are (AW_ExecSay), so a line condition never sees it (a call's words are in it):
 *   dbgscript NAME: macro M begins (call M WORDS, at line L)       a nested one: (call M WORDS in P, at line L)
 *   dbgscript NAME: macro M ends                                    its part ended first: stops with its part: STATE
 * At a lower level none; at every level dbgscript status names the macros running, outermost first. A handler's batch
 * (ID.on-EVENT-R) is named by its own event line and is not followed here. The table is allocated as a script starts
 * and freed as it ends (about 2.3 KiB): nothing is held while no script runs, and a part with more calls than it keeps
 * runs the rest unnamed, said once. */
#define MACRO_SPANS 48
#define MACRO_TEXT 1536
#define MACRO_CALL 120   /* the call's words kept for its line */
typedef struct {int first,end,line,text;} macro_span_t;   /* steps first .. end-1 of the part; end -1: not complete */
struct macro_table {
    macro_span_t span[MACRO_SPANS];int spans,full,recording,used;
    char text[MACRO_TEXT];                    /* each span's macro name, then its call's words */
    int open[MACRO_DEPTH],opened;             /* the spans running now, outermost first */
};

static void macro_say(const char *text)
{
    cvar_t *v=Cvar_FindVar("aw_consolestream");
    if(v && v->value<2)return;   /* the console's level: on (2) only */
    result_add(text);AW_ExecSay(text);
}
/* a call read into the part being filled, its steps from FIRST on: its span (its end not known yet), or -1 */
static int span_add(int first,int number,const char *name,const char *call)
{
    macro_span_t *s;int n,c;
    if(!macros || !macros->recording)return -1;
    while(*call==' ')call++;
    n=(int)strlen(name)+1;c=(int)strlen(call);if(c>MACRO_CALL)c=MACRO_CALL;
    if(macros->spans>=MACRO_SPANS || macros->used+n+c+1>MACRO_TEXT){macros->full=1;return -1;}
    s=&macros->span[macros->spans];
    s->first=first;s->end=-1;s->line=number;s->text=macros->used;
    memcpy(macros->text+macros->used,name,n);macros->used+=n;
    memcpy(macros->text+macros->used,call,c);macros->text[macros->used+c]=0;macros->used+=c+1;
    return macros->spans++;
}
static const char *span_name(const macro_span_t *s){return macros->text+s->text;}
static const char *span_call(const macro_span_t *s){const char *p=span_name(s);return p+strlen(p)+1;}
/* the part filled with COUNT steps: only the spans whose steps are all in it (a call or block it gave back is read
 * again in the next part) */
static void spans_keep(int count)
{
    int i,k=0;
    for(i=0;i<macros->spans;i++)
        if(macros->span[i].end>macros->span[i].first && macros->span[i].end<=count)macros->span[k++]=macros->span[i];
    macros->spans=k;
}
/* the running macros that STEP is not in end, innermost first; STEP -1: all, the part ended in STATE */
static void macros_leave(int step,int state)
{
    char text[200];const macro_span_t *s;
    while(macros->opened){
        s=&macros->span[macros->open[macros->opened-1]];
        if(step>=0 && step>=s->first && step<s->end)break;
        macros->opened--;
        if(step<0 && state!=AW_EXEC_COMPLETED)
            snprintf(text,sizeof(text),"dbgscript %s: macro %s stops with its part: %s\n",script.name,span_name(s),
                     AW_ExecStateName(state));
        else snprintf(text,sizeof(text),"dbgscript %s: macro %s ends\n",script.name,span_name(s));
        macro_say(text);
    }
}
/* the executor's step start (aw_exec.h AW_ExecStartHook): the macros step STEP of the part B is in begin */
static void on_start(const aw_exec_batch_t *b,int step)
{
    char text[400];int i,k,is_open;const macro_span_t *s;
    if(!script.on || !macros || strncmp(b->id,"dbgs",4) || strchr(b->id,'.') || !b->origin[0])return;
    macros_leave(step,AW_EXEC_COMPLETED);
    for(i=0;i<macros->spans && macros->opened<MACRO_DEPTH;i++){
        s=&macros->span[i];
        if(step<s->first || step>=s->end)continue;
        for(is_open=0,k=0;k<macros->opened;k++)if(macros->open[k]==i)is_open=1;
        if(is_open)continue;
        if(macros->opened)
            snprintf(text,sizeof(text),"dbgscript %s: macro %s begins (call %s in %s, at line %d)\n",script.name,
                     span_name(s),span_call(s),span_name(&macros->span[macros->open[macros->opened-1]]),s->line);
        else snprintf(text,sizeof(text),"dbgscript %s: macro %s begins (call %s, at line %d)\n",script.name,
                      span_name(s),span_call(s),s->line);
        macros->open[macros->opened++]=i;
        macro_say(text);
    }
}

/* IN with each $D (1..9) replaced by WORD D into OUT (SIZE bytes); 0 refused (WHY) */
static int substitute(const char *in,char *out,int size,char **word,int words,char *why,int wsize)
{
    int n=0,d,k;
    for(;*in;in++){
        if(*in=='$' && in[1]>='1' && in[1]<='9'){
            d=in[1]-'1';
            if(d>=words){snprintf(why,wsize,"it uses $%d and the call gives %d word%s",d+1,words,words==1?"":"s");return 0;}
            k=(int)strlen(word[d]);
            if(n+k>=size){snprintf(why,wsize,"longer than 255 characters with the call's words");return 0;}
            memcpy(out+n,word[d],k);n+=k;in++;
            continue;
        }
        if(n+1>=size){snprintf(why,wsize,"longer than 255 characters with the call's words");return 0;}
        out[n++]=*in;
    }
    out[n]=0;
    return 1;
}

/* the call LINE (DEPTH deep; NUMBER its line in the script) into B: 1 added; 2 B is full; 0 refused (WHY) */
static int expand(aw_exec_batch_t *b,const char *line,int depth,int number,char *why,int size)
{
    char *w,*word[MACRO_WORDS+1],*name,path[MAX_OSPATH],step_why[200],sub[120],first[8];
    int words=0,i,mline=0,depth0=b->depth,r,len,span;FILE *f;
    if(depth>=MACRO_DEPTH){snprintf(why,size,"line %d: macros nested deeper than 4",number);return 0;}
    w=macro_words[depth];name=macro_name[depth];
    snprintf(w,AW_EXEC_STEP_TEXT+1,"%s",line+4);
    for(i=0;w[i];){   /* the words: spaces between them, a word in quotes keeps its spaces */
        while(w[i]==' ')w[i++]=0;
        if(!w[i])break;
        if(words>MACRO_WORDS){snprintf(why,size,"line %d: call takes a name and at most 9 words",number);return 0;}
        if(w[i]=='"'){word[words++]=w+i+1;i++;while(w[i] && w[i]!='"')i++;if(w[i])w[i++]=0;}
        else{word[words++]=w+i;while(w[i] && w[i]!=' ')i++;}
    }
    if(!words){snprintf(why,size,"line %d: call needs a script name",number);return 0;}
    if(input_name(word[0],name)){
        snprintf(why,size,"line %d: call: not a script name: %s",number,word[0]);return 0;}
    if(!Q_strcasecmp(name,script.name)){snprintf(why,size,"line %d: macro %s is the script itself",number,name);return 0;}
    for(i=0;i<depth;i++)if(!Q_strcasecmp(macro_name[i],name)){
        snprintf(why,size,"line %d: macro %s calls itself (through %s)",number,name,macro_name[0]);return 0;}
    if(!find_file(name,path,sizeof(path)) || (f=fopen(path,"rb"))==NULL){
        snprintf(why,size,"line %d: no macro %s",number,name);return 0;}
    span=span_add(b->count,number,name,line+4);   /* WHICH MACRO RUNS: kept only while a part fills */
    while(fgets(macro_line[depth],AW_EXEC_STEP_TEXT+3,f)){
        mline++;
        if(!strchr(macro_line[depth],'\n') && !feof(f)){
            fclose(f);snprintf(why,size,"line %d: macro %s line %d is longer than 255 characters",number,name,mline);return 0;}
        if(!AW_ScriptStepLine(macro_line[depth]))continue;
        if(!substitute(macro_line[depth],macro_out[depth],AW_EXEC_STEP_TEXT+1,word+1,words-1,sub,sizeof(sub))){
            fclose(f);snprintf(why,size,"line %d: macro %s line %d: %s",number,name,mline,sub);return 0;}
        if(is_call(macro_out[depth])){
            if((r=expand(b,macro_out[depth],depth+1,number,why,size))!=1){fclose(f);return r;}
            continue;
        }
        for(len=0;len<7 && macro_out[depth][len] && macro_out[depth][len]!=' ';len++)first[len]=macro_out[depth][len];
        first[len]=0;
        if(b->depth==depth0 && (!strcmp(first,"else") || !strcmp(first,"end") || !strcmp(first,"endif"))){
            fclose(f);snprintf(why,size,"line %d: macro %s line %d: %s outside the macro's own blocks",number,name,mline,first);
            return 0;}
        if(!AW_ExecAddStep(b,macro_out[depth],step_why,sizeof(step_why))){
            fclose(f);len=(int)strlen(macro_out[depth]);
            if(b->count<AW_EXEC_MAX_STEPS && b->used+2*(len+1)<=AW_EXEC_POOL){   /* room left: the line itself is bad */
                snprintf(why,size,"line %d: macro %s line %d: %s",number,name,mline,step_why);return 0;}
            return 2;
        }
        b->steps[b->count-1].line=number;
    }
    if(ferror(f)){fclose(f);snprintf(why,size,"line %d: macro read failed",number);return 0;}
    fclose(f);
    if(b->depth!=depth0){snprintf(why,size,"line %d: macro %s leaves a block open (or closes its caller's)",number,name);return 0;}
    if(span>=0)macros->span[span].end=b->count;
    return 1;
}

/* HANDLERS (the coordinator 2026-12-11; aw_exec.h EVENTS): "on EVENT call NAME [WORD ...]" in a script file, EVENT one
 * of messagebox, levelup, dialogue, death, arrest. Not a step: it holds for the whole script wherever it is written,
 * one handler an event. The check before the run reads every such line and builds its handler once (a macro that is
 * missing, does not close its blocks or has more steps than one batch refuses the script); when its event comes the
 * executor asks for it (handler_for) and it is read again then. */
static struct {int line;unsigned long checked;char call[AW_EXEC_STEP_TEXT+1];} handlers[AW_EXEC_EVENTS];   /* line 0: none */
static int is_on(const char *line){return !strncmp(line,"on ",3) || !strcmp(line,"on");}

/* an "on" line (NUMBER its line): its handler kept, the event's number returned; -1 refused (WHY) */
static int on_line(const char *line,int number,char *why,int size)
{
    char ev[16];const char *p=line+2;int e,n;
    while(*p==' ')p++;
    for(n=0;p[n] && p[n]!=' ' && n<15;n++)ev[n]=p[n];
    ev[n]=0;p+=n;
    while(*p==' ')p++;
    if((e=AW_ExecEventFind(ev))<0){
        snprintf(why,size,"line %d: on: not an event: %s (messagebox, levelup, dialogue, death, arrest)",number,ev);return -1;}
    if(!is_call(p) || !strcmp(p,"call")){snprintf(why,size,"line %d: on %s takes call NAME [WORD ...]",number,ev);return -1;}
    if(handlers[e].line){snprintf(why,size,"line %d: a second handler for %s (line %d has one)",number,ev,handlers[e].line);
                         return -1;}
    handlers[e].line=number;snprintf(handlers[e].call,sizeof(handlers[e].call),"%s",p);
    return e;
}

/* Only set during an editor preflight. Inspect the actual command, after retry and macro expansion. */
static int (*draft_allowed)(const char *);
static int draft_commands(const aw_exec_batch_t *b,int handler_line,char *why,int size)
{
    int i;
    if(!draft_allowed)return 1;
    for(i=0;i<b->count;i++)if(b->steps[i].kind==AW_EXEC_CMD && !draft_allowed(AW_ExecStepText(b,i))){
        snprintf(why,size,"line %d: over 20 debug words; split the command",handler_line?handler_line:b->steps[i].line);
        return 0;
    }
    return 1;
}

/* A disk may be exchanged between parts. Check the expanded steps as
 * preflight saw them, including nested calls and retry counts. One small
 * checksum per batch detects accidental edits without rereading a floppy
 * or retaining the entire expanded script in Fast RAM. */
static unsigned long batch_stamp(const aw_exec_batch_t *b)
{
    unsigned long h=2166136261UL;
    int i;
    for(i=0;i<b->count;i++){
        const unsigned char *p=(const unsigned char *)AW_ExecStepText(b,i);
        h=((h^b->steps[i].tries)*16777619UL)&0xffffffffUL;
        do{h=((h^*p)*16777619UL)&0xffffffffUL;}while(*p++);
    }
    return h;
}
static int remember_batch(const aw_exec_batch_t *b)
{
    if(script.parts==script.capacity){
        int capacity=script.capacity?2*script.capacity:8;
        unsigned long *next=AW_TryRealloc(script.checked,capacity*sizeof(*next));
        if(!next)return 0;
        script.checked=next;script.capacity=capacity;
    }
    script.checked[script.parts++]=batch_stamp(b);
    return 1;
}

/* every "on" line of F (read from its start), each handler built once into the staging batch; 0 refused (WHY) */
static int check_handlers(FILE *f,char *why,int size)
{
    char line[AW_EXEC_STEP_TEXT+3];int number=0,e,r;aw_exec_batch_t *b;
    if(script_seek(f,0,SEEK_SET)){snprintf(why,size,"it could not be read again");return 0;}
    while(script_gets(line,sizeof(line),f)){
        number++;
        if(!AW_ScriptStepLine(line) || !is_on(line))continue;
        if((e=on_line(line,number,why,size))<0)return 0;
        b=AW_ExecStage("check-on","script");
        if(!(r=expand(b,handlers[e].call,0,number,why,size)))return 0;
        if(r==2){snprintf(why,size,"line %d: the handler of %s has more steps than one batch of 64",number,
                          AW_ExecEventName(e));return 0;}
        if(!draft_commands(b,number,why,size))return 0;
        handlers[e].checked=batch_stamp(b);
    }
    if(script_error(f)){snprintf(why,size,"handler read failed");return 0;}
    return 1;
}

/* the executor's question (aw_exec.h AW_ExecHandlerHook): the running part's handler of EVENT into H */
static int handler_for(const aw_exec_batch_t *b,int event,aw_exec_batch_t *h,char *name,int size)
{
    char why[200];int r;
    if(!script.on || event<0 || event>=AW_EXEC_EVENTS || !handlers[event].line || strncmp(b->id,"dbgs",4) || !b->origin[0])
        return 0;
    snprintf(h->origin,sizeof(h->origin),"%s",origin_name());
    h->timeout=b->timeout;h->hang=b->hang;
    {
        void *window=edit_quiet();
        r=expand(h,handlers[event].call,0,handlers[event].line,why,sizeof(why));
        edit_restore(window);
    }
    if(r==1){
        if(!h->depth && batch_stamp(h)==handlers[event].checked){
            snprintf(name,size,"%s",macro_name[0]);return 1;}
        snprintf(name,size,"handler changed after preflight");return -1;
    }
    snprintf(name,size,"%s (the file changed while it ran)",r==2?"more steps than one batch":why);
    return -1;
}

/* the next part of the file from script.offset: up to 64 steps, as one batch. 1 submitted; 0 nothing left, or refused */
/* steps from F (at its position, after line *NUMBER) into B until B is full or the file ends. A part that fills up
 * inside an open block (if ... end) ends before that block's outermost if, so a part never cuts a block (the next part
 * starts at the if); a block longer than a part is refused. *NUMBER and *OFFSET follow the last line taken.
 * 2: a full part; 1: the file's end; 0: refused (WHY names the line). */
static int is_wait(const char *line){line+=strspn(line," \t");return !strncmp(line,"waitfor ",8);}
static int fill_part(FILE *f,aw_exec_batch_t *b,int *number,long *offset,char *why,int size)
{
    char line[AW_EXEC_STEP_TEXT+3],step_why[200];long at,starts[AW_EXEC_MAX_STEPS];int k,len,count0,used0,depth0,r;
    int last_plain=0;   /* the part's last step is a line of the file's own (not a macro call's) */
    for(;;){
        at=script_tell(f);
        if(!script_gets(line,sizeof(line),f))return 1;
        if(!strchr(line,'\n') && !script_eof(f)){snprintf(why,size,"line %d is longer than 255 characters",*number+1);return 0;}
        (*number)++;
        if(!AW_ScriptStepLine(line) || is_on(line)){*offset=script_tell(f);continue;}   /* (a handler is not a step: HANDLERS) */
        count0=b->count;used0=b->used;depth0=b->depth;
        if(is_call(line)){   /* a macro's steps, whole in this part or whole in the next */
            if(!(r=expand(b,line,0,*number,why,size)))return 0;
            if(r==1){for(k=count0;k<b->count;k++)starts[k]=at;*offset=script_tell(f);last_plain=0;continue;}
            b->count=count0;b->used=used0;b->depth=depth0;
            if(!count0){snprintf(why,size,"line %d: a macro call longer than one part of 64 steps",*number);return 0;}
        }
        else if(AW_ExecAddStep(b,line,step_why,sizeof(step_why))){
            starts[b->count-1]=at;b->steps[b->count-1].line=*number;
            *offset=script_tell(f);last_plain=1;continue;
        }
        else{
            len=(int)strlen(line);
            if(b->count<AW_EXEC_MAX_STEPS && b->used+2*(len+1)<=AW_EXEC_POOL){   /* room left: the line itself is bad */
                snprintf(why,size,"line %d: %s",*number,step_why);return 0;}
        }
        if(b->depth){   /* full inside a block: the part ends before its outermost if */
            k=b->open[0];
            if(!k){snprintf(why,size,"line %d: a block (if ... end) longer than one part of 64 steps",
                             b->steps[0].line);return 0;}
            b->count=k;b->depth=0;
            if(script_seek(f,starts[k],SEEK_SET)){snprintf(why,size,"the file could not be read again");return 0;}
            *number=b->steps[k].line-1;*offset=starts[k];
            return 2;
        }
        /* A WAIT STAYS WITH THE COMMAND BEFORE IT (DBGSCRIPT-PART-CUTS-COMMAND-FROM-WAIT-77, found with
         * RECORDER-150-COMMAND-PARTS-77): a waitfor reads the lines its step
         * before printed, which the next part's batch never sees; a part full at such a wait ends before that command,
         * and the next part starts with the two (a recorded macro's stretch and its wait cut apart timed out) */
        if(last_plain && b->count>1 && is_wait(line) && b->steps[b->count-1].kind==AW_EXEC_CMD){
            k=b->count-1;b->count=k;
            if(script_seek(f,starts[k],SEEK_SET)){snprintf(why,size,"the file could not be read again");return 0;}
            *number=b->steps[k].line-1;*offset=starts[k];
            return 2;
        }
        script_seek(f,at,SEEK_SET);(*number)--;   /* a full part: the next one starts at this line */
        return 2;
    }
}

static int go_on(void);   /* RECORDER-150-COMMAND-PARTS-77: the file the run goes on with (below check_file) */
static int part_submit(void)
{
    FILE *f;char id[AW_EXEC_ID],why[200],text[260];aw_exec_batch_t *b;long offset;int number,filled;
    void *window;
    /* RECORDER-150-COMMAND-PARTS-77: every checked part of the file ran and the run names its next file: that file is
     * checked whole first (its parts kept after the first file's, each checked again below as it is made), and the run
     * goes on with its first part, numbered after the first file's last */
    if(script.part==script.parts && script.next[0] && !go_on())return 0;
    window=edit_quiet();
    {
        const char *path=script.path;
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
        if(serial_text)path=serial_path;
#endif
        f=script_open(path);
        if(script_missing(f,path) || script_seek(f,script.offset,SEEK_SET)){
            if(f)script_close(f);
            edit_restore(window);script_end(AW_EXEC_FAILED,"the file could not be read again");return 0;
        }
    }
    snprintf(id,sizeof(id),"dbgs%d-%d",sequence,++script.part);
    b=AW_ExecStage(id,"script");
    snprintf(b->origin,sizeof(b->origin),"%s",origin_name());
    b->timeout=AW_EXEC_WAIT_MAX;b->on_error_continue=script.keep_going;
    number=script.line;offset=script.offset;
    if(macros){macros->spans=macros->used=macros->full=macros->opened=0;macros->recording=1;}
    filled=fill_part(f,b,&number,&offset,why,sizeof(why));
    if(macros){macros->recording=0;spans_keep(b->count);}
    if(script_error(f))filled=-1;
    if(script_close(f))filled=-1;
    edit_restore(window);
    if(filled<0){script_end(AW_EXEC_FAILED,"script read failed");return 0;}
    if(!filled){
        /* a line the check passed and the file no longer has: it changed while the script ran */
        snprintf(text,sizeof(text),"%s (the file changed while it ran)",why);
        script_end(AW_EXEC_FAILED,text);return 0;
    }
    if(!b->count || script.part>script.parts || (filled==2)!=(script.part<script.parts) ||
       batch_stamp(b)!=script.checked[script.part-1]){
        script_end(AW_EXEC_FAILED,"script or macro changed after preflight");return 0;}
    script.line=number;script.offset=offset;
    if(macros && macros->full){
        snprintf(text,sizeof(text),"dbgscript %s: part %d has more macro calls than the %d it names; the rest run "
                 "unnamed\n",script.name,script.part,MACRO_SPANS);
        macro_say(text);}
    return AW_ExecSubmit(b);
}

/* the executor's lines of the script's batches */
static void on_step(const aw_exec_batch_t *b,int step,const char *line)
{
    if(!script.on || strncmp(b->id,"dbgs",4) || !b->origin[0])return;
    (void)step;   /* every line, each try's too; the steps are counted at the part's end, by their last state */
    result_add(line);
}
static int worse(int a,int b)   /* the worse of two end states: cancelled, hang, timed-out, failed, completed */
{
    static const int order[]={AW_EXEC_COMPLETED,AW_EXEC_FAILED,AW_EXEC_TIMED_OUT,AW_EXEC_HANG,AW_EXEC_CANCELLED};
    int i,ra=0,rb=0;
    for(i=0;i<5;i++){if(order[i]==a)ra=i;if(order[i]==b)rb=i;}
    return ra>=rb?a:b;
}
static void on_end(const aw_exec_batch_t *b,int state,const char *line)
{
    if(!b->origin[0] || strncmp(b->id,"dbgs",4)){   /* a one-line script or the entry's: its end line is its result */
        return;
    }
    if(!script.on)return;
    if(macros)macros_leave(-1,state);   /* the macros its last steps were in (WHICH MACRO RUNS) */
    {int i,st;   /* the part's steps by their last state (a repeated step once): skipped is not "not completed" */
     for(i=0;i<b->count;i++){
        st=b->steps[i].state;
        if(st==AW_EXEC_SUBMITTED)continue;
        script.ended++;
        if(st!=AW_EXEC_COMPLETED && st!=AW_EXEC_SKIPPED)script.failed_steps++;
     }}
    result_add(line);result_flush();   /* a part's end: a quiet point for the append */
    script.worst=worse(script.worst,state);
    if(script.stopped){script_end(AW_EXEC_CANCELLED,"dbgscript stop");return;}
    if(state==AW_EXEC_CANCELLED || (state!=AW_EXEC_COMPLETED && (!script.keep_going || AW_ExecHandlerStopped()))){
        script_end(script.worst,NULL);return;}   /* (a handler that did not complete stops it, --continue or not) */
    if(script.part==script.parts && !script.next[0]){script_end(script.worst,NULL);return;}   /* (a next file: part_submit) */
    if(!part_submit() && script.on)script_end(AW_EXEC_FAILED,"the next part was refused");
}

/* the image's name for NAME (IMAGE-SCRIPT-NAMES-OVER-30-76; tools/macro_library.py image_name, the same rule): the
 * image's filesystem holds 30 bytes per name and the library up to 57, and the image step's palette overlay knows
 * .txt and .awr, so the build stores each library file in its own folder as STEM.awr (a recording) or STEM.txt (the
 * rest), and a name still over 30 bytes as h + the FNV-1a 32 hash of the whole NAME in lower case, 8 hex digits, +
 * that extension. 1: OUT set to a name other than NAME; 0: none (or OUT is too small). The kept part of NAME is copied
 * with memcpy, never a precision star in a format (ENGINE-FPU-UNIMPL-31: tests/test_exec.py keeps them out of here). */
static int image_name(const char *name,char *out,int size)
{
    const char *leaf=strrchr(name,'/'),*ext,*kept,*p;unsigned long h=2166136261UL;int stem,dir,n,k;
    leaf=leaf?leaf+1:name;
    dir=(int)(leaf-name);
    ext=strrchr(leaf,'.');
    stem=ext?(int)(ext-leaf):(int)strlen(leaf);
    kept=(ext && !Q_strcasecmp((char *)ext,(char *)".awr"))?".awr":".txt";
    k=(int)strlen(kept);
    if(stem+k<=30){
        if(ext && !Q_strcasecmp((char *)ext,(char *)kept))return 0;   /* stored under its own name */
        n=dir+stem;
        if(n+k>=size)return 0;
        memcpy(out,name,n);memcpy(out+n,kept,k+1);
        return 1;
    }
    for(p=name;*p;p++){
        unsigned char c=(unsigned char)*p;
        if(c>='A' && c<='Z')c=(unsigned char)(c+32);
        h=((h^c)*16777619UL)&0xffffffffUL;
    }
    if(dir>=size)return 0;
    memcpy(out,name,dir);
    return snprintf(out+dir,size-dir,"h%08lx%s",h,kept)<size-dir;
}
/* DBG-READMAP-ROUTE-77: the same rule for another reader of the library's files (aw_interact.c dbg goto waypoint) */
int AW_ScriptImageName(const char *name,char *out,int size);
int AW_ScriptImageName(const char *name,char *out,int size){return image_name(name,out,size);}

/* NAME's file: the remote folder's awdbg/ first (only while the remote console is on: elsewhere the volume does not
 * exist, and looking would ask the player to insert it), then the game's awdbg/; each under NAME, then under its
 * image name when NAME is too long for the image (image_name). 1 found (PATH set). */
static int find_file(const char *name,char *path,int size)
{
    FILE *f;char sub[2][SCRIPT_NAME+8],alt[SCRIPT_NAME+8];int i,n=1;
    if(strchr(name,':')){
        if((int)strlen(name)>=size || !filesystem_path(name) || !(f=fopen(name,"rb")))return 0;
        fclose(f);strcpy(path,name);return 1;
    }
    if(snprintf(sub[0],sizeof(sub[0]),"awdbg/%s",name)>=(int)sizeof(sub[0]))return 0;
    if(image_name(name,alt,sizeof(alt)) && snprintf(sub[1],sizeof(sub[1]),"awdbg/%s",alt)<(int)sizeof(sub[1]))n=2;
    for(i=0;i<n;i++){
        if(AW_RemoteLogging()){
            AW_RemotePath(path,size,sub[i]);
            if((f=fopen(path,"rb"))!=NULL){fclose(f);return 1;}
        }
        if(snprintf(path,size,"%s/%s",com_gamedir,sub[i])>=size)continue;
        if((f=fopen(path,"rb"))!=NULL){fclose(f);return 1;}
    }
    return 0;
}

/* every line checked before any runs (a fresh batch per 64 steps, in the executor's staging batch: nothing runs or
 * arrives while this reads); the step count. -1: refused, WHY names the line */
static int check_file(const char *path,char *why,int size,int remember)
{
    aw_exec_batch_t *scratch;FILE *f=script_open(path);
    int number=0,steps=0,r;long length,offset=0;
    if(script_missing(f,path)){snprintf(why,size,"it could not be read");return -1;}
    if(script_seek(f,0,SEEK_END) || (length=script_tell(f))<0 || script_seek(f,0,SEEK_SET)){
        script_close(f);snprintf(why,size,"script seek failed");return -1;}
    if(length>SCRIPT_FILE_MAX){script_close(f);snprintf(why,size,"it is %ld bytes, over 65536",length);return -1;}
    do{   /* the parts exactly as the run will make them */
        scratch=AW_ExecStage("check","script");
        if(!(r=fill_part(f,scratch,&number,&offset,why,size))){script_close(f);return -1;}
        if(script_error(f)){script_close(f);snprintf(why,size,"script read failed");return -1;}
        if(!draft_commands(scratch,0,why,size)){script_close(f);return -1;}
        if(remember && !remember_batch(scratch)){
            script_close(f);snprintf(why,size,"not enough memory to check script parts");return -1;}
        steps+=scratch->count;
    }while(r==2);
    if(scratch->depth){script_close(f);snprintf(why,size,"line %d: an %s without its end",scratch->steps[scratch->open[0]].line,
                                          scratch->steps[scratch->open[0]].kind==AW_EXEC_UNTIL?"until":"if");return -1;}
    if(!check_handlers(f,why,size)){script_close(f);return -1;}
    script_close(f);
    if(!steps){snprintf(why,size,"it has no steps");return -1;}
    return steps;
}

/* RECORDER-150-COMMAND-PARTS-77 (aw_script.h AW_ScriptGoOn): the file the run goes on with, checked whole as the
 * first was (its parts' checksums kept after the first file's, as part_submit checks each part it makes), made the
 * script's file from its first line on; 0 refused (the script ended, its done line says why) */
/* A RUN GOES THROUGH A FILE ONCE (above): room for PATH in the files the run went through (0: no memory); PATH kept
 * there (0: no memory); 1 when the run went through PATH's file */
static int went_room(const char *path)
{
    long n=(long)strlen(path)+1,want;char *grown;
    if(went_used+n<=went_size)return 1;
    for(want=went_size?went_size*2:512;want<went_used+n;want*=2);
    if(!(grown=(char *)AW_TryRealloc(went,(unsigned long)want)))return 0;
    went=grown;went_size=want;
    return 1;
}
static int went_keep(const char *path)
{
    long n=(long)strlen(path)+1;
    if(!went_room(path))return 0;
    memcpy(went+went_used,path,n);went_used+=n;went_files++;
    return 1;
}
static int went_through(const char *path)
{
    long at;
    for(at=0;at<went_used;at+=(long)strlen(went+at)+1)if(!Q_strcasecmp(went+at,(char *)path))return 1;
    return 0;
}
static int go_on(void)
{
    char name[SCRIPT_NAME],why[240],text[512];int steps;void *window;
#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
    free(serial_text);serial_text=NULL;
#endif
    snprintf(name,sizeof(name),"%s",script.next);script.next[0]=0;
    memset(handlers,0,sizeof(handlers));   /* the next file's "on" lines are its own (a recorded part has none) */
    window=edit_quiet();
    if(!find_file(name,script.path,sizeof(script.path))){
        edit_restore(window);
        snprintf(text,sizeof(text),"its next file %s is not in the script folders",name);
        script_end(AW_EXEC_FAILED,text);return 0;}
    /* the file found again as AW_ScriptGoOn took it; one it went through stops the run here too (never runs twice) */
    if(went_through(script.path) || went_files>=AW_SCRIPT_FILES_MAX || !went_keep(script.path)){
        edit_restore(window);
        snprintf(text,sizeof(text),"its next file %s %s",name,
                 AW_ScriptGoOnWhy(went_through(script.path)?AW_SCRIPT_GOON_AGAIN:went_files>=AW_SCRIPT_FILES_MAX?
                                  AW_SCRIPT_GOON_MANY:AW_SCRIPT_GOON_MEMORY));
        script_end(AW_EXEC_FAILED,text);return 0;}
    steps=check_file(script.path,why,sizeof(why),1);
    edit_restore(window);
    if(steps<0){
        snprintf(text,sizeof(text),"its next file %s refused: %s",name,why);script_end(AW_EXEC_FAILED,text);return 0;}
    script.steps+=steps;script.offset=0;script.line=0;
    snprintf(text,sizeof(text),"dbgscript %s goes on with %s: %d steps from %s\n",script.name,name,steps,script.path);
    result_add(text);say(text);
    return 1;
}
int AW_ScriptGoOn(const char *name)
{
    char path[MAX_OSPATH];
    if(!script.on || !name || !AW_ScriptNameOk(name) || !find_file(name,path,sizeof(path)))return AW_SCRIPT_GOON_NONE;
    if(!went_files && !went_keep(script.path))return AW_SCRIPT_GOON_MEMORY;   /* the first file, at the first go-on */
    if(went_through(path))return AW_SCRIPT_GOON_AGAIN;
    if(went_files>=AW_SCRIPT_FILES_MAX)return AW_SCRIPT_GOON_MANY;
    if(!went_room(path))return AW_SCRIPT_GOON_MEMORY;   /* its place held now: go_on keeps it as it switches */
    snprintf(script.next,sizeof(script.next),"%s",name);
    return AW_SCRIPT_GOON_TAKEN;
}
const char *AW_ScriptGoOnWhy(int code)
{
    static char text[120];
    switch(code){
    case AW_SCRIPT_GOON_AGAIN:return "ran in this run already (the parts go round: a part names a part the run went "
                                     "through before; a file runs once a run)";
    case AW_SCRIPT_GOON_MANY:
        snprintf(text,sizeof(text),"would be file %d of the run, over the %d one run goes through",
                 AW_SCRIPT_FILES_MAX+1,AW_SCRIPT_FILES_MAX);
        return text;
    case AW_SCRIPT_GOON_MEMORY:return "is not taken: no memory to keep the files the run went through";
    default:return "";
    }
}

int AW_ScriptCheckDraft(const char *name,const char *path,int (*allowed)(const char *),char *why,int size)
{
    char previous[MAX_OSPATH];int n;
    if(entry_on || script.on || AW_ExecActive()){snprintf(why,size,"script or batch busy");return 0;}
    memcpy(previous,script.name,sizeof(previous));
    snprintf(script.name,sizeof(script.name),"%s",name);
    memset(handlers,0,sizeof(handlers));
    draft_allowed=allowed;
    n=check_file(path,why,size,0);
    draft_allowed=NULL;
    memset(handlers,0,sizeof(handlers));
    memcpy(script.name,previous,sizeof(previous));
    return n>0;
}

#if defined(AW_SERIAL_DEBUG) && AW_SERIAL_DEBUG
/* Ownership transfers on entry, including refusals. No guest pathname from the wire. */
int AW_ScriptFromSerial(char *bytes,long length,unsigned long token,char *why,int size)
{
    int steps;
    cvar_t *v;
    if(!bytes || length<1 || length>SCRIPT_FILE_MAX || memchr(bytes,0,length) ||
       entry_on || script.on || AW_ExecActive() || AW_RecorderWaits()){
        free(bytes);snprintf(why,size,"bad script or busy");return 0;
    }
    memset(&script,0,sizeof(script));memset(handlers,0,sizeof(handlers));
    snprintf(script.name,sizeof(script.name),"serial-%08lx.awdbg",token);
    strcpy(script.path,serial_path);
    serial_text=bytes;serial_size=length;
    steps=check_file(serial_path,why,size,1);
    if(steps<0){
        free(script.checked);script.checked=NULL;
        free(serial_text);serial_text=NULL;return 0;
    }
    script.steps=steps;script.started=realtime;script.worst=AW_EXEC_COMPLETED;script.on=1;sequence++;
    if(macros)free(macros);
    macros=AW_TryCalloc(1,sizeof(*macros));
    v=Cvar_FindVar("aw_consolestream");
    if(v){script.has_level=1;script.level=v->value;}
    if(part_submit())return 1;
    if(script.on)script_end(AW_EXEC_FAILED,"its first part was refused");
    snprintf(why,size,"first part refused");return 0;
}
#endif

static void load(int argc,char **argv)
{
    char name[MAX_OSPATH],why[240],text[448];int i,steps,quiet=-1;cvar_t *v;FILE *f;
    if(script.on || AW_ExecActive()){say("dbgscript: a script or batch is running (one at a time); dbgscript stop\n");return;}
    if(argc<3){say("Usage: dbgscript loadfile NAME [--quiet|--silent] [--continue] [--loaded]\n");return;}
    memset(&script,0,sizeof(script));memset(handlers,0,sizeof(handlers));
    for(i=3;i<argc;i++){
        if(!Q_strcasecmp(argv[i],"--quiet"))quiet=1;
        else if(!Q_strcasecmp(argv[i],"--silent"))quiet=0;
        else if(!Q_strcasecmp(argv[i],"--continue"))script.keep_going=1;
        else if(!Q_strcasecmp(argv[i],"--loaded"))script.wait_loaded=1;   /* DBG-SCRIPT-MENU-PLAYTHROUGH-76 */
        else{snprintf(text,sizeof(text),"dbgscript: not an option: %s (--quiet, --silent, --continue, --loaded)\n",
                      argv[i]);
             say(text);return;}
    }
    {
        const char *error=input_name(argv[2],name);
        void *window;
        if(error){
            snprintf(text,sizeof(text),"dbgscript: not a script name: %s (%s)\n",argv[2],error);say(text);return;}
        window=edit_quiet();
        if(!find_file(name,script.path,sizeof(script.path))){
            if(strchr(name,':'))snprintf(text,sizeof(text),"dbgscript: %s: %s\n",name,
                                         disk_error("file or disk unavailable"));
            else snprintf(text,sizeof(text),"dbgscript: not found: %s (the remote folder's awdbg/%s, the game's awdbg/)\n",
                          name,AW_RemoteLogging()?"":" not looked in: the remote console is off;");
            edit_restore(window);say(text);return;
        }
        strcpy(script.name,name);
        steps=check_file(script.path,why,sizeof(why),1);
        edit_restore(window);
        if(steps<0){
            free(script.checked);script.checked=NULL;
            snprintf(text,sizeof(text),"dbgscript %s refused: %s (nothing of it runs)\n",name,why);say(text);return;}
    }
    script.steps=steps;script.started=realtime;script.worst=AW_EXEC_COMPLETED;script.on=1;sequence++;
    if(macros)free(macros);
    if(!(macros=AW_TryCalloc(1,sizeof(*macros))))   /* WHICH MACRO RUNS: freed at the script's end */
        say("dbgscript: not enough memory to name its macros; they run unnamed\n");
    if(AW_RemoteLogging()){   /* the host's result file, started empty */
        /* Never propagate a device prefix into a remote write. */
        if(strchr(name,':')){
            unsigned long tag=0;
            for(i=0;name[i];i++)tag=(tag*33+(unsigned char)name[i])&0xffffffffUL;
            snprintf(script.result_name,sizeof(script.result_name),"disk-%08lx.result",tag);
        }else{   /* input_name bounded relative names to SCRIPT_NAME - 1 */
            strcpy(script.result_name,name);strcat(script.result_name,".result");
        }
        for(i=0;script.result_name[i];i++)if(script.result_name[i]=='/')script.result_name[i]='-';
        AW_RemotePath(text,sizeof(text),script.result_name);
        if((f=fopen(text,"wb"))!=NULL)fclose(f);
        else script.result_name[0]=0;
    }
    v=Cvar_FindVar("aw_consolestream");
    if(v){script.has_level=1;script.level=v->value;if(quiet>=0)Cvar_SetValue("aw_consolestream",(float)quiet);}
    else if(quiet>=0)say("dbgscript: this build has no aw_consolestream; the console's level stays\n");
    if(script.wait_loaded)script.steps++;   /* --loaded: its wait below is a step of the run */
    snprintf(text,sizeof(text),"dbgscript %s started: %d steps from %s\n",name,script.steps,script.path);
    result_add(text);say(text);
    if(script.wait_loaded){
        /* --loaded (DBG-SCRIPT-MENU-PLAYTHROUGH-76, the script browser: a script started right after the map or the save
         * it starts from): its first part waits for the game in play, as its own step before the file's (part 0, one
         * step), so the file's parts are the ones the check made */
        aw_exec_batch_t *b;char id[AW_EXEC_ID];
        snprintf(id,sizeof(id),"dbgs%d-0",sequence);
        b=AW_ExecStage(id,"script");
        snprintf(b->origin,sizeof(b->origin),"%s",origin_name());
        b->timeout=AW_EXEC_WAIT_MAX;
        if(AW_ExecAddStep(b,"waitfor loaded timeout 300",why,sizeof(why)) && AW_ExecSubmit(b))return;
        script_end(AW_EXEC_FAILED,"its wait for the game was refused");return;
    }
    if(!part_submit() && script.on)script_end(AW_EXEC_FAILED,"its first part was refused");
}

static void status(void)
{
    char text[600],chain[300];int i,n;
    if(!script.on){say(entry_on?"dbgscript: the script entry is open\n":"No script is running.\n");return;}
    chain[0]=0;   /* the macros running, outermost first (WHICH MACRO RUNS) */
    if(macros && macros->opened){
        snprintf(chain,sizeof(chain),", in macro ");
        for(i=0;i<macros->opened;i++){n=(int)strlen(chain);
            snprintf(chain+n,sizeof(chain)-n,"%s%s",i?" > ":"",span_name(&macros->span[macros->open[i]]));}
        n=(int)strlen(chain);
        snprintf(chain+n,sizeof(chain)-n," (the call at line %d)",macros->span[macros->open[0]].line);
    }
    snprintf(text,sizeof(text),"Script %s: running, %d of %d steps ended, part %d, at line %d%s\n",script.name,
             script.ended+AW_ExecEnded(),script.steps,script.part,script.line,chain);   /* the parts before, and this one's */
    say(text);
}

/* the script browser (aw_scriptmenu.c, set by AW_ScriptMenuInit; NULL without it): dbg script menu WORDS and the
 * library's rows dbg script list shows (aw_script.h) */
void (*aw_script_menu)(const char *words);
int (*aw_script_menu_list)(const char *words);
/* the script files of the script folders' top level (aw_script.h AW_ScriptFolderWalk): the remote folder's awdbg/
 * (only while the remote console is on), then the game's */
static int folder_file(const char *name)   /* 1 when NAME is a script file's */
{
    int n=(int)strlen(name);
    return n>6 && !Q_strcasecmp((char *)name+n-6,".awdbg");
}
int AW_ScriptFolderWalk(void (*each)(void *ctx,int remote,const char *file),void *ctx)
{
    char folder[MAX_OSPATH];int pass,found=0;
#ifdef AMIGA
    BPTR lock;struct FileInfoBlock info;
#else
    DIR *dir;struct dirent *e;
#endif
    for(pass=0;pass<2;pass++){
        if(!pass && !AW_RemoteLogging())continue;
        if(!pass)AW_RemotePath(folder,sizeof(folder),"awdbg");
        else if(snprintf(folder,sizeof(folder),"%s/awdbg",com_gamedir)>=(int)sizeof(folder))continue;
#ifdef AMIGA
        if(!(lock=Lock(folder,ACCESS_READ)))continue;
        if(Examine(lock,&info))while(ExNext(lock,&info))
            if(info.fib_DirEntryType<0 && folder_file((const char *)info.fib_FileName)){
                found++;each(ctx,!pass,(const char *)info.fib_FileName);}
        UnLock(lock);
#else
        if(!(dir=opendir(folder)))continue;
        while((e=readdir(dir))!=NULL)if(folder_file(e->d_name)){found++;each(ctx,!pass,e->d_name);}
        closedir(dir);
#endif
    }
    return found;
}
/* DBG-SCRIPT-MENU-PLAYTHROUGH-76 (aw_script.h): a script's title row among its first lines */
int AW_ScriptTitleOf(const char *name,char *title,int size)
{
    char path[MAX_OSPATH],line[300];FILE *f;int n,got=0;
    if(size>0)title[0]=0;
    if(!AW_ScriptFindFile(name,path,sizeof(path)) || !(f=fopen(path,"rb")))return 0;
    for(n=0;n<48 && !got && fgets(line,sizeof(line),f);n++){
        if(line[0]=='#' && line[1]=='%' && !strncmp(line+2," end",4))break;   /* the header's end (no '%' text) */
        got=AW_SmTitleLine(line,title,size);
    }
    fclose(f);
    return got;
}
static void list_name(void *ctx,int remote,const char *name)   /* one script file of a folder, with its title */
{
    char text[300],title[AW_SM_TITLE];(void)ctx;
    if(!AW_ScriptTitleOf(name,title,sizeof(title)))AW_SmReadable(name,title,sizeof(title));
    snprintf(text,sizeof(text),"%s %-30s %s\n",remote?"remote:":"game:  ",name,title);say(text);
}
/* dbg script list [WORDS]: the folders' own scripts by name and title, then the library's (awdbg/menu.idx): counted,
 * or with WORDS each one they find (by title, name or rung) */
static void list(const char *words)
{
    int shown=AW_ScriptFolderWalk(list_name,NULL);
    if(aw_script_menu_list)shown+=aw_script_menu_list(words);
    if(!shown)say("No script files (the remote folder's awdbg/, the game's awdbg/).\n");
}

static void stop(void)
{
    if(entry_on){entry_on=0;say("dbgscript: the script entry is closed, its steps dropped\n");return;}
    if(!script.on){
        if(AW_ExecActive()){AW_ExecCancel("dbgscript stop");return;}
        say("No script is running.\n");return;}
    script.stopped=1;
    if(AW_ExecActive())AW_ExecCancel("dbgscript stop");
    if(script.on)script_end(AW_EXEC_CANCELLED,"dbgscript stop");
}

/* the macro recorder (aw_recorder.c, GAME-RECORDER-61): a script runs; a file beside the scripts (a macro's recording,
 * NAME.awr) where a script NAME would be found; the running script stopped, as dbgscript stop */
int AW_ScriptRunning(void){return script.on;}
int AW_ScriptFindFile(const char *name,char *path,int size){return AW_ScriptNameOk(name) && find_file(name,path,size);}
void AW_ScriptStop(void){if(script.on || AW_ExecActive())stop();}

/* the steps of a one-line script, '|' between them */
static void one_line(const char *text)
{
    char id[AW_EXEC_ID],step[AW_EXEC_STEP_TEXT+1],why[200],line[300];aw_exec_batch_t *b;const char *p=text,*bar;
    int n,k=0;
    if(script.on || AW_ExecActive()){say("dbgscript: a script or batch is running (one at a time); dbgscript stop\n");
                                     return;}
    snprintf(id,sizeof(id),"dbgl%d",++sequence);
    b=AW_ExecStage(id,"script");
    while(*p){
        bar=strchr(p,'|');n=bar?(int)(bar-p):(int)strlen(p);k++;
        if(n>AW_EXEC_STEP_TEXT){snprintf(line,sizeof(line),"dbgscript refused: step %d is longer than 255 characters\n",
                                         k);say(line);return;}
        memcpy(step,p,n);step[n]=0;
        if(!AW_ExecAddStep(b,step,why,sizeof(why))){
            snprintf(line,sizeof(line),"dbgscript refused: step %d: %s\n",k,why);say(line);return;}
        p+=n;if(*p=='|')p++;
    }
    AW_ExecSubmit(b);
}

/* the console's Enter key (keys.c): 1 when the script entry took the line */
int AW_ScriptEntryLine(const char *line)
{
    char why[200],text[320];
    if(!entry_on)return 0;
    while(*line==' ')line++;
    if(!Q_strcasecmp((char *)line,"run")){
        entry_on=0;
        if(!entry.count){say("dbgscript: no steps to run\n");return 1;}
        if(AW_ExecActive()){say("dbgscript: a batch is running (one at a time); the steps are dropped\n");return 1;}
        AW_ExecSubmit(&entry);return 1;
    }
    if(!Q_strcasecmp((char *)line,"cancel") || !Q_strcasecmp((char *)line,"stop")){stop();return 1;}
    if(!*line)return 1;
    if(AW_ExecAddStep(&entry,line,why,sizeof(why)))snprintf(text,sizeof(text),"  %d: %s\n",entry.count,line);
    else snprintf(text,sizeof(text),"  refused: %s\n",why);
    say(text);
    return 1;
}

/* dbgscript (and dbg script: aw_console.c hands it the words after "script") */
void AW_ScriptCommand(const char *args)
{
    char work[300],*argv[8],*p;int argc=0;
    memset(argv,0,sizeof(argv));
    while(*args==' ')args++;
    if(!*args){
        if(script.on || AW_ExecActive()){say("dbgscript: a script or batch is running (one at a time)\n");return;}
        snprintf(work,sizeof(work),"dbge%d",++sequence);AW_ExecBatchInit(&entry,work,"script");entry_on=1;
        say("dbgscript: the script entry is open: one step a line; 'run' runs them, 'cancel' drops them\n");return;
    }
    snprintf(work,sizeof(work),"%s",args);
    for(p=work;*p && argc<8;){
        while(*p==' ')*p++=0;
        if(!*p)break;
        if(argc==1 && *p=='"' && (!Q_strcasecmp(argv[0],"run") || !Q_strcasecmp(argv[0],"loadfile"))){
            argv[argc++]=++p;
            while(*p && *p!='"')p++;
            if(!*p || (p[1] && p[1]!=' ')){say("dbgscript: invalid quoted file name\n");return;}
            *p++=0;
        }else{
            argv[argc++]=p;
            while(*p && *p!=' ')p++;
        }
    }
    if(!argc)return;
    if(!Q_strcasecmp(argv[0],"editor") && aw_script_editor){
        if(entry_on || script.on || AW_ExecActive()){say("dbgscript editor: finish the current entry, script or batch first\n");return;}
        if(argc>=3 && !Q_strcasecmp(argv[1],"load")){
            const char *path=args+6;char filename[MAX_OSPATH];int n;
            while(*path==' ')path++;
            path+=4;while(*path==' ')path++;
            n=(int)strlen(path);
            while(n && path[n-1]==' ')n--;
            if(n>=2 && path[0]=='"' && path[n-1]=='"'){path++;n-=2;}
            if(!n || n>=MAX_OSPATH){say("Editor: missing or overlong path\n");return;}
            memcpy(filename,path,n);filename[n]=0;argv[2]=filename;aw_script_editor(3,argv);return;
        }
        aw_script_editor(argc,argv);return;
    }
    if(!Q_strcasecmp(argv[0],"loadfile") || !Q_strcasecmp(argv[0],"run")){
        char *full[10];int i;
        memset(full,0,sizeof(full));full[0]="dbgscript";for(i=0;i<argc && i<9;i++)full[i+1]=argv[i];
        if(argc==1 && !Q_strcasecmp(argv[0],"run")){   /* the entry's steps; no entry open: how to use it */
            if(!AW_ScriptEntryLine("run"))say("Usage: dbgscript run NAME, or dbgscript alone, the steps, then run\n");
            return;}
        load(argc+1,full);return;
    }
    if(argc==1 && !Q_strcasecmp(argv[0],"status")){status();return;}
    if(!Q_strcasecmp(argv[0],"list")){   /* list [WORDS]: the words after it as typed */
        const char *w=args+4;while(*w==' ')w++;
        list(*w?w:NULL);return;}
    /* dbg script menu [WORDS] (DBG-SCRIPT-MENU-PLAYTHROUGH-76): the script browser, as dbg scriptmenu */
    if(!Q_strcasecmp(argv[0],"menu") && aw_script_menu){const char *w=args+4;while(*w==' ')w++;aw_script_menu(w);return;}
    if(argc==1 && (!Q_strcasecmp(argv[0],"stop") || !Q_strcasecmp(argv[0],"cancel"))){stop();return;}
    one_line(args);
}

static void script_command(void)
{
    AW_ScriptCommand(Cmd_Argc()>1?Cmd_Args():"");
}
/* dbg script ...: the words after "script", as typed */
static void dbg_script(void)
{
    const char *p=Cmd_Args();
    while(*p==' ')p++;
    if(!Q_strncasecmp((char *)p,"script",6))p+=6;
    AW_ScriptCommand(p);
}

void AW_ScriptInit(void)
{
    extern int (*aw_script_entry)(const char *line);   /* keys.c */
    extern void (*aw_dbg_script)(void);                /* aw_console.c */
    Cmd_AddCommand("dbgscript",script_command);
    aw_script_entry=AW_ScriptEntryLine;aw_dbg_script=dbg_script;
    AW_ExecStepHook=on_step;AW_ExecEndHook=on_end;AW_ExecHandlerHook=handler_for;AW_ExecStartHook=on_start;
}
