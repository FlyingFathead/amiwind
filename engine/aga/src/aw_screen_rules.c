/* SPDX-License-Identifier: GPL-2.0-or-later
 * DBG-SCREEN-REPORT-73: the screen report's rules (aw_screen.h; docs/DEBUG_SCREEN_REPORT.md, schema "aw-screen 1"):
 * the report's tables, the logical ids, which window a drawn text belongs to, the generations and the line format.
 * No engine dependencies: host tested (tests/aga_screen_test.c). Only integers are formatted (no C library number
 * formatting: aw_format.c is the engine's). */
#include <string.h>
#include "aw_screen.h"
#include "aw_layout.h"

static void copy(char *out,int capacity,const char *text) {
    int n=0;
    if(capacity<=0)return;
    if(text)while(text[n] && n<capacity-1){out[n]=text[n];n++;}
    out[n]=0;
}
static void rect_copy(int out[4],const int *r) {
    int i;
    for(i=0;i<4;i++)out[i]=r?r[i]:0;
}
void AW_ScreenReset(aw_screen_t *s) {memset(s,0,sizeof(*s));}
int AW_ScreenFind(const aw_screen_t *s,const char *name) {
    int i;
    for(i=0;i<s->windows;i++)if(!strcmp(s->window[i].name,name))return i;
    return -1;
}
int AW_ScreenWindow(aw_screen_t *s,const char *name,const char *title,int modal,const int *rect) {
    aw_screen_window_t *w;
    if(!name || !*name || AW_ScreenFind(s,name)>=0)return -1;
    if(s->windows>=AW_SCREEN_WINDOWS){s->cut++;return -1;}
    w=&s->window[s->windows];
    copy(w->name,sizeof(w->name),name);copy(w->title,sizeof(w->title),title);
    w->modal=modal!=0;w->framed=rect!=NULL;rect_copy(w->rect,rect);w->gen=0;
    return s->windows++;
}
static int blank(const char *text) {
    if(!text)return 1;
    for(;*text;text++)if((unsigned char)*text>' ')return 0;
    return 1;
}
int AW_ScreenText(aw_screen_t *s,const char *win,const char *kind,const int rect[4],const char *text) {
    aw_screen_text_t *t;
    if(blank(text))return -1;
    if(s->texts>=AW_SCREEN_TEXTS){s->cut++;return -1;}
    t=&s->text[s->texts];
    copy(t->win,sizeof(t->win),win);copy(t->kind,sizeof(t->kind),kind?kind:"text");
    copy(t->text,sizeof(t->text),text);rect_copy(t->rect,rect);
    return s->texts++;
}
void AW_ScreenId(char *out,int capacity,const char *id_kind,const char *id_name) {
    int n=0,space=0;const char *p;
    if(capacity<=0)return;
    for(p=id_kind?id_kind:"";*p && n<capacity-1;p++)out[n++]=*p;
    if(id_name && n<capacity-1){
        out[n++]=':';
        for(p=id_name;*p && n<capacity-1;p++){
            unsigned char c=(unsigned char)*p;
            if(c<=' '){space=n>0 && out[n-1]!=':';continue;}
            if(space){out[n++]=' ';space=0;if(n>=capacity-1)break;}
            out[n++]=(char)(c>='A' && c<='Z'?c-'A'+'a':c);
        }
    }
    out[n]=0;
}
/* ID is BASE, or BASE "#N" */
static int same_base(const char *id,const char *base) {
    int n=(int)strlen(base);
    return !strncmp(id,base,(size_t)n) && (id[n]==0 || id[n]=='#');
}
int AW_ScreenTarget(aw_screen_t *s,const char *win,const char *kind,const char *id_kind,const char *id_name,
                    const int rect[4],const char *label,const char *rec,int on,int hover,int sel,const char *key) {
    aw_screen_target_t *t;char base[AW_SCREEN_ID-5];int i,repeat=1,n;
    if(s->targets>=AW_SCREEN_TARGETS){s->cut++;return -1;}
    AW_ScreenId(base,sizeof(base),id_kind,id_name);
    for(i=0;i<s->targets;i++)if(!strcmp(s->target[i].win,win?win:"") && same_base(s->target[i].id,base))repeat++;
    t=&s->target[s->targets];
    copy(t->win,sizeof(t->win),win);copy(t->kind,sizeof(t->kind),kind);copy(t->id,sizeof(t->id),base);
    if(repeat>1 && (n=(int)strlen(t->id))<(int)sizeof(t->id)-5){   /* "#" and up to 3 digits (AW_SCREEN_TARGETS) */
        t->id[n++]='#';
        if(repeat>=100)t->id[n++]=(char)('0'+repeat/100%10);
        if(repeat>=10)t->id[n++]=(char)('0'+repeat/10%10);
        t->id[n++]=(char)('0'+repeat%10);t->id[n]=0;
    }
    copy(t->label,sizeof(t->label),label);copy(t->rec,sizeof(t->rec),rec);copy(t->key,sizeof(t->key),key);
    rect_copy(t->rect,rect);t->on=on!=0;t->hover=hover!=0;t->sel=sel!=0;
    return s->targets++;
}
void AW_ScreenPointer(aw_screen_t *s,const char *win,int x,int y,int down) {
    if(s->pointer)return;
    s->pointer=1;copy(s->pointer_win,sizeof(s->pointer_win),win);s->px=x;s->py=y;s->down=down!=0;
}
static int sink_window(void *r,const char *name,const char *title,int modal,const int *rect)
    {return AW_ScreenWindow((aw_screen_t *)r,name,title,modal,rect);}
static int sink_text(void *r,const char *win,const char *kind,const int rect[4],const char *text)
    {return AW_ScreenText((aw_screen_t *)r,win,kind,rect,text);}
static int sink_target(void *r,const char *win,const char *kind,const char *id_kind,const char *id_name,
                       const int rect[4],const char *label,const char *rec,int on,int hover,int sel,const char *key)
    {return AW_ScreenTarget((aw_screen_t *)r,win,kind,id_kind,id_name,rect,label,rec,on,hover,sel,key);}
static void sink_pointer(void *r,const char *win,int x,int y,int down){AW_ScreenPointer((aw_screen_t *)r,win,x,y,down);}
void AW_ScreenSink(aw_screen_sink_t *k,aw_screen_t *s) {
    k->report=s;k->window=sink_window;k->text=sink_text;k->target=sink_target;k->pointer=sink_pointer;
}

/* ---- which window a drawn text belongs to ---- */
static int is_frame(int kind){return kind==AW_LAYOUT_BOX || kind==AW_LAYOUT_THIN_BOX || kind==AW_LAYOUT_BUTTON;}
static int covers(const aw_screen_drawn_t *f,const aw_screen_drawn_t *t) {
    return t->x>=f->x && t->y>=f->y && t->x+t->w<=f->x+f->w && t->y+t->h<=f->y+f->h;
}
static int holds(const int r[4],int x,int y){return x>=r[0] && x<r[0]+r[2] && y>=r[1] && y<r[1]+r[3];}
/* NEEDLE's letters, every blank left out, are a run of HAY's letters (a wrapped line of the notice) */
static int letters_in(const char *hay,const char *needle) {
    const char *h,*p,*q;
    while(*needle && (unsigned char)*needle<=' ')needle++;
    if(!*needle || !hay)return 0;
    for(h=hay;*h;h++){
        if((unsigned char)*h<=' ')continue;
        for(p=h,q=needle;;){
            while(*q && (unsigned char)*q<=' ')q++;
            while(*p && (unsigned char)*p<=' ')p++;
            if(!*q)return 1;
            if(!*p || *p!=*q)break;
            p++;q++;
        }
    }
    return 0;
}
static int is(const char *a,const char *b){return a && b && !strcmp(a,b);}
#define TITLE_BAND 18   /* a framed window's title row: the frame's edge and the 12-row title bar (aw_icons.c title_bar) */
void AW_ScreenAttribute(aw_screen_t *s,const aw_screen_drawn_t *d,int n,const char *notice,const char *name) {
    int i,k,w,rect[4],cx,cy,covered;const char *win,*kind;
    int notices=AW_ScreenFind(s,"notices");
    for(i=0;i<n;i++){
        const aw_screen_drawn_t *t=&d[i];
        if(t->kind!=AW_LAYOUT_TEXT || blank(t->text))continue;
        for(covered=0,k=i+1;k<n && !covered;k++)covered=is_frame(d[k].kind) && covers(&d[k],t);
        if(covered){s->hidden++;continue;}
        rect[0]=t->x;rect[1]=t->y;rect[2]=t->w;rect[3]=t->h;cx=t->x+t->w/2;cy=t->y+t->h/2;
        win=NULL;
        if(notices>=0 && notice && letters_in(notice,t->text))win="notices";
        for(w=0;w<s->windows && !win;w++)if(s->window[w].framed && holds(s->window[w].rect,cx,cy))win=s->window[w].name;
        for(w=0;w<s->windows && !win;w++)
            if(!s->window[w].framed && !is(s->window[w].name,"console") && !is(s->window[w].name,"notices"))win=s->window[w].name;
        if(!win)continue;
        w=AW_ScreenFind(s,win);
        /* the title: the window's title text in its title row (a framed window's top TITLE_BAND rows; a list row with the
         * same words, the inventory's worn weapon, stays a text) */
        if(is(win,"notices"))kind="notice";
        else if(is(t->text,s->window[w].title) && (!s->window[w].framed || t->y<s->window[w].rect[1]+TITLE_BAND))kind="title";
        else if(is(win,"game"))kind=is(t->text,name)?"name":"hud";
        else kind="text";
        /* the same text at the same place again (the frame drawn twice while the report waited), or its shadow (the
         * same words one pixel aside: the inventory's weight and armour lines): one text, the first drawn */
        for(k=0;k<s->texts;k++){
            const aw_screen_text_t *o=&s->text[k];
            if(is(o->win,win) && is(o->text,t->text) && o->rect[2]==rect[2] && o->rect[3]==rect[3] &&
               o->rect[0]-rect[0]<=1 && rect[0]-o->rect[0]<=1 && o->rect[1]-rect[1]<=1 && rect[1]-o->rect[1]<=1)break;
        }
        if(k<s->texts)continue;
        AW_ScreenText(s,win,kind,rect,t->text);
    }
}
static int window_of(const aw_screen_t *s,const char *win){int w=AW_ScreenFind(s,win);return w<0?AW_SCREEN_WINDOWS:w;}
/* each entry's window index, worked out once (static: the 68k stack is small) */
static short text_window[AW_SCREEN_TEXTS],target_window[AW_SCREEN_TARGETS];
static int text_before(const aw_screen_t *s,int a,int b) {
    const aw_screen_text_t *x=&s->text[a],*y=&s->text[b];
    if(text_window[a]!=text_window[b])return text_window[a]<text_window[b];
    if(x->rect[1]!=y->rect[1])return x->rect[1]<y->rect[1];
    return x->rect[0]<y->rect[0];
}
void AW_ScreenOrder(aw_screen_t *s) {
    int i,j,v;
    for(i=0;i<s->texts;i++)text_window[i]=(short)window_of(s,s->text[i].win);
    for(i=0;i<s->targets;i++)target_window[i]=(short)window_of(s,s->target[i].win);
    for(i=0;i<s->texts;i++){   /* insertion by index: stable, nothing moved but the indices */
        v=i;
        for(j=i;j>0 && text_before(s,v,s->text_order[j-1]);j--)s->text_order[j]=s->text_order[j-1];
        s->text_order[j]=(short)v;
    }
    for(i=0;i<s->targets;i++){
        v=i;
        for(j=i;j>0 && target_window[v]<target_window[s->target_order[j-1]];j--)s->target_order[j]=s->target_order[j-1];
        s->target_order[j]=(short)v;
    }
    s->ordered=1;
}

/* ---- the generations ---- */
#define FNV_START 2166136261UL
static unsigned long mix_byte(unsigned long h,unsigned c){return ((h^(c&255u))*16777619UL)&0xffffffffUL;}
static unsigned long mix(unsigned long h,const char *text) {
    for(;text && *text;text++)h=mix_byte(h,(unsigned char)*text);
    return mix_byte(h,0);
}
static unsigned long mix_int(unsigned long h,long v) {
    unsigned long u=(unsigned long)v;int i;
    for(i=0;i<4;i++)h=mix_byte(h,(unsigned)(u>>(8*i)));
    return h;
}
static unsigned long mix_rect(unsigned long h,const int r[4]) {
    int i;
    for(i=0;i<4;i++)h=mix_int(h,r[i]);
    return h;
}
static unsigned long window_hash(const aw_screen_t *s,int w) {
    const aw_screen_window_t *win=&s->window[w];unsigned long h=FNV_START;int i;
    h=mix(h,win->name);h=mix(h,win->title);h=mix_int(h,win->modal);h=mix_int(h,win->framed);h=mix_rect(h,win->rect);
    if(strcmp(win->name,"game"))
        for(i=0;i<s->texts;i++){
            const aw_screen_text_t *t=&s->text[i];
            if(strcmp(t->win,win->name))continue;
            h=mix(h,t->kind);h=mix_rect(h,t->rect);h=mix(h,t->text);
        }
    for(i=0;i<s->targets;i++){
        const aw_screen_target_t *t=&s->target[i];
        if(strcmp(t->win,win->name))continue;
        h=mix(h,t->kind);h=mix(h,t->id);h=mix_rect(h,t->rect);h=mix(h,t->label);h=mix(h,t->rec);
        h=mix_int(h,t->on);h=mix(h,t->key);
    }
    return h;
}
int AW_ScreenGenerations(aw_screen_t *s,aw_screen_seen_t *seen) {
    unsigned long stack=FNV_START,h;int w,k,moved;
    for(w=0;w<s->windows;w++){
        h=window_hash(s,w);
        for(k=0;k<seen->count && strcmp(seen->name[k],s->window[w].name);k++);
        if(k==seen->count){
            if(k<AW_SCREEN_SEEN){copy(seen->name[k],AW_SCREEN_NAME,s->window[w].name);seen->hash[k]=h;seen->gen[k]=1;seen->count++;}
            else k=-1;
        }else if(seen->hash[k]!=h){seen->hash[k]=h;seen->gen[k]++;}
        s->window[w].gen=k>=0?seen->gen[k]:0;
        stack=mix(stack,s->window[w].name);stack=mix_int(stack,(long)s->window[w].gen);
    }
    moved=!seen->gen_screen || stack!=seen->stack;
    if(moved){seen->stack=stack;seen->gen_screen++;}
    s->gen=seen->gen_screen;
    return moved;
}

/* ---- the lines ---- */
typedef struct {char *out;int capacity,n,over;} line_t;   /* over: something did not fit */
static void put_char(line_t *b,char c){if(b->n<b->capacity-1)b->out[b->n++]=c;else b->over=1;}
static void put(line_t *b,const char *text){for(;*text;text++)put_char(b,*text);}
static void put_number(line_t *b,long v) {
    char digits[24];int n=0;unsigned long u;
    if(v<0){put_char(b,'-');u=(unsigned long)(-(v+1))+1UL;}else u=(unsigned long)v;
    do{digits[n++]=(char)('0'+u%10);u/=10;}while(u && n<(int)sizeof(digits));
    while(n)put_char(b,digits[--n]);
}
static void put_unsigned(line_t *b,unsigned long u) {
    char digits[24];int n=0;
    do{digits[n++]=(char)('0'+u%10);u/=10;}while(u && n<(int)sizeof(digits));
    while(n)put_char(b,digits[--n]);
}
/* a JSON string of TEXT, at most LIMIT bytes written (cut before a character that would pass it): " and \ escaped,
 * every byte outside printable ASCII as \u00XX */
static void put_string(line_t *b,const char *text,int limit) {
    static const char hex[]="0123456789abcdef";int used=0;
    put_char(b,'"');
    for(;text && *text;text++){
        unsigned char c=(unsigned char)*text;int need=c=='"' || c=='\\'?2:c<32 || c>126?6:1;
        if(used+need>limit)break;
        used+=need;
        if(need==2){put_char(b,'\\');put_char(b,(char)c);}
        else if(need==6){put(b,"\\u00");put_char(b,hex[c>>4]);put_char(b,hex[c&15]);}
        else put_char(b,(char)c);
    }
    put_char(b,'"');
}
static void put_key(line_t *b,const char *name){put_char(b,',');put_char(b,'"');put(b,name);put(b,"\":");}
static void field_string(line_t *b,const char *name,const char *text,int limit){put_key(b,name);put_string(b,text,limit);}
static void field_nullable(line_t *b,const char *name,const char *text,int limit) {
    put_key(b,name);
    if(text && *text)put_string(b,text,limit);else put(b,"null");
}
static void field_number(line_t *b,const char *name,long v){put_key(b,name);put_number(b,v);}
static void field_unsigned(line_t *b,const char *name,unsigned long v){put_key(b,name);put_unsigned(b,v);}
static void field_bool(line_t *b,const char *name,int v){put_key(b,name);put(b,v?"true":"false");}
static void field_rect(line_t *b,const char *name,const int r[4]) {
    int i;
    put_key(b,name);put_char(b,'[');
    for(i=0;i<4;i++){if(i)put_char(b,',');put_number(b,r[i]);}
    put_char(b,']');
}
static void record(line_t *b,const char *r){put(b,AW_SCREEN_PREFIX);put(b,"{\"r\":\"");put(b,r);put_char(b,'"');}
int AW_ScreenLines(const aw_screen_t *s){return 2+s->windows+s->texts+s->targets;}
int AW_ScreenLine(const aw_screen_t *s,int i,char *out,int capacity) {
    line_t b;
    if(capacity<=0)return 0;
    b.out=out;b.capacity=capacity-1;b.n=0;b.over=0;   /* room kept for the line end */
    if(i==0){
        const char *top=s->windows?s->window[0].name:"game",*input="game";int w;
        for(w=0;w<s->windows;w++)if(s->window[w].modal){input=s->window[w].name;break;}
        record(&b,"screen");
        field_unsigned(&b,"seq",s->seq);field_unsigned(&b,"frame",s->frame);field_unsigned(&b,"gen",s->gen);
        field_string(&b,"why",s->ask?"ask":"push",8);field_number(&b,"ms",s->ms);
        put_key(&b,"size");put_char(&b,'[');put_number(&b,s->width);put_char(&b,',');put_number(&b,s->height);put_char(&b,']');
        field_string(&b,"top",top,AW_SCREEN_NAME);field_string(&b,"input",input,AW_SCREEN_NAME);
        put_key(&b,"pointer");
        if(s->pointer){
            put(&b,"{\"win\":");put_string(&b,s->pointer_win,AW_SCREEN_NAME);
            field_number(&b,"x",s->px);field_number(&b,"y",s->py);field_bool(&b,"down",s->down);put_char(&b,'}');
        }else put(&b,"null");
    }else if(--i<s->windows){
        const aw_screen_window_t *w=&s->window[i];
        record(&b,"window");
        field_number(&b,"z",i);field_string(&b,"name",w->name,AW_SCREEN_NAME);field_unsigned(&b,"gen",w->gen);
        field_bool(&b,"modal",w->modal);
        if(w->framed)field_rect(&b,"rect",w->rect);else{put_key(&b,"rect");put(&b,"null");}
        field_nullable(&b,"title",w->title,240);
    }else if((i-=s->windows)<s->texts){
        const aw_screen_text_t *t=&s->text[s->ordered?s->text_order[i]:i];
        record(&b,"text");
        field_string(&b,"win",t->win,AW_SCREEN_NAME);field_string(&b,"kind",t->kind,AW_SCREEN_KIND);
        field_rect(&b,"rect",t->rect);field_string(&b,"text",t->text,360);
    }else if((i-=s->texts)<s->targets){
        const aw_screen_target_t *t=&s->target[s->ordered?s->target_order[i]:i];
        record(&b,"target");
        field_string(&b,"win",t->win,AW_SCREEN_NAME);field_string(&b,"kind",t->kind,AW_SCREEN_KIND);
        field_string(&b,"id",t->id,120);field_rect(&b,"rect",t->rect);field_string(&b,"label",t->label,240);
        field_nullable(&b,"rec",t->rec,120);field_bool(&b,"on",t->on);field_bool(&b,"hover",t->hover);
        field_bool(&b,"sel",t->sel);field_nullable(&b,"key",t->key,16);
    }else{
        record(&b,"end");
        field_unsigned(&b,"seq",s->seq);field_unsigned(&b,"frame",s->frame);field_unsigned(&b,"gen",s->gen);
        field_number(&b,"windows",s->windows);field_number(&b,"texts",s->texts);field_number(&b,"targets",s->targets);
        field_number(&b,"hidden",s->hidden);field_number(&b,"cut",s->cut);field_number(&b,"cost_us",s->cost_us);
    }
    put_char(&b,'}');
    out[b.n++]='\n';out[b.n]=0;
    return b.n;
}

/* ---- the run log's line (aw_screen_logged; aw_screen.h AW_ScreenSummary) ---- */
/* TEXT with \" and \\ when QUOTED; every byte outside printable ASCII, every '|' and, outside quotes, every ',' as
 * \u00XX (so the line never holds a '|', and a list of ids splits at its commas) */
static void put_escaped(line_t *b,const char *text,int quoted) {
    static const char hex[]="0123456789abcdef";
    for(;text && *text;text++){
        unsigned char c=(unsigned char)*text;
        if(quoted && (c=='"' || c=='\\')){put_char(b,'\\');put_char(b,(char)c);}
        else if(c<32 || c>126 || c=='|' || (!quoted && c==',')){put(b,"\\u00");put_char(b,hex[c>>4]);put_char(b,hex[c&15]);}
        else put_char(b,(char)c);
    }
}
int AW_ScreenSummary(const aw_screen_t *s,char *out,int capacity) {
    line_t b;int w,i,pass,in=-1,first,notices;const char *input="game",*title="",*want;
    if(capacity<=0)return 0;
    b.out=out;b.capacity=capacity>AW_SCREEN_SUMMARY+1?AW_SCREEN_SUMMARY+1:capacity;b.n=0;b.over=0;
    for(w=0;w<s->windows;w++)if(s->window[w].modal){in=w;break;}
    if(in<0)in=AW_ScreenFind(s,"game");
    if(in>=0){input=s->window[in].name;title=s->window[in].title;}
    put(&b,"screen seq=");put_unsigned(&b,s->seq);put(&b," why=");put(&b,s->ask?"ask":"push");
    put(&b," gen=");put_unsigned(&b,s->gen);put(&b," f=");put_unsigned(&b,s->frame);
    put(&b," top=");put_escaped(&b,s->windows?s->window[0].name:"game",0);put(&b," input=");put_escaped(&b,input,0);
    put(&b," stack=");
    for(w=0;w<s->windows;w++){
        if(w)put_char(&b,',');
        put_escaped(&b,s->window[w].name,0);put_char(&b,':');put_unsigned(&b,s->window[w].gen);
    }
    put(&b," title=\"");put_escaped(&b,title,1);put_char(&b,'"');
    /* the input window's texts in reading order, its title and the view's HUD lines left out; over play the notice's
     * lines first */
    put(&b," texts=");first=1;
    notices=is(input,"game")?AW_ScreenFind(s,"notices"):-1;
    for(pass=0;pass<2;pass++){
        want=pass?input:notices>=0?"notices":NULL;
        for(i=0;want && i<s->texts;i++){
            const aw_screen_text_t *t=&s->text[s->ordered?s->text_order[i]:i];
            if(!is(t->win,want) || is(t->kind,"title") || is(t->kind,"hud"))continue;
            if(!first)put(&b," / ");
            first=0;put_char(&b,'"');put_escaped(&b,t->text,1);put_char(&b,'"');
        }
    }
    /* the input window's targets that take a click now (on), in its order */
    put(&b," targets=");first=1;
    for(i=0;i<s->targets;i++){
        const aw_screen_target_t *t=&s->target[s->ordered?s->target_order[i]:i];
        if(!is(t->win,input) || !t->on)continue;
        if(!first)put_char(&b,',');
        first=0;put_escaped(&b,t->id,0);
    }
    if(b.over && b.n>=3)b.out[b.n-3]=b.out[b.n-2]=b.out[b.n-1]='.';
    out[b.n]=0;
    return b.n;
}
