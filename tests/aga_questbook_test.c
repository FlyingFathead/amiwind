/* SPDX-License-Identifier: GPL-2.0-or-later
 * The journal book's quest pages (engine/aga/src/aw_questbook.c, JOURNAL-BOOK-32-QUESTS-59): every quest with a kept
 * stage on the world change list is listed (no 32-quest ceiling), each name once and sorted, the finished ones only in
 * "Show all"; unnamed quests are not listed; the dated entries read first, then each kept stage without one. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_questbook.h"

static int finished_at_100(const char *id,int32_t stage,void *ctx){(void)ctx;(void)id;return stage>=100?AW_QB_FINISHED:0;}

/* JOURNAL-QUEST-ENDINGS-64: a quest with two endings, as the journal index marks them: 10 the start, 50 the success
 * ending (finished), 60 the failure ending (finished), 70 a restart entry, 80 an entry without a mark. */
static int two_endings(const char *id,int32_t stage,void *ctx){
    (void)ctx;(void)id;
    return stage==50 || stage==60?AW_QB_FINISHED:stage==70?AW_QB_RESTART:0;
}
static int book_of(const aw_qb_quest_t *q,aw_ledger_t *l,int32_t kept,const aw_qb_dated_t *d,int nd){
    aw_questbook_t b;int fin,shown[2];
    memset(&b,0,sizeof(b));AW_LedgerClear(l);
    assert(AW_LedgerValueSet(l,AW_LEDGER_QUESTS,AW_LedgerNameHash(q[0].id),kept));
    assert(AW_QuestBookBuild(&b,q,1,l,d,nd,two_endings,NULL));
    assert(b.started==1 && b.groups==1 && (b.finished==0 || b.finished==1));
    fin=b.group[0].finished;
    assert(fin==b.finished);
    /* the active list holds it only while it is active, "show all" always */
    assert(AW_QuestBookShown(&b,0,shown,2)==!fin && AW_QuestBookShown(&b,1,shown,2)==1);
    /* the text read is the entry of the index reached: the newest entry is the kept stage's */
    assert(b.entry[b.entries-1].stage==kept || nd);
    AW_QuestBookFree(&b);
    return fin;
}
static void two_endings_test(void){
    static aw_qb_quest_t q[1];aw_ledger_t l;aw_qb_dated_t d[4];int i;
    memset(&l,0,sizeof(l));
    strcpy(q[0].id,"a1_two_endings");strcpy(q[0].title,"Two Endings");
    for(i=0;i<4;i++){d[i].id="a1_two_endings";d[i].days=i;d[i].milliseconds=0;}
    /* started: active */
    d[0].stage=10;assert(book_of(q,&l,10,d,1)==0);
    /* the success ending: finished */
    d[1].stage=50;assert(book_of(q,&l,50,d,2)==1);
    /* the failure ending instead: finished too, a different entry */
    d[1].stage=60;assert(book_of(q,&l,60,d,2)==1);
    /* a later entry without a mark, or an index without an entry, keeps it finished */
    d[2].stage=80;assert(book_of(q,&l,80,d,3)==1);
    assert(book_of(q,&l,90,d,2)==1);
    /* the restart entry reopens it; a finished entry after it finishes it again */
    d[2].stage=70;assert(book_of(q,&l,70,d,3)==0);
    d[3].stage=50;assert(book_of(q,&l,70,d,4)==1);
    /* an older save: only the kept stage, no dated entries */
    assert(book_of(q,&l,60,NULL,0)==1 && book_of(q,&l,10,NULL,0)==0 && book_of(q,&l,70,NULL,0)==0);
    AW_LedgerClear(&l);
}

/* JOURNAL-ORIGINAL-VIEW-59: the dated journal. A wrap of 10 characters a line (the game's is aw_ui.c AW_UILine). */
static const char *wrap10(const char *p,int width,char *out,int capacity){
    int n=0;(void)width;
    while(*p && *p!='\n' && n<10 && n<capacity-1)out[n++]=*p++;
    out[n]=0;if(*p=='\n')p++;
    return p;
}
static int page_has(const aw_journalview_t *v,int page,const char *s){
    int i,last=page+1<v->pages?v->page[page+1]:v->lines;
    for(i=v->page[page];i<last;i++)
        if(!v->line[i].blank && (int)strlen(s)==v->line[i].len && !memcmp(v->text+v->line[i].start,s,strlen(s)))return 1;
    return 0;
}
static void dated_journal_test(void){
    aw_journalview_t v;char d[64];int i,headings=0,on;
    /* the original's form: day of month, month name, "(Day N)" counted from 1; 0 = 16 Last Seed */
    assert(AW_JournalDate(0,d,sizeof(d)) && !strcmp(d,"16 Last Seed (Day 1)"));
    assert(AW_JournalDate(16,d,sizeof(d)) && !strcmp(d,"1 Heartfire (Day 17)"));
    assert(AW_JournalDate(138,d,sizeof(d)) && !strcmp(d,"1 Morning Star (Day 139)"));   /* the year turns */
    assert(AW_JournalDate(137,d,sizeof(d)) && !strcmp(d,"31 Evening Star (Day 138)"));
    assert(!AW_JournalDate(0,d,8) && !d[0]);
    /* LORE-DATE-FORMAT-62: one layout for every window, as OpenMW 0.51 shows the original's calendar (a table of
     * game dates and what each window shows): day 2 = 18 Last Seed 3E 427 */
    {static const struct {int form;int32_t days;int hour;const char *text;} rows[]={
        {AW_DATE_JOURNAL,2,9,"18 Last Seed (Day 3)"},
        {AW_DATE_REST,2,9,"18 Last Seed (Day 3) 9 a.m."},
        {AW_DATE_REST,2,0,"18 Last Seed (Day 3) 12 a.m."},
        {AW_DATE_REST,2,12,"18 Last Seed (Day 3) 12 p.m."},
        {AW_DATE_REST,2,23,"18 Last Seed (Day 3) 11 p.m."},
        {AW_DATE_SAVE,2,15,"18 Last Seed 3 p.m."},
        {AW_DATE_LORE,2,9,"18 Last Seed, 3E 427"},
        {AW_DATE_LORE,138,9,"1 Morning Star, 3E 428"},
        {AW_DATE_NUMERIC,2,9,"18/08/427"},
        {AW_DATE_NUMERIC,138,9,"01/01/428"}};
    for(i=0;i<(int)(sizeof(rows)/sizeof(rows[0]));i++)
        assert(AW_DateText(rows[i].form,rows[i].days,rows[i].hour,0,d,sizeof(d)) && !strcmp(d,rows[i].text));}
    /* the names are the game data's once set (sMonth* and sDay GMSTs); unknown keys and empty text change nothing */
    assert(AW_DateNameSet("sMonthLastseed","Letzte Saat") && AW_DateNameSet("sDay","Tag") &&
           !AW_DateNameSet("sMonthNone","x") && !AW_DateNameSet("sDay",""));
    assert(AW_DateText(AW_DATE_JOURNAL,0,0,0,d,sizeof(d)) && !strcmp(d,"16 Letzte Saat (Tag 1)"));
    assert(!strcmp(AW_DateMonthName(8),"Letzte Saat") && !*AW_DateMonthName(13));
    AW_DateNameSet("sMonthLastseed","Last Seed");AW_DateNameSet("sDay","Day");
    memset(&v,0,sizeof(v));
    /* empty: no pages, opens at page 0 */
    assert(AW_JournalViewLayout(&v,wrap10,60,11) && !v.pages && !v.lines && AW_JournalViewNewest(&v)==0);
    /* 300 entries (no 32 limit), three a day, an undated one first */
    assert(AW_JournalViewAdd(&v,-1,"undated"));
    for(i=0;i<300;i++){char t[32];sprintf(t,"entry %03d",i);assert(AW_JournalViewAdd(&v,i/3,t));}
    assert(v.entries==301);
    assert(AW_JournalViewLayout(&v,wrap10,60,11));
    for(i=0;i<v.paras;i++)headings+=v.para_kind[i]==1;
    assert(headings==100);   /* one heading a day, not one an entry */
    assert(v.pages>20);
    /* the pages: never a blank line at the top, never a heading at the bottom, at most 11 lines */
    for(i=0;i<v.pages;i++){
        int last=i+1<v.pages?v.page[i+1]:v.lines;
        assert(!v.line[v.page[i]].blank);
        while(last>v.page[i] && v.line[last-1].blank)last--;   /* a blank skipped before the next page */
        on=last-v.page[i];
        assert(on>=1 && on<=11 && !v.line[last-1].heading);
    }
    /* oldest first: the undated entry on page 0, then day 1; the newest spread holds the last entry */
    assert(page_has(&v,0,"undated") && page_has(&v,0,"16 Last Se"));
    assert(AW_JournalViewNewest(&v)%2==0 && AW_JournalViewNewest(&v)+2>=v.pages);
    assert(page_has(&v,v.pages-1,"entry 299"));
    /* a long entry wraps over lines (and pages) */
    AW_JournalViewFree(&v);assert(!v.text && !v.pages);
    assert(AW_JournalViewAdd(&v,5,"aaaaaaaaaabbbbbbbbbbccccccccccdddddddddd"));
    /* "21 Last Seed (Day 6)" wraps to two lines, the text to four; three lines a page */
    assert(AW_JournalViewLayout(&v,wrap10,60,3) && v.lines==6 && v.pages==2);
    AW_JournalViewFree(&v);
}
/* JOURNAL-LOOK-NOT-ORIGINAL-75 (JOURNAL-HYPERLINKS-QUEST-ENTRIES-67): the journal's topic names marked in an entry's
 * text as OpenMW 0.53's journal finds them (mwdialogue/keywordsearch.cpp), and each page's links before it. Fails on
 * the engine before v0.0.75-dev13: no such marking (the dated entries carried no links). */
static const char *const link_names[]={"Balmora","Fighters Guild","Fighters","Caius Cosades","little advice","bed"};
static int marked(const char *text,char *out,short *topics){
    return AW_JournalLinksMark(text,link_names,6,out,256,topics,16);
}
static void journal_links_test(void){
    char out[256];short t[16];int n;aw_journalview_t v;
    /* found at the text's start and after a space, in any case; the longest of overlapping names wins */
    n=marked("balmora: the Fighters Guild pays.",out,t);
    assert(n==2 && !strcmp(out,"\2balmora\3: the \2Fighters Guild\3 pays.") && t[0]==0 && t[1]==1);
    /* not inside a word; no word end needed after it ("Balmora's", "beds"); after ( [ ' " too */
    n=marked("Abed. Balmora's beds (Caius Cosades) [Fighters] 'little advice'",out,t);
    assert(n==5 && !strcmp(out,"Abed. \2Balmora\3's \2bed\3s (\2Caius Cosades\3) [\2Fighters\3] '\2little advice\3'"));
    assert(t[0]==0 && t[1]==5 && t[2]==3 && t[3]==2 && t[4]==4);
    /* an explicit link: shown without its marks, a link when its name is a topic (any case), else plain */
    n=marked("Ask @caius cosades# or @Nobody# in @Balmora#'s south.",out,t);
    assert(n==2 && !strcmp(out,"Ask \2caius cosades\3 or Nobody in \2Balmora\3's south.") && t[0]==3 && t[1]==0);
    /* an '@' without its '#' is text */
    n=marked("Mail @ Balmora",out,t);assert(n==1 && !strcmp(out,"Mail @ \2Balmora\3"));
    /* no names, no links; past MAX the words stay plain; too small an OUT is refused */
    assert(AW_JournalLinksMark("Balmora",link_names,0,out,256,t,16)==0 && !strcmp(out,"Balmora"));
    assert(AW_JournalLinksMark("Balmora bed",link_names,6,out,256,t,1)==1 && !strcmp(out,"\2Balmora\3 bed"));
    assert(AW_JournalLinksMark("Balmora",link_names,6,out,9,t,16)==-1 && !out[0]);
    assert(AW_JournalLinksMark("Balmora",link_names,6,out,10,t,16)==1);
    /* the pages' links: a link split over a page's end runs on into the next page (two lines a page, ten letters) */
    memset(&v,0,sizeof(v));
    assert(AW_JournalViewAdd(&v,-1,"aa \2Balmora\3 bb cc \2Fighters Guild\3 dd"));
    assert(AW_JournalViewLayout(&v,wrap10,60,2) && v.pages>=2);
    assert(v.page_links[0].opens==0 && !v.page_links[0].inside);
    /* page 0: "aa \2Balmor", "a\3 bb cc \2"; page 1 starts inside the second link, one opened before it */
    assert(v.page_links[1].opens==2 && v.page_links[1].inside==1);
    AW_JournalViewFree(&v);assert(!v.page_links);
}
/* READING-PAPER-BACKGROUNDS-75 v5 margins: the dated pages by baseline (AW_JournalViewLayoutSpaced), the maintainer's
 * mockup's rows as aw_worldui.c dated_spacing gives them: a heading at 21, the text from 40, 14 apart (a wrapped
 * heading's lines too), 9 after a blank line (between paragraphs), a page starting with text at 26, nothing past 166.
 * Each line is placed by the line
 * before it (AW_JournalViewLineY), and a page ends where the next line would pass the last row, never on a heading
 * (a heading run moves to the next page whole when it fits a page); the old line count (AW_JournalViewLayout, rows 0
 * to N-1) is the same layout at a row a line and gives the same pages. Fails on the engine before v0.0.75-dev13 (no
 * AW_JournalViewLayoutSpaced: does not build). */
static void journal_spacing_test(void){
    static const aw_jv_spacing_t mockup={21,26,166,14,19,9};
    aw_journalview_t v,w;aw_jv_line_t text={0},heading={0},blank={0};int i,p,y,k;
    heading.heading=1;blank.blank=1;
    /* the rows by kind */
    assert(AW_JournalViewLineY(&mockup,NULL,0,&heading)==21 && AW_JournalViewLineY(&mockup,NULL,0,&text)==26);
    assert(AW_JournalViewLineY(&mockup,&heading,21,&text)==40 && AW_JournalViewLineY(&mockup,&text,40,&text)==54);
    assert(AW_JournalViewLineY(&mockup,&text,54,&blank)==68 && AW_JournalViewLineY(&mockup,&blank,68,&heading)==77);
    assert(AW_JournalViewLineY(&mockup,&heading,77,&heading)==91);   /* a wrapped heading's next line: 14 */
    /* refused: no view, no wrap, no spacing, a step under 1, a first row past the last */
    memset(&v,0,sizeof(v));
    assert(!AW_JournalViewLayoutSpaced(NULL,wrap10,60,&mockup) && !AW_JournalViewLayoutSpaced(&v,NULL,60,&mockup));
    assert(!AW_JournalViewLayoutSpaced(&v,wrap10,60,NULL));
    {aw_jv_spacing_t bad=mockup;bad.text=0;assert(!AW_JournalViewLayoutSpaced(&v,wrap10,60,&bad));}
    {aw_jv_spacing_t bad=mockup;bad.first_text=167;assert(!AW_JournalViewLayoutSpaced(&v,wrap10,60,&bad));}
    {aw_jv_spacing_t bad=mockup;bad.first_heading=160;assert(!AW_JournalViewLayoutSpaced(&v,wrap10,60,&bad));}
    /* 40 days of one or two entries: every line of every page at or above 166, a page's first line its kind's first row,
     * no page ending on a heading, no blank line opening a page */
    for(i=0;i<60;i++){char t[48];sprintf(t,"entry %02d of a fairly long day text",i);assert(AW_JournalViewAdd(&v,i*2/3,t));}
    assert(AW_JournalViewLayoutSpaced(&v,wrap10,60,&mockup) && v.pages>5);
    for(p=0;p<v.pages;p++){
        int last=p+1<v.pages?v.page[p+1]:v.lines,lines=0;
        assert(!v.line[v.page[p]].blank);
        for(i=v.page[p],y=0;i<last;i++){
            y=AW_JournalViewLineY(&mockup,i>v.page[p]?&v.line[i-1]:NULL,y,&v.line[i]);
            if(i==v.page[p])assert(y==(v.line[i].heading?21:26));
            if(!v.line[i].blank){assert(y<=166);lines++;}
        }
        while(last>v.page[p] && v.line[last-1].blank)last--;
        assert(lines>=1 && !v.line[last-1].heading);
        /* full: the next page's first line would not have fitted (its row after this page's last line past 166) */
        if(p+1<v.pages){
            for(i=v.page[p],y=0;i<v.page[p+1];i++)y=AW_JournalViewLineY(&mockup,i>v.page[p]?&v.line[i-1]:NULL,y,&v.line[i]);
            k=v.page[p+1];
            assert(AW_JournalViewLineY(&mockup,&v.line[k-1],y,&v.line[k])>166 || v.line[k].heading);
        }
    }
    /* the old line count is the spaced layout at one row a line: the same pages */
    memset(&w,0,sizeof(w));
    for(i=0;i<60;i++){char t[48];sprintf(t,"entry %02d of a fairly long day text",i);assert(AW_JournalViewAdd(&w,i*2/3,t));}
    {
        static const aw_jv_spacing_t rows={0,0,10,1,1,1};
        assert(AW_JournalViewLayoutSpaced(&w,wrap10,60,&rows));
        assert(AW_JournalViewLayout(&v,wrap10,60,11) && v.pages==w.pages);
        for(p=0;p<v.pages;p++)assert(v.page[p]==w.page[p]);
    }
    AW_JournalViewFree(&v);AW_JournalViewFree(&w);
}
int main(void){
    static aw_qb_quest_t q[80];
    aw_questbook_t b;aw_ledger_t l;aw_qb_dated_t dated[2];int shown[80],n,i;
    memset(&b,0,sizeof(b));memset(&l,0,sizeof(l));
    for(i=0;i<80;i++){
        snprintf(q[i].id,sizeof(q[i].id),"q%02d_quest",i);
        snprintf(q[i].title,sizeof(q[i].title),"Title %02d",79-i);   /* names sort the other way round */
    }
    q[5].title[0]=0;                                       /* no name: not listed */
    strcpy(q[7].title,"title 08");                         /* q06 and q07 share one name, in any case (and q71's */
    strcpy(q[6].title,"TITLE 08");                         /* "Title 08" is not started: only 70 are) */
    /* 70 quests started: far past the old 32 slots */
    for(i=0;i<70;i++)assert(AW_LedgerValueSet(&l,AW_LEDGER_QUESTS,AW_LedgerNameHash(q[i].id),i==3?100:10));
    assert(AW_QuestBookStage(&l,"Q01_Quest")==10 && AW_QuestBookStage(&l,"q75_quest")==0);
    /* two dated entries: q01 at its kept stage, and an older save's q72 (not on the list) at stage 5 */
    dated[0].id="q01_quest";dated[0].stage=10;dated[0].days=3;dated[0].milliseconds=7;
    dated[1].id="Q72_QUEST";dated[1].stage=5;dated[1].days=4;dated[1].milliseconds=0;
    assert(AW_QuestBookBuild(&b,q,80,&l,dated,2,finished_at_100,NULL));
    assert(b.started==71);
    /* 71 started, q05 unnamed, q06 and q07 one name: 69 names */
    assert(b.groups==69);
    for(i=1;i<b.groups;i++){
        const char *a=q[b.group[i-1].quest].title,*c=q[b.group[i].quest].title;
        int k=0;while(a[k] && (a[k]|32)==(c[k]|32))k++;
        assert((a[k]|32)<(c[k]|32));                       /* sorted by name, case-blind */
    }
    /* the finished one (q03 at 100) only in "show all" */
    n=AW_QuestBookShown(&b,0,shown,80);assert(n==68);
    for(i=0;i<n;i++)assert(b.group[shown[i]].quest!=3);
    assert(AW_QuestBookShown(&b,1,shown,80)==69);
    /* entries: the two dated first, in order, then 69 kept stages without a dated entry (q01's is dated) */
    assert(b.entries==2+69);
    assert(b.entry[0].dated==0 && b.entry[0].quest==1 && b.entry[0].days==3);
    assert(b.entry[1].dated==1 && b.entry[1].quest==72 && b.entry[1].stage==5);
    for(i=2;i<b.entries;i++)assert(b.entry[i].dated==AW_QB_UNDATED && b.entry[i].quest!=1 && b.entry[i].stage>0);
    /* every named entry knows its name's row; q05's has none */
    for(i=0;i<b.entries;i++){
        if(b.entry[i].quest==5)assert(b.entry[i].group<0);
        else assert(b.entry[i].group>=0 && b.group[b.entry[i].group].quest>=0);
    }
    {int g6=-1,g7=-1;for(i=0;i<b.entries;i++){if(b.entry[i].quest==6)g6=b.entry[i].group;if(b.entry[i].quest==7)g7=b.entry[i].group;}
     assert(g6>=0 && g6==g7);}
    /* nothing kept, nothing dated: an empty book; no list at all is the same */
    assert(AW_QuestBookBuild(&b,q,80,NULL,NULL,0,NULL,NULL) && !b.groups && !b.entries && !b.started);
    /* bad arguments */
    assert(!AW_QuestBookBuild(&b,NULL,3,&l,NULL,0,NULL,NULL));
    AW_QuestBookFree(&b);AW_LedgerClear(&l);
    dated_journal_test();
    two_endings_test();
    journal_links_test();
    journal_spacing_test();
    puts("aga_questbook_test ok");
    return 0;
}
