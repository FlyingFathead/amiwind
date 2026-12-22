/* SPDX-License-Identifier: GPL-2.0-or-later
 * HEART-CHAMBER-FPS-NO-FOG-75: the largest side of one particle of a placed flame (aw_static_flame_pixels, saved,
 * default 64; dbg flame pixels N). Near the eye every particle of a placed flame reaches that side, and each of its
 * pixels is a step of the flame loop. The real AW_StaticFlamesDraw (aw_guard_torch.c) over an opaque flame texture
 * and an empty depth buffer: the pixels it writes are read back.
 * (a) The default: a shaped flame near the eye writes one square of 64 by 64 (its six particles in one place, no rise
 *     and no spread), an unshaped flame's three particles rows of 48, as before.
 * (b) 32: 32 for both; 8: 8; under 8 and not a number: 8 and 64; above 64: 64.
 * (c) A flame smaller on screen than the cap draws the same at 64 and at 32.
 * (d) A held light (AW_HeldFlameDraw) keeps its 64 whatever the setting.
 * Fails on the engine before: there the setting does not exist, and with it registered but not read, (b) fails. */
#include "quakedef.h"
#include "r_local.h"
#include "aw_state.h"
#include "aw_torch.h"
#include <assert.h>
#include <math.h>
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;
entity_t cl_entities[MAX_EDICTS],*cl_visedicts[MAX_VISEDICTS];int cl_numvisedicts;
int (*aw_view_torch_emitter)(vec3_t out);
int (*aw_flame_depth_limit)(void);
__attribute__((weak)) int r_campfires=1;
dlight_t cl_dlights[MAX_DLIGHTS];viddef_t vid;refdef_t r_refdef;
vec3_t vpn,vup,vright;float aliasxcenter,aliasycenter,aliasxscale,aliasyscale;
short *d_pzbuffer;unsigned int d_zwidth;aw_state_t aw_state;double host_frametime;
cvar_t r_drawentities={"r_drawentities","1",false,false,1};
char *pr_strings="";
char com_token[1024];
/* Quake's COM_Parse (common.c), enough of it: quoted strings and the brace tokens (tests/aga_window_flames_test.c) */
char *COM_Parse(char *data)
{
    int len=0,c;
    com_token[0]=0;
    if(!data)return NULL;
    for(;;){
        while((c=*data)<=' '){if(!c)return NULL;data++;}
        break;
    }
    if(c=='"'){data++;while((c=*data++)!='"' && c)com_token[len++]=(char)c;com_token[len]=0;return c?data:data-1;}
    if(c=='{' || c=='}'){com_token[0]=(char)c;com_token[1]=0;return data+1;}
    while(c>' ' && c!='{' && c!='}' && c!='"'){com_token[len++]=(char)c;c=*++data;}
    com_token[len]=0;return data;
}
int COM_FOpenFile(char *name,FILE **file){(void)name;*file=NULL;return -1;}   /* no guard registry: flames only */
int R_SkyExterior(void){return 0;}                                         /* a room */
int AW_TorchFlameCoreColor(void){return -1;}
byte AW_TorchFlameColor(byte original,int texel,float age,int core){(void)texel;(void)age;(void)core;return original;}
void AW_EmberSpawn(const vec3_t org,float spread,float rise){(void)org;(void)spread;(void)rise;}
void Con_Printf(char *fmt,...){(void)fmt;}
/* the hearth colours (shaped flames of particle 4 and more; none here) */
byte *host_basepal;int AW_UIColor(int r,int g,int b){(void)r;(void)g;(void)b;assert(!"no hearth here");return 0;}
extern cvar_t aw_static_flames,aw_static_flame_pixels;
#define W 320
#define H 200
static byte pixels[W*H],torch[716];static short depths[W*H];
/* one placed flame at depth X straight ahead: SIZE (aw_flame_size) and SHAPE (aw_flame_shape, "" for none) */
static model_t worlds[8];static char texts[8][256];static int world_count;
static void flame_map(float x,const char *size,const char *shape)
{
    char *t=texts[world_count];
    snprintf(t,sizeof texts[0],"{ \"classname\" \"worldspawn\" }{ \"classname\" \"aw_flame\" \"origin\" \"%g 0 0\" "
             "\"aw_flame_size\" \"%s\"%s%s%s }",x,size,*shape?" \"aw_flame_shape\" \"":"",shape,*shape?"\"":"");
    worlds[world_count].entities=t;cl.worldmodel=&worlds[world_count++];   /* a new world: its flames read again */
}
/* the frame drawn at the setting VALUE: the widest row of written pixels; *count the pixels written */
static int frame(float value,int held,int *count)
{
    int x,y,n,widest=0;
    aw_static_flame_pixels.value=value;
    memset(pixels,0,sizeof pixels);memset(depths,0,sizeof depths);
    if(held){float shape[4]={8,3,0,0};vec3_t at={10,0,0};AW_HeldFlameDraw(at,shape,0);}
    else AW_StaticFlamesDraw();
    *count=0;
    for(y=0;y<H;y++){
        for(n=x=0;x<W;x++)n+=pixels[y*W+x]!=0;
        *count+=n;if(n>widest)widest=n;
    }
    return widest;
}
int main(void)
{
    int i,count,near_count,far_count,far_wide;
    assert(!strcmp(aw_static_flame_pixels.name,"aw_static_flame_pixels") && aw_static_flame_pixels.archive &&
           !strcmp(aw_static_flame_pixels.string,"64"));                    /* saved, 64 by default */
    for(i=204;i<716;i+=2){torch[i]=220;torch[i+1]=255;}                     /* an opaque flame texture */
    AW_GuardTorchLoadAssets(torch);
    aw_static_flames.value=1;cl.time=1;
    vid.width=W;vid.height=H;vid.rowbytes=W;vid.buffer=pixels;
    r_refdef.vrect.x=r_refdef.vrect.y=0;r_refdef.vrect.width=W;r_refdef.vrect.height=H;
    d_pzbuffer=depths;d_zwidth=W;vpn[0]=1;vright[1]=1;vup[2]=1;
    aliasxcenter=W/2;aliasycenter=H/2;aliasxscale=aliasyscale=160;
    /* (a) a hearth-like shaped flame 10 units ahead (particle 3, no rise, no spread; its particles 134 to 192 pixels) */
    flame_map(10,"8","3 0 0");
    assert(frame(64,0,&near_count)==64 && near_count==64*64);
    /* (b) */
    assert(frame(32,0,&count)==32 && count==32*32);
    assert(frame(48,0,&count)==48 && count==48*48);
    assert(frame(8,0,&count)==8 && count==8*8);
    assert(frame(2,0,&count)==8 && frame(-5,0,&count)==8 && frame(nanf(""),0,&count)==64 && frame(200,0,&count)==64);
    assert(frame(64,0,&count)==64 && count==near_count);                     /* back to the default: as before */
    /* (a) and (b) for an unshaped flame: three rising particles, rows of 48 by default, of 32 at 32 */
    flame_map(10,"8","");
    assert(frame(64,0,&far_count)==48 && far_count>48*48);
    assert(frame(32,0,&count)==32 && count>32*32 && count<far_count);
    assert(frame(16,0,&count)==16);
    /* (c) a flame 20 units ahead with particles of 16 to 24 pixels: the same at 64 and at 32 */
    flame_map(20,"1","3 0 0");
    far_wide=frame(64,0,&far_count);assert(far_wide>=16 && far_wide<32);
    assert(frame(32,0,&count)==far_wide && count==far_count);
    /* (d) a held light keeps its own 64 */
    assert(frame(32,1,&count)==64 && count==64*64);
    printf("flame cap: a near flame's square %d pixels at 64, %d at 32; a flame of %d pixels unchanged\n",
           near_count,32*32,far_wide);
    return 0;
}
