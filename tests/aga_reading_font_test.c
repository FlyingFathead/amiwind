/* SPDX-License-Identifier: GPL-2.0-or-later
 * READING-FONT-STYLE-2-AA-75: font option 2 of books, scrolls, notes and the journal (aw_ui.c reading_*), drawn by the
 * real renderer on fonts tests/test_reading_font.py makes from a synthetic bitmap font (tools/reading_font_aa.py, no
 * game data): option 1 in ARGV[1]/gfx/book12.awf (or paper12.awf), option 2 in gfx/reading12.awp. ARGV[2] is the case:
 *   valid      option 2 is the default and drawn; every advance and line as option 1's, text placed alike; one colour
 *              table per paper and ink pair from the palette, every drawn pixel in its table; a palette change empties
 *              the tables; option 1 chosen draws exactly what option 1 drew; the clipping; the small UI never takes it;
 *              the console command; the journal's link boxes (aw_worldui.c linked_line, reading_link_spans)
 *   missing    no file: option 1, silently
 *   corrupt / advance / oversized / truncated / allocation: refused with one console line; option 1 drawn
 *   centred1 / centred2: texts of ARGV[1]/centred.txt drawn alone in option 1 / 2, their ink's bounds written
 *              (tests/test_journal_index_font.py, on the game's own font)
 * Several checks follow the outside review's reader and topic tests (its reader_test.c and topic_test.c). */
#include "aw_ui.c"
#include <assert.h>
#include <sys/stat.h>
#include <unistd.h>
#include <strings.h>

viddef_t vid; refdef_t r_refdef; keydest_t key_dest; double realtime, host_frametime=.02;
client_static_t cls; server_t sv; server_static_t svs; int scr_copyeverything;
static byte pal[768], glyph_sheet[16384];
byte *host_basepal=pal, *draw_chars=glyph_sheet;
#define ROW 324
static byte screen[204*ROW];
static const char *directory,*mode;
static int awp_opens,warnings,fail_size=-1,argc_now=1;
static char last_line[256],*argv_now[3]={"aw_reading_font","",""};
static void (*reading_cmd)(void);
/* READING-FONT-SIZES-75: the reading letters' opens (all sizes; and per size, 13 to 15), and what the next open of one
 * finds: 0 the file, 1 none, 2 a short read, 3 no memory for it */
static int letters_opens,size_opens[3],letters_mode;
void *__real_malloc(size_t size);
void *__wrap_malloc(size_t size) { return (int)size==fail_size?NULL:__real_malloc(size); }
int COM_FOpenFile(char *name,FILE **f) {
    char p[1024]; int n,sized=!strncmp(name,"gfx/reading-letters",19);
    *f=NULL;
    if(!strcmp(name,"gfx/reading12.awp")){awp_opens++;if(!strcmp(mode,"missing"))return -1;}
    if(sized){
        n=atoi(name+19);assert(n>=13 && n<=15 && !strcmp(name+21,".awr"));
        letters_opens++;size_opens[n-13]++;if(letters_mode==1)return -1;
    }
    assert(snprintf(p,sizeof(p),"%s/%s",directory,name)<(int)sizeof(p));
    *f=fopen(p,"rb"); if(!*f)return -1;
    assert(!fseek(*f,0,SEEK_END)); n=ftell(*f); rewind(*f);
    if(!strcmp(name,"gfx/reading12.awp") && !strcmp(mode,"truncated"))return n+3;   /* a short read */
    if(!strcmp(name,"gfx/reading12.awp") && !strcmp(mode,"allocation"))fail_size=n;
    if(sized && letters_mode==2)return n+3;
    if(sized && letters_mode==3)fail_size=n;
    return n;
}
static char console_log[4096];   /* READING-PAPER-BACKGROUNDS-75 D2: the lines since it was emptied */
void Con_Printf(char *fmt,...) {
    va_list a; va_start(a,fmt); vsnprintf(last_line,sizeof(last_line),fmt,a); va_end(a); warnings++;
    if(strlen(console_log)+strlen(last_line)<sizeof(console_log))strcat(console_log,last_line);
}
/* the hooks tests/aga_reading_font_links.c journal_paper_checks asks for */
const char *journal_test_last_line(void);
const char *journal_test_last_line(void){return last_line;}
void journal_test_fail_size(int size);
void journal_test_fail_size(int size){fail_size=size;}
long journal_test_tables_made(void);
long journal_test_tables_made(void){return reading.made;}
/* READING-FONT-SIZES-75: the reading letters' opens so far (all sizes, or SIZE's); what the next open finds
 * (letters_mode); the bytes held for them; letter C at SIZE while its file is held: its ink box (left from the pen,
 * width, height, top row from the baseline) and advance, 0 when not held or not in it */
int journal_test_letters_opens(int size);
int journal_test_letters_opens(int size){return size?size_opens[size-13]:letters_opens;}
void journal_test_letters_mode(int m);
void journal_test_letters_mode(int m){letters_mode=m;}
long journal_test_letters_bytes(void);
long journal_test_letters_bytes(void){
    int s;long n=0;
    for(s=0;s<READING_LETTER_SIZES;s++)if(letters[s].state>0)n+=letters[s].bytes;
    return n;
}
int journal_test_letter(int size,int c,int *l,int *w,int *h,int *top,int *advance);
int journal_test_letter(int size,int c,int *l,int *w,int *h,int *top,int *advance){
    const byte *m;int s=size-READING_LETTER_FIRST;
    if(s<0 || s>=READING_LETTER_SIZES || letters[s].state<=0 || !(m=letter_in(letters[s].data,c)))return 0;
    *l=(signed char)m[3];*w=m[1];*h=m[2];*top=(signed char)m[4];*advance=m[5];
    return 1;
}
int journal_paper_checks(void (*readout)(int paper_entries));
/* aw_ui_palette (dbg ui palette) with the journal open on its paper: the game palette with the paper's ENTRIES entries
 * and the journal's inks, on the journal's screen, and the paper's line (the look book's MENU-COLOURS-GAME-PALETTE) */
static void paper_readout(int entries){
    char want[64];
    console_log[0]=0;palette_command();
    assert(strstr(console_log,"UI palette: game palette") && strstr(console_log,"the journal's header red"));
    assert(strstr(console_log,"screen: journal"));
    sprintf(want,"with the reading paper's %d entries",entries);assert(strstr(console_log,want));
    sprintf(want,"Reading paper: %d bank entries shown",entries);assert(strstr(console_log,want));
}
static int retired_registered;
void Cvar_RegisterVariable(cvar_t *c) { c->value=atof(c->string); if(!strcmp(c->name,"aw_reading_font_option"))retired_registered++; }
void Cvar_SetValue(char *s,float v) { if(!strcmp(s,reading_font.name))reading_font.value=v; }
void Cvar_Set(char *s,char *v) {}
void Cmd_AddCommand(char *s,void(*f)(void)) { if(!strcmp(s,"aw_reading_font"))reading_cmd=f; }
char *Cmd_Argv(int i) { return i>=0 && i<3?argv_now[i]:""; }
int Cmd_Argc(void) { return argc_now; }
int Q_strcasecmp(char *a,char *b) { return strcasecmp(a,b); }
double AW_SpeechRemaining(void) { return 0; }
int AW_PhotoModeActive(void){return 0;}
int reading_link_spans(int ink,int link);   /* tests/aga_reading_font_links.c */
int journal_heading_checks(const byte *(*ramp)(int paper,int ink),int option);
int journal_link_checks(const byte *(*ramp)(int paper,int ink),int option);
/* the console letters (console.c): the journal's hint line under the pages, as text, by row */
static char console_row[200][41];
int AW_ConsoleCharWidth(void){return 8;}
void AW_ConsoleCharacter(int x,int y,int c){
    if(y>=0 && y<200 && x>=0 && x<320){console_row[y][x/8]=(char)c;console_row[y][40]=0;}
}

/* the journal's colours (aw_worldui.c journal_draw) and the reader's page, at entries of their own; the rest a cube */
enum {PAGE=200,INK,GOLD,LINK,RIGHT_PAGE,HIGHLIGHT,WHITE,BLACK,DARK};
static void palette(void) {
    static const byte named[][3]={{223,207,166},{38,29,20},{103,65,27},{112,126,207},{232,217,180},{203,186,145},
                                  {255,255,255},{0,0,0},{29,23,17}};
    int i;
    for(i=0;i<256;i++){pal[i*3]=(byte)(i%6*51);pal[i*3+1]=(byte)(i/6%6*51);pal[i*3+2]=(byte)(i/36%6*51);}
    for(i=216;i<256;i++)pal[i*3]=pal[i*3+1]=pal[i*3+2]=(byte)((i-216)*255/39);
    for(i=0;i<(int)(sizeof(named)/sizeof(named[0]));i++)memcpy(pal+(PAGE+i)*3,named[i],3);
}
static void screen_clear(void){memset(screen,113,sizeof(screen));}
/* nothing is drawn outside the 320x200 screen: the guard rows and columns keep their 113 */
static void check_edges(void){
    int i;
    for(i=0;i<(int)sizeof(screen);i++)if(i<2*ROW || i>=202*ROW || i%ROW<2 || i%ROW>=322)assert(screen[i]==113);
}
static void lines(int x,int y,int width,int count,int fg,const char *p){
    int i;char line[128];
    for(i=0;*p && i<count;i++){p=AW_UILine(p,width,line,sizeof(line));assert(AW_UIWidth(line)<=width);AW_UIText(x,y+14*i,line,fg);}
}
static const char prose[]="On clear nights the people of the valley heard the bell from the tower. It rang once for a "
    "traveller, twice for a caravan and three times for a storm. That winter it rang a fourth time.";
/* a journal spread and a book page as the engine draws them (one band per ink, so each band has one paper and ink) */
static void spread(void){
    screen_clear();
    AW_UIFill(0,0,320,200,DARK);AW_UIFill(5,5,153,190,PAGE);AW_UIFill(162,5,153,190,RIGHT_PAGE);AW_UIFill(158,5,4,190,DARK);
    AW_UIFill(162,120,153,16,HIGHLIGHT);
    AW_UIBookBegin();
    AW_UIText(14,12,"16 Last Seed",GOLD);
    lines(14,40,132,4,INK,prose);
    AW_UIText(14,110,"Red Mountain",LINK);
    lines(170,26,132,4,INK,prose);
    AW_UIText(170,121,"A chosen topic",INK);
    AW_UITextBox(18,150,120,20,"The Bell at Ghostgate",-1);
    AW_UIBookEnd();
}
static void book_page(void){
    screen_clear();
    AW_UIFill(0,0,320,200,DARK);AW_UIFill(10,10,300,180,WHITE);
    AW_UIBookBegin();AW_UITextBox(18,13,284,20,"The Bell at Ghostgate",BLACK);lines(22,39,274,8,BLACK,prose);
    AW_UITextBox(10,152,300,16,"< 1/3 >",BLACK);AW_UIBookEnd();
}
/* every pixel of the band x..x+w, y..y+h is its paper or an entry of that paper's table for INK */
static int band_in_table(int x,int y,int w,int h,int paper,int ink_index){
    const byte *lut=reading_ramp(paper,ink_index);int i,j,k,shades=0;byte p;
    for(j=y;j<y+h;j++)for(i=x;i<x+w;i++){
        p=screen[(j+2)*ROW+i+2];
        for(k=0;k<16 && lut[k]!=p;k++);
        assert(k<16);
        if(k && k<15)shades++;
    }
    return shades;
}
static void option(int n){Cvar_SetValue(reading_font.name,(float)n);}
/* READING-PAPER-BACKGROUNDS-75: the letters A to Z, 20 pixels apart in two rows, in INK over a page of WHITE and DARK
 * in turn, column by column, drawn in OPTION; every pixel is its column's paper or its own table's entry (option 1:
 * levels 5, 10 and 15 only); returns the edge pixels (not the paper, not the ink) */
static int column_paper(int x){return x&1?DARK:WHITE;}
static int striped_text(int opt){
    int i,j,k,c,edges=0;const byte *lut;byte p;char letter[2]={0,0};
    screen_clear();
    for(j=0;j<200;j++)for(i=0;i<320;i++)screen[(j+2)*ROW+i+2]=(byte)column_paper(i);
    AW_UIBookBegin();
    assert(opt==2?font==reading.font:font!=reading.font);
    for(c=0;c<26;c++){letter[0]=(char)('A'+c);AW_UIText(10+c%13*20,40+c/13*30,letter,INK);}
    AW_UIBookEnd();
    check_edges();
    for(j=20;j<100;j++)for(i=0;i<300;i++){
        p=screen[(j+2)*ROW+i+2];
        if(p==column_paper(i))continue;
        lut=reading_ramp(column_paper(i),INK);
        for(k=1;k<16 && lut[k]!=p;k++);
        assert(k<16);
        if(opt==1)assert(lut[k]==lut[5] || lut[k]==lut[10] || lut[k]==lut[15]);
        if(p!=lut[15])edges++;
    }
    return edges;
}
/* the ink drawn on the screen (not PAGE): its box into the four; 0 when nothing */
static int ink_box(int *left,int *top,int *right,int *bottom){
    int i,j;
    *left=*top=1000;*right=*bottom=-1;
    for(j=0;j<200;j++)for(i=0;i<320;i++)if(screen[(j+2)*ROW+i+2]!=PAGE){
        if(i<*left)*left=i;if(i>*right)*right=i;if(j<*top)*top=j;if(j>*bottom)*bottom=j;
    }
    return *right>=0;
}
/* READING-FONT-SIZES-75: the reading letters at 13, 14 and 15 (ARGV[1]/gfx/reading-letters<size>.awr, made by the
 * converter from the synthetic font for tools/reading_font_aa.py READING_SETS: Cancel and Back at 13, Topics and Quests
 * at 14, A to Z at 15): none without the paper open, outside AW_UIBookBegin / AW_UIBookEnd, in option 1, at 12 or 16,
 * or for a text with a letter its file lacks (then nothing of the text is drawn), and nothing read for them; each
 * size's file read at the first ask for that size, once (not per letter, not per frame), held with the paper and
 * counted in its bytes (the files' lengths exactly), let go at AW_UIPaperClose (0 bytes) and read again, once, at the
 * next opening; each letter's ink exactly its box placed by its left and top from the pen and the baseline, a word's
 * letters by their advances (its pen width their sum, its ink the measure's), every pixel its paper and ink's table
 * with mixed edges, nothing outside the screen; the file's checks; missing: nothing drawn, silently, not asked again
 * before the close; a short read or no memory: one console line, nothing held. Fails on the engine before
 * v0.0.75-dev13 (no AW_UIReadingText: does not build). */
static void letters_checks(void){
    static byte bad[16384];
    static const char *words[3][2]={{"Cancel","Back"},{"Topics","Quests"},{"AW","QZ"}};
    const byte *data,*m;char p[1024],s[2];FILE *f;
    int size,k,n,count,l,w,h,t,a,pen,left,top,right,bottom,files=0,x=100,base=60,said,opens;long before,held;
    for(size=13;size<=15;size++){
        assert(snprintf(p,sizeof(p),"%s/gfx/reading-letters%d.awr",directory,size)<(int)sizeof(p));
        f=fopen(p,"rb");assert(f);assert(!fseek(f,0,SEEK_END));n=(int)ftell(f);fclose(f);
        assert(n>LETTERS_HEAD && n<16384);files+=n;
        printf("reading letters at %d: %d bytes\n",size,n);
    }
    AW_UIBookBegin();assert(!AW_UIReadingMeasure(15,"A",NULL,NULL) && !AW_UIReadingText(15,x,base,"A",INK));
    AW_UIBookEnd();
    assert(!letters_opens);   /* the paper not open */
    AW_UIPaperOpen();before=AW_UIPaperBytes(NULL);
    assert(!AW_UIReadingMeasure(15,"A",NULL,NULL) && !letters_opens);   /* outside a reading screen's drawing */
    option(1);AW_UIBookBegin();assert(!AW_UIReadingMeasure(15,"A",NULL,NULL));AW_UIBookEnd();option(2);
    assert(!letters_opens);
    AW_UIBookBegin();
    assert(!AW_UIReadingMeasure(12,"A",NULL,NULL) && !AW_UIReadingMeasure(16,"A",NULL,NULL) && !letters_opens);
    assert(!AW_UIReadingMeasure(15,"",NULL,NULL) && !AW_UIReadingMeasure(15,NULL,NULL,NULL));
    /* a text with a letter the file lacks: nothing of it, and nothing drawn */
    screen_clear();AW_UIFill(0,0,320,200,PAGE);
    assert(!AW_UIReadingMeasure(15,"Wa",NULL,NULL) && !AW_UIReadingText(15,x,base,"AZ[",INK));
    assert(!AW_UIReadingText(14,x,base,"Topicz",INK) && !AW_UIReadingText(13,x,base,"Cancel ",INK));
    assert(!ink_box(&left,&top,&right,&bottom) && size_opens[2]==1 && size_opens[1]==1 && size_opens[0]==1);
    held=AW_UIPaperBytes(NULL);assert(held-before==files && journal_test_letters_bytes()==files);
    printf("reading letters: %d bytes in all, %ld held with the paper's %ld\n",files,held,before);
    for(size=13;size<=15;size++){
        data=letters_at(size);assert(data);count=data[5];
        /* each letter alone: its ink exactly its box from the pen and the baseline */
        for(k=0;k<count;k++){
            m=data+LETTERS_HEAD+8*k;s[0]=(char)m[0];s[1]=0;
            assert(journal_test_letter(size,m[0],&l,&w,&h,&t,&a));
            screen_clear();AW_UIFill(0,0,320,200,PAGE);
            assert(AW_UIReadingText(size,x,base,s,INK)==a && AW_UIReadingMeasure(size,s,&left,&right)==a);
            assert(left==l && right==w);
            assert(ink_box(&left,&top,&right,&bottom));
            assert(left==x+l && right==x+l+w-1 && top==base+t && bottom==base+t+h-1);
            assert(band_in_table(x+l,base+t,w,h,PAGE,INK)>0);
            check_edges();
        }
        /* the words: the pen width the advances' sum, the ink the measure's */
        for(k=0;k<2;k++){
            const char *c;int ink_l,ink_w;
            for(pen=0,c=words[size-13][k];*c;c++){assert(journal_test_letter(size,*c,&l,&w,&h,&t,&a));pen+=a;}
            screen_clear();AW_UIFill(0,0,320,200,PAGE);
            assert(AW_UIReadingMeasure(size,words[size-13][k],&ink_l,&ink_w)==pen);
            assert(AW_UIReadingText(size,20,base,words[size-13][k],INK)==pen);
            assert(ink_box(&left,&top,&right,&bottom) && left==20+ink_l && right==20+ink_l+ink_w-1);
            check_edges();
        }
        for(k=0;k<count;k++){
            m=data+LETTERS_HEAD+8*k;s[0]=(char)m[0];s[1]=0;
            AW_UIReadingText(size,-5,3,s,INK);AW_UIReadingText(size,315,199,s,INK);AW_UIReadingText(size,150,-3,s,-1);
        }
        check_edges();
        /* the file's checks: the name, the size, the count, the length, the order, a letter's sign and pixels */
        n=letters[size-13].bytes;memcpy(bad,data,(size_t)n);assert(letters_valid(bad,n,size));
        assert(!letters_valid(bad,n,size==15?14:15));
        bad[0]='X';assert(!letters_valid(bad,n,size));bad[0]='A';
        bad[5]--;assert(!letters_valid(bad,n,size));bad[5]++;
        bad[6]=1;assert(!letters_valid(bad,n,size));bad[6]=0;
        assert(!letters_valid(bad,n-1,size) && letters_valid(bad,n,size));
        m=bad+LETTERS_HEAD;
        a=m[0];bad[LETTERS_HEAD]=32;assert(!letters_valid(bad,n,size));
        bad[LETTERS_HEAD]=(byte)m[8];assert(!letters_valid(bad,n,size));bad[LETTERS_HEAD]=(byte)a;
        bad[LETTERS_HEAD+8*(count-1)+6]=bad[LETTERS_HEAD+8*(count-1)+7]=255;assert(!letters_valid(bad,n,size));
    }
    assert(letters_opens==3);
    AW_UIBookEnd();
    AW_UIPaperClose();assert(!AW_UIPaperBytes(NULL) && !journal_test_letters_bytes() && !letters[2].data);
    AW_UIPaperOpen();AW_UIBookBegin();
    assert(AW_UIReadingMeasure(15,"A",NULL,NULL) && letters_opens==4 && AW_UIReadingMeasure(15,"Z",NULL,NULL));
    assert(AW_UIReadingMeasure(14,"Quests",NULL,NULL) && letters_opens==5 && AW_UIReadingMeasure(15,"Q",NULL,NULL));
    assert(letters_opens==5);
    AW_UIBookEnd();AW_UIPaperClose();assert(!AW_UIPaperBytes(NULL));
    /* missing, a short read, no memory */
    for(k=1;k<=3;k++){
        letters_mode=k;said=warnings;opens=letters_opens;
        AW_UIPaperOpen();before=AW_UIPaperBytes(NULL);AW_UIBookBegin();
        screen_clear();AW_UIFill(0,0,320,200,PAGE);
        assert(!AW_UIReadingMeasure(15,"A",NULL,NULL) && !AW_UIReadingText(15,x,base,"B",INK));
        assert(!AW_UIReadingMeasure(15,"C",NULL,NULL) && !ink_box(&left,&top,&right,&bottom));
        fail_size=-1;
        AW_UIBookEnd();
        assert(letters_opens==opens+1 && AW_UIPaperBytes(NULL)==before);
        assert(warnings==said+(k>1));
        if(k==2)assert(strstr(last_line,"Reading letters at 15 unreadable"));
        if(k==3)assert(strstr(last_line,"Reading letters at 15: no memory"));
        AW_UIPaperClose();assert(!AW_UIPaperBytes(NULL));
    }
    letters_mode=0;
}
static void fallback_case(void){
    static byte one[sizeof(screen)],two[sizeof(screen)];int i;
    AW_UIInit();
    assert(reading_font.value==2);
    for(i=0;i<3;i++){AW_UIBookBegin();assert(font==book_font || font==paper_font);assert(!reading.font);AW_UIBookEnd();}
    assert(awp_opens==1);
    assert(warnings==(!strcmp(mode,"missing")?0:1));
    if(!strcmp(mode,"allocation"))assert(strstr(last_line,"no memory"));
    else if(strcmp(mode,"missing"))assert(strstr(last_line,"unreadable"));
    spread();memcpy(two,screen,sizeof(screen));option(1);spread();memcpy(one,screen,sizeof(screen));
    assert(!memcmp(one,two,sizeof(screen)));   /* option 2 chosen, not usable: exactly option 1 */
    check_edges();
}
static void valid_case(void){
    static byte one[sizeof(screen)],two[sizeof(screen)],again[sizeof(screen)];
    const byte *base;int i,k,l1,t1,r1,b1,l2,t2,r2,b2,count;char wrapped[128],line[128],text[2];
    AW_UIInit();
    assert(reading_font.value==2);   /* option 2 by default */
    /* READ-FONT-OLD-HIDDEN-CONSOLE-ONLY-75: the choice is this session's, never saved; the name an earlier build saved
     * it under is registered (its configuration line loads without an error) and read by nothing */
    assert(!reading_font.archive && !strcmp(reading_font.name,"aw_reading_font_session"));
    assert(retired_registered==1 && !reading_font_retired.archive && reading_font_retired.value==2);
    /* the small UI (character screens, menus) never takes the reading fonts */
    AW_UISmallBegin();assert(font==book_font);AW_UISmallEnd();assert(!awp_opens);
    AW_UIBookBegin();
    assert(reading.font && font==reading.font && awp_opens==1);
    base=reading.base;assert(base==(paper_font?paper_font:book_font));
    assert(AW_UIHeight()==14 && layout_font()==base);
    for(i=0;i<256;i++)assert(font[14+8*i]==base[14+8*i]);   /* every advance option 1's */
    assert(AW_UIWidth("A\2link\3!")==AW_UIWidth("Alink!"));
    AW_UILine(prose,132,wrapped,sizeof(wrapped));
    text_bounds("The Bell at Ghostgate",&l2,&t2,&r2,&b2);
    AW_UIBookEnd();assert(font==font_storage);
    /* a configuration saved by an earlier build with the old font (aw_reading_font_option "1") still draws option 2 */
    reading_font_retired.value=1;AW_UIBookBegin();assert(font==reading.font);AW_UIBookEnd();reading_font_retired.value=2;
    option(1);AW_UIBookBegin();assert(font==base);AW_UILine(prose,132,line,sizeof(line));
    text_bounds("The Bell at Ghostgate",&l1,&t1,&r1,&b1);AW_UIBookEnd();option(2);
    assert(!strcmp(line,wrapped));                                  /* the same wrapping */
    assert(l1==l2 && t1==t2 && r1==r2 && b1==b2);                   /* centred lines placed alike */
    /* option 1 chosen draws what option 1 drew; option 2 differs and comes back the same */
    spread();memcpy(two,screen,sizeof(screen));check_edges();
    option(1);spread();memcpy(one,screen,sizeof(screen));
    assert(memcmp(one,two,sizeof(screen)));
    option(2);spread();assert(!memcmp(two,screen,sizeof(screen)));
    option(1);spread();assert(!memcmp(one,screen,sizeof(screen)));option(2);
    book_page();memcpy(again,screen,sizeof(screen));check_edges();
    /* every drawn pixel is in the table of its paper and ink, and the tables give more than the ink alone */
    spread();
    assert(band_in_table(14,12,132,14,PAGE,GOLD)>0);
    assert(band_in_table(14,40,132,56,PAGE,INK)>0);
    assert(band_in_table(14,110,132,14,PAGE,LINK)>0);
    assert(band_in_table(170,26,132,56,RIGHT_PAGE,INK)>0);
    assert(band_in_table(170,121,132,14,HIGHLIGHT,INK)>0);
    memcpy(screen,again,sizeof(screen));
    assert(band_in_table(22,39,274,112,WHITE,BLACK)>0);
    /* the tables: paper first, ink last, the palette's nearest to each mix between (AW_UIColor), one per pair */
    {
        static const int pairs[][2]={{PAGE,INK},{PAGE,GOLD},{PAGE,LINK},{WHITE,BLACK},{RIGHT_PAGE,INK},{HIGHLIGHT,INK}};
        const byte *lut,*p,*q;int rgb[3],c;
        /* the drawing made one table per page colour and ink, never one on a letter's own pixels: every glyph
         * reaches two pixels into the next and every third one row over the line above (the fixture font) */
        count=reading.count;
        for(i=0;i<count;i++){
            c=reading.pair[i].bg;
            assert(c==PAGE || c==RIGHT_PAGE || c==HIGHLIGHT || c==WHITE || c==DARK);
        }
        for(i=0;i<(int)(sizeof(pairs)/sizeof(pairs[0]));i++){
            lut=reading_ramp(pairs[i][0],pairs[i][1]);
            assert(lut[0]==pairs[i][0] && lut[15]==pairs[i][1]);
            p=pal+3*pairs[i][0];q=pal+3*pairs[i][1];
            for(k=1;k<15;k++){
                for(c=0;c<3;c++)rgb[c]=((15-k)*p[c]+k*q[c]+7)/15;
                assert(lut[k]==AW_UIColor(rgb[0],rgb[1],rgb[2]));
            }
            assert(reading_ramp(pairs[i][0],pairs[i][1])==lut);   /* kept */
        }
        assert(reading.count==count);                             /* each made once, by the drawing */
        /* READING-PAPER-BACKGROUNDS-75: a pixel: on the table's paper, that table's level; on this ink's own mix
         * (a letter reaching into the one before it) composited, never lighter; on another paper, its own table */
        {
            const byte *last=reading_ramp(PAGE,INK),*right=reading_ramp(RIGHT_PAGE,INK);byte px;
            lut=last;
            px=PAGE;reading_put(&px,6,INK,&last);assert(px==lut[6] && last==lut);
            px=lut[15];reading_put(&px,3,INK,&last);assert(px==lut[15] && last==lut);            /* ink stays ink */
            px=lut[10];reading_put(&px,10,INK,&last);assert(px==lut[13] && last==lut);  /* 15-(5*5+7)/15 */
            px=RIGHT_PAGE;reading_put(&px,6,INK,&last);assert(px==right[6] && last==right);
            last=lut;px=RIGHT_PAGE;reading_put(&px,6,GOLD,&last);assert(px==reading_ramp(RIGHT_PAGE,GOLD)[6]);
        }
        /* READING_PAIRS (64 since READING-PAPER-BACKGROUNDS-75 D2: the journal on the original's book asks for about
         * 40) kept: one more pair takes the oldest place */
        for(i=0;i<READING_PAIRS;i++)reading_ramp(i,BLACK);
        assert(reading.count==READING_PAIRS && READING_PAIRS==64);
    }
    /* READING-PAPER-BACKGROUNDS-75: each pixel mixes toward the paper under it, in both options: letters apart (no
     * pixel of one under another) over a page of two papers in turn, column by column, every pixel the paper of its
     * column or its own table's entry; option 1's edges its table's levels 5 and 10 (they were two fixed greys).
     * Fails on the engine before v0.0.75-dev13 (one table a glyph, from the paper under its first inked pixel;
     * option 1's greys on every paper). */
    assert(striped_text(2)>0);option(1);assert(striped_text(1)>0);option(2);
    /* a palette change empties the tables (the outside review's check) */
    AW_UIBookBegin();AW_UIBookEnd();
    pal[6]^=31;AW_UIBookBegin();assert(!memcmp(reading.palette,pal,768) && !reading.count);AW_UIBookEnd();pal[6]^=31;
    /* clipping: every glyph at the screen's corners writes nothing outside it (the outside review's check) */
    AW_UIBookBegin();text[1]=0;
    for(i=0;i<256;i++){text[0]=(char)i;AW_UIText(-2,-2,text,INK);AW_UIText(318,197,text,INK);AW_UIText(150,-9,text,-1);}
    check_edges();
    /* the journal's link parser and click boxes with option 2 drawing (aw_worldui.c linked_line) */
    assert(reading_link_spans(INK,LINK)==AW_UIWidth("Red Mountain"));
    AW_UIBookEnd();
    /* JOURNAL-LOOK-NOT-ORIGINAL-75: the journal as journal_draw draws it, in both reading fonts */
    assert(journal_heading_checks(reading_ramp,2)>0);
    option(1);assert(journal_heading_checks(reading_ramp,1)>0);option(2);
    /* step 2: the dated journal's links, at rest, under the pointer and held down, over a line break */
    assert(journal_link_checks(reading_ramp,2)==2);
    option(1);assert(journal_link_checks(reading_ramp,1)==2);option(2);
    /* READING-FONT-SIZES-75: the reading letters at 13 to 15 */
    letters_checks();
    /* READING-PAPER-BACKGROUNDS-75 D2: the journal on the original's book (the case's reading/ fixture), its word
     * pictures, its palette and its readout, the memory, and the plain pages without memory for the art; v5's index */
    assert(journal_paper_checks(paper_readout));
    /* the console command: the choice, then which font is drawn */
    assert(reading_cmd);argc_now=1;reading_cmd();assert(strstr(last_line,"Reading font: option 2 (gfx/reading12.awp,"));
    argc_now=2;argv_now[1]="1";reading_cmd();
    assert(reading_font.value==1 && !strcmp(last_line,"Reading font: option 1 (this session only)\n"));
    AW_UIBookBegin();assert(font==base);AW_UIBookEnd();
    argv_now[1]="2";reading_cmd();assert(reading_font.value==2 && strstr(last_line,"option 2 (gfx/reading12.awp"));
    argv_now[1]="7";reading_cmd();assert(reading_font.value==2);argc_now=1;
    assert(awp_opens==1 && font==font_storage);
    free(reading.font);
}
/* JOURNAL-INDEX-LETTERS-OVERLAP-75: "centred1" / "centred2" draw each line of ARGV[1]/centred.txt (x y w h text, as
 * the journal centred them: tests/aga_worldui_test.c journal_index_centred) alone, by AW_UITextCentred in the reading
 * font's option 1 or 2, black on white over a grey palette (every coverage level its own grey), and write the inked
 * pixels' bounds after it (x y w h left top right bottom text, ARGV[1]/centred_outN.txt; -1 none) for
 * tests/test_journal_index_font.py, which gives the fixture the game's own font */
static void centred_case(int opt){
    FILE *in,*out;char p[1024],text[64];int x,y,w,h,i,j,left,top,right,bottom;
    for(i=0;i<256;i++)memset(pal+3*i,i,3);
    AW_UIInit();option(opt);
    assert(snprintf(p,sizeof(p),"%s/centred.txt",directory)<(int)sizeof(p));in=fopen(p,"r");assert(in);
    assert(snprintf(p,sizeof(p),"%s/centred_out%d.txt",directory,opt)<(int)sizeof(p));out=fopen(p,"w");assert(out);
    while(fscanf(in,"%d %d %d %d %63[^\n]",&x,&y,&w,&h,text)==5){
        screen_clear();AW_UIFill(0,0,320,200,255);
        AW_UIBookBegin();
        assert(opt==2?reading.font && font==reading.font:font!=reading.font);   /* the option asked for draws */
        AW_UITextCentred(x,y,w,h,text,0);
        AW_UIBookEnd();
        check_edges();
        left=top=1000;right=bottom=-1;
        for(j=0;j<200;j++)for(i=0;i<320;i++)if(screen[(j+2)*ROW+i+2]!=255){
            if(i<left)left=i;
            if(i>right)right=i;
            if(j<top)top=j;
            if(j>bottom)bottom=j;
        }
        if(right<0)left=top=-1;
        fprintf(out,"%d %d %d %d %d %d %d %d %s\n",x,y,w,h,left,top,right,bottom,text);
    }
    assert(feof(in));fclose(in);assert(!fclose(out));
}
int main(int argc,char **argv) {
    assert(argc==3);directory=argv[1];mode=argv[2];
    if(!strcmp(mode,"centred1") || !strcmp(mode,"centred2")){
        vid.width=320;vid.height=200;vid.rowbytes=ROW;vid.buffer=screen+2*ROW+2;
        centred_case(mode[7]-'0');return 0;
    }
    palette();
    vid.width=320;vid.height=200;vid.rowbytes=ROW;vid.buffer=screen+2*ROW+2;
    if(!strcmp(mode,"valid"))valid_case();else fallback_case();
    return 0;
}
