/* SPDX-License-Identifier: GPL-2.0-or-later
 * MAGIC-BOUND-ITEMS-NOT-GIVEN-72: the save holds a Bound effect's state (aw_bound.h): its item carried and worn, and
 * the item its slot held before, remembered as a named fact of the world change list. Run through the real rule
 * (aw_bound.c), the real inventory rules (aw_inventory.c with AW_INVENTORY_RULES_ONLY, aw_state.c), the real change
 * list (aw_ledger.c) and the real save codec (aw_save_codec.c, feature 32): a game is saved, the rule's memory is
 * forgotten (a new session), the save is loaded and the effect ends. The original keeps the remembered item in the
 * player's saved state (OpenMW 0.53 mwworld/player.cpp setPreviousItem 429-441, written 308, read 406; read, not
 * copied). Four games and two controls (A0, B0: A and B with nothing kept, the rule before the facts), one line each
 * for the save, the load and the end; tests/test_magic_parity.py checks them:
 * A. the iron dagger worn, Bound Dagger cast, saved while it lasts: at its end the iron dagger is worn again;
 * B. saved after its end, before its dagger went (the frame between): the dagger goes at the load, the iron one worn;
 * C. the hand empty before: at its end the dagger goes and the hand stays empty;
 * D. the iron dagger given away while it lasts: at its end nothing is worn. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_story.h"
#include "aw_save.h"
#include "aw_maps.h"
#include "aw_ledger.h"
#include "aw_inventory.h"
#include "aw_bound.h"
aw_race_t aw_races[16];aw_class_t aw_classes[32];aw_birth_t aw_births[16];aw_part_t aw_parts[384];
int aw_race_count=1,aw_class_count=1,aw_birth_count=1,aw_part_count=2;
static aw_save_t save,decoded;
static aw_changes_t changes,back;
static aw_ledger_t live,got;            /* the game's change list; the one a load reads back */
static aw_ledger_t *facts;               /* the one the host's facts are in now */
static unsigned char bytes[AW_SAVE_MAX_BYTES];
static const char fact[]="amiwind:bound:sMagicBoundDaggerID";
static FILE *o;

static void base(void){
    strcpy(aw_races[0].id,"race");strcpy(aw_classes[0].id,"class");strcpy(aw_births[0].id,"birth");
    strcpy(aw_parts[0].id,"head");strcpy(aw_parts[1].id,"hair");aw_parts[1].kind=1;
    memset(&save,0,sizeof(save));
    save.sequence=save.profile=1;strcpy(save.scene,"seyda");strcpy(save.story.name,"Player");
    save.story.stage=AW_STAGE_RELEASED;save.story.ship_disabled=1;save.story.captain=-1;
    save.character.valid=1;save.character.level=1;save.character.hair=1;
    assert(AW_StateSet(&save.state,AW_GLOBAL,"CharGenState",-1));
}
/* the host: Bound Dagger active or not, the two daggers' records, the facts in FACTS */
static int on;
static aw_inventory_item_t rows[2];
static int host_active(int effect){return effect==AW_EFFECT_BOUND_DAGGER && on;}
static int host_read(const char *id,aw_inventory_item_t *out){
    int i;
    for(i=0;i<2;i++)if(!AW_InventoryCompare(rows[i].id,id)){*out=rows[i];return 1;}
    return 0;
}
static int host_fact_get(const char *id,int32_t *out){return AW_LedgerFact(facts,id,out);}
static int host_fact_set(const char *id,int32_t value){return AW_LedgerFactSet(facts,id,value);}
static aw_bound_host_t host;
static const char *worn(const aw_state_t *s){return s->inventory.equipped[AW_SLOT_RIGHT][0]?s->inventory.equipped[AW_SLOT_RIGHT]:"-";}
static long has(aw_state_t *s,const char *id){return (long)AW_StateGet(s,AW_ITEM,id);}
/* the fact in L: "item" (an item's id hash), "empty" (the slot held nothing), "none" (0 or no fact) */
static const char *fact_in(const aw_ledger_t *l){
    int32_t v=0;
    if(!AW_LedgerFact(l,fact,&v) || !v)return "none";
    return v==1?"empty":"item";
}
static void game(const char *name,int worn_before,int ended_before_save,int given_away,int keep){
    int n,size;int32_t saved=0,loaded=0;
    host.fact_get=keep?host_fact_get:NULL;host.fact_set=keep?host_fact_set:NULL;
    base();AW_LedgerClear(&live);facts=&live;AW_BoundReset();
    if(worn_before){assert(AW_ItemAdd(&save.state,"iron dagger",1));assert(AW_InventoryEquip(&save.state,&rows[1]));}
    on=1;n=AW_BoundStep(&save.state,&host,1);
    if(given_away)assert(AW_ItemAdd(&save.state,"iron dagger",-1));
    if(ended_before_save)on=0;   /* ended, not yet stepped: the save falls between */
    (void)AW_LedgerFact(&live,fact,&saved);
    fprintf(o,"%s save %d %ld %s %s\n",name,n,has(&save.state,"Bound_Dagger"),worn(&save.state),fact_in(&live));
    /* the save, a new session (the rule's memory forgotten), the load */
    changes.count=0;changes.ledger=&live;
    size=AW_SaveEncodeChanges(bytes,sizeof(bytes),&save,&changes);assert(size>0);
    AW_BoundReset();
    AW_SaveRelease(&decoded);memset(&decoded,0,sizeof(decoded));
    AW_LedgerClear(&got);back.ledger=&got;
    assert(AW_SaveDecodeChanges(bytes,size,&decoded,&back));
    facts=&got;(void)AW_LedgerFact(&got,fact,&loaded);
    n=AW_BoundStep(&decoded.state,&host,1);
    fprintf(o,"%s load %d %ld %s %s %s\n",name,n,has(&decoded.state,"Bound_Dagger"),worn(&decoded.state),fact_in(&got),
           loaded==saved?"same":"changed");
    /* its end (or the frame after, when it had ended) */
    on=0;n=AW_BoundStep(&decoded.state,&host,0);
    fprintf(o,"%s end %d %ld %s %ld %s\n",name,n,has(&decoded.state,"Bound_Dagger"),worn(&decoded.state),
           has(&decoded.state,"iron dagger"),fact_in(&got));
    AW_ItemsFree(&save.state);AW_SaveRelease(&decoded);memset(&decoded,0,sizeof(decoded));
}
int main(int argc,char **argv){
    int i;
    o=argc>1?fopen(argv[1],"w"):stdout;assert(o);
    aw_save_ledger_rows=AW_LedgerRows;aw_save_ledger_encode=AW_LedgerEncode;aw_save_ledger_decode=AW_LedgerDecode;
    host.active=host_active;host.read=host_read;
    for(i=0;i<2;i++){
        aw_inventory_item_t *r=&rows[i];
        memset(r,0,sizeof(*r));strcpy(r->id,i?"iron dagger":"Bound_Dagger");r->category=AW_INV_WEAPON;
        r->slots=1U<<AW_SLOT_RIGHT;r->health=100;r->flags=AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED|AW_INV_DROP;
    }
    game("A",1,0,0,1);
    game("B",1,1,0,1);
    game("C",0,0,0,1);
    game("D",1,0,1,1);
    /* the controls: A and B with nothing kept in the save (the rule before the facts, v0.0.72-dev9 bcb683917): the
     * iron dagger is not worn again, and a dagger saved past its effect's end is never taken */
    game("A0",1,0,0,0);
    game("B0",1,1,0,0);
    AW_LedgerClear(&live);AW_LedgerClear(&got);
    fprintf(o,"done\n");
    if(o!=stdout)fclose(o);
    return 0;
}
