/* SPDX-License-Identifier: GPL-2.0-or-later
 * READING-FONT-STYLE-2-AA-75: the journal's own link parser and click boxes (aw_worldui.c linked_line), included
 * whole so its static parts can be called, with whatever reading font tests/aga_reading_font_test.c has selected (the
 * outside review's topic test, ported). A link's box is as wide as its words (AW_UIWidth), on one line and split over
 * two. Returns the box width of "Red Mountain".
 * JOURNAL-LOOK-NOT-ORIGINAL-75: the journal as journal_draw draws it on a fixture book, in either reading font (the
 * pixel checks get the reading font's table maker, aw_ui.c reading_ramp, from the test that includes aw_ui.c). */
#include "aw_worldui.c"
#include <assert.h>
int reading_link_spans(int ink,int link);
int reading_link_spans(int ink,int link){
    static book_t fixture;
    int opens=0,inside=0,span,width;
    (void)link;   /* JOURNAL-LOOK-NOT-ORIGINAL-75: the link colours are the journal's own (link_colour) */
    book=&fixture;memset(book,0,sizeof(*book));book->link_hover=book->link_pressed=-1;
    book->topics=book->links=1;book->topic_id[0]=book->link_topic[0]=17;book->link_row[0]=0;
    linked_line(170,152,"\2Red Mountain\3",&opens,&inside,ink,book->link_row,book->links);
    assert(opens==1 && !inside && book->hits==1);
    assert(book->hit[0].link==0 && book->hit[0].x==170 && book->hit[0].y==152);
    span=book->hit[0].w;
    assert(span==AW_UIWidth("Red Mountain"));
    opens=inside=book->hits=0;
    linked_line(-120,240,"To \2Red",&opens,&inside,ink,book->link_row,book->links);
    assert(inside && book->hits==1 && book->hit[0].x==-120+AW_UIWidth("To "));
    width=book->hit[0].w;
    linked_line(10,254,"Mountain\3.",&opens,&inside,ink,book->link_row,book->links);
    assert(!inside && book->hits==2 && width==AW_UIWidth("Red") && book->hit[1].w==AW_UIWidth("Mountain"));
    book=NULL;return span;
}

/* ---- JOURNAL-LOOK-NOT-ORIGINAL-75 ---- */
typedef const byte *(*journal_ramp_fn)(int paper,int ink);
static book_t journal_book;
static int journal_pixel(int x,int y){return vid.buffer[y*vid.rowbytes+x];}
/* the dated journal of N entries (TEXTS, DAYS) laid out as the book lays it out, open at its first spread */
static void journal_fixture(const char *const *texts,const int *days,int n){
    int i;
    AW_JournalViewFree(&journal_book.jv);
    memset(&journal_book,0,sizeof(journal_book));book=&journal_book;modal=2;
    for(i=0;i<n;i++)assert(AW_JournalViewAdd(&book->jv,days[i],texts[i]));
    AW_UIBookBegin();assert(AW_JournalViewLayoutSpaced(&book->jv,AW_UILine,BOOK_WIDTH,&dated_spacing));AW_UIBookEnd();
    book->entry=BOOK_DATED;book->spread=0;book->topic_open=-1;book->link_hover=book->link_pressed=-1;
    /* open with the keys in the scene it opened in (journal_palette shows nothing otherwise) */
    key_dest=key_menu;sv.active=1;opened_scene[0]=sv.name[0]=0;
}
/* READING-PAPER-BACKGROUNDS-75 v5 margins: the top row of the first page's line ROW as dated_page draws it (its
 * baseline by dated_spacing, less the reading font's baseline row; 12 + ROW * 14 before) */
static int dated_top(int row){
    int i,y=0,base;
    AW_UIBookBegin();base=AW_UIBaseline();AW_UIBookEnd();
    for(i=0;i<=row;i++)y=AW_JournalViewLineY(&dated_spacing,i?&book->jv.line[i-1]:NULL,y,&book->jv.line[i]);
    return y-base;
}
/* as book_free: the inks and the paper go with it */
static void journal_fixture_close(void){
    AW_JournalViewFree(&journal_book.jv);AW_UIInksShown(NULL,0);AW_UIPaperClose();modal=0;book=NULL;
    key_dest=key_game;sv.active=0;
}
/* every pixel of the band (X, Y, W, H) is PAPER or in TABLE (16 entries); how many are inked (at least FROM in it) */
static int journal_band(int x,int y,int w,int h,int paper,const byte *table,int from){
    int i,j,k,inked=0,p;
    for(j=y;j<y+h;j++)for(i=x;i<x+w;i++){
        p=journal_pixel(i,j);
        if(p==paper)continue;
        for(k=0;k<16 && table[k]!=p;k++);
        assert(k<16);
        if(k>=from)inked++;
    }
    return inked;
}
/* READING-PAPER-BACKGROUNDS-75: both options' letters through the reading tables (option 1's shades as levels 5, 10
 * and 15; aw_ui.c AW_UIText and reading_put): before, option 1's edges were two fixed greys */
/* Step 1: the day heading in the original's header red, the text in black, both shown exactly. RAMP is aw_ui.c
 * reading_ramp; OPTION the reading font drawing (2 the default, 1 the console's). Fails on the gold headings (103,65,27)
 * and on a palette that does not show the red. */
int journal_heading_checks(journal_ramp_fn ramp,int option);
int journal_heading_checks(journal_ramp_fn ramp,int option){
    static const char *const texts[]={"Balmora is a town by the river.","Caius sent me to the Fighters Guild."};
    static const int days[]={0,1};
    byte table[16];const byte *shown,*rgb;int header,black,paper,k,c,inked,text_row;
    journal_fixture(texts,days,2);
    /* the first heading's rows, then the first text row (the fixture font is wide: a heading may take two rows) */
    for(text_row=0;text_row<book->jv.lines && book->jv.line[text_row].heading;text_row++);
    assert(text_row>0 && text_row<book->jv.lines && !book->jv.line[text_row].blank && book->jv.pages>0 &&
           (book->jv.pages==1 || text_row<book->jv.page[1]));
    journal_draw();
    header=AW_UIInk(0);black=AW_UIColor(0,0,0);paper=journal_pixel(6,6);
    assert(header==240);
    /* step 4: both pages one paper, the right page's 232,217,180 (the left page was 223,207,166, a greyer entry on the
     * game palette; here the fixture's own entry 200 beside 204), at every corner of both pages above the hint band
     * (y 188 on, journal_draw) */
    assert(paper==AW_UIColor(232,217,180) && paper!=AW_UIColor(223,207,166));
    assert(journal_pixel(156,6)==paper && journal_pixel(6,187)==paper && journal_pixel(156,187)==paper);
    assert(journal_pixel(163,6)==paper && journal_pixel(313,6)==paper && journal_pixel(163,187)==paper && journal_pixel(313,187)==paper);
    /* the screen is shown through the journal's palette: the red and the two link blues exactly in the window inks */
    shown=journal_palette();assert(shown && shown!=host_basepal);
    assert(shown[header*3]==153 && shown[header*3+1]==0 && shown[header*3+2]==0);
    k=AW_UIInk(1);assert(shown[k*3]==37 && shown[k*3+1]==49 && shown[k*3+2]==112);
    k=AW_UIInk(2);assert(shown[k*3]==58 && shown[k*3+1]==77 && shown[k*3+2]==175);
    for(k=0;k<768;k++)if(k/3!=240 && k/3!=236 && k/3!=253)assert(shown[k]==host_basepal[k]);
    /* the heading row (row 0) in the red, the text row under it (row 1) in black, in either option */
    {
        const byte *t=ramp(paper,header);rgb=host_basepal+paper*3;
        assert(t[0]==paper && t[15]==header);
        /* the edges are mixed toward the red the screen shows, never toward the game palette's colour at 240 */
        for(k=1;k<15;k++){
            int mix[3];
            for(c=0;c<3;c++)mix[c]=((15-k)*rgb[c]+k*(c?0:153)+7)/15;
            assert(t[k]==AW_UIColor(mix[0],mix[1],mix[2]));
        }
        memcpy(table,t,16);
    }
    /* inked: option 2 any mix toward the red (the table is checked above), option 1 its edge levels and the red */
    for(inked=k=0;k<text_row;k++)inked+=journal_band(JOURNAL_LEFT_X,dated_top(k),BOOK_WIDTH,14,paper,table,option==2?1:5);
    assert(inked>0);
    memcpy(table,ramp(paper,black),16);
    assert(journal_band(JOURNAL_LEFT_X,dated_top(text_row),BOOK_WIDTH,14,paper,table,option==2?1:5)>0);
    /* the old heading gold is nowhere on the page */
    for(k=dated_top(0);k<dated_top(text_row)+14;k++){
        int i;
        for(i=JOURNAL_LEFT_X;i<JOURNAL_LEFT_X+BOOK_WIDTH;i++)assert(journal_pixel(i,k)!=AW_UIColor(103,65,27));
    }
    /* closed: no journal palette, the inks no longer shown */
    journal_fixture_close();
    assert(!journal_palette());
    return inked;
}
/* the table of COLOUR over PAPER (both options: the reading font's mix) */
static void journal_table(byte *table,journal_ramp_fn ramp,int option,int paper,int colour){
    (void)option;memcpy(table,ramp(paper,colour),16);
}
/* every drawn piece of link M is in COLOUR's table (a pixel in from each side), with ink in it; their count */
static int journal_link_pieces(int m,journal_ramp_fn ramp,int option,int paper,int colour){
    byte table[16];int h,pieces=0;
    journal_table(table,ramp,option,paper,colour);
    for(h=0;h<book->hits;h++){
        if(book->hit[h].link!=m)continue;
        assert(book->hit[h].w>2);
        assert(journal_band(book->hit[h].x+1,book->hit[h].y,book->hit[h].w-2,14,paper,table,option==2?1:10)>0);
        pieces++;
    }
    return pieces;
}
/* Step 2: a link in a dated entry in the journal link blue (37,49,112, the window ink 236 shown exactly), over it the
 * link-over blue (58,77,175, ink 253), held down the pressed blue (112,126,207, the palette's nearest); split over a
 * line break, both pieces keep it; the text around it black. Fails on the engine before v0.0.75-dev13 (no links in
 * the dated journal: no boxes, the words black). */
int journal_link_checks(journal_ramp_fn ramp,int option);
int journal_link_checks(journal_ramp_fn ramp,int option){
    static const char *const texts[]={"Go see \2Fighters Guild\3 now."};   /* the fixture font breaks it after Fighters */
    static const int days[]={0};
    static short rows[1]={0};
    byte table[16];int paper,pieces,h,first_row;
    journal_fixture(texts,days,1);
    book->topics=1;strcpy(book->topic_name[0],"Fighters Guild");book->topic_id[0]=4;
    book->dated_row=rows;book->dated_links=1;
    mouse_x=mouse_y=0;
    journal_draw();
    paper=journal_pixel(6,6);
    /* the link, over a line break: two boxes of link 0, both in the link blue */
    pieces=journal_link_pieces(0,ramp,option,paper,AW_UIInk(1));
    assert(pieces==2 && book->hits==2 && book->hit[1].y==book->hit[0].y+14);
    /* the words before it are black, none of the link's ink among them */
    for(first_row=0;book->jv.line[first_row].heading;first_row++);
    journal_table(table,ramp,option,paper,AW_UIColor(0,0,0));
    assert(book->hit[0].y==dated_top(first_row) && book->hit[0].x>JOURNAL_LEFT_X+2);
    assert(journal_band(JOURNAL_LEFT_X,book->hit[0].y,book->hit[0].x-JOURNAL_LEFT_X-1,14,paper,table,option==2?1:10)>0);
    /* the pointer over its second piece: both pieces in the over blue from the next frame */
    mouse_x=book->hit[1].x+1;mouse_y=book->hit[1].y+2;
    journal_draw();assert(book->link_hover==0);
    assert(journal_link_pieces(0,ramp,option,paper,AW_UIInk(2))==2);
    /* held down: the pressed blue (on the palette's nearest entry) */
    book->link_pressed=0;journal_draw();
    assert(journal_link_pieces(0,ramp,option,paper,AW_UIColor(112,126,207))==2);
    /* the pointer off it, not held: the link blue again */
    book->link_pressed=-1;mouse_x=300;mouse_y=150;journal_draw();journal_draw();
    assert(book->link_hover==-1 && journal_link_pieces(0,ramp,option,paper,AW_UIInk(1))==2);
    for(h=0;h<book->hits;h++)assert(book->hit[h].link==0);
    book->dated_row=NULL;book->dated_links=0;
    journal_fixture_close();
    return pieces;
}

/* ---- READING-PAPER-BACKGROUNDS-75 D2: the journal on the original's book ----
 * tests/test_aga_native_source.py writes a fixture paper into the valid case's reading/: the bank (26 entries), the
 * spread, the bookmark and the word pictures prev, next, topics, quests, cancel, quests_all and quests_active (no close:
 * its text is drawn); the test's own hooks (tests/aga_reading_font_test.c) give the console's last line, a size whose
 * allocation fails and the palette readout (aw_ui_palette). */
const char *journal_test_last_line(void);
void journal_test_fail_size(int size);
long journal_test_tables_made(void);
#define PAPER_BUTTON_KEY_TEST 240   /* aw_ui.c PAPER_BUTTON_KEY: the page shows there */
static const byte *awi_file(const char *path,int *w,int *h){
    static byte data[4][8+320*200];static int next;FILE *f;int n;byte *p=data[next++&3];
    n=COM_FOpenFile((char *)path,&f);assert(f && n>8 && n<=(int)sizeof(data[0]));
    assert(fread(p,1,n,f)==(size_t)n);fclose(f);
    *w=p[4]|p[5]<<8;*h=p[6]|p[7]<<8;assert(n==8+*w**h);
    return p+8;
}
/* every pixel of the rectangle is the art's (ART, W wide, drawn at AX,AY) */
static void journal_shows_art(int x,int y,int w,int h,const byte *art,int aw,int ax,int ay){
    int i,j;
    for(j=y;j<y+h;j++)for(i=x;i<x+w;i++)if(journal_pixel(i,j)!=art[(j-ay)*aw+i-ax]){
        fprintf(stderr,"not the art at %d,%d: %d, the art's %d\n",i,j,journal_pixel(i,j),art[(j-ay)*aw+i-ax]);
        assert(0);
    }
}
/* word picture WORD drawn in STATE at X,Y over the art: its own pixels, the art where it is keyed (240) */
static void journal_shows_word(const char *word,int state,int x,int y,const byte *art){
    char path[48];int w,h,i,j;const byte *p;byte c;
    sprintf(path,"reading/btn_%s.awi",word);p=awi_file(path,&w,&h);h/=3;
    for(j=0;j<h;j++)for(i=0;i<w;i++){
        c=p[(state*h+j)*w+i];
        assert(journal_pixel(x+i,y+j)==(c==PAPER_BUTTON_KEY_TEST?art[(y+j)*320+x+i]:c));
    }
}
/* READING-PAPER-BACKGROUNDS-75 D2b: the bookmark's paper (x from, to) by row on the game's art (reading/index.awi at
 * the converter's default over the spread, the dev11 palette with the paper bank), measured by the page margins' rule
 * (a column is paper when lighter than halfway between its row's lightest and darkest, two dark neighbours end it) and
 * made monotone (never wider lower down): rows 5 to 135 at least x 171 to 297, then rows 136 to 172 narrowing to the
 * tip; the fixture's art is not the game's, so the outline is kept here */
static const short mark_paper[37][2]={{173,297},{174,297},{174,297},{176,297},{176,297},{176,297},{176,297},{176,297},
    {177,295},{179,293},{179,293},{181,293},{184,289},{185,289},{185,289},{188,285},{192,284},{193,281},{195,281},
    {195,281},{197,276},{197,272},{200,272},{203,269},{204,268},{204,268},{205,268},{212,262},{220,260},{220,258},
    {222,258},{224,257},{226,254},{226,254},{228,254},{228,254},{233,239}};
/* the page's paper outside the bookmark, by row 147 to 182: the part left of it ends at, the part right of it starts at;
 * from row 183 the page's whole width (x 165 to 308) down to the keys' line at 188 */
static const short page_paper[36][2]={{168,300},{170,298},{172,297},{173,296},{175,294},{177,293},{179,290},
    {181,288},{182,287},{184,285},{186,283},{188,281},{189,280},{191,278},{193,276},{194,274},{196,273},{198,271},
    {200,269},{202,267},{204,265},{205,263},{207,262},{209,260},{210,258},{212,256},{214,254},{216,252},{218,251},
    {220,248},{223,246},{225,244},{227,243},{229,242},{231,240},{236,238}};
static int on_mark(int x,int y,int w,int h){   /* every row of the box on the bookmark's paper */
    int j;
    for(j=y;j<y+h;j++){
        if(j<5 || j>172)return 0;
        if(j<136){if(x<171 || x+w-1>297)return 0;}
        else if(x<mark_paper[j-136][0] || x+w-1>mark_paper[j-136][1])return 0;
    }
    return 1;
}
static int off_mark(int x,int y,int w,int h){   /* every row of the box on the page's paper beside or under the bookmark */
    int j;
    if(x<165 || x+w-1>308 || y+h>188)return 0;
    for(j=y;j<y+h;j++){
        if(j<147)return 0;
        if(j<183 && x+w-1>page_paper[j-147][0] && x<page_paper[j-147][1])return 0;
    }
    return 1;
}
/* the four layouts (aw_journal_buttons 1 to 4) on the paper: each picture centred in its box and shown there; no box
 * meeting a letter's box (one free column or row between); v1's Topics and Quests on the page off the bookmark, level,
 * every other box on the bookmark; v2 to v4 on one centre line with Cancel; v4's line (and only v4's) between Topics
 * and Quests, at most as wide as the narrower of the two, centred with Cancel, in the text ink, one free row from each,
 * never clicked. Fails on D2's places (Topics under the left column: neither on nor off the bookmark) */
static void journal_button_layouts(const byte *spread,const byte *index,int iw,int ih){
    static byte composite[320*200];int v,k,m,i,j,x[3],y[3],w[3],h[3],b[3][4],rx,ry,rw,lx,ly,lw,lh;
    const int ink=AW_UIColor(0,0,0);
    memcpy(composite,spread,sizeof(composite));
    for(j=0;j<ih;j++)for(i=0;i<iw;i++)composite[(INDEX_ART_Y+j)*320+INDEX_ART_X+i]=index[j*iw+i];
    for(v=1;v<=4;v++){
        aw_journal_buttons.value=(float)v;mouse_x=mouse_y=0;journal_draw();
        for(k=0;k<3;k++){
            assert(index_picture(INDEX_TOPICS+k,&x[k],&y[k],&w[k],&h[k]));
            index_box(INDEX_TOPICS+k,&b[k][0],&b[k][1],&b[k][2],&b[k][3]);
            assert(x[k]>=b[k][0] && x[k]+w[k]<=b[k][0]+b[k][2] && y[k]>=b[k][1] && y[k]+h[k]<=b[k][1]+b[k][3]);
            assert(abs(2*x[k]+w[k]-2*b[k][0]-b[k][2])<=1 && abs(2*y[k]+h[k]-2*b[k][1]-b[k][3])<=1);
            journal_shows_word(index_word(INDEX_TOPICS+k),0,x[k],y[k],composite);
            for(m=0;m<26;m++){
                index_box(m,&lx,&ly,&lw,&lh);
                assert(b[k][0]+b[k][2]<lx || lx+lw<b[k][0] || b[k][1]+b[k][3]<ly || ly+lh<b[k][1]);
            }
            if(v==1 && k<2)assert(off_mark(b[k][0],b[k][1],b[k][2],b[k][3]));
            else assert(on_mark(b[k][0],b[k][1],b[k][2],b[k][3]));
        }
        if(v==1)assert(b[0][1]==b[1][1] && b[0][1]+b[0][3]<=188);
        else for(k=0;k<2;k++)assert(abs(2*x[k]+w[k]-2*x[2]-w[2])<=1 && y[k]+h[k]<=y[k+1]);
        {   /* a letter's list (its title 14 rows over its first name) clear of the buttons, at least 7 names */
            int top=INDEX_LIST_Y-14,bottom=INDEX_LIST_Y+INDEX_LIST_ROWS*INDEX_LIST_ROW;
            assert(top>=4 && bottom<=188 && INDEX_LIST_ROWS>=7);
            for(k=0;k<3;k++)assert(b[k][1]+b[k][3]<=top || b[k][1]>=bottom);
            if(index_rule(&rx,&ry,&rw))assert(ry<top);
        }
        assert(!index_rule(&rx,&ry,&rw)==(v!=4));
        if(v==4){
            assert(rw<=(w[0]<w[1]?w[0]:w[1]) && rw>=(w[0]<w[1]?w[0]:w[1])-2 && abs(2*rx+rw-2*x[2]-w[2])<=1);
            assert(y[0]+h[0]<ry && ry+1<y[1]);
            for(i=rx;i<rx+rw;i++)assert(journal_pixel(i,ry)==ink);
            assert(journal_pixel(rx-1,ry)==composite[ry*320+rx-1] && journal_pixel(rx+rw,ry)==composite[ry*320+rx+rw]);
            mouse_x=rx+rw/2;mouse_y=ry;assert(index_at(0)<0);mouse_x=mouse_y=0;
        }else for(i=218;i<254;i++)assert(journal_pixel(i,INDEX_RULE_Y)!=ink);   /* no line on the centre line */
    }
    /* any other value: the default's places (v5's since READING-PAPER-BACKGROUNDS-75 v5: the mockup's tabs and Cancel;
     * v3's before) */
    for(v=-1;v<=7;v+=8){
        aw_journal_buttons.value=(float)v;
        for(k=0;k<3;k++){
            index_box(INDEX_TOPICS+k,&lx,&ly,&lw,&lh);
            assert(lx==(k==0?176:k==1?238:204) && ly==(k<2?9:145) && lw==(k<2?56:62) && lh==(k<2?23:20));
        }
    }
    aw_journal_buttons.value=3;
}
/* READING-PAPER-BACKGROUNDS-75 v5 on the paper, by the real renderer, with the reading letters (READING-FONT-SIZES-75):
 * the three files (13: Cancel / Back, 14: the tabs, 15: the capitals) read once each when the index first draws (not
 * per frame), held with the paper (the files' bytes); each capital's ink centred on its cell (its left at the cell's
 * centre less half its width, the mockup's charAt) with its baseline 5 under the cell's centre row: inside the grid's
 * band (x 172 to 297, rows 39 to 134) every pixel is the art's but those in a letter's ink box, and every letter inked;
 * the tabs at 14 centred on 204 and 266 by their width at 14 (the mockup's x less half the width), baseline 24, Topics
 * underlined 6 under it as wide as the word at 14; Cancel at 13 centred on 235, baseline 159: in the bands above and
 * below the rules every pixel the art's but the words' ink and the underline, each word inked. Without the files (the
 * paper opened again): the letters at 12, inked in their cells, nothing held for them. */
int journal_test_letters_opens(int size);
void journal_test_letters_mode(int m);
int journal_test_letter(int size,int c,int *l,int *w,int *h,int *top,int *advance);
long journal_test_letters_bytes(void);
/* WORD at SIZE as aw_ui.c sets it (its letters' metrics while the file is held): its pen width (0: not held), its ink
 * box from the pen's start and the baseline into L, R, T and B (inclusive) */
static int word_box(int size,const char *s,int *l,int *r,int *t,int *b){
    int pen=0,lx,w,h,tp,a,first=1;
    for(;*s;s++){
        if(!journal_test_letter(size,*s,&lx,&w,&h,&tp,&a))return 0;
        if(first || pen+lx<*l)*l=pen+lx;
        if(first || pen+lx+w-1>*r)*r=pen+lx+w-1;
        if(first || tp<*t)*t=tp;
        if(first || tp+h-1>*b)*b=tp+h-1;
        first=0;pen+=a;
    }
    return pen;
}
/* the pixels of rows Y0 to Y1, x 172 to 297, that are not COMPOSITE's lie inside the N words' ink boxes (X: the pen's
 * start, BASE: the baseline) or on the underline (row UROW, from UX, UW wide); each word inked */
static void v5_words_band(const byte *composite,int y0,int y1,int n,const int *size,const char *const *word,
                          const int *x,const int *base,int urow,int ux,int uw){
    int i,j,k,l[3],r[3],t[3],b[3],inked[3]={0,0,0};
    for(k=0;k<n;k++)assert(word_box(size[k],word[k],&l[k],&r[k],&t[k],&b[k]));
    for(j=y0;j<=y1;j++)for(i=172;i<298;i++){
        if(journal_pixel(i,j)==composite[j*320+i])continue;
        for(k=0;k<n;k++)if(i>=x[k]+l[k] && i<=x[k]+r[k] && j>=base[k]+t[k] && j<=base[k]+b[k]){inked[k]++;break;}
        if(k==n && !(j==urow && i>=ux && i<ux+uw)){fprintf(stderr,"v5: not the art at %d,%d\n",i,j);assert(0);}
    }
    for(k=0;k<n;k++)assert(inked[k]>0);
    for(i=ux;i<ux+uw;i++)assert(journal_pixel(i,urow)!=composite[urow*320+i]);   /* the underline: the whole width */
}
static int v5_cell_of(int x,int y){
    int k,cx,cy;
    for(k=0;k<26;k++){
        v5_letter(k,&cx,&cy);
        if(x>=cx-V5_PITCH_X/2 && x<cx+V5_PITCH_X/2 && y>=cy-V5_PITCH_Y/2 && y<cy+V5_PITCH_Y/2)return k;
    }
    return -1;
}
static void journal_v5_checks(const byte *spread,const byte *index,int iw,int ih){
    static byte composite[320*200];
    static const int tab_size[2]={V5_TAB_SIZE,V5_TAB_SIZE},tab_base[2]={V5_TAB_BASE,V5_TAB_BASE};
    static const int cancel_size[1]={V5_CANCEL_SIZE},cancel_base[1]={V5_CANCEL_BASE};
    static const char *const tabs[2]={"Topics","Quests"},*const cancel[1]={"Cancel"};
    int i,j,k,x,y,w,h,t,l,a,cx,cy,opens,inked[26],tab_x[2],cancel_x[1],pen,lo,hi,top,bottom;long before,held;
    memcpy(composite,spread,sizeof(composite));
    for(j=0;j<ih;j++)for(i=0;i<iw;i++)composite[(INDEX_ART_Y+j)*320+INDEX_ART_X+i]=index[j*iw+i];
    aw_journal_buttons.value=5;book->index_mode=2;book->letter=0;mouse_x=mouse_y=0;
    opens=journal_test_letters_opens(0);before=AW_UIPaperBytes(NULL);
    journal_draw();assert(journal_test_letters_opens(0)==opens+3);
    held=AW_UIPaperBytes(NULL);
    journal_draw();assert(journal_test_letters_opens(0)==opens+3 && AW_UIPaperBytes(NULL)==held);
    assert(journal_test_letters_bytes()>0 && held-before==journal_test_letters_bytes());
    printf("v5 index: the letters at 13, 14 and 15 %ld bytes; the paper %ld bytes held with them, %ld before\n",
           journal_test_letters_bytes(),held,before);
    /* the tabs at 14 and Cancel at 13, each centred by its width at its size */
    pen=word_box(V5_TAB_SIZE,"Topics",&lo,&hi,&top,&bottom);assert(pen);
    tab_x[0]=V5_TOPICS_X-pen/2;
    tab_x[1]=V5_QUESTS_X-word_box(V5_TAB_SIZE,"Quests",&lo,&hi,&top,&bottom)/2;
    cancel_x[0]=V5_X-word_box(V5_CANCEL_SIZE,"Cancel",&lo,&hi,&top,&bottom)/2;
    v5_words_band(composite,8,33,2,tab_size,tabs,tab_x,tab_base,V5_TAB_BASE+6,tab_x[0],pen);
    v5_words_band(composite,141,170,1,cancel_size,cancel,cancel_x,cancel_base,-1,0,0);
    memset(inked,0,sizeof(inked));
    for(y=39;y<135;y++)for(x=172;x<298;x++){
        k=v5_cell_of(x,y);
        if(k>=0){
            v5_letter(k,&cx,&cy);assert(journal_test_letter(V5_LETTER_SIZE,'A'+k,&l,&w,&h,&t,&a));
            if(x>=cx-w/2 && x<cx-w/2+w && y>=cy+V5_LETTER_BASE+t && y<cy+V5_LETTER_BASE+t+h){
                inked[k]+=journal_pixel(x,y)!=composite[y*320+x];continue;
            }
        }
        if(journal_pixel(x,y)!=composite[y*320+x]){
            fprintf(stderr,"v5: not the art at %d,%d (cell %d)\n",x,y,k);assert(0);
        }
    }
    for(k=0;k<26;k++)assert(inked[k]>0);
    /* without the files: the letters at 12, in their cells; nothing held for them; each file asked for once */
    AW_UIPaperClose();assert(!AW_UIPaperBytes(NULL));
    journal_test_letters_mode(1);assert(AW_UIPaperOpen()==1);
    journal_draw();journal_draw();assert(journal_test_letters_opens(0)==opens+6 && !journal_test_letters_bytes());
    memset(inked,0,sizeof(inked));
    for(y=39;y<135;y++)for(x=172;x<298;x++){
        k=v5_cell_of(x,y);
        if(journal_pixel(x,y)!=composite[y*320+x]){assert(k>=0);inked[k]++;}
    }
    for(k=0;k<26;k++)assert(inked[k]>0);
    journal_test_letters_mode(0);aw_journal_buttons.value=3;book->index_mode=0;
}
int journal_paper_checks(void (*readout)(int paper_entries));
int journal_paper_checks(void (*readout)(int paper_entries)){
    static const char *const texts[]={"The first day.","The second day.","The third day.","The fourth day.",
        "The fifth day.","The sixth day.","The seventh day.","The eighth day.","The ninth day.","The tenth day.",
        "The eleventh day.","The twelfth day.","The thirteenth day.","The fourteenth day.","The fifteenth day.",
        "The sixteenth day.","The seventeenth day.","The eighteenth day.","The nineteenth day.","The twentieth day."};
    static const int days[]={0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19};
    static byte before[768];
    const byte *spread,*index,*shown;int sw,sh,iw,ih,k,x,y,w,h,bx,by,bw,bh,n;long bytes,peak,made;
    memcpy(before,host_basepal,768);
    {   /* kept apart from awi_file's buffers, which the word pictures take in turn */
        static byte spread_art[320*200],index_art[320*200];
        memcpy(spread_art,awi_file("reading/spread.awi",&sw,&sh),sizeof(spread_art));assert(sw==320 && sh==200);
        index=awi_file("reading/index.awi",&iw,&ih);memcpy(index_art,index,(size_t)(iw*ih));
        spread=spread_art;index=index_art;
    }
    journal_fixture(texts,days,20);assert(book->jv.pages>2);
    assert(AW_UIPaperOpen()==1);
    aw_journal_palette=journal_palette;
    mouse_x=mouse_y=0;book->button_held=0;
    journal_draw();
    /* the reading font's tables: a still page's paper and ink pairs all kept, none made again on the next frame (the
     * fixture's paper, as the original's, asks for more than the 32 kept before) */
    made=journal_test_tables_made();journal_draw();assert(journal_test_tables_made()==made);
    /* the book's art: above the text, left of the left page's text, right of the right page's, under the absent Prev
     * (the first spread) down to the hint line; no flat page */
    journal_shows_art(0,0,320,10,spread,320,0,0);
    journal_shows_art(0,0,JOURNAL_LEFT_X-2,188,spread,320,0,0);
    journal_shows_art(JOURNAL_RIGHT_X+BOOK_WIDTH+3,0,320-JOURNAL_RIGHT_X-BOOK_WIDTH-3,174,spread,320,0,0);
    journal_shows_art(journal_buttons[JB_PREV].x,174,journal_buttons[JB_PREV].w,14,spread,320,0,0);
    /* the buttons: a picture centred in its click box with its top at the box's, inside it, idle; Close's text */
    for(k=0;k<JB_COUNT;k++)if(journal_button_picture(k,&x,&y,&w,&h)){
        assert(x>=journal_buttons[k].x && x+w<=journal_buttons[k].x+journal_buttons[k].w);
        assert(y==journal_buttons[k].y && y+h<=journal_buttons[k].y+journal_buttons[k].h && y+h<=188);
    }
    assert(!journal_button_picture(JB_CLOSE,&x,&y,&w,&h) && !journal_button_picture(JB_ALL,&x,&y,&w,&h));
    assert(journal_button_picture(JB_TOPICS,&x,&y,&w,&h) && w==33 && h==14);
    journal_shows_word("topics",0,x,y,spread);
    assert(journal_button_picture(JB_NEXT,&x,&y,&w,&h));journal_shows_word("next",0,x,y,spread);
    for(n=0,y=176;y<188;y++)for(x=196;x<232;x++)n+=journal_pixel(x,y)!=spread[y*320+x];
    assert(n>0);   /* "Close" in letters */
    /* under the pointer: over; the left button down on it: its press code, pressed while held over it, over again
     * when let go, idle when the pointer leaves (held or not) */
    assert(journal_button_picture(JB_TOPICS,&x,&y,&w,&h));
    mouse_x=x+w/2;mouse_y=y+h/2;journal_draw();journal_shows_word("topics",1,x,y,spread);
    assert(journal_button_pressed()==JB_TOPICS+1);
    book->button_held=journal_button_pressed();journal_draw();journal_shows_word("topics",2,x,y,spread);
    mouse_x=300;mouse_y=100;journal_draw();journal_shows_word("topics",0,x,y,spread);
    assert(!journal_button_pressed());
    mouse_x=x+w/2;mouse_y=y+h/2;book->button_held=0;journal_draw();journal_shows_word("topics",1,x,y,spread);
    /* the palette: the game's, the inks exact, the bank's entries the paper's (the file's lines); nothing else */
    shown=journal_palette();assert(shown && shown!=host_basepal);
    assert(shown[240*3]==153 && !shown[240*3+1] && !shown[240*3+2]);
    {
        FILE *f;char text[1024];int got,i,r,g,b,in_bank[256];const char *p=text;
        memset(in_bank,0,sizeof(in_bank));
        got=COM_FOpenFile("reading/paper-bank.txt",&f);assert(f && got>0 && got<(int)sizeof(text));
        assert(fread(text,1,got,f)==(size_t)got);fclose(f);text[got]=0;
        for(n=0;sscanf(p,"%d %d %d %d",&i,&r,&g,&b)==4;n++){
            in_bank[i]=1;assert(shown[3*i]==r && shown[3*i+1]==g && shown[3*i+2]==b);
            p=strchr(p,'\n');if(!p)break;p++;
        }
        assert(n==26);
        for(k=0;k<256;k++)if(k!=236 && k!=240 && k!=253 && !in_bank[k])assert(!memcmp(shown+3*k,host_basepal+3*k,3));
    }
    /* the palette only while the journal has the keys in its scene: none from the first frame of the console or a
     * menu, a load or a crossing */
    key_dest=key_console;assert(!journal_palette());key_dest=key_menu;
    sv.active=0;assert(!journal_palette());sv.active=1;
    strcpy(sv.name,"elsewhere");assert(!journal_palette());sv.name[0]=0;
    assert(journal_palette());
    readout(n);
    /* the index: the bookmark's art over the right page, its buttons as pictures inside their click boxes (v3: v5 draws
     * its words, journal_v5_checks) */
    aw_journal_buttons.value=3;
    book->index_mode=2;book->letter=0;mouse_x=mouse_y=0;journal_draw();
    made=journal_test_tables_made();journal_draw();assert(journal_test_tables_made()==made);
    journal_shows_art(INDEX_ART_X,0,iw,4,index,iw,INDEX_ART_X,INDEX_ART_Y);
    journal_shows_art(150,0,INDEX_ART_X-150,4,spread,320,0,0);
    for(k=INDEX_TOPICS;k<INDEX_BOXES;k++){
        int hx,hy,hw,hh;
        assert(index_picture(k,&x,&y,&w,&h));index_hit(k,&hx,&hy,&hw,&hh);index_box(k,&bx,&by,&bw,&bh);
        assert(hx<=x && x+w<=hx+hw && hy<=y && y+h<=hy+hh && hx<=bx && bx+bw<=hx+hw && hy<=by && by+bh<=hy+hh);
        assert(y+h<=188);
        {   /* the index's art under the word: composite it the way the screen shows it */
            static byte composite[320*200];int i,j;
            memcpy(composite,spread,sizeof(composite));
            for(j=0;j<ih;j++)for(i=0;i<iw;i++)composite[(INDEX_ART_Y+j)*320+INDEX_ART_X+i]=index[j*iw+i];
            journal_shows_word(k==INDEX_TOPICS?"topics":k==INDEX_QUESTS?"quests":"cancel",0,x,y,composite);
            mouse_x=x;mouse_y=y;assert(index_at(INDEX_TOPICS)==k);   /* the picture's corner clicks it */
            journal_draw();journal_shows_word(index_word(k),1,x,y,composite);
            assert(journal_button_pressed()==JB_COUNT+1+k-INDEX_TOPICS);
            mouse_x=mouse_y=0;journal_draw();
        }
    }
    journal_button_layouts(spread,index,iw,ih);
    journal_v5_checks(spread,index,iw,ih);
    book->index_mode=0;
    /* the memory: the bank and every picture read, held while open; nothing after the close */
    bytes=AW_UIPaperBytes(&peak);assert(bytes>0 && peak>=bytes);
    printf("paper fixture: %ld bytes held, %ld at most\n",bytes,peak);
    journal_fixture_close();
    assert(!AW_UIPaperBytes(NULL) && !journal_palette());
    assert(!memcmp(before,host_basepal,768));   /* the game's palette never written */
    /* no memory for the spread: the plain pages, said once; the word pictures still drawn */
    journal_fixture(texts,days,20);assert(AW_UIPaperOpen()==1);
    journal_test_fail_size(8+320*200);mouse_x=mouse_y=0;journal_draw();journal_test_fail_size(-1);
    assert(strstr(journal_test_last_line(),"no memory for reading/spread.awi"));
    assert(journal_pixel(6,6)==AW_UIColor(JOURNAL_PAGE_R,JOURNAL_PAGE_G,JOURNAL_PAGE_B));
    assert(journal_button_picture(JB_TOPICS,&x,&y,&w,&h));
    journal_fixture_close();
    return bytes>0;
}
