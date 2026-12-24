/* SPDX-License-Identifier: GPL-2.0-or-later
 * The surface extent limit in the real surface cache (ENGINE-SURFACE-EXTENT-67): compiled at each tested
 * AW_SURF_EXTENT (tests/test_surface_extent_native.py), D_SCAlloc takes a block as wide as the limit and as large as
 * its square and refuses one past either; D_CacheSurface builds a surface of the limit's extent at every mip with the
 * block width extents >> mip and every texel written; the lightmap scratch's size follows the limit (aw_surfext.h). */
#include <assert.h>
#include <setjmp.h>
#include <stddef.h>
#include "quakedef.h"
#include "d_local.h"
#include "r_local.h"
#include "aw_surfext.h"
int r_framecount=1,c_surf,d_lightstylevalue[256];
qboolean msg_suppress_1=true,d_roverwrapped;
surfcache_t *d_initial_rover;
drawsurf_t r_drawsurf;
static texture_t texture;
static mtexinfo_t texinfo;
static msurface_t surface;
static unsigned draws,written;
static int expect_failure;
static jmp_buf failure;
/* the arena: the largest block at mip 0 and its three smaller mips, with their headers, and some room */
static union {double alignment;byte data[AW_SURF_BLOCK_BYTES+AW_SURF_BLOCK_BYTES/2+4096];} arena;
extern surfcache_t *sc_base;
extern int sc_size;
extern surfcache_t *D_SCAlloc(int width,int size);
void Sys_Error(char *fmt,...){va_list a;if(expect_failure)longjmp(failure,1);va_start(a,fmt);vfprintf(stderr,fmt,a);va_end(a);abort();}
void Con_Printf(char *fmt,...){(void)fmt;}
texture_t *R_TextureAnimation(texture_t *base){(void)base;return &texture;}
void R_DrawSurface(void){
    int i,n=r_drawsurf.surfwidth*r_drawsurf.surfheight;draws++;
    for(i=0;i<n;i++)r_drawsurf.surfdat[i]=(byte)(i*7+r_drawsurf.surfmip);
    written=n;
}
static void refused(int width,int size){
    expect_failure=1;
    if(!setjmp(failure)){D_SCAlloc(width,size);assert(!"D_SCAlloc took a block past the limit");}
    expect_failure=0;
}
int main(void){
    int mip,i;surfcache_t *c;
    /* the header's numbers: the lightmap of the largest surface fits the scratch r_surf.c declares from them */
    assert(AW_SURF_LIGHT_SAMPLES==(AW_SURF_EXTENT>>4)+1);
    assert(AW_SURF_LIGHT_SIDE*AW_SURF_LIGHT_SIDE>=AW_SURF_LIGHT_SAMPLES*AW_SURF_LIGHT_SAMPLES);
    assert(AW_SURF_BLOCK_BYTES==AW_SURF_EXTENT*AW_SURF_EXTENT);
#if AW_SURF_EXTENT==256
    assert(AW_SURF_LIGHT_SIDE==18 && AW_SURF_BLOCK_BYTES==0x10000);   /* Quake's own numbers by default */
#endif
    D_InitCaches(arena.data,sizeof(arena.data));
    for(i=0;i<256;i++)d_lightstylevalue[i]=256;
    /* the largest block the limit allows, then one texel column wider and one byte larger: refused */
    c=D_SCAlloc(AW_SURF_EXTENT,AW_SURF_BLOCK_BYTES);assert(c && c->width==AW_SURF_EXTENT);
    D_FlushCaches();
    refused(AW_SURF_EXTENT+16,16*(AW_SURF_EXTENT+16));
    refused(AW_SURF_EXTENT,AW_SURF_BLOCK_BYTES+1);
    D_FlushCaches();
    /* a surface of the limit's extent on both axes, built at every mip: width and texels extents >> mip */
    texinfo.texture=&texture;surface.texinfo=&texinfo;
    surface.extents[0]=surface.extents[1]=AW_SURF_EXTENT;
    surface.styles[0]=0;surface.styles[1]=surface.styles[2]=surface.styles[3]=255;
    for(mip=0;mip<MIPLEVELS;mip++){
        int side=AW_SURF_EXTENT>>mip;
        c=D_CacheSurface(&surface,mip);
        assert(c && (int)c->width==side && c->mip==mip);
        assert(written==(unsigned)(side*side));
        for(i=0;i<side*side;i+=side/2+1)assert(c->data[i]==(byte)(i*7+mip));
    }
    /* every mip again: hits, nothing rebuilt */
    i=draws;for(mip=0;mip<MIPLEVELS;mip++)D_CacheSurface(&surface,mip);assert(draws==(unsigned)i);
    D_FlushCaches();
    printf("PASS surface extent %d: blocks of %d texels wide and %d bytes, past either refused, all four mips built\n",
           AW_SURF_EXTENT,AW_SURF_EXTENT,AW_SURF_BLOCK_BYTES);
    return 0;
}
