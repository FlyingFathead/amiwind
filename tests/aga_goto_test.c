/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_interact_rules.c alone (DBG-INTERACT-ROUTES-73, DBGSCRIPT-GOTO-NPC-INTERACT-73): the words of dbg goto and dbg
 * interact; a reference found in the id table across its blocks, in either form; the point a person or creature is
 * faced at (the upper chest, three quarters of its height) and an object (its middle); the view's angles to it; the
 * straight walk's verdicts (arrived only with a clear line, stalled, too long); where the player may stand to use it
 * (INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74: a low target in reach without a walk, never over it, a step back when the
 * view would tilt past its limit, none on a level too far above or below); the aim points over a measured box
 * (LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74); and what a use changed, in the order it is told, with the changes that end the
 * watch at once. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_listbox.h"
#include "aw_interact.h"

static int near(float a,float b,float e){return fabs(a-b)<=e;}

/* ---- the words ---- */
static int parse(const char *line,aw_ix_args_t *a){
    static char text[256];char *words[16];int n=0;char *w;
    snprintf(text,sizeof(text),"%s",line);
    for(w=strtok(text," ");w && n<16;w=strtok(NULL," "))words[n++]=w;
    return AW_InteractArgs(n,words,a);
}
static void words_checks(void){
    aw_ix_args_t a;char *one[1];static char quoted[]="caius cosades";
    assert(parse("fargoth",&a) && a.verb==AW_IX_GO && !strcmp(a.id,"fargoth") && !a.copy && !a.reference &&
           a.how==AW_IX_WALK);
    /* an id of several words, its placement and the way */
    assert(parse("Caius Cosades 2 run",&a) && !strcmp(a.id,"Caius Cosades") && a.copy==2 && a.how==AW_IX_RUN);
    assert(parse("imperial guard AUTO",&a) && !strcmp(a.id,"imperial guard") && !a.copy && a.how==AW_IX_AUTO);
    assert(parse("barrel_01 tp",&a) && a.how==AW_IX_TP && !strcmp(AW_InteractHowName(a.how),"tp"));
    /* a quoted id is one word */
    one[0]=quoted;assert(AW_InteractArgs(1,one,&a) && !strcmp(a.id,"caius cosades"));
    /* a reference, in either form, with or without the way */
    assert(parse("ref 7004",&a) && a.reference==7004 && !a.id[0] && a.how==AW_IX_WALK);
    assert(parse("REF 4194311 walk",&a) && a.reference==4194311ul && a.how==AW_IX_WALK);
    assert(parse("ref 4294967295",&a) && a.reference==4294967295ul);
    /* stop and status */
    assert(parse("stop",&a) && a.verb==AW_IX_STOP);
    assert(parse("Status",&a) && a.verb==AW_IX_STATUS);
    /* path (DBG-PATHFIND-73): beside the way, before or after it, once; never with tp (a teleport walks no route) */
    assert(parse("fargoth",&a) && !a.path);
    assert(parse("fargoth path",&a) && a.path && a.how==AW_IX_WALK && !strcmp(a.id,"fargoth") && !a.copy);
    assert(parse("Caius Cosades 2 run path",&a) && a.path && a.how==AW_IX_RUN && a.copy==2 &&
           !strcmp(a.id,"Caius Cosades"));
    assert(parse("dralosa athren PATH auto",&a) && a.path && a.how==AW_IX_AUTO && !strcmp(a.id,"dralosa athren"));
    assert(parse("ref 1529166 path",&a) && a.path && a.reference==1529166ul && a.how==AW_IX_WALK);
    assert(!parse("fargoth path tp",&a) && !parse("fargoth tp path",&a) && !parse("ref 7004 tp path",&a));
    assert(!parse("fargoth path path",&a) && !parse("fargoth run walk",&a) && !parse("fargoth path run walk",&a));
    assert(!parse("path",&a) && !parse("fargoth path 2",&a));
    /* refused: nothing, ref without its number, ref 0, a number too long, a copy with a reference, placement 0, two
     * numbers, two ways, a word after the way */
    assert(!AW_InteractArgs(0,one,&a));
    assert(!parse("ref",&a) && !parse("ref 0",&a) && !parse("ref 42949672951",&a) && !parse("ref x",&a));
    assert(!parse("ref 7004 2",&a));
    assert(!parse("fargoth 0",&a) && !parse("fargoth 2 3",&a) && !parse("fargoth run walk",&a));
    assert(!parse("fargoth run now",&a));
    assert(!parse("run",&a));                                     /* a way with no target */
    assert(!parse("aaaaaaaaaaaaaaaa bbbbbbbbbbbbbbbb cccccccccccccccc dddddddddddddddd",&a));   /* longer than an id */
    assert(!AW_InteractArgs(1,one,NULL));
}

/* ---- the reference ---- */
static void put32(unsigned char *p,unsigned long u){p[0]=(unsigned char)(u>>24);p[1]=(unsigned char)(u>>16);p[2]=(unsigned char)(u>>8);p[3]=(unsigned char)u;}
/* an id table (tools/tp_places_lut.py id_table) with more placements than one read block: barrel_01, fargoth, 37
 * imperial guards, mudcrab; the references 7001 up, the last guard's in the expansion form */
#define GUARDS 37
#define PLACES (3+GUARDS)
static unsigned char table[AW_TPI_HEADER+4*AW_TPI_ID_ROW+2*AW_TPI_MAP_ROW+PLACES*AW_TPI_PLACE_ROW];
static unsigned long ref_of(int i){return i==2+GUARDS-1?(2ul<<22)|77ul:7001ul+(unsigned long)i;}
static void make_table(void){
    static const char *const ids[4]={"barrel_01","fargoth","imperial guard","mudcrab"};
    static const int counts[4]={1,1,GUARDS,1};
    unsigned char *at=table+AW_TPI_HEADER;int i,first=0;
    memset(table,0,sizeof(table));memcpy(table,"AWTI\0\1\0\0",8);
    put32(table+8,4);put32(table+12,PLACES);put32(table+16,2);
    for(i=0;i<4;i++,at+=AW_TPI_ID_ROW){strcpy((char *)at,ids[i]);put32(at+AW_TP_ID,(unsigned long)first);
                                       put32(at+AW_TP_ID+4,(unsigned long)counts[i]);first+=counts[i];}
    strcpy((char *)at+AW_TPI_MAP_ROW,"bmcaius");at+=2*AW_TPI_MAP_ROW;
    for(i=0;i<PLACES;i++,at+=AW_TPI_PLACE_ROW){
        at[1]=(unsigned char)(i>=2 && i<4);at[2]=(unsigned char)(i==1 || (i>=2 && i<2+GUARDS)?AW_TPI_PERSON:AW_TPI_ITEM);
        put32(at+4,(unsigned long)(i*10));put32(at+16,ref_of(i));
    }
    assert(at==table+sizeof(table));
}
static void reference_checks(void){
    FILE *f=tmpfile();char id[AW_TP_ID];long first,count,n;
    /* the two forms of an expansion's reference; a base game number is both */
    assert(AW_InteractRefOther(7004)==7004);
    assert(AW_InteractRefOther((1ul<<20)|5)==((1ul<<22)|5) && AW_InteractRefOther((1ul<<22)|5)==((1ul<<20)|5));
    assert(AW_InteractRefOther((2ul<<22)|77)==((2ul<<20)|77) && AW_InteractRefOther((2ul<<20)|77)==((2ul<<22)|77));
    assert(!AW_InteractRefOther(0));
    make_table();
    assert(f);fwrite(table,1,sizeof(table),f);
    /* the first block, an id with one placement */
    n=AW_InteractRefFind(f,0,sizeof(table),7002,id,&first,&count);
    assert(n==1 && !strcmp(id,"fargoth") && first==1 && count==1);
    /* past the first block of AW_IX_SCAN rows: the 36th guard, placement 37 (copy 36 of 37) */
    assert(PLACES>AW_IX_SCAN);
    n=AW_InteractRefFind(f,0,sizeof(table),7001ul+37,id,&first,&count);
    assert(n==37 && !strcmp(id,"imperial guard") && first==2 && count==GUARDS && n-first+1==36);
    /* the last guard as the table writes it, found in that form only (the command tries the other form after) */
    assert(AW_InteractRefFind(f,0,sizeof(table),(2ul<<22)|77,id,&first,&count)==2+GUARDS-1);
    assert(AW_InteractRefFind(f,0,sizeof(table),(2ul<<20)|77,id,&first,&count)==-1);
    assert(AW_InteractRefFind(f,0,sizeof(table),AW_InteractRefOther((2ul<<20)|77),id,NULL,NULL)==2+GUARDS-1);
    /* the last row */
    n=AW_InteractRefFind(f,0,sizeof(table),ref_of(PLACES-1),id,&first,&count);
    assert(n==PLACES-1 && !strcmp(id,"mudcrab") && first==PLACES-1 && count==1);
    /* none, 0, a table whose sizes do not add up */
    assert(AW_InteractRefFind(f,0,sizeof(table),999999,id,&first,&count)==-1 && !id[0] && !count);
    assert(AW_InteractRefFind(f,0,sizeof(table),0,id,&first,&count)==-1);
    assert(AW_InteractRefFind(f,0,sizeof(table)-1,7002,id,&first,&count)==-1);
    fclose(f);
}

/* ---- facing it ---- */
static void facing_checks(void){
    float o[3]={100,200,10},at[3],eye[3]={0,0,40},yaw,pitch,d;
    /* a person 0..66 above his feet: three quarters of it, 49.5 (his head in the frame); an object: its middle */
    AW_InteractAimPoint(o,0,66,1,at);assert(at[0]==100 && at[1]==200 && near(at[2],10+49.5f,.001f));
    AW_InteractAimPoint(o,-24,32,1,at);assert(near(at[2],10-24+56*.75f,.001f));
    AW_InteractAimPoint(o,-10,10,0,at);assert(near(at[2],10,.001f));
    /* no box (under one unit high): the residents' standing box */
    AW_InteractAimPoint(o,0,0,1,at);assert(near(at[2],10+33.25f*.75f,.001f));
    AW_InteractAimPoint(o,5,5.5f,0,at);assert(near(at[2],10+33.25f*.5f,.001f));
    /* the view: east 0, north 90, west 180, south 270; down is a positive pitch */
    at[0]=100;at[1]=0;at[2]=40;yaw=7;d=AW_InteractView(eye,at,&yaw,&pitch);
    assert(near(yaw,0,.01f) && near(pitch,0,.01f) && near(d,100,.01f));
    at[0]=0;at[1]=100;AW_InteractView(eye,at,&yaw,&pitch);assert(near(yaw,90,.01f));
    at[0]=-100;at[1]=0;AW_InteractView(eye,at,&yaw,&pitch);assert(near(yaw,180,.01f));
    at[0]=0;at[1]=-100;AW_InteractView(eye,at,&yaw,&pitch);assert(near(yaw,270,.01f) && yaw<360);
    at[0]=100;at[1]=0;at[2]=0;d=AW_InteractView(eye,at,&yaw,&pitch);
    assert(near(pitch,(float)(atan2(40,100)*180/3.14159265358979),.01f) && pitch>0 && near(d,(float)sqrt(100*100+40*40),.01f));
    at[2]=80;AW_InteractView(eye,at,&yaw,&pitch);assert(pitch<0);
    /* straight below: the yaw as it was, the pitch within the view's range */
    at[0]=0;at[1]=0;at[2]=-100;yaw=123;AW_InteractView(eye,at,&yaw,&pitch);assert(yaw==123 && pitch==80);
    at[2]=200;AW_InteractView(eye,at,&yaw,&pitch);assert(yaw==123 && pitch==-70);
}

/* ---- the straight walk ---- */
static void walk_checks(void){
    aw_ix_walk_t w;double t=10;
    AW_InteractWalkStart(&w,t);
    assert(AW_InteractWalkJudge(&w,300,48,1,t)==AW_IX_GOING);
    /* getting nearer: going, however long, until within the stop with a clear line */
    for(t=10.1;t<14;t+=.1)assert(AW_InteractWalkJudge(&w,(float)(300-(t-10)*60),48,1,t)==AW_IX_GOING);
    assert(AW_InteractWalkJudge(&w,47,48,0,t)==AW_IX_GOING);     /* close, but the line is blocked */
    assert(AW_InteractWalkJudge(&w,48,48,1,t)==AW_IX_ARRIVED);   /* at the stop: arrived */
    /* stalled: no 8 units nearer for a second and a half; a gain of 8 resets it, smaller ones do not */
    AW_InteractWalkStart(&w,0);
    assert(AW_InteractWalkJudge(&w,200,48,1,0)==AW_IX_GOING);
    assert(AW_InteractWalkJudge(&w,195,48,1,1.0)==AW_IX_GOING);
    assert(AW_InteractWalkJudge(&w,193,48,1,1.49)==AW_IX_GOING);
    assert(AW_InteractWalkJudge(&w,193,48,1,1.5)==AW_IX_STALLED);
    AW_InteractWalkStart(&w,0);
    assert(AW_InteractWalkJudge(&w,200,48,1,0)==AW_IX_GOING);
    assert(AW_InteractWalkJudge(&w,191,48,1,1.4)==AW_IX_GOING);  /* 9 nearer: a gain */
    assert(AW_InteractWalkJudge(&w,190,48,1,2.0)==AW_IX_GOING);
    assert(AW_InteractWalkJudge(&w,190,48,1,2.8)==AW_IX_GOING);
    assert(AW_InteractWalkJudge(&w,190,48,1,3.0)==AW_IX_STALLED);
    /* too long: 90 s of walking, even when still getting nearer */
    AW_InteractWalkStart(&w,0);
    for(t=0;t<89.9;t+=1)assert(AW_InteractWalkJudge(&w,(float)(10000-t*10),48,1,t)==AW_IX_GOING);
    assert(AW_InteractWalkJudge(&w,1000,48,1,90)==AW_IX_TOO_LONG);
}

/* ---- where the player may stand to use it (INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74) ---- */
/* the verdict from an eye at EYE for an aim point AT of half width HALF, asked as aw_interact.c stand_now asks it */
static int stand_at(const float eye[3],const float at[3],float half,float reach,float stop){
    float x=at[0]-eye[0],y=at[1]-eye[1];
    return AW_InteractStand((float)sqrt(x*x+y*y),half,at[2]-eye[2],reach,stop);
}
/* an object's use reach (the original's activation distance, 192 units of the original: 48) and the walk's stop (16
 * less, AW_ActivateDistance()-16); a person's or creature's talk reach and stop */
#define THING_REACH 48.0f
#define THING_STOP 32.0f
#define TALK_REACH 72.0f
#define TALK_STOP 48.0f
static void stand_checks(void){
    /* The Seyda Neen lighthouse (map lighthouse, Interior, base game, room 772): the Unarmored skill book
     * (bookskill_unarmored1, reference 483473) on the floor under the bench, its placed point local 44.55 44.62 -40.35;
     * the player as dbg tp id set him there, HUD local 30 59 -24 facing SE 135 P:57, his eye 32 over the floor (-8.94),
     * the book 37.5 from it. The run that failed: the walk started from there, climbed the bench and stood over the
     * book (HUD local 44 44 -16 facing E 088 P:80, the eye 0), the crosshair past it. */
    static const float book[3]={44.55f,44.62f,-40.35f},tp_eye[3]={30.5f,59.5f,-8.94f},bench_eye[3]={44.0f,44.5f,0.0f};
    float eye[3],at[3],yaw=0,pitch;aw_ix_walk_t w;
    /* from where dbg tp id set him: good (no walk), the view 57 degrees down */
    assert(stand_at(tp_eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    AW_InteractView(tp_eye,book,&yaw,&pitch);assert(pitch>50 && pitch<60);
    /* the old verdict, the eye's distance against the stop, walked on from there (37.5 past 32): within 32 of an eye 31.4
     * over the book is within 6 of it on the level, over it, the view clamped at 80 */
    AW_InteractWalkStart(&w,0);
    assert(AW_TpReach(tp_eye,book,0)>32 && AW_InteractWalkJudge(&w,AW_TpReach(tp_eye,book,0),THING_STOP,1,0)==AW_IX_GOING);
    eye[0]=book[0]-5;eye[1]=book[1];eye[2]=tp_eye[2];
    AW_InteractWalkStart(&w,0);assert(AW_InteractWalkJudge(&w,AW_TpReach(eye,book,0),THING_STOP,1,0)==AW_IX_ARRIVED);
    AW_InteractView(eye,book,&yaw,&pitch);assert(pitch==80);
    /* there the new verdict steps back, and on the bench (the eye 40.35 over the book, past the reach less the margin)
     * no place on that level is good: never arrived over it, the top-down aim */
    assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_BACK);
    assert(stand_at(bench_eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_OUT);
    /* walking to it on the floor: nearer while past the level distance the reach less the margin allows (24.8 from an
     * eye 31.4 over it), good from there in to where the view tilts 70 degrees down (11.4), a step back nearer still */
    eye[2]=tp_eye[2];eye[1]=book[1];
    eye[0]=book[0]-30;assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_NEARER);
    eye[0]=book[0]-25.5f;assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_NEARER);
    eye[0]=book[0]-24.0f;assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    eye[0]=book[0]-12.0f;assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    AW_InteractView(eye,book,&yaw,&pitch);assert(pitch<=AW_IX_TILT_DOWN);
    eye[0]=book[0]-11.0f;assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_BACK);
    eye[0]=book[0];assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_BACK);   /* straight over it */
    /* its measured box (the focus box, half width 6.9): the level distance counts from its side */
    eye[0]=book[0]-31.0f;assert(stand_at(eye,book,6.9f,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    eye[0]=book[0]-32.0f;assert(stand_at(eye,book,6.9f,THING_REACH,THING_STOP)==AW_IX_STAND_NEARER);
    /* Balmora, Meldor: Armorer (map bmmeldor): the bar's flap (Active_De_Bar_Door 2 of 11, reference 41661), its
     * measured middle local 38 72 17, half width 23.9; dbg tp id set the player at HUD local 70 104 33 facing SW 225
     * P:35, the flap 38.5 from the eye: good, no walk. The run walked 56 units over it to local 37 72 34 facing NE 044
     * P:80: there a step back */
    {static const float flap[3]={38,72,17},flap_tp[3]={70,104,49},flap_over[3]={37,72,50};
     assert(fabs(AW_TpReach(flap_tp,flap,23.9f)-38.5f)<.5f);
     assert(stand_at(flap_tp,flap,23.9f,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
     assert(stand_at(flap_over,flap,23.9f,THING_REACH,THING_STOP)==AW_IX_STAND_BACK);}
    /* at eye height nothing changed: good within the stop of its box (the old verdict's distance), nearer past it */
    at[0]=100;at[1]=0;at[2]=0;eye[0]=eye[1]=eye[2]=0;
    eye[0]=100-32;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    eye[0]=100-33;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_NEARER);
    eye[0]=100-42;assert(stand_at(eye,at,10,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    eye[0]=100;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);       /* inside it: no tilt */
    eye[0]=100-48;assert(stand_at(eye,at,0,TALK_REACH,TALK_STOP)==AW_IX_STAND_OK);     /* a person's stop */
    eye[0]=100-49;assert(stand_at(eye,at,0,TALK_REACH,TALK_STOP)==AW_IX_STAND_NEARER);
    /* above the eye (a high shelf, 30 up): good between 17.3 (60 degrees up) and 26.5 on the level */
    at[2]=30;
    eye[0]=100-20;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    eye[0]=100-16;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_BACK);
    eye[0]=100-28;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_NEARER);
    /* far below (a lower floor, 45 down): no good place on this level; nearer until the view would tilt past 70,
     * then not usable from here, never walked onto */
    at[2]=-45;
    eye[0]=100-30;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_NEARER);
    eye[0]=100-16;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_OUT);
    eye[0]=100;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_OUT);
    /* a bad distance reads as none */
    assert(AW_InteractStand(-1,-1,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
}

/* ---- the aim points over a measured box (LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74) ---- */
static int at_point(const float *p,float x,float y,float z){return near(p[0],x,.01f) && near(p[1],y,.01f) && near(p[2],z,.01f);}
static void aim_try_checks(void){
    /* the skill book's focus box (its model's box with the focus margin of 1) seen from where dbg tp id set the player:
     * the x side faces him most (9.3 out of the box against 7.9 on y) */
    static const float lo[3]={39.84f,37.68f,-42.1f},hi[3]={49.07f,51.56f,-38.6f},eye[3]={30.5f,59.5f,-8.94f};
    float p[3],mx=(39.84f+49.07f)/2,my=(37.68f+51.56f)/2,mz=(-42.1f-38.6f)/2;int k;
    assert(AW_InteractAimTry(lo,hi,eye,0,p) && at_point(p,mx,my,mz));                         /* the middle */
    assert(AW_InteractAimTry(lo,hi,eye,1,p) && at_point(p,39.84f+1.5f,my,mz));                /* the side facing him */
    assert(AW_InteractAimTry(lo,hi,eye,2,p) && at_point(p,39.84f+1.5f,51.56f-1.5f,mz));       /* the near corner */
    assert(AW_InteractAimTry(lo,hi,eye,3,p) && at_point(p,mx,51.56f-1.5f,mz));                /* the other near side */
    assert(AW_InteractAimTry(lo,hi,eye,4,p) && at_point(p,mx,my,-38.6f-1.5f));                /* the top */
    p[0]=p[1]=p[2]=7;assert(!AW_InteractAimTry(lo,hi,eye,AW_IX_AIM_TRIES,p) && p[0]==7 && p[2]==7);
    assert(!AW_InteractAimTry(lo,hi,eye,-1,p));
    /* every point lies in the box */
    for(k=0;k<AW_IX_AIM_TRIES;k++){
        int a;assert(AW_InteractAimTry(lo,hi,eye,k,p));
        for(a=0;a<3;a++)assert(p[a]>=lo[a] && p[a]<=hi[a]);
        assert(AW_InteractAimTryName(k)[0]);
    }
    /* seen from the other side, the y side facing most: the sides toward that eye */
    {static const float other[3]={45,80,0};
     assert(AW_InteractAimTry(lo,hi,other,1,p) && at_point(p,mx,51.56f-1.5f,mz));
     assert(AW_InteractAimTry(lo,hi,other,3,p) && at_point(p,49.07f-1.5f,my,mz));}
    /* a box thinner than twice the inset: the point at its middle on that axis */
    {static const float thin_lo[3]={0,0,0},thin_hi[3]={10,10,1},from[3]={-20,5,20};
     assert(AW_InteractAimTry(thin_lo,thin_hi,from,4,p) && at_point(p,5,5,.5f));
     assert(AW_InteractAimTry(thin_lo,thin_hi,from,1,p) && at_point(p,1.5f,5,.5f));}
    assert(!strcmp(AW_InteractAimTryName(0),"middle") && !strcmp(AW_InteractAimTryName(2),"near corner"));
}

/* ---- what a use changed ---- */
static aw_ix_seen_t seen(int screen,const char *scene,long items,int gone,int movers,int door){
    aw_ix_seen_t s;
    memset(&s,0,sizeof(s));
    s.screen=screen;s.scene=AW_InteractHash(scene);s.items=items;s.gone=gone;s.movers=movers;s.door=door;
    return s;
}
static void change_checks(void){
    aw_ix_seen_t b=seen(AW_IX_SCREEN_GAME,"seyda-chim",-1,0,0,-1),n;unsigned bits;
    /* the screen names of the remote console */
    assert(AW_InteractScreen("game")==AW_IX_SCREEN_GAME && AW_InteractScreen("dialogue")==AW_IX_SCREEN_DIALOGUE);
    assert(AW_InteractScreen("container")==AW_IX_SCREEN_CONTAINER && AW_InteractScreen("book")==AW_IX_SCREEN_BOOK);
    assert(AW_InteractScreen("messagebox")==AW_IX_SCREEN_MESSAGEBOX && AW_InteractScreen("console")==AW_IX_SCREEN_OTHER);
    assert(AW_InteractScreen(NULL)==AW_IX_SCREEN_OTHER);
    assert(AW_InteractHash("seyda-chim")==AW_InteractHash("seyda-chim") && AW_InteractHash("a")!=AW_InteractHash("b"));
    /* nothing changed */
    n=b;assert(!AW_InteractChanges(&b,&n) && !AW_InteractMain(0) && !strcmp(AW_InteractOutcome(0),"nothing happened"));
    /* each change alone, and its words */
    n=b;n.scene=AW_InteractHash("bmcaius");bits=AW_InteractChanges(&b,&n);
    assert(bits==AW_IX_DOOR_USED && !strcmp(AW_InteractOutcome(bits),"door used") && AW_InteractFinal(bits));
    n=b;n.screen=AW_IX_SCREEN_DIALOGUE;bits=AW_InteractChanges(&b,&n);
    assert(bits==AW_IX_DIALOGUE && !strcmp(AW_InteractOutcome(bits),"dialogue opened") && AW_InteractFinal(bits));
    n=b;n.screen=AW_IX_SCREEN_CONTAINER;bits=AW_InteractChanges(&b,&n);
    assert(bits==AW_IX_CONTAINER && !strcmp(AW_InteractOutcome(bits),"container opened") && AW_InteractFinal(bits));
    n=b;n.screen=AW_IX_SCREEN_BOOK;bits=AW_InteractChanges(&b,&n);
    assert(bits==AW_IX_BOOK && !strcmp(AW_InteractOutcome(bits),"book opened"));
    n=b;n.screen=AW_IX_SCREEN_MESSAGEBOX;bits=AW_InteractChanges(&b,&n);
    assert(bits==AW_IX_MESSAGE && !strcmp(AW_InteractOutcome(bits),"message box") && AW_InteractFinal(bits));
    n=b;n.screen=AW_IX_SCREEN_OTHER;assert(!AW_InteractChanges(&b,&n));            /* the console, a menu */
    n=b;n.movers=1;bits=AW_InteractChanges(&b,&n);
    assert(bits==AW_IX_LEVER && !strcmp(AW_InteractOutcome(bits),"lever moved") && !AW_InteractFinal(bits));
    /* an item: one more carried, or its placement taken */
    b=seen(AW_IX_SCREEN_GAME,"bmcaius",2,0,0,-1);
    n=b;n.items=3;bits=AW_InteractChanges(&b,&n);
    assert(bits==AW_IX_ITEM && !strcmp(AW_InteractOutcome(bits),"item taken") && !AW_InteractFinal(bits));
    n=b;n.gone=1;assert(AW_InteractChanges(&b,&n)==AW_IX_ITEM);
    n=b;n.items=1;assert(!AW_InteractChanges(&b,&n));                               /* fewer: not taken */
    /* a hinged door: opened, closed; not a hinged door: never */
    b=seen(AW_IX_SCREEN_GAME,"bmcaius",-1,0,0,0);
    n=b;n.door=1;bits=AW_InteractChanges(&b,&n);
    assert(bits==AW_IX_OPENED && !strcmp(AW_InteractOutcome(bits),"door opened") && !AW_InteractFinal(bits));
    b.door=1;n.door=0;bits=AW_InteractChanges(&b,&n);
    assert(bits==AW_IX_CLOSED && !strcmp(AW_InteractOutcome(bits),"door closed"));
    b.door=-1;n.door=1;assert(!AW_InteractChanges(&b,&n));
    /* a load in progress: nothing yet */
    b=seen(AW_IX_SCREEN_GAME,"seyda-chim",-1,0,0,-1);
    n=b;n.scene=AW_InteractHash("bmcaius");n.loading=1;assert(!AW_InteractChanges(&b,&n));
    /* several: the one told first, in order (another scene, a window, the item, a mover, the door, a message box) */
    assert(AW_InteractMain(AW_IX_LEVER|AW_IX_DIALOGUE)==AW_IX_DIALOGUE);
    assert(AW_InteractMain(AW_IX_DIALOGUE|AW_IX_DOOR_USED)==AW_IX_DOOR_USED);
    assert(AW_InteractMain(AW_IX_OPENED|AW_IX_LEVER)==AW_IX_LEVER);
    assert(AW_InteractMain(AW_IX_MESSAGE|AW_IX_ITEM)==AW_IX_ITEM);
    n=b;n.screen=AW_IX_SCREEN_DIALOGUE;n.movers=2;
    assert(AW_InteractChanges(&b,&n)==(AW_IX_DIALOGUE|AW_IX_LEVER));
    assert(!AW_InteractFinal(AW_IX_ITEM|AW_IX_LEVER|AW_IX_OPENED|AW_IX_CLOSED) && !AW_InteractFinal(0));
    assert(!strcmp(AW_InteractOutcome(3),"nothing happened"));                     /* two bits: no one outcome */
}

int main(void){
    words_checks();
    reference_checks();
    facing_checks();
    walk_checks();
    stand_checks();
    aim_try_checks();
    change_checks();
    puts("aga_goto_test: ok");
    return 0;
}
