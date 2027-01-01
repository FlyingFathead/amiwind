/* Plans over the roads (engine/aga/src/aw_roadplan_rules.c AW_VRPlanBegin, _Today, _Step; WALK-STUCK-NEAREST-ROAD-77), one
 * a line of the file given: "TABLE STRETCHES from-x y z to-x y z REFUSED (kind from to)... POINTS (x y z)...", each
 * answered by one line for tests/test_route_road_plan.py to judge:
 * "verdict way price length unknown entry exit joins today's-price length unknown frames junctions places-in places-out
 * block-bytes against RUNS from-to ... PIECES kind:run:from:to ...". */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_roadplan.h"

static FILE *opened(const char *name,long *size){
    FILE *f=fopen(name,"rb");
    assert(f);
    fseek(f,0,SEEK_END);*size=ftell(f);fseek(f,0,SEEK_SET);
    return f;
}
static void three(FILE *f,float at[3]){int n=fscanf(f,"%f %f %f",at,at+1,at+2);assert(n==3);}

int main(int argc,char **argv){
    char table[512],stretches[512];FILE *asks,*f;long size;int n,i,why,kind,from,to,nrefused;float a[3],b[3],at[3];
    aw_vs_file_t pair;aw_vr_load_t l;aw_vr_plan_t *p;aw_vr_refused_t refused[AW_VR_REFUSED];void *block;aw_vr_piece_t piece;
    assert(argc==2);
    asks=fopen(argv[1],"r");
    assert(asks);
    while(fscanf(asks,"%511s %511s",table,stretches)==2){
        three(asks,a);three(asks,b);
        n=fscanf(asks,"%d",&nrefused);
        assert(n==1 && nrefused<=AW_VR_REFUSED);
        for(i=0;i<nrefused;i++){
            n=fscanf(asks,"%d %d %d",&kind,&from,&to);
            assert(n==3);
            refused[i].kind=(unsigned short)kind;refused[i].from=(unsigned short)from;refused[i].to=(unsigned short)to;
        }
        f=opened(stretches,&size);
        why=AW_VSOpen(f,0,size,&pair);
        assert(why==AW_VS_OK);
        fclose(f);
        f=opened(table,&size);
        why=AW_VRLoadBegin(f,0,size,&pair,&l);
        assert(why==AW_VR_OK);
        block=malloc((size_t)AW_VRPlanBlock(&l.t));        /* not one byte more than it says: the sanitizer looks */
        assert(block);
        p=AW_VRPlanBegin(block,&l,a,b,refused,nrefused);
        n=fscanf(asks,"%d",&i);
        assert(n==1);
        while(i-->0){three(asks,at);AW_VRPlanToday(p,at);}
        do why=AW_VRPlanStep(f,0,p);while(why==AW_VR_MORE);
        if(why!=AW_VR_OK)printf("%d %s\n",why,AW_VRWhy(why));
        else{
            printf("0 %d %.1f %.1f %.1f %.1f %.1f %d %.1f %.1f %.1f %d %ld %d %d %ld %.1f RUNS",p->way,p->price,p->length,
                   p->unknown,p->entry,p->exit,p->joins,p->today_price,p->today_length,p->today_unknown,p->frames,p->popped,
                   p->nin,p->nout,AW_VRPlanBlock(&l.t),p->against);
            if(p->way>=AW_VR_WAY_TODAY)
                for(i=0;i<p->nruns;i++)printf(" %d-%d",p->runs[i].from,p->runs[i].to);
            printf(" PIECES");
            memset(&piece,0,sizeof(piece));
            for(i=0;p->way>=AW_VR_WAY_TODAY;i++){
                assert(i<100000 && AW_VRPieceNext(f,0,&l.t,p->runs,p->nruns,&piece)==AW_VR_OK);
                printf(" %d:%d:%ld:%ld",piece.kind,piece.run,piece.from,piece.to);
                if(piece.kind==AW_VR_GO_END)break;
            }
            printf("\n");
        }
        fclose(f);
        free(block);
    }
    fclose(asks);
    return 0;
}
