/* SPDX-License-Identifier: GPL-2.0-or-later
 * The step executor's rules (CONSOLE-HOST-CHANNEL-FAST-73): aw_exec_rules.h. Plain C, no engine state; the native
 * fixture tests/aga_exec_test.c runs it on the host. */
#include <stdio.h>
#include <string.h>
#include "aw_exec_rules.h"

static const char *const state_names[AW_EXEC_STATES]={"submitted","accepted","running","completed","failed",
    "cancelled","timed-out","hang","not-run","skipped","refused","screen","event"};
static const char *const event_names[AW_EXEC_EVENTS]={"messagebox","levelup","dialogue","death","arrest"};
const char *AW_ExecEventName(int event){return event>=0 && event<AW_EXEC_EVENTS?event_names[event]:"?";}
int AW_ExecEventFind(const char *name)
{
    int i;
    for(i=0;i<AW_EXEC_EVENTS;i++)if(name && !strcmp(name,event_names[i]))return i;
    return -1;
}
static const char *const cond_names[AW_EXEC_CONDS]={"","loaded","map","screen","line","clock","health","magicka",
                                                   "fatigue","bounty","item","journal","skill","attribute","dead",
                                                   "alive","hostile","target","focus"};
static const char *const op_names[]={"","<","<=","=","!=",">=",">"};

const char *AW_ExecStateName(int state){return state>=0 && state<AW_EXEC_STATES?state_names[state]:"?";}
const char *AW_ExecCondName(int cond){return cond>0 && cond<AW_EXEC_CONDS?cond_names[cond]:"";}
const char *AW_ExecOpName(int op){return op>AW_EXEC_OP_NONE && op<=AW_EXEC_OP_GT?op_names[op]:"";}
int AW_ExecCompare(double value,int op,double number)
{
    switch(op){
    case AW_EXEC_OP_LT:return value<number;
    case AW_EXEC_OP_LE:return value<=number;
    case AW_EXEC_OP_EQ:return value==number;
    case AW_EXEC_OP_NE:return value!=number;
    case AW_EXEC_OP_GE:return value>=number;
    case AW_EXEC_OP_GT:return value>number;
    default:return 0;
    }
}
static int op_word(const char *w)
{
    int i;
    if(!strcmp(w,"=="))return AW_EXEC_OP_EQ;
    for(i=AW_EXEC_OP_LT;i<=AW_EXEC_OP_GT;i++)if(!strcmp(w,op_names[i]))return i;
    return AW_EXEC_OP_NONE;
}

static void say(char *why,int size,const char *text)
{
    if(why && size>0)snprintf(why,size,"%s",text);
}

int AW_ExecIsBatch(const char *text)
{
    const char *p=text;
    if(!p)return 0;
    while(*p==' ' || *p=='\r' || *p=='\n')p++;
    return !strncmp(p,"awbatch ",8);
}

void AW_ExecBatchInit(aw_exec_batch_t *b,const char *id,const char *source)
{
    memset(b,0,sizeof(*b));
    snprintf(b->id,sizeof(b->id),"%s",id?id:"");
    snprintf(b->source,sizeof(b->source),"%s",source?source:"");
    b->timeout=AW_EXEC_BATCH_DEFAULT;b->hang=AW_EXEC_HANG_DEFAULT;b->per_frame=1;
    b->used=1;   /* offset 0 is "none" */
}

int AW_ExecNumber(const char *word,double *out)
{
    const char *p=word;double v=0,scale=1;int digits=0,point=0;
    if(!p || !*p)return 0;
    for(;*p;p++){
        if(*p>='0' && *p<='9'){
            if(++digits>9)return 0;
            if(point){scale/=10;v+=(*p-'0')*scale;}
            else v=v*10+(*p-'0');
        }
        else if(*p=='.' && !point)point=1;
        else return 0;
    }
    if(!digits)return 0;
    *out=v;return 1;
}

const char *AW_ExecSeconds(char *out,int size,double seconds)
{
    long ms=seconds>0?(long)(seconds*1000.0+0.5):0;
    snprintf(out,size,"%ld.%03ld",ms/1000,ms%1000);
    return out;
}

int AW_ExecClockPassed(int previous,int now,int target)
{
    if(previous<0 || previous==now)return now==target;
    if(previous<now)return target>previous && target<=now;
    return target>previous || target<=now;   /* midnight between the two looks */
}

/* the words of S (changed in place: NULs between them), at most MAX; their count */
static int split(char *s,char **word,int max)
{
    int n=0;
    while(*s){
        while(*s==' ')*s++=0;
        if(!*s)break;
        if(n==max)return max+1;
        word[n++]=s;
        while(*s && *s!=' ')s++;
    }
    return n;
}

/* TEXT into the pool; its offset, 0 when it does not fit */
static int pool_add(aw_exec_batch_t *b,const char *text,int len)
{
    int at=b->used;
    if(len<0 || at+len+1>AW_EXEC_POOL)return 0;
    memcpy(b->pool+at,text,len);b->pool[at+len]=0;
    b->used=at+len+1;
    return at;
}

const char *AW_ExecStepText(const aw_exec_batch_t *b,int step)
{
    return step>=0 && step<b->count?b->pool+b->steps[step].text:"";
}
const char *AW_ExecStepArg(const aw_exec_batch_t *b,int step)
{
    return step>=0 && step<b->count && b->steps[step].arg?b->pool+b->steps[step].arg:"";
}

static int clock_word(const char *w,int *minute)
{
    int h,m;
    if(strlen(w)!=5 || w[2]!=':')return 0;
    if(w[0]<'0' || w[0]>'2' || w[1]<'0' || w[1]>'9' || w[3]<'0' || w[3]>'5' || w[4]<'0' || w[4]>'9')return 0;
    h=(w[0]-'0')*10+(w[1]-'0');m=(w[3]-'0')*10+(w[4]-'0');
    if(h>23)return 0;
    *minute=h*60+m;return 1;
}

/* A equals B, letters in either case (the console's words are) */
static int same(const char *a,const char *b)
{
    while(*a && *b){
        char x=*a>='A' && *a<='Z'?(char)(*a+32):*a,y=*b>='A' && *b<='Z'?(char)(*b+32):*b;
        if(x!=y)return 0;
        a++;b++;
    }
    return !*a && !*b;
}

/* "VERB" then the rest of a refusal */
static void says(char *why,int size,const char *verb,const char *rest)
{
    if(why && size>0)snprintf(why,size,"%s%s",verb,rest);
}

/* "waitfor ..." or "assert ..." (VERB) into S: its condition, argument and timeout (an assert takes none) */
static int waitfor_step(aw_exec_batch_t *b,aw_exec_step_t *s,const char *text,char *work,const char *verb,char *why,
                        int size)
{
    char *word[18];int n=split(work,word,16),from,to,arg,c,last;double t;
    s->seconds=AW_EXEC_WAIT_DEFAULT;
    if(n>16){says(why,size,verb,": too many words");return 0;}
    if(n>=4 && !strcmp(word[n-2],"timeout")){
        if(s->kind!=AW_EXEC_WAITFOR){
            says(why,size,verb,s->kind==AW_EXEC_UNTIL?" takes no timeout: it looks at its end once a try (tries N)":
                 " takes no timeout: it looks once (waitfor waits)");return 0;}
        if(!AW_ExecNumber(word[n-1],&t) || t<=0 || t>AW_EXEC_WAIT_MAX){
            says(why,size,verb,": timeout takes a number of seconds, more than 0 and at most 3600");return 0;}
        s->seconds=t;n-=2;
    }
    if(n<2){says(why,size,verb," needs a condition: loaded, map NAME, screen NAME, line TEXT, clock HH:MM, health OP N, "
                 "item ID OP N, journal QUEST OP N, skill NAME OP N, dead ID, hostile, target NAME, focus ID, ...");
        return 0;}
    last=n-1;
    if(!strcmp(word[1],"loaded")){
        if(n!=2){says(why,size,verb,s->kind!=AW_EXEC_WAITFOR?" loaded takes no word after it":
                                    " loaded takes no word after it (only timeout SECONDS)");return 0;}
        s->cond=AW_EXEC_W_LOADED;return 1;
    }
    if(!strcmp(word[1],"clock")){
        if(n!=3 || !clock_word(word[2],&s->minute)){says(why,size,verb," clock takes the game's time as HH:MM");return 0;}
        s->cond=AW_EXEC_W_CLOCK;return 1;
    }
    if(!strcmp(word[1],"hostile")){
        if(n!=2){says(why,size,verb," hostile takes no word after it");return 0;}
        s->cond=AW_EXEC_W_HOSTILE;return 1;
    }
    for(c=AW_EXEC_W_HEALTH;c<=AW_EXEC_W_ATTRIBUTE;c++)if(!strcmp(word[1],cond_names[c]))break;
    if(c<=AW_EXEC_W_ATTRIBUTE){   /* a number: health OP N (magicka, fatigue, bounty); item ID OP N, journal QUEST OP N,
                                   * skill NAME OP N, attribute NAME OP N (a name of more words kept as written). A
                                   * bar's number may end in '%': of the player's own maximum, its argument "%" then */
        int named=c>=AW_EXEC_W_ITEM,share=0;
        if(c<=AW_EXEC_W_FATIGUE && (share=(int)strlen(word[n-1]))>1 && word[n-1][share-1]=='%')word[n-1][share-1]=0;
        else share=0;
        if(n<(named?5:4) || (!named && n!=4) || !(s->op=(unsigned char)op_word(word[n-2])) || !AW_ExecNumber(word[n-1],&t)){
            says(why,size,verb,named?" item and journal take an id (skill and attribute a name), then <, <=, =, !=, >= "
                 "or >, then a number":
                 " health, magicka, fatigue and bounty take <, <=, =, !=, >= or >, then a number (the bars also N%, of "
                 "their own maximum)");return 0;}
        s->cond=(unsigned char)c;s->number=(float)t;
        if(share){
            if(!(arg=pool_add(b,"%",1))){say(why,size,"the steps' text is over 4096 bytes");return 0;}
            s->arg=(unsigned short)arg;
        }
        if(!named)return 1;
        last=n-3;
    }
    else if(!strcmp(word[1],"map"))s->cond=AW_EXEC_W_MAP;
    else if(!strcmp(word[1],"screen"))s->cond=AW_EXEC_W_SCREEN;
    else if(!strcmp(word[1],"line"))s->cond=AW_EXEC_W_LINE;
    else if(!strcmp(word[1],"dead"))s->cond=AW_EXEC_W_DEAD;
    else if(!strcmp(word[1],"alive"))s->cond=AW_EXEC_W_ALIVE;
    else if(!strcmp(word[1],"target"))s->cond=AW_EXEC_W_TARGET;
    /* DBG-INTERACT-FIND-LADDER-75: the use key's own focus (aw_exec_rules.h) */
    else if(!strcmp(word[1],"focus"))s->cond=AW_EXEC_W_FOCUS;
    else{says(why,size,verb,": not a condition (loaded, map, screen, line, clock, health, magicka, fatigue, bounty, item, "
              "journal, skill, attribute, dead, alive, hostile, target, focus)");return 0;}
    if(n<3){says(why,size,verb," map, screen, line, dead, alive, target and focus need the word or text to look for");
        return 0;}
    /* DBG-INTERACT-FIND-LADDER-75: "focus ref" with no number names nothing; caught here, not each frame */
    if(s->cond==AW_EXEC_W_FOCUS && n==3 && !strcmp(word[2],"ref")){
        says(why,size,verb," focus ref takes a reference number");return 0;}
    if((s->cond==AW_EXEC_W_MAP || s->cond==AW_EXEC_W_SCREEN) && n!=3){says(why,size,verb," map and screen take one word");return 0;}
    /* the argument as written (a line's inner spaces kept), one pair of quotes round it taken off */
    from=(int)(word[2]-work);to=(int)(word[last]-work)+(int)strlen(word[last]);
    if(to-from>=2 && text[from]=='"' && text[to-1]=='"'){from++;to--;}
    if(to<=from){says(why,size,verb," line: an empty text");return 0;}
    if(!(arg=pool_add(b,text+from,to-from))){say(why,size,"the steps' text is over 4096 bytes");return 0;}
    s->arg=(unsigned short)arg;
    return 1;
}

int AW_ExecAddStep(aw_exec_batch_t *b,const char *line,char *why,int size)
{
    char text[AW_EXEC_STEP_TEXT+1],work[AW_EXEC_STEP_TEXT+1],*word[4];const char *p=line?line:"";
    aw_exec_step_t *s;int len,i,quotes=0,at,n;
    while(*p==' ')p++;
    len=(int)strlen(p);
    while(len>0 && (p[len-1]==' ' || p[len-1]=='\r' || p[len-1]=='\n'))len--;
    if(!len){say(why,size,"an empty step");return 0;}
    if(len>AW_EXEC_STEP_TEXT){say(why,size,"a step longer than 255 characters");return 0;}
    memcpy(text,p,len);text[len]=0;
    for(i=0;i<len;i++){
        unsigned char c=(unsigned char)text[i];
        if(c<32 || c==127){say(why,size,"a tab or another control character in a step");return 0;}
        if(c=='"')quotes^=1;
        else if(c=='|'){say(why,size,"'|' in a step: it is the one-line step separator (reserved)");return 0;}
        else if(c=='>' && text[i+1]=='>'){say(why,size,"'>>' in a step: the one-line step separator's other form (reserved)");return 0;}
        else if(c==';' && !quotes){say(why,size,"';' in a step: one step is one command");return 0;}
    }
    if(b->count>=AW_EXEC_MAX_STEPS){say(why,size,"more than 64 steps");return 0;}
    s=&b->steps[b->count];memset(s,0,sizeof(*s));
    memcpy(work,text,len+1);
    n=split(work,word,3);
    if(!strcmp(word[0],"cmd")){say(why,size,"a step is the console line itself, without 'cmd'");return 0;}
    if(!strcmp(word[0],"awbatch")){say(why,size,"'awbatch' inside a batch");return 0;}
    if(same(word[0],"dbgscript") || (n>1 && same(word[0],"dbg") && same(word[1],"script"))){
        say(why,size,"a script inside a script (no nesting)");return 0;}
    if(!strcmp(word[0],"call")){say(why,size,"call puts a macro in its place in a script file (dbgscript loadfile)");return 0;}
    if(!strcmp(word[0],"on")){say(why,size,"on EVENT call NAME is a script file's line (dbgscript loadfile), not a step");
                              return 0;}
    if(!strcmp(word[0],"retry")){   /* retry N STEP: the step added as any step, with its tries */
        const char *rest=text+5;char num[16],first[8];double t;int k=0;
        while(*rest==' ')rest++;
        while(rest[k] && rest[k]!=' ' && k<15){num[k]=rest[k];k++;}
        num[k]=0;
        if(!AW_ExecNumber(num,&t) || t<2 || t>AW_EXEC_TRIES_MAX || t!=(double)(int)t){
            say(why,size,"retry takes a whole number of tries from 2 to 99, then the step");return 0;}
        rest+=k;while(*rest==' ')rest++;
        if(!*rest){say(why,size,"retry needs the step after its number");return 0;}
        for(k=0;rest[k] && rest[k]!=' ' && k<7;k++)first[k]=rest[k];
        first[k]=0;
        if(!strcmp(first,"retry") || !strcmp(first,"until") || !strcmp(first,"if") || !strcmp(first,"else") ||
           !strcmp(first,"end") || !strcmp(first,"endif")){
            say(why,size,"retry takes one step (not retry, until, if, else or end)");return 0;}
        for(k=0;k<b->depth;k++)if(b->steps[b->open[k]].kind==AW_EXEC_UNTIL){
            say(why,size,"a retry inside an until (one repeat at a time)");return 0;}
        if(!AW_ExecAddStep(b,rest,why,size))return 0;
        b->steps[b->count-1].tries=(unsigned char)t;
        return 1;
    }
    if(!strcmp(word[0],"sleep")){
        if(n!=2 || !AW_ExecNumber(word[1],&s->seconds) || s->seconds<=0 || s->seconds>AW_EXEC_WAIT_MAX){
            say(why,size,"sleep takes one number of seconds, more than 0 and at most 3600");return 0;}
        s->kind=AW_EXEC_SLEEP;
    }
    else if(!strcmp(word[0],"waitfor") || !strcmp(word[0],"assert") || !strcmp(word[0],"if")){
        s->kind=word[0][0]=='w'?AW_EXEC_WAITFOR:word[0][0]=='a'?AW_EXEC_ASSERT:AW_EXEC_IF;
        if(s->kind==AW_EXEC_IF && b->depth>=AW_EXEC_DEPTH){say(why,size,"blocks nested deeper than 8");return 0;}
        memcpy(work,text,len+1);
        if(!waitfor_step(b,s,text,work,word[0],why,size))return 0;
    }
    else if(!strcmp(word[0],"until")){   /* until CONDITION [tries N] ... end */
        char cut[AW_EXEC_STEP_TEXT+1],*tp,*q;double t=AW_EXEC_TRIES_DEFAULT;
        for(i=0;i<b->depth;i++)if(b->steps[b->open[i]].kind==AW_EXEC_UNTIL){
            say(why,size,"an until inside an until (one repeat at a time)");return 0;}
        if(b->depth>=AW_EXEC_DEPTH){say(why,size,"blocks nested deeper than 8");return 0;}
        memcpy(cut,text,len+1);
        for(tp=NULL,q=strstr(cut," tries ");q;q=strstr(q+1," tries "))tp=q;   /* the last " tries " */
        if(tp){
            if(!AW_ExecNumber(tp+7,&t) || t<1 || t>AW_EXEC_TRIES_MAX || t!=(double)(int)t){
                say(why,size,"until's tries takes a whole number from 1 to 99, at the end");return 0;}
            *tp=0;
        }
        s->kind=AW_EXEC_UNTIL;s->tries=(unsigned char)t;
        memcpy(work,cut,strlen(cut)+1);
        if(!waitfor_step(b,s,cut,work,"until",why,size))return 0;
    }
    else if(!strcmp(word[0],"else") || !strcmp(word[0],"end") || !strcmp(word[0],"endif")){
        if(n!=1){snprintf(why,size,"%s takes no word after it",word[0]);return 0;}
        at=b->depth?b->open[b->depth-1]:-1;
        if(word[0][1]=='l'){
            if(at<0 || b->steps[at].kind!=AW_EXEC_IF){say(why,size,"else without an open if");return 0;}
            s->kind=AW_EXEC_ELSE;
        }
        else{
            if(at<0){snprintf(why,size,"%s without an open if",word[0]);return 0;}
            s->kind=AW_EXEC_END;
        }
    }
    else s->kind=AW_EXEC_CMD;
    if(!(at=pool_add(b,text,len))){say(why,size,"the steps' text is over 4096 bytes");return 0;}
    s->text=(unsigned short)at;s->state=AW_EXEC_SUBMITTED;
    /* the blocks: an if opens one; an else takes its if's place (the if, when false, goes on after it); an end closes
     * the innermost (its if or else goes on at the end) */
    if(s->kind==AW_EXEC_IF || s->kind==AW_EXEC_UNTIL)b->open[b->depth++]=(unsigned char)b->count;
    else if(s->kind==AW_EXEC_ELSE){b->steps[b->open[b->depth-1]].jump=(short)(b->count+1);b->open[b->depth-1]=(unsigned char)b->count;}
    else if(s->kind==AW_EXEC_END){
        int o=b->open[--b->depth];
        b->steps[o].jump=(short)b->count;
        if(b->steps[o].kind==AW_EXEC_UNTIL){   /* the until's end looks at its condition; its steps repeat */
            s->jump=(short)o;
            for(i=o+1;i<=b->count;i++)b->steps[i].repeat=(unsigned char)(o+1);
        }
    }
    b->count++;
    return 1;
}

int AW_ExecBlockOpen(const aw_exec_batch_t *b,char *why,int size)
{
    if(!b->depth)return 0;
    snprintf(why,size,"step %d opens a block (%s) that has no end",b->open[0]+1,
             b->steps[b->open[0]].kind==AW_EXEC_UNTIL?"until":"if");
    return 1;
}

static int id_ok(const char *id)
{
    const char *p=id;
    if(!*p || strlen(p)>=AW_EXEC_ID || !strcmp(p,"end") || !strcmp(p,"begin"))return 0;
    for(;*p;p++)if(!((*p>='a' && *p<='z') || (*p>='A' && *p<='Z') || (*p>='0' && *p<='9') || *p=='_' || *p=='-' || *p=='.'))
        return 0;
    return 1;
}

/* the header's words into B; 1 when they are a batch's header */
static int header(char *line,aw_exec_batch_t *b,int *steps,char *why,int size)
{
    char *word[16];int n=split(line,word,14),i;double v;
    if(n<3 || strcmp(word[0],"awbatch") || strcmp(word[1],"begin")){
        say(why,size,"the first line is not 'awbatch begin NAME steps N ...'");return 0;}
    if(!id_ok(word[2])){say(why,size,"a batch name is 1 to 31 of A-Z a-z 0-9 _ - . (not begin or end)");return 0;}
    AW_ExecBatchInit(b,word[2],"file");
    if(n>14){say(why,size,"too many words in the first line");return 0;}
    *steps=-1;
    for(i=3;i<n;i+=2){
        if(i+1>=n){say(why,size,"a setting without its value in the first line");return 0;}
        if(!strcmp(word[i],"onerror")){
            if(!strcmp(word[i+1],"stop"))b->on_error_continue=0;
            else if(!strcmp(word[i+1],"continue"))b->on_error_continue=1;
            else{say(why,size,"onerror is stop or continue");return 0;}
            continue;
        }
        if(!AW_ExecNumber(word[i+1],&v)){say(why,size,"steps, frame, timeout and hang take a number");return 0;}
        if(!strcmp(word[i],"steps")){
            if(v<1 || v>AW_EXEC_MAX_STEPS || v!=(double)(int)v){say(why,size,"steps is a whole number from 1 to 64");return 0;}
            *steps=(int)v;
        }
        else if(!strcmp(word[i],"frame")){   /* command steps one frame may run (aw_exec.c SEVERAL COMMAND STEPS A FRAME) */
            if(v<1 || v>AW_EXEC_FRAME_MAX || v!=(double)(int)v){say(why,size,"frame is a whole number from 1 to 8");return 0;}
            b->per_frame=(int)v;
        }
        else if(!strcmp(word[i],"timeout") || !strcmp(word[i],"hang")){
            if(v<=0 || v>AW_EXEC_WAIT_MAX){say(why,size,"timeout and hang are more than 0 and at most 3600 seconds");return 0;}
            if(word[i][0]=='t')b->timeout=v;else b->hang=v;
        }
        else{say(why,size,"not a setting of the first line (steps, onerror, frame, timeout, hang)");return 0;}
    }
    if(*steps<0){say(why,size,"the first line does not say how many steps follow (steps N)");return 0;}
    return 1;
}

int AW_ExecParseBatch(const char *text,int oversize,aw_exec_batch_t *b,char *why,int size)
{
    char line[AW_EXEC_STEP_TEXT*2+2],reason[160],*word[4];const char *p=text?text:"",*e;
    int len,steps=0,stage=0,number=0,n;
    AW_ExecBatchInit(b,"","file");
    while(*p){
        e=strchr(p,'\n');len=e?(int)(e-p):(int)strlen(p);
        number++;
        if(len>=(int)sizeof(line)){snprintf(why,size,"line %d is longer than %d characters",number,(int)sizeof(line)-1);return 0;}
        memcpy(line,p,len);line[len]=0;
        while(len>0 && (line[len-1]=='\r' || line[len-1]==' '))line[--len]=0;
        p=e?e+1:p+strlen(p);
        if(stage==0){
            if(!len)continue;
            if(!header(line,b,&steps,why,size))return 0;
            if(oversize){say(why,size,"the command file is larger than 4096 bytes (nothing of it runs)");return 0;}
            stage=1;continue;
        }
        if(stage==2){
            if(len){snprintf(why,size,"line %d: text after the end line",number);return 0;}
            continue;
        }
        {const char *q=line;while(*q==' ')q++;
         if(!*q || !strncmp(q,"//",2))continue;
         if(!strncmp(q,"awbatch ",8)){
            char copy[sizeof(line)];
            snprintf(copy,sizeof(copy),"%s",q);
            n=split(copy,word,3);
            if(n!=3 || strcmp(word[1],"end") || strcmp(word[2],b->id)){
                snprintf(why,size,"line %d: the end line is 'awbatch end %s'",number,b->id);return 0;}
            stage=2;continue;
         }}
        if(!AW_ExecAddStep(b,line,reason,sizeof(reason))){snprintf(why,size,"step %d (line %d): %s",b->count+1,number,reason);return 0;}
    }
    if(stage==0){say(why,size,"an empty command file");return 0;}
    if(oversize){say(why,size,"the command file is larger than 4096 bytes (nothing of it runs)");return 0;}
    if(stage==1){snprintf(why,size,"no end line 'awbatch end %s' (an incomplete file)",b->id);return 0;}
    if(steps!=b->count){snprintf(why,size,"the first line says %d steps, the file holds %d",steps,b->count);return 0;}
    if(AW_ExecBlockOpen(b,why,size))return 0;
    return 1;
}

int AW_ExecBatchState(const aw_exec_batch_t *b)
{
    int i,seen[AW_EXEC_STATES];
    memset(seen,0,sizeof(seen));
    for(i=0;i<b->count;i++)if(b->steps[i].state<AW_EXEC_STATES)seen[b->steps[i].state]++;
    if(seen[AW_EXEC_CANCELLED])return AW_EXEC_CANCELLED;
    if(seen[AW_EXEC_HANG])return AW_EXEC_HANG;
    if(seen[AW_EXEC_TIMED_OUT])return AW_EXEC_TIMED_OUT;
    if(seen[AW_EXEC_FAILED])return AW_EXEC_FAILED;
    return AW_EXEC_COMPLETED;
}

void AW_ExecCounts(const aw_exec_batch_t *b,char *out,int size)
{
    int i,c[AW_EXEC_STATES];
    memset(c,0,sizeof(c));
    for(i=0;i<b->count;i++)if(b->steps[i].state<AW_EXEC_STATES)c[b->steps[i].state]++;
    snprintf(out,size,"%d completed, %d failed, %d timed-out, %d hang, %d cancelled, %d not-run",c[AW_EXEC_COMPLETED],
             c[AW_EXEC_FAILED],c[AW_EXEC_TIMED_OUT],c[AW_EXEC_HANG],c[AW_EXEC_CANCELLED],c[AW_EXEC_NOT_RUN]);
    if(c[AW_EXEC_SKIPPED] && (int)strlen(out)<size)   /* only then: the lines without a condition stay as they were */
        snprintf(out+strlen(out),size-(int)strlen(out),", %d skipped",c[AW_EXEC_SKIPPED]);
}

static void cleaned(char *out,int size,const char *text)
{
    const char *d=text && *text?text:"-";int i;
    for(i=0;d[i] && i<size-1;i++)out[i]=(d[i]=='|' || (unsigned char)d[i]<32)?' ':d[i];
    out[i]=0;
}

void AW_ExecTraceLine(char *out,int size,const aw_exec_batch_t *b,int step,int state,double now,long frame,double took,
                      const char *text,const char *detail,const char *sounds)
{
    char t[24],k[24],d[208],s[208];
    cleaned(d,sizeof(d),detail);cleaned(s,sizeof(s),sounds);
    snprintf(out,size,"awx1 %s %d/%d %s t=%s f=%ld took=%s | %s | %s | %s\n",b->id[0]?b->id:"?",step,b->count,
             AW_ExecStateName(state),AW_ExecSeconds(t,sizeof(t),now),frame,AW_ExecSeconds(k,sizeof(k),took),
             text && *text?text:"-",d,s);
    if(size>=2 && (int)strlen(out)>=size-1)out[size-2]='\n';   /* cut: still one whole line */
}

int AW_ExecSoundAdd(char *list,int size,int *len,const char *name)
{
    int n=name?(int)strlen(name):0;const char *p=list,*e;
    if(!n)return 1;
    while(*len && *p){   /* already listed: once is enough */
        e=strchr(p,',');
        if((e?(int)(e-p):(int)strlen(p))==n && !strncmp(p,name,n))return 1;
        if(!e)break;
        p=e+1;
    }
    if(*len+n+(*len?1:0)>=size)return 0;
    if(*len)list[(*len)++]=',';
    memcpy(list+*len,name,n);*len+=n;list[*len]=0;
    return 1;
}
