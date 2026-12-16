/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_intervention_rules.c alone (DIVINE-ALMSIVI-INTERVENTION-74): what Divine and Almsivi Intervention do as they land
 * (OpenMW 0.53 spelleffects.cpp 476-502), the square ring search of worldimp.cpp 3232-3300 and the reading of the
 * image's table (tools/intervention_markers.py writes it). The markers here are the masters' own: their references,
 * cells and original x y, as tools/intervention_markers.py show prints them. From several exterior places (Seyda Neen,
 * Gnaar Mok and Telasero, the two places the original's square measure sends elsewhere than a straight line would,
 * Solstheim's Raven Rock, Fort Frostmoth's own cell), from interior cells by their numbers, from a presented district's
 * block, and with no marker of a kind.
 * With arguments TABLE KIND OUTDOORS GX GY ROOM EXPECTED: one lookup in a table file tools/intervention_markers.py
 * wrote (tests/test_intervention.py), exit 0 when it gives EXPECTED (the index, or -1 none). */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_intervention.h"

/* the masters' fourteen markers in the build's order: the exterior ones by their cell, then the interior ones */
static const char *const markers[]={
    "D 8422231 1 -174583.7 143874.7|global|-174583.7 143874.7 1205.8|90|Fort Frostmoth",              /* 0 (-22,17) */
    "T 270737 1 -86657.1 93694.3|global|-86657.1 93694.3 1161.6|0|Gnisis",                           /* 1 (-11,11) */
    "D 270736 1 -80346.6 90558|global|-80346.6 90558 1191.4|180|Gnisis",                            /* 2 (-10,11) */
    "T 270735 1 -22130.6 -8582.8|global|-22130.6 -8582.8 921.6|270|Balmora",                         /* 3 (-3,-2) */
    "D 270734 1 -13359.7 43071.2|global|-13359.7 43071.2 2647|90|Buckmoth Legion Fort",               /* 4 (-2,5) */
    "T 270732 1 -8583.3 55240.6|global|-8583.3 55240.6 2913.6|90|Ald-ruhn",                           /* 5 (-2,6) */
    "D 270730 1 -5074.9 -18578.3|global|-5074.9 -18578.3 1104.6|90|Moonmoth Legion Fort",             /* 6 (-1,-3) */
    "D 270728 1 5738.1 -56058.8|global|5738.1 -56058.8 1826.7|90|Pelagiad",                           /* 7 (0,-7) */
    "D 270726 1 8703.1 -100602|global|8703.1 -100602 1415.6|90|Ebonheart",                            /* 8 (1,-13) */
    "T 270725 1 32878.6 -99093|global|32878.6 -99093 1199.6|90|Vivec, Temple",                        /* 9 (4,-13) */
    "T 481623 1 110666 -61664.9|global|110666 -61664.9 2209.8|90|Molag Mar",                          /* A (13,-8) */
    "D 270723 1 148881.7 28453.8|global|148881.7 28453.8 1527.2|90|Wolverine Hall",                   /* B (18,3) */
    "D 4216534 0 -879.8 -8.5|rid0a1b2c3d4e5f|-219.9 -2.1 971.7|90|Mournhold, Royal Palace: Courtyard", /* C */
    "T 4216535 0 -28.5 -1880.5|-|0 0 0|90|Mournhold, Temple Courtyard",                               /* D */
};
#define MARKERS ((int)(sizeof(markers)/sizeof(markers[0])))

/* a table as the build writes it, at BASE bytes into the file (a pack holds it among others), with bytes after it:
 * HEAD extra lines before the markers (districts), ROOMS the room lines */
static FILE *table(long *base,const char *head,const char *const rows[],int nrows,const char *const *list,int n) {
    FILE *f=tmpfile();int i;
    assert(f);
    fputs("PACKHEADER-",f);*base=ftell(f);
    fputs(AW_INTERVENTION_MAGIC "\n",f);
    if(head)fputs(head,f);
    for(i=0;i<n;i++)fprintf(f,"%s\n",list[i]);
    fprintf(f,"ROOMS %d\n",nrows);
    for(i=0;i<nrows;i++){assert(strlen(rows[i])==2);fprintf(f,"%s\n",rows[i]);}
    fputs("D 1 1 0 0|global|0 0 0|0|the next file of the pack\n",f);
    fflush(f);
    return f;
}
static int find(FILE *f,long base,int kind,int outdoors,long gx,long gy,long room,int *how,char *cell) {
    aw_intervention_marker_t m;long used;int i=AW_InterventionFind(f,base,kind,outdoors,gx,gy,room,&m,how,&used);
    if(cell)strcpy(cell,i>=0?m.cell:"");
    if(i>=0)assert(m.kind==kind);
    return i;
}
#define GRID(v) AW_InterventionGrid((float)(v))

static void choice(void) {
    assert(AW_InterventionKind(62)=='D' && AW_InterventionKind(63)=='T' && !AW_InterventionKind(61) &&
           !AW_InterventionKind(64));
    /* another effect: nothing here; on anyone but the player: invalid; teleporting disabled: refused */
    assert(AW_InterventionAction(61,1,1)==AW_INTERVENTION_NOTHING);
    assert(AW_InterventionAction(62,0,1)==AW_INTERVENTION_INVALID && AW_InterventionAction(63,0,0)==AW_INTERVENTION_INVALID);
    assert(AW_InterventionAction(62,1,0)==AW_INTERVENTION_REFUSED && AW_InterventionAction(63,1,0)==AW_INTERVENTION_REFUSED);
    assert(AW_InterventionAction(62,1,1)==AW_INTERVENTION_GO && AW_InterventionAction(63,1,1)==AW_INTERVENTION_GO);
}
static void ring(void) {
    long size;
    /* the grid cell: floor of 8192 units */
    assert(GRID(0)==0 && GRID(8191.9)==0 && GRID(8192)==1 && GRID(-0.5)==-1 && GRID(-8192)==-1 && GRID(-8192.5)==-2);
    assert(GRID(-11200)==-2 && GRID(-71504)==-9);                                  /* Seyda Neen's dock */
    /* the place's own cell: ring 0 */
    assert(AW_InterventionRing(0,0,&size)==0 && size==0);
    /* ring 2 (one cell away), counted from the south-west corner: east along the south edge, north, west, south */
    assert(AW_InterventionRing(-1,-1,&size)==0 && size==2);
    assert(AW_InterventionRing(0,-1,NULL)==1 && AW_InterventionRing(1,-1,NULL)==2);
    assert(AW_InterventionRing(1,0,NULL)==3 && AW_InterventionRing(1,1,NULL)==4);
    assert(AW_InterventionRing(0,1,NULL)==5 && AW_InterventionRing(-1,1,NULL)==6 && AW_InterventionRing(-1,0,NULL)==7);
    /* the square measure: a cell one further on the diagonal is on the same ring as one straight ahead */
    AW_InterventionRing(5,5,&size);assert(size==10);
    AW_InterventionRing(5,0,&size);assert(size==10);
    AW_InterventionRing(-3,7,&size);assert(size==14);
    assert(AW_InterventionRing(-2,-2,NULL)==0 && AW_InterventionRing(2,2,NULL)==8 && AW_InterventionRing(-2,0,NULL)==14);
}
static void best(void) {
    aw_intervention_best_t b;
    /* the smaller ring wins; on one ring the earlier place; a tie keeps the first met; the own cell is never beaten */
    AW_InterventionBestStart(&b);assert(b.index==-1);
    assert(AW_InterventionBestOffer(&b,0,0,0,3*8192.0f,100) && b.size==6);
    assert(AW_InterventionBestOffer(&b,1,0,0,-1*8192.0f+5,8192.0f+5) && b.size==2 && b.place==6);   /* north-west */
    assert(AW_InterventionBestOffer(&b,2,0,0,8192.0f+5,-8192.0f+5) && b.index==2 && b.place==2);   /* south-east */
    assert(!AW_InterventionBestOffer(&b,3,0,0,8192.0f+9,-8192.0f+9) && b.index==2);               /* the same: first kept */
    assert(!AW_InterventionBestOffer(&b,4,0,0,8192.0f*5,0) && b.index==2);
    assert(AW_InterventionBestOffer(&b,5,0,0,100,100) && b.size==0 && b.index==5);
    assert(!AW_InterventionBestOffer(&b,6,0,0,200,200) && b.index==5);
    assert(!AW_InterventionBestOffer(&b,7,0,0,1e9f,0) && b.index==5);                              /* off the world */
}
static void lines(void) {
    aw_intervention_marker_t m;long box[4],n;int i;
    for(i=0;i<MARKERS;i++)assert(AW_InterventionParseMarker(markers[i],&m)==1 && strlen(markers[i])<AW_INTERVENTION_LINE);
    assert(AW_InterventionParseMarker(markers[3],&m)==1);
    assert(m.kind=='T' && m.reference==270735 && m.outdoors==1 && fabsf(m.at[0]+22130.6f)<.01f && !strcmp(m.map,"global"));
    assert(fabsf(m.point[2]-921.6f)<.01f && fabsf(m.yaw-270)<.01f && !strcmp(m.cell,"Balmora"));
    assert(AW_InterventionParseMarker(markers[12],&m)==1 && !m.outdoors && !strcmp(m.map,"rid0a1b2c3d4e5f"));
    assert(!strcmp(m.cell,"Mournhold, Royal Palace: Courtyard"));
    assert(AW_InterventionParseMarker(markers[13],&m)==1 && !strcmp(m.map,"-"));
    /* bad: another kind, no reference, a third value of the outdoors flag, a map of capitals, a room point far out,
     * a facing past a turn, no cell, a field missing, a map name too long */
    assert(AW_InterventionParseMarker("X 1 1 0 0|global|0 0 0|0|a",&m)==-1 && !m.kind);
    assert(AW_InterventionParseMarker("D 0 1 0 0|global|0 0 0|0|a",&m)==-1);
    assert(AW_InterventionParseMarker("D 1 2 0 0|global|0 0 0|0|a",&m)==-1);
    assert(AW_InterventionParseMarker("D 1 1 0 0|Global|0 0 0|0|a",&m)==-1);
    assert(AW_InterventionParseMarker("D 1 0 0 0|rid1|40000 0 0|0|a",&m)==-1);
    assert(AW_InterventionParseMarker("D 1 1 0 0|global|0 0 0|361|a",&m)==-1);
    assert(AW_InterventionParseMarker("D 1 1 0 0|global|0 0 0|0|",&m)==-1);
    assert(AW_InterventionParseMarker("D 1 1 0 0|global|0 0|0|a",&m)==-1);
    assert(AW_InterventionParseMarker("D 1 1 0 0|abcdefghijklmnopq|0 0 0|0|a",&m)==-1);
    assert(AW_InterventionParseMarker("D 1 1 0 0|global|0 0 0|0|a|b",&m)==-1);
    assert(AW_InterventionParseDistrict("P -12 -30 2 2 4161",box,&n)==1 && box[0]==-12 && box[1]==-30 && box[2]==2 &&
           box[3]==2 && n==4161);
    assert(AW_InterventionParseDistrict(markers[0],box,&n)==0);
    assert(AW_InterventionParseDistrict("P -12 -30 0 2 4161",box,&n)==-1);
    assert(AW_InterventionParseDistrict("P -12 -30 2 2 0",box,&n)==-1);
    assert(AW_InterventionParseDistrict("P -12 -30 2 2 5 6",box,&n)==-1);
    assert(AW_InterventionLetterIndex('0')==0 && AW_InterventionLetterIndex('9')==9 && AW_InterventionLetterIndex('A')==10);
    assert(AW_InterventionLetterIndex('z')==61 && AW_InterventionLetterIndex('-')==-1 && AW_InterventionLetterIndex(':')==-1);
    for(i=0;i<AW_INTERVENTION_MARKERS;i++)assert(AW_InterventionLetterIndex(AW_InterventionIndexLetter(i))==i);
    assert(AW_InterventionIndexLetter(62)=='-' && AW_InterventionIndexLetter(-1)=='-');
}
static void outdoors(void) {
    static const char *const rooms[]={"79","CD","--","8-"};
    long base;int how;char cell[AW_INTERVENTION_CELLNAME];
    FILE *f=table(&base,"P -12 -30 2 2 2\n",rooms,4,markers,MARKERS);
    /* Seyda Neen (-2,-9): the Imperial shrine of Pelagiad, the Temple of Vivec */
    assert(find(f,base,'D',1,GRID(-11200),GRID(-71504),0,&how,cell)==7 && !strcmp(cell,"Pelagiad"));
    assert(how==AW_INTERVENTION_BY_RING);
    assert(find(f,base,'T',1,-2,-9,0,&how,cell)==9 && !strcmp(cell,"Vivec, Temple"));
    /* Gnaar Mok (-8,3): Balmora's temple (ring 10), though Ald'ruhn's cell (ring 12) is nearer by a straight line
     * between the cells (6 and 3 cells away against 5 and 5) */
    assert(find(f,base,'T',1,-8,3,0,&how,cell)==3 && !strcmp(cell,"Balmora"));
    assert(find(f,base,'D',1,-8,3,0,&how,cell)==4);
    /* Telasero (9,-7): Ebonheart's shrine (ring 16), though Pelagiad's (ring 18) is nearer by a straight line */
    assert(find(f,base,'D',1,9,-7,0,&how,cell)==8 && !strcmp(cell,"Ebonheart"));
    assert(find(f,base,'T',1,9,-7,0,&how,cell)==10 && !strcmp(cell,"Molag Mar"));
    /* Solstheim, Raven Rock (-24,19): Fort Frostmoth's shrine; the Temple: Gnisis */
    assert(find(f,base,'D',1,-24,19,0,&how,cell)==0 && !strcmp(cell,"Fort Frostmoth"));
    assert(find(f,base,'T',1,-24,19,0,&how,cell)==1 && !strcmp(cell,"Gnisis"));
    /* Fort Frostmoth's own cell: its shrine at once */
    assert(find(f,base,'D',1,-22,17,0,&how,NULL)==0);
    /* Tel Aruhn (15,5): Wolverine Hall and Molag Mar */
    assert(find(f,base,'D',1,15,5,0,&how,NULL)==11 && find(f,base,'T',1,15,5,0,&how,NULL)==10);
    /* the interior markers are never the ring's: from the far south of the world, Ebonheart and Vivec */
    assert(find(f,base,'D',1,0,-40,0,&how,NULL)==8 && find(f,base,'T',1,0,-40,0,&how,NULL)==9);
    /* a presented district's block (-12..-11, -30..-29): its own interior cell's search (room 2: Mournhold's) */
    assert(find(f,base,'D',1,-11,-29,0,&how,cell)==12 && how==AW_INTERVENTION_BY_DISTRICT);
    assert(!strcmp(cell,"Mournhold, Royal Palace: Courtyard"));
    assert(find(f,base,'T',1,-12,-30,0,&how,NULL)==13 && how==AW_INTERVENTION_BY_DISTRICT);
    assert(find(f,base,'D',1,-10,-30,0,&how,NULL)==8 && how==AW_INTERVENTION_BY_RING);       /* just outside */
    /* off the world: none */
    assert(find(f,base,'D',1,100000,0,0,&how,NULL)==-1);
    fclose(f);
}
static void rooms_(void) {
    static const char *const rooms[]={"79","CD","--","8-"};
    long base;int how;char cell[AW_INTERVENTION_CELLNAME];
    FILE *f=table(&base,NULL,rooms,4,markers,MARKERS);
    /* room 1 (the Census and Excise Office: its door leads out to Seyda Neen): Pelagiad and Vivec */
    assert(find(f,base,'D',0,0,0,1,&how,cell)==7 && how==AW_INTERVENTION_BY_ROOM && !strcmp(cell,"Pelagiad"));
    assert(find(f,base,'T',0,0,0,1,&how,cell)==9);
    /* room 2 (a Mournhold cell): the two markers inside Mournhold */
    assert(find(f,base,'D',0,0,0,2,&how,cell)==12 && find(f,base,'T',0,0,0,2,&how,cell)==13);
    assert(!strcmp(cell,"Mournhold, Temple Courtyard"));
    /* room 3 (no door out, no marker on the way: the Clockwork City's halls): none; room 4: a Divine one only */
    assert(find(f,base,'D',0,0,0,3,&how,NULL)==-1 && find(f,base,'T',0,0,0,3,&how,NULL)==-1);
    assert(find(f,base,'D',0,0,0,4,&how,NULL)==8 && find(f,base,'T',0,0,0,4,&how,NULL)==-1);
    /* a number the table does not hold, or none */
    assert(find(f,base,'D',0,0,0,5,&how,NULL)==-1 && find(f,base,'D',0,0,0,0,&how,NULL)==-1);
    assert(find(f,base,'X',0,0,0,1,&how,NULL)==-1);
    fclose(f);
}
static void no_marker(void) {
    static const char *const rooms[]={"7-"};
    static const char *const divine_only[]={
        "D 270728 1 5738.1 -56058.8|global|5738.1 -56058.8 1826.7|90|Pelagiad",
    };
    long base;int how;
    FILE *f=table(&base,NULL,rooms,1,divine_only,1);
    /* no Temple marker in the masters (a base game without one): the Almsivi Intervention finds none */
    assert(find(f,base,'T',1,-2,-9,0,&how,NULL)==-1 && find(f,base,'D',1,-2,-9,0,&how,NULL)==0);
    assert(find(f,base,'D',0,0,0,1,&how,NULL)==-2);   /* room 1's "7": a marker line this table does not have */
    fclose(f);
    f=table(&base,NULL,NULL,0,NULL,0);
    assert(find(f,base,'D',1,-2,-9,0,&how,NULL)==-1 && find(f,base,'T',0,0,0,1,&how,NULL)==-1);
    fclose(f);
}
static void damaged(void) {
    static const char *const rooms[]={"79"};
    static const char *const bad_rooms[]={"7:"};
    static const char *const bad_marker[]={"D 270728 1 5738.1|global|0 0 0|90|Pelagiad"};
    long base;int how;FILE *f;
    /* not this table */
    f=tmpfile();fputs("AWIM2\nROOMS 0\n",f);fflush(f);
    assert(find(f,0,'D',1,0,0,0,&how,NULL)==-2);fclose(f);
    /* no ROOMS line before the end */
    f=tmpfile();fprintf(f,"%s\n%s\n",AW_INTERVENTION_MAGIC,markers[0]);fflush(f);
    assert(find(f,0,'D',1,0,0,0,&how,NULL)==-2);fclose(f);
    /* a room letter that names no marker, a damaged marker line */
    f=table(&base,NULL,bad_rooms,1,markers,MARKERS);
    assert(find(f,base,'D',0,0,0,1,&how,NULL)==-2);fclose(f);
    f=table(&base,NULL,rooms,1,bad_marker,1);
    assert(find(f,base,'D',1,0,0,0,&how,NULL)==-2);fclose(f);
    /* a bad district line */
    f=table(&base,"P 1 2 3\n",rooms,1,markers,MARKERS);
    assert(find(f,base,'D',1,0,0,0,&how,NULL)==-2);fclose(f);
    /* no file */
    assert(AW_InterventionFind(NULL,0,'D',1,0,0,0,NULL,&how,NULL)==-2);
}
/* one lookup in a table the build tool wrote (tests/test_intervention.py) */
static int one(char **argv) {
    FILE *f=fopen(argv[1],"rb");int how,got,want=atoi(argv[7]);
    aw_intervention_marker_t m;
    if(!f){printf("no table %s\n",argv[1]);return 2;}
    got=AW_InterventionFind(f,0,argv[2][0],atoi(argv[3]),atol(argv[4]),atol(argv[5]),atol(argv[6]),&m,&how,NULL);
    fclose(f);
    if(got!=want){printf("kind %s outdoors %s at %s,%s room %s: %d, expected %d\n",argv[2],argv[3],argv[4],argv[5],
                         argv[6],got,want);return 1;}
    return 0;
}
int main(int argc,char **argv) {
    if(argc==8)return one(argv);
    choice();ring();best();lines();outdoors();rooms_();no_marker();damaged();
    puts("intervention rules: ok");
    return 0;
}
