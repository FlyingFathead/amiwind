/* The roads table's reader (engine/aga/src/aw_roadplan_rules.c, WALK-STUCK-NEAREST-ROAD-77) on the tables
 * tests/route_roads_fixture.py writes into the folder given (tests/test_route_road_lut.py): the small table read back
 * junction by junction, join by join and place by place, every damaged, older, newer, short, foreign and missing one
 * refused by its name, and each bigger table given beside it read a frame's step at a time within the frames it may
 * take. */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_roadplan.h"

static char dir[512];
static int failures,checks;

static FILE *open_named(const char *name,long *size){
    char path[640];FILE *f;
    snprintf(path,sizeof(path),"%s/%s",dir,name);
    if(!(f=fopen(path,"rb"))){*size=0;return NULL;}
    fseek(f,0,SEEK_END);*size=ftell(f);fseek(f,0,SEEK_SET);
    return f;
}
static void expect(int ok,const char *name,const char *what){
    checks++;
    if(!ok){printf("FAIL %s: %s\n",name,what);failures++;}
}
static void pair_of(const char *name,aw_vs_file_t *pair){
    long size;FILE *f=open_named(name,&size);
    assert(f);
    expect(AW_VSOpen(f,0,size,pair)==AW_VS_OK,name,"the stretches table opens");
    fclose(f);
}

/* what the reader showed of the places */
typedef struct {
    long count,wrong,chains;
    const aw_vr_load_t *l;
    aw_vr_place_t at[40],last;
    long junction[40],along[40];
} seen_t;
static void seen(void *ctx,long k,const aw_vr_place_t *p,long junction,long along){
    seen_t *s=(seen_t *)ctx;aw_vr_junction_t j;float dx,dy;
    if(k!=s->count || junction<0 || junction>=s->l->t.junctions)s->wrong++;
    else{
        AW_VRJunction(s->l->rows,&s->l->t,junction,&j);
        if(j.place>k || along<0 || (j.units && along>=j.units) || (j.place==k)!=(along==0))s->wrong++;
    }
    if(k && !(s->last.flags&AW_VR_END)){           /* never further from the place before than the way between them */
        dx=p->at[0]-s->last.at[0];dy=p->at[1]-s->last.at[1];
        if(dx*dx+dy*dy>(float)(s->last.units+2*AW_VR_UNIT)*(float)(s->last.units+2*AW_VR_UNIT))s->wrong++;
    }
    if(p->flags&AW_VR_END)s->chains++;
    if(k<40){s->at[k]=*p;s->junction[k]=junction;s->along[k]=along;}
    s->last=*p;s->count++;
}

/* the table NAME, BASE bytes into its file, read to its end: its verdict; *STEPS the frames it took. The block stays
 * L->rows (the caller frees it) */
static int load(const char *name,long base,const aw_vs_file_t *pair,aw_vr_load_t *l,seen_t *s,long bytes,long rows,
                long *steps){
    long size;FILE *f=open_named(name,&size);int why;unsigned char *block;
    *steps=0;
    why=AW_VRLoadBegin(f,base,size-base,pair,l);
    if(s){memset(s,0,sizeof(*s));s->l=l;}
    if(why==AW_VR_OK){
        block=(unsigned char *)malloc((size_t)AW_VRPlanBytes(&l->t));
        assert(block);
        l->rows=block;l->buffer=block+AW_VRPlanBytes(&l->t)-AW_VR_BUFFER;
        do{why=AW_VRLoadStep(f,base,l,bytes,rows,s?seen:NULL,s);(*steps)++;}while(why==AW_VR_MORE);
    }
    if(f)fclose(f);
    return why;
}

/* tests/route_roads_fixture.py PLACES, JUNCTIONS and JOINS */
static void small_checks(const aw_vs_file_t *pair){
    aw_vr_load_t l;aw_vr_junction_t j;seen_t s;long steps,count,cost;int why;
    why=load("good.lut",0,pair,&l,&s,AW_VR_BUFFER,AW_VR_ROWS_FRAME,&steps);
    expect(why==AW_VR_OK,"good",AW_VRWhy(why));
    if(why!=AW_VR_OK){free(l.rows);return;}
    expect(steps==3,"good","a frame to read the rows it holds, one to check them, one for the places");
    expect(l.t.places==36 && l.t.junctions==29 && l.t.joins==16 && l.t.chains==12 && l.t.stretches==21 && l.t.join==256,
           "good","its counts");
    expect(AW_VRRowBytes(&l.t)==29*8+16*4 && AW_VRPlanBytes(&l.t)==29*18+16*4+4092,"good","its rows, and a plan's bytes");
    count=AW_VRJunction(l.rows,&l.t,0,&j);
    expect(!count && !j.place && j.units==1500 && !j.marks,"good","junction 0: no join, on to the crossing");
    count=AW_VRJunction(l.rows,&l.t,1,&j);
    expect(count==1 && j.place==2 && AW_VRJoined(l.rows,&l.t,j.first,&cost)==9 && cost==256,"good","1 crosses 9");
    count=AW_VRJunction(l.rows,&l.t,2,&j);
    expect(count==1 && AW_VRJoined(l.rows,&l.t,j.first,&cost)==5 && cost==456,"good","2 joins 5, 200 away");
    count=AW_VRJunction(l.rows,&l.t,5,&j);
    expect(count==1 && AW_VRJoined(l.rows,&l.t,j.first,&cost)==2 && cost==456,"good","and 5 joins 2");
    AW_VRJunction(l.rows,&l.t,6,&j);
    expect(j.units==400 && j.marks==AW_VR_ALONG,"good","6: the fall goes one way");
    count=AW_VRJunction(l.rows,&l.t,11,&j);
    expect(!count && j.units==1600,"good","11: the bridge joins none");
    count=AW_VRJunction(l.rows,&l.t,28,&j);
    expect(count==1 && !j.units && j.first==15 && AW_VRJoined(l.rows,&l.t,j.first,&cost)==26 && cost==356,"good",
           "the last junction, the last join row");
    expect(s.count==36 && !s.wrong && s.chains==12,"good","every place shown once, on its chain");
    expect(s.at[0].at[0]==20000 && s.at[0].at[1]==20000 && s.at[0].at[2]==76 && s.at[0].units==1000 && !s.at[0].stretch &&
           !s.at[0].sample && !s.at[0].flags,"good","place 0");
    expect(s.junction[1]==0 && s.along[1]==1000 && s.junction[2]==1 && !s.along[2],"good","place 1 lies 1000 past junction 0");
    expect(s.at[7].at[0]==22000 && s.at[7].at[1]==21008 && s.at[7].units==400 && s.at[7].stretch==4 &&
           s.at[7].flags==AW_VR_ONE_WAY,"good","place 7: the fall");
    expect(s.at[13].units==600 && s.junction[13]==11 && s.along[13]==1000 && s.at[13].sample==10,"good",
           "place 13: put in on the bridge");
    expect(s.at[15].stretch==7 && s.at[15].sample==10 && s.at[15].flags==AW_VR_BACK,"good","place 15: walked back");
    expect(s.at[18].at[0]==-59664 && s.at[18].at[1]==90000 && s.at[18].flags==AW_VR_SWIM && s.along[18]==330,"good",
           "place 18: swum, west of 0");
    expect(s.at[27].at[2]==100 && !s.at[27].units && s.at[27].flags==(AW_VR_BACK|AW_VR_END),"good","place 27: a chain's end");
    expect(s.junction[30]==25 && s.along[30]==1600,"good","place 30: a point beside the other road, no junction");
    free(l.rows);
    /* the same table a place and a row at a time, and inside a bigger file */
    why=load("good.lut",0,pair,&l,&s,AW_VR_PLACE,1,&steps);
    expect(why==AW_VR_OK && s.count==36 && !s.wrong,"good","by single places and rows");
    expect(steps==25+29+29+36,"good","its frames then");
    free(l.rows);
    why=load("based.lut",37,pair,&l,NULL,AW_VR_BUFFER,AW_VR_ROWS_FRAME,&steps);
    expect(why==AW_VR_OK,"based","reads at its base, shown to nobody");
    free(l.rows);
}

/* cut short after its header was read: a read that fails, never rows made up */
static void cut_checks(const aw_vs_file_t *pair,long keep,const char *what){
    long size;FILE *f=open_named("good.lut",&size),*g=tmpfile();int ch,why;long i;aw_vr_load_t l;unsigned char *block;
    assert(f && g);
    for(i=0;i<keep && (ch=fgetc(f))!=EOF;i++)fputc(ch,g);
    fclose(f);
    expect(AW_VRLoadBegin(g,0,size,pair,&l)==AW_VR_OK,"cut","its header reads");
    expect(AW_VRLoadStep(g,0,&l,AW_VR_BUFFER,AW_VR_ROWS_FRAME,NULL,NULL)==AW_VR_READ,"cut","no memory given, no step");
    block=(unsigned char *)malloc((size_t)AW_VRPlanBytes(&l.t));
    assert(block);
    l.rows=block;l.buffer=block+AW_VRPlanBytes(&l.t)-AW_VR_BUFFER;
    expect(AW_VRLoadStep(g,0,&l,AW_VR_BUFFER+1,AW_VR_ROWS_FRAME,NULL,NULL)==AW_VR_READ,"cut","more than the buffer holds");
    do why=AW_VRLoadStep(g,0,&l,AW_VR_BUFFER,AW_VR_ROWS_FRAME,NULL,NULL);while(why==AW_VR_MORE);
    expect(why==AW_VR_READ,"cut",what);
    free(block);fclose(g);
}

static const char *const code_names[]={"OK","MISSING","SHORT","NOT_A_TABLE","OLD","NEWER","COUNTS","SIZE","BIG","PAIR",
    "HASH","JUNCTION_BAD","JOIN_BAD","PLACE_BAD","READ"};
static void refusal_checks(const aw_vs_file_t *pair){
    char line[160],name[96],code[32],file[128];FILE *list;long size,steps;aw_vr_load_t l;int why,n=0;
    list=open_named("verdicts.txt",&size);
    assert(list);
    while(fgets(line,sizeof(line),list)){
        if(sscanf(line,"%95s %31s",name,code)!=2)continue;
        snprintf(file,sizeof(file),"%s.lut",name);
        why=load(file,0,pair,&l,NULL,AW_VR_BUFFER,AW_VR_ROWS_FRAME,&steps);
        free(l.rows);
        expect(why>=0 && why<(int)(sizeof(code_names)/sizeof(code_names[0])) && !strcmp(code_names[why],code),name,
               why>=0?code_names[why]:"not read to its end");
        n++;
    }
    fclose(list);
    expect(n>=50,"refusals","every variant read");
    expect(AW_VRLoadBegin(NULL,0,0,pair,&l)==AW_VR_MISSING,"refusals","no file");
    expect(!strcmp(AW_VRWhy(99),"unknown"),"refusals","words for no code");
    for(why=AW_VR_MORE;why<=AW_VR_READ;why++)expect(strcmp(AW_VRWhy(why),"unknown")!=0,"refusals","a code without words");
    {   /* no stretches table beside it: no roads */
        FILE *f=open_named("good.lut",&size);
        expect(AW_VRLoadBegin(f,0,size,NULL,&l)==AW_VR_PAIR,"refusals","no stretches table");
        fclose(f);
    }
}

/* a bigger table read whole, a frame's step at a time */
static void whole_checks(const char *name,const char *pair_name){
    aw_vs_file_t pair;aw_vr_load_t l;seen_t s;long steps,most;int why;
    pair_of(pair_name,&pair);
    why=load(name,0,&pair,&l,&s,AW_VR_BUFFER,AW_VR_ROWS_FRAME,&steps);
    expect(why==AW_VR_OK,name,AW_VRWhy(why));
    if(why!=AW_VR_OK){free(l.rows);return;}
    most=AW_VRRowBytes(&l.t)/AW_VR_BUFFER+1+(2*l.t.junctions+l.t.joins)/AW_VR_ROWS_FRAME+2+l.t.places*AW_VR_PLACE/AW_VR_BUFFER+1;
    printf("%s: %ld places, %ld junctions, %ld join rows, a plan of %ld bytes, read and checked in %ld frames\n",name,
           l.t.places,l.t.junctions,l.t.joins,AW_VRPlanBytes(&l.t),steps);
    expect(steps<=most && steps<=120,name,"the frames it takes");
    expect(AW_VRPlanBytes(&l.t)<=AW_VR_PLAN_MOST,name,"a plan within its most");
    expect(s.count==l.t.places && !s.wrong && s.chains==l.t.chains,name,"every place shown once, on its chain");
    free(l.rows);
}

int main(int argc,char **argv){
    aw_vs_file_t pair;int i;
    if(argc<2){printf("usage: %s FOLDER [TABLE ITS-STRETCHES]...\n",argv[0]);return 2;}
    snprintf(dir,sizeof(dir),"%s",argv[1]);
    pair_of("stretches.lut",&pair);
    small_checks(&pair);
    cut_checks(&pair,100,"its rows do not");
    cut_checks(&pair,40+29*8+16*4+100,"its places do not");
    refusal_checks(&pair);
    for(i=2;i+1<argc;i+=2)whole_checks(argv[i],argv[i+1]);
    if(failures){printf("%d failure(s) of %d checks\n",failures,checks);return 1;}
    printf("roads table: ok, %d checks\n",checks);
    return 0;
}
