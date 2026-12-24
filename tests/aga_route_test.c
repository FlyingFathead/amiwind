/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg route's rules (engine/aga/src/aw_route_rules.c; DBG-INTERACT-ROUTES-73 part 2), host-tested by
 * tests/test_route.py: the points a walk keeps (a straight road, a corner, a ramp), every walked place within the side
 * and height limits of the kept line, a door and a gap between places, the file written and read back, the files
 * refused, the legs a play walks, the limits. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_route_rules.h"

static aw_route_t r,back;
static char text[AW_ROUTE_TEXT],name[AW_ROUTE_NAME],build[AW_ROUTE_BUILD],why[200];
/* the walk, frame by frame: every place it passed (for the limits below) */
static float walked[8192][3];static int walked_n;

static void step_to(const float to[3],float per_frame){
    float at[3],d[3],len;int k,n;
    const float *from=walked_n?walked[walked_n-1]:to;
    d[0]=to[0]-from[0];d[1]=to[1]-from[1];d[2]=to[2]-from[2];
    len=sqrtf(d[0]*d[0]+d[1]*d[1]);
    n=(int)(len/per_frame);if(n<1)n=1;
    for(k=1;k<=n;k++){
        at[0]=from[0]+d[0]*k/n;at[1]=from[1]+d[1]*k/n;at[2]=from[2]+d[2]*k/n;
        assert(walked_n<8192);
        memcpy(walked[walked_n++],at,sizeof(at));
        AW_DbgRouteSample(&r,at,90);
    }
}
static void start(int world,const char *map,float x,float y,float z){
    float at[3];at[0]=x;at[1]=y;at[2]=z;
    AW_DbgRouteClear(&r);walked_n=0;
    memcpy(walked[walked_n++],at,sizeof(at));
    assert(AW_DbgRouteBegin(&r,world,map,"map test, Interior, local 0 0 0",at,0));
}
/* the farthest any walked place lies beside the kept line (level) and above or below it (height), over segment SEG */
static void worst(int seg,float *side,float *rise){
    int i,k;const aw_route_seg_t *s=&r.seg[seg];
    *side=0;*rise=0;
    for(i=0;i<walked_n;i++){
        float best=1e9f,best_dz=1e9f;
        for(k=s->first;k+1<s->first+s->count;k++){
            const float *a=r.at[k],*b=r.at[k+1];
            float dx=b[0]-a[0],dy=b[1]-a[1],l2=dx*dx+dy*dy,t=0,x,y,z,dd;
            if(l2>0){t=((walked[i][0]-a[0])*dx+(walked[i][1]-a[1])*dy)/l2;if(t<0)t=0;if(t>1)t=1;}
            x=a[0]+t*dx;y=a[1]+t*dy;z=a[2]+t*(b[2]-a[2]);
            dd=sqrtf((walked[i][0]-x)*(walked[i][0]-x)+(walked[i][1]-y)*(walked[i][1]-y));
            if(dd<best){best=dd;best_dz=fabsf(walked[i][2]-z);}
        }
        if(best>*side)*side=best;
        if(best_dz>*rise)*rise=best_dz;
    }
}
static int near(const float *a,float x,float y,float z,float within){
    return fabsf(a[0]-x)<=within && fabsf(a[1]-y)<=within && fabsf(a[2]-z)<=within;
}

static void names(void){
    assert(AW_DbgRouteNameOk("seyda-census_1") && AW_DbgRouteNameOk("a") && AW_DbgRouteNameOk("A123456789012345678901234567890"));
    assert(!AW_DbgRouteNameOk("") && !AW_DbgRouteNameOk(NULL) && !AW_DbgRouteNameOk("A1234567890123456789012345678901"));
    assert(!AW_DbgRouteNameOk("two words") && !AW_DbgRouteNameOk("../up") && !AW_DbgRouteNameOk("a.route"));
}
static void numbers(void){
    char b[24];
    AW_DbgRouteNumber(b,sizeof(b),-71280.46f);assert(!strcmp(b,"-71280.5"));
    AW_DbgRouteNumber(b,sizeof(b),-0.04f);assert(!strcmp(b,"0.0"));
    AW_DbgRouteNumber(b,sizeof(b),12.26f);assert(!strcmp(b,"12.3"));
    AW_DbgRouteNumber(b,sizeof(b),199999.9f);assert(!strcmp(b,"199999.9"));
}
static void straight(void){
    float to[3]={1000,0,64},side,rise;
    start(0,"gym",0,0,64);
    step_to(to,6);
    AW_DbgRouteEndSegment(&r);
    /* the first point, one each AW_ROUTE_SPAN at most, the last: never one a sample */
    assert(r.points>=3 && r.points<=4);
    assert(near(r.at[0],0,0,64,0.01f) && near(r.at[r.points-1],1000,0,64,0.01f));
    worst(0,&side,&rise);
    assert(side<0.01f && rise<0.01f);
}
static void corner(void){
    float a[3]={400,0,64},b[3]={400,400,64},side,rise;int i,found=0;
    start(0,"gym",0,0,64);
    step_to(a,6);step_to(b,6);
    AW_DbgRouteEndSegment(&r);
    for(i=0;i<r.points;i++)if(near(r.at[i],400,0,64,AW_ROUTE_SAMPLE+6))found=1;
    assert(found);            /* the corner is kept, within a sample of it */
    assert(r.points<=5);
    worst(0,&side,&rise);
    assert(side<=AW_ROUTE_SIDE+AW_ROUTE_SAMPLE);
}
static void ramp(void){
    float a[3]={200,0,0},b[3]={300,0,128},c[3]={600,0,128},side,rise;int i,low=0,high=0;
    start(0,"gym",0,0,0);
    step_to(a,6);step_to(b,6);step_to(c,6);
    AW_DbgRouteEndSegment(&r);
    for(i=0;i<r.points;i++){
        if(near(r.at[i],200,0,0,AW_ROUTE_SAMPLE+8))low=1;
        if(near(r.at[i],300,0,128,AW_ROUTE_SAMPLE+12))high=1;
    }
    assert(low && high);      /* the foot and the top of the stair are points: a straight line would cut through it */
    worst(0,&side,&rise);
    assert(rise<=AW_ROUTE_RISE+AW_ROUTE_SAMPLE && side<0.01f);
}
static void doors_and_file(void){
    float a[3]={-11441,-71280,258},b[3]={-11300,-71100,262},in[3]={12,-40.5f,64},in2[3]={-200,-40.5f,64};
    float out[3]={-11420,-71270,258};int i,n;
    AW_DbgRouteClear(&r);walked_n=0;
    memcpy(walked[walked_n++],a,sizeof(a));
    assert(AW_DbgRouteBegin(&r,1,"seyda","map seyda, Exterior, cell -2,-9 (Bitter Coast Region)",a,45));
    step_to(b,6);
    assert(AW_DbgRouteLeave(&r,1,119659,0,"seyda_census","map seyda_census, Interior",in,180));
    walked_n=0;memcpy(walked[walked_n++],in,sizeof(in));
    step_to(in2,6);
    assert(AW_DbgRouteLeave(&r,2,0,1,"seyda","map seyda, Exterior",out,0));
    AW_DbgRouteEndSegment(&r);
    assert(r.segs==3 && AW_DbgRouteDoors(&r)==1);
    assert(r.seg[0].world && r.seg[0].left==1 && r.seg[0].door==119659UL);
    assert(!r.seg[1].world && !strcmp(r.seg[1].map,"seyda_census") && r.seg[1].left==2);
    assert(r.seg[2].world && !r.seg[2].left && r.seg[2].count==1);
    /* the spot before the door is the first segment's last point */
    assert(near(r.at[r.seg[0].first+r.seg[0].count-1],b[0],b[1],b[2],0.01f));
    n=AW_DbgRouteText(&r,"seyda-census",  "0.0.76-dev2",text,sizeof(text));
    assert(n>0 && (int)strlen(text)==n);
    assert(!strncmp(text,"aw-route 1\nname seyda-census\nbuild 0.0.76-dev2\n",47));
    assert(strstr(text,"\nseg world\nat map seyda, Exterior, cell -2,-9 (Bitter Coast Region)\np -11441.0 -71280.0 258.0 f 45 cell -2,-9\n"));
    assert(strstr(text,"\ndoor 119659\nseg room seyda_census\n") && strstr(text,"\ngap\nseg world\n"));
    assert(strstr(text,"\np 12.0 -40.5 64.0 f 180\n"));
    assert(strstr(text,"points 3 segments 1 doors\n"));
    /* read back: the same route */
    assert(AW_DbgRouteParse(text,&back,name,build,why,sizeof(why)));
    assert(!strcmp(name,"seyda-census") && !strcmp(build,"0.0.76-dev2"));
    assert(back.points==r.points && back.segs==r.segs && AW_DbgRouteDoors(&back)==1);
    for(i=0;i<r.points;i++){
        assert(fabsf(back.at[i][0]-r.at[i][0])<0.051f && fabsf(back.at[i][1]-r.at[i][1])<0.051f &&
               fabsf(back.at[i][2]-r.at[i][2])<0.051f && back.facing[i]==r.facing[i]);
    }
    for(i=0;i<r.segs;i++){
        assert(back.seg[i].world==r.seg[i].world && !strcmp(back.seg[i].map,r.seg[i].map) &&
               back.seg[i].first==r.seg[i].first && back.seg[i].count==r.seg[i].count &&
               back.seg[i].left==r.seg[i].left && back.seg[i].door==r.seg[i].door && !strcmp(back.seg[i].at,r.seg[i].at));
    }
    /* written again from what was read: the same text */
    {
        static char again[AW_ROUTE_TEXT];
        assert(AW_DbgRouteText(&back,name,build,again,sizeof(again))==n && !strcmp(again,text));
    }
    /* too small a buffer, no name, no point: nothing written */
    assert(AW_DbgRouteText(&r,"seyda-census","x",text,64)==-1);
    assert(AW_DbgRouteText(&r,"two words","x",text,sizeof(text))==-1);
    AW_DbgRouteClear(&back);assert(AW_DbgRouteText(&back,"empty","x",text,sizeof(text))==-1);
}
static int refused(const char *file,const char *because){
    int ok=AW_DbgRouteParse(file,&back,name,build,why,sizeof(why));
    if(ok)return 0;
    if(because && !strstr(why,because)){printf("refused for another reason: %s\n",why);return 0;}
    return 1;
}
static void refusals(void){
    const char *head="aw-route 1\nname r1\nbuild b\n";
    char f[1024];
    assert(refused("aw-route 2\nname r1\n","not a route"));
    snprintf(f,sizeof(f),"%sseg room gym\np 1.0 2.0 3.0 f 0\n",head);assert(refused(f,"no end line"));
    snprintf(f,sizeof(f),"%sseg room gym\np 1.0 2.0 3.0 f 0\nend 2 points 1 segments 0 doors\n",head);
    assert(refused(f,"counts"));
    snprintf(f,sizeof(f),"%sp 1.0 2.0 3.0 f 0\nend 1 points 0 segments 0 doors\n",head);assert(refused(f,"outside a segment"));
    snprintf(f,sizeof(f),"%sseg room gym\ndoor 5\n",head);assert(refused(f,"after a segment's points"));
    snprintf(f,sizeof(f),"%sseg room gym\np 1.0 2.0 3.0 f 0 cell 0,0\nend 1 points 1 segments 0 doors\n",head);
    assert(refused(f,"only a world point"));
    snprintf(f,sizeof(f),"%sseg room gym\np 1.0 2.0 f 0\nend 1 points 1 segments 0 doors\n",head);assert(refused(f,"p X Y Z"));
    snprintf(f,sizeof(f),"%sseg room gym\np 1.0 2.0 3.0 f 360\nend 1 points 1 segments 0 doors\n",head);assert(refused(f,"p X Y Z"));
    snprintf(f,sizeof(f),"%sseg room gym\np 1.0 2.0 3.0 f 0\nseg room b\np 1.0 2.0 3.0 f 0\nend 2 points 2 segments 0 doors\n",
             head);
    assert(refused(f,"how the one before it was left"));
    snprintf(f,sizeof(f),"%sseg room gym\np 1.0 2.0 3.0 f 0\ndoor 7\nend 1 points 1 segments 1 doors\n",head);
    assert(refused(f,"lead nowhere"));
    snprintf(f,sizeof(f),"%sseg room gym\np 1.0 2.0 3.0 f 0\nend 1 points 1 segments 0 doors\nmore\n",head);
    assert(refused(f,"after the end"));
    snprintf(f,sizeof(f),"aw-route 1\nbuild b\nseg room gym\np 1.0 2.0 3.0 f 0\nend 1 points 1 segments 0 doors\n");
    assert(refused(f,"no name"));
    snprintf(f,sizeof(f),"aw-route 1\nname a b\nseg room gym\np 1.0 2.0 3.0 f 0\nend 1 points 1 segments 0 doors\n");
    assert(refused(f,"a name"));
    snprintf(f,sizeof(f),"%sseg room gym\np 1e5 2.0 3.0 f 0\nend 1 points 1 segments 0 doors\n",head);assert(refused(f,"p X Y Z"));
    snprintf(f,sizeof(f),"%sseg room gym\nwhat\n",head);assert(refused(f,"not a line of a route"));
    /* a whole one, with Windows line ends, is read */
    snprintf(f,sizeof(f),"aw-route 1\r\nname r1\r\nbuild b\r\nseg room gym\r\np 1.0 -2.5 3.0 f 7\r\nend 1 points 1 segments 0 doors\r\n");
    assert(AW_DbgRouteParse(f,&back,name,build,why,sizeof(why)) && back.points==1 && fabsf(back.at[0][1]+2.5f)<0.001f);
}
static void legs(void){
    float at[3];int i,n;char line[700],*p;
    AW_DbgRouteClear(&r);
    at[0]=0;at[1]=0;at[2]=17;
    assert(AW_DbgRouteBegin(&r,0,"gym",NULL,at,0));
    for(i=1;i<40;i++){
        /* a zigzag keeps every corner */
        at[0]=(float)(i*40);at[1]=(i&1)?-101234.5f:-101184.5f;at[2]=17;
        r.at[r.points][0]=at[0];r.at[r.points][1]=at[1];r.at[r.points][2]=at[2];r.points++;r.seg[0].count++;
    }
    assert(AW_DbgRouteLegs(&r,0)==3 && !AW_DbgRouteLegs(&r,1));
    assert(AW_DbgRouteLegLine(&r,0,0,0,1,line,sizeof(line)));
    assert(!strncmp(line,"aw_goto route walk path 0.0 0.0 17.0 40.0 -101234.5 17.0 ",57));
    for(n=0,p=line;(p=strchr(p,' '))!=NULL;p++)n++;
    assert(n==3+3*AW_ROUTE_LEG);          /* aw_goto, route, walk, path, then 16 points */
    assert(AW_DbgRouteLegLine(&r,0,2,1,0,line,sizeof(line)) && !strncmp(line,"aw_goto route run 1280.0 ",25));
    for(n=0,p=line;(p=strchr(p,' '))!=NULL;p++)n++;
    assert(n==2+3*8);
    assert(!AW_DbgRouteLegLine(&r,0,3,0,0,line,sizeof(line)));
    assert(!AW_DbgRouteLegLine(&r,0,0,0,0,line,40));   /* too short a line: refused, never cut */
}
static void limits(void){
    float at[3];int i;
    AW_DbgRouteClear(&r);
    at[0]=0;at[1]=0;at[2]=0;
    assert(AW_DbgRouteBegin(&r,0,"gym",NULL,at,0));
    for(i=1;i<4000 && !r.full;i++){
        at[0]=(float)(i*30);at[1]=(i&1)?0:200;   /* each step a turn: each sample a point */
        AW_DbgRouteSample(&r,at,0);
    }
    assert(r.full && r.points==AW_ROUTE_POINTS);
    assert(!AW_DbgRouteSample(&r,at,0) && r.points==AW_ROUTE_POINTS);
    AW_DbgRouteClear(&r);
    at[0]=0;
    for(i=0;i<AW_ROUTE_SEGS;i++)assert(i?AW_DbgRouteLeave(&r,2,0,0,"gym",NULL,at,0):AW_DbgRouteBegin(&r,0,"gym",NULL,at,0));
    assert(!AW_DbgRouteLeave(&r,2,0,0,"gym",NULL,at,0) && r.full && r.segs==AW_ROUTE_SEGS);
    /* a facing out of the circle is brought into it */
    AW_DbgRouteClear(&r);assert(AW_DbgRouteBegin(&r,0,"gym",NULL,at,-90) && r.facing[0]==270);
}
int main(void){
    names();
    numbers();
    straight();
    corner();
    ramp();
    doors_and_file();
    refusals();
    legs();
    limits();
    puts("aga_route_test: ok");
    return 0;
}
