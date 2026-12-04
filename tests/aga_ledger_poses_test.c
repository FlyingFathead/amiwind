/* SPDX-License-Identifier: GPL-3.0-only
 * The turn and size a script gives an object (WORLD-OBJECT-STATE-NOT-SAVED-59, its part that was left: SetPos,
 * SetAngle, Move, MoveWorld, Rotate, RotateWorld, Position, SetScale on an object with its own entity)
 * on the world change list (aw_ledger.h: the row's MOVED place and yaw, the pose's pitch, roll and scale; the ninth saved
 * form). Checked here: a pose is kept only beside its object's MOVED row; set again it changes in place, no second entry;
 * Tidy and Clear take it with the row; the ninth form is written only when a pose is kept, so every list without one
 * is byte for byte its earlier form; every field read back; a damaged pose (no row, a scale out of range, keys out of
 * order) refuses the list; a migration drops a pose with its row; the guard refuses and counts; the bytes held.
 * Synthetic data only (tests/test_script_moved_objects.py).
 */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "aw_ledger.h"
static unsigned char a[1<<20],b[1<<20];
static int32_t cell(int x,int y){return (int32_t)(((uint32_t)(x&0xffff)<<16)|(uint32_t)(y&0xffff));}
/* an object a script moved: its MOVED row (place, position, yaw) and its pose */
static void moved(aw_ledger_t *l,uint32_t key,float x,float yaw,float pitch,float roll,float scale)
{
    aw_ledger_row_t *r=AW_LedgerPut(l,key);aw_ledger_extra_t *e;
    assert(r && (e=AW_LedgerExtra(l,r)));
    r->fields|=AW_LEDGER_MOVED;AW_LedgerSetPlace(l,r,AW_AT_CELL,cell(-2,-9));
    e->position[0]=x;e->position[1]=-x;e->position[2]=64;e->yaw=yaw;
    assert(AW_LedgerPoseSet(l,key,pitch,roll,scale));
}
static int lookup_all(void *context,uint32_t key,uint32_t *record){(void)context;*record=key*3+1;return key!=4444;}
int main(void)
{
    static aw_ledger_t l,back,plain;aw_ledger_pose_t p;int n,m,i;unsigned long before;
    /* a list without a pose: the same bytes as before (its earlier form), and no ninth form */
    {aw_ledger_row_t *r=AW_LedgerPut(&plain,1001);assert(r);r->fields=AW_LEDGER_TAKEN;AW_LedgerSetPlace(&plain,r,AW_AT_CELL,cell(1,1));}
    n=AW_LedgerEncode(&plain,a,sizeof(a));assert(n>0 && !memcmp(a,"AWL1",4));
    /* no row, no pose: a pose stands only beside its object's MOVED row */
    assert(!AW_LedgerPoseSet(&l,77,0,0,1) && l.pose_count==0);
    {aw_ledger_row_t *r=AW_LedgerPut(&l,77);assert(r);r->fields=AW_LEDGER_TAKEN;}
    assert(!AW_LedgerPoseSet(&l,77,0,0,1) && l.pose_count==0);
    AW_LedgerClear(&l);
    /* three moved objects; one turned again: changed in place */
    moved(&l,3000,10,90,0,0,1);moved(&l,2000,20,45,15,-30,1.5f);moved(&l,4444,30,0,0,0,0.5f);
    assert(l.pose_count==3 && l.pose[0].key==2000 && l.pose[1].key==3000 && l.pose[2].key==4444);
    assert(AW_LedgerPoseSet(&l,3000,5,6,2) && l.pose_count==3);
    assert(AW_LedgerPose(&l,3000,&p) && p.pitch==5 && p.roll==6 && p.scale==2);
    assert(!AW_LedgerPose(&l,1234,&p));
    /* bad values refused, counted, nothing changed */
    before=l.refused;
    assert(!AW_LedgerPoseSet(&l,2000,0,0,0) && !AW_LedgerPoseSet(&l,2000,0,0,-1) && !AW_LedgerPoseSet(&l,2000,1000,0,1));
    assert(l.refused==before+3 && AW_LedgerPose(&l,2000,&p) && p.scale==1.5f);
    /* the ninth form: every field back; saved again the same bytes */
    n=AW_LedgerEncode(&l,a,sizeof(a));assert(n>0 && !memcmp(a,"AWL9",4));
    assert(AW_LedgerDecode(a,n,&back) && back.pose_count==3 && back.count==3);
    for(i=0;i<3;i++)assert(!memcmp(&back.pose[i],&l.pose[i],sizeof(aw_ledger_pose_t)));
    {int k=AW_LedgerFind(&back,2000);assert(k>=0 && back.row[k].extra && back.row[k].extra->yaw==45 && back.row[k].extra->position[0]==20);}
    m=AW_LedgerEncode(&back,b,sizeof(b));assert(m==n && !memcmp(a,b,(size_t)n));
    printf("poses: 3 objects through the ninth form, %d bytes; the same bytes saved again\n",n);
    /* damaged: a pose of a key with no MOVED row, a scale of 0, keys out of order (each with a good form around it) */
    {aw_ledger_t c,scratch;int k;memset(&c,0,sizeof(c));memset(&scratch,0,sizeof(scratch));
     moved(&c,10,1,0,0,0,1);moved(&c,20,2,0,0,0,1);
     k=AW_LedgerEncode(&c,a,sizeof(a));assert(k>0);
     /* the poses are the last 32 bytes: key 10, pitch, roll, scale; key 20, ... A key with no MOVED row is found when
      * the list is read into a list (a load); the form's own rules already in a check */
     memcpy(b,a,(size_t)k);b[k-32]=11;assert(!AW_LedgerDecode(b,k,&scratch) && !scratch.count);    /* key 11: no row */
     memcpy(b,a,(size_t)k);memset(b+k-20,0,4);assert(!AW_LedgerDecode(b,k,NULL));                  /* scale 0 */
     memcpy(b,a,(size_t)k);b[k-16]=10;assert(!AW_LedgerDecode(b,k,NULL));                          /* 10 again */
     memcpy(b,a,(size_t)k);b[k-36]=0;assert(!AW_LedgerDecode(b,k,NULL));                           /* no pose: refused */
     assert(AW_LedgerDecode(a,k,NULL) && AW_LedgerDecode(a,k,&scratch) && scratch.pose_count==2);
     AW_LedgerClear(&scratch);
     /* the row no longer MOVED: the pose cannot be written with it */
     c.row[AW_LedgerFind(&c,10)].fields=AW_LEDGER_TAKEN;assert(!AW_LedgerEncode(&c,a,sizeof(a)));
     AW_LedgerClear(&c);}
    /* Tidy: a row with no field left goes with its pose; Drop alone */
    {int k=AW_LedgerFind(&l,4444);l.row[k].fields=0;AW_LedgerTidy(&l,4444);
     assert(AW_LedgerFind(&l,4444)<0 && !AW_LedgerPose(&l,4444,&p) && l.pose_count==2);}
    AW_LedgerPoseDrop(&l,2000);assert(!AW_LedgerPose(&l,2000,&p) && l.pose_count==1);
    AW_LedgerPoseDrop(&l,2000);assert(l.pose_count==1);
    /* a migration drops a pose with its row (4444 is not in "this game") */
    AW_LedgerClear(&back);moved(&back,2000,1,0,0,0,1);moved(&back,4444,2,0,0,0,1);
    {aw_ledger_dropped_t d;AW_LedgerMigrate(&back,NULL,0,lookup_all,NULL,NULL,&d);
     assert(d.objects==1 && back.pose_count==1 && back.pose[0].key==2000);}
    /* the guard: AW_LEDGER_POSES_MAX poses, the next refused and counted */
    AW_LedgerClear(&back);
    for(i=0;i<AW_LEDGER_POSES_MAX;i++)moved(&back,(uint32_t)(100+i),(float)i,0,0,0,1);
    before=back.refused;
    {aw_ledger_row_t *r=AW_LedgerPut(&back,99);aw_ledger_extra_t *e;assert(r && (e=AW_LedgerExtra(&back,r)));
     r->fields=AW_LEDGER_MOVED;assert(!AW_LedgerPoseSet(&back,99,0,0,1) && back.refused==before+1);}
    n=AW_LedgerEncode(&back,NULL,0);assert(n>0);
    printf("guard: %d poses kept, the next refused and counted; %d bytes saved, %lu bytes held\n",back.pose_count,n,
           AW_LedgerResident(&back));
    AW_LedgerClear(&back);AW_LedgerClear(&l);AW_LedgerClear(&plain);
    assert(!l.pose && !l.pose_count);
    puts("aga_ledger_poses_test ok");
    return 0;
}
