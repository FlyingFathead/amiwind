/* SPDX-License-Identifier: GPL-2.0-or-later
 * Alchemy, the engine glue (aw_alchemy.h; docs/ALCHEMY.md): drinking a potion, eating an ingredient, and the alchemy
 * window that a carried apparatus opens.
 *
 * Use (the inventory window's E/Enter or its Drink/Eat/Use entry, or "aw_inventory use ID"):
 * - a potion: one leaves the inventory and its effects land on the player (Self) through the active effects
 *   (AW_MwscriptLand, aw_effects.h), as OpenMW Actor::consume and CastSpell::cast(Potion); the "Drink" sound;
 * - an ingredient: one leaves the inventory; its first effect lands when the roll allows (AW_AlchemyEat), with an
 *   Alchemy skill use (OpenMW actioneat.cpp), else the game's "%s has no effect on you."; the "Swallow" sound;
 * - an apparatus: the alchemy window opens (OpenMW ActionAlchemy), the inventory window closing first.
 * The window: the best carried apparatus of each type (the highest quality), four ingredient slots, the carried
 * ingredients with the effects the Alchemy skill reveals (one slot per fWortChanceValue points), the potion those
 * slots would make (the effects shown as the skill reveals them), the name box, Create and Cancel. The ingredient list
 * shows each ingredient's picture as the inventory's rows do (AW_WorldUIRowPicture: the inventory's own row slots, which
 * the shut inventory leaves free). The name box (ALCHEMY-NAME-AND-REPEAT-74; OpenMW AlchemyWindow::update) is filled
 * with the suggested name (the potion's first effect, OpenMW suggestPotionName) whenever that suggestion changes, and
 * the player types over it (Tab or a click on it; the first key replaces it whole); the name goes onto the made potion,
 * its inventory row, its information box and the save. Create follows OpenMW Alchemy::create: the checks (an empty name
 * refused with the game's sNotifyMessage37); with no shared effect one of each ingredient is used up and the potion
 * fails; when the ingredients make more than one potion the inventory's count box asks how many (1 to the fewest
 * carried of the chosen ingredients, OpenMW countPotionsToBrew); then that many, one after the other (OpenMW
 * createSingle), each with its own roll, one of each ingredient used up for each either way, a made potion added (a
 * made item, aw_actorstate.h AW_MADE_POTION; one made before with the same name and effects is reused, as OpenMW
 * getRecord, so two names make two kinds) and an Alchemy skill use for each success; one line and one sound for them
 * all ("You created a potion", with the name and the count when more than one: OpenMW createPotions).
 *
 * Two layouts of the window (ALCHEMY-WINDOW-V2-ICONS-74), the saved setting aw_alchemy_layout (Options > Prefs
 * "Alchemy window"): 0, the TEXT layout and the default, the apparatus and the four slots as lines of text; 1, the
 * PICTURE layout, the original's (OpenMW 0.51 files/data/mygui/openmw_alchemy_window.layout: four Apparatus and four
 * Ingredient item boxes above the effects): each apparatus type and each slot a framed box with the item's own 32 x 32
 * picture, drawn as the barter window's cells draw theirs (aw_icons.c AW_IconItemSlot: AW_IconLoadItem, AW_IconDrawFit;
 * the id through aw_worldui_icon_id as every item picture), the apparatus' quality and an ingredient's count (when more
 * than one, OpenMW ItemWidget::setCount) in the box's corner, an empty box drawn empty; the effects below them. The
 * list, the selected ingredient's effects, the name box, the hint line and the buttons are the same in both. A click on
 * a slot's box takes its ingredient out (OpenMW AlchemyWindow::onIngredientSelected). The keys are the same in both.
 *
 * Cost: nothing resident but this file's few statics; the window's state (the carried ingredients, about 60 bytes
 * each, and the game's lines, about 1.7 KB) is allocated when it opens and freed when it closes; the picture layout adds
 * its eight picture slots (8 x 1,100 bytes and the carried apparatus' rows, 8,880 bytes), allocated with it and freed
 * when it closes, the text layout none; a drink or a meal
 * reads alchemy/settings.txt (about 1 KB) once and frees it. The item's alchemy numbers come in its own catalogue row.
 * "aw_inventory alchemy ..." (the test words, aw_inventory's own command): add "ID", remove N, name "TEXT", create,
 * create N, status, close. */
#include <stdlib.h>
#include <string.h>
#include "quakedef.h"
#include "aw_debuguse.h"
#include "aw_alchemy.h"
#include "aw_inventory.h"
#include "aw_actorstate.h"
#include "aw_cast.h"
#include "aw_effects.h"
#include "aw_combat.h"
#include "aw_roll.h"
#include "aw_levelup.h"
#include "aw_statswin.h"
#include "aw_tryalloc.h"
#include "aw_spelllist.h"
#include "aw_iteminfo.h"
#include "aw_icons.h"

#define SETTINGS_FILE "alchemy/settings.txt"
#define SKILL_ALCHEMY 16
#define USE_CREATE_POTION 0       /* OpenMW ESM::Skill::Alchemy_CreatePotion */
#define USE_INGREDIENT 1          /* Alchemy_UseIngredient */
#define TIERS 6
enum {T_SUCCESS,T_FAILED,T_TOO_FEW,T_NO_MORTAR,T_NO_EFFECT,T_ONE_EACH,T_CREATE,T_INGREDIENTS,T_APPARATUS,T_EFFECTS,
      T_NAME,T_CANCEL,T_ABSORB,T_DAMAGE,T_DRAIN,T_FORTIFY,T_RESTORE,T_NO_NAME,T_COUNT};
static const char *const text_keys[T_COUNT]={"sPotionSuccess","sNotifyMessage8","sNotifyMessage6a","sNotifyMessage45",
    "sNotifyMessage50","sNotifyMessage6","sCreate","sIngredients","sApparatus","sEffects","sName","sCancel","sAbsorb",
    "sDamage","sDrain","sFortify","sRestore","sNotifyMessage37"};
/* the words when an image has no line of its own (an older image): the masters' */
static const char *const text_fallback[T_COUNT]={"You created a potion","Your potion failed.",
    "At least two ingredients are needed to make a potion.","You need a Mortar and Pestle to use","%s has no effect on you.",
    "Only one of each ingredient can be used to make a potion.","Create","Ingredients","Apparatus","Effects","Name",
    "Cancel","Absorb","Damage","Drain","Fortify","Restore","You need to type in your name."};
enum {S_DRINK,S_SWALLOW,S_SUCCESS,S_FAIL,S_COUNT};
static const char *const sound_keys[S_COUNT]={"drink","swallow","success","fail"};
typedef struct {
    aw_alchemy_settings_t set;
    char text[T_COUNT][72],sound[S_COUNT][40],tier[TIERS][40];int tiers;
} data_t;

static unsigned long drinks,meals,meals_empty,brews,brews_failed;
static double last_use_ms,last_create_ms;   /* the last drink or meal, the last Create: for the budget sheet */

/* ---- the data file ---- */
static data_t *data_load(void){
    FILE *f=NULL;char line[200];data_t *d;int i;
    d=(data_t *)AW_TryCalloc(1,sizeof(*d));
    if(!d)return NULL;
    for(i=0;i<T_COUNT;i++)Q_strcpy_bounded(d->text[i],text_fallback[i],sizeof(d->text[i]));
    if(COM_FOpenFile(SETTINGS_FILE,&f)<0 || !f)return d;
    if(!fgets(line,sizeof(line),f) || strncmp(line,"AWAL1",5)){fclose(f);return d;}
    while(fgets(line,sizeof(line),f)){
        char name[64],rest[160];float v;
        line[strcspn(line,"\r\n")]=0;
        if(Q_sscanf(line,"set %63s %f",name,&v)==2){AW_AlchemySetting(&d->set,name,v);continue;}
        if(!strncmp(line,"text ",5)){
            const char *p=line+5,*sp=strchr(p,' ');
            if(!sp)continue;
            for(i=0;i<T_COUNT;i++)if((int)strlen(text_keys[i])==sp-p && !strncmp(text_keys[i],p,sp-p))
                Q_strcpy_bounded(d->text[i],sp+1,sizeof(d->text[i]));
            continue;
        }
        if(Q_sscanf(line,"sound %63s %159s",name,rest)==2){
            for(i=0;i<S_COUNT;i++)if(!strcmp(name,sound_keys[i]))Q_strcpy_bounded(d->sound[i],rest,sizeof(d->sound[i]));
            continue;
        }
        if(Q_sscanf(line,"tier %63s %159s",name,rest)==2 && d->tiers<TIERS)
            Q_strcpy_bounded(d->tier[d->tiers++],rest,sizeof(d->tier[0]));
    }
    fclose(f);
    return d;
}
static void sound(const data_t *d,int which){if(d && d->sound[which][0])S_LocalSound((char *)d->sound[which]);}
static void notice(const char *line){AW_UISubtitle("",line,4);}

/* ---- the player ---- */
static void player_stats(float *alchemy,float *intelligence,float *luck){
    aw_actor_t *p=AW_MwscriptPlayerRecord();
    if(p){*alchemy=AW_ActorStat(p,AWA_SKILL+SKILL_ALCHEMY);*intelligence=AW_ActorStat(p,AWA_ATTRIBUTE+1);
          *luck=AW_ActorStat(p,AWA_ATTRIBUTE+7);return;}
    {aw_stats_sheet_t s;AW_StatsSheet(&s);*alchemy=s.skills[SKILL_ALCHEMY];*intelligence=s.attributes[1];*luck=s.attributes[7];}
}
static int mgef_of(void *ctx,int effect,uint32_t *flags,float *base_cost){
    aw_mgef_t m;(void)ctx;
    if(!AW_ActorMagicEffect(effect,&m))return 0;
    *flags=m.flags|(AW_EffectHarmful(effect)?AW_ALCHEMY_MGEF_HARMFUL:0);*base_cost=m.base_cost;
    return 1;
}
/* an effect as the spell machinery takes it: Self, magnitude min = max, its attribute or skill */
static void spell_effect(const aw_alchemy_effect_t *x,aw_spell_effect_t *e){
    int kind=AW_AlchemyArgKind(x->effect);
    memset(e,0,sizeof(*e));
    e->effect=x->effect;e->skill=-1;e->attribute=-1;
    if(kind==1 && x->arg<8)e->attribute=(signed char)x->arg;
    if(kind==2 && x->arg<27)e->skill=(signed char)x->arg;
    e->range=AW_RANGE_SELF;e->duration=x->duration;e->magnitude_min=e->magnitude_max=x->magnitude;
}
/* the effect's words (OpenMW getMagicEffectString): "Fortify Strength", "Restore Fatigue", "Night Eye" */
static void effect_name(const data_t *d,const aw_alchemy_effect_t *x,char *out,int size){
    aw_mgef_t m;int kind=AW_AlchemyArgKind(x->effect);const char *word=NULL;
    if(kind && x->arg!=0xFF && d){
        switch(x->effect){
        case 85:case 89:word=d->text[T_ABSORB];break;
        case 22:case 26:word=d->text[T_DAMAGE];break;
        case 17:case 21:word=d->text[T_DRAIN];break;
        case 79:case 83:word=d->text[T_FORTIFY];break;
        case 74:case 78:word=d->text[T_RESTORE];break;
        }
        Q_snprintf(out,size,"%s %s",word,kind==1?AW_StatsAttributeName(x->arg):AW_StatsSkillName(x->arg));
        return;
    }
    if(AW_ActorMagicEffect(x->effect,&m) && m.name[0])Q_snprintf(out,size,"%s",m.name);
    else Q_snprintf(out,size,"Effect %d",x->effect);
}
/* INVENTORY-ITEM-INFO-67 (aw_iteminfo.h aw_worldui_alchemy_lines): a potion's or an ingredient's effects as the
 * original's tooltip lists them (OpenMW 0.53 mwclass/potion.cpp and ingredient.cpp): an effect the player's Alchemy
 * cannot know yet is "?" (Alchemy::knownEffect: AW_AlchemyPotionVisible, AW_AlchemyIngredientVisible); a potion's with
 * its magnitude and duration and no target (aw_spelllist_rules.c AW_SpellEffectText, AW_SL_NO_TARGET), an
 * ingredient's by its name alone. '\n' between; the data file read once, when the information box opens. 1 when it
 * wrote any. */
static int alchemy_lines(const aw_inventory_item_t *it,char *out,int size){
    data_t *d;int i,at=0,n,potion;float alchemy,intelligence,luck;char name[48],line[AW_SL_TEXT*2];
    if(!out || size<1)return 0;
    out[0]=0;
    if(!(it->flags&AW_INV_ALCHEMY) || (it->alchemy_kind!=AW_ALCHEMY_POTION && it->alchemy_kind!=AW_ALCHEMY_INGREDIENT))return 0;
    if(!(d=data_load()))return 0;
    player_stats(&alchemy,&intelligence,&luck);
    potion=it->alchemy_kind==AW_ALCHEMY_POTION;
    for(i=0;i<it->alchemy_count && i<AW_INV_ALCHEMY_EFFECTS;i++){
        const aw_alchemy_effect_t *x=&it->alchemy[i];
        if(x->effect==AW_ALCHEMY_NO_EFFECT)continue;
        if(!(potion?AW_AlchemyPotionVisible(alchemy,d->set.wort,i):AW_AlchemyIngredientVisible(alchemy,d->set.wort,i)))
            strcpy(line,"?");
        else{
            effect_name(d,x,name,sizeof(name));
            if(potion){
                aw_sl_effect_t e;aw_mgef_t m;
                memset(&e,0,sizeof(e));e.effect=x->effect;e.min=e.max=x->magnitude;e.duration=x->duration;
                if(AW_ActorMagicEffect(x->effect,&m))e.flags=m.flags;
                Q_strncpy(e.name,name,sizeof(e.name)-1);
                AW_SpellEffectText(&e,AW_SL_NO_TARGET,line,sizeof(line));
            }else Q_snprintf(line,sizeof(line),"%s",name);
        }
        n=(int)strlen(line);
        if(at && at<size-1)out[at++]='\n';
        if(at+n>size-1)n=size-1-at;
        if(n>0){memcpy(out+at,line,(size_t)n);at+=n;}
        out[at]=0;
    }
    free(d);
    return at>0;
}
static float fatigue_term(void){
    float maximum=0,current=AW_CombatPlayerFatigue(&maximum);
    return AW_CastFatigueTerm(1.25f,.5f,current,maximum);   /* fFatigueBase, fFatigueMult of the masters (aw_cast.c) */
}

/* ---- drinking and eating ---- */
/* INVISIBILITY-NEVER-BROKEN-75: a potion drunk, an ingredient that takes and an alchemy try end the player's
 * Invisibility (aw_cast.c break_invisibility sets it; NULL, as in a fixture: nothing ends) */
void (*aw_alchemy_invisibility_break)(struct edict_s *actor,const char *cause);
static int drink(const aw_inventory_item_t *it){
    aw_spell_effect_t e[AW_INV_ALCHEMY_EFFECTS];aw_mgef_t m[AW_INV_ALCHEMY_EFFECTS];int i,n=it->alchemy_count,landed;data_t *d;
    if(AW_StateGet(&aw_state,AW_ITEM,it->id)<1 || n<1 || n>AW_INV_ALCHEMY_EFFECTS || !AW_MwscriptPlayerRecord())return 0;
    for(i=0;i<n;i++){spell_effect(&it->alchemy[i],&e[i]);if(!AW_ActorMagicEffect(e[i].effect,&m[i]))memset(&m[i],0,sizeof(m[i]));}
    AW_TX_CAUSE(("a potion drunk (OpenMW Actor::consume)"));   /* DBG-GOLD-TRANSACTION-LOG-75 */
    if(!AW_ItemAdd(&aw_state,it->id,-1)){AW_TX_CAUSE_END();return 0;}   /* used up first, as OpenMW Actor::consume */
    AW_TX_CAUSE_END();
    /* INVISIBILITY-NEVER-BROKEN-75: the drink ends an Invisibility, the potion's own effects land after it */
    if(aw_alchemy_invisibility_break)aw_alchemy_invisibility_break(NULL,"a potion drunk");
    landed=AW_MwscriptLand(NULL,e,m,n,AW_RANGE_SELF,AW_EFFECT_SOURCE_ITEM);
    drinks++;
    d=data_load();sound(d,S_DRINK);free(d);
    Con_Printf("Alchemy: drank %s (%s): %d of %d effects landed.\n",it->name,it->id,landed,n);
    return 1;
}
static int eat(const aw_inventory_item_t *it){
    aw_spell_effect_t e;aw_mgef_t m;float alchemy,intelligence,luck;unsigned short magnitude=0,duration=0;int roll,ok;data_t *d;
    if(AW_StateGet(&aw_state,AW_ITEM,it->id)<1 || it->alchemy_kind!=AW_ALCHEMY_INGREDIENT ||
       it->alchemy[0].effect==AW_ALCHEMY_NO_EFFECT || !AW_MwscriptPlayerRecord())return 0;   /* OpenMW: no first effect, no meal */
    if(!AW_ActorMagicEffect(it->alchemy[0].effect,&m))memset(&m,0,sizeof(m));
    m.flags|=AW_EffectHarmful(it->alchemy[0].effect)?AW_ALCHEMY_MGEF_HARMFUL:0;
    AW_TX_CAUSE(("an ingredient eaten (OpenMW Actor::consume)"));   /* DBG-GOLD-TRANSACTION-LOG-75 */
    if(!AW_ItemAdd(&aw_state,it->id,-1)){AW_TX_CAUSE_END();return 0;}
    AW_TX_CAUSE_END();
    player_stats(&alchemy,&intelligence,&luck);
    roll=AW_Roll(100);
    ok=AW_AlchemyEat(alchemy,intelligence,luck,fatigue_term(),roll,m.flags,m.base_cost,&magnitude,&duration);
    d=data_load();meals++;
    if(ok){
        aw_alchemy_effect_t x=it->alchemy[0];
        x.magnitude=magnitude;x.duration=duration;spell_effect(&x,&e);
        /* INVISIBILITY-NEVER-BROKEN-75: an ingredient that takes ends an Invisibility (actor.cpp 86-88: only when its
         * cast succeeds); its own effect lands after it */
        if(aw_alchemy_invisibility_break)aw_alchemy_invisibility_break(NULL,"an ingredient eaten");
        ok=AW_MwscriptLand(NULL,&e,&m,1,AW_RANGE_SELF,AW_EFFECT_SOURCE_ITEM)>0;
        if(ok)AW_LevelupUse(SKILL_ALCHEMY,USE_INGREDIENT,1);
    }
    if(!ok){
        char line[160];const char *form=d?d->text[T_NO_EFFECT]:text_fallback[T_NO_EFFECT],*at=strstr(form,"%s");
        meals_empty++;
        if(at)Q_snprintf(line,sizeof(line),"%.*s%s%s",(int)(at-form),form,it->name,at+2);
        else Q_snprintf(line,sizeof(line),"%s",form);
        notice(line);
    }
    sound(d,S_SWALLOW);free(d);
    Con_Printf("Alchemy: ate %s (%s): roll %d, %s (effect %d, magnitude %u, %u s).\n",it->name,it->id,roll,
               ok?"effect landed":"no effect",it->alchemy[0].effect,(unsigned)magnitude,(unsigned)duration);
    return 1;
}

/* ---- the window ---- */
typedef struct {int row;char name[32];aw_alchemy_effect_t e[4];float weight;} ingredient_t;
typedef struct {
    data_t *d;
    ingredient_t *list;int n,capacity,top,sel,full;
    int slot[AW_ALCHEMY_SLOTS];                         /* rows of the item table, -1 empty */
    float quality[AW_APPARATUS_TYPES];char tool[AW_APPARATUS_TYPES][40];
    int tool_type[16];float tool_quality[16];char tool_name[16][40];int tools;
    aw_alchemy_effect_t keys[AW_ALCHEMY_OUT],fx[AW_ALCHEMY_OUT];int nkeys,nfx,value;
    float skill,intelligence,luck;
    /* the name box (ALCHEMY-NAME-AND-REPEAT-74): the name, the suggestion it was last filled with, FOCUS (the keys type
     * into it), FRESH (as suggested: the first key replaces it) */
    char name[AW_ALCHEMY_NAME],suggested[AW_ALCHEMY_NAME],message[96];int focus,fresh;
    unsigned long reads;double open_ms;
} window_t;
static window_t *win;
#define W_LIST_X 164
#define W_LIST_Y 30
#define W_ROW 16          /* a row as high as its picture (the inventory's INV_ROW_H) */
#define W_VISIBLE 6
#define W_PICTURE 16
#define W_SCROLL_X 306
#define W_SLOT_Y 70
#define W_NAME_X 36       /* the name box */
#define W_NAME_Y 174
#define W_NAME_W 168
#define W_BUTTON_Y 183
#define W_CREATE_X 210
#define W_CANCEL_X 264
#define W_BUTTON_W 48
/* the hint line, by where the keys go */
#define W_HINT_LIST "Enter add  1-4 out  C create  Tab name  Esc close"
#define W_HINT_NAME "Type the name  Enter create  Tab list  Esc close"
/* the picture layout's left column (ALCHEMY-WINDOW-V2-ICONS-74), in the left box's inner 148 x 144 pixels (8..155,
 * 22..165), each text and picture a clear pixel inside its frame (aw_layout.c AW_LayoutCheck's rule): four boxes across
 * (the barter cells' 32 x 32 picture in a 1-pixel frame, 3 apart), the apparatus row, the slots' row, the effects as many
 * lines as the text layout's seven */
#define P_X 9             /* the first box; the labels and the effects */
#define P_BOX 34          /* a box: its frame and its 32 x 32 picture inside it */
#define P_PICTURE 32
#define P_PITCH 37
#define P_APPARATUS_Y 30
#define P_SLOT_Y 73
#define P_EFFECTS_Y 117
#define P_LINE 7
#define P_EFFECTS_LAST 159
#define P_BOXES (AW_APPARATUS_TYPES+AW_ALCHEMY_SLOTS)

/* ALCHEMY-WINDOW-V2-ICONS-74: the layout, a saved setting (registered with the settings by aw_debug.c, kept in
 * config.cfg; never registered in a fixture: 0), and the picture layout's two parts from the engine, set by aw_debug.c
 * (aw_icons.c AW_IconItemSlot, aw_ui.c AW_UIThinBox; NULL in a fixture: a box is then a black field and holds no
 * picture). The picture slots are the window's own: allocated with it in the picture layout (or when the layout is
 * switched while it is open), freed when it closes; the text layout holds none. */
cvar_t aw_alchemy_layout={"aw_alchemy_layout","0",true};
int (*aw_alchemy_item_picture)(aw_icon_t *slot,const char *id,int x,int y,int w,int h);
void (*aw_alchemy_frame)(int x,int y,int w,int h,int lit);
typedef struct {
    aw_icon_t slot[P_BOXES];                            /* the apparatus types' pictures, then the slots' */
    int tool_row[16],best_row[AW_APPARATUS_TYPES];      /* the carried apparatus' item rows; the best of each type's */
} pictures_t;
static pictures_t *pics;static int pics_refused;
static int pictures(void){return aw_alchemy_layout.value!=0;}

int AW_AlchemyActive(void){return win!=NULL;}
int AW_AlchemyTypeName(const char *text){
    char next[AW_ALCHEMY_NAME];int fresh;
    if(!win || !win->focus || !text || !*text)return 0;
    Q_strcpy_bounded(next,win->name,sizeof(next));fresh=win->fresh;
    for(;*text;text++)if(!AW_AlchemyNameType(next,&fresh,(unsigned char)*text,0))return 0;
    Q_strcpy_bounded(win->name,next,sizeof(win->name));win->fresh=fresh;
    return 1;
}
static void collect(void *ctx,int row,const aw_inventory_item_t *it,int file_row){
    (void)ctx;(void)file_row;
    if(!win || !it || !(it->flags&AW_INV_ALCHEMY))return;
    if(it->alchemy_kind==AW_ALCHEMY_APPARATUS){
        if(win->tools<16 && it->subtype>=0 && it->subtype<AW_APPARATUS_TYPES){
            if(pics)pics->tool_row[win->tools]=row;
            win->tool_type[win->tools]=it->subtype;win->tool_quality[win->tools]=it->apparatus_quality;
            Q_strcpy_bounded(win->tool_name[win->tools],it->name,sizeof(win->tool_name[0]));win->tools++;
        }
        return;
    }
    if(it->alchemy_kind!=AW_ALCHEMY_INGREDIENT || win->full)return;
    if(win->n>=win->capacity){
        int grow=win->capacity?win->capacity*2:32;ingredient_t *more=(ingredient_t *)AW_TryMalloc((unsigned long)grow*sizeof(*more));
        if(!more){win->full=1;return;}
        if(win->list){memcpy(more,win->list,(size_t)win->n*sizeof(*more));free(win->list);}
        win->list=more;win->capacity=grow;
    }
    {ingredient_t *g=&win->list[win->n++];
     g->row=row;Q_strcpy_bounded(g->name,it->name,sizeof(g->name));memcpy(g->e,it->alchemy,sizeof(g->e));g->weight=it->weight;}
}
static int by_name(const void *a,const void *b){return AW_InventoryCompare(((const ingredient_t *)a)->name,((const ingredient_t *)b)->name);}
static const ingredient_t *of_row(int row){
    int i;
    if(row<0 || !win)return NULL;
    for(i=0;i<win->n;i++)if(win->list[i].row==row)return &win->list[i];
    return NULL;
}
static void slots_of(aw_alchemy_slot_t s[AW_ALCHEMY_SLOTS]){
    int i;
    memset(s,0,sizeof(aw_alchemy_slot_t)*AW_ALCHEMY_SLOTS);
    for(i=0;i<AW_ALCHEMY_SLOTS;i++){
        const ingredient_t *g=of_row(win->slot[i]);
        if(!g){win->slot[i]=-1;continue;}
        s[i].used=1;memcpy(s[i].e,g->e,sizeof(s[i].e));s[i].weight=g->weight;
    }
}
/* the potion the slots make now (OpenMW updateEffects) and its suggested name: the name box takes it only when it
 * changed, so a typed name stays while the potion's first effect does (OpenMW AlchemyWindow::update) */
static void update(void){
    aw_alchemy_slot_t s[AW_ALCHEMY_SLOTS];char suggested[AW_ALCHEMY_NAME];
    player_stats(&win->skill,&win->intelligence,&win->luck);
    slots_of(s);
    win->nkeys=AW_AlchemyListEffects(s,win->keys);
    win->nfx=AW_AlchemyBrew(&win->d->set,s,win->quality,AW_AlchemyFactor(win->skill,win->intelligence,win->luck),
                            mgef_of,NULL,win->fx,&win->value);
    if(win->nfx<0)win->nfx=0;
    if(win->nkeys)effect_name(win->d,&win->keys[0],suggested,sizeof(suggested));
    else suggested[0]=0;
    if(AW_AlchemyNameSuggest(win->name,win->suggested,suggested))win->fresh=1;
}
/* the carried ingredients and apparatus, read again (opening, and after Create) */
static void refresh(void){
    int i,best[AW_APPARATUS_TYPES];
    win->n=0;win->tools=0;win->full=0;
    AW_InventoryCarried(collect,NULL);win->reads++;
    if(win->n>1)qsort(win->list,(size_t)win->n,sizeof(*win->list),by_name);
    AW_AlchemyBestTools(win->tool_type,win->tool_quality,win->tools,win->quality,best);
    for(i=0;i<AW_APPARATUS_TYPES;i++){
        if(best[i]>=0)Q_strcpy_bounded(win->tool[i],win->tool_name[best[i]],sizeof(win->tool[i]));
        else win->tool[i][0]=0;
        if(pics)pics->best_row[i]=best[i]>=0?pics->tool_row[best[i]]:-1;   /* the picture layout's apparatus boxes */
    }
    for(i=0;i<AW_ALCHEMY_SLOTS;i++)if(win->slot[i]>=0 && (AW_ItemCount(&aw_state)<=win->slot[i] ||
                                     AW_ITEM_ROW(&aw_state,win->slot[i])->value<1))win->slot[i]=-1;
    if(win->sel>=win->n)win->sel=win->n?win->n-1:0;
    update();
}
static void message(const char *line){Q_strcpy_bounded(win->message,line,sizeof(win->message));}
static int add(int index){
    int i,free_slot=-1;
    if(!win || index<0 || index>=win->n)return 0;
    for(i=0;i<AW_ALCHEMY_SLOTS;i++){
        if(win->slot[i]==win->list[index].row){message(win->d->text[T_ONE_EACH]);return 0;}
        if(win->slot[i]<0 && free_slot<0)free_slot=i;
    }
    if(free_slot<0)return 0;
    win->slot[free_slot]=win->list[index].row;win->message[0]=0;
    /* ALCHEMY-INGREDIENT-ADD-NO-SOUND-76 (SFX-ALL-MAPPED-73): an ingredient put into a slot sounds as the original's,
     * its up sound (OpenMW 0.53 apps/openmw/mwgui/alchemywindow.cpp onSelectedItem 401-408: once the ingredient is
     * taken, the item's getUpSoundId, "Item Ingredient Up" for every ingredient, mwclass/ingredient.cpp), through the
     * windows' sound player (aw_inventory.h aw_worldui_sound); one refused (one of each, no free slot) stays silent */
    if(aw_worldui_sound)(void)aw_worldui_sound("Item Ingredient Up");
    update();return 1;
}
static int take_out(int slot){
    if(!win || slot<0 || slot>=AW_ALCHEMY_SLOTS || win->slot[slot]<0)return 0;
    win->slot[slot]=-1;win->message[0]=0;update();return 1;
}
/* the made potion's row in the made items: one made before with the same NAME, weight, value and effects (OpenMW
 * Alchemy::getRecord), else a new one in a random bottle (OpenMW addPotion: one of six looks); -1 no room. Two names
 * for the same effects are two kinds, each keeping its own name. */
static int potion_record(const char *name,float weight){
    aw_made_item_t m;int i,k,n=AW_MadeItemCount(),tier;
    for(i=0;i<n;i++){
        const aw_made_item_t *o=AW_MadeItemAt(i);
        if(!o || o->cast_type!=AW_MADE_POTION || strcmp(o->name,name) || o->charge!=weight ||
           o->charge_max!=(float)win->value || o->effects!=win->nfx)continue;
        for(k=0;k<win->nfx;k++){
            aw_spell_effect_t e;spell_effect(&win->fx[k],&e);
            if(memcmp(&e,&o->effect[k],sizeof(e)))break;
        }
        if(k==win->nfx)return i;
    }
    if(!win->d->tiers)return -1;
    memset(&m,0,sizeof(m));
    tier=AW_Roll(win->d->tiers);
    Q_strcpy_bounded(m.base,win->d->tier[tier],sizeof(m.base));Q_strcpy_bounded(m.name,name,sizeof(m.name));
    m.charge=weight;m.charge_max=(float)win->value;m.cast_type=AW_MADE_POTION;m.effects=win->nfx;
    for(k=0;k<win->nfx;k++)spell_effect(&win->fx[k],&m.effect[k]);
    return AW_MadeItemAdd(&m);
}
/* one of each ingredient in the slots used up (OpenMW removeIngredients) */
static void use_up(void){
    int i;
    for(i=0;i<AW_ALCHEMY_SLOTS;i++){
        char id[64];
        if(win->slot[i]<0 || win->slot[i]>=AW_ItemCount(&aw_state))continue;
        Q_strcpy_bounded(id,AW_ITEM_ID(&aw_state,win->slot[i]),sizeof(id));
        AW_TX_CAUSE(("alchemy: an ingredient used up (OpenMW removeIngredients)"));   /* DBG-GOLD-TRANSACTION-LOG-75 */
        AW_ItemAdd(&aw_state,id,-1);
        AW_TX_CAUSE_END();
        if(AW_ITEM_ROW(&aw_state,win->slot[i])->value<1)win->slot[i]=-1;
    }
}
/* COUNT potions, one after the other (OpenMW Alchemy::create's loop of createSingle): the potion worked out again
 * before each (a skill use may have raised the skill), its own roll; a failed one uses up its ingredients too (OpenMW
 * createSingle); no shared effect: one set used up, failed (OpenMW create). One line and one sound for them all (OpenMW
 * createPotions): the game's success line, with the name and the count when more than one was made; else its failure
 * line. The name is the one Create was pressed with. How many were made. */
static int brew(int count){
    aw_alchemy_slot_t s[AW_ALCHEMY_SLOTS];float factor=0,weight=0;int ready,roll=0,record,i,made=0,failed=0,stop=0;
    char id[32],name[AW_ALCHEMY_NAME],line[96];
    if(!win)return 0;
    Q_strcpy_bounded(name,win->name,sizeof(name));
    id[0]=0;
    AW_TX_DEAL_OPEN();   /* DBG-GOLD-TRANSACTION-LOG-75: the ingredients given, the potions received, one sum */
    for(i=0;i<count && !stop;i++){
        update();slots_of(s);
        ready=AW_AlchemyReady(s,win->quality);
        if(ready!=AW_ALCHEMY_OK && ready!=AW_ALCHEMY_NO_EFFECTS)break;   /* the ingredients ran out */
        /* INVISIBILITY-NEVER-BROKEN-75: a create that is ready ends an Invisibility, once (alchemy.cpp 553-556) */
        if(!i && aw_alchemy_invisibility_break)aw_alchemy_invisibility_break(NULL,"an alchemy try");
        factor=AW_AlchemyFactor(win->skill,win->intelligence,win->luck);
        roll=AW_Roll(100);weight=AW_AlchemyWeight(s);
        if(ready==AW_ALCHEMY_NO_EFFECTS || !AW_AlchemySucceeds(factor,roll,win->nfx)){
            use_up();brews_failed++;failed++;
            Con_Printf("Alchemy: potion failed (roll %d, factor %.1f, %d effects).\n",roll,factor,win->nfx);
            if(ready==AW_ALCHEMY_NO_EFFECTS)stop=1;
            continue;
        }
        record=potion_record(name,weight);
        if(record<0){message("No room for another kind of made potion.");Con_Printf("Alchemy: made items full.\n");break;}
        Q_snprintf(id,sizeof(id),AW_MADE_ITEM_PREFIX "%d",record);
        AW_TX_CAUSE(("alchemy: the potion %s made (OpenMW Alchemy::addPotion)",name));
        if(!AW_ItemAdd(&aw_state,id,1)){AW_TX_CAUSE_END();message("The potion cannot be carried.");break;}
        AW_TX_CAUSE_END();
        use_up();brews++;made++;
        AW_LevelupUse(SKILL_ALCHEMY,USE_CREATE_POTION,1);
    }
    AW_TX_DEAL_CLOSE(("alchemy: %d of %d %s made, %d failed",made,count,name,failed));
    if(made){
        int k;
        AW_AlchemyMadeLine(line,sizeof(line),win->d->text[T_SUCCESS],name,made);
        message(line);notice(win->message);sound(win->d,S_SUCCESS);
        Con_Printf("Alchemy: created %d of %d %s (%s), %d failed: value %d, weight %.2f, last roll %d, factor %.1f;",made,
                   count,name,id,failed,win->value,weight,roll,factor);
        for(k=0;k<win->nfx;k++)Con_Printf(" effect %d arg %d magnitude %d duration %d;",win->fx[k].effect,
                                          win->fx[k].arg==0xFF?-1:win->fx[k].arg,win->fx[k].magnitude,win->fx[k].duration);
        Con_Printf("\n");
    }else if(failed){message(win->d->text[T_FAILED]);notice(win->message);sound(win->d,S_FAIL);}
    refresh();
    return made;
}
/* the count box's OK (aw_worldui.c AW_WorldUICountBox) */
static void brew_count(int count){
    double t0=Sys_FloatTime();
    brew(count);
    last_create_ms=(Sys_FloatTime()-t0)*1000;
}
/* Create (OpenMW AlchemyWindow::onCreateButtonClicked, Alchemy::create): the checks in OpenMW's order (the mortar, two
 * ingredients, the name, a shared effect); then how many: more than one possible opens the count box, 1 to the fewest
 * carried of the chosen ingredients (OpenMW countPotionsToBrew), its OK brews them; one is brewed at once. WANT (the
 * test words' "create N"): that many without the box, at most the fewest carried. 1 made, 2 the box opened, 0 nothing
 * made (the window says why). */
/* how many potions the slots make at most now (OpenMW countPotionsToBrew) */
static int most_now(void){
    aw_alchemy_slot_t s[AW_ALCHEMY_SLOTS];int carried[AW_ALCHEMY_SLOTS],i;
    if(!win)return 0;
    slots_of(s);
    for(i=0;i<AW_ALCHEMY_SLOTS;i++)
        carried[i]=win->slot[i]>=0 && win->slot[i]<AW_ItemCount(&aw_state)?(int)AW_ITEM_ROW(&aw_state,win->slot[i])->value:0;
    return AW_AlchemyMost(s,carried);
}
static int create_want(int want){
    aw_alchemy_slot_t s[AW_ALCHEMY_SLOTS];int ready,most;char question[96];
    if(!win)return 0;
    update();slots_of(s);
    ready=AW_AlchemyReadyNamed(s,win->quality,win->name);
    if(ready==AW_ALCHEMY_NO_MORTAR){message(win->d->text[T_NO_MORTAR]);notice(win->message);return 0;}
    if(ready==AW_ALCHEMY_TOO_FEW){message(win->d->text[T_TOO_FEW]);notice(win->message);return 0;}
    if(ready==AW_ALCHEMY_NO_NAME){message(win->d->text[T_NO_NAME]);notice(win->message);win->focus=1;return 0;}
    if(win->d->set.loaded!=AW_ALCHEMY_SETTINGS_ALL){message("Alchemy settings missing from this image.");return 0;}
    if(ready==AW_ALCHEMY_NO_EFFECTS)return brew(1)>0;
    most=most_now();
    if(want>0)return brew(want<most?want:most)>0;
    if(most>1){
        Q_snprintf(question,sizeof(question),"%s %s?",win->d->text[T_CREATE],win->name);
        if(AW_WorldUICountBox(question,most,brew_count)){win->message[0]=0;return 2;}
    }
    return brew(1)>0;
}
static int create(int want){
    double t0=Sys_FloatTime();int r=create_want(want);
    last_create_ms=(Sys_FloatTime()-t0)*1000;
    return r;
}

static void small(int x,int y,int width,const char *value,int color){
    char clipped[96];int n=(int)strlen(value),limit=width/4;
    if(limit<1)return;
    if(limit>(int)sizeof(clipped)-1)limit=sizeof(clipped)-1;
    if(n>limit)n=limit;
    memcpy(clipped,value,n);clipped[n]=0;
    if(value[n] && n>=3)memcpy(clipped+n-3,"...",3);
    AW_SmallStringColor(x,y,width,clipped,color);
}
extern int (*aw_title_bar)(int x,int y,int w,const char *title);
/* ---- the picture layout (ALCHEMY-WINDOW-V2-ICONS-74) ---- */
/* its picture slots, once: none without the engine's picture part (a fixture) or when the memory says no (the boxes then
 * stay empty, said once on the console) */
static void pictures_open(void){
    if(pics || pics_refused || !aw_alchemy_item_picture)return;
    if(!(pics=(pictures_t *)AW_TryCalloc(1,sizeof(*pics)))){
        pics_refused=1;Con_Printf("Alchemy: not enough memory for the window's pictures (%lu bytes); its boxes stay empty.\n",
                                  (unsigned long)sizeof(*pics));
    }
}
static int box_x(int i){return P_X+i*P_PITCH;}
/* what box K shows (0..3 the apparatus types, 4..7 the slots): the item's id, NULL empty; *COUNT its count carried */
static const char *box_id(int k,long *count){
    int row;
    if(count)*count=0;
    if(k<AW_APPARATUS_TYPES){
        row=pics && win->tool[k][0]?pics->best_row[k]:-1;
        return row>=0 && row<AW_ItemCount(&aw_state)?AW_ITEM_ID(&aw_state,row):NULL;
    }
    row=win->slot[k-AW_APPARATUS_TYPES];
    if(!of_row(row))return NULL;
    if(count)*count=(long)AW_ITEM_ROW(&aw_state,row)->value;
    return AW_ITEM_ID(&aw_state,row);
}
/* a box: its thin frame (the box pipeline's, aw_ui.c AW_UIThinBox, black inside), the item's picture a pixel inside it
 * through the same id map as every item picture (MADE-ITEM-NO-PICTURE-62: aw_worldui_icon_id); an empty one stays empty
 * (OpenMW ItemWidget::setItem with no item: nothing drawn) */
static void box(int k,int x,int y){
    const char *id=box_id(k,NULL);
    if(aw_alchemy_frame)aw_alchemy_frame(x,y,P_BOX,P_BOX,0);
    else AW_UIFill(x,y,P_BOX,P_BOX,AW_UIColor(0,0,0));
    if(!id || !pics || !aw_alchemy_item_picture)return;
    id=aw_worldui_icon_id?aw_worldui_icon_id(id):id;
    (void)aw_alchemy_item_picture(&pics->slot[k],id,x+1,y+1,P_PICTURE,P_PICTURE);
}
/* a short value in a box's bottom right corner, on black, a clear pixel inside the frame (the barter cells' count) */
static void corner(int x,int y,const char *value,int color){
    int n=(int)strlen(value),w;
    if(n>7)n=7;
    w=4*n-1;
    AW_UIFill(x+P_BOX-3-w,y+P_BOX-9,w+2,7,AW_UIColor(0,0,0));
    small(x+P_BOX-2-w,y+P_BOX-8,4*n,value,color);
}
/* the apparatus' quality as the original's information box writes it (OpenMW ToolTips::toString: two decimals, the
 * trailing zeros dropped: 1, 1.2, 0.25) */
static void quality_text(float q,char *out,int size){
    int n;
    Q_snprintf(out,size,"%.2f",q);n=(int)strlen(out);
    while(n>0 && out[n-1]=='0')out[--n]=0;
    if(n>0 && out[n-1]=='.')out[--n]=0;
}
static void draw_boxes(int gold,int muted){
    int i,y;char line[96];long count;
    if(!pics && !pics_refused && aw_alchemy_item_picture){pictures_open();if(pics)refresh();}   /* switched while open */
    small(P_X,P_APPARATUS_Y-7,146,win->d->text[T_APPARATUS],muted);
    for(i=0;i<AW_APPARATUS_TYPES;i++){
        box(i,box_x(i),P_APPARATUS_Y);
        if(win->tool[i][0]){quality_text(win->quality[i],line,sizeof(line));corner(box_x(i),P_APPARATUS_Y,line,gold);}
    }
    small(P_X,P_SLOT_Y-7,146,win->d->text[T_INGREDIENTS],muted);
    for(i=0;i<AW_ALCHEMY_SLOTS;i++){
        box(AW_APPARATUS_TYPES+i,box_x(i),P_SLOT_Y);
        if(box_id(AW_APPARATUS_TYPES+i,&count) && count>1){
            Q_snprintf(line,sizeof(line),"%ld",count);corner(box_x(i),P_SLOT_Y,line,gold);
        }
    }
    /* the potion's effects, as the skill reveals them (the text layout's lines, as many) */
    small(P_X,P_EFFECTS_Y-8,146,win->d->text[T_EFFECTS],muted);
    for(i=0,y=P_EFFECTS_Y;i<win->nfx && y<=P_EFFECTS_LAST;i++){
        char name[48];
        if(!AW_AlchemyPotionVisible(win->skill,win->d->set.wort,i))continue;
        effect_name(win->d,&win->fx[i],name,sizeof(name));
        Q_snprintf(line,sizeof(line),"%s %u for %us",name,(unsigned)win->fx[i].magnitude,(unsigned)win->fx[i].duration);
        small(P_X+4,y,142,line,gold);y+=P_LINE;
    }
    if(!win->nfx && win->nkeys)small(P_X+4,P_EFFECTS_Y,142,"(too weak to keep an effect)",muted);
}
static void draw(void){
    int gold=AW_UIColor(223,199,144),muted=AW_UIColor(150,135,104),bright=AW_UIColor(255,244,214),i,y;char line[96];
    if(!win)return;
    AW_UIFill(0,0,320,200,AW_UIColor(0,0,0));AW_UIBox(2,2,316,196);
    AW_UISmallBegin();
    if(!aw_title_bar || !aw_title_bar(6,6,308,AW_StatsSkillName(SKILL_ALCHEMY)))AW_UITextCentred(6,6,308,12,AW_StatsSkillName(SKILL_ALCHEMY),gold);
    AW_UISmallEnd();
    AW_UIBox(4,18,156,152);AW_UIBox(160,18,156,152);
    if(pictures())draw_boxes(gold,muted);
    else{
    /* THE TEXT LAYOUT (the default) */
    /* the apparatus, best of each type */
    small(8,22,148,win->d->text[T_APPARATUS],muted);
    for(i=0;i<AW_APPARATUS_TYPES;i++){
        if(win->tool[i][0])Q_snprintf(line,sizeof(line),"%s (%.1f)",win->tool[i],win->quality[i]);
        else Q_snprintf(line,sizeof(line),"-");
        small(12,30+i*8,144,line,win->tool[i][0]?gold:muted);
    }
    /* the four slots */
    small(8,W_SLOT_Y-8,148,win->d->text[T_INGREDIENTS],muted);
    for(i=0;i<AW_ALCHEMY_SLOTS;i++){
        const ingredient_t *g=of_row(win->slot[i]);
        Q_snprintf(line,sizeof(line),"%d  %s",i+1,g?g->name:"-");
        small(12,W_SLOT_Y+i*8,144,line,g?gold:muted);
    }
    /* the potion's effects, as the skill reveals them */
    small(8,108,148,win->d->text[T_EFFECTS],muted);
    for(i=0,y=116;i<win->nfx && y<=164;i++){
        char name[48];
        if(!AW_AlchemyPotionVisible(win->skill,win->d->set.wort,i))continue;
        effect_name(win->d,&win->fx[i],name,sizeof(name));
        Q_snprintf(line,sizeof(line),"%s %u for %us",name,(unsigned)win->fx[i].magnitude,(unsigned)win->fx[i].duration);
        small(12,y,144,line,gold);y+=8;
    }
    if(!win->nfx && win->nkeys)small(12,116,144,"(too weak to keep an effect)",muted);
    }
    /* BOTH LAYOUTS from here */
    /* the carried ingredients, each with its picture as the inventory's rows draw theirs (ALCHEMY-NAME-AND-REPEAT-74) */
    small(W_LIST_X,22,140,win->d->text[T_INGREDIENTS],muted);
    if(!win->n)small(W_LIST_X+4,W_LIST_Y,136,"None carried.",muted);
    for(i=0;i<W_VISIBLE && win->top+i<win->n;i++){
        int r=win->top+i,used=0,k,y0=W_LIST_Y+i*W_ROW;
        for(k=0;k<AW_ALCHEMY_SLOTS;k++)used|=win->slot[k]==win->list[r].row;
        if(r==win->sel)AW_UIFill(W_LIST_X-2,y0,W_SCROLL_X-W_LIST_X,W_ROW,AW_UIColor(44,36,20));
        AW_WorldUIRowPicture(i,AW_ITEM_ID(&aw_state,win->list[r].row),W_LIST_X,y0);
        Q_snprintf(line,sizeof(line),"%s%s (%ld)",used?"* ":"",win->list[r].name,(long)AW_ITEM_ROW(&aw_state,win->list[r].row)->value);
        small(W_LIST_X+W_PICTURE+2,y0+5,W_SCROLL_X-W_LIST_X-W_PICTURE-4,line,r==win->sel?bright:gold);
    }
    if(win->n>W_VISIBLE)AW_UIScrollbar(W_SCROLL_X,W_LIST_Y,W_VISIBLE*W_ROW,win->n,W_VISIBLE,win->top);
    /* the selected ingredient's effects: a slot the skill does not reveal is "?" */
    if(win->n && win->sel<win->n){
        const ingredient_t *g=&win->list[win->sel];
        for(i=0;i<4;i++){
            char name[48];
            if(g->e[i].effect==AW_ALCHEMY_NO_EFFECT)continue;
            if(AW_AlchemyIngredientVisible(win->skill,win->d->set.wort,i))effect_name(win->d,&g->e[i],name,sizeof(name));
            else Q_snprintf(name,sizeof(name),"?");
            small(W_LIST_X+4,W_LIST_Y+W_VISIBLE*W_ROW+4+i*8,136,name,muted);
        }
    }
    /* the name box: the field lit while the keys type into it, the name as suggested marked (the first key replaces
     * it), the caret at its end */
    Q_snprintf(line,sizeof(line),"%s:",win->d->text[T_NAME]);
    small(8,W_NAME_Y,W_NAME_X-10,line,muted);
    AW_UIFill(W_NAME_X-2,W_NAME_Y-2,W_NAME_W,9,win->focus?AW_UIColor(48,39,22):AW_UIColor(29,23,17));
    if(win->focus && win->fresh && win->name[0])AW_UIFill(W_NAME_X-1,W_NAME_Y-1,(int)strlen(win->name)*4+1,7,AW_UIColor(92,74,40));
    Q_snprintf(line,sizeof(line),"%s%s",win->name,win->focus?"_":"");
    small(W_NAME_X,W_NAME_Y,W_NAME_W-4,line,win->focus?bright:gold);
    small(8,W_BUTTON_Y,196,win->message[0]?win->message:win->focus?W_HINT_NAME:W_HINT_LIST,muted);
    /* the buttons: a filled field with the game's word (the ornate box frame left no room for the text) */
    AW_UIFill(W_CREATE_X,W_BUTTON_Y-2,W_BUTTON_W,9,AW_UIColor(48,39,22));small(W_CREATE_X+4,W_BUTTON_Y,W_BUTTON_W-6,win->d->text[T_CREATE],gold);
    AW_UIFill(W_CANCEL_X,W_BUTTON_Y-2,W_BUTTON_W,9,AW_UIColor(48,39,22));small(W_CANCEL_X+4,W_BUTTON_Y,W_BUTTON_W-6,win->d->text[T_CANCEL],gold);
}
/* a typed key as the keyboard gives it with Shift held (keys.c's shift table, as the console's) */
extern int shift_down,keyshift[256];
static int typed(int k){return shift_down && k>=0 && k<256?keyshift[k]:k;}
/* the name box's keys (its focus): a character typed (the first replaces the name as suggested), Backspace or Del
 * erases, Enter is Create (OpenMW: the name field's Enter accepts); the list's arrows give the keys back to the list.
 * 1 when the key was the box's. */
static int name_key(int k){
    if(k==K_ENTER){create(0);return 1;}
    if(k==K_BACKSPACE || k==K_DEL){AW_AlchemyNameType(win->name,&win->fresh,0,1);return 1;}
    if(k==K_UPARROW || k==K_DOWNARROW || k==K_PGUP || k==K_PGDN || k==K_MWHEELUP || k==K_MWHEELDOWN){win->focus=0;return 0;}
    if(k>=32 && k<127){AW_AlchemyNameType(win->name,&win->fresh,typed(k),0);return 1;}
    return k!=K_MOUSE1;
}
static int key(int k,int mouse_x,int mouse_y){
    int top;
    if(!win)return 0;
    if(k==K_TAB){win->focus=!win->focus;return 1;}
    if(win->focus && name_key(k))return 1;
    if(!win->focus){
        if(k==K_UPARROW || k=='w' || k==K_MWHEELUP)win->sel--;
        if(k==K_DOWNARROW || k=='s' || k==K_MWHEELDOWN)win->sel++;
        if(k==K_PGUP)win->sel-=W_VISIBLE;
        if(k==K_PGDN)win->sel+=W_VISIBLE;
        if(k==K_ENTER || k=='e')add(win->sel);
        if(k>='1' && k<='4')take_out(k-'1');
        if(k==K_BACKSPACE || k==K_DEL){int i;for(i=AW_ALCHEMY_SLOTS-1;i>=0 && win->slot[i]<0;i--);take_out(i);}
        if(k=='c')create(0);
    }
    if(k==K_MOUSE1){
        if(mouse_y>=W_BUTTON_Y-2 && mouse_y<W_BUTTON_Y+8){
            if(mouse_x>=W_CREATE_X && mouse_x<W_CREATE_X+W_BUTTON_W){create(0);return 1;}
            if(mouse_x>=W_CANCEL_X && mouse_x<W_CANCEL_X+W_BUTTON_W)return 0;
        }
        /* the name box takes the keys when clicked; a click anywhere else gives them back to the list */
        if(mouse_x>=W_NAME_X-2 && mouse_x<W_NAME_X-2+W_NAME_W && mouse_y>=W_NAME_Y-2 && mouse_y<W_NAME_Y+7){win->focus=1;return 1;}
        win->focus=0;
        top=AW_UIScrollHit(mouse_x,mouse_y,W_SCROLL_X,W_LIST_Y,W_VISIBLE*W_ROW,win->n,W_VISIBLE,win->top);
        if(top>=0){win->top=top;return 1;}
        if(mouse_x>=W_LIST_X && mouse_x<W_SCROLL_X && mouse_y>=W_LIST_Y && mouse_y<W_LIST_Y+W_VISIBLE*W_ROW){
            int r=win->top+(mouse_y-W_LIST_Y)/W_ROW;
            if(r<win->n){win->sel=r;add(r);}
        }
        if(pictures()){
            /* the picture layout: a slot's box (OpenMW onIngredientSelected); the apparatus boxes take no click, as the
             * text layout's lines (the best carried of each type is always the one used; OpenMW onApparatusSelected
             * takes a piece out, or offers the carried ones of the type for an empty box: not built) */
            int b=mouse_x>=P_X?(mouse_x-P_X)/P_PITCH:-1;
            if(b>=0 && b<AW_ALCHEMY_SLOTS && mouse_x<box_x(b)+P_BOX && mouse_y>=P_SLOT_Y && mouse_y<P_SLOT_Y+P_BOX)take_out(b);
        }else if(mouse_x>=8 && mouse_x<156 && mouse_y>=W_SLOT_Y && mouse_y<W_SLOT_Y+AW_ALCHEMY_SLOTS*8)take_out((mouse_y-W_SLOT_Y)/8);
    }
    if(win->focus)return 1;
    if(win->sel>=win->n)win->sel=win->n-1;
    if(win->sel<0)win->sel=0;
    if(win->sel<win->top)win->top=win->sel;
    if(win->sel>=win->top+W_VISIBLE)win->top=win->sel-W_VISIBLE+1;
    return 1;
}
static void closed(void){
    if(!win)return;
    free(pics);pics=NULL;pics_refused=0;   /* the picture layout's slots (ALCHEMY-WINDOW-V2-ICONS-74) */
    free(win->list);free(win->d);free(win);win=NULL;
}
static void open_window(void){
    double t0=Sys_FloatTime();int i;unsigned long bytes;
    if(win)return;
    if(!(win=(window_t *)AW_TryCalloc(1,sizeof(*win))) || !(win->d=data_load())){
        closed();Con_Printf("Alchemy: not enough memory for the window.\n");return;
    }
    for(i=0;i<AW_ALCHEMY_SLOTS;i++)win->slot[i]=-1;
    if(pictures())pictures_open();   /* before the read, which notes the carried apparatus' rows in it */
    refresh();
    if(!AW_WorldUIOpenPanel(draw,key,closed)){
        Con_Printf("Alchemy: the window cannot open now (close the console or other window first).\n");closed();return;
    }
    win->open_ms=(Sys_FloatTime()-t0)*1000;
    bytes=(unsigned long)(sizeof(*win)+sizeof(*win->d)+(unsigned long)win->capacity*sizeof(*win->list));
    /* the list's pictures cost nothing more: they are drawn from the inventory's own row slots (aw_icons.c, resident);
     * the picture layout's boxes hold their pictures in the window's own slots */
    if(!pics)Con_Printf("Alchemy window: %d ingredients, %d apparatus carried; %lu bytes while open (the pictures in the "
               "inventory's row slots); opened in %.0f ms.\n",
               win->n,win->tools,bytes,
               win->open_ms);
    else Con_Printf("Alchemy window: %d ingredients, %d apparatus carried; %lu bytes while open, the picture layout (the "
                    "list's pictures in the inventory's row slots, the %d boxes' in %lu bytes of its own); opened in %.0f ms.\n",
                    win->n,win->tools,bytes+(unsigned long)sizeof(*pics),P_BOXES,(unsigned long)sizeof(*pics),win->open_ms);
}
static int use_item(const aw_inventory_item_t *it){
    double t0=Sys_FloatTime();int r=0;
    if(!it || !(it->flags&AW_INV_ALCHEMY))return 0;
    switch(it->alchemy_kind){
    case AW_ALCHEMY_POTION:r=drink(it);break;
    case AW_ALCHEMY_INGREDIENT:r=eat(it);break;
    case AW_ALCHEMY_APPARATUS:return AW_StateGet(&aw_state,AW_ITEM,it->id)>0?2:0;
    }
    last_use_ms=(Sys_FloatTime()-t0)*1000;
    return r;
}

/* ---- aw_inventory use "ID" / aw_inventory alchemy ... (test words) ---- */
static int command(void){
    aw_inventory_item_t it;
    if(cmd_source!=src_command || Cmd_Argc()<2)return 0;
    if(!Q_strcasecmp(Cmd_Argv(1),"use") && Cmd_Argc()==3){
        int r;
        if(!sv.active || svs.maxclients!=1){Con_Printf("Start or load a game first.\n");return 1;}
        if(!AW_InventoryRead(Cmd_Argv(2),&it) || AW_StateGet(&aw_state,AW_ITEM,it.id)<1){Con_Printf("Diagnostic use refused: not carried.\n");return 1;}
        if(!AW_InventoryUsable(&it)){Con_Printf("Diagnostic use refused: %s is not a potion, ingredient or apparatus.\n",it.id);return 1;}
        r=use_item(&it);
        if(r==2)open_window();
        Con_Printf("DIAGNOSTIC use %s: %s.\n",it.id,r==2?"alchemy window":r?"done":"refused");
        return 1;
    }
    if(Q_strcasecmp(Cmd_Argv(1),"alchemy"))return 0;
    if(Cmd_Argc()>=3 && !Q_strcasecmp(Cmd_Argv(2),"status")){
        int i;
        Con_Printf("Alchemy: %d drunk, %d eaten (%d without effect), %d potions made, %d failed; made items %d; an item "
                   "record %d bytes; last use %.1f ms, last create %.1f ms.\n",(int)drinks,(int)meals,(int)meals_empty,
                   (int)brews,(int)brews_failed,AW_MadeItemCount(),(int)sizeof(aw_inventory_item_t),last_use_ms,last_create_ms);
        if(!win){Con_Printf("Alchemy window: closed.\n");return 1;}
        Con_Printf("Alchemy window: skill %.0f, Intelligence %.0f, Luck %.0f, factor %.1f; %d ingredients carried.\n",win->skill,
                   win->intelligence,win->luck,AW_AlchemyFactor(win->skill,win->intelligence,win->luck),win->n);
        for(i=0;i<AW_APPARATUS_TYPES;i++)Con_Printf("  apparatus %d: %s %.2f\n",i,win->tool[i][0]?win->tool[i]:"-",win->quality[i]);
        for(i=0;i<AW_ALCHEMY_SLOTS;i++){const ingredient_t *g=of_row(win->slot[i]);Con_Printf("  slot %d: %s\n",i+1,g?g->name:"-");}
        for(i=0;i<win->nfx;i++){
            char name[48];effect_name(win->d,&win->fx[i],name,sizeof(name));
            Con_Printf("  effect %d: %s, %u for %u s%s\n",i,name,(unsigned)win->fx[i].magnitude,(unsigned)win->fx[i].duration,
                       AW_AlchemyPotionVisible(win->skill,win->d->set.wort,i)?"":" (not revealed)");
        }
        Con_Printf("  name %s, value %d\n",win->name[0]?win->name:"-",win->value);
        Con_Printf("  name box: %s, %s; most %d\n",win->focus?"typing":"not typing",win->fresh?"as suggested":"typed",
                   most_now());
        /* ALCHEMY-WINDOW-V2-ICONS-74: the layout, and in the picture layout what each box shows */
        if(!pictures())Con_Printf("  layout: text\n");
        else{
            Con_Printf("  layout: pictures, %s",pics?"the boxes":"no picture slots; the boxes");
            for(i=0;i<P_BOXES;i++){const char *id=box_id(i,NULL);Con_Printf("%s %s",i==AW_APPARATUS_TYPES?";":"",id?id:"-");}
            Con_Printf("\n");
        }
        return 1;
    }
    if(!win){Con_Printf("Alchemy: the window is not open (aw_inventory use an apparatus first).\n");return 1;}
    if(Cmd_Argc()==4 && !Q_strcasecmp(Cmd_Argv(2),"add")){
        int i;
        for(i=0;i<win->n && AW_InventoryCompare(AW_ITEM_ID(&aw_state,win->list[i].row),Cmd_Argv(3));i++);
        if(i==win->n){Con_Printf("Alchemy: %s is not a carried ingredient.\n",Cmd_Argv(3));return 1;}
        win->sel=i;Con_Printf("DIAGNOSTIC alchemy add %s: %s.\n",Cmd_Argv(3),add(i)?"in a slot":win->message[0]?win->message:"refused");
        return 1;
    }
    if(Cmd_Argc()==4 && !Q_strcasecmp(Cmd_Argv(2),"remove")){take_out(Q_atoi(Cmd_Argv(3))-1);return 1;}
    /* the name box's text as if typed (ALCHEMY-NAME-AND-REPEAT-74): kept until the suggestion changes */
    if(Cmd_Argc()==4 && !Q_strcasecmp(Cmd_Argv(2),"name")){
        const char *p=Cmd_Argv(3);int fresh=1;
        win->name[0]=0;
        for(;*p;p++)AW_AlchemyNameType(win->name,&fresh,(unsigned char)*p,0);
        win->fresh=0;
        Con_Printf("DIAGNOSTIC alchemy name: %s.\n",win->name[0]?win->name:"(empty)");
        return 1;
    }
    /* Create as its button (the count box when more than one can be made), or N at once (at most the fewest carried) */
    if((Cmd_Argc()==3 || Cmd_Argc()==4) && !Q_strcasecmp(Cmd_Argv(2),"create")){
        int want=Cmd_Argc()==4?Q_atoi(Cmd_Argv(3)):0,r;unsigned long before=brews;
        if(Cmd_Argc()==4 && want<1){Con_Printf("aw_inventory alchemy create needs a count of 1 or more.\n");return 1;}
        r=create(want);
        if(r==2)Con_Printf("DIAGNOSTIC alchemy create: count box open, 1 to %d.\n",most_now());
        else Con_Printf("DIAGNOSTIC alchemy create: %s.\n",r?"made":win->message[0]?win->message:"refused");
        if(r==1)Con_Printf("DIAGNOSTIC alchemy made %lu.\n",brews-before);
        return 1;
    }
    if(Cmd_Argc()==3 && !Q_strcasecmp(Cmd_Argv(2),"close")){AW_WorldUIClose();return 1;}
    Con_Printf("aw_inventory alchemy add \"ID\" | remove N | name \"TEXT\" | create [N] | status | close\n");
    return 1;
}
static void open_hook(void){open_window();}
/* ---- dbg consume ID (DBG-CONSUME-73): one carried potion or ingredient used as the inventory window's Use does
 * (aw_worldui.c inventory_action 3: the same hook, aw_worldui_use, and so the same rules: a potion drunk with its
 * effects, an ingredient eaten with the Alchemy roll and the skill's use, the item taken first, the sound), without the
 * window. Refused with nothing changed: an id no item of the game has; an item not carried (with the hint dbg give
 * ID); an item that is not a potion or an ingredient (not consumable: the window offers no Drink or Eat for it). The
 * count, health, magicka and fatigue before and after on the console (an effect over time goes on after the line);
 * the last line says OK or REFUSED, so a scripted run reads it (a refusal stops the run). Scrolls are not used here. */
static void stats_line(char *out,int size){
    float fatigue_max=0,fatigue=AW_CombatPlayerFatigue(&fatigue_max);
    Q_snprintf(out,size,"health %.0f/%.0f, magicka %.0f/%.0f, fatigue %.0f/%.0f",sv_player?sv_player->v.health:0,
               aw_character.maximum[0],aw_character.current[1],aw_character.maximum[1],fatigue,fatigue_max);
}
static void consume_command(void){
    aw_inventory_item_t it;const char *id;int before,after,r;char was[128],now[128];
    if(Cmd_Argc()!=2){Con_Printf("dbg consume: REFUSED: usage: dbg consume ITEM_ID (a carried potion or ingredient)\n");return;}
    id=Cmd_Argv(1);
    if(!sv.active || svs.maxclients!=1 || !sv_player){Con_Printf("dbg consume: REFUSED: start or load a game first\n");return;}
    if(!AW_InventoryRead(id,&it)){Con_Printf("dbg consume: REFUSED: %s is not in the inventory: no item of the game has that "
                                             "id\n",id);return;}
    if((before=AW_StateGet(&aw_state,AW_ITEM,it.id))<1){
        Con_Printf("dbg consume: REFUSED: %s is not in the inventory; dbg give %s gives it\n",it.id,it.id);return;}
    if(!aw_worldui_use || !AW_INV_USABLE_KIND(&it) ||
       (it.alchemy_kind!=AW_ALCHEMY_POTION && it.alchemy_kind!=AW_ALCHEMY_INGREDIENT)){
        Con_Printf("dbg consume: REFUSED: %s (%s) is not consumable: not a potion or an ingredient\n",it.name,it.id);return;}
    stats_line(was,sizeof(was));
    r=aw_worldui_use(&it);
    after=AW_StateGet(&aw_state,AW_ITEM,it.id);stats_line(now,sizeof(now));
    if(r!=1){Con_Printf("dbg consume: REFUSED: %s (%s) cannot be used now (the window says: Cannot use this item now); "
                        "carried %d -> %d\n",it.name,it.id,before,after);return;}
    AW_DebugUse(AW_DEBUG_USE_ITEMS);   /* SAVE-ANCESTRY-75: the debug-use mark: an item used up by command */
    Con_Printf("dbg consume: %s %s (%s): carried %d -> %d; before: %s; after: %s\n",
               it.alchemy_kind==AW_ALCHEMY_POTION?"drank":"ate",it.name,it.id,before,after,was,now);
    /* CONSUME-SHORTCUT-INCONSISTENT-75: the window's Use without the window, or what opening it asks: the consume
     * shortcut (tools/macro_library.py), as aw_inventory use is; before, this line called it full gameplay */
    Con_Printf("dbg consume: OK (kind: the consume shortcut: the inventory window's Use without the window)\n");
}
/* MADE-ITEM-NO-PICTURE-62: the picture of a made item (a made potion, an enchanted item) is its base item's: the
 * picture table is keyed by the masters' ids, aw_made_N has none */
static const char *icon_id(const char *id){
    const aw_made_item_t *m;size_t n=sizeof(AW_MADE_ITEM_PREFIX)-1;
    if(!id || strncmp(id,AW_MADE_ITEM_PREFIX,n) || !(m=AW_MadeItemAt(atoi(id+n))) || !m->base[0])return id;
    return m->base;
}
/* ---- NPC-DRINK-POTIONS-74: a fighter's potions (aw_combat.c weighs and drinks them; its hooks, declared there and
 * here, not in aw_combat.h, which the CHIM world stage keys). OpenMW 0.53 (read, not copied): mwclass/actor.cpp consume
 * 79-92 and spellcasting.cpp cast(Potion) 315-328 (every effect on the drinker), the same path as the player's drink
 * above; the Drink sound (mwclass/potion.cpp 127-129, the potion's use) at the drinker's place. ---- */
extern int (*aw_combat_potion_effects)(int item,aw_spell_effect_t *e,aw_mgef_t *m,int max);
extern int (*aw_combat_potion_drink)(struct edict_s *e,const aw_spell_effect_t *fx,const aw_mgef_t *m,int n);
static char drink_sound[40];static int drink_sound_read;   /* the Drink sound's file, read from the settings once */
/* the effects of the item of AITM row ITEM when its catalogue row is a potion, as the player's drink takes them
 * (spell_effect: Self, magnitude min = max) with their records' flags and base costs; how many (at most MAX), 0 none */
static int npc_potion_effects(int item,aw_spell_effect_t *e,aw_mgef_t *m,int max){
    char id[64];aw_inventory_item_t it;int i,n;
    if(max<1 || !AW_ActorItemId(item,id,sizeof(id)) || !AW_InventoryRead(id,&it) || it.alchemy_kind!=AW_ALCHEMY_POTION)
        return 0;
    n=it.alchemy_count<AW_INV_ALCHEMY_EFFECTS?it.alchemy_count:AW_INV_ALCHEMY_EFFECTS;
    if(n>max)n=max;
    for(i=0;i<n;i++){spell_effect(&it.alchemy[i],&e[i]);if(!AW_ActorMagicEffect(e[i].effect,&m[i]))memset(&m[i],0,sizeof(m[i]));}
    return n;
}
/* the N effects land on the fighter E (Self, an item's source) as the player's drink lands them; the Drink sound at its
 * place (the auto channel: no other sound of it is cut); how many landed, -1 none could */
static int npc_potion_drink(edict_t *e,const aw_spell_effect_t *fx,const aw_mgef_t *m,int n){
    int landed;sfx_t *sfx;
    if(!e || e->free || !fx || !m || n<1)return -1;
    landed=AW_MwscriptLand(e,fx,m,n,AW_RANGE_SELF,AW_EFFECT_SOURCE_ITEM);
    if(!drink_sound_read){
        data_t *d=data_load();drink_sound_read=1;
        if(d)Q_strcpy_bounded(drink_sound,d->sound[S_DRINK],sizeof(drink_sound));
        free(d);
    }
    if(drink_sound[0] && (sfx=S_PrecacheSound(drink_sound))!=NULL)S_StartSound(NUM_FOR_EDICT(e),0,sfx,e->v.origin,1,1);
    return landed;
}
void AW_AlchemyInit(void){
    aw_combat_potion_effects=npc_potion_effects;aw_combat_potion_drink=npc_potion_drink;   /* NPC-DRINK-POTIONS-74 */
    aw_inventory_use=use_item;aw_inventory_command=command;
    aw_worldui_use=use_item;aw_worldui_alchemy_open=open_hook;aw_worldui_icon_id=icon_id;
    aw_worldui_alchemy_lines=alchemy_lines;   /* INVENTORY-ITEM-INFO-67 */
    Cmd_AddCommand("aw_consume",consume_command);   /* dbg consume (DBG-CONSUME-73) */
}
