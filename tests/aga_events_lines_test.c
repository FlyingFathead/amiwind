/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg events' box, dialogue and attack lines (PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74; engine/aga/src/aw_events.h), on the
 * real aw_events.c: "dbg events on box dialogue attack" binds exactly those hooks and no other kind's, "off" unbinds them
 * all, and each hook prints its one line with the player's place: a box with buttons (who raised it, every button, the
 * whole text however long, on one line), a timed notice, the button pressed, the dialogue window opened (by whom, the
 * speaker, the greeting's INFO entry, or the voice line), a topic asked and a Choice taken, an attack against the
 * player with its cause and, for an attacker a script placed, the placer. Fails on the v0.0.74-dev7 code: there is no
 * such kind or hook. QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: the death kind binds the player's kill too, and its line
 * names the one killed by record and reference (fails on v0.0.76-dev4: no such hook or line). */
#include "quakedef.h"
#include "aw_events.h"
#include "aw_actorstate.h"
#include "aw_state.h"
#include "aw_pcstanding.h"
#include "aw_mwvm.h"
#include <assert.h>
#include <stdarg.h>
#include <strings.h>

/* the hooks the other modules define (aw_mwhost.c, aw_dialwin.c, aw_msgbox.c, aw_combat.c, ...) */
void (*aw_actor_died)(const aw_actor_t *a);
void (*aw_actor_spell_changed)(const aw_actor_t *a,int spell,int has);
void (*aw_event_journal)(const char *quest,int32_t index,int32_t was,int how);
void (*aw_event_journal_notice)(const char *text,int shown);
void (*aw_event_topic)(int row);
void (*aw_item_count_changed)(const char *id,int32_t before,int32_t after);
void (*aw_mwvm_global_changed)(int global,int32_t before,int32_t after,int script_name);
void (*aw_standing_changed)(int what,const char *faction,int before,int after);
void (*aw_event_box)(const char *who,const char *text,const char *const *buttons,int count);
void (*aw_event_box_pressed)(const char *who,int button,const char *label,int count);
void (*aw_event_dialogue)(int what,const char *how,const char *speaker,unsigned long reference,const char *topic,
                          int choice,long entry);
void (*aw_event_barter)(const char *speaker,unsigned long reference,const char *item,int buying,int asked,int offered,
                        int roll,float chance,int accepted);
void (*aw_event_attack)(struct edict_s *e,const char *cause);
void (*aw_event_placed)(unsigned long reference,const char *id,const char *who,const char *verb);
void (*aw_event_player_kill)(struct edict_s *e);

/* the tables the other kinds read: nothing here */
int AW_ActorBase(int row,aw_actor_base_t *out){(void)row;(void)out;return 0;}
int AW_ActorSpellId(int spell,char *out,int capacity){(void)spell;(void)out;(void)capacity;return 0;}
int AW_ActorString(int index,char *out,int capacity){(void)index;(void)out;(void)capacity;return 0;}
int AW_JournalEntryFlags(const char *quest,int32_t index){(void)quest;(void)index;return 0;}
int AW_JournalEntryShown(const char *quest,int32_t index,char *text,int capacity,char *name,int name_capacity,int *finished){
    (void)quest;(void)index;(void)text;(void)capacity;(void)name;(void)name_capacity;(void)finished;return 0;}
int AW_MwscriptString(int index,char *out,int capacity){(void)index;(void)out;(void)capacity;return 0;}
int AW_MwscriptTopicName(int row,char *out,int capacity){(void)row;(void)out;(void)capacity;return 0;}
int AW_MwvmGlobalName(int global,int *type){(void)global;(void)type;return -1;}

/* the player's place (aw_interact.c in the engine): the debug HUD's words */
#define AT "map bmcaius, Interior, cell \"Balmora, Caius Cosades' House\", local 10 -20 30, facing N 000 P:0"
static int in_game=1;
int AW_InteractPlaceWords(char *out,int size){
    if(!in_game){snprintf(out,size,"no game");return 0;}
    snprintf(out,size,"%s",AT);return 1;
}

/* the attacker's fields */
char *pr_strings;
static char strings[]="\0ex_test_ghost\0ex_test_rat\0";
static eval_t source_id,reference;
eval_t *GetEdictFieldValue(edict_t *e,char *field){
    (void)e;
    if(!strcmp(field,"aw_source_id"))return &source_id;
    if(!strcmp(field,"aw_ref"))return &reference;
    return NULL;
}

/* the console: every line kept; the command's words */
int con_asked_reply;
static char con_log[16384];static size_t con_len;static int asked_always=1;
void Con_Printf(char *fmt,...){
    va_list a;int n;
    if(con_asked_reply<1)asked_always=0;
    va_start(a,fmt);n=vsnprintf(con_log+con_len,sizeof(con_log)-con_len,fmt,a);va_end(a);
    assert(n>=0 && con_len+(size_t)n<sizeof(con_log));con_len+=(size_t)n;
}
static void con_clear(void){con_len=0;con_log[0]=0;asked_always=1;}
static xcommand_t events;static int argc;static char *argv[8];
void Cmd_AddCommand(char *name,xcommand_t f){if(!strcmp(name,"aw_events"))events=f;}
int Cmd_Argc(void){return argc;}
char *Cmd_Argv(int i){return i>=0 && i<argc?argv[i]:"";}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
static void command(const char *line){
    static char words[256];char *p;
    snprintf(words,sizeof(words),"%s",line);argc=0;
    for(p=strtok(words," ");p && argc<8;p=strtok(NULL," "))argv[argc++]=p;
    events();
}
static int bound_kinds(void){
    return (aw_event_box!=NULL)+(aw_event_box_pressed!=NULL)+(aw_event_dialogue!=NULL)+(aw_event_barter!=NULL)+
           (aw_event_attack!=NULL)+
           (aw_event_placed!=NULL)+(aw_event_journal!=NULL)+(aw_event_journal_notice!=NULL)+(aw_event_topic!=NULL)+
           (aw_item_count_changed!=NULL)+(aw_standing_changed!=NULL)+(aw_actor_spell_changed!=NULL)+
           (aw_actor_died!=NULL)+(aw_mwvm_global_changed!=NULL)+(aw_event_player_kill!=NULL);
}
#define SAID(text) do{assert(!strcmp(con_log,(text)));}while(0)

int main(void){
    static const char *const yes_no[2]={"Yes","No"};
    static edict_t ghost;char longer[1200],expected[1600];int i;
    pr_strings=strings;
    AW_EventsInit();assert(events && bound_kinds()==0);
    /* the three new kinds by their words, any case; no other kind bound with them */
    command("aw_events on box DIALOGUE attack");
    assert(aw_event_box && aw_event_box_pressed && aw_event_dialogue && aw_event_attack && aw_event_placed);
    assert(bound_kinds()==6 && aw_event_barter && aw_events_mask==(AW_EV_BOX|AW_EV_DIALOGUE|AW_EV_ATTACK));
    assert(strstr(con_log,"Events: on: box 0 dialogue 0 attack 0 (lines printed per kind since on)"));
    /* a box with buttons: who raised it, every button, the place, the whole text on one line */
    con_clear();aw_event_box("global script ex_dream","Wake up?\nThe dream fades.",yes_no,2);
    SAID("Event: Message box (by global script ex_dream; buttons 2: [Yes] [No]; at " AT "; text: Wake up? The dream "
         "fades.)\n");
    assert(asked_always);   /* asked for: printed whatever the console's level */
    /* the button the player pressed */
    con_clear();aw_event_box_pressed("global script ex_dream",1,"No",2);
    SAID("Event: Message box button (by global script ex_dream; pressed 2 of 2: [No]; at " AT ")\n");
    /* a timed notice, no buttons; no raiser named: the engine */
    con_clear();aw_event_box(NULL,"Your journal has been updated.",NULL,0);
    SAID("Event: Message box notice (by the engine; no buttons, a timed notice; at " AT "; text: Your journal has been "
         "updated.)\n");
    /* a text longer than any one line of the other kinds: kept whole */
    for(i=0;i<(int)sizeof(longer)-1;i++)longer[i]=(char)('a'+i%26);
    longer[sizeof(longer)-1]=0;
    con_clear();aw_event_box("script ex_box on reference 77",longer,yes_no,1);
    snprintf(expected,sizeof(expected),"Event: Message box (by script ex_box on reference 77; buttons 1: [Yes]; at %s; "
             "text: %s)\n",AT,longer);
    SAID(expected);
    /* the dialogue window: opened by a script's ForceGreeting with the greeting's INFO entry and topic; the voice line */
    con_clear();
    aw_event_dialogue(0,"a script's ForceGreeting from global script ex_dream","caius cosades",57329,"Greeting 1",0,4242);
    SAID("Event: Dialogue opened (by a script's ForceGreeting from global script ex_dream; speaker: caius cosades, "
         "reference 57329; greeting: INFO entry 4242, topic Greeting 1; at " AT ")\n");
    con_clear();aw_event_dialogue(0,NULL,"fargoth",11,"",0,-1);
    SAID("Event: Dialogue opened (by the player's activation; speaker: fargoth, reference 11; greeting: none, the voice "
         "line; at " AT ")\n");
    /* a topic asked, a Choice taken: the answer's INFO entry */
    con_clear();aw_event_dialogue(1,NULL,"caius cosades",57329,"orders",0,4250);
    SAID("Event: Dialogue topic (speaker: caius cosades, reference 57329; topic: orders; answer: INFO entry 4250; at "
         AT ")\n");
    con_clear();aw_event_dialogue(2,NULL,"caius cosades",57329,"I am ready.",2,4251);
    SAID("Event: Dialogue choice (speaker: caius cosades, reference 57329; choice 2: I am ready.; answer: INFO entry 4251;"
         " at " AT ")\n");
    /* TRANSACTIONS-AS-ORIGINAL-75: an offer on a barter page, the haggle's roll and its answer; one taken without */
    con_clear();aw_event_barter("arrille",21452,"iron dagger",1,30,25,17,22.0f,1);
    SAID("Event: Barter offer (speaker: arrille, reference 21452; buying: iron dagger; asked 30, offered 25; roll 17 "
         "against 22; accepted; at " AT ")\n");
    con_clear();aw_event_barter("arrille",21452,"netch leather boots",0,9,9,0,0.0f,1);
    SAID("Event: Barter offer (speaker: arrille, reference 21452; selling: netch leather boots; asked 9, offered 9; no "
         "roll; accepted; at " AT ")\n");
    con_clear();aw_event_barter("arrille",21452,"iron dagger",1,30,12,88,-14.0f,0);
    SAID("Event: Barter offer (speaker: arrille, reference 21452; buying: iron dagger; asked 30, offered 12; roll 88 "
         "against -14; refused; at " AT ")\n");
    /* an attack: the attacker by its record and reference, its point, the cause; an attacker a script placed names
     * its placer, one the wilderness roll placed the roll */
    ghost.v.origin[0]=100;ghost.v.origin[1]=-200;ghost.v.origin[2]=8;source_id.string=1;reference._float=9001;
    aw_event_placed(9001,"ex_test_ghost","global script ex_dream","PlaceAtPC");
    con_clear();aw_event_attack(&ghost,"a script's StartCombat from global script ex_dream");
    SAID("Event: Attack (attacker: ex_test_ghost, reference 9001, at local 100 -200 8; cause: a script's StartCombat "
         "from global script ex_dream; placed by PlaceAtPC from global script ex_dream; at " AT ")\n");
    source_id.string=15;reference._float=9002;
    aw_event_placed(9002,"ex_test_rat","sleep list ex_sleep","the rest's wilderness roll");
    con_clear();aw_event_attack(&ghost,"on sight (Fight 90, rating 120 at 300 units)");
    SAID("Event: Attack (attacker: ex_test_rat, reference 9002, at local 100 -200 8; cause: on sight (Fight 90, rating "
         "120 at 300 units); placed by the rest's wilderness roll from sleep list ex_sleep; at " AT ")\n");
    /* the same reference taken by another record (a placement of an earlier game, the switch kept across New Game):
     * no placer named; the record compared without case */
    source_id.string=1;
    con_clear();aw_event_attack(&ghost,"on sight");
    SAID("Event: Attack (attacker: ex_test_ghost, reference 9002, at local 100 -200 8; cause: on sight; at " AT ")\n");
    aw_event_placed(9002,"EX_Test_Ghost","global script ex_dream","PlaceAtMe");
    con_clear();aw_event_attack(&ghost,"on sight");
    SAID("Event: Attack (attacker: ex_test_ghost, reference 9002, at local 100 -200 8; cause: on sight; placed by "
         "PlaceAtMe from global script ex_dream; at " AT ")\n");
    source_id.string=15;
    /* the counts per kind */
    con_clear();command("aw_events status");
    assert(strstr(con_log,"Events: on: box 4 dialogue 7 attack 4 "));   /* the dialogue's 4 and the 3 barter offers */
    /* on again starts over: the placements forgotten, so the same reference names no placer */
    command("aw_events on attack");assert(bound_kinds()==2 && aw_event_attack && aw_event_placed && !aw_event_box);
    con_clear();aw_event_attack(&ghost,NULL);
    SAID("Event: Attack (attacker: ex_test_rat, reference 9002, at local 100 -200 8; cause: not said; at " AT ")\n");
    /* outside a game: the place says so */
    in_game=0;con_clear();aw_event_attack(&ghost,"a crime");
    assert(strstr(con_log,"; cause: a crime; at no game)\n"));in_game=1;
    /* no kind of that name: refused, nothing changed */
    con_clear();command("aw_events on boxes");
    assert(strstr(con_log,"Events: no kind 'boxes'.") && bound_kinds()==2);
    /* QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: the death kind binds the actor's death and the player's kill, nothing else;
     * the kill line names the one killed by its record and reference, without the place */
    command("aw_events on death");
    assert(bound_kinds()==2 && aw_actor_died && aw_event_player_kill && aw_events_mask==AW_EV_DEATH);
    source_id.string=1;reference._float=381676;
    con_clear();aw_event_player_kill(&ghost);
    SAID("Event: Killed by the player (id: ex_test_ghost, reference 381676)\n");
    assert(asked_always);
    /* a body with no reference field set: reference 0, the line still printed */
    reference._float=0;
    con_clear();aw_event_player_kill(&ghost);
    SAID("Event: Killed by the player (id: ex_test_ghost, reference 0)\n");
    /* another kind on alone: the kill unbound */
    command("aw_events on attack");assert(!aw_event_player_kill && !aw_actor_died);
    source_id.string=15;reference._float=9002;
    /* every kind: the new ones among them; off: every hook NULL again */
    command("aw_events on");assert(bound_kinds()==15 && aw_events_mask==AW_EV_ALL);
    command("aw_events off");assert(bound_kinds()==0 && !aw_events_mask);
    /* a hook unbound is never called by its callers (they test it); nothing printed while off */
    con_clear();command("aw_events status");assert(strstr(con_log,"Events: off"));
    puts("aga_events_lines_test: box, dialogue and attack lines ok");
    return 0;
}
