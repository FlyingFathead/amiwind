/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_soulgem.c: soul gems, the engine glue (aw_soulgem.h; docs/GAME_FORMULAS.md "Enchanting, alchemy, repair and soul
 * gems", docs/MAGIC_EFFECTS.md Soultrap).
 *
 * Which way each piece follows: the rules are the original's as OpenMW 0.53 reads them (actors.cpp soulTrap at the
 * death, spelleffects.cpp's invalid target, misc.cpp's filled value); the lines, settings and sounds are the game's own
 * (its GMSTs and SOUN records, id1/enchant/settings.txt). AmiWind's own: a filled gem is a copy of the gem's item plus an
 * entry of the filled-gem list (aw_actorstate.c), so the inventory keeps one row per kind of gem and its information box
 * lists the souls of its filled copies (the original shows each filled gem as a row of its own, "Common Soul Gem
 * (Mudcrab)"); the trap's "VFX_Soul_Trap" look is the looks table's soul trap look (tools/prepare_magic.py reads that
 * static; aw_magic.c AW_MagicSoulTrapLook plays it at the creature; none when the masters lack it); a Soultrap cast by
 * someone other than the player fills nothing (no one else carries filled gems here).
 *
 * Cost (the budget sheet): resident about 1.2 KB (the settings, lines and sound paths, read at the first use from the
 * 1.5 KB settings file and kept); per creature death one look at the effect pool (96 entries at most, in memory), and under a
 * Soultrap one pass over the carried kinds (aw_inventory.c AW_InventoryCarried: the records in memory, or one pass over
 * the item file), one sound and the soul trap's look (one of the looks' slots for its length, nothing resident); per
 * opened information box of a soul gem one read of each soul's record text; a filled
 * gem's use: the box, then the recharge list's rows on the heap while it is open (48 x 152 bytes, about 7 KB, one pass
 * over the carried kinds) and freed when it closes; per frame one flag test (AW_SoulGemTick); no draw of its own (the
 * message box and the list box draw). */
#include <stdlib.h>
#include <string.h>
#include "quakedef.h"
#include "aw_soulgem.h"
#include "aw_effects.h"
#include "aw_inventory.h"
#include "aw_iteminfo.h"
#include "aw_msgbox.h"
#include "aw_actors.h"
#include "aw_cast.h"
#include "aw_combat.h"
#include "aw_dial.h"           /* AW_DialEnchantSelfOpen: the self-enchant page */
#include "aw_levelup.h"
#include "aw_listbox.h"
#include "aw_roll.h"
#include "aw_statswin.h"
#include "aw_tryalloc.h"

#define SETTINGS_FILE "enchant/settings.txt"
#define SOUND_ENTITY (MAX_EDICTS+513)   /* a sound of no edict, apart from the locks' (aw_security.c MAX_EDICTS + 512) */
#define SOUND_CHANNEL 6
#define GEMS_SEEN 16                    /* kinds of soul gem looked at in one trap (the game has six) */
#define SOUL_LINES 12                   /* filled copies listed in the information box; the rest counted */
#define SKILL_ENCHANT 9                 /* the original's skill order (Block .. Hand-to-hand) */
#define USE_RECHARGE 0                  /* the Enchant skill's uses (SKDT): 0 recharge, 1 use, 2 create, 3 cast on strike */
enum {T_SOULTRAP,T_INVALID,T_SOUL,T_VALUE,T_COMBAT,T_EMPTY,T_USED_UP,T_ASK,T_RECHARGE,T_MAKE,T_CHARGES,T_WITH_SOULS,
      T_CREATE,T_FAILED,T_DONE,T_TOO_MANY,T_ONE_TYPE,T_SELECT_ITEM,T_MAGIC_EFFECTS,T_CANCEL,T_OK,T_DELETE,T_COUNT};
static const char *const text_keys[T_COUNT]={"sSoultrapSuccess","sMagicInvalidTarget","sSoulGem","sValue",
    "sInventoryMessage5","sNotifyMessage32","sNotifyMessage51","sDoYouWantTo","sRechargeEnchantment","sMakeEnchantment",
    "sCharges","sSoulGemsWithSouls","sCreate","sNotifyMessage34","sEnchantmentMenu12",
    /* ENCHANT-WINDOW-73: the Enchanting window's (OpenMW spellcreationdialog.cpp onAvailableEffectClicked: the eighth
     * effect, the same effect twice; enchantingdialog.cpp: the item picker's title; the effect list's head; its buttons) */
    "sNotifyMessage28","sOnetypeEffectMessage","sEnchantItems","sMagicEffects","sCancel","sOK","sDelete"};
/* the words when an image has no line of its own (an older image): the masters', and for the Enchanting window's new
 * ones (ENCHANT-WINDOW-73) plain words of ours until the image carries the game's */
static const char *const text_fallback[T_COUNT]={"Your have trapped a soul","Your spell did not get a target.","Soul",
    "Value","You cannot use soul gems during battle.","Only soul gems with a soul can be put in the soul gem slot.",
    "The %s has been used up.","Do you want to ","Recharge Enchanted Item ","Make an Enchanted Item ","Charge:",
    "Soul Gems with Souls","Create","The enchantment failed and your gem is destroyed.",
    "You have successfully created an enchanted item","No more effects can be added.",
    "This effect is already on the list.","Select Item","Magic Effects","Cancel","OK","Delete"};
enum {S_SOUL_TRAP=AW_SOULGEM_SOUND_SOUL_TRAP,S_SUCCESS=AW_SOULGEM_SOUND_SUCCESS,S_FAIL=AW_SOULGEM_SOUND_FAIL,
      S_CLICK=AW_SOULGEM_SOUND_CLICK,S_COUNT=AW_SOULGEM_SOUNDS};
static const char *const sound_keys[S_COUNT]={"soul_trap","enchant_success","enchant_fail","menu_click"};
static struct {
    int loaded;aw_soulgem_settings_t set;char text[T_COUNT][80],sound[S_COUNT][32];
} data;
static unsigned long traps,no_gem,invalid,other_casters,looks;   /* looks: the soul trap's look shown (ENCHANTING-61) */
static unsigned long gem_uses,refused_combat,refused_empty,recharges,recharged,gems_used_up;
static int last_roll=-1;static float last_chance,last_before,last_after;   /* the last recharge, for the readout */

/* ---- the settings file, read once ---- */
static void load(void){
    FILE *f=NULL;char line[200];int i;
    if(data.loaded)return;
    data.loaded=1;AW_SoulGemDefaults(&data.set);
    for(i=0;i<T_COUNT;i++)snprintf(data.text[i],sizeof(data.text[i]),"%s",text_fallback[i]);
    if(COM_FOpenFile(SETTINGS_FILE,&f)<0 || !f)return;
    if(!fgets(line,sizeof(line),f) || strncmp(line,"AWEN1",5)){fclose(f);return;}
    while(fgets(line,sizeof(line),f)){
        char name[64],rest[160];float v;
        line[strcspn(line,"\r\n")]=0;
        if(Q_sscanf(line,"set %63s %f",name,&v)==2){AW_SoulGemSetting(&data.set,name,v);continue;}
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
static void say(int which){load();AW_MsgBoxShow(data.text[which],NULL,0);}   /* OpenMW messageBox: the timed box */
/* the game's sound at ORIGIN (OpenMW playSound3D there); the player's own when there is no place */
static void sound_at(int which,const float *origin){
    sfx_t *s;vec3_t at;
    load();
    if(!data.sound[which][0])return;
    if(!origin){S_LocalSound(data.sound[which]);return;}
    if(!(s=S_PrecacheSound(data.sound[which])))return;
    VectorCopy(origin,at);
    S_StartSound(SOUND_ENTITY,SOUND_CHANNEL,s,at,1,1);
}
static int same(const char *a,const char *b){
    for(;*a && *b;a++,b++){
        int x=(unsigned char)*a,y=(unsigned char)*b;
        if(x>='A' && x<='Z')x+=32;
        if(y>='A' && y<='Z')y+=32;
        if(x!=y)return 0;
    }
    return !*a && !*b;
}
/* the filled copies of the gem item ID (the filled-gem list's entries of that id, any case) */
static int filled_of(const char *id){
    int i,n=0,row;char gem[40];
    for(i=0;i<AW_GemCount();i++)if(AW_GemAt(i,gem,sizeof(gem),&row) && same(gem,id))n++;
    return n;
}

/* ---- the invalid target ---- */
int AW_SoulGemTrapInvalid(const aw_actor_t *target,int by_player){
    aw_actor_base_t b;
    if(target && target->kind==1 && AW_ActorBase(target->base,&b) && b.soul>0)return 0;
    invalid++;
    if(by_player)say(T_INVALID);
    return 1;
}

/* ---- the trap at the death ---- */
typedef struct {aw_soulgem_slot_t slot[GEMS_SEEN];char id[GEMS_SEEN][40];int n;} carried_t;
static void carried_row(void *ctx,int state_row,const aw_inventory_item_t *it,int file_row){
    carried_t *c=(carried_t *)ctx;long count;int empty;
    (void)state_row;(void)file_row;
    if(!it || c->n>=GEMS_SEEN || it->category!=AW_INV_MISC || !AW_SoulGemIs(it->id) || strlen(it->id)>=sizeof(c->id[0]))return;
    count=(long)AW_StateGet(&aw_state,AW_ITEM,it->id);
    empty=(int)(count-filled_of(it->id));
    if(empty<1)return;
    c->slot[c->n].value=it->value;c->slot[c->n].empty=empty;
    strcpy(c->id[c->n],it->id);c->n++;
}
int AW_SoulGemTrap(const aw_actor_t *a,const float *origin){
    uint32_t casters[8];int i,n,k,tried=0;aw_actor_base_t b;carried_t c;
    if(!a || a->kind!=1 || a->reference==AW_ACTOR_PLAYER_REF || !AW_ActorBase(a->base,&b) || b.soul<1)return 0;
    if(AW_EffectsMagnitude(a->reference,AW_EFFECT_SOULTRAP,AW_EFFECT_NO_ARG)<=0)return 0;
    n=AW_EffectsTrapCasters(a->reference,casters,8);
    load();
    for(i=0;i<n;i++){
        if(casters[i]!=AW_ACTOR_PLAYER_REF){other_casters++;continue;}
        tried=1;memset(&c,0,sizeof(c));
        if(AW_InventoryCarried(carried_row,&c)<0)continue;
        if((k=AW_SoulGemPick(c.slot,c.n,(int)b.soul,data.set.soulgem_mult))<0)continue;
        if(AW_GemAdd(c.id[k],(int)a->base)<0)continue;
        traps++;
        Con_DPrintf("Soultrap: the soul (%d) went into a %s\n",(int)b.soul,c.id[k]);
        say(T_SOULTRAP);
        sound_at(S_SOUL_TRAP,origin);
        /* the static VFX_Soul_Trap's look at the creature (actors.cpp 219-223; aw_magic.c: none when the masters have
         * no such static, the sound alone, as OpenMW's if (fx)) */
        if(origin && AW_MagicSoulTrapLook(origin))looks++;
        return 1;
    }
    if(tried){no_gem++;Con_DPrintf("Soultrap: no empty soul gem holds a soul of %d\n",(int)b.soul);}
    return 0;
}
void AW_SoulGemCounts(unsigned long out[4]){out[0]=traps;out[1]=no_gem;out[2]=invalid;out[3]=other_casters;}

/* ---- what a soul gem shows ---- */
int AW_SoulGemSoulName(int row,char *out,int size){
    aw_actor_base_t b;char id[64];char *text;unsigned long n=0;const char *p,*q;
    if(!out || size<1)return 0;
    out[0]=0;
    if(!AW_ActorBase(row,&b) || !AW_ActorString((int)b.id,id,sizeof(id)))return 0;
    snprintf(out,(size_t)size,"%s",id);
    if((text=AW_ActorsBaseText(id,&n))!=NULL){
        /* the record's name, as its entity text carries it: "netname" "Mudcrab" */
        if((p=strstr(text,"\"netname\""))!=NULL && (p=strchr(p+9,'"'))!=NULL && (q=strchr(p+1,'"'))!=NULL && q>p+1){
            int len=(int)(q-p-1);
            if(len>size-1)len=size-1;
            memcpy(out,p+1,(size_t)len);out[len]=0;
        }
        free(text);
    }
    return 1;
}
static void put(char *out,int size,const char *line){
    size_t at=strlen(out),len=strlen(line);
    if(at+len+1>(size_t)size)return;
    memcpy(out+at,line,len+1);
}
static int soul_lines(const aw_inventory_item_t *it,char *out,int size){
    int i,n=0,shown=0,row;long count;char gem[40],name[48],line[160];aw_actor_base_t b;
    if(!it || !out || size<1 || !AW_SoulGemIs(it->id))return 0;
    load();
    out[0]=0;
    for(i=0;i<AW_GemCount();i++){
        int soul;
        if(!AW_GemAt(i,gem,sizeof(gem),&row) || !same(gem,it->id))continue;
        n++;
        if(shown>=SOUL_LINES)continue;
        soul=AW_ActorBase(row,&b)?(int)b.soul:0;
        if(!AW_SoulGemSoulName(row,name,sizeof(name)))snprintf(name,sizeof(name),"?");
        /* OpenMW tooltips.cpp getSoulString: the creature's name; misc.cpp getValue: the gem's value times the soul */
        snprintf(line,sizeof(line),"%.32s: %.47s (%d), %.32s %ld\n",data.text[T_SOUL],name,soul,data.text[T_VALUE],
                 AW_SoulGemValue(it->value,soul));
        put(out,size,line);shown++;
    }
    if(n>shown){snprintf(line,sizeof(line),"(%d more)\n",n-shown);put(out,size,line);}
    count=(long)AW_StateGet(&aw_state,AW_ITEM,it->id);
    if(count-n>0){snprintf(line,sizeof(line),"Empty: %ld\n",count-n);put(out,size,line);}   /* AmiWind's own line */
    return n>0 || count>0;
}

/* ---- using a filled gem: the choice and the recharge ----
 * OpenMW 0.53 mwworld/actionsoulgem.cpp (in a fight: sInventoryMessage5; a gem without a soul: sNotifyMessage32; else
 * the soul gem dialog), mwgui/soulgemdialog.cpp (sDoYouWantTo with two buttons: sRechargeEnchantment, sMake Enchantment;
 * "Menu Click" on the button, mwinput/mousemanager.cpp), mwgui/recharge.cpp (the items: enchanted, a charge recorded
 * below the maximum; "#{sCharges} <soul>"), mwmechanics/recharge.cpp rechargeItem (the roll, the charge, "Enchant
 * Success" / "Enchant Fail", the Enchant skill's recharge use, the gem taken, sNotifyMessage51 when that gem is used up,
 * Azura's Star kept, emptied). AmiWind's own: one inventory row per kind of gem (the original: one per gem and soul), so
 * a kind with several souls asks which (sSoulGemsWithSouls, the original's gem picker's title); the recharge window is a
 * list box, opened again after each recharge while that gem and soul are left (the original's window stays open). */
#define RECHARGE_ROWS 48
#define RECHARGE_LABEL 80
typedef struct {char id[64];float charge,maximum;char label[RECHARGE_LABEL];} recharge_row_t;
static char use_pending[40];                       /* the inventory window's Use: the gem, once the window has closed */
static int choice_open,choice_creature;static char choice_gem[40];   /* the shown choice box's gem and soul */
static recharge_row_t *recharge_rows;static int recharge_count,recharge_creature;
static char recharge_gem[40],recharge_title[160];
typedef struct {char gem[40];int creature;char label[96];} pick_row_t;
static pick_row_t *pick_rows;static int pick_count;static char pick_title[80];

/* "Menu Click" only while the menus' click sound is on (aw_ui.c aw_menu_click_sound, UI-CLICK-SOUND-TOGGLE-73); the
 * dialogue window's topics and answers click through here too (AW_SoulGemPlay) */
int AW_UIClickSound(void);
static void ui_sound(int which){
    if(which==S_CLICK && !AW_UIClickSound())return;
    load();if(data.sound[which][0])S_LocalSound(data.sound[which]);
}
/* the entry of the filled-gem list for GEM (any case) with the soul of CREATURE (-1: any): its index, -1 none */
static int entry_of(const char *gem,int creature){
    int i,row;char id[40];
    for(i=0;i<AW_GemCount();i++)
        if(AW_GemAt(i,id,sizeof(id),&row) && same(id,gem) && (creature<0 || row==creature))return i;
    return -1;
}
static void gem_name(const char *id,char *out,int size){
    aw_inventory_item_t it;const char *s=AW_InventoryRead(id,&it) && it.name[0]?it.name:id;size_t n=strlen(s);
    if(size<=0)return;
    if(n>(size_t)size-1)n=(size_t)size-1;          /* cut to OUT (a copy, not a format: the name may be longer) */
    memcpy(out,s,n);out[n]=0;
}
/* the game's line with the gem's NAME in place of its %s (the line is the data's: never used as a format) */
static void say_used_up(const char *name){
    char out[256];const char *t=data.text[T_USED_UP],*at=strstr(t,"%s");
    if(at)snprintf(out,sizeof(out),"%.*s%.64s%.40s",(int)(at-t),t,name,at+2);
    else snprintf(out,sizeof(out),"%s",t);
    AW_MsgBoxShow(out,NULL,0);
}
static void player_stats(float *enchant,float *intelligence,float *luck){
    aw_actor_t *p=AW_MwscriptPlayerRecord();
    if(p){*enchant=AW_ActorStat(p,AWA_SKILL+SKILL_ENCHANT);*intelligence=AW_ActorStat(p,AWA_ATTRIBUTE+1);
          *luck=AW_ActorStat(p,AWA_ATTRIBUTE+7);return;}
    {aw_stats_sheet_t s;memset(&s,0,sizeof(s));AW_StatsSheet(&s);
     *enchant=s.skills[SKILL_ENCHANT];*intelligence=s.attributes[1];*luck=s.attributes[7];}
}
static float fatigue_term(void){
    float maximum=0,current=AW_CombatPlayerFatigue(&maximum);
    return AW_SoulGemFatigueTerm(&data.set,current,maximum);
}
/* the gem and its soul are spent: the entry and the copy go; Azura's Star stays, empty (OpenMW re-adds it) */
static void spend_gem(int entry,const char *gem){
    AW_GemRemove(entry);
    if(same(gem,"misc_soulgem_azura"))return;
    AW_TX_CAUSE(("a soul gem spent with its soul (OpenMW recharge.cpp, enchanting.cpp)"));   /* dbg transactionlog */
    AW_ItemAdd(&aw_state,gem,-1);
    AW_TX_CAUSE_END();
}

/* the recharge list of GEM with the soul of CREATURE */
static const char *recharge_label(void *ctx,int row){
    (void)ctx;return recharge_rows && row>=0 && row<recharge_count?recharge_rows[row].label:"";
}
static void recharge_closed(void *ctx){(void)ctx;free(recharge_rows);recharge_rows=NULL;recharge_count=0;}
static void recharge_row(void *ctx,int state_row,const aw_inventory_item_t *it,int file_row){
    recharge_row_t *x;float charge;
    (void)ctx;(void)state_row;(void)file_row;
    if(!it || recharge_count>=RECHARGE_ROWS || (it->enchant_kind!=AW_ENCH_USED && it->enchant_kind!=AW_ENCH_STRIKES) ||
       !(it->charge_max>0) || !it->enchantment[0] || strlen(it->id)>=sizeof(x->id))return;
    if(!((charge=AW_MagicCharge(&aw_state,it))<it->charge_max))return;   /* full: nothing to recharge */
    x=&recharge_rows[recharge_count++];
    strcpy(x->id,it->id);x->charge=charge;x->maximum=it->charge_max;
    snprintf(x->label,RECHARGE_LABEL,"%.48s\t%d/%d",it->name[0]?it->name:it->id,(int)charge,(int)it->charge_max);
}
static void recharge_chosen(void *ctx,int row);
static int recharge_open(const char *gem,int creature){
    aw_listbox_spec_t s;int e,row;char soul[48],name[64],id[40];
    load();
    if(AW_ListBoxActive())return 1;
    if((e=entry_of(gem,creature))<0 || !AW_GemAt(e,id,sizeof(id),&row)){say(T_EMPTY);return 0;}
    recharge_closed(NULL);
    if(!(recharge_rows=(recharge_row_t *)AW_TryCalloc(RECHARGE_ROWS,sizeof(*recharge_rows))))return 0;
    snprintf(recharge_gem,sizeof(recharge_gem),"%s",id);recharge_creature=row;
    AW_InventoryCarried(recharge_row,NULL);
    if(!recharge_count){snprintf(recharge_rows[0].label,RECHARGE_LABEL,"Nothing to recharge.");recharge_count=1;}   /* AmiWind's words */
    if(!AW_SoulGemSoulName(row,soul,sizeof(soul)))snprintf(soul,sizeof(soul),"?");
    gem_name(id,name,sizeof(name));
    snprintf(recharge_title,sizeof(recharge_title),"%.32s- %.40s (%.32s)  %.16s %d",data.text[T_RECHARGE],name,soul,
             data.text[T_CHARGES],AW_GemSoul(e));
    memset(&s,0,sizeof(s));
    s.title=recharge_title;s.count=recharge_count;s.label=recharge_label;s.chosen=recharge_chosen;s.closed=recharge_closed;
    if(!AW_ListBoxOpen(&s)){recharge_closed(NULL);return 0;}
    return 1;
}
/* INVISIBILITY-NEVER-BROKEN-75 (aw_cast.c break_invisibility sets it; NULL, as in a fixture: nothing ends) */
void (*aw_soulgem_invisibility_break)(struct edict_s *actor,const char *cause);
static void recharge_chosen(void *ctx,int row){
    aw_inventory_item_t it;int e,r;float enchant,intelligence,luck,chance,before,after;char gem[40],name[64];
    (void)ctx;
    if(!recharge_rows || row<0 || row>=recharge_count || !recharge_rows[row].id[0])return;
    snprintf(gem,sizeof(gem),"%s",recharge_gem);
    if((e=entry_of(gem,recharge_creature))<0 || !AW_InventoryRead(recharge_rows[row].id,&it))return;
    /* INVISIBILITY-NEVER-BROKEN-75: a recharge try ends the player's Invisibility (recharge.cpp 47) */
    if(aw_soulgem_invisibility_break)aw_soulgem_invisibility_break(NULL,"a recharge try");
    player_stats(&enchant,&intelligence,&luck);
    chance=AW_SoulGemRechargeChance(enchant,intelligence,luck,fatigue_term());
    r=AW_Roll(100);recharges++;
    before=AW_MagicCharge(&aw_state,&it);
    after=AW_SoulGemRecharged(before,it.charge_max,AW_GemSoul(e),r,chance);
    last_roll=r;last_chance=chance;last_before=before;last_after=after;
    if(after>=0){AW_MagicSetCharge(&aw_state,&it,after);recharged++;ui_sound(S_SUCCESS);}
    else ui_sound(S_FAIL);
    Con_DPrintf("Recharge: %s, roll %d against %.1f: %s (charge %.1f -> %.1f of %.0f)\n",it.id,r,chance,
                after>=0?"restored":"failed",before,after>=0?after:before,it.charge_max);
    AW_LevelupUse(SKILL_ENCHANT,USE_RECHARGE,1);
    AW_TX_CAUSE(("recharging %s",it.id));   /* DBG-GOLD-TRANSACTION-LOG-75 */
    spend_gem(e,gem);
    AW_TX_CAUSE_END();
    if(entry_of(gem,recharge_creature)<0){gems_used_up++;gem_name(gem,name,sizeof(name));say_used_up(name);return;}
    /* that gem and soul are left: the list again (one box at a time: once this one closed) */
    {char line[96];snprintf(line,sizeof(line),"aw_inventory recharge \"%s\" %d\n",gem,recharge_creature);Cbuf_AddText(line);}
}

/* the choice: what to do with the soul (the soul gem dialog) */
static void choice_show(const char *gem,int creature){
    static const char *buttons[2];
    load();
    buttons[0]=data.text[T_RECHARGE];buttons[1]=data.text[T_MAKE];
    snprintf(choice_gem,sizeof(choice_gem),"%s",gem);choice_creature=creature;
    AW_MsgBoxShow(data.text[T_ASK],buttons,2);choice_open=1;
}
/* several souls in one kind of gem: which (the original's picker of soul gems with souls) */
static const char *pick_label(void *ctx,int row){(void)ctx;return pick_rows && row>=0 && row<pick_count?pick_rows[row].label:"";}
static void pick_closed(void *ctx){(void)ctx;free(pick_rows);pick_rows=NULL;pick_count=0;}
static void pick_chosen(void *ctx,int row){
    (void)ctx;
    if(!pick_rows || row<0 || row>=pick_count)return;
    choice_show(pick_rows[row].gem,pick_rows[row].creature);   /* the box opens over the closing list */
}
/* a use of the gem ID (the inventory, the console): 1 when the choice (or the picker) is shown */
static int gem_use(const char *id){
    int i,row,n=0,k;char gem[40],soul[48],name[64];aw_listbox_spec_t s;
    load();gem_uses++;
    if(AW_PlayerInCombat()){refused_combat++;say(T_COMBAT);return 0;}
    for(i=0;i<AW_GemCount();i++){
        if(!AW_GemAt(i,gem,sizeof(gem),&row) || !same(gem,id))continue;
        for(k=0;k<i;k++){int r2;char g2[40];if(AW_GemAt(k,g2,sizeof(g2),&r2) && same(g2,id) && r2==row)break;}
        if(k==i)n++;                                 /* each soul once: the original stacks gems of one soul */
    }
    if(!n){refused_empty++;say(T_EMPTY);return 0;}
    if(n==1){i=entry_of(id,-1);AW_GemAt(i,gem,sizeof(gem),&row);choice_show(gem,row);return 1;}
    if(AW_ListBoxActive())return 0;
    pick_closed(NULL);
    if(!(pick_rows=(pick_row_t *)AW_TryCalloc((unsigned long)n,sizeof(*pick_rows))))return 0;
    gem_name(id,name,sizeof(name));
    for(i=0;i<AW_GemCount() && pick_count<n;i++){
        if(!AW_GemAt(i,gem,sizeof(gem),&row) || !same(gem,id))continue;
        for(k=0;k<pick_count && pick_rows[k].creature!=row;k++);
        if(k<pick_count)continue;
        if(!AW_SoulGemSoulName(row,soul,sizeof(soul)))snprintf(soul,sizeof(soul),"?");
        snprintf(pick_rows[pick_count].gem,sizeof(pick_rows[0].gem),"%s",gem);pick_rows[pick_count].creature=row;
        snprintf(pick_rows[pick_count].label,sizeof(pick_rows[0].label),"%.48s (%.40s)",name,soul);   /* getSoulString */
        pick_count++;
    }
    snprintf(pick_title,sizeof(pick_title),"%s",data.text[T_WITH_SOULS]);
    memset(&s,0,sizeof(s));
    s.title=pick_title;s.count=pick_count;s.label=pick_label;s.chosen=pick_chosen;s.closed=pick_closed;
    if(!AW_ListBoxOpen(&s)){pick_closed(NULL);return 0;}
    return 1;
}
void AW_SoulGemTick(void){
    int b;
    if(!choice_open || AW_MsgBoxActive())return;
    choice_open=0;
    if((b=AW_MsgBoxPressed())<0)return;             /* closed without a choice (a load, another box over it) */
    ui_sound(S_CLICK);
    if(b==0)recharge_open(choice_gem,choice_creature);
    /* Make an Enchanted Item: the enchant page, this gem and soul preset (OpenMW EnchantingDialog::setSoulGem) */
    else if(!AW_DialEnchantSelfOpen(entry_of(choice_gem,choice_creature)))
        Con_Printf("Soul gem: the enchanting window cannot open now.\n");
}

/* the self-enchant page's pieces (aw_soulgem.h) */
void AW_SoulGemPlay(int sound){if(sound>=0 && sound<S_COUNT)ui_sound(sound);}
const char *AW_SoulGemWord(int word){
    static const int which[AW_SOULGEM_WORDS]={T_CREATE,T_FAILED,T_DONE,T_WITH_SOULS,T_TOO_MANY,T_ONE_TYPE,T_SELECT_ITEM,
                                              T_MAGIC_EFFECTS,T_CANCEL,T_OK,T_DELETE};
    load();
    return word>=0 && word<AW_SOULGEM_WORDS?data.text[which[word]]:"";
}
int AW_SoulGemEntry(const char *gem,int creature){return gem?entry_of(gem,creature):-1;}
void AW_SoulGemSpend(int entry){
    char gem[40];int row;
    if(AW_GemAt(entry,gem,sizeof(gem),&row))spend_gem(entry,gem);
}
void AW_SoulGemPlayerStats(float *enchant,float *intelligence,float *luck){player_stats(enchant,intelligence,luck);}

/* the hooks the inventory's use goes through (aw_alchemy.c's and aw_security.c's before: kept, and asked for every
 * other item; AW_SoulGemSetup runs after both, aw_debug.c's order) */
static int (*use_before)(const aw_inventory_item_t *it);
static int (*worldui_use_before)(const aw_inventory_item_t *it);
static void (*window_open_before)(void);
static int (*command_before)(void);
static int is_gem(const aw_inventory_item_t *it){return it && (it->flags&AW_INV_SOUL_GEM);}
static int inventory_use(const aw_inventory_item_t *it){
    if(is_gem(it))return gem_use(it->id);
    return use_before?use_before(it):0;
}
/* the inventory window's Use: 2 = the choice opens once the window has closed; a refusal says the game's line and stays */
static int worldui_use(const aw_inventory_item_t *it){
    if(!is_gem(it))return worldui_use_before?worldui_use_before(it):0;
    load();
    if(AW_PlayerInCombat()){refused_combat++;say(T_COMBAT);return 0;}
    if(entry_of(it->id,-1)<0){refused_empty++;say(T_EMPTY);return 0;}
    snprintf(use_pending,sizeof(use_pending),"%.39s",it->id);
    return 2;
}
static void window_open(void){
    if(use_pending[0]){char id[40];snprintf(id,sizeof(id),"%s",use_pending);use_pending[0]=0;gem_use(id);return;}
    if(window_open_before)window_open_before();
}
/* aw_inventory use "GEM" (the console's use of a soul gem), aw_inventory soulgem [GEM] (the choice, or the counts),
 * aw_inventory recharge "GEM" [ROW] (the recharge list of that gem and soul: its next round, and for tests) */
/* ---- dbg soulgem [NAME [SOUL] / list] (ENCHANTING-61, v0.0.73; aw_console.c routes it here): a soul gem without a
 * fight, for tests and the playtest macros. NAME: petty, lesser, common, greater, grand, azura or a soul gem's record id;
 * SOUL: a creature's record id with a soul (mudcrab, scamp, "golden saint"), absent for an empty gem. The gem is given
 * as dbg give gives an item (AW_InventoryGive: a game started, the catalogue's record, the inventory's room); its soul
 * goes on the filled-gem list as a script's AddSoulGem puts it (aw_mwhost.c AWF_ADDSOULGEM: AW_ActorFind's row, AW_GemAdd's
 * index, 0 for the first, below 0 refused: ADDSOULGEM-FIRST-GEM-73), and a refused soul takes the gem back. No sound
 * (a grant, as dbg give). Cost: none until typed; one pass over the carried kinds for list. */
static const char *const gem_words[][2]={{"petty","misc_soulgem_petty"},{"lesser","misc_soulgem_lesser"},
    {"common","misc_soulgem_common"},{"greater","misc_soulgem_greater"},{"grand","misc_soulgem_grand"},
    {"azura","misc_soulgem_azura"}};
static void gem_give(const char *name,const char *soul){
    aw_inventory_item_t it;aw_actor_base_t b;const char *id=name;int i,row=-1,entry;char who[48];
    memset(&b,0,sizeof(b));
    for(i=0;i<(int)(sizeof(gem_words)/sizeof(gem_words[0]));i++)if(same(name,gem_words[i][0]))id=gem_words[i][1];
    if(!AW_SoulGemIs(id) || !AW_InventoryRead(id,&it)){
        Con_Printf("dbg soulgem: \"%s\" is not a soul gem of this game (petty, lesser, common, greater, grand, azura or its "
                   "record id; dbg soulgem list)\n",name);
        return;
    }
    if(soul && (!AW_MwscriptActors() || (row=AW_ActorFind(soul))<0 || !AW_ActorBase(row,&b) || b.soul<1)){
        Con_Printf("dbg soulgem: \"%s\" is not a creature with a soul (a creature's record id: mudcrab, scamp, "
                   "\"golden saint\")\n",soul);
        return;
    }
    if(!AW_InventoryGive(it.id,1))return;         /* no game, or the inventory's refusal: it says which */
    if(row<0){Con_Printf("Soul gem: %s given empty\n",it.name[0]?it.name:it.id);return;}
    if((entry=AW_GemAdd(it.id,row))<0){
        AW_TX_CAUSE(("dbg soulgem: the gem taken back, the filled-gem list full"));   /* DBG-GOLD-TRANSACTION-LOG-75 */
        AW_ItemAdd(&aw_state,it.id,-1);
        AW_TX_CAUSE_END();
        Con_Printf("dbg soulgem: the filled-gem list is full; the gem was taken back\n");
        return;
    }
    if(!AW_SoulGemSoulName(row,who,sizeof(who)))snprintf(who,sizeof(who),"%s",soul);
    Con_Printf("Soul gem: %s with the soul of %s (%d), worth %ld; filled gem %d of %d\n",it.name[0]?it.name:it.id,who,
               (int)b.soul,AW_SoulGemValue(it.value,(int)b.soul),entry+1,AW_GemCount());
}
static void list_row(void *ctx,int state_row,const aw_inventory_item_t *it,int file_row){
    int *kinds=(int *)ctx;long count;int filled;
    (void)state_row;(void)file_row;
    if(!it || it->category!=AW_INV_MISC || !AW_SoulGemIs(it->id))return;
    count=(long)AW_StateGet(&aw_state,AW_ITEM,it->id);filled=filled_of(it->id);
    Con_Printf("%s (%s): %ld carried, %d with a soul, %ld empty\n",it->name[0]?it->name:it->id,it->id,count,filled,
               count-filled>0?count-filled:0);
    (*kinds)++;
}
static void gem_list(void){
    int i,row,kinds=0,soul;char gem[40],who[48];aw_actor_base_t b;aw_inventory_item_t it;
    if(AW_InventoryCarried(list_row,&kinds)<0)Con_Printf("dbg soulgem list: the carried items could not be read\n");
    for(i=0;i<AW_GemCount();i++){
        if(!AW_GemAt(i,gem,sizeof(gem),&row))continue;
        soul=AW_ActorBase(row,&b)?(int)b.soul:0;
        if(!AW_SoulGemSoulName(row,who,sizeof(who)))snprintf(who,sizeof(who),"creature row %d",row);
        Con_Printf("  %d. %s: %s (%d), worth %ld\n",i+1,gem,who,soul,
                   AW_InventoryRead(gem,&it)?AW_SoulGemValue(it.value,soul):0L);
    }
    Con_Printf("Soul gems: %d kinds carried, %d with a soul (dbg soulgem NAME [SOUL] gives one)\n",kinds,AW_GemCount());
}
static int inventory_command(void){
    const char *w=Cmd_Argv(1);
    if(!Q_strcasecmp((char *)w,"use") && Cmd_Argc()==3 && AW_SoulGemIs(Cmd_Argv(2))){
        if(AW_StateGet(&aw_state,AW_ITEM,Cmd_Argv(2))<1){Con_Printf("Soul gem: %s is not carried.\n",Cmd_Argv(2));return 1;}
        gem_use(Cmd_Argv(2));
        return 1;
    }
    if(!Q_strcasecmp((char *)w,"recharge")){
        if(Cmd_Argc()<3)Con_Printf("Usage: aw_inventory recharge <soul gem id> [creature row]\n");
        else recharge_open(Cmd_Argv(2),Cmd_Argc()>=4?Q_atoi(Cmd_Argv(3)):-1);
        return 1;
    }
    if(!Q_strcasecmp((char *)w,"soulgem")){
        /* dbg soulgem list / NAME [SOUL] (ENCHANTING-61; aw_console.c adds the give word): the gems held, one given */
        if(Cmd_Argc()==3 && !Q_strcasecmp(Cmd_Argv(2),"list")){gem_list();return 1;}
        if(Cmd_Argc()>=3 && !Q_strcasecmp(Cmd_Argv(2),"give")){
            if(Cmd_Argc()<4 || Cmd_Argc()>5)
                Con_Printf("Usage: dbg soulgem NAME [SOUL] (NAME petty, lesser, common, greater, grand, azura or a soul "
                           "gem's id; SOUL a creature's id, absent: empty) / dbg soulgem list\n");
            else gem_give(Cmd_Argv(3),Cmd_Argc()==5?Cmd_Argv(4):NULL);
            return 1;
        }
        if(Cmd_Argc()>=3){gem_use(Cmd_Argv(2));return 1;}
        /* the settings first: the fatigue term and the settings word read them (in play 2026-12-11 the readout before
         * any trap or use said "fatigue term 0.00" and "settings not on this disk" from the empty table) */
        load();
        {float enchant,intelligence,luck,ft=fatigue_term();
         player_stats(&enchant,&intelligence,&luck);
         Con_Printf("Soul gems: %d filled carried; %lu traps (%lu with the soul trap's look), %lu without a gem, %lu invalid "
                    "targets, %lu of other casters; "
                    "%lu uses (%lu in a fight, %lu without a soul); %lu recharges (%lu restored), %lu gems used up; "
                    "Enchant %.0f, Intelligence %.0f, Luck %.0f, fatigue term %.2f, recharge chance %.1f",AW_GemCount(),
                    traps,looks,no_gem,invalid,other_casters,gem_uses,refused_combat,refused_empty,recharges,recharged,
                    gems_used_up,enchant,intelligence,luck,ft,AW_SoulGemRechargeChance(enchant,intelligence,luck,ft));
         if(last_roll>=0)Con_Printf("; last roll %d against %.1f, charge %.1f -> %.1f",last_roll,last_chance,last_before,
                                    last_after>=0?last_after:last_before);
         Con_Printf("; settings %s.\n",data.sound[S_SUCCESS][0]?"read":"not on this disk");}
        Con_Printf("dbg soulgem list: the gems held with their souls; dbg soulgem NAME [SOUL]: one given\n");
        return 1;
    }
    return command_before?command_before():0;
}

void AW_SoulGemSetup(void){
    aw_worldui_soul_lines=soul_lines;   /* the inventory's information box (aw_worldui.c) */
    use_before=aw_inventory_use;aw_inventory_use=inventory_use;
    worldui_use_before=aw_worldui_use;aw_worldui_use=worldui_use;
    window_open_before=aw_worldui_alchemy_open;aw_worldui_alchemy_open=window_open;
    command_before=aw_inventory_command;aw_inventory_command=inventory_command;
}
