/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg sendkeycombo and dbg sendmouse (aw_keycombo.h, SERIAL-CONSOLE-PLAIN-TERMINAL-78): the list of the keys the commands
 * hold, and every way they come up again. The console command is aw_winkeys (aw_winkeys.c), as for dbg sendkey and dbg
 * sendkeys. */
#include "quakedef.h"
#include "aw_keycombo.h"
#include "aw_exec.h"
#include "aw_inspect.h"
#include "aw_menudelay.h"
#include "aw_reset.h"

extern int con_asked_reply;                                 /* console.c: > 0 while a reply a script asked for prints */
extern sizebuf_t cmd_text;                                  /* cmd.c: the command buffer */
extern qboolean keydown[256];                               /* keys.c */
extern int Key_StringToKeynum(char *str);
extern int (*aw_keycombo_key)(int key,int down);            /* keys.c: every key event, and -1 when a key is bound */
extern int Key_AmigaQualifierHeld(int key);                 /* keys.c: the keyboard itself held Shift, Ctrl or Alt last */
extern void (*aw_keycombo_frame)(void);                     /* aw_exec.c: every frame, before its commands */
extern void (*aw_serial_link_ended)(const char *why);       /* aw_remote.c: the serial debug link closed or gave up */
extern void (*aw_save_load_started)(void);                  /* aw_save.c */
extern void (*aw_charmenu_frame)(void);                     /* aw_exec.c: dbg charactermenu works a window */
#ifdef AW_PIT_LINK
extern int AW_PitOwnsInput(void);
#endif

#define COMMAND_ROOM 1024   /* bytes free in the command buffer before a combo goes down */

/* A key of the list, one row a key. ACTION: the button command its press put in the command buffer ("+aw_alt 202", a
 * line), empty when it gave none (no binding, a plain command, a window took the press). The row stays until the same
 * action's end ("-aw_alt 202") is in the buffer, whatever became of the binding, the window or the room meanwhile.
 * GAME: a mouse button by its name for the game (LMB, MMB, RMB): the debug HUD (dbg hud on) neither pins with it nor
 * closes for it. */
#define HELD 0      /* down, pressed by the command */
#define HIS 1       /* down, the player's own hand has it now: its action ends when he lets go */
#define OWED 2      /* up; its action's end waits for room in the command buffer */
typedef struct {double until;unsigned char key,combo,state,game;char action[AW_KEYCOMBO_BINDING+6];} held_t;
static held_t held[AW_KEYCOMBO_KEYS];                       /* in the order pressed */
static int count,sending;
static unsigned long map_now,screen_now;                    /* the map and the screen the keys were pressed on */
static void (*load_before)(void);
static int game_buttons;                                    /* the combo read last: 1<<(key-K_MOUSE1) for LMB, MMB, RMB */
static const char hud_owner[]="dbg sendmouse";              /* aw_inspect.h AW_InspectAttackOwn: LMB is down */

static void say(const char *line){con_asked_reply++;Con_Printf("%s",line);con_asked_reply--;}
void AW_KeySendRefused(const char *why)
{
    char line[192];
    Q_snprintf(line,sizeof(line),"%s: REFUSED: %s\n",Cmd_Argv(1),why);
    say(line);
    if(AW_ExecStepRunning())AW_ExecCancel(why);
}

/* ---- the names ---- */
static const struct {const char *word;unsigned char code;} named[]={
    {"Esc",K_ESCAPE},{"Escape",K_ESCAPE},{"Enter",K_ENTER},{"Return",K_ENTER},
    {"Backspace",K_BACKSPACE},{"Tab",K_TAB},{"Space",K_SPACE},{"Delete",K_DEL},
    {"Left",K_LEFTARROW},{"Right",K_RIGHTARROW},{"Up",K_UPARROW},{"Down",K_DOWNARROW},
    {"Home",K_HOME},{"End",K_END},{"PageUp",K_PGUP},{"PageDown",K_PGDN}};
#define NAMED (int)(sizeof(named)/sizeof(named[0]))
int AW_KeyNamed(const char *word,const char **name)
{
    int i;
    for(i=0;i<NAMED;i++)if(!Q_strcasecmp((char *)named[i].word,(char *)word)){if(name)*name=named[i].word;return named[i].code;}
    return 0;
}
/* K_MOUSE1 to K_MOUSE3 by their names for the game: the Amiga's middle button is MOUSE2, its right one MOUSE3
 * (sys_amiga.c) */
static const char *const button[]={"LMB","MMB","RMB"};
#define GAME 256    /* added to a mouse button's key number: named so */
static int button_named(const char *word)
{
    int i;
    for(i=0;i<3;i++)if(!Q_strcasecmp((char *)button[i],(char *)word))return K_MOUSE1+i;
    return 0;
}
/* KEY as the combo read last named it */
static int as_named(int key){return key>=K_MOUSE1 && key<=K_MOUSE3 && (game_buttons>>(key-K_MOUSE1)&1)?key+GAME:key;}
/* KEY's name in capitals after what OUT holds, a + between */
static void name_add(char *out,int size,int key)
{
    const char *s=key>=GAME?button[key-GAME-K_MOUSE1]:NULL;int i,n=(int)strlen(out);
    for(i=0;i<NAMED && !s;i++)if(named[i].code==key)s=named[i].word;
    if(!s)s=Key_KeynumToString(key);
    if(n && n<size-1)out[n++]='+';
    for(;*s && n<size-1;s++)out[n++]=(char)(*s>='a' && *s<='z'?*s-'a'+'A':*s);
    out[n]=0;
}
int AW_KeyComboParse(const char *combo,unsigned char keys[AW_KEYCOMBO_KEYS],const char **why)
{
    char word[12];int n=0,i,k,code;
    game_buttons=0;
    for(;;){
        for(k=0;combo[k] && combo[k]!='+';k++)if(k<(int)sizeof(word)-1)word[k]=combo[k];
        if(!k){*why="a key is missing beside a +";return 0;}
        code=0;
        if(k<(int)sizeof(word)){
            word[k]=0;code=AW_KeyNamed(word,NULL);
            if(!code && k==1){
                if(word[0]>='A' && word[0]<='Z')code=word[0]-'A'+'a';
                else if((word[0]>='a' && word[0]<='z') || (word[0]>='0' && word[0]<='9'))code=word[0];
            }else if(!code && (code=button_named(word))!=0)game_buttons|=1<<(code-K_MOUSE1);
            else if(!code){
                i=Key_StringToKeynum(word);
                if(i==K_SHIFT || i==K_CTRL || i==K_ALT || (i>=K_F1 && i<=K_F12) || (i>=K_MOUSE1 && i<=K_MOUSE3))code=i;
            }
        }
        if(!code){*why="no such key: SHIFT, CTRL, ALT, a letter, a digit, a dbg sendkey name, F1 to F12, LMB, MMB, RMB, MOUSE1 to MOUSE3";
            return 0;}
        for(i=0;i<n;i++)if(keys[i]==code){*why="a key is named twice";return 0;}
        if(n==AW_KEYCOMBO_KEYS){*why="more than 8 keys";return 0;}
        keys[n++]=(unsigned char)code;
        if(!combo[k])return n;
        combo+=k+1;
    }
}

/* ---- when keys may go in, and what ends a hold ---- */
const char *AW_ScriptKeysBlocked(void)
{
    if(svs.maxclients!=1 || (cls.state==ca_connected && !sv.active) || cls.state==ca_dedicated)return "a multiplayer game";
    if(cls.demoplayback)return "a demo plays";
#ifdef AW_PIT_LINK
    if(AW_PitOwnsInput())return "a cable duel has the keys";   /* a practice fight takes them: one player's own game */
#endif
    if(AW_RecorderActive())return "the recorder records or plays";
    if(AW_ScriptBusy() || aw_charmenu_frame)return "another scripted input is running";
    if(key_dest==key_console)return "the console has the keys";
    if(key_dest!=key_game && key_dest!=key_menu)return "a message line has the keys";
    return NULL;
}
static unsigned long hash(const char *s){return AW_ResetHash(AW_RESET_SEED,s,(unsigned long)strlen(s));}
static unsigned long map_hash(void){return sv.active?hash(sv.name):0;}
/* Alt+M is a key of its own (keys.c Key_Event) */
static int is_down(int key){return keydown[key] || (key=='m' && keydown[K_ALTM]);}
/* why what is held ends now, apart from its time; NULL while it goes on */
static const char *ended(char *text,int size)
{
    edict_t *p=sv.active && svs.clients?svs.clients[0].edict:NULL;const char *why,*screen;int i;
    if(map_hash()!=map_now || (sv.active && cls.signon!=SIGNONS))return sv.active?"map change":"the game ended";
    if(p && p->v.health<=0)return "death";
    if(key_dest==key_console)return "console opened";
    if((why=AW_ScriptKeysBlocked())!=NULL)return why;
    screen=AW_RemoteScreen();
    if(hash(screen)!=screen_now){
        if(!strcmp(screen,"game"))return "window closed";
        Q_snprintf(text,size,"window opened: %s",screen);return text;
    }
    for(i=0;i<count;i++)if(held[i].state==HELD && !is_down(held[i].key))return "the game let every key go";
    return NULL;
}

/* ---- the list ---- */
static void let_go(int all,const char *why);
static void end_link(const char *why){let_go(1,why);}
static int find(int key){int i;for(i=0;i<count;i++)if(held[i].key==key)return i;return -1;}
static int holding(void){int i,n=0;for(i=0;i<count;i++)n+=held[i].state==HELD;return n;}
static int row_key(int i){return held[i].key+(held[i].game?GAME:0);}
/* row I's button is no longer the game's alone: the debug HUD may have the left one again */
static void hud_again(int i){if(held[i].game && held[i].key==K_MOUSE1)AW_InspectAttackOwn(hud_owner,0);held[i].game=0;}
static void drop(int i){hud_again(i);count--;for(;i<count;i++)held[i]=held[i+1];}
static void idle(void){aw_keycombo_frame=NULL;aw_keycombo_key=NULL;aw_serial_link_ended=NULL;}
static void give(int key,int down){sending=1;Key_Event(key,down?true:false);sending=0;}
/* KEY's press, and the button command it really put in the buffer: a window may have taken the key, a full buffer the
 * command */
static void key_down(int key)
{
    int i,n,from=cmd_text.cursize;
    give(key,1);
    if((i=find(key))<0 || from>=cmd_text.cursize || cmd_text.data[from]!='+')return;
    for(n=0;from+n<cmd_text.cursize && n<(int)sizeof(held[i].action)-2;n++)
        if((held[i].action[n]=(char)cmd_text.data[from+n])=='\n')break;
    held[i].action[n]='\n';held[i].action[n+1]=0;
}
/* the end of row I's action into the buffer: the only one it gets, the key's own up gives none (key_seen). 1: the row is
 * gone; 0: no room, the row stays */
static int pay(int i)
{
    char line[sizeof(held[0].action)];
    if(held[i].action[0]){
        strcpy(line,held[i].action);line[0]='-';
        if(cmd_text.cursize+(int)strlen(line)>=cmd_text.maxsize)return 0;   /* cmd.c Cbuf_AddText would drop it */
        Cbuf_AddText(line);
    }
    drop(i);return 1;
}
/* row I's key up, and its action's end: a window that takes the up, a key bound anew since the press or a full buffer
 * does not lose it. 0: it waits for room (OWED) */
static int key_up(int i)
{
    int key=held[i].key;
    held[i].state=OWED;give(key,0);
    return (i=find(key))<0 || pay(i);
}
/* the keyboard or the mouse has row I's key now: the row is kept for its action's end only */
static void take(int i){hud_again(i);if(held[i].action[0])held[i].state=HIS;else drop(i);}
/* every end that waits, and that of a key of his the game let go by itself (a video, a lost focus) */
static void settle(void)
{
    char name[24],line[80];int i,owed;
    for(i=count-1;i>=0;i--){
        if((owed=held[i].state==OWED)==0 && (held[i].state!=HIS || is_down(held[i].key)))continue;
        name[0]=0;name_add(name,sizeof(name),row_key(i));
        held[i].state=OWED;
        if(!pay(i) || !owed)continue;
        Q_snprintf(line,sizeof(line),"sendkeycombo: let go %s (room in the command buffer again)\n",name);say(line);
    }
}
/* ALL, or every combo whose time is over: its keys up, the last pressed first, and its line. The key up is sent also
 * when the game let the key go already (it changes nothing then) */
static void let_go(int all,const char *why)
{
    char names[96],line[256];int i,combo,waits;
    for(;;){
        for(i=count-1;i>=0 && (held[i].state!=HELD || (!all && held[i].until>realtime));i--);
        if(i<0)break;
        combo=held[i].combo;names[0]=0;waits=0;
        for(i=0;i<count;i++)if(held[i].state==HELD && held[i].combo==combo && !Key_AmigaQualifierHeld(held[i].key))
            name_add(names,sizeof(names),row_key(i));
        for(i=count-1;i>=0;i--)if(i<count && held[i].state==HELD && held[i].combo==combo){
            if(Key_AmigaQualifierHeld(held[i].key))take(i);   /* he pressed Shift, Ctrl or Alt during the hold */
            else if(!key_up(i))waits=1;
        }
        if(waits)Q_snprintf(line,sizeof(line),"sendkeycombo: keys up %s (%s), an end waits for room in the command buffer\n",names,why);
        else if(names[0])Q_snprintf(line,sizeof(line),"sendkeycombo: let go %s (%s)\n",names,why);
        else Q_snprintf(line,sizeof(line),"sendkeycombo: nothing to let go, the player holds the keys (%s)\n",why);
        say(line);
    }
    if(!count)idle();
}
/* aw_exec.c: each frame while the list has a key, before the frame's commands */
static void frame(void)
{
    char text[64];const char *why;
    sending=0;   /* an error may have left the frame that sent a key */
    settle();
    let_go(0,"time");
    if(holding() && (why=ended(text,sizeof(text)))!=NULL)let_go(1,why);
}
/* keys.c Key_Event: a key event before anything else sees it; 1: taken. An up this command sends goes on without the end
 * of what the key is bound to now (2): pay gives the end of what its press gave, no other (a key bound to the guard since
 * its press would end the guard another key holds). Of the rest, an up of a key the command holds is no key the player
 * let go (the Amiga's Shift, Ctrl and Alt are set to the keyboard's at every key and button, Key_AmigaQualifiers); a
 * down makes the key the player's, and his up then ends what the key gave when it was pressed. A down of a button named
 * for the game (LMB, MMB, RMB) goes on past the debug HUD (4). KEY -1: a key is bound anew */
static int key_seen(int key,int down)
{
    char names[24]="",line[80];int i;
    if(key<0){let_go(1,"a key was bound");return 0;}
    i=find(key);
    if(sending)return !down?2:i>=0 && held[i].game?4:0;
    if(i<0)return 0;
    if(!down){
        if(held[i].state==HIS){key_up(i);if(!count)idle();}
        return 1;
    }
    if(held[i].state==OWED || !is_down(key)){   /* a new press: what the key gave before ends first */
        if(!pay(i)){hud_again(i);held[i].state=HIS;}   /* no room for his press either: the action goes on as his */
    }else if(held[i].state==HELD){
        take(i);name_add(names,sizeof(names),key);
        Q_snprintf(line,sizeof(line),"sendkeycombo: the player pressed %s: it is his now\n",names);say(line);
    }
    if(!count)idle();
    return 0;
}

static int milliseconds(const char *s)
{
    int v=0;
    for(;*s;s++){if(*s<'0' || *s>'9' || (v=v*10+*s-'0')>AW_KEYCOMBO_MAX_MS)return 0;}
    return v;
}
/* S as a whole number of pixels, a minus before it or none; 0: it is none, or too far */
static int pixels(const char *s,int *v)
{
    int n=0,minus=*s=='-';
    for(s+=minus,*v=0;*s>='0' && *s<='9' && n<5;s++,n++)*v=*v*10+*s-'0';
    if(!n || *s || *v>AW_KEYCOMBO_MOVE)return 0;
    if(minus)*v=-*v;
    return 1;
}
/* dbg sendmouse move X Y: one move of the mouse the way Intuition gives it (in_amiga.c): the view in the game, the pointer in
 * a window. What the commands hold stays held: he turns while he walks */
static void mouse_move(void)
{
    char line[64];const char *why;int x,y;
    if(Cmd_Argc()!=5 || !pixels(Cmd_Argv(3),&x) || !pixels(Cmd_Argv(4),&y)){
        AW_KeySendRefused("move X Y, each -2000 to 2000 (move 680 0)");return;}
    if((why=AW_ScriptKeysBlocked())!=NULL){AW_KeySendRefused(why);return;}
    if(sv.active && cls.signon!=SIGNONS){AW_KeySendRefused("the game is loading");return;}
    IN_AWMouseReset();   /* m_filter mixes half of the last move into the next: a script's moves turn him alike */
    IN_AWMouseEvent(x,y);
    Q_snprintf(line,sizeof(line),"sendmouse: moved %d %d\n",x,y);
    say(line);
}
static int too_long(int key){return keybindings[key] && keybindings[key][0]=='+' && strlen(keybindings[key])>AW_KEYCOMBO_BINDING;}
void AW_KeyComboCommand(void)
{
    unsigned char keys[AW_KEYCOMBO_KEYS];char names[96]="",his[96]="",line[256],text[64],span[24];const char *why=NULL;
    int n,i,k,ms=0,more=0,mine=0,id,mouse=!strcmp(Cmd_Argv(1),"sendmouse");held_t h;double until;
    settle();
    if(mouse && Cmd_Argc()>2 && !Q_strcasecmp(Cmd_Argv(2),"move")){mouse_move();return;}
    if(Cmd_Argc()==3 && !Q_strcasecmp(Cmd_Argv(2),"release")){
        if(holding())let_go(1,"release");else say("sendkeycombo: nothing held\n");
        return;
    }
    if((Cmd_Argc()!=3 && Cmd_Argc()!=4) || (mouse && !button_named(Cmd_Argv(2)))){
        AW_KeySendRefused(mouse?"LMB, MMB or RMB [MS] (LMB 600), move X Y, or release":"COMBO [MS] (SHIFT+W 1500), or release");return;}
    if(!(n=AW_KeyComboParse(Cmd_Argv(2),keys,&why))){AW_KeySendRefused(why);return;}
    if(Cmd_Argc()==4 && !(ms=milliseconds(Cmd_Argv(3)))){AW_KeySendRefused("the time is 1 to 10000 milliseconds");return;}
    if((why=AW_ScriptKeysBlocked())!=NULL){AW_KeySendRefused(why);return;}
    if(sv.active && cls.signon!=SIGNONS){AW_KeySendRefused("the game is loading");return;}
    for(k=0;k<n;k++)if(too_long(keys[k]) || (keys[k]=='m' && too_long(K_ALTM))){
        AW_KeySendRefused("a key is bound to a button command of over 22 letters");return;}
    if(holding() && (why=ended(text,sizeof(text)))!=NULL)let_go(1,why);   /* a window opened earlier in this frame */
    /* everything looked at before the first key goes down: which are held here already (they get the new time), which
     * the player holds (left alone), which are pressed */
    for(k=0;k<n;k++){
        i=find(keys[k]);
        if(i>=0 && held[i].state==HELD){mine++;name_add(names,sizeof(names),as_named(keys[k]));}
        else if(is_down(keys[k]) || Key_AmigaQualifierHeld(keys[k])){name_add(his,sizeof(his),as_named(keys[k]));keys[k]=0;}
        else{more++;name_add(names,sizeof(names),as_named(keys[k]));}
    }
    if(!mine && !more){AW_KeySendRefused("the player already holds every one of these keys");return;}
    if(count+more>AW_KEYCOMBO_KEYS){AW_KeySendRefused("more than 8 keys held");return;}
    if(cmd_text.maxsize-cmd_text.cursize<COMMAND_ROOM){AW_KeySendRefused("the command buffer is full");return;}
    /* its time starts here; a tap (no time) ends in the next frame, so one whole frame of the game has seen it. Its
     * number is one no held key has: a long hold is never let go with a later combo */
    until=realtime+ms*.001;
    for(id=i=0;i<count;)if(held[i].state==HELD && held[i].combo==id){id++;i=0;}else i++;
    if(!holding()){map_now=map_hash();screen_now=hash(AW_RemoteScreen());}
    for(k=0;k<n;k++){
        if(!keys[k])continue;
        if((i=find(keys[k]))>=0){h=held[i];drop(i);}else{memset(&h,0,sizeof(h));h.key=keys[k];}
        h.game=as_named(keys[k])>=GAME;
        if(h.game && h.key==K_MOUSE1)AW_InspectAttackOwn(hud_owner,1);
        h.until=until;h.combo=(unsigned char)id;held[count++]=h;
        aw_keycombo_key=key_seen;   /* the press itself asks it: past the debug HUD or not */
        if(i<0)key_down(keys[k]);
    }
    /* after the last press: one of them may have ended the hold by itself (Enter in the load menu) */
    if(count){aw_keycombo_frame=frame;aw_keycombo_key=key_seen;aw_serial_link_ended=end_link;}
    else idle();
    if(ms)Q_snprintf(span,sizeof(span),"for %d ms",ms);else strcpy(span,"for one frame");
    Q_snprintf(line,sizeof(line),"sendkeycombo: pressed %s %s%s%s\n",names,span,his[0]?"; left alone, the player holds ":"",his);
    say(line);
}

/* ---- a load and New Game ---- */
static void load_started(void){if(holding())let_go(1,"load");if(load_before)load_before();}
static void keycombo_reset(int new_game){(void)new_game;if(holding())let_go(1,"New Game");}
static unsigned long keycombo_digest(void){int n=holding();return AW_ResetHash(AW_RESET_SEED,&n,sizeof(n));}
void AW_KeyComboInit(void)
{
    AW_ResetRegister("the keys held by dbg sendkeycombo",keycombo_reset,keycombo_digest);
    if(aw_save_load_started!=load_started){load_before=aw_save_load_started;aw_save_load_started=load_started;}
}
