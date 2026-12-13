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
#ifdef AMIGA
#include <proto/dos.h>                 /* dbgscript list: the folder's entries (as aw_save.c lists its saves) */
#else
#include <dirent.h>
#endif

extern int con_asked_reply;            /* console.c: > 0 while a reply a script asked for prints (the debug text switch) */

#define SCRIPT_FILE_MAX 65536          /* the largest script file */
#define SCRIPT_NAME 64
#define SCRIPT_RESULT 4096             /* the result lines kept for one append (a part's end, or when full) */

static struct {
    int on,has_level,stopped,keep_going,part,steps,ended,failed_steps,worst,line;
    float level;
    long offset;   /* where the next part starts in the file */
    double started;
    char name[SCRIPT_NAME],path[MAX_OSPATH],result_name[SCRIPT_NAME+8];   /* result_name: in the remote folder */
} script;
static char result[SCRIPT_RESULT];static int result_len;
static int sequence;                   /* the batch names: dbgsN-P (script N, part P); a name never runs twice */
static aw_exec_batch_t entry;static int entry_on;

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

static void script_end(int state,const char *why)
{
    char text[400],t[24];
    snprintf(text,sizeof(text),"dbgscript %s done: %s (%d of %d steps ended, %d not completed)%s%s in %s s\n",
             script.name,AW_ExecStateName(state),script.ended,script.steps,script.failed_steps,why?"; ":"",why?why:"",
             AW_ExecSeconds(t,sizeof(t),realtime-script.started));
    result_add(text);result_add("end\n");result_flush();
    script.on=0;script.result_name[0]=0;
    level_restore();   /* the console's level from before the script, after the end line went out */
    say(text);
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
            macro_out[MACRO_DEPTH][AW_EXEC_STEP_TEXT+1],macro_name[MACRO_DEPTH][SCRIPT_NAME];
static int find_file(const char *name,char *path,int size);
static int is_call(const char *line){return !strncmp(line,"call ",5) || !strcmp(line,"call");}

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
    int words=0,i,mline=0,depth0=b->depth,r,len;FILE *f;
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
    if(snprintf(name,SCRIPT_NAME,"%s%s",word[0],strchr(word[0],'.')?"":".awdbg")>=SCRIPT_NAME || !AW_ScriptNameOk(name)){
        snprintf(why,size,"line %d: call: not a script name: %s",number,word[0]);return 0;}
    if(!strcmp(name,script.name)){snprintf(why,size,"line %d: macro %s is the script itself",number,name);return 0;}
    for(i=0;i<depth;i++)if(!strcmp(macro_name[i],name)){
        snprintf(why,size,"line %d: macro %s calls itself (through %s)",number,name,macro_name[0]);return 0;}
    if(!find_file(name,path,sizeof(path)) || (f=fopen(path,"rb"))==NULL){
        snprintf(why,size,"line %d: no macro %s",number,name);return 0;}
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
    fclose(f);
    if(b->depth!=depth0){snprintf(why,size,"line %d: macro %s leaves a block open (or closes its caller's)",number,name);return 0;}
    return 1;
}

/* HANDLERS (the coordinator 2026-12-11; aw_exec.h EVENTS): "on EVENT call NAME [WORD ...]" in a script file, EVENT one
 * of messagebox, levelup, dialogue, death, arrest. Not a step: it holds for the whole script wherever it is written,
 * one handler an event. The check before the run reads every such line and builds its handler once (a macro that is
 * missing, does not close its blocks or has more steps than one batch refuses the script); when its event comes the
 * executor asks for it (handler_for) and it is read again then. */
static struct {int line;char call[AW_EXEC_STEP_TEXT+1];} handlers[AW_EXEC_EVENTS];   /* line 0: none */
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

/* every "on" line of F (read from its start), each handler built once into the staging batch; 0 refused (WHY) */
static int check_handlers(FILE *f,char *why,int size)
{
    char line[AW_EXEC_STEP_TEXT+3];int number=0,e,r;aw_exec_batch_t *b;
    if(fseek(f,0,SEEK_SET)){snprintf(why,size,"it could not be read again");return 0;}
    while(fgets(line,sizeof(line),f)){
        number++;
        if(!AW_ScriptStepLine(line) || !is_on(line))continue;
        if((e=on_line(line,number,why,size))<0)return 0;
        b=AW_ExecStage("check-on","script");
        if(!(r=expand(b,handlers[e].call,0,number,why,size)))return 0;
        if(r==2){snprintf(why,size,"line %d: the handler of %s has more steps than one batch of 64",number,
                          AW_ExecEventName(e));return 0;}
    }
    return 1;
}

/* the executor's question (aw_exec.h AW_ExecHandlerHook): the running part's handler of EVENT into H */
static int handler_for(const aw_exec_batch_t *b,int event,aw_exec_batch_t *h,char *name,int size)
{
    char why[200];int r;
    if(!script.on || event<0 || event>=AW_EXEC_EVENTS || !handlers[event].line || strncmp(b->id,"dbgs",4) || !b->origin[0])
        return 0;
    snprintf(h->origin,sizeof(h->origin),"%s",script.name);
    h->timeout=b->timeout;h->hang=b->hang;
    r=expand(h,handlers[event].call,0,handlers[event].line,why,sizeof(why));
    if(r==1 && !h->depth){snprintf(name,size,"%s",macro_name[0]);return 1;}
    snprintf(name,size,"%s (the file changed while it ran)",r==2?"more steps than one batch":why);
    return -1;
}

/* the next part of the file from script.offset: up to 64 steps, as one batch. 1 submitted; 0 nothing left, or refused */
/* steps from F (at its position, after line *NUMBER) into B until B is full or the file ends. A part that fills up
 * inside an open block (if ... end) ends before that block's outermost if, so a part never cuts a block (the next part
 * starts at the if); a block longer than a part is refused. *NUMBER and *OFFSET follow the last line taken.
 * 2: a full part; 1: the file's end; 0: refused (WHY names the line). */
static int fill_part(FILE *f,aw_exec_batch_t *b,int *number,long *offset,char *why,int size)
{
    char line[AW_EXEC_STEP_TEXT+3],step_why[200];long at,starts[AW_EXEC_MAX_STEPS];int k,len,count0,used0,depth0,r;
    for(;;){
        at=ftell(f);
        if(!fgets(line,sizeof(line),f))return 1;
        if(!strchr(line,'\n') && !feof(f)){snprintf(why,size,"line %d is longer than 255 characters",*number+1);return 0;}
        (*number)++;
        if(!AW_ScriptStepLine(line) || is_on(line)){*offset=ftell(f);continue;}   /* (a handler is not a step: HANDLERS) */
        count0=b->count;used0=b->used;depth0=b->depth;
        if(is_call(line)){   /* a macro's steps, whole in this part or whole in the next */
            if(!(r=expand(b,line,0,*number,why,size)))return 0;
            if(r==1){for(k=count0;k<b->count;k++)starts[k]=at;*offset=ftell(f);continue;}
            b->count=count0;b->used=used0;b->depth=depth0;
            if(!count0){snprintf(why,size,"line %d: a macro call longer than one part of 64 steps",*number);return 0;}
        }
        else if(AW_ExecAddStep(b,line,step_why,sizeof(step_why))){
            starts[b->count-1]=at;b->steps[b->count-1].line=*number;
            *offset=ftell(f);continue;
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
            if(fseek(f,starts[k],SEEK_SET)){snprintf(why,size,"the file could not be read again");return 0;}
            *number=b->steps[k].line-1;*offset=starts[k];
            return 2;
        }
        fseek(f,at,SEEK_SET);(*number)--;   /* a full part: the next one starts at this line */
        return 2;
    }
}

static int part_submit(void)
{
    FILE *f;char id[AW_EXEC_ID],why[200],text[260];aw_exec_batch_t *b;long offset;int number;
    f=fopen(script.path,"rb");
    if(!f){script_end(AW_EXEC_FAILED,"the file could not be read again");return 0;}
    if(fseek(f,script.offset,SEEK_SET)){fclose(f);script_end(AW_EXEC_FAILED,"the file could not be read again");return 0;}
    snprintf(id,sizeof(id),"dbgs%d-%d",sequence,++script.part);
    b=AW_ExecStage(id,"script");
    snprintf(b->origin,sizeof(b->origin),"%s",script.name);
    b->timeout=AW_EXEC_WAIT_MAX;b->on_error_continue=script.keep_going;
    number=script.line;offset=script.offset;
    if(!fill_part(f,b,&number,&offset,why,sizeof(why))){
        fclose(f);   /* a line the check passed and the file no longer has: it changed while the script ran */
        snprintf(text,sizeof(text),"%s (the file changed while it ran)",why);
        script_end(AW_EXEC_FAILED,text);return 0;
    }
    fclose(f);
    script.line=number;script.offset=offset;
    if(!b->count)return 0;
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
    if(!part_submit() && script.on)script_end(script.worst,NULL);   /* the file's end */
}

/* NAME's file: the remote folder's awdbg/ first (only while the remote console is on: elsewhere the volume does not
 * exist, and looking would ask the player to insert it), then the game's awdbg/. 1 found (PATH set). */
static int find_file(const char *name,char *path,int size)
{
    FILE *f;char sub[SCRIPT_NAME+8];
    if(snprintf(sub,sizeof(sub),"awdbg/%s",name)>=(int)sizeof(sub))return 0;
    if(AW_RemoteLogging()){
        AW_RemotePath(path,size,sub);
        if((f=fopen(path,"rb"))!=NULL){fclose(f);return 1;}
    }
    if(snprintf(path,size,"%s/%s",com_gamedir,sub)>=size)return 0;
    if((f=fopen(path,"rb"))!=NULL){fclose(f);return 1;}
    return 0;
}

/* every line checked before any runs (a fresh batch per 64 steps, in the executor's staging batch: nothing runs or
 * arrives while this reads); the step count. -1: refused, WHY names the line */
static int check_file(const char *path,char *why,int size)
{
    aw_exec_batch_t *scratch;FILE *f=fopen(path,"rb");
    int number=0,steps=0,r;long length,offset=0;
    if(!f){snprintf(why,size,"it could not be read");return -1;}
    fseek(f,0,SEEK_END);length=ftell(f);fseek(f,0,SEEK_SET);
    if(length>SCRIPT_FILE_MAX){fclose(f);snprintf(why,size,"it is %ld bytes, over 65536",length);return -1;}
    do{   /* the parts exactly as the run will make them */
        scratch=AW_ExecStage("check","script");
        if(!(r=fill_part(f,scratch,&number,&offset,why,size))){fclose(f);return -1;}
        steps+=scratch->count;
    }while(r==2);
    if(scratch->depth){fclose(f);snprintf(why,size,"line %d: an %s without its end",scratch->steps[scratch->open[0]].line,
                                          scratch->steps[scratch->open[0]].kind==AW_EXEC_UNTIL?"until":"if");return -1;}
    if(!check_handlers(f,why,size)){fclose(f);return -1;}
    fclose(f);
    if(!steps){snprintf(why,size,"it has no steps");return -1;}
    return steps;
}

static void load(int argc,char **argv)
{
    char name[SCRIPT_NAME],why[240],text[400];int i,steps,quiet=-1;cvar_t *v;FILE *f;
    if(script.on || AW_ExecActive()){say("dbgscript: a script or batch is running (one at a time); dbgscript stop\n");return;}
    if(argc<3){say("Usage: dbgscript loadfile NAME [--quiet|--silent] [--continue]\n");return;}
    memset(&script,0,sizeof(script));memset(handlers,0,sizeof(handlers));
    for(i=3;i<argc;i++){
        if(!Q_strcasecmp(argv[i],"--quiet"))quiet=1;
        else if(!Q_strcasecmp(argv[i],"--silent"))quiet=0;
        else if(!Q_strcasecmp(argv[i],"--continue"))script.keep_going=1;
        else{snprintf(text,sizeof(text),"dbgscript: not an option: %s (--quiet, --silent, --continue)\n",argv[i]);
             say(text);return;}
    }
    if(snprintf(name,sizeof(name),"%s%s",argv[2],strchr(argv[2],'.')?"":".awdbg")>=(int)sizeof(name) ||
       !AW_ScriptNameOk(name)){
        snprintf(text,sizeof(text),"dbgscript: not a script name: %s (a name in the script folders: no device, no "
                 "absolute path, no ..)\n",argv[2]);say(text);return;}
    if(!find_file(name,script.path,sizeof(script.path))){
        snprintf(text,sizeof(text),"dbgscript: not found: %s (the remote folder's awdbg/%s, the game's awdbg/)\n",name,
                 AW_RemoteLogging()?"":" not looked in: the remote console is off;");
        say(text);return;}
    snprintf(script.name,sizeof(script.name),"%s",name);   /* (a macro may not call the script itself: the check asks) */
    if((steps=check_file(script.path,why,sizeof(why)))<0){
        snprintf(text,sizeof(text),"dbgscript %s refused: %s (nothing of it runs)\n",name,why);say(text);return;}
    script.steps=steps;script.started=realtime;script.worst=AW_EXEC_COMPLETED;script.on=1;sequence++;
    if(AW_RemoteLogging()){   /* the host's result file, started empty */
        snprintf(script.result_name,sizeof(script.result_name),"%s.result",name);
        for(i=0;script.result_name[i];i++)if(script.result_name[i]=='/')script.result_name[i]='-';
        AW_RemotePath(text,sizeof(text),script.result_name);
        if((f=fopen(text,"wb"))!=NULL)fclose(f);
        else script.result_name[0]=0;
    }
    v=Cvar_FindVar("aw_consolestream");
    if(v){script.has_level=1;script.level=v->value;if(quiet>=0)Cvar_SetValue("aw_consolestream",(float)quiet);}
    else if(quiet>=0)say("dbgscript: this build has no aw_consolestream; the console's level stays\n");
    snprintf(text,sizeof(text),"dbgscript %s started: %d steps from %s\n",name,steps,script.path);
    result_add(text);say(text);
    if(!part_submit() && script.on)script_end(AW_EXEC_FAILED,"its first part was refused");
}

static void status(void)
{
    char text[300];
    if(!script.on){say(entry_on?"dbgscript: the script entry is open\n":"No script is running.\n");return;}
    snprintf(text,sizeof(text),"Script %s: running, %d of %d steps ended, part %d, at line %d\n",script.name,
             script.ended+AW_ExecEnded(),script.steps,script.part,script.line);   /* the parts before, and this one's */
    say(text);
}

static int list_name(int pass,const char *name)   /* one entry of a script folder: 1 when it is a script file */
{
    char text[300];int n=(int)strlen(name);
    if(n<=6 || Q_strcasecmp((char *)name+n-6,".awdbg"))return 0;
    snprintf(text,sizeof(text),"%s %s\n",pass?"game:  ":"remote:",name);say(text);
    return 1;
}
static void list(void)
{
    char folder[MAX_OSPATH];int pass,shown=0;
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
            if(info.fib_DirEntryType<0)shown+=list_name(pass,(const char *)info.fib_FileName);
        UnLock(lock);
#else
        if(!(dir=opendir(folder)))continue;
        while((e=readdir(dir))!=NULL)shown+=list_name(pass,e->d_name);
        closedir(dir);
#endif
    }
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
        argv[argc++]=p;
        while(*p && *p!=' ')p++;
    }
    if(!argc)return;
    if(!Q_strcasecmp(argv[0],"loadfile") || !Q_strcasecmp(argv[0],"run")){
        char *full[10];int i;
        memset(full,0,sizeof(full));full[0]="dbgscript";for(i=0;i<argc && i<9;i++)full[i+1]=argv[i];
        if(argc==1 && !Q_strcasecmp(argv[0],"run")){   /* the entry's steps; no entry open: how to use it */
            if(!AW_ScriptEntryLine("run"))say("Usage: dbgscript run NAME, or dbgscript alone, the steps, then run\n");
            return;}
        load(argc+1,full);return;
    }
    if(argc==1 && !Q_strcasecmp(argv[0],"status")){status();return;}
    if(argc==1 && !Q_strcasecmp(argv[0],"list")){list();return;}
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
    AW_ExecStepHook=on_step;AW_ExecEndHook=on_end;AW_ExecHandlerHook=handler_for;
}
