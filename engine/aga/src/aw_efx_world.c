/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_efx_world.c: the effect kinds placed in the game (EFFECT-ACTIVATORS-DRAWN-72 step 3, v0.0.72; the kinds, their
 * rules and their drawing: aw_efx.h). Wherever the original places a waterfall's mist, a fountain's spray, steam,
 * smoke or rising bubbles as an effect activator, the kind's design is drawn (id1/world/efx.dat and efx.spr, read once
 * the first time a place has a row, kept for the session: about 28 KB, as DemoWind's):
 *   rooms     the room map's effect rows (aw_efx entities, tools/chim/room_effects.py; engine/aga/qc/world.qc removes
 *             them at spawn), read from the map's entity text when the map changes, so nothing is opened on room entry:
 *             the mist and the bubbles, the steam of the steam activators and the Dwemer pipes, the smoke of the lava
 *             vents, one row a plume or a particle emitter, at most EFX_ROWS a room;
 *   outdoors  world/efxplace.dat (tools/effect_kinds.py place_rows: the waterfalls' mist and the Mournhold pavilion's
 *             spray; OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72, the ash mires' bubbles and the Solstheim ritual parts' rising
 *             particles, a row at each emitter's place; by cell, in the original's units), the 3 x 3 cells around the
 *             view read when the view enters a cell, as the smoke's and the glow's (aw_atmos.c). The volcanoes' steam
 *             and the chimneys' smoke keep their own path (aw_atmos.c smoke_draw, world/smoke.aws): the same puff
 *             rule (AW_EfxPuffAge), their own sprite.
 * Each frame the nearest EFX_DRAW_MAX rows in front within aw_efx_range local units that no script disabled
 * (AW_ObjectDisabled, by the row's reference: a taken or disabled activator takes its effect with it, over saves too)
 * emit their sprites: a plume at its placement plus the design's centre, turned about the vertical by the placement and
 * scaled by it; the puffs and the bubbles from their emitter along the design's direction, turned the same way. They
 * are drawn after the particles with the particles' view (r_part.c R_DrawParticles, the hook aw_efx_draw), behind the
 * nearer surfaces, under the budget rule aw_efx_rule.
 * Settings (not saved; the image's default-game.cfg states them): aw_efx 1 on (0 off), aw_efx_rule 1 each kind its own
 * budget spread over its sprites (AW_EfxDrawKinds, the default) or 0 the frame's budget to the nearest first
 * (AW_EfxDraw, DemoWind's sessions s4 and s6), aw_efx_range 2048 (256 .. 8192), aw_efx_pixels 6000 (1000 .. 64000) the
 * frame's budget of pixels visited, aw_efx_apart 1 the thrown rows apart (below). dbg atmos status prints their lines.
 * Resident: EFX_ROWS rows of 44 bytes; the designs and the frame's EFX_SPRITES sprites once loaded; the puffs' and the
 * haze's see-through colours (AW_EfxSeeThrough, 6 KB).
 * PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72 (v0.0.72): a row carries the variant of its look (a room row's fifth number,
 * an outdoor row's byte 19, 0 in every row before it), and is drawn with the design of its kind and variant
 * (AW_EfxDesignOf): the mist statics of tombs and caves, the censers and the kept steam have looks of their own; a row
 * whose design the table lacks is not drawn and is counted in the status.
 * SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72 (v0.0.72): the steam's and the smoke's puffs are drawn see-through in their design's
 * colour (aw_efx.h AW_EfxPuffLevel), as the smoke table's puffs (aw_atmos.c); the plumes and the bubbles as before.
 * LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72 (v0.0.72): the rows of the thrown designs (the lava sparks, the Sotha Sil lights'
 * sparks: aw_efx.h aw_efx_design_t apart) are chosen apart (aw_efx_apart 1, AW_EfxChoose): their nearest
 * AW_EFX_APART_MAX emit into AW_EFX_SPRITES_MAX sprites of their own after the others' and are budgeted on their own
 * (AW_EfxDrawApart), so the nearest AW_EFX_DRAW_MAX of the other rows emit and draw as with no thrown row in view; a
 * thrown row whose particles show nothing under a pixel is not emitted past the depth where they are (AW_EfxDotDepth).
 * aw_efx_apart 0: every row among the nearest AW_EFX_DRAW_MAX, the rule of before. A row's design is looked up once
 * (EFX_DESIGN_UNKNOWN until the designs are loaded).
 * MIST-STATIC-WHITE-SCREEN-79 (v0.0.79): the mist statics of tombs and caves are drawn as haze (aw_efx.h), scattered
 * dots in the mist's colour by the room's light at the plume's place, see-through as the puffs. In a CHIM room that is
 * the light level of the mist's own placement (ChimRoom_RefLight: every mist static is one of its room's placements),
 * looked up once; elsewhere the actor light at the place (R_PlaceLight), read again every EFX_LIGHT_FRAMES frames. The
 * player's Night Eye adds to it, as to the room's faces. */
#include "quakedef.h"
#include "r_local.h"
#include "d_local.h"
#include "aw_tryalloc.h"
#include "aw_world.h"
#include "aw_sky.h"
#include "aw_efx.h"

#define EFX_ROWS 128                 /* tools/chim/room_effects.py ROOM_ROWS_MAX; the outdoor cells' rows past it dropped */
#define EFX_BEHIND 128.0f            /* local units: a row this far behind the view still emits (a plume's reach) */
#define EFX_SPRITES (2*AW_EFX_SPRITES_MAX)    /* the nearest rows' sprites, then the thrown rows' (aw_efx_apart) */
#define EFX_DESIGN_UNKNOWN (-2)      /* a row's design not looked up yet (-1: the table has none) */
#define EFX_LIGHT_FRAMES 32          /* a power of two: a haze row's measured light is read again every so many frames */
#define EFX_LIGHT_OWN 256            /* a haze row's light from here up: its placement's own level, this added */
#define EFX_PLACES "world/efxplace.dat"
#define EFX_PLACE_MAGIC "AWXP"       /* tools/effect_kinds.py PLACE_MAGIC */
#define EFX_PLACE_ROW 26             /* tools/effect_kinds.py PLACE_ROW */
#define EFX_PLACE_ROWS_MAX 4096      /* tools/effect_kinds.py PLACE_ROWS_MAX */
#define EFX_CELL 8192.0              /* original units */

static cvar_t aw_efx={"aw_efx","1"};
static cvar_t aw_efx_rule={"aw_efx_rule","1"};
static cvar_t aw_efx_range={"aw_efx_range","2048"};
static cvar_t aw_efx_pixels={"aw_efx_pixels","6000"};
static cvar_t aw_efx_apart={"aw_efx_apart","1"};
extern void (*aw_efx_draw)(void);              /* r_part.c: NULL, none */

/* a row: its place (a room's local units, or outdoors the original's), its turn about the vertical, its scale, its
 * placement's reference (0 none), its kind and the variant of its look (PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72: 0 the
 * kind's own design; AW_EfxDesignOf), that design once looked up, and a haze row's light (-1 not read
 * yet, 0 to 255 measured, EFX_LIGHT_OWN and up its placement's own level) */
typedef struct {float origin[3],c,s,scale;unsigned reference;int kind,variant,seed;short design,light;} efx_row_t;
static efx_row_t efx_rows[EFX_ROWS];
static int efx_count,efx_dropped,efx_room,efx_cell_valid,efx_cell[2];
static model_t *efx_world;
/* the designs, loaded once (efx_state 1), or why not (-1) */
static unsigned char *efx_raw;static aw_efx_table_t *efx_table;static aw_efx_sprite_t *efx_sprites;
static int efx_state;static const char *efx_why;static unsigned long efx_bytes;
/* since the last status (efx_undesigned: rows emitting whose kind and variant the table holds no design of) */
static aw_efx_count_t efx_counts;static unsigned long efx_frames,efx_rows_used,efx_undesigned;static double efx_seconds;
/* LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72: of the rows emitting, the thrown ones apart; the thrown rows not emitted past
 * the depth where their particles show nothing */
static unsigned long efx_thrown_used,efx_dots_past;

/* SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72: the see-through colours (aw_efx.h AW_EfxSeeThrough). Resident: AW_EFX_SEE_COLOURS
 * x 3 x 256 bytes (6 KB): a colour's 66 and 33 tables (entries 0 .. 511, built together as before) and its 44 table
 * (entries 512 .. 767, built only when a puff asks for that level: the steam with the puffs' width 2). */
typedef struct {unsigned char rgb[3],used;int built;double last;unsigned char table[3][256];} see_t;
static see_t sees[AW_EFX_SEE_COLOURS];
static int see_frame=-1,see_spent;
static unsigned long efx_waits;                /* the effect kinds' puffs and haze left out while their colour was built */

const unsigned char *AW_EfxSeeThrough(const unsigned char rgb[3],int level)
{
    int i,slot=-1,oldest=-1,e,lv,mix,k,c[3],base,need=level==AW_EFX_SEE_44?768:512;see_t *s;
    if(!rgb || !host_basepal)return NULL;
    for(i=0;i<AW_EFX_SEE_COLOURS && slot<0;i++)
        if(sees[i].used && sees[i].rgb[0]==rgb[0] && sees[i].rgb[1]==rgb[1] && sees[i].rgb[2]==rgb[2])slot=i;
    if(slot<0){
        /* a free place, else the least recently used one that no sprite of this frame points at */
        for(i=0;i<AW_EFX_SEE_COLOURS && slot<0;i++)if(!sees[i].used)slot=i;
        for(i=0;i<AW_EFX_SEE_COLOURS && slot<0;i++)
            if(sees[i].last<realtime && (oldest<0 || sees[i].last<sees[oldest].last))oldest=i;
        if(slot<0)slot=oldest;
        if(slot<0)return NULL;
        s=&sees[slot];s->rgb[0]=rgb[0];s->rgb[1]=rgb[1];s->rgb[2]=rgb[2];s->used=1;s->built=0;
    }
    s=&sees[slot];s->last=realtime;
    if(host_framecount!=see_frame){see_frame=host_framecount;see_spent=0;}
    while(s->built<need && see_spent<AW_EFX_SEE_STEPS){
        e=s->built++;see_spent++;
        lv=e>>8;i=e&255;mix=lv==2?AW_EFX_SEE_44:lv?AW_EFX_SEE_33:AW_EFX_SEE_66;
        for(k=0;k<3;k++){base=host_basepal[i*3+k];c[k]=base+(rgb[k]-base)*mix/256;}
        s->table[lv][i]=(unsigned char)AW_UIColor(c[0],c[1],c[2]);
    }
    if(s->built<need)return NULL;
    return s->table[level==AW_EFX_SEE_66?0:level==AW_EFX_SEE_44?2:1];
}

/* the steam's and the smoke's puffs of design DS (the N sprites S) see-through in the design's colour, by the smoke
 * table's rule (aw_efx.h AW_EfxPuffLevel: a steam design faint); a puff whose colour is still being built is left
 * out (counted); returns the puffs kept, packed at S */
static int efx_see_through(const aw_efx_design_t *ds,aw_efx_sprite_t *s,int n)
{
    int i,kept=0;
    for(i=0;i<n;i++){
        s[i].blend=AW_EfxSeeThrough(ds->rgb,AW_EfxPuffLevel(s[i].frame-ds->frame0,ds->frames,ds->kind==AW_EFX_STEAM));
        if(!s[i].blend){efx_waits++;continue;}
        if(kept!=i)s[kept]=s[i];
        kept++;
    }
    return kept;
}

int ChimRoom_RefLight(unsigned reference);   /* chim/chim_room.c: a room placement's light level, 0 none */
/* MIST-STATIC-WHITE-SCREEN-79: the plume S of the haze design DS (a mist static) of row R as haze in the room's light at
 * its place; 1, or 0 while its colour is being built (left out, counted with the puffs) */
static int efx_haze(efx_row_t *r,const aw_efx_design_t *ds,aw_efx_sprite_t *s)
{
    unsigned char shade[3];int level;
    if(r->light<0 || (r->light<EFX_LIGHT_OWN && !((host_framecount+r->seed)&(EFX_LIGHT_FRAMES-1)))){
        level=ChimRoom_RefLight(r->reference);
        r->light=(short)(level>0?EFX_LIGHT_OWN+level:R_PlaceLight(s->org));
    }
    level=r->light<EFX_LIGHT_OWN?r->light:R_LevelLight(r->light-EFX_LIGHT_OWN);
    AW_EfxHazeShade(ds->rgb,level+r_night_eye,shade);
    s->haze=1;s->blend=AW_EfxSeeThrough(shade,AW_EFX_SEE_66);
    if(s->blend)return 1;
    efx_waits++;
    return 0;
}

int AW_EfxWorldRule(void) {return aw_efx_rule.value!=0;}
unsigned long AW_EfxWorldPixels(void)
{
    float p=aw_efx_pixels.value;
    return !(p>=1000)?1000UL:p>64000?64000UL:(unsigned long)p;
}

static void efx_drop(void)
{
    free(efx_raw);free(efx_table);free(efx_sprites);
    efx_raw=NULL;efx_table=NULL;efx_sprites=NULL;efx_bytes=0;
}
/* the designs and their frames, once a session (as DemoWind's dw_efx_load); 0 with efx_why when there are none */
static int efx_designs(void)
{
    FILE *f=NULL,*g=NULL;int size,spr;
    if(efx_state)return efx_state>0;
    efx_state=-1;efx_why="no world/efx.dat and efx.spr in this image";
    size=COM_FOpenFile(AW_EFX_PATH,&f);
    if(!f)return 0;
    spr=COM_FOpenFile(AW_EFX_FRAMES_PATH,&g);
    if(!g){fclose(f);return 0;}
    if(size<AW_EFX_HEAD || spr<AW_EFX_IDSP_HEAD || size>AW_EFX_BYTES_MAX || spr>AW_EFX_BYTES_MAX-size){
        fclose(f);fclose(g);efx_why="the effect table past its bounds";return 0;
    }
    efx_raw=AW_TryMalloc((unsigned long)size+(unsigned long)spr);
    efx_table=AW_TryMalloc(sizeof(aw_efx_table_t));
    efx_sprites=AW_TryMalloc(EFX_SPRITES*sizeof(aw_efx_sprite_t));
    if(!efx_raw || !efx_table || !efx_sprites){
        fclose(f);fclose(g);efx_drop();efx_why="not enough memory for the effect table";return 0;
    }
    if(fread(efx_raw,1,(size_t)size,f)!=(size_t)size || fread(efx_raw+size,1,(size_t)spr,g)!=(size_t)spr){
        fclose(f);fclose(g);efx_drop();efx_why="the effect table not read";return 0;
    }
    fclose(f);fclose(g);
    if(!AW_EfxParse(efx_raw,(unsigned long)size,efx_raw+size,(unsigned long)spr,efx_table,&efx_why)){efx_drop();return 0;}
    AW_EfxHazeFrames(efx_table,efx_raw+size);      /* MIST-STATIC-WHITE-SCREEN-79 */
    efx_bytes=(unsigned long)size+(unsigned long)spr+(unsigned long)sizeof(aw_efx_table_t)+
              (unsigned long)(EFX_SPRITES*sizeof(aw_efx_sprite_t));
    efx_state=1;efx_why=NULL;
    return 1;
}

static int efx_row_ok(efx_row_t *r)
{
    if(r->kind<1 || r->kind>AW_EFX_KINDS)return 0;
    if(!(isfinite(r->origin[0]) && isfinite(r->origin[1]) && isfinite(r->origin[2])))return 0;
    if(!(isfinite(r->c) && isfinite(r->s) && r->c*r->c+r->s*r->s>0.5f && r->c*r->c+r->s*r->s<1.5f)){r->c=1;r->s=0;}
    if(!(r->scale>0.01f && r->scale<=16.0f))r->scale=1;
    return 1;
}
static void efx_keep(efx_row_t *r)
{
    if(!efx_row_ok(r))return;
    if(efx_count>=EFX_ROWS){efx_dropped++;return;}
    r->seed=(int)((r->reference*7u+(unsigned)efx_count*13u)&0x7fffu);
    r->design=EFX_DESIGN_UNKNOWN;r->light=-1;
    efx_rows[efx_count++]=*r;
}
/* the variant of a row's fifth number V (N numbers read): an integer 1 to 255, else 0 the kind's own design (a row
 * of four numbers is every row before v0.0.72's variants; tools/room_item_census.py effect_row_design reads the same) */
static int efx_variant(int n,float v) {return n>=5 && v>=1 && v<256?(int)v:0;}
/* the room's rows: the aw_efx entities of the map's entity text ("origin", "aw_ref", "_aw_efx" "kind cos sin scale",
 * and the variant as a fifth number when it is not 0) */
static void efx_room_rows(model_t *world)
{
    char key[64],*data;efx_row_t r;int row,n;double ref;float k,c,s,sc,v=0;
    efx_count=efx_dropped=0;
    if(!world || !(data=world->entities))return;
    while((data=COM_Parse(data))!=NULL && com_token[0]=='{'){
        row=0;memset(&r,0,sizeof r);
        while((data=COM_Parse(data))!=NULL && com_token[0]!='}'){
            strncpy(key,com_token,sizeof(key)-1);key[sizeof(key)-1]=0;
            if(!(data=COM_Parse(data)))break;
            if(!strcmp(key,"classname"))row=!strcmp(com_token,"aw_efx");
            else if(!strcmp(key,"origin"))Q_sscanf(com_token,"%f %f %f",&r.origin[0],&r.origin[1],&r.origin[2]);
            else if(!strcmp(key,"aw_ref")){ref=Q_strtod(com_token,NULL);r.reference=ref>0 && ref<=16777215.0?(unsigned)ref:0;}
            else if(!strcmp(key,"_aw_efx") && (n=Q_sscanf(com_token,"%f %f %f %f %f",&k,&c,&s,&sc,&v))>=4){
                r.kind=(int)k;r.c=c;r.s=s;r.scale=sc;r.variant=efx_variant(n,v);
            }
        }
        if(row)efx_keep(&r);
        if(!data)break;
    }
}

static unsigned efx_le32(const byte *p)
{
    return (unsigned)p[0]|((unsigned)p[1]<<8)|((unsigned)p[2]<<16)|((unsigned)p[3]<<24);
}
static int efx_le16s(const byte *p) {return (int)(short)(unsigned short)(p[0]|(p[1]<<8));}
static float efx_lef(const byte *p) {unsigned n=efx_le32(p);float f;memcpy(&f,&n,4);return f;}
/* the outdoor rows of cell (CX, CY): a binary search of the rows sorted by cell (as aw_atmos.c glow_read_cell) */
static void efx_place_cell(FILE *f,long base,unsigned count,int cx,int cy)
{
    byte row[EFX_PLACE_ROW];int lo=0,hi=(int)count,mid,rx,ry,k;efx_row_t r;
    while(lo<hi){
        mid=lo+(hi-lo)/2;
        if(fseek(f,base+8+(long)mid*EFX_PLACE_ROW,SEEK_SET) || fread(row,1,EFX_PLACE_ROW,f)!=EFX_PLACE_ROW)return;
        rx=efx_le16s(row);ry=efx_le16s(row+2);
        if(rx<cx || (rx==cx && ry<cy))lo=mid+1;else hi=mid;
    }
    if(fseek(f,base+8+(long)lo*EFX_PLACE_ROW,SEEK_SET))return;
    for(;lo<(int)count;lo++){
        if(fread(row,1,EFX_PLACE_ROW,f)!=EFX_PLACE_ROW || efx_le16s(row)!=cx || efx_le16s(row+2)!=cy)return;
        memset(&r,0,sizeof r);
        for(k=0;k<3;k++)r.origin[k]=efx_lef(row+4+4*k);
        r.kind=row[16];r.c=(signed char)row[17]/127.0f;r.s=(signed char)row[18]/127.0f;r.variant=row[19];
        r.scale=(float)(row[20]|(row[21]<<8))/1000.0f;r.reference=efx_le32(row+22);
        efx_keep(&r);
    }
}
static void efx_place_load(int cx,int cy)
{
    FILE *f=NULL;byte head[8];long base;int size,dx,dy;unsigned count;
    efx_count=efx_dropped=0;efx_cell_valid=1;efx_cell[0]=cx;efx_cell[1]=cy;
    size=COM_FOpenFile(EFX_PLACES,&f);
    if(!f)return;
    base=ftell(f);
    if(base>=0 && size>=8 && fread(head,1,8,f)==8 && !memcmp(head,EFX_PLACE_MAGIC,4)){
        count=efx_le32(head+4);
        if(count<=EFX_PLACE_ROWS_MAX && (long)size==8+(long)count*EFX_PLACE_ROW)
            for(dx=-1;dx<=1;dx++)for(dy=-1;dy<=1;dy++)efx_place_cell(f,base,count,cx+dx,cy+dy);
    }
    fclose(f);
}

/* the sprites of row R into OUT, at most MAX: its design's (looked up), a plume at its placement plus the design's
 * centre, the others from its emitter along the design's direction, turned about the vertical and scaled by the
 * placement; how many, or -1 for a row not emitting (no design of its kind and variant, or no place in the world) */
static int efx_emit(efx_row_t *r,aw_efx_sprite_t *out,int max)
{
    float at[3],dir[3],turn[2],u,w;int m,design=r->design;const aw_efx_design_t *ds;
    if(design<0){efx_undesigned++;return -1;}
    ds=&efx_table->design[design];
    if(efx_room){VectorCopy(r->origin,at);}    /* VectorCopy is a block: braced, so the else binds */
    else if(!AW_SourceToWorld(sv.name,r->origin,at))return -1;
    /* the design's direction and a plume's centre, turned about the vertical by the placement */
    dir[0]=r->c*ds->dir[0]-r->s*ds->dir[1];dir[1]=r->s*ds->dir[0]+r->c*ds->dir[1];dir[2]=ds->dir[2];
    if(ds->look==AW_EFX_PLUME){
        u=ds->centre[0]*AW_EFX_LOCAL*r->scale;w=ds->centre[1]*AW_EFX_LOCAL*r->scale;
        at[0]+=r->c*u-r->s*w;at[1]+=r->s*u+r->c*w;at[2]+=ds->centre[2]*AW_EFX_LOCAL*r->scale;
    }
    /* a design that moves turns its start box by the placement too (OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72) */
    turn[0]=r->c;turn[1]=r->s;
    m=AW_EfxEmitTurned(efx_table,design,at,dir,turn,r->scale,realtime,r->seed,out,max);
    if(ds->look==AW_EFX_PUFFS)m=efx_see_through(ds,out,m);   /* SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72 */
    else if(m && AW_EfxHazes(ds))m=efx_haze(r,ds,out);       /* MIST-STATIC-WHITE-SCREEN-79 */
    return m;
}

/* r_part.c R_DrawParticles, after the particles: the rows near the view emit, and their sprites are drawn */
static void efx_frame(void)
{
    /* the frame's candidates: their squared distances, thrown or not, their rows (LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72) */
    static float cand_d[EFX_ROWS];static unsigned char cand_thrown[EFX_ROWS];static int cand_row[EFX_ROWS];
    float view[3],src[3],d,dx,dy,dz,z,deep,range,unit;
    int near_rows[AW_EFX_DRAW_MAX],thrown_rows[AW_EFX_APART_MAX],found,thrown=0,cands=0,apart,i,j,n=0,k,m;double t0;
    const aw_efx_design_t *ds;aw_efx_view_t v;
    if(!aw_efx.value || cls.state!=ca_connected || !cl.worldmodel || !d_viewbuffer)return;
    t0=Sys_FloatTime();
    if(cl.worldmodel!=efx_world){
        /* a new map: a room's rows come with it; without any, the outdoor table by cell */
        efx_world=cl.worldmodel;efx_room_rows(efx_world);efx_room=efx_count>0;efx_cell_valid=0;
    }
    VectorCopy(r_origin,view);
    if(efx_room){VectorCopy(view,src);unit=1.0f;}
    else{
        int cx,cy;
        if(!R_SkyExterior() || !AW_WorldToSource(sv.name,view,src))return;
        cx=(int)floor(src[0]/EFX_CELL);cy=(int)floor(src[1]/EFX_CELL);
        if(!efx_cell_valid || cx!=efx_cell[0] || cy!=efx_cell[1])efx_place_load(cx,cy);
        unit=AW_EFX_LOCAL;
    }
    if(!efx_count || !efx_designs())return;
    range=aw_efx_range.value;if(!(range>=256))range=256;if(range>8192)range=8192;
    apart=aw_efx_apart.value!=0;
    for(i=0;i<efx_count;i++){
        efx_row_t *r=&efx_rows[i];
        dx=(r->origin[0]-src[0])*unit;dy=(r->origin[1]-src[1])*unit;dz=(r->origin[2]-src[2])*unit;
        z=dx*vpn[0]+dy*vpn[1]+dz*vpn[2];
        if(z<-EFX_BEHIND)continue;                                    /* wholly behind the view */
        d=dx*dx+dy*dy+dz*dz;
        if(!(d<range*range))continue;
        if(r->reference && AW_ObjectDisabled(r->reference))continue;  /* its activator taken or disabled */
        if(r->design==EFX_DESIGN_UNKNOWN)r->design=AW_EfxDesignOf(efx_table,r->kind,r->variant);
        ds=r->design>=0?&efx_table->design[r->design]:NULL;
        cand_thrown[cands]=(unsigned char)(apart && ds && ds->apart);
        /* LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72: a thrown row whose particles all show nothing from here: not emitted */
        if(cand_thrown[cands] && (deep=AW_EfxDotDepth(ds,r->scale,xscaleshrink,yscaleshrink))>0 && z>=deep){
            efx_dots_past++;continue;
        }
        cand_d[cands]=d;cand_row[cands++]=i;
    }
    /* the nearest AW_EFX_DRAW_MAX rows, and with aw_efx_apart the thrown rows' nearest AW_EFX_APART_MAX apart */
    found=AW_EfxChoose(cand_d,cand_thrown,cands,apart,near_rows,thrown_rows,&thrown);
    for(j=0;j<found && n<AW_EFX_SPRITES_MAX;j++){
        m=efx_emit(&efx_rows[cand_row[near_rows[j]]],efx_sprites+n,AW_EFX_SPRITES_MAX-n);
        if(m<0)continue;
        n+=m;
        efx_rows_used++;
    }
    /* the thrown rows into their own AW_EFX_SPRITES_MAX, after the others' N */
    for(j=0,k=n;j<thrown && k<n+AW_EFX_SPRITES_MAX;j++){
        m=efx_emit(&efx_rows[cand_row[thrown_rows[j]]],efx_sprites+k,n+AW_EFX_SPRITES_MAX-k);
        if(m<0)continue;
        k+=m;
        efx_rows_used++;efx_thrown_used++;
    }
    if(k>0){
        memset(&v,0,sizeof v);
        v.buffer=(unsigned char *)d_viewbuffer;v.rowbytes=screenwidth;
        v.zbuffer=d_pzbuffer;v.zwidth=(int)d_zwidth;
        v.left=d_vrectx;v.top=d_vrecty;v.right=r_refdef.vrectright-1;v.bottom=r_refdef.vrectbottom-1;
        VectorCopy(r_origin,v.origin);VectorCopy(r_pright,v.right_axis);VectorCopy(r_pup,v.up_axis);
        VectorCopy(r_ppn,v.forward);
        v.xcenter=xcenter;v.ycenter=ycenter;v.xscale=xscaleshrink;v.yscale=yscaleshrink;v.night=d_nightshade;
        /* thrown sprites: the two parts, each its own budget (LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72); none: as before */
        if(k>n)AW_EfxDrawApart(efx_table,efx_sprites,k,n,&v,AW_EfxWorldRule(),NULL,AW_EfxWorldPixels(),&efx_counts);
        else if(AW_EfxWorldRule())AW_EfxDrawKinds(efx_table,efx_sprites,n,&v,NULL,AW_EfxWorldPixels(),&efx_counts);
        else AW_EfxDraw(efx_table,efx_sprites,n,&v,AW_EfxWorldPixels(),&efx_counts);
    }
    efx_seconds+=Sys_FloatTime()-t0;efx_frames++;
}

void AW_EfxWorldStatus(void)
{
    unsigned long f=efx_frames?efx_frames:1;
    Con_Printf("Effect kinds (aw_efx %d, aw_efx_rule %d: %s, aw_efx_range %d, aw_efx_pixels %lu): %d rows here (%s), %d "
               "past %d left out; the designs %s (%lu bytes)\n",(int)aw_efx.value,AW_EfxWorldRule(),
               AW_EfxWorldRule()?"each kind its budget":"the nearest first",(int)aw_efx_range.value,AW_EfxWorldPixels(),
               efx_count,efx_room?"the room's":"the outdoor cells'",efx_dropped,EFX_ROWS,
               efx_state>0?"loaded":efx_state<0?efx_why:"not needed yet",efx_bytes);
    Con_Printf("Effect kinds since the last status: %lu frames in %ld us a frame; %lu rows emitting, %lu sprites, %lu "
               "drawn (%lu thinned), %lu left out and %lu hidden, %lu pixels visited and %lu written a frame\n",efx_frames,
               efx_frames?(long)(efx_seconds*1e6/efx_frames):0L,efx_rows_used/f,efx_counts.sprites/f,efx_counts.drawn/f,
               efx_counts.thinned/f,efx_counts.over/f,efx_counts.hidden/f,efx_counts.visited/f,efx_counts.pixels/f);
    if(efx_undesigned)Con_Printf("Effect kinds: %lu rows a frame of a kind and variant the table holds no design of "
                                 "(not drawn)\n",efx_undesigned/f);
    /* LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72 */
    Con_Printf("Thrown particles (aw_efx_apart %d: %s): %lu rows a frame emitting apart (at most %d, their own %d "
               "sprites), %lu a frame past the depth where they show nothing\n",(int)aw_efx_apart.value,
               aw_efx_apart.value?"apart from the nearest rows":"among the nearest rows",efx_thrown_used/f,
               AW_EFX_APART_MAX,AW_EFX_SPRITES_MAX,efx_dots_past/f);
    {int k,kept=0,ready=0;
     for(k=0;k<AW_EFX_SEE_COLOURS;k++){kept+=sees[k].used;ready+=sees[k].used && sees[k].built>=512;}
     Con_Printf("See-through colours of the puffs and the haze: %d kept of %d, %d ready; %lu of the effect kinds left out while "
                "their colour was built\n",kept,AW_EFX_SEE_COLOURS,ready,efx_waits);
     /* the puffs' width (aw_atmos.c aw_puff_width), for the A/B of the two widths on one image */
     Con_Printf("Puffs: %d x their particle size across (aw_puff_width, saved; 1 the default)\n",AW_EfxPuffWidth());}
    efx_seconds=0;efx_frames=efx_rows_used=efx_undesigned=0;efx_waits=0;memset(&efx_counts,0,sizeof efx_counts);
    efx_thrown_used=efx_dots_past=0;
}

void AW_EfxWorldInit(void)
{
    Cvar_RegisterVariable(&aw_efx);
    Cvar_RegisterVariable(&aw_efx_rule);
    Cvar_RegisterVariable(&aw_efx_range);
    Cvar_RegisterVariable(&aw_efx_pixels);
    Cvar_RegisterVariable(&aw_efx_apart);
    aw_efx_draw=efx_frame;
}
