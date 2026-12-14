/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_events.c: dbg events [on [KIND ...] / off / status] (DBG-GAME-EVENT-LINES-73; aw_events.h has the lines and the
 * places they come from). The switch and the printing only: each hook below is bound to the one place where the game
 * makes its change while the feed is on, and every pointer is NULL again when it is off, so off is the game as without
 * this file. A hook reads the change it is handed and the tables (names, the journal's marks) and prints; it changes
 * nothing. Not saved; New Game and a load keep the switch (a debug switch, as aw_remote). */
#include <stdarg.h>
#include "quakedef.h"
#include "aw_events.h"
#include "aw_tryalloc.h"     /* the journal entry's buffer (AW_TryMalloc) */
#include "aw_state.h"
#include "aw_pcstanding.h"
#include "aw_actorstate.h"
#include "aw_mwvm.h"
#include "aw_questbook.h"

unsigned aw_events_mask;
extern int con_asked_reply;   /* console.c: > 0, a reply somebody asked for */
static unsigned long counts[AW_EV_KINDS];
static const char *const kind_names[AW_EV_KINDS]=
    {"journal","quest","topic","item","bounty","faction","spell","global","death"};

unsigned AW_EventsKind(const char *word){
    int k;
    if(!word)return 0;
    for(k=0;k<AW_EV_KINDS;k++)if(!Q_strcasecmp((char *)word,(char *)kind_names[k]))return 1u<<k;
    return 0;
}
const char *AW_EventsKindName(int k){return k>=0 && k<AW_EV_KINDS?kind_names[k]:NULL;}

static void line(unsigned kind,const char *fmt,...){
    char text[320];va_list ap;int k;
    if(!(aw_events_mask&kind))return;
    for(k=0;k<AW_EV_KINDS && !(kind&(1u<<k));k++);
    if(k<AW_EV_KINDS)counts[k]++;
    va_start(ap,fmt);vsnprintf(text,sizeof(text),fmt,ap);va_end(ap);
    /* asked for (dbg events on): printed with the console stream off, to the asker's file when silent (console.c,
     * DEBUG-TEXT-STREAM-SWITCH-73) */
    con_asked_reply++;
    Con_Printf("Event: %s\n",text);
    con_asked_reply--;
}
/* the actor's record id, "player" for the player's own */
static const char *actor_id(const aw_actor_t *a,char *out,int capacity){
    aw_actor_base_t b;
    if(a && a->reference==AW_ACTOR_PLAYER_REF)return "player";
    if(!a || a->base==AW_ACTOR_NONE || !AW_ActorBase(a->base,&b) || !AW_ActorString(b.id,out,capacity) || !out[0])
        return "?";
    return out;
}
static void quest_marks(const char *quest,int32_t index){
    int flags=AW_JournalEntryFlags(quest,index);
    if(flags&AW_QB_FINISHED)line(AW_EV_QUEST,"Quest finished (id: %s, index %ld)",quest,(long)index);
    if(flags&AW_QB_RESTART)line(AW_EV_QUEST,"Quest restarted (id: %s, index %ld)",quest,(long)index);
}

/* DBG-AUTODIALOGUE-73, the journal chain: the entry as the journal page reads it and the quest's row in the quest list
 * (aw_worldui.c AW_JournalEntryShown, the book's own readers). The text is printed whole, on one line, from a buffer of
 * its own (an entry is longer than a line's): up to ENTRY_TEXT bytes, inside console.c's 4096-byte print. */
#define ENTRY_TEXT 3600
static void journal_page(const char *quest,int32_t index){
    char name[AW_QB_TITLE],*text=NULL;int r=0,finished=0,i;
    name[0]=0;
    if(aw_events_mask&AW_EV_JOURNAL){
        if(!(text=(char *)AW_TryMalloc(ENTRY_TEXT)))
            line(AW_EV_JOURNAL,"Journal entry (id: %s, index %ld, not read: no memory)",quest,(long)index);
        else if(!(r=AW_JournalEntryShown(quest,index,text,ENTRY_TEXT,name,sizeof(name),&finished)))
            line(AW_EV_JOURNAL,"Journal entry (id: %s, index %ld, none in the journal table)",quest,(long)index);
        else{
            for(i=0;text[i];i++)if(text[i]=='\n' || text[i]=='\r' || text[i]=='\t')text[i]=' ';
            counts[0]++;   /* the journal kind's count, as line() keeps it */
            con_asked_reply++;
            Con_Printf("Event: Journal entry (id: %s, index %ld, text: %s)%s\n",quest,(long)index,text,r==2?" (cut)":"");
            con_asked_reply--;
        }
    }
    if(aw_events_mask&AW_EV_QUEST)quest_marks(quest,index);
    if(text){
        if(name[0])line(AW_EV_JOURNAL,"Quest status (id: %s, name: %s, %s)",quest,name,finished?"finished":"active");
        else line(AW_EV_JOURNAL,"Quest status (id: %s, no name: not in the quest list)",quest);
        free(text);
    }
}

/* ---- the hooks (aw_events.h) ---- */
static void on_journal(const char *quest,int32_t index,int32_t was,int how){
    if(!quest)return;
    if(how){
        line(AW_EV_JOURNAL,"Journal index set (id: %s, index %ld, was %ld)",quest,(long)index,(long)was);
        if(aw_events_mask&AW_EV_QUEST)quest_marks(quest,index);
        return;
    }
    line(AW_EV_JOURNAL,"Journal updated (id: %s, index %ld)",quest,(long)index);
    journal_page(quest,index);
}
static void on_journal_notice(const char *text,int shown){
    line(AW_EV_JOURNAL,"Journal notice (text: %s, %s)",text?text:"",shown?"shown":"not shown yet: a held notice first");
}
static void on_topic(int row){
    char name[128];
    if(AW_MwscriptTopicName(row,name,sizeof(name))>0)line(AW_EV_TOPIC,"Topic added (id: %s)",name);
    else line(AW_EV_TOPIC,"Topic added (row %d, its name not read)",row);
}
static void on_item(const char *id,int32_t before,int32_t after){
    if(!id)return;
    if(after>before)line(AW_EV_ITEM,"Item added (id: %s, count %ld, now %ld)",id,(long)(after-before),(long)after);
    else line(AW_EV_ITEM,"Item removed (id: %s, count %ld, now %ld)",id,(long)(before-after),(long)after);
}
static void on_standing(int what,const char *faction,int before,int after){
    const char *f=faction?faction:"?";
    switch(what){
    case AW_STANDING_BOUNTY:line(AW_EV_BOUNTY,"Bounty changed (now %d, was %d)",after,before);break;
    case AW_STANDING_REPUTATION:line(AW_EV_FACTION,"Reputation changed (now %d, was %d)",after,before);break;
    case AW_STANDING_RANK:line(AW_EV_FACTION,"Faction rank changed (id: %s, rank %d, was %d)",f,after,before);break;
    case AW_STANDING_EXPELLED:
        if(after)line(AW_EV_FACTION,"Faction expelled (id: %s)",f);
        else line(AW_EV_FACTION,"Faction expulsion cleared (id: %s)",f);
        break;
    case AW_STANDING_FACTION_REPUTATION:
        line(AW_EV_FACTION,"Faction reputation changed (id: %s, now %d, was %d)",f,after,before);break;
    default:break;
    }
}
static void on_spell(const aw_actor_t *a,int spell,int has){
    char id[64],who[64];
    if(!AW_ActorSpellId(spell,id,sizeof(id)) || !id[0])sprintf(id,"row %d",spell);
    line(AW_EV_SPELL,"Spell %s (id: %s, actor: %s)",has?"added":"removed",id,actor_id(a,who,sizeof(who)));
}
static void on_death(const aw_actor_t *a){
    char who[64];
    if(!a)return;
    line(AW_EV_DEATH,"Death (id: %s, reference %lu)",actor_id(a,who,sizeof(who)),(unsigned long)a->reference);
}
static void on_global(int global,int32_t before,int32_t after,int script_name){
    char name[64],script[64];int type=-1,index=AW_MwvmGlobalName(global,&type);
    if(index<0 || AW_MwscriptString(index,name,sizeof(name))<=0)sprintf(name,"global %d",global);
    if(script_name<0 || AW_MwscriptString(script_name,script,sizeof(script))<=0)strcpy(script,"?");
    if(type==2){float now,was;memcpy(&now,&after,sizeof(now));memcpy(&was,&before,sizeof(was));
        line(AW_EV_GLOBAL,"Global set (id: %s, value %g, was %g, script: %s)",name,(double)now,(double)was,script);}
    else line(AW_EV_GLOBAL,"Global set (id: %s, value %ld, was %ld, script: %s)",name,(long)after,(long)before,script);
}

/* the pointers follow the mask: each one bound only while its kind is on */
static void bind(void){
    unsigned m=aw_events_mask;
    aw_event_journal=m&(AW_EV_JOURNAL|AW_EV_QUEST)?on_journal:NULL;
    aw_event_journal_notice=m&AW_EV_JOURNAL?on_journal_notice:NULL;
    aw_event_topic=m&AW_EV_TOPIC?on_topic:NULL;
    aw_item_count_changed=m&AW_EV_ITEM?on_item:NULL;
    aw_standing_changed=m&(AW_EV_BOUNTY|AW_EV_FACTION)?on_standing:NULL;
    aw_actor_spell_changed=m&AW_EV_SPELL?on_spell:NULL;
    aw_actor_died=m&AW_EV_DEATH?on_death:NULL;
    aw_mwvm_global_changed=m&AW_EV_GLOBAL?on_global:NULL;
}
static void status(void){
    int k;
    if(!aw_events_mask){Con_Printf("Events: off (dbg events on [KIND ...] prints the game's changes as Event: lines)\n");return;}
    Con_Printf("Events: on:");
    for(k=0;k<AW_EV_KINDS;k++)if(aw_events_mask&(1u<<k))Con_Printf(" %s %lu",kind_names[k],counts[k]);
    Con_Printf(" (lines printed per kind since on)\n");
}
static void usage(void){
    int k;
    Con_Printf("Usage: dbg events [on [KIND ...] / off / status]; no argument: status. KIND:");
    for(k=0;k<AW_EV_KINDS;k++)Con_Printf(" %s",kind_names[k]);
    Con_Printf(" (none named: every kind).\n");
}
static void events_command(void){
    const char *w=Cmd_Argc()>1?Cmd_Argv(1):"status";int i;unsigned m=0,bit;
    if(!Q_strcasecmp((char *)w,"status")){status();return;}
    if(!Q_strcasecmp((char *)w,"off") || !strcmp(w,"0")){
        aw_events_mask=0;bind();Con_Printf("Events: off\n");return;}
    if(Q_strcasecmp((char *)w,"on") && strcmp(w,"1")){usage();return;}
    for(i=2;i<Cmd_Argc();i++){
        if(!(bit=AW_EventsKind(Cmd_Argv(i)))){Con_Printf("Events: no kind '%s'.\n",Cmd_Argv(i));usage();return;}
        m|=bit;
    }
    if(!m)m=AW_EV_ALL;
    memset(counts,0,sizeof(counts));
    aw_events_mask=m;bind();
    Con_Printf("Events: on (not saved; dbg events off stops them)\n");
    status();
}
void AW_EventsInit(void){
    Cmd_AddCommand("aw_events",events_command);
    aw_events_mask=0;bind();
}
