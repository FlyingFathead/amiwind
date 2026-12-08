/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_efx_rules.c: the effect kinds' table and what one emitter shows at a moment (aw_efx.h; EFFECT-ACTIVATORS-DRAWN-72).
 * No engine state: tests/aga_efx_test.c runs it alone. */
#include <string.h>
#include "aw_efx.h"

static unsigned le16(const unsigned char *p) {return (unsigned)p[0]|((unsigned)p[1]<<8);}
static int les16(const unsigned char *p) {return (int)(short)(unsigned short)le16(p);}
static unsigned long le32(const unsigned char *p)
{
    return (unsigned long)p[0]|((unsigned long)p[1]<<8)|((unsigned long)p[2]<<16)|((unsigned long)p[3]<<24);
}
static int refuse(const char **why,const char *text) {if(why)*why=text;return 0;}

/* the frames: a Quake sprite (IDSP version 1) of single frames, each its own size (the effect kinds' world/efx.spr; the
 * smoke's world/smoke.spr, whose frames share one size) */
int AW_EfxFrames(const unsigned char *spr,unsigned long size,aw_efx_table_t *t,const char **why)
{
    unsigned long frames,at,i;
    if(!t)return refuse(why,"no table");
    t->frames=0;
    if(!spr || size<AW_EFX_IDSP_HEAD || memcmp(spr,"IDSP",4) || le32(spr+4)!=1)return refuse(why,"not the effect frames");
    frames=le32(spr+24);
    if(frames<1 || frames>AW_EFX_FRAMES_MAX || size>AW_EFX_BYTES_MAX)return refuse(why,"effect frames past their bounds");
    at=AW_EFX_IDSP_HEAD;
    for(i=0;i<frames;i++){
        unsigned long w,h;
        if(size-at<AW_EFX_IDSP_FRAME)return refuse(why,"an effect frame past its bounds");
        w=le32(spr+at+12);h=le32(spr+at+16);
        if(le32(spr+at)!=0 || w<1 || h<1 || w>AW_EFX_SIDE_MAX || h>AW_EFX_SIDE_MAX)
            return refuse(why,"an effect frame past its bounds");
        at+=AW_EFX_IDSP_FRAME;
        if(w*h>size-at)return refuse(why,"an effect frame past its bounds");
        t->frame[i].width=(int)w;t->frame[i].height=(int)h;t->frame[i].pixels=spr+at;
        at+=w*h;
    }
    if(at!=size)return refuse(why,"the effect frames have trailing bytes");
    t->frames=(int)frames;
    if(why)*why=NULL;
    return 1;
}

int AW_EfxParse(const unsigned char *raw,unsigned long size,const unsigned char *spr,unsigned long spr_size,
                aw_efx_table_t *t,const char **why)
{
    unsigned long designs,frames,i;
    if(!raw || !t)return refuse(why,"no table");
    memset(t,0,sizeof *t);
    if(size<AW_EFX_HEAD || memcmp(raw,AW_EFX_MAGIC,4))return refuse(why,"not an effect table");
    if(le16(raw+4)!=AW_EFX_VERSION)return refuse(why,"another version of the effect table");
    designs=le16(raw+6);frames=le16(raw+8);
    if(designs<1 || designs>AW_EFX_DESIGNS_MAX || frames<1 || frames>AW_EFX_FRAMES_MAX || size>AW_EFX_BYTES_MAX ||
       spr_size>AW_EFX_BYTES_MAX-size)
        return refuse(why,"effect table past its bounds");
    if(size!=AW_EFX_HEAD+designs*AW_EFX_DESIGN)return refuse(why,"effect table has the wrong size");
    if(le32(raw+12)!=spr_size)return refuse(why,"the effect frames are not the table's");
    /* the frames: as many as the table says */
    if(!spr || spr_size<AW_EFX_IDSP_HEAD || le32(spr+24)!=frames)return refuse(why,"not the effect frames");
    if(!AW_EfxFrames(spr,spr_size,t,why)){memset(t,0,sizeof *t);return 0;}
    for(i=0;i<designs;i++){
        const unsigned char *r=raw+AW_EFX_HEAD+i*AW_EFX_DESIGN;
        aw_efx_design_t *d=&t->design[i];
        d->kind=r[0];d->look=r[1];d->frame0=r[2];d->frames=r[3];d->fps=r[4];d->count=r[5];
        d->rgb[0]=r[6];d->rgb[1]=r[7];d->rgb[2]=r[8];d->additive=r[9]&1;
        d->width=(float)le16(r+10);d->height=(float)le16(r+12);
        d->centre[0]=(float)les16(r+14);d->centre[1]=(float)les16(r+16);d->centre[2]=(float)les16(r+18);
        d->rise=(float)le16(r+20);d->life=le16(r+22)/1000.0f;d->grow=le16(r+24)/1000.0f;
        d->dir[0]=(signed char)r[26]/127.0f;d->dir[1]=(signed char)r[27]/127.0f;d->dir[2]=(signed char)r[28]/127.0f;
        d->variant=r[29];
        d->rate=le16(r+30)/10.0f;
        if(d->kind<1 || d->kind>AW_EFX_KINDS || d->look<AW_EFX_PLUME || d->look>AW_EFX_RISING || d->frames<1 ||
           (unsigned long)(d->frame0+d->frames)>frames || d->count<1 || !(d->width>0))
            return refuse(why,"an effect design past its bounds");
        if(d->look!=AW_EFX_PLUME && !(d->life>0))return refuse(why,"an effect design without a life");
        if(d->look==AW_EFX_PLUME && d->fps<1)d->fps=1;
    }
    t->designs=(int)designs;t->frames=(int)frames;t->bytes=size+spr_size;
    if(why)*why=NULL;
    return 1;
}

int AW_EfxDesignOf(const aw_efx_table_t *t,int kind,int variant)
{
    int i;
    if(!t)return -1;
    for(i=0;i<t->designs;i++)if(t->design[i].kind==kind && t->design[i].variant==variant)return i;
    return -1;
}

int AW_EfxDesignOfKind(const aw_efx_table_t *t,int kind)
{
    return AW_EfxDesignOf(t,kind,0);
}

const char *AW_EfxKindName(int kind)
{
    static const char *const names[AW_EFX_KINDS+1]={"none","mist","water spray","steam","smoke","bubbles",
                                                         "sparkle"};
    return kind>=0 && kind<=AW_EFX_KINDS?names[kind]:"?";
}
const char *AW_EfxLookName(int look)
{
    return look==AW_EFX_PLUME?"plume":look==AW_EFX_PUFFS?"puffs":look==AW_EFX_RISING?"rising":"?";
}

float AW_EfxPuffAge(double clock,float life,int puff,int puffs,int seed)
{
    double u;
    if(!(life>0))return 0;
    if(puffs<1)puffs=1;
    /* each puff rises the emitter's rise in its lifetime, a third of a life apart, seeded by its place; the fraction
     * without fmod (68040: library-free) */
    u=clock/life+(double)puff/puffs+(double)(seed%7)*0.137;
    return (float)(u-(double)(long)u);
}

int AW_EfxPuffFrame(float age,int frames)
{
    int f;
    if(frames<1)return 0;
    f=(int)(age*frames);
    return f>frames-1?frames-1:f<0?0:f;
}

int AW_EfxPuffLevel(int frame,int frames,int faint)
{
    return !faint && frame*2<frames?AW_EFX_SEE_66:AW_EFX_SEE_33;
}

/* the bubbles' drift across their rise: eight ways round (cos, sin of k x 45 degrees, written out) */
static const float drift[8][2]={{1,0},{.7071f,.7071f},{0,1},{-.7071f,.7071f},{-1,0},{-.7071f,-.7071f},{0,-1},
                                {.7071f,-.7071f}};

int AW_EfxEmit(const aw_efx_table_t *t,int design,const float at[3],const float dir[3],float scale,double clock,int seed,
               aw_efx_sprite_t *out,int max)
{
    const aw_efx_design_t *d;int n=0,i,k,count;float age,rise,w,seconds,grown;
    if(!t || design<0 || design>=t->designs || !at || !out || max<1)return 0;
    d=&t->design[design];
    if(!dir)dir=d->dir;
    if(!(scale>0))scale=1;
    if(d->look==AW_EFX_PLUME){
        long u=(long)(clock*d->fps);
        if(u<0)u=-u;
        out[0].org[0]=at[0];out[0].org[1]=at[1];out[0].org[2]=at[2];
        out[0].kind=d->kind;out[0].blend=NULL;
        out[0].width=d->width*AW_EFX_LOCAL*scale;
        out[0].frame=d->frame0+(int)((u+(seed&255))%d->frames);
        return 1;
    }
    count=d->count;
    if(d->look==AW_EFX_RISING && count>AW_EFX_RISING_MAX)count=AW_EFX_RISING_MAX;
    rise=d->rise*AW_EFX_LOCAL*scale;
    for(i=0;i<count && n<max;i++){
        aw_efx_sprite_t *s=&out[n];
        age=AW_EfxPuffAge(clock,d->life,i,count,seed);
        if(d->look==AW_EFX_PUFFS){
            w=d->width*AW_EFX_LOCAL*scale*(1.0f+age*AW_EFX_PUFF_GROW);
            for(k=0;k<3;k++)s->org[k]=at[k]+dir[k]*age*rise;
            s->frame=d->frame0+AW_EfxPuffFrame(age,d->frames);
        }else{
            /* a bubble grows over the system's grow time (longer than its life in the original: never full size) */
            seconds=age*d->life;
            grown=d->grow>0 && seconds<d->grow?seconds/d->grow:1.0f;
            w=d->width*AW_EFX_LOCAL*scale*grown;
            k=(i*5+seed)&7;
            s->org[0]=at[0]+(dir[0]+drift[k][0]*AW_EFX_RISING_SPREAD)*age*rise;
            s->org[1]=at[1]+(dir[1]+drift[k][1]*AW_EFX_RISING_SPREAD)*age*rise;
            s->org[2]=at[2]+dir[2]*age*rise;
            s->frame=d->frame0;
        }
        s->width=w;s->kind=d->kind;s->blend=NULL;
        if(w>0)n++;
    }
    return n;
}
