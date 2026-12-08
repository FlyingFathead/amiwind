/* SPDX-License-Identifier: GPL-2.0-or-later
 * EFFECT-ACTIVATORS-DRAWN-72 (v0.0.72): the effect kinds (aw_efx_rules.c, aw_efx_draw.c). The original's waterfall mist,
 * water spray, steam, smoke and bubbles: the designs' table and frames read and refused when wrong, what one emitter
 * shows at a moment (a plume cycling its frames, puffs rising and growing, bubbles rising), and the drawing: projected,
 * holes left, hidden behind nearer surfaces, the pixel budget to the nearest first (thinned, then left out), far to near.
 * None of this existed before (nothing drew these kinds): every check here fails on the old code, but one, which must
 * pass on both: the smoke's puffs are the same as before, number for number (the formula aw_atmos.c's smoke loop had
 * before v0.0.72, kept here as it was). The puffs drawn see-through (SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72): see_through. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_efx.h"

#define W 64
#define H 48
static unsigned char pixels[W*H];static short depths[W*H];
static unsigned char dat[AW_EFX_HEAD+3*AW_EFX_DESIGN],spr[1024],work_dat[sizeof dat],work_spr[sizeof spr+4];
static unsigned long dat_size,spr_size;
static aw_efx_table_t table;
static aw_efx_sprite_t sprites[AW_EFX_SPRITES_MAX];
static float absf(float x){return x<0?-x:x;}

static void put16(unsigned char *p,unsigned long v){p[0]=(unsigned char)(v&255);p[1]=(unsigned char)((v>>8)&255);}
static void put32(unsigned char *p,unsigned long v){put16(p,v&65535);put16(p+2,(v>>16)&65535);}

/* one design row (aw_efx.h, tools/effect_kinds.py AWX_DESIGN) */
static void design_row(unsigned char *r,int kind,int look,int frame0,int frames,int fps,int count,unsigned width,
                       unsigned height,unsigned rise,unsigned life_ms,unsigned grow_ms,int dz)
{
    memset(r,0,AW_EFX_DESIGN);
    r[0]=(unsigned char)kind;r[1]=(unsigned char)look;r[2]=(unsigned char)frame0;r[3]=(unsigned char)frames;
    r[4]=(unsigned char)fps;r[5]=(unsigned char)count;r[6]=200;r[7]=210;r[8]=220;
    put16(r+10,width);put16(r+12,height);put16(r+20,rise);put16(r+22,life_ms);put16(r+24,grow_ms);
    r[28]=(unsigned char)(signed char)dz;put16(r+30,25);
}
/* one single frame of the sprite (IDSP: type 0, origin, width, height, then the pixels); HOLES_LEFT: its left half holes */
static unsigned char *frame(unsigned char *p,int w,int h,int value,int holes_left)
{
    int x,y;
    put32(p,0);put32(p+4,(unsigned long)-(long)(w/2));put32(p+8,(unsigned long)(h/2));put32(p+12,(unsigned long)w);
    put32(p+16,(unsigned long)h);p+=AW_EFX_IDSP_FRAME;
    for(y=0;y<h;y++)for(x=0;x<w;x++)*p++=(unsigned char)(holes_left && x<w/2?AW_EFX_HOLE:value);
    return p;
}
/* the table: 0 the mist's plume (frames 0, 1: 8 x 4, the first with its left half holes), 1 the smoke's puffs (frames
 * 2 to 5: 4 x 4, the values 60 to 63), 2 the bubbles (frame 6: 2 x 2) */
static void build(void)
{
    unsigned char *p=spr+AW_EFX_IDSP_HEAD;int k;
    memset(spr,0,sizeof spr);memcpy(spr,"IDSP",4);put32(spr+4,1);put32(spr+8,2);put32(spr+16,8);put32(spr+20,4);
    put32(spr+24,7);
    p=frame(p,8,4,50,1);p=frame(p,8,4,51,0);
    for(k=0;k<4;k++)p=frame(p,4,4,60+k,0);
    p=frame(p,2,2,70,0);
    spr_size=(unsigned long)(p-spr);
    memset(dat,0,sizeof dat);memcpy(dat,AW_EFX_MAGIC,4);put16(dat+4,AW_EFX_VERSION);put16(dat+6,3);put16(dat+8,7);
    put32(dat+12,spr_size);
    design_row(dat+AW_EFX_HEAD,AW_EFX_MIST,AW_EFX_PLUME,0,2,5,1,64,32,0,0,0,0);
    design_row(dat+AW_EFX_HEAD+AW_EFX_DESIGN,AW_EFX_SMOKE,AW_EFX_PUFFS,2,4,0,3,45,0,208,2000,0,127);
    design_row(dat+AW_EFX_HEAD+2*AW_EFX_DESIGN,AW_EFX_BUBBLES,AW_EFX_RISING,6,1,0,10,5,0,130,4333,6667,127);
    dat_size=sizeof dat;
}
static int parse_work(unsigned long dsize,unsigned long ssize)
{
    const char *why=NULL;aw_efx_table_t t;int ok=AW_EfxParse(work_dat,dsize,work_spr,ssize,&t,&why);
    assert(ok?why==NULL:why!=NULL);
    return ok;
}
static void fresh(void){memcpy(work_dat,dat,sizeof dat);memset(work_spr,0,sizeof work_spr);memcpy(work_spr,spr,spr_size);}

static void table_rules(void)
{
    const char *why="x";
    build();
    assert(AW_EfxParse(dat,dat_size,spr,spr_size,&table,&why) && why==NULL);
    assert(table.designs==3 && table.frames==7 && table.bytes==dat_size+spr_size);
    assert(table.frame[0].width==8 && table.frame[0].height==4 && table.frame[0].pixels[0]==AW_EFX_HOLE);
    assert(table.frame[0].pixels[4]==50 && table.frame[1].pixels[0]==51);
    assert(table.frame[2].width==4 && table.frame[5].pixels[15]==63 && table.frame[6].pixels[3]==70);
    assert(table.design[0].kind==AW_EFX_MIST && table.design[0].look==AW_EFX_PLUME && table.design[0].fps==5);
    assert(table.design[0].width==64 && table.design[0].height==32);
    assert(table.design[1].kind==AW_EFX_SMOKE && table.design[1].count==3 && table.design[1].rise==208);
    assert(absf(table.design[1].life-2.0f)<1e-6f && table.design[1].dir[2]==1.0f && table.design[1].dir[0]==0);
    assert(absf(table.design[2].grow-6.667f)<1e-6f && absf(table.design[2].rate-2.5f)<1e-6f);
    assert(table.design[2].rgb[0]==200 && table.design[2].rgb[2]==220);
    assert(AW_EfxDesignOfKind(&table,AW_EFX_SMOKE)==1 && AW_EfxDesignOfKind(&table,AW_EFX_BUBBLES)==2);
    assert(AW_EfxDesignOfKind(&table,AW_EFX_STEAM)==-1 && AW_EfxDesignOfKind(NULL,AW_EFX_MIST)==-1);
    assert(!strcmp(AW_EfxKindName(AW_EFX_SPRAY),"water spray") && !strcmp(AW_EfxKindName(9),"?"));
    assert(!strcmp(AW_EfxLookName(AW_EFX_RISING),"rising"));
    /* refused: every way the two files can be wrong, and nothing kept of a refused table */
    assert(!AW_EfxParse(NULL,0,spr,spr_size,&table,NULL));
    fresh();assert(parse_work(dat_size,spr_size));
    fresh();work_dat[3]='E';assert(!parse_work(dat_size,spr_size));                 /* AWX1 */
    fresh();put16(work_dat+4,3);assert(!parse_work(dat_size,spr_size));             /* another version */
    fresh();put16(work_dat+6,0);assert(!parse_work(dat_size,spr_size));             /* no design */
    fresh();assert(!parse_work(dat_size-1,spr_size));                               /* the table's size */
    fresh();put32(work_dat+12,spr_size+1);assert(!parse_work(dat_size,spr_size));   /* another sprite's */
    fresh();work_spr[0]='X';assert(!parse_work(dat_size,spr_size));                 /* not a sprite */
    fresh();put32(work_spr+24,6);assert(!parse_work(dat_size,spr_size));            /* another frame count */
    fresh();put32(work_spr+AW_EFX_IDSP_HEAD,1);assert(!parse_work(dat_size,spr_size));      /* a group, not single */
    fresh();put32(work_spr+AW_EFX_IDSP_HEAD+12,0);assert(!parse_work(dat_size,spr_size));   /* no width */
    fresh();put32(work_spr+AW_EFX_IDSP_HEAD+16,AW_EFX_SIDE_MAX+1);assert(!parse_work(dat_size,spr_size));
    fresh();put32(work_dat+12,spr_size-1);assert(!parse_work(dat_size,spr_size-1));         /* the last frame cut */
    fresh();put32(work_dat+12,spr_size+1);assert(!parse_work(dat_size,spr_size+1));         /* a trailing byte */
    fresh();work_dat[AW_EFX_HEAD]=AW_EFX_KINDS+1;assert(!parse_work(dat_size,spr_size));    /* no such kind */
    fresh();work_dat[AW_EFX_HEAD+1]=4;assert(!parse_work(dat_size,spr_size));               /* no such look */
    fresh();work_dat[AW_EFX_HEAD+AW_EFX_DESIGN+3]=6;assert(!parse_work(dat_size,spr_size)); /* frames past the table */
    fresh();put16(work_dat+AW_EFX_HEAD+AW_EFX_DESIGN+22,0);assert(!parse_work(dat_size,spr_size));  /* puffs, no life */
    fresh();put16(work_dat+AW_EFX_HEAD+10,0);assert(!parse_work(dat_size,spr_size));        /* no width */
    fresh();assert(!parse_work(AW_EFX_BYTES_MAX,spr_size));                                 /* past the budget */
    assert(AW_EfxParse(dat,dat_size,spr,spr_size,&table,NULL));
}

/* PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72: a design's variant (its byte 29, 0 in every table before it) and the design a
 * row of a kind and variant is drawn with (AW_EfxDesignOf); the kind's own design (AW_EfxDesignOfKind, DemoWind's) is
 * its variant 0, wherever it stands, so a table of variant-0 designs answers as before. Fails on the old code: there
 * was no variant and no AW_EfxDesignOf. */
static aw_efx_table_t variants;
static void variant_rules(void)
{
    int k;
    build();
    assert(AW_EfxParse(dat,dat_size,spr,spr_size,&variants,NULL));
    for(k=0;k<variants.designs;k++)assert(variants.design[k].variant==0);
    assert(AW_EfxDesignOf(&variants,AW_EFX_SMOKE,0)==1 && AW_EfxDesignOf(&variants,AW_EFX_SMOKE,1)==-1);
    assert(AW_EfxDesignOfKind(&variants,AW_EFX_MIST)==0 && AW_EfxDesignOf(NULL,AW_EFX_MIST,0)==-1);
    /* the mist's plume made variant 2, the smoke's puffs made the mist's own design (variant 0) after it */
    fresh();work_dat[AW_EFX_HEAD+29]=2;work_dat[AW_EFX_HEAD+AW_EFX_DESIGN]=AW_EFX_MIST;
    assert(AW_EfxParse(work_dat,dat_size,work_spr,spr_size,&variants,NULL));
    assert(variants.design[0].variant==2 && variants.design[1].variant==0 && variants.design[0].rate==2.5f);
    assert(AW_EfxDesignOf(&variants,AW_EFX_MIST,2)==0 && AW_EfxDesignOf(&variants,AW_EFX_MIST,0)==1);
    assert(AW_EfxDesignOfKind(&variants,AW_EFX_MIST)==1);              /* the kind's own, not the earlier variant */
    assert(AW_EfxDesignOf(&variants,AW_EFX_MIST,3)==-1 && AW_EfxDesignOfKind(&variants,AW_EFX_SMOKE)==-1);
    /* a variant alone: its rows draw it, the kind's own rows (and DemoWind) nothing */
    fresh();work_dat[AW_EFX_HEAD+29]=255;
    assert(AW_EfxParse(work_dat,dat_size,work_spr,spr_size,&variants,NULL));
    assert(AW_EfxDesignOf(&variants,AW_EFX_MIST,255)==0 && AW_EfxDesignOfKind(&variants,AW_EFX_MIST)==-1);
}

/* the smoke's puffs before v0.0.72 (aw_atmos.c's smoke loop, smoke_update, as it was: SMOKE_PUFFS 3, four frames) */
static float old_age(double realtime,float life,int p,int seed)
{
    float t;
    {double u=realtime/life+(double)p/3+(double)(seed%7)*0.137;
     t=(float)(u-(double)(long)u);}
    return t;
}
static int old_frame(float t){int frame=(int)(t*4);if(frame>3)frame=3;return frame;}

static void puff_rules(void)
{
    static const float lives[]={0.25f,0.5f,1.0f,1.1333f,2.0f,3.35f,12.75f};
    static const double clocks[]={0,0.016,0.5,1,1.7,9.99,123.456,4000.25,86399.9,250000.125};
    int l,c,p,seed,n,i;float age,old;
    /* the same puffs as before, bit for bit: age, frame and width */
    for(l=0;l<(int)(sizeof lives/sizeof lives[0]);l++)
        for(c=0;c<(int)(sizeof clocks/sizeof clocks[0]);c++)
            for(p=0;p<3;p++)
                for(seed=0;seed<40;seed++){
                    age=AW_EfxPuffAge(clocks[c],lives[l],p,3,seed);old=old_age(clocks[c],lives[l],p,seed);
                    assert(!memcmp(&age,&old,sizeof age));
                    assert(age>=0 && age<1);
                    assert(AW_EfxPuffFrame(age,4)==old_frame(old));
                    assert(1.0f+age*AW_EFX_PUFF_GROW==1.0f+old*1.5f);
                }
    assert(AW_EfxPuffAge(5,0,0,3,0)==0 && AW_EfxPuffFrame(0.99f,4)==3 && AW_EfxPuffFrame(-0.5f,4)==0);
    /* the smoke design's emitter: three puffs, each as the smoke's (width bit for bit, rise within rounding) */
    for(c=0;c<(int)(sizeof clocks/sizeof clocks[0]);c++){
        static const float at[3]={10,-20,30};
        n=AW_EfxEmit(&table,1,at,NULL,1.0f,clocks[c],5,sprites,AW_EFX_SPRITES_MAX);
        assert(n==3);
        for(i=0;i<3;i++){
            float t=old_age(clocks[c],2.0f,i,5),scale=1.0f+t*1.5f,width=45*0.25f*scale;
            assert(!memcmp(&sprites[i].width,&width,sizeof width));
            assert(sprites[i].frame==2+old_frame(t));
            assert(sprites[i].org[0]==10 && sprites[i].org[1]==-20);
            assert(absf(sprites[i].org[2]-(30+t*208*0.25f))<1e-3f);
        }
    }
    /* along the emitter's own direction, a given one over the design's */
    {static const float at[3]={0,0,0},side[3]={1,0,0};
     n=AW_EfxEmit(&table,1,at,side,2.0f,0.5,0,sprites,AW_EFX_SPRITES_MAX);
     for(i=0;i<n;i++)assert(sprites[i].org[0]>=0 && sprites[i].org[2]==0 && sprites[i].org[0]<=208*0.25f*2+1e-3f);}
    /* at most MAX */
    {static const float at[3]={0,0,0};
     assert(AW_EfxEmit(&table,1,at,NULL,1,0.3,0,sprites,2)==2 && AW_EfxEmit(&table,7,at,NULL,1,0,0,sprites,9)==0);}
}

static void plume_and_rising_rules(void)
{
    static const float at[3]={40,5,-6};int n,i;
    /* the plume: one sprite at its centre, its width a quarter (local units), its frames cycled at its rate */
    n=AW_EfxEmit(&table,0,at,NULL,1.0f,0,0,sprites,AW_EFX_SPRITES_MAX);
    assert(n==1 && sprites[0].org[0]==40 && sprites[0].org[1]==5 && sprites[0].org[2]==-6);
    assert(sprites[0].width==16 && sprites[0].frame==0);
    assert(AW_EfxEmit(&table,0,at,NULL,1.0f,0.3,0,sprites,1)==1 && sprites[0].frame==1);    /* 1/5 s on */
    assert(AW_EfxEmit(&table,0,at,NULL,1.0f,0.5,0,sprites,1)==1 && sprites[0].frame==0);    /* round again */
    assert(AW_EfxEmit(&table,0,at,NULL,1.0f,0,1,sprites,1)==1 && sprites[0].frame==1);      /* another place */
    assert(AW_EfxEmit(&table,0,at,NULL,2.0f,0,0,sprites,1)==1 && sprites[0].width==32);     /* a scaled one */
    /* the bubbles: the live ones rising their rise, small and growing, never past their size (grow > life) */
    n=AW_EfxEmit(&table,2,at,NULL,1.0f,7.25,3,sprites,AW_EFX_SPRITES_MAX);
    assert(n>=8 && n<=10);
    for(i=0;i<n;i++){
        assert(sprites[i].frame==6);
        assert(sprites[i].width>0 && sprites[i].width<5*0.25f);
        assert(sprites[i].org[2]>=-6 && sprites[i].org[2]<=-6+130*0.25f+1e-3f);
        assert(absf(sprites[i].org[0]-40)<=130*0.25f*0.25f && absf(sprites[i].org[1]-5)<=130*0.25f*0.25f);
    }
    /* never more than AW_EFX_RISING_MAX of one emitter */
    table.design[2].count=40;
    assert(AW_EfxEmit(&table,2,at,NULL,1.0f,7.25,3,sprites,AW_EFX_SPRITES_MAX)<=AW_EFX_RISING_MAX);
    table.design[2].count=10;
}

static void view(aw_efx_view_t *v,int depth)
{
    memset(v,0,sizeof *v);
    v->buffer=pixels;v->rowbytes=W;v->zbuffer=depth?depths:NULL;v->zwidth=W;
    v->left=0;v->top=0;v->right=W-1;v->bottom=H-1;
    v->forward[0]=1;v->right_axis[1]=-32;v->up_axis[2]=32;     /* looking along +x; the screen's right is -y */
    v->xcenter=32;v->ycenter=24;v->xscale=v->yscale=32;
}
static void clear(void){memset(pixels,10,sizeof pixels);memset(depths,0,sizeof depths);}
static int lit(void){int i,n=0;for(i=0;i<W*H;i++)n+=pixels[i]!=10;return n;}
static int count_value(unsigned char c){int i,n=0;for(i=0;i<W*H;i++)n+=pixels[i]==c;return n;}
static aw_efx_sprite_t one(float x,float y,float z,float width,int frame)
{
    aw_efx_sprite_t s;memset(&s,0,sizeof s);
    s.org[0]=x;s.org[1]=y;s.org[2]=z;s.width=width;s.frame=frame;
    return s;
}

static void drawing(void)
{
    aw_efx_view_t v;aw_efx_count_t c;unsigned long w;unsigned char night[256];int i;
    /* the plume at 32 units, 16 wide: 16 x 8 pixels at the view's centre, its left half holes */
    clear();view(&v,1);memset(&c,0,sizeof c);
    sprites[0]=one(32,0,0,16,0);
    w=AW_EfxDraw(&table,sprites,1,&v,AW_EFX_PIXELS,&c);
    assert(w==64 && lit()==64 && count_value(50)==64);
    assert(pixels[24*W+36]==50 && pixels[24*W+27]==10 && pixels[19*W+36]==10 && pixels[28*W+36]==10);
    assert(c.sprites==1 && c.drawn==1 && c.visited==128 && c.pixels==64 && c.thinned==0 && c.over==0 && c.hidden==0);
    assert(sprites[0].area==128);
    /* behind a nearer surface (its depth nearer than the sprite's): nothing; the depth buffer never written */
    clear();for(i=0;i<W*H;i++)depths[i]=2000;memset(&c,0,sizeof c);
    sprites[0]=one(32,0,0,16,0);
    assert(AW_EfxDraw(&table,sprites,1,&v,AW_EFX_PIXELS,&c)==0 && lit()==0 && c.hidden==1 && depths[24*W+36]==2000);
    /* behind the eye, too near, or off the view: nothing */
    clear();view(&v,0);memset(&c,0,sizeof c);
    sprites[0]=one(-32,0,0,16,0);sprites[1]=one(4,0,0,16,0);sprites[2]=one(32,400,0,16,0);sprites[3]=one(32,0,0,16,99);
    assert(AW_EfxDraw(&table,sprites,4,&v,AW_EFX_PIXELS,&c)==0 && lit()==0 && c.hidden==4);
    /* half off the left edge: clipped, drawn inside the view */
    clear();sprites[0]=one(32,36,0,16,1);
    w=AW_EfxDraw(&table,sprites,1,&v,AW_EFX_PIXELS,NULL);
    assert(w>0 && w<128 && pixels[24*W+0]==51);
    /* the night's colours */
    for(i=0;i<256;i++)night[i]=(unsigned char)(i==50?150:i);
    clear();view(&v,0);v.night=night;sprites[0]=one(32,0,0,16,0);
    AW_EfxDraw(&table,sprites,1,&v,AW_EFX_PIXELS,NULL);
    assert(count_value(150)==64 && count_value(50)==0);
    /* far to near: the nearer covers the farther, the farther seen through the nearer's holes */
    clear();view(&v,0);
    sprites[0]=one(32,0,0,16,0);sprites[1]=one(64,0,0,32,1);
    AW_EfxDraw(&table,sprites,2,&v,AW_EFX_PIXELS,NULL);
    assert(pixels[24*W+36]==50 && pixels[24*W+29]==51);
    /* the budget: past it at full a sprite is thinned to every other pixel, then every fourth, then left out */
    clear();memset(&c,0,sizeof c);sprites[0]=one(32,0,0,16,1);
    w=AW_EfxDraw(&table,sprites,1,&v,64,&c);
    assert(c.thinned==1 && w==64 && c.visited==64 && count_value(51)==64);        /* a checker of the 128 */
    assert(pixels[20*W+24]!=pixels[20*W+25] && pixels[20*W+24]==pixels[21*W+25]);
    clear();memset(&c,0,sizeof c);sprites[0]=one(32,0,0,16,1);
    w=AW_EfxDraw(&table,sprites,1,&v,32,&c);
    assert(c.thinned==1 && w==32 && c.visited==32);                                 /* every other row's half */
    clear();memset(&c,0,sizeof c);sprites[0]=one(32,0,0,16,1);
    assert(AW_EfxDraw(&table,sprites,1,&v,31,&c)==0 && c.over==1 && c.drawn==0 && lit()==0);
    /* the nearest first, whatever the order they come in: the far one (8 x 4 = 32) gets what is left */
    clear();memset(&c,0,sizeof c);sprites[0]=one(64,0,0,16,1);sprites[1]=one(32,0,0,16,0);
    AW_EfxDraw(&table,sprites,2,&v,128+8,&c);
    assert(sprites[1].thin==0 && sprites[0].thin==2 && c.thinned==1 && c.over==0);
    clear();memset(&c,0,sizeof c);sprites[0]=one(64,0,0,16,1);sprites[1]=one(32,0,0,16,0);
    AW_EfxDraw(&table,sprites,2,&v,128,&c);
    assert(sprites[1].thin==0 && sprites[0].thin==-1 && c.over==1 && count_value(51)==0 && count_value(50)==64);
    /* the default budget, and the counts add up over calls */
    clear();memset(&c,0,sizeof c);sprites[0]=one(32,0,0,16,0);
    AW_EfxDraw(&table,sprites,1,&v,0,&c);AW_EfxDraw(&table,sprites,1,&v,0,&c);
    assert(c.sprites==2 && c.drawn==2 && c.pixels==128);
    assert(AW_EfxDraw(NULL,sprites,1,&v,0,NULL)==0 && AW_EfxDraw(&table,sprites,0,&v,0,NULL)==0);
}

/* EFFECT-ACTIVATORS-DRAWN-72 step 3: one rule per kind (AW_EfxDrawKinds). Six plumes filling the view, the case DemoWind
 * measured at close range (s6: spray at 96 units, 5 of 6 left out; mist and spray at 24 units, nothing drawn): the old
 * rule draws the nearest and leaves the rest out; the new one draws all six of the kind within the same budget. */
static void kinds_rule(void)
{
    aw_efx_view_t v;aw_efx_count_t c;int i;unsigned long w,budget[AW_EFX_KINDS];
    static const float at[3]={40,5,-6};
    /* the emitters carry their design's kind */
    assert(AW_EfxEmit(&table,0,at,NULL,1.0f,0,0,sprites,AW_EFX_SPRITES_MAX)==1 && sprites[0].kind==AW_EFX_MIST);
    assert(AW_EfxEmit(&table,1,at,NULL,1.0f,0.5,0,sprites,AW_EFX_SPRITES_MAX)==3 && sprites[2].kind==AW_EFX_SMOKE);
    assert(AW_EfxEmit(&table,2,at,NULL,1.0f,7.25,3,sprites,AW_EFX_SPRITES_MAX)>0 && sprites[0].kind==AW_EFX_BUBBLES);
    for(i=0;i<AW_EFX_KINDS;i++)budget[i]=W*H;
    /* six plumes, each over the whole 64 x 48 view (3,072 px), the budget one view: the old rule, one drawn */
    clear();view(&v,0);memset(&c,0,sizeof c);
    for(i=0;i<6;i++){sprites[i]=one((float)(9+i),0,0,(float)(4*(9+i)),1);sprites[i].kind=AW_EFX_MIST;}
    AW_EfxDraw(&table,sprites,6,&v,W*H,&c);
    assert(c.drawn==1 && c.over==5);
    /* the new rule: all six drawn, thinned, within the budget */
    clear();memset(&c,0,sizeof c);
    for(i=0;i<6;i++){sprites[i]=one((float)(9+i),0,0,(float)(4*(9+i)),1);sprites[i].kind=AW_EFX_MIST;}
    w=AW_EfxDrawKinds(&table,sprites,6,&v,budget,W*H,&c);
    assert(c.drawn==6 && c.over==0 && c.hidden==0 && c.thinned==6 && c.visited<=W*H && w==c.pixels);
    for(i=0;i<6;i++)assert(sprites[i].area==W*H && (sprites[i].thin==2 || sprites[i].thin==3));
    assert(sprites[0].thin==3);                                       /* the nearest among equals the thinnest */
    /* the screen doors: one view-filling sprite at a sixteenth, a thirty-second, a sixty-fourth; past that left out */
    {static const unsigned long budgets[4]={W*H/16,W*H/32,W*H/64,W*H/64-1};static const int levels[4]={4,5,6,-1};
     int b;
     for(b=0;b<4;b++){
         clear();memset(&c,0,sizeof c);budget[0]=budgets[b];
         sprites[0]=one(10,0,0,40,1);sprites[0].kind=AW_EFX_MIST;
         AW_EfxDrawKinds(&table,sprites,1,&v,budget,0,&c);
         assert(sprites[0].thin==levels[b]);
         assert(levels[b]<0?c.over==1 && lit()==0:c.visited==budgets[b] && count_value(51)==(int)budgets[b]);
     }
     budget[0]=W*H;}
    /* an eighth: every other row, every fourth pixel, each kept row's start staggered by two */
    clear();memset(&c,0,sizeof c);budget[0]=W*H/8;
    sprites[0]=one(10,0,0,40,1);sprites[0].kind=AW_EFX_MIST;
    AW_EfxDrawKinds(&table,sprites,1,&v,budget,0,&c);
    assert(sprites[0].thin==3 && c.visited==W*H/8);
    assert(pixels[0]==51 && pixels[2]==10 && pixels[4]==51 && pixels[W]==10 && pixels[2*W]==10 && pixels[2*W+2]==51);
    budget[0]=W*H;
    /* two kinds in view: each its own budget; past the frame's budget both cut in proportion */
    clear();memset(&c,0,sizeof c);
    sprites[0]=one(10,0,0,40,1);sprites[0].kind=AW_EFX_MIST;sprites[1]=one(11,0,0,44,1);sprites[1].kind=AW_EFX_SMOKE;
    AW_EfxDrawKinds(&table,sprites,2,&v,budget,2*W*H,&c);
    assert(sprites[0].thin==0 && sprites[1].thin==0 && c.over==0);
    clear();memset(&c,0,sizeof c);
    sprites[0]=one(10,0,0,40,1);sprites[0].kind=AW_EFX_MIST;sprites[1]=one(11,0,0,44,1);sprites[1].kind=AW_EFX_SMOKE;
    AW_EfxDrawKinds(&table,sprites,2,&v,budget,W*H,&c);
    assert(sprites[0].thin==1 && sprites[1].thin==1 && c.visited==W*H);
    clear();memset(&c,0,sizeof c);budget[AW_EFX_SMOKE-1]=W*H/4;
    sprites[0]=one(10,0,0,40,1);sprites[0].kind=AW_EFX_MIST;sprites[1]=one(11,0,0,44,1);sprites[1].kind=AW_EFX_SMOKE;
    AW_EfxDrawKinds(&table,sprites,2,&v,budget,0,&c);
    assert(sprites[0].thin==0 && sprites[1].thin==2);
    /* the default budgets: a small sprite of each kind drawn whole; a sprite without a kind left out */
    clear();memset(&c,0,sizeof c);
    sprites[0]=one(32,0,0,16,1);sprites[0].kind=AW_EFX_BUBBLES;sprites[1]=one(32,0,0,16,1);
    AW_EfxDrawKinds(&table,sprites,2,&v,NULL,0,&c);
    assert(sprites[0].thin==0 && c.drawn==1 && c.over==1 && c.visited==128);
    assert(AW_EfxDrawKinds(NULL,sprites,1,&v,NULL,0,NULL)==0 && AW_EfxDrawKinds(&table,sprites,0,&v,NULL,0,NULL)==0);
    /* a whole emitter of each kind, the game's way */
    for(i=0;i<3;i++){
        static const float near[3]={40,0,-4};int n;
        clear();memset(&c,0,sizeof c);
        n=AW_EfxEmit(&table,i,near,NULL,1.0f,1.25,2,sprites,AW_EFX_SPRITES_MAX);
        assert(AW_EfxDrawKinds(&table,sprites,n,&v,NULL,0,&c)>0 && c.over==0 && c.visited<=AW_EFX_PIXELS);
    }
}

/* SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72 (v0.0.72): the smoke's and the steam's puffs see-through. A sprite with a table
 * writes, where its frame has a texel, the table's entry for the colour behind it; a hole, a pixel behind a nearer
 * surface and a pixel the screen door skips stay untouched; the night's remap is not applied over it (the colour behind
 * is the scene, already shaded). A puff covers two thirds in the first half of its life and a third in the second, a
 * faint one (steam) a third all its life. The smoke's own sprite (world/smoke.spr) is read as the effect kinds' frames.
 * Before, every texel was drawn in its own colour: each check here fails on the old code. */
static void see_through(void)
{
    aw_efx_view_t v;aw_efx_count_t c;aw_efx_table_t t;unsigned char see[256],night[256];int i,n;const char *why=NULL;
    static const float at[3]={40,5,-6};
    for(i=0;i<256;i++)see[i]=(unsigned char)(255-i);            /* the colour behind, mirrored: 10 -> 245, 20 -> 235 */
    /* the plume's frame 0 (its left half holes) at 32 units: its 64 texels tint the 10 behind; the holes stay */
    clear();view(&v,1);memset(&c,0,sizeof c);
    sprites[0]=one(32,0,0,16,0);sprites[0].blend=see;
    assert(AW_EfxDraw(&table,sprites,1,&v,AW_EFX_PIXELS,&c)==64 && count_value(245)==64 && lit()==64);
    assert(pixels[24*W+36]==245 && pixels[24*W+27]==10);
    assert(c.visited==128 && c.pixels==64 && c.drawn==1);       /* the same pixels visited as an opaque sprite */
    /* the colour behind decides, pixel by pixel */
    clear();for(i=0;i<W;i++)pixels[26*W+i]=20;
    sprites[0]=one(32,0,0,16,0);sprites[0].blend=see;
    AW_EfxDraw(&table,sprites,1,&v,AW_EFX_PIXELS,NULL);
    assert(pixels[26*W+36]==235 && pixels[25*W+36]==245 && pixels[26*W+27]==20);
    /* behind a nearer surface: untouched */
    clear();for(i=0;i<W*H;i++)depths[i]=2000;
    sprites[0]=one(32,0,0,16,0);sprites[0].blend=see;
    assert(AW_EfxDraw(&table,sprites,1,&v,AW_EFX_PIXELS,NULL)==0 && lit()==0);
    /* the night's remap: the texel's colour is not drawn, so it is not remapped */
    for(i=0;i<256;i++)night[i]=(unsigned char)(i==245?99:i==51?98:i);
    clear();view(&v,0);v.night=night;sprites[0]=one(32,0,0,16,0);sprites[0].blend=see;
    AW_EfxDraw(&table,sprites,1,&v,AW_EFX_PIXELS,NULL);
    assert(count_value(245)==64 && count_value(99)==0);
    /* the screen door: thinned to a checker, half the texels' places tinted, the rest untouched */
    clear();view(&v,0);memset(&c,0,sizeof c);sprites[0]=one(32,0,0,16,1);sprites[0].blend=see;
    assert(AW_EfxDraw(&table,sprites,1,&v,64,&c)==64 && c.thinned==1 && count_value(245)==64 && lit()==64);
    /* by the kinds' rule the same */
    clear();memset(&c,0,sizeof c);sprites[0]=one(32,0,0,16,1);sprites[0].kind=AW_EFX_SMOKE;sprites[0].blend=see;
    AW_EfxDrawKinds(&table,sprites,1,&v,NULL,0,&c);
    assert(c.pixels==128 && count_value(245)==128);
    /* a farther opaque sprite seen through a nearer see-through one: the nearer tints what the farther drew */
    clear();sprites[0]=one(32,0,0,16,1);sprites[0].blend=see;sprites[1]=one(64,0,0,64,1);     /* 16 x 8, 32 x 16 */
    AW_EfxDraw(&table,sprites,2,&v,AW_EFX_PIXELS,NULL);
    assert(pixels[24*W+32]==255-51 && pixels[24*W+20]==51 && pixels[17*W+32]==51 && pixels[10*W+32]==10);
    /* the emitters set no table: every sprite drawn in its own colour unless its caller gives one */
    for(i=0;i<3;i++){
        int k;
        n=AW_EfxEmit(&table,i,at,NULL,1.0f,1.25,2,sprites,AW_EFX_SPRITES_MAX);
        for(k=0;k<n;k++){assert(sprites[k].blend==NULL);sprites[k].blend=see;}
        n=AW_EfxEmit(&table,i,at,NULL,1.0f,1.25,2,sprites,AW_EFX_SPRITES_MAX);
        for(k=0;k<n;k++)assert(sprites[k].blend==NULL);
    }
    /* the level */
    assert(AW_EFX_SEE_66==171 && AW_EFX_SEE_33==85);
    assert(AW_EfxPuffLevel(0,4,0)==AW_EFX_SEE_66 && AW_EfxPuffLevel(1,4,0)==AW_EFX_SEE_66);
    assert(AW_EfxPuffLevel(2,4,0)==AW_EFX_SEE_33 && AW_EfxPuffLevel(3,4,0)==AW_EFX_SEE_33);
    assert(AW_EfxPuffLevel(0,4,1)==AW_EFX_SEE_33 && AW_EfxPuffLevel(1,4,1)==AW_EFX_SEE_33);
    assert(AW_EfxPuffLevel(2,5,0)==AW_EFX_SEE_66 && AW_EfxPuffLevel(3,5,0)==AW_EFX_SEE_33);
    /* the frames alone: the effect kinds' sprite read whole, no design */
    memset(&t,0,sizeof t);
    assert(AW_EfxFrames(spr,spr_size,&t,&why) && why==NULL && t.frames==7 && t.designs==0);
    assert(t.frame[0].width==8 && t.frame[0].pixels==spr+AW_EFX_IDSP_HEAD+AW_EFX_IDSP_FRAME);
    assert(t.frame[6].width==2 && t.frame[6].pixels[3]==70 && t.frame[5].pixels[15]==63);
    /* refused, its frames none: every way the sprite can be wrong */
    assert(!AW_EfxFrames(spr,spr_size,NULL,&why) && why!=NULL);
    t.frames=5;assert(!AW_EfxFrames(NULL,0,&t,&why) && t.frames==0 && why!=NULL);
    fresh();work_spr[0]='X';t.frames=5;assert(!AW_EfxFrames(work_spr,spr_size,&t,NULL) && t.frames==0);
    fresh();put32(work_spr+4,2);assert(!AW_EfxFrames(work_spr,spr_size,&t,NULL));            /* another version */
    fresh();put32(work_spr+24,0);assert(!AW_EfxFrames(work_spr,spr_size,&t,NULL));           /* no frame */
    fresh();put32(work_spr+24,AW_EFX_FRAMES_MAX+1);assert(!AW_EfxFrames(work_spr,spr_size,&t,NULL));
    fresh();put32(work_spr+24,8);assert(!AW_EfxFrames(work_spr,spr_size,&t,NULL));           /* past the bytes */
    fresh();put32(work_spr+AW_EFX_IDSP_HEAD,1);assert(!AW_EfxFrames(work_spr,spr_size,&t,NULL));  /* a group */
    fresh();put32(work_spr+AW_EFX_IDSP_HEAD+16,AW_EFX_SIDE_MAX+1);assert(!AW_EfxFrames(work_spr,spr_size,&t,NULL));
    fresh();assert(!AW_EfxFrames(work_spr,spr_size-1,&t,NULL));                               /* the last frame cut */
    fresh();assert(!AW_EfxFrames(work_spr,spr_size+1,&t,NULL));                               /* a trailing byte */
    fresh();assert(!AW_EfxFrames(work_spr,AW_EFX_BYTES_MAX+1,&t,NULL));                      /* past the bytes kept */
    fresh();put32(work_spr+24,6);                                                              /* fewer, whole */
    assert(AW_EfxFrames(work_spr,spr_size-(AW_EFX_IDSP_FRAME+4),&t,NULL) && t.frames==6);
}

static void a_whole_emitter_drawn(void)
{
    /* every kind of the table emitted and drawn as DemoWind and the game do it: something on the view, within bounds */
    aw_efx_view_t v;aw_efx_count_t c;int d,n;float at[3]={40,0,-4};
    for(d=0;d<3;d++){
        clear();view(&v,0);memset(&c,0,sizeof c);
        n=AW_EfxEmit(&table,d,at,NULL,1.0f,1.25,2,sprites,AW_EFX_SPRITES_MAX);
        assert(n>0);
        assert(AW_EfxDraw(&table,sprites,n,&v,AW_EFX_PIXELS,&c)>0 && lit()>0);
        assert(c.visited<=AW_EFX_PIXELS && c.over==0);
    }
}

/* OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72 (v0.0.72): the table's version 2, its design rows 40 bytes, the rising look's
 * motion in bytes 32 to 39 (aw_efx.h). A version 1 table (32-byte rows) is still read, and a version 2 table whose
 * tails are 0 reads and emits exactly as it does: every design, the same sprites at every clock and seed, turned or
 * not (DemoWind's looks and every kind's own design unchanged). A design that moves: born in its start box turned by
 * the placement, thrown at its speed (each particle its share of the spread faster or slower) within its cone, pulled,
 * shrinking over its fade, never drawn back below its birth height, at most AW_EFX_RISING_MAX of one emitter. Fails on
 * the old code: there was no version 2, no motion and no AW_EfxEmitTurned. */
static unsigned char v1_dat[AW_EFX_HEAD+3*AW_EFX_DESIGN_V1];
static aw_efx_table_t moved;
static const double move_clocks[]={0,0.016,0.5,1,1.7,9.99,123.456,4000.25,86399.9};
#define MOVE_CLOCKS ((int)(sizeof move_clocks/sizeof move_clocks[0]))
#define MOVE_SEEDS 24
static int move_throw;           /* byte 39 of the next moving design (AW_EFX_RING) */
/* design 2 made a moving one: COUNT particles of width 8, RISE over LIFE_MS straight up, the motion bytes */
static void moving(int count,unsigned rise,unsigned life_ms,int box_x,int box_y,int pull,int cone,int spread,int fade)
{
    unsigned char *r=work_dat+AW_EFX_HEAD+2*AW_EFX_DESIGN;
    fresh();
    design_row(r,AW_EFX_BUBBLES,AW_EFX_RISING,6,1,0,count,8,0,rise,life_ms,0,127);
    r[29]=1;r[32]=(unsigned char)box_x;r[33]=(unsigned char)box_y;put16(r+34,(unsigned long)(pull&65535));
    r[36]=(unsigned char)cone;r[37]=(unsigned char)spread;r[38]=(unsigned char)fade;r[39]=(unsigned char)move_throw;
    assert(AW_EfxParse(work_dat,dat_size,work_spr,spr_size,&moved,NULL));
}
static void version_two_rules(void)
{
    static const float at[3]={40,5,-6},quarter[2]={0,1};
    static aw_efx_sprite_t one_way[AW_EFX_SPRITES_MAX],other[AW_EFX_SPRITES_MAX];
    aw_efx_table_t v1,v2;const aw_efx_design_t *d;
    int k,c,seed,n,m,i,j,skipped=0,turned;float t,z,ez,dx,dy,lo=1e9f,hi=0,side=0,across=0;
    build();
    /* the same table written as version 1: each row's first 32 bytes */
    memcpy(v1_dat,dat,AW_EFX_HEAD);put16(v1_dat+4,1);
    for(k=0;k<3;k++)memcpy(v1_dat+AW_EFX_HEAD+k*AW_EFX_DESIGN_V1,dat+AW_EFX_HEAD+k*AW_EFX_DESIGN,AW_EFX_DESIGN_V1);
    assert(AW_EfxParse(dat,dat_size,spr,spr_size,&v2,NULL) && AW_EfxParse(v1_dat,sizeof v1_dat,spr,spr_size,&v1,NULL));
    assert(v1.designs==3 && v1.frames==v2.frames && !memcmp(v1.design,v2.design,sizeof v1.design));
    for(k=0;k<3;k++)assert(!v2.design[k].moves && v2.design[k].shown==v2.design[k].life);
    for(k=0;k<3;k++)for(c=0;c<MOVE_CLOCKS;c++)for(seed=0;seed<MOVE_SEEDS;seed++){
        memset(one_way,0,sizeof one_way);memset(other,0,sizeof other);
        n=AW_EfxEmit(&v1,k,at,NULL,1.5f,move_clocks[c],seed,one_way,AW_EFX_SPRITES_MAX);
        m=AW_EfxEmitTurned(&v2,k,at,NULL,quarter,1.5f,move_clocks[c],seed,other,AW_EFX_SPRITES_MAX);
        assert(n==m && !memcmp(one_way,other,sizeof one_way));
    }
    /* refused: a version past 2; a version 1 table of version 2's size, and the other way round */
    fresh();put16(work_dat+4,3);assert(!parse_work(dat_size,spr_size));
    fresh();put16(work_dat+4,1);assert(!parse_work(dat_size,spr_size));
    put16(v1_dat+4,AW_EFX_VERSION);assert(!AW_EfxParse(v1_dat,sizeof v1_dat,spr,spr_size,&v1,NULL));put16(v1_dat+4,1);
    /* motion bytes on a look that is not rising (the smoke's puffs): not read, the puffs as before */
    fresh();work_dat[AW_EFX_HEAD+AW_EFX_DESIGN+32]=10;work_dat[AW_EFX_HEAD+AW_EFX_DESIGN+38]=200;
    assert(AW_EfxParse(work_dat,dat_size,work_spr,spr_size,&moved,NULL) && !moved.design[1].moves);
    assert(!memcmp(&moved.design[1],&v2.design[1],sizeof moved.design[1]));

    /* the mire's kind: a box of 40 x 20 units, thrown up at 75 a second (each 12.5 % faster or slower), pulled down at
     * 144: back at its birth height after 2 x 75 / 144 s, its shown life; 40 asked, AW_EFX_RISING_MAX at most */
    moving(40,150,2000,10,5,-144,0,32,0);d=&moved.design[2];
    assert(d->moves && d->box[0]==40 && d->box[1]==20 && d->pull==-144 && d->cone==0 && d->fade==0);
    assert(absf(d->spread-32/255.0f)<1e-6f && absf(d->speed-75)<1e-4f && absf(d->shown-150/144.0f)<1e-4f);
    for(turned=0;turned<2;turned++)for(c=0;c<MOVE_CLOCKS;c++)for(seed=0;seed<MOVE_SEEDS;seed++){
        n=AW_EfxEmitTurned(&moved,2,at,NULL,turned?quarter:NULL,1.0f,move_clocks[c],seed,sprites,AW_EFX_SPRITES_MAX);
        assert(n>0 && n<=AW_EFX_RISING_MAX);
        skipped+=n<AW_EFX_RISING_MAX;
        for(i=0;i<n;i++){
            z=sprites[i].org[2]-at[2];dx=absf(sprites[i].org[0]-at[0]);dy=absf(sprites[i].org[1]-at[1]);
            /* never under its birth height, never over the fastest one's top */
            assert(z>=0 && z<=75*(1+32/255.0f)*75*(1+32/255.0f)/(2*144)*0.25f+1e-3f);
            assert(sprites[i].width==8*0.25f && sprites[i].frame==6 && sprites[i].kind==AW_EFX_BUBBLES);
            /* within its box: the long side along x, turned a quarter along y */
            if(turned){assert(dx<=10*0.25f+1e-4f && dy<=20*0.25f+1e-4f);if(dy>side)side=dy;}
            else{assert(dx<=20*0.25f+1e-4f && dy<=10*0.25f+1e-4f);if(dx>across)across=dx;}
        }
    }
    assert(skipped>0 && side>2.5f && across>2.5f);       /* the slower ones fall back under before their cycle ends */
    /* thrown against the pull, exactly: speed x t + pull x t x t / 2, not drawn once back under */
    moving(16,150,2000,0,0,-144,0,0,0);d=&moved.design[2];skipped=0;
    for(c=0;c<MOVE_CLOCKS;c++)for(seed=0;seed<MOVE_SEEDS;seed++){
        n=AW_EfxEmit(&moved,2,at,NULL,1.0f,move_clocks[c],seed,sprites,AW_EFX_SPRITES_MAX);
        for(i=j=0;i<AW_EFX_RISING_MAX;i++){
            t=AW_EfxPuffAge(move_clocks[c],d->shown,i,16,seed)*d->shown;
            ez=75.0f*t+0.5f*d->pull*t*t;
            if(ez<0){skipped++;continue;}
            assert(j<n && sprites[j].org[0]==at[0] && sprites[j].org[1]==at[1]);
            assert(absf(sprites[j].org[2]-(at[2]+ez*0.25f))<1e-3f);
            j++;
        }
        assert(j==n);
    }
    /* with the pull: never back, shown its whole life; scaled by the placement */
    moving(16,150,2000,0,0,50,0,0,0);d=&moved.design[2];
    assert(d->shown==d->life && d->life==2.0f);
    for(c=0;c<MOVE_CLOCKS;c++)for(seed=0;seed<MOVE_SEEDS;seed++){
        n=AW_EfxEmit(&moved,2,at,NULL,2.0f,move_clocks[c],seed,sprites,AW_EFX_SPRITES_MAX);
        assert(n==16);
        for(i=0;i<n;i++){
            t=AW_EfxPuffAge(move_clocks[c],2.0f,i,16,seed)*2.0f;
            assert(absf(sprites[i].org[2]-(at[2]+(75*t+25*t*t)*0.25f*2))<1e-3f && sprites[i].width==8*0.25f*2);
        }
    }
    /* the fade over its whole life (the ritual parts'): its width (life - t) / life of its size */
    moving(16,150,2000,0,0,0,0,0,255);
    for(c=0;c<MOVE_CLOCKS;c++)for(seed=0;seed<MOVE_SEEDS;seed++){
        n=AW_EfxEmit(&moved,2,at,NULL,1.0f,move_clocks[c],seed,sprites,AW_EFX_SPRITES_MAX);
        assert(n==16);
        for(i=0;i<n;i++){
            t=AW_EfxPuffAge(move_clocks[c],2.0f,i,16,seed)*2.0f;
            assert(absf(sprites[i].width-8*0.25f*(2-t)/2)<1e-4f && absf(sprites[i].org[2]-(at[2]+75*t*0.25f))<1e-3f);
        }
    }
    /* the spread: each particle its own speed, the design's give or take half (60 to 180 in the ritual parts') */
    moving(16,150,2000,0,0,0,0,128,0);
    for(c=0;c<MOVE_CLOCKS;c++)for(seed=0;seed<MOVE_SEEDS;seed++){
        n=AW_EfxEmit(&moved,2,at,NULL,1.0f,move_clocks[c],seed,sprites,AW_EFX_SPRITES_MAX);
        assert(n==16);
        for(i=0;i<n;i++){
            t=AW_EfxPuffAge(move_clocks[c],2.0f,i,16,seed)*2.0f;
            if(t<0.05f)continue;
            z=(sprites[i].org[2]-at[2])/(t*0.25f);
            assert(z>=75*(1-128/255.0f)-0.05f && z<=75*(1+128/255.0f)+0.05f);
            if(z<lo)lo=z;
            if(z>hi)hi=z;
        }
    }
    assert(lo<50 && hi>100);
    /* the cone: across the throw at most its sine of the speed, some of them off the vertical */
    moving(16,150,2000,0,0,0,64,0,0);side=0;
    for(c=0;c<MOVE_CLOCKS;c++)for(seed=0;seed<MOVE_SEEDS;seed++){
        n=AW_EfxEmit(&moved,2,at,NULL,1.0f,move_clocks[c],seed,sprites,AW_EFX_SPRITES_MAX);
        assert(n==16);
        for(i=0;i<n;i++){
            t=AW_EfxPuffAge(move_clocks[c],2.0f,i,16,seed)*2.0f;
            if(t<0.05f)continue;
            dx=(sprites[i].org[0]-at[0])/(t*0.25f);dy=(sprites[i].org[1]-at[1])/(t*0.25f);
            z=dx*dx+dy*dy;
            assert(z<=75*64/255.0f*75*64/255.0f*1.001f+1e-3f);
            if(z>side)side=z;
        }
    }
    assert(side>100);
    /* the ring (the Sotha Sil sparks', thrown all round 30 degrees off their axis): every particle across the throw at
     * the cone exactly (146 / 255, the tangent of 29.8 degrees), all round: every quarter, and the ways between the
     * eighths (sixteen ways, so a ring of 16 is not 8 spokes); the ring bit alone moves nothing, and is not read on a
     * design that does not move */
    {
        float ring=75*146/255.0f,r2,e2;int quarters=0,between=0;
        move_throw=AW_EFX_RING;moving(16,150,2000,0,0,0,146,0,0);move_throw=0;
        assert(moved.design[2].moves && moved.design[2].ring);
        for(c=0;c<MOVE_CLOCKS;c++)for(seed=0;seed<MOVE_SEEDS;seed++){
            n=AW_EfxEmit(&moved,2,at,NULL,1.0f,move_clocks[c],seed,sprites,AW_EFX_SPRITES_MAX);
            assert(n==16);
            for(i=0;i<n;i++){
                t=AW_EfxPuffAge(move_clocks[c],2.0f,i,16,seed)*2.0f;
                if(t<0.05f)continue;
                dx=(sprites[i].org[0]-at[0])/(t*0.25f);dy=(sprites[i].org[1]-at[1])/(t*0.25f);
                r2=dx*dx+dy*dy;e2=ring*ring;
                assert(absf(r2-e2)<=2e-3f*e2 && absf(sprites[i].org[2]-(at[2]+75*t*0.25f))<1e-3f);
                quarters|=(dx>0?1:2)<<(dy>0?0:2);
                if(dy*dy>0.09f*e2 && dy*dy<0.2f*e2)between=1;     /* sin^2 22.5 = 0.146: not an eighth */
            }
        }
        assert(quarters==15 && between);
        move_throw=AW_EFX_RING;moving(16,150,2000,0,0,0,0,0,0);move_throw=0;
        assert(!moved.design[2].moves && !moved.design[2].ring);
        fresh();work_dat[AW_EFX_HEAD+2*AW_EFX_DESIGN+39]=AW_EFX_RING;
        assert(AW_EfxParse(work_dat,dat_size,work_spr,spr_size,&moved,NULL) && !moved.design[2].ring);
        assert(!memcmp(&moved.design[2],&v2.design[2],sizeof moved.design[2]));
    }
    /* the lava sparks (x/ex_lavaspark03.nif: thrown all round 72 degrees off straight down at 33.5 a second, pulled UP
     * at 54 by a wind, life 0.533 s): a WIDE ring, byte 36 the angle (204 steps of a quarter turn / 255: 72 degrees),
     * the rise the whole speed x life (18); every particle across at the sine of its speed, down at the cosine, and
     * drawn its whole life, also once risen back above its birth height after 2 x 10.4 / 54 = 0.39 s: a throw down
     * pulled up is under no mud (the cull of before, of any throw against its pull, left out every spark past then).
     * The WIDE bit is not read on a design that does not move. */
    {
        float sp=18/0.533f,ring=sp*0.9510565f,r2,e2,ez;int above=0,late=0;
        move_throw=AW_EFX_RING|AW_EFX_WIDE;moving(16,18,533,0,0,54,204,0,0);move_throw=0;
        work_dat[AW_EFX_HEAD+2*AW_EFX_DESIGN+28]=(unsigned char)(signed char)-127;     /* straight down */
        assert(AW_EfxParse(work_dat,dat_size,work_spr,spr_size,&moved,NULL));
        d=&moved.design[2];
        assert(d->moves && d->ring && d->pull==54 && d->dir[2]==-1.0f && d->shown==d->life);
        assert(absf(d->cone-0.9510565f)<1e-5f && absf(d->along-0.3090170f)<1e-5f);
        for(c=0;c<MOVE_CLOCKS;c++)for(seed=0;seed<MOVE_SEEDS;seed++){
            n=AW_EfxEmit(&moved,2,at,NULL,1.0f,move_clocks[c],seed,sprites,AW_EFX_SPRITES_MAX);
            assert(n==16);
            for(i=0;i<n;i++){
                t=AW_EfxPuffAge(move_clocks[c],d->shown,i,16,seed)*d->shown;
                if(t<0.02f)continue;
                dx=(sprites[i].org[0]-at[0])/(t*0.25f);dy=(sprites[i].org[1]-at[1])/(t*0.25f);
                r2=dx*dx+dy*dy;e2=ring*ring;
                assert(absf(r2-e2)<=2e-3f*e2);
                ez=-sp*0.3090170f*t+0.5f*54*t*t;
                assert(absf(sprites[i].org[2]-(at[2]+ez*0.25f))<1e-3f);
                above+=sprites[i].org[2]>at[2];
                late+=t>0.45f;
            }
        }
        assert(above>0 && late>0);
        /* the 88 degrees of x/ex_lavaspark01.nif, 249 steps (87.88 degrees): the sine and cosine within the series'
         * 4e-6 */
        move_throw=AW_EFX_RING|AW_EFX_WIDE;moving(16,26,600,0,0,61,249,0,0);move_throw=0;
        assert(absf(moved.design[2].cone-0.9993171f)<1e-5f && absf(moved.design[2].along-0.0369515f)<1e-5f);
        fresh();work_dat[AW_EFX_HEAD+2*AW_EFX_DESIGN+39]=AW_EFX_WIDE;
        assert(AW_EfxParse(work_dat,dat_size,work_spr,spr_size,&moved,NULL));
        assert(!memcmp(&moved.design[2],&v2.design[2],sizeof moved.design[2]));
    }
}

int main(void)
{
    table_rules();
    variant_rules();
    puff_rules();
    plume_and_rising_rules();
    drawing();
    kinds_rule();
    see_through();
    a_whole_emitter_drawn();
    version_two_rules();
    printf("aga_efx_test: ok\n");
    return 0;
}
