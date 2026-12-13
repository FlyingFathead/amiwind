/* SPDX-License-Identifier: GPL-2.0-or-later
 * READY-MAGIC-SHOWS-WEAPON-65: the weapon key (F) and the magic key (R) are exclusive stances (aw_hands.c
 * AW_HandReadyPress / AW_HandShowsWeapon, built with -DAW_HANDS_HOST_TEST). R shows the spell stance (hands up, no
 * weapon); F shows the weapon; switching between them keeps the hands up and swaps what they hold. The arms drawn
 * (aw_hand_models.c AW_HandView, -DAW_BLOCK_HOST_TEST): R the spell stance whatever is equipped. */
#include <stdio.h>
#include <stdlib.h>
#include "../engine/aga/src/aw_hand_models.h"

static int failures;
#define CHECK(c) do{if(!(c)){printf("FAIL %s:%d %s\n",__FILE__,__LINE__,#c);failures++;}}while(0)
/* PICKPROBE-HELD-MODEL-70: the item sounds the presses ask for, in order (1 up, 0 down) */
static int sounds[8],sound_count;
static void item_sound(int up) {if(sound_count<8)sounds[sound_count]=up;sound_count++;}

int main(void) {
    int goal=0,magic=0;
    /* R from nothing: the hands come up, magic ready, no weapon */
    AW_HandReadyPress(AW_READY_MAGIC_KEY,&goal,&magic);
    CHECK(goal==1 && magic==1 && !AW_HandShowsWeapon(goal,magic));
    /* F from the spell stance: the magic goes, the hands stay up, the weapon shows */
    AW_HandReadyPress(AW_READY_WEAPON_KEY,&goal,&magic);
    CHECK(goal==1 && magic==0 && AW_HandShowsWeapon(goal,magic));
    /* R from the weapon stance: the weapon goes, the hands stay up, magic ready */
    AW_HandReadyPress(AW_READY_MAGIC_KEY,&goal,&magic);
    CHECK(goal==1 && magic==1 && !AW_HandShowsWeapon(goal,magic));
    /* R again: the magic and the hands go down */
    AW_HandReadyPress(AW_READY_MAGIC_KEY,&goal,&magic);
    CHECK(goal==0 && magic==0 && !AW_HandShowsWeapon(goal,magic));
    /* F from nothing: the weapon; F again: down */
    AW_HandReadyPress(AW_READY_WEAPON_KEY,&goal,&magic);
    CHECK(goal==1 && magic==0 && AW_HandShowsWeapon(goal,magic));
    AW_HandReadyPress(AW_READY_WEAPON_KEY,&goal,&magic);
    CHECK(goal==0 && magic==0 && !AW_HandShowsWeapon(goal,magic));
    /* the shared flag the engine reads starts lowered */
    CHECK(aw_magic_readied==0);
    /* PLAYER-CASTING-59: the spell leaves on the cast clip's release frame (6 of 10): the first time the clip's frame
     * reaches it; the cast by range starts on target */
    {
        aw_hand_table_t t={{0,8,14,18},{8,6,4,10},{1.f,.5f,.4f,1.f}};
        float r=AW_HandCastRelease(&t);
        CHECK(r>.59f && r<.61f);
        CHECK(AW_HandClipFrame(&t,AW_HAND_PUNCH,r+.001f)==18+AW_HAND_CAST_RELEASE_FRAME);
        CHECK(AW_HandClipFrame(&t,AW_HAND_PUNCH,r-.01f)==18+AW_HAND_CAST_RELEASE_FRAME-1);
        CHECK(aw_magic_cast_range==2);
    }
    /* READY-MAGIC-SHOWS-WEAPON-65 (v0.0.66; aw_hand_models.c AW_HandView, AW_HandCarriesLeft, with -DAW_BLOCK_HOST_TEST):
     * R ignores whatever is equipped and shows the spell stance (the open hands): with the weapon drawn before, a torch
     * lit, a held light, or all of them; the left hand's torch, light or shield is put away while magic is ready. F
     * brings them back: the torch's arms, the held light's stance, else the weapon or the fists. v0.0.66-dev1 checked the
     * lit torch and the held light first: with either in the left hand, R showed the right hand's fist. */
    {
        int torch,light;
        goal=0;magic=0;
        AW_HandReadyPress(AW_READY_WEAPON_KEY,&goal,&magic);        /* F: the weapon drawn */
        AW_HandReadyPress(AW_READY_MAGIC_KEY,&goal,&magic);         /* R: the weapon goes */
        CHECK(magic==1 && !AW_HandShowsWeapon(goal,magic));
        for(torch=0;torch<2;torch++)for(light=0;light<2;light++)
            CHECK(AW_HandView(magic,torch,light)==AW_HAND_VIEW_SPELL);
        CHECK(!AW_HandCarriesLeft(magic));
        AW_HandReadyPress(AW_READY_WEAPON_KEY,&goal,&magic);        /* F: the magic goes, the left hand's light is back */
        CHECK(magic==0 && AW_HandCarriesLeft(magic));
        CHECK(AW_HandView(magic,1,0)==AW_HAND_VIEW_TORCH);
        CHECK(AW_HandView(magic,0,1)==AW_HAND_VIEW_LIGHT);
        CHECK(AW_HandView(magic,1,1)==AW_HAND_VIEW_TORCH);
        CHECK(AW_HandView(magic,0,0)==AW_HAND_VIEW_HANDS);
    }
    /* LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67: the light is held beside the one-handed stances (1h 0, thrown 5), never
     * beside a two-handed one, the bow or the crossbow (AW_HandStance's 1..4), nor beside no stance (-1) */
    {
        int stance,beside=0;
        for(stance=-1;stance<=5;stance++)beside+=AW_HandStanceOneHanded(stance)?1<<(stance+1):0;
        CHECK(beside==(1<<1|1<<6));
    }
    /* PICKPROBE-HELD-MODEL-70 (v0.0.73): the right hand's weapon, lockpick or probe sounds as it is readied and put away,
     * as the original's updateWeaponState (OpenMW 0.51 character.cpp 1414-1417, 1473-1479): F up, F again down; R from
     * the weapon stance down (the weapon goes), F from the spell stance up; R alone, R again, no item sound (the spell
     * stance holds nothing); no hook, no call. Before v0.0.73 no press asked for either sound. */
    {
        goal=0;magic=0;sound_count=0;
        AW_HandReadyKey(AW_READY_WEAPON_KEY,&goal,&magic);CHECK(goal==1 && magic==0);    /* F: up */
        AW_HandReadyKey(AW_READY_WEAPON_KEY,&goal,&magic);CHECK(goal==0);                /* F: down */
        CHECK(sound_count==0);                                                           /* no hook yet */
        aw_hands_item_sound=item_sound;
        AW_HandReadyKey(AW_READY_WEAPON_KEY,&goal,&magic);                               /* F: up */
        AW_HandReadyKey(AW_READY_MAGIC_KEY,&goal,&magic);                                /* R: the item down */
        AW_HandReadyKey(AW_READY_WEAPON_KEY,&goal,&magic);                               /* F: the item up */
        AW_HandReadyKey(AW_READY_WEAPON_KEY,&goal,&magic);                               /* F: down */
        CHECK(goal==0 && magic==0);
        AW_HandReadyKey(AW_READY_MAGIC_KEY,&goal,&magic);                                /* R: no item */
        AW_HandReadyKey(AW_READY_MAGIC_KEY,&goal,&magic);                                /* R again: no item */
        CHECK(goal==0 && magic==0);
        CHECK(sound_count==4 && sounds[0]==1 && sounds[1]==0 && sounds[2]==1 && sounds[3]==0);
        aw_hands_item_sound=NULL;
    }
    if(failures)return 1;
    printf("ready magic: 27 checks passed\n");
    return 0;
}
