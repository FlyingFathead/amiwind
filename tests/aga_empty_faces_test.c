/* SPDX-License-Identifier: GPL-2.0-or-later */
/* PRISON-SHIP-RENDER-COST-56: a face whose edges all lie between two lines of the picture is not put on the surface list
 * (r_draw.c r_edgemade). tests/test_empty_faces.py builds this twice, with that rule and with the one before it (every
 * face with an edge left after the clipping), and compares the files written here:
 *   FILE 1   each view's picture and depths, and each face that has an edge record: its key, its model, its depth's
 *            numbers and which of its edges came first, and the edge records themselves;
 *   FILE 2   a line for each view: faces on the list, those without an edge record, what the counter says.
 * The views: thin faces at and around the lines of the picture (10.9 to 11.1 covers line 11, 11.1 to 11.9 none), some of
 * them as wide as the picture or cut by its sides, some in one plane with others of their model (equal depths, equal
 * keys); the room's tiles in any order from just above the floor, so that tiles lie between two lines and others take
 * all their edges from their neighbours; the whole cabin. */
#define FACES_MADE_ONLY
#include "aga_face_use_test.c"

static FILE *pictures,*counts;
static int posted_all,empty_all,cached_only,left_only,goes;
static void put(const void *data,int size){assert(fwrite(data,1,size,pictures)==(size_t)size);}
static byte named[FACES];static int cached[FACES];
/* the list and the edge records of the view, before the rows are drawn */
static int keep_list(void){
 int i,n,posted=surface_p-surfaces,edges=edge_p-r_edges,empty=0;edge_t *e;
 memset(named,0,sizeof(named));
 /* the faces' numbers differ between the two rules: each is written as the order among the faces with a record */
 for(e=r_edges;e<edge_p;e++)for(i=0;i<2;i++)if(e->surfs[i])named[e->surfs[i]]=1;
 for(n=0,i=2;i<posted;i++)if(named[i]){
  surf_t *s=&surfaces[i];int who=s->entity-cl_entities,which=(msurface_t *)s->data-s->entity->model->surfaces;
  cached[i]=++n;put(&who,sizeof(who));put(&which,sizeof(which));put(&s->key,sizeof(s->key));put(&s->nearzi,sizeof(s->nearzi));
  put(&s->flags,sizeof(s->flags));put(&s->insubmodel,sizeof(s->insubmodel));
  put(&s->d_zistepu,sizeof(s->d_zistepu));put(&s->d_zistepv,sizeof(s->d_zistepv));put(&s->d_ziorigin,sizeof(s->d_ziorigin));
 }else empty++;
 put(&edges,sizeof(edges));
 for(e=r_edges;e<edge_p;e++){int two[2];two[0]=e->surfs[0]?cached[e->surfs[0]]:0;two[1]=e->surfs[1]?cached[e->surfs[1]]:0;
  put(&e->u,sizeof(e->u));put(&e->u_step,sizeof(e->u_step));put(&e->nearzi,sizeof(e->nearzi));put(two,sizeof(two));}
 put(&r_currentkey,sizeof(r_currentkey));
 posted_all+=posted-2;empty_all+=empty;return empty;
}
static void (*send)(void);
static void whole_view(int into){send();draw(into);}
static void show(const char *what,void (*how)(void)){
 int empty,posted,at=updates;told_t t;
 send=how;how();posted=surface_p-surfaces-2;empty=keep_list();draw(0);goes+=updates>at;
 put(pixels[0],sizeof(pixels[0]));put(depths[0],sizeof(depths[0]));
 counted_view(whole_view,1);t=total();
 assert(!memcmp(pixels[0],pixels[1],sizeof(pixels[0])) && !memcmp(depths[0],depths[1],sizeof(depths[0])));
 fprintf(counts,"%s %d %d %d %d %d\n",what,posted,empty,t.off,t.line,t.sent);
}

/* ------------------------------------------------ thin faces, seen from the origin along x */
/* a quarter of the texels, so that a face as wide as the picture fits the texture sheets (256 wide) */
static void coarse(model_t *m){
 int i,j,k,c;
 for(i=0;i<m->numsurfaces;i++){
  msurface_t *f=&m->surfaces[i];
  for(j=0;j<2;j++){
   float *way=f->texinfo->vecs[j],lo=1e9f,hi=-1e9f;int from,to;
   for(c=0;c<3;c++)way[c]*=.25f;
   for(k=0;k<f->numedges;k++){int at=m->surfedges[f->firstedge+k];float s=DotProduct(m->vertexes[at>0?m->edges[at].v[0]:m->edges[-at].v[1]].position,way);if(s<lo)lo=s;if(s>hi)hi=s;}
   from=(int)floor(lo/16);to=(int)ceil(hi/16);f->texturemins[j]=from*16;f->extents[j]=(to-from)*16;
  }
 }
}
static void drop_own(void){
 int k;for(k=0;k<own_count;k++){model_t *m=&own_models[k];free(m->vertexes);free(m->edges);free(m->surfedges);free(m->surfaces);free(m->planes);free(m->texinfo);}
 own_count=0;
}
static void send_own(void){
 int i;
 r_edges=edge_pool;r_numallocatededges=EDGES;surfaces=surf_pool;surf_max=&surf_pool[FACES];r_framecount++;
 R_TransformFrustum();R_BeginEdgeFrame();leaves[0].key=5;insubmodel=true;
 for(i=0;i<own_count;i++){currententity=&own_entities[i];VectorCopy(r_origin,modelorg);r_pcurrentvertbase=currententity->model->vertexes;
  R_DrawSubmodelPolygons(currententity->model,15);}
 insubmodel=false;
}
static void thin_view(void){
 static const float edge[10][2]={{10.9f,11.1f},{11.1f,11.9f},{11.0f,11.9f},{10.1f,11.0f},{11.0f,12.0f},{11.0f,11.0f},{10.99f,11.01f},{10.5f,12.5f},{11.001f,11.999f},{-.4f,.4f}};
 int i,k;own_count=0;look();
 for(k=0;k<4;k++){
  char name[16];model_t *m;sprintf(name,"thin%d",k);
  m=&own_models[own_count];memset(m,0,sizeof(*m));room_for(m,1600,400,1600);strcpy(m->name,name);own_entities[own_count].model=m;
  own_entities[own_count].topnode=(mnode_t *)&leaves[0];own_count++;
  quad(m,200,-60,20+30*k,roll(2)?380:200,60+40*k);                     /* something behind them, cut by a side or both */
  for(i=0;i<100;i++){
   int row=roll(H-2),how=roll(6);float left=roll(300),wide=roll(3)?roll(60)+.5f:roll(3)+.2f,depth=roll(3)?100:100+roll(90),uv[8];
   const float *y=edge[roll(10)];
   if(how==0){left=-30-roll(40);wide=400+roll(40);}                      /* as wide as the picture */
   if(how==1){left=-20;wide=30+roll(40);}                                /* cut by the left side */
   if(how==2){left=290;wide=60;}                                         /* by the right one */
   uv[0]=uv[6]=left;uv[2]=uv[4]=left+wide;uv[1]=uv[3]=row-11+y[0];uv[5]=uv[7]=row-11+y[1]+(y[0]==y[1]?.5f*roll(2):0);
   if(how==3){uv[3]+=span_of(-.6f,0);uv[5]+=span_of(0,.6f);}             /* not level */
   if(how==4 && uv[5]>uv[3]+.01f)shape(m,depth,3,uv);else if(uv[5]>uv[1]+.001f)shape(m,depth,4,uv);
  }
 }
 for(k=0;k<own_count;k++)coarse(&own_models[k]);
 show("thin",send_own);drop_own();
}
/* one face for each rule: which of them have an edge record is known */
static void one(float left,float top,float right,float bottom,int records){
 model_t *m;own_count=0;look();m=model_named("one");quad(m,100,left,top,right,bottom);coarse(m);
 show("one",send_own);assert(edge_p-r_edges==records);drop_own();
 if(records==1)left_only++;
}
/* ------------------------------------------------ the room's tiles in any order, models after them */
static int order[6*TILES*TILES];
static void send_tiles(void){
 int i,j;
 r_edges=edge_pool;r_numallocatededges=EDGES;surfaces=surf_pool;surf_max=&surf_pool[FACES];r_framecount++;r_visframecount=r_framecount;
 for(i=0;i<LEAVES;i++)leaves[i].visframe=r_visframecount;
 for(i=0;i<LEAVES-1;i++)nodes[i].visframe=r_visframecount;
 R_TransformFrustum();R_BeginEdgeFrame();
 currententity=&cl_entities[0];insubmodel=false;r_pcurrentvertbase=room.vertexes;
 for(j=0,i=0;i<room.numsurfaces;i++){
  msurface_t *f=&room.surfaces[order[i]];int edges=edge_p-r_edges,was=surface_p-surfaces;
  if(i%(room.numsurfaces/LEAVES)==0 && j<LEAVES)leaves[j++].key=r_currentkey++;       /* the leaves' keys between the faces', as in a map */
  if(DotProduct(modelorg,f->plane->normal)>f->plane->dist)R_RenderFace(f,15);
  if(surface_p-surfaces>was && edge_p-r_edges==edges){       /* no record of its own: does one of its neighbours' name it? */
   edge_t *e;for(e=r_edges;e<edge_p;e++)if(e->surfs[0]==was || e->surfs[1]==was){cached_only++;break;}
  }
 }
 insubmodel=true;
 for(i=1;i<=crowd;i++){
  currententity=&cl_entities[i];VectorCopy(currententity->origin,r_entorigin);VectorSubtract(r_origin,r_entorigin,modelorg);
  r_pcurrentvertbase=currententity->model->vertexes;R_RotateBmodel();
  if(currententity->topnode->contents>=0){r_clipflags=15;R_DrawSolidClippedSubmodelPolygo(currententity->model);}
  else R_DrawSubmodelPolygons(currententity->model,15);
  VectorCopy(base_vpn,vpn);VectorCopy(base_vup,vup);VectorCopy(base_vright,vright);VectorCopy(base_modelorg,modelorg);R_TransformFrustum();
 }
 insubmodel=false;assert(!r_outofsurfaces && !r_outofedges);
}
static void tiles_view(int view){
 vec3_t angles;int i,k,n=room.numsurfaces;
 for(i=0;i<n;i++)order[i]=i;
 for(i=n-1;i>0;i--){int t=order[i];k=roll(i+1);order[i]=order[k];order[k]=t;}
 camera();r_origin[0]=span_of(-185,-60);r_origin[1]=span_of(-150,150);r_origin[2]=-192+span_of(.3f,6);
 angles[0]=angles[2]=0;angles[1]=view%3?0:span_of(-50,50);AngleVectors(angles,vpn,vright,vup);
 VectorCopy(r_origin,modelorg);VectorCopy(vpn,base_vpn);VectorCopy(vright,base_vright);VectorCopy(vup,base_vup);VectorCopy(modelorg,base_modelorg);
 crowd=view%2?0:30;show("tiles",send_tiles);
}
static void send_cabin(void){emit(NULL);}
int main(int argc,char **argv){
 int view;
 assert(argc==3);pictures=fopen(argv[1],"wb");counts=fopen(argv[2],"w");assert(pictures && counts);
 scene();d_minmip=0;d_scalemip[0]=0.6f;d_scalemip[1]=0.3f;d_scalemip[2]=0.15f;scale_for_mip=xscale;
 strcpy(room.name,"room");for(view=0;view<MODELS;view++)sprintf(models[view].name,"m%d",view+1);
 one(40,10.9f,60,11.1f,2);one(40,11.1f,60,11.9f,0);one(-40,11.1f,60,11.9f,0);
 one(-40,10.9f,400,11.1f,1);one(-40,11.1f,400,11.9f,0);       /* as wide as the picture: only the edge made at its left side */
 one(300,10.9f,400,11.1f,1);one(-40,10.9f,60,11.1f,2);
 for(view=0;view<24;view++){narrow=view&1;thin_view();}
 for(view=0;view<24;view++){narrow=view&1;tiles_view(view);}
 for(view=0;view<24;view++){crowd=view%4?120:MODELS;camera();scale_for_mip=xscale;narrow=view&1;show("cabin",send_cabin);}
 assert(cached_only && left_only==2 && goes);
 fclose(pictures);fclose(counts);return 0;
}
