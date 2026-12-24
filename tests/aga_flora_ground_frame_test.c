/* SPDX-License-Identifier: GPL-2.0-or-later */
/* TREE-VIEW-FLOAT-38: a marked sprite tree's foot over a placed rock, drawn by the real renderer (r_bsp.c, r_draw.c,
 * r_edge.c, d_edge.c, d_scan.c for the scene; r_main.c R_NeedsFloraLand for the ground marks; r_sprite.c, d_sprite.c for
 * the card). The builder marks a card ("aw_depth_push" "1") when a wall stands by its trunk: the card's base rows
 * (d_sprite.c, the bottom AW_FLORA_BASE_SHARE) then test depth a push behind its plane, so the wall cuts the base
 * (SEYDA-WALL-SHAPE-31), and the land mask lets the base keep its plane's depth over the ground (the world surfaces).
 * At Seyda Neen two placed rocks (f/terrain_rock_bc_14, references 251628 and 251615) stand inside that push behind the
 * card of the tree 251616, marked for a fence post and two railings: placed models are submodels, so the rocks cut
 * through the trunk's foot as a wall does, and with the base storing its plane's depth the fog drew those holes (the
 * rocks' own, farther depth) as pale shapes in the trunk.
 *
 * The scene: a floor (the world), behind the card's plane inside the push a rock (its model's name is flora by the
 * builder's rule, so the ground hook says ground), a wall (the hook says not) and a small piece the hook can only answer
 * in the next frame; in front of the plane a pebble marked ground; far off a box outside every marked card's base box.
 * Checked:
 *  - the hook is asked once about each placed model in the card's base box (r_sprite.c R_FloraBaseBox), never about the
 *    far box; an answer it could not give yet is asked again the next frame, a given one never again;
 *  - every pixel the card's texels cover over the rock shows the card's texel at the card's plane depth; over the wall
 *    the wall stays; over the pebble in front the pebble stays; over the floor the card is drawn (as before);
 *  - the scene under the card is the same, pixel for pixel and depth for depth, with and without the ground marks, and
 *    every depth value the card changes holds the card's plane depth under one of its texels (nothing else in the depth
 *    buffer changes).
 * Before the ground marks the rock's pixels inside the trunk keep the rock: this test fails there and says how many. */
#include "quakedef.h"
#include "r_local.h"
#include "d_local.h"
#include <assert.h>

#define W 320
#define H 200
#define FACES 64
#define EDGES 1024
#ifndef AW_FLORA_GROUND		/* the renderer before the ground marks */
#define AW_FLORA_GROUND 3
#define AW_FLORA_STANDS 4
#endif
/* the ground hook and the frame's ask (r_main.c); weak, so the renderer before them links too and the scene is drawn
 * as it drew it, the mask on because a marked card is in view */
extern int (*r_flora_ground)(entity_t *,int) __attribute__((weak));
int R_NeedsFloraLand(void) __attribute__((weak));

extern mplane_t screenedge[4];
extern cvar_t aw_edge_hint,aw_span_skip,aw_view_reject;
extern int d_minmip;
extern float d_scalemip[MIPLEVELS-1],scale_for_mip;

enum {WORLD,ROCK,WALL,LATE,PEBBLE,FAR,PLACED};
static const byte colour[PLACED]={20,40,60,70,80,100};
entity_t cl_entities[MAX_EDICTS];
entity_t *cl_visedicts[MAX_VISEDICTS];int cl_numvisedicts;
client_state_t cl;
static model_t models[PLACED];
static entity_t card;static model_t card_model;static msprite_t sprite;static mspriteframe_t *frame;
static surf_t surf_pool[FACES];static edge_t edge_pool[EDGES];
static byte pixels[W*H],scene_pixels[W*H],card_pixels[W*H],first_pixels[W*H];
static short depths[W*H],scene_depths[W*H],card_depths[W*H],first_depths[W*H];
static texture_t texture;static mleaf_t leaf;
static struct{surfcache_t head;byte rest[256*256+64];}sheets[PLACED];
static int asked[PLACED],late_answer;

surfcache_t *D_CacheSurface(msurface_t *f,int mip){
 surfcache_t *c=&sheets[currententity-cl_entities].head;
 assert(currententity>=cl_entities && currententity<cl_entities+PLACED);
 assert((f->extents[0]>>mip)<=256 && (f->extents[1]>>mip)<=256);
 c->width=256;return c;
}
void S_ExtraUpdate(void){}
byte *r_skysource;int r_skymade,r_backgroundsky,aw_far_faces;drawsurf_t r_drawsurf;
float aw_far_depth[4],aw_far_down[4],aw_far_view[4],aw_far_detail_pixels=2;
void R_MakeSky(void){assert(0);}
void D_DrawSkyScans8(espan_t *s){assert(0);}
int AW_SeaLevelEnabled(void){return 1;}
int AW_NodeVisible(short *bounds){return 1;}
void Sys_Error(char *f,...){assert(!"Sys_Error");}
void Con_Printf(char *f,...){assert(!"Con_Printf");}
void Q_memcpy(void *out,void *in,int count){memcpy(out,in,count);}

/* as chim_room.c ChimRoom_FloraGround answers: the rock and the pebble have flora names, the wall not; LATE's name is
 * read in the next frame; FAR must never be asked */
static int ground(entity_t *e,int frame_number){
 int i=(int)(e-cl_entities);
 (void)frame_number;
 assert(i>WORLD && i<PLACED);asked[i]++;
 return i==ROCK || i==PEBBLE?1:i==WALL?0:i==LATE?late_answer:-1;
}

/* one face: count points in order round it, seen from outside clockwise (as tests/aga_view_reject_frame_test.c) */
static void face(model_t *m,const int *point,int count,float texel){
 msurface_t *f=&m->surfaces[m->numsurfaces++];mplane_t *p=&m->planes[m->numplanes++];mtexinfo_t *t=&m->texinfo[m->numtexinfo++];
 vec3_t a,b;float lo[2]={1e9f,1e9f},hi[2]={-1e9f,-1e9f};int i,j,k;
 f->plane=p;f->texinfo=t;f->firstedge=m->numsurfedges;f->numedges=count;t->texture=&texture;t->mipadjust=1;
 VectorSubtract(m->vertexes[point[0]].position,m->vertexes[point[1]].position,a);
 VectorSubtract(m->vertexes[point[2]].position,m->vertexes[point[1]].position,b);
 CrossProduct(a,b,p->normal);VectorNormalize(p->normal);
 p->dist=DotProduct(p->normal,m->vertexes[point[0]].position);p->type=PLANE_ANYZ;
 VectorNormalize(a);VectorScale(a,texel,t->vecs[0]);CrossProduct(p->normal,a,t->vecs[1]);VectorScale(t->vecs[1],texel,t->vecs[1]);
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
 m->numedges=1;m->type=mod_brush;
}
/* the floor, the world: x 0..1500, y -1500..1500 at z 0, a texel every 16 units */
static void floor_world(void){
 model_t *m=&models[WORLD];static const float corner[4][2]={{0,-1500},{0,1500},{1500,1500},{1500,-1500}};
 int q[4]={0,1,2,3},i;
 room_for(m,4,1,4);
 for(i=0;i<4;i++){float *v=m->vertexes[m->numvertexes++].position;v[0]=corner[i][0];v[1]=corner[i][1];v[2]=0;}
 face(m,q,4,1.0f/16);
 m->edgecache=calloc(m->numedges,sizeof(unsigned));m->edgecache_count=m->numedges;
 cl_entities[WORLD].model=m;
}
/* a placed model: an upright box in world units (its entity at the origin, unturned) */
static void box(int which,float x0,float y0,float z0,float x1,float y1,float z1){
 model_t *m=&models[which];entity_t *e=&cl_entities[which];
 const float ring[4][2]={{x0,y0},{x1,y0},{x1,y1},{x0,y1}};
 int i,q[4],first=0;
 room_for(m,8,6,24);
 for(i=0;i<8;i++){float *v=m->vertexes[m->numvertexes++].position;v[0]=ring[i%4][0];v[1]=ring[i%4][1];v[2]=i<4?z0:z1;}
 for(i=0;i<4;i++){q[0]=first+i;q[1]=first+4+i;q[2]=first+4+(i+1)%4;q[3]=first+(i+1)%4;face(m,q,4,1);}
 for(i=0;i<4;i++)q[i]=first+4+3-i;
 face(m,q,4,1);
 for(i=0;i<4;i++)q[i]=first+i;
 face(m,q,4,1);
 m->nummodelsurfaces=m->numsurfaces;
 m->mins[0]=x0;m->mins[1]=y0;m->mins[2]=z0;m->maxs[0]=x1;m->maxs[1]=y1;m->maxs[2]=z1;
 m->radius=sqrt((x1*x1>x0*x0?x1*x1:x0*x0)+(y1*y1>y0*y0?y1*y1:y0*y0)+(z1*z1>z0*z0?z1*z1:z0*z0));
 e->model=m;e->topnode=(mnode_t *)&leaf;
}
/* the card: a 16 x 32 billboard at 8 units a texel, its trunk columns 5..10 down to its last row, a crown above; its
 * origin 9 texels above its foot, the foot on the floor at x 200 */
static void tree(void){
 int x,y;
 frame=calloc(1,sizeof(*frame)+16*32);assert(frame);
 frame->width=16;frame->height=32;frame->left=-8;frame->right=8;frame->up=23;frame->down=-9;
 for(y=0;y<32;y++)for(x=0;x<16;x++)
  frame->pixels[y*16+x]=x>=5 && x<=10?200:y<16 && x>=1 && x<=14?210:255;
 sprite.type=SPR_VP_PARALLEL;sprite.numframes=1;sprite.frames[0].type=SPR_SINGLE;sprite.frames[0].frameptr=frame;
 card_model.type=mod_sprite;card_model.cache.data=&sprite;strcpy(card_model.name,"progs/tree.spr");
 card.model=&card_model;card.aw_sprite_scale=8;card.aw_flora=2;
 card.origin[0]=200;card.origin[1]=0;card.origin[2]=72;
}
static void scene(void){
 int i,j;
 strcpy(texture.name,"rock");floor_world();
 box(ROCK,201,-20,0,205,-6,30);       /* behind the plane inside the push, right of the trunk's middle */
 box(WALL,201,6,0,205,20,30);         /* the same on the left */
 box(LATE,201,-2,40,205,2,50);        /* behind the plane, in the middle, higher up */
 box(PEBBLE,176,-4,0,186,4,10);       /* in front of the plane */
 box(FAR,600,300,0,640,340,40);       /* off to the side, outside the card's base box */
 leaf.contents=CONTENTS_EMPTY;leaf.key=0;
 view_clipplanes[0].leftedge=true;view_clipplanes[1].rightedge=true;     /* as R_Init */
 for(i=0;i<PLACED;i++){byte *solid=sheets[i].head.data;for(j=0;j<256*256;j++)solid[j]=colour[i];}
 tree();
 cl_numvisedicts=0;cl_visedicts[cl_numvisedicts++]=&card;
 for(i=ROCK;i<PLACED;i++)cl_visedicts[cl_numvisedicts++]=&cl_entities[i];
}
static void camera(void){
 vec3_t angles;float v=(float)H/W;int i;
 r_refdef.vrect.x=r_refdef.vrect.y=0;r_refdef.vrect.width=W;r_refdef.vrect.height=H;r_refdef.vrectright=W;r_refdef.vrectbottom=H;
 r_refdef.fvrectx_adj=-0.5f;r_refdef.fvrecty_adj=-0.5f;r_refdef.fvrectright_adj=W-0.5f;r_refdef.fvrectbottom_adj=H-0.5f;
 r_refdef.vrect_x_adj_shift20=(1<<19)-1;r_refdef.vrectright_adj_shift20=(W<<20)+(1<<19)-1;
 xcenter=W*0.5f-0.5f;ycenter=H*0.5f-0.5f;xscale=yscale=W*0.5f;xscaleinv=yscaleinv=1/xscale;
 screenedge[0].normal[0]=-1;screenedge[1].normal[0]=1;screenedge[2].normal[1]=-1/v;screenedge[3].normal[1]=1/v;
 for(i=0;i<4;i++){screenedge[i].normal[2]=1;VectorNormalize(screenedge[i].normal);}
 /* standing at the floor's edge, the eye 80 up, looking along x and 10 degrees down at the tree */
 r_origin[0]=0;r_origin[1]=0;r_origin[2]=80;angles[0]=10;angles[1]=0;angles[2]=0;AngleVectors(angles,vpn,vright,vup);
 VectorCopy(r_origin,modelorg);VectorCopy(vpn,base_vpn);VectorCopy(vright,base_vright);VectorCopy(vup,base_vup);VectorCopy(modelorg,base_modelorg);
}
/* as r_main.c R_EdgeDrawing and R_DrawBEntitiesOnList send a frame's faces: the placed models in one leaf in front of
 * the world's key, sorted among themselves by depth */
static void emit(void){
 int i;model_t *w=&models[WORLD];
 r_edges=edge_pool;r_numallocatededges=EDGES;surfaces=surf_pool;surf_max=&surf_pool[FACES];
 r_framecount++;r_visframecount=r_framecount;
 R_TransformFrustum();R_BeginEdgeFrame();
 r_currentkey=1;currententity=&cl_entities[WORLD];insubmodel=false;r_pcurrentvertbase=w->vertexes;
 for(i=0;i<w->numsurfaces;i++)if(DotProduct(modelorg,w->surfaces[i].plane->normal)>w->surfaces[i].plane->dist)R_RenderFace(&w->surfaces[i],15);
 insubmodel=true;
 for(i=ROCK;i<PLACED;i++){
  currententity=&cl_entities[i];VectorCopy(currententity->origin,r_entorigin);VectorSubtract(r_origin,r_entorigin,modelorg);
  r_pcurrentvertbase=currententity->model->vertexes;R_RotateBmodel();
  R_DrawSubmodelPolygons(currententity->model,15);
  VectorCopy(base_vpn,vpn);VectorCopy(base_vup,vup);VectorCopy(base_vright,vright);VectorCopy(base_modelorg,modelorg);R_TransformFrustum();
 }
 insubmodel=false;assert(!r_outofsurfaces && !r_outofedges && edge_p<edge_max && surface_p<surf_max);
}
static void buffers(byte *p,short *z){d_viewbuffer=p;screenwidth=W;d_pzbuffer=z;d_zwidth=W;d_zrowbytes=W*2;d_drawspans=D_DrawSpans16;}
static void draw_card(void){
 currententity=&card;VectorCopy(card.origin,r_entorigin);VectorSubtract(r_origin,r_entorigin,modelorg);
 R_DrawSprite();
 VectorCopy(base_modelorg,modelorg);
}
/* the frame: the marks asked (or, before them, the mask on for the marked card in view), the scene, then the card */
static void frame_draw(int marks){
 int on=1;
 emit();
 if(marks && R_NeedsFloraLand)on=R_NeedsFloraLand();
 assert(on);D_FloraLandBegin(on);assert(d_flora_land);
 buffers(pixels,depths);memset(pixels,0,sizeof(pixels));memset(depths,0,sizeof(depths));
 R_ScanEdges();
 memcpy(scene_pixels,pixels,sizeof(pixels));memcpy(scene_depths,depths,sizeof(depths));
 draw_card();
 D_FloraLandBegin(0);
}
int main(void){
 int i,plane=0,covered=0,over[PLACED],kept[PLACED],in[PLACED],changed=0,testdepth;
 vec3_t to;float dist,push;
 d_minmip=0;d_scalemip[0]=0.6f;d_scalemip[1]=0.3f;d_scalemip[2]=0.15f;
 aw_edge_hint.value=1;aw_span_skip.value=1;aw_view_reject.value=1;          /* the game's defaults */
 aw_flora_push_mode=AW_FLORA_PUSH_MARKED;
 scene();camera();scale_for_mip=xscale;
 d_zwidth=W;D_FloraLandResize(W,H);

 /* the card alone over the sky: which pixels its texels cover, and its plane's depth there */
 buffers(card_pixels,card_depths);memset(card_pixels,0,sizeof(card_pixels));
 for(i=0;i<W*H;i++)card_depths[i]=-32768;
 R_TransformFrustum();D_FloraLandBegin(0);draw_card();
 for(i=0;i<W*H;i++)if(card_pixels[i]){covered++;if(!plane)plane=card_depths[i];assert(card_depths[i]==plane);}
 assert(covered>500 && plane>100);
 /* the base rows' test depth, as d_sprite.c D_SpriteDrawSpans takes it (R_SpriteDepthScale): a surface whose depth
  * lies above it and up to the plane's is inside the push, behind the plane */
 VectorSubtract(card.origin,r_origin,to);dist=DotProduct(to,vpn);
 push=(frame->right-frame->left)*card.aw_sprite_scale*AW_FLORA_DEPTH_PUSH_FRAC;
 testdepth=(int)(((unsigned int)plane*(unsigned int)(int)(dist/(dist+push)*65536.0f))>>16);
 assert(testdepth<plane-8);

 /* the scene under the card is the same with and without the marks: draw it unmarked first */
 frame_draw(0);
 memcpy(first_pixels,scene_pixels,sizeof(pixels));memcpy(first_depths,scene_depths,sizeof(depths));

 /* frame 1: the hook asked about the models in the card's base box; LATE cannot be answered yet */
 if(&r_flora_ground)r_flora_ground=ground;
 cl_entities[PEBBLE].aw_flora=AW_FLORA_GROUND;      /* asked in an earlier frame */
 late_answer=-1;frame_draw(1);
 assert(!memcmp(first_pixels,scene_pixels,sizeof(pixels)) && !memcmp(first_depths,scene_depths,sizeof(depths)));
 for(i=0;i<PLACED;i++)over[i]=kept[i]=in[i]=0;
 for(i=0;i<W*H;i++){
  int j;for(j=0;j<PLACED && scene_pixels[i]!=colour[j];j++);
  if(!card_pixels[i] || j==PLACED)continue;
  over[j]++;in[j]+=scene_depths[i]>testdepth && scene_depths[i]<=plane;
  if(pixels[i]==scene_pixels[i] && depths[i]==scene_depths[i]){
   kept[j]++;
   /* only what stands in front of the plane, or behind it inside the push, keeps its pixel */
   assert(scene_depths[i]>testdepth);
  }
  else assert(pixels[i]==card_pixels[i] && depths[i]==plane);
 }
 for(i=0;i<W*H;i++)if(pixels[i]!=scene_pixels[i] || depths[i]!=scene_depths[i]){
  changed++;assert(card_pixels[i] && pixels[i]==card_pixels[i] && depths[i]==plane);
 }
 printf("card: %d pixels at plane depth %d, its base tests %d; under its texels (inside the push / kept): floor %d (%d/%d), "
        "rock %d (%d/%d), wall %d (%d/%d), late %d (%d/%d), pebble %d (%d/%d); %d pixels changed\n",covered,plane,testdepth,
        over[WORLD],in[WORLD],kept[WORLD],over[ROCK],in[ROCK],kept[ROCK],over[WALL],in[WALL],kept[WALL],over[LATE],in[LATE],
        kept[LATE],over[PEBBLE],in[PEBBLE],kept[PEBBLE],changed);
 fflush(stdout);
 assert(in[WORLD]>10 && in[ROCK]>50 && in[WALL]>50 && in[LATE]>10 && over[PEBBLE]>10 && !over[FAR]);
 assert(!kept[WORLD]);                      /* the floor behind the foot: the card, as since the land mask */
 assert(kept[WALL]==in[WALL]);              /* a wall inside the push still cuts the foot (SEYDA-WALL-SHAPE-31) */
 assert(kept[PEBBLE]==over[PEBBLE]);        /* ground in front of the plane still hides the foot */
 assert(kept[LATE]==in[LATE]);              /* not known yet: cut, as a wall */
 if(kept[ROCK]){
  printf("TREE-VIEW-FLOAT-38: %d of the %d pixels the trunk's foot covers over the rock keep the rock (its depth, "
         "farther than the card's plane %d): holes the fog draws paler than the trunk\n",kept[ROCK],over[ROCK],plane);
  fflush(stdout);
 }
 assert(!kept[ROCK]);
 assert(asked[ROCK]==1 && asked[WALL]==1 && asked[LATE]==1 && !asked[PEBBLE] && !asked[FAR]);
 assert(cl_entities[ROCK].aw_flora==AW_FLORA_GROUND && cl_entities[WALL].aw_flora==AW_FLORA_STANDS && !cl_entities[LATE].aw_flora);
 assert(!cl_entities[FAR].aw_flora && cl_entities[PEBBLE].aw_flora==AW_FLORA_GROUND);

 /* frame 2: LATE's name is read now; the answers given stay on the entities, nobody else is asked again */
 late_answer=1;frame_draw(1);
 assert(asked[ROCK]==1 && asked[WALL]==1 && asked[LATE]==2 && !asked[PEBBLE] && !asked[FAR]);
 assert(cl_entities[LATE].aw_flora==AW_FLORA_GROUND);
 for(i=0;i<W*H;i++)if(card_pixels[i] && (scene_pixels[i]==colour[LATE] || scene_pixels[i]==colour[ROCK]))
  assert(pixels[i]==card_pixels[i] && depths[i]==plane);
 for(i=0;i<W*H;i++)if(card_pixels[i] && scene_pixels[i]==colour[WALL])assert(pixels[i]==colour[WALL]);

 /* with the hook unset (a fixture, or the engine before it is bound) nothing is asked and nothing marked */
 for(i=ROCK;i<PLACED;i++)cl_entities[i].aw_flora=0;
 r_flora_ground=NULL;emit();assert(R_NeedsFloraLand()==1);
 for(i=ROCK;i<PLACED;i++)assert(!cl_entities[i].aw_flora);
 /* and without a marked card in view the mask stays off and nothing is asked */
 r_flora_ground=ground;card.aw_flora=1;emit();assert(R_NeedsFloraLand()==0);
 for(i=ROCK;i<PLACED;i++)assert(!cl_entities[i].aw_flora);
 assert(asked[LATE]==2 && asked[ROCK]==1);
 puts("flora ground frame: the rock is ground under the trunk's foot, the wall still cuts it");
 return 0;
}
