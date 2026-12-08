/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_efx_draw.c: the effect kinds' sprites drawn (aw_efx.h; EFFECT-ACTIVATORS-DRAWN-72). Each sprite is projected as Quake
 * projects a particle (d_part.c D_DrawParticle: the eye's offset on the scaled view axes, one divide), its frame scaled
 * onto its square on the screen facing the view (as d_sprite.c draws a sprite that faces the view, nearest texel,
 * palette index 255 a hole), hidden pixel by pixel by the nearer surfaces (the depth buffer, never written). Two budget
 * rules (aw_efx.h): AW_EfxDraw gives the pixels visited to the nearest sprites first, one past them at full thinned
 * (every other pixel, then every fourth: a screen door, the 8-bit view's see-through) and past that left out;
 * AW_EfxDrawKinds gives each kind its own budget, spread over all its sprites at up to seven screen doors. Both draw
 * far to near, so a nearer one covers a farther. AW_EfxDrawApart (LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72) budgets two
 * parts, the nearest rows' sprites and the thrown rows', each by either rule as if drawn alone, and draws them together
 * far to near. A sprite with a see-through table (SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72:
 * the smoke's and the steam's puffs) writes, where its frame has a texel, the table's entry for the colour behind it:
 * the same pixels visited, one more read each. No engine state: the view, the table and the budget come in. */
#include <string.h>
#include "aw_efx.h"

/* the sprite's square on the screen: 0 when behind the eye (or too near), off the view or empty */
static int place(const aw_efx_table_t *t,aw_efx_sprite_t *s,const aw_efx_view_t *v)
{
    float l0=s->org[0]-v->origin[0],l1=s->org[1]-v->origin[1],l2=s->org[2]-v->origin[2],z,u,w,hw,hh;
    const aw_efx_frame_t *f;
    if(s->frame<0 || s->frame>=t->frames)return 0;
    f=&t->frame[s->frame];
    z=l0*v->forward[0]+l1*v->forward[1]+l2*v->forward[2];
    if(!(z>=AW_EFX_Z_CLIP))return 0;                    /* behind, too near, or a NaN */
    s->zi=1.0f/z;
    u=v->xcenter+s->zi*(l0*v->right_axis[0]+l1*v->right_axis[1]+l2*v->right_axis[2]);
    w=v->ycenter-s->zi*(l0*v->up_axis[0]+l1*v->up_axis[1]+l2*v->up_axis[2]);
    hw=s->width*v->xscale*s->zi*0.5f;
    hh=s->width*(float)f->height/(float)f->width*v->yscale*s->zi*0.5f;
    if(!(hw<8192.0f && hh<8192.0f && u>-8192.0f && u<8192.0f && w>-8192.0f && w<8192.0f))return 0;
    if(hw<0.5f)hw=0.5f;
    if(hh<0.5f)hh=0.5f;
    /* the unclipped square, kept in x1/y1 as its right and bottom edges (exclusive) */
    s->x0=(int)(u-hw);s->x1=(int)(u+hw+0.5f);s->y0=(int)(w-hh);s->y1=(int)(w+hh+0.5f);
    if(s->x1<=s->x0)s->x1=s->x0+1;
    if(s->y1<=s->y0)s->y1=s->y0+1;
    if(s->x1<=v->left || s->x0>v->right+1 || s->y1<=v->top || s->y0>v->bottom+1)return 0;
    {
        int x0=s->x0<v->left?v->left:s->x0,x1=s->x1>v->right+1?v->right+1:s->x1;
        int y0=s->y0<v->top?v->top:s->y0,y1=s->y1>v->bottom+1?v->bottom+1:s->y1;
        if(x1<=x0 || y1<=y0)return 0;
        s->area=(long)(x1-x0)*(long)(y1-y0);
    }
    return 1;
}

/* one sprite: its frame over its square, thinned by its level THIN (aw_efx.h AW_EFX_LEVELS: 0 all, 1 a checker of half,
 * 2 every other row's half, 3 to 6 rows of every 2nd to 8th line and every 4th to 8th pixel, each kept row's start
 * staggered on the screen, so the pattern stands still as the sprite moves) */
static unsigned long blit(const aw_efx_table_t *t,const aw_efx_sprite_t *s,const aw_efx_view_t *v,unsigned long *visited)
{
    const aw_efx_frame_t *f=&t->frame[s->frame];
    int x,y,x0,x1,y0,y1,step,izi,fw=f->width,fh=f->height,sw=s->x1-s->x0,sh=s->y1-s->y0,rows=0,cols=0;
    long sstep,tstep,sv,tv;unsigned long written=0,seen=0;
    unsigned char c,*row;const unsigned char *src,*see=s->blend;
    x0=s->x0<v->left?v->left:s->x0;x1=s->x1>v->right+1?v->right+1:s->x1;
    y0=s->y0<v->top?v->top:s->y0;y1=s->y1>v->bottom+1?v->bottom+1:s->y1;
    izi=(int)(s->zi*0x8000);
    sstep=((long)fw<<16)/sw;tstep=((long)fh<<16)/sh;
    if(s->thin==1)cols=1;
    else if(s->thin>=2){rows=s->thin/2;cols=(s->thin+1)/2;}
    step=1<<cols;
    for(y=y0;y<y1;y++){
        int start=x0;
        if(y&((1<<rows)-1))continue;
        if(s->thin==1)start=x0+((x0+y)&1);
        else if(s->thin>=3)start=x0+(int)((unsigned)((((y>>rows)&1)<<(cols-1))-x0)&(unsigned)(step-1));
        tv=(long)(y-s->y0)*tstep+(tstep>>1);
        if((tv>>16)>=fh)tv=((long)fh-1)<<16;
        src=f->pixels+(tv>>16)*fw;
        row=v->buffer+y*v->rowbytes;
        sv=(long)(start-s->x0)*sstep+(sstep>>1);
        for(x=start;x<x1;x+=step,sv+=sstep*step){
            seen++;
            c=src[(sv>>16)<fw?(sv>>16):fw-1];
            if(c==AW_EFX_HOLE)continue;
            if(v->zbuffer && v->zbuffer[y*v->zwidth+x]>izi)continue;
            /* SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72: a see-through sprite tints the colour behind it (its table), else the
             * texel's own colour */
            row[x]=see?see[row[x]]:v->night?v->night[c]:c;
            written++;
        }
    }
    *visited+=seen;
    return written;
}

unsigned long AW_EfxDraw(const aw_efx_table_t *t,aw_efx_sprite_t *s,int n,const aw_efx_view_t *v,unsigned long pixels,
                         aw_efx_count_t *out)
{
    int order[AW_EFX_SPRITES_MAX],m=0,i,j,k;long left;
    unsigned long written=0,visited=0,drawn=0,thinned=0,over=0,hidden=0,w;
    if(!t || !s || !v || !v->buffer || n<1)return 0;
    if(n>AW_EFX_SPRITES_MAX)n=AW_EFX_SPRITES_MAX;
    if(!pixels)pixels=AW_EFX_PIXELS;
    for(i=0;i<n;i++){
        if(!place(t,&s[i],v)){hidden++;continue;}
        /* nearest first: the larger 1/z first */
        for(j=m;j>0 && s[order[j-1]].zi<s[i].zi;j--)order[j]=order[j-1];
        order[j]=i;m++;
    }
    left=(long)pixels;
    for(k=0;k<m;k++){
        aw_efx_sprite_t *p=&s[order[k]];
        if(p->area<=left){p->thin=0;left-=p->area;}
        else if(p->area/2<=left){p->thin=1;left-=p->area/2;}
        else if(p->area/4<=left){p->thin=2;left-=p->area/4;}
        else p->thin=-1;
    }
    for(k=m-1;k>=0;k--){                                    /* far to near */
        aw_efx_sprite_t *p=&s[order[k]];
        if(p->thin<0){over++;continue;}
        w=blit(t,p,v,&visited);
        if(w){drawn++;if(p->thin)thinned++;}else hidden++;
        written+=w;
    }
    if(out){out->sprites+=(unsigned long)n;out->drawn+=drawn;out->thinned+=thinned;out->over+=over;out->hidden+=hidden;
            out->visited+=visited;out->pixels+=written;}
    return written;
}

static const unsigned long kind_budget[AW_EFX_KINDS]={AW_EFX_BUDGET_MIST,AW_EFX_BUDGET_SPRAY,AW_EFX_BUDGET_STEAM,
                                                      AW_EFX_BUDGET_SMOKE,AW_EFX_BUDGET_BUBBLES,
                                                      AW_EFX_BUDGET_SPARKLE};

/* One rule per kind (EFFECT-ACTIVATORS-DRAWN-72 step 3): a kind's need is the area of its sprites in view; it gets the
 * smaller of its need and its budget, cut in proportion when the kinds together pass the frame's PIXELS; that share is
 * spread over its sprites the smallest first, each taking the densest level whose cost fits its even part of what is
 * left (what it leaves passes on to the larger ones), so every sprite of the kind is drawn and the nearest, largest
 * ones are the thinnest. One that does not fit its part even at the last level takes the last level from what is left
 * while it lasts, and past that is left out (counted). */
unsigned long AW_EfxDrawKinds(const aw_efx_table_t *t,aw_efx_sprite_t *s,int n,const aw_efx_view_t *v,
                              const unsigned long *budget,unsigned long pixels,aw_efx_count_t *out)
{
    int order[AW_EFX_SPRITES_MAX],group[AW_EFX_SPRITES_MAX],m=0,g,i,j,k,level;
    unsigned long need[AW_EFX_KINDS],want[AW_EFX_KINDS],total=0,left,share,cost=0;
    unsigned long written=0,visited=0,drawn=0,thinned=0,over=0,hidden=0,w;
    if(!t || !s || !v || !v->buffer || n<1)return 0;
    if(n>AW_EFX_SPRITES_MAX)n=AW_EFX_SPRITES_MAX;
    if(!budget)budget=kind_budget;
    if(!pixels)pixels=AW_EFX_PIXELS;
    memset(need,0,sizeof need);
    for(i=0;i<n;i++){
        if(s[i].kind<1 || s[i].kind>AW_EFX_KINDS){s[i].thin=-1;over++;continue;}
        if(!place(t,&s[i],v)){hidden++;continue;}
        s[i].thin=-1;
        need[s[i].kind-1]+=(unsigned long)s[i].area;
        /* nearest first: the larger 1/z first */
        for(j=m;j>0 && s[order[j-1]].zi<s[i].zi;j--)order[j]=order[j-1];
        order[j]=i;m++;
    }
    for(k=0;k<AW_EFX_KINDS;k++){want[k]=need[k]<budget[k]?need[k]:budget[k];total+=want[k];}
    for(k=0;k<AW_EFX_KINDS;k++){
        if(!want[k])continue;
        left=total>pixels?(unsigned long)((float)want[k]*(float)pixels/(float)total):want[k];
        /* the kind's sprites, the smallest first (the nearest first among equals) */
        for(g=0,i=0;i<m;i++){
            int at=order[i];
            if(s[at].kind!=k+1)continue;
            for(j=g;j>0 && s[group[j-1]].area>s[at].area;j--)group[j]=group[j-1];
            group[j]=at;g++;
        }
        for(i=0;i<g;i++){
            aw_efx_sprite_t *p=&s[group[i]];
            share=left/(unsigned long)(g-i);
            for(level=0;level<AW_EFX_LEVELS;level++){cost=(unsigned long)p->area>>level;if(cost<=share)break;}
            if(level==AW_EFX_LEVELS){level=AW_EFX_LEVELS-1;cost=(unsigned long)p->area>>level;if(cost>left)continue;}
            p->thin=level;left-=cost;
        }
    }
    for(k=m-1;k>=0;k--){                                    /* far to near */
        aw_efx_sprite_t *p=&s[order[k]];
        if(p->thin<0){over++;continue;}
        w=blit(t,p,v,&visited);
        if(w){drawn++;if(p->thin)thinned++;}else hidden++;
        written+=w;
    }
    if(out){out->sprites+=(unsigned long)n;out->drawn+=drawn;out->thinned+=thinned;out->over+=over;out->hidden+=hidden;
            out->visited+=visited;out->pixels+=written;}
    return written;
}

/* LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72: AW_EfxDraw's levels for the placed sprites ORDER (M, nearest first) whose index
 * is in [LO, HI): PIXELS to the nearest first, a level of thinning past them, past that left out */
static void nearest_levels(aw_efx_sprite_t *s,const int *order,int m,int lo,int hi,unsigned long pixels)
{
    int k;long left=(long)pixels;
    for(k=0;k<m;k++){
        aw_efx_sprite_t *p=&s[order[k]];
        if(order[k]<lo || order[k]>=hi)continue;
        if(p->area<=left){p->thin=0;left-=p->area;}
        else if(p->area/2<=left){p->thin=1;left-=p->area/2;}
        else if(p->area/4<=left){p->thin=2;left-=p->area/4;}
        else p->thin=-1;
    }
}
/* AW_EfxDrawKinds' levels for the placed sprites ORDER (M, nearest first, each of a kind) whose index is in [LO, HI) */
static void kind_levels(aw_efx_sprite_t *s,const int *order,int m,int lo,int hi,const unsigned long *budget,
                        unsigned long pixels)
{
    int group[AW_EFX_SPRITES_MAX],g,i,j,k,level;
    unsigned long need[AW_EFX_KINDS],want[AW_EFX_KINDS],total=0,left,share,cost=0;
    memset(need,0,sizeof need);
    for(i=0;i<m;i++)if(order[i]>=lo && order[i]<hi)need[s[order[i]].kind-1]+=(unsigned long)s[order[i]].area;
    for(k=0;k<AW_EFX_KINDS;k++){want[k]=need[k]<budget[k]?need[k]:budget[k];total+=want[k];}
    for(k=0;k<AW_EFX_KINDS;k++){
        if(!want[k])continue;
        left=total>pixels?(unsigned long)((float)want[k]*(float)pixels/(float)total):want[k];
        /* the kind's sprites, the smallest first (the nearest first among equals) */
        for(g=0,i=0;i<m;i++){
            int at=order[i];
            if(at<lo || at>=hi || s[at].kind!=k+1)continue;
            for(j=g;j>0 && s[group[j-1]].area>s[at].area;j--)group[j]=group[j-1];
            group[j]=at;g++;
        }
        for(i=0;i<g;i++){
            aw_efx_sprite_t *p=&s[group[i]];
            share=left/(unsigned long)(g-i);
            for(level=0;level<AW_EFX_LEVELS;level++){cost=(unsigned long)p->area>>level;if(cost<=share)break;}
            if(level==AW_EFX_LEVELS){level=AW_EFX_LEVELS-1;cost=(unsigned long)p->area>>level;if(cost>left)continue;}
            p->thin=level;left-=cost;
        }
    }
}
unsigned long AW_EfxDrawApart(const aw_efx_table_t *t,aw_efx_sprite_t *s,int n,int first,const aw_efx_view_t *v,
                              int rule,const unsigned long *budget,unsigned long pixels,aw_efx_count_t *out)
{
    int order[2*AW_EFX_SPRITES_MAX],m=0,part,lo[2],hi[2],i,j,k;
    unsigned long written=0,visited=0,drawn=0,thinned=0,over=0,hidden=0,asked=0,w;
    if(!t || !s || !v || !v->buffer || n<1)return 0;
    if(first<0)first=0;
    if(first>n)first=n;
    /* the two parts, each at most AW_EFX_SPRITES_MAX */
    lo[0]=0;hi[0]=first<AW_EFX_SPRITES_MAX?first:AW_EFX_SPRITES_MAX;
    lo[1]=first;hi[1]=n-first<AW_EFX_SPRITES_MAX?n:first+AW_EFX_SPRITES_MAX;
    if(!budget)budget=kind_budget;
    if(!pixels)pixels=AW_EFX_PIXELS;
    for(part=0;part<2;part++)for(i=lo[part];i<hi[part];i++){
        asked++;
        if(rule && (s[i].kind<1 || s[i].kind>AW_EFX_KINDS)){s[i].thin=-1;over++;continue;}
        if(!place(t,&s[i],v)){hidden++;continue;}
        s[i].thin=-1;
        /* nearest first: the larger 1/z first (of equals the earlier: each part's sprites in the order they have alone) */
        for(j=m;j>0 && s[order[j-1]].zi<s[i].zi;j--)order[j]=order[j-1];
        order[j]=i;m++;
    }
    for(part=0;part<2;part++){
        if(rule)kind_levels(s,order,m,lo[part],hi[part],budget,pixels);
        else nearest_levels(s,order,m,lo[part],hi[part],pixels);
    }
    for(k=m-1;k>=0;k--){                                    /* far to near, both parts together */
        aw_efx_sprite_t *p=&s[order[k]];
        if(p->thin<0){over++;continue;}
        w=blit(t,p,v,&visited);
        if(w){drawn++;if(p->thin)thinned++;}else hidden++;
        written+=w;
    }
    if(out){out->sprites+=asked;out->drawn+=drawn;out->thinned+=thinned;out->over+=over;out->hidden+=hidden;
            out->visited+=visited;out->pixels+=written;}
    return written;
}
