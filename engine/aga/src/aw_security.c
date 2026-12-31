/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_security.c: locks and the tools used on them, the engine glue (aw_security.h; docs/GAME_FORMULAS.md "Crime,
 * sneaking, locks and detection", docs/INVENTORY.md "Lockpicks").
 *
 * Which way each piece follows (the original, OpenMW's reading of it, AmiWind's own): the rules are the original's as
 * OpenMW 0.53 reads them (mwmechanics/security.cpp, spelleffects.cpp, mechanicsmanagerimp.cpp unlockAttempted,
 * character.cpp 1730-1747, mwclass/container.cpp activate); the lines and sounds are the game's own (its GMSTs and SOUN
 * records, id1/security/settings.txt); AmiWind's: the pick happens at the hands' strike key (the original's pickprobe
 * group starts it at once); the held pick or probe is drawn in the hand with its own model and the pickprobe group since
 * v0.0.73 (PICKPROBE-HELD-MODEL-70: aw_hand_models.c, aw_view.c, aw_animpick_rules.inc); the action line of a locked
 * or trapped lock in the prompt's key-first words ("E: Unlock", "Mouse1: Pick lock"), and, an AMIWIND ADAPTATION, the
 * use key on a lock it does not open readies a lockpick carried (one kind at once, several from a short list, the best
 * first) or says that none is carried (LOCK-TRAP-PROMPT-WORDS-75); the original only plays its locked sound there and
 * leaves the readying to the inventory, which works as before.
 *
 * The lock is the one under the crosshair that has the frame's focus (aw_scene.c focus_kind: a hinged door, a load
 * door or a container), the same lock its key opens (aw_hinged_door.c lock_rule). A pick held in the right hand
 * (aw_inventory.h AW_INV_TOOL): the attack's strike key picks it (aw_combat.c player_strike through
 * aw_combat_player_tool), never a blow at anyone. A Touch spell with no actor in reach casts its Open and Lock effects
 * on it (aw_cast.c through aw_cast_touch_lock); a Target spell's bolt on the first lock along its line, when it gets
 * there (aw_cast_bolt_lock, OPEN-SPELL-TARGET-BOLT-LOCKS-70).
 *
 * Cost (the budget sheet): resident about 1.3 KB (this file's settings, lines and sound paths, read from the 1 KB
 * settings file at the first use and kept) and the 4.8 KB of door owners in aw_hinged_door.c (with their ranks and
 * freeing globals); per press one focus look (the frame's, cached), one item read (the hand's, cached), at most one
 * owner look-up (in memory; a container's area table, else one read of focus.awf; its rank and global asked of the
 * player's standing and the scripts' globals) and one sound; nothing per frame; no draw. */
#include <stdlib.h>
#include <string.h>
#include "quakedef.h"
#include "aw_debuguse.h"
#include "aw_security.h"
#include "aw_hinged_door.h"
#include "aw_inventory.h"
#include "aw_activate.h"
#include "aw_actorstate.h"
#include "aw_cast.h"
#include "aw_combat.h"
#include "aw_crime.h"
#include "aw_levelup.h"
#include "aw_msgbox.h"
#include "aw_roll.h"
#include "aw_statswin.h"
#include "aw_dial.h"
#include "aw_listbox.h"
#include "aw_tryalloc.h"
#include "aw_textdef.h"

/* DOOR-TRAPS-NOT-SPRUNG-55: a door's box (aw_hinged_door.c, aw_inventory.c; declared there and by their callers) */
int AW_DoorFocus(unsigned reference,int *level);
int AW_DoorFocusLines(int flags,int level,char *lock_line,char *trap_line,int size);
#define SETTINGS_FILE "security/settings.txt"
#define SKILL_SECURITY 18
#define USE_DISARM_TRAP 0           /* OpenMW ESM::Skill::Security_DisarmTrap */
#define USE_PICK_LOCK 1             /* ESM::Skill::Security_PickLock */
#define EFFECT_LOCK 12              /* the game's magic effect numbers (MGEF INDX) */
#define EFFECT_OPEN 13
#define SOUND_ENTITY (MAX_EDICTS+512)   /* a sound of no edict, apart from the doors' (aw_hinged_door.c MAX_EDICTS + 0..256) */
#define SOUND_CHANNEL 6
enum {T_LOCK_SUCCESS,T_LOCK_FAIL,T_LOCK_IMPOSSIBLE,T_TRAP_SUCCESS,T_TRAP_FAIL,T_TRAP_IMPOSSIBLE,T_OPEN_SUCCESS,
      T_LOCK_SPELL,T_REPAIR_SUCCESS,T_REPAIR_FAILED,T_USED_UP,T_REPAIR,T_USES,T_QUALITY,T_COUNT};
static const char *const text_keys[T_COUNT]={"sLockSuccess","sLockFail","sLockImpossible","sTrapSuccess","sTrapFail",
    "sTrapImpossible","sMagicOpenSuccess","sMagicLockSuccess","sRepairSuccess","sRepairFailed","sNotifyMessage51",
    "sRepair","sUses","sQuality"};
/* the words when an image has no line of its own (an older image): the masters' */
static const char *const text_fallback[T_COUNT]={"Lock pick success!","Lock pick failed.","Lock too complex.",
    "Trap disarmed!","Disarm trap failed.","Trap too complex, your chance to disarm it is zero",
    "Your spell has unlocked its target.","Your spell has locked its target.","Your repair succeeded!",
    "Your repair failed!","The %s has been used up.","Repair","Uses","Quality"};
enum {S_OPEN,S_OPEN_FAIL,S_DISARM,S_DISARM_FAIL,S_LOCKED_CHEST,S_REPAIR,S_REPAIR_FAIL,S_REPAIR_UP,S_COUNT};
static const char *const sound_keys[S_COUNT]={"open","open_fail","disarm","disarm_fail","locked_chest","repair",
    "repair_fail","repair_up"};
static struct {
    int loaded;aw_security_settings_t set;char text[T_COUNT][64],sound[S_COUNT][32];
} data;
static unsigned long picks,picked,impossible,used_up,opens,opened,locked_by_spell,trespasses,locked_chest;
static unsigned long probes,disarmed,trap_sounds;
static float last_chance;

/* ---- the settings file, read once ---- */
static void load(void){
    FILE *f=NULL;char line[200];int i;
    if(data.loaded)return;
    data.loaded=1;AW_SecurityDefaults(&data.set);
    for(i=0;i<T_COUNT;i++)snprintf(data.text[i],sizeof(data.text[i]),"%s",text_fallback[i]);
    if(COM_FOpenFile(SETTINGS_FILE,&f)<0 || !f)return;
    if(!fgets(line,sizeof(line),f) || strncmp(line,"AWSE1",5)){fclose(f);return;}
    while(fgets(line,sizeof(line),f)){
        char name[64],rest[160];float v;
        line[strcspn(line,"\r\n")]=0;
        if(Q_sscanf(line,"set %63s %f",name,&v)==2){AW_SecuritySetting(&data.set,name,v);continue;}
        if(!strncmp(line,"text ",5)){
            const char *p=line+5,*sp=strchr(p,' ');
            if(!sp)continue;
            for(i=0;i<T_COUNT;i++)if((int)strlen(text_keys[i])==sp-p && !strncmp(text_keys[i],p,sp-p))
                snprintf(data.text[i],sizeof(data.text[i]),"%s",sp+1);
            continue;
        }
        if(Q_sscanf(line,"sound %63s %159s",name,rest)==2 && strlen(rest)<sizeof(data.sound[0]))
            for(i=0;i<S_COUNT;i++)if(!strcmp(name,sound_keys[i]))memcpy(data.sound[i],rest,strlen(rest)+1);
    }
    fclose(f);
}
static void say(int which){AW_MsgBoxShow(data.text[which],NULL,0);}   /* OpenMW messageBox: the timed box */
/* the game's sound at the lock (OpenMW playSound3D at the target) */
static void sound_at(int which,const float *origin){
    sfx_t *s;vec3_t at;
    if(!data.sound[which][0] || !origin || !(s=S_PrecacheSound(data.sound[which])))return;
    VectorCopy(origin,at);
    S_StartSound(SOUND_ENTITY,SOUND_CHANNEL,s,at,1,1);
}

/* ---- the player ---- */
static void player_stats(float *agility,float *luck,float *security){
    aw_actor_t *p=AW_MwscriptPlayerRecord();
    if(p){*agility=AW_ActorStat(p,AWA_ATTRIBUTE+3);*luck=AW_ActorStat(p,AWA_ATTRIBUTE+7);
          *security=AW_ActorStat(p,AWA_SKILL+SKILL_SECURITY);return;}
    {aw_stats_sheet_t s;AW_StatsSheet(&s);*agility=s.attributes[3];*luck=s.attributes[7];*security=s.skills[SKILL_SECURITY];}
}
static float fatigue_term(void){
    float maximum=0,current=AW_CombatPlayerFatigue(&maximum);
    return AW_SecurityFatigueTerm(&data.set,current,maximum);
}

/* ---- the lock of the frame's focus ---- */
enum {LOCK_NONE,LOCK_HINGED,LOCK_LOAD,LOCK_CONTAINER};
static const char *const lock_kind[]={"none","hinged door","load door","container"};
/* KEY_ONLY (KEY-ONLY-LOCK-PICKABLE-75): the lock in force is the data's lock held by its key alone (lock level 0 with a
 * key: the engine holds it at level 1, aw_hinged_door.c original_lock, aw_inventory.c container_original_lock), no
 * script's or spell's lock change since; its level for the rules is the data's 0 (lock_level below) */
typedef struct {int kind,level,original,story,owned,key_only;unsigned reference;const char *trap;char name[96];vec3_t origin;} target_t;
static void key_only_of(target_t *t){
    t->key_only=t->kind==LOCK_CONTAINER?AW_ContainerKeyOnly(t->reference):t->kind?AW_DoorKeyOnly(t->reference):0;
}
/* the lock's level for the original's rules: 0 for a lock held by its key alone (OpenMW 0.53 cellref: its level is 0,
 * the reference locked), else the level in force */
static int lock_level(const target_t *t){return t->key_only?0:t->level;}
static int target(target_t *t){
    memset(t,0,sizeof(*t));
    switch(AW_SceneFocusKind()){
    case AW_FOCUS_HINGED:
        if(AW_HingedDoorAimed(&t->reference,t->origin,t->name,sizeof(t->name),&t->level,&t->original,&t->story))
            t->kind=LOCK_HINGED;
        break;
    case AW_FOCUS_DOOR:
        if(AW_SceneAimedLoadDoor(&t->reference,t->origin,t->name,sizeof(t->name))){
            t->kind=LOCK_LOAD;t->level=AW_DoorLockLevel(t->reference,&t->original);
        }
        break;
    case AW_FOCUS_THING:
        if(AW_InventoryAimedContainer(&t->reference,t->origin,t->name,sizeof(t->name),&t->level,&t->original,&t->owned))
            t->kind=LOCK_CONTAINER;
        break;
    }
    if(t->kind){t->trap=AW_TrapSpell(t->reference);key_only_of(t);}
    return t->kind;
}
static int owner_of(const target_t *t,char *owner,int size,int *faction){
    *faction=0;owner[0]=0;
    if(t->kind==LOCK_CONTAINER)return t->owned && size>32 && AW_InventoryContainerOwner(t->reference,owner,faction);
    return AW_DoorOwner(t->reference,owner,size,faction);
}
/* unlockAttempted: picking, probing or casting Open on an owned lock that is or ever was locked, or trapped: the
 * trespass, the crime rule's (aw_crime.c: a witness reports it) */
static void trespass(const target_t *t){
    char owner[40];int faction,owned=owner_of(t,owner,sizeof(owner),&faction);
    if(!AW_SecurityTrespass(owned,t->level,t->original,t->trap!=NULL))return;
    trespasses++;AW_CrimeTrespass(owner,faction,0);
}

/* ---- the tool in the right hand (ARENA-LOADOUT-WEAPON-LOST-78: with a practice loadout on the hand has its weapon,
 * and a pick or probe of the character's own neither takes the strike nor is spent) ---- */
extern int AW_InventoryHeldItem(int slot,aw_inventory_item_t *out);   /* aw_inventory.c: a loadout's item, else his own */
static int tool_in_hand(aw_inventory_item_t *it){
    return AW_InventoryHeldItem(AW_SLOT_RIGHT,it) && (it->flags&AW_INV_TOOL) &&
           (it->tool_kind==AW_TOOL_PICK || it->tool_kind==AW_TOOL_PROBE);
}
/* the same for one that only asks (aw_playstate.c): nothing is tried and no use is spent */
int AW_SecurityToolInHand(void);
int AW_SecurityToolInHand(void){aw_inventory_item_t it;return tool_in_hand(&it);}
static int uses_of(const aw_inventory_item_t *it){return (int)(it->health+.5f);}
static int uses_left(const aw_inventory_item_t *it){
    return AW_SecurityUsesLeft(AW_InventorySlotCondition(&aw_state,AW_SLOT_RIGHT),uses_of(it));
}
/* one use spent; with the last the copy goes and the hand is empty (OpenMW 0.53 security.cpp 74-76: removed with its
 * last use; the held one is its own copy, inventorystore.cpp unstacks on equip) */
static void use_spent(const aw_inventory_item_t *it){
    int uses=uses_of(it),left=uses_left(it)-1,k;
    if(left>0){AW_InventorySlotSetCondition(&aw_state,AW_SLOT_RIGHT,AW_SecurityUsesShare(left,uses));return;}
    AW_CombatEquipmentStore();
    k=AW_ItemInstFind(&aw_state,aw_state.inventory.equipped_serial[AW_SLOT_RIGHT]);
    if(k>=0)AW_ItemInstRemove(&aw_state,k);   /* its copy plain again (the slot naming it cleared) */
    AW_InventoryUnequip(&aw_state,it->id);
    AW_TX_CAUSE(("a lockpick or probe worn out (OpenMW security.cpp)"));   /* DBG-GOLD-TRANSACTION-LOG-75 */
    AW_ItemAdd(&aw_state,it->id,-1);
    AW_TX_CAUSE_END();
    AW_CombatEquipmentChanged();
    used_up++;
}
/* STATS-GYM-73 (aw_security.h; aw_gym.c sets it, NULL elsewhere): the try told as it was made, before its lock,
 * sound, line and skill use, with the uses before it was spent */
void (*aw_security_try)(const aw_security_try_t *x);
static void tried(const aw_inventory_item_t *it,const target_t *t,int is_probe,const float stats[4],int roll,int r,
                  int cost){
    aw_security_try_t x;
    if(!aw_security_try)return;
    x.probe=is_probe;x.tool=it->id;x.quality=it->tool_quality;x.uses_before=uses_left(it);x.uses=uses_of(it);
    x.copy=aw_state.inventory.equipped_serial[AW_SLOT_RIGHT];
    x.reference=t->reference;x.level=t->level;x.trap=t->trap;x.agility=stats[0];x.luck=stats[1];x.security=stats[2];
    x.fatigue_term=stats[3];x.chance=last_chance;x.roll=roll;x.result=r;x.cost=cost;
    aw_security_try(&x);
}
/* Security::pickLock on the lock T with the pick IT: 1 when a use was spent */
static int pick(const aw_inventory_item_t *it,const target_t *t){
    float s[4];int r,roll;
    if(t->story){Con_Printf("Lockpick: the opening's story holds this door's lock.\n");return 0;}
    /* an unlocked lock is not tried: no use spent (pickLock 34-39); KEY-ONLY-LOCK-PICKABLE-75: nor is a lock held by its
     * key alone, whose level is 0 (pickLock 32-35: "lock levels <= 0 can exist but they cannot be picked"): no use, no
     * trespass, no line, no sound; its key or an Open spell opens it */
    if(lock_level(t)<=0 || uses_left(it)<=0)return 0;
    player_stats(&s[0],&s[1],&s[2]);s[3]=fatigue_term();
    last_chance=AW_SecurityPickChance(&data.set,s[0],s[1],s[2],it->tool_quality,s[3],t->level);
    trespass(t);                                   /* before the roll, as unlockAttempted */
    picks++;
    roll=AW_Roll(100);r=AW_SecurityRoll(last_chance,roll);
    tried(it,t,0,s,roll,r,0);
    if(r==AW_SEC_SUCCESS && aw_object_lock)aw_object_lock(t->reference,0,0);   /* unlocked for good, kept and saved */
    sound_at(r==AW_SEC_SUCCESS?S_OPEN:S_OPEN_FAIL,t->origin);
    say(r==AW_SEC_SUCCESS?T_LOCK_SUCCESS:r==AW_SEC_FAIL?T_LOCK_FAIL:T_LOCK_IMPOSSIBLE);
    if(r==AW_SEC_SUCCESS){picked++;AW_LevelupUse(SKILL_SECURITY,USE_PICK_LOCK,1);}
    if(r==AW_SEC_IMPOSSIBLE)impossible++;
    use_spent(it);   /* a use spent either way (pickLock 74-76) */
    return 1;
}
/* Security::probeTrap on the trap of T with the probe IT: 1 when a use was spent. The trap spell's cost counts by
 * fTrapCostMult, which is 0 in Morrowind, Tribunal and Bloodmoon alike: the cost is not looked up (0), so a probe's
 * chance is the original's for the game data (a mod with another setting would need the spell row's cost here) */
static int probe(const aw_inventory_item_t *it,const target_t *t){
    float s[4];int r,roll,cost=0;
    if(!t->trap || t->story || uses_left(it)<=0)return 0;   /* no trap: not tried, no use spent (probeTrap 82-87) */
    player_stats(&s[0],&s[1],&s[2]);s[3]=fatigue_term();
    last_chance=AW_SecurityProbeChance(&data.set,s[0],s[1],s[2],it->tool_quality,s[3],cost);
    trespass(t);                                   /* before the roll, as unlockAttempted */
    probes++;
    roll=AW_Roll(100);r=AW_SecurityRoll(last_chance,roll);
    tried(it,t,1,s,roll,r,cost);
    if(r==AW_SEC_SUCCESS)AW_TrapDisarm(t->reference);   /* gone for good: its saved fact */
    sound_at(r==AW_SEC_SUCCESS?S_DISARM:S_DISARM_FAIL,t->origin);
    say(r==AW_SEC_SUCCESS?T_TRAP_SUCCESS:r==AW_SEC_FAIL?T_TRAP_FAIL:T_TRAP_IMPOSSIBLE);
    if(r==AW_SEC_SUCCESS){disarmed++;AW_LevelupUse(SKILL_SECURITY,USE_DISARM_TRAP,1);}
    if(r==AW_SEC_IMPOSSIBLE)impossible++;
    use_spent(it);   /* a use spent either way (probeTrap 125-127) */
    return 1;
}
/* aw_combat.c player_strike (aw_combat_player_tool): with a pick or a probe in the right hand the strike key is the
 * tool's, on the lock or the trap of the focus; 1 = taken (nothing is struck, whatever is in front) */
static int tool_strike(void){
    aw_inventory_item_t it;target_t t;
    if(!tool_in_hand(&it))return 0;
    load();
    if(target(&t)){
        if(it.tool_kind==AW_TOOL_PICK)pick(&it,&t);
        else probe(&it,&t);
    }
    return 1;
}
/* STATS-GYM-73 (aw_security.h): the strike key's work, for the gym's driver (the same path as the attack's) */
int AW_SecurityStrike(void){return tool_strike();}
/* aw_hinged_door.c (aw_trap_sound): a trap sprung (SPRUNG 1: "Disarm Trap Fail", the trap action's sound, OpenMW 0.53
 * container.cpp 197-200 and door.cpp) or disarmed by its key (0: "Disarm Trap", container.cpp 172-179), at the object
 * when it has the focus (the use is on it), else at the player */
static void trap_sound(unsigned reference,int sprung){
    target_t t;vec3_t at;
    load();
    if(target(&t) && t.reference==reference){VectorCopy(t.origin,at);}
    else if(sv.active && sv_player){VectorCopy(sv_player->v.origin,at);}
    else return;
    trap_sounds++;sound_at(sprung?S_DISARM_FAIL:S_DISARM,at);
}

/* ---- LOCK-TRAP-PROMPT-WORDS-75: the action line of the aimed lock, and a use the lock refused ----
 * The line (aw_security.h AW_SecurityLockPrompt): asked by the prompts while a hinged door or a locked or trapped load
 * door or container has the focus; the hand's item read (cached) only for a locked or trapped one, and one pass over
 * the 256 key bindings for the key's name (the bound ones compared, some tens). The refused use: on that key press
 * only, one pass over the carried kinds
 * (aw_inventory.c AW_InventoryCarried: the records in memory, or one pass over the item file past 8 kinds) and the
 * kinds' rows below (8 x 148 bytes, resident). */
extern int aw_magic_readied;   /* aw_hands.c (aw_hand_models.h): magic ready takes the attack key first (aw_cast.c) */
/* the hands' goal field of the player: up (1) for the weapon stance or the fists, NULL without hands in the progs */
static eval_t *hand_goal(void){return sv.active && sv_player?GetEdictFieldValue(sv_player,"aw_hand_goal"):NULL;}
/* the tool the attack key works with now: a lockpick or probe in the right hand with the hands up for it, not magic */
static int tool_readied(aw_inventory_item_t *it){
    eval_t *goal;
    if(!tool_in_hand(it) || aw_magic_readied)return 0;
    goal=hand_goal();
    return goal && goal->_float==1;
}
/* the hands up for the tool in the right hand (F's impulse, as aw_cycleitems.c hands_up; from the spell stance it puts
 * the magic away and the hands stay up) */
static void hands_up(void){
    eval_t *goal=hand_goal();
    if(goal && (goal->_float!=1 || aw_magic_readied))Cbuf_AddText("impulse 202\n");
}
/* the first key bound to COMMAND as the controls menu writes it ("E", "Mouse1", "Ctrl"): aw_textdef.c AW_TextKeyLabel */
static const char *bound_key(const char *command,char name[16]){return AW_TextKeyLabel(command,name,16);}
int AW_SecurityLockPrompt(int locked,int trapped,int key,const char *word,char *line,int size){
    aw_inventory_item_t it;int tool=AW_LOCK_TOOL_NONE,action,attacks;char use[16],attack[16];
    if((locked || trapped) && !(locked && key) && tool_readied(&it))
        tool=it.tool_kind==AW_TOOL_PICK?AW_LOCK_TOOL_PICK:AW_LOCK_TOOL_PROBE;
    action=AW_SecurityLockAction(locked,trapped,key,tool);
    attacks=action==AW_LOCK_ACT_PICK || action==AW_LOCK_ACT_DISARM;
    return AW_SecurityLockLine(action,word,attacks?NULL:bound_key("+aw_use",use),attacks?bound_key("+attack",attack):NULL,
                               line,size)?action:-1;
}
/* the lockpick kinds carried, best quality first (the first of equal ones kept first); their list's rows */
#define PICK_KINDS 8
#define NO_PICK_TEXT "You don't have a lockpick."   /* AmiWind's words: the original has no line for it */
typedef struct {char id[64],label[80];float quality;} pick_kind_t;
static pick_kind_t pick_kinds[PICK_KINDS];static int pick_kind_count;
static unsigned long lock_refusals,picks_readied,pick_lists,no_pick_notices;
static void pick_kind_add(void *ctx,int state_row,const aw_inventory_item_t *it,int file_row){
    int i,j;pick_kind_t *k;
    (void)ctx;(void)state_row;(void)file_row;
    if(!it || !(it->flags&AW_INV_TOOL) || it->tool_kind!=AW_TOOL_PICK)return;
    for(i=0;i<pick_kind_count && pick_kinds[i].quality>=it->tool_quality;i++){}
    if(i>=PICK_KINDS)return;                              /* a ninth kind, no better than the eight: left out */
    for(j=pick_kind_count<PICK_KINDS?pick_kind_count:PICK_KINDS-1;j>i;j--)pick_kinds[j]=pick_kinds[j-1];
    k=&pick_kinds[i];
    snprintf(k->id,sizeof(k->id),"%s",it->id);k->quality=it->tool_quality;
    snprintf(k->label,sizeof(k->label),"%.48s\t%.16s %.2f",it->name[0]?it->name:it->id,data.text[T_QUALITY],it->tool_quality);
    if(pick_kind_count<PICK_KINDS)pick_kind_count++;
}
/* lockpick ID readied: equipped in the right hand (its copy, as the inventory's Equip) and the hands up for it */
static void ready_pick(const char *id){
    aw_inventory_item_t it;
    if(!AW_InventoryRead(id,&it) || AW_StateGet(&aw_state,AW_ITEM,id)<1){Con_Printf("Lockpick: %s is not carried.\n",id);return;}
    AW_CombatEquipmentStore();
    if(!AW_InventoryEquipped(&aw_state,it.id) && !AW_InventoryEquip(&aw_state,&it)){
        AW_CombatEquipmentChanged();Con_Printf("Lockpick: %s could not be equipped.\n",it.id);return;
    }
    AW_CombatEquipmentChanged();
    hands_up();picks_readied++;
    Con_Printf("Lockpick: %s readied (quality %.2f).\n",it.id,it.tool_quality);
}
static const char *pick_label(void *ctx,int row){(void)ctx;return row>=0 && row<pick_kind_count?pick_kinds[row].label:"";}
static void pick_chosen(void *ctx,int row){(void)ctx;if(row>=0 && row<pick_kind_count)ready_pick(pick_kinds[row].id);}
/* aw_inventory.c container_open (aw_container_lock_refused) and aw_hinged_door.c use_door, AW_HingedDoorLoadLock
 * (aw_door_lock_refused): the player's use of REFERENCE refused by its lock, after the locked sound (aw_security.h) */
static void lock_refused(unsigned reference){
    aw_inventory_item_t it;aw_listbox_spec_t s;
    load();lock_refusals++;
    if(tool_in_hand(&it) && it.tool_kind==AW_TOOL_PICK){   /* the one in the hand: the attack key picks it */
        if(!tool_readied(&it)){hands_up();picks_readied++;}
        return;
    }
    pick_kind_count=0;
    AW_InventoryCarried(pick_kind_add,NULL);
    if(!pick_kind_count){no_pick_notices++;AW_MsgBoxShow(NO_PICK_TEXT,NULL,0);return;}
    if(pick_kind_count==1){ready_pick(pick_kinds[0].id);return;}
    if(AW_ListBoxActive())return;
    memset(&s,0,sizeof(s));
    s.title="Ready a lockpick";s.count=pick_kind_count;s.label=pick_label;s.chosen=pick_chosen;
    if(AW_ListBoxOpen(&s))pick_lists++;
    Con_Printf("Lockpick: %u refused its use; %d kinds carried, the list to choose one.\n",reference,pick_kind_count);
}

/* ---- the Open and Lock effects (spelleffects.cpp 1269-1322) of RANGE among E, on the lock T ---- */
static int lock_effect_in(const aw_spell_effect_t *e,int n,int range){
    int i;
    if(!e || n<=0)return 0;
    for(i=0;i<n;i++)if(e[i].range==range && (e[i].effect==EFFECT_OPEN || e[i].effect==EFFECT_LOCK))return 1;
    return 0;
}
static int lock_effects(target_t *t,const aw_spell_effect_t *e,int n,int range){
    int i,cast=0,magnitude;
    load();
    for(i=0;i<n;i++){
        if(e[i].range!=range || (e[i].effect!=EFFECT_OPEN && e[i].effect!=EFFECT_LOCK))continue;
        magnitude=(int)AW_CastMagnitude(e[i].magnitude_min,e[i].magnitude_max,(float)AW_Roll(32768)/32768.0f);
        cast++;
        if(e[i].effect==EFFECT_LOCK){
            if(!AW_SecurityLock(lock_level(t),magnitude) || !aw_object_lock)continue;
            if(magnitude>100)magnitude=100;
            aw_object_lock(t->reference,1,magnitude);t->level=magnitude;t->key_only=0;locked_by_spell++;
            sound_at(S_OPEN,t->origin);say(T_LOCK_SPELL);
            continue;
        }
        opens++;
        trespass(t);    /* the player's attempt, whoever cast it (OpenMW: the player, for the original's crime rule) */
        /* a lock held by its key alone: level 0, locked (spelleffects.cpp 1302-1304: any magnitude opens it) */
        switch(AW_SecurityOpen(lock_level(t),t->level>0,magnitude)){
        case AW_OPEN_UNLOCKS:
            if(aw_object_lock)aw_object_lock(t->reference,0,0);
            t->key_only=0;t->level=0;opened++;sound_at(S_OPEN,t->origin);say(T_OPEN_SUCCESS);break;
        case AW_OPEN_FAILS:sound_at(S_OPEN_FAIL,t->origin);break;
        }
    }
    return cast>0;
}
/* a Touch spell's on the lock of the focus (aw_cast.c through aw_cast_touch_lock, when no actor is in reach) */
static int touch_lock(const aw_spell_effect_t *e,int n){
    target_t t;
    if(!lock_effect_in(e,n,AW_RANGE_TOUCH) || !target(&t) || t.story)return 0;    /* the opening's own door is the story's */
    return lock_effects(&t,e,n,AW_RANGE_TOUCH);
}
/* ---- OPEN-SPELL-TARGET-BOLT-LOCKS-70: a Target spell's bolt on the lock it reaches ----
 * OpenMW 0.53 lands a magic bolt on whatever object it hits (mwworld/projectilemanager.cpp: the magic projectile's hit
 * casts on its target, spellcasting.cpp inflict), and spelleffects.cpp 1269-1322 apply Open and Lock to what canLock, a
 * door or a container, with the effect's magnitude against the lock level (the same as Touch above). Our bolt flies
 * from the eye along the view (aw_cast.c launch_effects), so the lock it reaches is the first lock along that line
 * within its flight: each kind asked by its own ray test, the crosshair's (a hinged door, a load door, a container),
 * the nearest kept for the bolt's slot with the distance, and the effects land when the bolt gets there (aw_cast.c
 * bolts_frame, AW_SecurityBoltReaches); an actor nearer along the line takes the bolt first, as before. Cost: at the
 * cast of a bolt that carries Open or Lock, one pass over the hinged doors, the load doors and the place's container
 * rows with their ray tests; 4 kept locks (about 0.6 KB); nothing per frame. */
#define BOLT_LOCKS 4                       /* aw_cast.c BOLTS: one kept lock for each bolt in flight */
static target_t bolt_lock[BOLT_LOCKS];
static unsigned long bolt_locks_aimed,bolt_locks_reached;
static int target_in_line(target_t *t,float reach,float *distance){
    target_t c;float d;
    memset(t,0,sizeof(*t));*distance=-1;
    memset(&c,0,sizeof(c));
    if(AW_HingedDoorInLine(reach,&d,&c.reference,c.origin,c.name,sizeof(c.name),&c.level,&c.original,&c.story)){
        c.kind=LOCK_HINGED;*t=c;*distance=d;
    }
    memset(&c,0,sizeof(c));
    if(AW_SceneLoadDoorInLine(reach,&d,&c.reference,c.origin,c.name,sizeof(c.name)) && (*distance<0 || d<*distance)){
        c.kind=LOCK_LOAD;c.level=AW_DoorLockLevel(c.reference,&c.original);*t=c;*distance=d;
    }
    memset(&c,0,sizeof(c));
    if(AW_InventoryContainerInLine(reach,&d,&c.reference,c.origin,c.name,sizeof(c.name),&c.level,&c.original,&c.owned) &&
       (*distance<0 || d<*distance)){
        c.kind=LOCK_CONTAINER;*t=c;*distance=d;
    }
    if(t->kind){t->trap=AW_TrapSpell(t->reference);key_only_of(t);}
    return t->kind;
}
/* aw_cast.c (aw_cast_bolt_lock), as bolt SLOT leaves: 1 when it carries a Target Open or Lock and a lock is in its line
 * within REACH (*DISTANCE from the eye; the opening's own door is the story's and takes none) */
static int bolt_aim(int slot,const aw_spell_effect_t *e,int n,float reach,float *distance){
    if(slot<0 || slot>=BOLT_LOCKS)return 0;
    bolt_lock[slot].kind=LOCK_NONE;
    if(!lock_effect_in(e,n,AW_RANGE_TARGET) || !target_in_line(&bolt_lock[slot],reach,distance))return 0;
    if(bolt_lock[slot].story){bolt_lock[slot].kind=LOCK_NONE;return 0;}
    bolt_locks_aimed++;
    return 1;
}
/* aw_cast.c (aw_cast_bolt_lock_land), when bolt SLOT reaches its lock: the Target Open and Lock effects on it, once */
static int bolt_reached(int slot,const aw_spell_effect_t *e,int n){
    target_t t;
    if(slot<0 || slot>=BOLT_LOCKS || !bolt_lock[slot].kind)return 0;
    t=bolt_lock[slot];bolt_lock[slot].kind=LOCK_NONE;bolt_locks_reached++;
    return lock_effects(&t,e,n,AW_RANGE_TARGET);
}

/* aw_inventory.c container_open: a locked container refused (OpenMW container.cpp 203-207: "LockedChest") */
static void container_locked(const float *origin){load();locked_chest++;sound_at(S_LOCKED_CHEST,origin);}

/* ---- repair with a tool (REPAIR-WITH-TOOLS-70; OpenMW 0.53 mwmechanics/repair.cpp 20-113, mwgui/repair.cpp) ----
 * A repair hammer or tongs used from the inventory opens the repair list: the player's weapons and armour below their
 * full condition (aw_mwhost.c AW_MwscriptRepairables, the merchant's list, a worn copy of its own as its own row), in
 * the list box (aw_listbox.c: the AmiWind way of showing it), its title the tool, its uses and quality. Choosing a row
 * repairs it once by the original's rule (one use spent first; the chance (0.1 Strength + 0.1 Luck + Armorer) x the
 * fatigue term; a roll 0..99 at or below it adds the larger of 1 and fRepairAmountMult x quality x the roll points, up
 * to the full condition, Armorer trained, the Repair sound and sRepairSuccess; else Repair Fail and sRepairFailed), and
 * the list stays open for the next (GEAR-DURABILITY-REPAIR-PLAY-73: one try per click or Enter, as OpenMW's window
 * stays between tries, Repair::onRepairItem; its rows, the title's uses and the line under the rows written again after
 * every try; before, the list closed and opened again a frame later, so a quick second click fell on the world). The
 * window opens with Item Repair Up (mwgui/repair.cpp setPtr). A tool's last use: the copy goes, sNotifyMessage51 says
 * so, and the next copy of the same tool goes on (Item Repair Up); with none left the window closes. The line under the
 * rows is AmiWind's (the maintainer's ask of 9 December 2026; the original's window does not show it): Armorer,
 * Strength, Luck and the fatigue share now, the chance in percent and the most one success restores. The uses of the
 * copy in use are the tool's condition (saved). Cost: the rows (64 x 104 bytes) while the list is open, freed when it
 * closes; per try one read of the list (AW_MwscriptRepairables); nothing per frame. */
#define SKILL_ARMORER 1
#define USE_REPAIR 0                /* ESM::Skill::Armorer_Repair */
#define REPAIR_ROWS 64
#define REPAIR_LABEL 64
typedef struct {aw_dial_ware_t ware;int max,now;char label[REPAIR_LABEL];} repair_row_t;
static repair_row_t *repair_rows;static int repair_count;
static char repair_tool[64],repair_title[128],repair_line[96],repair_pending[64];
static unsigned long repairs,repaired,repair_tools_used_up;
static int repair_last_roll=-1;static float repair_last_chance;   /* REPAIR-ALL-WORD-75: the last try's, for its check */
static void player_body(float *strength,float *luck,float *armorer){
    aw_actor_t *p=AW_MwscriptPlayerRecord();
    if(p){*strength=AW_ActorStat(p,AWA_ATTRIBUTE+0);*luck=AW_ActorStat(p,AWA_ATTRIBUTE+7);
          *armorer=AW_ActorStat(p,AWA_SKILL+SKILL_ARMORER);return;}
    {aw_stats_sheet_t s;AW_StatsSheet(&s);*strength=s.attributes[0];*luck=s.attributes[7];*armorer=s.skills[SKILL_ARMORER];}
}
/* the game's line with the tool's NAME in place of its %s (the line is the data's: never used as a format) */
static void say_used_up(const char *name){
    char out[160];const char *t=data.text[T_USED_UP],*at=strstr(t,"%s");
    if(at)snprintf(out,sizeof(out),"%.*s%.64s%.40s",(int)(at-t),t,name,at+2);
    else snprintf(out,sizeof(out),"%s",t);
    AW_MsgBoxShow(out,NULL,0);
}
static void ui_sound(int which){if(data.sound[which][0])S_LocalSound(data.sound[which]);}
/* the repair tool ID carried: its record, its uses left (the condition share of the copy in use) */
static int repair_tool_read(const char *id,aw_inventory_item_t *it,int *left){
    if(!id[0] || AW_StateGet(&aw_state,AW_ITEM,id)<1 || !AW_InventoryRead(id,it) || !(it->flags&AW_INV_TOOL) ||
       it->tool_kind!=AW_TOOL_REPAIR)return 0;
    *left=AW_SecurityUsesLeft(AW_InventoryCondition(id),uses_of(it));
    return 1;
}
static const char *repair_label(void *ctx,int row){(void)ctx;return repair_rows && row>=0 && row<repair_count?repair_rows[row].label:"";}
static const char *repair_detail(void *ctx,int row){(void)ctx;(void)row;return repair_line;}
static void repair_closed(void *ctx){(void)ctx;free(repair_rows);repair_rows=NULL;repair_count=0;}
/* the rows: the player's weapons and armour below their full condition (aw_mwhost.c AW_MwscriptRepairables, a worn
 * copy its own row), or the one row that says there is nothing to repair; 0 without the memory for the read */
static int repair_fill(void){
    aw_dial_ware_t *wares;int *max,*now,n,i;
    if(!repair_rows)return 0;
    /* the list's own arrays on the heap for the read (not on the 68k stack) */
    wares=(aw_dial_ware_t *)AW_TryCalloc(REPAIR_ROWS,sizeof(*wares));max=(int *)AW_TryCalloc(2*REPAIR_ROWS,sizeof(int));
    if(!wares || !max){free(wares);free(max);return 0;}
    now=max+REPAIR_ROWS;
    n=AW_MwscriptRepairables(wares,max,now,REPAIR_ROWS);
    memset(repair_rows,0,REPAIR_ROWS*sizeof(*repair_rows));
    for(i=0;i<n;i++){
        repair_rows[i].ware=wares[i];repair_rows[i].max=max[i];repair_rows[i].now=now[i];
        snprintf(repair_rows[i].label,REPAIR_LABEL,"%.40s%s\t%d/%d",wares[i].name[0]?wares[i].name:wares[i].id,
                 wares[i].row>=0?" (worn)":"",now[i],max[i]);
    }
    free(wares);free(max);
    if(n<=0){snprintf(repair_rows[0].label,REPAIR_LABEL,"Nothing to repair.");n=1;}   /* AmiWind's words: the list is empty */
    return repair_count=n;
}
/* the title (the tool, its uses left, its quality: OpenMW's window) and the line under the rows from the same values a
 * try uses (player_body, the fatigue term, AW_SecurityRepairChance): "Armorer 30 Str 50 Luck 40 Fatigue 100%", then
 * in the dimmer ink "chance 49%, up to 216" (the share of the rolls that succeed, the most one success restores);
 * 64 characters at most with three-figure values, the box's width in the console's small font */
static void repair_lines(const aw_inventory_item_t *tool,int left){
    float strength,luck,armorer,maximum=0,fatigue=AW_CombatPlayerFatigue(&maximum),chance;
    snprintf(repair_title,sizeof(repair_title),"%.20s: %.48s  %.16s %d  %.16s %.2f",data.text[T_REPAIR],
             tool->name[0]?tool->name:tool->id,data.text[T_USES],left,data.text[T_QUALITY],tool->tool_quality);
    player_body(&strength,&luck,&armorer);
    chance=AW_SecurityRepairChance(strength,luck,armorer,AW_SecurityFatigueTerm(&data.set,fatigue,maximum));
    snprintf(repair_line,sizeof(repair_line),"Armorer %d Str %d Luck %d Fatigue %d%%\tchance %d%%, up to %d",
             (int)armorer,(int)strength,(int)luck,AW_SecurityFatiguePercent(fatigue,maximum),
             AW_SecurityRepairPercent(chance),AW_SecurityRepairMost(&data.set,tool->tool_quality,chance));
}
/* INVISIBILITY-NEVER-BROKEN-75 (aw_cast.c break_invisibility sets it; NULL, as in a fixture: nothing ends) */
void (*aw_security_invisibility_break)(struct edict_s *actor,const char *cause);
/* Repair::repair on row ROW with the tool of the list */
static void repair_chosen(void *ctx,int row){
    aw_inventory_item_t tool;int left,uses,r,points;float strength,luck,armorer,chance;repair_row_t *x;
    (void)ctx;
    if(!repair_rows || row<0 || row>=repair_count || !repair_tool_read(repair_tool,&tool,&left) || left<=0)return;
    x=&repair_rows[row];uses=uses_of(&tool);
    if(x->max<=0)return;                                   /* the row that says there is nothing to repair */
    /* INVISIBILITY-NEVER-BROKEN-75: a repair try ends the player's Invisibility (repair.cpp 25) */
    if(aw_security_invisibility_break)aw_security_invisibility_break(NULL,"a repair try");
    left--;                                                /* the use first (repair.cpp 30-33) */
    AW_InventorySetCondition(tool.id,AW_SecurityUsesShare(left,uses));
    player_body(&strength,&luck,&armorer);
    chance=AW_SecurityRepairChance(strength,luck,armorer,fatigue_term());
    r=AW_Roll(100);repairs++;points=x->now;repair_last_roll=r;repair_last_chance=chance;
    if((float)r<=chance){
        points=AW_SecurityRepaired(x->now,AW_SecurityRepairAmount(&data.set,tool.tool_quality,r),x->max);
        AW_MwscriptMendCopy(x->ware.id,x->ware.row,(float)points/(float)x->max);
        repaired++;ui_sound(S_REPAIR);say(T_REPAIR_SUCCESS);
        AW_LevelupUse(SKILL_ARMORER,USE_REPAIR,1);
    }else{ui_sound(S_REPAIR_FAIL);say(T_REPAIR_FAILED);}
    /* each try for a session's log: the roll against the chance, the condition after, the uses left */
    Con_Printf("Repair: %s%s roll %d, chance %.2f: %s, %d/%d; %s %d uses left.\n",x->ware.id,x->ware.row>=0?" (worn)":"",
               r,chance,(float)r<=chance?"repaired":"failed",points,x->max,tool.id,left);
    if(left<=0){                                           /* used up: the copy goes, the next one goes on (95-111) */
        AW_TX_CAUSE(("a repair tool worn out on %s (OpenMW repair.cpp)",x->ware.id));   /* DBG-GOLD-TRANSACTION-LOG-75 */
        AW_ItemAdd(&aw_state,tool.id,-1);repair_tools_used_up++;
        AW_TX_CAUSE_END();
        say_used_up(tool.name[0]?tool.name:tool.id);
        if(AW_StateGet(&aw_state,AW_ITEM,tool.id)>0){AW_InventorySetCondition(tool.id,1);ui_sound(S_REPAIR_UP);}
        else{AW_ListBoxRows(0);return;}                    /* no tool left: the window closes after this try */
    }
    /* the window stays for the next try (Repair::onRepairItem: updateRepairView): the rows, the uses, the line now */
    if(!repair_tool_read(repair_tool,&tool,&left) || !repair_fill()){AW_ListBoxRows(0);return;}
    repair_lines(&tool,left);
    AW_ListBoxRows(repair_count);
}
/* the repair window of the tool ID (mwgui/repair.cpp setPtr: Item Repair Up as it opens); 1 opened */
static int repair_open(const char *id){
    aw_inventory_item_t tool;aw_listbox_spec_t s;int left;
    load();
    if(AW_ListBoxActive())return 1;
    if(!repair_tool_read(id,&tool,&left) || left<=0){Con_Printf("Repair: no repair tool %s carried.\n",id);return 0;}
    repair_closed(NULL);
    /* the rows on the heap while the window is open (not on the 68k stack) */
    if(!(repair_rows=(repair_row_t *)AW_TryCalloc(REPAIR_ROWS,sizeof(*repair_rows))) || !repair_fill()){
        repair_closed(NULL);return 0;
    }
    snprintf(repair_tool,sizeof(repair_tool),"%s",tool.id);
    repair_lines(&tool,left);
    memset(&s,0,sizeof(s));
    s.title=repair_title;s.count=repair_count;s.label=repair_label;s.chosen=repair_chosen;s.closed=repair_closed;
    s.detail=repair_detail;s.stays=1;
    if(!AW_ListBoxOpen(&s)){repair_closed(NULL);return 0;}
    ui_sound(S_REPAIR_UP);return 1;                        /* Item Repair Up as the window opens */
}
/* REPAIR-ALL-WORD-75 (aw_security.h): what dbg inventory repair reads of the open list (aw_repairall.c); nothing set */
int AW_SecurityRepairListRows(char *tool,int size){
    if(!repair_rows)return -1;
    if(tool && size>0)snprintf(tool,(size_t)size,"%s",repair_tool);
    return repair_count;
}
int AW_SecurityRepairListRow(int r,char *id,int idsize,char *name,int namesize,int *slot,int *now,int *max){
    const repair_row_t *x;
    if(!repair_rows || r<0 || r>=repair_count || repair_rows[r].max<=0)return 0;
    x=&repair_rows[r];
    snprintf(id,(size_t)idsize,"%s",x->ware.id);snprintf(name,(size_t)namesize,"%s",x->ware.name);
    *slot=x->ware.row;*now=x->now;*max=x->max;
    return 1;
}
void AW_SecurityRepairCounts(unsigned long *tries,unsigned long *won){*tries=repairs;*won=repaired;}
int AW_SecurityRepairLast(int *roll,float *chance){
    if(repair_last_roll<0)return 0;
    *roll=repair_last_roll;*chance=repair_last_chance;return 1;
}
int AW_SecurityRepairPoints(float quality,int roll){load();return AW_SecurityRepairAmount(&data.set,quality,roll);}
/* the hooks the inventory's use goes through (aw_alchemy.c set them first: kept, and asked for every other item) */
static int (*use_before)(const aw_inventory_item_t *it);
static int (*worldui_use_before)(const aw_inventory_item_t *it);
static void (*window_open_before)(void);
static int (*command_before)(void);
static int is_repair_tool(const aw_inventory_item_t *it){
    return it && (it->flags&AW_INV_TOOL) && it->tool_kind==AW_TOOL_REPAIR;
}
/* the console's aw_inventory use ID: the list at once */
static int inventory_use(const aw_inventory_item_t *it){
    if(is_repair_tool(it))return repair_open(it->id);
    return use_before?use_before(it):0;
}
/* the inventory window's Use: 2 = the list opens once the window has closed (as the alchemy window does) */
static int worldui_use(const aw_inventory_item_t *it){
    if(is_repair_tool(it)){snprintf(repair_pending,sizeof(repair_pending),"%s",it->id);return 2;}   /* its sound as it opens */
    return worldui_use_before?worldui_use_before(it):0;
}
static void window_open(void){
    if(repair_pending[0]){char id[64];snprintf(id,sizeof(id),"%s",repair_pending);repair_pending[0]=0;repair_open(id);return;}
    if(window_open_before)window_open_before();
}
/* aw_inventory condition <slot / "ID"> <percent> (dbg condition; GEAR-DURABILITY-REPAIR-PLAY-73, for tests and scripted
 * sessions): the condition of the piece worn in that slot (that copy alone, AW_InventorySlotSetCondition) or of the
 * carried copies of ID (AW_InventorySetCondition) set to PERCENT of its full condition, and the combat sheet's rating
 * read again; nothing else (no break, no unequip, no use spent). A worn copy and a carried copy of one kind: the slot
 * first, then the ID. */
static const char *const condition_words[10]={"helmet","cuirass","greaves","lpauldron","rpauldron","lgauntlet",
    "rgauntlet","boots","weapon","shield"};
static const int condition_slots[10]={AW_SLOT_HELMET,AW_SLOT_CUIRASS,AW_SLOT_GREAVES,AW_SLOT_LPAULDRON,AW_SLOT_RPAULDRON,
    AW_SLOT_LGAUNTLET,AW_SLOT_RGAUNTLET,AW_SLOT_BOOTS,AW_SLOT_RIGHT,AW_SLOT_LEFT};
static void condition_command(void){
    const char *what=Cmd_Argv(2),*value=Cmd_Argv(3),*c;int percent=0;float before,share=0;int slot=-1,i,ok;
    aw_inventory_item_t it;
    if(Cmd_Argc()<2 || Cmd_Argc()>4){
        Con_Printf("Usage: aw_inventory condition [<helmet/cuirass/greaves/lpauldron/rpauldron/lgauntlet/rgauntlet/boots/"
                   "weapon/shield / \"item id\"> [percent 0-100]]\n");
        return;
    }
    /* alone: every worn piece with a condition, now and full (a session's log) */
    if(Cmd_Argc()==2){
        for(i=0;i<10;i++)if(AW_InventoryEquippedItem(condition_slots[i],&it) && it.health>0)
            Con_Printf("Condition: %s %s %d/%d\n",condition_words[i],it.id,
                       (int)(AW_InventorySlotCondition(&aw_state,condition_slots[i])*it.health+.5f),(int)it.health);
        return;
    }
    /* a whole percent, digits only (no strtod: the C library's reaches 68040-unimplemented FPU instructions, which the
     * engine build refuses, fpu-unimplemented.json) */
    if(Cmd_Argc()==4){
        for(c=value;*c>='0' && *c<='9' && percent<=100;c++)percent=percent*10+(*c-'0');
        if(c==value || *c || percent>100){Con_Printf("Condition: %s is not a whole percent from 0 to 100.\n",value);return;}
        share=(float)percent/100.0f;
    }
    for(i=0;i<10;i++)if(!Q_strcasecmp((char *)what,(char *)condition_words[i]))slot=condition_slots[i];
    if(slot>=0){
        if(!AW_InventoryEquippedItem(slot,&it) || !(it.health>0)){Con_Printf("Condition: nothing with a condition worn as %s.\n",what);return;}
        before=AW_InventorySlotCondition(&aw_state,slot);
        ok=Cmd_Argc()==3 || AW_InventorySlotSetCondition(&aw_state,slot,share);
    }else{
        if(AW_StateGet(&aw_state,AW_ITEM,what)<1 || !AW_InventoryRead(what,&it) || !(it.health>0)){
            Con_Printf("Condition: no %s with a condition carried.\n",what);return;
        }
        before=AW_InventoryCondition(what);
        ok=Cmd_Argc()==3 || AW_InventorySetCondition(what,share);
    }
    /* one piece: its condition now (the carried copies' when an ID names it) */
    if(Cmd_Argc()==3){
        Con_Printf("Condition: %s%s %d/%d\n",it.id,slot>=0?" (worn)":"",(int)(before*it.health+.5f),(int)it.health);
        return;
    }
    if(!ok){Con_Printf("Condition: %s could not be set.\n",what);return;}
    AW_DebugUse(AW_DEBUG_USE_ITEMS);   /* SAVE-ANCESTRY-75: the debug-use mark */
    AW_CombatEquipmentChanged();   /* the rating and the sheet's weapon and shield as they are now */
    Con_Printf("Condition: %s%s %d/%d -> %d/%d\n",it.id,slot>=0?" (worn)":"",(int)(before*it.health+.5f),(int)it.health,
               (int)(share*it.health+.5f),(int)it.health);
}
/* aw_inventory repair "ID": the window of that tool (for tests and scripted sessions) */
static int inventory_command(void){
    if(!Q_strcasecmp(Cmd_Argv(1),"condition")){condition_command();return 1;}
    if(!Q_strcasecmp(Cmd_Argv(1),"repair")){
        if(Cmd_Argc()<3){
            Con_Printf("Usage: aw_inventory repair <repair tool id>  (%lu repairs, %lu repaired, %lu tools used up)\n",
                       repairs,repaired,repair_tools_used_up);
            if(repair_rows)Con_Printf("Repair window: %s / %s / %d rows\n",repair_title,repair_line,repair_count);
        }
        else repair_open(Cmd_Argv(2));
        return 1;
    }
    return command_before?command_before():0;
}

/* ---- dbg door security / pick ---- */
void AW_SecurityCommand(int first){
    const char *w=Cmd_Argv(first);aw_inventory_item_t it;target_t t;int hand,kind;
    load();
    if(!Q_strcasecmp((char *)w,"pick")){
        if(!tool_in_hand(&it)){Con_Printf("Security: no lockpick or probe in the right hand (equip one: Inventory, Equip).\n");return;}
        if(!target(&t)){Con_Printf("Security: no door or container has the focus.\n");return;}
        Con_Printf("Security: %s %u (%s), lock %d%s%s.\n",lock_kind[t.kind],t.reference,t.name,t.level,
                   t.trap?", trapped: ":"",t.trap?t.trap:"");
        tool_strike();
        target(&t);
        Con_Printf("Security: lock now %d, %s; chance was %.1f; %lu picks (%lu picked), %lu probes (%lu disarmed).\n",
                   t.level,t.trap?"still trapped":"no trap",last_chance,picks,picked,probes,disarmed);
        return;
    }
    kind=target(&t);hand=tool_in_hand(&it);
    if(kind){
        char owner[40];int faction,owned=owner_of(&t,owner,sizeof(owner),&faction);
        Con_Printf("Security: %s %u \"%s\": lock %d (data %d)%s%s%s%s%s%s\n",lock_kind[t.kind],t.reference,t.name,t.level,
                   t.original,t.key_only?", held by its key alone (no pick; its key or Open)":"",
                   t.story?", the opening's story holds it":"",t.trap?", trapped: ":"",t.trap?t.trap:"",
                   owned?(faction?", faction ":", owner "):"",owned?owner:"");
        /* DOOR-TRAPS-NOT-SPRUNG-55: what a door's focus box says (the Morrowind name-label style; aw_hinged_door.c
         * AW_DoorFocus, aw_inventory.c AW_DoorFocusLines), for a test session to read */
        if(t.kind==LOCK_HINGED || t.kind==LOCK_LOAD){
            char lock_line[48],trap_line[48];int shown=0,flags=AW_DoorFocus(t.reference,&shown);
            if(AW_DoorFocusLines(flags,shown,lock_line,trap_line,sizeof(lock_line)))
                Con_Printf("Security: its box says %s%s%s.\n",lock_line,lock_line[0] && trap_line[0]?", ":"",trap_line);
            else Con_Printf("Security: its box says its name only.\n");
        }
    }else Con_Printf("Security: no door or container has the focus.\n");
    if(hand){
        float agility,luck,security,ft=fatigue_term();
        player_stats(&agility,&luck,&security);
        Con_Printf("Security: in hand %s (%s), %d of %d uses, quality %.2f; Security %.0f, Agility %.0f, Luck %.0f, "
                   "fatigue term %.2f",it.name,it.tool_kind==AW_TOOL_PICK?"lockpick":"probe",uses_left(&it),uses_of(&it),
                   it.tool_quality,security,agility,luck,ft);
        if(kind && it.tool_kind==AW_TOOL_PICK)
            Con_Printf("; chance %.1f",AW_SecurityPickChance(&data.set,agility,luck,security,it.tool_quality,ft,t.level));
        if(kind && it.tool_kind==AW_TOOL_PROBE)
            Con_Printf("; chance %.1f",AW_SecurityProbeChance(&data.set,agility,luck,security,it.tool_quality,ft,0));
        Con_Printf(".\n");
    }else Con_Printf("Security: no lockpick or probe in the right hand.\n");
    Con_Printf("Security: %lu picks (%lu picked), %lu probes (%lu disarmed), %lu too complex, %lu tools used up; Open %lu "
               "(%lu unlocked), Lock %lu; bolts at a lock %lu (%lu reached); %lu trespasses; %lu locked chests, %lu trap "
               "sounds; settings %s, fPickLockMult %g.\n",
               picks,picked,probes,disarmed,impossible,used_up,opens,opened,locked_by_spell,bolt_locks_aimed,
               bolt_locks_reached,trespasses,locked_chest,trap_sounds,data.sound[S_OPEN][0]?"read":"not on this disk",
               data.set.pick_lock_mult);
    /* LOCK-TRAP-PROMPT-WORDS-75: the uses a lock refused and what came of them, for a session's log */
    Con_Printf("Security: %lu uses refused by a lock: %lu lockpicks readied, %lu lists to choose one, %lu \"%s\".\n",
               lock_refusals,picks_readied,pick_lists,no_pick_notices,NO_PICK_TEXT);
}

void AW_SecurityInit(void){
    extern int (*aw_combat_player_tool)(void);                                  /* aw_combat.c */
    extern int (*aw_cast_touch_lock)(const aw_spell_effect_t *e,int n);         /* aw_cast.c */
    extern int (*aw_cast_bolt_lock)(int slot,const aw_spell_effect_t *e,int n,float reach,float *distance);
    extern int (*aw_cast_bolt_lock_land)(int slot,const aw_spell_effect_t *e,int n);   /* aw_cast.c too */
    extern void (*aw_container_locked)(const float *origin);                    /* aw_inventory.c */
    aw_combat_player_tool=tool_strike;aw_cast_touch_lock=touch_lock;aw_container_locked=container_locked;
    aw_cast_bolt_lock=bolt_aim;aw_cast_bolt_lock_land=bolt_reached;   /* OPEN-SPELL-TARGET-BOLT-LOCKS-70 */
    aw_trap_sound=trap_sound;   /* aw_hinged_door.c: a trap sprung or disarmed by its key (TRAPS-WHEN-OPENED-63) */
    /* LOCK-TRAP-PROMPT-WORDS-75: the player's use a lock refused (aw_inventory.c, aw_hinged_door.c) */
    aw_container_lock_refused=lock_refused;aw_door_lock_refused=lock_refused;
    /* REPAIR-WITH-TOOLS-70: a repair tool's use (the alchemy's hooks kept for every other item: AW_AlchemyInit runs
     * before AW_HingedDoorInit, aw_debug.c) */
    use_before=aw_inventory_use;aw_inventory_use=inventory_use;
    worldui_use_before=aw_worldui_use;aw_worldui_use=worldui_use;
    window_open_before=aw_worldui_alchemy_open;aw_worldui_alchemy_open=window_open;
    command_before=aw_inventory_command;aw_inventory_command=inventory_command;
}
