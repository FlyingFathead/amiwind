/* SPDX-License-Identifier: GPL-3.0-only
 * CHIM-CROSSING-SLUGGISH-43: walks to an exterior cell's corner and across it, frame by frame, on the outdoor fixture
 * tests/test_aga_native_source.py corner_fixture writes (7 x 7 cells, -3..3 both ways; each cell one item row of its
 * own with its area record and its picture; the placed list holds the item of every cell whose x + y is even). The
 * area rule: what is small stays in memory, what belongs to the next cells is read before the crossing, one read a
 * frame (every look at this test's clock moves it 25 ms, more than the read-ahead's 20 ms a frame). The crossing's
 * frame then reads no area record, opens neither the placed list nor the item table, reads no picture, and the new
 * place is whole: its 9 areas in memory, its placed items offered. Before (v0.0.72-dev4) that frame read the joining
 * areas (5 at a diagonal crossing), searched the placed list on disk and read a carried item's picture. A picture a
 * crossing leaves for later is read by the read-ahead the frame after; aw_placed areas ahead 0 reads at the crossing,
 * as before (the A/B). */
#include "quakedef.h"
#include "aw_inventory.h"
#include "aw_ledger.h"
#include <assert.h>
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;
static client_t client;
static edict_t entities[8];
static model_t world;
static char world_text[]="{\n\"classname\" \"worldspawn\"\n}\n";
char *pr_strings;
static char strings[16];
static const char *folder;
static double clock_now;
static int opens_areas,opens_placed,opens_items,opens_focus,picture_reads,admitted;
void Con_Printf(char *format,...){(void)format;}
void CDAudio_Update(void){}
void S_ExtraUpdate(void){}
/* every look at the clock moves it 25 ms: each read the read-ahead makes outlasts its 20 ms a frame */
double Sys_FloatTime(void){clock_now+=0.025;return clock_now;}
edict_t *EDICT_NUM(int i){assert(i>=0 && i<8);return &entities[i];}
eval_t *GetEdictFieldValue(edict_t *e,char *field){(void)e;(void)field;return NULL;}
void *AW_TryMalloc(int size){return calloc(1,size);}
int COM_FOpenFile(char *name,FILE **file){
    char path[512];long size;
    *file=NULL;
    if(!strcmp(name,"areas.awa"))opens_areas++;
    else if(!strcmp(name,"progs/items/placed.awp"))opens_placed++;
    else if(!strcmp(name,"inventory/items.awi"))opens_items++;
    else if(!strcmp(name,"focus.awf"))opens_focus++;
    else return -1;
    snprintf(path,sizeof(path),"%s/%s",folder,name);
    if(!(*file=fopen(path,"rb")))return -1;
    fseek(*file,0,SEEK_END);size=ftell(*file);rewind(*file);
    return (int)size;
}
/* the outdoor map: its units are the original's (a region map's conversion, one to one here) */
int AW_WorldToSource(const char *name,const float *local,float *out){
    (void)name;out[0]=local[0];out[1]=local[1];out[2]=local[2];return 1;
}
int AW_SourceToWorld(const char *name,const float *in,float *local){
    (void)name;local[0]=in[0];local[1]=in[1];local[2]=in[2];return 1;
}
void AW_MwscriptRoomShift(float shift[3]){shift[0]=shift[1]=shift[2]=0;}
int AW_ObjectDisabled(unsigned reference){(void)reference;return 0;}
int AW_ObjectTake(unsigned reference,int stolen){(void)reference;(void)stolen;return 1;}
int ChimRoom_Has(unsigned reference){(void)reference;return 1;}
void AW_UIPickupNotice(const char *name,double duration){(void)name;(void)duration;}
void AW_UISubtitle(const char *speaker,const char *text,double duration){(void)speaker;(void)text;(void)duration;}
void AW_CombatEquipmentChanged(void){}
void ED_Free(edict_t *e){(void)e;assert(0);}
edict_t *ED_Alloc(void){assert(0);return NULL;}
char *ED_NewString(char *s){(void)s;assert(0);return NULL;}
void SV_LinkEdict(edict_t *e,qboolean triggers){(void)e;(void)triggers;}
model_t *Mod_ForName(char *name,qboolean crash){(void)name;(void)crash;assert(0);return NULL;}
void *Cache_Check(cache_user_t *c){(void)c;assert(0);return NULL;}
int SV_PointContents(vec3_t p){(void)p;assert(0);return 0;}
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *pass){
    trace_t tr;(void)start;(void)mins;(void)maxs;(void)type;(void)pass;
    memset(&tr,0,sizeof(tr));tr.fraction=1;VectorCopy(end,tr.endpos);return tr;
}
/* the placed list's drawn set (aw_placed.c): every row offered is drawn; it lies in its own cell */
static int begin(void){return 1;}
static int admit(unsigned reference,const char *stem,const float local[3],const float angles[3],float scale){
    int n=(int)reference-6000;(void)stem;(void)angles;
    assert(n>=0 && n<49 && scale==1.0f);
    assert(local[0]==(n/7-3)*8192.0f+4096 && local[1]==(n%7-3)*8192.0f+4096);
    admitted++;return 1;
}
/* the icon pack's reader as aw_icons.c gives it: one fixed picture, counted */
static int fake_picture(const char *key,int *w,int *h,unsigned char *pixels,int maxw,int maxh){
    (void)key;assert(maxw>=3 && maxh>=2);picture_reads++;*w=3;*h=2;memset(pixels,77,6);return 1;
}
/* the cells with a placed row around cell GX GY (x + y even, inside the fixture) */
static int placed_around(int gx,int gy){
    int dx,dy,n=0;
    for(dx=-1;dx<=1;dx++)for(dy=-1;dy<=1;dy++)
        if(abs(gx+dx)<=3 && abs(gy+dy)<=3 && ((gx+dx+gy+dy)&1)==0)n++;
    return n;
}
static void stand(float x,float y){
    entities[1].v.origin[0]=x;entities[1].v.origin[1]=y;entities[1].v.origin[2]=16;
    AW_PlacedRefresh();
}
static unsigned long ahead_reads(void){unsigned long a[5];AW_AreaAheadStats(a);return a[0]+a[1]+a[2];}
/* frames from X0 Y0 by DX DY units a frame, all in one cell: no area load, no item table, no focus.awf, no picture in
 * any frame, the read-ahead one read a frame at most and nothing outside a quarter cell of a border */
static void walk(float x0,float y0,float dx,float dy,int frames){
    int i;unsigned long s[6],t[6],r;
    for(i=0;i<frames;i++){
        float x=x0+dx*(float)i,y=y0+dy*(float)i;int items=opens_items,focus=opens_focus,pictures=picture_reads;
        float fx=x-8192.0f*(float)floor(x/8192.0f),fy=y-8192.0f*(float)floor(y/8192.0f);
        AW_AreaStats(s);r=ahead_reads();
        stand(x,y);
        AW_AreaStats(t);
        assert(t[0]==s[0] && t[5]==9 && opens_items==items && opens_focus==focus && picture_reads==pictures);
        assert(ahead_reads()<=r+1);
        if(fx>=2048 && fx<6144 && fy>=2048 && fy<6144)assert(ahead_reads()==r);
    }
}
int main(int argc,char **argv){
    unsigned long s[6],t[6],a[5],b[5];int i,placed,items,areas,focus,pictures;
    assert(argc==2);folder=argv[1];
    pr_strings=strings;sv.active=1;sv.num_edicts=2;strcpy(sv.name,"vf0000");svs.maxclients=1;svs.clients=&client;
    client.edict=&entities[1];entities[1].v.movetype=MOVETYPE_WALK;
    world.entities=world_text;sv.worldmodel=&world;
    aw_ledger_on=1;AW_LedgerClear(&aw_ledger);AW_StateReset();
    aw_placed_begin=begin;aw_placed_admit=admit;aw_area_picture_read=fake_picture;
    /* eleven kinds carried (more than eight: the one pass over the item table): the items of cells x -3 and of
     * -2,-3..-1 (c0..c9, far away), and c16, the item of cell -1,-1 */
    for(i=0;i<10;i++){char id[16];snprintf(id,sizeof(id),"c%d",i);AW_ItemAdd(&aw_state,id,1);}
    AW_ItemAdd(&aw_state,"c16",1);
    /* the map's load at the middle of cell 0,0 (a loading screen): its 9 cells read, the carried records and the
     * pictures of the kinds its cells do not hold read with it */
    AW_AreaStats(s);stand(4096,4096);AW_AreaStats(t);
    assert(t[0]==s[0]+9 && t[5]==9 && opens_areas==1 && opens_items==1 && picture_reads==10);
    assert(admitted==placed_around(0,0));
    /* to the corner +x +y of cell 0,0, 50 units a frame: within a quarter cell of it the read-ahead reads the 7 cells a
     * crossing there can join (column x 2, y -1..2; row y 2, x -1..1) and the placed rows of the 3 of them with x + y
     * even, one read a frame */
    walk(4150,4150,50,50,81);
    AW_AreaAheadStats(a);
    assert(a[0]==7 && a[1]==3 && a[2]==0);
    /* the crossing, diagonally into cell 1,1 */
    AW_AreaStats(s);placed=opens_placed;items=opens_items;areas=opens_areas;focus=opens_focus;pictures=picture_reads;
    admitted=0;
    stand(8192+60,8192+60);
    AW_AreaStats(t);AW_AreaAheadStats(b);
    assert(t[0]==s[0]);                         /* no area record read in its frame (before: the 5 joining ones) */
    assert(t[2]==s[2]+5 && t[5]==9);            /* they came from memory; the place is whole */
    assert(opens_placed==placed && opens_items==items && opens_areas==areas && opens_focus==focus);
    assert(picture_reads==pictures);            /* c16's picture from its cell's area, kept in memory on leaving */
    assert(b[3]==a[3]+1 && b[4]==a[4]);         /* the carried records not read again; no placed cell read */
    assert(admitted==placed_around(1,1));       /* the new place's placed items, every one */
    /* a kind picked up now whose cell (3,3) is far: east across cell 1,1 into 2,1. Its record is read at the crossing
     * (a new kind); its picture is left for the read-ahead, which reads it the frame after */
    AW_ItemAdd(&aw_state,"c48",1);
    walk(8192+110,8192+4096,50,0,162);
    AW_AreaStats(s);pictures=picture_reads;admitted=0;
    stand(2*8192+60,8192+4096);
    AW_AreaStats(t);
    assert(t[0]==s[0] && t[2]==s[2]+3 && picture_reads==pictures && admitted==placed_around(2,1));
    stand(2*8192+110,8192+4096);assert(picture_reads==pictures+1);
    stand(2*8192+160,8192+4096);assert(picture_reads==pictures+1);
    {byte px[32*32];int w,h;
     assert(AW_AreaIcon("big:c48",&w,&h,px,32,32)==1 && w==3 && h==2 && px[0]==77);}
    /* aw_placed areas ahead 0 (the A/B): nothing is read ahead, the crossing north into 2,2 reads its 3 joining cells */
    aw_area_ahead=0;
    AW_AreaAheadStats(a);
    for(i=0;i<80;i++)stand(2*8192+4096,8192+4096+50.0f*(float)i);
    AW_AreaStats(s);stand(2*8192+4096,2*8192+60);AW_AreaStats(t);AW_AreaAheadStats(b);
    assert(t[0]==s[0]+3 && b[0]==a[0] && b[1]==a[1]);
    aw_area_ahead=1;
    AW_LedgerClear(&aw_ledger);
    puts("aga_corner_read_test ok");
    return 0;
}
