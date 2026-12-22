/* SPDX-License-Identifier: GPL-2.0-or-later
 * CRASH-BMODEL-NO-EDGES-CAVERN-72: a brush-model face with no edges stopped the game on the clipped
 * submodel path (Sys_Error "no edges in bmodel", R_DrawSolidClippedSubmodelPolygons). Both submodel
 * paths leave such a face out and draw the rest of the model; the clipped path also leaves out a face
 * with more edges than its edge buffer holds. One console line the first time a model has such a face,
 * with the model's name, the face number and its edge count; never a second line for the same model. */
#include "quakedef.h"
#include "r_local.h"
#include <assert.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>

int r_visframecount=7;
int r_currentkey;
mvertex_t *r_pcurrentvertbase;
float xscale=1;
float aw_far_depth[4],aw_far_down[4],aw_far_view[4],aw_far_detail_pixels=2;
int aw_far_faces;
clipplane_t view_clipplanes[4];   /* the view reject (aw_view_reject) stays off here: its value is 0 until registered */
int r_clipflags;
extern float entity_rotation[3][3];
extern int r_bmodel_badfaces;
static int clipped,leaf,lines;
static char said[256];
void Con_Printf(char *fmt,...) {va_list ap;va_start(ap,fmt);vsnprintf(said,sizeof said,fmt,ap);va_end(ap);lines++;}
void Sys_Error(char *fmt,...) {assert(!"Sys_Error: the game stops");}
int AW_NodeVisible(short *bounds) {return 1;}
void R_RenderBmodelFace(bedge_t *edges,msurface_t *surface) {assert(edges && surface->numedges==3);clipped++;}
void R_RenderFace(msurface_t *surface,int clipflags) {assert(surface->numedges>0);leaf++;}

static model_t door,sparkles;
static msurface_t faces[4];
static mplane_t facing,split;
static mvertex_t verts[4];
static medge_t edges[4];
static int surfedges[3]={1,2,3};
static mnode_t root;
static mleaf_t front,back;
static entity_t ent;

int main(void)
{
    int i;
    for(i=0;i<3;i++)entity_rotation[i][i]=1;
    /* a triangle at x=1, facing the view at x=10 */
    for(i=1;i<4;i++){verts[i].position[0]=1;verts[i].position[1]=(i==2);verts[i].position[2]=(i==3);}
    edges[1].v[0]=1;edges[1].v[1]=2;edges[2].v[0]=2;edges[2].v[1]=3;edges[3].v[0]=3;edges[3].v[1]=1;
    facing.normal[0]=1;split.normal[0]=1;
    for(i=0;i<4;i++)faces[i].plane=&facing;
    faces[0].numedges=0;                            /* the face with no edges */
    faces[1].numedges=3;faces[1].firstedge=0;       /* an ordinary face */
    faces[2].numedges=0;                            /* a second one in the same model */
    faces[3].numedges=1200;                         /* more than the clipped path's edge buffer */
    strcpy(door.name,"d/door_test@s1");
    door.surfaces=faces;door.firstmodelsurface=0;door.nummodelsurfaces=4;
    door.edges=edges;door.surfedges=surfedges;door.vertexes=verts;
    /* the clip walk: one node, the face on its open side */
    root.plane=&split;root.visframe=front.visframe=back.visframe=r_visframecount;
    root.children[0]=(mnode_t *)&front;root.children[1]=(mnode_t *)&back;
    front.contents=CONTENTS_EMPTY;back.contents=CONTENTS_SOLID;front.key=5;
    r_pcurrentvertbase=verts;
    ent.model=&door;ent.topnode=&root;currententity=&ent;
    modelorg[0]=10;modelorg[1]=modelorg[2]=0;

    /* the clipped path: the old code stopped the game on face 0 */
    R_DrawSolidClippedSubmodelPolygo(&door);
    assert(clipped==1);
    assert(r_bmodel_badfaces==3);
    assert(lines==1);
    assert(strstr(said,"d/door_test@s1") && strstr(said,"face 0 ") && strstr(said,"has 0 edges"));
    /* the next frame: drawn again, no second line for the same model */
    R_DrawSolidClippedSubmodelPolygo(&door);
    assert(clipped==2 && lines==1 && r_bmodel_badfaces==6);

    /* the one-leaf path: the faces with no edges are left out, the long face is drawn */
    ent.topnode=(mnode_t *)&front;
    R_DrawSubmodelPolygons(&door,15);
    assert(leaf==2 && lines==1 && r_bmodel_badfaces==8);

    /* another model with such a face is named once too */
    strcpy(sparkles.name,"i/sparkles_test@s1");
    sparkles.surfaces=faces;sparkles.firstmodelsurface=2;sparkles.nummodelsurfaces=1;
    sparkles.edges=edges;sparkles.surfedges=surfedges;sparkles.vertexes=verts;
    ent.model=&sparkles;ent.topnode=&root;
    R_DrawSolidClippedSubmodelPolygo(&sparkles);
    assert(lines==2 && strstr(said,"i/sparkles_test@s1") && strstr(said,"face 2 "));
    R_DrawSolidClippedSubmodelPolygo(&sparkles);
    assert(lines==2 && clipped==2);
    printf("bmodel faces without edges: left out, %d counted, %d console lines\n",r_bmodel_badfaces,lines);
    return 0;
}
