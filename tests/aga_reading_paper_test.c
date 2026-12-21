/* SPDX-License-Identifier: GPL-2.0-or-later
 * READING-PAPER-BACKGROUNDS-75: the reading screens' paper (aw_ui.c AW_UIPaper*), drawn by the real renderer on the
 * fixture files tests/test_aga_native_source.py writes into ARGV[1] (reading/paper-bank.txt, reading/spread.awi,
 * reading/btn_prev.awi, a bad reading/btn_next.awi, gfx/cursor.awc and gfx/ui.awu). ARGV[2] is the case:
 *   valid               the bank shown exactly (bank, inks, every other entry the palette in use, the palette in use
 *                       never written); AW_UIColor and the kept picks never a bank entry while it is shown (but one
 *                       showing the colour asked exactly: 252, the pressed link colour) and the bank's again after;
 *                       the cursor and the window frame drawn with no pixel on a bank entry or an
 *                       ink, each pixel's shown colour within the nearest pick's distance of its own colour, and as
 *                       before when no screen is open; the reading font's tables judged in the shown palette; the
 *                       page art and the word pictures drawn and clipped, a bad picture refused once; the bytes held
 *                       (the bank and its remap, the pictures as read) and 0 after close
 *   missing             no paper in the image: nothing shown or held, silently
 *   bad-ink / bad-range / bad-value / bad-dup / bad-junk / bad-long / bad-empty: the bank refused with one console
 *                       line, nothing held, no art drawn (its colours are the bank's)
 *   allocation          no memory for the bank: one console line, nothing held, the screen as before
 *   picture-allocation  the bank shown, no memory for the 64,008-byte page art: one console line, the caller's flat
 *                       page (AW_UIPaperArt 0), the small word picture still drawn */
#include "aw_ui.c"
#include <assert.h>
#include <strings.h>

viddef_t vid; refdef_t r_refdef; keydest_t key_dest; double realtime, host_frametime=.02;
client_static_t cls; server_t sv; server_static_t svs; int scr_copyeverything;
static byte pal[768], glyph_sheet[16384], frame[64004];
byte *host_basepal=pal, *draw_chars=glyph_sheet;
static const char *directory,*mode;
static int warnings,fail_from=-1;
static char last_line[256];
void *__real_malloc(size_t size);
void *__wrap_malloc(size_t size) { return fail_from>=0 && (long)size>=fail_from?NULL:__real_malloc(size); }
int COM_FOpenFile(char *name,FILE **f) {
    char p[1024]; int n;
    assert(snprintf(p,sizeof(p),"%s/%s",directory,name)<(int)sizeof(p));
    *f=fopen(p,"rb"); if(!*f)return -1;
    assert(!fseek(*f,0,SEEK_END)); n=ftell(*f); rewind(*f); return n;
}
void Con_Printf(char *fmt,...) { va_list a; va_start(a,fmt); vsnprintf(last_line,sizeof(last_line),fmt,a); va_end(a); warnings++; }
void Cvar_RegisterVariable(cvar_t *c) { c->value=atof(c->string); }
void Cvar_SetValue(char *s,float v) {}
void Cvar_Set(char *s,char *v) {}
void Cmd_AddCommand(char *s,void(*f)(void)) {}
char *Cmd_Argv(int i) { return ""; }
int Cmd_Argc(void) { return 0; }
int Q_strcasecmp(char *a,char *b) { return strcasecmp(a,b); }
double AW_SpeechRemaining(void) { return 0; }
int AW_PhotoModeActive(void){return 0;}

/* the fixture's bank (tests/test_aga_native_source.py writes the same): the k-th entry of 225-253 that is not a window
 * ink shown as 240-k, 220-k, 180-k, but 252 (the last) the journal's pressed link colour 112,126,207 (PAPER_FIXED) */
static int bank_index[PAPER_BANK_MAX],bank_count;
static void bank_rgb(int k,byte *rgb){
    if(k==25){rgb[0]=112;rgb[1]=126;rgb[2]=207;return;}
    rgb[0]=(byte)(240-k);rgb[1]=(byte)(220-k);rgb[2]=(byte)(180-k);
}
static int in_fixture_bank(int i){int k;for(k=0;k<bank_count;k++)if(bank_index[k]==i)return 1;return 0;}
/* the bank entry showing exactly RGB, else -1 */
static int fixture_exact(const byte *rgb){byte b[3];int k;for(k=0;k<bank_count;k++){bank_rgb(k,b);if(!memcmp(b,rgb,3))return bank_index[k];}return -1;}
static const unsigned long inks[3]={0x990000UL,0x253170UL,0x3a4dafUL};
/* the palette in use: a colour cube and greys below the bank, the bank's own colours a salmon run (227 the interface's
 * text gold, 223,199,144: its pick before a screen shows the paper; 233, in the cursor and the frame, exactly the colour
 * the bank's 225 shows, 240,220,180: drawn as the nearest entry outside the bank all the same) */
static void palette(void) {
    int i;
    for(i=0;i<256;i++){pal[i*3]=(byte)(i%6*51);pal[i*3+1]=(byte)(i/6%6*51);pal[i*3+2]=(byte)(i/36%6*51);}
    for(i=216;i<225;i++)pal[i*3]=pal[i*3+1]=pal[i*3+2]=(byte)((i-215)*25);
    for(i=225;i<254;i++){pal[i*3]=(byte)(200+(i-225));pal[i*3+1]=150;pal[i*3+2]=120;}
    pal[227*3]=223;pal[227*3+1]=199;pal[227*3+2]=144;
    pal[233*3]=240;pal[233*3+1]=220;pal[233*3+2]=180;
    pal[254*3]=238;pal[254*3+1]=221;pal[254*3+2]=170;pal[255*3]=pal[255*3+1]=pal[255*3+2]=255;
    for(i=225,bank_count=0;i<254;i++)if(i!=236 && i!=240 && i!=253)bank_index[bank_count++]=i;
}
static long d2(const byte *a,const byte *b){long r=a[0]-b[0],g=a[1]-b[1],l=a[2]-b[2];return r*r+g*g+l*l;}
/* the nearest distance of RGB to an entry the interface may pick while the paper shows: not the bank, not an ink */
static long nearest_usable(const byte *rgb){
    long best=0x7fffffffL,d;int i;
    for(i=0;i<256;i++){if(i>=225 && i<=253)continue;d=d2(pal+3*i,rgb);if(d<best)best=d;}
    return best;
}
static int pixel(int x,int y){return vid.buffer[y*vid.rowbytes+x];}
static void screen_clear(int c){memset(frame,137,sizeof(frame));memset(vid.buffer,c,320*200);}
/* every pixel drawn over the fill C in the box: on no bank entry nor ink, its shown colour (SHOWN) within the nearest
 * pick's distance of the colour of the art entry it was drawn for (SOURCE gives it); returns the pixels checked */
static int art_checked(int x,int y,int w,int h,int c,const byte *shown,const byte *(*source)(int x,int y)){
    int i,j,n=0,p;const byte *src;
    for(j=y;j<y+h;j++)for(i=x;i<x+w;i++){
        if((p=pixel(i,j))==c)continue;
        src=source(i,j);if(!src)continue;
        assert(p<225 || p>253);
        if(*src>=225 && *src<=253){assert(d2(shown+3*p,pal+3**src)==nearest_usable(pal+3**src));}
        else assert(p==*src);
        n++;
    }
    return n;
}
static int cursor_x=100,cursor_y=60,frame_x=40,frame_y=30;
static const byte *cursor_source(int x,int y){
    x-=cursor_x;y-=cursor_y;
    return x>=0 && x<16 && y>=0 && y<16 && cursor_art[8+y*16+x]!=255?cursor_art+8+y*16+x:NULL;
}
/* the frame's tiles (AW_UIFrame 40,30, 40 x 24): the corners 4 x 4 from 0,0 20,0 0,20 20,20, the edges tiled */
static const byte *frame_source(int x,int y){
    int fx=x-frame_x,fy=y-frame_y,sx,sy;
    if(fx<0 || fx>=40 || fy<0 || fy>=24)return NULL;
    sx=fx<4?fx:fx>=36?20+fx-36:4+(fx-4)%16;
    sy=fy<4?fy:fy>=20?20+fy-20:4+(fy-4)%16;
    if(fx>=4 && fx<36 && fy>=4 && fy<20)return NULL;
    return skin+8+sy*64+sx;
}
static void draw_art(void){AW_UICursor(cursor_x,cursor_y);AW_UIFrame(frame_x,frame_y,40,24);}
/* nothing shown or held: the palette hook's NULL, the bank's entries the interface's, the art drawn as it is */
static void nothing_shown(void){
    byte out[768];long peak;int i;
    assert(!AW_UIPaperPaletteInto(out,inks,3));
    assert(AW_UIPaperBytes(&peak)==0);
    assert(AW_UIColor(223,199,144)==227 && ink[2]==227);
    assert(AW_UIColor(112,126,207)<216);   /* the pressed link colour: the palette in use's nearest */
    assert(!AW_UIPaperArt("spread",0,0) && !AW_UIPaperButton("prev",0,0,0,NULL,NULL));
    screen_clear(77);draw_art();
    for(i=0;i<320*200;i++)assert(vid.buffer[i]==77 || cursor_source(i%320,i/320) || frame_source(i%320,i/320));
    assert(pixel(cursor_x,cursor_y)==227 && pixel(frame_x,frame_y)==243);
}
int main(int argc,char **argv) {
    byte shown[768],before[768],rgb[3],table_paper;long peak,bytes;int i,j,k,w,h,c,n;const byte *lut;
    assert(argc==3); directory=argv[1]; mode=argv[2];
    palette(); memcpy(before,pal,sizeof(before));
    vid.width=320;vid.height=200;vid.rowbytes=320;vid.buffer=frame+2;
    AW_UIInit();initialize();assert(skin_ready && AW_UICursorAvailable());
    warnings=0;nothing_shown();
    if(!strcmp(mode,"allocation"))fail_from=0;
    if(!strcmp(mode,"picture-allocation"))fail_from=4096;
    if(strcmp(mode,"valid") && strcmp(mode,"picture-allocation")){
        assert(!AW_UIPaperOpen());
        assert(warnings==(strcmp(mode,"missing")?1:0));
        if(!strcmp(mode,"allocation"))assert(strstr(last_line,"no memory"));
        else if(warnings)assert(strstr(last_line,"paper-bank.txt unreadable"));
        assert(!AW_UIPaperOpen() && warnings==(strcmp(mode,"missing")?1:0));   /* tried once while open */
        fail_from=-1;nothing_shown();AW_UIPaperClose();nothing_shown();
        assert(!memcmp(pal,before,sizeof(pal)));
        return 0;
    }
    assert(AW_UIPaperOpen() && AW_UIPaperOpen() && !warnings);
    /* condition 1: the bank and the inks shown exactly; every other entry the palette in use, which is never written */
    assert(AW_UIPaperPaletteInto(shown,inks,3)==shown);
    for(i=0;i<256;i++){
        k=-1;for(j=0;j<bank_count;j++)if(bank_index[j]==i)k=j;
        if(k>=0){bank_rgb(k,rgb);assert(!memcmp(shown+3*i,rgb,3));}
        else if(i==240)assert(shown[720]==0x99 && !shown[721] && !shown[722]);
        else if(i==236)assert(shown[708]==0x25 && shown[709]==0x31 && shown[710]==0x70);
        else if(i==253)assert(shown[759]==0x3a && shown[760]==0x4d && shown[761]==0xaf);
        else assert(!memcmp(shown+3*i,pal+3*i,3));
    }
    assert(!memcmp(pal,before,sizeof(pal)));
    /* no pick lands on the bank while it is shown but where the bank shows exactly the colour asked: the palette's own
     * colours, the bank's shown and its own colours, the pressed link colour and one off it */
    for(i=0;i<256;i++){
        c=AW_UIColor(pal[i*3],pal[i*3+1],pal[i*3+2]);k=fixture_exact(pal+3*i);
        if(k>=0)assert(c==k);else assert(!in_fixture_bank(c) && AW_UIColorUsable(c));
        c=AW_UIColor(shown[i*3],shown[i*3+1],shown[i*3+2]);k=fixture_exact(shown+3*i);
        if(k>=0)assert(c==k);else assert(!in_fixture_bank(c));
    }
    assert(fixture_exact(pal+3*233)==225 && AW_UIColor(240,220,180)==225);
    assert(AW_UIColor(112,126,207)==252 && !in_fixture_bank(AW_UIColor(112,126,206)) && !in_fixture_bank(AW_UIColor(113,126,207)));
    for(k=0;k<bank_count;k++)assert(!AW_UIColorUsable(bank_index[k]));
    assert(!in_fixture_bank(ink[2]) && !in_fixture_bank(black) && !in_fixture_bank(muted));
    assert(d2(pal+3*ink[2],pal+3*227)>0);
    /* the cursor and the frame: no pixel in a paper colour, each within the nearest pick of its own colour */
    screen_clear(77);draw_art();
    n=art_checked(cursor_x,cursor_y,16,16,77,shown,cursor_source);assert(n==16*16-16);
    n=art_checked(frame_x,frame_y,40,24,77,shown,frame_source);assert(n==40*24-32*16);
    for(i=0;i<320*200;i++)assert(vid.buffer[i]==77 || cursor_source(i%320,i/320) || frame_source(i%320,i/320));
    /* condition 2: the reading font's tables are made from the shown palette (the bank's paper colours), every level
     * the shown palette's nearest pick (ramps and inks skipped, the bank taken) to its mix of paper and ink */
    AW_UIBookBegin();
    assert(!memcmp(reading.palette,shown+0,3*225) && !memcmp(reading.palette+3*225,shown+3*225,3*11));
    for(k=0;k<bank_count;k++)assert(!memcmp(reading.palette+3*bank_index[k],shown+3*bank_index[k],3));
    table_paper=(byte)bank_index[3];lut=reading_ramp(table_paper,ink[2]);
    assert(lut[0]==table_paper && lut[15]==ink[2]);
    for(i=1;i<15;i++){
        long best=0x7fffffffL,d;int want=0,m;byte mix[3];
        for(m=0;m<3;m++)mix[m]=(byte)(((15-i)*shown[3*table_paper+m]+i*shown[3*ink[2]+m]+7)/15);
        for(j=0;j<256;j++){if(j==236 || j==240 || j==253)continue;d=d2(shown+3*j,mix);if(d<best){best=d;want=j;}}
        assert(lut[i]==want);
    }
    assert(in_fixture_bank(lut[1]));   /* next to the paper the level is a paper colour, not a salmon */
    AW_UIBookEnd();
    /* the page art and the word pictures */
    screen_clear(77);
    if(!strcmp(mode,"picture-allocation")){
        assert(!AW_UIPaperArt("spread",0,0) && warnings==1 && strstr(last_line,"no memory for reading/spread.awi"));
        assert(!AW_UIPaperArt("spread",0,0) && warnings==1);
        for(i=0;i<320*200;i++)assert(vid.buffer[i]==77);
    }else{
        assert(AW_UIPaperArt("spread",0,0));
        for(j=0;j<200;j++)for(i=0;i<320;i++)assert(pixel(i,j)==bank_index[(i+j)%bank_count]);
        screen_clear(77);assert(AW_UIPaperArt("spread",-5,190));
        for(j=0;j<200;j++)for(i=0;i<320;i++)assert(pixel(i,j)==(j>=190 && i<315?bank_index[(i+5+j-190)%bank_count]:77));
        assert(frame[0]==137 && frame[1]==137 && frame[64002]==137 && frame[64003]==137);
    }
    screen_clear(77);w=h=0;
    assert(AW_UIPaperButton("prev",-1,0,0,&w,&h) && w==10 && h==4);
    for(i=0;i<320*200;i++)assert(vid.buffer[i]==77);
    assert(AW_UIPaperButton("prev",1,100,50,NULL,NULL));
    for(j=48;j<56;j++)for(i=98;i<112;i++)
        assert(pixel(i,j)==(j>=50 && j<54 && i>100 && i<110?bank_index[1+(i-101)%3]:77));
    assert(AW_UIPaperButton("prev",2,316,198,NULL,NULL) && pixel(317,198)==bank_index[2] && pixel(317,199)==bank_index[2]);
    k=warnings;   /* a page asked as a word, a word as a page, a word not in the image: nothing, silently */
    assert(!AW_UIPaperButton("spread",0,0,0,NULL,NULL) && !AW_UIPaperArt("prev",0,0) && !AW_UIPaperButton("take",0,0,0,NULL,NULL));
    assert(warnings==k);
    assert(!AW_UIPaperButton("next",0,0,0,NULL,NULL) && warnings==k+1 && strstr(last_line,"btn_next.awi unreadable"));
    assert(!AW_UIPaperButton("next",0,0,0,NULL,NULL) && warnings==k+1);
    /* the bytes: the bank with its remap, then each picture as read (the bad one held while it was read, then freed);
     * 0 after close, the screen as before */
    bytes=AW_UIPaperBytes(&peak);
    assert(bytes==(long)sizeof(paper_bank_t)+8+10*12+(strcmp(mode,"valid")?0:8+320*200) && peak==bytes+8+10*10);
    printf("reading paper: %ld bytes held at most (the bank and remap %ld)\n",peak,(long)sizeof(paper_bank_t));
    fail_from=-1;
    AW_UIPaperClose();
    assert(AW_UIPaperBytes(NULL)==0);
    nothing_shown();
    assert(!memcmp(pal,before,sizeof(pal)));
    /* opened again: read again (each picture tried once per screen) */
    assert(AW_UIPaperOpen() && AW_UIPaperArt("spread",0,0));
    AW_UIPaperClose();assert(AW_UIPaperBytes(NULL)==0);
    return 0;
}
