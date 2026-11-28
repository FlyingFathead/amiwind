/* Host fixture (tests/test_carried_lights.py, NPC-CARRIED-LIGHTS-ONLY-GUARDS-69, NPC-TORCH-NOT-PUT-AWAY-69): every
 * actor whose own record carries a light holds it lit at night, puts it away by day, and in a fight takes its shield
 * first, as the original (OpenMW apps/openmw/mwmechanics/actors.cpp updateEquippedLight 1053-1109 and 1137-1146,
 * apps/openmw/mwrender/npcanimation.cpp updateCarriedLeftVisible 984-1007, apps/openmw/mwworld/store.cpp 890-923;
 * read, not copied).
 *
 * BEFORE (v0.0.69-dev8): only an actor model whose tag named the standard torch carried a light (the guard classes,
 * tools/prepare_guard_torches.py guard_eligibility), so of the 47 NPC records whose own inventory holds a carriable
 * light (the census of the three masters, 2026-11-28), 10 showed it and 37 never did: Fargoth's torch_infinite_time
 * among them; in a fight the torch kept the shield's hand. The old rule is written out below beside the new one so the
 * difference is counted, not described. */
#ifndef AW_ITEMS_HOST_TEST
#define AW_ITEMS_HOST_TEST
#endif
#include "aw_items.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

float Q_SinRad(float r) {(void)r;return 0;}
float Q_CosRad(float r) {(void)r;return 1;}
#define AW_ITEMS_LEFT_NONE 0
#define AW_ITEMS_LEFT_LIGHT 1
#define AW_ITEMS_LEFT_SHIELD 2
int AW_ItemsLeftHand(int light,int out,int fighting,int shield,int hides,int in_water);
int AW_ItemsWeaponHidesLeft(int type);
int AW_ItemsActorScale(const float mdl_scale[3],const float pose_step[3],float out[3]);

/* the rule before: the torch of a model whose tag named it, at night, in place of the shield whatever happened */
static int old_left(int tag_torch,int out,int fighting,int shield) {
    if(tag_torch && out)return AW_ITEMS_LEFT_LIGHT;
    return fighting && shield?AW_ITEMS_LEFT_SHIELD:AW_ITEMS_LEFT_NONE;
}

/* the census (28 November 2026, the three masters' records and the v0.0.69-dev7 image's actor table and models): 47 NPC
 * records carry a carriable light, 31 of their models have an item tag, 10 tags name the torch */
#define CARRIERS 47
#define TAG_TORCHES 10

int main(void) {
    int i,old_lit=0,new_lit=0;
    /* AN ORDINARY RESIDENT WITH A TORCH (Fargoth: torch_infinite_time, no weapon, no shield, no tag torch) */
    assert(AW_ItemsWeaponHidesLeft(-1));                         /* no weapon: it fights with its fists */
    assert(AW_ItemsLeftHand(1,1,0,0,1,0)==AW_ITEMS_LEFT_LIGHT);  /* at night outdoors: lit (BEFORE: none) */
    assert(old_left(0,1,0,0)==AW_ITEMS_LEFT_NONE);
    assert(AW_ItemsLeftHand(1,0,0,0,1,0)==AW_ITEMS_LEFT_NONE);   /* by day: put away */
    assert(AW_ItemsLeftHand(1,1,0,0,1,1)==AW_ITEMS_LEFT_NONE);   /* in water: it goes out */
    assert(AW_ItemsLeftHand(0,1,0,0,0,0)==AW_ITEMS_LEFT_NONE);   /* no light: nothing */
    /* A GUARD WITH A TORCH, A ONE-HANDED WEAPON AND A SHIELD */
    assert(AW_ItemsLeftHand(1,1,0,1,0,0)==AW_ITEMS_LEFT_LIGHT);  /* at night out of a fight: the light over the shield */
    assert(AW_ItemsLeftHand(1,1,1,1,0,0)==AW_ITEMS_LEFT_SHIELD); /* in a fight: the shield first (BEFORE: the torch) */
    assert(old_left(1,1,1,1)==AW_ITEMS_LEFT_LIGHT);
    assert(AW_ItemsLeftHand(1,0,1,1,0,0)==AW_ITEMS_LEFT_SHIELD); /* by day in a fight: the shield */
    assert(AW_ItemsLeftHand(1,0,0,1,0,0)==AW_ITEMS_LEFT_SHIELD); /* by day: the shield is its (drawn in fights only) */
    /* A FIGHTER WITHOUT A SHIELD: the light stays in the left hand beside a one-handed weapon, a two-handed one (or
     * the bow, the crossbow, the fists) hides it */
    assert(AW_ItemsLeftHand(1,1,1,0,0,0)==AW_ITEMS_LEFT_LIGHT);
    assert(AW_ItemsLeftHand(1,1,1,0,1,0)==AW_ITEMS_LEFT_NONE);
    assert(AW_ItemsLeftHand(1,1,1,1,1,0)==AW_ITEMS_LEFT_NONE);   /* two-handed with a shield: the hand is hidden */
    assert(AW_ItemsLeftHand(1,1,0,0,1,0)==AW_ITEMS_LEFT_LIGHT);  /* nothing drawn out of a fight: nothing hidden */
    /* the drawn weapon types that take both hands (WPDT types; -1 none) */
    {
        static const int hides[]={-1,2,4,5,6,8,9,10},shows[]={0,1,3,7,11,12,13,-2,99};
        for(i=0;i<(int)(sizeof(hides)/sizeof(hides[0]));i++)assert(AW_ItemsWeaponHidesLeft(hides[i]));
        for(i=0;i<(int)(sizeof(shows)/sizeof(shows[0]));i++)assert(!AW_ItemsWeaponHidesLeft(shows[i]));
    }
    /* THE CENSUS: at night outdoors out of a fight, every carrier holds its light */
    for(i=0;i<CARRIERS;i++){
        int tag=i<TAG_TORCHES;
        if(old_left(tag,1,0,0)==AW_ITEMS_LEFT_LIGHT)old_lit++;
        if(AW_ItemsLeftHand(1,1,0,0,0,0)==AW_ITEMS_LEFT_LIGHT)new_lit++;
    }
    printf("carriers lit at night: before %d of %d, now %d of %d\n",old_lit,CARRIERS,new_lit,CARRIERS);
    assert(old_lit==TAG_TORCHES && new_lit==CARRIERS);
    /* THE STICK FIGURE'S SCALE: an untagged skeletal model's actor scale from the model itself, Fargoth's model of the
     * v0.0.69-dev7 image (progs/a_70b3ebc9daa8.mdl: MDL scale over its skeletal block's pose step) and the riekling's */
    {
        float out[3];
        const float fargoth_scale[3]={0.24670453369617462f,0.29317420721054077f,0.14272736012935638f};
        const float fargoth_step[3]={1.0387558937072754f,1.2344177961349487f,0.6343438625335693f};
        const float riekling_scale[3]={0.14793847501277924f,0.21722809970378876f,0.1027955487370491f};
        const float riekling_step[3]={0.5917539000511169f,0.868912398815155f,0.4111821949481964f};
        const float zero[3]={0,1,1},huge[3]={.001f,.001f,.001f},negative[3]={-1,1,1};
        assert(AW_ItemsActorScale(fargoth_scale,fargoth_step,out));
        assert(out[0]>.2374f && out[0]<.2376f && out[1]>.2374f && out[1]<.2376f && out[2]>.2249f && out[2]<.2251f);
        assert(AW_ItemsActorScale(riekling_scale,riekling_step,out));
        assert(out[0]>.2499f && out[0]<.2501f && out[2]>.2499f && out[2]<.2501f);
        assert(!AW_ItemsActorScale(fargoth_scale,zero,out));
        assert(!AW_ItemsActorScale(fargoth_scale,huge,out));
        assert(!AW_ItemsActorScale(negative,fargoth_step,out));
    }
    printf("carried light rule ok\n");
    return 0;
}
