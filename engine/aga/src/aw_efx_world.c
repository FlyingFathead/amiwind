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
 *             spray, by cell, in the original's units), the 3 x 3 cells around the view read when the view enters a
 *             cell, as the smoke's and the glow's (aw_atmos.c). The volcanoes' steam and the chimneys' smoke keep their
 *             own path (aw_atmos.c smoke_update, world/smoke.aws): the same puff rule (AW_EfxPuffAge), their own sprite.
 * Each frame the nearest EFX_DRAW_MAX rows in front within aw_efx_range local units that no script disabled
 * (AW_ObjectDisabled, by the row's reference: a taken or disabled activator takes its effect with it, over saves too)
 * emit their sprites: a plume at its placement plus the design's centre, turned about the vertical by the placement and
 * scaled by it; the puffs and the bubbles from their emitter along the design's direction, turned the same way. They
 * are drawn after the particles with the particles' view (r_part.c R_DrawParticles, the hook aw_efx_draw), behind the
 * nearer surfaces, under the budget rule aw_efx_rule.
 * Settings (not saved; the image's default-game.cfg states them): aw_efx 1 on (0 off), aw_efx_rule 1 each kind its own
 * budget spread over its sprites (AW_EfxDrawKinds, the default) or 0 the frame's budget to the nearest first
 * (AW_EfxDraw, DemoWind's sessions s4 and s6), aw_efx_range 2048 (256 .. 8192), aw_efx_pixels 6000 (1000 .. 64000) the
 * frame's budget of pixels visited. dbg atmos status prints their two lines. Resident: EFX_ROWS rows of 36 bytes; the
 * designs and the frame's sprites once loaded. */
#include "quakedef.h"
#include "r_local.h"
#include "d_local.h"
#include "aw_tryalloc.h"
#include "aw_world.h"
#include "aw_sky.h"
#include "aw_efx.h"

#define EFX_ROWS 128                 /* tools/chim/room_effects.py ROOM_ROWS_MAX; the outdoor cells' rows past it dropped */
#define EFX_DRAW_MAX 16              /* rows emitting a frame, the nearest first */
#define EFX_BEHIND 128.0f            /* local units: a row this far behind the view still emits (a plume's reach) */
#define EFX_PLACES "world/efxplace.dat"
#define EFX_PLACE_MAGIC "AWXP"       /* tools/effect_kinds.py PLACE_MAGIC */
#define EFX_PLACE_ROW 26             /* tools/effect_kinds.py PLACE_ROW */
#define EFX_PLACE_ROWS_MAX 4096      /* tools/effect_kinds.py PLACE_ROWS_MAX */
#define EFX_CELL 8192.0              /* original units */

static cvar_t aw_efx={"aw_efx","1"};
static cvar_t aw_efx_rule={"aw_efx_rule","1"};
static cvar_t aw_efx_range={"aw_efx_range","2048"};
static cvar_t aw_efx_pixels={"aw_efx_pixels","6000"};
extern void (*aw_efx_draw)(void);              /* r_part.c: NULL, none */

/* a row: its place (a room's local units, or outdoors the original's), its turn about the vertical, its scale, its
 * placement's reference (0 none) and its kind */
typedef struct {float origin[3],c,s,scale;unsigned reference;int kind,seed;} efx_row_t;
static efx_row_t efx_rows[EFX_ROWS];
static int efx_count,efx_dropped,efx_room,efx_cell_valid,efx_cell[2];
static model_t *efx_world;
/* the designs, loaded once (efx_state 1), or why not (-1) */
static unsigned char *efx_raw;static aw_efx_table_t *efx_table;static aw_efx_sprite_t *efx_sprites;
static int efx_state;static const char *efx_why;static unsigned long efx_bytes;
/* since the last status */
static aw_efx_count_t efx_counts;static unsigned long efx_frames,efx_rows_used;static double efx_seconds;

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
    efx_sprites=AW_TryMalloc(AW_EFX_SPRITES_MAX*sizeof(aw_efx_sprite_t));
    if(!efx_raw || !efx_table || !efx_sprites){
        fclose(f);fclose(g);efx_drop();efx_why="not enough memory for the effect table";return 0;
    }
    if(fread(efx_raw,1,(size_t)size,f)!=(size_t)size || fread(efx_raw+size,1,(size_t)spr,g)!=(size_t)spr){
        fclose(f);fclose(g);efx_drop();efx_why="the effect table not read";return 0;
    }
    fclose(f);fclose(g);
    if(!AW_EfxParse(efx_raw,(unsigned long)size,efx_raw+size,(unsigned long)spr,efx_table,&efx_why)){efx_drop();return 0;}
    efx_bytes=(unsigned long)size+(unsigned long)spr+(unsigned long)sizeof(aw_efx_table_t)+
              (unsigned long)(AW_EFX_SPRITES_MAX*sizeof(aw_efx_sprite_t));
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
    efx_rows[efx_count++]=*r;
}
/* the room's rows: the aw_efx entities of the map's entity text ("origin", "aw_ref", "_aw_efx" "kind cos sin scale") */
static void efx_room_rows(model_t *world)
{
    char key[64],*data;efx_row_t r;int row;double ref;float k,c,s,sc;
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
            else if(!strcmp(key,"_aw_efx") && Q_sscanf(com_token,"%f %f %f %f",&k,&c,&s,&sc)==4){
                r.kind=(int)k;r.c=c;r.s=s;r.scale=sc;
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
        r.kind=row[16];r.c=(signed char)row[17]/127.0f;r.s=(signed char)row[18]/127.0f;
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

/* r_part.c R_DrawParticles, after the particles: the rows near the view emit, and their sprites are drawn */
static void efx_frame(void)
{
    float view[3],src[3],at[3],dir[3],d,best_d[EFX_DRAW_MAX],dx,dy,dz,range,unit,u,w;
    int best[EFX_DRAW_MAX],found=0,i,j,n=0,design;double t0;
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
    for(i=0;i<efx_count;i++){
        efx_row_t *r=&efx_rows[i];
        dx=(r->origin[0]-src[0])*unit;dy=(r->origin[1]-src[1])*unit;dz=(r->origin[2]-src[2])*unit;
        if(dx*vpn[0]+dy*vpn[1]+dz*vpn[2]<-EFX_BEHIND)continue;      /* wholly behind the view */
        d=dx*dx+dy*dy+dz*dz;
        if(!(d<range*range))continue;
        if(r->reference && AW_ObjectDisabled(r->reference))continue;  /* its activator taken or disabled */
        for(j=found<EFX_DRAW_MAX?found++:EFX_DRAW_MAX;j>0 && best_d[j-1]>d;j--)
            if(j<EFX_DRAW_MAX){best_d[j]=best_d[j-1];best[j]=best[j-1];}
        if(j<EFX_DRAW_MAX){best_d[j]=d;best[j]=i;}
    }
    for(j=0;j<found && n<AW_EFX_SPRITES_MAX;j++){
        efx_row_t *r=&efx_rows[best[j]];
        design=AW_EfxDesignOfKind(efx_table,r->kind);
        if(design<0)continue;
        ds=&efx_table->design[design];
        if(efx_room){VectorCopy(r->origin,at);}    /* VectorCopy is a block: braced, so the else binds */
        else if(!AW_SourceToWorld(sv.name,r->origin,at))continue;
        /* the design's direction and a plume's centre, turned about the vertical by the placement */
        dir[0]=r->c*ds->dir[0]-r->s*ds->dir[1];dir[1]=r->s*ds->dir[0]+r->c*ds->dir[1];dir[2]=ds->dir[2];
        if(ds->look==AW_EFX_PLUME){
            u=ds->centre[0]*AW_EFX_LOCAL*r->scale;w=ds->centre[1]*AW_EFX_LOCAL*r->scale;
            at[0]+=r->c*u-r->s*w;at[1]+=r->s*u+r->c*w;at[2]+=ds->centre[2]*AW_EFX_LOCAL*r->scale;
        }
        n+=AW_EfxEmit(efx_table,design,at,dir,r->scale,realtime,r->seed,efx_sprites+n,AW_EFX_SPRITES_MAX-n);
        efx_rows_used++;
    }
    if(n>0){
        memset(&v,0,sizeof v);
        v.buffer=(unsigned char *)d_viewbuffer;v.rowbytes=screenwidth;
        v.zbuffer=d_pzbuffer;v.zwidth=(int)d_zwidth;
        v.left=d_vrectx;v.top=d_vrecty;v.right=r_refdef.vrectright-1;v.bottom=r_refdef.vrectbottom-1;
        VectorCopy(r_origin,v.origin);VectorCopy(r_pright,v.right_axis);VectorCopy(r_pup,v.up_axis);
        VectorCopy(r_ppn,v.forward);
        v.xcenter=xcenter;v.ycenter=ycenter;v.xscale=xscaleshrink;v.yscale=yscaleshrink;v.night=d_nightshade;
        if(AW_EfxWorldRule())AW_EfxDrawKinds(efx_table,efx_sprites,n,&v,NULL,AW_EfxWorldPixels(),&efx_counts);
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
    efx_seconds=0;efx_frames=efx_rows_used=0;memset(&efx_counts,0,sizeof efx_counts);
}

void AW_EfxWorldInit(void)
{
    Cvar_RegisterVariable(&aw_efx);
    Cvar_RegisterVariable(&aw_efx_rule);
    Cvar_RegisterVariable(&aw_efx_range);
    Cvar_RegisterVariable(&aw_efx_pixels);
    aw_efx_draw=efx_frame;
}
