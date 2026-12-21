/* SPDX-License-Identifier: GPL-2.0-or-later
 * Persistent game facts: numeric globals/journal indices and inventory counts.
 * UI stage order is not a quest model. Conditions query these independent facts;
 * SetJournalIndex may move either way, while Journal only advances its index.
 *
 * INVENTORY-ORIGINAL-LIMITS-61: the item table has no fixed number of kinds (aw_state.h): 24-byte rows in blocks of
 * AW_ITEM_BLOCK from the game heap, the ids once each in a name pool, the carried weight as a running total. */
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_state.h"
#include "aw_tryalloc.h"
aw_state_t aw_state;
/* the worst case (resident registry): every kind of item in the game carried at once (the v0.0.61-dev1 catalogue has
 * 2,930 records, plus up to 64 items the player enchants; rounded up), a 24-byte row and an id of at most 31 letters */
#define AW_ITEM_KINDS_WORST 3000
#define AW_ITEM_KIND_BYTES 56
AW_RESIDENT_GROWS("the item table: kinds carried (INVENTORY-ORIGINAL-LIMITS-61)",AW_ITEM_KINDS_WORST,AW_ITEM_KIND_BYTES);
void (*aw_magic_frame)(float seconds);
void (*aw_light_frame)(float seconds);
int (*aw_item_weight)(const char *id,float *weight);
void (*aw_save_items_loaded)(void);
static int key(char out[64],const char *id)
{
    unsigned char c;int n=0;
    while((c=(unsigned char)*id++)!=0){
        if(n>=63 || c<32)return 0;
        out[n++]=c>='A' && c<='Z'?c+32:c;
    }
    out[n]=0;return n>0;
}
/* FNV-1a over the bytes of a folded id */
static uint32_t item_hash(const char *s)
{
    uint32_t h=2166136261U;
    while(*s){h^=(unsigned char)*s++;h*=16777619U;}
    return h;
}
int (*aw_state_fact_get)(const char *id,int32_t *out);
int (*aw_state_fact_set)(const char *id,int32_t value);
/* ---- the item table ---- */
static int item_find(const aw_state_t *s,const char *name,uint32_t hash)
{
    int i;const aw_items_t *t=&s->items;
    for(i=0;i<t->count;i++){
        const aw_item_row_t *r=&t->block[i/AW_ITEM_BLOCK][i%AW_ITEM_BLOCK];
        if(r->hash==hash && !strcmp(t->names+(r->name&0xffffffU),name))return i;
    }
    return -1;
}
int AW_ItemCount(const aw_state_t *s){return s?s->items.count:0;}
int AW_ItemIndex(const aw_state_t *s,const char *id)
{
    char name[64];
    if(!s || !id || !key(name,id))return -1;
    return item_find(s,name,item_hash(name));
}
/* the pool holds BYTES more: dead names (rows given a new kind) dropped first, then a larger pool */
static int names_room(aw_items_t *t,uint32_t bytes)
{
    uint32_t live=0,size,at=0;int i;char *pool;
    if(t->names_size-t->names_used>=bytes)return 1;
    for(i=0;i<t->count;i++)live+=(uint32_t)strlen(t->names+(t->block[i/AW_ITEM_BLOCK][i%AW_ITEM_BLOCK].name&0xffffffU))+1;
    size=t->names_size?t->names_size:512;
    while(size<live+bytes || size<(live+bytes)+(live+bytes)/2)size*=2;
    if(size>0xffffffU)return 0;
    if(!(pool=(char *)AW_TryMalloc(size)))return 0;
    for(i=0;i<t->count;i++){
        aw_item_row_t *r=&t->block[i/AW_ITEM_BLOCK][i%AW_ITEM_BLOCK];
        const char *name=t->names+(r->name&0xffffffU);uint32_t n=(uint32_t)strlen(name)+1;
        memcpy(pool+at,name,n);r->name=(r->name&0xff000000U)|at;at+=n;
    }
    free(t->names);t->names=pool;t->names_used=at;t->names_size=size;
    return 1;
}
static uint32_t names_add(aw_items_t *t,const char *name)
{
    uint32_t n=(uint32_t)strlen(name)+1,at=t->names_used;
    memcpy(t->names+at,name,n);t->names_used+=n;return at;
}
/* blocks for ROWS rows in all */
static int rows_room(aw_items_t *t,int rows)
{
    int need=(rows+AW_ITEM_BLOCK-1)/AW_ITEM_BLOCK,i;aw_item_row_t **dir;
    if(rows>AW_ITEM_KINDS_MAX)return 0;
    if(need<=t->blocks)return 1;
    if(!(dir=(aw_item_row_t **)AW_TryMalloc(sizeof(*dir)*need)))return 0;
    for(i=0;i<t->blocks;i++)dir[i]=t->block[i];
    for(;i<need;i++)if(!(dir[i]=(aw_item_row_t *)AW_TryMalloc(sizeof(aw_item_row_t)*AW_ITEM_BLOCK))){
        while(--i>=t->blocks)free(dir[i]);
        free(dir);return 0;
    }
    free(t->block);t->block=dir;t->blocks=need;
    return 1;
}
static int zero_rows(const aw_items_t *t)
{
    int i,n=0;
    for(i=0;i<t->count;i++)if(!t->block[i/AW_ITEM_BLOCK][i%AW_ITEM_BLOCK].value)n++;
    return n;
}
int AW_ItemReserve(aw_state_t *s,int kinds)
{
    aw_items_t *t=&s->items;int fresh;
    if(kinds<=0)return 1;
    fresh=kinds-zero_rows(t);
    if(fresh>0 && !rows_room(t,t->count+fresh))return 0;
    return names_room(t,(uint32_t)kinds*64U);
}
/* DBG-GIVE-MONEY-62 (aw_state.h): VALUE for the folded id, gold held at AW_GOLD_MAX */
int32_t AW_GoldCap(const char *folded_id,int32_t value)
{
    return folded_id && value>(int32_t)AW_GOLD_MAX && !strcmp(folded_id,AW_GOLD_ID)?(int32_t)AW_GOLD_MAX:value;
}
int AW_ItemAppend(aw_state_t *s,const char *id,int32_t value)
{
    aw_items_t *t=&s->items;aw_item_row_t *r;uint32_t n;
    if(!id || !id[0] || (n=(uint32_t)strlen(id))>63 || !rows_room(t,t->count+1) || !names_room(t,n+1))return 0;
    value=AW_GoldCap(id,value);
    r=&t->block[t->count/AW_ITEM_BLOCK][t->count%AW_ITEM_BLOCK];t->count++;
    memset(r,0,sizeof(*r));r->hash=item_hash(id);r->value=value;r->name=names_add(t,id);
    return 1;
}
void AW_ItemsFree(aw_state_t *s)
{
    int i;aw_items_t *t=&s->items;
    for(i=0;i<t->blocks;i++)free(t->block[i]);
    free(t->block);free(t->names);free(t->inst);memset(t,0,sizeof(*t));
}
int AW_ItemsClone(aw_items_t *out,const aw_items_t *in)
{
    aw_state_t copy;int i;
    memset(&copy,0,sizeof(copy));memset(out,0,sizeof(*out));
    if(in->count && (!rows_room(&copy.items,in->count) ||
       !(copy.items.names=(char *)AW_TryMalloc(in->names_size)))){AW_ItemsFree(&copy);return 0;}
    for(i=0;i<in->count;i++)copy.items.block[i/AW_ITEM_BLOCK][i%AW_ITEM_BLOCK]=in->block[i/AW_ITEM_BLOCK][i%AW_ITEM_BLOCK];
    if(in->count){memcpy(copy.items.names,in->names,in->names_used);copy.items.names_size=in->names_size;}
    copy.items.names_used=in->count?in->names_used:0;copy.items.count=in->count;copy.items.burden=in->burden;
    /* the instances too (SAVE-ITEM-INSTANCES-ONE-PER-KIND-66) */
    if(in->inst_count){
        if(!(copy.items.inst=(aw_item_inst_t *)AW_TryMalloc(sizeof(aw_item_inst_t)*(unsigned long)in->inst_count))){
            AW_ItemsFree(&copy);return 0;}
        memcpy(copy.items.inst,in->inst,sizeof(aw_item_inst_t)*(size_t)in->inst_count);
        copy.items.inst_count=copy.items.inst_capacity=in->inst_count;
    }
    *out=copy.items;return 1;
}
/* ---- the item instances (SAVE-ITEM-INSTANCES-ONE-PER-KIND-66, aw_state.h) ---- */
int AW_ItemInstCount(const aw_state_t *s){return s?s->items.inst_count:0;}
const aw_item_inst_t *AW_ItemInst(const aw_state_t *s,int i){return s && i>=0 && i<s->items.inst_count?&s->items.inst[i]:NULL;}
int AW_ItemInstFind(const aw_state_t *s,uint32_t serial)
{
    int i;
    if(!s || !serial)return -1;
    for(i=0;i<s->items.inst_count;i++)if(s->items.inst[i].serial==serial)return i;
    return -1;
}
int32_t AW_ItemInstCopies(const aw_state_t *s,int row)
{
    int i;int32_t n=0;
    if(!s)return 0;
    for(i=0;i<s->items.inst_count;i++)if(s->items.inst[i].row==row)n+=s->items.inst[i].count;
    return n;
}
int32_t AW_ItemPlain(const aw_state_t *s,int row)
{
    if(!s || row<0 || row>=s->items.count)return 0;
    return AW_ITEM_ROW(s,row)->value-AW_ItemInstCopies(s,row);
}
int AW_ItemInstNamed(const aw_state_t *s,uint32_t serial)
{
    int i;
    if(!s || !serial)return 0;
    if(s->magic.selected_serial==serial)return 1;
    for(i=0;i<AW_INVENTORY_SLOTS;i++)if(s->inventory.equipped_serial[i]==serial)return 1;
    return 0;
}
static int inst_room(aw_items_t *t)
{
    int want;aw_item_inst_t *grown;
    if(t->inst_count<t->inst_capacity)return 1;
    if(t->inst_count>=AW_ITEM_INSTANCES_MAX)return 0;
    want=t->inst_capacity?t->inst_capacity*2:8;
    if(want>AW_ITEM_INSTANCES_MAX)want=AW_ITEM_INSTANCES_MAX;
    if(!(grown=(aw_item_inst_t *)AW_TryRealloc(t->inst,sizeof(aw_item_inst_t)*(unsigned long)want)))return 0;
    t->inst=grown;t->inst_capacity=want;return 1;
}
int AW_ItemInstAppend(aw_state_t *s,const aw_item_inst_t *x)
{
    if(!s || !x || !inst_room(&s->items))return 0;
    s->items.inst[s->items.inst_count++]=*x;return 1;
}
int AW_ItemInstMake(aw_state_t *s,int row,int32_t count,unsigned flags,float condition,float charge,uint32_t serial)
{
    aw_item_inst_t x;int fresh=!serial;
    if(!s || row<0 || row>=s->items.count || count<1 || count>AW_ItemPlain(s,row) || (flags&~(AW_ITEM_CONDITION|AW_ITEM_CHARGE)))return -1;
    if((flags&AW_ITEM_CONDITION) && !(condition>=0 && condition<=1))return -1;
    if((flags&AW_ITEM_CHARGE) && !(charge>=0 && charge<=1000000))return -1;
    if(fresh){if(s->inventory.next_serial>=0xFFFFFFU)return -1;serial=s->inventory.next_serial+1;}
    else if(AW_ItemInstFind(s,serial)>=0)return -1;
    memset(&x,0,sizeof(x));x.serial=serial;x.row=row;x.count=count;x.flags=flags;
    x.condition=(flags&AW_ITEM_CONDITION)?condition:0;x.charge=(flags&AW_ITEM_CHARGE)?charge:0;
    if(!AW_ItemInstAppend(s,&x))return -1;
    if(fresh)s->inventory.next_serial=serial;
    return s->items.inst_count-1;
}
void AW_ItemInstRemove(aw_state_t *s,int i)
{
    aw_items_t *t;uint32_t serial;int k;
    if(!s || i<0 || i>=s->items.inst_count)return;
    t=&s->items;serial=t->inst[i].serial;
    memmove(&t->inst[i],&t->inst[i+1],sizeof(aw_item_inst_t)*(size_t)(t->inst_count-i-1));
    if(!--t->inst_count){free(t->inst);t->inst=NULL;t->inst_capacity=0;}
    for(k=0;k<AW_INVENTORY_SLOTS;k++)if(s->inventory.equipped_serial[k]==serial)s->inventory.equipped_serial[k]=0;
    if(s->magic.selected_serial==serial)s->magic.selected_serial=0;
}
/* an instance whose condition and charge are the plain copies' (its row's marks: none = full), and that nothing names,
 * is a plain copy again */
static int inst_merge(aw_state_t *s,int i)
{
    const aw_item_inst_t *x=&s->items.inst[i];const aw_item_row_t *r=AW_ITEM_ROW(s,x->row);
    float xc=(x->flags&AW_ITEM_CONDITION)?x->condition:1,rc=(AW_ITEM_FLAGS(r)&AW_ITEM_CONDITION)?r->condition:1;
    float xq=(x->flags&AW_ITEM_CHARGE)?x->charge:-1,rq=(AW_ITEM_FLAGS(r)&AW_ITEM_CHARGE)?r->charge:-1;
    if(xc!=rc || xq!=rq || AW_ItemInstNamed(s,x->serial))return 1;
    AW_ItemInstRemove(s,i);return 2;
}
int AW_ItemInstSet(aw_state_t *s,int i,unsigned flag,float value)
{
    aw_item_inst_t *x;
    if(!s || i<0 || i>=s->items.inst_count || (flag!=AW_ITEM_CONDITION && flag!=AW_ITEM_CHARGE))return 0;
    if(flag==AW_ITEM_CONDITION && !(value>=0 && value<=1))return 0;
    if(flag==AW_ITEM_CHARGE && !(value>=0 && value<=1000000))return 0;
    x=&s->items.inst[i];x->flags|=flag;
    if(flag==AW_ITEM_CONDITION)x->condition=value;else x->charge=value;
    return inst_merge(s,i);
}
/* every instance that is a plain copy again goes (after a slot or the selection let one go) */
static void inst_sweep(aw_state_t *s)
{
    int i;
    for(i=s->items.inst_count-1;i>=0;i--)inst_merge(s,i);
}
void AW_ItemInstSweep(aw_state_t *s){if(s)inst_sweep(s);}
int AW_ItemInstUnmark(aw_state_t *s,int i,unsigned flag)
{
    aw_item_inst_t *x;
    if(!s || i<0 || i>=s->items.inst_count)return 0;
    x=&s->items.inst[i];x->flags&=~flag;
    if(flag&AW_ITEM_CONDITION)x->condition=0;
    if(flag&AW_ITEM_CHARGE)x->charge=0;
    return inst_merge(s,i);
}
/* ROW has NOW copies: the instances past that go, the last first (the plain copies went first) */
static void inst_trim(aw_state_t *s,int row,int32_t now)
{
    int i;
    for(i=s->items.inst_count-1;i>=0 && AW_ItemInstCopies(s,row)>now;i--){
        aw_item_inst_t *x=&s->items.inst[i];int32_t over;
        if(x->row!=row)continue;
        over=AW_ItemInstCopies(s,row)-now;
        if(x->count>over)x->count-=over;else AW_ItemInstRemove(s,i);
    }
}
void AW_ItemMark(aw_state_t *s,int i,unsigned flag,float value)
{
    aw_item_row_t *r;
    if(!s || i<0 || i>=s->items.count)return;
    r=AW_ITEM_ROW(s,i);AW_ITEM_SET_FLAG(r,flag);
    if(flag&AW_ITEM_CONDITION)r->condition=value;
    if(flag&AW_ITEM_CHARGE)r->charge=value;
}
void AW_ItemUnmark(aw_state_t *s,int i,unsigned flag)
{
    aw_item_row_t *r;
    if(!s || i<0 || i>=s->items.count)return;
    r=AW_ITEM_ROW(s,i);AW_ITEM_CLEAR_FLAG(r,flag);
    if(flag&AW_ITEM_CONDITION)r->condition=0;
    if(flag&AW_ITEM_CHARGE)r->charge=0;
}
float AW_ItemsBurden(const aw_state_t *s)
{
    return s && s->items.burden>0?s->items.burden:0;
}
void AW_ItemsWeigh(aw_state_t *s)
{
    aw_items_t *t=&s->items;int i;float total=0,w;
    for(i=0;i<t->count;i++){
        aw_item_row_t *r=&t->block[i/AW_ITEM_BLOCK][i%AW_ITEM_BLOCK];
        if(!(AW_ITEM_FLAGS(r)&AW_ITEM_WEIGHED) && r->value>0 && aw_item_weight &&
           aw_item_weight(t->names+(r->name&0xffffffU),&w) && w>=0){r->weight=w;AW_ITEM_SET_FLAG(r,AW_ITEM_WEIGHED);}
        if(AW_ITEM_FLAGS(r)&AW_ITEM_WEIGHED)total+=r->weight*(float)r->value;
    }
    t->burden=total;
}
/* a count change of row R: the running total follows (a new or reused row is weighed by its record when it can be) */
static void row_value(aw_items_t *t,aw_item_row_t *r,int32_t value)
{
    float w;
    if(!(AW_ITEM_FLAGS(r)&AW_ITEM_WEIGHED) && value>0 && aw_item_weight &&
       aw_item_weight(t->names+(r->name&0xffffffU),&w) && w>=0){r->weight=w;AW_ITEM_SET_FLAG(r,AW_ITEM_WEIGHED);
        t->burden+=w*(float)r->value;}
    if(AW_ITEM_FLAGS(r)&AW_ITEM_WEIGHED)t->burden+=r->weight*((float)value-(float)r->value);
    r->value=value;
    if(t->burden<0)t->burden=0;
}
void (*aw_item_count_changed)(const char *id,int32_t before,int32_t after);   /* aw_state.h, DBG-GAME-EVENT-LINES-73 */
/* DBG-GOLD-TRANSACTION-LOG-75 (aw_state.h): the hooks, the path's words for the changes it makes, the address that
 * asked for the change and how deep the open deals are; all kept only while the hook is bound */
void (*aw_tx_item)(const char *id,int32_t before,int32_t after,const char *cause,unsigned long caller);
void (*aw_tx_deal)(int open,const char *words);
#define TX_DEPTH 4
static char tx_cause[AW_TX_CAUSE_TEXT];
static unsigned short tx_mark[TX_DEPTH];   /* where each open cause's words start (an inner one after "; ") */
static int tx_depth;
static unsigned long tx_from;
static int tx_deals;
void AW_TxCause(const char *fmt,...)
{
    va_list ap;size_t at=strlen(tx_cause);
    if(tx_depth<TX_DEPTH)tx_mark[tx_depth]=(unsigned short)at;
    tx_depth++;
    if(at && at+2<sizeof(tx_cause)){tx_cause[at++]=';';tx_cause[at++]=' ';tx_cause[at]=0;}
    va_start(ap,fmt);vsnprintf(tx_cause+at,sizeof(tx_cause)-at,fmt,ap);va_end(ap);
}
void AW_TxCauseEnd(void)
{
    if(tx_depth<1){tx_cause[0]=0;return;}
    tx_depth--;
    if(tx_depth<TX_DEPTH)tx_cause[tx_mark[tx_depth]]=0;   /* the outer path's words again, or none */
}
void AW_TxReset(void){tx_cause[0]=0;tx_depth=0;tx_deals=0;tx_from=0;}
void AW_TxFrom(unsigned long caller){if(!tx_from)tx_from=caller;}
void AW_TxDealOpen(void){if(!tx_deals++ && aw_tx_deal)aw_tx_deal(1,NULL);}
void AW_TxDealClose(const char *fmt,...)
{
    static char words[AW_TX_CAUSE_TEXT];va_list ap;   /* static: the 68k stack is small */
    if(tx_deals<1)return;          /* the log was switched on inside the deal: nothing to close */
    if(--tx_deals)return;          /* an inner deal: part of the outer one */
    if(!aw_tx_deal)return;
    va_start(ap,fmt);vsnprintf(words,sizeof(words),fmt,ap);va_end(ap);
    aw_tx_deal(0,words);
}
void AW_TxDealCloseAsCause(void)
{
    if(tx_deals<1 || --tx_deals)return;
    if(aw_tx_deal)aw_tx_deal(0,tx_cause);
}
static int item_set(aw_state_t *s,const char *name,int32_t value)
{
    aw_items_t *t=&s->items;uint32_t hash=item_hash(name);int i=item_find(s,name,hash);aw_item_row_t *r;int32_t before;
    if(value<0)return 0;
    value=AW_GoldCap(name,value);   /* DBG-GIVE-MONEY-62 */
    if(i<0){
        if(!value)return 1;                  /* none of an item not carried: nothing to keep */
        /* a row whose count fell to 0 first (its condition and charge went with the last one), then a new row */
        for(i=0;i<t->count && t->block[i/AW_ITEM_BLOCK][i%AW_ITEM_BLOCK].value;i++);
        if(!names_room(t,(uint32_t)strlen(name)+1))return 0;
        if(i==t->count && !rows_room(t,t->count+1))return 0;
        r=&t->block[i/AW_ITEM_BLOCK][i%AW_ITEM_BLOCK];
        memset(r,0,sizeof(*r));r->hash=hash;r->name=names_add(t,name);
        if(i==t->count)t->count++;
    }else r=&t->block[i/AW_ITEM_BLOCK][i%AW_ITEM_BLOCK];
    before=r->value;
    row_value(t,r,value);
    if(before!=value && s==&aw_state && aw_item_count_changed)aw_item_count_changed(name,before,value);   /* dbg events */
    /* DBG-GOLD-TRANSACTION-LOG-75: dbg transactionlog's one hook, for every thing the player carries. Why here: the
     * first form (v0.0.75-dev12, 5b550223b) logged gold_001 only, so a barter showed the coins but not the dagger sold
     * or the potion bought, and a gift or a quest hand-over showed nothing; every count change passes this set, so no
     * path is left out by a copy of the rule (tests/test_goldlog.py walks the callers for their causes) */
    if(before!=value && s==&aw_state && aw_tx_item)
        aw_tx_item(name,before,value,tx_cause[0]?tx_cause:NULL,tx_from);
    return 1;
}
void AW_StateReset(void){AW_ItemsFree(&aw_state);memset(&aw_state,0,sizeof(aw_state));}
int32_t AW_StateGet(const aw_state_t *state,int kind,const char *id)
{
    char name[64];int i;int32_t fact=0;
    if(kind<0 || kind>2 || !key(name,id))return 0;
    if(kind==AW_ITEM){i=item_find(state,name,item_hash(name));return i<0?0:AW_ITEM_ROW(state,i)->value;}
    for(i=0;i<state->count[kind];i++)if(!strcmp(state->values[kind][i].id,name))return state->values[kind][i].value;
    if(kind==AW_GLOBAL && aw_state_fact_get && aw_state_fact_get(name,&fact))return fact;
    return 0;
}
int AW_StateSet(aw_state_t *state,int kind,const char *id,int32_t value)
{
    char name[64];int i;
    if(kind<0 || kind>2 || !key(name,id))return 0;
    if(kind==AW_ITEM){   /* DBG-GOLD-TRANSACTION-LOG-75: who asked, for the change's line; dropped after the set */
        int done;
        if(aw_tx_item)AW_TxFrom((unsigned long)__builtin_return_address(0));
        done=item_set(state,name,value);tx_from=0;
        return done;
    }
    for(i=0;i<state->count[kind];i++)if(!strcmp(state->values[kind][i].id,name))break;
    if(i==state->count[kind]){
        /* a named global past the 32 slots: the world change list's named facts (slice 4) */
        if(kind==AW_GLOBAL && aw_state_fact_set && aw_state_fact_get &&
           (i==AW_STATE_VALUES || aw_state_fact_get(name,NULL)))return aw_state_fact_set(name,value);
        if(i>=AW_STATE_VALUES)return 0;
        memset(&state->values[kind][i],0,sizeof(aw_value_t));strcpy(state->values[kind][i].id,name);state->count[kind]++;
    }
    state->values[kind][i].value=value;return 1;
}
int AW_ItemRoom(const aw_state_t *state)
{
    const aw_items_t *t=&state->items;int room=t->blocks*AW_ITEM_BLOCK-t->count+zero_rows(t);
    if(room>0)return room;
    /* a full block: room as soon as one more block can be had (taken now; nothing else changes) */
    return AW_ItemReserve((aw_state_t *)state,1)?t->blocks*AW_ITEM_BLOCK-t->count:0;
}
int AW_ItemRefusal(const aw_state_t *state,const char *id,int32_t count)
{
    char name[64];int i;int32_t old;
    if(!key(name,id))return AW_ITEM_BAD_ID;
    i=item_find(state,name,item_hash(name));
    old=i>=0?AW_ITEM_ROW(state,i)->value:0;
    if((count>0 && old>INT32_MAX-count) || (count<0 && count< -old))return AW_ITEM_TOO_MANY;
    if(count>0 && i<0 && !AW_ItemReserve((aw_state_t *)state,1))return AW_ITEM_FULL;
    return AW_ITEM_OK;
}
const char *AW_ItemRefusalText(const aw_state_t *state,int reason)
{
    static char text[96];int i,used=0;
    for(i=0;i<state->items.count;i++)if(AW_ITEM_ROW(state,i)->value>0)used++;
    switch(reason){
    case AW_ITEM_FULL:
        snprintf(text,sizeof(text),"not enough memory for another kind of item (%d kinds carried)",used);return text;
    case AW_ITEM_TOO_MANY:return "too many of this item";
    case AW_ITEM_BAD_ID:return "the item's name was refused";
    }
    return "refused";
}
int AW_StateTest(const aw_state_t *state,int kind,const char *id,int comparison,int32_t value)
{
    int32_t actual=AW_StateGet(state,kind,id);
    switch(comparison){
        case AW_EQ:return actual==value;case AW_NE:return actual!=value;
        case AW_GT:return actual>value;case AW_GE:return actual>=value;
        case AW_LT:return actual<value;case AW_LE:return actual<=value;
    }
    return 0;
}
/* The journal-updated notices owed (OpenMW Journal::addEntry: sJournalEntry whenever a quest's index rises, a new
 * entry or one heard before; nothing for a repeat or a lower index). The caller compares the count around a call. */
static unsigned journal_notices;
unsigned AW_JournalNotices(void){return journal_notices;}
int AW_JournalAdd(aw_state_t *state,const char *id,int32_t index)
{
    char name[64];int i,quest,known=0;int32_t days,ms;aw_journal_entry_t *entry;
    if(!key(name,id))return 0;
    if(index<=AW_StateGet(state,AW_JOURNAL,id))return 1;
    for(quest=0;quest<state->count[AW_JOURNAL];quest++)
        if(!strcmp(state->values[AW_JOURNAL][quest].id,name))break;
    for(i=0;i<state->journal_count;i++)
        if(state->journal[i].quest==quest && state->journal[i].stage==index)known=1;
    /* Never advance a quest while silently dropping its new history entry. */
    if(!known && state->journal_count>=AW_JOURNAL_ENTRIES)return 0;
    days=AW_StateGet(state,AW_GLOBAL,"amiwind:clock:days");
    ms=AW_StateGet(state,AW_GLOBAL,"amiwind:clock:ms");
    if(!AW_StateGet(state,AW_GLOBAL,"amiwind:clock:ready"))ms=32400000;
    if(days<0 || days>365000 || ms<0 || ms>=86400000)return 0;
    if(!AW_StateSet(state,AW_JOURNAL,id,index))return 0;
    journal_notices++;
    if(!known){
        entry=&state->journal[state->journal_count++];
        entry->quest=quest;entry->stage=index;entry->days=days;entry->milliseconds=ms;
    }
    return 1;
}
/* an item entered the player's inventory (aw_mwhost.c: its script's OnPCAdd, CENSUS-INTRO-SCRIPTS-62); NULL: none */
void (*aw_item_added)(const char *id,int32_t count);
/* the last of an item left the player's inventory (aw_mwhost.c: its carried script stops, MWSCRIPT-UNPLACED-ATTACH-62) */
void (*aw_item_removed)(const char *id);
int AW_ItemAdd(aw_state_t *state,const char *id,int32_t count)
{
    char normalized[64];int32_t old;
    if(!key(normalized,id))return 0;
    id=normalized;
    old=AW_StateGet(state,AW_ITEM,id);
    if(count>0 && old>INT32_MAX-count)return 0;
    if(count<0 && count < -old)return 0;
    if(aw_tx_item)AW_TxFrom((unsigned long)__builtin_return_address(0));   /* dbg transactionlog: who asked */
    if(!AW_StateSet(state,AW_ITEM,id,old+count))return 0;
    if(count>0 && state==&aw_state && aw_item_added)aw_item_added(id,count);
    if(count<0){
        int i,index=AW_ItemIndex(state,id),used=0;
        for(i=0;i<AW_INVENTORY_SLOTS;i++)if(!strcmp(state->inventory.equipped[i],id)){
            if(++used>old+count){memset(state->inventory.equipped[i],0,64);state->inventory.equipped_serial[i]=0;}
        }
        if(index>=0){inst_trim(state,index,old+count);inst_sweep(state);}   /* the instances never outnumber the copies */
        if(old+count==0 && index>=0){
            aw_item_row_t *r=AW_ITEM_ROW(state,index);
            AW_ITEM_CLEAR_FLAG(r,AW_ITEM_CONDITION|AW_ITEM_CHARGE);r->condition=r->charge=0;
            /* A selected item that leaves the inventory is no longer selected. */
            if(!strcmp(state->magic.selected,id))memset(state->magic.selected,0,64);
        }
        if(old+count==0 && state==&aw_state && aw_item_removed)aw_item_removed(id);
    }
    return 1;
}
/* The transactions below change items only after everything that can refuse has been checked: the item table is
 * shared by a copy of the state (aw_state.h OWNERSHIP), so the copy carries only the globals and quest stages. */
static int items_fit(const char *const *ids,const int32_t *counts,int n)
{
    int i;
    for(i=0;i<n;i++)if(AW_ItemRefusal(&aw_state,ids[i],counts[i])!=AW_ITEM_OK)return 0;
    return AW_ItemReserve(&aw_state,n);
}
int AW_CaptainDuties(void)
{
    static const char *const ids[]={"bk_a1_1_directionscaiuscosades","bk_a1_1_caiuspackage","gold_001"};
    static const int32_t counts[]={1,1,87};
    aw_state_t next;int i;
    /* The original INFO branch tests journal == 0. Possessing/losing a package
     * is a different condition and must never reset reward eligibility. */
    if(!AW_StateTest(&aw_state,AW_JOURNAL,"A1_1_FindSpymaster",AW_EQ,0) || !items_fit(ids,counts,3))return 0;
    next=aw_state;
    if(!AW_JournalAdd(&next,"A1_1_FindSpymaster",1))return 0;
    aw_state=next;
    AW_TX_DEAL_OPEN();
    AW_TX_CAUSE(("the census captain's duties (A1_1_FindSpymaster 1), %d gold",(int)counts[2]));
    for(i=0;i<3;i++)AW_ItemAdd(&aw_state,ids[i],counts[i]);   /* cannot refuse after items_fit */
    AW_TX_CAUSE_END();
    AW_TX_DEAL_CLOSE(("the census captain's duties (A1_1_FindSpymaster 1)"));
    return 1;
}

int AW_CourtyardRingAvailable(void)
{
    /* Runtime-owned placed-container fact, not a TES3 global or a quest stage.
     * Losing/returning the inventory item must not restock this container. */
    return !AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:ref:172851:ring_taken");
}
int AW_CourtyardTakeRing(void)
{
    static const char *const ids[]={"ring_keley"};static const int32_t counts[]={1};
    aw_state_t next;
    if(!AW_CourtyardRingAvailable() || !items_fit(ids,counts,1))return 0;
    next=aw_state;
    if(!AW_StateSet(&next,AW_GLOBAL,"amiwind:ref:172851:ring_taken",1))return 0;
    aw_state=next;
    AW_TX_CAUSE(("pick-up: %s from the census courtyard (reference 172851)",ids[0]));   /* dbg transactionlog */
    AW_ItemAdd(&aw_state,ids[0],1);
    AW_TX_CAUSE_END();
    return 1;
}
