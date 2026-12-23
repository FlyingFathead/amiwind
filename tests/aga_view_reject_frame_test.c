/* SPDX-License-Identifier: GPL-2.0-or-later */
/* HEART-CHAMBER-FPS-NO-FOG-75: whole frames of a room packed with brush models, drawn by the real renderer (r_bsp.c,
 * r_draw.c, r_edge.c, d_edge.c, d_scan.c) with the view reject (aw_view_reject, r_bsp.c R_FaceSkipped) off and on.
 * Barrels, planks and crates turned at random stand in a tiled room, many of them across a side of the view or
 * outside it: some lie in one leaf (R_RenderFace), some are cut by the leaves (R_RenderBmodelFace). Every model is
 * clipped against all four sides, as a box that crosses them all. One view in three also runs the far test with
 * its depth inside the room, one in three with the detail step too. Checked for every view:
 *  - the faces reaching the clipper are fewer with the reject on (it leaves faces out);
 *  - the edge records and the surface records are the same, field by field, and so are the rows of new and ending edges;
 *  - every pixel and every depth value is the same.
 * Only the textures are made here: D_CacheSurface below hands out noise, one of eight sheets per face. */
#include "quakedef.h"
#include "r_local.h"
#include "d_local.h"
#include <assert.h>

#define W 320
#define H 200
#define MODELS 180
#define FACES 8192
#define EDGES 32768
#define LEAVES 6
#define TILES 6

extern mplane_t screenedge[4];
extern cvar_t aw_edge_hint,aw_span_skip,aw_view_reject;
extern espan_t *span_p;
extern int d_minmip;
extern float d_scalemip[MIPLEVELS-1],scale_for_mip;

entity_t cl_entities[MAX_EDICTS];
static model_t models[MODELS],room;
static surf_t surf_pool[FACES],surf_kept[FACES];
static edge_t edge_pool[EDGES],edge_kept[EDGES];
static byte pixels[2][W*H];static short depths[2][W*H];
static texture_t texture;
static mnode_t nodes[LEAVES-1];static mplane_t cuts[LEAVES-1];static mleaf_t leaves[LEAVES];
static struct{surfcache_t head;byte rest[256*256+64];}sheets[8];
static int narrow;      /* D_DrawSpans8 for this view; the game's own drawer is D_DrawSpans16 (d_subdiv16 1) */

static unsigned seed=20261222u;
static int roll(int n){seed=seed*1664525u+1013904223u;return (int)((seed>>8)%(unsigned)n);}
static float span_of(float a,float b){return a+(b-a)*(float)roll(10001)/10000.0f;}

surfcache_t *D_CacheSurface(msurface_t *f,int mip){
 surfcache_t *c=&sheets[(f-currententity->model->surfaces+(currententity-cl_entities))&7].head;
 assert((f->extents[0]>>mip)<=256 && (f->extents[1]>>mip)<=256);
 c->width=256;return c;
}
void S_ExtraUpdate(void){}
/* the sky and the sea: other files', not reached by this scene; the far test's planes are set here per model */
byte *r_skysource;int r_skymade,r_backgroundsky,aw_far_faces;drawsurf_t r_drawsurf;
float aw_far_depth[4],aw_far_down[4],aw_far_view[4],aw_far_detail_pixels=2;
void R_MakeSky(void){assert(0);}
void D_DrawSkyScans8(espan_t *s){assert(0);}
int AW_SeaLevelEnabled(void){return 1;}
int AW_NodeVisible(short *bounds){return 1;}
/* the sprite trees' land mask (d_sprite.c, TREE-VIEW-FLOAT-38): this scene has no sprite, so the mask stays off */
byte *d_flora_land;
void D_FloraLandSpans(const espan_t *span){assert(0);}
void D_FloraLandBegin(int enabled){assert(!enabled);}
void Sys_Error(char *f,...){assert(!"Sys_Error");}
void Con_Printf(char *f,...){assert(!"Con_Printf");}

/* one face: count points in order round it, seen from outside clockwise; edges shared through the model's table */
static void face(model_t *m,const int *point,int count){
 msurface_t *f=&m->surfaces[m->numsurfaces++];mplane_t *p=&m->planes[m->numplanes++];mtexinfo_t *t=&m->texinfo[m->numtexinfo++];
 vec3_t a,b;float lo[2]={1e9f,1e9f},hi[2]={-1e9f,-1e9f};int i,j,k;
 f->plane=p;f->texinfo=t;f->firstedge=m->numsurfedges;f->numedges=count;t->texture=&texture;t->mipadjust=1;
 VectorSubtract(m->vertexes[point[0]].position,m->vertexes[point[1]].position,a);
 VectorSubtract(m->vertexes[point[2]].position,m->vertexes[point[1]].position,b);
 CrossProduct(a,b,p->normal);VectorNormalize(p->normal);
 p->dist=DotProduct(p->normal,m->vertexes[point[0]].position);p->type=PLANE_ANYZ;
 VectorNormalize(a);VectorCopy(a,t->vecs[0]);CrossProduct(p->normal,a,t->vecs[1]);
 for(i=0;i<count;i++){
  int from=point[i],to=point[(i+1)%count];
  for(k=1;k<m->numedges;k++)if((m->edges[k].v[0]==from && m->edges[k].v[1]==to) || (m->edges[k].v[0]==to && m->edges[k].v[1]==from))break;
  if(k==m->numedges){m->edges[k].v[0]=from;m->edges[k].v[1]=to;m->numedges++;}
  m->surfedges[m->numsurfedges++]=m->edges[k].v[0]==from?k:-k;
  for(j=0;j<2;j++){float s=DotProduct(m->vertexes[from].position,t->vecs[j]);if(s<lo[j])lo[j]=s;if(s>hi[j])hi[j]=s;}
 }
 for(j=0;j<2;j++){int a16=(int)floor(lo[j]/16),b16=(int)ceil(hi[j]/16);f->texturemins[j]=a16*16;f->extents[j]=(b16-a16)*16;}
}
static void room_for(model_t *m,int points,int faces,int corners){
 m->vertexes=calloc(points,sizeof(mvertex_t));m->edges=calloc(corners+1,sizeof(medge_t));m->surfedges=calloc(corners,sizeof(int));
 m->surfaces=calloc(faces,sizeof(msurface_t));m->planes=calloc(faces,sizeof(mplane_t));m->texinfo=calloc(faces,sizeof(mtexinfo_t));
 m->numedges=1;
}
/* an upright piece with n sides: a barrel (8), a plank or a crate (4) */
static void piece(model_t *m,int n,float x,float y,float z,float rx,float ry,float tall){
 int first=m->numvertexes,i,ring[12];float turn=span_of(0,6.28f);
 for(i=0;i<2*n;i++){float at=turn+6.2831853f*(i%n)/n,*v=m->vertexes[m->numvertexes++].position;v[0]=x+rx*cos(at);v[1]=y+ry*sin(at);v[2]=i<n?z:z+tall;}
 for(i=0;i<n;i++){int q[4];q[0]=first+i;q[1]=first+n+i;q[2]=first+n+(i+1)%n;q[3]=first+(i+1)%n;face(m,q,4);}
 for(i=0;i<n;i++)ring[i]=first+n+n-1-i;
 face(m,ring,n);
 for(i=0;i<n;i++)ring[i]=first+i;
 face(m,ring,n);
}
static void tiles(void){
 /* the inside of a box of 384 units, 6 x 6 tiles a side */
 int side,i,j;room_for(&room,6*(TILES+1)*(TILES+1),6*TILES*TILES,24*TILES*TILES);
 for(side=0;side<6;side++){
  int axis=side/2,first=room.numvertexes;
  for(i=0;i<=TILES;i++)for(j=0;j<=TILES;j++){float *v=room.vertexes[room.numvertexes++].position;
   v[axis]=side&1?192:-192;v[(axis+1)%3]=-192+64*i;v[(axis+2)%3]=-192+64*j;}
  for(i=0;i<TILES;i++)for(j=0;j<TILES;j++){int q[4],k=first+i*(TILES+1)+j,t;
   q[0]=k;q[1]=k+1;q[2]=k+TILES+2;q[3]=k+TILES+1;
   if(side&1){t=q[1];q[1]=q[3];q[3]=t;}
   face(&room,q,4);}
 }
 room.edgecache=calloc(room.numedges,sizeof(unsigned));room.edgecache_count=room.numedges;
}
static void scene(void){
 int i,j,n;
 strcpy(texture.name,"plank");tiles();cl_entities[0].model=&room;
 view_clipplanes[0].leftedge=true;view_clipplanes[1].rightedge=true;     /* as R_Init */
 for(i=0;i<8;i++){byte *noise=sheets[i].head.data;for(j=0;j<256*256;j++)noise[j]=roll(256);}
 for(i=0;i<LEAVES-1;i++){
  cuts[i].normal[0]=1;cuts[i].type=PLANE_X;cuts[i].dist=-128+64*i;nodes[i].plane=&cuts[i];nodes[i].contents=0;
  nodes[i].children[0]=i+1<LEAVES-1?&nodes[i+1]:(mnode_t *)&leaves[i+1];nodes[i].children[1]=(mnode_t *)&leaves[i];
 }
 for(i=0;i<LEAVES;i++)leaves[i].contents=CONTENTS_EMPTY;
 for(i=0;i<MODELS;i++){
  model_t *m=&models[i];entity_t *e=&cl_entities[i+1];int pieces=2+roll(4),cut=i%3!=0;
  room_for(m,pieces*24,pieces*14,pieces*96);
  for(j=0;j<pieces;j++){n=roll(3)?4:7+roll(4);piece(m,n,span_of(-28,28),span_of(-28,28),span_of(-30,10),span_of(3,20),span_of(3,20),span_of(6,50));}
  m->nummodelsurfaces=m->numsurfaces;e->model=m;
  e->origin[0]=span_of(-170,170);e->origin[1]=span_of(-170,170);e->origin[2]=span_of(-160,-60);
  if(i%4)e->angles[1]=span_of(0,360);
  if(i%5==0){e->angles[0]=span_of(-30,30);e->angles[2]=span_of(-30,30);}
  for(j=0;j<LEAVES-1 && e->origin[0]>cuts[j].dist;j++);
  e->topnode=cut?&nodes[0]:(mnode_t *)&leaves[j];
 }
}
static void leaf_keys(mnode_t *n){
 int side;if(n->contents<0){((mleaf_t *)n)->key=r_currentkey++;return;}
 side=r_origin[0]<n->plane->dist;leaf_keys(n->children[side]);leaf_keys(n->children[!side]);
}
static void camera(void){
 vec3_t angles;float v=(float)H/W,round=span_of(0,6.28f);int i;
 r_refdef.vrect.x=r_refdef.vrect.y=0;r_refdef.vrect.width=W;r_refdef.vrect.height=H;r_refdef.vrectright=W;r_refdef.vrectbottom=H;
 r_refdef.fvrectx_adj=-0.5f;r_refdef.fvrecty_adj=-0.5f;r_refdef.fvrectright_adj=W-0.5f;r_refdef.fvrectbottom_adj=H-0.5f;
 r_refdef.vrect_x_adj_shift20=(1<<19)-1;r_refdef.vrectright_adj_shift20=(W<<20)+(1<<19)-1;
 xcenter=W*0.5f-0.5f;ycenter=H*0.5f-0.5f;xscale=yscale=W*0.5f;xscaleinv=yscaleinv=1/xscale;
 screenedge[0].normal[0]=-1;screenedge[1].normal[0]=1;screenedge[2].normal[1]=-1/v;screenedge[3].normal[1]=1/v;
 for(i=0;i<4;i++){screenedge[i].normal[2]=1;VectorNormalize(screenedge[i].normal);}
 /* from the room's edge across the pile, sometimes from its middle, turned so that many models lie across a side */
 r_origin[0]=(roll(4)?165:40)*cos(round);r_origin[1]=165*sin(round);r_origin[2]=span_of(-120,60);
 angles[0]=span_of(-25,45);angles[1]=180+round*57.29578f+span_of(-70,70);angles[2]=0;AngleVectors(angles,vpn,vright,vup);
 VectorCopy(r_origin,modelorg);VectorCopy(vpn,base_vpn);VectorCopy(vright,base_vright);VectorCopy(vup,base_vup);VectorCopy(modelorg,base_modelorg);
}
/* the far test's planes in the model's space, as aw_fog.c AW_FarPassBegin sets them for a large room */
static void far_pass(int faces,float depth){
 int i;
 aw_far_faces=faces;
 for(i=0;i<3;i++){aw_far_depth[i]=aw_far_view[i]=vpn[i];aw_far_down[i]=0;}
 aw_far_view[3]=DotProduct(modelorg,vpn);aw_far_depth[3]=aw_far_view[3]+depth;aw_far_down[3]=1e30f;
}
/* as r_main.c R_EdgeDrawing and R_DrawBEntitiesOnList send a frame's faces; FAR: the far test's bits */
static void emit(int far,float depth){
 int i;
 r_edges=edge_pool;r_numallocatededges=EDGES;surfaces=surf_pool;surf_max=&surf_pool[FACES];
 r_framecount++;r_visframecount=r_framecount;
 for(i=0;i<LEAVES;i++)leaves[i].visframe=r_visframecount;
 for(i=0;i<LEAVES-1;i++)nodes[i].visframe=r_visframecount;
 R_TransformFrustum();R_BeginEdgeFrame();
 leaf_keys(&nodes[0]);
 currententity=&cl_entities[0];insubmodel=false;r_pcurrentvertbase=room.vertexes;
 for(i=0;i<room.numsurfaces;i++)if(DotProduct(modelorg,room.surfaces[i].plane->normal)>room.surfaces[i].plane->dist)R_RenderFace(&room.surfaces[i],15);
 insubmodel=true;
 for(i=1;i<=MODELS;i++){
  currententity=&cl_entities[i];VectorCopy(currententity->origin,r_entorigin);VectorSubtract(r_origin,r_entorigin,modelorg);
  r_pcurrentvertbase=currententity->model->vertexes;R_RotateBmodel();
  far_pass(far,depth);
  if(currententity->topnode->contents>=0){r_clipflags=15;R_DrawSolidClippedSubmodelPolygo(currententity->model);}
  else R_DrawSubmodelPolygons(currententity->model,15);
  aw_far_faces=0;
  VectorCopy(base_vpn,vpn);VectorCopy(base_vup,vup);VectorCopy(base_vright,vright);VectorCopy(base_modelorg,modelorg);R_TransformFrustum();
 }
 insubmodel=false;assert(!r_outofsurfaces && !r_outofedges && edge_p<edge_max && surface_p<surf_max);
}
static void draw(int into){
 memset(pixels[into],0,W*H);memset(depths[into],0,sizeof(depths[into]));
 d_viewbuffer=pixels[into];screenwidth=W;d_pzbuffer=depths[into];d_zwidth=W;d_zrowbytes=W*2;d_drawspans=narrow?D_DrawSpans8:D_DrawSpans16;
 R_ScanEdges();
}
/* the rows as edge numbers: the first of each row, then each edge's right neighbour; the ending rows the same way */
static int rows[2][2*H+2*EDGES];
static int number(edge_t *e){return e?(int)(e-r_edges):-1;}
static void keep_rows(int into){
 int i,n=edge_p-r_edges;
 for(i=0;i<H;i++){rows[into][i]=number(newedges[i]);rows[into][H+i]=number(removeedges[i]);}
 for(i=0;i<n;i++){rows[into][2*H+i]=number(r_edges[i].next);rows[into][2*H+EDGES+i]=number(r_edges[i].nextremove);}
}
/* the records a frame posted, kept before the scan moves them, then compared field by field with the next frame's */
static void keep_records(int edges,int surfs){
 memcpy(edge_kept,edge_pool,edges*sizeof(edge_t));memcpy(surf_kept,surf_pool,surfs*sizeof(surf_t));
}
static void same_records(int edges,int surfs){
 int i;
 for(i=0;i<edges;i++){
  edge_t *a=&edge_kept[i],*b=&edge_pool[i];
  assert(a->u==b->u && a->u_step==b->u_step && a->surfs[0]==b->surfs[0] && a->surfs[1]==b->surfs[1]);
  assert(a->nearzi==b->nearzi && a->owner==b->owner);
 }
 for(i=1;i<surfs;i++){
  surf_t *a=&surf_kept[i],*b=&surf_pool[i];
  assert(a->data==b->data && a->entity==b->entity && a->key==b->key && a->flags==b->flags && a->insubmodel==b->insubmodel);
  assert(a->nearzi==b->nearzi && a->d_ziorigin==b->d_ziorigin && a->d_zistepu==b->d_zistepu && a->d_zistepv==b->d_zistepv);
 }
}
int main(void){
 int view,views=96,i,edges,surfs;long sent_off=0,sent_on=0,posted=0,lit;
 scene();d_minmip=0;d_scalemip[0]=0.6f;d_scalemip[1]=0.3f;d_scalemip[2]=0.15f;scale_for_mip=xscale;
 assert(!strcmp(aw_view_reject.name,"aw_view_reject") && !strcmp(aw_view_reject.string,"1") && aw_view_reject.archive);
 aw_edge_hint.value=1;aw_span_skip.value=1;          /* the game's defaults */
 for(view=0;view<views;view++){
  int far=view%3==0?0:view%3==1?1:3;float depth=span_of(80,400);
  camera();scale_for_mip=xscale;narrow=view&1;
  aw_view_reject.value=0;c_faceclip=0;emit(far,depth);keep_rows(0);sent_off+=c_faceclip;
  edges=edge_p-r_edges;surfs=surface_p-surfaces;keep_records(edges,surfs);draw(0);
  for(lit=i=0;i<W*H;i++)lit+=depths[0][i]>0;
  assert(lit>W*H*9/10);     /* the room is closed: the picture is full */
  aw_view_reject.value=1;c_faceclip=0;emit(far,depth);keep_rows(1);sent_on+=c_faceclip;
  assert(edge_p-r_edges==edges && surface_p-surfaces==surfs);
  same_records(edges,surfs);posted+=surfs;
  assert(!memcmp(rows[0],rows[1],sizeof(rows[0])));
  draw(1);
  assert(!memcmp(pixels[0],pixels[1],sizeof(pixels[0])) && !memcmp(depths[0],depths[1],sizeof(depths[0])));
 }
 printf("%d views: faces and pieces to the clipper %ld with the reject off, %ld on (%ld left out); %ld surfaces posted, the same\n",
        views,sent_off,sent_on,sent_off-sent_on,posted);
 assert(sent_on<sent_off && (sent_off-sent_on)*4>sent_off);     /* it leaves out a good share */
 return 0;
}
