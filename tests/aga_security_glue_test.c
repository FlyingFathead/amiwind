/* SPDX-License-Identifier: GPL-2.0-or-later
 * The engine side of locks and tools (engine/aga/src/aw_security.c) on stand-ins of the parts it asks: the lock of the
 * frame's focus (a hinged door, a load door, a container), the right hand, the player's stats, the crime rule, the
 * world change list's lock, the sounds and lines. LOCKPICK-OPEN-67, LOCKED-CONTAINERS-NEVER-OPEN-67:
 *   - no pick in the right hand: the strike is the fight's; a pick: the strike is the lock's, never a blow, whatever
 *     has the focus;
 *   - a locked lock: the roll by Security::pickLock's chance, unlocked for good on a success (the world change list),
 *     the game's sound at the lock and its line, Security trained, one use spent either way; too complex: the line,
 *     the fail sound, a use spent; an unlocked lock and the opening's story door: nothing spent;
 *   - the last use: the copy goes and the hand is empty;
 *   - an owned lock is trespassing (the crime rule), an unowned one is not;
 *   - a Touch spell's Open and Lock on the lock of the focus; a locked container's use plays LockedChest. */
#include "quakedef.h"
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
#include <assert.h>
#include <ctype.h>
#include <math.h>
#include <stdarg.h>
#include <strings.h>

aw_state_t aw_state;
/* dbg transactionlog's hooks (aw_state.c; DBG-GOLD-TRANSACTION-LOG-75): off here, so a change names no cause */
void (*aw_tx_item)(const char *id,int32_t before,int32_t after,const char *cause,unsigned long caller);
void AW_TxCause(const char *fmt,...){(void)fmt;}
void AW_TxCauseEnd(void){}
server_t sv;edict_t *sv_player;static edict_t player_edict;
void (*aw_trap_sound)(unsigned reference,int sprung);   /* aw_hinged_door.c in the engine */
int (*aw_object_lock)(unsigned reference,int lock,int level);
int (*aw_combat_player_tool)(void);
int (*aw_cast_touch_lock)(const aw_spell_effect_t *e,int n);
void (*aw_container_locked)(const float *origin);

static const char *settings=
    "AWSE1\n"
    "set fPickLockMult -1\n"
    "set fFatigueBase 1.25\n"
    "text sLockSuccess Lock pick success!\n"
    "text sLockFail Lock pick failed.\n"
    "text sLockImpossible Lock too complex.\n"
    "text sMagicOpenSuccess Your spell has unlocked its target.\n"
    "text sMagicLockSuccess Your spell has locked its target.\n"
    "text sTrapSuccess Trap disarmed!\n"
    "text sTrapFail Disarm trap failed.\n"
    "text sRepairSuccess Your repair succeeded!\n"
    "text sRepairFailed Your repair failed!\n"
    "text sNotifyMessage51 The %s has been used up.\n"
    "text sRepair Repair\n"
    "text sUses Uses\n"
    "text sQuality Quality\n"
    "sound repair security/repair.wav\n"
    "sound repair_fail security/repair_fail.wav\n"
    "sound repair_up security/repair_up.wav\n"
    "sound open security/open.wav\n"
    "sound open_fail security/open_fail.wav\n"
    "sound disarm security/disarm.wav\n"
    "sound disarm_fail security/disarm_fail.wav\n"
    "sound locked_chest security/locked_chest.wav\n";
int COM_FOpenFile(char *path,FILE **f){
    if(strcmp(path,"security/settings.txt")){*f=NULL;return -1;}
    *f=tmpfile();fputs(settings,*f);rewind(*f);return (int)strlen(settings);
}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
static char *argv1,*argv2,*argv3;
char *Cmd_Argv(int i){return i==1 && argv1?argv1:i==2 && argv2?argv2:i==3 && argv3?argv3:"";}
int Cmd_Argc(void){return argv3?4:argv2?3:argv1?2:1;}
static char cbuf[128];static int cbufs;
void Cbuf_AddText(char *text){snprintf(cbuf,sizeof(cbuf),"%s",text);cbufs++;}
static char local_sound[64];static int local_sounds;
void S_LocalSound(char *name){snprintf(local_sound,sizeof(local_sound),"%s",name);local_sounds++;}
/* REPAIR-WITH-TOOLS-70: the inventory's use hooks (aw_inventory.c, aw_worldui.c in the engine; aw_alchemy.c's before) */
int (*aw_inventory_use)(const aw_inventory_item_t *it);
int (*aw_inventory_command)(void);
int (*aw_worldui_use)(const aw_inventory_item_t *it);
void (*aw_worldui_alchemy_open)(void);
static int alch_uses,alch_worldui_uses,alch_opens,alch_commands;
static int alch_use(const aw_inventory_item_t *it){(void)it;alch_uses++;return 1;}
static int alch_worldui_use(const aw_inventory_item_t *it){(void)it;alch_worldui_uses++;return 2;}
static void alch_open(void){alch_opens++;}
static int alch_command(void){alch_commands++;return 0;}
/* the repair tool, its count and uses (the kind's condition), the list of things to repair, the list box */
static aw_inventory_item_t hammer;static int hammers;static float hammer_condition=1;
static int wares_given;static aw_dial_ware_t ware_rows[2];static int ware_max[2]={80,20},ware_now[2]={40,10};
/* LOCK-TRAP-PROMPT-WORDS-75: the lockpick kinds carried (their records and counts), in the order the inventory hands
 * them over (aw_inventory.c AW_InventoryCarried) */
#define CARRIED_PICKS 4
static aw_inventory_item_t carried_pick[CARRIED_PICKS];static int carried_count[CARRIED_PICKS],carried_kinds;
static int carried_find(const char *id){int i;for(i=0;i<carried_kinds;i++)if(!strcmp(id,carried_pick[i].id))return i;return -1;}
int AW_InventoryRead(const char *id,aw_inventory_item_t *out){
    int i=carried_find(id);
    if(i>=0){*out=carried_pick[i];return 1;}
    if(strcmp(id,hammer.id))return 0;*out=hammer;return 1;
}
int32_t AW_StateGet(const aw_state_t *s,int kind,const char *id){
    int i=carried_find(id);
    assert(s==&aw_state && kind==AW_ITEM);
    if(i>=0)return carried_count[i];
    return !strcmp(id,hammer.id)?hammers:0;
}
static int carried_reads;
int AW_InventoryCarried(void (*row)(void *ctx,int state_row,const aw_inventory_item_t *it,int file_row),void *ctx){
    int i,n=0;
    carried_reads++;
    if(hammers>0){row(ctx,100,&hammer,-1);n++;}             /* a tool that is no lockpick: left out */
    for(i=0;i<carried_kinds;i++)if(carried_count[i]>0){row(ctx,i,&carried_pick[i],-1);n++;}
    row(ctx,200,NULL,-1);                                    /* a kind without a record: left out */
    return n;
}
static void carry_pick(const char *id,const char *name,float quality,int count){
    aw_inventory_item_t *it=&carried_pick[carried_kinds];
    assert(carried_kinds<CARRIED_PICKS);
    memset(it,0,sizeof(*it));snprintf(it->id,sizeof(it->id),"%s",id);snprintf(it->name,sizeof(it->name),"%s",name);
    it->category=AW_INV_MISC;it->flags=AW_INV_TOOL|AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED;it->slots=1U<<AW_SLOT_RIGHT;
    it->tool_kind=AW_TOOL_PICK;it->tool_quality=quality;it->health=25;
    carried_count[carried_kinds++]=count;
}
/* the hands' goal field (up 1 for the weapon stance), magic ready, the key bindings (aw_hands.c, keys.c) */
static eval_t hand_goal_field;
eval_t *GetEdictFieldValue(edict_t *ed,char *field){
    return ed==&player_edict && !strcmp(field,"aw_hand_goal")?&hand_goal_field:NULL;
}
int aw_magic_readied;
char *keybindings[256];
char *Key_KeynumToString(int keynum){
    return keynum==K_MOUSE1?"MOUSE1":keynum==K_CTRL?"CTRL":keynum=='e'?"e":keynum=='f'?"f":"<KEY>";
}
/* PROMPT-KEYS-BOUND-75: aw_textdef.c's AW_TextKeyLabel (checked itself in tests/aga_worldui_test.c), the same rule over
 * this fixture's bindings: the first key bound to COMMAND, its first letter upper and the rest lower */
const char *AW_TextKeyLabel(const char *command,char *name,int size){
    int k,i;const char *s;
    for(k=0;k<256;k++){
        if(!keybindings[k] || strcmp(keybindings[k],command) || !(s=Key_KeynumToString(k)) || !*s)continue;
        for(i=0;s[i] && i<15 && i<size-1;i++)name[i]=(char)(i?tolower((unsigned char)s[i]):toupper((unsigned char)s[i]));
        name[i]=0;return name;
    }
    return NULL;
}
/* the hooks the refused use goes through (aw_inventory.c, aw_hinged_door.c in the engine) */
void (*aw_container_lock_refused)(unsigned reference);
void (*aw_door_lock_refused)(unsigned reference);
float AW_InventoryCondition(const char *id){assert(!strcmp(id,hammer.id));return hammer_condition;}
static char mend_id[40];static int mend_row,mends;static float mend_share;
int AW_InventorySetCondition(const char *id,float share){
    if(!strcmp(id,hammer.id)){hammer_condition=share;return 1;}
    assert(0);return 0;
}
/* the things below their full condition (the list's rule): a mended copy keeps its new condition, a full one leaves */
int AW_MwscriptRepairables(aw_dial_ware_t *out,int *maximum,int *durability,int max){
    int i,n=0;assert(max>=2);
    for(i=0;i<wares_given;i++)if(ware_now[i]<ware_max[i]){
        out[n]=ware_rows[i];maximum[n]=ware_max[i];durability[n]=ware_now[i];n++;
    }
    return n;
}
int AW_MwscriptMendCopy(const char *id,int row,float share){
    int i;
    snprintf(mend_id,sizeof(mend_id),"%s",id);mend_row=row;mend_share=share;mends++;
    for(i=0;i<wares_given;i++)if(!strcmp(ware_rows[i].id,id) && ware_rows[i].row==row)
        ware_now[i]=(int)(share*(float)ware_max[i]+.5f);
    return 1;
}
static aw_listbox_spec_t box;static int boxes;static char box_title[128],box_labels[4][64];
int AW_ListBoxActive(void){return 0;}
int AW_ListBoxOpen(const aw_listbox_spec_t *spec){
    int i;box=*spec;boxes++;snprintf(box_title,sizeof(box_title),"%s",spec->title);
    for(i=0;i<spec->count && i<4;i++)snprintf(box_labels[i],sizeof(box_labels[i]),"%s",spec->label(spec->ctx,i));
    return 1;
}
/* GEAR-DURABILITY-REPAIR-PLAY-73: the open box told its rows' count after a try (0: it closes) */
static int box_rows=-1,box_rows_calls;
void AW_ListBoxRows(int count){box_rows=count;box_rows_calls++;}
void Con_Printf(char *fmt,...){va_list ap;va_start(ap,fmt);vprintf(fmt,ap);va_end(ap);}
static sfx_t sample;static char sound_path[64];static int sounds;static vec3_t sound_origin;static float sound_attenuation;
sfx_t *S_PrecacheSound(char *name){snprintf(sound_path,sizeof(sound_path),"%s",name);return &sample;}
void S_StartSound(int entnum,int channel,sfx_t *s,vec3_t origin,float volume,float attenuation){
    assert(s==&sample && entnum==MAX_EDICTS+512 && channel==6 && volume==1);
    VectorCopy(origin,sound_origin);sound_attenuation=attenuation;sounds++;
}
static char line[96];static int lines;
void AW_MsgBoxShow(const char *text,const char *const *buttons,int count){
    assert(!buttons && !count);snprintf(line,sizeof(line),"%s",text);lines++;
}
/* the player: Agility 50, Luck 40, Security 30, rested */
static aw_actor_t player;
static float agility=50,luck=40,security=30;
aw_actor_t *AW_MwscriptPlayerRecord(void){return &player;}
float AW_ActorStat(const aw_actor_t *a,int stat){
    assert(a==&player);
    /* Agility 50, Luck 40, Security 30; for the repair Strength 50 and Armorer 30 */
    return stat==AWA_ATTRIBUTE+3?agility:stat==AWA_ATTRIBUTE+7?luck:stat==AWA_SKILL+18?security:stat==AWA_ATTRIBUTE+0?50:
           stat==AWA_SKILL+1?30:0;
}
int AW_StatsSheet(aw_stats_sheet_t *out){(void)out;assert(0);return 0;}
float AW_CombatPlayerFatigue(float *maximum){*maximum=100;return 100;}
/* the focus and its lock */
static int focus,door_level,door_original,door_story,chest_level,chest_original,chest_owned,load_level;
static const char *trap;
int AW_SceneFocusKind(void){return focus;}
int AW_HingedDoorAimed(unsigned *reference,float origin[3],char *name,int size,int *level,int *original,int *story){
    *reference=200;origin[0]=300;origin[1]=16;origin[2]=24;snprintf(name,(size_t)size,"Door");
    *level=door_level;*original=door_original;*story=door_story;return 1;
}
int AW_SceneAimedLoadDoor(unsigned *reference,float origin[3],char *name,int size){
    *reference=5000;origin[0]=origin[1]=origin[2]=-64;snprintf(name,(size_t)size,"Balmora");return 1;
}
int AW_DoorLockLevel(unsigned reference,int *original){assert(reference==5000);*original=30;return load_level;}
int AW_InventoryAimedContainer(unsigned *reference,float origin[3],char *name,int size,int *level,int *original,int *owned){
    *reference=7000;origin[0]=10;origin[1]=20;origin[2]=30;snprintf(name,(size_t)size,"Chest");
    *level=chest_level;*original=chest_original;*owned=chest_owned;return 1;
}
/* OPEN-SPELL-TARGET-BOLT-LOCKS-70: the three kinds along the line of the view (the stand-ins above), at these distances
 * from the eye (-1: none of that kind in the line); the reach the bolt asked */
static float line_door=-1,line_load=-1,line_chest=-1,line_reach;
int AW_HingedDoorInLine(float reach,float *distance,unsigned *reference,float origin[3],char *name,int size,int *level,
                        int *original,int *story){
    line_reach=reach;if(line_door<0)return 0;
    *distance=line_door;return AW_HingedDoorAimed(reference,origin,name,size,level,original,story);
}
int AW_SceneLoadDoorInLine(float reach,float *distance,unsigned *reference,float origin[3],char *name,int size){
    assert(reach==line_reach);if(line_load<0)return 0;
    *distance=line_load;return AW_SceneAimedLoadDoor(reference,origin,name,size);
}
int AW_InventoryContainerInLine(float reach,float *distance,unsigned *reference,float origin[3],char *name,int size,
                                int *level,int *original,int *owned){
    assert(reach==line_reach);if(line_chest<0)return 0;
    *distance=line_chest;return AW_InventoryAimedContainer(reference,origin,name,size,level,original,owned);
}
int (*aw_cast_bolt_lock)(int slot,const aw_spell_effect_t *e,int n,float reach,float *distance);
int (*aw_cast_bolt_lock_land)(int slot,const aw_spell_effect_t *e,int n);
const char *AW_TrapSpell(unsigned reference){(void)reference;return trap;}
static int disarms;static unsigned disarm_ref;
void AW_TrapDisarm(unsigned reference){disarms++;disarm_ref=reference;trap=NULL;}
int AW_InventoryContainerOwner(unsigned reference,char *owner,int *faction){
    assert(reference==7000 && chest_owned);strcpy(owner,"arrille");*faction=0;return 1;
}
int AW_DoorOwner(unsigned reference,char *owner,int size,int *faction){
    if(reference!=5000)return 0;
    snprintf(owner,(size_t)size,"thieves guild");*faction=1;return 1;
}
/* KEY-ONLY-LOCK-PICKABLE-75: the doors' and the containers' answer (aw_hinged_door.c, aw_inventory.c), set by the test */
static int door_key_only,chest_key_only;
int AW_DoorKeyOnly(unsigned reference){(void)reference;return door_key_only;}
int AW_ContainerKeyOnly(unsigned reference){assert(reference==7000);return chest_key_only;}
static int crimes;static char crime_owner[40];static int crime_faction;
int AW_CrimeTrespass(const char *owner,int faction,int bed){
    assert(!bed);crimes++;snprintf(crime_owner,sizeof(crime_owner),"%s",owner);crime_faction=faction;return 0;
}
/* the right hand */
static aw_inventory_item_t held;static int holding;static float condition=1;
int AW_InventoryEquippedItem(int slot,aw_inventory_item_t *out){
    if(slot!=AW_SLOT_RIGHT || !holding)return 0;
    *out=held;return 1;
}
/* ARENA-LOADOUT-WEAPON-LOST-78 (aw_inventory.c): a practice loadout's weapon before what he holds himself */
static int loadout_on;
int AW_InventoryHeldItem(int slot,aw_inventory_item_t *out);
int AW_InventoryHeldItem(int slot,aw_inventory_item_t *out){
    if(!loadout_on)return AW_InventoryEquippedItem(slot,out);
    if(slot!=AW_SLOT_RIGHT)return 0;
    memset(out,0,sizeof(*out));strcpy(out->id,"steel longsword");out->category=AW_INV_WEAPON;out->weapon=2;out->health=900;
    return 1;
}
float AW_InventorySlotCondition(const aw_state_t *s,int slot){assert(s==&aw_state && slot==AW_SLOT_RIGHT);return condition;}
int AW_InventorySlotSetCondition(aw_state_t *s,int slot,float value){
    assert(s==&aw_state && slot==AW_SLOT_RIGHT && value>=0 && value<=1);condition=value;return 1;
}
/* LOCK-TRAP-PROMPT-WORDS-75: the inventory's Equip into the right hand (aw_inventory.c), and whether ID is worn */
static int equips;
int AW_InventoryEquip(aw_state_t *s,const aw_inventory_item_t *it){
    assert(s==&aw_state && (it->slots&(1U<<AW_SLOT_RIGHT)));held=*it;holding=1;condition=1;equips++;return 1;
}
int AW_InventoryEquipped(const aw_state_t *s,const char *id){assert(s==&aw_state);return holding && !strcmp(id,held.id);}
static int stores,changes,removed,unequipped,taken;
void AW_CombatEquipmentStore(void){stores++;}
void AW_CombatEquipmentChanged(void){changes++;}
int AW_ItemInstFind(const aw_state_t *s,uint32_t serial){(void)s;return serial==77?3:-1;}
void AW_ItemInstRemove(aw_state_t *s,int i){assert(s==&aw_state && i==3);removed++;}
int AW_InventoryUnequip(aw_state_t *s,const char *id){assert(s==&aw_state && !strcmp(id,held.id));holding=0;unequipped++;return 1;}
static char taken_id[64];
int AW_ItemAdd(aw_state_t *s,const char *id,int32_t count){
    assert(s==&aw_state && count==-1);snprintf(taken_id,sizeof(taken_id),"%s",id);taken++;
    if(!strcmp(id,hammer.id))hammers--;
    return 1;
}
static int trained,trained_skill,trained_use;
int AW_LevelupUse(int skill,int use,float scale){assert(scale==1);trained++;trained_skill=skill;trained_use=use;return 0;}
float AW_CastMagnitude(int lo,int hi,float r){assert(lo==hi);(void)r;return (float)lo;}
/* the world change list's lock */
static int lock_calls;static unsigned lock_ref;static int lock_lock,lock_level;
static int kept_lock(unsigned reference,int lock,int level){lock_calls++;lock_ref=reference;lock_lock=lock;lock_level=level;return 1;}

static void hold_pick(float quality,int uses,float share){
    memset(&held,0,sizeof(held));strcpy(held.id,"pick_apprentice_01");strcpy(held.name,"Apprentice's Lockpick");
    held.category=AW_INV_MISC;held.flags=AW_INV_TOOL|AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED;held.slots=1U<<AW_SLOT_RIGHT;
    held.tool_kind=AW_TOOL_PICK;held.tool_quality=quality;held.health=(float)uses;holding=1;condition=share;
    aw_state.inventory.equipped_serial[AW_SLOT_RIGHT]=0;
}
static void hold_probe(float quality,int uses,float share){
    hold_pick(quality,uses,share);strcpy(held.id,"probe_apprentice_01");strcpy(held.name,"Apprentice's Probe");
    held.tool_kind=AW_TOOL_PROBE;
}
/* STATS-GYM-73: the try as the gym's log is told it (aw_security_try) */
static aw_security_try_t seen;static int seen_tries;
static void seen_try(const aw_security_try_t *x){seen=*x;seen_tries++;}
/* a seed whose first roll is above ABOVE */
static unsigned seed_above(int above){unsigned s;for(s=1;;s++){srand(s);if(AW_Roll(100)>above)return s;}}
static unsigned seed_at_most(int most){unsigned s;for(s=1;;s++){srand(s);if(AW_Roll(100)<=most)return s;}}

int main(void){
    int n;
    /* the alchemy's hooks are set first (AW_AlchemyInit before AW_HingedDoorInit): the security part keeps them */
    aw_inventory_use=alch_use;aw_worldui_use=alch_worldui_use;aw_worldui_alchemy_open=alch_open;
    aw_inventory_command=alch_command;
    AW_SecurityInit();
    assert(aw_combat_player_tool && aw_cast_touch_lock && aw_container_locked);
    assert(aw_inventory_use!=alch_use && aw_worldui_use!=alch_worldui_use && aw_worldui_alchemy_open!=alch_open &&
           aw_inventory_command!=alch_command);
    aw_object_lock=kept_lock;
    /* no pick in the hand: the fight's strike */
    holding=0;focus=AW_FOCUS_HINGED;door_level=50;
    assert(!aw_combat_player_tool() && !lines && !sounds && !lock_calls);
    /* a pick and nothing with the focus (a person, the air): taken, no blow, nothing spent */
    hold_pick(1,25,1);focus=AW_FOCUS_ACTOR;
    assert(aw_combat_player_tool() && !lines && !sounds && condition==1);
    focus=AW_FOCUS_NONE;assert(aw_combat_player_tool() && condition==1);
    /* an unlocked door: not tried (pickLock 34-39) */
    focus=AW_FOCUS_HINGED;door_level=0;door_original=50;
    assert(aw_combat_player_tool() && !lines && condition==1 && !crimes);
    /* the census hall door: the opening's story holds it, nothing spent */
    door_level=100;door_story=1;assert(aw_combat_player_tool() && !lines && condition==1);door_story=0;
    /* a lock of level 5: chance (10 + 4 + 30) x 1 x 1.25 - 5 = 50; a roll at most 50 picks it */
    door_level=5;door_original=5;srand(seed_at_most(50));
    assert(aw_combat_player_tool());
    assert(lock_calls==1 && lock_ref==200 && lock_lock==0);                      /* unlocked for good */
    assert(!strcmp(sound_path,"security/open.wav") && sound_origin[0]==300 && sound_attenuation==1 && sounds==1);
    assert(!strcmp(line,"Lock pick success!") && trained==1 && trained_skill==18 && trained_use==1);
    assert(AW_SecurityUsesLeft(condition,25)==24 && !taken);                     /* one use of 25 spent */
    assert(!crimes);                                                             /* the hinged door 200 has no owner */
    /* a roll above the chance fails: the fail sound and line, nothing unlocked, a use spent */
    srand(seed_above(50));
    assert(aw_combat_player_tool() && lock_calls==1 && !strcmp(sound_path,"security/open_fail.wav"));
    assert(!strcmp(line,"Lock pick failed.") && trained==1 && AW_SecurityUsesLeft(condition,25)==23);
    /* too complex (55 - 60 = -5): its line, the fail sound, a use spent, no roll */
    door_level=60;n=sounds;
    assert(aw_combat_player_tool() && !strcmp(line,"Lock too complex.") && sounds==n+1 && lock_calls==1);
    assert(AW_SecurityUsesLeft(condition,25)==22);
    /* an owned, locked load door: trespassing against its faction before the roll */
    focus=AW_FOCUS_DOOR;load_level=30;hold_pick(5,25,1);
    assert(aw_combat_player_tool() && crimes==1 && !strcmp(crime_owner,"thieves guild") && crime_faction==1);
    assert(lock_calls==2 && lock_ref==5000 && sound_origin[0]==-64);         /* 44 x 5 x 1.25 - 30: always */
    /* an owned, unlocked but trapped container is not picked (no lock to pick): no crime, no use */
    focus=AW_FOCUS_THING;chest_level=0;chest_original=0;chest_owned=1;trap="trap_poison00";hold_pick(1,25,1);
    assert(aw_combat_player_tool() && crimes==1 && condition==1);
    /* the owned, locked container: trespassing against its owner, and the last use takes the pick (its own copy) */
    chest_level=10;chest_original=10;hold_pick(5,25,AW_SecurityUsesShare(1,25));
    aw_state.inventory.equipped_serial[AW_SLOT_RIGHT]=77;stores=changes=0;
    assert(aw_combat_player_tool() && crimes==2 && !strcmp(crime_owner,"arrille") && crime_faction==0);
    assert(lock_ref==7000 && removed==1 && unequipped==1 && taken==1 && stores==1 && changes==1 && !holding);
    /* the hand is empty now: the next strike is the fight's again */
    assert(!aw_combat_player_tool());
    trap=NULL;chest_owned=0;
    /* a Touch spell: Open 50 on a locked container of level 50 unlocks it; on level 60 it fails */
    {aw_spell_effect_t e[2];memset(e,0,sizeof(e));
     e[0].effect=13;e[0].range=AW_RANGE_TOUCH;e[0].magnitude_min=e[0].magnitude_max=50;
     focus=AW_FOCUS_THING;chest_level=50;lock_calls=0;
     assert(aw_cast_touch_lock(e,1) && lock_calls==1 && lock_ref==7000 && lock_lock==0);
     assert(!strcmp(line,"Your spell has unlocked its target.") && !strcmp(sound_path,"security/open.wav"));
     chest_level=60;n=lines;
     assert(aw_cast_touch_lock(e,1) && lock_calls==1 && lines==n && !strcmp(sound_path,"security/open_fail.wav"));
     /* an unlocked one: nothing at all (no sound, no line) */
     chest_level=0;n=sounds;assert(aw_cast_touch_lock(e,1) && sounds==n && lock_calls==1);
     /* Lock 40 on it locks it to 40; on a lock of 50 it does nothing */
     e[0].effect=12;e[0].magnitude_min=e[0].magnitude_max=40;
     assert(aw_cast_touch_lock(e,1) && lock_calls==2 && lock_lock==1 && lock_level==40);
     assert(!strcmp(line,"Your spell has locked its target."));
     chest_level=50;assert(aw_cast_touch_lock(e,1) && lock_calls==2);
     /* a spell without Open or Lock, or one on Self: not the lock's (the actor's Touch path stays) */
     e[0].effect=14;assert(!aw_cast_touch_lock(e,1));
     e[0].effect=13;e[0].range=AW_RANGE_SELF;assert(!aw_cast_touch_lock(e,1));
     e[0].range=AW_RANGE_TOUCH;focus=AW_FOCUS_ACTOR;assert(!aw_cast_touch_lock(e,1));
     /* the story door takes no spell either */
     focus=AW_FOCUS_HINGED;door_story=1;door_level=100;assert(!aw_cast_touch_lock(e,1));door_story=0;}
    /* OPEN-SPELL-TARGET-BOLT-LOCKS-70: a Target spell's bolt on the first lock along its line, when it gets there
     * (OpenMW 0.53 spelleffects.cpp 1269-1322 on the door or container the bolt hits); the focus plays no part, the
     * bolt flies past the use's reach */
    {aw_spell_effect_t e[2];float d=-5;memset(e,0,sizeof(e));
     assert(aw_cast_bolt_lock && aw_cast_bolt_lock_land);
     e[0].effect=13;e[0].range=AW_RANGE_TARGET;e[0].magnitude_min=e[0].magnitude_max=50;
     e[1].effect=23;e[1].range=AW_RANGE_TARGET;e[1].magnitude_min=e[1].magnitude_max=10;   /* Damage Health: an actor's */
     focus=AW_FOCUS_NONE;line_door=line_load=line_chest=-1;trap=NULL;chest_owned=0;
     assert(!aw_cast_bolt_lock(0,e,2,1500,&d) && line_reach==1500);          /* no lock in the line */
     /* a chest 300 along and the owned load door (level 30) 120 along: the nearer is the bolt's */
     line_chest=300;line_load=120;load_level=30;chest_level=50;lock_calls=0;n=crimes;
     assert(aw_cast_bolt_lock(1,e,2,1500,&d) && d==120);
     assert(!lock_calls && crimes==n);                                       /* nothing until it gets there */
     assert(aw_cast_bolt_lock_land(1,e,2) && lock_calls==1 && lock_ref==5000 && lock_lock==0);
     assert(!strcmp(line,"Your spell has unlocked its target.") && sound_origin[0]==-64);
     assert(crimes==n+1 && !strcmp(crime_owner,"thieves guild"));            /* an owned lock: trespassing */
     assert(!aw_cast_bolt_lock_land(1,e,2) && lock_calls==1);                /* once */
     /* the hinged door 80 along is nearer still: Open 50 on its lock of 60 fails (the fail sound, no line) */
     line_door=80;door_level=60;door_original=60;door_story=0;n=lines;
     assert(aw_cast_bolt_lock(2,e,2,1500,&d) && d==80);
     assert(aw_cast_bolt_lock_land(2,e,2) && lock_calls==1 && lines==n);
     assert(!strcmp(sound_path,"security/open_fail.wav") && sound_origin[0]==300);
     /* Lock 40 by bolt on the unlocked chest alone: locked to 40 */
     line_door=line_load=-1;chest_level=0;e[0].effect=12;e[0].magnitude_min=e[0].magnitude_max=40;
     assert(aw_cast_bolt_lock(3,e,2,1500,&d) && d==300 && aw_cast_bolt_lock_land(3,e,2));
     assert(lock_calls==2 && lock_ref==7000 && lock_lock==1 && lock_level==40);
     assert(!strcmp(line,"Your spell has locked its target."));
     /* not the lock's: a bolt without Open or Lock, an Open on Touch (the Touch path's), a slot out of range, a slot
      * that aimed at no lock, the story door */
     e[0].effect=14;assert(!aw_cast_bolt_lock(0,e,2,1500,&d));
     e[0].effect=13;e[0].range=AW_RANGE_TOUCH;assert(!aw_cast_bolt_lock(0,e,2,1500,&d));
     e[0].range=AW_RANGE_TARGET;assert(!aw_cast_bolt_lock(4,e,2,1500,&d) && !aw_cast_bolt_lock(-1,e,2,1500,&d));
     assert(!aw_cast_bolt_lock_land(4,e,2) && !aw_cast_bolt_lock_land(0,e,2));
     line_door=80;door_story=1;door_level=100;assert(!aw_cast_bolt_lock(0,e,2,1500,&d));door_story=0;
     line_door=line_load=line_chest=-1;}
    /* a locked container's use: the game's LockedChest at the container */
    {float at[3]={1,2,3};n=sounds;aw_container_locked(at);
     assert(sounds==n+1 && !strcmp(sound_path,"security/locked_chest.wav") && sound_origin[2]==3);}
    /* TRAPS-WHEN-OPENED-63, a probe in the right hand: an untrapped container is not probed (nothing spent) */
    focus=AW_FOCUS_THING;chest_level=0;chest_original=0;chest_owned=0;trap=NULL;hold_probe(5,25,1);n=lines;
    assert(aw_combat_player_tool() && condition==1 && lines==n && !disarms);
    /* a trapped one: (10 + 4 + 30 + 0 x cost) x 5 x 1.25 = 275: disarmed for good, its sound and line, Security's
     * disarm use, a use spent */
    trap="trap_poison00";trained=0;
    assert(aw_combat_player_tool() && disarms==1 && disarm_ref==7000 && !trap);
    assert(!strcmp(sound_path,"security/disarm.wav") && sound_origin[0]==10 && !strcmp(line,"Trap disarmed!"));
    assert(trained==1 && trained_skill==18 && trained_use==0 && AW_SecurityUsesLeft(condition,25)==24);
    /* a poor probe (44 x 0.01 x 1.25 = 0.55): a roll above it fails, the trap stays, a use spent */
    trap="trap_poison00";hold_probe(.01f,25,1);srand(seed_above(1));
    assert(aw_combat_player_tool() && disarms==1 && trap && !strcmp(sound_path,"security/disarm_fail.wav"));
    assert(!strcmp(line,"Disarm trap failed.") && trained==1 && AW_SecurityUsesLeft(condition,25)==24);
    /* an owned trapped container: probing it is trespassing, locked or not */
    chest_owned=1;n=crimes;hold_probe(5,25,1);
    assert(aw_combat_player_tool() && crimes==n+1 && !strcmp(crime_owner,"arrille") && disarms==2);
    chest_owned=0;
    /* the probe never picks: a locked, untrapped door is left as it is */
    focus=AW_FOCUS_HINGED;door_level=20;trap=NULL;lock_calls=0;hold_probe(5,25,1);
    assert(aw_combat_player_tool() && !lock_calls && condition==1);
    /* a trap's sounds (aw_hinged_door.c through aw_trap_sound): sprung at the object of the focus, disarmed by its key
     * at the player when the object is not the focus's */
    assert(aw_trap_sound);
    sv.active=true;player_edict.v.origin[0]=77;sv_player=&player_edict;focus=AW_FOCUS_THING;n=sounds;
    aw_trap_sound(7000,1);assert(sounds==n+1 && !strcmp(sound_path,"security/disarm_fail.wav") && sound_origin[0]==10);
    aw_trap_sound(4242,0);assert(sounds==n+2 && !strcmp(sound_path,"security/disarm.wav") && sound_origin[0]==77);
    sv.active=false;sv_player=NULL;
    /* REPAIR-WITH-TOOLS-70: any other item's use is the alchemy's, as before */
    {aw_inventory_item_t potion;memset(&potion,0,sizeof(potion));strcpy(potion.id,"p_test");
     potion.flags=AW_INV_ALCHEMY;potion.alchemy_kind=AW_ALCHEMY_POTION;
     assert(aw_inventory_use(&potion)==1 && alch_uses==1 && aw_worldui_use(&potion)==2 && alch_worldui_uses==1);
     aw_worldui_alchemy_open();assert(alch_opens==1);
     argv1="drink";assert(!aw_inventory_command() && alch_commands==1);argv1=NULL;}
    /* a repair hammer: 10 uses, quality 1.5; two things to repair, a cuirass (40/80) and a worn dagger of its own (10/20) */
    memset(&hammer,0,sizeof(hammer));strcpy(hammer.id,"hammer_repair");strcpy(hammer.name,"Apprentice's Armorer's Hammer");
    hammer.category=AW_INV_MISC;hammer.flags=AW_INV_TOOL;hammer.tool_kind=AW_TOOL_REPAIR;hammer.tool_quality=1.5f;
    hammer.health=10;hammers=2;hammer_condition=1;
    memset(ware_rows,0,sizeof(ware_rows));strcpy(ware_rows[0].id,"iron_cuirass");strcpy(ware_rows[0].name,"Iron Cuirass");
    ware_rows[0].row=-1;strcpy(ware_rows[1].id,"steel dagger");strcpy(ware_rows[1].name,"Steel Dagger");ware_rows[1].row=16;
    wares_given=2;
    /* the inventory window's Use: the window closes first (2), then the list opens with Item Repair Up (mwgui/repair.cpp
     * setPtr: the sound as the window gets its tool, on the console's use too) */
    n=local_sounds;
    assert(aw_worldui_use(&hammer)==2 && alch_worldui_uses==1 && local_sounds==n);
    aw_worldui_alchemy_open();
    assert(local_sounds==n+1 && !strcmp(local_sound,"security/repair_up.wav"));
    assert(alch_opens==1 && boxes==1 && box.count==2 && !strcmp(box_labels[0],"Iron Cuirass\t40/80"));
    assert(!strcmp(box_labels[1],"Steel Dagger (worn)\t10/20"));
    assert(!strcmp(box_title,"Repair: Apprentice's Armorer's Hammer  Uses 10  Quality 1.50"));
    /* REPAIR-ALL-WORD-75: what dbg inventory repair reads of the open list: its rows and tool, each row's piece (the
     * worn dagger its slot), no try yet */
    {int roll,slot=0,now=0,max=0;float chance;char tool[64],id[40],name[64];
     assert(!AW_SecurityRepairLast(&roll,&chance));
     assert(AW_SecurityRepairListRows(tool,sizeof(tool))==2 && !strcmp(tool,"hammer_repair"));
     assert(AW_SecurityRepairListRow(1,id,sizeof(id),name,sizeof(name),&slot,&now,&max));
     assert(!strcmp(id,"steel dagger") && !strcmp(name,"Steel Dagger") && slot==16 && now==10 && max==20);
     assert(AW_SecurityRepairListRow(0,id,sizeof(id),name,sizeof(name),&slot,&now,&max) && slot==-1 && now==40 && max==80);
     assert(!AW_SecurityRepairListRow(2,id,sizeof(id),name,sizeof(name),&slot,&now,&max));}
    /* GEAR-DURABILITY-REPAIR-PLAY-73: the window stays between tries, and its line says what decides one: Armorer 30,
     * Strength 50, Luck 40, fatigue full; the chance (0.1 x 50 + 0.1 x 40 + 30) x 1.25 = 48.75: the rolls 0..48, 49 %;
     * the most one success restores 3 x 1.5 x 48 = 216 */
    assert(box.stays==1 && box.detail);
    assert(!strcmp(box.detail(box.ctx,0),"Armorer 30 Str 50 Luck 40 Fatigue 100%\tchance 49%, up to 216"));
    assert(strlen(box.detail(box.ctx,0))<=64);
    /* a roll at most the chance repairs: 3 x 1.5 x the roll points, at most 80 */
    {unsigned seed=seed_at_most(48);int r,points;char want[64];srand(seed);r=AW_Roll(100);srand(seed);
     points=40+(int)(3*1.5f*(float)r);if(points<41)points=41;if(points>80)points=80;
     trained=0;cbufs=0;n=box_rows_calls;box.chosen(box.ctx,0);
     assert(mends==1 && !strcmp(mend_id,"iron_cuirass") && mend_row==-1 && fabsf(mend_share-(float)points/80)<1e-4f);
     assert(!strcmp(line,"Your repair succeeded!") && !strcmp(local_sound,"security/repair.wav"));
     assert(trained==1 && trained_skill==1 && trained_use==0 && fabsf(hammer_condition-.9f)<1e-4f);   /* one use spent */
     /* no closing and opening again: the same box, its rows, the uses and the line written again */
     assert(cbufs==0 && boxes==1 && box_rows_calls==n+1);
     assert(!strcmp(box_title,"Repair: Apprentice's Armorer's Hammer  Uses 10  Quality 1.50"));   /* the copy at open */
     assert(!strcmp(box.title,"Repair: Apprentice's Armorer's Hammer  Uses 9  Quality 1.50"));    /* drawn now */
     if(points<80){
         assert(box_rows==2);snprintf(want,sizeof(want),"Iron Cuirass\t%d/80",points);
         assert(!strcmp(box.label(box.ctx,0),want) && !strcmp(box.label(box.ctx,1),"Steel Dagger (worn)\t10/20"));
     }else assert(box_rows==1 && !strcmp(box.label(box.ctx,0),"Steel Dagger (worn)\t10/20"));
     /* REPAIR-ALL-WORD-75: the try's roll and chance, the counts, the points by the rule, the rows as written again */
     {int roll=-1,slot,now,max,amount=(int)(4.5f*(float)r);float chance=0;unsigned long tries=0,won=0;char id[40],name[64];
      assert(AW_SecurityRepairLast(&roll,&chance) && roll==r && fabsf(chance-48.75f)<1e-3f);
      AW_SecurityRepairCounts(&tries,&won);assert(tries==1 && won==1);
      assert(AW_SecurityRepairPoints(1.5f,r)==(amount>1?amount:1) && AW_SecurityRepairPoints(1.3f,10)==39);
      assert(AW_SecurityRepairListRows(NULL,0)==box_rows);
      assert(AW_SecurityRepairListRow(box_rows-1,id,sizeof(id),name,sizeof(name),&slot,&now,&max) && slot==16 && now==10);
      if(box_rows==2)assert(AW_SecurityRepairListRow(0,id,sizeof(id),name,sizeof(name),&slot,&now,&max) && now==points);}}
    /* the next click on the same box: the worn dagger's row; a roll above the chance fails, a use spent */
    {int dagger=box_rows==2?1:0;
     srand(seed_above(49));box.chosen(box.ctx,dagger);
     assert(mends==1 && !strcmp(line,"Your repair failed!") && !strcmp(local_sound,"security/repair_fail.wav"));
     assert(fabsf(hammer_condition-.8f)<1e-4f && trained==1 && boxes==1);
     assert(!strcmp(box.title,"Repair: Apprentice's Armorer's Hammer  Uses 8  Quality 1.50"));
     {int roll=-1;float chance=0;unsigned long tries=0,won=0;   /* REPAIR-ALL-WORD-75: a failure counted, not won */
      assert(AW_SecurityRepairLast(&roll,&chance) && roll>=49 && (float)roll>chance);
      AW_SecurityRepairCounts(&tries,&won);assert(tries==2 && won==1);}}
    /* the console names the open window: its title and line, for a session's log */
    argv1="repair";assert(aw_inventory_command());argv1=NULL;
    /* the last use: that hammer goes, the line names it, the next hammer goes on (full) and the window stays */
    /* (failing rolls from here: row 0 stays a piece to repair, never the row that says there is nothing) */
    hammer_condition=AW_SecurityUsesShare(1,10);cbufs=0;n=taken;srand(seed_above(49));box.chosen(box.ctx,0);
    assert(taken==n+1 && !strcmp(taken_id,"hammer_repair") && hammers==1 && hammer_condition==1);
    assert(!strcmp(line,"The Apprentice's Armorer's Hammer has been used up.") && !strcmp(local_sound,"security/repair_up.wav"));
    assert(cbufs==0 && box_rows>0 && boxes==1);
    /* the last hammer's last use: the window closes after it */
    hammer_condition=AW_SecurityUsesShare(1,10);cbufs=0;srand(seed_above(49));box.chosen(box.ctx,0);
    assert(hammers==0 && cbufs==0 && box_rows==0);
    box.closed(box.ctx);
    assert(AW_SecurityRepairListRows(NULL,0)==-1);   /* REPAIR-ALL-WORD-75: no list open */
    /* the console's use opens it with the same sound */
    hammers=1;hammer_condition=1;n=local_sounds;
    assert(aw_inventory_use(&hammer) && boxes==2 && local_sounds==n+1 && !strcmp(local_sound,"security/repair_up.wav"));
    box.closed(box.ctx);hammers=0;
    /* no hammer carried: nothing opens; nothing to repair: one row says so, and choosing it spends nothing */
    n=boxes;assert(!aw_inventory_use(&hammer) && boxes==n);
    hammers=1;hammer_condition=1;wares_given=0;
    assert(aw_inventory_use(&hammer) && boxes==n+1 && box.count==1 && !strcmp(box_labels[0],"Nothing to repair."));
    {int slot,now,max;char id[40],name[64];   /* REPAIR-ALL-WORD-75: the row that says so is no piece */
     assert(AW_SecurityRepairListRows(NULL,0)==1 && !AW_SecurityRepairListRow(0,id,sizeof(id),name,sizeof(name),&slot,&now,&max));}
    box.chosen(box.ctx,0);assert(hammer_condition==1);
    box.closed(box.ctx);
    /* dbg condition (aw_inventory condition SLOT/ID PERCENT): the worn piece of a slot or the carried copies of an item
     * set to that share of its full condition, the sheet read again; nothing else spent or moved */
    {int was=changes,t=taken,u=unequipped;
     hold_pick(1,25,1);argv1="condition";argv2="weapon";argv3="40";
     assert(aw_inventory_command() && fabsf(condition-.4f)<1e-6f && changes==was+1 && holding);
     argv2="hammer_repair";argv3="50";assert(aw_inventory_command() && fabsf(hammer_condition-.5f)<1e-6f && changes==was+2);
     argv3="0";assert(aw_inventory_command() && hammer_condition==0 && changes==was+3);
     /* refused, nothing changed: an empty slot, a thing not carried, a share outside 0..100, a word, a missing value */
     argv2="cuirass";argv3="10";assert(aw_inventory_command() && changes==was+3);
     argv2="nothing_here";assert(aw_inventory_command() && changes==was+3);
     argv2="weapon";argv3="101";assert(aw_inventory_command() && fabsf(condition-.4f)<1e-6f);
     argv3="-1";assert(aw_inventory_command() && fabsf(condition-.4f)<1e-6f);
     argv3="half";assert(aw_inventory_command() && fabsf(condition-.4f)<1e-6f);
     /* a whole percent only (the engine parses digits, no strtod: the library's reaches 68040-unimplemented FPU code) */
     argv3="12.5";assert(aw_inventory_command() && fabsf(condition-.4f)<1e-6f);
     argv3="1000";assert(aw_inventory_command() && fabsf(condition-.4f)<1e-6f);
     argv3="";assert(aw_inventory_command() && fabsf(condition-.4f)<1e-6f);
     argv3="100";assert(aw_inventory_command() && fabsf(condition-1)<1e-6f);
     argv3="40";assert(aw_inventory_command() && fabsf(condition-.4f)<1e-6f);
     /* the reads change nothing: one piece (no value), every worn piece (no slot) */
     argv3=NULL;assert(aw_inventory_command() && changes==was+5 && fabsf(condition-.4f)<1e-6f);
     argv2=NULL;assert(aw_inventory_command() && changes==was+5 && fabsf(condition-.4f)<1e-6f);
     assert(taken==t && unequipped==u && holding && hammers==1);
     argv1=argv2=argv3=NULL;holding=0;hammer_condition=1;}
    /* GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74: a pick try near a chance of 0 through the strike key's own path, with
     * a fresh copy (25 of 25 uses) and a used one (24), alone and after a probe's turn on the box's trap (the gym's pick
     * and both workouts): the class is the original's single precision chance's (security.cpp 51-58), whatever the copy
     * or the turn before it. Rested (100 of 100), the apprentice's pick (1.0) or the master's (1.3); Agility 30, Luck 40,
     * Security 6 at a level 20 lock is the v0.0.74-dev6 gym's try: exactly 0, too complex. tests/test_security.py builds
     * this file once more as an emulator's JIT FPU runs the 68040 code (AW_TEST_X87), where these chances came out
     * 0.000000358, 0.000000186, 0.000000231 and -0.00000097 before the rules rounded each step. */
    {static const struct {float agility,luck,security,quality;int level,roll0,result;float chance;} edge[]={
         {82,28,16,1.0f,44,0,AW_SEC_IMPOSSIBLE,-3.814697265625e-06f},   /* a step of the lock's float below 0 */
         {30,40,6,1.0f,20,0,AW_SEC_IMPOSSIBLE,0},                       /* exactly 0 */
         {20,84,6,1.0f,23,1,AW_SEC_SUCCESS,1.9073486328125e-06f},       /* a step above: roll 0 is at or below it */
         {20,84,6,1.0f,23,0,AW_SEC_FAIL,1.9073486328125e-06f},
         {84,22,5,1.3f,39,0,AW_SEC_FAIL,3.814697265625e-06f}};          /* the master's pick, two steps above */
     int i,fresh,both;
     aw_security_try=seen_try;focus=AW_FOCUS_THING;chest_owned=0;trap=NULL;
     for(i=0;i<(int)(sizeof(edge)/sizeof(edge[0]));i++)for(fresh=0;fresh<2;fresh++)for(both=0;both<2;both++){
         agility=edge[i].agility;luck=edge[i].luck;security=edge[i].security;
         chest_level=chest_original=edge[i].level;
         if(both){                                                     /* the probe's turn: one try on the trap */
             trap="trap_shock00";hold_probe(.25f,5,1);n=seen_tries;
             assert(aw_combat_player_tool() && seen_tries==n+1 && seen.probe);
             trap=NULL;
         }
         hold_pick(edge[i].quality,25,fresh?1:AW_SecurityUsesShare(24,25));
         srand(edge[i].roll0?seed_at_most(0):seed_above(0));
         n=seen_tries;
         assert(aw_combat_player_tool() && seen_tries==n+1 && !seen.probe && seen.uses_before==(fresh?25:24));
         if(seen.chance!=edge[i].chance || seen.result!=edge[i].result){
             printf("pick, %s copy%s, Agility %g Luck %g Security %g quality %.9g lock %d, roll %d: chance %.9g, result %d; "
                    "the original's %.9g, %d\n",fresh?"a fresh":"a used",both?" after a probe's turn":"",edge[i].agility,
                    edge[i].luck,edge[i].security,edge[i].quality,edge[i].level,seen.roll,seen.chance,seen.result,
                    edge[i].chance,edge[i].result);
             return 1;
         }
     }
     aw_security_try=NULL;agility=50;luck=40;security=30;chest_level=chest_original=0;}
    /* LOCK-TRAP-PROMPT-WORDS-75 (the maintainer's wording, 18 December 2026): the action line of a locked or trapped
     * lock, the key first and one word, with what the player carries and has readied now; one state each. A tool is
     * READIED when it is in the right hand with the hands up (aw_hand_goal 1) and magic is not: what the attack key
     * works with (aw_combat.c player_strike). The use and attack keys are named as bound, as the controls menu writes
     * them (no fixed key letter in a player's text, tests/test_tutorial_texts.py). Fails on the code
     * before: there was no such line (a locked one read "Locked" whatever was carried or readied). */
    {char l[48];
     sv.active=true;sv_player=&player_edict;aw_magic_readied=0;hand_goal_field._float=1;
     memset(keybindings,0,sizeof(keybindings));keybindings['f']="impulse 202";keybindings[K_MOUSE1]="+attack";
     keybindings['e']="+aw_use";
     holding=0;
     /* a door or container that is neither: the use's own word after the use key */
     assert(AW_SecurityLockPrompt(0,0,0,"Close",l,sizeof(l))==AW_LOCK_ACT_OPEN && !strcmp(l,"E: Close"));
     /* nothing readied: locked, its key carried, trapped, both */
     assert(AW_SecurityLockPrompt(1,0,0,"Open",l,sizeof(l))==AW_LOCK_ACT_OPEN && !strcmp(l,"E: Open"));
     assert(AW_SecurityLockPrompt(1,0,1,"Open",l,sizeof(l))==AW_LOCK_ACT_UNLOCK && !strcmp(l,"E: Unlock"));
     assert(AW_SecurityLockPrompt(0,1,0,"Open",l,sizeof(l))==AW_LOCK_ACT_OPEN && !strcmp(l,"E: Open"));
     assert(AW_SecurityLockPrompt(1,1,0,"Open",l,sizeof(l))==AW_LOCK_ACT_OPEN && !strcmp(l,"E: Open"));
     /* ARENA-LOADOUT-WEAPON-LOST-78: with a practice loadout's sword in the hand a pick or probe of his own takes no
      * strike, on a foe (no lock in front) or on a lock or trap, and is not spent, moved or named by the prompt; the
      * loadout off, it works again. Fails on the code before: every sword strike went to the tool */
     {int kind,front,n,st,ch,un,tk;
      chest_level=chest_original=1;chest_owned=0;agility=luck=security=100;
      for(kind=AW_TOOL_PICK;kind<=AW_TOOL_PROBE;kind++)for(front=0;front<2;front++){
          hold_pick(1,25,.8f);held.tool_kind=kind;trap=kind==AW_TOOL_PROBE?"trap_poison00":NULL;
          focus=front?AW_FOCUS_THING:AW_FOCUS_NONE;
          n=lines+sounds+lock_calls+disarms+crimes;st=stores;ch=changes;un=unequipped;tk=taken;
          loadout_on=1;assert(!aw_combat_player_tool());
          assert(lines+sounds+lock_calls+disarms+crimes==n && condition==.8f && holding && held.tool_kind==kind);
          assert(stores==st && changes==ch && unequipped==un && taken==tk);
          assert(AW_SecurityLockPrompt(kind==AW_TOOL_PICK,kind==AW_TOOL_PROBE,0,"Open",l,sizeof(l))==AW_LOCK_ACT_OPEN);
          loadout_on=0;assert(aw_combat_player_tool());
          assert(front?condition<.8f || !holding:condition==.8f);
      }
      trap=NULL;chest_level=chest_original=0;focus=AW_FOCUS_NONE;agility=50;luck=40;security=30;}
     /* a lockpick readied: the attack key picks the lock, locked or locked and trapped; a trap alone is no work for it */
     hold_pick(1,25,1);
     assert(AW_SecurityLockPrompt(1,0,0,"Open",l,sizeof(l))==AW_LOCK_ACT_PICK && !strcmp(l,"Mouse1: Pick lock"));
     assert(AW_SecurityLockPrompt(1,1,0,"Open",l,sizeof(l))==AW_LOCK_ACT_PICK && !strcmp(l,"Mouse1: Pick lock"));
     assert(AW_SecurityLockPrompt(0,1,0,"Open",l,sizeof(l))==AW_LOCK_ACT_OPEN && !strcmp(l,"E: Open"));
     /* its key carried still wins (its use takes the trap too) */
     assert(AW_SecurityLockPrompt(1,1,1,"Open",l,sizeof(l))==AW_LOCK_ACT_UNLOCK && !strcmp(l,"E: Unlock"));
     /* in the hand but not readied: the hands down, or magic ready (the attack casts) */
     hand_goal_field._float=0;assert(AW_SecurityLockPrompt(1,0,0,"Open",l,sizeof(l))==AW_LOCK_ACT_OPEN);
     hand_goal_field._float=1;aw_magic_readied=1;assert(AW_SecurityLockPrompt(1,0,0,"Open",l,sizeof(l))==AW_LOCK_ACT_OPEN);
     aw_magic_readied=0;
     /* the attack key as bound: another key, none at all */
     keybindings[K_MOUSE1]=NULL;keybindings[K_CTRL]="+attack";
     assert(AW_SecurityLockPrompt(1,0,0,"Open",l,sizeof(l))==AW_LOCK_ACT_PICK && !strcmp(l,"Ctrl: Pick lock"));
     keybindings[K_CTRL]=NULL;
     assert(AW_SecurityLockPrompt(1,0,0,"Open",l,sizeof(l))==AW_LOCK_ACT_PICK && !strcmp(l,"Attack: Pick lock"));
     keybindings[K_MOUSE1]="+attack";
     /* a probe readied: the attack key disarms the trap, trapped or locked and trapped; a lock alone is no work for it */
     hold_probe(1,25,1);
     assert(AW_SecurityLockPrompt(0,1,0,"Open",l,sizeof(l))==AW_LOCK_ACT_DISARM && !strcmp(l,"Mouse1: Disarm trap"));
     assert(AW_SecurityLockPrompt(1,1,0,"Open",l,sizeof(l))==AW_LOCK_ACT_DISARM && !strcmp(l,"Mouse1: Disarm trap"));
     assert(AW_SecurityLockPrompt(1,0,0,"Close",l,sizeof(l))==AW_LOCK_ACT_OPEN && !strcmp(l,"E: Close"));
     /* the use key as bound too: on F, then on nothing */
     keybindings['e']=NULL;keybindings['f']="+aw_use";
     assert(AW_SecurityLockPrompt(1,0,1,"Open",l,sizeof(l))==AW_LOCK_ACT_UNLOCK && !strcmp(l,"F: Unlock"));
     keybindings['f']=NULL;
     assert(AW_SecurityLockPrompt(0,0,0,"Open",l,sizeof(l))==AW_LOCK_ACT_OPEN && !strcmp(l,"Use: Open"));
     keybindings['e']="+aw_use";keybindings['f']="impulse 202";
     /* too complex (sLockImpossible): the line still says the pick's work, and the attack key's try says the game's line,
      * the fail sound, a use spent (chance (10 + 4 + 30) x 1 x 1.25 - 100 < 0) */
     hold_pick(1,25,1);focus=AW_FOCUS_HINGED;door_level=door_original=100;door_story=0;trap=NULL;lock_calls=0;n=lines;
     assert(AW_SecurityLockPrompt(1,0,0,"Open",l,sizeof(l))==AW_LOCK_ACT_PICK && !strcmp(l,"Mouse1: Pick lock"));
     assert(aw_combat_player_tool() && lines==n+1 && !strcmp(line,"Lock too complex.") && !lock_calls);
     assert(!strcmp(sound_path,"security/open_fail.wav") && AW_SecurityUsesLeft(condition,25)==24);
     /* no room for the line: nothing written */
     assert(AW_SecurityLockPrompt(1,0,0,"Open",l,8)==-1 && !l[0]);
     /* E on a lock it does not open: the refusal's hooks are this file's */
     assert(aw_container_lock_refused==aw_door_lock_refused && aw_door_lock_refused);
     /* no lockpick carried: AmiWind's line in the game's message box, nothing equipped */
     holding=0;carried_kinds=0;hammers=0;equips=0;cbufs=0;n=lines;
     aw_door_lock_refused(200);
     assert(lines==n+1 && !strcmp(line,"You don't have a lockpick.") && !equips && !cbufs && carried_reads==1);
     aw_container_lock_refused(7000);assert(lines==n+2 && !strcmp(line,"You don't have a lockpick."));
     /* a repair hammer is no lockpick */
     hammers=1;aw_door_lock_refused(200);assert(lines==n+3 && !equips);hammers=0;
     /* one kind carried (two apprentice's picks), the hands down: readied, equipped and the hands up (F's impulse), no
      * line (AmiWind adaptation: the original leaves the readying to the inventory, which stays) */
     carry_pick("pick_apprentice_01","Apprentice's Lockpick",1,2);hand_goal_field._float=0;stores=changes=0;
     aw_door_lock_refused(200);
     assert(equips==1 && holding && !strcmp(held.id,"pick_apprentice_01") && stores==1 && changes==1);
     assert(cbufs==1 && !strcmp(cbuf,"impulse 202\n") && lines==n+3);
     /* the hands up now: readied; E again does nothing more (the attack key picks it) */
     hand_goal_field._float=1;cbufs=0;aw_container_lock_refused(7000);assert(equips==1 && !cbufs && lines==n+3);
     /* in the hand with the hands down: only the hands up; with magic ready: the weapon stance (F from the spell stance) */
     hand_goal_field._float=0;aw_door_lock_refused(200);assert(equips==1 && cbufs==1);
     hand_goal_field._float=1;aw_magic_readied=1;cbufs=0;aw_door_lock_refused(200);assert(equips==1 && cbufs==1);
     aw_magic_readied=0;
     /* a probe in the hand on a locked door: the lockpick replaces it */
     hold_probe(1,25,1);cbufs=0;aw_door_lock_refused(200);
     assert(equips==2 && !strcmp(held.id,"pick_apprentice_01") && !cbufs);
     /* several kinds: the short list, the best first; choosing one readies it */
     carry_pick("pick_master","Master's Lockpick",1.3f,1);carry_pick("pick_journeyman_01","Journeyman's Lockpick",1.1f,3);
     holding=0;n=boxes;
     {int said=lines;aw_door_lock_refused(200);assert(lines==said);}
     assert(boxes==n+1 && box.count==3 && !strcmp(box_title,"Ready a lockpick") && equips==2);
     assert(!strcmp(box_labels[0],"Master's Lockpick\tQuality 1.30"));
     assert(!strcmp(box_labels[1],"Journeyman's Lockpick\tQuality 1.10"));
     assert(!strcmp(box_labels[2],"Apprentice's Lockpick\tQuality 1.00"));
     hand_goal_field._float=0;cbufs=0;box.chosen(box.ctx,0);
     assert(equips==3 && holding && !strcmp(held.id,"pick_master") && cbufs==1 && !strcmp(cbuf,"impulse 202\n"));
     /* the console's status counts them */
     argv1="security";AW_SecurityCommand(1);argv1=NULL;
     carried_kinds=0;holding=0;hand_goal_field._float=0;sv.active=false;sv_player=NULL;
     memset(keybindings,0,sizeof(keybindings));door_level=door_original=0;}
    /* the console: the status, and the pick as the strike key would make it */
    hold_pick(5,25,1);focus=AW_FOCUS_HINGED;door_level=20;lock_calls=0;
    argv1="security";AW_SecurityCommand(1);assert(lock_calls==0);
    argv1="pick";AW_SecurityCommand(1);assert(lock_calls==1 && lock_ref==200);
    argv1=NULL;
    /* KEY-ONLY-LOCK-PICKABLE-75 (OpenMW 0.53 security.cpp pickLock 32-35: a lock of level 0 is backed out of; its
     * cellref is locked by its key: spelleffects.cpp 1302-1304, Open of any magnitude opens it; 1277-1285, Lock of any
     * magnitude above 0 locks it): a lock held by its key alone, which the engine holds at level 1 (the Assemanu Shrine's
     * two doors, the Ravel and Dralas tomb chests), is not picked: no use spent, no roll, no line, no sound, no
     * trespass against its owner; an Open spell opens it whatever its magnitude, and a Lock spell of 1 locks it at 1,
     * a lock the pick can then try. Fails on the code before: the pick tried it at level 1 (always opened, a use spent,
     * a trespass against its owner), Open 0 failed on it, Lock 1 did nothing. */
    {aw_spell_effect_t e[2];int sounds_before,lines_before,crimes_before;
     hold_pick(5,25,1);focus=AW_FOCUS_HINGED;door_level=1;door_original=1;door_story=0;door_key_only=1;trap=NULL;
     lock_calls=0;sounds_before=sounds;lines_before=lines;crimes_before=crimes;
     assert(aw_combat_player_tool());
     if(lock_calls || condition!=1 || sounds!=sounds_before || lines!=lines_before || crimes!=crimes_before){
         printf("key-only door picked: lock calls %d, condition %g, sounds +%d, lines +%d\n",lock_calls,(double)condition,
                sounds-sounds_before,lines-lines_before);
         return 1;
     }
     /* the owned key-only container: the same, and no trespass against its owner */
     focus=AW_FOCUS_THING;chest_level=1;chest_original=0;chest_owned=1;chest_key_only=1;
     assert(aw_combat_player_tool() && !lock_calls && condition==1 && crimes==crimes_before && lines==lines_before);
     /* once the key, a script or a spell has changed the lock (the stand-in answers 0), the pick tries level 1 */
     chest_key_only=0;srand(seed_at_most(50));
     assert(aw_combat_player_tool() && lock_calls==1 && lock_ref==7000 && crimes==crimes_before+1);
     /* Open of magnitude 0 on the key-only chest opens it (level 0 <= 0, locked) */
     memset(e,0,sizeof(e));e[0].effect=13;e[0].range=AW_RANGE_TOUCH;e[0].magnitude_min=e[0].magnitude_max=0;
     chest_key_only=1;chest_level=1;lock_calls=0;
     assert(aw_cast_touch_lock(e,1) && lock_calls==1 && lock_lock==0 && !strcmp(line,"Your spell has unlocked its target."));
     /* Lock 1 on it locks it at 1 (0 < 1) */
     e[0].effect=12;e[0].magnitude_min=e[0].magnitude_max=1;chest_level=1;chest_key_only=1;lock_calls=0;
     assert(aw_cast_touch_lock(e,1) && lock_calls==1 && lock_lock==1 && lock_level==1);
     door_key_only=chest_key_only=0;chest_owned=0;chest_level=chest_original=0;door_level=door_original=0;}
    printf("security glue ok\n");
    return 0;
}
