/* The validated stretches table's reader (engine/aga/src/aw_routenet_rules.c, GOTO-VALIDATED-ROUTE-RECOVERY-77) on the
 * tables tests/route_stretches_fixture.py writes into the folder given (tests/test_route_recovery.py): the good table
 * read back cell by cell with its pieces and samples, and every damaged, older, newer, short and missing one refused,
 * the whole table or one cell, as the header says. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_routenet.h"
#include "aw_route_rules.h"

static char dir[512];
static int failures,checks;

static FILE *open_path(const char *path,long *size){
    FILE *f;
    if(!(f=fopen(path,"rb"))){*size=0;return NULL;}
    fseek(f,0,SEEK_END);*size=ftell(f);fseek(f,0,SEEK_SET);
    return f;
}
static FILE *open_named(const char *name,long *size){
    char path[640];
    snprintf(path,sizeof(path),"%s/%s.lut",dir,name);
    return open_path(path,size);
}
static void expect(int ok,const char *name,const char *what){
    checks++;
    if(!ok){printf("FAIL %s: %s\n",name,what);failures++;}
}
static int near(float a,float b){return fabs(a-b)<0.01;}

/* tests/route_stretches_fixture.py ROUTE_POINTS: the routes' points, which their rows' hashes count */
static const long seyda[5][3]={{-11264,-70950,340},{-2210,-64410,512},{-100,-57400,974},{-10,-57200,1004},{3071,0,-7}};
static const long caldera[3][3]={{-10050,17330,2130},{300,-57000,-96},{100,-57000,-76}};
static unsigned long points_hash(const long (*p)[3],int n,long *bytes){
    unsigned long h=AW_VS_HASH0;int k;
    *bytes=0;
    for(k=0;k<n;k++)h=AW_VSPointLine(h,p[k],bytes);
    return h;
}
/* a waypoint file read as dbg goto waypoint reads it (aw_route_rules.c AW_WaypointReadLine, a line at a time as fgets
 * gives it), its points folded into the points hash as the walk folds them: 1 when it reads, its hash, bytes, points */
static int awpoint_hash(const char *path,unsigned long *h,long *bytes,int *points){
    char line[AW_WAYPOINT_LINE+4],why[160];long at[3];FILE *f=fopen(path,"rb");aw_waypoint_read_t w;int said=0;
    if(!f)return 0;
    AW_WaypointReadBegin(&w);*h=AW_VS_HASH0;*bytes=0;*points=0;
    while(fgets(line,sizeof(line),f)){
        if((said=AW_WaypointReadLine(&w,line,at,NULL,why,sizeof(why)))<0)break;
        if(said==1){*h=AW_VSPointLine(*h,at,bytes);(*points)++;}
    }
    fclose(f);
    return said>=0 && AW_WaypointReadEnd(&w,why,sizeof(why));
}
/* every route row of the table at T against its waypoint file FOLDER/NAME.awpoint: matched (hash, bytes and points),
 * differing, or no file (or one that does not read); the counts into the three */
static void rows_against_files(FILE *f,const aw_vs_file_t *t,const char *folder,const char *what,long *same,
                               long *differ,long *nofile){
    char path[640];long k,bytes;aw_vs_route_t r;unsigned long h;int points;
    *same=*differ=*nofile=0;
    for(k=0;k<t->routes;k++){
        if(!AW_VSRouteRow(f,0,t,k,&r)){(*nofile)++;continue;}
        snprintf(path,sizeof(path),"%s/%s.awpoint",folder,r.name);
        if(!awpoint_hash(path,&h,&bytes,&points)){
            if(*nofile<5)printf("%s: route %s: no waypoint file that reads\n",what,r.name);
            (*nofile)++;continue;
        }
        if(h==r.hash && bytes==r.bytes && points==r.points)(*same)++;
        else{
            if(*differ<5)printf("DIFFER %s: route %s: the row %08lx %ld bytes %d points, its file %08lx %ld bytes %d "
                                "points\n",what,r.name,r.hash,r.bytes,r.points,h,bytes,points);
            (*differ)++;
        }
    }
}
/* the points hash against the text it counts, written out here: the canonical lines and nothing else */
static void points_hash_checks(void){
    static const char text[]="-3000 -500 0\n-3000 -1500 0\n-3000 -2500 0\n";
    static const long pts[3][3]={{-3000,-500,0},{-3000,-1500,0},{-3000,-2500,0}};
    static const long odd[2][3]={{0,-1,1234567},{-1234567,7,0}};
    static const char odd_text[]="0 -1 1234567\n-1234567 7 0\n";
    long bytes;unsigned long h=points_hash(pts,3,&bytes);
    expect(bytes==41 && h==AW_VSHash(AW_VS_HASH0,(const unsigned char *)text,41),"points","three points' lines");
    h=points_hash(odd,2,&bytes);
    expect(bytes==(long)strlen(odd_text) && h==AW_VSHash(AW_VS_HASH0,(const unsigned char *)odd_text,bytes),
           "points","zero, minus one and seven digits");
    expect(points_hash(pts,2,&bytes)!=points_hash(pts,3,&bytes),"points","a point dropped changes it");
    {
        long moved[3][3];
        memcpy(moved,pts,sizeof(moved));moved[1][2]=1;
        expect(points_hash((const long (*)[3])moved,3,&bytes)!=h && points_hash((const long (*)[3])moved,3,&bytes)!=
               points_hash(pts,3,&bytes),"points","a point moved changes it");
    }
}

/* the good table: the numbers of tests/route_stretches_fixture.py ROUTES and STRETCHES */
static void good_checks(void){
    long size,at;FILE *f=open_named("good",&size);aw_vs_file_t t;aw_vs_cell_t c;aw_vs_route_t r;aw_vs_piece_t p;
    unsigned char block[512];float s[3];int k,n;
    assert(f);
    expect(AW_VSOpen(f,0,size,&t)==AW_VS_OK,"good","opens");
    expect(t.cells==3 && t.routes==2 && t.stretches==2 && t.pieces==3 && t.samples==7 && t.spacing==64,"good",
           "its counts");
    expect(AW_VSRouteRow(f,0,&t,0,&r) && !strcmp(r.name,"seyda_neen_to_pelagi_2") && r.hash==points_hash(seyda,5,&at)
           && r.bytes==at && r.points==5,"good","route row 0: its points hash");
    expect(AW_VSRouteRow(f,0,&t,1,&r) && !strcmp(r.name,"caldera_to_gnaar_mok") && r.hash==points_hash(caldera,3,&at)
           && r.bytes==at && r.points==3,"good","route row 1: its points hash");
    expect(!AW_VSRouteRow(f,0,&t,2,&r),"good","no route row 2");
    /* the cells by search: -1,-8 and -1,-7 hold stretch 0's two pieces, 0,-7 the reversed swum one */
    expect(AW_VSFindCell(f,0,&t,-1,-8,&c)==0 && c.cx==-1 && c.cy==-8,"good","cell -1,-8 found");
    expect(c.bytes<=(long)sizeof(block) && AW_VSCellRead(f,0,&t,&c,block)==AW_VS_OK,"good","cell -1,-8 read");
    at=0;n=0;
    while(AW_VSPieceNext(block,c.bytes,&at,&t,c.cx,c.cy,&p)){
        n++;
        expect(p.route==0 && p.from==2 && p.to==3 && p.stretch==0 && p.first==0 && p.count==2 && p.total==4 &&
               p.flags==0,"good","the first piece's head");
        AW_VSSample(&p,0,s);expect(near(s[0],-100) && near(s[1],-57400) && near(s[2],1050),"good","sample 0");
        AW_VSSample(&p,1,s);expect(near(s[0],-36) && near(s[1],-57390) && near(s[2],1060),"good","sample 1");
    }
    expect(n==1 && at==c.bytes,"good","one piece in cell -1,-8");
    expect(AW_VSFindCell(f,0,&t,-1,-7,&c)==1 && AW_VSCellRead(f,0,&t,&c,block)==AW_VS_OK,"good","cell -1,-7");
    at=0;
    expect(AW_VSPieceNext(block,c.bytes,&at,&t,c.cx,c.cy,&p) && p.stretch==0 && p.first==2 && p.count==2,"good",
           "the stretch goes on in the next cell");
    AW_VSSample(&p,1,s);expect(near(s[0],-10) && near(s[1],-57200) && near(s[2],1080),"good","its last sample");
    expect(AW_VSFindCell(f,0,&t,0,-7,&c)==2 && AW_VSCellRead(f,0,&t,&c,block)==AW_VS_OK,"good","cell 0,-7");
    at=0;
    expect(AW_VSPieceNext(block,c.bytes,&at,&t,c.cx,c.cy,&p) && p.route==1 && p.from==3 && p.to==2 &&
           p.flags==(AW_VS_REVERSE|AW_VS_SWIM) && p.count==3 && p.total==3,"good","the reversed, swum piece");
    AW_VSSample(&p,2,s);expect(near(s[0],300) && near(s[1],-57000) && near(s[2],-20),"good","below the water line");
    expect(AW_VSRouteRow(f,0,&t,p.route,&r) && AW_VSPieceFits(&p,&r),"good","its points are its route's");
    /* cells that are not there, and the search's ends */
    expect(AW_VSFindCell(f,0,&t,5,5,&c)<0 && AW_VSFindCell(f,0,&t,-9,-9,&c)<0 && AW_VSFindCell(f,0,&t,-1,-6,&c)<0,
           "good","no cell where the table has none");
    for(k=0;k<3;k++)expect(AW_VSCellRow(f,0,&t,k,&c),"good","every row reads");
    expect(!AW_VSCellRow(f,0,&t,3,&c) && !AW_VSCellRow(f,0,&t,-1,&c),"good","no row past the rows");
    /* a table read from inside a bigger file: BASE is where it starts */
    fclose(f);
}

static void based_checks(void){
    long size,k;FILE *f=open_named("good",&size),*g=tmpfile();aw_vs_file_t t;aw_vs_cell_t c;unsigned char block[512];
    int ch;
    assert(f && g);
    for(k=0;k<37;k++)fputc('p',g);
    while((ch=fgetc(f))!=EOF)fputc(ch,g);
    expect(AW_VSOpen(g,37,size,&t)==AW_VS_OK,"based","opens at its base");
    expect(AW_VSFindCell(g,37,&t,0,-7,&c)==2 && AW_VSCellRead(g,37,&t,&c,block)==AW_VS_OK,"based","reads at its base");
    fclose(f);fclose(g);
}

/* name, the opening's verdict, the cell row refused on reading (-1 none) */
static const struct {const char *name;int open;int refused;} cases[]={
    {"missing",AW_VS_MISSING,-1},{"short",AW_VS_SHORT,-1},{"not_a_table",AW_VS_NOT_A_TABLE,-1},
    {"old",AW_VS_OLD,-1},{"newer",AW_VS_NEWER,-1},{"counts",AW_VS_COUNTS,-1},{"size",AW_VS_SIZE,-1},
    {"index",AW_VS_INDEX,-1},{"order",AW_VS_ORDER,-1},
    {"name_unended",AW_VS_INDEX,-1},{"name_empty",AW_VS_INDEX,-1},{"name_unpadded",AW_VS_INDEX,-1},
    {"route_points",AW_VS_INDEX,-1},{"name_longest",AW_VS_OK,-1},
    {"cell_hash",AW_VS_OK,1},{"piece_route",AW_VS_OK,1},{"piece_step",AW_VS_OK,1},{"piece_flag",AW_VS_OK,1},
    {"piece_reverse",AW_VS_OK,1},{"piece_x",AW_VS_OK,1},{"piece_count",AW_VS_OK,1},{"piece_stretch",AW_VS_OK,1},
    {"piece_pad",AW_VS_OK,1},{"piece_past_route",AW_VS_OK,2},{"counts_empty",AW_VS_COUNTS,-1},
};

static void refusal_checks(void){
    unsigned k;long size;int got,cell,read;FILE *f;aw_vs_file_t t;aw_vs_cell_t c;unsigned char block[512];
    for(k=0;k<sizeof(cases)/sizeof(cases[0]);k++){
        f=open_named(cases[k].name,&size);
        got=AW_VSOpen(f,0,size,&t);
        if(got!=cases[k].open){printf("FAIL %s: opened as %d (%s), not %d\n",cases[k].name,got,AW_VSWhy(got),
                                     cases[k].open);failures++;}
        else if(got!=AW_VS_OK)expect(t.cells==0 && t.size==0,cases[k].name,"a refused table holds nothing");
        if(got==AW_VS_OK)for(cell=0;cell<t.cells;cell++){
            expect(AW_VSCellRow(f,0,&t,cell,&c) && c.bytes<=(long)sizeof(block),cases[k].name,"its row");
            read=AW_VSCellRead(f,0,&t,&c,block);
            if(cell==cases[k].refused)expect(read==AW_VS_CELL_BAD || read==AW_VS_PIECE_BAD,cases[k].name,
                                             "the damaged cell is refused");
            else expect(read==AW_VS_OK,cases[k].name,"the other cells still read");
        }
        if(!strcmp(cases[k].name,"name_longest")){
            aw_vs_route_t r;
            expect(AW_VSRouteRow(f,0,&t,0,&r) && strlen(r.name)==AW_VS_NAME-1,"name_longest","a 39-byte stem reads");
        }
        printf("%s: %s\n",cases[k].name,AW_VSWhy(got));
        if(f)fclose(f);
    }
}

/* ---- the recovery's Consult on tests/route_stretches_fixture.py CONSULT_STRETCHES (stretch numbers as there) ---- */
static aw_vs_loaded_t loaded[16];static int nloaded;static aw_vs_file_t ct;
static aw_vs_gather_t scratch[AW_VS_FOLLOW_MAX];
/* every cell of consult.lut read, or only those with cell x CX_ONLY when it is not -999 */
static void consult_load(FILE *f,long size,int cx_only){
    aw_vs_cell_t c;long k;unsigned char *b;
    nloaded=0;
    expect(AW_VSOpen(f,0,size,&ct)==AW_VS_OK,"consult","opens");
    for(k=0;k<ct.cells && nloaded<16;k++){
        expect(AW_VSCellRow(f,0,&ct,k,&c),"consult","its row");
        if(cx_only!=-999 && c.cx!=cx_only)continue;
        b=(unsigned char *)malloc((size_t)c.bytes);
        assert(b);
        expect(AW_VSCellRead(f,0,&ct,&c,b)==AW_VS_OK,"consult","its cell");
        loaded[nloaded].block=b;loaded[nloaded].bytes=c.bytes;loaded[nloaded].cx=c.cx;loaded[nloaded].cy=c.cy;nloaded++;
    }
}
static void consult_free(void){int k;for(k=0;k<nloaded;k++)free((void *)loaded[k].block);nloaded=0;}
static int ask_at(float px,float py,float pz,float ox,float oy,float oz,int rung,const int *tried,int ntried,
                  const float (*fighters)[3],int nfighters,aw_vs_entry_t *out,aw_vs_entry_t *lost,int *nlost){
    aw_vs_ask_t a;
    memset(&a,0,sizeof(a));
    a.player[0]=px;a.player[1]=py;a.player[2]=pz;a.owed[0]=ox;a.owed[1]=oy;a.owed[2]=oz;a.radius=AW_VSRung(rung);
    a.tried=tried;a.ntried=ntried;a.fighters=fighters;a.nfighters=nfighters;
    return AW_VSConsult(loaded,nloaded,&ct,&a,scratch,out,lost,nlost);
}
static int lost_has(const aw_vs_entry_t *lost,int n,int stretch,int why){
    int k;
    for(k=0;k<n;k++)if(lost[k].stretch==stretch && lost[k].lost==why)return 1;
    return 0;
}
static void consult_checks(void){
    long size;FILE *f=open_named("consult",&size);aw_vs_entry_t out[AW_VS_RANKED],lost[AW_VS_LOST_KEPT];
    float follow[AW_VS_FOLLOW_MAX][3];int n,nlost,k,r;const int tried_a[1]={0};
    const float fighter[1][3]={{20100,28200,1000}};
    assert(f);
    expect(AW_VSRung(0)==256 && AW_VSRung(1)==512 && AW_VSRung(2)==1024 && AW_VSRung(3)==2048 && AW_VSRung(4)==8192 &&
           AW_VSRung(9)==8192,"consult","the radius ladder");
    consult_load(f,size,-999);
    /* beside a validated stretch: it is ranked, its exit its last sample; the nearer ones lost, nearest first: C leads
     * away from the point owed, B is on another floor */
    n=ask_at(20000,28000,1000,20000,28400,1000,0,NULL,0,NULL,0,out,lost,&nlost);
    expect(n==1 && out[0].stretch==0 && out[0].exit==7 && out[0].lost==AW_VS_LOST_NONE,"consult","beside: A ranked");
    expect(n==1 && out[0].from_exit>99.9f && out[0].from_exit<100.1f && out[0].route==0 && out[0].from==3 &&
           out[0].to==4,"consult","beside: its exit 100 from the point owed, its route and points");
    expect(nlost==2 && lost[0].stretch==2 && lost[0].lost==AW_VS_LOST_NO_EXIT && lost[1].stretch==1 &&
           lost[1].lost==AW_VS_LOST_FLOOR,"consult","beside: the nearer ones lost, nearest first, and why");
    expect(lost[1].flags==AW_VS_REVERSE && lost[1].from==2 && lost[1].to==1,"consult","a reversed stretch's points");
    /* its stretch tried for this point: no usable entry on any rung; it stops, saying so */
    for(r=0;r<AW_VS_RUNGS;r++){
        n=ask_at(20000,28000,1000,20000,28400,1000,r,tried_a,1,NULL,0,out,lost,&nlost);
        expect(n==0,"consult","tried: nothing ranked on any rung");
        expect(lost_has(lost,nlost,0,AW_VS_LOST_TRIED),"consult","tried: A said tried");
    }
    /* a fighter still counted after the hold, beside A: A is not used */
    n=ask_at(20000,28000,1000,20000,28400,1000,0,NULL,0,fighter,1,out,lost,&nlost);
    expect(n==0 && lost_has(lost,nlost,0,AW_VS_LOST_FIGHT),"consult","a fighter: A kept away from");
    /* the ladder: F 700 away is no entry within 256 or 512, ranked within 1024 */
    expect(ask_at(42700,42000,0,42000,42640,0,0,NULL,0,NULL,0,out,lost,&nlost)==0 &&
           ask_at(42700,42000,0,42000,42640,0,1,NULL,0,NULL,0,out,lost,&nlost)==0,"consult","ladder: none near");
    n=ask_at(42700,42000,0,42000,42640,0,2,NULL,0,NULL,0,out,lost,&nlost);
    expect(n==1 && out[0].stretch==3,"consult","ladder: F on the third rung");
    /* ten side by side: eight ranked, the cheapest first, the tie by its stretch; the two dearest lost */
    n=ask_at(66000,65990,0,66000,66320,0,0,NULL,0,NULL,0,out,lost,&nlost);
    expect(n==AW_VS_RANKED,"consult","eight ranked");
    for(k=0;k<n;k++)expect(out[k].stretch==4+k,"consult","ranked by cost, the tie by stretch");
    for(k=1;k<n;k++)expect(out[k-1].cost<=out[k].cost,"consult","the cheapest first");
    expect(lost_has(lost,nlost,12,AW_VS_LOST_RANK) && lost_has(lost,nlost,13,AW_VS_LOST_RANK),"consult",
           "the two dearest lost to the ranked");
    /* a stretch longer than a follow: not weighed, said */
    n=ask_at(90200,90100,0,90300,90200,0,0,NULL,0,NULL,0,out,lost,&nlost);
    expect(n==0 && lost_has(lost,nlost,14,AW_VS_LOST_LONG),"consult","a stretch too long to follow");
    /* over a cell border: the follow's samples in order through both cells */
    n=ask_at(24450,26000,1000,24750,26000,1000,0,NULL,0,NULL,0,out,lost,&nlost);
    expect(n==1 && out[0].stretch==15 && out[0].entry==0 && out[0].exit==4,"consult","over a border: G ranked");
    k=n==1?AW_VSFollowSamples(loaded,nloaded,&ct,&out[0],scratch,follow):0;
    expect(k==5 && near(follow[0][0],24500) && near(follow[1][0],24564) && near(follow[2][0],24628) &&
           near(follow[3][0],24692) && near(follow[4][0],24700) && near(follow[4][1],26000),"consult",
           "over a border: its samples in order");
    {   /* the same follow written in place over the scratch (aw_vs_work_t's union), from its first sample and from
         * its second: the same places, none written over before it is read */
        static aw_vs_work_t w;aw_vs_entry_t e;int i,m,from;
        for(from=0;n==1 && from<2;from++){
            e=out[0];e.entry=from;
            m=AW_VSFollowSamples(loaded,nloaded,&ct,&e,w.s.g,w.s.global);
            expect(m==5-from,"follow","in place: its count");
            for(i=0;i<m;i++)expect(near(w.s.global[i][0],follow[i+from][0]) && near(w.s.global[i][1],follow[i+from][1]) &&
                                   near(w.s.global[i][2],follow[i+from][2]),"follow","in place: the same places");
        }
    }
    /* the cheapest way on first, not the nearest start: M before N */
    n=ask_at(110000,110000,0,110000,110600,0,0,NULL,0,NULL,0,out,lost,&nlost);
    expect(n==2 && out[0].stretch==17 && out[1].stretch==16 && out[0].cost<out[1].cost &&
           out[0].to_entry>out[1].to_entry,"consult","the cheapest first, not the nearest");
    {   /* both tried: the lost are said nearest first (what stood beside him), not cheapest first */
        const int both[2]={17,16};
        n=ask_at(110000,110000,0,110000,110600,0,0,both,2,NULL,0,out,lost,&nlost);
        expect(n==0 && nlost==2 && lost[0].stretch==16 && lost[1].stretch==17 && lost[0].lost==AW_VS_LOST_TRIED,
               "consult","the lost nearest first");
        expect(nlost==2 && near(lost[0].to_entry,10) && near(lost[0].at[0],110010),"consult",
               "a lost stretch said at its nearest entry");
    }
    consult_free();
    /* only the cells of x 2 read: G's exit is its last sample read, and a follow past it is refused */
    consult_load(f,size,2);
    n=ask_at(24450,26000,1000,24750,26000,1000,0,NULL,0,NULL,0,out,lost,&nlost);
    expect(n==1 && out[0].stretch==15 && out[0].exit==1,"consult","its cells only: the exit within them");
    if(n==1){out[0].exit=4;expect(AW_VSFollowSamples(loaded,nloaded,&ct,&out[0],scratch,follow)==0,"consult",
                                  "no follow through a cell not read");}
    consult_free();
    fclose(f);
}

/* the cells round the player, his own first, and the recovery's block within its bound */
static void round_checks(void){
    int cx[AW_VS_ROUND],cy[AW_VS_ROUND],n,k,j,seen;const float west[3]={-8192+100,-65536+4000,0};
    const float corner[3]={8190,8190,0};
    /* 100 inside cell -1,-8's west edge, 4000 from its south one and 4192 from its north one */
    n=AW_VSCellsRound(west,cx,cy);
    expect(n==AW_VS_ROUND && cx[0]==-1 && cy[0]==-8,"round","his own cell first");
    expect(cx[1]==-2 && cy[1]==-8 && cx[2]==-1 && cy[2]==-9 && cx[3]==-2 && cy[3]==-9 && cx[4]==-1 && cy[4]==-7 &&
           cx[5]==-2 && cy[5]==-7 && cx[6]==0 && cy[6]==-8,"round","then by his distance to each on the level");
    for(k=0;k<n;k++){
        seen=0;
        for(j=0;j<n;j++)if(cx[j]==cx[k] && cy[j]==cy[k])seen++;
        expect(seen==1 && abs(cx[k]+1)<=1 && abs(cy[k]+8)<=1,"round","the nine, each once");
    }
    /* 2 from the north and the east edges: the two beside him at 2, the tie by x, then the corner cell */
    n=AW_VSCellsRound(corner,cx,cy);
    expect(cx[0]==0 && cy[0]==0 && cx[1]==0 && cy[1]==1 && cx[2]==1 && cy[2]==0 && cx[3]==1 && cy[3]==1,"round",
           "at a corner: the three beside it before the others, a tie by x");
    printf("the recovery's block: %lu bytes (the cells %ld, the scratch %lu), with the file's buffer %d, within %ld\n",
           (unsigned long)sizeof(aw_vs_work_t),AW_VS_READ_MAX,(unsigned long)sizeof(((aw_vs_work_t *)0)->s),
           AW_VS_FILE_BUFFER,AW_VS_WORK_MOST);
    /* room for the engine's own state beside it (aw_interact.c rv_t, whose build refuses more than the bound) */
    expect((long)sizeof(aw_vs_work_t)+AW_VS_FILE_BUFFER+1536<=AW_VS_WORK_MOST,"block","within the bound");
    expect(sizeof(aw_vs_gather_t)>=sizeof(float[3]),"block","a gathered sample is larger than a place");
    expect(sizeof(((aw_vs_work_t *)0)->u.cells)>=sizeof(((aw_vs_work_t *)0)->u.follow),"block",
           "the stretch followed fits where the cells were");
}
/* JOIN and the fight's hold */
static void join_checks(void){
    expect(AW_VSJoin(10,5,16,18,1,0,0,1)==AW_VS_JOIN_OK,"join","on it, standing, the step open");
    expect(AW_VSJoin(16,0,16,18,1,0,0,1)==AW_VS_JOIN_OK && AW_VSJoin(16.5f,0,16,18,1,0,0,1)==AW_VS_JOIN_FAR,"join",
           "the reach, at and just past it");
    expect(AW_VSJoin(10,-19,16,18,1,0,0,1)==AW_VS_JOIN_FLOOR,"join","another floor");
    expect(AW_VSJoin(10,0,16,18,0,0,0,1)==AW_VS_JOIN_NOT_STANDING,"join","in the air");
    expect(AW_VSJoin(10,0,16,18,0,1,0,1)==AW_VS_JOIN_SWIMMING,"join","swimming where it was walked");
    expect(AW_VSJoin(10,0,16,18,0,1,1,1)==AW_VS_JOIN_OK,"join","swimming where it was swum");
    expect(AW_VSJoin(10,0,16,18,1,0,0,0)==AW_VS_JOIN_SHUT,"join","the first step shut");
    expect(strcmp(AW_VSJoinWords(AW_VS_JOIN_SHUT),"unknown") && !strcmp(AW_VSJoinWords(99),"unknown"),"join","words");
    expect(AW_VSFightHold(0,0,0,-1)==AW_VS_HOLD_GO,"fight","no fight: go");
    expect(AW_VSFightHold(1,0,0,30)==AW_VS_HOLD_WAIT && AW_VSFightHold(1,0,59.9,30)==AW_VS_HOLD_WAIT,"fight",
           "a fight on: held, keys let go");
    expect(AW_VSFightHold(0,1,10,-1)==AW_VS_HOLD_WAIT,"fight","knocked down: held");
    expect(AW_VSFightHold(1,0,60,30)==AW_VS_HOLD_STOP,"fight","a fighter near after the hold: stop");
    expect(AW_VSFightHold(1,0,60,1024)==AW_VS_HOLD_AVOID && AW_VSFightHold(1,0,60,-1)==AW_VS_HOLD_AVOID,"fight",
           "fighters far after the hold: on, kept away from");
    expect(AW_VSFightHold(0,1,60,2000)==AW_VS_HOLD_STOP,"fight","down past the hold: stop");
    expect(strcmp(AW_VSLostWords(AW_VS_LOST_FLOOR),"unknown") && !strcmp(AW_VSLostWords(-1),"unknown"),"lost",
           "words");
}

/* ---- the other writer's tables (tests/route_stretches_crossed.txt, written out by route_stretches_fixture.py
 * crossed()): the verdict that writer's reader gives each, and its view of good.lut, against this reader's ---- */
static const char *const code_names[]={"AW_VS_OK","AW_VS_MISSING","AW_VS_SHORT","AW_VS_NOT_A_TABLE","AW_VS_OLD",
    "AW_VS_NEWER","AW_VS_COUNTS","AW_VS_SIZE","AW_VS_INDEX","AW_VS_ORDER","AW_VS_CELL_BAD","AW_VS_PIECE_BAD",
    "AW_VS_READ"};
#define CODES ((int)(sizeof(code_names)/sizeof(code_names[0])))
static int code_of(const char *w){int k;for(k=0;k<CODES;k++)if(!strcmp(code_names[k],w))return k;return -1;}
static const char *code_name(int k){return k>=0 && k<CODES?code_names[k]:"?";}
static int view_differ;
static void view_line(FILE *v,const char *mine){
    char theirs[256];size_t n;
    if(!fgets(theirs,sizeof(theirs),v))theirs[0]=0;
    n=strlen(theirs);
    while(n && (theirs[n-1]=='\n' || theirs[n-1]=='\r'))theirs[--n]=0;
    if(strcmp(theirs,mine)){
        if(view_differ<5)printf("DIFFER view: this reader \"%s\", that one \"%s\"\n",mine,theirs);
        view_differ++;
    }
}
static void crossed_view(const char *cdir){
    char path[640],line[160];FILE *f,*v;long size,k,at;aw_vs_file_t t;aw_vs_cell_t c;aw_vs_route_t r;aw_vs_piece_t p;
    unsigned char *block;float s[3];int i;
    snprintf(path,sizeof(path),"%s/good.lut",cdir);f=open_path(path,&size);
    snprintf(path,sizeof(path),"%s/view.txt",cdir);v=fopen(path,"r");
    expect(f && v,"crossed","good.lut and its view");
    if(!f || !v){if(f)fclose(f);if(v)fclose(v);return;}
    expect(AW_VSOpen(f,0,size,&t)==AW_VS_OK,"crossed","good.lut opens");
    snprintf(line,sizeof(line),"header %ld %ld %ld %ld %ld %ld",t.cells,t.routes,t.stretches,t.pieces,t.samples,
             t.spacing);
    view_line(v,line);
    for(k=0;k<t.routes;k++){
        if(!AW_VSRouteRow(f,0,&t,k,&r))snprintf(line,sizeof(line),"route row %ld unread",k);
        else snprintf(line,sizeof(line),"route %s %d %lu %ld",r.name,r.points,r.hash,r.bytes);
        view_line(v,line);
    }
    for(k=0;k<t.cells;k++){
        if(!AW_VSCellRow(f,0,&t,k,&c))break;
        snprintf(line,sizeof(line),"cell %d %d %ld %ld %lu",c.cx,c.cy,c.at,c.bytes,c.hash);
        view_line(v,line);
        block=(unsigned char *)malloc((size_t)c.bytes);
        assert(block);
        expect(AW_VSCellRead(f,0,&t,&c,block)==AW_VS_OK,"crossed","a good cell reads");
        at=0;
        while(AW_VSPieceNext(block,c.bytes,&at,&t,c.cx,c.cy,&p)){
            snprintf(line,sizeof(line),"piece %d %d %d %d %d %d %d %d",p.route,p.from,p.to,p.stretch,p.first,p.count,
                     p.total,p.flags);
            view_line(v,line);
            for(i=0;i<p.count;i++){
                AW_VSSample(&p,i,s);
                snprintf(line,sizeof(line),"sample %ld %ld %ld",(long)s[0],(long)s[1],(long)s[2]);
                view_line(v,line);
            }
        }
        free(block);
    }
    view_line(v,"");   /* nothing more in theirs */
    fclose(v);fclose(f);
}
static void crossed_checks(const char *cdir){
    char path[640],line[256],name[96],scope[16],code[32],cell[32];FILE *list,*f;long size,k;aw_vs_file_t t;
    aw_vs_cell_t c;int got,want,cx=0,cy=0,read,n=0,differ=0;unsigned char *block;
    snprintf(path,sizeof(path),"%s/refusals.txt",cdir);
    list=fopen(path,"r");
    expect(list!=NULL,"crossed","its list");
    if(!list)return;
    while(fgets(line,sizeof(line),list)){
        if(sscanf(line,"%95s %15s %31s %31s",name,scope,code,cell)!=4)continue;
        want=code_of(code);
        expect(want>=0,name,"a code this reader knows");
        snprintf(path,sizeof(path),"%s/%s",cdir,name);
        f=open_path(path,&size);
        got=AW_VSOpen(f,0,size,&t);
        if(!strcmp(scope,"table")){
            if(got!=want){printf("DIFFER %s: this reader %s, that one %s\n",name,code_name(got),code);differ++;}
        }
        else if(sscanf(cell,"%d,%d",&cx,&cy)!=2){printf("DIFFER %s: no cell named\n",name);differ++;}
        else if(got!=AW_VS_OK){
            printf("DIFFER %s: this reader refuses the table (%s), that one cell %s only (%s)\n",name,code_name(got),
                   cell,code);
            differ++;
        }
        else for(k=0;k<t.cells;k++){
            if(!AW_VSCellRow(f,0,&t,k,&c)){printf("DIFFER %s: cell row %ld unread\n",name,k);differ++;break;}
            block=(unsigned char *)malloc((size_t)c.bytes);
            assert(block);
            read=AW_VSCellRead(f,0,&t,&c,block);
            free(block);
            if(c.cx==cx && c.cy==cy){
                if(read!=want){printf("DIFFER %s: cell %s, this reader %s, that one %s\n",name,cell,code_name(read),
                                      code);differ++;}
            }
            else if(read!=AW_VS_OK){printf("DIFFER %s: cell %d,%d refused too (%s)\n",name,c.cx,c.cy,code_name(read));
                                    differ++;}
        }
        if(f)fclose(f);
        n++;
    }
    fclose(list);
    view_differ=0;
    crossed_view(cdir);
    printf("crossed: %d refused tables, %d verdicts differ; good.lut's view, %d lines differ\n",n,differ,view_differ);
    expect(n>=20,"crossed","its tables read");
    expect(!differ,"crossed","every verdict that reader's");
    expect(!view_differ,"crossed","good.lut as that reader sees it");
    {   /* good.lut's route rows against that writer's own waypoint files, read by the engine's reader */
        long same,rdiffer,nofile;
        snprintf(path,sizeof(path),"%s/good.lut",cdir);
        f=open_path(path,&size);
        if(f && AW_VSOpen(f,0,size,&t)==AW_VS_OK){
            rows_against_files(f,&t,cdir,"crossed",&same,&rdiffer,&nofile);
            printf("crossed: good.lut's %ld route rows against their waypoint files: %ld the same, %ld differ, %ld no "
                   "file\n",t.routes,same,rdiffer,nofile);
            expect(same==t.routes,"crossed","every route row the points hash of its waypoint file");
        }else expect(0,"crossed","good.lut opens for its route rows");
        if(f)fclose(f);
    }
}

/* ---- the real table of the walks (a smoke case, given by its path): read whole, every stretch whole, and a Consult
 * from each stretch's first sample toward its last over the cells round it ---- */
static void real_checks(const char *path,const char *saved){
    long size,k,at,most=0,over=0,j;FILE *f=open_path(path,&size);aw_vs_file_t t;aw_vs_cell_t *rows;aw_vs_piece_t p;
    aw_vs_route_t r;unsigned char **blocks;int *seen,*totals,i,n,nlost,self=0,ranked=0,none=0,lost_why[AW_VS_LOSTS];
    long pieces=0,samples=0,consults=0,bad=0;float *first,*last,s[3];aw_vs_loaded_t near_cells[9];
    aw_vs_entry_t out[AW_VS_RANKED],lost[AW_VS_LOST_KEPT];aw_vs_ask_t a;
    expect(f!=NULL,"real","the table");
    if(!f)return;
    expect(AW_VSOpen(f,0,size,&t)==AW_VS_OK,"real","opens");
    printf("real: %ld bytes, %ld cells, %ld routes, %ld stretches, %ld pieces, %ld samples\n",size,t.cells,t.routes,
           t.stretches,t.pieces,t.samples);
    rows=(aw_vs_cell_t *)calloc((size_t)t.cells,sizeof(*rows));blocks=(unsigned char **)calloc((size_t)t.cells,
                                                                                               sizeof(*blocks));
    seen=(int *)calloc((size_t)t.stretches,sizeof(int));totals=(int *)calloc((size_t)t.stretches,sizeof(int));
    first=(float *)calloc((size_t)t.stretches*3,sizeof(float));last=(float *)calloc((size_t)t.stretches*3,
                                                                                    sizeof(float));
    assert(rows && blocks && seen && totals && first && last);
    memset(lost_why,0,sizeof(lost_why));
    for(k=0;k<t.cells;k++){
        expect(AW_VSCellRow(f,0,&t,k,&rows[k]),"real","its row");
        blocks[k]=(unsigned char *)malloc((size_t)rows[k].bytes);
        assert(blocks[k]);
        if(AW_VSCellRead(f,0,&t,&rows[k],blocks[k])!=AW_VS_OK){bad++;continue;}
        at=0;
        while(AW_VSPieceNext(blocks[k],rows[k].bytes,&at,&t,rows[k].cx,rows[k].cy,&p)){
            pieces++;samples+=p.count;seen[p.stretch]+=p.count;totals[p.stretch]=p.total;
            expect(AW_VSRouteRow(f,0,&t,p.route,&r) && AW_VSPieceFits(&p,&r),"real","a piece's points its route's");
            if(p.first==0){AW_VSSample(&p,0,s);memcpy(first+3*p.stretch,s,sizeof(s));}
            if(p.first+p.count==p.total){AW_VSSample(&p,p.count-1,s);memcpy(last+3*p.stretch,s,sizeof(s));}
        }
    }
    expect(!bad,"real","every cell reads");
    expect(pieces==t.pieces && samples==t.samples,"real","every piece and sample, as the header counts them");
    for(k=0;k<t.stretches;k++)if(seen[k]!=totals[k] || !totals[k])bad++;
    expect(!bad,"real","every stretch whole, each sample once");
    /* the cells round each stretch's start: their bytes against the Consult's read limit, and a Consult there */
    for(k=0;k<t.stretches;k++){
        int pcx=(int)floor(first[3*k]/AW_VS_CELL_SIDE),pcy=(int)floor(first[3*k+1]/AW_VS_CELL_SIDE);long bytes=0;
        n=0;
        for(j=0;j<t.cells;j++)if(abs(rows[j].cx-pcx)<=1 && abs(rows[j].cy-pcy)<=1 && n<9){
            near_cells[n].block=blocks[j];near_cells[n].bytes=rows[j].bytes;near_cells[n].cx=rows[j].cx;
            near_cells[n].cy=rows[j].cy;n++;bytes+=rows[j].bytes;
        }
        if(bytes>most)most=bytes;
        if(bytes>AW_VS_READ_MAX)over++;
        memset(&a,0,sizeof(a));
        memcpy(a.player,first+3*k,sizeof(a.player));memcpy(a.owed,last+3*k,sizeof(a.owed));a.radius=AW_VSRung(0);
        i=AW_VSConsult(near_cells,n,&t,&a,scratch,out,lost,&nlost);
        consults++;
        if(i>0)ranked++;else none++;
        for(j=0;j<i;j++)if(out[j].stretch==k){self++;break;}
        for(j=0;j<nlost;j++)if(lost[j].stretch==k && lost[j].lost>=0 && lost[j].lost<AW_VS_LOSTS)
            lost_why[lost[j].lost]++;
    }
    printf("real: the 3 by 3 cells round a stretch's start hold %ld bytes at most, %ld of %ld over the read limit %ld\n",
           most,over,t.stretches,AW_VS_READ_MAX);
    printf("real: %ld Consults from a stretch's start toward its end: %d ranked something, %d nothing; its own stretch "
           "ranked in %d; lost as its own:",consults,ranked,none,self);
    for(i=1;i<AW_VS_LOSTS;i++)printf(" %s %d,",AW_VSLostWords(i),lost_why[i]);
    printf("\n");
    if(saved){   /* every route row against the waypoint file it was made from, read by the engine's reader */
        long same,rdiffer,nofile;
        rows_against_files(f,&t,saved,"real",&same,&rdiffer,&nofile);
        printf("real: %ld route rows against their waypoint files: %ld the same, %ld differ, %ld no file\n",t.routes,
               same,rdiffer,nofile);
        expect(same==t.routes,"real","every route row the points hash of its waypoint file");
    }
    for(k=0;k<t.cells;k++)free(blocks[k]);
    free(blocks);free(rows);free(seen);free(totals);free(first);free(last);
    fclose(f);
}

/* the pure checks with no file: the header alone, the hash, a piece naming a point its route does not have */
static void pure_checks(void){
    unsigned char h[AW_VS_HEADER];aw_vs_file_t t;aw_vs_piece_t p;aw_vs_route_t r;
    const unsigned char a[]="a";
    expect(AW_VSHash(2166136261UL,a,1)==0xe40c292cUL,"hash","FNV-1a 32 of \"a\"");
    expect(AW_VSHash(2166136261UL,a,0)==2166136261UL,"hash","nothing hashed");
    memset(h,0,sizeof(h));memcpy(h,"AWVS",4);h[5]=1;h[7]=64;
    expect(AW_VSHeader(h,AW_VS_HEADER,&t)==AW_VS_COUNTS,"header","an empty table is none");
    expect(AW_VSHeader(h,AW_VS_HEADER+1,&t)==AW_VS_COUNTS,"header","the counts judged before the size");
    expect(AW_VSHeader(h,AW_VS_HEADER-1,&t)==AW_VS_SHORT,"header","a byte less");
    h[11]=1;h[15]=1;h[19]=1;   /* a cell, a route, a stretch and no piece */
    expect(AW_VSHeader(h,AW_VS_HEADER+AW_VS_CELL+AW_VS_ROUTE,&t)==AW_VS_COUNTS,"header","a cell without a piece");
    h[23]=1;h[27]=1;   /* and a piece of one sample: the least table */
    expect(AW_VSHeader(h,AW_VS_HEADER+AW_VS_CELL+AW_VS_ROUTE+AW_VS_PIECE+AW_VS_SAMPLE,&t)==AW_VS_OK &&
           t.cells==1 && t.pieces_at==AW_VS_HEADER+AW_VS_CELL+AW_VS_ROUTE,"header","the least table");
    expect(AW_VSHeader(h,AW_VS_HEADER+AW_VS_CELL+AW_VS_ROUTE+AW_VS_PIECE+AW_VS_SAMPLE+1,&t)==AW_VS_SIZE,"header",
           "a byte more");
    h[15]=0;   /* no route */
    expect(AW_VSHeader(h,AW_VS_HEADER+AW_VS_CELL+AW_VS_PIECE+AW_VS_SAMPLE,&t)==AW_VS_COUNTS,"header","no route");
    memset(&p,0,sizeof(p));memset(&r,0,sizeof(r));
    p.from=5;p.to=6;r.points=5;
    expect(!AW_VSPieceFits(&p,&r),"fits","a point the route does not have");
    p.from=4;p.to=5;
    expect(AW_VSPieceFits(&p,&r),"fits","its last two points");
    expect(strlen(AW_VSWhy(AW_VS_NEWER))>0 && strcmp(AW_VSWhy(-5),"unknown")==0,"why","the words");
}

int main(int argc,char **argv){
    if(argc<2){printf("usage: %s FIXTURE-FOLDER [CROSSED-FOLDER [REAL-TABLE [ITS-WAYPOINT-FOLDER]]]\n",argv[0]);
               return 2;}
    snprintf(dir,sizeof(dir),"%s",argv[1]);
    assert(AW_VS_HEADER==32 && AW_VS_CELL==16 && AW_VS_ROUTE==52 && AW_VS_NAME==40 && AW_VS_PIECE==16 &&
           AW_VS_SAMPLE==6);
    pure_checks();
    points_hash_checks();
    good_checks();
    based_checks();
    refusal_checks();
    consult_checks();
    round_checks();
    join_checks();
    if(argc>2 && argv[2][0])crossed_checks(argv[2]);
    if(argc>3)real_checks(argv[3],argc>4?argv[4]:NULL);
    if(failures){printf("%d failure(s) of %d checks\n",failures,checks);return 1;}
    printf("route stretches table: ok, %d checks\n",checks);
    return 0;
}
