/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_stormfx_draw.c: the storm sprites' five looks drawn (BLIGHT-WIND-SPRITES-68, v0.0.70; aw_stormfx.h names the id
 * Software sources each look is adapted from, read as reference only). Each mote is projected as Quake projects a
 * particle (d_part.c D_DrawParticle: the eye's offset on the scaled view axes, one divide), hidden pixel by pixel by
 * the nearer surfaces (the depth buffer, never written), and stops at the frame's pixel budget. No engine state: the
 * view, the colours and the budget come in; tests/aga_stormfx_test.c draws into a small buffer. */
#include <string.h>
#include "aw_stormfx.h"

/* the sprites' pictures (our own, 8 x 8): 0 a hole, 1 the first shade, 2 the second, 3 the first two thirds see-through */
const unsigned char aw_stormfx_sprite_grit[AW_STORMFX_SPRITE_TEXELS*AW_STORMFX_SPRITE_TEXELS]={
    0,0,0,3,0,0,0,0,
    0,0,3,1,1,0,0,0,
    0,3,1,2,1,1,3,0,
    3,1,2,2,1,1,1,0,
    0,1,1,2,2,1,3,0,
    0,3,1,1,2,1,0,0,
    0,0,3,1,1,3,0,0,
    0,0,0,0,3,0,0,0};
const unsigned char aw_stormfx_sprite_flake[AW_STORMFX_SPRITE_TEXELS*AW_STORMFX_SPRITE_TEXELS]={
    0,0,0,3,0,0,0,0,
    3,0,0,1,0,0,3,0,
    0,1,0,1,0,1,0,0,
    0,0,1,2,1,0,0,0,
    3,1,2,1,2,1,3,0,
    0,0,1,2,1,0,0,0,
    0,1,0,1,0,1,0,0,
    3,0,0,3,0,0,3,0};

typedef struct {
    const aw_stormfx_view_t *v;
    unsigned long pixels;
} pen_t;

/* MOTE's place on the screen: 0 behind the eye (or too near: Quake's particle clip) or far off the view */
static int project(const aw_stormfx_view_t *v,const float org[3],float *u,float *w,float *zi)
{
    float l0=org[0]-v->origin[0],l1=org[1]-v->origin[1],l2=org[2]-v->origin[2],z;
    z=l0*v->forward[0]+l1*v->forward[1]+l2*v->forward[2];
    if(!(z>=AW_STORMFX_Z_CLIP))return 0;               /* behind, too near, or a NaN */
    *zi=1.0f/z;
    *u=v->xcenter+*zi*(l0*v->right_axis[0]+l1*v->right_axis[1]+l2*v->right_axis[2])+0.5f;
    *w=v->ycenter-*zi*(l0*v->up_axis[0]+l1*v->up_axis[1]+l2*v->up_axis[2])+0.5f;
    return *u>-4096.0f && *u<4096.0f && *w>-4096.0f && *w<4096.0f;
}
/* one pixel: through TABLE (the colour behind -> see-through) or SOLID, behind no nearer surface */
static void plot(pen_t *pen,int x,int y,int izi,const unsigned char *table,unsigned char solid)
{
    const aw_stormfx_view_t *v=pen->v;
    unsigned char *p;
    if(x<v->left || x>v->right || y<v->top || y>v->bottom)return;
    if(v->zbuffer && v->zbuffer[y*v->zwidth+x]>izi)return;
    p=v->buffer+y*v->rowbytes+x;
    *p=table?table[*p]:solid;
    pen->pixels++;
}
static void square(pen_t *pen,int x0,int y0,int n,int izi,const unsigned char *table,unsigned char solid)
{
    int x,y;
    for(y=0;y<n;y++)for(x=0;x<n;x++)plot(pen,x0+x,y0+y,izi,table,solid);
}
static int quake_size(const aw_stormfx_view_t *v,int izi)
{
    int pix=izi>>v->pix_shift;          /* d_part.c D_DrawParticle: the size by the distance, clamped */
    if(pix<v->pix_min)pix=v->pix_min;
    if(pix>v->pix_max)pix=v->pix_max;
    return pix<1?1:pix;
}

unsigned long AW_StormFxDraw(const aw_stormfx_t *s,int look,const aw_stormfx_view_t *v,const aw_stormfx_paint_t *paint,
                             unsigned long pixels,aw_stormfx_count_t *out)
{
    pen_t pen;int i,izi,pix,n,k,x,y,x0,y0,code,edge,big;float u,w,zi,u1,w1,zi1,du,dw,dzi,span,size,tail[3];
    unsigned long before,over=0,hidden=0,drawn=0;
    const unsigned char *sprite;
    if(!s || !v || !paint || !v->buffer || look<1 || look>AW_STORMFX_LOOKS)return 0;
    if(!pixels)pixels=AW_STORMFX_PIXELS;
    pen.v=v;pen.pixels=0;
    sprite=paint->sprite?paint->sprite:(s->kind==AW_STORMFX_BLIZZARD?aw_stormfx_sprite_flake:aw_stormfx_sprite_grit);
    for(i=0;i<s->alive;i++){
        const aw_stormfx_mote_t *m=&s->mote[i];
        int sh=m->shade?1:0;
        unsigned char solid=v->night?v->night[paint->solid[sh]]:paint->solid[sh];
        const unsigned char *t66=paint->blend66[sh],*t33=paint->blend33[sh];
        if(pen.pixels>=pixels){over++;continue;}          /* the pixel budget is spent: the rest left out */
        if(!project(v,m->org,&u,&w,&zi)){hidden++;continue;}
        izi=(int)(zi*0x8000);
        before=pen.pixels;
        switch(look){
        case AW_STORMFX_DOTS:      /* Quake: a solid square of one to four pixels by the distance */
            pix=quake_size(v,izi);
            square(&pen,(int)u,(int)w,pix,izi,NULL,solid);
            break;
        case AW_STORMFX_STREAKS:   /* the streak: from the head back along the flight, solid, two thirds, a third */
            for(k=0;k<3;k++)tail[k]=m->org[k]-m->vel[k]*AW_STORMFX_STREAK_SECONDS;
            if(!project(v,tail,&u1,&w1,&zi1)){u1=u;w1=w;zi1=zi;}
            du=u1-u;dw=w1-w;
            span=(du<0?-du:du)>(dw<0?-dw:dw)?(du<0?-du:du):(dw<0?-dw:dw);
            n=(int)span;
            if(n>AW_STORMFX_STREAK_PIXELS)n=AW_STORMFX_STREAK_PIXELS;
            du=n?du/n:0;dw=n?dw/n:0;dzi=n?(zi1-zi)/n:0;
            for(k=0;k<=n;k++){
                const unsigned char *table=k*3<=n?NULL:k*3<=2*n?t66:t33;   /* NULL: solid (or tables not ready) */
                plot(&pen,(int)(u+du*k),(int)(w+dw*k),(int)((zi+dzi*k)*0x8000),table,solid);
            }
            break;
        case AW_STORMFX_TRAILS:    /* Quake II: the trail at a third, then two thirds, the head opaque over it */
            pix=quake_size(v,izi);
            for(k=AW_STORMFX_TRAIL_DOTS;k>=1;k--){
                int j;
                for(j=0;j<3;j++)tail[j]=m->org[j]-m->vel[j]*AW_STORMFX_TRAIL_SECONDS*k;
                if(!project(v,tail,&u1,&w1,&zi1))continue;
                n=pix-k;if(n<1)n=1;
                square(&pen,(int)u1,(int)w1,n,(int)(zi1*0x8000),k==1?t66:t33,solid);
            }
            square(&pen,(int)u,(int)w,pix,izi,NULL,solid);
            break;
        case AW_STORMFX_FLURRY:    /* Quake III: a round flake, solid inside and see-through round it; the big ones faint */
            big=m->big && t33;     /* a big flake only see-through (its table ready), else a small one */
            size=(big?AW_STORMFX_FLAKE_BIG:AW_STORMFX_FLAKE)*v->scale*zi;
            n=(int)(size+0.5f);
            if(n<1)n=1;
            if(n>12)n=12;
            x0=(int)u-n/2;y0=(int)w-n/2;
            for(y=0;y<n;y++)for(x=0;x<n;x++){
                if(n>=3 && (x==0 || x==n-1) && (y==0 || y==n-1))continue;   /* the corners off: round */
                edge=n>=3 && (x==0 || x==n-1 || y==0 || y==n-1);
                plot(&pen,x0+x,y0+y,izi,big?t33:edge?t66:NULL,solid);
            }
            break;
        default:                   /* temporary sprite entities: the picture with holes, by the distance */
            n=(int)(AW_STORMFX_SPRITE*v->scale*zi+0.5f);
            if(n<2)n=2;
            if(n>16)n=16;
            x0=(int)u-n/2;y0=(int)w-n/2;
            for(y=0;y<n;y++)for(x=0;x<n;x++){
                code=sprite[(y*AW_STORMFX_SPRITE_TEXELS/n)*AW_STORMFX_SPRITE_TEXELS+x*AW_STORMFX_SPRITE_TEXELS/n];
                if(!code)continue;
                if(code==3)plot(&pen,x0+x,y0+y,izi,paint->blend66[0],v->night?v->night[paint->solid[0]]:paint->solid[0]);
                else plot(&pen,x0+x,y0+y,izi,NULL,code==1?(v->night?v->night[paint->solid[0]]:paint->solid[0]):
                                                       (v->night?v->night[paint->solid[1]]:paint->solid[1]));
            }
            break;
        }
        if(pen.pixels==before)hidden++;else drawn++;
    }
    if(out){out->drawn+=drawn;out->pixels+=pen.pixels;out->over+=over;out->hidden+=hidden;}
    return pen.pixels;
}
