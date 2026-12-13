/* SPDX-License-Identifier: GPL-2.0-or-later */
/* NPC-FACE-GALLERY-RANKED-73: the NPC gallery's views for stills (aw_gallery_view.c) against the real alias renderer
 * (r_alias.c: R_AliasEntityBones, the pose of the drawn frame, R_AliasDrawModel and both of its point paths) on a
 * skeletal model the builder wrote (tools/skeletal_actor.py write_table and write_block, tests/test_gallery_view_native.py).
 * For each plan line the fixture measures the part a view frames as aw_gallery.c does (the head bone's own vertices,
 * AW_RigidHeadBone; the top quarter without one; every vertex for the body), places the view's camera
 * (AW_GViewCamera, AW_GViewYaw), sets the renderer's view as R_SetupFrame and R_ViewChanged set it for a 320 x 200 view
 * at that fov, draws the model, and prints the view's record and, per vertex, its world point as the view arithmetic
 * puts it (AW_GViewSkelGrid, AW_GViewGridToWorld), that point projected by the record's numbers (AW_GViewProject) and
 * the pixel the renderer drew it at.
 * Usage: aga_gallery_view_test BLOCK TABLE NV PLAN
 *   PLAN: lines "view frame yaw sx sy sz fov accept rigid" (view 1 body, 2 face, 3 left, 4 right; the actor's yaw; its
 *   per-axis scale, R_AliasAxisScale; accept 0: the clipped path, 3: the unclipped path; rigid: aw_rigidhead)
 * aga_gallery_view_test BLOCK TABLE NV PLAN facetrack|rules: dbg facetrack's camera on the same model and renderer
 *   (DBG-FACETRACK-73, aw_facetrack_rules.c; the plan lines below, at facetrack_plan and rules_plan) */
#include "quakedef.h"
#include "r_local.h"
#include "aw_skel.h"
#include "aw_rigidhead.h"
#include "aw_gallery_view.h"
#include "aw_facetrack.h"
#include <assert.h>
#include <stdarg.h>
client_state_t cl;
refdef_t r_refdef;
entity_t *currententity;
vec3_t modelorg,vpn,vright,vup;
float aliasxscale,aliasyscale,aliasxcenter,aliasycenter;
qboolean r_recursiveaffinetriangles;
static byte bank[1<<17],cmap[16384];
static int nv,captured;
static int got_uv[MAXALIASVERTS][2];
static float axis[3]={1,1,1};
void Con_DPrintf(char *f,...){(void)f;}
void Con_SafePrintf(char *f,...){(void)f;}
void Sys_Error(char *fmt,...){(void)fmt;abort();}
void *Mod_Extradata(model_t *m){(void)m;return bank;}
float R_SpriteEntityScale(const entity_t *e){(void)e;return 1;}
float R_AliasAxisScale(const entity_t *e,int k){(void)e;return axis[k];}
int AW_AliasBudgetAllows(int v,int t){(void)v;(void)t;return 1;}
void D_PolysetUpdateTables(void){}
void D_PolysetDrawFinalVerts(finalvert_t *v,int n){(void)v;(void)n;}
/* the first triangle drawn: every vertex was transformed and projected before it (both paths) */
void D_PolysetDraw(void)
{
    int i;
    if(captured)return;
    captured=1;
    for(i=0;i<nv;i++){got_uv[i][0]=r_affinetridesc.pfinalverts[i].v[0];got_uv[i][1]=r_affinetridesc.pfinalverts[i].v[1];}
}
extern cvar_t aw_pose16,aw_rigidhead;

/* ---- DBG-FACETRACK-73: dbg facetrack's rules on the same model and renderer (tests/test_facetrack_native.py) ---- */
/* R_ViewChanged's numbers for a 320 x 200 view at FOV (pixel aspect 1), as the gallery's views set them above */
static void view_numbers(float fov,float *hfov,float *vfov,float *xc,float *yc,float *xs,float *ys)
{
    *hfov=2*Q_TanRad(fov/360*M_PI);*vfov=*hfov/(320.0f/200);
    *xc=320*XCENTERING-0.5f;*yc=200*YCENTERING-0.5f;*xs=320/(*hfov);*ys=*xs;
}
/* plan lines "frame yaw sx sy sz fov accept distance orbit oyaw opitch nohead": the actor posed and drawn as above, its
 * head measured as aw_facetrack.c measures the drawn model (AW_FaceTrackHeadRef, AW_FaceTrackMeasure: nohead 1 measures
 * it as a model without a head bone), the camera placed (AW_FaceTrackCamera) and the model drawn from it; per vertex:
 * framed?, on the head bone?, its world point, its projection by the camera's numbers and the pixel drawn */
static void facetrack_plan(FILE *plan,entity_t *ent,const mdl_t *m,const aw_skel_table_t *table,const aw_skel_block_t *k,
                           float (*bones)[3][4],int head,alight_t *light)
{
    static float scratch[AW_SKEL_MAX_BONES][3][4];
    int frame,accept,orbit,nohead,i,part;
    float yaw,fov,distance,oyaw,opitch,ref[3][3];
    while(fscanf(plan,"%d %f %f %f %f %f %d %f %d %f %f %d",&frame,&yaw,&axis[0],&axis[1],&axis[2],&fov,&accept,&distance,
                 &orbit,&oyaw,&opitch,&nohead)==12){
        aw_gview_actor_t a;aw_ft_measure_t ms;aw_ft_frame_t fr;aw_ft_camera_t cam;aw_gview_projection_t p;
        float facing[3],hfov,vfov,xc,yc,xs,ys;
        aw_rigidhead.value=1;
        ent->origin[0]=0;ent->origin[1]=0;ent->origin[2]=1;ent->angles[0]=ent->angles[2]=0;ent->angles[1]=yaw;
        ent->frame=frame;
        assert(R_AliasEntityBones(ent,bones));
        memset(&a,0,sizeof(a));
        for(i=0;i<3;i++){a.origin[i]=ent->origin[i];a.angles[i]=ent->angles[i];a.axis_scale[i]=axis[i];
                         a.scale[i]=m->scale[i];a.scale_origin[i]=m->scale_origin[i];}
        AW_GViewActorReady(&a);
        memset(&ms,0,sizeof(ms));
        ms.verts=k->data;ms.numverts=nv;ms.bones=(const float (*)[3][4])bones;ms.rest_scale=k->rest_scale;
        ms.pose_origin=k->pose_origin;ms.pose_step=k->pose_step;ms.head=nohead?-1:head;ms.a=&a;
        ms.orbit=orbit;ms.orbit_yaw=oyaw;ms.orbit_pitch=opitch;
        view_numbers(fov,&hfov,&vfov,&xc,&yc,&xs,&ys);
        ms.tan_x=hfov*.5f;ms.tan_y=vfov*.5f;ms.fill=AW_FT_FILL;
        if(ms.head>=0){assert(AW_FaceTrackHeadRef(table,head,scratch,ref));ms.ref=(const float (*)[3])ref;}
        part=AW_FaceTrackMeasure(&ms,&fr,facing);
        assert(part>=0);
        aliasxcenter=xc;aliasycenter=yc;aliasxscale=xs;aliasyscale=ys;
        assert(AW_FaceTrackCamera(&fr,AW_FT_NEAR,distance,&cam));
        AngleVectors(cam.angles,vpn,vright,vup);
        for(i=0;i<3;i++){r_refdef.vieworg[i]=cam.origin[i];r_refdef.viewangles[i]=cam.angles[i];
                         modelorg[i]=cam.origin[i]-ent->origin[i];}
        currententity=ent;ent->trivial_accept=accept;captured=0;
        R_AliasDrawModel(light);
        assert(captured);
        for(i=0;i<3;i++){p.vieworg[i]=cam.origin[i];p.viewangles[i]=cam.angles[i];}
        p.xcenter=xc;p.ycenter=yc;p.xscale=xs;p.yscale=ys;
        printf("facetrack frame %d yaw %.3f scale %.3f %.3f %.3f fov %.3f accept %d asked %.3f orbit %d oyaw %.3f "
               "opitch %.3f nohead %d head %d part %d points %ld\n",frame,yaw,axis[0],axis[1],axis[2],fov,accept,distance,
               orbit,oyaw,opitch,nohead,head,part,fr.n);
        printf("cam %.6f %.6f %.6f aim %.6f %.6f %.6f angles %.6f %.6f %.6f dist %.6f fit %.6f facing %.6f %.6f %.6f\n",
               cam.origin[0],cam.origin[1],cam.origin[2],cam.aim[0],cam.aim[1],cam.aim[2],cam.angles[0],cam.angles[1],
               cam.angles[2],cam.distance,cam.fit,facing[0],facing[1],facing[2]);
        printf("projection %.6f %.6f %.6f %.6f tan %.6f %.6f\n",xc,yc,xs,ys,hfov*.5f,vfov*.5f);
        for(i=0;i<nv;i++){
            const unsigned char *v=k->data+(long)i*AW_SKEL_VERT_BYTES;
            float grid[3],w[3],uv[2]={0,0};int on_head=head>=0 && AW_RigidHeadVert(v,head),kept;
            AW_GViewSkelGrid(v,k->rest_scale,(const float (*)[3][4])bones,k->pose_origin,k->pose_step,grid);
            AW_GViewGridToWorld(&a,grid,w);
            kept=part==AW_FT_PART_HEAD?on_head:part==AW_FT_PART_FRONT?DotProduct(w,fr.cut_axis)>=fr.cut:1;
            AW_GViewProject(&p,w,uv);
            printf("%d %d %.6f %.6f %.6f %.6f %.6f %d %d\n",kept,on_head,w[0],w[1],w[2],uv[0],uv[1],got_uv[i][0],
                   got_uv[i][1]);
        }
    }
}
/* the words of a line: spaces between them, a double-quoted word kept whole (as the console's tokenizer) */
static int split_words(char *s,char **w,int max)
{
    int n=0;
    while(*s && n<max){
        while(*s==' ' || *s=='\t' || *s=='\r' || *s=='\n')s++;
        if(!*s)break;
        if(*s=='"'){w[n++]=++s;while(*s && *s!='"')s++;}
        else{w[n++]=s;while(*s && *s!=' ' && *s!='\t' && *s!='\r' && *s!='\n')s++;}
        if(*s)*s++=0;
    }
    return n;
}
static void camera_line(const char *what,const aw_ft_camera_t *c,const aw_gview_projection_t *p,const float *point)
{
    float uv[2]={0,0};
    AW_GViewProject(p,point,uv);
    printf("%s cam %.6f %.6f %.6f aim %.6f %.6f %.6f angles %.6f %.6f %.6f dist %.6f fit %.6f uv %.6f %.6f\n",what,
           c->origin[0],c->origin[1],c->origin[2],c->aim[0],c->aim[1],c->aim[2],c->angles[0],c->angles[1],c->angles[2],
           c->distance,c->fit,uv[0],uv[1]);
}
static void set_projection(aw_gview_projection_t *p,const aw_ft_camera_t *c,float fov,float *tx,float *ty)
{
    float hfov,vfov;int i;
    view_numbers(fov,&hfov,&vfov,&p->xcenter,&p->ycenter,&p->xscale,&p->yscale);
    for(i=0;i<3;i++){p->vieworg[i]=c->origin[i];p->viewangles[i]=c->angles[i];}
    *tx=hfov*.5f;*ty=vfov*.5f;
}
/* lines of the rules alone:
 *   args WORDS...                     the command's words (AW_FaceTrackArgs)
 *   box cx cy cz hw hh yaw pitch fov dist   a thing as a box, the camera at that yaw and tilt (AW_FaceTrackBox)
 *   ease ax ay az yaw pitch d  bx by bz yaw2 pitch2 d2  dt rate steps fov   from camera A to camera B
 *   menu ID copies orbit step         the menu's line (AW_FaceTrackMenuLine)
 *   dist                              the distance steps */
static void rules_plan(FILE *plan)
{
    char line[512],*w[32];int n,i;
    while(fgets(line,sizeof(line),plan)){
        n=split_words(line,w,32);
        if(!n)continue;
        if(!strcmp(w[0],"args")){
            aw_ft_args_t a;
            if(!AW_FaceTrackArgs(n-1,(const char *const *)w+1,&a)){printf("args bad\n");continue;}
            printf("args %d ref %ld copy %ld orbit %d dist %.3f fov %.3f id %s\n",a.command,a.ref,a.copy,a.orbit,
                   a.distance,a.fov,a.id);
        }else if(!strcmp(w[0],"box") && n==10){
            aw_ft_frame_t fr;aw_ft_camera_t cam;aw_gview_projection_t p;float c[3],facing[3],tx,ty,corner[3];
            for(i=0;i<3;i++)c[i]=(float)atof(w[1+i]);
            AW_FaceTrackFacing((float)atof(w[6]),(float)atof(w[7]),facing);
            memset(&cam,0,sizeof(cam));set_projection(&p,&cam,(float)atof(w[8]),&tx,&ty);
            AW_FaceTrackBegin(&fr,facing);
            AW_FaceTrackLens(&fr,tx,ty,AW_FT_FILL);
            AW_FaceTrackBox(&fr,c,(float)atof(w[4]),(float)atof(w[5]));
            assert(AW_FaceTrackCamera(&fr,AW_FT_NEAR,(float)atof(w[9]),&cam));
            set_projection(&p,&cam,(float)atof(w[8]),&tx,&ty);
            printf("box points %ld facing %.6f %.6f %.6f\n",fr.n,facing[0],facing[1],facing[2]);
            camera_line("centre",&cam,&p,c);
            for(i=0;i<8;i++){
                corner[0]=c[0]+(i&1?1:-1)*(float)atof(w[4]);corner[1]=c[1]+(i&2?1:-1)*(float)atof(w[4]);
                corner[2]=c[2]+(i&4?1:-1)*(float)atof(w[5]);
                camera_line("corner",&cam,&p,corner);
            }
        }else if(!strcmp(w[0],"ease") && n==17){
            aw_ft_camera_t A,B,out;aw_ft_ease_t e;aw_gview_projection_t p;float f[3],tx,ty,dt=(float)atof(w[13]);
            float rate=(float)atof(w[14]),fov=(float)atof(w[16]);int steps=atoi(w[15]);
            memset(&A,0,sizeof(A));memset(&B,0,sizeof(B));memset(&e,0,sizeof(e));
            for(i=0;i<3;i++){A.aim[i]=(float)atof(w[1+i]);B.aim[i]=(float)atof(w[7+i]);}
            AW_FaceTrackFacing((float)atof(w[4]),(float)atof(w[5]),f);A.distance=(float)atof(w[6]);
            for(i=0;i<3;i++)A.origin[i]=A.aim[i]+f[i]*A.distance;
            AW_FaceTrackFacing((float)atof(w[10]),(float)atof(w[11]),f);B.distance=(float)atof(w[12]);
            for(i=0;i<3;i++)B.origin[i]=B.aim[i]+f[i]*B.distance;
            AW_FaceTrackEase(&e,&A,-1,rate,&out);
            set_projection(&p,&out,fov,&tx,&ty);camera_line("ease 0",&out,&p,out.aim);
            for(i=1;i<=steps;i++){
                char what[24];
                AW_FaceTrackEase(&e,&B,dt,rate,&out);
                set_projection(&p,&out,fov,&tx,&ty);
                sprintf(what,"ease %d",i);camera_line(what,&out,&p,out.aim);
            }
        }else if(!strcmp(w[0],"menu") && n==5){
            char out[160];int r=AW_FaceTrackMenuLine(w[1],atol(w[2]),atoi(w[3]),atoi(w[4]),out,sizeof(out));
            if(r<0)printf("menu -1\n");
            else{assert((int)strlen(out)==r && out[r-1]=='\n');out[r-1]=0;printf("menu %d %s\n",r,out);}
        }else if(!strcmp(w[0],"dist")){
            for(i=-1;i<=AW_FT_DIST_STEPS;i++)
                printf("dist %d %.3f %d %d %s\n",i,AW_FaceTrackDistanceOf(i),AW_FaceTrackDistanceStep(i,-1),
                       AW_FaceTrackDistanceStep(i,1),AW_FaceTrackDistanceName(i));
        }else{printf("unknown %s\n",w[0]);exit(2);}
    }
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
    unsigned char *block,*tdata;
    static aw_skel_table_t table;
    static float bones[AW_SKEL_MAX_BONES][3][4];
    aw_skel_block_t k;
    aliashdr_t *h=(aliashdr_t *)bank;mdl_t *m;maliasskindesc_t *skin;mtriangle_t *tri;trivertx_t *rest;
    entity_t ent;model_t model;alight_t light;vec3_t lv={-1,0,0};
    int at,i,view,frame,accept,rigid,head;
    float yaw,fov;
    FILE *plan;
    assert(argc==5 || argc==6);
    block=read_file(argv[1],&bsize);tdata=read_file(argv[2],&tsize);
    nv=atoi(argv[3]);
    assert(nv>=3 && nv<=MAXALIASVERTS && AW_SkelParse(tdata,tsize,&table) && AW_SkelBlockParse(block,bsize,nv,&k));
    /* the model as tests/aga_rigidhead_test.c builds it: one rest frame, one triangle, the skeletal block after it,
     * quantised by the block's own origin and step */
    memset(&ent,0,sizeof(ent));memset(&model,0,sizeof(model));
    strcpy(model.name,"progs/galleryview.mdl");model.numframes=1;model.type=mod_alias;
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
    at=(at+15)&~15;
    assert(at+bsize<(long)sizeof(bank));
    h->aw_skel=at;memcpy(bank+at,block,bsize);
    h->aw_skel_table=&table;
    /* no point is clipped away, so the first triangle's draw holds every vertex's own projection */
    r_refdef.aliasvrect.x=r_refdef.aliasvrect.y=-100000;r_refdef.aliasvrectright=r_refdef.aliasvrectbottom=100000;
    r_refdef.vrect.x=r_refdef.vrect.y=0;r_refdef.vrect.width=320;r_refdef.vrect.height=200;
    light.ambientlight=AW_GVIEW_AMBIENT;light.shadelight=AW_GVIEW_SHADE;light.plightvec=lv;
    aw_pose16.value=0;
    head=AW_RigidHeadBone(table.parent,table.bones);
    plan=fopen(argv[4],"r");
    assert(plan);
    if(argc==6){   /* dbg facetrack's modes (DBG-FACETRACK-73) */
        if(!strcmp(argv[5],"facetrack"))facetrack_plan(plan,&ent,m,&table,&k,bones,head,&light);
        else if(!strcmp(argv[5],"rules"))rules_plan(plan);
        else return 2;
        fclose(plan);
        return 0;
    }
    while(fscanf(plan,"%d %d %f %f %f %f %f %d %d",&view,&frame,&yaw,&axis[0],&axis[1],&axis[2],&fov,&accept,&rigid)==9){
        aw_gview_actor_t a;aw_gview_camera_t cam;aw_gview_projection_t p;
        float box[6],hfov,vfov,pixel=1,xc,yc,xs,ys;int part,points;
        assert(view>AW_GVIEW_OFF && view<AW_GVIEW_COUNT);
        aw_rigidhead.value=(float)rigid;
        /* the gallery's actor: at (0 0 1), turned YAW, on frame FRAME */
        ent.origin[0]=0;ent.origin[1]=0;ent.origin[2]=1;ent.angles[0]=ent.angles[2]=0;ent.angles[1]=yaw;ent.frame=frame;
        assert(R_AliasEntityBones(&ent,bones));
        memset(&a,0,sizeof(a));
        for(i=0;i<3;i++){a.origin[i]=ent.origin[i];a.angles[i]=ent.angles[i];a.axis_scale[i]=axis[i];a.scale[i]=m->scale[i];
                         a.scale_origin[i]=m->scale_origin[i];}
        AW_GViewActorReady(&a);
        part=view==AW_GVIEW_BODY?AW_GVIEW_PART_ALL:head>=0?AW_GVIEW_PART_HEAD:AW_GVIEW_PART_TOP;
        points=AW_GViewSkelBox(k.data,nv,k.rest_scale,(const float (*)[3][4])bones,k.pose_origin,k.pose_step,head,part,&a,box);
        assert(points>0);
        /* R_ViewChanged for a 320 x 200 view at FOV (pixel aspect 1, the alias scale-up 1) */
        hfov=2*Q_TanRad(fov/360*M_PI);vfov=hfov/(320*pixel/200);
        xc=320*XCENTERING-0.5f;yc=200*YCENTERING-0.5f;xs=320/hfov;ys=xs*pixel;
        aliasxcenter=xc;aliasycenter=yc;aliasxscale=xs;aliasyscale=ys;
        AW_GViewCamera(box,AW_GViewYaw(view,yaw+AW_GVIEW_CHARACTER_FRONT),hfov*.5f,vfov*.5f,AW_GVIEW_FILL,AW_GVIEW_NEAR,&cam);
        /* R_SetupFrame: the view's axes from its angles, the model's origin relative to the view (r_main.c) */
        AngleVectors(cam.angles,vpn,vright,vup);
        for(i=0;i<3;i++){r_refdef.vieworg[i]=cam.origin[i];r_refdef.viewangles[i]=cam.angles[i];modelorg[i]=cam.origin[i]-ent.origin[i];}
        currententity=&ent;ent.trivial_accept=accept;captured=0;
        R_AliasDrawModel(&light);
        assert(captured);
        for(i=0;i<3;i++){p.vieworg[i]=cam.origin[i];p.viewangles[i]=cam.angles[i];}
        p.xcenter=xc;p.ycenter=yc;p.xscale=xs;p.yscale=ys;
        printf("view %d frame %d yaw %.3f scale %.3f %.3f %.3f fov %.3f accept %d rigid %d head %d part %d points %d\n",
               view,frame,yaw,axis[0],axis[1],axis[2],fov,accept,rigid,head,part,points);
        printf("box %.6f %.6f %.6f %.6f %.6f %.6f aim %.6f %.6f %.6f cam %.6f %.6f %.6f angles %.6f %.6f %.6f dist %.6f\n",
               box[0],box[1],box[2],box[3],box[4],box[5],cam.aim[0],cam.aim[1],cam.aim[2],cam.origin[0],cam.origin[1],
               cam.origin[2],cam.angles[0],cam.angles[1],cam.angles[2],cam.distance);
        printf("projection %.6f %.6f %.6f %.6f hfov %.6f vfov %.6f origin %.6f %.6f %.6f\n",xc,yc,xs,ys,hfov,vfov,
               ent.origin[0],ent.origin[1],ent.origin[2]);
        for(i=0;i<nv;i++){
            const unsigned char *v=k.data+(long)i*AW_SKEL_VERT_BYTES;
            float grid[3],w[3],uv[2]={0,0};
            AW_GViewSkelGrid(v,k.rest_scale,(const float (*)[3][4])bones,k.pose_origin,k.pose_step,grid);
            AW_GViewGridToWorld(&a,grid,w);
            assert(AW_GViewProject(&p,w,uv));
            printf("%d %.6f %.6f %.6f %.6f %.6f %d %d\n",head>=0 && AW_RigidHeadVert(v,head),w[0],w[1],w[2],uv[0],uv[1],
                   got_uv[i][0],got_uv[i][1]);
        }
    }
    fclose(plan);
    return 0;
}
