/* SPDX-License-Identifier: GPL-2.0-or-later
 * Palette sets per area (PALETTE-PER-AREA-72, docs/PALETTE_PER_AREA.md).
 *
 * The game draws with one shown palette (host_basepal), one light table (host_colormap, the colormap every surface and
 * model is lit through) and one fog table (aw_fog.c, gfx/fog.lmp). An area may show a set of its own: gfx/palsetNNN.aps
 * (tools/palette_sets.py, config/palette-sets.json), read into those same three buffers, so no pointer changes and
 * nothing more is resident; what is built from them follows (r_sky.c R_PaletteChanged: the sky grids when the palette
 * differs, the warm and tint light tables, the sky and fog colour tables, the surface cache). Set 0 is the shared one
 * (gfx/palette.lmp, colormap.lmp, fog.lmp, read again): an area without a set of its own draws byte for byte as before.
 *
 * Which set: a room's own row of world/interior-fog.awf (byte 21, aw_fog.c AW_RoomPaletteSet); an exterior map's
 * worldspawn key "_chim_palette" (written into the frame maps of the set's stores, read at map begin). The check runs
 * at the start of every frame's sky setup (r_sky.c R_SetSkyFrame), so the switch lands on the first frame of the new
 * map: behind a loading screen (doors, travel, propylons: their picture has its own palette) or inside the held frame
 * of a region crossing (view.c pushes the shown palette when the held frame is released).
 *
 * Kinds: 1, a whole set (the area's textures are quantized onto its palette; today Solstheim's, equal to the shared
 * palette with the ice ramp); 2, light tables only (the textures stay on the shared palette: the set's colormap maps
 * a shared entry at each light row into the set's palette, and r_sky.c's light tables take the texel's colour from
 * the shared palette, r_texel_palette, 768 bytes held only while such a set shows a palette that differs). Flag 1
 * (bit 0): the red placement tint keeps its floor (r_sky.c R_RedTintFloor), as a listed room's does.
 *
 * aw_palette_sets 1 (default, saved): areas show their sets; 0: the shared set everywhere (every area compared with
 * the shared palette). aw_palette_set_status: the set showing, the one asked for, the last switch's time and bytes.
 * Nothing here is game state: the set follows the map and the room every frame (no New Game reset). */
#include "quakedef.h"
#include "aw_tryalloc.h"

#define PALSET_HEAD 16
#define PALSET_PALETTE 768
#define PALSET_COLORMAP 16384
#define PALSET_FOG 4096
#define PALSET_BYTES (PALSET_HEAD+PALSET_PALETTE+PALSET_COLORMAP+PALSET_FOG)
#define PALSET_WHOLE 1
#define PALSET_TABLES 2
#define PALSET_FLAGS_KNOWN 1
#define PALSET_KEY "\"_chim_palette\""

unsigned char *AW_FogColourTable(void);
int AW_RoomPaletteSet(void);
void R_PaletteChanged(int palette,int tables);
void AW_PaletteSetInit(void);
extern const unsigned char *r_texel_palette;
extern int r_palette_flags;
extern void (*r_palette_frame)(void);
extern void (*aw_palette_map_begin)(const char *);
extern int v_palette_serial;

static cvar_t aw_palette_sets={"aw_palette_sets","1",true};
static int palset_current,palset_kind,palset_wanted,palset_refused=-1;
static int palset_map;                   /* the map's "_chim_palette", 0 none */
static char palset_map_name[sizeof sv.name];
static int palset_switches,palset_last_ms,palset_last_bytes;
static unsigned char *palset_texel;      /* kind 2 with a palette that differs from the shared one only */

/* Copy BYTES bytes of F into DEST (NULL: read and drop them) in steps of a stack buffer; *CHANGED set when a byte
 * differed. 0 on a short read. */
static int palset_copy(FILE *f,unsigned char *dest,long bytes,int *changed)
{
    unsigned char chunk[512];long done=0;size_t n;
    while(done<bytes){
        n=bytes-done>(long)sizeof chunk?sizeof chunk:(size_t)(bytes-done);
        if(fread(chunk,1,n,f)!=n)return 0;
        if(dest && memcmp(dest+done,chunk,n)){*changed=1;memcpy(dest+done,chunk,n);}
        done+=(long)n;
    }
    return 1;
}
/* One file of the shared set into DEST: at least BYTES bytes, the first BYTES read. 0 when missing or short. */
static int palset_shared_file(const char *name,unsigned char *dest,long bytes,int *changed)
{
    char path[32];FILE *f=NULL;int size,ok;
    Q_strcpy_bounded(path,name,sizeof path);
    size=COM_FOpenFile(path,&f);
    if(!f)return 0;
    ok=size>=bytes && palset_copy(f,dest,bytes,changed);
    fclose(f);
    return ok;
}
/* The shared palette (gfx/palette.lmp) differs from SHOWN: 1, -1 when it cannot be read. */
static int palset_shared_differs(const unsigned char *shown,unsigned char *copy)
{
    int changed=0;
    memcpy(copy,shown,PALSET_PALETTE);
    if(!palset_shared_file("gfx/palette.lmp",copy,PALSET_PALETTE,&changed))return -1;
    return changed;
}
/* The texel palette for a kind 2 set: held only when the shared palette differs from the shown one. 0 when it cannot
 * be held (the switch then falls back to the shared set). *CHANGED set when r_texel_palette changed. */
static int palset_texel_for(int kind,int *changed)
{
    unsigned char shared[PALSET_PALETTE];int differs=0;
    if(kind==PALSET_TABLES){
        differs=palset_shared_differs(host_basepal,shared);
        if(differs<0)return 0;
    }
    if(!differs){
        if(r_texel_palette)*changed=1;
        r_texel_palette=NULL;
        if(palset_texel){free(palset_texel);palset_texel=NULL;}
        return 1;
    }
    if(!palset_texel && !(palset_texel=AW_TryMalloc(PALSET_PALETTE)))return 0;
    if(r_texel_palette!=palset_texel || memcmp(palset_texel,shared,PALSET_PALETTE))*changed=1;
    memcpy(palset_texel,shared,PALSET_PALETTE);
    r_texel_palette=palset_texel;
    return 1;
}
/* Read set INDEX into the buffers in use. 1 when it is showing; 0 when it could not be read: the buffers then hold the
 * shared set again (Sys_Error when even that cannot be read: the tables would be half of one set). */
static int palset_load(int index)
{
    char path[32];FILE *f=NULL;unsigned char head[PALSET_HEAD],*fog=AW_FogColourTable();
    int size,palette=0,tables=0,kind=0,flags=0,ok;double start=Sys_FloatTime();
    if(!host_basepal || !host_colormap)return 0;
    if(index>0){
        snprintf(path,sizeof path,"gfx/palset%03d.aps",index);
        size=COM_FOpenFile(path,&f);
        if(!f){Con_Printf("Palette set %d: %s not found; the shared set shows.\n",index,path);index=0;}
        else if(size!=PALSET_BYTES || fread(head,1,PALSET_HEAD,f)!=PALSET_HEAD || memcmp(head,"APS1",4) ||
                head[4]!=index || (head[5]!=PALSET_WHOLE && head[5]!=PALSET_TABLES) || (head[6]&~PALSET_FLAGS_KNOWN)){
            Con_Printf("Palette set %d: %s is not a palette set of this engine; the shared set shows.\n",index,path);
            fclose(f);f=NULL;index=0;
        }else{kind=head[5];flags=head[6];}
    }
    if(index>0){
        ok=palset_copy(f,host_basepal,PALSET_PALETTE,&palette) && palset_copy(f,host_colormap,PALSET_COLORMAP,&tables) &&
           palset_copy(f,fog,PALSET_FOG,&tables);
        fclose(f);
        if(ok)ok=palset_texel_for(kind,&tables);
        if(!ok){Con_Printf("Palette set %d: cannot be read; the shared set shows.\n",index);index=0;kind=flags=0;}
    }
    if(!index){
        if(!palset_shared_file("gfx/palette.lmp",host_basepal,PALSET_PALETTE,&palette) ||
           !palset_shared_file("gfx/colormap.lmp",host_colormap,PALSET_COLORMAP,&tables) ||
           (fog && !palset_shared_file("gfx/fog.lmp",fog,PALSET_FOG,&tables)) || !palset_texel_for(0,&tables))
            Sys_Error("Palette sets: the shared palette, colormap or fog table cannot be read again");
    }
    r_palette_flags=flags;
    if(palette)v_palette_serial++;
    if(palette || tables)R_PaletteChanged(palette,tables);
    palset_current=index;palset_kind=kind;palset_switches++;
    palset_last_bytes=PALSET_PALETTE+PALSET_COLORMAP+(fog?PALSET_FOG:0)+(index?PALSET_HEAD:0)+
        (kind==PALSET_TABLES?PALSET_PALETTE:0);
    palset_last_ms=(int)((Sys_FloatTime()-start)*1000+.5);
    return index>0 || !palset_wanted;
}
/* The set this frame asks for: the room's (an interior), the map's (an exterior), 0 with switching off. */
static int palset_want(void)
{
    if(!aw_palette_sets.value || !sv.active)return 0;
    if(AW_Interior())return AW_RoomPaletteSet();
    return !strcmp(palset_map_name,sv.name)?palset_map:0;
}
static void palset_frame(void)
{
    int want=palset_want();
    palset_wanted=want;
    if(want==palset_current || want==palset_refused)return;
    if(!palset_load(want))palset_refused=want;     /* tried once per map: the shared set shows until the next map */
}
/* Map begin (aw_scenery.c AW_SceneryBegin): the worldspawn's "_chim_palette" (1..255; none or anything else: 0). */
static void palset_map_begin(const char *entities)
{
    const char *p=entities,*end;int value=0,n=(int)sizeof PALSET_KEY-1;
    palset_map=0;palset_refused=-1;
    Q_strcpy_bounded(palset_map_name,sv.name,sizeof palset_map_name);
    while(p && *p && *p!='{')p++;
    if(!p || !*p)return;
    for(end=p;*end && *end!='}';end++)
        ;
    for(;p+n<=end;p++)if(!strncmp(p,PALSET_KEY,n))break;
    if(p+n>end)return;
    for(p+=n;p<end && *p!='"';p++)
        ;
    for(p++;p<end && *p>='0' && *p<='9' && value<=255;p++)value=value*10+*p-'0';
    if(p<end && *p=='"' && value>=1 && value<=255)palset_map=value;
}
static void palset_status(void)
{
    Con_Printf("Palette set: %d (%s), asked for %d, switching %s (aw_palette_sets, default 1).\n",palset_current,
        !palset_current?"the shared set":palset_kind==PALSET_WHOLE?"a whole set":"light tables only",palset_wanted,
        aw_palette_sets.value?"on":"off");
    Con_Printf("Flags %d (1: red tint floor), texel palette %s; last switch %d ms, %d bytes read, %d switches.\n",
        r_palette_flags,r_texel_palette?"held (768 bytes)":"the shown one",palset_last_ms,palset_last_bytes,
        palset_switches);
    if(palset_refused>0)Con_Printf("Set %d could not be read on this map; the shared set shows.\n",palset_refused);
}
void AW_PaletteSetInit(void)
{
    Cvar_RegisterVariable(&aw_palette_sets);
    Cmd_AddCommand("aw_palette_set_status",palset_status);
    r_palette_frame=palset_frame;
    aw_palette_map_begin=palset_map_begin;
}
