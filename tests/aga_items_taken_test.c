/* ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69 (v0.0.72): what an actor holds follows its record while it holds it
 * (aw_items.c AW_ItemsOwnSet / AW_ItemsOwnChanged / AW_ItemsOwnShows, the rule the engine's shows and hides run).
 * Run by tests/test_held_items_follow_record.py. Before v0.0.72 there was no such rule: an actor's held set was chosen
 * at its spawn and a weapon taken from its body stayed in its hand. */
#ifndef AW_ITEMS_HOST_TEST
#define AW_ITEMS_HOST_TEST
#endif
#include "aw_items.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>

float Q_SinRad(float r) {return (float)sin(r);}
float Q_CosRad(float r) {return (float)cos(r);}

/* declared in aw_items.c, not in aw_items.h (a build stage reads that header) */
typedef struct {short row[AW_ITEMS_KINDS];unsigned char gone;} aw_items_own_t;
void AW_ItemsOwnSet(aw_items_own_t *o,const int rows[AW_ITEMS_KINDS],const int left[AW_ITEMS_KINDS]);
int AW_ItemsOwnChanged(aw_items_own_t *o,int item,int left);
int AW_ItemsOwnShows(const aw_items_own_t *o,int k);

#define SWORD 40
#define SHIELD 41

int main(void) {
    aw_items_own_t body;
    int rows[AW_ITEMS_KINDS]={SWORD,SHIELD},left[AW_ITEMS_KINDS]={1,1},none[AW_ITEMS_KINDS]={-1,-1};

    /* a body that died holding its sword and shield: both its to show */
    AW_ItemsOwnSet(&body,rows,left);
    assert(AW_ItemsOwnShows(&body,0) && AW_ItemsOwnShows(&body,1));
    /* the sword taken from it: the weapon leaves the hand now (bit 0), the shield stays */
    assert(AW_ItemsOwnChanged(&body,SWORD,0)==1);
    assert(!AW_ItemsOwnShows(&body,0) && AW_ItemsOwnShows(&body,1));
    /* told again: it left once */
    assert(AW_ItemsOwnChanged(&body,SWORD,0)==0);
    /* another item of its record (a ring, an arrow spent): nothing leaves */
    assert(AW_ItemsOwnChanged(&body,99,0)==0 && AW_ItemsOwnShows(&body,1));
    /* the shield taken too (bit 1): nothing left in its hands */
    assert(AW_ItemsOwnChanged(&body,SHIELD,0)==2);
    assert(!AW_ItemsOwnShows(&body,0) && !AW_ItemsOwnShows(&body,1));
    /* the sword put back into the body: its to show again from its next show (nothing leaves now) */
    assert(AW_ItemsOwnChanged(&body,SWORD,1)==0 && AW_ItemsOwnShows(&body,0) && !AW_ItemsOwnShows(&body,1));

    /* two swords, one taken: one is left and stays in the hand */
    left[0]=2;left[1]=1;
    AW_ItemsOwnSet(&body,rows,left);
    assert(AW_ItemsOwnChanged(&body,SWORD,1)==0 && AW_ItemsOwnShows(&body,0));
    assert(AW_ItemsOwnChanged(&body,SWORD,0)==1 && !AW_ItemsOwnShows(&body,0));

    /* taken before its place was loaded again: the sword is gone from the spawn, the shield is not */
    left[0]=0;left[1]=1;
    AW_ItemsOwnSet(&body,rows,left);
    assert(!AW_ItemsOwnShows(&body,0) && AW_ItemsOwnShows(&body,1));
    assert(AW_ItemsOwnChanged(&body,SWORD,0)==0);          /* already out: nothing leaves again */

    /* nothing known (a table without the rows, the record cannot say): everything shows, nothing ever leaves */
    AW_ItemsOwnSet(&body,none,NULL);
    assert(AW_ItemsOwnShows(&body,0) && AW_ItemsOwnShows(&body,1));
    assert(AW_ItemsOwnChanged(&body,-1,0)==0 && AW_ItemsOwnChanged(&body,SWORD,0)==0);
    AW_ItemsOwnSet(&body,NULL,NULL);
    assert(AW_ItemsOwnShows(&body,0) && AW_ItemsOwnShows(&body,1) && body.row[0]==-1 && body.row[1]==-1);

    /* a weapon only (no shield): the shield kind is never gone */
    rows[1]=-1;left[0]=1;left[1]=0;
    AW_ItemsOwnSet(&body,rows,left);
    assert(AW_ItemsOwnShows(&body,1));
    assert(AW_ItemsOwnChanged(&body,-1,0)==0 && AW_ItemsOwnShows(&body,1));
    /* a kind out of range is never refused (the caller's loop bounds) */
    assert(AW_ItemsOwnShows(&body,-1) && AW_ItemsOwnShows(&body,AW_ITEMS_KINDS));

    puts("aga_items_taken_test ok");
    return 0;
}
