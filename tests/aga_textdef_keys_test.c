/* SPDX-License-Identifier: GPL-2.0-or-later
 * PROMPT-KEYS-BOUND-75: the keys the prompts name (engine/aga/src/aw_textdef.c AW_TextKeyName, AW_TextKeyLabel,
 * AW_TextKeyIs, AW_TextUsePrompt), over this fixture's bindings: a key as the controls menu writes it ("E", "Mouse1",
 * "Tab", "Up"), the first key bound to a command, and the use prompt with the key first ("E: Take"), which follows a
 * rebinding of the use key ("F: Take") and says "Use: Take" with none bound. Before, every prompt wrote a fixed "E"
 * (and the load door "Enter: E"); these functions did not exist. The rest of aw_textdef.c's engine part stands on the
 * stand-ins below. */
#include "quakedef.h"
#include "aw_textdef.h"
#include "aw_character.h"
#include "aw_story.h"
#include "aw_state.h"
#include "aw_clock.h"
#include "aw_mwvm.h"
#include "aw_reset.h"
#include "aw_pcstanding.h"
#include <assert.h>
#include <strings.h>

char *keybindings[256];
client_state_t cl;
aw_character_t aw_character;aw_class_t aw_classes[32];aw_race_t aw_races[16];int aw_race_count,aw_class_count;
aw_story_t aw_story;aw_state_t aw_state;
int (*aw_msgbox_tutorial)(const char *text,char *out,int capacity);
int (*aw_intro_hint_text)(const char *source,char *out,int capacity);
int (*aw_opening_defines)(const char *source,char *out,int capacity);
/* keys.c's names: a printable key its own character (lower case), the others in capitals */
char *Key_KeynumToString(int keynum){
    static char one[2];
    switch(keynum){
    case K_MOUSE1:return "MOUSE1";
    case K_TAB:return "TAB";
    case K_UPARROW:return "UPARROW";
    case K_CTRL:return "CTRL";
    }
    if(keynum>32 && keynum<127){one[0]=(char)keynum;one[1]=0;return one;}
    return "<UNKNOWN KEYNUM>";
}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
char *Cvar_VariableString(char *name){(void)name;return "";}
int AW_ClockEnsure(void){return 1;}
int AW_MwscriptGlobalPrefix(const char *text,int run,int *length){(void)text;(void)run;(void)length;return -1;}
int AW_MwscriptGlobalType(int global){(void)global;return -1;}
float AW_MwvmGlobalFloat(int global){(void)global;return 0;}
int32_t AW_MwvmGlobalInt(int global){(void)global;return 0;}
int AW_ResetRegister(const char *name,aw_reset_fn reset,aw_reset_digest_fn digest){(void)name;(void)reset;(void)digest;return 1;}
int AW_StandingCrime(void){return 0;}
int32_t AW_StateGet(const aw_state_t *state,int kind,const char *id){(void)state;(void)kind;(void)id;return 0;}

int main(void){
    char name[16],line[32];
    /* config/keymaps.cfg's defaults for these */
    keybindings['e']="+aw_use";keybindings[K_MOUSE1]="+attack";keybindings['i']="aw_inventory";keybindings[K_TAB]="aw_tab";
    /* a key as the controls menu writes it: first letter upper, the rest lower, the arrows by their words */
    assert(!strcmp(AW_TextKeyName('e',name,sizeof(name)),"E") && !strcmp(AW_TextKeyName(K_MOUSE1,name,sizeof(name)),"Mouse1"));
    assert(!strcmp(AW_TextKeyName(K_TAB,name,sizeof(name)),"Tab") && !strcmp(AW_TextKeyName(K_UPARROW,name,sizeof(name)),"Up"));
    assert(!strcmp(AW_TextKeyName(K_CTRL,name,sizeof(name)),"Ctrl") && !strcmp(AW_TextKeyName('o',name,sizeof(name)),"O"));
    assert(!strcmp(AW_TextKeyName(K_MOUSE1,name,4),"Mou"));                 /* cut to the room given */
    /* the first key bound to a command (its case ignored); none: NULL */
    assert(!strcmp(AW_TextKeyLabel("+aw_use",name,sizeof(name)),"E") && !strcmp(AW_TextKeyLabel("+ATTACK",name,sizeof(name)),"Mouse1"));
    assert(!strcmp(AW_TextKeyLabel("aw_inventory",name,sizeof(name)),"I") && !AW_TextKeyLabel("aw_nothing",name,sizeof(name)));
    assert(!AW_TextKeyLabel(NULL,name,sizeof(name)) && !AW_TextKeyLabel("+aw_use",name,1));
    assert(AW_TextKeyIs('e',"+aw_use") && AW_TextKeyIs('i',"AW_INVENTORY") && !AW_TextKeyIs('f',"+aw_use"));
    assert(!AW_TextKeyIs(-1,"+aw_use") && !AW_TextKeyIs(300,"+aw_use") && !AW_TextKeyIs('e',NULL));
    /* the use prompt: the key first, then the word */
    assert(AW_TextUsePrompt("Take",line,sizeof(line)) && !strcmp(line,"E: Take"));
    assert(AW_TextUsePrompt("Enter",line,sizeof(line)) && !strcmp(line,"E: Enter"));
    /* the use key moved to F: every prompt follows it; on both, the first (lowest key number) is named */
    keybindings['e']=NULL;keybindings['f']="+aw_use";
    assert(AW_TextUsePrompt("Talk",line,sizeof(line)) && !strcmp(line,"F: Talk") && AW_TextKeyIs('f',"+aw_use"));
    keybindings['e']="+aw_use";
    assert(AW_TextUsePrompt("Talk",line,sizeof(line)) && !strcmp(line,"E: Talk"));
    /* on the mouse: its name as the menu writes it */
    keybindings['e']=keybindings['f']=NULL;keybindings[K_MOUSE1]="+aw_use";
    assert(AW_TextUsePrompt("Read",line,sizeof(line)) && !strcmp(line,"Mouse1: Read"));
    /* nothing bound to it: the action's name stands in */
    keybindings[K_MOUSE1]=NULL;
    assert(AW_TextUsePrompt("Search",line,sizeof(line)) && !strcmp(line,"Use: Search"));
    /* no room, no word: nothing written */
    keybindings['e']="+aw_use";
    assert(!AW_TextUsePrompt("Take",line,7) && !line[0] && AW_TextUsePrompt("Take",line,8) && !strcmp(line,"E: Take"));
    assert(!AW_TextUsePrompt("",line,sizeof(line)) && !line[0] && !AW_TextUsePrompt(NULL,line,sizeof(line)));
    assert(!AW_TextUsePrompt("Take",NULL,8));
    /* the tutorial's own words for a key stay as they were (OPENING-TUTORIAL-KEYS-65) */
    keybindings[K_MOUSE1]="+attack";
    assert(!strcmp(AW_TextBoundKeyForCommand("+aw_use"),"E") && !strcmp(AW_TextBoundKeyForCommand("+attack"),"the left mouse button"));
    printf("prompt keys ok\n");
    return 0;
}
