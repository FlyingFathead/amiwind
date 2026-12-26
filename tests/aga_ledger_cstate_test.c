/* SPDX-License-Identifier: GPL-3.0-only
 * SAVE-STATE-PARITY-73 (CONTAINER-ITEM-OWN-STATE-LOST-72): the copies put into a container with a state of their own
 * (a condition, a charge) on the world change list (aw_ledger.h aw_ledger_cstate_t, the tenth saved form "AWLA"). Checked
 * here: a list without one is byte for byte its earlier form (an older save has none and loads with the part empty);
 * every field read back; the last copy put in is the first taken out; the same state put again grows its entry; Trim
 * keeps the copies left; a container's refill drops them; damaged entries (no mark, a condition past 1, a charge under 0,
 * out of order, an empty tenth form) refuse the list; the guard refuses and counts; the bytes held.
 * Synthetic data only (tests/test_save_state_parity.py). */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "aw_ledger.h"
static unsigned char a[1<<20],b[1<<20];
static void put_f32(unsigned char *p,float v){uint32_t n;memcpy(&n,&v,4);p[0]=(unsigned char)n;p[1]=(unsigned char)(n>>8);p[2]=(unsigned char)(n>>16);p[3]=(unsigned char)(n>>24);}
int main(void)
{
    static aw_ledger_t l,back,plain;aw_ledger_cstate_t s;int n,i;unsigned long before;
    /* a list without a state: its earlier form, and it reads back with none */
    {aw_ledger_row_t *r=AW_LedgerPut(&plain,1001);assert(r);r->fields=AW_LEDGER_TAKEN;}
    n=AW_LedgerEncode(&plain,a,sizeof(a));assert(n>0 && !memcmp(a,"AWL1",4));
    assert(AW_LedgerDecode(a,n,&back) && back.cstate_count==0);
    AW_LedgerClear(&back);
    /* a key the delta rules refuse (a drop's, none at all) and bad states: nothing kept */
    assert(!AW_LedgerCStateAdd(&l,AW_LEDGER_PLAYER|5,"iron dagger",1,1,0.5f,0));
    assert(!AW_LedgerCStateAdd(&l,0,"iron dagger",1,1,0.5f,0));
    assert(!AW_LedgerCStateAdd(&l,500,"iron dagger",1,0,0,0));       /* no mark: as new, no entry */
    assert(!AW_LedgerCStateAdd(&l,500,"iron dagger",1,1,1.5f,0));    /* a condition past the record's */
    assert(!AW_LedgerCStateAdd(&l,500,"iron dagger",1,2,0,-1));      /* a charge under 0 */
    assert(!AW_LedgerCStateAdd(&l,500,"iron dagger",0,1,0.5f,0));    /* no copy */
    assert(l.cstate_count==0);
    /* a worn dagger and a spent ring in one chest, a worn dagger in another; ids folded */
    assert(AW_LedgerCStateAdd(&l,500,"Iron Dagger",1,1,0.5f,7));      /* a charge without its mark is dropped */
    assert(AW_LedgerCStateAdd(&l,500,"iron dagger",1,1,0.25f,0));
    assert(AW_LedgerCStateAdd(&l,500,"iron dagger",2,1,0.25f,0));     /* the same state again: the entry grows */
    assert(AW_LedgerCStateAdd(&l,500,"ring of the wind",1,3,0.9f,12.5f));
    assert(AW_LedgerCStateAdd(&l,300,"iron dagger",1,1,0.75f,0));
    assert(l.cstate_count==4 && l.cstate[0].key==300 && !strcmp(l.cstate[1].item,"iron dagger") && l.cstate[1].charge==0);
    assert(l.cstate[2].count==3 && AW_LedgerCStateCopies(&l,500,"IRON DAGGER")==4 && AW_LedgerCStateCopies(&l,400,"iron dagger")==0);
    assert(AW_LedgerRows(&l)==4);
    /* written as the tenth form, read back field by field */
    n=AW_LedgerEncode(&l,a,sizeof(a));assert(n>0 && !memcmp(a,"AWLA",4));
    assert(AW_LedgerDecode(a,n,NULL));
    assert(AW_LedgerDecode(a,n,&back) && back.cstate_count==4);
    for(i=0;i<4;i++)assert(!memcmp(&back.cstate[i],&l.cstate[i],sizeof(aw_ledger_cstate_t)) ||
                           (back.cstate[i].key==l.cstate[i].key && !strcmp(back.cstate[i].item,l.cstate[i].item) &&
                            back.cstate[i].flags==l.cstate[i].flags && back.cstate[i].count==l.cstate[i].count &&
                            back.cstate[i].condition==l.cstate[i].condition && back.cstate[i].charge==l.cstate[i].charge));
    printf("tenth form %d bytes, %d states\n",n,back.cstate_count);
    /* the last put first out: two of the 0.25 daggers, then the rest of them, then the 0.5 one */
    assert(AW_LedgerCStateTake(&back,500,"iron dagger",2,&s)==2 && s.condition==0.25f && s.count==2);
    assert(AW_LedgerCStateTake(&back,500,"iron dagger",5,&s)==1 && s.condition==0.25f);
    assert(AW_LedgerCStateTake(&back,500,"iron dagger",5,&s)==1 && s.condition==0.5f && s.flags==1);
    assert(AW_LedgerCStateTake(&back,500,"iron dagger",5,&s)==0 && s.count==0);
    /* trim: what a script took off drops the last put first */
    assert(AW_LedgerCStateAdd(&back,500,"iron dagger",1,1,0.5f,0) && AW_LedgerCStateAdd(&back,500,"iron dagger",2,1,0.1f,0));
    assert(AW_LedgerCStateTrim(&back,500,"iron dagger",1)==2 && AW_LedgerCStateCopies(&back,500,"iron dagger")==1);
    assert(AW_LedgerCStateTake(&back,500,"iron dagger",1,&s)==1 && s.condition==0.5f);
    assert(AW_LedgerCStateTrim(&back,500,"ring of the wind",5)==0);
    /* a refill of the chest takes its states along, the other chest keeps its own */
    {AW_LedgerContentAdd(&back,500,"ring of the wind",1);
     assert(AW_LedgerContentDrop(&back,500)==1 && AW_LedgerCStateCopies(&back,500,"ring of the wind")==0);
     assert(AW_LedgerCStateCopies(&back,300,"iron dagger")==1 && back.cstate_count==1);}
    AW_LedgerClear(&back);
    /* damaged: no mark, a condition past 1, a charge under 0, keys out of order, an empty tenth form */
    {int last=n-13;   /* the last entry: u8 flags, u32 count, f32 condition, f32 charge */
     memcpy(b,a,(size_t)n);b[last]=0;assert(!AW_LedgerDecode(b,n,&back) && back.cstate_count==0);
     memcpy(b,a,(size_t)n);put_f32(b+n-8,2.0f);assert(!AW_LedgerDecode(b,n,&back));
     memcpy(b,a,(size_t)n);b[last]=2;assert(!AW_LedgerDecode(b,n,&back));   /* a condition without its mark */
     memcpy(b,a,(size_t)n);put_f32(b+n-4,-1.0f);assert(!AW_LedgerDecode(b,n,&back));
     memcpy(b,a,(size_t)n);b[last]=4|1;assert(!AW_LedgerDecode(b,n,&back));}
    {static aw_ledger_t order;int m;
     assert(AW_LedgerCStateAdd(&order,300,"a",1,1,0.5f,0) && AW_LedgerCStateAdd(&order,301,"a",1,1,0.5f,0));
     m=AW_LedgerEncode(&order,b,sizeof(b));assert(m>0);
     /* the second entry's key below the first's: 4 + 4 header, then 3 rows parts... patch the last key (m-13-2-4) */
     b[m-13-2-4]=(unsigned char)(299&0xff);b[m-13-2-3]=(unsigned char)(299>>8);
     assert(!AW_LedgerDecode(b,m,&back));
     AW_LedgerClear(&order);}
    {static aw_ledger_t one;int m;
     assert(AW_LedgerCStateAdd(&one,300,"a",1,1,0.5f,0));
     m=AW_LedgerEncode(&one,b,sizeof(b));assert(m>0 && !memcmp(b,"AWLA",4));
     /* the state's count set to 0 and the entry cut: a tenth form without a state */
     b[m-19-4]=0;b[m-19-3]=0;b[m-19-2]=0;b[m-19-1]=0;
     assert(!AW_LedgerDecode(b,m-19,&back));
     AW_LedgerClear(&one);}
    /* the guard: the list holds at most AW_LEDGER_CSTATES_MAX entries; one more is refused and counted */
    {static aw_ledger_t full;unsigned long r;char id[16];
     for(i=0;i<AW_LEDGER_CSTATES_MAX;i++){snprintf(id,sizeof(id),"item%d",i);assert(AW_LedgerCStateAdd(&full,700,id,1,1,0.5f,0));}
     r=full.refused;assert(!AW_LedgerCStateAdd(&full,700,"one more",1,1,0.5f,0) && full.refused==r+1);
     assert(full.cstate_count==AW_LEDGER_CSTATES_MAX);
     AW_LedgerClear(&full);}
    /* the bytes held: the entries' room on the heap */
    before=AW_LedgerResident(&plain);
    assert(AW_LedgerCStateAdd(&plain,300,"a",1,1,0.5f,0));
    assert(AW_LedgerResident(&plain)==before+(unsigned long)plain.cstate_capacity*sizeof(aw_ledger_cstate_t));
    printf("entry %u bytes, %d room after one\n",(unsigned)sizeof(aw_ledger_cstate_t),plain.cstate_capacity);
    AW_LedgerClear(&plain);AW_LedgerClear(&l);
    printf("ledger cstate ok\n");
    return 0;
}
