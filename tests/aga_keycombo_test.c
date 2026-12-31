/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg sendkeycombo (aw_keycombo.c, SERIAL-CONSOLE-PLAIN-TERMINAL-78) over the real key handler (keys.c Key_Event, the
 * bindings, the Amiga's Shift, Ctrl and Alt) and the real movement buttons (cl_input.c: KeyDown, KeyUp, the sneak key,
 * CL_BaseMove). This file is the rest of the engine: a command buffer run once a frame, a stubbed clock (realtime) and
 * host.c's order: the keys' frame hook, the commands, the move. Every key event that gets past the command's own hook is
 * logged as +KEY or -KEY (aw_view_input, the first thing Key_Event does with it), every command the keys give as it runs.
 * A window (modal) takes every key, its ups too, as aw_worldui.c AW_WorldUIKey does. The guard and the view button are
 * the lines of aw_combat.c and aw_view.c (test_keycombo.py holds them to those).
 * tests/test_keycombo.py also builds it over deliberately broken copies of aw_keycombo.c and keys.c, which must fail here. An
 * argument runs that case alone (main's list). */
#include "quakedef.h"
#include "aw_keycombo.h"
#include "aw_reset.h"
#include <assert.h>
#include <stdarg.h>

#undef assert
#define assert(c) do{if(!(c)){printf("Assertion %s:%d %s\nkeys: %s\ncommands: %s\nconsole: %s\n",__FILE__,__LINE__,#c,\
    events,commands,console);exit(1);}}while(0)

/* ---- the engine around it ---- */
client_static_t cls;client_state_t cl;server_t sv;server_static_t svs;
double realtime,host_frametime=.05;qboolean con_forcedup;
int con_backscroll,con_asked_reply;
sizebuf_t cmd_text;static byte cmd_data[8192];
static char events[8192],commands[8192],console[16384];
extern qboolean keydown[256];
extern char *keybindings[256];
extern void (*aw_view_input)(int key,int down);
extern int (*aw_keycombo_key)(int key,int down);
extern kbutton_t in_forward,in_back,in_speed,in_sneak,in_fastflight,in_moveright,in_attack,in_jump,in_mlook;
void (*aw_keycombo_frame)(void);            /* aw_exec.c's */
void (*aw_charmenu_frame)(void);
void (*aw_serial_link_ended)(const char *why);   /* aw_remote.c's */
void (*aw_save_load_started)(void);              /* aw_save.c's */
cvar_t lookspring={"lookspring","0"};
void CL_InitInput(void);void CL_BaseMove(usercmd_t *cmd);void IN_AWClearButtons(void);
void Key_AmigaQualifierKey(int code);void Key_AmigaQualifiers(unsigned int qualifier);

static int recorder,arena,pit,busy,step_running,cancelled,sneak_presses,menu_toggles;
static const char *screen="game";
int AW_RecorderActive(void){return recorder;}
int AW_RecorderKey(int key,int down){(void)key;(void)down;return 0;}
void AW_RecorderTyped(const char *line){(void)line;}
int AW_ArenaActive(void){return arena;}
int AW_PitOwnsInput(void){return pit;}
int AW_ScriptBusy(void){return busy;}
int AW_ExecStepRunning(void){return step_running;}
void AW_ExecCancel(const char *why){assert(why && *why);cancelled++;step_running=0;}
const char *AW_RemoteScreen(void){return screen;}
void AW_MoveSneakPress(void){sneak_presses++;}
int AW_ControlAllowed(int control){(void)control;return 1;}
static int moves,moved_x,moved_y,filter_clear;
void IN_AWMouseReset(void){filter_clear=1;}
void IN_AWMouseEvent(int dx,int dy){assert(filter_clear);filter_clear=0;moves++;moved_x=dx;moved_y=dy;}
/* the use key's scene (cl_input.c IN_AWUseDown): nothing there */
int (*aw_census_take_refused)(void);
int AW_IntroUse(void){return 0;}int AW_IntroImpulse(int n){return n;}int AW_OpeningUse(void){return 0;}
int AW_SceneNpcAimed(void){return 0;}int AW_SceneUse(void){return 0;}
void AW_UISubtitle(const char *who,const char *text,double seconds){(void)who;(void)text;(void)seconds;}
void M_ToggleMenu_f(void){menu_toggles++;key_dest=key_menu;screen="menu";IN_AWClearButtons();}
static int enter_loads;
void M_Keydown(int key){if(enter_loads && key==K_ENTER)aw_save_load_started();}
int AW_MovieKey(int k,int d){(void)k;(void)d;return 0;}
static int modal;
int AW_WorldUIKey(int k,int d){(void)k;(void)d;return modal;}
/* aw_worldui.c open_panel and close_panel: the buttons are cleared, the keys go to the window */
static void window_open(void){modal=1;key_dest=key_menu;screen="inventory";IN_AWClearButtons();}
static void window_close(void){modal=0;key_dest=key_game;screen="game";IN_AWClearButtons();}
/* aw_combat.c +aw_alt (hold to block, a shield and a one-handed weapon in hand) and aw_view.c +aw_pov */
static int guard_key,pov_down,pov_tapped;
static void alt_down(void){guard_key=1;}
static void alt_up(void) {guard_key=0;}
static void pov_press(void) {if(key_dest==key_game)pov_down=pov_tapped=1;}
static void pov_release(void) {pov_down=0;}
/* the attack bit as sent (cl_input.c CL_SendMove, aw_combat.c guard_buttons) */
static int swings(void){int bits=in_attack.state&3?1:0;return guard_key?bits&~1:bits;}
/* aw_inspect.c with dbg hud on: a left click no one owns is a pin and no blow, a right or middle one closes the HUD */
extern int (*aw_inspect_key)(int key);
static int hud,hud_closed,pins;static const char *owner;
void AW_InspectAttackOwn(const char *who,int own){assert(who && (own?!owner:owner==who));owner=own?who:NULL;}
static int hud_key(int k){if(!hud || (k!=K_MOUSE3 && k!=K_MOUSE2))return 0;hud=0;hud_closed++;return 1;}
static int blow(void){int bits=in_attack.state&1;if(bits && hud && !owner){pins++;return 0;}return bits;}
int AW_GalleryKey(int k,int d,int s,int c){(void)k;(void)d;(void)s;(void)c;return 0;}
int AW_TravelKey(int k){(void)k;return 0;}int AW_WaitKey(int k){(void)k;return 0;}int AW_IntroKey(int k){(void)k;return 0;}
int AW_PhotoKey(int k){(void)k;return 0;}
int aw_facetrack_on;int AW_FaceTrackKey(int k,int c){(void)k;(void)c;return 0;}
int AW_ConsoleCharHeight(void){return 8;}int AW_ConsoleCharWidth(void){return 4;}
int Con_ScrollPage(void){return 10;}int Con_ScrollMax(void){return 100;}
void S_LocalSound(char *s){(void)s;}void SCR_UpdateScreen(void){}
void V_StopPitchDrift(void){}void V_StartPitchDrift(void){}
float anglemod(float a){return a;}
void *Z_Malloc(int n){return calloc(1,n);}void Z_Free(void *p){free(p);}
int Q_strlen(char *s){return strlen(s);}void Q_strcpy(char *a,char *b){strcpy(a,b);}
int Q_strcmp(char *a,char *b){return strcmp(a,b);}int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
void Q_memset(void *d,int f,int n){memset(d,f,n);}int Q_atoi(char *s){return atoi(s);}
void Cvar_RegisterVariable(cvar_t *v){(void)v;}
char *Cmd_CompleteCommand(char *s){(void)s;return NULL;}char *Cvar_CompleteVariable(char *s){(void)s;return NULL;}
void Sys_Error(char *s,...){(void)s;assert(!"Sys_Error");}
static void add(char *to,int size,const char *text){assert(strlen(to)+strlen(text)<(size_t)size);strcat(to,text);}
void Con_Printf(char *fmt,...)
{
    char line[1024];va_list a;
    va_start(a,fmt);vsnprintf(line,sizeof(line),fmt,a);va_end(a);add(console,sizeof(console),line);
}

/* the reset registry: the one module here (aw_reset.c keeps the rest) */
static aw_reset_fn reset_fn;static aw_reset_digest_fn digest_fn;
int AW_ResetRegister(const char *name,aw_reset_fn reset,aw_reset_digest_fn digest){(void)name;reset_fn=reset;digest_fn=digest;return 1;}
unsigned long AW_ResetHash(unsigned long seed,const void *bytes,unsigned long size)
{
    const unsigned char *p=bytes;while(size--)seed=((seed^*p++)*16777619UL)&0xffffffffUL;return seed;
}

/* commands: cl_input.c's own, by name; any other line is only logged */
static struct {char *name;void (*fn)(void);} table[128];static int ncommands;
void Cmd_AddCommand(char *name,void (*fn)(void)){assert(ncommands<128);table[ncommands].name=name;table[ncommands++].fn=fn;}
static char words[8][200];static int nwords;
int Cmd_Argc(void){return nwords;}
char *Cmd_Argv(int n){return n<nwords?words[n]:"";}
void Cbuf_AddText(char *s)
{
    int n=strlen(s);
    if(cmd_text.cursize+n>=cmd_text.maxsize){Con_Printf("Cbuf_AddText: overflow\n");return;}
    memcpy(cmd_text.data+cmd_text.cursize,s,n);cmd_text.cursize+=n;
}
static void run(const char *text)
{
    char line[256];int n=0,i;
    snprintf(line,sizeof(line),"%s",text);nwords=0;
    while(line[n]){
        while(line[n]==' ')n++;
        if(!line[n])break;
        for(i=0;line[n] && line[n]!=' ';n++)words[nwords][i++]=line[n];
        words[nwords++][i]=0;
    }
    if(!nwords)return;
    if(!strcmp(words[0],"aw_winkeys")){AW_KeyComboCommand();return;}
    if(words[0][0]=='x')return;   /* full_buffer's filling */
    add(commands,sizeof(commands),text);add(commands,sizeof(commands),"; ");
    for(i=0;i<ncommands;i++)if(!strcmp(table[i].name,words[0])){table[i].fn();return;}
}
static void run_buffer(void)
{
    char line[256];int i,n;
    while(cmd_text.cursize){
        for(n=0;n<cmd_text.cursize && cmd_text.data[n]!='\n';n++);
        for(i=0;i<n && i<(int)sizeof(line)-1;i++)line[i]=cmd_text.data[i];
        line[i]=0;
        if(n<cmd_text.cursize)n++;
        memmove(cmd_text.data,cmd_text.data+n,cmd_text.cursize-n);cmd_text.cursize-=n;
        run(line);
    }
}
static usercmd_t moved;
static void frame(double seconds)
{
    in_attack.state&=~2;in_jump.state&=~2;      /* cl_input.c CL_SendMove, the frame before */
    realtime+=seconds;
    if(aw_keycombo_frame)aw_keycombo_frame();   /* aw_exec.c AW_ExecFrame */
    run_buffer();                               /* host.c Cbuf_Execute */
    CL_BaseMove(&moved);                        /* host.c CL_SendCmd */
}
static void seen(int key,int down)
{
    char text[24];
    snprintf(text,sizeof(text),"%c%s ",down?'+':'-',Key_KeynumToString(key));add(events,sizeof(events),text);
}

/* ---- the helpers ---- */
static client_t client;static edict_t player;
static int hooks(void){return aw_keycombo_frame || aw_keycombo_key || aw_serial_link_ended;}
static int said(const char *text){return strstr(console,text)!=NULL;}
static int times(const char *log,const char *text){int n=0;while((log=strstr(log,text))!=NULL){n++;log+=strlen(text);}return n;}
static void clear_logs(void){events[0]=commands[0]=console[0]=0;}
/* a fresh game in play: nothing held, every state the command looks at normal */
static void fresh(void)
{
    if(aw_keycombo_frame)reset_fn(1);
    run_buffer();
    recorder=arena=pit=busy=step_running=cancelled=0;aw_charmenu_frame=NULL;screen="game";key_dest=key_game;
    modal=guard_key=pov_down=pov_tapped=0;memset(&in_mlook,0,sizeof(in_mlook));
    memset(&cls,0,sizeof(cls));cls.state=ca_connected;cls.signon=SIGNONS;
    memset(&sv,0,sizeof(sv));sv.active=true;strcpy(sv.name,"seyda");
    svs.maxclients=1;svs.clients=&client;client.edict=&player;player.v.health=40;
    Key_ClearStates();IN_AWClearButtons();
    sneak_presses=menu_toggles=0;clear_logs();
    hud=hud_closed=pins=0;
    assert(!hooks() && !owner);
}
static void combo(const char *text){char line[200];snprintf(line,sizeof(line),"aw_winkeys sendkeycombo %s\n",text);Cbuf_AddText(line);}
static void press(int key){Key_Event(key,true);}
static void up(int key){Key_Event(key,false);}
#define SHIFT_DOWN() do{Key_AmigaQualifierKey(0x60);Key_AmigaQualifiers(1);}while(0)
#define SHIFT_UP() do{Key_AmigaQualifierKey(0x60|0x80);Key_AmigaQualifiers(0);}while(0)

/* ---- the cases ---- */
/* each combo: down in the order written, up in the reverse order, on its time */
static void orders(void)
{
    static const struct {const char *combo,*events,*names;} c[]={
        {"SHIFT+W","+SHIFT +w -w -SHIFT ","SHIFT+W"},{"ctrl+w","+CTRL +w -w -CTRL ","CTRL+W"},
        {"W+A","+w +a -a -w ","W+A"},{"SHIFT+W+D","+SHIFT +w +d -d -w -SHIFT ","SHIFT+W+D"},
        {"CTRL+S","+CTRL +s -s -CTRL ","CTRL+S"},{"SPACE","+SPACE -SPACE ","SPACE"},{"w","+w -w ","W"},
        {"MOUSE1","+MOUSE1 -MOUSE1 ","MOUSE1"},{"SHIFT+MOUSE3","+SHIFT +MOUSE3 -MOUSE3 -SHIFT ","SHIFT+MOUSE3"},
        {"Alt+F12+7","+ALT +F12 +7 -7 -F12 -ALT ","ALT+F12+7"},{"pageup+up+esc","+PGUP +UPARROW +ESCAPE -ESCAPE -UPARROW -PGUP ",
        "PAGEUP+UP+ESC"},{"lmb","+MOUSE1 -MOUSE1 ","LMB"},{"W+Mmb","+w +MOUSE2 -MOUSE2 -w ","W+MMB"},
        {"SHIFT+RMB","+SHIFT +MOUSE3 -MOUSE3 -SHIFT ","SHIFT+RMB"},{"alt+m","+ALT +ALT+M -ALT+M -ALT ","ALT+M"},
        {"1+2+3+4+5+6+7+8","+1 +2 +3 +4 +5 +6 +7 +8 -8 -7 -6 -5 -4 -3 -2 -1 ","1+2+3+4+5+6+7+8"}};
    char text[160];int i,k;
    for(i=0;i<(int)(sizeof(c)/sizeof(c[0]));i++){
        fresh();
        snprintf(text,sizeof(text),"%s 200",c[i].combo);combo(text);
        frame(.05);
        if(key_dest==key_menu){key_dest=key_game;screen="game";}   /* Esc opened the menu: here only the order counts */
        snprintf(text,sizeof(text),"sendkeycombo: pressed %s for 200 ms\n",c[i].names);assert(said(text));
        frame(.25);
        assert(!strcmp(events,c[i].events));
        snprintf(text,sizeof(text),"sendkeycombo: let go %s (time)\n",c[i].names);assert(said(text));
        assert(!hooks());
        for(k=0;k<256;k++)assert(!keydown[k]);
    }
}
/* SHIFT+W for a second and a half: the player runs through his own bindings for exactly that long */
static void run_for_its_time(void)
{
    double start;
    fresh();combo("SHIFT+W 1500");frame(.05);start=realtime;
    assert(!strcmp(commands,"+speed 134; +forward 119; "));
    assert((in_speed.state&1) && (in_forward.state&1) && moved.forwardmove>0);
    while(realtime+.05<start+1.499){frame(.05);assert(moved.forwardmove==400);}   /* cl_forwardspeed 200 x cl_movespeedkey 2 */
    while(hooks())frame(.05);
    assert(realtime-start>=1.5-1e-9 && realtime-start<1.5+.1);
    assert(!hooks() && !(in_forward.state&1) && !(in_speed.state&1) && moved.forwardmove==0);
    assert(!strcmp(commands,"+speed 134; +forward 119; -forward 119; -speed 134; "));
    assert(said("sendkeycombo: let go SHIFT+W (time)\n"));
}
static void ends_on_its_time(void)
{
    double start;
    fresh();combo("W 1500");frame(.1);start=realtime;
    frame(1.499);assert(keydown['w'] && hooks());
    frame(.002);assert(!keydown['w'] && !hooks() && realtime-start>1.5);
    /* one long frame past its end: up at the first frame after it */
    fresh();combo("W 1");frame(.1);assert(keydown['w']);frame(4);assert(!keydown['w'] && !hooks());
    fresh();combo("W 10000");frame(.1);frame(9.99);assert(keydown['w']);frame(.02);assert(!keydown['w']);
}
/* no time: a tap the game sees for one whole frame, up in the next */
static void tap(void)
{
    fresh();combo("W");frame(.02);
    assert(keydown['w'] && moved.forwardmove==100);      /* pressed and held in this frame: half (CL_KeyState) */
    assert(said("sendkeycombo: pressed W for one frame\n"));
    frame(.02);assert(!keydown['w'] && moved.forwardmove==0 && !hooks() && said("let go W (time)"));
    fresh();combo("MOUSE1");frame(.02);assert(in_attack.state&3);frame(.02);assert(!(in_attack.state&1));
    fresh();combo("SPACE");frame(.02);assert(in_jump.state&3);frame(.02);assert(!(in_jump.state&1));
}

/* every way a hold ends before its time: exactly the pressed keys up, last first, the reason in the line; D held by the
 * player all along stays his */
static void end_release(void){combo("release");}
static void end_link(void){assert(aw_serial_link_ended);aw_serial_link_ended("serial link closed");}
static void end_silent(void){assert(aw_serial_link_ended);aw_serial_link_ended("serial link silent");}
static void end_map(void){strcpy(sv.name,"balmora");}
static void end_same_map(void){cls.signon=1;}
static void end_load(void){aw_save_load_started();}
static void end_newgame(void){reset_fn(1);}
static void end_restart(void){reset_fn(0);}
static void end_death(void){player.v.health=0;}
static void end_window(void){window_open();}
static void end_box(void){screen="messagebox";}
static void end_menu(void){screen="menu";key_dest=key_menu;}
static void end_console(void){screen="console";key_dest=key_console;}
static void end_demo(void){cls.demoplayback=true;}
static void end_recorder(void){recorder=1;}
static void end_pit(void){pit=1;}
static void end_scripted(void){busy=1;}
static void end_charmenu(void){aw_charmenu_frame=fresh;}
static void end_multiplayer(void){svs.maxclients=4;}
static void end_quit(void){sv.active=false;cls.state=ca_disconnected;}
static void end_bind(void){Key_SetBinding('w',"+back");}
static void end_unbind(void){Key_SetBinding('x',"");}
static const struct {void (*end)(void);const char *why;} ends[]={
    {end_release,"release"},{end_link,"serial link closed"},{end_silent,"serial link silent"},{end_map,"map change"},
    {end_same_map,"map change"},{end_load,"load"},{end_newgame,"New Game"},{end_restart,"New Game"},{end_death,"death"},
    {end_window,"window opened: inventory"},{end_box,"window opened: messagebox"},{end_menu,"window opened: menu"},
    {end_console,"console opened"},{end_demo,"a demo plays"},{end_recorder,"the recorder records or plays"},
    {end_pit,"a cable duel has the keys"},
    {end_scripted,"another scripted input is running"},{end_charmenu,"another scripted input is running"},
    {end_multiplayer,"a multiplayer game"},{end_quit,"the game ended"},{end_bind,"a key was bound"},
    {end_unbind,"a key was bound"}};
static void every_end(void)
{
    char line[120];int i;
    for(i=0;i<(int)(sizeof(ends)/sizeof(ends[0]));i++){
        fresh();press('d');frame(.05);clear_logs();
        combo("SHIFT+W 9000");frame(.05);frame(.05);frame(.05);
        assert(!strcmp(events,"+SHIFT +w ") && hooks());
        ends[i].end();
        frame(.05);                                      /* at once: by the next frame's commands */
        if(strcmp(events,"+SHIFT +w -w -SHIFT "))printf("end %d (%s)\n",i,ends[i].why);
        assert(!strcmp(events,"+SHIFT +w -w -SHIFT "));
        snprintf(line,sizeof(line),"sendkeycombo: let go SHIFT+W (%s)\n",ends[i].why);
        if(!said(line))printf("wanted %s",line);
        assert(said(line) && !hooks());
        assert(!(in_forward.state&1) && !(in_speed.state&1) && !keydown['w'] && !keydown[K_SHIFT]);
        assert(strstr(commands,"-forward 119; -speed 134; ") && !strstr(commands,"-back"));
        assert(keydown['d'] && (modal || (in_moveright.state&1)));   /* the player's own key (a window clears its button) */
        frame(9);assert(!strcmp(events,"+SHIFT +w -w -SHIFT "));   /* nothing more, ever */
        Key_SetBinding('w',"+forward");
    }
    /* begun in a window: its closing ends it too */
    fresh();screen="inventory";key_dest=key_menu;combo("SHIFT+DOWN 9000");frame(.05);frame(.05);assert(keydown[K_SHIFT]);
    screen="game";key_dest=key_game;frame(.05);
    assert(!keydown[K_SHIFT] && !keydown[K_DOWNARROW] && said("let go SHIFT+DOWN (window closed)"));
    /* one of its own keys ends it (Enter in the load menu): the key after it comes up too */
    fresh();screen="menu";key_dest=key_menu;enter_loads=1;combo("ENTER+W 200");frame(.05);enter_loads=0;
    assert(said("let go ENTER (load)") && !keydown[K_ENTER]);frame(.3);assert(!keydown['w'] && !hooks());
    /* the game let every key go (its window lost the focus): the hold is over */
    fresh();combo("SHIFT+W 9000");frame(.05);IN_AWClearButtons();Key_ClearStates();frame(.05);
    assert(!hooks() && !keydown['w'] && !(in_forward.state&1) && said("(the game let every key go)"));
}

/* the player's own keys */
static void players_keys(void)
{
    /* W held by him: not pressed again, not let go */
    fresh();press('w');frame(.05);clear_logs();
    combo("SHIFT+W 300");frame(.05);
    assert(!strcmp(events,"+SHIFT ") && said("pressed SHIFT for 300 ms; left alone, the player holds W\n"));
    frame(.4);assert(!strcmp(events,"+SHIFT -SHIFT ") && keydown['w'] && (in_forward.state&1) && !hooks());
    up('w');frame(.05);assert(!(in_forward.state&1));
    /* every key his: refused, nothing pressed */
    fresh();press('w');frame(.05);clear_logs();combo("W 300");frame(.05);
    assert(!events[0] && !hooks() && said("REFUSED: the player already holds every one of these keys"));
    up('w');frame(.05);
    /* he presses W while it is held here: his from then on, and his up ends it, not the time */
    fresh();combo("SHIFT+W 300");frame(.05);press('w');frame(.05);
    assert(said("sendkeycombo: the player pressed W: it is his now\n"));
    frame(.4);assert(keydown['w'] && (in_forward.state&1) && !keydown[K_SHIFT] && said("let go SHIFT (time)"));
    up('w');frame(.05);assert(!keydown['w'] && !(in_forward.state&1));
    /* another key or button of his: the Amiga sets Shift to the keyboard's own at each; the held one stays */
    fresh();combo("SHIFT+W 1000");frame(.05);clear_logs();
    Key_AmigaQualifiers(0);press('q');Key_AmigaQualifiers(0);up('q');frame(.05);
    assert(keydown[K_SHIFT] && (in_speed.state&1) && !strcmp(events,"+q -q "));
    frame(1);assert(!keydown[K_SHIFT] && !(in_speed.state&1));
    /* he takes hold of Shift himself during the hold (no key event says so): still his after it */
    fresh();combo("SHIFT+W 300");frame(.05);SHIFT_DOWN();frame(.05);frame(.4);
    assert(keydown[K_SHIFT] && (in_speed.state&1) && !keydown['w'] && said("let go W (time)"));
    SHIFT_UP();frame(.05);assert(!keydown[K_SHIFT] && !(in_speed.state&1) && !hooks() && times(commands,"-speed 134; ")==1);
    /* he takes hold of it and lets go within the hold: the hold goes on to its time */
    fresh();combo("SHIFT+W 300");frame(.05);SHIFT_DOWN();SHIFT_UP();frame(.05);assert(keydown[K_SHIFT]);
    frame(.4);assert(!keydown[K_SHIFT] && !(in_speed.state&1) && !hooks());
    /* he holds Shift first: left alone */
    fresh();SHIFT_DOWN();frame(.05);combo("SHIFT+W 100");frame(.05);frame(.2);
    assert(keydown[K_SHIFT] && (in_speed.state&1) && !keydown['w']);SHIFT_UP();frame(.05);
}

/* refused: one plain line, nothing pressed; in a script its step is cancelled */
static void refusals(void)
{
    static const struct {void (*set)(void);const char *why;} c[]={
        {end_demo,"a demo plays"},{end_recorder,"the recorder records or plays"},
        {end_pit,"a cable duel has the keys"},{end_scripted,"another scripted input is running"},
        {end_charmenu,"another scripted input is running"},{end_multiplayer,"a multiplayer game"},
        {end_console,"the console has the keys"},{end_same_map,"the game is loading"}};
    static const char *const bad[]={"SHIFT+","+W","+","SHIFT++W","W+W","w+W","HYPER+W","SHIFT+WW","W 0","W 10001","W -5","W 5s",
        "W 99999999999","1+2+3+4+5+6+7+8+9","W 5 6","SHIFT+W+F13","MOUSE4","AUX1","W+;","release+W","RELEASE 5",
        "SHIFT+VERYLONGKEYNAME"};
    char line[160];int i,k;
    for(k=0;k<2;k++)for(i=0;i<(int)(sizeof(c)/sizeof(c[0]));i++){
        fresh();c[i].set();step_running=k;combo("SHIFT+W 500");frame(.05);frame(.05);
        snprintf(line,sizeof(line),"sendkeycombo: REFUSED: %s\n",c[i].why);
        if(!said(line))printf("wanted %s",line);
        assert(said(line) && !events[0] && !hooks() && cancelled==k);
    }
    for(k=0;k<2;k++)for(i=0;i<(int)(sizeof(bad)/sizeof(bad[0]));i++){
        fresh();step_running=k;combo(bad[i]);frame(.05);frame(.05);
        if(!said("sendkeycombo: REFUSED: ") || events[0])printf("bad combo %s\n",bad[i]);
        assert(said("sendkeycombo: REFUSED: ") && !events[0] && !commands[0] && !hooks() && cancelled==k);
    }
    /* a refused one changes nothing of what is held */
    fresh();combo("W 500");frame(.05);combo("W+W");combo("SHIFT+NOKEY 100");frame(.05);
    assert(!strcmp(events,"+w ") && keydown['w']);frame(.5);assert(!strcmp(events,"+w -w "));
}

/* a second combo adds to what is held, each with its own time; a key held here already takes the new one's */
static void second_combo(void)
{
    fresh();combo("SHIFT+W 1000");frame(.05);combo("MOUSE1 200");frame(.05);
    assert(!strcmp(events,"+SHIFT +w +MOUSE1 "));
    frame(.25);assert(!strcmp(events,"+SHIFT +w +MOUSE1 -MOUSE1 ") && said("let go MOUSE1 (time)\n"));
    frame(1);assert(!strcmp(events,"+SHIFT +w +MOUSE1 -MOUSE1 -w -SHIFT ") && said("let go SHIFT+W (time)\n") && !hooks());
    /* renewed before its end: no key event between, up at the new time */
    fresh();combo("W 300");frame(.05);frame(.2);combo("W+D 1000");frame(.05);frame(.5);
    assert(!strcmp(events,"+w +d ") && moved.forwardmove==200);
    frame(.5);assert(!strcmp(events,"+w +d -d -w ") && said("let go W+D (time)\n") && !hooks());
    /* release lets go of all of them, the last pressed first */
    fresh();combo("W 5000");combo("D+SPACE 6000");frame(.05);combo("release");frame(.05);
    assert(!strcmp(events,"+w +d +SPACE -SPACE -d -w ") && !hooks());
    fresh();combo("release");frame(.05);assert(said("sendkeycombo: nothing held\n") && !events[0]);
    /* a ninth key: refused, the eight stay */
    fresh();combo("1+2+3+4+5+6+7 500");frame(.05);combo("8+9 500");frame(.05);
    assert(said("REFUSED: more than 8 keys held") && !keydown['8'] && !keydown['9'] && keydown['7']);
    frame(1);assert(!keydown['1'] && !hooks());
    /* a window opened earlier in the frame of the second: the first is let go for it, the second goes on there */
    fresh();combo("W 5000");frame(.05);screen="inventory";key_dest=key_menu;combo("SHIFT 5000");frame(0);frame(.05);
    assert(!keydown['w'] && keydown[K_SHIFT] && said("let go W (window opened: inventory)"));
}

/* the same keys pressed by the player and by the command give the game the same commands in the same order */
static void as_the_player(void)
{
    static const struct {const char *combo;int first,second;} c[]={{"SHIFT+W 300",K_SHIFT,'w'},{"CTRL+W 300",K_CTRL,'w'}};
    char his[1024];int i,presses;
    for(i=0;i<2;i++){
        fresh();press(c[i].first);press(c[i].second);frame(.05);frame(.4);up(c[i].second);up(c[i].first);frame(.05);
        strcpy(his,commands);presses=sneak_presses;
        fresh();combo(c[i].combo);frame(.05);
        if(i)assert((in_sneak.state&1) && sneak_presses==1);   /* held (aw_sneak_toggle 0) and one toggle (1) */
        frame(.4);
        assert(!strcmp(his,commands) && sneak_presses==presses && presses==i && !(in_sneak.state&1));
    }
}

/* the buttons a cleared move does not reach: the guard, the view button, the mouse look, and one it does (W) */
static int forward_on(void){return in_forward.state&1;}static int guard_on(void){return guard_key;}
static int pov_on(void){return pov_down;}static int mlook_on(void){return in_mlook.state&1;}
static const struct {const char *name;int key;const char *binding;int (*on)(void);} buttons[]={
    {"MOUSE3",K_MOUSE3,"+aw_alt",guard_on},{"TAB",K_TAB,"+aw_pov",pov_on},{"L",'l',"+mlook",mlook_on},{"W",'w',"+forward",forward_on}};
#define BUTTONS (int)(sizeof(buttons)/sizeof(buttons[0]))
static void end_of(int i,char *line,int size){snprintf(line,size,"-%s %d; ",buttons[i].binding+1,buttons[i].key);}
/* the player's own left click after it: he swings (a guard left on would hold every blow back) */
static void swings_again(void)
{
    press(K_MOUSE1);frame(.05);assert(swings());up(K_MOUSE1);frame(.05);frame(.05);assert(!swings());
}

/* a window takes the key's up: what the key gave ends all the same, once, and nothing is left on after the window */
static void window_takes_the_up(void)
{
    char text[80],end[40];int i,k;
    for(k=0;k<4;k++)for(i=0;i<BUTTONS;i++){
        fresh();end_of(i,end,sizeof(end));
        snprintf(text,sizeof(text),"%s 5000",buttons[i].name);combo(text);frame(.05);assert(buttons[i].on());
        if(k==1)press(buttons[i].key);               /* the player takes the key over and lets go in the window */
        window_open();
        if(k==1){frame(.05);up(buttons[i].key);}
        if(k==2)aw_serial_link_ended("serial link closed");   /* the link closes in the window's own frame */
        if(k==3)combo("release");
        frame(.05);frame(.05);
        assert(!buttons[i].on() && !hooks() && !keydown[buttons[i].key] && times(commands,end)==1);
        frame(5);window_close();frame(.05);frame(.05);
        assert(!buttons[i].on() && times(commands,end)==1);swings_again();
    }
    /* pressed in a window, which took it: nothing was given, so nothing is ended */
    fresh();window_open();combo("MOUSE3 200");frame(.05);frame(.3);assert(!hooks() && !commands[0] && !guard_key);
    /* the game let every key go by itself (a video): the guard, which that does not clear, ends too, his or not */
    for(k=0;k<2;k++){
        fresh();combo("MOUSE3 5000");frame(.05);if(k)press(K_MOUSE3);
        IN_AWClearButtons();Key_ClearStates();frame(.05);frame(.05);
        assert(!guard_key && !hooks() && times(commands,"-aw_alt ")==1);swings_again();
    }
}

static void fill(int left)
{
    char pad[64];
    memset(pad,'x',sizeof(pad)-2);pad[62]='\n';pad[63]=0;
    while(cmd_text.maxsize-cmd_text.cursize>300)Cbuf_AddText(pad);
    while(cmd_text.maxsize-cmd_text.cursize>left)Cbuf_AddText(cmd_text.maxsize-cmd_text.cursize-left>1?"x\n":"\n");
}
/* no room in the command buffer: nothing is pressed into it; a held key comes up, and what it gave ends in the first
 * frame with room, also when the key is bound to something else by then; the player's own D walks on all along */
static void full_buffer(void)
{
    static const int lefts[]={300,8,2,1};
    char text[80],end[40];int i,k,b,full;
    for(b=1;b>=0;b--)for(k=0;k<4;k++)for(i=0;i<BUTTONS;i++){
        fresh();press('d');frame(.05);end_of(i,end,sizeof(end));full=lefts[k]<300;
        snprintf(text,sizeof(text),"%s 5000",buttons[i].name);combo(text);frame(.05);assert(buttons[i].on());clear_logs();
        fill(lefts[k]);
        if(b)Key_SetBinding(buttons[i].key,"+back");else aw_serial_link_ended("serial link closed");
        assert(!keydown[buttons[i].key] && keydown['d'] && (in_moveright.state&1));
        snprintf(text,sizeof(text),"let go %s (%s)\n",buttons[i].name,b?"a key was bound":"serial link closed");
        assert(said(text)==!full && hooks()==full);
        snprintf(text,sizeof(text),"keys up %s (%s), an end waits for room in the command buffer\n",buttons[i].name,
            b?"a key was bound":"serial link closed");
        assert(said(text)==full);
        run_buffer();assert(in_moveright.state&1);
        if(full)assert(buttons[i].on());             /* still on, and still on the list */
        frame(.05);
        assert(!buttons[i].on() && !hooks() && times(commands,end)==1 && !(in_back.state&1));
        assert(keydown['d'] && (in_moveright.state&1) && moved.sidemove>0);
        snprintf(text,sizeof(text),"let go %s (room in the command buffer again)\n",buttons[i].name);assert(said(text)==full);
        frame(.05);frame(.05);assert(times(commands,end)==1 && (in_moveright.state&1) && moved.sidemove>0);
        up('d');frame(.05);assert(!(in_moveright.state&1));
        Key_SetBinding(buttons[i].key,(char *)buttons[i].binding);swings_again();
    }
    /* he presses the key himself while its end waits: it is his, and ends with his own up */
    fresh();combo("W 5000");frame(.05);fill(8);aw_serial_link_ended("serial link closed");press('w');
    run_buffer();frame(.05);frame(.05);assert(keydown['w'] && (in_forward.state&1) && moved.forwardmove>0);
    up('w');frame(.05);assert(!keydown['w'] && !(in_forward.state&1) && !hooks() && times(commands,"-forward 119; ")==1);
    /* no room for a new combo: refused, nothing pressed */
    fresh();fill(900);snprintf(text,sizeof(text),"aw_winkeys sendkeycombo W 500");run(text);
    assert(said("REFUSED: the command buffer is full") && !events[0] && !hooks());run_buffer();
}

/* the player takes a held key over and it is bound anew before he lets go: what it gave when it was pressed ends */
static void taken_and_bound(void)
{
    static const struct {const char *combo;int key,raw;unsigned int bit;const char *binding;kbutton_t *button,*second;} c[]={
        {"SHIFT+W 5000",K_SHIFT,0x60,1,"+speed",&in_speed,NULL},{"CTRL+W 5000",K_CTRL,0x63,8,"+aw_sneak",&in_sneak,&in_fastflight},
        {"ALT+W 5000",K_ALT,0x64,16,"+attack",&in_attack,NULL}};
    char end[40];int i,k;
    for(k=0;k<3;k++)for(i=0;i<3;i++){
        fresh();Key_SetBinding(c[i].key,(char *)c[i].binding);combo(c[i].combo);frame(.05);assert(c[i].button->state&1);
        snprintf(end,sizeof(end),"-%s %d; ",c[i].binding+1,c[i].key);
        Key_AmigaQualifierKey(c[i].raw);Key_AmigaQualifiers(c[i].bit);frame(.05);
        if(k==0)Key_SetBinding(c[i].key,"+back");      /* the review's sequence: no second press, then the binding goes */
        if(k==1){combo("release");frame(.05);Key_SetBinding(c[i].key,"+back");}
        if(k==2)frame(5);                              /* not bound anew: his own up ends it, once */
        frame(.05);assert(keydown[c[i].key] && (c[i].button->state&1) && !(in_forward.state&1) && !strstr(commands,end));
        Key_AmigaQualifierKey(c[i].raw|0x80);Key_AmigaQualifiers(0);frame(.05);
        assert(!keydown[c[i].key] && !(c[i].button->state&1) && !(in_back.state&1) && times(commands,end)==1 && !hooks());
        if(c[i].second)assert(!(c[i].second->state&1));
        frame(.05);frame(.05);assert(moved.forwardmove==0);
        Key_SetBinding(c[i].key,(char *)c[i].binding);
    }
    Key_SetBinding(K_ALT,"");
    /* the same with a plain key, whose press the game does see */
    fresh();combo("W 5000");frame(.05);press('w');Key_SetBinding('w',"+back");frame(.05);assert(in_forward.state&1);
    up('w');frame(.05);assert(!(in_forward.state&1) && !(in_back.state&1) && !hooks() && times(commands,"-forward 119; ")==1);
    Key_SetBinding('w',"+forward");
}

/* a key bound to the guard since its press: its up ends what it gave when it was pressed and nothing else, so the guard
 * the player holds with another key lasts until he lets that key go */
static void rebound_guard(void)
{
    static const struct {const char *combo;int key,raw;unsigned int bit;const char *binding;kbutton_t *button;} c[]={
        {"SHIFT+W 5000",K_SHIFT,0x60,1,"+speed",&in_speed},{"CTRL+W 5000",K_CTRL,0x63,8,"+aw_sneak",&in_sneak},
        {"ALT+W 5000",K_ALT,0x64,16,"+jump",&in_jump},{"D+W 5000",'d',0,0,"+moveright",&in_moveright}};
    char end[40],wrong[40];int i,k;
    for(k=0;k<3;k++)for(i=0;i<4;i++){
        fresh();Key_SetBinding(c[i].key,(char *)c[i].binding);press(K_MOUSE3);frame(.05);combo(c[i].combo);frame(.05);
        assert(guard_key && (c[i].button->state&1));
        snprintf(end,sizeof(end),"-%s %d; ",c[i].binding+1,c[i].key);snprintf(wrong,sizeof(wrong),"-aw_alt %d; ",c[i].key);
        if(k<2){                                       /* his own hand has the key when it is bound anew */
            if(c[i].raw){Key_AmigaQualifierKey(c[i].raw);Key_AmigaQualifiers(c[i].bit);}else press(c[i].key);
            if(k)frame(5);                             /* after the time is over */
        }
        Key_SetBinding(c[i].key,"+aw_alt");frame(.05);   /* k 2: still the command's key, let go here */
        if(k<2){
            assert((c[i].button->state&1) && !strstr(commands,end));
            if(c[i].raw){Key_AmigaQualifierKey(c[i].raw|0x80);Key_AmigaQualifiers(0);}else up(c[i].key);
            frame(.05);
        }
        assert(times(commands,end)==1 && !times(commands,wrong) && !(c[i].button->state&1) && !keydown[c[i].key]);
        frame(1);assert(guard_key && keydown[K_MOUSE3] && !hooks());
        up(K_MOUSE3);frame(.05);assert(!guard_key && times(commands,"-aw_alt ")==1 && times(commands,end)==1);
        press(c[i].key);frame(.05);assert(guard_key);    /* from his next press on it is the guard's key */
        up(c[i].key);frame(.05);assert(!guard_key);swings_again();
        Key_SetBinding(c[i].key,(char *)c[i].binding);
    }
    Key_SetBinding(K_ALT,"");
    /* the same for what the key gives with Shift (the console's capital W, bound to the guard): W's own end alone */
    fresh();Key_SetBinding('W',"+aw_alt");press(K_MOUSE3);frame(.05);combo("W 300");frame(.05);frame(.4);
    assert(!keydown['w'] && times(commands,"-forward 119; ")==1 && !times(commands,"-aw_alt ") && guard_key && !hooks());
    up(K_MOUSE3);frame(.05);assert(!guard_key);Key_SetBinding('W',"");
}

/* Shift, Ctrl or Alt taken over by the player and its up lost (another program took it): the next mouse button says it
 * is up, so the hold's end lets it go; the second Shift or Alt still held keeps it his */
static void lost_modifier_up(void)
{
    static const struct {const char *combo;int key,raw;unsigned int bit;int raw2;unsigned int bit2;const char *binding;
        kbutton_t *button;} c[]={
        {"SHIFT+W 300",K_SHIFT,0x60,1,0x61,2,"+speed",&in_speed},{"SHIFT+W 300",K_SHIFT,0x61,2,0x60,1,"+speed",&in_speed},
        {"CTRL+W 300",K_CTRL,0x63,8,0,0,"+aw_sneak",&in_sneak},{"ALT+W 300",K_ALT,0x64,16,0x65,32,"+attack",&in_attack}};
    char end[40];int i,k;
    for(i=0;i<4;i++)for(k=0;k<(c[i].raw2?2:1);k++){
        fresh();Key_SetBinding(c[i].key,(char *)c[i].binding);combo(c[i].combo);frame(.05);assert(c[i].button->state&1);
        snprintf(end,sizeof(end),"-%s %d; ",c[i].binding+1,c[i].key);
        Key_AmigaQualifierKey(c[i].raw);Key_AmigaQualifiers(c[i].bit);
        if(k){Key_AmigaQualifierKey(c[i].raw2);Key_AmigaQualifiers(c[i].bit|c[i].bit2);}
        frame(.05);
        Key_AmigaQualifiers(k?c[i].bit2:0);            /* a mouse button: the first key is up, no key event said so */
        frame(.4);
        if(k){                                         /* the other one is down: his, until it comes up */
            assert(keydown[c[i].key] && (c[i].button->state&1) && !times(commands,end) && hooks());
            frame(5);assert(keydown[c[i].key] && (c[i].button->state&1));
            Key_AmigaQualifierKey(c[i].raw2|0x80);Key_AmigaQualifiers(0);frame(.05);
        }
        assert(!keydown[c[i].key] && !(c[i].button->state&1) && times(commands,end)==1 && !hooks());
        frame(.05);frame(.05);assert(moved.forwardmove==0);
        /* and with nothing held, a new combo presses it again: the lost up is no key of his */
        combo(c[i].combo);frame(.05);assert(c[i].button->state&1);frame(.4);
        assert(!keydown[c[i].key] && !(c[i].button->state&1) && times(commands,end)==2 && !hooks());
        Key_SetBinding(c[i].key,(char *)c[i].binding);
    }
    Key_SetBinding(K_ALT,"");
    /* the game's window lost the focus with Shift held: its up goes elsewhere, so Shift is up here */
    fresh();SHIFT_DOWN();frame(.05);IN_AWClearButtons();Key_ClearStates();frame(.05);clear_logs();
    combo("SHIFT+W 300");frame(.05);assert((in_speed.state&1) && said("pressed SHIFT+W for 300 ms\n"));
    frame(.4);assert(!keydown[K_SHIFT] && !(in_speed.state&1) && !hooks());
}

/* a long hold beside hundreds of short ones: let go on its own time alone, whatever number the others got */
static void many_beside_one(void)
{
    double start;int i;
    fresh();combo("W 10000");frame(.01);start=realtime;
    for(i=0;i<600;i++){
        combo("D");frame(.005);assert(keydown['d']);frame(.005);
        assert(!keydown['d'] && keydown['w'] && (in_forward.state&1) && !said("let go W"));clear_logs();
    }
    while(hooks())frame(.05);
    assert(realtime-start>=10-1e-9 && realtime-start<10.1 && said("let go W (time)"));
}
static void long_binding(void)
{
    fresh();Key_SetBinding('q',"+a_button_of_23_letter");combo("W+Q 500");frame(.05);
    assert(said("REFUSED: a key is bound to a button command of over 22 letters")==0 && keydown['q']);frame(.6);assert(!hooks());
    fresh();Key_SetBinding('q',"+a_button_of_23_letters");combo("W+Q 500");frame(.05);
    assert(said("REFUSED: a key is bound to a button command of over 22 letters") && !events[0] && !hooks());
    Key_SetBinding('q',"");
}
/* dbg sendmouse, and LMB, MMB and RMB in a combo: the game's own button with the debug HUD on; MOUSE1 to MOUSE3 the
 * player's click as before */
static void mouse(const char *text){char line[200];snprintf(line,sizeof(line),"aw_winkeys sendmouse %s\n",text);Cbuf_AddText(line);}
static void game_button(void)
{
    static const char *const wrong[]={"","W 300","MOUSE1 300","LMB+RMB 300","LMB 0","LMB 10001","LMB 300 300","left"};
    static const int others[]={K_MOUSE2,K_MOUSE3};static const char *const names[]={"MMB","RMB"};
    char text[80];int i;
    fresh();hud=1;mouse("lmb 300");frame(.05);
    assert(blow() && !pins && owner && said("sendkeycombo: pressed LMB for 300 ms\n") && !strcmp(commands,"+attack 200; "));
    frame(.1);assert(blow());
    frame(.3);assert(!blow() && !pins && !owner && !hooks() && said("sendkeycombo: let go LMB (time)\n") && hud);
    fresh();hud=1;mouse("LMB");frame(.05);assert(blow() && said("pressed LMB for one frame"));frame(.05);assert(!blow() && !owner);
    /* a blow while he walks */
    fresh();hud=1;combo("W 900");frame(.05);combo("W+LMB 300");frame(.05);assert(blow() && moved.forwardmove>0);
    frame(.4);assert(!blow() && !owner && !hooks());
    /* the other two with the HUD on: it stays, and the button does what it is bound to */
    for(i=0;i<2;i++){
        fresh();hud=1;Key_SetBinding(K_MOUSE2,"+moveright");mouse(names[i]);frame(.05);
        assert(hud && !hud_closed && !owner && keydown[others[i]]);
        assert(!strcmp(commands,i?"+aw_alt 202; ":"+moveright 201; "));
        frame(.05);assert(!hooks() && !guard_key && !(in_moveright.state&1) && hud);
        /* the second time the hold's hook is there already */
        combo("W 900");frame(.05);mouse(names[i]);frame(.05);assert(hud && !hud_closed);combo("release");frame(.05);
        /* the player's click, and the combo's: it closes */
        press(others[i]);assert(!hud && hud_closed==1);up(others[i]);
        hud=1;snprintf(text,sizeof(text),"MOUSE%d",others[i]-K_MOUSE1+1);combo(text);frame(.05);assert(!hud && hud_closed==2);frame(.05);
    }
    Key_SetBinding(K_MOUSE2,"");
    /* MOUSE1 stays the player's click: a pin; LMB on the same button takes it over, and its end gives it back */
    fresh();hud=1;combo("MOUSE1 900");frame(.05);assert(!owner && !blow() && pins==1);
    mouse("LMB 300");frame(.05);assert(owner && blow() && said("pressed LMB for 300 ms"));frame(.3);assert(!owner && !hooks());
    /* he presses it himself during the hold: his click from then on */
    fresh();hud=1;mouse("LMB 900");frame(.05);press(K_MOUSE1);frame(.05);assert(!owner && !blow());
    up(K_MOUSE1);frame(.05);assert(!hooks() && !(in_attack.state&1));
    /* every other end gives it back too: a window, release, New Game */
    fresh();hud=1;mouse("LMB 900");frame(.05);window_open();frame(.05);assert(!owner && !hooks());
    fresh();hud=1;mouse("LMB 900");frame(.05);mouse("release");frame(.05);assert(!owner && !hooks() && said("let go LMB (release)"));
    fresh();hud=1;mouse("LMB 900");frame(.05);reset_fn(1);assert(!owner && !hooks());run_buffer();
    /* anything else: one line that names the three, nothing pressed */
    for(i=0;i<(int)(sizeof(wrong)/sizeof(wrong[0]));i++){
        fresh();mouse(wrong[i]);frame(.05);assert(!events[0] && !hooks() && !owner && times(console,"sendmouse: REFUSED: ")==1);
        if(i!=4 && i!=5)assert(said("REFUSED: LMB, MMB or RMB [MS] (LMB 600), move X Y, or release\n"));
    }
}
/* dbg sendmouse move: one move of the mouse, beside what is held; the reasons that keep a key out keep it out too */
static void mouse_moves(void)
{
    static const char *const wrong[]={"move","move 5","move 5 x","move 2001 0","move 0 -2001","move - 5","move 5 5 5","move 1.5 0",
        "move 99999999999 0","move --5 0"};
    static void (*const no[])(void)={end_demo,end_recorder,end_pit,end_scripted,end_multiplayer,end_console,end_same_map};
    int i;
    fresh();moves=filter_clear=0;mouse("move -340 25");frame(.05);
    assert(moves==1 && moved_x==-340 && moved_y==25 && !events[0] && !hooks() && said("sendmouse: moved -340 25\n"));
    fresh();combo("W 900");frame(.05);mouse("MOVE 2000 -2000");frame(.05);
    assert(moves==2 && moved_x==2000 && moved_y==-2000 && hooks() && moved.forwardmove>0);combo("release");frame(.05);
    for(i=0;i<(int)(sizeof(wrong)/sizeof(wrong[0]));i++){
        fresh();mouse(wrong[i]);frame(.05);assert(moves==2 && said("sendmouse: REFUSED: move X Y, each -2000 to 2000 (move 680 0)\n"));}
    for(i=0;i<(int)(sizeof(no)/sizeof(no[0]));i++){
        fresh();no[i]();mouse("move 5 5");frame(.05);assert(moves==2 && !hooks() && times(console,"sendmouse: REFUSED: ")==1);}
}
/* a practice fight of one player takes the keys and the mouse as any play does, also when it starts during a hold; a duel
 * over the cable takes neither (every_end, refusals, mouse_moves) */
static void practice_fight(void)
{
    fresh();arena=1;combo("SHIFT+W 900");frame(.05);assert(!strcmp(events,"+SHIFT +w ") && hooks() && !said("REFUSED"));
    mouse("LMB 300");mouse("move 5 5");frame(.05);assert(blow() && said("sendmouse: moved 5 5\n") && !said("REFUSED"));
    frame(1);frame(.05);assert(!hooks() && said("let go SHIFT+W (time)"));
    fresh();combo("W 900");frame(.05);arena=1;frame(.05);frame(.05);assert(keydown['w'] && hooks());
    combo("release");frame(.05);assert(!hooks());
}
/* New Game leaves what a fresh boot has */
static void new_game(void)
{
    unsigned long boot;
    fresh();boot=digest_fn();combo("W 5000");frame(.05);assert(digest_fn()!=boot);reset_fn(1);assert(digest_fn()==boot);
}

static const struct {const char *name;void (*run)(void);} cases[]={
    {"orders",orders},{"run_for_its_time",run_for_its_time},{"ends_on_its_time",ends_on_its_time},{"tap",tap},
    {"every_end",every_end},{"practice_fight",practice_fight},{"players_keys",players_keys},{"refusals",refusals},{"second_combo",second_combo},
    {"as_the_player",as_the_player},{"window_takes_the_up",window_takes_the_up},{"full_buffer",full_buffer},
    {"taken_and_bound",taken_and_bound},{"rebound_guard",rebound_guard},{"lost_modifier_up",lost_modifier_up},
    {"many_beside_one",many_beside_one},{"long_binding",long_binding},{"game_button",game_button},{"mouse_moves",mouse_moves},{"new_game",new_game}};
int main(int argc,char **argv)
{
    int i,ran=0;
    cmd_text.data=cmd_data;cmd_text.maxsize=sizeof(cmd_data);
    Key_Init();CL_InitInput();AW_KeyComboInit();aw_view_input=seen;aw_inspect_key=hud_key;
    Cmd_AddCommand("+aw_alt",alt_down);Cmd_AddCommand("-aw_alt",alt_up);
    Cmd_AddCommand("+aw_pov",pov_press);Cmd_AddCommand("-aw_pov",pov_release);
    cl_forwardspeed.value=200;cl_backspeed.value=200;cl_sidespeed.value=350;cl_movespeedkey.value=2;
    Key_SetBinding('w',"+forward");Key_SetBinding('d',"+moveright");Key_SetBinding(K_SHIFT,"+speed");
    Key_SetBinding(K_CTRL,"+aw_sneak");Key_SetBinding(K_MOUSE1,"+attack");Key_SetBinding(K_SPACE,"+jump");
    Key_SetBinding(K_MOUSE3,"+aw_alt");Key_SetBinding(K_TAB,"+aw_pov");Key_SetBinding('l',"+mlook");
    assert(!hooks());
    for(i=0;i<(int)(sizeof(cases)/sizeof(cases[0]));i++)if(argc<2 || !strcmp(argv[1],cases[i].name)){cases[i].run();ran++;}
    assert(ran);
    printf("dbg sendkeycombo: passed\n");
    return 0;
}
