/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_spellmark_rules.c alone: the game's Mark kept in the saved game's named facts, and what Mark and Recall do as they
 * land (MARK-RECALL-73; OpenMW 0.53 spelleffects.cpp 503-536). A mark round-trips through the facts; a missing fact
 * reads 0, so no facts is no mark; damaged facts are no mark; the choice follows the original's order: another target
 * nothing, teleporting disabled refused, then Mark keeps and Recall goes, or does nothing without a mark. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_spellmark.h"

static int near(float a,float b){return fabsf(a-b)<.051f;}

static void facts(void) {
    aw_spellmark_t m,back;int32_t v[AW_SPELLMARK_FACTS],none[AW_SPELLMARK_FACTS];int i;volatile float zero=0.0f;
    assert(!strcmp(AW_SpellMarkFactName(0),"amiwind:mark") && !strcmp(AW_SpellMarkFactName(8),"amiwind:markview"));
    assert(!strcmp(AW_SpellMarkFactName(AW_SPELLMARK_FACTS),"") && !strcmp(AW_SpellMarkFactName(-1),""));
    for(i=0;i<AW_SPELLMARK_FACTS;i++)assert(strlen(AW_SpellMarkFactName(i))<64);   /* the ledger's fact id */
    /* outdoors: Seyda Neen's original coordinates of the feet */
    memset(&m,0,sizeof(m));m.kind=AW_SPELLMARK_OUTDOORS;strcpy(m.map,"seyda");
    m.point[0]=-11200.04f;m.point[1]=-71504.0f;m.point[2]=175.6f;m.yaw=90;m.pitch=9.8f;
    assert(AW_SpellMarkPack(&m,v)==1);
    assert(v[0]==AW_SPELLMARK_OUTDOORS && v[1]==(('s'<<24)|('e'<<16)|('y'<<8)|'d') && v[2]==('a'<<24) && !v[3] && !v[4]);
    assert(v[5]==-112000 && v[6]==-715040 && v[7]==1756 && v[8]==900*10000+98+1000);
    assert(AW_SpellMarkUnpack(v,&back)==1 && back.kind==AW_SPELLMARK_OUTDOORS && !strcmp(back.map,"seyda"));
    assert(near(back.point[0],-11200) && near(back.point[1],-71504) && near(back.point[2],175.6f));
    assert(near(back.yaw,90) && near(back.pitch,9.8f));
    /* a room: fifteen letters, the longest map name; a negative pitch; a facing just under a full turn is 0 */
    memset(&m,0,sizeof(m));m.kind=AW_SPELLMARK_ROOM;strcpy(m.map,"rid3587e40b7abc");
    m.point[0]=62.1f;m.point[1]=-0.2f;m.point[2]=112.9f;m.yaw=359.97f;m.pitch=-80;
    assert(AW_SpellMarkPack(&m,v)==1 && v[8]==0*10000-800+1000);
    assert(AW_SpellMarkUnpack(v,&back)==1 && back.kind==AW_SPELLMARK_ROOM && !strcmp(back.map,"rid3587e40b7abc"));
    assert(near(back.point[0],62.1f) && near(back.point[1],-0.2f) && near(back.yaw,0) && near(back.pitch,-80));
    /* never written: no mark, a bad name, a point out of a room's range, a bad facing */
    m.kind=AW_SPELLMARK_NONE;assert(AW_SpellMarkPack(&m,v)==0);
    m.kind=AW_SPELLMARK_ROOM;strcpy(m.map,"Seyda");assert(AW_SpellMarkPack(&m,v)==0);
    strcpy(m.map,"");assert(AW_SpellMarkPack(&m,v)==0);
    strcpy(m.map,"rid1");m.point[0]=40000;assert(AW_SpellMarkPack(&m,v)==0);
    m.point[0]=0;m.pitch=81;assert(AW_SpellMarkPack(&m,v)==0);
    m.pitch=0;m.yaw=-1;assert(AW_SpellMarkPack(&m,v)==0);
    m.yaw=0;m.point[2]=zero/zero;assert(AW_SpellMarkPack(&m,v)==0);   /* not a number */
    m.kind=AW_SPELLMARK_OUTDOORS;m.point[2]=40000;assert(AW_SpellMarkPack(&m,v)==1);   /* outdoors: the world's range */
    /* no facts (a new game, an older save): no mark */
    memset(none,0,sizeof(none));
    assert(AW_SpellMarkUnpack(none,&back)==0 && back.kind==AW_SPELLMARK_NONE);
    /* damaged: a kind of its own, a hole in the name, a letter past the name, no name, a facing out of range */
    memcpy(none,v,sizeof(none));none[0]=3;assert(AW_SpellMarkUnpack(none,&back)==-1 && back.kind==AW_SPELLMARK_NONE);
    memcpy(none,v,sizeof(none));none[1]=('r'<<24)|('i'<<8);assert(AW_SpellMarkUnpack(none,&back)==-1);
    memcpy(none,v,sizeof(none));none[4]|='x';assert(AW_SpellMarkUnpack(none,&back)==-1);
    memcpy(none,v,sizeof(none));none[1]=0;assert(AW_SpellMarkUnpack(none,&back)==-1);
    memcpy(none,v,sizeof(none));none[1]=('R'<<24);assert(AW_SpellMarkUnpack(none,&back)==-1);
    memcpy(none,v,sizeof(none));none[8]=0;assert(AW_SpellMarkUnpack(none,&back)==-1);
    memcpy(none,v,sizeof(none));none[8]=900*10000+1900;assert(AW_SpellMarkUnpack(none,&back)==-1);
    memcpy(none,v,sizeof(none));none[8]=3600*10000+1000;assert(AW_SpellMarkUnpack(none,&back)==-1);
    memcpy(none,v,sizeof(none));none[0]=AW_SPELLMARK_ROOM;assert(AW_SpellMarkUnpack(none,&back)==-1);   /* 4000 > a room */
}
static void action(void) {
    /* not a travel effect: nothing to do here */
    assert(AW_SpellMarkAction(57,1,1,1)==AW_SPELLMARK_NOTHING);
    assert(AW_SpellMarkAction(62,1,1,1)==AW_SPELLMARK_NOTHING);
    /* on anyone else: nothing, whatever the switch (OpenMW checks the target first) */
    assert(AW_SpellMarkAction(AW_EFFECT_MARK,0,1,1)==AW_SPELLMARK_INVALID);
    assert(AW_SpellMarkAction(AW_EFFECT_RECALL,0,0,1)==AW_SPELLMARK_INVALID);
    /* teleporting disabled: neither acts */
    assert(AW_SpellMarkAction(AW_EFFECT_MARK,1,0,0)==AW_SPELLMARK_REFUSED);
    assert(AW_SpellMarkAction(AW_EFFECT_RECALL,1,0,1)==AW_SPELLMARK_REFUSED);
    /* allowed */
    assert(AW_SpellMarkAction(AW_EFFECT_MARK,1,1,0)==AW_SPELLMARK_DO_MARK);
    assert(AW_SpellMarkAction(AW_EFFECT_MARK,1,1,1)==AW_SPELLMARK_DO_MARK);   /* the newest replaces the older */
    assert(AW_SpellMarkAction(AW_EFFECT_RECALL,1,1,1)==AW_SPELLMARK_DO_RECALL);
    assert(AW_SpellMarkAction(AW_EFFECT_RECALL,1,1,0)==AW_SPELLMARK_NO_MARK);
}
int main(void) {
    facts();
    action();
    puts("aga_spellmark_test: ok");
    return 0;
}
