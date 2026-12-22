/* SPDX-License-Identifier: GPL-2.0-or-later
 * MAGIC-ACTIVE-EFFECTS-CAP-32-75: the load's own lines on the active effects' block (engine/aga/src/aw_mwhost.c
 * actors_import, written to effects_block.inc by tests/test_effect_pool.py) with another block after it: whatever the
 * load makes of the effects, it finds the next block, unless the effects' own is cut short. */
#include <assert.h>
#include <string.h>
#include "aw_effects.h"

static int said;
static void Con_Printf(const char *format,...){(void)format;said++;}
static unsigned long load(const unsigned char *p,unsigned long tail){
    unsigned long rest=0;
#include "effects_block.inc"
    return rest;
}

#define ENTRY 16
static unsigned char p[6+ENTRY*97+6];
static unsigned long blocks(int n){   /* N Shield effects of a minute on the player, then the sold things' block */
    int i;
    memcpy(p,"AWEF",4);p[4]=2;p[5]=(unsigned char)n;
    for(i=0;i<n;i++){
        unsigned char *e=p+6+ENTRY*i;
        memset(e,0,ENTRY);e[0]=e[1]=e[2]=e[3]=0;
        e[0]=(unsigned char)(AW_ACTOR_PLAYER_REF>>24);e[1]=(unsigned char)(AW_ACTOR_PLAYER_REF>>16);
        e[2]=(unsigned char)(AW_ACTOR_PLAYER_REF>>8);e[3]=(unsigned char)AW_ACTOR_PLAYER_REF;
        e[4]=AW_EFFECT_SHIELD;e[5]=AW_EFFECT_NO_ARG;
        e[8]=0x3F;e[9]=0x80;      /* magnitude 1 */
        e[12]=0x42;e[13]=0x70;    /* 60 seconds */
    }
    memcpy(p+6+ENTRY*n,"AWSL\0\0",6);
    return 6UL+ENTRY*(unsigned long)n;
}
int main(void){
    unsigned long n=blocks(2);
    assert(load(p,n+6)==n && AW_EffectsCount()==2 && !said);          /* taken */
    n=blocks(65);
    assert(load(p,n+6)==n && AW_EffectsCount()==0 && said==1);        /* one more than the player's share: none active */
    n=blocks(97);
    assert(load(p,n+6)==n && AW_EffectsCount()==0 && said==2);        /* one more than the pool */
    n=blocks(2);
    assert(load(p,n-1)==0 && AW_EffectsCount()==0 && said==3);        /* cut short: where it ends is not known */
    return 0;
}
