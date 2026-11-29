/* SPDX-License-Identifier: GPL-2.0-or-later
 * WEATHER-RAIN-67 (v0.0.70): a falling drop drawn as the original's streak (d_part.c D_DrawParticleStreak): a line one
 * pixel wide from the drop back along its fall to where it was 0.0563 s ago (the original drop's 32.4 units at the
 * rain's 575 a second), each pixel the table's colour for the one behind it, hidden by nearer surfaces, never writing
 * the depth; at most 48 pixels; nothing behind the eye or off the screen. A 64 x 64 view looking along +z, 32 pixels a
 * unit at a distance of one. */
#include "quakedef.h"
#include "d_local.h"
#include "aw_sky.h"
#include <assert.h>
#include <stdio.h>
const unsigned char *d_nightshade;
#define W 64
static byte pixels[W*W];static short depths[W*W];
byte *d_viewbuffer=pixels;short *d_pzbuffer=depths;unsigned int d_zwidth=W;int screenwidth=W;
vec3_t r_origin={0,0,0},r_pright={32,0,0},r_pup={0,32,0},r_ppn={0,0,1};
float xcenter=32,ycenter=32;
int d_scantable[MAXHEIGHT],d_vrectx,d_vrecty,d_vrectright_particle=W-1,d_vrectbottom_particle=W-1;
int d_y_aspect_shift,d_pix_min=1,d_pix_max=1,d_pix_shift=8;
extern unsigned long d_part_streak_pixels;
void D_DrawParticleStreak(particle_t *p,const byte *table);
static byte lighter[256];
static void clear(void){int i;for(i=0;i<W*W;i++){pixels[i]=10;depths[i]=0;}}
static int lit(void){int i,n=0;for(i=0;i<W*W;i++)n+=pixels[i]!=10;return n;}
static int column(int u,int *top,int *bottom){
    int v,n=0;*top=W;*bottom=-1;
    for(v=0;v<W;v++)if(pixels[v*W+u]!=10){n++;if(v<*top)*top=v;if(v>*bottom)*bottom=v;}
    return n;
}
int main(void){
    particle_t p;int i,n,top,bottom;unsigned long before;
    for(i=0;i<MAXHEIGHT;i++)d_scantable[i]=i*W;
    for(i=0;i<256;i++)lighter[i]=(byte)(i<255?i+1:255);
    /* a drop 16 ahead, 4 below the eye, falling at the rain's 143.75 local units a second: the streak runs up from it
     * to where it was, 8.1 units higher: rows 40 up to 24 of column 32, each pixel lightened once */
    memset(&p,0,sizeof p);p.org[1]=-4;p.org[2]=16;p.vel[1]=-143.75f;p.type=pt_awstreak;
    clear();before=d_part_streak_pixels;
    D_DrawParticleStreak(&p,lighter);
    n=column(32,&top,&bottom);
    printf("streak: %d pixels, rows %d..%d\n",n,top,bottom);
    assert(bottom==40 && top>=23 && top<=25 && n==bottom-top+1 && lit()==n);
    assert(pixels[40*W+32]==11 && pixels[30*W+32]==11);              /* translucent: the colour behind, lightened */
    assert(d_part_streak_pixels-before==(unsigned long)n);
    for(i=0;i<W*W;i++)assert(depths[i]==0);                          /* never writes the depth */
    /* a nearer surface over rows 30..33 hides that part of it */
    clear();for(i=30;i<=33;i++)depths[i*W+32]=0x7fff;
    D_DrawParticleStreak(&p,lighter);
    for(i=30;i<=33;i++)assert(pixels[i*W+32]==10);
    assert(column(32,&top,&bottom)==n-4);
    /* the same drop four times as far: a quarter as long */
    clear();p.org[1]=-16;p.org[2]=64;D_DrawParticleStreak(&p,lighter);
    assert(column(32,&top,&bottom)>=4 && column(32,&top,&bottom)<=6 && bottom==40);
    /* behind the eye, or with its tail behind it: nothing, or the drop alone */
    clear();p.org[2]=-5;D_DrawParticleStreak(&p,lighter);assert(lit()==0);
    clear();memset(&p,0,sizeof p);p.org[2]=9;p.vel[2]=200;D_DrawParticleStreak(&p,lighter);
    assert(lit()==1 && pixels[32*W+32]==11);
    /* off the screen: nothing; a very fast drop: at most 48 pixels and one more for its head */
    clear();memset(&p,0,sizeof p);p.org[0]=1000;p.org[2]=16;p.vel[1]=-143.75f;D_DrawParticleStreak(&p,lighter);
    assert(lit()==0);
    clear();memset(&p,0,sizeof p);p.org[2]=16;p.vel[1]=-2000;p.vel[0]=-2000;D_DrawParticleStreak(&p,lighter);
    assert(lit()<=49 && lit()>=5);                                   /* the rest of it is off the screen */
    /* a drop at the eye's own plane: nothing to draw, no division by nothing */
    clear();memset(&p,0,sizeof p);p.org[2]=8;p.vel[2]=-1e30f;D_DrawParticleStreak(&p,lighter);
    assert(lit()<=1);
    puts("rain streaks: ok");
    return 0;
}
