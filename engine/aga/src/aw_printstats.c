/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg printstats and dbg printinventory (DBG-PRINT-INVENTORY-STATS-77; aw_printstats.h, docs/AMIWIND_CONSOLE_COMMANDS.md):
 * the whole character and the whole inventory, read where the game keeps them, printed in sections, with the same
 * facts as key lines (KEY=VALUE) into the log for a line by line compare after a save and its load (SAVE-STATE-PARITY-73).
 *
 * Read only: nothing here changes the game, casts, rolls, reads a save or writes one. What it reads: the Stats window's
 * sheet (aw_statswin.c AW_StatsSheet, the standing from the dialogue table as the window has it), the character record
 * (aw_character), the player's spell list and the table's spell rows (aw_actorstate.c), the made spells, the selected
 * spell and the powers used (aw_cast.c; the powers from their named facts, as the saved game keeps them), the active
 * effects (aw_effects.c, every entry on the player), the standing and the stolen marks (aw_pcstanding.c, aw_ledger.c),
 * the game's Mark (aw_spellmark.c), the breath (its named fact, aw_breath.c), the item table and its copies
 * (aw_state.c), the catalogue records (aw_inventory.c), the filled soul gems (aw_actorstate.c), the place as dbg mark
 * reads it (aw_dbgmark.c AW_DbgMarkPlace). The chance to cast each spell now is OpenMW's rule as the cast rolls it
 * (aw_cast.c AW_CastChanceNow, here for every spell: aw_cast_rules.c).
 *
 * Cost: nothing a frame and nothing held while no command runs (two pointers, the marks, NULL). A command takes one
 * block for its work (the sheet, the spell rows, the effect records read once) and gives it back; a mark keeps its key
 * lines (tens of kilobytes) until clear. */
#include <stdarg.h>
#include "quakedef.h"
#include "amiwind_version.h"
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
#include "aw_tryalloc.h"

/* declared here, so no shared header changes (aw_combat.h is in the world stage's key) */
float AW_CombatPlayerFatigue(float *maximum);   /* aw_combat.h */
int AW_SaveGameLabel(char *out,int size);       /* aw_save.c: the save this game was last loaded from or written to */

#define SPELLS AW_ACTOR_SPELLS
/* the console: the readable lines (the key lines into DEBUG.TXT beside them); the key lines (which the console copies
 * into DEBUG.TXT itself); nothing (a compare: its differences and its verdict only, the key lines into DEBUG.TXT) */
enum {SHOW_LINES,SHOW_KEYS,SHOW_NONE};
typedef struct {
    const char *prefix,*command;   /* "stats" / "inv"; "printstats" / "printinventory" */
    int show;                      /* SHOW_*: what the console gets */
    char *buf;long used,cap;int full;   /* the key lines collected (mark, compare); NULL none */
    long lines;
    char section[24],record[AW_PRINT_KEY];
    char human[AW_PRINT_LINE];int hn;
    uint32_t seen[128];int seen_n;   /* this section's record keys (a second of a key is KEY_2) */
    int width;
    aw_stats_sheet_t sheet;
    int held[SPELLS],nheld;
    aw_mgef_t mgef[AW_EFFECT_COUNT],unknown;unsigned char mgef_read[AW_EFFECT_COUNT];
    aw_cast_keep_t keep;float hours;
    float value,copies;            /* the inventory's totals */
    int kinds,stance;              /* the inventory: the kinds carried; the hands (AW_STANCE_*) */
} pr_t;
static pr_t *pr;
static char *marks[2];static long mark_bytes[2];   /* the marks: [0] printstats, [1] printinventory */

/* ---- the lines ---- */
static void human_flush(void){
    if(pr->hn && pr->show==SHOW_LINES)Con_Printf("%s\n",pr->human);
    pr->hn=0;pr->human[0]=0;
}
static void human_add(const char *text){
    int n=(int)strlen(text);
    if(pr->hn+n>=(int)sizeof(pr->human))n=(int)sizeof(pr->human)-1-pr->hn;
    if(n<=0)return;
    memcpy(pr->human+pr->hn,text,(size_t)n);pr->hn+=n;pr->human[pr->hn]=0;
}
static void say(const char *fmt,...){
    char text[AW_PRINT_LINE];va_list ap;
    va_start(ap,fmt);vsnprintf(text,sizeof(text),fmt,ap);va_end(ap);
    human_flush();human_add(text);human_flush();
}
static void collect(const char *line,int n){
    if(!pr->buf || pr->full)return;
    if(pr->used+n+2>pr->cap){
        long cap=pr->cap*2;char *more;
        if(cap>AW_PRINT_MARK_BYTES)cap=AW_PRINT_MARK_BYTES;
        if(pr->used+n+2>cap || !(more=(char *)AW_TryRealloc(pr->buf,(unsigned long)cap))){pr->full=1;return;}
        pr->buf=more;pr->cap=cap;
    }
    memcpy(pr->buf+pr->used,line,(size_t)n);pr->used+=n;pr->buf[pr->used++]='\n';pr->buf[pr->used]=0;
}
/* the key line of FIELD with VALUE */
static void key_line(const char *field,const char *value){
    char line[AW_PRINT_LINE];int n;
    n=snprintf(line,sizeof(line),"%s.%s%s%s.%s=%s",pr->prefix,pr->section,pr->record[0]?".":"",pr->record,field,value);
    if(n<0)return;
    if(n>=(int)sizeof(line))n=(int)sizeof(line)-1;
    for(;n>0 && (line[n-1]=='\n' || line[n-1]=='\r');n--)line[n-1]=0;
    if(pr->show==SHOW_KEYS)Con_Printf("%s\n",line);
    else{AW_LogWrite(AW_LOG_DEBUG,line);AW_LogWrite(AW_LOG_DEBUG,"\n");}
    collect(line,n);pr->lines++;
}
/* a fact: its key line, and LABEL (NULL: none, the key line only; "": the value alone) with its value on the line */
static void kv(const char *field,const char *label,const char *fmt,...) __attribute__((format(printf,3,4)));
static void kv(const char *field,const char *label,const char *fmt,...){
    char value[200];va_list ap;
    va_start(ap,fmt);vsnprintf(value,sizeof(value),fmt,ap);va_end(ap);
    key_line(field,value);
    if(!label)return;
    if(pr->hn && label[0]!=',')human_add(" ");
    if(label[0]){human_add(label);if(label[strlen(label)-1]!=' ')human_add(" ");}   /* "  ": an indent alone */
    human_add(value);
}
/* a record id: the key line its own value, the readable line "(ID)" */
static void kv_id(const char *field,const char *id){
    key_line(field,id);
    human_add(" (");human_add(id);human_add(")");
}
/* a section: its key, and the rule line with HEADING (NULL: the key alone, the header) */
static void section(const char *key,const char *heading){
    char rule[AW_PRINT_LINE];
    human_flush();
    Q_strcpy_bounded(pr->section,key,sizeof(pr->section));pr->record[0]=0;pr->seen_n=0;
    if(heading){AW_PrintRule(rule,sizeof(rule),pr->width,0,heading);say("%s",rule);}
}
/* a record of the section: its key from TEXT (a second of it KEY_2, ...), the readable line opened with LABEL */
static void record(const char *text,const char *label){
    char key[AW_PRINT_KEY];uint32_t h=2166136261u;int i,same=1;const char *s;
    human_flush();
    AW_PrintKeyWord(text,key,sizeof(key)-12);
    for(s=key;*s;s++)h=(h^(unsigned char)*s)*16777619u;
    for(i=0;i<pr->seen_n;i++)if(pr->seen[i]==h)same++;
    if(pr->seen_n<(int)(sizeof(pr->seen)/sizeof(pr->seen[0])))pr->seen[pr->seen_n++]=h;
    if(same>1)snprintf(key+strlen(key),12,"_%d",same);
    Q_strcpy_bounded(pr->record,key,sizeof(pr->record));
    if(label){human_add("  ");human_add(label);}
}
/* a part of the record under it: a key path below the record (an effect of a spell, a copy of an item); a record's
 * key is at most AW_PRINT_KEY - 12 bytes (record), so a part of up to 11 fits after it */
static void part(const char *key,const char *label){
    int n,k;char *dot;
    human_flush();
    if((dot=strchr(pr->record,'.'))!=NULL)*dot=0;   /* the part before replaced */
    n=(int)strlen(pr->record);
    if(n+1<(int)sizeof(pr->record)){
        pr->record[n++]='.';
        for(k=0;key[k] && n<(int)sizeof(pr->record)-1;k++)pr->record[n++]=key[k];
        pr->record[n]=0;
    }
    if(label){human_add("    ");human_add(label);}
}
static void part_end(void){char *dot=strchr(pr->record,'.');human_flush();if(dot)*dot=0;}

/* ---- what the game has ---- */
static edict_t *player(void){
    return sv.active && svs.clients && svs.clients[0].edict?svs.clients[0].edict:NULL;
}
static const aw_mgef_t *mgef(int effect){
    if(effect<0 || effect>=AW_EFFECT_COUNT){
        memset(&pr->unknown,0,sizeof(pr->unknown));
        snprintf(pr->unknown.name,sizeof(pr->unknown.name),"Effect %d",effect);
        return &pr->unknown;
    }
    if(!pr->mgef_read[effect]){
        pr->mgef_read[effect]=1;
        if(!AW_ActorMagicEffect(effect,&pr->mgef[effect]) || !pr->mgef[effect].name[0])
            snprintf(pr->mgef[effect].name,sizeof(pr->mgef[effect].name),"Effect %d",effect);
    }
    return &pr->mgef[effect];
}
/* the attribute or the skill an effect names ("" none) */
static const char *arg_name(int effect,int arg){
    int group=-1;
    AW_EffectKind(effect,&group);
    if(arg<0 || arg==AW_EFFECT_NO_ARG)return "";
    if(group==0 && arg<8)return AW_StatsAttributeName(arg);
    if(group==4 && arg<27)return AW_StatsSkillName(arg);
    return "";
}
static const char *spell_kind(int type){
    static const char *kinds[]={"spell","ability","blight","disease","curse","power"};
    return type>=0 && type<6?kinds[type]:"spell";
}
static const char *range_name(int range){return range==AW_RANGE_SELF?"Self":range==AW_RANGE_TOUCH?"Touch":"Target";}
/* the readable time: "permanent", "12 s", "3 min 5 s" (the active effects list's own words, aw_fxrow_rules.c) */
static void time_text(float seconds,char *out,int size){AW_FxTimeText(seconds,out,size);}
/* SPELL's effects (N of E) under the record, each with its range, magnitude, duration and area */
static void effects_of(const aw_spell_effect_t *e,int n){
    int i,group;char key[12],text[12];const char *arg;
    for(i=0;i<n;i++){
        group=-1;AW_EffectKind(e[i].effect,&group);
        arg=arg_name(e[i].effect,group==0?e[i].attribute:group==4?e[i].skill:-1);
        snprintf(key,sizeof(key),"e%d",i+1);
        snprintf(text,sizeof(text),"%d",i+1);
        part(key,text);
        kv("effect","","%s",mgef(e[i].effect)->name);
        if(arg[0])kv("arg","","%s",arg);
        kv("range","on","%s",range_name(e[i].range));
        if(!(mgef(e[i].effect)->flags&AW_MGEF_FLAG_NO_MAGNITUDE)){   /* an effect without a magnitude: none printed */
            if(e[i].magnitude_min==e[i].magnitude_max)kv("magnitude","","%u pts",(unsigned)e[i].magnitude_min);
            else kv("magnitude","","%u to %u pts",(unsigned)e[i].magnitude_min,(unsigned)e[i].magnitude_max);
        }
        kv("duration",e[i].duration?"for":NULL,"%u s",(unsigned)e[i].duration);   /* an ability's, a disease's: none */
        if(e[i].area)kv("area","in","%u ft",(unsigned)e[i].area);
        part_end();
    }
}
/* the chance to cast now (OpenMW getSpellSuccessChance, as aw_cast.c AW_CastChanceNow rolls it) */
static float chance_of(const aw_spell_effect_t *e,int n,int type,int cost,int always,int ready){
    aw_mgef_t m[AW_MADE_EFFECTS];float levels[27],fmax=0,f,mult=AW_DialwinEffectCostMult(),base;int i,school;
    aw_actor_t *p=AW_MwscriptPlayerRecord();
    if(!p || n<=0)return 0;
    if(n>AW_MADE_EFFECTS)n=AW_MADE_EFFECTS;
    for(i=0;i<n;i++)m[i]=*mgef(e[i].effect);
    for(i=0;i<27;i++)levels[i]=AW_ActorStat(p,AWA_SKILL+i);
    if(!(mult>0))mult=0.5f;
    base=AW_CastBaseChance(e,m,n,levels,AW_ActorStat(p,AWA_ATTRIBUTE+2),AW_ActorStat(p,AWA_ATTRIBUTE+7),cost,mult,&school);
    f=AW_CombatPlayerFatigue(&fmax);
    return AW_CastChance(base,type,ready,always,AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,AW_EFFECT_SILENCE,AW_EFFECT_NO_ARG),
                         AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,AW_EFFECT_SOUND,AW_EFFECT_NO_ARG),
                         AW_CastFatigueTerm(1.25f,0.5f,f,fmax),AW_ActorStat(p,AWA_MAGICKA),cost,0);
}
static uint32_t spell_hash(int row){
    char id[40];
    return AW_ActorSpellId(row,id,sizeof(id)) && id[0]?AW_LedgerNameHash(id):0;
}
/* the powers used and the selection as the saved game keeps them (aw_cast.h, the named facts) */
static void keep_read(void){
    int32_t v[AW_CAST_KEEP_FACTS];int i;
    for(i=0;i<AW_CAST_KEEP_FACTS;i++)if(!aw_state_fact_get || !aw_state_fact_get(AW_CastKeepFactName(i),&v[i]))v[i]=0;
    if(AW_CastKeepUnpack(v,&pr->keep)<0)memset(&pr->keep,0,sizeof(pr->keep));
    pr->hours=AW_LedgerGameHours();
}
/* the hours until power HASH may be used again (0: ready) */
static float power_wait(uint32_t hash){
    int j;float left;
    if(!hash || AW_CastKeepPowerReady(&pr->keep,hash,pr->hours))return 0;
    for(j=0;j<AW_CAST_KEEP_POWERS;j++)if(pr->keep.power[j]==hash){left=pr->keep.hours[j]+24-pr->hours;return left>0?left:0;}
    return 0;
}

/* ---- the header ---- */
static void header(void){
    edict_t *p=player();aw_dbgmark_t m;int year,month,day,hour,minute;char text[AW_PRINT_LINE],save[40];
    if(!AW_SaveGameLabel(save,sizeof(save)))save[0]=0;
    AW_PrintRule(text,sizeof(text),pr->width,1,NULL);say("%s",text);
    section("header",NULL);
    kv("command","","dbg %s",pr->command);kv("version","in","AmiWind v%s",AMIWIND_VERSION);
    human_flush();
    kv("name","Name","%s",aw_story.name[0]?aw_story.name:"(none)");
    if(pr->sheet.race[0])kv("race","Race","%s",pr->sheet.race);
    if(pr->sheet.clas[0])kv("class","Class","%s",pr->sheet.clas);
    kv("level","Level","%d",pr->sheet.level);
    human_flush();
    if(AW_ClockReady()){
        AW_ClockDate(&year,&month,&day,&hour,&minute);
        if(!AW_DateText(AW_DATE_LORE,(int32_t)AW_ClockDays(),hour,minute,text,sizeof(text)))snprintf(text,sizeof(text),"day %d",AW_ClockDays());
        kv("date","Date","%s",text);kv("hour","hour","%02d:%02d",hour,minute);
    }else kv("date","Date","(the clock has not started)");
    human_flush();
    memset(&m,0,sizeof(m));
    if(p && AW_DbgMarkPlace(p,&m)){
        kv("place","Place","%s",m.place);kv("map","map","%s",m.map);kv("kind","","%s",m.global?"exterior":"interior");
        kv("x","local","%.0f",(double)m.point[0]);kv("y","","%.0f",(double)m.point[1]);kv("z","","%.0f",(double)m.point[2]);
        if(m.global){kv("ox","original","%.0f",(double)m.ground[0]);kv("oy","","%.0f",(double)m.ground[1]);
                     kv("oz","","%.0f",(double)m.ground[2]);}
        kv("facing","facing","%.1f",(double)m.yaw);kv("tilt","tilt","%.1f",(double)m.pitch);
    }else kv("place","Place","(no game in play)");
    human_flush();
    kv("save","Save","%s",save[0]?save:"(none: not loaded or saved since the game began)");
    human_flush();
    AW_PrintRule(text,sizeof(text),pr->width,1,NULL);say("%s",text);
}
static void closing(void){
    char text[AW_PRINT_LINE];
    human_flush();
    AW_PrintRule(text,sizeof(text),pr->width,1,NULL);say("%s",text);
}

/* ---- dbg printstats ---- */
static void character(void){
    aw_stats_sheet_t *s=&pr->sheet;
    section("character","CHARACTER");
    kv("name","  Name","%s",aw_story.name[0]?aw_story.name:"(none)");kv("sex","","%s",aw_character.female?"female":"male");
    human_flush();
    kv("race","  Race","%s",s->race[0]?s->race:"-");kv("birthsign","Birthsign","%s",s->birth[0]?s->birth:"-");
    kv("class","Class","%s",s->clas[0]?s->clas:"-");
    human_flush();
    kv("level","  Level","%d",s->level);
    if(s->level_total>0)kv("progress","progress","%d of %d",s->level_progress,s->level_total);
    else kv("progress","progress","%d",s->level_progress);
    human_flush();
}
static void attributes(void){
    int i;
    section("attributes","ATTRIBUTES");
    for(i=0;i<8;i++){
        char label[32];snprintf(label,sizeof(label),"%-13s",AW_StatsAttributeName(i));
        record(AW_StatsAttributeName(i),label);kv("base","base","%d",pr->sheet.base[i]);kv("current","current","%d",pr->sheet.attributes[i]);
    }
}
static void skills(void){
    int rows[AW_STATS_ROWS],n,i,r;const char *group="misc";
    section("skills","SKILLS");
    n=AW_StatsRows(&pr->sheet,rows);
    for(i=0;i<n;i++){
        char label[32];r=rows[i];
        if(r==-1 || r==-2 || r==-3){
            group=r==-1?"major":r==-2?"minor":"misc";
            say(" %s skills",r==-1?"Major":r==-2?"Minor":"Misc");continue;
        }
        if(r<0 || r>=27)continue;   /* the factions' rows (the Stats window's), in FACTIONS below */
        snprintf(label,sizeof(label),"%-13s",AW_StatsSkillName(r));
        record(AW_StatsSkillName(r),label);
        kv("group",NULL,"%s",group);kv("base","base","%d",pr->sheet.skill_base[r]);kv("current","current","%d",pr->sheet.skills[r]);
        kv("progress","progress","%.3f",(double)aw_character.progress[r]);
    }
}
static void vitals(void){
    static const char *names[3]={"Health","Magicka","Fatigue"};int i;
    section("vitals","HEALTH MAGICKA FATIGUE");
    for(i=0;i<3;i++){
        char label[16];snprintf(label,sizeof(label),"%-8s",names[i]);
        record(names[i],label);kv("current","","%.1f",(double)pr->sheet.current[i]);kv("max","/","%.1f",(double)pr->sheet.maximum[i]);
    }
}
extern int AW_InventoryHeldItem(int slot,aw_inventory_item_t *out);   /* aw_inventory.c: a practice loadout's item, else his own */
static void hand(const char *field,const char *label,int slot){
    aw_inventory_item_t it;
    if(AW_InventoryHeldItem(slot,&it) && it.id[0])kv(field,label,"%s (%s)",it.name[0]?it.name:it.id,it.id);
    else kv(field,label,"nothing");
}
/* the hands now (AW_STANCE_*), as dbg ready reads them (aw_fight.c: the hand fields, the magic, a weapon in the right) */
static int stance_now(void){
    edict_t *p=player();eval_t *v;int state=0,goal=0,right;aw_inventory_item_t it;
    if(p){
        if((v=GetEdictFieldValue(p,"aw_hand_state"))!=NULL)state=(int)v->_float;
        if((v=GetEdictFieldValue(p,"aw_hand_goal"))!=NULL)goal=v->_float!=0;
    }
    right=AW_InventoryHeldItem(AW_SLOT_RIGHT,&it) && it.category==AW_INV_WEAPON;
    return AW_StanceOf(state,goal,AW_CastReady(),right);
}
static void stance(void){
    edict_t *p=player();aw_inventory_item_t it;int32_t fact=0;aw_breath_settings_t b;float left;
    section("stance","STANCE");
    record("hands","Hands");kv("readied","","%s",AW_StanceWord(stance_now()));
    kv("magic_ready","magic",AW_CastReady()?"ready":"put away");
    record("held","Holding");hand("right","right",AW_SLOT_RIGHT);hand("left","left",AW_SLOT_LEFT);
    pr->record[0]=0;human_flush();
    if(AW_InventoryHeldItem(AW_SLOT_LEFT,&it) && (it.flags&AW_INV_LIGHT)){
        float t=AW_InventoryLightLeft(&aw_state,&it);
        kv("light","  Light in hand","%s",it.name[0]?it.name:it.id);
        kv("light_lit","",aw_inventory_light_lit && aw_inventory_light_lit()?"lit":"not lit");
        if(t<0)kv("light_left","","never runs out");else{kv("light_left","","%.0f",(double)t);human_add(" s left");}
    }else kv("light","  Light in hand","none");
    human_flush();
    kv("sneaking","  Sneaking",AW_MoveSneaking()?"yes":"no");
    /* levitating by a spell, a potion or a worn item; dbg levitate's own effect apart (never saved, the compare leaves
     * it out) */
    {
        aw_effect_info_t x;int at=0,saved=0,debug=0;
        while(AW_EffectsNext(&at,&x))if(x.owner==AW_ACTOR_PLAYER_REF && x.effect==AW_EFFECT_LEVITATE && x.magnitude>0){
            if(x.source==AW_EFFECT_SOURCE_DEBUG)debug=1;else saved=1;
        }
        kv("levitating","levitating",saved?"yes":"no");
        if(debug)kv("debug_levitate",",","dbg levitate on");
    }
    kv("swimming","swimming",p && p->v.waterlevel>=2?"yes":"no");
    kv("under_water","under water",p && AW_BreathSubmerged((int)p->v.watertype,(int)p->v.waterlevel)?"yes":"no");
    human_flush();
    AW_BreathSettingsGet(&b);
    left=aw_state_fact_get && aw_state_fact_get(AW_BREATH_FACT,&fact)?AW_BreathFromFact((long)fact,b.hold):-1;
    if(left<0)kv("breath","  Breath","full");else kv("breath","  Breath","%.1f",(double)left);
    if(left>=0)human_add(" s left");
    human_flush();
}
/* where an active effect comes from: its kind, its name, its record id, and its duration (seconds; -1 not known) */
static void effect_source(const aw_effect_info_t *x,const char **kind,char *name,int nsize,char *id,int isize,
                          float *duration){
    aw_inventory_item_t it;int type=0,cost=0,i,n,group=-1,arg;aw_spell_effect_t e[AW_MADE_EFFECTS];
    *kind="item";name[0]=id[0]=0;*duration=-1;
    AW_EffectKind(x->effect,&group);
    if(x->source==AW_EFFECT_SOURCE_DEBUG){*kind="debug";Q_strcpy_bounded(name,"dbg levitate",nsize);return;}
    if(x->source==AW_EFFECT_SOURCE_SCRIPT){*kind="script";Q_strcpy_bounded(name,"a script's base modifier",nsize);return;}
    if(x->source==AW_EFFECT_NO_SOURCE){*kind="unknown";Q_strcpy_bounded(name,"no source kept",nsize);return;}
    if(x->source==AW_EFFECT_SOURCE_ITEM){
        /* a potion's or an ingredient's: they stack, and the pool keeps no record of which one (aw_effects.h) */
        *kind="potion";Q_strcpy_bounded(name,"a potion or an ingredient (the pool keeps no record id)",nsize);return;
    }
    if(x->source>=AW_EFFECT_SOURCE_CONSTANT){
        *kind="worn";
        if(AW_InventoryEquippedItem(x->source-AW_EFFECT_SOURCE_CONSTANT,&it)){
            Q_strcpy_bounded(name,it.name[0]?it.name:it.id,nsize);Q_strcpy_bounded(id,it.id,isize);
        }
        return;
    }
    if(x->source>=AW_EFFECT_SOURCE_ITEM){
        /* a potion, a scroll or an item used or striking: its source is a hash of the record id (aw_effects.c
         * AW_EffectsItemSource); the item table's rows (its kinds, a used up one's row too) name it */
        for(i=0;i<aw_state.items.count;i++){
            const char *rid=AW_ITEM_ID(&aw_state,i);
            if(AW_EffectsItemSource(rid,-1)!=x->source || !AW_InventoryRead(rid,&it))continue;
            Q_strcpy_bounded(name,it.name[0]?it.name:it.id,nsize);Q_strcpy_bounded(id,it.id,isize);
            *kind=it.category==AW_INV_POTION?"potion":it.category==AW_INV_INGREDIENT?"ingredient":
                  it.enchant_kind==AW_ENCH_ONCE?"scroll":"enchanted item";
            for(n=0;n<it.alchemy_count && n<AW_INV_ALCHEMY_EFFECTS;n++)
                if(it.alchemy[n].effect==x->effect){*duration=(float)it.alchemy[n].duration;break;}
            if(*duration<0 && it.enchantment[0]){
                aw_enchant_t en;int row=AW_ActorEnchantFind(it.enchantment);
                if(row!=AW_ACTOR_NONE && AW_ActorEnchant(row,&en))
                    for(n=0;n<en.n && n<AW_MADE_EFFECTS;n++)if(en.effect[n].effect==x->effect){*duration=(float)en.effect[n].duration;break;}
            }
            return;
        }
        Q_strcpy_bounded(name,"an item (not carried now)",nsize);
        return;
    }
    if(!AW_ActorSpellInfo(x->source,&type,name,nsize,&cost)){*kind="spell";Q_strcpy_bounded(name,"(unknown spell)",nsize);return;}
    *kind=spell_kind(type);AW_ActorSpellId(x->source,id,isize);
    n=AW_ActorSpellEffects(x->source,e,AW_MADE_EFFECTS);
    for(i=0;i<n;i++){
        arg=group==0?e[i].attribute:group==4?e[i].skill:AW_EFFECT_NO_ARG;
        if(e[i].effect==x->effect && (arg<0 || arg==AW_EFFECT_NO_ARG || arg==x->arg)){*duration=(float)e[i].duration;break;}
    }
}
static void active_effects(void){
    int at=0,count=0;aw_effect_info_t x;char name[64],id[48],key[256],t[32];const char *kind,*arg;float duration;
    section("effects","ACTIVE EFFECTS");
    while(AW_EffectsNext(&at,&x)){
        const aw_mgef_t *m;
        if(x.owner!=AW_ACTOR_PLAYER_REF)continue;
        count++;m=mgef(x.effect);arg=arg_name(x.effect,x.arg);
        effect_source(&x,&kind,name,sizeof(name),id,sizeof(id),&duration);
        /* the key: its kind first (a debug entry, never saved, is left out of a compare by its key), then the effect */
        snprintf(key,sizeof(key),"%s %s %s %s",kind,m->name,arg,id[0]?id:x.source==AW_EFFECT_SOURCE_ITEM?"":name);
        record(key,NULL);
        kv("effect","  ","%s",m->name);if(arg[0])kv("arg","","%s",arg);
        if(!(m->flags&AW_MGEF_FLAG_NO_MAGNITUDE))kv("magnitude","","%.0f pts",(double)x.magnitude);
        kv("source","from","%s",kind);kv("name","","%s",name);if(id[0])kv_id("id",id);
        if(x.left<0 || x.kind!=0){kv("left",",","constant");}
        else{
            if(duration>0){
                kv("duration",", duration","%.0f",(double)duration);human_add(" s");
                kv("run",", run","%.1f",(double)(duration-x.left));human_add(" s");
            }
            time_text(x.left,t,sizeof(t));
            kv("left",NULL,"%.1f",(double)x.left);human_add(", left ");human_add(t);
        }
    }
    if(!count)say("  none");
    human_flush();
}
/* a mark of YES: the key line either way ("-" when not), on the readable line only when it is so */
static void flag(const char *field,int yes,const char *word){kv(field,yes?"":NULL,"%s",yes?word:"-");}
static void selected(int yes){flag("selected",yes,"SELECTED");}
/* the player's list, its spells of the kinds WANT (a bit per ASPT type) */
static void spell_rows(const char *key,const char *heading,int want){
    int i,type,cost,n,shown=0,kind=-1,sel=AW_CastSelected(&kind);char name[32],id[40],label[96];
    aw_spell_effect_t e[AW_MADE_EFFECTS];
    section(key,heading);
    for(i=0;i<pr->nheld;i++){
        int row=pr->held[i];
        if(!AW_ActorSpellInfo(row,&type,name,sizeof(name),&cost) || !(want&(1<<type)))continue;
        if(!AW_ActorSpellId(row,id,sizeof(id)))Q_strcpy_bounded(id,"no record id",sizeof(id));
        n=AW_ActorSpellEffects(row,e,AW_MADE_EFFECTS);
        snprintf(label,sizeof(label),"%s (%s)",name,id);
        record(id,label);kv("id",NULL,"%s",id);kv("name",NULL,"%s",name);kv("kind","","%s",spell_kind(type));
        if(type==0 || type==5)kv("cost","cost","%d",cost);
        if(type==0){
            kv("chance","chance","%.0f",(double)chance_of(e,n,type,cost,(AW_ActorSpellFlags(row)&AW_SPELL_ALWAYS)!=0,1));
            selected(kind==0 && sel==row);
        }
        if(type==5){
            float wait=power_wait(spell_hash(row));
            kv("ready","",wait>0?"used today":"ready");
            kv("ready_in","ready in","%.2f",(double)wait);human_add(" h");   /* the key line a number: the compare's 0.25 h */
            selected(kind==0 && sel==row);
        }
        effects_of(e,n);shown++;
    }
    if(want&1){
        /* the spells made at a spellmaker (AWMD), by their place among them as the save keeps them */
        for(i=0;i<AW_MadeSpellCount();i++){
            const aw_made_spell_t *s=AW_MadeSpellAt(i);char rk[16];int ne;
            if(!s)continue;
            ne=s->effects>AW_MADE_EFFECTS?AW_MADE_EFFECTS:s->effects;
            cost=AW_DialwinMadeSpellCost(s->effect,ne);if(cost<0)cost=0;
            snprintf(rk,sizeof(rk),"made %d",i+1);snprintf(label,sizeof(label),"%s (made spell %d)",s->name,i+1);
            record(rk,label);kv("name",NULL,"%s",s->name);kv("kind","","made spell");kv("cost","cost","%d",cost);
            kv("chance","chance","%.0f",(double)chance_of(s->effect,ne,0,cost,0,1));
            selected(kind==1 && sel==i);
            effects_of(s->effect,ne);shown++;
        }
    }
    if(!shown)say("  none");
    human_flush();
}
static void factions(void){
    int i,k,n=AW_StandingCount();const char *id;
    section("factions","FACTIONS");
    if(aw_stats_standing)aw_stats_standing(&pr->sheet);   /* the rank names, read once from the dialogue table */
    record("reputation","Reputation");kv("value","","%d",AW_StandingReputation());
    for(i=0;i<n;i++){
        const char *rank_name="";int rank;
        if(!(id=AW_StandingAt(i)))continue;
        rank=AW_StandingRank(id);
        for(k=0;k<pr->sheet.factions && k<AW_STATS_FACTIONS;k++)if(!Q_strcasecmp(pr->sheet.faction[k].name,(char *)id))rank_name=pr->sheet.faction[k].rank;
        record(id,id);
        if(rank<0)kv("rank",", rank","not a member");
        else{kv("rank",", rank","%d",rank);if(rank_name[0])kv("rank_name","","%s",rank_name);}
        kv("reputation","reputation","%d",AW_StandingFactionReputation(id));
        flag("expelled",AW_StandingExpelled(id),"EXPELLED");
    }
    human_flush();
}
static void crime(void){
    int i,shown=0;char key[80];
    section("crime","CRIME");
    record("bounty","Bounty");kv("value","","%d",AW_StandingCrime());
    for(i=0;i<aw_ledger.stolen_count;i++){
        const aw_ledger_stolen_t *s=&aw_ledger.stolen[i];int32_t carried=AW_StateGet(&aw_state,AW_ITEM,s->item);
        if(carried<1)continue;
        snprintf(key,sizeof(key),"stolen %s %s",s->item,s->owner);
        record(key,"Stolen:");kv("item","","%s",s->item);kv("count","x","%ld",(long)s->count);
        kv("owner","from","%s%s",s->owner,s->faction?" (a faction)":"");kv("carried","carried","%ld",(long)carried);shown++;
    }
    if(!shown)say("  No stolen items carried.");
    human_flush();
}
static void mark(void){
    aw_spellmark_t m;int state=AW_SpellMarkGet(&m);
    section("mark","MARK");
    human_add("  Mark");
    if(state==1){
        kv("map","in","%s",m.map);kv("kind",",","%s",m.kind==AW_SPELLMARK_OUTDOORS?"outdoors, the original's units":"room");
        kv("x","at","%.1f",(double)m.point[0]);kv("y","","%.1f",(double)m.point[1]);kv("z","","%.1f",(double)m.point[2]);
        kv("facing","facing","%.1f",(double)m.yaw);kv("tilt","tilt","%.1f",(double)m.pitch);
    }else kv("map","",state<0?"none (its saved facts are damaged)":"none");
    human_flush();
}
static void were(void){
    aw_actor_t *a=AW_ActorPlayer();float vamp;
    section("were","WEREWOLF AND VAMPIRE");
    record("werewolf","Werewolf");
    kv("form","",aw_move_werewolf?"in the beast form":"not in the beast form");
    vamp=AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,133,AW_EFFECT_NO_ARG)+(a?AW_ActorPassiveMagnitude(a,133):0);
    record("vampire","Vampire");kv("vampire","","%s",vamp>0?"yes":"no");kv("vampirism","(Vampirism","%.0f",(double)vamp);
    human_add(")");
    human_flush();
}
static void printstats(void){
    aw_actor_t *a=AW_ActorPlayer();
    header();
    character();attributes();skills();vitals();stance();active_effects();
    pr->nheld=a?AW_ActorSpells(a,pr->held,SPELLS):0;
    keep_read();
    spell_rows("diseases","DISEASES AND CURSES",(1<<2)|(1<<3)|(1<<4));
    spell_rows("spells","KNOWN SPELLS",1<<0);
    spell_rows("powers","POWERS",1<<5);
    spell_rows("abilities","ABILITIES",1<<1);
    factions();crime();mark();were();
    closing();
}

/* ---- dbg printinventory ---- */
static const char *slot_name(int slot){
    static const char *names[AW_INVENTORY_SLOTS]={"Helmet","Cuirass","Greaves","Left Pauldron","Right Pauldron",
        "Left Gauntlet","Right Gauntlet","Boots","Shirt","Pants","Skirt","Robe","Left Ring","Right Ring","Amulet","Belt",
        "Right hand","Left hand","Ammunition"};
    return slot>=0 && slot<AW_INVENTORY_SLOTS?names[slot]:"?";
}
static const char *category_name(const aw_inventory_item_t *it){
    static const char *names[]={"item","weapon","armor","clothing","potion","ingredient","book","misc"};
    if(it->flags&AW_INV_LIGHT)return "light";
    if(it->flags&AW_INV_SOUL_GEM)return "soul gem";
    if(it->flags&AW_INV_TOOL)return "tool";
    return it->category>=0 && it->category<8?names[it->category]:"item";
}
static const char *ench_name(int kind){
    static const char *names[]={"none","cast once","cast when strikes","cast when used","constant effect"};
    return kind>=0 && kind<5?names[kind]:"?";
}
/* the condition and charge of a copy of ROW: the instance SERIAL's own marks (0: a plain copy), else the plain ones,
 * else full */
static void copy_state(const aw_inventory_item_t *it,int row,uint32_t serial){
    int k=serial?AW_ItemInstFind(&aw_state,serial):-1;const aw_item_inst_t *in=k>=0?AW_ItemInst(&aw_state,k):NULL;
    float share=1,charge=it?it->charge_max:0;
    if(in && (in->flags&AW_ITEM_CONDITION))share=in->condition;
    else if(AW_ITEM_HAS(&aw_state,row,AW_ITEM_CONDITION))share=AW_ITEM_ROW(&aw_state,row)->condition;
    if(in && (in->flags&AW_ITEM_CHARGE))charge=in->charge;
    else if(AW_ITEM_HAS(&aw_state,row,AW_ITEM_CHARGE))charge=AW_ITEM_ROW(&aw_state,row)->charge;
    if(it && it->health>0)kv("condition","condition","%d/%.0f",AW_InventoryConditionPoints(share,it->health),(double)it->health);
    else if(share<1)kv("condition","condition","%.3f",(double)share);
    if(it && it->enchant_kind!=AW_ENCH_NONE && it->charge_max>0)kv("charge","charge","%.0f/%.0f",(double)charge,(double)it->charge_max);
}
static void worn_and_hands(void){
    int slot,shown=0,read;aw_inventory_item_t it;char label[96];
    section("worn","WORN");
    for(slot=0;slot<=AW_SLOT_AMMUNITION;slot++){
        int row;
        if(slot==AW_SLOT_RIGHT){if(!shown)say("  nothing");section("hand","IN HAND");shown=0;}
        if(!aw_state.inventory.equipped[slot][0])continue;
        row=AW_ItemIndex(&aw_state,aw_state.inventory.equipped[slot]);
        if(!(read=AW_InventoryEquippedItem(slot,&it)))memset(&it,0,sizeof(it));
        snprintf(label,sizeof(label),"%-14s",slot_name(slot));
        record(slot_name(slot),label);kv("item","","%s",it.name[0]?it.name:aw_state.inventory.equipped[slot]);
        kv_id("id",aw_state.inventory.equipped[slot]);
        copy_state(read?&it:NULL,row,aw_state.inventory.equipped_serial[slot]);
        if(slot==AW_SLOT_RIGHT)kv("readied","",pr->stance==AW_STANCE_WEAPON?"readied":"not readied");
        if(slot==AW_SLOT_LEFT && (it.flags&AW_INV_LIGHT)){
            float t=AW_InventoryLightLeft(&aw_state,&it);
            if(t<0)kv("light_left","light","never runs out");
            else{kv("light_left","light","%.0f",(double)t);human_add(" s left");}   /* a number: the compare's 10 s */
        }
        shown++;
    }
    if(!shown)say("  nothing");
    human_flush();
    record("readied","Readied");kv("stance","","%s",AW_StanceWord(pr->stance));
    if(aw_state.magic.selected[0])kv("magic_item",", magic item","%s",aw_state.magic.selected);
    human_flush();
}
static void carried_row(void *ctx,int row,const aw_inventory_item_t *it,int file_row){
    const char *id;int32_t count,plain;int k,i,slot,gems=0;char label[160],key[24],gem[64];
    (void)ctx;(void)file_row;
    if(row<0 || row>=aw_state.items.count)return;
    id=AW_ITEM_ID(&aw_state,row);count=AW_ITEM_ROW(&aw_state,row)->value;
    if(count<1 || !Q_strcasecmp((char *)id,"gold_001"))return;
    pr->kinds++;pr->copies+=(float)count;if(it)pr->value+=(float)count*(float)it->value;
    snprintf(label,sizeof(label),"%s (%s)",it && it->name[0]?it->name:id,id);
    record(id,label);kv("count","x","%ld",(long)count);
    if(it){
        kv("kind",",","%s",category_name(it));kv("value","value","%d",it->value);kv("weight","weight","%.2f",(double)it->weight);
        if(it->enchantment[0] || it->enchant_kind!=AW_ENCH_NONE){
            kv("enchantment","enchantment","%s",it->enchantment[0]?it->enchantment:"(its own)");
            kv("ench_kind","","%s",ench_name(it->enchant_kind));
        }
    }
    plain=AW_ItemPlain(&aw_state,row);
    if(plain>0){
        part("plain","plain copies");kv("count","","%ld",(long)plain);copy_state(it,row,0);part_end();
    }
    for(k=0;k<AW_ItemInstCount(&aw_state);k++){
        const aw_item_inst_t *in=AW_ItemInst(&aw_state,k);
        if(!in || in->row!=row)continue;
        snprintf(key,sizeof(key),"copy%lu",(unsigned long)in->serial);snprintf(label,sizeof(label),"copy %lu",(unsigned long)in->serial);
        part(key,label);kv("count","x","%ld",(long)in->count);copy_state(it,row,in->serial);
        for(slot=0;slot<AW_INVENTORY_SLOTS;slot++)
            if(aw_state.inventory.equipped_serial[slot]==in->serial && !Q_strcasecmp(aw_state.inventory.equipped[slot],(char *)id)){
                kv("worn","worn on","%s",slot_name(slot));
                if(slot==AW_SLOT_RIGHT && pr->stance==AW_STANCE_WEAPON)kv("readied",",","readied");
            }
        if(aw_state.magic.selected_serial==in->serial && !Q_strcasecmp(aw_state.magic.selected,(char *)id))kv("selected","","SELECTED");
        part_end();
    }
    for(slot=0;slot<AW_INVENTORY_SLOTS;slot++)
        if(!aw_state.inventory.equipped_serial[slot] && !Q_strcasecmp(aw_state.inventory.equipped[slot],(char *)id)){
            snprintf(key,sizeof(key),"worn%d",slot);part(key,NULL);kv("slot","    worn on","%s (a plain copy)",slot_name(slot));
            if(slot==AW_SLOT_RIGHT && pr->stance==AW_STANCE_WEAPON)kv("readied",",","readied");
            part_end();
        }
    if(!aw_state.magic.selected_serial && aw_state.magic.selected[0] && !Q_strcasecmp(aw_state.magic.selected,(char *)id)){
        part("selected",NULL);kv("magic","    ","SELECTED for casting (a plain copy)");part_end();
    }
    if(it && (it->flags&AW_INV_SOUL_GEM)){
        /* the filled ones: an entry of the filled-gem list each (aw_actorstate.h AW_Gem*) */
        for(i=0;i<AW_GemCount();i++){
            int creature=-1;char soul[64];
            if(!AW_GemAt(i,gem,sizeof(gem),&creature) || Q_strcasecmp(gem,(char *)id))continue;
            if(!AW_SoulGemSoulName(creature,soul,sizeof(soul)))snprintf(soul,sizeof(soul),"creature %d",creature);
            snprintf(key,sizeof(key),"soul%d",++gems);snprintf(label,sizeof(label),"filled %d",gems);
            part(key,label);kv("soul","soul","%s",soul);kv("soul_value","value","%d",AW_GemSoul(i));part_end();
        }
    }
    for(i=0;i<aw_ledger.stolen_count;i++){
        const aw_ledger_stolen_t *s=&aw_ledger.stolen[i];
        if(Q_strcasecmp((char *)s->item,(char *)id))continue;
        snprintf(key,sizeof(key),"stolen%d",i+1);part(key,"stolen");
        kv("owner","from","%s%s",s->owner,s->faction?" (a faction)":"");kv("count","x","%ld",(long)s->count);part_end();
    }
    human_flush();
}
static void printinventory(void){
    float capacity=0,load;
    header();
    pr->stance=stance_now();
    worn_and_hands();
    section("carried","CARRIED");
    AW_InventoryBatchBegin();
    if(AW_InventoryCarried(carried_row,NULL)<0)say("  (not enough memory to read the item records)");
    AW_InventoryBatchEnd();
    if(!pr->kinds)say("  nothing");
    section("gold","GOLD");
    record("gold","Gold");kv("count","","%ld",(long)AW_StateGet(&aw_state,AW_ITEM,"gold_001"));
    section("totals","TOTALS");
    load=AW_PlayerEncumbrance(&capacity);
    record("weight","Weight");kv("load","","%.1f",(double)load);kv("capacity","/","%.0f",(double)capacity);
    kv("carried","(items alone","%.1f",(double)AW_ItemsBurden(&aw_state));human_add(")");
    record("value","Value");kv("items","","%.0f",(double)pr->value);
    kv("kinds","in","%d",pr->kinds);human_add(" kinds,");kv("copies","","%.0f",(double)pr->copies);human_add(" copies");
    closing();
}

/* ---- the compare ---- */
typedef struct {long shown;const char *command;} diff_t;
static void diff_line(void *ctx,const char *key,int n,const char *was,const char *now){
    diff_t *d=(diff_t *)ctx;
    if(++d->shown>60){if(d->shown==61)Con_Printf("dbg %s compare: (more differences: the key lines are in DEBUG.TXT)\n",d->command);return;}
    if(!was)Con_Printf(" new: %.*s=%s\n",n,key,now);
    else if(!now)Con_Printf(" gone: %.*s=%s\n",n,key,was);
    else Con_Printf(" differs: %.*s: was %s, now %s\n",n,key,was,now);
}
static void compare(int which,char *now,long now_bytes){
    const char **a=NULL,**b=NULL;int na,nb,lines;char *was=NULL;aw_print_compare_t r;diff_t d;
    lines=(int)(mark_bytes[which]/8+now_bytes/8+16);
    if(!(was=(char *)AW_TryMalloc((unsigned long)mark_bytes[which]+1)) ||
       !(a=(const char **)AW_TryMalloc(sizeof(*a)*(unsigned long)lines)) ||
       !(b=(const char **)AW_TryMalloc(sizeof(*b)*(unsigned long)lines))){
        Con_Printf("dbg %s compare: not enough memory for the compare\n",pr->command);
        free(was);free((void *)a);free((void *)b);return;
    }
    memcpy(was,marks[which],(size_t)mark_bytes[which]);was[mark_bytes[which]]=0;
    na=AW_PrintIndex(was,mark_bytes[which],a,lines);nb=AW_PrintIndex(now,now_bytes,b,lines);
    if(na<0 || nb<0){Con_Printf("dbg %s compare: too many lines\n",pr->command);}
    else{
        d.shown=0;d.command=pr->command;
        if(!AW_PrintCompare(a,na,b,nb,diff_line,&d,&r))
            Con_Printf("dbg %s compare: equal (%d lines the same, %d of them within the save's tolerance; %d left out by "
                       "design: the hour, the save, dbg levitate; %d lines of effects that ran out)\n",pr->command,
                       r.same+r.tolerated,r.tolerated,r.left_out,r.ended);
        else Con_Printf("dbg %s compare: %d of %d lines differ\n",pr->command,r.differ,r.was>r.now?r.was:r.now);
    }
    free(was);free((void *)a);free((void *)b);
}

/* ---- the commands ---- */
static void run(int which){
    int argc=Cmd_Argc(),want_mark,want_compare;const char *w=argc>1?Cmd_Argv(1):"";
    const char *command=which?"printinventory":"printstats";
    if(argc>2 || (argc==2 && Q_strcasecmp((char *)w,"keys") && Q_strcasecmp((char *)w,"mark") && Q_strcasecmp((char *)w,"compare") &&
                  Q_strcasecmp((char *)w,"clear"))){
        Con_Printf("Usage: dbg %s [keys|mark|compare|clear]\n",command);return;
    }
    if(argc==2 && !Q_strcasecmp((char *)w,"clear")){
        Con_Printf("dbg %s clear: %s\n",command,marks[which]?"the mark is given back":"no mark was kept");
        free(marks[which]);marks[which]=NULL;mark_bytes[which]=0;return;
    }
    want_mark=argc==2 && !Q_strcasecmp((char *)w,"mark");want_compare=argc==2 && !Q_strcasecmp((char *)w,"compare");
    if(want_compare && !marks[which]){Con_Printf("dbg %s compare: no mark; dbg %s mark first\n",command,command);return;}
    if(!player()){Con_Printf("dbg %s: start a game first\n",command);return;}
    if(!(pr=(pr_t *)AW_TryCalloc(1,sizeof(*pr)))){Con_Printf("dbg %s: not enough memory\n",command);return;}
    pr->prefix=which?"inv":"stats";pr->command=command;
    pr->show=want_compare?SHOW_NONE:argc==2 && !Q_strcasecmp((char *)w,"keys")?SHOW_KEYS:SHOW_LINES;
    pr->width=AW_ConsoleWidth();if(pr->width<20)pr->width=40;if(pr->width>120)pr->width=120;
    if(want_mark || want_compare){
        pr->cap=16384;
        if(!(pr->buf=(char *)AW_TryMalloc((unsigned long)pr->cap))){Con_Printf("dbg %s: not enough memory\n",command);free(pr);pr=NULL;return;}
        pr->buf[0]=0;
    }
    AW_StatsSheet(&pr->sheet);
    if(which)printinventory();else printstats();
    human_flush();
    if(pr->full)Con_Printf("dbg %s: more than %ld bytes of key lines; the %s is cut\n",command,AW_PRINT_MARK_BYTES,
                           want_mark?"mark":"compare");
    if(want_mark && !pr->full){
        free(marks[which]);marks[which]=pr->buf;mark_bytes[which]=pr->used;pr->buf=NULL;
        Con_Printf("dbg %s mark: %ld lines kept (%ld bytes) for dbg %s compare\n",command,pr->lines,mark_bytes[which],command);
    }else if(want_compare && !pr->full)compare(which,pr->buf,pr->used);
    else if(!want_mark && !want_compare)Con_Printf("dbg %s: %ld key lines %s\n",command,pr->lines,
                                                   pr->show==SHOW_KEYS?"above":"in DEBUG.TXT");
    free(pr->buf);free(pr);pr=NULL;
}
static void printstats_command(void){run(0);}
static void printinventory_command(void){run(1);}
void AW_PrintStatsInit(void){
    Cmd_AddCommand("aw_printstats",printstats_command);
    Cmd_AddCommand("aw_printinventory",printinventory_command);
}
