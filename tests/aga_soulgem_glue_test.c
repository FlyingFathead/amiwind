/* SPDX-License-Identifier: GPL-2.0-or-later
 * The engine side of soul gems (engine/aga/src/aw_soulgem.c; ENCHANTING-61) on stand-ins of the parts it asks: the
 * effect pool's Soultraps, the actor table's souls and names, the player's carried items and filled-gem list, the box,
 * the list box, the sounds, the player's stats and the enchanted items' charges. OpenMW 0.53 actors.cpp soulTrap
 * 166-230, spelleffects.cpp 621-629, mwworld/actionsoulgem.cpp, mwgui/soulgemdialog.cpp, mwgui/recharge.cpp and
 * mwmechanics/recharge.cpp rechargeItem:
 *   - a creature dying under the player's Soultrap: the smallest empty gem that holds its soul takes it (a list entry
 *     of the gem's item id and the creature's row), the game's line in the timed box, "conjuration hit" (the settings
 *     file's soul_trap sound) where it died, the player's own sound when there is no place;
 *   - a gem whose copies are all filled is passed over; no gem that holds it, a Soultrap of another caster, no Soultrap,
 *     a person: nothing;
 *   - Soultrap on a person or a creature without a soul is invalid, the player's caster told; on a creature with a
 *     soul it lands;
 *   - a soul gem's information lines: each filled copy's soul (its creature's name, else its record id), its value (the
 *     gem's value times the soul), the empty copies;
 *   - a soul gem used: in a fight the game's line and nothing else; without a soul the game's line; with one, the box
 *     "Do you want to" with Recharge and Make; its answer clicks ("Menu Click"); Recharge lists the items with a charge
 *     below their maximum (When Used, When Strikes); the roll against (Enchant + Int term + Luck term) x fatigue term,
 *     the charge restored by soul x roll / chance, "Enchant Success" or "Enchant Fail", the Enchant skill's recharge use,
 *     the gem and its soul spent either way (Azura's Star kept), the used-up line when that gem and soul are gone, else
 *     the list again; several souls in one kind of gem: the picker first;
 *   - every other item goes to the hooks that were there before;
 *   - dbg soulgem (ENCHANTING-61): a gem given filled with a named creature's soul or empty, the gems held listed. */
#include "quakedef.h"
#include "aw_soulgem.h"
#include "aw_effects.h"
#include "aw_inventory.h"
#include "aw_iteminfo.h"
#include "aw_msgbox.h"
#include "aw_actors.h"
#include "aw_cast.h"
#include "aw_combat.h"
#include "aw_levelup.h"
#include "aw_listbox.h"
#include "aw_roll.h"
#include "aw_statswin.h"
#include "aw_tryalloc.h"
#include <assert.h>
#include <stdarg.h>
#include <stdlib.h>
#include <strings.h>

aw_state_t aw_state;
/* dbg transactionlog's hooks (aw_state.c; DBG-GOLD-TRANSACTION-LOG-75): off here, so a change names no cause */
void (*aw_tx_item)(const char *id,int32_t before,int32_t after,const char *cause,unsigned long caller);
void AW_TxCause(const char *fmt,...){(void)fmt;}
void AW_TxCauseEnd(void){}
int (*aw_worldui_soul_lines)(const aw_inventory_item_t *it,char *out,int size);
static const char *settings=
    "AWEN1\n"
    "set fSoulgemMult 3\n"
    "set fFatigueBase 1.25\n"
    "set fFatigueMult 0.5\n"
    "text sSoultrapSuccess Your have trapped a soul\n"
    "text sMagicInvalidTarget Your spell did not get a target.\n"
    "text sSoulGem Soul\n"
    "text sValue Value\n"
    "text sInventoryMessage5 You cannot use soul gems during battle.\n"
    "text sNotifyMessage32 Only soul gems with a soul can be put in the soul gem slot.\n"
    "text sNotifyMessage51 The %s has been used up.\n"
    "text sDoYouWantTo Do you want to \n"
    "text sRechargeEnchantment Recharge Enchanted Item \n"
    "text sMakeEnchantment Make an Enchanted Item \n"
    "text sCharges Charge:\n"
    "text sSoulGemsWithSouls Soul Gems with Souls\n"
    "sound enchant_fail enchant/enchant_fail.wav\n"
    "sound enchant_success enchant/enchant_success.wav\n"
    "sound menu_click enchant/menu_click.wav\n"
    "sound soul_trap enchant/soul_trap.wav\n";
static int settings_reads;
int COM_FOpenFile(char *path,FILE **f){
    if(strcmp(path,"enchant/settings.txt")){*f=NULL;return -1;}
    settings_reads++;
    *f=tmpfile();fputs(settings,*f);rewind(*f);return (int)strlen(settings);
}
void Con_DPrintf(char *fmt,...){va_list ap;va_start(ap,fmt);vprintf(fmt,ap);va_end(ap);}
static int printed;
void Con_Printf(char *fmt,...){va_list ap;va_start(ap,fmt);vprintf(fmt,ap);va_end(ap);printed++;}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
int Q_atoi(char *s){return atoi(s);}
static char *argv1,*argv2,*argv3,*argv4;
char *Cmd_Argv(int i){return i==1 && argv1?argv1:i==2 && argv2?argv2:i==3 && argv3?argv3:i==4 && argv4?argv4:"";}
int Cmd_Argc(void){return argv4?5:argv3?4:argv2?3:argv1?2:1;}
static char cbuf[128];static int cbufs;
void Cbuf_AddText(char *text){snprintf(cbuf,sizeof(cbuf),"%s",text);cbufs++;}
/* the box: a timed line (no buttons) or the choice (two buttons), its answer */
static char line[128];static int lines;
static char box_text[64],box_button[2][64];static int boxes,box_open,pressed=-1;
void AW_MsgBoxShow(const char *text,const char *const *buttons,int count){
    if(!count){assert(!buttons);snprintf(line,sizeof(line),"%s",text);lines++;return;}
    assert(count==2 && buttons);
    snprintf(box_text,sizeof(box_text),"%s",text);
    snprintf(box_button[0],sizeof(box_button[0]),"%s",buttons[0]);snprintf(box_button[1],sizeof(box_button[1]),"%s",buttons[1]);
    boxes++;box_open=1;pressed=-1;
}
int AW_MsgBoxActive(void){return box_open;}
int AW_MsgBoxPressed(void){int p=pressed;pressed=-1;return p;}
static void answer(int button){box_open=0;pressed=button;}
static sfx_t sample;static char sound_path[64],local_path[64];static int sounds,local_sounds;static vec3_t sound_origin;
sfx_t *S_PrecacheSound(char *name){snprintf(sound_path,sizeof(sound_path),"%s",name);return &sample;}
void S_StartSound(int entnum,int channel,sfx_t *s,vec3_t origin,float volume,float attenuation){
    assert(s==&sample && entnum==MAX_EDICTS+513 && channel==6 && volume==1 && attenuation==1);
    VectorCopy(origin,sound_origin);sounds++;
}
void S_LocalSound(char *name){snprintf(local_path,sizeof(local_path),"%s",name);local_sounds++;}
/* ENCHANTING-61: the soul trap's look (aw_magic.c AW_MagicSoulTrapLook, the masters' VFX_Soul_Trap): every ask counted
 * with its place; it plays unless the table has no such look (look_in_table 0) */
static int look_asks,look_in_table=1;static float look_at[3];
int AW_MagicSoulTrapLook(const float origin[3]){look_asks++;VectorCopy(origin,look_at);return look_in_table;}
/* the menus' click sound switch (aw_ui.c aw_menu_click_sound, UI-CLICK-SOUND-TOGGLE-73), on by default */
static int click_on=1;
int AW_UIClickSound(void);
int AW_UIClickSound(void){return click_on;}
/* the actor table: row 1 a mudcrab (soul 5), 2 a scamp (100), 3 a creature without a soul, 4 a person */
int AW_ActorBase(int row,aw_actor_base_t *out){
    memset(out,0,sizeof(*out));
    if(row<1 || row>4)return 0;
    out->id=(uint16_t)row;out->kind=row==4?0:1;out->soul=row==1?5:row==2?100:0;
    return 1;
}
int AW_ActorString(int index,char *out,int capacity){
    static const char *const ids[]={"","mudcrab","scamp","ghostless","fargoth"};
    if(index<1 || index>4)return 0;
    snprintf(out,(size_t)capacity,"%s",ids[index]);return 1;
}
/* a creature's record id to its row (aw_actorstate.c AW_ActorFind; the actor table, AW_MwscriptActors) */
int AW_MwscriptActors(void){return 1;}
int AW_ActorFind(const char *id){
    int i;static const char *const ids[]={"","mudcrab","scamp","ghostless","fargoth"};
    for(i=1;i<5;i++)if(!strcasecmp(id,ids[i]))return i;
    return -1;
}
char *AW_ActorsBaseText(const char *id,unsigned long *length){
    static const char text[]="{\n\"classname\" \"aw_npc\"\n\"netname\" \"Mudcrab\"\n\"aw_source_id\" \"mudcrab\"\n}";
    char *copy;
    if(strcmp(id,"mudcrab"))return NULL;   /* the scamp's text is not there: its record id is shown */
    copy=(char *)malloc(sizeof(text));memcpy(copy,text,sizeof(text));*length=sizeof(text)-1;return copy;
}
/* the effect pool: the Soultraps on the dying one */
static float trap_magnitude;static uint32_t trap_casters[2];static int trap_count;
float AW_EffectsMagnitude(uint32_t owner,int effect,int arg){
    assert(effect==AW_EFFECT_SOULTRAP && arg==AW_EFFECT_NO_ARG);(void)owner;return trap_magnitude;
}
int AW_EffectsTrapCasters(uint32_t owner,uint32_t *out,int max){
    int i;(void)owner;
    for(i=0;i<trap_count && i<max;i++)out[i]=trap_casters[i];
    return i;
}
/* the player's filled gems (aw_actorstate.c's list) */
static char gem_id[8][40];static int gem_row[8],gem_count;
int AW_GemCount(void){return gem_count;}
int AW_GemAt(int i,char *gem,int capacity,int *creature){
    if(i<0 || i>=gem_count)return 0;
    snprintf(gem,(size_t)capacity,"%s",gem_id[i]);*creature=gem_row[i];return 1;
}
int AW_GemAdd(const char *gem,int creature){
    if(gem_count>=8)return -1;
    snprintf(gem_id[gem_count],sizeof(gem_id[0]),"%s",gem);gem_row[gem_count]=creature;return gem_count++;
}
int AW_GemRemove(int i){
    if(i<0 || i>=gem_count)return 0;
    for(;i<gem_count-1;i++){strcpy(gem_id[i],gem_id[i+1]);gem_row[i]=gem_row[i+1];}
    gem_count--;return 1;
}
int AW_GemSoul(int i){aw_actor_base_t b;return i>=0 && i<gem_count && AW_ActorBase(gem_row[i],&b)?(int)b.soul:0;}
/* the carried items: two petty gems, one common gem, Azura's Star, a bottle (and a row without its record); the
 * enchanted ones: a ring (When Used, charge 10 of 100), a sword (When Strikes, full), a scroll (Cast Once) */
static aw_inventory_item_t petty,common,azura,bottle,ring,sword,scroll;
static int petty_count=2,common_count=1;
int32_t AW_StateGet(const aw_state_t *s,int kind,const char *id){
    assert(s==&aw_state && kind==AW_ITEM);
    return !strcasecmp(id,"misc_soulgem_petty")?petty_count:!strcasecmp(id,"misc_soulgem_common")?common_count:
           !strcasecmp(id,"misc_soulgem_azura")?1:!strcmp(id,"misc_com_bottle_01")?3:0;
}
int AW_InventoryCarried(void (*row)(void *ctx,int state_row,const aw_inventory_item_t *it,int file_row),void *ctx){
    row(ctx,0,&common,10);row(ctx,1,&bottle,11);row(ctx,2,NULL,-1);row(ctx,3,&petty,12);row(ctx,4,&ring,13);
    row(ctx,5,&sword,14);row(ctx,6,&scroll,15);row(ctx,7,&azura,16);
    return 8;
}
int AW_InventoryRead(const char *id,aw_inventory_item_t *out){
    const aw_inventory_item_t *all[]={&petty,&common,&azura,&bottle,&ring,&sword,&scroll};unsigned i;
    for(i=0;i<sizeof(all)/sizeof(all[0]);i++)if(!strcasecmp(all[i]->id,id)){*out=*all[i];return 1;}
    return 0;
}
static char taken_id[40];static int taken;
int AW_ItemAdd(aw_state_t *s,const char *id,int32_t count){
    assert(s==&aw_state && count==-1);snprintf(taken_id,sizeof(taken_id),"%s",id);taken++;
    if(!strcasecmp(id,"misc_soulgem_petty"))petty_count--;
    if(!strcasecmp(id,"misc_soulgem_common"))common_count--;
    return 1;
}
/* dbg give's grant (aw_inventory.c AW_InventoryGive): every gem given, its id and count; refused when give_refuses */
static char given_id[40];static int gives,give_refuses;
int AW_InventoryGive(const char *id,long count){
    if(give_refuses)return 0;
    snprintf(given_id,sizeof(given_id),"%s",id);assert(count==1);gives++;
    if(!strcasecmp(id,"misc_soulgem_petty"))petty_count++;
    if(!strcasecmp(id,"misc_soulgem_common"))common_count++;
    return 1;
}
static float ring_charge=10;static int charges_set;
float AW_MagicCharge(const aw_state_t *s,const aw_inventory_item_t *it){
    assert(s==&aw_state);return !strcmp(it->id,ring.id)?ring_charge:it->charge_max;
}
int AW_MagicSetCharge(aw_state_t *s,const aw_inventory_item_t *it,float value){
    assert(s==&aw_state && !strcmp(it->id,ring.id) && value>=0 && value<=it->charge_max);ring_charge=value;charges_set++;return 1;
}
/* the player: Enchant 30, Intelligence 50, Luck 40, rested: the chance (30 + 10 + 4) x 1.25 = 55 */
static aw_actor_t player;static int in_combat;
aw_actor_t *AW_MwscriptPlayerRecord(void){return &player;}
float AW_ActorStat(const aw_actor_t *a,int stat){
    assert(a==&player);
    return stat==AWA_SKILL+9?30:stat==AWA_ATTRIBUTE+1?50:stat==AWA_ATTRIBUTE+7?40:0;
}
int AW_StatsSheet(aw_stats_sheet_t *out){(void)out;assert(0);return 0;}
float AW_CombatPlayerFatigue(float *maximum){*maximum=100;return 100;}
int AW_PlayerInCombat(void){return in_combat;}
static int trained,trained_skill,trained_use;
int AW_LevelupUse(int skill,int use,float scale){assert(scale==1);trained++;trained_skill=skill;trained_use=use;return 0;}
/* the self-enchant page (aw_dialwin.c): opened with this filled gem entry */
static int self_pages=0,self_gem=-9;
int AW_DialEnchantSelfOpen(int gem){self_pages++;self_gem=gem;return 1;}
/* AW_TryCalloc: aw_tryalloc.h makes it the C library's calloc on the host, so no stand-in (a stand-in here became a
 * calloc that called itself) */
/* the list box: its title and first rows; a choice runs CHOSEN, then CLOSED, as the real box */
static aw_listbox_spec_t list;static int lists;static char list_title[160],list_labels[4][96];
int AW_ListBoxActive(void){return 0;}
int AW_ListBoxOpen(const aw_listbox_spec_t *spec){
    int i;list=*spec;lists++;snprintf(list_title,sizeof(list_title),"%s",spec->title);
    for(i=0;i<4;i++)snprintf(list_labels[i],sizeof(list_labels[i]),"%s",i<spec->count?spec->label(spec->ctx,i):"");
    return 1;
}
static void choose(int row){aw_listbox_spec_t s=list;s.chosen(s.ctx,row);if(s.closed)s.closed(s.ctx);}
/* the hooks the use goes through, set before (aw_alchemy.c, aw_security.c in the engine) */
int (*aw_inventory_use)(const aw_inventory_item_t *it);
int (*aw_inventory_command)(void);
int (*aw_worldui_use)(const aw_inventory_item_t *it);
void (*aw_worldui_alchemy_open)(void);
static int before_uses,before_worldui_uses,before_opens,before_commands;
static int before_use(const aw_inventory_item_t *it){(void)it;before_uses++;return 1;}
static int before_worldui_use(const aw_inventory_item_t *it){(void)it;before_worldui_uses++;return 2;}
static void before_open(void){before_opens++;}
static int before_command(void){before_commands++;return 0;}

static aw_actor_t creature(int row,uint32_t reference){
    aw_actor_t a;memset(&a,0,sizeof(a));a.reference=reference;a.base=(uint16_t)row;a.kind=row==4?0:1;return a;
}
static void item(aw_inventory_item_t *it,const char *id,const char *name,int value){
    memset(it,0,sizeof(*it));snprintf(it->id,sizeof(it->id),"%s",id);snprintf(it->name,sizeof(it->name),"%s",name);
    it->category=AW_INV_MISC;it->value=value;
    if(AW_SoulGemIs(id))it->flags|=AW_INV_SOUL_GEM;   /* as aw_inventory.c reads the row */
}
static void enchanted(aw_inventory_item_t *it,const char *id,const char *name,int kind,float maximum){
    item(it,id,name,100);it->category=AW_INV_CLOTHING;it->enchant_kind=kind;it->charge_max=maximum;
    snprintf(it->enchantment,sizeof(it->enchantment),"%s_en",id);
}
static unsigned seed_roll(int want){
    unsigned s;
    for(s=1;s<1000000;s++){srand(s);if(AW_Roll(100)==want)return s;}
    assert(0);return 0;
}
static int near(float a,float b){return a-b<0.001f && b-a<0.001f;}

int main(void){
    aw_actor_t crab=creature(1,0x100),scamp=creature(2,0x101),ghost=creature(3,0x102),fargoth=creature(4,0x103);
    float where[3]={64,-32,8};unsigned long counts[4];char out[512];int n;
    item(&petty,"Misc_SoulGem_Petty","Petty Soul Gem",10);
    item(&common,"misc_soulgem_common","Common Soul Gem",40);
    item(&azura,"Misc_SoulGem_Azura","Azura's Star",5000);
    item(&bottle,"misc_com_bottle_01","Bottle",1);
    enchanted(&ring,"ring_of_use","Ring of Use",AW_ENCH_USED,100);
    enchanted(&sword,"sword_of_strikes","Sword of Strikes",AW_ENCH_STRIKES,50);
    enchanted(&scroll,"scroll_once","Scroll Once",AW_ENCH_ONCE,0);
    aw_inventory_use=before_use;aw_worldui_use=before_worldui_use;aw_worldui_alchemy_open=before_open;
    aw_inventory_command=before_command;
    AW_SoulGemSetup();
    assert(aw_worldui_soul_lines);
    assert(aw_inventory_use!=before_use && aw_worldui_use!=before_worldui_use && aw_worldui_alchemy_open!=before_open &&
           aw_inventory_command!=before_command);
    /* 1. a mudcrab under the player's Soultrap: the petty gem (capacity 30) takes its soul, the line, the sound there */
    trap_magnitude=10;trap_casters[0]=AW_ACTOR_PLAYER_REF;trap_count=1;
    assert(AW_SoulGemTrap(&crab,where)==1);
    assert(gem_count==1 && !strcmp(gem_id[0],"Misc_SoulGem_Petty") && gem_row[0]==1);
    assert(lines==1 && !strcmp(line,"Your have trapped a soul"));
    assert(sounds==1 && !strcmp(sound_path,"enchant/soul_trap.wav") && sound_origin[0]==64 && sound_origin[2]==8);
    /* ... and the soul trap's look there (actors.cpp 219-223: VFX_Soul_Trap at the creature's position) */
    assert(look_asks==1 && look_at[0]==64 && look_at[1]==-32 && look_at[2]==8);
    /* 2. a second one: the other petty copy; no place: the player's own sound, no look */
    assert(AW_SoulGemTrap(&crab,NULL)==1 && gem_count==2 && !strcmp(gem_id[1],"Misc_SoulGem_Petty"));
    assert(local_sounds==1 && !strcmp(local_path,"enchant/soul_trap.wav") && look_asks==1);
    /* 3. both petty copies filled: the common gem */
    assert(AW_SoulGemTrap(&crab,where)==1 && gem_count==3 && !strcmp(gem_id[2],"misc_soulgem_common") && look_asks==2);
    /* 4. a scamp (100): every gem that holds it is filled (the common gem by case 3, Azura's Star here): nothing, no
     * line, no sound */
    AW_GemAdd("misc_soulgem_azura",1);
    lines=0;sounds=0;
    assert(AW_SoulGemTrap(&scamp,where)==0 && gem_count==4 && !lines && !sounds);
    /* 5. a Soultrap someone else cast, no Soultrap, a person, a creature without a soul: nothing */
    gem_count=0;trap_casters[0]=0x300;
    assert(AW_SoulGemTrap(&crab,where)==0 && !gem_count);
    trap_casters[0]=AW_ACTOR_PLAYER_REF;trap_magnitude=0;
    assert(AW_SoulGemTrap(&crab,where)==0 && !gem_count);
    trap_magnitude=10;
    assert(AW_SoulGemTrap(&fargoth,where)==0 && AW_SoulGemTrap(&ghost,where)==0 && !gem_count && !lines);
    assert(look_asks==2);                                         /* no soul trapped in 4 and 5: no look */
    /* 6. a second caster after one without room: the player's, the first that has room (one gem only); the table
     * without the soul trap's look (masters without VFX_Soul_Trap): the sound alone, as OpenMW's if (fx) */
    trap_casters[0]=0x300;trap_casters[1]=AW_ACTOR_PLAYER_REF;trap_count=2;look_in_table=0;
    assert(AW_SoulGemTrap(&crab,where)==1 && gem_count==1 && look_asks==3 && sounds==1);
    look_in_table=1;
    AW_SoulGemCounts(counts);
    assert(counts[0]==4 && counts[1]==1 && counts[3]==2);
    /* 7. the invalid target: the player, a person, a creature without a soul; the player's caster told */
    lines=0;
    assert(AW_SoulGemTrapInvalid(NULL,1)==1 && lines==1 && !strcmp(line,"Your spell did not get a target."));
    assert(AW_SoulGemTrapInvalid(&fargoth,0)==1 && lines==1);   /* another caster: no line */
    assert(AW_SoulGemTrapInvalid(&ghost,1)==1 && lines==2);
    assert(AW_SoulGemTrapInvalid(&crab,1)==0 && AW_SoulGemTrapInvalid(&scamp,0)==0 && lines==2);
    /* 8. the information lines: the petty gems, one filled with a mudcrab's soul (value 10 x 5), one empty; the common
     * gem with a scamp's (no name in its text: its record id; 40 x 100); the bottle: none */
    gem_count=0;AW_GemAdd("misc_soulgem_petty",1);AW_GemAdd("Misc_SoulGem_Common",2);
    assert(aw_worldui_soul_lines(&petty,out,sizeof(out))==1);
    assert(!strcmp(out,"Soul: Mudcrab (5), Value 50\nEmpty: 1\n"));
    assert(aw_worldui_soul_lines(&common,out,sizeof(out))==1 && !strcmp(out,"Soul: scamp (100), Value 4000\n"));
    assert(aw_worldui_soul_lines(&bottle,out,sizeof(out))==0);
    assert(settings_reads==1);   /* read once and kept */

    /* 9. every other item goes to the hooks that were there before */
    assert(aw_inventory_use(&bottle)==1 && before_uses==1);
    assert(aw_worldui_use(&ring)==2 && before_worldui_uses==1);
    aw_worldui_alchemy_open();assert(before_opens==1);
    argv1="drink";assert(!aw_inventory_command() && before_commands==1);argv1=NULL;
    /* 10. a soul gem used in a fight: the game's line, the window stays (0), no box */
    in_combat=1;lines=0;
    assert(aw_worldui_use(&petty)==0 && lines==1 && !strcmp(line,"You cannot use soul gems during battle.") && !boxes);
    in_combat=0;
    /* 11. a kind of gem without a soul: the game's line */
    gem_count=0;lines=0;
    assert(aw_worldui_use(&petty)==0 && lines==1 &&
           !strcmp(line,"Only soul gems with a soul can be put in the soul gem slot.") && !boxes);
    /* 12. a petty gem with a mudcrab's soul: the window closes (2), then the box asks */
    AW_GemAdd("misc_soulgem_petty",1);
    assert(aw_worldui_use(&petty)==2 && !boxes);
    aw_worldui_alchemy_open();
    assert(boxes==1 && before_opens==1 && !strcmp(box_text,"Do you want to ") &&
           !strcmp(box_button[0],"Recharge Enchanted Item ") && !strcmp(box_button[1],"Make an Enchanted Item "));
    AW_SoulGemTick();assert(!lists);                 /* still open: nothing yet */
    /* 13. Recharge: the click, the list of what can take a charge: the ring (10 of 100); the full sword, the Cast Once
     * scroll, the gems and the bottle are not in it */
    local_sounds=0;answer(0);AW_SoulGemTick();
    assert(local_sounds==1 && !strcmp(local_path,"enchant/menu_click.wav"));
    assert(lists==1 && list.count==1 && !strcmp(list_labels[0],"Ring of Use\t10/100"));
    assert(strstr(list_title,"Recharge Enchanted Item ") && strstr(list_title,"Petty Soul Gem (Mudcrab)") &&
           strstr(list_title,"Charge: 5"));
    AW_SoulGemTick();assert(lists==1);               /* the answer is taken once */
    /* 14. the roll 22 against 55: the charge 10 + 5 x 22/55 = 12, "Enchant Success", the skill's recharge use, the gem
     * spent (that gem and soul are gone: the game's used-up line, no list again) */
    srand(seed_roll(22));lines=0;cbufs=0;
    choose(0);
    assert(near(ring_charge,12) && charges_set==1 && !strcmp(local_path,"enchant/enchant_success.wav"));
    assert(trained==1 && trained_skill==9 && trained_use==0);
    assert(!gem_count && petty_count==1 && taken==1 && !strcasecmp(taken_id,"misc_soulgem_petty"));
    assert(lines==1 && !strcmp(line,"The Petty Soul Gem has been used up.") && !cbufs);
    /* 15. two of one gem and soul, the roll 60: it fails ("Enchant Fail", no charge), the skill's use and the gem spent
     * all the same; one is left: the list again for the next */
    AW_GemAdd("misc_soulgem_petty",1);AW_GemAdd("misc_soulgem_petty",1);petty_count=2;
    argv1="recharge";argv2="misc_soulgem_petty";argv3="1";assert(aw_inventory_command()==1);argv1=argv2=argv3=NULL;
    assert(lists==2 && list.count==1);
    srand(seed_roll(60));lines=0;
    choose(0);
    assert(near(ring_charge,12) && charges_set==1 && !strcmp(local_path,"enchant/enchant_fail.wav") && trained==2);
    assert(gem_count==1 && petty_count==1 && !lines && cbufs==1 &&
           !strcmp(cbuf,"aw_inventory recharge \"misc_soulgem_petty\" 1\n"));
    /* 16. two souls in one kind (the console's use): the picker first, then the box for the chosen soul */
    AW_GemAdd("Misc_SoulGem_Petty",2);boxes=0;
    argv1="use";argv2="misc_soulgem_petty";assert(aw_inventory_command()==1);argv1=argv2=NULL;
    assert(lists==3 && list.count==2 && !strcmp(list_title,"Soul Gems with Souls") && !boxes);
    assert(!strcmp(list_labels[0],"Petty Soul Gem (Mudcrab)") && !strcmp(list_labels[1],"Petty Soul Gem (scamp)"));
    choose(1);assert(boxes==1);
    answer(0);AW_SoulGemTick();
    assert(lists==4 && strstr(list_title,"(scamp)") && strstr(list_title,"Charge: 100"));
    list.closed(list.ctx);
    /* 17. Azura's Star: spent, it stays (no copy taken), emptied; the used-up line names it */
    gem_count=0;AW_GemAdd("misc_soulgem_azura",2);n=taken;
    argv1="recharge";argv2="misc_soulgem_azura";assert(aw_inventory_command()==1);argv1=argv2=NULL;
    srand(seed_roll(10));lines=0;
    choose(0);
    assert(!gem_count && taken==n && lines==1 && !strcmp(line,"The Azura's Star has been used up."));
    assert(near(ring_charge,12+100*10.0f/55));
    /* 18. Make: the self-enchant page opens with that gem and soul's entry, the click first (no list); before
     * ENCHANTING-61's self-enchant it only printed "not in this build yet". 19. the box closed without an answer:
     * nothing */
    AW_GemAdd("misc_soulgem_common",1);common_count=1;
    assert(aw_inventory_use(&common)==1 && boxes==2);
    n=lists;local_sounds=0;answer(1);AW_SoulGemTick();
    assert(lists==n && self_pages==1 && self_gem==0 && local_sounds==1 && strstr(local_path,"menu_click"));
    assert(aw_inventory_use(&common)==1 && boxes==3);
    box_open=0;pressed=-1;AW_SoulGemTick();assert(lists==n && self_pages==1);
    /* the page's pieces: the game's words, the sounds, the entry of a gem and soul, a gem spent */
    assert(!strcmp(AW_SoulGemWord(AW_SOULGEM_WORD_CREATE),"Create") &&
           !strcmp(AW_SoulGemWord(AW_SOULGEM_WORD_FAILED),"The enchantment failed and your gem is destroyed.") &&
           !strcmp(AW_SoulGemWord(AW_SOULGEM_WORD_DONE),"You have successfully created an enchanted item") &&
           !strcmp(AW_SoulGemWord(99),""));
    AW_SoulGemPlay(AW_SOULGEM_SOUND_FAIL);assert(strstr(local_path,"enchant_fail"));
    AW_SoulGemPlay(AW_SOULGEM_SOUND_SUCCESS);assert(strstr(local_path,"enchant_success"));
    n=local_sounds;AW_SoulGemPlay(AW_SOULGEM_SOUNDS);assert(local_sounds==n);
    /* the click sound switched off (UI-CLICK-SOUND-TOGGLE-73): Menu Click (the dialogue window's topics and answers
     * click here) is not played, the other sounds still are; on again, it plays */
    click_on=0;AW_SoulGemPlay(AW_SOULGEM_SOUND_CLICK);assert(local_sounds==n);
    AW_SoulGemPlay(AW_SOULGEM_SOUND_FAIL);assert(local_sounds==n+1 && strstr(local_path,"enchant_fail"));
    click_on=1;AW_SoulGemPlay(AW_SOULGEM_SOUND_CLICK);assert(local_sounds==n+2 && strstr(local_path,"menu_click"));
    assert(AW_SoulGemEntry("MISC_SOULGEM_COMMON",1)==0 && AW_SoulGemEntry("misc_soulgem_common",2)==-1 &&
           AW_SoulGemEntry(NULL,-1)==-1);
    n=taken;AW_SoulGemSpend(0);assert(!gem_count && taken==n+1);
    AW_SoulGemSpend(0);assert(taken==n+1);                      /* no entry: nothing */
    /* 20. the readout */
    printed=0;argv1="soulgem";assert(aw_inventory_command()==1 && printed>0);argv1=NULL;
    /* 21. dbg soulgem (ENCHANTING-61, aw_console.c's route adds the give word): a gem filled with a named creature's soul
     * without a fight, as AddSoulGem fills it (the first filled gem is entry 0, ADDSOULGEM-FIRST-GEM-73); an empty gem;
     * the list; a word that is no soul gem, a creature without a soul, an unknown one, the inventory's refusal and a
     * full list give nothing */
    gem_count=0;gives=0;n=taken;
    argv1="soulgem";argv2="give";argv3="petty";argv4="mudcrab";
    assert(aw_inventory_command()==1 && gives==1 && !strcasecmp(given_id,"misc_soulgem_petty"));
    assert(gem_count==1 && !strcmp(gem_id[0],"Misc_SoulGem_Petty") && gem_row[0]==1);   /* the record's id, its soul */
    argv3="common";argv4=NULL;                                          /* empty */
    assert(aw_inventory_command()==1 && gives==2 && !strcasecmp(given_id,"misc_soulgem_common") && gem_count==1);
    argv3="Misc_SoulGem_Azura";argv4="SCAMP";                           /* a record id, any case */
    assert(aw_inventory_command()==1 && gives==3 && gem_count==2 && gem_row[1]==2);
    argv3="bottle";argv4="mudcrab";assert(aw_inventory_command()==1 && gives==3);        /* not a soul gem */
    argv3="misc_soulgem_lesser";assert(aw_inventory_command()==1 && gives==3);           /* not in this catalogue */
    argv3="petty";argv4="ghostless";assert(aw_inventory_command()==1 && gives==3);       /* no soul */
    argv4="fargoth";assert(aw_inventory_command()==1 && gives==3);                       /* a person */
    argv4="nobody";assert(aw_inventory_command()==1 && gives==3 && gem_count==2);        /* no such creature */
    give_refuses=1;argv4="mudcrab";assert(aw_inventory_command()==1 && gem_count==2);    /* no game or no room */
    give_refuses=0;
    while(gem_count<8)AW_GemAdd("misc_soulgem_petty",1);                /* the list full: the gem taken back */
    assert(aw_inventory_command()==1 && gives==4 && gem_count==8 && taken==n+1 && !strcasecmp(taken_id,"misc_soulgem_petty"));
    argv3=NULL;argv4=NULL;printed=0;                                    /* the usage */
    assert(aw_inventory_command()==1 && printed==1 && gives==4);
    argv2="list";printed=0;                                             /* the gems held: three kinds, eight souls */
    assert(aw_inventory_command()==1 && printed==3+8+1);
    argv1=argv2=NULL;gem_count=0;
    printf("soul gem glue: ok\n");
    return 0;
}
