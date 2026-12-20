/* SPDX-License-Identifier: GPL-3.0-only
 * MWSCRIPT-REPUTATION-DISPOSITION-PARTIAL-68: a person's GetDisposition and its own reputation, through the script
 * host's own code cut out of aw_mwhost.c as it is (person_slice.c, tests/test_person_standing_native.py):
 * disposition_key_ok / keep / restore / kept, reputation_fact, person_reputation, person_reputation_set and
 * disposition_derived, over the live actor records (aw_actorstate.c on a table the builder's own writer made,
 * tests/test_actorstate.py build: Fixed_NPC own disposition 40 and reputation 1, auto_npc 60 and 0, both of the race
 * "Test Race", and the creature test_rat), the world change list and its codec (aw_ledger.c), and the dialogue rule
 * (aw_dial.c AW_DialDisposition, the one the conversation's bar and the barter window read).
 *
 * The rules (OpenMW 0.53): mwscript/statsextensions.cpp OpGetDisposition 777-789 (getDerivedDisposition for an NPC,
 * held to 0 .. 100 by mwmechanics/mechanicsmanagerimp.cpp 475-560; 0 for anything else); mwscript/
 * dialogueextensions.cpp OpGetReputation / OpSetReputation / OpModReputation 202-239 on the reference's NpcStats,
 * mwmechanics/npcstats.cpp setReputation (0 .. 255), saved with the game (components/esm3/npcstats.cpp REPU).
 *
 * What stands in for the rest of the engine (the player's side of the disposition): the player's rank (-1, no
 * faction), bounty, modified Personality, disease, drawn weapon, the Charm on a person and the crime's temporary
 * change are this file's numbers; the strings are the actor table's (AW_ActorString).
 *
 * Usage: aga_person_standing_test OUT FILE.awm */
#include "quakedef.h"
#include "aw_character.h"
#include "aw_actorstate.h"
#include "aw_ledger.h"
#include "aw_dial.h"
#include "aw_crime.h"
#include "aw_pcstanding.h"
#include "aw_tryalloc.h"
#include <assert.h>
#include <stdarg.h>

server_t sv;
server_static_t svs;
edict_t *sv_player;
static dprograms_t fake_progs;
dprograms_t *progs=&fake_progs;
static ddef_t defs[2];
ddef_t *pr_fielddefs=defs;
static char strings[256];
char *pr_strings=strings;
aw_character_t aw_character;
aw_race_t aw_races[16];
static FILE *out;

void AW_MwvmStateChanged(void){}
int AW_MwscriptActors(void){return AW_ActorStateReady();}
void Con_Printf(char *fmt,...){va_list v;va_start(v,fmt);vfprintf(out,fmt,v);va_end(v);}

/* the player's side, as the host reads it (aw_mwhost.c standing_rank, player_attribute, disposition_diseased,
 * disposition_weapon_drawn, disposition_charm; aw_crime.c AW_CrimeDispositionOf; aw_pcstanding.c AW_StandingCrime) */
static int bounty,diseased,weapon_drawn,crime_change;static float personality=30,charm;static unsigned long charm_ref;
static int standing_rank(const char *faction,int *expelled){(void)faction;*expelled=0;return -1;}
static float player_attribute(int i){return i==6?personality:40.0f;}
static int disposition_diseased(int read){(void)read;return diseased;}
static int disposition_weapon_drawn(void){return weapon_drawn;}
static float disposition_charm(unsigned long reference){return reference==charm_ref?charm:0;}
int AW_CrimeDispositionOf(unsigned long ref){(void)ref;return crime_change;}
int AW_StandingCrime(void){return bounty;}
static int read_string(int index,char *text,int capacity){return AW_ActorString(index,text,capacity);}
static int same_id(const char *a,const char *b){
    for(;*a && *b;a++,b++){int x=*a>='A' && *a<='Z'?*a+32:*a,y=*b>='A' && *b<='Z'?*b+32:*b;if(x!=y)return 0;}
    return !*a && !*b;
}
/* the dialogue table's game settings (the original's values for the terms used here) and the rule over them, as
 * aw_dialwin.c AW_DialWindowDerived has it */
static unsigned char settings[4*AW_DIAL_SETTINGS];
static aw_dial_t table;
static void put_setting(int s,float value){
    union {unsigned long u;float f;} v;v.f=value;
    settings[4*s]=(unsigned char)(v.u>>24);settings[4*s+1]=(unsigned char)(v.u>>16);
    settings[4*s+2]=(unsigned char)(v.u>>8);settings[4*s+3]=(unsigned char)v.u;
}
int AW_DialWindowDerived(const aw_dial_facts_t *f,int own){(void)own;return AW_DialDisposition(&table,f,1);}

#include "person_slice.c"

static unsigned char *file;static long size;
static int rd(void *c,uint32_t off,void *o,uint32_t n){(void)c;if(off+n>(uint32_t)size)return 1;memcpy(o,file+off,n);return 0;}
static void open_table(void){
    aw_actorstate_io_t io={rd,NULL};
    assert(AW_ActorStateOpen(file,(uint32_t)size,&io));
}
/* a script's target record, as actor_of makes it (AW_ActorGet, then the list's disposition) */
static aw_actor_t *actor(const char *id,uint32_t reference){
    int row=AW_ActorFind(id);
    assert(row>=0);
    return disposition_restore(AW_ActorGet(reference,row,1));
}
#define FIXED 1234u
#define AUTO 1235u
#define RAT 1300u
#define MADE 0xF00005u     /* a reference a script placed (PlaceAtPC: aw_actors.h AW_ACTORS_PLACED) */
static void dispositions(const char *what){
    fprintf(out,"%s fixed %d auto %d rat %d\n",what,disposition_derived(actor("fixed_npc",FIXED)),
            disposition_derived(actor("auto_npc",AUTO)),disposition_derived(actor("test_rat",RAT)));
}
static void reputations(const char *what){
    fprintf(out,"%s fixed %d auto %d rat %d made %d\n",what,person_reputation(actor("fixed_npc",FIXED)),
            person_reputation(actor("auto_npc",AUTO)),person_reputation(actor("test_rat",RAT)),
            person_reputation(actor("auto_npc",MADE)));
}
/* a script's SetDisposition on a person (host_actor's change: the record, then the list) */
static void set_disposition(const char *id,uint32_t reference,int value){
    aw_actor_t *a=actor(id,reference);
    AW_ActorSetStat(a,AWA_DISPOSITION,(float)value);disposition_keep(a);
}
/* a script's ModReputation / SetReputation on a person (host_call's change) */
static int mod_reputation(const char *id,uint32_t reference,int by){
    aw_actor_t *a=actor(id,reference);int now=person_reputation(a);
    return now>=0 && person_reputation_set(a,now+by);
}
static int set_reputation(const char *id,uint32_t reference,int value){
    aw_actor_t *a=actor(id,reference);
    return person_reputation(a)>=0 && person_reputation_set(a,value);
}
static unsigned char saved[1<<20];

int main(int argc,char **argv){
    FILE *f;int n;
    if(argc<3)return 2;
    if(!(out=fopen(argv[1],"w")))return 2;
    f=fopen(argv[2],"rb");fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);file=malloc((size_t)size);
    if(fread(file,1,(size_t)size,f)!=(size_t)size)return 2;
    fclose(f);
    memset(&table,0,sizeof(table));table.data=settings;table.settings=settings;
    put_setting(AW_DIAL_SET_RACE,5);put_setting(AW_DIAL_SET_PERSONALITY_MULT,0.5f);
    put_setting(AW_DIAL_SET_PERSONALITY_BASE,50);put_setting(AW_DIAL_SET_FACTION_RANK_BASE,1);
    put_setting(AW_DIAL_SET_FACTION_RANK_MULT,0.5f);put_setting(AW_DIAL_SET_FACTION_MOD,3);
    put_setting(AW_DIAL_SET_CRIME,0.01f);put_setting(AW_DIAL_SET_DISEASE,-10);put_setting(AW_DIAL_SET_WEAPON_DRAWN,-5);
    memset(&aw_character,0,sizeof(aw_character));aw_character.valid=1;aw_character.race=0;
    strcpy(aw_races[0].id,"Test Race");strcpy(aw_races[1].id,"Other Race");
    open_table();

    /* GetDisposition: own + the race's 5 + 0.5 x (Personality 30 - 50); a creature 0 */
    dispositions("start");
    charm_ref=FIXED;charm=20;dispositions("charm");charm=0;
    bounty=1000;weapon_drawn=1;diseased=1;dispositions("bad");bounty=weapon_drawn=diseased=0;
    crime_change=-20;dispositions("crime");crime_change=0;
    aw_character.race=1;dispositions("other-race");aw_character.race=0;
    personality=80;dispositions("personality");personality=30;
    /* a script's SetDisposition: the own value changes, the derived one follows, held to 0 .. 100 */
    set_disposition("fixed_npc",FIXED,120);set_disposition("auto_npc",AUTO,-75);dispositions("bounds");
    set_disposition("fixed_npc",FIXED,40);set_disposition("auto_npc",AUTO,60);

    /* GetReputation: the record's; ModReputation 1 on Fixed (Ingwold's greeting: modReputation 1, the speaker's),
     * SetReputation 300 on Auto (held to 255), then ModReputation -300 (held to 0: Auto's own value, so no fact is
     * left for it); a creature has none; a script-placed person keeps its own until its key comes free */
    reputations("rep-start");
    fprintf(out,"rep-changes %d %d %d %d\n",mod_reputation("fixed_npc",FIXED,1),set_reputation("auto_npc",AUTO,300),
            set_reputation("test_rat",RAT,5),set_reputation("auto_npc",MADE,9));
    reputations("rep-set");
    fprintf(out,"rep-mod %d\n",mod_reputation("auto_npc",AUTO,-300));
    reputations("rep-low");
    fprintf(out,"rep-facts %d\n",aw_ledger.fact_count);
    set_reputation("auto_npc",AUTO,7);mod_reputation("fixed_npc",FIXED,1);
    reputations("rep-kept");
    reputation_forget(MADE);
    reputations("rep-forget");
    /* the record pool lets every record go (a map change): the list keeps them */
    AW_ActorStateClose();open_table();
    reputations("rep-pool");
    /* saved and loaded: the list encoded as the save writes it, a restart, the list read back */
    n=AW_LedgerEncode(&aw_ledger,saved,sizeof(saved));
    AW_ActorStateClose();AW_LedgerClear(&aw_ledger);open_table();
    reputations("rep-fresh");
    fprintf(out,"rep-load %d\n",n>0 && AW_LedgerDecode(saved,n,&aw_ledger));
    reputations("rep-loaded");
    /* New Game: the list emptied (aw_save.c AW_SaveReset): the records' values again */
    AW_LedgerClear(&aw_ledger);
    reputations("rep-newgame");
    fprintf(out,"done\n");
    fclose(out);
    return 0;
}
