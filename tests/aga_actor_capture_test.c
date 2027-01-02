/* SPDX-License-Identifier: GPL-3.0-only
 * EVERY-RESIDENT-SAVED-AS-HURT-74 (ACTOR-HEALTH-STATES-74): the change list's rows at a place's unload (aw_actors.c
 * AW_ActorsCapture and Capture, cut unchanged out of the engine tree into capture_slice.c by
 * tests/test_actor_capture_native.py) over the real actor records (aw_actorstate.c, a table the builder's own writer
 * made) and the real actor health module (aw_actorhealth.c). The slice is this tree's, or the engine's before v0.0.74-dev8
 * (its own text at the line's base commit, with the script host's hurt answer it asked, aw_mwhost.c actor_hurt_record):
 * then it read every resident's entity health field, 0, as the actor's health.
 *
 * Six residents, each entity's health field 0 as the game has it: one never touched (no record); one whose record a
 * greeting or a script's read made (full, 50 of 50); one hurt to 32 of 50; one killed by the record's own kill; one
 * fighting (its sheet at 41 of 50); one a fight's dead body. The stand-ins: the change list's rows (aw_ledger.c
 * AW_LedgerActor, a table here), the entity fields, the fight slots, the place (outdoors, no island shift, hour 10).
 * SAVE-LOAD-ACTOR-ROWS-GROW-75: two more, each with a row a save's load made of its entry (a scene row, marked): one
 * calm and whole (its row goes at the unload: the save held it as an entry of a live actor, not as a row of the list;
 * before v0.0.75 the row stayed and the next save wrote it as one), one hurt to 30 of 50 (its row stays, now a row of
 * play).
 *
 * Usage: aga_actor_capture_test OUT FILE.awm */
#include "quakedef.h"
#include "aw_combat.h"
#include "aw_character.h"
#include "aw_actorstate.h"
#include "aw_ledger.h"
#if __has_include("aw_placemark.h")
#include "aw_placemark.h"
#endif
#include <assert.h>
#if defined(__has_include)
#if __has_include("aw_actorhealth.h")
#include "aw_actorhealth.h"
#endif
#endif
typedef aw_ledger_actor_t change_t;

server_t sv;
server_static_t svs;
edict_t *sv_player;
aw_character_t aw_character;
static char strings[256];
char *pr_strings=strings;
#define ENTS 10
#ifndef AW_LEDGER_ACTOR_SCENE
#define AW_LEDGER_ACTOR_SCENE 1U   /* the engine before v0.0.75 had no scene mark: its rows keep the byte at 0 */
#endif
static edict_t ents[ENTS];
static eval_t fields[ENTS][2];          /* aw_ref, aw_source_id */
static aw_fighter_t sheets[ENTS];
static int states[ENTS];                /* 0 not fighting, 1 fighting, 2 a fight's body */
static FILE *out;
int NUM_FOR_EDICT(edict_t *e){return (int)(e-ents);}
eval_t *GetEdictFieldValue(edict_t *e,char *name){
    int n=NUM_FOR_EDICT(e);
    return !strcmp(name,"aw_ref")?&fields[n][0]:!strcmp(name,"aw_source_id")?&fields[n][1]:NULL;
}
const aw_fighter_t *AW_CombatFighter(edict_t *e){int n=NUM_FOR_EDICT(e);return states[n]?&sheets[n]:NULL;}
int AW_CombatSlotState(edict_t *e,float *health){
    int n=NUM_FOR_EDICT(e);
    if(states[n] && health)*health=sheets[n].health;
    return states[n];
}
void AW_MwvmStateChanged(void){}
int AW_CompanionEdict(edict_t *e){(void)e;return 0;}

/* the change list's rows (aw_ledger.c AW_LedgerActor): MAKE makes a missing one */
static change_t rows[ENTS];static uint32_t row_refs[ENTS];static int nrows;
static change_t *Change(float ref,int make){
    int i;
    if(!(ref>=1 && ref<=16777215.0f))return NULL;
    for(i=0;i<nrows;i++)if(row_refs[i]==(uint32_t)ref)return &rows[i];
    if(!make || nrows>=ENTS)return NULL;
    memset(&rows[nrows],0,sizeof(rows[nrows]));row_refs[nrows]=(uint32_t)ref;rows[nrows].key=(uint32_t)ref;
    return &rows[nrows++];
}
/* the list and its drop (aw_ledger.c AW_LedgerActorDrop), asked at the unload of a scene row its actor did not take */
aw_ledger_t aw_ledger;
void AW_LedgerActorDrop(aw_ledger_t *l,uint32_t key){
    int i;
    (void)l;
    for(i=0;i<nrows;i++)if(row_refs[i]==key){
        memmove(&rows[i],&rows[i+1],sizeof(rows[0])*(size_t)(nrows-i-1));
        memmove(&row_refs[i],&row_refs[i+1],sizeof(row_refs[0])*(size_t)(nrows-i-1));
        nrows--;return;
    }
}
static int IslandOffset(float *d){d[0]=d[1]=d[2]=0;return 1;}
static long RoomNumber(void){return 0;}
static float GameHours(void){return 10;}
/* the script host's answer the engine before v0.0.74-dev8 asked (aw_mwhost.c binds it at init) */
int (*aw_actor_hurt_record)(unsigned reference,float health);
#include "capture_slice.c"

static int string_at=1;
static string_t str(const char *s){int at=string_at;strcpy(strings+at,s);string_at+=(int)strlen(s)+1;return at;}
static edict_t *resident(int n,uint32_t ref){
    edict_t *e=&ents[n];
    memset(e,0,sizeof(*e));e->v.classname=str("aw_npc");e->v.health=0;   /* world.qc aw_npc sets no health */
    fields[n][0]._float=(float)ref;fields[n][1].string=str("fixed_npc");
    return e;
}
static unsigned char *file;static long size;
static int rd(void *c,uint32_t off,void *o,uint32_t n){(void)c;if(off+n>(uint32_t)size)return 1;memcpy(o,file+off,n);return 0;}
int main(int argc,char **argv){
    static const char *const names[ENTS]={"","untouched","full","hurt","killed","fighting","body","scene","scenehurt",""};
    change_t *scene;
    FILE *f;aw_actorstate_io_t io={rd,NULL};int row,n;aw_actor_t *a;
    if(argc<3)return 2;
    if(!(out=fopen(argv[1],"w")))return 2;
    f=fopen(argv[2],"rb");fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);file=malloc((size_t)size);
    if(fread(file,1,(size_t)size,f)!=(size_t)size)return 2;
    fclose(f);
    assert(AW_ActorStateOpen(file,(uint32_t)size,&io));
    row=AW_ActorFind("fixed_npc");
    memset(ents,0,sizeof(ents));sv_player=&ents[0];ents[0].v.health=100;ents[0].v.classname=str("player");
    for(n=1;n<=8;n++)resident(n,(uint32_t)(3000+n));
    AW_ActorGet(3002,row,1);                                    /* full: a greeting or a script's read made it */
    a=AW_ActorGet(3003,row,1);a->dyn_cur[0]=32;AW_ActorMarkChanged(a);   /* hurt: 32 of 50 */
    AW_ActorKill(AW_ActorGet(3004,row,1));                      /* killed: the record's own kill */
    sheets[5].health=41;sheets[5].health_max=50;sheets[5].fatigue=80;sheets[5].fatigue_max=100;sheets[5].magicka=20;
    states[5]=1;AW_ActorGet(3005,row,1);                        /* fighting: its sheet newer than its record */
    sheets[6].dead=1;states[6]=2;AW_ActorGet(3006,row,1);       /* a fight's dead body */
    /* a load's scene rows (aw_actors.c SaveImport marks each row it makes of a save's entry) */
    scene=Change(3007,1);scene->moved=1;scene->origin[0]=40;scene->unused=AW_LEDGER_ACTOR_SCENE;   /* calm and whole */
    a=AW_ActorGet(3008,row,1);a->dyn_cur[0]=30;AW_ActorMarkChanged(a);                             /* hurt: 30 of 50 */
    scene=Change(3008,1);scene->moved=1;scene->origin[0]=80;scene->unused=AW_LEDGER_ACTOR_SCENE;
    bind_hurt();                                                /* the old engine's hurt answer, as its init bound it */
    for(n=1;n<=8;n++)AW_ActorsCapture(&ents[n]);
    fprintf(out,"rows %d\n",nrows);
    for(n=1;n<=8;n++){
        change_t *c=Change((float)(3000+n),0);
        if(c && n>=7)fprintf(out,"row %s dead %d fight %d moved %d health %.0f scene %d\n",names[n],c->dead,c->fight,
            c->moved,c->health,(c->unused&AW_LEDGER_ACTOR_SCENE)!=0);
        else if(c)fprintf(out,"row %s dead %d fight %d moved %d health %.0f\n",names[n],c->dead,c->fight,c->moved,c->health);
        else fprintf(out,"row %s none\n",names[n]);
    }
    fprintf(out,"done\n");
    fclose(out);
    AW_ActorStateClose();free(file);
    return 0;
}
