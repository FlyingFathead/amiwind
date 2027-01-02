/* SPDX-License-Identifier: GPL-3.0-only
 * CONTAINER-WINDOW-59: an aimed placed container through the real focus table (AWF3 with its owners and contents
 * lists), the real item table and the world change list: the prompt (Open, Steal in red when owned, Open when locked), the
 * focus box's lock line, E opening the strip only when unlocked (a script's Unlock through the lock hook), organic
 * containers left to the harvest, take and put through the container deltas (owned: the stolen pair), refusals that
 * change nothing; and the strip's pure rules (selection, scrolling, sides, the mouse's cell). */
#include "quakedef.h"
#include "aw_inventory.h"
#include "aw_ledger.h"
#include "aw_cstrip.h"
#include <assert.h>
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;
static client_t client;
static edict_t entities[8];
static model_t world,world2;
char *pr_strings;
static char strings[16];
static byte focus_file[8+12+96+28+60],item_file[8+512];
static const char hud_text[]="iMaxActivateDist 192\nsWeight Weight\nsValue Value\nsTake Take\n";
#define CHEST 500u
static int subtitles,notices;static char last_subtitle[64];
void Con_Printf(char *format,...){(void)format;}
void CDAudio_Update(void){}
void S_ExtraUpdate(void){}
edict_t *EDICT_NUM(int i){assert(i>=0 && i<8);return &entities[i];}
eval_t *GetEdictFieldValue(edict_t *e,char *field){(void)e;(void)field;return NULL;}
void *AW_TryMalloc(int size){return calloc(1,size);}
static int serve(const void *data,int size,FILE **file){
    *file=tmpfile();assert(*file);assert(fwrite(data,1,size,*file)==(size_t)size);rewind(*file);return size;
}
int COM_FOpenFile(char *name,FILE **file){
    *file=NULL;
    if(!strcmp(name,"focus.awf"))return serve(focus_file,sizeof(focus_file),file);
    if(!strcmp(name,"inventory/items.awi"))return serve(item_file,sizeof(item_file),file);
    if(!strcmp(name,"gfx/hud-settings.txt"))return serve(hud_text,sizeof(hud_text)-1,file);
    return -1;
}
int AW_WorldToSource(const char *name,const float *local,float *out){(void)name;(void)local;(void)out;return 0;}
int AW_SourceToWorld(const char *name,const float *in,float *local){(void)name;(void)in;(void)local;return 0;}
void AW_MwscriptRoomShift(float shift[3]){shift[0]=shift[1]=shift[2]=0;}
int AW_ObjectDisabled(unsigned reference){(void)reference;return 0;}
int AW_ObjectTake(unsigned reference,int stolen){(void)reference;(void)stolen;assert(0);return 0;}
int ChimRoom_Has(unsigned reference){(void)reference;return 0;}
void AW_UIPickupNotice(const char *name,double duration){(void)name;(void)duration;notices++;}
void AW_UISubtitle(const char *speaker,const char *text,double duration){
    (void)speaker;(void)duration;subtitles++;Q_strcpy_bounded(last_subtitle,text,sizeof(last_subtitle));}
void AW_CombatEquipmentChanged(void){}
void ED_Free(edict_t *e){(void)e;assert(0);}
edict_t *ED_Alloc(void){assert(0);return NULL;}
char *ED_NewString(char *s){(void)s;assert(0);return NULL;}
void SV_LinkEdict(edict_t *e,qboolean triggers){(void)e;(void)triggers;assert(0);}
model_t *Mod_ForName(char *name,qboolean crash){(void)name;(void)crash;assert(0);return NULL;}
void *Cache_Check(cache_user_t *c){(void)c;assert(0);return NULL;}
int SV_PointContents(vec3_t p){(void)p;assert(0);return 0;}
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *pass){
    trace_t tr;(void)start;(void)mins;(void)maxs;(void)type;(void)pass;
    memset(&tr,0,sizeof(tr));tr.fraction=1;VectorCopy(end,tr.endpos);return tr;
}
static void put32(byte *p,unsigned long v){p[0]=(byte)v;p[1]=(byte)(v>>8);p[2]=(byte)(v>>16);p[3]=(byte)(v>>24);}
/* One room (cell 763), one container row: "Basket" at game units (80,0,116), 20 map units ahead of the eye, owned by
 * arrille, holding 3 misc_quill; the item table knows the quill. OWNED, ACTION (1 opens, 0 organic), LOCK (byte 3). */
static void tables(int owned,int action,int lock){
    byte *row=focus_file+8+12,*t;
    memset(focus_file,0,sizeof(focus_file));memset(item_file,0,sizeof(item_file));
    memcpy(focus_file,"AWF3",4);put32(focus_file+4,1);
    put32(focus_file+8,763);put32(focus_file+12,0);put32(focus_file+16,1);
    row[0]='C';row[1]=(byte)owned;row[2]=(byte)(action|(owned?4:0));row[3]=(byte)lock;put32(row+4,CHEST);
    put32(row+8,80);put32(row+12,0);put32(row+16,116);memcpy(row+28,"Basket",6);
    t=row+96;memcpy(t,"AWO1",4);put32(t+4,1);put32(t+8,CHEST);put32(t+16,8);memcpy(t+20,"arrille",8);
    t+=28;memcpy(t,"AWC1",4);put32(t+4,1);put32(t+8,CHEST);put32(t+12,0);t[16]=1;t[17]=0;t[18]=t[19]=0;
    put32(t+20,1);memcpy(t+24,"misc_quill",10);put32(t+24+32,3);
    memcpy(item_file,"AWI2",4);put32(item_file+4,1);
    memcpy(item_file+8,"misc_quill",10);memcpy(item_file+8+64,"Quill Pen",9);put32(item_file+8+160,AW_INV_MISC);
    put32(item_file+8+168,1);
}
static void level(void){
    static model_t *next;
    memset(&sv,0,sizeof(sv));memset(&svs,0,sizeof(svs));memset(entities,0,sizeof(entities));
    pr_strings=strings;sv.active=1;sv.num_edicts=2;strcpy(sv.name,"seyda_arrille");svs.maxclients=1;svs.clients=&client;
    client.edict=&entities[1];entities[1].v.movetype=MOVETYPE_WALK;entities[1].v.origin[2]=16;entities[1].v.view_ofs[2]=13;
    next=next==&world?&world2:&world;
    world.entities=world2.entities="{\n\"classname\" \"worldspawn\"\n\"_aw_cell_int\" \"763\"\n}\n";
    sv.worldmodel=next;subtitles=notices=0;
}
static unsigned opened;static int opened_owned,script_lock=-1;
static int fake_open(unsigned reference,const char *name,int owned){
    assert(!strcmp(name,"Basket"));opened=reference;opened_owned=owned;return 1;}
static int fake_lock(unsigned reference,int original){assert(reference==CHEST);return script_lock>=0?script_lock:original;}
static void rules(void){
    static aw_cstrip_list_t l;static aw_cstrip_entry_t sides[2][AW_CSTRIP_ROWS];int i;
    memset(&l,0,sizeof(l));l.columns=4;
    l.row[0]=sides[0];l.row[1]=sides[1];l.cap[0]=l.cap[1]=AW_CSTRIP_ROWS;
    for(i=0;i<10;i++){Q_snprintf(l.row[0][i].id,sizeof(l.row[0][i].id),"item%d",i);l.row[0][i].count=i+1;}
    l.count[0]=10;l.count[1]=0;AW_CStripClamp(&l);
    assert(l.side==AW_CSTRIP_CONTAINER && l.selected[0]==0 && l.first[0]==0);
    AW_CStripMove(&l,-1);assert(l.selected[0]==0);                                  /* stops at the first */
    AW_CStripMove(&l,5);assert(l.selected[0]==5 && l.first[0]==2);                 /* scrolled to keep it in view */
    AW_CStripMove(&l,100);assert(l.selected[0]==9 && l.first[0]==6);               /* stops at the last */
    AW_CStripMove(&l,-8);assert(l.selected[0]==1 && l.first[0]==1);
    assert(AW_CStripSelected(&l)==&l.row[0][1]);
    /* the mouse: cells of 36 from x 12, y 100; the second cell in view is entry first+1 */
    assert(AW_CStripCell(&l,12+36+3,110,12,100,36,36)==2);
    assert(AW_CStripCell(&l,11,110,12,100,36,36)==-1 && AW_CStripCell(&l,20,99,12,100,36,36)==-1);
    assert(AW_CStripCell(&l,12+4*36,110,12,100,36,36)==-1);                         /* past the columns */
    /* the other side: empty, nothing selected; back, the selection kept */
    AW_CStripSide(&l,-1);assert(l.side==AW_CSTRIP_INVENTORY && !AW_CStripSelected(&l));
    assert(AW_CStripCell(&l,14,110,12,100,36,36)==-1);
    AW_CStripSide(&l,AW_CSTRIP_CONTAINER);assert(AW_CStripSelected(&l)==&l.row[0][1]);
    /* a take that empties the list's end: the selection and the view follow */
    l.selected[0]=9;AW_CStripClamp(&l);l.count[0]=3;AW_CStripClamp(&l);
    assert(l.selected[0]==2 && l.first[0]==0);
    l.count[0]=0;AW_CStripClamp(&l);assert(!AW_CStripSelected(&l) && l.selected[0]==0);
    {   /* LOOT-WINDOW-LAYOUT-60: on 320 x 200 (the view down to 168) and 640 x 400, both console fonts: every row inside
         * the screen and its frame, the rows in order with room between them, the key help never cut off */
        static const int screens[][3]={{320,200,168},{320,200,124},{320,200,200},{640,400,336},{376,240,200}};
        static const int fonts[][2]={{8,8},{4,6}};
        int s,f;aw_cstrip_layout_t o;
        for(s=0;s<5;s++)for(f=0;f<2;f++){
            AW_CStripLayout(screens[s][0],screens[s][1],screens[s][2],fonts[f][0],fonts[f][1],&o);
            assert(o.top>=0 && o.top<=screens[s][2] && o.bottom==screens[s][1]);
            assert(o.title_y>=o.top+AW_CSTRIP_FRAME+AW_CSTRIP_GAP);                    /* room above the buttons */
            assert(o.cells_y>=o.title_y+AW_CSTRIP_TITLE+AW_CSTRIP_GAP);                /* and below them */
            assert(o.name_y>=o.cells_y+AW_CSTRIP_CELL+AW_CSTRIP_GAP);
            assert(o.props_y>=o.name_y+fonts[f][1] && o.keys_y>=o.props_y+fonts[f][1]);
            assert(o.keys_y+fonts[f][1]+AW_CSTRIP_GAP<=o.bottom-AW_CSTRIP_FRAME);       /* the key help fits */
            assert(o.columns>=1 && o.left+o.columns*AW_CSTRIP_CELL<=screens[s][0]-AW_CSTRIP_FRAME);
            /* the longest key help line fits on one line */
            assert(o.text_columns>=(int)strlen("E: Steal  Q: stack  T: all  Tab: put"));
        }
        /* a strip from the view's bottom when that leaves room, higher when not */
        AW_CStripLayout(320,200,60,8,8,&o);assert(o.top==60);
        AW_CStripLayout(320,200,168,8,8,&o);assert(o.top<168 && o.top==200-(o.keys_y-o.top)-o.line_h-AW_CSTRIP_GAP-AW_CSTRIP_FRAME);
    }
    {   /* LOOT-WINDOW-LAYOUT-60 / CORPSE-DISPOSE-MISSING-65: the buttons laid out together, as the original's container
         * window has Dispose of Corpse, Take All and Close in one row (openmw_container_window.layout), each the house
         * button (aw_ui.c AW_UIButton) as high as the original's (24 rows: the 4-row frame and the 16 rows inside it for
         * the label; it was 14, which left 6 rows inside the frame for a label of 11 to 13). The labels' widths are the
         * game's small font's (book12: "Close" 24, "Take All" 39, "Dispose of Corpse" 84, "Inventory" 46). */
        static const int screens[][3]={{320,200,168},{320,200,200},{640,400,336},{376,240,200}};
        static const int fonts[][2]={{8,8},{4,6}};
        const int container[AW_CSTRIP_BUTTONS]={24,39,0},body[AW_CSTRIP_BUTTONS]={24,39,84},share[AW_CSTRIP_BUTTONS]={24,1,0};
        const int *const kinds[3]={container,body,share};
        int s,f,k,b;aw_cstrip_layout_t o,plain;
        assert(AW_CSTRIP_TITLE==24 && AW_CSTRIP_BUTTON_W==56 && AW_CSTRIP_BUTTON_PAD==8);
        for(s=0;s<4;s++)for(f=0;f<2;f++)for(k=0;k<3;k++){
            int w=screens[s][0],h=screens[s][1],right=w-AW_CSTRIP_FRAME-4,names_right=12+AW_CSTRIP_INVENTORY_X+46,x=right;
            AW_CStripLayoutButtons(w,h,screens[s][2],fonts[f][0],fonts[f][1],names_right,kinds[k],&o);
            /* right to left, the least width or the label with its padding, a gap apart, all in one row of TITLE rows */
            for(b=0;b<AW_CSTRIP_BUTTONS;b++){
                const int *r=o.button[b];
                if(!kinds[k][b]){assert(!r[0] && !r[1] && !r[2] && !r[3]);continue;}
                assert(r[2]==(kinds[k][b]+2*AW_CSTRIP_BUTTON_PAD<AW_CSTRIP_BUTTON_W?AW_CSTRIP_BUTTON_W:kinds[k][b]+16));
                assert(r[0]+r[2]==x && r[1]==o.title_y && r[3]==AW_CSTRIP_TITLE);
                assert(r[0]>=AW_CSTRIP_FRAME+8);
                x=r[0]-AW_CSTRIP_GAP;
                /* a click on it finds it, its corners included; a pixel outside, not */
                assert(AW_CStripButtonAt(&o,r[0],r[1])==b && AW_CStripButtonAt(&o,r[0]+r[2]-1,r[1]+r[3]-1)==b);
                assert(AW_CStripButtonAt(&o,r[0],r[1]-1)==-1 && AW_CStripButtonAt(&o,r[0]+r[2]-1,r[1]+r[3])==-1);
            }
            /* beside the side names when the row leaves them room, else the top row to themselves and the names under it;
             * either way room above and below each row, and every row inside the screen and its frame */
            if(o.button_row){
                assert(x+AW_CSTRIP_GAP<names_right+2*AW_CSTRIP_GAP);
                assert(o.names_y==o.title_y+AW_CSTRIP_TITLE+AW_CSTRIP_GAP && o.names_h==AW_CSTRIP_NAMES);
            }else{
                assert(x+AW_CSTRIP_GAP>=names_right+2*AW_CSTRIP_GAP);
                assert(o.names_y==o.title_y && o.names_h==AW_CSTRIP_TITLE);
            }
            assert(o.title_y>=o.top+AW_CSTRIP_FRAME+AW_CSTRIP_GAP && o.cells_y>=o.names_y+o.names_h+AW_CSTRIP_GAP);
            assert(o.cells_y>=o.title_y+AW_CSTRIP_TITLE+AW_CSTRIP_GAP && o.name_y>=o.cells_y+AW_CSTRIP_CELL+AW_CSTRIP_GAP);
            assert(o.top>=0 && o.keys_y+fonts[f][1]+AW_CSTRIP_GAP<=o.bottom-AW_CSTRIP_FRAME);
            /* the rows from the bottom up are the same with the buttons' row or without it */
            AW_CStripLayout(w,h,screens[s][2],fonts[f][0],fonts[f][1],&plain);
            assert(o.keys_y==plain.keys_y && o.cells_y==plain.cells_y && o.columns==plain.columns);
            assert(o.top==plain.top-(o.button_row?AW_CSTRIP_NAMES+AW_CSTRIP_GAP:0) || o.top==screens[s][2]);
            /* nothing of the title row's buttons over the names' row or the cells */
            for(b=0;b<AW_CSTRIP_BUTTONS;b++)if(o.button[b][2]){
                assert(o.button[b][1]+o.button[b][3]+AW_CSTRIP_GAP<=o.cells_y);
                if(o.button_row)assert(o.button[b][1]+o.button[b][3]+AW_CSTRIP_GAP<=o.names_y);
                else assert(o.button[b][0]>=names_right+2*AW_CSTRIP_GAP);
            }
        }
        /* the cases by name: a container or a share keeps Take All and Close beside the names on 320 wide (as before);
         * a body's three take the top row on 320 and 376 wide, and stand beside the names on 640 wide */
        AW_CStripLayoutButtons(320,200,168,8,8,12+AW_CSTRIP_INVENTORY_X+46,container,&o);assert(!o.button_row);
        assert(o.button[AW_CSTRIP_TAKE_ALL][0]==320-8-2*56-4 && o.button[AW_CSTRIP_CLOSE][0]==320-8-56);
        AW_CStripLayoutButtons(320,200,168,8,8,12+AW_CSTRIP_INVENTORY_X+46,share,&o);assert(!o.button_row);
        AW_CStripLayoutButtons(320,200,168,8,8,12+AW_CSTRIP_INVENTORY_X+46,body,&o);assert(o.button_row);
        assert(o.button[AW_CSTRIP_DISPOSE][2]==100 && o.button[AW_CSTRIP_DISPOSE][0]==320-8-56-4-56-4-100);
        AW_CStripLayoutButtons(376,240,200,8,8,12+AW_CSTRIP_INVENTORY_X+46,body,&o);assert(o.button_row);
        AW_CStripLayoutButtons(640,400,336,8,8,12+AW_CSTRIP_INVENTORY_X+46,body,&o);assert(!o.button_row);
        /* AW_CStripLayout: Close and Take All at the least width, beside the names */
        AW_CStripLayout(320,200,168,8,8,&o);
        assert(!o.button_row && o.button[AW_CSTRIP_CLOSE][2]==56 && o.button[AW_CSTRIP_TAKE_ALL][2]==56 && !o.button[AW_CSTRIP_DISPOSE][2]);
    }
    {   /* LOOT-WINDOW-LAYOUT-60: the two side names and the buttons for every width of title up to the widest that is not
         * shortened, on 320 x 200, 320 x 256 and 640 x 400, in both console fonts, with one, two and three buttons and the
         * share's: no two of them over each other, all inside the frame, a click on each name its own side. Widths of the
         * game's small font (book12); real names there: Mages' Guild Supply Chest 131, Fighters' Guild Equipment Chest 162
         * (the widest container), Morning-Star-Steals-Away-Clouds 167 (the widest of a person). */
        static const int screens[][3]={{320,200,168},{320,200,200},{320,256,224},{320,256,256},{640,400,336}};
        static const int fonts[][2]={{8,8},{4,6}};
        static const int kinds[4][AW_CSTRIP_BUTTONS]={{24,0,0},{24,39,0},{24,39,84},{24,1,0}};
        int s,f,k,b,t,room;aw_cstrip_layout_t o,before;
        assert(AW_CStripTitleRoom(320,46)==246);               /* no name of the game is shortened */
        for(s=0;s<5;s++)for(f=0;f<2;f++)for(k=0;k<4;k++){
            int w=screens[s][0],right=w-AW_CSTRIP_FRAME-4;
            room=AW_CStripTitleRoom(w,46);
            for(t=0;t<=room;t++){
                AW_CStripLayoutNames(w,screens[s][1],screens[s][2],fonts[f][0],fonts[f][1],t,46,kinds[k],&o);
                assert(o.left+t+AW_CSTRIP_NAME_GAP<=o.second_x && o.second_x+46<=right);      /* apart, in the frame */
                assert(AW_CSTRIP_SIDE_X(&o)>=o.left+t && AW_CSTRIP_SIDE_X(&o)<=o.second_x);    /* each name its own side */
                for(b=0;b<AW_CSTRIP_BUTTONS;b++)if(o.button[b][2]){      /* beside the names or in the row above them */
                    assert(o.button[b][0]>=AW_CSTRIP_FRAME && o.button[b][0]+o.button[b][2]<=right);
                    assert(o.button[b][0]>=o.second_x+46+2*AW_CSTRIP_GAP || o.button[b][1]+o.button[b][3]+AW_CSTRIP_GAP<=o.names_y);
                }
                assert(o.names_y+o.names_h+AW_CSTRIP_GAP<=o.cells_y && o.top>=0);
                /* a name that leaves the gap before the second name's usual place: every number as it always was */
                if(t<=AW_CSTRIP_INVENTORY_X-AW_CSTRIP_NAME_GAP){
                    AW_CStripLayoutButtons(w,screens[s][1],screens[s][2],fonts[f][0],fonts[f][1],
                                           12+AW_CSTRIP_INVENTORY_X+46,kinds[k],&before);
                    assert(o.second_x==12+124 && AW_CSTRIP_SIDE_X(&o)==12+120 && !memcmp(&o,&before,sizeof(o)));
                }
            }
        }
        /* by name, Take All and Close on 320: 116 the last width at the usual place; 122 the last beside the buttons;
         * from 123 the names have their own row, as a body's, and the strip is that row higher */
        AW_CStripLayoutNames(320,200,200,8,8,116,46,kinds[1],&before);assert(before.second_x==136 && !before.button_row);
        AW_CStripLayoutNames(320,200,200,8,8,122,46,kinds[1],&o);assert(o.second_x==142 && !o.button_row && o.top==before.top);
        AW_CStripLayoutNames(320,200,200,8,8,123,46,kinds[1],&o);assert(o.second_x==143 && o.button_row);
        AW_CStripLayoutNames(320,200,200,8,8,131,46,kinds[1],&o);assert(o.second_x==151 && o.button_row);
        assert(o.top==before.top-AW_CSTRIP_NAMES-AW_CSTRIP_GAP && o.cells_y==before.cells_y && o.keys_y==before.keys_y);
        AW_CStripLayoutNames(640,400,400,8,8,162,46,kinds[1],&o);assert(o.second_x==182 && !o.button_row);
    }
    /* CONTAINER-TAKE-CONFIRM-62: the take confirmation line (the original and OpenMW 0.51 show no text for a take; the
     * AmiWind name-label style says it), by example; and the strip's buttons are at least 56 wide and 24 high (the
     * label's room inside the frame: tests/aga_ui_clearance_test.c) */
    {
        char line[96];int n;
        n=AW_CStripTakeLine(line,sizeof(line),"Iron Sparksword",1,0,NULL,0);assert(!strcmp(line,"Took Iron Sparksword") && n==(int)strlen(line));
        AW_CStripTakeLine(line,sizeof(line),"Gold",8,0,NULL,0);assert(!strcmp(line,"Took Gold x 8"));
        AW_CStripTakeLine(line,sizeof(line),"Scroll of Icarian Flight",3,1,NULL,0);assert(!strcmp(line,"Took Scroll of Icarian Flight x 3 (stolen)"));
        AW_CStripTakeLine(line,sizeof(line),NULL,0,0,"Tarhiel",5);assert(!strcmp(line,"Took 5 items from Tarhiel"));
        AW_CStripTakeLine(line,sizeof(line),NULL,0,1,"Tarhiel",1);assert(!strcmp(line,"Took 1 item from Tarhiel (stolen)"));
        n=AW_CStripTakeLine(line,8,"A very long name",1,0,NULL,0);assert(n==7 && strlen(line)==7);   /* never past the buffer */
        assert(AW_CSTRIP_BUTTON_W==56 && AW_CSTRIP_TITLE==24);   /* 14 rows up to v0.0.76 (LOOT-WINDOW-LAYOUT-60) */
    }
    /* DIALOGUE-COMPANION-SHARE-MISSING-68 (v0.0.70; OpenMW 0.53 companionitemmodel.cpp 8-58, companionwindow.cpp
     * 193-206): the profit after a move, by example. Calvus Horatius starts at 0 with his 250 gold: the player takes
     * 100 gold (value 1 each) and his profit is -100; gives back a 40-drake sword: -60; takes 3 potions worth 15: -105;
     * gives 200 gold: 95. Closing asks only while his script keeps a profit and it is below 0. Before v0.0.70 no profit
     * was kept (these rules did not exist). */
    {
        int profit=0;
        profit=AW_CStripProfitAfter(profit,1,100,0);assert(profit==-100);
        profit=AW_CStripProfitAfter(profit,40,1,1);assert(profit==-60);
        profit=AW_CStripProfitAfter(profit,15,3,0);assert(profit==-105);
        assert(AW_CStripShareAsks(1,profit) && !AW_CStripShareAsks(0,profit));
        profit=AW_CStripProfitAfter(profit,1,200,1);assert(profit==95);
        assert(!AW_CStripShareAsks(1,profit) && !AW_CStripShareAsks(1,0));
        assert(AW_CStripProfitAfter(7,50,0,0)==7 && AW_CStripProfitAfter(7,0,9,1)==7);   /* nothing moved, a worthless thing */
    }
}
/* MAGIC-BOUND-ITEMS-NOT-GIVEN-72: the engine's refusal hook (aw_cast.c bound_drop), here the quill as the bound item */
extern const char *(*aw_inventory_bound_refusal)(const char *id);
const char *AW_InventoryBoundLine(const char *id);
static const char *bound_quill(const char *id){return strcmp(id,"misc_quill")?NULL:"You cannot drop summoned items!";}
int main(void){
    const char *name,*why;char weight[48],value[48],prompt[48];int owned,steal;
    rules();
    aw_ledger_on=1;AW_LedgerClear(&aw_ledger);AW_StateReset();
    /* unowned, unlocked: "E: Open" in white; the box names it without a lock line; E opens the strip */
    tables(0,1,0);level();
    assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,"Basket") && !owned && !weight[0]);
    assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && !steal && !strcmp(prompt,"E: Open"));
    assert(AW_InventoryUse()==0 && !opened);              /* no strip in this build: E does nothing */
    aw_container_open=fake_open;aw_container_lock=fake_lock;
    assert(AW_InventoryUse() && opened==CHEST && opened_owned==0);
    /* owned: "E: Open" drawn red (CONTAINER-STEAL-FLAG-CHECK-67; it read "E: Steal" before): opening is free, taking is
     * theft, the strip knows it is owned and says "E: Steal" in red there */
    tables(1,1,0);level();opened=0;
    assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && steal && !strcmp(prompt,"E: Open"));
    assert(AW_InventoryUse() && opened==CHEST && opened_owned==1);
    /* locked (level 50): "E: Open" (LOCK-TRAP-PROMPT-WORDS-75: the key first, the status line says it is locked;
     * before, "Locked"), still red (owned), the box's lock line, E opens nothing and says so; a script's Unlock opens it */
    tables(1,1,50);level();opened=0;
    assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && steal && !strcmp(prompt,"E: Open"));
    assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(weight,"Lock Level: 50"));
    assert(AW_InventoryUse() && !opened && subtitles==1 && !strcmp(last_subtitle,"Locked"));
    script_lock=0;
    assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && steal && !strcmp(prompt,"E: Open"));   /* owned: red */
    assert(AW_InventoryUse() && opened==CHEST);
    script_lock=-1;
    /* organic (flora): no prompt, E falls through to the harvest */
    tables(0,0,0);level();opened=0;
    assert(!AW_ItemPrompt(prompt,sizeof(prompt),&steal) && !AW_InventoryUse() && !opened);
    /* take and put through the container deltas: owned, the take is stolen from arrille */
    tables(1,1,0);level();
    assert(AW_ContainerCount(CHEST,"misc_quill")==3);
    {   /* LOOT-WINDOW-ITEM-PROPERTIES-60: the selected entry's kind, weight and value (the short words when narrow) */
        char line[96];
        assert(AW_InventoryPropertiesLine("misc_quill",60,line,sizeof(line)) && !strncmp(line,"Misc  Weight ",13) &&
               strstr(line,"  Value "));
        assert(AW_InventoryPropertiesLine("misc_quill",20,line,sizeof(line)) && !strncmp(line,"Misc  Wt ",9) &&
               (int)strlen(line)<=20);
        assert(!AW_InventoryPropertiesLine("no_such_item",60,line,sizeof(line)) && !line[0]);
    }
    assert(AW_ContainerTake(CHEST,"misc_quill",2,1,&why)==2);
    assert(AW_ContainerCount(CHEST,"misc_quill")==1 && AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==2);
    assert(AW_LedgerStolenCount(&aw_ledger,"misc_quill","arrille",0)==2);
    assert(AW_ContainerTake(CHEST,"misc_quill",5,1,&why)==1);                       /* stops at what it holds */
    assert(!AW_ContainerTake(CHEST,"misc_quill",1,1,&why) && !strcmp(why,"none"));
    assert(AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==3 && AW_LedgerStolenCount(&aw_ledger,"misc_quill","arrille",0)==3);
    /* put back: no stolen pair is added; more than carried is refused with nothing changed */
    assert(AW_ContainerPut(CHEST,"misc_quill",1,&why)==1);
    assert(AW_ContainerCount(CHEST,"misc_quill")==1 && AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==2);
    assert(!AW_ContainerPut(CHEST,"misc_quill",5,&why) && !strcmp(why,"carry") && AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==2);
    /* a bound item is put in no container (OpenMW 0.53 mwgui/itemtransfer.hpp 33-36): refused, nothing changed */
    aw_inventory_bound_refusal=bound_quill;
    assert(AW_InventoryBoundLine("misc_quill") && !AW_InventoryBoundLine("misc_other") && !AW_InventoryBoundLine(NULL));
    assert(!AW_ContainerPut(CHEST,"misc_quill",1,&why) && !strcmp(why,"bound"));
    assert(AW_ContainerCount(CHEST,"misc_quill")==1 && AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==2);
    aw_inventory_bound_refusal=NULL;
    assert(!AW_InventoryBoundLine("misc_quill"));
    assert(!AW_ContainerTake(CHEST,"no_such_item",1,0,&why) && !strcmp(why,"item"));
    /* the change is the world change list's: kept across a new map (read again) */
    level();assert(AW_ContainerCount(CHEST,"misc_quill")==1);
    /* an unowned take marks nothing stolen */
    AW_LedgerClear(&aw_ledger);AW_StateReset();tables(0,1,0);level();
    assert(AW_ContainerTake(CHEST,"misc_quill",3,0,&why)==3 && !aw_ledger.stolen_count);
    assert(AW_ContainerCount(CHEST,"misc_quill")==0);
    /* the last one put away is no longer worn: an equipped item put in is unequipped */
    strcpy(aw_state.inventory.equipped[AW_SLOT_RIGHT],"misc_quill");
    assert(AW_ContainerPut(CHEST,"misc_quill",3,&why)==3 && !aw_state.inventory.equipped[AW_SLOT_RIGHT][0]);
    AW_LedgerClear(&aw_ledger);
    puts("aga_container_strip_test ok");
    return 0;
}
