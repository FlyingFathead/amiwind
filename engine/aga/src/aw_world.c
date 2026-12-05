/* SPDX-License-Identifier: GPL-2.0-or-later
 * One resident terrain BSP with explicit local origins. Source coordinates
 * survive crossings; network/render coordinates stay bounded inside a region.
 */
#include "quakedef.h"
#include "aw_maps.h"
#include "aw_region.h"
#include "aw_world.h"
#include "aw_town.h"
#include "aw_tryalloc.h"
#include <stdint.h>
typedef struct {float origin[3],core[4],cover[4];} terrain_region_t;
static terrain_region_t *regions;
/* Town handoffs in town-table order: world directory slots 0/1 (Seyda,
 * Balmora) or the table's own frame for later towns whose map is installed. */
static terrain_region_t towns[AW_TOWN_COUNT];
static int town_ready[AW_TOWN_COUNT];
static int count,attempted;
static uint32_t word(const byte *p){return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
static float number(const byte *p){uint32_t n=word(p);float f;memcpy(&f,&n,4);return f;}
/* One 64-byte name from the catalogue; NUL-terminated, no control characters. */
static int region_label(FILE *f,long at,char *out) {
    int i;
    if(fseek(f,at,SEEK_SET) || fread(out,1,64,f)!=64 || !memchr(out,0,64))return 0;
    for(i=0;out[i];i++)if((unsigned char)out[i]<32)return 0;
    return 1;
}
/* Original game CELL coordinates, not generated terrain-region IDs. Cache one
 * lookup per visited cell; opening a map or drawing the HUD costs no per-frame
 * filesystem traffic. Fixed disk rows avoid keeping a second world map in RAM.
 * ARN2 rows also name the original cell (Balmora, a camp, a ruin): the label
 * is then "Region / Place". ARN1 (region only) is still read. The region's
 * catalogue index is kept with the label (AW_RegionIndexAt: region weather). */
static int region_index=-1;
/* MAP-VERSION-2-DEFAULT-68: the cached row's two names apart (AW_CellNameAt) */
static char cell_region[64],cell_place[64];
/* CHIM-CROSSING-SLUGGISH-43: what is small stays in memory. The whole catalogue, read once at the first lookup and
 * kept compact: a cell 6 bytes (x, y, the region's and the place's label number, 255 none), the labels without their
 * padding (16 regions and 100 places, 1,745 bytes on the v0.0.72 world: 1,560 cells, 11,337 bytes in all, against the
 * file's 32,400). A new cell then reads no file; before, every crossing opened the catalogue and searched it on disk
 * (22 to 24 ms in the v0.0.72-dev4 sessions). A catalogue past NAMES_RESIDENT bytes, or one that does not read, keeps
 * the disk search per new cell below. AW_RegionNamesFlush forgets it (the next lookup reads it again). */
#define NAMES_RESIDENT (16*1024L)
#define NAMES_NONE 255
typedef struct {short x,y;unsigned char index,where;} name_cell_t;
static name_cell_t *name_cells;static char *name_pool;static unsigned short *name_at;
static int name_cell_n,name_names,name_places,name_tried,names_cached;
void AW_RegionNamesFlush(void){
    if(name_cells)free(name_cells);
    if(name_pool)free(name_pool);
    if(name_at)free(name_at);
    name_cells=NULL;name_pool=NULL;name_at=NULL;name_cell_n=name_names=name_places=name_tried=0;names_cached=0;
}
/* label I of the catalogue's 64-byte labels at RAW, checked as region_label does; its length, -1 not a label */
static int names_label(const byte *raw,unsigned i){
    const byte *l=raw+(long)i*64;int n;
    if(!memchr(l,0,64))return -1;
    for(n=0;l[n];n++)if(l[n]<32)return -1;
    return n;
}
static void names_load(void){
    FILE *f=NULL;byte *raw=NULL,*rows;int size,head,width,i;unsigned names,places=0,cells,labels,k;long pool=0,bytes;
    name_tried=1;
    size=COM_FOpenFile("world/region-names.awn",&f);
    if(!f)return;
    if(size<16 || size>256*1024 || !(raw=(byte *)AW_TryMalloc(size)) || fread(raw,1,(size_t)size,f)!=(size_t)size)goto out;
    if(!memcmp(raw,"ARN1",4)){head=12;width=12;cells=word(raw+8);}
    else if(!memcmp(raw,"ARN2",4)){head=16;width=16;places=word(raw+8);cells=word(raw+12);}
    else goto out;
    names=word(raw+4);
    if(names>1024 || places>1024 || cells>65536 || size!=head+(long)(names+places)*64+(long)cells*width)goto out;
    labels=names+places;
    if(labels>=NAMES_NONE)goto out;
    for(k=0;k<labels;k++){i=names_label(raw+head,k);pool+=i<0?1:i+1;}
    bytes=(long)cells*(long)sizeof(name_cell_t)+(long)labels*2+pool;
    if(bytes>NAMES_RESIDENT)goto out;
    if(!(name_cells=(name_cell_t *)AW_TryMalloc((int)(cells*sizeof(name_cell_t)+1))) ||
       !(name_at=(unsigned short *)AW_TryMalloc((int)(labels*2+2))) || !(name_pool=(char *)AW_TryMalloc((int)(pool+1)))){
        AW_RegionNamesFlush();name_tried=1;goto out;
    }
    for(pool=0,k=0;k<labels;k++){
        i=names_label(raw+head,k);
        name_at[k]=(unsigned short)pool;
        if(i<0){name_pool[pool++]=1;continue;}      /* not a label: its cells answer no name (as region_label) */
        memcpy(name_pool+pool,raw+head+(long)k*64,(size_t)i+1);pool+=i+1;
    }
    rows=raw+head+(long)labels*64;
    for(k=0;k<cells;k++){
        const byte *r=rows+(long)k*width;int32_t rx=(int32_t)word(r),ry=(int32_t)word(r+4);
        unsigned index=word(r+8),where=width==16?word(r+12):0xFFFFFFFFu;
        if(rx<-32768 || rx>32767 || ry<-32768 || ry>32767){AW_RegionNamesFlush();name_tried=1;goto out;}
        name_cells[k].x=(short)rx;name_cells[k].y=(short)ry;
        /* a label number past the catalogue's: no name for that cell (the disk search said none) */
        name_cells[k].index=(unsigned char)(index==0xFFFFFFFFu?NAMES_NONE:index<names?index:NAMES_NONE-1);
        name_cells[k].where=(unsigned char)(where==0xFFFFFFFFu?NAMES_NONE:where<places?where:NAMES_NONE-1);
    }
    name_cell_n=(int)cells;name_names=(int)names;name_places=(int)places;
 out:
    if(raw)free(raw);
    fclose(f);
}
/* the resident label I (0..names+places-1), NULL when it did not read */
static const char *names_text(unsigned i){
    const char *s=name_pool+name_at[i];
    return *s==1?NULL:s;
}
/* the cell X Y from the resident catalogue into title, cell_region, cell_place and region_index (as the disk search) */
static void names_find(int x,int y,char *title){
    int lo=0,hi=name_cell_n,mid;const char *r=NULL,*p=NULL;
    while(lo<hi){
        const name_cell_t *c;
        mid=lo+(hi-lo)/2;c=&name_cells[mid];
        if(c->x==x && c->y==y){
            if(c->index==NAMES_NONE-1 || c->where==NAMES_NONE-1)return;        /* a label number past the catalogue's */
            if(c->index!=NAMES_NONE && !(r=names_text(c->index)))return;
            if(c->where!=NAMES_NONE && !(p=names_text((unsigned)(name_names+c->where))))return;
            if(r){strcpy(title,r);region_index=c->index;strcpy(cell_region,r);}
            if(p){if(title[0])strcat(title," / ");strcat(title,p);strcpy(cell_place,p);}
            return;
        }
        if(c->x<x || (c->x==x && c->y<y))lo=mid+1;else hi=mid;
    }
}
const char *AW_RegionNameAt(const float *position){
    static int old_x,old_y;
    static char title[132];
    FILE *f=NULL;byte header[16],row[16];char place[64];long base,offset;
    int size,x,y,lo,hi,mid,rx,ry,head,width;
    unsigned names,places=0,cells,index,where;
    if(!isfinite(position[0]) || !isfinite(position[1]) ||
       fabs(position[0])>2000000 || fabs(position[1])>2000000)return NULL;
    /* floor is essential west/south of zero: C truncation selects the wrong cell. */
    x=(int)floor(position[0]/8192.0);y=(int)floor(position[1]/8192.0);
    if(!name_tried)names_load();
    if(names_cached && old_x==x && old_y==y)return title[0]?title:NULL;
    names_cached=1;old_x=x;old_y=y;title[0]=0;region_index=-1;cell_region[0]=cell_place[0]=0;
    if(name_cells){
        names_find(x,y,title);
        if(!title[0]){region_index=-1;cell_region[0]=cell_place[0]=0;}
        return title[0]?title:NULL;
    }
    size=COM_FOpenFile("world/region-names.awn",&f);if(!f)return NULL;base=ftell(f);
    if(base<0 || size<12 || fread(header,1,12,f)!=12)goto done;
    if(!memcmp(header,"ARN1",4)){head=12;width=12;cells=word(header+8);}
    else if(!memcmp(header,"ARN2",4) && size>=16 && fread(header+12,1,4,f)==4){
        head=16;width=16;places=word(header+8);cells=word(header+12);
    }else goto done;
    names=word(header+4);
    if(names>1024 || places>1024 || cells>65536 ||
       size!=head+(long)(names+places)*64+(long)cells*width)goto done;
    offset=base+head+(long)(names+places)*64;lo=0;hi=(int)cells;
    while(lo<hi){
        mid=lo+(hi-lo)/2;
        if(fseek(f,offset+(long)mid*width,SEEK_SET) || fread(row,1,width,f)!=(size_t)width)goto done;
        rx=(int32_t)word(row);ry=(int32_t)word(row+4);
        if(rx==x && ry==y){
            index=word(row+8);where=width==16?word(row+12):0xFFFFFFFFu;
            if(index!=0xFFFFFFFFu && (index>=names || !region_label(f,base+head+(long)index*64,title))){title[0]=0;goto done;}
            if(index!=0xFFFFFFFFu){region_index=(int)index;strcpy(cell_region,title);}
            if(where!=0xFFFFFFFFu){
                if(where>=places || !region_label(f,base+head+(long)(names+where)*64,place)){title[0]=0;goto done;}
                if(title[0])strcat(title," / ");
                strcat(title,place);strcpy(cell_place,place);
            }
            goto done;
        }
        if(rx<x || (rx==x && ry<y))lo=mid+1;else hi=mid;
    }
done:
    if(!title[0]){region_index=-1;cell_region[0]=cell_place[0]=0;}
    fclose(f);return title[0]?title:NULL;
}
/* MAP-VERSION-2-DEFAULT-68: the name the original gives the exterior cell at POSITION (OpenMW mwworld/worldimp.cpp
 * World::getCellName, the map window's title): the cell's own name (Seyda Neen, Mournhold, Great Bazaar), else its
 * region's display name as the game data has it (REGN FNAM: Bitter Coast Region; Bloodmoon's own carry "Solstheim, ");
 * NULL when the cell has neither (the caller then says the GMST sDefaultCellname). The same cached row as
 * AW_RegionNameAt: no further disk read. */
const char *AW_CellNameAt(const float *position){
    if(!AW_RegionNameAt(position))return NULL;
    return cell_place[0]?cell_place:cell_region[0]?cell_region:NULL;
}
/* The original region's catalogue index (sorted region IDs) of the cell at
 * position, -1 when the cell has no region or the catalogue is missing. */
int AW_RegionIndexAt(const float *position){
    if(!AW_RegionNameAt(position))return -1;
    return region_index;
}
static int valid_town(const terrain_region_t *t){
    int k;
    for(k=0;k<3;k++)if(!isfinite(t->origin[k]) || fabs(t->origin[k])>1000000)return 0;
    for(k=0;k<2;k++)if(!(t->core[k]>=-AW_COORD_BOUND && t->core[k+2]<=AW_COORD_BOUND && t->core[k]<t->core[k+2]))return 0;
    return 1;
}
/* A table frame joins the world only when its arrival alias map exists. */
static void table_towns(void){
    int i,k;char path[40];const aw_town_t *t;
    for(i=0;i<AW_TOWN_COUNT;i++){
        t=AW_Town(i);if(t->world_slot>=0 || !t->handoff)continue;
        for(k=0;k<3;k++)towns[i].origin[k]=t->origin[k];
        for(k=0;k<4;k++)towns[i].core[k]=t->core[k];
        if(!valid_town(&towns[i]))continue;
        if(AW_SceneMapSize(t->name,path,sizeof(path))>=124)town_ready[i]=1;
    }
}
/* One 52-byte directory row: its name (PREFIX and the index I), origin, core and cover, checked. */
static int read_row(FILE *f,const char *prefix,int i,terrain_region_t *r){
    byte row[52];char expected[16];int k;
    if(fread(row,1,52,f)!=52)return 0;
    sprintf(expected,"%s%04ld",prefix,(long)i);if(memcmp(row,expected,7) || row[7])return 0;
    for(k=0;k<3;k++)r->origin[k]=number(row+8+k*4);
    for(k=0;k<4;k++){r->core[k]=number(row+20+k*4);r->cover[k]=number(row+36+k*4);}
    for(k=0;k<3;k++)if(!isfinite(r->origin[k]) || fabs(r->origin[k])>1000000)return 0;
    for(k=0;k<2;k++)if(!(r->core[k]<r->core[k+2] && r->cover[k]<=r->core[k]-896 &&
        r->cover[k+2]>=r->core[k+2]+896 && r->cover[k]>-AW_COORD_BOUND && r->cover[k+2]<AW_COORD_BOUND))return 0;
    return 1;
}
/* Rows 0..count_vf-1 are Vvardenfell's region maps (world/regions.awr, vfNNNN), the rows after them Solstheim's
 * frame maps (world/regions-sl.awr, slNNNN, terrain IDs from AW_SOLSTHEIM_TERRAIN_BASE): one table, so a Solstheim
 * cell is found by its coordinates exactly as a Vvardenfell one (WORLD-REGION-NAMES-VF-ONLY-64). After those,
 * Mournhold's district frame maps (world/regions-mh.awr, mhNNNN, terrain IDs from AW_MOURNHOLD_TERRAIN_BASE): the
 * Tribunal layer's own small map, the same row form as Solstheim's file. */
static int count_vf,count_sl;
static int row_terrain(int i){
    if(i<count_vf)return i;
    return i<count_vf+count_sl?AW_SOLSTHEIM_TERRAIN_BASE+i-count_vf:AW_MOURNHOLD_TERRAIN_BASE+i-count_vf-count_sl;
}
static int terrain_row(int t){
    if(t<0)return -1;
    if(t<AW_SOLSTHEIM_TERRAIN_BASE)return t<count_vf?t:-1;
    if(t<AW_MOURNHOLD_TERRAIN_BASE){t-=AW_SOLSTHEIM_TERRAIN_BASE;return t<count_sl?count_vf+t:-1;}
    t=count_vf+count_sl+t-AW_MOURNHOLD_TERRAIN_BASE;return t<count?t:-1;
}
static void row_name(int i,char *out){AW_TerrainName(row_terrain(i),out);}
/* A layer's rows file ("AWS1", u32 rows, 52 bytes a row): its row count (1..LIMIT), 0 when it is not valid. */
static int layer_rows(FILE *g,int gsize,int limit){
    byte header[8];int m;
    if(gsize<8 || fread(header,1,8,g)!=8 || memcmp(header,"AWS1",4))return 0;
    m=(int)word(header+4);return m>=1 && m<=limit && gsize==8+m*52?m:0;
}
static int load_directory(void){
    FILE *f=NULL,*g=NULL,*h=NULL;byte header[8],row[52];int size,gsize,hsize,n=0,m=0,d=0,i,k,t;terrain_region_t slots[2];
    if(attempted)return count>0;
    memset(slots,0,sizeof(slots));   /* a town row has no cover: zero, never the stack's (TOWN-OUTDOOR-SCRIPTS-NOT-ATTACHED-66) */
    attempted=1;size=COM_FOpenFile("world/regions.awr",&f);
    gsize=COM_FOpenFile("world/regions-sl.awr",&g);
    hsize=COM_FOpenFile("world/regions-mh.awr",&h);
    if(!f && !g && !h)return 0;
    if(f){
        if(size<64 || fread(header,1,8,f)!=8 || memcmp(header,"AWR2",4))goto bad;
        n=(int)word(header+4);if(n<1 || n>AW_SOLSTHEIM_TERRAIN_BASE || size!=64+n*52)goto bad;
        for(i=0;i<2;i++){
            if(fread(row,1,28,f)!=28)goto bad;
            for(k=0;k<3;k++)slots[i].origin[k]=number(row+k*4);
            for(k=0;k<4;k++)slots[i].core[k]=number(row+12+k*4);
            if(!valid_town(&slots[i]))goto bad;
        }
    }
    if(g && !(m=layer_rows(g,gsize,AW_MOURNHOLD_TERRAIN_BASE-AW_SOLSTHEIM_TERRAIN_BASE)))goto bad;
    if(h && !(d=layer_rows(h,hsize,AW_TERRAIN_END-AW_MOURNHOLD_TERRAIN_BASE)))goto bad;
    regions=(terrain_region_t *)AW_TryMalloc((n+m+d)*sizeof(*regions));if(!regions)goto bad;
    for(i=0;i<n;i++)if(!read_row(f,"vf",i,&regions[i]))goto bad;
    for(i=0;i<m;i++)if(!read_row(g,"sl",i,&regions[n+i]))goto bad;
    for(i=0;i<d;i++)if(!read_row(h,"mh",i,&regions[n+m+i]))goto bad;
    if(f){
        for(t=0;t<AW_TOWN_COUNT;t++){
            i=AW_Town(t)->world_slot;if(i<0 || i>1)continue;
            towns[t]=slots[i];town_ready[t]=1;
        }
        fclose(f);
    }
    if(g)fclose(g);
    if(h)fclose(h);
    count_vf=n;count_sl=m;count=n+m+d;table_towns();
    if(n)Con_Printf("Vvardenfell: %ld terrain regions; ",(long)n);
    if(m)Con_Printf("Solstheim: %ld frame maps; ",(long)m);
    if(d)Con_Printf("Mournhold: %ld frame maps; ",(long)d);
    Con_Printf("%ld directory bytes.\n",(long)((n+m+d)*sizeof(*regions)));return 1;
bad:
    if(f)fclose(f);
    if(g)fclose(g);
    if(h)fclose(h);
    free(regions);regions=NULL;count=count_vf=count_sl=0;memset(town_ready,0,sizeof(town_ready));
    Con_Printf("Invalid or unavailable Vvardenfell region directory.\n");return 0;
}
/* Town with a world handoff (directory slot or table frame), or -1. */
static int world_town(const char *name){
    int t=AW_TownFind(name);const aw_town_t *row=AW_Town(t);
    return row && (row->world_slot>=0 || row->handoff)?t:-1;
}
/* OUTDOOR-CREATURES-MISSING-66: the open-world frame of town T (its map's origin and core, the same rows AW_CellMap
 * reads), 1 when ready. The actor table's creatures of the cells inside the core join with the town map. */
int AW_TownFrame(const char *map,float *origin,float *core){
    int k,t=AW_TownFind(map);
    if(t<0 || t>=AW_TOWN_COUNT || !load_directory() || !town_ready[t])return 0;
    for(k=0;k<3;k++)origin[k]=towns[t].origin[k];
    for(k=0;k<4;k++)core[k]=towns[t].core[k];
    return 1;
}
static terrain_region_t *source(const char *name){
    int i=AW_TerrainId(name),t=world_town(name);
    if(i<0 && t<0)return NULL;
    if(!load_directory())return NULL;
    if(i>=0)return (i=terrain_row(i))>=0?&regions[i]:NULL;
    return town_ready[t]?&towns[t]:NULL;
}
/* A destination exists when its scene map does: a region map, or for a town
 * its own map or, on a CHIM disk, its CHIM frame map (AW_SceneMapSize), so a
 * pure-CHIM disk without the towns' legacy maps keeps coordinate teleports
 * and walking into a town from the open world. */
static int target_map(const char *target){
    char path[64];return AW_SceneMapSize(target,path,sizeof(path))>=124;
}
static int inside(const float *point,const float *box,float margin){
    int k;for(k=0;k<2;k++)if(!(point[k]>=box[k]-margin && point[k]<box[k+2]+margin))return 0;
    return 1;
}
/* CHIM-FRAME-SOURCE-CONVERSION-59: a CHIM frame map (the towns on CHIM, the streamed regions) has no row in the
 * open-world region table; its own conversion lives with the loaded frame. Chim_Init (chim/chim_world.c) sets these
 * hooks; each answers only for the frame map that is loaded (NAME is that map's name) and only while chim_frame_source
 * is 1 (0: the region table alone, the method before v0.0.59, for an A/B). NULL without CHIM data (legacy disks, the
 * native fixtures): every answer is then the region table's, as before. */
int (*aw_world_chim_source)(const char *name,const float *local,float *world);
int (*aw_world_chim_local)(const char *name,const float *world,float *local);
int (*aw_world_chim_contains)(const char *name,const float *local);
/* The region table alone (the open-world region maps and the towns' handoff rows). Called only by the shared
 * conversion below; every other file asks AW_WorldToSource / AW_SourceToWorld (tests/test_frame_conversion.py). */
int AW_RegionWorldToSource(const char *name,const float *local,float *world){
    terrain_region_t *r=source(name);int k;if(!r)return 0;
    for(k=0;k<3;k++)if(!isfinite(local[k]))return 0;
    for(k=0;k<3;k++)world[k]=(local[k]+r->origin[k])*4;
    return 1;
}
int AW_RegionSourceToWorld(const char *name,const float *world,float *local){
    terrain_region_t *r=source(name);int k;if(!r)return 0;
    for(k=0;k<3;k++)if(!isfinite(world[k]))return 0;
    for(k=0;k<3;k++)local[k]=world[k]*.25f-r->origin[k];
    return 1;
}
/* The one conversion every caller uses: map units of the map NAME to the original game's coordinates. The region
 * table first (a region map, a town's handoff row: answers as before, so region maps and rooms are unchanged), then
 * the loaded CHIM frame. Costs on a region map or a room nothing more than before; on a frame map one pointer test and
 * one name compare after the region table said no. */
int AW_WorldToSource(const char *name,const float *local,float *world){
    if(AW_RegionWorldToSource(name,local,world))return 1;
    return aw_world_chim_source && aw_world_chim_source(name,local,world);
}
/* Inverse of AW_WorldToSource: original coordinates to this map's local ones (the same order). */
int AW_SourceToWorld(const char *name,const float *world,float *local){
    if(AW_RegionSourceToWorld(name,world,local))return 1;
    return aw_world_chim_local && aw_world_chim_local(name,world,local);
}
/* World bounds (aw_bounds.c): the map-unit centre of every open-world map's
 * core, the lookup table of the cells the world holds. Returns the count (0:
 * no directory), writing at most max x,y pairs. */
int AW_WorldRegionCentres(float *xy,int max){
    int i;
    if(!load_directory())return 0;
    for(i=0;i<count && i<max;i++){
        xy[i*2]=regions[i].origin[0]+(regions[i].core[0]+regions[i].core[2])*.5f;
        xy[i*2+1]=regions[i].origin[1]+(regions[i].core[1]+regions[i].core[3])*.5f;
    }
    return count;
}
/* Inside the map's terrain: a region row's cover, else the loaded CHIM frame's chunk grid (the same 24-unit margin).
 * TOWN-OUTDOOR-SCRIPTS-NOT-ATTACHED-66: a town's row (a directory slot or a table frame) carries an origin and a core
 * but no cover, so the cover test said no for every point of a town map and the script host (aw_mwhost.c attach_map)
 * attached no placement without an edict outdoors there: the journal that runs the falling mage's script near Seyda
 * Neen, and every such scripted object of a town. A town map: the loaded CHIM frame's grid when the town is on CHIM,
 * else the town's core. */
int AW_WorldContains(const char *name,const float *local){
    terrain_region_t *r=source(name);
    if(r && r->cover[0]<r->cover[2])return inside(local,r->cover,-24);
    if(aw_world_chim_contains && aw_world_chim_contains(name,local))return 1;
    return r?inside(local,r->core,0):0;
}
int AW_WorldDestination(const char *name,const float *local,char *target,float *arrival){
    terrain_region_t *from,*to=NULL;float global[3],point[3];int i,k,id;
    if(world_town(name)<0 && AW_TerrainId(name)<0)return 0;
    from=source(name);if(!from)return 0;
    for(k=0;k<3;k++){if(!isfinite(local[k]))return 0;global[k]=local[k]+from->origin[k];}
    for(i=0;i<AW_TOWN_COUNT;i++){
        if(!town_ready[i])continue;
        for(k=0;k<3;k++)point[k]=global[k]-towns[i].origin[k];
        if(inside(point,towns[i].core,!strcmp(name,AW_Town(i)->name)?32:0)){
            if(!strcmp(name,AW_Town(i)->name))return 0;
            to=&towns[i];strcpy(target,AW_Town(i)->name);break;
        }
    }
    id=AW_TerrainId(name);
    if(!to && id>=0 && inside(local,from->core,64))return 0;
    if(!to)for(i=0;i<count;i++){
        for(k=0;k<3;k++)point[k]=global[k]-regions[i].origin[k];
        if(inside(point,regions[i].core,0)){to=&regions[i];row_name(i,target);break;}
    }
    if(!to || !strcmp(name,target))return 0;
    for(k=0;k<3;k++){arrival[k]=global[k]-to->origin[k];if(!(fabs(arrival[k])<AW_COORD_BOUND))return 0;}
    return target_map(target);
}

/* A cell's region map name (vfNNNN), for CHIM's window of region frames (type 1
 * crossings): the map whose core holds the cell's centre. 0: none, or the cell is
 * a town's (a town frame never joins a window). */
int AW_CellMap(int cx,int cy,char *name,int size){
    float world[2],arrival[3];char target[32];
    world[0]=cx*8192.0f+4096.0f;world[1]=cy*8192.0f+4096.0f;
    if(size<2 || !AW_WorldMapTarget(world,target,arrival) || AW_TerrainId(target)<0)return 0;
    strncpy(name,target,size-1);name[size-1]=0;
    return 1;
}
/* Resolve a clicked original-game XY position. Z is deliberately not inferred
 * from map colour or the current player's altitude: the destination scene checks
 * its actual standing collision before placing the player. */
int AW_WorldMapTarget(const float *world,char *target,float *arrival){
    terrain_region_t *to=NULL;float point[3];int i,k;
    if(!isfinite(world[0]) || !isfinite(world[1]) || fabs(world[0])>2000000 ||
       fabs(world[1])>2000000 || !load_directory())return 0;
    for(i=0;i<AW_TOWN_COUNT;i++){
        if(!town_ready[i])continue;
        for(k=0;k<2;k++)point[k]=world[k]*.25f-towns[i].origin[k];
        if(inside(point,towns[i].core,0)){to=&towns[i];strcpy(target,AW_Town(i)->name);break;}
    }
    if(!to)for(i=0;i<count;i++){
        for(k=0;k<2;k++)point[k]=world[k]*.25f-regions[i].origin[k];
        if(inside(point,regions[i].core,0)){to=&regions[i];row_name(i,target);break;}
    }
    if(!to)return 0;
    for(k=0;k<2;k++){arrival[k]=world[k]*.25f-to->origin[k];if(fabs(arrival[k])>=AW_COORD_BOUND)return 0;}
    arrival[2]=0;
    return target_map(target);
}
/* Whether this disk holds the open-world region table (a MiniWind holds one town and none). */
int AW_WorldHasDirectory(void){return load_directory();}
/* DEBUG-TP-MINIWIND-36: on a disk without the open-world region table (a MiniWind: one town, no open world) an
 * original-game point inside the map that is LOADED (the server's map) resolves to that map, through the shared
 * conversion (its loaded CHIM frame). 0 on a disk with the table (AW_WorldMapTarget answers there), for a point
 * outside the loaded map, or with no frame to ask. TARGET gets LOADED (at most 15 characters), ARRIVAL its local
 * X Y and 0, as AW_WorldMapTarget. */
int AW_WorldLoadedTarget(const char *loaded,const float *world,char *target,float *arrival){
    float point[3],local[3];
    if(!loaded || !*loaded || strlen(loaded)>15 || !isfinite(world[0]) || !isfinite(world[1]) ||
       fabs(world[0])>2000000 || fabs(world[1])>2000000 || load_directory())return 0;
    point[0]=world[0];point[1]=world[1];point[2]=0;
    if(!AW_SourceToWorld(loaded,point,local) || !AW_WorldContains(loaded,local) ||
       !(fabs(local[0])<AW_COORD_BOUND && fabs(local[1])<AW_COORD_BOUND))return 0;
    strcpy(target,loaded);arrival[0]=local[0];arrival[1]=local[1];arrival[2]=0;
    return target_map(target);
}
