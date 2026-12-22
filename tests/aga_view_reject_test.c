/* SPDX-License-Identifier: GPL-2.0-or-later
 * HEART-CHAMBER-FPS-NO-FOG-75: a brush-model face that lies wholly behind one side of the view is left out before its
 * edges are copied and clipped (r_bsp.c R_FaceSkipped, aw_view_reject, saved, default on), on both submodel paths:
 *  - wholly behind one side, by more than the margin: left out;
 *  - crossing that side, inside the view, or behind it by less than the margin: sent, as before;
 *  - behind two sides but not wholly behind either one: sent (the test is side by side, as the clipper's);
 *  - behind a side the model's box does not cross (its clip flag not set): sent, as before;
 *  - a see-through face behind a side: still handed to the fence list, which clips and draws it itself;
 *  - with the far test on, a face it proves hidden is left out before the fence list, as before;
 *  - aw_view_reject 0: every front face is sent.
 * The view here is the box |y| <= 12, |z| <= 12 seen from x = 10 (view_clipplanes in model space). */
#include "quakedef.h"
#include "r_local.h"
#include "d_fence.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

int r_visframecount=7;
int r_currentkey;
int r_clipflags;
mvertex_t *r_pcurrentvertbase;
clipplane_t view_clipplanes[4];
float xscale=160;
float aw_far_depth[4],aw_far_down[4],aw_far_view[4],aw_far_detail_pixels=2;
int aw_far_faces;
extern float entity_rotation[3][3];
extern cvar_t aw_view_reject;
extern int (*r_fence_add)(msurface_t *surf,entity_t *ent);
void Con_Printf(char *fmt,...) {}
void Sys_Error(char *fmt,...) {assert(!"Sys_Error");}
int AW_NodeVisible(short *bounds) {return 1;}

#define FACES 8
static int sent[FACES],fenced[FACES];
static msurface_t faces[FACES];
void R_RenderBmodelFace(bedge_t *edges,msurface_t *surface) {assert(edges);sent[surface-faces]++;}
void R_RenderFace(msurface_t *surface,int clipflags) {sent[surface-faces]++;}
static int fence(msurface_t *surface,entity_t *ent) {fenced[surface-faces]++;return 1;}

static model_t model;
static mplane_t facing,away,split;
static mvertex_t verts[1+3*FACES];
static medge_t edges[1+3*FACES];
static int surfedges[3*FACES];
static mtexinfo_t plain,grate;
static texture_t wall,see_through;
static mnode_t root;
static mleaf_t front,back;
static entity_t ent;

/* face F: the triangle (1,y0,z0) (1,y1,z1) (1,y2,z2) */
static void triangle(int f,float y0,float z0,float y1,float z1,float y2,float z2)
{
    float y[3],z[3];int i;
    y[0]=y0;y[1]=y1;y[2]=y2;z[0]=z0;z[1]=z1;z[2]=z2;
    for(i=0;i<3;i++){
        int v=1+3*f+i;
        verts[v].position[0]=1;verts[v].position[1]=y[i];verts[v].position[2]=z[i];
        edges[v].v[0]=v;edges[v].v[1]=1+3*f+(i+1)%3;surfedges[3*f+i]=v;
    }
    faces[f].numedges=3;faces[f].firstedge=3*f;faces[f].plane=&facing;faces[f].texinfo=&plain;
}

/* both submodel paths with the sides FLAGS, every count back to 0 first */
static void draw(int clipped,int flags)
{
    memset(sent,0,sizeof sent);memset(fenced,0,sizeof fenced);
    if(clipped){ent.topnode=&root;r_clipflags=flags;R_DrawSolidClippedSubmodelPolygo(&model);}
    else{ent.topnode=(mnode_t *)&front;R_DrawSubmodelPolygons(&model,flags);}
}

int main(void)
{
    int i,path;
    for(i=0;i<3;i++)entity_rotation[i][i]=1;
    /* the four sides: d = y + 12, 12 - y, z + 12, 12 - z (behind a side when d < 0) */
    view_clipplanes[0].normal[1]=1;view_clipplanes[1].normal[1]=-1;
    view_clipplanes[2].normal[2]=1;view_clipplanes[3].normal[2]=-1;
    for(i=0;i<4;i++)view_clipplanes[i].dist=-12;
    view_clipplanes[0].leftedge=true;view_clipplanes[1].rightedge=true;
    facing.normal[0]=1;away.normal[0]=-1;split.normal[0]=1;
    strcpy(wall.name,"wall");strcpy(see_through.name,"{grate");plain.texture=&wall;grate.texture=&see_through;

    triangle(0,  0,0,   1,0,     0,1);          /* 0: in the view */
    triangle(1,  -20,0, -14,0,   -20,5);        /* 1: wholly behind side 0 (d -8, -2, -8) */
    triangle(2,  -20,0, 0,0,     -20,5);        /* 2: crossing side 0 */
    triangle(3,  -12.9f,0, -12.2f,3, -12.9f,5); /* 3: behind side 0 by less than the margin (d -0.9 .. -0.2) */
    triangle(4,  -20,0, 0,20,    -20,20);       /* 4: behind sides 0 and 3, each vertex inside one of them */
    triangle(5,  0,-20, 5,-14,   0,-30);        /* 5: wholly behind side 2 (z) */
    triangle(6,  -20,0, -14,0,   -20,5);        /* 6: see-through, wholly behind side 0 */
    faces[6].texinfo=&grate;
    triangle(7,  -20,0, -14,0,   -20,5);        /* 7: behind side 0, facing away: never sent */
    faces[7].plane=&away;

    model.surfaces=faces;model.firstmodelsurface=0;model.nummodelsurfaces=FACES;
    model.edges=edges;model.surfedges=surfedges;model.vertexes=verts;strcpy(model.name,"view_reject_test");
    root.plane=&split;root.visframe=front.visframe=back.visframe=r_visframecount;
    root.children[0]=(mnode_t *)&front;root.children[1]=(mnode_t *)&back;
    front.contents=CONTENTS_EMPTY;back.contents=CONTENTS_SOLID;front.key=5;
    r_pcurrentvertbase=verts;ent.model=&model;currententity=&ent;
    modelorg[0]=10;r_fence_add=fence;

    /* the setting: saved, default on */
    assert(!strcmp(aw_view_reject.name,"aw_view_reject") && !strcmp(aw_view_reject.string,"1") && aw_view_reject.archive);
    for(path=0;path<2;path++){
        aw_view_reject.value=1;
        draw(path,15);
        assert(sent[0]==1 && sent[2]==1 && sent[3]==1 && sent[4]==1);   /* in, crossing, in the margin, two sides */
        assert(!sent[1] && !sent[5]);                                    /* wholly behind one side: left out */
        assert(!sent[6] && fenced[6]==1);                                /* the fence list still gets its face */
        assert(!sent[7] && !fenced[7]);
        /* side 0 not crossed by the box: face 1 is sent, face 5 (behind side 2) still left out */
        draw(path,15&~1);
        assert(sent[1]==1 && !sent[5] && fenced[6]==1);
        /* no side crossed: everything in front is sent */
        draw(path,0);
        for(i=0;i<6;i++)assert(sent[i]==1);
        /* off: every front face is sent, as before */
        aw_view_reject.value=0;
        draw(path,15);
        for(i=0;i<6;i++)assert(sent[i]==1);
        assert(fenced[6]==1 && !sent[7]);
        /* the far test first: with every vertex beyond its depth the faces are left out before the fence list */
        aw_view_reject.value=1;aw_far_faces=1;
        aw_far_depth[0]=-1;aw_far_depth[3]=-20;         /* beyond = x <= 20: every face here */
        aw_far_down[3]=1e30f;                            /* a large room: every vertex counts as below */
        draw(path,15);
        for(i=0;i<FACES;i++)assert(!sent[i] && !fenced[i]);
        aw_far_depth[3]=20;                              /* nothing beyond: the view test alone, as above */
        draw(path,15);
        assert(sent[0]==1 && !sent[1] && sent[2]==1 && !sent[5] && fenced[6]==1);
        aw_far_faces=0;
    }
    printf("view reject: faces wholly behind one side left out on both paths; crossing, margin and fence faces kept\n");
    return 0;
}
