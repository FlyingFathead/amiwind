/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_charmenu.c: dbg charactermenu, the engine side (aw_charmenu.h, OPENING-PLAYED-FROM-RESTART-75). A step waits for
 * its window to open (the ship's prompts, aw_intro.c; the character windows, aw_character.c AW_CharacterView), up to
 * AW_CM_WAIT seconds, then presses each key the decisions (aw_charmenu_rules.c) ask for through dbg menudelay's queue
 * (aw_menudelay.c AW_ScriptKey: at once while the delay is off, else at its pace, by Key_Event as a real key), looking
 * again after each key until the window has taken the choice or a check fails. Its last line is "charactermenu: STEP
 * WORD: done (...)" or "...: FAILED: ...", printed with the debug text off too. Nothing in the game is set directly.
 * Costs nothing untyped: the frame hook (aw_exec.c aw_charmenu_frame) is set only while a step waits or a key it
 * pressed waits in the queue. New Game ends a step under way (the reset registry). */
#include <string.h>
#include "quakedef.h"
#include "aw_charmenu.h"
#include "aw_character.h"
#include "aw_menudelay.h"
#include "aw_reset.h"
#include "aw_story.h"

/* quakedef.h: AW_IntroNamePromptOpen (the name entry open), AW_IntroPromptActive (a prompt open: the name entry or the
 * movement hint), AW_ReaderActive (a book or a note open takes the keys first), aw_cstrip_open_now (the container strip
 * open, aw_scene.c; it takes the keys first too) */
extern int con_asked_reply;                     /* console.c: printed with the debug text off too */
extern void (*aw_charmenu_frame)(void);           /* aw_exec.c: called each frame while set */

static aw_cm_goal_t goal;

static void say(const char *text){if(text && text[0]){con_asked_reply++;Con_Printf("%s",text);con_asked_reply--;}}
static void look(aw_cm_seen_t *s)
{
    aw_charview_t v;
    memset(s,0,sizeof(*s));
    s->input=key_dest==key_game;s->reader=AW_ReaderActive();s->container=aw_cstrip_open_now && aw_cstrip_open_now();
    s->prompt=AW_IntroNamePromptOpen()?1:AW_IntroPromptActive()?2:0;
    snprintf(s->typed,sizeof(s->typed),"%s",aw_story.name);
    AW_CharacterView(&v);
    s->menu=v.menu;s->row=v.row;s->race=v.race;s->clas=v.clas;s->birth=v.birth;
    s->confirming=v.confirming;s->confirm_yes=v.confirm_yes;s->stats_open=v.stats_open;
    s->class_window=AW_CharacterClassWindow();s->way_row=v.way_row;
    s->taken_race=aw_character.race;s->taken_class=aw_character.clas;s->taken_birth=aw_character.birth;
}
static int keycode(const aw_cm_key_t *k)
{
    switch(k->key){
    case AW_CMK_ENTER:return K_ENTER;
    case AW_CMK_ESCAPE:return K_ESCAPE;
    case AW_CMK_LEFT:return K_LEFTARROW;
    case AW_CMK_RIGHT:return K_RIGHTARROW;
    case AW_CMK_UP:return K_UPARROW;
    case AW_CMK_DOWN:return K_DOWNARROW;
    case AW_CMK_BACKSPACE:return K_BACKSPACE;
    default:return (unsigned char)k->ch;   /* AW_CMK_CHAR */
    }
}
static void step_end(const char *line){goal.on=goal.queued=0;aw_charmenu_frame=NULL;say(line);}
static void frame(void);
/* the next keys: at once while dbg menudelay is off (all in this call), else one, then the rest from the frame after
 * the queue has given it */
static void drive(void)
{
    aw_cm_seen_t s;aw_cm_key_t k;char out[240],why[120];int r,guard;
    for(guard=0;guard<=AW_CM_PRESSES && goal.on;guard++){
        look(&s);
        r=AW_CmNext(&goal,&s,&k,out,sizeof(out));
        if(r==2){
            if(realtime<goal.until){aw_charmenu_frame=frame;return;}   /* its window not open yet: look next frame */
            snprintf(why,sizeof(why),"FAILED: %s did not open within %d seconds",AW_CmWindowWord(goal.kind),AW_CM_WAIT);
            AW_CmLine(&goal,out,sizeof(out),-1,why);
        }
        if(r!=1){step_end(out);return;}
        r=AW_ScriptKey(keycode(&k),k.shift,AW_SI_CHARMENU);
        if(r<0){AW_CmLine(&goal,out,sizeof(out),-1,"FAILED: the scripted input queue is full");step_end(out);return;}
        if(!r){goal.queued=1;aw_charmenu_frame=frame;return;}   /* given at dbg menudelay's pace */
    }
}
static void frame(void)
{
    if(!goal.on){aw_charmenu_frame=NULL;return;}
    if(!goal.queued)drive();
}
static void key_given(int tag){(void)tag;goal.queued=0;}   /* the next key from the next frame */

static int find(int kind,const char *word,int *count)
{
    int i;
    if(kind==AW_CM_RACE){*count=aw_race_count;for(i=0;i<aw_race_count;i++)if(AW_CmMatch(word,aw_races[i].id,aw_races[i].name))return i;}
    if(kind==AW_CM_CLASS){*count=aw_class_count;for(i=0;i<aw_class_count;i++)if(AW_CmMatch(word,aw_classes[i].id,aw_classes[i].name))return i;}
    if(kind==AW_CM_SIGN){*count=aw_birth_count;for(i=0;i<aw_birth_count;i++)if(AW_CmMatch(word,aw_births[i].id,aw_births[i].name))return i;}
    return -1;
}
static void list(int kind)
{
    char line[1400];int i,n,len;
    n=kind==AW_CM_RACE?aw_race_count:kind==AW_CM_CLASS?aw_class_count:aw_birth_count;
    len=snprintf(line,sizeof(line),"charactermenu: %s:",kind==AW_CM_RACE?"races":kind==AW_CM_CLASS?"classes":"signs");
    for(i=0;i<n && len<(int)sizeof(line)-120;i++){
        const char *id=kind==AW_CM_RACE?aw_races[i].id:kind==AW_CM_CLASS?aw_classes[i].id:aw_births[i].id;
        const char *name=kind==AW_CM_RACE?aw_races[i].name:kind==AW_CM_CLASS?aw_classes[i].name:aw_births[i].name;
        len+=snprintf(line+len,sizeof(line)-len,"%s %s (%s)",i?",":"",name,id);
    }
    snprintf(line+len,sizeof(line)-len,"%s\n",n?"":" none (no character data loaded)");
    say(line);
}
static void status(void)
{
    aw_cm_seen_t s;char line[360];
    static const char *const menus[5]={"none","race","class","birthsign","review"};
    look(&s);
    snprintf(line,sizeof(line),"charactermenu: window %s, row %d, race %d, class %d, sign %d, box %s; prompt %s \"%s\"; "
             "book window %s, container strip %s; a step %s; keys reach it: %s\n",s.menu>=0 && s.menu<=4?menus[s.menu]:"?",
             s.row,s.race,s.clas,s.birth,s.confirming?(s.confirm_yes?"open (Yes lit)":"open (No lit)"):"closed",
             s.prompt==1?"the name entry":s.prompt==2?"the movement hint":"none",s.typed,s.reader?"open":"closed",
             s.container?"open":"closed",goal.on?"under way":"none",s.input?"yes":"no");
    say(line);
}
static void command(void)
{
    const char *w=Cmd_Argc()>1?Cmd_Argv(1):"status",*arg=Cmd_Argc()>2?Cmd_Argv(2):"";
    char why[200];int kind=0,i,count=0,target;
    if(!Q_strcasecmp((char *)w,"status") && Cmd_Argc()<=2){status();return;}
    if(!Q_strcasecmp((char *)w,"stop") && Cmd_Argc()==2){
        if(goal.on){AW_CmLine(&goal,why,sizeof(why),-1,"STOPPED");step_end(why);}
        else say("charactermenu: no step under way\n");
        return;
    }
    if(!Q_strcasecmp((char *)w,"list") && Cmd_Argc()==3){
        for(i=AW_CM_RACE;i<=AW_CM_SIGN;i++)if(!Q_strcasecmp((char *)arg,(char *)AW_CmStepWord(i)))kind=i;
        if(kind){list(kind);return;}
    }
    for(i=AW_CM_NAME;i<=AW_CM_REVIEW;i++)if(!Q_strcasecmp((char *)w,(char *)AW_CmStepWord(i)))kind=i;
    if(!kind || ((kind==AW_CM_OK || kind==AW_CM_REVIEW)?Cmd_Argc()!=2:Cmd_Argc()!=3)){
        Con_Printf("dbg charactermenu name NAME / ok / race RACE / class CLASS / sign SIGN / review; list race|class|sign; "
                   "status; stop: the opening's windows worked with their own keys ('_' for a space)\n");
        return;
    }
    if(goal.on){
        snprintf(why,sizeof(why),"charactermenu: %s: FAILED: a step is still under way (%s %s)\n",AW_CmStepWord(kind),
                 AW_CmStepWord(goal.kind),goal.text);
        say(why);return;
    }
    memset(&goal,0,sizeof(goal));goal.kind=kind;
    if(kind==AW_CM_NAME && !AW_CmNameOk(arg,goal.text,sizeof(goal.text))){
        snprintf(why,sizeof(why),"charactermenu: name %s: FAILED: letters, digits, space ('_'), apostrophe, hyphen and dot "
                 "only, at most %d\n",arg,AW_CM_TEXT-1);
        say(why);return;
    }
    if(kind==AW_CM_RACE || kind==AW_CM_CLASS || kind==AW_CM_SIGN){
        snprintf(goal.text,sizeof(goal.text),"%s",arg);
        if((target=find(kind,arg,&count))<0){
            snprintf(why,sizeof(why),"charactermenu: %s %s: FAILED: not in the catalogue (dbg charactermenu list %s)\n",
                     AW_CmStepWord(kind),arg,AW_CmStepWord(kind));
            say(why);return;
        }
        goal.target=target;goal.count=count;
    }
    goal.on=1;goal.until=realtime+AW_CM_WAIT;
    drive();
}
/* New Game and dbg restartgame: no step under way (debug state: a fresh start has none) */
static void charmenu_reset(int new_game){(void)new_game;memset(&goal,0,sizeof(goal));aw_charmenu_frame=NULL;}
static unsigned long charmenu_digest(void)
{
    unsigned char on=(unsigned char)goal.on;
    return AW_ResetHash(AW_RESET_SEED,&on,1);
}
void AW_CharMenuInit(void)
{
    Cmd_AddCommand("aw_charactermenu",command);   /* dbg charactermenu (OPENING-PLAYED-FROM-RESTART-75) */
    AW_ScriptOnDone(AW_SI_CHARMENU,key_given);
    AW_ResetRegister("the character windows by script (dbg charactermenu)",charmenu_reset,charmenu_digest);
}
