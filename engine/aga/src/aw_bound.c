/* SPDX-License-Identifier: GPL-2.0-or-later
 * MAGIC-BOUND-ITEMS-NOT-GIVEN-72: the Bound effects' weapons and armour (the rule: aw_bound.h). */
#include <string.h>
#include "aw_bound.h"

/* the items' settings and Morrowind.esm's values (Tribunal and Bloodmoon change none of them), in the order of their
 * effects; Bound Gloves gives the last two */
static const struct {const char *setting,*id;} kinds[AW_BOUND_ITEMS]={
    {"sMagicBoundDaggerID","Bound_Dagger"},
    {"sMagicBoundLongswordID","Bound_Longsword"},
    {"sMagicBoundMaceID","Bound_Mace"},
    {"sMagicBoundBattleAxeID","Bound_Battle_Axe"},
    {"sMagicBoundSpearID","Bound_Spear"},
    {"sMagicBoundLongbowID","Bound_Longbow"},
    {"sMagicBoundCuirassID","Bound_Cuirass"},
    {"sMagicBoundHelmID","Bound_Helm"},
    {"sMagicBoundBootsID","Bound_Boots"},
    {"sMagicBoundShieldID","Bound_Shield"},
    {"sMagicBoundRightGauntletID","Bound_Gauntlet_Right"},
    {"sMagicBoundLeftGauntletID","Bound_Gauntlet_Left"},
};
#define GLOVES_RIGHT 10
/* the first item EFFECT gives (Bound Gloves: the right gauntlet, the left one after it), -1 none */
static int item_of(int effect){
    if(effect==AW_EFFECT_BOUND_DAGGER)return 0;
    if(effect==AW_EFFECT_BOUND_LONGSWORD)return 1;
    if(effect==AW_EFFECT_BOUND_MACE)return 2;
    if(effect==AW_EFFECT_BOUND_BATTLE_AXE)return 3;
    if(effect==AW_EFFECT_BOUND_SPEAR)return 4;
    if(effect==AW_EFFECT_BOUND_LONGBOW)return 5;
    if(effect==AW_EFFECT_BOUND_CUIRASS)return 6;
    if(effect==AW_EFFECT_BOUND_HELM)return 7;
    if(effect==AW_EFFECT_BOUND_BOOTS)return 8;
    if(effect==AW_EFFECT_BOUND_SHIELD)return 9;
    if(effect==AW_EFFECT_BOUND_GLOVES)return GLOVES_RIGHT;
    return -1;
}
/* how many items EFFECT gives: 2 for Bound Gloves */
static int items_of(int effect){return item_of(effect)<0?0:item_of(effect)==GLOVES_RIGHT?2:1;}
static struct {
    unsigned char held[AW_BOUND_ITEMS];      /* the items given and not taken yet: one for each active entry */
    unsigned char refused[AW_BOUND_ITEMS];   /* its item could not be worn: none given until the effect is gone */
    char prev[AW_BOUND_ITEMS][64];    /* the item the slot held before the first of them (the catalogue's spelling) */
    char id[AW_BOUND_ITEMS][64];      /* the settings' ids, read once */
    int ids_read;
    unsigned long counts[4];
} bound;

int AW_BoundEffect(int i){
    int effect;
    for(effect=AW_EFFECT_BOUND_DAGGER;effect<=AW_EFFECT_BOUND_GLOVES;effect++)
        if(item_of(effect)>=0 && i>=item_of(effect) && i<item_of(effect)+items_of(effect))return effect;
    return -1;
}
const char *AW_BoundSetting(int i){return i>=0 && i<AW_BOUND_ITEMS?kinds[i].setting:NULL;}
const char *AW_BoundDefault(int i){return i>=0 && i<AW_BOUND_ITEMS?kinds[i].id:NULL;}
/* an id into one of the 64-byte fields, cut at 63 */
static void copy_id(char *out,const char *id){
    size_t n=strlen(id);
    if(n>63)n=63;
    memcpy(out,id,n);out[n]=0;
}
static void ids_read(const aw_bound_host_t *h){
    int i;char text[64];
    if(bound.ids_read)return;
    for(i=0;i<AW_BOUND_ITEMS;i++){
        const char *id=kinds[i].id;
        text[0]=0;
        if(h && h->text && h->text(kinds[i].setting,text,(int)sizeof(text)) && text[0])id=text;
        copy_id(bound.id[i],id);
    }
    bound.ids_read=1;
}
const char *AW_BoundId(const aw_bound_host_t *h,int i){
    if(i<0 || i>=AW_BOUND_ITEMS)return NULL;
    ids_read(h);
    return bound.id[i];
}
int AW_BoundItem(const aw_bound_host_t *h,const char *id){
    int i;
    if(!id || !id[0])return 0;
    ids_read(h);
    for(i=0;i<AW_BOUND_ITEMS;i++)if(!AW_InventoryCompare(bound.id[i],id))return 1;
    return 0;
}
void AW_BoundCounts(unsigned long out[4]){memcpy(out,bound.counts,sizeof(bound.counts));}
void AW_BoundReset(void){memset(&bound,0,sizeof(bound));}
int AW_BoundActorWant(int entries,int alive,int holds){return alive && holds && entries>0?(entries>255?255:entries):0;}

/* the first slot of IT (OpenMW getBoundItemSlot: the first of its equipment slots), -1 none */
static int first_slot(const aw_inventory_item_t *it){
    int k;
    for(k=0;k<AW_INVENTORY_SLOTS;k++)if(it->slots&(1U<<k))return k;
    return -1;
}
/* ---- the remembered item in the saved game (aw_bound.h): the named fact "amiwind:bound:" + item I's setting ---- */
#define FACT_EMPTY 1   /* the slot held nothing (an item whose id hash is 0 or 1 is remembered as nothing) */
static void fact_id(char *out,int i){
    static const char head[]="amiwind:bound:";
    memcpy(out,head,sizeof(head)-1);copy_id(out+sizeof(head)-1,kinds[i].setting);
}
/* the fact written while item I is held: PREV's id hash (its row in the item table), FACT_EMPTY for none */
static void fact_keep(aw_state_t *s,const aw_bound_host_t *h,int i,const char *prev){
    char id[96];int32_t value=FACT_EMPTY;int k;
    if(!h->fact_set)return;
    if(prev[0] && (k=AW_ItemIndex(s,prev))>=0 && AW_ITEM_ROW(s,k)->hash>1)value=(int32_t)AW_ITEM_ROW(s,k)->hash;
    fact_id(id,i);h->fact_set(id,value);
}
static void fact_drop(const aw_bound_host_t *h,int i){
    char id[96];int32_t value;
    if(!h->fact_get || !h->fact_set)return;
    fact_id(id,i);
    if(h->fact_get(id,&value) && value)h->fact_set(id,0);
}
/* after a load: 1 when the saved game remembers an item for I (PREV: the carried item with that hash which fits I's
 * slot, "" when it was nothing or is no longer carried), 0 when it remembers nothing */
static int fact_read(aw_state_t *s,const aw_bound_host_t *h,int i,int slot,char *prev){
    char id[96];int32_t value=0;int k;aw_inventory_item_t it;
    prev[0]=0;
    if(!h->fact_get)return 0;
    fact_id(id,i);
    if(!h->fact_get(id,&value) || !value)return 0;
    if(value==FACT_EMPTY || slot<0)return 1;
    for(k=0;k<s->items.count;k++){
        const aw_item_row_t *r=AW_ITEM_ROW(s,k);
        if(r->value>0 && (int32_t)r->hash==value && h->read(AW_ITEM_ID(s,k),&it) && (it.slots&(1U<<slot))){
            copy_id(prev,it.id);return 1;
        }
    }
    return 1;
}
static int take(aw_state_t *s,const aw_bound_host_t *h,int i);
/* the start of one entry: one item added and worn in its slot; the slot's item remembered at the first of them, or
 * when another item was put on there since (OpenMW setPreviousItem at every start; a bound item of the same kind in the
 * slot is not remembered: OpenMW would remember the bound item itself and wear nothing at the end); 1 given, else
 * refused: how many items the refusal took back (Bound Gloves' other gauntlet) */
static int give(aw_state_t *s,const aw_bound_host_t *h,int i){
    aw_inventory_item_t it;char prev[64];int slot,ok,j,taken=0;
    /* DBG-GOLD-TRANSACTION-LOG-75: dbg transactionlog's words (OpenMW spelleffects.cpp addBoundItem / removeBoundItem) */
    AW_TX_CAUSE(("a bound item given by its spell (magic effect %d)",AW_BoundEffect(i)));
    if(!h->read(AW_BoundId(h,i),&it) || (slot=first_slot(&it))<0 || !AW_ItemAdd(s,it.id,1)){
        ok=0;prev[0]=0;
    }else{
        copy_id(prev,s->inventory.equipped[slot]);
        if(!strcmp(prev,it.id))prev[0]=0;
        if(h->changing)h->changing(0);
        /* OpenMW: ActionEquip, then the slot must hold the bound item (a beast race's helm or boots is refused) */
        ok=(!h->can_equip || h->can_equip(&it)) && AW_InventoryEquip(s,&it) && !strcmp(s->inventory.equipped[slot],it.id);
        if(!ok)AW_ItemAdd(s,it.id,-1);
        if(h->changing)h->changing(1);
    }
    AW_TX_CAUSE_END();
    if(!ok){
        bound.refused[i]=1;bound.counts[2]++;
        /* the effect ends at once; Bound Gloves' other gauntlet goes with it (taken when given already) */
        for(j=0;j<AW_BOUND_ITEMS;j++)if(j!=i && AW_BoundEffect(j)==AW_BoundEffect(i)){
            while(bound.held[j])taken+=take(s,h,j);
            bound.refused[j]=1;
        }
        if(h->refused)h->refused(AW_BoundEffect(i));
        return taken;
    }
    if(!bound.held[i] || prev[0]){copy_id(bound.prev[i],prev);fact_keep(s,h,i,prev);}
    if(bound.held[i]<255)bound.held[i]++;
    bound.counts[0]++;
    if(slot==AW_SLOT_RIGHT && h->drawn)h->drawn();   /* the original's player.setDrawState(Weapon) */
    return 1;
}
/* the end of one entry: one item goes (the worn one when worn; another of the kind still carried stays worn); at the
 * last of them, the remembered item worn again when the bound one was worn */
static int take(aw_state_t *s,const aw_bound_host_t *h,int i){
    aw_inventory_item_t it,back;char prev[64];int slot,worn,last;
    if(!bound.held[i])return 0;
    bound.held[i]--;last=!bound.held[i];prev[0]=0;
    if(last){copy_id(prev,bound.prev[i]);bound.prev[i][0]=0;fact_drop(h,i);}
    if(!h->read(AW_BoundId(h,i),&it) || AW_StateGet(s,AW_ITEM,it.id)<1)return 0;   /* gone already */
    slot=first_slot(&it);
    worn=slot>=0 && !strcmp(s->inventory.equipped[slot],it.id);
    if(h->changing)h->changing(0);
    if(worn && AW_StateGet(s,AW_ITEM,it.id)<2)AW_InventoryUnequip(s,it.id);
    AW_TX_CAUSE(("a bound item taken: its spell ended (magic effect %d)",AW_BoundEffect(i)));   /* dbg transactionlog */
    AW_ItemAdd(s,it.id,-1);
    AW_TX_CAUSE_END();
    if(worn && last && prev[0] && AW_StateGet(s,AW_ITEM,it.id)<1 && h->read(prev,&back) &&
       AW_StateGet(s,AW_ITEM,back.id)>0 && (!h->can_equip || h->can_equip(&back)) && AW_InventoryEquip(s,&back))
        bound.counts[3]++;
    if(h->changing)h->changing(1);
    bound.counts[1]++;
    return 1;
}
int AW_BoundStep(aw_state_t *s,const aw_bound_host_t *h,int fresh){
    int effect,i,k,on,n=0;aw_inventory_item_t it;
    if(!s || !h || !h->active || !h->read)return 0;
    for(effect=AW_EFFECT_BOUND_DAGGER;effect<=AW_EFFECT_BOUND_GLOVES;effect++){
        if(item_of(effect)<0)continue;
        /* one item for each active entry (OpenMW addBoundItem at each entry's start, removeBoundItem at its end) */
        on=h->active(effect);
        if(on<0)on=0;
        if(on>255)on=255;
        for(k=0;k<items_of(effect);k++){
            i=item_of(effect)+k;
            if(fresh){
                /* a New Game or a load: the items carried count as given while the effect lasts, or when the saved game
                 * says they were given (saved after the effect's end, before they went); the remembered item comes
                 * from the save; a fact with nothing held any more goes */
                long carried=h->read(AW_BoundId(h,i),&it)?(long)AW_StateGet(s,AW_ITEM,it.id):0;
                int known=fact_read(s,h,i,carried>0?first_slot(&it):-1,bound.prev[i]);
                if(carried<0)carried=0;
                if(carried>255)carried=255;
                bound.held[i]=(unsigned char)(on || known?carried:0);bound.refused[i]=0;
                if(known && !bound.held[i])fact_drop(h,i);
            }
            if(!on)bound.refused[i]=0;
            while(bound.held[i]<on && !bound.refused[i])n+=give(s,h,i);
            while(bound.held[i]>on)n+=take(s,h,i);
        }
    }
    return n;
}
