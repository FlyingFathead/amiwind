/* SPDX-License-Identifier: GPL-2.0-or-later
 * DBG-SCREEN-REPORT-73: the screen report's rules (engine/aga/src/aw_screen_rules.c; docs/DEBUG_SCREEN_REPORT.md, schema
 * "aw-screen 1"): the logical ids and their repeats, which window a drawn text belongs to (the top-most frame holding it,
 * a text a later frame covers is hidden, the notice's lines, the title in its title row, the crosshair's name), the
 * order of the lines, the generations (moved by what a window reports, never by the pointer, hover or selection; the
 * view's HUD texts never move it), the line format (escapes, nulls, the end line's counts, the longest line) and the
 * limits (what does not fit is counted in cut), and the run log's one line of a report (AW_ScreenSummary: an arrest
 * box, a guard's greeting, a box with buttons, the level-up window, a notice over play, the cut). With an argument the
 * sample report's lines and the run log's lines are written to that file for the reference reader
 * (tools/screen_report.py, tests/test_screen_report.py). Runs in milliseconds. */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_layout.h"
#include "aw_screen.h"
/* every check runs, the calls inside it included, whatever NDEBUG says */
#undef assert
#define assert(x) do{if(!(x)){printf("%s:%d: check failed: %s\n",__FILE__,__LINE__,#x);exit(1);}}while(0)

static aw_screen_t report;          /* about 100 KB: not on the stack */
static aw_screen_seen_t seen;
static char line[AW_SCREEN_LINE];
static const int dialogue_box[4]={8,6,304,188},box_frame[4]={10,72,300,56};

static void drawn(aw_screen_drawn_t *d,int kind,int x,int y,int w,int h,const char *text){
    d->kind=kind;d->x=x;d->y=y;d->w=w;d->h=h;
    strncpy(d->text,text?text:"",sizeof(d->text)-1);d->text[sizeof(d->text)-1]=0;
}
static const aw_screen_text_t *text_of(const aw_screen_t *s,const char *win,const char *text){
    int i;
    for(i=0;i<s->texts;i++)if(!strcmp(s->text[i].win,win) && !strcmp(s->text[i].text,text))return &s->text[i];
    return NULL;
}
static const aw_screen_target_t *target_of(const aw_screen_t *s,const char *win,const char *id){
    int i;
    for(i=0;i<s->targets;i++)if(!strcmp(s->target[i].win,win) && !strcmp(s->target[i].id,id))return &s->target[i];
    return NULL;
}
static const char *line_of(const aw_screen_t *s,int i){
    int n=AW_ScreenLine(s,i,line,sizeof(line));
    assert(n==(int)strlen(line) && n<AW_SCREEN_LINE);
    assert(!strncmp(line,AW_SCREEN_PREFIX "{\"r\":\"",strlen(AW_SCREEN_PREFIX)+6));
    assert(n>=2 && line[n-2]=='}' && line[n-1]=='\n');
    return line;
}

/* Fargoth's conversation over play: the window's own texts and targets through the sink, then what the frame drew: a HUD
 * line, a line the window's box covers, the box, the title, a row with the title's words, a notice's line over the window,
 * the crosshair's name under it, and the title again (the frame drawn twice). LABEL: the ring row's label; HOVER: the
 * pointer on it; HUD: the HUD line's words; BOX: a message box with buttons over it all. */
static void sample(aw_screen_t *s,const char *label,int hover,const char *hud,int box,int notice){
    static const int ring[4]={202,100,104,8},goodbye[4]={202,180,104,8},said[4]={14,29,168,6},yes[4]={83,96,48,22};
    aw_screen_sink_t k;aw_screen_drawn_t d[12];int n=0,w;
    AW_ScreenReset(s);AW_ScreenSink(&k,s);
    if(box){
        w=k.window(k.report,"messagebox",NULL,1,box_frame);assert(w==0);
        k.pointer(k.report,"messagebox",100,100,0);
        k.target(k.report,"messagebox","button","button","1",yes,"Yes",NULL,1,0,1,"1");
    }
    w=k.window(k.report,"dialogue","Fargoth",1,dialogue_box);assert(w>=0);
    k.pointer(k.report,"dialogue",254,hover?104:150,0);
    k.text(k.report,"dialogue","line",said,"Hello, \"outlander\" \\ caf\xe9");
    k.target(k.report,"dialogue","topic","topic","Ring",ring,label,"ring",1,hover,0,NULL);
    k.target(k.report,"dialogue","button","button","goodbye",goodbye,"Goodbye",NULL,1,0,0,"Esc");
    if(notice)k.window(k.report,"notices",NULL,0,NULL);
    k.window(k.report,"game",NULL,0,NULL);
    drawn(&d[n++],AW_LAYOUT_TEXT,2,2,40,5,hud);
    drawn(&d[n++],AW_LAYOUT_TEXT,100,100,40,5,"behind the window");
    drawn(&d[n++],AW_LAYOUT_BOX,8,6,304,188,NULL);
    drawn(&d[n++],AW_LAYOUT_TEXT,136,10,48,9,"Fargoth");
    drawn(&d[n++],AW_LAYOUT_TEXT,140,60,48,5,"Fargoth");
    drawn(&d[n++],AW_LAYOUT_TEXT,90,150,48,9,"found a ring");
    drawn(&d[n++],AW_LAYOUT_TEXT,146,196,28,5,"Fargoth");
    drawn(&d[n++],AW_LAYOUT_TEXT,136,10,48,9,"Fargoth");
    if(box){
        drawn(&d[n++],AW_LAYOUT_BOX,10,72,300,56,NULL);
        drawn(&d[n++],AW_LAYOUT_TEXT,92,80,136,9,"Rest here?");
    }
    AW_ScreenAttribute(s,d,n,notice?"Sellus: You found a ring":NULL,"Fargoth");
    AW_ScreenOrder(s);
}

static void ids(void){
    char id[AW_SCREEN_ID];int i;static const int r[4]={1,2,3,4};
    AW_ScreenId(id,sizeof(id),"topic","  Latest   Rumors ");assert(!strcmp(id,"topic:latest rumors"));
    AW_ScreenId(id,sizeof(id),"button",NULL);assert(!strcmp(id,"button"));
    AW_ScreenId(id,sizeof(id),"item","Chargen Dagger");assert(!strcmp(id,"item:chargen dagger"));
    AW_ScreenId(id,8,"menu","drop one");assert(!strcmp(id,"menu:dr"));   /* cut to the room, never past it */
    AW_ScreenReset(&report);
    assert(AW_ScreenWindow(&report,"inventory","Inventory",1,NULL)==0);
    assert(AW_ScreenWindow(&report,"inventory",NULL,1,NULL)<0);   /* a name once */
    assert(AW_ScreenWindow(&report,"",NULL,1,NULL)<0);
    AW_ScreenWindow(&report,"container",NULL,0,NULL);
    for(i=0;i<12;i++)AW_ScreenTarget(&report,"inventory","row","item","Chargen Dagger",r,"Iron Dagger","chargen dagger",1,0,0,NULL);
    AW_ScreenTarget(&report,"container","row","item","Chargen Dagger",r,"Iron Dagger","chargen dagger",1,0,0,NULL);
    assert(!strcmp(report.target[0].id,"item:chargen dagger"));
    assert(!strcmp(report.target[1].id,"item:chargen dagger#2"));
    assert(!strcmp(report.target[2].id,"item:chargen dagger#3"));
    assert(!strcmp(report.target[11].id,"item:chargen dagger#12"));
    assert(!strcmp(report.target[12].id,"item:chargen dagger"));   /* another window: its own count */
    assert(AW_ScreenFind(&report,"container")==1 && AW_ScreenFind(&report,"map")==-1);
    AW_ScreenPointer(&report,"inventory",5,6,1);AW_ScreenPointer(&report,"container",7,8,0);
    assert(report.pointer && !strcmp(report.pointer_win,"inventory") && report.px==5 && report.down);   /* the first one counts */
    assert(AW_ScreenText(&report,"inventory","text",r,"  \t ")<0 && !report.texts);              /* a blank line is no text */
    printf("ids, repeats, windows and the pointer: as the schema says\n");
}

static void attribution(void){
    const aw_screen_text_t *t;int i;
    sample(&report,"ring",1,"Seyda Neen",0,1);
    assert(report.hidden==1 && !text_of(&report,"dialogue","behind the window"));
    t=text_of(&report,"dialogue","Fargoth");assert(t && !strcmp(t->kind,"title") && t->rect[1]==10);
    for(i=0;i<report.texts;i++)   /* the row with the title's words, below the title row: a text; the repeat: dropped */
        if(!strcmp(report.text[i].text,"Fargoth") && !strcmp(report.text[i].win,"dialogue") && report.text[i].rect[1]==60)
            assert(!strcmp(report.text[i].kind,"text"));
    t=text_of(&report,"notices","found a ring");assert(t && !strcmp(t->kind,"notice"));   /* over the window: the notice's */
    t=text_of(&report,"game","Seyda Neen");assert(t && !strcmp(t->kind,"hud"));
    t=text_of(&report,"game","Fargoth");assert(t && !strcmp(t->kind,"name") && t->rect[1]==196);
    assert(report.texts==6);    /* the line, the title, the row, the notice, the HUD line, the name */
    /* the order: by window (top first), then top to bottom, then left to right */
    {static const char *const want[6][2]={{"dialogue","Fargoth"},{"dialogue","Hello, \"outlander\" \\ caf\xe9"},
                                          {"dialogue","Fargoth"},{"notices","found a ring"},{"game","Seyda Neen"},
                                          {"game","Fargoth"}};
     assert(report.ordered);
     for(i=0;i<6;i++){
         const aw_screen_text_t *o=&report.text[report.text_order[i]];
         assert(!strcmp(o->win,want[i][0]) && !strcmp(o->text,want[i][1]));
     }}
    /* a message box over the conversation: its text is the box's; what the box covers is hidden */
    sample(&report,"ring",1,"Seyda Neen",1,0);
    assert(text_of(&report,"messagebox","Rest here?") && !text_of(&report,"notices","found a ring"));
    assert(text_of(&report,"dialogue","found a ring"));   /* no notice showing: an ordinary line of the window it is in */
    assert(report.hidden==1);
    printf("attribution: hidden %d, %d texts in their windows, the notice, the title row, the name\n",report.hidden,report.texts);
}

/* a text and its shadow one pixel aside (in-game, the inventory's "11/300" and "Armor: 1"): one text, the first drawn;
 * the same words a line below, or a pixel aside in another width: texts of their own */
static void shadows(void){
    static const int inv[4]={2,2,316,196};aw_screen_drawn_t d[5];int n=0;
    AW_ScreenReset(&report);
    AW_ScreenWindow(&report,"inventory","Hand-to-hand",1,inv);AW_ScreenWindow(&report,"game",NULL,0,NULL);
    drawn(&d[n++],AW_LAYOUT_TEXT,53,23,23,5,"11/300");
    drawn(&d[n++],AW_LAYOUT_TEXT,54,24,23,5,"11/300");
    drawn(&d[n++],AW_LAYOUT_TEXT,52,22,23,5,"11/300");
    drawn(&d[n++],AW_LAYOUT_TEXT,53,40,23,5,"11/300");
    drawn(&d[n++],AW_LAYOUT_TEXT,54,24,27,5,"11/300");
    AW_ScreenAttribute(&report,d,n,NULL,NULL);
    assert(report.texts==3 && report.text[0].rect[0]==53 && report.text[0].rect[1]==23);
    assert(report.text[1].rect[1]==40 && report.text[2].rect[2]==27);
    assert(!strcmp(report.text[0].win,"inventory") && !strcmp(report.text[0].kind,"text"));
    printf("shadows: a text and its shadow one pixel aside are one text\n");
}

static void generations(void){
    memset(&seen,0,sizeof(seen));
    sample(&report,"ring",1,"Seyda Neen",0,1);
    assert(AW_ScreenGenerations(&report,&seen)==1 && report.gen==1 && report.window[0].gen==1);
    sample(&report,"ring",0,"Seyda Neen",0,1);            /* the pointer and hover moved: nothing else */
    assert(AW_ScreenGenerations(&report,&seen)==0 && report.gen==1);
    sample(&report,"ring",0,"Balmora",0,1);               /* the view's HUD line: never */
    assert(AW_ScreenGenerations(&report,&seen)==0 && report.gen==1);
    sample(&report,"ring (asked)",0,"Balmora",0,1);       /* a target's label: the window's and the screen's */
    assert(AW_ScreenGenerations(&report,&seen)==1 && report.gen==2);
    assert(!strcmp(report.window[0].name,"dialogue") && report.window[0].gen==2);
    assert(!strcmp(report.window[2].name,"game") && report.window[2].gen==1);
    sample(&report,"ring (asked)",0,"Balmora",1,1);       /* a box opens */
    assert(AW_ScreenGenerations(&report,&seen)==1 && report.gen==3 && !strcmp(report.window[0].name,"messagebox"));
    assert(report.window[0].gen==1);
    sample(&report,"ring (asked)",0,"Balmora",0,0);       /* the box and the notice go */
    assert(AW_ScreenGenerations(&report,&seen)==1 && report.gen==4);
    printf("generations: moved by what the windows report, never by the pointer or the HUD (screen %lu)\n",report.gen);
}

static void lines(FILE *out){
    int i,n;const aw_screen_target_t *ring;
    memset(&seen,0,sizeof(seen));
    sample(&report,"ring",1,"Seyda Neen",0,1);
    AW_ScreenGenerations(&report,&seen);
    report.seq=1;report.frame=100;report.ms=2000;report.ask=1;report.width=320;report.height=200;report.cost_us=42;
    n=AW_ScreenLines(&report);
    assert(n==2+report.windows+report.texts+report.targets);
    assert(strstr(line_of(&report,0),"\"r\":\"screen\",\"seq\":1,\"frame\":100,\"gen\":1,\"why\":\"ask\",\"ms\":2000,"
                                      "\"size\":[320,200],\"top\":\"dialogue\",\"input\":\"dialogue\","
                                      "\"pointer\":{\"win\":\"dialogue\",\"x\":254,\"y\":104,\"down\":false}}\n"));
    assert(strstr(line_of(&report,1),"\"r\":\"window\",\"z\":0,\"name\":\"dialogue\",\"gen\":1,\"modal\":true,"
                                      "\"rect\":[8,6,304,188],\"title\":\"Fargoth\"}"));
    assert(strstr(line_of(&report,2),"\"name\":\"notices\",\"gen\":1,\"modal\":false,\"rect\":null,\"title\":null}"));
    /* the texts in their order; the escapes: " and \ escaped, a byte past ASCII as \u00XX */
    assert(strstr(line_of(&report,1+report.windows+1),
                  "\"win\":\"dialogue\",\"kind\":\"line\",\"rect\":[14,29,168,6],"
                  "\"text\":\"Hello, \\\"outlander\\\" \\\\ caf\\u00e9\"}"));
    ring=target_of(&report,"dialogue","topic:ring");assert(ring && ring->hover);
    assert(strstr(line_of(&report,1+report.windows+report.texts),
                  "\"r\":\"target\",\"win\":\"dialogue\",\"kind\":\"topic\",\"id\":\"topic:ring\",\"rect\":[202,100,104,8],"
                  "\"label\":\"ring\",\"rec\":\"ring\",\"on\":true,\"hover\":true,\"sel\":false,\"key\":null}"));
    assert(strstr(line_of(&report,1+report.windows+report.texts+1),"\"rec\":null,\"on\":true,\"hover\":false,\"sel\":false,\"key\":\"Esc\"}"));
    assert(strstr(line_of(&report,n-1),"\"r\":\"end\",\"seq\":1,\"frame\":100,\"gen\":1,\"windows\":3,\"texts\":6,"
                                       "\"targets\":2,\"hidden\":1,\"cut\":0,\"cost_us\":42}"));
    if(out)for(i=0;i<n;i++)fputs(line_of(&report,i),out);
    /* no pointer on the screen: null; nothing modal: the game takes the input */
    AW_ScreenReset(&report);AW_ScreenWindow(&report,"game",NULL,0,NULL);
    assert(strstr(line_of(&report,0),"\"top\":\"game\",\"input\":\"game\",\"pointer\":null}"));
    printf("lines: %d, the prefix, escapes, nulls and the end line's counts as the schema says\n",n);
}

static void limits(void){
    static char big[AW_SCREEN_TEXT+40];int i;static const int r[4]={-1,-2,-30000,40000};
    AW_ScreenReset(&report);
    AW_ScreenWindow(&report,"\"quoted\" window name \xff\xff",NULL,1,r);
    memset(big,'"',sizeof(big)-1);big[sizeof(big)-1]=0;
    AW_ScreenTarget(&report,big,big,big,big,r,big,big,1,1,1,big);
    memset(big,0xff,sizeof(big)-1);
    AW_ScreenText(&report,big,big,r,big);
    AW_ScreenTarget(&report,big,big,big,big,r,big,big,1,1,1,big);
    for(i=0;i<AW_ScreenLines(&report);i++)line_of(&report,i);   /* every line in its buffer, whole */
    for(i=0;i<AW_SCREEN_TEXTS+5;i++)AW_ScreenText(&report,"game","hud",r,"a line");
    for(i=0;i<AW_SCREEN_TARGETS+3;i++)AW_ScreenTarget(&report,"game","row","item","x",r,"x",NULL,1,0,0,NULL);
    for(i=0;i<AW_SCREEN_WINDOWS+2;i++){char name[8];sprintf(name,"w%d",i);AW_ScreenWindow(&report,name,NULL,0,NULL);}
    assert(report.texts==AW_SCREEN_TEXTS && report.targets==AW_SCREEN_TARGETS && report.windows==AW_SCREEN_WINDOWS);
    assert(report.cut==6+5+3);   /* 1 text was in, 2 targets were in, 1 window was in */
    AW_ScreenOrder(&report);
    for(i=0;i<AW_ScreenLines(&report);i++)line_of(&report,i);
    printf("limits: every line under %d bytes, %d entries past the tables counted in cut\n",AW_SCREEN_LINE,report.cut);
}

/* ---- the run log's line (AW_ScreenSummary): the screens a playthrough's interruption handlers read ---- */
static char summary[AW_SCREEN_SUMMARY+40];
static const char *summarised(unsigned long seq,int ask,FILE *out){
    int n;
    AW_ScreenOrder(&report);memset(&seen,0,sizeof(seen));AW_ScreenGenerations(&report,&seen);
    report.seq=seq;report.frame=500+seq;report.ask=ask;
    n=AW_ScreenSummary(&report,summary,sizeof(summary));
    assert(n==(int)strlen(summary) && n<=AW_SCREEN_SUMMARY && !strchr(summary,'|') && !strchr(summary,'\n'));
    if(out){fputs(summary,out);fputc('\n',out);}
    return summary;
}
static void rect(int r[4],int x,int y,int w,int h){r[0]=x;r[1]=y;r[2]=w;r[3]=h;}
static void summaries(FILE *out){
    static const int full[4]={0,0,320,200};int r[4],i;const char *got;
    /* an arrest box: the prison's release line over play, its one button */
    AW_ScreenReset(&report);
    AW_ScreenWindow(&report,"messagebox",NULL,1,box_frame);AW_ScreenWindow(&report,"game",NULL,0,NULL);
    rect(r,20,80,280,9);AW_ScreenText(&report,"messagebox","text",r,"You have been in jail for 3 days.");
    rect(r,150,100,20,9);AW_ScreenText(&report,"messagebox","text",r,"OK");
    rect(r,2,2,40,5);AW_ScreenText(&report,"game","hud",r,"Seyda Neen");
    rect(r,140,96,40,22);AW_ScreenTarget(&report,"messagebox","button","button","1",r,"OK",NULL,1,0,1,"1");
    got=summarised(7,0,out);
    assert(!strcmp(got,"screen seq=7 why=push gen=1 f=507 top=messagebox input=messagebox stack=messagebox:1,game:1 "
                       "title=\"\" texts=\"You have been in jail for 3 days.\" / \"OK\" targets=button:1"));
    /* a ForceGreeting conversation: the guard's name is the title; while his Choice waits only its lines take a click */
    AW_ScreenReset(&report);
    AW_ScreenWindow(&report,"dialogue","Imperial Guard",1,dialogue_box);AW_ScreenWindow(&report,"game",NULL,0,NULL);
    rect(r,130,10,60,9);AW_ScreenText(&report,"dialogue","title",r,"Imperial Guard");
    rect(r,14,29,180,6);AW_ScreenText(&report,"dialogue","line",r,"Stop right there, criminal scum!");
    rect(r,14,45,96,6);AW_ScreenText(&report,"dialogue","choice",r,"Pay the fine of 40 gold");
    rect(r,14,53,40,6);AW_ScreenText(&report,"dialogue","choice",r,"Go to jail");
    rect(r,14,61,52,6);AW_ScreenText(&report,"dialogue","choice",r,"Resist arrest");
    rect(r,202,53,104,8);AW_ScreenTarget(&report,"dialogue","topic","topic","Background",r,"Background","background",0,0,0,NULL);
    rect(r,202,179,104,8);AW_ScreenTarget(&report,"dialogue","button","button","goodbye",r,"Goodbye",NULL,0,0,0,"Esc");
    for(i=0;i<3;i++){char n[2];n[0]=(char)('1'+i);n[1]=0;rect(r,14,44+i*8,96,8);
        AW_ScreenTarget(&report,"dialogue","choice","choice",n,r,"",NULL,1,0,i==0,NULL);}
    got=summarised(8,0,out);
    assert(!strcmp(got,"screen seq=8 why=push gen=1 f=508 top=dialogue input=dialogue stack=dialogue:1,game:1 "
                       "title=\"Imperial Guard\" texts=\"Stop right there, criminal scum!\" / \"Pay the fine of 40 gold\" / "
                       "\"Go to jail\" / \"Resist arrest\" targets=choice:1,choice:2,choice:3"));
    /* a message box with buttons over the conversation, asked for; a quote and a '|' in its text */
    AW_ScreenReset(&report);
    AW_ScreenWindow(&report,"messagebox",NULL,1,box_frame);
    AW_ScreenWindow(&report,"dialogue","Fargoth",1,dialogue_box);AW_ScreenWindow(&report,"game",NULL,0,NULL);
    rect(r,40,80,200,9);AW_ScreenText(&report,"messagebox","text",r,"Rest \"here\" | now?");
    for(i=0;i<3;i++){static const char *const label[3]={"Yes","No","Later"};char n[2];n[0]=(char)('1'+i);n[1]=0;
        rect(r,83+i*56,99,30,9);AW_ScreenText(&report,"messagebox","text",r,label[i]);
        rect(r,83+i*56,96,48,22);AW_ScreenTarget(&report,"messagebox","button","button",n,r,label[i],NULL,1,i==1,i==1,n);}
    rect(r,202,77,104,8);AW_ScreenTarget(&report,"dialogue","topic","topic","ring",r,"ring","ring",1,0,0,NULL);
    got=summarised(9,1,out);
    assert(!strcmp(got,"screen seq=9 why=ask gen=1 f=509 top=messagebox input=messagebox "
                       "stack=messagebox:1,dialogue:1,game:1 title=\"\" texts=\"Rest \\\"here\\\" \\u007c now?\" / \"Yes\" / "
                       "\"No\" / \"Later\" targets=button:1,button:2,button:3"));
    /* the level-up window (its targets not given yet: none) */
    AW_ScreenReset(&report);
    AW_ScreenWindow(&report,"levelup",NULL,1,full);AW_ScreenWindow(&report,"game",NULL,0,NULL);
    rect(r,100,40,120,9);AW_ScreenText(&report,"levelup","text",r,"You have reached Level 2.");
    rect(r,80,60,160,9);AW_ScreenText(&report,"levelup","text",r,"Choose three attributes to raise.");
    got=summarised(10,0,out);
    assert(!strcmp(got,"screen seq=10 why=push gen=1 f=510 top=levelup input=levelup stack=levelup:1,game:1 title=\"\" "
                       "texts=\"You have reached Level 2.\" / \"Choose three attributes to raise.\" targets="));
    /* over play: the notice's lines first, the crosshair's name, no HUD line; a ',' in an id written , */
    AW_ScreenReset(&report);
    AW_ScreenWindow(&report,"notices",NULL,0,NULL);AW_ScreenWindow(&report,"game",NULL,0,NULL);
    rect(r,2,2,40,5);AW_ScreenText(&report,"game","hud",r,"Seyda Neen");
    rect(r,146,196,28,5);AW_ScreenText(&report,"game","name",r,"Fargoth");
    rect(r,90,150,140,9);AW_ScreenText(&report,"notices","notice",r,"You found a ring");
    rect(r,0,0,8,8);AW_ScreenTarget(&report,"game","row","item","Gold, 5",r,"Gold",NULL,1,0,0,NULL);
    got=summarised(11,0,out);
    assert(!strcmp(got,"screen seq=11 why=push gen=1 f=511 top=notices input=game stack=notices:1,game:1 title=\"\" "
                       "texts=\"You found a ring\" / \"Fargoth\" targets=item:gold\\u002c 5"));
    /* a long screen: cut at AW_SCREEN_SUMMARY with "...", or at a smaller buffer */
    AW_ScreenReset(&report);
    AW_ScreenWindow(&report,"journal",NULL,1,full);AW_ScreenWindow(&report,"game",NULL,0,NULL);
    for(i=0;i<60;i++){rect(r,10,i*3,300,3);AW_ScreenText(&report,"journal","text",r,"a line of the journal's page, long");}
    got=summarised(12,0,NULL);
    assert((int)strlen(got)==AW_SCREEN_SUMMARY && !strcmp(got+AW_SCREEN_SUMMARY-3,"..."));
    assert(AW_ScreenSummary(&report,summary,40)==39 && !strcmp(summary+36,"..."));
    printf("summaries: the arrest box, the ForceGreeting conversation, a box with buttons, the level-up window, a notice "
           "over play, the cut at %d bytes; never a '|'\n",AW_SCREEN_SUMMARY);
}

int main(int argc,char **argv){
    FILE *out=NULL;
    if(argc>1){out=fopen(argv[1],"w");assert(out!=NULL);}
    ids();attribution();shadows();generations();lines(out);limits();summaries(out);
    if(out)fclose(out);
    printf("screen report rules: ok\n");
    return 0;
}
