/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_spellmark_rules.c alone: the game's Mark kept in the saved game's named facts, and what Mark and Recall do as they
 * land (MARK-RECALL-73; OpenMW 0.53 spelleffects.cpp 503-536). A mark round-trips through the facts; a missing fact
 * reads 0, so no facts is no mark; damaged facts are no mark; the choice follows the original's order: another target
 * nothing, teleporting disabled refused, then Mark keeps and Recall goes, or does nothing without a mark. The verdict
 * of dbg mark spell on the last travel spell: arrived, did not arrive, stayed or moved away, by the place it sent the
 * player to or the place it was cast, within the reach across, the boundary included. */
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
    m.point[0]=0;m.pitch=89.1f;assert(AW_SpellMarkPack(&m,v)==0);   /* past the look range (aw_look.h) */
    m.pitch=-89.1f;assert(AW_SpellMarkPack(&m,v)==0);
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
/* dbg mark spell's verdict on the last travel spell (MARK-RECALL-73): a Recall sent to a room arrives within the room
 * reach across (the height not judged); the same point in another room, or outdoors, is not there; outdoors the land
 * counts, not the map's name; a refused Recall is judged against where it was cast; no record, no place: no verdict */
static void room(aw_spellmark_t *m,const char *map,float x,float y,float z){
    memset(m,0,sizeof(*m));m->kind=AW_SPELLMARK_ROOM;strcpy(m->map,map);m->point[0]=x;m->point[1]=y;m->point[2]=z;
}
static void outdoors(aw_spellmark_t *m,const char *map,float x,float y,float z){
    room(m,map,x,y,z);m->kind=AW_SPELLMARK_OUTDOORS;
}
static void verdict(void) {
    aw_spelltrip_t t;aw_spellmark_t now,a,b;float across,up;
    /* apart: across in the plane, up from A to B; another room, another kind, no place: 0 */
    room(&a,"ri55e77c2e54",-68.1f,27.6f,60.0f);room(&b,"ri55e77c2e54",-65.1f,23.6f,36.0f);
    assert(AW_SpellPlaceApart(&a,&b,&across,&up)==1 && near(across,5.0f) && near(up,-24.0f));
    room(&b,"ri81a77a6289",-68.1f,27.6f,60.0f);
    assert(AW_SpellPlaceApart(&a,&b,&across,&up)==0 && across==0 && up==0);
    outdoors(&b,"ri55e77c2e54",-68.1f,27.6f,60.0f);assert(AW_SpellPlaceApart(&a,&b,&across,&up)==0);
    outdoors(&a,"seyda",-11264.0f,-71680.0f,228.0f);outdoors(&b,"vf1017",-11264.0f,-71616.0f,200.0f);
    assert(AW_SpellPlaceApart(&a,&b,&across,&up)==1 && near(across,64.0f) && near(up,-28.0f));   /* one land */
    memset(&b,0,sizeof(b));assert(AW_SpellPlaceApart(&a,&b,&across,&up)==0);
    assert(AW_SpellPlaceApart(&b,&b,&across,&up)==0);
    /* none since the start */
    memset(&t,0,sizeof(t));room(&now,"ri55e77c2e54",0,0,0);
    assert(AW_SpellTripVerdict(&t,&now,&across,&up)==AW_SPELLTRIP_V_NONE);
    assert(AW_SpellTripVerdict(NULL,&now,&across,&up)==AW_SPELLTRIP_V_NONE);
    /* a Recall from Seyda Neen sent to a mark in Arrille's Tradehouse */
    t.effect=AW_EFFECT_RECALL;t.result=AW_SPELLTRIP_SENT;
    outdoors(&t.from.at,"seyda",-11264.0f,-71680.0f,228.0f);room(&t.to,"ri55e77c2e54",-64.0f,28.0f,60.0f);
    room(&now,"ri55e77c2e54",-64.0f,28.0f,36.0f);   /* on the floor below the kept origin */
    assert(AW_SpellTripVerdict(&t,&now,&across,&up)==AW_SPELLTRIP_V_ARRIVED && near(across,0) && near(up,-24.0f));
    room(&now,"ri55e77c2e54",-64.0f+AW_SPELLTRIP_REACH_ROOM,28.0f,60.0f);   /* the reach itself counts */
    assert(AW_SpellTripVerdict(&t,&now,&across,&up)==AW_SPELLTRIP_V_ARRIVED && across==AW_SPELLTRIP_REACH_ROOM);
    room(&now,"ri55e77c2e54",-64.0f+AW_SPELLTRIP_REACH_ROOM+0.5f,28.0f,60.0f);   /* just past it */
    assert(AW_SpellTripVerdict(&t,&now,&across,&up)==AW_SPELLTRIP_V_NOT_ARRIVED);
    room(&now,"ri81a77a6289",-64.0f,28.0f,60.0f);   /* the same point in another room */
    assert(AW_SpellTripVerdict(&t,&now,&across,&up)==AW_SPELLTRIP_V_NOT_ARRIVED && across==0);
    outdoors(&now,"seyda",-11264.0f,-71680.0f,228.0f);   /* still where it was cast: not arrived */
    assert(AW_SpellTripVerdict(&t,&now,&across,&up)==AW_SPELLTRIP_V_NOT_ARRIVED);
    memset(&now,0,sizeof(now));   /* the place now not read */
    assert(AW_SpellTripVerdict(&t,&now,&across,&up)==AW_SPELLTRIP_V_UNKNOWN);
    assert(AW_SpellTripVerdict(&t,NULL,&across,&up)==AW_SPELLTRIP_V_UNKNOWN);
    /* an intervention sent outdoors (a marker of the map "global"): judged by the original coordinates on any map */
    t.effect=62;outdoors(&t.to,"global",5738.1f,-56058.8f,1826.7f);
    outdoors(&now,"vf1017",5738.1f+30.0f,-56058.8f-40.0f,1826.7f);
    assert(AW_SpellTripVerdict(&t,&now,&across,&up)==AW_SPELLTRIP_V_ARRIVED && near(across,50.0f));
    outdoors(&now,"vf1017",5738.1f+AW_SPELLTRIP_REACH_OUTDOORS+1.0f,-56058.8f,1826.7f);
    assert(AW_SpellTripVerdict(&t,&now,&across,&up)==AW_SPELLTRIP_V_NOT_ARRIVED);
    room(&now,"vf1017",5738.1f,-56058.8f,1826.7f);   /* a room's units are not the original coordinates */
    assert(AW_SpellTripVerdict(&t,&now,&across,&up)==AW_SPELLTRIP_V_NOT_ARRIVED);
    /* refused (teleporting disabled), no mark, no marker: judged against where it was cast */
    t.effect=AW_EFFECT_RECALL;t.result=AW_SPELLTRIP_REFUSED;room(&t.from.at,"ri60b45e81e3",10.0f,20.0f,30.0f);
    memset(&t.to,0,sizeof(t.to));
    room(&now,"ri60b45e81e3",12.0f,20.0f,6.0f);
    assert(AW_SpellTripVerdict(&t,&now,&across,&up)==AW_SPELLTRIP_V_STAYED && near(across,2.0f));
    room(&now,"ri60b45e81e3",10.0f,20.0f+AW_SPELLTRIP_REACH_ROOM+1.0f,30.0f);
    assert(AW_SpellTripVerdict(&t,&now,&across,&up)==AW_SPELLTRIP_V_MOVED);
    t.result=AW_SPELLTRIP_NO_MARK;outdoors(&now,"seyda",10.0f,20.0f,30.0f);
    assert(AW_SpellTripVerdict(&t,&now,&across,&up)==AW_SPELLTRIP_V_MOVED);
    t.result=AW_SPELLTRIP_NO_MARKER;room(&now,"ri60b45e81e3",10.0f,20.0f,30.0f);
    assert(AW_SpellTripVerdict(&t,&now,&across,&up)==AW_SPELLTRIP_V_STAYED);
    /* the Mark kept: where it was cast */
    t.effect=AW_EFFECT_MARK;t.result=AW_SPELLTRIP_KEPT;
    assert(AW_SpellTripVerdict(&t,&now,&across,&up)==AW_SPELLTRIP_V_STAYED);
    /* the words: each verdict's phrase in no other one, so a line condition tells them apart */
    {
        int v,w;
        for(v=AW_SPELLTRIP_V_UNKNOWN;v<=AW_SPELLTRIP_V_MOVED;v++){
            assert(AW_SpellTripVerdictWords(v)[0]);
            for(w=AW_SPELLTRIP_V_UNKNOWN;w<=AW_SPELLTRIP_V_MOVED;w++)
                if(v!=w)assert(!strstr(AW_SpellTripVerdictWords(w),AW_SpellTripVerdictWords(v)));
        }
        assert(!AW_SpellTripVerdictWords(AW_SPELLTRIP_V_NONE)[0] && !AW_SpellTripResultWords(0)[0]);
        for(v=AW_SPELLTRIP_KEPT;v<=AW_SPELLTRIP_NOT_POSSIBLE;v++)assert(AW_SpellTripResultWords(v)[0]);
        assert(!strcmp(AW_SpellTripVerdictWords(AW_SPELLTRIP_V_ARRIVED),"arrived, at the destination"));
        assert(!strcmp(AW_SpellTripVerdictWords(AW_SPELLTRIP_V_STAYED),"stayed, where it was cast"));
    }
}
int main(void) {
    facts();
    action();
    verdict();
    puts("aga_spellmark_test: ok");
    return 0;
}
