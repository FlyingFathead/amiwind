/* SPDX-License-Identifier: GPL-2.0-or-later
 * BLIGHT-WIND-SPRITES-68 (v0.0.70): the storm sprites (aw_stormfx_rules.c, aw_stormfx_draw.c). In an ash storm, a blight
 * storm and a blizzard small sprites fly almost horizontally along the storm's wind round the view, red-brown in a
 * blight storm, grey-brown in an ash storm, white and blue in a blizzard, at most the count and the pixels the budget
 * gives. None of this existed before: every check here fails on the old code (no motes, nothing drawn). */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_weather.h"
#include "aw_stormfx.h"

#define W 64
#define H 48
static unsigned char pixels[W*H];static short depths[W*H];
static unsigned char t66[256],t33[256],night[256];
static aw_stormfx_t storm;
static float absf(float x){return x<0?-x:x;}

static void view(aw_stormfx_view_t *v)
{
    memset(v,0,sizeof *v);
    v->buffer=pixels;v->rowbytes=W;v->zbuffer=depths;v->zwidth=W;
    v->left=0;v->top=0;v->right=W-1;v->bottom=H-1;
    v->forward[0]=1;v->right_axis[1]=-32;v->up_axis[2]=32;   /* looking along +x; the screen's right is -y */
    v->xcenter=32;v->ycenter=24;v->scale=32;
    v->pix_shift=8;v->pix_min=1;v->pix_max=4;                  /* 128 / distance pixels, 1 .. 4 */
}
static void clear(void){memset(pixels,10,sizeof pixels);memset(depths,0,sizeof depths);}
static int lit(void){int i,n=0;for(i=0;i<W*H;i++)n+=pixels[i]!=10;return n;}
static int count_value(unsigned char c){int i,n=0;for(i=0;i<W*H;i++)n+=pixels[i]==c;return n;}
static void one(float x,float y,float z,float vy,int shade,int big)
{
    memset(&storm,0,sizeof storm);storm.kind=AW_STORMFX_ASH;storm.alive=1;
    storm.mote[0].org[0]=x;storm.mote[0].org[1]=y;storm.mote[0].org[2]=z;storm.mote[0].vel[1]=vy;
    storm.mote[0].shade=(unsigned char)shade;storm.mote[0].big=(unsigned char)big;
}

static void rules(void)
{
    int rgb[3],rgb2[3],i,k,look;
    /* which storms: the ash of an ash storm and of a blight storm, a blizzard; not rain, snow or nothing */
    assert(AW_StormFxKind(AW_PRECIP_ASH,AW_WEATHER_ASH)==AW_STORMFX_ASH);
    assert(AW_StormFxKind(AW_PRECIP_ASH,AW_WEATHER_BLIGHT)==AW_STORMFX_BLIGHT);
    assert(AW_StormFxKind(AW_PRECIP_BLIZZARD,AW_WEATHER_BLIZZARD)==AW_STORMFX_BLIZZARD);
    assert(AW_StormFxKind(AW_PRECIP_RAIN,AW_WEATHER_ASH)==AW_STORMFX_NONE);
    assert(AW_StormFxKind(AW_PRECIP_HEAVY_RAIN,5)==AW_STORMFX_NONE);
    assert(AW_StormFxKind(AW_PRECIP_SNOW,AW_WEATHER_SNOW)==AW_STORMFX_NONE);
    assert(AW_StormFxKind(AW_PRECIP_NONE,AW_WEATHER_CLEAR)==AW_STORMFX_NONE);
    /* the colours by storm: the blight red-brown, the ash grey-brown, the blizzard white and pale blue */
    for(i=0;i<2;i++){
        AW_StormFxColour(AW_STORMFX_BLIGHT,i,rgb);
        assert(rgb[0]>rgb[1]+40 && rgb[1]>rgb[2] && rgb[0]>=100);         /* red over green over blue: red-brown */
        AW_StormFxColour(AW_STORMFX_ASH,i,rgb2);
        assert(rgb2[0]>=rgb2[1] && rgb2[1]>=rgb2[2] && rgb2[0]-rgb2[2]<=50);   /* brown, near grey */
        assert(rgb2[0]-rgb2[1]<rgb[0]-rgb[1]);                              /* the blight's redder than the ash's */
        AW_StormFxColour(AW_STORMFX_BLIZZARD,i,rgb);
        assert(rgb[2]>=rgb[0] && rgb[2]>=rgb[1] && rgb[0]>=160);           /* white to blue */
    }
    AW_StormFxColour(AW_STORMFX_BLIZZARD,1,rgb);assert(rgb[2]-rgb[0]>=40);   /* the second shade blue */
    /* the count budget: each look's own, the asked count, never past the maximum, by the storm's strength */
    assert(AW_StormFxBudget(AW_STORMFX_STREAKS,0,16,16)==128 && AW_StormFxBudget(AW_STORMFX_DOTS,0,16,16)==160);
    assert(AW_StormFxBudget(AW_STORMFX_SPRITES,0,16,16)==48);
    assert(AW_StormFxBudget(AW_STORMFX_STREAKS,64,16,16)==64);
    assert(AW_StormFxBudget(AW_STORMFX_STREAKS,5000,16,16)==AW_STORMFX_MAX);
    assert(AW_StormFxBudget(AW_STORMFX_STREAKS,0,8,16)==64 && AW_StormFxBudget(AW_STORMFX_STREAKS,0,0,16)==0);
    assert(AW_StormFxBudget(AW_STORMFX_OFF,0,16,16)==0 && AW_StormFxBudget(AW_STORMFX_LOOKS+1,0,16,16)==0);
    for(look=1;look<=AW_STORMFX_LOOKS;look++)
        assert(AW_StormFxLookCount(look)>0 && AW_StormFxLookCount(look)<=AW_STORMFX_MAX && strcmp(AW_StormFxLookName(look),"?"));
    /* the default (v0.0.70-dev7, the maintainer's choice from the clips): each storm its own look, the sprites in ash and
     * blight storms, the streaks in blizzards; 1 .. 5 force one look in every storm, 0 none, anything else none (the
     * code before had no such setting: one look, the streaks, everywhere) */
    assert(AW_STORMFX_BY_STORM==6 && AW_STORMFX_BY_STORM>AW_STORMFX_LOOKS);
    assert(AW_StormFxStormLook(AW_STORMFX_ASH)==AW_STORMFX_SPRITES && AW_StormFxStormLook(AW_STORMFX_BLIGHT)==AW_STORMFX_SPRITES);
    assert(AW_StormFxStormLook(AW_STORMFX_BLIZZARD)==AW_STORMFX_STREAKS);
    assert(AW_StormFxStormLook(AW_STORMFX_NONE)==AW_STORMFX_OFF && AW_StormFxStormLook(AW_STORMFX_KINDS)==AW_STORMFX_OFF);
    for(k=0;k<AW_STORMFX_KINDS;k++){
        assert(AW_StormFxLookFor(AW_STORMFX_BY_STORM,k)==AW_StormFxStormLook(k));
        for(look=AW_STORMFX_OFF;look<=AW_STORMFX_LOOKS;look++)assert(AW_StormFxLookFor(look,k)==look);
        assert(AW_StormFxLookFor(-1,k)==AW_STORMFX_OFF && AW_StormFxLookFor(AW_STORMFX_BY_STORM+1,k)==AW_STORMFX_OFF);
    }
    assert(AW_StormFxLookFor(AW_STORMFX_BY_STORM,AW_STORMFX_NONE)==AW_STORMFX_OFF);
    assert(AW_StormFxBudget(AW_StormFxLookFor(AW_STORMFX_BY_STORM,AW_STORMFX_BLIGHT),0,16,16)==48);    /* the sprites' 48 */
    assert(AW_StormFxBudget(AW_StormFxLookFor(AW_STORMFX_BY_STORM,AW_STORMFX_BLIZZARD),0,16,16)==128); /* the streaks' 128 */
    assert(AW_StormFxBudget(AW_STORMFX_BY_STORM,0,16,16)==0);         /* the setting is never a look itself */
    assert(strcmp(AW_StormFxLookName(AW_STORMFX_BY_STORM),"?") && strstr(AW_StormFxLookName(AW_STORMFX_BY_STORM),"storm"));
    /* the flight: along the wind, almost horizontal (down at most 15 degrees: tan 0.268), at the original's speed */
    {static const float wind[2]={0.6f,0.8f};float vel[3],h,along,r;int kind;
     for(kind=0;kind<AW_STORMFX_KINDS;kind++)for(k=0;k<9;k++){
         r=(float)(k-4)/4;
         AW_StormFxVelocity(kind,wind,r,-r,vel);
         h=vel[0]*vel[0]+vel[1]*vel[1];along=vel[0]*wind[0]+vel[1]*wind[1];
         assert(along>0 && along*along>=0.98f*h);                       /* within about 8 degrees of the wind */
         assert(vel[2]<0 && vel[2]*vel[2]<=0.268f*0.268f*h);              /* down, nearly horizontal */
         {float speed=kind==AW_STORMFX_BLIZZARD?75.0f:93.75f;
          assert(along>=speed*0.74f && along<=speed*1.26f);}
     }}
}

static void step(void)
{
    static const float wind[2]={0.0f,-1.0f},turned[2]={1.0f,0.0f},eye[3]={0,0,0},forward[3]={1,0,0};
    float far_eye[3]={1000,-2000,50},before[3];int i,k,moved;
    memset(&storm,0,sizeof storm);storm.kind=AW_STORMFX_NONE;
    AW_StormFxStep(&storm,AW_STORMFX_BLIGHT,AW_STORMFX_STREAKS,wind,eye,forward,128,0.02f);
    assert(storm.alive==128 && storm.spawned==128 && storm.kind==AW_STORMFX_BLIGHT);
    /* the box: centred ahead of the eye, every mote in it, flying along the wind */
    assert(storm.centre[0]==AW_STORMFX_AHEAD && storm.centre[2]==AW_STORMFX_MID_Z);
    for(i=0;i<storm.alive;i++){
        aw_stormfx_mote_t *m=&storm.mote[i];
        assert(absf(m->org[0]-storm.centre[0])<=AW_STORMFX_HALF && absf(m->org[1]-storm.centre[1])<=AW_STORMFX_HALF);
        assert(absf(m->org[2]-storm.centre[2])<=AW_STORMFX_HALF_Z);
        assert(m->vel[1]<-60 && absf(m->vel[0])<0.1f*-m->vel[1] && m->vel[2]<0);
    }
    /* a step moves them by their flight; ten seconds of steps keep the count and the box (one out comes back in) */
    for(k=0;k<3;k++)before[k]=storm.mote[0].org[k];
    AW_StormFxStep(&storm,AW_STORMFX_BLIGHT,AW_STORMFX_STREAKS,wind,eye,forward,128,0.01f);
    assert(storm.wrapped || absf(storm.mote[0].org[1]-(before[1]+storm.mote[0].vel[1]*0.01f))<0.01f);
    for(i=0;i<500;i++)AW_StormFxStep(&storm,AW_STORMFX_BLIGHT,AW_STORMFX_STREAKS,wind,eye,forward,128,0.02f);
    assert(storm.alive==128 && storm.spawned==128 && storm.wrapped>=128);
    for(i=0;i<storm.alive;i++){
        aw_stormfx_mote_t *m=&storm.mote[i];
        assert(absf(m->org[0]-storm.centre[0])<=AW_STORMFX_HALF && absf(m->org[1]-storm.centre[1])<=AW_STORMFX_HALF);
        assert(absf(m->org[2]-storm.centre[2])<=AW_STORMFX_HALF_Z);
    }
    /* a weaker storm: fewer; a long frame counts a quarter of a second at most */
    AW_StormFxStep(&storm,AW_STORMFX_BLIGHT,AW_STORMFX_STREAKS,wind,eye,forward,40,0.02f);assert(storm.alive==40);
    for(k=0;k<3;k++)before[k]=storm.mote[3].org[k];
    {unsigned long w=storm.wrapped;
     AW_StormFxStep(&storm,AW_STORMFX_BLIGHT,AW_STORMFX_STREAKS,wind,eye,forward,40,10.0f);
     assert(storm.wrapped>w || absf(storm.mote[3].org[1]-(before[1]+storm.mote[3].vel[1]*0.25f))<0.01f);}
    /* the wind turns a quarter: every mote takes it at once */
    AW_StormFxStep(&storm,AW_STORMFX_BLIGHT,AW_STORMFX_STREAKS,turned,eye,forward,40,0.02f);
    for(i=0;i<storm.alive;i++)assert(storm.mote[i].vel[0]>60 && absf(storm.mote[i].vel[1])<0.1f*storm.mote[i].vel[0]);
    /* a teleport: every mote in the new box at once */
    AW_StormFxStep(&storm,AW_STORMFX_BLIGHT,AW_STORMFX_STREAKS,turned,far_eye,forward,40,0.02f);
    for(i=0;i<storm.alive;i++){
        assert(absf(storm.mote[i].org[0]-storm.centre[0])<=AW_STORMFX_HALF);
        assert(absf(storm.mote[i].org[1]-storm.centre[1])<=AW_STORMFX_HALF);
    }
    /* another storm starts afresh with its own flight: the blizzard's slower sheets */
    AW_StormFxStep(&storm,AW_STORMFX_BLIZZARD,AW_STORMFX_STREAKS,wind,eye,forward,50,0.02f);
    assert(storm.kind==AW_STORMFX_BLIZZARD && storm.alive==50);
    for(i=0;i<storm.alive;i++)assert(-storm.mote[i].vel[1]<=75*1.26f && -storm.mote[i].vel[1]>=75*0.74f);
    /* the flurry wobbles across the wind (Quake III's turbulence), the others do not */
    {aw_stormfx_t a,b;
     memset(&a,0,sizeof a);a.kind=AW_STORMFX_NONE;a.seed=7;
     AW_StormFxStep(&a,AW_STORMFX_ASH,AW_STORMFX_FLURRY,wind,eye,forward,20,0.0f);
     b=a;moved=0;
     for(i=0;i<5;i++){
         AW_StormFxStep(&a,AW_STORMFX_ASH,AW_STORMFX_FLURRY,wind,eye,forward,20,0.02f);
         AW_StormFxStep(&b,AW_STORMFX_ASH,AW_STORMFX_DOTS,wind,eye,forward,20,0.02f);
     }
     for(i=0;i<20;i++)if(absf(a.mote[i].org[0]-b.mote[i].org[0])>0.01f)moved++;
     assert(moved>=15);}
    /* no storm, or none asked: none fly */
    AW_StormFxStep(&storm,AW_STORMFX_NONE,AW_STORMFX_STREAKS,wind,eye,forward,50,0.02f);assert(storm.alive==0);
    AW_StormFxStep(&storm,AW_STORMFX_ASH,AW_STORMFX_STREAKS,wind,eye,forward,0,0.02f);assert(storm.alive==0);
    AW_StormFxStep(&storm,AW_STORMFX_ASH,AW_STORMFX_STREAKS,wind,eye,forward,999,0.02f);
    assert(storm.alive==AW_STORMFX_MAX);
}

static void draw(void)
{
    aw_stormfx_view_t v;aw_stormfx_paint_t paint;aw_stormfx_count_t c;int i,row,top,bottom,x;unsigned long px;
    for(i=0;i<256;i++){t66[i]=(unsigned char)(100+(i&15));t33[i]=(unsigned char)(140+(i&15));night[i]=(unsigned char)(i/2);}
    memset(&paint,0,sizeof paint);
    paint.solid[0]=200;paint.solid[1]=210;paint.blend66[0]=paint.blend66[1]=t66;paint.blend33[0]=paint.blend33[1]=t33;
    view(&v);
    /* dots (Quake): a solid square by the distance: 32 ahead -> 4 x 4 pixels at the view's centre */
    clear();one(32,0,0,-93.75f,0,0);memset(&c,0,sizeof c);
    px=AW_StormFxDraw(&storm,AW_STORMFX_DOTS,&v,&paint,0,&c);
    assert(px==16 && lit()==16 && count_value(200)==16 && pixels[24*W+32]==200 && c.drawn==1 && c.pixels==16);
    for(i=0;i<W*H;i++)assert(depths[i]==0);                            /* the depth is never written */
    /* the second shade's colour; at night the solid colour through the night table */
    clear();one(32,0,0,-93.75f,1,0);AW_StormFxDraw(&storm,AW_STORMFX_DOTS,&v,&paint,0,NULL);assert(count_value(210)==16);
    clear();v.night=night;AW_StormFxDraw(&storm,AW_STORMFX_DOTS,&v,&paint,0,NULL);assert(count_value(105)==16);v.night=NULL;
    /* streaks: flying to the screen's right at 93.75 a second, the streak runs back to the left along one row, solid
     * at the head, see-through behind: long and horizontal */
    clear();one(32,0,0,-93.75f,0,0);
    px=AW_StormFxDraw(&storm,AW_STORMFX_STREAKS,&v,&paint,0,NULL);
    for(row=0,top=H,bottom=-1;row<H;row++)for(x=0;x<W;x++)if(pixels[row*W+x]!=10){if(row<top)top=row;if(row>bottom)bottom=row;}
    assert(top==24 && bottom==24);                                     /* one row: horizontal */
    assert(px>=9 && px<=12 && pixels[24*W+32]==200);                   /* 9.4 units at 32 ahead: 9 to 12 pixels */
    assert(pixels[24*W+23]>=100 && pixels[24*W+23]<160 && pixels[24*W+33]==10);   /* the tail see-through, nothing ahead */
    /* trails (Quake II): the head opaque, then dots at two thirds and a third behind it */
    clear();px=AW_StormFxDraw(&storm,AW_STORMFX_TRAILS,&v,&paint,0,NULL);
    assert(count_value(200)==16 && px>16);
    {int sixty=0,thirty=0;for(i=0;i<W*H;i++){sixty+=pixels[i]>=100 && pixels[i]<116;thirty+=pixels[i]>=140 && pixels[i]<156;}
     assert(sixty>0 && thirty>0);}
    /* flurry (Quake III): a small flake a pixel, a big one round and faint (a third) */
    clear();px=AW_StormFxDraw(&storm,AW_STORMFX_FLURRY,&v,&paint,0,NULL);assert(px==1 && pixels[24*W+32]==200);
    clear();one(32,0,0,-93.75f,0,1);px=AW_StormFxDraw(&storm,AW_STORMFX_FLURRY,&v,&paint,0,NULL);
    assert(px==12);                                                    /* 4 x 4, the corners off */
    for(i=0;i<W*H;i++)assert(pixels[i]==10 || (pixels[i]>=140 && pixels[i]<156));
    paint.blend33[0]=NULL;clear();px=AW_StormFxDraw(&storm,AW_STORMFX_FLURRY,&v,&paint,0,NULL);
    assert(px==1);paint.blend33[0]=t33;                                  /* no see-through table yet: a small one */
    /* sprites (temporary entities): the picture with holes, 4 x 4 at 32 ahead, only its own codes' colours */
    clear();one(32,0,0,-93.75f,0,0);px=AW_StormFxDraw(&storm,AW_STORMFX_SPRITES,&v,&paint,0,NULL);
    assert(px>=3 && px<9);
    for(i=0;i<W*H;i++)assert(pixels[i]==10 || pixels[i]==200 || pixels[i]==210 || (pixels[i]>=100 && pixels[i]<116));
    /* hidden by a nearer surface, behind the eye, too near or off the view: nothing, counted hidden */
    clear();for(i=0;i<W*H;i++)depths[i]=0x7fff;memset(&c,0,sizeof c);
    assert(AW_StormFxDraw(&storm,AW_STORMFX_DOTS,&v,&paint,0,&c)==0 && lit()==0 && c.hidden==1);
    clear();one(-5,0,0,-93.75f,0,0);assert(AW_StormFxDraw(&storm,AW_STORMFX_STREAKS,&v,&paint,0,NULL)==0 && lit()==0);
    clear();one(4,0,0,-93.75f,0,0);assert(AW_StormFxDraw(&storm,AW_STORMFX_DOTS,&v,&paint,0,NULL)==0);
    clear();one(32,500,0,-93.75f,0,0);assert(AW_StormFxDraw(&storm,AW_STORMFX_SPRITES,&v,&paint,0,NULL)==0);
    /* at the view's edge: only its own pixels (a band round a smaller view stays untouched) */
    clear();one(32,31,12,-93.75f,0,0);v.left=4;v.top=4;v.right=W-5;v.bottom=H-5;
    AW_StormFxDraw(&storm,AW_STORMFX_STREAKS,&v,&paint,0,NULL);
    for(row=0;row<H;row++)for(x=0;x<W;x++)if(row<4 || row>H-5 || x<4 || x>W-5)assert(pixels[row*W+x]==10);
    view(&v);
    /* the pixel budget: 100 dots of 16 pixels with a budget of 40: three drawn, the other 97 left out */
    clear();one(32,0,0,-93.75f,0,0);
    for(i=1;i<100;i++)storm.mote[i]=storm.mote[0];
    storm.alive=100;memset(&c,0,sizeof c);
    px=AW_StormFxDraw(&storm,AW_STORMFX_DOTS,&v,&paint,40,&c);
    assert(px==48 && c.drawn==3 && c.over==97);
    /* no look, no paint, no buffer: nothing */
    assert(AW_StormFxDraw(&storm,AW_STORMFX_OFF,&v,&paint,0,NULL)==0);
    assert(AW_StormFxDraw(&storm,AW_STORMFX_LOOKS+1,&v,&paint,0,NULL)==0);
    assert(AW_StormFxDraw(&storm,AW_STORMFX_DOTS,&v,NULL,0,NULL)==0);
}

static void whole_storm(void)
{
    /* a storm round the view: every look draws, within the pixel budget, in a 320 x 200 view */
    static unsigned char screen[320*200];static short zb[320*200];
    static const float wind[2]={0.34f,-0.94f},eye[3]={0,0,0},forward[3]={1,0,0};
    aw_stormfx_view_t v;aw_stormfx_paint_t paint;aw_stormfx_count_t c;int look,i;unsigned long px;
    memset(&v,0,sizeof v);v.buffer=screen;v.rowbytes=320;v.zbuffer=zb;v.zwidth=320;v.right=319;v.bottom=199;
    v.forward[0]=1;v.right_axis[1]=-157;v.up_axis[2]=157;v.xcenter=160;v.ycenter=100;v.scale=157;
    v.pix_shift=7;v.pix_min=1;v.pix_max=4;
    memset(&paint,0,sizeof paint);paint.solid[0]=200;paint.solid[1]=210;
    paint.blend66[0]=paint.blend66[1]=t66;paint.blend33[0]=paint.blend33[1]=t33;
    for(look=1;look<=AW_STORMFX_LOOKS;look++){
        memset(&storm,0,sizeof storm);storm.kind=AW_STORMFX_NONE;
        for(i=0;i<30;i++)AW_StormFxStep(&storm,AW_STORMFX_ASH,look,wind,eye,forward,AW_StormFxBudget(look,0,16,16),0.04f);
        memset(screen,10,sizeof screen);memset(zb,0,sizeof zb);memset(&c,0,sizeof c);
        px=AW_StormFxDraw(&storm,look,&v,&paint,0,&c);
        printf("look %d %-30s %3d flying, %3lu drawn, %4lu pixels, %lu left out, %lu hidden\n",look,
               AW_StormFxLookName(look),storm.alive,c.drawn,px,c.over,c.hidden);
        assert(c.drawn*5>=(unsigned long)storm.alive*2);                  /* most of the box is in sight */
        assert(px>0 && px<=AW_STORMFX_PIXELS+16*16);                      /* the last mote may pass the budget */
    }
}

int main(void)
{
    rules();puts("storm sprites: the rules ok");
    step();puts("storm sprites: the box and the flight ok");
    draw();puts("storm sprites: the five looks ok");
    whole_storm();puts("storm sprites: a whole storm ok");
    return 0;
}
