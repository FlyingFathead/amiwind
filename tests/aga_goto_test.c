/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_interact_rules.c alone (DBG-INTERACT-ROUTES-73, DBGSCRIPT-GOTO-NPC-INTERACT-73): the words of dbg goto and dbg
 * interact; a reference found in the id table across its blocks, in either form; the point a person is faced at with
 * its box alone (the upper chest, three quarters of a person's height: the one aim rule, aw_aimpoint_rules.c), a
 * creature and an object (the box's middle); the view's angles to it; the
 * straight walk's verdicts (arrived only with a clear line, stalled, too long); where the player may stand to use it
 * (INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74: a low target in reach without a walk, never over it, a step back when the
 * view would tilt past its limit, none on a level too far above or below); the aim points over a measured box
 * (LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74); the aim point on an object's box, its point nearest the eye and where the line
 * to it enters the box (aw_listbox_rules.c AW_BoxAim, INTERACT-AIMS-UNMEASURED-PLACED-POINT-74, with the image's boxes of
 * the stone, the stump and the bar's flap); the orbit (DBG-INTERACT-PLACE-POINT-CROUCH-74, ARK-PUZZLE-BOX-NO-FOCUS-74):
 * its words, rings, stand order, strafe keys and crosshair positions, run as the engine runs it in small worlds of
 * boxes (the Dwemer puzzle box on the open lower board of the Dwemer bookshelf in Arkngthand, Cells of Hollow Hand, with
 * the spot where the line met the shelf and the spot where the focus was the box; one reached only crouched, one behind
 * a post, one from another side only), and the player's whole view range for a target far above the eye; what a
 * use changed, in the order it is told, with the changes that end the watch at once; where a being a script moved is
 * sought (DBG-INTERACT-MOVED-ACTOR-HOME-PLACEMENT-75: where it stands now, never its placement); and over the map
 * borders (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75) which way goes to a target on another map, and which scene change is the
 * map border's handoff the walk goes on after; a hinged door in the walk's way (DBG-GOTO-HINGED-DOOR-NAMED-MAP-74): what
 * stopped the box, what the walk does there, the crosshair positions on it and its words; the use key's own reach by
 * kind and a walk stopped short within it with the use key's focus on the target (LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75:
 * the Hall of Wisdom's north canton door, used from 36, never from beyond the reach); where a path run's plan goes for a
 * load door (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: its use box's middle, a yurt's door by its flap, with aw_pathfind_rules.c
 * on a model of the yurt's grid); and a hinged door target's own crosshair positions (OPENING-PLAYED-FROM-RESTART-75: the
 * census office's hall door, never its hinge's foot alone). */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_listbox.h"
#include "aw_interact.h"
#include "aw_aimpoint.h"
#include "aw_pathfind.h"
#include "aw_move.h"
#include "aw_combat.h"   /* before aw_fight.h (PLAYTHROUGH-HEALTH-CHECK-REST-77: dbg autorest's rules beside the walk's) */
#include "aw_fight.h"
#include "aw_rest.h"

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
    /* fly (LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75): a way of its own, never a part of the id; never with path (the path
     * grid is on the ground) nor with another way */
    assert(parse("ref 295994 fly",&a) && a.reference==295994ul && a.how==AW_IX_FLY && !a.path &&
           !strcmp(AW_InteractHowName(a.how),"fly"));
    assert(parse("alvela saram FLY noorbit",&a) && !strcmp(a.id,"alvela saram") && a.how==AW_IX_FLY && a.noorbit);
    assert(parse("ac_shrine_stopmoon 1 fly",&a) && a.copy==1 && a.how==AW_IX_FLY);
    assert(!parse("ref 295994 fly path",&a) && !parse("ref 295994 path fly",&a) && !parse("fargoth fly walk",&a) &&
           !parse("fargoth tp fly",&a) && !parse("fargoth fly fly",&a) && !parse("fly",&a));
    /* point X Y Z (GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75): a place, no object, its numbers as the debug HUD and the master
     * write them (a sign, at most 7 digits, at most 3 after the point); walk or run, path; never tp, auto, fly or noorbit
     * (a point is walked to). Up to v0.0.75-dev8 the words were read as the record id "point -6300 -69250 600" */
    assert(parse("point -6300 -69250 600",&a) && a.point && !a.id[0] && !a.reference && !a.copy && a.how==AW_IX_WALK &&
           !a.path && near(a.at[0],-6300,0) && near(a.at[1],-69250,0) && near(a.at[2],600,0));
    assert(parse("POINT -3624.5 -69280.25 578.125 run path",&a) && a.point && a.how==AW_IX_RUN && a.path &&
           near(a.at[0],-3624.5f,.001f) && near(a.at[1],-69280.25f,.01f) && near(a.at[2],578.125f,.001f));
    assert(parse("point +12 0 -0.5 path walk",&a) && a.point && a.path && near(a.at[0],12,0) && near(a.at[1],0,0) &&
           near(a.at[2],-.5f,1e-6f));
    assert(parse("fargoth",&a) && !a.point);
    assert(!parse("point",&a) && !parse("point 1 2",&a) && !parse("point 1 2 x",&a) && !parse("point 1 - 2",&a) &&
           !parse("point . 0 0",&a) && !parse("point 1 2 3 4",&a) && !parse("point 12345678 0 0",&a) &&
           !parse("point 1.2345 0 0",&a) && !parse("point 1e3 0 0",&a));
    assert(!parse("point 1 2 3 tp",&a) && !parse("point 1 2 3 auto",&a) && !parse("point 1 2 3 fly",&a) &&
           !parse("point 1 2 3 noorbit",&a) && !parse("point 1 2 3 path auto",&a) && !parse("point 1 2 3 run run",&a));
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
    /* AIM-LEVEL-WALK-CENTRE-MASS-74 (the one aim rule, aw_aimpoint_rules.c): a person three quarters of a person's
     * height above his feet whatever his box (its race and scale not known here: 33.25 x .75 = 24.9; until v0.0.74 three
     * quarters of the box, 49.5 in a box 0..66); a creature and an object: the box's middle */
    AW_InteractAimPoint(o,0,66,AW_AIMPOINT_PERSON,at);assert(at[0]==100 && at[1]==200 && near(at[2],10+24.9375f,.001f));
    AW_InteractAimPoint(o,-24,32,AW_AIMPOINT_PERSON,at);assert(near(at[2],10-24+33.25f*.75f,.001f));
    AW_InteractAimPoint(o,0,66,AW_AIMPOINT_CREATURE,at);assert(near(at[2],10+33,.001f));
    AW_InteractAimPoint(o,-10,10,AW_AIMPOINT_OBJECT,at);assert(near(at[2],10,.001f));
    /* no box (under one unit high): the residents' standing box */
    AW_InteractAimPoint(o,0,0,AW_AIMPOINT_PERSON,at);assert(near(at[2],10+33.25f*.75f,.001f));
    AW_InteractAimPoint(o,5,5.5f,AW_AIMPOINT_OBJECT,at);assert(near(at[2],10+33.25f*.5f,.001f));
    /* the view: east 0, north 90, west 180, south 270; down is a positive pitch */
    at[0]=100;at[1]=0;at[2]=40;yaw=7;d=AW_InteractView(eye,at,&yaw,&pitch);
    assert(near(yaw,0,.01f) && near(pitch,0,.01f) && near(d,100,.01f));
    at[0]=0;at[1]=100;AW_InteractView(eye,at,&yaw,&pitch);assert(near(yaw,90,.01f));
    at[0]=-100;at[1]=0;AW_InteractView(eye,at,&yaw,&pitch);assert(near(yaw,180,.01f));
    at[0]=0;at[1]=-100;AW_InteractView(eye,at,&yaw,&pitch);assert(near(yaw,270,.01f) && yaw<360);
    at[0]=100;at[1]=0;at[2]=0;d=AW_InteractView(eye,at,&yaw,&pitch);
    assert(near(pitch,(float)(atan2(40,100)*180/3.14159265358979),.01f) && pitch>0 && near(d,(float)sqrt(100*100+40*40),.01f));
    at[2]=80;AW_InteractView(eye,at,&yaw,&pitch);assert(pitch<0);
    /* straight below: the yaw as it was, the pitch within the view's range (the look range's 89 either way since
     * PLAYER-LOOK-RANGE-ORIGINAL-76; 80 down and 70 up before) */
    at[0]=0;at[1]=0;at[2]=-100;yaw=123;AW_InteractView(eye,at,&yaw,&pitch);assert(yaw==123 && pitch==89);
    at[2]=200;AW_InteractView(eye,at,&yaw,&pitch);assert(yaw==123 && pitch==-89);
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

/* ---- a point of the open world past the running map's terrain (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75) ----
 * Leg 6 of the main quest's first rung (v0.0.76-dev1): the hop to global -5520 -48048 ended reached; the next one, to
 * global -5648 -45488 323, stood on it and stopped "0 from it, in the way: nothing" four times, at map vf0930,
 * Exterior, cell -1,-6 (Ascadian Isles Region), local -387 1939 97, global -5647 -45490 389, facing N 000, tilt 0.
 * The image's region table: vf0930 (cell -1,-7) and vf0931 (cell -1,-6), each a core of 1024 a side round its origin
 * and a cover of 1920; the crossing before it streamed cell -1,-6 in (type 1), the map kept vf0930. */
static int in_cover(float x,float y){return x>=-1920+24 && x<=1920-24 && y>=-1920+24 && y<=1920-24;}
static int floor_div(float v,float d){float q=v/d;int i=(int)q;return (float)i>q?i-1:i;}
static void in_play_checks(void){
    /* the hop before it: vf0930 local -356 1300, inside the map's terrain */
    assert(in_cover(-356,1300) && AW_RouteInPlay(in_cover(-356,1300),1,0));
    /* leg 6's point: vf0930 local -388 1940, 44 past the terrain's margin (1896) */
    assert(!in_cover(-388,1940));
    /* the window's cell of that place (chim_chunks.c ChimChunks_WindowCell: the home cell plus
     * floor((v + 1024) / 2048)): -1,-7 plus 0,1 = -1,-6, the frame the window held */
    assert(-1+floor_div(-388+1024,2048)==-1 && -7+floor_div(1940+1024,2048)==-6);
    assert(AW_RouteInPlay(0,1,1));    /* in play: the walk to it is the walk to a point of this scene (spot_frame) */
    /* up to v0.0.76-dev1 the map's terrain alone: not in play, a walk toward another map that never crossed */
    assert(!AW_RouteInPlay(0,0,0));   /* no window (a room, a type 0 map): past the terrain is another map */
    assert(!AW_RouteInPlay(0,1,0));   /* a cell the window does not hold: on toward it, its crossing to come */
    assert(AW_RouteInPlay(1,0,0) && AW_RouteInPlay(1,1,0));
    /* the backstop at the point (aw_interact.c far_at_point): reached within a route point's reach when its four
     * checks count; a point only (an object's face and use need it in the scene); never past the reach, never not
     * counted (another floor plans its floor's way, then ends by name) */
    assert(AW_InteractFarAtPoint(1,0,43,1));
    assert(AW_InteractFarAtPoint(1,43,43,1));
    assert(!AW_InteractFarAtPoint(1,43.01f,43,1));
    assert(!AW_InteractFarAtPoint(1,0,43,0));
    assert(!AW_InteractFarAtPoint(0,0,43,1));
    assert(!AW_InteractFarAtPoint(1,0,0,1) && !AW_InteractFarAtPoint(1,-1,43,1));
    /* the ground ahead of a stall the box's sweep passes, named by the step rule (aw_pathfind.c AW_PathfindWayAhead);
     * up to v0.0.76-dev1 every one read "nothing in the box's way (a step too high, a slope, or the controls held)" */
    assert(!strncmp(AW_InteractGroundWords(AW_LR_STEEP),"a slope too steep to walk",25));
    assert(!strncmp(AW_InteractGroundWords(AW_LR_RISE),"a step too high",15));
    assert(!strncmp(AW_InteractGroundWords(AW_LR_DROP),"a drop",6));
    assert(!strncmp(AW_InteractGroundWords(AW_LR_WATER),"water ahead",11));
    assert(!strncmp(AW_InteractGroundWords(AW_LR_UNLOADED),"the ground ahead, not loaded",28));
    assert(!AW_InteractGroundWords(AW_LR_OPEN) && !AW_InteractGroundWords(AW_LR_SOLID));
    assert(!AW_InteractGroundWords(AW_LR_FAILED) && !AW_InteractGroundWords(-1));
    assert(!AW_InteractGroundWords(AW_LR_KINDS));
}

/* ---- over the map borders (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75) ---- */
static void far_checks(void){
    int how;
    /* a target of the open world on another map, the player outdoors: walked to by walk, run and auto (before, walk and
     * run ended "a walk does not go through doors" and auto teleported at once: the road legs of the main quest's
     * macros were teleports); a flight is never one (it ends at once with "a flight does not go through doors" before
     * the way is chosen, aw_interact.c fly_keys) */
    for(how=0;how<AW_IX_HOWS;how++)
        assert(AW_InteractFarWay(how,1,1)==(how==AW_IX_TP?AW_IX_FAR_TP:how==AW_IX_FLY?AW_IX_FAR_FAIL:AW_IX_FAR_WALK));
    /* tp is always the teleport; a room's target, or the player in a room: no walk goes there, auto's teleport (its
     * declared shortcut) or a failure by name, never a walk through a door */
    assert(AW_InteractFarWay(AW_IX_TP,0,0)==AW_IX_FAR_TP);
    assert(AW_InteractFarWay(AW_IX_AUTO,0,1)==AW_IX_FAR_TP);
    assert(AW_InteractFarWay(AW_IX_AUTO,1,0)==AW_IX_FAR_TP);
    assert(AW_InteractFarWay(AW_IX_WALK,0,1)==AW_IX_FAR_FAIL);
    assert(AW_InteractFarWay(AW_IX_RUN,1,0)==AW_IX_FAR_FAIL);
    assert(AW_InteractFarWay(AW_IX_WALK,0,0)==AW_IX_FAR_FAIL);
    /* the scene changed under the walk: the handoff keeps his global place, outdoors (the walk goes on); a room is a
     * door or a script; a jump past 1024 of the original's units, or a place that could not be read, is a teleport or a
     * load, never counted as walked */
    assert(AW_InteractCrossVerdict(1,0)==AW_IX_CROSS_ON);
    assert(AW_InteractCrossVerdict(1,300)==AW_IX_CROSS_ON);
    assert(AW_InteractCrossVerdict(1,AW_IX_CROSS_MOVED)==AW_IX_CROSS_ON);
    assert(AW_InteractCrossVerdict(1,AW_IX_CROSS_MOVED+1)==AW_IX_CROSS_AWAY);
    assert(AW_InteractCrossVerdict(1,50000)==AW_IX_CROSS_AWAY);
    assert(AW_InteractCrossVerdict(1,-1)==AW_IX_CROSS_AWAY);
    assert(AW_InteractCrossVerdict(0,0)==AW_IX_CROSS_ROOM);
    assert(AW_InteractCrossVerdict(0,50000)==AW_IX_CROSS_ROOM);
    /* the long walk: a walk that still gets nearer goes on past AW_IX_WALK_SECONDS (the straight walk's judge calls it
     * too long there); one whose last gain is old is stalled; it still arrives and still stalls at once */
    {
        aw_ix_walk_t a,b;double t;float d=100000;
        AW_InteractWalkStart(&a,0);AW_InteractWalkStart(&b,0);
        for(t=0;t<300;t+=0.5,d-=100){
            int la=AW_InteractLongWalkJudge(&a,d,-1,1,t),lb=AW_InteractWalkJudge(&b,d,-1,1,t);
            assert(la==AW_IX_GOING);
            if(t>=AW_IX_WALK_SECONDS)assert(lb==AW_IX_TOO_LONG);
        }
        /* no gain from here: stalled after AW_IX_STALL_SECONDS, never too long */
        assert(AW_InteractLongWalkJudge(&a,d,-1,1,t)==AW_IX_GOING);
        assert(AW_InteractLongWalkJudge(&a,d,-1,1,t+AW_IX_STALL_SECONDS)==AW_IX_STALLED);
        AW_InteractWalkStart(&a,0);
        assert(AW_InteractLongWalkJudge(&a,5,10,1,500)==AW_IX_ARRIVED);
        AW_InteractWalkStart(&a,0);
        assert(AW_InteractLongWalkJudge(&a,900,-1,1,0)==AW_IX_GOING);
        assert(AW_InteractLongWalkJudge(&a,900,-1,1,AW_IX_WALK_SECONDS+5)==AW_IX_STALLED);
    }
}

/* ---- the flight (LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75) ---- */
/* the player's box as Quake's (mins -16 -16 -24, maxs 16 16 32, the eye 22 over the origin), the person's stop (48);
 * the obstacles are boxes; the move is the player's own: the view turned and tilted to the leg's point by
 * AW_InteractView (his range, clamped), the flight along the view at SPEED, refused where the box would overlap one */
#define FLY_EYE 22.0f
#define FLY_STOP 48.0f
typedef struct {float lo[3],hi[3];} fly_box_t;
static int fly_overlaps(const float *origin,const fly_box_t *b,int n){
    static const float mins[3]={-16,-16,-24},maxs[3]={16,16,32};int i,k,in;
    for(i=0;i<n;i++){
        for(in=1,k=0;k<3 && in;k++)in=origin[k]+maxs[k]>b[i].lo[k] && origin[k]+mins[k]<b[i].hi[k];
        if(in)return 1;
    }
    return 0;
}
/* the player's box along FROM -> TO (eye points) meets a box: as aw_interact.c box_blocker's trace, in 2-unit steps */
static int fly_swept(const float *from,const float *to,const fly_box_t *b,int n){
    float d[3],o[3],length;int k,i,steps;
    for(k=0;k<3;k++)d[k]=to[k]-from[k];
    length=(float)sqrt(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);steps=(int)(length/2)+1;
    for(i=0;i<=steps;i++){
        for(k=0;k<3;k++)o[k]=from[k]+d[k]*i/steps;
        o[2]-=FLY_EYE;
        if(fly_overlaps(o,b,n))return 1;
    }
    return 0;
}
/* the route the engine flies (aw_interact.c fly_plan_frame): the first of AW_InteractFlyRoute's in order whose legs
 * keep within the tilt and are open (the last traced to the stop short of its end), of its first LIMIT routes; its
 * index, -1 none */
static int fly_plan_upto(const float *eye,const float *aim,const fly_box_t *b,int n,float legs[AW_IX_FLY_LEGS][3],
                         int *count,int limit){
    int k,i,c,ok;float from[3],end[3],d[3],length;
    for(k=0;k<limit && (c=AW_InteractFlyRoute(eye,aim,FLY_STOP,k,legs))>0;k++){
        memcpy(from,eye,sizeof(from));ok=1;
        for(i=0;i<c && ok;i++){
            if(!AW_InteractFlyTilt(from,legs[i])){ok=0;break;}
            memcpy(end,legs[i],sizeof(end));
            if(i==c-1){
                int j;for(j=0;j<3;j++)d[j]=legs[i][j]-from[j];
                length=(float)sqrt(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);
                for(j=0;j<3;j++)end[j]=length>FLY_STOP?legs[i][j]-d[j]*FLY_STOP/length:from[j];
            }
            if(fly_swept(from,end,b,n)){ok=0;break;}
            memcpy(from,legs[i],sizeof(from));
        }
        if(ok){*count=c;return k;}
    }
    return -1;
}
static int fly_plan(const float *eye,const float *aim,const fly_box_t *b,int n,float legs[AW_IX_FLY_LEGS][3],int *count){
    return fly_plan_upto(eye,aim,b,n,legs,count,AW_IX_FLY_ROUTES);
}
/* the flight, frame by frame as aw_interact.c fly_frame flies it, route ROUTE (its legs' end rule,
 * AW_InteractFlyLegFlown), a frame of fly_dt seconds; 1 arrived (within the stop, the line to the aim open) with the
 * seconds taken in *TOOK, 0 stalled or too long */
static float fly_dt=.05f;
static int fly_sim(float *eye,const float *aim,const fly_box_t *b,int n,float legs[AW_IX_FLY_LEGS][3],int count,
                   float speed,int route,double *took){
    aw_ix_walk_t w;double t=0;float yaw=0,pitch=0,d[3],next[3],o[3],from_z=eye[2];int leg=0,k,v;const float dt=fly_dt;
    float dist;
    AW_InteractWalkStart(&w,t);
    for(;;){
        for(k=0;k<3;k++)d[k]=aim[k]-eye[k];
        if((float)sqrt(d[0]*d[0]+d[1]*d[1]+d[2]*d[2])-16<=FLY_STOP && leg==count-1 && !fly_swept(eye,eye,b,n)){
            *took=t;return 1;
        }
        for(k=0;k<3;k++)d[k]=legs[leg][k]-eye[k];
        dist=(float)sqrt(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);
        if(leg<count-1 && AW_InteractFlyLegFlown(route,leg,from_z,eye,legs[leg],AW_InteractFlyLegReach(speed,dt))){
            leg++;AW_InteractWalkStart(&w,t);continue;
        }
        if((v=AW_InteractJudge(&w,dist,-1,1,t,AW_IX_FLY_SECONDS))!=AW_IX_GOING)return 0;
        AW_InteractView(eye,legs[leg],&yaw,&pitch);
        /* along the view (Quake's pitch: down is +), the box refused where it would overlap */
        next[0]=eye[0]+(float)(cos(pitch*M_PI/180)*cos(yaw*M_PI/180))*speed*dt;
        next[1]=eye[1]+(float)(cos(pitch*M_PI/180)*sin(yaw*M_PI/180))*speed*dt;
        next[2]=eye[2]-(float)sin(pitch*M_PI/180)*speed*dt;
        memcpy(o,next,sizeof(o));o[2]-=FLY_EYE;
        if(!fly_overlaps(o,b,n))memcpy(eye,next,sizeof(next));
        t+=dt;
    }
}
static void fly_checks(void){
    float eye[3]={0,0,0},to[3],legs[AW_IX_FLY_LEGS][3],aim[3],start[3];int count,k;double took;char words[128];
    aw_ix_walk_t w;
    /* the tilt: 84 up and 84 down at most (the view's 89 either way less a margin of 5; 65 and 75 under Quake's 70 and
     * 80 until PLAYER-LOOK-RANGE-ORIGINAL-76), level and no length both fine */
    assert(AW_IX_FLY_UP==AW_IX_VIEW_UP-5 && AW_IX_FLY_DOWN==AW_IX_VIEW_DOWN-5);
    assert(near(AW_IX_FLY_UP_TAN,(float)tan(84*3.14159265358979/180),.0001f) && AW_IX_FLY_DOWN_TAN==AW_IX_FLY_UP_TAN);
    to[0]=100;to[1]=0;to[2]=100*9.51f;assert(AW_InteractFlyTilt(eye,to));
    to[2]=100*9.52f;assert(!AW_InteractFlyTilt(eye,to));
    to[2]=-100*9.51f;assert(AW_InteractFlyTilt(eye,to));
    to[2]=-100*9.52f;assert(!AW_InteractFlyTilt(eye,to));
    /* FLY-PLANNER-NO-SHAFT-CLIMB-75: straight up or down (plumb, within 1 unit of the line) is flown at the view's limit
     * turned round the line each frame; just off it is past the tilt */
    to[0]=0;to[2]=50;assert(AW_InteractFlyTilt(eye,to));
    to[2]=-50;assert(AW_InteractFlyTilt(eye,to));
    to[0]=AW_IX_FLY_PLUMB;to[2]=50;assert(AW_InteractFlyTilt(eye,to));
    to[0]=2;assert(!AW_InteractFlyTilt(eye,to));
    to[0]=0;to[2]=0;assert(AW_InteractFlyTilt(eye,to));
    /* the routes: the straight line first; then a point beside the aim, the first on the way back to the player, 2 stop
     * distances out and level with it, then 45 degrees either side, round, then further out, then one stop higher */
    aim[0]=0;aim[1]=600;aim[2]=560;
    assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,0,legs)==1 && legs[0][0]==0 && legs[0][1]==600 && legs[0][2]==560);
    assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,1,legs)==2 && near(legs[0][0],0,.01f) && near(legs[0][1],600-96,.01f) &&
           legs[0][2]==560 && legs[1][1]==600);
    assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,2,legs)==2 && near(legs[0][1],600-96*.70710678f,.01f) &&
           near((float)fabs(legs[0][0]),96*.70710678f,.01f));
    assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,1+AW_IX_FLY_TURNS,legs)==2 && near(legs[0][1],600-192,.01f));
    assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,1+2*AW_IX_FLY_TURNS,legs)==2 && near(legs[0][1],600-384,.01f));
    assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,1+AW_IX_FLY_TURNS*AW_IX_FLY_RADII,legs)==2 &&
           near(legs[0][1],600-96,.01f) && legs[0][2]==560+FLY_STOP);
    assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,AW_IX_FLY_ROUTES-1,legs)==2);
    assert(!AW_InteractFlyRoute(eye,aim,FLY_STOP,AW_IX_FLY_ROUTES,legs) && !AW_InteractFlyRoute(eye,aim,FLY_STOP,-1,legs));
    /* every up and across point is the stop's multiple out from the aim */
    assert(AW_IX_FLY_ACROSS==49);
    for(k=1;k<AW_IX_FLY_ACROSS;k++){
        float dx,dy,r;
        assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,k,legs)==2);
        dx=legs[0][0]-aim[0];dy=legs[0][1]-aim[1];r=(float)sqrt(dx*dx+dy*dy);
        assert(near(r,96,.05f) || near(r,192,.05f) || near(r,384,.05f));
    }
    /* FLY-PLANNER-NO-RISE-OVER-RIM-75: after them, rise first: a point beside the START, the way toward the aim first,
     * then 45 degrees either side and round, 2, 4 and 8 stops out from the eye and 1, 2 and 4 stops over it; then the
     * aim point */
    assert(AW_IX_FLY_PLUMB_FIRST==AW_IX_FLY_ACROSS+AW_IX_FLY_RISES*AW_IX_FLY_RADII*AW_IX_FLY_TURNS &&
           AW_IX_FLY_PLUMB_FIRST==121 && AW_IX_FLY_ROUTES==AW_IX_FLY_PLUMB_FIRST+AW_IX_FLY_PLUMBS && AW_IX_FLY_ROUTES==126);
    assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,AW_IX_FLY_ACROSS,legs)==2 && near(legs[0][0],0,.01f) &&
           near(legs[0][1],96,.01f) && legs[0][2]==48 && legs[1][0]==0 && legs[1][1]==600 && legs[1][2]==560);
    assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,AW_IX_FLY_ACROSS+1,legs)==2 && near(legs[0][1],96*.70710678f,.01f) &&
           near((float)fabs(legs[0][0]),96*.70710678f,.01f) && legs[0][2]==48);
    assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,AW_IX_FLY_ACROSS+AW_IX_FLY_TURNS,legs)==2 && near(legs[0][1],192,.01f) &&
           legs[0][2]==48);
    assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,AW_IX_FLY_ACROSS+AW_IX_FLY_TURNS*AW_IX_FLY_RADII,legs)==2 &&
           near(legs[0][1],96,.01f) && legs[0][2]==96);
    assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,AW_IX_FLY_ACROSS+2*AW_IX_FLY_TURNS*AW_IX_FLY_RADII,legs)==2 &&
           near(legs[0][1],96,.01f) && legs[0][2]==192);
    assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,AW_IX_FLY_PLUMB_FIRST-1,legs)==2 && near(legs[0][0],0,.01f) &&
           near(legs[0][1],-384,.01f) && legs[0][2]==192);           /* the last of them: the way back, 8 out, 4 up */
    for(k=AW_IX_FLY_ACROSS;k<AW_IX_FLY_PLUMB_FIRST;k++){
        float dx,dy,r,up;
        assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,k,legs)==2 && legs[1][1]==600 && legs[1][2]==560);
        dx=legs[0][0]-eye[0];dy=legs[0][1]-eye[1];r=(float)sqrt(dx*dx+dy*dy);up=legs[0][2]-eye[2];
        assert(near(r,96,.05f) || near(r,192,.05f) || near(r,384,.05f));
        assert(up==48 || up==96 || up==192);
    }
    /* FLY-PLANNER-NO-SHAFT-CLIMB-75: last, straight up first from the START, an eighth, a quarter, a half and one stop
     * over the aim's height and its own, then the aim point; each first leg plumb, so within the tilt */
    {static const float over_aim[AW_IX_FLY_PLUMBS]={6,12,24,48,0};
     for(k=0;k<AW_IX_FLY_PLUMBS;k++){
         assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,AW_IX_FLY_PLUMB_FIRST+k,legs)==2 && legs[0][0]==eye[0] &&
                legs[0][1]==eye[1] && near(legs[0][2],560+over_aim[k],.01f) && legs[1][1]==600 && legs[1][2]==560);
         assert(AW_InteractFlyTilt(eye,legs[0]));
     }
     assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,AW_IX_FLY_PLUMB_FIRST,legs)==2);
     AW_InteractFlyRouteWordsFrom(AW_IX_FLY_PLUMB_FIRST,eye,(const float (*)[3])legs,2,aim,words,(int)sizeof(words));
     assert(!strcmp(words,"straight up first to local 0 0 566, 566 above the start"));
     to[0]=0;to[1]=0;to[2]=-500;
     assert(AW_InteractFlyRoute(eye,to,FLY_STOP,AW_IX_FLY_ROUTES-1,legs)==2);
     AW_InteractFlyRouteWordsFrom(AW_IX_FLY_ROUTES-1,eye,(const float (*)[3])legs,2,to,words,(int)sizeof(words));
     assert(!strcmp(words,"straight down first to local 0 0 -500, 500 below the start"));}
    /* right over or under the aim: east first */
    {float over[3]={0,600,900};
     assert(AW_InteractFlyRoute(over,aim,FLY_STOP,AW_IX_FLY_ACROSS,legs)==2 && near(legs[0][0],96,.01f) &&
            near(legs[0][1],600,.01f) && legs[0][2]==948);}
    /* the words */
    assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,0,legs)==1);
    AW_InteractFlyRouteWords((const float (*)[3])legs,1,aim,words,(int)sizeof(words));assert(!strcmp(words,"straight"));
    assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,1+AW_IX_FLY_TURNS*AW_IX_FLY_RADII,legs)==2);
    AW_InteractFlyRouteWords((const float (*)[3])legs,2,aim,words,(int)sizeof(words));
    assert(!strcmp(words,"up and across by local 0 504 608, 96 from it, 48 above it"));
    /* the same words by route number for the routes before the rise first ones; theirs name the start */
    AW_InteractFlyRouteWordsFrom(1+AW_IX_FLY_TURNS*AW_IX_FLY_RADII,eye,(const float (*)[3])legs,2,aim,words,
                                 (int)sizeof(words));
    assert(!strcmp(words,"up and across by local 0 504 608, 96 from it, 48 above it"));
    assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,0,legs)==1);
    AW_InteractFlyRouteWordsFrom(0,eye,(const float (*)[3])legs,1,aim,words,(int)sizeof(words));
    assert(!strcmp(words,"straight"));
    assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,AW_IX_FLY_ACROSS+2*AW_IX_FLY_TURNS*AW_IX_FLY_RADII,legs)==2);
    AW_InteractFlyRouteWordsFrom(AW_IX_FLY_ACROSS+2*AW_IX_FLY_TURNS*AW_IX_FLY_RADII,eye,(const float (*)[3])legs,2,aim,
                                 words,(int)sizeof(words));
    assert(!strcmp(words,"rise first by local 0 96 192, 96 out from the start, 192 above it"));
    /* a leg's end is reached within two frames' flight, 8 units at least */
    assert(AW_InteractFlyLegReach(42,.05f)==8 && near(AW_InteractFlyLegReach(200,.1f),40,.01f));
    /* FLY-PLANNER-NO-SHAFT-CLIMB-75: so is every leg's but the climb's (or the sink's) of a straight up (down) first
     * route, which is flown only once the eye is at its point's height too */
    {float pt[3]={0,0,100},at[3]={0,0,95};
     assert(AW_InteractFlyLegFlown(1,0,0,at,pt,8) && AW_InteractFlyLegFlown(AW_IX_FLY_PLUMB_FIRST,1,0,at,pt,8));
     assert(!AW_InteractFlyLegFlown(AW_IX_FLY_PLUMB_FIRST,0,0,at,pt,8));           /* the climb, 5 short of its height */
     at[2]=100;assert(AW_InteractFlyLegFlown(AW_IX_FLY_PLUMB_FIRST,0,0,at,pt,8));
     at[2]=103;assert(AW_InteractFlyLegFlown(AW_IX_FLY_ROUTES-1,0,0,at,pt,8));      /* a frame past it */
     at[2]=103;assert(!AW_InteractFlyLegFlown(AW_IX_FLY_PLUMB_FIRST,0,200,at,pt,8)); /* the sink, 3 over its depth */
     at[2]=100;assert(AW_InteractFlyLegFlown(AW_IX_FLY_PLUMB_FIRST,0,200,at,pt,8));
     at[2]=91;assert(!AW_InteractFlyLegFlown(1,0,0,at,pt,8) && !AW_InteractFlyLegFlown(AW_IX_FLY_PLUMB_FIRST,1,0,at,pt,8));
     at[0]=9;at[2]=100;assert(!AW_InteractFlyLegFlown(AW_IX_FLY_PLUMB_FIRST,0,0,at,pt,8));   /* out of its reach */
     assert(!AW_InteractFlyLegFlown(AW_IX_FLY_PLUMB_FIRST,0,0,NULL,pt,8));}
    /* GOTO-POINT-COUNTED-WHILE-BLOCKED-75: the frame counted at most a tenth of a second (up to v0.0.75-dev12 a 1 s
     * hitch at 200 units/s counted a leg flown 400 short of its point); a long frame's flight past the point is judged
     * by its own segment, within 8, never by a wider window */
    assert(near(AW_InteractFlyLegReach(200,1.0f),40,.01f) && near(AW_InteractFlyLegReach(200,.5f),40,.01f));
    assert(near(AW_InteractFlyLegReach(200,(float)NAN),40,.01f));                  /* no frame time: the cap */
    assert(AW_InteractFlyLegReach(200,-1)==AW_IX_FLY_REACH_MIN && AW_InteractFlyLegReach(0,1)==AW_IX_FLY_REACH_MIN);
    {float pt[3]={0,100,0},from[3]={0,0,0},eye[3]={0,200,0},side[3]={5,100,0},off[3]={20,100,0};
     float reach=AW_InteractFlyLegReach(200,1.0f);
     /* a 1 s frame at 200 units/s from 100 short of the point to 100 past it: not within the capped reach now, but its
      * flight went through it */
     assert(!AW_InteractFlyLegFlown(1,0,0,eye,pt,reach) && AW_InteractFlyLegPassed(1,0,0,from,eye,pt,reach));
     assert(near(AW_InteractFlySegmentNear(from,eye,pt),0,.01f));
     assert(near(AW_InteractFlySegmentNear(from,eye,side),5,.01f));
     assert(AW_InteractFlyLegPassed(1,0,0,from,eye,side,reach));                    /* 5 beside its flight */
     assert(!AW_InteractFlyLegPassed(1,0,0,from,eye,off,reach));                    /* 20 beside it: not flown */
     eye[1]=50;assert(!AW_InteractFlyLegPassed(1,0,0,from,eye,pt,reach));          /* stopped 50 short: not flown */
     assert(!AW_InteractFlyLegPassed(1,0,0,NULL,eye,pt,reach));                      /* the eye alone, 50 short */
     /* the climb of a straight up first route: through its height, the eye over it, flown; under it, not */
     {float climb[3]={0,0,100},low[3]={0,0,0},high[3]={0,0,300},mid[3]={0,0,96};
      assert(AW_InteractFlyLegPassed(AW_IX_FLY_PLUMB_FIRST,0,0,low,high,climb,reach));
      assert(!AW_InteractFlyLegPassed(AW_IX_FLY_PLUMB_FIRST,0,0,low,mid,climb,8));   /* 4 short of its height */
      assert(near(AW_InteractFlySegmentNear(low,low,climb),100,.01f));}}
    /* the flight's own time limit: 300 s, where the walk's is 90 */
    AW_InteractWalkStart(&w,0);
    for(k=0;k<299;k++)assert(AW_InteractJudge(&w,(float)(100000-k*100),-1,1,k,AW_IX_FLY_SECONDS)==AW_IX_GOING);
    assert(AW_InteractJudge(&w,1000,-1,1,300,AW_IX_FLY_SECONDS)==AW_IX_TOO_LONG);
    assert(AW_InteractJudge(&w,1000,48,1,300,AW_IX_FLY_SECONDS)==AW_IX_TOO_LONG);
    /* the Ministry in small: a person on a rock's near edge (the rock 0..512 high, its face at y 560), the player on the
     * ground 600 short of her; the straight line meets the rock's edge with the box under the eye, so it is up and
     * across, by the point on his side level with her; flown at a slow 42 units/s (Speed 40, a magnitude 15 potion) it
     * arrives beside her, never through the rock */
    {fly_box_t rock={{-300,560,-200},{300,1200,512}};
     start[0]=0;start[1]=0;start[2]=FLY_EYE;memcpy(eye,start,sizeof(eye));
     aim[0]=0;aim[1]=600;aim[2]=560;
     assert(fly_swept(eye,aim,&rock,1));
     k=fly_plan(eye,aim,&rock,1,legs,&count);
     assert(k==1 && count==2 && near(legs[0][1],504,.01f) && legs[0][2]==560);
     assert(fly_sim(eye,aim,&rock,1,legs,count,42,k,&took) && took<30 && eye[2]-FLY_EYE-24>=512-1 && eye[1]<560+16);
     /* without the route, straight at her: the box meets the rock's edge and the flight stalls there */
     memcpy(eye,start,sizeof(eye));
     assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,0,legs)==1);
     assert(!fly_sim(eye,aim,&rock,1,legs,1,42,0,&took));}
    /* straight above, 400 up: the straight line is plumb (FLY-PLANNER-NO-SHAFT-CLIMB-75), flown at the view's 89 up
     * turned round its line each frame; it arrives, the swing under a unit either way */
    {fly_box_t none={{9000,9000,9000},{9001,9001,9001}};
     eye[0]=eye[1]=0;eye[2]=FLY_EYE;aim[0]=0;aim[1]=0;aim[2]=FLY_EYE+400;
     k=fly_plan(eye,aim,&none,1,legs,&count);
     assert(k==0 && count==1 && legs[0][0]==0 && legs[0][1]==0);
     assert(fly_sim(eye,aim,&none,1,legs,count,42,k,&took) && took<20 && fabs(eye[0])<1 && fabs(eye[1])<1);}
    /* nothing open: a lid over the player; no route */
    {fly_box_t lid={{-2000,-2000,80},{2000,2000,120}};
     eye[0]=eye[1]=0;eye[2]=FLY_EYE;aim[0]=0;aim[1]=300;aim[2]=400;
     assert(fly_plan(eye,aim,&lid,1,legs,&count)==-1);}
    /* FLY-PLANNER-NO-RISE-OVER-RIM-75, Tel Naga's walkway in small (Sadrith Mora, map vf2384, cell 18,4: the walkway
     * before the Upper Tower's door, its floor 3388 and the rim round it 3522 in the original's units, the ground some
     * 1900 below; a levitating player there rises before he crosses the rim, as a player would): a deck 200 across with
     * a rim 10 thick and 56 over its floor, higher than his step, the player on it, a stone on the ground 470 below and
     * 316 out past the rim. The straight line starts down into the deck, every up and across point is below the rim,
     * so none of today's 49 is open; the rise first route goes up beside the start and down over the rim, and the
     * flight arrives beside the stone without the box ever overlapping the rim (fly_sim refuses such a move) */
    {fly_box_t naga[]={{{-100,-100,-64},{100,100,0}},                   /* the deck, its floor at 0 */
                       {{-110,-110,-64},{-100,110,56}},{{100,-110,-64},{110,110,56}},   /* the rim, west and east */
                       {{-110,-110,-64},{110,-100,56}},{{-110,100,-64},{110,110,56}},   /* south and north */
                       {{-2000,-2000,-1000},{2000,2000,-471}}};          /* the ground */
     const int nn=(int)(sizeof(naga)/sizeof(naga[0]));
     start[0]=0;start[1]=0;start[2]=24+FLY_EYE;memcpy(eye,start,sizeof(eye));   /* standing on the deck */
     aim[0]=-300;aim[1]=-100;aim[2]=-471+24+FLY_EYE+2;                   /* fly_goal: his eye over the stone's feet */
     assert(!fly_swept(eye,eye,naga,nn));
     assert(fly_plan_upto(eye,aim,naga,nn,legs,&count,AW_IX_FLY_ACROSS)==-1);   /* today: no route */
     k=fly_plan(eye,aim,naga,nn,legs,&count);
     assert(k==AW_IX_FLY_ACROSS+2*AW_IX_FLY_TURNS*AW_IX_FLY_RADII && count==2);  /* toward it, 2 out, 4 stops up */
     assert(legs[0][2]-FLY_EYE-24>56 && legs[1][0]==aim[0] && legs[1][2]==aim[2]);
     AW_InteractFlyRouteWordsFrom(k,eye,(const float (*)[3])legs,count,aim,words,(int)sizeof(words));
     assert(!strcmp(words,"rise first by local -91 -30 238, 96 out from the start, 192 above it"));
     assert(fly_sim(eye,aim,naga,nn,legs,count,42,k,&took) && took<60 && eye[0]<-110 && eye[2]-FLY_EYE-24>-471);
     /* a person on the same walkway: today's straight line is still the one flown */
     memcpy(eye,start,sizeof(eye));aim[0]=60;aim[1]=40;aim[2]=24+FLY_EYE+2;
     assert(fly_plan(eye,aim,naga,nn,legs,&count)==0 && count==1 && legs[0][0]==60);
     /* and the Ministry's route above (up and across, route 1) is unchanged with the rise first ones after it */
     {fly_box_t rock={{-300,560,-200},{300,1200,512}};
      eye[0]=eye[1]=0;eye[2]=FLY_EYE;aim[0]=0;aim[1]=600;aim[2]=560;
      assert(fly_plan(eye,aim,&rock,1,legs,&count)==1 && count==2);}}
    /* FLY-PLANNER-NO-SHAFT-CLIMB-75, Tel Branora's Upper Tower in small (Therana's Chamber, map rie9116b8e34: the south
     * shaft from the lower corridor's end up to the upper floor, 512 in the original's units, the alchemist Gils Drelas
     * in his turret past the shaft's top, measured on the pieces' own collision: the shaft 205 to 210 across, the
     * hall's openings at its top 203 high with a lip 11 high round the hole, the player 58 wide and 133 high): a
     * corridor 100 high runs north from the shaft's foot; the shaft is 80 across and rises to the upper floor at 600,
     * a lip 5 high round its hole; the hall over it is 75 high (the shaft's own top 100); the player stands at the
     * shaft's foot, the person 300 south on the upper floor. The straight line meets the shaft's south wall, every up
     * and across point is past the tilt or in the rock, every rise first point is in the rock beside the shaft or over
     * the corridor's ceiling; straight up first, an eighth of a stop over his height, and across is open (a half stop
     * or more meets the hall's ceiling, none the lip), and the flight arrives beside him over the floor without the box
     * ever overlapping a wall (fly_sim refuses such a move), at a frame of a twentieth of a second and of a fifth */
    {fly_box_t tower[]={{{-2000,-2000,-64},{2000,2000,0}},                /* the ground under it all */
                        {{-2000,-2000,0},{-40,2000,600}},{{40,-2000,0},{2000,2000,600}},   /* rock west and east */
                        {{-40,-2000,0},{40,-40,600}},                       /* rock south of the shaft */
                        {{-40,40,100},{40,2000,600}},                       /* over the corridor, north of it */
                        {{-40,-46,600},{40,-40,605}},{{-40,40,600},{40,46,605}},   /* the lip, south and north */
                        {{-2000,-2000,600},{-40,2000,800}},{{40,-2000,600},{2000,2000,800}},   /* the hall's walls */
                        {{-40,-2000,675},{40,-40,800}},{{-40,40,675},{40,2000,800}},   /* its ceiling, south and north */
                        {{-40,-40,700},{40,40,800}}};                       /* the shaft's own top */
     const int nt=(int)(sizeof(tower)/sizeof(tower[0]));
     start[0]=0;start[1]=0;start[2]=24+FLY_EYE;memcpy(eye,start,sizeof(eye));   /* standing at the shaft's foot */
     aim[0]=0;aim[1]=-300;aim[2]=600+24+FLY_EYE+2;                            /* fly_goal: his eye over the feet */
     assert(!fly_swept(eye,eye,tower,nt) && fly_swept(eye,aim,tower,nt));
     assert(fly_plan_upto(eye,aim,tower,nt,legs,&count,AW_IX_FLY_PLUMB_FIRST)==-1);   /* before: no route */
     k=fly_plan(eye,aim,tower,nt,legs,&count);
     assert(k==AW_IX_FLY_PLUMB_FIRST && count==2 && legs[0][0]==0 && legs[0][1]==0 && near(legs[0][2],aim[2]+6,.01f));
     AW_InteractFlyRouteWordsFrom(k,eye,(const float (*)[3])legs,count,aim,words,(int)sizeof(words));
     assert(!strcmp(words,"straight up first to local 0 0 654, 608 above the start"));
     {float half[AW_IX_FLY_LEGS][3],none[AW_IX_FLY_LEGS][3];                  /* a half stop: the ceiling; none: the lip */
      assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,AW_IX_FLY_PLUMB_FIRST+2,half)==2 && fly_swept(half[0],half[1],tower,nt));
      assert(AW_InteractFlyRoute(eye,aim,FLY_STOP,AW_IX_FLY_ROUTES-1,none)==2 && fly_swept(none[0],none[1],tower,nt));}
     assert(fly_sim(eye,aim,tower,nt,legs,count,42,k,&took) && took<60 && eye[1]<-40 && eye[2]-FLY_EYE-24>=600 &&
            fabs(eye[0])<1);
     /* a slow frame, a fifth of a second (the leg's reach 16.8): the climb ends at its height, the box over the lip */
     fly_dt=.2f;memcpy(eye,start,sizeof(eye));
     assert(fly_sim(eye,aim,tower,nt,legs,count,42,k,&took) && eye[1]<-40 && eye[2]-FLY_EYE-24>=600);
     /* flown by the reach alone (the rule of the other legs) the climb ends 16.8 short, and the box meets the lip */
     memcpy(eye,start,sizeof(eye));
     assert(!fly_sim(eye,aim,tower,nt,legs,count,42,1,&took));
     fly_dt=.05f;
     /* the corridor's own end, short of the shaft: straight up meets its ceiling, and no route is open */
     eye[0]=0;eye[1]=80;eye[2]=24+FLY_EYE;
     assert(fly_plan(eye,aim,tower,nt,legs,&count)==-1);}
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
     * over the book is within 6 of it on the level, over it; the view there tilts 81 down (clamped at 80, past the
     * book, until PLAYER-LOOK-RANGE-ORIGINAL-76; within the look range's 89 since) */
    AW_InteractWalkStart(&w,0);
    assert(AW_TpReach(tp_eye,book,0)>32 && AW_InteractWalkJudge(&w,AW_TpReach(tp_eye,book,0),THING_STOP,1,0)==AW_IX_GOING);
    eye[0]=book[0]-5;eye[1]=book[1];eye[2]=tp_eye[2];
    AW_InteractWalkStart(&w,0);assert(AW_InteractWalkJudge(&w,AW_TpReach(eye,book,0),THING_STOP,1,0)==AW_IX_ARRIVED);
    AW_InteractView(eye,book,&yaw,&pitch);assert(near(pitch,80.96f,.05f) && pitch<AW_IX_VIEW_DOWN);
    /* there the verdict is good now (the view reaches it; a step back while it tilted past 80), and on the bench (the eye
     * 40.35 over the book, past the reach less the margin) no place on that level is good: never arrived over it, the
     * top-down aim */
    assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    assert(stand_at(bench_eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_OUT);
    /* walking to it on the floor: nearer while past the level distance the reach less the margin allows (24.8 from an
     * eye 31.4 over it), good from there in to where the view tilts 89 degrees down, the player's own limit (0.55; 80
     * degrees and 5.5 until PLAYER-LOOK-RANGE-ORIGINAL-76; until DBG-INTERACT-PLACE-POINT-CROUCH-74 70 degrees, 11.4), a
     * step back nearer still */
    eye[2]=tp_eye[2];eye[1]=book[1];
    eye[0]=book[0]-30;assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_NEARER);
    eye[0]=book[0]-25.5f;assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_NEARER);
    eye[0]=book[0]-24.0f;assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    eye[0]=book[0]-12.0f;assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    eye[0]=book[0]-11.0f;assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    eye[0]=book[0]-6.0f;assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    AW_InteractView(eye,book,&yaw,&pitch);assert(pitch<=AW_IX_TILT_DOWN && pitch>75);
    eye[0]=book[0]-5.0f;assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    eye[0]=book[0]-0.6f;assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    AW_InteractView(eye,book,&yaw,&pitch);assert(pitch>88.8f && pitch<=AW_IX_TILT_DOWN);
    eye[0]=book[0]-0.5f;assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_BACK);   /* past 89 */
    eye[0]=book[0];assert(stand_at(eye,book,0,THING_REACH,THING_STOP)==AW_IX_STAND_BACK);   /* straight over it */
    /* its measured box (the focus box, half width 6.9): the level distance counts from its side */
    eye[0]=book[0]-31.0f;assert(stand_at(eye,book,6.9f,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    eye[0]=book[0]-32.0f;assert(stand_at(eye,book,6.9f,THING_REACH,THING_STOP)==AW_IX_STAND_NEARER);
    /* Balmora, Meldor: Armorer (map bmmeldor): the bar's flap (Active_De_Bar_Door 2 of 11, reference 41661), its
     * measured middle local 38 72 17, half width 23.9; dbg tp id set the player at HUD local 70 104 33 facing SW 225
     * P:35, the flap 38.5 from the eye: good, no walk. The run walked 56 units over it to local 37 72 34 facing NE 044
     * P:80: there a step back while the view stopped at 80; with the look range's 89 (PLAYER-LOOK-RANGE-ORIGINAL-76) the
     * view tilts onto its middle from there (88.3 down), so good there too; right over its middle still a step back */
    {static const float flap[3]={38,72,17},flap_tp[3]={70,104,49},flap_over[3]={37,72,50},flap_top[3]={38,72.5f,50};
     assert(fabs(AW_TpReach(flap_tp,flap,23.9f)-38.5f)<.5f);
     assert(stand_at(flap_tp,flap,23.9f,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
     assert(stand_at(flap_over,flap,23.9f,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
     assert(stand_at(flap_top,flap,23.9f,THING_REACH,THING_STOP)==AW_IX_STAND_BACK);}
    /* at eye height nothing changed: good within the stop of its box (the old verdict's distance), nearer past it */
    at[0]=100;at[1]=0;at[2]=0;eye[0]=eye[1]=eye[2]=0;
    eye[0]=100-32;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    eye[0]=100-33;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_NEARER);
    eye[0]=100-42;assert(stand_at(eye,at,10,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    eye[0]=100;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);       /* inside it: no tilt */
    eye[0]=100-48;assert(stand_at(eye,at,0,TALK_REACH,TALK_STOP)==AW_IX_STAND_OK);     /* a person's stop */
    eye[0]=100-49;assert(stand_at(eye,at,0,TALK_REACH,TALK_STOP)==AW_IX_STAND_NEARER);
    /* above the eye (a high shelf, 30 up): good between 0.52 (89 degrees up, the player's own limit; 70 degrees and
     * 10.9 until PLAYER-LOOK-RANGE-ORIGINAL-76; until DBG-INTERACT-PLACE-POINT-CROUCH-74 60 degrees, 17.3) and 26.5 on
     * the level */
    at[2]=30;
    eye[0]=100-20;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    eye[0]=100-16;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    eye[0]=100-11;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    eye[0]=100-10;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    eye[0]=100-.6f;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_OK);
    eye[0]=100-.5f;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_BACK);
    eye[0]=100-28;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_NEARER);
    /* far below (a lower floor, 45 down): no good place on this level; nearer until the view would tilt past 89 (0.79
     * on the level; 80 and 7.9 until PLAYER-LOOK-RANGE-ORIGINAL-76), then not usable from here, never walked onto */
    at[2]=-45;
    eye[0]=100-30;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_NEARER);
    eye[0]=100-16;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_NEARER);
    eye[0]=100-7;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_NEARER);
    eye[0]=100-.7f;assert(stand_at(eye,at,0,THING_REACH,THING_STOP)==AW_IX_STAND_OUT);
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

/* ---- the box's aim point (INTERACT-AIMS-UNMEASURED-PLACED-POINT-74, BAR-FLAP-MELDOR-NO-FOCUS-74) ---- */
/* AXIS: a box turned DEGREES about the vertical with half extents HX HY HZ */
static void turned(float axis[3][3],float hx,float hy,float hz,float degrees){
    float a=degrees*3.14159265358979f/180,c=(float)cos(a),s=(float)sin(a);
    axis[0][0]=c*hx;axis[0][1]=s*hx;axis[0][2]=0;axis[1][0]=-s*hy;axis[1][1]=c*hy;axis[1][2]=0;
    axis[2][0]=0;axis[2][1]=0;axis[2][2]=hz;
}
/* P lies inside the box, at least INSET in from every face */
static int inside_by(const float *p,const float *centre,const float axis[3][3],float inset){
    int k;float len,o;
    for(k=0;k<3;k++){
        len=(float)sqrt(axis[k][0]*axis[k][0]+axis[k][1]*axis[k][1]+axis[k][2]*axis[k][2]);
        o=((p[0]-centre[0])*axis[k][0]+(p[1]-centre[1])*axis[k][1]+(p[2]-centre[2])*axis[k][2])/len;
        if(fabs(o)>len-inset+.01f)return 0;
    }
    return 1;
}
static void box_aim_checks(void){
    float axis[3][3],centre[3],lo[3],hi[3],aim[3],eye[3],hw,hh,d;
    /* an upright box from its corners, its extent and its corners again */
    lo[0]=-30;lo[1]=-20;lo[2]=-10;hi[0]=30;hi[1]=20;hi[2]=50;
    AW_BoxFromBounds(lo,hi,centre,axis);
    assert(at_point(centre,0,0,20) && near(axis[0][0],30,.001f) && near(axis[1][1],20,.001f) && near(axis[2][2],30,.001f));
    assert(axis[0][1]==0 && axis[1][0]==0 && axis[2][0]==0);
    AW_BoxExtent((const float (*)[3])axis,&hw,&hh);assert(near(hw,30,.001f) && near(hh,30,.001f));
    AW_BoxBounds(centre,(const float (*)[3])axis,aim,eye);assert(at_point(aim,-30,-20,-10) && at_point(eye,30,20,50));
    /* seen from the side at the eye's height: the face's point AW_BOX_AIM_DEPTH in, the line entering at the face */
    eye[0]=100;eye[1]=0;eye[2]=20;
    d=AW_BoxAim(eye,centre,(const float (*)[3])axis,aim);
    assert(at_point(aim,30-AW_BOX_AIM_DEPTH,0,20) && near(d,70,.01f));
    /* off to one side and above it: the nearest point, kept in */
    eye[0]=100;eye[1]=60;eye[2]=90;
    d=AW_BoxAim(eye,centre,(const float (*)[3])axis,aim);
    assert(at_point(aim,18,8,38) && inside_by(aim,centre,(const float (*)[3])axis,AW_BOX_AIM_DEPTH-.01f));
    assert(d>0 && d<(float)sqrt((100-18)*(100-18)+(60-8)*(60-8)+(90-38)*(90-38)));
    /* the eye inside it: 0 */
    eye[0]=5;eye[1]=5;eye[2]=20;assert(AW_BoxAim(eye,centre,(const float (*)[3])axis,aim)==0);
    /* a small object, no deeper than AW_BOX_AIM_DEPTH each way (a skill book, a chest, the bar's flap): its middle.
     * Balmora, Meldor: Armorer: the flap's own board (the image's box of reference 41661, a quarter of 152 251 70) seen
     * from where dbg tp id set the player on v0.0.74-dev3 (HUD local 70 104 33, the eye 13.3 over it): the line enters
     * the board 58 from the eye, past the use reach, while the old measure (the hinge cube's middle 38 72 17, half width
     * 23.9: AW_TpReach) said 38.5 */
    turned(axis,8.01f,10.3f,.625f,0);centre[0]=38;centre[1]=62.75f;centre[2]=17.5f;
    eye[0]=70;eye[1]=104;eye[2]=46.3f;
    d=AW_BoxAim(eye,centre,(const float (*)[3])axis,aim);
    assert(at_point(aim,38,62.75f,17.5f) && d>48 && d<60);
    {static const float hinge[3]={38,72,17};assert(AW_TpReach(eye,hinge,23.9f)<40);}
    /* Solstheim, Brodir Grove: the Stone of Erlendr (Act_BM_stone_erlendr, reference 2111068), the image's box round
     * 63 185 316 (25.4 by 13 by 116.1 half, turned 34.4 degrees); the eye of a player on the ground beside it, 42.7
     * under its middle: aimed level, at the eye's height, inside its near face; its middle's old reach (AW_TpReach) was
     * past the use reach from every spot of that ground */
    turned(axis,25.4f,13.0f,116.1f,-34.4f);centre[0]=63;centre[1]=185;centre[2]=316;
    eye[0]=63-40;eye[1]=185;eye[2]=273.3f;
    d=AW_BoxAim(eye,centre,(const float (*)[3])axis,aim);
    assert(near(aim[2],273.3f,.01f) && inside_by(aim,centre,(const float (*)[3])axis,AW_BOX_AIM_DEPTH-.01f));
    assert(d>0 && d<=48-4);
    assert(AW_TpReach(eye,centre,0)>48);                      /* the old aim: its middle */
    /* Seyda Neen: the Hollow Treestump (flora_treestump_unique, reference 479183), the image's box round -370.25 177
     * -50.25 (67.36 by 34.58 by 70.28 half, turned 103 degrees), its top 20 over the ground; its placed point under the
     * ground. From an eye 30 over the ground off its long side: down to its rim, never its buried middle */
    turned(axis,67.36f,34.58f,70.28f,103.0f);centre[0]=-370.25f;centre[1]=177;centre[2]=-50.25f;
    eye[0]=-370.25f-0.225f*90;eye[1]=177+0.974f*90;eye[2]=29.9f;
    d=AW_BoxAim(eye,centre,(const float (*)[3])axis,aim);
    assert(near(aim[2],-50.25f+70.28f-AW_BOX_AIM_DEPTH,.01f) && d>0 && d<=48-4);
    assert(inside_by(aim,centre,(const float (*)[3])axis,AW_BOX_AIM_DEPTH-.01f));
}

/* ---- the orbit (DBG-INTERACT-PLACE-POINT-CROUCH-74) ---- */
/* A model world of upright boxes and the run's orbit in it, by the rules the engine's orbit asks (aw_interact.c
 * orbit_frame): the use key's focus along a view is the target when the line from the eye meets its box before any
 * other box, within the use reach, the view's angles cut to the steps the server receives them in (360/256 of a turn);
 * the player's box (16 each way on the level, 24 under the origin, 32 over it) stops against a box. */
typedef struct {float lo[3],hi[3];const char *name;} sim_box_t;
typedef struct {
    sim_box_t target,walls[8];int walls_n;
    float eye,drop;                      /* the eye over the player's origin standing, and the sneak stance's drop */
    float origin_z;                      /* the player's origin's height (his floor plus 24) */
} sim_world_t;
#define SIM_REACH 48.0f
#define SIM_STOP 32.0f
#define SIM_HALF 16.0f
#define SIM_SPEED 100.0f
#define SIM_DT .05f
static float ray_box(const float *eye,const float *dir,const sim_box_t *b){
    float t0=0,t1=1e9f,a,b0,b1,t;int k;
    for(k=0;k<3;k++){
        if(fabs(dir[k])<1e-9){if(eye[k]<b->lo[k] || eye[k]>b->hi[k])return -1;continue;}
        b0=(b->lo[k]-eye[k])/dir[k];b1=(b->hi[k]-eye[k])/dir[k];
        if(b0>b1){a=b0;b0=b1;b1=a;}
        if(b0>t0)t0=b0;
        if(b1<t1)t1=b1;
        if(t0>t1)return -1;
    }
    t=t0;return t;
}
static float step_angle(float a){return (float)floor(a*256/360+.5)*360/256;}
/* the focus from EYE along YAW PITCH: 1 the target, else 0 and *WHAT the box met first ("nothing") */
static int sim_focus(const sim_world_t *w,const float *eye,float yaw,float pitch,const char **what){
    float dir[3],y=(float)(step_angle(yaw)*3.14159265358979/180),p=(float)(step_angle(pitch)*3.14159265358979/180),best,t;
    int i;const char *hit="nothing";
    dir[0]=(float)(cos(p)*cos(y));dir[1]=(float)(cos(p)*sin(y));dir[2]=(float)-sin(p);
    best=ray_box(eye,dir,&w->target);
    for(i=0;i<w->walls_n;i++)if((t=ray_box(eye,dir,&w->walls[i]))>=0 && (best<0 || t<best)){best=-2;break;}
    if(best>=0 && best<=SIM_REACH){if(what)*what="it";return 1;}
    if(best==-2)hit=w->walls[i].name;
    else if(best>SIM_REACH)hit="it, past the use reach";
    if(what)*what=hit;
    return 0;
}
static void sim_eye(const sim_world_t *w,const float *pos,int crouched,float *eye){
    eye[0]=pos[0];eye[1]=pos[1];eye[2]=w->origin_z+w->eye-(crouched?w->drop:0);
}
static void sim_middle(const sim_world_t *w,float *mid){int a;for(a=0;a<3;a++)mid[a]=(w->target.lo[a]+w->target.hi[a])*.5f;}
/* the player's box at POS meets a box */
static int sim_blocked(const sim_world_t *w,const float *pos){
    int i;const sim_box_t *b;
    for(i=0;i<=w->walls_n;i++){
        b=i<w->walls_n?&w->walls[i]:&w->target;
        if(pos[0]+SIM_HALF>b->lo[0] && pos[0]-SIM_HALF<b->hi[0] && pos[1]+SIM_HALF>b->lo[1] && pos[1]-SIM_HALF<b->hi[1] &&
           w->origin_z+32>b->lo[2] && w->origin_z-24<b->hi[2])return 1;
    }
    return 0;
}
/* the sweep at one stand in one stance (aw_interact.c: the crosshair positions of AW_InteractSweepPoint): 1 and *K when
 * the focus is it */
static int sim_sweep(const sim_world_t *w,const float *pos,int crouched,int *k,float *yaw,float *pitch){
    float eye[3],p[3];int i;
    sim_eye(w,pos,crouched,eye);
    for(i=0;i<AW_IX_SWEEP;i++){
        assert(AW_InteractSweepPoint(w->target.lo,w->target.hi,eye,i,p));
        AW_InteractView(eye,p,yaw,pitch);
        if(sim_focus(w,eye,*yaw,*pitch,NULL)){*k=i;return 1;}
    }
    return 0;
}
typedef struct {
    int found,crouched,position,strafing,stand,ring,step,stands,blocked[2],side,rings;
    float at[2],yaw,pitch,radius;
} sim_orbit_t;
/* The orbit from START as the engine runs it: the rings, the first side by the two first stands, then each stand
 * walked to by the strafe keys with the view held on its middle (the focus read each frame), standing, and at each
 * stand the sweep standing, then crouched when its middle is lower than the standing eye. */
static sim_orbit_t sim_orbit(const sim_world_t *w,const float start[2],int crouch_allowed){
    sim_orbit_t r;aw_ix_orbit_t o;aw_ix_walk_t walk;float mid[3],eye[3],pos[2],stand[2],radius[AW_IX_ORBIT_RINGS],least,
    most,half,flat,theta,shorts[2],facing[2],fwd,side,left,remaining,was[2],next[2],yaw,pitch;
    int rings,step,s,k,crouched=0,verdict,stance;double t=0;
    memset(&r,0,sizeof(r));
    sim_middle(w,mid);
    half=(w->target.hi[0]-w->target.lo[0])*.5f;
    if((w->target.hi[1]-w->target.lo[1])*.5f>half)half=(w->target.hi[1]-w->target.lo[1])*.5f;
    pos[0]=start[0];pos[1]=start[1];
    sim_eye(w,pos,0,eye);
    flat=(float)sqrt((mid[0]-pos[0])*(mid[0]-pos[0])+(mid[1]-pos[1])*(mid[1]-pos[1]));
    assert(AW_InteractStandBand(half,mid[2]-eye[2],SIM_REACH,SIM_STOP,&least,&most));
    rings=AW_InteractOrbitRings(flat,least,most,SIM_HALF+half+2,radius);
    assert(rings>=1);r.rings=rings;
    /* the first side: the line from each first stand's eye to its middle, clear (0) or not (1) */
    AW_InteractOrbitStart(&o,mid,pos,radius,rings,1);
    for(s=0;s<2;s++){
        AW_InteractOrbitStandAt(&o,s?-1:1,stand);sim_eye(w,stand,0,eye);
        AW_InteractView(eye,mid,&yaw,&pitch);shorts[s]=sim_focus(w,eye,yaw,pitch,NULL)?0.0f:1.0f;
    }
    r.side=AW_InteractOrbitFirstSide(shorts[0],shorts[1]);
    AW_InteractOrbitStart(&o,mid,pos,radius,rings,r.side);
    do{
        theta=0;
        while(AW_InteractOrbitNext(&o,&step)){
            /* the strafe to the stand: the view on its middle, the keys from the rules, judged as a walk */
            AW_InteractWalkStart(&walk,t);
            for(;;){
                left=(float)(step*AW_IX_ORBIT_STEP)-theta;
                facing[0]=mid[0]-pos[0];facing[1]=mid[1]-pos[1];
                remaining=AW_InteractOrbitKeys(mid,o.radius[o.ring],pos,facing,left,&fwd,&side);
                verdict=AW_InteractWalkJudge(&walk,remaining,AW_IX_ORBIT_REACHED,1,t);
                if(verdict!=AW_IX_GOING)break;
                {float f[2],l=(float)sqrt(facing[0]*facing[0]+facing[1]*facing[1]);
                 f[0]=facing[0]/l;f[1]=facing[1]/l;
                 next[0]=pos[0]+SIM_SPEED*SIM_DT*(fwd*f[0]+side*f[1]);next[1]=pos[1]+SIM_SPEED*SIM_DT*(fwd*f[1]-side*f[0]);}
                assert(fwd*fwd+side*side<=1.0001f);
                t+=SIM_DT;
                /* against a box: along it on one axis, as the engine's move slides along a wall, else no move */
                if(sim_blocked(w,next)){
                    float alone[2];
                    alone[0]=next[0];alone[1]=pos[1];
                    if(!sim_blocked(w,alone)){next[0]=alone[0];next[1]=alone[1];}
                    else{alone[0]=pos[0];alone[1]=next[1];
                         if(sim_blocked(w,alone))continue;
                         next[0]=alone[0];next[1]=alone[1];}
                }
                was[0]=pos[0];was[1]=pos[1];pos[0]=next[0];pos[1]=next[1];
                theta+=AW_InteractTurned(mid,was,pos);
                sim_eye(w,pos,crouched,eye);AW_InteractView(eye,mid,&yaw,&pitch);
                if(sim_focus(w,eye,yaw,pitch,NULL)){
                    r.found=1;r.strafing=1;r.crouched=crouched;r.position=-1;r.ring=o.ring+1;r.step=step;
                    r.stand=o.stands+1;r.at[0]=pos[0];r.at[1]=pos[1];r.yaw=yaw;r.pitch=pitch;r.radius=o.radius[o.ring];
                    r.stands=o.stands;r.blocked[0]=o.blocked[0];r.blocked[1]=o.blocked[1];return r;
                }
            }
            AW_InteractOrbitMoved(&o,verdict==AW_IX_ARRIVED);
            if(verdict!=AW_IX_ARRIVED)continue;
            /* the sweep at the stand: standing, then crouched when crouching may help; up again for the next strafe */
            sim_eye(w,pos,0,eye);
            for(stance=0;stance<2;stance++){
                if(stance && (!crouch_allowed || !AW_InteractCrouchHelps(mid[2],eye[2])))continue;
                crouched=stance;
                if(sim_sweep(w,pos,crouched,&k,&yaw,&pitch)){
                    r.found=1;r.crouched=crouched;r.position=k;r.ring=o.ring+1;r.step=step;r.stand=o.stands;
                    r.at[0]=pos[0];r.at[1]=pos[1];r.yaw=yaw;r.pitch=pitch;r.radius=o.radius[o.ring];
                    r.stands=o.stands;r.blocked[0]=o.blocked[0];r.blocked[1]=o.blocked[1];return r;
                }
            }
            crouched=0;
        }
    }while(AW_InteractOrbitNextRing(&o,pos));
    r.stands=o.stands;r.blocked[0]=o.blocked[0];r.blocked[1]=o.blocked[1];
    return r;
}
static float bearing(const float *centre,const float *p){
    float b=(float)(atan2(p[1]-centre[1],p[0]-centre[0])*180/3.14159265358979);
    return b<0?b+360:b;
}
static void orbit_rules_checks(void){
    aw_ix_orbit_t o;float radius[AW_IX_ORBIT_RINGS],centre[2]={0,0},from[2]={0,-30},p[2],q[2],f[2],fwd,side;
    int step,steps[16],n=0,k;aw_ix_args_t a;
    /* the switch: noorbit beside the way and path, once */
    assert(parse("fargoth",&a) && !a.noorbit);
    assert(parse("misc_dwrv_ark_cube00 auto path noorbit",&a) && a.noorbit && a.path && a.how==AW_IX_AUTO &&
           !strcmp(a.id,"misc_dwrv_ark_cube00"));
    assert(parse("ref 369136 NOORBIT run",&a) && a.noorbit && a.reference==369136ul && a.how==AW_IX_RUN);
    assert(!parse("fargoth noorbit noorbit",&a) && !parse("noorbit",&a));
    /* the jump, asked by its word beside the others, once; never at a point; a word of an id ("jump" alone) is no id */
    assert(parse("fargoth",&a) && !a.jump);
    assert(parse("caius cosades jump path run",&a) && a.jump && a.path && a.how==AW_IX_RUN &&
           !strcmp(a.id,"caius cosades"));
    assert(parse("ref 117172 noorbit JUMP",&a) && a.jump && a.noorbit && a.reference==117172ul);
    assert(!parse("fargoth jump jump",&a) && !parse("jump",&a) && !parse("point 1 2 3 jump",&a));
    /* his own magic (DBG-INTERACT-FIND-LADDER-75): active unless the word says more; any, or up to three names, kept
     * whole; never both, never the word alone, never at a point; "magic" first is an id like any other */
    assert(parse("fargoth",&a) && a.magic.policy==AW_OM_ACTIVE && !a.magic_said && !a.magic.n);
    assert(parse("fargoth magic active run",&a) && a.magic.policy==AW_OM_ACTIVE && a.magic_said==1 && a.how==AW_IX_RUN);
    assert(parse("caius cosades MAGIC Any jump path",&a) && a.magic.policy==AW_OM_ANY && a.jump && a.path &&
           !strcmp(a.id,"caius cosades"));
    assert(parse("fargoth 2 magic levitate magic p_levitation_s run",&a) && a.magic.policy==AW_OM_NAMED && a.magic.n==2 &&
           !strcmp(a.magic.name[0],"levitate") && !strcmp(a.magic.name[1],"p_levitation_s") && a.copy==2 &&
           a.how==AW_IX_RUN);
    {
        char *quoted[]={"fargoth","magic","Rising Force Potion","magic","run"};
        char *longest[]={"fargoth","magic","a123456789b123456789c123456789d12345678"};
        char *longer[]={"fargoth","magic","a123456789b123456789c123456789d123456789"};
        assert(AW_InteractArgs(5,quoted,&a) && a.magic.n==2 && !strcmp(a.magic.name[0],"Rising Force Potion") &&
               !strcmp(a.magic.name[1],"run") && a.how!=AW_IX_RUN);   /* the word after magic is always its name */
        assert(AW_InteractArgs(3,longest,&a) && strlen(a.magic.name[0])==AW_OM_NAME-1);
        assert(!AW_InteractArgs(3,longer,&a));                        /* never cut into another's name */
    }
    assert(parse("fargoth magic a magic b magic c",&a) && a.magic.n==AW_OM_NAMES);
    assert(!parse("fargoth magic a magic b magic c magic d",&a) && !parse("fargoth magic",&a) &&
           !parse("fargoth magic any magic levitate",&a) && !parse("fargoth magic levitate magic any",&a) &&
           !parse("fargoth magic any magic any",&a) && !parse("point 1 2 3 magic any",&a) && !parse("magic",&a) ==
           !parse("jump",&a));
    /* the rings: where it stands kept within the band, then further out, then nearer in; none apart from another */
    assert(AW_InteractOrbitRings(31.4f,4.06f,34.5f,20.5f,radius)==2 && near(radius[0],31.4f,.01f) &&
           near(radius[1],22.5f,.01f));
    assert(AW_InteractOrbitRings(20,4,34,20,radius)==2 && near(radius[0],20,.01f) && near(radius[1],32,.01f));
                                                                          /* 22 is within 4 of 20: not a ring */
    assert(AW_InteractOrbitRings(26,4,34,18,radius)==3 && near(radius[0],26,.01f) && near(radius[1],32,.01f) &&
           near(radius[2],20,.01f));
    assert(AW_InteractOrbitRings(60,4,34,18,radius)>=1 && near(radius[0],34,.01f));   /* clamped into the band */
    assert(!AW_InteractOrbitRings(30,20,10,16,radius));                   /* no band */
    /* the order round a ring: its start, one step right, then left round to the stand before the right one's */
    radius[0]=30;AW_InteractOrbitStart(&o,centre,from,radius,1,1);
    while(AW_InteractOrbitNext(&o,&step) && n<16){steps[n++]=step;AW_InteractOrbitMoved(&o,1);}
    assert(n==12 && steps[0]==0 && steps[1]==1 && steps[2]==-1 && steps[3]==-2 && steps[11]==-10 && o.stands==12);
    /* the left first; the left blocked at its third stand: the rest from the right, past the first right one */
    AW_InteractOrbitStart(&o,centre,from,radius,1,-1);n=0;
    while(AW_InteractOrbitNext(&o,&step) && n<16){steps[n++]=step;AW_InteractOrbitMoved(&o,step!=-3);}
    assert(steps[0]==0 && steps[1]==-1 && steps[2]==1 && steps[3]==2 && steps[4]==3 && o.blocked[0]==0 && o.blocked[1]==0);
    AW_InteractOrbitStart(&o,centre,from,radius,1,1);n=0;
    while(AW_InteractOrbitNext(&o,&step) && n<16){steps[n++]=step;AW_InteractOrbitMoved(&o,step!=-3);}
    assert(steps[0]==0 && steps[1]==1 && steps[2]==-1 && steps[3]==-2 && steps[4]==-3 && steps[5]==2 && steps[6]==3);
    assert(o.blocked[1]==1 && o.blocked[0]==0 && steps[n-1]==9 && o.stands==12);   /* 0 1 -1 -2 then 2..9: once round */
    /* both ways blocked at once: the start and nothing more; the start not reached: the ring given up */
    AW_InteractOrbitStart(&o,centre,from,radius,1,1);n=0;
    while(AW_InteractOrbitNext(&o,&step) && n<16){steps[n++]=step;AW_InteractOrbitMoved(&o,!step);}
    assert(n==3 && o.stands==1);
    AW_InteractOrbitStart(&o,centre,from,radius,1,1);
    assert(AW_InteractOrbitNext(&o,&step) && !step);AW_InteractOrbitMoved(&o,0);assert(!AW_InteractOrbitNext(&o,&step));
    /* the stands: thirty degrees each, + to the right of a player facing it (counterclockwise seen from above) */
    AW_InteractOrbitStart(&o,centre,from,radius,1,1);
    AW_InteractOrbitStandAt(&o,0,p);assert(near(p[0],0,.001f) && near(p[1],-30,.001f));
    AW_InteractOrbitStandAt(&o,1,p);assert(near(p[0],15,.001f) && near(p[1],-25.98f,.01f));
    AW_InteractOrbitStandAt(&o,-1,p);assert(near(p[0],-15,.001f) && near(p[1],-25.98f,.01f));
    AW_InteractOrbitStandAt(&o,6,p);assert(near(p[0],0,.001f) && near(p[1],30,.001f));
    AW_InteractOrbitStandAt(&o,-11,q);AW_InteractOrbitStandAt(&o,1,p);assert(near(p[0],q[0],.001f) && near(p[1],q[1],.001f));
    /* the next ring starts the way the player stands now */
    radius[1]=20;AW_InteractOrbitStart(&o,centre,from,radius,2,1);
    p[0]=30;p[1]=0;assert(AW_InteractOrbitNextRing(&o,p) && o.ring==1);
    AW_InteractOrbitStandAt(&o,0,q);assert(near(q[0],20,.001f) && near(q[1],0,.001f));
    assert(!AW_InteractOrbitNextRing(&o,p));
    assert(AW_InteractOrbitFirstSide(0,0)==1 && AW_InteractOrbitFirstSide(5,0)==-1 && AW_InteractOrbitFirstSide(0,3)==1);
    /* the progress round it: + to the right */
    p[0]=0;p[1]=-30;q[0]=15;q[1]=-25.98f;assert(near(AW_InteractTurned(centre,p,q),30,.05f));
    assert(near(AW_InteractTurned(centre,q,p),-30,.05f));
    /* the keys: facing it from the south, a stand to the right is reached by the strafe right key (east), one to the
     * left by the strafe left key; the forward key only to keep on the ring; slower near the stand */
    p[0]=0;p[1]=-30;f[0]=0;f[1]=1;
    assert(AW_InteractOrbitKeys(centre,30,p,f,30,&fwd,&side)>15 && side>.9f && fabs(fwd)<.2f);
    AW_InteractOrbitKeys(centre,30,p,f,-30,&fwd,&side);assert(side<-.9f && fabs(fwd)<.2f);
    AW_InteractOrbitKeys(centre,20,p,f,0,&fwd,&side);assert(fwd>.24f && fabs(side)<.01f);   /* in to a nearer ring */
    AW_InteractOrbitKeys(centre,30,p,f,2,&fwd,&side);assert(side>0 && side<.25f+.01f && fwd*fwd+side*side<.1f);
    assert(near(AW_InteractOrbitKeys(centre,30,p,f,0,&fwd,&side),0,.01f));
    /* the crosshair positions: the middle, the four over its box, four a little round its middle, all in the box */
    {static const float lo[3]={876.5f,691.5f,3678.5f},hi[3]={881.5f,696.5f,3683.5f},eye[3]={880,655,3704};
     float pt[3],yaw,pitch,yaw0,pitch0;
     assert(AW_InteractSweepPoint(lo,hi,eye,0,pt) && at_point(pt,879,694,3681));
     AW_InteractView(eye,pt,&yaw0,&pitch0);
     for(k=0;k<AW_IX_SWEEP;k++){
         int a2;assert(AW_InteractSweepPoint(lo,hi,eye,k,pt) && AW_InteractSweepName(k)[0]);
         for(a2=0;a2<3;a2++)assert(pt[a2]>=lo[a2]-.01f && pt[a2]<=hi[a2]+.01f);
     }
     assert(!AW_InteractSweepPoint(lo,hi,eye,AW_IX_SWEEP,pt) && !AW_InteractSweepPoint(lo,hi,eye,-1,pt));
     AW_InteractSweepPoint(lo,hi,eye,5,pt);AW_InteractView(eye,pt,&yaw,&pitch);assert(pitch<pitch0-.5f);  /* above */
     AW_InteractSweepPoint(lo,hi,eye,6,pt);AW_InteractView(eye,pt,&yaw,&pitch);assert(pitch>pitch0+.5f);  /* below */
     AW_InteractSweepPoint(lo,hi,eye,7,pt);AW_InteractView(eye,pt,&yaw,&pitch);assert(yaw>yaw0+.5f);      /* left */
     AW_InteractSweepPoint(lo,hi,eye,8,pt);AW_InteractView(eye,pt,&yaw,&pitch);assert(yaw<yaw0-.5f);      /* right */
     assert(!strcmp(AW_InteractSweepName(0),"its middle") && !strcmp(AW_InteractSweepName(5),"a little above its middle"));}
    /* no box: its placed point and two degrees round it */
    {static const float pt0[3]={100,0,0},eye[3]={0,0,0};float pt[3];
     assert(AW_InteractSweepPoint(pt0,pt0,eye,0,pt) && at_point(pt,100,0,0));
     assert(AW_InteractSweepPoint(pt0,pt0,eye,1,pt) && near(pt[2],3.49f,.01f) && near(pt[0],100,.01f));
     assert(AW_InteractSweepPoint(pt0,pt0,eye,5,pt) && near(pt[2],6.98f,.02f));}
    /* crouching may help only under the eye */
    assert(AW_InteractCrouchHelps(3681,3704) && !AW_InteractCrouchHelps(3710,3704));
}
/* The Dwemer puzzle box in Arkngthand, Cells of Hollow Hand (map ri273ed45816, Interior, base game): the item
 * misc_dwrv_ark_cube00, reference 369136, placed at local 880 695 3682, its drawn model's middle measured at 879 694
 * 3681, on the open lower board of the Dwemer bookshelf. Two runs of the v0.0.74-dev5 image: the teleport fallback's
 * stand point, local 850 682 3688 facing NE 067 P:35, where the line from the eye met the shelf 11 short of the box
 * (failed: blocked); and the grid route's walk to local 845 693 3688 facing E 088 P:34, the focus the box 37 from the
 * eye, the item taken. Modelled from those two runs alone (the shelf's own mesh is not read here): the box (5 units),
 * a part of the shelf south-west of it whose near face lies where the first run's line met it (11 short of its
 * middle), the lower board under the box and the wall behind; the eye 16 over the origin (the pitch of both runs), the
 * sneak drop 10 (a quarter of the eye's 40 over the feet, view.c SNEAK_DROP). */
static const sim_world_t ark={{{876.5f,691.5f,3678.5f},{881.5f,696.5f,3683.5f},"the box"},
    {{{870.8f,686,3660},{874,692.8f,3720},"the shelf"},{{866,688,3660},{895,705,3678.5f},"the lower board"},
     {{895,600,3600},{905,800,3800},"the wall"}},3,16,10,3688};
static void orbit_world_checks(void){
    static const float blocked[2]={850,682},good[2]={845,693};
    float pos[3],eye[3],mid[3],yaw,pitch;int k;const char *what;sim_orbit_t r;char line[256];aw_ix_try_t t;
    sim_middle(&ark,mid);
    /* from the teleport's stand point: every crosshair position meets the shelf, standing and crouched */
    pos[0]=blocked[0];pos[1]=blocked[1];sim_eye(&ark,pos,0,eye);
    AW_InteractView(eye,mid,&yaw,&pitch);
    {char view[24];AW_InteractViewWords(yaw,pitch,view,sizeof(view));assert(!strncmp(view,"NE 067 P:3",10));}
    assert(!sim_focus(&ark,eye,yaw,pitch,&what) && !strcmp(what,"the shelf"));
    {float dir[3],l;int a2;for(a2=0;a2<3;a2++)dir[a2]=mid[a2]-eye[a2];
     l=(float)sqrt(dir[0]*dir[0]+dir[1]*dir[1]+dir[2]*dir[2]);for(a2=0;a2<3;a2++)dir[a2]/=l;
     assert(near(l-ray_box(eye,dir,&ark.walls[0]),11,.5f));}            /* 11 short of its middle */
    assert(!sim_sweep(&ark,pos,0,&k,&yaw,&pitch) && !sim_sweep(&ark,pos,1,&k,&yaw,&pitch));
    /* from the walk's place: the box, its middle */
    pos[0]=good[0];pos[1]=good[1];sim_eye(&ark,pos,0,eye);
    AW_InteractView(eye,mid,&yaw,&pitch);
    {char view[24];AW_InteractViewWords(yaw,pitch,view,sizeof(view));assert(!strcmp(view,"E 088 P:34"));}
    assert(sim_focus(&ark,eye,yaw,pitch,&what) && !strcmp(what,"it"));
    assert(sim_sweep(&ark,pos,0,&k,&yaw,&pitch) && k==0);
    /* the orbit from the teleport's stand point: the left first (its first stand clear, the right's behind the board),
     * the focus on the box while strafing toward the walk's place, standing */
    r=sim_orbit(&ark,blocked,1);
    assert(r.found && r.side==-1 && !r.crouched && r.ring==1 && r.step==-1 && r.strafing);
    assert(bearing(mid,r.at)<bearing(mid,blocked) && bearing(mid,r.at)>bearing(mid,good)-30);
    assert(!sim_blocked(&ark,r.at));
    /* its line names the try */
    memset(&t,0,sizeof(t));t.stand=r.stand;t.ring=r.ring;t.step=r.step;t.radius=r.radius;t.crouched=r.crouched;
    t.position=r.position;t.yaw=r.yaw;t.pitch=r.pitch;t.focus="it";
    AW_InteractTryWords(&t,line,sizeof(line));
    assert(strstr(line,"orbit stand 2 of ring 1 (30 degrees to the left of where the ring starts, 31 from its middle)"));
    assert(strstr(line,", standing, strafing, the crosshair on its middle, facing ") && strstr(line,": the focus is it"));
    t.step=0;t.crouched=1;t.position=5;t.stand=1;t.yaw=2;t.pitch=34.6f;t.focus="a hinged door";
    AW_InteractTryWords(&t,line,sizeof(line));
    assert(!strcmp(line,"orbit stand 1 of ring 1 (where the ring starts, 31 from its middle), crouched, the crosshair on a "
                        "little above its middle, facing E 088 P:34: the focus is a hinged door"));
    /* without the crouch the same: standing, on the way round */
    r=sim_orbit(&ark,blocked,0);assert(r.found && !r.crouched && r.strafing);
}
/* a small object on a low board with a higher board over it, a cubby open only at the front: from the front standing
 * the line meets the higher board; crouched (the eye 10 lower) it passes under it; from every other side a board */
static const sim_world_t cubby={{{-2,-2,10},{2,2,14},"the cup"},
    {{{-10,-12,20},{10,10,22},"the higher board"},{{-10,-12,8},{10,10,10},"the low board"},
     {{-11,-12,0},{-10,12,40},"the left side"},{{10,-12,0},{11,12,40},"the right side"},
     {{-11,10,0},{11,12,40},"the back"}},5,16,10,24};
/* an object on a table with a post between it and the player: a step round it clears the line */
static const sim_world_t post={{{-3,-3,17},{3,3,23},"the jar"},
    {{{-10,-10,0},{10,10,17},"the table"},{{-2,-14,0},{2,-10,60},"the post"}},2,16,10,24};
/* an object in a nook open only to the north, the player south of it, a crate to his left on the way round */
static const sim_world_t nook={{{-3,-3,17},{3,3,23},"the urn"},
    {{{-8,-6,0},{8,8,17},"the stand"},{{-8,-8,0},{8,-6,60},"the south wall"},{{-10,-8,0},{-8,8,60},"the west wall"},
     {{8,-8,0},{10,8,60},"the east wall"},{{-40,-34,0},{-20,-22,60},"the crate"}},5,16,10,24};
static void orbit_case_checks(void){
    float pos[2],mid[3];int k;float yaw,pitch;sim_orbit_t r;
    /* reachable only crouched: at the first stand, standing fails and crouched the focus is it */
    pos[0]=0;pos[1]=-30;
    assert(!sim_sweep(&cubby,pos,0,&k,&yaw,&pitch) && sim_sweep(&cubby,pos,1,&k,&yaw,&pitch));
    r=sim_orbit(&cubby,pos,1);
    assert(r.found && r.crouched && r.ring==1 && r.step==0 && r.stand==1 && !r.strafing && r.position==0);
    r=sim_orbit(&cubby,pos,0);assert(!r.found && r.stands>=1);             /* without the crouch: never */
    /* behind a post: a strafe round it */
    pos[0]=0;pos[1]=-32;
    assert(!sim_sweep(&post,pos,0,&k,&yaw,&pitch) && !sim_sweep(&post,pos,1,&k,&yaw,&pitch));
    r=sim_orbit(&post,pos,1);
    assert(r.found && !r.crouched && r.ring==1 && (r.step==1 || r.step==-1) && r.stands<=2);
    /* only from the other side: the way to the left stopped by the crate, then round to the right to the north */
    pos[0]=0;pos[1]=-32;sim_middle(&nook,mid);
    assert(!sim_sweep(&nook,pos,0,&k,&yaw,&pitch) && !sim_sweep(&nook,pos,1,&k,&yaw,&pitch));
    r=sim_orbit(&nook,pos,1);
    assert(r.found && r.blocked[1] && !r.blocked[0] && r.at[1]>mid[1] && r.step>=2);
    assert(!sim_blocked(&nook,r.at));
}
/* a target far above the eye (a flying creature 300 up, 140 off on the level: 65 degrees up): the views of the
 * automated aims reach it, as the player's own view does (89 up since PLAYER-LOOK-RANGE-ORIGINAL-76, 70 before); the
 * stand rule takes the player's whole range (until DBG-INTERACT-PLACE-POINT-CROUCH-74 60 up: a step back where the
 * player looks at it) */
static void high_target_checks(void){
    static const float eye[3]={0,0,40},racer[3]={140,0,340},overhead[3]={.001f,0,340},below[3]={.001f,0,-300};
    float yaw=0,pitch,want=(float)(-atan2(300,140)*180/3.14159265358979);
    AW_InteractView(eye,racer,&yaw,&pitch);assert(near(pitch,want,.05f) && pitch<-60);
    assert(near(AW_TpPitch(eye,racer),want,.05f));
    AW_InteractView(eye,overhead,&yaw,&pitch);assert(pitch==-AW_IX_VIEW_UP && pitch==-89);
    AW_InteractView(eye,below,&yaw,&pitch);assert(pitch==AW_IX_VIEW_DOWN && pitch==89);
    assert(AW_TpPitch(eye,overhead)==-AW_IX_VIEW_UP && AW_TpPitch(eye,below)==AW_IX_VIEW_DOWN);
    assert(AW_IX_TILT_UP==AW_IX_VIEW_UP && AW_IX_TILT_DOWN==AW_IX_VIEW_DOWN);
    assert(near(AW_IX_TILT_UP_TAN,(float)tan(89*3.14159265358979/180),.0001f));
    assert(near(AW_IX_TILT_DOWN_TAN,(float)tan(89*3.14159265358979/180),.0001f));
    /* within a reach that long (a spell's, 400) the place 140 off is good, not a step back; so is 100 off (71.6 up,
     * past Quake's 70 before PLAYER-LOOK-RANGE-ORIGINAL-76); 5 off is past 89 up (5.24 the least) */
    assert(AW_InteractStand(140,0,300,400,300)==AW_IX_STAND_OK);
    assert(AW_InteractStand(100,0,300,400,300)==AW_IX_STAND_OK);
    assert(AW_InteractStand(5.3f,0,300,400,300)==AW_IX_STAND_OK);
    assert(AW_InteractStand(5,0,300,400,300)==AW_IX_STAND_BACK);         /* 89.05 up: past the player's own view */
}
/* OPENING-HATCH-OUT-OF-REACH-DEV1-76: the prison ship's hatch (chargen_shipdoor, reference 397569, a load door: the use
 * reach 56, the walk's stop 32), placed at map prison, Interior, cell "Imperial Prison Ship", local 20 -7 84. The start
 * state is the new game's own, never a placed one: tests/macros/quests/main/seg_restart_ship.awdbg from dbg
 * completegamerestart, the player at the new game's spawn in the hold (the runs' "Interior spawn: 0 -35 -9" and
 * "15 -33 -9"), behind the guard to the hold's far end, and dbg interact chargen_shipdoor walk path (its line 51) from
 * local 29 64 -9, facing SE 152, P:0 (v0.0.75-dev11: 29 65 -9): the hold's floor, -9. The v0.0.76-dev1 run
 * (msq_r1_watch, quests/main/opening_restart_to_seyda) took a local route under it on that floor and stood at local
 * 25 23 -9, facing S 192, P:0: "its aim point 79 above the eye, 81 from the eye, beyond the use reach 56 by 25; not in
 * view (the view would tilt past its range, 70 up and 80 down; the line from the eye meets func_wall 65 short of it)",
 * the deck between, and ended "out of reach ... its aim point is 78 above the eye"; the grid route of 11 points up the
 * stairs ended at the room's point 14, where the v0.0.75-dev11 run (live_msq_r1) from the same start stood at local
 * 42 8 64, facing SW 246, P:-10, the hatch 14 from the eye, and used it. The path grid's points are at the feet; the eye
 * is 15 over the HUD's height (the lighthouse's numbers in stand_checks: HUD -24, eye -8.94). */
static void hatch_floor_checks(void){
    static const float landing_eye[3]={42,8,64+15.06f};
    float least,most,yaw=0,pitch,at[3],up=(float)(10*3.14159265358979/180);char words[256];
    /* on the hold's floor no place is good: 78 over the eye is past the reach 56 less its margin 8, at any tilt. Right
     * under it (nearer than the 89 degrees up allow, 1.4): not usable from this floor; further off on it, "nearer" (the
     * ground may change), never a good place. Where the run stood (80 from the eye, 17.9 on the level) was "not usable"
     * too while the view stopped at 70 up (28.4 the least) until PLAYER-LOOK-RANGE-ORIGINAL-76; the grid route is kept
     * all the same (AW_InteractGridToFloor below: the reach decides it, not the tilt) */
    assert(!AW_InteractStandBand(0,78,AW_IX_DOOR_REACH,32,&least,&most));
    assert(!AW_InteractStandBand(0,79,AW_IX_DOOR_REACH,32,&least,&most));
    assert(AW_InteractStand(0,0,78,AW_IX_DOOR_REACH,32)==AW_IX_STAND_OUT);
    assert(AW_InteractStand(1.3f,0,78,AW_IX_DOOR_REACH,32)==AW_IX_STAND_OUT);
    assert(AW_InteractStand(17.9f,0,78,AW_IX_DOOR_REACH,32)==AW_IX_STAND_NEARER);
    assert(AW_InteractStand(29.4f,0,78,AW_IX_DOOR_REACH,32)==AW_IX_STAND_NEARER);
    /* on the landing it is: 14 from the eye, the view 10 degrees up (dz 2.4, 13.8 on the level) */
    at[0]=landing_eye[0]-13.8f*(float)cos(up);at[1]=landing_eye[1];at[2]=landing_eye[2]+14*(float)sin(up);
    AW_InteractView(landing_eye,at,&yaw,&pitch);assert(near(pitch,-10,.6f));
    assert(AW_InteractStand(13.8f*(float)cos(up),0,at[2]-landing_eye[2],AW_IX_DOOR_REACH,32)==AW_IX_STAND_OK);
    assert(AW_InteractStandBand(0,at[2]-landing_eye[2],AW_IX_DOOR_REACH,32,&least,&most) && least<1 && near(most,32,.01f));
    /* the rule: the hold's floor cannot use it, the landing can: the grid route is kept, never the local route under it
     * (up to this fix the two were weighed, 785 by the grid against 72 by the local route, and the local route won) */
    assert(AW_InteractGridToFloor(0,78,0,at[2]-landing_eye[2],AW_IX_DOOR_REACH,32)==1);
    assert(AW_InteractGridToFloor(0,79,0,at[2]-landing_eye[2],AW_IX_DOOR_REACH,32)==1);
    /* the eye on the landing 73 over the hold's (64 against -9): the same aim point 5 over it there, still kept */
    assert(AW_InteractGridToFloor(0,78,0,78-73,AW_IX_DOOR_REACH,32)==1);
    /* weighed as before: both floors can (a shelf 30 up, the grid ending on the same floor), or neither can (then the
     * stand at the walk's end names it) */
    assert(AW_InteractGridToFloor(0,30,0,30,THING_REACH,THING_STOP)==0);
    assert(AW_InteractGridToFloor(0,-10,0,-10,THING_REACH,THING_STOP)==0);
    assert(AW_InteractGridToFloor(0,78,0,78,AW_IX_DOOR_REACH,32)==0);
    assert(AW_InteractGridToFloor(0,78,0,-90,AW_IX_DOOR_REACH,32)==0);
    /* below as above: a trapdoor 90 under the eye, the grid's last point on the floor under it (20 below the eye there) */
    assert(AW_InteractGridToFloor(0,-90,0,-20,THING_REACH,THING_STOP)==1);
    /* the line: the reach less its margin (48 for a door) is the most height any place on a floor can use; 47 up is open
     * (89 up from 0.8 on the level, the reach ends at 9.7; closed by the tilt while it stopped at 70 up, 17.1, until
     * PLAYER-LOOK-RANGE-ORIGINAL-76); 47.999 up is closed by the tilt (0.84 against the reach's 0.31) unless the box's
     * half width reaches */
    assert(AW_InteractGridToFloor(0,48,0,5,AW_IX_DOOR_REACH,32)==1);
    assert(AW_InteractGridToFloor(8,48,0,5,AW_IX_DOOR_REACH,32)==1);
    assert(AW_InteractGridToFloor(0,47,0,5,AW_IX_DOOR_REACH,32)==0);
    assert(AW_InteractGridToFloor(0,47.999f,0,5,AW_IX_DOOR_REACH,32)==1);
    assert(AW_InteractGridToFloor(8,47.999f,0,5,AW_IX_DOOR_REACH,32)==0);
    /* the words of the end, so a refusal says why no place on this floor fits */
    AW_InteractBandWords(0,78,AW_IX_DOOR_REACH,32,words,(int)sizeof(words));
    assert(!strcmp(words,"the stand band on this floor is empty: its aim point 78 above the eye is past the use reach 56 "
                         "less its margin 8"));
    AW_InteractBandWords(0,47.999f,AW_IX_DOOR_REACH,32,words,(int)sizeof(words));
    assert(!strcmp(words,"the stand band on this floor is empty: the view tilts to its aim point 48 above the eye only "
                         "from 1 away on the level (89 up at most), and the use reach 56 less its margin 8 ends at 0"));
    AW_InteractBandWords(0,47,AW_IX_DOOR_REACH,32,words,(int)sizeof(words));
    assert(!strcmp(words,"the stand band on this floor: 1 to 10 from it on the level"));
    AW_InteractBandWords(0,-45,THING_REACH,THING_STOP,words,(int)sizeof(words));
    assert(!strcmp(words,"the stand band on this floor is empty: its aim point 45 below the eye is past the use reach 48 "
                         "less its margin 8"));
    AW_InteractBandWords(0,at[2]-landing_eye[2],AW_IX_DOOR_REACH,32,words,(int)sizeof(words));
    assert(!strcmp(words,"the stand band on this floor: 0 to 32 from it on the level"));   /* 2.4 up: 0.04 at 89 up */
    assert(AW_InteractBandWords(0,78,AW_IX_DOOR_REACH,32,words,8)==7 && strlen(words)==7);
}
/* INTERACT-WAISTWORKS-DOOR-NO-WAY-76, the main quest's walk to the Lower Waistworks door of Vivec's Foreign Quarter
 * (ex_velothi_loaddoor_01, reference 186512) on the v0.0.76-dev2 build's collision, town-local map units: its use box
 * (the build's door bank) x -106.55 to -105.48, y 2990.62 to 3022.19, z 447.93 to 495.61, middle -106.01 3006.41;
 * the walkway's floor 448.2 (the box's middle 464.8); the canton's entrance piece ex_vivec_ent_b_01 (reference 196228)
 * stops the player's box at x -70.7, 34.8 from the box and 35.3 from its middle; the grid route ends at cell 3,-10
 * point 157, -58 3015, 48.8 from the middle. Since 548ca76b9 (the local route in every path walk) the stretch from
 * there was planned to within the walk's stop (32) of the middle: no place on the walkway is, no lattice had a way,
 * and the walk ended blocked at local -59 3004 464, facing N 006, tilt 0 (v0.0.76-dev2 image). The local route to a
 * measured box ends within the use reach less its margin at the height of its point nearest the eye (the box spans
 * every eye on the walkway: 0 over it), as the use measures it; the walk on stalls at the entrance piece within it. */
static void waistworks_door_checks(void){
    static const float lo[2]={-106.55f,2990.62f},hi[2]={-105.48f,3022.19f},wall_x=-70.7f,p157[2]={-58,3015};
    float mid[2],door=AW_InteractUseReach(0,1,48),reach,dz,least,most,x;
    mid[0]=(lo[0]+hi[0])*.5f;mid[1]=(lo[1]+hi[1])*.5f;
    assert(near(door,56,.001f));
    reach=AW_InteractLocalReach(0,door,32);
    assert(near(reach,48,.001f));
    /* every place on the walkway is at x -70.7 or east of it: more than the stop from the middle, within the reach */
    assert(wall_x-mid[0]>32 && near(wall_x-mid[0],35.3f,.05f) && wall_x-mid[0]<=reach);
    assert(near(wall_x-hi[0],34.8f,.05f) && wall_x-hi[0]<=door-AW_IX_REACH_MARGIN);
    /* the grid route's last point: beyond the reach, so a plan is made, a short one */
    x=(float)sqrt((p157[0]-mid[0])*(p157[0]-mid[0])+(p157[1]-mid[1])*(p157[1]-mid[1]));
    assert(near(x,48.8f,.05f) && x>reach);
    /* where the walk stalls there the stand rule says nearer (beyond the stop on the level), so it ends by its stall
     * within the use reach less its margin (aw_interact.c walk_frame), or the focus (stall_use) */
    assert(AW_InteractStand(wall_x-hi[0],0,0,door,32)==AW_IX_STAND_NEARER);
    assert(AW_InteractStallUse(AW_IX_STALLED,wall_x-hi[0],door,1));
    /* the same rule over the height: the level part of the reach less its margin, never less than the stop; the stop
     * where no place on this floor is within it (the hatch, 78 over the eye; 47 up; 45 under a thing's) */
    assert(near(AW_InteractLocalReach(30,door,32),(float)sqrt(48*48-30*30),.01f));
    assert(near(AW_InteractLocalReach(-30,door,32),(float)sqrt(48*48-30*30),.01f));
    assert(near(AW_InteractLocalReach(40,door,32),32,.001f));
    assert(near(AW_InteractLocalReach(78,door,32),32,.001f));
    assert(near(AW_InteractLocalReach(47,door,32),32,.001f));
    assert(near(AW_InteractLocalReach(48,door,32),32,.001f));
    assert(near(AW_InteractLocalReach(-45,THING_REACH,THING_STOP),THING_STOP,.001f));
    assert(near(AW_InteractLocalReach(0,THING_REACH,THING_STOP),40,.001f));
    assert(near(AW_InteractLocalReach(0,AW_IX_TALK_REACH,48),64,.001f));
    assert(near(AW_InteractLocalReach(0,door,0),48,.001f) && near(AW_InteractLocalReach(90,door,-5),0,.001f));
    assert(near(AW_InteractLocalReach((float)NAN,door,32),32,.001f) && near(AW_InteractLocalReach(0,(float)NAN,32),32,.001f));
    /* never nearer than the stand band's own places: each good place on this floor is within the route's end */
    for(dz=-50;dz<=50;dz+=2.5f)
        if(AW_InteractStandBand(0,dz,door,32,&least,&most))assert(most<=AW_InteractLocalReach(dz,door,32)+.001f);
}
/* INTERACT-WAISTWORKS-DOOR-NO-WAY-76, the walk begun near its door: Arkngthand's outer door (door_dwrv_double00,
 * reference 83130) on v0.0.78-dev3, map vf0944, Exterior, cell 0,-2: the route's last point walked at local 1874 -811
 * 933 (facing S 184, tilt 0), 68 from the use box's middle 1876 -879; the nearest place a plan stood on, 1882 -835,
 * is 44.4 from it. Its first plan, made in the WALK stage, ended within the walk's stop (32): none was */
static void arkngthand_door_checks(void){
    float door=AW_InteractUseReach(0,1,48),room=AW_InteractLocalReach(0,door,32),nearest=44.4f;
    assert(near(room,48,.001f) && nearest<=room && nearest>32);
    assert(near(AW_InteractLocalEnd(1,68,room,32),room,.001f));      /* begun near it, or stalled out of reach */
    assert(near(AW_InteractLocalEnd(0,68,room,32),room,.001f));      /* from the grid route's end, as before */
    assert(near(AW_InteractLocalEnd(0,40,room,32),room,.001f));
    assert(near(AW_InteractLocalEnd(1,nearest,room,32),32,.001f));   /* within it and stalled: a way round */
    assert(near(AW_InteractLocalEnd(1,room,room,32),32,.001f));
}
/* GOTO-NO-DROP-TO-LOWER-FLOOR-76: the main quest's walk from Divayth Fyr's floor to the Onyx Hall's door (map
 * ri7f818982ea, Interior, base game, "Tower of Tel Fyr, Hall of Fyr"; reference 370712, its use box 3582.52 to 3613.48
 * high), used with a door's reach 56 and the walk's stop 32. On v0.0.76-dev2 the walk ended out of reach on the floor
 * above it, at local 972 1005 3729 (the box's middle), facing S 201, the eye 28.5 over it and the aim point 144 below
 * the eye. The fall rule: the original's settings (aw_move_rules.c AW_MoveFallDamage, AW_MoveFallHealthLoss), as
 * aw_move.c AW_MoveFallLoss gives it the player's Acrobatics, the Jump effect and his fatigue */
static float fall_loss(void *ctx,float height){
    const float *who=(const float *)ctx;   /* Acrobatics, the Jump effect, fatigue, its maximum */
    aw_move_settings_t set;aw_move_inputs_t in;
    AW_MoveSettingsDefault(&set);memset(&in,0,sizeof(in));in.fatigue=who[2];in.fatigue_max=who[3];
    return AW_MoveFallHealthLoss(AW_MoveFallDamage(&set,height,who[0],who[1]),AW_MoveFatigueTerm(&set,&in));
}
static void drop_checks(void){
    const float box_lo=3582.52469f,box_hi=3613.47532f,over=28.5f;
    float lo,hi,least,most,fall,who[4]={15,0,200,200};
    /* on the floor above no place can use it, and it lies below: the plans take drops; not for a target in the band,
     * nor one above (the hatch over the hold is the grid route's: floor_grid) */
    assert(AW_InteractDropWanted(0,-144,AW_IX_DOOR_REACH,32));
    assert(!AW_InteractDropWanted(0,-20,AW_IX_DOOR_REACH,32));
    assert(!AW_InteractDropWanted(0,78,AW_IX_DOOR_REACH,32));
    /* the eye heights it is used from: its bottom less the most the view tilts up to within the reach, its top plus
     * the most it tilts down to; just inside each edge the band holds a place, just past it none */
    assert(AW_InteractDropWindow(0,box_lo,box_hi,AW_IX_DOOR_REACH,32,&lo,&hi));
    printf("aga_goto_test: the Hall of Fyr's door is used from an eye at %.2f to %.2f (the box's middle %.2f to %.2f)\n",
           lo,hi,lo-over,hi-over);
    /* the most height used: 47.99 at the look range's 89 (PLAYER-LOOK-RANGE-ORIGINAL-76; 45.1 up and 47.3 down at 70 and
     * 80 before: 3537.42 to 3660.75) */
    assert(near(lo,3534.53f,.05f) && near(hi,3661.47f,.05f));
    assert(AW_InteractStandBand(0,box_lo-(lo+0.05f),AW_IX_DOOR_REACH,32,&least,&most));
    assert(!AW_InteractStandBand(0,box_lo-(lo-0.05f),AW_IX_DOOR_REACH,32,&least,&most));
    assert(AW_InteractStandBand(0,box_hi-(hi-0.05f),AW_IX_DOOR_REACH,32,&least,&most));
    assert(!AW_InteractStandBand(0,box_hi-(hi+0.05f),AW_IX_DOOR_REACH,32,&least,&most));
    /* where the walk stood is out of it, the floor under the overhang (its box's middle at 3599) in it */
    assert(3729+over>hi && 3599+over>=lo && 3599+over<=hi);
    /* a point (LO = HI); none when the reach is within its margin */
    assert(AW_InteractDropWindow(0,100,100,AW_IX_DOOR_REACH,32,&lo,&hi) && lo<100 && hi>100);
    assert(!AW_InteractDropWindow(0,100,100,AW_IX_REACH_MARGIN,32,&lo,&hi) && lo>hi);
    /* the deepest fall he survives (original units, a landing leaving 1 health): the drop here, 129 map units (516
     * of the original's), costs a character of Acrobatics 15 at full fatigue a few points; the ledge's 80 (324) and its
     * 51 (199) nothing, under fFallDamageDistanceMin (400) */
    fall=fall_loss(who,129/0.25f);
    printf("aga_goto_test: a fall of 516 original units costs %.2f health (Acrobatics 15, fatigue full); 324: %.2f\n",
           fall,fall_loss(who,324));
    assert(fall>0 && fall<10 && fall_loss(who,324)==0 && fall_loss(who,199)==0);
    most=AW_InteractDropMost(fall_loss,who,50,2048);
    printf("aga_goto_test: with 50 health he survives a fall of %.1f original units\n",most);
    assert(most>516 && most<2048 && near(50-fall_loss(who,most),AW_IX_DROP_SPARE,0.05f));
    most=AW_InteractDropMost(fall_loss,who,fall+0.5f,2048);   /* that landing would leave him under 1 */
    assert(most<516 && most>400);
    assert(AW_InteractDropMost(NULL,who,50,2048)==2048);           /* god mode: no fall damage */
    assert(AW_InteractDropMost(fall_loss,who,0.5f,2048)==0);       /* under the spare already */
    assert(AW_InteractDropMost(fall_loss,who,1000,2048)==2048);    /* every fall looked for survived */
}
/* DBG-TP-DOOR-REACH-MISMATCH-74, a v0.0.74-dev5 run in Andrano Ancestral Tomb (map ri8c361151ce): after the teleport
 * fallback the player stood at local 220 1430 3456, facing E 090 P:-11, knocked down (his eye near the floor, looking up
 * 11 degrees at the door's point 248 1430 3450). dbg tp id gave the door in_velothismall_ndoor_01 (reference 332331)
 * 16.1 from the eye, the box's entry from the eye; the face then gave 49, out of reach (48): the distance to the
 * crosshair point it tried last (the middle of the box's top), less the half width of the first. The door's box here is
 * built to give the run's three numbers (16.1, the point 248 1430 3450, 49), not read from the room: the box where the
 * line enters it is the one measure (aw_interact.c reach_of, aw_tpplaces.c tpid_aim), whatever point the face tries. */
static void door_reach_checks(void){
    float lo[3]={236,1406,3438},hi[3]={260,1454,3493},centre[3],axis[3][3],down_eye[3]={220,1430,3444.6f};
    float up_eye[3]={220,1430,3472},aim[3],point[3],in,seg[3],length,flat,half,old;int k;
    AW_BoxFromBounds(lo,hi,centre,axis);
    /* knocked down: the point dbg tp id faced and its 16.1 */
    in=AW_BoxAim(down_eye,centre,(const float (*)[3])axis,aim);
    assert(near(aim[0],248,.01f) && near(aim[1],1430,.01f) && near(aim[2],3450,.01f));
    assert(near(in,16.1f,.5f) && in<48);
    assert(near(AW_TpPitch(down_eye,aim),-11,.5f));
    /* the old face: its half width from that first point (box_aim), then the reach to each crosshair point */
    for(k=0;k<3;k++)seg[k]=aim[k]-down_eye[k];
    length=(float)sqrt(seg[0]*seg[0]+seg[1]*seg[1]+seg[2]*seg[2]);flat=(float)sqrt(seg[0]*seg[0]+seg[1]*seg[1]);
    half=flat*(length-in)/length;
    assert(AW_InteractAimTry(lo,hi,down_eye,AW_IX_AIM_TRIES-1,point));
    old=AW_TpReach(down_eye,point,half);
    assert((long)old==49 && old>48);                                     /* "out of reach: 49 from the eye" */
    /* the old measure moved with the crosshair point (the box's middle: 26, in reach), the box's entry does not */
    assert(AW_InteractAimTry(lo,hi,down_eye,0,point) && (long)AW_TpReach(down_eye,point,half)==26);
    /* up again, from the standing eye: level with its middle band, the near face 16 away, in reach */
    in=AW_BoxAim(up_eye,centre,(const float (*)[3])axis,aim);
    assert(near(in,16,.01f) && near(aim[2],3472,.01f) && in<48);
}

/* ---- what a use changed ---- */
static aw_ix_seen_t seen(int screen,const char *scene,long items,int gone,int movers,int door){
    aw_ix_seen_t s;
    memset(&s,0,sizeof(s));
    s.screen=screen;s.scene=AW_InteractHash(scene);s.items=items;s.gone=gone;s.movers=movers;s.door=door;
    return s;
}
/* DBG-INTERACT-NOTICE-READS-NOTHING-74: the Stone of Erlendr (Act_BM_stone_erlendr, reference 2111068, Brodir Grove
 * on Solstheim, map sl0066): its script casts "stone_erlendr" (Fortify Attribute, Speed, 10 points, 180 s, on touch)
 * on the player and shows "You have been granted the gift of Erlendr's speed." in a MessageBox without buttons, which
 * the game shows as a fading notice, not a window. Before, the use read "failed: nothing happened" (the v0.0.74-dev8
 * sweep's console: the notice up, no window, other scene, item, mover or door changed in 4 s). */
static aw_ix_fx_t fx(int effect,int arg,int source,float magnitude,float left){
    aw_ix_fx_t f;
    memset(&f,0,sizeof(f));
    f.effect=(short)effect;f.arg=(short)arg;f.source=source;f.magnitude=magnitude;f.left=left;
    return f;
}
static void notice_checks(void){
    aw_ix_seen_t b=seen(AW_IX_SCREEN_GAME,"sl0066",-1,0,0,-1),n,m;unsigned bits;int which[4];char out[200];
    const char *gift="You have been granted the gift of Erlendr's speed.";
    /* a notice alone: the outcome is the notice, not nothing happened; it ends no watch */
    b.notices=7;
    n=b;n.notices=8;bits=AW_InteractChanges(&b,&n);
    assert(bits==AW_IX_NOTICE && AW_InteractMain(bits)==AW_IX_NOTICE && !strcmp(AW_InteractOutcome(bits),"notice"));
    assert(strcmp(AW_InteractOutcome(AW_InteractMain(bits)),"nothing happened") && !AW_InteractFinal(bits));
    assert(!(bits&~AW_IX_QUIET));
    /* the stone's cast: a magic effect new on the player, told after the notice */
    n.fx_count=1;n.fx[0]=fx(79,4,1234,10,179.8f);bits=AW_InteractChanges(&b,&n);
    assert(bits==(AW_IX_NOTICE|AW_IX_EFFECT) && AW_InteractMain(bits)==AW_IX_NOTICE && !AW_InteractFinal(bits));
    assert(!strcmp(AW_InteractOutcome(AW_IX_EFFECT),"magic effect on the player"));
    assert(AW_InteractNewEffects(&b,&n,which,4)==1 && which[0]==0);
    m=b;m.fx_count=1;m.fx[0]=n.fx[0];bits=AW_InteractChanges(&b,&m);
    assert(bits==AW_IX_EFFECT && AW_InteractMain(bits)==AW_IX_EFFECT && !AW_InteractFinal(bits));
    /* an effect on the player before the use, running down: no change; the same spell cast again (its whole time
     * again): new; a constant one (a worn item's, -1) on both sides: no change; another source of the same effect:
     * new; an effect gone: no change */
    b.fx_count=2;b.fx[0]=fx(79,4,1234,10,50);b.fx[1]=fx(83,8,-1,5,-1);
    n=b;n.fx[0].left=49.5f;assert(!AW_InteractChanges(&b,&n));
    n=b;n.fx[0].left=180;assert(AW_InteractChanges(&b,&n)==AW_IX_EFFECT);
    n=b;n.fx_count=3;n.fx[2]=fx(79,4,99,10,180);
    assert(AW_InteractChanges(&b,&n)==AW_IX_EFFECT && AW_InteractNewEffects(&b,&n,which,4)==1 && which[0]==2);
    n=b;n.fx[2]=fx(79,0,1234,10,180);n.fx_count=3;assert(AW_InteractNewEffects(&b,&n,NULL,0)==1);   /* Strength */
    n=b;n.fx_count=1;assert(!AW_InteractChanges(&b,&n));
    n=b;n.fx_count=AW_IX_FX+5;assert(AW_InteractNewEffects(&b,&n,NULL,0)==AW_IX_FX-2);            /* no reading past */
    /* nothing while a load is on, the notice included */
    n=b;n.notices=9;n.loading=1;assert(!AW_InteractChanges(&b,&n));
    /* the order: every outcome told before comes first, then the notice, then the effect */
    assert(AW_InteractMain(AW_IX_NOTICE|AW_IX_ITEM)==AW_IX_ITEM && AW_InteractMain(AW_IX_NOTICE|AW_IX_MESSAGE)==AW_IX_MESSAGE);
    assert(AW_InteractMain(AW_IX_EFFECT|AW_IX_LEVER)==AW_IX_LEVER && AW_InteractMain(AW_IX_EFFECT|AW_IX_NOTICE)==AW_IX_NOTICE);
    assert(AW_InteractMain(AW_IX_EFFECT|AW_IX_CLOSED)==AW_IX_CLOSED && AW_InteractMain(AW_IX_EFFECT)==AW_IX_EFFECT);
    assert(!strcmp(AW_InteractOutcome(AW_IX_NOTICE|AW_IX_EFFECT),"nothing happened"));
    /* an effect's words: the record's name with the attribute or skill in place of its word for it (the spell
     * windows' way), whole points, the seconds left or constant */
    AW_InteractEffectWords(79,"Fortify Attribute","Speed",10,179.6f,out,(int)sizeof(out));
    assert(!strcmp(out,"Fortify Speed 10 for 180 s"));
    AW_InteractEffectWords(83,"Fortify Skill","Athletics",5,30,out,(int)sizeof(out));
    assert(!strcmp(out,"Fortify Athletics 5 for 30 s"));
    AW_InteractEffectWords(0,"Water Breathing",NULL,0,60,out,(int)sizeof(out));
    assert(!strcmp(out,"Water Breathing for 60 s"));
    AW_InteractEffectWords(77,"Restore Fatigue","",2,-1,out,(int)sizeof(out));
    assert(!strcmp(out,"Restore Fatigue 2, constant"));
    AW_InteractEffectWords(12,"",NULL,5,10,out,(int)sizeof(out));
    assert(!strcmp(out,"effect 12 5 for 10 s"));
    AW_InteractEffectWords(79,"Fortify Attribute","Speed",10,180,out,12);
    assert(!strcmp(out,"Fortify Spe"));                                                  /* cut, ended */
    /* a notice's words: the text as shown, its line breaks as one space, at most AW_IX_NOTICE_TEXT characters */
    assert(AW_InteractNoticeWords(gift,out,(int)sizeof(out))==(int)strlen(gift) && !strcmp(out,gift));
    AW_InteractNoticeWords("\nFirst line.\n\nSecond line.\n",out,(int)sizeof(out));
    assert(!strcmp(out,"First line. Second line."));
    {char longer[400];int i;
     for(i=0;i<399;i++)longer[i]=(char)('a'+i%26);
     longer[399]=0;
     assert(AW_InteractNoticeWords(longer,out,(int)sizeof(out))==AW_IX_NOTICE_TEXT && !strcmp(out+AW_IX_NOTICE_TEXT-3,"..."));
     assert(!strncmp(out,longer,AW_IX_NOTICE_TEXT-3));
     longer[AW_IX_NOTICE_TEXT]=0;           /* exactly the most: whole, no dots */
     assert(AW_InteractNoticeWords(longer,out,(int)sizeof(out))==AW_IX_NOTICE_TEXT && !strcmp(out,longer));
     assert(AW_InteractNoticeWords(longer,out,10)==9 && !strcmp(out+6,"..."));}
    AW_InteractNoticeWords(NULL,out,(int)sizeof(out));
    assert(!out[0]);
}
/* DBG-INTERACT-SECOND-SAME-EFFECT-NOT-NEW-75: entries alike (the same effect, attribute or skill and source) are paired
 * one to one between the two looks; before, a second one was the first one's */
static void same_effect_checks(void){
    aw_ix_seen_t b=seen(AW_IX_SCREEN_GAME,"sl0066",-1,0,0,-1),n;int which[4],i;
    /* one, then two alike, the first with as much time left as the second (a paused world, or both in one frame): 1 new */
    b.fx_count=1;b.fx[0]=fx(75,-1,500,10,5);
    n=b;n.fx_count=2;n.fx[1]=fx(75,-1,500,10,5);
    assert(AW_InteractNewEffects(&b,&n,which,4)==1 && AW_InteractChanges(&b,&n)==AW_IX_EFFECT);
    /* the first run down: the new one is the one with the more time, wherever it stands in the list */
    n.fx[0].left=4;assert(AW_InteractNewEffects(&b,&n,which,4)==1 && which[0]==1);
    n.fx[0].left=5;n.fx[1].left=4;assert(AW_InteractNewEffects(&b,&n,which,4)==1 && which[0]==0);
    /* two, then two, both running down, in either order: none new */
    b.fx_count=2;b.fx[1]=fx(75,-1,500,10,3);
    n=b;assert(!AW_InteractNewEffects(&b,&n,which,4));
    n.fx[0].left=4;n.fx[1].left=2;assert(!AW_InteractNewEffects(&b,&n,which,4) && !AW_InteractChanges(&b,&n));
    n.fx[0].left=2;n.fx[1].left=4;assert(!AW_InteractNewEffects(&b,&n,which,4));
    n.fx[0].left=3;n.fx[1].left=3;assert(!AW_InteractNewEffects(&b,&n,which,4));
    n.fx[0].left=4;n.fx[1].left=4;assert(AW_InteractNewEffects(&b,&n,which,4)==1);   /* 4 and 4 of 5 and 3: one is new */
    /* two, then three with the first run down: 1 new, the one with the most time left */
    n=b;n.fx_count=3;n.fx[0].left=4;n.fx[1].left=2;n.fx[2]=fx(75,-1,500,10,5);
    assert(AW_InteractNewEffects(&b,&n,which,4)==1 && which[0]==2);
    /* the first over (gone) and one more taken: 1 new, though there are as many as before */
    n=b;n.fx[0].left=2;n.fx[1].left=5;assert(!AW_InteractNewEffects(&b,&n,which,4));   /* 5 may still be the first */
    b.fx[0].left=4;assert(AW_InteractNewEffects(&b,&n,which,4)==1 && which[0]==1);
    /* fifteen potions of a kind after two: thirteen new, each index once */
    b.fx[0].left=5;n=b;n.fx_count=15;for(i=0;i<15;i++)n.fx[i]=fx(75,-1,500,10,i<2?1.f:5.f);
    assert(AW_InteractNewEffects(&b,&n,which,4)==13 && which[0]==2 && which[1]==3 && which[2]==4 && which[3]==5);
    /* constant ones the same: a second ring of a kind is new; a constant one and one that runs out are never a pair */
    b.fx_count=1;b.fx[0]=fx(79,4,77,5,-1);n=b;n.fx_count=2;n.fx[1]=fx(79,4,77,5,-1);
    assert(AW_InteractNewEffects(&b,&n,which,4)==1);
    n.fx_count=1;assert(!AW_InteractNewEffects(&b,&n,which,4));
    n.fx[0].left=30;assert(AW_InteractNewEffects(&b,&n,which,4)==1);
    /* full lists of alike effects, both looks: none new, nothing read past the end */
    for(i=0;i<AW_IX_FX;i++){b.fx[i]=fx(75,-1,500,10,(float)(i+1));n.fx[AW_IX_FX-1-i]=fx(75,-1,500,10,(float)i+.5f);}
    b.fx_count=n.fx_count=AW_IX_FX+9;assert(!AW_InteractNewEffects(&b,&n,which,4));
    b.fx_count=0;assert(AW_InteractNewEffects(&b,&n,NULL,0)==AW_IX_FX);
}
static void change_checks(void){
    aw_ix_seen_t b=seen(AW_IX_SCREEN_GAME,"seyda-chim",-1,0,0,-1),n;unsigned bits;
    /* the screen names of the remote console */
    assert(AW_InteractScreen("game")==AW_IX_SCREEN_GAME && AW_InteractScreen("dialogue")==AW_IX_SCREEN_DIALOGUE);
    assert(AW_InteractScreen("container")==AW_IX_SCREEN_CONTAINER && AW_InteractScreen("book")==AW_IX_SCREEN_BOOK);
    assert(AW_InteractScreen("messagebox")==AW_IX_SCREEN_MESSAGEBOX && AW_InteractScreen("console")==AW_IX_SCREEN_OTHER);
    assert(AW_InteractScreen(NULL)==AW_IX_SCREEN_OTHER);
    /* OPENING-PLAYED-FROM-RESTART-75: the hatch walk of the opening (map prison, Interior, "Imperial Prison Ship",
     * local 32 54 43, facing S 164, P:0): the tutorial box of CharGenCustomsDoor (reference 397569) holds the walk; the
     * console, a dialogue, a book, another scene or the player's death do not (they interrupt it as before); a stage
     * that does not walk (the facing, the use's watch) waits for the keys as before */
    assert(AW_InteractBoxHold(1,AW_InteractScreen("messagebox"),1,1)==1);
    assert(AW_InteractBoxHold(1,AW_InteractScreen("console"),1,1)==0);
    assert(AW_InteractBoxHold(1,AW_InteractScreen("dialogue"),1,1)==0);
    assert(AW_InteractBoxHold(1,AW_InteractScreen("book"),1,1)==0);
    assert(AW_InteractBoxHold(1,AW_InteractScreen("game"),1,1)==0);
    assert(AW_InteractBoxHold(1,AW_InteractScreen("messagebox"),0,1)==0);
    assert(AW_InteractBoxHold(1,AW_InteractScreen("messagebox"),1,0)==0);
    assert(AW_InteractBoxHold(0,AW_InteractScreen("messagebox"),1,1)==0);
    assert(AW_IX_BOX_WAIT>=30.0);
    /* PLAYTHROUGH-HEALTH-CHECK-REST-77: the walk attacked (seen on the Pi on v0.0.77-dev4: a cliff racer fought the
     * player on a dbg goto route on Molag Amur, cell 0,-2, global 1417 -12689 2196, and the walk walked on): a fighter
     * of the player's within the actors processing range (7168 of the original's units, equal within) holds a walking
     * stage of the run's own scene with the player alive and the keys in the game; a pure water creature only while the
     * player is in the water; one kept after a fight back of this walk, a stage that does not walk, another scene, the
     * player dead or the keys elsewhere (a window, the console) do not. Fails on the v0.0.77-dev4 code: no such rule */
    assert(AW_IX_FIGHT_RANGE==7168.0f);
    assert(AW_InteractFightBackDue(1,1,1,1,900,0,0,0)==1);                  /* the cliff racer, 900 units away */
    assert(AW_InteractFightBackDue(1,1,1,1,7168,0,0,0)==1 && !AW_InteractFightBackDue(1,1,1,1,7168.5f,0,0,0));
    assert(AW_InteractFightBackDue(1,1,1,1,0,0,0,0)==1 && !AW_InteractFightBackDue(1,1,1,1,-1,0,0,0));
    assert(!AW_InteractFightBackDue(1,1,1,1,900,1,0,0) && AW_InteractFightBackDue(1,1,1,1,900,1,1,0)==1);   /* water */
    assert(!AW_InteractFightBackDue(1,1,1,1,900,0,0,1));                    /* kept: not fought again on this walk */
    assert(!AW_InteractFightBackDue(0,1,1,1,900,0,0,0) && !AW_InteractFightBackDue(1,0,1,1,900,0,0,0));
    assert(!AW_InteractFightBackDue(1,1,0,1,900,0,0,0) && !AW_InteractFightBackDue(1,1,1,0,900,0,0,0));
    assert(AW_IX_REST_WAIT>=300.0 && AW_IX_FIGHT_KEPT>=4);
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
    /* PLAYTHROUGH-HEALTH-CHECK-REST-77 round 4: a bed's use opens the rest window: its outcome, a window that ends the
     * watch at once, told before a notice or an effect seen with it. Up to 0bb5cda68e "rest" read as OTHER: nothing
     * happened */
    assert(AW_InteractScreen("rest")==AW_IX_SCREEN_REST && AW_InteractScreen("wait")==AW_IX_SCREEN_OTHER);
    n=b;n.screen=AW_IX_SCREEN_REST;bits=AW_InteractChanges(&b,&n);
    assert(bits==AW_IX_REST && !strcmp(AW_InteractOutcome(bits),"rest window opened") && AW_InteractFinal(bits));
    n.notices=b.notices+1;bits=AW_InteractChanges(&b,&n);
    assert(bits==(AW_IX_REST|AW_IX_NOTICE) && AW_InteractMain(bits)==AW_IX_REST && !(AW_IX_REST&AW_IX_QUIET));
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
    b.door=1;assert(!AW_InteractChanges(&b,&n));b.door=n.door=0;assert(!AW_InteractChanges(&b,&n));   /* as it was */
    /* DBG-GOTO-HINGED-DOOR-NAMED-MAP-74: a leaf that turns, or is held part way, is neither: no change until it rests
     * (seen: "door opened" told with the leaf held against the player at the start of its turn) */
    assert(AW_InteractLeaf(0,0)==AW_IX_LEAF_SHUT && AW_InteractLeaf(.5f,0)==AW_IX_LEAF_SHUT);
    assert(AW_InteractLeaf(90,0)==AW_IX_LEAF_OPEN && AW_InteractLeaf(89.5f,0)==AW_IX_LEAF_OPEN);
    assert(AW_InteractLeaf(.6f,0)==AW_IX_LEAF_PART && AW_InteractLeaf(89.4f,0)==AW_IX_LEAF_PART);
    assert(AW_InteractLeaf(0,1)==AW_IX_LEAF_PART && AW_InteractLeaf(90,-1)==AW_IX_LEAF_PART);   /* at its turn's start */
    assert(AW_InteractLeaf(13.5f,1)==AW_IX_LEAF_PART && AW_InteractLeaf(76.5f,-1)==AW_IX_LEAF_PART);
    b.door=AW_IX_LEAF_SHUT;n.door=AW_IX_LEAF_PART;assert(!AW_InteractChanges(&b,&n));
    b.door=AW_IX_LEAF_OPEN;assert(!AW_InteractChanges(&b,&n));b.door=AW_IX_LEAF_PART;assert(!AW_InteractChanges(&b,&n));
    n.door=AW_IX_LEAF_OPEN;assert(AW_InteractChanges(&b,&n)==AW_IX_OPENED);   /* used while it stood part way */
    n.door=AW_IX_LEAF_SHUT;assert(AW_InteractChanges(&b,&n)==AW_IX_CLOSED);
    b.door=AW_IX_LEAF_NONE;n.door=AW_IX_LEAF_PART;assert(!AW_InteractChanges(&b,&n));
    /* a load in progress: nothing yet */
    b=seen(AW_IX_SCREEN_GAME,"seyda-chim",-1,0,0,-1);
    n=b;n.scene=AW_InteractHash("bmcaius");n.loading=1;assert(!AW_InteractChanges(&b,&n));
    /* INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75: the St. Olms Haunted Manor's load door 182002 (map voi010, Interior,
     * "Vivec, St. Olms Haunted Manor", local 208 -64 -128; in_velothismall_ndoor_01, lock 50) leads to 8145 -265 -427 in
     * its own room: its use loads voi010 again, and after the load the scene's name is the one before. A load the watch
     * saw since the use (LOADED) is the door used, as a door into another map is; while it loads, nothing yet; the
     * same scene with no load seen is still nothing (a use that changed nothing). Before, it said nothing happened. */
    b=seen(AW_IX_SCREEN_GAME,"voi010",-1,0,0,-1);
    n=b;assert(!AW_InteractChanges(&b,&n));
    n=b;n.loaded=1;n.loading=1;assert(!AW_InteractChanges(&b,&n));
    n=b;n.loaded=1;bits=AW_InteractChanges(&b,&n);
    assert(bits==AW_IX_DOOR_USED && !strcmp(AW_InteractOutcome(AW_InteractMain(bits)),"door used") &&
           AW_InteractFinal(bits));
    n=b;n.loaded=1;n.screen=AW_IX_SCREEN_DIALOGUE;
    assert(AW_InteractChanges(&b,&n)==(AW_IX_DOOR_USED|AW_IX_DIALOGUE) &&
           AW_InteractMain(AW_InteractChanges(&b,&n))==AW_IX_DOOR_USED);
    n=b;n.scene=AW_InteractHash("vivec_city");n.loaded=1;assert(AW_InteractChanges(&b,&n)==AW_IX_DOOR_USED);
    /* several: the one told first, in order (another scene, a window, the item, a mover, the door, a message box) */
    assert(AW_InteractMain(AW_IX_LEVER|AW_IX_DIALOGUE)==AW_IX_DIALOGUE);
    assert(AW_InteractMain(AW_IX_DIALOGUE|AW_IX_DOOR_USED)==AW_IX_DOOR_USED);
    assert(AW_InteractMain(AW_IX_OPENED|AW_IX_LEVER)==AW_IX_LEVER);
    assert(AW_InteractMain(AW_IX_MESSAGE|AW_IX_ITEM)==AW_IX_ITEM);
    n=b;n.screen=AW_IX_SCREEN_DIALOGUE;n.movers=2;
    assert(AW_InteractChanges(&b,&n)==(AW_IX_DIALOGUE|AW_IX_LEVER));
    assert(!AW_InteractFinal(AW_IX_ITEM|AW_IX_LEVER|AW_IX_OPENED|AW_IX_CLOSED) && !AW_InteractFinal(0));
    assert(!strcmp(AW_InteractOutcome(3),"nothing happened"));                     /* two bits: no one outcome */
    notice_checks();
    same_effect_checks();
    /* INTERACT-DOOR-WINDOW-LONG-FRAME-74: the watch counts a frame at most AW_IX_FRAME_CAP. A use whose own frame
     * took 4.307 s (one script tick on a 64 MB replay) has spent 0.1 s of the watch, and the frames after it still
     * get the rest: at 50 frames a second, 195 more; the clock's rule had ended it at the first look */
    {double w=AW_InteractWatchStep(4.307);int frames=0;
     assert(w==AW_IX_FRAME_CAP && AW_InteractWatchStep(0.02)==0.02 && AW_InteractWatchStep(0.1)==0.1);
     assert(AW_InteractWatchStep(0)==0 && AW_InteractWatchStep(-0.5)==0);
     while(w<AW_IX_WATCH_SECONDS-1e-9){w+=AW_InteractWatchStep(0.02);frames++;}
     assert(frames==195);
     /* a slow machine at 5 frames a second: each counts 0.1 s, so 40 frames, as the game's own clock steps */
     for(w=0,frames=0;w<AW_IX_WATCH_SECONDS-1e-9;frames++)w+=AW_InteractWatchStep(0.2);
     assert(frames==40);}
}

/* ---- a being a script moved (DBG-INTERACT-MOVED-ACTOR-HOME-PLACEMENT-75) ---- */
/* Caius Cosades' orders (Morrowind.esm, INFO 256041812384511341) move Mehra Milo (reference 294923, placed in the Library
 * of Vivec) by PositionCell into the Ministry of Truth's Holding Cells; the run looks for her there, never in the
 * Library, and never teleports to her placement (the two rooms' stable numbers stand for any two rooms) */
#define LIBRARY 2311L
#define HOLDING_CELLS 2077L
static void moved_checks(void){
    /* not moved: its placement row, as before (and an object is never a moved being) */
    assert(AW_InteractMovedTarget(1,0,0,HOLDING_CELLS,1)==AW_IX_MOVED_NO);
    assert(AW_InteractMovedTarget(0,1,HOLDING_CELLS,HOLDING_CELLS,1)==AW_IX_MOVED_NO);
    /* moved into the scene in play and alive there: the edict here is the target */
    assert(AW_InteractMovedTarget(1,1,HOLDING_CELLS,HOLDING_CELLS,1)==AW_IX_MOVED_HERE);
    /* moved here, not alive in the scene now: the run ends */
    assert(AW_InteractMovedTarget(1,1,HOLDING_CELLS,HOLDING_CELLS,0)==AW_IX_MOVED_GONE);
    /* moved elsewhere: the run ends, also when the player stands in its first place (the Library) */
    assert(AW_InteractMovedTarget(1,1,HOLDING_CELLS,LIBRARY,0)==AW_IX_MOVED_AWAY);
    assert(AW_InteractMovedTarget(1,1,HOLDING_CELLS,LIBRARY,1)==AW_IX_MOVED_AWAY);
    /* outdoors is room 0: moved outdoors and the outdoors in play, or a room in play */
    assert(AW_InteractMovedTarget(1,1,0,0,1)==AW_IX_MOVED_HERE);
    assert(AW_InteractMovedTarget(1,1,0,HOLDING_CELLS,1)==AW_IX_MOVED_AWAY);
    assert(AW_InteractMovedTarget(1,1,HOLDING_CELLS,0,1)==AW_IX_MOVED_AWAY);
}

/* DBG-GOTO-HINGED-DOOR-NAMED-MAP-74: a hinged door in the walk's way, met as a player meets one. A room's door is a
 * placement of its map, so the walk named it the map and stopped (v0.0.75-dev2):
 * Arrille's Tradehouse, map tradehouse, Interior, "Seyda Neen, Arrille's Tradehouse", local -2 -17 112 facing S 176,
 * tilt 0, the hinged door 331481, lock 40, its key key_arrile; the Samarys Ancestral Tomb, map ri84f3427b6b, Interior,
 * local 78 118 16 facing E 081, tilt 0, the hinged door 167475, not locked */
static void way_door_checks(void){
    char w[256];aw_ix_door_t d;float turn,tilt,seen[AW_IX_WAYDOOR_AIMS][2];int k,j;
    /* the door stopped the box when the box meets it no later than the map's trace stops */
    assert(AW_InteractDoorFirst(.195f,.195f) && AW_InteractDoorFirst(.21f,.195f) && AW_InteractDoorFirst(0,0));
    assert(!AW_InteractDoorFirst(.22f,.195f) && !AW_InteractDoorFirst(.5f,.1f));
    /* the Samarys door: shut, not locked, no trap: the use key */
    assert(AW_InteractDoorNext(0,0,1,0,0)==AW_IX_WAYDOOR_USE);
    /* Arrille's: shut, lock 40, its key not carried: the walk stops there (its key carried or god mode: passes, the key) */
    assert(AW_InteractDoorNext(0,0,0,0,0)==AW_IX_WAYDOOR_LOCKED);
    /* an armed trap his use would spring: never by the walk; locked and trapped: the lock first */
    assert(AW_InteractDoorNext(0,0,1,1,0)==AW_IX_WAYDOOR_TRAPPED && AW_InteractDoorNext(0,0,0,1,0)==AW_IX_WAYDOOR_LOCKED);
    /* closing: the use turns it back; opening: watched; open and still: gone round as anything else in the way */
    assert(AW_InteractDoorNext(40,-1,1,0,1)==AW_IX_WAYDOOR_USE);
    assert(AW_InteractDoorNext(40,1,1,0,1)==AW_IX_WAYDOOR_WAIT && AW_InteractDoorNext(10,1,0,1,9)==AW_IX_WAYDOOR_WAIT);
    assert(AW_InteractDoorNext(90,0,1,0,0)==AW_IX_WAYDOOR_PASS && AW_InteractDoorNext(90,0,0,1,0)==AW_IX_WAYDOOR_PASS);
    assert(AW_InteractDoorNext(AW_IX_WAYDOOR_OPEN,0,1,0,0)==AW_IX_WAYDOOR_PASS);
    assert(AW_InteractDoorNext(AW_IX_WAYDOOR_OPEN-.01f,0,1,0,0)==AW_IX_WAYDOOR_USE);
    /* the use key AW_IX_WAYDOOR_USES times at most */
    assert(AW_InteractDoorNext(0,0,1,0,AW_IX_WAYDOOR_USES-1)==AW_IX_WAYDOOR_USE);
    assert(AW_InteractDoorNext(0,0,1,0,AW_IX_WAYDOOR_USES)==AW_IX_WAYDOOR_TRIED);
    /* the words: the door by its name, reference, pose and lock, never the map */
    memset(&d,0,sizeof(d));d.name="Door";d.key="key_arrile";d.trap="";d.reference=331481;d.locked=1;d.level=40;
    AW_InteractDoorWords(&d,w,(int)sizeof(w));
    assert(!strcmp(w,"the hinged door Door (reference 331481), shut, locked: lock 40, its key key_arrile, not carried"));
    d.key_carried=1;AW_InteractDoorWords(&d,w,(int)sizeof(w));
    assert(!strcmp(w,"the hinged door Door (reference 331481), shut, locked: lock 40, its key key_arrile, carried"));
    memset(&d,0,sizeof(d));d.name="Door";d.reference=167475;
    assert(AW_InteractDoorWords(&d,w,(int)sizeof(w))==(int)strlen(w));
    assert(!strcmp(w,"the hinged door Door (reference 167475), shut, not locked"));
    d.amount=90;AW_InteractDoorWords(&d,w,(int)sizeof(w));
    assert(!strcmp(w,"the hinged door Door (reference 167475), open, not locked"));
    d.amount=34.6f;d.dir=1;AW_InteractDoorWords(&d,w,(int)sizeof(w));
    assert(!strcmp(w,"the hinged door Door (reference 167475), opening, 34 of 90 degrees open, not locked"));
    d.amount=20;d.dir=-1;AW_InteractDoorWords(&d,w,(int)sizeof(w));
    assert(!strcmp(w,"the hinged door Door (reference 167475), closing, 20 of 90 degrees open, not locked"));
    d.amount=18;d.dir=0;AW_InteractDoorWords(&d,w,(int)sizeof(w));
    assert(!strcmp(w,"the hinged door Door (reference 167475), 18 of 90 degrees open, not locked"));
    d.amount=0;d.trap="trap_frost00";AW_InteractDoorWords(&d,w,(int)sizeof(w));
    assert(!strcmp(w,"the hinged door Door (reference 167475), shut, not locked, trapped: trap_frost00"));
    d.trap=NULL;d.name=NULL;d.locked=1;d.level=50;AW_InteractDoorWords(&d,w,(int)sizeof(w));
    assert(!strcmp(w,"the hinged door Door (reference 167475), shut, locked: lock 50, no key"));
    d.story_lock=1;d.level=100;AW_InteractDoorWords(&d,w,(int)sizeof(w));
    assert(!strcmp(w,"the hinged door Door (reference 167475), shut, locked by the story") && !strstr(w,"the map"));
    /* a short buffer: cut, never past it */
    assert(AW_InteractDoorWords(&d,w,16)==15 && strlen(w)==15);
    /* the crosshair positions: from the way on, level, first; each a little to a side, up or down, within the view's
     * range, none twice; none past the last */
    for(k=0;k<AW_IX_WAYDOOR_AIMS;k++){
        assert(AW_InteractDoorAim(k,&turn,&tilt));
        assert(fabs(turn)<=45 && tilt<=AW_IX_VIEW_DOWN && tilt>=-AW_IX_VIEW_UP);
        if(!k)assert(turn==0 && tilt==0);
        for(j=0;j<k;j++)assert(seen[j][0]!=turn || seen[j][1]!=tilt);
        seen[k][0]=turn;seen[k][1]=tilt;
    }
    assert(!AW_InteractDoorAim(AW_IX_WAYDOOR_AIMS,&turn,&tilt) && !AW_InteractDoorAim(-1,&turn,&tilt));
}

/* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75, the v0.0.75-dev4 run of mechanics/spell-effects/levitate_ministry_ascent, and
 * INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75, the v0.0.75-dev5 runs of it and of
 * quests/main/from_caius_recalled_to_ministry_key: after the grid route the straight walk to the Hall of Wisdom's north
 * canton door ex_velothi_loaddoor_01 (reference 117172) stopped with the player at
 * map vivec_city, Exterior, cell 4,-12 (Ascadian Isles Region / Vivec, St. Olms), local 298 -1358 160, global 33963 -97592 643, facing SW 219, tilt 0,
 * 36 from the eye to the door's use box: "no nearer for a second and a half", round it once, then blocked, four times.
 * The box is the door's own use box, its door bank row (the scene's doors list of vivec_city, the row of reference
 * 117172 to Vivec, Hall of Wisdom); the eye is the player's eye there (his origin 160 plus his view height). The
 * entrance round the door (the Velothi entrance placement, reference 137141) is modelled as its two sides and the hood
 * over them, upright boxes read from the build's own collision of that placement: its east side's north face at y
 * -1365.5 from x 286 to 309, its west side the same from 235 to 257.6, the hood's underside at 179. A walk stopped short
 * is used from there only when the use key's own focus there is the door and it is within the use key's own reach for
 * it; from there it is not: every line from the eye to the box meets the entrance's east side first. */
static const float canton_lo[3]={256.0315f,-1388.1852f,143.7470f},canton_hi[3]={287.6033f,-1387.1125f,191.4305f};
static const sim_box_t canton_walls[3]={{{286,-1425,141},{309,-1365.5f,218},"the entrance's east side"},
                                        {{235,-1425,141},{257.6f,-1365.5f,218},"the entrance's west side"},
                                        {{235,-1425,179},{309,-1365.5f,218},"the entrance's hood"}};
/* the line from EYE to AIM: the first of the entrance's boxes it meets before the door's box, NULL none; *SHORT how far
 * short of AIM */
static const char *canton_line(const float *eye,const float *aim,float *short_by){
    sim_box_t door;float dir[3],len,t,best=-1,mine;int i,k;const char *what=NULL;
    for(k=0;k<3;k++){door.lo[k]=canton_lo[k];door.hi[k]=canton_hi[k];dir[k]=aim[k]-eye[k];}
    len=(float)sqrt(dir[0]*dir[0]+dir[1]*dir[1]+dir[2]*dir[2]);
    mine=ray_box(eye,dir,&door);
    for(i=0;i<3;i++)if((t=ray_box(eye,dir,&canton_walls[i]))>=0 && t<=1 && (best<0 || t<best)){best=t;what=canton_walls[i].name;}
    if(!what || (mine>=0 && mine<=best))return NULL;
    if(short_by)*short_by=(1-best)*len;
    return what;
}
static void stall_use_checks(void){
    float lo[3],hi[3],centre[3],axis[3][3],eye[3]={298,-1358,176.4f},back[3],aim[3],at,far_at,door,thing,being,short_by;
    aw_ix_walk_t w;double t;int k;
    for(k=0;k<3;k++){lo[k]=canton_lo[k];hi[k]=canton_hi[k];}
    AW_BoxFromBounds(lo,hi,centre,axis);
    at=AW_BoxAim(eye,centre,(const float (*)[3])axis,aim);
    assert(near(at,36,.6f));   /* the run's 36 */
    /* the use key's focus there is not the door: the line to its aim point meets the entrance's east side 27 short of
     * it, past the 16 the use key's focus allows short of a load door's box (aw_scene.c DOOR_USE_SLACK); so the stall
     * there is rightly no use, and its line says why */
    assert(canton_line(eye,aim,&short_by)!=NULL && !strcmp(canton_line(eye,aim,NULL),"the entrance's east side"));
    assert(short_by>16 && near(short_by,27.8f,1));
    for(k=1;k<AW_IX_AIM_TRIES;k++){   /* nor any of the face's aim points over the box */
        float other[3];
        if(!AW_InteractAimTry(lo,hi,eye,k,other))continue;
        assert(canton_line(eye,other,&short_by)!=NULL && short_by>16);
    }
    /* the use key's own reach: a door's 56 (aw_scene.c USE_DOOR_REACH, aw_hinged_door.c HD_REACH), a person's or
     * creature's 72 (USE_ACTOR_REACH), anything else the activate distance (the original's 192, 48 in map units) */
    door=AW_InteractUseReach(0,1,48);thing=AW_InteractUseReach(0,0,48);being=AW_InteractUseReach(1,0,48);
    assert(door==56 && door==AW_IX_DOOR_REACH && thing==48 && being==72 && being==AW_IX_TALK_REACH);
    /* DBG-INTERACT-REACH-IGNORES-TELEKINESIS-75: 5 feet of the player's Telekinesis add 27.5 (aw_activate.h, 22 game
     * units a foot, a quarter) to a thing's reach and a locked door's, never to a person's or an open load door's; no
     * effect, no change */
    {
        float extra=5*22.0f*.25f,far_thing=AW_InteractReachNow(0,0,thing,extra);
        assert(far_thing==75.5f && AW_InteractReachNow(0,0,door,extra)==83.5f);
        assert(AW_InteractReachNow(1,0,being,extra)==72 && AW_InteractReachNow(0,1,door,extra)==56);
        assert(AW_InteractReachNow(0,0,thing,0)==48 && AW_InteractReachNow(0,0,thing,-3)==48);
        /* a book 60 over the eye: no place on this level without the effect, a stand under the shelf with it; out of
         * the longer reach (80 over) it stays out */
        assert(AW_InteractStand(30,4,60,thing,32)!=AW_IX_STAND_OK && !AW_InteractStandBand(4,60,thing,32,&eye[0],&eye[1]));
        assert(AW_InteractStand(30,4,60,far_thing,32)==AW_IX_STAND_OK);
        assert(AW_InteractStand(30,4,80,far_thing,32)!=AW_IX_STAND_OK);
        /* a walk stopped 60 short: the focus asked there counts with the effect, never without it */
        assert(AW_InteractStallUse(AW_IX_STALLED,60,far_thing,1) && !AW_InteractStallUse(AW_IX_STALLED,60,thing,1) &&
               !AW_InteractStallUse(AW_IX_STALLED,60,far_thing,0) && !AW_InteractStallUse(AW_IX_STALLED,76,far_thing,1));
        eye[0]=298;eye[1]=-1358;
    }
    /* the walk there: the line blocked, no nearer for a second and a half: stalled, never arrived (as the run went) */
    AW_InteractWalkStart(&w,0);
    for(k=0,t=0;t<1.45;k++,t=k*.1)assert(AW_InteractWalkJudge(&w,at,-1,0,t)==AW_IX_GOING);
    assert(AW_InteractWalkJudge(&w,at,-1,0,1.5)==AW_IX_STALLED);
    /* within the door's reach with the use key's focus on it from there: used from there */
    assert(AW_InteractStallUse(AW_IX_STALLED,at,door,1));
    /* the focus another's there (the entrance's side, as at the canton door, or nothing): the stall goes on (the
     * door's front next, door_front_checks) */
    assert(!AW_InteractStallUse(AW_IX_STALLED,at,door,0));
    /* stopped further back on the same line, beyond the reach: never, whatever the focus */
    for(k=0;k<3;k++)back[k]=eye[k]+(eye[k]-aim[k])*.7f;
    far_at=AW_BoxAim(back,centre,(const float (*)[3])axis,aim);
    assert(far_at>door && !AW_InteractStallUse(AW_IX_STALLED,far_at,door,1));
    /* a walk that ran too long is no stop short: never */
    assert(!AW_InteractStallUse(AW_IX_TOO_LONG,at,door,1) && !AW_InteractStallUse(AW_IX_GOING,at,door,1));
    /* the reach is the kind's own: 50 off, a door is within it, an object not (48); a person 70 off is (72) */
    assert(AW_InteractStallUse(AW_IX_STALLED,50,door,1) && !AW_InteractStallUse(AW_IX_STALLED,50,thing,1));
    assert(AW_InteractStallUse(AW_IX_STALLED,70,being,1) && !AW_InteractStallUse(AW_IX_STALLED,73,being,1));
    /* at the reach: in; just past it: out; unmeasured: out; the eye inside its box: in */
    assert(AW_InteractStallUse(AW_IX_STALLED,56,door,1) && !AW_InteractStallUse(AW_IX_STALLED,56.01f,door,1));
    assert(!AW_InteractStallUse(AW_IX_STALLED,-1,door,1) && AW_InteractStallUse(AW_IX_STALLED,0,door,1));
}

/* INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75: from the canton stall (stall_use_checks) a player steps out to the door's
 * front and walks to it straight: the door's front (aw_interact.h AW_InteractDoorFront) is 37.65 straight out from the
 * use box's middle on his side, at local 271.8 -1350.0; the step there never enters the entrance's sides (the player's
 * box, 7.32 each way on the level, at his height); from there the line to the box meets the door's own box first, so
 * the use key's focus is the door, within its reach 56; and the walk on from there, straight at it between the sides,
 * meets neither side. On today's code the walk went round the entrance's side and ended blocked (no front rule). */
static void door_front_checks(void){
    float lo[3],hi[3],centre[3],axis[3][3],from[3]={298,-1358,160},front[3],eye[3],aim[3],at,p[3],short_by;
    float half=7.32f,step;int k,i;
    for(k=0;k<3;k++){lo[k]=canton_lo[k];hi[k]=canton_hi[k];}
    AW_BoxFromBounds(lo,hi,centre,axis);
    assert(AW_InteractDoorFront(lo,hi,from,front));
    assert(near(front[0],271.82f,.05f) && near(front[1],-1350.0f,.05f) && front[2]==from[2]);
    assert(near(front[1]-centre[1],37.65f,.05f));   /* his own 29.65 from the face's middle plus 8 */
    /* the step from the stall to the front: the player's box clear of the entrance's sides all the way */
    for(i=0;i<=20;i++){
        step=i/20.f;
        for(k=0;k<3;k++)p[k]=from[k]+(front[k]-from[k])*step;
        for(k=0;k<2;k++){
            const sim_box_t *b=&canton_walls[k];
            assert(p[0]+half<=b->lo[0] || p[0]-half>=b->hi[0] || p[1]+half<=b->lo[1] || p[1]-half>=b->hi[1]);
        }
    }
    /* from the front: the door's own box first, within the use key's reach for a door */
    for(k=0;k<3;k++)eye[k]=front[k];
    eye[2]=176.4f;
    at=AW_BoxAim(eye,centre,(const float (*)[3])axis,aim);
    assert(near(aim[0],271.82f,.05f) && canton_line(eye,aim,&short_by)==NULL);
    assert(at<=AW_IX_DOOR_REACH && near(at,37.1f,.2f) && AW_InteractStallUse(AW_IX_STALLED,at,AW_IX_DOOR_REACH,1));
    /* and the walk on from there, straight at it: between the sides, the player's box clear of them */
    for(i=0;i<=20;i++){
        p[0]=front[0];p[1]=front[1]+(aim[1]+8-front[1])*(i/20.f);
        for(k=0;k<2;k++){
            const sim_box_t *b=&canton_walls[k];
            assert(p[0]+half<=b->lo[0] || p[0]-half>=b->hi[0] || p[1]+half<=b->lo[1] || p[1]-half>=b->hi[1]);
        }
    }
    /* a player in front of it already: no front (the walk goes round, as before) */
    from[0]=271.8f;from[1]=-1340;
    assert(!AW_InteractDoorFront(lo,hi,from,front));
    from[0]=283.6f;assert(!AW_InteractDoorFront(lo,hi,from,front));   /* just within the face less 4 */
    from[0]=283.7f;assert(AW_InteractDoorFront(lo,hi,from,front) && near(front[0],271.82f,.05f));
    /* close to the face's plane beside it: at least 24 out; far off: at most 40 out; the far side: its own side */
    from[0]=300;from[1]=-1386;
    assert(AW_InteractDoorFront(lo,hi,from,front) && near(front[1],centre[1]+24,.05f));
    from[1]=-1200;
    assert(AW_InteractDoorFront(lo,hi,from,front) && near(front[1],centre[1]+40,.05f));
    from[1]=-1420;
    assert(AW_InteractDoorFront(lo,hi,from,front) && near(front[1],centre[1]-40,.05f));
    /* a door facing along x: the same, turned */
    {
        float xlo[3]={100,-20,0},xhi[3]={101,12,48},xfrom[3]={130,30,24},xat[3];
        assert(AW_InteractDoorFront(xlo,xhi,xfrom,xat) && near(xat[1],-4,.01f) && near(xat[0],100.5f+37.5f,.01f));
    }
    /* no face: a box near square (a trapdoor or a hatch lying flat), a face too narrow, a bad box: none */
    {
        float slo[3]={0,0,0},shi[3]={30,10,4},sfrom[3]={60,60,0},sat[3];
        assert(!AW_InteractDoorFront(slo,shi,sfrom,sat));     /* 15 against 5: under 4 times */
        shi[0]=40;assert(AW_InteractDoorFront(slo,shi,sfrom,sat));
        shi[0]=6;shi[1]=1;assert(!AW_InteractDoorFront(slo,shi,sfrom,sat));   /* half 3: no face to line up with */
        shi[0]=-1;assert(!AW_InteractDoorFront(slo,shi,sfrom,sat));
        assert(!AW_InteractDoorFront(NULL,shi,sfrom,sat) && !AW_InteractDoorFront(slo,shi,sfrom,NULL));
    }
}

/* INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75, the v0.0.75-dev8 run of quests/main/from_caius_recalled_to_ministry_key: from
 * the canton stall (local 298 -1358 160, stall_use_checks) the walk to the door's front (local 271.8 -1350.0,
 * door_front_checks) printed "at the door's front" at local 296 -1354, 25 from it after 2 units, and the walk on
 * stopped at the entrance's east side again, four tries alike. front_frame judged it by the route points' reach
 * (aw_pathfind.h AW_RoutePointReach: 1.2 times the player's half width 7.32 plus two frames of the walk), which at the
 * forward key's 200 a second and 20 frames a second is 28.8: the whole way. The front is reached only in front of the
 * door's face or within AW_IX_FRONT_REACH of it (aw_interact.h AW_InteractFrontReached); from the first place on the
 * way that counts, to the front itself, the use key's focus is the door, within its reach, and the player's box clear
 * of the entrance's sides. */
static void front_reached_checks(void){
    float lo[3],hi[3],centre[3],axis[3][3],from[3]={298,-1358,160},front[3],p[3],eye[3],aim[3],at,step;
    int k,i,first=-1;
    for(k=0;k<3;k++){lo[k]=canton_lo[k];hi[k]=canton_hi[k];}
    AW_BoxFromBounds(lo,hi,centre,axis);
    assert(AW_InteractDoorFront(lo,hi,from,front));
    /* the old judge: the route points' reach covers the 25 the dev8 walk still stood from its front */
    p[0]=296;p[1]=-1354;p[2]=160;
    assert(AW_RoutePointReach(7.32f,200,.05f)>(float)sqrt((front[0]-p[0])*(front[0]-p[0])+(front[1]-p[1])*(front[1]-p[1])));
    /* the rule: neither the stall nor where dev8 said it was there */
    assert(!AW_InteractFrontReached(lo,hi,from,front) && !AW_InteractFrontReached(lo,hi,p,front));
    assert(AW_IX_FRONT_REACH==AW_PF_REACH_MIN);
    /* the way from the stall to the front, a hundredth at a time: the first place that counts is in front of the face
     * (along it within its half width 15.79 less 4 of its middle line 271.82), and from it on the door is used */
    for(i=0;i<=100;i++){
        step=i/100.f;
        for(k=0;k<3;k++)p[k]=from[k]+(front[k]-from[k])*step;
        if(!AW_InteractFrontReached(lo,hi,p,front)){assert(first<0);continue;}
        if(first<0)first=i;
        assert(fabs(p[0]-271.82f)<=15.79f-AW_IX_FRONT_INSET+.01f);
        for(k=0;k<3;k++)eye[k]=p[k];
        eye[2]=176.4f;
        at=AW_BoxAim(eye,centre,(const float (*)[3])axis,aim);
        assert(canton_line(eye,aim,NULL)==NULL);
        assert(at<=AW_IX_DOOR_REACH && AW_InteractStallUse(AW_IX_STALLED,at,AW_IX_DOOR_REACH,1));
    }
    assert(first>40 && first<100);   /* past the middle of the way, before its end */
    assert(AW_InteractFrontReached(lo,hi,front,front));
    /* within AW_IX_FRONT_REACH of the front: there, in front of the face or not (a face only 2 wide: in front within
     * 1 of its middle line; the front 7 off that line is 7 from it); 9 off: not */
    {
        float nlo[3]={0,-5,0},nhi[3]={1,5,48},nfrom[3]={30,20,0},nat[3],off[3];
        assert(AW_InteractDoorFront(nlo,nhi,nfrom,nat) && near(nat[1],0,.01f));
        off[0]=nat[0];off[1]=nat[1]+7;off[2]=nat[2];
        assert(AW_InteractDoorFront(nlo,nhi,off,p));             /* not in front of its face */
        assert(AW_InteractFrontReached(nlo,nhi,off,nat));        /* but on its front */
        off[1]=nat[1]+9;
        assert(!AW_InteractFrontReached(nlo,nhi,off,nat));
        off[1]=nat[1]+.5f;off[0]=nat[0]+30;
        assert(AW_InteractFrontReached(nlo,nhi,off,nat));        /* 30 out, but in front of it */
    }
    /* nothing to judge: on to the door */
    assert(AW_InteractFrontReached(NULL,hi,from,front) && AW_InteractFrontReached(lo,hi,from,NULL));
}

/* INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75, the v0.0.75-dev5 runs of quests/main/opening_restart_to_seyda: dbg interact to
 * the census office yard barrel (chargen barrel fatigue, reference 172851, placed at local 120.74 -45.78 46.34; no box
 * of its own in the focus list, so aimed at that point with 12 allowed short of it) stopped 32 from it after 193 units
 * in 7 s, in the way: func_wall, done: failed: blocked, at
 * map seyda, Exterior, cell -2,-9 (Bitter Coast Region / Seyda Neen), local 104 -47 57, global -10846 -71869 230, facing E 083, tilt 0.
 * The func_wall is the barrel's own collision box (the CHIM frame map's box for a reference of aw_activated.h, its
 * model's box grown by 1: the build's entities of chim-town-seyda, origin 120.73511 -45.77539 46.34275, 8.1036 each way
 * on the level, 9.3427 under and 9.3137 over): the line from the eye there entered it 12.06 short of the point, past the
 * 12, so the walk never arrived though the player stood against the barrel within the use key's reach; and the use
 * key's opening rule takes it from there (aw_opening.c opening_target: its box's middle within 49 of the eye and in the
 * view). */
static void line_blocks_checks(void){
    sim_box_t own={{111.6315f,-54.8790f,36.0000f},{129.8387f,-36.6718f,56.6565f},"func_wall"};
    float eye[3]={104,-47,73.99f},point[3]={120.73511f,-45.77539f,46.34275f},dir[3],len,t,short_by,mid[3],d;int k;
    for(k=0;k<3;k++){dir[k]=point[k]-eye[k];mid[k]=(own.lo[k]+own.hi[k])*.5f;}
    len=(float)sqrt(dir[0]*dir[0]+dir[1]*dir[1]+dir[2]*dir[2]);
    assert(near(len,32.34f,.05f));   /* the run's 32 */
    t=ray_box(eye,dir,&own);
    assert(t>0 && t<1);
    short_by=(1-t)*len;
    assert(near(short_by,12.06f,.05f));
    /* today's rule: past the 12 = blocked, by the target's own box; the target's own: never */
    assert(AW_InteractLineBlocks(short_by,12,0));
    assert(!AW_InteractLineBlocks(short_by,12,1));
    /* within the allowance: clear, its own or not; another's past it: blocked */
    assert(!AW_InteractLineBlocks(12,12,0) && !AW_InteractLineBlocks(11.98f,12,0) && AW_InteractLineBlocks(12.01f,12,0));
    assert(!AW_InteractLineBlocks(0,12,1) && AW_InteractLineBlocks(30,12,0));
    /* the use key's opening rule from there: the box's middle 32 from the eye, within its 49, straight in the view */
    for(k=0,d=0;k<3;k++)d+=(mid[k]-eye[k])*(mid[k]-eye[k]);
    assert(sqrt(d)<49 && near((float)sqrt(d),32.35f,.1f));
    /* within the use key's reach for an object (the activate distance, 48), so the stall's use is its focus there */
    assert(AW_InteractStallUse(AW_IX_STALLED,len,AW_InteractUseReach(0,0,48),1));
}

/* ---- where the plan goes (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75) ----
 * The v0.0.75-dev4 run of quests/main/from_bonebiter_orders_to_bonebiter: dbg goto and then dbg interact to the door
 * of a yurt in Urshilaku Camp (ex_ashl_door_01, reference 129902, placed at global -26992 151768 834) walked the grid
 * round the yurt to the point nearest that placed point, went straight, met the yurt's hide and stopped 102 from the
 * door's use box, four tries, at
 * map vf0747, Exterior, cell -4,18 (Ashlands Region / Urshilaku Camp), local 326 44 202, global -27367 151731 811, facing SE 134, tilt 0;
 * the retries from there walked straight ("the target is nearer than the path grid's points") into the same hide. A
 * model of the place from the run's own lines: the grid points the route walked round the yurt (cell -4,18 points 47,
 * 8, 9, 45, 42, 41, 40, 39, 38 and 37, their local places from its point lines), linked in the route's order both ways
 * (its way from 47 to 37 went round the yurt's east side); the door's placed point at the yurt's middle, about 100
 * from each of them; a use box on the side the walk faced from where it stopped (SE 134, the run's 102 from the eye),
 * built to that, not read from the scene. Local to global as the run's place rows give it: x 4 - 28671, y 4 + 151555,
 * z 4 + 3. */
static const short yurt_xyz[10][3]={{337,-260,191},{410,-250,192},{463,-181,192},{434,-86,194},{473,-44,196},
                                    {525,26,208},{518,104,223},{450,164,247},{363,139,239},{320,82,219}};
static const unsigned char yurt_counts[10]={1,2,2,2,2,2,2,2,2,1};
static const unsigned short yurt_to[18]={1, 0,2, 1,3, 2,4, 3,5, 4,6, 5,7, 6,8, 7,9, 8};
static void yurt_global(const float *local,float *global){
    global[0]=local[0]*4-28671;global[1]=local[1]*4+151555;global[2]=local[2]*4+3;
}
static float flat_apart(const float *a,const float *b){
    return (float)sqrt((a[0]-b[0])*(a[0]-b[0])+(a[1]-b[1])*(a[1]-b[1]));
}
static void plan_goal_checks(void){
    static short cell_xyz[10][3];
    float placed[3]={420,53,208},lo[3]={390,-48,200},hi[3]={426,-32,230},stop[3]={326,44,202},eye[3]={326,44,224},
          centre[3],axis[3][3],aim[3],goal[3],feet_g[3],goal_g[3],point[3],far_end,yaw,pitch,box_end;
    aw_pf_grid_t grid;aw_pf_graph_t g;void *block;unsigned short route[16];aw_pf_plan_t plan;int k,end;
    /* the model's box: on the side the walk faced, about 102 from the eye there, not round the placed point */
    AW_BoxFromBounds(lo,hi,centre,axis);
    assert(near(AW_BoxAim(eye,centre,(const float (*)[3])axis,aim),102,2));
    yaw=0;AW_InteractView(eye,aim,&yaw,&pitch);
    yaw=450-yaw;if(yaw>=360)yaw-=360;                        /* the HUD's compass: N 0, E 090 */
    assert(yaw>124 && yaw<144);                              /* the run's SE 134 */
    assert(!(placed[0]>=lo[0] && placed[0]<=hi[0] && placed[1]>=lo[1] && placed[1]<=hi[1]));
    /* the grid of cell -4,18 in the original's units, its points kept relative to the cell (-4 x 8192, 18 x 8192) */
    for(k=0;k<10;k++){
        float local[3],global[3];
        local[0]=yurt_xyz[k][0];local[1]=yurt_xyz[k][1];local[2]=yurt_xyz[k][2];yurt_global(local,global);
        cell_xyz[k][0]=(short)(global[0]+4*AW_PG_CELL);cell_xyz[k][1]=(short)(global[1]-18*AW_PG_CELL);
        cell_xyz[k][2]=(short)global[2];
    }
    grid.exterior=1;grid.cx=-4;grid.cy=18;grid.points=10;grid.links=18;grid.xyz=(const short (*)[3])cell_xyz;
    grid.counts=yurt_counts;grid.to=yurt_to;
    block=malloc((size_t)AW_RouteGraphBytes(10,18));assert(block);
    AW_RouteGraphInit(&g,block,10,18);
    assert(AW_RouteGraphBuild(&g,&grid,1,NULL,0) && g.points==10 && g.links==18);
    yurt_global(stop,feet_g);
    assert(near(g.at[9][0],-27391,.5f) && near(g.at[9][1],151883,.5f));   /* point 37: the run's -27389 151881 */
    /* as on dev4, to the placed point: straight from where it stopped (the grid's points lie further than the yurt's
     * middle), into the hide */
    yurt_global(placed,goal_g);
    assert(AW_RoutePlan(&g,feet_g,-1,goal_g,route,16,&plan)==AW_PF_ROUTE_STRAIGHT && plan.start==9 && plan.end==9);
    /* ... and from the yurt's south side (point 47, where the grid route began its last stretch) the route ends at
     * point 37, on the far side from the flap */
    assert(AW_RoutePlan(&g,g.at[0],-1,goal_g,route,16,&plan)==AW_PF_ROUTE_GRID && plan.end==9);
    far_end=flat_apart(g.at[9],goal_g);
    /* a load door with its use box: planned to the box's middle at its bottom */
    assert(AW_InteractPlanGoal(1,placed,lo,hi,goal)==1);
    assert(near(goal[0],408,.01f) && near(goal[1],-40,.01f) && near(goal[2],200,.01f));
    yurt_global(goal,goal_g);
    /* from where it stopped: over the grid, round the yurt, to point 45 by the flap */
    assert(AW_RoutePlan(&g,feet_g,-1,goal_g,route,16,&plan)==AW_PF_ROUTE_GRID && plan.end_nearest);
    assert(plan.start==9 && plan.end==3 && plan.count==7 && route[0]==9 && route[6]==3);
    end=plan.end;
    point[0]=(g.at[end][0]+28671)/4;point[1]=(g.at[end][1]-151555)/4;point[2]=(g.at[end][2]-3)/4;
    box_end=flat_apart(point,goal);
    assert(box_end<60);                                      /* about 50 from the door's middle */
    assert(flat_apart(g.at[9],goal_g)/4>2*box_end);          /* point 37 lies past the yurt from it */
    assert(far_end/4>100);
    /* from the yurt's south side the route now ends by the flap too */
    assert(AW_RoutePlan(&g,g.at[0],-1,goal_g,route,16,&plan)==AW_PF_ROUTE_GRID && plan.end==3 && plan.count==4);
    /* anything else keeps its placed point: no box (a person, a thing, a load door without its use box) */
    assert(AW_InteractPlanGoal(0,placed,lo,hi,goal)==0 && goal[0]==420 && goal[1]==53 && goal[2]==208);
    assert(AW_InteractPlanGoal(1,placed,NULL,NULL,goal)==0 && goal[0]==420);
    {float flat_lo[3]={390,-32,200},flat_hi[3]={426,-48,230};   /* corners the wrong way round: no box */
     assert(AW_InteractPlanGoal(1,placed,flat_lo,flat_hi,goal)==0 && goal[1]==53);}
    /* the goal may be the placed point itself */
    goal[0]=placed[0];goal[1]=placed[1];goal[2]=placed[2];
    assert(AW_InteractPlanGoal(1,goal,lo,hi,goal)==1 && near(goal[0],408,.01f) && near(goal[2],200,.01f));
    goal[0]=placed[0];goal[1]=placed[1];goal[2]=placed[2];
    assert(AW_InteractPlanGoal(0,goal,lo,hi,goal)==0 && goal[0]==420 && goal[1]==53);
    free(block);
}

/* ---- a hinged door's own crosshair positions (OPENING-PLAYED-FROM-RESTART-75) ----
 * The v0.0.75-dev4 run of quests/main/opening_restart_to_seyda: dbg interact on the census office's hall door (chargen
 * door hall, reference 172860, a hinged door placed at local 65 64 47, the foot of its hinge) reached it 39 from the
 * eye, aimed at that placed point (no box of it: no room placement, no drawn model measured), looked 62 degrees down at
 * the floor by the hinge, and the use was refused (the focus nothing), at
 * map census, Interior, cell "Seyda Neen, Census and Excise Office", local 57 47 64, facing NE 024, tilt 62;
 * the next walk met the same door in its way and the use key took it at the first crosshair position, the view level.
 * The eye here is the run's: 17 over the player's place, so 39 from the placed point at 62 down. */
static void hinged_aim_checks(void){
    float eye[3]={57,47,81},placed[3]={65,64,47},over[3]={65,64,81},at[3],yaw0,pitch0,yaw,pitch,turn,tilt,d,flat;int k;
    /* the old aim: its placed point, the hinge's foot, about 62 down and 39 from the eye, as the run looked */
    yaw0=0;assert(near(AW_InteractView(eye,placed,&yaw0,&pitch0),39,1));
    assert(pitch0>58 && pitch0<64);
    /* only a hinged door with no box of its own gets them: never a person or creature (no door), a load door or any
     * door with its box (measured), an object or a load door (no hinged row) */
    assert(AW_InteractHingedTries(1,0,1)==AW_IX_WAYDOOR_AIMS && AW_IX_WAYDOOR_AIMS==12);
    assert(!AW_InteractHingedTries(0,0,1) && !AW_InteractHingedTries(1,1,1) && !AW_InteractHingedTries(1,0,0));
    assert(!AW_InteractHingedTries(0,0,0) && !AW_InteractHingedTries(0,1,0));
    /* the first: level, toward the placed point, at its flat distance */
    assert(AW_InteractHingedAim(0,eye,placed,at));
    yaw=0;AW_InteractView(eye,at,&yaw,&pitch);
    flat=(float)sqrt((at[0]-eye[0])*(at[0]-eye[0])+(at[1]-eye[1])*(at[1]-eye[1]));
    assert(near(pitch,0,.05f) && near(yaw,yaw0,.05f) && near(at[2],eye[2],.01f) && near(flat,18.79f,.05f));
    /* each: the turn and tilt of the table a door in the walk's way is tried at, from that level view; never the floor
     * by the hinge */
    for(k=0;k<AW_IX_WAYDOOR_AIMS;k++){
        assert(AW_InteractDoorAim(k,&turn,&tilt) && AW_InteractHingedAim(k,eye,placed,at));
        yaw=0;AW_InteractView(eye,at,&yaw,&pitch);
        d=yaw-yaw0-turn;
        while(d>180)d-=360;
        while(d<-180)d+=360;
        assert(near(d,0,.05f) && near(pitch,tilt,.05f));
        assert(pitch<=20 && pitch>=-10 && pitch<pitch0-30);
    }
    /* past the last, or before the first: none, AT untouched */
    at[0]=at[1]=at[2]=-1;
    assert(!AW_InteractHingedAim(AW_IX_WAYDOOR_AIMS,eye,placed,at) && !AW_InteractHingedAim(-1,eye,placed,at));
    assert(at[0]==-1 && at[1]==-1 && at[2]==-1);
    /* the eye right over the placed point: a view all the same, at the least distance */
    assert(AW_InteractHingedAim(0,over,placed,at));
    flat=(float)sqrt((at[0]-over[0])*(at[0]-over[0])+(at[1]-over[1])*(at[1]-over[1]));
    assert(near(flat,AW_IX_HINGED_NEAR,.01f) && near(at[2],over[2],.01f));
}

/* GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75: the walk to a point (dbg goto point X Y Z) judged as a route point is reached:
 * there within a route point's reach on the level (the player's half width 7.32, the forward key's 200 a second, 20
 * frames a second: 28.78; at least AW_PF_REACH_MIN), on beyond it; a short walk stalls and runs too long as the
 * straight walk does; outdoors (LONG_WALK) only a stall ends it */
static void point_checks(void){
    aw_ix_walk_t w;double t;float reach=AW_RoutePointReach(7.32f,200,.05f),d;
    assert(near(reach,28.78f,.01f) && near(AW_RoutePointReach(0,0,0),AW_PF_REACH_MIN,.001f));
    AW_InteractWalkStart(&w,0);
    assert(AW_InteractPointJudge(&w,reach+1,reach,0,0)==AW_IX_GOING);
    assert(AW_InteractPointJudge(&w,reach,reach,0,.1)==AW_IX_ARRIVED);
    AW_InteractWalkStart(&w,0);
    assert(AW_InteractPointJudge(&w,AW_PF_REACH_MIN,AW_RoutePointReach(0,0,0),1,0)==AW_IX_ARRIVED);
    assert(AW_InteractPointJudge(&w,AW_PF_REACH_MIN+.5f,AW_RoutePointReach(0,0,0),1,0)==AW_IX_GOING);
    /* no nearer: stalled after AW_IX_STALL_SECONDS, short walk or long */
    AW_InteractWalkStart(&w,0);
    assert(AW_InteractPointJudge(&w,462,reach,0,0)==AW_IX_GOING);
    assert(AW_InteractPointJudge(&w,462,reach,0,AW_IX_STALL_SECONDS)==AW_IX_STALLED);
    AW_InteractWalkStart(&w,0);
    assert(AW_InteractPointJudge(&w,462,reach,1,0)==AW_IX_GOING);
    assert(AW_InteractPointJudge(&w,462,reach,1,AW_IX_STALL_SECONDS)==AW_IX_STALLED);
    /* still getting nearer past AW_IX_WALK_SECONDS: too long in a room or on the same map, on outdoors */
    AW_InteractWalkStart(&w,0);
    for(t=0,d=100000;t<AW_IX_WALK_SECONDS;t+=.5,d-=100)assert(AW_InteractPointJudge(&w,d,reach,0,t)==AW_IX_GOING);
    assert(AW_InteractPointJudge(&w,d,reach,0,t)==AW_IX_TOO_LONG);
    AW_InteractWalkStart(&w,0);
    for(t=0,d=100000;t<=AW_IX_WALK_SECONDS+60;t+=.5,d-=100)assert(AW_InteractPointJudge(&w,d,reach,1,t)==AW_IX_GOING);
}

/* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: dbg goto route [walk|run] [path] X Y Z [X Y Z ...]: walked, one point after the
 * other; at most AW_IX_ROUTE_POINTS on one line */
static int route_parse(const char *line,aw_ix_route_t *r){
    static char text[1024];char *words[AW_IX_ROUTE_WORDS+4];int n=0;char *w;
    snprintf(text,sizeof(text),"%s",line);
    for(w=strtok(text," ");w && n<AW_IX_ROUTE_WORDS+4;w=strtok(NULL," "))words[n++]=w;
    return AW_InteractRouteArgs(n,words,r);
}
static void route_checks(void){
    aw_ix_route_t r;char line[1024];int k;
    assert(route_parse("route run path -4720 -52144 889 -5136 -51088 1119 -5520 -48048 419 -5648 -45488 323",&r));
    assert(r.how==AW_IX_RUN && r.path && r.points==4);
    assert(near(r.at[0][0],-4720,.01f) && near(r.at[0][1],-52144,.01f) && near(r.at[0][2],889,.01f));
    assert(near(r.at[3][0],-5648,.01f) && near(r.at[3][2],323,.01f));
    assert(route_parse("ROUTE path walk 1.5 -2.25 3",&r) && r.how==AW_IX_WALK && r.path && r.points==1 &&
           near(r.at[0][0],1.5f,.001f) && near(r.at[0][1],-2.25f,.001f));
    assert(route_parse("route 0 0 0 10 10 10",&r) && r.how==AW_IX_WALK && !r.path && r.points==2);
    /* refused: no point, a point short of its numbers, a word among the numbers, a teleport, a flight, an orbit's
     * switch, a way twice, path twice, not a route */
    assert(!route_parse("route",&r) && !route_parse("route run path",&r) && !route_parse("route 1 2",&r));
    assert(!route_parse("route 1 2 3 4",&r) && !route_parse("route 1 2 3 run",&r) && !route_parse("route 1 2 x",&r));
    assert(!route_parse("route tp 1 2 3",&r) && !route_parse("route auto 1 2 3",&r) && !route_parse("route fly 1 2 3",&r));
    assert(!route_parse("route noorbit 1 2 3",&r) && !route_parse("route run walk 1 2 3",&r));
    assert(!route_parse("route path path 1 2 3",&r) && !route_parse("point 1 2 3",&r));
    assert(!AW_InteractRouteArgs(1,NULL,&r) && !route_parse("route 1 2 3",NULL));
    /* AW_IX_ROUTE_POINTS on one line, one more refused */
    snprintf(line,sizeof(line),"route run path");
    for(k=0;k<AW_IX_ROUTE_POINTS;k++)snprintf(line+strlen(line),sizeof(line)-strlen(line)," %d %d %d",k,-k,k*2);
    assert(route_parse(line,&r) && r.points==AW_IX_ROUTE_POINTS && near(r.at[AW_IX_ROUTE_POINTS-1][2],
           (float)(2*(AW_IX_ROUTE_POINTS-1)),.01f));
    snprintf(line+strlen(line),sizeof(line)-strlen(line)," 1 2 3");
    assert(!route_parse(line,&r));
}

/* DBG-READMAP-ROUTE-77: dbg goto waypoint FILE [walk|run] [path] [from N] [to M] [reverse] [resume] */
static int waypoint_parse(const char *line,aw_ix_waypoint_t *w){
    static char text[512];char *words[24];int n=0;char *x;
    snprintf(text,sizeof(text),"%s",line);
    for(x=strtok(text," ");x && n<24;x=strtok(NULL," "))words[n++]=x;
    return AW_InteractWaypointArgs(n,words,w);
}
static void waypoint_checks(void){
    aw_ix_waypoint_t w;
    assert(waypoint_parse("waypoint seyda_caius_leg2",&w) && !strcmp(w.file,"seyda_caius_leg2") && w.how==AW_IX_WALK &&
           !w.path && !w.from && !w.to && !w.reverse && !w.resume);
    assert(waypoint_parse("WAYPOINT leg2.awpoint run path",&w) && !strcmp(w.file,"leg2.awpoint") && w.how==AW_IX_RUN &&
           w.path);
    assert(waypoint_parse("waypoint leg2 path from 12 to 40 run",&w) && w.from==12 && w.to==40 && w.how==AW_IX_RUN);
    assert(waypoint_parse("waypoint leg2 reverse from 40 to 12",&w) && w.reverse && w.from==40 && w.to==12);
    assert(waypoint_parse("waypoint leg2 run path resume",&w) && w.resume && !w.from);
    assert(waypoint_parse("waypoint leg2 to 5",&w) && w.to==5 && !w.from);
    assert(waypoint_parse("waypoint leg2 walk",&w) && w.how==AW_IX_WALK);
    assert(waypoint_parse("waypoint leg2 from 99999",&w) && w.from==99999);
    /* refused: no file, a way that is no walk, a word twice, a number missing, 0 or too long, resume with from,
     * a word the form does not take, not a waypoint */
    assert(!waypoint_parse("waypoint",&w) && !waypoint_parse("waypoint run",&w) && !waypoint_parse("waypoint path",&w));
    assert(!waypoint_parse("waypoint from 3",&w) && !waypoint_parse("waypoint resume",&w));
    assert(!waypoint_parse("waypoint leg2 tp",&w) && !waypoint_parse("waypoint leg2 auto",&w) &&
           !waypoint_parse("waypoint leg2 fly",&w));
    assert(!waypoint_parse("waypoint leg2 run walk",&w) && !waypoint_parse("waypoint leg2 path path",&w));
    assert(!waypoint_parse("waypoint leg2 reverse reverse",&w) && !waypoint_parse("waypoint leg2 resume resume",&w));
    assert(!waypoint_parse("waypoint leg2 from",&w) && !waypoint_parse("waypoint leg2 from 0",&w) &&
           !waypoint_parse("waypoint leg2 from -3",&w) && !waypoint_parse("waypoint leg2 from 100000",&w));
    assert(!waypoint_parse("waypoint leg2 from 3 from 4",&w) && !waypoint_parse("waypoint leg2 to 3 to 4",&w));
    assert(!waypoint_parse("waypoint leg2 from 3 resume",&w) && !waypoint_parse("waypoint leg2 resume from 3",&w));
    assert(!waypoint_parse("waypoint leg2 noorbit",&w) && !waypoint_parse("waypoint leg2 1 2 3",&w) &&
           !waypoint_parse("route leg2",&w));
    /* the route's word: an index id, a name or a title of the index (quoted when it holds a blank, up to 80
     * characters, DBG-READMAP-ROUTE-77): a 41-character word is taken (as a title, looked up when the walk starts), a
     * word of AW_IX_WAYPOINT_WORD characters or more refused */
    assert(waypoint_parse("waypoint a1234567890123456789012345678901234567890",&w) &&
           !strcmp(w.file,"a1234567890123456789012345678901234567890"));
    {
        static char line[AW_IX_WAYPOINT_WORD+16];
        memset(line,0,sizeof(line));memcpy(line,"waypoint ",9);memset(line+9,'a',AW_IX_WAYPOINT_WORD-1);
        assert(waypoint_parse(line,&w) && strlen(w.file)==AW_IX_WAYPOINT_WORD-1);
        line[9+AW_IX_WAYPOINT_WORD-1]='a';
        assert(!waypoint_parse(line,&w));
    }
    assert(!AW_InteractWaypointArgs(2,NULL,&w) && !waypoint_parse("waypoint leg2",NULL));
}

/* MSQ-ASSISTED-LANE-75: dbg lane honest|assisted. Honest (the default, 0): only auto, to a record, takes the teleport
 * where its walk stops; walk, run, a point and fly end by name, and a STUCK is a failure, auto's included, as before.
 * Assisted: a walk, a run, an outdoor point's walk and a flight take the teleport too, and a STUCK walk takes it once.
 * tp is the teleport already; a point in a room's own units has no dbg tp form: neither changes in either lane */
static void lane_checks(void){
    int how,target,lane,teleported,want;
    assert(AW_IX_LANE_HONEST==0);   /* the engine's lane is a static, 0 at start: the game always starts honest */
    assert(AW_InteractLaneWord("honest")==AW_IX_LANE_HONEST && AW_InteractLaneWord("ASSISTED")==AW_IX_LANE_ASSISTED);
    assert(AW_InteractLaneWord("assist")<0 && AW_InteractLaneWord("")<0 && AW_InteractLaneWord("on")<0 &&
           AW_InteractLaneWord(NULL)<0);
    assert(!strcmp(AW_InteractLaneName(AW_IX_LANE_HONEST),"honest") &&
           !strcmp(AW_InteractLaneName(AW_IX_LANE_ASSISTED),"assisted") &&
           !strcmp(AW_InteractLaneName(AW_IX_LANES),"?"));
    /* dbg npcaim's words */
    assert(AW_InteractSwitchWord("on")==1 && AW_InteractSwitchWord("TRUE")==1 && AW_InteractSwitchWord("1")==1);
    assert(!AW_InteractSwitchWord("off") && !AW_InteractSwitchWord("False") && !AW_InteractSwitchWord("0"));
    assert(AW_InteractSwitchWord("status")==2 && AW_InteractSwitchWord("")==-1 && AW_InteractSwitchWord("2")==-1 &&
           AW_InteractSwitchWord("o")==-1 && AW_InteractSwitchWord("offf")==-1 && AW_InteractSwitchWord(NULL)==-1);
    /* the whole table: every way, every target, both lanes; and the STUCK's, with and without a teleport taken */
    for(lane=0;lane<AW_IX_LANES;lane++)for(target=AW_IX_TO_RECORD;target<=AW_IX_TO_ROOM_POINT;target++)
        for(how=0;how<AW_IX_HOWS;how++){
            if(lane==AW_IX_LANE_HONEST)want=how==AW_IX_AUTO && target==AW_IX_TO_RECORD;
            else want=how!=AW_IX_TP && target!=AW_IX_TO_ROOM_POINT;
            assert(AW_InteractTeleportFallback(how,target,lane)==want);
            for(teleported=0;teleported<2;teleported++)
                assert(AW_InteractStuckFallback(how,target,lane,teleported)==
                       (lane==AW_IX_LANE_ASSISTED && !teleported && want));
        }
    /* the walk that stops: honest walk and run fail by name, assisted ones teleport as auto does */
    assert(!AW_InteractTeleportFallback(AW_IX_WALK,AW_IX_TO_RECORD,AW_IX_LANE_HONEST) &&
           !AW_InteractTeleportFallback(AW_IX_RUN,AW_IX_TO_RECORD,AW_IX_LANE_HONEST));
    assert(AW_InteractTeleportFallback(AW_IX_WALK,AW_IX_TO_RECORD,AW_IX_LANE_ASSISTED) &&
           AW_InteractTeleportFallback(AW_IX_RUN,AW_IX_TO_RECORD,AW_IX_LANE_ASSISTED));
    /* a road point (dbg goto point ... run path) and a flight: by name in the honest lane, the teleport in the assisted
     * one (a point: dbg tp X Y Z to its numbers); a room's point never (dbg tp takes the original's global units) */
    assert(!AW_InteractTeleportFallback(AW_IX_RUN,AW_IX_TO_POINT,AW_IX_LANE_HONEST) &&
           !AW_InteractTeleportFallback(AW_IX_FLY,AW_IX_TO_RECORD,AW_IX_LANE_HONEST));
    assert(AW_InteractTeleportFallback(AW_IX_RUN,AW_IX_TO_POINT,AW_IX_LANE_ASSISTED) &&
           AW_InteractTeleportFallback(AW_IX_FLY,AW_IX_TO_RECORD,AW_IX_LANE_ASSISTED));
    assert(!AW_InteractTeleportFallback(AW_IX_WALK,AW_IX_TO_ROOM_POINT,AW_IX_LANE_ASSISTED) &&
           !AW_InteractTeleportFallback(AW_IX_TP,AW_IX_TO_RECORD,AW_IX_LANE_ASSISTED));
    /* a STUCK: a failure in the honest lane, auto's walk too; in the assisted lane the teleport, never a second one */
    assert(!AW_InteractStuckFallback(AW_IX_AUTO,AW_IX_TO_RECORD,AW_IX_LANE_HONEST,0) &&
           !AW_InteractStuckFallback(AW_IX_WALK,AW_IX_TO_RECORD,AW_IX_LANE_HONEST,0));
    assert(AW_InteractStuckFallback(AW_IX_WALK,AW_IX_TO_RECORD,AW_IX_LANE_ASSISTED,0) &&
           AW_InteractStuckFallback(AW_IX_RUN,AW_IX_TO_POINT,AW_IX_LANE_ASSISTED,0) &&
           !AW_InteractStuckFallback(AW_IX_WALK,AW_IX_TO_RECORD,AW_IX_LANE_ASSISTED,1));
    /* the far way the run asks for in the assisted lane is auto's: a room's target, or the player in a room, by the
     * teleport, never a walk through a door; the open world still walked */
    assert(AW_InteractFarWay(AW_IX_AUTO,0,1)==AW_IX_FAR_TP && AW_InteractFarWay(AW_IX_AUTO,1,1)==AW_IX_FAR_WALK);
}
/* DBG-INTERACT-FIND-LADDER-75 (aw_interact.h "the find ladder"): the height line, the ladder's words, the send check's
 * verdict and LOOK's words. The cases are the ones a player meets: a book on a high shelf, a coin under a table, a
 * hand-sized handle beyond a guard, a target behind a pane of glass, a person who steps in front before the key */
static void ladder_checks(void){
    char out[640],small[24],id[AW_IX_ID];unsigned long ref;aw_ix_ladder_t l;int v;
    /* above, in reach and in view: the book on the high shelf, 41 over the eye */
    AW_InteractHeightWords(41,60,72,1,NULL,0,out,(int)sizeof(out));
    assert(!strcmp(out,"its aim point 41 above the eye, 60 from the eye, within the use reach 72; in view (the view tilts "
                       "to it within its range, the line from the eye is clear)"));
    /* below and beyond the reach: the coin under the table */
    AW_InteractHeightWords(-30.4f,90,72,1,"",0,out,(int)sizeof(out));
    assert(!strcmp(out,"its aim point 30 below the eye, 90 from the eye, beyond the use reach 72 by 18; in view (the view "
                       "tilts to it within its range, the line from the eye is clear)"));
    /* level within 8, both sides of the line; just past it is no longer level */
    AW_InteractHeightWords(0,40,48,1,NULL,0,out,(int)sizeof(out));
    assert(strstr(out,"its aim point level with the eye (level within 8), 40 from the eye")==out);
    AW_InteractHeightWords(-5,40,48,1,NULL,0,out,(int)sizeof(out));
    assert(strstr(out,"its aim point level with the eye (5 below it, level within 8)")==out);
    AW_InteractHeightWords(8,40,48,1,NULL,0,out,(int)sizeof(out));
    assert(strstr(out,"its aim point level with the eye (8 above it")==out);
    AW_InteractHeightWords(9,40,48,1,NULL,0,out,(int)sizeof(out));
    assert(strstr(out,"its aim point 9 above the eye")==out);
    /* the reach itself is within it (the face fails only past it) */
    AW_InteractHeightWords(0,72,72,1,NULL,0,out,(int)sizeof(out));
    assert(strstr(out,"72 from the eye, within the use reach 72;"));
    /* not in view: the pane in the line, the view past its range, and both */
    AW_InteractHeightWords(3,50,72,1,"a glass pane",12,out,(int)sizeof(out));
    assert(strstr(out,"; not in view (the line from the eye meets a glass pane 12 short of it)") &&
           !strstr(out,"tilt past"));
    AW_InteractHeightWords(200,150,72,0,NULL,0,out,(int)sizeof(out));
    assert(strstr(out,"; not in view (the view would tilt past its range, 89 up and 89 down)"));
    AW_InteractHeightWords(200,150,72,0,"the guard",20,out,(int)sizeof(out));
    assert(strstr(out,"; not in view (the view would tilt past its range, 89 up and 89 down; the line from the eye meets "
                      "the guard 20 short of it)"));
    /* never past its buffer, always ended */
    memset(small,'x',sizeof(small));
    assert(AW_InteractHeightWords(41,60,72,1,NULL,0,small,(int)sizeof(small))==(int)sizeof(small)-1 &&
           small[sizeof(small)-1]==0);
    /* the view's own range: 89 down, 89 up, and no more (the look range, PLAYER-LOOK-RANGE-ORIGINAL-76; 80 and 70 before) */
    assert(AW_InteractTiltOk(89) && !AW_InteractTiltOk(89.5f) && AW_InteractTiltOk(-89) && !AW_InteractTiltOk(-89.5f) &&
           AW_InteractTiltOk(0) && AW_InteractTiltOk(80.5f) && AW_InteractTiltOk(-70.5f));
    /* the ladder: the orbit ran round the coin under the table, crouched */
    memset(&l,0,sizeof(l));
    l.measured=1;l.aims=5;l.orbit=AW_IX_LADDER_ORBIT_RAN;l.rings=3;l.stands=36;l.positions=324;l.crouched=1;
    l.jump_why=AW_IX_JUMP_UNASKED;
    AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(!strcmp(out,"the crosshair on 5 points over its box; the view tilted to it within its range; no step back "
                       "needed; the orbit: 3 rings, 36 stands, 324 crosshair positions, standing and crouched; no jump "
                       "(the word jump not given); the player's own magic: none of it serves here"));
    /* its time ran out; the walk had stopped short and the focus was asked there */
    l.crouched=0;l.stall=1;l.orbit_why="its time ran out";
    AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(strstr(out,"; the use key's focus asked where the walk stopped short; the orbit: 3 rings, 36 stands, 324 "
                      "crosshair positions, standing (its time ran out); no jump (the word jump not given); the player's "
                      "own magic: "));
    /* a person behind the guard: his heights (dbg npcaim), no orbit, the view past its range, the step back taken; the
     * jump asked, but he stands level with the player */
    memset(&l,0,sizeof(l));
    l.being=AW_AIMPOINT_PERSON;l.heights=AW_AIMPOINT_HEIGHTS;
    l.orbit=AW_IX_LADDER_ORBIT_BEING;l.tilt_past=1;l.backed=1;l.jump_why=AW_IX_JUMP_NOT_ABOVE;
    AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(!strcmp(out,"the crosshair on 4 heights of its body (0.75, 0.83, 0.90 and 0.70 of its height); the view to it "
                       "tilted past its range where the walk ended; a step back taken; no orbit (not for a person or "
                       "creature); no jump (it is not above the eye); the player's own magic: none of it serves here"));
    /* switched off, or not tried (never told as tried); a creature: its body's middle, no height of a person's */
    l.heights=1;l.heights_off=1;AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(!strncmp(out,"the crosshair on its one aim point, 0.75 of its height (dbg npcaim off); the view",80));
    l.heights_off=0;AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(!strncmp(out,"the crosshair on its one aim point, 0.75 of its height; the view",63) && !strstr(out,"npcaim"));
    l.being=AW_AIMPOINT_CREATURE;AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(!strncmp(out,"the crosshair on the middle of its drawn body; the view",55) && !strstr(out,"placed point"));
    /* a person on the floor above: two jumps, the fatigue read before the first and after the last (the maintainer: the
     * stamina noted), the highest rise of the two; the focus never it, or the ladder's line would not have come */
    l.jumps=2;l.rise=37.6f;l.fatigue_before=152.4f;l.fatigue_after=141;l.fatigue_max=200;
    AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(strstr(out,"; the jump: 2 tries, the feet 38 up at most, fatigue 152 -> 141 of 200, the focus never it; the "
                      "player's own magic"));
    l.jumps=1;AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(strstr(out,"; the jump: 1 try, ") && !strstr(out,"no jump"));
    /* the view past its range and no step back: said, never left out */
    l.backed=0;
    AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(strstr(out,"where the walk ended; no step back; no orbit"));
    /* a door's handle: its crosshair positions; the orbit's other ends, each by name */
    memset(&l,0,sizeof(l));
    l.hinges=12;l.orbit=AW_IX_LADDER_ORBIT_DOOR;
    AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(strstr(out,"(no box of it measured); 12 crosshair positions on the door;") &&
           strstr(out,"no orbit (not for a door)"));
    l.hinges=0;l.orbit=AW_IX_LADDER_ORBIT_NOORBIT;AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(strstr(out,"no orbit (the word noorbit)") && !strstr(out,"crosshair positions on the door"));
    l.orbit=AW_IX_LADDER_ORBIT_HELD;AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(strstr(out,"no orbit (the use key's focus cannot hold it here)"));
    l.orbit=AW_IX_LADDER_ORBIT_BEGIN;l.orbit_why="no place on this level is within its use reach";
    AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(strstr(out,"; the orbit could not begin (no place on this level is within its use reach); no jump (not "
                      "judged); the player's own magic"));
    l.measured=1;l.aims=1;AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(strstr(out,"the crosshair on 1 point over its box;")==out);
    /* every ladder line says what became of his own magic, so its absence is never read as a try */
    for(v=0;v<AW_IX_LADDER_ORBITS;v++){
        l.orbit=v;AW_InteractLadderWords(&l,out,(int)sizeof(out));
        assert(strstr(out,"; the player's own magic: none of it serves here"));
    }
    /* his own magic: each effect that serves the target, by what became of it, the policy named */
    {
        signed char mg[AW_IX_MAGICS];
        memset(mg,0,sizeof(mg));l.magics=mg;l.magic="active";
        AW_InteractLadderWords(&l,out,(int)sizeof(out));
        assert(strstr(out,"; the player's own magic: none of it serves here"));
        mg[AW_IX_MAGIC_LEVITATE]=AW_IX_MG_UNASKED;AW_InteractMagicWords("active",mg,out,(int)sizeof(out));
        assert(!strcmp(out,"; the player's own magic (active): Levitate: does not run on him"));
        mg[AW_IX_MAGIC_TELEKINESIS]=AW_IX_MG_LACKING;mg[AW_IX_MAGIC_LEVITATE]=AW_IX_MG_STOPPED;
        AW_InteractMagicWords("any",mg,out,(int)sizeof(out));
        assert(!strcmp(out,"; the player's own magic (any): Telekinesis: nothing of it he may use, Levitate: ran, its "
                           "flight stopped"));
        mg[AW_IX_MAGIC_TELEKINESIS]=AW_IX_MG_FAILED;mg[AW_IX_MAGIC_LEVITATE]=AW_IX_MG_NONE;
        mg[AW_IX_MAGIC_JUMP]=AW_IX_MG_RAN;
        AW_InteractMagicWords("named",mg,out,(int)sizeof(out));
        assert(!strcmp(out,"; the player's own magic (named): Telekinesis: used, it never took, Jump: ran, the focus "
                           "never it"));
        memset(small,'x',sizeof(small));
        assert(AW_InteractMagicWords("named",mg,small,(int)sizeof(small))==(int)sizeof(small)-1);
        l.magics=NULL;
    }
    /* which effect serves, the reach's before the flight's, each once: Telekinesis in plain sight past the reach (a cup
     * across the gap), never for a person nor an open load door, which it does not reach, nor through a wall */
    {
        aw_ix_magic_t m;
        memset(&m,0,sizeof(m));m.clear=1;m.distance=90;m.reach=72;m.dz=2;
        assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_TELEKINESIS);
        m.being=1;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_NONE);
        m.being=0;m.open_way=1;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_NONE);
        m.open_way=0;m.clear=0;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_NONE);
        m.clear=1;m.distance=72;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_NONE);   /* the reach itself is in it */
        /* a ledge above: Levitate for a person past the reach, or for a thing in reach behind the ledge's edge; not for
         * one level with him or below, nor for one in reach and in sight (the focus is another's: no flight helps) */
        m.dz=60;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_NONE);
        m.clear=0;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_LEVITATE);
        m.clear=1;m.being=1;m.distance=100;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_LEVITATE);
        m.dz=AW_IX_LEVEL;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_NONE);
        m.dz=-60;m.clear=0;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_NONE);
        /* the walk to it stalled short of it, a cup across a gap: Telekinesis, then the flight over it, level with him
         * or below as well; a person there has the flight only; in reach already, or no stall: neither */
        m.blocked=1;m.clear=1;m.being=0;m.dz=2;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_TELEKINESIS);
        m.tried=1u<<AW_IX_MAGIC_TELEKINESIS;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_LEVITATE);
        m.tried=0;m.being=1;m.dz=-30;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_LEVITATE);
        m.clear=0;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_LEVITATE);
        m.distance=70;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_NONE);
        m.distance=100;m.blocked=0;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_NONE);
        m.being=0;
        /* Telekinesis first, then the flight, each once */
        m.dz=60;m.clear=1;m.being=0;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_TELEKINESIS);
        m.tried=1u<<AW_IX_MAGIC_TELEKINESIS;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_LEVITATE);
        m.tried|=1u<<AW_IX_MAGIC_LEVITATE;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_NONE);
        /* the jump's two, only with its word: Feather when his load held him down, Jump when his jumps were too low */
        m.jump_why=AW_IX_JUMP_CANNOT;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_NONE);
        m.jump=1;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_FEATHER);
        m.tried|=1u<<AW_IX_MAGIC_FEATHER;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_NONE);
        m.jump_why=AW_IX_JUMP_SPENT;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_JUMP);
        m.tried|=1u<<AW_IX_MAGIC_JUMP;assert(AW_InteractMagicNext(&m)==AW_IX_MAGIC_NONE);
        for(v=AW_IX_JUMP_UNASKED;v<AW_IX_JUMPS;v++){   /* any other reason: neither would help */
            m.tried=(1u<<AW_IX_MAGIC_TELEKINESIS)|(1u<<AW_IX_MAGIC_LEVITATE);m.jump_why=v;
            assert((AW_InteractMagicNext(&m)!=AW_IX_MAGIC_NONE)==(v==AW_IX_JUMP_CANNOT || v==AW_IX_JUMP_SPENT));
        }
        assert(AW_InteractMagicNext(NULL)==AW_IX_MAGIC_NONE);
        /* their numbers and names; the feet Telekinesis must give, whole feet up (5.5 map units each) */
        assert(AW_InteractMagicEffect(AW_IX_MAGIC_TELEKINESIS)==59 && AW_InteractMagicEffect(AW_IX_MAGIC_LEVITATE)==10 &&
               AW_InteractMagicEffect(AW_IX_MAGIC_FEATHER)==8 && AW_InteractMagicEffect(AW_IX_MAGIC_JUMP)==9 &&
               AW_InteractMagicEffect(AW_IX_MAGIC_NONE)==-1 && AW_InteractMagicEffect(AW_IX_MAGICS)==-1);
        assert(!strcmp(AW_InteractMagicName(AW_IX_MAGIC_LEVITATE),"Levitate") &&
               !strcmp(AW_InteractMagicName(99),"none"));
        assert(AW_InteractMagicNeed(AW_IX_MAGIC_TELEKINESIS,83,72)==2 &&
               AW_InteractMagicNeed(AW_IX_MAGIC_TELEKINESIS,83.2f,72)==3 &&
               AW_InteractMagicNeed(AW_IX_MAGIC_TELEKINESIS,72,72)==0 &&
               AW_InteractMagicNeed(AW_IX_MAGIC_LEVITATE,500,72)==0);
    }
    /* the half round of a person or a door: what it reached, or why there was none; an object's line has no words of it
     * (its orbit's are there), so no reader takes one for the other */
    memset(&l,0,sizeof(l));
    l.orbit=AW_IX_LADDER_ORBIT_BEING;AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(l.side_why==AW_IX_SIDE_ORBIT && !strstr(out,"half round"));
    l.side_why=AW_IX_SIDE_RUN;l.side_right=3;l.side_left=1;l.side_positions=4;
    AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(strstr(out,"; no orbit (not for a person or creature); the half round: 3 stands to the right and 1 to the left, "
                      "30 degrees apart, 4 crosshair positions; no jump ("));
    l.side_right=1;l.side_left=0;l.side_positions=1;AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(strstr(out,"; the half round: 1 stand to the right and 0 to the left, 30 degrees apart, 1 crosshair position; "));
    l.side_why=AW_IX_SIDE_SPOT;AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(strstr(out,"; no half round (the word noorbit); "));
    l.side_why=AW_IX_SIDE_FAR;AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(strstr(out,"; no half round (past the use reach, which it does not bring nearer); "));
    l.side_why=AW_IX_SIDE_OVER;AW_InteractLadderWords(&l,out,(int)sizeof(out));
    assert(strstr(out,"; no half round (it is right above or below); "));
    /* its stands: a quarter to the right, then a quarter to the left, each side from the spot outward; no more */
    {
        static const int stands[]={1,2,3,-1,-2,-3,0,0};
        float right=0,forward=0,middle[2]={0,0},pos[2]={-56,0},last[2],face[2],turned=0,left,far=0;int k,n;
        for(k=0;k<8;k++)assert(AW_InteractSideStand(k)==stands[k]);
        assert(AW_InteractSideStand(-1)==0 && AW_IX_SIDE_STEPS*AW_IX_ORBIT_STEP==90);
        /* a wall on the right costs the rest of the right only; on the left, the rest of all */
        assert(AW_InteractSideNext(0,0)==1 && AW_InteractSideStand(AW_InteractSideNext(0,1))==-1 &&
               AW_InteractSideStand(AW_InteractSideNext(2,1))==-1 && AW_InteractSideStand(AW_InteractSideNext(2,0))==-1 &&
               !AW_InteractSideStand(AW_InteractSideNext(3,1)) && !AW_InteractSideStand(AW_InteractSideNext(5,0)) &&
               !AW_InteractSideStand(AW_InteractSideNext(99,0)));
        /* walked with the orbit's own strafe at the distance the face stood, 56 from a person: every stand is reached (a
         * strafe measured along the first right could never pass 56 to a side), the distance kept within a use reach of
         * 72 and the middle always ahead */
        for(k=0;(n=AW_InteractSideStand(k))!=0;k=AW_InteractSideNext(k,0)){
            int frames=0;
            for(;;){
                left=(float)(n*AW_IX_ORBIT_STEP)-turned;face[0]=middle[0]-pos[0];face[1]=middle[1]-pos[1];
                if(AW_InteractOrbitKeys(middle,56,pos,face,left,&forward,&right)<=AW_IX_ORBIT_REACHED)break;
                assert(++frames<400);
                last[0]=pos[0];last[1]=pos[1];
                {float len=(float)sqrt(face[0]*face[0]+face[1]*face[1]);   /* a frame of 6 units along the keys */
                 pos[0]+=6*(forward*face[0]+right*face[1])/len;pos[1]+=6*(forward*face[1]-right*face[0])/len;}
                turned+=AW_InteractTurned(middle,last,pos);
                left=(float)sqrt(pos[0]*pos[0]+pos[1]*pos[1]);if(left>far)far=left;
            }
            assert(turned>n*AW_IX_ORBIT_STEP-4 && turned<n*AW_IX_ORBIT_STEP+4);
        }
        assert(far<62);
    }
    /* every line whole in the engine's own buffer: the longest words of every way together, the half round of a person or
     * a door or the orbit of an object, never both */
    {
        static char room[2048];int o,s,j,n,most=0,both;signed char mg[AW_IX_MAGICS];
        memset(mg,AW_IX_MG_LACKING,sizeof(mg));mg[0]=AW_IX_MG_NONE;
        for(o=0;o<AW_IX_LADDER_ORBITS;o++)for(s=0;s<AW_IX_SIDES;s++)for(j=0;j<=AW_IX_JUMPS;j++){
            both=o==AW_IX_LADDER_ORBIT_BEING || o==AW_IX_LADDER_ORBIT_DOOR;
            if((s!=AW_IX_SIDE_ORBIT)!=both)continue;
            memset(&l,0,sizeof(l));
            l.being=o==AW_IX_LADDER_ORBIT_BEING?AW_AIMPOINT_PERSON:0;l.heights=AW_AIMPOINT_HEIGHTS;
            l.hinges=o==AW_IX_LADDER_ORBIT_BEING?0:12;l.tilt_past=1;l.backed=1;l.stall=1;l.orbit=o;l.rings=3;l.stands=36;
            l.positions=324;l.crouched=1;l.orbit_why=o==AW_IX_LADDER_ORBIT_RAN?"its time ran out":
                "on this level its use reach ends 100 from its middle, nearer than the player's box beside it allows (100)";
            l.side_why=s;l.side_right=3;l.side_left=3;l.side_positions=78;
            if(j==AW_IX_JUMPS)l.jumps=2;else l.jump_why=j;
            l.headroom=15;l.rise=100;l.fatigue_before=1000;l.fatigue_after=1000;l.fatigue_max=1000;
            l.magic="active";l.magics=mg;
            n=AW_InteractLadderWords(&l,room,(int)sizeof(room));
            if(n>most)most=n;
            assert(strstr(room,"; the player's own magic (active): Telekinesis: nothing of it he may use, Levitate: ") &&
                   strstr(room,", Jump: nothing of it he may use"));
        }
        if(most+1>AW_IX_LADDER_SIZE)printf("the longest ladder words: %d\n",most);
        assert(most>300 && most+1<=AW_IX_LADDER_SIZE);
    }
    /* whether it runs, the first reason named in this order: an object has the orbit; the word; past the reach (going
     * round keeps the distance); right over or under it */
    assert(AW_InteractSideVerdict(1,0,40,72,56)==AW_IX_SIDE_RUN && AW_InteractSideVerdict(1,0,72,72,56)==AW_IX_SIDE_RUN);
    assert(AW_InteractSideVerdict(0,1,90,72,0)==AW_IX_SIDE_ORBIT && AW_InteractSideVerdict(1,1,90,72,0)==AW_IX_SIDE_SPOT &&
           AW_InteractSideVerdict(1,0,72.5f,72,0)==AW_IX_SIDE_FAR && AW_InteractSideVerdict(1,0,40,72,7.9f)==
           AW_IX_SIDE_OVER && AW_InteractSideVerdict(1,0,40,72,AW_IX_SIDE_LEAST)==AW_IX_SIDE_RUN);
    /* the jump: asked for, for a target above, from the ground, standing, able and with room, twice at most; the first
     * reason named, in that order */
    assert(AW_InteractJumpVerdict(0,0,60,0,1,0,300,32)==AW_IX_JUMP_UNASKED);
    assert(AW_InteractJumpVerdict(1,0,60,0,1,0,300,32)==AW_IX_JUMP_OK && AW_InteractJumpVerdict(1,1,60,0,1,0,300,32)==
           AW_IX_JUMP_OK && AW_InteractJumpVerdict(1,AW_IX_JUMP_TRIES,60,0,1,0,300,32)==AW_IX_JUMP_SPENT);
    assert(AW_InteractJumpVerdict(1,0,AW_IX_LEVEL,0,1,0,300,32)==AW_IX_JUMP_NOT_ABOVE &&
           AW_InteractJumpVerdict(1,0,-60,0,1,0,300,32)==AW_IX_JUMP_NOT_ABOVE &&
           AW_InteractJumpVerdict(1,0,AW_IX_LEVEL+.5f,0,1,0,300,32)==AW_IX_JUMP_OK);
    assert(AW_InteractJumpVerdict(1,0,60,1,1,0,300,32)==AW_IX_JUMP_BOOSTED &&
           AW_InteractJumpVerdict(1,0,60,0,0,0,300,32)==AW_IX_JUMP_FOOTING &&
           AW_InteractJumpVerdict(1,0,60,0,1,1,300,32)==AW_IX_JUMP_CROUCHED &&
           AW_InteractJumpVerdict(1,0,60,0,1,0,0,32)==AW_IX_JUMP_CANNOT &&
           AW_InteractJumpVerdict(1,0,60,0,1,0,300,AW_IX_JUMP_ROOM-.5f)==AW_IX_JUMP_ROOMLESS &&
           AW_InteractJumpVerdict(1,0,60,0,1,0,300,AW_IX_JUMP_ROOM)==AW_IX_JUMP_OK);
    /* a debug move is said before the footing it takes away (a noclip flyer is not on the ground either) */
    assert(AW_InteractJumpVerdict(1,0,60,1,0,1,0,0)==AW_IX_JUMP_BOOSTED &&
           AW_InteractJumpVerdict(0,9,-60,1,0,1,0,0)==AW_IX_JUMP_UNASKED);
    AW_InteractJumpWords(AW_IX_JUMP_ROOMLESS,11.6f,out,(int)sizeof(out));
    assert(!strcmp(out,"no room above the head: 12 clear, 16 needed"));
    for(v=AW_IX_JUMP_UNASKED;v<AW_IX_JUMPS;v++){
        AW_InteractJumpWords(v,0,out,(int)sizeof(out));
        assert(out[0] && strcmp(out,"not judged"));
    }
    /* one jump's line: its rise and the fatigue it cost, the focus at its top; a jump that never left the ground says so */
    AW_InteractJumpTryWords(1,2,37.6f,152,147,200,"nothing",1,out,(int)sizeof(out));
    assert(!strcmp(out,"jump 1 of 2: the feet 38 up at the top, fatigue 152 -> 147 of 200, the focus at the top: nothing"));
    AW_InteractJumpTryWords(2,2,0,147,147,200,"",0,out,(int)sizeof(out));
    assert(!strcmp(out,"jump 2 of 2: the feet never left the ground in 0.5 s, fatigue 147 -> 147 of 200, the focus there: "
                       "nothing"));
    AW_InteractJumpTryWords(1,2,20,152,147,200,"it",1,out,(int)sizeof(out));
    assert(strstr(out,"the focus at the top: it"));
    memset(small,'x',sizeof(small));
    assert(AW_InteractJumpTryWords(1,2,37,152,147,200,"nothing",1,small,(int)sizeof(small))==(int)sizeof(small)-1 &&
           !small[sizeof(small)-1]);
    memset(small,'x',sizeof(small));
    assert(AW_InteractLadderWords(&l,small,(int)sizeof(small))==(int)sizeof(small)-1 && small[sizeof(small)-1]==0);
    assert(AW_InteractLadderWords(NULL,out,(int)sizeof(out))==0 && !out[0]);
    /* the send check: the key goes on only in the scene the face looked in, with the game's keys and the focus on it;
     * the gym visit ending (another scene) is named before anything else */
    assert(AW_InteractSendVerdict(1,1,1)==AW_IX_SEND_OK);
    assert(AW_InteractSendVerdict(0,1,1)==AW_IX_SEND_SCENE && AW_InteractSendVerdict(0,0,0)==AW_IX_SEND_SCENE);
    assert(AW_InteractSendVerdict(1,0,1)==AW_IX_SEND_KEYS && AW_InteractSendVerdict(1,0,0)==AW_IX_SEND_KEYS);
    assert(AW_InteractSendVerdict(1,1,0)==AW_IX_SEND_FOCUS);
    assert(strstr(AW_InteractSendWords(AW_IX_SEND_SCENE),"the gym visit ended") &&
           strstr(AW_InteractSendWords(AW_IX_SEND_FOCUS),"no longer it") &&
           strstr(AW_InteractSendWords(AW_IX_SEND_KEYS),"the console") &&
           strcmp(AW_InteractSendWords(AW_IX_SEND_OK),AW_InteractSendWords(AW_IX_SEND_FOCUS)));
    /* LOOK's words: one placement by its number, or a record id of more words */
    assert(AW_InteractFocusWords("ref 117172",&ref,id) && ref==117172 && !id[0]);
    assert(AW_InteractFocusWords("REF 5",&ref,id) && ref==5);
    assert(AW_InteractFocusWords("ref 4294967295",&ref,id) && ref==4294967295ul);
    assert(!AW_InteractFocusWords("ref",&ref,id) && !AW_InteractFocusWords("ref 0",&ref,id) &&
           !AW_InteractFocusWords("ref x1",&ref,id) && !AW_InteractFocusWords("ref 12345678901",&ref,id) &&
           !AW_InteractFocusWords("ref 1 2",&ref,id));
    assert(AW_InteractFocusWords("  caius   cosades ",&ref,id) && !ref && !strcmp(id,"caius cosades"));
    assert(AW_InteractFocusWords("refuge",&ref,id) && !ref && !strcmp(id,"refuge"));   /* an id, never a ref */
    assert(!AW_InteractFocusWords("",&ref,id) && !AW_InteractFocusWords("   ",&ref,id) &&
           !AW_InteractFocusWords(NULL,&ref,id));
    memset(out,'a',AW_IX_ID-1);out[AW_IX_ID-1]=0;
    assert(AW_InteractFocusWords(out,&ref,id) && strlen(id)==AW_IX_ID-1);
    out[AW_IX_ID-1]='a';out[AW_IX_ID]=0;
    assert(!AW_InteractFocusWords(out,&ref,id));
}

/* DBG-INTERACT-FIND-LADDER-75 (aw_interact.h "the proof"): ready, used and verified never told as one another; for each
 * kind its own result proven, and the same change by another's hand not */
static void proof_checks(void){
    aw_ix_seen_t b,n;char why[AW_IX_PROOF_TEXT],small[12];unsigned long r=0;int k;
    static const int beings[2]={AW_TPI_PERSON,AW_TPI_CREATURE},things[2]={AW_TPI_ITEM,AW_TPI_LIGHT};
    assert(!strcmp(AW_InteractProofWord(AW_IX_PROOF_NEVER),"never READY") &&
           !strcmp(AW_InteractProofWord(AW_IX_PROOF_READY),"READY, not used") &&
           !strcmp(AW_InteractProofWord(AW_IX_PROOF_USED),"USED, not verified") &&
           !strcmp(AW_InteractProofWord(AW_IX_PROOF_VERIFIED),"VERIFIED") &&
           !strcmp(AW_InteractProofWord(99),"never READY"));       /* never the best word for an unknown one */
#define PROOF(kind) AW_InteractProof(kind,&b,&n,why,(int)sizeof(why))
#define BOTH() do{memset(&b,0,sizeof(b));b.items=-1;b.door=-1;b.scene=7;n=b;}while(0)
    /* a person or a creature: its own dialogue or the strip of its own things; another's window never, and then the run
     * is told as interrupted; a window that does not tell whose it is: used, not verified, and not interrupted */
    for(k=0;k<2;k++){
        BOTH();n.screen=AW_IX_SCREEN_DIALOGUE;n.whose=AW_IX_WHOSE_IT;
        assert(PROOF(beings[k])==AW_IX_PROOF_VERIFIED && !strcmp(why,"the dialogue window is its own"));
        assert(!AW_InteractWrongWindow(beings[k],&b,&n));
        n.whose=AW_IX_WHOSE_OTHER;
        assert(PROOF(beings[k])==AW_IX_PROOF_USED && strstr(why,"another's") && AW_InteractWrongWindow(beings[k],&b,&n));
        n.whose=AW_IX_WHOSE_UNKNOWN;
        assert(PROOF(beings[k])==AW_IX_PROOF_USED && strstr(why,"does not tell") && !AW_InteractWrongWindow(beings[k],&b,&n));
        n.screen=AW_IX_SCREEN_CONTAINER;n.whose=AW_IX_WHOSE_IT;
        assert(PROOF(beings[k])==AW_IX_PROOF_VERIFIED && strstr(why,"strip"));
        n.whose=AW_IX_WHOSE_OTHER;
        assert(PROOF(beings[k])==AW_IX_PROOF_USED && AW_InteractWrongWindow(beings[k],&b,&n));
        /* a message box, a book or nothing at all is no talk */
        n.screen=AW_IX_SCREEN_MESSAGEBOX;n.whose=AW_IX_WHOSE_NONE;
        assert(PROOF(beings[k])==AW_IX_PROOF_USED && strstr(why,"no dialogue window"));
        n.screen=AW_IX_SCREEN_BOOK;n.whose=AW_IX_WHOSE_IT;assert(PROOF(beings[k])==AW_IX_PROOF_USED);
        BOTH();assert(PROOF(beings[k])==AW_IX_PROOF_USED);
        /* a window open before the use already is not what the use did */
        b.screen=n.screen=AW_IX_SCREEN_DIALOGUE;n.whose=AW_IX_WHOSE_IT;assert(PROOF(beings[k])==AW_IX_PROOF_USED);
        n.whose=AW_IX_WHOSE_OTHER;assert(!AW_InteractWrongWindow(beings[k],&b,&n));
    }
    /* a container: its own strip; another's interrupts; a dialogue a script starts there does not, and proves nothing */
    BOTH();n.screen=AW_IX_SCREEN_CONTAINER;n.whose=AW_IX_WHOSE_IT;
    assert(PROOF(AW_TPI_CONTAINER)==AW_IX_PROOF_VERIFIED);
    n.whose=AW_IX_WHOSE_OTHER;assert(PROOF(AW_TPI_CONTAINER)==AW_IX_PROOF_USED && AW_InteractWrongWindow(AW_TPI_CONTAINER,&b,&n));
    n.screen=AW_IX_SCREEN_DIALOGUE;
    assert(PROOF(AW_TPI_CONTAINER)==AW_IX_PROOF_USED && strstr(why,"no strip") && !AW_InteractWrongWindow(AW_TPI_CONTAINER,&b,&n));
    n.whose=AW_IX_WHOSE_IT;assert(PROOF(AW_TPI_CONTAINER)==AW_IX_PROOF_USED);
    /* an item or a light: gone AND carried one more; each alone is told as what it is */
    for(k=0;k<2;k++){
        BOTH();b.items=2;n.items=3;n.gone=1;
        assert(PROOF(things[k])==AW_IX_PROOF_VERIFIED && !strcmp(why,"its placement is gone and 3 carried, was 2"));
        n.items=2;assert(PROOF(things[k])==AW_IX_PROOF_USED && strstr(why,"not up (2, was 2)"));
        n.items=3;n.gone=0;assert(PROOF(things[k])==AW_IX_PROOF_USED && strstr(why,"still there"));
        n.items=1;n.gone=1;assert(PROOF(things[k])==AW_IX_PROOF_USED);
        b.gone=1;n.items=3;assert(PROOF(things[k])==AW_IX_PROOF_USED);     /* gone before the use: not this take */
        BOTH();n.gone=1;assert(PROOF(things[k])==AW_IX_PROOF_USED);        /* no count to compare */
        BOTH();b.items=n.items=0;n.screen=AW_IX_SCREEN_BOOK;n.whose=AW_IX_WHOSE_IT;
        assert(PROOF(things[k])==AW_IX_PROOF_VERIFIED && strstr(why,"reader"));
        n.whose=AW_IX_WHOSE_UNKNOWN;assert(PROOF(things[k])==AW_IX_PROOF_USED);   /* a carried book's reader */
        n.whose=AW_IX_WHOSE_OTHER;assert(PROOF(things[k])==AW_IX_PROOF_USED && !AW_InteractWrongWindow(things[k],&b,&n));
        BOTH();b.items=n.items=0;assert(PROOF(things[k])==AW_IX_PROOF_USED && strstr(why,"neither"));
    }
    /* a door: its own turn, or its own load (into another map or the same one again); another's load proves nothing,
     * whatever its row then says */
    BOTH();b.door=0;n.door=1;assert(PROOF(AW_TPI_DOOR)==AW_IX_PROOF_VERIFIED && !strcmp(why,"it stands open now, was closed"));
    b.door=1;n.door=0;assert(PROOF(AW_TPI_DOOR)==AW_IX_PROOF_VERIFIED && !strcmp(why,"it stands closed now, was open"));
    n.door=1;assert(PROOF(AW_TPI_DOOR)==AW_IX_PROOF_USED && strstr(why,"did not move"));
    n.door=-1;assert(PROOF(AW_TPI_DOOR)==AW_IX_PROOF_USED);
    /* DBG-GOTO-HINGED-DOOR-NAMED-MAP-74: its leaf part way proves nothing, and the reason says how far it is */
    b.door=AW_IX_LEAF_SHUT;n.door=AW_IX_LEAF_PART;n.degrees=13;n.held=1;
    assert(PROOF(AW_TPI_DOOR)==AW_IX_PROOF_USED &&
           !strcmp(why,"its leaf is at 13 of 90 degrees, held against the player, not at rest open or shut"));
    n.held=0;assert(PROOF(AW_TPI_DOOR)==AW_IX_PROOF_USED && !strcmp(why,"its leaf is at 13 of 90 degrees, not at rest open or shut"));
    b.door=AW_IX_LEAF_PART;n.door=AW_IX_LEAF_OPEN;
    assert(PROOF(AW_TPI_DOOR)==AW_IX_PROOF_VERIFIED && !strcmp(why,"it stands open now, was part way"));
    BOTH();n.scene=8;n.by_it=1;assert(PROOF(AW_TPI_DOOR)==AW_IX_PROOF_VERIFIED);
    n.by_it=0;assert(PROOF(AW_TPI_DOOR)==AW_IX_PROOF_USED && strstr(why,"not by this door"));
    b.door=0;n.door=1;assert(PROOF(AW_TPI_DOOR)==AW_IX_PROOF_USED);
    BOTH();n.loaded=1;n.by_it=1;assert(PROOF(AW_TPI_DOOR)==AW_IX_PROOF_VERIFIED);
    BOTH();n.by_it=1;assert(PROOF(AW_TPI_DOOR)==AW_IX_PROOF_USED);         /* its load of before the use */
    /* an activator (and any other kind) has no result of its own: never verified, whatever changed */
    BOTH();n.scene=8;n.loaded=n.by_it=n.gone=1;n.movers=3;n.items=9;n.screen=AW_IX_SCREEN_DIALOGUE;n.whose=AW_IX_WHOSE_IT;
    assert(PROOF(AW_TPI_ACTIVATOR)==AW_IX_PROOF_USED && PROOF(AW_TPI_NONE)==AW_IX_PROOF_USED && strstr(why,"done line"));
    n.whose=AW_IX_WHOSE_OTHER;
    assert(!AW_InteractWrongWindow(AW_TPI_ACTIVATOR,&b,&n) && !AW_InteractWrongWindow(AW_TPI_DOOR,&b,&n));
    /* no look, no room: never verified; the words are cut, never written past */
    assert(AW_InteractProof(AW_TPI_PERSON,NULL,&n,why,(int)sizeof(why))==AW_IX_PROOF_USED && !why[0]);
    BOTH();memset(small,'x',sizeof(small));
    assert(AW_InteractProof(AW_TPI_PERSON,&b,&n,small,(int)sizeof(small))==AW_IX_PROOF_USED && !small[sizeof(small)-1]);
    BOTH();b.items=2147483646l;n.items=2147483646l;n.gone=1;(void)PROOF(AW_TPI_ITEM);assert(strlen(why)<sizeof(why)-1);
#undef PROOF
#undef BOTH
    /* the gym's box (the outside review's cases): the three counts up by one each, and nothing less or more. A second
     * open for the one use, a token given and not carried, one carried from elsewhere, counts of before the use, or its
     * visit over: not verified; no window of anyone's proves it or ends it as interrupted */
#define GYM(o,t,c) do{n=b;n.gym_opens+=(unsigned long)(o);n.gym_tokens+=(unsigned long)(t);n.gym_carried+=(c);}while(0)
#define BOX() AW_InteractProof(AW_TPI_CONTAINER,&b,&n,why,(int)sizeof(why))
    memset(&b,0,sizeof(b));b.items=-1;b.door=-1;b.scene=7;b.gym=1;b.gym_opens=4;b.gym_tokens=4;b.gym_carried=3;
    GYM(1,1,1);
    assert(BOX()==AW_IX_PROOF_VERIFIED &&
           !strcmp(why,"its opens (5), its tokens (5) and the tokens carried (4) are each up by one"));
    assert(AW_InteractChanges(&b,&n)==AW_IX_CONTAINER);
    GYM(0,0,0);
    assert(BOX()==AW_IX_PROOF_USED && strstr(why,"up by 0") && !AW_InteractChanges(&b,&n));   /* a stale success line */
    GYM(2,2,2);assert(BOX()==AW_IX_PROOF_USED && strstr(why,"opens are up by 2") && strstr(why,"one each"));
    GYM(2,1,1);assert(BOX()==AW_IX_PROOF_USED);
    GYM(1,0,0);assert(BOX()==AW_IX_PROOF_USED && strstr(why,"tokens by 0"));
    GYM(1,1,0);assert(BOX()==AW_IX_PROOF_USED && strstr(why,"carried by 0"));
    GYM(1,1,2);assert(BOX()==AW_IX_PROOF_USED);
    GYM(0,0,1);assert(BOX()==AW_IX_PROOF_USED && !AW_InteractChanges(&b,&n));
    GYM(1,1,1);n.gym=0;assert(BOX()==AW_IX_PROOF_USED && strstr(why,"visit"));
    assert(!AW_InteractChanges(&b,&n));
    GYM(0,0,0);n.screen=AW_IX_SCREEN_CONTAINER;n.whose=AW_IX_WHOSE_IT;assert(BOX()==AW_IX_PROOF_USED);
#undef GYM
#undef BOX
    /* the load's own record: a load door's number and nothing after it; anything else is no door of ours */
    assert(AW_InteractViaDoor("door 182002",&r) && r==182002 && AW_InteractViaDoor("door 5",NULL));
    assert(!AW_InteractViaDoor("door",&r) && !AW_InteractViaDoor("door ",&r) && !AW_InteractViaDoor("door 0",&r) &&
           !AW_InteractViaDoor("door 12x",&r) && !AW_InteractViaDoor("script Position",&r) &&
           !AW_InteractViaDoor("dbg tp ref 5",&r) && !AW_InteractViaDoor("",&r) && !AW_InteractViaDoor(NULL,&r) && r==182002);
    /* the coin piles that are money when taken; gold_001 itself is the count already */
    assert(AW_InteractCoins("gold_005") && AW_InteractCoins("Gold_010") && AW_InteractCoins("GOLD_025") &&
           AW_InteractCoins("gold_100"));
    assert(!AW_InteractCoins("gold_001") && !AW_InteractCoins("gold_1000") && !AW_InteractCoins("gold_") &&
           !AW_InteractCoins("gol") && !AW_InteractCoins("") && !AW_InteractCoins(NULL) && !AW_InteractCoins("silver_005"));
}

/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (v0.0.76-dev1): the use key's reach for dbg rest N bed REF, dbg levelup bed REF and
 * dbg levelup read REF (AW_InteractRangeWords). Up to v0.0.76-dev1 each used its bed or book from anywhere on the map.
 * In the honest lane: within the activation reach (48, AW_InteractUseReach for a thing), at it, and just past it; far
 * past it, with the walk named; not placed in this scene; a book with Telekinesis's 30 more; a short buffer. In the
 * assisted lane no check, said, with the distance when one was measured. The references are Caius's bed (57329,
 * active_de_p_bed_04, the main quest's level-up rests) and Ahnassi's (276438, the rest macros); the distances are
 * the words' test values, not measured spots. */
static void range_checks(void){
    char out[224],small[16];float reach=AW_InteractUseReach(0,0,48);
    assert(reach==48);
    assert(AW_InteractRangeWords(0,30.6f,reach,"bed",57329,out,sizeof(out)));
    assert(!strcmp(out,"the bed 57329 is 30.6 from the eye, within the use reach 48.0"));
    assert(AW_InteractRangeWords(0,48,reach,"bed",57329,out,sizeof(out)));            /* at the reach: within it */
    assert(!strcmp(out,"the bed 57329 is 48.0 from the eye, within the use reach 48.0"));
    assert(!AW_InteractRangeWords(0,48.1f,reach,"bed",57329,out,sizeof(out)));       /* just past it: refused */
    assert(!strcmp(out,"the bed 57329 is 48.1 from the eye, past the use reach 48.0: walk to it first (dbg goto ref "
                       "57329 walk)"));
    assert(!AW_InteractRangeWords(0,312.4f,reach,"bed",276438,out,sizeof(out)));
    assert(!strcmp(out,"the bed 276438 is 312.4 from the eye, past the use reach 48.0: walk to it first (dbg goto ref "
                       "276438 walk)"));
    assert(!AW_InteractRangeWords(0,-1,reach,"book",12345,out,sizeof(out)));
    assert(!strcmp(out,"the book 12345 is not placed in this scene: no spot within the use reach 48.0 of it to use it "
                       "from"));
    assert(!AW_InteractRangeWords(0,-1e9f,reach,"bed",57329,out,sizeof(out)));
    /* Telekinesis 30: a thing's reach 78 (AW_InteractReachNow), so a book 60 away is in it */
    assert(!AW_InteractRangeWords(0,60,reach,"book",12345,out,sizeof(out)));
    assert(AW_InteractRangeWords(0,60,AW_InteractReachNow(0,0,reach,30),"book",12345,out,sizeof(out)));
    assert(!strcmp(out,"the book 12345 is 60.0 from the eye, within the use reach 78.0"));
    /* the assisted lane: no reach check, said */
    assert(AW_InteractRangeWords(1,312.4f,reach,"bed",276438,out,sizeof(out)));
    assert(!strcmp(out,"the assisted lane: no reach check (the bed 276438 is 312.4 from the eye, the use reach 48.0)"));
    assert(AW_InteractRangeWords(1,-1,reach,"bed",276438,out,sizeof(out)));
    assert(!strcmp(out,"the assisted lane: no reach check (the bed 276438 is not placed in this scene)"));
    /* a short buffer: the words cut, never overrun; the verdict the same */
    assert(!AW_InteractRangeWords(0,100,reach,"bed",57329,small,sizeof(small)) && strlen(small)==sizeof(small)-1);
    assert(AW_InteractRangeWords(0,10,reach,NULL,57329,out,sizeof(out)) && !strncmp(out,"the target 57329 is 10.0",24));
}

/* INTERACT-WALK-BLOCKED-BY-WANDERER-75 (v0.0.76): the blocked end's words of the one who holds the link. The names and
 * references are the Hall of Wisdom's wanderer (Delmene Helas, 482631) and the Canon Offices' (Adrusu Rothrano,
 * 217032); the places are the words' test values, not measured spots. Up to v0.0.76-dev3 the end named her by her
 * name alone, as it names a wall. */
static void held_checks(void){
    char out[256],small[24];const float at[3]={1303.7f,776.2f,3184.0f},neg[3]={-127.6f,-62.7f,-9.9f};int n;
    n=AW_InteractHeldWords("delmene helas",0,482631,at,3,out,sizeof(out));
    assert(!strcmp(out,"held by a person who is not fighting and stays in the way: delmene helas (reference 482631), "
                       "standing at local 1303 776 3184, still there after 3 waits; the walk does not pass there"));
    assert(n==(int)strlen(out));
    /* the place cut toward zero, as the place words are; one wait said so */
    AW_InteractHeldWords("adrusu rothrano",0,217032,neg,1,out,sizeof(out));
    assert(strstr(out,"adrusu rothrano (reference 217032), standing at local -127 -62 -9, still there after 1 wait; ")!=NULL);
    /* a creature, no reference, no name, no place */
    AW_InteractHeldWords(NULL,1,0,NULL,0,out,sizeof(out));
    assert(!strcmp(out,"held by a creature that is not fighting and stays in the way: someone (no reference), standing "
                       "at a place not measured, still there after 0 waits; the walk does not pass there"));
    AW_InteractHeldWords("",0,482631,at,2,out,sizeof(out));
    assert(!strncmp(out,"held by a person who is not fighting and stays in the way: someone (reference 482631)",85));
    /* a short buffer: cut, never overrun, the length the one written */
    n=AW_InteractHeldWords("delmene helas",0,482631,at,3,small,sizeof(small));
    assert(n==(int)sizeof(small)-1 && strlen(small)==sizeof(small)-1);
    assert(AW_InteractHeldWords("delmene helas",0,482631,at,3,small,0)==0);
}

/* PLAYTHROUGH-HEALTH-CHECK-REST-77 round 2 (the review of ec750c5199): a walk attacked, then held for dbg autorest's
 * recovery, NEVER travels on hurt after a recovery that cannot heal him. The two rules run as the engine runs them, a
 * frame at a time (FB_DT seconds): dbg autorest's (aw_fight_rules.c AW_AutorestStep, End, Asked, Outcome, as aw_fight.c
 * autorest_frame and ar_ask call them) before the walk's hold (aw_interact_rules.c AW_InteractFightBackStep, as
 * aw_interact.c fb_hold calls it); the rest's hours by the rest window's own rules (aw_rest_rules.c AW_RestUntilHealed,
 * AW_RestRestore). PROGRESS counts the frames the walk's own frame went on (the walk's keys moved him). Fails on
 * ec750c5199, whose hold released after a refused, given-up or expired rest with the player hurt (AW_AutorestOwed 0),
 * and whose rest counted as healed with every hour passed (Endurance 0: 60 of 100 health "healed"). */
#define FB_DT 0.125
typedef struct {
    /* the game */
    float health,health_max,magicka,magicka_max,endurance;
    int answer;               /* what the rest window answers an ask with no enemy near (AW_REST_HEALED_*) */
    double near_until;        /* enemies near (the window refuses: ENEMIES) until then */
    double fight_until;       /* the fight runs until then (the walk's fight back and autorest's fight) */
    int rest_frames;          /* frames a rest's hours take */
    double box_until;         /* the level-up box after a full rest stays up until then (0 none) */
    float level_up;           /* the new maximum's rise after a full rest (the level-up) */
    int autorest_on;
    /* dbg autorest (aw_fight.c ar) */
    int ar_state,ar_end,ar_tries,ar_fighting,resting_left,all_hours,acts[16];
    double quiet_from,waiting_from;float health_at_ask;unsigned long owe;
    int failed;               /* round 3: a walk gave up on the recovery (aw_fight.c ar.failed) */
    /* the walk (aw_interact.c fb) */
    int walk_on,hold,why,stops,releases,rests_held;double rest_from,box_from;unsigned long owed;long progress;
    double now;
} fb_sim_t;
static void fb_sim_start(fb_sim_t *s,float health,float endurance,int answer){
    memset(s,0,sizeof(*s));
    s->health=health;s->health_max=100;s->magicka=s->magicka_max=80;s->endurance=endurance;s->answer=answer;
    s->rest_frames=8;s->autorest_on=1;s->walk_on=1;s->hold=AW_IX_FB_OFF;s->fight_until=1.0;s->now=0;
}
static int fb_sim_rest_may(const fb_sim_t *s){return !s->walk_on || s->hold==AW_IX_FB_REST;}   /* AW_InteractRestMay */
static void fb_sim_ask(fb_sim_t *s){   /* aw_fight.c ar_ask, the rest window answering as aw_wait.c does */
    int r=s->now<s->near_until?AW_REST_HEALED_ENEMIES:
          s->health>=s->health_max && s->magicka>=s->magicka_max?AW_REST_HEALED_FULL:s->answer;
    s->ar_state=AW_AutorestAsked(r,&s->ar_end);
    if(r==AW_REST_HEALED_STARTED){s->ar_tries++;s->health_at_ask=s->health;s->resting_left=s->rest_frames;s->all_hours=0;}
    if(r==AW_REST_HEALED_ENEMIES && !s->waiting_from)s->waiting_from=s->now;
}
static void fb_sim_autorest(fb_sim_t *s){   /* aw_fight.c autorest_frame */
    aw_autorest_view_t v;int act;
    if(!s->autorest_on){s->failed=0;return;}   /* off: its state zeroed (aw_fight.c autorest_command) */
    if(s->resting_left>0 && !--s->resting_left){   /* the rest's hours end: restored by the rules, the level-up */
        aw_rest_settings_t rs;aw_rest_body_t b;int hours;
        memset(&rs,0,sizeof(rs));rs.rest_magic=.15f;rs.enc_str=5;memset(&b,0,sizeof(b));
        b.health=s->health;b.health_max=s->health_max;b.magicka=s->magicka;b.magicka_max=s->magicka_max;
        b.endurance=s->endurance;b.intelligence=40;b.strength=50;
        hours=AW_RestUntilHealed(&rs,&b);assert(hours>=1);
        AW_RestRestore(&rs,&b,(float)hours,1);
        s->health=b.health;s->magicka=b.magicka;s->all_hours=1;
        if(s->level_up>0){s->health_max+=s->level_up;s->level_up=0;s->box_until=s->now+2.0;}
    }
    memset(&v,0,sizeof(v));
    v.fighting=s->now<s->fight_until;s->ar_fighting=v.fighting;
    if(v.fighting || !s->quiet_from)s->quiet_from=s->now;
    v.quiet=(float)(s->now-s->quiet_from);
    v.keys=!(s->now<s->box_until);v.ready=v.keys && fb_sim_rest_may(s);
    v.resting=s->resting_left>0;v.full=s->all_hours;v.tries=s->ar_tries;
    v.injured=s->health<s->health_max;v.health_now=s->health;v.health_at_ask=s->health_at_ask;v.end=s->ar_end;
    if(s->ar_state==AW_AUTOREST_WAITING){v.near=s->now<s->near_until;v.waited=(float)(s->now-s->waiting_from);}
    s->ar_state=AW_AutorestStep(s->ar_state,&v,&act);
    s->ar_end=AW_AutorestEnd(s->ar_end,act);
    s->failed=AW_AutorestFailedKept(s->failed,act,v.injured);   /* round 3 */
    if(act>=0 && act<16)s->acts[act]++;
    switch(act){
    case AW_AUTOREST_FOUGHT:s->owe++;s->ar_tries=0;s->waiting_from=0;break;
    case AW_AUTOREST_OVER:case AW_AUTOREST_AGAIN:if(v.ready)fb_sim_ask(s);break;
    case AW_AUTOREST_ASK:fb_sim_ask(s);break;
    }
}
static void fb_sim_walk(fb_sim_t *s){   /* aw_interact.c fb_hold, then the walk's own frame */
    aw_ix_fb_view_t v;int act,why=-1;unsigned long request;
    if(!s->walk_on)return;
    memset(&v,0,sizeof(v));
    v.hold=s->hold;
    v.fight_running=s->hold==AW_IX_FB_FIGHT && s->now<s->fight_until;
    v.attacker=s->hold!=AW_IX_FB_FIGHT && s->now<s->fight_until;
    v.walking=v.travels=1;
    v.recovery=AW_AutorestOutcome(s->autorest_on,s->ar_state,s->ar_fighting,s->ar_end);
    request=s->autorest_on?(s->owe?s->owe:1):0;v.new_request=request && request!=s->owed;
    v.injured=s->health<s->health_max;
    v.failed=s->autorest_on && s->failed;   /* aw_fight.c AW_AutorestFailed */
    if(s->hold==AW_IX_FB_REST){
        v.held=s->now-s->rest_from;v.box=s->now<s->box_until;
        if(!v.box)s->box_from=0;else{if(!s->box_from)s->box_from=s->now;v.box_held=s->now-s->box_from;}
    }
    act=AW_InteractFightBackStep(&v,&why);
    switch(act){
    case AW_IX_FB_START_FIGHT:s->hold=AW_IX_FB_FIGHT;break;
    case AW_IX_FB_START_REST:s->hold=AW_IX_FB_REST;s->rest_from=s->now;s->box_from=0;s->owed=request;s->rests_held++;break;
    case AW_IX_FB_RELEASE:s->hold=AW_IX_FB_OFF;s->releases++;break;
    case AW_IX_FB_STOP:   /* fail("interrupted", ...): the run ends, its done line's outcome */
        /* round 3, aw_interact.c fb_stop: an EXPIRED or HURT stop gives the recovery up (AW_AutorestWalkFailed) */
        if((why==AW_IX_FB_WHY_EXPIRED || why==AW_IX_FB_WHY_HURT) && s->autorest_on)s->failed=1;
        s->hold=AW_IX_FB_OFF;s->stops++;s->why=why;s->walk_on=0;
        assert(!AW_InteractNextLeg(3,1,1,"failed: interrupted"));   /* no point or leg after it */
        break;
    }
    if(act==AW_IX_FB_WALK)s->progress++;   /* the walk's own frame: his keys move him on */
    else assert(!AW_InteractFightBackMoves(act) || act==AW_IX_FB_FIGHTING);
}
/* SECONDS of frames, autorest's frame before the walk's; 1 when the walk stopped */
static int fb_sim_run(fb_sim_t *s,double seconds){
    double end=s->now+seconds;
    while(s->now<end-1e-9){fb_sim_autorest(s);fb_sim_walk(s);s->now+=FB_DT;}
    return !s->walk_on;
}
static void fightback_recovery_checks(void){
    aw_ix_fb_view_t v;int why;fb_sim_t s;long before;
    /* the rule alone. Walking: no recovery, or one under way with nothing new and him not hurt: the walk goes on */
    memset(&v,0,sizeof(v));v.walking=v.travels=1;
    assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_WALK && why==AW_IX_FB_WHY_NONE);
    v.attacker=1;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_START_FIGHT);
    v.attacker=0;v.recovery=AW_IX_RECOVERY_PENDING;v.new_request=1;
    assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_START_REST);
    v.new_request=0;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_WALK);   /* held for already, not hurt */
    v.injured=1;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_START_REST);   /* hurt: held for again */
    v.walking=0;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_WALK);   /* flying: the rest is asked on the ground */
    /* round 4: a way about to set out (the set-out view: a run, a leg, the teleport, a flight, his own Levitate) holds for
     * a recovery still pending before anything of it is sent, hurt or for a fight not held for yet; not hurt and held
     * for already, it goes */
    v.sets_out=1;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_START_REST);
    v.injured=0;v.new_request=1;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_START_REST);
    v.new_request=0;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_WALK);
    /* round 5: about to set out with a fight on (FIGHTING): an attacker not kept is fought back first, hurt or not; none
     * to fight back now and not every fighter at him kept: held for as the rest is (hurt, or a fight not held for yet);
     * every fighter at him kept: it goes, the one exception; a walk under way reads its attackers every frame */
    v.recovery=AW_IX_RECOVERY_FIGHTING;v.injured=1;v.fighting_kept=0;v.attacker=1;
    assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_START_FIGHT);
    v.injured=0;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_START_FIGHT);
    v.attacker=0;v.injured=1;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_START_REST && why==AW_IX_FB_WHY_NONE);
    v.injured=0;v.new_request=1;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_START_REST);
    v.new_request=0;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_WALK);   /* held for already, not hurt */
    v.injured=1;v.fighting_kept=1;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_WALK);   /* every one kept */
    v.fighting_kept=0;v.sets_out=0;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_WALK);
    v.recovery=AW_IX_RECOVERY_PENDING;
    v.injured=1;v.sets_out=0;
    /* walking or about to set out hurt after a recovery that cannot heal: STOP, never a step */
    v.recovery=AW_IX_RECOVERY_BLOCKED;v.injured=1;v.walking=1;
    assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_STOP && why==AW_IX_FB_WHY_BLOCKED);
    v.walking=0;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_STOP);   /* the flight, the jump, the teleport too */
    v.travels=0;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_WALK);   /* the use's watch, the map's load */
    v.travels=1;v.injured=0;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_WALK);   /* healed otherwise: walks */
    v.recovery=AW_IX_RECOVERY_NONE;v.injured=1;   /* dbg autorest off: nothing asked of the walk, as before */
    assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_WALK);
    /* the fight back: its keys while it runs; over: held for a recovery under way, else released, never hurt after a
     * recovery that cannot heal */
    memset(&v,0,sizeof(v));v.hold=AW_IX_FB_FIGHT;v.fight_running=1;v.walking=v.travels=1;v.attacker=1;
    assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_FIGHTING && AW_InteractFightBackMoves(AW_IX_FB_FIGHTING));
    v.fight_running=0;v.attacker=0;v.dead=1;
    assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_STOP && why==AW_IX_FB_WHY_DIED);
    v.dead=0;v.recovery=AW_IX_RECOVERY_PENDING;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_START_REST);
    v.recovery=AW_IX_RECOVERY_BLOCKED;v.injured=1;
    assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_STOP && why==AW_IX_FB_WHY_BLOCKED);
    v.recovery=AW_IX_RECOVERY_HEALED;v.injured=0;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_RELEASE);
    v.recovery=AW_IX_RECOVERY_FIGHTING;v.injured=1;   /* one kept still at him: the walk goes on, as before */
    assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_RELEASE);
    /* the hold for the rest: held while it comes and passes, AW_IX_REST_WAIT at most; past it hurt: STOP */
    memset(&v,0,sizeof(v));v.hold=AW_IX_FB_REST;v.walking=v.travels=1;v.recovery=AW_IX_RECOVERY_PENDING;v.injured=1;
    v.held=AW_IX_REST_WAIT-.01;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_HOLD);
    v.held=AW_IX_REST_WAIT;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_STOP && why==AW_IX_FB_WHY_EXPIRED);
    v.injured=0;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_RELEASE);   /* the rest for magicka alone */
    v.held=10;v.recovery=AW_IX_RECOVERY_HEALED;v.injured=0;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_RELEASE);
    v.injured=1;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_STOP && why==AW_IX_FB_WHY_HURT);
    v.recovery=AW_IX_RECOVERY_BLOCKED;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_STOP && why==AW_IX_FB_WHY_BLOCKED);
    v.recovery=AW_IX_RECOVERY_NONE;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_RELEASE);   /* turned off */
    /* round 4: a fight on while the rest hold holds (one it cannot fight back now: a window over the game, the run not
     * walking) is a recovery under way unless every fighter at him is a kept one; then he goes on, as at the fight
     * back's end */
    v.recovery=AW_IX_RECOVERY_FIGHTING;v.injured=1;v.fighting_kept=0;v.held=10;
    assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_HOLD);
    v.held=AW_IX_REST_WAIT;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_STOP && why==AW_IX_FB_WHY_EXPIRED);
    v.held=10;v.fighting_kept=1;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_RELEASE);
    v.fighting_kept=0;v.held=10;
    v.recovery=AW_IX_RECOVERY_PENDING;v.attacker=1;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_START_FIGHT);
    v.attacker=0;v.box=1;v.box_held=AW_IX_BOX_WAIT-1;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_HOLD);
    v.box_held=AW_IX_BOX_WAIT;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_STOP && why==AW_IX_FB_WHY_BOX);
    v.dead=1;v.box=0;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_STOP && why==AW_IX_FB_WHY_DIED);
    {int a;for(a=AW_IX_FB_WALK;a<=AW_IX_FB_STOP;a++)
        assert(AW_InteractFightBackMoves(a)==(a==AW_IX_FB_WALK || a==AW_IX_FB_FIGHTING));}
    /* the point after: only when the run reached its point and one follows */
    assert(AW_InteractNextLeg(3,1,0,"reached") && AW_InteractNextLeg(3,3,1,"reached") && !AW_InteractNextLeg(3,3,0,"reached"));
    assert(!AW_InteractNextLeg(3,1,1,"failed: interrupted") && !AW_InteractNextLeg(0,0,1,"reached"));
    assert(!AW_InteractNextLeg(3,1,1,NULL));
    assert(AW_IX_REST_WAIT>AW_AUTOREST_WAIT+10 && AW_IX_FIGHT_KEPT>=4);   /* past autorest's own wait for enemies */
    assert(AW_IX_RECOVERY_BLOCKED==AW_AUTOREST_RECOVERY_BLOCKED && AW_IX_RECOVERY_PENDING==AW_AUTOREST_RECOVERY_PENDING &&
           AW_IX_RECOVERY_HEALED==AW_AUTOREST_RECOVERY_HEALED && AW_IX_RECOVERY_FIGHTING==AW_AUTOREST_RECOVERY_FIGHTING);

    /* FRAMES. 1: a cell where the rest window offers only Wait, 60 of 100 health after the fight: the rest refused, the
     * walk stops where the fight left him, never a step on; a walk set out again hurt stops at its first frame; healed
     * by his own means (a potion), the walk goes on */
    fb_sim_start(&s,60,50,AW_REST_HEALED_WAIT_ONLY);
    assert(fb_sim_run(&s,10));
    assert(s.why==AW_IX_FB_WHY_BLOCKED && s.progress==0 && s.releases==0 && s.health==60);
    assert(s.ar_end==AW_AUTOREST_END_BLOCKED && s.acts[AW_AUTOREST_HEALED]==0);
    s.walk_on=1;s.hold=AW_IX_FB_OFF;assert(fb_sim_run(&s,FB_DT) && s.progress==0 && s.why==AW_IX_FB_WHY_BLOCKED);
    s.walk_on=1;s.health=100;   /* a potion: health at its maximum */
    assert(!fb_sim_run(&s,2) && s.progress>0 && s.acts[AW_AUTOREST_RECOVERED]==1 && s.ar_end==AW_AUTOREST_END_HEALED);
    /* ... or dbg autorest turned off: nothing asked of the walk */
    fb_sim_start(&s,60,50,AW_REST_HEALED_WAIT_ONLY);assert(fb_sim_run(&s,10) && s.progress==0);
    s.walk_on=1;s.autorest_on=0;assert(!fb_sim_run(&s,2) && s.progress>0);
    /* 2: an enemy near who does not fight (the window refuses while it is near): held while autorest waits, its 300 s;
     * then given up with him hurt: the walk stops there, before its own 360 s, never a step on */
    fb_sim_start(&s,60,50,AW_REST_HEALED_STARTED);s.near_until=1e9;
    assert(!fb_sim_run(&s,AW_AUTOREST_WAIT-5) && s.hold==AW_IX_FB_REST && s.progress==0);
    assert(fb_sim_run(&s,20) && s.why==AW_IX_FB_WHY_BLOCKED && s.progress==0 && s.acts[AW_AUTOREST_GIVE_UP]==1);
    assert(s.now<AW_IX_REST_WAIT && s.health==60);
    /* ... the enemy gone after 100 s: asked again, the rest's hours (8 at 5 an hour), healed: released, walks on */
    fb_sim_start(&s,60,50,AW_REST_HEALED_STARTED);s.near_until=100;
    assert(!fb_sim_run(&s,99) && s.hold==AW_IX_FB_REST && s.progress==0);
    assert(!fb_sim_run(&s,10) && s.health==100 && s.acts[AW_AUTOREST_HEALED]==1 && s.releases==1 && s.progress>0);
    /* 3: a modified Endurance of 0: its one hour restores no health: no progress, never healed, the walk stops */
    fb_sim_start(&s,60,0,AW_REST_HEALED_STARTED);
    assert(fb_sim_run(&s,20) && s.why==AW_IX_FB_WHY_BLOCKED && s.progress==0 && s.health==60);
    assert(s.acts[AW_AUTOREST_HEALED]==0 && s.acts[AW_AUTOREST_NO_PROGRESS]==1 && s.ar_tries==1);
    /* 4: the rest never ends in time (its hours held past AW_IX_REST_WAIT): him hurt, the walk stops EXPIRED */
    fb_sim_start(&s,60,50,AW_REST_HEALED_STARTED);s.rest_frames=(int)((AW_IX_REST_WAIT+100)/FB_DT);
    assert(!fb_sim_run(&s,AW_IX_REST_WAIT-1) && s.progress==0);
    assert(fb_sim_run(&s,5) && s.why==AW_IX_FB_WHY_EXPIRED && s.progress==0);
    /* 5: a full rest with a level-up: its box held for, the new maximum read after it, rested again, healed, walks */
    fb_sim_start(&s,60,50,AW_REST_HEALED_STARTED);s.level_up=10;
    before=0;assert(!fb_sim_run(&s,20) && s.health==110 && s.health_max==110 && s.ar_tries==2);
    assert(s.acts[AW_AUTOREST_AGAIN]==1 && s.acts[AW_AUTOREST_HEALED]==1 && s.releases==1 && s.progress>before);
    /* 6: a rest that heals at once: released after it, as in round 1 */
    fb_sim_start(&s,60,50,AW_REST_HEALED_STARTED);
    assert(!fb_sim_run(&s,10) && s.releases==1 && s.progress>0 && s.health==100);
    printf("aga_goto_test: the walk attacked: held for dbg autorest's recovery; refused (only Wait), given up (enemies "
           "near), no progress (Endurance 0) or expired: stopped, never a step on hurt; healed or turned off: walks\n");
}

/* PLAYTHROUGH-HEALTH-CHECK-REST-77 round 3 (the review of 3a3bbe3544, aw_interact.h "ROUND 3"). (2) A RECOVERY A WALK
 * GAVE UP ON STAYS GIVEN UP across a walk started again at once with the same request: up to 3a3bbe3544 a walk stopped
 * EXPIRED held anew for a fresh AW_IX_REST_WAIT, and one stopped HURT walked on hurt (HEALED, hurt, no hold: WALK).
 * (3) A FIGHTER THE WALK CANNOT KEEP ENDS THE WALK: nine persistent fighters it cannot reach, one at a time; up to
 * 3a3bbe3544 the ninth was left out of the kept list and fought again at once, again and again. And the one deliberate
 * exception to "never on hurt": a kept fighter still at him releases the walk hurt. */
static void fb_sim_restart(fb_sim_t *s){s->walk_on=1;s->hold=AW_IX_FB_OFF;s->owed=0;}   /* a walk of its own: fb.w zeroed */
#define KS_FIGHTERS 9
typedef struct {
    int hold,walk_on,why,starts,stops,releases,joined,old_way;long progress,hurt_steps;double now,fight_end;
    aw_ix_kept_t k;unsigned long over;
} ks_sim_t;
static unsigned long ks_ref(int i){return 9001ul+(unsigned long)i;}
static float ks_distance(int i){return 600.0f+40.0f*(float)i;}
/* the walk's frame with fighters at him (aw_interact.c fb_hold, fb_attacker, fb_fight, fb_fight_over, fb_keep), dbg
 * autorest on and him hurt (60 of 100): each fight back ends after 2 s with its foe alive (out of reach); OLD_WAY the
 * kept list as up to 3a3bbe3544 (one more left out, said nothing), for the contrast */
static void ks_frame(ks_sim_t *s){
    aw_ix_fb_view_t v;int act,why=0,i,best=-1;
    if(!s->walk_on)return;
    memset(&v,0,sizeof(v));
    v.hold=s->hold;v.walking=v.travels=1;v.injured=1;
    v.fight_running=s->hold==AW_IX_FB_FIGHT && s->now<s->fight_end;
    if(!(s->hold==AW_IX_FB_FIGHT && v.fight_running)){
        if(s->hold!=AW_IX_FB_FIGHT)
            for(i=0;i<s->joined;i++)   /* fb_attacker: the nearest one not kept */
                if(AW_InteractFightBackDue(1,1,1,1,ks_distance(i),0,0,AW_InteractFightKept(&s->k,ks_ref(i))) &&
                   (best<0 || ks_distance(i)<ks_distance(best)))best=i;
        v.attacker=best>=0;
        v.recovery=s->joined?AW_IX_RECOVERY_FIGHTING:AW_IX_RECOVERY_NONE;   /* fighters at him: a fight runs */
    }
    act=AW_InteractFightBackStep(&v,&why);
    if(act==AW_IX_FB_START_FIGHT){s->hold=AW_IX_FB_FIGHT;s->fight_end=s->now+2.0;s->starts++;return;}
    if(s->hold==AW_IX_FB_FIGHT && act!=AW_IX_FB_FIGHTING){   /* fb_fight_over: every one still at him kept */
        int full=0;
        for(i=0;i<s->joined;i++){
            if(AW_InteractFightKept(&s->k,ks_ref(i)))continue;
            if(s->old_way){if(s->k.n<AW_IX_FIGHT_KEPT)s->k.kept[s->k.n++]=ks_ref(i);continue;}
            if(!AW_InteractFightKeep(&s->k,ks_ref(i)) && !full){full=1;s->over=ks_ref(i);}
        }
        if(full){act=AW_IX_FB_STOP;why=AW_IX_FB_WHY_KEPT;}
    }
    if(act==AW_IX_FB_STOP){s->hold=AW_IX_FB_OFF;s->walk_on=0;s->stops++;s->why=why;return;}
    if(act==AW_IX_FB_RELEASE){s->hold=AW_IX_FB_OFF;s->releases++;return;}
    if(act==AW_IX_FB_WALK){s->progress++;s->hurt_steps+=v.injured;}
}
/* SECONDS of frames; fighter I joins at 5 I s (each after the fight back before it and some walking) */
static void ks_run(ks_sim_t *s,double seconds){
    double end=s->now+seconds;
    while(s->now<end-1e-9){
        while(s->joined<KS_FIGHTERS && s->now>=5.0*s->joined)s->joined++;
        ks_frame(s);s->now+=FB_DT;
    }
}
static void fightback_round3_checks(void){
    aw_ix_fb_view_t v;int why;fb_sim_t s;ks_sim_t ks;long before;int rests,i;
    /* THE RULE ALONE. Given up on by a walk, him hurt: no way sets out (STOP FAILED), never held for again; the use
     * where he stands goes on (no travel: the face at a bed, a shrine) */
    memset(&v,0,sizeof(v));v.walking=v.travels=1;v.recovery=AW_IX_RECOVERY_PENDING;v.injured=1;v.new_request=1;
    assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_START_REST);   /* not given up: held for, as before */
    v.failed=1;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_STOP && why==AW_IX_FB_WHY_FAILED);
    v.travels=0;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_WALK);   /* the face: no hold, no stop */
    v.walking=0;v.travels=1;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_STOP && why==AW_IX_FB_WHY_FAILED);
    v.recovery=AW_IX_RECOVERY_HEALED;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_STOP && why==AW_IX_FB_WHY_FAILED);
    v.failed=0;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_WALK);   /* HEALED, hurt, never given up: as before */
    v.recovery=AW_IX_RECOVERY_BLOCKED;v.failed=1;   /* blocked: its own words first */
    assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_STOP && why==AW_IX_FB_WHY_BLOCKED);
    v.travels=0;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_WALK);   /* blocked, the use where he stands: goes on */
    v.travels=1;v.injured=0;v.recovery=AW_IX_RECOVERY_HEALED;   /* healed: the given-up flag means nothing */
    assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_WALK);
    v.injured=1;v.dead=1;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_WALK);   /* off and dead: nothing (no hold) */
    /* the controller's side of it (aw_fight_rules.c AW_AutorestFailedKept): kept while hurt; let go when healed, at a
     * new fight, at his death; never set by a frame */
    assert(AW_AutorestFailedKept(1,AW_AUTOREST_NONE,1) && AW_AutorestFailedKept(1,AW_AUTOREST_ASK,1));
    assert(AW_AutorestFailedKept(1,AW_AUTOREST_GIVE_UP,1) && AW_AutorestFailedKept(1,AW_AUTOREST_AGAIN,1));
    assert(!AW_AutorestFailedKept(1,AW_AUTOREST_NONE,0) && !AW_AutorestFailedKept(1,AW_AUTOREST_HEALED,0));
    assert(!AW_AutorestFailedKept(1,AW_AUTOREST_FOUGHT,1) && !AW_AutorestFailedKept(1,AW_AUTOREST_DIED,1));
    assert(!AW_AutorestFailedKept(0,AW_AUTOREST_NONE,1));
    /* the kept list: AW_IX_FIGHT_KEPT references, then full; unnamed ones share one flag */
    {aw_ix_kept_t k;memset(&k,0,sizeof(k));
     for(i=0;i<AW_IX_FIGHT_KEPT;i++)assert(AW_InteractFightKeep(&k,ks_ref(i)) && k.n==i+1 && AW_InteractFightKept(&k,ks_ref(i)));
     assert(AW_InteractFightKeep(&k,ks_ref(0)) && k.n==AW_IX_FIGHT_KEPT);   /* kept already */
     assert(!AW_InteractFightKeep(&k,ks_ref(AW_IX_FIGHT_KEPT)) && k.n==AW_IX_FIGHT_KEPT);   /* the ninth: no room */
     assert(!AW_InteractFightKept(&k,ks_ref(AW_IX_FIGHT_KEPT)));
     assert(!AW_InteractFightKept(&k,0) && AW_InteractFightKeep(&k,0) && k.unnamed && AW_InteractFightKept(&k,0));
     assert(!AW_InteractFightKeep(NULL,1) && !AW_InteractFightKept(NULL,1));}

    /* (2) FRAMES, EXPIRED: the rest never ends in AW_IX_REST_WAIT, him 60 of 100: the walk stops EXPIRED and gives the
     * recovery up. Started again at once, the same request still under way and him still hurt: it stops at its first
     * frame (FAILED), no new hold and no new wait, as often as it is started */
    fb_sim_start(&s,60,50,AW_REST_HEALED_STARTED);s.rest_frames=(int)((AW_IX_REST_WAIT+1000)/FB_DT);
    assert(fb_sim_run(&s,AW_IX_REST_WAIT+5) && s.why==AW_IX_FB_WHY_EXPIRED && s.failed && s.rests_held==1);
    assert(AW_AutorestOutcome(1,s.ar_state,s.ar_fighting,s.ar_end)==AW_IX_RECOVERY_PENDING && s.owe==1);
    before=s.progress;rests=s.rests_held;
    for(i=0;i<2;i++){
        fb_sim_restart(&s);
        assert(fb_sim_run(&s,FB_DT) && s.why==AW_IX_FB_WHY_FAILED && s.rests_held==rests && s.progress==before);
        assert(s.owe==1 && s.health==60);   /* the same request, nothing changed */
    }
    /* ... healed by a potion (his health at its maximum; the rest window closed): let go, the walk goes on */
    s.health=100;s.resting_left=0;fb_sim_restart(&s);
    assert(!fb_sim_run(&s,2) && !s.failed && s.progress>before && s.rests_held==rests);
    /* ... or dbg autorest turned off: nothing asked of the walk */
    fb_sim_start(&s,60,50,AW_REST_HEALED_STARTED);s.rest_frames=(int)((AW_IX_REST_WAIT+1000)/FB_DT);
    assert(fb_sim_run(&s,AW_IX_REST_WAIT+5) && s.why==AW_IX_FB_WHY_EXPIRED && s.failed);
    fb_sim_restart(&s);assert(fb_sim_run(&s,FB_DT) && s.why==AW_IX_FB_WHY_FAILED);
    before=s.progress;s.autorest_on=0;fb_sim_restart(&s);assert(!fb_sim_run(&s,2) && s.progress>before && !s.failed);
    /* (2) FRAMES, HURT: the rest heals him (HEALED), he is hurt again (a fall, 90 of 100) before the walk's next frame:
     * the walk stops HURT and gives the recovery up. Started again at once, HEALED and hurt with no hold: it stops at
     * its first frame (up to 3a3bbe3544 it walked on hurt) */
    fb_sim_start(&s,60,50,AW_REST_HEALED_STARTED);
    while(!(s.hold==AW_IX_FB_REST && s.resting_left==1) && s.now<60){fb_sim_autorest(&s);fb_sim_walk(&s);s.now+=FB_DT;}
    assert(s.hold==AW_IX_FB_REST && s.resting_left==1);
    fb_sim_autorest(&s);assert(s.health==100 && s.ar_end==AW_AUTOREST_END_HEALED);
    s.health=90;fb_sim_walk(&s);s.now+=FB_DT;
    assert(!s.walk_on && s.why==AW_IX_FB_WHY_HURT && s.failed);
    before=s.progress;rests=s.rests_held;
    for(i=0;i<2;i++){
        fb_sim_restart(&s);
        assert(fb_sim_run(&s,FB_DT) && s.why==AW_IX_FB_WHY_FAILED && s.progress==before && s.rests_held==rests);
    }
    s.health=100;fb_sim_restart(&s);assert(!fb_sim_run(&s,2) && !s.failed && s.progress>before);   /* a potion */
    s.health=90;fb_sim_restart(&s);assert(!fb_sim_run(&s,2));   /* hurt again after it: no recovery given up, as before */
    fb_sim_start(&s,60,50,AW_REST_HEALED_STARTED);   /* ... and dbg autorest off after the HURT stop */
    while(!(s.hold==AW_IX_FB_REST && s.resting_left==1) && s.now<60){fb_sim_autorest(&s);fb_sim_walk(&s);s.now+=FB_DT;}
    fb_sim_autorest(&s);s.health=90;fb_sim_walk(&s);s.now+=FB_DT;assert(s.why==AW_IX_FB_WHY_HURT && s.failed);
    before=s.progress;s.autorest_on=0;fb_sim_restart(&s);assert(!fb_sim_run(&s,2) && s.progress>before && !s.failed);

    /* (3) FRAMES: nine fighters he cannot reach, one at a time, each alive after its fight back; dbg autorest on, him
     * hurt. Eight are kept (not fought again); the ninth finds the list full: the walk ends KEPT, naming it. Advanced
     * past it twice over (two more fight backs' time and the walking between): no fight back again, no step */
    memset(&ks,0,sizeof(ks));ks.walk_on=1;
    ks_run(&ks,5.0*(KS_FIGHTERS-1)+3.0);
    assert(!ks.walk_on && ks.stops==1 && ks.why==AW_IX_FB_WHY_KEPT && ks.over==ks_ref(KS_FIGHTERS-1));
    assert(ks.starts==KS_FIGHTERS && ks.k.n==AW_IX_FIGHT_KEPT && ks.releases==KS_FIGHTERS-1);
    /* THE ONE DELIBERATE EXCEPTION (aw_interact.h round 3): between the fights, the kept ones still at him (the recovery
     * FIGHTING: no rest with an enemy near), the walk went on hurt, away from what it cannot reach */
    assert(ks.progress>0 && ks.hurt_steps==ks.progress);
    before=ks.progress;
    ks_run(&ks,2*5.0);
    assert(ks.starts==KS_FIGHTERS && ks.stops==1 && ks.progress==before && !ks.walk_on);   /* bounded: nothing after it */
    /* ... the same nine the old way (one more left out unsaid, as up to 3a3bbe3544): the ninth fought again and again */
    memset(&ks,0,sizeof(ks));ks.walk_on=1;ks.old_way=1;
    ks_run(&ks,5.0*(KS_FIGHTERS-1)+3.0+2*5.0);
    assert(ks.walk_on && ks.stops==0 && ks.starts>=KS_FIGHTERS+4);
    /* the exception, the rule alone: over, a kept one still at him, hurt: released; walking on with it: WALK */
    memset(&v,0,sizeof(v));v.hold=AW_IX_FB_FIGHT;v.walking=v.travels=1;v.recovery=AW_IX_RECOVERY_FIGHTING;v.injured=1;
    assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_RELEASE && why==AW_IX_FB_WHY_NONE);
    v.hold=AW_IX_FB_OFF;assert(AW_InteractFightBackStep(&v,&why)==AW_IX_FB_WALK);
    printf("aga_goto_test: round 3: a recovery a walk gave up on (expired, hurt) stops every walk started again at once "
           "until healed or off; the ninth fighter it cannot keep ends the walk, never fought again; the kept-fighter "
           "release hurt is the one deliberate exception\n");
}

int main(void){
    fightback_round3_checks();
    fightback_recovery_checks();
    proof_checks();
    held_checks();
    words_checks();
    route_checks();
    waypoint_checks();
    lane_checks();
    ladder_checks();
    point_checks();
    reference_checks();
    moved_checks();
    facing_checks();
    walk_checks();
    in_play_checks();
    far_checks();
    fly_checks();
    stand_checks();
    aim_try_checks();
    box_aim_checks();
    orbit_rules_checks();
    orbit_world_checks();
    orbit_case_checks();
    high_target_checks();
    hatch_floor_checks();
    waistworks_door_checks();arkngthand_door_checks();
    drop_checks();
    door_reach_checks();
    stall_use_checks();
    door_front_checks();
    front_reached_checks();
    line_blocks_checks();
    plan_goal_checks();
    hinged_aim_checks();
    way_door_checks();
    change_checks();
    range_checks();
    puts("aga_goto_test: ok");
    return 0;
}
