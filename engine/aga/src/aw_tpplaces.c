/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg tp with no argument (v0.0.57, TP-PICKER-57): every named settlement of the island in the console-font list
 * box (aw_listbox.c), searchable as you type; choosing one runs the existing coordinate teleport (dbg tp X Y Z).
 * The rows are the builder's table id1/tp-places.lut (tools/tp_places_lut.py): read when the box opens, freed when
 * it closes, so nothing stays resident. Without the table (an older disk) the caller opens the scene picker.
 *
 * v0.0.66 (TP-MENU-CATEGORY-FILTER-66, DBG-TP-TO-NPC-66): the buttons All / Exteriors / Interiors / Beings, and the
 * Beings rows (people and creatures by their own names). A being takes you to a free spot beside it, facing it: where
 * it stands now when its scene is loaded, else where it is placed; a common kind (flag AW_TP_NEAREST) to the nearest
 * one of its placements file (id1/tpk/<name>.tpk, read on choose only).
 * v0.0.67 (TP-BEING-TRIBUNAL-FALLS-THROUGH-67): a row's point is the being's feet; into a room the arrival is that
 * point lifted to a door arrival's height (AW_TpBeingArrival), so the arrival search stands the player on the being's
 * floor even when the being is not in the room to step beside. Outdoors the point stays the feet (dbg tp X Y Z: Z
 * names the floor).
 * v0.0.69 (DBG-TP-BEING-RESIDENT-NOT-FOUND-69): the being route had never found anyone, person or creature, in a room
 * or outdoors ("is not in this scene now" for Vivec in his palace, Almalexia, the Verminous Fabricant): it skipped
 * every edict whose health is 0 or less, and a placed actor's edict health is 0 while it lives (world.qc aw_npc never
 * sets it; a resident's life is its fight sheet's, aw_combat.c). A being is now a living actor (live_actor: the actor
 * classes, dead only when its fight says so; since v0.0.74 by aw_actorhealth.c AW_ActorIsDead: its fight, or its
 * record's death, ACTOR-HEALTH-STATES-74). And the free spot beside it stood the player's box with its height
 * turned the wrong way round, 32 units into the floor, so no spot was ever free: the box now stands on the being's
 * floor as a room arrival does (AW_TpBeingArrival), tried a little over it and set down. Outdoors (CHIM) the scene's
 * actors join after the arrival, one per tick, the nearest first (aw_actors.c SpawnQueued), so a being not there at
 * the first look is looked for again each frame for BEING_WAIT seconds (aw_scene.c AW_SceneTick, aw_tp_being_tick).
 * Memory (the maintainer, 2026-11-13: no large block that could fragment the heap): while the box is open it holds
 * only the names list id1/tp-names.lut (labels, categories, one offset per row) as ONE block allocated at open and
 * freed at close; the world is paused under the box, so nothing streams meanwhile. When exec's largest free block
 * does not hold it plus LOWMEM_SPARE (the spare the CHIM cache keeps, chim_world.c), only the offsets are held and the
 * labels are read from the file in 4 KB chunks; aw_tp_lowmem 1 forces that path. A chosen row's details (position,
 * map, record id) are read from tp-places.lut into one fixed row buffer.
 * v0.0.68 (DBG-TP-ALL-NAMED-PLACES-68): every named place of the selected masters is a row, a region by its own name
 * too (AW_TP_REGION: its main place's arrival); a place whose cells the image does not hold (AW_TP_ABSENT) is not
 * shown in the box (its category is no button's), and typed it answers that it is not in this build yet, moving nothing.
 * v0.0.73 (DBG-TP-TARGET-SCRIPT-73): dbg tp id <record id> [N] [god|vanish|photo|use], a teleport to any placed person,
 * creature or object by its record id, from the builder's id table id1/tp-ids.lut (tools/tp_places_lut.py id_table:
 * a binary search over its ids, one 40-byte row a step, then the id's placements; nothing allocated, nothing kept). One
 * placement: there; several: their list (map, cell, point) and N picks one; none: "not found", nothing moves. A person
 * or creature: beside it as the Beings rows go, in its talk reach, the view turned AND tilted to the middle of its box.
 * An object: a spot with a floor under it whose eye is within the activation reach of the object's box with a clear line
 * to it, facing and tilted to the box's point nearest the eye (aw_listbox.h AW_BoxAim: a small object's middle). The box
 * (INTERACT-AIMS-UNMEASURED-PLACED-POINT-74, BAR-FLAP-MELDOR-NO-FOCUS-74), in a room as outdoors: the one the use key's
 * focus itself tests (a named activator's, an exterior container's: aw_inventory.c AW_PlacedBoxRef), else its room's
 * drawn placement box (aw_room_ray), else the model the placed list draws for it (AW_PlacedRayRef); its placed point
 * only when it has none of them, said so and why. The console says where the player stands (map, Interior or Exterior, the layer, the
 * cell, the points, facing and tilt) and what he faces. god / vanish: those modes on arrival (aw_godmode); use: once the
 * view has reached the client and the game has the keys, the activate key's own command (+aw_use), and a second later
 * what it opened; photo: photo mode last. A debug intervention (a teleport, a set view): nothing of the game's state
 * is touched but what the words ask for.
 * v0.0.74 (DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74): an object the scene's use key rows hold (an item, a container,
 * a plant, a named activator: aw_inventory.c AW_PlacedFocusHolds) gets a standing spot only where the use key's own
 * focus, from that spot's eye turned and tilted to the aim point, is the object (aw_scene.c AW_SceneFocusFrom: the
 * frame's one focus, focus_kind, asked from that view). The line test let a slab or another thing stand within the
 * object's box size before the aim point: the player was stood under the lighthouse table's edge looking up at the
 * book (its focus nothing), and before an urn beside a scroll (its focus the urn). A spot whose focus is something else
 * is passed over and counted; when none of the 48 gives it, nothing moves, said with the counts. A person or creature
 * keeps the talk reach rule (its focus box is its drawn animation frame, which moves); a door keeps the line test (a
 * room's hinged doors join the use key's focus only after the room's arrival, aw_scene.c AW_SceneSpawn).
 */
#include "quakedef.h"
#include "aw_debuguse.h"
#include "aw_actorhealth.h"   /* ACTOR-HEALTH-STATES-74: an actor's health and death, one reading */
#include "aw_listbox.h"
#include "aw_tryalloc.h"
#include "aw_world.h"
#include "aw_reset.h"
#include "aw_activate.h"      /* dbg tp id: the frame's focus kinds (AW_FOCUS_*) */
#include "aw_facetrack.h"     /* the lookups dbg facetrack shares (DBG-FACETRACK-73) */
#include "aw_interact.h"      /* dbg tp id: a placement's reference in the other numbering (AW_InteractRefOther) */
#include "aw_inspect.h"       /* dbg tp id ref: the loaded map's own placement of a reference (aw_chim_place_find) */
#include "aw_hinged_door.h"   /* AW_HingedDoorBox: a hinged door's leaf as it stands now */
int AW_SceneStarting(void);
void AW_SceneTpAbsent(const char *place);   /* aw_scene.c: the dbg tp refusal of a place this image does not hold */
#ifdef AMIGA
#include <proto/exec.h>
#include <exec/memory.h>
#endif

#define LOWMEM_SPARE (512L*1024L)
static const char path[]="tp-places.lut",names_path[]="tp-names.lut";
static cvar_t lowmem={"aw_tp_lowmem","0"};
static aw_tp_names_t names;
static FILE *names_file;
static long rows;
static char label_buf[AW_TP_NAME];
static const char *const category_names[AW_TP_CATS]={"All","Exteriors","Interiors","Beings"};

static const char *label(void *ctx,int row){
    (void)ctx;
    if(!AW_TpNamesGet(&names,row,label_buf,sizeof(label_buf),NULL))return "";
    return label_buf;
}
static int category(void *ctx,int row){
    int c=0;(void)ctx;
    if(!AW_TpNamesGet(&names,row,label_buf,sizeof(label_buf),&c))return 0;
    return c;
}
/* row ROW of tp-places.lut into P: the header and the one row, nothing else read */
static int details(int row,aw_tp_place_t *p){
    FILE *f=NULL;long size,base,count;unsigned char head[AW_TP_HEADER],one[AW_TP_HEADER+AW_TP_ROW3];int rb;
    size=COM_FOpenFile((char *)path,&f);
    if(size<AW_TP_HEADER || !f){if(f)fclose(f);return 0;}
    base=ftell(f);
    if(fread(head,1,AW_TP_HEADER,f)!=AW_TP_HEADER){fclose(f);return 0;}
    rb=head[7];count=(long)((unsigned long)head[8]<<24|(unsigned long)head[9]<<16|(unsigned long)head[10]<<8|head[11]);
    if(rb<AW_TP_ROW || rb>AW_TP_ROW3 || row<0 || row>=count || fseek(f,base+AW_TP_HEADER+(long)row*rb,SEEK_SET) ||
       fread(one+AW_TP_HEADER,1,(size_t)rb,f)!=(size_t)rb){fclose(f);return 0;}
    fclose(f);
    memcpy(one,head,AW_TP_HEADER);one[8]=one[9]=one[10]=0;one[11]=1;   /* a one-row table */
    if(AW_TpPlacesRows(one,AW_TP_HEADER+rb)!=1)return 0;
    AW_TpPlacesRow(one,0,p);
    return 1;
}
/* the place's own name of a row's LABEL: without its trailing " (...)" parts (the tags, " (not in this build yet)") */
static void plain_name(const char *label,char *out,int size){
    int n,k;
    if(size<1)return;
    for(n=0;label[n] && n<size-1;n++)out[n]=label[n];
    out[n]=0;
    while(n>2 && out[n-1]==')'){
        for(k=n-2;k>0 && out[k]!='(';k--);
        if(k<2 || out[k]!='(' || out[k-1]!=' ')break;
        n=k-1;out[n]=0;
    }
}
static void chosen(void *ctx,int row){
    aw_tp_place_t p;char command[64];(void)ctx;
    if(!details(row,&p)){Con_Printf("Teleport list: %s unreadable.\n",path);return;}
    /* a named place of the game whose cells this image does not hold (DBG-TP-ALL-NAMED-PLACES-68; the box never shows
     * it, a typed name finds it): said, refused through the one dbg tp refusal path, nothing moves (never a teleport
     * into a cell the image does not hold) */
    if(p.flags&AW_TP_ABSENT){
        char plain[AW_TP_NAME];
        plain_name(p.name,plain,sizeof(plain));
        Con_Printf("%s is not in this build yet: this image does not hold its cells; you stay where you are.\n",plain);
        AW_SceneTpAbsent(plain);return;
    }
    if(p.flags&AW_TP_BEING){AW_TpBeingGo(&p);return;}
    if(AW_TpPlacesCommand(&p,command,sizeof(command))<0)return;
    Con_Printf("Teleport: %s\n",p.name);
    Cbuf_AddText(command);
}
static void closed(void *ctx){
    (void)ctx;AW_TpNamesClose(&names);rows=0;
    if(names_file)fclose(names_file);
    names_file=NULL;
}
static int whole_fits(long size){
#ifdef AMIGA
    if((long)AvailMem(MEMF_FAST|MEMF_LARGEST)<size+LOWMEM_SPARE)return 0;
#endif
    (void)size;return !lowmem.value;
}
int AW_TpPlacesOpen(void){
    FILE *f=NULL;long size,base;aw_listbox_spec_t s;int whole;
    if(AW_ListBoxActive())return 1;
    size=COM_FOpenFile((char *)names_path,&f);
    if(size<AW_TPN_HEADER || !f){
        if(f)fclose(f);
        Con_DPrintf("Teleport list: %s not on this disk\n",names_path);
        return 0;
    }
    whole=whole_fits(size);
    base=ftell(f);
    if((rows=AW_TpNamesOpen(&names,f,base,size,whole))<1 && whole)
        rows=AW_TpNamesOpen(&names,f,base,size,whole=0);       /* the block did not fit after all: paged */
    if(rows<1){
        fclose(f);Con_Printf("Teleport list: %s is not AWTN or there is not enough memory\n",names_path);return 0;
    }
    if(whole)fclose(f);
    else {names_file=f;Con_Printf("Teleport list: low memory, the names are read from the disk page by page.\n");}
    memset(&s,0,sizeof(s));
    s.title="Teleport to a place, room or being";s.count=(int)rows;s.label=label;s.chosen=chosen;s.closed=closed;
    s.category_names=category_names;s.categories=AW_TP_CATS;s.category=category;
    if(!AW_ListBoxOpen(&s)){closed(NULL);return 0;}
    Con_DPrintf("Teleport list: %ld rows, %ld bytes held while open%s\n",rows,AW_TpNamesHeld(&names),
        whole?"":" (paged)");
    return 1;
}
/* dbg tp TEXT (DBG-TP-EXPANSION-ARRIVALS-66): the list's row TEXT names, read from the names list row by row (nothing
 * held), and chosen as in the box; several rows: how many and the first names, the player stays where he is */
int AW_TpPlacesFind(const char *text){
    FILE *f=NULL;long size,row,matches=0,listed;char list[160];const char *p;
    size=COM_FOpenFile((char *)names_path,&f);
    if(size<AW_TPN_HEADER || !f){if(f)fclose(f);return 0;}
    row=AW_TpNamesFind(f,ftell(f),size,text,&matches,list,sizeof(list));
    fclose(f);
    if(row>=0){chosen(NULL,(int)row);return 1;}
    if(row==-2){
        for(listed=list[0]?1:0,p=list;*p;p++)if(*p==';')listed++;
        Con_Printf("dbg tp: %ld places hold \"%s\": %s%s. Type more of the name, or dbg tp alone for the list.\n",
            matches,text,list,listed<matches?(listed?"; ...":"..."):"");
        return 1;
    }
    return 0;
}
/* ------------------------------------------------------------------------ beings (DBG-TP-TO-NPC-66) */
#define BEING_WAIT 3.0       /* seconds the arrival looks for a being that has not joined the scene yet */
#define BEING_LIFT 8         /* the standing box beside it is tried this far over the being's floor, then set down */
#define TPID_TALK_REACH 72   /* dbg tp id: a person's or creature's use reach (aw_scene.c AW_NPCTarget) */
static struct {
    int active;
    char id[AW_TP_ID],map[AW_TP_MAP],name[AW_TP_NAME];
    float point[3];          /* the being's placed point: room map units, or global units outdoors */
    double until;            /* waiting for the being to join (sv.time it ends); 0: not waiting */
    char scene[sizeof(sv.name)];   /* the scene it waits in */
} want;
/* dbg tp id (DBG-TP-TARGET-SCRIPT-73): the target of the command, from the asking to the end of its words */
enum {TPID_GOING=1,TPID_ARRIVED,TPID_USED};
static struct {
    int active,stage,options,kind,layer,object;
    int maprow;              /* no row of the id table: the loaded map's own placement (AW_TpMapRow) */
    long copy,copies;
    unsigned long reference;
    char id[AW_TP_ID],label[AW_TP_NAME];
    float point[3];          /* the placement: the room's map units, or the original's global units outdoors */
    char map[AW_TP_MAP];     /* its room's map ("": outdoors) */
    float angles[2];         /* the view it was given: pitch, yaw */
    double at;               /* realtime of the arrival, then of the use */
    int focus;               /* the frame's focus just before the use (aw_activate.h AW_FOCUS_*) */
    char focus_name[AW_TP_NAME];
    char scene[sizeof(sv.name)];
} tpid;
static int tpid_calling;    /* tp_id_command is the caller of AW_TpBeingGo (any other caller drops a target left over) */
static unsigned long tpid_runs;   /* dbg tp id commands run so far (dbg goto's teleport waits for its own, aw_interact.c) */
/* DBG-INTERACT-ROUTES-73 (aw_interact.c): 1 while a dbg tp id is on its way (its scene loading, its being awaited: the
 * arrival still wanted); *RUNS the count of dbg tp id commands run so far. Declared here and by its caller. */
int AW_TpIdBusy(unsigned long *runs);
int AW_TpIdBusy(unsigned long *runs){
    if(runs)*runs=tpid_runs;
    return tpid.active && tpid.stage==TPID_GOING && want.active;
}
static void tpid_beside(edict_t *p,edict_t *being,const float *spot);
static void tpid_being_near(edict_t *p,edict_t *being);
static void tpid_object(edict_t *p);
struct tpid_box_s;
static void tpid_arrived(edict_t *p,const float *centre,float half_width,const struct tpid_box_s *box,int measured);
static void tpid_tick(void);

int AW_CombatSlotState(edict_t *e,float *health);   /* aw_combat.c: 0 not fighting, 1 fighting, 2 dead */
static const char *edict_id(edict_t *e){
    eval_t *v=GetEdictFieldValue(e,"aw_source_id");
    return v && v->string?pr_strings+v->string:"";
}
/* DBG-TP-BEING-RESIDENT-NOT-FOUND-69: a person or creature of the scene that is alive. Never its edict health: that is
 * 0 for every living placed actor (world.qc aw_npc sets none). The actor classes (aw_npc, aw_creature; an authored
 * body, aw_corpse, is no being), alive as aw_actorhealth.c reads it (its fight, else its record: a body a fight left,
 * a saved death laid down again, a death a script gave it are dead; ACTOR-HEALTH-STATES-74). */
static int live_actor(edict_t *e){
    const char *c;
    if(e->free || !e->v.classname)return 0;
    c=pr_strings+e->v.classname;
    if(strcmp(c,"aw_npc") && strcmp(c,"aw_creature"))return 0;
    return !AW_ActorIsDead(e);
}
static edict_t *player(void){
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict)return NULL;
    return svs.clients[0].edict;
}
/* The live being: an actor of the loaded scene with the record id, the one nearest NEAR (any when NEAR is NULL). */
static edict_t *live_being(const char *id,const float *near){
    int i;edict_t *e,*best=NULL;float d,bd=0;vec3_t delta;
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(!live_actor(e) || Q_strcasecmp((char *)edict_id(e),(char *)id))continue;
        if(!near)return e;
        VectorSubtract(e->v.origin,near,delta);delta[2]=0;d=DotProduct(delta,delta);
        if(!best || d<bd){best=e;bd=d;}
    }
    return best;
}
/* DBG-FACETRACK-73 (aw_facetrack.c): the same lookups for dbg facetrack: a live being of the scene by its record id (the
 * nearest NEAR), whether an edict is one, and a teleport list's name read as a being's record id (1, ID filled; 0 not a
 * being's row, -2 several rows hold the name, -1 none) */
edict_t *AW_TpLiveBeing(const char *id,const float *near){return live_being(id,near);}
int AW_TpLiveActor(edict_t *e){return e && live_actor(e);}
int AW_TpNameToId(const char *text,char *id,int size){
    FILE *f=NULL;long size_file,row,matches=0;char list[160];aw_tp_place_t p;
    size_file=COM_FOpenFile((char *)names_path,&f);
    if(size_file<AW_TPN_HEADER || !f){if(f)fclose(f);return -1;}
    row=AW_TpNamesFind(f,ftell(f),size_file,text,&matches,list,sizeof(list));
    fclose(f);
    if(row==-2)return -2;
    if(row<0 || !details((int)row,&p) || !(p.flags&AW_TP_BEING) || !p.id[0])return row<0?-1:0;
    Q_snprintf(id,size,"%s",p.id);
    return 1;
}
int AW_TpWholeFits(long size){return whole_fits(size);}
/* A spot for the player's hull beside BEING that is free (no wall, table or actor) and has a floor below it. */
typedef struct {edict_t *p,*being;} spot_ctx_t;
/* the player's hull at POINT: free of the map and every actor, the way from the being open (never through a wall),
 * a floor within 64 units below the being's; OUT the standing point. The box stands on the being's floor as a room
 * arrival does (AW_TpBeingArrival: its bottom at the being's feet), BEING_LIFT over it, then is set down on the floor
 * (DBG-TP-BEING-RESIDENT-NOT-FOUND-69: the height was the being's minus the player's box, its bottom 32 units in the
 * floor, never free; a being placed a little in its floor, as Vivec is, needs the lift too). */
static int hull_free(void *ctx,const float *point,float *out){
    spot_ctx_t *c=(spot_ctx_t *)ctx;edict_t *p=c->p;vec3_t cand,down,centre,feet;trace_t t;
    VectorCopy(c->being->v.origin,centre);
    feet[0]=point[0];feet[1]=point[1];feet[2]=centre[2]+c->being->v.mins[2];
    AW_TpBeingArrival(feet,p->v.mins[2],cand);
    cand[2]+=BEING_LIFT;
    /* the player's own box (tests/test_engine_hulls.py: an entity's own box, named as one) */
    t=SV_Move(cand,p->v.mins,p->v.maxs,cand,MOVE_NORMAL,p);
    if(t.startsolid || t.allsolid)return 0;
    t=SV_Move(centre,vec3_origin,vec3_origin,cand,MOVE_NOMONSTERS,c->being);
    if(t.fraction<1)return 0;
    VectorCopy(cand,down);down[2]-=64+BEING_LIFT;
    t=SV_Move(cand,p->v.mins,p->v.maxs,down,MOVE_NORMAL,p);
    if(t.allsolid || t.fraction>=1)return 0;
    VectorCopy(t.endpos,out);
    /* dbg tp id: within the talk reach of the middle of its box (aw_scene.c AW_NPCTarget, TPID_TALK_REACH) */
    if(tpid.active){
        vec3_t eye,middle;float half=c->being->v.maxs[0]>c->being->v.maxs[1]?c->being->v.maxs[0]:c->being->v.maxs[1];
        VectorCopy(out,eye);eye[2]+=p->v.view_ofs[2];
        VectorCopy(centre,middle);middle[2]+=(c->being->v.mins[2]+c->being->v.maxs[2])*.5f;
        if(AW_TpReach(eye,middle,half)>TPID_TALK_REACH-4)return 0;
    }
    return 1;
}
static int free_spot(edict_t *p,edict_t *being,vec3_t out){
    spot_ctx_t c;float radius;
    c.p=p;c.being=being;
    radius=(being->v.maxs[0]>being->v.maxs[1]?being->v.maxs[0]:being->v.maxs[1])+p->v.maxs[0]+8;
    if(radius<40)radius=40;
    return AW_TpPickSpot(being->v.origin,p->v.origin,radius,hull_free,&c,out)>0;
}
static int place_beside(edict_t *p,edict_t *being){
    vec3_t spot;
    if(!free_spot(p,being,spot)){
        Con_Printf("Teleport: no free spot beside %s; you stand where the teleport put you.\n",want.name);
        if(tpid.active)tpid_being_near(p,being);   /* dbg tp id: a spot in reach of its middle, else turned to it */
        return 0;
    }
    VectorCopy(spot,p->v.origin);VectorCopy(spot,p->v.oldorigin);VectorCopy(vec3_origin,p->v.velocity);
    p->v.angles[0]=0;p->v.angles[1]=AW_TpFacingYaw(spot,being->v.origin);p->v.angles[2]=0;
    if(tpid.active)tpid_beside(p,being,spot);   /* dbg tp id: the view tilted to the middle of its box too */
    VectorCopy(p->v.angles,p->v.v_angle);p->v.fixangle=1;
    SV_LinkEdict(p,false);
    Con_Printf("Teleport: beside %s (%ld %ld %ld)\n",want.name,(long)spot[0],(long)spot[1],(long)spot[2]);
    if(tpid.active){
        vec3_t middle;float half=being->v.maxs[0]>being->v.maxs[1]?being->v.maxs[0]:being->v.maxs[1];
        VectorCopy(being->v.origin,middle);middle[2]+=(being->v.mins[2]+being->v.maxs[2])*.5f;
        tpid_arrived(p,middle,half,NULL,1);
    }
    return 1;
}
/* one look for the being in the loaded scene: beside it when it is here (1); LAST: the wait is over, said so (1) */
static int being_look(edict_t *p,int last){
    edict_t *being=live_being(want.id,p->v.origin);
    if(being){want.active=0;want.until=0;place_beside(p,being);return 1;}
    if(!last)return 0;
    want.active=0;want.until=0;
    Con_Printf("Teleport: %s is not in this scene now; you stand at its place.\n",want.name);
    if(tpid.active){tpid.object=1;tpid_object(p);}   /* dbg tp id: in reach of its placed point, as an object */
    return 1;
}
void AW_TpBeingArrive(void){
    edict_t *p=player();
    if(!want.active || !p || want.until>0)return;   /* waiting already: the tick looks (being_tick) */
    if(AW_SceneStarting())return;           /* the load is still on: the spawn calls again */
    if(tpid.active && tpid.object){want.active=0;tpid_object(p);return;}   /* dbg tp id: an object's arrival */
    if(being_look(p,0))return;
    /* not here yet: outdoors the scene's actors join after the arrival (aw_actors.c SpawnQueued), so it is looked for
     * each frame for BEING_WAIT seconds, in this scene only */
    want.until=sv.time+BEING_WAIT;
    Q_snprintf(want.scene,sizeof(want.scene),"%s",sv.name);
}
/* every frame (aw_scene.c AW_SceneTick): nothing unless an arrival waits for its being, then one pass over the edicts */
static void being_tick(void){
    edict_t *p;
    tpid_tick();                            /* dbg tp id: its words after the arrival (nothing when none waits) */
    if(!want.active || !(want.until>0) || AW_SceneStarting())return;
    if(!(p=player()) || strcmp(sv.name,want.scene)){want.active=0;want.until=0;return;}   /* left the scene: dropped */
    being_look(p,sv.time>=want.until);
}
static void arrive_command(void){AW_TpBeingArrive();}
/* the nearest placement of a common kind: in the loaded room first, then outdoors nearest the player (in a room:
 * the first outdoor one) */
static int nearest_kind(const char *kind,aw_tp_place_t *out){
    FILE *f=NULL;long size,n,i;unsigned char *data;aw_tp_place_t r;char name[MAX_QPATH];edict_t *p=player();
    float here[3],d,bd=0;int found=0,have_here,best_room=0;
    Q_snprintf(name,sizeof(name),"tpk/%s.tpk",kind);
    size=COM_FOpenFile(name,&f);
    if(size<AW_TPK_HEADER || size>65536L*AW_TPK_ROW || !f){if(f)fclose(f);return 0;}
    if(!(data=(unsigned char *)AW_TryMalloc((unsigned long)size))){fclose(f);return 0;}
    n=(long)fread(data,1,(size_t)size,f)==size?AW_TpKindRows(data,size):-1;
    fclose(f);
    have_here=p && AW_WorldToSource(sv.name,p->v.origin,here);
    for(i=0;i<n;i++){
        AW_TpKindRow(data,i,&r);
        if(r.map[0]){
            if(p && !strcmp(r.map,sv.name)){
                d=(r.x-p->v.origin[0])*(r.x-p->v.origin[0])+(r.y-p->v.origin[1])*(r.y-p->v.origin[1]);
                if(!best_room || d<bd){*out=r;bd=d;best_room=found=1;}
            }
            continue;
        }
        if(best_room)continue;
        d=have_here?((float)r.x-here[0])*((float)r.x-here[0])+((float)r.y-here[1])*((float)r.y-here[1]):0;
        if(!found || d<bd){*out=r;bd=d;found=1;}
    }
    if(!found && n>0)AW_TpKindRow(data,0,out);   /* only rooms elsewhere: the first */
    free(data);
    return found || n>0;
}
/* DBG-TP-ID-NO-FLOOR-STAIRS-73: a being of the loaded exterior far from the player (over BEING_NEAR) with no free spot
 * beside it from where he stands. The exterior's collision is linked near the player only (chim_chunks.c Linkable:
 * active, grafted, within the efrag horizon), so on the v0.0.73-dev6 image every one of the 48 spots beside a person
 * 1,823 units off had "no floor" and the player stayed where he was. He is teleported to where it stands now (LOCAL, the
 * original's units) and stood beside it on that arrival, as a row's teleport arrives: 1 so; 0 not (near, a free spot
 * from here, or no teleport there: beside it from here, as before). */
#define BEING_NEAR 512.0f
static int far_beside(edict_t *p,edict_t *being,const float *local){
    vec3_t delta,spot;float d;
    VectorSubtract(being->v.origin,p->v.origin,delta);delta[2]=0;d=(float)sqrt(DotProduct(delta,delta));
    if(d<=BEING_NEAR || free_spot(p,being,spot))return 0;
    VectorCopy(local,want.point);want.active=1;
    if(!AW_MapTeleportAt(local,1)){want.active=0;return 0;}
    Con_Printf("Teleport: %s stands %.0f units off, past the ground loaded round you: to where it stands now\n",
               want.name,d);
    Cbuf_AddText("aw_tp_being_arrive\n");   /* a teleport inside the loaded map: no spawn follows */
    return 1;
}
void AW_TpBeingGo(const aw_tp_place_t *row){
    aw_tp_place_t r=*row;edict_t *p=player(),*being;float point[3],here[3],local[3];
    if(!p){Con_Printf("dbg tp: start a game first.\n");return;}
    if(!tpid_calling)memset(&tpid,0,sizeof(tpid));   /* the list or dbg tp NAME: no dbg tp id target */
    if(r.flags&AW_TP_NEAREST){
        if(!nearest_kind(r.map,&r)){Con_Printf("Teleport: no %s on this disk.\n",row->name);return;}
    }
    memset(&want,0,sizeof(want));
    /* the same sizes as the row's, which always end in a NUL (AW_TpPlacesRow, AW_TpKindRow) */
    memcpy(want.id,r.id,sizeof(want.id));memcpy(want.map,r.map,sizeof(want.map));
    memcpy(want.name,row->name,sizeof(want.name));
    point[0]=(float)r.x;point[1]=(float)r.y;point[2]=(float)r.z;VectorCopy(point,want.point);
    Con_Printf("Teleport: %s\n",row->name);
    AW_DebugUse(AW_DEBUG_USE_TELEPORT);   /* SAVE-ANCESTRY-75: the debug-use mark */
    /* loaded already: where it stands now (a walker), no load */
    if(r.map[0] && !strcmp(r.map,sv.name) && (being=live_being(r.id,point))!=NULL){place_beside(p,being);return;}
    if(!r.map[0] && AW_WorldToSource(sv.name,p->v.origin,here)){
        int i;edict_t *e;
        for(i=1;i<sv.num_edicts;i++){
            e=EDICT_NUM(i);
            if(!live_actor(e) || Q_strcasecmp((char *)edict_id(e),r.id) ||
               !AW_WorldToSource(sv.name,e->v.origin,local))continue;
            if(fabs(local[0]-point[0])<2048 && fabs(local[1]-point[1])<2048){
                if(!far_beside(p,e,local))place_beside(p,e);   /* far with no spot from here: to it, then beside */
                return;
            }
        }
    }
    want.active=1;
    if(r.map[0]){
        /* the room is loaded the way a door loads it, so the arrival is a door's: the player's origin over the
         * being's floor, never its feet (TP-BEING-TRIBUNAL-FALLS-THROUGH-67) */
        float arrival[3];
        AW_TpBeingArrival(point,p->v.mins[2],arrival);
        if(!AW_SceneLoadRoom(r.map,arrival,0)){
            want.active=0;Con_Printf("Teleport: %s's room is not on this disk.\n",row->name);
        }
        return;
    }
    if(!AW_MapTeleportAt(point,1)){
        want.active=0;Con_Printf("Teleport: no map on this disk holds %s.\n",row->name);return;
    }
    Cbuf_AddText("aw_tp_being_arrive\n");   /* a teleport inside the loaded map: no spawn follows */
}
/* DBG-TP-LORDVIVEC-69 (dbg tp lordvivec): a named place that is a being. Its row of tp-places.lut is found by the
 * record id, row by row (aw_listbox_rules.c AW_TpPlacesBeingRow: one row's bytes on the stack, nothing allocated, the
 * file closed before the teleport), and taken as the list's Beings row is: beside it, facing it. */
int AW_TpBeingByIdGo(const char *id){
    FILE *f=NULL;long size,row;aw_tp_place_t p;
    size=COM_FOpenFile((char *)path,&f);
    if(size<AW_TP_HEADER || !f){if(f)fclose(f);return 0;}
    row=AW_TpPlacesBeingRow(f,ftell(f),size,id,&p);
    fclose(f);
    if(row<0)return 0;
    AW_TpBeingGo(&p);
    return 1;
}
static void reset_being(int new_game){(void)new_game;memset(&want,0,sizeof(want));memset(&tpid,0,sizeof(tpid));}
/* ------------------------------------------------------------------------ dbg tp id (DBG-TP-TARGET-SCRIPT-73) */
float AW_ActivateDistance(void);    /* aw_inventory.c: the activation reach of a thing (the original's iMaxActivateDist) */
/* aw_placed.c (chim_room.c ChimRoom_RayRef): where a ray meets the drawn placement box of a room's REFERENCE, -1 none */
extern float (*aw_room_ray)(unsigned reference,const float *eye,const float *dir);
/* aw_inventory.c (INTERACT-AIMS-UNMEASURED-PLACED-POINT-74): the box the use key's focus tests for a placement; where a
 * ray meets the model the placed list draws for an item; the name of the placed row the focus aimed at */
int AW_PlacedBoxRef(unsigned reference,float centre[3],float axis[3][3]);
float AW_PlacedRayRef(unsigned reference,const float *eye,const float *dir);
const char *AW_PlacedAimName(void);
/* DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74: aw_scene.c, the frame's one focus as the use key finds it with the player
 * standing at ORIGIN and looking along ANGLES (its kind, -1 not readable now; the placement or person it holds), the
 * player and the frame's focus put back as they were; aw_inventory.c, 1 when the scene's focus rows hold REFERENCE */
int AW_SceneFocusFrom(const float *origin,const float *angles,unsigned *reference,edict_t **actor);
int AW_PlacedFocusHolds(unsigned reference);
int AW_DialWindowActive(void);int AW_MsgBoxActive(void);
static const char ids_path[]="tp-ids.lut";
#define TPID_LIST 24          /* copies listed at most; the rest are counted */
#define TPID_SETTLE 0.5       /* seconds (real time) from the arrival to the words after it */
#define TPID_VIEW_WAIT 3.0    /* a use waits this long for the client's view to be the one given */
#define TPID_KEYS_WAIT 60.0   /* a use waits this long for the game to get the keys (the console closed) */
#define TPID_REPORT 1.0       /* a use's result is read this long after it */
static const char *const tpid_kinds[AW_TPI_KINDS]={"thing","person","creature","container","door","activator","light",
                                                  "item","levelled spawn point"};
static const char *const tpid_layers[4]={"base game","Tribunal","Bloodmoon","another master"};
static const char *kind_word(int k){return k>=0 && k<AW_TPI_KINDS?tpid_kinds[k]:tpid_kinds[0];}
static const char *layer_word(int l){return l>=0 && l<4?tpid_layers[l]:tpid_layers[3];}
static const char *const focus_words[AW_FOCUS_KINDS]={"nothing","a person or creature","an item, plant or object",
                                                       "a load door","a hinged door"};
static const char *focus_word(int k){return k>=0 && k<AW_FOCUS_KINDS?focus_words[k]:"unknown";}
/* an angle in 0 to 359 */
static long deg(float yaw){
    while(yaw<0)yaw+=360;
    while(yaw>=360)yaw-=360;
    return (long)yaw;
}
/* a view as the debug HUD writes it (aw_hud.c compass_heading and its LOCAL XYZ row: +Y is north, yaw 0 points east;
 * the tilt P positive looking down): "W 270 P:19" */
static const char *const compass_words[8]={"N","NE","E","SE","S","SW","W","NW"};
static void view_words(const float *angles,char *out,int size){
    long heading=deg(90-angles[1]);
    Q_snprintf(out,size,"%s %03ld P:%ld",compass_words[((heading+22)/45)&7],heading,(long)angles[0]);
}
/* the view from the standing spot SPOT beside BEING turned and tilted to the middle of its box */
static void tpid_beside(edict_t *p,edict_t *being,const float *spot){
    vec3_t eye,middle;
    VectorCopy(spot,eye);eye[2]+=p->v.view_ofs[2];
    VectorCopy(being->v.origin,middle);middle[2]+=(being->v.mins[2]+being->v.maxs[2])*.5f;
    p->v.angles[0]=AW_TpPitch(eye,middle);p->v.angles[1]=AW_TpFacingYaw(eye,middle);
}
/* the view from where P stands turned and tilted to CENTRE, sent to the client */
static void tpid_turn(edict_t *p,const float *centre){
    vec3_t eye;
    VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2];
    p->v.angles[0]=AW_TpPitch(eye,centre);p->v.angles[1]=AW_TpFacingYaw(eye,centre);p->v.angles[2]=0;
    VectorCopy(p->v.angles,p->v.v_angle);p->v.fixangle=1;
}
/* the object's placed point in the running map's units: its room's (that room loaded), else converted from global */
static int tpid_point(float *out){
    if(tpid.map[0]){
        if(strcmp(tpid.map,sv.name))return 0;
        VectorCopy(tpid.point,out);return 1;
    }
    return AW_SourceToWorld(sv.name,tpid.point,out);
}
/* An object's box (INTERACT-AIMS-UNMEASURED-PLACED-POINT-74, BAR-FLAP-MELDOR-NO-FOCUS-74), in the running map's units:
 * its middle and three half axes (aw_listbox.h AW_BoxAim), and what it was read from. */
enum {TPID_BOX_NONE,TPID_BOX_FOCUS,TPID_BOX_ROOM,TPID_BOX_PLACED,TPID_BOX_MAP,TPID_BOX_LEAF,TPID_BOX_KINDS};
typedef struct tpid_box_s {float centre[3],axis[3][3];int from;} tpid_box_t;
static const char *const tpid_box_words[TPID_BOX_KINDS]={"","the use key's own box","its room placement","its drawn model",
                                                        "its map placement's drawn box","its leaf as it stands now"};
/* A drawn shape measured by rays (PLACED 0: its room's placement box, aw_room_ray; 1: the model the placed list draws,
 * AW_PlacedRayRef): the ray down and up through the placed point give its top and bottom, then the rays along x and y
 * through the middle height its sides. 0 when one misses (not drawn so, a point outside its own box). */
static int measure_rays(int placed,unsigned long reference,const float *point,float *lo,float *hi){
    static const int axes[3]={2,0,1};
    vec3_t eye,dir,at;float d;int a,k,s;
    if(!placed && !aw_room_ray)return 0;
    VectorCopy(point,at);
    for(a=0;a<3;a++){
        k=axes[a];
        for(s=0;s<2;s++){
            VectorCopy(at,eye);dir[0]=dir[1]=dir[2]=0;
            eye[k]+=s?256:-256;dir[k]=s?-1.0f:1.0f;
            d=placed?AW_PlacedRayRef((unsigned)reference,eye,dir):aw_room_ray((unsigned)reference,eye,dir);
            if(d<0)return 0;
            if(s)hi[k]=eye[k]-d;else lo[k]=eye[k]+d;
        }
        if(hi[k]<lo[k])return 0;
        at[k]=(lo[k]+hi[k])*.5f;            /* the sides are looked for at the middle height */
    }
    return 1;
}
/* Placement REFERENCE of map MAP ("" outdoors) at POINT measured, in this order: the box the use key's focus itself
 * tests (a named activator's in a room as outdoors, an exterior container's: AW_PlacedBoxRef; a mover's room placement
 * box is the one its room grows round its hinge to hold every pose, chim_room.c, never the flap the focus meets), its
 * room's drawn placement box, the model the placed list draws for it; for dbg tp id ref's placement of the map's own
 * (no row of the id table: a static outdoors), last, its record's drawn box (AW_TpMapBox; DBG-GOTO-REF-ONLY-TP-IDS-
 * PLACEMENTS-76). 0 none of them: then it is aimed at its placed point. Before, only a room's placement box was asked
 * and nothing outdoors. A hinged door first, by its leaf as it stands now (AW_HingedDoorBox,
 * DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74): its room placement's box is the square round its hinge that holds every pose. */
static int measure_box(const char *map,unsigned long reference,const float *point,tpid_box_t *box){
    float lo[3],hi[3];
    box->from=TPID_BOX_NONE;
    if(!reference)return 0;
    if(AW_HingedDoorBox((unsigned)reference,box->centre,box->axis)){box->from=TPID_BOX_LEAF;return 1;}
    if(AW_PlacedBoxRef((unsigned)reference,box->centre,box->axis)){box->from=TPID_BOX_FOCUS;return 1;}
    if(map[0] && measure_rays(0,reference,point,lo,hi))box->from=TPID_BOX_ROOM;
    else if(measure_rays(1,reference,point,lo,hi))box->from=TPID_BOX_PLACED;
    else if(tpid.maprow && reference==tpid.reference && AW_TpMapBox(reference,lo,hi))box->from=TPID_BOX_MAP;
    else return 0;
    AW_BoxFromBounds(lo,hi,box->centre,box->axis);
    return 1;
}
/* DBG-FACETRACK-73 (aw_facetrack.c): the same measure of placement REFERENCE of map MAP ("" outdoors) at POINT, for dbg
 * facetrack's framing of an object: its box's middle and upright extent */
int AW_TpIdMeasure(const char *map,unsigned long reference,const float *point,float *centre,float *half_width,
                   float *half_height){
    tpid_box_t box;
    if(!measure_box(map,reference,point,&box))return 0;
    VectorCopy(box.centre,centre);AW_BoxExtent((const float (*)[3])box.axis,half_width,half_height);
    return 1;
}
/* The aim point on BOX from EYE and the distance the use key's focus measures to it (AW_BoxAim); without a box, CENTRE
 * and the reach of a thing whose sides stand HALF_WIDTH from it (a being's box, a placed point) */
static float tpid_aim(const tpid_box_t *box,const float *eye,const float *centre,float half_width,float *aim){
    if(box)return AW_BoxAim(eye,box->centre,(const float (*)[3])box->axis,aim);
    VectorCopy(centre,aim);
    return AW_TpReach(eye,centre,half_width);
}
/* The standing spot at CAND for an object whose middle is CENTRE: the player's box free there (its bottom tried over the
 * object's top, then at its middle), set down on a floor he can stand on (the map's, never a being or a thing: those
 * count as no floor) within reach of it, the eye within the
 * activation reach of the object (of its box BOX: the box's point nearest the eye, tpid_aim) and the line from the eye
 * to that point clear (a hit within the object's own box is the object); with FOCUS (tpid_focus_rule) the use key's own
 * focus from there, turned and tilted to that point, the object (tpid_focus_here). OUT the standing point, AIM the point
 * faced. A person's or creature's reach is the talk reach. 1 found; 0 not, with *WHY the furthest test it passed
 * (TPID_SPOT_*: the box was not free at either height, no floor, out of reach, a thing between, the focus another's). */
enum {TPID_SPOT_BOX,TPID_SPOT_FLOOR,TPID_SPOT_REACH,TPID_SPOT_LINE,TPID_SPOT_FOCUS,TPID_SPOT_WHYS};
/* DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74: the spot search's use key focus: the kind of the last focus that was not
 * the object (AW_FOCUS_*), and how many spots took the line test alone because no focus could be read */
static struct {int last,unread;} tpid_focus;
/* Whether the use key can aim at the object in this scene, so its standing spot must give that focus: a placement the
 * scene's focus rows hold (an item, a container, a plant, a named activator: aw_inventory.c placed_target's rows), by
 * its reference or its other numbering (aw_interact_rules.c AW_InteractRefOther). Never a person or creature (one not
 * in its scene is stood in reach of its placed point), a door (a room's hinged doors join the focus only after the
 * room's arrival, which this one runs in), a static or a light the rows do not hold: those keep the line test alone. */
static int tpid_focus_rule(void){
    unsigned long other;
    if(!tpid.object || !tpid.reference || tpid.kind==AW_TPI_PERSON || tpid.kind==AW_TPI_CREATURE ||
       tpid.kind==AW_TPI_DOOR)return 0;
    other=AW_InteractRefOther(tpid.reference);
    return AW_PlacedFocusHolds((unsigned)tpid.reference) || (other!=tpid.reference && AW_PlacedFocusHolds((unsigned)other));
}
/* The use key's focus from the standing point SPOT (its eye EYE) with the view the arrival gives it, turned and tilted
 * to AIM (tpid_turn): 1 the object (its placed row, by its reference, as dbg interact judges it: aw_interact.c
 * face_frame), 0 something else or nothing (its kind kept in tpid_focus.last). No focus to read (no game client now):
 * 1, the line test alone, counted. */
static int tpid_focus_here(const float *spot,const float *eye,const float *aim){
    float angles[2];unsigned ref=0;int kind;unsigned long other=AW_InteractRefOther(tpid.reference);
    angles[0]=AW_TpPitch(eye,aim);angles[1]=AW_TpFacingYaw(eye,aim);
    kind=AW_SceneFocusFrom(spot,angles,&ref,NULL);
    if(kind<0){tpid_focus.unread++;return 1;}
    if(kind==AW_FOCUS_THING && ref && ((unsigned long)ref==tpid.reference || (unsigned long)ref==other))return 1;
    tpid_focus.last=kind;
    return 0;
}
/* DBG-TP-DOOR-REACH-MISMATCH-74: the use key's own reach for the target, the one dbg interact judges by (aw_interact.h
 * AW_InteractUseReach): a person's or creature's the talk reach, a door's the door focus reach (56), anything else the
 * activation distance (48). Before, a door was stood and reported in the 48 of a thing while dbg interact took 56. */
static float tpid_reach(void){
    return AW_InteractUseReach(!tpid.object,tpid.object && tpid.kind==AW_TPI_DOOR,AW_ActivateDistance());
}
static int tpid_spot(edict_t *p,const tpid_box_t *box,const float *centre,float half_width,float half_height,int measured,
                     int focus,const float *cand,float *out,float *aim,int *why){
    vec3_t start,down,eye,to;trace_t t;float reach,allow,dist,in;int b;
    reach=tpid_reach();
    *why=TPID_SPOT_BOX;
    for(b=0;b<2;b++){
        start[0]=cand[0];start[1]=cand[1];start[2]=centre[2]+(b?0:half_height+4)-p->v.mins[2];
        t=SV_Move(start,p->v.mins,p->v.maxs,start,MOVE_NORMAL,p);
        if(t.startsolid || t.allsolid)continue;
        VectorCopy(start,down);down[2]-=160+2*half_height;
        t=SV_Move(start,p->v.mins,p->v.maxs,down,MOVE_NORMAL,p);
        if(*why<TPID_SPOT_FLOOR)*why=TPID_SPOT_FLOOR;
        if(t.allsolid || t.fraction>=1 || t.plane.normal[2]<.7f)continue;   /* no floor, or too steep to stand on */
        /* the map's floor only, never a being's back or a thing's top (session r2-g17421: mudcrab 9 in the water, the
         * player set down on its shell, then dropped into the water when it moved): the world or a brush model */
        if(t.ent && t.ent!=sv.edicts && t.ent->v.solid!=SOLID_BSP)continue;
        VectorCopy(t.endpos,eye);eye[2]+=p->v.view_ofs[2];
        if(*why<TPID_SPOT_REACH)*why=TPID_SPOT_REACH;
        if((in=tpid_aim(box,eye,centre,half_width,aim))>reach-4)continue;
        VectorCopy(aim,to);
        t=SV_Move(eye,vec3_origin,vec3_origin,to,MOVE_NOMONSTERS,p);
        VectorSubtract(to,eye,to);dist=(float)sqrt(DotProduct(to,to));
        allow=measured?(half_width>half_height?half_width:half_height)+6:12;
        if(box && dist-in+6>allow)allow=dist-in+6;           /* the aim lies that far inside the box */
        if(*why<TPID_SPOT_LINE)*why=TPID_SPOT_LINE;
        if(t.fraction<1 && (1-t.fraction)*dist>allow)continue;   /* a wall or another thing between */
        VectorCopy(eye,out);out[2]-=p->v.view_ofs[2];
        /* DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74: that line allows a hit within the object's box size before the aim
         * point, so a table top under a book or an urn beside a scroll passed it; the use key's own focus decides */
        if(focus && !tpid_focus_here(out,eye,aim)){*why=TPID_SPOT_FOCUS;continue;}
        return 1;
    }
    return 0;
}
/* A standing spot in reach of CENTRE (of BOX when it has one), tried on three rings of 16 around it (tpid_spot; with
 * FOCUS only where the use key's focus is the object): 1 and the player stands there, turned and tilted to the aim
 * point (the spots passed over for another focus counted first); 0 (nothing moved) with the count of the spots each
 * test turned down said on the console, and the view turned and tilted to the aim point from where he stands. */
static int tpid_near(edict_t *p,const tpid_box_t *box,const float *centre,float half_width,float half_height,int measured,
                     int focus){
    vec3_t cand,spot,aim,eye;float radius[3];int r,i,why,whys[TPID_SPOT_WHYS];
    radius[0]=half_width+20;radius[1]=half_width+12;radius[2]=half_width+30;
    memset(whys,0,sizeof(whys));memset(&tpid_focus,0,sizeof(tpid_focus));
    for(r=0;r<3;r++)
        for(i=0;i<16;i++){
            AW_TpSpotCandidate(centre,p->v.origin,radius[r],i,cand);
            if(!tpid_spot(p,box,centre,half_width,half_height,measured,focus,cand,spot,aim,&why)){whys[why]++;continue;}
            if(whys[TPID_SPOT_FOCUS])
                Con_Printf("dbg tp id: %d spot%s in reach with a clear line passed over: the use key's focus there is not "
                           "%s (the last: %s)\n",whys[TPID_SPOT_FOCUS],whys[TPID_SPOT_FOCUS]==1?"":"s",tpid.label,
                           focus_word(tpid_focus.last));
            if(tpid_focus.unread)
                Con_Printf("dbg tp id: the use key's focus could not be read now; the spot is taken by the line test alone\n");
            VectorCopy(spot,p->v.origin);VectorCopy(spot,p->v.oldorigin);VectorCopy(vec3_origin,p->v.velocity);
            tpid_turn(p,aim);
            SV_LinkEdict(p,false);
            Con_Printf("Teleport: in reach of %s (%ld %ld %ld)\n",tpid.label,(long)spot[0],(long)spot[1],(long)spot[2]);
            return 1;
        }
    {char focused[64];
     focused[0]=0;   /* the count of the spots passed over for another focus: only where that rule applies */
     if(focus)Q_snprintf(focused,sizeof(focused),", %d where the use key's focus is something else",whys[TPID_SPOT_FOCUS]);
     Con_Printf("dbg tp id: no standing spot within reach of %s with a clear line to it (of 48 tried: %d in a wall or a "
                "thing, %d with no floor to stand on, %d out of reach, %d with something between%s); turned to it from "
                "where you stand.\n",tpid.label,whys[TPID_SPOT_BOX],whys[TPID_SPOT_FLOOR],whys[TPID_SPOT_REACH],
                whys[TPID_SPOT_LINE],focused);
     if(focus && whys[TPID_SPOT_FOCUS])
         Con_Printf("dbg tp id: the use key's focus from the last spot passed over: %s\n",focus_word(tpid_focus.last));}
    VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2];
    tpid_aim(box,eye,centre,half_width,aim);
    tpid_turn(p,aim);
    SV_LinkEdict(p,false);
    return 0;
}
/* An object's arrival (and a being that is not in its scene): within reach of its box, facing and tilted to the box's
 * point nearest the eye (a small one's middle); with no box, its placed point */
static void tpid_object(edict_t *p){
    vec3_t point,centre;float hw=0,hh=0;int measured;tpid_box_t box;
    if(!tpid_point(point)){
        Con_Printf("dbg tp id: %s has no point in %s; you stand where the teleport put you.\n",tpid.label,sv.name);
        tpid_arrived(p,NULL,0,NULL,0);return;
    }
    measured=measure_box(tpid.map,tpid.reference,point,&box);
    if(measured){VectorCopy(box.centre,centre);AW_BoxExtent((const float (*)[3])box.axis,&hw,&hh);}
    else VectorCopy(point,centre);
    tpid_near(p,measured?&box:NULL,centre,hw,hh,measured,tpid_focus_rule());
    tpid_arrived(p,centre,hw,measured?&box:NULL,measured);
}
/* A being with no free spot beside it (place_beside): a spot in reach of the middle of its box, as an object's, else
 * turned and tilted to that middle from where the player stands */
static void tpid_being_near(edict_t *p,edict_t *being){
    vec3_t middle;float half=being->v.maxs[0]>being->v.maxs[1]?being->v.maxs[0]:being->v.maxs[1];
    VectorCopy(being->v.origin,middle);middle[2]+=(being->v.mins[2]+being->v.maxs[2])*.5f;
    tpid_near(p,NULL,middle,half,(being->v.maxs[2]-being->v.mins[2])*.5f,1,0);   /* the talk reach rule alone */
    tpid_arrived(p,middle,half,NULL,1);
}
/* Where the player stands, as the debug HUD says it (map, Interior or Exterior, the layer, the cell, the points, the
 * view as its LOCAL XYZ row writes it: compass point, heading, tilt P positive looking down), and what he faces; then
 * god and vanish. The view is the one the server holds for him (v_angle: the one given, or his own when none was). */
static void tpid_arrived(edict_t *p,const float *centre,float half_width,const tpid_box_t *box,int measured){
    long cx=0,cy=0;char cell[64],view[24],from[64];const char *region=NULL;vec3_t g,eye,aim;int where;float in;
    tpid.stage=TPID_ARRIVED;tpid.at=realtime;tpid.angles[0]=p->v.v_angle[0];tpid.angles[1]=p->v.v_angle[1];
    view_words(p->v.v_angle,view,sizeof(view));
    Q_snprintf(tpid.scene,sizeof(tpid.scene),"%s",sv.name);
    where=AW_HudPlayerCell(&cx,&cy,cell,sizeof(cell),&region);
    if(where==1 && AW_WorldToSource(sv.name,p->v.origin,g))
        Con_Printf("dbg tp id: at %s: map %s, Exterior, %s, cell %ld,%ld (%s), local %ld %ld %ld, global %ld %ld %ld, "
                   "facing %s\n",tpid.label,sv.name,layer_word(tpid.layer),cx,cy,region?region:"region unknown",
                   (long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2],(long)g[0],(long)g[1],(long)g[2],view);
    else
        Con_Printf("dbg tp id: at %s: map %s, Interior, %s, cell \"%s\", local %ld %ld %ld, facing %s\n",
                   tpid.label,sv.name,layer_word(tpid.layer),where==2?cell:"unknown",(long)p->v.origin[0],
                   (long)p->v.origin[1],(long)p->v.origin[2],view);
    if(centre){
        int being=!tpid.object;
        VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2];
        /* the point faced (a box's nearest point, tpid_aim) and where the line to it enters the box */
        in=tpid_aim(box,eye,centre,half_width,aim);
        if(box)Q_snprintf(from,sizeof(from),"; the box: %s",
                          tpid_box_words[box->from>=0 && box->from<TPID_BOX_KINDS?box->from:TPID_BOX_NONE]);
        else from[0]=0;
        Con_Printf("dbg tp id: facing %s %s (reference %lu, %s) at %ld %ld %ld, %.1f from the eye (%s reach %.0f)%s%s\n",
                   kind_word(tpid.kind),tpid.id,tpid.reference,measured?"its box measured":"its placed point",
                   (long)aim[0],(long)aim[1],(long)aim[2],in,being?"talk":"use",tpid_reach(),from,
                   measured?"":"; no box of it in this scene (not the use key's own box, a room placement or a drawn "
                   "model): aimed at its placed point");
    }
    if(tpid.options&AW_TPID_GOD)Cbuf_AddText("aw_godmode on\n");
    if(tpid.options&AW_TPID_VANISH)Cbuf_AddText("aw_godmode vanish on\n");
    if(!(tpid.options&(AW_TPID_USE|AW_TPID_PHOTO)))tpid.active=0;   /* nothing more waits */
}
static void tpid_end(void){
    /* photo mode last: full screen, no HUD; with vanish, the one switch of both (dbg vanish photo: no idle orbit camera,
     * one off for both; DBG-VANISH-PHOTO-MODE-72) */
    if(tpid.options&AW_TPID_PHOTO)
        Cbuf_AddText(tpid.options&AW_TPID_VANISH?"aw_godmode vanish photo on\n":"aw_photomode on\n");
    tpid.active=0;tpid.stage=0;
}
static const char *screen_now(void){
    if(key_dest==key_console)return "the console";
    if(AW_DialWindowActive())return "the dialogue window";
    if(AW_WorldUIActive())return AW_WorldUIName();
    if(AW_ReaderActive())return "a book or scroll";
    if(AW_MsgBoxActive())return "a message box";
    if(key_dest==key_game && aw_cstrip_open_now && aw_cstrip_open_now())return "the container window";
    return key_dest==key_game?"the game, no window":key_dest==key_menu?"the menu":"a message";
}
/* the client's view is the one the arrival gave (svc_setangle has been read; its angles travel as bytes, 360/256
 * degrees a step, common.c MSG_WriteAngle) */
static int view_arrived(void){
    float dy=cl.viewangles[1]-tpid.angles[1],dp=cl.viewangles[0]-tpid.angles[0];
    while(dy>180)dy-=360;
    while(dy<-180)dy+=360;
    return fabs(dy)<2 && fabs(dp)<2;
}
/* every frame the world runs (being_tick): the words after the arrival */
static void tpid_tick(void){
    char client_view[24],given[24];
    if(!tpid.active || tpid.stage!=TPID_ARRIVED)return;
    if(!player() || strcmp(sv.name,tpid.scene)){
        Con_Printf("dbg tp id: %s: the scene changed before its words ran; dropped.\n",tpid.label);
        tpid.active=0;tpid.stage=0;return;
    }
    if(realtime<tpid.at+TPID_SETTLE)return;
    if(!(tpid.options&AW_TPID_USE)){tpid_end();return;}
    if(key_dest!=key_game){
        if(realtime>tpid.at+TPID_KEYS_WAIT){Con_Printf("dbg tp id: use not run: the game never got the keys.\n");tpid_end();}
        return;                              /* the console or a window is open: the use waits */
    }
    view_words(cl.viewangles,client_view,sizeof(client_view));   /* only while a use waits for its view */
    if(!view_arrived()){
        if(realtime>tpid.at+TPID_VIEW_WAIT){
            view_words(tpid.angles,given,sizeof(given));
            Con_Printf("dbg tp id: use not run: the client's view is %s, not the arrival's %s.\n",client_view,given);
            tpid_end();
        }
        return;
    }
    tpid.focus=AW_SceneFocusKind();
    /* INTERACT-AIMS-UNMEASURED-PLACED-POINT-74: a placed row's name too (a sign board's), AW_SceneTargetName names none */
    {const char *name=AW_SceneTargetName();
     if((!name || !*name) && tpid.focus==AW_FOCUS_THING)name=AW_PlacedAimName();
     Q_snprintf(tpid.focus_name,sizeof(tpid.focus_name),"%s",name?name:"");}
    Con_Printf("dbg tp id: use on %s (the client's view %s): the focus is %s%s%s%s\n",tpid.label,client_view,
               focus_word(tpid.focus),tpid.focus_name[0]?" (":"",tpid.focus_name,tpid.focus_name[0]?")":"");
    /* the activate key's own command (cl_input.c IN_AWUseDown: the intro, the controls a script locks, the census
     * office's rule, AW_SceneUse, else the game code's talk, impulse 201), pressed and released */
    Cbuf_AddText("+aw_use\n-aw_use\naw_tp_id_report\n");
    tpid.stage=TPID_USED;tpid.at=realtime;
}
/* aw_tp_id_report: what the use opened, read TPID_REPORT seconds after it, by the console's own frames (a window the
 * use opens stops the world's frames, so the world tick could not read it) */
static void report_command(void){
    int focus;const char *name;
    if(!tpid.active || tpid.stage!=TPID_USED)return;
    if(realtime<tpid.at+TPID_REPORT){Cbuf_AddText("wait\naw_tp_id_report\n");return;}
    focus=key_dest==key_game && !AW_SceneStarting()?AW_SceneFocusKind():-1;
    name=focus>=0?AW_SceneTargetName():NULL;
    if((!name || !*name) && focus==AW_FOCUS_THING)name=AW_PlacedAimName();
    Con_Printf("dbg tp id: used %s %s (reference %lu): now %s, map %s%s; the focus %s%s%s%s\n",kind_word(tpid.kind),
               tpid.id,tpid.reference,screen_now(),sv.name,AW_SceneStarting()?" (a scene is loading)":
               strcmp(sv.name,tpid.scene)?" (another scene)":"",
               focus<0?"is not read now":focus_word(focus),name && *name?" (":"",name?name:"",
               name && *name?")":"");
    tpid_end();
}
/* the copies' room maps named by the teleport list's room rows (tp-places.lut), read row by row, once */
static void room_labels(char (*maps)[AW_TP_MAP],char (*labels)[AW_TP_NAME],int n){
    FILE *f=NULL;long size,count,i;unsigned char head[AW_TP_HEADER],r[AW_TP_ROW3];int rb,k,left=0;
    for(k=0;k<n;k++){labels[k][0]=0;if(maps[k][0])left++;}
    if(!left || (size=COM_FOpenFile((char *)path,&f))<AW_TP_HEADER || !f){if(f)fclose(f);return;}
    if(fread(head,1,AW_TP_HEADER,f)!=AW_TP_HEADER || memcmp(head,"AWTP",4) || head[5]!=3 || head[7]!=AW_TP_ROW3){
        fclose(f);return;
    }
    rb=head[7];count=(long)((unsigned long)head[8]<<24|(unsigned long)head[9]<<16|(unsigned long)head[10]<<8|head[11]);
    for(i=0;i<count && left;i++){
        if(fread(r,1,(size_t)rb,f)!=(size_t)rb)break;
        if((r[AW_TP_NAME+12]&(AW_TP_ROOM|AW_TP_BEING))!=AW_TP_ROOM)continue;
        for(k=0;k<n;k++)
            if(maps[k][0] && !labels[k][0] && !strncmp((char *)r+AW_TP_NAME+16,maps[k],AW_TP_MAP)){
                memcpy(labels[k],r,AW_TP_NAME-1);labels[k][AW_TP_NAME-1]=0;left--;
            }
    }
    fclose(f);
}
/* the copies of an id: one block taken for the list and given back after it (never in the engine's static size, which
 * comes off the Fast RAM before the heap) */
typedef struct {char maps[TPID_LIST][AW_TP_MAP],labels[TPID_LIST][AW_TP_NAME];aw_tp_place_t copies[TPID_LIST];} tpid_list_t;
static void list_copies(FILE *f,long base,long size,long first,long count,const char *id){
    tpid_list_t *l=(tpid_list_t *)AW_TryMalloc(sizeof(tpid_list_t));
    char (*maps)[AW_TP_MAP],(*labels)[AW_TP_NAME];aw_tp_place_t *copies;
    int n=count<TPID_LIST?(int)count:TPID_LIST,k;
    if(!l){fclose(f);Con_Printf("dbg tp id: %s has %ld placements; no memory for their list now.\n",id,count);return;}
    maps=l->maps;labels=l->labels;copies=l->copies;
    for(k=0;k<n;k++){
        if(!AW_TpIdsPlace(f,base,size,first+k,id,&copies[k])){n=k;break;}
        memcpy(maps[k],copies[k].map,AW_TP_MAP);
    }
    fclose(f);
    room_labels(maps,labels,n);
    Con_Printf("dbg tp id: %s has %ld placements; pick one: dbg tp id %s N\n",id,count,id);
    for(k=0;k<n;k++){
        const aw_tp_place_t *r=&copies[k];
        if(r->map[0])
            Con_Printf("  %d. %s, map %s, Interior \"%s\", %ld %ld %ld (%s)\n",k+1,kind_word(r->kind),r->map,
                       labels[k][0]?labels[k]:"?",r->x,r->y,r->z,layer_word(r->layer));
        else
            Con_Printf("  %d. %s, Exterior cell %ld,%ld, global %ld %ld %ld (%s)\n",k+1,kind_word(r->kind),
                       (long)floor(r->x/8192.0),(long)floor(r->y/8192.0),r->x,r->y,r->z,layer_word(r->layer));
    }
    if(n<count)Con_Printf("  ... and %ld more (N up to %ld)\n",count-n,count);
    free(l);
}
/* dbg tp id <id> [N]'s row (ROW, *COPY as given, *COUNT the id's placements) from the id table, else (an image without
 * it) the teleport list's beings; 0 when there is none, said, or when the id's placements were listed instead */
static int id_row(const char *id,aw_tp_place_t *row,long *copy,long *count){
    FILE *f=NULL;long size,base,first;int k;
    size=COM_FOpenFile((char *)ids_path,&f);
    if(size<AW_TPI_HEADER || !f){
        /* an image without the id table: the teleport list's people and creatures, one row each */
        if(f)fclose(f);
        size=COM_FOpenFile((char *)path,&f);
        if(size<AW_TP_HEADER || !f){if(f)fclose(f);Con_Printf("dbg tp id: no id table on this disk.\n");return 0;}
        first=AW_TpPlacesBeingRow(f,ftell(f),size,id,row);fclose(f);
        if(first<0){Con_Printf("dbg tp id: not found: %s (%s is not on this disk; the list's beings only)\n",id,ids_path);return 0;}
        row->kind=AW_TPI_PERSON;*count=1;
    }else{
        char named[AW_TP_ID];
        base=ftell(f);
        first=AW_TpIdsFind(f,base,size,id,count,named);
        if(first<0){fclose(f);Con_Printf("dbg tp id: not found: %s\n",id);return 0;}
        if(*count>1 && !*copy){list_copies(f,base,size,first,*count,named);return 0;}   /* closes F */
        if(*copy>*count){fclose(f);Con_Printf("dbg tp id: %s has %ld placements, not %ld.\n",named,*count,*copy);return 0;}
        k=AW_TpIdsPlace(f,base,size,first+(*copy?*copy-1:0),named,row);
        fclose(f);
        if(!k){Con_Printf("dbg tp id: %s is unreadable.\n",ids_path);return 0;}
    }
    return 1;
}
/* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76: the live actors of the scene, and their record's reference (the aw_ref field
 * world.qc gives a placed actor; 0 none) */
static unsigned long edict_ref(edict_t *e){
    eval_t *v=GetEdictFieldValue(e,"aw_ref");
    return v && v->_float>0 && v->_float<16777216.0f?(unsigned long)v->_float:0;
}
/* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76 (aw_listbox.h). dbg goto ref and dbg tp id ref looked only in the id table, which
 * leaves statics out (tools/tp_places_lut.py ID_KINDS): florasweep76's Solstheim trees (reference 2098595 on sl0104,
 * 2103888 on sl0079, 2106650 on sl0122) were "no placement of tp-ids.lut". The map in play's own: a live person or
 * creature of the scene with the reference (its record id, where it stands now, its feet), else the map's CHIM placement
 * (aw_chim_place_find: the room's record, or every chunk of the loaded frames read from its sector; chim_room.c). A
 * placement's point outdoors in the original's global units, as the id table keeps one (aw_world.c AW_WorldToSource), so
 * every later step reads it as it reads a row of the table. */
int AW_TpMapRow(unsigned long reference,aw_tp_place_t *row,char *words,int size){
    aw_chim_found_t f;float g[3],feet[3];unsigned long other=AW_InteractRefOther(reference),r;int i,where;edict_t *e;
    long cx=0,cy=0;char cell[64];const char *region=NULL;
    if(words && size>0)words[0]=0;
    if(!row)return 0;
    memset(row,0,sizeof(*row));
    if(!reference || reference>0xFFFFFFul || !sv.active){
        if(words && size>0)Q_snprintf(words,size,"nor of a map in play (%s)",sv.active?"no such reference":"none loaded");
        return 0;
    }
    row->reference=reference;row->layer=AW_TpRefLayer(reference);
    where=AW_HudPlayerCell(&cx,&cy,cell,sizeof(cell),&region);
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        r=live_actor(e)?edict_ref(e):0;   /* the scene's being and the loaded exterior's stay the only two refusals */
        if(!r || (r!=reference && r!=other))continue;
        VectorCopy(e->v.origin,feet);feet[2]+=e->v.mins[2];
        if(where==1){
            if(!AW_WorldToSource(sv.name,feet,g))continue;
            VectorCopy(g,feet);
        }else Q_snprintf(row->map,sizeof(row->map),"%s",sv.name);
        Q_snprintf(row->id,sizeof(row->id),"%s",edict_id(e));
        Q_snprintf(row->name,sizeof(row->name),"%s",row->id);
        row->x=(long)floor(feet[0]+.5f);row->y=(long)floor(feet[1]+.5f);row->z=(long)floor(feet[2]+.5f);
        row->kind=!strcmp(pr_strings+e->v.classname,"aw_npc")?AW_TPI_PERSON:AW_TPI_CREATURE;
        row->flags=AW_TP_HAS_Z|AW_TP_BEING|AW_TP_MAPROW|(row->map[0]?AW_TP_ROOM:0);
        if(words)Q_snprintf(words,size,"a %s of the scene in play, %s (edict %d)",
                            row->kind==AW_TPI_PERSON?"person":"creature",row->id,i);
        return 1;
    }
    if(!aw_chim_place_find || !aw_chim_place_find((unsigned)reference,&f)){
        if(!words)return 0;
        if(!aw_chim_place_find || !f.searched)
            Q_snprintf(words,size,"nor of the map in play, %s (no placements of its own to look through)",sv.name);
        else if(f.room)Q_snprintf(words,size,"nor of the room in play, %s",sv.name);
        else Q_snprintf(words,size,"nor of the map in play, %s (%ld chunks of its frames read)",sv.name,f.chunks);
        return 0;
    }
    if(f.room){
        Q_snprintf(row->map,sizeof(row->map),"%s",sv.name);
        VectorCopy(f.origin,g);
    }else if(!AW_WorldToSource(sv.name,f.origin,g)){
        if(words)Q_snprintf(words,size,"placement %u of the map in play, %s, has no place in the original's units",
                            f.pid,sv.name);
        return 0;
    }
    AW_TpModelStem(f.name,row->id,sizeof(row->id));
    if(!row->id[0])Q_snprintf(row->id,sizeof(row->id),"model %u",f.model);
    Q_snprintf(row->name,sizeof(row->name),"%s",row->id);
    row->x=(long)floor(g[0]+.5f);row->y=(long)floor(g[1]+.5f);row->z=(long)floor(g[2]+.5f);
    row->kind=AW_TPI_NONE;
    row->flags=AW_TP_HAS_Z|AW_TP_MAPROW|(row->map[0]?AW_TP_ROOM:0);
    if(!words)return 1;
    if(f.room)Q_snprintf(words,size,"the room's own placement %u, model %s",f.pid,f.name[0]?f.name:"unnamed");
    else if(f.kept)Q_snprintf(words,size,"the map in play's own placement %u, model %s (found before)",f.pid,
                              f.name[0]?f.name:"unnamed");
    else Q_snprintf(words,size,"the map in play's own placement %u, model %s (its frames read: %ld chunks, %ld reads)",
                    f.pid,f.name[0]?f.name:"unnamed",f.chunks,f.reads);
    return 1;
}
int AW_TpMapBox(unsigned long reference,float *lo,float *hi){
    aw_chim_found_t f;int k;
    if(!reference || reference>0xFFFFFFul || !aw_chim_place_find || !aw_chim_place_find((unsigned)reference,&f))return 0;
    for(k=0;k<3;k++)if(f.maxs[k]<f.mins[k])return 0;
    VectorCopy(f.mins,lo);VectorCopy(f.maxs,hi);
    return 1;
}
/* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76: dbg tp id ref REFERENCE's row: the id table's placement of it (either numbering,
 * aw_interact_rules.c AW_InteractRefFind; *COPY its copy among its id's *COUNT), else the map in play's own (AW_TpMapRow).
 * 0, said, when neither holds it. */
static int ref_row(unsigned long reference,aw_tp_place_t *row,long *copy,long *count){
    FILE *f=NULL;long size,base,first=-1,at=-1;char named[AW_TP_ID],words[160];
    size=COM_FOpenFile((char *)ids_path,&f);
    if(size>=AW_TPI_HEADER && f){
        base=ftell(f);
        at=AW_InteractRefFind(f,base,size,reference,named,&first,count);
        if(at<0 && AW_InteractRefOther(reference)!=reference)
            at=AW_InteractRefFind(f,base,size,AW_InteractRefOther(reference),named,&first,count);
        if(at>=0 && !AW_TpIdsPlace(f,base,size,at,named,row)){
            fclose(f);Con_Printf("dbg tp id: %s is unreadable.\n",ids_path);return 0;
        }
    }
    if(f)fclose(f);
    if(at>=0){*copy=at-first+1;return 1;}
    *copy=1;*count=1;
    if(AW_TpMapRow(reference,row,words,sizeof(words))){
        Con_Printf("dbg tp id: reference %lu is no placement of %s: %s\n",reference,ids_path,words);
        return 1;
    }
    Con_Printf("dbg tp id: not found: reference %lu is no placement of %s, %s\n",reference,ids_path,words);
    return 0;
}
/* dbg tp id <id> [N] [god|vanish|photo|use], dbg tp id ref <reference> [god|vanish|photo|use] (aw_tp_id) */
static void tp_id_command(void){
    char id[AW_TP_ID+32],*words[16];long count=0,copy;int options,n;unsigned long reference;
    aw_tp_place_t row;edict_t *p=player();
    tpid_runs++;
    for(n=0;n+1<Cmd_Argc() && n<16;n++)words[n]=Cmd_Argv(n+1);
    if(AW_TpIdRefArgs(n,words,&reference,&options)){
        if(!p){Con_Printf("dbg tp: start a game first.\n");return;}
        if(!ref_row(reference,&row,&copy,&count))return;
    }else{
        if(!AW_TpIdArgs(n,words,id,sizeof(id),&copy,&options)){
            Con_Printf("Usage: dbg tp id <record id> [N] [god] [vanish] [photo] [use] | ref <reference> [god] [vanish] "
                       "[photo] [use]\n");
            return;
        }
        if(!p){Con_Printf("dbg tp: start a game first.\n");return;}
        if(!id_row(id,&row,&copy,&count))return;
    }
    memset(&tpid,0,sizeof(tpid));
    tpid.active=1;tpid.stage=TPID_GOING;tpid.options=options;tpid.kind=row.kind;tpid.layer=row.layer;
    tpid.maprow=(row.flags&AW_TP_MAPROW)!=0;
    tpid.reference=row.reference;tpid.copy=copy?copy:1;tpid.copies=count;
    memcpy(tpid.id,row.id,sizeof(tpid.id));memcpy(tpid.map,row.map,sizeof(tpid.map));
    tpid.point[0]=(float)row.x;tpid.point[1]=(float)row.y;tpid.point[2]=(float)row.z;
    if(count>1)Q_snprintf(tpid.label,sizeof(tpid.label),"%s (%ld of %ld)",row.id,tpid.copy,count);
    else Q_snprintf(tpid.label,sizeof(tpid.label),"%s",row.id);
    memcpy(row.name,tpid.label,sizeof(row.name));
    if(row.flags&AW_TP_BEING){   /* beside it, in its reach (place_beside, hull_free) */
        tpid_calling=1;AW_TpBeingGo(&row);tpid_calling=0;
        return;
    }
    /* an object: to its place as a being's, then in reach of it (tpid_object, on the arrival) */
    tpid.object=1;
    AW_DebugUse(AW_DEBUG_USE_TELEPORT);   /* SAVE-ANCESTRY-75: the debug-use mark */
    Con_Printf("Teleport: %s\n",tpid.label);
    memset(&want,0,sizeof(want));
    Q_snprintf(want.name,sizeof(want.name),"%s",tpid.label);
    if(row.map[0] && !strcmp(row.map,sv.name)){tpid_object(p);return;}
    want.active=1;
    if(row.map[0]){
        float arrival[3];
        AW_TpBeingArrival(tpid.point,p->v.mins[2],arrival);
        if(!AW_SceneLoadRoom(row.map,arrival,0)){
            want.active=0;tpid.active=0;Con_Printf("Teleport: %s's room is not on this disk.\n",tpid.label);
        }
        return;
    }
    if(!AW_MapTeleportAt(tpid.point,1)){
        want.active=0;tpid.active=0;Con_Printf("Teleport: no map on this disk holds %s.\n",tpid.label);return;
    }
    Cbuf_AddText("aw_tp_being_arrive\n");   /* a teleport inside the loaded map: no spawn follows */
}
void AW_TpPlacesInit(void){
    Cvar_RegisterVariable(&lowmem);
    AW_ResetRegister("dbg tp being arrival",reset_being,NULL);
    {extern void (*aw_tp_being_arrive)(void);aw_tp_being_arrive=AW_TpBeingArrive;}
    {extern void (*aw_tp_being_tick)(void);aw_tp_being_tick=being_tick;}
    Cmd_AddCommand("aw_tp_being_arrive",arrive_command);
    Cmd_AddCommand("aw_tp_id",tp_id_command);          /* dbg tp id (DBG-TP-TARGET-SCRIPT-73) */
    Cmd_AddCommand("aw_tp_id_report",report_command);
}
