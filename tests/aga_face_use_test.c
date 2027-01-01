/* SPDX-License-Identifier: GPL-2.0-or-later */
/* PRISON-SHIP-RENDER-COST-56: dbg rcount 5 (aw_faceuse.c), where the faces sent to be drawn end, run through the real
 * renderer (r_bsp.c, r_draw.c, r_edge.c, d_edge.c, d_scan.c).
 *  1. Faces made for each end: off the view, between two lines, between two columns, hidden by another model, by their
 *     own model, by both, and seen; thin ones that do meet a line or a column are seen.
 *  2. Whole views of the cabin of aga_ship_frame_test.c: the picture and the depths with the counter are those without
 *     it, and every number is that of a second count made here from the edge rows and the drawn spans, face by face and
 *     place by place. Some of these views draw their spans in two goes; some have more models than the counter has
 *     rows, and the last row then stands for the rest.
 *  3. One view a second is counted; switched off it counts and prints nothing.
 *  4. More than a model's own numbers hold: the view's totals and the model's faces sent go on, the model's other
 *     numbers stop, and no number runs over (this test is also built with the undefined behaviour checks).
 *     The models come in the order of their faces not seen, also where one of their numbers has stopped, and a surface
 *     list so long that the places could run over is not counted.
 *  5. "behind" names the model that took more than half of the places, also when that is more than eight million and
 *     whichever of the two models in front comes first. */
#define SHIP_SCENE_ONLY
#include "aga_ship_frame_test.c"
#include "aw_faceuse.h"
#include <stdarg.h>

static char said[200][512];static int lines;
void Con_Printf(char *f,...){va_list a;assert(lines<200);va_start(a,f);vsnprintf(said[lines++],512,f,a);va_end(a);}

typedef struct{char name[64],behind[64];int sent,off,line,column,hidden,hidden_own,seen,places,shown,own,records,steps,looks,models,blank,blank_faces,over,over_edges,check;}told_t;
static told_t total(void){
 told_t t;memset(&t,0,sizeof(t));
 assert(lines && sscanf(said[0],"rface all sent %d off %d line %d column %d hidden %d/%d seen %d | places %d shown %d own %d | records %d steps %d looks %d | models %d%*[+ ]blank %d/%d | over %d/%d check %d",
  &t.sent,&t.off,&t.line,&t.column,&t.hidden,&t.hidden_own,&t.seen,&t.places,&t.shown,&t.own,&t.records,&t.steps,&t.looks,&t.models,&t.blank,&t.blank_faces,&t.over,&t.over_edges,&t.check)==19);
 return t;
}
static told_t model_line(int i){
 told_t t;int x,y,z;memset(&t,0,sizeof(t));
 assert(sscanf(said[i],"rface %63s at %d %d %d sent %d off %d line %d column %d hidden %d/%d seen %d | places %d shown %d own %d behind %63s",
  t.name,&x,&y,&z,&t.sent,&t.off,&t.line,&t.column,&t.hidden,&t.hidden_own,&t.seen,&t.places,&t.shown,&t.own,t.behind)==15);
 return t;
}
static told_t told(const char *name){
 int i;for(i=1;i<lines;i++){told_t t=model_line(i);if(!strcmp(t.name,name))return t;}
 assert(!"no line of this model");
}
static void ends(told_t t,int off,int line,int column,int hidden,int hidden_own,int seen){
 if(t.off!=off || t.line!=line || t.column!=column || t.hidden!=hidden || t.hidden_own!=hidden_own || t.seen!=seen){
  fprintf(stderr,"%s: off %d line %d column %d hidden %d/%d seen %d, wanted %d %d %d %d/%d %d\n",t.name,t.off,t.line,t.column,t.hidden,t.hidden_own,t.seen,off,line,column,hidden,hidden_own,seen);
  assert(0);
 }
 assert(t.sent==off+line+column+hidden+seen);
}

/* ------------------------------------------------ 1: one face for each end */
#define OWN 24
static model_t own_models[OWN];static entity_t *own_entities=&cl_entities[MODELS+1];static int own_count;
static model_t *model_of(const char *name,int faces){       /* with room for so many faces of four corners */
 model_t *m=&own_models[own_count];memset(m,0,sizeof(*m));room_for(m,4*faces,faces,4*faces);strcpy(m->name,name);
 own_entities[own_count].model=m;own_entities[own_count].topnode=(mnode_t *)&leaves[0];own_count++;return m;
}
static model_t *model_named(const char *name){return model_of(name,16);}
/* a face by its corners in the picture, from the top left one round to the right, DEPTH in front of the camera */
static void shape(model_t *m,float depth,int count,const float *uv){
 int i,point[8];
 for(i=0;i<count;i++){float *v=m->vertexes[m->numvertexes].position;point[i]=m->numvertexes++;
  v[0]=depth;v[1]=-(uv[2*i]-xcenter)*depth/xscale;v[2]=(ycenter-uv[2*i+1])*depth/yscale;}
 face(m,point,count);m->nummodelsurfaces=m->numsurfaces;
}
static void quad(model_t *m,float depth,float left,float top,float right,float bottom){
 float uv[8];uv[0]=uv[6]=left;uv[2]=uv[4]=right;uv[1]=uv[3]=top;uv[5]=uv[7]=bottom;shape(m,depth,4,uv);
}
static void look(void){       /* from the origin along x, so that a picture place is easy to tell in the world */
 vec3_t none;camera();VectorCopy(vec3_origin,none);AngleVectors(none,vpn,vright,vup);VectorCopy(vec3_origin,r_origin);
 VectorCopy(r_origin,modelorg);VectorCopy(vpn,base_vpn);VectorCopy(vright,base_vright);VectorCopy(vup,base_vup);VectorCopy(modelorg,base_modelorg);
}
static void own_view(int into){
 int i;
 r_edges=edge_pool;r_numallocatededges=EDGES;surfaces=surf_pool;surf_max=&surf_pool[FACES];r_framecount++;
 R_TransformFrustum();R_BeginEdgeFrame();leaves[0].key=5;insubmodel=true;
 for(i=0;i<own_count;i++){
  currententity=&own_entities[i];VectorCopy(r_origin,modelorg);r_pcurrentvertbase=currententity->model->vertexes;
  R_DrawSubmodelPolygons(currententity->model,15);
 }
 insubmodel=false;draw(into);
}
static void counted_view(void (*view)(int),int into){lines=0;AW_FaceUseFrame(1,0);assert(aw_faceuse==1);view(into);assert(!aw_faceuse);AW_FaceUseFrame(1,.5);AW_FaceUseFrame(0,0);}
static void made_up(void){
 model_t *m;told_t t;float tri[6]={250.5f,120.5f,250.9f,120.9f,250.5f,120.9f};
 look();
 m=model_named("front");quad(m,100,40.5f,40.5f,90.5f,90.5f);                /* seen: 50 x 50 places */
 m=model_named("off");quad(m,100,400,40,420,60);quad(m,100,40,-90,60,-70);
 m=model_named("line");quad(m,100,130.2f,10.2f,160.7f,10.8f);shape(m,100,3,tri);
 m=model_named("meets-line");quad(m,100,130.5f,19.9f,160.5f,20.2f);         /* 0.3 high, and line 20 goes through it */
 m=model_named("column");quad(m,100,200.2f,30.5f,200.8f,60.5f);
 m=model_named("meets-column");quad(m,100,209.9f,30.5f,210.2f,60.5f);       /* 0.3 wide, and column 210 goes through it */
 m=model_named("behind");quad(m,200,50.5f,50.5f,70.5f,60.5f);quad(m,200,80.5f,80.5f,100.5f,86.5f);      /* all hidden; half */
 m=model_named("box");quad(m,120,220.5f,100.5f,240.5f,110.5f);quad(m,140,222.5f,102.5f,232.5f,106.5f);   /* its front hides its back */
 m=model_named("both");quad(m,90,20.5f,40.5f,40.5f,60.5f);quad(m,180,30.5f,42.5f,50.5f,44.5f);           /* half its own, half "front" */
 own_view(0);assert(!lines);
 counted_view(own_view,1);
 assert(!memcmp(pixels[0],pixels[1],sizeof(pixels[0])) && !memcmp(depths[0],depths[1],sizeof(depths[0])));
 t=total();ends(t,2,2,1,3,1,6);assert(t.sent==14);assert(t.models==9 && t.blank==3 && t.blank_faces==5 && !t.check && !t.over && !t.over_edges);
 ends(told("off"),2,0,0,0,0,0);ends(told("line"),0,2,0,0,0,0);ends(told("column"),0,0,1,0,0,0);
 t=told("behind");ends(t,0,0,0,1,0,1);assert(t.places==200+120 && t.shown==60 && !t.own && !strcmp(t.behind,"front"));
 t=told("box");ends(t,0,0,0,1,1,1);assert(t.places==200+40 && t.shown==200 && t.own==40 && !strcmp(t.behind,"none"));
 t=told("both");ends(t,0,0,0,1,0,1);assert(t.places==400+40 && t.shown==400 && t.own==20 && !strcmp(t.behind,"front"));
 t=total();assert(t.places==2500+30+30+320+240+440 && t.shown==2500+30+30+60+200+400 && t.own==60);
 assert(lines==7);       /* the three models with every face seen have no line */
}

#ifndef FACES_MADE_ONLY     /* aga_empty_faces_test.c uses the faces made above and brings its own views and main */
/* ------------------------------------------------ 2: whole views, counted a second time */
static byte drawn[FACES];static unsigned short owner[W*H];
static void mark_spans(espan_t *spans){
 int i,x;espan_t *s;
 for(i=2;i<surface_p-surfaces && surfaces[i].spans!=spans;i++);
 assert(i<surface_p-surfaces);drawn[i]=1;
 for(s=spans;s;s=s->pnext)for(x=s->u;x<s->u+s->count;x++)owner[s->v*W+x]=i;
 (narrow?D_DrawSpans8:D_DrawSpans16)(spans);
}
typedef struct{int line,column,hidden,hidden_own,seen,places,shown,own;}ends_t;
static ends_t by_entity[MODELS+1],whole;
static short first_row[EDGES],last_row[EDGES];
/* the faces' ends from the edge rows (each edge's columns as the engine steps them) and the places drawn from each face */
static void count_again(int posted,int edges){
 static int from[FACES][H],to[FACES][H];static byte has_edge[FACES];
 int i,k,v,x;edge_t *e;
 memset(has_edge,0,sizeof(has_edge));memset(by_entity,0,sizeof(by_entity));memset(&whole,0,sizeof(whole));
 for(i=2;i<posted;i++)for(v=0;v<H;v++)from[i][v]=to[i][v]=-1;
 for(k=0;k<edges;k++){
  int u=edge_pool[k].u;e=&edge_pool[k];
  for(v=first_row[k];v<=last_row[k];v++){
   x=u>>20;if(x>W)x=W;if(x<0)x=0;
   if(e->surfs[0]){has_edge[e->surfs[0]]=1;to[e->surfs[0]][v]=x;}
   if(e->surfs[1]){has_edge[e->surfs[1]]=1;from[e->surfs[1]][v]=x;}
   u+=e->u_step;
  }
 }
 for(i=2;i<posted;i++){
  int places=0,mine=0,own=0;ends_t *n=&by_entity[surfaces[i].entity-cl_entities];
  /* a face cut by the right side has no closing edge there (R_EmitEdge, r_nearzionly): it goes on to that side */
  for(v=0;v<H;v++)if(from[i][v]>=0 && to[i][v]<0)to[i][v]=W;
  for(v=0;v<H;v++)for(x=from[i][v];x>=0 && x<to[i][v];x++){int who=owner[v*W+x];places++;if(who==i)mine++;else if(who && surfaces[who].entity==surfaces[i].entity)own++;}
  if((mine>0)!=drawn[i]){int all=0;for(v=0;v<W*H;v++)all+=owner[v]==i;fprintf(stderr,"face %d of model %d: %d places, %d its own, drawn %d at %d\n",i,(int)(surfaces[i].entity-cl_entities),places,mine,drawn[i],all);assert(0);}
  if(!has_edge[i])n->line++;else if(!places)n->column++;else if(mine)n->seen++;else{n->hidden++;n->hidden_own+=own==places;}
  n->places+=places;n->shown+=mine;n->own+=own;
 }
 for(i=0;i<=MODELS;i++){ends_t *n=&by_entity[i];whole.line+=n->line;whole.column+=n->column;whole.hidden+=n->hidden;whole.hidden_own+=n->hidden_own;
  whole.seen+=n->seen;whole.places+=n->places;whole.shown+=n->shown;whole.own+=n->own;}
}
static void cabin(int into){emit(NULL);draw(into);}
static void views(void){
 int view,i,v,posted,edges,sent,listed,two_goes=0;edge_t *e;long all[5]={0,0,0,0,0};
 strcpy(room.name,"room");for(i=0;i<MODELS;i++)sprintf(models[i].name,"m%d",i+1);
 for(view=0;view<24;view++){
  told_t t;
  crowd=view%4?120:MODELS;camera();scale_for_mip=xscale;narrow=view&1;aw_edge_hint.value=aw_span_skip.value=view%3!=0;
  sent=c_faceclip;listed=r_polycount;lines=0;
  emit(NULL);posted=surface_p-surfaces;edges=edge_p-r_edges;sent=c_faceclip-sent;listed=r_polycount-listed;
  for(v=0;v<H;v++){for(e=newedges[v];e;e=e->next)first_row[e-r_edges]=v;for(e=removeedges[v];e;e=e->nextremove)last_row[e-r_edges]=v;}
  {  /* the starting columns are stepped while the rows are drawn: kept for the second count */
   static edge_t kept[EDGES];memcpy(kept,edge_pool,edges*sizeof(edge_t));
   memset(drawn,0,sizeof(drawn));memset(owner,0,sizeof(owner));memset(pixels[0],0,W*H);memset(depths[0],0,sizeof(depths[0]));
   d_viewbuffer=pixels[0];screenwidth=W;d_pzbuffer=depths[0];d_zwidth=W;d_zrowbytes=W*2;d_drawspans=mark_spans;
   i=updates;R_ScanEdges();two_goes+=updates>i;assert(!lines);
   memcpy(edge_pool,kept,edges*sizeof(edge_t));
  }
  count_again(posted,edges);
  counted_view(cabin,1);
  assert(!memcmp(pixels[0],pixels[1],sizeof(pixels[0])) && !memcmp(depths[0],depths[1],sizeof(depths[0])));
  t=total();
  /* every face on the list has an edge record; the faces left out are split by aga_empty_faces_test.c */
  assert(!t.check && !t.over && !t.over_edges && t.sent==sent && t.off+t.line==sent-listed && !whole.line && posted-2==listed && t.records==edges);
  ends(t,t.off,t.line,whole.column,whole.hidden,whole.hidden_own,whole.seen);
  assert(t.places==whole.places && t.shown==whole.shown && t.own==whole.own && t.looks>0 && t.steps>=H);
  assert(lines>20 && t.models==(crowd==MODELS?127:crowd+1) && !strstr(said[0],"+ blank")==(crowd!=MODELS));
  for(i=1;i<lines;i++){
   told_t m=model_line(i);ends_t *n=&by_entity[strcmp(m.name,"room")?atoi(m.name+1):0];
   if(i>1)assert(m.sent-m.seen<=model_line(i-1).sent-model_line(i-1).seen);
   if(!strcmp(m.name,"other-models")){assert(crowd==MODELS);continue;}
   ends(m,m.off,m.line,n->column,n->hidden,n->hidden_own,n->seen);
   assert(m.places==n->places && m.shown==n->shown && m.own==n->own && m.places>=m.shown+m.own);
   if(i>1)assert(m.sent-m.seen<=model_line(i-1).sent-model_line(i-1).seen);
  }
  all[0]+=t.off;all[1]+=t.line;all[2]+=t.column;all[3]+=t.hidden;all[4]+=t.seen;
 }
 printf("24 views: off %ld, line %ld, column %ld, hidden %ld, seen %ld; %d in two goes\n",all[0],all[1],all[2],all[3],all[4],two_goes);
 assert(all[0] && all[1] && all[2] && all[3] && all[4] && two_goes);
}

/* ------------------------------------------------ 3: one view a second, and off */
static void a_second(void){
 lines=0;
 AW_FaceUseFrame(1,10);assert(aw_faceuse);own_view(1);assert(!aw_faceuse && !lines);
 AW_FaceUseFrame(1,10.2);assert(!aw_faceuse && lines);lines=0;own_view(1);
 AW_FaceUseFrame(1,10.9);assert(!aw_faceuse && !lines);own_view(1);
 AW_FaceUseFrame(1,11);assert(aw_faceuse && !lines);own_view(1);
 AW_FaceUseFrame(0,11.1);assert(!aw_faceuse && !lines);own_view(1);
 AW_FaceUseFrame(1,11.2);assert(aw_faceuse && !lines);AW_FaceUseFrame(0,11.3);assert(!aw_faceuse);own_view(1);assert(!lines);
}
/* ------------------------------------------------ 4: more than the numbers hold */
#define LAYERS 132      /* of 320 x 200 places each: 8,448,000 lost to one model */
#define SENDS 4097      /* of 16 faces each: 65,552 off the view, more than 65,535 */
#define LONGEST 33554   /* faces of 320 x 200 places: 2,147,456,000, and one more is over 2,147,483,647 */
static int many_first,pool_size=FACES;static surf_t long_pool[LONGEST+1],*pool=surf_pool;
static void many_view(int into){
 int i,k,n;
 r_edges=edge_pool;r_numallocatededges=EDGES;surfaces=pool;surf_max=&pool[pool_size];r_framecount++;
 R_TransformFrustum();R_BeginEdgeFrame();leaves[0].key=5;insubmodel=true;
 for(i=many_first;i<own_count;i++){
  currententity=&own_entities[i];VectorCopy(r_origin,modelorg);r_pcurrentvertbase=currententity->model->vertexes;
  n=!strcmp(currententity->model->name,"aside")?SENDS:!strcmp(currententity->model->name,"less")?SENDS-1:1;for(k=0;k<n;k++)R_DrawSubmodelPolygons(currententity->model,15);
 }
 insubmodel=false;assert(!r_outofsurfaces && !r_outofedges);draw(into);
}
static void many(void){
 model_t *m;told_t t;int i;
 look();many_first=own_count;
 m=model_named("wall");quad(m,100,-9,-9,W+9,H+9);
 m=model_of("layers",LAYERS);for(i=0;i<LAYERS;i++)quad(m,200+i,-9,-9,W+9,H+9);
 m=model_named("aside");for(i=0;i<16;i++)quad(m,100,W+40+i,40,W+60+i,60);
 assert(own_count<=OWN);
 many_view(0);assert(!lines);counted_view(many_view,1);
 assert(!memcmp(pixels[0],pixels[1],sizeof(pixels[0])) && !memcmp(depths[0],depths[1],sizeof(depths[0])));
 t=total();ends(t,16*SENDS,0,0,LAYERS,0,1);assert(t.sent==16*SENDS+LAYERS+1 && !t.check);
 assert(t.places==(LAYERS+1)*W*H && t.shown==W*H && !t.own);
 assert(t.blank==2 && t.blank_faces==16*SENDS+LAYERS);
 t=told("aside");assert(t.sent==16*SENDS && t.off==65535 && !t.line && !t.column && !t.hidden && !t.seen);
 t=told("layers");ends(t,0,0,0,LAYERS,0,0);assert(t.places==LAYERS*W*H && !t.shown && !strcmp(t.behind,"wall"));
}
/* two models off the view, 65,552 and 65,536 faces: both of their numbers have stopped at 65,535 */
static void order(int most_first){
 model_t *m;told_t t;int i,k;
 look();many_first=own_count;
 for(k=0;k<2;k++){m=model_named(k==most_first?"less":"aside");for(i=0;i<16;i++)quad(m,100,W+40+i,40,W+60+i,60);}
 assert(own_count<=OWN);lines=0;counted_view(many_view,1);
 t=total();assert(t.sent==16*(2*SENDS-1) && t.blank==2 && t.blank_faces==t.sent && lines==3);
 t=model_line(1);if(strcmp(t.name,"aside"))fprintf(stderr,"most first %d: %s comes first\n",most_first,t.name);
 assert(!strcmp(t.name,"aside") && t.sent==16*SENDS && t.off==65535);
 t=model_line(2);assert(!strcmp(t.name,"less") && t.sent==16*(SENDS-1) && t.off==65535);
}
/* the longest list this picture's numbers hold is counted, one face more is not: a line says so, and the picture is the same */
static void long_list(void){
 pool=long_pool;pool_size=LONGEST;lines=0;counted_view(many_view,0);assert(lines==3);total();
 pool_size=LONGEST+1;lines=0;counted_view(many_view,1);
 assert(lines==1 && !strcmp(said[0],"rface not counted: a surface list of 33555 is too long for this picture's numbers\n"));
 assert(!memcmp(pixels[0],pixels[1],sizeof(pixels[0])) && !memcmp(depths[0],depths[1],sizeof(depths[0])));
 pool=surf_pool;pool_size=FACES;
}
/* ------------------------------------------------ 5: two models share the front, one of them a little more of it */
#define DEEP 270        /* faces of 320 x 200 places: 8,726,400 places behind the first model's 101 lines, 8,553,600 behind the other's 99 */
static void majority(int most_first){
 model_t *m;told_t t;int i,cut=most_first?101:H-101;
 many_first=own_count;
 m=model_named(most_first?"most":"fewer");quad(m,100,-9,-9,W+9,cut-.5f);
 m=model_named(most_first?"fewer":"most");quad(m,100,-9,cut-.5f,W+9,H+9);
 m=model_of("deep",DEEP);for(i=0;i<DEEP;i++)quad(m,200+i,-9,-9,W+9,H+9);
 assert(own_count<=OWN);
 many_view(0);lines=0;counted_view(many_view,1);
 assert(!memcmp(pixels[0],pixels[1],sizeof(pixels[0])) && !memcmp(depths[0],depths[1],sizeof(depths[0])));
 t=total();ends(t,0,0,0,DEEP,0,2);assert(!t.check && t.blank==1 && t.blank_faces==DEEP && t.places==(DEEP+1)*W*H && t.shown==W*H);
 t=told("deep");ends(t,0,0,0,DEEP,0,0);
 if(strcmp(t.behind,"most"))fprintf(stderr,"%s first: behind %s\n",most_first?"most":"fewer",t.behind);
 assert(t.places==DEEP*W*H && !t.shown && !strcmp(t.behind,"most"));
}

int main(void){
 scene();d_minmip=0;d_scalemip[0]=0.6f;d_scalemip[1]=0.3f;d_scalemip[2]=0.15f;scale_for_mip=xscale;
 made_up();views();look();a_second();lines=0;many();order(1);order(0);long_list();majority(1);majority(0);return 0;
}
#endif
