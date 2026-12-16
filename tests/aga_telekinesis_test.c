/* TELEKINESIS-EFFECT-73: the Telekinesis effect's rules by number (engine/aga/src/aw_activate_rules.c). Rules from
 * OpenMW 0.53 (read, not copied): apps/openmw/mwworld/worldimp.cpp 913-945 (getFocusObject: the focus ray asked to the
 * activation distance plus feetToGameUnits(the effect's magnitude); past the activation distance the object the ray
 * meets first is the focus only when its class allows Telekinesis, else nothing is), 3469-3474 (a foot is 21.33 game
 * units rounded up, 22), mwclass/actor.cpp 60-63 (a person or creature never), mwclass/door.cpp 247-253 (a load door
 * unlocked and untrapped never), mwworld/class.hpp 320 (everything else: an item, a container, an activator, an
 * ordinary door), mwclass/door.cpp 125-128 (a use at range: strictly farther than the activation distance).
 * Map units (a quarter of the original's game units); the eye at 0. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "aw_activate.h"

static int near_value(float got,float want){return fabsf(got-want)<0.001f;}

int main(void){
    aw_focus_aim_t aim;int kind;float reach;
    /* the reach the effect adds: 5.5 map units a foot (22 game units, a quarter); nothing at 0, below 0, not a number */
    assert(AW_EFFECT_TELEKINESIS==59);
    assert(near_value(AW_TelekinesisReach(1),5.5f));
    assert(near_value(AW_TelekinesisReach(10),55));
    assert(near_value(AW_TelekinesisReach(20),110));
    assert(near_value(AW_TelekinesisReach(25),137.5f));   /* the masters' Telekinesis spell: 25 feet for 5 seconds */
    assert(near_value(AW_TelekinesisReach(50),275));
    assert(AW_TelekinesisReach(0)==0 && AW_TelekinesisReach(-10)==0 && AW_TelekinesisReach(NAN)==0);
    assert(isfinite(AW_TelekinesisReach(INFINITY)) && AW_TelekinesisReach(INFINITY)>0);
    /* a use at range: strictly past the kind's own reach; at the reach itself, a use at hand */
    assert(!AW_UseAtRange(48,48) && !AW_UseAtRange(47.9f,48) && AW_UseAtRange(48.01f,48));
    assert(!AW_UseAtRange(56,56) && AW_UseAtRange(56.5f,56));
    /* per kind past its own reach */
    assert(AW_FocusTelekinesis(AW_FOCUS_THING,300,48,0)==AW_FOCUS_THING);       /* an item, container, activator */
    assert(AW_FocusTelekinesis(AW_FOCUS_HINGED,200,56,0)==AW_FOCUS_HINGED);     /* an ordinary door */
    assert(AW_FocusTelekinesis(AW_FOCUS_ACTOR,73,72,0)==AW_FOCUS_NONE);         /* a person or creature: never */
    assert(AW_FocusTelekinesis(AW_FOCUS_DOOR,100,56,1)==AW_FOCUS_NONE);         /* a plain load door: no travel */
    assert(AW_FocusTelekinesis(AW_FOCUS_DOOR,100,56,0)==AW_FOCUS_DOOR);         /* a locked or trapped one: yes */
    /* within its own reach every kind stays as without the effect (a person at 72, a plain load door at 56) */
    assert(AW_FocusTelekinesis(AW_FOCUS_ACTOR,72,72,0)==AW_FOCUS_ACTOR);
    assert(AW_FocusTelekinesis(AW_FOCUS_ACTOR,30,72,0)==AW_FOCUS_ACTOR);
    assert(AW_FocusTelekinesis(AW_FOCUS_DOOR,56,56,1)==AW_FOCUS_DOOR);
    assert(AW_FocusTelekinesis(AW_FOCUS_NONE,500,0,1)==AW_FOCUS_NONE);
    assert(AW_FocusTelekinesis(AW_FOCUS_KINDS,500,0,1)==AW_FOCUS_KINDS);       /* not a kind: left alone */
    /* the first thing the ray meets decides (worldimp.cpp 938-943): a person 90 out stands before a quill 150 out; the
     * focus is his (the nearest), past his reach it is no one's, and the quill behind him is not taken either */
    aim.actor_near=90;aim.actor_far=100;aim.thing=150;aim.door=-1;aim.hinged=-1;
    kind=AW_FocusChoose(&aim,AW_FOCUS_NONE);assert(kind==AW_FOCUS_ACTOR);
    assert(AW_FocusTelekinesis(kind,AW_FocusDistance(&aim,kind),72,0)==AW_FOCUS_NONE);
    /* the quill before him: the quill's, used at range */
    aim.thing=80;kind=AW_FocusChoose(&aim,AW_FOCUS_NONE);assert(kind==AW_FOCUS_THING);
    assert(AW_FocusTelekinesis(kind,AW_FocusDistance(&aim,kind),48,0)==AW_FOCUS_THING);
    /* a plain load door 70 out before a chest 120 out: nothing (the door blocks); locked: the door */
    aim.actor_near=aim.actor_far=-1;aim.thing=120;aim.door=70;
    kind=AW_FocusChoose(&aim,AW_FOCUS_NONE);assert(kind==AW_FOCUS_DOOR);
    assert(AW_FocusTelekinesis(kind,AW_FocusDistance(&aim,kind),56,1)==AW_FOCUS_NONE);
    assert(AW_FocusTelekinesis(kind,AW_FocusDistance(&aim,kind),56,0)==AW_FOCUS_DOOR);
    /* 10, 20 and 50 feet: an item's reach 48 + 55, 110, 275; the item just inside each is used at range, the item just
     * past it is not met (the gather stops at the reach: aw_inventory.c, tests/aga_focus_pickup_test.c) */
    {static const float feet[3]={10,20,50},want[3]={103,158,323};int i;
     for(i=0;i<3;i++){
         reach=48+AW_TelekinesisReach(feet[i]);assert(near_value(reach,want[i]));
         aim.actor_near=aim.actor_far=-1;aim.door=aim.hinged=-1;aim.thing=reach-1;
         kind=AW_FocusChoose(&aim,AW_FOCUS_NONE);
         assert(kind==AW_FOCUS_THING && AW_FocusTelekinesis(kind,aim.thing,48,0)==AW_FOCUS_THING);
         assert(AW_UseAtRange(aim.thing,48));
         printf("telekinesis %g feet: reach %g map units\n",(double)feet[i],(double)reach);
     }}
    printf("telekinesis rules ok\n");
    return 0;
}
