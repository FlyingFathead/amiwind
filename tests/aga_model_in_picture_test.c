/* SPDX-License-Identifier: GPL-2.0-or-later */
/* SURFACE-CACHE-CHAIN-BROKEN-79: nothing of a model is ever drawn past the picture. Random models, poses, views and
 * pictures through the real model drawer (r_alias.c: the cull, the pose cache, both point paths; r_aclip.c; d_polyse.c, both
 * ways of drawing a triangle; aw_skel.c), into a picture and a depth buffer that lie inside guard bands.
 * After every draw
 *   - every point handed to the triangle drawer lies inside the picture (its last row and column + 1 included, as the
 *     clipper's own limit), on the unclipped way every point of the model;
 *   - every byte of both buffers outside the picture's rectangle is as it was before: the bands, and inside the buffers the
 *     border of a smaller view.
 * People: skeletons on the people's stick in tables of their own, with random turns, a root carried far out and a head moved
 * off its neck, on a grid that holds only a part of their poses; drawn with the head rigid and not, on the byte and the
 * 16-bit grid, the two settings changed between two draws without any release, with a speaking mouth, a lent face and a
 * torso on another frame, as the entity and as the first-person model, more models and poses than the cache keeps.
 * Things: plain models, some with a box that does not hold their points.
 * Usage: reader_fuzz SEED VIEWS FOLDER MODELS; prints the counts, one line; exit 1 when a rule was broken. */
#include "quakedef.h"
#include "r_local.h"
#include "d_local.h"
#include "aw_skel.h"
#include "aw_skel16.h"
#include "aw_rigidhead.h"
#include <assert.h>
#include <math.h>

#define BW 320				/* bytes and depths a row of the buffer */
#define BH 256				/* the tallest picture */
#define BAND 320			/* guard rows above and below */
#define ROWS (BAND+BH+BAND)
#define PEOPLE 64
#define THINGS 64
#define LOW (-32768)

client_state_t cl;
refdef_t r_refdef;
entity_t *currententity;
vec3_t modelorg,vpn,vright,vup;
float aliasxscale,aliasyscale,aliasxcenter,aliasycenter,xscale,yscale,xcenter,ycenter,r_aliastransition,r_resfudge;
qboolean r_recursiveaffinetriangles;
clipplane_t view_clipplanes[4];
pixel_t *d_viewbuffer;
short *d_pzbuffer,*zspantable[MAXHEIGHT];
unsigned int d_zwidth=BW,d_zrowbytes=2*BW;
int d_scantable[MAXHEIGHT],screenwidth=BW,errorterm,erroradjustup,erroradjustdown,ubasestep;
/* the light table: 64 rows of 256. The drawer masks a light with 0xFF00 alone, so a light stepped past its triangle can read
 * behind row 63 (older than the code tested here): room for every row the mask lets through, -DCMAP=16384 shows such a read */
#ifndef CMAP
#define CMAP 65792
#endif
static byte cmap[CMAP];
#ifdef EXACT						/* the picture's own bytes alone, from the allocator: for the address checks */
static pixel_t *pixels;static short *depths;
#else
static pixel_t pixels_all[ROWS*BW];static short depths_all[ROWS*BW];
static pixel_t *pixels=pixels_all+BAND*BW;static short *depths=depths_all+BAND*BW;
#endif

extern cvar_t aw_pose16,aw_rigidhead;
extern int r_anumverts;
extern cvar_t aw_alias_behind __attribute__((weak));
extern int aw_alias_accept_undone __attribute__((weak));
extern int aw_pose_hits,aw_pose_misses;
extern int aw_pose_regridded __attribute__((weak));
extern int (*R_AliasTalkLevel)(const entity_t *e);
extern int (*R_AliasTalkApply)(const entity_t *e,const void *hdr,const aw_skel_block_t *block,const float world[][3][4],unsigned char *out);
extern int (*R_AliasTalkApply16)(const entity_t *e,const void *hdr,const aw_skel_block_t *block,const float world[][3][4],aw_trivertx16_t *out);
extern int (*R_AliasTalkRigid)(const entity_t *e,const void *hdr,const aw_skel_block_t *block,int talk,aw_rigid_moves_t *out);
extern int (*R_AliasTorsoLayer)(const entity_t *e,float *layer_frame,int *root);
void Con_DPrintf(char *f,...){(void)f;}
void Con_SafePrintf(char *f,...){(void)f;}
void Sys_Error(char *fmt,...){fprintf(stderr,"Sys_Error %s\n",fmt);abort();}
void *Mod_Extradata(model_t *m){return m->cache.data;}
float R_SpriteEntityScale(const entity_t *e){(void)e;return 1;}
static float axis_scale[3]={1,1,1};
float R_AliasAxisScale(const entity_t *e,int axis){(void)e;return axis_scale[axis];}
int AW_AliasBudgetAllows(int v,int t){(void)v;(void)t;return 1;}

static unsigned long long state;
static unsigned rnd(void){state=state*6364136223846793005ULL+1442695040888963407ULL;return (unsigned)(state>>33);}
static int roll(int n){return (int)(rnd()%(unsigned)n);}
static float between(float a,float b){return a+(b-a)*(rnd()&0xFFFFFF)/16777215.0f;}

/* ---- the models ---- */
typedef struct {byte *bank;model_t model;int nv,frames,people,wrong;aw_skel_table_t table,base;} thing_t;
static thing_t things[PEOPLE+THINGS];
static int count;

static byte *lay_out(thing_t *t,int nt,int frames,long extra,trivertx_t **first,long *end)
{
    aliashdr_t *h;mdl_t *m;maliasskindesc_t *skin;mtriangle_t *tri;stvert_t *st;int i,k,nv=t->nv;long at;
    long size=sizeof(aliashdr_t)+frames*(sizeof(maliasframedesc_t)+nv*sizeof(trivertx_t))+sizeof(mdl_t)+sizeof(maliasskindesc_t)+
        4096+nv*sizeof(stvert_t)+nt*sizeof(mtriangle_t)+extra+256;
    t->bank=calloc(1,size);assert(t->bank);
    h=(aliashdr_t *)t->bank;
    at=(sizeof(aliashdr_t)+frames*sizeof(maliasframedesc_t)+15)&~15;
    h->model=at;m=(mdl_t *)(t->bank+at);at+=sizeof(*m);
    m->numskins=1;m->skinwidth=m->skinheight=16;m->numverts=nv;m->numtris=nt;m->numframes=frames;m->size=5;
    at=(at+7)&~7;h->skindesc=at;skin=(maliasskindesc_t *)(t->bank+at);at+=sizeof(*skin);
    at+=1024;skin->skin=at;				/* room on both sides: a rounded step may read a texel beside the skin */
    for(i=0;i<256;i++)t->bank[at++]=(byte)(i+1);
    at=(at+1024+7)&~7;h->stverts=at;st=(stvert_t *)(t->bank+at);at+=nv*sizeof(stvert_t);
    for(i=0;i<nv;i++){st[i].s=roll(15)<<16;st[i].t=roll(15)<<16;st[i].onseam=0;if(!roll(6)){st[i].onseam=ALIAS_ONSEAM;st[i].s=roll(7)<<16;}}
    at=(at+7)&~7;h->triangles=at;tri=(mtriangle_t *)(t->bank+at);at+=nt*sizeof(*tri);
    for(i=0;i<nt;i++){
        int a=i/2;
        tri[i].facesfront=roll(2);
        if(i>=2*nv)a=-1;
        for(k=0;k<3;k++)tri[i].vertindex[k]=a<0?roll(nv):(a+(i&1?2-k:k))%nv;
    }
    at=(at+7)&~7;*first=(trivertx_t *)(t->bank+at);
    for(i=0;i<frames;i++){h->frames[i].type=ALIAS_SINGLE;h->frames[i].frame=at;at+=nv*sizeof(trivertx_t);}
    *end=(at+15)&~15;assert(*end+extra<=size);
    t->model.type=mod_alias;t->model.numframes=frames;t->model.cache.data=t->bank;
    sprintf(t->model.name,"progs/m%d.mdl",(int)(t-things));
    return t->bank;
}
static byte *read_file(const char *folder,int i,const char *name,long *size)
{
    char path[1024];FILE *f;byte *data;
    sprintf(path,"%s/%d.%s",folder,i,name);f=fopen(path,"rb");assert(f);
    fseek(f,0,SEEK_END);*size=ftell(f);fseek(f,0,SEEK_SET);
    data=malloc(*size+16);assert(data && fread(data,1,*size,f)==(size_t)*size);fclose(f);
    return data;
}
static void person(const char *folder,int i)
{
    thing_t *t=&things[count++];long bs,ts,ms,end;byte *block=read_file(folder,i,"block",&bs),*own=read_file(folder,i,"own",&ts),
        *more=read_file(folder,i,"base",&ms);
    aw_skel_block_t k;trivertx_t *rest;aliashdr_t *h;mdl_t *m;int j;float far2=0;
    assert(AW_SkelParse(own,ts,&t->table) && AW_SkelParse(more,ms,&t->base) && AW_SkelAppend(&t->table,&t->base));
    t->nv=(int)((bs-AW_SKEL_BLOCK_HEAD)/AW_SKEL_VERT_BYTES);t->people=1;t->frames=t->table.frames;
    assert(AW_SkelBlockParse(block,bs,t->nv,&k));
    lay_out(t,2*t->nv+40,1,bs,&rest,&end);h=(aliashdr_t *)t->bank;m=(mdl_t *)(t->bank+h->model);
    for(j=0;j<3;j++){
        float a=k.pose_origin[j],c=a+k.pose_step[j]*255;
        m->scale[j]=k.pose_step[j];m->scale_origin[j]=k.pose_origin[j];
        a=fabs(a);c=fabs(c);far2+=a>c?a*a:c*c;
        h->frames[0].bboxmin.v[j]=0;h->frames[0].bboxmax.v[j]=255;
    }
    t->model.radius=sqrt(far2)+.125f;
    for(j=0;j<t->nv;j++)rest[j].lightnormalindex=(byte)(j%162);
    h->aw_skel=end;memcpy(t->bank+end,block,bs);h->aw_skel_table=&t->table;
    free(block);
}
static void thing(void)
{
    thing_t *t=&things[count++];long end;trivertx_t *v;aliashdr_t *h;mdl_t *m;int f,i,k,wrong=!roll(3);float far2=0;
    t->wrong=wrong;t->nv=3+roll(60);t->frames=1+roll(4);lay_out(t,2*t->nv,t->frames,0,&v,&end);
    h=(aliashdr_t *)t->bank;m=(mdl_t *)(t->bank+h->model);
    for(k=0;k<3;k++){
        float size=roll(4)?between(4,70):between(.2f,3),a,b;
        m->scale[k]=size/255;m->scale_origin[k]=-size*between(0,1);
        a=fabs(m->scale_origin[k]);b=fabs(m->scale_origin[k]+size);far2+=a>b?a*a:b*b;
    }
    t->model.radius=sqrt(far2)+.125f;
    for(f=0;f<t->frames;f++){
        int lo[3]={255,255,255},hi[3]={0,0,0};
        for(i=0;i<t->nv;i++,v++){
            for(k=0;k<3;k++){int at=roll(256);if(i && !roll(3))at=v[-1].v[k];v->v[k]=at;if(at<lo[k])lo[k]=at;if(at>hi[k])hi[k]=at;}
            v->lightnormalindex=roll(162);
        }
        for(k=0;k<3;k++){
            if(wrong){lo[k]+=roll(80);hi[k]-=roll(80);if(lo[k]>hi[k])lo[k]=hi[k]=128;}	/* a box that does not hold its points */
            h->frames[f].bboxmin.v[k]=lo[k];h->frames[f].bboxmax.v[k]=hi[k];
        }
    }
}

/* ---- the hooks: a speaking mouth, a lent face, a torso on another frame ---- */
static int talking,lost,layer=-1,layer_root=2,moves,move_bone;
static unsigned short move_index[256];static short move_off[256][3];static float move_unit;
static int talk_level(const entity_t *e){(void)e;return talking;}
static int torso_layer(const entity_t *e,float *f,int *r){(void)e;if(layer<0)return 0;*f=(float)layer;*r=layer_root;return 1;}
static int talk_rigid(const entity_t *e,const void *hdr,const aw_skel_block_t *b,int talk,aw_rigid_moves_t *out)
{
    (void)e;(void)hdr;(void)b;(void)talk;
    if(lost)return -1;
    out->n=moves;out->stride=3;out->bone=move_bone;out->unit=move_unit;out->index=move_index;out->off=&move_off[0][0];
    return moves;
}
static int talk_apply(const entity_t *e,const void *hdr,const aw_skel_block_t *b,const float w[][3][4],unsigned char *out)
{
    int i,k,nv=((const mdl_t *)((const byte *)hdr+((const aliashdr_t *)hdr)->model))->numverts;
    (void)e;(void)b;(void)w;
    for(i=0;i<moves && move_index[i]<nv;i++)for(k=0;k<3;k++){int at=out[4*move_index[i]+k]+move_off[i][k]/64;out[4*move_index[i]+k]=at<0?0:at>255?255:at;}
    return moves;
}
static int talk_apply16(const entity_t *e,const void *hdr,const aw_skel_block_t *b,const float w[][3][4],aw_trivertx16_t *out)
{
    int i,k,nv=((const mdl_t *)((const byte *)hdr+((const aliashdr_t *)hdr)->model))->numverts;
    (void)e;(void)b;(void)w;
    for(i=0;i<moves && move_index[i]<nv;i++)for(k=0;k<3;k++){int at=out[move_index[i]].v[k]+4*move_off[i][k];out[move_index[i]].v[k]=at<0?0:at>AW_POSE16_MAX?AW_POSE16_MAX:at;}
    return moves;
}
static void new_moves(int nv)
{
    int at=nv-1-roll(nv/4+1),k;
    move_bone=roll(2);move_unit=move_bone?1/1024.0f:1/64.0f;
    /* the last vertices are the head's; rising order; now and then far longer than any real mouth's */
    for(moves=0;at<nv && moves<40;at+=1+roll(3),moves++){
        int far_=roll(8)?300:30000;
        move_index[moves]=at;for(k=0;k<3;k++)move_off[moves][k]=(short)(roll(2*far_+1)-far_);
    }
}

/* ---- the two rules ---- */
static int left,top,right,bottom;			/* the picture now: first column and row, one past the last */
static long unclipped,clipped,bad_points,bad_draws,bad_bytes,near_points,near_draws,wild,checked_points;
static int this_bad,this_near,this_wild,said;
static long believed[6],false_box[6];
static char what[512];
static void tell(const char *rule)
{
    if(said++<6)printf("  %s: %s\n",rule,what);
}
/* the points the triangle drawer is about to read */
static void judge(const finalvert_t *v)
{
    checked_points++;
    if(v->v[0]<left || v->v[0]>right || v->v[1]<top || v->v[1]>bottom){
        bad_points++;this_bad++;
        if(v->v[0]<-BW || v->v[0]>2*BW || v->v[1]<0 || v->v[1]>=MAXHEIGHT)this_wild=1;	/* past the tables and the bands */
    }
}
static int whole_model_seen;
void __real_D_PolysetDraw(void);
void __real_D_PolysetDrawFinalVerts(finalvert_t *v,int n);
void __wrap_D_PolysetDrawFinalVerts(finalvert_t *v,int n)
{
    int i;
    for(i=0;i<n;i++)judge(v+i);
    if(!this_wild)__real_D_PolysetDrawFinalVerts(v,n);
}
void __wrap_D_PolysetDraw(void)
{
    int i,k;
    if(currententity->trivial_accept){
        for(i=0;i<r_anumverts;i++){
            const finalvert_t *v=&r_affinetridesc.pfinalverts[i];
            judge(v);
            if(v->v[5]<=0 || v->v[5]>=0x7fffffff/5+1)this_near=1;		/* behind the eye, or nearer than the near plane */
        }
        whole_model_seen++;
    }else for(i=0;i<r_affinetridesc.numtriangles;i++)for(k=0;k<3;k++)
        judge(&r_affinetridesc.pfinalverts[r_affinetridesc.ptriangles[i].vertindex[k]]);
    if(!this_wild)__real_D_PolysetDraw();
}

static void fill(void)
{
#ifndef EXACT
    int i;
    memset(pixels_all,0,sizeof(pixels_all));for(i=0;i<ROWS*BW;i++)depths_all[i]=LOW;
#endif
}
static int lines=1;					/* 2: every second row of the buffer (the two-eye view) */
static pixel_t *first_pixel;
static void inside(int wall)
{
    int u,v;
    for(v=top;v<bottom;v++){
        short *z=d_pzbuffer+v*BW;
        for(u=left;u<right;u++)z[u]=(short)wall;
        memset(d_viewbuffer+v*screenwidth+left,0,right-left);
    }
}
/* every byte outside the picture's rectangle as it was; put back when not */
static long outside_bytes(void)
{
    long bad=0;
#ifndef EXACT
    static const pixel_t none[BW];static short low[BW];int r,u;
    if(low[0]!=LOW)for(u=0;u<BW;u++)low[u]=LOW;
    for(r=0;r<ROWS;r++){
        /* the picture's row this row of the buffer is, or -1 */
        long off=(pixels_all+r*BW)-first_pixel;
        int v=off>=0 && off%(BW*lines)==0?(int)(off/(BW*lines)):-1;
        const pixel_t *p=pixels_all+r*BW;const short *z=depths_all+r*BW;int zv=r-BAND;
        int in=v>=top && v<bottom,zin=zv>=top && zv<bottom;
        if(in?memcmp(p,none,left) || memcmp(p+right,none,BW-right):memcmp(p,none,BW))
            for(u=0;u<BW;u++)if(p[u] && !(in && u>=left && u<right))bad++;
        if(zin?memcmp(z,low,2*left) || memcmp(z+right,low,2*(BW-right)):memcmp(z,low,2*BW))
            for(u=0;u<BW;u++)if(z[u]!=LOW && !(zin && u>=left && u<right))bad++;
    }
    if(bad)fill();
#endif
    return bad;
}

/* ---- a view ---- */
static void picture(void)
{
    static const int kinds[][4]={	/* left, top, width, height: full view, with its bars, the longest, the water's, smaller ones */
        {0,0,320,200},{0,0,320,152},{0,0,320,152},{0,0,320,256},{0,0,320,208},{0,24,320,152},{0,20,320,160},
        {16,8,288,136},{40,18,240,114},{112,52,96,46},{80,38,160,76},{0,0,320,140},{32,0,256,256},{8,2,304,148}};
    const int *k=kinds[roll(sizeof(kinds)/sizeof(kinds[0]))];
    float fov=roll(4)?90:between(20,150),aspect=roll(2)?1:roll(2)?.8333f:1.2f;int i;
    fill();
    left=k[0];top=k[1];right=left+k[2];bottom=top+k[3];lines=1;
#ifndef EXACT
    if(!roll(12)){lines=2;top>>=1;bottom=top+(k[3]>>1);aspect*=.5f;}	/* the two-eye view: half the rows, every second one */
    first_pixel=d_viewbuffer=pixels+(lines==2 && roll(2)?BW:0);
#endif
    screenwidth=BW*lines;
    r_refdef.vrect.x=left;r_refdef.vrect.y=top;r_refdef.vrect.width=right-left;r_refdef.vrect.height=bottom-top;
    r_refdef.vrectright=right;r_refdef.vrectbottom=bottom;r_refdef.aliasvrect=r_refdef.vrect;
    r_refdef.aliasvrectright=right;r_refdef.aliasvrectbottom=bottom;
    r_refdef.fvrectx=left;r_refdef.fvrecty=top;r_refdef.fvrectright=right;r_refdef.fvrectbottom=bottom;
    xcenter=(right-left)*.5f+left-.5f;ycenter=(bottom-top)*.5f+top-.5f;
    xscale=(right-left)/(2*tan(fov*M_PI/360));yscale=xscale*aspect;
    aliasxcenter=xcenter;aliasycenter=ycenter;aliasxscale=xscale;aliasyscale=yscale;
#ifdef EXACT
    /* the picture's rows alone, its last row the end of the block, and its first the start */
    free(pixels);free(depths);
    pixels=malloc(bottom*BW);depths=malloc(bottom*BW*sizeof(short));assert(pixels && depths);
    d_viewbuffer=pixels;
    memset(pixels,0,bottom*BW);for(i=0;i<bottom*BW;i++)depths[i]=LOW;
#endif
    d_pzbuffer=depths;
    for(i=0;i<MAXHEIGHT;i++){d_scantable[i]=i*screenwidth;zspantable[i]=depths+i*BW;}
}

int main(int argc,char **argv)
{
    long views,n,drawn=0,culled=0,forced=0,hands=0,undone=0,said_in=0,switches=0,talks=0,boxed_bad=0,near_boxed=0;
    int people,i;static entity_t body;alight_t light;vec3_t lv={-.6f,.64f,.48f};
    unsigned long long seed;
    assert(argc==5);
    seed=strtoull(argv[1],NULL,10);views=atol(argv[2]);people=atoi(argv[4]);assert(people<=PEOPLE);
    state=seed*1000003ULL+12345;
    for(i=0;i<16384;i++)cmap[i]=(byte)(1+i%255);
    for(i=0;i<people;i++)person(argv[3],i);
    for(i=0;i<THINGS;i++)thing();
    R_AliasTalkLevel=talk_level;R_AliasTalkRigid=talk_rigid;R_AliasTalkApply=talk_apply;R_AliasTalkApply16=talk_apply16;
    R_AliasTorsoLayer=torso_layer;
    picture();
    aw_rigidhead.value=1;aw_pose16.value=0;
    light.plightvec=lv;
    for(n=0;n<views;n++){
        static int posed_with=-1;int made,switched;
        thing_t *t;int mode,asked,frame,k,before,wall;float d,u,v,mid;vec3_t angles,eye,at;long bytes;
        static struct {int thing,frame,layer,root,talk;} shown[40];int one=roll(40);
        if(!roll(40))picture();
        /* the settings change between two draws, with no release of the kept poses */
        if(!roll(50)){aw_rigidhead.value=(float)!aw_rigidhead.value;switches++;}
        if(!roll(70)){aw_pose16.value=(float)!aw_pose16.value;switches++;}
        if(!roll(600))R_AliasPoseCacheRelease();
        if(&aw_alias_behind)aw_alias_behind.value=(float)(roll(8)!=0);
        /* 40 poses of several models in turn, more than the cache keeps; now and then one gives way to another */
        if(n<40 || !roll(8)){
            one=n<40?n:one;
            shown[one].thing=roll(6)?roll(people):people+roll(THINGS);t=&things[shown[one].thing];
            shown[one].frame=roll(t->frames);
            shown[one].talk=t->people && !roll(5)?1+roll(roll(3)?3:8):0;
            shown[one].layer=t->people && !roll(6)?roll(t->frames):-1;shown[one].root=roll(2)?2:roll(29);
        }
        if(roll(3))one%=12;				/* most often the same few: drawn from the cache */
        t=&things[shown[one].thing];frame=shown[one].frame;talking=shown[one].talk;layer=shown[one].layer;layer_root=shown[one].root;
        if(t->people && talking && !roll(3))talking=0;	/* the same pose with the mouth shut, and then speaking */
        lost=!roll(8);if(talking){new_moves(t->nv);talks++;}
        for(k=0;k<3;k++)axis_scale[k]=roll(3)?1:between(.7f,1.4f);
        memset(&body,0,sizeof(body));body.model=&t->model;body.colormap=cmap;body.frame=frame;
        body.angles[YAW]=between(-180,180);if(!roll(3)){body.angles[PITCH]=between(-90,90);body.angles[ROLL]=between(-180,180);}
        /* the view: any direction; the body where its middle falls on a place of the picture, mostly near an edge */
        angles[YAW]=between(-180,180);angles[PITCH]=between(-80,80);angles[ROLL]=roll(4)?0:between(-20,20);
        AngleVectors(angles,vpn,vright,vup);
        for(k=0;k<3;k++)eye[k]=between(-3000,3000);
        d=exp(between(log(t->people?25:6),log(t->people?900:500)));
        u=roll(2)?between(left,right):roll(2)?left+between(-20,60):right-between(-20,60);
        v=roll(2)?between(top,bottom):roll(2)?top+between(-20,60):bottom-between(-20,60);
        mid=t->people?32:0;
        for(k=0;k<3;k++)at[k]=eye[k]+d*(vpn[k]+(u-xcenter)/xscale*vright[k]-(v-ycenter)/yscale*vup[k]);
        at[2]-=mid;
        VectorCopy(at,body.origin);VectorSubtract(eye,body.origin,modelorg);
        light.ambientlight=roll(129);light.shadelight=roll(193-light.ambientlight);
        r_aliastransition=roll(3)?0:roll(2)?between(20,400):1e9f;r_recursiveaffinetriangles=roll(4)!=0;
        mode=roll(12);			/* 0: said to be inside whatever its box; 1: the first-person model, its answer a stale one */
        wall=roll(4)?LOW:(int)(32768/d*between(.3f,1.3f));if(wall>32000)wall=32000;
        inside(wall);
        before=&aw_alias_accept_undone?aw_alias_accept_undone:0;made=aw_pose_misses;
        switched=(aw_rigidhead.value!=0)+2*(aw_pose16.value!=0)!=posed_with;
        this_bad=this_near=this_wild=whole_model_seen=0;
        currententity=&body;
        if(mode==1){cl.viewent=body;currententity=&cl.viewent;cl.viewent.trivial_accept=asked=roll(4);hands++;}
        else if(mode==0){asked=body.trivial_accept=roll(2)?3:1;forced++;}
        else if(!R_AliasCheckBBox()){culled++;continue;}
        else asked=currententity->trivial_accept;
        sprintf(what,"seed %llu view %ld: model %d frame %d torso %d/%d talk %d, aw_rigidhead %d, aw_pose16 %d, mode %d, said %d, picture %d..%d x %d..%d, rows x%d",
                seed,n,(int)(t-things),frame,layer,layer_root,talking,(int)aw_rigidhead.value,(int)aw_pose16.value,mode,asked,left,right,top,bottom,lines);
        R_AliasDrawModel(&light);drawn++;
        if(t->people)posed_with=(aw_rigidhead.value!=0)+2*(aw_pose16.value!=0);
        said_in+=mode>1 && asked;
        if(mode>1 && asked){
            /* why a box was believed: 0 a thing's own, 1 a thing's false one, 2 a pose not kept, 3 the first draw after a
             * switch, 4 a kept pose, now speaking, 5 a kept pose as it was */
            int why=!t->people?t->wrong:switched?3:aw_pose_misses!=made?2:talking?4:5;
            believed[why]++;
            if(this_bad || (&aw_alias_accept_undone && aw_alias_accept_undone!=before)){
                false_box[why]++;
                if((!why || why==5) && false_box[why]<4)printf("  a box that should hold its points: %s\n",what);
            }
        }
        if(currententity->trivial_accept)unclipped++;else clipped++;
        if(&aw_alias_accept_undone && aw_alias_accept_undone!=before)undone++,boxed_bad+=mode>1;
        if(this_near){
            near_draws++;near_boxed+=mode>1;
            if(mode>1 && near_boxed<8 && !this_bad && !outside_bytes()){
                /* the same draw the clipped way: how much of the picture is not the same */
                static pixel_t was[BH*BW];int x,y,differ=0,places=0;
                for(y=top;y<bottom;y++)memcpy(was+y*BW,d_viewbuffer+y*screenwidth,BW);
                inside(wall);currententity->trivial_accept=0;R_AliasDrawModel(&light);
                for(y=top;y<bottom;y++)for(x=left;x<right;x++){
                    places+=was[y*BW+x] || d_viewbuffer[y*screenwidth+x];differ+=was[y*BW+x]!=d_viewbuffer[y*screenwidth+x];}
                printf("  a point nearer than the near plane, drawn unclipped (why %s): %d of %d places differ from the clipped way: %s\n",
                       !t->people?t->wrong?"a thing's false box":"a thing's own box":switched?"a switch":aw_pose_misses!=made?"a pose not kept":talking?"speaking":"kept",differ,places,what);
            }
        }
        if(this_bad){bad_draws++;tell("a point outside");}
        if(this_wild)wild++;
        bytes=outside_bytes();
        if(bytes){bad_bytes+=bytes;sprintf(what+strlen(what),", %ld places written",bytes);tell("written outside");}
    }
    printf("seed %llu: %ld views, %ld not drawn, %ld drawn (%ld unclipped, %ld clipped), box said inside %ld, undone by the points %ld "
           "(%ld after the box), forced %ld, first person %ld, switches %ld, speaking %ld, kept poses %d hit %d made %d own grids; points judged %ld; "
           "OUTSIDE: %ld points in %ld draws (%ld of them too far to draw here), %ld places written; nearer than the near plane unclipped: %ld draws, %ld after the box\n",
           seed,views,culled,drawn,unclipped,clipped,said_in,undone,boxed_bad,forced,hands,switches,talks,aw_pose_hits,aw_pose_misses,
           &aw_pose_regridded?aw_pose_regridded:-1,checked_points,bad_points,bad_draws,wild,bad_bytes,near_draws,near_boxed);
    printf("  box said inside, points outside (found by the point check, or drawn so without it): a thing's own box %ld of %ld, "
           "a false one %ld of %ld, a pose not kept %ld of %ld, first after a switch %ld of %ld, kept and speaking %ld of %ld, kept as it was %ld of %ld\n",
           false_box[0],believed[0],false_box[1],believed[1],false_box[2],believed[2],false_box[3],believed[3],false_box[4],believed[4],false_box[5],believed[5]);
    return bad_points || bad_bytes?1:0;
}
