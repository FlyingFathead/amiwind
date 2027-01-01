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

/* the sine of X, 0 to a quarter turn, without the library (68040): its series to x^9, under 4e-6 off at a quarter turn;
 * a wide design's along and across shares, once a table */
static float efx_sine(float x)
{
    float x2=x*x;
    return x*(1-x2/6*(1-x2/20*(1-x2/42*(1-x2/72))));
}

static float efx_abs(float x) {return x<0?-x:x;}
/* the texel a square of PIXELS pixels samples for its pixel K along a frame side of SIZE texels (aw_efx_draw.c blit:
 * the step SIZE / PIXELS in 16.16, half a step in, the last texel at most) */
static int efx_sample(int size,int pixels,int k)
{
    long step=((long)size<<16)/pixels,sv=(long)k*step+(step>>1);
    return (int)(sv>>16)<size?(int)(sv>>16):size-1;
}
/* LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72: a moving design's APART, TRAVEL, TALL and DOT (aw_efx.h aw_efx_design_t). Its
 * frames are T's. TRAVEL bounds the particle's way from its emitter (efx_moving below): the start box's place, at most
 * half of each side (their sum bounds its length), turned by the placement's turn; the throw, at most the speed and its
 * spread along DIR (its sum of sides bounds its length) and the cone across it (sixteen ways of length 1.0001 at most),
 * turned the same way, over the shown life; the pull's half t x t; a hundredth and a unit more for the rounding. DOT
 * looks at every texel a square of one or two pixels a side samples, both ways, in every frame of the design. */
static void efx_thrown(aw_efx_design_t *d,const aw_efx_table_t *t)
{
    float sp,way,tall=0;int f,w,h,x,y,solid=0;
    d->apart=d->ring;
    sp=d->speed*(1.0f+d->spread);
    way=sp*(efx_abs(d->along)*(efx_abs(d->dir[0])+efx_abs(d->dir[1])+efx_abs(d->dir[2]))+efx_abs(d->cone)*1.0001f);
    d->travel=(AW_EFX_TURN_MAX*(0.5f*(d->box[0]+d->box[1])+way*d->shown)+0.5f*efx_abs(d->pull)*d->shown*d->shown)*
              1.01f+1.0f;
    for(f=d->frame0;f<d->frame0+d->frames && f<t->frames;f++){
        const aw_efx_frame_t *fr=&t->frame[f];
        if(fr->width<1 || fr->height<1 || !fr->pixels){solid=1;continue;}
        if((float)fr->height/(float)fr->width>tall)tall=(float)fr->height/(float)fr->width;
        for(w=1;w<=2;w++)for(h=1;h<=2;h++)for(x=0;x<w;x++)for(y=0;y<h;y++)
            if(fr->pixels[efx_sample(fr->height,h,y)*fr->width+efx_sample(fr->width,w,x)]!=AW_EFX_HOLE)solid=1;
    }
    d->tall=tall;d->dot=!solid;
}

int AW_EfxParse(const unsigned char *raw,unsigned long size,const unsigned char *spr,unsigned long spr_size,
                aw_efx_table_t *t,const char **why)
{
    unsigned long designs,frames,i,row;
    if(!raw || !t)return refuse(why,"no table");
    memset(t,0,sizeof *t);
    if(size<AW_EFX_HEAD || memcmp(raw,AW_EFX_MAGIC,4))return refuse(why,"not an effect table");
    /* version 2 (OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72) or version 1, whose rows are version 2's first 32 bytes */
    if(le16(raw+4)==AW_EFX_VERSION)row=AW_EFX_DESIGN;
    else if(le16(raw+4)==1)row=AW_EFX_DESIGN_V1;
    else return refuse(why,"another version of the effect table");
    designs=le16(raw+6);frames=le16(raw+8);
    if(designs<1 || designs>AW_EFX_DESIGNS_MAX || frames<1 || frames>AW_EFX_FRAMES_MAX || size>AW_EFX_BYTES_MAX ||
       spr_size>AW_EFX_BYTES_MAX-size)
        return refuse(why,"effect table past its bounds");
    if(size!=AW_EFX_HEAD+designs*row)return refuse(why,"effect table has the wrong size");
    if(le32(raw+12)!=spr_size)return refuse(why,"the effect frames are not the table's");
    /* the frames: as many as the table says */
    if(!spr || spr_size<AW_EFX_IDSP_HEAD || le32(spr+24)!=frames)return refuse(why,"not the effect frames");
    if(!AW_EfxFrames(spr,spr_size,t,why)){memset(t,0,sizeof *t);return 0;}
    for(i=0;i<designs;i++){
        const unsigned char *r=raw+AW_EFX_HEAD+i*row;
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
        /* the rising look's motion (version 2's bytes 32 to 38, and byte 39's flags, aw_efx.h): all 0 = the rule of
         * before */
        d->shown=d->life;d->along=1.0f;
        if(row==AW_EFX_DESIGN && d->look==AW_EFX_RISING && (r[32]|r[33]|r[34]|r[35]|r[36]|r[37]|r[38])){
            d->moves=1;d->ring=(r[39]&AW_EFX_RING)!=0;
            d->box[0]=r[32]*AW_EFX_BOX_STEP;d->box[1]=r[33]*AW_EFX_BOX_STEP;d->pull=(float)les16(r+34);
            d->cone=r[36]/255.0f;d->spread=r[37]/255.0f;d->fade=r[38]/255.0f;
            /* a wide throw (the lava sparks'): byte 36 its angle off DIR, the speed split along and across it */
            if(r[39]&AW_EFX_WIDE){
                float a=r[36]*AW_EFX_WIDE_STEP;
                d->cone=efx_sine(a);d->along=efx_sine(AW_EFX_QUARTER-a);
            }
            d->speed=d->rise/d->life;
            /* thrown up and pulled down: back at its birth height after 2 x speed along x up / pull (a mire's bubbles
             * under the mud); a throw down pulled up (the lava sparks') lives its whole life */
            if(d->dir[2]>0 && d->pull<0){
                float back=-2.0f*d->speed*d->along*d->dir[2]/d->pull;
                if(back>0 && back<d->shown)d->shown=back;
            }
            efx_thrown(d,t);                /* LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72 */
        }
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

/* the puffs' width (aw_efx.h AW_EfxPuffWidthSet): 1 as before, 2 as the original's particle square */
static int puff_width=1;
void AW_EfxPuffWidthSet(int width) {puff_width=width==2?2:1;}
int AW_EfxPuffWidth(void) {return puff_width;}

int AW_EfxPuffLevel(int frame,int frames,int faint)
{
    if(puff_width==2 && faint && frame*2<frames)return AW_EFX_SEE_44;   /* the steam's first half with wide puffs */
    return !faint && frame*2<frames?AW_EFX_SEE_66:AW_EFX_SEE_33;
}

/* the bubbles' drift across their rise: eight ways round (cos, sin of k x 45 degrees, written out) */
static const float drift[8][2]={{1,0},{.7071f,.7071f},{0,1},{-.7071f,.7071f},{-1,0},{-.7071f,-.7071f},{0,-1},
                                {.7071f,-.7071f}};

/* OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72: the sixteen ways across a moving particle's throw (cos, sin of k x 22.5 degrees) */
static const float across16[16][2]={{1,0},{.9239f,.3827f},{.7071f,.7071f},{.3827f,.9239f},{0,1},{-.3827f,.9239f},
                                    {-.7071f,.7071f},{-.9239f,.3827f},{-1,0},{-.9239f,-.3827f},{-.7071f,-.7071f},
                                    {-.3827f,-.9239f},{0,-1},{.3827f,-.9239f},{.7071f,-.7071f},{.9239f,-.3827f}};

/* a moving particle's draws, a hash of its cycle, its number and the placement's seed, the same 32 bits on every
 * machine */
static unsigned long efx_hash(long cycle,int i,int seed)
{
    unsigned long h=((unsigned long)cycle*2654435761UL+(unsigned long)i*40503UL+(unsigned long)seed*97UL)&0xffffffffUL;
    h^=h>>15;h=(h*2246822519UL)&0xffffffffUL;
    h^=h>>13;h=(h*3266489917UL)&0xffffffffUL;
    return h^(h>>16);
}

/* particle I of COUNT of a design that moves (aw_efx_design_t moves): its place into ORG, its width back (0: not
 * drawn). Its life is the design's shown seconds, a cycle of AW_EfxPuffAge's; each cycle a new birth: a place in the
 * start box turned by TURN, a speed and a way in the cone */
static float efx_moving(const aw_efx_design_t *d,const float at[3],const float dir[3],const float turn[2],float scale,
                        double clock,int seed,int i,int count,float org[3])
{
    long cycle;unsigned long h;int k,j;
    float age,t,rx,ry,rs,rr,bx,by,c=1,sn=0,sp,v[3],off[3],w,f;
    age=AW_EfxPuffAge(clock,d->shown,i,count,seed);
    cycle=(long)(clock/d->shown+(double)i/count+(double)(seed%7)*0.137);   /* AW_EfxPuffAge's u, whole */
    if(turn){c=turn[0];sn=turn[1];}
    t=age*d->shown;
    h=efx_hash(cycle,i,seed);
    rx=(h&255)/127.5f-1;ry=((h>>8)&255)/127.5f-1;rs=((h>>16)&255)/127.5f-1;
    k=(int)((h>>24)&15);rr=d->ring?1.0f:((h>>28)&15)/15.0f;
    bx=rx*d->box[0]*0.5f;by=ry*d->box[1]*0.5f;
    sp=d->speed*(1.0f+d->spread*rs);
    /* the cone's spread across the throw (the original's vertical angle; across the vertical for these throws: the
     * mires' and the ritual parts' straight up, the Sotha Sil sparks' and the lava sparks' straight down), all round
     * for a ring; ALONG 1 but for a wide throw */
    v[0]=sp*(d->along*dir[0]+d->cone*rr*across16[k][0]);v[1]=sp*(d->along*dir[1]+d->cone*rr*across16[k][1]);
    v[2]=sp*d->along*dir[2];
    off[0]=c*bx-sn*by+v[0]*t;off[1]=sn*bx+c*by+v[1]*t;off[2]=v[2]*t+0.5f*d->pull*t*t;
    /* thrown up against the pull and back below its birth height: under the mud, not drawn */
    if(d->dir[2]>0 && d->pull<0 && off[2]<0)return 0;
    for(j=0;j<3;j++)org[j]=at[j]+off[j]*AW_EFX_LOCAL*scale;
    w=d->width*AW_EFX_LOCAL*scale;
    if(d->grow>0 && t<d->grow)w*=t/d->grow;
    if(d->fade>0){f=d->life*d->fade;if(t>d->life-f)w*=(d->life-t)/f;}
    return w>0?w:0;
}

int AW_EfxEmit(const aw_efx_table_t *t,int design,const float at[3],const float dir[3],float scale,double clock,int seed,
               aw_efx_sprite_t *out,int max)
{
    return AW_EfxEmitTurned(t,design,at,dir,NULL,scale,clock,seed,out,max);
}

int AW_EfxEmitTurned(const aw_efx_table_t *t,int design,const float at[3],const float dir[3],const float turn[2],
                     float scale,double clock,int seed,aw_efx_sprite_t *out,int max)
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
        out[0].kind=d->kind;out[0].blend=NULL;out[0].haze=0;
        out[0].width=d->width*AW_EFX_LOCAL*scale;
        out[0].frame=d->frame0+(int)((u+(seed&255))%d->frames);
        return 1;
    }
    count=d->count;
    if(d->look==AW_EFX_RISING && count>AW_EFX_RISING_MAX)count=AW_EFX_RISING_MAX;
    rise=d->rise*AW_EFX_LOCAL*scale;
    for(i=0;i<count && n<max;i++){
        aw_efx_sprite_t *s=&out[n];
        if(d->moves){
            w=efx_moving(d,at,dir,turn,scale,clock,seed,i,count,s->org);
            s->frame=d->frame0;s->width=w;s->kind=d->kind;s->blend=NULL;s->haze=0;
            if(w>0)n++;
            continue;
        }
        age=AW_EfxPuffAge(clock,d->life,i,count,seed);
        if(d->look==AW_EFX_PUFFS){
            w=d->width*AW_EFX_LOCAL*scale*(1.0f+age*AW_EFX_PUFF_GROW);
            if(puff_width==2)w*=2.0f;               /* twice the particle's size across (aw_efx.h AW_EfxPuffWidthSet) */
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
        s->width=w;s->kind=d->kind;s->blend=NULL;s->haze=0;
        if(w>0)n++;
    }
    return n;
}

/* LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72: the insertion of candidate I at D2 among the nearest MAX (FOUND so far, BEST
 * their candidate numbers, BEST_D their squared distances): of equals the earlier first, as efx_frame chose before */
static void efx_nearest(int i,float d2,int *best,float *best_d,int *found,int max)
{
    int j;
    for(j=*found<max?(*found)++:max;j>0 && best_d[j-1]>d2;j--)
        if(j<max){best_d[j]=best_d[j-1];best[j]=best[j-1];}
    if(j<max){best_d[j]=d2;best[j]=i;}
}
int AW_EfxChoose(const float *d2,const unsigned char *thrown,int count,int apart,int *nearest,int *thrown_rows,
                 int *nthrown)
{
    float nearest_d[AW_EFX_DRAW_MAX],thrown_d[AW_EFX_APART_MAX];int found=0,found_thrown=0,i;
    for(i=0;i<count;i++){
        if(apart && thrown && thrown[i]){
            if(thrown_rows)efx_nearest(i,d2[i],thrown_rows,thrown_d,&found_thrown,AW_EFX_APART_MAX);
            continue;
        }
        efx_nearest(i,d2[i],nearest,nearest_d,&found,AW_EFX_DRAW_MAX);
    }
    if(nthrown)*nthrown=found_thrown;
    return found;
}

float AW_EfxDotDepth(const aw_efx_design_t *d,float scale,float xscale,float yscale)
{
    float across;
    if(!d || !d->moves || !d->dot || !(scale>0))return 0;
    across=xscale>yscale*d->tall?xscale:yscale*d->tall;
    return (d->width*across+d->travel)*AW_EFX_LOCAL*scale;
}

/* ---- MIST-STATIC-WHITE-SCREEN-79: the haze (aw_efx.h) ---- */
int AW_EfxHazes(const aw_efx_design_t *d)
{
    return d && d->kind==AW_EFX_MIST && d->look==AW_EFX_PLUME && d->variant!=0;
}

/* texel K's share of full cover along a side of SIZE texels, 1 to AW_EFX_HAZE_COVER: full inside the outer quarters */
static int haze_side(int size,int k)
{
    int m=k<size-1-k?k:size-1-k,e=(2*m+1)*2*AW_EFX_HAZE_COVER/size;
    return e>AW_EFX_HAZE_COVER?AW_EFX_HAZE_COVER:e<1?1:e;
}
void AW_EfxHazeFrames(aw_efx_table_t *t,unsigned char *spr)
{
    /* how many of four bits are set */
    static const unsigned char bits[16]={0,1,1,2,1,2,2,3,1,2,2,3,2,3,3,4};
    unsigned char four[AW_EFX_SIDE_MAX];int i,f,x,y,k,n,w,h,c;unsigned char *p;
    if(!t || !spr)return;
    for(i=0;i<t->designs;i++){
        if(!AW_EfxHazes(&t->design[i]))continue;
        /* designs of the same frames share them (tools/effect_kinds.py): turned once */
        for(k=0;k<i && !(AW_EfxHazes(&t->design[k]) && t->design[k].frame0==t->design[i].frame0);k++);
        if(k<i)continue;
        for(f=t->design[i].frame0;f<t->design[i].frame0+t->design[i].frames && f<t->frames;f++){
            w=t->frame[f].width;h=t->frame[f].height;p=spr+(t->frame[f].pixels-spr);
            /* FOUR: a column's texels in the four rows y - 1 to y + 2, a bit each; a row is read before it is written */
            for(x=0;x<w;x++)four[x]=(unsigned char)((p[x]!=AW_EFX_HOLE)<<1 | (h>1 && p[w+x]!=AW_EFX_HOLE));
            for(y=0;y<h;y++,p+=w){
                for(x=0;x<w;x++)
                    four[x]=(unsigned char)((four[x]<<1 | (y+2<h && p[2*w+x]!=AW_EFX_HOLE))&15);
                for(x=0;x<w;x++){
                    for(n=0,k=x-1;k<=x+2;k++)if(k>=0 && k<w)n+=bits[four[k]];
                    c=n*(AW_EFX_HAZE_COVER/16)*haze_side(w,x)*haze_side(h,y)/(AW_EFX_HAZE_COVER*AW_EFX_HAZE_COVER);
                    p[x]=(unsigned char)(c>0?c:AW_EFX_HOLE);
                }
            }
        }
    }
}

int AW_EfxHazeShare(float zi)
{
    float s=zi*(AW_EFX_HAZE_NEAR*AW_EFX_HAZE_COVER);
    return s>=AW_EFX_HAZE_COVER?AW_EFX_HAZE_COVER:s>1?(int)s:1;
}

void AW_EfxHazeShade(const unsigned char rgb[3],int light,unsigned char out[3])
{
    int k,m=light<64?64:light<128?104:light<192?160:232;
    for(k=0;k<3;k++)out[k]=(unsigned char)(rgb[k]*m>>8);
}
