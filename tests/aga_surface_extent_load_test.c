/* SPDX-License-Identifier: GPL-2.0-or-later
 * The surface extent limit at load (ENGINE-SURFACE-EXTENT-67): the real face decoder (model.c Mod_LoadFaces,
 * CalcSurfaceExtents) compiled at each tested AW_SURF_EXTENT (tests/test_surface_extent_native.py) takes a face whose
 * texture span is exactly the limit, refuses one 16 texels wider ("Bad surface extents"), and still takes any span
 * of a special (sky, water) texture, as Quake does. */
#include <assert.h>
#include <setjmp.h>
#include "model.c"
static byte arena[4096];static int used,expect_failure;
static jmp_buf failure;
static int little_long(int n){return n;}
static short little_short(short n){return n;}
static float little_float(float n){return n;}
int (*LittleLong)(int)=little_long;
short (*LittleShort)(short)=little_short;
qboolean aw_loading_music=false; /* referenced by the streamed BSP reader */
float (*LittleFloat)(float)=little_float;
void Sys_Error(char *format,...){if(expect_failure)longjmp(failure,1);fprintf(stderr,"%s\n",format);abort();}
void *Hunk_AllocName(int size,char *name){void *p=arena+used;(void)name;size=(size+15)&~15;assert(used+size<(int)sizeof(arena));used+=size;memset(p,0,size);return p;}
int Q_strncmp(char *a,char *b,int n){return strncmp(a,b,n);}
static model_t model;static dface_t disk;static lump_t lump;
static mplane_t plane;static mtexinfo_t texinfo;static texture_t texture;
static medge_t edges[4];static mvertex_t vertices[3];static int surfedges[3]={1,2,3};
/* one triangle whose s span is SPAN texels (vecs: one texel per unit) and t span 16 */
static void setup(int span,int flags){
    memset(&model,0,sizeof(model));memset(&disk,0,sizeof(disk));memset(vertices,0,sizeof(vertices));
    edges[1].v[0]=0;edges[2].v[0]=1;edges[3].v[0]=2;
    vertices[1].position[0]=(float)span;vertices[2].position[1]=16;
    memset(&texture,0,sizeof(texture));strncpy(texture.name,"wall",15);
    memset(&texinfo,0,sizeof(texinfo));texinfo.texture=&texture;texinfo.flags=flags;
    texinfo.vecs[0][0]=texinfo.vecs[1][1]=1;
    model.planes=&plane;model.numplanes=1;model.texinfo=&texinfo;model.numtexinfo=1;
    model.vertexes=vertices;model.numvertexes=3;model.edges=edges;model.numedges=4;
    model.surfedges=surfedges;model.numsurfedges=3;
    disk.numedges=3;disk.lightofs=-1;memset(disk.styles,255,sizeof(disk.styles));
    lump.fileofs=0;lump.filelen=sizeof(disk);loadmodel=&model;mod_base=(byte *)&disk;used=0;
}
int main(void){
    setup(AW_SURF_EXTENT,0);Mod_LoadFaces(&lump);
    assert(model.surfaces[0].extents[0]==AW_SURF_EXTENT && model.surfaces[0].extents[1]==16);
    expect_failure=1;
    setup(AW_SURF_EXTENT+16,0);if(!setjmp(failure)){Mod_LoadFaces(&lump);assert(!"a face past the limit was taken");}
    expect_failure=0;
    setup(AW_SURF_EXTENT+16,TEX_SPECIAL);Mod_LoadFaces(&lump);
    assert(model.surfaces[0].extents[0]==AW_SURF_EXTENT+16);
    printf("PASS surface extent %d: a face of %d texels taken, %d refused, special textures exempt\n",
           AW_SURF_EXTENT,AW_SURF_EXTENT,AW_SURF_EXTENT+16);
    return 0;
}
