/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg printstats and dbg printinventory (aw_printstats.c, aw_printstats_rules.c; DBG-PRINT-INVENTORY-STATS-77),
 * natively: the key words, the rule lines and the compare's tolerances; then both commands against a stand-in game
 * (a character with spells, a power used today, a disease, active effects of a spell, a worn item, a potion and the
 * debug command; worn and carried items with their own copies, condition, charge, a soul and a stolen mark): every
 * section in its order under its rule line and heading, the header, one key line per fact into the log, the selected
 * spell marked; then mark and compare around changes a save and its load make by themselves (the hour, the save's
 * name, a step of the place, fatigue, an effect's time, an effect that ran out, dbg levitate's own effect), which stay
 * equal, and around changes they must never make (a skill, the selected spell, a copy's condition, a stolen mark),
 * which are named. The real rules of the cast's chance, the breath, the stance, the effect times and the item table
 * are linked; the game's readers are stand-ins here. With the argument "show" it prints both commands' console text
 * and key lines (the samples in docs/AMIWIND_CONSOLE_COMMANDS.md). */
#include "quakedef.h"
#include "aw_printstats.h"
#include "aw_statswin.h"
#include "aw_character.h"
#include "aw_story.h"
#include "aw_state.h"
#include "aw_inventory.h"
#include "aw_effects.h"
#include "aw_cast.h"
#include "aw_fxrow.h"
#include "aw_pcstanding.h"
#include "aw_ledger.h"
#include "aw_spellmark.h"
#include "aw_dbgmark.h"
#include "aw_clock.h"
#include "aw_questbook.h"
#include "aw_soulgem.h"
#include "aw_move.h"
#include "aw_fight.h"
#include "aw_breath.h"
#include "aw_log.h"
#include <assert.h>
#include <strings.h>

server_t sv;server_static_t svs;
aw_story_t aw_story;aw_character_t aw_character;aw_ledger_t aw_ledger;
int aw_move_werewolf;
int (*aw_inventory_light_lit)(void);
int (*aw_stats_standing)(aw_stats_sheet_t *s);

/* ---- the console, the log and the commands ---- */
static char printed[262144],logged[262144];
static edict_t player_edict;static client_t player_client;
static struct {const char *name;xcommand_t fn;} commands[4];static int command_count;
static const char *argv_now[4];static int argc_now;
void Cmd_AddCommand(char *name,xcommand_t fn){commands[command_count].name=name;commands[command_count++].fn=fn;}
int Cmd_Argc(void){return argc_now;}
char *Cmd_Argv(int i){return (char *)(i<argc_now?argv_now[i]:"");}
void Con_Printf(char *fmt,...){
    char msg[4096];va_list ap;
    va_start(ap,fmt);vsnprintf(msg,sizeof msg,fmt,ap);va_end(ap);
    strncat(printed,msg,sizeof(printed)-strlen(printed)-1);
}
void AW_LogWrite(int log,const char *text){assert(log==AW_LOG_DEBUG);strncat(logged,text,sizeof(logged)-strlen(logged)-1);}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
int AW_ConsoleWidth(void){return 40;}
static void run_command(const char *name,const char *word){
    int i;
    printed[0]=logged[0]=0;
    argv_now[0]=name;argv_now[1]=word;argc_now=word?2:1;
    for(i=0;i<command_count;i++)if(!strcmp(commands[i].name,name)){commands[i].fn();return;}
    assert(!"command not registered");
}
static int has(const char *text,const char *what){return strstr(text,what)!=NULL;}
static void need(const char *text,const char *what){
    if(!has(text,what)){fprintf(stderr,"missing: [%s]\n--- in ---\n%s\n",what,text);assert(0);}
}
static void lacks(const char *text,const char *what){
    if(has(text,what)){fprintf(stderr,"unexpected: [%s]\n--- in ---\n%s\n",what,text);assert(0);}
}
/* WHAT comes after BEFORE in TEXT */
static void in_order(const char *text,const char *before,const char *what){
    const char *a=strstr(text,before),*b=a?strstr(a,what):NULL;
    if(!a || !b){fprintf(stderr,"[%s] not after [%s]\n%s\n",what,before,text);assert(0);}
}

/* ---- the place, the clock, the save ---- */
static float hour_now=14.5f,place_x=-100;static char save_label[32]="Quicksave";
int AW_DbgMarkPlace(struct edict_s *p,aw_dbgmark_t *m){
    assert(p==&player_edict);
    memset(m,0,sizeof(*m));
    strcpy(m->map,"seyda");m->point[0]=place_x;m->point[1]=200;m->point[2]=64;m->yaw=90;m->pitch=-5;
    m->global=1;m->ground[0]=-14400;m->ground[1]=-72900;m->ground[2]=256;
    strcpy(m->place,"CELL -2,-9 Bitter Coast Region");
    return 1;
}
int AW_ClockReady(void){return 1;}
int AW_ClockDays(void){return 2;}
void AW_ClockDate(int *y,int *mo,int *d,int *h,int *mi){*y=427;*mo=8;*d=18;*h=(int)hour_now;*mi=(int)((hour_now-(int)hour_now)*60);}
int AW_DateText(int form,int32_t days,int hour,int minute,char *out,int capacity){
    (void)hour;(void)minute;
    assert(form==AW_DATE_LORE && days==2);
    return snprintf(out,(size_t)capacity,"18 Last Seed, 3E 427");
}
float AW_LedgerGameHours(void){return 2*24+hour_now;}
int AW_SaveGameLabel(char *out,int size){snprintf(out,(size_t)size,"%s",save_label);return save_label[0]!=0;}

/* ---- the character ---- */
static const char *attribute_name[8]={"Strength","Intelligence","Willpower","Agility","Speed","Endurance",
                                      "Personality","Luck"};
static const char *skill_name[27]={"Block","Armorer","Medium Armor","Heavy Armor","Blunt Weapon","Long Blade","Axe",
    "Spear","Athletics","Enchant","Destruction","Alteration","Illusion","Conjuration","Mysticism","Restoration",
    "Alchemy","Unarmored","Security","Sneak","Acrobatics","Light Armor","Short Blade","Marksman","Mercantile",
    "Speechcraft","Hand-to-hand"};
static const unsigned char class_major[5]={10,11,5,3,14},class_minor[5]={9,4,13,8,16};
static short skill_base[27],skill_now[27];static float fatigue_now=180;
const char *AW_StatsAttributeName(int i){return i>=0 && i<8?attribute_name[i]:"";}
const char *AW_StatsSkillName(int i){return i>=0 && i<27?skill_name[i]:"";}
int AW_StatsSheet(aw_stats_sheet_t *s){
    int i;
    memset(s,0,sizeof(*s));
    strcpy(s->name,aw_story.name);strcpy(s->race,"Dark Elf");strcpy(s->clas,"Battlemage");strcpy(s->birth,"The Mage");
    s->level=3;s->classed=1;s->level_progress=4;s->level_total=10;
    s->current[0]=55;s->maximum[0]=60;s->current[1]=96;s->maximum[1]=120;s->current[2]=fatigue_now;s->maximum[2]=200;
    for(i=0;i<8;i++){s->base[i]=(short)(40+i);s->attributes[i]=(short)(40+i+(i==0?10:0));}
    for(i=0;i<27;i++){s->skill_base[i]=skill_base[i];s->skills[i]=skill_now[i];}
    memcpy(s->major,class_major,5);memcpy(s->minor,class_minor,5);
    return 1;
}
int AW_StatsRows(const aw_stats_sheet_t *s,int *rows){
    int n=0,i,used[27]={0};
    rows[n++]=-1;for(i=0;i<5;i++){rows[n++]=s->major[i];used[s->major[i]]=1;}
    rows[n++]=-2;for(i=0;i<5;i++){rows[n++]=s->minor[i];used[s->minor[i]]=1;}
    rows[n++]=-3;for(i=0;i<27;i++)if(!used[i])rows[n++]=i;
    return n;
}
static aw_actor_t player_actor;
aw_actor_t *AW_ActorPlayer(void){return &player_actor;}
aw_actor_t *AW_MwscriptPlayerRecord(void){return &player_actor;}
float AW_ActorStat(const aw_actor_t *a,int stat){
    assert(a==&player_actor);
    if(stat>=AWA_SKILL && stat<AWA_SKILL+27)return skill_now[stat-AWA_SKILL];
    if(stat>=AWA_ATTRIBUTE && stat<AWA_ATTRIBUTE+8)return (float)(40+stat-AWA_ATTRIBUTE);
    if(stat==AWA_MAGICKA)return 96;
    return 0;
}
float AW_ActorPassiveMagnitude(const aw_actor_t *a,int effect){(void)a;(void)effect;return 0;}
float AW_CombatPlayerFatigue(float *maximum){*maximum=200;return fatigue_now;}
float AW_DialwinEffectCostMult(void){return 0.5f;}
int AW_DialwinMadeSpellCost(const aw_spell_effect_t *e,int count){(void)e;return count*6;}
static int sneaking;
int AW_MoveSneaking(void){return sneaking;}
static eval_t hand_state,hand_goal;
eval_t *GetEdictFieldValue(edict_t *ed,char *field){
    assert(ed==&player_edict);
    if(!strcmp(field,"aw_hand_state"))return &hand_state;
    if(!strcmp(field,"aw_hand_goal"))return &hand_goal;
    return NULL;
}
void AW_BreathSettingsGet(aw_breath_settings_t *out){out->hold=20;out->suffocation=3;}

/* ---- the magic: the effect records, the spell rows, the made spell, the active effects ---- */
static int mgef_of(int effect,aw_mgef_t *out){
    static const struct {int effect;const char *name;int school;float cost;uint32_t flags;} rows[]={
        {3,"Shield",0,2,0},{10,"Levitate",0,10,0},{14,"Fire Damage",2,5,0},{17,"Drain Attribute",2,1,0},
        {40,"Chameleon",3,1,0},{42,"Sanctuary",3,1,0},{75,"Restore Health",5,5,0},{79,"Fortify Attribute",5,1,0},
        {90,"Resist Fire",5,2,0}};
    int i;
    for(i=0;i<(int)(sizeof(rows)/sizeof(rows[0]));i++)if(rows[i].effect==effect){
        memset(out,0,sizeof(*out));strcpy(out->name,rows[i].name);out->school=rows[i].school;out->base_cost=rows[i].cost;
        out->flags=rows[i].flags;return 1;
    }
    return 0;
}
int AW_ActorMagicEffect(int index,aw_mgef_t *out){return mgef_of(index,out);}
int AW_EffectKind(int effect,int *group){if(group)*group=effect==17 || effect==79?0:-1;return 0;}
int AW_EffectPerSecond(int effect){(void)effect;return 0;}   /* the cast's cost rule asks (aw_cast_rules.c) */
int AW_ActorEnchantFind(const char *id){(void)id;return AW_ACTOR_NONE;}
int AW_ActorEnchant(int row,aw_enchant_t *out){(void)row;(void)out;return 0;}
typedef struct {const char *id,*name;int type,cost;aw_spell_effect_t e[2];int n;} spell_row_t;
static const spell_row_t spell_table[]={
    /* 0 */ {"fireball","Fireball",0,15,{{14,-1,-1,AW_RANGE_TARGET,10,1,2,20}},1},
    /* 1 */ {"ancestor guardian","Ancestor Guardian",5,0,{{42,-1,-1,AW_RANGE_SELF,0,60,50,50}},1},
    /* 2 */ {"resist fire_75","Resist Fire",1,0,{{90,-1,-1,AW_RANGE_SELF,0,0,75,75}},1},
    /* 3 */ {"fortify strength","Fortify Strength",0,8,{{79,-1,0,AW_RANGE_SELF,0,30,10,10}},1},
    /* 4 */ {"swamp fever","Swamp Fever",3,0,{{17,-1,5,AW_RANGE_SELF,0,0,5,5}},1},
};
#define SPELL_ROWS ((int)(sizeof(spell_table)/sizeof(spell_table[0])))
int AW_ActorSpells(const aw_actor_t *a,int *out,int max){int i;assert(a==&player_actor);for(i=0;i<SPELL_ROWS && i<max;i++)out[i]=i;return i;}
int AW_ActorSpellInfo(int spell,int *type,char *name,int capacity,int *cost){
    if(spell<0 || spell>=SPELL_ROWS)return 0;
    *type=spell_table[spell].type;snprintf(name,(size_t)capacity,"%s",spell_table[spell].name);*cost=spell_table[spell].cost;
    return 1;
}
int AW_ActorSpellId(int spell,char *out,int capacity){
    if(spell<0 || spell>=SPELL_ROWS)return 0;
    snprintf(out,(size_t)capacity,"%s",spell_table[spell].id);return 1;
}
int AW_ActorSpellEffects(int spell,aw_spell_effect_t *out,int max){
    int i;
    if(spell<0 || spell>=SPELL_ROWS)return 0;
    for(i=0;i<spell_table[spell].n && i<max;i++)out[i]=spell_table[spell].e[i];
    return i;
}
int AW_ActorSpellFlags(int spell){(void)spell;return 0;}
static aw_made_spell_t made;
int AW_MadeSpellCount(void){return 1;}
const aw_made_spell_t *AW_MadeSpellAt(int i){return i==0?&made:NULL;}
static int selected_kind=0,selected_row=0;
int AW_CastSelected(int *kind){*kind=selected_kind;return selected_row;}
int AW_CastReady(void){return 0;}
uint32_t AW_LedgerNameHash(const char *id){
    uint32_t h=2166136261u;
    for(;*id;id++){unsigned char c=(unsigned char)*id;if(c>='A' && c<='Z')c=(unsigned char)(c+32);h=(h^c)*16777619u;}
    return h?h:1;
}
int AW_EffectsItemSource(const char *id,int row){(void)row;return AW_EFFECT_SOURCE_ITEM+1+(int)(AW_LedgerNameHash(id)%2047u);}
/* the active effects: on the player and one on someone else (left out) */
static aw_effect_info_t pool[8];static int pool_n;
int AW_EffectsNext(int *at,aw_effect_info_t *out){if(*at>=pool_n)return 0;*out=pool[(*at)++];return 1;}
float AW_EffectsMagnitude(uint32_t owner,int effect,int arg){
    int i;float m=0;(void)arg;
    for(i=0;i<pool_n;i++)if(pool[i].owner==owner && pool[i].effect==effect)m+=pool[i].magnitude;
    return m;
}
/* the named facts: the breath, the selection and the powers (aw_cast_rules.c's own packing) */
static aw_cast_keep_t keep_now;static long breath_fact;
static int fact_get(const char *id,int32_t *out){
    int32_t v[AW_CAST_KEEP_FACTS];int i;
    if(!strcmp(id,AW_BREATH_FACT)){*out=(int32_t)breath_fact;return breath_fact!=0;}
    AW_CastKeepPack(&keep_now,v);
    for(i=0;i<AW_CAST_KEEP_FACTS;i++)if(!strcmp(id,AW_CastKeepFactName(i))){*out=v[i];return v[i]!=0;}
    return 0;
}

/* ---- standing, the mark, the gems ---- */
int AW_StandingCount(void){return 2;}
const char *AW_StandingAt(int i){return i==0?"Mages Guild":i==1?"Fighters Guild":NULL;}
int AW_StandingRank(const char *f){return !strcmp(f,"Mages Guild")?2:0;}
int AW_StandingExpelled(const char *f){return !strcmp(f,"Fighters Guild");}
int AW_StandingFactionReputation(const char *f){return !strcmp(f,"Mages Guild")?10:1;}
int AW_StandingReputation(void){return 3;}
static int bounty=40;
int AW_StandingCrime(void){return bounty;}
static int stats_standing(aw_stats_sheet_t *s){
    s->standing=1;s->factions=1;strcpy(s->faction[0].name,"Mages Guild");strcpy(s->faction[0].rank,"Journeyman");return 1;
}
int AW_SpellMarkGet(aw_spellmark_t *m){
    memset(m,0,sizeof(*m));m->kind=AW_SPELLMARK_ROOM;strcpy(m->map,"balmora_guild");
    m->point[0]=12.5f;m->point[1]=-40;m->point[2]=24;m->yaw=180;return 1;
}
int AW_GemCount(void){return 1;}
int AW_GemAt(int i,char *gem,int capacity,int *creature){
    if(i)return 0;
    snprintf(gem,(size_t)capacity,"misc_soulgem_petty");*creature=3;return 1;
}
int AW_GemSoul(int i){return i==0?15:0;}
int AW_SoulGemSoulName(int row,char *out,int size){if(row!=3)return 0;snprintf(out,(size_t)size,"Mudcrab");return 1;}

/* ---- the item records and the inventory ---- */
static aw_inventory_item_t records[8];static int record_n;
static aw_inventory_item_t *record_add(const char *id,const char *name,int category,int value,float weight,float health){
    aw_inventory_item_t *r=&records[record_n++];
    memset(r,0,sizeof(*r));strcpy(r->id,id);strcpy(r->name,name);r->category=category;r->value=value;r->weight=weight;
    r->health=health;
    return r;
}
static const aw_inventory_item_t *record_of(const char *id){
    int i;
    for(i=0;i<record_n;i++)if(!strcasecmp(records[i].id,id))return &records[i];
    return NULL;
}
int AW_InventoryRead(const char *id,aw_inventory_item_t *out){
    const aw_inventory_item_t *r=record_of(id);
    if(!r)return 0;
    *out=*r;return 1;
}
int AW_InventoryEquippedItem(int slot,aw_inventory_item_t *out){
    return slot>=0 && slot<AW_INVENTORY_SLOTS && aw_state.inventory.equipped[slot][0] &&
           AW_InventoryRead(aw_state.inventory.equipped[slot],out);
}
int AW_InventoryHeldItem(int slot,aw_inventory_item_t *out);   /* no practice loadout on: what he wears */
int AW_InventoryHeldItem(int slot,aw_inventory_item_t *out){return AW_InventoryEquippedItem(slot,out);}
int AW_InventoryCarried(void (*row)(void *ctx,int state_row,const aw_inventory_item_t *it,int file_row),void *ctx){
    int i,n=0;
    for(i=0;i<aw_state.items.count;i++)if(AW_ITEM_ROW(&aw_state,i)->value>0){row(ctx,i,record_of(AW_ITEM_ID(&aw_state,i)),-1);n++;}
    return n;
}
void AW_InventoryBatchBegin(void){}
void AW_InventoryBatchEnd(void){}
float AW_InventoryLightLeft(const aw_state_t *s,const aw_inventory_item_t *item){(void)s;return item->light_time-180.0f;}
int AW_InventoryConditionPoints(float share,float health){
    if(!(share>0) || !(health>0))return 0;
    if(share>1)share=1;
    return (int)(share*health+.5f);
}
float AW_PlayerEncumbrance(float *capacity){*capacity=225;return AW_ItemsBurden(&aw_state)+2;}
static int item_weight(const char *id,float *weight){
    const aw_inventory_item_t *r=record_of(id);
    if(!r)return 0;
    *weight=r->weight;return 1;
}

/* ---- the stand-in game ---- */
static aw_ledger_stolen_t stolen_rows[2];
static void game(void){
    int i,row;aw_inventory_item_t *r;
    sv.active=1;svs.maxclients=1;svs.clients=&player_client;player_client.edict=&player_edict;
    strcpy(aw_story.name,"Tester");aw_character.valid=1;
    for(i=0;i<27;i++){skill_base[i]=(short)(5+i);skill_now[i]=(short)(5+i);}
    skill_base[10]=skill_now[10]=45;   /* Destruction */
    aw_character.progress[16]=0.25f;   /* Alchemy */
    aw_state_fact_get=fact_get;aw_stats_standing=stats_standing;
    strcpy(made.name,"Tester's Shield");made.effects=1;
    made.effect[0].effect=3;made.effect[0].skill=-1;made.effect[0].attribute=-1;made.effect[0].range=AW_RANGE_SELF;
    made.effect[0].duration=30;made.effect[0].magnitude_min=made.effect[0].magnitude_max=10;
    /* the power used at 10:30 today: ready in 20 game hours */
    keep_now.kind=AW_CAST_KEEP_SPELL;keep_now.id=AW_LedgerNameHash("fireball");
    keep_now.power[0]=AW_LedgerNameHash("ancestor guardian");keep_now.hours[0]=2*24+10.5f;
    breath_fact=AW_BreathFactValue(12.5f,20);
    /* the effects: a spell's (12 s of 30 left), a worn amulet's constant one, a potion's about to end, the disease's,
     * dbg levitate's own, and one on another actor */
    pool[0]=(aw_effect_info_t){AW_ACTOR_PLAYER_REF,79,0,3,10,12,0};
    pool[1]=(aw_effect_info_t){AW_ACTOR_PLAYER_REF,40,AW_EFFECT_NO_ARG,AW_EFFECT_SOURCE_CONSTANT+AW_SLOT_AMULET,10,AW_EFFECT_CONSTANT,1};
    pool[2]=(aw_effect_info_t){AW_ACTOR_PLAYER_REF,75,AW_EFFECT_NO_ARG,AW_EFFECT_SOURCE_ITEM,5,3,0};
    pool[3]=(aw_effect_info_t){AW_ACTOR_PLAYER_REF,17,5,4,5,AW_EFFECT_CONSTANT,2};
    pool[4]=(aw_effect_info_t){AW_ACTOR_PLAYER_REF,10,AW_EFFECT_NO_ARG,AW_EFFECT_SOURCE_DEBUG,1,AW_EFFECT_CONSTANT,1};
    pool[5]=(aw_effect_info_t){1234,14,AW_EFFECT_NO_ARG,0,20,1,0};
    pool_n=6;
    /* the records */
    record_add("iron dagger","Iron Dagger",AW_INV_WEAPON,10,3,400);
    record_add("netch_leather_cuirass","Netch Leather Cuirass",AW_INV_ARMOUR,40,8,150);
    r=record_add("amulet of shadows","Amulet of Shadows",AW_INV_CLOTHING,300,1,0);
    strcpy(r->enchantment,"shadow_en");r->enchant_kind=AW_ENCH_CONSTANT;
    r=record_add("flame_ring","Ring of Flame",AW_INV_CLOTHING,120,0.1f,0);
    strcpy(r->enchantment,"flame_en");r->enchant_kind=AW_ENCH_USED;r->charge_max=120;
    r=record_add("misc_soulgem_petty","Petty Soul Gem",AW_INV_MISC,10,0.5f,0);r->flags=AW_INV_SOUL_GEM;
    record_add("p_restore_health_s","Standard Restore Health",AW_INV_POTION,20,0.5f,0);
    r=record_add("light_com_torch_01","Torch",AW_INV_MISC,1,4,0);r->flags=AW_INV_LIGHT;r->light_time=600;
    /* the inventory: two daggers (one its own copy at 40 %, in the right hand), the cuirass worn at 80 % (a plain
     * copy), the amulet worn, the ring with half its charge, a filled gem, three potions (one stolen), the torch in
     * the left hand, 125 gold */
    aw_item_weight=item_weight;
    AW_ItemAdd(&aw_state,"iron dagger",2);AW_ItemAdd(&aw_state,"netch_leather_cuirass",1);
    AW_ItemAdd(&aw_state,"amulet of shadows",1);AW_ItemAdd(&aw_state,"flame_ring",1);
    AW_ItemAdd(&aw_state,"misc_soulgem_petty",1);AW_ItemAdd(&aw_state,"p_restore_health_s",3);
    AW_ItemAdd(&aw_state,"light_com_torch_01",1);AW_ItemAdd(&aw_state,"gold_001",125);
    row=AW_ItemIndex(&aw_state,"iron dagger");
    assert(AW_ItemInstMake(&aw_state,row,1,AW_ITEM_CONDITION,0.4f,0,7)>=0);
    strcpy(aw_state.inventory.equipped[AW_SLOT_RIGHT],"iron dagger");aw_state.inventory.equipped_serial[AW_SLOT_RIGHT]=7;
    row=AW_ItemIndex(&aw_state,"netch_leather_cuirass");AW_ItemMark(&aw_state,row,AW_ITEM_CONDITION,0.8f);
    strcpy(aw_state.inventory.equipped[AW_SLOT_CUIRASS],"netch_leather_cuirass");
    strcpy(aw_state.inventory.equipped[AW_SLOT_AMULET],"amulet of shadows");
    row=AW_ItemIndex(&aw_state,"flame_ring");AW_ItemMark(&aw_state,row,AW_ITEM_CHARGE,60);
    strcpy(aw_state.inventory.equipped[AW_SLOT_LEFT],"light_com_torch_01");
    hand_state._float=2;hand_goal._float=1;   /* the hands: up and staying up, the weapon in the right (drawn) */
    strcpy(stolen_rows[0].item,"p_restore_health_s");strcpy(stolen_rows[0].owner,"arrille");stolen_rows[0].count=1;
    aw_ledger.stolen=stolen_rows;aw_ledger.stolen_count=1;
}

/* ---- the rules ---- */
static void rules(void){
    char w[32],line[64];const char *lines[8];int n;aw_print_compare_t r;
    char was[]="stats.a.b=1\nstats.header.hour=10:00\nstats.c=x\n",now[]="stats.c=x\nstats.a.b=2\nstats.header.hour=11:00\n";
    AW_PrintKeyWord("Hand-to-hand",w,sizeof w);assert(!strcmp(w,"hand_to_hand"));
    AW_PrintKeyWord("  Tester's  Shield!",w,sizeof w);assert(!strcmp(w,"tester_s_shield"));
    AW_PrintKeyWord("--",w,sizeof w);assert(!strcmp(w,"none"));
    AW_PrintKeyWord("abcdefghij",w,5);assert(!strcmp(w,"abcd"));
    AW_PrintRule(line,sizeof line,20,0,"SKILLS");assert(!strcmp(line,"-- SKILLS ----------"));
    AW_PrintRule(line,sizeof line,12,1,NULL);assert(!strcmp(line,"============"));
    AW_PrintRule(line,sizeof line,3,0,NULL);assert(strlen(line)==8);   /* at least 8 */
    AW_PrintRule(line,10,40,0,NULL);assert(strlen(line)==9);
    assert(AW_PrintTolerance("stats.header.hour=1")==AW_PRINT_LEFT_OUT && AW_PrintTolerance("inv.header.save")==AW_PRINT_LEFT_OUT);
    assert(AW_PrintTolerance("inv.header.x=3")==4 && AW_PrintTolerance("stats.vitals.fatigue.current")==5);
    assert(AW_PrintTolerance("stats.vitals.health.current")==0 && AW_PrintTolerance("stats.header.xx")==0);
    assert(AW_PrintTolerance("stats.effects.spell_fortify.left")==5 && AW_PrintTolerance("stats.effects.left")==0);
    assert(AW_PrintTolerance("stats.effects.debug_levitate.left")==AW_PRINT_LEFT_OUT);
    assert(AW_PrintTolerance("stats.skills.alchemy.base")==0 && AW_PrintTolerance("stats.spells.fireball.chance")==2);
    assert(AW_PrintMayEnd("stats.effects.potion_x.left",3) && !AW_PrintMayEnd("stats.effects.potion_x.left",5.5f));
    assert(!AW_PrintMayEnd("stats.effects.potion_x.left",-1) && !AW_PrintMayEnd("stats.skills.a.left",1));
    n=AW_PrintIndex(was,(long)strlen(was),lines,8);assert(n==3 && !strcmp(lines[0],"stats.a.b=1"));
    assert(!strcmp(AW_PrintFind(lines,n,"stats.c"),"x") && !AW_PrintFind(lines,n,"stats.a") && !AW_PrintFind(lines,n,"stats.d"));
    {
        const char *b[8];int m=AW_PrintIndex(now,(long)strlen(now),b,8);
        assert(AW_PrintCompare(lines,n,b,m,NULL,NULL,&r)==1 && r.same==1 && r.left_out==1 && r.differ==1);
    }
    {
        char few[]="a=1\nb=2\n";const char *one[1];
        assert(AW_PrintIndex(few,(long)strlen(few),one,1)==-1);
    }
}

static int shown(const char *what){return what && !strcmp(what,"show");}
int main(int argc,char **argv){
    char *mark_text;
    rules();
    game();
    AW_PrintStatsInit();
    assert(command_count==2);

    /* ---- dbg printstats ---- */
    run_command("aw_printstats",NULL);
    if(argc>1 && shown(argv[1]))printf("%s\n----- key lines -----\n%s\n",printed,logged);
    need(printed,"========================================\n");
    need(printed,"dbg printstats in AmiWind v");
    need(printed,"Name Tester Race Dark Elf Class Battlemage Level 3");
    need(printed,"Date 18 Last Seed, 3E 427 hour 14:30");
    need(printed,"Place CELL -2,-9 Bitter Coast Region map seyda exterior local -100 200 64 original -14400 -72900 256 "
                 "facing 90.0 tilt -5.0");
    need(printed,"Save Quicksave");
    in_order(printed,"-- CHARACTER ---","-- ATTRIBUTES ---");in_order(printed,"-- ATTRIBUTES ---","-- SKILLS ---");
    in_order(printed,"-- SKILLS ---","-- HEALTH MAGICKA FATIGUE ---");
    in_order(printed,"-- HEALTH MAGICKA FATIGUE ---","-- STANCE ---");in_order(printed,"-- STANCE ---","-- ACTIVE EFFECTS ---");
    in_order(printed,"-- ACTIVE EFFECTS ---","-- DISEASES AND CURSES ---");
    in_order(printed,"-- DISEASES AND CURSES ---","-- KNOWN SPELLS ---");in_order(printed,"-- KNOWN SPELLS ---","-- POWERS ---");
    in_order(printed,"-- POWERS ---","-- ABILITIES ---");in_order(printed,"-- ABILITIES ---","-- FACTIONS ---");
    in_order(printed,"-- FACTIONS ---","-- CRIME ---");in_order(printed,"-- CRIME ---","-- MARK ---");
    in_order(printed,"-- MARK ---","-- WEREWOLF AND VAMPIRE ---");
    in_order(printed," Major skills","  Destruction  ");in_order(printed," Minor skills"," Misc skills");
    need(printed,"  Fortify Attribute Strength 10 pts from spell Fortify Strength (fortify strength), duration 30 s, run 18.0 s, left 12 s");
    need(printed,"  Chameleon 10 pts from worn Amulet of Shadows (amulet of shadows), constant");
    need(printed,"  Restore Health 5 pts from potion a potion or an ingredient (the pool keeps no record id), left 3 s\n");
    need(logged,"stats.effects.potion_restore_health.left=3.0\n");
    lacks(printed,"Fire Damage 20 pts");   /* another actor's effect */
    need(printed,"  Drain Attribute Endurance 5 pts from disease Swamp Fever (swamp fever), constant");
    need(printed,"Levitate 1 pts from debug dbg levitate, constant");
    need(printed,"  Fireball (fireball) spell cost 15 chance ");need(printed," SELECTED\n    1 Fire Damage on Target 2 to 20 pts for 1 s in 10 ft");
    need(printed,"  Tester's Shield (made spell 1) made spell cost 6 chance ");
    need(printed,"  Ancestor Guardian (ancestor guardian) power cost 0 used today ready in 20.00 h");
    need(printed,"  Resist Fire (resist fire_75) ability");
    need(printed,"  Swamp Fever (swamp fever) disease");
    need(printed,"  Mages Guild, rank 2 Journeyman reputation 10\n");need(printed,"  Fighters Guild, rank 0 reputation 1 EXPELLED\n");
    need(printed,"  Fortify Strength (fortify strength) spell cost 8 chance ");lacks(printed," -\n");
    need(logged,"stats.factions.mages_guild.expelled=-\n");need(logged,"stats.spells.fortify_strength.selected=-\n");
    assert(AW_PrintTolerance("stats.stance.light_left")==10 && AW_PrintTolerance("inv.hand.left_hand.light_left")==10);
    need(logged,"stats.stance.light_left=420\n");
    need(printed,"  Bounty 40");need(printed,"  Stolen: p_restore_health_s x 1 from arrille carried 3");
    need(printed,"  Mark in balmora_guild, room at 12.5 -40.0 24.0 facing 180.0 tilt 0.0");
    need(printed,"  Hands weapon magic put away");need(printed,"  Breath 12.5 s left");
    need(printed,"  Sneaking no levitating no, dbg levitate on swimming no under water no\n");
    need(logged,"stats.stance.debug_levitate=dbg levitate on\n");
    need(printed,"dbg printstats: ");
    /* the key lines: into the log, one fact each, the section as the prefix */
    need(logged,"stats.header.command=dbg printstats\n");need(logged,"stats.header.save=Quicksave\n");
    need(logged,"stats.header.x=-100\n");need(logged,"stats.header.hour=14:30\n");
    need(logged,"stats.skills.alchemy.base=21\n");need(logged,"stats.skills.alchemy.progress=0.250\n");
    need(logged,"stats.skills.destruction.group=major\n");need(logged,"stats.skills.alchemy.group=minor\n");
    need(logged,"stats.attributes.strength.current=50\n");need(logged,"stats.vitals.fatigue.current=180.0\n");
    need(logged,"stats.spells.fireball.selected=SELECTED\n");need(logged,"stats.spells.made_1.selected=-\n");
    need(logged,"stats.spells.fireball.e1.area=10 ft\n");
    need(logged,"stats.effects.spell_fortify_attribute_strength_fortify_strength.left=12.0\n");
    need(logged,"stats.effects.disease_drain_attribute_endurance_swamp_fever.id=swamp fever\n");
    need(logged,"stats.effects.debug_levitate_dbg_levitate.source=debug\n");
    need(logged,"stats.diseases.swamp_fever.kind=disease\n");
    need(logged,"stats.powers.ancestor_guardian.ready=used today\n");
    need(logged,"stats.factions.fighters_guild.expelled=EXPELLED\n");need(logged,"stats.crime.bounty.value=40\n");
    need(logged,"stats.mark.map=balmora_guild\n");need(logged,"stats.stance.breath=12.5\n");
    need(logged,"stats.were.vampire.vampire=no\n");
    lacks(logged,"stats.effects.spell_fire_damage");   /* another actor's effect */
    lacks(printed,"stats.skills.");   /* the key lines are not on the console */
    /* keys: the key lines on the console instead */
    run_command("aw_printstats","keys");
    need(printed,"stats.skills.alchemy.base=21\n");lacks(printed,"-- SKILLS ---");lacks(logged,"stats.");
    /* the words */
    run_command("aw_printstats","compare");need(printed,"dbg printstats compare: no mark; dbg printstats mark first");
    run_command("aw_printstats","everything");need(printed,"Usage: dbg printstats [keys|mark|compare|clear]");
    run_command("aw_printinventory","clear");need(printed,"dbg printinventory clear: no mark was kept");

    /* ---- mark and compare: what a save and its load change by themselves stays equal ---- */
    run_command("aw_printstats","mark");need(printed,"dbg printstats mark: ");need(printed," lines kept (");
    if(argc>1 && shown(argv[1]))printf("%s",strstr(printed,"dbg printstats mark: "));
    need(printed,"-- SKILLS ---");
    mark_text=strdup(logged);
    hour_now=14.6f;strcpy(save_label,"run-7");place_x=-98;fatigue_now=184;   /* six game minutes: a few seconds */
    pool[0].left=9.5f;
    memmove(&pool[2],&pool[3],sizeof(pool[0])*3);pool_n=5;   /* the potion's effect ran out (3 s were left) */
    memmove(&pool[3],&pool[4],sizeof(pool[0]));pool_n=4;      /* dbg levitate's own effect: never saved */
    run_command("aw_printstats","compare");
    need(printed,"dbg printstats compare: equal (");lacks(printed,"differs:");lacks(printed,"gone:");
    lacks(printed,"-- SKILLS ---");
    /* left out: the hour, the save, dbg levitate's 5 effect lines and its stance line; ran out: the potion's 5 */
    need(printed,"; 8 left out by design: the hour, the save, dbg levitate; 5 lines of effects that ran out)");
    /* ... and what it must keep is named */
    skill_base[16]=22;selected_kind=1;selected_row=0;bounty=0;
    run_command("aw_printstats","compare");
    need(printed," differs: stats.skills.alchemy.base: was 21, now 22\n");
    need(printed," differs: stats.spells.fireball.selected: was SELECTED, now -\n");
    need(printed," differs: stats.spells.made_1.selected: was -, now SELECTED\n");
    need(printed," differs: stats.crime.bounty.value: was 40, now 0\n");
    need(printed,"dbg printstats compare: 4 of ");need(printed," lines differ\n");
    run_command("aw_printstats","clear");need(printed,"dbg printstats clear: the mark is given back");
    free(mark_text);

    /* ---- dbg printinventory ---- */
    run_command("aw_printinventory",NULL);
    if(argc>1 && shown(argv[1]))printf("%s\n----- key lines -----\n%s\n",printed,logged);
    need(printed,"dbg printinventory in AmiWind v");
    in_order(printed,"-- WORN ---","-- IN HAND ---");in_order(printed,"-- IN HAND ---","-- CARRIED ---");
    in_order(printed,"-- CARRIED ---","-- GOLD ---");in_order(printed,"-- GOLD ---","-- TOTALS ---");
    need(printed,"  Cuirass        Netch Leather Cuirass (netch_leather_cuirass) condition 120/150");
    need(printed,"  Amulet         Amulet of Shadows (amulet of shadows)");
    need(printed,"  Right hand     Iron Dagger (iron dagger) condition 160/400 readied");
    need(printed,"  Left hand      Torch (light_com_torch_01) light 420 s left");
    need(printed,"  Readied weapon");
    need(printed,"  Iron Dagger (iron dagger) x 2, weapon value 10 weight 3.00");
    need(printed,"    plain copies 1 condition 400/400");
    need(printed,"    copy 7 x 1 condition 160/400 worn on Right hand, readied");
    need(printed,"    worn on Cuirass (a plain copy)");
    need(printed,"  Ring of Flame (flame_ring) x 1, clothing value 120 weight 0.10 enchantment flame_en cast when used");
    need(printed,"charge 60/120");
    need(printed,"    filled 1 soul Mudcrab value 15");
    need(printed,"  Standard Restore Health (p_restore_health_s) x 3, potion");need(printed,"    stolen from arrille x 1");
    need(printed,"  Gold 125");
    /* 2 x 3 + 8 + 1 + 0.1 + 0.5 + 3 x 0.5 + 4 = 21.1 (gold weighs nothing); the encumbrance 2 more here */
    need(printed,"  Weight 23.1 / 225 (items alone 21.1)\n");need(printed,"  Value 551 in 7 kinds, 10 copies");
    need(logged,"inv.carried.iron_dagger.copy7.condition=160/400\n");need(logged,"inv.carried.iron_dagger.copy7.worn=Right hand\n");
    need(logged,"inv.worn.cuirass.condition=120/150\n");need(logged,"inv.hand.right_hand.readied=readied\n");
    need(logged,"inv.carried.flame_ring.plain.charge=60/120\n");need(logged,"inv.carried.misc_soulgem_petty.soul1.soul=Mudcrab\n");
    need(logged,"inv.carried.p_restore_health_s.stolen1.owner=arrille\n");need(logged,"inv.gold.gold.count=125\n");
    need(logged,"inv.totals.value.kinds=7\n");lacks(logged,"inv.carried.gold_001");
    /* a copy's condition after a save and its load is the same copy's, never a new one */
    run_command("aw_printinventory","mark");
    if(argc>1 && shown(argv[1]))printf("%s",strstr(printed,"dbg printinventory mark: "));
    run_command("aw_printinventory","compare");need(printed,"dbg printinventory compare: equal (");
    if(argc>1 && shown(argv[1]))printf("%s",printed);
    assert(AW_ItemInstSet(&aw_state,AW_ItemInstFind(&aw_state,7),AW_ITEM_CONDITION,1.0f)==1);
    aw_ledger.stolen_count=0;   /* the stolen mark lost */
    run_command("aw_printinventory","compare");
    need(printed," differs: inv.carried.iron_dagger.copy7.condition: was 160/400, now 400/400\n");
    need(printed," gone: inv.carried.p_restore_health_s.stolen1.owner=arrille\n");
    need(printed," differs: inv.hand.right_hand.condition: was 160/400, now 400/400\n");
    run_command("aw_printinventory","clear");

    /* no game: refused */
    sv.active=0;run_command("aw_printstats",NULL);need(printed,"dbg printstats: start a game first");
    printf("aga_printstats_test: ok\n");
    return 0;
}
