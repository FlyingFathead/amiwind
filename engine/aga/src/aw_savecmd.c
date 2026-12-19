/* SPDX-License-Identifier: GPL-2.0-or-later
 * The console's save and load commands (aw_savecmd.h, DBG-SAVE-LOAD-CONSOLE-75): dbg quicksave, dbg quickload,
 * dbg savegame and dbg loadgame. The saves are aw_save.c's own (AW_SaveWrite with the game's refusal rule and lines,
 * AW_SaveRead with its checks); these take the slot by its number or label, keep the manual slots from being written
 * over unasked, list a character's saves, and end every answer with ONE fixed line a script waits for. */
#include "quakedef.h"
#include "aw_save.h"
#include "aw_savecmd.h"
#include "aw_maps.h"
#include "aw_clock.h"
#include "aw_questbook.h"
#include "aw_listbox.h"
#include "aw_tryalloc.h"
#include "aw_state.h"
#include "aw_ledger.h"
#include "aw_jhist.h"
#include "aw_actorstate.h"
#include "aw_effects.h"
#include "aw_pcstanding.h"

long AW_HudRoomNumber(void);   /* aw_hud.c: the room's stable number (INT N), 0 when none (declared by its callers) */
#define DAY_MS 86400000L

/* a named global of a saved game's own table (never the current game's facts, which AW_StateGet falls back to) */
static int saved_global(const aw_save_t *s,const char *id,int32_t *out)
{
    int i,n=s->state.count[AW_GLOBAL];
    if(n>AW_STATE_VALUES)n=AW_STATE_VALUES;
    for(i=0;i<n;i++)if(!strcmp(s->state.values[AW_GLOBAL][i].id,id)){*out=s->state.values[AW_GLOBAL][i].value;return 1;}
    return 0;
}
static void time_facts(aw_slot_info_t *o,long days,long ms)
{
    if(days<0 || ms<0 || ms>=DAY_MS)return;
    o->has_time=1;o->days=days;o->hour=(int)(ms/3600000L);o->minute=(int)((ms/60000L)%60);
    if(!AW_DateText(AW_DATE_SAVE,(int32_t)days,o->hour,o->minute,o->date,sizeof(o->date)))o->date[0]=0;
}
static void map_facts(aw_slot_info_t *o,const char *map)
{
    int id;const char *title;
    snprintf(o->map,sizeof(o->map),"%.15s",map);
    id=o->map[0]?AW_MapId(o->map):-1;
    if(id<0)return;
    title=AW_MapTitle(id);
    if(title && *title && strcmp(title,"Cancel"))snprintf(o->title,sizeof(o->title),"%.63s",title);
}
/* what a slot's saved file says: the character, its game time, its map and where the player stood */
static void file_facts(aw_slot_info_t *o,uint32_t profile,int slot,int generation,const aw_save_t *s)
{
    int32_t ready=0,days=0,ms=0;
    memset(o,0,sizeof(*o));
    o->slot=slot;o->generation=generation;o->profile=profile;
    snprintf(o->character,sizeof(o->character),"%.31s",s->story.name);
    o->level=s->character.level;
    if(saved_global(s,"amiwind:clock:ready",&ready) && ready==1 && saved_global(s,"amiwind:clock:days",&days) &&
       saved_global(s,"amiwind:clock:ms",&ms))time_facts(o,days,ms);
    map_facts(o,s->scene);
    o->position[0]=s->position[0];o->position[1]=s->position[1];o->position[2]=s->position[2];
}
/* the game as it is now (a save just written holds it): the cell as the debug HUD names it */
static void live_facts(aw_slot_info_t *o,int slot,int generation)
{
    char id[96];const char *region=NULL;long x=0,y=0,room;int kind;edict_t *p;
    memset(o,0,sizeof(*o));
    o->slot=slot;o->generation=generation;o->profile=AW_SaveProfile();
    snprintf(o->character,sizeof(o->character),"%.31s",aw_story.name);
    o->level=aw_character.level;
    if(AW_ClockReady())time_facts(o,(long)AW_ClockDays(),(long)AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms"));
    if(!sv.active)return;
    map_facts(o,sv.name);
    kind=AW_HudPlayerCell(&x,&y,id,sizeof(id),&region);
    if(kind==1){
        snprintf(o->cell,sizeof(o->cell),"CELL %ld,%ld",x,y);
        if(region && *region)snprintf(o->region,sizeof(o->region),"%.63s",region);
    }else if(kind==2){
        room=AW_HudRoomNumber();
        if(room>0)snprintf(o->cell,sizeof(o->cell),"INT %ld %.60s",room,id);
        else snprintf(o->cell,sizeof(o->cell),"%.80s",id);
    }
    if(svs.clients && (p=svs.clients[0].edict)!=NULL){o->position[0]=p->v.origin[0];o->position[1]=p->v.origin[1];o->position[2]=p->v.origin[2];}
}
static void refused(const char *command,const char *why){Con_Printf("dbg %s: refused: %s\n",command,why);}
static void say(const char *command,const char *what,const aw_slot_info_t *o,const char *tail)
{
    char line[900];   /* a named file's line ends with its full path */
    if(AW_SaveCmdLine(line,sizeof(line),command,what,o,tail))Con_Printf("%s\n",line);
    else if(o->slot<0)Con_Printf("dbg %s: %s file %s\n",command,what?what:"",o->file);
    else Con_Printf("dbg %s: %s slot %d\n",command,what?what:"",o->slot);
}
/* the arguments after the command's name as a slot: -1 none given, -2 they name none (said) */
static int slot_argument(const char *command)
{
    const char *words[2];int n=Cmd_Argc()-1,slot;char why[160];
    if(n<1)return -1;
    if(n>2){refused(command,"too many words; name one slot (0-20, or its label: Quicksave, Manual 1-4, Autosave 1-16)");return -2;}
    words[0]=Cmd_Argv(1);words[1]=n>1?Cmd_Argv(2):"";
    if((slot=AW_SaveCmdSlot(words,n))>=0)return slot;
    snprintf(why,sizeof(why),"%.32s%s%.32s names no save slot (0-20, or its label: Quicksave, Manual 1-4, Autosave 1-16)",
             words[0],n>1?" ":"",words[1]);
    refused(command,why);
    return -2;
}
/* why a slot of this character has nothing to load */
static void empty_slot(const char *command,uint32_t profile,int slot)
{
    char label[16],why[128];int state=AW_SaveSlotState(profile,slot);
    AW_SaveSlotLabel(slot,label,sizeof(label));
    snprintf(why,sizeof(why),"slot %d (%s) %s",slot,label,
             state==AW_SLOT_EMPTY?"holds no save of this character":
             state==AW_SLOT_OTHER_DATA?"holds a save of other game data this build cannot load":
             "holds no save this build can read");
    refused(command,why);
}
/* ---- dbg savecheck (aw_savecmd.h): the game's state part by part, and the mark each console save takes */
/* aw_actors.c: the levelled creature points that give a creature here, as sorted (reference, record hash) pairs the
 * caller frees; their count, -1 no memory (declared here: the CHIM world stage keys aw_actors.h) */
int AW_ActorsLevelledHere(uint32_t **pairs,int *queued,int *standing);
/* aw_ambient.c: the AI packages a save would keep now, as sorted (reference, kind, other reference) triples the caller
 * frees, their count (-1 no memory); and the last save's packages, written and left out */
int AW_AmbientPackagesHere(uint32_t **list,int *window,int *waiting);
int AW_AmbientPackagesLast(int *left);
static aw_savecheck_t check_marks[AW_SAVE_SLOTS],check_file,check_here;
static int check_generation[AW_SAVE_SLOTS];          /* the generation each slot's mark was taken for */
static char check_file_name[AW_SAVE_FILE_NAME_MAX+1];
static const aw_savecheck_t *check_against;          /* what dbg savecheck compares with (a load sets it) */
#define S AW_SAVECHECK_START
static uint32_t rounded(uint32_t h,float v,float step){return AW_SaveCheckInt(h,AW_SaveCheckRound(v,step));}
/* the scripts' time globals of the world change list (their keys, AW_LedgerNameHash), which move on by themselves */
static int time_key(uint32_t key)
{
    static const char *const names[]={"gamehour","day","month","year","dayspassed","timescale","GameHour","Day","Month",
                                      "Year","DaysPassed","TimeScale"};
    int i;
    for(i=0;i<(int)(sizeof(names)/sizeof(names[0]));i++)if(AW_LedgerNameHash(names[i])==key)return 1;
    return 0;
}
static uint32_t values_sum(const aw_ledger_value_t *v,int n,int skip_time)
{
    uint32_t sum=0;int i;
    for(i=0;i<n;i++)if(!skip_time || !time_key(v[i].key))sum+=AW_SaveCheckInt(AW_SaveCheckInt(S,(long)v[i].key),v[i].value);
    return sum;
}
static void check_line(int print,int part,uint32_t h,const char *what)
{
    if(print)Con_Printf("dbg savecheck: %s %08lx (%s)\n",AW_SaveCheckPartName(part),(unsigned long)h,what);
}
/* the game's state now into C (WHAT: what it is the mark of); PRINT: each part's line on the console too */
static void check_take(aw_savecheck_t *c,const char *what,int print)
{
    char text[160],id[64];uint32_t h,sum,sum2,x;int i,k,n,kinds=0,dead=0,kept=0,spells[256],spell_count=0;long copies=0;
    edict_t *p=svs.clients && sv.active?svs.clients[0].edict:NULL;aw_actor_t *player;aw_effect_info_t fx[AW_EFFECTS_PLAYER];
    unsigned char *buf;const aw_ledger_t *l=&aw_ledger;float health;
    memset(c,0,sizeof(*c));
    snprintf(c->what,sizeof(c->what),"%.63s",what);
    /* place: the save's position (aw_save.c encode_world: the origin and the view's yaw) */
    h=AW_SaveCheckText(S,sv.active?sv.name:"");
    for(k=0;k<3;k++)h=rounded(h,p?p->v.origin[k]:0.0f,4.0f);
    h=rounded(h,anglemod(cl.viewangles[1]),1.0f);
    c->hash[AW_SAVECHECK_PLACE]=h;
    snprintf(text,sizeof(text),"map %.15s; local XYZ %ld %ld %ld; facing %ld",sv.active?sv.name:"none",
             p?(long)p->v.origin[0]:0L,p?(long)p->v.origin[1]:0L,p?(long)p->v.origin[2]:0L,(long)anglemod(cl.viewangles[1]));
    check_line(print,AW_SAVECHECK_PLACE,h,text);
    /* bars: health is the player entity's (the save writes it into current[0]) */
    health=p?p->v.health:aw_character.current[0];
    h=rounded(S,health,1.0f);
    for(k=1;k<3;k++)h=rounded(h,aw_character.current[k],1.0f);
    for(k=0;k<3;k++)h=rounded(h,aw_character.maximum[k],1.0f);
    c->hash[AW_SAVECHECK_BARS]=h;
    snprintf(text,sizeof(text),"health %ld/%ld, magicka %ld/%ld, fatigue %ld/%ld",
             (long)health,(long)aw_character.maximum[0],(long)aw_character.current[1],
             (long)aw_character.maximum[1],(long)aw_character.current[2],(long)aw_character.maximum[2]);
    check_line(print,AW_SAVECHECK_BARS,h,text);
    /* character */
    h=S;
    h=AW_SaveCheckInt(h,aw_character.race);h=AW_SaveCheckInt(h,aw_character.female);h=AW_SaveCheckInt(h,aw_character.head);
    h=AW_SaveCheckInt(h,aw_character.hair);h=AW_SaveCheckInt(h,aw_character.clas);h=AW_SaveCheckInt(h,aw_character.birth);
    h=AW_SaveCheckInt(h,aw_character.level);
    for(k=0;k<8;k++){h=AW_SaveCheckInt(h,aw_character.attributes[k]);h=AW_SaveCheckInt(h,aw_character.modifiers[k]);
                     h=AW_SaveCheckInt(h,aw_character.damage[k]);h=AW_SaveCheckInt(h,aw_character.raises[k]);}
    for(k=0;k<27;k++){h=AW_SaveCheckInt(h,aw_character.skills[k]);h=rounded(h,aw_character.progress[k],0.001f);}
    h=AW_SaveCheckInt(h,aw_character.level_progress);
    for(k=0;k<3;k++)h=AW_SaveCheckInt(h,aw_character.special[k]);
    for(k=0;k<AW_BOOKS_READ_MAX/32;k++)h=AW_SaveCheckInt(h,(long)aw_character.books_read[k]);
    c->hash[AW_SAVECHECK_CHARACTER]=h;
    snprintf(text,sizeof(text),"level %d; attributes %d %d %d %d %d %d %d %d",aw_character.level,
             aw_character.attributes[0],aw_character.attributes[1],aw_character.attributes[2],aw_character.attributes[3],
             aw_character.attributes[4],aw_character.attributes[5],aw_character.attributes[6],aw_character.attributes[7]);
    check_line(print,AW_SAVECHECK_CHARACTER,h,text);
    /* inventory: the kinds in any order (a load may rebuild the table in another), the instances, the slots */
    sum=sum2=0;
    for(i=0;i<aw_state.items.count;i++){
        const aw_item_row_t *r=AW_ITEM_ROW(&aw_state,i);
        if(r->value==0)continue;
        x=AW_SaveCheckText(S,AW_ITEM_ID(&aw_state,i));x=AW_SaveCheckInt(x,r->value);
        x=AW_SaveCheckInt(x,(long)(AW_ITEM_FLAGS(r)&(AW_ITEM_CONDITION|AW_ITEM_CHARGE)));
        x=rounded(x,r->condition,0.01f);x=rounded(x,r->charge,0.01f);
        sum+=x;kinds++;copies+=r->value;
    }
    for(i=0;i<aw_state.items.inst_count;i++){
        const aw_item_inst_t *in=&aw_state.items.inst[i];
        x=AW_SaveCheckText(S,in->row>=0 && in->row<aw_state.items.count?AW_ITEM_ID(&aw_state,in->row):"");
        x=AW_SaveCheckInt(x,(long)in->serial);x=AW_SaveCheckInt(x,in->count);x=AW_SaveCheckInt(x,(long)in->flags);
        x=rounded(x,in->condition,0.01f);x=rounded(x,in->charge,0.01f);
        sum2+=x;
    }
    h=AW_SaveCheckInt(AW_SaveCheckInt(S,(long)sum),(long)sum2);
    for(k=0;k<AW_INVENTORY_SLOTS;k++){h=AW_SaveCheckText(h,aw_state.inventory.equipped[k]);
                                      h=AW_SaveCheckInt(h,(long)aw_state.inventory.equipped_serial[k]);}
    h=AW_SaveCheckText(h,aw_state.magic.selected);h=AW_SaveCheckInt(h,(long)aw_state.magic.selected_serial);
    c->hash[AW_SAVECHECK_INVENTORY]=h;
    for(n=0,k=0;k<AW_INVENTORY_SLOTS;k++)if(aw_state.inventory.equipped[k][0])n++;
    snprintf(text,sizeof(text),"%d kinds, %ld copies, %d instances, %d slots worn, gold %ld",kinds,copies,
             aw_state.items.inst_count,n,(long)AW_StateGet(&aw_state,AW_ITEM,"gold_001"));
    check_line(print,AW_SAVECHECK_INVENTORY,h,text);
    /* journal */
    n=aw_state.count[AW_JOURNAL]<AW_STATE_VALUES?aw_state.count[AW_JOURNAL]:AW_STATE_VALUES;
    for(sum=0,i=0;i<n;i++)sum+=AW_SaveCheckInt(AW_SaveCheckText(S,aw_state.values[AW_JOURNAL][i].id),
                                               aw_state.values[AW_JOURNAL][i].value);
    h=AW_SaveCheckInt(S,(long)sum);
    for(i=0;i<aw_state.journal_count && i<AW_JOURNAL_ENTRIES;i++){
        const aw_journal_entry_t *e=&aw_state.journal[i];
        h=AW_SaveCheckInt(h,e->quest);h=AW_SaveCheckInt(h,e->stage);h=AW_SaveCheckInt(h,e->days);
        h=AW_SaveCheckInt(h,e->milliseconds);
    }
    h=AW_SaveCheckInt(h,aw_jhist.count);
    h=AW_SaveCheckInt(h,(long)values_sum(l->value[AW_LEDGER_QUESTS],l->value_count[AW_LEDGER_QUESTS],0));
    c->hash[AW_SAVECHECK_JOURNAL]=h;
    snprintf(text,sizeof(text),"%d quest stages, %d entries, %d dated, %d script quest indices",n,aw_state.journal_count,
             aw_jhist.count,l->value_count[AW_LEDGER_QUESTS]);
    check_line(print,AW_SAVECHECK_JOURNAL,h,text);
    /* globals: the clock's own left out (it moves on by itself) */
    n=aw_state.count[AW_GLOBAL]<AW_STATE_VALUES?aw_state.count[AW_GLOBAL]:AW_STATE_VALUES;
    for(sum=0,i=0;i<n;i++)if(strncmp(aw_state.values[AW_GLOBAL][i].id,"amiwind:clock:",14))
        sum+=AW_SaveCheckInt(AW_SaveCheckText(S,aw_state.values[AW_GLOBAL][i].id),aw_state.values[AW_GLOBAL][i].value);
    h=AW_SaveCheckInt(S,(long)sum);
    h=AW_SaveCheckInt(h,(long)values_sum(l->value[AW_LEDGER_GLOBALS],l->value_count[AW_LEDGER_GLOBALS],1));
    h=AW_SaveCheckInt(h,(long)values_sum(l->value[AW_LEDGER_TOPICS],l->value_count[AW_LEDGER_TOPICS],0));
    h=AW_SaveCheckInt(h,(long)values_sum(l->value[AW_LEDGER_DISPOSITIONS],l->value_count[AW_LEDGER_DISPOSITIONS],0));
    for(sum=0,i=0;i<l->fact_count;i++)if(strncmp(l->fact[i].id,"amiwind:clock:",14))
        sum+=AW_SaveCheckInt(AW_SaveCheckText(S,l->fact[i].id),l->fact[i].value);
    h=AW_SaveCheckInt(h,(long)sum);
    for(sum=0,i=0;i<l->rank_count;i++)sum+=AW_SaveCheckInt(AW_SaveCheckInt(S,(long)l->rank[i].key),l->rank[i].rank);
    h=AW_SaveCheckInt(h,(long)sum);
    c->hash[AW_SAVECHECK_GLOBALS]=h;
    snprintf(text,sizeof(text),"%d named, %d script globals, %d facts, %d topics, %d dispositions, %d ranks",n,
             l->value_count[AW_LEDGER_GLOBALS],l->fact_count,l->value_count[AW_LEDGER_TOPICS],
             l->value_count[AW_LEDGER_DISPOSITIONS],l->rank_count);
    check_line(print,AW_SAVECHECK_GLOBALS,h,text);
    /* objects: the world change list's rows and what belongs to them (any order) */
    for(sum=0,i=0;i<l->count;i++){
        const aw_ledger_row_t *r=&l->row[i];
        x=AW_SaveCheckInt(S,(long)r->key);x=AW_SaveCheckInt(x,r->fields);x=AW_SaveCheckInt(x,r->at);
        x=AW_SaveCheckInt(x,r->lock);x=AW_SaveCheckInt(x,r->last_lock);x=AW_SaveCheckInt(x,r->where);
        if(r->extra){
            for(k=0;k<3;k++)x=rounded(x,r->extra->position[k],1.0f);
            x=rounded(x,r->extra->yaw,1.0f);x=rounded(x,r->extra->condition,0.01f);x=AW_SaveCheckInt(x,r->extra->count);
            x=AW_SaveCheckText(x,r->extra->item);
        }
        sum+=x;
    }
    for(sum2=0,i=0;i<l->stolen_count;i++){
        x=AW_SaveCheckText(AW_SaveCheckText(S,l->stolen[i].item),l->stolen[i].owner);
        sum2+=AW_SaveCheckInt(AW_SaveCheckInt(x,l->stolen[i].faction),l->stolen[i].count);
    }
    h=AW_SaveCheckInt(AW_SaveCheckInt(S,(long)sum),(long)sum2);
    for(sum=0,i=0;i<l->content_count;i++)
        sum+=AW_SaveCheckInt(AW_SaveCheckText(AW_SaveCheckInt(S,(long)l->content[i].key),l->content[i].item),
                             l->content[i].count);
    for(sum2=0,i=0;i<l->local_count;i++){
        const aw_ledger_local_t *v=&l->local[i];
        x=AW_SaveCheckInt(AW_SaveCheckInt(S,(long)v->key),(long)v->script);x=AW_SaveCheckInt(x,v->slot);
        sum2+=AW_SaveCheckInt(AW_SaveCheckInt(AW_SaveCheckInt(x,v->global),v->value),(long)v->name);
    }
    h=AW_SaveCheckInt(AW_SaveCheckInt(h,(long)sum),(long)sum2);
    for(sum=0,i=0;i<l->item_local_count;i++){
        const aw_ledger_item_local_t *v=&l->item_local[i];
        x=AW_SaveCheckInt(AW_SaveCheckInt(AW_SaveCheckInt(S,(long)v->holder),(long)v->item),(long)v->serial);
        x=AW_SaveCheckInt(AW_SaveCheckInt(x,(long)v->script),v->slot);
        sum+=AW_SaveCheckInt(AW_SaveCheckInt(x,v->value),(long)v->name);
    }
    for(sum2=0,i=0;i<l->pose_count;i++){
        x=rounded(rounded(AW_SaveCheckInt(S,(long)l->pose[i].key),l->pose[i].pitch,0.1f),l->pose[i].roll,0.1f);
        sum2+=rounded(x,l->pose[i].scale,0.001f);
    }
    h=AW_SaveCheckInt(AW_SaveCheckInt(h,(long)sum),(long)sum2);
    /* the harvested plants (the state block's placement facts) */
    h=AW_SaveCheckInt(h,(long)aw_state.harvest.slots);
    h=AW_SaveCheckBytes(h,aw_state.harvest.facts,sizeof(aw_state.harvest.facts));
    c->hash[AW_SAVECHECK_OBJECTS]=h;
    snprintf(text,sizeof(text),"%d changed, %d stolen marks, %d container changes, %d locals, %d item locals, %d poses, "
             "%lu harvest slots",l->count,l->stolen_count,l->content_count,l->local_count,l->item_local_count,
             l->pose_count,(unsigned long)aw_state.harvest.slots);
    check_line(print,AW_SAVECHECK_OBJECTS,h,text);
    /* actors: the ones the list keeps (any order); never the facing or the hours (they move on). Only the rows the
     * list's form writes (aw_ledger.h AW_LedgerActorSaved): a row with no field left (a respawn, a placed actor
     * forgotten) is not in any save, and a load's scene row is its actor's place at the save, which play moves on
     * (SAVE-LOAD-ACTOR-ROWS-GROW-75: they made the load's 114 against the save's 97) */
    for(sum=0,i=0;i<l->actor_count;i++){
        const aw_ledger_actor_t *a=&l->actor[i];
        if(!AW_LedgerActorSaved(a))continue;
        kept++;
        x=AW_SaveCheckInt(S,(long)a->key);x=AW_SaveCheckInt(x,a->dead);x=AW_SaveCheckInt(x,a->moved);
        x=AW_SaveCheckInt(x,a->fight);x=AW_SaveCheckInt(x,a->follow);x=AW_SaveCheckInt(x,a->pick);
        x=AW_SaveCheckInt(x,a->cleared);x=AW_SaveCheckInt(x,a->room);
        for(k=0;k<3;k++)x=rounded(x,a->origin[k],4.0f);
        x=rounded(x,a->health,1.0f);x=rounded(x,a->died,0.01f);
        sum+=x;dead+=a->dead!=0;
    }
    h=AW_SaveCheckInt(S,(long)sum);
    /* the saved actor rows of every place (aw_save.c, the actor block): taken from the place's actors when a save is
     * written or a place left, read back by a load; any order */
    {
        int rows=0;const aw_saved_actor_t *a=AW_SaveActorRows(&rows);
        for(sum=0,i=0;i<rows;i++){
            x=AW_SaveCheckInt(AW_SaveCheckInt(AW_SaveCheckInt(S,(long)a[i].reference),a[i].scene),a[i].fields);
            for(k=0;k<3;k++){x=rounded(x,a[i].position[k],1.0f);x=rounded(x,a[i].angles[k],1.0f);}
            x=rounded(x,a[i].health,1.0f);
            x=AW_SaveCheckInt(AW_SaveCheckInt(AW_SaveCheckInt(x,a[i].hello_count),a[i].manual_count),a[i].hello_done);
            sum+=x;
        }
        h=AW_SaveCheckInt(AW_SaveCheckInt(h,rows),(long)sum);
        c->hash[AW_SAVECHECK_ACTORS]=h;
        snprintf(text,sizeof(text),"%d kept, %d of them dead; %d saved rows",kept,dead,rows);
    }
    check_line(print,AW_SAVECHECK_ACTORS,h,text);
    /* levelled: the levelled creature points that give a creature here now, each its reference and the creature's
     * record (queued, kept or standing: aw_actors.c AW_ActorsLevelledHere). The list's picks are in the actors part;
     * this is what the place has of them (LOAD-JOINS-READ-OLD-LIST-REROLL-75: a load's joins that read the game before
     * the load rolled its empty points again, 53 creatures at the save and 62 after its load, with the list equal) */
    {
        uint32_t *pairs=NULL;int lv_queued=0,lv_standing=0,lv_points=AW_ActorsLevelledHere(&pairs,&lv_queued,&lv_standing);
        h=AW_SaveCheckInt(S,lv_points);
        for(i=0;i<lv_points;i++)h=AW_SaveCheckInt(AW_SaveCheckInt(h,(long)pairs[2*i]),(long)pairs[2*i+1]);
        free(pairs);
        c->hash[AW_SAVECHECK_LEVELLED]=h;
        if(lv_points<0)snprintf(text,sizeof(text),"not read: no memory for the list");
        else snprintf(text,sizeof(text),"%d creatures of levelled points here: %d standing, %d waiting",lv_points,
                      lv_standing,lv_queued);
    }
    check_line(print,AW_SAVECHECK_LEVELLED,h,text);
    /* packages: the actors' AI packages a save keeps (travel, follow, escort, a script's Wander), each its reference,
     * kind and the actor it follows or escorts, in the window or waiting for their actor (aw_ambient.c
     * AW_AmbientPackagesHere), and what the last save left out (SAVE-PACKAGES-LOAD-READS-64-75: a load read 64) */
    {
        uint32_t *list=NULL;int pk_window=0,pk_waiting=0,pk_left=0,pk=AW_AmbientPackagesHere(&list,&pk_window,&pk_waiting);
        AW_AmbientPackagesLast(&pk_left);
        h=AW_SaveCheckInt(S,pk);
        for(i=0;i<3*pk;i++)h=AW_SaveCheckInt(h,(long)list[i]);
        free(list);
        c->hash[AW_SAVECHECK_PACKAGES]=h;
        if(pk<0)snprintf(text,sizeof(text),"not read: no memory for the list");
        else snprintf(text,sizeof(text),"%d AI packages: %d in the window, %d waiting for their actor; %d left out of the "
                      "last save",pk,pk_window,pk_waiting,pk_left);
    }
    check_line(print,AW_SAVECHECK_PACKAGES,h,text);
    /* spells: the player's list now (any order) and its saved changes */
    player=AW_ActorPlayer();
    spell_count=player?AW_ActorSpells(player,spells,256):0;
    for(sum=0,i=0;i<spell_count;i++){if(!AW_ActorSpellId(spells[i],id,sizeof(id)))id[0]=0;sum+=AW_SaveCheckText(S,id);}
    h=AW_SaveCheckInt(S,(long)sum);
    buf=(unsigned char *)AW_TryMalloc(16384);
    if(buf){n=AW_ActorPlayerSpellsExport(buf,16384);h=AW_SaveCheckInt(h,n);if(n>0)h=AW_SaveCheckBytes(h,buf,(unsigned long)n);}
    c->hash[AW_SAVECHECK_SPELLS]=h;
    snprintf(text,sizeof(text),"%d spells%s",spell_count,buf?"":"; its changes not read (no memory)");
    check_line(print,AW_SAVECHECK_SPELLS,h,text);
    /* effects: never the time left */
    n=AW_EffectsList(AW_ACTOR_PLAYER_REF,fx,AW_EFFECTS_PLAYER);
    for(sum=0,i=0;i<n;i++){
        x=AW_SaveCheckInt(AW_SaveCheckInt(AW_SaveCheckInt(S,fx[i].effect),fx[i].arg),fx[i].source);
        sum+=AW_SaveCheckInt(rounded(x,fx[i].magnitude,0.1f),fx[i].kind);
    }
    h=AW_SaveCheckInt(AW_SaveCheckInt(S,n),(long)sum);
    c->hash[AW_SAVECHECK_EFFECTS]=h;
    snprintf(text,sizeof(text),"%d active",n);
    check_line(print,AW_SAVECHECK_EFFECTS,h,text);
    /* standing: the bounty, the reputation and the factions as the save's block holds them */
    n=buf?AW_StandingExport(buf,16384):-1;
    h=AW_SaveCheckInt(S,n);
    if(n>0)h=AW_SaveCheckBytes(h,buf,(unsigned long)n);
    h=AW_SaveCheckInt(h,AW_StandingCrime());
    if(buf)free(buf);
    c->hash[AW_SAVECHECK_STANDING]=h;
    snprintf(text,sizeof(text),"bounty %d",AW_StandingCrime());
    check_line(print,AW_SAVECHECK_STANDING,h,text);
    /* clock */
    c->minutes=AW_ClockReady()?(long)AW_ClockDays()*1440L+(long)AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")/60000L:-1L;
    if(print){
        if(c->minutes<0)Con_Printf("dbg savecheck: clock (not started)\n");
        else Con_Printf("dbg savecheck: clock (day %ld, %02ld:%02ld; never hashed: checked against the mark's time)\n",
                        c->minutes/1440L,(c->minutes/60L)%24L,c->minutes%60L);
    }
    c->valid=1;
}
#undef S
/* a console save of SLOT (or the file NAME, SLOT -1) was written: its mark, and what dbg savecheck compares with */
static void check_mark_save(int slot,int generation,const char *name)
{
    char what[64],label[16];
    if(slot>=0 && slot<AW_SAVE_SLOTS){
        AW_SaveSlotLabel(slot,label,sizeof(label));
        snprintf(what,sizeof(what),"the save of slot %d (%s)",slot,label);
        check_take(&check_marks[slot],what,0);check_generation[slot]=generation;check_against=&check_marks[slot];
    }else if(name){
        snprintf(what,sizeof(what),"the save file %.40s",name);
        check_take(&check_file,what,0);snprintf(check_file_name,sizeof(check_file_name),"%s",name);
        check_against=&check_file;
    }
}
/* a console load of SLOT's GENERATION (or the file NAME) started: the mark of that save, when this session took it */
static void check_mark_load(int slot,int generation,const char *name)
{
    check_against=NULL;
    if(slot>=0 && slot<AW_SAVE_SLOTS){
        if(check_marks[slot].valid && check_generation[slot]==generation)check_against=&check_marks[slot];
    }else if(name && check_file.valid && !strcmp(check_file_name,name))check_against=&check_file;
}
/* dbg savecheck [mark]: each part's line and the verdict against the mark; mark: a mark of the game now */
static void dbg_savecheck(void)
{
    aw_savecheck_t now;char line[400];
    if(Cmd_Argc()>2 || (Cmd_Argc()==2 && Q_strcasecmp(Cmd_Argv(1),"mark"))){
        refused("savecheck","dbg savecheck prints the parts and compares them with the mark; dbg savecheck mark marks now");
        return;
    }
    if(!sv.active){refused("savecheck","no game in play");return;}
    if(Cmd_Argc()==2){
        check_take(&check_here,"the mark of dbg savecheck mark",0);check_against=&check_here;
        Con_Printf("dbg savecheck: marked %d parts now\n",AW_SAVECHECK_PARTS);
        return;
    }
    check_take(&now,"now",1);
    AW_SaveCheckVerdict(line,sizeof(line),check_against,&now);
    Con_Printf("dbg savecheck: %s\n",line);
}

/* a save into SLOT now; for a manual slot the line ends with the manual slots left after it */
static void save_slot(const char *command,int slot)
{
    char before[112],why[160],tail[48];const char *blocked,*after;int r,generation=-1,s,left=0;aw_slot_info_t o;
    blocked=AW_SaveNotAllowed();
    snprintf(before,sizeof(before),"%.111s",AW_SaveLastOutcome());
    r=AW_SaveWrite(slot);   /* the game's own lines first (Saved ..., Save queued ..., the refusal and its cause) */
    if(r==0){
        after=AW_SaveLastOutcome();
        if(blocked)snprintf(why,sizeof(why),"%.150s",blocked);
        else if(after[0] && strcmp(after,before))
            snprintf(why,sizeof(why),"%.150s",strncmp(after,"unavailable: ",13)?after:after+13);
        else snprintf(why,sizeof(why),"the save was not written (the line above says why)");
        refused(command,why);return;
    }
    if(r==2){   /* inside a script step: written when it ends (aw_save.c AW_SaveTick), its "Saved LABEL" line then */
        live_facts(&o,slot,-1);
        say(command,"queued",&o,"; written when the running script step ends");
        return;
    }
    tail[0]=0;
    if(slot>=AW_SAVE_MANUAL_FIRST && slot<=AW_SAVE_MANUAL_LAST){
        for(s=AW_SAVE_MANUAL_FIRST;s<=AW_SAVE_MANUAL_LAST;s++)
            if(s!=slot && AW_SaveSlotState(AW_SaveProfile(),s)==AW_SLOT_EMPTY)left++;
        snprintf(tail,sizeof(tail),"; manual slots left %d",left);
    }
    if(AW_SaveLastWritten(&generation)!=slot)generation=-1;
    check_mark_save(slot,generation,NULL);   /* dbg savecheck's mark of this save (taken before any line) */
    live_facts(&o,slot,generation);
    say(command,"saved",&o,tail[0]?tail:NULL);
}
/* this character's SLOT loaded (AW_SaveRead: the load menu's path) */
static void load_slot(const char *command,int slot)
{
    uint32_t profile=AW_SaveProfile();aw_save_t *info;int generation;aw_slot_info_t o;
    if(!profile){refused(command,"no character yet: choose one in Load game first (its folder is made by its first save)");return;}
    if(!(info=(aw_save_t *)AW_TryMalloc(sizeof(aw_save_t)))){refused(command,"not enough free memory to read the save");return;}
    generation=AW_SaveSlotNewest(profile,slot,info);
    if(generation<0){free(info);empty_slot(command,profile,slot);return;}
    file_facts(&o,profile,slot,generation,info);
    free(info);
    if(AW_SaveRead(profile,slot)!=1){refused(command,"the load was refused (the line above says why); the current game is kept");return;}
    check_mark_load(slot,generation,NULL);
    say(command,"loading",&o,NULL);
}
/* ---- a save in a named file (dbg savegame file NAME, dbg loadgame file NAME): saves/files/NAME.aws of the game folder */
/* the word "file" first: 1 with the name in *NAME, -1 not this form (a slot, or nothing), 0 refused (said) */
static int file_argument(const char *command,const char **name)
{
    char why[160];
    if(Cmd_Argc()<2 || !AW_SaveCmdFileWord(Cmd_Argv(1)))return -1;
    if(Cmd_Argc()!=3){
        snprintf(why,sizeof(why),"name one file: dbg %s file NAME (1 to %d letters, digits, - and _; it goes to %s)",command,
                 AW_SAVE_FILE_NAME_MAX,AW_SAVE_FILE_FOLDER);
        refused(command,why);return 0;
    }
    *name=Cmd_Argv(2);
    return 1;
}
/* NAME's file into FILE ("saves/files/NAME.aws") and its full path into FULL; 0 said refused */
static int file_names(const char *command,const char *name,char *file,int file_size,char *full,int full_size)
{
    char why[160];
    if(AW_SaveFileName(file,file_size,name) && AW_SaveFilePath(name,full,full_size))return 1;
    snprintf(why,sizeof(why),"%.40s is no save file name (1 to %d letters, digits, - and _; no dot, slash or space)",name,
             AW_SAVE_FILE_NAME_MAX);
    refused(command,why);
    return 0;
}
static void save_file(const char *command,const char *name)
{
    char file[48],full[384],before[112],why[160],tail[400];const char *blocked,*after;aw_slot_info_t o;
    if(!file_names(command,name,file,sizeof(file),full,sizeof(full)))return;
    blocked=AW_SaveNotAllowed();
    snprintf(before,sizeof(before),"%.111s",AW_SaveLastOutcome());
    if(!AW_SaveWriteFile(name)){   /* the game's own lines first (Saved ... to PATH, or the refusal and its cause) */
        after=AW_SaveLastOutcome();
        if(blocked)snprintf(why,sizeof(why),"%.150s",blocked);
        else if(after[0] && strcmp(after,before))
            snprintf(why,sizeof(why),"%.150s",strncmp(after,"unavailable: ",13)?after:after+13);
        else snprintf(why,sizeof(why),"the save file was not written (the line above says why)");
        refused(command,why);return;
    }
    check_mark_save(-1,-1,name);
    live_facts(&o,-1,-1);
    snprintf(o.file,sizeof(o.file),"%.47s",file);
    snprintf(tail,sizeof(tail),"; path %.380s",full);
    say(command,"saved",&o,tail);
}
static void load_file(const char *command,const char *name)
{
    char file[48],full[384],why[200],tail[400];aw_save_t *info;aw_slot_info_t o;
    if(!file_names(command,name,file,sizeof(file),full,sizeof(full)))return;
    if(!(info=(aw_save_t *)AW_TryMalloc(sizeof(aw_save_t)))){refused(command,"not enough free memory to read the save");return;}
    if(!AW_SaveFileInfo(name,info)){
        free(info);
        snprintf(why,sizeof(why),"%.47s is no save this build loads (no such file, or other game data)",file);
        refused(command,why);return;
    }
    file_facts(&o,info->profile,-1,-1,info);
    free(info);
    snprintf(o.file,sizeof(o.file),"%.47s",file);
    if(AW_SaveReadFile(name)!=1){refused(command,"the load was refused (the line above says why); the current game is kept");return;}
    check_mark_load(-1,-1,name);
    snprintf(tail,sizeof(tail),"; path %.380s",full);
    say(command,"loading",&o,tail);
}
/* dbg quicksave: the quick save key's save, with its rule (no save before the character's folder exists) */
static void dbg_quicksave(void)
{
    if(Cmd_Argc()>1){refused("quicksave","the quicksave is slot 0; dbg savegame SLOT writes a manual slot");return;}
    if(!AW_SaveProfile()){refused("quicksave","no character yet: choose one in Load game first, or save once from the menu");return;}
    save_slot("quicksave",0);
}
/* dbg quickload [SLOT]: this character's slot, the quicksave when none is named */
static void dbg_quickload(void)
{
    int slot=slot_argument("quickload");
    if(slot==-2)return;
    load_slot("quickload",slot<0?0:slot);
}
/* dbg savegame [SLOT]: a manual slot, the first free one when none is named; never over a save unasked */
static void dbg_savegame(void)
{
    unsigned char used[AW_SAVE_SLOTS];char why[160],label[16];int asked,slot,s,generation,form;const char *name=NULL;
    uint32_t profile=AW_SaveProfile();aw_save_t *info;aw_slot_info_t o;
    if((form=file_argument("savegame",&name))>=0){if(form)save_file("savegame",name);return;}
    asked=slot_argument("savegame");
    if(asked==-2)return;
    memset(used,0,sizeof(used));
    if(profile)for(s=AW_SAVE_MANUAL_FIRST;s<=AW_SAVE_MANUAL_LAST;s++)used[s]=AW_SaveSlotState(profile,s)!=AW_SLOT_EMPTY;
    slot=AW_SaveCmdManualSlot(asked,used);
    if(slot==-2){
        AW_SaveSlotLabel(asked,label,sizeof(label));
        snprintf(why,sizeof(why),"slot %d (%s) is not a manual slot (1-4, Manual 1 to Manual 4)%s",asked,label,
                 asked?"":"; dbg quicksave writes the quicksave");
        refused("savegame",why);return;
    }
    if(slot<0){   /* all four used, none named: the four listed, nothing written */
        info=(aw_save_t *)AW_TryMalloc(sizeof(aw_save_t));
        for(s=AW_SAVE_MANUAL_FIRST;info && s<=AW_SAVE_MANUAL_LAST;s++){
            generation=AW_SaveSlotNewest(profile,s,info);
            if(generation>=0){file_facts(&o,profile,s,generation,info);say("savegame","used",&o,NULL);}
        }
        if(info)free(info);
        refused("savegame","all 4 manual slots are used; name the one to write over (dbg savegame 1-4)");
        return;
    }
    save_slot("savegame",slot);
}

/* ---- dbg loadgame with no slot: the character's saves in the list box (the console font box of dbg tp) */
#define ROW_LABEL 112
#define ROW_DETAIL 160
typedef struct {
    uint32_t profile;
    int count,slot[AW_SAVE_SLOTS];
    char title[48];
    char label[AW_SAVE_SLOTS][ROW_LABEL],detail[AW_SAVE_SLOTS][ROW_DETAIL];
} save_rows_t;
static save_rows_t *rows;   /* held while the box is open */
static const char *row_label(void *ctx,int row){(void)ctx;return rows && row>=0 && row<rows->count?rows->label[row]:"";}
static const char *row_detail(void *ctx,int row){(void)ctx;return rows && row>=0 && row<rows->count?rows->detail[row]:"";}
static void rows_free(void){if(rows){free(rows);rows=NULL;}}
static void row_chosen(void *ctx,int row)
{
    int slot;
    (void)ctx;
    if(!rows || row<0 || row>=rows->count)return;
    slot=rows->slot[row];
    if(rows->profile!=AW_SaveProfile()){refused("loadgame","the character changed while the list was open");return;}
    load_slot("loadgame",slot);
}
static void rows_closed(void *ctx){(void)ctx;rows_free();}
static void list_saves(void)
{
    aw_save_t *info;aw_slot_info_t o;aw_listbox_spec_t spec;char file[40],label[16];
    uint32_t profile=AW_SaveProfile();int slot,generation,n;
    if(!profile){refused("loadgame","no character yet: choose one in Load game first (its folder is made by its first save)");return;}
    if(AW_ListBoxActive()){refused("loadgame","another list is open; close it first, or name the slot (dbg loadgame SLOT)");return;}
    rows_free();
    info=(aw_save_t *)AW_TryMalloc(sizeof(aw_save_t));
    rows=(save_rows_t *)AW_TryMalloc(sizeof(save_rows_t));
    if(!info || !rows){if(info)free(info);rows_free();refused("loadgame","not enough free memory for the list; name the slot (dbg loadgame SLOT)");return;}
    memset(rows,0,sizeof(*rows));rows->profile=profile;
    for(slot=0;slot<AW_SAVE_SLOTS;slot++){
        if((generation=AW_SaveSlotNewest(profile,slot,info))<0)continue;
        file_facts(&o,profile,slot,generation,info);
        say("loadgame","has",&o,NULL);   /* the console's copy of the list: "dbg loadgame: has slot N (...) file ..." */
        n=rows->count++;rows->slot[n]=slot;
        AW_SaveSlotLabel(slot,label,sizeof(label));
        snprintf(rows->label[n],ROW_LABEL,"%2d %-11s %.30s  %.40s",slot,label,o.has_time && o.date[0]?o.date:"time unknown",
                 o.title[0]?o.title:o.map);
        if(!AW_SaveSlotFile(file,sizeof(file),profile,slot,generation))file[0]=0;
        snprintf(rows->detail[n],ROW_DETAIL,"%.39s; %.31s, level %d; map %.15s; local XYZ %ld %ld %ld",file,o.character,o.level,
                 o.map,(long)o.position[0],(long)o.position[1],(long)o.position[2]);
    }
    free(info);
    if(!rows->count){rows_free();refused("loadgame","this character has no save to load yet");return;}
    Con_Printf("dbg loadgame: listed %d saves of %.31s; choose one in the list, or dbg loadgame SLOT\n",rows->count,
               aw_story.name[0]?aw_story.name:"this character");
    memset(&spec,0,sizeof(spec));
    snprintf(rows->title,sizeof(rows->title),"Load game: %.31s",aw_story.name[0]?aw_story.name:"this character");
    spec.title=rows->title;spec.count=rows->count;spec.label=row_label;spec.chosen=row_chosen;spec.closed=rows_closed;
    spec.detail=row_detail;
    if(!AW_ListBoxOpen(&spec)){
        rows_free();
        Con_Printf("dbg loadgame: the list cannot open now; name the slot (dbg loadgame SLOT)\n");
    }
}
/* dbg loadgame [SLOT]: that save of this character; none named: the list */
static void dbg_loadgame(void)
{
    int slot,form;const char *name=NULL;
    if((form=file_argument("loadgame",&name))>=0){if(form)load_file("loadgame",name);return;}
    slot=slot_argument("loadgame");
    if(slot==-2)return;
    if(slot<0){list_saves();return;}
    load_slot("loadgame",slot);
}
void AW_SaveCmdInit(void)
{
    Cmd_AddCommand("aw_dbg_quicksave",dbg_quicksave);Cmd_AddCommand("aw_dbg_quickload",dbg_quickload);
    Cmd_AddCommand("aw_savegame",dbg_savegame);Cmd_AddCommand("aw_loadgame",dbg_loadgame);
    Cmd_AddCommand("aw_savecheck",dbg_savecheck);
}
