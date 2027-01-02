/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "quakedef.h"
#include <assert.h>
#include <stdarg.h>
#include "aw_boolean.h"
#include "aw_helpwin.h"
#include "aw_listbox.h"
viddef_t vid;
int scr_copyeverything;
int con_linewidth=38;
void Con_CheckResize(void){}
static int drawn_character=-1;   /* the large console font's last character (UI-CONSOLE-FONT-SPECIAL-LETTERS-67) */
void Draw_Character(int x,int y,int c){drawn_character=c;}
byte *host_basepal;
byte *draw_chars;
static int font_size=-1,catalogue_opens,catalogue_missing,catalogue_size_adjust;
static const char *catalogue_path,*catalogue_override;
static char printed[160000];
/* The gallery marker check (aw_gallery.c) as seen by the listing code. */
static int gallery_omitted,gallery_checks;
int AW_GalleryOmitted(void){gallery_checks++;return gallery_omitted;}
int COM_FOpenFile(char *name,FILE **f){
 int i,n,c;FILE *source;
 if(!strcmp(name,"debug-commands.txt")){
  catalogue_opens++;*f=NULL;if(catalogue_missing)return -1;
  *f=tmpfile();assert(*f);
  for(i=0;i<137;i++)fputc(0xa5,*f); /* Simulate a PAK-member offset. */
  if(catalogue_override){n=(int)strlen(catalogue_override);fputs(catalogue_override,*f);}
  else {
   source=fopen(catalogue_path,"rb");assert(source);n=0;
   while((c=fgetc(source))!=EOF){fputc(c,*f);n++;}fclose(source);
  }
  if(!catalogue_size_adjust)fputs("NOT PART OF THIS PAK MEMBER\n",*f);
  fseek(*f,137,SEEK_SET);return n+catalogue_size_adjust;
 }
 if(font_size<0){*f=NULL;return -1;}
 *f=tmpfile();assert(*f);for(i=0;i<font_size;i++)fputc(i%251,*f);
 rewind(*f);return font_size;
}
static byte pixels[64],palette[768];
static cvar_t *colour,*help_style;
static void (*color_command)(void),(*debug_command)(void),(*font_command)(void),(*dbg_command)(void),(*help_command)(void);
static char *args[12];static int argc;
static char queued[160];
int Cmd_Argc(void){return argc;}
char *Cmd_Argv(int n){return n<argc?args[n]:"";}
/* the line after its first word as typed (Cmd_Args; AUTODIAL-STEP-COLON-SPLIT-BY-CONSOLE-74): typed()'s line, else none */
static char *typed_args;
char *Cmd_Args(void){return typed_args;}
int AW_DebugTranslateArgs(int argc,char **argv,const char *args,char *out,int capacity);   /* aw_console.c */
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
int Q_strncasecmp(char *a,char *b,int n){return strncasecmp(a,b,n);}
void Con_Printf(char *fmt,...){
 va_list args;size_t n=strlen(printed);va_start(args,fmt);
 vsnprintf(printed+n,sizeof(printed)-n,fmt,args);va_end(args);
}
void Cbuf_InsertText(char *s){strcpy(queued,s);}
/* the console's colour and, since DBG-HELP-WINDOW-73, dbg help's style (aw_console_help_displaystyle) */
void Cvar_RegisterVariable(cvar_t *p){
 if(!strcmp(p->name,"aw_console_help_displaystyle"))help_style=p;else colour=p;
 p->value=atof(p->string);
}
void Cvar_SetValue(char *name,float v){
 if(help_style && !strcmp(name,help_style->name)){help_style->value=v;return;}
 assert(!strcmp(name,colour->name));colour->value=v;
}
void Cmd_AddCommand(char *name,void (*fn)(void)){
 if(!strcmp(name,"aw_console_color"))color_command=fn;
 if(!strcmp(name,"debug"))debug_command=fn;
 if(!strcmp(name,"dbg"))dbg_command=fn;
 if(!strcmp(name,"aw_console_font"))font_command=fn;
 if(!strcmp(name,"aw_console_help"))help_command=fn;
}
/* DBG-HELP-WINDOW-73: what the help window and dbg help ask of the engine: where the keys go (keys.c), the console's
 * toggle (console.c), the remote console (aw_remote.c), the console's draw hook (console.c), the title bar (aw_icons.c)
 * and the UI's drawing (aw_ui.c), seen here */
keydest_t key_dest=key_game;
static int console_toggles,remote_on;
void Con_ToggleConsole_f(void){console_toggles++;key_dest=key_dest==key_console?key_game:key_console;}
int AW_RemoteLogging(void){return remote_on;}
int (*aw_console_help_draw)(void);
int (*aw_title_bar)(int x,int y,int w,const char *title);
/* HELPWIN-SEARCH-TOPICS-73: the mouse's moves (in_amiga.c's hook, set by AW_ConsoleInit), the left button's state the
 * screen report reads (keys.c) and the windows' sounds by SOUN id (aw_worldui.c's hook; aw_mwhost.c plays them) */
int (*aw_console_help_mouse)(int dx,int dy);
qboolean keydown[256];
int (*aw_worldui_sound)(const char *id);
static int menu_sounds;static char menu_sound_id[32];
static int menu_sound(const char *id){menu_sounds++;snprintf(menu_sound_id,sizeof menu_sound_id,"%s",id);return 1;}
/* the menus' click sound switch (aw_ui.c aw_menu_click_sound, UI-CLICK-SOUND-TOGGLE-73), on by default */
static int click_on=1;
int AW_UIClickSound(void);
int AW_UIClickSound(void){return click_on;}
static char title_drawn[64];static int title_bars,scrollbars,scroll_total,scroll_top;
static int title_bar(int x,int y,int w,const char *title){
 assert(x==6 && y==6 && w==308);title_bars++;snprintf(title_drawn,sizeof title_drawn,"%s",title);return 1;}
int AW_UIColor(int r,int g,int b){return (r*3+g*5+b*7)%251;}
void AW_UIFill(int x,int y,int w,int h,int color){(void)x;(void)y;(void)w;(void)h;(void)color;}
void AW_UITextCentred(int x,int y,int w,int h,const char *text,int color){
 (void)x;(void)y;(void)w;(void)h;(void)color;snprintf(title_drawn,sizeof title_drawn,"%s",text);}
/* the list's bar: beside the rows, from the first row (one row lower while the find line is shown, HELPWIN-SEARCH-TOPICS-73) */
void AW_UIScrollbar(int x,int y,int h,int total,int visible,int top){
 assert(x==304 && (y==22 || y==30) && h==visible*8 && visible==(y==22?19:18));scrollbars++;scroll_total=total;scroll_top=top;}
/* the console letters' texts as the layout check records them (aw_console_glyphs.c AW_SmallStringColor), whole */
#include "aw_layout.h"
static aw_layout_record_t layout_record;
static struct {int x,y,w,h;char text[96];} drawn[96];static int drawn_count;
void AW_LayoutRecord(int kind,int x,int y,int w,int h,const char *label){
 if(kind!=AW_LAYOUT_TEXT || drawn_count>=96)return;
 drawn[drawn_count].x=x;drawn[drawn_count].y=y;drawn[drawn_count].w=w;drawn[drawn_count].h=h;
 snprintf(drawn[drawn_count].text,sizeof drawn[0].text,"%s",label);drawn_count++;
}
/* aw_atmos with its number (DBG-SETTING-WORD-SILENT-70: a numeric setting refuses a word its help does not name); the
 * two others with no string, as before */
static cvar_t atmos_setting={"aw_atmos","2",true};
/* aw_noclip_use (DBG-NOCLIP-USE-PROMPT-HIDDEN-75): the use line in noclip, a 0/1 setting as the engine registers it */
static cvar_t noclip_use_setting={"aw_noclip_use","0"};
cvar_t *Cvar_FindVar(char *n){static cvar_t c;return !strcmp(n,"aw_atmos")?&atmos_setting:
                              !strcmp(n,"aw_noclip_use")?&noclip_use_setting:
                              !strcmp(n,"aw_fog") || !strcmp(n,"aw_skyline_fill")?&c:NULL;}
static float cull_value=4,switch_value;   /* switch_value: every other setting a bare switch reads (DBG-SUPERSPEED-62) */
float Cvar_VariableValue(char *n){return !strcmp(n,"aw_cull")?cull_value:switch_value;}
int AW_DebugPureToggle(const char *a);
const char *AW_DebugToggleState(const char *words,const char *command);
/* The console pager (DBG-HELP-PAGER-62): Enter until the listing has ended; returns the pages shown. */
int (*aw_console_pager_key)(int key);   /* keys.c's hook, set by AW_ConsoleInit */
#define PAGER_LINE "\n---------- [ more: ENTER | stop: q ] ----------\n\n"
static int page_all(void){int pages=1;while(AW_ConsolePagerKey(K_ENTER))pages++;return pages;}
/* a line typed at the console: dbg ... through the router, and the help command it queues run as the console runs it
 * (dbg help WORD, here, type, win reach aw_console_help through their catalogue rows since DBG-HELP-WINDOW-73) */
static void typed(const char *line){
 static char words[256],command[160],raw[256];char *p;
 snprintf(words,sizeof words,"%s",line);argc=0;
 for(p=strtok(words," ");p && argc<12;p=strtok(NULL," "))args[argc++]=p;
 snprintf(raw,sizeof raw,"%s",line);typed_args=raw+strcspn(raw," ");typed_args+=strspn(typed_args," ");
 queued[0]=0;debug_command();typed_args=NULL;
 if(!strncmp(queued,"aw_console_help",15)){
  snprintf(command,sizeof command,"%s",queued);command[strcspn(command,"\n")]=0;argc=0;
  for(p=strtok(command," ");p && argc<12;p=strtok(NULL," "))args[argc++]=p;
  help_command();
 }
 args[0]="dbg";
}
static void pager_checks(void){
 char *p;int lines=0,pages;
 assert(aw_console_pager_key==AW_ConsolePagerKey);   /* keys.c Key_Console asks the pager first */
 argc=2;args[0]="dbg";args[1]="help";printed[0]=0;debug_command();
 /* the first page only: the console rows of one page, then the pager line, nothing after it */
 p=strstr(printed,PAGER_LINE);assert(p && !p[strlen(PAGER_LINE)]);
 for(p=printed;*p;p++)if(*p=='\n')lines++;
 assert(lines<=AW_ConsolePageRows()+3 &&!strstr(printed,"Noclip: look+WASD"));
 /* Shift, Ctrl and Alt alone are not taken and leave the listing waiting (CONSOLE-PAGER-KEYS-TERMINAL-73) */
 assert(AW_ConsolePagerKey(K_SHIFT)==0 && AW_ConsolePagerKey(K_CTRL)==0 && AW_ConsolePagerKey(K_ALT)==0);
 /* q stops: no more pages, Enter goes back to the input line */
 printed[0]=0;assert(AW_ConsolePagerKey('q')==1 && strstr(printed,"(listing stopped)"));
 assert(AW_ConsolePagerKey(K_ENTER)==0);
 /* Enter pages to the end: the whole list, the pager line between pages, never after the last */
 printed[0]=0;debug_command();pages=page_all();
 assert(pages>2 && strstr(printed,"Noclip: look+WASD, E/Q vertical, Shift\n"));
 {int n=0;for(p=printed;(p=strstr(p,PAGER_LINE));p++)n++;assert(n==pages-1);}
 assert(strstr(printed," restartgame (ends the running game cleanly"));
 /* another key ends the listing and is not taken */
 printed[0]=0;debug_command();assert(AW_ConsolePagerKey('x')==0 && AW_ConsolePagerKey(K_ENTER)==0);
 /* a short listing (dbg help WORD) shows whole, no pager line */
 printed[0]=0;typed("dbg help restartgame");
 assert(!strstr(printed,PAGER_LINE) && strstr(printed," dbg restartgame "));
 assert(AW_ConsolePagerKey(K_ENTER)==0);
 printf("pager ok\n");
}
/* DBG-HELP-PAGER-TITLE-SPLIT-67: no page ends with a group's separator line (its title above it, its rows on the next
 * page) and none starts with one (its title alone at the bottom of the page before) */
static int dashes(const char *s,int n){int k;for(k=0;k<n;k++)if(s[k]!='-')return 0;return n>0;}
static void titles_kept(const char *text){
 const char *p,*start;size_t pl=strlen(PAGER_LINE);
 for(p=text;(p=strstr(p,PAGER_LINE))!=NULL;p+=pl){
  assert(p>text && p[-1]=='\n');
  for(start=p-1;start>text && start[-1]!='\n';start--);   /* the page's last line, up to the newline that ends it */
  assert(!dashes(start,(int)(p-1-start)));
  assert(!dashes(p+pl,(int)strcspn(p+pl,"\n")));
 }
}
#define DASHES38 "--------------------------------------"
static void title_split_checks(void){
 static char catalogue[4096];char *argv_help[]={"aw_console_help","here"};int rows,k,n;
 /* the real list, every page */
 printed[0]=0;argc=2;args[0]="dbg";args[1]="help";debug_command();page_all();titles_kept(printed);
 /* A's rows end where B's title and separator take the page's last two rows: the title goes to the next page with its
  * separator and its first row (20 console rows a page, 38 letters; the header takes 3 rows, A's title 3 with the
  * blank line before it). Up to v0.0.73-dev2 the page ended with B and its separator (11 rows of A). */
 for(rows=8;rows<=14;rows++){
  n=snprintf(catalogue,sizeof catalogue,"AWDC1\n");
  for(k=1;k<=rows;k++)n+=snprintf(catalogue+n,sizeof catalogue-n,"A|a%02d|aw_pos|x\n",k);
  for(k=1;k<=4;k++)n+=snprintf(catalogue+n,sizeof catalogue-n,"B|b%02d|aw_pos|y\n",k);
  catalogue_override=catalogue;printed[0]=0;
  argc=2;for(k=0;k<2;k++)args[k]=argv_help[k];help_command();page_all();
  titles_kept(printed);
  assert(strstr(printed,"\nB\n" DASHES38 "\n b01 y\n"));   /* the title, its separator and its first row together */
  if(rows==11)assert(strstr(printed,PAGER_LINE "B\n" DASHES38 "\n b01 y\n"));
 }
 catalogue_override=NULL;
 printf("pager keeps a group's title with its separator and first row ok\n");
}
/* DBG-HELP-WINDOW-73: the help window (aw_helpwin.c). ONE SOURCE: its rows read back as the console list's lines
 * (" WORDS WHAT-IT-DOES" with the availability mark), so both styles show the same commands and explanations */
static int catalogue_rows(const char *prefix){
 FILE *f=fopen(catalogue_path,"rb");char line[512],*w;int n=0;size_t k=prefix?strlen(prefix):0;
 assert(f);
 while(fgets(line,sizeof line,f)){
  if(line[0]=='#' || line[0]=='\n' || line[0]=='\r' || !strncmp(line,"AWDC1",5))continue;
  w=strchr(line,'|');assert(w);w++;
  if(prefix && (strncmp(w,prefix,k) || (w[k]!='|' && w[k]!=' ')))continue;
  n++;
 }
 fclose(f);return n;
}
/* the whole list twice (this test's own memory, not the game's): config/debug-commands.txt is 90 KB and grows */
static char window_list[160000],console_list[160000];
/* the window's command rows as the console lines they come from: " WORDS TEXT", TEXT its rows joined at their spaces */
static int window_entries(char *out,size_t size){
 int i,kind,space,n=0,rows=AW_HelpWinRows();const char *words;char text[128];size_t used=0;
 out[0]=0;
 for(i=0;i<rows;i++){
  assert(AW_HelpWinRow(i,&kind,&words,text,sizeof text,&space));
  if(kind==AW_HELP_COMMAND){
   if(n)used+=snprintf(out+used,size-used,"\n");
   used+=snprintf(out+used,size-used," %s %s",words,text);n++;
  }else if(kind==AW_HELP_MORE)used+=snprintf(out+used,size-used,"%s%s",space?" ":"",text);
  assert(used<size);
 }
 if(n)used+=snprintf(out+used,size-used,"\n");
 assert(used<size);return n;
}
/* the console list's command lines (the only lines that start with a space) */
static int console_entries(const char *text,char *out,size_t size){
 const char *p=text,*e;int n=0;size_t used=0;
 out[0]=0;
 while(*p){
  e=strchr(p,'\n');if(!e)e=p+strlen(p);
  if(*p==' '){assert(used+(size_t)(e-p)+2<size);memcpy(out+used,p,(size_t)(e-p));used+=(size_t)(e-p);out[used++]='\n';out[used]=0;n++;}
  p=*e?e+1:e;
 }
 return n;
}
static byte help_screen[320*200];
static int drawn_at(int x,int y,const char *text){
 int k;for(k=0;k<drawn_count;k++)if(drawn[k].x==x && drawn[k].y==y && !strcmp(drawn[k].text,text))return 1;return 0;}
/* row ROW of the window drawn on the view's line at Y: a title or a note at x 10, a command's words at x 10 and what it
 * does at x 90 (the console letters, 4 pixels each, 3 wide and 5 high) */
static int row_drawn(int row,int y){
 int kind,space;const char *words;char text[128];
 assert(AW_HelpWinRow(row,&kind,&words,text,sizeof text,&space));
 if(kind==AW_HELP_BLANK)return 1;
 if(kind==AW_HELP_COMMAND)return drawn_at(10,y,words) && (!*text || drawn_at(90,y,text));
 return drawn_at(kind==AW_HELP_MORE?90:10,y,text);
}
static void help_window_checks(void){
 int rows,kind,space,k,n,opens,commands=catalogue_rows(NULL);const char *words;char text[128],want[96];
 /* closed: nothing drawn, nothing read */
 opens=catalogue_opens;assert(!AW_HelpWinActive() && aw_console_help_draw()==0 && !AW_HelpWinScreenMark() && opens==catalogue_opens);
 /* 1. the default (help type 2): dbg help from play opens the window and the console with it; no list is printed */
 typed("dbg help type 2");assert(help_style->value==2);
 key_dest=key_game;console_toggles=0;remote_on=0;gallery_omitted=1;
 printed[0]=0;typed("dbg help");
 assert(AW_HelpWinActive() && key_dest==key_console && console_toggles==1);
 assert(!strstr(printed,"AmiWind debug commands") && !strstr(printed,PAGER_LINE) && strstr(printed,"; Esc closes it\n"));
 snprintf(want,sizeof want,"Help window: %d commands in ",commands);assert(strstr(printed,want));
 rows=AW_HelpWinRows();assert(rows>commands && AW_HelpWinTop()==0 && AW_HelpWinVisible()==19);
 assert(AW_HelpWinRow(0,&kind,&words,text,sizeof text,&space) && kind==AW_HELP_NOTE && !words &&
        !strcmp(text,"Prefix: debug / dbg / amiwind debug"));
 assert(AW_HelpWinRow(rows-1,&kind,&words,text,sizeof text,&space) && kind==AW_HELP_NOTE &&
        !strcmp(text,"Noclip: look+WASD, E/Q vertical, Shift"));
 assert(!AW_HelpWinRow(rows,&kind,&words,text,sizeof text,&space));
 /* every row fits its column: a command's words in 19 letters (longer words take their row alone, what they do starts
  * on the next), what it does in 52, a title or a note in 72 */
 for(k=0;k<rows;k++){
  assert(AW_HelpWinRow(k,&kind,&words,text,sizeof text,&space));
  assert((int)strlen(text)<=(kind==AW_HELP_COMMAND || kind==AW_HELP_MORE?52:72));
  if(kind==AW_HELP_COMMAND)assert(strlen(words)<=19 || !*text);
  if(kind==AW_HELP_BLANK || kind==AW_HELP_GROUP)assert(!space);
 }
 /* 2. ONE SOURCE: the window's commands and explanations are the console list's lines, the gallery's marks and the
  * order included; and dbg help here lists in the console whatever the style */
 assert(window_entries(window_list,sizeof window_list)==commands);
 printed[0]=0;typed("dbg help here");assert(!AW_HelpWinActive());page_all();
 assert(strstr(printed,"AmiWind debug commands") && strstr(printed,"Prefix: debug / dbg / amiwind debug\n") &&
        strstr(printed,"Old names still work\n") && strstr(printed,"Noclip: look+WASD, E/Q vertical, Shift\n"));
 assert(console_entries(printed,console_list,sizeof console_list)==commands);
 assert(!strcmp(window_list,console_list));
 {char *p=window_list;int marks=0;while((p=strstr(p,"(not in this build)"))){marks++;p++;}assert(marks==4);}
 gallery_omitted=0;
 /* 3. the keys: the list keys of every list window (aw_listnav.h) scroll a row, a page, to the ends; every other key
  * is the window's while it is open; Esc closes it and the console stays (keys.c asks before its toggle) */
 opens=catalogue_opens;printed[0]=0;typed("dbg help win");
 assert(AW_HelpWinActive() && console_toggles==1 && key_dest==key_console && catalogue_opens==opens+2);
 rows=AW_HelpWinRows();
 {unsigned long mark=AW_HelpWinScreenMark();
  assert(mark && AW_ConsolePagerKey(K_DOWNARROW)==1 && AW_HelpWinTop()==1 && AW_HelpWinScreenMark()!=mark);
  mark=AW_HelpWinScreenMark();
  assert(AW_ConsolePagerKey('x')==1 && AW_ConsolePagerKey(K_ENTER)==1 && AW_HelpWinTop()==1 && AW_HelpWinScreenMark()==mark);}
 assert(AW_ConsolePagerKey(K_PGDN)==1 && AW_HelpWinTop()==20);
 assert(AW_ConsolePagerKey(K_MWHEELUP)==1 && AW_HelpWinTop()==19);
 assert(AW_ConsolePagerKey(K_MWHEELDOWN)==1 && AW_HelpWinTop()==20);
 assert(AW_ConsolePagerKey(K_PGUP)==1 && AW_HelpWinTop()==1);
 assert(AW_ConsolePagerKey(K_END)==1 && AW_HelpWinTop()==rows-19);
 assert(AW_ConsolePagerKey(K_DOWNARROW)==1 && AW_HelpWinTop()==rows-19);   /* the last row stays at the bottom */
 assert(AW_ConsolePagerKey(K_HOME)==1 && AW_HelpWinTop()==0);
 assert(AW_ConsolePagerKey(K_UPARROW)==1 && AW_HelpWinTop()==0);
 assert(catalogue_opens==opens+2);   /* the keys read nothing */
 assert(AW_ConsolePagerKey(K_ESCAPE)==1 && !AW_HelpWinActive() && !AW_HelpWinScreenMark() && key_dest==key_console);
 assert(AW_ConsolePagerKey(K_ESCAPE)==0);   /* closed: keys.c's Esc toggles the console as before */
 /* 4. drawn in the console's place: the title in the title bar, the rows in the console letters as the layout check
  * records them (what the screen report reads), a scroll bar, the grey line under the list; nothing from y 188 */
 vid.buffer=help_screen;vid.width=320;vid.height=200;vid.rowbytes=320;memset(help_screen,0,sizeof help_screen);
 typed("dbg help win");
 AW_LayoutRecording=&layout_record;drawn_count=0;title_drawn[0]=0;aw_title_bar=NULL;scrollbars=0;
 assert(aw_console_help_draw()==1 && !strcmp(title_drawn,"AmiWind Console Help"));
 assert(scrollbars==1 && scroll_total==AW_HelpWinRows() && scroll_top==0);
 for(k=0;k<19;k++)assert(row_drawn(k,22+k*8));
 assert(drawn_at(90,183,"Esc to exit, I for index, F to find"));   /* the keys (HELPWIN-SEARCH-TOPICS-73) */
 for(k=0;k<drawn_count;k++){
  assert(drawn[k].h==5 && drawn[k].x>=10 && drawn[k].x+drawn[k].w<=300);
  assert((drawn[k].y>=22 && drawn[k].y+5<=22+19*8) || drawn[k].y==183);
 }
 {int x,y,c,cmd=AW_UIColor(223,199,144),txt=AW_UIColor(196,196,196),grey=AW_UIColor(144,144,144),seen_cmd=0,seen_txt=0,seen_grey=0;
  for(y=0;y<200;y++)for(x=0;x<320;x++){
   if(!(c=help_screen[y*320+x]))continue;
   assert(y<188);
   if(c==cmd){seen_cmd++;assert(x>=10 && x<86);}       /* the commands in one colour, in their column */
   if(c==txt){seen_txt++;assert(x>=90 && x<298);}      /* what they do in another */
   if(c==grey){seen_grey++;assert(y>=183);}
  }
  assert(seen_cmd && seen_txt && seen_grey && cmd!=txt && cmd!=grey && txt!=grey);}
 /* the title in the original title bar when there is one (the game's font) */
 aw_title_bar=title_bar;title_drawn[0]=0;title_bars=0;
 assert(aw_console_help_draw()==1 && title_bars==1 && !strcmp(title_drawn,"AmiWind Console Help"));
 aw_title_bar=NULL;
 /* scrolled: the view starts at the row the keys moved to */
 assert(AW_ConsolePagerKey(K_PGDN)==1);drawn_count=0;
 assert(aw_console_help_draw()==1 && scroll_top==19);
 for(k=0;k<19;k++)assert(row_drawn(19+k,22+k*8));
 /* the console went up (toggled, a menu): the window closes and the console draws as before */
 key_dest=key_game;assert(aw_console_help_draw()==0 && !AW_HelpWinActive());
 key_dest=key_console;AW_LayoutRecording=NULL;
 /* 5. dbg help WORD: the commands it starts (cast: every cast row under its group's title, no notes), else the whole
  * list at the group it names (audio; lighting: SKY / LIGHTING); neither: said, and nothing opens */
 typed("dbg help cast");
 assert(AW_HelpWinActive() && AW_HelpWinTop()==0);
 n=0;
 for(k=0;k<AW_HelpWinRows();k++){
  AW_HelpWinRow(k,&kind,&words,text,sizeof text,&space);
  assert(kind!=AW_HELP_NOTE);
  if(kind==AW_HELP_COMMAND){assert(!strncmp(words,"cast",4) && (!words[4] || words[4]==' '));n++;}
 }
 assert(n==catalogue_rows("cast") && n>=2);
 assert(AW_HelpWinRow(0,&kind,&words,text,sizeof text,&space) && kind==AW_HELP_GROUP && !strcmp(text,"PLAYTESTING"));
 typed("dbg help audio");
 assert(AW_HelpWinActive() && AW_HelpWinRows()==rows && AW_HelpWinTop()>0);
 assert(AW_HelpWinRow(AW_HelpWinTop(),&kind,&words,text,sizeof text,&space) && kind==AW_HELP_GROUP && !strcmp(text,"AUDIO"));
 typed("dbg help LIGHTING");
 assert(AW_HelpWinRow(AW_HelpWinTop(),&kind,&words,text,sizeof text,&space) && kind==AW_HELP_GROUP &&
        !strcmp(text,"SKY / LIGHTING"));
 printed[0]=0;typed("dbg help zzzz");
 assert(!AW_HelpWinActive() && strstr(printed,"No debug command starts with \"zzzz\" and no group is named so"));
 /* 6. dbg help here WORD: the group in the console */
 printed[0]=0;typed("dbg help here audio");page_all();
 assert(!AW_HelpWinActive() && strstr(printed,"\nAUDIO\n" DASHES38 "\n") && !strstr(printed,"\nVIDEO\n") &&
        !strstr(printed,"Prefix:"));
 /* 7. scripts and the remote console get the list, whatever the style; an asked window still opens */
 remote_on=1;printed[0]=0;typed("dbg help");
 assert(!AW_HelpWinActive() && strstr(printed,"AmiWind debug commands"));page_all();
 typed("dbg help win");assert(AW_HelpWinActive() && AW_ConsolePagerKey(K_ESCAPE)==1 && !AW_HelpWinActive());
 remote_on=0;
 /* 8. help type 1: the list; another type is refused and the style kept */
 typed("dbg help type 1");printed[0]=0;typed("dbg help");
 assert(!AW_HelpWinActive() && strstr(printed,"AmiWind debug commands"));page_all();
 printed[0]=0;typed("dbg help type 3");assert(help_style->value==1 && strstr(printed,"Usage: dbg help type 1 / 2"));
 typed("dbg help win");assert(AW_HelpWinActive());
 typed("dbg help type 2");assert(help_style->value==2);
 /* 9. dbg help mw closes the window and pages the original's commands; without the table: its error and no window */
 printed[0]=0;typed("dbg help mw");assert(!AW_HelpWinActive() && strstr(printed,"No mwconsole-help.txt in this image."));
 catalogue_missing=1;printed[0]=0;argc=2;args[0]="dbg";args[1]="help";debug_command();
 assert(!AW_HelpWinActive() && strstr(printed,"Debug catalogue missing/invalid"));
 catalogue_missing=0;key_dest=key_game;args[0]="dbg";
 printf("help window: %d commands, the same as the console list; keys, drawing, words, styles ok\n",commands);
}
/* HELPWIN-SEARCH-TOPICS-73: the catalogue's commands whose words or help hold TEXT by the list box's rule (as dbg tp's
 * place search), counted from the file */
static int catalogue_holding(const char *text){
 FILE *f=fopen(catalogue_path,"rb");char line[512],*w,*bar,*help;int n=0;
 assert(f);
 while(fgets(line,sizeof line,f)){
  if(line[0]=='#' || line[0]=='\n' || line[0]=='\r' || !strncmp(line,"AWDC1",5))continue;
  line[strcspn(line,"\r\n")]=0;
  w=strchr(line,'|');assert(w);w++;bar=strchr(w,'|');assert(bar);*bar=0;
  help=strchr(bar+1,'|');assert(help);help++;
  if(AW_ListBoxMatches(w,text) || AW_ListBoxMatches(help,text))n++;
 }
 fclose(f);return n;
}
/* the catalogue's groups, in its order (each group once: the catalogue is sorted so) */
static int catalogue_groups(char names[][32],int most){
 FILE *f=fopen(catalogue_path,"rb");char line[512],*bar;int n=0;
 assert(f);
 while(fgets(line,sizeof line,f)){
  if(line[0]=='#' || line[0]=='\n' || line[0]=='\r' || !strncmp(line,"AWDC1",5))continue;
  bar=strchr(line,'|');assert(bar);*bar=0;
  if(!n || strcmp(names[n-1],line)){assert(n<most && strlen(line)<32);snprintf(names[n++],32,"%.31s",line);}
 }
 fclose(f);return n;
}
static void keys_typed(const char *s){for(;*s;s++)assert(AW_ConsolePagerKey((unsigned char)*s)==1);}
/* the pointer to (X, Y): the window keeps it, the moves are the mouse's */
static void pointer_to(int x,int y){int px,py;AW_HelpWinPointer(&px,&py);assert(AW_HelpWinMouse(x-px,y-py)==1);}
static void draw_help(void){
 AW_LayoutRecording=&layout_record;drawn_count=0;aw_title_bar=NULL;scrollbars=0;
 assert(aw_console_help_draw()==1);AW_LayoutRecording=NULL;
}
/* row K's command words, or the command its text belongs to (NULL: a title, a note, a blank row) */
static const char *row_words(int k){
 int kind,space;const char *words;char text[128];
 for(;k>=0;k--){
  assert(AW_HelpWinRow(k,&kind,&words,text,sizeof text,&space));
  if(kind==AW_HELP_COMMAND)return words;
  if(kind!=AW_HELP_MORE)return NULL;
 }
 return NULL;
}
/* the row of the command WORDS in the rows, -1 none; the first row the view shows when it is put at ROW */
static int command_at(const char *words){
 int k,kind,space;const char *w;char text[128];
 for(k=0;k<AW_HelpWinRows();k++){
  assert(AW_HelpWinRow(k,&kind,&w,text,sizeof text,&space));
  if(kind==AW_HELP_COMMAND && !strcmp(w,words))return k;
 }
 return -1;
}
static int view_at(int row){int last=AW_HelpWinRows()-AW_HelpWinVisible();if(last<0)last=0;return row<last?row:last;}
static void help_find_index_checks(void){
 int all,k,n,kind,space,shown,topics,groups,sum,sounds,steps=-1,audio=-1,video=-1,commands=catalogue_rows(NULL);
 const char *words,*name;char text[128],want[96],first[64],picked[64],names[64][32];unsigned long mark;
 aw_worldui_sound=menu_sound;
 assert(aw_console_help_mouse==AW_HelpWinMouse && AW_HelpWinMouse(4,4)==0);   /* closed: the move is not the window's */
 assert(AW_HelpWinState()==AW_HELPWIN_CLOSED && AW_HelpWinTopicPicked()==-1);
 vid.buffer=help_screen;vid.width=320;vid.height=200;vid.rowbytes=320;
 typed("dbg help type 2");key_dest=key_game;remote_on=0;
 /* 1. it opens as before: every command, the groups as titles, the find empty, the grey line saying the keys */
 typed("dbg help");
 assert(AW_HelpWinActive() && AW_HelpWinState()==AW_HELPWIN_LIST && !*AW_HelpWinFind() && AW_HelpWinShown()==commands);
 all=AW_HelpWinRows();assert(AW_HelpWinVisible()==19 && !AW_HelpWinPicked());
 draw_help();assert(drawn_at(90,183,"Esc to exit, I for index, F to find") && scrollbars==1 && !drawn_at(10,22,"Find: _"));
 /* 2. F: the find line takes the keys (W, S, I and F are letters now); the rows start one row lower */
 mark=AW_HelpWinScreenMark();
 assert(AW_ConsolePagerKey('F')==1 && AW_HelpWinState()==AW_HELPWIN_FIND && AW_HelpWinVisible()==18 && AW_HelpWinRows()==all);
 assert(AW_HelpWinScreenMark()!=mark);
 draw_help();assert(drawn_at(10,22,"Find: _") && drawn_at(90,183,"Enter keeps the find, Esc clears it"));
 /* typing narrows the list to the commands whose words or text hold what was typed: the list box's rule, letters and
  * digits, any case, spaces and punctuation not counted (aw_listbox_rules.c AW_ListBoxMatches) */
 keys_typed("Step");
 shown=AW_HelpWinShown();
 assert(!strcmp(AW_HelpWinFind(),"Step") && shown==catalogue_holding("step") && shown>=2 && shown<commands);
 assert(AW_HelpWinRows()<all && AW_HelpWinTop()==0);
 n=0;
 for(k=0;k<AW_HelpWinRows();k++){
  assert(AW_HelpWinRow(k,&kind,&words,text,sizeof text,&space));
  assert(kind!=AW_HELP_NOTE);   /* no notes while finding */
  if(kind==AW_HELP_GROUP){   /* a group's title only over a command of its own */
   int next;const char *w;char t[128];
   assert(AW_HelpWinRow(k+1,&next,&w,t,sizeof t,&space) && next==AW_HELP_COMMAND);
  }
  if(kind==AW_HELP_COMMAND){n++;if(!strcmp(words,"footsteps"))steps=k;}
 }
 assert(n==shown && steps>0);
 assert(AW_HelpWinRow(0,&kind,&words,text,sizeof text,&space) && kind==AW_HELP_GROUP);
 draw_help();
 assert(drawn_at(10,22,"Find: Step_"));
 snprintf(want,sizeof want,"%d of %d commands",shown,commands);assert(drawn_at(304-6-4*(int)strlen(want),22,want));
 for(k=0;k<18 && k<AW_HelpWinRows();k++)assert(row_drawn(k,30+k*8));
 /* the same with other cases, spaces and punctuation */
 assert(AW_ConsolePagerKey(K_BACKSPACE)==1 && AW_ConsolePagerKey(K_BACKSPACE)==1 && !strcmp(AW_HelpWinFind(),"St"));
 assert(AW_HelpWinShown()==catalogue_holding("st") && AW_HelpWinShown()>shown);   /* Backspace widens it */
 keys_typed("-E p");assert(AW_HelpWinShown()==shown);
 /* nothing holds it: the list says so */
 keys_typed("zqx");assert(AW_HelpWinShown()==0 && AW_HelpWinRows()==0);
 draw_help();assert(drawn_at(10,30,"No command holds \"St-E pzqx\"") && scrollbars==0);
 for(k=0;k<3;k++)assert(AW_ConsolePagerKey(K_BACKSPACE)==1);
 assert(!strcmp(AW_HelpWinFind(),"St-E p") && AW_HelpWinShown()==shown);
 /* 3. Enter keeps the find: the keys scroll again, the grey line says Esc clears it */
 assert(AW_ConsolePagerKey(K_ENTER)==1 && AW_HelpWinState()==AW_HELPWIN_LIST && AW_HelpWinShown()==shown &&
        AW_HelpWinVisible()==18);
 draw_help();assert(drawn_at(10,22,"Find: St-E p") && drawn_at(74,183,"Esc clears the find, I for index, F to find"));
 snprintf(first,sizeof first,"%s",row_words(1));
 /* 4. the first Esc clears the find: the whole list again, at the first command the find showed; the second leaves */
 assert(AW_ConsolePagerKey(K_ESCAPE)==1 && AW_HelpWinActive() && !*AW_HelpWinFind() && AW_HelpWinRows()==all);
 assert(AW_HelpWinShown()==commands && AW_HelpWinVisible()==19 && AW_HelpWinTop()==view_at(command_at(first)));
 assert(AW_ConsolePagerKey(K_ESCAPE)==1 && !AW_HelpWinActive() && key_dest==key_console);
 /* 5. a click on a row keeps the find being typed and picks that command (Menu Click); Esc puts the whole list there */
 typed("dbg help win");keys_typed("f");keys_typed("sound");
 assert(AW_HelpWinState()==AW_HELPWIN_FIND && AW_HelpWinShown()==catalogue_holding("sound") && AW_HelpWinRows()>3);
 /* the last command shown that is not the first: the full list opens at it, not at the first */
 for(k=AW_HelpWinRows()<18?AW_HelpWinRows()-1:17;k>1 && (!row_words(k) || !strcmp(row_words(k),row_words(1)));k--);
 assert(k>1);snprintf(picked,sizeof picked,"%s",row_words(k));snprintf(first,sizeof first,"%s",row_words(1));
 pointer_to(40,30+k*8+2);
 sounds=menu_sounds;
 assert(AW_ConsolePagerKey(K_MOUSE1)==1 && AW_HelpWinState()==AW_HELPWIN_LIST && !strcmp(AW_HelpWinFind(),"sound"));
 assert(AW_HelpWinPicked() && !strcmp(AW_HelpWinPicked(),picked) && menu_sounds==sounds+1 && !strcmp(menu_sound_id,"Menu Click"));
 assert(AW_ConsolePagerKey(K_ESCAPE)==1 && AW_HelpWinRows()==all && command_at(picked)>=0 &&
        AW_HelpWinTop()==view_at(command_at(picked)) && AW_HelpWinTop()!=view_at(command_at(first)));
 assert(AW_ConsolePagerKey(K_ESCAPE)==1 && !AW_HelpWinActive());
 /* a click with the window closed is not the console's: the button's binding runs (keys.c); a waiting listing neither
  * pages nor ends on it */
 assert(AW_ConsolePagerKey(K_MOUSE1)==0);
 printed[0]=0;typed("dbg help here");assert(strstr(printed,PAGER_LINE) && AW_ConsolePagerKey(K_MOUSE1)==0);
 assert(AW_ConsolePagerKey(K_ENTER)==1);page_all();
 /* 6. I: the topic index, the groups as a list in the table's order with their commands; the group at the view's top
  * picked; the list keys move it, Enter opens the whole list at that group's title */
 groups=catalogue_groups(names,64);
 typed("dbg help win");
 assert(AW_ConsolePagerKey('i')==1 && AW_HelpWinState()==AW_HELPWIN_INDEX && AW_HelpWinTopicPicked()==0);
 topics=AW_HelpWinTopics();assert(topics==groups && topics>=8);
 for(k=sum=0;k<topics;k++){
  assert(AW_HelpWinTopic(k,&name,&n) && !strcmp(name,names[k]) && n>0);sum+=n;
  if(!strcmp(name,"AUDIO"))audio=k;   /* (none before: audio, video -1) */
  if(!strcmp(name,"VIDEO"))video=k;
 }
 assert(sum==commands && audio>0 && video>0 && !AW_HelpWinTopic(topics,&name,&n));
 draw_help();
 for(k=0;k<topics;k++){
  AW_HelpWinTopic(k,&name,&n);assert(drawn_at(10,22+k*8,name));
  snprintf(want,sizeof want,"%d commands",n);assert(drawn_at(304-6-4*(int)strlen(want),22+k*8,want));
 }
 assert(drawn_at(78,183,"Enter opens a topic, Esc back to the list"));
 assert(AW_ConsolePagerKey(K_DOWNARROW)==1 && AW_HelpWinTopicPicked()==1);
 assert(AW_ConsolePagerKey('s')==1 && AW_HelpWinTopicPicked()==2);
 assert(AW_ConsolePagerKey(K_END)==1 && AW_HelpWinTopicPicked()==topics-1);
 assert(AW_ConsolePagerKey(K_HOME)==1 && AW_HelpWinTopicPicked()==0);
 for(k=0;k<audio;k++)assert(AW_ConsolePagerKey(K_DOWNARROW)==1);
 assert(AW_ConsolePagerKey(K_ENTER)==1 && AW_HelpWinState()==AW_HELPWIN_LIST && AW_HelpWinRows()==all);
 assert(AW_HelpWinRow(AW_HelpWinTop(),&kind,&words,text,sizeof text,&space) && kind==AW_HELP_GROUP && !strcmp(text,"AUDIO"));
 /* the index again: the group at the view's top is picked; Esc goes back to the list where it was */
 k=AW_HelpWinTop();
 assert(AW_ConsolePagerKey('I')==1 && AW_HelpWinTopicPicked()==audio);
 assert(AW_ConsolePagerKey(K_ESCAPE)==1 && AW_HelpWinState()==AW_HELPWIN_LIST && AW_HelpWinTop()==k && AW_HelpWinActive());
 /* 7. the mouse: the topic under the pointer is picked, a click opens it (Menu Click) */
 assert(AW_ConsolePagerKey('i')==1);
 pointer_to(60,22+video*8+3);assert(AW_HelpWinTopicPicked()==video);
 sounds=menu_sounds;
 assert(AW_ConsolePagerKey(K_MOUSE1)==1 && AW_HelpWinState()==AW_HELPWIN_LIST && menu_sounds==sounds+1);
 assert(AW_HelpWinRow(AW_HelpWinTop(),&kind,&words,text,sizeof text,&space) && kind==AW_HELP_GROUP && !strcmp(text,"VIDEO"));
 /* the grey line's parts are buttons: I for index, Esc back to the list, F to find */
 pointer_to(90+13*4+2,184);sounds=menu_sounds;
 assert(AW_ConsolePagerKey(K_MOUSE1)==1 && AW_HelpWinState()==AW_HELPWIN_INDEX && menu_sounds==sounds+1);
 /* the click sound switched off (UI-CLICK-SOUND-TOGGLE-73): the button still works, silent; on again it clicks */
 click_on=0;sounds=menu_sounds;
 pointer_to(78+21*4+2,184);assert(AW_ConsolePagerKey(K_MOUSE1)==1 && AW_HelpWinState()==AW_HELPWIN_LIST);
 assert(menu_sounds==sounds);click_on=1;
 pointer_to(90+26*4+2,184);assert(AW_ConsolePagerKey(K_MOUSE1)==1 && AW_HelpWinState()==AW_HELPWIN_FIND);
 assert(menu_sounds==sounds+1);
 /* a click between the parts, or on a title, does nothing and plays nothing */
 pointer_to(90+20*4+2,184);sounds=menu_sounds;
 assert(AW_ConsolePagerKey(K_MOUSE1)==1 && AW_HelpWinState()==AW_HELPWIN_FIND && menu_sounds==sounds);
 /* W and S type while the find line takes the keys; the arrow keys still scroll */
 keys_typed("ws");assert(!strcmp(AW_HelpWinFind(),"ws"));
 assert(AW_ConsolePagerKey(K_BACKSPACE)==1 && AW_ConsolePagerKey(K_BACKSPACE)==1 && AW_HelpWinRows()==all);
 assert(AW_ConsolePagerKey(K_DOWNARROW)==1 && AW_HelpWinTop()==1 && AW_HelpWinState()==AW_HELPWIN_FIND);
 /* an empty find: the first Esc leaves the find line, the second the window */
 assert(AW_ConsolePagerKey(K_ESCAPE)==1 && AW_HelpWinState()==AW_HELPWIN_LIST && AW_HelpWinVisible()==19);
 assert(AW_ConsolePagerKey(K_ESCAPE)==1 && !AW_HelpWinActive());
 /* 8. dbg help find WORDS: the window with the find kept (scripts and the remote console too: it is asked for); find
  * alone: the find line ready; dbg help index: the index; the help type does not matter */
 key_dest=key_game;console_toggles=0;printed[0]=0;typed("dbg help find step");
 assert(AW_HelpWinActive() && key_dest==key_console && console_toggles==1 && AW_HelpWinState()==AW_HELPWIN_LIST);
 assert(!strcmp(AW_HelpWinFind(),"step") && AW_HelpWinShown()==shown);
 snprintf(want,sizeof want,"Help window: %d of %d commands hold \"step\"",shown,commands);assert(strstr(printed,want));
 typed("dbg help find menu click");   /* nothing holds it: the window says so in its list */
 assert(!strcmp(AW_HelpWinFind(),"menu click") && !AW_HelpWinShown() && !AW_HelpWinRows() && !catalogue_holding("menuclick"));
 typed("dbg help find");assert(AW_HelpWinState()==AW_HELPWIN_FIND && !*AW_HelpWinFind() && AW_HelpWinShown()==commands);
 typed("dbg help index");assert(AW_HelpWinState()==AW_HELPWIN_INDEX && AW_HelpWinTopicPicked()==0);
 printed[0]=0;typed("dbg help index audio");
 assert(strstr(printed,"Usage: dbg help index") && AW_HelpWinState()==AW_HELPWIN_INDEX);
 remote_on=1;typed("dbg help type 1");typed("dbg help find cast now");
 assert(AW_HelpWinActive() && !strcmp(AW_HelpWinFind(),"cast now") && AW_HelpWinShown()==catalogue_holding("castnow"));
 typed("dbg help type 2");remote_on=0;
 assert(AW_ConsolePagerKey(K_ESCAPE)==1 && AW_ConsolePagerKey(K_ESCAPE)==1 && !AW_HelpWinActive());
 aw_worldui_sound=NULL;key_dest=key_game;args[0]="dbg";
 printf("help window find and index: \"step\" %d of %d commands, %d topics, keys, clicks, sounds ok\n",shown,commands,topics);
}
/* Every catalogue entry, typed with no arguments, must reach exactly its
 * handler through the engine's translator: a broken or shadowed entry fails. */
static void every_entry_translates(void){
 FILE *f=fopen(catalogue_path,"rb");char line[512],words[160],handler[96],expect[112],output[160],*argv[16],*w;int argc,checked=0;
 assert(f);
 while(fgets(line,sizeof line,f)){
  char *bar1,*bar2,*bar3;size_t n=strlen(line);
  while(n && (line[n-1]=='\n' || line[n-1]=='\r'))line[--n]=0;
  if(!n || line[0]=='#' || !strcmp(line,"AWDC1"))continue;
  bar1=strchr(line,'|');bar2=bar1?strchr(bar1+1,'|'):NULL;bar3=bar2?strchr(bar2+1,'|'):NULL;
  assert(bar1 && bar2 && bar3);
  *bar2=0;*bar3=0;snprintf(words,sizeof words,"%s",bar1+1);snprintf(handler,sizeof handler,"%s",bar2+1);
  argv[0]="dbg";argc=1;
  for(w=strtok(words," ");w && argc<16;w=strtok(NULL," "))argv[argc++]=w;
  /* dbg help alone is the help itself (2: the window or the list, DBG-HELP-WINDOW-73); dbg help WORD reaches its row */
  if(!strcmp(bar1+1,"help")){assert(!strcmp(handler,"aw_console_help") && AW_DebugTranslate(argc,argv,output,sizeof(output))==2);
   checked++;continue;}
  /* dbg fog rule / dbg cut groups print aw_cull with no argument (switch bits) */
  snprintf(expect,sizeof expect,"%s%s\n",handler,
       !strcmp(bar1+1,"characterchange")?" appearance":!strcmp(bar1+1,"inventory grant")?" grant":
       !strcmp(bar1+1,"give weapons")?" give weapons":!strcmp(bar1+1,"give spell")?" give spell":
       (!strcmp(bar1+1,"give") || !strcmp(bar1+1,"additem"))?" give":
       (!strcmp(bar1+1,"give money") || !strcmp(bar1+1,"give coin") || !strcmp(bar1+1,"give rich"))?" give money":
       (!strcmp(bar1+1,"noburden") || !strcmp(bar1+1,"unburdened") || !strcmp(bar1+1,"noweight"))?" noburden":
       !strcmp(bar1+1,"vanish")?" vanish":   /* DBG-VANISH-72: the god command's vanish word */
       !strcmp(bar1+1,"vanish photo")?" vanish photo":   /* DBG-VANISH-PHOTO-MODE-72: with photo mode */
       !strcmp(bar1+1,"quietconsole")?" silent":   /* DEBUG-TEXT-STREAM-SWITCH-73: dbg consolestream silent */
       (!strcmp(bar1+1,"setlvl") || !strcmp(bar1+1,"setlevel"))?" setlevel":
       (!strcmp(bar1+1,"maxstats") || !strcmp(bar1+1,"maxstat"))?" max":
       (!strcmp(bar1+1,"restorestats") || !strcmp(bar1+1,"restore stats") || !strcmp(bar1+1,"stats restore"))?" restore":
       (!strcmp(bar1+1,"torch") || !strcmp(bar1+1,"dbgtorch") || !strcmp(bar1+1,"debugtorch") ||
        !strcmp(bar1+1,"give dbgtorch") || !strcmp(bar1+1,"give debugtorch"))?" give debugtorch":
       !strcmp(bar1+1,"door roulette")?" roulette":!strcmp(bar1+1,"doorlocks")?" locks":
       !strcmp(bar1+1,"date")?" date":
       !strcmp(bar1+1,"oldplaces")?" actors oldplaces":   /* OUTDOOR-CREATURES-REGRESSION-66: the saves' outdoor places */
       !strcmp(bar1+1,"creatures")?" actors creatures":!strcmp(bar1+1,"mwscript")?" about":
       !strcmp(bar1+1,"mwscript stats")?" stats":!strcmp(bar1+1,"mwscript result")?" result":
       !strcmp(bar1+1,"mwscript global")?" global":   /* the compiled scripts' command's global word, its own row */
       !strcmp(bar1+1,"werewolf")?" werewolf":   /* WEREWOLF-BODY-63: the compiled scripts' command's werewolf words */
       /* DBG-QUEST-STAGES-69: the compiled scripts' command's quest words, dbg quests the same */
       (!strcmp(bar1+1,"quest") || !strcmp(bar1+1,"quests"))?" quest":
       !strcmp(bar1+1,"kill")?" actors killpick":
       !strcmp(bar1+1,"spawn")?" actors spawn":!strcmp(bar1+1,"despawn")?" actors despawnpick":
       !strcmp(bar1+1,"travelend")?" actors ambient travelend":   /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 */
       !strcmp(bar1+1,"weapon")?" box weapon":!strcmp(bar1+1,"gear")?" box gear":
       /* GEAR-DURABILITY-REPAIR-PLAY-73: the inventory command's repair and condition words */
       !strcmp(bar1+1,"repair")?" repair":!strcmp(bar1+1,"condition")?" condition":
       !strcmp(bar1+1,"soulgem")?" soulgem":   /* ENCHANTING-61: the inventory command's soul gem words */
       (!strcmp(bar1+1,"set race") || !strcmp(bar1+1,"set playerrace"))?" playerrace":
       !strcmp(bar1+1,"pan cam")?" pan":
       !strcmp(bar1+1,"goto roads")?" roads":         /* WALK-STUCK-NEAREST-ROAD-77: dbg goto's settings of its plans over the
                                                       * roads, kept */
       !strcmp(bar1+1,"goto waypoint")?" waypoint":   /* DBG-READMAP-ROUTE-77: dbg goto's waypoint word, kept */
       !strcmp(bar1+1,"combat hit")?" hit":   /* PLAYER-READY-MOVEMENT-39: the test blow, its own row */
       !strcmp(bar1+1,"combat ways")?" ways":   /* ARCHER-WAITS-UNDER-PLAYER-79: the ways over a room's path grid */
       !strcmp(bar1+1,"combat melee")?" melee":"");   /* PLAYER-MELEE-MISSES-LOW-CREATURE-73: the hit mode, its own row */
  /* DBG-SUPERSPEED-62: the camera and cast words keep their own word; a bare switch with a state gets the other
   * value (every setting reads 0 here: "1" for a setting, "on" for a command); fog rule / cut groups flip a bit */
  {char *sub=strchr(bar1+1,' ');const char *state;
   if(sub && ((!strcmp(handler,"aw_camera") && !strncmp(bar1+1,"camera ",7)) ||
              (!strcmp(handler,"aw_magicfx") && !strncmp(bar1+1,"cast ",5)) ||
              (!strcmp(handler,"aw_cam") && !strncmp(bar1+1,"cam ",4)) ||
              /* dbg gym cast / jump / menu / ring / run / spawn / stop: the gym's station word (DBG-SUBWORD-ROUTE-DROPPED-62,
               * v0.0.74-dev1: this check expected it dropped, as the route did) */
              (!strcmp(handler,"aw_gym") && !strncmp(bar1+1,"gym ",4)) ||
              /* dbg help here / type / win / window: the help command's word (DBG-HELP-WINDOW-73) */
              (!strcmp(handler,"aw_console_help") && !strncmp(bar1+1,"help ",5)) ||
              /* dbg inventory use / equip, dbg magic select: the word after the window's (DBG-WINDOW-KEYS-75) */
              !strcmp(handler,"aw_winkeys")))
       snprintf(expect,sizeof expect,"%s%s\n",handler,sub);
   /* dbg exitmenu, dbg menurows: the window keys command's menu words, a row of one word, keep it
    * (DBG-NEWGAME-MAINMENU-ALIASES-77; dbg menu pick is aw_winkeys pick above) */
   if(!sub && !strcmp(handler,"aw_winkeys"))snprintf(expect,sizeof expect,"%s %s\n",handler,bar1+1);
   if(AW_DebugPureToggle(bar3+1) && (state=AW_DebugToggleState(bar1+1,handler))!=NULL){
       expect[strlen(expect)-1]=0;strcat(expect,!strcmp(state,handler)?" 1\n":" on\n");}
   if(!strcmp(handler,"aw_cull") && (!strcmp(bar1+1,"fog rule") || !strcmp(bar1+1,"cut groups")))
       snprintf(expect,sizeof expect,"aw_cull %d\n",(int)cull_value|(bar1[1]=='f'?AW_CULL_FOG_RULE:AW_CULL_GROUPS));}
  if(AW_DebugTranslate(argc,argv,output,sizeof(output))!=1 || strcmp(output,expect)){
   /* flushed: assert aborts, and a buffered line never reaches the gate's trace (gate 18216) */
   printf("catalogue entry does not reach its handler: dbg %s -> %s (got %s)\n",bar1+1,handler,output);fflush(stdout);
   assert(0);
  }
  checked++;
 }
 fclose(f);assert(checked>=100);
 printf("every catalogue entry reaches its handler: %d\n",checked);
}
/* DBG-SUBWORD-ROUTE-DROPPED-62: a row "A B ..." whose handler is also the handler of the row "A" must reach it as a
 * different command line than "A" does, typed bare; the same line means the route dropped the row's own word and the
 * row is dead (v0.0.74-dev1: dbg gym spawn, ring, menu, run, jump, cast and stop all reached the gym as plain aw_gym,
 * and dbg gym spawn mudcrab as aw_gym mudcrab). The check above could not see it: it wrote the dropped word in as
 * expected. This one needs no list of commands. */
static void subword_rows_differ(void){
 static char words[400][48],handler[400][48];
 FILE *f=fopen(catalogue_path,"rb");char line[512],a[48],b[48],out_long[160],out_short[160],*argv[16],*w;
 int rows=0,i,k,argc,checked=0,r_long,r_short;
 assert(f);
 while(fgets(line,sizeof line,f) && rows<400){
  char *bar1,*bar2,*bar3;size_t n=strlen(line);
  while(n && (line[n-1]=='\n' || line[n-1]=='\r'))line[--n]=0;
  if(!n || line[0]=='#' || !strcmp(line,"AWDC1"))continue;
  bar1=strchr(line,'|');bar2=bar1?strchr(bar1+1,'|'):NULL;bar3=bar2?strchr(bar2+1,'|'):NULL;
  assert(bar1 && bar2 && bar3);*bar2=0;*bar3=0;
  snprintf(words[rows],sizeof words[0],"%s",bar1+1);snprintf(handler[rows],sizeof handler[0],"%s",bar2+1);rows++;
 }
 fclose(f);
 for(i=0;i<rows;i++){
  char *space=strchr(words[i],' ');
  if(!space)continue;
  snprintf(a,sizeof a,"%.*s",(int)(space-words[i]),words[i]);
  for(k=0;k<rows;k++)if(!strcmp(words[k],a) && !strcmp(handler[k],handler[i]))break;
  if(k==rows)continue;
  snprintf(b,sizeof b,"%s",words[i]);
  argv[0]="dbg";argc=1;for(w=strtok(b," ");w && argc<16;w=strtok(NULL," "))argv[argc++]=w;
  r_long=AW_DebugTranslate(argc,argv,out_long,sizeof(out_long));
  argv[0]="dbg";argv[1]=a;
  r_short=AW_DebugTranslate(2,argv,out_short,sizeof(out_short));
  if(r_long==1 && r_short==1 && !strcmp(out_long,out_short)){
   printf("a row reaches its handler as its first word's row does (its own word dropped): dbg %s and dbg %s -> %s",
          words[i],a,out_long);assert(0);
  }
  checked++;
 }
 assert(checked>=20);
 printf("every row with more words reaches its handler apart from its first word's row: %d\n",checked);
}
/* the dbg line ARGV routes to EXPECT (NULL: refused); the route is printed when it does not */
static void route_is(int argc,char **argv,const char *expect){
 char out[160];int r=AW_DebugTranslate(argc,argv,out,sizeof out);
 if(expect?r!=1 || strcmp(out,expect):r!=0){
   printf("dbg %s %s %s: %d \"%s\"\n",argv[1],argc>2?argv[2]:"",argc>3?argv[3]:"",r,r==1?out:"");assert(0);
 }
}
int main(int count,char **values){
 char output[160];byte atlas[16384];int i;
 char *compass[]={"dbg","compass","true"};
 assert(count==2);catalogue_path=values[1];
 every_entry_translates();
 subword_rows_differ();
 { /* DBG-SUBWORD-ROUTE-DROPPED-62 (v0.0.74-dev1): the gym's station words reach it with what follows them */
   char *spawn[]={"dbg","gym","spawn","mudcrab"},*ring[]={"dbg","gym","ring","strike","10"},*menu[]={"dbg","gym","menu"},
        *log[]={"dbg","gym","log","on","wolf"};
   assert(AW_DebugTranslate(4,spawn,output,sizeof output)==1 && !strcmp(output,"aw_gym spawn mudcrab\n"));
   assert(AW_DebugTranslate(5,ring,output,sizeof output)==1 && !strcmp(output,"aw_gym ring strike 10\n"));
   assert(AW_DebugTranslate(3,menu,output,sizeof output)==1 && !strcmp(output,"aw_gym menu\n"));
   assert(AW_DebugTranslate(5,log,output,sizeof output)==1 && !strcmp(output,"aw_gym log on wolf\n"));
   ring[4]="10;quit";assert(AW_DebugTranslate(5,ring,output,sizeof output)==0);
 }
 { /* DBG-NOCLIP-USE-PROMPT-HIDDEN-75: dbg noclip turns noclip the other way and dbg noclip on / off set it (host_cmd.c
    * Host_Noclip_f reads the word, AW_NoclipWanted); dbg noclip use prints the use line's setting and dbg noclip use
    * on / off sets it (aw_noclip_use: the toggle words become 1 and 0, another word is refused) */
   char *noclip[]={"dbg","noclip","on"},*use[]={"dbg","noclip","use","on"};
   route_is(2,noclip,"noclip\n");
   route_is(3,noclip,"noclip on\n");
   noclip[2]="off";route_is(3,noclip,"noclip off\n");
   route_is(3,use,"aw_noclip_use\n");
   route_is(4,use,"aw_noclip_use 1\n");
   use[3]="off";route_is(4,use,"aw_noclip_use 0\n");
   use[3]="maybe";route_is(4,use,NULL);
 }
 { /* DBG-NEWGAME-MAINMENU-ALIASES-77: the reset commands' other names reach them with their word; the menu's words
    * reach the window keys command with theirs, a label of two words quoted again as one */
   char *newgame[]={"dbg","newgame","skipintro"},*back[]={"dbg","backtomainmenu"},*mainmenu[]={"dbg","mainmenu"},
        *pick[]={"dbg","menu","pick","New game"},*picks[]={"dbg","menu","pick","New","game"},*rows[]={"dbg","menurows"},
        *exitmenu[]={"dbg","exitmenu"};
   route_is(2,newgame,"aw_complete_game_restart\n");
   route_is(3,newgame,"aw_complete_game_restart skipintro\n");
   route_is(2,back,"aw_restart_game\n");
   route_is(2,mainmenu,"aw_restart_game\n");
   route_is(4,pick,"aw_winkeys pick \"New game\"\n");
   route_is(5,picks,"aw_winkeys pick New game\n");
   route_is(2,rows,"aw_winkeys menurows\n");
   route_is(2,exitmenu,"aw_winkeys exitmenu\n");
   pick[3]="x;quit";route_is(4,pick,NULL);
 }
 { /* AUTODIALOGUE-STEP-EQUALS-REFUSED-74: a guided step's TOPIC=INFO passes the autodialogue route as typed (its docs'
    * own form); '=' stays refused everywhere else, and a separator after it is refused there too */
   char *talk[]={"dbg","autodialogue","id","fargoth","walk","guided","ring=22579"},*other[]={"dbg","spawn","a=b"};
   assert(AW_DebugTranslate(7,talk,output,sizeof output)==1 &&
          !strcmp(output,"aw_autodialogue id fargoth walk guided ring=22579\n"));
   talk[6]="ring=22579;quit";assert(AW_DebugTranslate(7,talk,output,sizeof output)==0);
   talk[6]="ring=\"x\"";assert(AW_DebugTranslate(7,talk,output,sizeof output)==0);
   assert(AW_DebugTranslate(3,other,output,sizeof output)==0);
 }
 { /* RECORDER-MACRO-NAME-SLASH-REFUSED-74: a recorded macro's TYPE/NAME passes the recorder's route as typed: the begin,
    * frames and end steps the recorder writes into its .awdbg and dbg recorder repeat; '/' stays refused everywhere
    * else, and a separator after it is refused there too */
   char *begin[]={"dbg","recorder","begin","mechanics/tooling/recorded_sample"},
        *frames[]={"dbg","recorder","frames","mechanics/tooling/recorded_sample","0","3"},
        *repeat[]={"dbg","recorder","repeat","mechanics/tooling/recorded_sample","here"},*other[]={"dbg","spawn","a/b"};
   assert(AW_DebugTranslate(4,begin,output,sizeof output)==1 &&
          !strcmp(output,"aw_recorder begin mechanics/tooling/recorded_sample\n"));
   assert(AW_DebugTranslate(6,frames,output,sizeof output)==1 &&
          !strcmp(output,"aw_recorder frames mechanics/tooling/recorded_sample 0 3\n"));
   assert(AW_DebugTranslate(5,repeat,output,sizeof output)==1 &&
          !strcmp(output,"aw_recorder repeat mechanics/tooling/recorded_sample here\n"));
   begin[3]="mechanics/tooling/x;quit";assert(AW_DebugTranslate(4,begin,output,sizeof output)==0);
   assert(AW_DebugTranslate(3,other,output,sizeof output)==0);
 }
 { /* AUTODIAL-STEP-COLON-SPLIT-BY-CONSOLE-74: Quake's parser makes ':' a word of its own, so the words a guided step
    * reaches the router as are these; with the line as typed (Cmd_Args) the route keeps each step whole, quoted for the
    * command. tests/aga_autodial_console_test.c runs the same through the real tokenizer, buffer and command. */
   char *split[]={"dbg","autodialogue","guided","topic",":","report_to_caius_cosades"},
        *info[]={"dbg","autodialogue","id","fargoth","walk","guided","topic",":","ring=22579","goodbye"},
        *gym[]={"dbg","gym","spawn","mudcrab"};char without[160];
   assert(AW_DebugTranslateArgs(6,split,"autodialogue guided topic:report_to_caius_cosades",output,sizeof output)==1 &&
          !strcmp(output,"aw_autodialogue guided \"topic:report_to_caius_cosades\"\n"));
   assert(AW_DebugTranslateArgs(10,info,"autodialogue id fargoth walk guided topic:ring=22579 goodbye",output,
                                sizeof output)==1 &&
          !strcmp(output,"aw_autodialogue id fargoth walk guided \"topic:ring=22579\" goodbye\n"));
   /* a quoted step and blanks around the words: the same steps; a // comment ends the line, as the parser's */
   assert(AW_DebugTranslateArgs(6,split,"  autodialogue \"guided\"   \"topic:report_to_caius_cosades\" // x",output,
                                sizeof output)==1 &&
          !strcmp(output,"aw_autodialogue guided \"topic:report_to_caius_cosades\"\n"));
   /* the words as the parser read them, without the typed line: ':' alone, which the command refuses (the v0.0.74-dev3
    * route); the route's own words differing from the tokenizer's: refused, never guessed */
   assert(AW_DebugTranslate(6,split,output,sizeof output)==1 &&
          !strcmp(output,"aw_autodialogue guided topic \":\" report_to_caius_cosades\n"));
   assert(AW_DebugTranslateArgs(6,split,"autodialogues guided topic:report_to_caius_cosades",output,sizeof output)==0);
   assert(AW_DebugTranslateArgs(6,split,NULL,output,sizeof output)==1 &&
          !strcmp(output,"aw_autodialogue guided topic \":\" report_to_caius_cosades\n"));
   /* no separator, quote or brace in a typed step */
   assert(AW_DebugTranslateArgs(6,split,"autodialogue guided topic:a;quit",output,sizeof output)==0);
   assert(AW_DebugTranslateArgs(6,split,"autodialogue guided topic:a\"b",output,sizeof output)==0);
   assert(AW_DebugTranslateArgs(6,split,"autodialogue guided topic:a{b}",output,sizeof output)==0);
   /* another route is read from its words, typed line or not */
   assert(AW_DebugTranslate(4,gym,without,sizeof without)==1);
   assert(AW_DebugTranslateArgs(4,gym,"gym spawn mudcrab",output,sizeof output)==1 && !strcmp(output,without));
 }
 { /* Numeric/name race aliases use one handler; quoted names retain one argument. */
   char *race[]={"dbg","set","race","1"};
   char *alias[]={"dbg","set","playerrace","High Elf"};
   char *split[]={"debug","set","race","High","Elf"};
   assert(AW_DebugTranslate(4,race,output,sizeof output)==1 && !strcmp(output,"aw_quickchar_set playerrace 1\n"));
   assert(AW_DebugTranslate(4,alias,output,sizeof output)==1 && !strcmp(output,"aw_quickchar_set playerrace \"High Elf\"\n"));
   assert(AW_DebugTranslate(5,split,output,sizeof output)==1 && !strcmp(output,"aw_quickchar_set playerrace High Elf\n"));
   alias[3]="Nord;quit";assert(AW_DebugTranslate(4,alias,output,sizeof output)==0);
 }
 {
  char *tracker[]={"dbg","shroomtracker","reset"};
  { /* DBG-KILL-60: dbg kill = the red crosshair pick, dbg kill REF = chim actors kill REF */
    char *pick[]={"dbg","kill"},*ref[]={"dbg","kill","331662"},*two[]={"dbg","kill","1","2"};
    assert(AW_DebugTranslate(2,pick,output,sizeof(output))==1 && !strcmp(output,"chim actors killpick\n"));
    assert(AW_DebugTranslate(3,ref,output,sizeof(output))==1 && !strcmp(output,"chim actors kill 331662\n"));
    assert(AW_DebugTranslate(4,two,output,sizeof(output))==0);
  }
  { /* DBG-SPAWN-MENU-67: dbg spawn [ID [model]] = chim actors spawn (a record id with spaces stays one word), at most two
     * words; dbg despawn = the red crosshair pick, dbg despawn all = every spawned one here, nothing else */
    char *sp[]={"dbg","spawn","cliff racer","model","more"},*de[]={"dbg","despawn","all","more"};
    assert(AW_DebugTranslate(2,sp,output,sizeof(output))==1 && !strcmp(output,"chim actors spawn\n"));
    assert(AW_DebugTranslate(3,sp,output,sizeof(output))==1 && !strcmp(output,"chim actors spawn \"cliff racer\"\n"));
    assert(AW_DebugTranslate(4,sp,output,sizeof(output))==1 && !strcmp(output,"chim actors spawn \"cliff racer\" model\n"));
    assert(!AW_DebugTranslate(5,sp,output,sizeof(output)));
    assert(AW_DebugTranslate(2,de,output,sizeof(output))==1 && !strcmp(output,"chim actors despawnpick\n"));
    assert(AW_DebugTranslate(3,de,output,sizeof(output))==1 && !strcmp(output,"chim actors despawn all\n"));
    assert(!AW_DebugTranslate(4,de,output,sizeof(output)));
    de[2]="fargoth";assert(!AW_DebugTranslate(3,de,output,sizeof(output)));
  }
  { /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 (v0.0.76): dbg travelend [openmw / old] = chim actors ambient travelend,
     * one word at most (alone it names the rule) */
    char *te[]={"dbg","travelend","openmw","more"};
    assert(AW_DebugTranslate(2,te,output,sizeof(output))==1 && !strcmp(output,"chim actors ambient travelend\n"));
    assert(AW_DebugTranslate(3,te,output,sizeof(output))==1 && !strcmp(output,"chim actors ambient travelend openmw\n"));
    te[2]="old";assert(AW_DebugTranslate(3,te,output,sizeof(output))==1 && !strcmp(output,"chim actors ambient travelend old\n"));
    assert(!AW_DebugTranslate(4,te,output,sizeof(output)));
  }
  { /* DBG-QUEST-STAGES-69: dbg quest [ID or words [N [quiet] / menu] / list [all]] = aw_mwscript_status quest ...; alone
     * the quest box; a word with an apostrophe stays one quoted word; dbg quests the same */
    char *q[]={"dbg","quest","MS_Lookout","20","quiet"},*w[]={"dbg","quest","Fargoth's","hiding"},*l[]={"dbg","quests","list","all"};
    assert(AW_DebugTranslate(2,q,output,sizeof(output))==1 && !strcmp(output,"aw_mwscript_status quest\n"));
    assert(AW_DebugTranslate(5,q,output,sizeof(output))==1 && !strcmp(output,"aw_mwscript_status quest MS_Lookout 20 quiet\n"));
    assert(AW_DebugTranslate(4,w,output,sizeof(output))==1 && !strcmp(output,"aw_mwscript_status quest \"Fargoth's\" hiding\n"));
    assert(AW_DebugTranslate(4,l,output,sizeof(output))==1 && !strcmp(output,"aw_mwscript_status quest list all\n"));
  }
  { /* DBG-CAM-PAN-TRACK-68: dbg cam pan / dbg pan cam (the alias) and dbg cam track keep their word; the words after
     * them, a negative angle and the off a session script ends a shot with, reach the camera marks command */
    char *pan[]={"dbg","cam","pan","180","5"},*alias[]={"dbg","pan","cam","-90","2","speed","10"},
         *track[]={"dbg","cam","track","40","to","sn1","4"},*off[]={"dbg","cam","track","off"},*orbit[]={"dbg","cam","orbit","off"};
    assert(AW_DebugTranslate(5,pan,output,sizeof(output))==1 && !strcmp(output,"aw_cam pan 180 5\n"));
    assert(AW_DebugTranslate(3,pan,output,sizeof(output))==1 && !strcmp(output,"aw_cam pan\n"));
    assert(AW_DebugTranslate(7,alias,output,sizeof(output))==1 && !strcmp(output,"aw_cam pan -90 2 speed 10\n"));
    assert(AW_DebugTranslate(3,alias,output,sizeof(output))==1 && !strcmp(output,"aw_cam pan\n"));
    assert(AW_DebugTranslate(7,track,output,sizeof(output))==1 && !strcmp(output,"aw_cam track 40 to sn1 4\n"));
    assert(AW_DebugTranslate(4,off,output,sizeof(output))==1 && !strcmp(output,"aw_cam track off\n"));
    assert(AW_DebugTranslate(4,orbit,output,sizeof(output))==1 && !strcmp(output,"aw_cam orbit off\n"));
    pan[3]="180;quit";assert(AW_DebugTranslate(5,pan,output,sizeof(output))==0);
  }
  assert(AW_DebugTranslate(2,tracker,output,sizeof(output))==1 && !strcmp(output,"aw_shroomtracker\n"));
  { /* DBG-TOGGLE-WORDS-31: toggle words reach settings as 1/0; commands keep their words. */
    char *fog[3]={"dbg","fog","on"},*fill[4]={"dbg","skyline","fill","Off"},*guard[3]={"dbg","guardtorch","on"};
    assert(AW_DebugTranslate(3,fog,output,sizeof(output))==1 && !strcmp(output,"aw_fog 1\n"));
    fog[2]="off";assert(AW_DebugTranslate(3,fog,output,sizeof(output))==1 && !strcmp(output,"aw_fog 0\n"));
    fog[2]="0.5";assert(AW_DebugTranslate(3,fog,output,sizeof(output))==1 && !strcmp(output,"aw_fog 0.5\n"));
    assert(AW_DebugTranslate(4,fill,output,sizeof(output))==1 && !strcmp(output,"aw_skyline_fill 0\n"));
    assert(AW_DebugTranslate(3,guard,output,sizeof(output))==1 && !strcmp(output,"aw_guardtorch on\n"));
  }
  { /* CHIM-BRIDGE-POP-PIECES-44: the fog rule and whole-structure cuts are bits
     * of aw_cull (8, 16); the far test in the low bits is kept. */
    char *rule[4]={"dbg","fog","rule","on"},*groups[4]={"dbg","cut","groups","1"};
    cull_value=4;assert(AW_DebugTranslate(4,rule,output,sizeof(output))==1 && !strcmp(output,"aw_cull 12\n"));
    cull_value=12;assert(AW_DebugTranslate(4,groups,output,sizeof(output))==1 && !strcmp(output,"aw_cull 28\n"));
    cull_value=28;rule[3]="off";assert(AW_DebugTranslate(4,rule,output,sizeof(output))==1 && !strcmp(output,"aw_cull 20\n"));
    cull_value=1;groups[3]="false";assert(AW_DebugTranslate(4,groups,output,sizeof(output))==1 && !strcmp(output,"aw_cull 1\n"));
    rule[3]="maybe";assert(AW_DebugTranslate(4,rule,output,sizeof(output))==0);
    cull_value=4;
  }
  { /* dbg god / dbg godmode: one handler, the usual toggle words reach it unchanged. */
    char *god[3]={"dbg","god","true"},*mode[3]={"dbg","godmode","off"};
    assert(AW_DebugTranslate(3,god,output,sizeof(output))==1 && !strcmp(output,"aw_godmode true\n"));
    assert(AW_DebugTranslate(3,mode,output,sizeof(output))==1 && !strcmp(output,"aw_godmode off\n"));
    assert(AW_DebugTranslate(2,mode,output,sizeof(output))==1 && !strcmp(output,"aw_godmode\n"));
  }
  { /* dbg mwscript [on|off] (DBG-MWSCRIPT-SILENT-56): the status handler takes the switch and answers; alone: about */
    char *mw[3]={"dbg","mwscript","on"};
    assert(AW_DebugTranslate(3,mw,output,sizeof(output))==1 && !strcmp(output,"aw_mwscript_status on\n"));
    mw[2]="off";assert(AW_DebugTranslate(3,mw,output,sizeof(output))==1 && !strcmp(output,"aw_mwscript_status off\n"));
    assert(AW_DebugTranslate(2,mw,output,sizeof(output))==1 && !strcmp(output,"aw_mwscript_status about\n"));
    mw[2]="status";assert(AW_DebugTranslate(3,mw,output,sizeof(output))==1 && !strcmp(output,"aw_mwscript_status\n"));
  }
  { /* dbg mwscript result TOPIC NPC [N] (MWSCRIPT-PLAYER-CONTROL-62): quoted topics and ids keep their spaces and
     * apostrophes; a fourth word and a command separator are refused */
    char *res[6]={"dbg","mwscript","result","little advice","fargoth","2"};
    assert(AW_DebugTranslate(6,res,output,sizeof(output))==1 &&
           !strcmp(output,"aw_mwscript_status result \"little advice\" fargoth 2\n"));
    assert(AW_DebugTranslate(5,res,output,sizeof(output))==1 &&
           !strcmp(output,"aw_mwscript_status result \"little advice\" fargoth\n"));
    res[3]="Dagoth's";assert(AW_DebugTranslate(5,res,output,sizeof(output))==1 &&
           !strcmp(output,"aw_mwscript_status result \"Dagoth's\" fargoth\n"));
    res[4]="fargoth;quit";assert(!AW_DebugTranslate(5,res,output,sizeof(output)));
    res[4]="fargoth\"";assert(!AW_DebugTranslate(5,res,output,sizeof(output)));
  }
  { /* a quoted record ID with a space reaches every command route as one quoted argument (dbg npcs talk "agronian
     * guy" was refused as an unknown debug command); separators and quotes stay refused; a setting takes no spaces */
    char *talk[4]={"dbg","npcs","talk","agronian guy"},*fog[3]={"dbg","fog","on off"};
    assert(AW_DebugTranslate(4,talk,output,sizeof(output))==1 && !strcmp(output,"aw_npcs talk \"agronian guy\"\n"));
    talk[3]="agronian";assert(AW_DebugTranslate(4,talk,output,sizeof(output))==1 && !strcmp(output,"aw_npcs talk agronian\n"));
    talk[3]="agronian guy;quit";assert(!AW_DebugTranslate(4,talk,output,sizeof(output)));
    talk[3]="agronian \"guy";assert(!AW_DebugTranslate(4,talk,output,sizeof(output)));
    assert(!AW_DebugTranslate(3,fog,output,sizeof(output)));
  }
  { /* dbg music on|off (ENGINE-MUSIC-NO-OFF-SWITCH-36): the stream status handler takes the switch words. */
    char *music[3]={"dbg","music","off"};
    assert(AW_DebugTranslate(3,music,output,sizeof(output))==1 && !strcmp(output,"aw_music_status off\n"));
    music[2]="1";assert(AW_DebugTranslate(3,music,output,sizeof(output))==1 && !strcmp(output,"aw_music_status 1\n"));
    /* DBG-SUPERSPEED-62: bare, the switch turns the other way: off (aw_music 0) gives on, on gives off; a setting
     * route (dbg fog) the other value; the camera and cast words are kept; superspeed turns itself */
    switch_value=0;assert(AW_DebugTranslate(2,music,output,sizeof(output))==1 && !strcmp(output,"aw_music_status on\n"));
    switch_value=1;assert(AW_DebugTranslate(2,music,output,sizeof(output))==1 && !strcmp(output,"aw_music_status off\n"));
    {char *fog[2]={"dbg","fog"},*parts[4]={"dbg","camera","parts","off"},*cast[3]={"dbg","cast","now"},
          *speed[2]={"dbg","superspeed"},*rule[3]={"dbg","fog","rule"};
     switch_value=2;assert(AW_DebugTranslate(2,fog,output,sizeof(output))==1 && !strcmp(output,"aw_fog 0\n"));
     switch_value=0;assert(AW_DebugTranslate(2,fog,output,sizeof(output))==1 && !strcmp(output,"aw_fog 1\n"));
     assert(AW_DebugTranslate(4,parts,output,sizeof(output))==1 && !strcmp(output,"aw_camera parts off\n"));
     assert(AW_DebugTranslate(3,parts,output,sizeof(output))==1 && !strcmp(output,"aw_camera parts on\n"));
     switch_value=1;assert(AW_DebugTranslate(3,parts,output,sizeof(output))==1 && !strcmp(output,"aw_camera parts off\n"));
     assert(AW_DebugTranslate(3,cast,output,sizeof(output))==1 && !strcmp(output,"aw_magicfx now\n"));
     assert(AW_DebugTranslate(2,speed,output,sizeof(output))==1 && !strcmp(output,"superspeed\n"));
     cull_value=4;assert(AW_DebugTranslate(3,rule,output,sizeof(output))==1 && !strcmp(output,"aw_cull 12\n"));
     cull_value=12;assert(AW_DebugTranslate(3,rule,output,sizeof(output))==1 && !strcmp(output,"aw_cull 4\n"));
     cull_value=4;switch_value=0;}
    /* the plain switch words only: another choice after them ("/ list", "/auto") is no switch */
    assert(AW_DebugPureToggle("[on/off, true/false or 1/0; no argument toggles] x") && AW_DebugPureToggle("on/off (after creation)"));
    assert(AW_DebugPureToggle("1/0 places in id1") && AW_DebugPureToggle("[0/1] once a second"));
    assert(!AW_DebugPureToggle("[on/off / list / groups]") && !AW_DebugPureToggle("[on/off/auto] all") &&
           !AW_DebugPureToggle("[0/1/2/3/4] once") && !AW_DebugPureToggle("[1 / 2; no argument shows]") && !AW_DebugPureToggle(""));
  }
  { /* Photo mode (dbg photomode / dbg killhud) and dbg crosshair(s): one handler each, words kept. */
    char *photo[3]={"dbg","photomode","off"},*kill[3]={"dbg","killhud","on"},*cross[3]={"dbg","crosshairs","on"};
    assert(AW_DebugTranslate(3,photo,output,sizeof(output))==1 && !strcmp(output,"aw_photomode off\n"));
    assert(AW_DebugTranslate(2,photo,output,sizeof(output))==1 && !strcmp(output,"aw_photomode\n"));
    assert(AW_DebugTranslate(3,kill,output,sizeof(output))==1 && !strcmp(output,"aw_photomode on\n"));
    assert(AW_DebugTranslate(2,kill,output,sizeof(output))==1 && !strcmp(output,"aw_photomode\n"));
    assert(AW_DebugTranslate(3,cross,output,sizeof(output))==1 && !strcmp(output,"aw_crosshair on\n"));
    cross[1]="crosshair";cross[2]="off";
    assert(AW_DebugTranslate(3,cross,output,sizeof(output))==1 && !strcmp(output,"aw_crosshair off\n"));
    assert(AW_DebugTranslate(2,cross,output,sizeof(output))==1 && !strcmp(output,"aw_crosshair\n"));
  }
  assert(!AW_DebugTranslate(3,tracker,output,sizeof(output))); /* Query only, no reset. */
  tracker[0]="debug";assert(AW_DebugTranslate(2,tracker,output,sizeof(output))==1);
  assert(!AW_DebugTranslate(2,tracker,output,8));
 }
 {
  char *picker[]={"dbg","shroompicker","reset"};
  assert(AW_DebugTranslate(2,picker,output,sizeof(output))==1 && !strcmp(output,"aw_shroompicker\n"));
  assert(!AW_DebugTranslate(3,picker,output,sizeof(output)));
  assert(!AW_DebugTranslate(2,picker,output,8));
  picker[0]="debug";assert(AW_DebugTranslate(2,picker,output,sizeof(output))==1);
  picker[2]="1";assert(AW_DebugTranslate(3,picker,output,sizeof(output))==1 && !strcmp(output,"aw_shroompicker 1\n"));
  picker[2]="10";assert(AW_DebugTranslate(3,picker,output,sizeof(output))==1);
  picker[2]="list";assert(AW_DebugTranslate(3,picker,output,sizeof(output))==1);
  picker[2]="0";assert(!AW_DebugTranslate(3,picker,output,sizeof(output)));
  picker[2]="11";assert(!AW_DebugTranslate(3,picker,output,sizeof(output)));
  picker[2]="9999999999999999999999999999";assert(!AW_DebugTranslate(3,picker,output,sizeof(output)));
  picker[2]="1;quit";assert(!AW_DebugTranslate(3,picker,output,sizeof(output)));
 }

 {
  char *radius[]={"dbg","torch","radius","192"};
  char *flame[]={"dbg","torch","flame","brightbase"};
  char *strength[]={"dbg","torch","strength","0.7"};
  char *torchtest[]={"dbg","torchtest","npc","clagius","clanler"};
  assert(AW_DebugTranslate(4,radius,output,sizeof(output))==1 && !strcmp(output,"aw_torch_radius_set 192\n"));
  assert(AW_DebugTranslate(4,flame,output,sizeof(output))==1 && !strcmp(output,"aw_torch_flame_set brightbase\n"));
  assert(AW_DebugTranslate(4,strength,output,sizeof(output))==1 && !strcmp(output,"aw_torch_strength_set 0.7\n"));
  assert(AW_DebugTranslate(2,torchtest,output,sizeof(output))==1 && !strcmp(output,"aw_torchtest\n"));
  assert(AW_DebugTranslate(5,torchtest,output,sizeof(output))==1 && !strcmp(output,"aw_torchtest npc clagius clanler\n"));
 }
 {
  char *scene[]={"dbg","tpscene","headselection"};
  assert(AW_DebugTranslate(2,scene,output,sizeof(output))==1 && !strcmp(output,"aw_tpscene\n"));
  assert(AW_DebugTranslate(3,scene,output,sizeof(output))==1 && !strcmp(output,"aw_tpscene headselection\n"));
  scene[2]="headselection;quit";assert(!AW_DebugTranslate(3,scene,output,sizeof(output)));
 }
 char *exact[]={"dbg","set","time","0630"};
 char *sky[]={"dbg","sky","off"};
 char *skytype[]={"dbg","skytype","2"};
 char *sun[]={"dbg","sun","on"};
 char *clouds[]={"dbg","clouds","on"};
 char *guardtorch[]={"dbg","guardtorch","auto"};
 char *starsky[]={"dbg","starsky","on"};
 char *nightsky[]={"dbg","nightsky","on"};
 char *cycle[]={"dbg","daynightcycle","on"};
 char *inputtrace[]={"dbg","inputtrace","on"};
 char *daygallery[]={"dbg","daycycle","gallery","off"};
 char *nightgallery[]={"dbg","nightgallery","here"};
 char *skyspeed[]={"dbg","skyspeed","0.0333333333"};
 const char *booleans[]={"1","0","true","false","on","off","TrUe","FaLsE"};
 char *hud_type[]={"dbg","hud","type","2"};
 char *gallery[]={"dbg","gallery","exit"};
 char *hors[]={"dbg","aw","hors","0"};
 char *hud[]={"dbg","hud","on"};
 char *shortform[]={"debug","reset","location","0"};
 char *longform[]={"amiwind","debug","reset","location","0"};
 char *toggle[]={"DeBuG","coords","TrUe"};
 char *abbr[]={"DbG","coords","on"};
 char *bad[]={"debug","coords","on;quit"};
 char *missing[]={"debug","reset"};
 char *help[]={"debug","help"};
 char *picker[]={"dbg","scene","change"};
 char *tp_map[]={"dbg","tp","map"};
 char *map_tp[]={"dbg","map","tp"};
 char *tp[]={"dbg","tp","balmora"};
 char *tp_menu[]={"amiwind","debug","tp","menu"};
 char *tp_xy[]={"dbg","tp","-14231","-76109"};
 char *tp_extra[]={"dbg","tp","-14231","-76109","1200","extra"};
 char *tp_xyz[]={"dbg","tp","-14231","-76109","1200"};
 char *tp_bad[]={"dbg","tp","balmora;quit"};
 char *fog[]={"dbg","fog","distance","400"};
 char *distance[]={"debug","draw","distance","500"};
 char *view[]={"debug","view","-20","30","40","90","-60"};
 char *playvid[]={"dbg","playvid","15"};
 assert(AW_DebugTranslate(2,nightgallery,output,sizeof(output))==1 && !strcmp(output,"aw_nightgallery\n"));
 assert(AW_DebugTranslate(3,nightgallery,output,sizeof(output))==1 && !strcmp(output,"aw_nightgallery here\n"));
 nightgallery[2]="off";assert(AW_DebugTranslate(3,nightgallery,output,sizeof(output))==1 && !strcmp(output,"aw_nightgallery off\n"));
 nightgallery[2]="here;quit";assert(AW_DebugTranslate(3,nightgallery,output,sizeof(output))==0);
 assert(AW_DebugTranslate(3,skyspeed,output,sizeof(output))==1 && !strcmp(output,"aw_skyspeed_set 0.0333333333\n"));
 assert(AW_DebugTranslate(3,daygallery,output,sizeof(output))==1 && !strcmp(output,"aw_daycycle_gallery\n"));
 assert(AW_DebugTranslate(4,daygallery,output,sizeof(output))==1 && !strcmp(output,"aw_daycycle_gallery off\n"));
 assert(AW_DebugTranslate(3,compass,output,sizeof(output))==1 && !strcmp(output,"amiwind_debug_compass true\n"));
 assert(AW_DebugTranslate(2,compass,output,sizeof(output))==1 && !strcmp(output,"amiwind_debug_compass\n"));
 assert(AW_BooleanCvar("aw_compass") && AW_BooleanCvar("aw_daynight") && AW_BooleanCvar("aw_daynightcycle"));
 assert(AW_BooleanCvar("aw_input_trace"));
 assert(AW_DebugTranslate(2,inputtrace,output,sizeof(output))==1 && !strcmp(output,"aw_input_trace\n"));
 assert(AW_BooleanCvar("aw_sun") && AW_BooleanCvar("aw_clouds"));
 assert(AW_BooleanCvar("aw_starsky") && AW_BooleanCvar("aw_nightsky"));
 assert(AW_BooleanCvar("guards_torch_cycle"));
 assert(AW_DebugTranslate(3,guardtorch,output,sizeof(output))==1 && !strcmp(output,"aw_guardtorch auto\n"));
 guardtorch[2]="on";assert(AW_DebugTranslate(3,guardtorch,output,sizeof(output))==1 && !strcmp(output,"aw_guardtorch on\n"));
 guardtorch[2]="off";assert(AW_DebugTranslate(3,guardtorch,output,sizeof(output))==1 && !strcmp(output,"aw_guardtorch off\n"));
 assert(AW_DebugTranslate(2,starsky,output,sizeof(output))==1 && !strcmp(output,"aw_starsky\n"));
 assert(AW_DebugTranslate(2,nightsky,output,sizeof(output))==1 && !strcmp(output,"aw_nightsky\n"));
 for(i=0;i<8;i++){
  char expected[80];cycle[2]=(char *)booleans[i];sprintf(expected,"aw_daynightcycle %s\n",booleans[i]);
  assert(AW_DebugTranslate(3,cycle,output,sizeof(output))==1 && !strcmp(output,expected));
  assert(AW_ParseBoolean(cycle[2])==(i%2==0));
  inputtrace[2]=(char *)booleans[i];sprintf(expected,"aw_input_trace %s\n",booleans[i]);
  assert(AW_DebugTranslate(3,inputtrace,output,sizeof(output))==1 && !strcmp(output,expected));
  starsky[2]=nightsky[2]=(char *)booleans[i];sprintf(expected,"aw_starsky %s\n",booleans[i]);
  assert(AW_DebugTranslate(3,starsky,output,sizeof(output))==1 && !strcmp(output,expected));
  sprintf(expected,"aw_nightsky %s\n",booleans[i]);
  assert(AW_DebugTranslate(3,nightsky,output,sizeof(output))==1 && !strcmp(output,expected));
  sun[2]=clouds[2]=(char *)booleans[i];sprintf(expected,"aw_sun %s\n",booleans[i]);
  assert(AW_DebugTranslate(3,sun,output,sizeof(output))==1 && !strcmp(output,expected));
  sprintf(expected,"aw_clouds %s\n",booleans[i]);
  assert(AW_DebugTranslate(3,clouds,output,sizeof(output))==1 && !strcmp(output,expected));
 }
 assert(AW_DebugTranslate(4,exact,output,sizeof(output))==1 && !strcmp(output,"aw_set_time 0630\n"));
 { /* LORE-DATE-FORMAT-62: dbg date reaches the clock command's date report */
  char *date[]={"dbg","date"};
  assert(AW_DebugTranslate(2,date,output,sizeof(output))==1 && !strcmp(output,"aw_set_time date\n"));
 }
 assert(AW_DebugTranslate(3,sky,output,sizeof(output))==1 && !strcmp(output,"aw_daynight off\n"));
 {
  /* dbg daynight (clock hold at 12:00) is its own command, not the sky setting
   * aw_daynight and not daynightcycle; on/off reach the handler unchanged. */
  char *hold[]={"dbg","daynight","off"};
  assert(AW_DebugTranslate(2,hold,output,sizeof(output))==1 && !strcmp(output,"aw_daynight_set\n"));
  assert(AW_DebugTranslate(3,hold,output,sizeof(output))==1 && !strcmp(output,"aw_daynight_set off\n"));
  hold[2]="on";assert(AW_DebugTranslate(3,hold,output,sizeof(output))==1 && !strcmp(output,"aw_daynight_set on\n"));
  hold[2]="off;quit";assert(!AW_DebugTranslate(3,hold,output,sizeof(output)));
  hold[1]="daynightcycle";hold[2]="off";
  assert(AW_DebugTranslate(3,hold,output,sizeof(output))==1 && !strcmp(output,"aw_daynightcycle off\n"));
 }
 {
  char *cloudtype[]={"dbg","cloudtype","veil"};
  assert(AW_DebugTranslate(2,cloudtype,output,sizeof(output))==1 && !strcmp(output,"aw_cloud_type_set\n"));
  assert(AW_DebugTranslate(3,cloudtype,output,sizeof(output))==1 && !strcmp(output,"aw_cloud_type_set veil\n"));
  cloudtype[2]="classic";
  assert(AW_DebugTranslate(3,cloudtype,output,sizeof(output))==1 && !strcmp(output,"aw_cloud_type_set classic\n"));
  cloudtype[2]="veil;quit";assert(!AW_DebugTranslate(3,cloudtype,output,sizeof(output)));
 }
 {
  char *control[]={"dbg","cloudcontrol","new"};
  char *night[]={"dbg","nightclouds","partial"};
  char *day[]={"dbg","dayclouds","60"};
  char *mode[]={"dbg","nightskymode","clear"};
  assert(AW_DebugTranslate(2,mode,output,sizeof(output))==1 && !strcmp(output,"aw_nightsky_mode_set\n"));
  assert(AW_DebugTranslate(3,mode,output,sizeof(output))==1 && !strcmp(output,"aw_nightsky_mode_set clear\n"));
  mode[2]="legacy";assert(AW_DebugTranslate(3,mode,output,sizeof(output))==1 && !strcmp(output,"aw_nightsky_mode_set legacy\n"));
  mode[2]="0";assert(AW_DebugTranslate(3,mode,output,sizeof(output))==1 && !strcmp(output,"aw_nightsky_mode_set 0\n"));
  mode[2]="1";assert(AW_DebugTranslate(3,mode,output,sizeof(output))==1 && !strcmp(output,"aw_nightsky_mode_set 1\n"));
  mode[2]="clear;quit";assert(!AW_DebugTranslate(3,mode,output,sizeof(output)));
  assert(AW_DebugTranslate(2,control,output,sizeof(output))==1 && !strcmp(output,"aw_cloud_control_set\n"));
  assert(AW_DebugTranslate(3,control,output,sizeof(output))==1 && !strcmp(output,"aw_cloud_control_set new\n"));
  control[2]="legacy";
  assert(AW_DebugTranslate(3,control,output,sizeof(output))==1 && !strcmp(output,"aw_cloud_control_set legacy\n"));
  assert(AW_DebugTranslate(2,night,output,sizeof(output))==1 && !strcmp(output,"aw_night_clouds_set\n"));
  assert(AW_DebugTranslate(3,night,output,sizeof(output))==1 && !strcmp(output,"aw_night_clouds_set partial\n"));
  assert(AW_DebugTranslate(2,day,output,sizeof(output))==1 && !strcmp(output,"aw_day_clouds_set\n"));
  assert(AW_DebugTranslate(3,day,output,sizeof(output))==1 && !strcmp(output,"aw_day_clouds_set 60\n"));
  day[2]="60;quit";assert(!AW_DebugTranslate(3,day,output,sizeof(output)));
 }
 assert(AW_DebugTranslate(3,skytype,output,sizeof(output))==1 && !strcmp(output,"aw_sky_type_set 2\n"));
 skytype[2]="V3";assert(AW_DebugTranslate(3,skytype,output,sizeof(output))==1 && !strcmp(output,"aw_sky_type_set V3\n"));
 assert(AW_DebugTranslate(3,gallery,output,sizeof(output))==1 && !strcmp(output,"aw_charplane exit\n"));
 assert(AW_DebugTranslate(4,shortform,output,sizeof(output))==1);
 assert(!strcmp(output,"amiwind_debug_reset_location 0\n"));
 assert(AW_DebugTranslate(5,longform,output,sizeof(output))==1);
 assert(!strcmp(output,"amiwind_debug_reset_location 0\n"));
 assert(AW_DebugTranslate(3,toggle,output,sizeof(output))==1);
 assert(!strcmp(output,"amiwind_debug_coords TrUe\n"));
 assert(!AW_DebugTranslate(3,bad,output,sizeof(output)));
 assert(!AW_DebugTranslate(2,missing,output,sizeof(output)));
 assert(!AW_DebugTranslate(4,shortform,output,8));
 assert(AW_DebugTranslate(2,help,output,sizeof(output))==2);
 assert(AW_DebugTranslate(1,help,output,sizeof(output))==2);
 assert(AW_DebugTranslate(1,picker,output,sizeof(output))==2);
 assert(AW_DebugTranslate(7,view,output,sizeof(output))==1);
 assert(!strcmp(output,"aw_view -20 30 40 90 -60\n"));
 assert(AW_DebugTranslate(3,playvid,output,sizeof(output))==1);
 assert(!strcmp(output,"playvid 15\n"));
 playvid[2]="01";assert(AW_DebugTranslate(3,playvid,output,sizeof(output))==1);
 assert(!strcmp(output,"playvid 01\n"));
 playvid[2]="mw_logo";assert(AW_DebugTranslate(3,playvid,output,sizeof(output))==1);
 assert(!strcmp(output,"playvid mw_logo\n"));
 playvid[2]="../quit";assert(!AW_DebugTranslate(3,playvid,output,sizeof(output)));
 {
  const char *aliases[]={"playvid","vidplay","playvideo","videoplay"};int a;
  for(a=0;a<4;a++){
   playvid[1]=(char *)aliases[a];playvid[2]="15";
   assert(AW_DebugTranslate(3,playvid,output,sizeof(output))==1 && !strcmp(output,"playvid 15\n"));
   playvid[2]="mw_logo";
   assert(AW_DebugTranslate(3,playvid,output,sizeof(output))==1 && !strcmp(output,"playvid mw_logo\n"));
   playvid[2]="15;quit";assert(!AW_DebugTranslate(3,playvid,output,sizeof(output)));
  }
 }
 assert(AW_DebugTranslate(3,abbr,output,sizeof(output))==1);
 assert(!strcmp(output,"amiwind_debug_coords on\n"));
 assert(AW_DebugTranslate(3,picker,output,sizeof(output))==1);
 assert(!strcmp(output,"aw_scene_menu\n"));
 assert(AW_DebugTranslate(3,tp_map,output,sizeof(output))==1 && !strcmp(output,"aw_teleport_map\n"));
 assert(AW_DebugTranslate(3,map_tp,output,sizeof(output))==1 && !strcmp(output,"aw_teleport_map\n"));
 assert(AW_DebugTranslate(2,tp,output,sizeof(output))==1 && !strcmp(output,"aw_teleport\n"));
 assert(AW_DebugTranslate(3,tp,output,sizeof(output))==1 && !strcmp(output,"aw_teleport balmora\n"));
 tp[2]="seydaneen";
 assert(AW_DebugTranslate(3,tp,output,sizeof(output))==1 && !strcmp(output,"aw_teleport seydaneen\n"));
 tp[0]="DeBuG";tp[2]="prisonship";
 assert(AW_DebugTranslate(3,tp,output,sizeof(output))==1 && !strcmp(output,"aw_teleport prisonship\n"));
 assert(AW_DebugTranslate(4,tp_menu,output,sizeof(output))==1 && !strcmp(output,"aw_scene_menu\n"));
 assert(AW_DebugTranslate(4,tp_xy,output,sizeof(output))==1 && !strcmp(output,"aw_teleport -14231 -76109\n"));
 /* dbg tp X Y Z (DEBUG-TP-CHIM-33); a fourth number is refused. */
 assert(AW_DebugTranslate(5,tp_xyz,output,sizeof(output))==1 && !strcmp(output,"aw_teleport -14231 -76109 1200\n"));
 assert(!AW_DebugTranslate(6,tp_extra,output,sizeof(output)));
 assert(!AW_DebugTranslate(3,tp_bad,output,sizeof(output)));
 tp_bad[2]="../prison";assert(!AW_DebugTranslate(3,tp_bad,output,sizeof(output)));
 assert(!AW_DebugTranslate(3,tp,output,8));
 /* a place's name as the teleport list shows it (DBG-TP-EXPANSION-ARRIVALS-66): commas and colons pass in a quoted
  * word (Quake's parser splits at a colon), a name may take up to 8 words, the separators stay refused */
 {
  char *place[]={"dbg","tp","Mournhold, Royal Palace: Reception Area"};
  char *words[]={"dbg","tp","mournhold","royal","palace","reception","area"};
  char *colon[]={"dbg","tp","reception",":","area"};
  char *nine[]={"dbg","tp","a","b","c","d","e","f","g","h","i"};
  assert(AW_DebugTranslate(3,place,output,sizeof(output))==1 &&
         !strcmp(output,"aw_teleport \"Mournhold, Royal Palace: Reception Area\"\n"));
  assert(AW_DebugTranslate(7,words,output,sizeof(output))==1 &&
         !strcmp(output,"aw_teleport mournhold royal palace reception area\n"));
  assert(AW_DebugTranslate(5,colon,output,sizeof(output))==1 && !strcmp(output,"aw_teleport reception \":\" area\n"));
  assert(!AW_DebugTranslate(11,nine,output,sizeof(output)));
  place[2]="Mournhold, Royal Palace;quit";assert(!AW_DebugTranslate(3,place,output,sizeof(output)));
  place[2]="Mournhold, \"Royal Palace";assert(!AW_DebugTranslate(3,place,output,sizeof(output)));
 }
 /* a room's name with a comma typed as the list shows it, unquoted (DBG-TP-ROOM-NAME-COMMA-67: "dbg tp Bamz-Amschend,
  * Hall of Wails" was an unknown debug command), and an outdoor place of Solstheim by its words (DBG-TP-ALL-NAMED-PLACES-68) */
 {
  char *comma[]={"dbg","tp","Bamz-Amschend,","Hall","of","Wails"};
  char *karstaag[]={"dbg","tp","Solstheim,","Castle","Karstaag"};
  assert(AW_DebugTranslate(6,comma,output,sizeof(output))==1 && !strcmp(output,"aw_teleport Bamz-Amschend, Hall of Wails\n"));
  assert(AW_DebugTranslate(5,karstaag,output,sizeof(output))==1 && !strcmp(output,"aw_teleport Solstheim, Castle Karstaag\n"));
 }
 assert(AW_DebugTranslate(4,fog,output,sizeof(output))==1);assert(!strcmp(output,"aw_fog_distance 400\n"));
 assert(AW_DebugTranslate(4,distance,output,sizeof(output))==1);assert(!strcmp(output,"aw_fog_distance 500\n"));
 assert(AW_DebugTranslate(3,hud,output,sizeof(output))==1);
 assert(!strcmp(output,"aw_debug_hud on\n"));
 assert(AW_DebugTranslate(4,hud_type,output,sizeof(output))==1 && !strcmp(output,"aw_debug_hud_type 2\n"));
 assert(AW_DebugTranslate(4,hors,output,sizeof(output))==1 && !strcmp(output,"aw_debug_hors 0\n"));
 hors[3]="super";assert(AW_DebugTranslate(4,hors,output,sizeof(output))==1 && !strcmp(output,"aw_debug_hors super\n"));
 hors[3]="supergear";assert(AW_DebugTranslate(4,hors,output,sizeof(output))==1 && !strcmp(output,"aw_debug_hors supergear\n"));
 hors[3]="0";
 /* the bare form reaches the command too (HORS-AFTER-HALLOWEEN-STAYS-ARENA-58: it means preset 0 there) */
 assert(AW_DebugTranslate(3,hors,output,sizeof(output))==1 && !strcmp(output,"aw_debug_hors\n"));
 assert(AW_ParseBoolean("TRUE")==1 && AW_ParseBoolean("on")==1 && AW_ParseBoolean("1")==1);
 assert(AW_ParseBoolean("FALSE")==0 && AW_ParseBoolean("off")==0 && AW_ParseBoolean("0")==0);
 assert(AW_ParseBoolean("2")==-1 && AW_ParseBoolean("truth")==-1);
 assert(AW_BooleanCvar("aw_fog") && !AW_BooleanCvar("aw_drawdistance"));
 assert(!AW_BooleanCvar("aw_cull")); /* a far-test selector 0..6 (cvar.c), not a boolean */
 assert(!AW_BooleanCvar("aw_dialogue_box_layout") && !AW_BooleanCvar("aw_ui_font"));
 {
  char *indoor[]={"dbg","indoor","luma","1.1"};
  char *interior[]={"dbg","interior","luma","1.3"};
  char *legacy[]={"dbg","interiorluma","1.2"};
  char *canonical[]={"dbg","luma","interior","1.3"};
  char *outside[]={"dbg","luma","exterior","1.1"};
  assert(AW_DebugTranslate(4,canonical,output,sizeof(output))==1 && !strcmp(output,"aw_interiorluma_set 1.3\n"));
  assert(AW_DebugTranslate(4,outside,output,sizeof(output))==1 && !strcmp(output,"aw_exteriorluma_set 1.1\n"));
  assert(AW_DebugTranslate(3,indoor,output,sizeof(output))==1 && !strcmp(output,"aw_interiorluma_set\n"));
  assert(AW_DebugTranslate(4,indoor,output,sizeof(output))==1 && !strcmp(output,"aw_interiorluma_set 1.1\n"));
  assert(AW_DebugTranslate(3,interior,output,sizeof(output))==1 && !strcmp(output,"aw_interiorluma_set\n"));
  assert(AW_DebugTranslate(4,interior,output,sizeof(output))==1 && !strcmp(output,"aw_interiorluma_set 1.3\n"));
  assert(AW_DebugTranslate(2,legacy,output,sizeof(output))==1 && !strcmp(output,"aw_interiorluma_set\n"));
  assert(AW_DebugTranslate(3,legacy,output,sizeof(output))==1 && !strcmp(output,"aw_interiorluma_set 1.2\n"));
 }
 {
  char *change[]={"dbg","characterchange"},*all[]={"dbg","characterchange","all"};
  char *grant[]={"dbg","inventory","grant","steel longsword","1"};
  assert(AW_DebugTranslate(2,change,output,sizeof(output))==1 && !strcmp(output,"aw_quickchar appearance\n"));
  assert(AW_DebugTranslate(3,all,output,sizeof(output))==1 && !strcmp(output,"aw_quickchar all\n"));
  assert(AW_DebugTranslate(5,grant,output,sizeof(output))==1 && !strcmp(output,"aw_inventory grant \"steel longsword\" 1\n"));
  grant[3]="steel;quit";assert(!AW_DebugTranslate(5,grant,output,sizeof(output)));
  { /* DBG-GIVE-WEAPONS-59: dbg give weapons [stats] reaches the inventory command; any other word is refused */
   char *kit[]={"dbg","give","weapons","stats","more"};
   assert(AW_DebugTranslate(3,kit,output,sizeof(output))==1 && !strcmp(output,"aw_inventory give weapons\n"));
   assert(AW_DebugTranslate(4,kit,output,sizeof(output))==1 && !strcmp(output,"aw_inventory give weapons stats\n"));
   kit[3]="STATS";assert(AW_DebugTranslate(4,kit,output,sizeof(output))==1 && !strcmp(output,"aw_inventory give weapons STATS\n"));
   assert(!AW_DebugTranslate(5,kit,output,sizeof(output)));
   kit[3]="all";assert(!AW_DebugTranslate(4,kit,output,sizeof(output)));
  }
  { /* DBG-GIVE-SPELL-67: dbg give spell [ID / all / list [N]] reaches the inventory command, at most two words after it;
     * a record id with spaces stays one word */
   char *sp[]={"dbg","give","spell","list","2","more"};
   assert(AW_DebugTranslate(3,sp,output,sizeof(output))==1 && !strcmp(output,"aw_inventory give spell\n"));
   assert(AW_DebugTranslate(4,sp,output,sizeof(output))==1 && !strcmp(output,"aw_inventory give spell list\n"));
   assert(AW_DebugTranslate(5,sp,output,sizeof(output))==1 && !strcmp(output,"aw_inventory give spell list 2\n"));
   assert(!AW_DebugTranslate(6,sp,output,sizeof(output)));
   sp[3]="all";assert(AW_DebugTranslate(4,sp,output,sizeof(output))==1 && !strcmp(output,"aw_inventory give spell all\n"));
   sp[3]="bound dagger";
   assert(AW_DebugTranslate(4,sp,output,sizeof(output))==1 && !strcmp(output,"aw_inventory give spell \"bound dagger\"\n"));
  }
  { /* DBG-GIVE-MONEY-62: dbg give alone (the picker), give ID [N], give money|coin|rich [N], additem the same as give;
     * the torch and weapon kit words keep their own routes */
   char *give[]={"dbg","give","iron dagger","3","4"};char *money[]={"dbg","give","coin","5000","6"};
   assert(AW_DebugTranslate(2,give,output,sizeof(output))==1 && !strcmp(output,"aw_inventory give\n"));
   assert(AW_DebugTranslate(4,give,output,sizeof(output))==1 && !strcmp(output,"aw_inventory give \"iron dagger\" 3\n"));
   assert(!AW_DebugTranslate(5,give,output,sizeof(output)));
   give[2]="iron;quit";assert(!AW_DebugTranslate(3,give,output,sizeof(output)));
   give[1]="additem";give[2]="gold_001";
   assert(AW_DebugTranslate(4,give,output,sizeof(output))==1 && !strcmp(output,"aw_inventory give gold_001 3\n"));
   assert(AW_DebugTranslate(3,money,output,sizeof(output))==1 && !strcmp(output,"aw_inventory give money\n"));
   assert(AW_DebugTranslate(4,money,output,sizeof(output))==1 && !strcmp(output,"aw_inventory give money 5000\n"));
   assert(!AW_DebugTranslate(5,money,output,sizeof(output)));
   money[2]="rich";assert(AW_DebugTranslate(3,money,output,sizeof(output))==1 && !strcmp(output,"aw_inventory give money\n"));
   money[2]="money";assert(AW_DebugTranslate(4,money,output,sizeof(output))==1 && !strcmp(output,"aw_inventory give money 5000\n"));
   money[2]="debugtorch";assert(AW_DebugTranslate(3,money,output,sizeof(output))==1 && !strcmp(output,"aw_inventory give debugtorch\n"));
   money[2]="weapons";assert(AW_DebugTranslate(3,money,output,sizeof(output))==1 && !strcmp(output,"aw_inventory give weapons\n"));
  }
  { /* DBG-STATS-COMMANDS-62: dbg setlvl [N] (one number at most), restorestats and maxstats (no words), levelup kept */
   char *lvl[]={"dbg","setlvl","50","9"},*rs[]={"dbg","stats","restore","x"},*mx[]={"dbg","maxstat","x"},*lu[]={"dbg","levelup","check"};
   assert(AW_DebugTranslate(2,lvl,output,sizeof(output))==1 && !strcmp(output,"aw_levelup setlevel\n"));
   assert(AW_DebugTranslate(3,lvl,output,sizeof(output))==1 && !strcmp(output,"aw_levelup setlevel 50\n"));
   assert(!AW_DebugTranslate(4,lvl,output,sizeof(output)));
   lvl[1]="setlevel";assert(AW_DebugTranslate(3,lvl,output,sizeof(output))==1 && !strcmp(output,"aw_levelup setlevel 50\n"));
   assert(AW_DebugTranslate(3,rs,output,sizeof(output))==1 && !strcmp(output,"aw_levelup restore\n"));
   assert(!AW_DebugTranslate(4,rs,output,sizeof(output)));
   rs[1]="restore";rs[2]="stats";assert(AW_DebugTranslate(3,rs,output,sizeof(output))==1 && !strcmp(output,"aw_levelup restore\n"));
   rs[1]="restorestats";assert(AW_DebugTranslate(2,rs,output,sizeof(output))==1 && !strcmp(output,"aw_levelup restore\n"));
   assert(AW_DebugTranslate(2,mx,output,sizeof(output))==1 && !strcmp(output,"aw_levelup max\n"));
   assert(!AW_DebugTranslate(3,mx,output,sizeof(output)));
   assert(AW_DebugTranslate(3,lu,output,sizeof(output))==1 && !strcmp(output,"aw_levelup check\n"));
  }
  { /* DBG-NOBURDEN-62: three names, one switch word at most, through the inventory command */
   char *nb[]={"dbg","noweight","off","more"};
   assert(AW_DebugTranslate(2,nb,output,sizeof(output))==1 && !strcmp(output,"aw_inventory noburden\n"));
   assert(AW_DebugTranslate(3,nb,output,sizeof(output))==1 && !strcmp(output,"aw_inventory noburden off\n"));
   assert(!AW_DebugTranslate(4,nb,output,sizeof(output)));
   nb[1]="unburdened";nb[2]="on";
   assert(AW_DebugTranslate(3,nb,output,sizeof(output))==1 && !strcmp(output,"aw_inventory noburden on\n"));
   nb[1]="noburden";assert(AW_DebugTranslate(2,nb,output,sizeof(output))==1 && !strcmp(output,"aw_inventory noburden\n"));
  }
  { /* GEAR-DURABILITY-REPAIR-PLAY-73: dbg repair ["tool id"] and dbg condition <slot / "item id"> <percent> through the
     * inventory command's own words; before, dbg repair dropped its word and reached aw_inventory bare (the window) */
   char *rp[]={"dbg","repair","hammer_repair","more"},*cd[]={"dbg","condition","cuirass","40","more"};
   assert(AW_DebugTranslate(2,rp,output,sizeof(output))==1 && !strcmp(output,"aw_inventory repair\n"));
   assert(AW_DebugTranslate(3,rp,output,sizeof(output))==1 && !strcmp(output,"aw_inventory repair hammer_repair\n"));
   assert(!AW_DebugTranslate(4,rp,output,sizeof(output)));
   rp[2]="repair tongs";
   assert(AW_DebugTranslate(3,rp,output,sizeof(output))==1 && !strcmp(output,"aw_inventory repair \"repair tongs\"\n"));
   assert(AW_DebugTranslate(4,cd,output,sizeof(output))==1 && !strcmp(output,"aw_inventory condition cuirass 40\n"));
   assert(!AW_DebugTranslate(5,cd,output,sizeof(output)));
   cd[2]="iron cuirass";
   assert(AW_DebugTranslate(4,cd,output,sizeof(output))==1 && !strcmp(output,"aw_inventory condition \"iron cuirass\" 40\n"));
  }
  { /* ENCHANTING-61: dbg soulgem [NAME [SOUL] / list] through the inventory command's soul gem words: alone the readout,
     * list the gems held, NAME [SOUL] its give word; more words are refused */
   char *sg[]={"dbg","soulgem","petty","mudcrab","more"},*sl[]={"dbg","soulgem","list","more"};
   assert(AW_DebugTranslate(2,sg,output,sizeof(output))==1 && !strcmp(output,"aw_inventory soulgem\n"));
   assert(AW_DebugTranslate(3,sg,output,sizeof(output))==1 && !strcmp(output,"aw_inventory soulgem give petty\n"));
   assert(AW_DebugTranslate(4,sg,output,sizeof(output))==1 && !strcmp(output,"aw_inventory soulgem give petty mudcrab\n"));
   assert(!AW_DebugTranslate(5,sg,output,sizeof(output)));
   sg[3]="golden saint";
   assert(AW_DebugTranslate(4,sg,output,sizeof(output))==1 &&
          !strcmp(output,"aw_inventory soulgem give petty \"golden saint\"\n"));
   assert(AW_DebugTranslate(3,sl,output,sizeof(output))==1 && !strcmp(output,"aw_inventory soulgem list\n"));
   sl[2]="LIST";assert(AW_DebugTranslate(3,sl,output,sizeof(output))==1 && !strcmp(output,"aw_inventory soulgem LIST\n"));
   assert(!AW_DebugTranslate(4,sl,output,sizeof(output)));
  }
  { /* DBG-VANISH-72: dbg vanish [on/off] through the god command's vanish word, one switch word at most; bare, the
     * command turns itself (no word added); before the route the word was dropped and dbg vanish turned god mode */
   char *v[]={"dbg","vanish","on","more"};
   assert(AW_DebugTranslate(2,v,output,sizeof(output))==1 && !strcmp(output,"aw_godmode vanish\n"));
   assert(AW_DebugTranslate(3,v,output,sizeof(output))==1 && !strcmp(output,"aw_godmode vanish on\n"));
   assert(!AW_DebugTranslate(4,v,output,sizeof(output)));
   v[2]="off";assert(AW_DebugTranslate(3,v,output,sizeof(output))==1 && !strcmp(output,"aw_godmode vanish off\n"));
   {char *g[]={"dbg","god","on"};   /* dbg god stays as it was */
    assert(AW_DebugTranslate(3,g,output,sizeof(output))==1 && !strcmp(output,"aw_godmode on\n"));}
   /* DBG-VANISH-PHOTO-MODE-72: dbg vanish photo [on/off], the longer row, the same one switch word at most; before
    * its row dbg vanish photo on was refused (two words after vanish) */
   {char *vp[]={"dbg","vanish","photo","on","more"};
    assert(AW_DebugTranslate(3,vp,output,sizeof(output))==1 && !strcmp(output,"aw_godmode vanish photo\n"));
    assert(AW_DebugTranslate(4,vp,output,sizeof(output))==1 && !strcmp(output,"aw_godmode vanish photo on\n"));
    assert(!AW_DebugTranslate(5,vp,output,sizeof(output)));
    vp[3]="off";assert(AW_DebugTranslate(4,vp,output,sizeof(output))==1 && !strcmp(output,"aw_godmode vanish photo off\n"));}
  }
  { /* DEBUG-TEXT-STREAM-SWITCH-73: dbg consolestream on/off/silent/status/bench, its aliases dbg verbose, dbg consoleout
     * and dbg consolelog the same command; dbg quietconsole is dbg consolestream silent and takes no word */
   char *s[]={"dbg","consolestream","silent"},*v[]={"dbg","verbose","off"},*o[]={"dbg","consoleout","on"};
   char *l[]={"dbg","consolelog","status"},*q[]={"dbg","quietconsole","on"},*b[]={"dbg","verbose","bench","50"};
   assert(AW_DebugTranslate(3,s,output,sizeof(output))==1 && !strcmp(output,"aw_consolestream_set silent\n"));
   assert(AW_DebugTranslate(2,s,output,sizeof(output))==1 && !strcmp(output,"aw_consolestream_set\n"));
   assert(AW_DebugTranslate(3,v,output,sizeof(output))==1 && !strcmp(output,"aw_consolestream_set off\n"));
   assert(AW_DebugTranslate(3,o,output,sizeof(output))==1 && !strcmp(output,"aw_consolestream_set on\n"));
   assert(AW_DebugTranslate(3,l,output,sizeof(output))==1 && !strcmp(output,"aw_consolestream_set status\n"));
   assert(AW_DebugTranslate(4,b,output,sizeof(output))==1 && !strcmp(output,"aw_consolestream_set bench 50\n"));
   assert(AW_DebugTranslate(2,q,output,sizeof(output))==1 && !strcmp(output,"aw_consolestream_set silent\n"));
   assert(!AW_DebugTranslate(3,q,output,sizeof(output)));   /* dbg quietconsole on: refused, not a second meaning */
   {char *all[]={"dbg","all","off"},*st[]={"dbg","status"};   /* dbg all off: every debug display; dbg status */
    assert(AW_DebugTranslate(3,all,output,sizeof(output))==1 && !strcmp(output,"aw_debug_displays off\n"));
    assert(AW_DebugTranslate(2,all,output,sizeof(output))==1 && !strcmp(output,"aw_debug_displays\n"));
    assert(AW_DebugTranslate(2,st,output,sizeof(output))==1 && !strcmp(output,"aw_debug_status\n"));}
  }
  { /* dbg door roulette [SEED]: the teleport command's roulette, no resident command of its own; plain dbg door
     * stays the hinged door */
   char *roulette[]={"dbg","door","roulette","1234"},*door[]={"dbg","door","status"};
   assert(AW_DebugTranslate(4,roulette,output,sizeof(output))==1 && !strcmp(output,"aw_teleport roulette 1234\n"));
   assert(AW_DebugTranslate(3,roulette,output,sizeof(output))==1 && !strcmp(output,"aw_teleport roulette\n"));
   assert(AW_DebugTranslate(3,door,output,sizeof(output))==1 && !strcmp(output,"aw_hinged_door status\n"));
  }
  grant[3]="steel\"quit";assert(!AW_DebugTranslate(5,grant,output,sizeof(output)));
 }
 i=catalogue_opens;
 AW_ConsoleInit();assert(colour->value==255);assert(dbg_command==debug_command);
 assert(i==catalogue_opens); /* Registering/opening does not load a catalogue. */
 /* DBG-HELP-WINDOW-73: dbg help's style is the help window by default (saved); these listing checks read the console's
  * list: type 1 */
 assert(help_style && help_style->archive && help_style->value==2 && help_command && aw_console_help_draw);
 printed[0]=0;typed("dbg help type");assert(!strcmp(printed,"Help type 2: the help window\n"));
 printed[0]=0;typed("dbg help type 1");
 assert(help_style->value==1 && !strcmp(printed,"Help type 1: the list in the console, a screen at a time\n"));
 assert(i==catalogue_opens-2 && gallery_checks==0);   /* the two routes read the table; no listing was made */
 argc=2;args[0]="dbg";args[1]="help";printed[0]=0;debug_command();page_all();
 /* Normal builds: the gallery commands are listed plainly. */
 assert(gallery_checks==1 && !strstr(printed,"(not in this build)"));
 /* the gallery's 360 turn and HUD keys in its help (NPCGALLERY-ORBIT-HOTKEY-70) */
#define GALLERY_KEYS " the model gallery: R turns the camera 360 degrees round the model, - and + slower and faster, H hides the HUD"
 /* and the reduction method of the A/B gallery (MESH-SEAM-METHOD-62): method N and the keys 1 to 9 */
 /* and the views for stills (NPC-FACE-GALLERY-RANKED-73): view body/face/left/right/off and their cost */
#define NPC_GALLERY "npcgallery [number/name/ID; method N; view body/face/left/right/off [fov]]" GALLERY_KEYS \
    ", 1 to 9 the reduction method; view: a still camera, the model in its idle pose, no HUD, a fixed light, its record " \
    "on the console; cost: off none, on a 3 KB measure a model"
 assert(strstr(printed," " NPC_GALLERY "\n"));
 /* A --no-npc-gallery build marks every gallery route, and only those, in the
  * full list and in dbg help <word>; dispatch never checks the marker. */
 gallery_omitted=1;printed[0]=0;debug_command();page_all();
 assert(gallery_checks==2);
 assert(strstr(printed," " NPC_GALLERY " (not in this build)\n"));
 assert(strstr(printed," modelgallery [number/name/ID]" GALLERY_KEYS " (not in this build)\n"));
 assert(strstr(printed," gallery [number/name/ID; next/previous/body/browse/help/exit]" GALLERY_KEYS " (not in this build)\n"));
 assert(strstr(printed," aw charplane [number/name/ID; next/previous/body/exit; method N; view body/face/left/right/off "
               "[fov]] the model gallery (docs/CHARACTER_MODEL_GALLERY.md): R turns the camera 360 degrees round the model "
               "(again or Esc ends it), - and + slower and faster, H hides the HUD and text; method N or keys 1 to 9: "
               "reduction method N; view: stills (cost: off none) (not in this build)\n"));
 /* dbg combattest is the Vivec Arena (no gallery needed); its floor test explains itself. */
 assert(strstr(printed," combattest [opponent] same as arenapit; combattest gallery (or floor): the empty floor test, current hands, then idle/draw/lower/punch/center/help/exit\n"));
 assert(strstr(printed," arenapit [opponent / list / next / prev / here/pit/floor / seed N / rematch / setup / exit] Vivec Arena"));
 {char *p=printed;int marks=0;while((p=strstr(p,"(not in this build)"))){marks++;p++;}assert(marks==4);}
 assert(!strstr(printed,"Esc done (not in this build)") && !strstr(printed,"Esc returns) (not in this build)"));
 printed[0]=0;typed("dbg help npcgallery");
 assert(gallery_checks==3 && !strcmp(printed," dbg " NPC_GALLERY " (not in this build)\n"));
 printed[0]=0;typed("dbg help lightgallery");
 assert(gallery_checks==4 && strstr(printed," dbg lightgallery [off]") && !strstr(printed,"(not in this build)"));
 argc=2;args[0]="dbg";args[1]="npcgallery";strcpy(queued,"untouched");debug_command();
 assert(gallery_checks==4 && !strcmp(queued,"aw_charplane\n"));
 /* AUTODIAL-STEP-COLON-SPLIT-BY-CONSOLE-74: dbg hands the router the line as typed (Cmd_Args), so a guided step
  * reaches the command whole */
 typed("dbg autodialogue guided topic:report_to_caius_cosades");
 assert(!strcmp(queued,"aw_autodialogue guided \"topic:report_to_caius_cosades\"\n"));
 gallery_omitted=0;argc=2;args[0]="dbg";args[1]="help";printed[0]=0;debug_command();page_all();
 assert(strstr(printed,"AUDIO\n" DASHES38 "\n"));
 assert(strstr(printed,"VIDEO\n" DASHES38 "\n"));
 assert(strstr(printed,"PLAYTESTING\n" DASHES38 "\n"));
 /* DBG-HELP-PAGER-TITLE-SPLIT-67: a page never ends on a group's title or its separator line */
 titles_kept(printed);
 assert(strstr(printed,"shroompicker [1..10/list]"));
 assert(!strstr(printed,"NOT PART"));
 pager_checks();
 title_split_checks();
 help_window_checks();
 help_find_index_checks();
 {
  char *query[]={"dbg","sample"};char badline[500];
  catalogue_override="AWDC1\nTEST|sample|aw_pos|first\n";
  assert(AW_DebugTranslate(2,query,output,sizeof(output))==1 && !strcmp(output,"aw_pos\n"));
  catalogue_override="AWDC1\nTEST|sample|aw_dimensions|changed on disk\n";
  assert(AW_DebugTranslate(2,query,output,sizeof(output))==1 && !strcmp(output,"aw_dimensions\n"));
  catalogue_override="AWDC1\nTEST|sample|aw_pos;quit|bad\n";
  assert(AW_DebugTranslate(2,query,output,sizeof(output))==-1 && !*output);
  catalogue_override="AWDC1\nTEST|sample|aw_pos|ok\ninvalid trailing row\n";
  assert(AW_DebugTranslate(2,query,output,sizeof(output))==-1 && !*output);
  catalogue_override="AWDC1\nTEST|sample|aw_pos|a\nTEST|sample|aw_view|duplicate\n";
  assert(AW_DebugTranslate(2,query,output,sizeof(output))==-1);
  memset(badline,'x',sizeof(badline));memcpy(badline,"AWDC1\n",6);badline[499]=0;
  catalogue_override=badline;assert(AW_DebugTranslate(2,query,output,sizeof(output))==-1);
  catalogue_override="AWDC0\n";assert(AW_DebugTranslate(2,query,output,sizeof(output))==-1);
  catalogue_override="AWDC1\nTEST|sample|aw_pos|ok\n";
  catalogue_size_adjust=1;assert(AW_DebugTranslate(2,query,output,sizeof(output))==-1);
  /* DBG-CATALOGUE-HEADROOM-73: a member past the cap (aw_helpwin.h) is refused */
  catalogue_size_adjust=(int)AW_DEBUG_CATALOGUE_BYTES;assert(AW_DebugTranslate(2,query,output,sizeof(output))==-1);
  catalogue_size_adjust=0;
  { /* DBG-SETTING-WORD-SILENT-70: an image whose catalogue has no "atmos status" entry routed dbg atmos status onto the
     * setting: "aw_atmos status", read as 0, the falling weather and the smoke turned off and nothing printed. A
     * numeric setting now takes a number or a switch word; another word is an unknown debug command, unless the
     * entry's help names it */
    char *status[]={"dbg","atmos","status"},*three[]={"dbg","atmos","3"},*on[]={"dbg","atmos","on"},
         *half[]={"dbg","atmos","-0.5"},*named[]={"dbg","atmos","auto"},*bare[]={"dbg","atmos"};
    catalogue_override="AWDC1\nVIDEO|atmos|aw_atmos|0..3 (saved, default 2): 1 rain, snow and storm ash, 2 smoke; 3 both\n";
    assert(AW_DebugTranslate(3,status,output,sizeof(output))==0);
    assert(AW_DebugTranslate(3,three,output,sizeof(output))==1 && !strcmp(output,"aw_atmos 3\n"));
    assert(AW_DebugTranslate(3,on,output,sizeof(output))==1 && !strcmp(output,"aw_atmos 1\n"));
    assert(AW_DebugTranslate(3,half,output,sizeof(output))==1 && !strcmp(output,"aw_atmos -0.5\n"));
    assert(AW_DebugTranslate(3,named,output,sizeof(output))==0);
    assert(AW_DebugTranslate(2,bare,output,sizeof(output))==1 && !strcmp(output,"aw_atmos\n"));
    catalogue_override="AWDC1\nVIDEO|atmos|aw_atmos|0..3 or auto: the falling weather\n";
    assert(AW_DebugTranslate(3,named,output,sizeof(output))==1 && !strcmp(output,"aw_atmos auto\n"));
    named[2]="AUTO";assert(AW_DebugTranslate(3,named,output,sizeof(output))==1);
    named[2]="aut";assert(AW_DebugTranslate(3,named,output,sizeof(output))==0);   /* a part of a word is not named */
    /* with the entry, the status command (the shipped catalogue, every_entry_translates above, checks it too) */
    catalogue_override="AWDC1\nVIDEO|atmos|aw_atmos|0..3\nVIDEO|atmos status|aw_atmos_status|what falls now\n";
    assert(AW_DebugTranslate(3,status,output,sizeof(output))==1 && !strcmp(output,"aw_atmos_status\n"));
  }
  catalogue_override=NULL;catalogue_missing=1;
  argc=2;args[1]="coords";strcpy(queued,"untouched");printed[0]=0;debug_command();
  assert(!strcmp(queued,"untouched") && strstr(printed,"Debug catalogue missing/invalid"));
  catalogue_missing=0;
 }
 memset(pixels,17,sizeof(pixels));vid.conbuffer=pixels+4;
 vid.conwidth=8;vid.conrowbytes=12;vid.conheight=4;
 AW_ConsoleBackground(2);assert(scr_copyeverything);
 for(i=0;i<64;i++)assert(pixels[i]==((i>=4&&i<12)||(i>=16&&i<24)?255:17));
 AW_ConsoleBackground(100);assert(pixels[47]==255&&pixels[48]==17);
 memset(palette,200,sizeof(palette));palette[255*3]=palette[255*3+1]=palette[255*3+2]=0;
 palette[7*3]=16;palette[7*3+1]=24;palette[7*3+2]=48;host_basepal=palette;
 argc=2;args[0]="aw_console_color";args[1]="blue";color_command();assert(colour->value==7);
 args[1]="black";color_command();assert(colour->value==255);
 argc=4;args[1]="256";args[2]="0";args[3]="0";color_command();assert(colour->value==255);
 args[1]="16";args[2]="24";args[3]="48";color_command();assert(colour->value==7);
 argc=4;for(i=0;i<4;i++)args[i]=shortform[i];debug_command();
 assert(!strcmp(queued,"amiwind_debug_reset_location 0\n"));
 argc=3;args[0]="dbg";args[1]="tp";args[2]="map";debug_command();assert(!strcmp(queued,"aw_teleport_map\n"));
 argc=2;args[0]="aw_console_font";args[1]="readable";draw_chars=atlas;
 memset(atlas,99,sizeof(atlas));font_command();assert(atlas[0]==99);
 font_size=8;font_command();assert(atlas[0]==99);
 font_size=sizeof(atlas);font_command();for(i=0;i<sizeof(atlas);i++)assert(atlas[i]==i%251);
 args[1]="retro";memset(atlas,99,sizeof(atlas));font_command();assert(atlas[500]==500%251);
 memset(pixels,17,sizeof(pixels));vid.buffer=pixels+4;vid.width=8;vid.rowbytes=12;vid.height=4;
 AW_ConsoleSetSmall(0);AW_SmallString(-1,-1,"oooo");
 for(i=0;i<64;i++)if(i<4 || i>=48 || (i-4)%12>=8)assert(pixels[i]==17);
 assert(AW_ConsoleCharWidth()==8); /* HUD cannot change console mode. */
 /* Inventory ink and field bounds reuse real glyph pixels without touching
  * console mode, surrounding pixels, or the framebuffer row padding. */
 memset(pixels,17,sizeof(pixels));
 AW_SmallStringColor(2,0,4,"MMMMMMMM",71);
 {int painted=0;
  for(i=0;i<64;i++){
   if(pixels[i]!=17){
    int local=i-4;assert(local>=0 && local/12<4 && local%12>=2 && local%12<5);
    assert(pixels[i]==71);painted++;
   }
  }
  assert(painted>0);
 }
 memset(pixels,17,sizeof(pixels));AW_SmallStringColor(0,0,3,"M",71);
 for(i=0;i<64;i++)assert(pixels[i]==17);
 AW_SmallStringColor(-2,-2,40,"MMMMMMMM",71);
 for(i=0;i<64;i++)if(i<4 || i>=48 || (i-4)%12>=8)assert(pixels[i]==17);
 assert(AW_ConsoleCharWidth()==8);

 /* UI-CONSOLE-FONT-SPECIAL-LETTERS-67: a game text's Windows-1252 character is drawn as the nearest one the console
  * fonts have (the dialogue texts' u acute, e acute and right single quote; a capital with diaeresis, an em dash), in
  * both fonts; never as the character its low seven bits name (before: u acute drew z) */
 {static byte a[16*8],b[16*8];int k;
  static const unsigned char pairs[][2]={{0xFA,'u'},{0xE9,'e'},{0x92,'\''},{0xC4,'A'},{0x97,'-'}};
  byte *kept=vid.conbuffer;int kept_w=vid.conwidth,kept_row=vid.conrowbytes,kept_h=vid.conheight;
  AW_ConsoleSetSmall(1);vid.conwidth=16;vid.conrowbytes=16;vid.conheight=8;
  for(k=0;k<5;k++){
   memset(a,0,sizeof(a));memset(b,0,sizeof(b));
   vid.conbuffer=a;AW_ConsoleCharacter(0,0,pairs[k][1]);
   vid.conbuffer=b;AW_ConsoleCharacter(0,0,pairs[k][0]);
   assert(!memcmp(a,b,sizeof(a)));
   assert(AW_ConsoleTextGlyph(pairs[k][0])==pairs[k][1]);
  }
  memset(a,0,sizeof(a));memset(b,0,sizeof(b));
  vid.conbuffer=a;AW_ConsoleCharacter(0,0,'z');vid.conbuffer=b;AW_ConsoleCharacter(0,0,0xFA);
  assert(memcmp(a,b,sizeof(a)));
  for(k=0;k<256;k++){int g=AW_ConsoleTextGlyph(k);assert(k<128?g==k:(g>=32 && g<=126));}
  AW_ConsoleSetSmall(0);
  drawn_character=-1;AW_ConsoleCharacter(0,0,0xFA);assert(drawn_character=='u');
  AW_ConsoleCharacter(0,0,0x92);assert(drawn_character=='\'');
  AW_ConsoleCharacter(0,0,'Q');assert(drawn_character=='Q');
  vid.conbuffer=kept;vid.conwidth=kept_w;vid.conrowbytes=kept_row;vid.conheight=kept_h;
  printf("console fonts: Windows-1252 letters drawn as their nearest ASCII ok\n");
 }

 return 0;
}

void AW_HeapAuditReport(const char *scene){}

server_t sv;
