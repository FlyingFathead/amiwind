/* SPDX-License-Identifier: GPL-2.0-or-later
 * DOOR-TRAPS-NOT-SPRUNG-55 (TRAPS-WHEN-OPENED-63): a sprung trap's spell lands on the one who opened the trapped door
 * or container, the player, through the real cast (aw_cast.c AW_CastOn) and the script host's own trap_cast, cut out
 * of aw_mwhost.c by tests/test_trap_cast_native.py into trap_slice.c. The rule (OpenMW 0.53 mwworld/actiontrap.cpp,
 * read, not copied): the trap is cast by the trapped object on the actor who opened it; the object is no actor, so
 * its Touch and Target effects land on that actor and its Self effects on no one. The spell table here (the actor
 * table's rows in the engine) holds the masters' trap_frost00 (Frost Damage 20 on Touch) and a mixed one (a Self, a
 * Touch and a Target part); the landing (aw_mwhost.c AW_MwscriptLand in the engine) records what reached whom. The
 * door's and the container's use reaching aw_trap_cast with the spell's id are tests/aga_hinged_door_test.c's and
 * tests/aga_focus_pickup_test.c's. Every landing is printed; the Python side checks them. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "quakedef.h"
#include "aw_cast.h"

edict_t *sv_player;   /* the server's player edict (sv_main.c): none here; a trap has no caster either */
/* the actor table's trap spell rows by id, as the console's sorted id lookup answers them (aw_mwhost.c console_row) */
static int lookups;
static int console_spell_row(const char *id){
    lookups++;
    if(!strcmp(id,"trap_frost00"))return 7;
    if(!strcmp(id,"mixed trap"))return 8;
    return -1;
}
#include "trap_slice.c"

int AW_ActorSpellEffects(int spell,aw_spell_effect_t *out,int max){
    int n=0;
    memset(out,0,sizeof(*out)*(size_t)max);
    if(spell==7 && max>=1){out[0].effect=16;out[0].range=AW_RANGE_TOUCH;out[0].magnitude_min=out[0].magnitude_max=20;n=1;}
    if(spell==8 && max>=3){
        out[0].effect=75;out[0].range=AW_RANGE_SELF;out[0].magnitude_min=out[0].magnitude_max=5;      /* Restore Health */
        out[1].effect=27;out[1].range=AW_RANGE_TOUCH;out[1].magnitude_min=out[1].magnitude_max=3;     /* Poison */
        out[1].duration=10;
        out[2].effect=14;out[2].range=AW_RANGE_TARGET;out[2].magnitude_min=out[2].magnitude_max=15;   /* Fire Damage */
        n=3;
    }
    return n;
}
int AW_ActorMagicEffect(int index,aw_mgef_t *out){memset(out,0,sizeof(*out));(void)index;return 1;}
aw_actor_t *AW_MwscriptActorOf(edict_t *e,int *row){(void)e;if(row)*row=-1;return NULL;}
/* the landing: on whom (NULL the player), which range, which effects */
static struct {edict_t *on;int range,n,effect[4],source;} lands[16];static int nlands;
int AW_MwscriptLand(edict_t *target,const aw_spell_effect_t *e,const aw_mgef_t *m,int n,int range,int source){
    int i,k=0;(void)m;
    assert(nlands<16);
    lands[nlands].on=target;lands[nlands].range=range;lands[nlands].source=source;
    for(i=0;i<n;i++)if(e[i].range==range && k<4)lands[nlands].effect[k++]=e[i].effect;
    lands[nlands].n=k;nlands++;
    return k;
}
/* MAGIC-ABSORB-CASTER-GAINS-NOTHING-72: the cast's landing names its caster (aw_mwhost.c AW_MwscriptLandFrom): a trap
 * has none (the trapped object is no actor); recorded as the plain landing */
int AW_MwscriptLandFrom(edict_t *caster,edict_t *target,const aw_spell_effect_t *e,const aw_mgef_t *m,int n,int range,
                        int source,int cost){
    (void)cost;assert(caster==NULL);
    return AW_MwscriptLand(target,e,m,n,range,source);
}
/* MAGIC-STRIKE-TOUCH-AREA-NO-BURST-76: a Touch or Target landing at once bursts its area effects around the one it
 * reached (aw_cast.c burst), a pass over the server's edicts: the traps here have no area, so no look is asked and no
 * edict is read (none are here; the burst itself is tests/test_magic_parity.py AreaBurstTests') */
server_t sv;
int pr_edict_size;
eval_t *GetEdictFieldValue(edict_t *ed,char *field){(void)ed;(void)field;return NULL;}
vec_t Length(vec3_t v){(void)v;return 0;}
static int area_looks;
int AW_MagicAreaLook(const float at[3],int mgef,float feet){(void)at;(void)mgef;(void)feet;area_looks++;return 0;}
static void show(const char *what){
    int i,j;
    printf("%s:",what);
    for(i=0;i<nlands;i++){
        printf(" [%s range %d row %d",lands[i].on==NULL?"player":"actor",lands[i].range,lands[i].source);
        for(j=0;j<lands[i].n;j++)printf(" effect %d",lands[i].effect[j]);
        printf("]");
    }
    printf("\n");
    nlands=0;
}
int main(void){
    /* the masters' frost trap: its Touch Frost Damage lands on the player */
    printf("frost %d\n",trap_cast("trap_frost00"));show("frost lands");
    /* a mixed trap: Touch and Target on the player, the Self part on no one (the object is no actor) */
    printf("mixed %d\n",trap_cast("mixed trap"));show("mixed lands");
    /* a spell the table does not hold: nothing lands, the trap is still spent by the caller (AW_TrapSpring) */
    printf("unknown %d\n",trap_cast("no such trap"));show("unknown lands");
    printf("lookups %d\n",lookups);
    printf("area looks %d\n",area_looks);
    return 0;
}
