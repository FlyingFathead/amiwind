/* SPDX-License-Identifier: GPL-3.0-only
 * TRANSACTIONS-AS-ORIGINAL-75 (fix a): a character's own disposition, as a conversation or a script leaves it, kept
 * through a save, a load and a restart from that save, and through the record pool letting it go (a map change), each
 * character apart. The engine's own code: the live records (aw_actorstate.c over a table the builder's own writer
 * made, tests/test_actorstate.py build), the world change list and its codec (aw_ledger.c), and the script host's
 * disposition calls and the save's actor records step, cut out of aw_mwhost.c as they are (disposition_slice.c,
 * tests/test_disposition_save_native.py): disposition_keep / restore / kept, speaker_actor,
 * AW_MwscriptSpeakerDisposition (what a conversation opens with), AW_MwscriptSetSpeakerDisposition (what a persuasion
 * and the goodbye write, aw_dialwin.c persuade / goodbye), records_alloc and actor_records_export (script_export).
 * The load is script_import's records step (aw_mwhost.c: AW_ActorStateImportRecords of the list's bytes).
 *
 * The rule (OpenMW 0.53 mwmechanics/npcstats.cpp: the base disposition is the NPC's own saved state, written by
 * DialogueManager::goodbyeSelected and the scripts' SetDisposition / ModDisposition, statsextensions.cpp, unclamped
 * there): the value the game reached comes back after the load, whatever it is, and the save is never refused for it
 * (SAVE-REFUSED-VALUE-RANGE-NIBANI-75).
 *
 * Usage: aga_disposition_save_test OUT FILE.awm */
#include "quakedef.h"
#include "aw_character.h"
#include "aw_actorstate.h"
#include "aw_ledger.h"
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
static FILE *out;
static unsigned long changed_calls;

void AW_MwvmStateChanged(void){changed_calls++;}
int AW_MwscriptActors(void){return AW_ActorStateReady();}
void AW_CombatSheetsStore(void);
void AW_CombatSheetsStore(void){}
void Con_Printf(char *fmt,...){va_list v;va_start(v,fmt);vfprintf(out,fmt,v);va_end(v);}

#include "disposition_slice.c"

static unsigned char *file;static long size;
static int rd(void *c,uint32_t off,void *o,uint32_t n){(void)c;if(off+n>(uint32_t)size)return 1;memcpy(o,file+off,n);return 0;}
static void open_table(void){
    aw_actorstate_io_t io={rd,NULL};
    assert(AW_ActorStateOpen(file,(uint32_t)size,&io));
}
/* what a conversation opens with for each character (its own disposition; the table's base as the fallback) */
static void read_line(const char *what){
    fprintf(out,"%s fixed %d auto %d other %d\n",what,AW_MwscriptSpeakerDisposition("fixed_npc",1234,40),
            AW_MwscriptSpeakerDisposition("auto_npc",1235,60),AW_MwscriptSpeakerDisposition("fixed_npc",1236,40));
}
static unsigned char saved[1<<20];
/* the save: script_export's actor records step, then the list encoded as the save writes it */
static int save(void){
    int n;
    if(!actor_records_export(&aw_ledger))return -1;
    n=AW_LedgerEncode(&aw_ledger,saved,sizeof(saved));
    AW_LedgerRecordsSet(&aw_ledger,NULL,0);   /* held only until the save is written */
    return n;
}
/* a restart from that save: nothing of the session left, the table opened again, the list read, the records back */
static int load(int bytes){
    int ok;
    AW_ActorStateClose();AW_LedgerClear(&aw_ledger);
    open_table();
    read_line("fresh");
    if(!AW_LedgerDecode(saved,bytes,&aw_ledger))return 0;
    ok=!aw_ledger.records_bytes || AW_ActorStateImportRecords(aw_ledger.records,aw_ledger.records_bytes);
    AW_LedgerRecordsSet(&aw_ledger,NULL,0);
    return ok;
}

int main(int argc,char **argv){
    FILE *f;int n;int32_t v;
    if(argc<3)return 2;
    if(!(out=fopen(argv[1],"w")))return 2;
    f=fopen(argv[2],"rb");fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);file=malloc((size_t)size);
    if(fread(file,1,(size_t)size,f)!=(size_t)size)return 2;
    fclose(f);
    open_table();
    read_line("start");

    /* a conversation with Fixed (reference 1234, its own disposition 40): an Admire that succeeds (+15 for the talk,
     * +5 kept) writes the current one at the persuasion and the kept one at the goodbye (aw_dialwin.c persuade,
     * goodbye); a script's SetDisposition on Auto (1235) to 75; 1236, another Fixed, untouched */
    AW_MwscriptSetSpeakerDisposition("fixed_npc",1234,55);
    read_line("talk");
    AW_MwscriptSetSpeakerDisposition("fixed_npc",1234,45);
    AW_MwscriptSetSpeakerDisposition("auto_npc",1235,75);
    read_line("goodbye");
    fprintf(out,"list fixed %d auto %d other %d\n",AW_LedgerValue(&aw_ledger,AW_LEDGER_DISPOSITIONS,1234,&v)?(int)v:-999,
            AW_LedgerValue(&aw_ledger,AW_LEDGER_DISPOSITIONS,1235,&v)?(int)v:-999,
            AW_LedgerValue(&aw_ledger,AW_LEDGER_DISPOSITIONS,1236,&v)?(int)v:-999);

    /* the record pool lets every record go (a map change past the pool, ACTOR-STATE-POOL-LIMITS-54): the world change
     * list alone holds them, and a record made again takes them */
    AW_ActorStateClose();open_table();
    read_line("pool");

    /* save, restart from it */
    n=save();fprintf(out,"save1 %d\n",n>0);
    fprintf(out,"load1 %d\n",load(n));
    read_line("loaded1");

    /* the loaded game changes Fixed again (a Taunt kept at -10: 35) and is saved and loaded once more */
    AW_MwscriptSetSpeakerDisposition("fixed_npc",1234,35);
    n=save();fprintf(out,"save2 %d\n",n>0);
    fprintf(out,"load2 %d\n",load(n));
    read_line("loaded2");

    /* back at its own value: no row left on the list, and the load gives the table's */
    AW_MwscriptSetSpeakerDisposition("auto_npc",1235,60);
    n=save();fprintf(out,"save3 %d\n",n>0);
    fprintf(out,"load3 %d rows %d\n",load(n),aw_ledger.value_count[AW_LEDGER_DISPOSITIONS]);
    read_line("loaded3");

    /* every value the game can reach: a goodbye's clamp allows an own disposition under 0 (aw_dialwin.c goodbye: v
     * down to minus the derived part), a script's ModDisposition has no bound (OpenMW statsextensions.cpp), the record
     * holds a short: the far ends come back and the save is not refused */
    AW_MwscriptSetSpeakerDisposition("fixed_npc",1234,-75);
    AW_MwscriptSetSpeakerDisposition("auto_npc",1235,250);
    AW_MwscriptSetSpeakerDisposition("fixed_npc",1236,32767);
    n=save();fprintf(out,"save4 %d\n",n>0);
    fprintf(out,"load4 %d\n",load(n));
    read_line("loaded4");
    AW_MwscriptSetSpeakerDisposition("fixed_npc",1236,-32768);
    n=save();fprintf(out,"save5 %d\n",n>0);
    fprintf(out,"load5 %d\n",load(n));
    read_line("loaded5");
    fprintf(out,"changed %d\n",changed_calls>0);
    fprintf(out,"done\n");
    fclose(out);
    return 0;
}
