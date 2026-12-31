/* SPDX-License-Identifier: GPL-2.0-or-later
 * CREATURE-HOSTILE-FLEES-67: a hostile actor on open walkable ground chases the player and attacks; a target it really
 * cannot reach (on a roof, across deep water, up a cliff) still ends in its flight.
 *
 * Seen in play (v0.0.75-dev13, Solstheim, cell -22,18, Hirstaang Forest, frame map sl0075, the frame-local places off
 * the HUD): two grey wolves at -1366 3691 208 and -1228 4101 228 printed "cannot reach you and flees" at gaps of 1186
 * and 868 while the player stood at -522 4576 236 (later 1401 to 4555 as the player moved on), on open, nearly flat
 * forest ground, and never moved; a plague wolf near the player in cell -22,20 attacked as it should.
 *
 * The cause: a CHIM world holds the collision of the chunks around the player only (chim_chunks.c ChimChunks_Tick: the
 * active radius, the view distance 300 plus the world's hysteresis 96; chim_world.c Ground). A fighter farther out
 * stands where nothing collides: each of its steps (aw_walk.c AW_ActorStep) finds no ground under it and fails, the
 * path finder (aw_npcpath.c) stalls, pings, finds nothing and gives up (AW_PATH_LOST), and the chase turns that into
 * "cannot reach you and flees" (aw_combat.c think). Its flight's step fails the same way, so it never moves.
 *
 * The world here: the combat fixture's synthetic server (included below, its main renamed) with its traces and the
 * actor's step replaced by a terrain model. The heights are the real ones: the terrain records of the chunks between
 * the wolves and the player, read from the v0.0.75-dev13 image's CHIM store (id1/chimsol, frame x-22/y+18, the chunk
 * terrain's tile corners, 128 units apart; the probe read them with tools/chim/format.py and tools/chim/thgt.py, the
 * place moved by the frame offset 0 4096 into the session's frame -22,16 that the HUD reads). The collision holds a
 * chunk (256 units, the store's grain, lattice at 128 + 256 k) when the chunk's box lies within the active radius of
 * the player (396 at the default view distance). Where it holds the chunk, a box trace meets the terrain (and a test's
 * block or channel); where it does not, nothing. The actor's step is the engine's rule: it needs ground under where it
 * steps (aw_walk.c support, 8.75 units) and a rise the walk takes (a walkable slope, 46 degrees, plus the step height).
 * The fighters use the fixture's sheet (the reach rule does not ask whether a fighter is a person or a creature).
 *
 * The hooks the engine's CHIM world sets (chim_world.c Ground and GroundSpan, chim_far.c Floor) are the test's: the
 * collision's ground at a point, the chunk's lowest and highest ground (the frame's chunk directory), and the far
 * terrain layer's surface (Vvardenfell's frames have one; the Solstheim test frames have none).
 *
 * Only functions the engine had before the change are called, so this file also builds against the engine before it
 * (AMIWIND_RUNTIME_SOURCE) and fails there by its checks.
 */
#include <stdarg.h>
#define main aga_combat_main
#define Con_Printf aga_combat_con_printf      /* the base fixture's counter: replaced below by one that keeps the text */
#define SV_Move fixture_sv_move                /* the fixture's traces: replaced below by the terrain model */
#define AW_ActorStep fixture_actor_step        /* the fixture's step: replaced below by the engine's support rule */
#define AW_AmbientFlags fixture_ambient_flags  /* every fighter walks there: here a flyer and a swimmer too */
#include "aga_combat_test.c"
#undef AW_AmbientFlags
#undef AW_ActorStep
#undef SV_Move
#undef Con_Printf
#undef main
#include "aw_actors.h"                        /* AW_CombatTestEngage */
#include "aw_ambient.h"                       /* AW_AMBIENT_FLYER, AW_AMBIENT_SWIMMER; the ground hooks */

static char log_text[65536];static int log_len,flee_lines;static double first_flee_at=-1;
void Con_Printf(char *f,...){
    char line[1024];va_list ap;int n;
    va_start(ap,f);n=vsnprintf(line,sizeof(line),f,ap);va_end(ap);
    printed++;
    if(n<0)return;
    n=(int)strlen(line);
    if(strstr(line,"cannot reach you and flees")){flee_lines++;if(first_flee_at<0)first_flee_at=sv.time;}
    if(log_len+n<(int)sizeof(log_text)){memcpy(log_text+log_len,line,(size_t)n+1);log_len+=n;}
}
static void log_clear(void){log_len=0;log_text[0]=0;flee_lines=0;first_flee_at=-1;}
static int count_of(const char *text,const char *words){
    int n=0;const char *at=text;while((at=strstr(at,words))!=NULL){n++;at+=strlen(words);}return n;
}
static int failures,passes;
#define CHECK(cond,text) do{int ok_=(cond)!=0;printf("%s  %s\n",ok_?"PASS":"FAIL",text);if(ok_)passes++;else failures++;}while(0)

/* ---- the terrain: the real heights of cell -22,18 between the wolves and the player (frame -22,16 local units) ---- */
#define T_X0 -1664.0f
#define T_Y0 3200.0f
#define T_STEP 128.0f
#define T_NX 13
#define T_NY 15
static const short real_heights[T_NY][T_NX]={      /* rows by y from 3200, columns by x from -1664 */
    {310,274,224,188,176,176,188,196,188,186,194,208,224},
    {302,254,202,178,176,190,222,236,220,196,180,178,182},
    {294,236,186,176,180,212,254,266,252,218,190,176,176},
    {304,252,196,176,184,226,260,266,248,218,190,176,176},
    {334,276,222,182,188,218,242,242,222,194,180,176,176},
    {340,302,262,208,184,204,216,206,188,178,176,176,176},
    {340,320,286,230,184,194,198,194,192,186,178,176,176},
    {332,316,288,240,198,196,202,214,218,214,196,184,184},
    {322,308,284,250,228,212,220,238,242,234,220,204,198},
    {326,314,300,284,258,230,228,240,250,242,230,216,214},
    {322,316,320,308,274,244,234,236,240,236,222,220,226},
    {322,336,348,330,284,252,238,234,228,212,208,220,234},
    {340,358,360,344,298,260,250,242,218,194,194,214,234},
    {348,362,364,350,314,274,258,258,228,188,180,194,214},
    {330,344,348,336,312,284,262,254,226,186,176,176,184}};
static float heights[T_NY][T_NX];   /* the heights of the case: the real ones, or changed by the case */
static int terrain_on;              /* 0: the fixture's own traces and step */
static float held_radius=396;       /* the active radius: the view distance 300 + the world's hysteresis 96 */
static int layer_on,span_on=1;      /* the far terrain layer; the chunk directory's ground range */
static float block_box[4],block_top;static int block_on;   /* a roof: a box standing on the terrain */
static float deck_thin,deck_bend,deck_rise;   /* a deck DECK_THIN thick with air under it (0: the box above), its top
                                               * rising by DECK_RISE a unit from x DECK_BEND on */
static const float stand_slope=1.049f;    /* tan(acos(0.69)): the walk's steepest floor (quakedef.h AW_WALKABLE_Z) */
static unsigned long box_traces;    /* the traces with a box (movement), not the sight's point traces */
static int flyer_edict,swimmer_edict;

static void heights_real(void){int i,j;for(j=0;j<T_NY;j++)for(i=0;i<T_NX;i++)heights[j][i]=real_heights[j][i];}
/* the surface at X Y over the samples (each raised to the water level 0 when WATER: the far terrain layer's samples,
 * tools/chim/far.py max(ground, water level)): the tile's two triangles, diagonal from (i,j) to (i+1,j+1)
 * (tools/chim/terrain.py tile_polygons, chim_far.c Floor); GX GY its slope (may be NULL); clamped to the grid */
static float surface_at(float x,float y,int water,float *gx,float *gy){
    float fx=(x-T_X0)/T_STEP,fy=(y-T_Y0)/T_STEP,h00,h10,h01,h11;int i,j;
    if(fx<0)fx=0;if(fy<0)fy=0;if(fx>T_NX-1.001f)fx=T_NX-1.001f;if(fy>T_NY-1.001f)fy=T_NY-1.001f;
    i=(int)fx;j=(int)fy;fx-=i;fy-=j;
    h00=heights[j][i];h10=heights[j][i+1];h01=heights[j+1][i];h11=heights[j+1][i+1];
    if(water){if(h00<0)h00=0;if(h10<0)h10=0;if(h01<0)h01=0;if(h11<0)h11=0;}
    if(fx>=fy){if(gx)*gx=(h10-h00)/T_STEP;if(gy)*gy=(h11-h10)/T_STEP;return h00+fx*(h10-h00)+fy*(h11-h10);}
    if(gx)*gx=(h11-h01)/T_STEP;if(gy)*gy=(h01-h00)/T_STEP;return h00+fy*(h01-h00)+fx*(h11-h01);
}
/* the terrain's own surface (the collision's) */
static float terrain(float x,float y,float *gx,float *gy){return surface_at(x,y,0,gx,gy);}
static int in_block(float x,float y){return block_on && x>=block_box[0] && x<=block_box[2] && y>=block_box[1] && y<=block_box[3];}
#define BODY_HIGH 34.0f    /* a standing person (the fixture's people: mins to maxs) */
static float top_at(float x){return block_top+(x>deck_bend?(x-deck_bend)*deck_rise:0);}
/* the ground a box with its feet at FEET meets at X Y (the terrain, the roof on it, or a thin deck it is not all under)
 * and its normal's z */
static float ground_for(float x,float y,float feet,float *nz){
    float gx,gy,g=terrain(x,y,&gx,&gy);
    if(in_block(x,y) && top_at(x)>g && !(deck_thin && feet<=top_at(x)-deck_thin-BODY_HIGH)){if(nz)*nz=1;return top_at(x);}
    if(nz)*nz=1/(float)sqrt(1+gx*gx+gy*gy);
    return g;
}
static float ground(float x,float y,float *nz){return ground_for(x,y,1e9f,nz);}
/* the chunk lattice of the store (grain 256, frame low -1920: boxes from 128 + 256 k) */
static int chunk_of(float v){return (int)floor((v-128)/256);}
static float chunk_low(int k){return 128+256.0f*k;}
/* the collision holds the ground at X Y: its chunk's box within the active radius of the player */
static int held(float x,float y){
    edict_t *p=&edicts[1];float lx=chunk_low(chunk_of(x)),ly=chunk_low(chunk_of(y)),nx,ny;
    nx=p->v.origin[0]<lx?lx:p->v.origin[0]>lx+256?lx+256:p->v.origin[0];
    ny=p->v.origin[1]<ly?ly:p->v.origin[1]>ly+256?ly+256:p->v.origin[1];
    return (nx-p->v.origin[0])*(nx-p->v.origin[0])+(ny-p->v.origin[1])*(ny-p->v.origin[1])<=held_radius*held_radius;
}
/* the hooks of the CHIM world (aw_walk.c holds them; chim_world.c and chim_far.c set them) */
static int test_ground(const float *origin){return held(origin[0],origin[1]);}
static int span_asks,floor_asks;
/* the chunk directory's lowest and highest ground of the chunk under ORIGIN (the builder's zmin and zmax: its terrain's
 * corners, and the water level where any lies under it) */
static int test_span(const float *origin,float *zmin,float *zmax){
    int cx=chunk_of(origin[0]),cy=chunk_of(origin[1]),i,j,any=0;float lo=1e9f,hi=-1e9f,h;
    span_asks++;
    if(!span_on)return 0;
    for(j=0;j<3;j++)for(i=0;i<3;i++){
        float x=chunk_low(cx)+128*i,y=chunk_low(cy)+128*j;int gi=(int)floor((x-T_X0)/T_STEP+.5f),gj=(int)floor((y-T_Y0)/T_STEP+.5f);
        if(gi<0 || gj<0 || gi>=T_NX || gj>=T_NY)continue;
        h=heights[gj][gi];any=1;if(h<lo)lo=h;if(h>hi)hi=h;
    }
    if(!any)return 0;
    if(lo<0){if(hi<0)hi=0;}   /* water faces: the water level counts (tools/chim/terrain.py zmin, zmax) */
    *zmin=lo;*zmax=hi;return 1;
}
/* the far terrain layer (chim_far.c Floor): the ground or the water's surface over it (tools/chim/far.py heights) */
static int test_floor(const vec3_t origin,float *lowest,float *surface){
    float s;floor_asks++;
    if(!layer_on)return 0;
    s=surface_at(origin[0],origin[1],1,NULL,NULL);
    *surface=s;*lowest=s-64;return 1;
}
int (*aw_chim_ground)(const float *origin)=test_ground;
int (*aw_chim_ground_span)(const float *origin,float *zmin,float *zmax)=test_span;
int (*aw_chim_floor)(const vec3_t origin,float *lowest,float *surface)=test_floor;

/* the traces: the fixture's, or the terrain model where the collision holds it */
trace_t SV_Move(vec3_t a,vec3_t mi,vec3_t ma,vec3_t b,int type,edict_t *e){
    trace_t t;int k,n=16;float nz,g;
    if(!terrain_on)return fixture_sv_move(a,mi,ma,b,type,e);
    aw_sv_move_calls++;if(mi!=vec3_origin)box_traces++;
    memset(&t,0,sizeof(t));t.fraction=1;VectorCopy(b,t.endpos);
    if(fabs(a[0]-b[0])<.01f && fabs(a[1]-b[1])<.01f){
        /* straight up or down at one place */
        float from=a[2]+mi[2],to=b[2]+mi[2];
        if(!held(a[0],a[1]))return t;
        g=ground_for(a[0],a[1],from,&nz);
        if(deck_thin && in_block(a[0],a[1]) && g<top_at(a[0]) && to>top_at(a[0])-deck_thin-BODY_HIGH){
            t.endpos[2]=top_at(a[0])-deck_thin-BODY_HIGH-mi[2];t.fraction=(t.endpos[2]-a[2])/(to-from);return t;   /* its head at the deck */
        }
        if(from<g-.01f){
            t.startsolid=1;
            if(to<g-.01f){t.allsolid=1;t.fraction=0;VectorCopy(a,t.endpos);}
            return t;                  /* out of the ground upward: Quake's hull trace runs on to the end */
        }
        if(to<g){
            t.fraction=(from-g)/(from-to);t.endpos[2]=g-mi[2];t.plane.normal[2]=nz;t.ent=&edicts[0];
        }
        return t;
    }
    for(k=0;k<=n;k++){
        float f=(float)k/n,x=a[0]+(b[0]-a[0])*f,y=a[1]+(b[1]-a[1])*f,z=a[2]+(b[2]-a[2])*f+mi[2];
        if(!held(x,y))continue;
        g=ground_for(x,y,z,&nz);
        if(z<g-.01f){
            if(k==0){t.startsolid=1;t.fraction=0;VectorCopy(a,t.endpos);return t;}
            t.fraction=(float)(k-1)/n;
            t.endpos[0]=a[0]+(b[0]-a[0])*t.fraction;t.endpos[1]=a[1]+(b[1]-a[1])*t.fraction;
            t.endpos[2]=a[2]+(b[2]-a[2])*t.fraction;t.plane.normal[0]=a[0]<b[0]?-1:1;t.ent=&edicts[0];
            return t;
        }
    }
    return t;
}
/* the actor's step (aw_walk.c AW_ActorStep): ground under where it steps (support: within 8.75 units, a walkable floor),
 * a rise or drop the walk takes (step_height_ok: the stair's 8.75 plus what the floor's slope climbs over the step) */
static unsigned long step_tries,step_ok;
qboolean AW_ActorStep(edict_t *e,vec3_t move,double dt){
    float x,y,g,feet,rise,run,nz;
    if(!terrain_on)return fixture_actor_step(e,move,dt);
    aw_sv_move_calls+=3;box_traces+=3;steps++;step_tries++;
    x=e->v.origin[0]+move[0];y=e->v.origin[1]+move[1];
    if(!held(x,y))return false;                      /* support: no ground within 8.75 units under it */
    feet=e->v.origin[2]+e->v.mins[2];g=ground_for(x,y,feet,&nz);rise=g-feet;run=(float)sqrt(move[0]*move[0]+move[1]*move[1]);
    if(nz<AW_WALKABLE_Z)return false;                /* support: a floor too steep to stand on */
    if(rise>run*stand_slope+8.75f || rise<-(run*stand_slope+8.75f))return false;
    e->v.origin[0]=x;e->v.origin[1]=y;e->v.origin[2]=g-e->v.mins[2];step_ok++;
    return true;
}
/* aw_walk.c AW_ActorGroundSettle, line for line, on the traces above */
int AW_ActorGroundSettle(edict_t *p,float up,float down){
    vec3_t top,end;trace_t t;
    VectorCopy(p->v.origin,top);top[2]+=up;
    t=SV_Move(p->v.origin,p->v.mins,p->v.maxs,top,MOVE_NOMONSTERS,p);
    if(t.allsolid)return false;
    VectorCopy(t.endpos,top);
    VectorCopy(top,end);end[2]=p->v.origin[2]-down;
    t=SV_Move(top,p->v.mins,p->v.maxs,end,MOVE_NOMONSTERS,p);
    if(t.startsolid || t.allsolid || t.fraction>=1 || t.plane.normal[2]<AW_WALKABLE_Z)return false;
    VectorCopy(t.endpos,p->v.origin);VectorCopy(t.endpos,p->v.oldorigin);
    p->v.flags=(int)p->v.flags|FL_ONGROUND;
    SV_LinkEdict(p,false);
    return true;
}
int AW_AmbientFlags(struct edict_s *e){
    int n=(int)(e-edicts);
    return n==flyer_edict?AW_AMBIENT_FLYER:n==swimmer_edict?AW_AMBIENT_SWIMMER:0;
}

/* ---- the case's people ---- */
static void stand(edict_t *e,float x,float y){
    e->v.origin[0]=x;e->v.origin[1]=y;e->v.origin[2]=ground(x,y,NULL)-e->v.mins[2];e->v.flags=(float)FL_ONGROUND;
}
static void player_stands(float x,float y){edict_t *p=&edicts[1];stand(p,x,y);p->v.flags=(float)(FL_GODMODE|FL_ONGROUND);}
static float dist2d(edict_t *a,edict_t *b){
    float dx=a->v.origin[0]-b->v.origin[0],dy=a->v.origin[1]-b->v.origin[1];return (float)sqrt(dx*dx+dy*dy);
}
static float feet_over_terrain(edict_t *e){return e->v.origin[2]+e->v.mins[2]-terrain(e->v.origin[0],e->v.origin[1],NULL,NULL);}
static void calm(void){run("aw_combat_cmd calm");tick(5);}
/* the fixture's creature record for edict E (aga_combat_test.c kinds_record: how it moves, canFight's kinds) */
static void creature(edict_t *e,int flags){
    memset(&kinds_record,0,sizeof(kinds_record));kinds_record.kind=1;kinds_record.record_flags=(unsigned char)flags;
    kinds_actor=e;
}
/* the case's first fight lines (the flights, the ends) */
static void fight_lines(void){
    const char *at=log_text;int n=0;
    while(n<3 && (at=strstr(at,"Combat: "))!=NULL){
        const char *end=strchr(at,'\n');int len=end?(int)(end-at):(int)strlen(at);
        if(strstr(at,"cannot") && strstr(at,"cannot")<at+len){printf("    %.*s\n",len,at);n++;}
        at+=len;
    }
}
typedef struct {double fled_at,swung_at,held_at;float start_gap,least_gap,most_off_terrain,least_feet,most_feet,least_over;
                vec3_t start;int fled,swung;} watch_t;
/* N frames of the fight with fighters A and B (B may be NULL), the player still: what each did */
static void watch(edict_t *a,edict_t *b,int n,watch_t w[2]){
    edict_t *f[2];int i,k;
    f[0]=a;f[1]=b;
    for(k=0;k<2;k++){
        memset(&w[k],0,sizeof(w[k]));w[k].fled_at=w[k].swung_at=w[k].held_at=-1;
        if(!f[k])continue;
        VectorCopy(f[k]->v.origin,w[k].start);w[k].start_gap=w[k].least_gap=dist2d(f[k],&edicts[1]);
        if(held(f[k]->v.origin[0],f[k]->v.origin[1]))w[k].held_at=sv.time;
        w[k].least_feet=w[k].most_feet=f[k]->v.origin[2]+f[k]->v.mins[2];w[k].least_over=feet_over_terrain(f[k]);
    }
    for(i=0;i<n;i++){
        tick(1);
        for(k=0;k<2;k++){
            float d,feet;
            if(!f[k])continue;
            feet=f[k]->v.origin[2]+f[k]->v.mins[2];
            if(feet<w[k].least_feet)w[k].least_feet=feet;
            if(feet>w[k].most_feet)w[k].most_feet=feet;
            if(feet_over_terrain(f[k])<w[k].least_over)w[k].least_over=feet_over_terrain(f[k]);
            d=dist2d(f[k],&edicts[1]);if(d<w[k].least_gap)w[k].least_gap=d;
            if(w[k].held_at<0 && held(f[k]->v.origin[0],f[k]->v.origin[1]))w[k].held_at=sv.time;
            if(w[k].held_at<0 && fabs(feet_over_terrain(f[k]))>w[k].most_off_terrain)
                w[k].most_off_terrain=(float)fabs(feet_over_terrain(f[k]));
            if(!w[k].fled && AW_CombatActorFleeing(f[k])){w[k].fled=1;w[k].fled_at=sv.time;}
            if(!w[k].swung && AW_CombatFighter(f[k]) && AW_CombatFighter(f[k])->attacking){w[k].swung=1;w[k].swung_at=sv.time;}
        }
    }
}
/* the counts of the engine's debug line (dbg combat, "Chases beyond the collision") */
typedef struct {unsigned long stood,no_floor,waits;} chases_t;
static chases_t chases(void){
    chases_t c;const char *l;
    memset(&c,0,sizeof(c));log_clear();run("aw_combat_cmd");
    if((l=strstr(log_text,"Chases beyond the collision"))!=NULL && (l=strstr(l,"; "))!=NULL)
        sscanf(l,"; %lu stood on the held ground (%lu found no floor); waited on something built %lu",&c.stood,&c.no_floor,&c.waits);
    log_clear();return c;
}
static void say(const char *who,edict_t *e,const watch_t *w,double t0){
    printf("  %s: from %.0f %.0f %.0f (%.0f units from you) to %.0f %.0f %.0f (%.0f units, nearest %.0f); on the held ground "
           "%s; fled %s; swung %s\n",who,w->start[0],w->start[1],w->start[2],w->start_gap,e->v.origin[0],e->v.origin[1],
           e->v.origin[2],dist2d(e,&edicts[1]),w->least_gap,
           w->held_at<0?"never":w->held_at-t0<.01?"from the start":"after a while",w->fled?"yes":"no",w->swung?"yes":"no");
    if(w->held_at>t0+.01)printf("    reached the held ground %.2f s in\n",w->held_at-t0);
    if(w->fled)printf("    first flight %.2f s in\n",w->fled_at-t0);
    if(w->swung)printf("    first swing %.2f s in\n",w->swung_at-t0);
}

int main(void){
    edict_t *p=&edicts[1],*a=&edicts[2],*b=&edicts[3];int i,k;double t0;unsigned long swings0,boxes0;watch_t w[2];
    float h;
    setvbuf(stdout,NULL,_IONBF,0);
    strcpy(dir,"data");mkdir(dir,0700);
    {char sub[96];sprintf(sub,"%s/combat",dir);mkdir(sub,0700);}
    write_file("combat/settings.txt","AWCS1\nfFatigueBase 1.25\nfFatigueMult 0.5\nfCombatDistance 128\nfHandToHandReach 1\n"
        "fMinHandToHandMult 0.1\nfMaxHandToHandMult 0.5\nfHandtoHandHealthPer 0.1\nfDamageStrengthBase 0.5\n"
        "fDamageStrengthMult 0.1\nfCombatArmorMinMult 0.25\nfCombatKODamageMult 1.5\nfCombatCriticalStrikeMult 4\n"
        "fKnockDownMult 0.5\niKnockDownOddsBase 50\niKnockDownOddsMult 50\nfFatigueAttackBase 2\nfFatigueAttackMult 0\n"
        "fWeaponFatigueMult 0.25\nfFatigueReturnBase 2.5\nfFatigueReturnMult 0.02\nfUnarmoredBase1 0.1\nfUnarmoredBase2 0.065\n"
        "iBlockMinChance 10\niBlockMaxChance 50\nfSwingBlockBase 1\nfSwingBlockMult 1\nfBlockStillBonus 1.25\n"
        "fFatigueBlockBase 4\nfFatigueBlockMult 0\nfWeaponFatigueBlockMult 1\nfCombatBlockLeftAngle -90\n"
        "fCombatBlockRightAngle 30\nfCombatDelayNPC 0.1\nfNPCHealthBarTime 3\nfNPCHealthBarFade 0.5\nfWeaponDamageMult 0.1\n"
        "fCombatAngleXY 60\nfCombatAngleZ 60\nfCombatInvisoMult 0.2\n"
        "anim knockdown 2.667\nanim block 1.333 0.25\n"
        "sound health combat/health.wav\nsound miss combat/miss.wav\n");
    write_actors();
    {char from[160],to[160];sprintf(from,"%s/actors.txt",dir);sprintf(to,"%s/combat/actors.txt",dir);assert(!rename(from,to));}
    pr_strings=strings;progs=&program;program.entityfields=sizeof(entvars_t)/4;
    sv.active=1;sv.edicts=edicts;sv.num_edicts=8;sv.models[1]=&model;model.numframes=31;sv.time=1;
    svs.maxclients=1;svs.clients=&client;client.edict=p;client.active=client.spawned=1;cls.state=ca_connected;key_dest=key_game;
    fields[0][2]._float=.9f;
    p->v.origin[2]=16.625f;p->v.mins[2]=-16.625f;p->v.maxs[0]=7.32f;p->v.maxs[2]=33.25f;p->v.health=60;
    p->v.flags=(float)FL_GODMODE;                    /* the player lives through every case */
    aw_character.valid=1;for(i=0;i<8;i++)aw_character.attributes[i]=50;for(i=0;i<27;i++)aw_character.skills[i]=30;
    aw_character.current[0]=aw_character.maximum[0]=60;aw_character.current[2]=aw_character.maximum[2]=200;
    a->v.classname=add_string("aw_npc");a->v.netname=add_string("Mevil Molor");a->v.modelindex=1;
    a->v.solid=SOLID_BBOX;a->v.nextthink=2;a->v.think=7;
    a->v.mins[0]=-7.32f;a->v.mins[1]=-7.12f;a->v.maxs[0]=7.32f;a->v.maxs[1]=7.12f;a->v.maxs[2]=33.25f;
    fields[2][3].string=add_string("mevil molor");
    AW_CombatInit();aw_combat_result=result;aw_combat_voice=bark;
    run("aw_combat_cmd seed 777");
    for(k=2;k<=3;k++){
        edict_t *e=&edicts[k];
        if(k>2){*e=edicts[2];fields[k][3].string=fields[2][3].string;}
        e->free=0;fields[k][4]._float=(float)(1000+k);
    }
    heights_real();terrain_on=1;

    printf("=== T: the place off the maintainer's pictures (frame -22,16 local units) ===\n");
    h=terrain(-1366,3691,NULL,NULL);printf("  the ground under the first wolf (-1366 3691, its HUD height 208): %.1f\n",h);
    CHECK(fabs(h-208)<5,"T1 the terrain heights put the first wolf on its ground (within 5 units of the HUD's height)");
    h=terrain(-1228,4101,NULL,NULL);printf("  the ground under the second wolf (-1228 4101, its HUD height 228): %.1f\n",h);
    CHECK(fabs(h-228)<5,"T2 and the second wolf");
    h=terrain(-522,4576,NULL,NULL);printf("  the ground under the player (-522 4576, the HUD's 236 less the player's 16.6): %.1f\n",h);
    CHECK(fabs(h+16.625f-236)<5,"T3 and the player");
    player_stands(-522,4576);
    CHECK(!held(-1366,3691) && !held(-1228,4101) && held(-522,4576),
          "T4 at the default view distance the collision does not hold the ground under either wolf");
    held_radius=540+96;
    CHECK(!held(-1366,3691) && !held(-1228,4101),"T5 nor at the region's trial view distance (540)");
    held_radius=396;

    printf("=== A: the wolves of cell -22,18, the Solstheim frame (no far terrain layer) ===\n");
    creature(a,AWR_WALKS);   /* the first a creature that walks (a grey wolf's record), the second moves as a person */
    layer_on=0;stand(a,-1366,3691);stand(b,-1228,4101);
    assert(AW_CombatTestEngage(a,0) && AW_CombatTestEngage(b,0));
    log_clear();t0=sv.time;swings0=AW_CombatStats()->npc_swings;boxes0=box_traces;
    watch(a,b,50,w);   /* the first second: both far out, off the held ground */
    printf("  in the first second: %lu traces with a box (steps, sweeps, cells), %lu chunk ranges and %lu layer samples asked\n",
           box_traces-boxes0,(unsigned long)span_asks,(unsigned long)floor_asks);
    CHECK(box_traces==boxes0,"A1 off the held ground the chase traces nothing (no step, sweep or cell probe of the path finder)");
    watch(a,b,2000,w);
    say("first wolf",a,&w[0],t0);say("second wolf",b,&w[1],t0);fight_lines();
    if(first_flee_at>=0)printf("  \"cannot reach you and flees\" printed %d times, first %.2f s in\n",flee_lines,first_flee_at-t0);
    CHECK(flee_lines==0,"A2 neither prints \"cannot reach you and flees\" (41 s)");
    CHECK(dist2d(a,p)<60 && dist2d(b,p)<60,"A3 both come to you over the open ground");
    CHECK(AW_CombatStats()->npc_swings>swings0+1,"A4 and attack you");
    log_clear();run("aw_combat_cmd");
    {const char *l=strstr(log_text,"Chases beyond the collision");
     char line[400];int m=0;if(l){while(l[m] && l[m]!='\n' && m<399){line[m]=l[m];m++;}}line[m]=0;
     printf("  dbg combat: %s\n",m?line:"(no such line)");}
    CHECK(strstr(log_text,"Chases beyond the collision")!=NULL && strstr(log_text,"; 2 stood on the held ground (0 found no floor)")!=NULL,
          "A5 dbg combat counts the steps beyond the collision and both landings on the held ground");
    calm();

    printf("=== B: the same place with a far terrain layer (as Vvardenfell's frames) ===\n");
    layer_on=1;stand(a,-1366,3691);stand(b,-1228,4101);
    assert(AW_CombatTestEngage(a,0) && AW_CombatTestEngage(b,0));
    log_clear();t0=sv.time;swings0=AW_CombatStats()->npc_swings;
    watch(a,b,2050,w);
    say("first wolf",a,&w[0],t0);say("second wolf",b,&w[1],t0);fight_lines();
    printf("  feet off the terrain beyond the collision: at most %.2f and %.2f units\n",w[0].most_off_terrain,w[1].most_off_terrain);
    CHECK(flee_lines==0 && dist2d(a,p)<60 && dist2d(b,p)<60 && AW_CombatStats()->npc_swings>swings0+1,
          "B1 they come to you and attack, no flight");
    CHECK(w[0].most_off_terrain<1 && w[1].most_off_terrain<1,"B2 beyond the collision their feet keep to the layer's surface");
    calm();layer_on=0;

    printf("=== R: a target on a roof ===\n");
    player_stands(-522,4576);
    /* a flat roof 200 units square, 96 over the ground under the player, the player in its middle: from its edge the
     * player is not straight above (OpenMW canFight 451-452), so the fighter's path decides */
    block_box[0]=-622;block_box[1]=4476;block_box[2]=-422;block_box[3]=4676;block_top=ground(-522,4576,NULL)+96;block_on=1;
    player_stands(-522,4576);
    printf("  the player in the middle of a roof 200 units square, %.0f units over the ground\n",96.0);
    stand(a,-760,4500);            /* on the held ground, 250 units off */
    assert(AW_CombatTestEngage(a,0));log_clear();t0=sv.time;
    watch(a,NULL,1500,w);say("near fighter",a,&w[0],t0);fight_lines();
    CHECK(flee_lines>0 && w[0].fled && !w[0].swung && feet_over_terrain(a)<40,
          "R1 one on the held ground cannot reach you and flees (control)");
    calm();stand(a,-1366,3691);
    assert(AW_CombatTestEngage(a,0));log_clear();t0=sv.time;
    watch(a,NULL,2500,w);say("first wolf",a,&w[0],t0);fight_lines();
    CHECK(flee_lines>0 && w[0].fled && !w[0].swung && a->v.origin[2]+a->v.mins[2]<block_top-40,
          "R2 one from beyond the collision comes to the roof, cannot reach you either and flees; it is never on the roof");
    calm();block_on=0;player_stands(-522,4576);

    printf("=== W: deep water ===\n");
    /* W1: a channel with steep banks inside the held ground: x -640 and -512 (the samples) lie 150 under the water */
    heights_real();for(i=0;i<T_NY;i++){heights[i][8]=-150;heights[i][9]=-150;}
    water_top=0;player_stands(-300,4576);stand(a,-800,4576);
    printf("  a channel 150 deep from x -640 to -512; the player at x -300, a fighter at x -800 (both on the held ground: %s)\n",
           held(-800,4576)?"yes":"NO");
    assert(AW_CombatTestEngage(a,0));log_clear();t0=sv.time;
    watch(a,NULL,1500,w);say("fighter",a,&w[0],t0);fight_lines();
    CHECK(held(-800,4576) && flee_lines>0 && w[0].fled && a->v.origin[0]<-640,
          "W1 across deep water on the held ground it cannot reach you and flees (control)");
    calm();
    /* W2, W3: the water beyond the collision: the samples x -1408 to -1152 under the water, a fighter west of it */
    heights_real();for(i=0;i<T_NY;i++){heights[i][2]=-150;heights[i][3]=-150;heights[i][4]=-150;}
    player_stands(-522,4576);
    for(k=0;k<2;k++){
        layer_on=k;stand(a,-1600,4600);
        printf("  water from x -1408 to -1152 beyond the collision, a fighter at x -1600 (%s)\n",
               k?"with a far terrain layer":"no far terrain layer: the chunk's ground range");
        assert(AW_CombatTestEngage(a,0));log_clear();t0=sv.time;
        watch(a,NULL,1500,w);say("fighter",a,&w[0],t0);fight_lines();
        CHECK(flee_lines>0 && w[0].fled && a->v.origin[0]<-1400,
              k?"W3 with the far terrain layer: it does not walk into the water, cannot reach you and flees":
                "W2 without a layer: it does not walk into the water (its chunk is all water), cannot reach you and flees");
        calm();
    }
    /* W4: a bank as steep as the walk takes, sideways to its box, down to the same water: the box rests on the slope, so
     * its feet are over the ground at its middle by its half width times the slopes. It stands on the ground all the same */
    {
        float over;
        heights_real();
        for(i=0;i<T_NY;i++){
            int c;for(c=0;c<3;c++)heights[i][c]=40-.7f*(T_X0+c*T_STEP+1440)-.7f*(T_Y0+i*T_STEP-4600);
            heights[i][3]=-150;heights[i][4]=-150;
        }
        layer_on=1;player_stands(-522,4576);stand(a,-1440,4600);over=a->v.maxs[0]*1.4f;a->v.origin[2]+=over;
        printf("  a fighter on a steep bank by the water at x -1440, its feet %.1f over the ground at its middle\n",over);
        assert(!held(-1440,4600) && AW_CombatTestEngage(a,0));log_clear();t0=sv.time;
        watch(a,NULL,1500,w);say("fighter",a,&w[0],t0);fight_lines();
        CHECK(flee_lines>0 && w[0].fled && a->v.origin[0]<-1300,
              "W4 on a steep bank it stands on the ground: it does not cross the water, cannot reach you and flees");
        calm();
    }
    layer_on=0;water_top=-1e9f;heights_real();

    printf("=== C: up a cliff ===\n");
    /* the player on a shelf 200 over the ground around him (the samples within 200 units), its edge within the held ground */
    for(k=0;k<2;k++){
        int gi,gj;
        heights_real();
        for(gj=0;gj<T_NY;gj++)for(gi=0;gi<T_NX;gi++){
            float x=T_X0+gi*T_STEP,y=T_Y0+gj*T_STEP;
            if((x+522)*(x+522)+(y-4576)*(y-4576)<=200*200)heights[gj][gi]+=200;
        }
        player_stands(-522,4576);layer_on=k;
        stand(a,-1366,3691);
        printf("  the player on a shelf 200 over the ground (%s)\n",k?"with a far terrain layer":"no far terrain layer");
        assert(AW_CombatTestEngage(a,0));log_clear();t0=sv.time;
        watch(a,NULL,2500,w);say("first wolf",a,&w[0],t0);fight_lines();
        CHECK(flee_lines>0 && w[0].fled && a->v.origin[2]+a->v.mins[2]<terrain(-522,4576,NULL,NULL)-100,
              k?"C2 with the far terrain layer: it cannot climb to you and flees":"C1 it cannot climb to you and flees");
        calm();
    }
    layer_on=0;heights_real();player_stands(-522,4576);

    printf("=== D: on a bridge (FIGHTER-DROPS-OFF-BRIDGE-FAR-78: Snowy Granius before Arkngthand) ===\n");
    /* a deck along y 4576 with air under it (16 thick, from x -1650), a fighter on it at x -1500, beyond the collision: he
     * waits there while the player is far (6 s), and comes to him over the deck when the player walks up to x -1150. Over
     * land and over deep water, with the far terrain layer and without, the deck level, going down to the player and up */
    for(k=0;k<12;k++){
        int water=(k/2)%2,layer=!(k&1),kind=k/4;chases_t was;static const char *way[3]={"level","going down to you","going up to you"};
        char what[160];float walk;
        heights_real();
        if(water)for(i=0;i<T_NY;i++){heights[i][2]=-150;heights[i][3]=-150;heights[i][4]=-150;}
        water_top=water?0:-1e9f;
        block_box[0]=-1650;block_box[1]=4476;block_box[2]=-400;block_box[3]=4676;block_top=500;block_on=1;
        deck_thin=16;deck_bend=-1400;deck_rise=kind==0?0:kind==1?-.1f:.1f;
        layer_on=layer;player_stands(-522,4576);stand(a,-1500,4576);
        printf("  a deck at 500 over %s, %s, a fighter on it at x -1500 (%s)\n",water?"water":"land",way[kind],
               layer?"with a far terrain layer":"no far terrain layer");
        assert(!held(-1500,4576) && AW_CombatTestEngage(a,0));log_clear();t0=sv.time;swings0=AW_CombatStats()->npc_swings;
        was=chases();
        watch(a,NULL,300,w);say("fighter",a,&w[0],t0);
        sprintf(what,"D%da a bridge over %s, %s%s: he waits on it while you are far",k+1,water?"water":"land",way[kind],layer?"":", no layer");
        CHECK(a->v.origin[0]==-1500 && a->v.origin[1]==4576 && w[0].least_feet==500 && w[0].most_feet==500 && !w[0].fled &&
              flee_lines==0 && !held(-1500,4576) && chases().waits>was.waits+40,what);
        for(walk=-522;walk>=-1150;walk-=8){player_stands(walk,4576);tick(1);}
        assert(held(-1500,4576));
        watch(a,NULL,1500,w);say("fighter",a,&w[0],t0);fight_lines();
        printf("  its feet: %.1f at the lowest, %.1f at the highest, the deck under it at the end %.1f\n",w[0].least_feet,w[0].most_feet,top_at(a->v.origin[0]));
        sprintf(what,"D%db and when you come near he comes to you over it and attacks",k+1);
        CHECK(flee_lines==0 && !w[0].fled && dist2d(a,p)<60 && fabs(a->v.origin[2]+a->v.mins[2]-top_at(a->v.origin[0]))<9 &&
              w[0].least_feet>470 && AW_CombatStats()->npc_swings>swings0,what);
        calm();
    }
    /* D13: a broken bridge, a gap in it over water (x -1450 to -1300 is all that is left of its near part): no step from it
     * out there; D14: a flight from it stays on it too; D15: a landing that finds no floor is asked for again */
    heights_real();for(i=0;i<T_NY;i++){heights[i][2]=-150;heights[i][3]=-150;heights[i][4]=-150;}water_top=0;
    block_box[2]=-1450;deck_rise=0;layer_on=1;player_stands(-522,4576);stand(a,-1500,4576);
    assert(AW_CombatTestEngage(a,0));log_clear();t0=sv.time;watch(a,NULL,1500,w);say("fighter",a,&w[0],t0);fight_lines();
    CHECK(a->v.origin[0]==-1500 && w[0].least_feet==500 && !w[0].fled && flee_lines==0,
          "D13 a bridge that is broken before him: he stays on it, over no gap and no water");
    calm();
    {
        chases_t was,now;float x;int n;
        /* the player below the broken end, the held ground around both: he cannot be reached, so he flees; then the player
         * is far again, and the rest of the flight is beyond the collision */
        heights_real();water_top=-1e9f;player_stands(-1150,4576);stand(a,-1500,4576);
        assert(held(-1500,4576) && AW_CombatTestEngage(a,0));
        for(n=0;n<1500 && !AW_CombatActorFleeing(a);n++)tick(1);
        assert(AW_CombatActorFleeing(a) && a->v.origin[2]+a->v.mins[2]==500);
        player_stands(-522,4576);assert(!held(a->v.origin[0],a->v.origin[1]));x=a->v.origin[0];t0=sv.time;
        watch(a,NULL,150,w);say("fighter",a,&w[0],t0);
        CHECK(w[0].fled && a->v.origin[0]==x && w[0].least_feet==500 && w[0].most_feet==500,
              "D14 a flight from a bridge out there does not take him off its end");
        calm();
        /* his feet in a deck when the held ground comes: 16 under its top he is set on it (as the residents land); 17 under
         * it no floor is found and his next step takes him up on it; 24 under it, more than a step takes, he stays as he
         * was and the landing is asked for again */
        block_box[2]=-400;deck_thin=0;layer_on=1;
        for(k=16;k<=24;k+=k==16?1:7){
            player_stands(-522,4576);stand(a,-1500,4576);assert(AW_CombatTestEngage(a,0));tick(20);
            a->v.origin[2]-=k;player_stands(-1150,4576);assert(held(-1500,4576));was=chases();
            tick(10);now=chases();
            printf("  its feet %d in the deck: %lu landings, %lu found no floor; its feet at %.1f\n",k,now.stood-was.stood,
                   now.no_floor-was.no_floor,a->v.origin[2]+a->v.mins[2]);
            if(k==16)CHECK(now.stood==was.stood+1 && now.no_floor==was.no_floor && fabs(a->v.origin[2]+a->v.mins[2]-500)<1,
                           "D15 his feet 16 in the deck: he is set on it");
            else if(k==17)CHECK(now.stood==was.stood && now.no_floor==was.no_floor+1 && fabs(a->v.origin[2]+a->v.mins[2]-500)<1,
                                "D16 his feet 17 in it: no floor for the landing, his next step takes him up on it");
            else{
                CHECK(now.stood==was.stood && now.no_floor>was.no_floor+1 && a->v.origin[2]+a->v.mins[2]==476,
                      "D17 his feet 24 in it: no floor, he stays as he was and the landing is asked for again");
                a->v.origin[2]+=k;tick(10);
                CHECK(chases().stood==now.stood+1,"D18 and the landing that finds one is taken");
            }
            calm();
        }
    }
    deck_thin=deck_rise=0;
    block_on=0;layer_on=0;heights_real();player_stands(-522,4576);

    printf("=== F: a flyer (a cliff racer's way: COMBAT-FLYER-FLEES-57) ===\n");
    flyer_edict=2;creature(a,AWR_FLIES);stand(a,-1366,3691);a->v.origin[2]+=40;
    assert(AW_CombatTestEngage(a,0));log_clear();t0=sv.time;swings0=AW_CombatStats()->npc_swings;
    watch(a,NULL,2000,w);say("flyer",a,&w[0],t0);fight_lines();
    CHECK(flee_lines==0 && !w[0].fled && dist2d(a,p)<80 && AW_CombatStats()->npc_swings>swings0,
          "F1 control: it flies to you from beyond the collision and attacks, never flees");
    calm();flyer_edict=0;

    printf("=== S: a slaughterfish's way in the sea ===\n");
    for(i=0;i<T_NY;i++)for(k=0;k<T_NX;k++)heights[i][k]=-300;
    water_top=0;swimmer_edict=2;creature(a,AWR_SWIMS);
    p->v.origin[0]=-522;p->v.origin[1]=4576;p->v.origin[2]=-20;p->v.waterlevel=3;p->v.flags=(float)FL_GODMODE;
    a->v.origin[0]=-1366;a->v.origin[1]=3691;a->v.origin[2]=-100;
    assert(AW_CombatTestEngage(a,0));log_clear();t0=sv.time;swings0=AW_CombatStats()->npc_swings;
    watch(a,NULL,2500,w);say("swimmer",a,&w[0],t0);fight_lines();
    CHECK(flee_lines==0 && !w[0].fled && dist2d(a,p)<80 && AW_CombatStats()->npc_swings>swings0,
          "S1 control: it swims to you from beyond the collision and attacks, never flees");
    calm();swimmer_edict=0;water_top=-1e9f;p->v.waterlevel=0;heights_real();

    printf("VERDICT: %d passed, %d failed\n",passes,failures);
    return failures?1:0;
}
