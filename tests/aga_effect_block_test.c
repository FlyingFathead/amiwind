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
/* SAVE-EFFECTS-BLOCK-SIZE-61: a block of VERSION (1: v0.0.57's 10 bytes an effect, the player's; 2: 16; 3: 17, the
 * kind byte; 4: 21, the kind byte and a caster) with N effects that load, then the sold things' block */
static unsigned long versioned(int version,int n){
    static const int size[5]={0,10,16,17,21};
    int i;unsigned char *e;
    memset(p,0,sizeof(p));
    memcpy(p,"AWEF",4);p[4]=(unsigned char)version;p[5]=(unsigned char)n;
    for(i=0;i<n;i++){
        e=p+6+size[version]*i;
        if(version==1){e[0]=3;e[1]=0;e[2]=0x41;e[3]=0x20;e[6]=0x42;e[7]=0x70;continue;}   /* Fortify Strength 10, 60 s */
        e[0]=(unsigned char)(AW_ACTOR_PLAYER_REF>>24);e[1]=(unsigned char)(AW_ACTOR_PLAYER_REF>>16);
        e[2]=(unsigned char)(AW_ACTOR_PLAYER_REF>>8);e[3]=(unsigned char)AW_ACTOR_PLAYER_REF;
        e[4]=AW_EFFECT_SHIELD;e[5]=AW_EFFECT_NO_ARG;
        e[8]=0x3F;e[9]=0x80;      /* magnitude 1 */
        e[12]=0x42;e[13]=0x70;    /* 60 seconds; a version 3 or 4 kind byte 0, a version 4 caster 0 */
    }
    memcpy(p+6+size[version]*n,"AWSL\0\0",6);
    return 6UL+(unsigned long)size[version]*(unsigned long)n;
}
int main(void){
    unsigned long n=blocks(2);
    int version;
    assert(load(p,n+6)==n && AW_EffectsCount()==2 && !said);          /* taken */
    n=blocks(65);
    assert(load(p,n+6)==n && AW_EffectsCount()==0 && said==1);        /* one more than the player's share: none active */
    n=blocks(97);
    assert(load(p,n+6)==n && AW_EffectsCount()==0 && said==2);        /* one more than the pool */
    n=blocks(2);
    assert(load(p,n-1)==0 && AW_EffectsCount()==0 && said==3);        /* cut short: where it ends is not known */
    /* every version's size: its effects taken, and the block after it found where it starts */
    for(version=1;version<=4;version++){
        n=versioned(version,3);
        assert(load(p,n+6)==n && AW_EffectsCount()==3 && said==3);
    }
    return 0;
}
