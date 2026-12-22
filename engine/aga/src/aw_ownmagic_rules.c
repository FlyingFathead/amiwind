/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_ownmagic_rules.c: which of the player's own spells, items, scrolls and potions a debug run may use for him, and in
 * which order (aw_ownmagic.h, DBG-INTERACT-FIND-LADDER-75). No engine dependencies: tests/aga_ownmagic_test.c. */
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include "aw_format.h"
#include "aw_ownmagic.h"

static int low(int c){return c>='A' && c<='Z'?c+('a'-'A'):c;}
static int same(const char *a,const char *b){
    if(!a || !b)return 0;
    while(*a && low((unsigned char)*a)==low((unsigned char)*b)){a++;b++;}
    return !*a && !*b;
}
static void put(char *out,int size,const char *fmt,...){
    va_list ap;size_t at=strlen(out);
    if(size<=0 || at+1>=(size_t)size)return;
    va_start(ap,fmt);vsnprintf(out+at,(size_t)size-at,fmt,ap);va_end(ap);
}
static long whole(float v){return (long)(v<0?0:v+.5f);}
static int consumed(int kind){return kind==AW_OM_SCROLL || kind==AW_OM_POTION;}
/* a use is paid with the player's magicka (a power costs none; a scroll and a potion are used up; an item has its own
 * charge, which fills again by itself) */
static int from_magicka(int kind){return kind==AW_OM_SPELL || kind==AW_OM_MADE;}

int AW_OwnMagicVerdict(int policy,const aw_om_source_t *s,float need,float health,float health_full){
    if(!s || policy==AW_OM_ACTIVE)return AW_OM_UNNAMED;
    if(policy==AW_OM_NAMED && s->named<1)return AW_OM_UNNAMED;
    if(need>0 && s->high<need)return AW_OM_WEAK;
    if(s->cost>s->have || (consumed(s->kind) && s->count<1))return AW_OM_SHORT;
    /* a name in the script is its own yes: the reserve is for ANY, which chooses by itself */
    if(policy==AW_OM_NAMED)return AW_OM_OK;
    if(health_full>0 && health<health_full*AW_OM_RESERVE_SHARE)return AW_OM_HURT;
    if(from_magicka(s->kind) && s->have-s->cost<s->full*AW_OM_RESERVE_SHARE)return AW_OM_RESERVE;
    if(consumed(s->kind) && s->count<2)return AW_OM_LAST;
    return AW_OM_OK;
}
int AW_OwnMagicBefore(const aw_om_source_t *a,const aw_om_source_t *b,float need){
    int sa,sb;
    if(!b)return 1;
    if(!a)return 0;
    if(a->named!=b->named)return a->named>0 && (b->named<1 || a->named<b->named);
    sa=!(need>0) || a->low>=need;sb=!(need>0) || b->low>=need;
    if(sa!=sb)return sa;
    if(a->kind!=b->kind)return a->kind<b->kind;
    if(a->cost!=b->cost)return a->cost<b->cost;
    if(a->count!=b->count)return a->count>b->count;
    return a->low+a->high>b->low+b->high;
}
int AW_OwnMagicNamed(const aw_om_allow_t *allow,const char *id,const char *name){
    int i;const char *w;
    for(i=0;allow && i<allow->n && i<AW_OM_NAMES;i++){
        w=allow->name[i];
        if(w[0] && ((id && id[0] && same(w,id)) || (name && name[0] && same(w,name))))return i+1;
    }
    return 0;
}
int AW_OwnMagicSourceWords(const aw_om_source_t *s,char *out,int size){
    static const char *const kinds[AW_OM_KINDS]={"the spell","the made spell","the magic item","the power","the scroll",
                                                 "the potion"};
    if(!out || size<=0)return 0;
    out[0]=0;
    if(!s || s->kind<0 || s->kind>=AW_OM_KINDS)return 0;
    put(out,size,"%s %s",kinds[s->kind],s->name[0]?s->name:s->id);
    if(from_magicka(s->kind))put(out,size," (cost %ld of %ld magicka)",whole(s->cost),whole(s->have));
    else if(s->kind==AW_OM_ITEM)put(out,size," (%s, a use %ld of %ld charge)",s->id,whole(s->cost),whole(s->have));
    else if(consumed(s->kind))put(out,size," (%s, %d carried)",s->id,s->count);
    else put(out,size," (once a day)");
    return (int)strlen(out);
}
const char *AW_OwnMagicWhy(int verdict){
    switch(verdict){
    case AW_OM_UNNAMED:return "he has it, but the script does not name it";
    case AW_OM_WEAK:return "what he has of it is too weak for this";
    case AW_OM_SHORT:return "his magicka or its charge does not pay for one use";
    case AW_OM_HURT:return "his health is under a quarter: nothing is spent";
    case AW_OM_RESERVE:return "it would leave less than a quarter of his magicka";
    case AW_OM_LAST:return "only the last one of its kind is carried, which is kept";
    default:return "he has no spell, power, item, scroll or potion of it";
    }
}
const char *AW_OwnMagicPolicyWord(int policy){
    return policy==AW_OM_ANY?"any":policy==AW_OM_NAMED?"named":"active";
}
