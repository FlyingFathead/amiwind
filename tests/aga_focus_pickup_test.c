/* SPDX-License-Identifier: GPL-3.0-only
 * PICKUP-PLACED-58: the activate key's own path on a placed item in a room (AW_InventoryUse, which the scene's use
 * reaches after the opening's story objects): the real focus table (an AWF2 file), the real item table (AWI2), the
 * real aim, reach and take. The take goes to the object state only when the room draws the item (an edict with its
 * reference or a CHIM room placement); a compiled room that leaves the item out shows no box and takes nothing
 * (INTERIOR-PLACED-ITEMS-47, the Census Office). */
#include "quakedef.h"
#include "aw_inventory.h"
#include "aw_ledger.h"
#include "aw_detect.h"
#include <assert.h>
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;
static client_t client;
static edict_t entities[8];
static model_t world,world2;
char *pr_strings;
static char strings[16];
static int room_draws,taken,take_reference,notices,disabled;
static byte focus_file[8+12+96+28],item_file[8+2*512],placed_file[8+16+2*48];
static int placed_size,focus_size=8+12+96;   /* AWF2: the rows alone; AWF3 (CELL-CHANGES-59): the owners list too */
static void put32(byte *p,unsigned long v);
static const char hud_text[]="iMaxActivateDist 192\nsWeight Weight\nsValue Value\nsTake Grab\n";
#define QUILL 406347u
void Con_Printf(char *format,...){(void)format;}
void CDAudio_Update(void){}
void S_ExtraUpdate(void){}
edict_t *EDICT_NUM(int i){assert(i>=0 && i<8);return &entities[i];}
/* CENSUS-CRAB-PLATE-FOCUS-66: edicts 2 and 3 carry the references in refs[] (the census office's brush items, each an
 * edict of its own with its aw_ref) while ref_edicts is set; every other field lookup finds nothing */
static eval_t refs[8];static int ref_edicts;
eval_t *GetEdictFieldValue(edict_t *e,char *field){
    int n=(int)(e-entities);
    if(ref_edicts && !strcmp(field,"aw_ref") && n>=2 && n<2+ref_edicts)return &refs[n];
    return NULL;
}
void *AW_TryMalloc(int size){return calloc(1,size);}
static int serve(const void *data,int size,FILE **file){
    *file=tmpfile();assert(*file);assert(fwrite(data,1,size,*file)==(size_t)size);rewind(*file);return size;
}
/* CENSUS-CRAB-PLATE-FOCUS-66: a focus table of two item rows (the silver plate and the crab meat on it) */
static byte stacked_file[8+12+2*96];static int stacked;
/* PLANT-PICK-DIRECT-DEFAULT-69: an AWF3 table of one room container row (a plant) with its contents list */
static byte plant_file[8+12+96+12+8+12+4+36];static int plant;
/* NAMED-ACTIVATOR-FOCUS-66: a named activator (a bed, 'N') and an item lying inside its measured box (a pillow) */
static byte bed_file[8+12+2*96];static int bed;
/* NIGHT-EYE-DETECT-NO-EFFECT-71: Detect Key's and Detect Enchantment's room (AWF3, 8 rows and DETECT_EXTRA more, two
 * containers' contents) and its own catalogue (four records) */
#define DETECT_EXTRA 14
static byte detect_file[8+12+(8+DETECT_EXTRA)*96+12+8+2*12+4+3*36],detect_items[8+4*512];static int detect,detect_size;
int COM_FOpenFile(char *name,FILE **file){
    *file=NULL;
    if(!strcmp(name,"focus.awf") && detect)return serve(detect_file,detect_size,file);
    if(!strcmp(name,"inventory/items.awi") && detect)return serve(detect_items,sizeof(detect_items),file);
    if(!strcmp(name,"focus.awf") && bed)return serve(bed_file,sizeof(bed_file),file);
    if(!strcmp(name,"focus.awf") && plant)return serve(plant_file,sizeof(plant_file),file);
    if(!strcmp(name,"focus.awf") && stacked)return serve(stacked_file,sizeof(stacked_file),file);
    if(!strcmp(name,"focus.awf"))return serve(focus_file,focus_size,file);
    if(!strcmp(name,"inventory/items.awi"))return serve(item_file,sizeof(item_file),file);
    if(!strcmp(name,"gfx/hud-settings.txt"))return serve(hud_text,sizeof(hud_text)-1,file);
    if(!strcmp(name,"progs/items/placed.awp") && placed_size)return serve(placed_file,placed_size,file);
    return -1;
}
/* WORLD-OBJECT-PLACEMENT-59: the placed item list (tools/prepare_item_models.py pack_placed) and the drawing side's
 * hooks (aw_placed.c in the game): what was offered, where and with which model. */
static int admitted,refuse_models;static unsigned admitted_ref;static float admitted_at[3],admitted_scale;static char admitted_stem[17];
static unsigned drawn_refs[8];   /* LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74: the reference each drawn number was given to */
static int fake_begin(void){admitted=0;memset(drawn_refs,0,sizeof(drawn_refs));return 1;}
static int fake_admit(unsigned reference,const char *stem,const float local[3],const float angles[3],float scale){
    (void)angles;if(refuse_models)return 0;
    admitted_ref=reference;memcpy(admitted_at,local,sizeof(admitted_at));admitted_scale=scale;strcpy(admitted_stem,stem);
    if(admitted+1<8)drawn_refs[admitted+1]=reference;
    return ++admitted;
}
/* the view ray against a drawn model: RAY_HIT for every one, or with by_ref set the distance of the reference's own
 * model (hit_refs[k] at hit_at[k], -1 a miss) */
static float ray_hit;static int ray_drawn,by_ref;static unsigned hit_refs[2];static float hit_at[2];
static float fake_ray(int drawn,const float *eye,const float *dir){
    int k;(void)eye;(void)dir;ray_drawn=drawn;
    if(!by_ref)return ray_hit;
    for(k=0;k<2;k++)if(drawn>0 && drawn<8 && drawn_refs[drawn]==hit_refs[k])return hit_at[k];
    return -1;
}
/* FOCUS-REACH-ITEM-ORIGIN-58: a stand-in for chim_room.c ChimRoom_RayRef (where the view ray enters the quill's drawn
 * placement box in the room, map units along the ray; -1 a miss) */
static float room_hit;
static float fake_room_ray(unsigned reference,const float *eye,const float *dir){
    (void)eye;(void)dir;return reference==QUILL?room_hit:-1;
}
static void placed_table(unsigned reference){
    byte *row=placed_file+8+16;float v[6]={80,0,116,0,90,0};int k;unsigned long bits;
    memset(placed_file,0,sizeof(placed_file));memcpy(placed_file,"AWP1",4);put32(placed_file+4,1);
    put32(placed_file+8,763);put32(placed_file+12,0);put32(placed_file+16,1);put32(placed_file+20,1);
    put32(row,reference);row[4]=0;row[5]=0;row[6]=0x00;row[7]=0x18;          /* model row 0, scale 0x1800 = 1.5 */
    for(k=0;k<6;k++){memcpy(&bits,&v[k],4);put32(row+8+4*k,bits);}
    memcpy(row+32,"0123456789abcdef",16);placed_size=8+16+48;
}
/* LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74: the placed list drawing FIRST then SECOND (the stacked table's two rows; where the
 * list puts them is the drawing side's, the stand-in ray reads only the reference) */
static void placed_pair(unsigned first,unsigned second){
    unsigned refs_of[2];byte *row;float v[6];int k,n;unsigned long bits;
    refs_of[0]=first;refs_of[1]=second;
    memset(placed_file,0,sizeof(placed_file));memcpy(placed_file,"AWP1",4);put32(placed_file+4,1);
    put32(placed_file+8,763);put32(placed_file+12,0);put32(placed_file+16,2);put32(placed_file+20,1);
    for(n=0;n<2;n++){
        row=placed_file+8+16+48*n;v[0]=(float)(80+2*n);v[1]=0;v[2]=112;v[3]=0;v[4]=0;v[5]=0;
        put32(row,refs_of[n]);row[6]=0x00;row[7]=0x10;                      /* scale 0x1000 = 1 */
        for(k=0;k<6;k++){memcpy(&bits,&v[k],4);put32(row+8+4*k,bits);}
        memcpy(row+32,"0123456789abcdef",16);
    }
    placed_size=sizeof(placed_file);
}
int AW_WorldToSource(const char *name,const float *local,float *out){(void)name;(void)local;(void)out;return 0;}
int AW_SourceToWorld(const char *name,const float *in,float *local){(void)name;(void)in;(void)local;return 0;}
void AW_MwscriptRoomShift(float shift[3]){shift[0]=shift[1]=shift[2]=0;}
int AW_ObjectDisabled(unsigned reference){return disabled && reference==QUILL;}
int AW_ObjectTake(unsigned reference,int stolen){(void)stolen;take_reference=(int)reference;taken++;disabled=1;return 1;}
static unsigned draws_also;   /* v0.0.70: one more reference the room draws (an expansion's item, by its stable id) */
/* NIGHT-EYE-DETECT-NO-EFFECT-71: the room draws every item row (a CHIM room places all of its own) */
static int draws_every;
int ChimRoom_Has(unsigned reference){
    return room_draws && (draws_every || reference==QUILL || (draws_also && reference==draws_also));
}
/* PLANT-PICK-DIRECT-DEFAULT-69: a plant's pick says what it took, as the mushrooms' ("Picked up 2 Quill Pen.") */
static char picked_line[128];static int picked_lines;
void AW_UIPickupNotice(const char *name,double duration){
    (void)duration;
    if(!strncmp(name,"Picked up ",10)){strcpy(picked_line,name);picked_lines++;return;}
    assert(!strcmp(name,"Quill Pen") || !strcmp(name,"Candle"));notices++;
}
static int subtitles;   /* only the locked container's line (DOOR-TRAPS-NOT-SPRUNG-55 check) */
void AW_UISubtitle(const char *speaker,const char *text,double duration){(void)speaker;(void)duration;assert(!strcmp(text,"Locked"));subtitles++;}
void AW_CombatEquipmentChanged(void){}
void ED_Free(edict_t *e){(void)e;assert(0);}   /* a dropped item's edict: none here */
/* the world change list's drops (CELL-CHANGES-59) are read at every map too: none here, so none is ever shown */
edict_t *ED_Alloc(void){assert(0);return NULL;}
char *ED_NewString(char *s){(void)s;assert(0);return NULL;}
void SV_LinkEdict(edict_t *e,qboolean triggers){(void)e;(void)triggers;assert(0);}
model_t *Mod_ForName(char *name,qboolean crash){(void)name;(void)crash;assert(0);return NULL;}
void *Cache_Check(cache_user_t *c){(void)c;assert(0);return NULL;}
int SV_PointContents(vec3_t p){(void)p;assert(0);return 0;}
/* CENSUS-CRAB-PLATE-FOCUS-66: the view trace (the whole reach, 48 map units from the eye) meets edict view_entity at
 * view_fraction when it is set; a sight test to a row's origin (about 20 units) and everything else are clear */
static int view_entity;static float view_fraction;
/* CENSUS-SHELF-PLATE-BAKED-67: furniture (edict view_entity) whose collision hull holds an item: the trace past it
 * (passing it over) meets edict inner_entity at inner_fraction, and while holder_blocks is set the sight test to a
 * row's origin meets the furniture half way (its hull in front of the item) */
static int inner_entity,holder_blocks;static float inner_fraction;
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *pass){
    trace_t tr;vec3_t d;(void)mins;(void)maxs;(void)type;
    memset(&tr,0,sizeof(tr));tr.fraction=1;VectorCopy(end,tr.endpos);
    VectorSubtract(end,start,d);
    if(view_entity && pass==&entities[view_entity]){
        if(inner_entity && DotProduct(d,d)>40*40){
            tr.fraction=inner_fraction;tr.ent=&entities[inner_entity];VectorMA(start,inner_fraction,d,tr.endpos);}
        return tr;
    }
    if(view_entity && DotProduct(d,d)>40*40){tr.fraction=view_fraction;tr.ent=&entities[view_entity];}
    else if(view_entity && holder_blocks){tr.fraction=.5f;tr.ent=&entities[view_entity];}
    return tr;
}
static void put32(byte *p,unsigned long v){p[0]=(byte)v;p[1]=(byte)(v>>8);p[2]=(byte)(v>>16);p[3]=(byte)(v>>24);}
/* One room (cell 763), one item row: the Quill Pen at game units (80,0,116), map (20,0,29): 20 units ahead of the
 * eye at (0,0,29), inside the 48-unit reach. */
static void tables(void){
    byte *row=focus_file+8+12;float weight=.1f;unsigned long bits;
    memset(focus_file,0,sizeof(focus_file));memset(item_file,0,sizeof(item_file));
    memcpy(focus_file,"AWF2",4);put32(focus_file+4,1);
    put32(focus_file+8,763);put32(focus_file+12,0);put32(focus_file+16,1);
    row[0]='I';row[1]=1;put32(row+4,QUILL);put32(row+8,80);put32(row+12,0);put32(row+16,116);
    memcpy(&bits,&weight,4);put32(row+20,bits);put32(row+24,1);memcpy(row+28,"Quill Pen",9);memcpy(row+64,"misc_quill",10);
    /* the item table, ids ascending: a carryable light (PRISON-SHIP-ITEMS-TAKEABLE-65: the candle, flagged a light),
     * then the quill */
    memcpy(item_file,"AWI2",4);put32(item_file+4,2);
    memcpy(item_file+8,"light_com_candle_02",19);memcpy(item_file+8+64,"Candle",6);put32(item_file+8+160,AW_INV_MISC);
    put32(item_file+8+168,1);put32(item_file+8+172,bits);put32(item_file+8+180,AW_INV_LIGHT);
    put32(item_file+8+164,128);put32(item_file+8+504,600);     /* its radius and burn time (a light's catalogue row) */
    memcpy(item_file+8+512,"misc_quill",10);memcpy(item_file+8+512+64,"Quill Pen",9);
    put32(item_file+8+512+160,AW_INV_MISC);put32(item_file+8+512+168,1);put32(item_file+8+512+172,bits);
}
/* CENSUS-CRAB-PLATE-FOCUS-66: the census office's back-room table as the table holds it: the owned Silverware Plate
 * (reference PLATE, row 0) and the crab meat lying on it (CRAB, row 1), their centres half a game unit apart (the
 * original data: 580.2 and 580.7); here 20 and 20.5 map units ahead of the eye, one unit under the crosshair line, so
 * the plate's origin is the nearer one. Both rows read "Quill Pen" with the quill's record, so the take path is the
 * quill's own; the reference taken tells them apart. */
#define PLATE 119580u
#define CRAB 454283u
static void stacked_tables(void){
    static const unsigned long refs_of[2]={PLATE,CRAB},x_of[2]={80,82};
    float weight=.1f;unsigned long bits;int k;
    memset(stacked_file,0,sizeof(stacked_file));
    memcpy(stacked_file,"AWF2",4);put32(stacked_file+4,1);
    put32(stacked_file+8,763);put32(stacked_file+12,0);put32(stacked_file+16,2);
    memcpy(&bits,&weight,4);
    for(k=0;k<2;k++){
        byte *row=stacked_file+8+12+96*k;
        row[0]='I';row[1]=1;put32(row+4,refs_of[k]);put32(row+8,x_of[k]);put32(row+12,0);put32(row+16,112);
        put32(row+20,bits);put32(row+24,1);memcpy(row+28,"Quill Pen",9);memcpy(row+64,"misc_quill",10);
    }
}
/* NAMED-ACTIVATOR-FOCUS-66: room 763, the bed BED ('N', no action) centred at game units (80,0,116), map (20,0,29),
 * its box half (40,60,40) game units, map (10,15,10), unturned: met 10 map units ahead; the quill (QUILL, 'I') lying in
 * it at game (100,0,116), map 25 units ahead, on the crosshair line. ITEM_FIRST: the quill's row comes first. */
#define BED 205233u
static void bed_table(int item_first){
    static const float box[7]={40,60,40,1,0,0,0};
    byte *p=bed_file,*b=bed_file+8+12+96*(item_first?1:0),*q=bed_file+8+12+96*(item_first?0:1);
    float weight=.1f;unsigned long bits;int k;
    memset(bed_file,0,sizeof(bed_file));memcpy(p,"AWF2",4);put32(p+4,1);put32(p+8,763);put32(p+12,0);put32(p+16,2);
    b[0]='N';put32(b+4,BED);put32(b+8,80);put32(b+12,0);put32(b+16,116);memcpy(b+28,"Bed",3);
    for(k=0;k<7;k++){memcpy(&bits,&box[k],4);put32(b+64+4*k,bits);}
    memcpy(&bits,&weight,4);
    q[0]='I';q[1]=0;put32(q+4,QUILL);put32(q+8,100);put32(q+12,0);put32(q+16,116);put32(q+20,bits);put32(q+24,1);
    memcpy(q+28,"Quill Pen",9);memcpy(q+64,"misc_quill",10);
    bed=1;
}
/* NAMED-ACTIVATOR-FOCUS-66: the same table with a signpost's board ('N', box half 4 x 38 x 16 game units, 2 map units
 * thick, unturned) at the bed's place and a bush ('C' that opens, its record id in its id field: no box, aimed at its
 * point) at game (82,8,116), map (20.5,2,29): 2 units off the crosshair line, its nearest point on the ray inside the
 * board's thickness (19..21). BUSH_FIRST: the bush's row comes first. */
#define BUSH 476141u
static void board_plant_table(int bush_first){
    static const float box[7]={4,38,16,1,0,0,0};
    byte *b=bed_file+8+12+96*(bush_first?1:0),*q=bed_file+8+12+96*(bush_first?0:1);unsigned long bits;int k;
    bed_table(0);memset(bed_file+8+12,0,2*96);
    b[0]='N';put32(b+4,BED);put32(b+8,80);put32(b+12,0);put32(b+16,116);memcpy(b+28,"Pelagiad (back road)",20);
    for(k=0;k<7;k++){memcpy(&bits,&box[k],4);put32(b+64+4*k,bits);}
    q[0]='C';q[1]=0;q[2]=1;put32(q+4,BUSH);put32(q+8,82);put32(q+12,8);put32(q+16,116);
    memcpy(q+28,"Roobrush",8);memcpy(q+64,"flora_roobrush_01",17);
}
/* PLANT-PICK-DIRECT-DEFAULT-69: the plant at the quill's place (reference QUILL, room 763), unowned, its row's action
 * ACTION (tools/prepare_focus.py: 1 opens, +16 the AmiWind pick, +32 stays drawn), its record holding two of
 * misc_quill (the item table's "Quill Pen"): AWF3, the rows, an empty owners list, the AWC1 contents list */
static void plant_table(int action){
    byte *p=plant_file,*row=plant_file+8+12;
    memset(plant_file,0,sizeof(plant_file));memcpy(p,"AWF3",4);put32(p+4,1);put32(p+8,763);put32(p+12,0);put32(p+16,1);
    row[0]='C';row[1]=0;row[2]=(byte)action;put32(row+4,QUILL);put32(row+8,80);put32(row+12,0);put32(row+16,116);
    memcpy(row+28,"Comberry Bush",13);memcpy(row+64,"flora_comberry_01",17);
    p=row+96;memcpy(p,"AWO1",4);put32(p+4,0);put32(p+8,0);
    p+=12;memcpy(p,"AWC1",4);put32(p+4,1);put32(p+8,QUILL);put32(p+12,0);p[16]=1;p[17]=0;p[18]=4;p[19]=0;
    put32(p+20,1);memcpy(p+24,"misc_quill",10);put32(p+24+32,2);
    plant=1;
}
/* NIGHT-EYE-DETECT-NO-EFFECT-71: one row of the detect room: KIND at game units X, Y, Z (map: a quarter), unowned, a
 * container's action 1 (it opens), ID its record */
static void detect_row(byte *row,int kind,unsigned reference,long x,long y,long z,const char *id){
    float weight=.1f;unsigned long bits;
    row[0]=(byte)kind;row[1]=0;row[2]=(byte)(kind=='C'?1:0);put32(row+4,reference);
    put32(row+8,(unsigned long)x);put32(row+12,(unsigned long)y);put32(row+16,(unsigned long)z);
    memcpy(&bits,&weight,4);put32(row+20,bits);put32(row+24,1);memcpy(row+28,"Thing",5);memcpy(row+64,id,strlen(id));
}
/* room 763, the player at map (0,0,16): a key (710001) 20 map units east, an enchanted ring (710002) 20 west, a plain
 * plate (710003) 20 north, a key flag on a clothing record (710004, refused: a key is a misc item) 20 south, a key
 * (710005) 1000 east, a key under the quill's reference (disabled while the fixture's take has disabled it) 14 away; a
 * chest (710010) 24 above holding an enchanted ring and a key, a crate (710011) 14 away holding three plates; EXTRA
 * plates around the player at about 30 to 40, the last of them a key */
static void detect_table(int extra){
    static const char *const ids[6]={"detect_key","detect_ring","detect_plain","detect_bad_key","detect_key","detect_key"};
    static const unsigned refs_of[6]={710001,710002,710003,710004,710005,QUILL};
    static const long places[6][3]={{80,0,64},{-80,0,64},{0,80,64},{0,-80,64},{4000,0,64},{40,40,64}};
    byte *p=detect_file,*row=detect_file+8+12;int k,rows=8+extra;
    memset(detect_file,0,sizeof(detect_file));memcpy(p,"AWF3",4);put32(p+4,1);put32(p+8,763);put32(p+12,0);put32(p+16,rows);
    for(k=0;k<6;k++)detect_row(row+96*k,'I',refs_of[k],places[k][0],places[k][1],places[k][2],ids[k]);
    detect_row(row+96*6,'C',710010,0,0,160,"chest_small_01");
    detect_row(row+96*7,'C',710011,-40,-40,64,"crate_01");
    for(k=0;k<extra;k++)detect_row(row+96*(8+k),'I',720000+k,8*k,120,64,k==extra-1?"detect_key":"detect_plain");
    p=row+96*rows;memcpy(p,"AWO1",4);put32(p+4,0);put32(p+8,0);
    p+=12;memcpy(p,"AWC1",4);put32(p+4,2);
    put32(p+8,710010);put32(p+12,0);p[16]=2;p[17]=0;p[18]=0;p[19]=0;
    put32(p+20,710011);put32(p+24,2);p[28]=1;p[29]=0;p[30]=0;p[31]=0;
    put32(p+32,3);p+=36;
    memcpy(p,"detect_ring",11);put32(p+32,1);memcpy(p+36,"detect_key",10);put32(p+36+32,1);
    memcpy(p+72,"detect_plain",12);put32(p+72+32,3);
    detect_size=(int)(p+108-detect_file);detect=1;
}
/* the catalogue, ids ascending: a key flag on a clothing record (refused), a key (misc, the key flag), a plate (misc), a
 * ring (clothing) naming an enchantment */
static void detect_catalogue(void){
    static const char *const ids[4]={"detect_bad_key","detect_key","detect_plain","detect_ring"};
    static const unsigned long category[4]={AW_INV_CLOTHING,AW_INV_MISC,AW_INV_MISC,AW_INV_CLOTHING};
    static const unsigned long flags[4]={AW_INV_KEY,AW_INV_KEY,0,0};
    float weight=.1f;unsigned long bits;int k;
    memset(detect_items,0,sizeof(detect_items));memcpy(detect_items,"AWI2",4);put32(detect_items+4,4);
    memcpy(&bits,&weight,4);
    for(k=0;k<4;k++){
        byte *row=detect_items+8+512*k;
        memcpy(row,ids[k],strlen(ids[k]));memcpy(row+64,"Thing",5);put32(row+160,category[k]);
        put32(row+168,1);put32(row+172,bits);put32(row+180,flags[k]);
    }
    memcpy(detect_items+8+512*3+312,"detect_enchantment",18);
}
/* the server's spawn of a map (sv_main.c): the focus table is read again whatever map pointer comes next (level()'s
 * two maps alternate, so a level() after one that was never read would find the older map's rows still held) */
void AW_FocusServerReset(void);
/* what AW_InventoryDetect handed over */
static unsigned detect_refs[32];static int detect_has[32],detect_seen;static float detect_at[32][3];
static void detect_visit(void *context,const float place[3],unsigned reference,int has){
    (void)context;assert(detect_seen<32);
    detect_refs[detect_seen]=reference;detect_has[detect_seen]=has;
    memcpy(detect_at[detect_seen],place,sizeof(detect_at[0]));detect_seen++;
}
static int detect_call(float range,int want,unsigned long seen[4]){
    detect_seen=0;
    return AW_InventoryDetect(entities[1].v.origin,range,want,detect_visit,NULL,seen);
}
extern int (*aw_plant_pick_amiwind)(void);
const char *AW_PlacedPlantHint(int *owned);
/* aw_inventory.c, declared there and by their callers: the aimed placed row's reference (dbg interact), where the ray
 * meets a placed-list item's model (LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74) */
unsigned AW_PlacedAimReference(void);
float AW_PlacedRayRef(unsigned reference,const float *eye,const float *dir);
extern void (*aw_plant_pick_sound)(void);
extern int (*aw_plant_hide)(unsigned reference,int hide);
static int pick_sounds,plant_hides,plant_original;static unsigned hidden_ref;
static int plant_mode(void){return !plant_original;}
static void plant_sound(void){pick_sounds++;}
static int plant_hide_stand_in(unsigned reference,int hide){assert(hide==1);hidden_ref=reference;plant_hides++;return 1;}
static void level(int draws){
    static model_t *next;
    memset(&sv,0,sizeof(sv));memset(&svs,0,sizeof(svs));memset(entities,0,sizeof(entities));AW_StateReset();
    pr_strings=strings;sv.active=1;sv.num_edicts=2;strcpy(sv.name,"census");svs.maxclients=1;svs.clients=&client;
    client.edict=&entities[1];entities[1].v.movetype=MOVETYPE_WALK;entities[1].v.origin[2]=16;entities[1].v.view_ofs[2]=13;
    /* a new map each time: the focus table is read again */
    next=next==&world?&world2:&world;
    world.entities=world2.entities="{\n\"classname\" \"worldspawn\"\n\"_aw_cell_int\" \"763\"\n}\n";
    sv.worldmodel=next;room_draws=draws;taken=take_reference=notices=disabled=0;
}
/* DOOR-TRAPS-NOT-SPRUNG-55: stand-ins for the trap (aw_hinged_door.c) and the strip (aw_cstrip.c) */
extern int (*aw_trap_spring)(unsigned reference);
extern int (*aw_container_open)(unsigned reference,const char *name,int owned);
static int trap_armed,springs,opens;
int AW_DoorFocusLines(int flags,int level,char *lock_line,char *trap_line,int size);   /* aw_inventory.c: a door's box */
static int trap_stand_in(unsigned reference){(void)reference;if(!trap_armed)return 0;trap_armed=0;springs++;return 1;}
/* FOCUS-BOX-NO-TRAPPED-WORD-75: the armed trap's spell for the focus lines (aw_hinged_door.c AW_TrapSpell) */
extern const char *(*aw_trap_armed)(unsigned reference);
static const char *armed_stand_in(unsigned reference){(void)reference;return trap_armed?"trap_spell":NULL;}
/* TELEKINESIS-EFFECT-73: the reach the effect adds (aw_scene.c gives it with the frame's focus in the game) and the trap
 * of a container opened at range (aw_hinged_door.c: it goes off at the container) */
void AW_InventoryReachExtra(float extra);
extern int (*aw_trap_spring_far)(unsigned reference);
static int springs_far;
static int trap_far_stand_in(unsigned reference){(void)reference;if(!trap_armed)return 0;trap_armed=0;springs_far++;return 1;}
/* LOCKED-CONTAINERS-NEVER-OPEN-67: a stand-in for the doors' lock rule (aw_hinged_door.c container_lock_pass) */
extern int (*aw_lock_pass)(unsigned reference,const char *key);
static int pass_answer,passes;static unsigned pass_ref;
static int pass_stand_in(unsigned reference,const char *key){(void)key;passes++;pass_ref=reference;return pass_answer;}
/* LOCK-TRAP-PROMPT-WORDS-75: the player's use the lock refused, as aw_security.c is told it */
extern void (*aw_container_lock_refused)(unsigned reference);   /* aw_inventory.c (aw_security.h) */
/* PROMPT-KEYS-BOUND-75: aw_textdef.c's use prompt (checked itself in tests/aga_textdef_keys_test.c): USE_KEY the key
 * bound to the use command now; 0 when the line does not fit, as the real one */
static const char *use_key="E";
int AW_TextUsePrompt(const char *word,char *out,int size){
    if(!out || size<1)return 0;
    out[0]=0;
    if(!word || !*word || (int)(strlen(use_key)+2+strlen(word))>=size)return 0;
    snprintf(out,(size_t)size,"%s: %s",use_key,word);return 1;
}
static int refusals;static unsigned refused_ref;
static void refused_stand_in(unsigned reference){refusals++;refused_ref=reference;}
static int open_stand_in(unsigned reference,const char *name,int owned){(void)reference;(void)name;(void)owned;opens++;return 1;}
/* CONTAINER-SCRIPT-ACTIVATE-67: a stand-in for the scripts' hold on an object's use (aw_mwhost.c object_intercept) */
static int intercept_answer,intercepts;static unsigned intercept_ref;
static int intercept_stand_in(unsigned reference){intercepts++;intercept_ref=reference;return intercept_answer;}
/* ROOM-SCRIPTED-ACTIVATOR-NO-USE-68: a stand-in for "its script would take the use" (aw_mwhost.c object_takes_use) */
extern int (*aw_inventory_takes_use)(unsigned reference);
static int takes_use_stand_in(unsigned reference){(void)reference;return 1;}
static int reader_opened;
static int fake_reader(unsigned reference){reader_opened=(int)reference;return 1;}
/* PRISON-SHIP-ITEMS-TAKEABLE-65: the Inventory window not allowed / allowed (aw_story.c AW_StoryInventoryAllowed) */
static int not_allowed(void){return 0;}
static int allowed(void){return 1;}
/* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69: a stand-in for the werewolf form's one refusal (aw_crime.c AW_CrimeWerewolfRefuse):
 * refused while were_form is set, each refusal counted with its kind */
static int were_form,were_asked;static char were_kind[16];
int AW_CrimeWerewolfRefuse(const char *what){
    if(!were_form)return 0;
    were_asked++;snprintf(were_kind,sizeof(were_kind),"%s",what);return 1;
}
int main(void){
    const char *name;char weight[48],value[48];int owned;
    /* PLACED-PIT-AXE-NO-FOCUS-61: the ray against a placed model's box (mathlib.c AW_RayAliasBox): an axe 20 units long
     * along its model x, turned 90 degrees (lying along world y), the margin 1; looked at from straight above */
    {float origin[3]={100,0,0},angles[3]={0,90,0},mins[3]={0,-1,-1},maxs[3]={20,1,1},down[3]={0,0,-1};
     float above[3]={100,10,10},beside[3]={100,-10,10},far_end[3]={100,30,10},side[3]={110,10,0},along[3]={-1,0,0};float t;
     t=AW_RayAliasBox(origin,angles,1,mins,maxs,1,above,down);assert(t>7.99f && t<8.01f);        /* its middle: hit */
     assert(AW_RayAliasBox(origin,angles,1,mins,maxs,1,beside,down)<0);                           /* behind its end */
     assert(AW_RayAliasBox(origin,angles,1,mins,maxs,1,far_end,down)<0);                          /* past its tip */
     t=AW_RayAliasBox(origin,angles,2,mins,maxs,1,far_end,down);assert(t>6.99f && t<7.01f);       /* scaled 2: hit */
     t=AW_RayAliasBox(origin,angles,1,mins,maxs,1,side,along);assert(t>7.99f && t<8.01f);         /* from the side */
     assert(AW_RayAliasBox(origin,angles,1,mins,maxs,1,origin,down)==0);}                         /* the eye inside */
    tables();
    /* the room draws the quill: the box, then E takes it once into the inventory */
    level(1);
    assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,"Quill Pen") && owned==1);
    /* INFO-BOX-TEXT-CUT-62: a door's name longer than the 35-byte name field goes on in the row's id field: the maintainer's
     * two doors, whole ("...Excise Offic" and "...: Apoth" were the cut ones); an older file (empty id field) reads as written */
    {
     static const struct {const char *head,*tail,*whole;} doors[]={
      {"Seyda Neen, Census and Excise Offic","e","Seyda Neen, Census and Excise Office"},
      {"Suran, Ibarnadad Assimarari: Apothe","cary","Suran, Ibarnadad Assimarari: Apothecary"},
      {"Short Door","","Short Door"}};
     int d;
     for(d=0;d<3;d++){
      byte *row=focus_file+8+12;
      tables();memset(row+28,0,36+32);row[0]='D';row[1]=0;memcpy(row+28,doors[d].head,strlen(doors[d].head));
      memcpy(row+64,doors[d].tail,strlen(doors[d].tail));
      level(1);
      if(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned))fprintf(stderr,"door %d: no focus row\n",d),assert(0);
      if(strcmp(name,doors[d].whole))fprintf(stderr,"door %d: name '%s'\n",d,name),assert(0);
      /* PRISON-SHIP-ITEMS-TAKEABLE-65: a door keeps its name before the papers */
      aw_object_labels=not_allowed;
      assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,doors[d].whole));
      aw_object_labels=NULL;
      /* the same row in a file without the continuation: the name as written */
      memset(row+64,0,32);level(1);
      assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,doors[d].head));
     }
     tables();level(1);
    }
    /* SIGNPOST-NAMES-MISSING-65: a named board ('N' row: the board's centre, its box and angles in the id field,
     * tools/prepare_focus.py) shows its name when the view ray meets its box: a board 76 x 32 game units (map 19 x 8)
     * face on, 20 map units ahead. Turned 20 degrees (7 units off its centre, past the near-the-origin test) it still
     * shows; turned 30 degrees (11 units off, past its half width of 9.5) not. It has no prompt and E takes nothing. */
    {
     byte *row=focus_file+8+12;float box[7]={4,38,16,1,0,0,0};unsigned long bits;int k;char prompt[48];int steal=-1;
     (void)AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned);   /* read on this map: the next map reads again */
     tables();memset(row+20,0,96-20);row[0]='N';row[1]=0;row[2]=0;memcpy(row+28,"Pelagiad (back road)",20);
     for(k=0;k<7;k++){memcpy(&bits,&box[k],4);put32(row+64+4*k,bits);}
     level(1);
     assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,"Pelagiad (back road)") &&
            !weight[0] && !value[0] && !owned);
     assert(!AW_ItemPrompt(prompt,sizeof(prompt),&steal));
     /* NAMED-ACTIVATOR-FOCUS-66: the board takes part in the frame's one focus at its distance, its near face 19 map
      * units out (before: -1, so a person, a door or a plant met behind or beside it took the focus, the title and E);
      * a board's box is its own shape (2 map units thick), so nothing stands in it; and E is spent on it: nothing is
      * taken, and its script's OnActivate is asked (before: E went on to whatever else was aimed) */
     {float d=AW_InventoryAimDistance();
      if(!(d>18.9f && d<19.1f))fprintf(stderr,"board distance %g\n",(double)d),assert(0);}
     assert(!AW_PlacedAimHolds(19.5f) && !AW_PlacedAimHolds(25.0f));
     assert(AW_InventoryUse() && !taken);
     aw_inventory_intercept=intercept_stand_in;intercept_answer=0;intercepts=0;
     assert(AW_InventoryUse() && intercepts==1 && intercept_ref==QUILL && !taken);
     aw_inventory_intercept=NULL;intercepts=0;
     /* PRISON-SHIP-ITEMS-TAKEABLE-65: a named object that is not an item (a board here; the prison ship's hammock,
      * an activator of its own) shows no name before the papers */
     aw_object_labels=not_allowed;assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
     aw_object_labels=allowed;assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));aw_object_labels=NULL;
     entities[1].v.v_angle[1]=20;assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
     entities[1].v.v_angle[1]=30;assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
     entities[1].v.v_angle[1]=180;assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));   /* behind */
     entities[1].v.v_angle[1]=0;
     /* turned a quarter about z (the builder's quaternion w = z = sqrt(1/2)): seen edge on along the view, its 1-unit
      * thickness side on */
     box[3]=box[6]=0.70710678f;for(k=3;k<7;k++){memcpy(&bits,&box[k],4);put32(row+64+4*k,bits);}
     level(1);entities[1].v.v_angle[1]=20;assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
     entities[1].v.v_angle[1]=0;assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
     /* NAMED-ACTIVATOR-FOCUS-66: a box that holds the eye (100 game units along the view: map -5..45 around the eye at
      * 0) is not aimed, ahead or behind: its entry is 0 whatever the view and says nothing of where the object is
      * (before: aimed at 0, its name over everything the crosshair was on); one whose script takes the use is (the
      * Halls of Penumbra's ice wall, ROOM-SCRIPTED-ACTIVATOR-NO-USE-68) */
     box[0]=100;box[3]=1;box[4]=box[5]=box[6]=0;for(k=0;k<7;k++){memcpy(&bits,&box[k],4);put32(row+64+4*k,bits);}
     level(1);assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
     entities[1].v.v_angle[1]=180;assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
     entities[1].v.v_angle[1]=0;
     aw_inventory_takes_use=takes_use_stand_in;level(1);
     assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,"Pelagiad (back road)"));
     aw_inventory_takes_use=NULL;
     tables();level(1);
    }
    /* NAMED-ACTIVATOR-FOCUS-66: what lies inside a named activator's measured box (the quill on a bed, its box from the
     * floor to the canopy) is aimed over it, in either row order, as the original's ray meets the drawn quill first
     * (before: the bed's box entry, nearer, always won and the quill could not be taken from it); turned 15 degrees,
     * past the quill's line but still in the bed's box, the bed */
    {
     int order;
     (void)AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned);   /* read on this map: the next map reads again */
     for(order=0;order<2;order++){
      bed_table(order);level(1);
      if(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) || strcmp(name,"Quill Pen"))
          fprintf(stderr,"bed order %d: %s\n",order,name?name:"(none)"),assert(0);
     }
     entities[1].v.v_angle[1]=15;
     assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,"Bed"));
     /* the bed's box (20 map units deep) is coarse: a person or a door the ray meets in it, 20 units out, stands in it
      * and takes the focus from it (aw_scene.c focus_kind); 40 units out is past it */
     {float d=AW_InventoryAimDistance();
      if(!(d>10 && d<11))fprintf(stderr,"bed distance %g\n",(double)d),assert(0);}
     assert(AW_PlacedAimHolds(20.0f) && !AW_PlacedAimHolds(40.0f));
     entities[1].v.v_angle[1]=0;
     /* a thin named activator's box (a signpost's board, 2 map units thick) is the board itself: a bush beside the post
      * (a container aimed at its point, 2 units off the crosshair line, 20.5 out: its nearest point on the ray falls in
      * the board's thickness) does not stand in it, and the board keeps the focus in either row order */
     for(order=0;order<2;order++){
      board_plant_table(order);level(1);
      if(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) || strcmp(name,"Pelagiad (back road)"))
          fprintf(stderr,"board and bush order %d: %s\n",order,name?name:"(none)"),assert(0);
     }
     bed=0;tables();level(1);
    }
    /* OUTDOOR-CONTAINER-AIM-66: a container whose id field holds its measured box (tools/prepare_focus.py
     * CONTAINER_BOXES: an exterior one) is aimed at by that box: a sack 76 x 32 game units, 20 map units ahead, seen
     * 20 degrees off its centre (7 units, past the near-the-origin test's 6) still shows; 30 degrees off not. The same
     * container with its record id there (a room's, aimed at by the room ray, none here) shows only near its origin. */
    {
     byte *row=focus_file+8+12;float box[7]={4,38,16,1,0,0,0};unsigned long bits;int k;
     (void)AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned);
     tables();memset(row+20,0,96-20);row[0]='C';row[1]=0;row[2]=1;memcpy(row+28,"Sack",4);
     for(k=0;k<7;k++){memcpy(&bits,&box[k],4);put32(row+64+4*k,bits);}
     level(1);
     assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,"Sack"));
     entities[1].v.v_angle[1]=20;assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
     entities[1].v.v_angle[1]=30;assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
     entities[1].v.v_angle[1]=0;
     memset(row+64,0,32);memcpy(row+64,"com_sack_01",11);level(1);
     assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,"Sack"));
     entities[1].v.v_angle[1]=20;assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
     entities[1].v.v_angle[1]=0;
     /* DOOR-TRAPS-NOT-SPRUNG-55 (TRAPS-WHEN-OPENED-63): E on a trapped container springs the trap (its spell on the
      * player, aw_hinged_door.c AW_TrapSpring) and does not open it; the trap is used up, so the next E opens it. A
      * locked one says Locked and springs nothing (the original: the lock first). */
     aw_trap_spring=trap_stand_in;aw_container_open=open_stand_in;trap_armed=1;springs=opens=0;
     assert(AW_InventoryUse() && springs==1 && opens==0 && !trap_armed);
     assert(AW_InventoryUse() && springs==1 && opens==1);
     trap_armed=1;row[3]=50;level(1);
     assert(AW_InventoryUse() && springs==1 && opens==1 && trap_armed && subtitles==1);
     /* DOOR-TRAPS-NOT-SPRUNG-55: a door's box takes the same words as a container's (aw_scene.c with aw_hinged_door.c
      * AW_DoorFocus): locked with a level above 0 and trapped, both lines; locked by its key alone (level 0): no lock
      * line, as the original's tooltip; trapped only; neither: nothing */
     {char lock[48],trap[48];
      assert(AW_DoorFocusLines(3,50,lock,trap,sizeof(lock)) && !strcmp(lock,"Lock Level: 50") && !strcmp(trap,"Trapped"));
      assert(!AW_DoorFocusLines(1,0,lock,trap,sizeof(lock)) && !lock[0] && !trap[0]);
      assert(AW_DoorFocusLines(2,0,lock,trap,sizeof(lock)) && !lock[0] && !strcmp(trap,"Trapped"));
      assert(AW_DoorFocusLines(1,75,lock,trap,sizeof(lock)) && !strcmp(lock,"Lock Level: 75") && !trap[0]);
      assert(!AW_DoorFocusLines(0,0,lock,trap,sizeof(lock)) && !lock[0] && !trap[0]);}
     /* FOCUS-BOX-NO-TRAPPED-WORD-75: the AmiWind style's status line under the action line, one line in the game's
      * words (GMST sLocked, sTrapped; the maintainer's wording of 18 December 2026); a lock of no level (its key only):
      * "Locked"; too short a line: cut, never past it */
     {char line[48];
      assert(AW_FocusStateLine(1,50,line,sizeof(line)) && !strcmp(line,"Locked, level 50"));
      assert(AW_FocusStateLine(2,0,line,sizeof(line)) && !strcmp(line,"Trapped"));
      assert(AW_FocusStateLine(3,50,line,sizeof(line)) && !strcmp(line,"Locked, level 50, trapped"));
      assert(AW_FocusStateLine(1,0,line,sizeof(line)) && !strcmp(line,"Locked"));
      assert(AW_FocusStateLine(3,0,line,sizeof(line)) && !strcmp(line,"Locked, trapped"));
      assert(!AW_FocusStateLine(0,50,line,sizeof(line)) && !line[0]);
      assert(AW_FocusStateLine(3,100,line,12) && !strcmp(line,"Locked, lev"));
      /* the sack, locked at 50 with its trap armed: the Morrowind style's box lines and the AmiWind style's state, both
       * from the one row; its trap gone, the lock alone; an item (the quill below) none. Fails on the code before:
       * AW_PlacedFocusState and AW_FocusStateLine did not exist (the AmiWind style showed neither). */
      {int lv=-1;
       aw_trap_armed=armed_stand_in;trap_armed=1;
       assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,"Sack"));
       assert(!strcmp(weight,"Lock Level: 50") && !strcmp(value,"Trapped") && AW_PlacedFocusState(&lv)==3 && lv==50);
       trap_armed=0;
       assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(value,"") && AW_PlacedFocusState(&lv)==1);
       entities[1].v.v_angle[1]=30;
       assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !AW_PlacedFocusState(&lv) && !lv);
       entities[1].v.v_angle[1]=0;aw_trap_armed=NULL;}}
     /* LOCKED-CONTAINERS-NEVER-OPEN-67: the doors' way through a lock (aw_hinged_door.c through aw_lock_pass): when
      * it lets the player through (the key carried, god mode, dbg doorlocks off) the locked container opens (its trap
      * first, as unlocked: the key has disarmed it in the engine); when it refuses, Locked as before */
     trap_armed=0;aw_lock_pass=pass_stand_in;pass_answer=0;level(1);
     assert(AW_InventoryUse() && opens==1 && subtitles==2 && passes==1 && pass_ref==QUILL);
     pass_answer=1;level(1);
     assert(AW_InventoryUse() && opens==2 && subtitles==2 && passes==2);
     /* LOCK-TRAP-PROMPT-WORDS-75 (the maintainer's wording, 18 December 2026): the sack's action line, the key first and
      * one word: locked (its status line says so), locked and trapped, trapped alone: "E: Open" with nothing readied
      * (no key: this fixture has no area table; "E: Unlock" and the readied tools: tests/aga_security_test.c and
      * aga_security_glue_test.c). The player's E the lock refuses: its line and sound as before, then the lockpick's
      * readying (aw_container_lock_refused, aw_security.c); a script's Activate refused the same: never. Fails on the
      * code before: the line read "Locked" and no refusal went on. */
     {char prompt[40];int steal=1;
      pass_answer=0;level(1);
      assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && !strcmp(prompt,"E: Open") && !steal);
      aw_trap_armed=armed_stand_in;trap_armed=1;
      assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && !strcmp(prompt,"E: Open"));
      row[3]=0;level(1);
      assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && !strcmp(prompt,"E: Open"));
      trap_armed=0;aw_trap_armed=NULL;row[3]=50;level(1);
      aw_container_lock_refused=refused_stand_in;refusals=0;
      {int before=subtitles;
       assert(AW_InventoryUse() && opens==2 && refusals==1 && refused_ref==QUILL && subtitles==before+1);
       assert(AW_ContainerActivate(QUILL) && opens==2 && refusals==1 && subtitles==before+2);}
      aw_container_lock_refused=NULL;}
     aw_lock_pass=NULL;row[3]=0;
     /* CONTAINER-BRUSH-ROWS-67: a container drawn as a brush of its own (a compiled room's func_wall with its aw_ref:
      * the Imperial Prison Ship's, the census office's) keeps its row: aimed where the view ray meets that brush, also
      * turned 20 degrees off its origin (where the origin test misses), and E opens it; the courtyard barrel's brush
      * stays the opening's own (no box, E does nothing here) */
     ref_edicts=1;refs[2]._float=(float)QUILL;
     level(1);sv.num_edicts=3;view_entity=2;view_fraction=19.5f/48;
     assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,"Sack"));
     assert(AW_InventoryUse() && opens==3);
     level(1);sv.num_edicts=3;view_entity=2;view_fraction=21.0f/48;entities[1].v.v_angle[1]=20;
     assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,"Sack"));
     entities[1].v.v_angle[1]=0;
     put32(row+4,172851);refs[2]._float=172851.0f;
     level(1);sv.num_edicts=3;view_entity=2;view_fraction=19.5f/48;
     assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !AW_InventoryUse() && opens==3);
     put32(row+4,QUILL);ref_edicts=0;view_entity=0;
     /* CONTAINER-SCRIPT-ACTIVATE-67: a container whose script holds the use (aw_mwhost.c object_intercept, a stand-in
      * here) gives E to the script: nothing opens, no trap springs, no lock is asked. The script's Activate
      * (AW_ContainerActivate) is then the container's own use: the lock first, the trap, then the strip, and nothing
      * while the Inventory window is not allowed; 0 for a reference that is no container here. A script that does
      * not hold the use leaves E to the container, as before. */
     level(1);opens=springs=intercepts=0;trap_armed=0;aw_inventory_intercept=intercept_stand_in;intercept_answer=1;
     assert(AW_InventoryUse() && opens==0 && intercepts==1 && intercept_ref==QUILL);
     assert(AW_ContainerActivate(QUILL) && opens==1);
     assert(!AW_ContainerActivate(QUILL+1) && opens==1);
     trap_armed=1;assert(AW_InventoryUse() && springs==0 && opens==1 && trap_armed);     /* held: the trap waits */
     assert(AW_ContainerActivate(QUILL) && springs==1 && opens==1);                       /* Activate: the trap */
     assert(AW_ContainerActivate(QUILL) && springs==1 && opens==2);                       /* then the strip */
     row[3]=50;level(1);
     {int before=subtitles;
      assert(AW_InventoryUse() && subtitles==before && opens==2);                         /* held: no Locked line */
      assert(AW_ContainerActivate(QUILL) && subtitles==before+1 && opens==2);}            /* Activate: Locked */
     row[3]=0;level(1);
     aw_inventory_allowed=not_allowed;assert(AW_ContainerActivate(QUILL) && opens==2);aw_inventory_allowed=NULL;
     intercept_answer=0;assert(AW_InventoryUse() && opens==3 && intercepts==4);
     /* v0.0.70 (CONTAINER-SCRIPT-ACTIVATE-67, REF-IDENTITY-MERGED-MASTER-66): a Bloodmoon container's row names it by
      * the stable id (master 2 x 2^20 + number) and its script's Activate by its BIND row's merged number (2 x 2^22 +
      * number): a Stalhrim deposit of Kolbjorn Barrow, 2115707 / 8407163. The script's Activate opens it under either form
      * (before, the merged number found no row and the deposit stayed shut even with the pick); a number of another
      * container opens nothing. */
     put32(row+4,2115707ul);level(1);
     {int before=opens;
      assert(AW_ContainerActivate(8407163u) && opens==before+1);                         /* the script's form */
      assert(AW_ContainerActivate(2115707u) && opens==before+2);                         /* the row's own form */
      assert(!AW_ContainerActivate(8407164u) && !AW_ContainerActivate(2115708u) && opens==before+2);}
     put32(row+4,QUILL);
     aw_trap_spring=NULL;aw_container_open=NULL;
     tables();level(1);
     (void)AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned);   /* read on this map: the next map reads again */
     /* the same for an item of the expansion whose script passes the use on: taken under the row's own reference */
     put32(focus_file+8+12+4,2115707ul);draws_also=2115707u;level(1);
     (void)AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned);   /* this map's rows */
     assert(!AW_PlacedActivate(8407164u) && !taken);
     assert(AW_PlacedActivate(8407163u) && taken==1 && take_reference==2115707);
     put32(focus_file+8+12+4,QUILL);draws_also=0;tables();level(1);
     (void)AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned);
     /* and an item whose script holds the use is not taken by E (MWSCRIPT-MORE-57, the same hook) */
     intercept_answer=1;assert(AW_InventoryUse() && !taken && intercepts==5);
     aw_inventory_intercept=NULL;
    }
    /* STEAL-PROMPT-58: the owned quill reads "E: Steal" (drawn red); unowned it reads the GMST's "E: Take" */
    {char prompt[48];int steal=-1;
     assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && steal==1 && !strcmp(prompt,"E: Steal"));
     focus_file[8+12+1]=0;level(1);
     assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && steal==0 && !strcmp(prompt,"E: Grab"));
     /* the builder's action code: an owned readable book reads "E: Read" (red) once the reader exists, else E
      * takes it and the prompt says so; a magic scroll (take + scroll bit) is taken like any item */
     focus_file[8+12+1]=1;focus_file[8+12+2]=2|4;level(1);
     assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && steal==1 && !strcmp(prompt,"E: Steal"));
     aw_book_reader=fake_reader;
     assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && steal==1 && !strcmp(prompt,"E: Read"));
     focus_file[8+12+1]=0;focus_file[8+12+2]=2;level(1);
     assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && steal==0 && !strcmp(prompt,"E: Read"));
     focus_file[8+12+2]=1|8;level(1);
     assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && steal==0 && !strcmp(prompt,"E: Grab"));
     /* PROMPT-KEYS-BOUND-75: the use key moved to F: the prompt names it (before, a fixed "E: "); no room for it:
      * no prompt, never a cut one */
     use_key="F";
     assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && steal==0 && !strcmp(prompt,"F: Grab"));
     assert(!AW_ItemPrompt(prompt,6,&steal));
     use_key="E";
     /* BOOK-READER-58: E on a readable book opens the reader and takes nothing; the reader asks for its id and owner,
      * and its Take goes through the same take as E on an item (once) */
     {char id[33];int book_owned=-1;
      focus_file[8+12+1]=1;focus_file[8+12+2]=2|4;level(1);reader_opened=0;
      assert(AW_InventoryUse() && reader_opened==(int)QUILL && !taken);
      assert(AW_PlacedBook(QUILL,id,&book_owned) && !strcmp(id,"misc_quill") && book_owned==1);
      assert(!AW_PlacedBook(QUILL+1,id,&book_owned) && !id[0]);
      assert(AW_PlacedTake(QUILL) && taken==1 && take_reference==(int)QUILL && notices==1);
      assert(!AW_PlacedTake(QUILL) && taken==1);}
     aw_book_reader=NULL;focus_file[8+12+1]=1;focus_file[8+12+2]=0;level(1);}
    /* PRISON-SHIP-ITEMS-TAKEABLE-65: before the Inventory window is allowed (the release papers' EnableInventoryMenu)
     * the use key takes no item and no carryable light and opens no container (spent on nothing: the original's
     * NullAction); a book is read but not taken (its Take refused, as the original's book window hides it). Before
     * the papers (the prison ship's every deck: its bottles, its travel lantern, its crates; the dock, the
     * registration) no text overlay at all: no name and no action line, a book's included. From the papers on, the
     * inventory not yet allowed: the names show, no action line but a book's "E: Read". With the flag set all four
     * work */
    {char prompt[48];int steal=-1;byte *row=focus_file+8+12;
     aw_inventory_allowed=not_allowed;aw_object_labels=not_allowed;level(1);          /* the ship, before the papers */
     assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));                 /* an item: no name */
     assert(!AW_ItemPrompt(prompt,sizeof(prompt),&steal));                            /* nor an action line */
     assert(AW_InventoryUse() && !taken && AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==0);   /* and not taken */
     row[2]=2;aw_book_reader=fake_reader;reader_opened=0;level(1);                      /* a book: read, not taken */
     assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !AW_ItemPrompt(prompt,sizeof(prompt),&steal));
     assert(AW_InventoryUse() && reader_opened==(int)QUILL && !taken);
     assert(!AW_PlacedTake(QUILL) && !taken && AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==0);
     aw_object_labels=allowed;level(1);                       /* the papers laid out, the inventory not yet allowed */
     assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,"Quill Pen"));
     assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && !strcmp(prompt,"E: Read"));
     row[2]=1;level(1);assert(!AW_ItemPrompt(prompt,sizeof(prompt),&steal));             /* an item: its name only */
     aw_object_labels=not_allowed;aw_book_reader=NULL;
     memset(row+28,0,36+32);memcpy(row+28,"Candle",6);memcpy(row+64,"light_com_candle_02",19);level(1);
     assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));                 /* a carryable light (the */
     assert(!AW_ItemPrompt(prompt,sizeof(prompt),&steal));                            /* ship's travel lantern): */
     assert(AW_InventoryUse() && !taken && AW_StateGet(&aw_state,AW_ITEM,"light_com_candle_02")==0);   /* nothing */
     row[0]='C';aw_container_open=open_stand_in;opens=0;level(1);                      /* a container (a crate): */
     assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !AW_ItemPrompt(prompt,sizeof(prompt),&steal));
     assert(AW_InventoryUse() && opens==0);                                          /* no name, stays shut */
     aw_inventory_allowed=allowed;aw_object_labels=allowed;level(1);                 /* the flag set: all four */
     assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,"Candle"));
     assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && AW_InventoryUse() && opens==1);
     row[0]='I';level(1);
     assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && AW_InventoryUse() && taken==1 &&
            AW_StateGet(&aw_state,AW_ITEM,"light_com_candle_02")==1);
     tables();row[2]=2;level(1);
     assert(AW_PlacedTake(QUILL) && taken==1 && take_reference==(int)QUILL && AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==1);
     tables();level(1);
     assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && AW_InventoryUse() && taken==1 &&
            AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==1);
     tables();aw_container_open=NULL;aw_inventory_allowed=NULL;aw_object_labels=NULL;level(1);}
    /* PLANT-PICK-DIRECT-DEFAULT-69: a plant (an organic container the builder marks for the pick, action 1+16) reads
     * "E: Pick"; under the AmiWind value (the default: the hook unset, then set) one press takes its two Quill Pens
     * into the inventory with the pick sound and one "Picked up" line, opens no window, and the room's placement goes
     * out of the view; the emptied plant is not aimed at again, also on the next map (the change list holds it). A
     * stash (action 1: Fargoth's treestump, a supply barrel) opens its window under both values; under the Original
     * value the plant opens its window too, nothing taken. An ore rock (+32) is picked and stays drawn. */
    {char prompt[48];int steal=-1;
     aw_container_open=open_stand_in;aw_plant_pick_sound=plant_sound;aw_plant_hide=plant_hide_stand_in;
     (void)AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned);   /* read on this map: the next map reads again */
     AW_LedgerClear(&aw_ledger);plant_table(1|16);opens=pick_sounds=plant_hides=picked_lines=0;level(1);
     assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,"Comberry Bush"));
     {int plant_owned=-1;const char *plant_name;   /* no "Open": the scene draws the mushrooms' line for it */
      assert(!AW_ItemPrompt(prompt,sizeof(prompt),&steal));
      assert((plant_name=AW_PlacedPlantHint(&plant_owned))!=NULL && !strcmp(plant_name,"Comberry Bush") && plant_owned==0);}
     assert(AW_InventoryUse() && opens==0 && pick_sounds==1 && picked_lines==1);
     assert(!strcmp(picked_line,"Picked up 2 Quill Pen."));
     assert(AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==2 && AW_ContainerCount(QUILL,"misc_quill")==0);
     assert(plant_hides==1 && hidden_ref==QUILL);
     assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !AW_InventoryUse() && pick_sounds==1);
     level(1);   /* the next map: the change list holds it empty: shown picked again, not aimed at */
     assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && plant_hides==2 && !AW_InventoryUse());
     /* the hook set and saying AmiWind: the same pick */
     aw_plant_pick_amiwind=plant_mode;plant_original=0;AW_LedgerClear(&aw_ledger);level(1);
     assert(AW_InventoryUse() && opens==0 && pick_sounds==2 && AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==2);
     /* the Original value: its window, nothing taken, no sound, nothing hidden */
     plant_original=1;AW_LedgerClear(&aw_ledger);plant_hides=0;level(1);
     assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && !strcmp(prompt,"E: Open") && !AW_PlacedPlantHint(NULL));
     assert(AW_InventoryUse() && opens==1 && pick_sounds==2 && !plant_hides && AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==0);
     /* a stash: its window under both values */
     plant_table(1);level(1);assert(AW_InventoryUse() && opens==2);
     plant_original=0;level(1);
     assert(AW_ItemPrompt(prompt,sizeof(prompt),&steal) && !strcmp(prompt,"E: Open"));
     assert(AW_InventoryUse() && opens==3 && pick_sounds==2);
     /* an ore rock: picked, stays drawn (nothing hidden), not aimed at once empty */
     plant_table(1|16|32);AW_LedgerClear(&aw_ledger);level(1);
     assert(AW_InventoryUse() && opens==3 && pick_sounds==3 && !plant_hides && AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==2);
     assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
     AW_LedgerClear(&aw_ledger);aw_plant_pick_amiwind=NULL;aw_plant_pick_sound=NULL;aw_plant_hide=NULL;aw_container_open=NULL;
     plant=0;tables();level(1);}
    assert(AW_InventoryUse());
    assert(taken==1 && take_reference==(int)QUILL && notices==1);
    assert(AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==1);
    assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));   /* taken: no box */
    assert(!AW_InventoryUse() && taken==1);                                 /* and nothing taken twice */
    /* a compiled room without the item (the Census Office's small items): no box, E falls through */
    level(0);
    assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
    assert(!AW_InventoryUse() && !taken && AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==0);
    /* FOCUS-BOX-NO-ACTORS-58: an aimed actor row (a creature or a person) gets no box; E takes nothing from it */
    focus_file[8+12]='A';level(1);
    assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
    assert(!AW_InventoryUse() && !taken);
    focus_file[8+12]='I';
    /* WORLD-OBJECT-PLACEMENT-59: the room leaves the quill out, the placed list draws it by reference to the shared
     * model: offered once at its map position (a quarter of the game units), its model and scale; then the box and
     * E work on it as on a drawn item */
    placed_table(QUILL);aw_placed_begin=fake_begin;aw_placed_admit=fake_admit;
    level(0);
    assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,"Quill Pen"));
    assert(admitted==1 && admitted_ref==QUILL && !strcmp(admitted_stem,"0123456789abcdef"));
    assert(admitted_at[0]==20 && admitted_at[1]==0 && admitted_at[2]==29 && admitted_scale==1.5f);
    assert(AW_InventoryUse() && taken==1 && take_reference==(int)QUILL);
    assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));     /* taken: disabled, no box */
    /* PLACED-PIT-AXE-NO-FOCUS-61: the aim meets a drawn item's own model (aw_placed.c placed_ray): the view turned 20
     * degrees off its origin (6.8 units off the crosshair line, past the origin test's 4) finds it where the ray meets
     * the model, at the distance of that point (beyond the reach: none); a miss falls back to the origin test */
    aw_placed_ray=fake_ray;ray_hit=15;level(0);entities[1].v.v_angle[1]=20;
    assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,"Quill Pen") && ray_drawn==1);
    ray_hit=-1;assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
    ray_hit=60;assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
    entities[1].v.v_angle[1]=0;ray_hit=-1;assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
    aw_placed_ray=NULL;
    /* a room that draws the item itself: nothing offered (no second copy) */
    level(1);assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && admitted==0);
    /* the level's model room used up: the row is not drawn, so no box over an empty table */
    refuse_models=1;level(0);
    assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && admitted==0);
    /* another reference in the list than in the room: nothing */
    refuse_models=0;placed_table(QUILL+1);level(0);
    assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && admitted==0);
    aw_placed_begin=NULL;aw_placed_admit=NULL;
    /* CELL-CHANGES-59 slice 2: AWF3, the owners list after the rows: the owned quill taken is stolen from its owner,
     * the pair (misc_quill, fargoth) on the world change list; a faction owner is a pair of its own; an unowned take,
     * an AWF2 table (no owner list) and the old method (aw_placed ledger off) add none */
    {byte *t;
     tables();memcpy(focus_file,"AWF3",4);
     t=focus_file+8+12+96;memcpy(t,"AWO1",4);put32(t+4,1);put32(t+8,QUILL);t[12]=t[13]=t[14]=t[15]=0;
     put32(t+16,8);memcpy(t+20,"fargoth",8);focus_size=8+12+96+28;
     AW_LedgerClear(&aw_ledger);level(1);
     assert(AW_InventoryUse() && taken==1);
     assert(aw_ledger.stolen_count==1 && AW_LedgerStolenCount(&aw_ledger,"misc_quill","fargoth",0)==1);
     t[14]=1;AW_LedgerClear(&aw_ledger);level(1);
     assert(AW_InventoryUse() && AW_LedgerStolenCount(&aw_ledger,"misc_quill","fargoth",1)==1 &&
            !AW_LedgerStolenCount(&aw_ledger,"misc_quill","fargoth",0));
     focus_file[8+12+1]=0;AW_LedgerClear(&aw_ledger);level(1);
     assert(AW_InventoryUse() && taken==1 && !aw_ledger.stolen_count);
     focus_file[8+12+1]=1;memcpy(focus_file,"AWF2",4);AW_LedgerClear(&aw_ledger);level(1);
     assert(AW_InventoryUse() && taken==1 && !aw_ledger.stolen_count);
     memcpy(focus_file,"AWF3",4);aw_ledger_on=0;AW_LedgerClear(&aw_ledger);level(1);
     assert(AW_InventoryUse() && taken==1 && !aw_ledger.stolen_count);aw_ledger_on=1;
     /* a list that names another reference: no owner, no pair */
     put32(t+8,QUILL+1);AW_LedgerClear(&aw_ledger);level(1);
     assert(AW_InventoryUse() && taken==1 && !aw_ledger.stolen_count);
     AW_LedgerClear(&aw_ledger);focus_size=8+12+96;}
    /* CENSUS-CRAB-PLATE-FOCUS-66: the crab meat on the silver plate, both drawn by the room as edicts of their own.
     * The use goes to what the view ray meets first, as in the original; the origin nearer the crosshair line only
     * when the ray meets neither. */
    stacked_tables();stacked=1;ref_edicts=2;refs[2]._float=(float)PLATE;refs[3]._float=(float)CRAB;
    /* the ray meets no edict with a reference: the plate's origin, a hair nearer, as before */
    level(0);sv.num_edicts=4;view_entity=0;
    assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
    assert(AW_InventoryUse() && take_reference==(int)PLATE);
    /* the ray meets the crab meat lying on top first (19.5 units out): E takes the crab meat, not the owned plate */
    level(0);sv.num_edicts=4;view_entity=3;view_fraction=19.5f/48;
    assert(AW_InventoryUse() && take_reference==(int)CRAB);
    /* looking at the plate's rim beside it: the ray meets the plate first, the plate */
    level(0);sv.num_edicts=4;view_entity=2;view_fraction=19.0f/48;
    assert(AW_InventoryUse() && take_reference==(int)PLATE);
    /* the view turned 20 degrees, both origins past the origin test (6.8 units off the line): where the ray meets the
     * crab meat it is still the crab meat (as a drawn item by its model) */
    level(0);sv.num_edicts=4;view_entity=3;view_fraction=21.0f/48;entities[1].v.v_angle[1]=20;
    assert(AW_InventoryUse() && take_reference==(int)CRAB);
    /* turned the same 20 degrees with the ray meeting neither (it passes beside them): no item */
    level(0);sv.num_edicts=4;view_entity=0;entities[1].v.v_angle[1]=20;
    assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
    entities[1].v.v_angle[1]=0;
    /* an edict whose reference no row has (the crab meat's row then has no edict: not drawn): the plate */
    refs[3]._float=(float)(CRAB+1);level(0);sv.num_edicts=4;view_entity=3;view_fraction=19.5f/48;
    assert(AW_InventoryUse() && take_reference==(int)PLATE);
    /* CENSUS-SHELF-PLATE-BAKED-67: the census office's Limeware Platter standing in its bookshelf. The shelf (edict 4,
     * a compiled room's furniture brush with its own reference and no focus row) collides as its convex hull, over its
     * open front: the view ray meets the shelf at 15 units, the sight line to the platter's origin meets it too. The
     * old aim took nothing there; the original's focus ray meets the drawn platter on the shelf. Past the shelf, the
     * ray meets the platter (here the plate's row, edict 2) at 20 units, inside the shelf's box: E takes it. */
    refs[3]._float=(float)CRAB;ref_edicts=3;refs[4]._float=119541.0f;
    level(0);sv.num_edicts=5;view_entity=4;view_fraction=15.0f/48;holder_blocks=1;inner_entity=2;inner_fraction=20.0f/48;
    entities[4].v.absmin[0]=10;entities[4].v.absmin[1]=-5;entities[4].v.absmin[2]=0;
    entities[4].v.absmax[0]=30;entities[4].v.absmax[1]=5;entities[4].v.absmax[2]=40;
    assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
    assert(AW_InventoryUse() && take_reference==(int)PLATE);
    /* an item the ray meets past the furniture but outside its box (behind it, 40 units out): not aimed, nothing taken */
    level(0);sv.num_edicts=5;view_entity=4;view_fraction=15.0f/48;holder_blocks=1;inner_entity=2;inner_fraction=40.0f/48;
    entities[4].v.absmin[0]=10;entities[4].v.absmin[1]=-5;entities[4].v.absmin[2]=0;
    entities[4].v.absmax[0]=30;entities[4].v.absmax[1]=5;entities[4].v.absmax[2]=40;
    assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !AW_InventoryUse() && !taken);
    /* nothing in the furniture: nothing aimed (the shelf has no row of its own) */
    level(0);sv.num_edicts=5;view_entity=4;view_fraction=15.0f/48;holder_blocks=1;inner_entity=0;
    assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !taken);
    holder_blocks=0;inner_entity=0;
    stacked=0;ref_edicts=0;view_entity=0;
    /* LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74: the Seyda Neen lighthouse's bench (map lighthouse, room 772): the Unarmored skill
     * book (483473) on the floor under the bench's edge, the paper (369104) and the bread on the bench over it, all
     * drawn by the placed list. Here the two stacked rows, both drawn by the list (the room draws neither), their
     * origins 20 and 20.5 map units ahead and one unit under the crosshair line (within the near-the-origin test's 4).
     * The crosshair on the book: the view ray meets the book's model 24 units out with a clear line, and passes beside
     * the paper's (missed). The original's focus is the drawn object the ray meets: E takes the book. Fails on the code
     * before, which ranked the missed paper by its origin (20, nearer than 24) and gave it the focus and E, the met row
     * first or last. */
    {unsigned roles[2][2]={{PLATE,CRAB},{CRAB,PLATE}};int o;float d;
     stacked_tables();stacked=1;aw_placed_begin=fake_begin;aw_placed_admit=fake_admit;aw_placed_ray=fake_ray;by_ref=1;
     for(o=0;o<2;o++){
         unsigned paper=roles[o][0],book=roles[o][1];
         placed_pair(PLATE,CRAB);
         /* the ray meets the book (24 out), misses the paper: the book, whichever row comes first */
         hit_refs[0]=book;hit_at[0]=24;hit_refs[1]=paper;hit_at[1]=-1;
         level(0);
         assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && admitted==2);
         d=AW_InventoryAimDistance();
         if(AW_PlacedAimReference()!=book)
             fprintf(stderr,"order %d: the ray meets %u, the focus is %u\n",o,book,AW_PlacedAimReference()),assert(0);
         if(!(d>23.9f && d<24.1f))fprintf(stderr,"order %d: aim distance %g, not 24\n",o,(double)d),assert(0);
         assert(AW_InventoryUse() && taken==1 && take_reference==(int)book);
         /* the ray meets the paper's model first (19 out) and the book's past it: the paper, the nearer met */
         hit_refs[1]=paper;hit_at[1]=19;level(0);
         assert(AW_InventoryUse() && take_reference==(int)paper);
         /* the ray meets neither: the near-the-origin guess as before, the nearer origin (the plate's, 20) */
         hit_at[0]=hit_at[1]=-1;level(0);
         assert(AW_InventoryUse() && take_reference==(int)PLATE);
         /* the ray meets the book only past the reach (60): the book is not aimed, the paper's guess as before */
         hit_at[0]=60;level(0);
         assert(AW_InventoryUse() && take_reference==(int)paper);
     }
     /* AW_PlacedRayRef (dbg interact's measure of a placed-list item): the list's ray for that reference's model, -1
      * for one it does not draw */
     hit_refs[0]=CRAB;hit_at[0]=24;hit_refs[1]=PLATE;hit_at[1]=-1;level(0);
     {float eye[3]={0,0,29},dir[3]={1,0,0};
      (void)AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned);
      assert(AW_PlacedRayRef(CRAB,eye,dir)==24 && AW_PlacedRayRef(PLATE,eye,dir)==-1 && AW_PlacedRayRef(QUILL,eye,dir)==-1);
      assert(AW_PlacedRayRef(0,eye,dir)==-1);}
     by_ref=0;stacked=0;aw_placed_begin=NULL;aw_placed_admit=NULL;aw_placed_ray=NULL;placed_size=0;}
    /* FOCUS-REACH-ITEM-ORIGIN-58: the reach (48 map units) is measured to where the view ray meets the item, as OpenMW
     * measures it to the hit point on the drawn mesh (worldimp.cpp getFocusObject, renderingmanager.cpp
     * castCameraToViewportRay), not to the item's origin. The room draws the quill with its origin 52 units ahead, on
     * the crosshair line, past the reach, while the ray enters its drawn placement box 44 units out: it is aimed at 44
     * and E takes it. Fails on the code before, which refused every row whose origin lay past the reach. */
    {float d;
     tables();aw_room_ray=fake_room_ray;
     put32(focus_file+8+12+8,208);room_hit=44;level(1);     /* game x 208: map 52 */
     if(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) || strcmp(name,"Quill Pen"))
         fprintf(stderr,"origin past the reach, near face within it: no focus\n"),assert(0);
     d=AW_InventoryAimDistance();
     if(!(d>43.9f && d<44.1f))fprintf(stderr,"origin past the reach: aim distance %g, not 44\n",(double)d),assert(0);
     assert(AW_InventoryUse() && taken==1 && take_reference==(int)QUILL);
     /* wholly past the reach (origin 60 out, its near face 54): no focus, nothing taken */
     put32(focus_file+8+12+8,240);room_hit=54;level(1);
     assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !AW_InventoryUse() && !taken);
     /* the origin past the reach and the ray missing its box (no hit point): none, as OpenMW */
     put32(focus_file+8+12+8,208);room_hit=-1;level(1);
     assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !AW_InventoryUse() && !taken);
     /* the ray meets the box past the origin's projection (53 against 52): the origin rule, past the reach: none */
     room_hit=53;level(1);
     assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !AW_InventoryUse() && !taken);
     /* a wall between the eye and the near face (the sight line meets it half way): none */
     room_hit=44;level(1);sv.num_edicts=3;view_entity=2;view_fraction=.5f;
     assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !AW_InventoryUse() && !taken);
     view_entity=0;
     /* within the reach nothing changes (CENSUS-CRAB-PLATE-FOCUS-66): origin 20 out, the box entered at 18: aimed at 18 */
     put32(focus_file+8+12+8,80);room_hit=18;level(1);
     d=AW_InventoryAimDistance();
     if(!(d>17.9f && d<18.1f))fprintf(stderr,"within the reach: aim distance %g, not 18\n",(double)d),assert(0);
     assert(AW_InventoryUse() && taken==1 && take_reference==(int)QUILL);
     /* within the reach, the ray missing the box: the origin test as before (20 out) */
     room_hit=-1;level(1);
     d=AW_InventoryAimDistance();
     if(!(d>19.9f && d<20.1f))fprintf(stderr,"within the reach, a miss: aim distance %g, not 20\n",(double)d),assert(0);
     aw_room_ray=NULL;room_hit=0;}
    /* TELEKINESIS-EFFECT-73: Telekinesis lengthens the use's reach by its magnitude in feet, 5.5 map units a foot (OpenMW
     * 0.53 worldimp.cpp 930-944 and 3469-3474: 22 game units, a quarter here); the reach is still measured to where the
     * view ray meets the item's box (FOCUS-REACH-ITEM-ORIGIN-58, above). At 10, 20 and 50 feet (reach 103, 158, 323) the
     * quill whose box the ray enters 1 unit inside the reach, its origin 3 past it, is aimed at there and taken; entered
     * 1 unit past the reach, nothing; the ray missing its box, its origin 2 inside: aimed at its origin. The effect
     * ending with the quill in the longer reach leaves it out of reach again. Fails on the code before: the reach was
     * the activation distance alone (48). */
    {static const float feet[3]={10,20,50};float d,reach;int i;
     tables();aw_room_ray=fake_room_ray;
     for(i=0;i<3;i++){
         reach=48+feet[i]*5.5f;AW_InventoryReachExtra(feet[i]*5.5f);
         put32(focus_file+8+12+8,(unsigned long)((reach+3)*4));room_hit=reach-1;level(1);
         if(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) || strcmp(name,"Quill Pen"))
             fprintf(stderr,"telekinesis %g feet: the quill met %g out not aimed\n",(double)feet[i],(double)(reach-1)),assert(0);
         d=AW_InventoryAimDistance();
         if(!(d>reach-1.1f && d<reach-.9f))
             fprintf(stderr,"telekinesis %g feet: aim distance %g, not %g\n",(double)feet[i],(double)d,(double)(reach-1)),assert(0);
         assert(AW_InventoryUse() && taken==1 && take_reference==(int)QUILL);
         put32(focus_file+8+12+8,(unsigned long)((reach+5)*4));room_hit=reach+1;level(1);
         assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !AW_InventoryUse() && !taken);
         put32(focus_file+8+12+8,(unsigned long)((reach-2)*4));room_hit=-1;level(1);
         d=AW_InventoryAimDistance();
         if(!(d>reach-2.1f && d<reach-1.9f))
             fprintf(stderr,"telekinesis %g feet, a miss: aim distance %g, not %g\n",(double)feet[i],(double)d,(double)(reach-2)),assert(0);
         printf("telekinesis %g feet: the quill taken at %g, not at %g\n",(double)feet[i],(double)(reach-1),(double)(reach+1));
     }
     /* 20 feet, the quill's box entered 96 out (its origin 100): aimed; the effect ends: out of reach, nothing taken */
     AW_InventoryReachExtra(110);put32(focus_file+8+12+8,400);room_hit=96;level(1);
     assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned));
     AW_InventoryReachExtra(0);
     assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !AW_InventoryUse() && !taken);
     /* with the effect gone FOCUS-REACH-ITEM-ORIGIN-58 holds as before: met 44 out (origin 52): taken; 54: none */
     put32(focus_file+8+12+8,208);room_hit=44;level(1);
     assert(AW_InventoryUse() && taken==1 && take_reference==(int)QUILL);
     put32(focus_file+8+12+8,240);room_hit=54;level(1);
     assert(!AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !AW_InventoryUse() && !taken);
     /* a trapped chest opened at range (20 feet, met 96 out): its trap goes off at the chest through aw_trap_spring_far
      * (OpenMW 0.53 actiontrap.cpp 20-27), the player's trap route is not asked, it stays shut; the next E opens it. At
      * hand (met 18 out) the trap is the player's, as before (DOOR-TRAPS-NOT-SPRUNG-55). */
     {byte *row=focus_file+8+12;
      tables();memset(row+20,0,96-20);row[0]='C';row[1]=0;row[2]=1;memcpy(row+28,"Chest",5);memcpy(row+64,"com_chest_01",12);
      aw_trap_spring=trap_stand_in;aw_trap_spring_far=trap_far_stand_in;aw_container_open=open_stand_in;
      trap_armed=1;springs=springs_far=opens=0;
      AW_InventoryReachExtra(110);put32(focus_file+8+12+8,400);room_hit=96;level(1);
      assert(AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned) && !strcmp(name,"Chest"));
      assert(AW_InventoryUse() && springs_far==1 && springs==0 && opens==0 && !trap_armed);
      assert(AW_InventoryUse() && springs_far==1 && opens==1);
      trap_armed=1;put32(focus_file+8+12+8,80);room_hit=18;level(1);
      assert(AW_InventoryUse() && springs==1 && springs_far==1 && opens==1 && !trap_armed);
      assert(AW_InventoryUse() && opens==2);
      aw_trap_spring=NULL;aw_trap_spring_far=NULL;aw_container_open=NULL;}
     AW_InventoryReachExtra(0);tables();aw_room_ray=NULL;room_hit=0;level(1);
     (void)AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned);}   /* read on this map: the next map reads again */
    /* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69 (OpenMW 0.51 mwworld/class.cpp getWerewolfRefusalAction, asked by each class's
     * own use after the object's script and the Inventory window's flag): in werewolf form E takes no item, reads no
     * book, opens no container and uses no named activator, each refused once with its kind; the script's Activate on
     * an item or a container is refused the same way; a script that holds the use still gets it first (nothing
     * refused), and while the Inventory window is not allowed the original's NullAction comes first (nothing refused).
     * Out of the form everything works again. Fails on the code before: the werewolf took the quill, read the book and
     * opened the container. */
    tables();level(1);were_form=1;were_asked=0;
    assert(AW_InventoryUse() && !taken && were_asked==1 && !strcmp(were_kind,"item") &&
           AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==0);
    (void)AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned);
    assert(AW_PlacedActivate(QUILL) && !taken && were_asked==2 && !strcmp(were_kind,"item"));
    focus_file[8+12+2]=2;aw_book_reader=fake_reader;reader_opened=0;level(1);          /* a book */
    assert(AW_InventoryUse() && !reader_opened && !taken && were_asked==3 && !strcmp(were_kind,"book"));
    (void)AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned);
    assert(AW_PlacedActivate(QUILL) && !reader_opened && !taken && were_asked==4);
    aw_inventory_intercept=intercept_stand_in;intercept_answer=1;intercepts=0;level(1); /* its script holds the use */
    assert(AW_InventoryUse() && intercepts==1 && were_asked==4 && !reader_opened && !taken);
    aw_inventory_intercept=NULL;aw_book_reader=NULL;
    focus_file[8+12]='C';focus_file[8+12+2]=1;aw_container_open=open_stand_in;opens=0;level(1);   /* a container */
    assert(AW_InventoryUse() && opens==0 && were_asked==5 && !strcmp(were_kind,"container"));
    (void)AW_PlacedFocus(&name,weight,value,sizeof(weight),&owned);
    assert(AW_ContainerActivate(QUILL) && opens==0 && were_asked==6);
    aw_inventory_allowed=not_allowed;level(1);                     /* the window not allowed: NullAction first */
    assert(AW_InventoryUse() && opens==0 && were_asked==6);
    aw_inventory_allowed=NULL;
    {byte *row=focus_file+8+12;float box[7]={4,38,16,1,0,0,0};unsigned long bits;int k;   /* a named activator */
     tables();memset(row+20,0,96-20);row[0]='N';row[1]=0;row[2]=0;memcpy(row+28,"Pelagiad (back road)",20);
     for(k=0;k<7;k++){memcpy(&bits,&box[k],4);put32(row+64+4*k,bits);}
     level(1);
     assert(AW_InventoryUse() && !taken && were_asked==7 && !strcmp(were_kind,"activator"));
     aw_inventory_intercept=intercept_stand_in;intercept_answer=1;intercepts=0;   /* its script holds the use */
     assert(AW_InventoryUse() && intercepts==1 && were_asked==7);
     intercept_answer=0;assert(AW_InventoryUse() && intercepts==2 && were_asked==8);   /* it does not: refused */
     aw_inventory_intercept=NULL;}
    were_form=0;tables();level(1);                                          /* his own form: all works again */
    assert(AW_InventoryUse() && taken==1 && were_asked==8 && AW_StateGet(&aw_state,AW_ITEM,"misc_quill")==1);
    focus_file[8+12]='C';focus_file[8+12+2]=1;opens=0;level(1);
    assert(AW_InventoryUse() && opens==1 && were_asked==8);
    aw_container_open=NULL;tables();level(1);
    /* NIGHT-EYE-DETECT-NO-EFFECT-71 (OpenMW 0.53 worldimp.cpp 3354-3443): Detect Key and Detect Enchantment over the
     * room's rows: a placed item by its own record, a container by its contents, nearer than the range (at the range is
     * out), enabled; a key is a misc record with the key flag, an enchanted thing one that names an enchantment */
    {unsigned long seen[4];const int both=AW_DETECT_HAS_KEY|AW_DETECT_HAS_ENCHANTMENT;
     /* a room that leaves its items out (no edict, no placement of its own, not on the placed list) has none of them in
      * this map: only the chest is marked, by its contents */
     were_form=0;placed_size=0;detect_catalogue();detect_table(0);draws_every=0;level(1);AW_FocusServerReset();disabled=1;
     assert(detect_call(100,both,seen)==1 && detect_refs[0]==710010 && seen[0]==0 && seen[1]==2);
     /* the room draws them all; the quill's row taken */
     draws_every=1;level(1);AW_FocusServerReset();disabled=1;
     assert(detect_call(100,both,seen)==3 && detect_seen==3);
     assert(seen[0]==4 && seen[1]==2 && seen[2]==0 && seen[3]==0);    /* 4 placed, 2 containers, no drop, all read */
     assert(detect_refs[0]==710001 && detect_has[0]==AW_DETECT_HAS_KEY);
     assert(detect_at[0][0]==20 && detect_at[0][1]==0 && detect_at[0][2]==16);          /* map units: a quarter */
     assert(detect_refs[1]==710002 && detect_has[1]==AW_DETECT_HAS_ENCHANTMENT && detect_at[1][0]==-20);
     assert(detect_refs[2]==710010 && detect_has[2]==both && detect_at[2][0]==0 && detect_at[2][2]==40);
     /* the quill's row back in the world: its key marked too, read now */
     disabled=0;
     assert(detect_call(100,both,seen)==4 && seen[0]==5 && seen[3]==0);
     assert(detect_refs[2]==QUILL && detect_has[2]==AW_DETECT_HAS_KEY && detect_refs[3]==710010);
     /* Detect Key alone: the keys, the chest by its key */
     assert(detect_call(100,AW_DETECT_HAS_KEY,seen)==3);
     assert(detect_refs[0]==710001 && detect_refs[1]==QUILL && detect_refs[2]==710010 && (detect_has[2]&AW_DETECT_HAS_KEY));
     /* Detect Enchantment alone */
     assert(detect_call(100,AW_DETECT_HAS_ENCHANTMENT,seen)==2 && detect_refs[0]==710002 && detect_refs[1]==710010);
     /* the range's edge: the four at 20 are out at 20 and in at 20.5; the chest (24) out at both; nothing at 0, nothing
      * when no kind is asked */
     disabled=1;
     assert(detect_call(20,both,seen)==0 && seen[0]==0 && seen[1]==1);
     assert(detect_call(20.5f,both,seen)==2 && seen[0]==4 && seen[1]==1);
     assert(detect_call(0,both,seen)==0 && seen[0]==0 && seen[1]==0);
     assert(detect_call(100,0,seen)==0 && detect_seen==0);
     /* 18 placed items in range: 16 records read in one call, the last two (the last a key) in the next */
     detect_table(DETECT_EXTRA);level(1);AW_FocusServerReset();disabled=1;
     assert(detect_call(100,both,seen)==3 && seen[0]==18 && seen[3]==2);
     assert(detect_call(100,both,seen)==4 && seen[0]==18 && seen[3]==0 && detect_refs[3]==720000+DETECT_EXTRA-1);
     assert(detect_call(100,both,seen)==4 && seen[3]==0);
     detect=0;draws_every=0;placed_size=0;tables();level(1);}
    puts("Placed pickup through the use key's path: box, take, no second take, no box for an item the room leaves out; "
         "the placed list draws the left-out item by reference and it is taken the same way; in werewolf form nothing "
         "is taken, read, opened or used.");
    return 0;
}
