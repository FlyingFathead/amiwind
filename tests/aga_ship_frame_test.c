/* SPDX-License-Identifier: GPL-2.0-or-later */
/* PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73: whole frames of a cabin packed with brush models, drawn by the real
 * renderer (r_bsp.c, r_draw.c, r_edge.c, d_edge.c, d_scan.c) with a drawing switch off and on. Barrels, planks and
 * crates turned at random stand in a tiled room: some lie in one leaf (R_RenderFace, all their faces one key), some are
 * cut by the leaves (R_RenderBmodelFace, a key per piece). Checked for every view:
 *  - the rows of new edges hold the same edges in the same order, and so do the rows of ending edges;
 *  - every pixel and every depth value is the same;
 *  - a switch changed in the middle of a frame counts from the next frame on;
 *  - the span switch on, alone and with the edge switch: again every pixel and every depth value.
 * Only the textures are made here: D_CacheSurface below hands out noise, one of eight sheets per face.
 * With SHIP_SCENE_ONLY the scene, its camera and emit() serve another test (aga_face_use_test.c), which brings its own
 * Con_Printf and main. */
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
extern cvar_t aw_edge_hint,aw_span_skip;
extern espan_t *span_p;
extern int d_minmip;
extern float d_scalemip[MIPLEVELS-1],scale_for_mip;

entity_t cl_entities[MAX_EDICTS];
static model_t models[MODELS],room;
static surf_t surf_pool[FACES];
static edge_t edge_pool[EDGES];
static byte pixels[2][W*H];static short depths[2][W*H];
static texture_t texture;
static mnode_t nodes[LEAVES-1];static mplane_t cuts[LEAVES-1];static mleaf_t leaves[LEAVES];
static struct{surfcache_t head;byte rest[256*256+64];}sheets[8];
static int crowd=MODELS; /* the models of this view: the first ones of the scene */
static int narrow;      /* D_DrawSpans8 for this view; the game's own drawer is D_DrawSpans16 (d_subdiv16 1) */
static long surfaces_drawn,edges_drawn,steps_left,steps_near;

static unsigned seed=20260907u;
static int roll(int n){seed=seed*1664525u+1013904223u;return (int)((seed>>8)%(unsigned)n);}
static float span_of(float a,float b){return a+(b-a)*(float)roll(10001)/10000.0f;}

surfcache_t *D_CacheSurface(msurface_t *f,int mip){
 surfcache_t *c=&sheets[(f-currententity->model->surfaces+(currententity-cl_entities))&7].head;
 assert((f->extents[0]>>mip)<=256 && (f->extents[1]>>mip)<=256);
 c->width=256;return c;
}
static int updates;     /* R_ScanEdges calls it when it draws a full span list in the middle of a view */
void S_ExtraUpdate(void){updates++;}
/* the sky, the fog's far tests and the sea: other files', none of them reached by this scene */
byte *r_skysource;int r_skymade,r_backgroundsky,aw_far_faces;drawsurf_t r_drawsurf;
float aw_far_depth[4],aw_far_down[4],aw_far_view[4],aw_far_detail_pixels;
void R_MakeSky(void){assert(0);}
void D_DrawSkyScans8(espan_t *s){assert(0);}
int AW_SeaLevelEnabled(void){return 1;}
int AW_NodeVisible(short *bounds){return 1;}
/* the sprite trees' land mask (d_sprite.c, TREE-VIEW-FLOAT-38): this scene has no sprite, so the mask stays off */
byte *d_flora_land;
void D_FloraLandSpans(const espan_t *span){assert(0);}
void D_FloraLandBegin(int enabled){assert(!enabled);}
void Sys_Error(char *f,...){assert(!"Sys_Error");}
#ifndef SHIP_SCENE_ONLY
void Con_Printf(char *f,...){assert(!"Con_Printf");}
#endif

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
 /* from the room's edge across the pile, sometimes from its middle */
 r_origin[0]=(roll(4)?165:40)*cos(round);r_origin[1]=165*sin(round);r_origin[2]=span_of(-120,60);
 angles[0]=span_of(-10,35);angles[1]=180+round*57.29578f+span_of(-35,35);angles[2]=0;AngleVectors(angles,vpn,vright,vup);
 VectorCopy(r_origin,modelorg);VectorCopy(vpn,base_vpn);VectorCopy(vright,base_vright);VectorCopy(vup,base_vup);VectorCopy(modelorg,base_modelorg);
}
/* as r_main.c R_EdgeDrawing and R_DrawBEntitiesOnList send a frame's faces; flip: the setting changes half way */
static void emit(cvar_t *flip){
 int i;
 r_edges=edge_pool;r_numallocatededges=EDGES;surfaces=surf_pool;surf_max=&surf_pool[FACES];r_framecount++;r_visframecount=r_framecount;
 for(i=0;i<LEAVES;i++)leaves[i].visframe=r_visframecount;
 for(i=0;i<LEAVES-1;i++)nodes[i].visframe=r_visframecount;
 R_TransformFrustum();R_BeginEdgeFrame();
 leaf_keys(&nodes[0]);
 currententity=&cl_entities[0];insubmodel=false;r_pcurrentvertbase=room.vertexes;
 for(i=0;i<room.numsurfaces;i++)if(DotProduct(modelorg,room.surfaces[i].plane->normal)>room.surfaces[i].plane->dist)R_RenderFace(&room.surfaces[i],15);
 insubmodel=true;
 for(i=1;i<=crowd;i++){
  if(flip && i==MODELS/2)flip->value=!flip->value;
  currententity=&cl_entities[i];VectorCopy(currententity->origin,r_entorigin);VectorSubtract(r_origin,r_entorigin,modelorg);
  r_pcurrentvertbase=currententity->model->vertexes;R_RotateBmodel();
  if(currententity->topnode->contents>=0){r_clipflags=15;R_DrawSolidClippedSubmodelPolygo(currententity->model);}
  else R_DrawSubmodelPolygons(currententity->model,15);
  VectorCopy(base_vpn,vpn);VectorCopy(base_vup,vup);VectorCopy(base_vright,vright);VectorCopy(base_modelorg,modelorg);R_TransformFrustum();
 }
 insubmodel=false;assert(!r_outofsurfaces && !r_outofedges && edge_p<edge_max && surface_p<surf_max);
}
static void draw(int into){
 memset(pixels[into],0,W*H);memset(depths[into],0,sizeof(depths[into]));
 d_viewbuffer=pixels[into];screenwidth=W;d_pzbuffer=depths[into];d_zwidth=W;d_zrowbytes=W*2;d_drawspans=narrow?D_DrawSpans8:D_DrawSpans16;
 R_ScanEdges();
}
#ifndef SHIP_SCENE_ONLY
/* the rows as edge numbers: the first of each row, then each edge's right neighbour; the ending rows the same way */
static int rows[2][2*H+2*EDGES];
static int number(edge_t *e){return e?(int)(e-r_edges):-1;}
static void keep_rows(int into){
 int i,n=edge_p-r_edges;
 for(i=0;i<H;i++){rows[into][i]=number(newedges[i]);rows[into][H+i]=number(removeedges[i]);}
 for(i=0;i<n;i++){rows[into][2*H+i]=number(r_edges[i].next);rows[into][2*H+EDGES+i]=number(r_edges[i].nextremove);}
}
/* the walks of both searches, replayed over the frame's edges in the order they came, and the near search's links */
static void walks(int linked){
 static int row_of[EDGES];static edge_t copy[EDGES];static edge_t *first[H];edge_t *e,*at;int i,n=edge_p-r_edges,last[H];
 for(i=0;i<H;i++){
  last[i]=-1;first[i]=NULL;
  for(e=newedges[i];e;e=e->next){
   row_of[e-r_edges]=i;if(number(e)>last[i])last[i]=number(e);
   if(e->next){assert(e->next->u>=e->u);if(linked)assert(e->next->prev==e);}
  }
  if(linked && newedges[i])assert(number(newedges[i]->prev)==last[i]);
 }
 for(i=0;i<n;i++){
  int check=r_edges[i].u+(r_edges[i].surfs[0]!=0);edge_t **r=&first[row_of[i]];
  copy[i].u=r_edges[i].u;
  if(!*r || (*r)->u>=check){copy[i].next=*r;if(*r)(*r)->prev=&copy[i];copy[i].prev=&copy[i];*r=&copy[i];continue;}
  for(at=*r;at->next && at->next->u<check;at=at->next)steps_left++;
  e=(*r)->prev;
  if(e->u<check)for(;e->next && e->next->u<check;e=e->next)steps_near++;
  else do{e=e->prev;steps_near++;}while(e->u>=check);
  assert(e==at);
  copy[i].prev=at;copy[i].next=at->next;if(at->next)at->next->prev=&copy[i];
  at->next=&copy[i];(*r)->prev=&copy[i];
 }
}
int main(void){
 int view,views=48,i;cvar_t *const s=&aw_edge_hint;
 scene();d_minmip=0;d_scalemip[0]=0.6f;d_scalemip[1]=0.3f;d_scalemip[2]=0.15f;scale_for_mip=xscale;
 assert(!strcmp(s->name,"aw_edge_hint") && !strcmp(s->string,"1") && s->archive);
 assert(!strcmp(aw_span_skip.name,"aw_span_skip") && !strcmp(aw_span_skip.string,"1") && aw_span_skip.archive);
 for(view=0;view<views;view++){
  long lit=0;camera();scale_for_mip=xscale;narrow=view&1;
  s->value=0;emit(NULL);assert(!r_edge_hint);keep_rows(0);walks(0);
  surfaces_drawn+=surface_p-surfaces;edges_drawn+=edge_p-r_edges;draw(0);
  for(i=0;i<W*H;i++)lit+=depths[0][i]>0;
  assert(lit>W*H*9/10);     /* the room is closed: the picture is full */
  s->value=1;emit(NULL);assert(r_edge_hint==1);keep_rows(1);walks(1);draw(1);
  assert(!memcmp(rows[0],rows[1],sizeof(rows[0])));
  assert(!memcmp(pixels[0],pixels[1],sizeof(pixels[0])) && !memcmp(depths[0],depths[1],sizeof(depths[0])));
  /* the setting changes half way through the frame's edges: this frame goes on as it began, the next one follows */
  s->value=view&1;emit(s);assert(r_edge_hint==(view&1) && s->value==!(view&1));keep_rows(1);walks(view&1);draw(1);
  assert(!memcmp(rows[0],rows[1],sizeof(rows[0])));
  assert(!memcmp(pixels[0],pixels[1],sizeof(pixels[0])) && !memcmp(depths[0],depths[1],sizeof(depths[0])));
  emit(NULL);assert(r_edge_hint==!(view&1));keep_rows(1);draw(1);
  assert(!memcmp(rows[0],rows[1],sizeof(rows[0])) && !memcmp(pixels[0],pixels[1],sizeof(pixels[0])));
  /* the spans without the needless work, the edges built both ways; changed after the rows are cleared it waits too */
  for(aw_span_skip.value=1,i=0;i<2;i++){
   s->value=i;emit(NULL);draw(1);
   assert(!memcmp(pixels[0],pixels[1],sizeof(pixels[0])) && !memcmp(depths[0],depths[1],sizeof(depths[0])));
  }
  emit(&aw_span_skip);assert(!aw_span_skip.value);draw(1);
  assert(!memcmp(pixels[0],pixels[1],sizeof(pixels[0])) && !memcmp(depths[0],depths[1],sizeof(depths[0])));
 }
 /* each view's walks were counted three times (off, on, changed half way) */
 printf("%d views: %ld surfaces, %ld edges; list steps: %ld from the left end, %ld from the last edge\n",
        views,surfaces_drawn,edges_drawn,steps_left/3,steps_near/3);
 assert(surfaces_drawn/views>400 && edges_drawn/views>1000 && steps_near*2<steps_left);
 return 0;
}
#endif
