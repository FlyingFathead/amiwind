/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg inventory use, dbg inventory equip and dbg magic select (aw_winkeys.h, DBG-WINDOW-KEYS-75): the engine's side.
 * The console command aw_winkeys (the console's dbg routes "inventory use", "inventory equip" and "magic select" to it,
 * aw_console.c; "inventory repair" too, which runs AW_RepairAllRun, aw_repairall.h, REPAIR-ALL-WORD-75) opens the window with the key the player bound to it, pressed as the keyboard gives it (Key_Event), and
 * gives the rules (aw_winkeys_rules.c) the open window through what aw_worldui.c and aw_statswin.c show of it; every
 * key the rules press goes through Key_Event as well, so it reaches the window by the way a real key does (the message
 * box over a window first, then the window's key handler, aw_worldui.c AW_WorldUIKey).
 * THE OPENING KEY: Key_Event puts the key's binding (aw_inventory, aw_magicmenu) at the command buffer's end, as for any
 * key of the game. A script step runs its line and then its end-step line (aw_exec.c start_command: both put at the
 * buffer's start), so a window opened from the buffer's end would open after the step has ended. The binding's command
 * is therefore taken off the buffer's end at once, exactly as the key put it there, and run here: the same command the
 * key runs, the same opening and its checks (aw_worldui.c AW_InventoryOpen; aw_statswin.c AW_MagicMenuOpen). Anything
 * that takes the key before its binding (a message box, the death prompt, the travel, wait or intro screen, the
 * inspector, the gym's help key) takes it here too: nothing is put in the buffer and the word says the key opened
 * nothing.
 * THE MENU'S WORDS (DBG-NEWGAME-MAINMENU-ALIASES-77): the console routes dbg menurows, dbg menu pick and dbg exitmenu
 * here too (aw_winkeys menurows, pick LABEL, exitmenu), handed to aw_menu.c, which works the title menu, the pause menu,
 * their questions and the credits with their own keys; no resident command of their own.
 * COST: nothing a frame and nothing allocated; one console command (aw_winkeys); the use key's name (16 bytes) and code
 * kept while a word runs. */
#include "quakedef.h"
#include "aw_winkeys.h"
#include "aw_keycombo.h"
#include "aw_repairall.h"
#include "aw_inventory.h"
#include "aw_character.h"
#include "aw_statswin.h"
#include "aw_msgbox.h"
#include "aw_quickchar.h"
#include "aw_story.h"
#include "aw_alchemy.h"

extern int con_asked_reply;          /* console.c: > 0 while a reply a script asked for prints */
extern sizebuf_t cmd_text;           /* cmd.c: the command buffer */

static void say(void *ctx,const char *line){(void)ctx;con_asked_reply++;Con_Printf("%s",line);con_asked_reply--;}
static void key(int k){Key_Event(k,true);Key_Event(k,false);}
static void press_list(int which){
    static const int codes[]={0,K_HOME,K_UPARROW,K_DOWNARROW,K_ENTER,K_TAB,0,K_ESCAPE};
    if(which>=AW_WINKEYS_KEY_HOME && which<=AW_WINKEYS_KEY_CLOSE && codes[which])key(codes[which]);
}

/* the open inventory window (aw_worldui.c) */
static char use_name[16];static int use_code;
static int inv_rows(void *c){(void)c;return AW_InventoryWindowRows();}
static int inv_row(void *c,int r,char *id,int is,char *name,int ns){(void)c;return AW_InventoryWindowRow(r,id,is,name,ns);}
static int inv_selected(void *c){(void)c;return AW_InventoryWindowSelected();}
static int inv_category(void *c){(void)c;return AW_InventoryWindowCategory();}
static int inv_kind(void *c){(void)c;return AW_InventoryWindowKind();}
static const char *inv_box(void *c){(void)c;return AW_InventoryWindowBox();}
static long inv_carried(void *c,const char *id){(void)c;return (long)AW_StateGet(&aw_state,AW_ITEM,id);}
static int inv_worn(void *c,const char *id){(void)c;return AW_InventoryEquipped(&aw_state,id)>0;}
static const char *inv_notice(void *c){(void)c;return AW_InventoryWindowNotice();}
static const char *inv_cast_answer(void *c){(void)c;return AW_CastScrollAnswer();}
static const char *inv_use_key(void *c){(void)c;return use_name;}
static const char *inv_reading(void *c){(void)c;return AW_ReaderOpenId();}
static void inv_press(void *c,int which){
    (void)c;
    if(which==AW_WINKEYS_KEY_USE){if(use_code)key(use_code);return;}
    press_list(which);
}
/* the open Magic window (aw_statswin.c); a magic item's record id from its row in the player's item table */
static int mg_rows(void *c){(void)c;return AW_MagicWindowRows();}
static int mg_row(void *c,int r,char *id,int is,char *name,int ns){
    int power=0,index=-1;(void)c;
    if(!AW_MagicWindowRow(r,&power,&index,name,ns))return -1;
    if(id && is>0){
        id[0]=0;
        if(power==AW_WINKEYS_MAGIC_ITEM && index>=0 && index<AW_ItemCount(&aw_state))
            Q_strcpy_bounded(id,AW_ITEM_ID(&aw_state,index),is);
    }
    return power;
}
static int mg_cursor(void *c){(void)c;return AW_MagicWindowCursor();}
static int mg_selected(void *c){(void)c;return AW_MagicWindowSelected();}
static int mg_castable(void *c){(void)c;return AW_MagicWindowCastable();}
static int mg_status(void *c,char *out,int size){(void)c;return aw_magic_status && aw_magic_status(out,size);}
static void mg_press(void *c,int which){(void)c;if(which!=AW_WINKEYS_KEY_USE)press_list(which);}

/* the first key the player bound to COMMAND (by key number), -1 none */
static int bound_key(const char *command){
    int k;
    for(k=0;k<256;k++)if(keybindings[k] && !Q_strcasecmp(keybindings[k],(char *)command))return k;
    return -1;
}
/* KEY pressed and let go as the keyboard gives it; the line its binding put at the command buffer's end taken off and
 * run now. 1 the binding's command ran, 0 the key put nothing there (something took it first), -1 it put something else
 * there (left in the buffer) */
static int press_open(int k){
    char line[64];int before=cmd_text.cursize,n=keybindings[k]?(int)strlen(keybindings[k]):0;
    Key_Event(k,true);Key_Event(k,false);
    if(cmd_text.cursize==before)return 0;
    if(n<1 || n>=(int)sizeof(line) || cmd_text.cursize!=before+n+1 || memcmp(cmd_text.data+before,keybindings[k],(size_t)n) ||
       cmd_text.data[before+n]!='\n')return -1;
    memcpy(line,cmd_text.data+before,(size_t)n);line[n]=0;
    cmd_text.cursize=before;
    Cmd_ExecuteString(line,src_command);
    return 1;
}
/* the words' run once they are read (aw_winkeys.h AW_WinKeysRun): the console's word and dbg autoheal's drink */
int AW_WinKeysRun(int what,const char *item,int count,void (*say_line)(void *ctx,const char *line)){
    aw_winkeys_inventory_t w;aw_winkeys_magic_t m;void (*out)(void *ctx,const char *line)=say_line?say_line:say;
    char line[AW_WINKEYS_LINE];const char *command,*word,*shut;int k,ran,magic,open,r;unsigned long asks;
    magic=what==AW_WINKEYS_SELECT;word=AW_WinKeysWord(what);command=magic?"aw_magicmenu":"aw_inventory";
    if(!sv.active){Q_snprintf(line,sizeof(line),"%s: FAILED: start or load a game first\n",word);out(NULL,line);
        return AW_WINKEYS_FAILED;}
    /* the window's key reaches its binding only from the game: another window or the console keeps it */
    if(AW_WorldUIActive()){
        Q_snprintf(line,sizeof(line),"%s: FAILED: another window is open (%s): its keys are its own\n",word,AW_WorldUIName());
        out(NULL,line);return AW_WINKEYS_FAILED;}
    if(key_dest!=key_game){
        Q_snprintf(line,sizeof(line),"%s: FAILED: the %s has the keys (the window's key would not reach its binding)\n",word,
                   key_dest==key_console?"console":"menu");out(NULL,line);return AW_WINKEYS_FAILED;}
    if((k=bound_key(command))<0){
        Q_snprintf(line,sizeof(line),"%s: FAILED: no key is bound to %s (the player opens the window with it)\n",word,command);
        out(NULL,line);return AW_WINKEYS_FAILED;}
    asks=magic?AW_WorldUIMenuAsks():AW_InventoryOpenAsks();
    ran=press_open(k);
    open=magic?AW_MagicWindowRows()>=0:AW_InventoryWindowRows()>=0;
    if(!open){
        if(ran<0)shut="the key put another command first";
        else if(!ran)shut="the key did not reach its binding (a box or a screen of the game took it first)";
        else if((magic?AW_WorldUIMenuAsks():AW_InventoryOpenAsks())==asks)
            shut=magic && !aw_character.valid?"no character yet":"its command opened nothing";
        else shut=magic?AW_WorldUIMenuShutReason():AW_InventoryShutReason();
        Q_snprintf(line,sizeof(line),"%s: %s: window shut: the %s key (%s) opened nothing: %s\n",word,ran<0?"FAILED":"REFUSED",
                   magic?"Magic":"inventory",Key_KeynumToString(k),shut?shut:"no reason given");
        out(NULL,line);return ran<0?AW_WINKEYS_FAILED:AW_WINKEYS_REFUSED;
    }
    if(magic){
        memset(&m,0,sizeof(m));
        m.rows=mg_rows;m.row=mg_row;m.cursor=mg_cursor;m.selected=mg_selected;m.castable=mg_castable;m.status=mg_status;
        m.press=mg_press;m.say=out;
        return AW_WinKeysMagic(&m,item);
    }
    use_name[0]=0;use_code=AW_InventoryWindowUseKey(use_name,sizeof(use_name));
    memset(&w,0,sizeof(w));
    w.rows=inv_rows;w.row=inv_row;w.selected=inv_selected;w.category=inv_category;w.kind=inv_kind;w.box=inv_box;
    w.carried=inv_carried;w.worn=inv_worn;w.notice=inv_notice;w.use_key=inv_use_key;w.press=inv_press;w.say=out;
    w.cast_answer=inv_cast_answer;w.reading=inv_reading;
    r=AW_WinKeysInventory(&w,what,item,count);
    use_code=0;
    return r;
}
/* dbg menurows, dbg menu pick LABEL and dbg exitmenu (DBG-NEWGAME-MAINMENU-ALIASES-77): the menu's words, worked by
 * aw_menu.c AW_MenuScriptWords with the menu's own keys; a label typed as several words is joined by one space */
static void menu_words(void){
    char what[12],label[48];int i,n=0,k;
    Q_strcpy_bounded(what,Cmd_Argv(1),sizeof(what));label[0]=0;
    for(i=2;i<Cmd_Argc();i++){
        k=(int)strlen(Cmd_Argv(i));
        if(n+k+2>(int)sizeof(label)){say(NULL,"menu pick: REFUSED: the label is too long (dbg menurows names the rows)\n");return;}
        if(n)label[n++]=' ';
        strcpy(label+n,Cmd_Argv(i));n+=k;
    }
    if(n && strcmp(what,"pick")){
        say(NULL,!strcmp(what,"exitmenu")?"exitmenu: REFUSED: it takes no words\n":"Menu rows: REFUSED: it takes no words\n");return;}
    AW_MenuScriptWords(what,label);
}
/* Debug actions run only on request. No queue, frame hook or simulated OS input.
 * Do not type through ordinary bindings. Use the focused name editor and
 * validate the entire edit before touching a character. Enter is a separate action. */
extern qboolean keydown[256];
extern int AW_TravelBoxUp(void);
#define input_refused AW_KeySendRefused   /* aw_keycombo.c: the line, and a script's step cancelled */

static void input_command(int text){
    const char *word,*why,*name="";int i,n,code,ship;
    char line[96];
    if(Cmd_Argc()!=3 || !Cmd_Argv(2)[0]){
        input_refused(text?"one text argument (quote spaces)":"one named key");return;
    }
    if((why=AW_ScriptKeysBlocked())!=NULL){input_refused(why);return;}
    word=Cmd_Argv(2);
    if(text){
        n=(int)strlen(word);
        /* The intersection of the dbg route and both ASCII name editors. Reject
         * control codes and high bytes instead of folding them into other keys. */
        for(i=0;i<n;i++){
            int c=(unsigned char)word[i];
            if(!((c>='a' && c<='z') || (c>='A' && c<='Z') || (c>='0' && c<='9') ||
                 c==' ' || c==39 || c=='-' || c=='.' || c=='_' || c=='+' || c==',' || c==':')){
                input_refused("unsupported character in name");return;
            }
        }
        if(AW_MovieActive() || AW_MsgBoxActive() || AW_MsgBoxAskOpen() || AW_WorldUICountBoxOpen() ||
           AW_TravelBoxUp() || AW_WaitWindowName()[0] || AW_ReaderActive() ||
           (aw_cstrip_open_now && aw_cstrip_open_now()) || AW_QuickCharActive() || AW_CharacterActive()){
            input_refused("another window has focus");return;
        }
        ship=key_dest==key_game && AW_IntroNamePromptOpen() && !AW_WorldUIActive();
        if(ship){
            if(strlen(aw_story.name)+(size_t)n>=sizeof(aw_story.name)){
                input_refused("player name too long");return;
            }
            for(i=0;i<n;i++)AW_NameEdit(aw_story.name,sizeof(aw_story.name),(unsigned char)word[i]);
        }else if(key_dest!=key_menu || !AW_WorldUIActive() || !AW_AlchemyTypeName(word)){
            input_refused("focus a player or potion name field and check space remaining");return;
        }
        Q_snprintf(line,sizeof(line),"sendkeys: typed %d in %s name\n",n,ship?"player":"potion");
    }else{
        code=AW_KeyNamed(word,&name);
        if(!code){input_refused("one named special key only");return;}
        if(keydown[code] || keydown[K_SHIFT] || keydown[K_CTRL] || keydown[K_ALT]){
            input_refused("key or modifier already held");return;
        }
        if(key_dest==key_game && code!=K_ESCAPE && !AW_IntroPromptActive() && !AW_ReaderActive() &&
           !AW_CharacterActive() && !AW_QuickCharActive() && !AW_MsgBoxActive() && !AW_MovieActive()){
            input_refused("no window has the keys");return;
        }
        Q_snprintf(line,sizeof(line),"sendkey: tapped %s\n",name);
        key(code);
    }
    say(NULL,line);
}


static void winkeys_command(void){
    aw_winkeys_args_t a;char *argv[3],words[3][AW_WINKEYS_NAME+8],why[200],line[AW_WINKEYS_LINE];int argc=0,i;
    if(Cmd_Argc()>1 && (!strcmp(Cmd_Argv(1),"sendkey") || !strcmp(Cmd_Argv(1),"sendkeys"))){
        input_command(!strcmp(Cmd_Argv(1),"sendkeys"));return;}
    if(Cmd_Argc()>1 && !strcmp(Cmd_Argv(1),"sendkeycombo")){AW_KeyComboCommand();return;}
    if(Cmd_Argc()>1 && !strcmp(Cmd_Argv(1),"sendmouse")){AW_KeyComboCommand();return;}
    if(Cmd_Argc()>1 && (!strcmp(Cmd_Argv(1),"menurows") || !strcmp(Cmd_Argv(1),"pick") || !strcmp(Cmd_Argv(1),"exitmenu"))){
        menu_words();return;}
    if(Cmd_Argc()-1>3){say(NULL,"winkeys: FAILED: at most three words: use ITEM [COUNT], equip ITEM, select ITEM or repair\n");return;}
    /* the words copied: the opening key's command below is run through the console's parser, which overwrites them */
    for(i=1;i<Cmd_Argc();i++){Q_strcpy_bounded(words[argc],Cmd_Argv(i),sizeof(words[0]));argv[argc]=words[argc];argc++;}
    if(!AW_WinKeysArgs(argc,argv,&a,why,(int)sizeof(why))){
        Q_snprintf(line,sizeof(line),"%s: FAILED: %s\n",AW_WinKeysWord(a.what),why);say(NULL,line);return;}
    if(a.what==AW_WINKEYS_REPAIR){(void)AW_RepairAllRun();return;}   /* dbg inventory repair (aw_repairall.h) */
    (void)AW_WinKeysRun(a.what,a.item,a.count,NULL);
}
void AW_WinKeysInit(void){Cmd_AddCommand("aw_winkeys",winkeys_command);}
