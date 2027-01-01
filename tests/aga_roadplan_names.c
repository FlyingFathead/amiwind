/* The names of a way over the roads (engine/aga/src/aw_roadplan_rules.c AW_VRNamesNext; WALK-STUCK-NEAREST-ROAD-77), one way
 * a line of the file given: "TABLE STRETCHES runs from to from to ...", answered for tests/test_route_road_names.py by a line
 * for each part of it, "ROAD name from to against units" or "JOIN units", and "END calls most" with how often it was asked and
 * the most bytes read in one of them, or "WHY why" when a table is none. Every byte read is counted (linked with
 * --wrap=fread). */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_roadplan.h"

static long read_bytes;
size_t __real_fread(void *b,size_t size,size_t n,FILE *f);
size_t __wrap_fread(void *b,size_t size,size_t n,FILE *f){size_t got=__real_fread(b,size,n,f);read_bytes+=(long)(got*size);return got;}
static FILE *opened(const char *name,long *size){
    FILE *f=fopen(name,"rb");
    assert(f);
    fseek(f,0,SEEK_END);*size=ftell(f);fseek(f,0,SEEK_SET);
    return f;
}

int main(int argc,char **argv){
    char table[512],stretches[512];FILE *asks,*f,*s;long size,calls,most;int n,k,from,to,why;aw_vs_file_t pair;aw_vr_load_t l;
    aw_vr_names_t names;aw_vr_part_t part;aw_vs_route_t route;static aw_vr_run_t runs[AW_VR_RUNS];
    unsigned char *cells=malloc(AW_VS_READ_MAX);
    assert(argc==2 && cells);
    asks=fopen(argv[1],"r");
    assert(asks);
    while(fscanf(asks,"%511s %511s %d",table,stretches,&n)==3){
        assert(n>=0 && n<=AW_VR_RUNS);
        for(k=0;k<n;k++){
            assert(fscanf(asks,"%d %d",&from,&to)==2);
            runs[k].from=(unsigned short)from;runs[k].to=(unsigned short)to;
        }
        s=opened(stretches,&size);assert(AW_VSOpen(s,0,size,&pair)==AW_VS_OK);
        f=opened(table,&size);assert(AW_VRLoadBegin(f,0,size,&pair,&l)==AW_VR_OK);
        memset(&names,0,sizeof(names));calls=most=0;
        for(;;){
            read_bytes=0;
            why=AW_VRNamesNext(f,0,&l.t,s,0,&pair,runs,n,cells,&names,&part);
            calls++;
            if(read_bytes>most)most=read_bytes;
            assert(calls<200000);
            if(why==AW_VR_MORE){assert(part.kind==AW_VR_PART_END);continue;}
            if(why!=AW_VR_OK || part.kind==AW_VR_PART_END)break;
            if(part.kind==AW_VR_PART_JOIN){printf("JOIN %.2f\n",part.units);continue;}
            assert(part.kind==AW_VR_PART_ROAD && AW_VSRouteRow(s,0,&pair,part.route,&route));
            printf("ROAD %s %d %d %d %.0f\n",route.name,part.from,part.to,part.against,part.units);
        }
        if(why!=AW_VR_OK)printf("WHY %d\n",why);
        else{
            /* past its end it stays there */
            assert(AW_VRNamesNext(f,0,&l.t,s,0,&pair,runs,n,cells,&names,&part)==AW_VR_OK && part.kind==AW_VR_PART_END);
            printf("END %ld %ld\n",calls,most);
        }
        fclose(f);fclose(s);
    }
    fclose(asks);free(cells);
    return 0;
}
