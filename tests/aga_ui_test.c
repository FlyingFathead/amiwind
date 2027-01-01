/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quakedef.h"
#include "aw_character.h"
#include "aw_inventory.h"
#include "aw_story.h"
aw_character_t aw_character;
#include <assert.h>
#include <stdarg.h>
#include <sys/stat.h>
#include <unistd.h>
viddef_t vid;refdef_t r_refdef;keydest_t key_dest;double realtime;double host_frametime=.02;
client_static_t cls;server_t sv;server_static_t svs;int scr_copyeverything;
byte pal[768],glyphs[16384],frame[64004];byte *host_basepal=pal,*draw_chars=glyphs;
int AW_UIColorUsable(int i);   /* aw_ui.c, declared there and by its callers (MENU-PALETTE-RED-CAST-68) */
/* DIALOGUE-HOVER-COLOURS-MISSING-73: the window inks (aw_ui.c) and the dialogue's golds (aw_dial_links.h); the hook is
 * aw_dialwin.c dialogue_palette's: the inks' palette while a conversation shows, NULL otherwise */
#include "aw_dial_links.h"
int AW_UIInk(int k);
byte *AW_UIInkPalette(const unsigned long *rgb,int n);
extern byte *(*aw_dialogue_palette)(void);
static int dialogue_open;static const unsigned long *dialogue_golds;
static byte *test_dialogue_palette(void){return dialogue_open?AW_UIInkPalette(dialogue_golds,AW_DIAL_INKS):NULL;}
/* READING-PAPER-BACKGROUNDS-75 (D3): the book and scroll reader's palette hook (aw_reader.c reader_palette: its paper's
 * palette while a text is open, NULL otherwise) */
extern byte *(*aw_reader_palette)(void);
/* MULTIPLAYER-ARENA-DUEL-76: the Duel page's palette hook and the pointer in the picture's colours (aw_arena_page.c) */
extern byte *(*aw_picture_palette)(void);byte *AW_UIBlackPalette(void);
int AW_UICursorColours(byte *used);int AW_UICursorMapped(int x,int y,const byte *remap);
static byte *picture_shown;
static byte *test_picture_palette(void){return picture_shown;}
static byte *reader_shown;
static byte *test_reader_palette(void){return reader_shown;}
const char *AW_UIGameText(const char *key,const char *fallback,char *out,int size);   /* aw_ui.c (PAUSE-MENU-CONTINUE-CONFIRM-68) */
void AW_UIGameTexts(const char *const keys[],const char *const fallbacks[],char *out,int stride,int count);
static char *directory;
static int hud_tracking,hud_allocations,file_reads;
void *__real_malloc(size_t size);
void *__wrap_malloc(size_t size){if(hud_tracking)hud_allocations++;return __real_malloc(size);}
static void item_u32(byte *p,unsigned n){int i;for(i=0;i<4;i++)p[i]=(n>>(8*i))&255;}
static void item_float(byte *p,float f){unsigned bits;memcpy(&bits,&f,4);item_u32(p,bits);}
static void item_row(FILE *f,const char *id,int shield){
    byte row[512];memset(row,0,sizeof(row));
    strcpy((char *)row,id);strcpy((char *)row+64,id);
    item_u32(row+160,shield?AW_INV_ARMOUR:AW_INV_WEAPON);
    item_u32(row+164,shield?8:1);item_float(row+172,12);
    item_u32(row+176,1U<<(shield?AW_SLOT_LEFT:AW_SLOT_RIGHT));item_u32(row+180,7);
    strcpy((char *)row+184,"progs/inv/fixture.mdl");
    item_u32(row+440,shield?0:2);item_u32(row+444,26);
    item_float(row+472,shield?0:1);item_float(row+476,shield?0:1.35f);
    item_float(row+480,shield?300:900);item_float(row+484,shield?15:0);
    item_u32(row+488,shield?2:0);item_u32(row+492,shield?30:0);
    assert(fwrite(row,1,sizeof(row),f)==sizeof(row));
}
static void hud_box(byte *out,int x){
    int y;for(y=0;y<24;y++)memcpy(out+y*24,vid.buffer+(174+y)*vid.rowbytes+x,24);
}

static int guard_state;static int test_guard(void){return guard_state;}
static cvar_t *loading_parameter,*region_parameter,*delay_parameter,*hud_parameter,*cursor_parameter;
static cvar_t *click_parameter;int AW_UIClickSound(void);   /* aw_ui.c (UI-CLICK-SOUND-TOGGLE-73) */
static double loading_clock;
double Sys_FloatTime(void){return loading_clock;}
static int queued_prison;
static int hud_debug;
int AW_DebugTestInputActive(void){return hud_debug;}
void AW_CharacterReset(void){}
void AW_OpeningDockStatus(void){}
int AW_OpeningDockRouteArg(const char *word){return 0;}   /* PIER-GUARD-POST-STUCK-67 */
void AW_SaveReset(void){}
void IN_AWClearButtons(void){}
int AW_MusicStartTrack(int track){assert(track==4);return 1;}
void AW_MusicHold(void){}
void Cbuf_AddText(char *text){assert(!strcmp(text,"map prison\n"));queued_prison=1;}
int COM_FOpenFile(char *name,FILE **f){char p[1024];int n;file_reads++;sprintf(p,"%s/%s",directory,name);*f=fopen(p,"rb");if(!*f)return -1;fseek(*f,0,SEEK_END);n=ftell(*f);rewind(*f);return n;}
/* LOADING-PROGRESS-BAR-73: the loading bar's console lines are kept to be read (the last one and their count) */
static char last_line[256];static int log_lines;
void Con_Printf(char *fmt,...){va_list a;va_start(a,fmt);vsnprintf(last_line,sizeof(last_line),fmt,a);va_end(a);
 if(!strncmp(last_line,"Loading step: ",14) || !strncmp(last_line,"Loading bar: ",13))log_lines++;}
void CDAudio_Update(void){}
void S_ExtraUpdate(void){}
static cvar_t *bar_parameter;
static int debug_hud,movie_active;
int AW_DebugOverlaysEnabled(void){return debug_hud;}   /* aw_hud.c: dbg hud on */
int AW_MovieActive(void){return movie_active;}
void AW_UILoadingBox(int top,int *x,int *y,int *w,int *h);   /* aw_ui.c, declared there and here */
void AW_LoadBarWork(const char *phase,int work);
void AW_LoadBarCount(long done,long total);
int AW_LoadBarDue(void);
void AW_LoadBarDrawn(double seconds);
void Cvar_RegisterVariable(cvar_t *c){c->value=atof(c->string);if(!strcmp(c->name,"aw_loading_style"))loading_parameter=c;else if(!strcmp(c->name,"aw_region_loading"))region_parameter=c;else if(!strcmp(c->name,"aw_region_loading_delay"))delay_parameter=c;else if(!strcmp(c->name,"aw_ui_hud"))hud_parameter=c;else if(!strcmp(c->name,"aw_cursor_type"))cursor_parameter=c;else if(!strcmp(c->name,"aw_loading_bar"))bar_parameter=c;else if(!strcmp(c->name,"aw_menu_click_sound"))click_parameter=c;}
int AW_LoadingScreen(void){return 1;}
int AW_MenuFrontEnd(void){return 0;}
void Cvar_SetValue(char *s,float v){if(region_parameter && !strcmp(s,region_parameter->name))region_parameter->value=v;
 if(cursor_parameter && !strcmp(s,cursor_parameter->name))cursor_parameter->value=v;}
/* CURSOR-MW-58: Morrowind's pointer from gfx/cursor.awc (AWC1: width, height, the tip, then indices, 255 clear).
 * art: 1 a valid file (4x3, tip at 1,0), 0 none in the image, -1 a corrupt one (tip outside the art). Without a
 * usable file, or with aw_cursor_type 1, AW_UICursor draws nothing and returns 0: the window draws AmiWind's cursor. */
static void check_cursor(int art){
 static const byte pixels[12]={255,7,255,255, 7,7,7,255, 255,255,255,9};
 byte file[8+12];char path[160];FILE *f;int i;
 memcpy(file,"AWC1",4);file[4]=4;file[5]=3;file[6]=art<0?4:1;file[7]=0;memcpy(file+8,pixels,12);
 sprintf(path,"%s/gfx/cursor.awc",directory);
 if(art){f=fopen(path,"wb");assert(f);assert(fwrite(file,1,sizeof(file),f)==sizeof(file));fclose(f);}
 assert(cursor_parameter && cursor_parameter->archive && !strcmp(cursor_parameter->string,"2"));
 assert(cursor_parameter->value==2 && AW_UICursorType()==2);
 /* the menus' click sound (UI-CLICK-SOUND-TOGGLE-73): saved, on when no options file sets it, off at 0 */
 assert(click_parameter && click_parameter->archive && !strcmp(click_parameter->string,"1") && AW_UIClickSound());
 click_parameter->value=0;assert(!AW_UIClickSound());click_parameter->value=1;assert(AW_UIClickSound());
 memset(frame,137,sizeof(frame));
 if(art>0){
  assert(AW_UICursorAvailable() && AW_UICursor(50,60));
  /* the tip (1,0) lands on the pointer; clear pixels keep what was under them */
  assert(vid.buffer[60*320+50]==7 && vid.buffer[60*320+49]==137 && vid.buffer[60*320+51]==137);
  assert(vid.buffer[61*320+49]==7 && vid.buffer[61*320+51]==7 && vid.buffer[61*320+52]==137);
  assert(vid.buffer[62*320+52]==9 && vid.buffer[62*320+49]==137);
  /* at the screen's edges the art is clipped, nothing outside the frame is written */
  assert(AW_UICursor(319,199) && AW_UICursor(0,0) && AW_UICursor(-5,-5) && AW_UICursor(400,300));
  assert(vid.buffer[199*320+319]==7 && frame[0]==137 && frame[1]==137 && frame[64002]==137 && frame[64003]==137);
  /* the colours the art uses, 7 and 9 and not the clear 255, and the same art through a table of them */
  {byte used[256],table[256];
   memset(used,0,sizeof(used));assert(AW_UICursorColours(used));
   for(i=0;i<256;i++){assert(used[i]==(i==7 || i==9));table[i]=(byte)(i==7?201:i==9?202:0);}
   memset(frame,137,sizeof(frame));assert(AW_UICursorMapped(50,60,table));
   assert(vid.buffer[60*320+50]==201 && vid.buffer[60*320+49]==137 && vid.buffer[62*320+52]==202 && vid.buffer[62*320+49]==137);
   memset(frame,137,sizeof(frame));assert(AW_UICursorMapped(50,60,NULL) && vid.buffer[60*320+50]==7);}
 }else{
  {byte used[256];memset(used,0,sizeof(used));assert(!AW_UICursorColours(used));for(i=0;i<256;i++)assert(!used[i]);
   assert(!AW_UICursorMapped(50,60,used));}
  assert(!AW_UICursorAvailable() && !AW_UICursor(50,60));
  for(i=0;i<(int)sizeof(frame);i++)assert(frame[i]==137);
 }
 /* aw_cursor_type 1: AmiWind's cursor; the setting is saved (archive) and anything else reads as Morrowind's (2) */
 AW_UICursorTypeSet(1);assert(cursor_parameter->value==1 && AW_UICursorType()==1);
 memset(frame,137,sizeof(frame));assert(!AW_UICursor(50,60));
 for(i=0;i<(int)sizeof(frame);i++)assert(frame[i]==137);
 AW_UICursorTypeSet(7);assert(cursor_parameter->value==2 && AW_UICursorType()==2);
 cursor_parameter->value=0;assert(AW_UICursorType()==2);cursor_parameter->value=2;
 assert(!AW_UICursor(50,60)==(art<=0));
 if(art)unlink(path);
}
void Cmd_AddCommand(char *s,void(*f)(void)){}
char *Cmd_Argv(int i){return "";}
int Cmd_Argc(void){return 0;}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
/* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: aw_scene.c's travel box, up while the test says so */
static int travel_up;int AW_TravelBoxUp(void){return travel_up;}
static void check_hud_bars(int health,int magicka,int fatigue) {
 int row,x,n,expected[3];expected[0]=health;expected[1]=magicka;expected[2]=fatigue;
 memset(vid.buffer,137,64000);AW_UIHud();
 for(row=0;row<3;row++){
  n=0;for(x=10;x<81;x++)if(vid.buffer[(176+row*8)*320+x]!=0)n++;
  assert(n==expected[row]);
 }
}
/* LOADING-PROGRESS-BAR-73: the pixels of COLOUR on N pixels of the screen from ROW + X0 */
static int bar_pixels(int row,int x0,int n,int colour){int i,k=0;for(i=0;i<n;i++)if(vid.buffer[row+x0+i]==colour)k++;return k;}
/* LOADING-BAR-GOLD-NOT-PINK-73: measure the painted track, its two end caps included, against the box's DRAWN inner
 * border on every row of the bar: from each outer edge of the box in, the frame art runs up to the first pixel of the
 * box's black; the black between that border and the bar is the same number of pixels on the left and the right (the
 * maintainer asked that the bar be equidistant from both sides), and the bar starts 8 pixels in from the box's outer
 * edge (the shaded gold's layout: a 4-pixel frame and 4 of black with the original's frame art). The gaps are
 * returned through LEFT and RIGHT (NULL: not wanted). */
static void bar_gaps(int top,int *left,int *right){
 int x,y,w,h,i,j,first,last,inner_l,inner_r,dark=AW_UIColor(0,0,0);byte *row;
 AW_UILoadingBox(top,&x,&y,&w,&h);
 assert(x==(320-w)/2);
 for(j=0;j<5;j++){
  row=vid.buffer+(y+AW_UIHeight()+7+j)*vid.rowbytes+x;
  for(inner_l=0;inner_l<w && row[inner_l]!=dark;inner_l++){}
  for(inner_r=w-1;inner_r>=0 && row[inner_r]!=dark;inner_r--){}
  assert(inner_l>0 && inner_l<w/2 && inner_r<w-1 && inner_r>w/2);   /* a frame drawn on both sides */
  first=w;last=-1;
  for(i=inner_l;i<=inner_r;i++)if(row[i]!=dark){if(first==w)first=i;last=i;}
  assert(first-inner_l>=1 && first-inner_l==inner_r-last);
  assert(first==8 && w-1-last==8 && last-first+1==w-16);
  if(left)*left=first-inner_l;
  if(right)*right=inner_r-last;
 }
}
static void check_bar_insets(int top){bar_gaps(top,NULL,NULL);}
/* the bar's six colours: label, border, empty, highlight, body, shadow (B, shaded gold) */
static const byte bar_want[6][3]={
 {229,208,154},{143,119,71},{25,23,17},{233,206,135},{198,160,82},{152,117,53}
};
/* LOADING-BAR-GOLD-NOT-PINK-73: every pixel of the bar as SHOWN through the palette SHOWN (the colours on the screen,
 * never what AW_UIColor answers): the border all round, the three fill rows highlight, body and shadow over the same
 * length, the empty track after it; and the word's full-coverage pixels in the label gold. Returns the fill length. */
static int check_bar_rgb(int top,const byte *shown){
 int x,y,w,h,i,j,k,n,fill=-1,found=0;byte *row;
 AW_UILoadingBox(top,&x,&y,&w,&h);
 row=vid.buffer+(y+AW_UIHeight()+9)*vid.rowbytes+x+9;
 for(n=0;n<w-18 && !memcmp(shown+3*row[n],bar_want[4],3);n++){}
 fill=n;assert(fill>0);
 for(j=0;j<5;j++){
  row=vid.buffer+(y+AW_UIHeight()+7+j)*vid.rowbytes+x+8;
  for(i=0;i<w-16;i++){
   k=(!j || j==4 || !i || i==w-17)?1:(i<=fill?j+2:2);
   assert(!memcmp(shown+3*row[i],bar_want[k],3));
  }
 }
 for(j=4;j<AW_UIHeight()+6;j++)for(i=4;i<w-4;i++){
  n=vid.buffer[(y+j)*vid.rowbytes+x+i];
  if(!memcmp(shown+3*n,bar_want[0],3))found=1;
 }
 assert(found);
 return fill;
}
/* 1 when screen pixel I lies inside the loading box TOP */
static int in_box(int top,int i){
 int x,y,w,h;AW_UILoadingBox(top,&x,&y,&w,&h);
 return i%320>=x && i%320<x+w && i/320>=y && i/320<y+h;
}
/* test_loading_shaded_gold.py supplies two different real converter packets.
 * Read through the palette the engine shows. Checking AW_UIColor against
 * itself would let a salmon fill pass. No game data in this test. */
/* aw_ui.c, asked by view.c V_UpdatePalette; the weak stand-in (nothing written) only links an engine without it, so
 * this test also runs, and fails, on the engine before the shaded gold */
__attribute__((weak)) int AW_UIHeldInks(byte *pal,const byte *gamma){(void)pal;(void)gamma;return 0;}
static void check_loading_gold(void){
 int i,j,x,y,w,h,pass,first=-1,fill;byte *shown,*row,saved[768],held[768];
 for(i=0;i<256;i++)memset(pal+3*i,i,3);
 pal[233*3]=214;pal[233*3+1]=154;pal[233*3+2]=123; /* the old status-bar salmon */
 memcpy(saved,pal,768);memset(glyphs,255,sizeof(glyphs));
 vid.width=320;vid.height=200;vid.rowbytes=320;vid.buffer=frame+2;
 AW_UIInit();
 for(pass=0;pass<2;pass++){
  debug_hud=pass;
  AW_SetNextLoadingStyle(AW_LOADING_NORMAL);AW_BeginLoadingStyle();
  AW_LoadBarWork("server: settle frame 1",0);AW_LoadBarWork("server: settle frame 2",0);
  AW_UILoading();shown=AW_UIMenuPalette();assert(shown && shown!=pal);
  AW_UILoadingBox(0,&x,&y,&w,&h);
  assert(x==70 && w==180 && y+h==190 && h==AW_UIHeight()+17+pass*14);
  check_bar_insets(0);
  assert(check_bar_rgb(0,shown)==126);
  row=vid.buffer+(y+AW_UIHeight()+9)*320+x+8;
  if(!pass)first=row[1];else assert(row[1]!=first);   /* the two pictures give the body different entries */
  assert(!memcmp(pal,saved,768));AW_EndLoadingStyle();
 }
 /* A region crossing's black: the game palette (here a grey ramp and the old salmon, no gold in it) is shown with the
  * bar's six colours written into entries nothing else on that screen uses; the game palette itself is untouched */
 for(pass=0;pass<2;pass++){
  debug_hud=pass;memset(vid.buffer,42,64000);loading_clock=500;
  AW_SetNextLoadingStyle(AW_LOADING_BLANK);AW_SetNextLoadingDelay();AW_BeginLoadingStyle();
  AW_LoadBarWork("server: settle frame 1",0);AW_LoadBarWork("server: settle frame 2",0);
  loading_clock=503;assert(AW_LoadingDelayExpired());AW_UILoading();
  shown=AW_UIMenuPalette();assert(shown && shown!=pal && !memcmp(pal,saved,768));
  check_bar_insets(1);AW_UILoadingBox(1,&x,&y,&w,&h);assert(y==6 && w==(pass?180:120));
  fill=check_bar_rgb(1,shown);assert(fill>0);
  /* outside the box the screen is black, and only the bar's entries differ from the game palette */
  for(i=0;i<64000;i++)if(!in_box(1,i))assert(!memcmp(shown+3*vid.buffer[i],"\0\0\0",3));
  for(j=0,i=0;i<256;i++)if(memcmp(shown+3*i,pal+3*i,3))j++;
  assert(j>=3 && j<=6);
  AW_EndLoadingStyle();
 }
 /* A held view (a frozen crossing): the frame keeps the palette it was shown in (view.c copies the last shown palette
  * and asks AW_UIHeldInks); the bar's colours go only into entries the frame does not use. This frame uses window ink
  * 240 and UI bank entry 252, so neither may take a colour. The target map changing host_basepal during the load does
  * not move the bar's picks. */
 for(pass=0;pass<2;pass++){
  debug_hud=pass;
  for(i=0;i<64000;i++)vid.buffer[i]=(byte)(1+i%200);
  vid.buffer[199*320]=240;vid.buffer[199*320+1]=252;
  AW_SetNextLoadingStyle(AW_LOADING_FROZEN);AW_BeginLoadingStyle();
  memset(pal+147*3,0,3);
  AW_LoadBarWork("server: settle frame 1",0);AW_LoadBarWork("server: settle frame 2",0);
  AW_UILoading();assert(!AW_UIMenuPalette());check_bar_insets(1);
  AW_UILoadingBox(1,&x,&y,&w,&h);
  assert(y==6 && w==(pass?180:120));
  memcpy(held,saved,768);assert(AW_UIHeldInks(held,NULL)==6);
  fill=check_bar_rgb(1,held);assert(fill>0);
  /* every pixel of the held frame outside the box keeps its colour (240 and 252 among them) */
  for(i=0;i<64000;i++)if(!in_box(1,i))assert(!memcmp(held+3*vid.buffer[i],saved+3*vid.buffer[i],3));
  assert(vid.buffer[199*320]==240 && vid.buffer[199*320+1]==252 && !pal[147*3]);
  AW_EndLoadingStyle();memcpy(pal,saved,768);
  assert(!AW_UIHeldInks(held,NULL));   /* no hold: nothing written */
 }
 /* a held frame that uses every entry: nothing is written into it (its colours stay), the bar keeps its nearest picks */
 for(i=0;i<64000;i++)vid.buffer[i]=(byte)i;
 AW_SetNextLoadingStyle(AW_LOADING_FROZEN);AW_BeginLoadingStyle();
 AW_UILoading();memcpy(held,saved,768);assert(!AW_UIHeldInks(held,NULL) && !memcmp(held,saved,768));
 AW_EndLoadingStyle();debug_hud=0;
}
int main(int argc,char **argv){
 byte raw[2057],before[3];const char *p;char line[9],temporary[]="aw-ui-XXXXXX",path[128];int i;FILE *f;
 if(argc==3 && !strcmp(argv[1],"loading-gold")){directory=argv[2];check_loading_gold();return 0;}
 directory=argc>1?argv[1]:".";
 memset(raw,0,sizeof(raw));memcpy(raw,"AWF1",4);raw[4]=16;raw[5]=18;raw[6]=1;
 assert(AW_UIValidateFont(raw,sizeof(raw)));raw[8+2]=32;raw[8+3]=32;assert(!AW_UIValidateFont(raw,sizeof(raw)));
 raw[8+2]=raw[8+3]=0;raw[8+6]=255;assert(!AW_UIValidateFont(raw,sizeof(raw)));
 /* Three coverage levels expose gold fringes around explicitly black text. */
 assert(mkdtemp(temporary));directory=temporary;
 sprintf(path,"%s/gfx",directory);assert(!mkdir(path,0700));
 memset(raw,0,sizeof(raw));memcpy(raw,"AWF1",4);raw[4]=14;raw[5]=16;raw[6]=1;
 raw[8+'A'*8+2]=3;raw[8+'A'*8+3]=1;raw[8+'A'*8+6]=3;raw[2056]=0x6c;
 /* Visible masks for the actual Guard/name rendering controls. */
 {const char *letters="GuardTarget";const char *c;
  for(c=letters;*c;c++){raw[8+(unsigned char)*c*8+2]=1;
   raw[8+(unsigned char)*c*8+3]=1;raw[8+(unsigned char)*c*8+6]=4;}}

 sprintf(path,"%s/gfx/magic14.awf",directory);f=fopen(path,"wb");assert(f);assert(fwrite(raw,1,sizeof(raw),f)==sizeof(raw));fclose(f);
 raw[4]=12;raw[5]=14;
 sprintf(path,"%s/gfx/book12.awf",directory);f=fopen(path,"wb");assert(f);assert(fwrite(raw,1,sizeof(raw),f)==sizeof(raw));fclose(f);
 /* MENU-PALETTE-RED-CAST-68: the UI's colour picks skip the textures' ice ramp while the palette holds it: white asks
  * for 255,255,255 and gets the scene palette's cream at 254, not the ramp's cool white at 104 (v0.0.68-dev7 drew the
  * inventory's burden and armour lines there); a book's grey keeps its warm grey, not the ramp's grey at 189. An entry
  * whose colour is not the ramp's is picked as before; the console's background colour skips the same entries. */
 {
  byte saved[768];
  memcpy(saved,pal,sizeof(saved));memset(pal,0,sizeof(pal));
  pal[254*3]=238;pal[254*3+1]=221;pal[254*3+2]=170;   /* the cream entry (tools/prepare_quake.py scene_palette) */
  pal[104*3]=228;pal[104*3+1]=230;pal[104*3+2]=235;   /* the ramp's cool white (config/scene-palette-ramp.json) */
  pal[189*3]=166;pal[189*3+1]=172;pal[189*3+2]=179;   /* the ramp's grey */
  pal[2*3]=189;pal[2*3+1]=178;pal[2*3+2]=153;         /* the warm grey a book's grey ink took before the ramp */
  assert(AW_UIColor(255,255,255)==254 && AW_UIColor(170,170,170)==2);
  assert(!AW_UIColorUsable(104) && !AW_UIColorUsable(189) && AW_UIColorUsable(254) && AW_UIColorUsable(2));
  pal[104*3+2]=234;                                   /* no longer the ramp's colour there: picked as any entry */
  assert(AW_UIColor(255,255,255)==104 && AW_UIColorUsable(104) && !AW_UIColorUsable(189));
  /* HEART-CHAMBER-COLOURS-TURN-BROWN-72: the dark red ramp written after it is skipped the same way: a dark red asked
   * for keeps the warm entry it had before the ramp, not the ramp's red at 164 */
  pal[164*3]=47;pal[164*3+1]=3;pal[164*3+2]=3;        /* the red ramp's (config/scene-palette-red-ramp.json) */
  pal[3*3]=60;pal[3*3+1]=20;pal[3*3+2]=10;            /* a warm entry */
  assert(AW_UIColor(47,3,3)==3 && !AW_UIColorUsable(164) && AW_UIColorUsable(3));
  pal[164*3+1]=4;                                     /* not the ramp's colour there: picked as any entry */
  assert(AW_UIColor(47,3,3)==164 && AW_UIColorUsable(164));
  memcpy(pal,saved,sizeof(saved));assert(AW_UIColorUsable(104) && AW_UIColorUsable(189));
 }
 /* DIALOGUE-HOVER-COLOURS-MISSING-73: the dialogue's gold topic rows checked as they REACH THE SCREEN, after the
  * palette mapping, not as constants. The fixture palette has what the shipped one has (measured on the v0.0.73 image):
  * no entry near the unlit gold 202,165,96 (its nearest a status-bar salmon 214,154,123 at 233) or the held gold
  * 243,237,221, the hover cream 238,221,170 at 254, and the bars' green 99,139,43 at 240 and dark yellow 57,44,0 at 253.
  * v0.0.73-dev11 drew each state in AW_UIColor's pick: unlit came out salmon, held the same cream as the hover. Now each
  * state is a window ink and the window's palette (what AW_UIMenuPalette hands view.c while the conversation shows)
  * holds the gold there; nothing else drawn picks an ink; and here the cream is taken out too, so the hover gold is
  * exact on a palette without it. */
 {
  static const unsigned long golds[AW_DIAL_INKS]={AW_DIAL_GOLD_UNLIT,AW_DIAL_GOLD_OVER,AW_DIAL_GOLD_PRESSED};
  static const int want[AW_DIAL_INKS][3]={{202,165,96},{238,221,170},{243,237,221}};
  byte saved[768],*shown;int k,j,e,c,ink[AW_DIAL_INKS];
  memcpy(saved,pal,sizeof(saved));
  for(k=0;k<256;k++){pal[k*3]=(byte)(k/4);pal[k*3+1]=(byte)(k/8);pal[k*3+2]=(byte)(k/16);}   /* dark ramp, far from gold */
  pal[233*3]=214;pal[233*3+1]=154;pal[233*3+2]=123;   /* the status-bar salmon, the nearest entry to the unlit gold */
  pal[254*3]=238;pal[254*3+1]=221;pal[254*3+2]=170;   /* the hover cream */
  pal[240*3]=99;pal[240*3+1]=139;pal[240*3+2]=43;     /* the green bar's bottom row */
  pal[253*3]=57;pal[253*3+1]=44;pal[253*3+2]=0;       /* the yellow bar's bottom row */
  pal[236*3]=111;pal[236*3+1]=158;pal[236*3+2]=100;   /* a bar green no UI art draws */
  /* why a pick cannot do it: the old way's colours */
  c=AW_UIColor(202,165,96);assert(c==233);
  c=AW_UIColor(243,237,221);assert(c==254 && pal[c*3+2]!=221);
  /* the three inks: three different entries, none of them a pick the UI can make */
  for(k=0;k<AW_DIAL_INKS;k++){
   ink[k]=AW_UIInk(k);assert(ink[k]>=225 && ink[k]<=253);assert(!AW_UIColorUsable(ink[k]));
   for(j=0;j<k;j++)assert(ink[j]!=ink[k]);
  }
  assert(AW_UIInk(-1)==-1 && AW_UIInk(AW_DIAL_INKS)==-1);
  assert(AW_UIColor(99,139,43)!=240 && AW_UIColor(57,44,0)!=253 && AW_UIColor(111,158,100)!=236);   /* their own colours */
  /* the screen while the conversation shows: what view.c is handed (AW_UIMenuPalette) holds each gold at its ink */
  aw_dialogue_palette=test_dialogue_palette;dialogue_open=1;dialogue_golds=golds;
  shown=AW_UIMenuPalette();assert(shown && shown!=host_basepal);
  for(k=0;k<AW_DIAL_INKS;k++){
   e=ink[k];
   assert(shown[e*3]==want[k][0] && shown[e*3+1]==want[k][1] && shown[e*3+2]==want[k][2]);
  }
  /* lighter at each step, one gold hue (red over green over blue) */
  for(k=1;k<AW_DIAL_INKS;k++)
   assert(shown[ink[k]*3]+shown[ink[k]*3+1]+shown[ink[k]*3+2]>shown[ink[k-1]*3]+shown[ink[k-1]*3+1]+shown[ink[k-1]*3+2]);
  for(k=0;k<AW_DIAL_INKS;k++)assert(shown[ink[k]*3]>=shown[ink[k]*3+1] && shown[ink[k]*3+1]>=shown[ink[k]*3+2]);
  /* every other entry is the game palette's own, so nothing else on the screen changes colour */
  for(k=0;k<256;k++){
   for(j=0;j<AW_DIAL_INKS && ink[j]!=k;j++);
   if(j==AW_DIAL_INKS)assert(!memcmp(shown+k*3,pal+k*3,3));
  }
  /* on a palette without the hover cream the hover gold is still exact (the v0.0.73 release drew it in the pick) */
  pal[254*3]=200;pal[254*3+1]=200;pal[254*3+2]=200;
  shown=AW_UIMenuPalette();e=ink[AW_DIAL_INK_OVER];
  assert(shown[e*3]==238 && shown[e*3+1]==221 && shown[e*3+2]==170);
  assert(AW_UIColor(238,221,170)!=e);
  /* the conversation closed (or the Enchanting window over it, whose icons use those entries): not the inks' palette */
  dialogue_open=0;assert(AW_UIMenuPalette()!=shown);
  /* READING-PAPER-BACKGROUNDS-75 (D3): the reader's palette, asked before the dialogue's (up to v0.0.75-dev12 nothing
   * asked the reader, so its paper would have shown the status bar's colours): while a text is open it is the screen's;
   * closed, the next hook's (the conversation's here) */
  {static byte reader_palette[768];
   dialogue_open=1;aw_reader_palette=test_reader_palette;reader_shown=reader_palette;
   assert(AW_UIMenuPalette()==reader_palette);
   reader_shown=NULL;shown=AW_UIMenuPalette();assert(shown && shown!=reader_palette);
   e=ink[AW_DIAL_INK_OVER];assert(shown[e*3]==238 && shown[e*3+1]==221 && shown[e*3+2]==170);
   aw_reader_palette=NULL;dialogue_open=0;}
  /* the Duel page's: its picture's while it is shown, black for the frame between, and nothing of it else */
  {static byte picture_palette[768];byte *none=AW_UIMenuPalette();
   aw_picture_palette=test_picture_palette;picture_shown=NULL;assert(AW_UIMenuPalette()==none);
   picture_shown=picture_palette;assert(AW_UIMenuPalette()==picture_palette);
   picture_shown=AW_UIBlackPalette();assert(AW_UIMenuPalette()==picture_shown);for(k=0;k<768;k++)assert(!picture_shown[k]);
   picture_shown=NULL;assert(AW_UIMenuPalette()==none);aw_picture_palette=NULL;}
  aw_dialogue_palette=NULL;dialogue_golds=NULL;
  memcpy(pal,saved,sizeof(saved));
 }
 /* PAUSE-MENU-CONTINUE-CONFIRM-68: the game's own texts from view/settings.txt ('NAME VALUE' lines, a newline written as
  * \n, as tools/prepare_player_view.py writes them): no file or no line gives the fallback, an empty value too; a key is
  * matched whole, never as a prefix of a longer one; a long text is cut at the buffer. */
 {
  char out[96],small[8];
  assert(!strcmp(AW_UIGameText("sMessage5","the fallback",out,sizeof(out)),"the fallback"));   /* no file yet */
  sprintf(path,"%s/view",directory);assert(!mkdir(path,0700));
  sprintf(path,"%s/view/settings.txt",directory);f=fopen(path,"wb");assert(f);
  fputs("AWVS1\nfVanityDelay 30\nsMessage5 Quit your game?\\nUnsaved progress is lost.\nsYes Ja\nsNo \n",f);fclose(f);
  assert(!strcmp(AW_UIGameText("sMessage5","x",out,sizeof(out)),"Quit your game?\nUnsaved progress is lost."));
  assert(!strcmp(AW_UIGameText("sYes","Yes",out,sizeof(out)),"Ja"));
  assert(!strcmp(AW_UIGameText("sNo","No",out,sizeof(out)),"No"));
  assert(!strcmp(AW_UIGameText("sMessage","none",out,sizeof(out)),"none"));
  assert(!strcmp(AW_UIGameText("sMessage5","x",small,sizeof(small)),"Quit yo"));
  {   /* the same for a menu's set of keys, in one pass over the file */
   static const char *const keys[3]={"sYes","sNo","sMessage5"},*const words[3]={"Yes","No","fallback"};
   char outs[3][48];
   AW_UIGameTexts(keys,words,outs[0],(int)sizeof(outs[0]),3);
   assert(!strcmp(outs[0],"Ja") && !strcmp(outs[1],"No") && !strcmp(outs[2],"Quit your game?\nUnsaved progress is lost."));
  }
 }
 for(i=0;i<256;i++)pal[i*3]=pal[i*3+1]=pal[i*3+2]=i;
 memset(frame,137,sizeof(frame));vid.width=320;vid.height=200;vid.rowbytes=320;vid.buffer=frame+2;
 AW_UIInit();AW_UIBox(-12,-12,80,80);AW_UIBox(300,190,80,80);
 /* UI-INVENTORY-HEADING-CENTRE-42: a title centred by its painted rows has equal space above and
  * below in its band (the fixture glyphs paint one row), and is centred across the band. */
 {
  int x,y,top=-1,bottom=-1,left=-1,right=-1,c=AW_UIColor(223,199,144);(void)c;
  memset(frame,0,sizeof(frame));AW_UITextCentred(6,6,308,12,"Guard",c);
  for(y=6;y<18;y++)for(x=6;x<314;x++)if(vid.buffer[y*vid.rowbytes+x]){
   if(top<0)top=y;
   bottom=y;if(left<0 || x<left)left=x;if(x>right)right=x;}
  assert(top>=0 && (top-6)-(17-bottom)>=-1 && (top-6)-(17-bottom)<=1);
  assert((left-6)-(313-right)>=-1 && (left-6)-(313-right)<=1);
  memset(frame,137,sizeof(frame));
 }
 /* Real HUD pixels: full non-100 stats, independent fractions, live health,
  * invalid maxima, damage and overheal must not alter character state. */
 {
  client_t local;edict_t player;aw_character_t saved;
  memset(&local,0,sizeof(local));memset(&player,0,sizeof(player));
  cls.state=ca_connected;aw_character.valid=1;
  aw_character.current[0]=aw_character.maximum[0]=55;
  aw_character.current[1]=aw_character.maximum[1]=40;
  aw_character.current[2]=aw_character.maximum[2]=180;
  check_hud_bars(71,71,71);
  aw_character.current[0]=27.5;aw_character.current[1]=10;aw_character.current[2]=90;
  check_hud_bars(35,17,35);
  sv.active=true;svs.maxclients=1;svs.clients=&local;local.edict=&player;
  player.v.health=55;saved=aw_character;check_hud_bars(71,17,35);
  assert(!memcmp(&saved,&aw_character,sizeof(saved)));
  player.v.health=0;check_hud_bars(0,17,35);
  player.v.health=100;check_hud_bars(71,17,35);
  aw_character.maximum[0]=0;aw_character.maximum[1]=-1;aw_character.maximum[2]=NAN;
  check_hud_bars(0,0,0);
  aw_character.valid=0;sv.active=false;check_hud_bars(71,71,71);
  svs.clients=NULL;cls.state=ca_disconnected;
 }
 /* Original opening channels: compare actual pixels, including clearing a
  * formerly visible rail and preserving game state when toggling manual HUD. */
 {
  int stage,channel,x,y,painted;aw_state_t unchanged;
  const int left[3]={8,88,116},width[3]={75,24,24},bit[3]={1,2,4};
  cls.state=ca_connected;r_refdef.vrect.height=172;r_refdef.vrect.width=320;
  AW_StoryReset(1);
  for(stage=AW_STAGE_SHIP;stage<=AW_STAGE_PAPERS;stage++){
   aw_story.stage=stage;unchanged=aw_state;memset(vid.buffer,137,64000);AW_UIHud();
   for(channel=0;channel<3;channel++){
    painted=0;for(y=174;y<198;y++)for(x=left[channel];x<left[channel]+width[channel];x++)
     if(vid.buffer[y*320+x])painted++;
    assert((painted>0)==(stage==AW_STAGE_PAPERS && channel==0));
   }
   assert(!memcmp(&unchanged,&aw_state,sizeof(unchanged)));
  }
  assert(AW_StoryPapersRead());assert(AW_StoryHudChannels()==(AW_HUD_STATS|AW_HUD_WEAPON));
  for(stage=0;stage<3;stage++){
   int mask=stage==2?AW_HUD_ALL:AW_HUD_STATS|AW_HUD_WEAPON;
   if(stage==1){assert(AW_ItemAdd(&aw_state,"chargen statssheet",1));assert(AW_StoryTransition(AW_STAGE_COURTYARD));}
   if(stage==2){assert(AW_CourtyardTakeRing());assert(AW_ItemAdd(&aw_state,"ring_keley",-1));}
   AW_UIHud();
   for(channel=0;channel<3;channel++){
    painted=0;for(y=174;y<198;y++)for(x=left[channel];x<left[channel]+width[channel];x++)if(vid.buffer[y*320+x])painted++;
    assert((painted>0)==((mask&bit[channel])!=0));
   }
  }
  unchanged=aw_state;hud_parameter->value=0;AW_UIHud();
  for(y=174;y<198;y++)for(x=8;x<140;x++)assert(vid.buffer[y*320+x]==0);
  assert(!memcmp(&unchanged,&aw_state,sizeof(unchanged)));
  hud_parameter->value=1;AW_UIHud();assert(vid.buffer[174*320+88]!=0);
  AW_StoryReset(1);AW_UIHud();for(y=174;y<198;y++)for(x=8;x<140;x++)assert(vid.buffer[y*320+x]==0);
  hud_debug=1;AW_UIHud();assert(vid.buffer[174*320+88]!=0);hud_debug=0;
  /* TRAVEL-MENU-NO-MOUSE-HUD-BEHIND-73: under the travel box the strip under the view is painted black and nothing of
   * the HUD is drawn on it (the bars, the boxes); with the box gone they are again. Fails on the code before: the bars
   * were drawn behind the box's list. */
  hud_debug=1;travel_up=1;memset(vid.buffer,137,64000);AW_UIHud();
  for(y=172;y<200;y++)for(x=0;x<320;x++)assert(vid.buffer[y*320+x]==0);
  for(x=0;x<320;x++)assert(vid.buffer[171*320+x]==137);   /* the view above it untouched */
  travel_up=0;AW_UIHud();assert(vid.buffer[174*320+88]!=0);hud_debug=0;
  AW_StoryReset(0);memset(&r_refdef.vrect,0,sizeof(r_refdef.vrect));cls.state=ca_disconnected;
 }
 /* Guard is painted at the lower right under the viewport, never over the world or the crosshair.
  * Compare real pixels while the guard callback/state toggles; target-name drawing stays alive. */
 {
  static byte unguarded[64000];int x,y,painted=0,changed=0;
  cls.state=ca_connected;r_refdef.vrect.x=r_refdef.vrect.y=0;
  r_refdef.vrect.width=320;r_refdef.vrect.height=172;
  aw_combat_guard_marker=test_guard;guard_state=0;
  memset(vid.buffer,137,64000);AW_UIHud();memcpy(unguarded,vid.buffer,64000);
  guard_state=1;memset(vid.buffer,137,64000);AW_UIHud();
  assert(guard_state==1 && aw_combat_guard_marker());
  for(y=0;y<200;y++)for(x=0;x<320;x++)if(vid.buffer[y*320+x]!=unguarded[y*320+x]){
    assert(x>=200 && y>=172);changed++;   /* only the strip's lower right */
  }
  assert(changed>0);
  for(y=50;y<120;y++)for(x=100;x<220;x++)assert(vid.buffer[y*320+x]==137);
  AW_UITargetName("Target");
  for(y=0;y<25;y++)for(x=200;x<320;x++)if(vid.buffer[y*320+x]!=137)painted++;
  assert(painted>0); /* Ordinary target labels retain their original location. */
  aw_combat_guard_marker=NULL;guard_state=0;
  memset(&r_refdef.vrect,0,sizeof(r_refdef.vrect));cls.state=ca_disconnected;
 }
 /* Actual HUD pixels plus real inventory lookup/transactions. The generic
  * weapon/fist mark follows carried state; left shield never becomes magic. */
 {
  byte fist[576],armed[576],empty_magic[576],again[576];aw_inventory_item_t item;
  int reads,draws;char inventory_path[128];FILE *catalogue;
  sprintf(inventory_path,"%s/inventory",directory);assert(!mkdir(inventory_path,0700));
  strcat(inventory_path,"/items.awi");catalogue=fopen(inventory_path,"wb");assert(catalogue);
  assert(fwrite("AWI2",1,4,catalogue)==4);
  {byte count[4]={3,0,0,0};assert(fwrite(count,1,4,catalogue)==4);}
  item_row(catalogue,"fixture_axe",0);item_row(catalogue,"fixture_shield",1);item_row(catalogue,"fixture_sword",0);
  fclose(catalogue);memset(&aw_state,0,sizeof(aw_state));cls.state=ca_connected;
  AW_UIHud();hud_box(fist,88);hud_box(empty_magic,116);
  assert(AW_InventoryRead("fixture_sword",&item));
  assert(AW_ItemAdd(&aw_state,item.id,1) && AW_InventoryEquip(&aw_state,&item));
  AW_UIHud();hud_box(armed,88);assert(memcmp(fist,armed,sizeof(fist)));
  reads=file_reads;hud_allocations=0;hud_tracking=1;
  for(draws=0;draws<32;draws++)AW_UIHud();
  hud_tracking=0;assert(!hud_allocations && file_reads==reads);
  assert(AW_InventoryUnequip(&aw_state,item.id));AW_UIHud();hud_box(again,88);
  assert(!memcmp(fist,again,sizeof(fist)));
  assert(AW_InventoryRead("fixture_shield",&item));
  assert(AW_ItemAdd(&aw_state,item.id,1) && AW_InventoryEquip(&aw_state,&item));
  AW_UIHud();hud_box(again,116);assert(!memcmp(empty_magic,again,sizeof(again)));
  hud_box(again,88);assert(!memcmp(fist,again,sizeof(again)));
  assert(AW_InventoryRead("fixture_axe",&item));
  assert(AW_ItemAdd(&aw_state,item.id,1) && AW_InventoryEquip(&aw_state,&item));
  AW_UIHud();hud_box(again,88);assert(!memcmp(armed,again,sizeof(again)));
  /* A stale slot without actual ownership cannot display an equipped weapon. */
  assert(AW_StateSet(&aw_state,AW_ITEM,item.id,0));AW_UIHud();hud_box(again,88);
  assert(!memcmp(fist,again,sizeof(again)));
  assert(AW_ItemAdd(&aw_state,item.id,1));AW_UIHud();hud_box(again,88);
  assert(!memcmp(armed,again,sizeof(again)));
  assert(AW_InventoryUnequip(&aw_state,item.id));AW_UIHud();hud_box(again,88);
  assert(!memcmp(fist,again,sizeof(again)));
  hud_box(again,116);assert(!memcmp(empty_magic,again,sizeof(again)));
  cls.state=ca_disconnected;unlink(inventory_path);
  sprintf(inventory_path,"%s/inventory",directory);rmdir(inventory_path);
 }
 AW_UIScrollbar(276,54,133,9,7,0);AW_UIScrollbar(315,190,100,100,6,94);
 assert(AW_UIScrollHit(280,55,276,54,133,9,7,1)==0);
 assert(AW_UIScrollHit(280,186,276,54,133,9,7,1)==2);
 assert(AW_UIScrollHit(275,100,276,54,133,9,7,0)==-1);
 assert(AW_UIScrollHit(280,100,276,54,133,7,7,0)==-1);
 for(i=64;i<177;i++){int top=AW_UIScrollHit(280,i,276,54,133,100,7,0);assert(top>=0 && top<=93);}
 AW_UIText(-40,-10,"Bounds: Wgjpq 123",-1);AW_UIText(315,195,"offscreen",-1);
 assert(frame[0]==137 && frame[1]==137 && frame[64002]==137 && frame[64003]==137);
 p="A verylongword and more";i=0;
 while(*p){const char *next=AW_UILine(p,32,line,sizeof(line));assert(next>p && strlen(line)<sizeof(line));p=next;assert(++i<30);}
 p="abc";assert(AW_UILine(p,0,line,sizeof(line))>p);
 /* INFO-BOX-TEXT-CUT-62: the Morrowind name box measures its rows in the small font it is drawn with and wraps at the
  * screen width, so no name is ever cut (the maintainer's door: "Seyda Neen, Census and Excise Office"). For names
  * of every length and word mix, and at screen widths from a handset to a desktop: every character of the name is
  * in the rows, no row is wider than the screen, the box is as wide as its widest row plus the padding. */
 {
  static const char *words[]={"Seyda","Neen,","Census","and","Excise","Office","Vivec,","Foreign","Quarter","Waistworks",
   "Telvanni","Tower,","Sadrith","Mora,","Wolverine","Hall:","Imperial","Chapels","Ald-ruhn,","Manor","Superlongunbrokencompoundname"};
  static const int screens[]={160,240,320,640};
  char rows[AW_FOCUS_ROWS][AW_FOCUS_ROW_CHARS],name[300],kept[300],got[400];int n,box,wide,k,s,length,j,m,pos;
  for(s=0;s<4;s++)for(length=1;length<=21;length++)for(k=0;k<21;k++){
   int max=screens[s]-8,widest=0;
   name[0]=0;for(j=0;j<length;j++){strcat(name,words[(k+j*5)%21]);if(j+1<length)strcat(name," ");}
   n=AW_UIFocusLayout(name,"Weight: 1.5","Value: 30",max,rows,&box);
   assert(n>=3 && n<=AW_FOCUS_ROWS);
   AW_UISmallBegin();
   for(j=0;j<n;j++){int rw=AW_UIWidth(rows[j]);if(rw>widest)widest=rw;assert(rw<=max-10);}
   AW_UISmallEnd();
   assert(box==widest+10 && box<=max);
   /* the name's rows are all but the last two: the same characters as the name, only the wrapping spaces differ */
   pos=0;for(m=0;name[m];m++)if(name[m]!=' ')kept[pos++]=name[m];kept[pos]=0;
   got[0]=0;for(j=0;j<n-2;j++)strcat(got,rows[j]);
   pos=0;for(m=0;got[m];m++)if(got[m]!=' ')got[pos++]=got[m];got[pos]=0;
   assert(!strcmp(got,kept));
   assert(!strcmp(rows[n-2],"Weight: 1.5") && !strcmp(rows[n-1],"Value: 30"));
  }
  /* the named cases from the maintainer's pictures: the Census door ("Seyda Neen, Census and Excise Office", shown as
   * "...Excise Offic") and the Suran apothecary's door ("Suran, Ibarnadad Assimarari: Apothecary", shown as
   * "...: Apoth"), at the real screen width and at a narrow one where they wrap: the whole name, nothing cut */
  {
   static const char *named[]={"Seyda Neen, Census and Excise Office","Suran, Ibarnadad Assimarari: Apothecary"};
   static const int widths[]={312,200,120};int a,b;
   for(a=0;a<2;a++)for(b=0;b<3;b++){
    n=AW_UIFocusLayout(named[a],NULL,NULL,widths[b],rows,&box);
    pos=0;for(m=0;named[a][m];m++)if(named[a][m]!=' ')kept[pos++]=named[a][m];kept[pos]=0;
    got[0]=0;for(j=0;j<n;j++)strcat(got,rows[j]);
    pos=0;for(m=0;got[m];m++)if(got[m]!=' ')got[pos++]=got[m];got[pos]=0;
    assert(n>=1 && !strcmp(got,kept) && box<=widths[b]);
    if(b==0 && a==0)assert(n==1 && !strcmp(rows[0],named[a]));   /* one row at the real width, the whole name */
   }
  }
  /* the maintainer's door at the real screen width: one row, the whole name, the box as wide as that row */
  n=AW_UIFocusLayout("Seyda Neen, Census and Excise Office",NULL,NULL,312,rows,&box);
  AW_UISmallBegin();
  assert(n==1 && !strcmp(rows[0],"Seyda Neen, Census and Excise Office") && box==AW_UIWidth(rows[0])+10);
  AW_UISmallEnd();
  assert(!AW_UIFocusLayout("",NULL,NULL,312,rows,&box));
 }
 /* UI-THIN-BUTTON-62: the house button: a 56 x 14 box has a 1 pixel line (the skin frame's 4 pixel edges left 6 pixels
  * for the text) and the text box is the whole 54 x 12 inside; lit, the line is the bright colour; the pixels outside the
  * box are never touched */
 {
  int ix,iy,iw,ih,x,y,dim=AW_UIColor(120,109,87),lit=AW_UIColor(223,199,144),black=AW_UIColor(0,0,0),ring=0,inside=0;
  assert(AW_UI_THIN_LINE==1 && dim!=lit && dim!=black && lit!=black);
  AW_UIThinInner(100,100,56,14,&ix,&iy,&iw,&ih);assert(ix==101 && iy==101 && iw==54 && ih==12);
  memset(vid.buffer,7,320*200);
  AW_UIThinBox(100,100,56,14,0);
  for(y=98;y<117;y++)for(x=98;x<158;x++){
   int in_box=x>=100 && x<156 && y>=100 && y<114,edge=in_box && (x==100 || x==155 || y==100 || y==113);
   byte p=vid.buffer[y*320+x];
   if(!in_box)assert(p==7);                   /* outside: untouched */
   else if(edge){assert(p==dim);ring++;}      /* the line: 1 pixel wide, 2*56 + 2*12 pixels */
   else{assert(p==black);inside++;}           /* inside: black, the 54 x 12 the text gets */
  }
  assert(ring==2*56+2*12 && inside==iw*ih);
  AW_UIThinBox(100,100,56,14,1);assert(vid.buffer[100*320+100]==lit && vid.buffer[113*320+155]==lit && vid.buffer[101*320+101]==black);
  AW_UIThinBox(100,100,2,2,0);assert(vid.buffer[100*320+100]==lit);   /* too small for a line and a face: left alone */
 }
 AW_UIText(20,20,"A",0);memcpy(before,vid.buffer+20*320+20,3);
 /* READING-PAPER-BACKGROUNDS-75: a reading screen's shades 1 to 3 are levels 5, 10 and 15 of the ink mixed toward the
  * paper under each pixel: over white the old greys 170 and 85, over grey 137 the greys 91 and 46 (the old greys
  * before) */
 AW_UIBookBegin();memset(vid.buffer+20*320+20,255,3);AW_UIText(20,20,"A",0);
 assert(vid.buffer[20*320+20]==170 && vid.buffer[20*320+21]==85 && vid.buffer[20*320+22]==0);
 memset(vid.buffer+20*320+20,137,3);AW_UIText(20,20,"A",0);
 assert(vid.buffer[20*320+20]==91 && vid.buffer[20*320+21]==46 && vid.buffer[20*320+22]==0);
 AW_UIBookEnd();AW_UIText(20,20,"A",0);assert(!memcmp(before,vid.buffer+20*320+20,3));
 /* Only the small top box changes; padded rows and repeated reconnect plaques
  * preserve the original pixels after the live buffer has been overwritten. */
 {
  byte padded[64804];int x,y,left,top,w,h;
  assert(region_parameter && region_parameter->archive && AW_RegionLoadingFrozen());
  AW_RegionLoadingToggle();assert(!AW_RegionLoadingFrozen());AW_RegionLoadingToggle();
  memset(padded,137,sizeof(padded));vid.buffer=padded+2;vid.rowbytes=324;
  for(y=0;y<200;y++)for(x=0;x<320;x++)vid.buffer[y*324+x]=(x+y)%251+1;
  AW_SetNextLoadingStyle(AW_LOADING_FROZEN);AW_BeginLoadingStyle();assert(AW_LoadingFrozen());
  for(y=0;y<200;y++)memset(vid.buffer+y*324,0,320);
  AW_BeginLoadingStyle();AW_UILoading();assert(!AW_UIMenuPalette());
  /* the small top box, with the loading bar under its word (LOADING-PROGRESS-BAR-73): at least 120 wide, centred */
  AW_UILoadingBox(1,&left,&top,&w,&h);
  check_bar_insets(1);
  assert(top==6 && h==AW_UIHeight()+17 && w==(AW_UIWidth("Loading...")+20>120?AW_UIWidth("Loading...")+20:120) &&
         left==(320-w)/2);
  for(y=0;y<200;y++)for(x=0;x<324;x++){
   if(x>=320)assert(vid.buffer[y*324+x]==137);
   else if(y<top || y>=top+h || x<left || x>=left+w)assert(vid.buffer[y*324+x]==(x+y)%251+1);
  }
  AW_UILoading();assert(vid.buffer[150*324+88]==(150+88)%251+1);
  assert(padded[0]==137 && padded[64803]==137);
  vid.height=199;AW_UILoading();assert(!AW_LoadingFrozen());
  assert(AW_UIMenuPalette() && !AW_UIMenuPalette()[100]);
  AW_EndLoadingStyle();assert(!AW_LoadingFrozen());
  vid.buffer=NULL;AW_SetNextLoadingStyle(AW_LOADING_FROZEN);AW_BeginLoadingStyle();
  assert(!AW_LoadingFrozen());AW_EndLoadingStyle();
  vid.buffer=frame+2;vid.rowbytes=320;vid.height=200;
 }
 /* LOADING-PROGRESS-BAR-73: the loading screen's bar. The load's steps own parts of it, its reads and a room's models
  * move it inside them and it never goes back; it is drawn again at most twice a second and only when it moved (with
  * dbg hud on also when its step or count changed); one console line per step that ends and one at the load's end;
  * a black loading screen and a movie show no bar; aw_loading_bar 0 is the box of before, no redraws and no lines */
 {
  int bx,by,bw,bh,label,track,edge,dark,gold,bright,x,filled,before;float from;
  assert(bar_parameter && bar_parameter->archive && bar_parameter->value==1);
  /* Nearest greys in this fallback fixture. The AWB2 test checks actual RGB. */
  edge=111;dark=22;gold=147;bright=191;
  assert(edge!=dark && edge!=gold && dark!=gold && gold!=bright && dark!=bright);
  loading_clock=300;log_lines=0;
  AW_SetNextLoadingStyle(AW_LOADING_NORMAL);AW_BeginLoadingStyle();
  AW_UILoadingBox(0,&bx,&by,&bw,&bh);label=AW_UIHeight()+2;track=(by+label+7)*320;
  assert(bx==70 && bw==180 && bh==AW_UIHeight()+17 && by+bh==190);    /* its bottom where the box always was */
  assert(AW_LoadBarDue());                                              /* never drawn yet */
  memset(vid.buffer,137,64000);AW_UILoading();
  check_bar_insets(0);
  assert(vid.buffer[(by+label+5)*320+bx+8]==edge && vid.buffer[(by+label+9)*320+bx+8+163]==edge);   /* the frame */
  assert(bar_pixels(track,bx+9,162,dark)==162);                         /* empty: the dark track all along */
  assert(!AW_LoadBarDue());                                             /* drawn and not moved */
  /* a name the bar knows starts its part and ends the one before with a line; a frame's part or a command does not */
  AW_LoadBarWork("plaque",1);AW_LoadBarWork("frame: commands",0);AW_LoadBarWork("command: map prison",1);
  assert(!log_lines);
  AW_LoadBarWork("server: progs",0);
  /* the disk wait and the lookups of a step: the frame counters, none in this test */
  assert(log_lines==1 && !strcmp(last_line,"Loading step: plaque: 2 ticks, 0 ms (disk 0 ms, 0 lookups), bar 0% to 0%\n"));
  loading_clock=300.25;AW_LoadBarWork("server: scenery",0);
  assert(log_lines==2 && !strcmp(last_line,"Loading step: server: progs: 0 ticks, 250 ms (disk 0 ms, 0 lookups), bar 0% "
                                         "to 1%\n"));
  /* the room's own file, read before its models are counted: uncounted ticks move the bar by a share of what is left
   * of the step's part (100 ticks of 100 + 1024) */
  for(x=0;x<100;x++)AW_LoadBarWork("server: scenery",1);
  assert(!AW_LoadBarDue());                                             /* moved, but drawn a quarter second ago */
  loading_clock=300.5;assert(AW_LoadBarDue());
  AW_UILoading();before=bar_pixels(track,bx+9,162,gold);
  from=.01f+(.52f-.01f)*100.f/1124.f;
  assert(before==(int)(from*162));
  assert(vid.buffer[(by+label+6)*320+bx+9]==bright && vid.buffer[track+bx+9+before]==dark);
  assert(!AW_LoadBarDue());
  /* the room's models, 0 of 10: the count starts where the bar is (counted from the step's start, the bar held still
   * 1.56 s on the first test clip until the count caught up), and the first model's reads move it inside that model's
   * part, never to its mark */
  AW_LoadBarCount(0,10);
  for(x=0;x<200;x++)AW_LoadBarWork("server: scenery",1);
  loading_clock=301;assert(AW_LoadBarDue());
  AW_UILoading();filled=bar_pixels(track,bx+9,162,gold);
  assert(filled>before && filled<(int)((from+(.52f-from)/10)*162));
  /* 5 of 10 models: half of what was left of the step's part; drawn again half a second after the last draw */
  AW_LoadBarCount(5,10);loading_clock=301.25;assert(!AW_LoadBarDue());
  loading_clock=301.5;assert(AW_LoadBarDue());AW_UILoading();
  filled=bar_pixels(track,bx+9,162,gold);assert(filled==(int)((from+(.52f-from)*.5f)*162));
  /* the room loaded again (its retry) counts from 0: it goes on from where the bar is, never back, so nothing to draw
   * yet; with dbg hud on the count under the bar changed, so it is drawn, in the taller box */
  AW_LoadBarCount(0,10);loading_clock=302;assert(!AW_LoadBarDue());
  debug_hud=1;assert(AW_LoadBarDue());
  AW_UILoadingBox(0,&bx,&by,&bw,&bh);assert(bw==180 && bh==AW_UIHeight()+31 && by+bh==190);
  AW_UILoading();assert(!AW_LoadBarDue());
  assert(bar_pixels((by+label+7)*320,bx+9,162,gold)==filled);
  debug_hud=0;AW_UILoadingBox(0,&bx,&by,&bw,&bh);
  /* on the load's ticks the clock is asked 32 ticks after its last read: half a second after the last draw, 31 ticks
   * move the bar and ask no clock (not drawn yet), the 32nd asks it and is drawn */
  loading_clock=302.5;
  for(x=0;x<31;x++){AW_LoadBarWork("server: scenery",1);assert(!AW_LoadBarDue());}
  AW_LoadBarWork("server: scenery",1);assert(AW_LoadBarDue());
  AW_LoadBarDrawn(.004);
  AW_LoadBarCount(10,10);AW_LoadBarWork("server: entities",0);
  assert(log_lines==3 && !strcmp(last_line,"Loading step: server: scenery: 10 of 10, 332 ticks, 2250 ms (disk 0 ms, 0 "
                                         "lookups), bar 52% to 52%\n"));
  loading_clock=302.5;AW_EndLoadingStyle();
  /* the load's 334 ticks asked the clock 7 times: the checks between ticks, and a tick's check 32 or more ticks after
   * the last read */
  assert(log_lines==5 && !strcmp(last_line,"Loading bar: 2500 ms, 4 steps, 1 redraws (4 ms), 334 ticks, 7 clock reads, "
                                         "longest without a move 1000 ms (server: scenery to server: entities)\n"));
  assert(!AW_LoadBarDue());
  /* ticks that no longer move a pixel (the last of an uncounted step's part; the Seyda Neen start's first settle frame
   * stood 1.19 s on a busy run): half a second after the bar last moved, a tick moves it one pixel on, never past half
   * of what is left of the step's part, so it never reaches the step's end; no tick, no move */
  {
   int y;
   loading_clock=400;AW_SetNextLoadingStyle(AW_LOADING_NORMAL);AW_BeginLoadingStyle();
   AW_UILoadingBox(0,&bx,&by,&bw,&bh);track=(by+label+7)*320;
   AW_LoadBarWork("server: settle frame 1",0);
   for(x=0;x<20000;x++)AW_LoadBarWork("server: settle frame 1",1);
   AW_UILoading();assert(bar_pixels(track,bx+9,162,gold)==120);       /* .78 x 20000 / 21024 of 162 */
   loading_clock=400.25;for(x=0;x<40;x++)AW_LoadBarWork("server: settle frame 1",1);
   assert(!AW_LoadBarDue());                                          /* no pixel, and too soon */
   loading_clock=400.5;for(x=0;x<40;x++)AW_LoadBarWork("server: settle frame 1",1);
   assert(AW_LoadBarDue());AW_UILoading();assert(bar_pixels(track,bx+9,162,gold)==121);
   for(x=1;x<8;x++){
    loading_clock=400.5+.5*x;
    for(y=0;y<40;y++)AW_LoadBarWork("server: settle frame 1",1);
    if(AW_LoadBarDue())AW_UILoading();
   }
   assert(bar_pixels(track,bx+9,162,gold)==125);                      /* the part ends at 126 */
   loading_clock=405;assert(!AW_LoadBarDue());
   AW_EndLoadingStyle();
  }
  /* a black loading screen (the intro, aw_loading_style blank) shows no bar: never due, and its end line says so */
  log_lines=0;AW_SetNextLoadingStyle(AW_LOADING_BLANK);AW_BeginLoadingStyle();AW_UILoading();
  assert(!AW_LoadBarDue());AW_EndLoadingStyle();
  assert(log_lines==2 && strstr(last_line,"not shown"));
  /* nor under a movie */
  movie_active=1;AW_SetNextLoadingStyle(AW_LOADING_NORMAL);AW_BeginLoadingStyle();
  assert(!AW_LoadBarDue());movie_active=0;assert(AW_LoadBarDue());
  AW_EndLoadingStyle();
  /* aw_loading_bar 0: the boxes of before, no redraw and no line */
  bar_parameter->value=0;log_lines=0;AW_SetNextLoadingStyle(AW_LOADING_NORMAL);AW_BeginLoadingStyle();
  AW_UILoadingBox(0,&bx,&by,&bw,&bh);assert(bx==70 && by==160 && bw==180 && bh==30);
  AW_UILoadingBox(1,&bx,&by,&bw,&bh);assert(by==6 && bw==AW_UIWidth("Loading...")+20 && bh==AW_UIHeight()+8);
  AW_LoadBarWork("server: progs",1);AW_LoadBarCount(1,2);AW_UILoading();assert(!AW_LoadBarDue());
  AW_EndLoadingStyle();assert(!log_lines);bar_parameter->value=1;
 }
 /* Short automatic crossings leave every live framebuffer byte untouched.
  * Reconnect cannot restart the clock; completion cancels a pending display. */
 assert(delay_parameter && delay_parameter->archive && delay_parameter->value==2);
 memset(vid.buffer,137,64000);loading_clock=10;
 AW_SetNextLoadingStyle(AW_LOADING_FROZEN);AW_SetNextLoadingDelay();AW_BeginLoadingStyle();
 assert(AW_LoadingDelayed());AW_UILoading();
 for(i=0;i<64000;i++)assert(vid.buffer[i]==137);
 loading_clock=11.999;assert(!AW_LoadingDelayExpired());AW_BeginLoadingStyle();
 loading_clock=12;assert(AW_LoadingDelayExpired());assert(!AW_LoadingDelayExpired());
 AW_UILoading();assert(vid.buffer[150*320+88]==137);AW_EndLoadingStyle();
 AW_SetNextLoadingStyle(AW_LOADING_BLANK);AW_SetNextLoadingDelay();AW_BeginLoadingStyle();
 assert(AW_LoadingDelayed());AW_EndLoadingStyle();loading_clock=100;
 assert(!AW_LoadingDelayed() && !AW_LoadingDelayExpired());
 AW_BeginLoadingStyle();assert(!AW_LoadingDelayed());AW_EndLoadingStyle();
 delay_parameter->value=0;AW_SetNextLoadingDelay();AW_BeginLoadingStyle();
 assert(!AW_LoadingDelayed());AW_EndLoadingStyle();
 delay_parameter->value=-1;AW_SetNextLoadingDelay();AW_BeginLoadingStyle();
 assert(!AW_LoadingDelayed());AW_EndLoadingStyle();
 delay_parameter->value=1000;AW_SetNextLoadingDelay();AW_BeginLoadingStyle();
 loading_clock=159.999;assert(!AW_LoadingDelayExpired());
 loading_clock=160;assert(AW_LoadingDelayExpired());AW_EndLoadingStyle();delay_parameter->value=2;
 /* Automatic black mode gains its indicator after the deadline while
  * explicit/movie blank mode below retains a completely black palette. */
 memset(vid.buffer,137,64000);loading_clock=200;
 AW_SetNextLoadingStyle(AW_LOADING_BLANK);AW_SetNextLoadingDelay();AW_BeginLoadingStyle();
 AW_UILoading();for(i=0;i<64000;i++)assert(vid.buffer[i]==137);
 loading_clock=202;assert(AW_LoadingDelayExpired());AW_UILoading();
 check_bar_insets(1);
 /* LOADING-BAR-GOLD-NOT-PINK-73: the game palette with the bar's colours in entries this black screen does not use */
 {byte *p=AW_UIMenuPalette();int k,n=0;
  assert(p && p!=host_basepal && vid.buffer[150*320+88]==0);
  for(k=0;k<768;k+=3)if(memcmp(p+k,host_basepal+k,3))n++;
  assert(n>=1 && n<=6);}
 for(i=0;i<64000 && !vid.buffer[i];i++){}assert(i<64000);AW_EndLoadingStyle();
 /* Blank is a complete black frame/palette, then normal art resumes. */
 assert(loading_parameter && !strcmp(loading_parameter->string,"normal"));
 AW_SetNextLoadingStyle(AW_LOADING_BLANK);AW_BeginLoadingStyle();AW_BeginLoadingStyle();AW_UILoading();
 for(i=0;i<64000;i++)assert(!vid.buffer[i]);
 assert(AW_UIMenuPalette());for(i=0;i<768;i++)assert(!AW_UIMenuPalette()[i]);
 assert(frame[0]==137 && frame[64003]==137);
 AW_EndLoadingStyle();AW_BeginLoadingStyle();AW_UILoading();assert(!AW_UIMenuPalette());
 for(i=0;i<64000 && !vid.buffer[i];i++){}assert(i<64000);
 AW_EndLoadingStyle();loading_parameter->string="blank";AW_BeginLoadingStyle();AW_UILoading();
 for(i=0;i<64000;i++)assert(!vid.buffer[i]);
 AW_EndLoadingStyle();AW_SetNextLoadingStyle(AW_LOADING_NORMAL);AW_BeginLoadingStyle();assert(!AW_UIMenuPalette());
 /* Movie finish may draw before its queued map command. Even an earlier
  * normal plaque must not leak artwork into that frame. */
 AW_IntroBegin();assert(queued_prison);AW_UILoading();
 for(i=0;i<64000;i++)assert(!vid.buffer[i]);
 for(i=0;i<768;i++)assert(!AW_UIMenuPalette()[i]);
 AW_BeginLoadingStyle();AW_UILoading();
 for(i=0;i<64000;i++)assert(!vid.buffer[i]);
 check_cursor(argc>1 && !strcmp(argv[1],"nocursor")?0:argc>1 && !strcmp(argv[1],"badcursor")?-1:1);
 sprintf(path,"%s/gfx/magic14.awf",directory);unlink(path);sprintf(path,"%s/gfx/book12.awf",directory);unlink(path);
 sprintf(path,"%s/gfx",directory);rmdir(path);rmdir(directory);return 0;
}

double AW_SpeechRemaining(void){return 0;}
int AW_PhotoModeActive(void){return 0;}
