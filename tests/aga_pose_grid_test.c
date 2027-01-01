/* SPDX-License-Identifier: GPL-2.0-or-later */
/* DEAD-CREATURES-PRESSED-FLAT-79: a pose the model's grid does not hold, through the real alias renderer (r_alias.c: the
 * cull, the pose cache, R_AliasDrawModel, both point paths) on a model and an appended table the builder wrote
 * (tools/skeletal_actor.py, tools/creature_tables.py; tests/test_pose_grid.py). Every draw is made twice, the second from
 * the pose cache, and both must give the same points.
 * Usage: aga_pose_grid_test BLOCK TABLE BASE NV PLAN
 *   PLAN: lines "pose16 rigid mode frame layer talk": the frame of the pair of tables, the torso's layer frame (-1 none;
 *   the bone AW_TEST_ROOT names) and the talk level. mode 0: the clipped path; 3: the unclipped path; 8: the cull is
 *   asked first, as the renderer does, and the draw follows its answer.
 * Printed for each: "draw <the plan's line>: grid same asked accept outside found edge": frames posed on a grid of their own so far
 * in this draw (-1: an engine without them), 1 when the posed frame is byte for byte what AW_SkelPoseVerts gives on the
 * model's grid, the cull's answer before the first draw (-1 not drawn), the trivial accept after the second and the
 * points outside the picture handed over unclipped, and the draws whose box said "inside" with a point of theirs outside
 * (the point check's findings, drawn the clipped way after all), and the speaking poses counted at the grid's edge (-1: an
 * engine without that count); then "box" and the entity's box in its own space; then one line per
 * vertex, x y z in view space (the clipped path, else 0 0 0) and the projected u v (no vertices for mode 8).
 * AW_TEST_FAR: the view from that many times as far, drawn as many times as large (no perspective to speak of: a box's
 * corners then end where its points do). AW_TEST_PICTURE "left top right bottom": the picture; AW_TEST_PLANE "x y z dist": the view's four clip planes. */
#include "quakedef.h"
#include "r_local.h"
#include "aw_skel.h"
#include "aw_skel16.h"
#include <assert.h>
client_state_t cl;
refdef_t r_refdef;
entity_t *currententity;
vec3_t modelorg={-120,0,30},vpn={1,0,0},vright={0,-1,0},vup={0,0,1};
float aliasxscale=4000,aliasyscale=4000,aliasxcenter=50000,aliasycenter=50000;
qboolean r_recursiveaffinetriangles;
static byte bank[1<<17],cmap[16384];
static int nv,captured,outside,cull,picture[4]={0,0,100000,100000};
static float got[MAXALIASVERTS][3];
static int got_uv[MAXALIASVERTS][2];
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
    int i,n=currententity->trivial_accept?nv:3;
    if(captured)return;
    captured=1;
    for(i=0;i<n;i++){
        finalvert_t *v=&r_affinetridesc.pfinalverts[currententity->trivial_accept?i:
                                                    r_affinetridesc.ptriangles->vertindex[i]];
        if(v->v[0]<picture[0] || v->v[1]<picture[1] || v->v[0]>picture[2] || v->v[1]>picture[3])outside++;
    }
    if(cull)return;			/* a cut triangle's vertices are the clipper's own few */
    for(i=0;i<nv;i++){
        finalvert_t *v=&r_affinetridesc.pfinalverts[i];
        if(currententity->trivial_accept)got[i][0]=got[i][1]=got[i][2]=0;
        else{got[i][0]=pauxverts[i].fv[0];got[i][1]=pauxverts[i].fv[1];got[i][2]=pauxverts[i].fv[2];}
        got_uv[i][0]=v->v[0];got_uv[i][1]=v->v[1];
    }
}

extern cvar_t aw_pose16,aw_rigidhead;
extern trivertx_t *r_apverts;
extern aw_trivertx16_t *r_apverts16;
extern void R_AliasSetupFrame(void);
extern int aw_pose_regridded __attribute__((weak));		/* an engine before the grids has none */
extern int aw_pose_talk_edge __attribute__((weak));
extern int R_AliasEntityBox(const entity_t *e,float lo[3],float hi[3]);
extern int (*R_AliasTalkLevel)(const entity_t *e);
extern int (*R_AliasTorsoLayer)(const entity_t *e,float *layer_frame,int *root);
static int layer=-1,root=2,talking;
static int talk_level(const entity_t *e){(void)e;return talking;}
static int torso_layer(const entity_t *e,float *f,int *r)
{
    (void)e;
    if(layer<0)return 0;
    *f=(float)layer;*r=root;
    return 1;
}

static unsigned char *read_file(const char *path,long *size)
{
    FILE *f=fopen(path,"rb");unsigned char *data;
    assert(f);fseek(f,0,SEEK_END);*size=ftell(f);fseek(f,0,SEEK_SET);
    data=malloc(*size+1);assert(data && fread(data,1,*size,f)==(size_t)*size);fclose(f);
    return data;
}

/* 1 when the frame just drawn is what the posing gives on the model's own grid */
static int same_as_the_models(const aw_skel_table_t *t,const aw_skel_block_t *k,const trivertx_t *rest,int frame,int wide)
{
    static trivertx_t plain[MAXALIASVERTS];static aw_trivertx16_t plain16[MAXALIASVERTS];
    static float world[AW_SKEL_MAX_BONES][3][4];
    float lf=(float)layer;int r=layer<0?-1:root;
    R_AliasSetupFrame();		/* the frame again, from the pose cache: drawing may have walked its pointer on */
    AW_SkelPoseLayers(t,(float)frame,1,&lf,&r,world);
    if(wide){
        if(!r_apverts16)return 0;
        AW_SkelPoseVerts16(k->data,&rest[0].lightnormalindex,sizeof(trivertx_t),nv,k->rest_scale,
                           (const float (*)[3][4])world,k->pose_origin,k->pose_step,plain16);
        return !memcmp(plain16,r_apverts16,sizeof(plain16[0])*nv);
    }
    AW_SkelPoseVerts(k->data,&rest[0].lightnormalindex,sizeof(trivertx_t),nv,k->rest_scale,
                     (const float (*)[3][4])world,k->pose_origin,k->pose_step,(unsigned char *)plain);
    return !memcmp(plain,r_apverts,sizeof(plain[0])*nv);
}

int main(int argc,char **argv)
{
    long bsize,tsize,msize;
    unsigned char *block=read_file(argv[1],&bsize),*tdata=read_file(argv[2],&tsize),*mdata=read_file(argv[3],&msize);
    static aw_skel_table_t table,base;
    aw_skel_block_t k;
    aliashdr_t *h=(aliashdr_t *)bank;mdl_t *m;maliasskindesc_t *skin;mtriangle_t *tri;trivertx_t *rest;
    entity_t ent;model_t model;alight_t light;vec3_t lv={-1,0,0};
    int at,i,pose16,rigid,mode,frame;
    float far2=0,plane[4];
    const char *p;
    FILE *plan;
    assert(argc==6);
    nv=atoi(argv[4]);
    assert(nv>=3 && nv<=MAXALIASVERTS && AW_SkelParse(tdata,tsize,&table) && AW_SkelParse(mdata,msize,&base));
    assert(AW_SkelAppend(&table,&base) && table.more==&base);
    assert(AW_SkelBlockParse(block,bsize,nv,&k));
    R_AliasTalkLevel=talk_level;R_AliasTorsoLayer=torso_layer;
    if((p=getenv("AW_TEST_ROOT")))root=atoi(p);
    if((p=getenv("AW_TEST_FAR"))){
        float times=(float)atof(p);
        modelorg[0]*=times;xscale*=times;yscale*=times;aliasxscale*=times;aliasyscale*=times;
    }
    if((p=getenv("AW_TEST_PICTURE")))assert(sscanf(p,"%d %d %d %d",&picture[0],&picture[1],&picture[2],&picture[3])==4);
    if((p=getenv("AW_TEST_PLANE"))){
        assert(sscanf(p,"%f %f %f %f",&plane[0],&plane[1],&plane[2],&plane[3])==4);
        for(i=0;i<4;i++){
            view_clipplanes[i].normal[0]=plane[0];view_clipplanes[i].normal[1]=plane[1];
            view_clipplanes[i].normal[2]=plane[2];view_clipplanes[i].dist=plane[3];
        }
    }
    /* the model as the alias reader keeps it: one rest frame whose box is the whole grid, one triangle, the block */
    memset(&ent,0,sizeof(ent));memset(&model,0,sizeof(model));
    strcpy(model.name,"progs/c_posegrid_k.mdl");model.numframes=1;model.type=mod_alias;model.cache.data=bank;
    ent.model=&model;ent.colormap=cmap;
    at=(sizeof(aliashdr_t)+7)&~7;
    h->model=at;m=(mdl_t *)(bank+at);at+=sizeof(*m);
    for(i=0;i<3;i++){
        float a,b;
        m->scale[i]=k.pose_step[i];m->scale_origin[i]=k.pose_origin[i];
        a=model.mins[i]=m->scale_origin[i];b=model.maxs[i]=m->scale_origin[i]+m->scale[i]*255;
        a=a<0?-a:a;b=b<0?-b:b;if(b>a)a=b;
        far2+=a*a;
    }
    model.radius=(float)sqrt(far2)+.125f;		/* model.c RadiusFromBounds + 0.125 */
    m->numskins=1;m->skinwidth=m->skinheight=4;m->numverts=nv;m->numtris=1;m->numframes=1;
    h->skindesc=at;skin=(maliasskindesc_t *)(bank+at);at+=sizeof(*skin);skin->skin=at;at+=16;
    h->stverts=at;at+=nv*sizeof(stvert_t);
    h->triangles=at;tri=(mtriangle_t *)(bank+at);at+=sizeof(*tri);tri->facesfront=1;
    for(i=0;i<3;i++)tri->vertindex[i]=i;
    at=(at+3)&~3;
    h->frames[0].type=ALIAS_SINGLE;h->frames[0].frame=at;rest=(trivertx_t *)(bank+at);at+=nv*sizeof(trivertx_t);
    for(i=0;i<nv;i++)rest[i].lightnormalindex=(byte)(i%162);
    for(i=0;i<3;i++)h->frames[0].bboxmin.v[i]=0,h->frames[0].bboxmax.v[i]=255;
    at=(at+15)&~15;
    assert(at+bsize<(long)sizeof(bank));
    h->aw_skel=at;memcpy(bank+at,block,bsize);
    h->aw_skel_table=&table;
    r_refdef.fvrectx=r_refdef.aliasvrect.x=picture[0];r_refdef.fvrecty=r_refdef.aliasvrect.y=picture[1];
    r_refdef.fvrectright=r_refdef.aliasvrectright=picture[2];r_refdef.fvrectbottom=r_refdef.aliasvrectbottom=picture[3];
    light.ambientlight=128;light.shadelight=64;light.plightvec=lv;
    printf("radius %.6f\n",model.radius);
    plan=fopen(argv[5],"r");
    assert(plan);
    while(fscanf(plan,"%d %d %d %d %d %d",&pose16,&rigid,&mode,&frame,&layer,&talking)==6){
        static float first[MAXALIASVERTS][3];static int first_uv[MAXALIASVERTS][2];
        int pass,asked=mode,found=0,grids=&aw_pose_regridded?aw_pose_regridded:0,same=1;
        int edges=&aw_pose_talk_edge?aw_pose_talk_edge:0;
        float lo[3],hi[3];
        aw_pose16.value=(float)pose16;aw_rigidhead.value=(float)rigid;
        outside=0;cull=mode==8;
        for(pass=0;pass<2;pass++){
            int answer=mode;
            currententity=&ent;ent.frame=frame;ent.trivial_accept=mode;captured=0;
            if(mode==8){
                answer=R_AliasCheckBBox()?ent.trivial_accept:-1;
                if(!pass)asked=answer;
                if(answer<0)continue;
            }
            R_AliasDrawModel(&light);
            found+=mode==8 && answer==1 && !ent.trivial_accept;
            assert(captured);
            same&=same_as_the_models(&table,&k,rest,frame,pose16);
            if(mode==8)continue;			/* the second draw may take the other path: its box is the pose's own */
            if(!pass){memcpy(first,got,sizeof(first[0])*nv);memcpy(first_uv,got_uv,sizeof(first_uv[0])*nv);}
            else assert(!memcmp(first,got,sizeof(first[0])*nv) && !memcmp(first_uv,got_uv,sizeof(first_uv[0])*nv));
        }
        printf("draw %d %d %d %d %d %d: %d %d %d %d %d %d %d\n",pose16,rigid,mode,frame,layer,talking,
               &aw_pose_regridded?aw_pose_regridded-grids:-1,same,asked,ent.trivial_accept,outside,found,
               &aw_pose_talk_edge?aw_pose_talk_edge-edges:-1);
        assert(R_AliasEntityBox(&ent,lo,hi));
        printf("box %.6f %.6f %.6f %.6f %.6f %.6f\n",lo[0],lo[1],lo[2],hi[0],hi[1],hi[2]);
        if(mode!=8)
            for(i=0;i<nv;i++)
                printf("%.6f %.6f %.6f %d %d\n",first[i][0],first[i][1],first[i][2],first_uv[i][0],first_uv[i][1]);
    }
    fclose(plan);
    return 0;
}
