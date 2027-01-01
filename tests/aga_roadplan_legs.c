/* The samples a walk follows along a run of the roads (engine/aga/src/aw_roadplan_rules.c AW_VRLegs, _LegOf, _LegsCut;
 * WALK-STUCK-NEAREST-ROAD-77), one run a line of the file given: "TABLE STRETCHES from to", answered for
 * tests/test_route_road_legs.py by a line for each piece of it, "PIECE why samples legs from dir route stretch swim against", its
 * legs' first samples, its samples, and of each way from one to the next its marks and its leg's place row, and "END" when
 * the run's last row is reached or a piece is refused. */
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
/* what L says of its legs is what the place rows say of them */
static void sums(FILE *f,const aw_vr_file_t *t,const aw_vr_legs_t *l){
    aw_vr_place_t p;int j,swim=0,against=0;
    for(j=0;j<l->legs;j++){
        assert(AW_VRPlaceRead(f,0,t,l->from+j*l->dir-(l->dir<0),&p));   /* the way from a row to the next is the lower's */
        if(!j)assert(l->stretch==p.stretch);
        swim|=(p.flags&AW_VR_SWIM)!=0;
        against+=((p.flags&AW_VR_BACK)!=0)!=(l->dir<0);
    }
    assert(l->swim==swim && l->against==against);
}
/* cut anywhere, what is left is the same samples on the same legs, and it says of itself what it is */
static void cut_everywhere(FILE *f,const aw_vr_file_t *t,const aw_vr_legs_t *l,float (*out)[3]){
    float (*o)[3]=malloc((size_t)l->n*sizeof(*o));aw_vr_legs_t c;int k,i,a,b;
    assert(o);
    sums(f,t,l);
    for(k=0;k<l->n+1;k+=k<4 || l->n-k<5?1:7){
        memcpy(o,out,(size_t)l->n*sizeof(*o));c=*l;
        AW_VRLegsCut(&c,o,k);
        if(!k || k>=l->n-1){assert(!memcmp(&c,l,sizeof(c)));continue;}      /* nothing before it, or no step left after */
        assert(c.n==l->n-k && c.legs>=1 && c.begins[0]==0 && c.begins[c.legs]==c.n-1);
        for(i=0;i<c.n;i++){
            assert(!memcmp(o[i],out[k+i],sizeof(*o)));
            assert(c.from+c.dir*AW_VRLegOf(&c,i)==l->from+l->dir*AW_VRLegOf(l,k+i));
            if(i+1<c.n){
                assert(AW_VRLegsGone(&c,i,&a)==AW_VRLegsGone(l,k+i,&b));
                assert(c.from+c.dir*a==l->from+l->dir*b);
            }
        }
        sums(f,t,&c);
        AW_VRLegsCut(&c,o,1);                                               /* and again */
        sums(f,t,&c);
        if(l->n-k>2)assert(c.n==l->n-k-1 && !memcmp(o[0],out[k+1],sizeof(*o)));
    }
    free(o);
}

int main(int argc,char **argv){
    char table[512],stretches[512];FILE *asks,*f,*s;long size,from,to;int why,i,leg,how;aw_vs_file_t pair;aw_vr_load_t l;
    float spot[3];aw_vr_place_t row;
    aw_vr_legs_t legs;unsigned char *cells=malloc(AW_VS_READ_MAX);float (*out)[3]=malloc(AW_VS_FOLLOW_MAX*sizeof(*out));
    assert(argc==2 && cells && out);
    asks=fopen(argv[1],"r");
    assert(asks);
    while(fscanf(asks,"%511s %511s %ld %ld",table,stretches,&from,&to)==4){
        s=opened(stretches,&size);
        why=AW_VSOpen(s,0,size,&pair);
        assert(why==AW_VS_OK);
        f=opened(table,&size);
        why=AW_VRLoadBegin(f,0,size,&pair,&l);
        assert(why==AW_VR_OK);
        do{
            why=AW_VRLegs(f,0,&l.t,s,0,&pair,from,to,cells,out,&legs);
            if(why!=AW_VR_OK){printf("PIECE %d\n",why);break;}
            assert(legs.n>1 && legs.n<=AW_VS_FOLLOW_MAX && legs.legs>=1 && legs.legs<=AW_VR_LEGS);
            printf("PIECE 0 %d %d %d %d %d %d %d %d",legs.n,legs.legs,legs.from,legs.dir,legs.route,legs.stretch,legs.swim,
                   legs.against);
            for(i=0;i<=legs.legs;i++)printf(" %d",legs.begins[i]);
            for(i=0;i<legs.n;i++)printf(" %.0f %.0f %.0f",out[i][0],out[i][1],out[i][2]);
            for(i=0;i+1<legs.n;i++){how=AW_VRLegsGone(&legs,i,&leg);printf(" %d %d",how,legs.from+leg*legs.dir);}
            printf("\n");
            cut_everywhere(f,&l.t,&legs,out);
            /* a place row's own sample: where the piece begins, and where it ends */
            assert(AW_VRPlaceSpot(f,0,&l.t,s,0,&pair,from,cells,spot,&row)==AW_VR_OK && !memcmp(spot,out[0],sizeof(spot)));
            from+=legs.legs*legs.dir;
            assert(AW_VRPlaceSpot(f,0,&l.t,s,0,&pair,from,cells,spot,&row)==AW_VR_OK);
            assert(!memcmp(spot,out[legs.n-1],sizeof(spot)));
        }while(from!=to);
        printf("END\n");
        fclose(f);fclose(s);
    }
    fclose(asks);free(cells);free(out);
    return 0;
}
