/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg quest, the quest debugger (aw_questdbg.h, DBG-QUEST-STAGES-69). The rules first (no engine dependency; the native
 * test builds this file with AW_QUESTDBG_RULES_ONLY), then the game's host and the two list boxes (aw_listbox.c, the
 * box dbg tp uses).
 */
#ifndef AW_QUESTDBG_RULES_ONLY
#include "quakedef.h"
#include "aw_listbox.h"
#include "aw_jhist.h"
#endif
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_questdbg.h"
#include "aw_debuguse.h"
#include "aw_textdef.h"
#include "aw_tryalloc.h"

#define AWQ_HEADER 8
#define AWQ_ROW 160
#define AWJ_HEADER 8
#define AWJ_ROW1 76
#define AWJ_ROW2 80
#define AWX_HEADER 16
#define AWX_ROW 16
#define QD_ROWS_MAX 10000        /* catalogue and journal rows at most (the files' own bound) */

/* ---- small helpers ---- */
static int fold(int c){return c>='A' && c<='Z'?c+32:c;}
static int alnum(int c){return (c>='a' && c<='z') || (c>='A' && c<='Z') || (c>='0' && c<='9');}
static int casecmp(const char *a,const char *b){
    while(*a && fold((unsigned char)*a)==fold((unsigned char)*b)){a++;b++;}
    return fold((unsigned char)*a)-fold((unsigned char)*b);
}
static uint32_t le32(const unsigned char *p){
    return (uint32_t)p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;
}
static void lower_id(const char *in,char *out,int size){
    int i;
    for(i=0;in && i<size-1 && in[i];i++)out[i]=(char)fold((unsigned char)in[i]);
    out[i]=0;
}
/* the letters and digits of S, folded, into OUT */
static void squash(const char *s,char *out,int size){
    int n=0;
    for(;s && *s && n<size-1;s++)if(alnum((unsigned char)*s))out[n++]=(char)fold((unsigned char)*s);
    out[n]=0;
}
static void say(const aw_qd_host_t *h,const char *fmt,...){
    char line[640];va_list a;
    va_start(a,fmt);vsnprintf(line,sizeof(line),fmt,a);va_end(a);
    line[sizeof(line)-1]=0;
    if(h && h->print)h->print(h->ctx,line);
}
static int playing(const aw_qd_host_t *h){return h->playing?h->playing(h->ctx):1;}
static int flag_char(uint32_t f){return f&AW_QD_FINISHED?'F':f&AW_QD_RESTART?'R':f&AW_QD_NAME?'N':' ';}

/* a seek only when the file is not there already: rows read in order need none (and keep the stream's buffer) */
static int seek_to(FILE *f,long at){return ftell(f)==at?0:fseek(f,at,SEEK_SET);}
/* a game file, opened through the host */
typedef struct {FILE *f;long base,size;} qd_file_t;
static int qd_open(const aw_qd_host_t *h,const char *name,qd_file_t *q){
    q->f=NULL;q->base=0;q->size=h->open?h->open(h->ctx,name,&q->f):-1;
    if(!q->f){q->size=-1;return 0;}
    q->base=ftell(q->f);
    return 1;
}
static void qd_close(qd_file_t *q){if(q->f)fclose(q->f);q->f=NULL;}

/* ---- the rules ---- */
uint32_t AW_QdHash(const char *id){
    uint32_t h=2166136261u;
    for(;id && *id;id++)h=(h^(uint32_t)fold((unsigned char)*id))*16777619u;
    return h?h:1;
}
int AW_QdLine(const char *text,char *out,int width){
    const unsigned char *p=(const unsigned char *)text;int n=0,space=0,more=0,code;
    if(width<4)width=4;
    while(p && *p){
        if((code=AW_TEXTDEF_CODE_BYTES(p))!=0){p+=code;continue;}
        if(*p==' ' || *p=='\t' || *p=='\n' || *p=='\r'){space=1;p++;continue;}
        if(*p<32 || *p==127){p++;continue;}
        if(n+(space && n?1:0)+1>width){more=1;break;}
        if(space && n)out[n++]=' ';
        space=0;out[n++]=(char)*p++;
    }
    if(more){
        n=width-3;
        while(n>0 && out[n-1]==' ')n--;
        memcpy(out+n,"...",3);n+=3;
    }
    out[n]=0;
    return n;
}
int AW_QdWordsMatch(const char *title,const char *id,const char *text){
    char t[AW_QD_TITLE],i[AW_QD_ID],w[AW_QD_TITLE];int words=0,n;const char *p=text;
    squash(title,t,sizeof(t));squash(id,i,sizeof(i));
    while(p && *p){
        while(*p==' ')p++;
        for(n=0;*p && *p!=' ';p++)if(alnum((unsigned char)*p) && n<(int)sizeof(w)-1)w[n++]=(char)fold((unsigned char)*p);
        w[n]=0;
        if(!n)continue;
        words++;
        if(!strstr(t,w) && !strstr(i,w))return 0;
    }
    return words>0;
}

long AW_QdCatalogue(FILE *f,long base,long size){
    unsigned char h[AWQ_HEADER];long n;
    if(!f || size<AWQ_HEADER || seek_to(f,base) || fread(h,1,AWQ_HEADER,f)!=AWQ_HEADER || memcmp(h,"AWQ1",4))return -1;
    n=(long)le32(h+4);
    if(n<0 || n>QD_ROWS_MAX || size!=AWQ_HEADER+n*AWQ_ROW)return -1;
    return n;
}
int AW_QdCatalogueRow(FILE *f,long base,long i,aw_qd_quest_t *q){
    unsigned char row[AWQ_ROW];
    if(!f || i<0 || seek_to(f,base+AWQ_HEADER+i*AWQ_ROW) || fread(row,1,AWQ_ROW,f)!=AWQ_ROW ||
       !memchr(row,0,AW_QD_ID) || !memchr(row+AW_QD_ID,0,AW_QD_TITLE))return 0;
    memcpy(q->id,row,AW_QD_ID);memcpy(q->title,row+AW_QD_ID,AW_QD_TITLE);
    return 1;
}
long AW_QdCatalogueById(FILE *f,long base,long size,const char *id,aw_qd_quest_t *q){
    char want[AW_QD_ID];long n=AW_QdCatalogue(f,base,size),lo=0,hi,mid;int c;
    if(n<1 || !id || !*id)return -1;
    lower_id(id,want,sizeof(want));hi=n;
    while(lo<hi){
        mid=lo+(hi-lo)/2;
        if(!AW_QdCatalogueRow(f,base,mid,q))return -1;
        c=strcmp(want,q->id);
        if(!c)return mid;
        if(c<0)hi=mid;else lo=mid+1;
    }
    return -1;
}
long AW_QdCatalogueFind(FILE *f,long base,long size,const char *text,aw_qd_quest_t *q,long *matches,char *list,int list_size){
    aw_qd_quest_t row,first,named_row;long n,i,found=-1,named=-1,count=0;int used=0,k;char a[AW_QD_TITLE],b[AW_QD_TITLE];
    if(matches)*matches=0;
    if(list && list_size>0)list[0]=0;
    if(!text || !*text)return -1;
    if((i=AW_QdCatalogueById(f,base,size,text,q))>=0)return i;
    if((n=AW_QdCatalogue(f,base,size))<1)return -1;
    squash(text,a,sizeof(a));
    for(i=0;i<n;i++){
        if(!AW_QdCatalogueRow(f,base,i,&row))return -1;
        squash(row.title,b,sizeof(b));
        if(named<0 && a[0] && !strcmp(a,b)){named=i;named_row=row;}
        if(!AW_QdWordsMatch(row.title,row.id,text))continue;
        if(!count++){found=i;first=row;}
        if(list && list_size>0){
            k=snprintf(list+used,(size_t)(list_size-used),"%s%s (%s)",used?"; ":"",row.title,row.id);
            if(k>0 && used+k<list_size)used+=k;else{list[used]=0;list_size=used;}   /* full: the list stays as it is */
        }
    }
    if(matches)*matches=count;
    if(named>=0){*q=named_row;return named;}
    if(count==1){*q=first;return found;}
    return count?-2:-1;
}

/* the journal index's form: its row bytes and rows; 0 when it is no AWJ1 / AWJ2 index */
static int journal_header(FILE *f,long base,long size,int *width,long *count){
    unsigned char h[AWJ_HEADER];
    if(!f || size<AWJ_HEADER || seek_to(f,base) || fread(h,1,AWJ_HEADER,f)!=AWJ_HEADER)return 0;
    if(!memcmp(h,"AWJ2",4))*width=AWJ_ROW2;else if(!memcmp(h,"AWJ1",4))*width=AWJ_ROW1;else return 0;
    *count=(long)le32(h+4);
    return *count>=0 && *count<=QD_ROWS_MAX && size==AWJ_HEADER+*count*(long)*width;
}
static int journal_read(FILE *f,long base,int width,long i,unsigned char *row){
    return !seek_to(f,base+AWJ_HEADER+i*(long)width) && fread(row,1,(size_t)width,f)==(size_t)width &&
           memchr(row,0,AW_QD_ID)!=NULL;
}
typedef struct {aw_qd_stage_t *out;int n,max;} qd_add_t;
static void add_source(void *ctx,int32_t stage,int kind,const char *text){
    qd_add_t *a=(qd_add_t *)ctx;int i;(void)kind;(void)text;
    for(i=0;i<a->n && a->out[i].stage!=stage;i++);
    if(i==a->n){
        if(a->n>=a->max)return;
        memset(&a->out[i],0,sizeof(a->out[i]));a->out[i].stage=stage;a->n++;
    }
    a->out[i].sources++;
}
int AW_QdStagesOf(FILE *awj,long jbase,long jsize,FILE *awx,long xbase,long xsize,const char *id,aw_qd_stage_t *out,int max){
    unsigned char row[AWJ_ROW2];char want[AW_QD_ID];long count,lo=0,hi,mid;int width,n=0,i,j;qd_add_t add;aw_qd_stage_t t;
    if(!journal_header(awj,jbase,jsize,&width,&count) || !id)return -1;
    lower_id(id,want,sizeof(want));hi=count;
    while(lo<hi){   /* the quest's first row (the index is sorted by id, then stage) */
        mid=lo+(hi-lo)/2;
        if(!journal_read(awj,jbase,width,mid,row))return -1;
        if(strcmp((char *)row,want)<0)lo=mid+1;else hi=mid;
    }
    for(;lo<count && n<max;lo++){
        if(!journal_read(awj,jbase,width,lo,row) || strcmp((char *)row,want))break;
        out[n].stage=(int32_t)le32(row+64);out[n].offset=le32(row+68);out[n].length=le32(row+72);
        out[n].flags=(width==AWJ_ROW2?le32(row+76)&(AW_QD_FINISHED|AW_QD_RESTART|AW_QD_NAME):0)|AW_QD_ENTRY;
        out[n].sources=0;n++;
    }
    if(awx){add.out=out;add.n=n;add.max=max;(void)AW_QdSourcesOf(awx,xbase,xsize,AW_QdHash(want),1,0,add_source,&add);n=add.n;}
    for(i=1;i<n;i++){   /* by stage (a few dozen rows) */
        t=out[i];
        for(j=i;j>0 && out[j-1].stage>t.stage;j--)out[j]=out[j-1];
        out[j]=t;
    }
    return n;
}
static int sources_header(FILE *f,long base,long size,long *rows,long *text){
    unsigned char h[AWX_HEADER];
    if(!f || size<AWX_HEADER || seek_to(f,base) || fread(h,1,AWX_HEADER,f)!=AWX_HEADER || memcmp(h,"AWQX",4) ||
       (h[4]|h[5]<<8)!=1 || (h[6]|h[7]<<8)!=AWX_ROW)return 0;
    *rows=(long)le32(h+8);*text=(long)le32(h+12);
    return *rows>=0 && *rows<=1000000L && *text>=0 && size==AWX_HEADER+*rows*AWX_ROW+*text;
}
int AW_QdSourcesOf(FILE *f,long base,long size,uint32_t hash,int all,int32_t stage,aw_qd_source_fn fn,void *ctx){
    unsigned char row[AWX_ROW];char text[AW_QD_SOURCE];long rows,pool,lo=0,hi,mid,at;uint32_t h;int32_t s;int n=0;
    size_t len;
    if(!sources_header(f,base,size,&rows,&pool))return -1;
    hi=rows;
    while(lo<hi){   /* the first row of (HASH, STAGE), or of HASH */
        mid=lo+(hi-lo)/2;
        if(seek_to(f,base+AWX_HEADER+mid*AWX_ROW) || fread(row,1,AWX_ROW,f)!=AWX_ROW)return -1;
        h=le32(row);s=(int32_t)le32(row+4);
        if(h<hash || (h==hash && !all && s<stage))lo=mid+1;else hi=mid;
    }
    for(;lo<rows;lo++){
        if(seek_to(f,base+AWX_HEADER+lo*AWX_ROW) || fread(row,1,AWX_ROW,f)!=AWX_ROW)return -1;
        h=le32(row);s=(int32_t)le32(row+4);
        if(h!=hash || (!all && s!=stage))break;
        at=(long)le32(row+8);len=(size_t)(row[12]|row[13]<<8);
        if(len>=sizeof(text) || at+(long)len>pool)return -1;
        if(seek_to(f,base+AWX_HEADER+rows*AWX_ROW+at) || fread(text,1,len,f)!=len)return -1;
        text[len]=0;
        if(fn)fn(ctx,s,row[14],text);
        n++;
    }
    return n;
}
int AW_QdEntryText(FILE *f,long base,long size,const aw_qd_stage_t *s,char *out,int capacity){
    if(!f || !s || !(s->flags&AW_QD_ENTRY) || s->length<1 || s->length>(uint32_t)capacity || size<0 ||
       s->offset>(uint32_t)size || s->length>(uint32_t)size-s->offset)return 0;
    if(seek_to(f,base+(long)s->offset) || fread(out,1,s->length,f)!=s->length)return 0;
    return !out[s->length-1] && !memchr(out,0,s->length-1);
}

int AW_QdTopic(const aw_qd_host_t *h,const char *id){
    int i,n=h && h->quests && id?h->quests(h->ctx):0;const char *q;
    for(i=0;i<n;i++)if((q=h->quest_id(h->ctx,i))!=NULL && !casecmp(q,id))return i;
    return -1;
}
static uint32_t stage_flags(const aw_qd_stage_t *st,int n,int32_t stage){
    int j;
    for(j=0;j<n && st[j].stage!=stage;j++);
    return j<n?st[j].flags:0;
}
int AW_QdFinished(const aw_qd_host_t *h,uint32_t hash,const aw_qd_stage_t *st,int n,int32_t kept){
    int i,fin=0,kept_dated=0;uint32_t q,f;int32_t s,d;
    for(i=0;h->history && h->history(h->ctx,i,&q,&s,&d);i++){
        if(q!=hash || s<=0)continue;
        if(s==kept)kept_dated=1;
        f=stage_flags(st,n,s);
        if(f&AW_QD_FINISHED)fin=1;else if(f&AW_QD_RESTART)fin=0;
    }
    if(kept>0 && !kept_dated){
        f=stage_flags(st,n,kept);
        if(f&AW_QD_FINISHED)fin=1;else if(f&AW_QD_RESTART)fin=0;
    }
    return fin;
}
int AW_QdMark(const aw_qd_host_t *h,uint32_t hash,int32_t stage,int32_t kept){
    int i;uint32_t q;int32_t s,d;
    if(stage==kept)return '>';
    for(i=0;h->history && h->history(h->ctx,i,&q,&s,&d);i++)if(q==hash && s==stage)return '+';
    return ' ';
}
static int earned_count(const aw_qd_host_t *h,uint32_t hash,int32_t stage){
    int i,n=0;uint32_t q;int32_t s,d;
    for(i=0;h->history && h->history(h->ctx,i,&q,&s,&d);i++)if(q==hash && s==stage)n++;
    return n;
}
/* the stages of quest ID (journal and sources); -1 without the journal index */
static int stages_of(const aw_qd_host_t *h,const char *id,aw_qd_stage_t *st,int max){
    qd_file_t awj,awx;int n;
    if(!qd_open(h,AW_QD_JOURNAL,&awj))return -1;
    (void)qd_open(h,AW_QD_SOURCES,&awx);
    n=AW_QdStagesOf(awj.f,awj.base,awj.size,awx.f,awx.base,awx.size,id,st,max);
    qd_close(&awx);qd_close(&awj);
    return n;
}
/* stage S's text on one line of WIDTH (the defines filled), or why there is none */
static void stage_line(const aw_qd_host_t *h,qd_file_t *dat,const aw_qd_stage_t *s,char *raw,char *filled,char *out,int width){
    if(!(s->flags&AW_QD_ENTRY)){AW_QdLine("(no journal entry: an index only)",out,width);return;}
    if(!raw || !dat->f || !AW_QdEntryText(dat->f,dat->base,dat->size,s,raw,AW_QD_TEXT)){
        AW_QdLine("(the entry's text is not in this image)",out,width);return;}
    if(h->expand && filled){h->expand(h->ctx,filled,AW_QD_TEXT,raw);AW_QdLine(filled,out,width);}
    else AW_QdLine(raw,out,width);
}

int AW_QdSet(const aw_qd_host_t *h,const char *id,int32_t index,int quiet){
    aw_qd_stage_t *st;int topic=AW_QdTopic(h,id),before_n,after_n,n,entry=0,i;int32_t before,after;
    uint32_t hash=AW_QdHash(id);const char *name;
    if(topic<0){
        say(h,"dbg quest: no script or dialogue of the game sets %s, so the engine keeps no stage for it.\n",id);
        return 0;
    }
    if(!playing(h)){say(h,"dbg quest: start or load a game first.\n");return 0;}
    name=h->quest_id(h->ctx,topic);
    if((st=(aw_qd_stage_t *)AW_TryMalloc(sizeof(aw_qd_stage_t)*AW_QD_STAGES))!=NULL){
        n=stages_of(h,id,st,AW_QD_STAGES);
        for(i=0;i<n;i++)if(st[i].stage==index && (st[i].flags&AW_QD_ENTRY))entry=1;
        free(st);
    }
    before=h->get(h->ctx,topic);before_n=earned_count(h,hash,index);
    AW_DebugUse(AW_DEBUG_USE_QUEST);   /* SAVE-ANCESTRY-75: the debug-use mark: dbg quest */
    h->set(h->ctx,topic,index,!quiet);
    after=h->get(h->ctx,topic);after_n=earned_count(h,hash,index);
    if(quiet)
        say(h,"SetJournalIndex %s %ld: the stage %ld -> %ld (the index alone: no entry, no notice).%s\n",name,(long)index,
            (long)before,(long)after,entry?"":" No journal entry has this index.");
    else if(after_n>before_n)
        say(h,"Journal %s %ld: the stage %ld -> %ld, with its dated entry.%s\n",name,(long)index,(long)before,(long)after,
            entry?"":" No journal entry has this index.");
    else if(after==before && index<=before)
        say(h,"Journal %s %ld: the stage stays %ld (Journal never lowers it, and this entry is earned already); "
            "add quiet to set it as SetJournalIndex does.\n",name,(long)index,(long)before);
    else say(h,"Journal %s %ld: the stage %ld -> %ld.\n",name,(long)index,(long)before,(long)after);
    return 1;
}

static void usage(const aw_qd_host_t *h){
    say(h,"Usage: dbg quest [ID or words [N [quiet] / menu] / list [all]]. Alone the quest list; an ID shows its stages "
          "and where each is set; N sets that stage as Journal does, N quiet as SetJournalIndex does; menu opens its "
          "stage list; list shows the started quests, list all counts the rest\n");
}
/* one stage's sources, printed */
typedef struct {const aw_qd_host_t *h;int n;} qd_print_t;
static void print_source(void *ctx,int32_t stage,int kind,const char *text){
    qd_print_t *p=(qd_print_t *)ctx;(void)stage;
    say(p->h,"         %s by %s: %s\n",kind&AW_QX_SET?"SetJournalIndex":"Journal",kind&AW_QX_SCRIPT?"script":"dialogue",text);
    p->n++;
}
static int show(const aw_qd_host_t *h,const aw_qd_quest_t *q){
    qd_file_t awj,awx,dat;aw_qd_stage_t *st;char *raw,*filled,line[200],state[64];int n,i,topic,fin,width,kept_row=0;
    int32_t kept;uint32_t hash=AW_QdHash(q->id);qd_print_t p;
    topic=AW_QdTopic(h,q->id);kept=topic>=0?h->get(h->ctx,topic):0;
    if(!qd_open(h,AW_QD_JOURNAL,&awj)){say(h,"dbg quest: no %s in this image.\n",AW_QD_JOURNAL);return 0;}
    (void)qd_open(h,AW_QD_SOURCES,&awx);(void)qd_open(h,AW_QD_ENTRIES,&dat);
    st=(aw_qd_stage_t *)AW_TryMalloc(sizeof(aw_qd_stage_t)*AW_QD_STAGES);
    raw=(char *)AW_TryMalloc(2*AW_QD_TEXT);filled=raw?raw+AW_QD_TEXT:NULL;
    if(!st){say(h,"dbg quest: not enough memory.\n");free(raw);qd_close(&dat);qd_close(&awx);qd_close(&awj);return 0;}
    n=AW_QdStagesOf(awj.f,awj.base,awj.size,awx.f,awx.base,awx.size,q->id,st,AW_QD_STAGES);
    if(n<0)n=0;
    fin=AW_QdFinished(h,hash,st,n,kept);
    if(kept)snprintf(state,sizeof(state),"stage %ld now, %s",(long)kept,fin?"finished":"active");
    else strcpy(state,"not started");
    say(h,"%s (%s): %s; %d stage%s\n",q->title,topic>=0?h->quest_id(h->ctx,topic):q->id,state,n,n==1?"":"s");
    if(!awx.f)say(h,"  This image has no %s: where each stage is set is not shown.\n",AW_QD_SOURCES);
    say(h,"  > the stage now, + earned with a date; F finishes the quest, R restarts it, N its name\n");
    width=h->width>20?h->width-8:40;
    if(width>(int)sizeof(line)-1)width=(int)sizeof(line)-1;
    for(i=0;i<n;i++){
        if(st[i].stage==kept)kept_row=1;
        stage_line(h,&dat,&st[i],raw,filled,line,width);
        say(h,"%c%5ld%c %s\n",AW_QdMark(h,hash,st[i].stage,kept),(long)st[i].stage,flag_char(st[i].flags),line);
        if(!awx.f)continue;
        p.h=h;p.n=0;
        (void)AW_QdSourcesOf(awx.f,awx.base,awx.size,hash,0,st[i].stage,print_source,&p);
        if(!p.n)say(h,"         set by nothing in the game's scripts or dialogue\n");
    }
    if(kept && !kept_row)say(h,"  The kept index %ld has no row of its own.\n",(long)kept);
    if(topic<0)say(h,"  No script or dialogue of the game sets this quest: the engine keeps no stage for it.\n");
    else say(h,"  dbg quest %s N sets stage N as Journal does, N quiet as SetJournalIndex does; menu opens the stage list\n",q->id);
    free(st);free(raw);qd_close(&dat);qd_close(&awx);qd_close(&awj);
    return 1;
}

/* the scripts' quests by name hash, for the catalogue's rows (one sort, then a binary search a row) */
typedef struct {uint32_t hash;int topic;} qd_key_t;
static int by_hash(const void *a,const void *b){
    const qd_key_t *x=(const qd_key_t *)a,*y=(const qd_key_t *)b;
    return x->hash<y->hash?-1:x->hash>y->hash?1:x->topic-y->topic;
}
static qd_key_t *host_keys(const aw_qd_host_t *h,int *count){
    int i,n=h->quests?h->quests(h->ctx):0;qd_key_t *k=(qd_key_t *)AW_TryMalloc(sizeof(qd_key_t)*(unsigned long)(n?n:1));
    *count=0;
    if(!k)return NULL;
    for(i=0;i<n;i++){k[i].hash=AW_QdHash(h->quest_id(h->ctx,i));k[i].topic=i;}
    if(n>1)qsort(k,(size_t)n,sizeof(qd_key_t),by_hash);
    *count=n;
    return k;
}
static int key_topic(const aw_qd_host_t *h,const qd_key_t *k,int n,const char *id){
    uint32_t want=AW_QdHash(id);int lo=0,hi=n,mid;
    while(lo<hi){mid=lo+(hi-lo)/2;if(k[mid].hash<want)lo=mid+1;else hi=mid;}
    for(;lo<n && k[lo].hash==want;lo++)if(!casecmp(h->quest_id(h->ctx,k[lo].topic),id))return k[lo].topic;
    return -1;
}

typedef struct {const char *id;int32_t stage;int fin;char title[AW_QD_TITLE];} qd_started_t;
static int by_title(const void *a,const void *b){
    const qd_started_t *x=(const qd_started_t *)a,*y=(const qd_started_t *)b;int c=casecmp(x->title,y->title);
    return c?c:casecmp(x->id,y->id);
}
static int list_quests(const aw_qd_host_t *h,int all){
    qd_file_t awq,awj,awx;aw_qd_quest_t q;aw_qd_stage_t *st;qd_started_t *s=NULL;qd_key_t *keys;int *slot=NULL;
    int n=h->quests?h->quests(h->ctx):0,i,k=0,m,started=0,finished=0,nkeys,t;long rows=-1,only=0;
    for(i=0;i<n;i++)if(h->get(h->ctx,i))started++;
    keys=host_keys(h,&nkeys);
    st=(aw_qd_stage_t *)AW_TryMalloc(sizeof(aw_qd_stage_t)*AW_QD_STAGES);
    s=(qd_started_t *)AW_TryMalloc(sizeof(qd_started_t)*(unsigned long)(started?started:1));
    slot=(int *)AW_TryMalloc(sizeof(int)*(unsigned long)(n?n:1));
    if(!keys || !st || !s || !slot){
        say(h,"dbg quest list: not enough memory.\n");free(keys);free(st);free(s);free(slot);return 0;}
    for(i=0;i<n;i++){
        int32_t v=h->get(h->ctx,i);
        slot[i]=-1;
        if(!v || k>=started)continue;
        s[k].id=h->quest_id(h->ctx,i);s[k].stage=v;s[k].fin=0;
        snprintf(s[k].title,sizeof(s[k].title),"%s",s[k].id);
        slot[i]=k++;
    }
    /* the shown names, and what the catalogue has beyond the scripts' quests: one pass over it in order */
    if(qd_open(h,AW_QD_QUESTS,&awq)){
        rows=AW_QdCatalogue(awq.f,awq.base,awq.size);
        for(i=0;i<rows;i++){
            if(!AW_QdCatalogueRow(awq.f,awq.base,i,&q))break;
            if((t=key_topic(h,keys,nkeys,q.id))<0){only++;continue;}
            if(slot[t]>=0)memcpy(s[slot[t]].title,q.title,AW_QD_TITLE);
        }
        qd_close(&awq);
    }
    if(qd_open(h,AW_QD_JOURNAL,&awj)){
        (void)qd_open(h,AW_QD_SOURCES,&awx);
        for(i=0;i<k;i++){
            m=AW_QdStagesOf(awj.f,awj.base,awj.size,awx.f,awx.base,awx.size,s[i].id,st,AW_QD_STAGES);
            s[i].fin=m>0 && AW_QdFinished(h,AW_QdHash(s[i].id),st,m,s[i].stage);
            if(s[i].fin)finished++;
        }
        qd_close(&awx);qd_close(&awj);
    }
    if(k>1)qsort(s,(size_t)k,sizeof(qd_started_t),by_title);
    say(h,"%d quest%s started, %d of them finished, marked F:\n",k,k==1?"":"s",finished);
    for(i=0;i<k;i++)say(h,"%5ld%c %s (%s)\n",(long)s[i].stage,s[i].fin?'F':' ',s[i].title,s[i].id);
    if(all && rows>=0)
        say(h,"Not started: %d of the %d quests the scripts and dialogue set, and %ld more of the %ld in the journal "
              "catalogue that nothing sets.\n",n-k,n,only,rows);
    else if(all)say(h,"Not started: %d of the %d quests the scripts and dialogue set (this image has no %s).\n",n-k,n,
                    AW_QD_QUESTS);
    else say(h,"dbg quest list all: the quests not started, counted. dbg quest ID: one quest's stages.\n");
    free(keys);free(st);free(s);free(slot);
    return 1;
}

static int is_number(const char *s){
    if(*s=='-' || *s=='+')s++;
    if(!*s)return 0;
    for(;*s;s++)if(*s<'0' || *s>'9')return 0;
    return 1;
}
int AW_QuestDbgRun(const aw_qd_host_t *h,int argc,const char *const *argv){
    char text[AW_QD_TITLE],list[200];int n=argc,quiet=0,menu=0,have=0,i,used=0;long index=0,row,matches=0;
    aw_qd_quest_t q;qd_file_t awq;
    if(argc<1){
        if(!playing(h)){
            say(h,"dbg quest: start or load a game first (dbg quest ID shows a quest's stages, dbg quest list the started ones).\n");
            return 0;
        }
        if(!h->open_quests || !h->open_quests(h->ctx)){say(h,"dbg quest: the list cannot open now (dbg quest ID, dbg quest list).\n");return 0;}
        return 1;
    }
    if(!casecmp(argv[0],"list")){
        if(argc>2 || (argc==2 && casecmp(argv[1],"all"))){usage(h);return 0;}
        return list_quests(h,argc==2);
    }
    if(n>1 && !casecmp(argv[n-1],"menu")){menu=1;n--;}
    else if(n>1 && !casecmp(argv[n-1],"quiet")){
        if(n<3 || !is_number(argv[n-2])){usage(h);return 0;}
        quiet=1;n--;
    }
    if(!menu && n>1 && is_number(argv[n-1])){index=strtol(argv[n-1],NULL,10);have=1;n--;}
    for(i=0,text[0]=0;i<n;i++){
        int k=snprintf(text+used,sizeof(text)-(size_t)used,"%s%s",i?" ":"",argv[i]);
        if(k<0 || used+k>=(int)sizeof(text)){usage(h);return 0;}
        used+=k;
    }
    if(!qd_open(h,AW_QD_QUESTS,&awq)){say(h,"dbg quest: no %s in this image.\n",AW_QD_QUESTS);return 0;}
    row=AW_QdCatalogueFind(awq.f,awq.base,awq.size,text,&q,&matches,list,sizeof(list));
    qd_close(&awq);
    if(row==-2){
        say(h,"dbg quest: %ld quests hold \"%s\": %s. Type more of the name or the id, or dbg quest alone for the list.\n",
            matches,text,list);
        return 0;
    }
    if(row<0){say(h,"dbg quest: no quest is named \"%s\" (dbg quest alone: the list; dbg quest list: the started ones).\n",text);return 0;}
    if(menu){
        if(!playing(h)){say(h,"dbg quest: start or load a game first.\n");return 0;}
        if(!h->open_stages || !h->open_stages(h->ctx,q.id)){say(h,"dbg quest: the stage list cannot open now (dbg quest %s).\n",q.id);return 0;}
        return 1;
    }
    if(have)return AW_QdSet(h,q.id,(int32_t)index,quiet);
    return show(h,&q);
}

/* ---- the quest box's rows ---- */
static int list_add(aw_qd_list_t *l,int row,const char *label,int category){
    unsigned long n=(unsigned long)strlen(label)+1;
    if(l->used+n>l->cap){
        unsigned long cap=l->cap?l->cap*2:16384;char *more;
        while(cap<l->used+n)cap*=2;
        if(!(more=(char *)AW_TryMalloc(cap)))return 0;
        if(l->pool){memcpy(more,l->pool,l->used);free(l->pool);}
        l->pool=more;l->cap=cap;
    }
    l->at[row]=l->used;l->cat[row]=(unsigned char)category;
    memcpy(l->pool+l->used,label,n);l->used+=n;
    return 1;
}
static const aw_qd_list_t *sort_list;
/* the title of a label: after its stage column (six characters), up to the tab */
static int title_cmp(const char *a,const char *b){
    int x,y;
    for(a+=6,b+=6;;a++,b++){
        x=*a=='\t'?0:fold((unsigned char)*a);y=*b=='\t'?0:fold((unsigned char)*b);
        if(x!=y || !x)return x-y;
    }
}
static int by_box_order(const void *a,const void *b){
    int i=*(const int *)a,j=*(const int *)b,si=sort_list->cat[i]!=AW_QD_CAT_NEW,sj=sort_list->cat[j]!=AW_QD_CAT_NEW,c;
    if(si!=sj)return sj-si;                     /* the started ones first */
    c=title_cmp(sort_list->pool+sort_list->at[i],sort_list->pool+sort_list->at[j]);
    return c?c:strcmp(sort_list->pool+sort_list->at[i],sort_list->pool+sort_list->at[j]);
}
void AW_QdListFree(aw_qd_list_t *l){
    if(!l)return;
    free(l->pool);free(l->at);free(l->cat);free(l->order);
    memset(l,0,sizeof(*l));
}
int AW_QdListBuild(const aw_qd_host_t *h,aw_qd_list_t *l){
    qd_file_t awq,awj,awx;aw_qd_quest_t q;aw_qd_stage_t *st=NULL;qd_key_t *keys=NULL;long rows;int i,nkeys,t,m,fin,ok=0;
    char label[AW_QD_TITLE+AW_QD_ID+16],stage[8];int32_t v;
    AW_QdListFree(l);
    if(!qd_open(h,AW_QD_QUESTS,&awq)){say(h,"dbg quest: no %s in this image.\n",AW_QD_QUESTS);return 0;}
    rows=AW_QdCatalogue(awq.f,awq.base,awq.size);
    if(rows<1){say(h,"dbg quest: %s is not an AWQ1 catalogue.\n",AW_QD_QUESTS);qd_close(&awq);return 0;}
    (void)qd_open(h,AW_QD_JOURNAL,&awj);(void)qd_open(h,AW_QD_SOURCES,&awx);
    keys=host_keys(h,&nkeys);
    st=(aw_qd_stage_t *)AW_TryMalloc(sizeof(aw_qd_stage_t)*AW_QD_STAGES);
    l->at=(unsigned long *)AW_TryMalloc(sizeof(unsigned long)*(unsigned long)rows);
    l->cat=(unsigned char *)AW_TryMalloc((unsigned long)rows);
    l->order=(int *)AW_TryMalloc(sizeof(int)*(unsigned long)rows);
    if(!keys || !st || !l->at || !l->cat || !l->order){say(h,"dbg quest: not enough memory for the list.\n");goto done;}
    for(i=0;i<rows;i++){
        if(!AW_QdCatalogueRow(awq.f,awq.base,i,&q)){say(h,"dbg quest: %s unreadable.\n",AW_QD_QUESTS);goto done;}
        t=key_topic(h,keys,nkeys,q.id);v=t>=0?h->get(h->ctx,t):0;fin=0;
        if(v){
            m=awj.f?AW_QdStagesOf(awj.f,awj.base,awj.size,awx.f,awx.base,awx.size,q.id,st,AW_QD_STAGES):0;
            fin=m>0 && AW_QdFinished(h,AW_QdHash(q.id),st,m,v);
            if(v>9999 || v<-999)strcpy(stage,"####");else snprintf(stage,sizeof(stage),"%4ld",(long)v);
            l->started++;if(fin)l->finished++;
        }else strcpy(stage,"    ");
        snprintf(label,sizeof(label),"%s%c %s\t%s",stage,fin?'F':' ',q.title[0]?q.title:q.id,q.id);
        if(!list_add(l,i,label,!v?AW_QD_CAT_NEW:fin?AW_QD_CAT_FINISHED:AW_QD_CAT_ACTIVE)){
            say(h,"dbg quest: not enough memory for the list.\n");goto done;}
        l->order[i]=i;
    }
    l->count=(int)rows;
    sort_list=l;
    qsort(l->order,(size_t)l->count,sizeof(int),by_box_order);
    sort_list=NULL;
    ok=1;
 done:
    free(keys);free(st);qd_close(&awx);qd_close(&awj);qd_close(&awq);
    if(!ok)AW_QdListFree(l);
    return ok;
}
const char *AW_QdListLabel(const aw_qd_list_t *l,int row){
    return l && l->pool && row>=0 && row<l->count?l->pool+l->at[l->order[row]]:"";
}
int AW_QdListCategory(const aw_qd_list_t *l,int row){
    return l && l->cat && row>=0 && row<l->count?l->cat[l->order[row]]:AW_QD_CAT_ALL;
}
int AW_QdListId(const aw_qd_list_t *l,int row,char *out,int size){
    const char *s=strchr(AW_QdListLabel(l,row),'\t');int n;
    if(size>0)out[0]=0;
    if(!s || !s[1] || (n=(int)strlen(s+1))+1>size)return 0;
    memcpy(out,s+1,(size_t)n+1);
    return 1;
}
int AW_QdListDetail(const aw_qd_host_t *h,const aw_qd_list_t *l,int row,char *out,int size){
    char id[AW_QD_ID];aw_qd_stage_t *st;int n,topic,cat;int32_t v;
    if(size<1)return 0;
    out[0]=0;
    if(!AW_QdListId(l,row,id,sizeof(id)) || !(st=(aw_qd_stage_t *)AW_TryMalloc(sizeof(aw_qd_stage_t)*AW_QD_STAGES)))return 0;
    n=stages_of(h,id,st,AW_QD_STAGES);free(st);
    if(n<0)n=0;
    topic=AW_QdTopic(h,id);v=topic>=0?h->get(h->ctx,topic):0;cat=AW_QdListCategory(l,row);
    if(v)snprintf(out,(size_t)size,"%s: stage %ld, %d stages\t%s",id,(long)v,n,cat==AW_QD_CAT_FINISHED?"finished":"active");
    else snprintf(out,(size_t)size,"%s: not started, %d stage%s\t%s",id,n,n==1?"":"s",topic<0?"nothing sets it":"to start");
    return (int)strlen(out);
}

/* ---- a quest's stage box ---- */
int AW_QdStagesBuild(const aw_qd_host_t *h,const char *id,aw_qd_stages_t *s){
    qd_file_t awq,dat;aw_qd_quest_t q;char *raw,line[AW_QD_LABEL];int n,i,zero=0;uint32_t hash;
    memset(s,0,sizeof(*s));
    lower_id(id,s->id,sizeof(s->id));
    snprintf(s->title,sizeof(s->title),"%s",s->id);
    if(qd_open(h,AW_QD_QUESTS,&awq)){
        if(AW_QdCatalogueById(awq.f,awq.base,awq.size,id,&q)>=0 && q.title[0])memcpy(s->title,q.title,AW_QD_TITLE);
        qd_close(&awq);
    }
    s->topic=AW_QdTopic(h,id);s->kept=s->topic>=0?h->get(h->ctx,s->topic):0;
    n=stages_of(h,id,s->stage+1,AW_QD_STAGES);
    if(n<0){say(h,"dbg quest: no %s in this image.\n",AW_QD_JOURNAL);return 0;}
    for(i=1;i<=n;i++)if(s->stage[i].stage==0)zero=1;
    if(zero){memmove(s->stage,s->stage+1,sizeof(aw_qd_stage_t)*(size_t)n);s->count=n;}
    else {memset(&s->stage[0],0,sizeof(s->stage[0]));s->stage[0].flags=AW_QD_START;s->count=n+1;}
    hash=AW_QdHash(id);
    raw=(char *)AW_TryMalloc(2*AW_QD_TEXT);
    (void)qd_open(h,AW_QD_ENTRIES,&dat);
    for(i=0;i<s->count;i++){
        const aw_qd_stage_t *g=&s->stage[i];
        if(g->flags&AW_QD_START){
            snprintf(s->label[i],AW_QD_LABEL,"%c%4d  back to the start (quiet only)",AW_QdMark(h,hash,0,s->kept),0);
            continue;
        }
        stage_line(h,&dat,g,raw,raw?raw+AW_QD_TEXT:NULL,line,AW_QD_LABEL-16);
        snprintf(s->label[i],AW_QD_LABEL,"%c%4ld%c %.80s",AW_QdMark(h,hash,g->stage,s->kept),(long)g->stage,
                 flag_char(g->flags),line);
    }
    qd_close(&dat);free(raw);
    return 1;
}
typedef struct {int n,kind;char first[AW_QD_SOURCE];} qd_first_t;
static void first_source(void *ctx,int32_t stage,int kind,const char *text){
    qd_first_t *f=(qd_first_t *)ctx;(void)stage;
    if(!f->n++){f->kind=kind;snprintf(f->first,sizeof(f->first),"%s",text);}
}
int AW_QdStagesDetail(const aw_qd_host_t *h,const aw_qd_stages_t *s,int row,char *out,int size){
    qd_file_t awx;qd_first_t f;const aw_qd_stage_t *g;char more[16];
    if(size<1)return 0;
    out[0]=0;
    if(!s || row<0 || row>=s->count)return 0;
    g=&s->stage[row];
    if(g->flags&AW_QD_START){snprintf(out,(size_t)size,"SetJournalIndex %s 0: not started\tquiet only",s->id);return (int)strlen(out);}
    memset(&f,0,sizeof(f));
    if(qd_open(h,AW_QD_SOURCES,&awx)){
        (void)AW_QdSourcesOf(awx.f,awx.base,awx.size,AW_QdHash(s->id),0,g->stage,first_source,&f);
        qd_close(&awx);
    }
    if(f.n>1)snprintf(more,sizeof(more)," +%d",f.n-1);else more[0]=0;
    if(f.n)snprintf(out,(size_t)size,"%s%s\t%s %s%s",g->flags&AW_QD_FINISHED?"Ends it. ":"",f.first,
                    f.kind&AW_QX_SET?"SetJournalIndex":"Journal",f.kind&AW_QX_SCRIPT?"script":"dialogue",more);
    else snprintf(out,(size_t)size,"%sset by nothing in the game data",g->flags&AW_QD_FINISHED?"Ends it. ":"");
    return (int)strlen(out);
}
int AW_QdStagesChoose(const aw_qd_host_t *h,const aw_qd_stages_t *s,int row,int quiet){
    if(!s || row<0 || row>=s->count)return 0;
    if(s->stage[row].flags&AW_QD_START){
        if(!quiet){
            say(h,"dbg quest: Journal never lowers a stage: turn quiet on (Space) to set %s back to the start.\n",s->id);
            return 0;
        }
        return AW_QdSet(h,s->id,0,1);
    }
    return AW_QdSet(h,s->id,s->stage[row].stage,quiet);
}

#ifndef AW_QUESTDBG_RULES_ONLY
/* ---- the game ---- */
extern int com_fopen_buffer;
int AW_ConsoleWidth(void);     /* aw_console.c */
static int open_quests(void *ctx);
static int open_stages(void *ctx,const char *id);
static long game_open(void *ctx,const char *name,FILE **f){
    long size;(void)ctx;
    *f=NULL;
    /* small random reads (a binary search and a quest's rows); the catalogue is read in order */
    if(strcmp(name,AW_QD_QUESTS))com_fopen_buffer=1024;
    size=COM_FOpenFile((char *)name,f);
    com_fopen_buffer=0;
    return *f?size:-1;
}
static void game_print(void *ctx,const char *text){(void)ctx;Con_Printf("%s",text);}
static int game_quests(void *ctx){(void)ctx;return AW_MwscriptQuestCount();}
static const char *game_id(void *ctx,int i){(void)ctx;return AW_MwscriptQuestId(i);}
static int32_t game_get(void *ctx,int i){(void)ctx;return AW_MwscriptQuestIndex(i);}
static void game_set(void *ctx,int i,int32_t index,int advance){(void)ctx;AW_MwscriptQuestSet(i,index,advance);}
static int game_history(void *ctx,int i,uint32_t *quest,int32_t *stage,int32_t *days){
    (void)ctx;
    if(i<0 || i>=aw_jhist.count || !aw_jhist.entry)return 0;
    *quest=aw_jhist.entry[i].quest;*stage=aw_jhist.entry[i].stage;*days=aw_jhist.entry[i].days;
    return 1;
}
static int game_expand(void *ctx,char *out,int capacity,const char *raw){
    aw_textdef_values_t v;(void)ctx;
    AW_TextDefinesPlayer(&v);
    return AW_TextDefines(out,capacity,raw,&v);
}
static int game_playing(void *ctx){(void)ctx;return sv.active && svs.maxclients==1;}
static aw_qd_host_t qd_game={NULL,game_open,game_print,game_quests,game_id,game_get,game_set,game_history,game_expand,
                             open_quests,open_stages,game_playing,38};
static const aw_qd_host_t *qd_host(void){qd_game.width=AW_ConsoleWidth();return &qd_game;}

/* The boxes (the list box dbg tp uses, aw_listbox.c): one at a time, their rows held only while one is open. The
 * quest box's rows: one label pool and a few bytes a row (about 40 KB for the three masters' 758 quests); the stage
 * box: one block of aw_qd_stages_t (about 8 KB). */
static aw_qd_list_t box_quests;
static aw_qd_stages_t *box_stages;
static int quiet_switch;                 /* the stage box's switch: off, so a stage is set as Journal does */
static char box_title[AW_QD_TITLE+16],box_detail[AW_QD_DETAIL];
static int detail_row=-1;
static const char *const category_names[AW_QD_CATS]={"All","Active","Finished","To start"};

static const char *quest_label(void *ctx,int row){(void)ctx;return AW_QdListLabel(&box_quests,row);}
static int quest_category(void *ctx,int row){(void)ctx;return AW_QdListCategory(&box_quests,row);}
static const char *quest_detail(void *ctx,int row){
    (void)ctx;
    if(row!=detail_row){detail_row=row;(void)AW_QdListDetail(qd_host(),&box_quests,row,box_detail,sizeof(box_detail));}
    return box_detail;
}
static void quest_chosen(void *ctx,int row){
    char id[AW_QD_ID],line[AW_QD_ID+40];(void)ctx;
    if(!AW_QdListId(&box_quests,row,id,sizeof(id)))return;
    /* the stage box opens once this box has closed (one box at a time), as dbg give's count box does */
    Q_snprintf(line,sizeof(line),"aw_mwscript_status quest \"%s\" menu\n",id);
    Cbuf_AddText(line);
}
static void quest_closed(void *ctx){(void)ctx;AW_QdListFree(&box_quests);detail_row=-1;box_detail[0]=0;}
static int open_quests(void *ctx){
    aw_listbox_spec_t s;double t0=Sys_FloatTime();(void)ctx;
    if(AW_ListBoxActive())return 1;
    quest_closed(NULL);
    if(!AW_QdListBuild(qd_host(),&box_quests)){quest_closed(NULL);return 0;}
    memset(&s,0,sizeof(s));
    s.title="Quests: Enter shows the stages";s.count=box_quests.count;s.label=quest_label;s.chosen=quest_chosen;
    s.closed=quest_closed;s.category_names=category_names;s.categories=AW_QD_CATS;s.category=quest_category;
    s.detail=quest_detail;
    if(!AW_ListBoxOpen(&s)){quest_closed(NULL);return 0;}
    Con_Printf("dbg quest: %d quests, %d started, %d finished; %lu bytes held while the list is open, %.0f ms.\n",
               box_quests.count,box_quests.started,box_quests.finished,
               box_quests.cap+(unsigned long)box_quests.count*(sizeof(unsigned long)+1+sizeof(int)),
               (Sys_FloatTime()-t0)*1000);
    return 1;
}
static const char *stage_label(void *ctx,int row){
    (void)ctx;
    return box_stages && row>=0 && row<box_stages->count?box_stages->label[row]:"";
}
static const char *stage_detail(void *ctx,int row){
    (void)ctx;
    if(row!=detail_row){detail_row=row;(void)AW_QdStagesDetail(qd_host(),box_stages,row,box_detail,sizeof(box_detail));}
    return box_detail;
}
static void stage_chosen(void *ctx,int row){(void)ctx;if(box_stages)(void)AW_QdStagesChoose(qd_host(),box_stages,row,quiet_switch);}
static void stage_closed(void *ctx){(void)ctx;free(box_stages);box_stages=NULL;detail_row=-1;box_detail[0]=0;}
static int open_stages(void *ctx,const char *id){
    aw_listbox_spec_t s;(void)ctx;
    if(AW_ListBoxActive())return 1;
    stage_closed(NULL);
    if(!(box_stages=(aw_qd_stages_t *)AW_TryMalloc(sizeof(aw_qd_stages_t)))){Con_Printf("dbg quest: not enough memory.\n");return 0;}
    if(!AW_QdStagesBuild(qd_host(),id,box_stages)){stage_closed(NULL);return 0;}
    Q_snprintf(box_title,sizeof(box_title),"%s: Enter sets",box_stages->title);
    memset(&s,0,sizeof(s));
    s.title=box_title;s.count=box_stages->count;s.label=stage_label;s.chosen=stage_chosen;s.closed=stage_closed;
    s.detail=stage_detail;s.check="quiet: the index alone";s.checked=&quiet_switch;
    if(!AW_ListBoxOpen(&s)){stage_closed(NULL);return 0;}
    Con_Printf("dbg quest: %s, %d rows, %lu bytes held while the list is open.\n",box_stages->id,box_stages->count,
               (unsigned long)sizeof(aw_qd_stages_t));
    return 1;
}
void AW_QuestDbgCommand(void){
    const char *argv[16];int argc=0,i;
    for(i=2;i<Cmd_Argc() && argc<16;i++)argv[argc++]=Cmd_Argv(i);
    (void)AW_QuestDbgRun(qd_host(),argc,argv);
}
#endif
