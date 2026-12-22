/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_landing_rules.c: dbg landing's pure rules (aw_landing.h, LANDING-SANITY-75): which change begins a check, when the
 * body has settled, the verdict and a load's missed arrival. No engine state: tests/aga_landing_test.c runs them. */
#include <math.h>
#include "aw_pathfind.h"
#include "aw_landing.h"

/* standing, on a slope, wading or on the water's surface: a body that leaves it into the air jumped or fell */
static int footed(int state){
    return state==AW_BODY_GROUND || state==AW_BODY_SLOPE || state==AW_BODY_WADING || state==AW_BODY_WATER_WALKING;
}
int AW_LandingEvent(const aw_land_seen_t *last,const aw_land_seen_t *now){
    if(!last || !now || !last->valid || !now->valid)return AW_LAND_NONE;
    if(now->arrivals!=last->arrivals)return AW_LAND_LOAD;
    if(last->levitating && !now->levitating)return AW_LAND_LEVITATE_END;
    if(last->water_walk && !now->water_walk)return AW_LAND_WATERWALK_END;
    if(!last->swim && now->swim)return AW_LAND_SWIM_IN;
    if(last->swim && !now->swim)return AW_LAND_SWIM_OUT;
    if(now->state==AW_BODY_AIRBORNE && footed(last->state))return AW_LAND_AIR;
    return AW_LAND_NONE;
}
int AW_LandingReplaces(int pending,int incoming){
    if(incoming<=AW_LAND_NONE || incoming>=AW_LAND_EVENTS)return 0;
    if(pending==AW_LAND_LOAD)return incoming==AW_LAND_LOAD;
    return 1;
}
void AW_LandingBegin(aw_land_check_t *c,int event){
    c->on=1;c->event=event;c->waited=0;c->settled=0;c->timed=0;
}
double AW_LandingFrame(double d){
    if(!(d>0))return 0;
    return d>AW_LAND_FRAME_MAX?AW_LAND_FRAME_MAX:d;
}
int AW_LandingSettle(aw_land_check_t *c,int state,double d){
    if(!c->on)return 0;
    d=AW_LandingFrame(d);
    if(state==AW_BODY_UNKNOWN){c->on=0;return -1;}
    c->waited+=d;
    if(state==AW_BODY_TRANSITION || state==AW_BODY_AIRBORNE || state==AW_BODY_UNLOADED)c->settled=0;
    else c->settled+=d;
    if(c->settled>=AW_LAND_SETTLE_SECONDS){c->on=0;return 1;}
    if(c->waited>=AW_LAND_LIMIT_SECONDS){c->on=0;c->timed=1;return 1;}
    return 0;
}
int AW_LandingVerdict(int state,int miss){
    switch(state){
    case AW_BODY_STARTSOLID:return AW_LAND_STARTSOLID;
    case AW_BODY_ALLSOLID:return AW_LAND_ALLSOLID;
    case AW_BODY_EMBEDDED:return AW_LAND_EMBEDDED;
    case AW_BODY_UNLOADED:return AW_LAND_UNLOADED;
    case AW_BODY_AIRBORNE:return AW_LAND_IN_AIR;
    case AW_BODY_TRANSITION:return AW_LAND_HELD;
    case AW_BODY_UNKNOWN:return AW_LAND_SKIPPED;
    default:return miss!=AW_LAND_MISS_NONE?AW_LAND_MISSED:AW_LAND_OK;
    }
}
int AW_LandingWarns(int verdict){
    return verdict>=AW_LAND_STARTSOLID && verdict<AW_LAND_VERDICTS;
}
static float flat(const float a[3],const float b[3]){
    float x=a[0]-b[0],y=a[1]-b[1];
    return (float)sqrt((double)(x*x+y*y));
}
int AW_LandingMiss(int kind,const float asked[3],const float placed[3],const float settled[3],float feet,float *by){
    float d;
    if(by)*by=0;
    if(kind!=AW_LAND_ASKED_MARKER && kind!=AW_LAND_ASKED_XY && kind!=AW_LAND_ASKED_HEIGHT)return AW_LAND_MISS_NONE;
    if((d=flat(placed,asked))>AW_LAND_ACROSS){if(by)*by=d;return AW_LAND_MISS_FLAT;}
    if(kind==AW_LAND_ASKED_MARKER){
        if((d=placed[2]-asked[2])>AW_LAND_MARKER_RISE){if(by)*by=d;return AW_LAND_MISS_ABOVE;}
        if((d=asked[2]-settled[2])>AW_LAND_MARKER_DROP){if(by)*by=d;return AW_LAND_MISS_BELOW;}
    }
    if(kind==AW_LAND_ASKED_HEIGHT){   /* the asked height is a feet height: the origins' feet against it */
        if((d=placed[2]+feet-asked[2])>AW_LAND_HEIGHT_RISE){if(by)*by=d;return AW_LAND_MISS_ABOVE;}
        if((d=asked[2]-(settled[2]+feet))>AW_LAND_HEIGHT_DROP){if(by)*by=d;return AW_LAND_MISS_BELOW;}
        return AW_LAND_MISS_NONE;
    }
    if((d=placed[2]-settled[2])>AW_LAND_FELL){if(by)*by=d;return AW_LAND_MISS_FELL;}
    return AW_LAND_MISS_NONE;
}
const char *AW_LandingEventName(int event){
    static const char *const names[AW_LAND_EVENTS]={"nothing","a load","a jump or a fall",
                                                    "going under to swimming depth","coming up from swimming depth",
                                                    "Levitate ending","Water Walking ending"};
    return event>=0 && event<AW_LAND_EVENTS?names[event]:"nothing";
}
const char *AW_LandingVerdictName(int verdict){
    static const char *const names[AW_LAND_VERDICTS]={"GOING","OK","SKIPPED","STARTSOLID","ALLSOLID","EMBEDDED",
                                                      "UNLOADED","IN THE AIR","HELD","MISSED"};
    return verdict>=0 && verdict<AW_LAND_VERDICTS?names[verdict]:"GOING";
}
const char *AW_LandingVerdictWords(int verdict){
    switch(verdict){
    case AW_LAND_STARTSOLID:return "his box starts inside a solid";
    case AW_LAND_ALLSOLID:return "his box is wholly inside a solid";
    case AW_LAND_EMBEDDED:return "fallen through: his feet under the terrain's lowest height, nothing under him";
    case AW_LAND_UNLOADED:return "outside the loaded collision";
    case AW_LAND_IN_AIR:return "still in the air at the time limit: a fall that does not end";
    case AW_LAND_HELD:return "still held at the time limit: not walking yet";
    case AW_LAND_MISSED:return "the arrival the load asked for was missed";
    case AW_LAND_OK:return "no anomaly";
    case AW_LAND_SKIPPED:return "not moved by the walk (noclip, dbg vanish, a flying debug mode): not judged";
    default:return "not judged yet";
    }
}
const char *AW_LandingAskedName(int kind){
    switch(kind){
    case AW_LAND_ASKED_MARKER:return "marker";
    case AW_LAND_ASKED_XY:return "x y";
    case AW_LAND_ASKED_HEIGHT:return "height";
    case AW_LAND_ASKED_EXACT:return "exact";
    default:return "none";
    }
}
const char *AW_LandingMissWords(int miss){
    switch(miss){
    case AW_LAND_MISS_FLAT:return "placed across from it";
    case AW_LAND_MISS_ABOVE:return "placed above it";
    case AW_LAND_MISS_BELOW:return "settled below it";
    case AW_LAND_MISS_FELL:return "fell below where he was placed";
    default:return "reached";
    }
}
