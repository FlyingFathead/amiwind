/* SPDX-License-Identifier: GPL-2.0-or-later
 * CHIM through the engine's own entry points on a synthetic world written by
 * tests/chim_fixture.py (run in its directory). model.c is included for the
 * brush decoders; aw_scenery.c (the hook owner), world.c (collision),
 * r_efrag.c (efrags), mathlib.c and the chim/ sources are linked.
 *
 *   legacy     no chim/world.cwi: no hook is set, nothing changes
 *   inactive   CHIM data, but the map names no frame: nothing loads
 *   ring       prime, sharing, placements once, efrags, collision against
 *              SV_ClipMoveToEntity, reach copies, moving, read budgets,
 *              streaming over several frames, map change; the frame world:
 *              terrain grafted into the map's world model (structure, hull 0
 *              and hull 1, water contents, PVS rows, surface caches moved,
 *              static efrags and edict leaves linked again, frozen actors)
 *   spawn      the spawn hook loads and grafts the ring before any trace
 *   evict      a zone smaller than the frame: LRU eviction and reloads
 *   cache      -chimcache: shared models survive a map change
 *   graftmodes the incremental frame world equals the full rebuild, frame by
 *              frame (CHIM-REBUILD-COST-33)
 *   budget     chunks join within the per-frame budget; the ground stays
 *   ahead      prefetch ahead of the player; the ring follows the view distance
 *   pin        a streamed model keeps its file open while every other file
 *              of the world is opened between its steps (CHIM-PACK-LRU-STREAM-35)
 *   baddata    damaged model images (one decoded whole, one streamed) and a
 *              texture with a mip offset outside its pixels: the loads fail,
 *              the map runs on (CHIM-BRUSH-BAD-DATA-35, H15)
 *   efragcap   a low efrag limit: placements wait unlinked, the nearest first,
 *              no Host_Error; all link again when the limit is back (CHIM-EFRAG-UNCAPPED-35)
 *   farfail    the frame world fails after the far terrain loaded: the map keeps
 *              the far terrain as its floor (CHIM-GRAFT-FAIL-NO-FLOOR-35)
 */
#include <assert.h>
#include <setjmp.h>
#include <stdarg.h>
#include <stdint.h>
#include <sys/stat.h>
#include "../engine/aga/src/model.c"
#include "d_local.h"
#include "chim/chim_local.h"
#include "chim/chim_handles.h"
#include "aw_horizon.h"
#include "aw_water.h"
#include "aw_blockfile.h"

qboolean aw_loading_music=false;
static short same_short(short v){return v;}
static int same_long(int v){return v;}
static float same_float(float v){return v;}
short (*LittleShort)(short)=same_short;
int (*LittleLong)(int)=same_long;
float (*LittleFloat)(float)=same_float;
static texture_t notexture;
texture_t *r_notexture_mip=&notexture;

/* ---------------------------------------------------------------- engine stubs */

#define HEAP_BYTES (16*1024*1024)
static byte *heap;
static int low, high;
quakeparms_t host_parms;
int host_framecount, r_framecount, r_visframecount;
client_state_t cl;
client_static_t cls;
server_t sv;
viddef_t vid;
entity_t cl_entities[MAX_EDICTS];
entity_t cl_static_entities[MAX_STATIC_ENTITIES];
efrag_t cl_efrags[MAX_EFRAGS];
entity_t *cl_visedicts[MAX_VISEDICTS];
int cl_numvisedicts;
int aw_efrags_used, aw_efrags_peak;
char *pr_strings = "\0func_wall\0";
void (*aw_chim_player)(vec3_t);
int (*aw_chim_frozen)(edict_t *);
int (*aw_chim_ground)(const float *origin);	/* aw_walk.c (the collision's ground at a point, chim_world.c sets it) */
int (*aw_chim_ground_span)(const float *origin, float *zmin, float *zmax);	/* aw_walk.c (the chunk's ground range) */
void (*aw_chim_spawn)(vec3_t);
int (*aw_chim_floor)(const vec3_t origin, float *lowest, float *surface);	/* aw_walk.c (the terrain floor hook chim_far.c sets) */
int (*aw_chim_memory)(int op, char *first, char *second, int size);	/* aw_movie.c (extra Fast RAM, chim_world.c sets it) */
extern unsigned long (*chim_fast_avail)(int which);
extern void *(*chim_fast_alloc)(unsigned long bytes);
extern void (*chim_fast_free)(void *memory, unsigned long bytes);
const char *(*aw_chim_town_map)(const char *);
mleaf_t *r_viewleaf, *r_oldviewleaf;
int (*aw_chim_rcount)(char *out, int size, long frames);
static double fake_clock;
double Sys_FloatTime(void){return fake_clock+=0.0001;}
int pr_edict_size = sizeof(edict_t);
int SV_HullPointContents (hull_t *hull, int num, vec3_t p);
/* common.c's links and the progs globals SV_LinkEdict reaches. */
void ClearLink(link_t *l){l->prev=l->next=l;}
void RemoveLink(link_t *l){l->next->prev=l->prev;l->prev->next=l->next;}
void InsertLinkBefore(link_t *l,link_t *before){l->next=before;l->prev=before->prev;l->prev->next=l;l->next->prev=l;}
globalvars_t *pr_global_struct;
void PR_ExecuteProgram(func_t f){assert(!"no triggers in this test");}
static edict_t edicts[8];
int com_argc = 1;
static char *argv_storage[4] = {"test", NULL, NULL, NULL};
char **com_argv = argv_storage;
static int expect_error;
static jmp_buf failure;
#define VectorSet(v,x,y,z) ((v)[0]=(x),(v)[1]=(y),(v)[2]=(z))

void *Hunk_AllocName(int size,char *name){
    byte *p;
    assert(size>=0);size=16+((size+15)&~15);
    assert(low+high+size<=HEAP_BYTES);p=heap+low;low+=size;memset(p,0,size);return p+16;
}
int Hunk_LowMark(void){return low;}
void Hunk_FreeToLowMark(int mark){assert(mark>=0 && mark<=low);memset(heap+mark,0,low-mark);low=mark;}
int Hunk_HighMark(void){return high;}
void Hunk_FreeToHighMark(int mark){assert(mark>=0 && mark<=high);high=mark;}
void *Hunk_TempAlloc(int size){abort();}
void Sys_Error(char *fmt,...){
    va_list args;
    if(!expect_error){va_start(args,fmt);vfprintf(stderr,fmt,args);va_end(args);fputc('\n',stderr);abort();}
    longjmp(failure,1);
}
/* A refusal (a CHIM frame map without a matching CHIM world) ends the map with Host_Error: kept for the
 * scenario that expects it (expect_host_error), else the test stops. */
static int expect_host_error;static char host_error_text[512];static jmp_buf host_error_jump;
void Host_Error(char *fmt,...){
    va_list args;va_start(args,fmt);vsnprintf(host_error_text,sizeof(host_error_text),fmt,args);va_end(args);
    if(!expect_host_error){fprintf(stderr,"%s\n",host_error_text);abort();}
    longjmp(host_error_jump,1);
}
static char console[8192];static int console_used,console_capture;
void Con_Printf(char *fmt,...){
    va_list args;
    if(console_capture && console_used<(int)sizeof(console)-1){
        va_start(args,fmt);console_used+=vsnprintf(console+console_used,sizeof(console)-console_used,fmt,args);va_end(args);
        if(console_used>(int)sizeof(console)-1)console_used=sizeof(console)-1;
    }
    if(!getenv("CHIM_VERBOSE"))return;
    va_start(args,fmt);vprintf(fmt,args);va_end(args);
}
void Con_DPrintf(char *fmt,...){}
void *Cache_Check(cache_user_t *c){return NULL;}
void Cache_Free(cache_user_t *c){abort();}
void R_InitSky(texture_t *tx){}
int Q_strncmp(char *a,char *b,int n){return strncmp(a,b,n);}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
void Q_strncpy(char *a,char *b,int n){strncpy(a,b,n);}
int Q_atoi(char *s){return atoi(s);}
int COM_CheckParm(char *p){int i;for(i=1;i<com_argc;i++)if(!strcmp(com_argv[i],p))return i;return 0;}
void COM_FileBase(char *in,char *out){
    char *slash=strrchr(in,'/'),*dot;const char *s=slash?slash+1:in;
    strncpy(out,s,31);out[31]=0;dot=strrchr(out,'.');if(dot)*dot=0;
}
/* ROOM-FIRST-LOAD-SLOW-67: the file work of a load as an FFS disk sees it, counted when the check is linked with
 * -Wl,--wrap=fopen,--wrap=fclose,--wrap=fseek,--wrap=fread (tests/test_chim_engine_native.py PACK_WRAP; without them
 * these are never called and the weak __real_ names stay unresolved). Every file under chim/: opens, seeks (backward
 * ones apart), the extension blocks a seek walks (FFS keeps a file's block list in extension blocks of 72 entries, 36
 * KiB on a disk: a seek forward walks from the handle's block, backward from the file's start, a seek to the end the
 * whole chain; FFS_EXT sets the bytes a block covers, smaller than 36 KiB so the test world's small packs show it),
 * reads and bytes. A file of the index's file table here lies under chim/frames/. */
extern FILE *__real_fopen(const char *path,const char *mode) __attribute__((weak));
extern int __real_fclose(FILE *f) __attribute__((weak));
extern int __real_fseek(FILE *f,long offset,int whence) __attribute__((weak));
extern size_t __real_fread(void *p,size_t size,size_t n,FILE *f) __attribute__((weak));
typedef struct {FILE *f;long size,pos;int table;} ffs_file_t;
#define FFS_FILES 64
static ffs_file_t ffs_files[FFS_FILES];
static long ffs_ext=36864;
static struct {long opens,table_opens,seeks,back,walked,length_seeks,table_length_seeks,length_walked,reads,bytes,
                open_now,open_most,table_seeks,table_back,table_walked,table_now,table_most;} fsc;
static ffs_file_t *ffs_find(FILE *f){int i;for(i=0;f && i<FFS_FILES;i++)if(ffs_files[i].f==f)return &ffs_files[i];return NULL;}
FILE *__wrap_fopen(const char *path,const char *mode);
int __wrap_fclose(FILE *f);
int __wrap_fseek(FILE *f,long offset,int whence);
size_t __wrap_fread(void *p,size_t size,size_t n,FILE *f);
FILE *__wrap_fopen(const char *path,const char *mode){
    FILE *f=__real_fopen(path,mode);struct stat st;int i;
    if(f && !strncmp(path,"chim/",5) && mode[0]=='r' && !stat(path,&st)){
        for(i=0;i<FFS_FILES && ffs_files[i].f;i++);
        assert(i<FFS_FILES);
        ffs_files[i].f=f;ffs_files[i].size=(long)st.st_size;ffs_files[i].pos=0;ffs_files[i].table=strstr(path,"/frames/")!=NULL;
        fsc.opens++;fsc.table_opens+=ffs_files[i].table;
        if(++fsc.open_now>fsc.open_most)fsc.open_most=fsc.open_now;
        if(ffs_files[i].table && ++fsc.table_now>fsc.table_most)fsc.table_most=fsc.table_now;
    }
    return f;
}
int __wrap_fclose(FILE *f){
    ffs_file_t *h=ffs_find(f);
    if(h){h->f=NULL;fsc.open_now--;fsc.table_now-=h->table;}
    return __real_fclose(f);
}
int __wrap_fseek(FILE *f,long offset,int whence){
    ffs_file_t *h=ffs_find(f);
    if(h){
        long to=whence==SEEK_SET?offset:whence==SEEK_CUR?h->pos+offset:h->size+offset,walk;
        if(to/ffs_ext>=h->pos/ffs_ext)walk=to/ffs_ext-h->pos/ffs_ext;
        else{walk=to/ffs_ext;fsc.back++;fsc.table_back+=h->table;}
        fsc.seeks++;fsc.walked+=walk;
        if(h->table){fsc.table_seeks++;fsc.table_walked+=walk;}
        if(whence==SEEK_END){fsc.length_seeks++;fsc.table_length_seeks+=h->table;fsc.length_walked+=walk;}
        h->pos=to;
    }
    return __real_fseek(f,offset,whence);
}
size_t __wrap_fread(void *p,size_t size,size_t n,FILE *f){
    size_t got=__real_fread(p,size,n,f);ffs_file_t *h=ffs_find(f);
    if(h){h->pos+=(long)(got*size);fsc.reads++;fsc.bytes+=(long)(got*size);}
    return got;
}
static long opens;
/* The Amiga's COM_FindFileIn (common.c, ROOM-FIRST-LOAD-SLOW-67): an open whose caller expects a size
 * (com_fopen_expect, chim_world.c Chim_File) asks the file system for the length (here stat; Lock and Examine read
 * the file's header block on the Amiga) and seeks to the end only when that is more (less: a packed file,
 * aw_blockfile.h, checked by its rows); every other open measures
 * the length by a seek to the end. Weak, so the check also links an engine from before it: every open then seeks. */
extern long com_fopen_expect __attribute__((weak));
static long length_asks;
int COM_FOpenFile(char *name,FILE **file){
    long size;struct stat st;
    *file=fopen(name,"rb");if(!*file)return -1;
    opens++;
    if(&com_fopen_expect && com_fopen_expect>=0){
        length_asks++;
        if(!stat(name,&st) && st.st_size>0 && (long)st.st_size<=com_fopen_expect)return (int)st.st_size;
    }
    fseek(*file,0,SEEK_END);size=ftell(*file);fseek(*file,0,SEEK_SET);return (int)size;
}
static cvar_t *cvars[48];static int numcvars;
/* As cvar.c: a second registration of the same variable is refused. */
void Cvar_RegisterVariable(cvar_t *v){
    int i;for(i=0;i<numcvars;i++)if(cvars[i]==v)return;
    assert(numcvars<64);v->value=(float)atof(v->string);cvars[numcvars++]=v;
}
static void set_cvar(const char *name,float value){
    int i;for(i=0;i<numcvars;i++)if(!strcmp(cvars[i]->name,name)){cvars[i]->value=value;return;}
    abort();
}
void Cvar_SetValue(char *name,float value){set_cvar(name,value);}
static xcommand_t chim_tp_command,chim_command;
static char *cmd_args[4];static int cmd_argc;
void Cmd_AddCommand(char *name,xcommand_t f){if(!strcmp(name,"chim_tp"))chim_tp_command=f;if(!strcmp(name,"chim"))chim_command=f;}
int Cmd_Argc(void){return cmd_argc;}
char *Cmd_Argv(int i){return i<cmd_argc?cmd_args[i]:"";}
float Q_atof(char *s){return (float)atof(s);}
/* common.c's COM_Parse, as Quake has it (chim_statics.c reads entity text). */
char com_token[1024];
char *COM_Parse(char *data){
    int c,len=0;
    com_token[0]=0;
    if(!data)return NULL;
skipwhite:
    while((c=*data)<=' '){if(!c)return NULL;data++;}
    if(c=='/' && data[1]=='/'){while(*data && *data!='\n')data++;goto skipwhite;}
    if(c=='\"'){
        data++;
        while(1){c=*data++;if(c=='\"' || !c){com_token[len]=0;return data;}com_token[len++]=c;}
    }
    if(c=='{' || c=='}' || c==')' || c=='(' || c=='\'' || c==':'){com_token[len++]=c;com_token[len]=0;return data+1;}
    do{com_token[len++]=c;data++;c=*data;if(c=='{' || c=='}' || c==')' || c=='(' || c=='\'' || c==':')break;}while(c>32);
    com_token[len]=0;return data;
}
int (*aw_chim_entity)(char **data);
/* What Mod_ForName and the sprite loader reach (streamed statics). The
 * test's alias model is missing, so the loaders behind these never run. */
int r_pixbytes=1;unsigned short d_8to16table[256];int com_filesize;
void Q_memset(void *d,int f,int n){memset(d,f,n);}
void Q_memcpy(void *d,void *s,int n){memcpy(d,s,n);}
byte *COM_LoadStackFile(char *path,void *buffer,int size){return NULL;}
void *Cache_Alloc(cache_user_t *c,int size,char *name){abort();}
void Draw_BeginDisc(void){}
void Draw_EndDisc(void){}
void AW_LogBegin(int log){}
void AW_LogEnd(int log){}
void AW_LogPrintf(int log,const char *format,...){}
server_static_t svs;
void AW_BarrierClip(vec3_t a,vec3_t b,vec3_t c,vec3_t d,edict_t *e,trace_t *t){}
eval_t *GetEdictFieldValue(edict_t *e,char *name){return NULL;}
int SV_ModelIndex(char *name){return 1;}
int AW_NodeVisible(short *bounds){return 1;}
float R_SpriteEntityScale(const entity_t *e){return 1;}
static char subtitle[64];static int subtitles;
/* zone.c's load peak: the Hunk in use (low + high), as after a load. */
int AW_HeapLoadPeak(void){return low+high;}
void AW_UISubtitle(const char *name,const char *text,double duration){strncpy(subtitle,text,sizeof(subtitle)-1);subtitles++;}
/* aw_fog.c's view distance: the setting (0: the world's draw distance),
 * limited on a CHIM map by its world's data, as AW_DrawDistance does. */
int (*aw_chim_view_reach)(void);
/* aw_hud.c: original coordinates on the active frame (the debug HUD's GLOBAL row and cell). */
int (*aw_chim_source)(const float *local,float *world);
/* aw_world.c: the shared conversion's frame half (CHIM-FRAME-SOURCE-CONVERSION-59) */
int (*aw_world_chim_source)(const char *name,const float *local,float *world);
int (*aw_world_chim_local)(const char *name,const float *world,float *local);
int (*aw_world_chim_contains)(const char *name,const float *local);
/* aw_scene.c: a crossing into another frame's cell streams (type 1 crossings, CHIM's window). */
int (*aw_chim_cross)(const float *origin,int *cx,int *cy);
int (*aw_chim_recentre)(int cx,int cy,const float *d,int apply);
int (*aw_chim_pick)(const float *start,const float *end,aw_chim_pick_t *out);	/* aw_inspect.c (the dbg hud pin) */
/* aw_fog.c's far terrain hook and aw_horizon.c's grid rasterizer (tested in
 * aga_chim_far_test.c): here only that the frame's layer is handed over. */
void (*aw_chim_far_draw)(byte colour,int distance);
static const aw_horizon_grid_t *far_drawn;static int far_draws;
void AW_HorizonGrid(const aw_horizon_grid_t *grid,byte colour,int distance,int cull){
    (void)colour;(void)distance;(void)cull;far_drawn=grid;far_draws++;
}
void AW_HorizonGridCounts(long *out){memset(out,0,9*sizeof *out);}
cvar_t aw_drawdistance={"aw_drawdistance","0"};
int AW_DrawDistance(void){
    int r=aw_chim_view_reach?aw_chim_view_reach():0,d=(int)aw_drawdistance.value;
    if(d<=0)d=(int)chim_frame.settings.draw_distance;
    return r>0 && d>r?r:d;
}

/* ---------------------------------------------------------------- world */

/* A world model with one split plane x = 0: leaf 1 in front, leaf 2 behind. */
static model_t world;
static mnode_t world_nodes[1];
static mleaf_t world_leafs[3];
static mplane_t world_plane;
static void make_world(void){
    memset(&world,0,sizeof(world));memset(world_nodes,0,sizeof(world_nodes));memset(world_leafs,0,sizeof(world_leafs));
    memset(&world_plane,0,sizeof(world_plane));world_plane.normal[0]=1;world_plane.type=0;
    world_nodes[0].plane=&world_plane;
    world_nodes[0].children[0]=(mnode_t *)&world_leafs[1];world_nodes[0].children[1]=(mnode_t *)&world_leafs[2];
    world_leafs[0].contents=CONTENTS_SOLID;world_leafs[1].contents=CONTENTS_EMPTY;world_leafs[2].contents=CONTENTS_EMPTY;
    world.nodes=world_nodes;world.leafs=world_leafs;world.numleafs=2;world.type=mod_brush;strcpy(world.name,"maps/chimtest.bsp");
    /* The standing hulls as model.c sets them for every brush model. */
    VectorSet(world.hulls[1].clip_mins,-7.32f,-7.12f,-16.625f);VectorSet(world.hulls[1].clip_maxs,7.32f,7.12f,16.625f);
    VectorSet(world.hulls[2].clip_mins,-32,-32,-24);VectorSet(world.hulls[2].clip_maxs,32,32,64);
}
static int leaf_holds(mleaf_t *leaf,const entity_t *ent){
    efrag_t *ef;
    for(ef=leaf->efrags;ef;ef=ef->leafnext)if(ef->entity==ent)return 1;
    return 0;
}
static int leaf_count(mleaf_t *leaf){efrag_t *ef;int n=0;for(ef=leaf->efrags;ef;ef=ef->leafnext)n++;return n;}
static int world_efrags(void){int i,n=0;for(i=1;i<=world.numleafs;i++)n+=leaf_count(&world.leafs[i]);return n;}
static mleaf_t *leaf_at(float x,float y,float z){vec3_t p;p[0]=x;p[1]=y;p[2]=z;return Mod_PointInLeaf(p,&world);}
static int contents_at(float x,float y,float z){vec3_t p;p[0]=x;p[1]=y;p[2]=z;return SV_PointContents(p);}
/* Every efrag of an entity sits in a leaf of the current world that lists it. */
static void efrags_in_world(const entity_t *ent){
    efrag_t *ef;
    for(ef=ent->efrag;ef;ef=ef->entnext){
        assert(ef->leaf>=world.leafs+1 && ef->leaf<=world.leafs+world.numleafs);
        assert(leaf_holds(ef->leaf,ent));
    }
}
static void free_efrags_clean(void){efrag_t *ef;for(ef=cl.free_efrags;ef;ef=ef->entnext)assert(!ef->leaf);}

/* The frame world obeys Quake's world rules: faces on their node's plane and
 * their vertexes on it, marks inside the surfaces, hull 0 = the node tree.
 * Checked for every node Quake can reach from the root (the incremental pool
 * has free ranges between chunks that nothing reaches). */
static int reached;
static void check_node(mnode_t *n){
    int j,k,e;
    if(n->contents<0)return;
    reached++;
    assert(n>=world.nodes && n<world.nodes+world.numnodes);
    {
        assert(n->plane>=world.planes && n->plane<world.planes+world.numplanes);
        assert(n->firstsurface+n->numsurfaces<=world.numsurfaces);
        for(j=0;j<2;j++){
            mnode_t *c=n->children[j];
            assert(c->parent==n || (mleaf_t *)c==world.leafs);
            if(c->contents<0)assert((mleaf_t *)c>=world.leafs && (mleaf_t *)c<=world.leafs+world.numleafs);
            else assert(c>=world.nodes && c<world.nodes+world.numnodes);
        }
        for(j=n->firstsurface;j<n->firstsurface+n->numsurfaces;j++){
            msurface_t *s=&world.surfaces[j];
            assert(s->plane->dist==n->plane->dist && VectorCompare(s->plane->normal,n->plane->normal));
            for(k=0;k<s->numedges;k++){
                int se=world.surfedges[s->firstedge+k];
                mvertex_t *v;
                e=se<0?-se:se;assert(e>0 && e<world.numedges);
                v=&world.vertexes[world.edges[e].v[se<0?1:0]];
                assert(fabs(DotProduct(v->position,s->plane->normal)-s->plane->dist)<0.01);
            }
        }
    }
    check_node(n->children[0]);check_node(n->children[1]);
}
static void check_world(void){
    int i,j;
    assert(world.nodes==(mnode_t *)world.nodes && world.nodes->contents==0 && world.hulls[0].firstclipnode==0);
    assert(world.hulls[0].lastclipnode==world.numnodes-1 && world.edgecache_count==world.numedges);
    reached=0;check_node(world.nodes);
    assert(reached>0 && reached<=world.numnodes);
    for(i=1;i<=world.numleafs;i++){
        mleaf_t *l=&world.leafs[i];
        for(j=0;j<l->nummarksurfaces;j++)
            assert(l->firstmarksurface[j]>=world.surfaces && l->firstmarksurface[j]<world.surfaces+world.numsurfaces);
    }
    for(i=0;i<400;i++){
        /* Off every plane: Quake sends a point on a plane to the front in hull
         * traces but to the back in Mod_PointInLeaf. */
        vec3_t p;p[0]=-499.63f+(float)((i*37)%1000);p[1]=-499.71f+(float)((i*53)%1000);p[2]=-59.77f+(float)((i*11)%140);
        assert(SV_HullPointContents(&world.hulls[0],0,p)==Mod_PointInLeaf(p,&world)->contents);
    }
}

/* ---------------------------------------------------------------- helpers */

static const char *frame_map="{\n\"classname\" \"worldspawn\"\n\"_chim_frame\" \"0 0\"\n}\n{\n\"classname\" \"info_player_start\"\n}\n";
/* _chim_frame outside the worldspawn does not count. */
static const char *plain_map="{\n\"classname\" \"worldspawn\"\n\"wad\" \"x.wad\"\n}\n{\n\"_chim_frame\" \"0 0\"\n}\n";

static void reset_engine(void){
    low=high=0;memset(heap,0,HEAP_BYTES);
    host_parms.memsize=HEAP_BYTES;host_parms.membase=heap;
    memset(&cl,0,sizeof(cl));memset(&cls,0,sizeof(cls));memset(&sv,0,sizeof(sv));
    make_world();
    R_ClearEfrags(false);
}
/* SV_SpawnServer's order: world model and area nodes, then the catalogue;
 * then three actors are spawned and linked, and the client connects. */
static void begin_map(const char *entities){
    int i;
    if(getenv("CHIM_DEBUG"))set_cvar("chim_debug",(float)atoi(getenv("CHIM_DEBUG")));
    /* The full-zone methods (CHIM-CHUNK-LOAD-FAIL-33): 0 is the first method of each. */
    if(getenv("CHIM_RELEASE"))set_cvar("chim_release",(float)atoi(getenv("CHIM_RELEASE")));
    if(getenv("CHIM_PARTIAL"))set_cvar("chim_partial",(float)atoi(getenv("CHIM_PARTIAL")));
    strcpy(sv.name,"chimtest");sv.active=true;
    VectorSet(world.mins,-384,-384,-1024);VectorSet(world.maxs,384,384,2048);
    sv.worldmodel=&world;sv.models[1]=&world;
    memset(edicts,0,sizeof(edicts));sv.edicts=edicts;sv.num_edicts=5;sv.max_edicts=8;
    /* Edict 0 is the world, as SV_SpawnServer sets it up. */
    edicts[0].v.modelindex=1;edicts[0].v.solid=SOLID_BSP;edicts[0].v.movetype=MOVETYPE_PUSH;
    SV_ClearWorld();
    AW_SceneryBegin(entities);
    VectorSet(edicts[2].v.origin,64,64,40);edicts[2].v.movetype=MOVETYPE_STEP;
    VectorSet(edicts[3].v.origin,-330,-330,40);edicts[3].v.movetype=MOVETYPE_STEP;
    VectorSet(edicts[4].v.origin,-330,-330,40);edicts[4].v.movetype=MOVETYPE_PUSH;
    for(i=2;i<5;i++){
        edicts[i].v.modelindex=2;VectorSet(edicts[i].v.mins,-8,-8,-8);VectorSet(edicts[i].v.maxs,8,8,8);
        SV_LinkEdict(&edicts[i],false);
    }
    cls.signon=SIGNONS;cl.worldmodel=&world;cl.viewentity=1;
}
/* An edict's leaf numbers name the leaf of the world holding its origin. */
static void edict_leaf_ok(edict_t *e){
    int leafnum=(int)(Mod_PointInLeaf(e->v.origin,&world)-world.leafs)-1,i;
    for(i=0;i<e->num_leafs;i++)if(e->leafnums[i]==leafnum)return;
    assert(!"edict not linked to its own leaf");
}
/* Host_ClearMemory's order: the efrag pool goes first, then the catalogue. */
static void end_map(void){
    R_ClearEfrags(true);
    AW_SceneryClear();
    /* The map's own world model is back as it was loaded. */
    assert(world.nodes==world_nodes && world.leafs==world_leafs && world.numleafs==2 && !world.edgecache);
    Hunk_FreeToLowMark(0);
    make_world();
}
static void frame_at(float x,float y,float z){
    host_framecount++;r_framecount++;
    VectorSet(cl_entities[1].origin,x,y,z);
    AW_SceneryLink();
    assert(ChimZone_Check_Integrity());
}
static int active_count(void){return chim_frame.active;}
static int entry_at(float x,float y){
    int i;
    for(i=0;i<chim_frame.count;i++){chim_entry_t *e=&chim_frame.entries[i];
        if(x>=e->low[0] && x<e->high[0] && y>=e->low[1] && y<e->high[1])return i;}
    return -1;
}
/* Every placement of an active chunk is drawn by exactly one chunk, the owner
 * when it is active; efrags in the world leaves are exactly those linked. */
int ChimChunks_GoneNow(unsigned pid);   /* CHIM-GONE-LIST-64-CAP-68: 1 while the placement is taken or disabled */
static int check_once(void){
    static unsigned char seen[1024];
    int i,j,linked=0,leaves=0,n,efrags,one,most,ef_n;efrag_t *ef;
    memset(seen,0,sizeof(seen));
    for(i=0;i<chim_frame.count;i++){
        chim_entry_t *e=&chim_frame.entries[i];chim_chunk_t *c=e->chunk.data;
        if(e->state!=CHIM_STATE_ACTIVE)continue;
        for(j=0;j<c->records;j++){
            chim_place_t *p=&c->places[j];
            if(!p->linked){assert(!p->ent.efrag);continue;}
            assert(p->pid<1024 && !seen[p->pid]);seen[p->pid]=1;linked++;
            if(j>=c->owned)assert(chim_frame.entries[p->owner].state!=CHIM_STATE_ACTIVE || chim_frame.entries[p->owner].partial);
            /* Drawn (efrags) unless the view chunk's placement list hides it. */
            if(p->leaves){assert(p->ent.model && p->ent.efrag);leaves+=p->leaves;}
            else assert(p->ent.model && !p->ent.efrag && chim_frame.view_entry>=0);
        }
    }
    for(i=0;i<chim_frame.count;i++){
        chim_entry_t *e=&chim_frame.entries[i];chim_chunk_t *c=e->chunk.data;
        if(e->state!=CHIM_STATE_ACTIVE)continue;
        /* Every placement drawn by one chunk, unless the story hides it (0.5)
         * or its chunk is partially active and its model has no room yet
         * (CHIM-CHUNK-LOAD-FAIL-33): only a partial chunk lacks a model. */
        for(j=0;j<c->records;j++){
            if(!c->places[j].ent.model){assert(e->partial && !c->places[j].linked);continue;}
            assert(seen[c->places[j].pid] || ((c->places[j].flags&CHIM_RECORD_STORY_HIDDEN) &&
                chim_story_hidden && chim_story_hidden()) || ChimChunks_GoneNow(c->places[j].pid));   /* taken/disabled */
        }
        if(!e->partial)for(j=0;j<c->models;j++)assert(c->model_list[j].model);
    }
    ChimChunks_Counts(&n,&efrags,&one,&most);
    assert(n==linked && efrags==leaves);
    {int sc,sl,se,sm,sb;ChimStatics_Counts(&sc,&sl,&se,&sm,&sb);leaves+=se;}
    for(i=0;i<cl.num_statics;i++){efrags_in_world(&cl_static_entities[i]);for(ef_n=0,ef=cl_static_entities[i].efrag;ef;ef=ef->entnext)ef_n++;leaves+=ef_n;}
    assert(world_efrags()==leaves);
    free_efrags_clean();
    return linked;
}
static model_t *placement_any(void){
    int i,j;
    for(i=0;i<chim_frame.count;i++){
        chim_entry_t *e=&chim_frame.entries[i];chim_chunk_t *c=e->chunk.data;
        if(e->state!=CHIM_STATE_ACTIVE)continue;
        for(j=0;j<c->records;j++)if(c->places[j].linked)return c->places[j].ent.model;
    }
    abort();
}
static chim_place_t *placement(unsigned pid){
    int i,j;
    for(i=0;i<chim_frame.count;i++){
        chim_entry_t *e=&chim_frame.entries[i];chim_chunk_t *c=e->chunk.data;
        if(e->state!=CHIM_STATE_ACTIVE)continue;
        /* The fixture's ids; a later frame of a world counts on from its first id. */
        for(j=0;j<c->records;j++)if(c->places[j].pid==pid+chim_frame.first_pid && c->places[j].linked)return &c->places[j];
    }
    return NULL;
}

/* The trace a world.c brush entity gives for the same model, origin and yaw. */
static trace_t reference(model_t *m,const vec3_t origin,float yaw,vec3_t a,vec3_t mins,vec3_t maxs,vec3_t b){
    edict_t e;
    memset(&e,0,sizeof(e));e.v.solid=SOLID_BSP;e.v.movetype=MOVETYPE_PUSH;e.v.modelindex=3;
    VectorCopy(origin,e.v.origin);e.v.angles[1]=yaw;sv.models[3]=m;
    return SV_ClipMoveToEntity(&e,a,mins,maxs,b);
}
/* The world's own trace (hull 1 of the frame world). */
static trace_t world_trace(vec3_t a,vec3_t mins,vec3_t maxs,vec3_t b){
    static const vec3_t zero={0,0,0};
    return reference(&world,zero,0,a,mins,maxs,b);
}
static trace_t chim_trace(vec3_t a,vec3_t mins,vec3_t maxs,vec3_t b){
    trace_t t;
    memset(&t,0,sizeof(t));t.fraction=1;VectorCopy(b,t.endpos);
    AW_SceneryClip(a,mins,maxs,b,&t);
    return t;
}
static int close3(const vec3_t a,const vec3_t b){return fabs(a[0]-b[0])<1e-3 && fabs(a[1]-b[1])<1e-3 && fabs(a[2]-b[2])<1e-3;}
static void same_trace(const trace_t *a,const trace_t *b){
    assert(fabs(a->fraction-b->fraction)<1e-5);
    assert(a->allsolid==b->allsolid && a->startsolid==b->startsolid);
    assert(close3(a->endpos,b->endpos));
    if(a->fraction<1)assert(close3(a->plane.normal,b->plane.normal));
}

/* ---------------------------------------------------------------- scenarios */

static void legacy(void){
    reset_engine();Chim_Init();
    assert(!aw_chim_map_begin && !aw_chim_link && !aw_chim_clip && !aw_chim_player && !aw_chim_map_end);
    assert(!aw_chim_frozen && !aw_chim_spawn && !aw_chim_rcount && !aw_chim_town_map && !aw_chim_source && !aw_chim_pick);
    assert(!aw_world_chim_source && !aw_world_chim_local && !aw_world_chim_contains);  /* the region table alone */
    begin_map(frame_map);frame_at(0,0,40);
    assert(!Chim_Active() && low==0 && opens==0);
    printf("legacy ok\n");
}

static void inactive(void){
    reset_engine();Chim_Init();
    assert(aw_chim_map_begin && aw_chim_link && aw_chim_clip && aw_chim_player && aw_chim_map_end);
    assert(aw_chim_pick);
    assert(aw_chim_frozen && aw_chim_spawn && aw_chim_rcount && aw_chim_town_map && aw_chim_source);
    {float l[3]={1,2,3},w[3];assert(!aw_chim_source(l,w));} /* no frame map yet */
    {   /* the shared conversion's frame half: set, and silent before any frame map */
        float l[3]={1,2,3},w[3];assert(aw_world_chim_source && aw_world_chim_local && aw_world_chim_contains);
        assert(!aw_world_chim_source("chimtest",l,w) && !aw_world_chim_local("chimtest",l,w) &&
               !aw_world_chim_contains("chimtest",l));
    }
    {   /* A town runs as its CHIM frame map when maps/<town>-chim.bsp exists. */
        FILE *f;mkdir("maps",0777);f=fopen("maps/balmora-chim.bsp","wb");assert(f);fputs("x",f);fclose(f);
        assert(!strcmp(aw_chim_town_map("balmora"),"maps/balmora-chim.bsp"));
        assert(!aw_chim_town_map("seyda") && !strcmp(aw_chim_town_map("balmora"),"maps/balmora-chim.bsp"));
        set_cvar("chim_towns",0);assert(!aw_chim_town_map("balmora"));set_cvar("chim_towns",1);
        assert(aw_chim_town_map("balmora"));
        /* "chim" lists every town of the table with its mode. */
        console_used=0;console[0]=0;console_capture=1;assert(chim_command);chim_command();
        assert(strstr(console,"balmora      CHIM: maps/balmora-chim.bsp"));
        assert(strstr(console,"seyda        legacy (no frame map)"));
        /* The entity budgets are stated with the defines' names. */
        assert(strstr(console,"limits: static entities 0 of 512 (MAX_STATIC_ENTITIES)") && strstr(console,"(MAX_MSGLEN)"));
        set_cvar("chim_towns",0);console_used=0;console[0]=0;chim_command();
        assert(strstr(console,"balmora      legacy (chim_towns 0)"));
        set_cvar("chim_towns",1);console_capture=0;
        remove("maps/balmora-chim.bsp");
    }
    {   /* No CHIM fields on a map that is not a CHIM frame. */
        char text[256]="";assert(!aw_chim_rcount(text,sizeof text,1) && !text[0]);
    }
    opens=0;begin_map(plain_map);frame_at(0,0,40);
    assert(!Chim_Active() && low==0 && opens==0);
    end_map();
    printf("inactive ok\n");
}

static msurface_t *stay_surf,*leave_surf;
static surfcache_t *stay_block,*leave_block;

static void ring(void){
    vec3_t mins={-7.32f,-7.12f,-16.625f},maxs={7.32f,7.12f,16.625f},a,b;
    trace_t t,r;chim_place_t *p;int i,k,ticks,models,busy,linked;
    unsigned long before;
    reset_engine();Chim_Init();
    begin_map(frame_map);
    assert(Chim_Active() && low>0);
    {   /* The inverse of chim_tp: world = local x 4 + frame centre (Z x 4). */
        float l[3]={10,-3.5f,5},w[3];
        assert(aw_chim_source(l,w));
        assert(w[0]==40+chim_frame.frame.centre[0] && w[1]==-14+chim_frame.frame.centre[1] && w[2]==20);
    }
    {   /* CHIM-FRAME-SOURCE-CONVERSION-59: the shared conversion's frame half answers for this frame map only, both
         * ways (one the inverse of the other), finite numbers only, inside the chunk grid only. */
        float l[3]={10,-3.5f,5},w[3],back[3],far[3]={1e6f,0,0},bad[3]={0,0,NAN},edge[3];
        assert(aw_world_chim_source("chimtest",l,w));
        assert(w[0]==40+chim_frame.frame.centre[0] && w[1]==-14+chim_frame.frame.centre[1] && w[2]==20);
        assert(aw_world_chim_local("chimtest",w,back) && back[0]==l[0] && back[1]==l[1] && back[2]==l[2]);
        assert(!aw_world_chim_source("vf0000",l,w) && !aw_world_chim_local("seyda",w,back));  /* another map */
        assert(!aw_world_chim_source(NULL,l,w) && !aw_world_chim_source("chimtest",bad,w) &&
               !aw_world_chim_local("chimtest",bad,back));
        assert(aw_world_chim_contains("chimtest",l) && !aw_world_chim_contains("chimtest",far));
        assert(!aw_world_chim_contains("vf0000",l) && !aw_world_chim_contains("chimtest",bad));
        edge[0]=chim_frame.frame.low[0]+10;edge[1]=0;edge[2]=0;assert(!aw_world_chim_contains("chimtest",edge));
        edge[0]=chim_frame.frame.low[0]+30;assert(aw_world_chim_contains("chimtest",edge));
        printf("frame conversion ok\n");
    }
    /* Prime: the whole ring is loaded before the first frame. */
    frame_at(64,64,40);
    assert(active_count()>0 && !ChimModels_Busy());
    for(i=0;i<chim_frame.count;i++){
        chim_entry_t *e=&chim_frame.entries[i];
        float r=chim_frame.settings.draw_distance+chim_frame.settings.hysteresis;
        assert((e->state==CHIM_STATE_ACTIVE)==(e->distance<=r*r));
    }
    linked=check_once();
    models=(int)chim_world.model_loads;
    printf("prime: active=%d loaded=%d linked=%d models=%lu textures=%lu reads=%lu bytes=%lu streamed=%lu\n",
        chim_frame.active,chim_frame.loaded,linked,chim_world.model_loads,chim_world.texture_loads,
        chim_world.reads,chim_world.bytes_read,chim_world.streamed_models);
    /* Shared model 0 placed by pid 0 and pid 2: one model block. */
    {
        chim_zone_stats_t s;ChimZone_Stats(&s);
        assert(s.kind_blocks[CHIM_KIND_MODEL]==models);
        printf("zone: used=%lu models=%d/%lu textures=%d/%lu chunks=%d/%lu terrain=%d/%lu index=%lu buffer=%lu\n",
            s.used_bytes,s.kind_blocks[CHIM_KIND_MODEL],s.kind_bytes[CHIM_KIND_MODEL],
            s.kind_blocks[CHIM_KIND_TEXTURE],s.kind_bytes[CHIM_KIND_TEXTURE],
            s.kind_blocks[CHIM_KIND_CHUNK],s.kind_bytes[CHIM_KIND_CHUNK],
            s.kind_blocks[CHIM_KIND_TERRAIN],s.kind_bytes[CHIM_KIND_TERRAIN],
            s.kind_bytes[CHIM_KIND_INDEX],s.kind_bytes[CHIM_KIND_BUFFER]);
    }
    check_world();
    /* The world is the map's own model; the terrain is in it. */
    assert(world.numleafs>active_count() && world.numsurfaces>=active_count() && world.lightdata);
    /* pid 0: model 0 at (32,32,0), inside one chunk: one air leaf. */
    p=placement(0);assert(p && p->leaves==1 && leaf_holds(leaf_at(32,32,40),&p->ent));
    /* pid 4: model 1 at (0,32,0), box y -9..73: four chunks, four air leaves. */
    p=placement(4);assert(p && p->leaves==4 && leaf_holds(leaf_at(-64,32,40),&p->ent) && leaf_holds(leaf_at(64,32,40),&p->ent));
    assert(leaf_holds(leaf_at(-64,-64,40),&p->ent) && leaf_holds(leaf_at(64,-64,40),&p->ent));
    /* Culling by leaf: when only the leaf west of x = 0 is visible,
     * R_StoreEfrags (from R_RecursiveWorldNode for visible leaves) sends
     * exactly the placements linked there, each once. */
    {
        int sent,one,placements,expect=0,j;mleaf_t *west=leaf_at(-64,32,40);
        r_framecount++;cl_numvisedicts=0;
        R_StoreEfrags(&west->efrags);
        for(i=0;i<chim_frame.count;i++){
            chim_chunk_t *c=chim_frame.entries[i].chunk.data;
            if(chim_frame.entries[i].state!=CHIM_STATE_ACTIVE)continue;
            for(j=0;j<c->records;j++)if(c->places[j].linked && leaf_holds(west,&c->places[j].ent))expect++;
        }
        ChimChunks_LastFrame(&sent,&one,&placements);
        assert(sent==expect && sent>=1 && sent<placements && cl_numvisedicts==leaf_count(west));
        assert(placement(4)->ent.visframe==r_framecount && placement(0)->ent.visframe!=r_framecount);
        printf("leaf culling: %d of %d placements sent\n",sent,placements);
    }
    /* The PVS: each chunk's row (it sees its neighbours) became a leaf row;
     * leaves of a chunk two away are not potentially visible. */
    {
        mleaf_t *here=leaf_at(64,64,40),*near=leaf_at(-64,64,40),*far=leaf_at(-200,64,40);
        byte *vis=Mod_LeafPVS(here,&world);
        int ni=(int)(near-world.leafs)-1,fi=(int)(far-world.leafs)-1;
        assert(here->compressed_vis && far->contents==CONTENTS_EMPTY);
        assert(vis[ni>>3]&(1<<(ni&7)));
        assert(!(vis[fi>>3]&(1<<(fi&7))));
        printf("pvs: leaf %d sees %d, not %d\n",(int)(here-world.leafs),(int)(near-world.leafs),(int)(far-world.leafs));
    }
    /* Contents: ground solid, air empty, the pond chunk water. */
    assert(contents_at(64,64,-5)==CONTENTS_SOLID && contents_at(64,64,5)==CONTENTS_EMPTY);
    i=entry_at(-330,-330);
    if(chim_frame.entries[i].state==CHIM_STATE_ACTIVE)assert(contents_at(-330,-330,-10)==CONTENTS_WATER);
    /* Actors: one in the ring runs, one outside it is frozen, a pusher never. */
    assert(!ChimChunks_Frozen(&edicts[2]) && !ChimChunks_Frozen(&edicts[4]));
    assert(ChimChunks_Frozen(&edicts[3])==(chim_frame.entries[i].state!=CHIM_STATE_ACTIVE));
    edict_leaf_ok(&edicts[2]);edict_leaf_ok(&edicts[3]);
    ChimChunks_Report();ChimGraft_Report();
    /* Collision: straight down onto pid 0, the same as world.c's. */
    p=placement(0);
    VectorSet(a,32,32,200);VectorSet(b,32,32,40);
    t=chim_trace(a,mins,maxs,b);r=reference(p->ent.model,p->ent.origin,0,a,mins,maxs,b);
    printf("down: chim %g %g %d %d ref %g %g %d %d\n",t.fraction,t.endpos[2],t.allsolid,t.startsolid,r.fraction,r.endpos[2],r.allsolid,r.startsolid);
    assert(t.fraction<1 && fabs(t.endpos[2]-(64+16.625))<0.1);
    same_trace(&t,&r);
    /* Yawed pid 3 (model 1, yaw 45) from 16 directions. The view from the
     * chunk at (64,64) does not list it (format 0.3 placement row): not
     * drawn, still solid. */
    p=placement(3);assert(p && p->ent.angles[1]==45 && !p->leaves && !p->ent.efrag && ChimChunks_Hidden()==1);
    for(k=0;k<16;k++){
        VectorSet(a,p->ent.origin[0]+60*cos(k*M_PI/8),p->ent.origin[1]+60*sin(k*M_PI/8),p->ent.origin[2]+20);
        VectorCopy(p->ent.origin,b);b[2]+=20;
        t=chim_trace(a,mins,maxs,b);r=reference(p->ent.model,p->ent.origin,45,a,mins,maxs,b);
        assert(t.fraction<1);same_trace(&t,&r);
    }
    /* dbg hud pin (INSPECT-CHIM-PLACEMENT-UNNAMED-42): a point ray onto pid 3 names that placement
     * record (reference, cell, model name from the index) at the point-hull trace's distance; a ray
     * that misses every placement names nothing. */
    {
        aw_chim_pick_t hit;vec3_t zero={0,0,0};
        VectorSet(a,p->ent.origin[0]+60,p->ent.origin[1],p->ent.origin[2]+20);
        VectorCopy(p->ent.origin,b);b[2]+=20;
        r=reference(p->ent.model,p->ent.origin,45,a,zero,zero,b);assert(r.fraction<1);
        assert(aw_chim_pick(a,b,&hit)==1 && hit.pid==p->pid && hit.ref==1000+p->pid-chim_frame.first_pid && hit.model==1);
        assert(fabs(hit.fraction-r.fraction)<1e-4 && !strcmp(hit.name,"m1") && hit.cell_x==0 && hit.cell_y==0);
        assert(close3(hit.origin,p->ent.origin) && hit.yaw==45);
        VectorSet(a,100,-15,200);VectorSet(b,100,-15,150);
        assert(aw_chim_pick(a,b,&hit)==0 && !hit.name[0]);
    }
    /* Terrain is the world's hull: ground at z = 0, also across a chunk edge. */
    VectorSet(a,100,-15,200);VectorSet(b,100,-15,-100);
    t=world_trace(a,mins,maxs,b);assert(t.fraction<1 && fabs(t.endpos[2]-16.625)<0.1 && t.plane.normal[2]>0.99);
    VectorSet(a,-60,10,30);VectorSet(b,60,10,30);
    t=world_trace(a,mins,maxs,b);assert(t.fraction==1 && !t.startsolid);
    /* Placements no longer carry the terrain: their own clip misses it. */
    VectorSet(a,100,-15,200);VectorSet(b,100,-15,-100);
    t=chim_trace(a,mins,maxs,b);assert(t.fraction==1);
    /* Nothing collides in a chunk that is not active. */
    i=entry_at(-200,-200);assert(i>=0 && chim_frame.entries[i].state!=CHIM_STATE_ACTIVE);
    VectorSet(a,-200,-200,200);VectorSet(b,-200,-200,-100);
    t=world_trace(a,mins,maxs,b);assert(t.fraction==1);
    /* A static entity (as CL_ParseStatic links one) and a surface cache
     * block on a chunk that stays in the ring on the trip east and back
     * (x 256..384), and one on a chunk that leaves it (x -128..0). */
    {
        static surfcache_t stay,leave;
        cl_static_entities[0].model=placement(0)->ent.model;VectorSet(cl_static_entities[0].origin,40,90,0);
        cl.num_statics=1;R_AddEfrags(&cl_static_entities[0]);
        stay_surf=leaf_at(320,64,40)->firstmarksurface[0];stay_surf->cachehead=&stay;stay.owner=&stay_surf->cachehead;
        leave_surf=leaf_at(-64,-64,40)->firstmarksurface[0];leave_surf->cachehead=&leave;leave.owner=&leave_surf->cachehead;
        stay_block=&stay;leave_block=&leave;
        check_once();
    }

    /* Reach copy: east of the frame, pid 1's owner chunk drops out of the
     * active ring while the chunk holding its reach copy stays. */
    set_cvar("chim_read_kib",4);
    for(ticks=0;ticks<200;ticks++)frame_at(440,64,40);
    assert(!ChimModels_Busy());
    i=entry_at(64,64);assert(chim_frame.entries[i].state!=CHIM_STATE_ACTIVE);
    p=placement(1);assert(p);
    /* Another view chunk lists pid 3 again: drawn. */
    {chim_place_t *q=placement(3);assert(!q || q->leaves>0);}
    {
        int owner=p->owner,holder=-1,j;
        for(j=0;j<chim_frame.count;j++){chim_chunk_t *c=chim_frame.entries[j].chunk.data;
            if(chim_frame.entries[j].state==CHIM_STATE_ACTIVE && p>=c->places && p<c->places+c->records)holder=j;}
        assert(holder>=0 && holder!=owner && chim_frame.entries[owner].state!=CHIM_STATE_ACTIVE);
    }
    check_once();
    /* Back: the owner takes over its placement again. */
    for(ticks=0;ticks<200;ticks++)frame_at(64,64,40);
    p=placement(1);assert(p);
    {
        chim_chunk_t *c=chim_frame.entries[p->owner].chunk.data;
        assert(p>=c->places && p<c->places+c->owned);
    }
    check_once();
    check_world();
    /* The cache block of the chunk that stayed moved with its surface; the
     * other one was let go. */
    assert(stay_block->owner && *stay_block->owner==stay_block && stay_block->owner==&leaf_at(320,64,40)->firstmarksurface[0]->cachehead);
    assert(!leave_block->owner);
    efrags_in_world(&cl_static_entities[0]);
    edict_leaf_ok(&edicts[2]);edict_leaf_ok(&edicts[3]);
    printf("reach copies ok\n");

    /* Walk to the far corner with a small budget: model 0 is shared with
     * pid 2 there and is not read again; reads stay within the budget. */
    before=chim_world.model_loads;busy=0;
    {
        /* Pack reads plus the section reads of a stream (model.c's counter). */
        unsigned long last=chim_world.bytes_read+aw_load_disk_bytes,most=0,now,urgent=0,was;int margin,ahead,urgent_frames=0;
        ChimChunks_Streaming(&margin,&was,&ahead);
        for(ticks=0;ticks<400;ticks++){
            frame_at(-200,-200,40);
            now=chim_world.bytes_read+aw_load_disk_bytes;
            ChimChunks_Streaming(&margin,&urgent,&ahead);
            /* The jump lands the player where nothing is loaded: the chunks
             * within the collision margin load at once, past the budget when
             * they must (ground first); the ground under the player is there
             * from the first frame. Every other frame keeps the budget. */
            if(!ticks)assert(chim_frame.entries[entry_at(-200,-200)].grafted);
            if(urgent!=was)urgent_frames++;
            else if(now-last>most)most=now-last;
            was=urgent;last=now;
            if(ChimModels_Busy())busy++;
        }
        printf("walk: model loads %lu, streamed frames %d, largest frame read %lu (budget 4096, buffer %d, largest lump 40000), %d frames with urgent loads\n",
            chim_world.model_loads-before,busy,most,chim_world.buffer_bytes,urgent_frames);
        assert(urgent_frames<=2);
        /* A frame reads its budget plus at most one unit: a whole image that
         * fits the loading buffer, or one section of a streamed image. */
        assert(most<=4096+40000+1024 && most<=4096+(unsigned long)chim_world.buffer_bytes+40000);
    }
    i=entry_at(-200,-200);assert(chim_frame.entries[i].state==CHIM_STATE_ACTIVE);
    p=placement(2);assert(p && p->model==0);
    check_once();
    /* The big model (id 2, larger than the loading buffer) was streamed, and
     * it is the only model read on this walk: model 0 is shared. */
    assert(chim_world.streamed_models==1 && busy>=1 && chim_world.model_loads-before==1);
    p=placement(5);assert(p && p->model==2);
    /* The pond is in the world now: water, and its actor runs. */
    check_world();
    assert(contents_at(-330,-330,-10)==CONTENTS_WATER && contents_at(-330,-330,10)==CONTENTS_EMPTY);
    assert(!ChimChunks_Frozen(&edicts[3]) && ChimChunks_Frozen(&edicts[2])==(chim_frame.entries[entry_at(64,64)].state!=CHIM_STATE_ACTIVE));
    edict_leaf_ok(&edicts[3]);
    {
        int rebuilds,grafts,leafs,surfs,bytes;
        ChimGraft_Stats(&rebuilds,&grafts,&leafs,&surfs,&bytes);
        printf("frame world: %d rebuilds, %d chunks, %d leaves, %d surfaces, %d bytes\n",rebuilds,grafts,leafs,surfs,bytes);
        assert(grafts==active_count() && rebuilds>=3);
        /* dbg rcount's CHIM fields: active/grafted/loaded chunks first. */
        {
            char text[256];int a2,g2,l2;
            assert(aw_chim_rcount(text,sizeof text,1));
            printf("rcount fields:%s%c",text,10);
            assert(sscanf(text," | chim %d/%d/%d",&a2,&g2,&l2)==3 && a2==active_count() && g2==grafts && l2==chim_frame.loaded);
            assert(strstr(text," rb ") && strstr(text," pool ") && strstr(text," zone ") && strstr(text," op "));
        }
    }
    VectorSet(a,-200,-200,200);VectorSet(b,-200,-200,40);
    t=chim_trace(a,mins,maxs,b);assert(t.fraction<1 && fabs(t.endpos[2]-(64+16.625))<0.1);

    /* Map change: everything goes with the Hunk; no locked block is left. */
    end_map();
    {
        chim_zone_stats_t s;ChimZone_Stats(&s);
        assert(s.banks==0 && s.blocks==0);
    }
    assert(!Chim_Active());
    {float l[3]={10,-3.5f,5},w[3];assert(!aw_world_chim_source("chimtest",l,w) && !aw_world_chim_contains("chimtest",l));}
    printf("ring ok\n");
}

/* A zone that holds the ring but not the whole frame: walking around evicts
 * least recently used models and chunks and reloads them when needed. */
static void evict(void){
    int ticks,i;chim_zone_stats_t s;
    reset_engine();Chim_Init();
    set_cvar("chim_zone_kib",(float)atoi(getenv("CHIM_ZONE_KIB")));
    set_cvar("chim_reserve_kib",0);
    begin_map(frame_map);assert(Chim_Active());
    for(i=0;i<4;i++){
        float x=i&1?-180:180,y=i&2?-180:180;
        for(ticks=0;ticks<100;ticks++)frame_at(x,y,40);
        check_once();
    }
    for(ticks=0;ticks<100;ticks++)frame_at(180,180,40);
    check_once();
    /* With room for the frame world, every active chunk is grafted; when a
     * rebuild finds no room, the chunks wait ungrafted and their actors stay
     * frozen. */
    {
        int rebuilds,grafts,leafs,surfs,bytes,grafted=0;
        ChimGraft_Stats(&rebuilds,&grafts,&leafs,&surfs,&bytes);
        for(i=0;i<chim_frame.count;i++){
            grafted+=chim_frame.entries[i].grafted;
            if(chim_frame.entries[i].grafted)assert(chim_frame.entries[i].state==CHIM_STATE_ACTIVE);
        }
        printf("evict: %d active, %d grafted, %d rebuilds\n",active_count(),grafted,rebuilds);
        assert(grafted==grafts);
        /* Rebuilds that found no room were retried and the world caught up. */
        assert(grafted==active_count());
        assert(ChimChunks_Frozen(&edicts[2])==!chim_frame.entries[entry_at(64,64)].grafted);
        /* CHIM-COLLISION-WALKS-67: the collision's ground at a point is the grafted chunk under it (aw_ambient.c asks
         * it before a resident's step) */
        assert(!aw_chim_ground ||
               aw_chim_ground(edicts[2].v.origin)==(!Chim_Active() || chim_frame.entries[entry_at(64,64)].grafted));
        /* CREATURE-HOSTILE-FLEES-67: the chunk's lowest and highest ground are its directory row's, grafted or not
         * (aw_combat.c asks them for a fighter beyond the collision) */
        if(aw_chim_ground_span && Chim_Active()){
            float zmin=-1e9f,zmax=-1e9f;
            assert(aw_chim_ground_span(edicts[2].v.origin,&zmin,&zmax));
            assert(zmin==(float)chim_frame.entries[entry_at(64,64)].disk.zmin &&
                   zmax==(float)chim_frame.entries[entry_at(64,64)].disk.zmax);
        }
    }
    ChimZone_Stats(&s);
    printf("evict: evictions=%lu failures=%lu model_loads=%lu chunk_loads=%lu failed=%lu\n",
        s.evictions,s.failures,chim_world.model_loads,chim_world.chunk_loads,chim_world.failed_loads);
    /* A small zone evicts (LRU) or, when locked blocks leave no run large
     * enough, fails at once without evicting anything (H15). */
    printf("evict: unsatisfiable requests %lu%c",ChimZone_Unsatisfiable(),10);
    assert(s.evictions>0 || ChimZone_Unsatisfiable()>0);
    end_map();
    printf("evict ok\n");
}

/* CHIM-CHUNK-LOAD-FAIL-33: a zone too small for the ring's models. The
 * chunks within the collision margin of the player must always have their
 * ground in the frame world (no hole to fall into), a model without room
 * must not keep its chunk's ground out (partial activation), and loads must
 * not chase each other (thrash). CHIM_FIRST_METHOD runs chim_release 0 and
 * chim_partial 0 and expects the hole the owner fell through. */
static int ground_holes(float x,float y){
    int i,n=0;float m=chim_frame.settings.collision_margin;
    for(i=0;i<chim_frame.count;i++){chim_entry_t *e=&chim_frame.entries[i];
        float dx=x<e->low[0]?e->low[0]-x:x>e->high[0]?x-e->high[0]:0;
        float dy=y<e->low[1]?e->low[1]-y:y>e->high[1]?y-e->high[1]:0;
        if(dx*dx+dy*dy<=m*m && !(e->state==CHIM_STATE_ACTIVE && e->grafted))n++;}
    return n;
}
static void fullzone(void){
    static chim_user_t hog[64];
    int ticks,i,n=0,holes=0,steps=0,first=getenv("CHIM_FIRST_METHOD")!=NULL,k,e5;
    unsigned long band,ring,partial,zone,data,loads0;chim_zone_stats_t s;
    reset_engine();Chim_Init();
    set_cvar("chim_zone_kib",256);
    set_cvar("chim_reserve_kib",0);
    if(first){set_cvar("chim_release",0);set_cvar("chim_partial",0);}
    begin_map(frame_map);assert(Chim_Active());
    for(ticks=0;ticks<60;ticks++)frame_at(32,32,40);
    check_once();
    /* Starve the zone: nothing cached, and no free run of 30 KiB or more,
     * so model 2 (about 43 KB) never has room while the rest does. */
    for(k=1;k<CHIM_KINDS;k++)ChimZone_EvictKind(k,NULL);
    for(ChimZone_Stats(&s);s.largest_free>30*1024 && n<64;ChimZone_Stats(&s),n++){
        assert(ChimZone_Alloc(&hog[n],s.largest_free-30*1024,CHIM_KIND_BUFFER,99));
        ChimZone_Lock(hog[n].data);
    }
    assert(ChimZone_LargestUnlocked()<=30*1024);
    loads0=chim_world.model_loads;
    /* The pond chunk, where model 2 stands: its ground must be there. */
    e5=entry_at(-330,-300);
    for(ticks=0;ticks<120;ticks++){frame_at(-330,-300,40);if(ticks>=10){holes+=ground_holes(-330,-300)>0;steps++;}}
    check_once();
    ChimChunks_Pressure(&band,&ring,&partial,&zone,&data);
    printf("fullzone %s: %d of %d steps with a hole under the player; failed %lu for room, %lu bad data; released %lu+%lu; partial %lu; model loads %lu%c",
        first?"first method":"default",holes,steps,zone,data,band,ring,partial,chim_world.model_loads-loads0,10);
    assert(!data && zone>0);
    if(first)assert(holes==steps && chim_frame.entries[e5].state!=CHIM_STATE_ACTIVE);
    else{
        assert(holes==0 && partial>0);
        assert(chim_frame.entries[e5].state==CHIM_STATE_ACTIVE && chim_frame.entries[e5].partial);
        /* The model arrives when there is room, and the chunk completes. */
        for(i=0;i<n;i++){ChimZone_Unlock(hog[i].data);ChimZone_Free(&hog[i]);}
        for(ticks=0;ticks<120;ticks++)frame_at(-330,-300,40);
        check_once();
        assert(chim_frame.entries[e5].state==CHIM_STATE_ACTIVE && !chim_frame.entries[e5].partial);
        n=0;
    }
    /* No loads chasing each other while starved. */
    assert(chim_world.model_loads-loads0<=8);
    for(i=0;i<n;i++){ChimZone_Unlock(hog[i].data);ChimZone_Free(&hog[i]);}
    end_map();
    set_cvar("chim_release",2);set_cvar("chim_partial",1);
    printf("fullzone ok%c",10);
}

/* CHIM-ZONE-RELEASE-FLICKER-42 (Ebonheart, v0.0.42-dev1): a zone whose free
 * room is split by locked blocks, a nearer chunk short of one model, the
 * player standing still. Releasing the farther active chunks cannot make one
 * run large enough, so none may go: the first method (CHIM_RELEASE=1)
 * released them all for a request that still failed and they came back 50
 * ticks later, so the drawn set changed while nothing moved. chim_release 2
 * keeps the drawn set the same on every tick. Then the room comes back in
 * one piece: a release that does help still happens, and the model loads. */
static unsigned long active_hash(void){
    unsigned long h=5381;int i;
    for(i=0;i<chim_frame.count;i++)if(chim_frame.entries[i].state==CHIM_STATE_ACTIVE)h=h*33+(unsigned long)i+1;
    return h;
}
static void flicker(void){
    static chim_user_t hog[64];
    int ticks,i,n=0,k,changes=0,mode=getenv("CHIM_RELEASE")?atoi(getenv("CHIM_RELEASE")):2;
    unsigned long band,ring,partial,zone,data,released0,refused0,h,last;chim_zone_stats_t s;
    reset_engine();Chim_Init();
    set_cvar("chim_zone_kib",256);set_cvar("chim_reserve_kib",0);set_cvar("chim_release",(float)mode);
    begin_map(frame_map);assert(Chim_Active());
    for(ticks=0;ticks<60;ticks++)frame_at(32,32,40);
    check_once();
    for(k=1;k<CHIM_KINDS;k++)ChimZone_EvictKind(k,NULL);
    for(ChimZone_Stats(&s);s.largest_free>30*1024 && n<64;ChimZone_Stats(&s),n++){
        assert(ChimZone_Alloc(&hog[n],s.largest_free-30*1024,CHIM_KIND_BUFFER,99));
        ChimZone_Lock(hog[n].data);
    }
    /* to the pond chunk, where model 2 stands: it finds no room */
    for(ticks=0;ticks<120;ticks++)frame_at(-330,-300,40);
    ChimChunks_Pressure(&band,&ring,&partial,&zone,&data);
    released0=band+ring;refused0=chim_release_refused;last=active_hash();
    for(ticks=0;ticks<300;ticks++){
        frame_at(-330,-300,40);
        h=active_hash();if(h!=last){changes++;if(getenv("CHIM_VERBOSE"))printf("flicker: tick %d active set changed (%d active)%c",ticks,active_count(),10);}last=h;
    }
    check_once();
    ChimChunks_Pressure(&band,&ring,&partial,&zone,&data);
    printf("flicker chim_release %d: %d changes of the active set in 300 still ticks; released %lu, refused %lu, failed for room %lu%c",
        mode,changes,band+ring-released0,chim_release_refused-refused0,zone,10);
    assert(zone>0 && !data);
    if(mode>=2)assert(changes==0 && band+ring==released0 && chim_release_refused>refused0);
    else assert(changes>0 && band+ring>released0);
    /* The room comes back in one piece: model 2 loads, no hole, no churn. */
    for(i=0;i<n;i++){ChimZone_Unlock(hog[i].data);ChimZone_Free(&hog[i]);}
    for(ticks=0;ticks<120;ticks++)frame_at(-330,-300,40);
    check_once();
    assert(ChimModels_Find(2));
    end_map();
    set_cvar("chim_release",2);
    printf("flicker ok%c",10);
}

/* CHIM-ZONE-RELEASE-FLICKER-42: the index keeps file rows without their
 * paths when the row gives the path back, and every row still opens; built
 * with CHIM_INDEX_KEEP_PATHS 1 (the first method) it keeps every path. */
static void paths(void){
    chim_zone_stats_t s;int i;
    reset_engine();Chim_Init();
    begin_map(frame_map);assert(Chim_Active());
    for(i=0;i<chim_world.files;i++){
        const char *p=Chim_FilePath(i);
        assert(p && !strncmp(p,"frames/",7));
        assert(Chim_File(i));
    }
    assert(!chim_world.paths==!CHIM_INDEX_KEEP_PATHS);
    ChimZone_Stats(&s);
    printf("paths: keep %d: %d files, index blocks %ld bytes%c",CHIM_INDEX_KEEP_PATHS,chim_world.files,(long)s.kind_bytes[CHIM_KIND_INDEX],10);
    end_map();
    printf("paths ok%c",10);
}

/* The spawn hook loads and grafts the ring around the arrival point at
 * once, before any trace and before the first physics or client frame. */
static void spawn(void){
    vec3_t at;
    reset_engine();Chim_Init();
    begin_map(frame_map);
    assert(aw_chim_spawn && !active_count());
    assert(contents_at(64,64,-5)==CONTENTS_EMPTY);	/* nothing grafted yet */
    VectorSet(at,64,64,40);aw_chim_spawn(at);
    assert(active_count()>0 && contents_at(64,64,-5)==CONTENTS_SOLID);
    check_world();check_once();
    /* chim_tp X Y takes original Morrowind coordinates: local = (world -
     * frame origin) x 0.25; the frame origin of the test frame is 0 0. The
     * player lands on the ground (standing hull half height 16.625). */
    {
        static client_t client;edict_t *player=&edicts[1];
        memset(player,0,sizeof(*player));
        VectorSet(player->v.mins,-7.32f,-7.12f,-16.625f);VectorSet(player->v.maxs,7.32f,7.12f,16.625f);
        player->v.solid=SOLID_SLIDEBOX;player->v.movetype=MOVETYPE_WALK;
        client.edict=player;svs.clients=&client;svs.maxclients=1;
        cmd_args[0]="chim_tp";cmd_args[1]="-1200";cmd_args[2]="-400";cmd_argc=3;
        assert(chim_tp_command);chim_tp_command();
        assert(fabs(player->v.origin[0]+300)<.01 && fabs(player->v.origin[1]+100)<.01);
        assert(fabs(player->v.origin[2]-(16.625f+1))<.1);
        /* The ring there was loaded first. */
        assert(chim_frame.entries[entry_at(-300,-100)].grafted);
        /* Outside the frame: refused, the player stays. */
        cmd_args[1]="99999";chim_tp_command();
        assert(fabs(player->v.origin[0]+300)<.01);
        svs.clients=NULL;svs.maxclients=0;cmd_argc=0;
    }
    end_map();
    printf("spawn ok\n");
}

/* A Balmora-sized frame (24 x 24 chunks, 64 sectors, 400 placements of 40
 * models): priming the ring stays linear in the ring's work. The first real
 * run hung at "Loading" with a scheduler that rescanned every chunk and every
 * resident block for each step (CHIM-SCHEDULER-SCAN-33). */
extern unsigned long chim_need_calls;
static void bigframe(void){
    vec3_t at;unsigned long before;int i,linked;
    reset_engine();Chim_Init();
    set_cvar("chim_zone_kib",8192);set_cvar("chim_reserve_kib",0);
    begin_map(frame_map);assert(Chim_Active() && chim_frame.count==576);
    VectorSet(world.mins,-1536,-1536,-1024);VectorSet(world.maxs,1536,1536,2048);
    before=chim_need_calls;
    VectorSet(at,0,0,40);aw_chim_spawn(at);
    linked=check_once();
    printf("bigframe: %d active, %d loaded, %lu need calls, %lu model loads, %d linked%c",
        active_count(),chim_frame.loaded,chim_need_calls-before,chim_world.model_loads,linked,10);
    assert(active_count()>=60 && chim_world.model_loads>=10);
    /* Each step of the prime visits the candidates nearest first; the old
     * scan took about a hundred times more. */
    assert(chim_need_calls-before < (unsigned long)(chim_frame.loaded+chim_world.model_loads+active_count())*40);
    check_world();
    for(i=0;i<20;i++)frame_at(300,300,40);
    check_once();check_world();
    end_map();
    printf("bigframe ok%c",10);
}

/* CHIM-GONE-LIST-64-CAP-68: a frame's gone placements are a bit per placement it owns (chim_chunks.c GoneBits), so
 * more than 64 can be taken or disabled in one stay: the old list held 64 and refused the 65th, which stayed linked
 * (drawn and solid). Here 80 of the big frame's linked placements go, stay out through more frames, one comes back
 * alone, an id of no loaded frame is refused and counted, chim status says both, and a new map has them all again. */
static void gone(void){
    unsigned ids[80],first=0;vec3_t at;int i,n=0,k;
    reset_engine();Chim_Init();
    set_cvar("chim_zone_kib",8192);set_cvar("chim_reserve_kib",0);
    for(k=0;k<2;k++){
        begin_map(frame_map);assert(Chim_Active() && chim_frame.count==576);
        VectorSet(world.mins,-1536,-1536,-1024);VectorSet(world.maxs,1536,1536,2048);
        VectorSet(at,0,0,40);aw_chim_spawn(at);check_once();first=chim_frame.first_pid;
        if(!k){
            for(i=0;i<400 && n<80;i++)if(placement((unsigned)i))ids[n++]=(unsigned)i;
            printf("gone: %d linked placements around the spawn%c",n,10);
            assert(n>64);
            for(i=0;i<n;i++){
                assert(ChimChunks_GonePid(ids[i]+first,1)==1);   /* the old list: 0 from the 65th */
                assert(!placement(ids[i]) && ChimChunks_GoneNow(ids[i]+first));
            }
            /* away and back: chunks leave and come again, reconciled each time; the gone ones stay out */
            for(i=0;i<6;i++){frame_at(256.f*(float)i,256.f*(float)i,40);check_once();}
            for(i=0;i<6;i++){frame_at(0,0,40);check_once();}
            for(i=0;i<n;i++)assert(!placement(ids[i]));
            /* the last one taken (past the old list's 64) comes back alone; gone twice is still one bit */
            assert(ChimChunks_GonePid(ids[n-1]+first,1)==1);
            assert(ChimChunks_GonePid(ids[n-1]+first,0)==1);check_once();
            for(i=0;i<n;i++)assert(i==n-1?placement(ids[i])!=NULL:placement(ids[i])==NULL);
            assert(ChimChunks_GonePid(first+chim_frame.frame.owned_total+5,1)==0);   /* of no loaded frame */
            console_used=0;console[0]=0;console_capture=1;ChimChunks_Report();console_capture=0;
            {char want[160];
             snprintf(want,sizeof(want),"gone placements (taken or disabled): %d, a bit per placement of the loaded "
                      "frames (%lu bytes); 1 asked for no loaded frame (last id %lu)",n-1,
                      (unsigned long)((chim_frame.frame.owned_total+7)>>3),
                      (unsigned long)(first+chim_frame.frame.owned_total+5));
             assert(strstr(console,want));}
        }else{
            for(i=0;i<n;i++)assert(placement(ids[i]));   /* a new map: its areas name them again; none here */
            assert(!ChimChunks_GoneNow(ids[0]+first));
        }
        end_map();
    }
    printf("gone ok%c",10);
}

/* -chimcache: models and textures in the persistent bank survive the map. */
/* Automatic extra memory (chim_world.c Chim_MemoryStart, through the
 * aw_chim_memory hook aw_movie.c calls at start-up): a fake Fast RAM of one
 * or more regions; the 16 MiB baseline takes nothing; 128 MiB takes the free
 * RAM beyond the margin as cache banks that keep models across a map change
 * and scale the look-ahead; a failed allocation gives everything back; the
 * setting, -chimcache and the notice's skip key. */
static unsigned long fake_region[4],fake_total;static int fake_regions,fake_fail_at,fake_allocs;
static unsigned long fake_avail(int which){
    unsigned long sum=0,largest=0;int i;
    for(i=0;i<fake_regions;i++){sum+=fake_region[i];if(fake_region[i]>largest)largest=fake_region[i];}
    return which==2?fake_total:which==1?largest:sum;
}
static void *fake_alloc(unsigned long bytes){
    int i,best=-1;
    if(++fake_allocs==fake_fail_at)return NULL;
    for(i=0;i<fake_regions;i++)if(fake_region[i]>=bytes && (best<0 || fake_region[i]>fake_region[best]))best=i;
    if(best<0)return NULL;
    fake_region[best]-=bytes;return malloc(bytes);
}
static int fake_frees;
static void fake_free(void *p,unsigned long bytes){(void)bytes;fake_frees++;free(p);}
static void fake_machine(unsigned long total_mib,unsigned long free_mib,unsigned long second_mib){
    fake_total=total_mib<<20;fake_region[0]=free_mib<<20;fake_region[1]=second_mib<<20;
    fake_regions=second_mib?2:1;fake_allocs=0;fake_fail_at=0;fake_frees=0;
}
static void memory_start(void){
    console_used=0;console[0]=0;console_capture=1;
    assert(aw_chim_memory);aw_chim_memory(0,NULL,NULL,0);console_capture=0;
    printf("%s",console);
}
static void autoram(void){
    chim_zone_stats_t s;unsigned long loads;int ticks;char a[48],b[48];
    chim_fast_avail=fake_avail;chim_fast_alloc=fake_alloc;chim_fast_free=fake_free;
    /* 16 MiB Fast RAM, 11 MiB heap: about 4.5 MiB free; nothing taken, no notice, look-ahead as before. */
    fake_machine(16,4,0);fake_region[0]+=512*1024;
    reset_engine();Chim_Init();memory_start();
    assert(strstr(console,"CHIM cache off (not enough extra Fast RAM, standard memory)"));
    ChimZone_Stats(&s);assert(s.banks==0 && fake_allocs==0 && Chim_LookaheadScale()==1);
    assert(!aw_chim_memory(1,a,b,sizeof(a)));
    begin_map(frame_map);for(ticks=0;ticks<5;ticks++)frame_at(64,64,40);
    ChimZone_Stats(&s);assert(s.banks==1);end_map();
    /* 128 MiB in two regions (an accelerator and a Zorro III card): both become banks. */
    fake_machine(128,64,51);
    reset_engine();Chim_Init();memory_start();
    assert(strstr(console,"Memory: 115 MiB Fast RAM free of 128 MiB; CHIM cache 97 MiB in 2 banks (automatic); look-ahead x3"));
    ChimZone_Stats(&s);assert(s.banks==2 && s.free_bytes>96ul<<20 && Chim_LookaheadScale()==3);
    assert(aw_chim_memory(1,a,b,sizeof(a)) && !strcmp(a,"Extra Fast RAM: 115 MiB free") && !strcmp(b,"97 MiB for CHIM caches. M: not now"));
    begin_map(frame_map);for(ticks=0;ticks<5;ticks++)frame_at(64,64,40);
    loads=chim_world.model_loads;assert(loads>0);
    console_used=0;console[0]=0;console_capture=1;assert(!aw_chim_memory(2,NULL,NULL,0));console_capture=0;
    assert(strstr(console,"in use; it stays"));
    end_map();
    ChimZone_Stats(&s);assert(s.banks==2 && s.kind_blocks[CHIM_KIND_MODEL]>0 && !s.kind_blocks[CHIM_KIND_CHUNK]);
    begin_map(frame_map);for(ticks=0;ticks<5;ticks++)frame_at(64,64,40);
    assert(chim_world.model_loads==loads);check_once();end_map();
    /* The second allocation fails: what was taken goes back, the start plays on the standard memory. */
    fake_machine(128,64,51);fake_fail_at=2;
    reset_engine();Chim_Init();memory_start();
    assert(strstr(console,"could not be taken; playing on the standard memory"));
    assert(strstr(console,"CHIM cache off (allocation failed, standard memory)"));
    ChimZone_Stats(&s);assert(s.banks==0 && Chim_LookaheadScale()==1);
    /* Options > Extra RAM off (aw_autoram 0, saved in config.cfg). */
    fake_machine(128,115,0);
    reset_engine();Chim_Init();set_cvar("aw_autoram",0);memory_start();set_cvar("aw_autoram",1);
    assert(strstr(console,"CHIM cache off (turned off: aw_autoram 0") && fake_allocs==0);
    /* -chimcache decides by hand: no automatic bank. */
    fake_machine(128,115,0);com_argc=3;argv_storage[1]="-chimcache";argv_storage[2]="2048";
    reset_engine();Chim_Init();memory_start();com_argc=1;
    assert(strstr(console,"CHIM cache 2 MiB (-chimcache)") && fake_allocs==0);
    /* The notice's key before any map: the banks go, this start is the baseline. */
    fake_machine(512,499,0);
    reset_engine();Chim_Init();memory_start();
    assert(strstr(console,"CHIM cache 433 MiB in 1 bank (automatic)"));
    console_used=0;console[0]=0;console_capture=1;assert(aw_chim_memory(2,NULL,NULL,0));console_capture=0;
    assert(strstr(console,"CHIM cache off (skipped for this start)"));
    ChimZone_Stats(&s);assert(s.banks==0 && fake_allocs==1 && !aw_chim_memory(1,a,b,sizeof(a)));
    /* Measured once per start. */
    memory_start();assert(!console[0]);
    chim_fast_avail=NULL;chim_fast_alloc=NULL;chim_fast_free=NULL;
    printf("autoram ok\n");
}

static void cache(void){
    unsigned long loads;int ticks;
    com_argc=3;argv_storage[1]="-chimcache";argv_storage[2]="2048";
    reset_engine();Chim_Init();
    begin_map(frame_map);
    for(ticks=0;ticks<5;ticks++)frame_at(64,64,40);
    loads=chim_world.model_loads;assert(loads>0);
    end_map();
    {
        chim_zone_stats_t s;ChimZone_Stats(&s);
        assert(s.banks==1 && s.kind_blocks[CHIM_KIND_MODEL]>0 && !s.kind_blocks[CHIM_KIND_CHUNK]);
    }
    begin_map(frame_map);
    for(ticks=0;ticks<5;ticks++)frame_at(64,64,40);
    assert(chim_world.model_loads==loads);
    check_once();
    end_map();
    printf("cache ok\n");
}

/* CHIM-ZONE-RING-THRASH-33: in a zone too small for the load ring, a player
 * standing still reads nothing once the ring has settled when prefetch only
 * uses free room (chim_prefetch_room 1); with prefetch allowed to evict, the
 * prefetched chunks evict each other's models in turn and reads go on. */
static void still(void){
    int room,ticks,i;unsigned long reads[2],ev[2];chim_zone_stats_t s;
    for(room=1;room>=0;room--){
        reset_engine();Chim_Init();
        set_cvar("chim_zone_kib",(float)atoi(getenv("CHIM_ZONE_KIB")));
        set_cvar("chim_reserve_kib",0);set_cvar("chim_prefetch_room",room);
        begin_map(frame_map);assert(Chim_Active());
        for(ticks=0;ticks<300;ticks++)frame_at(150,150,40);
        check_once();
        ChimZone_Stats(&s);reads[room]=chim_world.reads;ev[room]=s.evictions;
        for(ticks=0;ticks<300;ticks++)frame_at(150,150,40);
        ChimZone_Stats(&s);reads[room]=chim_world.reads-reads[room];ev[room]=s.evictions-ev[room];
        for(i=0;i<chim_frame.count;i++)
            if(chim_frame.entries[i].state==CHIM_STATE_ACTIVE)assert(chim_frame.entries[i].grafted);
        printf("still room %d: %lu reads, %lu evictions in 300 ticks; held %lu%c",room,reads[room],ev[room],
            ChimChunks_PrefetchHeld(),10);
        end_map();
    }
    set_cvar("chim_prefetch_room",1);
    assert(reads[1]==0 && ev[1]==0);
    printf("still ok%c",10);
}

/* CHIM-ZONE-RING-THRASH-33: a jump across the frame in a full zone. The old
 * ring's terrain stays locked by the frame world until a rebuild drops it;
 * with the frame-world slots reserved at map start that rebuild finds room
 * (Balmora in FS-UAE: CHIM-ZONE-RING-THRASH-33); here, in a zone too small
 * for a full slot, the slots are capped at a twelfth of the zone and the
 * player lands either way. */
static void jump(void){
    static client_t client;edict_t *player=&edicts[1];int pool,ticks,landed[2];
    unsigned long failures,outgrown;int s0,s1;
    for(pool=0;pool<2;pool++){
        reset_engine();Chim_Init();
        set_cvar("chim_zone_kib",(float)atoi(getenv("CHIM_ZONE_KIB")));
        set_cvar("chim_reserve_kib",0);set_cvar("chim_pool_kib",pool?512:0);
        begin_map(frame_map);assert(Chim_Active());
        for(ticks=0;ticks<300;ticks++)frame_at(150,150,40);
        memset(player,0,sizeof(*player));
        VectorSet(player->v.mins,-7.32f,-7.12f,-16.625f);VectorSet(player->v.maxs,7.32f,7.12f,16.625f);
        player->v.solid=SOLID_SLIDEBOX;player->v.movetype=MOVETYPE_WALK;VectorSet(player->v.origin,150,150,40);
        client.edict=player;svs.clients=&client;svs.maxclients=1;
        cmd_args[0]="chim_tp";cmd_args[1]="-1200";cmd_args[2]="-1200";cmd_argc=3;
        chim_tp_command();
        landed[pool]=fabs(player->v.origin[0]+300)<.01 && fabs(player->v.origin[1]+300)<.01;
        ChimGraft_Slots(&s0,&s1,&outgrown,&failures);
        printf("jump pool %d KiB: landed %d, slots %d/%d KiB, failed rebuilds %lu%c",pool?512:0,landed[pool],
            s0/1024,s1/1024,failures,10);
        svs.clients=NULL;svs.maxclients=0;cmd_argc=0;
        end_map();
    }
    set_cvar("chim_pool_kib",384);
    assert(landed[0] && landed[1]);
    printf("jump ok%c",10);
}

/* CHIM-ZONE-RING-THRASH-33: the frame-world slots reserved at map start are
 * used by every rebuild while they fit, fall back to per-rebuild allocation
 * when outgrown, and leave nothing behind at the map's end; the ring
 * overrides change how many chunks are active and loaded. */
static void slots(void){
    int s0,s1,i,ticks,act[3],loaded[3];unsigned long outgrown,failures;chim_zone_stats_t s;
    /* The full rebuild (chim_graft_mode 0, the first method) and its slots. */
    for(i=0;i<2;i++){
        reset_engine();Chim_Init();
        set_cvar("chim_graft_mode",0);
        set_cvar("chim_pool_kib",i?1:256);
        begin_map(frame_map);assert(Chim_Active());
        for(ticks=0;ticks<4;ticks++){
            float x=ticks&1?-180:180,y=ticks&2?-180:180;int k;
            for(k=0;k<60;k++)frame_at(x,y,40);
            check_once();check_world();
        }
        ChimGraft_Slots(&s0,&s1,&outgrown,&failures);
        printf("slots %d: %d %d KiB, outgrown %lu, failed %lu, active %d%c",i,s0/1024,s1/1024,outgrown,failures,active_count(),10);
        if(!i)assert(s0==256*1024 && s1==256*1024 && !outgrown);
        else assert(outgrown>=1 && (!s0 || !s1));
        assert(!failures);
        for(ticks=0;ticks<chim_frame.count;ticks++)
            if(chim_frame.entries[ticks].state==CHIM_STATE_ACTIVE)assert(chim_frame.entries[ticks].grafted);
        end_map();
        ChimZone_Stats(&s);assert(!s.kind_blocks[CHIM_KIND_WORLD]);
        set_cvar("chim_pool_kib",0);
    }
    set_cvar("chim_pool_kib",384);
    /* The incremental pool (chim_graft_mode 1): one block, twice
     * chim_pool_kib, reserved at map start and used in place; a reserve too
     * small for a layout falls back to blocks sized for the ring. */
    for(i=0;i<2;i++){
        reset_engine();Chim_Init();
        set_cvar("chim_graft_mode",1);
        set_cvar("chim_pool_kib",i?1:256);
        begin_map(frame_map);assert(Chim_Active() && ChimGraft_Incremental());
        for(ticks=0;ticks<4;ticks++){
            float x=ticks&1?-180:180,y=ticks&2?-180:180;int k;
            for(k=0;k<60;k++)frame_at(x,y,40);
            check_once();check_world();
        }
        ChimGraft_Slots(&s0,&s1,&outgrown,&failures);
        printf("pool %d: %d %d KiB, outgrown %lu, failed %lu, active %d%c",i,s0/1024,s1/1024,outgrown,failures,active_count(),10);
        if(!i)assert(s0==512*1024 && !s1 && !outgrown);
        else assert(!s0 && !s1);
        assert(!failures);
        for(ticks=0;ticks<chim_frame.count;ticks++)
            if(chim_frame.entries[ticks].state==CHIM_STATE_ACTIVE)assert(chim_frame.entries[ticks].grafted);
        end_map();
        ChimZone_Stats(&s);assert(!s.kind_blocks[CHIM_KIND_WORLD] && !s.locked_bytes);
    }
    set_cvar("chim_pool_kib",384);
    /* Ring overrides: the world's settings, a shorter draw distance, no prefetch. */
    for(i=0;i<3;i++){
        reset_engine();Chim_Init();
        set_cvar("chim_draw_distance",i==1?120:0);set_cvar("chim_prefetch",i==2?0:-1);
        begin_map(frame_map);
        for(ticks=0;ticks<60;ticks++)frame_at(0,0,40);
        act[i]=active_count();loaded[i]=chim_frame.loaded;
        end_map();
    }
    set_cvar("chim_draw_distance",0);set_cvar("chim_prefetch",-1);
    printf("ring: active %d/%d/%d loaded %d/%d/%d%c",act[0],act[1],act[2],loaded[0],loaded[1],loaded[2],10);
    assert(act[1]<act[0] && act[2]==act[0] && loaded[2]<=loaded[0]);
    printf("slots ok%c",10);
}

/* Format 0.4 seams, on a world written by the CHIM builder (seam.txt: x y
 * stand, the lowest origin whose standing box clears the highest ground
 * under it, the neighbour chunk's included): a box dropped there stands on
 * that ground. visits.txt: points for the clipnodes visited per hull 1
 * point test in the frame world (the builder counts its chunk alone). */
static int hull_visits(hull_t *h,int num,const vec3_t p){
    int n=0;
    while(num>=0){
        dclipnode_t *node=h->clipnodes+num;mplane_t *plane=h->planes+node->planenum;
        float d=plane->type<3?p[plane->type]-plane->dist:DotProduct(plane->normal,p)-plane->dist;
        n++;num=d<0?node->children[1]:node->children[0];
    }
    return n;
}
static int compare_ints(const void *a,const void *b){return *(const int *)a-*(const int *)b;}
static void seam(void){
    FILE *f;float x,y,z,over=0;int n=0,bad=0,high=0,i,count=0,*v=malloc(sizeof(int)*20000);double sum=0;
    vec3_t mins={-7.32f,-7.12f,-16.625f},maxs={7.32f,7.12f,16.625f},start,end,at;trace_t tr;
    reset_engine();Chim_Init();
    set_cvar("chim_zone_kib",8192);set_cvar("chim_reserve_kib",0);
    begin_map(frame_map);assert(Chim_Active());
    VectorSet(world.mins,-512,-512,-1024);VectorSet(world.maxs,512,512,2048);
    f=fopen("seam.txt","r");assert(f && v);
    while(fscanf(f,"%f %f %f",&x,&y,&z)==3){
        VectorSet(at,x,y,z);aw_chim_spawn(at);
        assert(chim_frame.entries[entry_at(x,y)].grafted);
        VectorSet(start,x,y,z+12);VectorSet(end,x,y,z-12);
        tr=SV_ClipMoveToEntity(&edicts[0],start,mins,maxs,end);
        /* On the highest ground under the box: never below it (the seam,
         * format 0.4) and never above it (the terrain hull's edge bevels,
         * CHIM-TERRAIN-HULL-BEVELS-33). */
        if(!tr.startsolid && !tr.allsolid && tr.endpos[2]-z>0.25f){
            high++;if(tr.endpos[2]-z>over)over=tr.endpos[2]-z;
        }
        if(tr.startsolid || tr.allsolid || tr.endpos[2]<z-0.25f || tr.endpos[2]>z+0.25f){
            if(bad<5)printf("seam: %.2f %.2f stands at %.3f, expected %.3f (start solid %d)\n",x,y,tr.endpos[2],z,tr.startsolid);
            bad++;
        }
        n++;
    }
    fclose(f);
    f=fopen("visits.txt","r");assert(f);
    while(count<20000 && fscanf(f,"%f %f %f",&x,&y,&z)==3){
        VectorSet(at,x,y,z);
        if(!chim_frame.entries[entry_at(x,y)].grafted)aw_chim_spawn(at);
        v[count]=hull_visits(&world.hulls[1],world.hulls[1].firstclipnode,at);sum+=v[count++];
    }
    fclose(f);
    qsort(v,count,sizeof(int),compare_ints);
    printf("seam: %d samples, %d off the ground, %d above it (at most %.2f); hull 1 visits per point test: mean %.1f, p95 %d, max %d over %d points\n",
        n,bad,high,over,sum/count,v[count*95/100],v[count-1],count);
    assert(n>0 && !bad && over<=0.25f);
    for(i=0;i<chim_frame.count;i++)if(chim_frame.entries[i].grafted)assert(chim_frame.entries[i].state==CHIM_STATE_ACTIVE);
    free(v);
    end_map();
    printf("terc records %lu%c",chim_world.terc_records,10);
    printf("generated records %lu%c",chim_world.thgt.records,10);
    printf("seam ok\n");
}


/* ---------------------------------------------------------------- CHIM-REBUILD-COST-33 */

/* A frame-world fingerprint that does not depend on where a chunk sits in
 * the pool: each leaf named by its chunk and its leaf in the chunk's own
 * template (grid leaves by their bounds); free ranges are skipped. */
static unsigned long long fp_mix(unsigned long long h,unsigned long long v){return (h^v)*1099511628211ULL+(v>>7);}
static unsigned long long leaf_key(mleaf_t *l){
    int e,loc,idx=(int)(l-world.leafs);
    if(idx<=0 || !l->parent)return 0;
    ChimGraft_LeafOwner(idx,&e,&loc);
    if(e>=0)return ((unsigned long long)(e+1)<<20)|(unsigned)loc;
    return 0xfff00000ULL^((unsigned long long)(unsigned short)l->minmaxs[0]<<32)^((unsigned long long)(unsigned short)l->minmaxs[1]<<16)^
        (unsigned long long)(unsigned short)l->minmaxs[3]^((unsigned long long)(unsigned short)l->minmaxs[4]<<48);
}
static unsigned long long efrag_sum(const entity_t *ent){
    const efrag_t *ef;unsigned long long sum=0;
    for(ef=ent->efrag;ef;ef=ef->entnext)sum+=leaf_key(ef->leaf)*2654435761ULL+1;
    return sum;
}
static unsigned long long fingerprint(float span,float step){
    unsigned long long h=1469598103934665603ULL;int i,j,k;float x,y;
    vec3_t mins={-7.32f,-7.12f,-16.625f},maxs={7.32f,7.12f,16.625f},a,b;trace_t t;
    for(i=0;i<chim_frame.count;i++)h=fp_mix(h,(unsigned long long)chim_frame.entries[i].grafted*(i+1));
    for(x=-span;x<=span;x+=step)for(y=-span;y<=span;y+=step){
        vec3_t pt;mleaf_t *l;byte *vis;unsigned long long sum=0;
        pt[0]=x+.37f;pt[1]=y+.61f;pt[2]=5.3f;
        l=Mod_PointInLeaf(pt,&world);
        h=fp_mix(h,leaf_key(l));h=fp_mix(h,(unsigned long long)(l->contents+16));
        vis=Mod_LeafPVS(l,&world);
        for(i=0;i<world.numleafs;i++)if(vis[i>>3]&(1<<(i&7)))sum+=leaf_key(&world.leafs[i+1])*0x100000001b3ULL;
        h=fp_mix(h,sum);
        VectorSet(a,pt[0],pt[1],200);VectorSet(b,pt[0],pt[1],-100);
        t=world_trace(a,mins,maxs,b);h=fp_mix(h,(unsigned long long)(long long)(t.endpos[2]*64));
    }
    for(i=0;i<chim_frame.count;i++){
        chim_chunk_t *c=chim_frame.entries[i].chunk.data;
        if(chim_frame.entries[i].state!=CHIM_STATE_ACTIVE)continue;
        for(j=0;j<c->records;j++)if(c->places[j].linked)h=fp_mix(h,c->places[j].pid*1000003ULL+efrag_sum(&c->places[j].ent));
    }
    for(i=0;i<cl.num_statics;i++)h=fp_mix(h,efrag_sum(&cl_static_entities[i]));
    for(i=2;i<5;i++){
        unsigned long long sum=0;
        for(k=0;k<edicts[i].num_leafs;k++)sum+=leaf_key(&world.leafs[edicts[i].leafnums[k]+1])*31+7;
        h=fp_mix(h,sum);
    }
    return h;
}

/* Both methods give the same frame world, frame by frame: the incremental
 * pool (chim_graft_mode 1, no budget) against the full rebuild (0) on the
 * same walk, by leaves, contents, vis rows, ground, placement and static
 * efrags and edict leaves; and the incremental one copies only the chunks
 * that join. */
#define WALK_STEPS 400
static int walk_point(int big,int t,float *x,float *y){
    /* Walk 16 units a frame (8 in the small frame) around a loop, a jump in
     * the middle. */
    float r=big?1000:300,sp=big?16:8,len=8*r,d=t*sp;int leg;
    if(t==WALK_STEPS/2){*x=-r;*y=r;return 1;}
    if(t>WALK_STEPS/2)d=(t-WALK_STEPS/2)*sp+4*r;
    while(d>=len)d-=len;
    leg=(int)(d/(2*r));d-=leg*2*r;
    switch(leg){case 0:*x=-r+d;*y=-r;break;case 1:*x=r;*y=-r+d;break;case 2:*x=r-d;*y=r;break;default:*x=-r;*y=r-d;}
    return 0;
}
static void graftmodes(void){
    static unsigned long long fp[2][WALK_STEPS];
    int big=getenv("CHIM_BIG")!=NULL,mode,t;unsigned long copied[2],adds,removes,repacks,relinked,urgent;
    float x,y,span=big?1500:380,step=big?60:40;
    for(mode=0;mode<2;mode++){
        reset_engine();Chim_Init();
        set_cvar("chim_graft_mode",mode);set_cvar("chim_graft_kib",0);
        if(big){set_cvar("chim_zone_kib",8192);set_cvar("chim_reserve_kib",0);}
        begin_map(frame_map);assert(Chim_Active() && ChimGraft_Incremental()==mode);
        if(big){VectorSet(world.mins,-1536,-1536,-1024);VectorSet(world.maxs,1536,1536,2048);}
        walk_point(big,0,&x,&y);frame_at(x,y,40);
        cl_static_entities[0].model=placement_any();VectorSet(cl_static_entities[0].origin,x+40,y+20,0);
        cl.num_statics=1;R_AddEfrags(&cl_static_entities[0]);
        for(t=0;t<WALK_STEPS;t++){
            walk_point(big,t,&x,&y);
            VectorSet(edicts[2].v.origin,x+30,y,40);SV_LinkEdict(&edicts[2],false);
            frame_at(x,y,40);
            if(!(t%(big?20:4))){check_world();check_once();}
            fp[mode][t]=fingerprint(span,step);
        }
        ChimGraft_Totals(&adds,&removes,&repacks,&copied[mode],&relinked,&urgent);
        printf("graftmodes %d: %lu chunk copies, %lu joined, %lu left, %lu repacks, %lu relinked%c",mode,copied[mode],adds,removes,repacks,relinked,10);
        /* The first layout when the ring arrives is the one repack. */
        if(mode)assert(copied[1]==adds && repacks==1);
        end_map();
    }
    for(t=0;t<WALK_STEPS;t++)if(fp[0][t]!=fp[1][t]){printf("graftmodes: frame %d differs%c",t,10);assert(!"frame worlds differ");}
    assert(copied[1]*3<copied[0]);
    set_cvar("chim_graft_mode",1);set_cvar("chim_graft_kib",16);
    printf("graftmodes ok%c",10);
}

/* The per-frame budget (CHIM-REBUILD-COST-33, "don't block the traffic"):
 * walking, chunks join a few bytes a frame (at least one chunk, more only
 * within the collision margin), the ground under and around the player is
 * always there (safety margin > the collision margin), and nothing is
 * rebuilt whole after the first layout. */
static void budget(void){
    int big=getenv("CHIM_BIG")!=NULL,t,i,margin,ahead,worst_margin=1<<30,most=0,frames_pending=0;
    unsigned long adds,removes,repacks,copied,relinked,urgent,last_adds=0,last_urgent=0,urgent_loads,repacks0;
    float x,y,kib=0.25f;
    reset_engine();Chim_Init();
    set_cvar("chim_graft_kib",kib);
    if(big){set_cvar("chim_zone_kib",8192);set_cvar("chim_reserve_kib",0);}
    begin_map(frame_map);assert(ChimGraft_Incremental());
    if(big){VectorSet(world.mins,-1536,-1536,-1024);VectorSet(world.maxs,1536,1536,2048);}
    walk_point(big,0,&x,&y);frame_at(x,y,40);
    ChimGraft_Totals(&adds,&removes,&repacks0,&copied,&relinked,&urgent);
    last_adds=adds;last_urgent=urgent;
    ChimChunks_Streaming(&margin,&urgent_loads,&ahead);
    for(t=1;t<WALK_STEPS/2;t++){
        walk_point(big,t,&x,&y);frame_at(x,y,40);
        ChimGraft_Totals(&adds,&removes,&repacks,&copied,&relinked,&urgent);
        ChimChunks_Streaming(&margin,&urgent_loads,&ahead);
        if(margin>=0 && margin<worst_margin)worst_margin=margin;
        /* One chunk a frame at this budget, unless within the collision margin. */
        if((int)(adds-last_adds)>most)most=(int)(adds-last_adds);
        assert(adds-last_adds<=1+(urgent-last_urgent));
        last_adds=adds;last_urgent=urgent;
        for(i=0;i<chim_frame.count;i++)
            if(chim_frame.entries[i].state==CHIM_STATE_ACTIVE && !chim_frame.entries[i].grafted){frames_pending++;break;}
        assert(chim_frame.entries[entry_at(x,y)].grafted);
        if(!(t%10)){check_world();check_once();}
    }
    printf("budget: %lu joined, %lu left, %lu repacks after the first layout, most %d joined in a frame, %d frames with chunks waiting, nearest chunk without ground %d units (collision margin %d), %lu urgent joins, %lu urgent loads%c",
        adds,removes,repacks-repacks0,most,frames_pending,worst_margin,(int)chim_frame.settings.collision_margin,urgent,urgent_loads,10);
    assert(repacks==repacks0 && copied==adds && (frames_pending>0 || !big));
    assert(worst_margin>(int)chim_frame.settings.collision_margin && !urgent);
    for(t=0;t<200;t++)frame_at(x,y,40);
    for(i=0;i<chim_frame.count;i++)if(chim_frame.entries[i].state==CHIM_STATE_ACTIVE)assert(chim_frame.entries[i].grafted);
    check_world();check_once();
    end_map();
    set_cvar("chim_graft_kib",16);
    printf("budget ok%c",10);
}

/* CHIM-GRAFT-REPACK-EMPTY-33 (maintainer, v0.0.33 final3, Seyda Neen: "frame world
 * repacked (marks full): 0 chunks", the world gone and the player falling):
 * a ring that outgrows the frame world's block in a zone with no free run
 * for a larger one. The repack keeps the old block and the nearest chunks
 * that fit it: the ground under the player stays, never 0 chunks.
 * CHIM_FIRST_METHOD runs chim_graft_trim 0 and expects the empty world. */
static void trim(void){
    static chim_user_t hog[1024];
    int n=0,i,k,t,first=getenv("CHIM_FIRST_METHOD")!=NULL,holes=0,steps=0,empty=0,least=1<<30,trimmed;
    int pool=atoi(getenv("CHIM_POOL_KIB")?getenv("CHIM_POOL_KIB"):"16"),piece=24*1024;
    unsigned long trims;chim_zone_stats_t s;float x,y;
    reset_engine();Chim_Init();
    set_cvar("chim_zone_kib",8192);set_cvar("chim_reserve_kib",0);set_cvar("chim_pool_kib",pool);
    if(first)set_cvar("chim_graft_trim",0);
    begin_map(frame_map);assert(ChimGraft_Incremental());
    VectorSet(world.mins,-1536,-1536,-1024);VectorSet(world.maxs,1536,1536,2048);
    /* At the frame's corner the ring is a quarter of the centre's: it fits. */
    for(t=0;t<60;t++)frame_at(-1500,-1500,40);
    check_once();
    {int r,g,l,sf,b,s0,s1;unsigned long og,fl;ChimGraft_Stats(&r,&g,&l,&sf,&b);ChimGraft_Slots(&s0,&s1,&og,&fl);
     printf("trim corner: %d chunks grafted, %d active, %d bytes, slot %d%c",g,active_count(),b,s0,10);
     assert(g==active_count() && g>0);}
    /* Fragment the zone: every other piece stays taken, so no free run can
     * hold a larger block while chunks and models still find room. */
    for(ChimZone_Stats(&s);s.largest_free>piece && n<1024;ChimZone_Stats(&s),n++){
        assert(ChimZone_Alloc(&hog[n],piece,CHIM_KIND_BUFFER,99));ChimZone_Lock(hog[n].data);}
    for(i=0;i<n;i+=2){ChimZone_Unlock(hog[i].data);ChimZone_Free(&hog[i]);}
    ChimZone_Stats(&s);printf("trim zone: largest free %ld bytes, %ld free%c",(long)s.largest_free,(long)s.free_bytes,10);
    /* Walk to the centre: the ring grows past the block. */
    for(k=0;k<=30;k++){
        x=y=-1500+k*50.0f;
        for(t=0;t<8;t++){
            int r,g,l,sf,b;frame_at(x,y,40);ChimGraft_Stats(&r,&g,&l,&sf,&b);
            if(g<least)least=g;
            if(!g)empty++;
            if(t>=2){holes+=ground_holes(x,y)>0;steps++;}
        }
    }
    ChimGraft_Trims(&trims,&trimmed);
    printf("trim %s: %lu trimmed repacks, fewest chunks %d, %d ticks with no chunk, %d of %d steps with a hole under the player%c",
        first?"first method":"default",trims,least,empty,holes,steps,10);
    if(first)assert(empty>0 && !trims);
    else{
        assert(trims>0 && least>0 && !empty && !holes);
        {vec3_t a,b,mins,maxs;trace_t tr;VectorSet(a,x,y,40);VectorSet(b,x,y,-400);VectorSet(mins,-16,-16,-24);VectorSet(maxs,16,16,32);
         tr=world_trace(a,mins,maxs,b);assert(tr.fraction<1 && tr.plane.normal[2]>0.7f);}
        /* With room again the whole ring is laid out. */
        for(i=1;i<n;i+=2){ChimZone_Unlock(hog[i].data);ChimZone_Free(&hog[i]);}
        n=0;
        ChimZone_Stats(&s);printf("trim freed: largest free %ld%c",(long)s.largest_free,10);
        for(t=0;t<60;t++)frame_at(x,y,40);
        ChimGraft_Trims(&trims,&trimmed);assert(!trimmed);
        for(i=0;i<chim_frame.count;i++)if(chim_frame.entries[i].state==CHIM_STATE_ACTIVE)assert(chim_frame.entries[i].grafted);
        check_world();check_once();
    }
    for(i=1;i<n;i+=2){ChimZone_Unlock(hog[i].data);ChimZone_Free(&hog[i]);}
    end_map();
    set_cvar("chim_graft_trim",1);set_cvar("chim_pool_kib",384);
    printf("trim ok%c",10);
}

/* Prefetch ahead: walking east, chunks east of the load radius are read
 * ahead (towards the point the prefetch margin ahead), none to the west;
 * with chim_lookahead 0 none are. The ring's radii follow the view
 * distance, limited by the world's visibility data and said by "chim". */
static int loaded_beyond(float x,float y,float load,int east){
    int i,n=0;
    for(i=0;i<chim_frame.count;i++){
        chim_entry_t *e=&chim_frame.entries[i];
        float cx=(e->low[0]+e->high[0])*.5f;
        if(e->state==CHIM_STATE_ABSENT || e->distance<=load*load)continue;
        if(east?cx>x:cx<x)n++;
    }
    (void)y;return n;
}
extern int (*aw_chim_view_reach)(void);
static void ahead(void){
    int look,t,east[2],west[2];float x=-150,load;
    for(look=0;look<2;look++){
        reset_engine();Chim_Init();
        set_cvar("chim_lookahead",look?-1:0);
        begin_map(frame_map);
        for(t=0;t<60;t++)frame_at(-150,0,40);
        for(t=0;t<30;t++){x=-150+t*4;frame_at(x,0,40);}
        load=ChimChunks_LoadRadius();
        east[look]=loaded_beyond(x,0,load,1);west[look]=loaded_beyond(x,0,load,0);
        printf("ahead %d: %d chunks read ahead east, %d west%c",look,east[look],west[look],10);
        check_once();check_world();
        end_map();
    }
    set_cvar("chim_lookahead",-1);
    assert(east[1]>0 && east[0]==0 && west[1]==west[0]);
    /* The ring follows the view distance; on a CHIM map the world's data
     * (draw distance + hysteresis) limits it, and "chim" says so. */
    reset_engine();Chim_Init();begin_map(frame_map);frame_at(0,0,40);
    assert(aw_chim_view_reach && aw_chim_view_reach()==(int)(chim_frame.settings.draw_distance+chim_frame.settings.hysteresis));
    aw_drawdistance.value=120;
    assert(fabs(ChimChunks_ActiveRadius()-(120+chim_frame.settings.hysteresis))<.01);
    aw_drawdistance.value=5000;
    assert(fabs(Chim_ViewDistance()-aw_chim_view_reach())<.01);
    console_used=0;console[0]=0;console_capture=1;chim_command();console_capture=0;
    assert(strstr(console,"ring: view") && strstr(console,"visibility data reaches") && strstr(console,"chim_graft_kib"));
    aw_drawdistance.value=0;
    end_map();
    printf("ahead ok%c",10);
}

/* ---------------------------------------------------------------- world format 0.5 */

/* The index's version in place (header bytes 8..11, big-endian major and minor). */
static void set_version(int major,int minor){
    FILE *f=fopen("chim/world.cwi","r+b");byte b[4];
    assert(f);b[0]=(byte)(major>>8);b[1]=(byte)major;b[2]=(byte)(minor>>8);b[3]=(byte)minor;
    fseek(f,8,SEEK_SET);assert(fwrite(b,1,4,f)==4);fclose(f);
}
/* 0.4 to 0.13 are read; 0.14 and 1.5 are refused whole, with a console line. */
static void formats(void){
    static const int version[6][2]={{0,4},{0,5},{0,6},{0,7},{0,14},{1,5}};static int k;
    for(k=0;k<6;k++){
        set_version(version[k][0],version[k][1]);
        reset_engine();Chim_Init();
        console_used=0;console[0]=0;console_capture=1;
        if(k<4){
            begin_map(frame_map);
            console_capture=0;
            assert(Chim_Active() && chim_world.minor==version[k][1]);
            frame_at(64,64,40);assert(active_count()>0);check_once();check_world();
        }else{
            /* A frame map whose CHIM world is of another format has no world to run with: refused
             * loudly (Host_Error), never loaded as an empty map. */
            char said[96];
            expect_host_error=1;host_error_text[0]=0;
            if(!setjmp(host_error_jump)){begin_map(frame_map);assert(!"the frame map was not refused");}
            expect_host_error=0;console_capture=0;
            sprintf(said,"world format %d.%d; this engine reads 0.4 to 0.13",version[k][0],version[k][1]);
            assert(!Chim_Active() && strstr(console,said));
            assert(strstr(host_error_text,"cannot be read") && strstr(host_error_text,"not a playable map without its CHIM world"));
        }
        end_map();
    }
    set_version(0,5);
    printf("formats ok%c",10);
}

/* Placements flagged story hidden (0.5; aw_opening.c's "aw_story_hidden"
 * rule) are not drawn and not solid while the story hides them. */
static int story_flag;
/* The frame's far terrain (CHIM-FAR-TERRAIN-33): maps/chimtest.far beside the
 * frame map (written by the Python test) loads into the low Hunk at map start,
 * reaches the fog hook with the frame-local origin, and goes with the map. */
static void far(void){
    int before,i;const aw_horizon_grid_t *l;
    for(i=0;i<2;i++){
        reset_engine();Chim_Init();
        assert(aw_chim_far_draw);
        before=low;begin_map(frame_map);assert(Chim_Active());
        if(!i){
            l=ChimFar_Layer();assert(ChimFar_Loaded() && l);
            assert(l->nx==9 && l->ny==7 && l->block==4 && l->heights[3*9+5]==35);
            assert(fabs(l->step-256)<.001 && fabs(l->x0-(-1024))<.01 && fabs(l->y0-(-768))<.01);
            assert(low-before>=2*9*7);     /* the heights are in the low Hunk */
            far_draws=0;frame_at(64,64,40);aw_chim_far_draw(15,540);assert(far_draws==1 && far_drawn==l);
            set_cvar("chim_far",0);aw_chim_far_draw(15,540);assert(far_draws==1);set_cvar("chim_far",1);
            console_used=0;console[0]=0;console_capture=1;chim_command();console_capture=0;assert(strstr(console,"far terrain (chim_far 1, reach 896): maps/chimtest.far, 9 x 7"));
            remove("maps/chimtest.far");
        }else{
            assert(!ChimFar_Loaded());far_draws=0;aw_chim_far_draw(15,540);assert(!far_draws);
        }
        end_map();assert(!ChimFar_Loaded());
    }
    puts("far: the frame map's far terrain loads into the low Hunk, reaches the fog hook, goes with the map; none: nothing drawn");
}
static int story_rule(void){return story_flag;}
static void story(void){
    vec3_t mins={-7.32f,-7.12f,-16.625f},maxs={7.32f,7.12f,16.625f},a,b;trace_t t;int k;
    for(k=0;k<2;k++){
        reset_engine();Chim_Init();
        chim_story_hidden=story_rule;story_flag=k;
        begin_map(frame_map);frame_at(64,64,40);check_once();
        if(k)assert(!placement(0) && placement(4));
        else assert(placement(0) && placement(0)->leaves==1);
        VectorSet(a,32,32,200);VectorSet(b,32,32,40);t=chim_trace(a,mins,maxs,b);
        assert(k?t.fraction==1:t.fraction<1);
        end_map();
    }
    chim_story_hidden=NULL;
    printf("story ok%c",10);
}

/* Hinged doors (AW-20260928-12; aw_hinged_door.c through chim_hinged_door):
 * placement 1 (reference 1001, model 1: x -8..8, y -40..40, z 0..32, at
 * 124 64, yaw 0, reaching into the chunk east) is a door. It turns about its
 * origin with every copy, its box holds every pose, its collision turns with
 * it, and a catalogue made again starts at the pose the hook gives. */
static float door_pose;static int door_seen;
static int door_rule(unsigned pid,unsigned ref,const float *origin,float radius,float *yaw){
    if(ref!=1001)return 0;
    assert(pid==1 && fabs(origin[0]-124)<1e-3 && fabs(origin[1]-64)<1e-3 && radius>40.7f && radius<43);
    door_seen++;*yaw=door_pose;return 1;
}
static int door_solid(float x,float y){
    vec3_t a,b,zero={0,0,0};trace_t t;
    VectorSet(a,x,y,200);VectorSet(b,x,y,10);t=chim_trace(a,zero,zero,b);
    return t.fraction<1;
}
/* DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74 (aw_hinged_door.c AW_HingedDoorBox through aw_chim_door_model): door
 * placement PID opened to yaw -90 as it stands now: its origin (124 64), its model's own bounds (the loader's spread by a
 * unit, model.c) and the matrix its collision turns it by, so the leaf comes out along x 84..164, y 56..72 (the
 * collision's open pose above, a unit wider), never the square the drawn box holds every pose in; NOT is no door */
static void door_model_checks(unsigned pid,unsigned not){
    float origin[3],mins[3],maxs[3],rot[3][3],lo[3],hi[3],c,r;int j,k;
    assert(aw_chim_door_model==ChimChunks_DoorModel);
    assert(ChimChunks_DoorModel(pid,origin,mins,maxs,rot));
    assert(fabs(origin[0]-124)<1e-3f && fabs(origin[1]-64)<1e-3f);
    for(j=0;j<3;j++){
        c=origin[j];r=0;
        for(k=0;k<3;k++){c+=rot[j][k]*(mins[k]+maxs[k])*.5f;r+=(float)fabs(rot[j][k])*(maxs[k]-mins[k])*.5f;}
        lo[j]=c-r;hi[j]=c+r;
    }
    printf("door model: x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f%c",lo[0],hi[0],lo[1],hi[1],lo[2],hi[2],10);
    assert(fabs(lo[0]-84)<=1.01f && fabs(hi[0]-164)<=1.01f && fabs(lo[1]-56)<=1.01f && fabs(hi[1]-72)<=1.01f);
    assert(hi[1]-lo[1]<20 && hi[0]-lo[0]>78);
    assert(!ChimChunks_DoorModel(not,origin,mins,maxs,rot));
}
static void door(void){
    vec3_t zero={0,0,0},a;trace_t t;chim_place_t *p;int k;
    for(k=0;k<2;k++){
        reset_engine();Chim_Init();
        assert(aw_chim_door_yaw==ChimChunks_DoorYaw && aw_chim_door_clip==ChimChunks_DoorClip);
        chim_hinged_door=door_rule;door_pose=k?-90.f:0.f;door_seen=0;
        begin_map(frame_map);frame_at(64,64,40);check_once();
        p=placement(1);assert(p && (p->flags&CHIM_PLACE_HINGED) && door_seen>=1);
        assert(!(placement(0)->flags&CHIM_PLACE_HINGED));
        /* the box holds every pose: a square about the hinge */
        assert(p->maxs[0]-p->mins[0]>81 && fabs(p->mins[0]+p->maxs[0]-248)<.01f && fabs(p->mins[1]+p->maxs[1]-128)<.01f);
        assert(p->ent.angles[YAW]==door_pose);
        if(!k){
            /* closed: across x 116..132, y 24..104 */
            assert(door_solid(124,90) && !door_solid(150,64));
            assert(ChimChunks_DoorYaw(1+chim_frame.first_pid,-90)>=1);
            assert(p->ent.angles[YAW]==-90 && fabs(p->s+1)<1e-6f && fabs(p->c)<1e-6f);
        }
        /* open (yaw -90): along x 84..164, y 56..72 */
        assert(!door_solid(124,90) && door_solid(150,64));
        VectorSet(a,150,64,16);
        memset(&t,0,sizeof(t));t.fraction=1;
        assert(ChimChunks_DoorClip(1+chim_frame.first_pid,a,zero,zero,a,&t) && (t.startsolid || t.allsolid));
        VectorSet(a,124,90,16);memset(&t,0,sizeof(t));t.fraction=1;
        assert(ChimChunks_DoorClip(1+chim_frame.first_pid,a,zero,zero,a,&t) && !t.startsolid && !t.allsolid);
        assert(!ChimChunks_DoorClip(0+chim_frame.first_pid,a,zero,zero,a,&t));	/* not a door */
        assert(!ChimChunks_DoorYaw(4+chim_frame.first_pid,10));
        /* DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74: the door as it stands now, for the debug tools' measure */
        door_model_checks(1+chim_frame.first_pid,0+chim_frame.first_pid);
        end_map();
    }
    chim_hinged_door=NULL;
    printf("door ok%c",10);
}

/* Hinged doors in a CHIM room (chim_room.c through chim_hinged_door, the
 * frames' hook): the room record chim/rooms/doorroom.crm on the test world's
 * store (tests/test_chim_engine_native.py write_test_room) holds placement 0,
 * the door (reference 1001, model 1: x -8..8, y -40..40, z 0..32, at 124 64,
 * yaw 0), and placement 1, a plain box (reference 1002, model 0 at -100
 * -100). The room's door turns about its origin through ChimChunks_DoorYaw,
 * its collision turns with it through ChimChunks_DoorClip (both come to the
 * room while it runs), its box holds every pose, and a room loaded again
 * starts at the pose the hook gives. */
static const char *room_map="{\n\"classname\" \"worldspawn\"\n\"_chim_world\" \"chim\"\n\"_chim_room\" \"doorroom\"\n}\n{\n\"classname\" \"info_player_start\"\n}\n";
static int room_rule(unsigned pid,unsigned ref,const float *origin,float radius,float *yaw){
    if(ref!=1001)return 0;
    assert(pid==0 && fabs(origin[0]-124)<1e-3 && fabs(origin[1]-64)<1e-3 && radius>40.7f && radius<43);
    door_seen++;*yaw=door_pose;return 1;
}
static void roomdoor(void){
    vec3_t zero={0,0,0},a;trace_t t;int k;
    for(k=0;k<2;k++){
        reset_engine();Chim_Init();
        chim_hinged_door=room_rule;door_pose=k?-90.f:0.f;door_seen=0;
        begin_map(room_map);assert(ChimRoom_Active());frame_at(64,64,40);
        assert(door_seen==1);
        ChimRoom_Report();
        if(!k){
            /* closed: across x 116..132, y 24..104 */
            assert(door_solid(124,90) && !door_solid(150,64));
            assert(ChimChunks_DoorYaw(0,-45)==1);
            /* half way: neither the closed nor the open line */
            assert(!door_solid(124,96) && !door_solid(156,64));
            assert(ChimChunks_DoorYaw(0,-90)==1);
        }
        /* open (yaw -90): along x 84..164, y 56..72; the box held it, nothing was relinked */
        assert(!door_solid(124,90) && door_solid(150,64) && door_solid(100,64));
        VectorSet(a,150,64,16);memset(&t,0,sizeof(t));t.fraction=1;
        assert(ChimChunks_DoorClip(0,a,zero,zero,a,&t) && (t.startsolid || t.allsolid));
        VectorSet(a,124,90,16);memset(&t,0,sizeof(t));t.fraction=1;
        assert(ChimChunks_DoorClip(0,a,zero,zero,a,&t) && !t.startsolid && !t.allsolid);
        /* placement 1 is no door: not turned, not clipped alone, and it still stands */
        assert(!ChimChunks_DoorClip(1,a,zero,zero,a,&t) && !ChimChunks_DoorYaw(1,10));
        assert(door_solid(-100,-100));
        door_model_checks(0,1);   /* DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74: through the room */
        end_map();
        assert(!ChimRoom_Active() && !ChimChunks_DoorYaw(0,0));
    }
    chim_hinged_door=NULL;
    printf("roomdoor ok%c",10);
}

/* AREA-CHANGE-MEMORY-64 (the area change rule): a room's loaded data is freed in full on leaving it; only an exterior's
 * models and textures stay, unlocked, as the purgeable cache. With the automatic Fast RAM banks (persistent: a model or
 * texture goes there first) the room's (doorroom, on the test world's store) are loaded into them; at the room's end
 * none is left, through three visits in a row (a door from a room into a room of the same store) and after a frame
 * map, whose own stay (autoram). Fails on the engine before: a room's models and textures stayed in the persistent
 * banks after its end (only a store change, town to room, dropped them). */
static void roomfree(void){
    chim_zone_stats_t s;int k,ticks;
    chim_fast_avail=fake_avail;chim_fast_alloc=fake_alloc;chim_fast_free=fake_free;
    fake_machine(128,64,51);
    reset_engine();Chim_Init();memory_start();
    ChimZone_Stats(&s);assert(s.banks==2);
    for(k=0;k<3;k++){
        begin_map(room_map);assert(ChimRoom_Active());frame_at(64,64,40);
        ChimZone_Stats(&s);assert(s.kind_blocks[CHIM_KIND_MODEL]>0);       /* the room's models, loaded */
        end_map();
        ChimZone_Stats(&s);
        printf("roomfree: after room visit %d: %d model blocks (%lu bytes), %d texture blocks (%lu bytes)\n",k+1,
               s.kind_blocks[CHIM_KIND_MODEL],s.kind_bytes[CHIM_KIND_MODEL],s.kind_blocks[CHIM_KIND_TEXTURE],
               s.kind_bytes[CHIM_KIND_TEXTURE]);
        assert(!s.kind_blocks[CHIM_KIND_MODEL] && !s.kind_blocks[CHIM_KIND_TEXTURE]);
        assert(s.banks==2);                                                 /* the banks stay: only their contents go */
    }
    /* an exterior frame map's stay as the purgeable cache */
    begin_map(frame_map);for(ticks=0;ticks<5;ticks++)frame_at(64,64,40);end_map();
    ChimZone_Stats(&s);
    printf("roomfree: after the frame map: %d model blocks, %d texture blocks\n",s.kind_blocks[CHIM_KIND_MODEL],
           s.kind_blocks[CHIM_KIND_TEXTURE]);
    assert(s.kind_blocks[CHIM_KIND_MODEL]>0);
    /* and the room after it: at its end nothing of either is kept */
    begin_map(room_map);assert(ChimRoom_Active());frame_at(64,64,40);end_map();
    ChimZone_Stats(&s);assert(!s.kind_blocks[CHIM_KIND_MODEL] && !s.kind_blocks[CHIM_KIND_TEXTURE]);
    chim_fast_avail=NULL;chim_fast_alloc=NULL;chim_fast_free=NULL;
    printf("roomfree ok\n");
}

/* ROOM-FIRST-LOAD-SLOW-67: a room's load opens the files of the index's file table it reads (here the test world's
 * sector files). Each open used to measure the file's length by a seek to its end, which walks the file's whole
 * extension chain on FFS (about 1,850 blocks for a 66 MB pack of the interiors store; 23 opens in Akulakhan's Chamber's
 * load on v0.0.72-dev9). A file as large as chim_open_examine_kib now asks the file system for its length (0 here:
 * the test world's files are small); -1 keeps the first method; the default 1024 leaves small files on the seek. The
 * room loads and stands the same with each. Run with the FFS layer (PACK_WRAP) and FFS_EXT bytes a block. */
static void packopen(void){
    static const float kib[3]={-1,0,1024};
    long table_opens[3],table_seeks[3],asks[3],walked[3];int k,i,known;
    if(getenv("FFS_EXT"))ffs_ext=atol(getenv("FFS_EXT"));
    assert(ffs_ext>0);
    for(k=0;k<3;k++){
        reset_engine();Chim_Init();
        /* set when the engine has it; an engine from before it loads all three the first way, and the counts below
         * show it (the check fails on them, not on a missing name) */
        for(i=known=0;i<numcvars;i++)if(!strcmp(cvars[i]->name,"chim_open_examine_kib")){cvars[i]->value=kib[k];known=1;}
        if(!known)printf("packopen: the engine has no chim_open_examine_kib%c",10);
        memset(&fsc,0,sizeof(fsc));length_asks=0;
        begin_map(room_map);assert(ChimRoom_Active());frame_at(64,64,40);
        assert(door_solid(-100,-100));                               /* the room's plain box stands */
        table_opens[k]=fsc.table_opens;table_seeks[k]=fsc.table_length_seeks;asks[k]=length_asks;walked[k]=fsc.walked;
        printf("packopen kib %g: %ld opens (%ld of the file table), %ld length seeks (%ld of the file table, %ld blocks"
               " walked), %ld lengths asked of the file system; %ld seeks (%ld backward), %ld blocks walked in all;"
               " %ld reads, %ld bytes%c",kib[k],fsc.opens,fsc.table_opens,fsc.length_seeks,fsc.table_length_seeks,
               fsc.length_walked,length_asks,fsc.seeks,fsc.back,fsc.walked,fsc.reads,fsc.bytes,10);
        end_map();Chim_FilesClose();
    }
    /* the layer saw the load: it opened file-table files */
    assert(table_opens[0]>0 && table_opens[1]==table_opens[0] && table_opens[2]==table_opens[0]);
    /* the first method: every open of the file table measured its length by a seek to the end */
    assert(table_seeks[0]==table_opens[0] && asks[0]==0);
    /* the file system's length: no open of the file table seeks to its end, each asked once */
    assert(table_seeks[1]==0 && asks[1]==table_opens[1] && walked[1]<walked[0]);
    /* the default leaves files under 1 MiB on the seek (a block or two, less than a second name lookup) */
    assert(table_seeks[2]==table_opens[2] && asks[2]==0);
    printf("packopen ok%c",10);
}

/* ROOM-FIRST-LOAD-SLOW-67 (fix 2): a room reads its models in the record's order and each model's textures in the middle
 * of its stream, from one pack. With one handle to a file every jump back (the next model before the last texture, a
 * stream's next lump after its texture) walked the file's extension blocks from its start. With chim_room_handles a read
 * takes the handle of its file that walks least to it, or one more (never the stream's), and the extra handles close
 * when the try ends, loaded or failed; under CHIM_HANDLE_FLOOR of free Fast RAM no extra handle opens. Built with
 * PACK_WRAP, -DCHIM_OPEN_FILES=1 (so an extra handle is one past it) and -DCHIM_FFS_SPAN=64, run with FFS_EXT=64, on
 * the room with the streamed model (write_test_room stream): models 0, 1, 2 and then their textures in one pack. */
extern int Chim_FilesOpen(int *extra) __attribute__((weak));
static void damage_model(int m);
static int handles_extra(void){int extra=0;if(Chim_FilesOpen)Chim_FilesOpen(&extra);return extra;}
static void set_soft(const char *name,float value){
    int i;for(i=0;i<numcvars;i++)if(!strcmp(cvars[i]->name,name)){cvars[i]->value=value;return;}
    printf("roomhandles: the engine has no %s%c",name,10);
}
static void roomhandles_load(const char *what,float handles){
    /* every open asks the file system for the length (fix 1), so the counts below are the reads' own */
    reset_engine();Chim_Init();set_soft("chim_room_handles",handles);set_soft("chim_open_examine_kib",0);
    memset(&fsc,0,sizeof(fsc));console_used=0;console[0]=0;console_capture=1;
    begin_map(room_map);console_capture=0;
    assert(ChimRoom_Active());frame_at(64,64,40);
    /* the room stands whole: every model loaded (2 streamed), the boxes solid */
    assert(ChimModels_Find(0) && ChimModels_Find(1) && ChimModels_Find(2));
    assert(door_solid(-100,-100) && door_solid(100,-60));
    printf("roomhandles %s (chim_room_handles %g): %ld opens of the file table, %ld open at most; %ld seeks (%ld backward),"
           " %ld blocks walked; %ld open after the load, %d past CHIM_OPEN_FILES%c",what,handles,fsc.table_opens,
           fsc.table_most,fsc.table_seeks,fsc.table_back,fsc.table_walked,fsc.table_now,handles_extra(),10);
    /* the load's end: no more than CHIM_OPEN_FILES handles stay */
    assert(fsc.table_now<=CHIM_OPEN_FILES && handles_extra()==0);
}
static void roomhandles(void){
    long opens[2],most[2],back[2],walked[2],seeks[2];int k,packed;
    if(getenv("FFS_EXT"))ffs_ext=atol(getenv("FFS_EXT"));
    assert(ffs_ext==CHIM_FFS_SPAN);
    for(k=0;k<2;k++){
        roomhandles_load(k?"default":"one handle to a file",k?12:1);
        opens[k]=fsc.table_opens;most[k]=fsc.table_most;back[k]=fsc.table_back;walked[k]=fsc.table_walked;
        seeks[k]=fsc.table_seeks;
        if(k)assert(strstr(console,"more pack handles opened") && strstr(console,"0 still held by a stream"));
        end_map();
    }
    /* one handle to a file: the one pack's handle went back for the second model and for the stream's lumps */
    packed=aw_blockfile_count.made>0;       /* a packed file's kept blocks take some of the jumps without the disk */
    assert(most[0]==1 && back[0]>=(packed?1:2));
    /* more handles: one more opened, the jumps back gone but the stream's header read again (AW_BrushStreamBegin), and
     * fewer blocks walked; the load reads the same */
    assert(most[1]>CHIM_OPEN_FILES && opens[1]>opens[0]);
    assert(back[1]<back[0] && walked[1]<walked[0]+packed && seeks[1]<=seeks[0]);
    /* the largest free Fast RAM block under CHIM_HANDLE_FLOOR (512 KiB): no extra handle, the room loads as before */
    chim_fast_avail=fake_avail;fake_machine(32,0,0);fake_region[0]=256*1024;
    roomhandles_load("256 KiB largest block",12);
    assert(fsc.table_most==1 && fsc.table_back==back[0]);
    end_map();chim_fast_avail=NULL;
    /* the failure path: model 2's stream fails past its textures (its first node names a plane far outside), the try
     * had opened its extra handle, the room is refused, and the handle is closed */
    roomhandles_load("before the damage",12);
    damage_model(2);
    end_map();
    reset_engine();Chim_Init();set_soft("chim_room_handles",12);set_soft("chim_open_examine_kib",0);
    memset(&fsc,0,sizeof(fsc));console_used=0;console[0]=0;console_capture=1;
    expect_host_error=1;host_error_text[0]=0;
    if(!setjmp(host_error_jump)){begin_map(room_map);assert(!"the room was not refused");}
    expect_host_error=0;console_capture=0;
    printf("roomhandles failed load: %ld opens of the file table, %ld open at most, %ld open after it, %d past"
           " CHIM_OPEN_FILES%c",fsc.table_opens,fsc.table_most,fsc.table_now,handles_extra(),10);
    assert(!ChimRoom_Active() && strstr(host_error_text,"its room record or models cannot be loaded"));
    /* the bytes written above lie elsewhere in a packed file: it is refused before a stream starts */
    assert(packed || (fsc.table_most>CHIM_OPEN_FILES && strstr(console,"more pack handles opened")));
    assert(fsc.table_now<=CHIM_OPEN_FILES && handles_extra()==0);
    end_map();
    printf("roomhandles ok%c",10);
}

/* ROOM-VAI000-PLACEMENT-MODEL-UNLISTED-72: a room loads whole with the track
 * hook set, as the game sets it (aw_trackplay.c AW_TrackInit). The test room
 * has no rooms/doorroom.awt: the hook hears (NULL, 0) at the load and at the
 * end, and the room's placements stand. In v0.0.72-dev6 the track file's open
 * cleared the pack, the placements were laid over the record and the load
 * failed ("a placement names a model the record does not list"). */
extern void (*chim_room_track)(const unsigned char *data, long bytes);
static int track_calls,track_nonempty;
static void track_hook(const unsigned char *data,long bytes){
    track_calls++;if(data||bytes)track_nonempty++;
}
static void roomtrack(void){
    reset_engine();Chim_Init();
    chim_room_track=track_hook;track_calls=track_nonempty=0;
    begin_map(room_map);assert(ChimRoom_Active());frame_at(64,64,40);
    assert(track_calls>=1 && !track_nonempty);
    assert(door_solid(-100,-100) && door_solid(124,90));
    end_map();
    assert(!ChimRoom_Active() && !track_nonempty);
    chim_room_track=NULL;
    printf("roomtrack ok%c",10);
}

/* PICKUP-PLACED-58: a placed item taken from a CHIM room (chim_room.c
 * ChimRoom_Hide): the plain box (reference 1002) leaves the room, not solid
 * and its efrags gone, only once; a reference with a cut piece's bits matches
 * its source; Enable brings it back solid; another reference changes nothing. */
int ChimRoom_RefLight(unsigned reference);
static void roomtake(void){
    int before;
    reset_engine();Chim_Init();
    begin_map(room_map);assert(ChimRoom_Active());frame_at(64,64,40);
    assert(door_solid(-100,-100));
    before=aw_efrags_used;
    assert(ChimRoom_Hide(4242,1)==0 && door_solid(-100,-100));
    assert(ChimRoom_Hide(1002,1)==1);
    assert(!door_solid(-100,-100));
    assert(aw_efrags_used<=before);
    assert(ChimRoom_Hide(1002,1)==0);               /* already out */
    frame_at(64,64,40);assert(!door_solid(-100,-100));
    assert(ChimRoom_Hide(1002,0)==1 && door_solid(-100,-100));
    assert(ChimRoom_Hide(0,1)==0);
    /* REF-IDENTITY-MERGED-MASTER-66: placement 2 is Tribunal's reference 1003 under the merged master's number
     * (2^22 + 1003); the use table and the object state name it by its stable id (2^20 + 1003): both forms find it,
     * the base game's own 1003 does not */
    assert(ChimRoom_Has((1u<<20)|1003)==1 && ChimRoom_Has((1u<<22)|1003)==1 && ChimRoom_Has(1003)==0);
    /* MIST-STATIC-WHITE-SCREEN-79: a placement's own light level by its reference, in either form; none for a placement
     * without one, another reference, no reference and (below) no room */
    assert(ChimRoom_RefLight(1002)==25 && ChimRoom_RefLight((1u<<20)|1003)==76 && ChimRoom_RefLight((1u<<22)|1003)==76);
    assert(!ChimRoom_RefLight(1001) && !ChimRoom_RefLight(1003) && !ChimRoom_RefLight(4242) && !ChimRoom_RefLight(0));
    assert(door_solid(-100,60) && ChimRoom_Hide((1u<<20)|1003,1)==1 && !door_solid(-100,60));
    assert(ChimRoom_Hide((1u<<22)|1003,0)==1 && door_solid(-100,60));
    end_map();
    assert(ChimRoom_Hide(1002,1)==0);               /* no room */
    assert(ChimRoom_RefLight(1002)==0);
    printf("roomtake ok%c",10);
}

/* TREES-DEPTH-56 (HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47): the eye's sight (aw_scenery.c aw_sight, chim_room.c's sight
 * clip, aw_scene.c's harvest wrappers set it). The sight world (tests/test_chim_engine_native.py write_test_world
 * sight=True): placement 6, a solid sprite tree's collision (model 3: no faces, "f/flora_tree_ac_01@s1#collision_only",
 * x 164..196, y 134..166, z 0..64), placement 7, a collision-only wall tile (model 4: no faces,
 * "i/in_v_arena_01@s1@tile5,0", x -136..-104, y 134..166), and model 1 drawn under a flora name ("f/flora_bc_shelf_01@s1",
 * placement 1: x 116..132, y 24..104, z 0..32). Declared here as by their makers, in no header a CHIM stage keys. */
extern int aw_sight;
extern void (*aw_chim_sight_clip)(vec3_t,vec3_t,vec3_t,vec3_t,trace_t *);
int ChimRoom_SightFlora(const char *name);
unsigned long ChimRoom_SightReads(void);
static trace_t sight_move(float x0,float y0,float z0,float x1,float y1,float z1,int sight,int stand){
    static vec3_t zero={0,0,0},hull_mins={-7.32f,-7.12f,-16.625f},hull_maxs={7.32f,7.12f,16.625f};
    vec3_t a,b;trace_t t;int was=aw_sight;
    VectorSet(a,x0,y0,z0);VectorSet(b,x1,y1,z1);
    aw_sight=sight;t=SV_Move(a,stand?hull_mins:zero,stand?hull_maxs:zero,b,MOVE_NORMAL,&edicts[1]);aw_sight=was;
    return t;
}
static void sight_same(float x0,float y0,float z0,float x1,float y1,float z1){
    trace_t plain=sight_move(x0,y0,z0,x1,y1,z1,0,0),seen=sight_move(x0,y0,z0,x1,y1,z1,1,0);
    assert(plain.fraction<1);same_trace(&plain,&seen);
}
static void sight_names(void){
    assert(ChimRoom_SightFlora("f/flora_tree_ac_01@s1#collision_only"));    /* the sprite recipe's mark */
    assert(ChimRoom_SightFlora("x/flora_ashtree_04@s2#2"));                 /* a flora name with no mark */
    assert(ChimRoom_SightFlora("F\\Flora_Tree_03@s0.5"));                   /* any case, either slash */
    assert(ChimRoom_SightFlora("f/flora_tree_ai_05@s1.48"));
    assert(!ChimRoom_SightFlora("i/in_v_arena_01@s1@tile5,0"));             /* the rooms' collision-only wall tiles */
    assert(!ChimRoom_SightFlora("i/in_akulacave00@s1@tile8,7#3"));
    assert(!ChimRoom_SightFlora("c/c_ring_common05@s1"));                   /* Solstheim's ring with no faces */
    assert(!ChimRoom_SightFlora("x/ex_common_wall_01@s1") && !ChimRoom_SightFlora("m0") && !ChimRoom_SightFlora(""));
}
static void sight(void){
    trace_t t;unsigned long reads;
    sight_names();
    reset_engine();Chim_Init();
    assert(aw_chim_sight_clip && aw_sight==0);
    begin_map(frame_map);frame_at(30,150,40);check_once();
    assert(placement(0) && placement(1) && placement(3) && placement(4) && placement(6) && placement(7));
    assert(placement(6)->ent.model->nummodelsurfaces==0 && placement(7)->ent.model->nummodelsurfaces==0);
    assert(placement(1)->ent.model->nummodelsurfaces>0);
    reads=ChimRoom_SightReads();
    /* the tree's collision: the plain ray stops at its trunk, the eye's sight passes it */
    t=sight_move(140,150,40,230,150,40,0,0);assert(t.fraction<1 && t.endpos[0]<164.5f);
    assert(ChimRoom_SightReads()==reads);
    t=sight_move(140,150,40,230,150,40,1,0);assert(t.fraction==1 && !t.startsolid && !t.allsolid);
    assert(ChimRoom_SightReads()==reads+1);
    t=sight_move(140,150,40,230,150,40,1,0);assert(t.fraction==1);
    assert(ChimRoom_SightReads()==reads+1);                                   /* the verdict is kept */
    /* walking (a standing box) with it clear still stops at the tree's collision (the placed collision's pieces) */
    if(chim_world.minor>=CHIM_PLACED_MINOR){t=sight_move(140,150,40,230,150,40,0,1);assert(t.fraction<1);}
    /* a collision-only wall tile, a drawn model of a flora name and the other placements stop the sight as before */
    sight_same(-160,150,40,-80,150,40);
    assert(ChimRoom_SightReads()==reads+2);                                   /* the wall tile's name, read once */
    sight_same(100,90,20,150,90,20);
    sight_same(-40,40,20,60,40,20);sight_same(32,-20,30,32,80,30);sight_same(64,-120,10,64,0,10);
    assert(ChimRoom_SightReads()==reads+2);                                   /* drawn models: no name read */
    assert(aw_sight==0);
    end_map();
    /* the next map reads the names again: a model id names another model in another store */
    begin_map(frame_map);frame_at(30,150,40);check_once();
    t=sight_move(140,150,40,230,150,40,1,0);assert(t.fraction==1 && ChimRoom_SightReads()==reads+3);
    t=sight_move(140,150,40,230,150,40,0,0);assert(t.fraction<1);
    end_map();
    printf("sight ok%c",10);
}
/* The same in a CHIM room (write_test_room sight=True): placement 4, the tree's collision (model 3) at 40 60, x 24..56,
 * y 44..76; placement 5, the wall tile (model 4) at -30 -20, x -46..-14, y -36..-4; the door (model 1, drawn, a flora
 * name) at 124 64 and the boxes (model 0). Asked through AW_SceneryClip (chim_trace, where aw_sight is read), as the
 * other room cases ask their clip: in a room SV_Move also clips the fixture's stub world (make_world), whose hulls have
 * no clip nodes (the frame's sight above goes through SV_Move: there the CHIM clip answers for the world). */
static trace_t room_sight(float x0,float y0,float z0,float x1,float y1,float z1,int sight,int stand){
    vec3_t a,b,zero={0,0,0},mins={-7.32f,-7.12f,-16.625f},maxs={7.32f,7.12f,16.625f};trace_t t;int was=aw_sight;
    VectorSet(a,x0,y0,z0);VectorSet(b,x1,y1,z1);
    aw_sight=sight;t=chim_trace(a,stand?mins:zero,stand?maxs:zero,b);aw_sight=was;
    return t;
}
static void room_same(float x0,float y0,float z0,float x1,float y1,float z1){
    trace_t plain=room_sight(x0,y0,z0,x1,y1,z1,0,0),seen=room_sight(x0,y0,z0,x1,y1,z1,1,0);
    assert(plain.fraction<1);same_trace(&plain,&seen);
}
static void roomsight(void){
    trace_t t;unsigned long reads;
    reset_engine();Chim_Init();
    begin_map(room_map);assert(ChimRoom_Active() && !Chim_Active());frame_at(64,64,40);
    reads=ChimRoom_SightReads();
    t=room_sight(0,60,40,80,60,40,0,0);assert(t.fraction<1 && t.endpos[0]<24.5f);
    t=room_sight(0,60,40,80,60,40,1,0);assert(t.fraction==1 && ChimRoom_SightReads()==reads+1);
    t=room_sight(0,60,40,80,60,40,0,1);assert(t.fraction<1 && t.endpos[0]<24.5f);    /* walking: stopped as before */
    room_same(-60,-20,40,0,-20,40);                                           /* the wall tile */
    room_same(100,90,20,150,90,20);                                           /* the door, drawn, a flora name */
    room_same(40,-150,30,40,-50,30);                                          /* a box */
    assert(ChimRoom_SightReads()==reads+2 && aw_sight==0);
    end_map();
    printf("roomsight ok%c",10);
}

/* TREE-VIEW-FLOAT-38: is a placed model ground at a marked tree card's foot (chim_room.c ChimRoom_FloraGround, which
 * r_main.c R_NeedsFloraLand asks through r_flora_ground)? In the sight world: placement 1 draws model 1 under a flora
 * name ("f/flora_bc_shelf_01@s1"), placement 3 the same model, placement 0 model 0 ("m0"), placement 6 the tree's
 * collision (model 3, "f/flora_tree_ac_01@s1#collision_only"), placement 7 the wall tile (model 4,
 * "i/in_v_arena_01@s1@tile5,0"). Each model's name is read once a map, at most two a frame; any other entity is no
 * placement's and reads nothing. */
int ChimRoom_FloraGround(entity_t *ent,int frame);
static void floraground(void){
    entity_t other;model_t plain;unsigned long reads;
    reset_engine();Chim_Init();
    begin_map(frame_map);frame_at(30,150,40);check_once();
    assert(placement(0) && placement(1) && placement(3) && placement(6) && placement(7));
    reads=ChimRoom_SightReads();
    assert(ChimRoom_FloraGround(&placement(1)->ent,100)==1 && ChimRoom_SightReads()==reads+1);
    assert(ChimRoom_FloraGround(&placement(0)->ent,100)==0 && ChimRoom_SightReads()==reads+2);
    assert(ChimRoom_FloraGround(&placement(7)->ent,100)==-1 && ChimRoom_SightReads()==reads+2);   /* two this frame */
    assert(ChimRoom_FloraGround(&placement(3)->ent,100)==1 && ChimRoom_SightReads()==reads+2);    /* model 1: kept */
    assert(ChimRoom_FloraGround(&placement(7)->ent,101)==0 && ChimRoom_SightReads()==reads+3);
    assert(ChimRoom_FloraGround(&placement(6)->ent,101)==1 && ChimRoom_SightReads()==reads+4);
    assert(ChimRoom_FloraGround(&placement(1)->ent,102)==1 && ChimRoom_FloraGround(&placement(0)->ent,102)==0);
    assert(ChimRoom_SightReads()==reads+4);
    /* no placement's: a map's own brush model, a model of no kind, no model at all */
    memset(&other,0,sizeof(other));memset(&plain,0,sizeof(plain));
    plain.type=mod_brush;strcpy(plain.name,"*1");other.model=&plain;
    assert(ChimRoom_FloraGround(&other,103)==-1);
    plain.type=mod_alias;strcpy(plain.name,"chim:m1");assert(ChimRoom_FloraGround(&other,103)==-1);
    other.model=NULL;assert(ChimRoom_FloraGround(&other,103)==-1 && ChimRoom_FloraGround(NULL,103)==-1);
    assert(ChimRoom_SightReads()==reads+4);
    end_map();
    /* the next map reads the names again: a model id names another model in another store */
    begin_map(frame_map);frame_at(30,150,40);check_once();
    assert(ChimRoom_FloraGround(&placement(1)->ent,104)==1 && ChimRoom_SightReads()==reads+5);
    end_map();
    printf("floraground ok%c",10);
}

/* MWSCRIPT-WATER-LEVEL-STATIC-67: the room's water plane moved (aw_water.c AW_WaterPlaneSet through the room
 * loader's hook aw_water_relink, chim_room.c ChimRoom_WaterMoved). The room's four placements: the door (model 1,
 * drawn box z -1..33) and three boxes (model 0, z -1..65). A placement whose box the plane passed is linked again,
 * once per pass, the others keep their efrags; the efrag count is the same after (none leaked, none doubled); a
 * taken placement stays out; nothing before the room is linked in the client's map, nothing with no room. */
static void roomwater(void){
    int before;
    reset_engine();Chim_Init();
    begin_map(room_map);assert(ChimRoom_Active());
    assert(aw_water_relink);
    aw_water_relink(-1000,16);assert(ChimRoom_WaterRelinked()==0);   /* not linked in the client's map yet */
    frame_at(64,64,40);
    before=aw_efrags_used;assert(before>0);
    aw_water_relink(-1000,-900);assert(ChimRoom_WaterRelinked()==0);  /* under every placement both times */
    aw_water_relink(-900,16);assert(ChimRoom_WaterRelinked()==4);     /* now it cuts all four */
    assert(aw_efrags_used==before);
    aw_water_relink(16,20);assert(ChimRoom_WaterRelinked()==4);       /* still cuts all four: nothing */
    aw_water_relink(20,50);assert(ChimRoom_WaterRelinked()==5);       /* over the door, still through the boxes */
    aw_water_relink(50,100);assert(ChimRoom_WaterRelinked()==8);      /* over every box too */
    assert(aw_efrags_used==before && door_solid(-100,-100));
    /* the box 1002 taken: it stays out while the water falls back under everything */
    assert(ChimRoom_Hide(1002,1)==1);
    aw_water_relink(100,-900);assert(ChimRoom_WaterRelinked()==11);
    assert(!door_solid(-100,-100) && aw_efrags_used<=before);
    console_used=0;console[0]=0;console_capture=1;ChimRoom_Report();console_capture=0;
    assert(strstr(console,"the water plane moved 6 times; 11 placements it passed were linked again"));
    end_map();
    aw_water_relink(-900,16);assert(ChimRoom_WaterRelinked()==0);     /* no room */
    printf("roomwater ok%c",10);
}

/* MWSCRIPT-ROTATE-NO-ENTITY-59 / MWSCRIPT-HURTCOLLIDING-TRAPS-NO-HARM-69 (v0.0.70): a room placement no table lists,
 * named by a script (aw_hinged_door.c AW_MoverAdopt and AW_PlacementTouches through aw_chim_place_adopt, chim_room.c
 * ChimRoom_Adopt): the plain box 1004 (model 0: x and y -16..16, z 0..64, at 40 -100, pid 3). Before a script names it
 * no movers' hook takes it; named, it is found by its reference (once a load: the next call searches nothing), its
 * collision answers alone (a point in it, a point beside it, the player's box swept down onto its top), it turns about
 * its own x as a script's Rotate x 90 turns it (OpenMW: roll -90 here: the box then lies along y, 64 long, 32 high),
 * drawn and solid there, its place read; taken out it is no longer solid for its own trace either; a reference nothing
 * draws is none; a new load starts with nothing taken; the room's report counts it. */
extern int (*aw_chim_place_adopt)(unsigned reference,const float *near,unsigned *pid);
static void roomscenery(void){
    vec3_t zero={0,0,0},a,b,mins={-7.32f,-7.12f,-16.625f},maxs={7.32f,7.12f,16.625f};trace_t t;unsigned pid=99;
    float d[3]={0,0,0},now[3],near[3]={40,-90,0};int k;
    for(k=0;k<2;k++){
        reset_engine();Chim_Init();
        begin_map(room_map);assert(ChimRoom_Active());frame_at(64,64,40);
        VectorSet(a,40,-100,30);memset(&t,0,sizeof(t));t.fraction=1;
        assert(!ChimMovers_Turn(3,d,now) && !ChimChunks_DoorClip(3,a,zero,zero,a,&t));   /* nobody named it yet */
        pid=99;assert(aw_chim_place_adopt && !aw_chim_place_adopt(4242,NULL,&pid) && pid==99);
        assert(aw_chim_place_adopt(1004,near,&pid) && pid==3 && aw_chim_place_adopt(1004,NULL,&pid) && pid==3);
        /* its own collision alone */
        memset(&t,0,sizeof(t));t.fraction=1;
        assert(ChimChunks_DoorClip(3,a,zero,zero,a,&t) && (t.startsolid || t.allsolid));
        VectorSet(a,40,-60,30);memset(&t,0,sizeof(t));t.fraction=1;
        assert(ChimChunks_DoorClip(3,a,zero,zero,a,&t) && !t.startsolid && !t.allsolid);
        /* the player standing on its top: his box swept 2 units down meets it from above */
        VectorSet(a,40,-100,64+16.625f+.03125f);VectorCopy(a,b);b[2]-=2;memset(&t,0,sizeof(t));t.fraction=1;VectorCopy(b,t.endpos);
        assert(ChimChunks_DoorClip(3,a,mins,maxs,b,&t) && !t.startsolid && t.fraction<1 && t.plane.normal[2]>.7f);
        assert(ChimMovers_Origin(3,now) && fabs(now[0]-40)<1e-3 && fabs(now[1]+100)<1e-3);
        if(!k){
            /* a script's Rotate x 90 (aw_move_rules.c AW_MoveScriptObjectTurn: roll -90): along y from -100 to -36 */
            assert(door_solid(40,-110) && !door_solid(40,-50));
            d[2]=-90;assert(ChimMovers_Turn(3,d,now)==1 && fabs(now[2]+90)<1e-3);
            assert(!door_solid(40,-110) && door_solid(40,-50) && door_solid(40,-40) && !door_solid(40,-30));
            VectorSet(a,40,-50,10);memset(&t,0,sizeof(t));t.fraction=1;
            assert(ChimChunks_DoorClip(3,a,zero,zero,a,&t) && (t.startsolid || t.allsolid));   /* 32 high: z -16..16 */
            VectorSet(a,40,-50,30);memset(&t,0,sizeof(t));t.fraction=1;
            assert(ChimChunks_DoorClip(3,a,zero,zero,a,&t) && !t.startsolid && !t.allsolid);
            /* taken out: not solid, not even for its own trace (a disabled trap hurts no one) */
            assert(ChimRoom_Hide(1004,1)==1 && !door_solid(40,-50));
            VectorSet(a,40,-50,10);memset(&t,0,sizeof(t));t.fraction=1;
            assert(!ChimChunks_DoorClip(3,a,zero,zero,a,&t));
            assert(ChimRoom_Hide(1004,0)==1 && door_solid(40,-50));
            console_used=0;console[0]=0;console_capture=1;ChimRoom_Report();console_capture=0;
            assert(strstr(console,"scripts named") && strstr(console,"taken by the movers' hooks"));
        }else{
            /* the second load: the box at its start again (the record), nothing taken before the script names it */
            assert(door_solid(40,-110) && !door_solid(40,-50));
        }
        end_map();
        assert(!ChimRoom_Active() && !aw_chim_place_adopt(1004,NULL,&pid));   /* no room */
    }
    printf("roomscenery ok%c",10);
}

/* MWSCRIPT-ROTATE-NO-ENTITY-59, the outdoor half (v0.0.70): a streamed placement no table lists, named by its own
 * script (aw_hinged_door.c AW_MoverAdopt through aw_chim_place_adopt, chim_room.c ChimFrame_Adopt): placement 1
 * (reference 1001, model 1: x -8..8, y -40..40, z 0..32, at 124 64, reaching into the chunk east: two copies). Before
 * its script names it no movers' hook takes it; named where the script's object stands it is found by its own record
 * read again (a named object with no place to look, a place where nothing stands, a placement of another reference
 * standing there and a reference nothing draws are none), every copy taken; four searches a frame, the fifth waits
 * for the next frame; a script's Rotate x 90 (roll -90) turns both copies and its collision with them (y 24..104
 * before, 64..96 after, z -40..40), the efrags linked again at the grown box; the next calls search nothing, read
 * nothing and turn it by the index (no pass over the loaded placements); taken out it is not solid, back it is; a new
 * map starts with nothing taken. Before, a frame placement no M row listed never turned (the swinging signs). */
static int loaded_copies(unsigned pid,int flag){
    int i,j,n=0;
    for(i=0;i<chim_frame.count;i++){chim_entry_t *e=&chim_frame.entries[i];chim_chunk_t *c=e->chunk.data;
        if(e->state==CHIM_STATE_ABSENT || !c)continue;
        for(j=0;j<c->records;j++)if(c->places[j].pid==pid && (c->places[j].flags&flag)==flag)n++;}
    return n;
}
static int hinged_copies(unsigned pid){return loaded_copies(pid,CHIM_PLACE_HINGED);}
/* the frames' movers line of chim status (chim_room.c ChimRoom_Report): 8 numbers, 1 when it is there */
static int frame_movers_line(unsigned long v[8]){
    const char *at;
    memset(v,0,8*sizeof(v[0]));   /* none counted yet: no line */
    console_used=0;console[0]=0;console_capture=1;ChimRoom_Report();console_capture=0;
    if(!(at=strstr(console,"frame movers: ")))return 0;
    return sscanf(at,"frame movers: %lu copies indexed now (%*[^)]), the index made %lu times for %lu looks (%lu passes over "
                  "every loaded placement); scripts named %lu placements no table lists (searched), %lu taken by the "
                  "movers' hooks, %lu records read again, %lu waited a frame",
                  &v[0],&v[1],&v[2],&v[3],&v[4],&v[5],&v[6],&v[7])==8;
}
static void framescenery(void){
    float d[3]={0,0,0},now[3],near[3]={127,61,0},nothing[3]={170,64,0},at0[3]={32,32,0},on1[3]={124,64,0};
    unsigned pid=99,first;unsigned long a[8],b[8],base[8];int k,i;
    for(k=0;k<2;k++){
        reset_engine();Chim_Init();
        begin_map(frame_map);frame_at(64,64,40);check_once();
        first=chim_frame.first_pid;
        assert(placement(1) && !(placement(1)->flags&CHIM_PLACE_HINGED) && !hinged_copies(1+first));
        assert(!ChimMovers_Turn(1+first,d,now) && !ChimMovers_Origin(1+first,now));   /* nobody named it yet */
        assert(door_solid(124,40) && door_solid(124,80) && !door_solid(124,110));
        assert(aw_chim_place_adopt);frame_movers_line(base);
        pid=99;
        assert(!aw_chim_place_adopt(1001,NULL,&pid) && pid==99);      /* a named object: no place to look for it */
        assert(!aw_chim_place_adopt(1005,nothing,&pid) && pid==99);   /* nothing stands there */
        assert(!aw_chim_place_adopt(1003,at0,&pid) && pid==99);       /* placement 0 stands there: reference 1000 */
        assert(!aw_chim_place_adopt(4242,on1,&pid) && pid==99);       /* nothing draws it */
        assert(aw_chim_place_adopt(1001,near,&pid) && pid==1+first);  /* the fourth search this frame */
        assert(hinged_copies(1+first)==2);                             /* both copies: its own record and the reach copy */
        pid=99;assert(!aw_chim_place_adopt(1000,at0,&pid) && pid==99);   /* the fifth waits for the next frame */
        /* four searches, one found, three records read (nothing stood at the first place), one waited */
        assert(frame_movers_line(a) && a[4]-base[4]==4 && a[5]-base[5]==1 && a[6]-base[6]==3 && a[7]-base[7]==1);
        frame_at(64,64,40);
        assert(aw_chim_place_adopt(1000,at0,&pid) && pid==0+first && hinged_copies(0+first)==loaded_copies(0+first,0));
        aw_chim_place_adopt(1003,at0,&pid);     /* a miss is searched again once a chunk has loaded since, else kept */
        /* found once: the next calls search and read nothing */
        assert(frame_movers_line(a));
        for(i=0;i<5;i++)assert(aw_chim_place_adopt(1001,near,&pid) && pid==1+first);
        assert(!aw_chim_place_adopt(1003,at0,&pid));
        assert(frame_movers_line(b) && b[4]==a[4] && b[6]==a[6]);
        if(!k){
            /* a script's Rotate x 90 (aw_move_rules.c AW_MoveScriptObjectTurn: roll -90): both copies, by the index */
            d[2]=-90;assert(ChimMovers_Turn(1+first,d,now)==2 && fabs(now[2]+90)<1e-3);
            assert(ChimMovers_Origin(1+first,now) && fabs(now[0]-124)<1e-3 && fabs(now[1]-64)<1e-3);
            frame_at(64,64,40);check_once();                           /* linked again at the grown box */
            assert(placement(1) && (placement(1)->flags&CHIM_PLACE_TURNED) && placement(1)->leaves>0);
            assert(!door_solid(124,40) && door_solid(124,80) && door_solid(124,90) && !door_solid(124,100));
            /* every frame's turn of a swinging sign: a look in the index, never the index made again */
            assert(frame_movers_line(a));
            d[2]=0;for(i=0;i<5;i++)assert(ChimMovers_Turn(1+first,d,now)==2);
            assert(frame_movers_line(b) && b[1]==a[1] && b[2]==a[2]+5 && b[3]==a[3]);
            /* taken out (a take or a Disable): not solid; back: solid at its turned pose */
            assert(ChimChunks_GonePid(1+first,1));frame_at(64,64,40);check_once();
            assert(!door_solid(124,80));
            d[2]=0;assert(ChimMovers_Turn(1+first,d,now)==2);frame_at(64,64,40);check_once();
            assert(!door_solid(124,80));                               /* the turn keeps it out */
            assert(ChimChunks_GonePid(1+first,0));frame_at(64,64,40);check_once();
            assert(door_solid(124,80) && !door_solid(124,40));
            /* turned back (Rotate x -90, then SetAtStart's own turn): at its placed pose again */
            d[2]=90;assert(ChimMovers_Turn(1+first,d,now)==2 && fabs(now[2])<1e-3);
            frame_at(64,64,40);check_once();
            assert(door_solid(124,40) && door_solid(124,100) && !door_solid(124,110));
            console_used=0;console[0]=0;console_capture=1;ChimRoom_Report();console_capture=0;
            assert(strstr(console,"copies indexed now (every one)"));
        }
        end_map();
        assert(!ChimRoom_Active() && !aw_chim_place_adopt(1001,near,&pid));   /* no frame, no room */
    }
    printf("framescenery ok%c",10);
}

/* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76: the loaded frame's own placement of a reference (aw_inspect.h
 * aw_chim_place_find, chim_room.c ChimPlace_Find), for dbg goto ref and dbg tp id ref when the id table has no row of it
 * (a static: the table leaves statics out). The sight world, the player at 64 64: placement 5 (reference 1005, model 2,
 * a box x and y -20..20, z 0..40, at -330 -330) in a chunk not loaded, read from its sector, its point and drawn box in
 * the session's units; asked again, kept (nothing read); the solid sprite tree's collision (placement 6, reference 1006,
 * model 3 at 180 150), a static, by its index name; placement 1 (reference 1001, model 1 under a flora name, at 124 64),
 * once though a reach copy of it is in the chunk east; a reference nothing places is none, every chunk that owns records
 * looked through; a new map searches again; no map, nothing. Before, the id table was the only place looked in. */
static void placefind(void){
    aw_chim_found_t f;int i,k,owned,far;unsigned first;
    for(k=0;k<2;k++){
        reset_engine();Chim_Init();
        begin_map(frame_map);frame_at(64,64,40);check_once();
        first=chim_frame.first_pid;
        for(owned=0,i=0;i<chim_frame.count;i++)if(chim_frame.entries[i].disk.owned>0)owned++;
        far=entry_at(-330,-330);
        assert(far>=0 && chim_frame.entries[far].state!=CHIM_STATE_ACTIVE && owned>1);   /* not loaded */
        assert(aw_chim_place_find);
        assert(!aw_chim_place_find(4242,&f) && f.searched && !f.room && !f.kept && f.chunks==owned && f.reads>=2*owned);
        /* a new map (k 1) reads again: the kept placement was the last map's */
        assert(aw_chim_place_find(1005,&f) && !f.room && !f.kept && f.reads>0 && f.pid==5+first && f.ref==1005);
        assert(f.model==2 && fabs(f.origin[0]+330)<1e-3 && fabs(f.origin[1]+330)<1e-3 && fabs(f.origin[2])<1e-3);
        printf("placefind: reference 1005: placement %u, model %u \"%s\", %ld chunks, %ld reads, box %.0f %.0f %.0f to %.0f %.0f %.0f\n",
               f.pid,f.model,f.name,f.chunks,f.reads,f.mins[0],f.mins[1],f.mins[2],f.maxs[0],f.maxs[1],f.maxs[2]);
        assert(f.mins[0]<=-350 && f.mins[0]>=-352 && f.maxs[0]>=-310 && f.maxs[0]<=-308);
        assert(f.mins[1]<=-350 && f.maxs[1]>=-310 && f.mins[2]<=0 && f.maxs[2]>=40);
        assert(chim_frame.entries[far].state!=CHIM_STATE_ACTIVE);   /* read, not loaded */
        assert(aw_chim_place_find(1005,&f) && f.kept && !f.reads && !f.chunks && f.pid==5+first &&
               fabs(f.origin[0]+330)<1e-3 && f.mins[0]<=-350);
        assert(aw_chim_place_find(1006,&f) && f.pid==6+first && f.model==3 && !strcmp(f.name,"f/flora_tree_ac_01@s1#collision_only"));
        assert(fabs(f.origin[0]-180)<1e-3 && fabs(f.origin[1]-150)<1e-3);
        assert(aw_chim_place_find(1001,&f) && f.pid==1+first && f.model==1 && !strcmp(f.name,"f/flora_bc_shelf_01@s1"));
        assert(fabs(f.origin[0]-124)<1e-3 && fabs(f.origin[1]-64)<1e-3);
        console_used=0;console[0]=0;console_capture=1;ChimRoom_Report();console_capture=0;
        assert(strstr(console,"frame reference searches (dbg goto ref, dbg tp id ref): "));
        end_map();
        assert(!aw_chim_place_find(1005,&f) && !f.searched);   /* no frame, no room */
    }
    printf("placefind ok%c",10);
}

/* The same in the loaded room (its resident record, no read): the plain box 1004 (model 0, x and y -16..16, z 0..64, at
 * 40 -100, placement 3); Tribunal's 1003 (its record holding the merged master's number, 2^22 + 1003) by its stable id
 * and by that number, never by the base game's 1003; the door 1001 (model 1); a reference nothing places is none. */
static void roomfind(void){
    aw_chim_found_t f;
    reset_engine();Chim_Init();
    begin_map(room_map);assert(ChimRoom_Active());frame_at(64,64,40);
    assert(aw_chim_place_find(1004,&f) && f.room && f.searched && !f.reads && f.pid==3 && f.model==0);
    assert(fabs(f.origin[0]-40)<1e-3 && fabs(f.origin[1]+100)<1e-3 && f.mins[0]<=24 && f.maxs[0]>=56 && f.maxs[2]>=64);
    assert(aw_chim_place_find((1u<<20)|1003,&f) && f.pid==2 && f.ref==((1u<<22)|1003));
    assert(fabs(f.origin[0]+100)<1e-3 && fabs(f.origin[1]-60)<1e-3);
    assert(aw_chim_place_find((1u<<22)|1003,&f) && f.pid==2);
    assert(!aw_chim_place_find(1003,&f) && f.room && f.searched);
    assert(!aw_chim_place_find(4242,&f) && f.room);
    assert(aw_chim_place_find(1001,&f) && f.pid==0 && f.model==1 && fabs(f.origin[0]-124)<1e-3);
    end_map();
    assert(!ChimRoom_Active() && !aw_chim_place_find(1004,&f) && !f.searched);
    printf("roomfind ok%c",10);
}

/* WORLD-BUTTONS-62 kept (the Ghostgate's portcullis: "ex_gg_portcullis_01"->MoveWorld z 70, back with SetAtStart): a
 * door table M row's placement is taken at its chunk's load by the frames' door hook (here placement 4, reference
 * 1004, model 1 at 0 32, reaching into the chunks around its chunk's corner: a copy in each) and moves with every copy
 * and its collision through
 * the frames' index since MWSCRIPT-ROTATE-NO-ENTITY-59's outdoor half: up 70 (its top from 32 to 102), its place read,
 * back down. */
static int gate_rule(unsigned pid,unsigned ref,const float *origin,float radius,float *yaw){
    (void)pid;(void)origin;(void)radius;(void)yaw;
    return ref==1004;
}
static float top_at(float x,float y){
    vec3_t a,b,zero={0,0,0};trace_t t;
    VectorSet(a,x,y,300);VectorSet(b,x,y,10);t=chim_trace(a,zero,zero,b);
    return t.fraction<1?t.endpos[2]:-1;
}
static void framegate(void){
    float up[3]={0,0,70},down[3]={0,0,-70},at[3];unsigned first;unsigned long a[8],b[8];int n;
    reset_engine();Chim_Init();
    chim_hinged_door=gate_rule;
    begin_map(frame_map);frame_at(64,64,40);check_once();
    first=chim_frame.first_pid;
    n=loaded_copies(4+first,0);
    assert(n>=2 && hinged_copies(4+first)==n && !hinged_copies(1+first));
    assert(fabs(top_at(0,32)-32)<.1f);
    frame_movers_line(a);
    assert(ChimMovers_Shift(4+first,up,1)==n);
    frame_at(64,64,40);check_once();
    assert(fabs(top_at(0,32)-102)<.1f);
    assert(ChimMovers_Origin(4+first,at) && fabs(at[2]-70)<1e-3 && fabs(at[1]-32)<1e-3);
    assert(ChimMovers_Shift(4+first,down,1)==n);
    frame_at(64,64,40);check_once();
    assert(fabs(top_at(0,32)-32)<.1f);
    assert(frame_movers_line(b) && b[2]>=a[2]+3);     /* each a look in the index */
    end_map();
    chim_hinged_door=NULL;
    printf("framegate ok%c",10);
}

/* A CHIM room whose models do not fit the map's zone and the cache banks
 * grows (chim_world.c Chim_RoomGrow through chim_room.c ChimRoom_Begin,
 * ROOM-AKULAKHAN-HEAP-52): first a bank of the free Fast RAM (the largest
 * block less 2 MiB, whole MiB), then the rest of the Hunk past the zone
 * (chim_reserve_kib kept); both go at the next map. A room that fits takes
 * neither; with nothing to take it is refused (Host_Error). The zone is made
 * short with the loading buffer: measured from a first load, it leaves the
 * index room and the record, models and textures half their bytes short. */
static int room_load(void){
    console_used=0;console[0]=0;console_capture=1;
    begin_map(room_map);frame_at(64,64,40);
    chim_command();console_capture=0;
    return ChimRoom_Active();
}
static void roomgrow(void){
    chim_zone_stats_t s;long after,buffer_kib,reserve_kib;
    chim_fast_avail=fake_avail;chim_fast_alloc=fake_alloc;chim_fast_free=fake_free;
    /* 16 MiB Fast RAM with 4 MiB free: no cache bank; the room fits its 128 KiB zone and takes nothing */
    fake_machine(16,4,0);reset_engine();Chim_Init();memory_start();
    assert(strstr(console,"CHIM cache off"));
    set_cvar("chim_zone_kib",128);
    assert(room_load() && !strstr(console,"taken for its models"));
    assert(strstr(console,"room took 0 KiB of Fast RAM and 0 KiB of the Hunk"));
    ChimZone_Stats(&s);assert(s.banks==1 && fake_allocs==0);
    after=(long)(s.kind_bytes[CHIM_KIND_CHUNK]+s.kind_bytes[CHIM_KIND_MODEL]+s.kind_bytes[CHIM_KIND_TEXTURE]);
    assert(after>4096);
    buffer_kib=((long)s.kind_bytes[CHIM_KIND_BUFFER]+(long)s.free_bytes+after/2)/1024;
    end_map();
    /* short of room, with free Fast RAM: a 2 MiB bank, given back at the next map */
    fake_machine(16,4,0);reset_engine();Chim_Init();memory_start();
    set_cvar("chim_zone_kib",128);set_cvar("chim_buffer_kib",(float)buffer_kib);
    assert(room_load());
    assert(strstr(console,"CHIM: room doorroom: 2048 KiB of the free Fast RAM taken for its models until the next map"));
    /* the free Fast RAM before the step, and the room's line that it grew (CHIM-ROOM-HEART-CHAMBER-LOAD-50) */
    assert(strstr(console,"KiB of Fast RAM free, largest block 4096 KiB: a bank of 2048 KiB"));
    assert(strstr(console,"room took 2048 KiB of Fast RAM and 0 KiB of the Hunk") && !strstr(console,"of the Hunk taken"));
    ChimZone_Stats(&s);assert(s.banks==2 && fake_allocs==1 && s.kind_blocks[CHIM_KIND_MODEL]==2);
    end_map();
    ChimZone_Stats(&s);assert(s.banks==0 && fake_frees==1);
    /* Extra RAM off: the Hunk's rest, chim_reserve_kib kept */
    fake_machine(16,4,0);reset_engine();Chim_Init();set_cvar("aw_autoram",0);memory_start();
    set_cvar("chim_zone_kib",128);set_cvar("chim_buffer_kib",(float)buffer_kib);
    assert(room_load());
    assert(strstr(console,"KiB more of the Hunk taken for its models (chim_reserve_kib 2048 kept)"));
    assert(!strstr(console,"of the free Fast RAM taken") && fake_allocs==0);
    ChimZone_Stats(&s);assert(s.banks==2 && s.kind_blocks[CHIM_KIND_MODEL]==2);
    /* the Hunk keeps chim_reserve_kib, CHIM_ROOM_REST_KIB (what the map loads after the zone) and CHIM_ROOM_PLAY_KIB
     * (the temporary blocks of play: AKULAKHAN-CHAMBER-32MB-STALL-53, where the take that kept only the first two
     * left the chamber's end fight 221,312 bytes under the 2 MiB line) */
    assert(HEAP_BYTES-(low+high)>=(2048+1553+256)*1024 && HEAP_BYTES-(low+high)<(2048+1553+256)*1024+CHIM_ROOM_HUNK_LEAST);
    assert(strstr(console,"the Hunk keeps 1553 KiB for what the map loads after the zone and 256 KiB for its play"));
    assert(!strstr(console,"kept for its play taken for its models too"));
    end_map();
    ChimZone_Stats(&s);assert(s.banks==0);
    /* the Hunk's rest under 64 KiB once the play's share is kept: the third step takes that share as well, the room
     * loads as it did before v0.0.75 and the console says the gap can pass under chim_reserve_kib in play */
    fake_machine(16,4,0);reset_engine();Chim_Init();set_cvar("aw_autoram",0);memory_start();
    set_cvar("chim_zone_kib",128);set_cvar("chim_buffer_kib",(float)buffer_kib);
    reserve_kib=(HEAP_BYTES-(long)(low+high)-64-(128+32+1553+256)*1024)/1024;
    set_cvar("chim_reserve_kib",(float)reserve_kib);
    assert(room_load());
    assert(!strstr(console,"KiB more of the Hunk taken for its models"));
    assert(strstr(console,"KiB of the Hunk kept for its play taken for its models too: the Hunk gap can pass under "
                          "chim_reserve_kib"));
    ChimZone_Stats(&s);assert(s.banks==2 && s.kind_blocks[CHIM_KIND_MODEL]==2);
    assert(HEAP_BYTES-(low+high)>=(reserve_kib+1553)*1024 && HEAP_BYTES-(low+high)<(reserve_kib+1553)*1024+CHIM_ROOM_HUNK_LEAST);
    end_map();
    ChimZone_Stats(&s);assert(s.banks==0);
    /* nothing to take (Extra RAM off, the Hunk's rest under 64 KiB past a 128 KiB zone with nothing kept for play):
     * refused */
    fake_machine(16,4,0);reset_engine();Chim_Init();set_cvar("aw_autoram",0);memory_start();
    set_cvar("chim_zone_kib",128);set_cvar("chim_buffer_kib",(float)buffer_kib);
    reserve_kib=(HEAP_BYTES-(long)(low+high)-64-(128+32+1553)*1024)/1024;
    set_cvar("chim_reserve_kib",(float)reserve_kib);
    expect_host_error=1;host_error_text[0]=0;console_used=0;console[0]=0;console_capture=1;
    if(!setjmp(host_error_jump)){begin_map(room_map);assert(!"the room was not refused");}
    expect_host_error=0;console_capture=0;
    assert(!ChimRoom_Active() && strstr(host_error_text,"its room record or models cannot be loaded"));
    assert(strstr(console,"CHIM: room doorroom: ") && !strstr(console,"taken for its models"));
    end_map();
    set_cvar("aw_autoram",1);set_cvar("chim_reserve_kib",2048);
    chim_fast_avail=NULL;chim_fast_alloc=NULL;chim_fast_free=NULL;
    printf("roomgrow ok%c",10);
}

/* World format 0.8 (EXPERIMENTAL, tests/test_chim_engine_native.py writes it
 * with placed.txt): every record's three angles reach the entity, the
 * catalogue holds the matrix ChimPlaced_AnglesMatrix makes of them, every
 * model's piece table is converted and usable, and a box dropped onto the
 * tilted placements stops where the exact expansion of the turned pieces
 * says (the expected heights come from the test). */
static void placed_world(void){
    vec3_t mins={-7.32f,-7.12f,-16.625f},maxs={7.32f,7.12f,16.625f},a,b;trace_t t;FILE *f;
    unsigned pid;float ang[3],x,y,top,bottom;int n=0,k,i,j;
    reset_engine();Chim_Init();
    begin_map(frame_map);frame_at(64,64,40);check_once();
    assert(chim_world.minor==8 || chim_world.minor==9);	/* 0.9: the same with reach references */
    f=fopen("placed.txt","r");assert(f);
    while(fscanf(f,"angles %u %f %f %f\n",&pid,&ang[0],&ang[1],&ang[2])==4){
        chim_place_t *p=placement(pid);float m[3][3],*rot=NULL;
        if(!p){assert(pid!=0 && pid!=3);continue;}		/* outside the active ring */
        assert(p->ent.angles[PITCH]==ang[0] && p->ent.angles[YAW]==ang[1] && p->ent.angles[ROLL]==ang[2]);
        for(i=0;i<chim_frame.count;i++){
            chim_chunk_t *c=chim_frame.entries[i].chunk.data;
            if(chim_frame.entries[i].state!=CHIM_STATE_ACTIVE)continue;
            assert(c->rot);
            if(p>=c->places && p<c->places+c->records)rot=c->rot+9*(p-c->places);
        }
        assert(rot);ChimPlaced_AnglesMatrix(ang,m);
        for(i=0;i<3;i++)for(j=0;j<3;j++)assert(rot[3*i+j]==m[i][j]);
        assert(((chim_model_t *)p->ent.model)->pieces==1);
        n++;
    }
    assert(n>0);
    for(k=0;fscanf(f,"drop %f %f %f %f\n",&x,&y,&top,&bottom)==4;k++){
        VectorSet(a,x,y,top);VectorSet(b,x,y,bottom);t=chim_trace(a,mins,maxs,b);
        printf("drop %d %.4f %.4f %d %.5f\n",k,t.endpos[2],t.fraction,t.startsolid,t.plane.normal[2]);
    }
    fclose(f);
    assert(chim_placed_stats.table_traces>0 && !chim_placed_stats.table_full);
    end_map();
    printf("placed ok%c",10);
}

/* World format 0.9 (EXPERIMENTAL, tests/test_chim_engine_native.py writes
 * the same placements as 0.8 with reach references): every loaded chunk's
 * catalogue, one line per run-time placement, at three player positions; the
 * test compares the lines of the 0.8 and the 0.9 world. */
static void catalogue_dump(void){
    static const float at[3][2]={{64,64},{-200,150},{300,-260}};int k,i,j,m;
    if(getenv("CHIM_REACH_RESIDENT"))chim_reach_resident=atoi(getenv("CHIM_REACH_RESIDENT"));
    reset_engine();Chim_Init();
    begin_map(frame_map);
    for(k=0;k<3;k++){
        frame_at(at[k][0],at[k][1],40);check_once();
        printf("cat pos %d minor %d active %d loaded %d%c",k,chim_world.minor,chim_frame.active,chim_frame.loaded,10);
        for(i=0;i<chim_frame.count;i++){
            chim_entry_t *e=&chim_frame.entries[i];chim_chunk_t *c=e->chunk.data;
            if(e->state!=CHIM_STATE_ACTIVE && e->state!=CHIM_STATE_LOADED)continue;
            printf("cat chunk %d records %d owned %d models %d%c",i,c->records,c->owned,c->models,10);
            for(j=0;j<c->records;j++){
                chim_place_t *p=&c->places[j];
                printf("cat %d %d pid %u model %u owner %d flags %d o %.6g %.6g %.6g a %.6g %.6g %.6g b %.6g %.6g %.6g %.6g %.6g %.6g",
                    i,j,p->pid,p->model,p->owner,p->flags,p->ent.origin[0],p->ent.origin[1],p->ent.origin[2],
                    p->ent.angles[0],p->ent.angles[1],p->ent.angles[2],p->mins[0],p->mins[1],p->mins[2],
                    p->maxs[0],p->maxs[1],p->maxs[2]);
                if(c->rot)for(m=0;m<9;m++)printf(" %.8g",c->rot[9*j+m]);
                printf("%c",10);
            }
        }
        /* dbg hud pin: every linked placement picked by a ray down onto its
         * origin; the record is re-read from disk (0.9: through the owner chunk
         * when the linked entry is a reach reference) */
        for(i=0;i<chim_frame.count;i++){
            chim_entry_t *e=&chim_frame.entries[i];chim_chunk_t *c=e->chunk.data;
            if(e->state!=CHIM_STATE_ACTIVE)continue;
            for(j=0;j<c->records;j++){
                chim_place_t *p=&c->places[j];aw_chim_pick_t out;vec3_t a,b;
                if(!p->linked)continue;
                VectorSet(a,p->ent.origin[0],p->ent.origin[1],p->maxs[2]+50);
                VectorSet(b,p->ent.origin[0],p->ent.origin[1],p->mins[2]-50);
                memset(&out,0,sizeof(out));
                if(ChimChunks_Pick(a,b,&out))
                    printf("pick %u reach %d hit %u ref %u cell %d %d%c",p->pid,j>=c->owned,out.pid,out.ref,out.cell_x,out.cell_y,10);
            }
        }
    }
    printf("reach resident %lu read %lu runs %lu%c",chim_reach_stats.resident,chim_reach_stats.read,chim_reach_stats.span_reads,10);
    end_map();
    printf("catalogue ok%c",10);
}

/* "_chim_edge" "closed" (M3): at the frame's bounds the player hears the
 * area beyond is unavailable, at most every 3 s; inside, in noclip, or with
 * an open edge, nothing is said. */
static const char *closed_map="{\n\"classname\" \"worldspawn\"\n\"_chim_frame\" \"0 0\"\n\"_chim_edge\" \"closed\"\n}\n";
static void edge(void){
    static client_t client;edict_t *player=&edicts[1];vec3_t at;int k;
    for(k=0;k<2;k++){
        reset_engine();Chim_Init();
        begin_map(k?frame_map:closed_map);
        memset(player,0,sizeof(*player));player->v.movetype=MOVETYPE_WALK;
        client.edict=player;svs.clients=&client;svs.maxclients=1;
        frame_at(0,0,40);subtitles=0;subtitle[0]=0;
        VectorSet(at,0,0,40);aw_chim_player(at);assert(!subtitles);
        VectorSet(at,chim_frame.frame.low[0]+8,0,40);
        assert(Chim_EdgeReached(at)==!k);
        aw_chim_player(at);
        if(!k){
            assert(subtitles==1 && !strcmp(subtitle,"Area unavailable"));
            aw_chim_player(at);assert(subtitles==1);		/* not again within 3 s */
            player->v.movetype=MOVETYPE_NOCLIP;fake_clock+=10;aw_chim_player(at);assert(subtitles==1);
            player->v.movetype=MOVETYPE_WALK;aw_chim_player(at);assert(subtitles==2);
            console_used=0;console[0]=0;console_capture=1;chim_command();console_capture=0;
            assert(strstr(console,"frame edge: closed"));
        }else assert(!subtitles);
        svs.clients=NULL;svs.maxclients=0;
        end_map();
    }
    printf("edge ok%c",10);
}

/* The whole-map Hunk rule (CHIM-ZONE-RESERVE-EARLY-33): the zone leaves room
 * for what the frame map says it loads after the zone; after loading, a map
 * that used more is said, and its next load leaves room for what it used. */
static const char *rest_map="{\n\"classname\" \"worldspawn\"\n\"_chim_frame\" \"0 0\"\n\"_chim_hunk_rest\" \"3145728\"\n}\n";
static int zone_of(void){int stated,used,measured;return Chim_HunkRest(&stated,&used,&measured);}
static void rest(void){
    int plain,stated_zone,again,stated,used,measured;vec3_t at;
    /* A zone of 15 MiB asked: what the 16 MiB Hunk has, less the reserve. */
    reset_engine();Chim_Init();set_cvar("chim_zone_kib",15*1024);
    begin_map(frame_map);plain=zone_of();end_map();
    /* Stated: 3 MiB loaded after the zone: the zone is 3 MiB smaller. */
    reset_engine();Chim_Init();
    console_used=0;console[0]=0;console_capture=1;begin_map(rest_map);console_capture=0;
    stated_zone=zone_of();
    assert(plain-stated_zone==3145728 && strstr(console,"stated by the frame map"));
    /* The map loads 4 MiB instead (more than stated): said after loading,
     * and its next load in the session leaves room for 4 MiB. */
    Hunk_AllocName(4*1024*1024,"actors");
    console_used=0;console[0]=0;console_capture=1;
    VectorSet(at,64,64,40);aw_chim_spawn(at);console_capture=0;
    assert(strstr(console,"under chim_reserve_kib") && strstr(console,"used on its next load"));
    Chim_HunkRest(&stated,&used,&measured);
    assert(stated==3145728 && measured>=4*1024*1024);
    console_used=0;console[0]=0;console_capture=1;chim_command();console_capture=0;
    assert(strstr(console,"Hunk: zone") && strstr(console,"stated 3072 KiB"));
    end_map();
    reset_engine();Chim_Init();
    console_used=0;console[0]=0;console_capture=1;begin_map(rest_map);console_capture=0;
    again=zone_of();
    assert(strstr(console,"measured on its last load") && stated_zone-again>=1024*1024-16);
    /* Now the gap holds after loading the same: nothing is said. */
    Hunk_AllocName(4*1024*1024,"actors");
    console_used=0;console[0]=0;console_capture=1;aw_chim_spawn(at);console_capture=0;
    assert(!strstr(console,"under chim_reserve_kib"));
    assert(host_parms.memsize-(low+high)>=(int)(2048*1024));
    end_map();
    /* A lighter load (3.5 MiB) does not let the zone grow back: the most the
     * map has used is kept, so the next 4 MiB load still keeps the gap. */
    reset_engine();Chim_Init();begin_map(rest_map);
    assert(zone_of()==again);
    Hunk_AllocName(7*512*1024,"actors");aw_chim_spawn(at);end_map();
    reset_engine();Chim_Init();begin_map(rest_map);
    assert(zone_of()==again);
    Hunk_AllocName(4*1024*1024,"actors");
    console_used=0;console[0]=0;console_capture=1;aw_chim_spawn(at);console_capture=0;
    assert(!strstr(console,"under chim_reserve_kib"));
    end_map();
    /* A frame map that states no figure keeps its full zone by default
     * (chim_rest_measured 1): the gap is said, not learnt; 2 learns it. */
    {
        int full,learnt;
        reset_engine();Chim_Init();set_cvar("chim_zone_kib",10*1024);
        begin_map(frame_map);full=zone_of();
        Hunk_AllocName(4*1024*1024,"actors");
        console_used=0;console[0]=0;console_capture=1;aw_chim_spawn(at);console_capture=0;
        assert(strstr(console,"under chim_reserve_kib") && strstr(console,"states no figure"));
        end_map();
        reset_engine();Chim_Init();begin_map(frame_map);assert(zone_of()==full);end_map();
        set_cvar("chim_rest_measured",2);
        reset_engine();Chim_Init();begin_map(frame_map);learnt=zone_of();
        {int st,us,me;Chim_HunkRest(&st,&us,&me);assert(learnt<full && st==0 && us==me && me>=4*1024*1024);}
        end_map();
        set_cvar("chim_rest_measured",1);
    }
    set_cvar("chim_zone_kib",6864);
    printf("rest: zone %d, stated %d, after the measured load %d%c",plain,stated_zone,again,10);
    printf("rest ok%c",10);
}

/* Streamed statics (chim_statics.c): a frame map's tagged aw_static and
 * aw_flora are taken by their chunk instead of spawned, their sprite decoded
 * once into the zone, placed and linked while the chunk is active. */
static void write_sprite(const char *path,int w,int h){
    FILE *f;int head[9],frame[5],i;float radius=12,beam=0;
    mkdir("progs",0755);f=fopen(path,"wb");assert(f);
    memcpy(&head[0],"IDSP",4);head[1]=SPRITE_VERSION;head[2]=SPR_VP_PARALLEL_UPRIGHT;memcpy(&head[3],&radius,4);
    head[4]=w;head[5]=h;head[6]=1;memcpy(&head[7],&beam,4);head[8]=ST_SYNC;
    fwrite(head,4,9,f);
    frame[0]=SPR_SINGLE;frame[1]=-w/2;frame[2]=h;frame[3]=w;frame[4]=h;fwrite(frame,4,5,f);
    for(i=0;i<w*h;i++)fputc(i&255,f);
    fclose(f);
}
static char statics_map[2048];
static int capture(const char *text){
    char buffer[512],*data=buffer,*before;int taken;
    strncpy(buffer,text,sizeof(buffer)-1);buffer[sizeof(buffer)-1]=0;
    data=COM_Parse(data);assert(com_token[0]=='{');
    before=data;taken=aw_chim_entity(&data);
    if(!taken)assert(data==before);            /* left for ED_ParseEdict, unmoved */
    else assert(!COM_Parse(data));             /* past its closing brace */
    return taken;
}
static void statics(void){
    char text[512];int near,far,sc,sl,se,sm,sb,i,k,t;vec3_t at;
    entity_t *flora_near,*flora_far,*lamp;void *block;
    write_sprite("progs/f.spr",8,16);
    reset_engine();Chim_Init();
    assert(aw_chim_entity);
    sprintf(statics_map,"{\n\"classname\" \"worldspawn\"\n\"_chim_frame\" \"0 0\"\n\"_chim_streamed_statics\" \"5\"\n\"_chim_hunk_rest\" \"1000\"\n}\n");
    begin_map(statics_map);
    near=entry_at(40,40);far=entry_at(-330,-330);assert(near>=0 && far>=0 && near!=far);
    /* Two flora sharing one sprite in two chunks, a lamp (aw_static: scale 1
     * whatever aw_scale says), a static whose model is missing. */
    sprintf(text,"{\n\"classname\" \"aw_flora\"\n\"model\" \"progs/f.spr\"\n\"origin\" \"40 40 0\"\n\"aw_scale\" \"2\"\n\"_chim_chunk\" \"%d\"\n\"_chim_box\" \"16 16 -24 64 64 24\"\n}\n",near);
    assert(capture(text));
    sprintf(text,"{\n\"classname\" \"aw_flora\"\n\"model\" \"progs/f.spr\"\n\"origin\" \"-330 -330 0\"\n\"angles\" \"0 30 0\"\n\"aw_scale\" \"1\"\n\"_chim_chunk\" \"%d\"\n\"_chim_box\" \"-342 -342 -12 -318 -318 12\"\n}\n",far);
    assert(capture(text));
    sprintf(text,"{\n\"classname\" \"aw_static\"\n\"model\" \"progs/f.spr\"\n\"origin\" \"100 40 0\"\n\"aw_scale\" \"3\"\n\"frame\" \"0\"\n\"_chim_chunk\" \"%d\"\n\"_chim_box\" \"88 28 -12 112 52 12\"\n}\n",entry_at(100,40));
    assert(capture(text));
    sprintf(text,"{\n\"classname\" \"aw_static\"\n\"model\" \"progs/missing.mdl\"\n\"origin\" \"60 90 0\"\n\"_chim_chunk\" \"%d\"\n\"_chim_box\" \"56 86 -4 64 94 4\"\n}\n",entry_at(60,90));
    assert(capture(text));
    /* Untagged: spawned as usual. Tagged but not a plain makestatic class: refused. */
    assert(!capture("{\n\"classname\" \"aw_flora\"\n\"model\" \"progs/f.spr\"\n\"origin\" \"1 2 3\"\n\"aw_scale\" \"1\"\n}\n"));
    assert(!capture("{\n\"classname\" \"func_wall\"\n\"model\" \"*1\"\n\"origin\" \"0 0 0\"\n\"_chim_chunk\" \"0\"\n\"_chim_box\" \"0 0 0 1 1 1\"\n}\n"));
    assert(ChimStatics_Count()==4);
    flora_near=ChimStatics_Entity(0);flora_far=ChimStatics_Entity(1);lamp=ChimStatics_Entity(2);
    /* The ring around (64,64): the near flora and the lamp are placed and
     * linked; the far chunk is not active; one sprite block for both. */
    frame_at(64,64,40);
    for(t=0;t<20 && ChimStatics_Missing(near);t++)frame_at(64,64,40);
    check_once();
    ChimStatics_Counts(&sc,&sl,&se,&sm,&sb);
    assert(sc==4 && sl==2 && sm==2 && sb>8*16);
    assert(flora_near->model && flora_near->model->type==mod_sprite && flora_near->aw_sprite_scale==2 && flora_near->efrag);
    assert(lamp->model==flora_near->model && lamp->aw_sprite_scale==1 && lamp->efrag);
    assert(!flora_far->model && !flora_far->efrag);
    assert(!ChimStatics_Entity(3)->model);
    block=flora_near->model;assert(ChimZone_Locks(block)==1);
    {chim_zone_stats_t s;ChimZone_Stats(&s);assert(s.kind_blocks[CHIM_KIND_STATIC]==2);}   /* the list and one sprite */
    efrags_in_world(flora_near);efrags_in_world(lamp);
    assert(leaf_holds(leaf_at(40,40,10),flora_near));
    /* Walk to the far corner: the near chunks go, the far one comes; the
     * same block, still locked once (now by the far flora). */
    for(k=0;k<6;k++)for(i=0;i<8;i++)frame_at(64-k*80.0f,64-k*80.0f,40);
    for(t=0;t<40 && !flora_far->model;t++)frame_at(-330,-330,40);
    check_once();
    assert(flora_far->model==block && flora_far->efrag && flora_far->aw_sprite_scale==1);
    assert(!flora_near->model && !flora_near->efrag && !lamp->model);
    assert(ChimZone_Locks(block)==1);
    console_used=0;console[0]=0;console_capture=1;chim_command();console_capture=0;
    assert(strstr(console,"streamed statics: 4 of 5 stated") && strstr(console,"1 bad"));
    /* Out of every chunk's ring: the sprite stays as unlocked cache. */
    VectorSet(at,64,64,40);
    end_map();
    {chim_zone_stats_t s;ChimZone_Stats(&s);assert(s.kind_blocks[CHIM_KIND_STATIC]==0);}
    printf("statics: %d streamed, %d linked, %d models, %d sprite bytes%c",sc,sl,sm,sb,10);
    printf("statics ok%c",10);
    (void)at;
}


/* ---------------------------------------------------------------- type 1 crossings (the window) */

/* A world of region frames (tests/chim_fixture.py write_region_world: cells
 * 0..2 x 0..1, one cell of 2,048 units each, a 896-unit terrain margin, 15 x 15
 * chunks of 256). "chim crossing 1": the frames around the player are one
 * window in one frame world at the fixed origin of the frame the map started
 * on (0 0); walking from frame to frame never changes the map. */
static int cell_map(int cx,int cy,char *name,int size){snprintf(name,size,"w_%d_%d",cx,cy);return 1;}
static const char *window_map="{\n\"classname\" \"worldspawn\"\n\"_chim_frame\" \"0 0\"\n\"_chim_streamed_statics\" \"1\"\n}\n";
/* The fixture's ground: the chunk at global lattice (gx, gy) stands at ((3 gx + 5 gy) mod 4) x 8, the same
 * in every frame holding it; session coordinates of frame 0 0 give gx = floor((x + 1920) / 256). */
static float window_ground(float x,float y){
    int gx=(int)floor((x+1920)/256),gy=(int)floor((y+1920)/256);
    return (float)((((gx*3+gy*5)%4)+4)%4*8);
}
static int window_slot(int cx,int cy){
    int s;for(s=0;s<CHIM_WINDOW_SLOTS;s++)if(chim_frame.slot[s].used && !chim_frame.slot[s].leaving && chim_frame.slot[s].cx==cx && chim_frame.slot[s].cy==cy)return s;
    return -1;
}
/* Each place of the frame world grafted once; each placement drawn once (by
 * pid), never a frame's copy of its east neighbour's object ("apron", id
 * first + 4) while that neighbour is in the window; the efrags in the world's
 * leaves are exactly the linked placements' and statics'. Returns the linked count. */
static int window_once(void){
    static unsigned char seen[1024];static float place[CHIM_MAX_CHUNKS][2];
    int i,j,k,n=0,linked=0,leaves=0,cn,ce,co,cm,sc,sl,se,sm,sb;
    memset(seen,0,sizeof seen);
    for(i=0;i<chim_frame.count;i++){
        chim_entry_t *e=&chim_frame.entries[i];chim_chunk_t *c=e->chunk.data;
        if(e->grafted){
            assert(e->state==CHIM_STATE_ACTIVE && e->shadow<0 && chim_frame.slot[e->slot].used);
            for(k=0;k<n;k++)assert(place[k][0]!=e->low[0] || place[k][1]!=e->low[1]);
            place[n][0]=e->low[0];place[n][1]=e->low[1];n++;
        }
        if(e->state!=CHIM_STATE_ACTIVE)continue;
        assert(chim_frame.slot[e->slot].used && !chim_frame.slot[e->slot].leaving);
        for(j=0;j<c->records;j++){
            chim_place_t *p=&c->places[j];
            if(!p->linked){assert(!p->ent.efrag);continue;}
            assert(p->pid<1024 && !seen[p->pid]);seen[p->pid]=1;linked++;leaves+=p->leaves;
            assert(p->ent.model);
        }
    }
    for(k=0;k<CHIM_WINDOW_SLOTS;k++){
        const chim_slot_t *w=&chim_frame.slot[k];
        if(w->used && !w->leaving && window_slot(w->cx+1,w->cy)>=0)assert(!seen[w->first_pid+4]);
    }
    ChimChunks_Counts(&cn,&ce,&co,&cm);
    assert(cn==linked && ce==leaves);
    ChimStatics_Counts(&sc,&sl,&se,&sm,&sb);
    assert(world_efrags()==leaves+se);
    free_efrags_clean();
    return linked;
}
/* Positions below are in frame 0 0's coordinates (X, Y); with a recentre ("chim crossing recentre 1")
 * the session's coordinates are those less the session's shift (wsh). */
static float wsh[2];
static void gframe(float x,float y){frame_at(x-wsh[0],y-wsh[1],100);}
/* The ground under a point is the fixture's (a chunk centre: no step under the box). */
static void window_ground_ok(float x,float y){
    vec3_t mins={-7.32f,-7.12f,-16.625f},maxs={7.32f,7.12f,16.625f},a,b;trace_t t;
    x=(float)(floor((x+1920)/256)*256-1920+128.37);y=(float)(floor((y+1920)/256)*256-1920+128.41);
    VectorSet(a,x-wsh[0],y-wsh[1],300);VectorSet(b,x-wsh[0],y-wsh[1],-200);
    t=world_trace(a,mins,maxs,b);
    if(!(t.fraction<1 && fabs(t.endpos[2]-(window_ground(x,y)+16.625f))<0.1)){
        fprintf(stderr,"ground at %g %g (shift %g %g): fraction %g z %g, want %g\n",x,y,wsh[0],wsh[1],t.fraction,
            t.endpos[2],window_ground(x,y)+16.625f);
        abort();
    }
}
/* aw_scene.c's half of a recentre: the server's and the client's positions (here the test's edicts, the view
 * entity and the static entity), then CHIM's own. */
static void window_recentre(int cx,int cy){
    float d[3];int i,k;
    d[0]=(float)(cx*2048)-wsh[0];d[1]=(float)(cy*2048)-wsh[1];d[2]=0;
    assert(aw_chim_recentre(cx,cy,d,0));
    for(i=1;i<sv.num_edicts;i++)for(k=0;k<2;k++){edicts[i].v.origin[k]-=d[k];}
    for(k=0;k<2;k++)cl_entities[1].origin[k]-=d[k];
    for(i=0;i<cl.num_statics;i++)for(k=0;k<2;k++)cl_static_entities[i].origin[k]-=d[k];
    assert(aw_chim_recentre(cx,cy,d,1));
    wsh[0]+=d[0];wsh[1]+=d[1];
    for(i=2;i<5;i++)edict_leaf_ok(&edicts[i]);
}
static void window_walk(float x0,float y0,float x1,float y1,int steps,int *crossings,int *last_cx,int *last_cy){
    int k,cx,cy,how;float x,y;vec3_t o;
    for(k=0;k<=steps;k++){
        x=x0+(x1-x0)*k/steps;y=y0+(y1-y0)*k/steps;
        gframe(x,y);
        window_once();
        window_ground_ok(x,y);
        VectorSet(o,x-wsh[0],y-wsh[1],100);
        /* Past a border (aw_scene.c asks when the player is 64 units into the next cell): the window holds it. */
        cx=(int)floor((x+1024)/2048);cy=(int)floor((y+1024)/2048);
        if(cx!=*last_cx || cy!=*last_cy){
            how=aw_chim_cross(o,&cx,&cy);
            assert(how && cx==(int)floor((x+1024)/2048) && cy==(int)floor((y+1024)/2048));
            (*crossings)++;*last_cx=cx;*last_cy=cy;
            if(how==2){
                window_recentre(cx,cy);
                window_once();window_ground_ok(x,y);
            }
        }
    }
}
static void window_lock_line(void *data,unsigned id){
    if(ChimZone_Locks(data))printf("locked block id %u locks %d size %d\n",id,ChimZone_Locks(data),ChimZone_Size(data));
}
static void window_slots_are(const int cells[4][2]){
    int k;for(k=0;k<4;k++)assert(window_slot(cells[k][0],cells[k][1])>=0);
}
/* A town frame (its cell has no region map, as AW_CellMap answers for a town's cell) never starts a window, even
 * with "chim crossing 1" and a layout that fits: its crossings stay level changes (type 0)
 * (CHIM-ACTORS-TOWN-RETURN-EMPTY-47). */
static int town_cell_map(int cx,int cy,char *name,int size){
    if(cx==0 && cy==0)return 0;
    snprintf(name,size,"w_%d_%d",cx,cy);return 1;
}
extern void (*chim_actors_tick)(void);
static int town_actor_ticks;
static void town_actors_tick(void){town_actor_ticks++;}
static void window_town_scenario(void){
    write_sprite("progs/f.spr",8,16);
    reset_engine();Chim_Init();chim_cell_map=town_cell_map;
    /* type 0 as asked by default: the actors' tick does not run without a window */
    chim_actors_tick=town_actors_tick;
    begin_map(window_map);gframe(500,500);
    assert(Chim_Active() && !chim_frame.window && town_actor_ticks==0);
    end_map();
    cmd_argc=3;cmd_args[0]="chim";cmd_args[1]="crossing";cmd_args[2]="1";chim_command();cmd_argc=0;
    begin_map(window_map);gframe(500,500);
    assert(Chim_Active() && !chim_frame.window && chim_frame.count==225);
    /* type 1 asked, a town (no window): the actors' tick still runs (the change list reaches the residents) */
    assert(town_actor_ticks>0);
    chim_actors_tick=NULL;
    {vec3_t o={1100,500,100};int cx,cy;assert(!aw_chim_cross(o,&cx,&cy));}
    end_map();
    /* the same frame as a region frame (its cell has a region map): the window */
    chim_cell_map=cell_map;
    begin_map(window_map);gframe(500,500);
    assert(Chim_Active() && chim_frame.window && chim_frame.count==4*225);
    end_map();
    cmd_argc=3;cmd_args[0]="chim";cmd_args[1]="crossing";cmd_args[2]="0";chim_command();cmd_argc=0;
    printf("windowtown ok%c",10);
}
static void window_scenario(void){
    int i,k,crossings=0,lx=0,ly=0,round;
    unsigned long locked[3],used[3];
    static const int west[4][2]={{0,0},{1,0},{0,1},{1,1}},east[4][2]={{1,0},{2,0},{1,1},{2,1}};
    write_sprite("progs/f.spr",8,16);
    reset_engine();Chim_Init();chim_cell_map=cell_map;
    /* The default is type 0: the frame map runs its own frame alone. */
    begin_map(window_map);gframe(500,500);
    assert(Chim_Active() && !chim_frame.window && chim_frame.count==225);
    {vec3_t o={1100,500,100};int cx,cy;assert(!aw_chim_cross(o,&cx,&cy));}
    end_map();
    /* chim crossing 1, then the map starts again: a window. */
    console_used=0;console[0]=0;console_capture=1;
    cmd_argc=3;cmd_args[0]="chim";cmd_args[1]="crossing";cmd_args[2]="1";chim_command();cmd_argc=0;
    console_capture=0;
    assert(strstr(console,"chim crossing 1: from the next map start"));
    if(getenv("CHIM_WINDOW_RECENTRE")){
        /* The test setting: the session's origin moves at every streamed crossing. */
        cmd_argc=4;cmd_args[0]="chim";cmd_args[1]="crossing";cmd_args[2]="recentre";cmd_args[3]="1";chim_command();cmd_argc=0;
    }
    begin_map(window_map);
    assert(Chim_Active() && chim_frame.window && chim_frame.count==4*225 && chim_frame.frame.nx==23);
    gframe(500,500);
    window_slots_are(west);
    for(i=0;i<20;i++)gframe(500,500);
    window_once();window_ground_ok(500,500);
    /* The east neighbour's chunks sit at its offset; the shared ground is its own past its border. */
    {
        int s=window_slot(1,0);assert(s>=0 && chim_frame.slot[s].offset[0]==2048 && chim_frame.slot[s].offset[1]==0);
        i=ChimChunks_CellEntry(15,9);assert(i>=0 && chim_frame.entries[i].slot==s);   /* x 1,920..2,176 */
        i=ChimChunks_CellEntry(11,9);assert(i>=0 && chim_frame.entries[i].slot==s);   /* x 896..1,152: centre 1,024 in cell 1 */
        i=ChimChunks_CellEntry(10,9);assert(i>=0 && chim_frame.entries[i].slot==window_slot(0,0));
    }
    /* Statics: each joined frame's from its frame map, at its offset. */
    assert(ChimStatics_Count()==3);
    /* East across the border, on to where the window moves (2,304: the margin past cell 1's midline). */
    window_walk(500,500,2600,500,70,&crossings,&lx,&ly);
    assert(crossings==1 && lx==1 && ly==0);
    for(i=0;i<5;i++){gframe(2600,500);window_once();}
    window_slots_are(east);
    assert(window_slot(0,0)<0 && window_slot(0,1)<0 && chim_frame.leaves==2 && chim_frame.joins==6);
    assert(ChimStatics_Count()==4);
    /* Frame 1 0's flora at (2,548, 500): placed, linked in the frame world's leaves. */
    for(i=0;i<20;i++)gframe(2600,500);
    {
        int found=0,sc,sl,se,sm,sb;
        for(i=0;i<ChimStatics_Count();i++){entity_t *e=ChimStatics_Entity(i);
            if(fabs(e->origin[0]+wsh[0]-2548)<0.01 && fabs(e->origin[1]+wsh[1]-500)<0.01){found=1;assert(e->model && e->efrag);efrags_in_world(e);}}
        assert(found);ChimStatics_Counts(&sc,&sl,&se,&sm,&sb);assert(sl>=1);
    }
    /* Back and forth: the window moves each way, memory and locks come back to the same. */
    for(round=0;round<3;round++){
        chim_zone_stats_t s;
        window_walk(2600,500,500,500,70,&crossings,&lx,&ly);
        for(i=0;i<5;i++){gframe(500,500);window_once();}
        window_slots_are(west);
        window_walk(500,500,2600,500,70,&crossings,&lx,&ly);
        for(i=0;i<5;i++){gframe(2600,500);window_once();}
        window_slots_are(east);
        ChimZone_Stats(&s);locked[round]=s.locked_bytes;used[round]=s.kind_blocks[CHIM_KIND_INDEX];
        assert(ChimStatics_Count()==4);
    }
    assert(locked[1]==locked[2] && used[0]==used[1] && used[1]==used[2]);
    assert(crossings==7 && chim_frame.leaves==2+12);
    /* A corner: the diagonal through the point where four frames meet. */
    lx=1;ly=0;
    window_walk(2600,500,1700,1700,40,&crossings,&lx,&ly);
    window_walk(1700,1700,500,800,40,&crossings,&lx,&ly);
    assert(lx==0 && ly==0);
    /* The status line says it. */
    console_used=0;console[0]=0;console_capture=1;cmd_argc=1;chim_command();console_capture=0;
    assert(strstr(console,"crossing: type 1, window block 0 0"));
    assert(strstr(console,"  slot "));
    printf("window: %lu joins, %lu leaves, %d crossings, %lu recentres, zone locked %lu bytes%c",chim_frame.joins,chim_frame.leaves,
        crossings,chim_frame.recentres,locked[2],10);
    /* Every chunk deactivated: nothing in the zone is locked but the frame's own blocks. */
    if(getenv("CHIM_WINDOW_LOCKS")){
        for(i=0;i<chim_frame.count;i++){chim_entry_t *e=&chim_frame.entries[i];
            if(e->state==CHIM_STATE_ACTIVE)printf("active %d slot %d shadow %d tl %d\n",i,e->slot,e->shadow,e->terrain_locked);
            if(e->terrain.data && ChimZone_Locks(e->terrain.data))printf("terrain %d locks %d grafted %d state %d tl %d\n",i,ChimZone_Locks(e->terrain.data),e->grafted,e->state,e->terrain_locked);
            if(e->chunk.data && ChimZone_Locks(e->chunk.data))printf("chunk %d locks %d state %d\n",i,ChimZone_Locks(e->chunk.data),e->state);
        }
        R_ClearEfrags(true);ChimGraft_End();ChimChunks_End();ChimStatics_End();ChimModels_Abort();
        for(k=1;k<CHIM_KINDS;k++)ChimZone_ForEach(k,window_lock_line);
        exit(0);
    }
    end_map();
    {chim_zone_stats_t s;ChimZone_Stats(&s);assert(s.banks==0 && s.blocks==0);}
    printf("window ok%c",10);
}

/* ---------------------------------------------------------------- v0.0.35 crash paths */

/* CHIM-PACK-LRU-STREAM-35: more than CHIM_OPEN_FILES other files opened while
 * a model streams must not close the stream's file. */
static void pin(void){
    long budget;int r,row,i,steps=0,others=0;long before;chim_pack_t *held[CHIM_OPEN_FILES];
    reset_engine();Chim_Init();
    begin_map(frame_map);assert(Chim_Active());
    assert(!ChimModels_Find(2) && (long)chim_world.model[2].bytes>chim_world.buffer_bytes);
    row=chim_world.model[2].file;
    for(i=0;i<chim_world.files;i++)if(i!=row)others++;
    assert(others>CHIM_OPEN_FILES);
    budget=1<<20;r=ChimModels_Step(2,&budget);assert(r==0 && ChimModels_Busy());
    while(r==0){
        for(i=0;i<chim_world.files;i++)if(i!=row)assert(Chim_File(i));
        budget=1<<20;r=ChimModels_Step(2,&budget);steps++;
    }
    assert(r==1 && ChimModels_Find(2) && !ChimModels_Busy() && steps>1);
    /* the model's file was never closed: no reopen */
    before=opens;assert(Chim_File(row) && opens==before);
    /* every file pinned: the next open fails instead of closing a held one */
    for(i=0;i<CHIM_OPEN_FILES;i++){held[i]=Chim_File(i);assert(held[i]);held[i]->pins++;}
    assert(!Chim_File(CHIM_OPEN_FILES));
    for(i=0;i<CHIM_OPEN_FILES;i++)held[i]->pins--;
    assert(Chim_File(CHIM_OPEN_FILES));
    end_map();
    printf("pin: %d steps, %d other files opened between them%c",steps,others,10);
    printf("pin ok%c",10);
}

/* Overwrite 4 bytes of a CHIM file at [offset] (the index's file row). */
static void poke(int row,long offset,int value){
    char path[256];FILE *f;
    snprintf(path,sizeof path,"chim/%s",Chim_FilePath(row));
    f=fopen(path,"r+b");assert(f);assert(!fseek(f,offset,SEEK_SET));
    assert(fwrite(&value,1,4,f)==4);fclose(f);
}
/* The first node's plane of model m, far outside its plane lump. */
static void damage_model(int m){
    chim_pack_t *pack=Chim_File(chim_world.model[m].file);dheader_t h;
    assert(pack && Chim_PackRead(pack,chim_world.model[m].offset,&h,sizeof h));
    poke(chim_world.model[m].file,chim_world.model[m].offset+h.lumps[LUMP_NODES].fileofs,12345678);
    Chim_FilesClose();
}

static void baddata(void){
    int t,said=0;char *at;unsigned long failed;
    reset_engine();Chim_Init();
    begin_map(frame_map);assert(Chim_Active());
    damage_model(1);        /* decoded whole (fits the loading buffer) */
    damage_model(2);        /* streamed */
    /* texture 0: its second mip level starts past its pixels */
    poke(chim_world.texture[0].file,chim_world.texture[0].offset+16+8+4,1<<20);
    console_used=0;console[0]=0;console_capture=1;
    for(t=0;t<300;t++)frame_at(t<150?64:-300,t<150?64:-300,40);
    console_capture=0;
    for(at=console;(at=strstr(at,"chunk unavailable"))!=NULL;at++)said++;
    failed=chim_world.failed_loads;
    printf("baddata: %d bad-data lines, %lu failed loads%c",said,failed,10);
    assert(said>=2 && failed>=2);
    /* bad data is not read again every frame: a failed load waits */
    assert(said<=40);
    assert(!ChimModels_Find(1) && !ChimModels_Find(2) && ChimModels_Find(0));
    /* the ground stays (partial activation) */
    assert(!ground_holes(-300,-300) && active_count()>0);
    end_map();
    printf("baddata ok%c",10);
}

/* STORAGE-AUDIT-SINGLE-PARTITION-77: one bit changed in the first block of every packed sector file: failed loads that
 * wait, never the end of the map (a frame file that does not read refuses its map with a message, packed or not); mended, the next map is whole again */
static int spoil(const char *path){
    byte head[16],one;long total,step,at;FILE *f;
    f=fopen(path,"r+b");assert(f && fread(head,1,16,f)==16);
    if(memcmp(head,"SFB1",4) || !strstr(path,".ccs")){fclose(f);return 0;}
    total=(long)head[4]<<24|(long)head[5]<<16|head[6]<<8|head[7];step=(long)head[10]<<8;
    at=16+12*(1+(total-1)/step)+9;
    assert(!fseek(f,at,SEEK_SET) && fread(&one,1,1,f)==1);one^=16;
    assert(!fseek(f,at,SEEK_SET) && fwrite(&one,1,1,f)==1);fclose(f);return 1;
}
static void badpacked(void){
    static char paths[512][256];int t,said=0,whole,row,files,spoiled=0;char *at;unsigned long failed;
    reset_engine();Chim_Init();
    begin_map(frame_map);assert(Chim_Active());
    for(t=0;t<150;t++)frame_at(64,64,40);
    whole=active_count();assert(whole>0 && !aw_blockfile_count.failed && aw_blockfile_count.unpacked>0);
    files=chim_world.files;assert(files>0 && files<=512);       /* the names now: the table goes with the map */
    for(row=0;row<files;row++)snprintf(paths[row],sizeof paths[row],"chim/%s",Chim_FilePath(row));
    end_map();
    for(row=0;row<files;row++)spoiled+=spoil(paths[row]);
    assert(spoiled>0);
    reset_engine();Chim_Init();
    console_used=0;console[0]=0;console_capture=1;
    begin_map(frame_map);
    for(t=0;t<300;t++)frame_at(t<150?64:-300,t<150?64:-300,40);
    console_capture=0;
    for(at=console;(at=strstr(at,"cannot be unpacked"))!=NULL;at++)said++;
    failed=aw_blockfile_count.failed;
    printf("badpacked: %d of %d files damaged, %d lines, %lu failed reads, %d of %d chunks%c",spoiled,files,said,failed,
        active_count(),whole,10);
    /* each of the chunks near asks again every 25 ticks, as with any failed load: a few reads a frame, and few lines */
    assert(said>0 && said<=14 && failed>0 && failed<=4*300);
    end_map();
    for(row=0;row<files;row++)spoil(paths[row]);
    reset_engine();Chim_Init();
    begin_map(frame_map);assert(Chim_Active());
    for(t=0;t<150;t++)frame_at(64,64,40);
    assert(active_count()==whole && aw_blockfile_count.failed==failed);
    end_map();
    printf("badpacked ok%c",10);
}

/* CHIM-EFRAG-UNCAPPED-35 */
static void efragcap(void){
    int t,full,linked,efrags,one,most,waiting,k;unsigned long capped,novis;chim_place_t *near;
    reset_engine();Chim_Init();
    begin_map(frame_map);assert(Chim_Active());
    for(t=0;t<20;t++)frame_at(64,64,40);
    full=aw_efrags_used;assert(full>4);
    end_map();
    reset_engine();Chim_Init();
    begin_map(frame_map);assert(Chim_Active());
    chim_efrag_limit=full/2;
    for(t=0;t<40;t++){frame_at(64,64,40);assert(aw_efrags_used<=chim_efrag_limit);}
    ChimChunks_EfragCounts(&waiting,&capped,&novis);
    ChimChunks_Counts(&linked,&efrags,&one,&most);
    near=placement(0);
    printf("efragcap: limit %d of %d, %d in use, %d waiting, %lu waits%c",chim_efrag_limit,full,aw_efrags_used,waiting,capped,10);
    assert(waiting>0 && capped>0 && near && near->leaves>0);
    /* the nearest chunks keep their links: every linked placement is no farther than every waiting one */
    {
        float far_linked=0,near_waiting=1e30f;int i,j;
        for(i=0;i<chim_frame.count;i++){chim_entry_t *e=&chim_frame.entries[i];chim_chunk_t *c=e->chunk.data;
            if(e->state!=CHIM_STATE_ACTIVE)continue;
            for(j=0;j<c->records;j++){chim_place_t *p=&c->places[j];if(!p->linked)continue;
                if(p->leaves && e->distance>far_linked)far_linked=e->distance;
                if(!p->leaves && e->distance<near_waiting)near_waiting=e->distance;}}
        assert(far_linked<=near_waiting);
    }
    /* the limit back: after the calm period every placement links again */
    chim_efrag_limit=AW_EFRAG_LIMIT-CHIM_EFRAG_RESERVE;
    for(k=0;k<300;k++)frame_at(64,64,40);
    ChimChunks_EfragCounts(&waiting,&capped,&novis);
    assert(!waiting && aw_efrags_used==full);
    end_map();
    printf("efragcap ok%c",10);
}

/* CHIM-GRAFT-FAIL-NO-FLOOR-35: the frame world gets no room after the far
 * terrain loaded (the streamed statics' table, taken just before it, is
 * sized to leave too little): the map keeps the far terrain as its floor. */
#define CHIM_FARFAIL_MAX 2048
static char farfail_map[256];
static void farfail(void){
    float lowest,surface;vec3_t p;int stated;
    for(stated=CHIM_FARFAIL_MAX;stated>0;stated-=2){
        reset_engine();Chim_Init();
        set_cvar("chim_zone_kib",256);set_cvar("chim_reserve_kib",0);set_cvar("chim_pool_kib",1);
        snprintf(farfail_map,sizeof farfail_map,"{\n\"classname\" \"worldspawn\"\n\"_chim_frame\" \"0 0\"\n\"_chim_streamed_statics\" \"%d\"\n}\n",stated);
        console_used=0;console[0]=0;console_capture=1;
        begin_map(farfail_map);
        console_capture=0;
        if(Chim_FarOnly())break;
        end_map();
    }
    printf("farfail: %d statics stated leave the frame world no room%c",stated,10);
    assert(stated>0 && !Chim_Active());
    assert(strstr(console,"far terrain stays as the floor") && Chim_FarOnly() && ChimFar_Loaded());
    VectorSet(p,64,64,40);assert(aw_chim_floor && aw_chim_floor(p,&lowest,&surface));
    end_map();assert(!Chim_FarOnly() && !ChimFar_Loaded());
    printf("farfail ok%c",10);
}

/* CHIM-RED-MOUNTAIN-SOLID-SKY-43: flying high over a frame whose map closes at 2,048 (this world's bounds, as every
 * frame under the terrain ceiling). From 6,000 the eye is in an empty leaf whose PVS row sees the same leaves as on
 * the ground, the same chunks stay active (the ring is by x and y), the same placements stay linked, every face
 * lies inside its node's box (the renderer's clip invariant) and every upward ground face faces the eye, so the
 * frame's terrain and objects still draw. */
static int pvs_leaves(mleaf_t *l,unsigned long long *sum){
    byte *vis=Mod_LeafPVS(l,&world);int i,n=0;*sum=0;
    for(i=0;i<world.numleafs;i++)if(vis[i>>3]&(1<<(i&7))){n++;*sum+=leaf_key(&world.leafs[i+1])*0x100000001b3ULL;}
    return n;
}
static void flight(void){
    int ticks,i,k,n_ground,n_high,active_ground,linked_ground,faces=0,upward=0,facing=0;
    unsigned long long s_ground,s_high;mleaf_t *ground,*high;vec3_t eye={64.37f,64.61f,6000};
    reset_engine();Chim_Init();begin_map(frame_map);assert(Chim_Active() && world.maxs[2]<=2048);
    for(ticks=0;ticks<300;ticks++)frame_at(64,64,40);
    active_ground=active_count();linked_ground=check_once();
    ground=leaf_at(64.37f,64.61f,5.3f);n_ground=pvs_leaves(ground,&s_ground);
    for(ticks=0;ticks<300;ticks++)frame_at(64,64,6000);
    high=Mod_PointInLeaf(eye,&world);
    assert(high->contents==CONTENTS_EMPTY && high!=world.leafs);
    n_high=pvs_leaves(high,&s_high);
    assert(n_ground>0 && n_high==n_ground && s_high==s_ground);
    assert(active_count()==active_ground && check_once()==linked_ground);
    for(i=0;i<world.numnodes;i++){
        mnode_t *nd=&world.nodes[i];
        if(!nd->plane)continue;                       /* a free range of the incremental pool */
        for(k=0;k<nd->numsurfaces;k++){
            msurface_t *sf=&world.surfaces[nd->firstsurface+k];int e;
            faces++;
            for(e=0;e<sf->numedges;e++){
                int se=world.surfedges[sf->firstedge+e];
                float *v=world.vertexes[se>=0?world.edges[se].v[0]:world.edges[-se].v[1]].position;
                assert(v[2]>=nd->minmaxs[2]-.5f && v[2]<=nd->minmaxs[5]+.5f);
            }
            if(nd->plane->normal[2]>.5f && !(sf->flags&SURF_PLANEBACK)){
                upward++;
                if(DotProduct(eye,nd->plane->normal)-nd->plane->dist>0)facing++;
            }
        }
    }
    assert(faces>0 && upward>0 && facing==upward);
    printf("flight: eye 6000 over a 2048 frame top: leaf empty, pvs %d leaves (ground %d), active %d, linked %d, "
           "faces %d in their boxes, %d of %d upward faces facing the eye%c",n_high,n_ground,active_ground,linked_ground,
           faces,facing,upward,10);
    end_map();
    printf("flight ok%c",10);
}

int main(int argc,char **argv){
    setvbuf(stdout,NULL,_IONBF,0);
    heap=calloc(1,HEAP_BYTES);assert(heap);
    vid.colormap=(byte *)heap;
    if(argc<2)return 2;
    if(!strcmp(argv[1],"legacy"))legacy();
    else if(!strcmp(argv[1],"inactive"))inactive();
    else if(!strcmp(argv[1],"ring"))ring();
    else if(!strcmp(argv[1],"evict"))evict();
    else if(!strcmp(argv[1],"fullzone"))fullzone();
    else if(!strcmp(argv[1],"flicker"))flicker();
    else if(!strcmp(argv[1],"paths"))paths();
    else if(!strcmp(argv[1],"cache"))cache();
    else if(!strcmp(argv[1],"autoram"))autoram();
    else if(!strcmp(argv[1],"spawn"))spawn();
    else if(!strcmp(argv[1],"bigframe"))bigframe();
    else if(!strcmp(argv[1],"gone"))gone();
    else if(!strcmp(argv[1],"seam"))seam();
    else if(!strcmp(argv[1],"slots"))slots();
    else if(!strcmp(argv[1],"still"))still();
    else if(!strcmp(argv[1],"jump"))jump();
    else if(!strcmp(argv[1],"graftmodes"))graftmodes();
    else if(!strcmp(argv[1],"budget"))budget();
    else if(!strcmp(argv[1],"trim"))trim();
    else if(!strcmp(argv[1],"ahead"))ahead();
    else if(!strcmp(argv[1],"formats"))formats();
    else if(!strcmp(argv[1],"edge"))edge();
    else if(!strcmp(argv[1],"rest"))rest();
    else if(!strcmp(argv[1],"story"))story();
    else if(!strcmp(argv[1],"door"))door();
    else if(!strcmp(argv[1],"roomdoor"))roomdoor();
    else if(!strcmp(argv[1],"roomfree"))roomfree();
    else if(!strcmp(argv[1],"packopen"))packopen();
    else if(!strcmp(argv[1],"roomhandles"))roomhandles();
    else if(!strcmp(argv[1],"roomtake"))roomtake();
    else if(!strcmp(argv[1],"roomtrack"))roomtrack();
    else if(!strcmp(argv[1],"sight"))sight();
    else if(!strcmp(argv[1],"roomsight"))roomsight();
    else if(!strcmp(argv[1],"floraground"))floraground();
    else if(!strcmp(argv[1],"roomwater"))roomwater();
    else if(!strcmp(argv[1],"roomscenery"))roomscenery();
    else if(!strcmp(argv[1],"framescenery"))framescenery();
    else if(!strcmp(argv[1],"placefind"))placefind();
    else if(!strcmp(argv[1],"roomfind"))roomfind();
    else if(!strcmp(argv[1],"framegate"))framegate();
    else if(!strcmp(argv[1],"roomgrow"))roomgrow();
    else if(!strcmp(argv[1],"placed"))placed_world();
    else if(!strcmp(argv[1],"catalogue"))catalogue_dump();
    else if(!strcmp(argv[1],"statics"))statics();
    else if(!strcmp(argv[1],"far"))far();
    else if(!strcmp(argv[1],"pin"))pin();
    else if(!strcmp(argv[1],"baddata"))baddata();
    else if(!strcmp(argv[1],"badpacked"))badpacked();
    else if(!strcmp(argv[1],"efragcap"))efragcap();
    else if(!strcmp(argv[1],"farfail"))farfail();
    else if(!strcmp(argv[1],"flight"))flight();
    else if(!strcmp(argv[1],"window"))window_scenario();
    else if(!strcmp(argv[1],"windowtown"))window_town_scenario();
    else return 2;
    return 0;
}
