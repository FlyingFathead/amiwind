/* SPDX-License-Identifier: GPL-3.0-only
 * DBG-SPAWN-SLOT-REUSE-KEEPS-HEALTH-74: a reused dbg spawn slot starts as a new reference. dbg spawn (aw_mwhost.c
 * AW_MwscriptSpawn: the debug spawn menu and command, the stats gym's ring partners, a cut-short rest's creature) keys
 * each actor AW_ACTORS_SPAWNED | slot, 256 slots; from the 257th spawn of a session spawn_slot hands out a slot whose
 * actor is gone again. spawn_slot and the functions it calls (key_forget, actor_forget, ledger_row, hidden_find) are cut
 * unchanged out of the engine tree into spawn_slot_slice.c by tests/test_spawn_slot_reuse_native.py, and run here over
 * the real actor records (aw_actorstate.c, on a table the builder's own writer made), effects (aw_effects.c),
 * always-active spells (aw_spellstore.c) and world change list (aw_ledger.c). The stand-ins: the loaded world's actors
 * (edict_of_ref), the actors' change-list row (aw_actors.c AW_ActorsPlacedForget, tested in test_aw_actors_native.py)
 * and the script values (aw_mwvm.c AW_MwvmForget, tested in aga_mwvm_limits_test.c), both counted.
 *
 * Slot 0: a rat worn out at the ring (health 3, magicka and fatigue down), drained, a spell learnt, an item's charge
 * used, fighting the player, another actor told to fight it, a thing sold to it, a thing taken from its body, disabled
 * and scaled on the world change list, hidden on this map. Slot 1: a person with a disease, its disposition and faction
 * rank changed, then killed. Slot 2: an actor still in the loaded world. Then the slots 3 to 255, and spawns 257, 258
 * and 259: slot 0 and slot 1 again, then slot 3 (slot 2's actor is here). The engine before the fix forgot the row and
 * the script values only: the 257th rat came back at health 3, drained, and the 258th person dead.
 *
 * Usage: aga_spawn_slot_test OUT FILE.awm TEST_SPELL_ROW POX_ROW */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include "aw_tryalloc.h"
#include "aw_actorstate.h"
#include "aw_effects.h"
#include "aw_spellstore.h"
#include "aw_ledger.h"

/* the script host's world as the cut functions see it (aw_mwhost.c; the world change list aw_ledger and its switch
 * aw_ledger_on are aw_ledger.c's own) */
#define MAX_EDICTS 600
static int attached_map=7;
static int spawn_cursor;
static uint32_t here[4];static int nhere;   /* the keys whose actor is in the loaded world */
static int edict_of_ref(uint32_t key){int i;for(i=0;i<nhere;i++)if(here[i]==key)return 10+i;return 0;}
static unsigned long row_forgets,script_forgets;
void AW_ActorsPlacedForget(unsigned reference);
void AW_ActorsPlacedForget(unsigned reference){(void)reference;row_forgets++;}
int AW_MwvmForget(uint32_t reference);
int AW_MwvmForget(uint32_t reference){(void)reference;script_forgets++;return 0;}
#include "spawn_slot_slice.c"

#define KEY(slot) (AW_ACTORS_SPAWNED|(uint32_t)(slot))
#define OTHER 500u
static FILE *out;
static unsigned char *file;static long size;
static int rd(void *c,uint32_t off,void *o,uint32_t n){(void)c;if(off+n>(uint32_t)size)return 1;memcpy(o,file+off,n);return 0;}
/* the record the spawn's first read finds or makes (aw_actorhealth.c AW_ActorVitals: from its base when it has none) */
static void show(const char *what,uint32_t key,int row){
    aw_actor_t *a=AW_ActorGet(key,row,1);aw_actor_base_t b;
    if(!a || !AW_ActorBase(row,&b)){fprintf(out,"%s none\n",what);return;}
    fprintf(out,"%s health %.0f of %u magicka %.0f of %u fatigue %.0f of %u dead %d strength %.0f of %u spells %d "
            "effects %d order %d\n",what,a->dyn_cur[0],b.health,a->dyn_cur[1],b.magicka,a->dyn_cur[2],b.fatigue,
            (a->flags&AWL_DEAD)?1:0,AW_ActorStat(a,AWA_ATTRIBUTE),b.attributes[0],a->nspells,AW_EffectsCountOn(key),
            (a->flags&AWL_COMBAT)?1:0);
}
static void kept(const char *what,uint32_t key){
    int first;aw_ledger_pose_t p;int32_t d;
    fprintf(out,"%s orders %d sold %d charges %d content %d disposition %d rank %d row %d pose %d hidden %d\n",what,
            AW_ActorOrderCount(),AW_SoldCount(),AW_ChargeCount(),AW_LedgerContentOf(&aw_ledger,key,&first),
            AW_LedgerValue(&aw_ledger,AW_LEDGER_DISPOSITIONS,key,&d)?(int)d:-1,AW_LedgerRank(&aw_ledger,key),
            AW_LedgerFind(&aw_ledger,key)>=0,AW_LedgerPose(&aw_ledger,key,&p),hidden_find(key,0)!=NULL);
}
int main(int argc,char **argv){
    FILE *f;aw_actorstate_io_t io={rd,NULL};int rat,npc,spell,pox,n,slot;aw_actor_t *a;aw_ledger_row_t *r;
    if(argc<5 || !(out=fopen(argv[1],"w")))return 2;
    if(!(f=fopen(argv[2],"rb")))return 2;
    fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);file=malloc((size_t)size);
    if(!file || fread(file,1,(size_t)size,f)!=(size_t)size)return 2;
    fclose(f);
    spell=atoi(argv[3]);pox=atoi(argv[4]);
    if(!AW_ActorStateOpen(file,(uint32_t)size,&io))return 3;
    aw_ledger_on=1;
    rat=AW_ActorFind("test_rat");npc=AW_ActorFind("fixed_npc");
    if(rat<0 || npc<0)return 4;

    /* spawn 1, slot 0: a rat, worn out at the ring and everything else kept under its key */
    slot=spawn_slot();fprintf(out,"spawn 1 slot %d\n",slot);
    show("spawn 1",KEY(slot),rat);
    a=AW_ActorGet(KEY(0),rat,0);
    a->dyn_cur[0]=3;a->dyn_cur[1]=a->dyn_base[1]/2;a->dyn_cur[2]=5;AW_ActorMarkChanged(a);
    AW_EffectsLand(a,17,0,10,60,AW_EFFECT_NO_SOURCE);              /* Drain Strength 10 for a minute */
    AW_SpellStoreAdd(a,spell);                                     /* a spell learnt */
    AW_ActorChargeSet(KEY(0),1,100,40);                            /* an enchanted item's charge used */
    AW_ActorOrder(a,AW_ACTOR_PLAYER_REF);                          /* it fights the player */
    AW_ActorOrder(AW_ActorGet(OTHER,npc,1),KEY(0));                /* another actor is told to fight it */
    AW_SoldAdd(KEY(0),"test_ring",1);                              /* sold to it */
    AW_LedgerContentAdd(&aw_ledger,KEY(0),"test_ring",-1);         /* taken from its body */
    r=AW_LedgerPut(&aw_ledger,KEY(0));r->fields=AW_LEDGER_DISABLED|AW_LEDGER_MOVED;
    AW_LedgerPoseSet(&aw_ledger,KEY(0),0,0,2.0f);                  /* a script's Disable and SetScale */
    hidden_find(KEY(0),1)->entity=10;                              /* this map hid its edict */
    show("worn",KEY(0),rat);kept("worn",KEY(0));

    /* spawn 2, slot 1: a person with a disease, its disposition and rank changed, killed */
    slot=spawn_slot();fprintf(out,"spawn 2 slot %d\n",slot);
    a=AW_ActorGet(KEY(slot),npc,1);
    a->dyn_cur[1]=4;a->dyn_cur[2]=10;AW_ActorMarkChanged(a);       /* it cast and ran before it died */
    AW_SpellStoreAdd(a,pox);
    AW_LedgerValueSet(&aw_ledger,AW_LEDGER_DISPOSITIONS,KEY(1),90);AW_LedgerRankSet(&aw_ledger,KEY(1),4);
    AW_ActorKill(a);
    show("killed",KEY(1),npc);kept("killed",KEY(1));

    /* spawn 3, slot 2: one that stays in the loaded world, hurt */
    slot=spawn_slot();fprintf(out,"spawn 3 slot %d\n",slot);
    a=AW_ActorGet(KEY(slot),rat,1);a->dyn_cur[0]=7;AW_ActorMarkChanged(a);here[nhere++]=KEY(slot);

    /* the actors of the slots 0 and 1 are gone (the gym put them back, they were left behind); spawns 4 to 256 */
    for(n=4;n<=256;n++)slot=spawn_slot();
    fprintf(out,"spawn 256 slot %d\n",slot);

    /* spawn 257: slot 0 again, a rat; spawn 258: slot 1 again, the person; spawn 259: slot 2's actor is here */
    row_forgets=script_forgets=0;
    slot=spawn_slot();fprintf(out,"spawn 257 slot %d row forgets %lu script forgets %lu\n",slot,row_forgets,script_forgets);
    show("spawn 257",KEY(slot),rat);kept("spawn 257",KEY(slot));
    slot=spawn_slot();fprintf(out,"spawn 258 slot %d\n",slot);
    show("spawn 258",KEY(slot),npc);kept("spawn 258",KEY(slot));
    slot=spawn_slot();fprintf(out,"spawn 259 slot %d\n",slot);
    a=AW_ActorGet(KEY(2),rat,0);fprintf(out,"here kept health %.0f\n",a?a->dyn_cur[0]:-1.0f);
    fprintf(out,"done\n");
    fclose(out);
    AW_ActorStateClose();AW_LedgerClear(&aw_ledger);free(file);
    return 0;
}
