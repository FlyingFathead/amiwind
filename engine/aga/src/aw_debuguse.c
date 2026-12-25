/* SPDX-License-Identifier: GPL-2.0-or-later
 * The debug-use mark (SAVE-ANCESTRY-75): see aw_debuguse.h. No engine dependencies (tests/aga_debuguse_test.c). */
#include <stdio.h>
#include <string.h>
#include "aw_debuguse.h"

static unsigned word;   /* the session's kinds and its unknown bit */

/* the names and the families, by bit (tools/save_ancestry.py DEBUG_USE_BITS holds the same names) */
static const char *const names[16]={
    "gym visit","teleport","items given","god mode","no-clip","stats set","quest set","world changed","time set",
    "vanish","kind 10","kind 11","kind 12","kind 13","unknown history","kept"};
static const char *const families[16]={
    "dbg gym and its stations",
    "dbg tp, tp id, tp map, tp menu, door roulette, door go, scene, tpscene, recall, unstuck, recover, reset location, "
    "view, shroompicker, the galleries and test rooms, cam recall, facetrack, aw hors, aw nerevarine; coc, coe; "
    "Position, PositionCell and SetPos on the player",
    "dbg give, additem, inventory grant, gear, weapon, torch, soulgem, consume, condition, cycleitems here, cast spell "
    "grant and make, aw nerevarine; AddItem, RemoveItem, Equip, Drop, AddSpell, RemoveSpell, the soul gem functions",
    "dbg god, godmode, tp id ... god, tgm, god",
    "dbg noclip, noclip, tcl, fly",
    "dbg setattr, levelup use, raise and book, setlevel, maxstats, restorestats, superspeed, noburden, werewolf, "
    "quickchar, race, set race, characterchange, aw hors, aw nerevarine; Set, Mod and ModCurrent of the player's "
    "stats; BecomeWerewolf on the player",
    "dbg quest, quests, mwscript result, mwscript call journal, setglobal, raiserank and the faction and standing "
    "calls, aw hors, aw nerevarine; Journal, SetJournalIndex, AddTopic",
    "dbg kill, despawn, spawn, creatures off, combat calm, door lock and unlock, doorlocks off, weather, worldbounds "
    "off, companion, pickcompanion, companiontest, dbattack, levitate, cast now, cast strike, mwscript off and its "
    "calls that set (disposition, setlocal, startscript, stopscript, placeatpc, controls, forcegreeting, aifollow, "
    "summon); Enable, Disable, the AI packages, PlaceAtPC, PlaceAtMe, PlaceItem, Position, SetPos, SetAngle and the "
    "stats of another, ChangeWeather, ModRegion, StartScript, StopScript, Cast, ExplodeSpell, RemoveSpellEffects, "
    "Lock, Unlock, Activate, StartCombat, StopCombat and the other functions that set",
    "dbg time, set time, settime, timeofday, 24hrcycle, daynight off, cam recall",
    "dbg vanish, tp id ... vanish",
    "","","","","",""};

void AW_DebugUse(int kind){if(kind>=0 && kind<14)word|=1U<<kind;}
unsigned AW_DebugUseWord(void){return word;}
void AW_DebugUseReset(void){word=0;}
void AW_DebugUseLoaded(unsigned saved){
    word=(saved&AW_DEBUG_USE_KEPT)?saved&(AW_DEBUG_USE_KINDS|AW_DEBUG_USE_UNKNOWN):AW_DEBUG_USE_UNKNOWN;
}
const char *AW_DebugUseName(int bit){return bit>=0 && bit<16?names[bit]:"";}
const char *AW_DebugUseFamily(int bit){return bit>=0 && bit<16?families[bit]:"";}
int AW_DebugUseText(unsigned marks,char *out,int capacity){
    int bit,kinds=0,used=0,n;
    if(!out || capacity<1)return 0;
    out[0]=0;
    if(!(marks&AW_DEBUG_USE_KEPT)){
        snprintf(out,(size_t)capacity,"unknown (a save of a build that keeps no debug-use mark)");return -1;}
    if(!(marks&(AW_DEBUG_USE_KINDS|AW_DEBUG_USE_UNKNOWN))){snprintf(out,(size_t)capacity,"clean");return 0;}
    for(bit=0;bit<14;bit++){
        if(!(marks&(1U<<bit)))continue;
        n=snprintf(out+used,(size_t)(capacity-used),"%s%s",kinds?", ":"",names[bit]);
        kinds++;
        if(n<0 || n>=capacity-used){used=capacity-1;break;}
        used+=n;
    }
    if((marks&AW_DEBUG_USE_UNKNOWN) && used<capacity-1)
        snprintf(out+used,(size_t)(capacity-used),"%s",kinds?"; before that unknown (loaded from a save that kept no mark)":
                 "none since a load of a save that kept no mark; before that unknown");
    return kinds;
}
