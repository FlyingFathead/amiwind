/* SPDX-License-Identifier: GPL-2.0-or-later */
/* The Duel page's picture (engine aw_arena_page.c; MULTIPLAYER-ARENA-DUEL-76), without the menu that owns it
 * (aga_menu_test.c check_duel_page). argv[1]: config/arena-duel.awb; argv[2]: a folder for the four screens and the
 * palette, one file each, which tests/test_arena_page.py compares with the approved drawing module's. Here: when the page
 * opens and when it refuses, what it takes and gives back, that the buttons change only their own pixels and always from
 * the clean picture, the keys' way round the buttons, the pointer's places, and the palette of every frame. */
#include "quakedef.h"
#include "aw_arena_menu.h"
#include <assert.h>
viddef_t vid;int host_framecount;byte *host_basepal;
enum{STRIDE=336,GUARD=16,FILE_BYTES=64776};
static byte screen[STRIDE*(200+2*GUARD)],picture[FILE_BYTES],other[FILE_BYTES+1],game_colours[768],black_colours[768];
static const char *path;static int opens,closes;static FILE *open_file;
/* what the next opening finds: 0 the file; 1 none; 2 one byte short; 3 one byte more; 4 .. 11 a changed header byte;
 * 12 the right length but the reading ends early */
static int fault;
static char printed[256];
void Con_Printf(char *fmt,...){va_list a;va_start(a,fmt);vsprintf(printed,fmt,a);va_end(a);}
int COM_FOpenFile(char *name,FILE **f){
 int n=FILE_BYTES;
 assert(!strcmp(name,"arena-duel.awb"));*f=NULL;opens++;
 if(fault==1)return -1;
 if(!fault)*f=fopen(path,"rb");
 else{
  memcpy(other,picture,sizeof(picture));
  if(fault>=4 && fault<12)other[fault-4]^=1;
  if(fault==2 || fault==3)n+=fault==2?-1:1;
  *f=tmpfile();assert(*f);assert(fwrite(other,1,(size_t)(fault==12?1000:n),*f)==(size_t)(fault==12?1000:n));rewind(*f);
 }
 assert(*f);open_file=*f;return n;
}
int __real_fclose(FILE *f);int __wrap_fclose(FILE *f);
int __wrap_fclose(FILE *f){if(f==open_file){closes++;open_file=NULL;}return __real_fclose(f);}
/* the page's one allocation (the C library's own are small) */
void *__real_malloc(size_t n);void *__wrap_malloc(size_t n);void __real_free(void *p);void __wrap_free(void *p);
static void *held;static size_t held_bytes;static int no_memory,takes,gives;
void *__wrap_malloc(size_t n){
 void *p;
 if(n<60000)return __real_malloc(n);
 if(no_memory)return NULL;
 assert(!held);p=held=__real_malloc(n);assert(p);memset(p,0xa5,n);held_bytes=n;takes++;return p;
}
void __wrap_free(void *p){if(p && p==held){memset(p,0x5a,held_bytes);held=NULL;gives++;}__real_free(p);}
/* the interface's part: the pointer's art uses the game's colours 7, 90 and 200; the table it is drawn through */
static int art=1,mapped;static byte table[256];
int AW_UICursorColours(byte *used);int AW_UICursorMapped(int x,int y,const byte *colours);byte *AW_UIBlackPalette(void);
int AW_UICursorColours(byte *used){if(!art)return 0;used[7]=used[90]=used[200]=1;return 1;}
int AW_UICursorMapped(int x,int y,const byte *colours){assert(x==31 && y==42);if(!art)return 0;memcpy(table,colours,256);mapped++;return 1;}
byte *AW_UIBlackPalette(void){return black_colours;}
static int strokes,stroke_colour;
void AW_UIFill(int x,int y,int w,int h,int c){assert(x==31 && y==42 && ((w==2 && h==6) || (w==6 && h==2)));strokes++;stroke_colour=c;}

static int nearest(int r,int g,int b){   /* by the plain rule: every colour looked at, the first of the nearest */
 int i,at=0;long best=-1;
 for(i=0;i<256;i++){
  long x=picture[8+i*3]-r,y=picture[9+i*3]-g,z=picture[10+i*3]-b,k=x*x+y*y+z*z;
  if(best<0 || k<best){best=k;at=i;}
 }
 return at;
}
static void draw(int button){int i,j;
 memset(screen,0xee,sizeof(screen));AW_ArenaPageDraw(button);
 for(j=0;j<200+2*GUARD;j++)for(i=0;i<STRIDE;i++)
  if(j<GUARD || j>=200+GUARD || i>=320)assert(screen[j*STRIDE+i]==0xee);   /* nothing beside the screen */
}
static int pixel(int x,int y){return screen[(y+GUARD)*STRIDE+x];}
static void put(const char *folder,const char *name,const byte *data,int w,int h,int stride){
 char file[512];FILE *f;int j;
 sprintf(file,"%s/%s",folder,name);f=fopen(file,"wb");assert(f);
 for(j=0;j<h;j++)assert(fwrite(data+j*stride,1,(size_t)w,f)==(size_t)w);
 fclose(f);
}
static byte *frame(int on){host_framecount++;AW_ArenaPageFrame(on);return AW_ArenaPagePalette();}
int main(int argc,char **argv){
 static const short place[4][4]={{4,152,155,22},{161,152,155,22},{203,179,53,16},{261,179,54,16}};
 FILE *f;int i,x,y,w,h,b,n;byte *p;
 assert(argc==3);path=argv[1];
 f=fopen(path,"rb");assert(f && fread(picture,1,FILE_BYTES,f)==FILE_BYTES && fgetc(f)==EOF);fclose(f);
 for(i=0;i<768;i++)game_colours[i]=(byte)(i*7);
 host_basepal=game_colours;vid.width=320;vid.height=200;vid.rowbytes=STRIDE;vid.buffer=screen+GUARD*STRIDE;
 /* nothing is held, opened or shown before the page */
 assert(!AW_ArenaPageHeld() && !AW_ArenaPagePalette() && !opens && !takes);AW_ArenaPageClose();assert(!gives);
 for(i=0;i<3;i++)assert(!frame(0));
 /* the refusals: said in the console, the file closed, nothing kept; the next opening is as good as the first */
 for(fault=1;fault<=12;fault++){
  printed[0]=0;opens=closes=takes=gives=0;
  assert(!AW_ArenaPageOpen() && !AW_ArenaPageHeld() && opens==1 && closes==(fault!=1) && takes==gives && !held);
  assert(!strncmp(printed,"Vivec Arena: the Duel page is not shown: ",41) &&
         strstr(printed,fault==1?"this image has no arena-duel.awb":"arena-duel.awb is damaged"));
  assert(!frame(0));
 }
 fault=0;no_memory=1;opens=closes=0;assert(!AW_ArenaPageOpen() && opens==1 && closes==1 && strstr(printed,"no memory for it"));
 no_memory=0;opens=0;vid.height=240;assert(!AW_ArenaPageOpen() && !opens && strstr(printed,"320 by 200"));vid.height=200;
 /* open: one block, the file closed again, a second opening takes nothing */
 opens=closes=takes=gives=0;printed[0]=0;assert(AW_ArenaPageOpen() && AW_ArenaPageHeld() && opens==1 && closes==1 && takes==1);
 assert(held_bytes>=FILE_BYTES+768 && held_bytes<FILE_BYTES+800 && !printed[0]);
 assert(AW_ArenaPageOpen() && opens==1 && takes==1);
 /* the buttons' places and what the pointer finds, on every pixel: nothing on the grey socket and its label */
 for(b=0;b<4;b++){AW_ArenaPageButton(b,&x,&y,&w,&h);assert(x==place[b][0] && y==place[b][1] && w==place[b][2] && h==place[b][3]);}
 for(y=-2;y<202;y++)for(x=-2;x<322;x++){
  n=-1;for(b=0;b<4;b++)if(x>=place[b][0] && x<place[b][0]+place[b][2] && y>=place[b][1] && y<place[b][1]+place[b][3])n=b;
  assert(AW_ArenaPageHit(x,y)==n);if(x>=127 && x<188 && y>=180 && y<194)assert(n<0);
 }
 /* the screens: Host Duel is the file's pixels; another button changes only its own rectangle and Host Duel's; drawn in
  * any order each is the same again */
 for(b=0;b<4;b++){
  char name[32];
  draw(b);sprintf(name,"screen%d",b);put(argv[2],name,vid.buffer,320,200,STRIDE);n=0;
  for(y=0;y<200;y++)for(x=0;x<320;x++)if(pixel(x,y)!=picture[776+y*320+x]){
   int at=AW_ArenaPageHit(x,y);
   assert(b && (at==0 || at==b));n++;
  }
  assert(b?n>1000:!n);
 }
 for(i=0;i<16;i++){
  static byte first[4][STRIDE*(200+2*GUARD)];
  b=i<4?i:(i*7+3)%4;draw(b);
  if(i<4)memcpy(first[b],screen,sizeof(screen));else assert(!memcmp(first[b],screen,sizeof(screen)));
 }
 draw(-1);assert(!memcmp(vid.buffer,picture+776,320));draw(4);assert(!memcmp(vid.buffer+160*STRIDE,picture+776+160*320,320));
 /* the keys: Tab in turn; Left and Right between the two of a line; Up and Down to the other line and back to the upper
  * button they came from */
 for(b=0;b<4;b++){
  assert(AW_ArenaPageMove(b,K_TAB)==(b+1)%4);
  assert(AW_ArenaPageMove(b,K_LEFTARROW)==(b^1) && AW_ArenaPageMove(b,K_RIGHTARROW)==(b^1));
 }
 for(b=0;b<2;b++)for(i=0;i<4;i++){
  assert(AW_ArenaPageMove(b,i&1?K_UPARROW:K_DOWNARROW)==2);
  assert(AW_ArenaPageMove(2,K_RIGHTARROW)==3);
  assert(AW_ArenaPageMove(i&2?3:2,i&1?K_DOWNARROW:K_UPARROW)==b);
 }
 /* the pointer in the picture's nearest colours; without the art AmiWind's own two strokes in the light one */
 AW_ArenaPageCursor(31,42);assert(mapped==1 && !strokes);
 for(i=0;i<256;i++)if(i==7 || i==90 || i==200)
  assert(table[i]==nearest(game_colours[i*3],game_colours[i*3+1],game_colours[i*3+2]));
 AW_ArenaPageClose();assert(gives==1 && !held);art=0;assert(AW_ArenaPageOpen());
 AW_ArenaPageCursor(31,42);assert(mapped==1 && strokes==2 && stroke_colour==nearest(255,220,140));
 /* the palette: black in the frame in which the picture comes, then the file's; black in the frame in which it goes, then
  * no concern of the page's; the same when its memory went first; asked twice in a frame it says the same */
 assert(!frame(0));p=frame(1);assert(p==black_colours && AW_ArenaPagePalette()==p);
 p=frame(1);assert(p && !memcmp(p,picture+8,768) && AW_ArenaPagePalette()==p && frame(1)==p);
 put(argv[2],"palette",p,768,1,768);
 assert(frame(0)==black_colours && !frame(0) && !frame(0));
 assert(frame(1)==black_colours && frame(0)==black_colours && !frame(0));   /* one frame of it only */
 assert(frame(1)==black_colours && frame(1)==p);AW_ArenaPageClose();
 assert(!AW_ArenaPagePalette() && frame(1)==black_colours && !frame(1) && !frame(0));
 AW_ArenaPageClose();assert(gives==takes && !held);return 0;
}
