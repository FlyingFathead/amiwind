/* SPDX-License-Identifier: GPL-2.0-or-later
 * The recorder's line stays off the Duel page's picture (MULTIPLAYER-ARENA-DUEL-76). The real menu (aw_menu.c) and page
 * (aw_arena_page.c) stand in the menu test's surroundings (aga_menu_test.c, its main left out); the end of a frame,
 * screen.c from SCR_DrawConsole to the messages over a window, and the recorder's own drawing, aw_recorder.c from
 * line_chars to AW_RecorderDraw, are cut from the sources by tests/test_arena_page.py into arena_recorder_slice.inc and
 * paint real pixels.
 *
 * With the recorder armed, recording or playing back, and with a notice of one or two lines (10 to 30 rows, the picture's
 * title and frame), a frame that shows the picture is the picture's 64,000 pixels and nothing else, whichever button is
 * lit. The line is there in the first frame of everything else: the other pages, a reason's box over the page, a box of
 * the game drawn while the page is held, the pause and the title menu, and play. Fails on the code before (e86795831). */
#define main menu_test_main
#include "aga_menu_test.c"
#undef main
#include "amiwind_version.h"

double realtime;
enum {IDLE,REC_START,RECORDING,PLAY_START,PLAYING,RUN_WAIT,RUN_START,RUN_HOLD,RUN_PLAY};   /* as aw_recorder.c's */
static int mode,armed;static double message_until;static char message[160];
static struct{int on,armed,part;char name[48];} macro;static struct{int on,pass;} rep;
static int rep_total(void){return 3;}
static const char *record_key_name(void){return "F7";}
static void copy_text(char *d,const char *s,int n){snprintf(d,(size_t)n,"%s",s);}
/* draw.c's, one byte a pixel: a filled box, and letters whose pixels are the font's colour 254 */
static int line_boxes;static char line_text[256];
void Draw_Fill(int x,int y,int w,int h,int c){
 assert(x>=0 && y>=0 && x+w<=(int)vid.width && y+h<=(int)vid.height);line_boxes++;
 for(;h>0;h--,y++)memset(vid.buffer+y*(int)vid.rowbytes+x,c,(size_t)w);
}
void Draw_String(int x,int y,char *s){
 strncat(line_text,s,sizeof(line_text)-strlen(line_text)-2);strcat(line_text,"|");
 for(;*s;s++,x+=8)if(*s!=' ')vid.buffer[(y+3)*(int)vid.rowbytes+x+3]=254;
}
void SCR_DrawConsole(void);void SCR_DrawConsole(void){}
void AW_UIDraw(void){assert(0);}
int AW_PhotoNoticeShowing(void){return 0;}
void (*aw_msgbox_draw)(void);int aw_ui_over_window;

#include "arena_recorder_slice.inc"

/* one frame as screen.c draws it; the rows of the recorder's line in it */
static int frame(void){
 int rows,x;
 host_framecount++;memset(pixels,0xee,sizeof(pixels));drawn[0]=0;line_text[0]=0;line_boxes=0;menu_drawn_n=0;
 lines_fit=1;frame_end(0);lines_fit=0;
 for(rows=0;rows<(int)vid.height;rows++)if(pixels[rows*(int)vid.rowbytes+1]!=255)break;
 for(x=0;x<(int)vid.width && !rows;x++)assert(pixels[x]!=255 || !line_boxes);
 assert(!rows==!line_boxes && rows==10*line_boxes);return rows;
}
static void the_picture(int button){   /* the frame is the picture with BUTTON lit, its title untouched, nothing over it */
 static byte want[64000];int rows=frame();
 if(rows)fprintf(stderr,"%d rows of the picture under the recorder's line: %s\n",rows,line_text);
 vid.buffer=want;AW_ArenaPageDraw(button);vid.buffer=pixels;
 assert(!memcmp(pixels,picture_file+776,30*320));      /* the title and the top of the frame, as painted */
 assert(!memcmp(pixels,want,64000) && !line_boxes && !line_text[0] && AW_ArenaPageHeld());
}
static void the_line(int rows,const char *what){
 if(frame()!=rows)fprintf(stderr,"%d rows expected: %s\n",rows,line_text);
 assert(line_boxes==rows/10 && (!what || strstr(line_text,what)));
}
int main(int argc,char **argv){
 static byte colours_now[768];
 static const struct{int mode,armed;const char *message,*what;int rows;} states[]={
  {IDLE,1,NULL," - F7: record|",10},                       /* armed */
  {IDLE,1,"Saved 001.awr","Saved 001.awr|",20},            /* and a file's name */
  {IDLE,1,"Macro sample differs at checkpoint 12: the place is 40 units off","checkpoint 12:|the place is",30},   /* two lines */
  {IDLE,0,"Macro sample differs at checkpoint 12: the place is 40 units off","checkpoint 12:|the place is",20},   /* disarmed, the notice still up */
  {RECORDING,1,NULL," (RECORDING)|",10},
  {PLAYING,1,"Playback of 001.awr","Playback of 001.awr|",20}};
 int s,k;FILE *f;
 vid.width=320;vid.height=200;vid.rowbytes=320;vid.buffer=pixels;realtime=100;
 assert(argc==2);picture_path=argv[1];f=fopen(picture_path,"rb");assert(f && fread(picture_file,1,sizeof(picture_file),f)==sizeof(picture_file));fclose(f);
 M_Init();host_basepal=colours_now;arena_why=NULL;
 for(s=0;s<(int)(sizeof(states)/sizeof(states[0]));s++){
  const char *what=states[s].what;int rows=states[s].rows;
  for(k=0;k<2;k++){   /* from the title menu, from play */
   mode=IDLE;armed=0;message_until=0;sv.active=k;key_dest=k?key_game:key_menu;to_duel(k,0);
   mode=states[s].mode;armed=states[s].armed;message[0]=0;
   if(states[s].message){strcpy(message,states[s].message);message_until=realtime+5;}
   the_picture(0);press(K_RIGHTARROW);the_picture(1);press(K_DOWNARROW);the_picture(2);press(K_RIGHTARROW);the_picture(3);
   press(K_UPARROW);press(K_LEFTARROW);the_picture(0);
   /* a reason in the box over the page: no picture, the line at once; the box closed, the picture again at once */
   arena_why="Leave the Arena you are in first.";press(K_ENTER);arena_why=NULL;
   the_line(rows,what);assert(AW_ArenaPageHeld() && strstr(drawn,k?"Leave the Arena":arena_no_game));press(K_ENTER);the_picture(0);
   /* a box of the game over it, the page still held and its palette still the frame's: it is no picture that is drawn */
   travel_box=1;the_line(rows,what);assert(AW_ArenaPageHeld());travel_box=0;the_picture(0);
   /* Setup, the Duel page again, then back through every page to the menu and play */
   press(K_DOWNARROW);the_picture(2);press(K_ENTER);the_line(rows,what);assert(!AW_ArenaPageHeld());press(K_ESCAPE);
   if(!AW_ArenaPageHeld()){the_line(rows,what);press(K_UPARROW);press(K_UPARROW);press(K_ENTER);}
   while(AW_ArenaPageHeld()){frame();press(K_ESCAPE);}
   the_line(rows,what);press(K_ESCAPE);the_line(rows,what);press(K_ESCAPE);the_line(rows,what);
   if(k){press(K_ESCAPE);assert(key_dest==key_game);the_line(rows,what);}
  }
 }
 /* the notice's time is over while the picture is up: nothing of it comes back later */
 sv.active=true;key_dest=key_game;mode=IDLE;armed=0;to_duel(1,1);strcpy(message,"Saved 001.awr");message_until=realtime+5;the_picture(1);
 realtime+=6;the_picture(1);press(K_ESCAPE);the_line(0,NULL);assert(!line_text[0]);
 return 0;
}
