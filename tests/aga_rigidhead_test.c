/* SPDX-License-Identifier: GPL-2.0-or-later */
/* NPC-FACE-POINTS-WOBBLE-IN-IDLE-72: the method aw_rigidhead 1 through the real alias renderer (r_alias.c: the pose
 * cache, R_AliasDrawModel, both point paths) on a skeletal model the builder wrote (tools/skeletal_actor.py
 * write_table and write_block, tests/test_rigidhead_native.py). Every draw is made twice (the second from the pose
 * cache) and both must give the same points; the points of the first are printed, one line per vertex: x y z in view
 * space (the clipped path; 0 0 0 on the unclipped path), then the projected u v.
 * Usage: aga_rigidhead_test BLOCK TABLE NV PLAN [MOVES BONE UNIT RESULT]
 *   PLAN: lines "pose16 rigid accept frame" (accept 0: the clipped path, 3: the unclipped path)
 *   accept 8 and 9 (SURFACE-CACHE-CHAIN-BROKEN-79): a picture of the edges AW_TEST_PICTURE names ("left top right bottom"):
 *   8 asks R_AliasCheckBBox as the renderer does, before every draw; 9 says 3 whatever the box. Printed instead of the
 *   points, for the pose drawn first and then from the cache: "asked" the box's answer (-1 not drawn), the answer after
 *   the draw, and how many of the points handed to the rasteriser without clipping lie outside the picture.
 *   MOVES: lines "index ox oy oz", the moves a speaking mouth (BONE 1: the head bone's rest units x UNIT) or a lent face
 *   (BONE 0: the byte grid's steps x UNIT) gives the rigid head at talk level 2; RESULT: "count" (as kept), "lost" (-1:
 *   not kept now), "unsorted" (the list out of order). */
#include "quakedef.h"
#include "r_local.h"
#include "aw_skel.h"
#include "aw_skel16.h"
#include "aw_rigidhead.h"
#include <assert.h>
#include <stdarg.h>
client_state_t cl;
refdef_t r_refdef;
entity_t *currententity;
/* the view: from 80 units behind the model's x along +x, 30 up; view x = -y, view y = -z, view z = x (see the test) */
vec3_t modelorg={-80,0,30},vpn={1,0,0},vright={0,-1,0},vup={0,0,1};
float aliasxscale=4000,aliasyscale=4000,aliasxcenter=50000,aliasycenter=50000;
qboolean r_recursiveaffinetriangles;
static byte bank[1<<17],cmap[16384];
static int nv,captured;
static float got[MAXALIASVERTS][3];
static int got_uv[MAXALIASVERTS][2];
/* the picture of the modes 8 and 9, and the points outside it that reached the rasteriser unclipped */
static int pictured,left,top,right,bottom,outside;
float xscale=4000,yscale=4000,xcenter=50000,ycenter=50000,r_aliastransition=1e9,r_resfudge;
clipplane_t view_clipplanes[4];
void Con_DPrintf(char *f,...){(void)f;}
void Con_SafePrintf(char *f,...){(void)f;}
void Sys_Error(char *fmt,...){(void)fmt;abort();}
void *Mod_Extradata(model_t *m){(void)m;return bank;}
float R_SpriteEntityScale(const entity_t *e){(void)e;return 1;}
float R_AliasAxisScale(const entity_t *e,int axis){(void)e;(void)axis;return 1;}
int AW_AliasBudgetAllows(int v,int t){(void)v;(void)t;return 1;}
void D_PolysetUpdateTables(void){}
void D_PolysetDrawFinalVerts(finalvert_t *v,int n){(void)v;(void)n;}
/* the first triangle drawn: every vertex was transformed before it (both paths) */
void D_PolysetDraw(void)
{
    int i;
    if(pictured && !captured){
        /* the unclipped way hands over every point; the clipped way only triangles wholly inside, or cut ones */
        int n=currententity->trivial_accept?nv:3;
        for(i=0;i<n;i++){
            finalvert_t *v=&r_affinetridesc.pfinalverts[currententity->trivial_accept?i:r_affinetridesc.ptriangles->vertindex[i]];
            if(v->v[0]<left || v->v[0]>right || v->v[1]<top || v->v[1]>bottom)outside++;
        }
    }
    if(captured)return;
    captured=1;
    for(i=0;i<nv;i++){
        finalvert_t *v=&r_affinetridesc.pfinalverts[i];
        if(currententity->trivial_accept)got[i][0]=got[i][1]=got[i][2]=0;
        else{got[i][0]=pauxverts[i].fv[0];got[i][1]=pauxverts[i].fv[1];got[i][2]=pauxverts[i].fv[2];}
        got_uv[i][0]=v->v[0];got_uv[i][1]=v->v[1];
    }
}

extern cvar_t aw_pose16,aw_rigidhead;
unsigned long R_AliasPoseCacheRelease(void);
extern int (*R_AliasTalkLevel)(const entity_t *e);
extern int (*R_AliasTalkApply)(const entity_t *e,const void *hdr,const aw_skel_block_t *block,const float world[][3][4],
                               unsigned char *out);
extern int (*R_AliasTalkApply16)(const entity_t *e,const void *hdr,const aw_skel_block_t *block,
                                 const float world[][3][4],aw_trivertx16_t *out);
extern int (*R_AliasTalkRigid)(const entity_t *e,const void *hdr,const aw_skel_block_t *block,int talk,
                               aw_rigid_moves_t *out);
static unsigned short move_index[256];
static short move_off[256][3][3];
static int moves,move_bone,move_result,asked_level;
static float move_unit;
static int talk_level(const entity_t *e){(void)e;return 2;}
static int talk_apply(const entity_t *e,const void *hdr,const aw_skel_block_t *block,const float world[][3][4],
                      unsigned char *out){(void)e;(void)hdr;(void)block;(void)world;(void)out;return 0;}
static int talk_apply16(const entity_t *e,const void *hdr,const aw_skel_block_t *block,const float world[][3][4],
                        aw_trivertx16_t *out){(void)e;(void)hdr;(void)block;(void)world;(void)out;return 0;}
static int talk_rigid(const entity_t *e,const void *hdr,const aw_skel_block_t *block,int talk,aw_rigid_moves_t *out)
{
    (void)e;(void)hdr;(void)block;
    asked_level=talk;
    if(move_result<0)return -1;
    out->n=moves;out->stride=9;out->bone=move_bone;out->unit=move_unit;
    out->index=move_index;out->off=&move_off[0][talk-1][0];
    return moves;
}

static unsigned char *read_file(const char *path,long *size)
{
    FILE *f=fopen(path,"rb");unsigned char *data;
    assert(f);fseek(f,0,SEEK_END);*size=ftell(f);fseek(f,0,SEEK_SET);
    data=malloc(*size+1);assert(data && fread(data,1,*size,f)==(size_t)*size);fclose(f);
    return data;
}

int main(int argc,char **argv)
{
    long bsize,tsize;
    unsigned char *block=read_file(argv[1],&bsize),*tdata=read_file(argv[2],&tsize);
    static aw_skel_table_t table;
    aw_skel_block_t k;
    aliashdr_t *h=(aliashdr_t *)bank;mdl_t *m;maliasskindesc_t *skin;mtriangle_t *tri;trivertx_t *rest;
    entity_t ent;model_t model;alight_t light;vec3_t lv={-1,0,0};
    int at,i,pose16,rigid,accept,frame;
    FILE *plan;
    assert(argc==5 || argc==9);
    nv=atoi(argv[3]);
    assert(nv>=3 && nv<=MAXALIASVERTS && AW_SkelParse(tdata,tsize,&table) && AW_SkelBlockParse(block,bsize,nv,&k));
    if(argc==9){
        FILE *f=fopen(argv[5],"r");int idx,o[3];
        assert(f);
        while(fscanf(f,"%d %d %d %d",&idx,&o[0],&o[1],&o[2])==4){
            int l;
            assert(moves<256);
            move_index[moves]=(unsigned short)idx;
            for(l=0;l<3;l++){move_off[moves][l][0]=(short)o[0];move_off[moves][l][1]=(short)o[1];move_off[moves][l][2]=(short)o[2];}
            moves++;
        }
        fclose(f);
        move_bone=atoi(argv[6]);move_unit=(float)atof(argv[7]);
        move_result=!strcmp(argv[8],"lost")?-1:0;
        if(!strcmp(argv[8],"unsorted") && moves>1){unsigned short t=move_index[0];move_index[0]=move_index[1];move_index[1]=t;}
        R_AliasTalkLevel=talk_level;R_AliasTalkApply=talk_apply;R_AliasTalkApply16=talk_apply16;R_AliasTalkRigid=talk_rigid;
    }
    /* the model: one rest frame (its light normals), one triangle, the skeletal block after it; quantised by the
     * block's own origin and step (the decoded point is the posed point, in the table's units) */
    memset(&ent,0,sizeof(ent));memset(&model,0,sizeof(model));
    strcpy(model.name,"progs/rigidhead.mdl");model.numframes=1;model.type=mod_alias;
    ent.model=&model;ent.colormap=cmap;
    at=(sizeof(aliashdr_t)+7)&~7;
    h->model=at;m=(mdl_t *)(bank+at);at+=sizeof(*m);
    for(i=0;i<3;i++){m->scale[i]=k.pose_step[i];m->scale_origin[i]=k.pose_origin[i];}
    m->numskins=1;m->skinwidth=m->skinheight=4;m->numverts=nv;m->numtris=1;m->numframes=1;
    h->skindesc=at;skin=(maliasskindesc_t *)(bank+at);at+=sizeof(*skin);skin->skin=at;at+=16;
    h->stverts=at;at+=nv*sizeof(stvert_t);
    h->triangles=at;tri=(mtriangle_t *)(bank+at);at+=sizeof(*tri);tri->facesfront=1;
    for(i=0;i<3;i++)tri->vertindex[i]=i;
    at=(at+3)&~3;
    h->frames[0].type=ALIAS_SINGLE;h->frames[0].frame=at;rest=(trivertx_t *)(bank+at);at+=nv*sizeof(trivertx_t);
    for(i=0;i<nv;i++)rest[i].lightnormalindex=(byte)(i%162);
    for(i=0;i<3;i++)h->frames[0].bboxmin.v[i]=0,h->frames[0].bboxmax.v[i]=255;   /* as the builder writes it */
    at=(at+15)&~15;
    assert(at+bsize<(long)sizeof(bank));
    h->aw_skel=at;memcpy(bank+at,block,bsize);
    h->aw_skel_table=&table;
    r_refdef.aliasvrect.x=r_refdef.aliasvrect.y=0;r_refdef.aliasvrectright=r_refdef.aliasvrectbottom=100000;
    light.ambientlight=128;light.shadelight=64;light.plightvec=lv;
    plan=fopen(argv[4],"r");
    assert(plan);
    while(fscanf(plan,"%d %d %d %d",&pose16,&rigid,&accept,&frame)==4){
        static float first[MAXALIASVERTS][3];static int first_uv[MAXALIASVERTS][2];
        int pass;
        aw_pose16.value=(float)pose16;aw_rigidhead.value=(float)rigid;
        if(accept==8 || accept==9){
            const char *p=getenv("AW_TEST_PICTURE");
            assert(p && sscanf(p,"%d %d %d %d",&left,&top,&right,&bottom)==4);
            r_refdef.fvrectx=r_refdef.aliasvrect.x=left;r_refdef.fvrecty=r_refdef.aliasvrect.y=top;
            r_refdef.fvrectright=r_refdef.aliasvrectright=right;r_refdef.fvrectbottom=r_refdef.aliasvrectbottom=bottom;
            pictured=1;
            R_AliasPoseCacheRelease();
            for(pass=0;pass<2;pass++){
                int asked;
                currententity=&ent;ent.frame=frame;captured=outside=0;
                if(accept==8)asked=R_AliasCheckBBox()?ent.trivial_accept:-1;
                else asked=ent.trivial_accept=3;
                if(asked>=0)R_AliasDrawModel(&light);
                printf("asked %d %d %d %d %d: %d %d %d\n",pose16,rigid,accept,frame,pass,asked,ent.trivial_accept,outside);
            }
            pictured=0;
            r_refdef.aliasvrect.x=r_refdef.aliasvrect.y=0;r_refdef.aliasvrectright=r_refdef.aliasvrectbottom=100000;
            continue;
        }
        for(pass=0;pass<2;pass++){
            currententity=&ent;ent.frame=frame;ent.trivial_accept=accept;
            captured=0;asked_level=0;
            R_AliasDrawModel(&light);
            assert(captured);
            if(argc==9 && rigid)assert(asked_level==2);		/* the moves asked at the level that keyed the pose */
            if(!pass){memcpy(first,got,sizeof(first[0])*nv);memcpy(first_uv,got_uv,sizeof(first_uv[0])*nv);}
            else assert(!memcmp(first,got,sizeof(first[0])*nv) && !memcmp(first_uv,got_uv,sizeof(first_uv[0])*nv));
        }
        printf("draw %d %d %d %d\n",pose16,rigid,accept,frame);
        for(i=0;i<nv;i++)printf("%.6f %.6f %.6f %d %d\n",first[i][0],first[i][1],first[i][2],first_uv[i][0],first_uv[i][1]);
    }
    fclose(plan);
    return 0;
}
