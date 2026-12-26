/* SPDX-License-Identifier: GPL-2.0-or-later
 * The game's own Mark in the saved game's named facts, and what Mark and Recall do as they land (aw_spellmark.h,
 * MARK-RECALL-73). The facts, each a signed 32-bit value (a missing fact reads 0):
 *
 *   amiwind:mark        1 a room, 2 outdoors (0 or missing: no mark)
 *   amiwind:markmap0..3 the map name, four letters each, the first in the high byte (a-z 0-9 _, 1..15 letters)
 *   amiwind:markx y z   the point in tenths of a unit (a room: the origin in its own units; outdoors: the original
 *                       coordinates of the feet)
 *   amiwind:markview    the facing: yaw in tenths (0..3599) x 10000 + pitch in tenths (-890..890, the look range of aw_look.h; -800..800 until v0.0.76-dev4) + 1000, never 0
 *
 * No engine dependencies: host-tested (tests/aga_spellmark_test.c). */
#include <math.h>
#include <string.h>
#include "aw_spellmark.h"
#include "aw_look.h"   /* the facing's pitch: the player's look range (PLAYER-LOOK-RANGE-ORIGINAL-76) */

static const char *const fact_names[AW_SPELLMARK_FACTS]={
    "amiwind:mark","amiwind:markmap0","amiwind:markmap1","amiwind:markmap2","amiwind:markmap3",
    "amiwind:markx","amiwind:marky","amiwind:markz","amiwind:markview"};
const char *AW_SpellMarkFactName(int i){return i>=0 && i<AW_SPELLMARK_FACTS?fact_names[i]:"";}

static int map_letter(int c){return (c>='a' && c<='z') || (c>='0' && c<='9') || c=='_';}
static int tenths(float v,float bound,int32_t *out){
    double t;
    if(!(v>=-bound && v<=bound))return 0;   /* also refuses a NaN */
    t=floor((double)v*10.0+0.5);
    *out=(int32_t)t;return 1;
}
int AW_SpellMarkPack(const aw_spellmark_t *m,int32_t out[AW_SPELLMARK_FACTS]){
    int i,n;int32_t yaw,pitch;float bound;
    memset(out,0,sizeof(int32_t)*AW_SPELLMARK_FACTS);
    if(!m || (m->kind!=AW_SPELLMARK_ROOM && m->kind!=AW_SPELLMARK_OUTDOORS))return 0;
    for(n=0;n<AW_SPELLMARK_MAP && m->map[n];n++){}
    if(n<1 || n>=AW_SPELLMARK_MAP)return 0;
    for(i=0;i<n;i++)if(!map_letter((unsigned char)m->map[i]))return 0;
    bound=m->kind==AW_SPELLMARK_OUTDOORS?AW_SPELLMARK_GLOBAL_BOUND:AW_SPELLMARK_LOCAL_BOUND;
    for(i=0;i<3;i++)if(!tenths(m->point[i],bound,&out[5+i])){memset(out,0,sizeof(int32_t)*AW_SPELLMARK_FACTS);return 0;}
    /* the pitch within the player's look range (aw_look.h, PLAYER-LOOK-RANGE-ORIGINAL-76; 80 before, so a Mark cast
     * looking further up or down than that kept no mark) */
    if(!tenths(m->yaw,360.0f,&yaw) || !tenths(m->pitch,90.0f,&pitch) || pitch<-AW_LOOK_UP*10 ||
       pitch>AW_LOOK_DOWN*10 || yaw<0){
        memset(out,0,sizeof(int32_t)*AW_SPELLMARK_FACTS);return 0;}
    if(yaw==3600)yaw=0;   /* 359.95 and up: a full turn */
    out[0]=m->kind;
    for(i=0;i<n;i++)out[1+i/4]|=(int32_t)((uint32_t)(unsigned char)m->map[i]<<(24-8*(i%4)));
    out[8]=yaw*10000+pitch+1000;
    return 1;
}
int AW_SpellMarkUnpack(const int32_t in[AW_SPELLMARK_FACTS],aw_spellmark_t *m){
    int i,n=0,ended=0;int32_t yaw,pitch;float bound;
    memset(m,0,sizeof(*m));
    if(!in[0])return 0;
    if(in[0]!=AW_SPELLMARK_ROOM && in[0]!=AW_SPELLMARK_OUTDOORS)return -1;
    for(i=0;i<16;i++){
        int c=(int)(((uint32_t)in[1+i/4]>>(24-8*(i%4)))&0xFF);
        if(!c){ended=1;continue;}
        if(ended || i>=AW_SPELLMARK_MAP-1 || !map_letter(c)){memset(m,0,sizeof(*m));return -1;}
        m->map[n++]=(char)c;
    }
    m->map[n]=0;
    if(!n){memset(m,0,sizeof(*m));return -1;}
    bound=in[0]==AW_SPELLMARK_OUTDOORS?AW_SPELLMARK_GLOBAL_BOUND:AW_SPELLMARK_LOCAL_BOUND;
    for(i=0;i<3;i++){
        if(in[5+i]<-(int32_t)(bound*10.0f) || in[5+i]>(int32_t)(bound*10.0f)){memset(m,0,sizeof(*m));return -1;}
        m->point[i]=(float)in[5+i]/10.0f;
    }
    /* the look range's tenths (aw_look.h): a save of an earlier version (-80..80) reads the same */
    if(in[8]<1000-AW_LOOK_UP*10 || in[8]>3599*10000+1000+AW_LOOK_DOWN*10){memset(m,0,sizeof(*m));return -1;}
    yaw=in[8]/10000;pitch=in[8]%10000-1000;
    if(pitch<-AW_LOOK_UP*10 || pitch>AW_LOOK_DOWN*10){memset(m,0,sizeof(*m));return -1;}
    m->yaw=(float)yaw/10.0f;m->pitch=(float)pitch/10.0f;
    m->kind=in[0];
    return 1;
}
int AW_SpellMarkAction(int effect,int on_player,int allowed,int has_mark){
    if(effect!=AW_EFFECT_MARK && effect!=AW_EFFECT_RECALL)return AW_SPELLMARK_NOTHING;
    if(!on_player)return AW_SPELLMARK_INVALID;          /* OpenMW: on anyone else, Flag_Invalid */
    if(!allowed)return AW_SPELLMARK_REFUSED;            /* DisableTeleporting: neither Mark nor Recall acts */
    if(effect==AW_EFFECT_MARK)return AW_SPELLMARK_DO_MARK;
    return has_mark?AW_SPELLMARK_DO_RECALL:AW_SPELLMARK_NO_MARK;   /* no mark yet: nothing happens */
}

/* ---- the last travel spell's verdict (dbg mark spell) ---- */
int AW_SpellPlaceApart(const aw_spellmark_t *a,const aw_spellmark_t *b,float *across,float *up){
    double dx,dy;
    *across=*up=0;
    if(!a || !b || (a->kind!=AW_SPELLMARK_ROOM && a->kind!=AW_SPELLMARK_OUTDOORS) || a->kind!=b->kind)return 0;
    if(a->kind==AW_SPELLMARK_ROOM && strcmp(a->map,b->map))return 0;   /* outdoors: one land, whatever map holds it */
    dx=(double)b->point[0]-a->point[0];dy=(double)b->point[1]-a->point[1];
    *across=(float)sqrt(dx*dx+dy*dy);*up=b->point[2]-a->point[2];
    return 1;
}
int AW_SpellTripVerdict(const aw_spelltrip_t *t,const aw_spellmark_t *now,float *across,float *up){
    const aw_spellmark_t *goal;int same;float reach;
    *across=*up=0;
    if(!t || !t->effect || !t->result)return AW_SPELLTRIP_V_NONE;
    goal=t->result==AW_SPELLTRIP_SENT?&t->to:&t->from.at;
    if(!now || now->kind==AW_SPELLMARK_NONE || goal->kind==AW_SPELLMARK_NONE)return AW_SPELLTRIP_V_UNKNOWN;
    same=AW_SpellPlaceApart(goal,now,across,up);
    reach=goal->kind==AW_SPELLMARK_ROOM?AW_SPELLTRIP_REACH_ROOM:AW_SPELLTRIP_REACH_OUTDOORS;
    if(t->result==AW_SPELLTRIP_SENT)return same && *across<=reach?AW_SPELLTRIP_V_ARRIVED:AW_SPELLTRIP_V_NOT_ARRIVED;
    return same && *across<=reach?AW_SPELLTRIP_V_STAYED:AW_SPELLTRIP_V_MOVED;
}
const char *AW_SpellTripResultWords(int result){
    switch(result){
    case AW_SPELLTRIP_KEPT:return "kept as the mark";
    case AW_SPELLTRIP_NOT_KEPT:return "not kept (the place could not be written)";
    case AW_SPELLTRIP_SENT:return "sent";
    case AW_SPELLTRIP_REFUSED:return "refused: a script has disabled teleporting";
    case AW_SPELLTRIP_NO_MARK:return "no mark: nothing happened";
    case AW_SPELLTRIP_NO_MARKER:return "no marker reached: nothing happened";
    case AW_SPELLTRIP_NOT_HELD:return "to a place this image does not hold: nothing happened";
    case AW_SPELLTRIP_NOT_POSSIBLE:return "not possible then: nothing happened";
    default:return "";
    }
}
const char *AW_SpellTripVerdictWords(int verdict){
    switch(verdict){
    /* each a phrase no other one holds, so a script's line condition (a part of the line) tells them apart */
    case AW_SPELLTRIP_V_UNKNOWN:return "not judged, a place is not known";
    case AW_SPELLTRIP_V_ARRIVED:return "arrived, at the destination";
    case AW_SPELLTRIP_V_NOT_ARRIVED:return "did not arrive, away from the destination";
    case AW_SPELLTRIP_V_STAYED:return "stayed, where it was cast";
    case AW_SPELLTRIP_V_MOVED:return "moved away, from where it was cast";
    default:return "";
    }
}
