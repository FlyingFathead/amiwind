/* SPDX-License-Identifier: GPL-2.0-or-later
 * ACTOR-PACKAGES-NOT-HELD-66: the people's and creatures' record package lists (engine/aga/src/aw_ambient.c pure part,
 * AW_AMBIENT_HOST_TEST) on the files the builder made (tests/test_ambient_lut.py AmbientPackageTests):
 *   aga_ambient_packages_test PACKAGES AMBIENT EXPECTATIONS
 * PACKAGES the builder's npc-packages.lut (AWRP1), AMBIENT its npc-ambient.lut (AWAM1). Tab-separated lines:
 *   list HASH FIRST COUNT     the record's list: its first entry and package count (COUNT 0: no list)
 *   entry INDEX KIND FLAGS DURATION DISTANCE HOUR X Y Z TARGET PLACE I0..I7   one entry as the engine reads it
 *   next COUNT AT REPEAT GONE NEXT GONE_AFTER   the package after AT ends (the Python model of OpenMW's queue)
 *   travel REF HASH TX TY TZ    a list's Travel to the offset T (map units from the placement) on the placement's routes
 *                               (its row: routes only): the walk from the placement reaches the target, hop by hop, and
 *                               the travel ends there (AW_AmbientTravelEnd ARRIVED) or goes straight on to it
 *   range DX DY DZ IN           the travel's maximum range (AW_AmbientTravelInRange)
 *   escort PLACE ROOM TARGET2 DEST2 HULL STEP   one decision of a list's Escort (AW_AmbientEscortStep, from a fresh MAX)
 *   followdone PLACE ROOM DIST2 FD DONE         a list's Follow's final point (AW_AmbientFollowDone)
 * and the table refused when damaged (a wrong size, an entry of no kind, records out of order). */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_ambient.h"

static unsigned char *slurp(const char *path,long *size) {
    FILE *f=fopen(path,"rb");unsigned char *d;
    assert(f);fseek(f,0,SEEK_END);*size=ftell(f);fseek(f,0,SEEK_SET);
    d=(unsigned char *)malloc((size_t)*size+1);assert(d);
    assert((long)fread(d,1,(size_t)*size,f)==*size);fclose(f);
    return d;
}
int main(int argc,char **argv) {
    long size,asize,records,rows_size;unsigned char *pk,*am;aw_ambient_table_t t;FILE *x;char line[512];
    int lists=0,entries=0,nexts=0,travels=0,ranges=0,escorts=0,follows=0;
    assert(argc==4);
    pk=slurp(argv[1],&size);
    records=AW_AmbientSequences(pk,size);
    assert(records>0);
    /* damaged tables are refused */
    assert(AW_AmbientSequences(pk,size-1)<0);
    assert(AW_AmbientSequences(NULL,size)<0);
    {   unsigned char *bad=(unsigned char *)malloc((size_t)size);long first_entry=AW_PK_HEADER+AW_PK_RECORD*records;
        assert(bad);
        memcpy(bad,pk,(size_t)size);bad[0]='X';assert(AW_AmbientSequences(bad,size)<0);
        memcpy(bad,pk,(size_t)size);bad[first_entry]=AW_PK_ACTIVATE+1;assert(AW_AmbientSequences(bad,size)<0);
        if(records>1){   /* two records swapped: out of order */
            memcpy(bad,pk,(size_t)size);
            memcpy(bad+AW_PK_HEADER,pk+AW_PK_HEADER+AW_PK_RECORD,AW_PK_RECORD);
            memcpy(bad+AW_PK_HEADER+AW_PK_RECORD,pk+AW_PK_HEADER,AW_PK_RECORD);
            assert(AW_AmbientSequences(bad,size)<0);
        }
        memcpy(bad,pk,(size_t)size);bad[AW_PK_HEADER+6]=0;assert(AW_AmbientSequences(bad,size)<0);   /* an empty list */
        free(bad);
    }
    am=slurp(argv[2],&asize);
    assert((rows_size=AW_AmbientRowsSize(am,asize))>0);
    {   aw_ambient_table_t h;assert(AW_AmbientHeader(&h,am,asize));
        assert(AW_AmbientOpen(&t,am,rows_size,am+asize-h.profiles*AW_AMBIENT_PROFILE,asize));}
    x=fopen(argv[3],"r");assert(x);
    while(fgets(line,sizeof(line),x)){
        char *w[24];int n=0;char *p=strtok(line,"\t\n");
        while(p && n<24){w[n++]=p;p=strtok(NULL,"\t\n");}
        if(!n)continue;
        if(!strcmp(w[0],"list")){
            unsigned first=9999;int count;
            assert(n==4);
            count=AW_AmbientSequenceFind(pk,records,strtoul(w[1],NULL,10),&first);
            assert(count==atoi(w[3]));
            if(count)assert(first==(unsigned)atoi(w[2]));
            lists++;
        }else if(!strcmp(w[0],"entry")){
            aw_ambient_seq_entry_t e;int i;
            assert(n==21);
            AW_AmbientSequenceEntry(pk,records,(unsigned)atoi(w[1]),&e);
            assert(e.kind==atoi(w[2]) && e.flags==atoi(w[3]) && e.duration==atoi(w[4]));
            assert(e.distance==atoi(w[5]) && e.hour==atoi(w[6]));
            for(i=0;i<3;i++)assert(fabs(e.xyz[i]-atof(w[7+i]))<1e-3);
            assert(e.target==strtoul(w[10],NULL,10) && e.place==atol(w[11]));
            for(i=0;i<8;i++)assert(e.idle[i]==atoi(w[12+i]));
            assert(!strcmp(w[20],"end"));
            entries++;
        }else if(!strcmp(w[0],"next")){
            unsigned long gone=strtoul(w[4],NULL,10);
            assert(n==7);
            assert(AW_AmbientSequenceNext(atoi(w[1]),atoi(w[2]),atoi(w[3]),&gone)==atoi(w[5]));
            assert(gone==strtoul(w[6],NULL,10));
            nexts++;
        }else if(!strcmp(w[0],"travel")){
            aw_ambient_row_t r;aw_ambient_pkg_t pkg;long row,pa,pb,ha,hb;unsigned char *blob;int from,goal,at,steps=0,xyz[3],kind;
            int tx=atoi(w[3]),ty=atoi(w[4]),tz=atoi(w[5]);float dx,dy;
            assert(n==6);
            row=AW_AmbientFind(&t,strtoul(w[1],NULL,10),strtoul(w[2],NULL,10));
            assert(row>=0);
            AW_AmbientRow(&t,row,&r);
            assert(r.flags&AW_AMBIENT_ROUTES);            /* routes only: its list says what it does */
            AW_AmbientBlobAt(&t,&r,&pa,&pb,&ha,&hb);
            blob=(unsigned char *)malloc((size_t)(pb+hb));assert(blob);
            memcpy(blob,am+pa,(size_t)pb);memcpy(blob+pb,am+ha,(size_t)hb);
            memset(&pkg,0,sizeof(pkg));pkg.blob=blob;pkg.points=r.points;pkg.destinations=r.destinations;
            pkg.record_distance=r.distance;
            AW_AmbientAllow(&pkg,r.distance);               /* as start() does: distance 0, it stands between travels */
            assert(pkg.count==0 && !pkg.manual);
            assert(AW_AmbientTravelInRange(tx,ty,tz));
            from=AW_AmbientTravelPlan(&pkg,0,0,0,tx,ty,tz,&goal);
            assert(from>=0 && goal>=0);
            for(at=from;at!=goal;steps++){at=AW_AmbientHop(&pkg,at,goal);assert(at>=0 && steps<r.points);}
            AW_AmbientPoint(&pkg,goal,xyz,&kind);
            dx=(float)(tx-xyz[0]);dy=(float)(ty-xyz[1]);
            /* the routes end at the target (a grid point of the travel within the walk's arrival distance); the travel
             * ends there when that is strictly within its own arrival (v0.0.76: 32 original units), else its last leg
             * goes straight on to the target */
            assert(dx*dx+dy*dy<=16.0f*16.0f);
            assert(AW_AmbientTravelEnd(AW_AMBIENT_END_ARRIVED,0,dx*dx+dy*dy,AW_AMBIENT_TRAVEL_ARRIVE)==
                   (dx*dx+dy*dy<AW_AMBIENT_TRAVEL_ARRIVE*AW_AMBIENT_TRAVEL_ARRIVE?AW_AMBIENT_END_ARRIVED:AW_AMBIENT_GO_ON));
            free(blob);travels++;
        }else if(!strcmp(w[0],"range")){
            assert(n==5);
            assert(AW_AmbientTravelInRange(atoi(w[1]),atoi(w[2]),atoi(w[3]))==atoi(w[4]));
            ranges++;
        }else if(!strcmp(w[0],"escort")){
            float max=0;
            assert(n==7);
            assert(AW_AmbientEscortStep(atol(w[1]),atol(w[2]),(float)atof(w[3]),(float)atof(w[4]),(float)atof(w[5]),&max)==atoi(w[6]));
            escorts++;
        }else if(!strcmp(w[0],"followdone")){
            assert(n==6);
            assert(AW_AmbientFollowDone(atol(w[1]),atol(w[2]),(float)atof(w[3]),(float)atof(w[4]))==atoi(w[5]));
            follows++;
        }else assert(!"unknown expectation");
    }
    fclose(x);
    assert(lists && entries && nexts && travels && ranges && escorts && follows);
    printf("packages: %ld lists; %d list, %d entry, %d next, %d travel, %d range, %d escort, %d followdone checks\n",
           records,lists,entries,nexts,travels,ranges,escorts,follows);
    free(pk);free(am);
    return 0;
}
